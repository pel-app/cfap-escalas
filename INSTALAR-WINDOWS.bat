@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Instalar - Escalas CFAP
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 instalar.py
  goto fim
)
where python >nul 2>nul
if %errorlevel%==0 (
  python instalar.py
  goto fim
)
echo.
echo O Python nao esta instalado neste computador.
echo 1) Abra https://www.python.org/downloads/ e baixe o Python.
echo 2) Na instalacao, MARQUE a opcao "Add python.exe to PATH".
echo 3) Depois de instalar, de dois cliques neste arquivo de novo.
pause
:fim
