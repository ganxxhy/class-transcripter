"""Opt-in source-only recording window for integration testing."""
from pathlib import Path
import ventana_web
from recording_session import RecordingSession
from recording_bridge import RecordingBridge


def run_recording_window():
    webview = ventana_web.importar_webview()
    session = RecordingSession()
    session.initialize_session()
    bridge = RecordingBridge(session)
    html = (Path(__file__).resolve().parents[1] / "prototypes" / "recording-window.html").read_text(encoding="utf-8")
    window = webview.create_window("Estudio (experimental)", html=html, js_api=bridge,
                                   width=540, height=720, min_size=(460, 520), confirm_close=False)
    window.events.closing += bridge.request_close
    session.prepare_session()
    try:
        ventana_web.iniciar(webview)
    finally:
        bridge.request_close()
        worker = session.motor._hilo_trans
        if worker is not None:
            worker.join()
        session.finish_session()
