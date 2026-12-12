"""
Prepara o sistema num servidor online (ex.: PythonAnywhere, grátis) — veja COLOCAR-ONLINE.md.

Uso, no console Bash do servidor, dentro da pasta do sistema:
    python3.13 preparar_servidor.py            # primeira vez (cria tudo e pede o usuário administrador)
    python3.13 preparar_servidor.py atualizar  # depois de baixar uma versão nova (git pull)
    python3.13 preparar_servidor.py voltar-copia  # voltar o banco para uma cópia de segurança (pergunta qual)

Não apaga nada: os dados (banco e brasões) ficam em ~/cfap-dados, fora da pasta do código.
"""

import getpass
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parent
HOME = Path.home()
VENV = HOME / ".venvs" / "cfap"
DADOS = HOME / "cfap-dados"
ENV = PASTA / ".env"


def rodar(*cmd, **kw):
    print("  →", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, cwd=PASTA, **kw)


def python_do_venv():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def endereco():
    usuario = os.environ.get("USER") or getpass.getuser()
    dominio = os.environ.get("CFAP_DOMINIO") or f"{usuario}.pythonanywhere.com"
    return usuario, dominio


def criar_env():
    usuario, dominio = endereco()
    if ENV.exists():
        print(f"  {ENV.name} já existe (mantido).")
        return
    DADOS.mkdir(exist_ok=True)
    ENV.write_text("\n".join([
        "# Configurações do servidor online (NÃO enviar ao GitHub)",
        f"CFAP_SECRET_KEY={secrets.token_urlsafe(50)}",
        "CFAP_DEBUG=0",
        f"CFAP_ALLOWED_HOSTS={dominio}",
        f"CFAP_ORIGENS=https://{dominio}",
        f"CFAP_DB_PATH={DADOS / 'db.sqlite3'}",
        f"CFAP_ARQUIVOS={DADOS / 'arquivos'}",
        "# dias que o celular fica conectado sem pedir a senha de novo",
        "CFAP_SESSAO_DIAS=30",
        "",
    ]), encoding="utf-8")
    ENV.chmod(0o600)
    print(f"  {ENV.name} criado (chave secreta nova; banco em {DADOS}).")


def instalar():
    if not python_do_venv().exists():
        rodar(sys.executable, "-m", "venv", VENV)
    rodar(python_do_venv(), "-m", "pip", "install", "-q", "--upgrade", "pip")
    rodar(python_do_venv(), "-m", "pip", "install", "-q", "-r", "requirements.txt")


def caminho_banco():
    m = re.search(r"^CFAP_DB_PATH=(.+)$", ENV.read_text(encoding="utf-8"), re.M) if ENV.exists() else None
    return Path(m.group(1).strip()) if m else DADOS / "db.sqlite3"


def pasta_copias():
    p = caminho_banco().parent / "copias"
    p.mkdir(parents=True, exist_ok=True)
    return p


def copiar_banco(origem, destino):
    """Cópia segura de um banco SQLite para outro (mesmo com o site aberto)."""
    import sqlite3
    a, b = sqlite3.connect(str(origem), timeout=30), sqlite3.connect(str(destino), timeout=30)
    try:
        a.backup(b)
    finally:
        b.close()
        a.close()


def guardar_antes(motivo):
    """Guarda o banco atual antes de uma mudança (atualizar / voltar cópia). Mantém as 5 últimas de cada tipo."""
    from datetime import datetime
    db = caminho_banco()
    if not db.exists():
        return None
    pasta = pasta_copias()
    destino = pasta / f"antes-de-{motivo}-{datetime.now():%Y-%m-%d-%Hh%M%S}.sqlite3"
    copiar_banco(db, destino)
    for velha in sorted(pasta.glob(f"antes-de-{motivo}-*.sqlite3"), reverse=True)[5:]:
        velha.unlink()
    print(f"  Cópia de segurança guardada: {destino.name}")
    return destino


