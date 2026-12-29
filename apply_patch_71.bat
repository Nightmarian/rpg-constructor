@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" apply_patch_71.py
) else (
    python apply_patch_71.py
)
pause
