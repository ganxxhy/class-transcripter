"""Exercise the real composition root and recording close path without audio or AI."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from estudio import bootstrap
from estudio.config import settings as config
from estudio.application import summary_policy


class RecordingSummaryContractTests(unittest.TestCase):
    def run_close(self, *, enabled=True, failed=False, qt_preference=None):
        repository = Mock()
        logs = []
        cfg = {"ajustes": {}}
        if qt_preference is not None:
            summary_policy.set_automatic_summaries(cfg, qt_preference)
        with (
            patch.object(bootstrap, "cargar", return_value=cfg),
            patch.object(bootstrap, "build_transcriber", return_value=Mock()),
            patch.object(config, "resumen_en_pc", return_value=enabled),
            patch.object(bootstrap, "build_summary_service", return_value=Mock()) as build_summary,
        ):
            engine = bootstrap.build_motor(log=logs.append, repository=repository)
            schedule = build_summary.return_value.schedule
            if qt_preference is not None:
                engine.summary_enabled = lambda cfg: summary_policy.may_schedule(cfg, config.resumen_en_pc)
            if failed:
                engine.cola_trans.put(("failed", "class-id"))
            engine.cola_trans.put(("cerrar", "class-id"))
            engine.cola_trans.put(("fin",))
            with patch.object(engine, "guardar_estado"):
                engine._bucle_transcripcion()
            repository.cerrar.assert_called_once_with("class-id")
            if enabled and not failed and qt_preference is not False:
                schedule.assert_called_once_with("class-id", engine.log, repositorio=repository)
            else:
                schedule.assert_not_called()
            if failed:
                repository.actualizar.assert_called_once()
                self.assertEqual(repository.actualizar.call_args.kwargs["estado_resumen"], "error")
            else:
                repository.actualizar.assert_not_called()
            self.assertFalse(any("Error cerrando clase" in line for line in logs), logs)

    def test_live_transcript_keeps_all_persisted_fragments_and_class_identity(self):
        repository = Mock()
        transcriber = Mock()
        transcriber.transcribir.side_effect = lambda audio, offset: [{"ini": offset, "fin": offset+1, "texto": str(offset)}]
        cfg = {"ajustes": {}}
        with patch.object(bootstrap, "cargar", return_value=cfg), patch.object(bootstrap, "build_transcriber", return_value=transcriber):
            engine = bootstrap.build_motor(log=lambda _: None, repository=repository)
        engine._reset_live_transcript("current", "Matemáticas")
        for n in range(80):
            engine.cola_trans.put(("frag", "current", None, n))
        engine.cola_trans.put(("frag", "previous", None, 100))
        engine.cola_trans.put(("fin",))
        with patch.object(engine, "guardar_estado"):
            engine._bucle_transcripcion()
        cid, subject, segments = engine.live_transcript()
        self.assertEqual((cid, subject), ("current", "Matemáticas"))
        self.assertEqual([s["ini"] for s in segments], list(range(80)))
        self.assertEqual(repository.anadir_segmentos.call_count, 81)
        engine._reset_live_transcript("next", "Web")
        engine._append_live_segments("current", segments)
        self.assertEqual(engine.live_transcript(), ("next", "Web", []))

    def test_close_schedules_summary_with_same_repository(self):
        self.run_close()

    def test_close_without_local_summaries(self):
        self.run_close(enabled=False)

    def test_qt_disabled_does_not_schedule_summary_even_with_provider(self):
        self.run_close(qt_preference=False)

    def test_qt_enabled_schedules_summary(self):
        self.run_close(qt_preference=True)

    def test_incomplete_transcription_does_not_schedule_summary(self):
        self.run_close(failed=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
