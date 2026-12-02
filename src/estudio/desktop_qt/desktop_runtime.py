"""Qt desktop shell; desktop notifications remain independent of the Linux tray."""
from concurrent.futures import ThreadPoolExecutor
import sys
from threading import Event
import time

from PySide6.QtCore import QObject, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QWindow
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from . import desktop_integration as integration


def available_update(*, download=False, report=lambda text: None, announce=lambda version: None, cancelled=lambda: False):
    from estudio.version import VERSION
    if str(VERSION).endswith("-dev") or str(VERSION).startswith("0.0."):
        return ""
    from estudio.infrastructure.system import updates as actualizacion
    info = actualizacion.buscar()
    actualizacion.revisar_panel(info)
    skipped = actualizacion._ajuste("version_saltada")
    if not info or info["version"] == skipped or not actualizacion.es_mas_nueva(info["version"]):
        report("")
        return ""
    version = info["version"]
    announce(version)
    report(f"Estudio {version} disponible")
    if download and getattr(sys, "frozen", False) and info.get("sha256"):
        from estudio.infrastructure.system.update_cache import stage
        from estudio.config.settings import RUTA_DATOS
        try:
            stage(RUTA_DATOS, info, actualizacion._verificar_descarga,
                  lambda done, total: report(f"Descargando Estudio {version} · {int(100*done/total)} %"), cancelled)
            report(f"Estudio {version} descargado · listo para instalar")
        except Exception as error:
            if not cancelled():
                actualizacion._registrar_error(error)
                report(f"Estudio {version} disponible · descarga pendiente")
    return version


