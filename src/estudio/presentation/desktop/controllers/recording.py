"""Recording and microphone actions.

The controller supplies state and scheduling; operations do not own a QObject.
"""
from estudio.domain import academics


def require_recording_ready(controller):
    motor = controller.session.motor
    if getattr(motor, "cargando_modelo", False) or getattr(motor, "model_load_failed", False) or getattr(getattr(motor, "transcriptor", None), "modelo", None) is None:
        raise RuntimeError("Whisper todavía no está preparado. Revisa Grabaciones.")


def retry_model(controller):
    def work():
        motor = controller.session.motor
        if motor.activo or motor.transcribiendo() or motor.cargando_modelo:
            return
        motor.precargar()
    controller._action(work)


def create_subject_and_record(controller, name, color, source="microphone"):
    controller._auto_pending = False
    def work():
        controller._require_recording_ready()
        subject_id = ""
        def edit(cfg):
            nonlocal subject_id
            subject_id = academics.add_subject(cfg, name, color)
        controller._edit_config(edit)
        try:
            if source == "microphone":
                controller.session.start_recording("manual", subject_id)
            else:
                controller.session.start_recording("manual", subject_id, source=source)
        except Exception as exc:
            raise RuntimeError(f"Asignatura creada, pero no se pudo iniciar la grabación: {exc}") from exc
    controller._action(work, note="Asignatura creada. Grabación iniciada.")


def start_recording(controller, subject, source="microphone"):
    controller._auto_pending = False
    def work():
        controller._require_recording_ready()
        if source == "microphone":
            controller.session.start_recording("manual" if subject else "auto", subject or None)
        else:
            controller.session.start_recording("manual", subject, source=source)
    controller._action(work)


def stop_recording(controller):
    controller._action(controller.session.stop_recording)


def change_subject(controller, subject):
    controller._action(lambda: controller.session.change_subject(subject))


def microphones(controller):
    controller._load_microphones(False)


def refresh_microphones(controller):
    controller._load_microphones(True)


def load_microphones(controller, refresh):
    def work():
        result = controller._collect(settings=True)
        info = controller.session.microphones(refresh)
        result["settings"]["microphones"] = [""] + info["devices"]
        result["settings"]["microphone"] = info["selected"] or ""
        return result
    controller._submit("action", work, action=True)


def test_microphone(controller):
    if controller.busy or controller._snapshot.get("active") or controller._snapshot.get("draining"):
        return
    from PySide6.QtWidgets import QMessageBox
    if QMessageBox.question(None, "Probar micrófono", "Se activará temporalmente el micrófono. No se guardará ni transcribirá audio. ¿Continuar?") != QMessageBox.StandardButton.Yes:
        return
    controller._auto_pending = False
    controller._timer.stop()
    controller._mic_testing = True
    controller.busyChanged.emit()
    try:
        from ..microphone_test import run_microphone_test
        run_microphone_test(controller.config.cargar()["ajustes"].get("microfono"))
    except Exception as error:
        controller.message.emit(f"No se pudo probar el micrófono: {error}", True)
    finally:
        controller._mic_testing = False
        controller.busyChanged.emit()
        if not controller._closed:
            controller._timer.start()


def select_microphone(controller, name):
    controller._action(lambda: controller.session.select_microphone(name or None), refresh_settings=True, note="Micrófono guardado.")
