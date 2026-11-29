"""Experimental recording bridge. UI calls are serialized to protect motor state."""
import threading
import subprocess
import sys
from pathlib import Path
from device_choices import DEVICE_CHOICES
from recording_session import RecordingSession
from nucleo.config import cargar, guardar, resumen_en_pc
from nucleo import resumen
from bootstrap import acceleration_status, install_openvino_pack
from acceleration_advice import acceleration_advice, install_done_text
from version import VERSION
from nucleo.motor import microfonos


def app_command(*args):
    """Launch another Estudio window from source or a packaged executable."""
    command = [sys.executable]
    if not getattr(sys, "frozen", False):
        command.append(str(Path(__file__).with_name("app.py")))
    return command + list(args)


class RecordingBridge:
    def __init__(self, session):
        self._session = session
        self._lock = threading.RLock()
        self._maintenance = False
        self._closing = False

    def _require_available(self):
        if self._maintenance or self._closing:
            raise RuntimeError("Estudio está ocupado o cerrándose.")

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
            self._require_available()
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
            self._require_available()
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
            if self._maintenance:
                raise RuntimeError("Espera a que termine la configuración o instalación.")
            self._closing = True
            if self._session.motor.activo:
                self._session.motor.parar()
            return not self._session.motor.transcribiendo()

    def open_hub(self, section="hoy"):
        if section not in ("hoy", "calendario"):
            raise ValueError("Sección no válida.")
        subprocess.Popen(app_command("--hub", section))

    def recent_logs(self):
        return list(self._session.logs)

    def settings(self):
        settings = cargar()["ajustes"]
        return {"model": settings.get("modelo_whisper", "auto"),
                "device": settings.get("dispositivo", "auto"),
                "save_audio": bool(settings.get("guardar_audio")),
                "devices": list(DEVICE_CHOICES)}

    def save_settings(self, model, device, save_audio):
        with self._lock:
            self._require_available()
            if self._session.motor.activo or self._session.motor.transcribiendo():
                raise RuntimeError("Espera a que termine la grabación.")
            if model not in ("auto", "small", "medium", "large-v3-turbo", "large-v3"):
                raise ValueError("Modelo no válido.")
            if device not in {key for key, label in DEVICE_CHOICES} or not isinstance(save_audio, bool):
                raise ValueError("Ajustes no válidos.")
            config = cargar()
            settings = config["ajustes"]
            restart = settings.get("modelo_whisper", "auto") != model or settings.get("dispositivo", "auto") != device
            settings.update(modelo_whisper=model, dispositivo=device, guardar_audio=save_audio)
            guardar(config)
            self._session.cfg = config
            return {"restart": restart}

    def maintenance_running(self):
        with self._lock:
            return self._maintenance

    def _begin_maintenance(self):
        with self._lock:
            self._require_available()
            if self._session.motor.activo or self._session.motor.transcribiendo():
                raise RuntimeError("Espera a que termine la grabación.")
            self._maintenance = True

    def _end_maintenance(self):
        with self._lock:
            self._maintenance = False

    def configure(self, section):
        if section not in ("summaries", "schedule"):
            raise ValueError("Sección no válida.")
        self._begin_maintenance()
        try:
            flag = "--resumenes" if section == "summaries" else "--editar-horario"
            subprocess.run(app_command("--asistente", flag), check=True)
            self._session.cfg = cargar()
            self._session.motor.cfg = self._session.cfg
            if resumen_en_pc(self._session.cfg):
                for cid in resumen.pendientes(repositorio=self._session.repository):
                    resumen.en_segundo_plano(cid, self._session.log, repositorio=self._session.repository)
        finally:
            self._end_maintenance()

    def check_updates(self):
        import actualizacion
        info = actualizacion.buscar(forzar=True)
        actualizacion.revisar_panel(info)
        if info and actualizacion.es_mas_nueva(info["version"]):
            subprocess.Popen(app_command("--buscar-actualizacion", "--forzar"))
            return "Actualización disponible."
        if info is None:
            return actualizacion.ultimo_error or "No he podido comprobar las actualizaciones."
        return f"Ya tienes la última versión ({VERSION})."

    def acceleration(self):
        advice = acceleration_advice(acceleration_status(log=self._session.log), cargar()["ajustes"].get("dispositivo", "auto"))
        return {"text": advice.text, "can_install": advice.can_install} if advice else {"text": "", "can_install": False}

    def install_intel(self, confirmed):
        if confirmed is not True:
            raise RuntimeError("Instalación no confirmada.")
        self._begin_maintenance()
        try:
            if not self.acceleration()["can_install"]:
                raise RuntimeError("Instalación no disponible.")
            note = install_openvino_pack(self._session.log)
            return note or install_done_text(cargar()["ajustes"].get("dispositivo", "auto"))
        finally:
            self._end_maintenance()
