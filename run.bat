@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title HuquqBor
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONHOME="
set "PYTHONPATH="
if not exist "launcher.py" (
    echo Не найден launcher.py. Распакуйте архив проекта полностью.
    goto fail
)
echo [1/4] Проверка Python и виртуального окружения...
call :valid ".venv\Scripts\python.exe"
if not errorlevel 1 goto ready
if exist ".venv\Scripts\python.exe" (
    echo Окружение .venv повреждено или устарело. Переименуйте папку .venv и повторите запуск.
    goto fail
)
call :findPython
if defined HB_PY goto create
echo Нужен Python 3.11 или новее. Устанавливаем Python 3.13 для текущего пользователя...
where winget.exe >nul 2>&1 || goto manual
winget.exe install --id Python.Python.3.13 --exact --source winget --scope user --silent
call :findPython
if not defined HB_PY goto manual
:create
echo Создание локального окружения .venv...
"%HB_PY%" -m venv .venv
if errorlevel 1 (
    echo Не удалось создать окружение. Проверьте права на запись и свободное место.
    goto fail
)
:ready
".venv\Scripts\python.exe" -u launcher.py
if errorlevel 1 goto fail
popd
exit /b 0

:findPython
set "HB_PY="
for %%V in (313 314 312 311) do (
    call :valid "%USERPROFILE%\AppData\Local\Programs\Python\Python%%V\python.exe"
    if defined HB_PY exit /b 0
    call :valid "%ProgramFiles%\Python%%V\python.exe"
    if defined HB_PY exit /b 0
)
for /f "delims=" %%P in ('where python.exe 2^>nul ^| findstr /i /v "WindowsApps"') do (
    call :valid "%%P"
    if defined HB_PY exit /b 0
)
for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do call :valid "%%P"
exit /b 0

:valid
if not exist "%~1" exit /b 1
"%~1" -c "import sys,venv;sys.exit(sys.version_info[:2] < (3,11))" >nul 2>&1
if errorlevel 1 exit /b 1
set "HB_PY=%~1"
exit /b 0

:manual
echo Python не найден. Установите Python 3.11 или новее с https://www.python.org/downloads/windows/
echo Затем повторно откройте run.bat.
:fail
echo Запуск HuquqBor остановлен. Сведения об ошибке указаны выше.
pause
popd
exit /b 1
