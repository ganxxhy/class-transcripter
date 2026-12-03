# Windows post-install launch

Estudio is installed per user (`PrivilegesRequired=lowest`). Inno Setup 6.7.1 enabled RedirectionGuard and inherited it in processes opened by Setup. In 6.7.4 the per-user case remains documented as a limitation. An inherited guard can interfere with the model cache's NTFS symlinks. The installer remains protected (`RedirectionGuard=yes`); only the application launch is delegated to the existing Explorer desktop using Windows Shell COM interfaces. No elevated helper, system policy change, model-cache rewrite or direct-process fallback is used.

The packaged `EstudioLauncher.exe` resolves the sibling `AgenteClases.exe` and requests `ShellExecute` from the desktop's `IShellDispatch2`. It opens the normal application, with the normal desktop user's environment. The Start menu and desktop shortcuts continue to reference the app itself. If the desktop shell is unavailable, the launcher fails without a direct fallback; an interactive installation displays instructions to open Estudio from Start. Silent updates remain noninteractive.

Build: CMake 3.20+, MSVC and the Windows SDK; the helper uses the static MSVC runtime. CI builds the helper and places it beside the app before Inno Setup compilation. Both the main installer and updater fixture use the same verified Inno Setup 6.7.4 compiler.

CI always runs the ordinary packaged Whisper smoke tests. When an interactive Explorer desktop is present, the real installer also requests the same broker to launch a real Whisper smoke using an explicitly marked temporary profile. The marker is needed because Explorer does not inherit Setup's test environment. A missing desktop is reported as a warning, not treated as a successful broker regression. The interactive first-launch workflow must be validated on Windows independently of that CI result.

Manual regression: install normally with a fresh backed-up profile and leave “Abrir Estudio ahora” checked. Complete first-run setup, prepare CPU Whisper `small`, verify the full download without restarting, then confirm ordinary reopen and silent-update data retention. Do not pass `/NOREDIRECTIONGUARD`.

References:

- https://jrsoftware.org/inno-setup/documentation/topic_setup_redirectionguard.htm
- https://jrsoftware.org/files/is6-whatsnew.htm
- https://learn.microsoft.com/windows/win32/shell/samples-execinexplorer
- https://devblogs.microsoft.com/oldnewthing/20131118-00/?p=2643
