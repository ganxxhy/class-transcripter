"""Qt composition adapter. All engine and database operations run outside the GUI thread."""
from concurrent.futures import ThreadPoolExecutor
import time
import sys
from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, Qt, QTimeZone, QLocale
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPalette

from . import appearance, system_accent, desktop_integration
from estudio.presentation.desktop.models import dashboard as dashboard_model

from .controllers import snapshots as snapshots_actions
from .controllers import preferences as preferences_actions
from .controllers import academics as academics_actions
from .controllers import recording as recording_actions
from .controllers import library as library_actions
from .controllers import documents as documents_actions
from .controllers import maintenance as maintenance_actions
from .controllers import integrations as integrations_actions


class DesktopController(QObject):
    changed = Signal()
    modelChanged = Signal()
    audioLevelChanged = Signal()
    appearanceChanged = Signal()
    settingsChanged = Signal()
    detailChanged = Signal()
    busyChanged = Signal()
    message = Signal(str, bool)
    minimizeRequested = Signal()
    quitReady = Signal()
    autoPermissionRequested = Signal()
    closeConfirmationRequested = Signal()
    desktopChanged = Signal()
    updateAvailable = Signal(str)
    updateOffer = Signal(str)
    accelerationProgressChanged = Signal()
    accelerationProgressEvent = Signal(str)
    releaseNotes = Signal(str, str)
    storageOverviewReady = Signal("QVariantMap")
    resultReady = Signal(str, object, object)

    def __init__(self, session, config, chat, *, device_choices, login_registration=None):
        super().__init__()
        self.session = session
        self.config = config
        self.chat = chat
        self.device_choices = tuple(device_choices)
        self._login_registration = login_registration
        self._desktop = {**desktop_integration.preferences(config.cargar()), "trayAvailable": False, "notificationAvailable": False, "notificationChecked": False, "loginSupported": bool(login_registration and login_registration.supported), "loginEnabled": False, "loginIsolated": bool(getattr(login_registration, "isolated", False))}
        self._meter = getattr(session.motor, "audio_input", None)
        self.repo = session.repository
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="estudio-qt")
        self._summary_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="estudio-summary")
        self._future = None
        self._queued = None
        self._summary_running = False
        self._summary_target_id = ""
        self._busy = False
        self._acceleration_progress = ""
        self.accelerationProgressEvent.connect(self._set_acceleration_progress, Qt.ConnectionType.QueuedConnection)
        self._mic_testing = False
        self._visible = True
        self._exit_pending = False
        self.update_after_exit = False
        self.setup_after_exit = False
        self._closed = False
        self._ready = False
        self._initializing = False
        self._last_model = 0.0
        self._last_detail = 0.0
        self._auto_pending = False
        self._snapshot = {"active": False, "recording": False, "draining": False, "loading": True,
                          "modelReady": False, "classId": "", "logEntries": [], "status": "Preparando Estudio…", "seconds": 0, "level": 0, "liveClassId": "", "liveSubject": "", "liveSegments": [], "pending": 0, "subject": "", "logs": []}
        self._zone = bytes(QTimeZone.systemTimeZoneId()).decode("utf-8", errors="replace")
        # Windows can map the shared Romance time zone to Paris. Respect the
        # user's system region when choosing the approximate Spanish reference.
        if self._zone in ("Europe/Paris", "Romance Standard Time") and QLocale.system().territory() == QLocale.Territory.Spain:
            self._zone = "Europe/Madrid"
        self._model = dashboard_model.dashboard(config.cargar(), [], set(), zone=self._zone)
        self._theme = {}
        self._linux_accent = None
        self._accent_cache = system_accent.LinuxAccentCache() if sys.platform.startswith("linux") else None
        self._update_appearance()
        app = QApplication.instance()
        if app is not None:
            app.styleHints().colorSchemeChanged.connect(self._update_appearance)
            if hasattr(app, "paletteChanged"):
                app.paletteChanged.connect(self._update_appearance)
        self._audio_level = 0.0
        self._audio_visible = False
        self._settings = {}
        self._detail = {}
        self._detail_id = ""
        self.resultReady.connect(self._receive, Qt.ConnectionType.QueuedConnection)
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._tick)
        self._audio_timer = QTimer(self)
        self._audio_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._audio_timer.setInterval(33)
        self._audio_timer.timeout.connect(self._sample_audio)

    @Slot()
    def _update_appearance(self, *_):
        app = QApplication.instance()
        dark = False
        accent = None
        if app is not None:
            system_palette = app.palette()
            scheme = app.styleHints().colorScheme()
            dark = scheme == Qt.ColorScheme.Dark or (scheme == Qt.ColorScheme.Unknown and system_palette.color(QPalette.ColorRole.Window).lightness() < 128)
            if self._accent_cache is not None:
                accent = self._linux_accent
            elif sys.platform == "win32":
                native = system_palette.color(QPalette.ColorRole.Accent)
                accent = native.name() if native.isValid() else None
        theme = appearance.palette(self._model.get("appearance", appearance.preferences({})), dark, accent, self._model.get("sky", {}))
        if theme != self._theme:
            self._theme = theme
            self.appearanceChanged.emit()

    @Property('QVariantMap', notify=appearanceChanged)
    def appearance(self):
        return self._theme

    @Property('QVariantMap', notify=desktopChanged)
    def desktop(self):
        return self._desktop

    def _desktop_update(self, values):
        changed = {**self._desktop, **values}
        if changed != self._desktop:
            self._desktop = changed
            self.desktopChanged.emit()

    def setDesktopAvailability(self, tray, notifications):
        self._desktop_update({"trayAvailable": bool(tray), "notificationAvailable": bool(notifications)})

    def setNotificationAvailability(self, available):
        self._desktop_update({"notificationAvailable": bool(available), "notificationChecked": True})

    @Slot(str, 'QVariant')
    def setDesktopPreference(self, key, value):
        return preferences_actions.set_desktop_preference(self, key, value)

    @Property(float, notify=audioLevelChanged)
    def audioLevel(self):
        return self._audio_level

    def _sample_audio(self):
        # Read only one scalar from the capture engine: no service lock, database, or model rebuild.
        motor = self.session.motor
        meter = self._meter
        raw = meter.level() if meter is not None and callable(getattr(meter, "level", None)) else getattr(motor, "nivel", 0)
        self._audio_level = max(0.0, min(1.0, float(raw))) if motor.activo else 0.0
        # Each tick is a real time sample, including sustained silence.
        self.audioLevelChanged.emit()

    def _update_audio_timer(self):
        if not self._closed and self._visible and self._audio_visible and self._snapshot.get("active"):
            if not self._audio_timer.isActive():
                self._audio_timer.start()
        else:
            self._audio_timer.stop()
            if self._audio_level:
                self._audio_level = 0.0
                self.audioLevelChanged.emit()

    @Slot(bool)
    def audioVisible(self, visible):
        if self._closed:
            return
        self._audio_visible = visible
        self._update_audio_timer()

    @Property('QVariantMap', notify=changed)
    def state(self):
        return self._snapshot

    @Property('QVariantMap', notify=modelChanged)
    def model(self):
        return self._model

    @Property('QVariantMap', notify=settingsChanged)
    def settings(self):
        return self._settings

    @Property('QVariantMap', notify=detailChanged)
    def detail(self):
        return self._detail

    @Property(str, notify=detailChanged)
    def requestedClassId(self):
        return self._detail_id

    @Property(bool, notify=busyChanged)
    def initializing(self):
        return self._initializing

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy or self._mic_testing or not self._ready or self._exit_pending

    @Property(bool, notify=busyChanged)
    def summarizing(self):
        return self._summary_running

    @Property(str, notify=busyChanged)
    def summaryTarget(self):
        return self._summary_target_id

    def start(self):
        self._initializing = True
        self._submit("initialize", self._initialize, action=True)
        self._timer.start()

    def _initialize(self):
        self.session.prepare_session()
        cfg = self.config.cargar()
        wants_auto = appearance.preferences(cfg)["autoStart"]
        result = self._collect(full=True, settings=True)
        result["autoPending"] = bool(wants_auto and cfg.get("horario") and cfg.get("asignaturas"))
        if wants_auto and not result["autoPending"]:
            self.session.log("Escucha automática no activada: configura el horario primero.")
        try:
            info = self.session.microphones(False)
            result["settings"]["microphones"] = [""] + info["devices"]
            result["settings"]["microphone"] = info["selected"] or ""
        except Exception as exc:
            self.session.log(f"No se pudieron consultar los micrófonos: {exc}")
        return result

    def _submit(self, kind, fn, *, action=False):
        if self._closed:
            return False
        if self._future is not None:
            if action and not self._busy and self._queued is None:
                self._queued = (kind, fn)
                self._busy = True
                self.busyChanged.emit()
                return True
            if action:
                self.message.emit("Estudio está terminando otra operación. Inténtalo de nuevo.", True)
            return False
        if action:
            self._busy = True
            self.busyChanged.emit()
        future = self._executor.submit(fn)
        self._future = future

        def complete(done):
            try:
                result = done.result()
            except Exception as exc:
                self.resultReady.emit(kind, None, exc)
            else:
                self.resultReady.emit(kind, result, None)

        future.add_done_callback(complete)
        return True

    @Property(str, notify=accelerationProgressChanged)
    def accelerationProgress(self):
        return self._acceleration_progress

    @Slot(str)
    def _set_acceleration_progress(self, text):
        self._acceleration_progress = text
        self.accelerationProgressChanged.emit()

    def _read_settings(self):
        return snapshots_actions.read_settings(self)

    def _collect(self, *, full=False, settings=False, detail_id=None, note=""):
        return snapshots_actions.collect(self, full=full, settings=settings, detail_id=detail_id, note=note)

    @Slot(str, object, object)
    def _receive(self, kind, result, error):
        if self._closed:
            return
        if kind == "summary":
            self._summary_running = False
            self._summary_target_id = ""
            self.busyChanged.emit()
            self._last_model = 0.0
            self._last_detail = 0.0
            self.message.emit(str(error) if error else "Resumen actualizado.", bool(error))
            return
        self._future = None
        self._busy = False
        if kind == "initialize":
            self._initializing = False
        if error:
            if kind == "open_detail" and self._detail_id and not self._detail:
                self.closeClass()
            self._last_model = 0.0
            self.desktopChanged.emit()
            self.settingsChanged.emit()
            self.message.emit(str(error), True)
            if kind == "initialize":
                self._snapshot = {**self._snapshot, "status": "Error de inicio", "loading": False, "modelReady": False}
                self.changed.emit()
            if kind == "exit":
                self._exit_pending = False
                self.update_after_exit = False
                self.setup_after_exit = False
        elif result:
            if "desktop" in result:
                self._desktop_update(result["desktop"])
            if result.get("releaseNotes"):
                version, notes = result["releaseNotes"]
                self.releaseNotes.emit(version, notes)
            if "storageOverview" in result:
                self.storageOverviewReady.emit(result["storageOverview"])
            if result.get("updateVersion"):
                self.updateAvailable.emit(result["updateVersion"])
                self.updateOffer.emit(result["updateVersion"])
            if "linuxAccent" in result and self._linux_accent != result["linuxAccent"]:
                self._linux_accent = result["linuxAccent"]
                self._update_appearance()
            if "state" in result and self._snapshot != result["state"]:
                old = self._snapshot
                self._snapshot = result["state"]
                if any(old.get(k) != self._snapshot.get(k) for k in ("classId", "active", "draining")):
                    self._last_model = self._last_detail = 0.0
                elif old.get("logs") != self._snapshot.get("logs"):
                    latest = self._snapshot.get("logs", [])[-1:]
                    if latest and any(marker in latest[0].lower() for marker in ("resumen", "transcripción terminada", "transcribiendo")):
                        self._last_model = self._last_detail = 0.0
                self._update_audio_timer()
                self.changed.emit()
            if "model" in result:
                self._last_model = result["refreshed"]
                if self._model != result["model"]:
                    self._model = result["model"]
                    self._update_appearance()
                    self.modelChanged.emit()
            if "settings" in result:
                updated = result["settings"]
                if "microphones" not in updated and "microphones" in self._settings:
                    updated["microphones"] = self._settings["microphones"]
                if "chatModels" not in updated and self._settings.get("chat", {}).get("active") == updated.get("chat", {}).get("active") and updated.get("chat", {}).get("connected") and "chatModels" in self._settings:
                    updated["chatModels"] = self._settings["chatModels"]
                if self._settings != updated:
                    self._settings = updated
                    self.settingsChanged.emit()
            if "detail" in result and result["detail"]["id"] == self._detail_id:
                self._last_detail = result.get("detailRefreshed", time.monotonic())
                if self._detail != result["detail"]:
                    self._detail = result["detail"]
                    self.detailChanged.emit()
            if result.get("clearDetail") and (result["clearDetail"] is True or result["clearDetail"] == self._detail_id):
                self._detail = {}
                self._detail_id = ""
                self.detailChanged.emit()
            if result.get("note"):
                self.message.emit(result["note"], False)
            if result.get("exitReady"):
                self._timer.stop()
                self.quitReady.emit()
            if kind == "initialize":
                self._ready = True
                self._auto_pending = result.get("autoPending", False)
        self.busyChanged.emit()
        if self._queued is not None:
            queued, self._queued = self._queued, None
            self._submit(queued[0], queued[1], action=True)

    def _tick(self):
        if self._closed or self._future is not None or not self._ready:
            return
        if self._visible and time.monotonic() - self._last_model >= 12:
            self._update_appearance()
        if self._exit_pending:
            self._submit("exit", self._exit_check)
            return
        if self._auto_pending and not self._snapshot.get("loading"):
            self._auto_pending = False
            if self._snapshot.get("modelReady"):
                self.autoPermissionRequested.emit()
                return
            self.message.emit("No se pudo preparar Whisper. Revisa el registro y vuelve a intentarlo.", True)
        now = time.monotonic()
        working = (self._summary_running or self._snapshot.get("recording") or (self._snapshot.get("draining") and not self._snapshot.get("active"))
                   or any(c.get("processing") for c in self._model.get("classes", [])))
        full = now - self._last_model >= (3 if working else 8 if self._visible else 5)
        detail_working = self._detail.get("active") or self._detail.get("processing") or self._summary_target_id == self._detail_id
        detail_id = self._detail_id if self._visible and self._detail_id and (full or now - self._last_detail >= (1 if detail_working else 4)) else None
        self._submit("poll", lambda: self._collect(full=full, detail_id=detail_id))
        self._timer.setInterval(250 if self._visible and self._snapshot.get("active") else 500 if self._visible and (working or self._detail_id or self._snapshot.get("loading")) else 1000 if self._visible else 2000)

    @Slot(bool)
    def visible(self, value):
        if self._closed:
            return
        self._visible = value
        self._update_audio_timer()
        self._timer.setInterval(250 if value else 2000)
        if value:
            self._last_model = 0.0

    def _action(self, fn, *, refresh_settings=False, detail_id=None, note=""):
        if self.busy:
            self.message.emit("Estudio está ocupado. Espera un momento.", True)
            return
        def work():
            result = fn()
            output = self._collect(full=True, settings=refresh_settings, detail_id=detail_id,
                                   note=result if isinstance(result, str) else note)
            return output
        self._submit("action", work, action=True)

    @Slot(str)
    def setSkyCity(self, city):
        return preferences_actions.set_sky_city(self, city)

    @Slot()
    def detectSkyLocation(self):
        return preferences_actions.detect_sky_location(self)

    @Slot(str, str)
    def setAppearance(self, theme, accent):
        return preferences_actions.set_appearance(self, theme, accent)

    @Slot(str, 'QVariant')
    def setSkyPreference(self, key, value):
        return preferences_actions.set_sky_preference(self, key, value)

    @Slot(str)
    def setStatusPanel(self, mode):
        return preferences_actions.set_status_panel(self, mode)

    @Slot(str)
    def setStatisticsRange(self, mode):
        return preferences_actions.set_statistics_range(self, mode)

    @Slot(bool)
    def setAutoSummaries(self, enabled):
        return preferences_actions.set_auto_summaries(self, enabled)

    @Slot(bool)
    def setAutoStart(self, enabled):
        return preferences_actions.set_auto_start(self, enabled)

    def _require_recording_ready(self):
        return recording_actions.require_recording_ready(self)

    @Slot()
    def retryModel(self):
        return recording_actions.retry_model(self)

    @Slot(str, str)
    @Slot(str, str, str)
    def createSubjectAndRecord(self, name, color, source="microphone"):
        return recording_actions.create_subject_and_record(self, name, color, source)

    @Slot()
    def chooseAvatar(self):
        return preferences_actions.choose_avatar(self)

    @Slot()
    def removeAvatar(self):
        return preferences_actions.remove_avatar(self)

    @Slot(str)
    @Slot(str, str)
    def startRecording(self, subject, source="microphone"):
        return recording_actions.start_recording(self, subject, source)

    @Slot()
    def stopRecording(self):
        return recording_actions.stop_recording(self)

    @Slot(str)
    def changeSubject(self, subject):
        return recording_actions.change_subject(self, subject)

    @Slot()
    def refresh(self):
        self._action(lambda: None, refresh_settings=True, detail_id=self._detail_id)

    @Slot()
    def microphones(self):
        return recording_actions.microphones(self)

    @Slot()
    def refreshMicrophones(self):
        return recording_actions.refresh_microphones(self)

    def _load_microphones(self, refresh):
        return recording_actions.load_microphones(self, refresh)

    @Slot()
    def testMicrophone(self):
        return recording_actions.test_microphone(self)

    @Slot(str)
    def selectMicrophone(self, name):
        return recording_actions.select_microphone(self, name)

    @Slot(str)
    def openClass(self, class_id):
        return library_actions.open_class(self, class_id)

    @Slot()
    def closeClass(self):
        return library_actions.close_class(self)

    @Slot(str, bool)
    def setTask(self, key, done):
        return library_actions.set_task(self, key, done)

    def _idle_class(self, cid):
        return library_actions.idle_class(self, cid)

    @Slot(str, str)
    def moveClass(self, cid, subject):
        return library_actions.move_class(self, cid, subject)

    @Slot(str)
    def deleteClass(self, cid):
        return library_actions.delete_class(self, cid)

    @Slot(str)
    def generateSummary(self, cid):
        return library_actions.generate_summary(self, cid)

    @Slot(str, result="QVariantMap")
    def reportDraft(self, message):
        return documents_actions.report_draft(self, message)

    @Slot(str, str)
    def openIssue(self, title, body):
        return documents_actions.open_issue(self, title, body)

    @Slot(str)
    def copyText(self, text):
        return documents_actions.copy_text(self, text)

    @Slot(str, str)
    def exportText(self, text, suffix):
        return documents_actions.export_text(self, text, suffix)

    @Slot(str, bool)
    def exportPdf(self, text, is_markdown):
        return documents_actions.export_pdf(self, text, is_markdown)

    @Slot(str)
    def importSchedule(self, raw):
        return academics_actions.import_schedule_action(self, raw)

    def _edit_config(self, edit):
        return preferences_actions.edit_config(self, edit)

    @Slot(str, str, str)
    def saveSubject(self, sid, name, color):
        return academics_actions.save_subject(self, sid, name, color)

    @Slot(str)
    def removeSubject(self, sid):
        return academics_actions.remove_subject(self, sid)

    @Slot(int, str, str, str, str, str)
    def saveSlot(self, index, day, start, end, subject, room):
        return academics_actions.save_slot(self, index, day, start, end, subject, room)

    @Slot(int)
    def removeSlot(self, index):
        return academics_actions.remove_slot(self, index)

    @Slot(str, str)
    def saveProfile(self, name, studies):
        return preferences_actions.save_profile(self, name, studies)

    def _loaded_model_name(self):
        return maintenance_actions.loaded_model_name(self)

    def _accelerator_state(self):
        return maintenance_actions.accelerator_state(self)

    @Slot(bool)
    def setMcpIntegration(self, enabled):
        return integrations_actions.set_mcp_integration(self, enabled)

    @Slot()
    def cleanTestStartups(self):
        return integrations_actions.clean_test_startups(self)

    @Slot()
    def refreshModelStorage(self):
        return maintenance_actions.refresh_model_storage(self)

    @Slot()
    def chooseModelStorage(self):
        return maintenance_actions.choose_model_storage(self)

    @Slot()
    def resetModelStorage(self):
        return maintenance_actions.reset_model_storage(self)

    @Slot()
    def migrateModelStorage(self):
        return maintenance_actions.migrate_model_storage(self)

    def _change_model_storage(self, parent, copy_models=False):
        return maintenance_actions.change_model_storage(self, parent, copy_models)

    @Slot()
    def importStoredModels(self):
        return maintenance_actions.import_stored_models(self)

    @Slot()
    def pruneStoredBlobs(self):
        return maintenance_actions.prune_stored_blobs(self)

    @Slot(str)
    def removeAcceleratorModel(self, model_id):
        return maintenance_actions.remove_accelerator_model(self, model_id)

    @Slot()
    def inspectStorage(self):
        return maintenance_actions.inspect_storage(self)

    @Slot()
    def cleanUpdateStorage(self):
        return maintenance_actions.clean_update_storage(self)

    @Slot(str)
    def downloadStoredModel(self, name):
        return maintenance_actions.download_stored_model(self, name)

    @Slot()
    def cleanIncompleteModels(self):
        return maintenance_actions.clean_incomplete_models(self)

    @Slot(str)
    def removeStoredModel(self, repo):
        return maintenance_actions.remove_stored_model(self, repo)

    @Slot(str, str, bool, int, int, int)
    def saveRecordingSettings(self, model, device, save_audio, start, pause, end):
        return preferences_actions.save_recording_settings(self, model, device, save_audio, start, pause, end)

    @Slot(str, str, str, str, str)
    def saveProvider(self, provider, mode, model, base_url, key):
        return preferences_actions.save_provider(self, provider, mode, model, base_url, key)

    @Slot(str)
    def saveHubUrl(self, url):
        return preferences_actions.save_hub_url(self, url)

    @Slot(str, str)
    def chatAction(self, action, account):
        return integrations_actions.chat_action(self, action, account)

    def release_notes(self, version, notes):
        # Called on the GUI thread; configuration edits use the serialized worker.
        return integrations_actions.release_notes(self, version, notes)

    @Slot()
    def checkUpdates(self):
        return integrations_actions.check_updates(self)

    @Slot(str)
    def setUpdateStatus(self, text):
        return integrations_actions.set_update_status(self, text)

    @Slot()
    def requestSetup(self):
        return integrations_actions.request_setup(self)

    @Slot()
    def requestUpdate(self):
        return integrations_actions.request_update(self)

    def _install_acceleration(self, install, label):
        return maintenance_actions.run_acceleration_install(self, install, label)

    @Slot()
    def installCuda(self):
        return maintenance_actions.install_cuda(self)

    @Slot()
    def installAcceleration(self):
        return maintenance_actions.install_acceleration(self)

    @Slot()
    def installVulkan(self):
        return maintenance_actions.install_vulkan(self)

    @Slot()
    def refreshAcceleration(self):
        return maintenance_actions.refresh_acceleration(self)

    @Slot()
    def minimizeWindow(self):
        self.minimizeRequested.emit()

    @Slot()
    def requestClose(self):
        mode = self._desktop["close"]
        if mode in ("tray", "minimize"):
            self.minimizeRequested.emit()
        elif mode == "ask" or self._snapshot.get("active") or self._snapshot.get("draining"):
            self.closeConfirmationRequested.emit()
        else:
            self.stopAndExit()

    @Slot()
    def stopAndExit(self):
        if self._exit_pending:
            return
        if self._busy:
            self.message.emit("Espera a que termine la operación en curso antes de salir.", True)
            return
        self._auto_pending = False
        self._exit_pending = True
        self.message.emit("Cerrando Estudio cuando terminen las tareas pendientes…", False)
        self.busyChanged.emit()
        if self._future is None:
            self._submit("exit", self._exit_check)

    def _exit_check(self):
        ready = self.session.request_close()
        if ready:
            ready = not self._summary_running and not getattr(self.session, "automatic_summary_pending", lambda: False)()
        return {**self._collect(full=True), "exitReady": ready}

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        app = QApplication.instance()
        if app is not None:
            try:
                app.styleHints().colorSchemeChanged.disconnect(self._update_appearance)
                if hasattr(app, "paletteChanged"):
                    app.paletteChanged.disconnect(self._update_appearance)
            except (RuntimeError, TypeError):
                pass
        self._audio_timer.stop()
        self._timer.stop()
        self._executor.shutdown(wait=True, cancel_futures=True)
        self._summary_executor.shutdown(wait=True, cancel_futures=True)
        if self.session.motor.activo:
            self.session.motor.parar()
        worker = self.session.motor._hilo_trans
        if worker is not None:
            worker.join()
        self.session.finish_session()
