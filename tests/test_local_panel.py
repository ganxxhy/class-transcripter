"""Local native read model and shared class-service regression tests."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

DATA = tempfile.TemporaryDirectory()
os.environ["AGENTE_CLASES_DATOS"] = DATA.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from estudio.config import settings as config
from estudio.bootstrap import build_repository, build_class_service
from estudio.application import transcripts as transcript_model
from estudio.domain import academics as academic_model
from estudio.presentation.desktop.models import dashboard as dashboard_model


class LocalPanelTests(unittest.TestCase):
    def setUp(self):
        self.cfg = config.vacia()
        self.cfg["asignaturas"] = [{"id":"rest", "nombre":"REST", "color":"#2563EB"}, {"id":"db", "nombre":"Datos", "color":"#0E9F8E"}]
        self.cfg["horario"] = [{"dia":"lunes", "inicio":"15:00", "fin":"16:40", "asignatura":"rest", "aula":"704"}]
        self.cfg["ajustes"].update(proveedor="chatgpt", modelo_chatgpt="test-model", chatgpt_account_id="test-account", microfono="test-mic")
        with patch.object(config, "escribir_puntero"):
            config.guardar(self.cfg)
        self.repo = build_repository()
        self.cid = self.repo.crear_clase("rest", "REST", "manual")
        self.repo.anadir_segmentos(self.cid, [{"ini":0,"fin":5,"texto":"HTTP"}])
        self.repo.cerrar(self.cid)
        self.repo.actualizar(self.cid, estado_resumen="listo", resumen={"titulo":"REST", "destacados":[{"titulo":"Entrega", "tipo":"entrega"}]})

    def tearDown(self):
        if any(c["id"] == self.cid for c in self.repo.listar()):
            self.repo.eliminar(self.cid)

    def test_native_data_provider_independent(self):
        for provider in ("claude", "gemini", "openai", "chatgpt"):
            self.cfg["ajustes"]["proveedor"] = provider
            model = dashboard_model.dashboard(self.cfg, self.repo.listar(), set())
            self.assertNotIn("ajustes", model)
            self.assertTrue(any(c["id"] == self.cid for c in model["classes"]))
            self.assertEqual(transcript_model.transcription_segments(self.repo.leer(self.cid))[0]["text"], "HTTP")

    def test_shared_class_service_read_and_task(self):
        service = build_class_service()
        self.assertEqual(service.leer({"id":self.cid})["segmentos"][0]["texto"], "HTTP")
        key = self.cid + "~0"
        self.repo.marcar_hecho(key, True)
        self.assertIn(key, self.repo.leer_estado()["hechos"])
        self.repo.marcar_hecho(key, False)
        self.assertNotIn(key, self.repo.leer_estado()["hechos"])

    def test_shared_class_service_move_delete(self):
        service = build_class_service()
        service.mover({"id":self.cid, "asignatura":"db"})
        self.assertEqual(self.repo.leer(self.cid)["asignatura"], "db")
        service.borrar({"id":self.cid})
        self.assertFalse(any(c["id"] == self.cid for c in self.repo.listar()))

    def test_native_guard_rejects_open_and_processing_classes(self):
        from estudio.application.recording_service import RecordingService
        service = RecordingService.__new__(RecordingService)
        service.repository = self.repo
        self.repo.actualizar(self.cid, en_curso=True)
        with self.assertRaises(RuntimeError):
            service.require_idle_class(self.cid)
        self.repo.actualizar(self.cid, en_curso=False, estado_resumen="generando")
        with self.assertRaises(RuntimeError):
            service.require_idle_class(self.cid)
        self.repo.actualizar(self.cid, estado_resumen="listo")
        self.assertEqual(service.require_idle_class(self.cid)["id"], self.cid)

    def test_manual_summary_uses_existing_provider_when_auto_disabled(self):
        from estudio.application.recording_service import RecordingService
        service = RecordingService.__new__(RecordingService)
        service.repository = self.repo
        from unittest.mock import Mock
        service.load_config = config.cargar
        service.provider_enabled = config.resumen_en_pc
        service.generate_summary = Mock(return_value=True)
        service.generate_manual_summary(self.cid)
        service.generate_summary.assert_called_once_with(self.cid, service.log, repositorio=self.repo, retry_completed=True)

    def test_native_schedule_editor_preserves_settings(self):
        import copy
        before = copy.deepcopy(self.cfg)
        academic_model.save_slot(self.cfg, 0, "lunes", "15:00", "16:40", "rest", "705")
        self.assertEqual(self.cfg["horario"][0]["aula"], "705")
        self.assertEqual(self.cfg["ajustes"], before["ajustes"])
        self.assertEqual(self.cfg["perfil"], before["perfil"])


if __name__ == "__main__":
    unittest.main()
