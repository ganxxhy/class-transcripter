"""First-run, resumable preferences and verified update staging regressions."""
import copy
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from estudio.presentation.desktop import setup_state, desktop_integration, provider_settings, appearance, title_bar
from estudio.domain import academics as academic_model
from estudio.config import settings as config
from estudio.infrastructure.system import updates as actualizacion
from estudio.infrastructure.system import update_cache


class SetupTests(unittest.TestCase):
    def fake_config(self, root, existing=None):
        return SimpleNamespace(vacia=config.vacia, RUTA_CONFIG=str(Path(root)/'config.json'),
                               RUTA_DATOS=str(Path(root)/'datos'), cargar=lambda: copy.deepcopy(existing or config.vacia()), guardar=Mock())

    def test_new_defaults_are_not_global_migration(self):
        fresh=setup_state.new_configuration(config)
        a=fresh['ajustes']
        self.assertFalse(a['jornada_auto_summaries'])
        self.assertFalse(a['jornada_auto_listen'])
        self.assertEqual((a['jornada_ui_theme'],a['jornada_ui_accent']),('sky','solar'))
        self.assertEqual((a['jornada_close'],a['jornada_start_window']),('tray','window'))
        self.assertTrue(a['jornada_download_updates'])
        self.assertTrue(a['jornada_check_updates'])
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY':'ambient-key'}):
            self.assertFalse(config.resumen_en_pc(fresh))
        self.assertNotIn('jornada_auto_summaries',config.vacia()['ajustes'])

    def test_solar_preview_visits_day_and_night_without_persisting_simulation(self):
        cfg = setup_state.new_configuration(config)
        before = copy.deepcopy(cfg)
        previews = [setup_state.preview_sky(i, {"place": "Madrid", "altitude": -80}) for i in range(9)]
        self.assertEqual(previews[0]["phase"], "Mañana temprana")
        self.assertEqual(previews[3]["phase"], "Mediodía")
        self.assertEqual(previews[-1]["phase"], "Noche")
        self.assertTrue(all(p["preview"] and p["place"] == "Madrid" for p in previews))
        self.assertFalse(previews[0]["dark"])
        self.assertTrue(previews[-1]["dark"])
        self.assertEqual(previews[-1]["stars"], 1)
        palettes = [appearance.palette(appearance.preferences(cfg), False, None, p) for p in previews]
        self.assertEqual([palettes[i]["accent"] for i in (0, 3, 6, 8)],
                         ["#F69A66", "#2563EB", "#F69A66", "#88A8FF"])
        captions = [title_bar.caption_palette(p) for p in palettes]
        self.assertNotEqual(captions[0], captions[-1])
        for bg, fg in captions:
            self.assertGreaterEqual(appearance.contrast(bg, fg), 4.5)
        self.assertEqual(cfg, before)

    def test_solar_preview_respects_independent_explicit_theme_and_accent(self):
        cfg = setup_state.new_configuration(config)
        morning, night = setup_state.preview_sky(0), setup_state.preview_sky(8)
        for theme in ('light', 'dark', 'system'):
            appearance.save_preferences(cfg, theme, 'solar')
            results = [appearance.palette(appearance.preferences(cfg), True, '#8844CC', s) for s in (morning, night)]
            self.assertEqual([p['dark'] for p in results], [theme != 'light'] * 2)
            self.assertNotEqual(results[0]['accent'], results[1]['accent'])
        for accent, color in [('jornada', '#2563EB'), ('system', '#8844cc')]:
            appearance.save_preferences(cfg, 'sky', accent)
            results = [appearance.palette(appearance.preferences(cfg), False, '#8844CC', s) for s in (morning, night)]
            self.assertEqual([p['accent'] for p in results], [color] * 2)
            self.assertEqual([p['dark'] for p in results], [False, True])

    def test_schedule_required_and_validated(self):
        cfg=setup_state.new_configuration(config)
        cfg['ajustes']['jornada_auto_listen']=True
        self.assertFalse(setup_state.finalize(cfg)['ajustes']['jornada_auto_listen'])
        sid=academic_model.add_subject(cfg,'Math','#2563EB')
        academic_model.save_slot(cfg,-1,'lunes','09:00','10:00',sid,'')
        self.assertTrue(setup_state.finalize(cfg)['ajustes']['jornada_auto_listen'])
        cfg['horario'].append(copy.deepcopy(cfg['horario'][0]))
        self.assertFalse(setup_state.finalize(cfg)['ajustes']['jornada_auto_listen'])

    def test_draft_resumes_without_credentials_and_existing_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            cfg=self.fake_config(root)
            reg=SimpleNamespace(supported=True,enabled=lambda:False,set=Mock())
            new,login,step=setup_state.load_draft(cfg,reg)
            self.assertTrue(login); self.assertEqual(step,0)
            new['perfil']['nombre']='Test'
            new['ajustes']['openai_api_key']='secret'
            setup_state.save_draft(cfg,new,False,4)
            self.assertNotIn('secret',setup_state.draft_path(cfg).read_text())
            resumed,login,step=setup_state.load_draft(cfg,reg)
            self.assertEqual((resumed['perfil']['nombre'],login,step),('Test',False,4))
            cfg.guardar.assert_not_called(); reg.set.assert_not_called()
            existing=config.vacia(); existing['ajustes']['jornada_auto_summaries']=False
            cfg.cargar=lambda:copy.deepcopy(existing)
            result,login,step=setup_state.load_draft(cfg,reg,existing=True)
            self.assertEqual(result,existing); self.assertEqual(step,0)

    def test_finish_registers_login_and_removes_draft(self):
        with tempfile.TemporaryDirectory() as root:
            cfg=self.fake_config(root)
            reg=SimpleNamespace(supported=True,enabled=lambda:False,set=Mock())
            new=setup_state.new_configuration(cfg)
            setup_state.save_draft(cfg,new,True,8)
            setup_state.commit(cfg,reg,new,True)
            reg.set.assert_called_once_with(True)
            cfg.guardar.assert_called_once()
            self.assertFalse(setup_state.draft_path(cfg).exists())

    def test_commit_rolls_back_registration_on_failure(self):
        with tempfile.TemporaryDirectory() as root:
            cfg=self.fake_config(root); cfg.guardar.side_effect=OSError('disk')
            reg=SimpleNamespace(supported=True,enabled=lambda:False,set=Mock())
            with self.assertRaises(OSError): setup_state.commit(cfg,reg,config.vacia(),True)
            self.assertEqual([x.args for x in reg.set.call_args_list],[(True,),(False,)])

    def test_update_preferences_independent(self):
        cfg=config.vacia()
        p=desktop_integration.preferences(cfg)
        self.assertTrue(p['checkUpdates']); self.assertTrue(p['downloadUpdates'])
        desktop_integration.save_preference(cfg,'update',False)
        desktop_integration.save_preference(cfg,'notifications',False)
        p=desktop_integration.preferences(cfg)
        self.assertTrue(p['checkUpdates']); self.assertTrue(p['downloadUpdates'])
        self.assertFalse(p['categories']['update'])
        desktop_integration.save_preference(cfg,'downloadUpdates',False)
        self.assertTrue(desktop_integration.preferences(cfg)['checkUpdates'])


