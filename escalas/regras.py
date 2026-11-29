"""
Regras da escala de alunos.

Este arquivo concentra TODA a lógica de quem pode ou não ser escalado.
Se o comando mudar uma regra (por exemplo, a folga mínima ou o critério de
rodízio), é aqui que se altera.

Regras atuais:
1. Aluno com impedimento na data (dispensa médica, licença, férias, missão...)
   fica BLOQUEADO: não entra na geração automática nem pode ser escolhido à mão.
2. Aluno já escalado em outra função no mesmo dia fica BLOQUEADO.
3. Aluno escalado a menos de `folga_minima` dias de outro serviço recebe um
   AVISO (pode ser escolhido à mão, mas a geração automática evita).
4. A geração automática dá preferência a quem tirou menos serviços nos
   últimos 30 dias (sobreaviso conta meio serviço) e, no empate, a quem
   está há mais tempo sem tirar serviço.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction

from alunos.models import Aluno, Impedimento
from core.models import Configuracao, registrar

from .models import Funcao, Servico

JANELA_CARGA = 30  # dias considerados para equilibrar a quantidade de serviços


@dataclass
class Situacao:
    """Resultado da verificação de disponibilidade de um aluno."""

    ok: bool
    nivel: str = ""  # "bloqueio" ou "aviso"
    motivo: str = ""

    @property
    def bloqueado(self):
        return self.nivel == "bloqueio"


class Planejador:
    """Carrega de uma vez as escalas e impedimentos de um período e responde
    às perguntas de disponibilidade sem consultar o banco a cada aluno."""

    def __init__(self, inicio, fim=None):
        fim = fim or inicio
        cfg = Configuracao.atual()
        self.folga = cfg.folga_minima
        self.funcoes = list(Funcao.objects.filter(ativa=True))
        self.alunos = list(Aluno.objects.filter(ativo=True))

        janela_ini = inicio - timedelta(days=max(JANELA_CARGA, self.folga) + 1)
        janela_fim = fim + timedelta(days=self.folga + 1)

        # escala[data][aluno_id] = Funcao
        self.escala = defaultdict(dict)
        servicos = Servico.objects.filter(
            data__range=(janela_ini, janela_fim), aluno__isnull=False
        ).select_related("funcao")
        for s in servicos:
            self.escala[s.data][s.aluno_id] = s.funcao

        # impedimentos[aluno_id] = [Impedimento, ...]
        self.impedimentos = defaultdict(list)
        for imp in Impedimento.objects.filter(inicio__lte=janela_fim, fim__gte=janela_ini):
            self.impedimentos[imp.aluno_id].append(imp)

    # --- consultas -------------------------------------------------------
    def impedimento(self, aluno_id, data):
        for imp in self.impedimentos.get(aluno_id, []):
            if imp.inicio <= data <= imp.fim:
                return imp
        return None

    def funcao_em(self, aluno_id, data):
        return self.escala.get(data, {}).get(aluno_id)

    def conflito_folga(self, aluno_id, data):
        """Devolve a data de um serviço próximo demais, ou None."""
        for k in range(1, self.folga + 1):
            for outro_dia in (data - timedelta(days=k), data + timedelta(days=k)):
                f = self.funcao_em(aluno_id, outro_dia)
                if f and not f.sobreaviso:
                    return outro_dia
        return None

    def situacao(self, aluno_id, data, funcao):
        imp = self.impedimento(aluno_id, data)
        if imp:
            return Situacao(False, "bloqueio", f"{imp.get_tipo_display()} até {imp.fim:%d/%m}")
        atual = self.funcao_em(aluno_id, data)
        if atual and atual.pk != funcao.pk:
            return Situacao(False, "bloqueio", f"já escalado como {atual.nome}")
        if not funcao.sobreaviso:
            dia = self.conflito_folga(aluno_id, data)
            if dia:
                return Situacao(False, "aviso", f"sem folga (serviço em {dia:%d/%m})")
        return Situacao(True)

    def carga(self, aluno_id, data):
        """Serviços nos últimos 30 dias (sobreaviso vale 0,5)."""
        total = 0.0
        for k in range(0, JANELA_CARGA + 1):
            f = self.funcao_em(aluno_id, data - timedelta(days=k))
            if f:
                total += 0.5 if f.sobreaviso else 1.0
        return total

    def ultimo_servico(self, aluno_id, antes_de):
        for k in range(1, JANELA_CARGA + 1):
            dia = antes_de - timedelta(days=k)
            f = self.funcao_em(aluno_id, dia)
            if f and not f.sobreaviso:
                return dia
        return None

    def candidatos(self, data, funcao, excluir=()):
        """Alunos aptos para a função na data, do mais indicado ao menos."""
        aptos = [
            a for a in self.alunos
            if a.pk not in excluir and self.situacao(a.pk, data, funcao).ok
        ]

        def chave(a):
            ultimo = self.ultimo_servico(a.pk, data)
            return (self.carga(a.pk, data), ultimo.toordinal() if ultimo else 0, a.numero)

        return sorted(aptos, key=chave)

    # --- alterações em memória (o banco é gravado pelas funções abaixo) --
    def marcar(self, data, aluno_id, funcao):
        self.escala[data][aluno_id] = funcao

    def desmarcar(self, data, aluno_id):
        self.escala.get(data, {}).pop(aluno_id, None)


# ============================================================================
# Operações usadas pelas telas
# ============================================================================

def gerar_dia(data, usuario=None, planejador=None):
    """Apaga a escala do dia e monta uma nova automaticamente."""
    p = planejador or Planejador(data)
    for aluno_id in list(p.escala.get(data, {})):
        p.desmarcar(data, aluno_id)

    novos = []
    usados = set()
    for funcao in p.funcoes:
        escolhidos = p.candidatos(data, funcao, excluir=usados)[: funcao.vagas]
        for vaga in range(1, funcao.vagas + 1):
            aluno = escolhidos[vaga - 1] if vaga <= len(escolhidos) else None
            if aluno:
                usados.add(aluno.pk)
                p.marcar(data, aluno.pk, funcao)
            novos.append(Servico(data=data, funcao=funcao, vaga=vaga, aluno=aluno))

    with transaction.atomic():
        Servico.objects.filter(data=data).delete()
        Servico.objects.bulk_create(novos)
        registrar(usuario, f"Escala de {data:%d/%m/%Y} gerada automaticamente", "escala")
    return novos


def gerar_periodo(inicio, dias, usuario=None):
    """Gera a escala dos dias que ainda não têm escala. Não mexe nos que já têm."""
    fim = inicio + timedelta(days=dias - 1)
    p = Planejador(inicio, fim)
    ja_tem = set(Servico.objects.filter(data__range=(inicio, fim)).values_list("data", flat=True))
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
        registrar(usuario, f"Escala de {data:%d/%m/%Y} apagada", "escala")


def conflitos(data, planejador=None):
    """Lista os problemas da escala do dia: alunos impedidos ou sem folga."""
    p = planejador or Planejador(data)
    problemas = []
    servicos = Servico.objects.filter(data=data, aluno__isnull=False).select_related("aluno", "funcao")
    for s in servicos:
        imp = p.impedimento(s.aluno_id, data)
        if imp:
            problemas.append({
                "servico": s, "nivel": "bloqueio",
                "motivo": f"{imp.get_tipo_display()} até {imp.fim:%d/%m}",
            })
        elif not s.funcao.sobreaviso:
            dia = p.conflito_folga(s.aluno_id, data)
            if dia:
                problemas.append({
                    "servico": s, "nivel": "aviso",
                    "motivo": f"sem a folga mínima (também escalado em {dia:%d/%m})",
                })
    return problemas


def vagas_abertas(data):
    return Servico.objects.filter(data=data, aluno__isnull=True).count()


def definir_vaga(data, funcao, vaga, aluno, usuario=None):
    """Coloca (ou retira, se aluno=None) um aluno numa vaga, escolhido à mão.
    Devolve (sucesso, mensagem)."""
    p = Planejador(data)
    servico, _ = Servico.objects.get_or_create(data=data, funcao=funcao, vaga=vaga)
    anterior = servico.aluno

    if aluno is not None:
        if anterior and anterior.pk == aluno.pk:
            return True, ""
        sit = p.situacao(aluno.pk, data, funcao)
        if sit.bloqueado:
            return False, f"{aluno} não pode ser escalado: {sit.motivo}."
        if Servico.objects.filter(data=data, aluno=aluno).exclude(pk=servico.pk).exists():
            return False, f"{aluno} já está escalado neste dia."

    servico.aluno = aluno
    servico.save()
    registrar(
        usuario,
        f"Escala {data:%d/%m} · {funcao.nome}: {anterior or 'vaga em aberto'} → {aluno or 'vaga em aberto'}",
        "escala",
    )
    if aluno is not None:
        sit = p.situacao(aluno.pk, data, funcao)
        if sit.nivel == "aviso":
            return True, f"{aluno} escalado, mas atenção: {sit.motivo}."
    return True, ""


def substituir(servico, usuario=None):
    """Troca o aluno de uma vaga (normalmente porque ficou indisponível).
    Primeiro tenta um aluno do sobreaviso; se não houver, o próximo da fila.
    Devolve (sucesso, mensagem)."""
    data = servico.data
    saindo = servico.aluno
    if saindo is None:
        return False, "Esta vaga já está em aberto."
    p = Planejador(data)

    with transaction.atomic():
        novo = None
        origem = ""
        vaga_sobreaviso = None

        if not servico.funcao.sobreaviso:
            reservas = (
                Servico.objects.filter(data=data, funcao__sobreaviso=True, aluno__isnull=False)
                .select_related("aluno").order_by("funcao__ordem", "vaga")
            )
            for r in reservas:
                if not p.impedimento(r.aluno_id, data):
                    novo, origem, vaga_sobreaviso = r.aluno, "sobreaviso", r
                    break

        # libera as vagas antes de reatribuir (um aluno só pode ter uma vaga por dia)
        servico.aluno = None
        servico.save()
        p.desmarcar(data, saindo.pk)
        if vaga_sobreaviso:
            vaga_sobreaviso.aluno = None
            vaga_sobreaviso.save()
            p.desmarcar(data, novo.pk)

        if novo is None:
            fila = p.candidatos(data, servico.funcao)
            if fila:
                novo, origem = fila[0], "próximo da fila"

        if novo is None:
            registrar(usuario, f"Escala {data:%d/%m} · {servico.funcao.nome}: {saindo} retirado, sem substituto disponível", "escala")
            return False, f"Nenhum aluno disponível para substituir {saindo}. A vaga ficou em aberto."

        servico.aluno = novo
        servico.save()
        p.marcar(data, novo.pk, servico.funcao)
        registrar(usuario, f"Escala {data:%d/%m} · {servico.funcao.nome}: {saindo} substituído por {novo} ({origem})", "escala")

        # repõe o sobreaviso que foi usado
        if vaga_sobreaviso:
            fila = p.candidatos(data, vaga_sobreaviso.funcao)
            if fila:
                vaga_sobreaviso.aluno = fila[0]
                vaga_sobreaviso.save()
                registrar(usuario, f"Escala {data:%d/%m} · {vaga_sobreaviso.funcao.nome}: {fila[0]} incluído", "escala")

    return True, f"{novo} assumiu {servico.funcao.nome} em {data:%d/%m} no lugar de {saindo}."


def opcoes_da_vaga(data, funcao, atual, planejador):
    """Lista de alunos para o seletor da vaga, com bloqueios e avisos."""
    opcoes = []
    for a in planejador.alunos:
        if atual and a.pk == atual.pk:
            imp = planejador.impedimento(a.pk, data)
            rotulo = f"{a.numero} {a.nome_guerra}" + (f" — INDISPONÍVEL: {imp.get_tipo_display()}" if imp else "")
            opcoes.append({"id": a.pk, "rotulo": rotulo, "selecionado": True, "bloqueado": False})
            continue
        sit = planejador.situacao(a.pk, data, funcao)
        rotulo = f"{a.numero} {a.nome_guerra}"
        mesma = planejador.funcao_em(a.pk, data)
        if mesma and mesma.pk == funcao.pk:
            sit = Situacao(False, "bloqueio", "já nesta função")
        if sit.bloqueado:
            rotulo += f" — INDISPONÍVEL: {sit.motivo}"
        elif not sit.ok:
            rotulo += f" — ⚠ {sit.motivo}"
        opcoes.append({"id": a.pk, "rotulo": rotulo, "selecionado": False, "bloqueado": sit.bloqueado})
    return opcoes
