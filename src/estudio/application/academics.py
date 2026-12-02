"""Academic use cases independent of presentation and persistence."""
import copy
import json

from estudio.domain.academics import PALETTE, add_subject, normalized, save_slot


def import_schedule(cfg, raw):
    """Merge a validated schedule without replacing historical subject identifiers."""
    if len(raw) > 250_000:
        raise ValueError("El JSON supera el límite de tamaño.")
    raw = raw.strip()
    if raw.startswith("```") and raw.endswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        incoming = json.loads(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError("No se pudo leer el JSON del horario.") from exc
    if not isinstance(incoming, dict) or not isinstance(incoming.get("asignaturas"), list) or not isinstance(incoming.get("horario"), list):
        raise ValueError("El JSON debe contener las listas asignaturas y horario.")
    if len(incoming["asignaturas"]) > 100 or len(incoming["horario"]) > 300:
        raise ValueError("El horario supera el número de entradas admitido.")
    result = copy.deepcopy(cfg)
    mapping = {}
    for item in incoming["asignaturas"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not isinstance(item.get("nombre"), str):
            raise ValueError("Cada asignatura necesita id y nombre.")
        sid, name = item["id"], item["nombre"]
        if not sid or sid in mapping or not name.strip():
            raise ValueError("Hay identificadores duplicados o nombres vacíos en el JSON.")
        existing = next((s for s in result["asignaturas"] if normalized(s["nombre"]) == normalized(name)), None)
        mapping[sid] = existing["id"] if existing else add_subject(result, name, item.get("color") or PALETTE[len(result["asignaturas"]) % len(PALETTE)])
    added = 0
    for item in incoming["horario"]:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("dia", "inicio", "fin", "asignatura")) or item["asignatura"] not in mapping:
            raise ValueError("Una franja del JSON no tiene día, horas o asignatura válidos.")
        day, start, end, sid = normalized(item["dia"]), item["inicio"], item["fin"], mapping[item["asignatura"]]
        if any(normalized(h["dia"]) == day and h["inicio"] == start and h["fin"] == end and h["asignatura"] == sid for h in result["horario"]):
            continue
        save_slot(result, -1, day, start, end, sid, item.get("aula") or "")
        added += 1
    cfg["asignaturas"] = result["asignaturas"]
    cfg["horario"] = result["horario"]
    return added
