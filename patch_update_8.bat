@echo off
chcp 65001 >nul
cd /d "%~dp0"
python patch_update_8.py
echo.
pause
