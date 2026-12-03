"""Test build license evidence without downloads or third-party packages."""
import hashlib
from importlib import metadata, util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = util.spec_from_file_location('license_inventory', ROOT / 'packaging/common/license_inventory.py')
MODULE = util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LicenseInventoryTests(unittest.TestCase):
    def test_notice_scope_and_unmodified_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = root / 'sample-1.0.dist-info'
            (info / 'licenses').mkdir(parents=True)
            (info / 'METADATA').write_text('Name: sample\nVersion: 1.0\nLicense-Expression: MIT\nLicense-File: LICENSE.txt\nLicense-File: NOTICE-missing\n', encoding='utf-8')
            content = b'Example license\n'
            (info / 'licenses/LICENSE.txt').write_bytes(content)
            (root / 'private.txt').write_text('not a license', encoding='utf-8')
            (info / 'RECORD').write_text('sample-1.0.dist-info/licenses/LICENSE.txt,,\nsample-1.0.dist-info/NOTICE-missing,,\nprivate.txt,,\n../LICENSE.txt,,\n', encoding='utf-8')
            output = root / 'evidence.zip'
            manifest = MODULE.collect(output, [metadata.PathDistribution(info)])
            item = manifest['distributions'][0]
            self.assertEqual(item['license_expression'], 'MIT')
            self.assertEqual(item['declared_license_files'], ['LICENSE.txt', 'NOTICE-missing'])
            self.assertEqual(item['missing_declared_license_files'], ['NOTICE-missing'])
            self.assertTrue(set(item['unreadable_notices']) <= {'sample-1.0.dist-info/NOTICE-missing'})
            self.assertEqual(len(item['notices']), 1)
            self.assertEqual(item['notices'][0]['sha256'], hashlib.sha256(content).hexdigest())
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(len(archive.namelist()), 2)
                self.assertEqual(archive.read(item['notices'][0]['path']), content)
                self.assertEqual(json.loads(archive.read('inventory.json')), manifest)
            with self.assertRaises(FileExistsError):
                MODULE.collect(output, [])

    def test_invalid_archive_paths_rejected(self):
        for path in ('../LICENSE', '/x.dist-info/LICENSE', 'a.dist-info/../LICENSE', 'a.dist-info\\LICENSE', 'C:/a.dist-info/LICENSE', 'a.dist-info/METADATA'):
            self.assertFalse(MODULE.license_path(path), path)
        self.assertTrue(MODULE.license_path('a.dist-info/licenses/nested/third-party.txt'))
        self.assertTrue(MODULE.license_path('a.dist-info/COPYING'))

    def test_ci_collects_evidence_on_both_platforms(self):
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        self.assertEqual(workflow.count('python packaging/common/license_inventory.py build-license-evidence.zip'), 2)
        self.assertEqual(workflow.count('python tools/run_tests.py'), 3)
        self.assertIn('tests/distribution/test_distribution_inventory.py', subprocess.check_output(
            [sys.executable, str(ROOT / 'tools/run_tests.py'), '--list'], cwd=ROOT, text=True).splitlines())
        self.assertIn('dist/build-license-evidence.zip', workflow)
        self.assertIn('            build-license-evidence.zip', workflow)


if __name__ == '__main__':
    unittest.main(verbosity=2)
