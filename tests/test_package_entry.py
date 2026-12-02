"""Package entry points, resource layout and persistent path compatibility."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
sys.path.insert(0, str(SOURCE))
from estudio import paths


class PackageEntryTests(unittest.TestCase):
    def run_python(self, args, home, **environment):
        env = {k: v for k, v in os.environ.items() if k not in
               {"AGENTE_CLASES_DATOS", "APPIMAGE", "XDG_CONFIG_HOME", "XDG_DATA_HOME"}}
        env.update(HOME=str(home), USERPROFILE=str(home), PYTHONPATH=str(SOURCE))
        env.update(environment)
        return subprocess.run([sys.executable, *args], cwd=home, env=env,
                              capture_output=True, text=True, timeout=30, check=True)

    def test_import_has_no_initialization_side_effects(self):
        with tempfile.TemporaryDirectory() as home:
            self.run_python(["-c", "import sys, estudio; assert 'estudio.config.settings' not in sys.modules; assert 'estudio.nucleo.config' not in sys.modules; assert 'PySide6' not in sys.modules"], home)
            self.assertFalse(list(Path(home).iterdir()))

    def test_source_data_paths_unchanged_outside_checkout(self):
        with tempfile.TemporaryDirectory() as home:
            code = "import json; from estudio.config import settings as config; print(json.dumps([config.RAIZ, config.RUTA_CONFIG, config.RUTA_DATOS]))"
            result = self.run_python(["-c", code], home)
            self.assertEqual(list(map(Path, json.loads(result.stdout))), [ROOT / "agente", ROOT / "agente/config.json", ROOT / "agente/datos"])
            profile = Path(home) / "isolated profile"
            result = self.run_python(["-c", code], home, AGENTE_CLASES_DATOS=str(profile))
            self.assertEqual(list(map(Path, json.loads(result.stdout))), [profile, profile / "config.json", profile / "datos"])

    def test_module_and_legacy_mcp_entry_points_share_protocol(self):
        with tempfile.TemporaryDirectory() as home:
            msg = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}})
            replies = []
            for i, args in enumerate((["-m", "estudio", "--mcp"], [str(ROOT / "agente/app.py"), "--mcp"], [str(ROOT / "agente/mcp_servidor.py")])):
                env = {**os.environ, "PYTHONPATH": str(SOURCE), "AGENTE_CLASES_DATOS": str(Path(home) / str(i))}
                result = subprocess.run([sys.executable, *args], input=msg + "\n", cwd=home, env=env, capture_output=True, text=True, check=True, timeout=30)
                replies.append(json.loads(result.stdout))
            self.assertEqual(replies[0], replies[1])
            self.assertEqual(replies[0], replies[2])
            self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "agente_clases")

    def test_installed_package_commands_and_resources(self):
        from estudio.desktop_qt.desktop_integration import login_command
        self.assertEqual(paths.source_checkout(), ROOT)
        self.assertEqual(paths.source_command(), [sys.executable, str(ROOT / "agente/app.py")])
        with tempfile.TemporaryDirectory() as directory, patch.object(paths, "PACKAGE_ROOT", Path(directory) / "site-packages/estudio"):
            self.assertIsNone(paths.source_checkout())
            self.assertEqual(paths.source_command(), [sys.executable, "-m", "estudio"])
            self.assertEqual(login_command(paths.desktop_script())[1:3], ["-m", "estudio"])
        for path in ("config.ejemplo.json", "desktop_qt/Main.qml", "desktop_qt/Setup.qml", "desktop_qt/ScrollEdgeFade.qml", "desktop_qt/icons/sun.svg", "fonts/Figtree.ttf", "fonts/Figtree-OFL.txt"):
            self.assertTrue((paths.PACKAGE_ROOT / path).is_file(), path)

    def test_build_configuration_uses_canonical_package(self):
        workflow = (ROOT / ".github/workflows/compilar.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count('"src/**"'), 2)
        self.assertEqual(workflow.count('"pyproject.toml"'), 2)
        self.assertEqual(workflow.count("--paths src"), 3)
        for resource in ("desktop_qt/Main.qml", "desktop_qt/Setup.qml", "desktop_qt/ScrollEdgeFade.qml", "fonts"):
            for sep in (";", ":"):
                destination = "estudio/fonts" if resource == "fonts" else "estudio/desktop_qt"
                self.assertIn(f'src/estudio/{resource}{sep}{destination}', workflow)
        self.assertEqual(workflow.count("--hidden-import estudio.version"), 2)
        self.assertEqual(workflow.count("cache-dependency-path: pyproject.toml"), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
