"""Recording lifecycle and serialized desktop operations, independent of Qt."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import RLock, Lock
import os
from bootstrap import build_motor, build_repository, acceleration_status, install_openvino_pack
from nucleo import resumen
from nucleo.config import RUTA_DATOS, cargar, guardar, resumen_en_pc
from nucleo.motor import microfonos
from device_choices import DEVICE_CHOICES
from acceleration_advice import acceleration_advice, install_done_text, vulkan_advice
from desktop_qt import summary_policy
from desktop_qt.audio_meter import MeteredAudioInput


class RecordingService:
    def __init__(self):
        self.cfg = cargar()
        self.logs = []
        self.repository = build_repository()
        self.motor = build_motor(log=self.log, repository=self.repository)
        self.motor.audio_input = MeteredAudioInput()
        self.motor.summary_enabled = lambda cfg: summary_policy.may_schedule(cfg, resumen_en_pc)
        self.motor.schedule_summary = self._schedule_automatic_summary
        self._lock = RLock()
        self._maintenance = False
        self._closing = False
        self._automatic_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="estudio-auto-summary")
        self._automatic_lock = Lock()
        self._automatic_jobs = []

    def prepare_session(self):
        summary_policy.recover_recordings(self)
        self.motor.precargar()
        self.motor.guardar_estado()

    def _schedule_automatic_summary(self, cid, log, *, repositorio):
        with self._automatic_lock:
            self._automatic_jobs = [f for f in self._automatic_jobs if not f.done()]
            self._automatic_jobs.append(self._automatic_executor.submit(resumen.generar_seguro, cid, log, repositorio=repositorio))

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
            with open(os.path.join(RUTA_DATOS, "agente.log"), "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d} {linea}\n")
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
        if not resumen_en_pc(cargar()):
            raise ValueError("Configura un proveedor de IA en Ajustes.")
        if not resumen.generar_seguro(cid, self.log, repositorio=self.repository, retry_completed=True):
            raise RuntimeError(self.repository.leer(cid).get("error_resumen") or "No se pudo generar el resumen.")

    def _require_available(self):
        if self._maintenance or self._closing:
            raise RuntimeError("Estudio está ocupado o cerrándose.")

    def snapshot(self):
        with self._lock:
            motor = self.motor
            live_id, live_subject, segments = motor.live_transcript()
            from desktop_qt.data import transcription_segments
            return {"active": bool(motor.activo), "recording": bool(motor.activo and getattr(motor, "clase_id", None)),
                    "draining": bool(motor.transcribiendo()), "status": motor.estado_texto, "audioSource": getattr(motor, "microfono_actual", ""),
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
            if subject not in {item["id"] for item in cargar()["asignaturas"]}:
                raise ValueError("Asignatura no válida.")
            self.motor.cambiar_asignatura(subject)
            return self.snapshot()

    def microphones(self, refresh=False):
        with self._lock:
            if refresh and self.motor.activo:
                raise RuntimeError("Para la escucha antes de buscar entradas.")
            devices = microfonos(bool(refresh))
            selected = cargar()["ajustes"].get("microfono")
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
            config = cargar()
            config["ajustes"]["microfono"] = name
            guardar(config)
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
            config = cargar()
            settings = config["ajustes"]
            restart = settings.get("modelo_whisper", "auto") != model or settings.get("dispositivo", "auto") != device
            settings.update(modelo_whisper=model, dispositivo=device, guardar_audio=save_audio)
            guardar(config)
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
        from infrastructure.gpu_detection import detect_gpu_vendors
        from infrastructure.vulkan_whisper import VulkanWhisper
        from infrastructure.vulkan_models import download_size
        settings = cargar()["ajustes"]
        vendors = detect_gpu_vendors()
        intel = {"detected": "intel" in vendors, "canInstall": False, "text": ""}
        if intel["detected"]:
            try:
                status = acceleration_status(log=self.log, vendors=vendors)
                advice = acceleration_advice(status, settings.get("dispositivo", "auto"))
                if advice:
                    intel.update(canInstall=advice.can_install, text=advice.text)
            except Exception as error:
                self.log(f"No se pudo comprobar OpenVINO: {error}")
                intel["text"] = "No se pudo comprobar OpenVINO. Consulta el registro."
        try:
            nvidia = self.cuda_status(vendors)
        except Exception as error:
            self.log(f"No se pudo comprobar CUDA: {error}")
            nvidia = {"detected": "nvidia" in vendors, "canInstall": False,
                      "text": "No se pudo comprobar CUDA. Consulta el registro."}
        try:
            engine = VulkanWhisper(os.path.join(RUTA_DATOS, "vulkan"), settings, self.log)
            model_present, vad_present = engine.model_resources()
            gpu_name, probe_error = engine.hardware_probe() if {"amd", "intel"}.intersection(vendors) else ("", "")
            model = settings.get("modelo_whisper", "auto")
            vulkan = vulkan_advice(vendors, installed=engine.installed(), model=model,
                                   model_present=model_present, vad_present=vad_present,
                                   device=settings.get("dispositivo", "auto"),
                                   bytes_missing=download_size(engine.directory, model), gpu_name=gpu_name,
                                   probe_error=probe_error)
        except Exception as error:
            self.log(f"No se pudo comprobar Vulkan: {error}")
            vulkan = {"detected": bool({"amd", "intel"}.intersection(vendors)), "canInstall": False,
                      "text": "No se pudo comprobar Vulkan. Consulta el registro."}
        return {"vendors": vendors, "nvidia": nvidia, "intel": intel, "vulkan": vulkan}

    def install_intel(self, confirmed, report=None):
        if confirmed is not True:
            raise RuntimeError("Instalación no confirmada.")
        self._begin_maintenance()
        try:
            status = acceleration_status(log=self.log)
            advice = acceleration_advice(status, cargar()["ajustes"].get("dispositivo", "auto"))
            if "intel" not in status.vendors or not advice or not advice.can_install:
                raise RuntimeError("Instalación no disponible.")
            note = install_openvino_pack(self._progress_logger(report))
            return note or install_done_text(cargar()["ajustes"].get("dispositivo", "auto"))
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
            if not self.hardware_status()["vulkan"]["canInstall"]:
                raise RuntimeError("La descarga de modelos Vulkan no está disponible o no es necesaria.")
            from bootstrap import download_vulkan_models
            download_vulkan_models(self._progress_logger(report))
            from infrastructure.vulkan_whisper import VulkanWhisper
            engine = VulkanWhisper(os.path.join(RUTA_DATOS, "vulkan"), cargar()["ajustes"], self.log)
            if not all(engine.model_resources()):
                raise RuntimeError("Los modelos Vulkan no están completos.")
            return "Modelos Vulkan preparados. Selecciona Vulkan en Dispositivo, guarda y reinicia Estudio para probar la GPU."
        finally:
            self._end_maintenance()

    def cuda_status(self, vendors=None):
        from infrastructure.cuda_runtime import status
        return status(os.path.join(RUTA_DATOS, "cuda"), vendors=vendors)

    def install_cuda(self, confirmed, report=None):
        if confirmed is not True:
            raise RuntimeError("Instalación no confirmada.")
        self._begin_maintenance()
        try:
            from infrastructure.cuda_runtime import install_runtime
            if not self.cuda_status()["canInstall"]:
                raise RuntimeError("La instalación de CUDA no está disponible o no es necesaria.")
            install_runtime(os.path.join(RUTA_DATOS, "cuda"), self._progress_logger(report))
            return "Runtime NVIDIA instalado. Reinicia Estudio para probar CUDA."
        finally:
            self._end_maintenance()
