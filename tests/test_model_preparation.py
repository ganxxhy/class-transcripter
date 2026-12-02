"""Model preparation, selective recovery and download reporting without network or GPU."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from estudio.infrastructure.transcription.models import model_download as models
from estudio import app


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cache = self.root / "owned-cache"
        self.enterContext(patch("estudio.infrastructure.transcription.models.model_cache.current_cache", side_effect=lambda **kw: self.cache))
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
        self.sleep = self.enterContext(patch.object(models.time, "sleep"))

    def test_valid_cache_offline(self):
        self.assertEqual(models.prepare_model("small", self.report, self.log), str(self.directory))
        self.snapshot.assert_called_once_with("Systran/faster-whisper-small", cache_dir=str(self.cache), local_files_only=True, token=False, allow_patterns=models.PATTERNS)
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

    def test_validation_uses_open_handle_not_path_stat(self):
        target = self.directory / "config.json"
        with patch.object(Path, "stat", return_value=SimpleNamespace(st_size=999)):
            self.assertTrue(models.readable_file(target, len(self.files["config.json"])))
        self.assertIn("tamaño leído: 2 bytes; esperado: 999", models.file_problem(target, 999))
        self.assertIn("SHA-256", models.file_problem(target, 2, "0" * 64))

    def test_inaccessible_file_reports_error_type(self):
        with patch.object(Path, "open", side_effect=PermissionError(13, "private path")):
            result = models.file_problem(self.directory / "config.json", 2)
        self.assertIn("PermissionError", result)
        self.assertNotIn("private path", result)

    def test_first_config_check_recovers_without_forced_download(self):
        config = self.directory / "config.json"
        (self.directory / "model.bin").unlink()
        original = models.file_problem
        checked = 0

        def temporary_failure(path, size=None, digest=None):
            nonlocal checked
            if path == config and size is not None:
                checked += 1
                if checked <= 2:
                    return "PermissionError (errno=13, winerror=32)"
            return original(path, size, digest)

        with patch.object(models, "file_problem", side_effect=temporary_failure):
            self.assertEqual(models.prepare_model("small", self.report, self.log), str(self.directory))
        self.assertEqual(checked, 3)
        self.assertEqual(self.download.call_count, 1)
        self.assertEqual(self.download.call_args.kwargs["filename"], "model.bin")
        self.assertEqual(self.sleep.call_count, 2)

    def test_post_download_validation_waits_without_redownload(self):
        (self.directory / "model.bin").unlink()
        original = models.file_problem
        checked = 0

        def temporary_failure(path, size=None, digest=None):
            nonlocal checked
            if path.name == "model.bin" and self.download.called and size is not None:
                checked += 1
                if checked <= 2:
                    return "PermissionError (errno=13, winerror=32)"
            return original(path, size, digest)

        with patch.object(models, "file_problem", side_effect=temporary_failure):
            self.assertEqual(models.prepare_model("small", self.report, self.log), str(self.directory))
        self.assertEqual(checked, 3)
        self.assertEqual(self.download.call_count, 1)
        self.assertEqual(self.sleep.call_count, 2)

    def test_grace_period_is_bounded_and_hash_mismatch_not_ignored(self):
        target = self.directory / "config.json"
        with patch.object(models, "file_problem", return_value="temporary error") as check:
            self.assertEqual(models.settled_file_problem(target, 2), "temporary error")
        self.assertEqual(check.call_count, 5)
        self.assertEqual(self.sleep.call_count, 4)
        self.sleep.reset_mock()
        self.assertEqual(models.settled_file_problem(target, 2, "0" * 64), "SHA-256 no coincide")
        self.sleep.assert_not_called()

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
        with patch("estudio.config.settings.RUTA_DATOS", str(self.root)), patch("estudio.bootstrap.prefetch_speech_model", side_effect=RuntimeError("network unavailable")):
            self.assertEqual(app.main(["--descargar-modelo"]), 1)
        self.assertIn("network unavailable", (self.root / "model-download.log").read_text(encoding="utf-8"))


class PrivateStorageTests(unittest.TestCase):
    def setUp(self):
        from estudio.infrastructure.transcription.models import model_storage
        self.storage = model_storage
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.data = self.root / "app-data"
        self.settings = {"modelo_whisper": "large-v3"}
        self.cache = model_storage.private_cache(self.data, self.settings, create=True)

    def make_model(self, alias, digest):
        repo = self.cache / ("models--Systran--faster-whisper-" + alias)
        snap = repo / "snapshots" / (digest * 40)
        snap.mkdir(parents=True)
        for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt"):
            (snap / name).write_bytes(b"valid")
        (repo / "refs").mkdir()
        (repo / "refs" / "main").write_text(digest * 40, encoding="utf-8")
        return repo

    def test_private_locations_are_separated_and_unowned_cache_rejected(self):
        shared = self.root / "custom"
        a = self.storage.private_cache(self.data, {"whisper_cache_parent": str(shared)}, create=True)
        b = self.storage.private_cache(self.root / "other-app", {"whisper_cache_parent": str(shared)}, create=True)
        self.assertNotEqual(a, b)
        unexpected = self.root / "unexpected" / "whisper-cache"
        unexpected.mkdir(parents=True)
        (unexpected / "keep").write_text("keep", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.storage.private_cache(unexpected.parent, {}, create=True)
        self.assertTrue((unexpected / "keep").is_file())

    def test_inventory_and_official_removal_protect_loaded_and_selected(self):
        small = self.make_model("small", "a")
        large = self.make_model("large-v3", "b")
        tiny = self.make_model("tiny", "c")
        unrelated = self.root / "global-cache"
        unrelated.mkdir()
        (unrelated / "keep").write_text("keep", encoding="utf-8")
        info = self.storage.inventory(self.data, self.settings, "small")
        self.assertEqual(len(info["models"]), 3)
        self.assertGreater(info["totalBytes"], 0)
        for alias in ("small", "large-v3"):
            with self.assertRaises(ValueError):
                self.storage.remove_model(self.data, self.settings, "Systran/faster-whisper-" + alias, "small")
        self.storage.remove_model(self.data, self.settings, "Systran/faster-whisper-tiny", "small")
        self.assertFalse(tiny.exists())
        self.assertTrue(small.exists() and large.exists() and (unrelated / "keep").exists())

    def test_incomplete_cleanup_does_not_remove_completed_models(self):
        repo = self.make_model("small", "a")
        blobs = repo / "blobs"
        blobs.mkdir()
        (blobs / "download.incomplete").write_bytes(b"partial")
        complete = repo / "snapshots" / ("a" * 40) / "model.bin"
        self.assertEqual(self.storage.clean_incomplete(self.data, self.settings), 1)
        self.assertTrue(complete.is_file())
        self.assertFalse((blobs / "download.incomplete").exists())

    def test_import_materializes_snapshot_and_preserves_global_cache(self):
        from huggingface_hub import snapshot_download
        source = self.root / "global"
        repo = self.make_model("tiny", "c")
        snapshot = repo / "snapshots" / ("c" * 40)
        source.mkdir()
        original = source / repo.name
        repo.rename(original)
        outside = source / "blobs"
        outside.mkdir()
        blob = outside / "model-data"
        blob.write_bytes(b"complete model")
        source_snapshot = original / "snapshots" / snapshot.name
        (source_snapshot / "model.bin").unlink()
        # Hardlinks exercise the shared cache path without Windows symlink privileges.
        os.link(blob, source_snapshot / "model.bin")
        result = self.storage.import_cache(self.data, self.settings, source)
        self.assertEqual(result, {"copied": 1, "skipped": 0, "incomplete": 0})
        imported = Path(snapshot_download("Systran/faster-whisper-tiny", cache_dir=self.cache,
                                          local_files_only=True))
        self.assertEqual((imported / "model.bin").read_bytes(), b"complete model")
        self.assertFalse((imported / "model.bin").samefile(blob))
        self.assertFalse((source / ".estudio-maintenance.lock").exists())
        self.assertEqual(self.storage.import_cache(self.data, self.settings, source)["skipped"], 1)
        self.storage.remove_model(self.data, self.settings, "Systran/faster-whisper-tiny")
        self.assertTrue(blob.exists() and (source_snapshot / "model.bin").exists())

    def test_import_rejects_incomplete_destination_and_keeps_source(self):
        import shutil
        repo = self.make_model("tiny", "a")
        source = self.root / "global"
        source.mkdir()
        shutil.copytree(repo, source / repo.name)
        (repo / "snapshots" / ("a" * 40) / "model.bin").unlink()
        with self.assertRaises(RuntimeError):
            self.storage.import_cache(self.data, self.settings, source)
        self.assertTrue((source / repo.name / "snapshots" / ("a" * 40) / "model.bin").is_file())

    def test_migration_copies_owned_models_and_keeps_previous_cache(self):
        repo = self.make_model("tiny", "a")
        new_settings = {**self.settings, "whisper_cache_parent": str(self.root / "external")}
        result = self.storage.import_cache(self.data, new_settings, self.cache)
        self.assertEqual(result["copied"], 1)
        self.assertTrue(repo.is_dir())
        self.assertTrue((self.storage.private_cache(self.data, new_settings) / repo.name).is_dir())

    def test_shared_blob_cleanup_is_scoped_and_conservative(self):
        shared = self.cache / "blobs" / "aa"
        shared.mkdir(parents=True)
        (shared.parent / ".huggingface-shared-blobs").write_text("1")
        def blob(suffix, reference):
            path = shared / ("aa" + suffix * 62)
            path.write_bytes(b"model")
            path.with_suffix(".refs").write_text(reference + "\n")
            return path
        path = "models--Systran--faster-whisper-tiny/blobs/" + "b" * 64
        stale = blob("a", path)
        live_path = self.cache / path.replace("tiny", "small")
        live_path.parent.mkdir(parents=True)
        live_path.write_bytes(b"referenced")
        live = blob("b", path.replace("tiny", "small"))
        ambiguous = blob("c", "../../other")
        hardlinked = blob("d", path)
        os.link(hardlinked, self.root / "external-link")
        self.assertEqual(self.storage.prune_shared_blobs(self.data, self.settings), 1)
        self.assertFalse(stale.exists() or stale.with_suffix(".refs").exists())
        self.assertTrue(all(p.exists() for p in (live, ambiguous, hardlinked)))

    def test_accelerator_cleanup_protects_configured_and_running_engines(self):
        from estudio.infrastructure.transcription.vulkan import models as vulkan_models
        from estudio.infrastructure.transcription.openvino import models as openvino_models
        vulkan = self.data / "vulkan"
        vulkan.mkdir(parents=True)
        model = vulkan / vulkan_models.TURBO
        model.write_bytes(b"partial")
        manual = vulkan / "ggml-custom.bin"
        manual.write_bytes(b"manual")
        ov = self.data / "openvino" / openvino_models.MODEL_DIRECTORY
        ov.mkdir(parents=True)
        model_file = ov / openvino_models.REQUIRED_MODEL_FILES[0]
        model_file.write_bytes(b"partial")
        runtime = ov.parent / "runtime"
        runtime.mkdir()
        cpu = {"dispositivo": "cpu"}
        rows = self.storage.accelerator_inventory(self.data, cpu, {"dispositivo": "vulkan"})
        self.assertTrue(next(r for r in rows if r["engine"] == "Vulkan")["protected"])
        with self.assertRaises(ValueError):
            self.storage.remove_accelerator_model(self.data, cpu, "vulkan:" + model.name, cpu, "vulkan")
        with self.assertRaises(ValueError):
            self.storage.remove_accelerator_model(self.data, {}, "openvino:official")
        self.storage.remove_accelerator_model(self.data, cpu, "vulkan:" + model.name, cpu)
        self.storage.remove_accelerator_model(self.data, cpu, "openvino:official", cpu)
        self.assertFalse(model.exists() or model_file.exists())
        self.assertTrue(runtime.is_dir() and manual.is_file())

    def test_storage_overview_includes_external_cache(self):
        settings = {**self.settings, "whisper_cache_parent": str(self.root / "external")}
        external = self.storage.private_cache(self.data, settings, create=True)
        (external / "example").write_bytes(b"cache")
        info = self.storage.storage_overview(self.data, settings)
        self.assertEqual(info["path"], str(self.data))
        self.assertIn("Faster Whisper (ubicación personalizada)", [r["name"] for r in info["categories"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
