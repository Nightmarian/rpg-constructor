@echo off
chcp 65001 >nul
cd /d "%~dp0"
python patch_update_6.py
echo.
pause
