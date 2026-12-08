"""Official desktop routing, installation resources and retired interfaces."""
import importlib.util
import os
import subprocess
import time
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio import app
from estudio.presentation.desktop.launch import requested_page, activation_request
from estudio.presentation.desktop.single_instance import ActivationRouter, endpoint_name
from estudio.infrastructure.storage.file_lock import try_file_lock
from estudio.presentation.desktop import desktop_integration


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

    def test_weather_flag_is_validated_without_persisting_preferences(self):
        with patch.dict(os.environ):
            os.environ.pop('ESTUDIO_WEATHER_OVERRIDE', None)
            app.configure_weather(['--weather', 'storm'])
            self.assertEqual(os.environ['ESTUDIO_WEATHER_OVERRIDE'], 'storm')
            for args in (['--weather'], ['--weather', 'invalid'], ['--weather', '--setup']):
                with self.assertRaises(ValueError):
                    app.configure_weather(args)

    def test_official_entry_uses_existing_autostart(self):
        with tempfile.TemporaryDirectory() as tmp:
            registration = desktop_integration.LoginRegistration(ROOT / 'src/estudio/__main__.py', platform='linux', config_home=tmp)
            self.assertEqual(registration.path.name, 'estudio.desktop')
            registration.path.parent.mkdir(parents=True)
            registration.path.write_text('[Desktop Entry]\nExec=old-estudio --inicio\n', encoding='utf-8')
            self.assertTrue(registration.enabled())
            registration.set(True)
            self.assertIn('--desktop-autostart', registration.path.read_text(encoding='utf-8'))
            registration.set(False)
            self.assertFalse(registration.enabled())
            self.assertEqual(desktop_integration.LoginRegistration(ROOT / 'src/estudio/__main__.py', platform='win32').name, 'AgenteClases')

    def test_old_isolated_startups_can_be_removed_without_touching_regular_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            regular = desktop_integration.LoginRegistration(ROOT / 'src/estudio/__main__.py', platform='linux', config_home=tmp)
            isolated = desktop_integration.LoginRegistration(ROOT / 'src/estudio/__main__.py', Path(tmp) / 'data', platform='linux', config_home=tmp, allow_isolated=True)
            regular.set(True)
            isolated.set(True)
            other = regular.path.parent / 'EstudioQt-123456abcdef.desktop'
            other.write_text('Exec=another-program', encoding='utf-8')
            self.assertEqual(desktop_integration.cleanup_test_startups(platform='linux', config_home=tmp), [isolated.name])
            self.assertFalse(isolated.path.exists())
            self.assertTrue(regular.enabled())
            self.assertTrue(other.exists())

    def test_mcp_registration_is_opt_in_and_preserves_other_servers(self):
        import json
        from estudio.integrations.mcp import registration as registrar_mcp
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'claude_desktop_config.json'
            original = {'mcpServers': {'other': {'command': 'keep'}}, 'preferences': {'keep': True}}
            path.write_text(json.dumps(original), encoding='utf-8')
            with patch.object(registrar_mcp, 'configs_claude', return_value=[str(path)]):
                self.assertEqual(registrar_mcp.status()['registered'], 0)
                self.assertEqual(registrar_mcp.registrar(log=lambda *_: None), 1)
                self.assertEqual(registrar_mcp.status()['matching'], 1)
                self.assertEqual(registrar_mcp.registrar(log=lambda *_: None), 0)
                self.assertEqual(registrar_mcp.registrar(log=lambda *_: None, quitar=True), 1)
                self.assertEqual(json.loads(path.read_text(encoding='utf-8')), original)
                path.write_text('invalid', encoding='utf-8')
                self.assertEqual(registrar_mcp.status()['invalid'], 1)
                self.assertEqual(registrar_mcp.registrar(log=lambda *_: None), 0)
                self.assertEqual(path.read_text(encoding='utf-8'), 'invalid')

    def test_installer_and_first_run_never_register_mcp(self):
        installer = (ROOT / 'packaging/windows/installer.iss').read_text(encoding='utf-8')
        linux = (ROOT / 'packaging/linux/install.sh').read_text(encoding='utf-8')
        launcher = (ROOT / 'src/estudio/presentation/desktop/launch.py').read_text(encoding='utf-8')
        self.assertNotIn('--registrar-mcp', installer)
        self.assertNotIn('--registrar-mcp', linux)
        self.assertNotIn('registrar_mcp.registrar', launcher)
        self.assertIn('--quitar-mcp', installer)

    def test_isolated_cli_cannot_modify_external_registrations(self):
        from estudio.integrations.mcp import registration as registrar_mcp
        from estudio.infrastructure.system import linux_desktop
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'AGENTE_CLASES_DATOS': tmp}):
            with patch.object(registrar_mcp, 'registrar') as mcp, patch.object(linux_desktop, 'install') as install, patch.object(linux_desktop, 'uninstall') as uninstall, patch.object(desktop_integration.LoginRegistration, 'set') as login:
                for flag in ('--registrar-mcp', '--quitar-mcp', '--integrar', '--quitar-integracion', '--quitar-inicio'):
                    self.assertEqual(app.main([flag]), 0)
                for external in (mcp, install, uninstall, login):
                    external.assert_not_called()

    def test_headless_model_operation_cannot_race_desktop(self):
        from estudio.config import settings as config
        with tempfile.TemporaryDirectory() as tmp, patch.object(config, 'RUTA_DATOS', tmp):
            with try_file_lock(str(Path(tmp) / '.recording.lock')) as acquired:
                self.assertTrue(acquired)
                with self.assertRaises(RuntimeError):
                    app.run_offline_model_operation(lambda: self.fail('unexpected download'))
            self.assertEqual(app.run_offline_model_operation(lambda: 123), 123)

    def test_build_manifest_matches_artifact_bytes(self):
        import hashlib
        import json
        import runpy
        manifest = runpy.run_path(str(ROOT / 'packaging/common/build_manifest.py'))
        writer, verifier = manifest['write_manifest'], manifest['verify_manifest']
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / 'Estudio-test.exe'
            artifact.write_bytes(b'example artifact')
            record = json.loads(writer(artifact, source='a'*40, run_id=123, run_attempt=1).read_text(encoding='utf-8'))
            self.assertEqual(record['sha256'], hashlib.sha256(artifact.read_bytes()).hexdigest())
            self.assertEqual(record['size'], artifact.stat().st_size)
            self.assertEqual(record['source_commit'], 'a'*40)
            self.assertEqual(record['file'], artifact.name)
            self.assertEqual(verifier(artifact, source='a'*40, run_id=123, run_attempt=1), record)
            self.assertEqual(verifier(artifact, source='a'*40, run_id=123, run_attempt=2, allow_earlier_attempt=True), record)
            with self.assertRaises(ValueError):
                verifier(artifact, source='a'*40, run_id=124, run_attempt=2, allow_earlier_attempt=True)
            with self.assertRaises(ValueError):
                verifier(artifact, source='a'*40, run_id=123, run_attempt=2)
            with self.assertRaises(ValueError):
                verifier(artifact, source='b'*40, run_id=123, run_attempt=1)
            artifact.write_bytes(b'changed artifact')
            with self.assertRaises(ValueError):
                verifier(artifact, source='a'*40, run_id=123, run_attempt=1)
            artifact.write_bytes(b'')
            with self.assertRaises(ValueError):
                writer(artifact, source='a'*40, run_id=123, run_attempt=1)

    def test_packaging_contract(self):
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        for path in ('src/estudio/presentation/desktop/Main.qml', 'src/estudio/presentation/desktop/Setup.qml', 'src/estudio/presentation/desktop/ActivityPanel.qml', 'src/estudio/presentation/desktop/SkyScene.qml', 'src/estudio/presentation/desktop/SkyPreferences.qml', 'src/estudio/presentation/desktop/Chevron.qml', 'src/estudio/presentation/desktop/icons', 'src/estudio/presentation/desktop/assets', 'src/estudio/fonts'):
            self.assertEqual(workflow.count(path), 2)
        self.assertEqual(workflow.count('--smoke-qt'), 3)
        self.assertEqual(workflow.count('python packaging/common/build_manifest.py \"'), 2)
        self.assertEqual(workflow.count('python packaging/common/build_manifest.py --verify'), 4)
        self.assertIn('Test silent uninstall preserves data', workflow)
        self.assertIn('dist/Estudio-*-instalador.exe.build.json', workflow)
        self.assertIn('Estudio-*-x86_64.AppImage.build.json', workflow)
        self.assertIn('Build optional Vulkan worker (Windows)', workflow)
        self.assertIn('Build optional Vulkan worker (Linux)', workflow)
        self.assertIn('Installed Vulkan worker failed to launch', workflow)
        self.assertIn('Test Vulkan worker inside AppImage', workflow)
        self.assertNotIn('pywebview', workflow)
        self.assertNotIn('recortar.sh', workflow)
        for obsolete in ('asistente', 'ventana_web.py', 'recording_bridge.py', 'recording_session.py', 'recording_window.py', 'qt_app.py'):
            self.assertFalse((ROOT / 'agente' / obsolete).exists() or (ROOT / 'src/estudio' / obsolete).exists(), obsolete)


