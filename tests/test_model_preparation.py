"""Model preparation, selective recovery and download reporting without network or GPU."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agente"))
from infrastructure import model_download as models
import app


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.directory = self.root / "snapshots" / ("a" * 40)
        self.directory.mkdir(parents=True)
        self.files = {"config.json": b"{}", "model.bin": b"complete model", "tokenizer.json": b"{}", "vocabulary.txt": b"hello"}
        for name, value in self.files.items():
            (self.directory / name).write_bytes(value)
        self.snapshot = self.enterContext(patch("huggingface_hub.snapshot_download", return_value=str(self.directory)))
        self.api = self.enterContext(patch("huggingface_hub.HfApi"))
        self.api.return_value.model_info.return_value = SimpleNamespace(sha=self.directory.name, siblings=[
            SimpleNamespace(rfilename=name, size=len(value), lfs=SimpleNamespace(sha256=hashlib.sha256(value).hexdigest()))
            for name, value in self.files.items()
        ])
        def download(**kwargs):
            target = self.directory / kwargs["filename"]
            if target.is_symlink():
                target.unlink()
            target.write_bytes(self.files[kwargs["filename"]])
            return str(target)
        self.download = self.enterContext(patch("huggingface_hub.hf_hub_download", side_effect=download))
        self.report = Mock()
        self.log = Mock()

    def test_valid_cache_offline(self):
        self.assertEqual(models.prepare_model("small", self.report, self.log), str(self.directory))
        self.snapshot.assert_called_once_with("Systran/faster-whisper-small", local_files_only=True, token=False, allow_patterns=models.PATTERNS)
        self.api.assert_not_called()
        self.download.assert_not_called()

    def test_nested_links_are_readable(self):
        blob = self.root / "blob"
        blob.write_bytes(self.files["model.bin"])
        intermediate = self.root / "intermediate"
        model = self.directory / "model.bin"
        try:
            intermediate.symlink_to(blob)
            model.unlink()
            model.symlink_to(intermediate)
        except OSError as error:
            self.skipTest(f"Symlink permissions unavailable: {error}")
        self.assertTrue(models.readable_file(model, len(self.files["model.bin"])))
        self.assertEqual(models.prepare_model("small", self.report, self.log), str(self.directory))
        self.download.assert_not_called()

    def test_empty_model_repairs_only_model(self):
        (self.directory / "model.bin").write_bytes(b"")
        unrelated = self.root / "other-project.bin"
        unrelated.write_bytes(b"keep")
        self.assertEqual(models.prepare_model("small", self.report, self.log), str(self.directory))
        self.assertEqual(self.download.call_count, 1)
        kwargs = self.download.call_args.kwargs
        self.assertEqual(kwargs["filename"], "model.bin")
        self.assertEqual(kwargs["revision"], self.directory.name)
        self.assertIs(kwargs["token"], False)
        self.assertIs(kwargs["force_download"], True)
        self.assertEqual(unrelated.read_bytes(), b"keep")

    def test_missing_model_downloads_without_force(self):
        (self.directory / "model.bin").unlink()
        models.prepare_model("small", self.report, self.log)
        self.assertEqual(self.download.call_count, 1)
        self.assertFalse(self.download.call_args.kwargs["force_download"])

    def test_decoder_failure_recheck_validates_hash(self):
        (self.directory / "model.bin").write_bytes(b"x" * len(self.files["model.bin"]))
        models.prepare_model("small", self.report, self.log, recheck=True)
        self.assertEqual(self.download.call_count, 1)
        self.assertTrue(self.download.call_args.kwargs["force_download"])

    def test_download_returning_bad_data_is_an_error(self):
        (self.directory / "model.bin").write_bytes(b"")
        self.download.side_effect = None
        self.download.return_value = str(self.directory / "model.bin")
        with self.assertRaisesRegex(RuntimeError, "incompleto o inaccesible"):
            models.prepare_model("small", self.report, self.log)
        self.assertEqual(self.download.call_count, 1)

    def test_local_model_is_never_repaired_remotely(self):
        (self.directory / "model.bin").write_bytes(b"")
        with self.assertRaisesRegex(RuntimeError, "Modelo local incompleto"):
            models.prepare_model(str(self.directory), self.report, self.log, recheck=True)
        self.snapshot.assert_not_called()
        self.download.assert_not_called()

    def test_progress_reports_actual_bytes(self):
        bar = models.progress_class(self.report, "model.bin", 2, 4)(total=100, unit="B", initial=30)
        bar.update(70)
        bar.close()
        self.report.assert_any_call("downloading", "model.bin (2/4)", 30)
        self.report.assert_any_call("downloading", "model.bin (2/4)", 100)

    def test_cli_returns_error_and_logs_failure(self):
        with patch("nucleo.config.RUTA_DATOS", str(self.root)), patch("bootstrap.prefetch_speech_model", side_effect=RuntimeError("network unavailable")):
            self.assertEqual(app.main(["--descargar-modelo"]), 1)
        self.assertIn("network unavailable", (self.root / "model-download.log").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
