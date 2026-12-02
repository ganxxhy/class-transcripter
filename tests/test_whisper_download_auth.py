"""Regression tests for anonymous public model loading, without network or GPU."""
import importlib.util
import os
import sys
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from estudio.infrastructure.transcription.whisper import engine as whisper
from estudio.bootstrap import prefetch_speech_model


class AnonymousWhisperTests(unittest.TestCase):
    def setUp(self):
        self.model = Mock()
        self.model.transcribe.return_value = (iter(()), None)
        self.factory = Mock(return_value=self.model)
        self.enterContext(patch.dict(sys.modules, {
            "faster_whisper": SimpleNamespace(WhisperModel=self.factory),
        }))
        self.enterContext(patch.dict(os.environ, {
            "HF_TOKEN": "hf_expired_test_only",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "0",
        }))
        self.libraries = self.enterContext(patch.object(whisper, "_preparar_dlls_cuda", return_value=[]))
        self.preparer = self.enterContext(patch.object(whisper, "prepare_model", side_effect=lambda name, *_args, **_kw: name if os.path.isdir(name) else "cached-" + name))
        self.log = Mock()

    def assert_credentials_unchanged(self):
        self.assertEqual(os.environ["HF_TOKEN"], "hf_expired_test_only")
        self.assertEqual(os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"], "0")

    def test_cpu_download_is_anonymous(self):
        def load(name, **kwargs):
            if kwargs.get("use_auth_token") is not False:
                raise RuntimeError("401: User Access Token is expired")
            return self.model
        self.factory.side_effect = load
        engine = whisper.Transcriptor({"dispositivo": "cpu", "modelo_whisper": "small"}, self.log)
        engine.cargar()
        self.factory.assert_called_once_with("cached-small", device="cpu", compute_type="int8", use_auth_token=False, local_files_only=True)
        self.assertIs(engine.modelo, self.model)
        self.assert_credentials_unchanged()

    def test_cuda_failure_and_cpu_fallback_are_anonymous(self):
        self.factory.side_effect = [RuntimeError("CUDA unavailable"), self.model]
        with patch.object(whisper, "_cuda_device_present", return_value=True):
            engine = whisper.Transcriptor({"dispositivo": "auto", "modelo_whisper": "small"}, self.log)
            engine.cargar()
        self.assertEqual(self.factory.call_args_list, [
            call("cached-small", device="cuda", compute_type="float16", use_auth_token=False, local_files_only=True),
            call("cached-small", device="cpu", compute_type="int8", use_auth_token=False, local_files_only=True),
        ])
        self.assertEqual(engine.device, "cpu")
        self.assert_credentials_unchanged()

    def test_auto_skips_cuda_without_required_libraries(self):
        self.libraries.return_value = ["cublas64_12.dll"]
        with patch.object(whisper, "_cuda_device_present", return_value=True):
            self.assertFalse(whisper.cuda_available())
            engine = whisper.Transcriptor({"dispositivo": "auto", "modelo_whisper": "small"}, self.log)
            engine.cargar()
        self.factory.assert_called_once_with("cached-small", device="cpu", compute_type="int8", use_auth_token=False, local_files_only=True)
        self.assertFalse(any("No se pudo usar CUDA" in c.args[0] for c in self.log.call_args_list))

    def test_explicit_cuda_missing_libraries_reports_before_model_load(self):
        self.libraries.return_value = ["cudnn64_9.dll"]
        engine = whisper.Transcriptor({"dispositivo": "cuda", "modelo_whisper": "small"}, self.log)
        with self.assertRaisesRegex(RuntimeError, "cudnn64_9.dll"):
            engine.cargar()
        self.factory.assert_not_called()
        self.preparer.assert_not_called()
        self.assertEqual(engine.preparation["phase"], "error")

    def test_cuda_readiness_requires_device_and_libraries(self):
        with patch.object(whisper, "_cuda_device_present", return_value=False):
            self.assertFalse(whisper.cuda_available())
        with patch.object(whisper, "_cuda_device_present", return_value=True):
            self.assertTrue(whisper.cuda_available())

    def test_downgrade_to_small_is_anonymous(self):
        engine = whisper.Transcriptor({}, self.log)
        engine.aligerar()
        self.factory.assert_called_once_with("cached-small", device="cpu", compute_type="int8", use_auth_token=False, local_files_only=True)
        self.assertEqual(engine.nombre_modelo, "small")
        self.assert_credentials_unchanged()

    def test_installer_prefetch_is_anonymous(self):
        prefetch_speech_model({"dispositivo": "cpu", "modelo_whisper": "small"}, self.log)
        self.factory.assert_called_once_with("cached-small", device="cpu", compute_type="int8", use_auth_token=False, local_files_only=True)
        self.assert_credentials_unchanged()

    def test_local_model_path_is_preserved(self):
        model_path = self.enterContext(TemporaryDirectory())
        engine = whisper.Transcriptor({"dispositivo": "cpu", "modelo_whisper": model_path}, self.log)
        engine.cargar()
        self.factory.assert_called_once_with(model_path, device="cpu", compute_type="int8", use_auth_token=False, local_files_only=True)
        self.assert_credentials_unchanged()

    def test_decoder_file_error_rechecks_only_once(self):
        self.factory.side_effect = [RuntimeError("Unable to open model.bin"), self.model]
        engine = whisper.Transcriptor({"dispositivo": "cpu", "modelo_whisper": "small"}, self.log)
        engine.cargar()
        self.assertEqual(self.preparer.call_count, 2)
        self.assertFalse(self.preparer.call_args_list[0].kwargs["recheck"])
        self.assertTrue(self.preparer.call_args_list[1].kwargs["recheck"])
        self.assertEqual(engine.preparation["phase"], "ready")

    def test_unrelated_download_failure_still_propagates(self):
        self.preparer.side_effect = RuntimeError("network unavailable")
        engine = whisper.Transcriptor({"dispositivo": "cpu", "modelo_whisper": "small"}, self.log)
        with self.assertRaisesRegex(RuntimeError, "network unavailable"):
            engine.cargar()
        self.assertIsNone(engine.modelo)
        self.assert_credentials_unchanged()


class HuggingFaceContractTests(unittest.TestCase):
    def test_explicit_false_omits_authorization_header(self):
        from huggingface_hub.utils import build_hf_headers
        with patch.dict(os.environ, {"HF_TOKEN": "hf_expired_test_only"}):
            headers = build_hf_headers(token=False)
        self.assertNotIn("authorization", {key.lower() for key in headers})

    @unittest.skipUnless(importlib.util.find_spec("faster_whisper"), "faster-whisper not installed")
    def test_faster_whisper_forwards_explicit_false_to_hub(self):
        from faster_whisper.utils import download_model
        with patch("huggingface_hub.snapshot_download", return_value="cached-model") as download:
            self.assertEqual(download_model("small", use_auth_token=False), "cached-model")
        self.assertIs(download.call_args.kwargs["token"], False)


if __name__ == "__main__":
    unittest.main()
