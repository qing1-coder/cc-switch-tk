; CC Switch Windows 安装包（Inno Setup 6）
; 由 packaging/windows/build.ps1 调用：ISCC.exe /DAppVersion=2.0.0 installer.iss

#define MyAppName "CC Switch"
#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif
#define MyAppPublisher "qing1-coder"
#define MyAppURL "https://github.com/qing1-coder/cc-switch-tk"
#define MyAppExeName "CC-Switch.exe"

[Setup]
AppId={{7C4E2A31-9B5D-4F86-A0C3-2D7E8F9A1B6C}
AppName={#MyAppName}
AppVersion={#AppVersion}
AppVerName={#MyAppName} {#AppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\CC Switch
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist\release
OutputBaseFilename=CC-Switch-{#AppVersion}-Setup
SetupIconFile=..\..\cc_switch\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
LicenseFile=..\..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\dist\CC-Switch.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\dist\cc-switch-cli.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent