"""
Traz para este sistema os dados da página online "CFAP" (claude.ai).

Na página: Ajustes › "Baixar cópia dos dados (.json)". Aqui: Importar › "Dados da página".

O que vem:
- ajustes do documento (cabeçalho, título, escalante, quem assina, dispositivo) e os brasões;
- companhias e pelotões;
- alunos (número, nome de guerra, ativo);
- alterações (DM, fora do CFAP, licença...);
- escalas já geradas, com os alunos de cada vaga (o rodízio continua de onde parou)
  e a manutenção. Dias que já existem aqui NÃO são substituídos.

Os ajustes visuais feitos à mão na aba Documento da página (cores, textos de células) não
são trazidos: são feitos de novo, se preciso, no Documento deste sistema.
"""

import base64
import re
from datetime import date

from django.core.files.base import ContentFile
from django.db import transaction

from alunos.models import Aluno, Companhia, Impedimento, Pelotao, pelotao_do_numero
from core.models import Configuracao, registrar
from escalas.models import EscalaDia, Funcao, LocalManutencao, Manutencao, ModeloEscala, Servico

FUNCOES = {
    "aux": "Auxiliar ao Oficial de Dia",
    "adia": "Aluno de Dia",
    "baliz": "Balizador",
    "hast": "Hasteamento / Arriamento do Pavilhão Nacional",
    "dobra": "Auxiliar na Dobra do Pavilhão Nacional",
    "mestre": "Mestre de Cerimônia / Cerimonialista",
}
MODELOS = {"util": "Dia útil · Parque da Cidade", "sabado": "Sábado", "domingo": "Domingo e feriado"}
TIPOS_IMP = {   # códigos do SICFAP que tiram da escala (F, AT, FF, FX, DI são só registro: não entram)
    "LTSP": "licenca", "F.CFAP": "fora_cfap", "DE": "outro",
    "DM": "dispensa_medica", "Fora do CFAP": "fora_cfap", "Licença": "licenca", "Férias": "ferias",
    "Missão": "missao", "Baixa hospitalar": "baixa", "Luto / núpcias": "luto", "Outro": "outro",
}


class ArquivoInvalido(ValueError):
    pass


