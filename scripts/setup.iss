[Setup]
AppId=XSIBN.TendiesStudio
AppName=Tendies Studio
AppVersion=9.2.1 Stable
AppPublisher=XSIBN
VersionInfoVersion=9.2.1.0
VersionInfoCompany=XSIBN
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\icon.ico
DefaultDirName={localappdata}\Programs\Tendies Studio
DefaultGroupName=Tendies Studio
PrivilegesRequired=lowest
OutputDir=..\installer
OutputBaseFilename=Tendies-Studio-9.2.1-Setup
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
Name: "{autodesktop}\Tendies Studio"; Filename: "{app}\Tendies-Studio.exe"; IconFilename: "{app}\icon.ico"; IconIndex: 0; Tasks: desktopicon
[InstallDelete]
Type: files; Name: "{app}\XSIBN-Tendies-Studio.exe"
Type: files; Name: "{autodesktop}\XSIBN Tendies Studio.lnk"
Type: files; Name: "{group}\XSIBN Tendies Studio.lnk"
[Run]
Filename: "{app}\Tendies-Studio.exe"; Description: "{cm:LaunchProgram,Tendies Studio}"; Flags: nowait postinstall skipifsilent
