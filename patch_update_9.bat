@echo off
chcp 65001 >nul
cd /d "%~dp0"
python patch_update_9.py
echo.
pause
