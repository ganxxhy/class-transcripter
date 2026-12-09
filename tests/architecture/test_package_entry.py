"""Package entry points, resource layout and persistent path compatibility."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src"
sys.path.insert(0, str(SOURCE))
from estudio import paths


class PackageEntryTests(unittest.TestCase):
    def run_python(self, args, home, **environment):
        env = {k: v for k, v in os.environ.items() if k not in
               {"AGENTE_CLASES_DATOS", "ESTUDIO_TEMP_SESSION", "APPIMAGE", "XDG_CONFIG_HOME", "XDG_DATA_HOME"}}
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
            profile = paths.development_profile(ROOT)
            self.assertEqual(list(map(Path, json.loads(result.stdout))), [profile, profile / "config.json", profile / "datos"])
            profile = Path(home) / "isolated profile"
            result = self.run_python(["-c", code], home, AGENTE_CLASES_DATOS=str(profile))
            self.assertEqual(list(map(Path, json.loads(result.stdout))), [profile, profile / "config.json", profile / "datos"])

    def test_cli_development_profile_is_persistent_by_default(self):
        with tempfile.TemporaryDirectory() as home:
            code = """import json, os
from estudio.app import prepare_environment
prepare_environment(['--weather', 'storm'])
from estudio.config import settings as config
print(json.dumps([config.RAIZ, config.RUTA_PUNTERO, os.environ['ESTUDIO_WEATHER_OVERRIDE']]))
"""
            for _ in range(2):
                result = self.run_python(['-c', code], home, TEMP=home, TMP=home, TMPDIR=home)
                root, pointer, forced = json.loads(result.stdout)
                self.assertEqual(Path(root), paths.development_profile(ROOT))
                self.assertEqual(Path(pointer), Path(home) / '.agente-clases.json')
                self.assertEqual(forced, 'storm')
            explicit = Path(home) / 'explicit'
            result = self.run_python(['-c', code], home, AGENTE_CLASES_DATOS=str(explicit))
            root, pointer, _ = json.loads(result.stdout)
            self.assertEqual(Path(root), explicit)
            self.assertEqual(Path(pointer), Path(home) / '.agente-clases.json')
            self.assertFalse((Path(home) / '.agente-clases.json').exists())

    def test_persistent_override_preserves_historical_pointer(self):
        with tempfile.TemporaryDirectory() as home:
            pointer = Path(home) / '.agente-clases.json'
            original = '{"carpeta": "legacy", "extra": "preserve"}'
            pointer.write_text(original, encoding='utf-8')
            code = """import os, sys
from pathlib import Path
from unittest.mock import patch
with patch('tempfile.gettempdir', side_effect=FileNotFoundError('no TEMP')):
    from estudio.config import settings
    pointer = Path(settings.RUTA_PUNTERO)
    assert pointer == Path.home() / '.agente-clases.json'
    assert pointer.read_text(encoding='utf-8') == '{"carpeta": "legacy", "extra": "preserve"}'
    assert 'estudio.infrastructure.system.temporary_profiles' not in sys.modules
"""
            self.run_python(['-c', code], home, AGENTE_CLASES_DATOS=str(Path(home) / 'persistent'))
            self.assertEqual(pointer.read_text(encoding='utf-8'), original)

    def test_normal_source_and_installed_launch_do_not_resolve_temp(self):
        code = """import sys
from unittest.mock import patch
from estudio import app
from estudio.runtime_contract import SETUP_RESTART_EXIT_CODE
if sys.argv[1] == 'installed':
    sys.frozen = True
    sys._MEIPASS = str(__import__('pathlib').Path.home())
with patch('tempfile.gettempdir', side_effect=FileNotFoundError('no TEMP')) as temp, \
        patch('estudio.presentation.desktop.launch.run', return_value=0) as run:
    assert app.main([]) == 0
    run.assert_called_once_with([])
    temp.assert_not_called()
with patch('tempfile.gettempdir', side_effect=FileNotFoundError('no TEMP')) as temp, \
        patch('estudio.presentation.desktop.launch.run', return_value=SETUP_RESTART_EXIT_CODE), \
        patch('estudio.presentation.desktop.update_dialog.launch_app') as restart:
    assert app.main([]) == 0
    restart.assert_called_once_with('--setup')
    temp.assert_not_called()
