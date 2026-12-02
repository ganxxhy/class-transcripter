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
    from estudio.infrastructure.hardware_maintenance import acceleration_status as inspect
    return inspect(cargar()["ajustes"], RUTA_DATOS, log, vendors=vendors)


def install_openvino_pack(log=print, include_model=True):
    from estudio.infrastructure.hardware_maintenance import install_openvino_pack as install
    return install(cargar()["ajustes"], RUTA_DATOS, log, include_model)


def build_motor(log=print, repository=None, *, audio_input=None):
    from estudio.application.recording import RecordingEngine
    from estudio.infrastructure.recording_files import write_status, open_wave
    from estudio.nucleo import horario, resumen
    from estudio.nucleo.config import nombre_asignatura, resumen_en_pc
    repository = repository if repository is not None else build_repository()
    return RecordingEngine(log, transcriptor=build_transcriber(log=log),
                           repositorio=repository, audio_input=SoundDeviceInput() if audio_input is None else audio_input,
                           load_config=cargar, subject_name=nombre_asignatura,
                           current_subject=horario.asignatura_actual,
                           summary_enabled=resumen_en_pc, schedule_summary=resumen.en_segundo_plano,
                           write_status=lambda status: write_status(RUTA_DATOS, status),
                           open_wave=lambda cid, rate: open_wave(RUTA_DATOS, cid, rate))


def build_recording_service():
    """Wire the session's application ports to the concrete local adapters."""
    from estudio.application.recording_service import RecordingService
    from estudio.infrastructure.audio import microfonos
    from estudio.infrastructure.audio_meter import MeteredAudioInput
    from estudio.infrastructure.hardware_maintenance import HardwareMaintenance
    from estudio.infrastructure.recording_files import append_recording_log
    from estudio.nucleo.config import guardar, resumen_en_pc
    from estudio.nucleo.resumen import generar_seguro

    return RecordingService(
        repository=build_repository(),
        motor_factory=lambda log, repository: build_motor(log, repository, audio_input=MeteredAudioInput()),
        load_config=cargar, save_config=guardar, provider_enabled=resumen_en_pc,
        generate_summary=generar_seguro, list_microphones=microfonos,
        hardware=HardwareMaintenance(cargar, RUTA_DATOS),
        log_sink=lambda line: append_recording_log(RUTA_DATOS, line),
    )
