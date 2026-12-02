"""Abre o sistema de escalas do CFAP (dois cliques em ABRIR-SISTEMA-WINDOWS.bat ou ABRIR-SISTEMA-MAC.command).

Deixe esta janela aberta enquanto usa o sistema. Para fechar, feche a janela.
Celulares e outros computadores no MESMO Wi-Fi/rede podem abrir pelo endereço mostrado.
"""

import os
import socket
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

PASTA = Path(__file__).resolve().parent
PORTA = 8000


def ip_da_rede():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # não envia nada; só descobre o endereço desta máquina na rede
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def main():
    os.chdir(PASTA)
    ip = ip_da_rede()
    print("=" * 70)
    print("  SISTEMA DE ESCALAS DO CFAP — ligado")
    print(f"  Neste computador:  http://127.0.0.1:{PORTA}")
    if ip:
        print(f"  No celular ou outro computador (mesma rede/Wi-Fi):  http://{ip}:{PORTA}")
    print("  Deixe esta janela aberta enquanto usa. Para desligar, feche a janela.")
    print("=" * 70, flush=True)
    env = dict(os.environ, CFAP_ALLOWED_HOSTS="*")
    threading.Timer(2.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORTA}")).start()
    subprocess.run([sys.executable, "manage.py", "runserver", f"0.0.0.0:{PORTA}", "--noreload"], cwd=PASTA, env=env)


if __name__ == "__main__":
    main()
