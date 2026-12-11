@echo off
setlocal
pushd "%~dp0" || goto erro
if exist "runtime\python.exe" goto portatil
py -3 -c "import sys, sqlite3; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if not errorlevel 1 goto lancador
python -c "import sys, sqlite3; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if not errorlevel 1 goto sistema
echo Use o ZIP portatil ou instale o Python 3.9 ou superior para abrir pelo codigo-fonte.
goto fechar_erro

:portatil
"runtime\python.exe" -B -u -X utf8 "interface.py" %*
goto finalizar

:lancador
py -3 -B -u -X utf8 "interface.py" %*
goto finalizar

:sistema
python -B -u -X utf8 "interface.py" %*

:finalizar
set "appStatus=%errorlevel%"
if not "%appStatus%"=="0" goto fechar_erro
popd
exit /b 0

:fechar_erro
popd

:erro
echo A calculadora nao abriu. Confira a mensagem acima e o arquivo LEIA-ME.txt.
pause
exit /b 1
