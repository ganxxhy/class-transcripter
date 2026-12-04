"""Class detail, task and summary operations.

The controller supplies state and scheduling; operations do not own a QObject.
"""


def open_class(controller, class_id):
    if controller.busy:
        return
    controller._detail_id = class_id
    controller._detail = {}
    controller._last_detail = 0.0
    controller.detailChanged.emit()
    if not controller._submit("open_detail", lambda: controller._collect(detail_id=class_id), action=True):
        controller.closeClass()


def close_class(controller):
    controller._last_detail = 0.0
    controller._detail_id = ""
    controller._detail = {}
    controller.detailChanged.emit()


def set_task(controller, key, done):
    def work():
        cid, sep, index = key.rpartition("~")
        if not sep or not index.isdigit() or int(index) >= len((controller.repo.leer(cid).get("resumen") or {}).get("destacados", [])):
            raise ValueError("La tarea ya no existe.")
        controller.repo.marcar_hecho(key, done)
    controller._action(work, detail_id=controller._detail_id)


def idle_class(controller, cid):
    return controller.session.require_idle_class(cid)


def move_class(controller, cid, subject):
    def work():
        controller._idle_class(cid)
        target = next((s for s in controller.config.cargar()["asignaturas"] if s["id"] == subject), None)
        if target is None:
            raise ValueError("Selecciona una asignatura válida.")
        controller.repo.actualizar(cid, asignatura=target["id"], nombre_asignatura=target["nombre"])
    controller._action(work, detail_id=cid, note="Clase movida.")


def delete_class(controller, cid):
    if controller.busy or controller._summary_running:
        controller.message.emit("Espera a que termine la operación en curso.", True)
        return
    def work():
        controller._idle_class(cid)
        controller.repo.eliminar(cid)
        return {**controller._collect(full=True, note="Clase eliminada."), "clearDetail": cid}
    controller._submit("action", work, action=True)


def generate_summary(controller, cid):
    if controller.busy or controller._summary_running:
        controller.message.emit("Ya hay una operación en curso.", True)
        return
    controller._summary_running = True
    controller._summary_target_id = cid
    controller._last_model = controller._last_detail = 0.0
    controller.busyChanged.emit()
    def work():
        controller.session.generate_manual_summary(cid)
    def done(f):
        controller.resultReady.emit("summary", None, f.exception())
    controller._summary_executor.submit(work).add_done_callback(done)
