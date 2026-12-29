@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
%PY% tools\i18n_tool.py pseudo
set RPG_LANG=qq
set RPG_LOCALEDIR=%~dp0_i18n_pseudo
%PY% main.py
pause
