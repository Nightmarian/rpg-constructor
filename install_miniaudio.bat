@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set PY=.venv\Scripts\python.exe) else (set PY=python)
echo Python: %PY%
%PY% -m pip install miniaudio numpy
if errorlevel 1 goto fail
%PY% -c "import miniaudio, numpy; print('miniaudio и numpy установлены')"
if errorlevel 1 goto fail
echo.
echo Готово.
pause
exit /b 0
:fail
echo.
echo Не получилось. Скопируйте текст выше и пришлите ассистенту.
pause
exit /b 1
