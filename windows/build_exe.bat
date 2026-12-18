@echo off
cd /d "%~dp0"

if not exist evolucao.db (
  echo [ERRO] Copie o arquivo evolucao.db para esta pasta windows\ antes de compilar.
  pause
  exit /b 1
)

set PY=python
%PY% --version >nul 2>nul
if errorlevel 1 set PY=py

if not exist evolucao.ico (
  if exist make_ico.py %PY% make_ico.py
)

set ICON_ARG=
if exist evolucao.ico set ICON_ARG=--icon=evolucao.ico

%PY% -m pip install --upgrade flask reportlab pillow pyinstaller
%PY% -m PyInstaller --noconfirm --clean --onefile --noconsole ^
  --name Evolucao ^
  %ICON_ARG% ^
  --hidden-import PIL.Image ^
  --hidden-import PIL.PngImagePlugin ^
  --add-data "templates;templates" ^
  evolucao_desktop.py

copy /Y evolucao.db dist\evolucao.db

echo.
echo ====================================================================
echo PRONTO! Executavel gerado em: windows\dist\Evolucao.exe
echo O banco evolucao.db foi copiado para: windows\dist\evolucao.db
echo Agora voce pode testar dist\Evolucao.exe ou compilar o installer.iss
echo ====================================================================
pause
