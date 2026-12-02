"""Model storage and acceleration operations.

The controller supplies state and scheduling; operations do not own a QObject.
"""
from PySide6.QtWidgets import QFileDialog


def loaded_model_name(controller):
    engine = getattr(controller.session.motor, "transcriptor", None)
    return getattr(getattr(engine, "active", engine), "nombre_modelo", "") or ""


def accelerator_state(controller):
    engine = getattr(controller.session.motor, "transcriptor", None)
    active = getattr(engine, "active", None)
    active_name = ""
    if active is not None:
        if active is getattr(engine, "vulkan", None):
            active_name = "vulkan"
        elif active is getattr(engine, "openvino", None):
            active_name = "openvino"
    return getattr(engine, "settings", None), active_name


def refresh_model_storage(controller):
    controller._action(lambda: None, refresh_settings=True)


def choose_model_storage(controller):
    selected = QFileDialog.getExistingDirectory(None, "Carpeta para los modelos de Estudio")
    if not selected:
        return
    controller._change_model_storage(selected)


def reset_model_storage(controller):
    controller._change_model_storage("")


def migrate_model_storage(controller):
    selected = QFileDialog.getExistingDirectory(None, "Nueva ubicación para copiar los modelos de Estudio")
    if selected:
        controller._change_model_storage(selected, copy_models=True)


def change_model_storage(controller, parent, copy_models=False):
    def work():
        from estudio.infrastructure.transcription.models.model_storage import private_cache, import_cache
        controller.session._begin_maintenance()
        try:
            cfg = controller.config.cargar()
            source = private_cache(controller.config.RUTA_DATOS, cfg["ajustes"])
            cfg["ajustes"]["whisper_cache_parent"] = parent
            private_cache(controller.config.RUTA_DATOS, cfg["ajustes"], create=True)
            if copy_models and source.is_dir():
                result = import_cache(controller.config.RUTA_DATOS, cfg["ajustes"], source, report=controller.accelerationProgressEvent.emit)
                if result["incomplete"]:
                    raise RuntimeError("Hay modelos incompletos en el origen. Los originales se conservan; no se ha cambiado la ubicación.")
            controller.config.guardar(cfg)
            return "Ubicación guardada. Los archivos anteriores se conservan; reinicia Estudio."
        finally:
            controller.accelerationProgressEvent.emit("")
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def import_stored_models(controller):
    selected = QFileDialog.getExistingDirectory(None, "Selecciona una caché hub de Hugging Face de confianza")
    if not selected:
        return
    def work():
        from estudio.infrastructure.transcription.models.model_storage import import_cache
        controller.session._begin_maintenance()
        try:
            result = import_cache(controller.config.RUTA_DATOS, controller.config.cargar()["ajustes"], selected, report=controller.accelerationProgressEvent.emit)
            return f"Copiados: {result['copied']} · Ya disponibles: {result['skipped']} · Incompletos: {result['incomplete']}."
        finally:
            controller.accelerationProgressEvent.emit("")
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def prune_stored_blobs(controller):
    def work():
        from estudio.infrastructure.transcription.models.model_storage import prune_shared_blobs
        controller.session._begin_maintenance()
        try:
            count = prune_shared_blobs(controller.config.RUTA_DATOS, controller.config.cargar()["ajustes"])
            return f"Archivos compartidos huérfanos eliminados: {count}."
        finally:
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def remove_accelerator_model(controller, model_id):
    def work():
        from estudio.infrastructure.transcription.models.model_storage import remove_accelerator_model
        controller.session._begin_maintenance()
        try:
            remove_accelerator_model(controller.config.RUTA_DATOS, controller.config.cargar()["ajustes"], model_id, *controller._accelerator_state())
            return "Archivos de modelo eliminados. Se conservan el motor y sus bibliotecas."
        finally:
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def inspect_storage(controller):
    if controller.busy:
        controller.message.emit("Estudio está ocupado. Espera un momento.", True)
        return
    def work():
        from estudio.infrastructure.transcription.models.model_storage import storage_overview
        return {**controller._collect(full=True), "storageOverview": storage_overview(controller.config.RUTA_DATOS, controller.config.cargar()["ajustes"])}
    controller._submit("action", work, action=True)


def clean_update_storage(controller):
    def work():
        from estudio.infrastructure.system.update_cache import clean
        count = clean(controller.config.RUTA_DATOS)
        return f"Archivos de actualización eliminados: {count}."
    controller._action(work, refresh_settings=True)


def download_stored_model(controller, name):
    def work():
        from estudio.infrastructure.transcription.models.model_download import prepare_model, MODEL_REPOSITORIES
        if name not in MODEL_REPOSITORIES:
            raise ValueError("Modelo no reconocido.")
        controller.session._begin_maintenance()
        try:
            prepare_model(name, lambda phase, text, percent: controller.accelerationProgressEvent.emit(text + (f" · {percent}%" if percent is not None else "")), controller.session.log)
            return "Modelo descargado y comprobado."
        finally:
            controller.accelerationProgressEvent.emit("")
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def clean_incomplete_models(controller):
    def work():
        from estudio.infrastructure.transcription.models.model_storage import clean_incomplete
        controller.session._begin_maintenance()
        try:
            count = clean_incomplete(controller.config.RUTA_DATOS, controller.config.cargar()["ajustes"])
            return f"Descargas incompletas eliminadas: {count}."
        finally:
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def remove_stored_model(controller, repo):
    def work():
        from estudio.infrastructure.transcription.models.model_storage import remove_model
        controller.session._begin_maintenance()
        try:
            remove_model(controller.config.RUTA_DATOS, controller.config.cargar()["ajustes"], repo, controller._loaded_model_name())
            return "Modelo eliminado de la caché propia."
        finally:
            controller.session._end_maintenance()
    controller._action(work, refresh_settings=True)


def run_acceleration_install(controller, install, label):
    if controller.busy or controller._snapshot.get("loading") or controller._snapshot.get("active") or controller._snapshot.get("draining"):
        controller.message.emit("Espera a que termine la preparación o grabación.", True)
        return
    controller._set_acceleration_progress(f"Comprobando {label}…")
    def work():
        try:
            return install(True, controller.accelerationProgressEvent.emit)
        finally:
            controller.accelerationProgressEvent.emit("")
    controller._action(work, refresh_settings=True)


def install_cuda(controller):
    controller._install_acceleration(controller.session.install_cuda, "CUDA")


def install_acceleration(controller):
    controller._install_acceleration(controller.session.install_intel, "OpenVINO")


def install_vulkan(controller):
    controller._install_acceleration(controller.session.install_vulkan, "Vulkan")


def refresh_acceleration(controller):
    controller._action(lambda: None, refresh_settings=True)
