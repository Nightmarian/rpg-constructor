@echo off
chcp 65001 >nul
cd /d "%~dp0"

set /p MESSAGE=Введите описание изменений: 

git add .
git commit -m "%MESSAGE%"
git push origin rpg-constructor-1.0

pause