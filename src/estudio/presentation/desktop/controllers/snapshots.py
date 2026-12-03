"""Worker-side snapshot collection and settings projection.

The controller supplies state and scheduling; operations do not own a QObject.
"""
import time
import os
from PySide6.QtCore import QUrl
from .. import profile
from .. import diagnostics
from .. import desktop_integration
from estudio.application import transcripts as transcript_model
from estudio.version import VERSION
from estudio.versioning import is_stable
from estudio.presentation.desktop.models import classes as classes_model
from estudio.presentation.desktop.models import dashboard as dashboard_model
from estudio.presentation.desktop.models import documents as documents_model


def read_settings(controller):
    cfg = controller.config.cargar()
    a = cfg["ajustes"]
    status = controller.chat.status()
    avatar = profile.avatar_path(getattr(controller.config, "RUTA_DATOS", "."), cfg.get("perfil", {}).get("jornada_avatar"))
    account_id = a.get("chatgpt_account_id") or status.get("active")
    account = next((item for item in status.get("accounts", []) if item.get("id") == account_id), {})
    provider_name = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini", "openai": "Compatible con OpenAI"}.get(a.get("proveedor", "claude"), "Sin configurar")
    if a.get("proveedor") == "chatgpt":
        provider_info = "Cuenta autorizada" if account.get("connected") else "Cuenta sin autorizar"
        if account.get("label"):
            provider_info += " · " + account["label"].rsplit(" · ", 1)[0]
        if status.get("paused") and account_id == status.get("active"):
            provider_info = "Uso en pausa · " + provider_info
    elif controller.config.resumen_en_pc(cfg):
        provider_info = "Configurado · conexión no verificada"
    else:
        provider_info = "Sin resúmenes locales"
    # Run hardware detection on the worker, never on the GUI thread.
    try:
        hardware = controller.session.hardware_status() if hasattr(controller.session, "hardware_status") else {}
    except Exception as error:
        hardware = {"error": "No se pudo comprobar la aceleración."}
        controller.session.log(f"No se pudo comprobar la aceleración: {error}")
    from estudio.infrastructure.transcription.models import model_storage
    try:
        storage = model_storage.inventory(controller.config.RUTA_DATOS, a, controller._loaded_model_name())
    except (OSError, ValueError) as error:
        storage = {"error": str(error), "models": [], "path": ""}
    try:
        storage["accelerators"] = model_storage.accelerator_inventory(controller.config.RUTA_DATOS, a, *controller._accelerator_state())
    except (OSError, ValueError) as error:
        storage["acceleratorError"] = str(error)
    from estudio.infrastructure.system import update_cache
    try:
        update_storage = update_cache.inventory(controller.config.RUTA_DATOS)
    except (OSError, ValueError) as error:
        update_storage = {"error": str(error)}
    from estudio.integrations.mcp import registration as registrar_mcp
    isolated = bool(os.environ.get("AGENTE_CLASES_DATOS"))
    mcp = {"available": 0, "registered": 0, "matching": 0, "invalid": 0} if isolated else registrar_mcp.status()
    mcp["isolated"] = isolated
    return {"appVersion": VERSION, "stableBuild": is_stable(VERSION), "storage": storage, "updateStorage": update_storage, "mcp": mcp, "hardware": hardware, "avatarUrl": QUrl.fromLocalFile(str(avatar.resolve())).toString() if avatar else "", "providerName": provider_name, "providerInfo": provider_info,
            "name": cfg.get("perfil", {}).get("nombre", ""), "studies": cfg.get("perfil", {}).get("estudios", ""),
            "model": a.get("modelo_whisper", "auto"), "device": a.get("dispositivo", "auto"), "saveAudio": bool(a.get("guardar_audio")),
            "provider": a.get("proveedor", "claude"), "mode": a.get("resumen_modo", ""), "chatModel": a.get("modelo_chatgpt", ""),
            "claudeModel": a.get("modelo_resumen", ""), "geminiModel": a.get("modelo_gemini", ""), "openaiModel": a.get("modelo_openai", ""),
            "baseUrl": a.get("openai_base_url", ""), "hubUrl": a.get("url_hub", ""), "chat": status,
            "devices": [{"value": k, "label": v} for k, v in controller.device_choices],
            "localSummaries": controller.config.resumen_en_pc(cfg), "keySaved": bool(controller.config.api_key(cfg)), "microphone": a.get("microfono") if isinstance(a.get("microfono"), str) else "",
            "startMargin": a.get("margen_inicio_min", 5), "breakMargin": a.get("margen_descanso_min", 15), "endMargin": a.get("margen_fin_min", 10)}


def collect(controller, *, full=False, settings=False, detail_id=None, note=""):
    state = controller.session.snapshot()
    state["logs"] = controller.session.recent_logs()[-200:]
    state["logEntries"] = diagnostics.entries(state["logs"])
    motor = controller.session.motor
    state["classId"] = (getattr(motor, "clase_id", None) or "") if state.get("active") else ""
    state["modelReady"] = getattr(getattr(motor, "transcriptor", None), "modelo", None) is not None and not getattr(motor, "model_load_failed", False)
    preparation = getattr(getattr(motor, "transcriptor", None), "preparation", {})
    state["modelPreparation"] = preparation if isinstance(preparation, dict) else {}
    state["modelDescription"] = str(getattr(getattr(motor, "transcriptor", None), "descripcion", "")) if state["modelReady"] else ""
    state["transcriptionFailed"] = bool(getattr(motor, "transcription_failed", False))
    state["meterIntervalMs"] = getattr(controller._meter, "meter_interval_ms", 0)
    # Audio has its own lightweight sampling signal.
    state.pop("level", None)
    state["subject"] = state.get("subject") or ""
    state["mode"] = getattr(controller.session.motor, "modo", None) or ""
    result = {"state": state}
    if full:
        records = controller.repo.listar()
        cfg = controller.config.cargar()
        result["desktop"] = desktop_integration.preferences(cfg)
        if controller._login_registration is not None:
            try:
                result["desktop"]["loginEnabled"] = controller._login_registration.enabled()
            except OSError:
                result["desktop"]["loginSupported"] = False
        result["model"] = dashboard_model.dashboard(cfg, records, set(controller.repo.leer_estado().get("hechos", [])), zone=controller._zone, capturing_id=state["classId"])
        if controller._accent_cache is not None:
            result["linuxAccent"] = controller._accent_cache.read()
        result["refreshed"] = time.monotonic()
    if settings:
        result["settings"] = controller._read_settings()
    if detail_id:
        try:
            r = controller.repo.leer(detail_id)
        except FileNotFoundError:
            result["clearDetail"] = detail_id
            return result
        document = documents_model.class_document(r)
        result["detail"] = {"id": detail_id, "title": (r.get("resumen") or {}).get("titulo") or r.get("nombre_asignatura") or "Clase",
                            "subject": r.get("nombre_asignatura", ""), "subjectId": r.get("asignatura", ""), "date": r.get("fecha", ""),
                            **classes_model.class_state(r, state["classId"]),
                            "summary": document, "summaryHtml": documents_model.printable_html(document) if document else "",
                            "summarySections": documents_model.summary_sections(r), "transcript": documents_model.transcription_text(r),
                            "segments": transcript_model.transcription_segments(r), "error": r.get("error_resumen") or ""}
        result["detailRefreshed"] = time.monotonic()
    if note:
        result["note"] = note
    return result
