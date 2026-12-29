@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
if not exist "_i18n_answer_en.txt" (echo Сохраните перевод в файл _i18n_answer_en.txt рядом с этим файлом. & goto :eof)
%PY% tools\i18n_tool.py import en _i18n_answer_en.txt
pause
