@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Сначала запусти install.bat
    pause
    exit /b 1
)

.venv\Scripts\python.exe -m pip show openpyxl >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install openpyxl
)

.venv\Scripts\python.exe changes_report.py
pause