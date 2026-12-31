; Inno Setup 6 - ValoraMas Preciadores
#ifndef AppVersion
  #define AppVersion "2.5.8"
#endif
#define AppName "ValoraMas Preciadores"
#define AppExe "ValoraMas_Preciadores.exe"
#define SourceDir "dist\ValoraMas_Preciadores"

[Setup]
AppId={{89C2D162-FCC0-4C24-A5AA-22BE710DADA0}}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Valora Más
DefaultDirName={localappdata}\Programs\ValoraMas_Preciadores
DefaultGroupName=ValoraMas Preciadores
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist\installer
OutputBaseFilename=ValoraMas_Preciadores-Setup-{#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
UsePreviousTasks=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"; Flags: checkedonce

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "dropdown_options.json,update_config.json,.desktop_shortcut.json,pdf_error.log,crash_report.log,update_log.txt,shortcut_error.log"; Flags: ignoreversion recursesubdirs createallsubdirs
; Configuración: solo primera instalación, nunca sobrescribir la del usuario
Source: "{#SourceDir}\dropdown_options.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#SourceDir}\update_config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{group}\ValoraMas Preciadores"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#AppExe}"
Name: "{group}\Desinstalar ValoraMas Preciadores"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ValoraMas Preciadores"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; IconFilename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir ValoraMas Preciadores"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\pdf_error.log"
Type: files; Name: "{app}\crash_report.log"
Type: files; Name: "{app}\update_log.txt"
Type: files; Name: "{app}\shortcut_error.log"
Type: files; Name: "{app}\.desktop_shortcut.json"
