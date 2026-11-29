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
