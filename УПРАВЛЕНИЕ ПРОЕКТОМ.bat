@echo off
chcp 65001 >nul
cd /d "%~dp0"
title RPG Constructor — управление проектом

:MENU
cls
echo ============================================
echo            RPG CONSTRUCTOR
echo ============================================
echo.
echo  1. Показать изменения и открыть Excel-отчёт
echo  2. Сохранить изменения и отправить на GitHub
echo  3. Откатить ВСЕ несохранённые изменения
echo  4. Собрать exe
echo  5. Запустить редактор
echo  6. Выйти
echo.
echo ============================================
set /p CHOICE=Выбери номер и нажми Enter: 

if "%CHOICE%"=="1" goto REPORT
if "%CHOICE%"=="2" goto PUSH
if "%CHOICE%"=="3" goto RESTORE
if "%CHOICE%"=="4" goto BUILD
if "%CHOICE%"=="5" goto RUN
if "%CHOICE%"=="6" exit /b 0

goto MENU

:REPORT
echo.
echo Обновляю Excel-отчёт...
if not exist ".venv\Scripts\python.exe" (
    echo Сначала нужно запустить install.bat
    pause
    goto MENU
)

.venv\Scripts\python.exe -m pip show openpyxl >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install openpyxl
)

.venv\Scripts\python.exe changes_report.py

if exist "Мои изменения.xlsx" (
    start "" "Мои изменения.xlsx"
)

echo.
pause
goto MENU

:PUSH
echo.
echo === Текущие изменения ===
git status --short
echo.

set /p MESSAGE=Напиши, что ты сделал: 

if "%MESSAGE%"=="" (
    echo Описание обязательно.
    pause
    goto MENU
)

git add .
git commit -m "%MESSAGE%"

if errorlevel 1 (
    echo Не удалось сделать коммит.
    pause
    goto MENU
)

git push origin rpg-constructor-1.0

if errorlevel 1 (
    echo Не удалось отправить изменения на GitHub.
) else (
    echo Изменения отправлены на GitHub.
)

echo.
pause
goto MENU

:RESTORE
echo.
echo ВНИМАНИЕ!
echo Это удалит ВСЕ несохранённые изменения.
echo Вернутся файлы к последнему коммиту.
echo.
set /p CONFIRM=Напиши ДА, чтобы откатить: 

if /i "%CONFIRM%"=="ДА" (
    git restore .
    echo Изменения отменены.
) else (
    echo Отмена не выполнена.
)

echo.
pause
goto MENU

:BUILD
echo.
if not exist ".venv\Scripts\python.exe" (
    echo Сначала нужно запустить install.bat
    pause
    goto MENU
)

if exist "build_exe.bat" (
    call "build_exe.bat"
) else (
    echo Файл build_exe.bat не найден.
    pause
)

goto MENU

:RUN
echo.
if not exist ".venv\Scripts\python.exe" (
    echo Сначала нужно запустить install.bat
    pause
    goto MENU
)

.venv\Scripts\python.exe main.py
pause
goto MENU