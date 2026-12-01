"""
Conteúdo do documento "Escala de Expediente e Serviço Interno CFP".

O padrão vem do modelo da escala (Dia útil, Sábado, Domingo...) e da Configuração.
O que for mudado à mão só naquela escala fica em EscalaDia.ajustes e tem prioridade:

    {
      "titulo": "ESCALA DE EXPEDIENTE E SERVIÇO INTERNO CFP",
      "turma": [["CFP 2026/2027", "6º AO 30º PELOTÕES", "06H45MIN ÀS 19H00 (CFAP)"], ...],
      "horarios": {"balizamento": "06H00/19H00\\n(ESTACIONAMENTO...)", "aluno_de_dia": "...", "missao": "..."},
      "nomes": {"<id da função>": "BALIZADOR"},
      "textos": ["PRINCIPAIS ATRIBUIÇÕES...:\\na) ...\\nb) ...", "OBS¹: ..."]
    }

O PDF, a tela do documento e o Excel usam todos esta mesma função, então saem iguais.
"""

from datetime import date

NOMES_DIA = ["SEGUNDA-FEIRA", "TERÇA-FEIRA", "QUARTA-FEIRA", "QUINTA-FEIRA", "SEXTA-FEIRA", "SÁBADO", "DOMINGO"]
HORARIO_ALUNO_DE_DIA = "06H45MIN ATÉ O NECESSÁRIO"
HORARIO_MISSAO = "A CARGO DO OFICIAL DE DIA"
LINHA_EM_BRANCO = "________________"


def nome_aluno(servico):
    """“AL SD PM 1441 SÂMELLA”, como no documento oficial."""
    if not servico or not servico.aluno_id:
        return "—"
    return str(servico.aluno).upper()


def texto_do_modelo(t):
    """Bloco de texto padrão. Observações (destaque) saem numa linha só, em amarelo."""
    itens = t.itens()
    if t.destaque:
        return f"{t.titulo}: " + " ".join(itens)
    return "\n".join([f"{t.titulo}:"] + itens)


def horario_do_item(item, padrao=""):
    if not item:
        return padrao
    h = item.horario_final or padrao
    return f"{h}\n({item.local})" if item.local else h


def textos_padrao(modelo):
    return [texto_do_modelo(t) for t in modelo.textos.all()]


def turma_padrao(modelo):
    return [list(l) for l in modelo.linhas()]


def info_documento(escala, secoes, cfg):
    """Tudo o que vai impresso, já com os ajustes feitos à mão nesta escala."""
    aj = escala.ajustes or {}
    modelo = escala.modelo
    horarios = aj.get("horarios") or {}
    nomes = {str(k): v for k, v in (aj.get("nomes") or {}).items() if v}

    def nome_funcao(funcao):
        return nomes.get(str(funcao.pk)) or funcao.nome_impresso

    def horario(secao, padrao):
        if secao in horarios and horarios[secao] is not None:
            return horarios[secao]
        grupo = secoes.get(secao) or []
        return horario_do_item(grupo[0]["item"], padrao) if grupo else padrao

    return {
        "titulo": aj["titulo"] if aj.get("titulo") is not None else cfg.titulo_documento,
        "turma": aj["turma"] if aj.get("turma") is not None else turma_padrao(modelo),
        "horario_balizamento": horario("balizamento", ""),
        "horario_aluno_de_dia": horario("aluno_de_dia", HORARIO_ALUNO_DE_DIA),
        "horario_missao": horario("missao", HORARIO_MISSAO),
        "textos": aj["textos"] if aj.get("textos") is not None else textos_padrao(modelo),
        "sufixo_companhia": modelo.sufixo_companhia or "",
        "nome_funcao": nome_funcao,
    }


def blocos_de_texto(textos):
    """Separa cada bloco em (tipo, linhas): 'obs' = faixa amarela, 'lista' = título cinza + itens."""
    out = []
    for bloco in textos:
        linhas = [l.strip() for l in str(bloco or "").splitlines() if l.strip()]
        if not linhas:
            continue
        if linhas[0].upper().startswith("OBS"):
            out.append(("obs", [" ".join(linhas)]))
        else:
            out.append(("lista", linhas))
    return out


def linhas_manutencao(manutencoes):
    """[(local, "24° PELOTÃO/ 25° PELOTÃO"), ...] na ordem do documento."""
    por_local = {}
    for m in manutencoes:
        por_local.setdefault(m.nome_local.upper(), []).append(m)
    return [
        (local, "/ ".join(f"{m.pelotao.numero}° PELOTÃO" if m.pelotao_id else "—" for m in ms))
        for local, ms in por_local.items()
    ]


def cabecalho_dia(data: date):
    return f"DATA: {data:%d/%m/%Y} ({NOMES_DIA[data.weekday()]})"
