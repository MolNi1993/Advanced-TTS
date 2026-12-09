; Inno-Setup-Skript für ADV TTS (W01 V2) (Installer ohne Administratorrechte)
; Kompilieren: ISCC.exe "/DSourceDir=<release\dist\ADV TTS (W01 V2)>" /DOutDir=<release> build\installer.iss

#define AppName "ADV TTS (W01 V2)"
#define AppVersion "2.0.0"
#define AppExe "ADV-TTS.exe"
#define AppPublisher "dddddeerfs"
#define AppUrl "https://github.com/dddddeerfs/Advanced-TTS"
; AppId der Vorgängerversion „TextToMP3“ (V1) – wird bei der Installation entfernt, Daten bleiben erhalten
#define V1AppId "{6B0C6E2A-4F7B-4C8E-9C61-7E1A4D2B9F10}"
#ifndef SourceDir
  #define SourceDir "..\..\release\dist\ADV TTS (W01 V2)"
#endif
#ifndef OutDir
  #define OutDir "..\..\release"
#endif

[Setup]
AppId={{3F5D8C21-7B4E-4A9F-B2C6-0D1E5A7F9C43}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}/issues
AppUpdatesURL={#AppUrl}/releases
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename=ADV-TTS-W01-V2-Setup
SetupIconFile={#SourceDir}\_internal\assets\icon\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; GroupDescription: "Zusätzliche Verknüpfungen:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\{#AppExe}"; AppUserModelID: "dddddeerfs.ADVTTS.W01"
Name: "{group}\{#AppName} deinstallieren"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "dddddeerfs.ADVTTS.W01"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{#AppName} starten"; Flags: nowait postinstall skipifsilent

[Code]
{ Vorgängerversion „TextToMP3“ (V1) still deinstallieren. Modelle, TTS-Laufzeit und Einstellungen
  liegen im Datenordner und bleiben erhalten; V2 übernimmt sie beim ersten Start. }
procedure RemoveV1();
var
  Key, Cmd: String;
  Code: Integer;
begin
  Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#V1AppId}_is1';
  if RegQueryStringValue(HKCU, Key, 'UninstallString', Cmd) then
  begin
    Cmd := RemoveQuotes(Cmd);
    if FileExists(Cmd) then
    begin
      Log('Entferne Vorgängerversion TextToMP3: ' + Cmd);
      Exec(Cmd, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE, ewWaitUntilTerminated, Code);
      Log('Deinstallation V1 beendet, Code ' + IntToStr(Code));
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    RemoveV1();
end;
