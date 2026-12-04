"""Academic editing operations for the desktop.

The controller supplies state and scheduling; operations do not own a QObject.
"""
from estudio.domain import academics
from estudio.application.academics import import_schedule


def import_schedule_action(controller, raw):
    def work():
        count = 0
        def edit(cfg):
            nonlocal count
            count = import_schedule(cfg, raw)
        controller._edit_config(edit)
        return f"Horario importado: {count} franjas nuevas."
    controller._action(work)


def save_subject(controller, sid, name, color):
    controller._action(lambda: controller._edit_config(lambda cfg: academics.add_subject(cfg, name, color, sid)), note="Asignatura guardada.")


def remove_subject(controller, sid):
    controller._action(lambda: controller._edit_config(lambda cfg: academics.remove_subject(cfg, sid, controller.repo.listar())), note="Asignatura eliminada.")


def save_slot(controller, index, day, start, end, subject, room):
    controller._action(lambda: controller._edit_config(lambda cfg: academics.save_slot(cfg, index, day, start, end, subject, room)), note="Horario guardado.")


def remove_slot(controller, index):
    controller._action(lambda: controller._edit_config(lambda cfg: academics.remove_slot(cfg, index)), note="Franja eliminada.")
