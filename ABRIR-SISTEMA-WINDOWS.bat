@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Escalas CFAP - deixe esta janela aberta
if not exist ".venv\Scripts\python.exe" (
  echo O sistema ainda nao foi instalado. De dois cliques em INSTALAR-WINDOWS.bat primeiro.
  pause
  exit /b
)
".venv\Scripts\python.exe" iniciar.py
pause
