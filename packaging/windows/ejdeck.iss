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

[CustomMessages]
pt.DriverUsb=Instalar o driver USB do deck (FTDI e CH340; pede permissão de administrador)
en.DriverUsb=Install the deck's USB driver (FTDI and CH340; asks for administrator permission)
pt.InstalandoDriver=Instalando o driver USB do deck...
en.InstalandoDriver=Installing the deck's USB driver...

[Tasks]
Name: "desktop"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "driverusb"; Description: "{cm:DriverUsb}"

[Files]
Source: "..\..\dist\EJDECK\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
; drivers oficiais do FTDI e do CH340 (o Windows nem sempre baixa sozinho; sem eles o deck não vira porta COM)
Source: "drivers\*"; DestDir: "{app}\drivers"; Flags: recursesubdirs ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\EJ//DECK"; Filename: "{app}\EJDECK.exe"
Name: "{autodesktop}\EJ//DECK"; Filename: "{app}\EJDECK.exe"; Tasks: desktop

[Run]
; só este passo pede administrador (runas). Fora das atualizações silenciosas: o driver já ficou instalado da 1ª vez.
Filename: "{code:PnpUtil}"; Parameters: "/add-driver ""{app}\drivers\*.inf"" /subdirs /install"; Verb: runas; StatusMsg: "{cm:InstalandoDriver}"; Flags: shellexec runhidden waituntilterminated; Tasks: driverusb; Check: not WizardSilent
Filename: "{app}\EJDECK.exe"; Description: "{cm:LaunchProgram,EJ//DECK}"; Flags: nowait postinstall

[Code]
// o instalador é 32 bits: no Windows 64 bits o pnputil de verdade fica no System32 "nativo"
function PnpUtil(Param: String): String;
begin
  if IsWin64 then
    Result := ExpandConstant('{sysnative}\pnputil.exe')
  else
    Result := ExpandConstant('{sys}\pnputil.exe');
end;
