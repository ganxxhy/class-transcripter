"""Qt composition adapter. All engine and database operations run outside the GUI thread."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import time
import os
import sys

from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, Qt, QTimeZone, QLocale, QUrl
from PySide6.QtWidgets import QApplication, QFileDialog
from PySide6.QtGui import QPalette

from . import appearance, profile, diagnostics, system_accent, desktop_integration
from estudio.application import transcripts as transcript_model
from estudio.presentation.desktop.models import classes as classes_model
from estudio.presentation.desktop.models import dashboard as dashboard_model
from estudio.presentation.desktop.models import documents as documents_model
from estudio.presentation.desktop.models import statistics as statistics_model
from estudio.application import summary_policy
from estudio.domain import academics
from estudio.application.academics import import_schedule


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
        if key == "mcp" and isinstance(value, bool):
            self.setMcpIntegration(value)
            return
        def work():
            cfg = self.config.cargar()
            if key == "login":
                if self._login_registration is None or not isinstance(value, bool):
                    raise ValueError("Inicio con el sistema no disponible.")
                self._login_registration.set(value)
            else:
                desktop_integration.save_preference(cfg, key, value)
                self.config.guardar(cfg)
        self._action(work)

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
        cfg = self.config.cargar()
        a = cfg["ajustes"]
        status = self.chat.status()
        avatar = profile.avatar_path(getattr(self.config, "RUTA_DATOS", "."), cfg.get("perfil", {}).get("jornada_avatar"))
        account_id = a.get("chatgpt_account_id") or status.get("active")
        account = next((item for item in status.get("accounts", []) if item.get("id") == account_id), {})
        provider_name = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini", "openai": "Compatible con OpenAI"}.get(a.get("proveedor", "claude"), "Sin configurar")
        if a.get("proveedor") == "chatgpt":
            provider_info = "Cuenta autorizada" if account.get("connected") else "Cuenta sin autorizar"
            if account.get("label"):
                provider_info += " · " + account["label"].rsplit(" · ", 1)[0]
            if status.get("paused") and account_id == status.get("active"):
                provider_info = "Uso en pausa · " + provider_info
        elif self.config.resumen_en_pc(cfg):
            provider_info = "Configurado · conexión no verificada"
        else:
            provider_info = "Sin resúmenes locales"
        # Run hardware detection on the worker, never on the GUI thread.
        try:
            hardware = self.session.hardware_status() if hasattr(self.session, "hardware_status") else {}
        except Exception as error:
            hardware = {"error": "No se pudo comprobar la aceleración."}
            self.session.log(f"No se pudo comprobar la aceleración: {error}")
        from estudio.infrastructure.transcription.models import model_storage
        try:
            storage = model_storage.inventory(self.config.RUTA_DATOS, a, self._loaded_model_name())
        except (OSError, ValueError) as error:
            storage = {"error": str(error), "models": [], "path": ""}
        try:
            storage["accelerators"] = model_storage.accelerator_inventory(self.config.RUTA_DATOS, a, *self._accelerator_state())
        except (OSError, ValueError) as error:
            storage["acceleratorError"] = str(error)
        from estudio.infrastructure.system import update_cache
        try:
            update_storage = update_cache.inventory(self.config.RUTA_DATOS)
        except (OSError, ValueError) as error:
            update_storage = {"error": str(error)}
        from estudio import registrar_mcp
        isolated = bool(os.environ.get("AGENTE_CLASES_DATOS"))
        mcp = {"available": 0, "registered": 0, "matching": 0, "invalid": 0} if isolated else registrar_mcp.status()
        mcp["isolated"] = isolated
        return {"storage": storage, "updateStorage": update_storage, "mcp": mcp, "hardware": hardware, "avatarUrl": QUrl.fromLocalFile(str(avatar.resolve())).toString() if avatar else "", "providerName": provider_name, "providerInfo": provider_info,
                "name": cfg.get("perfil", {}).get("nombre", ""), "studies": cfg.get("perfil", {}).get("estudios", ""),
                "model": a.get("modelo_whisper", "auto"), "device": a.get("dispositivo", "auto"), "saveAudio": bool(a.get("guardar_audio")),
                "provider": a.get("proveedor", "claude"), "mode": a.get("resumen_modo", ""), "chatModel": a.get("modelo_chatgpt", ""),
                "claudeModel": a.get("modelo_resumen", ""), "geminiModel": a.get("modelo_gemini", ""), "openaiModel": a.get("modelo_openai", ""),
                "baseUrl": a.get("openai_base_url", ""), "hubUrl": a.get("url_hub", ""), "chat": status,
                "devices": [{"value": k, "label": v} for k, v in self.device_choices],
                "localSummaries": self.config.resumen_en_pc(cfg), "keySaved": bool(self.config.api_key(cfg)), "microphone": a.get("microfono") if isinstance(a.get("microfono"), str) else "",
                "startMargin": a.get("margen_inicio_min", 5), "breakMargin": a.get("margen_descanso_min", 15), "endMargin": a.get("margen_fin_min", 10)}

    def _collect(self, *, full=False, settings=False, detail_id=None, note=""):
        state = self.session.snapshot()
        state["logs"] = self.session.recent_logs()[-200:]
        state["logEntries"] = diagnostics.entries(state["logs"])
        motor = self.session.motor
        state["classId"] = (getattr(motor, "clase_id", None) or "") if state.get("active") else ""
        state["modelReady"] = getattr(getattr(motor, "transcriptor", None), "modelo", None) is not None and not getattr(motor, "model_load_failed", False)
        preparation = getattr(getattr(motor, "transcriptor", None), "preparation", {})
        state["modelPreparation"] = preparation if isinstance(preparation, dict) else {}
        state["modelDescription"] = str(getattr(getattr(motor, "transcriptor", None), "descripcion", "")) if state["modelReady"] else ""
        state["transcriptionFailed"] = bool(getattr(motor, "transcription_failed", False))
        state["meterIntervalMs"] = getattr(self._meter, "meter_interval_ms", 0)
        # Audio has its own lightweight sampling signal.
        state.pop("level", None)
        state["subject"] = state.get("subject") or ""
        state["mode"] = getattr(self.session.motor, "modo", None) or ""
        result = {"state": state}
        if full:
            records = self.repo.listar()
            cfg = self.config.cargar()
            result["desktop"] = desktop_integration.preferences(cfg)
            if self._login_registration is not None:
                try:
                    result["desktop"]["loginEnabled"] = self._login_registration.enabled()
                except OSError:
                    result["desktop"]["loginSupported"] = False
            result["model"] = dashboard_model.dashboard(cfg, records, set(self.repo.leer_estado().get("hechos", [])), zone=self._zone, capturing_id=state["classId"])
            if self._accent_cache is not None:
                result["linuxAccent"] = self._accent_cache.read()
            result["refreshed"] = time.monotonic()
        if settings:
            result["settings"] = self._read_settings()
        if detail_id:
            try:
                r = self.repo.leer(detail_id)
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
        from .sky import CITIES
        if city != "auto" and city not in CITIES:
            return
        def work():
            cfg = self.config.cargar()
            cfg["ajustes"]["jornada_sky_city"] = city
            cfg["ajustes"].pop("jornada_sky_ip", None)
            self.config.guardar(cfg)
        self._action(work)

    @Slot()
    def detectSkyLocation(self):
        from .sky import lookup_ip_location
        def work():
            location = lookup_ip_location()
            cfg = self.config.cargar()
            cfg["ajustes"]["jornada_sky_ip"] = location
            cfg["ajustes"]["jornada_sky_city"] = "ip"
            self.config.guardar(cfg)
            return "Ubicación aproximada: " + location["city"]
        self._action(work)

    @Slot(str, str)
    def setAppearance(self, theme, accent):
        if accent == "system" and not self._theme.get("systemAccentAvailable") and self._model.get("appearance", {}).get("accent") != "system":
            self.message.emit("No se puede obtener el color de acento del sistema.", True)
            return
        def work():
            cfg = self.config.cargar()
            appearance.save_preferences(cfg, theme, accent)
            self.config.guardar(cfg)
        self._action(work)

    @Slot(str, 'QVariant')
    def setSkyPreference(self, key, value):
        def work():
            cfg = self.config.cargar()
            appearance.save_sky_preference(cfg, key, value)
            self.config.guardar(cfg)
        self._action(work)

    @Slot(str)
    def setStatusPanel(self, mode):
        def work():
            cfg = self.config.cargar()
            appearance.save_status_panel(cfg, mode)
            self.config.guardar(cfg)
        self._action(work)

    @Slot(str)
    def setStatisticsRange(self, mode):
        def work():
            cfg = self.config.cargar()
            statistics_model.save_statistics_range(cfg, mode)
            self.config.guardar(cfg)
        self._action(work)

    @Slot(bool)
    def setAutoSummaries(self, enabled):
        def work():
            cfg = self.config.cargar()
            summary_policy.set_automatic_summaries(cfg, enabled)
            self.config.guardar(cfg)
        self._action(work, note="Resúmenes automáticos activados." if enabled else "Resúmenes automáticos desactivados.")

    @Slot(bool)
    def setAutoStart(self, enabled):
        if not enabled:
            self._auto_pending = False
        def edit(cfg):
            if enabled and not cfg.get("horario"):
                raise ValueError("Configura el horario antes de activar la escucha al abrir Estudio.")
            cfg["ajustes"]["jornada_auto_listen"] = enabled
        def work():
            cfg = self.config.cargar()
            edit(cfg)
            self.config.guardar(cfg)
        self._action(work, note="Preferencia de inicio guardada.")

    def _require_recording_ready(self):
        motor = self.session.motor
        if getattr(motor, "cargando_modelo", False) or getattr(motor, "model_load_failed", False) or getattr(getattr(motor, "transcriptor", None), "modelo", None) is None:
            raise RuntimeError("Whisper todavía no está preparado. Revisa Grabaciones.")

    @Slot()
    def retryModel(self):
        def work():
            motor = self.session.motor
            if motor.activo or motor.transcribiendo() or motor.cargando_modelo:
                return
            motor.precargar()
        self._action(work)

    @Slot(str, str)
    def createSubjectAndRecord(self, name, color):
        self._auto_pending = False
        def work():
            self._require_recording_ready()
            subject_id = ""
            def edit(cfg):
                nonlocal subject_id
                subject_id = academics.add_subject(cfg, name, color)
            self._edit_config(edit)
            try:
                self.session.start_recording("manual", subject_id)
            except Exception as exc:
                raise RuntimeError(f"Asignatura creada, pero no se pudo iniciar la grabación: {exc}") from exc
        self._action(work, note="Asignatura creada. Grabación iniciada.")

    @Slot()
    def chooseAvatar(self):
        if self.busy:
            return
        source, _ = QFileDialog.getOpenFileName(None, "Elegir foto de perfil", "", "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not source:
            return
        def work():
            cfg = self.config.cargar()
            root = self.config.RUTA_DATOS
            old = profile.avatar_path(root, cfg.get("perfil", {}).get("jornada_avatar"))
            name = profile.create_avatar(root, source)
            cfg.setdefault("perfil", {})["jornada_avatar"] = name
            try:
                self.config.guardar(cfg)
            except Exception:
                (Path(root) / name).unlink(missing_ok=True)
                raise
            if old:
                try:
                    old.unlink(missing_ok=True)
                except OSError:
                    pass
        self._action(work, refresh_settings=True, note="Foto de perfil actualizada.")

    @Slot()
    def removeAvatar(self):
        def work():
            cfg = self.config.cargar()
            root = self.config.RUTA_DATOS
            old = profile.avatar_path(root, cfg.get("perfil", {}).pop("jornada_avatar", None))
            self.config.guardar(cfg)
            if old:
                try:
                    old.unlink(missing_ok=True)
                except OSError:
                    pass
        self._action(work, refresh_settings=True, note="Foto eliminada.")

    @Slot(str)
    def startRecording(self, subject):
        self._auto_pending = False
        def work():
            self._require_recording_ready()
            self.session.start_recording("manual" if subject else "auto", subject or None)
        self._action(work)

    @Slot()
    def stopRecording(self):
        self._action(self.session.stop_recording)

    @Slot(str)
    def changeSubject(self, subject):
        self._action(lambda: self.session.change_subject(subject))

    @Slot()
    def refresh(self):
        self._action(lambda: None, refresh_settings=True, detail_id=self._detail_id)

    @Slot()
    def microphones(self):
        self._load_microphones(False)

    @Slot()
    def refreshMicrophones(self):
        self._load_microphones(True)

    def _load_microphones(self, refresh):
        def work():
            result = self._collect(settings=True)
            info = self.session.microphones(refresh)
            result["settings"]["microphones"] = [""] + info["devices"]
            result["settings"]["microphone"] = info["selected"] or ""
            return result
        self._submit("action", work, action=True)

    @Slot()
    def testMicrophone(self):
        if self.busy or self._snapshot.get("active") or self._snapshot.get("draining"):
            return
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(None, "Probar micrófono", "Se activará temporalmente el micrófono. No se guardará ni transcribirá audio. ¿Continuar?") != QMessageBox.StandardButton.Yes:
            return
        self._auto_pending = False
        self._timer.stop()
        self._mic_testing = True
        self.busyChanged.emit()
        try:
            from .microphone_test import run_microphone_test
            run_microphone_test(self.config.cargar()["ajustes"].get("microfono"))
        except Exception as error:
            self.message.emit(f"No se pudo probar el micrófono: {error}", True)
        finally:
            self._mic_testing = False
            self.busyChanged.emit()
            if not self._closed:
                self._timer.start()

    @Slot(str)
    def selectMicrophone(self, name):
        self._action(lambda: self.session.select_microphone(name or None), refresh_settings=True, note="Micrófono guardado.")

    @Slot(str)
    def openClass(self, class_id):
        if self.busy:
            return
        self._detail_id = class_id
        self._detail = {}
        self._last_detail = 0.0
        self.detailChanged.emit()
        if not self._submit("open_detail", lambda: self._collect(detail_id=class_id), action=True):
            self.closeClass()

    @Slot()
    def closeClass(self):
        self._last_detail = 0.0
        self._detail_id = ""
        self._detail = {}
        self.detailChanged.emit()

    @Slot(str, bool)
    def setTask(self, key, done):
        def work():
            cid, sep, index = key.rpartition("~")
            if not sep or not index.isdigit() or int(index) >= len((self.repo.leer(cid).get("resumen") or {}).get("destacados", [])):
                raise ValueError("La tarea ya no existe.")
            self.repo.marcar_hecho(key, done)
        self._action(work, detail_id=self._detail_id)

    def _idle_class(self, cid):
        return self.session.require_idle_class(cid)

    @Slot(str, str)
    def moveClass(self, cid, subject):
        def work():
            self._idle_class(cid)
            target = next((s for s in self.config.cargar()["asignaturas"] if s["id"] == subject), None)
            if target is None:
                raise ValueError("Selecciona una asignatura válida.")
            self.repo.actualizar(cid, asignatura=target["id"], nombre_asignatura=target["nombre"])
        self._action(work, detail_id=cid, note="Clase movida.")

    @Slot(str)
    def deleteClass(self, cid):
        if self.busy or self._summary_running:
            self.message.emit("Espera a que termine la operación en curso.", True)
            return
        def work():
            self._idle_class(cid)
            self.repo.eliminar(cid)
            return {**self._collect(full=True, note="Clase eliminada."), "clearDetail": cid}
        self._submit("action", work, action=True)

    @Slot(str)
    def generateSummary(self, cid):
        if self.busy or self._summary_running:
            self.message.emit("Ya hay una operación en curso.", True)
            return
        self._summary_running = True
        self._summary_target_id = cid
        self._last_model = self._last_detail = 0.0
        self.busyChanged.emit()
        def work():
            self.session.generate_manual_summary(cid)
        def done(f):
            self.resultReady.emit("summary", None, f.exception())
        self._summary_executor.submit(work).add_done_callback(done)

    @Slot(str, result="QVariantMap")
    def reportDraft(self, message):
        from PySide6.QtCore import qVersion
        from estudio.version import VERSION
        try:
            return diagnostics.draft(message, VERSION, qVersion(), model=self._settings.get("model"), device=self._settings.get("device"))
        except ValueError as exc:
            self.message.emit(str(exc), True)
            return {}

    @Slot(str, str)
    def openIssue(self, title, body):
        from PySide6.QtGui import QDesktopServices
        if not QDesktopServices.openUrl(QUrl(diagnostics.issue_url(title, body))):
            self.message.emit("No se pudo abrir el navegador.", True)

    @Slot(str)
    def copyText(self, text):
        QApplication.clipboard().setText(text)
        self.message.emit("Copiado al portapapeles.", False)

    @Slot(str, str)
    def exportText(self, text, suffix):
        if not text:
            return
        extension = ".md" if suffix == "md" else ".txt"
        path, _ = QFileDialog.getSaveFileName(None, "Guardar clase", "clase" + extension, "Markdown (*.md)" if suffix == "md" else "Texto (*.txt)")
        if path:
            try:
                Path(path).write_text(text, encoding="utf-8")
                self.message.emit("Archivo guardado.", False)
            except OSError as exc:
                self.message.emit(str(exc), True)

    @Slot(str, bool)
    def exportPdf(self, text, is_markdown):
        if not text:
            return
        from PySide6.QtGui import QTextDocument, QPageSize, QPageLayout
        from PySide6.QtCore import QMarginsF
        from PySide6.QtPrintSupport import QPrinter
        path, _ = QFileDialog.getSaveFileName(None, "Guardar clase en PDF", "clase.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(path)
            printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            printer.setPageMargins(QMarginsF(18, 18, 18, 18), QPageLayout.Unit.Millimeter)
            document = QTextDocument()
            if is_markdown:
                document.setHtml(documents_model.printable_html(text))
            else:
                document.setPlainText(text)
            document.print_(printer)
            if not Path(path).is_file() or not Path(path).stat().st_size:
                raise OSError("No se pudo escribir el PDF.")
            self.message.emit("PDF guardado.", False)
        except Exception as exc:
            self.message.emit(str(exc), True)

    @Slot(str)
    def importSchedule(self, raw):
        def work():
            count = 0
            def edit(cfg):
                nonlocal count
                count = import_schedule(cfg, raw)
            self._edit_config(edit)
            return f"Horario importado: {count} franjas nuevas."
        self._action(work)

    def _edit_config(self, edit):
        if self._summary_running:
            raise RuntimeError("Espera a que termine el resumen en curso.")
        state = self.session.snapshot()
        if state["active"] or state["draining"]:
            raise RuntimeError("Detén la escucha antes de modificar la configuración.")
        cfg = self.config.cargar()
        edit(cfg)
        self.config.guardar(cfg)
        self.session.cfg = cfg
        self.session.motor.cfg = cfg

    @Slot(str, str, str)
    def saveSubject(self, sid, name, color):
        self._action(lambda: self._edit_config(lambda cfg: academics.add_subject(cfg, name, color, sid)), note="Asignatura guardada.")

    @Slot(str)
    def removeSubject(self, sid):
        self._action(lambda: self._edit_config(lambda cfg: academics.remove_subject(cfg, sid, self.repo.listar())), note="Asignatura eliminada.")

    @Slot(int, str, str, str, str, str)
    def saveSlot(self, index, day, start, end, subject, room):
        self._action(lambda: self._edit_config(lambda cfg: academics.save_slot(cfg, index, day, start, end, subject, room)), note="Horario guardado.")

    @Slot(int)
    def removeSlot(self, index):
        self._action(lambda: self._edit_config(lambda cfg: academics.remove_slot(cfg, index)), note="Franja eliminada.")

    @Slot(str, str)
    def saveProfile(self, name, studies):
        def edit(cfg):
            cfg["perfil"].update(nombre=name.strip()[:120], estudios=studies.strip()[:160])
        self._action(lambda: self._edit_config(edit), refresh_settings=True, note="Perfil guardado.")

    def _loaded_model_name(self):
        engine = getattr(self.session.motor, "transcriptor", None)
        return getattr(getattr(engine, "active", engine), "nombre_modelo", "") or ""

    def _accelerator_state(self):
        engine = getattr(self.session.motor, "transcriptor", None)
        active = getattr(engine, "active", None)
        active_name = ""
        if active is not None:
            if active is getattr(engine, "vulkan", None):
                active_name = "vulkan"
            elif active is getattr(engine, "openvino", None):
                active_name = "openvino"
        return getattr(engine, "settings", None), active_name

    @Slot(bool)
    def setMcpIntegration(self, enabled):
        def work():
            from estudio import registrar_mcp
            if os.environ.get("AGENTE_CLASES_DATOS"):
                raise RuntimeError("Integración externa desactivada en instancias aisladas.")
            before = registrar_mcp.status()
            if before["invalid"] or (enabled and not before["available"]):
                raise RuntimeError("No se puede modificar la configuración de Claude Desktop. Consulta el registro.")
            registrar_mcp.registrar(log=self.session.log, quitar=not enabled)
            after = registrar_mcp.status()
            if after["invalid"] or (enabled and after["matching"] != after["available"]) or (not enabled and after["registered"]):
                raise RuntimeError("No se pudo completar la integración MCP.")
            return "Integración MCP actualizada. Reinicia Claude Desktop si está abierto."
        self._action(work, refresh_settings=True)

    @Slot()
    def cleanTestStartups(self):
        def work():
            if os.environ.get("AGENTE_CLASES_DATOS"):
                raise RuntimeError("La limpieza del inicio no está disponible en una instancia aislada.")
            from estudio.infrastructure.system.login_registration import cleanup_test_startups
            removed = cleanup_test_startups()
            return f"Entradas de prueba eliminadas: {len(removed)}."
        self._action(work, refresh_settings=True)

    @Slot()
    def refreshModelStorage(self):
        self._action(lambda: None, refresh_settings=True)

    @Slot()
    def chooseModelStorage(self):
        selected = QFileDialog.getExistingDirectory(None, "Carpeta para los modelos de Estudio")
        if not selected:
            return
        self._change_model_storage(selected)

    @Slot()
    def resetModelStorage(self):
        self._change_model_storage("")

    @Slot()
    def migrateModelStorage(self):
        selected = QFileDialog.getExistingDirectory(None, "Nueva ubicación para copiar los modelos de Estudio")
        if selected:
            self._change_model_storage(selected, copy_models=True)

    def _change_model_storage(self, parent, copy_models=False):
        def work():
            from estudio.infrastructure.transcription.models.model_storage import private_cache, import_cache
            self.session._begin_maintenance()
            try:
                cfg = self.config.cargar()
                source = private_cache(self.config.RUTA_DATOS, cfg["ajustes"])
                cfg["ajustes"]["whisper_cache_parent"] = parent
                private_cache(self.config.RUTA_DATOS, cfg["ajustes"], create=True)
                if copy_models and source.is_dir():
                    result = import_cache(self.config.RUTA_DATOS, cfg["ajustes"], source, report=self.accelerationProgressEvent.emit)
                    if result["incomplete"]:
                        raise RuntimeError("Hay modelos incompletos en el origen. Los originales se conservan; no se ha cambiado la ubicación.")
                self.config.guardar(cfg)
                return "Ubicación guardada. Los archivos anteriores se conservan; reinicia Estudio."
            finally:
                self.accelerationProgressEvent.emit("")
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot()
    def importStoredModels(self):
        selected = QFileDialog.getExistingDirectory(None, "Selecciona una caché hub de Hugging Face de confianza")
        if not selected:
            return
        def work():
            from estudio.infrastructure.transcription.models.model_storage import import_cache
            self.session._begin_maintenance()
            try:
                result = import_cache(self.config.RUTA_DATOS, self.config.cargar()["ajustes"], selected, report=self.accelerationProgressEvent.emit)
                return f"Copiados: {result['copied']} · Ya disponibles: {result['skipped']} · Incompletos: {result['incomplete']}."
            finally:
                self.accelerationProgressEvent.emit("")
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot()
    def pruneStoredBlobs(self):
        def work():
            from estudio.infrastructure.transcription.models.model_storage import prune_shared_blobs
            self.session._begin_maintenance()
            try:
                count = prune_shared_blobs(self.config.RUTA_DATOS, self.config.cargar()["ajustes"])
                return f"Archivos compartidos huérfanos eliminados: {count}."
            finally:
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot(str)
    def removeAcceleratorModel(self, model_id):
        def work():
            from estudio.infrastructure.transcription.models.model_storage import remove_accelerator_model
            self.session._begin_maintenance()
            try:
                remove_accelerator_model(self.config.RUTA_DATOS, self.config.cargar()["ajustes"], model_id, *self._accelerator_state())
                return "Archivos de modelo eliminados. Se conservan el motor y sus bibliotecas."
            finally:
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot()
    def inspectStorage(self):
        if self.busy:
            self.message.emit("Estudio está ocupado. Espera un momento.", True)
            return
        def work():
            from estudio.infrastructure.transcription.models.model_storage import storage_overview
            return {**self._collect(full=True), "storageOverview": storage_overview(self.config.RUTA_DATOS, self.config.cargar()["ajustes"])}
        self._submit("action", work, action=True)

    @Slot()
    def cleanUpdateStorage(self):
        def work():
            from estudio.infrastructure.system.update_cache import clean
            count = clean(self.config.RUTA_DATOS)
            return f"Archivos de actualización eliminados: {count}."
        self._action(work, refresh_settings=True)

    @Slot(str)
    def downloadStoredModel(self, name):
        def work():
            from estudio.infrastructure.transcription.models.model_download import prepare_model, MODEL_REPOSITORIES
            if name not in MODEL_REPOSITORIES:
                raise ValueError("Modelo no reconocido.")
            self.session._begin_maintenance()
            try:
                prepare_model(name, lambda phase, text, percent: self.accelerationProgressEvent.emit(text + (f" · {percent}%" if percent is not None else "")), self.session.log)
                return "Modelo descargado y comprobado."
            finally:
                self.accelerationProgressEvent.emit("")
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot()
    def cleanIncompleteModels(self):
        def work():
            from estudio.infrastructure.transcription.models.model_storage import clean_incomplete
            self.session._begin_maintenance()
            try:
                count = clean_incomplete(self.config.RUTA_DATOS, self.config.cargar()["ajustes"])
                return f"Descargas incompletas eliminadas: {count}."
            finally:
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot(str)
    def removeStoredModel(self, repo):
        def work():
            from estudio.infrastructure.transcription.models.model_storage import remove_model
            self.session._begin_maintenance()
            try:
                remove_model(self.config.RUTA_DATOS, self.config.cargar()["ajustes"], repo, self._loaded_model_name())
                return "Modelo eliminado de la caché propia."
            finally:
                self.session._end_maintenance()
        self._action(work, refresh_settings=True)

    @Slot(str, str, bool, int, int, int)
    def saveRecordingSettings(self, model, device, save_audio, start, pause, end):
        def work():
            if any(not 0 <= x <= 120 for x in (start, pause, end)):
                raise ValueError("Los márgenes deben estar entre 0 y 120 minutos.")
            result = self.session.save_settings(model, device, save_audio)
            self._edit_config(lambda cfg: cfg["ajustes"].update(margen_inicio_min=start, margen_descanso_min=pause, margen_fin_min=end))
            return "Ajustes guardados. Reinicia Estudio para aplicar el modelo y dispositivo." if result["restart"] else "Ajustes guardados."
        self._action(work, refresh_settings=True)

    @Slot(str, str, str, str, str)
    def saveProvider(self, provider, mode, model, base_url, key):
        from .provider_settings import apply_provider
        def edit(cfg):
            apply_provider(cfg, self.chat, provider, mode, model, base_url, key)
        self._action(lambda: self._edit_config(edit), refresh_settings=True, note="Proveedor guardado.")

    @Slot(str)
    def saveHubUrl(self, url):
        def edit(cfg):
            from urllib.parse import urlparse
            if url.strip() and (urlparse(url).scheme != "https" or not urlparse(url).netloc):
                raise ValueError("Introduce una URL HTTPS válida.")
            cfg["ajustes"]["url_hub"] = url.strip()
        self._action(lambda: self._edit_config(edit), refresh_settings=True, note="Enlace guardado.")

    @Slot(str, str)
    def chatAction(self, action, account):
        if self.busy:
            return
        def work():
            if self.session.snapshot()["active"] or self.session.snapshot()["draining"] or self._summary_running:
                raise RuntimeError("Espera a que termine la grabación o el resumen.")
            if action == "models":
                models = self.chat.models()
                output = self._collect(settings=True)
                output["settings"]["chatModels"] = models
                return output
            if action == "connect":
                status = self.chat.sign_in(account)
            elif action == "select":
                status = self.chat.select(account)
            elif action == "disconnect":
                status = self.chat.sign_out()
            elif action == "resume":
                status = self.chat.resume()
            else:
                raise ValueError("Acción no válida.")
            return self._collect(settings=True, note=status.get("warning") or "Cuenta actualizada. Guarda el proveedor para aplicar la selección.")
        self._submit("action", work, action=True)

    def release_notes(self, version, notes):
        # Called on the GUI thread; configuration edits use the serialized worker.
        def work():
            cfg = self.config.cargar()
            if cfg["ajustes"].get("ultima_version_vista") == version:
                return {}
            previous = cfg["ajustes"].get("ultima_version_vista")
            cfg["ajustes"]["ultima_version_vista"] = version
            self.config.guardar(cfg)
            return {"releaseNotes": (version, notes)} if previous and notes else {}
        if not self.busy and self._future is None:
            self._submit("release-notes", work)

    @Slot()
    def checkUpdates(self):
        if self.busy:
            return
        def collect_update():
            from estudio.infrastructure.system import updates as actualizacion
            from estudio.version import VERSION
            info = actualizacion.buscar(forzar=True)
            actualizacion.revisar_panel(info)
            newer = info and actualizacion.es_mas_nueva(info["version"])
            note = f"Versión {info['version']} disponible en GitHub." if newer else (actualizacion.ultimo_error or "No se pudo consultar la versión.") if info is None else f"Ya tienes la última versión ({VERSION})."
            return {**self._collect(full=True, note=note), "updateVersion": info["version"] if newer else ""}
        self._submit("action", collect_update, action=True)

    @Slot(str)
    def setUpdateStatus(self, text):
        self._desktop_update({"updateStatus": text})

    @Slot()
    def requestSetup(self):
        if self.busy or self._snapshot.get("loading") or self._snapshot.get("active") or self._snapshot.get("draining") or self._summary_running or getattr(self.session, "automatic_summary_pending", lambda: False)():
            self.message.emit("Espera a que terminen las tareas antes de abrir el asistente.", True)
            return
        self.setup_after_exit = True
        self.stopAndExit()

    @Slot()
    def requestUpdate(self):
        if self.busy or self._snapshot.get("loading") or self._snapshot.get("active") or self._snapshot.get("draining") or self._summary_running or getattr(self.session, "automatic_summary_pending", lambda: False)():
            self.message.emit("Espera a que terminen las grabaciones, transcripciones y resúmenes antes de actualizar.", True)
            return
        self.update_after_exit = True
        self.stopAndExit()

    def _install_acceleration(self, install, label):
        if self.busy or self._snapshot.get("loading") or self._snapshot.get("active") or self._snapshot.get("draining"):
            self.message.emit("Espera a que termine la preparación o grabación.", True)
            return
        self._set_acceleration_progress(f"Comprobando {label}…")
        def work():
            try:
                return install(True, self.accelerationProgressEvent.emit)
            finally:
                self.accelerationProgressEvent.emit("")
        self._action(work, refresh_settings=True)

    @Slot()
    def installCuda(self):
        self._install_acceleration(self.session.install_cuda, "CUDA")

    @Slot()
    def installAcceleration(self):
        self._install_acceleration(self.session.install_intel, "OpenVINO")

    @Slot()
    def installVulkan(self):
        self._install_acceleration(self.session.install_vulkan, "Vulkan")

    @Slot()
    def refreshAcceleration(self):
        self._action(lambda: None, refresh_settings=True)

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
