"""
Regras da escala de alunos.  ← PARA MUDAR COMO A ESCALA É MONTADA, MEXA AQUI.

Como a escala é gerada (igual à prática do CFAP):

1. O MODELO do dia (Dia útil, Sábado, Domingo/feriado) define quais funções entram.
2. Funções com sobreaviso (Aluno de Dia de cada CIA, Auxiliar ao Oficial de Dia):
   o SOBREAVISO DE ONTEM VIRA O TITULAR DE HOJE. Se ele estiver impedido,
   entra o próximo do rodízio. O novo sobreaviso sai do rodízio.
3. RODÍZIO EM ORDEM NUMÉRICA (padrão): a escala segue os números dos alunos,
   continuando de onde parou: hoje 601, amanhã 602, depois 603… (no Aluno de Dia,
   dentro da companhia). Quem está impedido ou já cumpriu é pulado e a fila segue.
   Opcional por função: "um pelotão por dia".
4. Funções "do mesmo pelotão" (Balizadores, duplas das missões) pegam alunos
   seguidos de um único pelotão.
5. Manutenção do CFAP: os pelotões se revezam pelos locais, dia após dia.

Regras de disponibilidade:
- Aluno com IMPEDIMENTO na data (dispensa médica, licença, férias, missão…)
  fica BLOQUEADO: não entra na geração nem pode ser escolhido à mão.
- Aluno já escalado em outra função no mesmo dia fica BLOQUEADO.
- Titular a menos de `folga_minima` dias de outro serviço como titular recebe AVISO.
- NÃO REPETIÇÃO (configurada em cada função):
    ciclo   → quem já cumpriu a função só volta a ela depois que todos do grupo
              (a companhia, no Aluno de Dia; todo o efetivo, nas demais) cumprirem;
    uma_vez → cada aluno cumpre a função uma única vez;
    livre   → pode repetir (só vale a folga).
  Funções com o mesmo "contar junto com" contam como uma só.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from alunos.models import DIA_A_MAIS, Aluno, Companhia, Impedimento, Pelotao
from core.models import Configuracao, registrar

from .models import EscalaDia, Feriado, Funcao, LocalManutencao, Manutencao, ModeloEscala, Servico

JANELA_CARGA = 30       # dias considerados nas contagens de serviço
JANELA_HISTORICO = 120  # dias olhados para saber onde o rodízio parou


@dataclass
class Situacao:
    ok: bool
    nivel: str = ""  # "bloqueio" ou "aviso"
    motivo: str = ""

    @property
    def bloqueado(self):
        return self.nivel == "bloqueio"


class Planejador:
    """Carrega de uma vez alunos, escalas e impedimentos de um período."""

    def __init__(self, inicio, fim=None):
        fim = fim or inicio
        self.folga = Configuracao.atual().folga_minima
        self.alunos = list(Aluno.objects.filter(ativo=True, pelotao__isnull=False).select_related("pelotao__companhia"))
        self.por_id = {a.pk: a for a in self.alunos}
        self.por_pelotao = defaultdict(list)
        for a in self.alunos:
            self.por_pelotao[a.pelotao.numero].append(a)
        for lista in self.por_pelotao.values():
            lista.sort(key=lambda a: a.numero)

        ini = inicio - timedelta(days=max(JANELA_CARGA, self.folga) + 1)
        fim_j = fim + timedelta(days=self.folga + 1)
        self.escala = defaultdict(dict)  # data -> {aluno_id: Servico}
        for s in Servico.objects.filter(data__range=(ini, fim_j), aluno__isnull=False).select_related("funcao"):
            self.escala[s.data][s.aluno_id] = s
        self.impedimentos = defaultdict(list)
        for imp in Impedimento.objects.filter(inicio__lte=fim_j, fim__gte=ini - timedelta(days=JANELA_HISTORICO)):
            self.impedimentos[imp.aluno_id].append(imp)

    # --- consultas ----------------------------------------------------------
    def impedimento(self, aluno_id, data):
        """Alteração que impede o aluno na data (do início ao término e ainda o dia a mais depois)."""
        lista = self.impedimentos.get(aluno_id, [])
        for imp in lista:
            if imp.inicio <= data <= imp.fim:
                return imp
        for imp in lista:
            if imp.fim < data <= imp.fim + timedelta(days=DIA_A_MAIS):
                return imp
        return None

    def servico_em(self, aluno_id, data):
        return self.escala.get(data, {}).get(aluno_id)

    def conflito_folga(self, aluno_id, data):
        for k in range(1, self.folga + 1):
            for dia in (data - timedelta(days=k), data + timedelta(days=k)):
                s = self.servico_em(aluno_id, dia)
                if s and s.tipo == "titular":
                    return dia
        return None

    def situacao(self, aluno_id, data, tipo="titular", ignorar=None):
        imp = self.impedimento(aluno_id, data)
        if imp:
            return Situacao(False, "bloqueio", imp.motivo_em(data))
        s = self.servico_em(aluno_id, data)
        mesmo = s is not None and ignorar is not None and (s is ignorar or (s.pk and s.pk == ignorar.pk))
        if s is not None and not mesmo:
            rotulo = s.funcao.nome + (" (sobreaviso)" if s.tipo == "sobreaviso" else "")
            return Situacao(False, "bloqueio", f"já escalado: {rotulo}")
        if tipo == "titular":
            dia = self.conflito_folga(aluno_id, data)
            if dia:
                return Situacao(False, "aviso", f"sem folga (serviço em {dia:%d/%m})")
        return Situacao(True)

    def carga(self, aluno_id, data):
        total = 0.0
        for k in range(0, JANELA_CARGA + 1):
            s = self.servico_em(aluno_id, data - timedelta(days=k))
            if s:
                total += 0.5 if s.tipo == "sobreaviso" else 1.0
        return total

    def ultimo_servico(self, aluno_id, antes_de):
        for k in range(1, JANELA_CARGA + 1):
            dia = antes_de - timedelta(days=k)
            s = self.servico_em(aluno_id, dia)
            if s and s.tipo == "titular":
                return dia
        return None

    # --- alterações em memória ---------------------------------------------
    def marcar(self, servico):
        if servico.aluno_id:
            self.escala[servico.data][servico.aluno_id] = servico

    def desmarcar(self, data, aluno_id):
        self.escala.get(data, {}).pop(aluno_id, None)

    # --- rodízio -------------------------------------------------------------
    def pelotoes_da(self, companhia):
        if companhia is not None:
            nums = [p.numero for p in companhia.pelotoes.filter(ativo=True)]
        else:
            nums = list(Pelotao.objects.filter(ativo=True).values_list("numero", flat=True))
        return sorted(n for n in nums if self.por_pelotao.get(n))

    def devedores(self, funcao, companhia, data, excluir=()):
        """Quem perdeu a vez e já pode entrar hoje (entra na frente, no 1º dia livre).
        Perdeu a vez = num dia (últimos JANELA_HISTORICO) em que o rodízio passou pelo pelotão dele e escalou
        alguém que vem depois dele na ordem, ele estava com alteração; e desde então não cumpriu a função."""
        if funcao.ordem_rodizio != "pelotao":
            return []
        desc = funcao.sentido == "decrescente"
        qs = (Servico.objects.filter(funcao=funcao, companhia=companhia, tipo="titular", aluno__isnull=False,
                                     perdeu_vez=False, data__lt=data, data__gte=data - timedelta(days=JANELA_HISTORICO))
              .select_related("aluno__pelotao").order_by("data"))
        perdeu = {}
        for s in qs:
            if s.aluno.pelotao_id is None:
                continue
            for a in self.por_pelotao.get(s.aluno.pelotao.numero, []):
                antes = a.numero > s.aluno.numero if desc else a.numero < s.aluno.numero
                if a.pk != s.aluno_id and antes and a.pk not in perdeu and self.impedimento(a.pk, s.data):
                    perdeu[a.pk] = s.data
        if not perdeu:
            return []
        cumpriu = {}
        for aid, dia in Servico.objects.filter(funcao=funcao, tipo="titular", aluno_id__in=list(perdeu),
                                               data__lt=data).values_list("aluno_id", "data"):
            if dia >= perdeu[aid]:
                cumpriu[aid] = True
        out = [(dia, self.por_id[aid].numero, self.por_id[aid]) for aid, dia in perdeu.items()
               if aid not in cumpriu and aid in self.por_id and aid not in excluir
               and self.situacao(aid, data, "titular").ok]
        return [a for _, _, a in sorted(out, key=lambda x: (x[0], x[1]))]

    def rodizio(self, funcao, companhia, data, quantidade, tipo, excluir=(), depois_de=None):
        """Escolhe `quantidade` alunos seguindo o rodízio da função.
        depois_de: no rodízio “um pelotão por dia”, o pelotão de referência (o próximo pelotão é o escolhido).
        Para o sobreaviso, é o pelotão do titular de hoje (o sobreaviso de hoje é o titular de amanhã)."""
        pelotoes = self.pelotoes_da(companhia)
        if not pelotoes or quantidade <= 0:
            return []
        ultimo_pel, ponteiros, ultimo_num = historico_rodizio(funcao, companhia, data)
        if funcao.ordem_rodizio == "pelotao":
            ultimo_pel = depois_de if depois_de is not None else ultimo_pelotao_titular(funcao, companhia, data)
        niveis = self.niveis_permitidos(funcao, pelotoes, data, tipo, excluir)
        if funcao.ordem_rodizio == "numerica":
            fila = sorted((a for pel in pelotoes for a in self.por_pelotao[pel]), key=lambda a: a.numero)
            if funcao.repeticao == "livre" and ultimo_num is not None:
                # continua do último escalado
                j = next((k for k, a in enumerate(fila) if a.numero > ultimo_num), 0)
            else:
                # sem repetição: sempre o menor número (a partir do início da fila) que ainda não cumpriu;
                # quem foi pulado num dia por estar em outra função entra no dia seguinte
                j = self.inicio_da_fila(funcao, len(fila))
            fila = fila[j:] + fila[:j]
            melhor = []
            for permitido in niveis:
                escolhidos = self._escolher_em_ordem(funcao, fila, data, tipo, excluir, quantidade, permitido)
                if len(escolhidos) >= quantidade:
                    return escolhidos
                if len(escolhidos) > len(melhor):
                    melhor = escolhidos
            return melhor
        if ultimo_pel in pelotoes:
            i = pelotoes.index(ultimo_pel) + 1
        elif ultimo_pel is not None:
            i = next((k for k, n in enumerate(pelotoes) if n > ultimo_pel), 0)
        else:
            i = 0
        ordem = pelotoes[i:] + pelotoes[:i]

        melhor = []
        for permitido in niveis:
            escolhidos = self._escolher(funcao, ordem, ponteiros, data, tipo, excluir, quantidade, permitido)
            if len(escolhidos) >= quantidade:
                return escolhidos
            if len(escolhidos) > len(melhor):
                melhor = escolhidos
        return melhor

    def contagem(self, funcao, data):
        """{aluno_id: vezes que cumpriu a função (ou o grupo)}, sem contar o próprio dia."""
        chave = (funcao.pk, data)
        if not hasattr(self, "_contagens"):
            self._contagens = {}
        if chave not in self._contagens:
            self._contagens[chave] = contagem_funcao(funcao, excluir_data=data)
        return self._contagens[chave]

    def niveis_permitidos(self, funcao, pelotoes, data, tipo, excluir=()):
        """Conjuntos de alunos permitidos, do mais restrito ao mais amplo, conforme a regra de repetição."""
        if funcao.repeticao == "livre":
            return [None]
        cont = self.contagem(funcao, data)
        pool = [a for pel in pelotoes for a in self.por_pelotao[pel]
                if a.pk not in excluir and self.situacao(a.pk, data, tipo).ok]
        if funcao.repeticao == "uma_vez":
            return [{a.pk for a in pool if cont.get(a.pk, 0) == 0}]
        niveis = sorted({cont.get(a.pk, 0) for a in pool})
        return [{a.pk for a in pool if cont.get(a.pk, 0) <= n} for n in niveis] or [set()]

    def inicio_da_fila(self, funcao, tamanho):
        """Onde a fila da função começa. Aluno de Dia: no primeiro aluno da companhia.
        Funções do efetivo todo: cada uma num ponto diferente, para não disputarem os mesmos alunos."""
        if funcao.por_companhia or tamanho == 0:
            return 0
        if not hasattr(self, "_gerais"):
            self._gerais = list(Funcao.objects.filter(ativa=True, por_companhia=False).order_by("ordem", "nome").values_list("pk", flat=True))
        k = self._gerais.index(funcao.pk) if funcao.pk in self._gerais else 0
        return int((k + 0.5) / max(len(self._gerais), 1) * tamanho) % tamanho

    def apto(self, a, funcao, data, tipo, excluir, permitido):
        if a.pk in excluir or (permitido is not None and a.pk not in permitido):
            return False
        if not self.situacao(a.pk, data, tipo).ok:
            return False
        # o sobreaviso de hoje será titular amanhã: precisa ter folga para amanhã também
        if tipo == "sobreaviso" and funcao.tem_sobreaviso:
            dia = self.conflito_folga(a.pk, data + timedelta(days=1))
            if dia and dia != data:
                return False
        return True

    def _escolher_em_ordem(self, funcao, fila, data, tipo, excluir, quantidade, permitido):
        """Pega os próximos da fila numérica. Se a função exige o mesmo pelotão,
        pega números seguidos dentro de um pelotão só."""
        aptos = [a for a in fila if self.apto(a, funcao, data, tipo, excluir, permitido)]
        if not funcao.mesmo_pelotao:
            return aptos[:quantidade]
        # bloco de números seguidos dentro de um pelotão, sem "dar a volta" no pelotão
        posicao = {x.pk: i for i, x in enumerate(fila)}
        vistos = set()
        for a in aptos:
            chave = (a.pelotao.numero, posicao[a.pk] < posicao[aptos[0].pk] or a.numero < aptos[0].numero)
            if chave in vistos:
                continue
            vistos.add(chave)
            bloco = [x for x in aptos if x.pelotao.numero == a.pelotao.numero and x.numero >= a.numero
                     and posicao[x.pk] >= posicao[a.pk]]
            if len(bloco) >= quantidade:
                return bloco[:quantidade]
        return aptos[:quantidade]

    def _escolher(self, funcao, ordem, ponteiros, data, tipo, excluir, quantidade, permitido):
        cont = self.contagem(funcao, data)
        desc = funcao.sentido == "decrescente"

        def aptos_do(pel):
            # quem cumpriu menos vezes vem primeiro; empatados, na ordem dos números (crescente ou decrescente).
            # Assim quem foi pulado por estar impedido entra na próxima vez que a escala passar pelo pelotão.
            lista = sorted(self.por_pelotao[pel], key=lambda a: (cont.get(a.pk, 0), -a.numero if desc else a.numero))
            return [a for a in lista if self.apto(a, funcao, data, tipo, excluir, permitido)]

        if funcao.mesmo_pelotao:
            for pel in ordem:
                aptos = aptos_do(pel)
                if len(aptos) >= quantidade:
                    return aptos[:quantidade]
        # um por pelotão, na ordem do rodízio; se faltar, dá mais voltas
        escolhidos, usados = [], set(excluir)
        while len(escolhidos) < quantidade:
            antes = len(escolhidos)
            for pel in ordem:
                for a in aptos_do(pel):
                    if a.pk not in usados:
                        escolhidos.append(a)
                        usados.add(a.pk)
                        break
                if len(escolhidos) >= quantidade:
                    break
            if len(escolhidos) == antes:
                break
        return escolhidos


def funcoes_do_grupo(funcao):
    if funcao.grupo_repeticao:
        return list(Funcao.objects.filter(grupo_repeticao=funcao.grupo_repeticao))
    return [funcao]


def contagem_funcao(funcao, excluir_data=None):
    """Quantas vezes cada aluno já cumpriu a função (ou o grupo dela) como titular."""
    from django.db.models import Count

    qs = Servico.objects.filter(funcao__in=funcoes_do_grupo(funcao), tipo="titular", aluno__isnull=False)
    inicio = Configuracao.atual().inicio_contagem
    if inicio:
        qs = qs.filter(data__gte=inicio)
    if excluir_data:
        qs = qs.exclude(data=excluir_data)
    return dict(qs.values_list("aluno").annotate(n=Count("id")).values_list("aluno", "n"))


def andamento_ciclos(data):
    """Para o comando acompanhar: em cada função, quantos alunos já cumpriram na volta atual."""
    p = Planejador(data)
    linhas = []
    for f in Funcao.objects.filter(ativa=True).exclude(repeticao="livre"):
        cont = contagem_funcao(f)
        grupos = companhias_ativas() if f.por_companhia else [None]
        for cia in grupos:
            pool = [a for pel in p.pelotoes_da(cia) for a in p.por_pelotao[pel]]
            if not pool:
                continue
            valores = [cont.get(a.pk, 0) for a in pool]
            nivel = min(valores)
            linhas.append({
                "funcao": f, "companhia": cia, "total": len(pool),
                "cumpriram": sum(1 for v in valores if v > nivel), "volta": nivel + 1,
                "faltam": sum(1 for v in valores if v == nivel),
            })
    return linhas


def ultimo_pelotao_titular(funcao, companhia, data):
    """Pelotão do titular mais recente da função (na companhia), antes da data."""
    s = (Servico.objects.filter(funcao=funcao, companhia=companhia, tipo="titular", aluno__pelotao__isnull=False, perdeu_vez=False,
                                data__lt=data, data__gte=data - timedelta(days=JANELA_HISTORICO))
         .select_related("aluno__pelotao").order_by("-data").first())
    return s.aluno.pelotao.numero if s else None


def historico_rodizio(funcao, companhia, data):
    """Onde o rodízio parou: (último pelotão usado, {pelotão: último número usado})."""
    qs = Servico.objects.filter(
        funcao=funcao, companhia=companhia, aluno__isnull=False, perdeu_vez=False,
        data__lt=data, data__gte=data - timedelta(days=JANELA_HISTORICO),
    ).select_related("aluno__pelotao")
    # O que é escolhido "novo" a cada dia é o sobreaviso (o titular veio de ontem).
    def chave(s):
        novo = s.tipo == "sobreaviso" if funcao.tem_sobreaviso else True
        return (s.data, novo, s.vaga)

    ultimo_pel, ponteiros, ultimo_num = None, {}, None
    for s in sorted(qs, key=chave, reverse=True):
        if s.aluno.pelotao_id is None:
            continue
        pel = s.aluno.pelotao.numero
        if ultimo_pel is None:
            ultimo_pel, ultimo_num = pel, s.aluno.numero
        if pel not in ponteiros:
            ponteiros[pel] = s.aluno.numero
    return ultimo_pel, ponteiros, ultimo_num


def modelo_para(data):
    """Modelo usado na data: feriado primeiro, depois o dia da semana."""
    modelos = list(ModeloEscala.objects.all())
    if Feriado.objects.filter(data=data).exists():
        for m in modelos:
            if m.usar_em_feriados:
                return m
    for m in modelos:
        if data.weekday() in m.dias:
            return m
    return modelos[0] if modelos else None


def companhias_ativas():
    return list(Companhia.objects.filter(pelotoes__ativo=True).distinct().order_by("ordem", "nome"))


# ============================================================================
# Operações usadas pelas telas
# ============================================================================

# ---------------------------------------------------------------------------
# Formato do documento “daqui para frente”
#   EscalaDia.ajustes guarda as mudanças feitas à mão no documento (seções extras, destaque,
#   linhas da turma, textos...). Chaves de controle:
#     "_definido_em": "AAAA-MM-DD"  -> o escalante definiu este formato neste dia, para valer dali em diante
#     "_herdado_de":  "AAAA-MM-DD"  -> formato copiado automaticamente de um dia anterior
#     "so_neste_dia": True          -> mudança só deste dia; os dias seguintes não copiam
# Os alunos nunca são copiados: seguem sempre o rodízio.
# ---------------------------------------------------------------------------
CHAVES_CONTROLE = ("_definido_em", "_herdado_de", "so_neste_dia")
# mudanças que valem só no próprio dia e nunca passam adiante (ex.: pelotões da manutenção escritos à mão,
# que mudam todo dia pelo rodízio)
CHAVES_DIA = ("textos_dia",)


def formato_sem_controle(ajustes):
    f = {k: v for k, v in (ajustes or {}).items() if k not in CHAVES_CONTROLE + CHAVES_DIA}
    if re.match(r"\s*DISPOSITIVO\s+\d", str(f.get("destaque_turma") or ""), re.I):
        del f["destaque_turma"]   # o número do dispositivo segue o rodízio, não é copiado
    return f


def so_do_dia(ajustes):
    return {k: v for k, v in (ajustes or {}).items() if k in CHAVES_DIA}


def formato_herdado(data, modelo):
    """Formato da última escala do mesmo modelo (Dia útil, Sábado, Domingo...) antes da data,
    pulando as marcadas “só neste dia”. Sem nenhuma, é o padrão do modelo ({})."""
    for e in EscalaDia.objects.filter(data__lt=data, modelo=modelo).order_by("-data")[:120]:
        aj = e.ajustes or {}
        if aj.get("so_neste_dia"):
            continue
        formato = formato_sem_controle(aj)
        if not formato and not aj.get("_definido_em"):
            return {}
        origem = aj.get("_definido_em") or aj.get("_herdado_de") or e.data.isoformat()
        return dict(formato, _herdado_de=origem) if formato else {}
    return {}


def aplicar_daqui_para_frente(escala, usuario=None):
    """Leva o formato desta escala para as escalas seguintes do mesmo modelo que já foram geradas.
    Não mexe nas marcadas “só neste dia” e para num dia em que outro formato foi definido."""
    formato = formato_sem_controle(escala.ajustes)
    novo = dict(formato, _herdado_de=escala.data.isoformat()) if formato else {}
    alteradas = []
    for e in EscalaDia.objects.filter(data__gt=escala.data, modelo=escala.modelo).order_by("data"):
        aj = e.ajustes or {}
        if aj.get("_definido_em"):
            break
        if aj.get("so_neste_dia"):
            continue
        if formato_sem_controle(aj) != formato_sem_controle(novo) or aj.get("_herdado_de") != novo.get("_herdado_de"):
            e.ajustes = dict(novo, **so_do_dia(aj))
            e.save(update_fields=["ajustes"])
            alteradas.append(e.data)
    if alteradas:
        registrar(usuario, f"Formato do documento de {escala.data:%d/%m} aplicado também em "
                  + ", ".join(f"{d:%d/%m}" for d in alteradas), "escala")
    return alteradas


def gerar_dia(data, usuario=None, planejador=None, modelo=None):
    """Monta (ou remonta) a escala do dia automaticamente."""
    p = planejador or Planejador(data)
    anterior = EscalaDia.objects.filter(data=data).first()
    modelo = modelo or (anterior.modelo if anterior else None) or modelo_para(data)
    if modelo is None:
        raise ValueError("Cadastre ao menos um modelo de escala.")

    for aluno_id in list(p.escala.get(data, {})):
        p.desmarcar(data, aluno_id)

    ontem = data - timedelta(days=1)
    sobreavisos_ontem = {
        (s.funcao_id, s.companhia_id, s.vaga): s.aluno_id
        for s in Servico.objects.filter(data=ontem, tipo="sobreaviso", aluno__isnull=False)
    }
    # quem foi sobreaviso ontem e pode entrar hoje fica guardado para a própria função
    # (outra função não pode “pegá-lo” antes, ex.: o Auxiliar antes do Aluno de Dia)
    reservados = {aid for aid in sobreavisos_ontem.values()
                  if aid in p.por_id and not p.situacao(aid, data, "titular").bloqueado}
    cias = companhias_ativas()
    novos, usados = [], set()

    def criar(funcao, cia, vaga, tipo, aluno, perdeu_vez=False):
        s = Servico(data=data, funcao=funcao, companhia=cia, vaga=vaga, tipo=tipo, aluno=aluno, perdeu_vez=perdeu_vez)
        if aluno:
            usados.add(aluno.pk)
            p.marcar(s)
        novos.append(s)

    # primeiro as funções que seguem a ordem sem repetir (Aluno de Dia, Auxiliar), depois as demais,
    # para que balizadores e missões não "peguem" o próximo da fila do Aluno de Dia
    itens = sorted(modelo.itens.select_related("funcao").filter(funcao__ativa=True),
                   key=lambda i: (i.funcao.repeticao == "livre", i.funcao.ordem))
    for item in itens:
        f = item.funcao
        for cia in (cias if f.por_companhia else [None]):
            titulares = [None] * f.vagas
            perdeu, adiados = set(), []
            # quem perdeu a vez por alteração entra hoje, no 1º dia livre; o sobreaviso de ontem fica de sobreaviso de novo
            if f.tem_sobreaviso:
                for i, a in enumerate(p.devedores(f, cia, data, excluir=usados | reservados)[:f.vagas]):
                    titulares[i] = a
                    perdeu.add(a.pk)
                    usados.add(a.pk)
                    aid = sobreavisos_ontem.get((f.pk, cia.pk if cia else None, i + 1))
                    if aid:
                        adiados.append(aid)
            if f.tem_sobreaviso:
                for v in range(1, f.vagas + 1):
                    if titulares[v - 1] is not None:
                        continue
                    aid = sobreavisos_ontem.get((f.pk, cia.pk if cia else None, v))
                    if aid and aid in p.por_id and aid not in usados and not p.situacao(aid, data, "titular").bloqueado:
                        titulares[v - 1] = p.por_id[aid]
                        usados.add(aid)
            faltam = [i for i, a in enumerate(titulares) if a is None]
            if faltam:
                extra = p.rodizio(f, cia, data, len(faltam), "titular", excluir=usados | reservados)
                for i, a in zip(faltam, extra):
                    titulares[i] = a
                    usados.add(a.pk)
            for v, a in enumerate(titulares, start=1):
                criar(f, cia, v, "titular", a, perdeu_vez=bool(a and a.pk in perdeu))
            if f.tem_sobreaviso:
                t0 = titulares[0] if titulares else None
                ref = t0.pelotao.numero if t0 and t0.pelotao_id and t0.pk not in perdeu else None
                mant = [p.por_id[aid] for aid in adiados if aid in p.por_id and aid not in usados
                        and not p.situacao(aid, data, "sobreaviso").bloqueado]
                for a in mant:
                    usados.add(a.pk)
                    reservados.discard(a.pk)
                reservas = mant + p.rodizio(f, cia, data, f.vagas - len(mant), "sobreaviso", excluir=usados | reservados, depois_de=ref)
                for v in range(1, f.vagas + 1):
                    criar(f, cia, v, "sobreaviso", reservas[v - 1] if v <= len(reservas) else None)

    manut = gerar_manutencao(data) if modelo.incluir_manutencao else []

    with transaction.atomic():
        Servico.objects.filter(data=data).delete()
        Manutencao.objects.filter(data=data).delete()
        Servico.objects.bulk_create(novos)
        Manutencao.objects.bulk_create(manut)
        # o formato do documento (seções extras, destaques...) continua o dos dias anteriores até ser mudado;
        # ao refazer o mesmo dia com o mesmo modelo, mantém o que já estava
        if anterior and anterior.modelo_id == modelo.pk:
            ajustes = anterior.ajustes or {}
        else:
            ajustes = formato_herdado(data, modelo)
        escala, _ = EscalaDia.objects.update_or_create(
            data=data,
            defaults={"modelo": modelo, "situacao": "rascunho", "publicada_por": None, "publicada_em": None,
                      "ajustes": ajustes, "dispositivo": Configuracao.atual().dispositivo_do(data)},
        )
        registrar(usuario, f"Escala de {data:%d/%m/%Y} gerada automaticamente (modelo {modelo})", "escala")
    from pagina.ponte_escala import preencher_oficial
    preencher_oficial(escala)  # Oficial de Dia e Adjunto do rodízio da página (se estiverem em branco)
    for s in Servico.objects.filter(data=data, aluno__isnull=False).select_related("funcao"):
        p.marcar(s)
    return escala


def gerar_manutencao(data):
    locais = list(LocalManutencao.objects.filter(ativo=True))
    pelotoes = list(Pelotao.objects.filter(ativo=True).order_by("numero"))
    if not locais or not pelotoes:
        return []
    ultima = (
        Manutencao.objects.filter(data__lt=data, pelotao__isnull=False)
        .order_by("-data", "-local__ordem", "-posicao").select_related("pelotao").first()
    )
    nums = [p.numero for p in pelotoes]
    i = next((k for k, n in enumerate(nums) if n > ultima.pelotao.numero), 0) if ultima else 0
    out = []
    for local in locais:
        for pos in range(1, local.pelotoes_por_dia + 1):
            out.append(Manutencao(data=data, local=local, posicao=pos, pelotao=pelotoes[i % len(pelotoes)]))
            i += 1
    return out


def gerar_periodo(inicio, dias, usuario=None):
    """Gera os dias que ainda não têm escala. Não mexe nos que já têm."""
    fim = inicio + timedelta(days=dias - 1)
    p = Planejador(inicio, fim)
    ja_tem = set(EscalaDia.objects.filter(data__range=(inicio, fim)).values_list("data", flat=True))
    gerados = []
    for k in range(dias):
        dia = inicio + timedelta(days=k)
        if dia not in ja_tem:
            gerar_dia(dia, usuario, planejador=p)
            gerados.append(dia)
    return gerados


def apagar_dia(data, usuario=None):
    with transaction.atomic():
        Servico.objects.filter(data=data).delete()
        Manutencao.objects.filter(data=data).delete()
        EscalaDia.objects.filter(data=data).delete()
        registrar(usuario, f"Escala de {data:%d/%m/%Y} apagada", "escala")


def publicar(data, usuario=None):
    escala = EscalaDia.objects.get(data=data)
    escala.situacao = "publicada"
    escala.publicada_por = usuario if getattr(usuario, "is_authenticated", False) else None
    escala.publicada_em = timezone.now()
    escala.save()
    registrar(usuario, f"Escala de {data:%d/%m/%Y} publicada", "escala")


def conflitos(data, planejador=None):
    p = planejador or Planejador(data)
    problemas = []
    for s in Servico.objects.filter(data=data, aluno__isnull=False).select_related("aluno", "funcao", "companhia"):
        imp = p.impedimento(s.aluno_id, data)
        if imp:
            problemas.append({"servico": s, "nivel": "bloqueio", "motivo": imp.motivo})
        elif s.tipo == "titular":
            dia = p.conflito_folga(s.aluno_id, data)
            if dia:
                problemas.append({"servico": s, "nivel": "aviso", "motivo": f"sem a folga mínima (também escalado em {dia:%d/%m})"})
    return problemas


def vagas_abertas(data):
    return Servico.objects.filter(data=data, aluno__isnull=True, tipo="titular").count()


def aluno_pelo_texto(texto):
    """Aceita '602', '602 MANON', 'AL SD PM 602 MANON'. Devolve o Aluno ou None."""
    m = re.search(r"\d+", texto or "")
    if not m:
        return None
    return Aluno.objects.filter(numero=int(m.group())).first()


def descrever(servico):
    cia = f" da {servico.companhia}" if servico.companhia_id else ""
    tipo = " (sobreaviso)" if servico.tipo == "sobreaviso" else ""
    return f"{servico.funcao.nome}{cia}{tipo}"


def motivo_repeticao(p, servico, aluno):
    """Explica por que o aluno não pode repetir a função, ou devolve ''."""
    f = servico.funcao
    if f.repeticao == "livre":
        return ""
    cont = p.contagem(f, servico.data)
    n = cont.get(aluno.pk, 0)
    nome = f.grupo_repeticao or f.nome
    if f.repeticao == "uma_vez":
        return f"já cumpriu {nome} (esta função é uma vez só)" if n else ""
    pelotoes = p.pelotoes_da(servico.companhia if f.por_companhia else None)
    ocupados = set(p.escala.get(servico.data, {}).keys()) - ({servico.aluno_id} if servico.aluno_id else set())
    disponiveis = [a for pel in pelotoes for a in p.por_pelotao[pel]
                   if a.pk not in ocupados and p.situacao(a.pk, servico.data, servico.tipo, ignorar=servico).ok]
    minimo = min((cont.get(a.pk, 0) for a in disponiveis), default=0)
    if n > minimo:
        faltam = sum(1 for a in disponiveis if cont.get(a.pk, 0) == minimo)
        return f"já cumpriu {nome} {n} vez(es) neste ciclo e ainda há {faltam} aluno(s) disponível(is) que não cumpriram"
    return ""


def motivo_troca(p, servico, aluno):
    """Por que o aluno pode, pode com atenção, ou não pode entrar nesta vaga.
    Devolve Situacao com nivel "" (disponível), "aviso" (amarelo) ou "bloqueio" (vermelho)."""
    data, f = servico.data, servico.funcao
    if not aluno.ativo:
        return Situacao(False, "bloqueio", "Desligado")
    imp = p.impedimento(aluno.pk, data)
    if imp:
        return Situacao(False, "bloqueio", imp.motivo_em(data))
    outro = p.servico_em(aluno.pk, data)
    if outro is not None and outro.pk != servico.pk:
        return Situacao(False, "bloqueio", f"Já escalado hoje: {descrever(outro)}")
    if f.por_companhia and servico.companhia_id and (not aluno.companhia or aluno.companhia.pk != servico.companhia_id):
        return Situacao(False, "bloqueio", f"É da {aluno.companhia or 'outra companhia'}")
    if servico.tipo == "titular":
        dia = p.conflito_folga(aluno.pk, data)
        if dia:
            return Situacao(True, "aviso", f"Tirou serviço em {dia:%d/%m} (sem folga)")
    if servico.tipo == "sobreaviso" and f.tem_sobreaviso:
        imp2 = p.impedimento(aluno.pk, data + timedelta(days=1))
        if imp2:
            return Situacao(True, "aviso", f"Impedido amanhã (seria titular): {imp2.motivo}")
    if f.repeticao != "livre":
        n = p.contagem(f, data).get(aluno.pk, 0)
        if n:
            return Situacao(True, "aviso", f"Já foi {(f.grupo_repeticao or f.nome).lower()} ({n}x) — fica como escolha manual")
    return Situacao(True, "", "Disponível")


def candidatos(servico, busca="", limite=20):
    """Lista para o painel “Trocar”: os próximos da fila do rodízio (ou o resultado da busca),
    cada um com o motivo (verde = disponível, amarelo = atenção, vermelho = não pode)."""
    data, f = servico.data, servico.funcao
    p = Planejador(data, data + timedelta(days=1))
    busca = (busca or "").strip()
    if busca:
        qs = Aluno.objects.select_related("pelotao__companhia")
        num = re.search(r"\d+", busca)
        if num:
            qs = qs.filter(numero__startswith=num.group())
        else:
            qs = qs.filter(nome_guerra__icontains=busca)
        alunos = list(qs.order_by("numero")[:limite])
    else:
        pelotoes = p.pelotoes_da(servico.companhia if f.por_companhia else None)
        fila = sorted((a for pel in pelotoes for a in p.por_pelotao[pel]), key=lambda a: a.numero)
        _, _, ultimo_num = historico_rodizio(f, servico.companhia if f.por_companhia else None, data)
        if f.repeticao == "livre" and ultimo_num is not None:
            j = next((k for k, a in enumerate(fila) if a.numero > ultimo_num), 0)
        else:
            j = p.inicio_da_fila(f, len(fila))
        fila = fila[j:] + fila[:j]
        if f.repeticao != "livre":
            # quem ainda não cumpriu a função vem primeiro, na ordem numérica
            cont = p.contagem(f, data)
            fila.sort(key=lambda a: cont.get(a.pk, 0))
        alunos, vistos = [], 0
        for a in fila:
            if a.pk == servico.aluno_id:
                continue
            alunos.append(a)
            vistos += 1
            if vistos >= limite:
                break
    out = []
    for a in alunos:
        if a.pk == servico.aluno_id:
            continue
        sit = motivo_troca(p, servico, a)
        out.append({"aluno": a, "nivel": sit.nivel or "ok", "texto": sit.motivo})
    return out


def definir_vaga(servico, aluno, usuario=None):
    """Coloca (ou retira, se aluno=None) um aluno numa vaga, à mão. Devolve (ok, mensagem)."""
    data = servico.data
    anterior = servico.aluno
    sit, repeticao = None, ""
    if aluno is not None:
        if anterior and anterior.pk == aluno.pk:
            return True, ""
        if not aluno.ativo:
            return False, f"{aluno} está desligado."
        p = Planejador(data)
        sit = p.situacao(aluno.pk, data, servico.tipo, ignorar=servico)
        if sit.bloqueado:
            return False, f"{aluno} não pode ser escalado: {sit.motivo}."
        f = servico.funcao
        if f.por_companhia and servico.companhia_id and aluno.companhia and aluno.companhia.pk != servico.companhia_id:
            return False, f"{aluno} é da {aluno.companhia}, não da {servico.companhia}."
        repeticao = motivo_repeticao(p, servico, aluno)
    servico.aluno = aluno
    servico.save()
    extra = f" · repetição autorizada manualmente ({repeticao})" if aluno is not None and repeticao else ""
    registrar(usuario, f"Escala {data:%d/%m} · {descrever(servico)}: {anterior or 'vaga em aberto'} → {aluno or 'vaga em aberto'}{extra}", "escala")
    if extra:
        return True, f"{aluno} escalado por escolha manual, mesmo já tendo cumprido: {repeticao}. Ficou registrado."
    if sit is not None and sit.nivel == "aviso":
        return True, f"{aluno} escalado, mas atenção: {sit.motivo}."
    return True, ""


def substituir(servico, usuario=None):
    """Troca o aluno de uma vaga. Titular: entra o sobreaviso da mesma vaga e um novo
    sobreaviso sai do rodízio. Sem sobreaviso: próximo do rodízio. Devolve (ok, mensagem)."""
    data = servico.data
    saindo = servico.aluno
    if saindo is None:
        return False, "Esta vaga já está em aberto."
    p = Planejador(data)
    f = servico.funcao

    with transaction.atomic():
        novo, origem, reserva = None, "", None
        if servico.tipo == "titular" and f.tem_sobreaviso:
            reserva = Servico.objects.filter(
                data=data, funcao=f, companhia=servico.companhia, vaga=servico.vaga,
                tipo="sobreaviso", aluno__isnull=False,
            ).select_related("aluno").first()
            if reserva and not p.impedimento(reserva.aluno_id, data):
                novo, origem = reserva.aluno, "sobreaviso"
            else:
                reserva = None

        servico.aluno = None
        servico.save()
        p.desmarcar(data, saindo.pk)
        if reserva:
            reserva.aluno = None
            reserva.save()
            p.desmarcar(data, novo.pk)

        if novo is None:
            excluir = set(p.escala.get(data, {}).keys()) | {saindo.pk}
            if f.mesmo_pelotao and saindo.pelotao_id:
                lista = p.por_pelotao.get(saindo.pelotao.numero, [])
                novo = next((a for a in lista if a.pk not in excluir and p.situacao(a.pk, data, servico.tipo).ok), None)
            if novo is None:
                fila = p.rodizio(f, servico.companhia, data, 1, servico.tipo, excluir=excluir)
                novo = fila[0] if fila else None
            origem = "rodízio"

        if novo is None:
            registrar(usuario, f"Escala {data:%d/%m} · {descrever(servico)}: {saindo} retirado, sem substituto disponível", "escala")
            return False, f"Nenhum aluno disponível para substituir {saindo}. A vaga ficou em aberto."

        servico.aluno = novo
        servico.save()
        p.marcar(servico)
        registrar(usuario, f"Escala {data:%d/%m} · {descrever(servico)}: {saindo} substituído por {novo} ({origem})", "escala")

        if reserva:
            excluir = set(p.escala.get(data, {}).keys()) | {saindo.pk}
            fila = p.rodizio(f, servico.companhia, data, 1, "sobreaviso", excluir=excluir)
            if fila:
                reserva.aluno = fila[0]
                reserva.save()
                registrar(usuario, f"Escala {data:%d/%m} · {descrever(reserva)}: {fila[0]} incluído", "escala")

    return True, f"{novo} assumiu {descrever(servico)} em {data:%d/%m} no lugar de {saindo}."


# ============================================================================
# Geração automática diária
# ============================================================================

def garantir_escalas(forcar=False):
    """Gera as escalas que faltam de hoje até hoje + `dias_antecedencia`.
    Nunca altera dias já gerados. Chamado pela tarefa agendada (todo dia) e, como
    garantia, ao abrir o Painel e a Escala (no máximo a cada 10 minutos).
    Devolve a lista de datas geradas."""
    import logging

    from django.db import IntegrityError

    from pagina.ponte_escala import sincronizar
    sincronizar()  # alunos e monitores subidos na página
    cfg = Configuracao.atual()
    if not cfg.gerar_automaticamente and not forcar:
        return []
    agora = timezone.now()
    anterior = cfg.ultima_geracao_automatica
    if not forcar and anterior and agora - anterior < timedelta(minutes=10):
        return []
    # marca antes de gerar, para dois acessos simultâneos não gerarem em dobro
    filtro = {"ultima_geracao_automatica": anterior} if anterior else {"ultima_geracao_automatica__isnull": True}
    if not Configuracao.objects.filter(pk=cfg.pk, **filtro).update(ultima_geracao_automatica=agora) and not forcar:
        return []

    hoje = timezone.localdate()
    try:
        gerados = gerar_periodo(hoje, cfg.dias_antecedencia + 1, None)
    except (ValueError, IntegrityError) as erro:
        logging.getLogger(__name__).warning("Geração automática não concluída: %s", erro)
        return []

    publicados = []
    if cfg.publicar_automaticamente:
        for dia in gerados:
            sem_problema = not [c for c in conflitos(dia) if c["nivel"] == "bloqueio"] and not vagas_abertas(dia)
            if sem_problema:
                publicar(dia, None)
                publicados.append(dia)
    if gerados:
        dias = ", ".join(f"{d:%d/%m}" for d in gerados)
        extra = f"; publicadas: {', '.join(f'{d:%d/%m}' for d in publicados)}" if publicados else "; aguardando conferência"
        registrar(None, f"Geração automática: escala(s) de {dias}{extra}", "escala")
    return gerados
