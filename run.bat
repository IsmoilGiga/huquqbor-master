@echo off
chcp 65001 >nul
title HuquqBor
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Virtual muhit yaratilmoqda...
  py -3 -m venv .venv || python -m venv .venv
)
.venv\Scripts\python manage.py run
pause
