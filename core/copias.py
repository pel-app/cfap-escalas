"""Cópia de segurança do banco (tudo: alunos, escalas, alterações, monitores, logins e os dados da página).

- Todo dia, no primeiro acesso ao site, o sistema guarda sozinho uma cópia do banco na pasta de cópias
  (no servidor: ~/cfap-dados/copias). Ficam as dos últimos DIAS_GUARDADOS dias.
- Tela "Cópias" (só administrador): baixar a cópia de agora ou uma dos dias anteriores, com um toque.
- Voltar uma cópia: no console do servidor, `python3.13 preparar_servidor.py voltar-copia` (pergunta qual).
  Antes de voltar, o banco atual também é guardado, para não perder nada.
"""

import os
import re
import sqlite3
import tempfile
from datetime import date
from pathlib import Path

from django.conf import settings

DIAS_GUARDADOS = 14
NOME_DIA = re.compile(r"^cfap-(\d{4}-\d{2}-\d{2})\.sqlite3$")


def banco():
    return Path(settings.DATABASES["default"]["NAME"])


def pasta():
    p = Path(getattr(settings, "CFAP_COPIAS", "") or banco().parent / "copias")
    p.mkdir(parents=True, exist_ok=True)
    return p


def copiar(destino):
    """Copia o banco aberto para `destino` de forma segura (mesmo com gente usando o site)."""
    destino = Path(destino)
    tmp = destino.with_name(destino.name + ".parcial")
    origem = sqlite3.connect(f"file:{banco()}?mode=ro", uri=True, timeout=20)
    try:
        alvo = sqlite3.connect(tmp)
        try:
            origem.backup(alvo)
        finally:
            alvo.close()
    finally:
        origem.close()
    os.replace(tmp, destino)
    return destino


def lista():
    """Cópias guardadas, da mais nova para a mais velha: [{nome, dia, tamanho}]."""
    itens = []
    for f in pasta().glob("cfap-*.sqlite3"):
        m = NOME_DIA.match(f.name)
        if m:
            itens.append({"nome": f.name, "dia": date.fromisoformat(m.group(1)), "tamanho": f.stat().st_size})
    return sorted(itens, key=lambda x: x["dia"], reverse=True)


def caminho(nome):
    """Arquivo de uma cópia pelo nome (só os nomes das cópias diárias; nada fora da pasta)."""
    if not NOME_DIA.match(str(nome or "")):
        return None
    f = pasta() / nome
    return f if f.is_file() else None


_feita_em = {"dia": None}


def copia_do_dia(hoje=None):
    """Guarda a cópia de hoje, se ainda não existe, e apaga as mais velhas. Barato: checa uma vez por dia."""
    hoje = hoje or date.today()
    if _feita_em["dia"] == hoje or not banco().exists():
        return None
    destino = pasta() / f"cfap-{hoje.isoformat()}.sqlite3"
    feita = None
    if not destino.exists():
        feita = copiar(destino)
    for velha in lista()[DIAS_GUARDADOS:]:
        (pasta() / velha["nome"]).unlink(missing_ok=True)
    _feita_em["dia"] = hoje
    return feita


def copia_agora():
    """Bytes de uma cópia feita neste momento (para baixar)."""
    fd, nome = tempfile.mkstemp(suffix=".sqlite3", dir=pasta())
    os.close(fd)
    try:
        copiar(nome)
        return Path(nome).read_bytes()
    finally:
        Path(nome).unlink(missing_ok=True)


class CopiaDoDia:
    """Middleware: no primeiro acesso de cada dia, guarda a cópia do banco. Se falhar, o site segue normal."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if _feita_em["dia"] != date.today():
            try:
                copia_do_dia()
            except Exception:  # cópia nunca derruba o site
                import logging
                logging.getLogger(__name__).exception("cópia do dia falhou")
                _feita_em["dia"] = date.today()
        return self.get_response(request)
