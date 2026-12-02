"""
Prepara o sistema num servidor online (ex.: PythonAnywhere, grátis) — veja COLOCAR-ONLINE.md.

Uso, no console Bash do servidor, dentro da pasta do sistema:
    python3.13 preparar_servidor.py            # primeira vez (cria tudo e pede o usuário administrador)
    python3.13 preparar_servidor.py atualizar  # depois de baixar uma versão nova (git pull)

Não apaga nada: os dados (banco e brasões) ficam em ~/cfap-dados, fora da pasta do código.
"""

import getpass
import os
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


def banco(primeira_vez):
    py = python_do_venv()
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


def main():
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
