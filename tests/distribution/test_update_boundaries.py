"""Update presentation injection and operating system adapter contracts."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch, call

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio.infrastructure.system import updates
from estudio import app
from estudio.infrastructure.system import login_registration


class UpdateBoundaryTests(unittest.TestCase):
    def test_infrastructure_imports_without_desktop(self):
        code = ('import sys; from estudio.infrastructure.system import updates as actualizacion, linux_desktop; '
                'from estudio.infrastructure.system import login_registration, update_cache; '
                'assert not any(n.startswith(("estudio.presentation.desktop", "PySide6")) for n in sys.modules)')
        with tempfile.TemporaryDirectory() as root:
            subprocess.run([sys.executable, '-c', code], cwd=root, env={**os.environ,
                           'PYTHONPATH': str(ROOT / 'src'), 'AGENTE_CLASES_DATOS': root},
                           check=True, timeout=30)

    def test_notice_guards_and_injected_presentation(self):
        info = {'version': '2.0.0', 'instalador': 'https://example.invalid/installer.exe'}
        window = Mock(return_value=True)
        with patch.object(updates, 'VERSION', '1.0.0'), patch.object(updates, 'buscar', return_value=info) as lookup, \
                patch.object(updates, 'revisar_panel') as panel, patch.object(updates, 'es_mas_nueva', return_value=True), \
                patch.object(updates, '_ajuste', return_value=info['version']), patch.object(updates, '_abrir_en_el_navegador') as browser:
            self.assertFalse(updates.comprobar_y_avisar(show_window=window))
            window.assert_not_called()
            self.assertTrue(updates.comprobar_y_avisar(forzar=True, show_window=window))
            window.assert_called_once_with(info, 'aviso')
            lookup.assert_called_with(forzar=True)
            panel.assert_called_with(info)
            browser.assert_not_called()
            window.return_value = False
            self.assertFalse(updates.comprobar_y_avisar(forzar=True, show_window=window))
            browser.assert_called_once_with(info)
        for version in ('0.0.0-dev', '0.0.123', '1.5.0.dev0', '1.5.0.dev123', '1.5.0a1', '1.5.0b1', '1.5.0rc1'):
            with self.subTest(version=version), patch.object(updates, 'VERSION', version), \
                    patch.object(updates, 'buscar') as lookup, patch.object(updates, '_ajuste') as setting:
                self.assertFalse(updates.comprobar_y_avisar(forzar=True, show_window=window))
                updates.novedades_si_toca(show_window=window)
                lookup.assert_not_called()
                setting.assert_not_called()

    def test_release_notes_only_once_and_not_on_first_install(self):
        info = {'version': '2.0.0', 'notas': 'Release notes'}
        window = Mock()
        for previous, expected in ((None, False), ('2.0.0', False), ('1.0.0', True)):
            with self.subTest(previous=previous), patch.object(updates, 'VERSION', '2.0.0'), \
                    patch.object(updates, '_ajuste', return_value=previous) as setting, \
                    patch.object(updates, 'notas_de', return_value=info) as notes:
                window.reset_mock()
                updates.novedades_si_toca(show_window=window)
                self.assertEqual(window.call_count, int(expected))
                self.assertEqual(notes.call_count, int(expected))
                if previous == '2.0.0':
                    setting.assert_called_once_with('ultima_version_vista')
                else:
                    self.assertEqual(setting.call_args_list, [call('ultima_version_vista'), call('ultima_version_vista', '2.0.0')])
                if expected:
                    window.assert_called_once_with(info, 'novedades')

    def test_entry_point_injects_dialog_and_reopens_only_when_needed(self):
        from estudio.presentation.desktop import update_dialog
        with patch.object(app, 'prepare_environment'), patch.object(update_dialog, 'show_update') as window, \
                patch.object(updates, 'novedades_si_toca') as notes, patch.object(updates, 'comprobar_y_avisar', return_value=False) as notice, \
                patch.object(update_dialog, 'launch_app') as reopen:
            app.main(['--al-arrancar', '--forzar', '--reopen-after-update'])
            notes.assert_called_once_with(show_window=window)
            notice.assert_called_once_with(forzar=True, show_window=window)
            reopen.assert_called_once_with()
            notice.return_value = True
            app.main(['--buscar-actualizacion', '--reopen-after-update'])
            notice.assert_called_with(forzar=False, show_window=window)
            self.assertEqual(reopen.call_count, 1)

    def test_login_registration_compatibility_and_safe_isolation(self):
        from estudio.presentation.desktop import desktop_integration
        self.assertIs(desktop_integration.LoginRegistration, login_registration.LoginRegistration)
        self.assertIs(desktop_integration.cleanup_test_startups, login_registration.cleanup_test_startups)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            regular = login_registration.LoginRegistration(ROOT / 'src/estudio/__main__.py', platform='linux', config_home=root)
            isolated = login_registration.LoginRegistration(ROOT / 'src/estudio/__main__.py', root / 'profile', platform='linux', config_home=root, allow_isolated=True)
            regular.set(True)
            isolated.set(True)
            self.assertTrue(regular.enabled() and isolated.enabled())
            self.assertEqual(login_registration.cleanup_test_startups(platform='linux', config_home=root), [isolated.name])
            self.assertTrue(regular.enabled())
            self.assertFalse(isolated.enabled())

    def test_linux_hidden_imports_use_canonical_package(self):
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        for module in ('integrations.mcp.server', 'infrastructure.system.linux_desktop', 'comprobar'):
            self.assertIn(f'--hidden-import estudio.{module}\n', workflow)
            self.assertNotIn(f'--hidden-import {module}\n', workflow)


if __name__ == '__main__':
    unittest.main(verbosity=2)
