"""Verify relocated build entry points and resources without a native compiler."""
from pathlib import Path, PureWindowsPath
import re
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[2]
PACKAGING = ROOT / "packaging"


class DistributionLayoutTests(unittest.TestCase):
    def test_workflow_uses_existing_packaging_sources(self):
        workflow = (ROOT / ".github/workflows/compilar.yml").read_text(encoding="utf-8")
        paths = re.findall(r'packaging[/\\][\w/\\.-]+', workflow)
        checked = set()
        for path in paths:
            relative = path.replace('\\', '/')
            if relative.startswith('packaging/build/'):
                continue  # Generated during the build.
            self.assertTrue((ROOT / relative).exists(), relative)
            checked.add(relative)
        for path in ('entrypoints/desktop.py', 'entrypoints/mcp.py', 'windows/installer.iss',
                     'windows/installer-probe.iss', 'native/vulkan', 'native/windows-launcher',
                     'common/generate_images.py', 'common/build_manifest.py', 'common/license_inventory.py'):
            self.assertIn('packaging/' + path, checked)
        self.assertNotIn('agente/app.py', workflow)
        self.assertNotIn('agente/mcp_servidor.py', workflow)
        self.assertEqual(workflow.count('packaging/entrypoints/desktop.py'), 2)
        self.assertEqual(workflow.count('packaging/entrypoints/mcp.py'), 1)

    def test_installer_paths_resolve_to_existing_build_destinations(self):
        installer = PACKAGING / 'windows/installer.iss'
        text = installer.read_text(encoding='utf-8')
        def resolve(relative):
            return installer.parent.joinpath(*PureWindowsPath(relative).parts).resolve()
        image_dir = re.search(r'^#define Img "([^"]+)"', text, re.M).group(1)
        self.assertEqual(resolve(image_dir), PACKAGING / 'build')
        output = re.search(r'^OutputDir=(.+)$', text, re.M).group(1)
        self.assertEqual(resolve(output), ROOT / 'dist')
        source = re.search(r'^Source: "([^"]+)"', text, re.M).group(1)
        self.assertEqual(resolve(source).parent, ROOT / 'dist/AgenteClases')
        generator = runpy.run_path(str(PACKAGING / 'common/generate_images.py'))
        self.assertEqual(Path(generator['SALIDA']), PACKAGING / 'build')

    def test_build_version_guard(self):
        verify = runpy.run_path(str(ROOT / 'tools/check_build_version.py'))['verify']
        for expected in ('1.4.0', '1.5.0.dev123', '1.5.0rc1'):
            self.assertEqual(verify(expected, expected, expected), expected)
        for versions in (('', '1.4.0', '1.4.0'), ('v1.4.0', '1.4.0', '1.4.0'),
                         ('1.4.0', '0.0.0-dev', '1.4.0'), ('1.4.0', '1.4.0', '0.0.0.dev0'),
                         ('1.5.0.dev123', '1.5.0.dev123', '1.5.0.dev0')):
            with self.subTest(versions=versions), self.assertRaises(SystemExit):
                verify(*versions)
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        self.assertEqual(workflow.count('run: python tools/check_build_version.py'), 2)
        self.assertIn('python tools/check_build_version.py --ci-version "$GITHUB_RUN_NUMBER"', workflow)
        self.assertIn('python tools/check_build_version.py --windows-version', workflow)
        installer = (PACKAGING / 'windows/installer.iss').read_text(encoding='utf-8')
        self.assertIn('AppVersion={#Version}', installer)
        self.assertIn('VersionInfoVersion={#NumericVersion}', installer)
        self.assertIn('VersionInfoProductTextVersion={#Version}', installer)

    def test_native_source_layout(self):
        for folder, source in [('vulkan', 'worker.cpp'), ('windows-launcher', 'launcher.cpp')]:
            path = PACKAGING / 'native' / folder
            self.assertTrue((path / source).is_file())
            self.assertIn(source, (path / 'CMakeLists.txt').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
