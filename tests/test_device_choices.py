"""Settings device options must map to the values LocalTranscriber understands."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from estudio.device_choices import DEVICE_CHOICES, device_help, device_label, device_value


class DeviceChoicesTests(unittest.TestCase):
    def test_stored_values_are_the_supported_devices(self):
        self.assertEqual([value for value, _ in DEVICE_CHOICES], ["auto", "cpu", "cuda", "openvino", "vulkan"])

    def test_labels_round_trip_to_stored_values(self):
        for value, _ in DEVICE_CHOICES:
            self.assertEqual(device_value(device_label(value)), value)

    def test_labels_are_short_and_every_device_has_help(self):
        self.assertEqual(device_label("auto"), "Automático")
        for value, label in DEVICE_CHOICES:
            self.assertNotIn("(NVIDIA,", label)
            self.assertTrue(device_help(value))
        self.assertEqual(device_help("hand-edited"), "")

    def test_unknown_stored_value_is_kept(self):
        self.assertEqual(device_label("hand-edited"), "hand-edited")
        self.assertEqual(device_value("hand-edited", "hand-edited"), "hand-edited")

    def test_dialog_saves_the_dispositivo_key(self):
        from threading import RLock
        from unittest.mock import Mock, patch
        from types import SimpleNamespace
        from estudio.recording_service import RecordingService
        service = RecordingService.__new__(RecordingService)
        service._lock = RLock()
        service._maintenance = service._closing = False
        service.motor = SimpleNamespace(activo=False, transcribiendo=lambda: False)
        cfg = {"ajustes": {"modelo_whisper": "auto", "dispositivo": "cpu", "unrelated": True}}
        with patch("estudio.recording_service.cargar", return_value=cfg), patch("estudio.recording_service.guardar") as save:
            self.assertTrue(service.save_settings("auto", "openvino", False)["restart"])
            save.assert_called_once_with(cfg)
        self.assertEqual(cfg["ajustes"]["dispositivo"], "openvino")
        self.assertTrue(cfg["ajustes"]["unrelated"])
        with self.assertRaises(ValueError):
            service.save_settings("auto", "invalid", False)


if __name__ == "__main__":
    unittest.main()
