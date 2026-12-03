"""One desktop launcher, with migration from the retired local Hub shortcut."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from estudio.infrastructure.system import linux_desktop
from estudio.presentation.desktop.launch import requested_page


class HubLauncherTests(unittest.TestCase):
    def test_install_refresh_and_uninstall(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {
                "XDG_DATA_HOME": directory + "/data",
                "XDG_CONFIG_HOME": directory + "/config",
                "APPIMAGE": directory + "/Estudio AppImage",
            }):
                paths = linux_desktop._paths()
                legacy = [Path(paths[key]) for key in ("hub_launcher", "hub_icon")]
                for path in legacy:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("old", encoding="utf-8")
                linux_desktop.install(autostart=False)
                launcher = Path(paths["launcher"])
                self.assertIn("Name=Estudio\n", launcher.read_text(encoding="utf-8"))
                self.assertTrue(all(not path.exists() for path in legacy))
                self.assertFalse(Path(paths["autostart"]).exists())
                # Refresh removes old shortcuts even if the primary launcher is already correct.
                for path in legacy:
                    path.write_text("old", encoding="utf-8")
                linux_desktop.refresh_if_stale()
                self.assertTrue(all(not path.exists() for path in legacy))
                self.assertTrue(launcher.exists())
                linux_desktop.uninstall()
                self.assertTrue(all(not Path(p).exists() for p in paths.values()))

    def test_refresh_preserves_autostart(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
            "XDG_DATA_HOME": directory + "/data", "XDG_CONFIG_HOME": directory + "/config",
            "APPIMAGE": directory + "/Estudio.AppImage",
        }):
            linux_desktop.install(autostart=True)
            paths = linux_desktop._paths()
            old = Path(paths["hub_launcher"])
            old.write_text("old", encoding="utf-8")
            with patch.dict(os.environ, {"APPIMAGE": directory + "/New Estudio.AppImage"}):
                linux_desktop.refresh_if_stale()
                self.assertIn("New Estudio.AppImage", Path(paths["launcher"]).read_text(encoding="utf-8"))
                self.assertIn("--desktop-autostart", Path(paths["autostart"]).read_text(encoding="utf-8"))
            self.assertFalse(old.exists())

    def test_windows_shortcut_contract(self):
        installer = (ROOT / "packaging" / "windows" / "installer.iss").read_text(encoding="utf-8")
        icons = installer.split("[Icons]", 1)[1].split("[Run]", 1)[0]
        self.assertNotIn("Estudio Hub", icons)
        self.assertNotIn('Parameters: "--hub"', icons)
        self.assertIn(r'{userprograms}\Estudio Hub.lnk', installer)
        self.assertIn(r'{userdesktop}\Estudio Hub.lnk', installer)
        self.assertEqual(requested_page(["--hub"]), "Clases")
        self.assertNotIn('Tasks: inicio', installer)
        self.assertIn('Parameters: "--quitar-inicio"', installer)


if __name__ == "__main__":
    unittest.main()
