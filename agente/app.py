"""Official Estudio entry point for desktop, installers and headless services."""
import os
import sys
from datetime import datetime
from pathlib import Path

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
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        portaudio = os.path.join(sys._MEIPASS, "libportaudio.so.2")
        if os.path.isfile(portaudio):
            import ctypes.util
            find_library = ctypes.util.find_library
            ctypes.util.find_library = lambda name: portaudio if name == "portaudio" else find_library(name)


def main(args=None):
    args = sys.argv[1:] if args is None else list(args)
    prepare_environment(args)
    if "--test-installer-launch" in args:
        if sys.platform != "win32" or os.environ.get("ESTUDIO_INSTALLER_TEST") != "1":
            raise RuntimeError("Installer test mode is disabled")
        from actualizacion import launch_windows_installer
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
        from desktop_qt.launch import migrate_sqlite
        return migrate_sqlite()
    if "--mcp" in args:
        import mcp_servidor
        mcp_servidor.main()
        return
    if "--integrar" in args or "--quitar-integracion" in args:
        import linux_desktop
        if "--quitar-integracion" in args:
            linux_desktop.uninstall()
        else:
            linux_desktop.install(autostart=False)
        return
    if "--comprobar" in args:
        import comprobar
        comprobar.main()
        return
    if "--quitar-inicio" in args:
        from desktop_qt.desktop_integration import LoginRegistration
        LoginRegistration(Path(__file__)).set(False)
        return
    if "--registrar-mcp" in args or "--quitar-mcp" in args:
        import registrar_mcp
        registrar_mcp.registrar(quitar="--quitar-mcp" in args)
        return
    if "--al-arrancar" in args or "--buscar-actualizacion" in args:
        import actualizacion
        if "--al-arrancar" in args:
            actualizacion.novedades_si_toca()
        shown = actualizacion.comprobar_y_avisar(forzar="--forzar" in args)
        if "--reopen-after-update" in args and not shown:
            from desktop_qt.update_dialog import launch_app
            launch_app()
        return
    if "--descargar-modelo-vulkan" in args:
        from bootstrap import download_vulkan_models
        try:
            download_vulkan_models()
        except Exception as error:
            print(f"No se pudieron descargar los modelos de Vulkan: {error}")
            sys.exit(1)
        return
    if "--instalar-openvino" in args:
        from bootstrap import install_openvino_pack
        try:
            note = install_openvino_pack(include_model="--sin-modelo" not in args)
        except Exception as error:
            print(f"No se pudo instalar OpenVINO: {error}")
            sys.exit(1)
        if note:
            print(f"Instalación incompleta: {note}")
            sys.exit(1)
        return
    if "--comprobar-openvino" in args:
        import comprobar
        comprobar.openvino()
        return
    if "--descargar-modelo-openvino" in args:
        from bootstrap import download_openvino_model
        try:
            download_openvino_model()
        except Exception as error:
            print(f"No se pudo descargar el modelo de OpenVINO: {error}")
            sys.exit(1)
        return
    if "--smoke-whisper" in args:
        if os.environ.get("ESTUDIO_QT_SMOKE") != "1" or not os.environ.get("AGENTE_CLASES_DATOS"):
            raise RuntimeError("Whisper smoke mode requires an isolated data directory")
        # Isolate the cache before importing Hugging Face (also tests frozen networking).
        os.environ["HF_HUB_CACHE"] = str(Path(os.environ["AGENTE_CLASES_DATOS"]) / "hf-cache")
        from comprobar import whisper_smoke
        return whisper_smoke()
    if "--descargar-modelo" in args:
        from bootstrap import prefetch_speech_model
        from nucleo.config import RUTA_DATOS
        directory = Path(RUTA_DATOS)
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / "model-download.log").open("a", encoding="utf-8") as log_file:
            def log(message):
                line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
                log_file.write(line + "\n")
                log_file.flush()
                print(line)
            try:
                prefetch_speech_model(log=log)
            except Exception as error:
                log(f"Error preparando el modelo de voz: {error}")
                return 1
        return 0
    from desktop_qt.launch import run
    result = run(args)
    if result == 76:
        from desktop_qt.update_dialog import launch_app
        launch_app("--setup")
        return 0
    if result == 75:
        from desktop_qt.update_dialog import launch_app
        launch_app("--buscar-actualizacion", "--forzar", "--reopen-after-update")
        return 0
    return result


def _registrar_error():
    """En el .exe no hay consola: si algo revienta, que quede escrito en error.log."""
    import traceback
    from nucleo.config import RAIZ
    try:
        os.makedirs(RAIZ, exist_ok=True)
        with open(os.path.join(RAIZ, "error.log"), "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] {' '.join(sys.argv[1:])}\n")
            traceback.print_exc(file=f)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        raise SystemExit(main() or 0)
    except Exception:
        _registrar_error()
        raise