class SingleInstanceTests(unittest.TestCase):
    def test_socket_timeout_uses_python_callback(self):
        import ast
        source = ROOT / 'src/estudio/presentation/desktop/single_instance.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        incoming = next(node for node in ast.walk(tree)
                        if isinstance(node, ast.FunctionDef) and node.name == '_incoming')
        callbacks = [node for node in ast.walk(incoming)
                     if isinstance(node, ast.Call) and ast.unparse(node.func) == 'timer.timeout.connect']
        self.assertEqual(len(callbacks), 1)
        callback = callbacks[0].args[0]
        self.assertIsInstance(callback, ast.Name)
        self.assertTrue(any(isinstance(node, ast.FunctionDef) and node.name == callback.id
                            for node in ast.walk(incoming)))

    def test_activation_requests_distinguish_restore_from_navigation(self):
        for args in ([], ['--setup'], ['--data-dir', 'other']):
            self.assertEqual(activation_request(args), 'restore')
        self.assertEqual(activation_request(['--desktop-autostart']), 'autostart')
        self.assertEqual(activation_request(['--inicio']), 'autostart')
        self.assertEqual(activation_request(['--hub']), 'Clases')
        self.assertEqual(activation_request(['--panel', 'calendario']), 'Horario')

    def test_setup_and_startup_preserve_explicit_destination(self):
        router = ActivationRouter()
        setup, main = [], []
        self.assertTrue(router.request('Clases'))
        self.assertTrue(router.request('restore'))
        router.attach_setup(lambda: setup.append('restored'))
        self.assertEqual(setup, ['restored'])
        self.assertTrue(router.request('Horario'))
        self.assertTrue(router.request('autostart'))
        self.assertTrue(router.request('restore'))
        self.assertFalse(router.request('record'))
        self.assertEqual(setup, ['restored'] * 3)
        router.detach_setup()
        router.attach_main(main.append)
        self.assertEqual(main, ['Horario'])
        self.assertTrue(router.request('restore'))
        self.assertTrue(router.request('ai'))
        self.assertTrue(router.request('autostart'))
        self.assertEqual(main, ['Horario', 'restore', 'ai'])
        router.detach_main()
        router.request('restore')
        router.attach_main(main.append)
        self.assertEqual(main[-1], 'restore')

    def test_empty_router_does_not_override_startup_preference(self):
        router = ActivationRouter()
        restore = []
        router.request('autostart')
        router.attach_setup(lambda: restore.append('setup'))
        router.attach_main(restore.append)
        self.assertEqual(restore, [])

    def test_endpoint_is_per_canonical_data_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / 'a'
            a.mkdir()
            self.assertEqual(endpoint_name(a), endpoint_name(a / '..' / 'a'))
            self.assertNotEqual(endpoint_name(a), endpoint_name(Path(tmp) / 'b'))
            if os.name == 'nt':
                self.assertEqual(endpoint_name(a), endpoint_name(str(a).upper()))

    def test_recording_lock_released_after_process_is_killed(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'data' / '.recording.lock'
            script = (
                'import sys,time; from estudio.infrastructure.storage.file_lock import try_file_lock\n'
                'with try_file_lock(sys.argv[1]) as acquired:\n'
                ' print(acquired, flush=True)\n'
                ' time.sleep(60)\n'
            )
            process = subprocess.Popen([sys.executable, '-c', script, str(lock)],
                                       cwd=ROOT / 'src', stdout=subprocess.PIPE, text=True)
            try:
                self.assertEqual(process.stdout.readline().strip(), 'True')
                with try_file_lock(lock) as acquired:
                    self.assertFalse(acquired)
                with try_file_lock(Path(tmp) / 'other' / '.recording.lock') as acquired:
                    self.assertTrue(acquired)
                process.kill()
                process.wait(timeout=10)
                with try_file_lock(lock) as acquired:
                    self.assertTrue(acquired)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=10)
                process.stdout.close()

    @unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 not installed')
    def test_real_processes_activate_during_startup_setup_and_main(self):
        # Exercise the actual launcher, OS lock and Qt IPC with a lightweight
        # stand-in for the expensive recording/UI backend. No real user data.
        script = r"""
import os, sys, time
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtGui import QWindow
from types import SimpleNamespace
from estudio.presentation.desktop import launch, single_instance
from estudio.presentation.desktop.desktop_runtime import DesktopRuntime
root = Path(sys.argv[1]); args = sys.argv[2:]
os.environ['AGENTE_CLASES_DATOS'] = str(root)
root.mkdir(parents=True, exist_ok=True)
def event(value):
    with (root / 'events.txt').open('a', encoding='utf-8') as stream:
        stream.write(value + '\n')
original = single_instance.ActivationServer
class DelayedServer(original):
    def __init__(self, *args):
        event('lock acquired')
        time.sleep(0.7)
        super().__init__(*args)
single_instance.ActivationServer = DelayedServer
def primary(app, args, data_dir, smoke, config, router):
    event('primary')
    window = QWindow()
    window.hide()
    def restore_setup():
        single_instance.restore_window(window)
        event('setup restore' if window.isVisible() else 'setup restore failed')
    router.attach_setup(restore_setup)
    shell = SimpleNamespace(window=window, _was_maximized=False)
    def route(value):
        DesktopRuntime.restore(shell)
        event('main ' + value if window.isVisible() else 'main restore failed')
    def advance():
        if (root / 'finish-setup').exists():
            timer.stop()
            window.hide()
            router.attach_main(route)
            event('main ready')
    timer = QTimer()
    timer.timeout.connect(advance)
    timer.start(50)
    QTimer.singleShot(120000, app.quit)
    return app.exec()
launch._run_primary = primary
raise SystemExit(launch.run(args))
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'profile'
            other = Path(tmp) / 'other'
            env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software')
            processes = []
            def start(directory, *args):
                p = subprocess.Popen([sys.executable, '-c', script, str(directory), *args],
                                     cwd=ROOT / 'src', env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                processes.append(p)
                return p
            def events(directory):
                try:
                    return (directory / 'events.txt').read_text(encoding='utf-8').splitlines()
                except FileNotFoundError:
                    return []
            def wait_for(directory, value, count=1):
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if events(directory).count(value) >= count:
                        return
                    time.sleep(.05)
                self.fail(f'Missing {value!r} in {events(directory)!r}')
            def forwarded(directory, *args):
                p = start(directory, *args)
                _, error = p.communicate(timeout=25)
                self.assertEqual(p.returncode, 0, error)
                self.assertNotIn('Cannot add dynamic method', error)
                self.assertNotIn('No Wrapper found', error)
            try:
                primary = start(root)
                wait_for(root, 'lock acquired')
                # Second launch races the initial listen and must reach setup.
                forwarded(root, '--hub')
                wait_for(root, 'setup restore')
                forwarded(root)
                wait_for(root, 'setup restore', 2)
                (root / 'finish-setup').touch()
                wait_for(root, 'main ready')
                self.assertIn('main Clases', events(root))
                forwarded(root)
                wait_for(root, 'main restore')
                forwarded(root, '--panel', 'calendario')
                wait_for(root, 'main Horario')
                forwarded(root, '--desktop-autostart')
                self.assertEqual(events(root).count('primary'), 1)
                self.assertEqual(events(root).count('main restore'), 1)
                self.assertIsNone(primary.poll())
                # Another data directory has a separate instance/lock.
                independent = start(other)
                wait_for(other, 'primary')
                forwarded(other)
                wait_for(other, 'setup restore')
                self.assertIsNone(independent.poll())
                # Abrupt termination leaves a lock file/socket on disk on Unix;
                # the next owner must be able to start and accept activation.
                primary.kill()
                _, error = primary.communicate(timeout=10)
                self.assertNotIn('Cannot add dynamic method', error)
                self.assertNotIn('No Wrapper found', error)
                restarted = start(root)
                wait_for(root, 'primary', 2)
                forwarded(root)
                wait_for(root, 'main restore', 2)
                self.assertIsNone(restarted.poll())
            finally:
                errors = []
                for process in processes:
                    if process.poll() is None:
                        process.kill()
                    if not process.stderr.closed:
                        _, error = process.communicate(timeout=10)
                        if 'Cannot add dynamic method' in error or 'No Wrapper found' in error:
                            errors.append(error)
                self.assertFalse(errors, '\n'.join(errors))


if __name__ == '__main__':
    unittest.main(verbosity=2)
