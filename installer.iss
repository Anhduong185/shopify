; Inno Setup Script for Shopify Batch Tool
; Tạo installer chuyên nghiệp như các phần mềm Windows thông thường

#define MyAppName "Shopify Batch Tool"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Your Company"
#define MyAppExeName "shopiy.exe"
#define MyAppURL "https://yourwebsite.com"

[Setup]
; Thông tin cơ bản
AppId={{B5A7C8E2-3F4D-4A5B-9C1E-2F3A4B5C6D7E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}

; Thư mục cài đặt mặc định
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}

; Cho phép user chọn thư mục cài đặt
AllowNoIcons=yes
DisableProgramGroupPage=yes

; Output settings
OutputDir=installer_output
OutputBaseFilename=ShopifyBatchTool_Setup_v{#MyAppVersion}
SetupIconFile=
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4

; Yêu cầu quyền admin để cài đặt
PrivilegesRequired=admin

; Giao diện wizard
WizardStyle=modern
WizardResizable=no

; Thông tin phiên bản
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoCopyright=Copyright (C) 2026

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1; Check: not IsAdminInstallMode

[Files]
; Copy tất cả files từ dist\shopiy
Source: "dist\shopiy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Start Menu shortcut
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"

; Desktop shortcut (nếu user chọn)
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Chạy app sau khi cài đặt (optional)
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent unchecked

[UninstallDelete]
; Xóa folder data khi uninstall
Type: filesandordirs; Name: "{app}\data"

[Code]
// Simple initialization - no disk check
function InitializeSetup(): Boolean;
begin
  Result := True;
end;
