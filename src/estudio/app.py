"""Official Estudio entry point for desktop, installers and headless services."""
import os
import sys
from datetime import datetime
from pathlib import Path
from estudio.paths import desktop_script, source_checkout, source_command
from estudio.runtime_contract import SETUP_RESTART_EXIT_CODE

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")


def configure_data_dir(args):
    if "--data-dir" in args:
        index = args.index("--data-dir")
        if index + 1 >= len(args) or args[index + 1].startswith("--"):
            raise ValueError("--data-dir requires a path")
        directory = Path(args[index + 1]).expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True)
        os.environ["AGENTE_CLASES_DATOS"] = str(directory)


def configure_weather(args):
    """Apply a process-local override before any desktop state is built."""
    if "--weather" not in args:
        return
    from estudio.presentation.desktop.weather import CONDITIONS
    index = args.index("--weather")
    if index + 1 >= len(args) or args[index + 1] not in CONDITIONS:
        raise ValueError("--weather requires one of: " + ", ".join(CONDITIONS))
    os.environ["ESTUDIO_WEATHER_OVERRIDE"] = args[index + 1]


def prepare_environment(args):
    configure_weather(args)
    configure_data_dir(args)
    from estudio.config.settings import RUTA_DATOS
    os.environ["HF_XET_CACHE"] = str(Path(RUTA_DATOS) / "hf-xet")
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        portaudio = os.path.join(sys._MEIPASS, "libportaudio.so.2")
        if os.path.isfile(portaudio):
            import ctypes.util
            find_library = ctypes.util.find_library
            ctypes.util.find_library = lambda name: portaudio if name == "portaudio" else find_library(name)


def run_offline_model_operation(operation):
    """Headless accelerator downloads must not race desktop maintenance."""
    from estudio.infrastructure.storage.file_lock import try_file_lock
    from estudio.config.settings import RUTA_DATOS
    with try_file_lock(str(Path(RUTA_DATOS) / ".recording.lock")) as acquired:
        if not acquired:
            raise RuntimeError("Cierra Estudio antes de preparar modelos desde la consola.")
        return operation()


