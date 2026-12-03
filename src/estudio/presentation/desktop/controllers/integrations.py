"""External integration and update actions.

The controller supplies state and scheduling; operations do not own a QObject.
"""
import os
from estudio.versioning import is_stable


def set_mcp_integration(controller, enabled):
    def work():
        from estudio.integrations.mcp import registration as registrar_mcp
        if os.environ.get("AGENTE_CLASES_DATOS"):
            raise RuntimeError("Integración externa desactivada en instancias aisladas.")
        before = registrar_mcp.status()
        if before["invalid"] or (enabled and not before["available"]):
            raise RuntimeError("No se puede modificar la configuración de Claude Desktop. Consulta el registro.")
        registrar_mcp.registrar(log=controller.session.log, quitar=not enabled)
        after = registrar_mcp.status()
        if after["invalid"] or (enabled and after["matching"] != after["available"]) or (not enabled and after["registered"]):
            raise RuntimeError("No se pudo completar la integración MCP.")
        return "Integración MCP actualizada. Reinicia Claude Desktop si está abierto."
    controller._action(work, refresh_settings=True)


def clean_test_startups(controller):
    def work():
        if os.environ.get("AGENTE_CLASES_DATOS"):
            raise RuntimeError("La limpieza del inicio no está disponible en una instancia aislada.")
        from estudio.infrastructure.system.login_registration import cleanup_test_startups
        removed = cleanup_test_startups()
        return f"Entradas de prueba eliminadas: {len(removed)}."
    controller._action(work, refresh_settings=True)


def chat_action(controller, action, account):
    if controller.busy:
        return
    def work():
        if controller.session.snapshot()["active"] or controller.session.snapshot()["draining"] or controller._summary_running:
            raise RuntimeError("Espera a que termine la grabación o el resumen.")
        if action == "models":
            models = controller.chat.models()
            output = controller._collect(settings=True)
            output["settings"]["chatModels"] = models
            return output
        if action == "connect":
            status = controller.chat.sign_in(account)
        elif action == "select":
            status = controller.chat.select(account)
        elif action == "disconnect":
            status = controller.chat.sign_out()
        elif action == "resume":
            status = controller.chat.resume()
        else:
            raise ValueError("Acción no válida.")
        return controller._collect(settings=True, note=status.get("warning") or "Cuenta actualizada. Guarda el proveedor para aplicar la selección.")
    controller._submit("action", work, action=True)


def release_notes(controller, version, notes):
    # Called on the GUI thread; configuration edits use the serialized worker.
    def work():
        cfg = controller.config.cargar()
        if cfg["ajustes"].get("ultima_version_vista") == version:
            return {}
        previous = cfg["ajustes"].get("ultima_version_vista")
        cfg["ajustes"]["ultima_version_vista"] = version
        controller.config.guardar(cfg)
        return {"releaseNotes": (version, notes)} if previous and notes else {}
    if not controller.busy and controller._future is None:
        controller._submit("release-notes", work)


def check_updates(controller):
    if controller.busy:
        return
    def collect_update():
        from estudio.infrastructure.system import updates as actualizacion
        from estudio.version import VERSION
        if not is_stable(VERSION):
            note = f"Compilación de desarrollo ({VERSION}). Actualizaciones estables desactivadas."
            return {**controller._collect(full=True, note=note), "updateVersion": ""}
        info = actualizacion.buscar(forzar=True)
        actualizacion.revisar_panel(info)
        newer = info and actualizacion.es_mas_nueva(info["version"])
        note = f"Versión {info['version']} disponible en GitHub." if newer else (actualizacion.ultimo_error or "No se pudo consultar la versión.") if info is None else f"Ya tienes la última versión ({VERSION})."
        return {**controller._collect(full=True, note=note), "updateVersion": info["version"] if newer else ""}
    controller._submit("action", collect_update, action=True)


def set_update_status(controller, text):
    controller._desktop_update({"updateStatus": text})


def request_setup(controller):
    if controller.busy or controller._snapshot.get("loading") or controller._snapshot.get("active") or controller._snapshot.get("draining") or controller._summary_running or getattr(controller.session, "automatic_summary_pending", lambda: False)():
        controller.message.emit("Espera a que terminen las tareas antes de abrir el asistente.", True)
        return
    controller.setup_after_exit = True
    controller.stopAndExit()


def request_update(controller):
    from estudio.version import VERSION
    if not is_stable(VERSION):
        controller.message.emit("Las compilaciones de desarrollo no se actualizan automáticamente.", True)
        return
    if controller.busy or controller._snapshot.get("loading") or controller._snapshot.get("active") or controller._snapshot.get("draining") or controller._summary_running or getattr(controller.session, "automatic_summary_pending", lambda: False)():
        controller.message.emit("Espera a que terminen las grabaciones, transcripciones y resúmenes antes de actualizar.", True)
        return
    controller.update_after_exit = True
    controller.stopAndExit()
