"""Official desktop routing, installation resources and retired interfaces."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'agente'))
import app
from desktop_qt.launch import requested_page
from desktop_qt import desktop_integration


class NativeEntryTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(requested_page([]), 'Inicio')
        self.assertEqual(requested_page(['--hub']), 'Clases')
        self.assertEqual(requested_page(['--panel', 'calendario']), 'Horario')
        self.assertEqual(requested_page(['--asistente', '--editar-horario']), 'Horario')
        self.assertEqual(requested_page(['--asistente', '--resumenes']), 'ai')
        self.assertEqual(requested_page(['--asistente']), 'profile')

    def test_isolated_data_before_config_import(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ):
            target = Path(tmp) / 'data with spaces'
            app.configure_data_dir(['--data-dir', str(target)])
            self.assertTrue(target.is_dir())
            configured = Path(os.environ['AGENTE_CLASES_DATOS'])
            self.assertTrue(configured.is_dir())
            # Windows may expand an 8.3 temporary-directory alias to its long name.
            self.assertTrue(configured.samefile(target))

    def test_official_entry_uses_existing_autostart(self):
        with tempfile.TemporaryDirectory() as tmp:
            registration = desktop_integration.LoginRegistration(ROOT / 'agente' / 'app.py', platform='linux', config_home=tmp)
            self.assertEqual(registration.path.name, 'estudio.desktop')
            registration.path.parent.mkdir(parents=True)
            registration.path.write_text('[Desktop Entry]\nExec=old-estudio --inicio\n', encoding='utf-8')
            self.assertTrue(registration.enabled())
            registration.set(True)
            self.assertIn('--desktop-autostart', registration.path.read_text(encoding='utf-8'))
            registration.set(False)
            self.assertFalse(registration.enabled())
            self.assertEqual(desktop_integration.LoginRegistration(ROOT / 'agente' / 'app.py', platform='win32').name, 'AgenteClases')

    def test_packaging_contract(self):
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        for path in ('agente/desktop_qt/Main.qml', 'agente/desktop_qt/Setup.qml', 'agente/desktop_qt/ActivityPanel.qml', 'agente/desktop_qt/SkyScene.qml', 'agente/desktop_qt/SkyPreferences.qml', 'agente/desktop_qt/Chevron.qml', 'agente/desktop_qt/icons', 'agente/desktop_qt/assets', 'agente/fonts'):
            self.assertEqual(workflow.count(path), 2)
        self.assertEqual(workflow.count('--smoke-qt'), 3)
        self.assertIn('Build optional Vulkan worker (Windows)', workflow)
        self.assertIn('Build optional Vulkan worker (Linux)', workflow)
        self.assertIn('Installed Vulkan worker failed to launch', workflow)
        self.assertIn('Test Vulkan worker inside AppImage', workflow)
        self.assertNotIn('pywebview', workflow)
        self.assertNotIn('recortar.sh', workflow)
        for obsolete in ('asistente', 'ventana_web.py', 'recording_bridge.py', 'recording_session.py', 'recording_window.py', 'qt_app.py'):
            self.assertFalse((ROOT / 'agente' / obsolete).exists(), obsolete)


if __name__ == '__main__':
    unittest.main(verbosity=2)
