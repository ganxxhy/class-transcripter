"""The destructive helper is tested only against disposable synthetic data."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio.infrastructure.storage.file_lock import try_file_lock
from estudio.infrastructure.transcription.models.model_storage import private_cache
from estudio.infrastructure.system.uninstall_data import assert_standard_data_idle, purge_standard_data
from estudio import app


class UninstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'AgenteClases'
        self.data = self.root / 'datos'
        self.data.mkdir(parents=True)
        self.pointer = self.base / '.agente-clases.json'
        self.pointer.write_text(json.dumps({'carpeta': str(self.root), 'config': str(self.root / 'config.json')}))
        (self.root / 'config.json').write_text('{}')
        (self.data / 'class.txt').write_text('class')
        self.cache = private_cache(self.data, {}, create=True)
        (self.cache / 'model').write_text('model')
        self.external = self.base / 'external'
        self.external.mkdir()
        (self.external / 'keep').write_text('keep')

    def test_models_only_preserves_personal_and_external(self):
        purge_standard_data(self.root, self.pointer, models_only=True)
        self.assertFalse(self.cache.exists())
        self.assertTrue(self.pointer.exists())
        self.assertTrue((self.root / 'config.json').exists())
        self.assertTrue((self.data / 'class.txt').exists())
        self.assertTrue((self.external / 'keep').exists())

    def test_full_removal_preserves_external(self):
        purge_standard_data(self.root, self.pointer)
        self.assertEqual(list(self.root.iterdir()), [self.data])
        self.assertEqual(list(self.data.iterdir()), [self.data / '.recording.lock'])
        self.assertFalse(self.pointer.exists())
        self.assertTrue((self.external / 'keep').exists())

    def test_pointer_for_other_profile_preserved(self):
        self.pointer.write_text(json.dumps({'carpeta': str(self.external), 'config': str(self.external / 'config.json')}))
        purge_standard_data(self.root, self.pointer)
        self.assertTrue(self.pointer.exists())

    def test_preflight_does_not_create_new_profile(self):
        absent = self.base / 'new' / 'AgenteClases'
        assert_standard_data_idle(absent)
        self.assertFalse(absent.exists())

    def test_active_instance_refuses_deletion(self):
        with try_file_lock(str(self.data / '.recording.lock')) as acquired:
            self.assertTrue(acquired)
            with self.assertRaises(RuntimeError):
                assert_standard_data_idle(self.root)
            with self.assertRaises(RuntimeError):
                purge_standard_data(self.root, self.pointer)
        self.assertTrue((self.data / 'class.txt').exists())

    def test_unowned_model_cache_preserved(self):
        (self.cache / '.estudio-whisper-owner').unlink()
        with self.assertRaises(ValueError):
            purge_standard_data(self.root, self.pointer, models_only=True)
        self.assertTrue((self.cache / 'model').exists())

    def test_directory_link_refuses_entire_operation(self):
        try:
            (self.data / 'redirect').symlink_to(self.external, target_is_directory=True)
        except OSError:
            self.skipTest('Directory symlinks unavailable')
        with self.assertRaises(ValueError):
            purge_standard_data(self.root, self.pointer)
        self.assertTrue((self.data / 'class.txt').exists())
        self.assertTrue((self.external / 'keep').exists())

    def test_nonstandard_root_rejected(self):
        with self.assertRaises(ValueError):
            purge_standard_data(self.external, self.pointer)
        self.assertTrue((self.external / 'keep').exists())

    def test_source_and_isolated_app_refuse_purge(self):
        with patch.object(app, 'prepare_environment'), patch.dict(os.environ, {'AGENTE_CLASES_DATOS': str(self.root)}):
            for flag in ('--check-uninstall-ready', '--purge-installed-data', '--purge-installed-models'):
                self.assertEqual(app.main([flag]), 2)
        self.assertTrue((self.data / 'class.txt').exists())

    def test_installer_preservation_contract(self):
        installer = (ROOT / 'packaging/windows/installer.iss').read_text(encoding='utf-8')
        self.assertIn('CloseApplications=yes', installer)
        self.assertNotIn('taskkill.exe', installer)
        self.assertIn('or UninstallSilent or IsSmokeInstall()', installer)
        self.assertIn('MB_YESNO or MB_DEFBUTTON2', installer)
        self.assertNotIn('[UninstallDelete]', installer)


if __name__ == '__main__':
    unittest.main(verbosity=2)
