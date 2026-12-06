@echo off
python -m pip install --upgrade pyinstaller keyboard
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "RPG-Constructor" ^
  --icon "icon\icon.ico" ^
  --paths . ^
  --add-data "assets;assets" ^
  --add-data "project;project" ^
  --add-data "icon\icon.ico;." ^
  --collect-all recap ^
  --collect-all imageio_ffmpeg ^
  --collect-all keyboard ^
  main.py
pause