assert 'estudio.infrastructure.system.temporary_profiles' not in sys.modules
"""
        with tempfile.TemporaryDirectory() as home:
            for mode in ('source', 'installed'):
                with self.subTest(mode=mode):
                    self.run_python(['-c', code, mode], home)

    def test_development_profile_preserves_legacy_data_and_cache_owner(self):
        from estudio.infrastructure.transcription.models import model_cache
        with tempfile.TemporaryDirectory() as home:
            # Windows TEMP can use an NTFS short-name alias. Use canonical paths
            # for the private cache, whose link checks intentionally reject aliases.
            home = Path(home).resolve()
            checkout = home / "checkout"
            package = checkout / "src/estudio"
            package.mkdir(parents=True)
            (checkout / "pyproject.toml").touch()
            canonical = checkout / ".estudio-data"
            legacy = checkout / "agente"
            with patch.object(paths, "PACKAGE_ROOT", package):
                self.assertEqual(paths.source_checkout(), checkout)
                self.assertEqual(paths.development_profile(checkout), canonical)
                self.assertFalse(canonical.exists())
                legacy.mkdir()
                # Old scripts or an old virtual environment alone do not define a profile.
                (legacy / ".venv").mkdir()
                self.assertEqual(paths.development_profile(checkout), canonical)
                draft = legacy / "setup-draft.json"
                draft.write_text("{}", encoding="utf-8")
                self.assertEqual(paths.development_profile(checkout), legacy)
                draft.unlink()
                config = legacy / "config.json"
                data = legacy / "datos"
                data.mkdir()
                cache_settings = {"whisper_cache_parent": str(home / "models")}
                config.write_text(json.dumps({"ajustes": cache_settings}), encoding="utf-8")
                cache = model_cache.private_cache(data, cache_settings, create=True)
                owner = (cache / model_cache.MARKER).read_bytes()
                original = config.read_bytes()
                selected = paths.development_profile(checkout)
                self.assertEqual(selected, legacy)
                self.assertEqual(model_cache.private_cache(selected / "datos", cache_settings), cache)
                self.assertEqual((cache / model_cache.MARKER).read_bytes(), owner)
                self.assertEqual(config.read_bytes(), original)
                self.assertFalse(canonical.exists())
                # If both profiles exist, a configured canonical profile wins.
                canonical.mkdir()
                (canonical / "config.json").write_text("{}", encoding="utf-8")
                self.assertEqual(paths.development_profile(checkout), canonical)
                self.assertEqual(config.read_bytes(), original)

    def test_source_registration_uses_module_without_activating_integration(self):
        from estudio.integrations.mcp import registration
        from estudio.infrastructure.system.login_registration import login_command
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("APPIMAGE", None)
            os.environ.pop("AGENTE_CLASES_DATOS", None)
            self.assertEqual(registration.entrada(), {"command": sys.executable, "args": ["-m", "estudio", "--mcp"]})
            self.assertEqual(login_command(paths.desktop_script())[1:], ["-m", "estudio", "--desktop-autostart"])
        self.assertFalse((ROOT / "agente/app.py").is_file())
        self.assertFalse((ROOT / "agente/mcp_servidor.py").is_file())
        self.assertFalse((ROOT / "agente/requirements.txt").is_file())
        self.assertFalse((paths.PACKAGE_ROOT / "nucleo/__init__.py").is_file())

    def test_module_and_packaging_mcp_entry_points_share_protocol(self):
        with tempfile.TemporaryDirectory() as home:
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "ping"},
            ]
            messages = "".join(json.dumps(msg) + "\n" for msg in requests)
            replies = []
            entries = (["-m", "estudio", "--mcp"],
                       [str(ROOT / "packaging/entrypoints/desktop.py"), "--mcp"],
                       [str(ROOT / "packaging/entrypoints/mcp.py")])
            for i, args in enumerate(entries):
                env = {**os.environ, "PYTHONPATH": str(SOURCE), "AGENTE_CLASES_DATOS": str(Path(home) / str(i))}
                result = subprocess.run([sys.executable, *args], input=messages, cwd=home, env=env, capture_output=True, text=True, check=True, timeout=30)
                replies.append([json.loads(line) for line in result.stdout.splitlines()])
            self.assertTrue(all(reply == replies[0] for reply in replies))
            self.assertEqual(replies[0][0]["result"]["serverInfo"]["name"], "agente_clases")
            tools = replies[0][1]["result"]["tools"]
            self.assertEqual([tool["name"] for tool in tools], ["estado", "listar_clases", "leer_clase", "guardar_resumen", "marcar_estado_resumen", "mover_clase", "borrar_clase"])
            self.assertTrue(tools[-1]["annotations"]["destructiveHint"])
            self.assertEqual(replies[0][2]["result"], {})

    def test_installed_package_commands_and_resources(self):
        from estudio.presentation.desktop.desktop_integration import login_command
        self.assertEqual(paths.source_checkout(), ROOT)
        self.assertEqual(paths.source_command(), [sys.executable, "-m", "estudio"])
        with tempfile.TemporaryDirectory() as directory, patch.object(paths, "PACKAGE_ROOT", Path(directory) / "site-packages/estudio"):
            self.assertIsNone(paths.source_checkout())
            self.assertEqual(paths.source_command(), [sys.executable, "-m", "estudio"])
            self.assertEqual(login_command(paths.desktop_script())[1:3], ["-m", "estudio"])
        for path in ("config.ejemplo.json", "presentation/desktop/Main.qml", "presentation/desktop/Setup.qml", "presentation/desktop/setup_pages/AppearancePage.qml", "presentation/desktop/setup_widgets/Choice.qml", "presentation/desktop/ScrollEdgeFade.qml", "presentation/desktop/controls/JCombo.qml", "presentation/desktop/pages/StatisticsPage.qml", "presentation/desktop/pages/HomePage.qml", "presentation/desktop/pages/RecordingPage.qml", "presentation/desktop/pages/LibraryPage.qml", "presentation/desktop/pages/SchedulePage.qml", "presentation/desktop/pages/SettingsPage.qml", "presentation/desktop/widgets/JDialog.qml", "presentation/desktop/widgets/ConfirmationDialog.qml", "presentation/desktop/widgets/DayArc.qml", "presentation/desktop/widgets/Card.qml", "presentation/desktop/icons/sun.svg", "fonts/Figtree.ttf", "fonts/Figtree-OFL.txt"):
            self.assertTrue((paths.PACKAGE_ROOT / path).is_file(), path)

    def test_view_models_load_without_qt_or_infrastructure(self):
        code = """import sys
