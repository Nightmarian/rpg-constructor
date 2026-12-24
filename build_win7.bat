@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Сборка версии для Windows 7 (Python 3.8) ===
py -3.12 tools\make_win7.py
if errorlevel 1 (
  echo.
  echo Конвертер остановился. Если выше список мест, исправь их в основном проекте.
  echo Если выше ошибка Python, скопируй её текст.
  pause
  exit /b 1
)
cd build_win7
py -3.8 -m venv .venv
if not exist ".venv\Scripts\python.exe" (
  echo.
  echo Не найден Python 3.8. Установи Python 3.8.10 с python.org и запусти снова.
  pause
  exit /b 1
)
set PY=.venv\Scripts\python.exe
"%PY%" -c "import tkinter" 2>nul
if errorlevel 1 (
  echo.
  echo В Python 3.8 нет tkinter. Переустанови Python 3.8.10 с галочкой tcl/tk.
  pause
  exit /b 1
)
"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto fail
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
"%PY%" -m pip install --only-binary=:all: "miniaudio==1.51"
if errorlevel 1 echo [!] miniaudio не установилась. Звук в этой сборке пойдёт через pygame, громкость будет целыми ступенями.
"%PY%" -m pip install pyinstaller
if errorlevel 1 goto fail
"%PY%" -m PyInstaller RPG-Constructor.spec --noconfirm
if errorlevel 1 goto fail
"%PY%" -m PyInstaller RPG-Player.spec --noconfirm
if errorlevel 1 goto fail
echo.
echo Готово. Версия для Windows 7: build_win7\dist
pause
exit /b 0
:fail
echo.
echo Сборка не удалась. Скопируй текст ошибки выше.
pause
exit /b 1
