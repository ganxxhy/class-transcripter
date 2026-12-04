"""Configuration compatibility and private model cache boundaries."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from estudio.config import settings
from estudio.infrastructure.transcription.models import model_cache, model_storage


class ConfigurationTests(unittest.TestCase):
    def test_settings_is_single_canonical_module(self):
        canonical = importlib.import_module('estudio.config.settings')
        self.assertIs(canonical, settings)
        self.assertIs(canonical._lock, settings._lock)
        with patch.object(canonical, 'RUTA_DATOS', 'test-data'):
            self.assertEqual(settings.RUTA_DATOS, 'test-data')

    def test_persistence_preserves_unknown_fields_and_pointer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / 'settings' / 'config.json'
            data_path = root / 'data'
            pointer = root / 'pointer.json'
            with patch.multiple(settings, RAIZ=str(data_path), RUTA_CONFIG=str(config_path),
                                RUTA_DATOS=str(data_path / 'datos'), RUTA_PUNTERO=str(pointer)):
                self.assertFalse(settings.existe())
                self.assertFalse(config_path.exists())
                cfg = settings.cargar()
                cfg['extra'] = {'custom': True}
                cfg['ajustes']['custom_setting'] = 'kept'
                settings.guardar(cfg)
                self.assertTrue(settings.existe())
                self.assertEqual(settings.cargar(), cfg)
                self.assertEqual(json.loads(pointer.read_text(encoding='utf-8')),
                                 {'carpeta': data_path.as_posix(), 'config': config_path.as_posix()})
                self.assertFalse(config_path.with_suffix('.json.tmp').exists())


class CacheTests(unittest.TestCase):
    def test_existing_cache_owner_and_maintenance_share_same_adapter(self):
        with tempfile.TemporaryDirectory() as directory:
            # Match the canonical temporary root used by the model storage tests.
            root = Path(directory).resolve()
            data = root / 'profile' / 'datos'
            external = root / 'models'
            cfg = {'whisper_cache_parent': str(external)}
            path, owner = model_cache.location(data, cfg)
            self.assertIs(model_storage.private_cache, model_cache.private_cache)
            self.assertIs(model_storage.current_cache, model_cache.current_cache)
            self.assertEqual(model_storage.location(data, cfg), (path, owner))
            self.assertFalse(path.exists())
            self.assertEqual(model_cache.private_cache(data, cfg, create=True), path)
            marker = path / model_cache.MARKER
            self.assertEqual(marker.read_text(encoding='utf-8'), str(data.resolve()))
            with patch.object(settings, 'RUTA_DATOS', str(data)), \
                    patch.object(settings, 'cargar', return_value={'ajustes': cfg}):
                self.assertEqual(model_cache.current_cache(), path)
                self.assertEqual(model_storage.inventory(data, cfg)['path'], str(path))
            marker.write_text('other-owner', encoding='utf-8')
            with self.assertRaises(ValueError):
                model_cache.private_cache(data, cfg, create=True)
            self.assertEqual(marker.read_text(encoding='utf-8'), 'other-owner')

    def test_unowned_cache_not_claimed_or_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, _ = model_cache.location(root, {})
            path.mkdir()
            foreign = path / 'foreign.txt'
            foreign.write_text('keep', encoding='utf-8')
            with self.assertRaises(ValueError):
                model_cache.private_cache(root, {}, create=True)
            self.assertEqual(foreign.read_text(encoding='utf-8'), 'keep')
            self.assertFalse((path / model_cache.MARKER).exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
