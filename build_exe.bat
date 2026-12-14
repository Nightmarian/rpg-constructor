@echo off
if exist ".venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
) else (
  set "PY=python"
)
echo Python: %PY%
"%PY%" -m pip install --upgrade pyinstaller keyboard pygame-ce
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "RPG-Constructor" ^
  --icon "icon\icon.ico" ^
  --paths . ^
  --add-data "assets;assets" ^
  --add-data "project;project" ^
  --add-data "icon\icon.ico;." ^
  --collect-all recap ^
  --collect-all imageio_ffmpeg ^
  --collect-all keyboard ^
  --collect-all pygame ^
  main.py
pause
