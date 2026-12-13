#define MyAppName "PharmaDesk"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "PharmaDesk"
#define MyAppExeName "PharmaDesk.exe"

[Setup]
AppId={{9B1F1C75-58A4-4E2E-A40D-9C9E5F1A6D71}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\PharmaDesk
DefaultGroupName=PharmaDesk
OutputDir=installer
OutputBaseFilename=PharmaDesk-Setup
SetupIconFile=assets\pharmadesk.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "dist\PharmaDesk.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\PharmaDesk"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\PharmaDesk"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch PharmaDesk"; Flags: nowait postinstall skipifsilent
