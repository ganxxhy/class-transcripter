"""Temporary profile lifecycle and headless administration."""
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio import app
from estudio.runtime_contract import SETUP_RESTART_EXIT_CODE
from estudio.infrastructure.system import temporary_profiles as profiles
from estudio.infrastructure.storage.file_lock import try_file_lock


class TemporaryProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.registry = self.temp / 'registry'
        self.enterContext(patch.object(profiles, 'registry_path', return_value=self.registry))
        self.enterContext(patch.dict(os.environ))
        for name in ('AGENTE_CLASES_DATOS', profiles.SESSION_ENV, 'ESTUDIO_WEATHER_OVERRIDE'):
            os.environ.pop(name, None)
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.err = self.enterContext(redirect_stderr(io.StringIO()))

    def run_child(self, args, code):
        with patch.object(app, 'source_command', return_value=[sys.executable, '-c', code]):
            return app.main(args)

    def test_successful_process_removes_profile_after_exit(self):
        code = "import os,pathlib; p=pathlib.Path(os.environ['AGENTE_CLASES_DATOS']); (p/'done').write_text('ok')"
        self.assertEqual(self.run_child(['--temp-dir'], code), 0)
        self.assertEqual(profiles.list_profiles(), [])
        self.assertEqual([p.name for p in self.registry.iterdir()], ['.registry.lock'])
        self.assertIn('eliminado', self.out.getvalue())
        self.assertNotIn('AGENTE_CLASES_DATOS', os.environ)

    def test_keep_and_reuse(self):
        code = "import os,pathlib; p=pathlib.Path(os.environ['AGENTE_CLASES_DATOS']); (p/'done').write_text('ok'); assert os.environ['ESTUDIO_WEATHER_OVERRIDE']=='storm'"
        self.assertEqual(self.run_child(['--temp-dir', '--keep-temp-dir', '--weather', 'storm'], code), 0)
        [(identifier, path, status)] = profiles.list_profiles()
        self.assertEqual(status, 'available')
        self.assertEqual((path/'done').read_text(), 'ok')
        self.assertEqual(app.main(['--list-temp-dirs']), 0)
        self.assertIn(identifier, self.out.getvalue())
        self.assertEqual(self.run_child(['--reuse-temp-dir', identifier], "import os,pathlib; assert (pathlib.Path(os.environ['AGENTE_CLASES_DATOS'])/'done').read_text()=='ok'"), 0)
        self.assertFalse(path.exists())

    def test_failure_retains_profile(self):
        self.assertEqual(self.run_child(['--temp-dir'], 'raise SystemExit(7)'), 7)
        [(identifier, path, _)] = profiles.list_profiles()
        self.assertTrue(path.is_dir())
        self.assertEqual(app.main(['--delete-temp-dir', identifier]), 0)
        self.assertFalse(path.exists())

    def test_delete_all_skips_active_and_unmanaged(self):
        with profiles.profile_session() as retained:
            pass
        foreign = self.registry / 'unmanaged'
        foreign.mkdir()
        with profiles.profile_session() as active:
            self.assertEqual(dict((i, status) for i, _, status in profiles.list_profiles())[active.name], 'active')
            self.assertEqual(app.main(['--delete-all-temp-dirs']), 1)
            self.assertFalse(retained.exists())
            self.assertTrue(active.exists())
            self.assertTrue(foreign.exists())
            self.assertEqual(app.main(['--delete-temp-dir', active.name]), 1)
            with self.assertRaises(RuntimeError):
                with profiles.profile_session(active.name):
                    self.fail('active profile reopened')
        self.assertEqual(app.main(['--delete-all-temp-dirs']), 0)
        self.assertTrue(foreign.exists())

    def test_recording_lock_protects_orphaned_supervisor(self):
        with profiles.profile_session() as retained:
            pass
        with try_file_lock(str(retained/'datos'/'.recording.lock')) as acquired:
            self.assertTrue(acquired)
            self.assertEqual(profiles.list_profiles()[0][2], 'active')
            self.assertEqual(app.main(['--delete-temp-dir', retained.name]), 1)
        self.assertEqual(app.main(['--delete-temp-dir', retained.name]), 0)

    def test_management_does_not_initialize_configuration(self):
        with patch.object(app, 'prepare_environment', side_effect=AssertionError('unexpected settings')):
            self.assertEqual(app.main(['--list-temp-dirs']), 0)
            self.assertEqual(app.main(['--delete-all-temp-dirs']), 0)
            self.assertEqual(app.main(['--delete-temp-dir', '../external']), 1)
        self.assertFalse(self.registry.exists())

    def test_conflicting_flags_rejected_without_creating_data(self):
        for args in (['--keep-temp-dir'], ['--temp-dir', '--data-dir', str(self.temp/'external')],
                     ['--list-temp-dirs', '--weather', 'storm'], ['--temp-dir', '--delete-all-temp-dirs'],
                     ['--temp-dir', '--buscar-actualizacion']):
            with self.subTest(args=args), self.assertRaises(SystemExit) as error:
                app.main(args)
            self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.registry.exists())
        self.assertFalse((self.temp/'external').exists())

    def test_direct_data_dir_cannot_bypass_supervisor(self):
        with profiles.profile_session() as retained:
            pass
        self.assertEqual(app.main(['--data-dir', str(retained)]), 2)
        with patch.dict(os.environ, {'AGENTE_CLASES_DATOS': str(retained)}):
            self.assertEqual(app.main([]), 2)
        self.assertTrue(retained.exists())

    def test_invalid_marker_and_link_are_not_deleted(self):
        with profiles.profile_session() as retained:
            pass
        marker = self.registry / (retained.name + '.marker')
        marker.write_text('invalid', encoding='ascii')
        self.assertEqual(profiles.list_profiles()[0][2], 'invalid')
        self.assertEqual(app.main(['--delete-temp-dir', retained.name]), 1)
        marker.write_text(profiles.MARKER, encoding='ascii')
        retained.rmdir()
        external = self.temp / 'external'
        external.mkdir()
        try:
            retained.symlink_to(external, target_is_directory=True)
        except OSError:
            self.skipTest('directory symlinks unavailable')
        self.assertEqual(app.main(['--delete-temp-dir', retained.name]), 1)
        self.assertTrue(external.is_dir())

    def test_setup_restart_stays_under_supervisor(self):
        with profiles.profile_session() as directory:
            with patch.dict(os.environ, {'AGENTE_CLASES_DATOS': str(directory), profiles.SESSION_ENV: directory.name}), \
                    patch.object(app, 'prepare_environment'), \
                    patch('estudio.presentation.desktop.launch.run', return_value=SETUP_RESTART_EXIT_CODE), \
                    patch('estudio.presentation.desktop.update_dialog.launch_app') as restart:
                self.assertEqual(app.main([]), SETUP_RESTART_EXIT_CODE)
                restart.assert_not_called()
        profiles.delete_profile(directory.name)
        code = ("import os,pathlib,sys; p=pathlib.Path(os.environ['AGENTE_CLASES_DATOS']); "
                "assert os.environ['ESTUDIO_WEATHER_OVERRIDE']=='storm'; "
                "sys.exit(0) if '--setup' in sys.argv and (p/'restarting').is_file() "
                f"else ((p/'restarting').write_text('ok'), sys.exit({SETUP_RESTART_EXIT_CODE}))")
        self.assertEqual(self.run_child(['--temp-dir', '--weather', 'storm'], code), 0)
        self.assertEqual(profiles.list_profiles(), [])

    def test_managed_pointer_is_isolated_before_desktop_import(self):
        home = self.temp / 'home'
        home.mkdir()
        original = '{"carpeta": "legacy", "extra": "preserve"}'
        pointer = home / '.agente-clases.json'
        pointer.write_text(original, encoding='utf-8')
        code = """import os, sys
from pathlib import Path
from estudio import app
from estudio.config import settings
profile = Path(os.environ['AGENTE_CLASES_DATOS'])
assert Path(settings.RUTA_PUNTERO) == profile / '.agente-clases.json'
assert 'PySide6' not in sys.modules
settings.guardar(settings.vacia())
assert Path(settings.RUTA_PUNTERO).is_file()
"""
        # Use the actual registry location in both subprocesses, not a mock.
        supervisor = ('from unittest.mock import patch; import sys; from estudio import app; '
                      f'cmd=[sys.executable,"-c",{code!r}]; '
                      'p=patch.object(app,"source_command",return_value=cmd); p.start(); '
                      'raise SystemExit(app.main(["--temp-dir"]))')
        env = dict(os.environ, PYTHONPATH=str(ROOT/'src'), HOME=str(home), USERPROFILE=str(home),
                   TEMP=str(self.temp), TMP=str(self.temp), TMPDIR=str(self.temp))
        result = subprocess.run([sys.executable, '-c', supervisor], env=env,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('eliminado', result.stdout)
        self.assertEqual(pointer.read_text(encoding='utf-8'), original)

    def test_registry_failure_does_not_bypass_explicit_profile_guard(self):
        with patch.object(profiles, 'registry_path', side_effect=FileNotFoundError('no TEMP')), \
                patch.object(app, 'prepare_environment') as prepare:
            self.assertEqual(app.main(['--data-dir', str(self.temp / 'explicit')]), 2)
            with patch.dict(os.environ, {'AGENTE_CLASES_DATOS': str(self.temp / 'explicit')}):
                self.assertEqual(app.main([]), 2)
            self.assertEqual(app.main(['--list-temp-dirs']), 1)
            prepare.assert_not_called()
        self.assertIn('no TEMP', self.err.getvalue())

    def test_active_profile_protected_across_real_processes(self):
        import time
        signal = self.temp / 'finish'
        code = ("import os,time,pathlib; p=pathlib.Path(os.environ['AGENTE_CLASES_DATOS']); "
                "(p/'ready').touch(); "
                f"s=pathlib.Path({str(signal)!r}); "
                "exec('while not s.exists(): time.sleep(0.05)')")
        supervisor = ('from unittest.mock import patch; import sys; from estudio import app; '
                      f'cmd=[sys.executable,"-c",{code!r}]; '
                      'p=patch.object(app,"source_command",return_value=cmd); p.start(); '
                      'raise SystemExit(app.main(["--temp-dir"]))')
        env = dict(os.environ, PYTHONPATH=str(ROOT/'src'), TEMP=str(self.temp), TMP=str(self.temp), TMPDIR=str(self.temp))
        process = subprocess.Popen([sys.executable, '-c', supervisor], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            real_registry = self.temp / ('estudio-dev-profiles' + (f'-{os.getuid()}' if hasattr(os, 'getuid') else ''))
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                ready = list(real_registry.glob('*/ready'))
                if ready or process.poll() is not None:
                    break
                time.sleep(0.05)
            self.assertTrue(ready, 'supervised process did not start')
            identifier = ready[0].parent.name
            def manage(*args):
                return subprocess.run([sys.executable, '-m', 'estudio', *args], env=env,
                                      capture_output=True, text=True, timeout=15)
            listing = manage('--list-temp-dirs')
            self.assertEqual(listing.returncode, 0, listing.stderr)
            self.assertIn('[activo]', listing.stdout)
            self.assertEqual(manage('--delete-temp-dir', identifier).returncode, 1)
            self.assertEqual(manage('--delete-all-temp-dirs').returncode, 1)
            self.assertTrue(ready[0].is_file())
            signal.touch()
            output, error = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, error)
            self.assertFalse(ready[0].parent.exists())
            self.assertIn('eliminado', output)
        finally:
            signal.touch()
            if process.poll() is None:
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()

    def test_admin_separate_process_does_not_import_qt_or_settings(self):
        code = ('import sys; from estudio.app import main; '
                'assert main(["--list-temp-dirs"]) == 0; '
                'assert "estudio.config.settings" not in sys.modules; '
                'assert "PySide6" not in sys.modules')
        env = dict(os.environ, PYTHONPATH=str(ROOT/'src'), TEMP=str(self.temp), TMP=str(self.temp), TMPDIR=str(self.temp))
        result = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
