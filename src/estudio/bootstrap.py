"""Composition root for desktop and MCP entry points."""
from estudio.infrastructure.audio import SoundDeviceInput
from estudio.nucleo.config import cargar, RUTA_DATOS


def build_repository():
    """Open mandatory SQLite storage, migrating legacy data on first use."""
    from estudio.infrastructure.storage_activation import ensure_sqlite
    from estudio.infrastructure.sqlite_store import SQLiteClassRepository
    return SQLiteClassRepository(ensure_sqlite(RUTA_DATOS))


def build_class_service():
    from estudio.application.classes import ClassService
    from estudio.infrastructure.status import read_status
    return ClassService(build_repository(), cargar, lambda: read_status(RUTA_DATOS))


def prefetch_speech_model(settings=None, log=print):
    """Download the faster-whisper model that CPU fallback relies on."""
    from estudio.infrastructure.whisper import Transcriptor
    settings = dict(cargar()["ajustes"] if settings is None else settings)
    if settings.get("dispositivo") in ("vulkan", "openvino", "cuda"):
        settings["dispositivo"] = "auto"
    Transcriptor(settings, log).cargar()


def build_transcriber(settings=None, log=print):
    from estudio.infrastructure.transcription import LocalTranscriber
    if settings is None:
        settings = cargar()["ajustes"]
    return LocalTranscriber(settings, RUTA_DATOS, log)


def download_vulkan_models(log=print):
    from pathlib import Path
    from estudio.infrastructure.vulkan_models import download_vulkan_models as download
    download(Path(RUTA_DATOS) / "vulkan", cargar()["ajustes"], log)


def download_openvino_model(log=print):
    from pathlib import Path
    from estudio.infrastructure.openvino_models import download_openvino_model as download
    download(Path(RUTA_DATOS) / "openvino", cargar()["ajustes"], log)


def acceleration_status(log=print, *, vendors=None):
    """Detect GPU vendors and installed engines without loading any GPU runtime."""
    from pathlib import Path
    from estudio.acceleration_advice import AccelerationStatus
    from estudio.infrastructure.gpu_detection import detect_gpu_vendors
    from estudio.infrastructure.openvino_runtime import install_running, pack_available
    from estudio.infrastructure.openvino_whisper import OpenVinoWhisper
    from estudio.infrastructure.vulkan_whisper import VulkanWhisper
    settings = cargar()["ajustes"]
    data = Path(RUTA_DATOS)
    vendors = detect_gpu_vendors() if vendors is None else vendors
    return AccelerationStatus(vendors, "intel" in vendors and OpenVinoWhisper(data / "openvino", settings, log).ready(),
                              VulkanWhisper(data / "vulkan", settings, log).installed(),
                              pack_available(), install_running(data / "openvino"))


def install_openvino_pack(log=print, include_model=True):
    """Download the OpenVINO runtime and model for Intel GPUs; returns a message when the model needs a manual step."""
    from pathlib import Path
    from estudio.infrastructure.openvino_runtime import install_acceleration_pack
    return install_acceleration_pack(Path(RUTA_DATOS) / "openvino", cargar()["ajustes"], log, include_model)


def build_motor(log=print, repository=None):
    from estudio.application.recording import RecordingEngine
    from estudio.infrastructure.recording_files import write_status, open_wave
    from estudio.nucleo import horario, resumen
    from estudio.nucleo.config import nombre_asignatura, resumen_en_pc
    repository = repository if repository is not None else build_repository()
    return RecordingEngine(log, transcriptor=build_transcriber(log=log),
                           repositorio=repository, audio_input=SoundDeviceInput(),
                           load_config=cargar, subject_name=nombre_asignatura,
                           current_subject=horario.asignatura_actual,
                           summary_enabled=resumen_en_pc, schedule_summary=resumen.en_segundo_plano,
                           write_status=lambda status: write_status(RUTA_DATOS, status),
                           open_wave=lambda cid, rate: open_wave(RUTA_DATOS, cid, rate))
