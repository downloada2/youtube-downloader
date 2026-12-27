#define MyAppName "Video Downloader"
#define MyAppVersion "3.4.1"
#define MyAppExeName "Video Downloader.exe"

[Setup]
AppId={{C3D1A7E2-5B94-4F0A-8E21-7A6B9C0D1E10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Video Downloader
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; up to 3.3 this was "YouTube Downloader": same AppId, so it updates in place
UsePreviousGroup=no
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
; the app answers a polite close with "Quit?" and would block the update
CloseApplications=force
OutputDir=installer_output
OutputBaseFilename=Video Downloader Setup
SetupIconFile=app_icon.ico
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать значок на рабочем столе"; GroupDescription: "Дополнительные значки:"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\YouTube Downloader.exe"
Type: files; Name: "{autodesktop}\YouTube Downloader.lnk"
Type: filesandordirs; Name: "{autoprograms}\YouTube Downloader"

[Files]
Source: "dist\Video Downloader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Удалить {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить {#MyAppName}"; Flags: nowait postinstall skipifsilent
; silent run = the app's own "Update" button: open the new version again
Filename: "{app}\{#MyAppExeName}"; Flags: nowait runasoriginaluser; Check: WizardSilent
