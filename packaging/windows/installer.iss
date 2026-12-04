; Instalador de Estudio (antes "Agente de clases"), con Inno Setup 6
; Lo compila GitHub Actions: iscc /DVersion=1.0.0 packaging\windows\installer.iss
; Espera el programa en dist\AgenteClases\ y las imágenes en packaging\build\

#ifndef Version
  #error Version must be supplied by the build
#endif
#ifndef NumericVersion
  #define NumericVersion Version
#endif
#define Nombre "Estudio"
#define Exe "AgenteClases.exe"
#define Img "..\build\"

[Setup]
AppId={{6E1C3A52-7B9D-4F0E-9C1A-AC1A5E5C1A55}
AppName={#Nombre}
AppVersion={#Version}
VersionInfoVersion={#NumericVersion}
VersionInfoProductVersion={#NumericVersion}
VersionInfoProductTextVersion={#Version}
AppVerName={#Nombre} {#Version}
AppPublisher=ganxxhy
AppPublisherURL=https://github.com/ganxxhy/class-transcripter
AppSupportURL=https://github.com/ganxxhy/class-transcripter/issues
; Instalación para el usuario: no pide permisos de administrador
PrivilegesRequired=lowest
RedirectionGuard=yes
DefaultDirName={localappdata}\Programs\AgenteClases
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=no
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Nombre}
OutputDir=..\..\dist
OutputBaseFilename=Estudio-{#Version}-instalador
SetupIconFile={#Img}icono.ico
WizardStyle=modern
WizardSizePercent=110
WizardImageFile={#Img}asistente-100.bmp,{#Img}asistente-125.bmp,{#Img}asistente-150.bmp,{#Img}asistente-175.bmp,{#Img}asistente-200.bmp,{#Img}asistente-225.bmp,{#Img}asistente-250.bmp
WizardSmallImageFile={#Img}logo-100.bmp,{#Img}logo-125.bmp,{#Img}logo-150.bmp,{#Img}logo-175.bmp,{#Img}logo-200.bmp,{#Img}logo-225.bmp,{#Img}logo-250.bmp
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Restart Manager only closes applications using files being replaced, without force.
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Messages]
es.WelcomeLabel1=Te damos la bienvenida al instalador
es.WelcomeLabel2=Estudio graba tus clases, las transcribe en tu ordenador y te prepara un resumen de cada una, con exámenes y entregas aparte.%n%n✓  No necesitas instalar nada más%n✓  El audio nunca sale de tu ordenador%n✓  Prepara el modelo de voz al abrir Estudio (requiere una descarga inicial)%n%nPulsa Siguiente para continuar.
es.FinishedHeadingLabel=Todo listo
es.FinishedLabelNoIcons=Estudio está instalado. La primera vez que lo abras te ayudará a poner tus asignaturas y tu horario y a preparar el modelo de voz. Podrás ver el progreso y reintentar si falla.
es.FinishedLabel=Estudio está instalado. La primera vez que lo abras te ayudará a poner tus asignaturas y tu horario y a preparar el modelo de voz. Podrás ver el progreso y reintentar si falla.
es.ClickFinish=
es.WizardInstalling=Instalando
es.InstallingLabel=Esto tarda un par de minutos.

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"

[Files]
Source: "..\..\dist\AgenteClases\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
Type: files; Name: "{userprograms}\Estudio Hub.lnk"
Type: files; Name: "{userdesktop}\Estudio Hub.lnk"
Type: files; Name: "{app}\hub.ico"

[Icons]
Name: "{userprograms}\{#Nombre}"; Filename: "{app}\{#Exe}"
Name: "{userdesktop}\{#Nombre}"; Filename: "{app}\{#Exe}"; Tasks: escritorio

[Run]
; The launcher delegates to the existing Explorer desktop, outside Setup's process tree.
Filename: "{app}\EstudioLauncher.exe"; Description: "Abrir Estudio ahora"; Flags: postinstall nowait skipifsilent
; Al actualizar desde la propia app (instalación silenciosa), vuelve a abrirla sola
Filename: "{app}\EstudioLauncher.exe"; Parameters: "--silent"; Flags: nowait; Check: WizardSilent and not IsSmokeInstall
; CI only: the same broker launches the real installed app into an isolated profile.
Filename: "{app}\EstudioLauncher.exe"; Parameters: "{code:InstallerWhisperSmokeParameters}"; Flags: nowait; Check: WizardSilent and IsInstallerWhisperSmoke

[UninstallRun]
Filename: "{app}\{#Exe}"; Parameters: "--quitar-inicio"; Flags: runhidden waituntilterminated; RunOnceId: "QuitarInicio"
Filename: "{app}\{#Exe}"; Parameters: "--quitar-mcp"; Flags: runhidden waituntilterminated; RunOnceId: "QuitarMCP"

[Code]
function IsSmokeInstall(): Boolean;
begin
  Result := (GetEnv('ESTUDIO_QT_SMOKE') = '1') and (GetEnv('AGENTE_CLASES_DATOS') <> '');
end;

function IsInstallerWhisperSmoke(): Boolean;
var
  Profile: String;
begin
  Profile := GetEnv('ESTUDIO_INSTALLER_WHISPER_DATA');
  Result := IsSmokeInstall() and (Profile <> '') and
    FileExists(AddBackslash(Profile) + '.installer-whisper-smoke');
end;

function InstallerWhisperSmokeParameters(Param: String): String;
begin
  Result := '--smoke-whisper --data-dir "' + GetEnv('ESTUDIO_INSTALLER_WHISPER_DATA') + '"';
end;

// ---------- Actualizar una instalación que ya existe ----------
// Si el programa ya está instalado, el asistente se salta la bienvenida, la carpeta y las
// opciones (usa las de la vez anterior) y solo pregunta "¿Actualizar?". Las clases, el horario
// y los ajustes están en Documentos\AgenteClases y no se tocan.
const
  CLAVE_DESINSTALAR = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6E1C3A52-7B9D-4F0E-9C1A-AC1A5E5C1A55}_is1';

var
  VersionInstalada: String;

function EsActualizacion(): Boolean;
begin
  Result := RegKeyExists(HKCU, CLAVE_DESINSTALAR);
end;

function InitializeSetup(): Boolean;
begin
  VersionInstalada := '';
  if EsActualizacion() then
    RegQueryStringValue(HKCU, CLAVE_DESINSTALAR, 'DisplayVersion', VersionInstalada);
  Result := True;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if EsActualizacion() then
    Result := (PageID = wpWelcome) or (PageID = wpSelectDir) or (PageID = wpSelectTasks)
  else
    Result := (PageID = wpReady);
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Desde: String;
begin
  if (CurPageID = wpReady) and EsActualizacion() then
  begin
    Desde := '';
    if VersionInstalada <> '' then
      Desde := ' (tienes la ' + VersionInstalada + ')';
    WizardForm.PageNameLabel.Caption := 'Actualizar Estudio';
    WizardForm.PageDescriptionLabel.Caption := 'Ya lo tienes instalado' + Desde + '.';
    WizardForm.ReadyLabel.Caption := 'Se instalará la versión {#Version} encima de la que tienes.' + #13#10 + #13#10 +
      'Tus clases, tu horario y tus ajustes se quedan como están.' + #13#10 +
      'Termina las grabaciones y cierra Estudio antes de actualizarlo.';
    WizardForm.ReadyMemo.Visible := False;
    WizardForm.NextButton.Caption := 'Actualizar';
  end;
end;

// Refuse to uninstall an active standard profile. No data are deleted here.
function InitializeUninstall(): Boolean;
var
  ExitCode: Integer;
begin
  Result := True;
  if IsSmokeInstall() or not FileExists(ExpandConstant('{app}\{#Exe}')) then
    Exit;
  if not Exec(ExpandConstant('{app}\{#Exe}'), '--check-uninstall-ready', '', SW_HIDE, ewWaitUntilTerminated, ExitCode) then
    Result := False
  else
    Result := ExitCode = 0;
  if not Result then
    SuppressibleMsgBox('Cierra Estudio desde el icono de la bandeja y vuelve a desinstalarlo. Si sigue fallando, comprueba los datos y el registro de instalación.', mbError, MB_OK, IDOK);
end;

// Optional data removal occurs only after the user confirms uninstallation.
// A silent uninstall always preserves data. The helper validates the default
// directory, refuses redirects and acquires the desktop recording lock.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Choice, ExitCode: Integer;
  Arguments: String;
begin
  if (CurUninstallStep <> usUninstall) or UninstallSilent or IsSmokeInstall() then
    Exit;
  Choice := MsgBox('¿Eliminar también los datos de Estudio en la carpeta estándar de Documentos?' + #13#10 + #13#10 +
    'Sí: elimina clases, grabaciones, horario, configuración, modelos y cachés de esa carpeta.' + #13#10 +
    'No: conserva tus datos y permite elegir si quieres retirar solo la caché local de Whisper.' + #13#10 + #13#10 +
    'No se borrarán las cachés globales, los modelos ubicados fuera de esta carpeta ni la conexión compartida de ChatGPT. Cierra Estudio y Claude Desktop antes de eliminar los datos. Esta eliminación no se puede deshacer.',
    mbConfirmation, MB_YESNO or MB_DEFBUTTON2);
  Arguments := '';
  if Choice = IDYES then
    Arguments := '--purge-installed-data'
  else if MsgBox('¿Eliminar solo las descargas locales de Faster Whisper y HF Xet? Se conservarán las clases, configuración y modelos de aceleración.',
    mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    Arguments := '--purge-installed-models';
  if Arguments <> '' then
  begin
    if not Exec(ExpandConstant('{app}\{#Exe}'), Arguments, '', SW_HIDE, ewWaitUntilTerminated, ExitCode) then
      MsgBox('No se pudo iniciar la limpieza. Los datos pueden seguir presentes.', mbError, MB_OK)
    else if ExitCode <> 0 then
      MsgBox('La limpieza no pudo completarse. Cierra Estudio y comprueba la carpeta de datos antes de eliminar archivos manualmente.', mbError, MB_OK);
  end;
end;
