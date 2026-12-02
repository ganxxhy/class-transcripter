"""--comprobar: loads, inside the frozen app, everything it needs at run time.

CI runs this in the real AppImage, including Qt imports. Exits with 1 if anything fails to load.
"""
import sys


def main():
    fallos = []

    def probar(nombre, f):
        try:
            f()
            print(f"ok      {nombre}")
        except Exception as e:  # noqa: BLE001
            fallos.append(nombre)
            print(f"FALLA   {nombre}: {type(e).__name__}: {e}")

    def importar(*mods):
        def f():
            for m in mods:
                __import__(m)
        return f

    def audio():
        import sounddevice
        sounddevice.query_devices()  # abre PortAudio

    def transcripcion():
        import ctranslate2
        ctranslate2.get_supported_compute_types("cpu")
        import onnxruntime
        onnxruntime.get_available_providers()

    probar("Qt Quick", importar("PySide6.QtCore", "PySide6.QtGui", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickControls2", "PySide6.QtNetwork", "PySide6.QtSvg", "PySide6.QtWidgets", "PySide6.QtPrintSupport"))
    probar("imagen (Pillow)", importar("PIL.Image"))
    probar("audio (PortAudio)", audio)
    probar("transcripción (ctranslate2, onnxruntime)", transcripcion)
    probar("faster-whisper y av", importar("faster_whisper", "av"))
    probar("resumen (anthropic)", importar("anthropic"))
    sys.exit(1 if fallos else 0)


def openvino():
    """--comprobar-openvino: import the downloaded OpenVINO runtime inside the frozen app and list its devices."""
    from pathlib import Path
    from estudio.infrastructure.transcription.openvino.runtime import probe_runtime
    from estudio.config.settings import RUTA_DATOS
    try:
        message = f"ok openvino {probe_runtime(Path(RUTA_DATOS) / 'openvino')}"
        code = 0
    except Exception as e:  # noqa: BLE001
        message = f"FALLA openvino: {type(e).__name__}: {e}"
        code = 1
    print(message)
    Path(RUTA_DATOS).mkdir(parents=True, exist_ok=True)
    (Path(RUTA_DATOS) / "comprobar-openvino.txt").write_text(message + "\n", encoding="utf-8")
    sys.exit(code)


def whisper_smoke():
    """Download a real small public model and execute CPU inference in the frozen app."""
    import os
    from pathlib import Path
    from estudio.infrastructure.transcription.whisper.engine import Transcriptor
    root = Path(os.environ["AGENTE_CLASES_DATOS"])
    root.mkdir(parents=True, exist_ok=True)
    log_path = root / "whisper-smoke.log"
    marker = root / "whisper-smoke.ok"
    marker.unlink(missing_ok=True)
    with log_path.open("w", encoding="utf-8") as file:
        def log(message):
            file.write(str(message) + "\n")
            file.flush()
        try:
            backend = Transcriptor({"dispositivo": "cpu", "modelo_whisper": "tiny"}, log)
            backend.cargar()
            if backend.device != "cpu" or backend.nombre_modelo != "tiny":
                raise RuntimeError("Unexpected Whisper backend")
        except Exception as error:
            log(f"FALLA Whisper: {type(error).__name__}: {error}")
            return 1
    marker.write_text("ok", encoding="utf-8")
    return 0
