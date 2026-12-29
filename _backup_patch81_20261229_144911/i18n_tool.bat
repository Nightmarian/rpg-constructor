@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" tools\i18n_tool.py %*
) else (
    python tools\i18n_tool.py %*
)
pause
