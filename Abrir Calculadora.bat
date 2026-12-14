@echo off
setlocal
title Calculadora de Metodos Numericos
pushd "%~dp0" || exit /b 1

if exist "Aplicativo\runtime\pythonw.exe" (
    start "" "Aplicativo\runtime\pythonw.exe" -B -X utf8 "Aplicativo\desktop.py" --atalho
    if errorlevel 1 goto erro
    goto fim
)
if not exist "desktop.py" goto erro
if exist "runtime\pythonw.exe" (
    start "" "runtime\pythonw.exe" -B -X utf8 "desktop.py" --atalho
    if errorlevel 1 goto erro
    goto fim
)
py -3 -c "import sqlite3,sys; sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 (
    start "" pyw -3 -B -X utf8 "desktop.py" --atalho
    if not errorlevel 1 goto fim
)
python -c "import sqlite3,sys; sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 (
    start "" pythonw -B -X utf8 "desktop.py" --atalho
    if not errorlevel 1 goto fim
)
if exist "abrir_interface.bat" (
    call abrir_interface.bat
    goto fim
)

:erro
echo Nao foi possivel abrir a calculadora.
echo Extraia o ZIP inteiro antes de abrir. Mantenha a pasta Aplicativo junto deste arquivo.
pause
popd
exit /b 1

:fim
popd
exit /b 0
