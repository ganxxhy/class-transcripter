"""Official Estudio entry point for desktop, installers and headless services."""
import os
import sys
from datetime import datetime
from pathlib import Path
from estudio.paths import desktop_script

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


def prepare_environment(args):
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


def main(args=None):
    args = sys.argv[1:] if args is None else list(args)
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
    if result == 76:
        from estudio.presentation.desktop.update_dialog import launch_app
        launch_app("--setup")
        return 0
    if result == 75:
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
        _registrar_error()
        raise


if __name__ == "__main__":
    raise SystemExit(cli())
