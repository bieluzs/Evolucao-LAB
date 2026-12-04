@echo off
cd /d "%~dp0"
set PY=python
python --version >nul 2>nul
if errorlevel 1 set PY=py
%PY% -m pip install flask pyinstaller
%PY% -m PyInstaller --onefile --noconsole --name Evolucao app.py
copy /Y evolucao.db dist\evolucao.db
echo.
echo PRONTO: dist\Evolucao.exe (deixe o evolucao.db na mesma pasta do .exe)
pause
