@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
choice /c YN /m "Вернуть файлы из последнего бэкапа _backup_wrap_*"
if errorlevel 2 goto :eof
%PY% tools\i18n_wrap.py --restore
pause
