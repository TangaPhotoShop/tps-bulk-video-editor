#define MyAppName "TPS Photo Import & Backup"
#define MyAppVersion "1.4.4"
#define MyAppPublisher "Tangalooma Photo Shop"
#define MyAppExeName "TPS Photo Import & Backup.exe"

[Setup]
AppId={{75EE6C93-128D-47BB-BFDF-6C4DFB4899A4}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\TPS Photo Import & Backup
DefaultGroupName={#MyAppName}
OutputDir=dist
OutputBaseFilename=TPS.Photo.Import.Backup.Setup.v{#MyAppVersion}
SetupIconFile=assets\tps_photo_backup.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
CloseApplicationsFilter=TPS Photo Import & Backup.exe
RestartApplications=no
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
AppMutex=TPSPhotoImportBackupAppMutex

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "Update_Publishing\*"; DestDir: "{app}\Update_Publishing"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "Source_and_Tests.zip"; DestDir: "{app}\Support"; Flags: ignoreversion
Source: "READ_ME_FIRST.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\tps_photo_backup.ico"; DestDir: "{app}"; DestName: "TPS Photo Import & Backup.ico"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\TPS Photo Import & Backup.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\TPS Photo Import & Backup.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent