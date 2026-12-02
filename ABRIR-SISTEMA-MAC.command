#!/bin/bash
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "O sistema ainda não foi instalado. Abra INSTALAR-MAC.command primeiro."
  read -r -p "Aperte Enter para fechar."
  exit 1
fi
.venv/bin/python iniciar.py
