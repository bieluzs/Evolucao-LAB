; Script do Inno Setup 6 para gerar o instalador do Evolucao Lab
; Instala em %LOCALAPPDATA%\EvolucaoLab para que o Windows nunca bloqueie
; a gravacao de novos pedidos no arquivo evolucao.db na mesma pasta.

[Setup]
AppName=Evolucao - Laboratorio de Protese Dentaria
AppVersion=2.0
AppPublisher=Evolucao Lab
DefaultDirName={localappdata}\EvolucaoLab
DefaultGroupName=Evolucao Lab
OutputBaseFilename=Instalar_Evolucao_Lab
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
SetupIconFile=evolucao.ico

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; GroupDescription: "Atalhos:"; Flags: checkedonce

[Files]
Source: "dist\Evolucao.exe"; DestDir: "{app}"; Flags: ignoreversion
; onlyifdoesntexist garante que futuras atualizacoes NAO sobrescrevem o banco do seu pai
Source: "dist\evolucao.db"; DestDir: "{app}"; Flags: onlyifdoesntexist

[Icons]
Name: "{group}\Evolucao Lab"; Filename: "{app}\Evolucao.exe"
Name: "{autodesktop}\Evolucao Lab"; Filename: "{app}\Evolucao.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Evolucao.exe"; Description: "Abrir o Evolucao Lab agora"; Flags: nowait postinstall skipifsilent
