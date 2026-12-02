"""Task classification and grouping for presentation."""
from datetime import date
from estudio.domain.academics import normalized

TYPES = {"examen": "Examen", "trabajo": "Trabajo", "entrega": "Entrega", "fecha": "Fecha", "aviso": "Aviso", "comentario": "Comentario"}



def task_date_bucket(value, today):
    """Classify dates relative to the local calendar, without assuming completion."""
    try:
        due = date.fromisoformat(value)
    except (ValueError, TypeError):
        return "undated"
    delta = (due - today).days
    return "past" if delta < 0 else "today" if delta == 0 else "week" if delta < 7 else "later"


def task_groups(tasks, subjects):
    """Keep every task, including records without a current subject, in one group."""
    groups = {"subject:" + s["id"]: {"key": "subject:" + s["id"],
              "name": s["name"], "color": s["color"], "tasks": [], "exams": []}
              for s in subjects}
    for item in tasks:
        sid = item.get("subjectId") or ""
        key = "subject:" + sid
        if key not in groups:
            groups[key] = {"key": key, "name": item["subject"] + " (sin asignatura actual)" if sid else "Sin asignatura",
                           "color": item["color"], "tasks": [], "exams": []}
        groups[key]["exams" if item["type"] == "examen" else "tasks"].append(item)
    return sorted(groups.values(), key=lambda g: (g["key"] == "subject:", normalized(g["name"]), g["key"]))
