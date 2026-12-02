"""Exercise the optional OpenVINO backend and its selection without the package or a model."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hashlib import sha256

from estudio.infrastructure.transcription.openvino import models as openvino_models
from estudio.infrastructure.transcription.openvino.models import (MODEL_DIRECTORY, REPO, REVISION, VERIFIED, ProgressReporter,
                                           directory_size, download_openvino_model, model_complete, verify_model)
from estudio.infrastructure.transcription.openvino.engine import OpenVinoWhisper
from estudio.infrastructure.transcription.engine import LocalTranscriber


FAKE_CONTENT = {"config.json": b"{}", "openvino_encoder_model.xml": b"<xml/>", "openvino_decoder_model.bin": b"weights"}
FAKE_FILES = tuple((name, len(data), sha256(data).hexdigest()) for name, data in FAKE_CONTENT.items())


def write_fake_model(path):
    path.mkdir(parents=True, exist_ok=True)
    for name, data in FAKE_CONTENT.items():
        (path / name).write_bytes(data)


def chunk(start, end, text):
    return Mock(start_ts=start, end_ts=end, text=text)


class FakeModelDirectory:
    def __init__(self, test):
        self.root = Path(test.enterContext(TemporaryDirectory()))
        self.model = self.root / "whisper-large-v3-int8-ov"
        write_fake_model(self.model)


class OpenVinoBackendTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(openvino_models, "MODEL_FILES", FAKE_FILES))
        self.files = FakeModelDirectory(self)
        self.pipeline = Mock()
        self.pipeline.get_generation_config.return_value = Mock()
        self.factory = Mock(return_value=self.pipeline)
        self.log = Mock()
        self.enterContext(patch.object(OpenVinoWhisper, "installed", return_value=True))
        self.backend = OpenVinoWhisper(self.files.root, {"idioma": "es"}, self.log, self.factory,
                                       lambda: ("GPU", "Intel(R) Arc(TM) Graphics"))
        self.speech = np.full(16000, 0.1, dtype=np.float32)

    def test_loading_selects_the_gpu_and_describes_it(self):
        self.backend.cargar()
        self.factory.assert_called_once_with(self.files.model.resolve(), "GPU")
        config = self.pipeline.get_generation_config.return_value
        self.assertEqual((config.language, config.task, config.return_timestamps), ("<|es|>", "transcribe", True))
        self.pipeline.generate.assert_called_once()  # startup probe
        self.assertIn("OpenVINO (Intel(R) Arc(TM) Graphics)", self.backend.descripcion)

    def test_missing_model_names_directory_and_remedy(self):
        backend = OpenVinoWhisper(self.files.root, {"modelo_whisper": "small"}, self.log)
        with self.assertRaisesRegex(RuntimeError, "--descargar-modelo-openvino"):
            backend.cargar()

    def test_incomplete_model_is_not_ready(self):
        (self.files.model / "openvino_decoder_model.bin").unlink()
        with self.assertRaisesRegex(RuntimeError, "completo"):
            self.backend.cargar()
        self.assertFalse(self.backend.ready())

    def test_model_with_a_wrong_size_is_not_ready(self):
        (self.files.model / "config.json").write_bytes(b"{} extra")
        self.assertFalse(self.backend.ready())

    def test_complete_model_is_ready(self):
        self.assertTrue(self.backend.ready())

    def test_missing_package_is_reported(self):
        with patch.object(OpenVinoWhisper, "installed", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "openvino-genai"):
                self.backend.cargar()

    def test_no_gpu_is_reported_instead_of_using_cpu(self):
        def no_gpu():
            raise RuntimeError("OpenVINO no encuentra ninguna GPU")
        backend = OpenVinoWhisper(self.files.root, {}, self.log, self.factory, no_gpu)
        with self.assertRaisesRegex(RuntimeError, "GPU"):
            backend.cargar()
        self.factory.assert_not_called()

    def test_segments_keep_class_offsets_and_drop_hallucinations(self):
        self.backend.cargar()
        self.pipeline.generate.reset_mock()
        self.pipeline.generate.return_value = Mock(chunks=[
            chunk(0.0, 2.5, " Álgebra lineal"), chunk(2.5, 3.0, " Gracias."), chunk(3.0, 99.0, " Matrices")])
        result = self.backend.transcribir(np.full(16000 * 4, 0.1, dtype=np.float32), 60)
        self.assertEqual([s["texto"] for s in result], ["Álgebra lineal", "Matrices"])
        self.assertEqual(result[0]["ini"], 60.0)
        self.assertEqual(result[1]["fin"], 64.0)  # clamped to the chunk length

    def test_silent_chunks_skip_inference(self):
        self.backend.cargar()
        self.pipeline.generate.reset_mock()
        self.assertEqual(self.backend.transcribir(np.zeros(16000, dtype=np.float32), 0), [])
        self.pipeline.generate.assert_not_called()


class OpenVinoRuntimeProblemTests(unittest.TestCase):
    def test_runtime_problem_is_reported_instead_of_a_missing_package(self):
        self.enterContext(patch.object(openvino_models, "MODEL_FILES", FAKE_FILES))
        files = FakeModelDirectory(self)
        backend = OpenVinoWhisper(files.root, {}, Mock(), Mock())
        with patch("estudio.infrastructure.transcription.openvino.engine.activate_runtime", return_value="numpy no compatible"):
            with self.assertRaisesRegex(RuntimeError, "numpy no compatible"):
                backend.cargar()


class OpenVinoSelectionTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.log = Mock()
        self.make_legacy = self.enterContext(patch("estudio.infrastructure.transcription.engine.Transcriptor"))
        self.cuda = self.enterContext(patch("estudio.infrastructure.transcription.engine.cuda_available", return_value=False))
        self.backend = LocalTranscriber({}, directory, self.log)
        self.backend.vulkan = Mock()
        self.backend.openvino = Mock()
        self.audio = np.zeros(16000, dtype=np.float32)

    def test_auto_prefers_openvino_over_vulkan(self):
        self.backend.cargar()
        self.assertIs(self.backend.active, self.backend.openvino)
        self.backend.vulkan.cargar.assert_not_called()
        self.assertFalse(self.backend.puede_aligerar())

    def test_auto_falls_back_from_openvino_to_cpu(self):
        self.backend.openvino.cargar.side_effect = RuntimeError("no model")
        self.backend.cargar()
        self.make_legacy.assert_called_once_with({"dispositivo": "cpu"}, self.log)
        self.backend.vulkan.cargar.assert_not_called()
        self.assertTrue(any("OpenVINO" in c.args[0] and "no model" in c.args[0] and "Se usará CPU" in c.args[0]
                            for c in self.log.call_args_list))

    def test_failed_cuda_startup_still_tries_openvino(self):
        self.cuda.return_value = True
        self.make_legacy.return_value.cargar.side_effect = RuntimeError("CUDA probe failed")
        self.backend.cargar()
        self.assertIs(self.backend.active, self.backend.openvino)

    def test_preparation_follows_fallback_and_loaded_backend(self):
        self.cuda.return_value = True
        cuda = self.make_legacy.return_value
        cuda.preparation = {"phase": "error", "text": "CUDA failed", "percent": None}
        cuda.cargar.side_effect = RuntimeError("CUDA probe failed")
        self.backend.openvino.descripcion = "OpenVINO GPU"
        def load_openvino():
            self.assertEqual(self.backend.preparation, {"phase": "loading", "text": "OpenVINO", "percent": None})
        self.backend.openvino.cargar.side_effect = load_openvino
        self.backend.cargar()
        self.assertEqual(self.backend.preparation, {"phase": "ready", "text": "OpenVINO GPU", "percent": None})

    def test_auto_without_optional_engines_uses_faster_whisper(self):
        self.backend.openvino.ready.return_value = False
        self.backend.vulkan.installed.return_value = False
        self.backend.cargar()
        self.make_legacy.assert_called_once_with({"dispositivo": "auto"}, self.log)

    def test_explicit_openvino_failure_selects_cpu(self):
        self.backend.settings["dispositivo"] = "openvino"
        self.backend.openvino.cargar.side_effect = RuntimeError("driver missing")
        self.backend.cargar()
        self.make_legacy.assert_called_once_with({"dispositivo": "cpu"}, self.log)
        self.backend.vulkan.cargar.assert_not_called()

    def test_openvino_inference_failure_retries_on_cpu(self):
        result = [{"ini": 0.0, "fin": 1.0, "texto": "Hola"}]
        self.make_legacy.return_value.transcribir.return_value = result
        self.backend.openvino.transcribir.side_effect = RuntimeError("device lost")
        self.assertIs(self.backend.transcribir(self.audio, 0), result)
        self.backend.openvino.close.assert_called_once()
        self.assertTrue(any("Falló OpenVINO" in call.args[0] for call in self.log.call_args_list))


class OpenVinoDownloadTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(openvino_models, "MODEL_FILES", FAKE_FILES))
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.target = self.directory / MODEL_DIRECTORY
        self.log = Mock()

    def downloader(self, **kwargs):
        write_fake_model(Path(kwargs["local_dir"]))

    def test_download_is_pinned_verified_and_skipped_when_present(self):
        downloader = Mock(side_effect=self.downloader)
        self.assertTrue(download_openvino_model(self.directory, {}, self.log, downloader))
        downloader.assert_called_once_with(repo_id=REPO, revision=REVISION, local_dir=str(self.target), token=False)
        self.assertEqual((self.target / VERIFIED).read_text(encoding="utf-8"), REVISION)
        downloader.reset_mock()
        self.assertTrue(download_openvino_model(self.directory, {}, self.log, downloader))
        downloader.assert_not_called()
        self.assertIn("Ya está", self.log.call_args.args[0])

    def test_partial_model_is_fetched_again(self):
        write_fake_model(self.target)
        (self.target / "openvino_decoder_model.bin").unlink()
        downloader = Mock(side_effect=self.downloader)
        download_openvino_model(self.directory, {}, self.log, downloader)
        downloader.assert_called_once()
        self.assertTrue(model_complete(self.target))

    def test_complete_but_unverified_model_is_checked_without_downloading(self):
        write_fake_model(self.target)
        downloader = Mock()
        self.assertTrue(download_openvino_model(self.directory, {}, self.log, downloader))
        downloader.assert_not_called()
        self.assertTrue((self.target / VERIFIED).is_file())

    def test_corrupt_file_is_deleted_and_reported(self):
        write_fake_model(self.target)
        (self.target / "config.json").write_bytes(b"XX")  # right size, wrong content
        with self.assertRaisesRegex(RuntimeError, "Descarga corrupta: config.json"):
            verify_model(self.target)
        self.assertFalse((self.target / "config.json").exists())
        self.assertFalse((self.target / VERIFIED).exists())
        self.assertFalse(model_complete(self.target))

    def test_corrupt_download_is_not_marked_as_verified(self):
        def corrupt(**kwargs):
            write_fake_model(Path(kwargs["local_dir"]))
            (Path(kwargs["local_dir"]) / "config.json").write_bytes(b"XX")
        with self.assertRaisesRegex(RuntimeError, "Descarga corrupta"):
            download_openvino_model(self.directory, {}, self.log, corrupt)
        self.assertFalse((self.target / VERIFIED).exists())

    def test_other_models_are_placed_by_hand_and_reported_as_such(self):
        downloader = Mock()
        self.assertFalse(download_openvino_model("unused", {"modelo_whisper": "small"}, self.log, downloader))
        downloader.assert_not_called()
        self.assertIn("whisper-small-int8-ov", self.log.call_args.args[0])

    def test_progress_is_reported_in_steps_and_never_reaches_100_early(self):
        reporter = ProgressReporter(1000, self.log, "el modelo")
        for received in (10, 40, 49, 52, 900, 1000, 1000):
            reporter.update(received)
        self.assertEqual([call.args[0] for call in self.log.call_args_list],
                         [f"Descargando el modelo: {percent} %" for percent in (5, 90, 95)])
        self.assertEqual(reporter.reported, 95)

    def test_directory_size_counts_partial_files_too(self):
        (self.directory / ".cache").mkdir()
        (self.directory / ".cache" / "x.incomplete").write_bytes(b"12345")
        (self.directory / "a").write_bytes(b"123")
        self.assertEqual(directory_size(self.directory), 8)


if __name__ == "__main__":
    unittest.main()
