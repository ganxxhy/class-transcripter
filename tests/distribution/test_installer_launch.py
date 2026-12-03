"""Packaging contract checks; the real Windows smoke lives in CI."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]


class InstallerLaunchContract(unittest.TestCase):
    def test_installer_preserves_guard_and_delegates_both_launches(self):
        installer = (ROOT / "packaging/windows/installer.iss").read_text(encoding="utf-8")
        self.assertIn("PrivilegesRequired=lowest", installer)
        self.assertIn("RedirectionGuard=yes", installer)
        run = installer.split("[Run]", 1)[1].split("[UninstallRun]", 1)[0]
        entries = [line for line in run.splitlines() if line.startswith("Filename:")]
        self.assertEqual(len(entries), 3)
        self.assertTrue(all("EstudioLauncher.exe" in line for line in entries))
        self.assertIn("postinstall nowait skipifsilent", entries[0])
        self.assertIn("WizardSilent and not IsSmokeInstall", entries[1])
        self.assertIn("WizardSilent and IsInstallerWhisperSmoke", entries[2])

    def test_broker_is_scoped_to_the_installed_app(self):
        source = (ROOT / "packaging/native/windows-launcher/launcher.cpp").read_text(encoding="utf-8")
        for required in ("CLSID_ShellWindows", "SWC_DESKTOP", "SID_STopLevelBrowser",
                         "IShellDispatch2", "GetModuleFileNameW", "AgenteClases.exe"):
            self.assertIn(required, source)
        self.assertNotIn("CreateProcess(", source)
        self.assertNotIn("CreateProcessW(", source)
        self.assertIn(".installer-whisper-smoke", source)

    def test_compiler_version_parser_accepts_real_iscc_banner(self):
        workflow = (ROOT / ".github/workflows/compilar.yml").read_text(encoding="utf-8")
        # Exercise the actual workflow pattern, not a separately copied regex.
        match = re.search(r"\[regex\]::Match\(\$compilerText, '([^']+)'\)", workflow)
        self.assertIsNotNone(match)
        pattern = re.compile(match.group(1))
        for newline in ("\n", "\r\n"):
            for version in ("6.7.4", "6.7.1", "6.7.40"):
                with self.subTest(newline=newline, version=version):
                    banner = newline.join(("Inno Setup 6 Command-Line Compiler",
                                           f"Compiler engine version: Inno Setup {version}",
                                           "Successful compile (0.016 sec). Output was disabled."))
                    parsed = pattern.search(banner)
                    self.assertIsNotNone(parsed)
                    self.assertEqual(parsed.group(1), version)
                    self.assertEqual(parsed.group(1) == "6.7.4", version == "6.7.4")
        self.assertIsNone(pattern.search("Inno Setup 6.7.4"))
        self.assertIsNone(pattern.search("Compiler engine version: Inno Setup 6.7.4.1"))
        self.assertIn('if ($actual -ne $version) { throw', workflow)

    def test_ci_pins_the_compiler_and_tests_real_installer(self):
        workflow = (ROOT / ".github/workflows/compilar.yml").read_text(encoding="utf-8")
        self.assertIn("is-6_7_4/innosetup-6.7.4.exe", workflow)
        self.assertIn("Get-AuthenticodeSignature", workflow)
        self.assertEqual(workflow.count("& $env:ESTUDIO_ISCC"), 2)
        self.assertIn("Installer-to-Explorer Whisper regression passed", workflow)
        self.assertIn("Manual Windows validation required", workflow)
        self.assertIn("whisper-smoke.ok", workflow)
        self.assertIn("EstudioLauncher.exe", workflow)


if __name__ == "__main__":
    unittest.main()
