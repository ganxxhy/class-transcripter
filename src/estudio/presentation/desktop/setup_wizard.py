"""First-run Qt Quick window. Draft edits never start the recording engine."""
import copy
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer, QTimeZone, QUrl, QEventLoop
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QFileDialog, QSystemTrayIcon
from . import setup_state, appearance, sky, profile
from estudio.presentation.desktop.models import dashboard as dashboard_model
from .desktop_integration import preferences, save_preference
from estudio.device_choices import DEVICE_CHOICES
from estudio.domain import academics
from estudio.application.academics import import_schedule

STEPS = ('Bienvenida', 'Tu perfil', 'Asignaturas y horario', 'Micrófono y grabación',
         'Transcripción y aceleración', 'Inteligencia artificial', 'Apariencia',
         'Integración con tu sistema', 'Todo preparado')
PROVIDER_MODELS = {'claude': 'modelo_resumen', 'gemini': 'modelo_gemini',
                   'openai': 'modelo_openai', 'chatgpt': 'modelo_chatgpt'}
SCHEDULE_PROMPT = (
    'Lee el horario que adjunto y devuelve únicamente un objeto JSON válido, '
    'sin explicaciones ni Markdown. Usa esta estructura:\n'
    '{"asignaturas":[{"id":"programacion","nombre":"Programación"}],'
    '"horario":[{"dia":"lunes","inicio":"09:00","fin":"10:00",'
    '"asignatura":"programacion","aula":""}]}\n'
    'Incluye cada asignatura una sola vez con un id único y estable. Cada franja '
    'debe referenciar ese id, usar días lunes, martes, miercoles, jueves, viernes, '
    'sabado o domingo y horas en formato HH:MM de 24 horas. No añadas descansos, '
    'no inventes datos ilegibles ni generes franjas solapadas. Deja el aula vacía '
    'si no aparece. Devuelve una franja por clase y respeta sus horas exactas. '
    'Los valores del ejemplo son ilustrativos: no los incluyas salvo que aparezcan '
    'en mi horario.'
)


def choices(items):
    return [{'value': key, 'label': label} for key, label in items]