from datetime import datetime
from estudio.presentation.desktop.models import classes, dashboard, documents, formatting, statistics, tasks
cfg = {"asignaturas": [], "horario": [], "perfil": {}, "ajustes": {"jornada_sky_city": "Zaragoza"}}
view = dashboard.dashboard(cfg, [], set(), datetime(2026, 12, 2, 12))
assert view["classes"] == [] and view["statisticsOverview"]["classCount"] == 0
assert classes.class_state({})["status"] == "Pendiente"
assert documents.printable_html("<img>").find("&lt;img&gt;") >= 0
assert formatting.duration(3660) == "1 h 01 min"
assert statistics.statistics_range(cfg) == "28d"
assert tasks.task_date_bucket(None, datetime(2026, 12, 2).date()) == "undated"
assert not any(n.startswith(("PySide6", "estudio.infrastructure", "estudio.config", "estudio.nucleo")) for n in sys.modules)
"""
        with tempfile.TemporaryDirectory() as home:
            self.run_python(["-c", code], home)
            self.assertFalse(list(Path(home).iterdir()))

    def test_desktop_resource_layout_and_canonical_module(self):
        from estudio.presentation import desktop
        directory = Path(desktop.__file__).resolve().parent
        self.assertEqual(directory, paths.PACKAGE_ROOT / "presentation/desktop")
        self.assertFalse((directory / "data.py").exists())
        self.assertEqual({p.name for p in directory.glob("*.qml")}, {
            "ActivityPanel.qml", "Chevron.qml", "Main.qml", "ScrollEdgeFade.qml",
            "Setup.qml", "SkyPreferences.qml", "SkyScene.qml", "ThemeTransition.qml"})

    def test_build_configuration_uses_canonical_package(self):
        workflow = (ROOT / ".github/workflows/compilar.yml").read_text(encoding="utf-8")
        self.assertEqual(workflow.count('"src/**"'), 2)
        self.assertEqual(workflow.count('"pyproject.toml"'), 2)
        self.assertEqual(workflow.count("--paths src"), 3)
        for resource in ("presentation/desktop/Main.qml", "presentation/desktop/Setup.qml", "presentation/desktop/ScrollEdgeFade.qml", "fonts"):
            for sep in (";", ":"):
                destination = "estudio/fonts" if resource == "fonts" else "estudio/presentation/desktop"
                self.assertIn(f'src/estudio/{resource}{sep}{destination}', workflow)
        for folder in ("controls", "widgets", "pages", "setup_pages", "setup_widgets"):
            for sep in (";", ":"):
                self.assertIn(f'src/estudio/presentation/desktop/{folder}{sep}estudio/presentation/desktop/{folder}', workflow)
        self.assertEqual(workflow.count("--hidden-import estudio.version"), 2)
        self.assertEqual(workflow.count("cache-dependency-path: pyproject.toml"), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
