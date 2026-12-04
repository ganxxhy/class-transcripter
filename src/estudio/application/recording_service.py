"""Recording session use cases; concrete adapters are injected at composition."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import RLock, Lock

from estudio.device_choices import DEVICE_CHOICES
from estudio.domain.ports import RecoveryRepository, HardwareMaintenancePort
from estudio.application import summary_policy
from estudio.application.transcripts import transcription_segments


class RecordingService:
    def __init__(self, *, repository: RecoveryRepository, motor_factory, load_config,
                 save_config, provider_enabled, generate_summary, list_microphones,
                 hardware: HardwareMaintenancePort, log_sink):
        self.load_config = load_config
        self.save_config = save_config
        self.provider_enabled = provider_enabled
        self.generate_summary = generate_summary
        self.list_microphones = list_microphones
        self.hardware = hardware
        self.log_sink = log_sink
        self.cfg = self.load_config()
        self.logs = []
        self.repository = repository
        self.motor = motor_factory(self.log, repository)
        self.motor.summary_enabled = lambda cfg: summary_policy.may_schedule(cfg, self.provider_enabled)
        self.motor.schedule_summary = self._schedule_automatic_summary
        self._lock = RLock()
        self._maintenance = False
        self._closing = False
        self._automatic_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="estudio-auto-summary")
        self._automatic_lock = Lock()
        self._automatic_jobs = []

    def prepare_session(self):
        summary_policy.recover_recordings(self.repository, self.log)
        self.motor.precargar()
        self.motor.guardar_estado()

    def _schedule_automatic_summary(self, cid, log, *, repositorio):
        with self._automatic_lock:
            self._automatic_jobs = [f for f in self._automatic_jobs if not f.done()]
            self._automatic_jobs.append(self._automatic_executor.submit(self.generate_summary, cid, log, repositorio=repositorio))

    def automatic_summary_pending(self):
        with self._automatic_lock:
            return any(not f.done() for f in self._automatic_jobs)

    def finish_session(self):
        if self.motor.activo:
            self.motor.parar()
        if self.motor.transcribiendo():
            self.motor._hilo_trans.join()
        self._automatic_executor.shutdown(wait=True)
        self.motor.guardar_estado()

    def log(self, msg):
        linea = f"{datetime.now():%H:%M:%S}  {msg}"
        self.logs = (self.logs + [linea])[-200:]
        try:
            self.log_sink(f"{datetime.now():%Y-%m-%d} {linea}\n")
        except Exception:
            pass

    def require_idle_class(self, cid):
        record = self.repository.leer(cid)
        if record.get("en_curso") or record.get("estado_resumen") in ("en_cola", "generando"):
            raise RuntimeError("Espera a que termine el procesamiento de la clase.")
        return record

    def generate_manual_summary(self, cid):
        record = self.require_idle_class(cid)
        if not record.get("segmentos"):
            raise ValueError("Esta clase no tiene transcripción.")
        if not self.provider_enabled(self.load_config()):
            raise ValueError("Configura un proveedor de IA en Ajustes.")
        if not self.generate_summary(cid, self.log, repositorio=self.repository, retry_completed=True):
            raise RuntimeError(self.repository.leer(cid).get("error_resumen") or "No se pudo generar el resumen.")

    def _require_available(self):
        if self._maintenance or self._closing:
            raise RuntimeError("Estudio está ocupado o cerrándose.")

    def snapshot(self):
        with self._lock:
            motor = self.motor
            live_id, live_subject, segments = motor.live_transcript()
            return {"active": bool(motor.activo), "recording": bool(motor.activo and getattr(motor, "clase_id", None)),
                    "draining": bool(motor.transcribiendo()), "status": motor.estado_texto,
                    "audioSource": getattr(motor, "microfono_actual", "") if motor.activo else "",
                    "level": max(0, min(1, float(motor.nivel))), "liveClassId": live_id, "liveSubject": live_subject,
                    "liveSegments": transcription_segments({"segmentos": segments}),
                    "subject": motor.subject_name(motor.cfg, motor.clase_asig) if motor.clase_asig else None,
                    "seconds": motor.clase_muestras // 16000 if motor.clase_id else 0,
                    "pending": motor.pendientes(), "loading": bool(motor.cargando_modelo)}

    def start_recording(self, mode, subject=None, *, source="microphone"):
        with self._lock:
            self._require_available()
            motor = self.motor
            if motor.activo or motor.transcribiendo():
                raise RuntimeError("La grabación anterior sigue activa o terminando.")
            if motor.cargando_modelo or motor.model_load_failed or motor.transcriptor.modelo is None:
                raise RuntimeError("Whisper todavía no está preparado.")
            config = self.load_config()
            if not config["asignaturas"]:
                raise ValueError("Configura tus asignaturas primero.")
            if mode == "auto":
                if not config["horario"]:
                    raise ValueError("Configura tu horario primero.")
                subject = None
            elif mode != "manual" or subject not in {item["id"] for item in config["asignaturas"]}:
                raise ValueError("Selecciona una asignatura válida.")
            motor.cfg = config
            if source == "microphone":
                motor.iniciar(mode, subject)
            else:
                motor.iniciar(mode, subject, source=source)
            return self.snapshot()

    def stop_recording(self):
        with self._lock:
            if self.motor.activo:
                self.motor.parar()
            return self.snapshot()

    def change_subject(self, subject):
        with self._lock:
            if not self.motor.activo:
                raise RuntimeError("No hay una grabación activa.")
            if subject not in {item["id"] for item in self.load_config()["asignaturas"]}:
                raise ValueError("Asignatura no válida.")
            self.motor.cambiar_asignatura(subject)
            return self.snapshot()

    def microphones(self, refresh=False):
        with self._lock:
            if refresh and self.motor.activo:
                raise RuntimeError("Para la escucha antes de buscar entradas.")
            devices = self.list_microphones(bool(refresh))
            selected = self.load_config()["ajustes"].get("microfono")
            if isinstance(selected, int):
                selected = next((item["nombre"] for item in devices if item["indice"] == selected), None)
            return {"devices": [item["nombre"] for item in devices], "selected": selected}

    def select_microphone(self, name):
        with self._lock:
            self._require_available()
            if self.motor.activo:
                raise RuntimeError("Para la escucha antes de cambiar la entrada.")
            if name is not None and name not in self.microphones()["devices"]:
                raise ValueError("Entrada no disponible.")
            config = self.load_config()
            config["ajustes"]["microfono"] = name
            self.save_config(config)
            self.motor.cfg = config
            return self.microphones()

    def request_close(self):
        with self._lock:
            if self._maintenance:
                raise RuntimeError("Espera a que termine la configuración o instalación.")
            self._closing = True
            if self.motor.activo:
                self.motor.parar()
            return not self.motor.transcribiendo()

    def recent_logs(self):
        return list(self.logs)

    def save_settings(self, model, device, save_audio):
        with self._lock:
            self._require_available()
            if self.motor.activo or self.motor.transcribiendo():
                raise RuntimeError("Espera a que termine la grabación.")
            if model not in ("auto", "small", "medium", "large-v3-turbo", "large-v3"):
                raise ValueError("Modelo no válido.")
            if device not in {key for key, label in DEVICE_CHOICES} or not isinstance(save_audio, bool):
                raise ValueError("Ajustes no válidos.")
            config = self.load_config()
            settings = config["ajustes"]
            restart = settings.get("modelo_whisper", "auto") != model or settings.get("dispositivo", "auto") != device
            settings.update(modelo_whisper=model, dispositivo=device, guardar_audio=save_audio)
            self.save_config(config)
            self.cfg = config
            return {"restart": restart}

    def _begin_maintenance(self):
        with self._lock:
            self._require_available()
            if self.motor.activo or self.motor.transcribiendo() or self.motor.cargando_modelo:
                raise RuntimeError("Espera a que termine la grabación o la preparación del modelo.")
            self._maintenance = True

    def _end_maintenance(self):
        with self._lock:
            self._maintenance = False

    def hardware_status(self):
        return self.hardware.hardware_status(self.log)

    def install_intel(self, confirmed, report=None):
        if confirmed is not True:
            raise RuntimeError("Instalación no confirmada.")
        self._begin_maintenance()
        try:
            return self.hardware.install_intel(self.log, self._progress_logger(report))
        finally:
            self._end_maintenance()

    def _progress_logger(self, report):
        def log(message):
            self.log(message)
            if report:
                report(message)
        return log

    def install_vulkan(self, confirmed, report=None):
        if confirmed is not True:
            raise RuntimeError("Instalación no confirmada.")
        self._begin_maintenance()
        try:
            return self.hardware.install_vulkan(self.log, self._progress_logger(report))
        finally:
            self._end_maintenance()

    def cuda_status(self, vendors=None):
        return self.hardware.cuda_status(vendors)

    def install_cuda(self, confirmed, report=None):
        if confirmed is not True:
            raise RuntimeError("Instalación no confirmada.")
        self._begin_maintenance()
        try:
            return self.hardware.install_cuda(self.log, self._progress_logger(report))
        finally:
            self._end_maintenance()
