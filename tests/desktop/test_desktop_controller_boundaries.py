"""Preserve the Qt boundary and exercise extracted desktop actions without a GUI."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from estudio.presentation.desktop.controllers import academics, recording, library, integrations

DESKTOP = ROOT / "src/estudio/presentation/desktop"


def ast_data(node):
    """Stable AST representation including empty fields on every Python version."""
    if isinstance(node, ast.AST):
        return [type(node).__name__, [[name, ast_data(value)] for name, value in ast.iter_fields(node)]]
    if isinstance(node, list):
        return [ast_data(value) for value in node]
    return node


class ControllerBoundaryTests(unittest.TestCase):
    def test_controller_declaration_contract(self):
        tree = ast.parse((DESKTOP / "controller.py").read_text(encoding="utf-8"))
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "DesktopController")
        # Includes signal declarations, property/slot decorators, argument names,
        # defaults and declaration order from the last validated controller.
        contract = [(node.name, ast_data(node.args), [ast_data(d) for d in node.decorator_list])
                    if isinstance(node, ast.FunctionDef) else ast_data(node) for node in cls.body]
        digest = hashlib.sha256(json.dumps(contract, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(digest, "a08975e466e1d0f241cb0bf7fa891ccfef82de5df4b74bee50e83277b2e2a69b")

    def test_all_delegates_have_unique_targets_and_forward_arguments(self):
        tree = ast.parse((DESKTOP / "controller.py").read_text(encoding="utf-8"))
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef))
        aliases = {alias.asname: alias.name for node in tree.body
                   if isinstance(node, ast.ImportFrom) and node.module == "controllers"
                   for alias in node.names}
        delegates = {}
        for alias, module in aliases.items():
            target_tree = ast.parse((DESKTOP / "controllers" / (module + ".py")).read_text(encoding="utf-8"))
            functions = [node for node in target_tree.body if isinstance(node, ast.FunctionDef)]
            self.assertEqual(len(functions), len({node.name for node in functions}), module)
            for node in functions:
                self.assertEqual(node.args.args[0].arg, "controller")
                self.assertFalse(node.decorator_list)
                delegates[alias, node.name] = node
            for node in ast.walk(target_tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(node.module, "estudio.presentation.desktop.controller")
                    self.assertFalse(node.level and node.module == "controller")
        seen = set()
        for node in cls.body:
            if not isinstance(node, ast.FunctionDef) or len(node.body) != 1 or not isinstance(node.body[0], ast.Return):
                continue
            call = node.body[0].value
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute) or not isinstance(call.func.value, ast.Name) or call.func.value.id not in aliases:
                continue
            key = (call.func.value.id, call.func.attr)
            self.assertIn(key, delegates)
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertEqual([arg.id for arg in call.args], [arg.arg for arg in node.args.args])
            self.assertEqual([(kw.arg, kw.value.id) for kw in call.keywords], [(arg.arg, arg.arg) for arg in node.args.kwonlyargs])
            target = delegates[key]
            self.assertEqual([arg.arg for arg in target.args.args[1:]], [arg.arg for arg in node.args.args[1:]])
            self.assertEqual([arg.arg for arg in target.args.kwonlyargs], [arg.arg for arg in node.args.kwonlyargs])
        self.assertEqual(seen, set(delegates))
        self.assertEqual(len(seen), 74)

    def test_schedule_action_uses_real_application_import(self):
        cfg = {"asignaturas": [], "horario": []}
        controller = Mock()
        controller._edit_config.side_effect = lambda edit: edit(cfg)
        raw = json.dumps({"asignaturas": [{"id": "math", "nombre": "Math"}],
                          "horario": [{"dia": "lunes", "inicio": "09:00", "fin": "10:00", "asignatura": "math"}]})
        academics.import_schedule_action(controller, raw)
        work = controller._action.call_args.args[0]
        self.assertEqual(cfg["horario"], [])
        self.assertEqual(work(), "Horario importado: 1 franjas nuevas.")
        self.assertEqual(work(), "Horario importado: 0 franjas nuevas.")
        self.assertEqual(len(cfg["horario"]), 1)

    def test_recording_uses_worker_and_preparation_guard(self):
        controller = Mock()
        motor = SimpleNamespace(cargando_modelo=True, model_load_failed=False, transcriptor=SimpleNamespace(modelo=object()))
        controller.session.motor = motor
        controller._require_recording_ready.side_effect = lambda: recording.require_recording_ready(controller)
        recording.start_recording(controller, "math")
        self.assertFalse(controller._auto_pending)
        work = controller._action.call_args.args[0]
        with self.assertRaises(RuntimeError):
            work()
        controller.session.start_recording.assert_not_called()
        motor.cargando_modelo = False
        work()
        controller.session.start_recording.assert_called_once_with("manual", "math")

    def test_recording_source_forwarding(self):
        for source in ("system", "both"):
            controller = Mock()
            recording.start_recording(controller, "math", source)
            controller._action.call_args.args[0]()
            controller.session.start_recording.assert_called_once_with("manual", "math", source=source)
        controller = Mock()
        recording.start_recording(controller, "")
        controller._action.call_args.args[0]()
        controller.session.start_recording.assert_called_once_with("auto", None)

    def test_summary_action_retains_job_ownership_and_busy_guard(self):
        controller = Mock(busy=False, _summary_running=False)
        library.generate_summary(controller, "class-1")
        self.assertTrue(controller._summary_running)
        self.assertEqual(controller._summary_target_id, "class-1")
        work = controller._summary_executor.submit.call_args.args[0]
        controller.session.generate_manual_summary.assert_not_called()
        work()
        controller.session.generate_manual_summary.assert_called_once_with("class-1")
        done = controller._summary_executor.submit.return_value.add_done_callback.call_args.args[0]
        done(Mock(exception=Mock(return_value=None)))
        controller.resultReady.emit.assert_called_once_with("summary", None, None)
        library.generate_summary(controller, "class-2")
        controller._summary_executor.submit.assert_called_once()
        self.assertEqual(controller._summary_target_id, "class-1")

    def test_isolated_mcp_and_update_guards(self):
        controller = Mock(busy=False, _snapshot={"active": True}, _summary_running=False)
        with patch.dict(os.environ, {"AGENTE_CLASES_DATOS": "isolated"}):
            integrations.set_mcp_integration(controller, True)
            with self.assertRaisesRegex(RuntimeError, "aisladas"):
                controller._action.call_args.args[0]()
        with patch('estudio.version.VERSION', '1.5.0.dev0'):
            integrations.request_update(controller)
            controller.stopAndExit.assert_not_called()
        with patch('estudio.version.VERSION', '1.4.0'):
            integrations.request_update(controller)
            controller.stopAndExit.assert_not_called()
            controller._snapshot = {}
            controller.session.automatic_summary_pending.return_value = False
            integrations.request_update(controller)
            controller.stopAndExit.assert_called_once()
            self.assertTrue(controller.update_after_exit)

    def test_development_manual_update_check_reports_disabled(self):
        from estudio.infrastructure.system import updates
        controller = Mock(busy=False)
        controller._collect.return_value = {}
        with patch('estudio.version.VERSION', '1.5.0.dev42'), patch.object(updates, 'buscar') as lookup:
            integrations.check_updates(controller)
            result = controller._submit.call_args.args[1]()
            lookup.assert_not_called()
            self.assertEqual(result['updateVersion'], '')
            self.assertIn('1.5.0.dev42', controller._collect.call_args.kwargs['note'])

    @unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 not installed")
    def test_qt_metaobject_and_direct_delegation(self):
        from estudio.presentation.desktop.controller import DesktopController
        from estudio.presentation.desktop.controllers import maintenance
        meta = DesktopController.staticMetaObject
        for name in ("startRecording(QString)", "startRecording(QString,QString)", "createSubjectAndRecord(QString,QString)", "createSubjectAndRecord(QString,QString,QString)", "saveSubject(QString,QString,QString)", "installAcceleration()", "requestUpdate()"):
            self.assertGreaterEqual(meta.indexOfMethod(name), 0, name)
        for name in ("state", "model", "settings", "detail", "busy", "appearance"):
            self.assertGreaterEqual(meta.indexOfProperty(name), 0, name)
        # Calling the unbound Python slot permits testing forwarding without
        # instantiating the controller, opening a window, or launching a job.
        target = Mock()
        with patch.object(maintenance, "install_acceleration") as install:
            DesktopController.installAcceleration(target)
            install.assert_called_once_with(target)
        with patch.object(maintenance, "run_acceleration_install") as install:
            DesktopController._install_acceleration(target, target.session.install_intel, "OpenVINO")
            install.assert_called_once_with(target, target.session.install_intel, "OpenVINO")


if __name__ == "__main__":
    unittest.main(verbosity=2)