def _temporary_command(args):
    """Parse only the optional development CLI; do not initialize settings or Qt."""
    import argparse
    import subprocess
    parser = argparse.ArgumentParser(prog="python -m estudio", add_help=False, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--temp-dir", action="store_true")
    action.add_argument("--reuse-temp-dir", metavar="ID")
    action.add_argument("--list-temp-dirs", action="store_true")
    action.add_argument("--delete-temp-dir", metavar="ID")
    action.add_argument("--delete-all-temp-dirs", action="store_true")
    parser.add_argument("--keep-temp-dir", action="store_true")
    options, remaining = parser.parse_known_args(args)
    if source_checkout() is None:
        parser.error("Los perfiles temporales solo están disponibles desde el código fuente.")
    launch = options.temp_dir or options.reuse_temp_dir is not None
    if not launch and (remaining or options.keep_temp_dir):
        parser.error("Los comandos de administración no admiten opciones de arranque.")
    if launch and any(arg == "--data-dir" or arg.startswith("--data-dir=") for arg in remaining):
        parser.error("--data-dir no se puede combinar con un perfil temporal.")
    if launch and any(arg in remaining for arg in ("--al-arrancar", "--buscar-actualizacion", "--reopen-after-update", "--test-installer-launch")):
        parser.error("Las actualizaciones del programa no están disponibles en perfiles temporales.")
    try:
        from estudio.infrastructure.system import temporary_profiles as profiles
        if launch and profiles.supervised_session():
            parser.error("No se puede crear otro perfil desde una sesión temporal activa.")
        if options.list_temp_dirs:
            entries = profiles.list_profiles()
            if not entries:
                print("No hay perfiles temporales gestionados.")
            for identifier, path, status in entries:
                label = {"available": "disponible", "active": "activo", "invalid": "no válido"}[status]
                print(f"{identifier}  [{label}]  {path}")
            return 0
        if not launch:
            ids = ([item[0] for item in profiles.list_profiles()] if options.delete_all_temp_dirs
                   else [options.delete_temp_dir])
            failed = False
            for identifier in ids:
                try:
                    profiles.delete_profile(identifier)
                    print(f"Eliminado: {identifier}")
                except (OSError, ValueError, RuntimeError) as error:
                    print(f"No eliminado: {identifier}: {error}", file=sys.stderr)
                    failed = True
            if not ids:
                print("No hay perfiles temporales gestionados.")
            return int(failed)
        configure_weather(remaining)
        with profiles.profile_session(options.reuse_temp_dir) as directory:
            print(f"Estudio · perfil temporal: {directory}", flush=True)
            env = dict(os.environ, AGENTE_CLASES_DATOS=str(directory), **{profiles.SESSION_ENV: directory.name})
            # The supervisor keeps the lease until the desktop process (including
            # Qt, worker threads and any supervised restart) has actually exited.
            child_args = remaining
            while True:
                result = subprocess.run(source_command() + child_args, env=env, check=False).returncode
                if result != SETUP_RESTART_EXIT_CODE:
                    break
                # The desktop requests a setup restart. Start a fresh Qt process
                # under the same lease instead of stacking waiting child processes.
                child_args = ["--setup"]
        if result == 0 and not options.keep_temp_dir:
            profiles.delete_profile(directory.name)
            print(f"Perfil temporal eliminado: {directory}")
        else:
            print(f"Perfil temporal conservado: {directory}")
        return result
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Estudio · perfiles temporales: {error}", file=sys.stderr)
        return 1


_TEMP_FLAGS = frozenset(("--temp-dir", "--reuse-temp-dir", "--keep-temp-dir",
                         "--list-temp-dirs", "--delete-temp-dir", "--delete-all-temp-dirs"))


def main(args=None):
    args = sys.argv[1:] if args is None else list(args)
    if any(arg.split("=", 1)[0] in _TEMP_FLAGS for arg in args):
        return _temporary_command(args)
    # Resolve the temporary registry only for an explicitly selected data path.
    # Normal source and installed launches must not depend on a working TEMP.
    supervised = False
    data_path = os.environ.get("AGENTE_CLASES_DATOS")
    if "--data-dir" in args:
        index = args.index("--data-dir")
        data_path = args[index + 1] if index + 1 < len(args) else None
    if data_path:
        from estudio.infrastructure.system import temporary_profiles as profiles
        try:
            supervised = "--data-dir" not in args and profiles.supervised_session()
            if not supervised and profiles.is_managed_path(data_path):
                print("Usa --reuse-temp-dir ID para abrir un perfil temporal gestionado.", file=sys.stderr)
                return 2
        except (OSError, ValueError, RuntimeError) as error:
            # Fail closed for explicit paths: do not bypass the managed-profile
            # lease protection if the registry cannot be resolved.
            print(f"Estudio · no se pudo comprobar el perfil: {error}", file=sys.stderr)
            return 2
    prepare_environment(args)
    if any(flag in args for flag in ("--check-uninstall-ready", "--purge-installed-data", "--purge-installed-models")):
        # Only the installed Windows application may run this maintenance.
        # Inno Setup asks for explicit confirmation; silent uninstall never calls it.
        if (sys.platform != "win32" or not getattr(sys, "frozen", False)
                or os.environ.get("AGENTE_CLASES_DATOS")):
            return 2
        from estudio.config import settings as config
        from estudio.infrastructure.system.uninstall_data import assert_standard_data_idle, purge_standard_data
        try:
            root = Path(config._documentos()) / "AgenteClases"
            if "--check-uninstall-ready" in args:
                assert_standard_data_idle(root)
                return 0
            if Path(sys.executable).resolve().is_relative_to(root.resolve()):
                raise ValueError("El programa está instalado dentro de la carpeta de datos.")
            purge_standard_data(root, config.RUTA_PUNTERO,
                                models_only="--purge-installed-models" in args)
        except (OSError, ValueError, RuntimeError) as error:
            print(f"No se pudieron eliminar todos los datos: {error}", file=sys.stderr)
            return 1
        return 0
    if "--test-installer-launch" in args:
        if sys.platform != "win32" or os.environ.get("ESTUDIO_INSTALLER_TEST") != "1":
            raise RuntimeError("Installer test mode is disabled")
        from estudio.infrastructure.system.updates import launch_windows_installer
        directory = Path(os.environ["ESTUDIO_INSTALLER_TEST_DIR"]).resolve()
        process = launch_windows_installer(
            str(directory / "installer-probe.exe"), str(directory / "install.log"))
        if process.wait(timeout=60) != 0:
            raise RuntimeError("Installer probe failed")
        if not (directory / "installed" / "probe.txt").is_file():
            raise RuntimeError("Installer probe did not install its marker")
        (directory / "launch.ok").write_text("ok", encoding="utf-8")
        return
    if "--migrate-sqlite" in args:
        from estudio.presentation.desktop.launch import migrate_sqlite
        return migrate_sqlite()
    if "--mcp" in args:
        from estudio.integrations.mcp import server as mcp_servidor
        mcp_servidor.main()
        return
    if "--integrar" in args or "--quitar-integracion" in args:
        if os.environ.get("AGENTE_CLASES_DATOS"):
            return 0
        from estudio.infrastructure.system import linux_desktop
        if "--quitar-integracion" in args:
            linux_desktop.uninstall()
            from estudio.integrations.mcp import registration as registrar_mcp
            registrar_mcp.registrar(quitar=True)
        else:
            linux_desktop.install(autostart=False)
        return
    if "--comprobar" in args:
        from estudio import comprobar
        comprobar.main()
        return
    if "--quitar-inicio" in args:
        from estudio.infrastructure.system.login_registration import LoginRegistration
        if os.environ.get("AGENTE_CLASES_DATOS"):
            return 0
        LoginRegistration(desktop_script()).set(False)
        return
    if "--registrar-mcp" in args or "--quitar-mcp" in args:
        if os.environ.get("AGENTE_CLASES_DATOS"):
            return 0
        from estudio.integrations.mcp import registration as registrar_mcp
        registrar_mcp.registrar(quitar="--quitar-mcp" in args)
        return
    if "--al-arrancar" in args or "--buscar-actualizacion" in args:
        from estudio.infrastructure.system import updates as actualizacion
        from estudio.presentation.desktop.update_dialog import show_update
        if "--al-arrancar" in args:
            actualizacion.novedades_si_toca(show_window=show_update)
        shown = actualizacion.comprobar_y_avisar(forzar="--forzar" in args, show_window=show_update)
        if "--reopen-after-update" in args and not shown:
            from estudio.presentation.desktop.update_dialog import launch_app
            launch_app()
        return
    if "--descargar-modelo-vulkan" in args:
        from estudio.bootstrap import download_vulkan_models
        try:
            run_offline_model_operation(download_vulkan_models)
        except Exception as error:
            print(f"No se pudieron descargar los modelos de Vulkan: {error}")
            sys.exit(1)
        return
    if "--instalar-openvino" in args:
        from estudio.bootstrap import install_openvino_pack
        try:
            note = run_offline_model_operation(lambda: install_openvino_pack(include_model="--sin-modelo" not in args))
        except Exception as error:
            print(f"No se pudo instalar OpenVINO: {error}")
            sys.exit(1)
        if note:
            print(f"Instalación incompleta: {note}")
            sys.exit(1)
        return
    if "--comprobar-openvino" in args:
        from estudio import comprobar
        comprobar.openvino()
        return
    if "--descargar-modelo-openvino" in args:
        from estudio.bootstrap import download_openvino_model
        try:
            run_offline_model_operation(download_openvino_model)
        except Exception as error:
            print(f"No se pudo descargar el modelo de OpenVINO: {error}")
            sys.exit(1)
        return
    if "--smoke-whisper" in args:
        data_dir = os.environ.get("AGENTE_CLASES_DATOS")
        # Explorer starts a clean process and does not inherit Setup's test environment.
        # Only an explicitly selected, marked test profile can opt into this smoke mode.
        installer_smoke = (
            sys.platform == "win32" and getattr(sys, "frozen", False)
            and "--data-dir" in args and data_dir
            and (Path(data_dir) / ".installer-whisper-smoke").is_file()
        )
        if not data_dir or (os.environ.get("ESTUDIO_QT_SMOKE") != "1" and not installer_smoke):
            raise RuntimeError("Whisper smoke mode requires an isolated data directory")
        # Whisper uses the private cache rooted in this isolated data directory.
        from estudio.comprobar import whisper_smoke
        return whisper_smoke()
    if "--descargar-modelo" in args:
        from estudio.bootstrap import prefetch_speech_model
        from estudio.config.settings import RUTA_DATOS
        directory = Path(RUTA_DATOS)
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / "model-download.log").open("a", encoding="utf-8") as log_file:
            def log(message):
                line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
                log_file.write(line + "\n")
                log_file.flush()
                print(line)
            try:
                run_offline_model_operation(lambda: prefetch_speech_model(log=log))
            except Exception as error:
                log(f"Error preparando el modelo de voz: {error}")
                return 1
        return 0
    from estudio.presentation.desktop.launch import run
    result = run(args)
    if result == SETUP_RESTART_EXIT_CODE:
        if supervised:
            return SETUP_RESTART_EXIT_CODE
        from estudio.presentation.desktop.update_dialog import launch_app
        launch_app("--setup")
        return 0
    if result == 75:
        if supervised:
            print("Las actualizaciones no están disponibles en perfiles temporales.", file=sys.stderr)
            return 1
        from estudio.presentation.desktop.update_dialog import launch_app
        launch_app("--buscar-actualizacion", "--forzar", "--reopen-after-update")
        return 0
    return result


def _registrar_error():
    """En el .exe no hay consola: si algo revienta, que quede escrito en error.log."""
    import traceback
    from estudio.config.settings import RAIZ
    try:
        os.makedirs(RAIZ, exist_ok=True)
        with open(os.path.join(RAIZ, "error.log"), "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] {' '.join(sys.argv[1:])}\n")
            traceback.print_exc(file=f)
    except Exception:
        pass


def cli():
    """Run the official entry point and preserve failure diagnostics."""
    try:
        return main() or 0
    except Exception:
        # Preserve regular runtime diagnostics without creating a source profile
        # merely because an argument was invalid before configuration was loaded.
        if (os.environ.get("AGENTE_CLASES_DATOS") or source_checkout() is None
                or "estudio.config.settings" in sys.modules):
            _registrar_error()
        raise


if __name__ == "__main__":
    raise SystemExit(cli())
