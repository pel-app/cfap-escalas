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


def turma_padrao(modelo, escala=None, cfg=None):
    """Linhas da turma do modelo. {D}/{LD} = dispositivo do dia e o local dele (rodízio em Configuração)."""
    d = escala.dispositivo if escala is not None else None
    out = []
    for l in modelo.linhas():
        if any("{D}" in x or "{LD}" in x for x in l):
            if not d:
                continue
            local = cfg.local_do_dispositivo(d) if cfg else ""
            l = [x.replace("{D}", str(d)).replace("{LD}", local) for x in l]
        out.append(list(l))
    return out


def destaque_do_dia(escala):
    """Faixa vermelha sobre amarelo na linha do HORÁRIO. Sem texto próprio da escala,
    é o dispositivo do dia (padrão das escalas assinadas: “DISPOSITIVO 2 DE ORGANIZAÇÃO DA TROPA”)."""
    proprio = str((escala.ajustes or {}).get("destaque_turma") or "").strip()
    if proprio:
        return proprio
    return f"DISPOSITIVO {escala.dispositivo} DE ORGANIZAÇÃO DA TROPA" if escala.dispositivo else ""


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
        "turma": aj["turma"] if aj.get("turma") is not None else turma_padrao(modelo, escala, cfg),
        "horario_balizamento": horario("balizamento", ""),
        "horario_aluno_de_dia": horario("aluno_de_dia", HORARIO_ALUNO_DE_DIA),
        "horario_missao": horario("missao", HORARIO_MISSAO),
        "textos": aj["textos"] if aj.get("textos") is not None else textos_padrao(modelo),
        "sufixo_companhia": modelo.sufixo_companhia or "",
        "destaque_turma": destaque_do_dia(escala),
        "blocos": blocos_extras(escala),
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


# ============================================================================
# Seções extras e destaques (o que o escalante acrescenta num dia específico,
# como fazia à mão no Excel: ex. “INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE”)
#
#   ajustes["destaque_turma"] = "DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA"   (vermelho sobre amarelo, na linha HORÁRIO)
#   ajustes["blocos"] = [{
#       "posicao": "depois_balizamento",
#       "titulo": "INSTRUÇÃO DE ARMAMENTO E TIRO POLICIAL - ESTANDE", "cor_titulo": "azul",
#       "colunas": "PELOTÕES | LOCAL | OFICIAL DE SEGURANÇA | HORÁRIO",
#       "linhas": "6°, 7° E 8° PEL | CTSB | 1° TEN VALDEIR | CONCENTRAÇÃO NO CFAP 05H45MIN\n9° E 12º PEL | IESP | 2° TEN DANILO |",
#       "notas": "UNIFORME: 5º A MANGA ARRIADA\nEQUIPAMENTO: ...",
#   }]
# Célula vazia numa linha = junta com a célula de cima (como “mesclar” no Excel).
# ============================================================================

# cores das faixas: as mesmas do Excel usado nos originais (código hexadecimal RGB)
CORES = {
    "branco": ("Branco (sem cor)", "FFFFFF"),
    "vermelho": ("Vermelho do título (R250 G95 B95)", "FA5F5F"),
    "cinza": ("Cinza-claro, Plano de Fundo 2", "E7E6E6"),
    "cinza_escuro": ("Branco, Plano de Fundo 1, Mais Escuro 15%", "D9D9D9"),
    "azul_claro": ("Azul-acinzentado, Texto 2, Mais Claro 80% (missões)", "D6DCE4"),
    "azul": ("Azul, Ênfase 1 (instrução de tiro)", "5B9BD5"),
    "amarelo": ("Amarelo (observações)", "FFFF00"),
}
CORES_TEXTO = {"preto": ("Preto", "000000"), "vermelho": ("Vermelho", "FF0000"), "branco": ("Branco", "FFFFFF")}

POSICOES = [
    ("depois_cabecalho", "Logo depois do Auxiliar ao Oficial de Dia"),
    ("depois_turma", "Depois das linhas da turma (horário)"),
    ("depois_balizamento", "Depois dos balizadores"),
    ("depois_aluno_de_dia", "Depois do Aluno de Dia das companhias"),
    ("depois_missao", "Depois das missões"),
    ("depois_manutencao", "Depois da manutenção do CFAP"),
    ("depois_textos", "No fim (antes do escalante)"),
]

# quantas das 5 colunas da escala cada coluna da seção ocupa
LARGURAS_POR_QTD = {1: [5], 2: [3, 2], 3: [2, 2, 1], 4: [2, 1, 1, 1], 5: [1, 1, 1, 1, 1]}


def largura_valida(w, n=None):
    """Larguras escolhidas (quantas das 5 colunas da folha cada coluna ocupa), ex.: [1, 3, 1]."""
    return (isinstance(w, list) and len(w) >= 1 and (n is None or len(w) == n)
            and all(isinstance(v, int) and not isinstance(v, bool) and v >= 1 for v in w) and sum(w) == 5)


def _celulas(texto):
    """Células separadas por “|”. Dentro da célula, “//” quebra a linha."""
    return ["\n".join(p.strip() for p in c.split("//")).strip() for c in str(texto or "").split("|")]


def preparar_bloco(b):
    """Normaliza uma seção extra. Devolve None se estiver vazia."""
    colunas = [c for c in _celulas(b.get("colunas")) if c][:5]
    n = len(colunas) or 1
    linhas = []
    for l in str(b.get("linhas") or "").splitlines():
        if not l.strip():
            continue
        cels = (_celulas(l) + [""] * n)[:n]
        linhas.append(cels)
    notas = [l.strip().replace("//", "\n") for l in str(b.get("notas") or "").splitlines() if l.strip()]
    titulo = str(b.get("titulo") or "").strip()
    if not (titulo or colunas or linhas or notas):
        return None
    pos = b.get("posicao") if b.get("posicao") in dict(POSICOES) else "depois_balizamento"
    larg = b.get("larguras") if largura_valida(b.get("larguras"), n) else LARGURAS_POR_QTD[n]
    inicio = [sum(larg[:i]) for i in range(n)]
    return {
        "id": str(b.get("id") or ""), "posicao": pos, "titulo": titulo,
        "cor_titulo": b.get("cor_titulo") if b.get("cor_titulo") in CORES else "azul",
        "cor_texto_titulo": b.get("cor_texto_titulo") if b.get("cor_texto_titulo") in CORES_TEXTO else "preto",
        "cor_colunas": b.get("cor_colunas") if b.get("cor_colunas") in CORES else "cinza",
        "colunas": colunas, "linhas": linhas, "notas": notas,
        # (coluna inicial, coluna final) na grade de 5 colunas
        "faixas": [(inicio[i], inicio[i] + larg[i] - 1) for i in range(n)],
        "mesclas": mesclas_verticais(linhas, n),
    }


def mesclas_verticais(linhas, n):
    """Para cada coluna: [(linha_inicial, linha_final)] — célula vazia junta com a de cima."""
    out = []
    for j in range(n):
        grupos = []
        for r, cels in enumerate(linhas):
            if cels[j] == "" and grupos:
                grupos[-1][1] = r
            else:
                grupos.append([r, r])
        out.append([tuple(g) for g in grupos])
    return out


def blocos_extras(escala):
    """{posição: [blocos prontos]} das seções extras desta escala."""
    por_posicao = {}
    for i, b in enumerate((escala.ajustes or {}).get("blocos") or []):
        pb = preparar_bloco(b)
        if pb:
            pb["id"] = pb["id"] or f"i{i}"
            por_posicao.setdefault(pb["posicao"], []).append(pb)
    return por_posicao