class DesktopRuntime(QObject):
    delivery = Signal(bool)
    probeResult = Signal(bool)
    updateResult = Signal(str)
    notesResult = Signal(str, str)
    updateProgress = Signal(str)
    def __init__(self, app, window, controller, icon):
        super().__init__(app)
        self.window, self.controller, self.icon = window, controller, icon
        self.tray = QSystemTrayIcon(icon, self)
        self.menu = QMenu()
        self.actions = {}
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activate)
        self.tray.messageClicked.connect(self._notification_clicked)
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="estudio-notify")
        self.update_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="estudio-update")
        self.tracker = integration.EventTracker()
        self._last_probe = -1e20
        self._last_update = -1e20
        self._update_cancel = Event()
        self._update_future = None
        self._update_prefs = None
        self._notes_started = False
        self._pending_notes = None
        self.destination = ("Inicio", "")
        self._last_kind = None
        self._was_maximized = False
        self._available = None
        self._notification_failure = False
        self._model_fresh = False
        self._closed = False
        self.delivery.connect(self._delivered)
        self.probeResult.connect(self._probe_completed)
        self.updateResult.connect(self._update_available)
        self.updateProgress.connect(controller.setUpdateStatus)
        self.notesResult.connect(self._queue_notes)
        for key, text, callback in (
            ("show", "Mostrar Estudio", self.restore),
            ("classes", "Mis clases", lambda: self.command("Clases")),
            ("schedule", "Horario", lambda: self.command("Horario")),
            ("start", "Iniciar grabación", lambda: self.command("record")),
            ("auto", "Activar escucha automática", lambda: self.command("auto")),
            ("stop", "Detener escucha", lambda: self.command("stop")),
            ("settings", "Ajustes", lambda: self.command("Ajustes")),
            ("logs", "Registro", lambda: self.command("Registro")),
            ("exit", "Parar y salir", lambda: self.command("exit")),
        ):
            if key in ("start", "settings", "exit"):
                self.menu.addSeparator()
            self.actions[key] = self.menu.addAction(text, callback)
        controller.changed.connect(self.refresh)
        controller.modelChanged.connect(self._model_changed)
        controller.busyChanged.connect(self.refresh)
        controller.minimizeRequested.connect(self.minimize)
        controller.autoPermissionRequested.connect(self.restore)
        controller.updateAvailable.connect(self._update_available)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def restore(self):
        if not self.window.isVisible() or self.window.visibility() == QWindow.Visibility.Minimized:
            if self._was_maximized:
                self.window.showMaximized()
            else:
                self.window.showNormal()
        self.window.raise_()
        self.window.requestActivate()

    def command(self, name):
        self.restore()
        self.window.desktopAction(name)

    def _activate(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore()

    def minimize(self):
        self._was_maximized = self.window.visibility() == QWindow.Visibility.Maximized
        preference = self.controller.desktop["close"]
        mode = integration.window_mode("tray" if preference == "ask" else preference, QSystemTrayIcon.isSystemTrayAvailable())
        if mode == "tray":
            self.tray.show()
            self.window.hide()
        else:
            self.window.showMinimized()

    def startup(self):
        mode = integration.window_mode(self.controller.desktop["startup"], QSystemTrayIcon.isSystemTrayAvailable())
        if mode == "tray":
            self.tray.show()
            self.window.hide()
        elif mode == "minimize":
            self.window.showMinimized()

    def _model_changed(self):
        self._model_fresh = True
        self.refresh()

    def _status(self, state, model):
        if state.get("recording"):
            return "recording", "Grabando"
        if (state.get("draining") and not state.get("active")) or any(c.get("transcribing") for c in model.get("classes", [])):
            return "transcription", "Transcribiendo"
        if self.controller.summarizing or any(c.get("summaryProcessing") for c in model.get("classes", [])):
            return "summary", "Resumiendo"
        if state.get("active"):
            return "auto", "Automático en espera" if state.get("mode") == "auto" else "Iniciando captura"
        if state.get("loading"):
            return "loading", "Preparando modelo"
        if state.get("transcriptionFailed") or not state.get("modelReady"):
            return "error", "Whisper no disponible"
        return "idle", "En espera"

    def _status_icon(self, kind):
        colors = {"idle":"#94A3B8", "auto":"#14B8A6", "recording":"#EF4444", "transcription":"#3B82F6", "summary":"#F59E0B", "loading":"#F59E0B", "error":"#DC2626"}
        pix = QPixmap(64, 64)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawPixmap(0, 0, self.icon.pixmap(56, 56))
        painter.setPen(QPen(QColor("#FFFFFF"), 3))
        painter.setBrush(QColor(colors[kind]))
        painter.drawEllipse(40, 40, 21, 21)
        if kind == "error":
            pen = QPen(QColor("#FFFFFF"), 3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(46, 46, 55, 55)
            painter.drawLine(55, 46, 46, 55)
        painter.end()
        return QIcon(pix)

    @Slot()
    def refresh(self):
        if self._closed:
            return
        available = QSystemTrayIcon.isSystemTrayAvailable()
        if available != self._available:
            self._available = available
            if available:
                self.tray.show()
            else:
                self.tray.hide()
                if not self.window.isVisible():
                    self.window.showMinimized()
            self.controller.setDesktopAvailability(available, self.controller.desktop["notificationAvailable"] if sys.platform.startswith("linux") else available and QSystemTrayIcon.supportsMessages())
            if not sys.platform.startswith("linux"):
                self.controller.setNotificationAvailability(available and QSystemTrayIcon.supportsMessages())
        now = time.monotonic()
        if sys.platform.startswith("linux") and now - self._last_probe >= 60:
            self._last_probe = now
            self.worker.submit(integration.linux_notification_available).add_done_callback(lambda f: self.probeResult.emit(f.result()) if not self._closed and not f.cancelled() else None)
        state, model = self.controller.state, self.controller.model
        kind, label = self._status(state, model)
        if kind != self._last_kind:
            self.tray.setIcon(self._status_icon(kind))
            self._last_kind = kind
        tooltip = "Estudio · " + label
        if kind == "recording" and (self.controller.summarizing or any(c.get("summaryProcessing") for c in model.get("classes", []))):
            tooltip += " · Resumiendo"
        if self.tray.toolTip() != tooltip:
            self.tray.setToolTip(tooltip)
        can_start = not self.controller.busy and not state.get("active") and not state.get("draining") and not state.get("loading") and state.get("modelReady")
        self.actions["start"].setEnabled(bool(can_start))
        self.actions["auto"].setEnabled(bool(can_start and model.get("schedule")))
        self.actions["stop"].setEnabled(bool(state.get("active") and not self.controller.busy))
        if not self.controller._ready:
            return
        if not self._notes_started:
            self._notes_started = True
            from estudio.version import VERSION
            if not VERSION.endswith("-dev") and not VERSION.startswith("0.0."):
                cfg = self.controller.config.cargar()
                previous = cfg["ajustes"].get("ultima_version_vista")
                if previous != VERSION:
                    def read_notes():
                        if not previous:
                            return ""
                        from estudio.infrastructure.system import updates as actualizacion
                        info = actualizacion.notas_de(VERSION)
                        return (info or {}).get("notas") or ""
                    def notes_done(f):
                        if not self._closed and not f.cancelled() and f.exception() is None:
                            self.notesResult.emit(VERSION, f.result())
                    self.update_worker.submit(read_notes).add_done_callback(notes_done)
        if self._pending_notes and not self.controller.busy and self.controller._future is None:
            version, notes = self._pending_notes
            self._pending_notes = None
            self.controller.release_notes(version, notes)
        prefs = (self.controller.desktop["checkUpdates"], self.controller.desktop["downloadUpdates"])
        if prefs != self._update_prefs:
            self._update_cancel.set()
            self._last_update = -1e20
            self._update_prefs = prefs
        if prefs[0] and now - self._last_update >= 21600 and (self._update_future is None or self._update_future.done()):
            self._last_update = now
            self._update_cancel = Event()
            cancel = self._update_cancel
            self._update_future = self.update_worker.submit(available_update, download=prefs[1],
                report=lambda text: self.updateProgress.emit(text) if not self._closed and not cancel.is_set() else None,
                announce=lambda version: self.updateResult.emit(version) if not self._closed and not cancel.is_set() else None,
                cancelled=cancel.is_set)
        events = self.tracker.observe(state, model, model_fresh=self._model_fresh or self.tracker.classes is None)
        self._model_fresh = False
        for event in events:
            self.notify(event)

    @Slot(str, str)
    def _queue_notes(self, version, notes):
        self._pending_notes = (version, notes)

    def _update_available(self, version):
        event = self.tracker.update_event(version)
        if event and self.controller.desktop["notifications"] and self.controller.desktop["categories"]["update"]:
            if self.window.isActive() and self.controller.desktop["backgroundOnly"]:
                self.controller.message.emit(event[2], False)
            self.notify(event)

    def notify(self, event):
        category, title, body, page, cid = event
        foreground = self.window.isActive() and self.window.isVisible() and self.window.visibility() != QWindow.Visibility.Minimized
        if not integration.should_notify(self.controller.desktop, category, foreground):
            return
        if sys.platform.startswith("linux"):
            future = self.worker.submit(integration.linux_notification, title, body, category)
            future.add_done_callback(lambda f: self.delivery.emit(bool(f.result())) if not self._closed and not f.cancelled() else None)
        elif self._available and QSystemTrayIcon.supportsMessages():
            self.destination = (page, cid)
            icon = QSystemTrayIcon.MessageIcon.Critical if category == "error" else QSystemTrayIcon.MessageIcon.Warning if category == "warning" else QSystemTrayIcon.MessageIcon.Information
            self.tray.showMessage(title, body, icon, 5000)
        else:
            self._delivered(False)

    @Slot(bool)
    def _probe_completed(self, success):
        self.controller.setNotificationAvailability(success)

    @Slot(bool)
    def _delivered(self, success):
        self.controller.setNotificationAvailability(success)
        if not success and not self._notification_failure:
            self._notification_failure = True
            self.controller.session.log("Notificación del escritorio no entregada (consulta la actividad de Estudio).")
            self.controller.message.emit("Notificaciones del escritorio no disponibles. Consulta el registro de Estudio.", False)
        elif success:
            self._notification_failure = False

    def _notification_clicked(self):
        page, cid = self.destination
        self.restore()
        if cid:
            self.window.openClass(cid)
        else:
            self.window.desktopAction(page)

    def shutdown(self):
        self._closed = True
        self.timer.stop()
        self.tray.hide()
        self.worker.shutdown(wait=True, cancel_futures=True)
        self._update_cancel.set()
        self.update_worker.shutdown(wait=False, cancel_futures=True)
