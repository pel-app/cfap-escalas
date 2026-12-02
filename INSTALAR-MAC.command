#!/bin/bash
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo "O Python não está instalado. Baixe em https://www.python.org/downloads/ e depois abra este arquivo de novo."
  read -r -p "Aperte Enter para fechar."
  exit 1
fi
python3 instalar.py
