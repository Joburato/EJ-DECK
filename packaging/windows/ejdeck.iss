; Instalador do EJ//DECK para Windows (Inno Setup). O CI compila com: iscc /DVersao=2.0.0 packaging\windows\ejdeck.iss
; Instala na pasta do usuário, sem pedir administrador.
#ifndef Versao
  #define Versao "0.0.0"
#endif

[Setup]
AppId=EJDECK
AppName=EJ//DECK
AppVersion={#Versao}
AppPublisher=EJ//DECK
DefaultDirName={localappdata}\Programs\EJDECK
DefaultGroupName=EJ//DECK
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=EJDECK-{#Versao}-windows-setup
SetupIconFile=..\..\app\icon.ico
UninstallDisplayIcon={app}\EJDECK.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktop"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\dist\EJDECK\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\EJ//DECK"; Filename: "{app}\EJDECK.exe"
Name: "{autodesktop}\EJ//DECK"; Filename: "{app}\EJDECK.exe"; Tasks: desktop

[Run]
Filename: "{app}\EJDECK.exe"; Description: "{cm:LaunchProgram,EJ//DECK}"; Flags: nowait postinstall skipifsilent
