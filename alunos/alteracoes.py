"""
Leitura de uma lista de alterações colada (do WhatsApp, de um e-mail, de um boletim).

Uma alteração por linha. Exemplos que o sistema entende:

    AL SD PM 1018 SILVA DM até 02/12
    1205 fora do CFAP 01/12 a 05/12
    705 licença 3 dias
    2210 missão curso de tiro 03/12
    2103 e 2104 DM amanhã
    [06/12/2026 08:15] Xerife 21º Pel: 2101 DM 06/12 a 08/12      (copiado do WhatsApp)
    06/12/2026 08:15 - Xerife 21º Pel: 2101 DM 06/12 a 08/12        (WhatsApp no Android)

- O número do aluno (3 a 5 dígitos) é obrigatório; vários números na mesma linha = mesma alteração para todos.
- Copiado do WhatsApp: data, hora e nome de quem mandou são ignorados; "<Mídia oculta>" e avisos do grupo também.
- Tipo: DM/dispensa/atestado, fora, licença, férias, missão/curso/evento, baixa/hospital, luto/núpcias.
- Datas: "01/12 a 05/12" (período), "até 02/12" (de hoje até lá), "03/12" (só esse dia),
  "3 dias" (a partir da data da tela), "amanhã". Sem data = só o dia da tela.
- O que sobrar vira o "detalhe" (ex.: "CURSO DE TIRO"). Nunca lance diagnóstico ou CID.
"""

import re
from datetime import date, timedelta

TIPOS_RECONHECIDOS = [
    ("dispensa_medica", re.compile(r"\b(DM|DISPENSA|ATESTADO|MEDIC|MÉDIC)", re.I)),
    ("fora_cfap", re.compile(r"FORA", re.I)),
    ("licenca", re.compile(r"LICEN", re.I)),
    ("ferias", re.compile(r"F[ÉE]RIAS", re.I)),
    ("missao", re.compile(r"MISS|REPRESENT|CURSO|EVENTO", re.I)),
    ("baixa", re.compile(r"BAIXA|HOSPITAL|INTERNA", re.I)),
    ("luto", re.compile(r"LUTO|N[ÚU]PCIAS|NOJO|GALA", re.I)),
]
RX_NUMERO = re.compile(r"(?<!\d)(\d{3,5})(?!\d)")
# prefixo do WhatsApp: "[06/12/2026 08:15:22] Nome: " (iPhone) ou "06/12/2026 08:15 - Nome: " (Android)
RX_ZAP = re.compile(r"^\s*\[?\d{1,2}/\d{1,2}/\d{2,4},?\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?\]?\s*(?:[-–]\s*)?(?:[^:\n]{1,60}:\s+)?", re.I)
RX_AVISO = re.compile(r"m[íi]dia oculta|omitted|imagem|figurinha|apagou|deleted|criou o grupo|adicionou|entrou usando|saiu$", re.I)
RX_AMANHA = re.compile(r"(?<![A-Za-zÀ-ú])amanh[ãa](?![A-Za-zÀ-ú])", re.I)
RX_DATA = re.compile(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?")
RX_DIAS = re.compile(r"(\d+)\s*DIAS?\b", re.I)
# "07 de dezembro de 2026", "dezembro de 2026": o ano não é número de aluno
RX_DATA_EXTENSO = re.compile(r"\bano\s+(?:de\s+)?\d{4}|(?:\d{1,2}\s+de\s+)?(?:janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)(?:\s+de)?\s+\d{4}", re.I)
PALAVRAS_FORA = {
    "AL", "SD", "PM", "ATÉ", "ATE", "A", "DE", "DO", "DA", "DIA", "DIAS", "E", "DM", "FORA", "CFAP", "LICENÇA", "LICENCA",
    "FÉRIAS", "FERIAS", "MISSÃO", "MISSAO", "DISPENSA", "MÉDICA", "MEDICA", "BAIXA", "HOSPITALAR", "LUTO", "NÚPCIAS",
    "NUPCIAS", "ATESTADO", "OUTRO", "-", "–", "HOJE", "AMANHÃ", "AMANHA", "PEL", "PELOTÃO", "PELOTAO", "O", "OS", "AO", "EM",
    "COM", "NO", "NA",
}


def _data(d, m, a, base):
    ano = int(a) + (2000 if len(a) == 2 else 0) if a else base.year
    try:
        dt = date(ano, int(m), int(d))
    except ValueError:
        return None
    # "02/01" lançado em dezembro é janeiro do ano seguinte
    if not a and dt < base - timedelta(days=180):
        dt = dt.replace(year=dt.year + 1)
    return dt


def periodo_por_dias(inicio, dias):
    """“3 dias” a partir de 01/12 = 01, 02 e 03/12 (término 03/12)."""
    return inicio + timedelta(days=max(1, int(dias)) - 1)


def ler_lista(texto, base, alunos_por_numero):
    """Devolve uma linha de prévia para cada alteração reconhecida.
    alunos_por_numero: {numero: Aluno} dos alunos ativos."""
    out = []
    for bruta in (texto or "").splitlines():
        linha = re.sub(r"(?<!\w)_+|_+(?!\w)", "", re.sub(r"[*~]", "", RX_ZAP.sub("", bruta))).strip()  # tira *negrito* e _itálico_
        if not linha or RX_AVISO.search(linha):
            continue
        datas = [d for d in (_data(*m.groups(), base) for m in RX_DATA.finditer(linha)) if d]
        if not datas and RX_AMANHA.search(linha):
            datas = [base + timedelta(days=1)]
        sem_datas = re.sub(r"\d+\s*[ºª°]", " ", re.sub(r"\d{1,2}:\d{2}", " ", RX_DIAS.sub(" ", RX_DATA.sub(" ", RX_DATA_EXTENSO.sub(" ", linha)))))
        numeros = list(dict.fromkeys(int(m.group(1)) for m in RX_NUMERO.finditer(sem_datas)))
        if not numeros:
            out.append({"linha": linha, "erro": "Número do aluno não encontrado"})
            continue
        tipo = next((t for t, rx in TIPOS_RECONHECIDOS if rx.search(linha)), "outro")
        inicio = fim = base
        if len(datas) >= 2:
            inicio, fim = datas[0], datas[1]
        elif len(datas) == 1:
            if re.search(r"AT[ÉE]", linha, re.I):
                fim = datas[0]
            else:
                inicio = fim = datas[0]
        m_dias = RX_DIAS.search(linha)
        if m_dias and len(datas) < 2:
            fim = periodo_por_dias(inicio, m_dias.group(1))
        if fim < inicio:
            fim = inicio
        do_nome = set()
        for n in numeros:
            if alunos_por_numero.get(n):
                do_nome |= set(alunos_por_numero[n].nome_guerra.upper().split())
        palavras = [re.sub(r"\d+", "", w) for w in re.split(r"[\s,;:()]+", sem_datas) if w.upper() not in do_nome]
        palavras = [w for w in palavras if w and w.upper() not in PALAVRAS_FORA]
        detalhe = " ".join(palavras).upper()[:80]
        for numero in numeros:
            aluno = alunos_por_numero.get(numero)
            out.append({
                "linha": linha, "numero": numero, "aluno": aluno, "tipo": tipo,
                "detalhe": detalhe if len(detalhe) > 2 else "",
                "inicio": inicio, "fim": fim,
                "erro": "" if aluno else "Aluno não cadastrado (ou desligado)",
            })
    return out
