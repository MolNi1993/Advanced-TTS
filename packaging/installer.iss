; Inno-Setup-Skript (Installer ohne Administratorrechte). Aufruf über packaging\build_installer.ps1, das alle Namen übergibt.

[Setup]
AppId={#StringChange(AppGuid, "{", "{{")}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}/issues
AppUpdatesURL={#AppUrl}/releases
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename={#SetupName}
SetupIconFile={#SourceDir}\_internal\assets\icon\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
LicenseFile={#SourceDir}\LICENSE

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[CustomMessages]
en.OldRunning=An older version is still running, possibly in the notification area of the taskbar.%nRight-click its icon there, choose "Quit" and start the installation again.
de.OldRunning=Eine ältere Version läuft noch, eventuell im Infobereich der Taskleiste.%nKlicken Sie dort mit der rechten Maustaste auf das Symbol, wählen Sie „Beenden“ und starten Sie die Installation erneut.
es.OldRunning=Todavía se está ejecutando una versión anterior, quizá en el área de notificación de la barra de tareas.%nHaga clic con el botón derecho en su icono, elija «Salir» y vuelva a iniciar la instalación.
fr.OldRunning=Une version plus ancienne est encore en cours d'exécution, peut-être dans la zone de notification de la barre des tâches.%nCliquez avec le bouton droit sur son icône, choisissez « Quitter » et relancez l'installation.
pt.OldRunning=Uma versão mais antiga ainda está em execução, talvez na área de notificação da barra de tarefas.%nClique com o botão direito no ícone, escolha «Sair» e inicie novamente a instalação.
ru.OldRunning=Старая версия ещё запущена, возможно, в области уведомлений панели задач.%nЩёлкните её значок правой кнопкой мыши, выберите «Выход» и запустите установку ещё раз.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\{#AppExe}"; AppUserModelID: "{#AppUserModel}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "{#AppUserModel}"

[Registry]
; Autostart-Eintrag (wird in der App unter „Fernzugriff“ ein- und ausgeschaltet) beim Deinstallieren entfernen
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "{#AppShort}"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
{ Vorgängerversionen (V1 „TextToMP3“, V2 „ADV TTS“) still deinstallieren. Modelle, TTS-Laufzeit und Einstellungen
  liegen im Datenordner und bleiben erhalten; die App übernimmt sie beim ersten Start. }
procedure RemoveOld(AppId: String);
var
  Key, Cmd: String;
  Code: Integer;
begin
  Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\' + AppId + '_is1';
  if RegQueryStringValue(HKCU, Key, 'UninstallString', Cmd) then
  begin
    Cmd := RemoveQuotes(Cmd);
    if FileExists(Cmd) then
    begin
      Log('Entferne Vorgängerversion: ' + Cmd);
      Exec(Cmd, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE, ewWaitUntilTerminated, Code);
      Log('Deinstallation beendet, Code ' + IntToStr(Code));
    end;
  end;
end;

{ Läuft noch eine Vorgängerversion (auch unsichtbar im Infobereich), muss sie zuerst beendet werden:
  Sie könnte gerade etwas umwandeln und ihre Dateien wären gesperrt. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if (FindWindowByWindowName('ADV TTS (W01 V2)') <> 0) or (FindWindowByWindowName('TextToMP3') <> 0) then
    Result := CustomMessage('OldRunning');
#if ReplacesWindow != ""
  if FindWindowByWindowName('{#ReplacesWindow}') <> 0 then
    Result := CustomMessage('OldRunning');
#endif
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
  begin
    RemoveOld('{6B0C6E2A-4F7B-4C8E-9C61-7E1A4D2B9F10}');
    RemoveOld('{3F5D8C21-7B4E-4A9F-B2C6-0D1E5A7F9C43}');
#if ReplacesId != ""
    RemoveOld('{#ReplacesId}');
#endif
  end;
end;
