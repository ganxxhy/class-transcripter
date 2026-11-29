"""Opt-in recording window for integration testing."""
from pathlib import Path
import sys
import threading
import ventana_web
from recording_session import RecordingSession
from recording_bridge import RecordingBridge


class WindowLifecycle:
    def __init__(self, window, bridge, session):
        self.window = window
        self.bridge = bridge
        self.session = session
        self.tray = None
        self.exiting = False
        self.exit_lock = threading.Lock()

    def show(self, *_):
        self.window.show()
        self.window.restore()

    def hide(self):
        try:
            if self.tray is None:
                import pystray
                import tema
                menu = pystray.Menu(
                    pystray.MenuItem("Mostrar", self.show, default=True),
                    pystray.MenuItem("Abrir Mis clases", lambda *_: self.bridge.open_hub()),
                    pystray.MenuItem("Parar y salir", self.stop_and_exit),
                )
                self.tray = pystray.Icon("estudio_recording", tema.icono(64), "Estudio", menu)
                self.tray.run_detached()
            # Keep a taskbar entry even if the desktop does not expose tray icons.
            self.window.minimize()
            return True
        except Exception as error:
            self.session.log(f"No se pudo iniciar la bandeja: {error}")
            self.window.minimize()
            return True

    def closing(self):
        if self.exiting:
            return True
        if self.bridge.maintenance_running():
            return False
        motor = self.session.motor
        if motor.activo or motor.transcribiendo():
            self.hide()
            return False
        try:
            self.bridge.request_close()
        except RuntimeError:
            return False
        return True

    def stop_and_exit(self, *_):
        if not self.exit_lock.acquire(blocking=False):
            return
        def finish():
            try:
                self.bridge.request_close()
                worker = self.session.motor._hilo_trans
                if worker is not None:
                    worker.join(timeout=60)
                    if worker.is_alive():
                        self.session.log("La transcripción sigue terminando; vuelve a intentar cerrar más tarde.")
                        return
                self.exiting = True
                self.window.destroy()
            except Exception as error:
                self.session.log(f"No se pudo cerrar Estudio: {error}")
            finally:
                self.exit_lock.release()
        threading.Thread(target=finish, daemon=True).start()


def run_recording_window(auto_start=False):
    webview = ventana_web.importar_webview()
    session = RecordingSession()
    session.initialize_session()
    bridge = RecordingBridge(session)
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    html = (root / "prototypes" / "recording-window.html").read_text(encoding="utf-8")
    from design_tokens import apply_web_palette, apply_local_fonts
    html = apply_local_fonts(apply_web_palette(html))
    html = html.replace("Programación avanzada</h2>", "Sin clase activa</h2>")
    html = html.replace("Clase de ejemplo · 16:00 – 18:00", "Transcripción de clases")
    html = html.replace("Micrófono integrado (ejemplo)", "Buscando entradas…")
    html = html.replace("Nivel simulado", "Nivel del micrófono")
    html = html.replace("La transcripción aparecerá aquí al iniciar la simulación.", "La transcripción aparecerá aquí al iniciar la grabación.")
    html = html.replace("Prototipo visual · No graba audio ni modifica tus datos.", "Estudio · Grabación local")
    html = html.replace("<title>Estudio · Prototipo</title>", "<title>Estudio</title>")
    html = html.replace("<script>\nconst byId", "<script>window.ESTUDIO_RECORDING_LOCAL=true;</script><script>\nconst byId")
    window = webview.create_window("Estudio (experimental)", html=html, js_api=bridge,
                                   width=540, height=720, min_size=(460, 520), confirm_close=False)
    lifecycle = WindowLifecycle(window, bridge, session)
    window.events.closing += lifecycle.closing
    started = threading.Event()
    def on_loaded():
        if started.is_set():
            return
        started.set()
        if auto_start and session.cfg["horario"]:
            try:
                bridge.start_recording("auto")
                lifecycle.hide()
            except Exception as error:
                session.log(f"No se pudo empezar en automático: {error}")
    window.events.loaded += on_loaded
    session.prepare_session()
    try:
        ventana_web.iniciar(webview)
    finally:
        bridge.request_close()
        worker = session.motor._hilo_trans
        if worker is not None:
            worker.join()
        if lifecycle.tray is not None:
            lifecycle.tray.stop()
        session.finish_session()
