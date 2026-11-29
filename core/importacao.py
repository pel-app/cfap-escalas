"""
Importação de alunos e monitores por planilha (.xlsx ou .csv).

ALUNOS — colunas (a primeira linha é o cabeçalho; maiúsculas/acentos não importam):
    NUMERO        obrigatório (ex.: 1018)
    NOME          obrigatório: nome de guerra (ex.: YONE)
    PELOTAO       opcional: se vazio, vem do número (1018 → 10º pelotão)
    NOME COMPLETO opcional

MONITORES — colunas:
    POSTO         obrigatório (ex.: SD PM, CB PM, 3º SGT PM)
    NOME          obrigatório: nome de guerra
    GRADE         obrigatório: A, B, C, D ou E (expediente)
    MATRICULA     opcional

Linhas com número/matrícula já cadastrados são ATUALIZADAS (não duplicam).
"""

import csv
import io
import unicodedata

from django.db import transaction

from alunos.models import Aluno, Pelotao, pelotao_do_numero
from monitores.models import Monitor

from .models import registrar


def _norm(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return " ".join(texto.upper().replace("_", " ").split())


def ler_planilha(arquivo):
    """Devolve lista de dicionários {COLUNA NORMALIZADA: valor}."""
    nome = (arquivo.name or "").lower()
    if nome.endswith(".xlsx"):
        from openpyxl import load_workbook

        wb = load_workbook(arquivo, read_only=True, data_only=True)
        linhas = list(wb.active.iter_rows(values_only=True))
    elif nome.endswith(".csv"):
        bruto = arquivo.read()
        try:
            texto = bruto.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = bruto.decode("latin-1")
        dialeto = csv.Sniffer().sniff(texto[:2000], delimiters=";,\t") if texto.strip() else csv.excel
        linhas = list(csv.reader(io.StringIO(texto), dialeto))
    else:
        raise ValueError("Envie um arquivo .xlsx (Excel) ou .csv.")
    linhas = [l for l in linhas if l and any(str(c or "").strip() for c in l)]
    if not linhas:
        raise ValueError("A planilha está vazia.")
    cab = [_norm(c) for c in linhas[0]]
    return [dict(zip(cab, [("" if c is None else str(c).strip()) for c in l])) for l in linhas[1:]]


def _inteiro(valor):
    s = "".join(ch for ch in str(valor) if ch.isdigit())
    return int(s) if s else None


def _pega(linha, *nomes):
    for n in nomes:
        if linha.get(n):
            return linha[n]
    return ""


POSTOS = {_norm(p): p for p, _ in Monitor.POSTOS}
POSTOS.update({"SD": "Sd PM", "CB": "Cb PM", "3 SGT": "3º Sgt PM", "2 SGT": "2º Sgt PM", "1 SGT": "1º Sgt PM",
               "3O SGT PM": "3º Sgt PM", "2O SGT PM": "2º Sgt PM", "1O SGT PM": "1º Sgt PM", "SUBTEN": "Subten PM",
               "SUB TEN PM": "Subten PM", "3 SGT PM": "3º Sgt PM", "2 SGT PM": "2º Sgt PM", "1 SGT PM": "1º Sgt PM"})


@transaction.atomic
def importar_alunos(arquivo, usuario=None, turma=""):
    linhas = ler_planilha(arquivo)
    criados = atualizados = 0
    erros = []
    for i, l in enumerate(linhas, start=2):
        numero = _inteiro(_pega(l, "NUMERO", "NUM", "N", "NO", "Nº"))
        nome = _pega(l, "NOME", "NOME DE GUERRA", "NOME GUERRA").upper()
        if not numero or not nome:
            erros.append(f"linha {i}: falta número ou nome")
            continue
        pel_num = _inteiro(_pega(l, "PELOTAO", "PEL")) or pelotao_do_numero(numero)
        pelotao, _ = Pelotao.objects.get_or_create(numero=pel_num, defaults={"turma": turma})
        _, criado = Aluno.objects.update_or_create(numero=numero, defaults={
            "nome_guerra": nome, "pelotao": pelotao, "ativo": True,
            **({"nome_completo": _pega(l, "NOME COMPLETO").upper()} if _pega(l, "NOME COMPLETO") else {}),
        })
        criados += criado
        atualizados += not criado
    registrar(usuario, f"Importação de alunos: {criados} incluídos, {atualizados} atualizados, {len(erros)} linhas com erro", "cadastro")
    return criados, atualizados, erros


@transaction.atomic
def importar_monitores(arquivo, usuario=None):
    linhas = ler_planilha(arquivo)
    criados = atualizados = 0
    erros = []
    for i, l in enumerate(linhas, start=2):
        posto = POSTOS.get(_norm(_pega(l, "POSTO", "POSTO GRADUACAO", "GRADUACAO")))
        nome = _pega(l, "NOME", "NOME DE GUERRA").upper()
        grade = _norm(_pega(l, "GRADE"))[:1]
        if grade == "X":
            grade = "E"
        mat = _pega(l, "MATRICULA", "RG")
        if not posto or not nome or grade not in "ABCDE" or not grade:
            erros.append(f"linha {i}: confira posto, nome e grade (A, B, C, D ou E)")
            continue
        busca = {"matricula": mat} if mat else {"nome_guerra": nome, "posto": posto}
        _, criado = Monitor.objects.update_or_create(**busca, defaults={
            "posto": posto, "nome_guerra": nome, "grade": grade, "matricula": mat, "ativo": True,
        })
        criados += criado
        atualizados += not criado
    registrar(usuario, f"Importação de monitores: {criados} incluídos, {atualizados} atualizados, {len(erros)} linhas com erro", "cadastro")
    return criados, atualizados, erros


# ============================================================================
# Alunos a partir de DOCUMENTOS (PDF, Word, texto) — com prévia antes de salvar
# ============================================================================

import re
import zipfile

# "AL SD PM 1018 YONE", "AL. SD. PM 602 - MANON", "AL SD PM 2030 CARLOS DANIEL"
PADRAO_PREFIXO = re.compile(
    r"\bAL\.?\s*SD\.?\s*PM\.?\s*(?:N[º°O]?\.?\s*)?(\d{3,5})\s*[-–—:]?\s*"
    r"([A-ZÀ-ÖØ-Ý][A-ZÀ-ÖØ-Ý'’.\- ]*?)"
    r"(?=\s*(?:\bAL\.?\s*SD|[/|;,()\d]|\s{2,}|\n|$))",
    re.IGNORECASE,
)
# lista simples: "1018 YONE" ou "1018 - YONE" (uma por linha)
PADRAO_LINHA = re.compile(r"^\s*(\d{3,5})\s*[-–—.;:,]?\s*([A-Za-zÀ-ÖØ-öø-ý][A-Za-zÀ-ÖØ-öø-ý'’.\- ]{1,60}?)\s*$", re.MULTILINE)
PALAVRAS_FORA = {"HORÁRIO", "HORARIO", "SOBREAVISO", "ALUNO", "ALUNOS", "PELOTÃO", "PELOTAO", "CIA", "ESCALADO"}


def extrair_texto(arquivo):
    """Texto de um PDF, Word (.docx) ou arquivo de texto."""
    nome = (arquivo.name or "").lower()
    if nome.endswith(".pdf"):
        from pypdf import PdfReader

        leitor = PdfReader(arquivo)
        return "\n".join((p.extract_text() or "") for p in leitor.pages)
    if nome.endswith(".docx"):
        with zipfile.ZipFile(arquivo) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
        xml = re.sub(r"</w:p>|</w:tc>|<w:br/>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    if nome.endswith(".odt"):
        with zipfile.ZipFile(arquivo) as z:
            xml = z.read("content.xml").decode("utf-8", "ignore")
        xml = re.sub(r"</text:p>|</text:h>|</table:table-cell>|<text:line-break/>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    if nome.endswith(".doc"):
        # Word antigo (97-2003): o texto fica gravado em UTF-16 ou em Latin-1 dentro do arquivo
        bruto = arquivo.read()
        partes = [bruto.decode("utf-16-le", "ignore"), bruto.decode("cp1252", "ignore")]
        return "\n".join(re.sub(r"[^\w\s.,;:/()ºª°'’\-–]", "\n", p) for p in partes)
    if nome.endswith((".txt", ".csv")):
        bruto = arquivo.read()
        try:
            return bruto.decode("utf-8-sig")
        except UnicodeDecodeError:
            return bruto.decode("latin-1")
    raise ValueError("Envie um documento PDF, Word (.doc/.docx), LibreOffice (.odt) ou texto (.txt). Para planilhas, use a importação de planilha.")


def _limpar_nome(nome):
    nome = re.sub(r"\s+", " ", nome.replace("’", "'")).strip(" .-–—").upper()
    palavras = nome.split(" ")
    while palavras and palavras[-1] in PALAVRAS_FORA:
        palavras.pop()
    return " ".join(palavras)


def extrair_alunos(texto):
    """Procura alunos no texto. Devolve [{numero, nome, pelotao, situacao, atual}] sem repetir número."""
    achados = [(int(n), _limpar_nome(nm)) for n, nm in PADRAO_PREFIXO.findall(texto)]
    if not achados:
        achados = [(int(n), _limpar_nome(nm)) for n, nm in PADRAO_LINHA.findall(texto)]
    vistos, resultado = set(), []
    for numero, nome in achados:
        if numero in vistos or not nome or len(nome) < 2:
            continue
        vistos.add(numero)
        resultado.append({"numero": numero, "nome": nome, "pelotao": pelotao_do_numero(numero)})
    existentes = {a.numero: a for a in Aluno.objects.filter(numero__in=vistos)}
    for r in resultado:
        atual = existentes.get(r["numero"])
        r["atual"] = atual.nome_guerra if atual else ""
        r["situacao"] = "novo" if not atual else ("igual" if atual.nome_guerra == r["nome"] else "alterado")
    return sorted(resultado, key=lambda r: r["numero"])


@transaction.atomic
def salvar_alunos(linhas, usuario=None, turma="", origem="documento"):
    """Grava a lista confirmada na prévia: [{numero, nome}]."""
    criados = atualizados = 0
    for l in linhas:
        pelotao, _ = Pelotao.objects.get_or_create(numero=pelotao_do_numero(l["numero"]), defaults={"turma": turma})
        _, criado = Aluno.objects.update_or_create(
            numero=l["numero"], defaults={"nome_guerra": l["nome"].upper(), "pelotao": pelotao, "ativo": True}
        )
        criados += criado
        atualizados += not criado
    registrar(usuario, f"Importação de alunos por {origem}: {criados} incluídos, {atualizados} atualizados", "cadastro")
    return criados, atualizados
