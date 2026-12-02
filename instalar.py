"""Instala o sistema de escalas do CFAP neste computador (só na primeira vez).

Não precisa saber programação: dê dois cliques em INSTALAR-WINDOWS.bat (Windows)
ou INSTALAR-MAC.command (Mac). Precisa de internet só agora, para baixar as peças
gratuitas (Django e outras). Depois o sistema funciona sem internet.
"""

import os
import subprocess
import sys
import venv
from pathlib import Path

PASTA = Path(__file__).resolve().parent
VENV = PASTA / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def passo(texto):
    print("\n" + "=" * 70 + f"\n  {texto}\n" + "=" * 70, flush=True)


def rodar(*args):
    r = subprocess.run([str(PY), *args], cwd=PASTA)
    if r.returncode != 0:
        print("\n*** Algo deu errado neste passo. Tire uma foto desta tela e envie para quem cuida do sistema. ***")
        input("Aperte Enter para fechar.")
        sys.exit(1)


def main():
    if sys.version_info < (3, 10):
        print(f"Este computador tem o Python {sys.version.split()[0]}. É preciso o Python 3.10 ou mais novo (python.org).")
        input("Aperte Enter para fechar.")
        sys.exit(1)

    passo("1/4  Preparando a pasta do sistema")
    if not PY.exists():
        venv.create(VENV, with_pip=True)
    print("ok")

    passo("2/4  Baixando as peças gratuitas (pode levar alguns minutos)")
    rodar("-m", "pip", "install", "--upgrade", "pip", "-q")
    rodar("-m", "pip", "install", "-r", "requirements.txt", "-q")
    print("ok")

    passo("3/4  Criando o banco de dados e a estrutura do CFAP")
    rodar("manage.py", "migrate", "-v", "0")
    rodar("manage.py", "configurar_inicial")

    passo("4/4  Acesso")
    resp = input("Quer carregar DADOS DE EXEMPLO (alunos e nomes fictícios) só para conhecer o sistema?\n"
                 "Atenção: isso apaga alunos e escalas que já estiverem no sistema. (S/N): ").strip().upper()
    if resp.startswith("S"):
        rodar("manage.py", "carregar_exemplo")
        print("\nPara entrar: usuário  cabo  e senha  demo-cfap-2026")
        print("Quando for usar de verdade, rode o instalador de novo e responda N (e cadastre os alunos reais).")
    else:
        print("\nAgora crie o seu usuário de acesso (administrador).")
        print("Ao digitar a senha, nada aparece na tela — é normal.")
        subprocess.run([str(PY), "manage.py", "createsuperuser"], cwd=PASTA)

    passo("Pronto!  Para abrir o sistema, dê dois cliques em ABRIR-SISTEMA")
    input("Aperte Enter para fechar.")


if __name__ == "__main__":
    os.chdir(PASTA)
    main()
