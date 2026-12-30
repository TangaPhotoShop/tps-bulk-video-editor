#define MyAppName "TPS Photo Import & Backup"
#define MyAppVersion "1.4.6"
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
SetupMutex=TPSPhotoImportBackupInstallerMutex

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
[Code]
const
  SafeCloseClass = 'TPSPhotoImportBackup.SafeInstallerClose.v1';
  SafeCloseTitle = 'TPS importer safe close';
  SafeCloseMessage = 'TPSPhotoImportBackup.RequestIdleClose.v1';
  SafeCloseRequest = $54505331;
  SafeCloseAccepted = $54505332;
  TpsAppMutex = 'TPSPhotoImportBackupAppMutex';

function FindWindowExW(Parent, AfterWindow: HWND; ClassName, WindowName: String): HWND;
  external 'FindWindowExW@user32.dll stdcall';
function SendMessageTimeoutW(Window: HWND; Msg: Cardinal; WParam: LongWord;
  LParam: LongInt; Flags, Timeout: Cardinal; var Reply: LongWord): LongWord;
  external 'SendMessageTimeoutW@user32.dll stdcall';

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Window, NextWindow: HWND;
  MessageId: Cardinal;
  Reply: LongWord;
  Busy: Boolean;
  Attempts: Integer;
begin
  Result := '';
  Busy := False;
  MessageId := RegisterWindowMessage(SafeCloseMessage);
  Window := FindWindowExW(0, 0, SafeCloseClass, SafeCloseTitle);
  while Window <> 0 do begin
    NextWindow := FindWindowExW(0, Window, SafeCloseClass, SafeCloseTitle);
    Reply := 0;
    { Only opt-in TPS endpoints receive this request. No WM_CLOSE, Restart
      Manager shutdown or process termination is used. A timeout blocks install. }
    if SendMessageTimeoutW(Window, MessageId, SafeCloseRequest, 0, 2, 2000, Reply) = 0 then
      Busy := True
    else if Reply <> SafeCloseAccepted then
      Busy := True;
    Window := NextWindow;
  end;
  if Busy then begin
    Result := 'TPS is still working or has an open dialog. Finish the import, backup, upload or sync, then retry installation. No work was stopped.';
    Exit;
  end;
  { Give an idle app time to release its process mutex after its UI exits. }
  for Attempts := 1 to 50 do begin
    if not CheckForMutexes(TpsAppMutex) then
      Exit;
    Sleep(100);
  end;
  Result := 'A TPS importer is still open. Older versions need to be closed manually for this first upgrade. Finish any import or upload, close TPS, then retry installation.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and CheckForMutexes(TpsAppMutex) then
    RaiseException('TPS opened again. Finish its current work and close it before installing.');
end;

function InitializeUninstall: Boolean;
begin
  Result := not CheckForMutexes(TpsAppMutex);
  if not Result then
    MsgBox('Finish all work and close TPS Photo Import & Backup before uninstalling.', mbInformation, MB_OK);
end;