def _data(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None


def _imagem(data_url):
    m = re.match(r"data:image/(png|jpe?g);base64,(.+)", str(data_url or ""), re.S)
    if not m:
        return None, None
    ext = "jpg" if m.group(1).startswith("j") else "png"
    try:
        return base64.b64decode(m.group(2)), ext
    except ValueError:
        return None, None


def validar(dados):
    if not isinstance(dados, dict) or dados.get("formato") != "cfap-escalas-pagina":
        raise ArquivoInvalido("Este arquivo não é a cópia dos dados da página "
                              "(na página: Ajustes › “Baixar cópia dos dados”).")
    return dados


def resumo(dados):
    """Contagens para mostrar antes de confirmar."""
    escalas = dados.get("escalas") or {}
    existentes = set(EscalaDia.objects.filter(
        data__in=[d for d in (_data(k) for k in escalas) if d]).values_list("data", flat=True))
    return {
        "alunos": len(dados.get("alunos") or []),
        "teste": sum(1 for a in dados.get("alunos") or [] if "(TESTE)" in str(a[1] if len(a) > 1 else "")),
        "impedimentos": len(dados.get("impedimentos") or []),
        "escalas": len(escalas),
        "escalas_existentes": len(existentes),
        "brasoes": sum(1 for k in ("esq", "dir") if (dados.get("brasoes") or {}).get(k)),
        "exportado_em": str(dados.get("exportado_em") or "")[:16].replace("T", " "),
    }


def _companhias(texto, turma):
    for ordem, linha in enumerate(str(texto or "").splitlines()):
        m = re.match(r"\s*(.+?)\s*:\s*(\d+)\s*-\s*(\d+)", linha)
        if not m:
            continue
        cia, _ = Companhia.objects.get_or_create(nome=m.group(1).strip(), defaults={"ordem": ordem})
        for n in range(int(m.group(2)), int(m.group(3)) + 1):
            p, _ = Pelotao.objects.get_or_create(numero=n, defaults={"turma": turma, "companhia": cia})
            if p.companhia_id != cia.pk:
                p.companhia = cia
                p.save(update_fields=["companhia"])


def _config(c, brasoes):
    cfg = Configuracao.atual()
    campos = {
        "cabecalho": "cabecalho", "titulo": "titulo_documento", "escalante": "escalante",
        "assinante": "assinante_nome", "cargo": "assinante_cargo",
    }
    for de, para in campos.items():
        v = str(c.get(de) or "").strip()
        if v:
            setattr(cfg, para, v)
    if c.get("dispModo") in dict(Configuracao.DISP_MODOS):
        cfg.disp_modo = c["dispModo"]
    if _data(c.get("dispRefData")):
        cfg.disp_ref_data = _data(c["dispRefData"])
    for de, para in [("dispRefN", "disp_ref_n"), ("dispFixo1", "disp_fixo_seg"), ("dispFixo2", "disp_fixo_ter"),
                     ("dispFixo3", "disp_fixo_qua"), ("dispFixo4", "disp_fixo_qui"), ("dispFixo5", "disp_fixo_sex")]:
        try:
            if int(c.get(de)) in (1, 2, 3):
                setattr(cfg, para, int(c[de]))
        except (TypeError, ValueError):
            pass
    for lado, campo in (("esq", "brasao_esquerdo"), ("dir", "brasao_direito")):
        conteudo, ext = _imagem((brasoes or {}).get(lado))
        if conteudo:
            getattr(cfg, campo).save(f"brasao_{lado}_pagina.{ext}", ContentFile(conteudo), save=False)
    cfg.save()


@transaction.atomic
def importar(dados, usuario=None):
    """Grava tudo. Devolve um dicionário com o que foi feito."""
    validar(dados)
    c = dados.get("config") or {}
    turma = str(c.get("turma") or "").strip()
    out = {"alunos_novos": 0, "alunos_atualizados": 0, "impedimentos": 0, "escalas": 0,
           "escalas_puladas": 0, "servicos": 0, "sem_aluno": 0}

    _config(c, dados.get("brasoes"))
    _companhias(c.get("companhias"), turma)

    # alunos
    for item in dados.get("alunos") or []:
        try:
            n, nome = int(item[0]), str(item[1]).strip().upper()
        except (TypeError, ValueError, IndexError):
            continue
        if not nome:
            continue
        ativo = bool(item[2]) if len(item) > 2 else True
        pel, _ = Pelotao.objects.get_or_create(numero=pelotao_do_numero(n), defaults={"turma": turma})
        _, criado = Aluno.objects.update_or_create(numero=n, defaults={"nome_guerra": nome, "pelotao": pel, "ativo": ativo})
        out["alunos_novos" if criado else "alunos_atualizados"] += 1
    alunos = {a.numero: a for a in Aluno.objects.all()}

    # alterações (não duplica se importar de novo)
    for i in dados.get("impedimentos") or []:
        a, ini, fim = alunos.get(_int(i.get("n"))), _data(i.get("ini")), _data(i.get("fim"))
        if not (a and ini and fim):
            continue
        ef = i.get("ef") or {"F": "foraEsc", "DI": "foraEsc", "AT": "reg", "FF": "reg", "FX": "reg"}.get(i.get("tipo"), "fora")
        if ef in ("reg", "foraEsc"):
            continue   # não tira o aluno da escala
        tipo = TIPOS_IMP.get(i.get("tipo"), "outro")
        _, criado = Impedimento.objects.get_or_create(
            aluno=a, tipo=tipo, inicio=ini, fim=fim, defaults={"detalhe": str(i.get("det") or "")[:120]})
        out["impedimentos"] += criado

    # escalas
    funcoes = {k: Funcao.objects.filter(nome=v).first() for k, v in FUNCOES.items()}
    modelos = {k: ModeloEscala.objects.filter(nome=v).first() for k, v in MODELOS.items()}
    cias = {x.nome: x for x in Companhia.objects.all()}
    locais = {x.nome.upper(): x for x in LocalManutencao.objects.all()}
    pelotoes = {p.numero: p for p in Pelotao.objects.all()}
    for chave, e in sorted((dados.get("escalas") or {}).items()):
        d = _data(chave)
        if not d or not isinstance(e, dict):
            continue
        if EscalaDia.objects.filter(data=d).exists():
            out["escalas_puladas"] += 1
            continue
        modelo = modelos.get(e.get("modelo")) or modelos["util"]
        if not modelo:
            continue
        EscalaDia.objects.create(
            data=d, modelo=modelo, oficial_dia=str(e.get("oficial") or "")[:80], adjunto=str(e.get("adjunto") or "")[:80],
            observacao=str(e.get("obs") or "")[:200], dispositivo=_int(e.get("disp")) or None,
            situacao="publicada" if e.get("situacao") == "publicada" else "rascunho",
        )
        for v in e.get("vagas") or []:
            f = funcoes.get(v.get("f"))
            if not f:
                continue
            aluno = alunos.get(_int(v.get("n")))
            Servico.objects.create(
                data=d, funcao=f, companhia=cias.get(v.get("cia")) if v.get("cia") else None,
                vaga=_int(v.get("v")) or 1, tipo="sobreaviso" if v.get("t") == "sob" else "titular", aluno=aluno,
                perdeu_vez=bool(v.get("dev")))
            out["servicos"] += 1
            out["sem_aluno"] += aluno is None and v.get("n") is not None
        posicoes = {}
        for m in e.get("manut") or []:
            nome = str(m.get("local") or "").strip()
            local = locais.get(nome.upper())
            posicoes[nome] = posicoes.get(nome, 0) + 1
            Manutencao.objects.create(data=d, local=local, local_texto="" if local else nome[:80],
                                      posicao=posicoes[nome], pelotao=pelotoes.get(_int(m.get("p"))))
        out["escalas"] += 1

    registrar(usuario, f"Dados da página importados: {out['alunos_novos']} alunos novos, "
                       f"{out['alunos_atualizados']} atualizados, {out['impedimentos']} alterações, "
                       f"{out['escalas']} escalas ({out['escalas_puladas']} já existiam)", "cadastro")
    return out


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None
