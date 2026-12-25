@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw tools\ask.py --watch) || (start "" python tools\ask.py --watch)
