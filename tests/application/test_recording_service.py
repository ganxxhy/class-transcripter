"""Recording-session dependency injection and recovery regression contracts."""
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from estudio.application.recording_service import RecordingService
from estudio.application.summary_policy import recover_recordings
from estudio.infrastructure.storage.sqlite_store import SQLiteClassRepository


class RecordingServiceTests(unittest.TestCase):
    def setUp(self):
        self.config = {"asignaturas": [{"id": "math"}], "horario": [], "ajustes": {}}
        self.repository = Mock()
        self.repository.clases_abiertas_huerfanas.return_value = []
        self.repository.listar.return_value = []
        self.motor = Mock(activo=False, cargando_modelo=False, model_load_failed=False,
                          clase_id=None, clase_asig=None, nivel=0.5)
        self.motor.transcribiendo.return_value = False
        self.motor.live_transcript.return_value = ("class", "math", [{"ini": 65.8, "texto": "literal <html>"}])
        self.motor.estado_texto = "Parado"
        self.motor.pendientes.return_value = 0
        self.motor.transcriptor.modelo = object()
        self.factory = Mock(return_value=self.motor)
        self.generate = Mock(return_value=True)
        self.save = Mock()
        self.hardware = Mock()
        self.sink = Mock()
        self.service = RecordingService(repository=self.repository, motor_factory=self.factory,
                                        load_config=lambda: self.config, save_config=self.save,
                                        provider_enabled=lambda _: True, generate_summary=self.generate,
                                        list_microphones=lambda _: [{"nombre": "Mic", "indice": 2}],
                                        hardware=self.hardware, log_sink=self.sink)
        self.addCleanup(self.service._automatic_executor.shutdown, wait=True)

    def test_prepare_recovers_before_loading_and_publishing_state(self):
        self.factory.assert_called_once_with(self.service.log, self.repository)
        events = []
        self.repository.clases_abiertas_huerfanas.side_effect = lambda: events.append("recover") or []
        self.motor.precargar.side_effect = lambda: events.append("load")
        self.motor.guardar_estado.side_effect = lambda: events.append("status")
        self.service.prepare_session()
        self.assertEqual(events, ["recover", "load", "status"])
        self.generate.assert_not_called()

    def test_opt_in_and_manual_summary_use_injected_provider(self):
        self.assertFalse(self.motor.summary_enabled(self.config))
        self.repository.leer.return_value = {"segmentos": [{"texto": "text"}], "estado_resumen": "pendiente"}
        self.service.generate_manual_summary("class")
        self.generate.assert_called_once_with("class", self.service.log, repositorio=self.repository, retry_completed=True)
        self.config["ajustes"]["jornada_auto_summaries"] = True
        self.assertTrue(self.motor.summary_enabled(self.config))
        self.generate.reset_mock()
        entered, release = threading.Event(), threading.Event()
        def generate(*args, **kwargs):
            entered.set()
            release.wait(5)
            return True
        self.generate.side_effect = generate
        try:
            self.motor.schedule_summary("class", self.service.log, repositorio=self.repository)
            self.assertTrue(entered.wait(5))
            self.assertTrue(self.service.automatic_summary_pending())
        finally:
            release.set()
            self.service.finish_session()
        self.assertFalse(self.service.automatic_summary_pending())
        self.generate.assert_called_once_with("class", self.service.log, repositorio=self.repository)

    def test_snapshot_and_microphone_selection_keep_wire_keys(self):
        self.assertEqual(self.service.snapshot()["liveSegments"], [{"time": "00:01:05", "text": "literal <html>"}])
        self.config["ajustes"]["microfono"] = 2
        self.assertEqual(self.service.microphones(), {"devices": ["Mic"], "selected": "Mic"})
        self.service.select_microphone("Mic")
        self.save.assert_called_once_with(self.config)
        self.assertEqual(self.config["ajustes"]["microfono"], "Mic")
        self.service.start_recording("manual", "math")
        self.motor.iniciar.assert_called_once_with("manual", "math")

    def test_maintenance_confirmation_guards_progress_and_unlock_on_failure(self):
        with self.assertRaises(RuntimeError):
            self.service.install_cuda(False)
        self.hardware.install_cuda.assert_not_called()
        self.motor.activo = True
        with self.assertRaises(RuntimeError):
            self.service.install_cuda(True)
        self.hardware.install_cuda.assert_not_called()
        self.motor.activo = False
        report = Mock()
        def install(log, progress):
            self.assertTrue(self.service._maintenance)
            with self.assertRaises(RuntimeError):
                self.service.request_close()
            progress("download")
            raise RuntimeError("network")
        self.hardware.install_cuda.side_effect = install
        with self.assertRaisesRegex(RuntimeError, "network"):
            self.service.install_cuda(True, report)
        self.assertFalse(self.service._maintenance)
        report.assert_called_once_with("download")
        self.assertTrue(self.service.recent_logs()[-1].endswith("download"))
        self.assertTrue(self.sink.call_args.args[0].endswith("download\n"))
        self.hardware.install_cuda.side_effect = None
        self.hardware.install_cuda.return_value = "done"
        self.assertEqual(self.service.install_cuda(True), "done")
        self.assertFalse(self.service._maintenance)

    def test_composition_injects_metered_capture_with_same_repository(self):
        from estudio import bootstrap
        from estudio.infrastructure.audio.meter import MeteredAudioInput
        from estudio.infrastructure.system.hardware_maintenance import HardwareMaintenance
        with patch.object(bootstrap, "cargar", return_value=self.config), \
                patch.object(bootstrap, "build_repository", return_value=self.repository), \
                patch.object(bootstrap, "build_motor", return_value=self.motor) as build:
            service = bootstrap.build_recording_service()
        self.addCleanup(service._automatic_executor.shutdown, wait=True)
        self.assertIs(service.repository, self.repository)
        self.assertIs(service.motor, self.motor)
        self.assertEqual(build.call_args.args, (service.log, self.repository))
        self.assertIsInstance(build.call_args.kwargs["audio_input"], MeteredAudioInput)
        self.assertIsInstance(service.hardware, HardwareMaintenance)

    def test_application_import_does_not_load_adapters(self):
        code = """
import sys
from estudio.application.recording_service import RecordingService
assert not any(name.startswith(('estudio.infrastructure', 'estudio.presentation.desktop', 'estudio.nucleo', 'PySide6')) or name == 'estudio.bootstrap' for name in sys.modules)
"""
        result = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, " + repr(str(ROOT / "src")) + ");\n" + code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class RecoveryTests(unittest.TestCase):
    def test_recovery_shares_per_class_lock_with_summary_jobs(self):
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as folder:
            repo = SQLiteClassRepository(Path(folder) / "classes.sqlite3")
            orphan = repo.crear_clase("math", "Math", "manual")
            abandoned = repo.crear_clase("math", "Math", "manual")
            active = repo.crear_clase("math", "Math", "manual")
            repo.cerrar(abandoned)
            repo.cerrar(active)
            repo.actualizar(abandoned, estado_resumen="generando")
            with repo.summary_job(active) as owned:
                self.assertTrue(owned)
                key = sha256(active.encode("utf-8")).hexdigest()
                self.assertTrue((Path(folder) / "summary-locks" / (key + ".lock")).is_file())
                recover_recordings(repo, Mock())
                self.assertFalse(repo.leer(orphan)["en_curso"])
                self.assertEqual(repo.leer(abandoned)["estado_resumen"], "pendiente")
                self.assertEqual(repo.leer(active)["estado_resumen"], "en_cola")
            recover_recordings(repo, Mock())
            self.assertEqual(repo.leer(active)["estado_resumen"], "pendiente")


if __name__ == "__main__":
    unittest.main(verbosity=2)
