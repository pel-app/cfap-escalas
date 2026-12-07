"""Ponte página → sistema completo (/escala/), no mesmo site.

O que é subido na página (lista de alunos, lista dos oficiais, dos adjuntos e dos monitores, na aba
"Servidores do serviço interno") passa sozinho para o sistema completo:
- alunos: cadastrados/atualizados pelo número; quem saiu da lista da página fica inativo (não é apagado);
- monitores (com grade A/B na lista): cadastrados/atualizados pelo posto e nome;
- Oficial de Dia e Adjunto: o rodízio da página (mesma conta de rodUm em pagina-online/escala.html)
  preenche a escala do dia quando ela está em branco.
Roda ao abrir a Escala e ao gerar um dia; só refaz quando os dados da página mudam."""

import re
from datetime import date, timedelta

from django.db import transaction

from .models import DocPagina

_visto = {}  # versão dos documentos já trazidos (por processo)


def _doc(ident):
    d = DocPagina.objects.filter(col="cfap", ident=ident, apagado=False).only("dados", "versao").first()
    return (d.dados or {}, d.versao) if d and isinstance(d.dados, dict) else ({}, None)


def sincronizar():
    alunos, va = _doc("alunos")
    serv, vs = _doc("servico")
    if va is not None and _visto.get("alunos") != va:
        _alunos(alunos.get("lista") or [])
        _visto["alunos"] = va
    if vs is not None and _visto.get("servico") != vs:
        _monitores(serv.get("lista") or [])
        _visto["servico"] = vs


@transaction.atomic
def _alunos(lista):
    from alunos.models import Aluno, Pelotao, pelotao_do_numero

    pag = {}
    for x in lista:
        try:
            n, nome = int(x[0]), str(x[1]).strip().upper()[:60]
        except (TypeError, ValueError, IndexError):
            continue
        if n > 0 and nome:
            pag[n] = (nome, not (len(x) > 2 and x[2] == 0))
    if not pag:
        return  # lista vazia na página: não mexe no sistema completo
    atuais = {a.numero: a for a in Aluno.objects.all()}
    pelotoes = {p.numero: p for p in Pelotao.objects.all()}
    for n, (nome, ativo) in pag.items():
        a = atuais.get(n)
        if a is None:
            num_pel = pelotao_do_numero(n)
            if num_pel not in pelotoes:
                pelotoes[num_pel] = Pelotao.objects.create(numero=num_pel)
            Aluno.objects.create(numero=n, nome_guerra=nome, pelotao=pelotoes[num_pel], ativo=ativo)
        elif (a.nome_guerra, a.ativo) != (nome, ativo):
            a.nome_guerra, a.ativo = nome, ativo
            a.save(update_fields=["nome_guerra", "ativo"])
    Aluno.objects.filter(ativo=True).exclude(numero__in=list(pag)).update(ativo=False)


# início do nome na página → posto do sistema completo
POSTOS = [(r"1\s*[º°O]?\s*TEN", "1º Ten PM"), (r"2\s*[º°O]?\s*TEN", "2º Ten PM"), (r"SUB\s*-?\s*TEN|S\s*TEN", "Subten PM"),
          (r"1\s*[º°O]?\s*SGT", "1º Sgt PM"), (r"2\s*[º°O]?\s*SGT", "2º Sgt PM"), (r"3\s*[º°O]?\s*SGT", "3º Sgt PM"),
          (r"CB", "Cb PM"), (r"SD", "Sd PM")]


def _posto_nome(texto):
    t = " ".join(str(texto or "").upper().split())
    for rx, posto in POSTOS:
        m = re.match(rf"(?:{rx})\b\.?\s*(?:PM|QOPM|QPMP\S*)?\s+(.+)$", t)
        if m:
            return posto, m.group(1).strip()[:60]
    return None, None


@transaction.atomic
def _monitores(lista):
    from monitores.models import Monitor

    for m in lista:
        grade = str((m or {}).get("grade") or "").upper()[:1]
        if grade not in ("A", "B"):
            continue  # o sistema completo organiza os monitores por grade
        posto, nome = _posto_nome(m.get("nome"))
        if not posto or not nome:
            continue
        Monitor.objects.update_or_create(posto=posto, nome_guerra=nome, defaults={"grade": grade, "ativo": True})


# ----- rodízio de Oficial de Dia e Adjunto (igual a rodUm da página) -----
CHAVE = {"of": "listaOf", "adj": "listaAdj"}


def _conta(d, filtro):
    w = d.weekday()
    return w < 5 if filtro == "uteis" else w >= 5 if filtro == "fds" else True


def _passo(a, b, filtro):
    if filtro == "todos":
        return (b - a).days
    i = 0
    while not _conta(a, filtro) and i < 7:
        a += timedelta(days=1)
        i += 1
    if a == b:
        return 0
    passo, n, d = (1 if b > a else -1), 0, a
    while d != b:
        d += timedelta(days=passo)
        if _conta(d, filtro):
            n += passo
    return n


def _um(serv, q, d):
    lista = serv.get(CHAVE[q]) or []
    r = (serv.get("rodizio") or {}).get(q) or {}
    c = {"modo": "ordem", "primeiro": 0, "dias": "todos", **r}
    ini = str(r.get("inicio") or ((serv.get("docs") or {}).get(CHAVE[q]) or {}).get("em") or "")[:10] or "2026-12-07"
    try:
        ini = date.fromisoformat(ini)
    except ValueError:
        ini = date(2026, 12, 7)
    if c["modo"] == "nao" or not lista or not _conta(d, c["dias"]):
        return ""
    try:
        primeiro = int(c.get("primeiro") or 0)
    except (TypeError, ValueError):
        primeiro = 0
    return str(lista[(primeiro + _passo(ini, d, c["dias"])) % len(lista)].get("nome") or "")


def oficial_adjunto(d):
    """(Oficial de Dia, Adjunto) da página para a data: o que foi lançado à mão no dia, senão o rodízio."""
    serv, _ = _doc("servico")
    if not serv:
        return "", ""
    manual = (serv.get("oficiais") or {}).get(d.isoformat()) or {}
    return ((manual.get("oficial") or _um(serv, "of", d)).upper()[:80],
            (manual.get("adjunto") or _um(serv, "adj", d)).upper()[:80])


def preencher_oficial(escala):
    """Escala em branco no Oficial de Dia/Adjunto → completa com a página. Devolve True se mudou."""
    if escala is None or (escala.oficial_dia and escala.adjunto):
        return False
    of, adj = oficial_adjunto(escala.data)
    mudou = False
    if of and not escala.oficial_dia:
        escala.oficial_dia, mudou = of, True
    if adj and not escala.adjunto:
        escala.adjunto, mudou = adj, True
    if mudou:
        escala.save(update_fields=["oficial_dia", "adjunto"])
    return mudou
