"""Pruebas de los contratos sin cargar Whisper ni llamar a servicios de IA."""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ["AGENTE_CLASES_DATOS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "src"))
from estudio.application.recording import RecordingEngine
from estudio.application.classes import ClassService
from estudio.application.summaries import generate_summary
from estudio.config import settings
from estudio.domain.academics import subject_name
from estudio.domain.scheduling import current_subject
from estudio.infrastructure.audio.capture import SoundDeviceInput
from estudio.infrastructure.providers import clients
from estudio.infrastructure.storage.status import read_status
from estudio.infrastructure.storage.recording_files import write_status, open_wave
from estudio.bootstrap import build_summary_service
from copy import deepcopy
import subprocess
from estudio.infrastructure.storage import json_store as almacen


class RepositorioFalso:
    def __init__(self):
        self.clase = {"inicio": "2026-01-01T10:00:00", "nombre_asignatura": "Álgebra",
                      "segmentos": [{"ini": 0, "fin": 2, "texto": "Matrices"}]}
        self.estados = []

    def leer(self, cid):
        return deepcopy(self.clase)

    def listar(self, incluir_segmentos=False):
        return [self.leer('clase')]

    def eliminar(self, cid):
        self.clase = None

    def actualizar(self, cid, **campos):
        self.clase.update(campos)
        self.estados.append(campos.get("estado_resumen"))
        return self.clase

    def cerrar(self, cid, fin=None):
        self.clase["en_curso"] = False
        return self.clase

    def anadir_segmentos(self, cid, segmentos):
        self.clase["segmentos"].extend(segmentos)


class ProveedorFalso:
    def generar(self, cfg, clave, usuario):
        assert "Matrices" in usuario
        return {"titulo": "Matrices"}, "simulado"


class TranscriptorFalso:
    descripcion = "simulado"
    modelo = None

    def cargar(self):
        pass

    def transcribir(self, audio, offset_s, contexto=""):
        return [{"ini": offset_s, "fin": offset_s + 1, "texto": "Prueba"}]

    def puede_aligerar(self):
        return False

    def aligerar(self):
        pass


def make_engine(log, *, transcriptor, repositorio, audio_input=None, load_config=None):
    """Construct the real engine with explicit adapters and isolated dependencies."""
    return RecordingEngine(log, transcriptor=transcriptor, repositorio=repositorio,
                           audio_input=audio_input if audio_input is not None else SoundDeviceInput(),
                           load_config=load_config or settings.cargar, subject_name=subject_name,
                           current_subject=current_subject, summary_enabled=settings.resumen_en_pc,
                           schedule_summary=build_summary_service().schedule,
                           write_status=lambda status: write_status(settings.RUTA_DATOS, status),
                           open_wave=lambda cid, rate: open_wave(settings.RUTA_DATOS, cid, rate))


class ContratosTest(unittest.TestCase):
    def setUp(self):
        # The legacy module stores its paths at import time. Isolate these
        # contracts even when another suite has activated SQLite in its profile.
        from estudio.infrastructure.storage.file_lock import FileLock
        root = self.enterContext(tempfile.TemporaryDirectory())
        data = os.path.join(root, "datos")
        self.enterContext(patch.multiple(almacen, RUTA_DATOS=data,
                                         DIR_CLASES=os.path.join(data, "clases"),
                                         RUTA_ESTADO=os.path.join(data, "estado.json"),
                                         _lock=FileLock(os.path.join(data, ".storage.lock"))))

    def test_resumen_inyectado(self):
        repo = RepositorioFalso()
        generate_summary("clase", proveedor=ProveedorFalso(), repositorio=repo,
                         load_config=lambda: {"ajustes": {}}, get_key=lambda _: "",
                         is_enabled=lambda _: True, select_provider=clients.elegir_proveedor)
        self.assertEqual(repo.estados, ["generando", "listo"])
        self.assertEqual(repo.clase["resumen"]["modelo"], "simulado")

    def test_motor_inyectado(self):
        repo = RepositorioFalso()
        transcriptor = TranscriptorFalso()
        m = make_engine(log=lambda _: None, transcriptor=transcriptor, repositorio=repo)
        self.assertIs(m.transcriptor, transcriptor)
        m.cola_trans.put(("frag", "clase", None, 2))
        m.cola_trans.put(("cerrar", "clase"))
        m.cola_trans.put(("fin",))
        with patch.object(m, "summary_enabled", return_value=False), \
             patch.object(m, "guardar_estado"):
            m._bucle_transcripcion()
        self.assertEqual(repo.clase["segmentos"][-1]["texto"], "Prueba")
        self.assertFalse(repo.clase["en_curso"])

    def test_servicio_clases(self):
        repo = RepositorioFalso()
        cfg = {"asignaturas": [{"id": "a", "nombre": "Álgebra"}], "horario": []}
        with tempfile.TemporaryDirectory() as ruta:
            servicio = ClassService(repo, lambda: cfg, lambda: read_status(ruta))
            self.assertFalse(servicio.estado({})["agente"]["activo"])
            self.assertEqual(servicio.leer({"id": "clase"})["total"], 1)
            self.assertEqual(servicio.leer({"id": "clase", "desde": 1})["segmentos"], [])
            self.assertIn("version", servicio.listar({})["clases"][0])
            servicio.guardar_resumen({"id": "clase", "resumen": {"titulo": "T"}})
            self.assertEqual(repo.clase["estado_resumen"], "listo")
            servicio.marcar_estado_resumen({"id": "clase", "estado": "error"})
            self.assertEqual(repo.clase["estado_resumen"], "error")
            servicio.mover({"id": "clase", "asignatura": "a"})
            self.assertEqual(repo.clase["asignatura"], "a")
            servicio.borrar({"id": "clase"})
            self.assertIsNone(repo.clase)

    def test_application_import_boundaries(self):
        import ast
        from pathlib import Path
        root = Path(__file__).resolve().parents[2] / "src/estudio"
        for layer in ("domain", "application"):
            for path in (root / layer).rglob("*.py"):
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                    names = ([node.module or ""] if isinstance(node, ast.ImportFrom)
                             else [alias.name for alias in node.names] if isinstance(node, ast.Import)
                             else [])
                    for name in names:
                        forbidden = ("infrastructure", "nucleo", "bootstrap", "app")
                        if layer == "domain":
                            forbidden += ("application",)
                        self.assertNotIn(name.removeprefix("estudio.").split(".")[0], forbidden, str(path))

    def test_audio_adapter(self):
        class FakeAudio:
            def open(self, selection, callback, log):
                callback(16000, [0.1])
                return object(), "fake"
        engine = make_engine(log=lambda _: None, transcriptor=TranscriptorFalso(),
                             repositorio=RepositorioFalso(), audio_input=FakeAudio(),
                             load_config=lambda: {"ajustes": {}})
        engine._abrir_stream(None)
        self.assertEqual(engine.microfono_actual, "fake")
        self.assertEqual(engine.cola_audio.get_nowait(), (16000, [0.1]))

    def test_cross_process_storage(self):
        cid = almacen.crear_clase("test", "Test", "manual")
        source = ("import sys; sys.path.insert(0, 'src'); "
                  "from estudio.infrastructure.storage import json_store as almacen; "
                  "cid=sys.argv[1]; "
                  "[(almacen.anadir_segmentos(cid, [{'ini': i, 'fin': i+1, 'texto': 'test'}])) "
                  "for i in range(20)]")
        # Test modules may set the environment after config was imported. Use
        # the parent's actual storage root, not a later module's environment.
        env = {**os.environ, "AGENTE_CLASES_DATOS": os.path.dirname(almacen.RUTA_DATOS)}
        processes = [subprocess.Popen([sys.executable, "-c", source, cid], env=env) for _ in range(3)]
        try:
            for process in processes:
                self.assertEqual(process.wait(timeout=60), 0)
            self.assertEqual(len(almacen.leer(cid)["segmentos"]), 60)
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                    process.wait()
            almacen.eliminar(cid)

    def test_summary_claim_is_exclusive(self):
        cid = almacen.crear_clase("summary", "Test", "manual")
        try:
            self.assertTrue(almacen.claim_summary(cid))
            self.assertFalse(almacen.claim_summary(cid))
            almacen.actualizar(cid, estado_resumen="error")
            self.assertTrue(almacen.claim_summary(cid))
        finally:
            almacen.eliminar(cid)

    def test_unique_class_ids(self):
        from datetime import datetime
        start = datetime(2026, 1, 1, 10)
        first = almacen.crear_clase("collision", "Test", "manual", inicio=start)
        second = almacen.crear_clase("collision", "Test", "manual", inicio=start)
        try:
            self.assertNotEqual(first, second)
            self.assertEqual(almacen.leer(first)["id"], first)
            self.assertEqual(almacen.leer(second)["id"], second)
        finally:
            almacen.eliminar(first)
            almacen.eliminar(second)

    def test_storage_failure_does_not_stop_worker(self):
        repo = RepositorioFalso()
        engine = make_engine(log=lambda _: None, transcriptor=TranscriptorFalso(), repositorio=repo)
        engine.cola_trans.put(("frag", "clase", None, 2))
        engine.cola_trans.put(("cerrar", "clase"))
        engine.cola_trans.put(("fin",))
        with patch.object(repo, "anadir_segmentos", side_effect=OSError("disk")), \
             patch.object(engine, "guardar_estado"), patch.object(engine, "schedule_summary") as schedule:
            engine._bucle_transcripcion()
        schedule.assert_not_called()
        self.assertEqual(repo.clase["estado_resumen"], "error")

    def test_transcription_failure_is_visible_and_prevents_summary(self):
        repo = RepositorioFalso()
        engine = make_engine(log=lambda _: None, transcriptor=TranscriptorFalso(), repositorio=repo)
        engine.cola_trans.put(("frag", "clase", None, 2))
        engine.cola_trans.put(("cerrar", "clase"))
        engine.cola_trans.put(("fin",))
        with patch.object(engine.transcriptor, "transcribir", side_effect=RuntimeError("401")), \
             patch.object(engine, "guardar_estado"), patch.object(engine, "schedule_summary") as schedule:
            engine._bucle_transcripcion()
        self.assertTrue(engine.transcription_failed)
        self.assertEqual(repo.clase["estado_resumen"], "error")
        schedule.assert_not_called()

    def test_preload_failure_is_visible(self):
        engine = make_engine(log=lambda _: None, transcriptor=TranscriptorFalso(), repositorio=RepositorioFalso())
        with patch.object(engine.transcriptor, "cargar", side_effect=RuntimeError("401")), \
             patch("estudio.application.recording.threading.Thread") as thread:
            engine.precargar()
            thread.call_args.kwargs["target"]()
        self.assertTrue(engine.model_load_failed)
        self.assertFalse(engine.cargando_modelo)
        with patch("estudio.application.recording.threading.Thread") as thread:
            engine.precargar()
            thread.call_args.kwargs["target"]()
        self.assertFalse(engine.model_load_failed)

    def test_capture_signals_end_after_producer(self):
        engine = make_engine(log=lambda _: None, transcriptor=TranscriptorFalso(), repositorio=RepositorioFalso())
        with patch.object(engine, "_bucle_captura", side_effect=lambda: engine.cola_trans.put(("cerrar", "clase"))):
            engine._capture_worker()
        self.assertEqual(engine.cola_trans.get_nowait(), ("cerrar", "clase"))
        self.assertEqual(engine.cola_trans.get_nowait(), ("fin",))

    def test_seleccion_proveedores(self):
        for nombre, tipo in [("claude", clients.ClaudeProvider),
                             ("gemini", clients.GeminiProvider),
                             ("openai", clients.OpenAIProvider)]:
            self.assertIsInstance(clients.elegir_proveedor({"ajustes": {"proveedor": nombre}}), tipo)


if __name__ == "__main__":
    unittest.main()
