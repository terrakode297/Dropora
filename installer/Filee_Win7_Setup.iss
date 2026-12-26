; Inno Setup script for Dropora (formerly Lepasin and Filee Classic)
; Windows 7 SP1 64-bit and newer

#define MyAppName "Dropora"
#define MyAppVersion "1.5.1"
#define MyAppPublisher "Dropora"
#define MyAppExeName "Dropora.exe"

[Setup]
AppId={{B6D1E0B7-52C4-4E0B-9A35-7C1F0E6C2A11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=6.1sp1
DefaultDirName={code:DefaultDir}
DefaultGroupName=Dropora
UsePreviousGroup=no
DisableProgramGroupPage=yes
DisableWelcomePage=no
DisableDirPage=yes
DisableReadyPage=yes
OutputDir=..\dist
OutputBaseFilename=Dropora_Setup
SetupIconFile=..\assets\filee.ico
WizardStyle=modern
ShowLanguageDialog=auto
WizardImageFile=wizard-100.bmp,wizard-150.bmp,wizard-200.bmp
WizardSmallImageFile=wizard-small-100.bmp,wizard-small-150.bmp,wizard-small-200.bmp
WizardSizePercent=118,112
Compression=lzma2/max
SolidCompression=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

[Languages]
Name: "indonesian"; MessagesFile: "Indonesian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
indonesian.ConfirmUninstall=Copot %1 dari komputer ini?
english.ConfirmUninstall=Remove %1 from this computer?
indonesian.UninstalledAll=%1 sudah dicopot. Terima kasih sudah memakainya.
english.UninstalledAll=%1 has been removed. Thank you for using it.

[CustomMessages]
indonesian.TaskDesktop=Buat pintasan di &Desktop
english.TaskDesktop=Create a &desktop shortcut
indonesian.TaskMenu=Tambahkan "Convert with Dropora" ke menu klik kanan Explorer
english.TaskMenu=Add "Convert with Dropora" to the Explorer right-click menu
indonesian.TaskStartup=Jalankan Dropora di latar belakang saat Windows dinyalakan
english.TaskStartup=Run Dropora in the background at Windows startup
indonesian.GroupShortcut=Pintasan:
english.GroupShortcut=Shortcuts:
indonesian.GroupWindows=Integrasi Windows:
english.GroupWindows=Windows integration:
indonesian.OpenNow=Jalankan Dropora di latar belakang (ikon di dekat jam)
english.OpenNow=Start Dropora in the background (icon near the clock)
indonesian.NeedRuntime=Dropora membutuhkan Microsoft Visual C++ 2015-2022 (x64), yang belum ada di komputer ini.%n%nBuka halaman unduhan Microsoft sekarang? Pemasangan Dropora tetap dilanjutkan.
indonesian.Hello=Pasang Dropora
english.Hello=Install Dropora
indonesian.HelloText=Ubah format, kompres, gabung, dan edit file langsung dari Explorer. Semuanya diproses di komputer Anda.%n%nPemasangan hanya untuk akun Anda dan tidak butuh izin administrator. Pengaturan dari versi sebelumnya tetap dipakai.%n%nPerangkat lunak bebas, lisensi AGPL-3.0.
english.HelloText=Convert, compress, merge and edit files right from Explorer. Everything is processed on your computer.%n%nThis installs for your account only and needs no administrator rights. Settings from an earlier version are kept.%n%nFree software, AGPL-3.0 license.
indonesian.Options=Pilihan pemasangan
english.Options=Setup options
indonesian.OptionsText=Semua bisa diubah lagi nanti di dalam aplikasi.
english.OptionsText=You can change all of this later in the app.
indonesian.Check=Pengecekan komputer
english.Check=Computer check
indonesian.CheckText=Fitur yang tidak didukung otomatis tidak dipasang.
english.CheckText=Features this computer cannot run are left out automatically.
indonesian.Built=Bawaan
english.Built=Included
indonesian.Extra=Tambahan (diunduh saat Dropora pertama dibuka)
english.Extra=Extras (downloaded when Dropora first opens)
indonesian.Yes=Didukung
english.Yes=Supported
indonesian.SlowCpu=Lambat: CPU kurang kuat
english.SlowCpu=Slow: weak CPU
indonesian.SlowRam=Lambat: RAM kecil
english.SlowRam=Slow: little RAM
indonesian.NoRam=Tidak didukung: RAM kurang
english.NoRam=Not supported: too little RAM
indonesian.NoDisk=Tidak didukung: disk penuh
english.NoDisk=Not supported: disk is full
indonesian.NoWindows=Tidak didukung di Windows ini
english.NoWindows=Not supported on this Windows
indonesian.Facts=%1  ·  RAM %2 GB  ·  %3 inti  ·  %4 GB kosong
english.Facts=%1  ·  %2 GB RAM  ·  %3 cores  ·  %4 GB free
indonesian.Folder=Lokasi: %1
english.Folder=Location: %1
indonesian.Change=Ubah...
english.Change=Change...
indonesian.Done=Dropora siap dipakai
english.Done=Dropora is ready
indonesian.DoneText=Tahan Ctrl sambil menyeret file di Explorer untuk membuka Menu Donut.
english.DoneText=Hold Ctrl while dragging files in Explorer to open the Donut Menu.
indonesian.Data=Data Dropora mau diapakan?
english.Data=What about Dropora's data?
indonesian.DataText=Data ini berisi pengaturan, riwayat, preset, dan mesin tambahan. File hasil konversi Anda tidak ikut terhapus.
english.DataText=This is your settings, history, presets and extra engines. Your converted files are never touched.
indonesian.KeepData=Simpan data%nBerguna kalau nanti memasang Dropora lagi
english.KeepData=Keep the data%nUseful if you install Dropora again
indonesian.DropData=Hapus data%nTidak bisa dikembalikan
english.DropData=Delete the data%nThis cannot be undone
english.NeedRuntime=Dropora needs Microsoft Visual C++ 2015-2022 (x64), which is not on this computer yet.%n%nOpen the Microsoft download page now? Dropora setup will continue.

[Tasks]
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; GroupDescription: "{cm:GroupShortcut}"
Name: "contextmenu"; Description: "{cm:TaskMenu}"; GroupDescription: "{cm:GroupWindows}"
Name: "startup"; Description: "{cm:TaskStartup}"; GroupDescription: "{cm:GroupWindows}"

[Files]
Source: "..\dist\Dropora\*"; DestDir: "{app}"; Excludes: "\assets\ai\*,\dropora_data\*,\lepasin_data\*,\filee_data\*,\portable.flag"; Flags: ignoreversion recursesubdirs createallsubdirs
; Left out where the computer cannot run it
Source: "..\dist\Dropora\assets\ai\*"; DestDir: "{app}\assets\ai"; Flags: ignoreversion; Check: FeatureFits('ai')

[InstallDelete]
; Leftovers of the former name when updating in place
Type: files; Name: "{app}\Lepasin.exe"
Type: files; Name: "{autodesktop}\Lepasin.lnk"
Type: filesandordirs; Name: "{autoprograms}\Lepasin"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\filee.ico"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\filee.ico"; Tasks: desktopicon

[Registry]
; Explorer context menu (HKCU, no admin rights needed)
Root: HKCU; Subkey: "Software\Classes\*\shell\DroporaConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with Dropora"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\DroporaConvert"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\*\shell\DroporaConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\Directory\shell\DroporaConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with Dropora"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\Directory\shell\DroporaConvert"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\Directory\shell\DroporaConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
; Run at Windows startup
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Dropora"; ValueData: """{app}\{#MyAppExeName}"" --tray"; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--tray"; Description: "{cm:OpenNow}"; Flags: nowait postinstall skipifsilent
; After an update started inside the app: open it again
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: IsUpdate

[Code]
const
  Accent = $4A28D6;  // BGR of #D6284A, the logo red
  Ink = $2A1F1C;
  Soft = $6B5F5A;

type
  TMemoryStatus = record
    Length, Load: DWORD;
    TotalPhys, AvailPhys, TotalPage, AvailPage, TotalVirtual, AvailVirtual, AvailExtended: Int64;
  end;
  TFeature = record
    Key, Text, Status: String;
    Level: Integer;  // 0 supported, 1 slow, 2 not supported
    Extra: Boolean;
    Box: TNewCheckBox;
  end;

function GlobalMemoryStatusEx(var Status: TMemoryStatus): BOOL;
  external 'GlobalMemoryStatusEx@kernel32.dll stdcall';

var
  Features: array of TFeature;
  FeaturesReady: Boolean;
  RamMB, FreeMB: Int64;
  Cores: Integer;
  FolderLabel: TNewStaticText;
  DropData: Boolean;

function IsUpdate(): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/UPDATE') = 0 then
      Result := True;
end;

// The same rules as judge() in filee_core/system_check.py. RAM is meant as sold, so a tenth may be missing.
procedure AddFeature(Key, TextId, TextEn: String; Major, Minor, MinRam, GoodRam, GoodCores, DiskMB: Integer; Extra: Boolean);
var
  Version: TWindowsVersion;
  I: Integer;
begin
  GetWindowsVersionEx(Version);
  I := GetArrayLength(Features);
  SetArrayLength(Features, I + 1);
  Features[I].Key := Key;
  if ActiveLanguage() = 'english' then
    Features[I].Text := TextEn
  else
    Features[I].Text := TextId;
  Features[I].Extra := Extra;
  Features[I].Level := 0;
  Features[I].Status := CustomMessage('Yes');
  if (Version.Major < Major) or ((Version.Major = Major) and (Version.Minor < Minor)) then
  begin
    Features[I].Level := 2;
    Features[I].Status := CustomMessage('NoWindows');
  end
  else if (RamMB > 0) and (RamMB * 10 < Int64(MinRam) * 1024 * 9) then
  begin
    Features[I].Level := 2;
    Features[I].Status := CustomMessage('NoRam');
  end
  else if (FreeMB >= 0) and (FreeMB < DiskMB) then
  begin
    Features[I].Level := 2;
    Features[I].Status := CustomMessage('NoDisk');
  end
  else if (Cores > 0) and (Cores < GoodCores) then
  begin
    Features[I].Level := 1;
    Features[I].Status := CustomMessage('SlowCpu');
  end
  else if (RamMB > 0) and (RamMB * 10 < Int64(GoodRam) * 1024 * 9) then
  begin
    Features[I].Level := 1;
    Features[I].Status := CustomMessage('SlowRam');
  end;
end;

#include "features.iss"

procedure CheckComputer();
var
  Memory: TMemoryStatus;
  Free, Total: Int64;
begin
  if FeaturesReady then
    Exit;
  FeaturesReady := True;
  Memory.Length := 64;
  if GlobalMemoryStatusEx(Memory) then
    RamMB := Memory.TotalPhys div 1048576;
  Cores := StrToIntDef(GetEnv('NUMBER_OF_PROCESSORS'), 0);
  // /RAMMB= and /CORES= let a test see what a weaker computer would get.
  RamMB := StrToInt64Def(ExpandConstant('{param:RAMMB|}'), RamMB);
  Cores := StrToIntDef(ExpandConstant('{param:CORES|}'), Cores);
  FreeMB := -1;
  if GetSpaceOnDisk64(ExtractFileDrive(ExpandConstant('{userappdata}')), Free, Total) then
    FreeMB := Free div 1048576;
  LoadFeatures();
end;

function FeatureFits(Key: String): Boolean;
var
  I: Integer;
begin
  CheckComputer();
  Result := False;
  for I := 0 to GetArrayLength(Features) - 1 do
    if Features[I].Key = Key then
      Result := Features[I].Level < 2;
end;

function WindowsName(): String;
var
  Version: TWindowsVersion;
begin
  GetWindowsVersionEx(Version);
  if (Version.Major = 6) and (Version.Minor = 1) then
    Result := 'Windows 7'
  else if (Version.Major = 6) and (Version.Minor = 2) then
    Result := 'Windows 8'
  else if (Version.Major = 6) and (Version.Minor = 3) then
    Result := 'Windows 8.1'
  else if Version.Build >= 22000 then
    Result := 'Windows 11'
  else
    Result := 'Windows 10';
end;

function PageLabel(Page: TWizardPage; Text: String; Left, Top, Size: Integer; Color: TColor): TNewStaticText;
begin
  Result := TNewStaticText.Create(Page);
  Result.Parent := Page.Surface;
  Result.Font.Size := Size;
  Result.Font.Color := Color;
  Result.Caption := Text;
  Result.Left := Left;
  Result.Top := Top;
end;

procedure CreateCheckPage();
var
  Page: TWizardPage;
  I, Top, Pass: Integer;
  Color: TColor;
begin
  CheckComputer();
  Page := CreateCustomPage(wpWelcome, CustomMessage('Check'), CustomMessage('CheckText'));
  PageLabel(Page, FmtMessage(CustomMessage('Facts'), [WindowsName(), IntToStr((RamMB + 512) div 1024),
    IntToStr(Cores), IntToStr(FreeMB div 1024)]), 0, 0, 10, Ink);
  Top := ScaleY(30);
  for Pass := 0 to 1 do
  begin
    if Pass = 0 then
      PageLabel(Page, CustomMessage('Built'), 0, Top, 9, Soft)
    else
      PageLabel(Page, CustomMessage('Extra'), 0, Top, 9, Soft);
    Top := Top + ScaleY(21);
    for I := 0 to GetArrayLength(Features) - 1 do
      if Features[I].Extra = (Pass = 1) then
      begin
        if Features[I].Level = 0 then
          Color := $4A7A1B
        else if Features[I].Level = 1 then
          Color := $004F8F
        else
          Color := $2B2BB0;
        if Features[I].Extra then
        begin
          Features[I].Box := TNewCheckBox.Create(Page);
          Features[I].Box.Parent := Page.Surface;
          Features[I].Box.SetBounds(ScaleX(2), Top - ScaleY(1), ScaleX(230), ScaleY(19));
          Features[I].Box.Font.Size := 10;
          Features[I].Box.Caption := Features[I].Text;
          Features[I].Box.Checked := Features[I].Level = 0;
          Features[I].Box.Enabled := Features[I].Level < 2;
        end
        else
          PageLabel(Page, Features[I].Text, ScaleX(20), Top, 10, Ink);
        PageLabel(Page, Features[I].Status, ScaleX(240), Top, 10, Color);
        Top := Top + ScaleY(23);
      end;
    Top := Top + ScaleY(9);
  end;
end;

// The app downloads the ticked extras itself, with its checks and progress, after it opens.
procedure CurStepChanged(Step: TSetupStep);
var
  I: Integer;
  Wanted: String;
begin
  if (Step <> ssPostInstall) or WizardSilent() then
    Exit;
  for I := 0 to GetArrayLength(Features) - 1 do
    if Features[I].Extra and (Features[I].Level < 2) and Features[I].Box.Checked then
      Wanted := Wanted + Features[I].Key + #13#10;
  if Wanted <> '' then
  begin
    ForceDirectories(ExpandConstant('{userappdata}\Dropora'));
    SaveStringToFile(ExpandConstant('{userappdata}\Dropora\setup_engines.txt'), Wanted, False);
  end;
end;

function DefaultDir(Param: String): String;
begin
  if IsAdminInstallMode then
    Result := ExpandConstant('{commonpf}\Dropora')
  else
    Result := ExpandConstant('{localappdata}\Programs\Dropora');
end;

function InitializeSetup(): Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  if (not WizardSilent()) and (not FileExists(ExpandConstant('{sys}\vcruntime140_1.dll'))) then
    if MsgBox(CustomMessage('NeedRuntime'), mbConfirmation, MB_YESNO) = IDYES then
      ShellExec('open', 'https://aka.ms/vs/17/release/vc_redist.x64.exe', '', '', SW_SHOWNORMAL, ewNoWait, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  // Close running copies, including one under the former name, before copying files.
  Exec('taskkill.exe', '/F /IM Dropora.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /IM Lepasin.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /IM Filee_Win7.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  // Clear earlier startup and right-click entries. The optional tasks create
  // new ones only when the user selects them.
  // During an update the choices made inside the app stay as they are.
  if not IsUpdate() then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Dropora');
  RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Lepasin');
  RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'FileeWin7Portable');
  RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Filee_Win7');
  RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\*\shell\LepasinConvert');
  RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\Directory\shell\LepasinConvert');
  RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\*\shell\FileeConvert');
  RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\Directory\shell\FileeConvert');
  Result := '';
end;

procedure ShowFolder();
begin
  FolderLabel.Caption := FmtMessage(CustomMessage('Folder'), [MinimizePathName(WizardForm.DirEdit.Text, FolderLabel.Font, ScaleX(330))]);
end;

procedure ChangeFolder(Sender: TObject);
var
  Folder: String;
begin
  Folder := WizardForm.DirEdit.Text;
  if BrowseForFolder('Dropora', Folder, True) then
  begin
    if CompareText(ExtractFileName(RemoveBackslash(Folder)), 'Dropora') <> 0 then
      Folder := AddBackslash(Folder) + 'Dropora';
    WizardForm.DirEdit.Text := Folder;
    ShowFolder();
  end;
end;

procedure Heading(Text: TNewStaticText);
begin
  Text.Font.Name := 'Segoe UI';
  Text.Font.Size := 20;
  Text.Font.Style := [];
  Text.Font.Color := Ink;
end;

procedure InitializeWizard();
var
  Button: TNewButton;
  Line: TPanel;
begin
  WizardForm.Font.Name := 'Segoe UI';
  WizardForm.Color := clWhite;
  WizardForm.InnerPage.Color := clWhite;
  WizardForm.MainPanel.Color := clWhite;
  WizardForm.Bevel.Visible := False;
  WizardForm.Bevel1.Visible := False;

  // Slim accent line along the top
  Line := TPanel.Create(WizardForm);
  Line.Parent := WizardForm;
  Line.SetBounds(0, 0, WizardForm.ClientWidth, ScaleY(4));
  Line.Anchors := [akLeft, akTop, akRight];
  Line.BevelOuter := bvNone;
  Line.ParentBackground := False;
  Line.Color := Accent;
  Line.BringToFront();

  WizardForm.PageNameLabel.Font.Size := 13;
  WizardForm.PageNameLabel.Font.Style := [];
  WizardForm.PageNameLabel.SetBounds(ScaleX(24), ScaleY(12), WizardForm.PageNameLabel.Width - ScaleX(20), ScaleY(26));
  WizardForm.PageDescriptionLabel.Font.Color := Soft;
  WizardForm.PageDescriptionLabel.SetBounds(ScaleX(25), ScaleY(38), WizardForm.PageDescriptionLabel.Width - ScaleX(20), ScaleY(18));
  WizardForm.MainPanel.Height := ScaleY(66);
  WizardForm.WizardSmallBitmapImage.Top := ScaleY(9);
  WizardForm.WizardSmallBitmapImage.Left := WizardForm.WizardSmallBitmapImage.Left - ScaleX(10);

  CreateCheckPage();
  Heading(WizardForm.WelcomeLabel1);
  WizardForm.WelcomeLabel1.Caption := CustomMessage('Hello');
  WizardForm.WelcomeLabel1.Top := ScaleY(34);
  WizardForm.WelcomeLabel1.Height := ScaleY(44);
  WizardForm.WelcomeLabel2.Font.Size := 10;
  WizardForm.WelcomeLabel2.Font.Color := Soft;
  WizardForm.WelcomeLabel2.Top := ScaleY(88);
  WizardForm.WelcomeLabel2.Height := WizardForm.WelcomePage.ClientHeight - ScaleY(100);
  WizardForm.WelcomeLabel2.Caption := CustomMessage('HelloText');

  Heading(WizardForm.FinishedHeadingLabel);
  WizardForm.FinishedHeadingLabel.Top := ScaleY(34);
  WizardForm.FinishedHeadingLabel.Height := ScaleY(44);

  // The folder stays visible and changeable without a page of its own.
  Button := TNewButton.Create(WizardForm);
  Button.Parent := WizardForm.SelectTasksPage;
  Button.Caption := CustomMessage('Change');
  Button.Width := ScaleX(80);
  Button.Height := WizardForm.NextButton.Height;
  Button.Left := WizardForm.SelectTasksPage.ClientWidth - Button.Width;
  Button.Top := WizardForm.SelectTasksPage.ClientHeight - Button.Height;
  Button.OnClick := @ChangeFolder;
  FolderLabel := TNewStaticText.Create(WizardForm);
  FolderLabel.Parent := WizardForm.SelectTasksPage;
  FolderLabel.Font.Color := Soft;
  FolderLabel.Left := 0;
  FolderLabel.Top := Button.Top + ScaleY(4);
  WizardForm.TasksList.Color := clWhite;
  WizardForm.TasksList.Font.Size := 10;
  WizardForm.TasksList.Top := ScaleY(4);
  WizardForm.TasksList.Height := Button.Top - ScaleY(14);
  WizardForm.SelectTasksLabel.Visible := False;
end;

procedure CurPageChanged(PageId: Integer);
begin
  if PageId = wpSelectTasks then
  begin
    WizardForm.PageNameLabel.Caption := CustomMessage('Options');
    WizardForm.PageDescriptionLabel.Caption := CustomMessage('OptionsText');
    WizardForm.NextButton.Caption := SetupMessage(msgButtonInstall);
    ShowFolder();
  end
  else if PageId = wpFinished then
  begin
    WizardForm.FinishedHeadingLabel.Caption := CustomMessage('Done');
    WizardForm.FinishedLabel.Font.Size := 10;
    WizardForm.FinishedLabel.Font.Color := Soft;
    WizardForm.FinishedLabel.Caption := CustomMessage('DoneText');
    WizardForm.FinishedLabel.Top := ScaleY(88);
    WizardForm.FinishedLabel.Height := ScaleY(48);
    WizardForm.RunList.Top := ScaleY(146);
  end;
end;

procedure InitializeUninstallProgressForm();
begin
  UninstallProgressForm.Font.Name := 'Segoe UI';
  UninstallProgressForm.Color := clWhite;
  UninstallProgressForm.InnerPage.Color := clWhite;
  UninstallProgressForm.MainPanel.Color := clWhite;
  UninstallProgressForm.Bevel.Visible := False;
  UninstallProgressForm.Bevel1.Visible := False;
  UninstallProgressForm.PageNameLabel.Font.Size := 13;
  UninstallProgressForm.PageNameLabel.Font.Style := [];
  UninstallProgressForm.PageNameLabel.SetBounds(ScaleX(24), ScaleY(10), UninstallProgressForm.PageNameLabel.Width, ScaleY(26));
  UninstallProgressForm.PageDescriptionLabel.Font.Color := Soft;
  UninstallProgressForm.PageDescriptionLabel.SetBounds(ScaleX(25), ScaleY(36), UninstallProgressForm.PageDescriptionLabel.Width, ScaleY(18));
end;

// Keeping the data is the first and default choice; a silent removal keeps it too.
function WantsDataRemoved(): Boolean;
var
  Labels: TArrayOfString;
begin
  Result := False;
  if UninstallSilent() or not DirExists(ExpandConstant('{userappdata}\Dropora')) then
    Exit;
  SetArrayLength(Labels, 2);
  Labels[0] := CustomMessage('KeepData');
  Labels[1] := CustomMessage('DropData');
  Result := TaskDialogMsgBox(CustomMessage('Data'), CustomMessage('DataText'), mbConfirmation, MB_YESNO, Labels, 0) = IDNO;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  ResultCode: Integer;
begin
  if Step = usUninstall then
  begin
    DropData := WantsDataRemoved();
    Exec('taskkill.exe', '/F /IM Dropora.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
  if (Step = usPostUninstall) and DropData then
    DelTree(ExpandConstant('{userappdata}\Dropora'), True, True, True);
end;