class SetupController(QObject):
    changed = Signal()
    appearanceChanged = Signal()
    levelChanged = Signal()
    finished = Signal(bool)

    def __init__(self, config, registration, chat, existing=False):
        super().__init__()
        self.config, self.registration, self.chat, self.existing = config, registration, chat, existing
        self.cfg, self.login, self.step = setup_state.load_draft(config, registration, existing)
        self.a = self.cfg['ajustes']
        self.status = ''
        self.error = False
        self._closed = False
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='estudio-setup')
        self.future = None
        self._on_worker_result = None
        self.worker_progress = ''
        self.worker_kind = ''
        self._blocking_job = False
        self.mics_checked = self.hardware_checked = False
        self.mics = []
        self.vendors = []
        self.vulkan_available = False
        self.vulkan_text = ''
        self.native_accent = None
        self.stream = self.meter = None
        self.mic_name = ''
        self.chat_models = []
        self.provider_form = self._provider_form()
        self.mcp = self._mcp_status()
        self._refresh_theme()
        self.poll = QTimer(self)
        self.poll.setInterval(100)
        self.poll.timeout.connect(self.check_worker)
        self.poll.start()
        self.meter_timer = QTimer(self)
        self.meter_timer.setInterval(33)
        self.meter_timer.timeout.connect(self.levelChanged.emit)
        self.clock = QTimer(self)
        self.clock.setInterval(30000)
        self.clock.timeout.connect(self._refresh_theme)
        self.clock.start()

    def _mcp_status(self):
        isolated = bool(os.environ.get("AGENTE_CLASES_DATOS") or getattr(self.registration, 'isolated', False))
        if isolated:
            return {'available': 0, 'registered': 0, 'invalid': 0, 'isolated': True}
        from estudio.integrations.mcp import registration as registrar_mcp
        return {**registrar_mcp.status(), 'isolated': False}

    def _apply_mcp(self):
        if 'jornada_setup_mcp_requested' not in self.a:
            return
        desired = self.a['jornada_setup_mcp_requested']
        if not isinstance(desired, bool):
            raise ValueError('Preferencia MCP no válida.')
        status = self._mcp_status()
        if status['isolated'] or status['invalid'] or (not status['available'] and desired):
            raise ValueError('No se puede modificar la integración MCP de forma segura. Revisa las opciones de IA.')
        from estudio.integrations.mcp import registration as registrar_mcp
        registrar_mcp.registrar(log=lambda *_: None, quitar=not desired)
        self.mcp = self._mcp_status()
        if (desired and self.mcp['registered'] != self.mcp['available']) or (not desired and self.mcp['registered']):
            raise RuntimeError('No se ha podido aplicar la integración MCP.')

    @Slot(bool)
    def chooseModelLocation(self, reset):
        if self.existing:
            self.report('Cambia la ubicación desde Ajustes para poder trasladar los modelos existentes.', True)
            return
        try:
            from estudio.infrastructure.transcription.models.model_storage import private_cache
            selected = '' if reset else QFileDialog.getExistingDirectory(None, 'Carpeta para los modelos de Estudio')
            if not reset and not selected:
                return
            candidate = {**self.a, 'whisper_cache_parent': selected}
            private_cache(self.config.RUTA_DATOS, candidate)
            self.a['whisper_cache_parent'] = selected
            self.report()
        except Exception as exc:
            self.report(exc, True)

    def _provider_form(self):
        provider = self.a.get('proveedor')
        if provider not in PROVIDER_MODELS or (provider == 'claude' and self.a.get('resumen_modo') == 'cuenta'):
            provider = 'off'
        return {'provider': provider, 'model': self.a.get(PROVIDER_MODELS.get(provider, ''), ''),
                'endpoint': self.a.get('openai_base_url', ''), 'key': ''}

    def _refresh_theme(self):
        app = QApplication.instance()
        native = app.palette()
        accent = native.color(QPalette.ColorRole.Accent).name() if sys.platform == 'win32' else self.native_accent
        actual = sky.sky_state(city=self.a.get('jornada_sky_city','auto'),
                               zone=bytes(QTimeZone.systemTimeZoneId()).decode(errors='replace'),
                               ip_location=self.a.get('jornada_sky_ip'),
                               weather_mode=appearance.preferences(self.cfg)['weatherMode'])
        self._sky = setup_state.preview_sky(self.step, actual)
        self._appearance = appearance.palette(appearance.preferences(self.cfg), native.color(QPalette.ColorRole.Window).lightness() < 128, accent, self._sky)
        self.appearanceChanged.emit()

    @Property('QVariantMap', notify=appearanceChanged)
    def appearance(self):
        return self._appearance

    @Property('QVariantMap', notify=appearanceChanged)
    def sky(self):
        return self._sky

    @Property(float, notify=levelChanged)
    def audioLevel(self):
        return self.meter.level() if self.meter else 0.0

    @Property('QVariantMap', notify=changed)
    def state(self):
        a, cfg = self.a, self.cfg
        dashboard = dashboard_model.dashboard(cfg, [], set())
        prefs = preferences(cfg)
        visual = appearance.preferences(cfg)
        selected = a.get('microfono')
        mic_items = [('', 'Predeterminado del sistema')] + [(m['nombre'], m['nombre']) for m in self.mics]
        if selected is not None and not any(k == selected for k, _ in mic_items):
            mic_items.append((selected, str(selected) + (' (no disponible)' if self.mics_checked else '')))
        avatar = profile.avatar_path(self.config.RUTA_DATOS, cfg['perfil'].get('jornada_avatar'))
        return {'step': self.step, 'steps': list(STEPS), 'busy': self.future is not None,
                'status': self.status, 'error': self.error, 'existing': self.existing, 'workerKind': self.worker_kind, 'micsChecked': self.mics_checked,
                'mcp': self.mcp, 'mcpEnabled': self.a.get('jornada_setup_mcp_requested', bool(self.mcp['registered'])),
                'modelLocation': a.get('whisper_cache_parent', ''),
                'startMargin': a.get('margen_inicio_min',5), 'breakMargin': a.get('margen_descanso_min',15), 'endMargin': a.get('margen_fin_min',10),
                'name': cfg['perfil'].get('nombre',''), 'studies': cfg['perfil'].get('estudios',''),
                'avatar': QUrl.fromLocalFile(str(avatar)).toString() if avatar else '',
                'subjects': dashboard['subjects'], 'schedule': dashboard['schedule'], 'todayIndex': dashboard['todayIndex'],
                'scheduleValid': setup_state.valid_schedule(cfg), 'colors': list(academics.PALETTE),
                'microphones': choices(mic_items), 'microphone': selected if selected is not None else '', 'micTesting': self.stream is not None, 'micName': self.mic_name,
                'saveAudio': bool(a.get('guardar_audio')), 'autoListen': bool(a.get('jornada_auto_listen')) and setup_state.valid_schedule(cfg),
                'model': a.get('modelo_whisper','auto'), 'device': a.get('dispositivo','auto'), 'devices': choices(DEVICE_CHOICES),
                'vendors': self.vendors, 'hardwareChecked': self.hardware_checked, 'vulkanAvailable': self.vulkan_available, 'vulkanText': self.vulkan_text,
                'provider': self.provider_form['provider'], 'aiModel': self.provider_form['model'], 'endpoint': self.provider_form['endpoint'],
                'chatModels': choices((m['id'],m['name']) for m in self.chat_models), 'autoSummaries': bool(a.get('jornada_auto_summaries')),
                'theme': visual['theme'], 'accent': visual['accent'], 'panel': visual['statusPanel'],
                **{key: visual[key] for key in appearance.SKY_DEFAULTS},
                'city': a.get('jornada_sky_city','auto'), 'cities': choices([('auto','Automática según zona horaria')] + ([('ip','Ubicación por IP guardada')] if a.get('jornada_sky_ip') else []) + [(c,c) for c in sky.CITIES]),
                'login': self.login, 'loginSupported': self.registration.supported, 'loginIsolated': bool(getattr(self.registration, 'isolated', False)),
                'trayAvailable': QSystemTrayIcon.isSystemTrayAvailable(), 'desktop': prefs}

    def report(self, text='', error=False):
        self.status, self.error = str(text), error
        self.changed.emit()

    def persist(self):
        if not self.existing:
            setup_state.save_draft(self.config, self.cfg, self.login, self.step)

    @Slot(str, 'QVariant')
    def setValue(self, key, value):
        try:
            if key in ('name','studies'):
                self.cfg['perfil']['nombre' if key == 'name' else 'estudios'] = str(value)[:120 if key == 'name' else 160]
            elif key in ('saveAudio','autoListen','autoSummaries') and isinstance(value, bool):
                if key == 'autoListen' and value and not setup_state.valid_schedule(self.cfg):
                    raise ValueError('Configura primero un horario válido.')
                self.a[{'saveAudio':'guardar_audio','autoListen':'jornada_auto_listen','autoSummaries':'jornada_auto_summaries'}[key]] = value
            elif key in ('startMargin','breakMargin','endMargin') and type(value) in (int,float) and int(value)==value and 0 <= value <= 120:
                self.a[{'startMargin':'margen_inicio_min','breakMargin':'margen_descanso_min','endMargin':'margen_fin_min'}[key]] = int(value)
            elif key == 'mcpEnabled' and isinstance(value,bool):
                if self.mcp['isolated'] or self.mcp['invalid'] or not self.mcp['available']:
                    raise ValueError('Integración MCP no disponible.')
                self.a['jornada_setup_mcp_requested'] = value
            elif key == 'microphone':
                self.stopMic()
                self.a['microfono'] = value if value != '' else None
            elif key == 'model' and value in ('auto','small','medium','large-v3-turbo','large-v3'):
                self.a['modelo_whisper'] = value
            elif key == 'device' and value in dict(DEVICE_CHOICES):
                self.a['dispositivo'] = value
            elif key == 'provider' and value in (*PROVIDER_MODELS, 'off'):
                self.provider_form.update(provider=value, model=self.a.get(PROVIDER_MODELS.get(value,''),''), key='')
            elif key in ('aiModel','endpoint','apiKey'):
                self.provider_form[{'aiModel':'model','endpoint':'endpoint','apiKey':'key'}[key]] = str(value)
                if key == 'apiKey': return  # secrets are not exposed by state or draft
            elif key == 'theme' and value in appearance.THEMES:
                self.a['jornada_ui_theme'] = value
            elif key == 'accent' and value in appearance.ACCENTS:
                if value == 'system' and not self._appearance['systemAccentAvailable']:
                    raise ValueError('No se puede obtener el color de acento del sistema.')
                self.a['jornada_ui_accent'] = value
            elif key in appearance.SKY_KEYS or key == 'reset':
                appearance.save_sky_preference(self.cfg, key, value)
            elif key == 'panel' and value in appearance.STATUS_PANELS:
                self.a['jornada_status_panel'] = value
            elif key == 'city' and value in ('auto', 'ip', *sky.CITIES):
                self.a['jornada_sky_city'] = value
            elif key == 'login' and isinstance(value,bool) and self.registration.supported:
                self.login = value
            else:
                save_preference(self.cfg,key,value)
            if key in ('theme','accent','city','reset') or key in appearance.SKY_KEYS: self._refresh_theme()
            self.changed.emit()
        except (ValueError,TypeError) as exc:
            self.report(exc,True)

    @Slot(str,str,str,result=bool)
    def saveSubject(self, sid, name, color):
        try:
            academics.add_subject(self.cfg,name,color,sid)
            self.persist(); self.report(); return True
        except Exception as exc:
            self.report(exc,True); return False

    @Slot(str,result=bool)
    def removeSubject(self, sid):
        try:
            records = []
            if self.existing:
                from estudio.bootstrap import build_repository
                records = build_repository().listar()
            academics.remove_subject(self.cfg,sid,records)
            self.persist(); self.report(); return True
        except Exception as exc:
            self.report(exc,True); return False

    @Slot(int,str,str,str,str,str,result=bool)
    def saveSlot(self,index,day,start,end,subject,room):
        try:
            academics.save_slot(self.cfg,index,day,start,end,subject,room)
            self.persist(); self.report(); return True
        except Exception as exc:
            self.report(exc,True); return False

    @Slot(int,result=bool)
    def removeSlot(self,index):
        try:
            academics.remove_slot(self.cfg,index)
            if not setup_state.valid_schedule(self.cfg): self.a['jornada_auto_listen'] = False
            self.persist(); self.report(); return True
        except Exception as exc:
            self.report(exc,True); return False

    @Slot(str,result=bool)
    def importSchedule(self,raw):
        try:
            import_schedule(self.cfg,raw)
            self.persist(); self.report('Horario importado.'); return True
        except Exception as exc:
            self.report(exc,True); return False

    @Slot(result=bool)
    def importFile(self):
        path,_ = QFileDialog.getOpenFileName(None,'Importar horario','','JSON (*.json)')
        if not path: return False
        try: return self.importSchedule(Path(path).read_text(encoding='utf-8'))
        except Exception as exc:
            self.report(exc,True); return False

    @Property(str, constant=True)
    def schedulePrompt(self):
        return SCHEDULE_PROMPT

    @Slot()
    def copyPrompt(self):
        QApplication.clipboard().setText(self.schedulePrompt)
        self.report('Prompt copiado. Adjunta tu captura a la IA y pega aquí el JSON resultante.')

    @Slot()
    def chooseAvatar(self):
        path,_ = QFileDialog.getOpenFileName(None,'Foto de perfil','','Imágenes (*.png *.jpg *.jpeg *.webp)')
        if path:
            try:
                self.cfg['perfil']['jornada_avatar'] = profile.create_avatar(self.config.RUTA_DATOS,path)
                self.persist(); self.report('Foto de perfil seleccionada.')
            except Exception as exc: self.report(exc,True)

    def work(self, fn, on_result, *, blocking=False, kind=""):
        if self.future is not None or self._closed: return
        self.worker_progress = ''
        self._on_worker_result = on_result
        self.worker_kind = kind
        self._blocking_job = blocking
        self.future = self.executor.submit(fn)
        self.report('Trabajando…')

    def check_worker(self):
        if self.future is None: return
        if not self.future.done():
            if self.worker_progress and self.worker_progress != self.status: self.report(self.worker_progress)
            return
        future, self.future = self.future, None
        callback, self._on_worker_result = self._on_worker_result, None
        self.worker_kind = ""
        self._blocking_job = False
        if self._closed: return
        try:
            self.status = 'Operación completada.'
            callback(future.result()); self.report(self.status)
        except Exception as exc: self.report(exc,True)

    @Slot()
    def detectMics(self):
        from estudio.infrastructure.audio.capture import microfonos
        def apply(devices):
            self.mics, self.mics_checked = devices, True
            selected = self.a.get('microfono')
            if isinstance(selected,int):
                self.a['microfono'] = next((x['nombre'] for x in devices if x['indice']==selected),selected)
        self.work(lambda: microfonos(True),apply,kind="mics")

    @Slot()
    def testMic(self):
        if self.stream is not None:
            self.stopMic(); return
        from estudio.infrastructure.audio.meter import MeteredAudioInput
        try:
            self.meter = MeteredAudioInput()
            self.stream,self.mic_name = self.meter.open(self.a.get('microfono'),lambda *_:None,lambda *_:None)
            self.meter_timer.start(); self.report('Habla para comprobar el nivel. No se guarda ni transcribe audio.')
        except Exception as exc:
            self.meter = None; self.report(exc,True)

    def stopMic(self):
        self.meter_timer.stop()
        stream,self.stream = self.stream,None
        self.meter = None
        if stream is not None:
            try: stream.stop()
            except Exception: pass
            try: stream.close()
            except Exception: pass
            self.levelChanged.emit(); self.changed.emit()

    @Slot()
    def detectHardware(self):
        from estudio.infrastructure.system.gpu_detection import detect_gpu_vendors
        from estudio.infrastructure.transcription.vulkan.engine import VulkanWhisper
        settings = copy.deepcopy(self.a)
        root = Path(self.config.RUTA_DATOS)
        def detect():
            vendors = sorted(detect_gpu_vendors())
            worker = VulkanWhisper(root/'vulkan',settings,lambda *_:None)
            name,error = worker.hardware_probe() if {'intel','amd'}.intersection(vendors) else ('','')
            return vendors, bool(worker.installed() and not error), name or error or ('Motor disponible' if worker.installed() else 'Motor Vulkan no disponible en esta instalación.')
        def apply(result):
            self.vendors,self.vulkan_available,self.vulkan_text = result
            self.hardware_checked = True
        self.work(detect,apply,kind="hardware")

    @Slot(str)
    def installAcceleration(self,kind):
        settings = copy.deepcopy(self.a)
        root = Path(self.config.RUTA_DATOS)
        def progress(text): self.worker_progress = str(text)
        def install():
            from estudio.infrastructure.system.gpu_detection import detect_gpu_vendors
            vendors = detect_gpu_vendors()
            if kind=='cuda' and 'nvidia' in vendors:
                from estudio.infrastructure.transcription.whisper.cuda_runtime import install_runtime
                return install_runtime(root/'cuda',progress)
            if kind=='openvino' and 'intel' in vendors:
                from estudio.infrastructure.transcription.openvino.runtime import install_acceleration_pack
                return install_acceleration_pack(root/'openvino',settings,progress)
            if kind=='vulkan' and {'amd','intel'}.intersection(vendors):
                from estudio.infrastructure.transcription.vulkan.engine import VulkanWhisper
                from estudio.infrastructure.transcription.vulkan.models import download_vulkan_models
                worker = VulkanWhisper(root/'vulkan',settings,progress)
                name,error = worker.hardware_probe()
                if not worker.installed() or error: raise RuntimeError(error or 'Motor Vulkan no disponible.')
                return download_vulkan_models(root/'vulkan',settings,progress)
            raise RuntimeError('No se ha detectado hardware compatible.')
        def applied(result):
            self.status = 'Recursos preparados. ' + (result if isinstance(result,str) else 'Comprueba el dispositivo en Ajustes.')
        self.work(install,applied,blocking=True)

    @Slot()
    def connectChat(self):
        if self.provider_form['provider'] != 'chatgpt': self.setValue('provider','chatgpt')
        def connect():
            if not self.chat.status().get('connected'): self.chat.sign_in('')
            return self.chat.models()
        def apply(models): self.chat_models = models
        self.work(connect,apply,blocking=True,kind="chatModels")

    @Slot()
    def detectLocation(self):
        def apply(location):
            self.a.update(jornada_sky_ip=location,jornada_sky_city='ip')
            self._refresh_theme()
        self.work(sky.lookup_ip_location,apply,blocking=True)

    def _save_provider(self):
        from .provider_settings import apply_provider
        form = self.provider_form
        key = form['provider']
        candidate = copy.deepcopy(self.cfg)
        apply_provider(candidate,self.chat,'claude' if key=='off' else key,'off' if key=='off' else 'account' if key=='chatgpt' else 'api',form['model'],form['endpoint'],form['key'])
        self.a.update(candidate['ajustes'])
        form['key'] = ''

    @Slot()
    def enterStep(self):
        if self.step==3 and not self.mics_checked: self.detectMics()
        if self.step==4 and not self.hardware_checked: self.detectHardware()
        if self.step==6 and sys.platform.startswith('linux') and self.native_accent is None:
            from .system_accent import read_linux_accent
            def apply(value):
                self.native_accent = value
                self._refresh_theme()
            self.work(read_linux_accent,apply)

    def show_step(self, step):
        """Update the solar preview, palette and native title bar together."""
        self.step = max(0, min(len(STEPS) - 1, step))
        self._refresh_theme()
        self.changed.emit()

    @Slot(int)
    def advance(self, direction):
        if self.future is not None or self._closed: return
        try:
            if direction>0 and self.step==5: self._save_provider()
            self.stopMic()
            if direction>0 and self.step==8:
                final_cfg = copy.deepcopy(self.cfg)
                final_cfg['ajustes'].pop('jornada_setup_mcp_requested', None)
                setup_state.commit(self.config,self.registration,final_cfg,self.login)
                # External integration is attempted only after the local settings
                # are committed. A failure is visible and can be retried.
                try:
                    self._apply_mcp()
                except Exception as exc:
                    self.mcp = self._mcp_status()
                    self.persist()
                    self.report('Preferencias guardadas. No se pudo aplicar MCP: ' + str(exc), True)
                    return
                self._closed = True
                self.finished.emit(True); return
            self.show_step(self.step + direction)
            self.persist(); self.report(); self.enterStep()
        except Exception as exc: self.report(exc,True)

    @Slot()
    def skip(self):
        if self.future is not None or not 0 < self.step < 8: return
        try:
            if self.step==5: self.provider_form = self._provider_form()
            self.stopMic(); self.show_step(self.step + 1)
            self.persist(); self.report(); self.enterStep()
        except Exception as exc: self.report(exc,True)

    @Slot(result=bool)
    def cancel(self):
        if self._closed: return True
        if self.future is not None and self._blocking_job:
            self.report('Espera a que termine la operación en curso antes de cerrar.',True); return False
        try: self.persist()
        except Exception as exc: self.report(exc,True); return False
        self.stopMic()
        self._closed = True
        self.finished.emit(False)
        return True

    def shutdown(self):
        self.poll.stop(); self.clock.stop(); self.stopMic()
        self.executor.shutdown(wait=True,cancel_futures=True)


