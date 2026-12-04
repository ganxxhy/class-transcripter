import sys
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from estudio.infrastructure.system import updates as a


class ActualizacionTests(unittest.TestCase):
    def setUp(self):
        a._cache = None
        self.data = {"schema": 1, "version": "1.2.1"}
        for platform, suffix in (("windows", "instalador.exe"), ("linux", "x86_64.AppImage")):
            self.data[platform] = {"url": f"https://github.com/{a.REPO}/releases/download/v1.2.1/Estudio-1.2.1-{suffix}",
                                   "sha256": hashlib.sha256(b"abc").hexdigest(), "size": 3}

    def test_stable_comparison_excludes_all_other_channels(self):
        self.assertTrue(a.es_mas_nueva('v1.5.0', '1.4.0'))
        self.assertTrue(a.es_mas_nueva('1.4.10', '1.4.9'))
        self.assertFalse(a.es_mas_nueva('1.4.0', '1.4.0'))
        self.assertFalse(a.es_mas_nueva('1.3.9', '1.4.0'))
        for version in ('1.5.0.dev1', '1.5.0rc1', '1.5.0a1', '1.5.0b1', '0.0.123', '0.0.0-dev', 'bad', '1.5.0+local'):
            with self.subTest(version=version):
                self.assertFalse(a.es_mas_nueva('2.0.0', version))
                self.assertFalse(a.es_mas_nueva(version, '1.4.0'))

    def test_fallback_rejects_nonstable_metadata(self):
        for release in ({'tag_name': 'v2.0.0rc1'}, {'tag_name': 'v2.0.0', 'prerelease': True},
                        {'tag_name': 'v2.0.0', 'draft': True}):
            with self.subTest(release=release), patch.object(a, '_registrar_error'), \
                    patch.object(a, '_get', side_effect=[ValueError(), release]):
                self.assertIsNone(a.buscar(forzar=True))

    def test_version_derivation(self):
        from estudio.versioning import ci_version, windows_version, is_stable
        self.assertEqual(ci_version('1.5.0.dev0', 123), '1.5.0.dev123')
        self.assertEqual(windows_version('1.5.0.dev123'), '1.5.0.0')
        self.assertEqual(windows_version('1.5.0'), '1.5.0.0')
        self.assertTrue(is_stable('1.5.0'))
        for source, number in (('1.5.0', 1), ('0.0.0.dev0', 1), ('1.5.0.dev1', 1), ('1.5.0.dev0', 'bad'), ('1.5.0.dev0', 0)):
            with self.subTest(source=source, number=number), self.assertRaises(ValueError):
                ci_version(source, number)
        with self.assertRaises(ValueError):
            windows_version('65536.0.0')

    def test_manifest_and_cache(self):
        with patch.object(a, "_get", return_value=self.data) as get:
            self.assertEqual(a.buscar()["version"], "1.2.1")
            self.assertEqual(a.buscar()["tamano"], 3)
            get.assert_called_once_with(a.MANIFEST)

    def test_platform(self):
        for linux in (True, False):
            with patch.object(a, "ES_LINUX", linux):
                self.assertEqual(a._manifest_info(self.data)["instalador"], self.data["linux" if linux else "windows"]["url"])

    def test_fallback(self):
        with patch.object(a, "_registrar_error"), patch.object(a, "_get", side_effect=[ValueError(), {"tag_name": "v1.2.0"}]):
            self.assertEqual(a.buscar()["version"], "1.2.0")

    def test_rate_limit(self):
        with patch.object(a, "_registrar_error"), patch.object(a, "_get", side_effect=HTTPError(a.API, 403, "rate limit", {}, None)):
            self.assertIsNone(a.buscar())
            self.assertIn("limitado", a.ultimo_error)

    def test_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "installer"
            p.write_bytes(b"abc")
            info = a._manifest_info(self.data)
            a._verificar_descarga(p, info)
            p.write_bytes(b"xyz")
            with self.assertRaises(RuntimeError):
                a._verificar_descarga(p, info)

    def test_windows_installer_launch(self):
        with patch.object(a.sys, "frozen", False, create=True), patch.object(a.subprocess, "Popen") as launch:
            a.launch_windows_installer("updates/installer.exe", "updates/install.log")
            args, kwargs = launch.call_args
            self.assertIn("/LOG=updates/install.log", args[0])
            self.assertEqual(kwargs["cwd"], "updates")
            self.assertEqual(kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"], "1")

    def test_installer_early_failure(self):
        from unittest.mock import Mock
        process = Mock()
        process.wait.return_value = 5
        with self.assertRaisesRegex(RuntimeError, "5"):
            a.check_installer_start(process)
        process.wait.side_effect = a.subprocess.TimeoutExpired("installer", 5)
        a.check_installer_start(process)


if __name__ == "__main__":
    unittest.main()
