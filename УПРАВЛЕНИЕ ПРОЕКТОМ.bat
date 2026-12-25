@echo off
chcp 65001 >nul
cd /d "%~dp0"
title RPG Constructor — управление проектом

rem Возможные имена батника сборки под Windows 7 (первый найденный будет запущен)
set WIN7_NAMES=build_win7.bat build_exe_win7.bat build_win7_exe.bat make_win7.bat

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
echo  6. Запустить ask (сбор кода для чата)
echo  7. Собрать exe для Windows 7
echo  8. Выйти
echo.
echo ============================================
set /p CHOICE=Выбери номер и нажми Enter: 

if "%CHOICE%"=="1" goto REPORT
if "%CHOICE%"=="2" goto PUSH
if "%CHOICE%"=="3" goto RESTORE
if "%CHOICE%"=="4" goto BUILD
if "%CHOICE%"=="5" goto RUN
if "%CHOICE%"=="6" goto ASK
if "%CHOICE%"=="7" goto WIN7
if "%CHOICE%"=="8" exit /b 0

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
    cmd /c call "build_exe.bat"
) else (
    echo Файл build_exe.bat не найден.
    pause
)

cd /d "%~dp0"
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

:ASK
echo.
if not exist "tools\ask.py" (
    echo Файл tools\ask.py не найден.
    pause
    goto MENU
)

if exist ".venv\Scripts\python.exe" (
    start "ask" ".venv\Scripts\python.exe" tools\ask.py --watch
) else (
    start "ask" py -3 tools\ask.py --watch
)

echo Окно ask запущено отдельно. Меню можно продолжать пользоваться.
timeout /t 2 >nul
goto MENU

:WIN7
echo.
set WIN7_BAT=
for %%F in (%WIN7_NAMES%) do (
    if not defined WIN7_BAT if exist "%%F" set WIN7_BAT=%%F
)

if not defined WIN7_BAT (
    echo Не найден батник сборки под Windows 7.
    echo Искал: %WIN7_NAMES%
    echo Впиши имя своего файла в строку WIN7_NAMES в начале этого батника.
    pause
    goto MENU
)

echo Запускаю %WIN7_BAT% ...
cmd /c call "%WIN7_BAT%"

cd /d "%~dp0"
goto MENU