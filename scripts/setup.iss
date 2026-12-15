[Setup]
AppId=XSIBN.TendiesStudioPreview
AppName=Tendies Studio Preview
AppVersion=9.1 Preview 3
AppPublisher=XSIBN
VersionInfoVersion=9.1.0.3
VersionInfoCompany=XSIBN
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\icon.ico
DefaultDirName={localappdata}\Programs\Tendies Studio Preview
DefaultGroupName=Tendies Studio Preview
PrivilegesRequired=lowest
OutputDir=..\installer
OutputBaseFilename=Tendies-Studio-9.1-Preview3-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
[Files]
Source: "..\dist\Tendies-Studio\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\assets\icon.ico"; DestDir: "{app}"; Flags: ignoreversion
[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
[Icons]
Name: "{group}\Tendies Studio"; Filename: "{app}\Tendies-Studio.exe"; IconFilename: "{app}\icon.ico"; IconIndex: 0
Name: "{autodesktop}\Tendies Studio Preview"; Filename: "{app}\Tendies-Studio.exe"; IconFilename: "{app}\icon.ico"; IconIndex: 0; Tasks: desktopicon
[Run]
Filename: "{app}\Tendies-Studio.exe"; Description: "{cm:LaunchProgram,Tendies Studio}"; Flags: nowait postinstall skipifsilent
