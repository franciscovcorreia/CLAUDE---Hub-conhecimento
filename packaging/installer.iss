; Instalador Windows (Inno Setup 6). Instalação por utilizador, sem privilégios de administrador.
#define AppVersion GetEnv("KH_VERSION")
#if AppVersion == ""
  #define AppVersion "0.4.0"
#endif

[Setup]
AppId={{6C1C3C62-6E1E-4D7B-9E1C-4B1E0F2A9A11}
AppName=Knowledge Hub
AppVersion={#AppVersion}
AppPublisher=Equipa de Inovação
DefaultDirName={localappdata}\Programs\KnowledgeHub
DefaultGroupName=Knowledge Hub
PrivilegesRequired=lowest
CloseApplications=yes
UsePreviousAppDir=yes
OutputDir=..\dist
OutputBaseFilename=KnowledgeHub-Instalador-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"

[Files]
Source: "..\dist\KnowledgeHub\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Knowledge Hub"; Filename: "{app}\KnowledgeHub.exe"
Name: "{autodesktop}\Knowledge Hub"; Filename: "{app}\KnowledgeHub.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Criar atalho no ambiente de trabalho"; Flags: unchecked

[Run]
Filename: "{app}\KnowledgeHub.exe"; Description: "Iniciar o Knowledge Hub"; Flags: nowait postinstall skipifsilent

; Os dados do utilizador (base de dados, configurações, cópias de segurança) ficam em %LOCALAPPDATA%\KnowledgeHub
; e NÃO são removidos na desinstalação nem na atualização. Só a pasta do programa é removida.
[UninstallDelete]
Type: dirifempty; Name: "{app}"
