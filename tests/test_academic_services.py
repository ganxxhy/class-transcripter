"""Exercise academic and summary rules through their canonical non-Qt interfaces."""
import copy
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from estudio.domain import academics, scheduling, summary
from estudio.application.academics import import_schedule
from estudio.application.summaries import SummaryService, pending_summaries
from estudio.infrastructure.providers.summary_format import system_prompt, extract_json
from estudio.infrastructure.storage.sqlite_store import SQLiteClassRepository


class AcademicTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {"asignaturas": [{"id": "math", "nombre": "Álgebra", "color": "#2563EB"}],
                    "horario": [], "ajustes": {"margen_inicio_min": 5,
                    "margen_descanso_min": 15, "margen_fin_min": 10}}

    def test_subject_identity_and_delete_guards(self):
        self.assertEqual(academics.add_subject(self.cfg, "Álgebra II", "invalid", "math"), "math")
        self.assertEqual(academics.subject_name(self.cfg, "math"), "Álgebra II")
        self.assertEqual(self.cfg["asignaturas"][0]["color"], academics.PALETTE[0])
        with self.assertRaisesRegex(ValueError, "Ya existe"):
            academics.add_subject(self.cfg, "algebra ii", "#2563EB")
        with self.assertRaisesRegex(ValueError, "conserva clases"):
            academics.remove_subject(self.cfg, "math", [{"asignatura": "math"}])
        academics.save_slot(self.cfg, -1, "miércoles", "09:00", "10:00", "math", " A ")
        with self.assertRaisesRegex(ValueError, "franjas"):
            academics.remove_subject(self.cfg, "math", [])
        with self.assertRaises(ValueError):
            academics.remove_slot(self.cfg, -1)
        academics.remove_slot(self.cfg, 0)
        academics.remove_subject(self.cfg, "math", [])
        self.assertEqual(self.cfg["asignaturas"], [])

    def test_import_idempotence_and_atomic_rollback(self):
        payload = {"asignaturas": [{"id": "external", "nombre": "algebra"}],
                   "horario": [{"dia": "miércoles", "inicio": "09:00", "fin": "10:00",
                                "asignatura": "external", "aula": "A"}]}
        self.assertEqual(import_schedule(self.cfg, json.dumps(payload)), 1)
        self.assertEqual(self.cfg["horario"][0]["asignatura"], "math")
        self.assertEqual(import_schedule(self.cfg, json.dumps(payload)), 0)
        self.assertTrue(academics.valid_schedule(self.cfg))
        before = copy.deepcopy(self.cfg)
        payload["asignaturas"].append({"id": "new", "nombre": "Physics"})
        payload["horario"].append({"dia": "miércoles", "inicio": "09:30", "fin": "10:30", "asignatura": "new"})
        with self.assertRaisesRegex(ValueError, "solapa"):
            import_schedule(self.cfg, json.dumps(payload))
        self.assertEqual(self.cfg, before)

    def test_effective_windows_and_edit_preserve_extra_fields(self):
        other = academics.add_subject(self.cfg, "Physics", "#2563EB")
        academics.save_slot(self.cfg, -1, "miércoles", "09:00", "10:00", "math", "A")
        academics.save_slot(self.cfg, -1, "miércoles", "10:10", "11:00", other, "B")
        self.cfg["horario"][0]["legacy_metadata"] = "keep"
        academics.save_slot(self.cfg, 0, "miércoles", "09:00", "10:00", "math", "C")
        self.assertEqual(self.cfg["horario"][0]["legacy_metadata"], "keep")
        def current(hour):
            slot, upcoming = scheduling.current_subject(self.cfg, datetime.fromisoformat("2026-12-02T"+hour))
            return slot and slot["asignatura"], upcoming and upcoming["asignatura"]
        self.assertEqual(current("08:54"), (None, "math"))
        self.assertEqual(current("08:55"), ("math", other))
        self.assertEqual(current("10:09"), ("math", other))
        self.assertEqual(current("10:10"), (other, None))
        self.assertEqual(current("11:10"), (None, None))

    def test_core_imports_without_adapters(self):
        code = """
import sys
from estudio.domain import academics, scheduling, summary
from estudio.application import academics as use_cases, summaries
assert not any(n.startswith(('estudio.infrastructure', 'estudio.presentation.desktop', 'estudio.nucleo', 'PySide6')) for n in sys.modules)
"""
        result = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, " + repr(str(ROOT / "src")) + ");\n" + code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = SQLiteClassRepository(Path(self.temp.name) / "classes.sqlite3")
        self.cid = self.repo.crear_clase("math", "Álgebra", "manual")
        self.repo.anadir_segmentos(self.cid, [{"ini": 0.0, "fin": 1.0, "texto": "example"}])
        self.repo.cerrar(self.cid)
        self.cfg = {"perfil": {"nombre": "Test", "estudios": "Math"}, "ajustes": {}}
        self.provider = Mock()
        self.result = {"titulo": "T", "resumen": "R", "puntos_clave": [], "conceptos": [],
                       "destacados": [], "tareas": [], "calidad_audio": "buena"}
        self.provider.generar.side_effect = lambda *a: (copy.deepcopy(self.result), "fake-model")
        self.service = SummaryService(load_config=lambda: self.cfg, get_key=lambda _: "", is_enabled=lambda _: True,
                                      select_provider=lambda _: self.provider)

    def test_summary_contract_and_compatibility_exports(self):
        from estudio.nucleo import formato_resumen
        self.assertIs(formato_resumen.ESQUEMA, summary.SUMMARY_SCHEMA)
        self.assertIs(formato_resumen.check_summary, summary.check_summary)
        self.assertEqual(formato_resumen.sistema(self.cfg), system_prompt(self.cfg))
        self.assertIn("Test, que estudia Math", system_prompt(self.cfg))
        self.assertEqual(extract_json("```json\n"+json.dumps(self.result)+"\n```"), self.result)
        self.assertEqual(summary.check_summary({**self.result, "tareas": None, "calidad_audio": "other"})["calidad_audio"], "regular")
        with self.assertRaises(ValueError):
            summary.check_summary({})

    def test_real_repository_job_ownership_retry_and_error(self):
        self.assertIn(self.cid, pending_summaries(repositorio=self.repo))
        with self.repo.summary_job(self.cid) as owned:
            self.assertTrue(owned)
            self.assertFalse(self.service.generate_safe(self.cid, Mock(), repositorio=self.repo))
        self.provider.generar.assert_not_called()
        # Reset the interrupted claim to the pre-existing recoverable state.
        self.repo.actualizar(self.cid, estado_resumen="pendiente")
        self.assertTrue(self.service.generate_safe(self.cid, Mock(), repositorio=self.repo))
        self.assertEqual(self.repo.leer(self.cid)["resumen"]["modelo"], "fake-model")
        self.assertNotIn(self.cid, pending_summaries(repositorio=self.repo))
        self.assertFalse(self.service.generate_safe(self.cid, Mock(), repositorio=self.repo))
        self.provider.generar.assert_called_once()
        self.provider.generar.side_effect = RuntimeError("provider failure")
        self.assertFalse(self.service.generate_safe(self.cid, Mock(), repositorio=self.repo, retry_completed=True))
        record = self.repo.leer(self.cid)
        self.assertEqual(record["estado_resumen"], "error")
        self.assertEqual(record["error_resumen"], "provider failure")

    def test_schedule_preserves_repository_and_background_execution(self):
        called = threading.Event()
        observed = []
        def generate(cid, log, *, repositorio):
            observed.append((cid, repositorio, threading.current_thread().daemon))
            called.set()
        self.service.generate_safe = generate
        self.service.schedule(self.cid, Mock(), repositorio=self.repo)
        self.assertTrue(called.wait(5))
        self.assertEqual(observed, [(self.cid, self.repo, True)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
