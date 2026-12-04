@echo off
cd /d "%~dp0"
set PY=python
python --version >nul 2>nul
if errorlevel 1 set PY=py
%PY% -m pip install flask
echo.
echo Abrindo o programa no seu navegador... (nao feche esta janela)
%PY% app.py
echo.
echo Se apareceu algum erro acima, copie e mande pra mim.
pause