class CacheTests(unittest.TestCase):
    def test_cleanup_managed_updates_only_and_respects_download_lock(self):
        from estudio.infrastructure.storage.file_lock import try_file_lock
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            directory = root / "updates"
            directory.mkdir()
            final = directory / ("Estudio-1.2.3-" + "a" * 64 + ".exe")
            partial = final.with_suffix(".exe.part")
            other = directory / "keep.exe"
            for path in (final, partial, other):
                path.write_bytes(b"data")
            self.assertEqual(update_cache.inventory(root)["count"], 2)
            with try_file_lock(str(directory / "download.lock")) as acquired:
                self.assertTrue(acquired)
                with self.assertRaises(RuntimeError):
                    update_cache.clean(root)
            self.assertEqual(update_cache.clean(root), 2)
            self.assertTrue(other.is_file())
            self.assertEqual(update_cache.inventory(root)["count"], 0)


    def info(self):
        return {'version':'9.0.1','sha256':hashlib.sha256(b'abc').hexdigest(),'tamano':3,
                'instalador':'https://github.com/ganxxhy/class-transcripter/releases/download/v9.0.1/Estudio-9.0.1-instalador.exe'}

    def test_stages_without_install_and_reuses_verified_file(self):
        with tempfile.TemporaryDirectory() as root, patch.object(actualizacion,'launch_windows_installer') as install:
            info=self.info(); opener=Mock(return_value=io.BytesIO(b'abc')); progress=[]
            path=update_cache.stage(root,info,actualizacion._verificar_descarga,lambda done,total:progress.append((done,total)),opener=opener)
            self.assertEqual(path.read_bytes(),b'abc'); self.assertEqual(progress[-1],(3,3))
            self.assertEqual(path,update_cache.stage(root,info,actualizacion._verificar_descarga,opener=opener))
            opener.assert_called_once(); install.assert_not_called()

    def test_invalid_or_cancelled_download_never_publishes(self):
        with tempfile.TemporaryDirectory() as root:
            info=self.info()
            for payload in (b'bad',b'ab',b'abcd'):
                with self.assertRaises(RuntimeError): update_cache.stage(root,info,actualizacion._verificar_descarga,opener=lambda *a,**k:io.BytesIO(payload))
                self.assertFalse(update_cache.cache_path(root,info).exists())
                self.assertFalse(list((Path(root)/'updates').glob('*.part')))
            with self.assertRaises(RuntimeError): update_cache.stage(root,info,actualizacion._verificar_descarga,cancelled=lambda:True,opener=Mock())
            bad={**info,'sha256':''}
            with self.assertRaises(ValueError): update_cache.stage(root,bad,actualizacion._verificar_descarga)

    def test_install_reuses_verified_cache_only_after_confirmation(self):
        with tempfile.TemporaryDirectory() as root, patch.object(actualizacion.config,'RUTA_DATOS',root), patch.object(actualizacion,'ES_LINUX',False), patch.object(actualizacion,'launch_windows_installer') as launch, patch.object(actualizacion,'check_installer_start'), patch.object(update_cache.urllib.request,'urlopen',return_value=io.BytesIO(b'abc')) as download:
            info=self.info(); update_cache.stage(root,info,actualizacion._verificar_descarga)
            launch.assert_not_called()
            job=actualizacion.UpdateJob(info,'aviso'); job._descargar_e_instalar()
            self.assertEqual(job.progreso()['estado'],'listo'); download.assert_called_once(); launch.assert_called_once()


