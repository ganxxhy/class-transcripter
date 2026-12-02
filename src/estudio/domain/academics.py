"""Subject identity and timetable editing rules over existing academic records."""
import re
import unicodedata
import uuid

DAYS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
PALETTE = ("#2563EB", "#0E9F8E", "#D9468A", "#F08C00", "#4F7A28", "#B45309", "#475569", "#BE185D", "#0369A1", "#64748B")


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value).strip().lower()) if not unicodedata.combining(c))


def minutes(value):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(value)):
        raise ValueError("Usa una hora válida en formato HH:MM (00:00–23:59).")
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def color(value):
    return value if re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)) else PALETTE[0]


def add_subject(cfg, name, chosen_color, subject_id=""):
    name = str(name).strip()
    if not name or len(name) > 120:
        raise ValueError("Introduce un nombre de asignatura de 1 a 120 caracteres.")
    subjects = cfg["asignaturas"]
    if any(normalized(s["nombre"]) == normalized(name) and s["id"] != subject_id for s in subjects):
        raise ValueError("Ya existe una asignatura con ese nombre.")
    if subject_id:
        subject = next((s for s in subjects if s["id"] == subject_id), None)
        if subject is None:
            raise ValueError("La asignatura ya no existe.")
        subject.update(nombre=name, color=color(chosen_color))
    else:
        subject_id = "asig_" + uuid.uuid4().hex[:12]
        subjects.append({"id": subject_id, "nombre": name, "color": color(chosen_color)})
    return subject_id


def remove_subject(cfg, subject_id, records):
    if any(c.get("asignatura") == subject_id for c in records):
        raise ValueError("La asignatura conserva clases. Mueve o elimina esas clases primero.")
    if any(h.get("asignatura") == subject_id for h in cfg["horario"]):
        raise ValueError("Elimina primero las franjas de esta asignatura del horario.")
    cfg["asignaturas"] = [s for s in cfg["asignaturas"] if s["id"] != subject_id]


def save_slot(cfg, index, day, start, end, subject, room):
    day = normalized(day)
    if day not in DAYS or subject not in {s["id"] for s in cfg["asignaturas"]}:
        raise ValueError("Selecciona un día y una asignatura válidos.")
    a, b = minutes(start), minutes(end)
    if a >= b:
        raise ValueError("La hora de fin debe ser posterior al inicio.")
    schedule = cfg["horario"]
    if index < -1 or index >= len(schedule):
        raise ValueError("La franja ya no existe.")
    for i, item in enumerate(schedule):
        if i != index and normalized(item["dia"]) == day and max(a, minutes(item["inicio"])) < min(b, minutes(item["fin"])):
            raise ValueError("Esta franja se solapa con otra clase del mismo día.")
    item = {"dia": day, "inicio": start, "fin": end, "asignatura": subject, "aula": str(room).strip()[:120]}
    if index == -1:
        schedule.append(item)
    else:
        schedule[index] = {**schedule[index], **item}


def remove_slot(cfg, index):
    if not 0 <= index < len(cfg["horario"]):
        raise ValueError("La franja ya no existe.")
    cfg["horario"].pop(index)


def valid_schedule(cfg):
    if not cfg.get('horario'):
        return False
    try:
        checked = {'asignaturas': cfg['asignaturas'], 'horario': []}
        for h in cfg['horario']:
            save_slot(checked, -1, h['dia'], h['inicio'], h['fin'], h['asignatura'], h.get('aula', ''))
    except (ValueError, KeyError, TypeError):
        return False
    return True


def subject_name(cfg, aid):
    for a in cfg["asignaturas"]:
        if a["id"] == aid:
            return a["nombre"]
    return aid or "Sin asignatura"