def create_setup_window(controller, fonts=None):
    from PySide6.QtQml import QQmlApplicationEngine, QQmlEngine
    from .icon_provider import IconProvider
    engine = QQmlApplicationEngine()
    QQmlEngine.setObjectOwnership(controller, QQmlEngine.ObjectOwnership.CppOwnership)
    engine.addImageProvider('jornada-icons',IconProvider())
    context = engine.rootContext()
    context.setContextProperty('setup',controller)
    for key,value in (fonts or {'uiFont':'Sans Serif','displayFont':'Sans Serif','monoFont':'Monospace'}).items():
        context.setContextProperty(key,value)
    warnings = []
    engine.warnings.connect(lambda errors: warnings.extend(e.toString() for e in errors))
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name('Setup.qml'))))
    if not engine.rootObjects():
        raise RuntimeError('No se pudo abrir la configuración inicial: ' + '\n'.join(warnings))
    return engine,engine.rootObjects()[0],warnings


def run_setup(config,registration,chat,existing=False,fonts=None,activation_router=None):
    from shiboken6 import delete
    from .title_bar import bind_title_bar
    controller = SetupController(config,registration,chat,existing)
    engine = None
    try:
        engine,window,_ = create_setup_window(controller,fonts)
        bind_title_bar(window,controller)
        if activation_router is not None:
            from .single_instance import restore_window
            activation_router.attach_setup(lambda: restore_window(window))
        result = [False]
        loop = QEventLoop()
        def finish(accepted):
            result[0] = accepted
            loop.quit()
        controller.finished.connect(finish)
        controller.enterStep()
        loop.exec()
        window.hide()
        return result[0]
    finally:
        if activation_router is not None:
            activation_router.detach_setup()
        controller.shutdown()
        if engine is not None: delete(engine)