class WizardSourceTests(unittest.TestCase):
    def test_setup_uses_qml_and_no_dialog_lifecycle_override(self):
        import ast, re
        root = ROOT / 'src/estudio' / 'presentation/desktop'
        source = (root / 'setup_wizard.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        controller = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'SetupController')
        methods = {n.name for n in controller.body if isinstance(n, ast.FunctionDef)}
        self.assertNotIn('done', methods)
        self.assertNotIn('QDialog', source)
        qml = (root / 'Setup.qml').read_text(encoding='utf-8')
        steps = "\n".join(path.read_text(encoding='utf-8') for path in (root / 'setup_pages').glob('*.qml'))
        widgets = "\n".join(path.read_text(encoding='utf-8') for path in (root / 'setup_widgets').glob('*.qml'))
        for name in set(re.findall(r"\b(?:setup|setupBackend)\.([A-Za-z_]\w*)\s*\(", qml + steps + widgets)):
            self.assertIn(name, methods)
        self.assertIn('event.accepted = setup.cancel()', qml)
        self.assertIn('exitConfirm.open()', qml)
        self.assertIn('model: 7', steps)
        self.assertIn('QtQuick', qml)
        self.assertNotIn('QtWebEngine', qml)


    def test_setup_applies_shared_card_design_and_initial_loading_placeholders(self):
        root=ROOT/'src/estudio' / 'presentation/desktop'
        qml=(root/'Setup.qml').read_text(encoding='utf-8')
        steps = '\n'.join(path.read_text(encoding='utf-8') for path in (root / 'setup_pages').glob('*.qml'))
        widgets = '\n'.join(path.read_text(encoding='utf-8') for path in (root / 'setup_widgets').glob('*.qml'))
        for name in ('setupMicSkeleton','setupHardwareSkeleton','setupChatModelsSkeleton','setupExitConfirm'):
            self.assertIn(f'objectName: "{name}"', qml + steps)
        self.assertIn('win.theme.cardOpacity',qml)
        self.assertIn('spacing: stepRoot.windowContext.cardSpacing', steps)
        self.assertIn('blurMax: 28; blur: .82',qml)
        self.assertIn('layer.smooth: true',qml)
        self.assertIn('card.themeWindow.effectiveCardOpacity', widgets)
        self.assertIn('cardPreview.previewSpacing',qml)
        self.assertIn('stepRoot.setupBackend.chooseModelLocation(false)', steps)
        self.assertIn('preference: "mcpEnabled"', steps)
        self.assertIn('border.width: exitButton.visualFocus ? 2 : 0',qml)
        self.assertNotIn('Sin proveedor local / panel externo de Claude', qml + steps)

    def test_setup_shadow_assets_fade_to_transparent_edges(self):
        from PIL import Image
        assets = ROOT / 'src/estudio' / 'presentation/desktop' / 'assets'
        for theme in ('light', 'dark'):
            with Image.open(assets / f'setup-shadow-{theme}.png') as image:
                self.assertEqual(image.size, (192, 192))
                alpha = image.getchannel('A')
                # Unlike the smaller card asset, this shadow is solid behind
                # the panel and transparent at each outer edge.
                self.assertGreater(alpha.getpixel((96, 96)), 0)
                self.assertGreater(alpha.getpixel((96, 165)), alpha.getpixel((96, 185)))
                for box in ((0, 0, 192, 1), (0, 191, 192, 192), (0, 0, 1, 192), (191, 0, 192, 192)):
                    self.assertIsNone(alpha.crop(box).getbbox())

    def test_preview_and_sidebar_share_the_same_component(self):
        qt = ROOT / 'src/estudio' / 'presentation/desktop'
        self.assertIn('ActivityPanel {', (qt / 'Main.qml').read_text(encoding='utf-8'))
        setup = (qt / 'setup_pages/AppearancePage.qml').read_text(encoding='utf-8')
        self.assertIn('ActivityPanel {', setup)
        self.assertIn('preview: true', setup)
        panel = (qt / 'ActivityPanel.qml').read_text(encoding='utf-8')
        self.assertNotIn('backend.', panel)
        self.assertNotIn('setup.', panel)


@unittest.skipUnless(importlib.util.find_spec('PySide6'),'PySide6 is not installed')
class WizardSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        os.environ.setdefault('QT_QUICK_BACKEND', 'software')
        from PySide6.QtQuickControls2 import QQuickStyle
        from PySide6.QtWidgets import QApplication

        # Match the production launcher before either test loads Qt Quick
        # Controls. The style cannot be changed after the first QML import.
        QQuickStyle.setStyle('Basic')
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def assert_visible_navigation(self, window):
        """The layout must reserve space for both panes, not just load QML."""
        from PySide6.QtCore import QPointF
        from PySide6.QtQuick import QQuickItem
        navigation = window.findChild(QQuickItem, 'setupNavigation')
        panel = window.findChild(QQuickItem, 'setupPanel')
        scroll = window.findChild(QQuickItem, 'setupScroll')
        page = window.findChild(QQuickItem, 'setupPage')
        button = window.findChild(QQuickItem, 'setupNext')
        for item in (navigation, panel, scroll, page, button):
            self.assertIsNotNone(item)
            self.assertTrue(item.isVisible(), item.objectName())
            self.assertGreater(item.width(), 0, item.objectName())
            self.assertGreater(item.height(), 0, item.objectName())
        self.assertLessEqual(navigation.width(), 260)
        self.assertGreater(panel.width(), window.width() * 0.55)
        self.assertGreater(scroll.width(), 450)
        self.assertGreater(page.width(), 390)
        self.assertGreater(button.width(), 60)
        self.assertGreaterEqual(button.height(), 30)
        panel_start = panel.mapToScene(QPointF(0, 0))
        panel_end = panel.mapToScene(QPointF(panel.width(), panel.height()))
        start = button.mapToScene(QPointF(0, 0))
        end = button.mapToScene(QPointF(button.width(), button.height()))
        self.assertGreaterEqual(start.x(), panel_start.x())
        self.assertGreaterEqual(start.y(), panel_start.y())
        self.assertLessEqual(end.x(), min(window.width(), panel_end.x()) + 1)
        self.assertLessEqual(end.y(), min(window.height(), panel_end.y()) + 1)
        return button

    def click_next(self, window):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtTest import QTest
        button = self.assert_visible_navigation(window)
        self.assertTrue(button.isEnabled())
        center = button.mapToScene(QPointF(button.width()/2, button.height()/2)).toPoint()
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)
        QTest.qWait(50)

    def test_wizard_loads_every_page_and_finishes_after_hardware_detection(self):
        from PySide6.QtCore import QObject
        from PySide6.QtTest import QTest
        from estudio.presentation.desktop.setup_wizard import SetupController, create_setup_window
        from shiboken6 import delete
        with tempfile.TemporaryDirectory() as root:
            fake = SetupTests().fake_config(root)
            reg = SimpleNamespace(supported=True,enabled=lambda:False,set=Mock())
            wizard = SetupController(fake,reg,object())
            engine = None
            try:
                engine,window,warnings = create_setup_window(wizard)
                self.assertEqual(len(wizard.state['steps']),9)
                self.assertFalse(wizard.state['autoSummaries'])
                self.assertTrue(wizard.state['login'])
                self.assertTrue(wizard.state['desktop']['downloadUpdates'])
                self.assertFalse(wizard.state['autoListen'])
                wizard.show_step(0); QTest.qWait(20)
                self.assertFalse(window.property('darkTheme'))
                self.assertEqual(wizard.sky['phase'], 'Mañana temprana')
                self.assert_visible_navigation(window)
                window.resize(850, 610); QTest.qWait(80)
                self.click_next(window)
                self.assertEqual(wizard.state['step'], 1)
                self.assertEqual(wizard.sky['phase'], 'Mañana')
                window.resize(1080, 740); QTest.qWait(50)
                wizard.skip(); QTest.qWait(20)
                self.assertEqual(wizard.sky['phase'], 'Media mañana')
                wizard.advance(-1); QTest.qWait(20)
                self.assertEqual(wizard.sky['phase'], 'Mañana')
                transition = window.findChild(QObject, 'themeTransition')
                self.assertIsNotNone(transition)
                wizard.show_step(8)
                self.assertTrue(transition.property('transitioning'), 'solar palette should start the fade')
                self.assertFalse(window.property('darkTheme'), 'keep the original palette while capturing the previous frame')
                # Observe an actual intermediate opacity, not just the end state.
                for _ in range(60):
                    QTest.qWait(20)
                    if 0 < transition.property('previousOpacity') < 0.99:
                        break
                self.assertGreater(transition.property('previousOpacity'), 0)
                self.assertLess(transition.property('previousOpacity'), 0.99)
                self.assertTrue(window.property('darkTheme'))
                QTest.qWait(1100)
                self.assertFalse(transition.property('transitioning'))
                self.assertEqual(transition.property('previousOpacity'), 0)
                self.assertTrue(window.property('darkTheme'))
                self.assertEqual(wizard.sky['phase'], 'Noche')
                wizard.setValue('skyMotion', False)
                wizard.setValue('theme', 'light')
                self.assertFalse(window.property('darkTheme'))
                self.assertFalse(transition.property('transitioning'))
                self.assertEqual(transition.property('previousOpacity'), 0)
                wizard.setValue('skyMotion', True)
                wizard.setValue('theme','light'); wizard.setValue('accent','jornada')
                for step in (0,6,8):
                    wizard.show_step(step); QTest.qWait(1100)
                    self.assertFalse(window.property('darkTheme'))
                    self.assertEqual(wizard.appearance['accent'], '#2563EB')
                wizard.setValue('theme','sky'); wizard.setValue('accent','solar'); QTest.qWait(1100)
                self.assertTrue(window.property('darkTheme'))
                for theme in ('light','dark'):
                    wizard.setValue('theme',theme); QTest.qWait(1100)
                    self.assertEqual(window.property('darkTheme'),theme=='dark')
                    for width, height in ((1080, 740), (850, 610)):
                        window.resize(width, height); QTest.qWait(40)
                        for step in range(9):
                            wizard.show_step(step); QTest.qWait(40)
                            self.assert_visible_navigation(window)
                            step_names = ('Welcome', 'Profile', 'Schedule', 'Microphone',
                                          'Transcription', 'Provider', 'Appearance', 'System', 'Finish')
                            page = window.findChild(QObject, 'setupStep' + step_names[step])
                            self.assertIsNotNone(page, step_names[step])
                wizard.show_step(3); QTest.qWait(30)
                switch=window.findChild(QObject,'setupAutoListen')
                self.assertIsNotNone(switch)
                self.assertFalse(switch.property('enabled'))
                wizard.setValue('autoListen',True)
                self.assertFalse(wizard.state['autoListen'])
                self.assertTrue(wizard.saveSubject('','Math','#2563EB'))
                self.assertTrue(wizard.saveSlot(-1,'lunes','09:00','10:00',wizard.state['subjects'][0]['id'],''))
                QTest.qWait(30); self.assertTrue(switch.property('enabled'))
                wizard.setValue('autoListen',True)
                self.assertTrue(wizard.state['autoListen'])
                wizard.show_step(4)
                values=[]
                wizard.work(lambda:['intel'],lambda vendors:values.extend(vendors))
                for _ in range(40):
                    QTest.qWait(25)
                    if wizard.future is None: break
                self.assertEqual(values,['intel'])
                wizard.show_step(8); QTest.qWait(50)
                finished=[]; wizard.finished.connect(finished.append)
                self.click_next(window)
                self.assertEqual(finished,[True])
                fake.guardar.assert_called_once(); reg.set.assert_called_once_with(True)
                self.assertFalse(warnings,'\n'.join(warnings))
            finally:
                wizard.shutdown()
                if engine is not None: delete(engine)

    def test_external_scrollbar_schedule_import_and_activity_preview(self):
        import json
        from PySide6.QtCore import QObject, QPointF, QMetaObject, Qt
        from PySide6.QtQuick import QQuickItem
        from PySide6.QtTest import QTest
        from estudio.presentation.desktop.setup_wizard import SetupController, create_setup_window
        from shiboken6 import delete

        with tempfile.TemporaryDirectory() as root:
            fake = SetupTests().fake_config(root)
            reg = SimpleNamespace(supported=True, enabled=lambda: False, set=Mock())
            wizard = SetupController(fake, reg, object())
            engine = None
            try:
                engine, window, warnings = create_setup_window(wizard)
                window.resize(850, 610)
                wizard.show_step(2); QTest.qWait(80)
                scroll = window.findChild(QQuickItem, 'setupScroll')
                bar = window.findChild(QQuickItem, 'setupExternalScrollBar')
                panel = window.findChild(QQuickItem, 'setupPanel')
                self.assertIsNotNone(bar)
                self.assertEqual(bar.parentItem(), panel.parentItem())
                hint = window.findChild(QQuickItem, 'setupExitHint')
                exit_button = window.findChild(QQuickItem, 'setupExit')
                self.assertIsNotNone(hint)
                self.assertIsNotNone(exit_button)
                # Verify the right margin after resizing in either direction.
                for width, height in ((850, 610), (1080, 740), (850, 610)):
                    window.resize(width, height); QTest.qWait(60)
                    self.assertTrue(bar.isVisible())
                    thumb = bar.findChild(QQuickItem, 'setupScrollThumb')
                    track = bar.findChild(QQuickItem, 'setupScrollTrack')
                    self.assertIsNotNone(thumb)
                    self.assertIsNotNone(track)
                    self.assertAlmostEqual(thumb.width(), 9, delta=.5)
                    self.assertAlmostEqual(track.width(), 10, delta=.5)
                    expected_opacity = 1 if any(bar.property(k) for k in ("pressed", "hovered", "active")) else .78
                    self.assertAlmostEqual(thumb.opacity(), expected_opacity)
                    self.assertAlmostEqual(thumb.mapToScene(QPointF(thumb.width()/2, 0)).x(),
                                           track.mapToScene(QPointF(track.width()/2, 0)).x(), delta=1)
                    panel_right = panel.mapToScene(QPointF(panel.width(), 0)).x()
                    bar_left = bar.mapToScene(QPointF(0, 0)).x()
                    bar_right = bar.mapToScene(QPointF(bar.width(), 0)).x()
                    self.assertGreater(bar_left, panel_right)
                    self.assertAlmostEqual(bar_left - panel_right, window.width() - bar_right, delta=0.5)
                    self.assertGreaterEqual(panel.mapToScene(QPointF(0, 0)).x() -
                                            hint.mapToScene(QPointF(hint.width(), 0)).x(), 24.0)
                    self.assertGreaterEqual(panel.mapToScene(QPointF(0, 0)).x() -
                                            exit_button.mapToScene(QPointF(exit_button.width(), 0)).x(), 24.0)
                    self.assertGreaterEqual(hint.height(), hint.property('contentHeight'))
                    self.assertGreaterEqual(exit_button.mapToScene(QPointF(0, 0)).y() -
                                            hint.mapToScene(QPointF(0, hint.height())).y(), 11.0)
                    self.assertLessEqual(exit_button.mapToScene(QPointF(0, exit_button.height())).y(), window.height())
                    self.assertAlmostEqual(bar.mapToScene(QPointF(0, 0)).y() -
                                           scroll.mapToScene(QPointF(0, 0)).y(), 6.0, delta=0.5)
                    self.assertAlmostEqual(scroll.mapToScene(QPointF(0, scroll.height())).y() -
                                           bar.mapToScene(QPointF(0, bar.height())).y(), 6.0, delta=0.5)
                # Check that the exit button remains elevated in every sky phase.
                shadow = window.findChild(QQuickItem, 'setupExitShadow')
                self.assertIsNotNone(shadow)
                for step in (0, 2, 4, 6, 8):
                    wizard.show_step(step); QTest.qWait(1100)
                    self.assertTrue(shadow.isVisible())
                    self.assertGreater(shadow.opacity(), 0)
                    bg = exit_button.property('background')
                    fill = bg.property('color').name()
                    self.assertGreaterEqual(appearance.contrast(fill, wizard.appearance['ink']), 4.5)
                    self.assertGreaterEqual(panel.mapToScene(QPointF(0, 0)).x() -
                                            hint.mapToScene(QPointF(hint.width(), 0)).x(), 24.0)
                wizard.show_step(2); QTest.qWait(60)
                # The attached bar remains synchronized with the Flickable.
                end = scroll.property('contentHeight') - scroll.height()
                scroll.setProperty('contentY', end / 2); QTest.qWait(30)
                self.assertGreater(bar.property('position'), 0)
                bar.setProperty('position', 0.0); QTest.qWait(30)
                self.assertAlmostEqual(scroll.property('contentY'), 0.0, delta=2.0)

                from PySide6.QtCore import QPoint, QCoreApplication
                from PySide6.QtGui import QWheelEvent
                point = scroll.mapToScene(QPointF(7, 80))
                for angle, expected in ((-120, min(90, end)), (120, 0)):
                    event = QWheelEvent(point, QPointF(window.mapToGlobal(point.toPoint())), QPoint(), QPoint(0, angle), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
                    QCoreApplication.sendEvent(window, event)
                    QTest.qWait(120)
                    self.assertAlmostEqual(scroll.property('contentY'), expected, delta=2)

                def click(name):
                    item = window.findChild(QQuickItem, name)
                    self.assertIsNotNone(item, name)
                    self.assertTrue(item.isVisible(), name)
                    point = item.mapToScene(QPointF(item.width()/2, item.height()/2)).toPoint()
                    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
                    QTest.qWait(40)

                click('setupCopySchedulePrompt')
                self.assertEqual(self.app.clipboard().text(), wizard.schedulePrompt)
                for name in ('setupOpenChatGPT', 'setupOpenClaude', 'setupImportScheduleFile'):
                    self.assertTrue(window.findChild(QQuickItem, name).isVisible())
                click('setupViewSchedulePrompt')
                prompt_dialog = window.findChild(QObject, 'setupSchedulePromptDialog')
                self.assertTrue(prompt_dialog.property('opened'))
                prompt_text = window.findChild(QQuickItem, 'setupSchedulePromptText')
                self.assertEqual(prompt_text.property('text'), wizard.schedulePrompt)
                self.assertTrue(prompt_text.property('readOnly'))
                QMetaObject.invokeMethod(prompt_dialog, 'close'); QTest.qWait(40)
                click('setupPasteSchedule')
                import_dialog = window.findChild(QObject, 'setupImportScheduleDialog')
                self.assertTrue(import_dialog.property('opened'))
                raw = json.dumps({'asignaturas': [{'id': 'math', 'nombre': 'Math'}],
                                  'horario': [{'dia': 'lunes', 'inicio': '09:00', 'fin': '10:00', 'asignatura': 'math'}]})
                window.findChild(QQuickItem, 'setupImportScheduleText').setProperty('text', raw)
                QTest.qWait(20)
                click('setupConfirmScheduleImport')
                self.assertFalse(import_dialog.property('opened'))
                self.assertEqual(len(wizard.state['subjects']), 1)
                self.assertEqual(len(wizard.state['schedule']), 1)
                self.assertTrue(wizard.importSchedule(raw))
                self.assertEqual(len(wizard.state['schedule']), 1)

                wizard.show_step(6); QTest.qWait(60)
                real_weather = window.findChild(QQuickItem, 'weatherRealOption')
                self.assertIsNotNone(real_weather)
                self.assertFalse(real_weather.property('enabled'))
                self.assertIn('En desarrollo', real_weather.property('text'))
                advanced = window.findChild(QQuickItem, 'skyAdvancedOptions')
                prefs = window.findChild(QQuickItem, 'setupSkyPreferences')
                self.assertIsNotNone(advanced)
                self.assertFalse(advanced.isVisible())
                self.assertFalse(real_weather.isVisible())
                section = window.findChild(QQuickItem, 'skyAdvancedSection')
                arrow = window.findChild(QQuickItem, 'skyAdvancedChevron')
                self.assertIsNotNone(section)
                self.assertIsNotNone(arrow)
                collapsed_height = section.height()
                self.assertEqual(arrow.property('rotation'), 0.0)
                self.assertTrue(prefs.setProperty('advancedOpen', True))
                QTest.qWait(30)
                self.assertTrue(advanced.isVisible())
                self.assertTrue(real_weather.isVisible())
                self.assertGreater(section.height(), collapsed_height)
                self.assertEqual(arrow.property('rotation'), 180.0)
                self.assertGreater(section.mapToScene(QPointF(0, section.height())).y(),
                                   advanced.mapToScene(QPointF(0, advanced.height())).y())
                picker = window.findChild(QQuickItem, 'weatherPreviewPicker')
                self.assertGreaterEqual(picker.mapToScene(QPointF(0, 0)).y(),
                                        section.mapToScene(QPointF(0, section.height())).y())
                self.assertFalse(real_weather.property('enabled'))
                # Preview and real cards update with the same draft, without
                # saving a draft to disk on every mouse move.
                appearance_card = window.findChild(QQuickItem, 'setupAppearanceCard')
                preview_row = window.findChild(QQuickItem, 'appearancePreviewCards')
                self.assertIsNotNone(appearance_card)
                self.assertIsNotNone(preview_row)
                for alpha, gap in ((75, 12), (100, 32)):
                    prefs.setProperty('draftOpacity', alpha)
                    prefs.setProperty('draftSpacing', gap)
                    QTest.qWait(30)
                    self.assertAlmostEqual(appearance_card.property('color').alphaF(), alpha/100, delta=.01)
                    self.assertEqual(preview_row.property('spacing'), gap)
                    self.assertEqual(window.property('cardSpacing'), gap)
                wizard.setValue('cardOpacity', 75); wizard.setValue('cardSpacing', 24)
                QTest.qWait(40)
                self.assertEqual(wizard.state['cardOpacity'], 75)
                self.assertEqual(wizard.state['cardSpacing'], 24)
                self.assertEqual(prefs.property('draftOpacity'), 75)
                self.assertEqual(prefs.property('draftSpacing'), 24)
                self.assertAlmostEqual(appearance_card.property('color').alphaF(), .75, delta=.01)
                wizard.setValue('reset', True); QTest.qWait(40)
                self.assertEqual(prefs.property('draftOpacity'), 87)
                self.assertEqual(prefs.property('draftSpacing'), 20)
                prefs.setProperty('advancedOpen', False)
                QTest.qWait(30)
                self.assertFalse(advanced.isVisible())
                self.assertTrue(window.findChild(QQuickItem, 'weatherPreviewPicker').isVisible())
                wizard.setValue('weatherMode', 'clear'); QTest.qWait(40)
                self.assertEqual(wizard.state['weatherMode'], 'clear')
                self.assertEqual(wizard.sky['weather']['condition'], 'clear')
                wizard.setValue('weatherMode', 'procedural'); QTest.qWait(40)
                wizard.setValue('skyMotion', False); QTest.qWait(40)
                sky_scene = window.findChild(QQuickItem, 'setupSkyScene')
                self.assertFalse(sky_scene.property('moving'))
                wizard.setValue('skyMotion', True); QTest.qWait(40)
                # Every example updates the real setup background, not just the
                # small sample. It must remain transient and independent of prefs.
                picker = window.findChild(QQuickItem, 'weatherPreviewPicker')
                demo = window.findChild(QQuickItem, 'weatherDemoSky')
                self.assertIsNotNone(picker)
                self.assertIsNotNone(demo)
                original_weather = wizard.state['weatherMode']
                def condition(item):
                    value = item.property('atmospheric')
                    return (value.toVariant() if hasattr(value, 'toVariant') else value)['condition']
                for index, expected in enumerate(('clear', 'partly_cloudy', 'overcast', 'rain', 'storm', 'snow', 'fog'), 1):
                    picker.setProperty('currentIndex', index); QTest.qWait(30)
                    self.assertEqual(condition(sky_scene), expected)
                    self.assertEqual(condition(demo), expected)
                    self.assertEqual(wizard.state['weatherMode'], original_weather)
                wizard.show_step(7); QTest.qWait(60)
                self.assertEqual(condition(sky_scene), wizard.sky['weather']['condition'])
                wizard.show_step(6); QTest.qWait(60)
                self.assertEqual(window.findChild(QQuickItem, 'weatherPreviewPicker').property('currentIndex'), 0)
                preview = window.findChild(QQuickItem, 'setupActivityPreview')
                self.assertIsNotNone(preview)
                self.assertTrue(preview.property('preview'))
                wizard.setValue('panel', 'quick'); QTest.qWait(40)
                secondary = preview.findChild(QQuickItem, 'statusSecondaryAction')
                details = preview.findChild(QQuickItem, 'statusNextClass')
                self.assertTrue(secondary.isVisible()); self.assertTrue(details.isVisible())
                quick_height = preview.implicitHeight()
                wizard.setValue('panel', 'compact'); QTest.qWait(40)
                self.assertFalse(secondary.isVisible()); self.assertFalse(details.isVisible())
                self.assertLess(preview.implicitHeight(), quick_height)
                wizard.setValue('theme', 'dark'); QTest.qWait(1100)
                self.assertEqual(preview.property('color').name().lower(), wizard.appearance['surface'].lower())
                wizard.setValue('theme', 'light'); QTest.qWait(1100)
                self.assertEqual(preview.property('color').name().lower(), wizard.appearance['surface'].lower())
                self.assertIsNone(wizard.stream)
                fake.guardar.assert_not_called()
                self.assertFalse(warnings, '\n'.join(warnings))
            finally:
                wizard.shutdown()
                if engine is not None:
                    delete(engine)

    def test_native_close_after_worker_saves_draft_without_committing(self):
        from PySide6.QtTest import QTest
        from estudio.presentation.desktop.setup_wizard import SetupController,create_setup_window
        from shiboken6 import delete
        with tempfile.TemporaryDirectory() as root:
            fake=SetupTests().fake_config(root)
            reg=SimpleNamespace(supported=True,enabled=lambda:False,set=Mock())
            wizard=SetupController(fake,reg,object()); engine=None
            try:
                engine,window,warnings=create_setup_window(wizard)
                wizard.setValue('name','Test')
                wizard.show_step(4)
                wizard.work(lambda:['amd'],lambda vendors: setattr(wizard,'vendors',vendors))
                for _ in range(40):
                    QTest.qWait(25)
                    if wizard.future is None: break
                self.assertEqual(wizard.vendors,['amd'])
                finished=[]; wizard.finished.connect(finished.append)
                from PySide6.QtCore import QObject, QMetaObject
                self.assertFalse(window.close())
                QTest.qWait(50)
                self.assertEqual(finished,[])
                dialog=window.findChild(QObject,'setupExitConfirm')
                self.assertTrue(dialog.property('visible'))
                QMetaObject.invokeMethod(dialog,'reject'); QTest.qWait(30)
                self.assertEqual(finished,[])
                self.assertFalse(window.close())
                QTest.qWait(30)
                QMetaObject.invokeMethod(dialog,'accept'); QTest.qWait(50)
                self.assertEqual(finished,[False])
                fake.guardar.assert_not_called(); reg.set.assert_not_called()
                cfg,login,step=setup_state.load_draft(fake,reg)
                self.assertEqual((cfg['perfil']['nombre'],step),('Test',4))
                self.assertFalse(warnings,'\n'.join(warnings))
            finally:
                wizard.shutdown()
                if engine is not None: delete(engine)


if __name__=='__main__': unittest.main(verbosity=2)
