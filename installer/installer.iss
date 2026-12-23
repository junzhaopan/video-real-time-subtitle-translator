; 字幕同传 安装包脚本（Inno Setup 6，中文向导，下一步 -> 下一步）
;
; 编译：
;   ISCC.exe installer.iss /DAppSourceDir="C:\Users\75882\Desktop\字幕同传"
; 不传 AppSourceDir 时默认取 ..\build\dist\字幕同传（build_exe.bat 的产物）。
;
; 产物在 ..\build_tools\dist_installer\字幕同传-1.0.1-安装包.exe

#ifndef AppSourceDir
  #define AppSourceDir "..\build\dist\字幕同传"
#endif

#define MyAppName "字幕同传"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "字幕同传"
#define MyAppExeName "字幕同传.exe"

[Setup]
AppId={{7E2F6B64-2C7D-4C38-9E4F-1B2A0D53C9A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion=1.0.1.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} 安装程序
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\build_tools\dist_installer
OutputBaseFilename=字幕同传-{#MyAppVersion}-安装包
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
WizardImageFile=wizard.bmp
WizardSmallImageFile=wizard_small.bmp
CloseApplications=yes
RestartApplications=no
AllowNoIcons=yes

[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "{#AppSourceDir}\*"; DestDir: "{app}"; Excludes: "data\*,*.log"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "实时视频字幕翻译"
Name: "{autoprograms}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "实时视频字幕翻译"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\data"
