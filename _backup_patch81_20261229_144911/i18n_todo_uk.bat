@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
%PY% tools\i18n_tool.py todo uk 150
echo Откройте _i18n_todo_uk.txt и пришлите мне его содержимое.
pause
