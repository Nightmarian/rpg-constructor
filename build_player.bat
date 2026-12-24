@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
) else (
  set "PY=python"
)
echo Python: %PY%
"%PY%" -m pip install --upgrade pyinstaller
if errorlevel 1 goto fail
"%PY%" -m PyInstaller --noconfirm --clean RPG-Player.spec
if errorlevel 1 goto fail
echo.
echo Готово: dist\RPG-Player.exe
echo Положи его рядом с RPG-Constructor.exe, и экспорт игры будет использовать лёгкий плеер.
pause
exit /b 0
:fail
echo.
echo Сборка не удалась. Скопируй текст ошибки выше.
pause
exit /b 1
