"""Static architectural boundaries and shared test discovery contracts."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import check_architecture as architecture
import run_tests


class ArchitectureTests(unittest.TestCase):
    def test_existing_debt_is_exact_and_no_new_forbidden_edges(self):
        modules, edges, unexpected, stale, unknown = architecture.audit(ROOT / 'src/estudio')
        self.assertGreater(len(modules), 1)
        self.assertFalse(unexpected, sorted(unexpected))
        self.assertFalse(stale, sorted(stale))
        self.assertFalse(unknown, sorted(unknown))
        self.assertEqual(set(architecture.cycles(modules, edges)), architecture.LEGACY_CYCLES)
        _, _, external = architecture.scan_imports(ROOT / 'src/estudio')
        self.assertFalse(architecture.external_violations(external))

    def test_absolute_relative_and_lazy_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, code in {
                'domain/__init__.py': '', 'domain/models.py': '',
                'domain/service.py': 'from .. import infrastructure\n',
                'infrastructure/__init__.py': '', 'infrastructure/adapter.py': '',
                'application/__init__.py': '',
                'application/service.py': 'from domain import models\n'
                    'from infrastructure import adapter\n'
                    'def run():\n    import infrastructure.adapter\n',
            }.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding='utf-8')
            # The current layout uses top-level packages, so escaping the package
            # is invalid rather than silently bypassing the boundary check.
            with self.assertRaisesRegex(ValueError, 'Invalid relative import'):
                architecture.local_imports(root)
            (root / 'domain/service.py').write_text('from . import models\n', encoding='utf-8')
            _, edges, unexpected, stale, unknown = architecture.audit(root, legacy={})
            self.assertIn(('domain.service', 'domain.models'), edges)
            self.assertIn(('application.service', 'domain.models'), edges)
            self.assertEqual(edges['application.service', 'infrastructure.adapter'], [2, 4])
            self.assertEqual(unexpected, {('application.service', 'infrastructure.adapter')})
            self.assertFalse(stale or unknown)

    def test_qualified_package_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'estudio'
            for name, code in {
                '__init__.py': '', 'domain/__init__.py': '', 'domain/models.py': '',
                'application/__init__.py': '',
                'application/service.py': 'from estudio.domain import models\nfrom ..domain import models\n',
            }.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding='utf-8')
            _, edges = architecture.local_imports(root)
            self.assertEqual(edges['application.service', 'domain.models'], [1, 2])
            (root / 'application/service.py').write_text('from domain import models\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Unqualified local import'):
                architecture.local_imports(root)

    def test_missing_canonical_modules_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'estudio'
            (root / 'infrastructure').mkdir(parents=True)
            (root / 'infrastructure/__init__.py').touch()
            source = root / 'bootstrap.py'
            for code in ('from estudio.infrastructure.removed import value',
                         'import estudio.infrastructure.removed'):
                source.write_text(code, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Unknown canonical module'):
                    architecture.local_imports(root)

    def test_exact_exception_cannot_cover_new_edge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, code in {'application/service.py': 'import infrastructure.a\nimport infrastructure.b\n',
                               'infrastructure/a.py': '', 'infrastructure/b.py': '',
                               'datos/foreign.py': 'this is not valid Python !'}.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding='utf-8')
            _, _, unexpected, stale, unknown = architecture.audit(root, legacy={
                ('application.service', 'infrastructure.a'): 'temporary',
                ('application.service', 'infrastructure.old'): 'obsolete',
            })
            self.assertEqual(unexpected, {('application.service', 'infrastructure.b')})
            self.assertEqual(stale, {('application.service', 'infrastructure.old')})
            self.assertFalse(unknown)

    def test_external_dependencies_of_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, code in {
                'domain/models.py': 'from typing import TypedDict\nimport numpy\n',
                'application/service.py': 'import numpy\nfrom PySide6.QtCore import QObject\n',
                'infrastructure/adapter.py': 'import PySide6\n',
            }.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding='utf-8')
            _, _, external = architecture.scan_imports(root)
            self.assertEqual(architecture.external_violations(external), {
                ('domain.models', 'numpy'), ('application.service', 'PySide6')})

    def test_static_cycle_groups(self):
        modules = {'a', 'b', 'c', 'd', 'e'}
        edges = {('a', 'b'), ('b', 'a'), ('b', 'c'), ('c', 'd'), ('d', 'c'), ('e', 'd')}
        self.assertEqual(architecture.cycles(modules, edges), [('a', 'b'), ('c', 'd')])


class RunnerTests(unittest.TestCase):
    def test_recursive_discovery_and_platform_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('test_top.py', 'unit/test_nested.py', 'integration/test_linux.py', 'fixtures/test_sample.py'):
                path = root / 'tests' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            self.assertEqual([p.relative_to(root).as_posix() for p in run_tests.discover(root)], [
                'tests/integration/test_linux.py', 'tests/test_top.py', 'tests/unit/test_nested.py'])
            with patch.object(run_tests, 'ROOT', root), patch.object(sys, 'platform', 'win32'), \
                    patch.object(run_tests.subprocess, 'run') as execute, redirect_stdout(StringIO()):
                execute.return_value.returncode = 0
                self.assertEqual(run_tests.main([]), 0)
                self.assertEqual(execute.call_count, 2)
                self.assertEqual([Path(c.args[0][1]).name for c in execute.call_args_list],
                                 ['test_top.py', 'test_nested.py'])
                execute.return_value.returncode = 1
                self.assertEqual(run_tests.main([]), 1)

    def test_empty_discovery_fails(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run_tests, 'ROOT', Path(tmp)), redirect_stderr(StringIO()):
            self.assertEqual(run_tests.main([]), 1)

    def test_ci_and_local_share_runner(self):
        workflow = (ROOT / '.github/workflows/compilar.yml').read_text(encoding='utf-8')
        self.assertEqual(workflow.count('python tools/run_tests.py'), 3)
        self.assertNotIn('python tests/test_', workflow)
        self.assertEqual(workflow.count('"tools/**"'), 2)
        names = {path.name for path in run_tests.discover(ROOT)}
        self.assertTrue({'test_architecture.py', 'test_celestial_visuals.py',
                         'test_scroll_edge_fade.py', 'test_sky_atmosphere.py'} <= names)


if __name__ == '__main__':
    unittest.main(verbosity=2)
