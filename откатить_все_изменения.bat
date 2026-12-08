@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ВНИМАНИЕ: все несохранённые изменения будут удалены.
set /p CONFIRM=Введите ДА для отката: 

if /i "%CONFIRM%"=="ДА" (
    git restore .
    echo Изменения отменены.
) else (
    echo Отмена не выполнена.
)

pause