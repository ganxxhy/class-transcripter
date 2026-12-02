"""Optional CUDA pack contracts; no GPU or large downloads required."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from estudio.infrastructure.transcription.whisper import cuda_runtime as cuda
from estudio.infrastructure.transcription.engine import LocalTranscriber


class CudaRuntimeTests(unittest.TestCase):
    def test_platform_selection(self):
        self.assertEqual(cuda.system_key("win32", "AMD64"), "win32")
        self.assertEqual(cuda.system_key("linux", "x86_64"), "linux")
        self.assertIsNone(cuda.system_key("linux", "aarch64"))
        self.assertIsNone(cuda.system_key("darwin", "x86_64"))

    def test_metadata_must_match_pinned_hash_and_platform(self):
        spec = cuda.WHEELS["win32"][0]
        package, version, tag, digest = spec
        filename = f"{package.replace('-', '_')}-{version}-py3-none-{tag}.whl"
        url = f"https://files.pythonhosted.org/packages/{filename}"
        item = {"filename": filename, "digests": {"sha256": digest}, "size": 10, "url": url}
        opener = lambda *_a, **_kw: BytesIO(json.dumps({"urls": [item]}).encode())
        self.assertEqual(cuda.resolve_wheel(spec, opener), (filename, url, 10, digest))
        item["digests"]["sha256"] = "wrong"
        with self.assertRaises(RuntimeError):
            cuda.resolve_wheel(spec, opener)

    def test_archive_extraction_is_atomic_and_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cuda"
            buffer = BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                for library in cuda.REQUIRED_LIBRARIES["win32"]:
                    archive.writestr("nvidia/fake/bin/" + library, b"binary")
                archive.writestr("nvidia/fake/__init__.py", "raise RuntimeError('must not execute')")
                archive.writestr("../outside.dll", b"bad")
                archive.writestr("fake.dist-info/LICENSE.txt", "license")
            contents = buffer.getvalue()
            fake = ("test.whl", "https://files.pythonhosted.org/test.whl", len(contents), hashlib.sha256(contents).hexdigest())
            def fetch(name, url, size, digest, directory, log):
                self.assertEqual(hashlib.sha256(contents).hexdigest(), digest)
                (Path(directory) / name).write_bytes(contents)
            with patch.dict(cuda.WHEELS, {"win32": (object(),)}), patch.object(cuda, "resolve_wheel", return_value=fake), patch.object(cuda, "fetch_verified", side_effect=fetch), patch.object(cuda, "system_key", return_value="win32"):
                cuda.install_runtime(root, Mock())
                active = cuda.active_directory(root)
                self.assertTrue(active.is_dir())
                self.assertTrue((active / "nvidia/fake/bin/cublas64_12.dll").is_file())
                self.assertTrue((active / "fake.dist-info/LICENSE.txt").is_file())
                self.assertFalse((active / "nvidia/fake/__init__.py").exists())
                self.assertFalse((root / "outside.dll").exists())
                self.assertFalse(list(root.glob("cuda-stage-*")))

    def test_no_gpu_never_loads_libraries(self):
        with patch.object(cuda, "missing_libraries") as probe:
            self.assertFalse(cuda.status(Path("unused"), vendors=["intel"])["canInstall"])
        probe.assert_not_called()

    def test_explicit_cuda_startup_falls_back_to_cpu(self):
        with tempfile.TemporaryDirectory() as tmp, patch("estudio.infrastructure.transcription.engine.Transcriptor") as factory:
            gpu, cpu = Mock(), Mock()
            gpu.cargar.side_effect = RuntimeError("missing cublas")
            factory.side_effect = [gpu, cpu]
            backend = LocalTranscriber({"dispositivo": "cuda"}, tmp, Mock())
            backend.cargar()
            self.assertIs(backend.active, cpu)
            self.assertEqual(factory.call_args.args[0]["dispositivo"], "cpu")

    def test_cuda_inference_failure_keeps_cpu(self):
        with tempfile.TemporaryDirectory() as tmp, patch("estudio.infrastructure.transcription.engine.Transcriptor") as factory:
            gpu, cpu = Mock(device="cuda"), Mock(device="cpu")
            gpu.transcribir.side_effect = RuntimeError("device lost")
            cpu.transcribir.return_value = [{"texto": "ok"}]
            factory.side_effect = [gpu, cpu]
            backend = LocalTranscriber({"dispositivo": "cuda"}, tmp, Mock())
            self.assertEqual(backend.transcribir(np.zeros(16000), 0), [{"texto": "ok"}])
            self.assertIs(backend.active, cpu)
            self.assertIsNone(gpu.modelo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
