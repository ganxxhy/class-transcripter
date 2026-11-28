"""Experimental recording bridge. UI calls are serialized to protect motor state."""
import threading
from recording_session import RecordingSession
from nucleo.config import cargar, guardar
from nucleo.motor import microfonos


class RecordingBridge:
    def __init__(self, session):
        self._session = session
        self._lock = threading.RLock()

    def snapshot(self):
        with self._lock:
            motor = self._session.motor
            return {"active": bool(motor.activo), "recording": bool(motor.activo and getattr(motor, "clase_id", None)),
                    "draining": bool(motor.transcribiendo()), "status": motor.estado_texto,
                    "level": max(0, min(1, float(motor.nivel))), "lines": list(motor.ultimas_lineas[-12:]),
                    "subject": motor.subject_name(motor.cfg, motor.clase_asig) if motor.clase_asig else None,
                    "seconds": motor.clase_muestras // 16000 if motor.clase_id else 0,
                    "pending": motor.pendientes(), "loading": bool(motor.cargando_modelo)}

    def subjects(self):
        return [{"id": item["id"], "name": item["nombre"]} for item in cargar()["asignaturas"]]

    def start_recording(self, mode, subject=None):
        with self._lock:
            motor = self._session.motor
            if motor.activo or motor.transcribiendo():
                raise RuntimeError("La grabación anterior sigue activa o terminando.")
            config = cargar()
            if not config["asignaturas"]:
                raise ValueError("Configura tus asignaturas primero.")
            if mode == "auto":
                if not config["horario"]:
                    raise ValueError("Configura tu horario primero.")
                subject = None
            elif mode != "manual" or subject not in {item["id"] for item in config["asignaturas"]}:
                raise ValueError("Selecciona una asignatura válida.")
            motor.cfg = config
            motor.iniciar(mode, subject)
            return self.snapshot()

    def stop_recording(self):
        with self._lock:
            if self._session.motor.activo:
                self._session.motor.parar()
            return self.snapshot()

    def change_subject(self, subject):
        with self._lock:
            if not self._session.motor.activo:
                raise RuntimeError("No hay una grabación activa.")
            if subject not in {item["id"] for item in cargar()["asignaturas"]}:
                raise ValueError("Asignatura no válida.")
            self._session.motor.cambiar_asignatura(subject)
            return self.snapshot()

    def microphones(self, refresh=False):
        with self._lock:
            if refresh and self._session.motor.activo:
                raise RuntimeError("Para la escucha antes de buscar entradas.")
            devices = microfonos(bool(refresh))
            selected = cargar()["ajustes"].get("microfono")
            if isinstance(selected, int):
                selected = next((item["nombre"] for item in devices if item["indice"] == selected), None)
            return {"devices": [item["nombre"] for item in devices], "selected": selected}

    def select_microphone(self, name):
        with self._lock:
            if self._session.motor.activo:
                raise RuntimeError("Para la escucha antes de cambiar la entrada.")
            if name is not None and name not in self.microphones()["devices"]:
                raise ValueError("Entrada no disponible.")
            config = cargar()
            config["ajustes"]["microfono"] = name
            guardar(config)
            self._session.motor.cfg = config
            return self.microphones()

    def request_close(self):
        with self._lock:
            if self._session.motor.activo:
                self._session.motor.parar()
            return not self._session.motor.transcribiendo()
