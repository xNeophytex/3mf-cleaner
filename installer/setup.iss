; Inno Setup 6 - wird von tools\build.py aufgerufen:  ISCC /DMyAppVersion=0.1.3 installer\setup.iss
; Installiert nur fuer den aktuellen Benutzer (keine Adminrechte noetig).
; Hinweis: Diese Datei bewusst nur mit ASCII-Zeichen schreiben (kein BOM noetig).

#ifndef MyAppVersion
  #define MyAppVersion "0.2.0"
#endif
#define MyAppName "3MF Cleaner"
#define MyAppExe "3MF Cleaner.exe"

[Setup]
AppId={{D2A7C0A1-6B6E-4F3B-9C2E-5A1F8E3B7C14}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=xNeophytex
AppPublisherURL=https://github.com/xNeophytex/3mf-cleaner
AppSupportURL=https://github.com/xNeophytex/3mf-cleaner/issues
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=3MF-Cleaner-{#MyAppVersion}-Setup
SetupIconFile=..\build\app.ico
UninstallDisplayIcon={app}\{#MyAppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
CloseApplications=yes
#ifexist "..\LICENSE"
LicenseFile=..\LICENSE
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[CustomMessages]
english.TaskAutostart=Start with Windows (minimized to the tray)
german.TaskAutostart=Mit Windows starten (minimiert im Tray)
english.TaskExplorer=Add the right-click entry "3MF bereinigen" in Explorer
german.TaskExplorer=Rechtsklick-Eintrag "3MF bereinigen" im Explorer

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:TaskAutostart}"; Flags: unchecked
Name: "explorermenu"; Description: "{cm:TaskExplorer}"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#MyAppName}"; ValueData: """{app}\{#MyAppExe}"" --tray"; Flags: uninsdeletevalue; Tasks: autostart
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.3mf\shell\3MFCleaner"; ValueType: string; ValueName: ""; ValueData: "3MF bereinigen"; Flags: uninsdeletekey; Tasks: explorermenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.3mf\shell\3MFCleaner"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExe}"",0"; Tasks: explorermenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.3mf\shell\3MFCleaner\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" --from-menu ""%1"""; Tasks: explorermenu

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