def voltar_copia():
    db = caminho_banco()
    pasta = pasta_copias()
    copias = sorted(pasta.glob("*.sqlite3"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not copias:
        print("Nenhuma cópia encontrada em", pasta)
        return
    print("Cópias guardadas (a mais nova primeiro):")
    for i, f in enumerate(copias, 1):
        print(f"  {i:>2}. {f.name}")
    escolha = input("\nDigite o número da cópia que quer voltar (ou Enter para cancelar): ").strip()
    if not escolha.isdigit() or not 1 <= int(escolha) <= len(copias):
        print("Cancelado. Nada mudou.")
        return
    f = copias[int(escolha) - 1]
    if input(f"Voltar o sistema para '{f.name}'? Digite SIM para confirmar: ").strip().upper() != "SIM":
        print("Cancelado. Nada mudou.")
        return
    guardar_antes("voltar")
    copiar_banco(f, db)
    recarregar()
    print(f"Pronto: o sistema voltou para '{f.name}'. O que estava antes ficou guardado em {pasta}.")


def banco(primeira_vez):
    py = python_do_venv()
    if not primeira_vez:
        guardar_antes("atualizar")
    rodar(py, "manage.py", "migrate", "--noinput")
    rodar(py, "manage.py", "configurar_inicial")
    rodar(py, "manage.py", "collectstatic", "--noinput", "-v0")
    rodar(py, "manage.py", "check", "--deploy", "--fail-level", "ERROR")
    if primeira_vez:
        print("\nCrie agora o seu usuário ADMINISTRADOR (guarde a senha):", flush=True)
        rodar(py, "manage.py", "createsuperuser")


def recarregar():
    usuario, dominio = endereco()
    wsgi = Path("/var/www") / (dominio.replace(".", "_") + "_wsgi.py")
    if wsgi.exists():
        wsgi.touch()   # no PythonAnywhere, mexer no arquivo WSGI recarrega o site
        print(f"  Site recarregado ({dominio}).")
    return usuario, dominio


def instrucoes(usuario, dominio):
    print(f"""
==========================================================================
 PRONTO. Agora, na aba "Web" do PythonAnywhere (veja COLOCAR-ONLINE.md):

 1. Virtualenv:   {VENV}
 2. Source code:  {PASTA}
 3. WSGI configuration file: apague tudo e cole estas 4 linhas:

import sys
sys.path.insert(0, "{PASTA}")
from config.wsgi import application  # noqa

 4. Static files:  URL /static/    → {PASTA / 'staticfiles'}
                   URL /arquivos/  → {DADOS / 'arquivos'}
 5. Force HTTPS: ligado.  Depois clique em "Reload".

 Endereço do sistema:  https://{dominio}
==========================================================================""")


def ligar_sistema_cfap():
    """Cria a chave da ligação com o sistema do CFAP e mostra o que passar para quem cuida de lá."""
    criar_env()
    texto = ENV.read_text(encoding="utf-8")
    m = re.search(r"^CFAP_CHAVE_SISTEMA=(\S+)", texto, re.M)
    chave = m.group(1) if m else secrets.token_urlsafe(32)
    if not m:
        texto = texto.rstrip("\n") + "\n# ligação com o sistema do CFAP (as alterações vêm de lá)\n" \
                f"CFAP_CHAVE_SISTEMA={chave}\nCFAP_SISTEMA_LIGADO=1\n"
        ENV.write_text(texto, encoding="utf-8")
    usuario, dominio = recarregar()
    print(f"""
==========================================================================
 Ligação com o sistema do CFAP PRONTA. Passe para quem cuida do sistema do CFAP:
   Endereço: https://{dominio}/api/sistema-cfap/alteracoes/
   Chave:    {chave}
   Como mandar: guia LIGAR-SISTEMA-CFAP.md (no GitHub do projeto)
 Guarde a chave em segredo. A partir de agora a tela Alterações só mostra
 o que vem do sistema do CFAP (o lançamento à mão some).
==========================================================================""")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "ligar-sistema-cfap":
        return ligar_sistema_cfap()
    if len(sys.argv) > 1 and sys.argv[1] == "voltar-copia":
        return voltar_copia()
    atualizar = len(sys.argv) > 1 and sys.argv[1] == "atualizar"
    print("Preparando o sistema de escalas do CFAP…")
    criar_env()
    instalar()
    banco(primeira_vez=not atualizar)
    usuario, dominio = recarregar()
    if not atualizar:
        instrucoes(usuario, dominio)
    else:
        print("Atualizado.")


if __name__ == "__main__":
    main()
