"""Presentation models and validated edits, independent of Qt and storage."""
from datetime import datetime, date, timedelta
import re
import unicodedata
import uuid

from .sky import sky_state
from .appearance import preferences
from .summary_policy import automatic_summaries

DAYS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
DAY_LABELS = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
PALETTE = ("#2563EB", "#0E9F8E", "#D9468A", "#F08C00", "#4F7A28", "#B45309", "#475569", "#BE185D", "#0369A1", "#64748B")
STATUS_LABELS = {"listo": "Resumen listo", "pendiente": "Pendiente", "generando": "Resumiendo", "en_cola": "En cola", "error": "Error", "vacio": "Sin texto"}
TYPES = {"examen": "Examen", "trabajo": "Trabajo", "entrega": "Entrega", "fecha": "Fecha", "aviso": "Aviso", "comentario": "Comentario"}


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value).strip().lower()) if not unicodedata.combining(c))


def minutes(value):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(value)):
        raise ValueError("Usa una hora válida en formato HH:MM (00:00–23:59).")
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def color(value):
    return value if re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)) else PALETTE[0]


def duration(seconds):
    seconds = max(0, int(seconds or 0))
    hours, remainder = divmod(seconds, 3600)
    mins = remainder // 60
    return f"{hours} h {mins:02d} min" if hours else f"{mins} min"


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


def class_state(record, capturing_id=None):
    """The repository stays open until its last audio fragment is transcribed."""
    opened = bool(record.get("en_curso"))
    capturing = opened and (capturing_id is None or record.get("id") == capturing_id)
    transcribing = opened and not capturing
    summary_state = record.get("estado_resumen", "pendiente")
    summary_busy = summary_state in ("en_cola", "generando")
    return {"status": "En curso" if capturing else "Transcribiendo" if transcribing else STATUS_LABELS.get(summary_state, "Pendiente"),
            "active": capturing, "transcribing": transcribing, "summaryProcessing": summary_busy,
            "processing": transcribing or summary_busy, "ready": not opened and summary_state == "listo"}


def transcription_segments(record):
    result = []
    for segment in record.get("segmentos", []):
        t = max(0, int(segment.get("ini") or 0))
        result.append({"time": f"{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}", "text": str(segment.get("texto", ""))})
    return result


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


STATISTICS_RANGES = ("7d", "28d", "90d", "all")


def statistics_range(cfg):
    value = cfg.get("ajustes", {}).get("jornada_statistics_range", "28d")
    return value if value in STATISTICS_RANGES else "28d"


def save_statistics_range(cfg, value):
    if value not in STATISTICS_RANGES:
        raise ValueError("Elige un periodo de estadísticas válido.")
    settings = cfg.setdefault("ajustes", {})
    settings["jornada_statistics_range"] = value
    settings.pop("jornada_statistics_view", None)


def statistics_overview(classes, today, selected):
    """One date window for chart, KPIs and subject distribution.

    Historic dates use the stored class date, not the current timetable.
    Buckets are calendar weeks/months (partial at the window boundaries).
    """
    dated = []
    for entry in classes:
        try:
            day = date.fromisoformat(entry["date"])
        except (ValueError, TypeError, KeyError):
            continue
        if day <= today:
            dated.append((day, entry))
    length = {"7d": 7, "28d": 28, "90d": 90}.get(selected)
    start = today - timedelta(days=length-1) if length else min((d for d, _ in dated), default=today)
    rows = [(d, e) for d, e in dated if d >= start]
    grain = "day" if selected == "7d" else "week" if length else "month"
    if not length and (today.year-start.year)*12+today.month-start.month >= 24:
        grain = "year"
    def seconds(entry):
        return max(0, entry["seconds"])
    total = sum(seconds(e) for _, e in rows)
    def period_total(first, last):
        return sum(seconds(e) for d,e in dated if first <= d <= last)
    buckets = []
    cursor = start
    while cursor <= today:
        if grain == "day":
            next_day = cursor + timedelta(days=1)
            label = cursor.strftime("%d/%m")
        elif grain == "week":
            next_day = cursor + timedelta(days=7-cursor.weekday())
            label = cursor.strftime("%d/%m")
        elif grain == "month":
            next_day = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
            label = MONTHS[cursor.month-1][:3] + " " + str(cursor.year)[-2:]
        else:
            next_day = date(cursor.year+1, 1, 1)
            label = str(cursor.year)
        last = min(today, next_day-timedelta(days=1))
        buckets.append({"start": cursor, "end": last, "label": label, "seconds": 0, "classes": 0})
        cursor = next_day
    # Assign in O(n log b) rather than scanning history separately per bucket.
    from bisect import bisect_right
    boundaries = [b["start"] for b in buckets]
    subjects, active = {}, {}
    for day, entry in rows:
        secs = seconds(entry)
        b = buckets[bisect_right(boundaries, day)-1]
        b["seconds"] += secs
        b["classes"] += 1
        if secs:
            active[day] = active.get(day, 0) + secs
        key = entry["subjectId"] or ""
        g = subjects.setdefault(key, {"id": key, "name": entry["subject"], "color": entry["color"], "seconds": 0, "classes": 0})
        g["seconds"] += secs
        g["classes"] += 1
    for b in buckets:
        first, last = b.pop("start"), b.pop("end")
        b["date"] = first.isoformat()
        b["detail"] = first.strftime("%d/%m/%Y") if first == last else first.strftime("%d/%m/%Y") + " – " + last.strftime("%d/%m/%Y")
        b["duration"] = duration(b["seconds"])
    ranked = sorted(subjects.values(), key=lambda x: (-x["seconds"], normalized(x["name"]), x["id"]))
    for g in ranked:
        g["duration"] = duration(g["seconds"])
        g["percent"] = g["seconds"]*100/total if total else 0
    peak = max(active, key=lambda d: (active[d], d)) if active else None
    previous = period_total(start-timedelta(days=length), start-timedelta(days=1)) if length else None
    week_start = today-timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    return {"totalSeconds": total, "duration": duration(total), "classCount": len(rows),
            "readyCount": sum(e["ready"] for _,e in rows), "activeDays": len(active),
            "average": duration(total/len(active)) if active else "", "grain": grain,
            "buckets": buckets, "subjects": ranked, "start": start.isoformat(), "end": today.isoformat(),
            "previousDuration": duration(previous) if previous is not None else "",
            "previousPercent": round((total-previous)*100/previous) if previous else None,
            "bestDay": peak.strftime("%d/%m/%Y") if peak else "", "bestDuration": duration(active[peak]) if peak else "",
            "weekDuration": duration(period_total(week_start,today)), "monthDuration": duration(period_total(month_start,today)),
            "missingDateCount": len(classes)-len(dated)}


def daily_statistics(classes, today):
    """Use the same transcribed durations as the weekly overview."""
    days = [(today - timedelta(days=i)).isoformat() for i in range(27, -1, -1)]
    totals = dict.fromkeys(days, 0)
    subjects = {}
    for entry in classes:
        if entry["date"] not in totals:
            continue
        seconds = max(0, entry["seconds"])
        totals[entry["date"]] += seconds
        if not seconds:
            continue
        sid = entry["subjectId"] or ""
        group = subjects.setdefault(sid, {"id": sid, "name": entry["subject"],
                                         "color": entry["color"], "seconds": 0})
        group["seconds"] += seconds
    daily = [{"date": day, "label": date.fromisoformat(day).strftime("%d/%m"),
              "seconds": totals[day], "duration": duration(totals[day])} for day in days]
    ranked = sorted(subjects.values(), key=lambda item: (-item["seconds"], normalized(item["name"]), item["id"]))
    for item in ranked:
        item["duration"] = duration(item["seconds"])
    return daily, ranked


def dashboard(cfg, records, completed, now=None, *, zone="", capturing_id=None):
    now = now or datetime.now().astimezone()
    today = now.date().isoformat()
    today_day = DAYS[now.weekday()]
    subjects = [{"id": s["id"], "name": s["nombre"], "color": color(s.get("color"))} for s in cfg["asignaturas"]]
    subject_map = {s["id"]: s for s in subjects}
    classes, tasks, schedule = [], [], []
    recorded = 0
    for record in records:
        summary = record.get("resumen") or {}
        subject = subject_map.get(record.get("asignatura"), {})
        state = class_state(record, capturing_id)
        seconds = int(record.get("duracion_s") or 0)
        recorded += seconds
        entry = {"id": record["id"], "subjectId": record.get("asignatura", ""), "subject": subject.get("name", record.get("nombre_asignatura") or "Sin asignatura"),
                 "title": summary.get("titulo") or record.get("nombre_asignatura") or "Clase", "date": record.get("fecha") or "",
                 "color": subject.get("color", PALETTE[0]), **state, "duration": duration(seconds), "seconds": seconds, "segments": int(record.get("n_segmentos") or 0)}
        classes.append(entry)
        for i, item in enumerate(summary.get("destacados") or []):
            if not isinstance(item, dict) or not item.get("titulo"):
                continue
            key = f"{record['id']}~{i}"
            tasks.append({"key": key, "classId": record["id"], "title": item["titulo"], "detail": item.get("detalle") or "", "date": item.get("fecha_iso") or "",
                          "dateBucket": task_date_bucket(item.get("fecha_iso"), now.date()),
                          "type": item.get("tipo", "aviso"), "label": TYPES.get(item.get("tipo"), "Aviso"), "subject": entry["subject"], "subjectId": entry["subjectId"], "color": entry["color"], "done": key in completed})
    classes.sort(key=lambda c: c["id"], reverse=True)
    tasks.sort(key=lambda t: (t["done"], t["date"] or "9999", t["title"].lower()))
    for i, slot in enumerate(cfg["horario"]):
        day = normalized(slot.get("dia", ""))
        if day not in DAYS:
            continue
        try:
            start, end = minutes(slot["inicio"]), minutes(slot["fin"])
        except (ValueError, KeyError):
            continue
        if end <= start:
            continue
        subject = subject_map.get(slot.get("asignatura"), {})
        schedule.append({"index": i, "day": day, "dayIndex": DAYS.index(day), "dayLabel": DAY_LABELS[DAYS.index(day)], "start": slot["inicio"], "end": slot["fin"],
                         "startMin": start, "endMin": end, "subjectId": slot.get("asignatura", ""), "subject": subject.get("name", "Sin asignatura"),
                         "room": slot.get("aula") or "", "color": subject.get("color", PALETTE[0])})
    schedule.sort(key=lambda h: (h["dayIndex"], h["startMin"]))
    now_min = now.hour * 60 + now.minute
    today_slots = [dict(h) for h in schedule if h["day"] == today_day]
    for slot in today_slots:
        state = "En curso" if slot["startMin"] <= now_min < slot["endMin"] else "Próxima" if slot["startMin"] > now_min else "Finalizada"
        matching = [c for c in classes if c["subjectId"] == slot["subjectId"] and c["date"] == today]
        if state == "Finalizada" and matching:
            latest = matching[0]
            if latest["processing"] or latest["ready"] or latest["status"] == "Error":
                state = latest["status"]
        slot["status"] = state
    current = next((h for h in today_slots if h["status"] == "En curso"), None)
    upcoming = next((h for h in today_slots if h["startMin"] > now_min), None)
    # The weekly timetable has no holiday exceptions. Compute the next
    # scheduled start across midnight and the end of the week.
    candidates = []
    for slot in schedule:
        if slot["subjectId"] not in subject_map:
            continue
        delta = (slot["dayIndex"] - now.weekday()) % 7
        if delta == 0 and slot["startMin"] <= now_min:
            delta = 7
        candidates.append((delta, slot["startMin"], slot))
    next_class = {}
    if candidates:
        days_until, _, slot = min(candidates, key=lambda x: (x[0], x[1]))
        next_class = {**slot, "date": (now.date() + timedelta(days=days_until)).isoformat(),
                      "dayText": "Hoy" if days_until == 0 else "Mañana" if days_until == 1 else slot["dayLabel"]}
    week = now.date() - timedelta(days=now.weekday())
    stats = []
    for i in range(6, -1, -1):
        start = week - timedelta(weeks=i)
        end = start + timedelta(days=7)
        secs = sum(c["seconds"] for c in classes if start.isoformat() <= c["date"] < end.isoformat())
        stats.append({"label": start.strftime("%d/%m"), "seconds": secs, "duration": duration(secs)})
    daily, by_subject = daily_statistics(classes, now.date())
    scheduled_seconds = sum((h["endMin"] - h["startMin"]) * 60 for h in schedule)
    pending = [t for t in tasks if not t["done"] and t["type"] in ("examen", "trabajo", "entrega")]
    # Subject cards and their detail page share one set of metrics. The
    # chronological class list remains intact, including orphaned records.
    for subject in subjects:
        sid = subject["id"]
        matching = [c for c in classes if c["subjectId"] == sid]
        following = [c for c in candidates if c[2]["subjectId"] == sid]
        subject["classCount"] = len(matching)
        subject["readyCount"] = sum(c["ready"] for c in matching)
        subject["duration"] = duration(sum(c["seconds"] for c in matching))
        subject["pendingCount"] = sum(t["subjectId"] == sid and t["type"] != "examen" for t in pending)
        subject["examCount"] = sum(t["subjectId"] == sid and t["type"] == "examen" for t in pending)
        subject["nextClass"] = {}
        if following:
            delta, _, slot = min(following, key=lambda x: (x[0], x[1]))
            subject["nextClass"] = {**slot, "date": (now.date() + timedelta(days=delta)).isoformat(),
                                    "dayText": "Hoy" if delta == 0 else "Mañana" if delta == 1 else slot["dayLabel"]}
    return {"name": (cfg.get("perfil") or {}).get("nombre", ""), "studies": (cfg.get("perfil") or {}).get("estudios", ""), "subjects": subjects,
            "classes": classes, "tasks": tasks, "taskGroups": task_groups(tasks, subjects), "pending": pending, "today": today_slots, "schedule": schedule, "current": current or {}, "upcoming": upcoming or {}, "nextClass": next_class,
            "greeting": "Buenos días" if now.hour < 13 else "Buenas tardes" if now.hour < 21 else "Buenas noches", "dateLabel": f"{DAY_LABELS[now.weekday()]}, {now.day} de {MONTHS[now.month-1]}",
            "appearance": preferences(cfg), "autoSummaries": automatic_summaries(cfg), "sky": sky_state(now, cfg.get("ajustes", {}).get("jornada_sky_city", "auto"), zone, cfg.get("ajustes", {}).get("jornada_sky_ip"), preferences(cfg)["weatherMode"]), "timeLabel": now.strftime("%H:%M"), "nowMin": now_min, "todayIndex": now.weekday(), "stats": stats, "totalDuration": duration(recorded),
            "readyCount": sum(c["ready"] for c in classes), "weekDuration": stats[-1]["duration"],
            "statisticsRange": statistics_range(cfg), "statisticsOverview": statistics_overview(classes, now.date(), statistics_range(cfg)),
            "dailyStats": daily, "subjectStats": by_subject,
            "plannedWeekDuration": duration(scheduled_seconds), "plannedWeekSeconds": scheduled_seconds,
            "withoutSummaryCount": sum(not c["active"] and not c["transcribing"] and not c["ready"] and c["status"] != "Sin texto" for c in classes)}


def _summary_blocks(record):
    """Use the stored summary schema, not headings parsed out of prose."""
    summary = record.get("resumen") or {}
    if not summary.get("resumen"):
        return []
    blocks = [("summary", "Resumen de la clase", "doc", summary["resumen"])]
    if summary.get("puntos_clave"):
        blocks.append(("keyPoints", "Puntos clave", "list", "\n".join(f"- {p}" for p in summary["puntos_clave"])))
    if summary.get("conceptos"):
        blocks.append(("concepts", "Conceptos", "book", "\n".join(f"- **{p.get('termino', '')}**: {p.get('explicacion', '')}" for p in summary["conceptos"] if isinstance(p, dict))))
    if summary.get("tareas"):
        blocks.append(("tasks", "Tareas", "check", "\n".join(f"- {p}" for p in summary["tareas"])))
    if summary.get("destacados"):
        blocks.append(("highlights", "Destacados", "calendar", "\n".join(f"- {p.get('titulo', '')} · {p.get('fecha_iso') or 'Sin fecha'} — {p.get('detalle', '')}" for p in summary["destacados"] if isinstance(p, dict))))
    return blocks


def class_document(record):
    blocks = _summary_blocks(record)
    if not blocks:
        return ""
    summary = record.get("resumen") or {}
    title = summary.get("titulo") or record.get("nombre_asignatura") or "Clase"
    lines = [f"# {title}", "", f"{record.get('nombre_asignatura', '')} · {record.get('fecha', '')}", ""]
    for key, label, _, body in blocks:
        if key != "summary":
            lines += [f"## {label}", ""]
        if body:
            lines.append(body)
        lines.append("")
    return "\n".join(lines).strip()


def summary_sections(record):
    """Independent, escaped reading cards; the complete export stays unchanged."""
    return [{"key": key, "label": label, "icon": icon, "html": printable_html(body)}
            for key, label, icon, body in _summary_blocks(record) if body.strip()]


def transcription_text(record):
    lines = []
    for segment in record.get("segmentos", []):
        t = max(0, int(segment.get("ini") or 0))
        lines.append(f"[{t // 60:02d}:{t % 60:02d}]  {segment.get('texto', '')}")
    return "\n\n".join(lines)


def import_schedule(cfg, raw):
    """Merge a validated schedule without replacing historical subject identifiers."""
    import copy
    import json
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


def printable_html(text):
    """Create a local print document. Treat all user/model text as literal content."""
    import html
    def inline(value):
        escaped = html.escape(value)
        return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", escaped)
    lines = ["<html><body style='color:#0D2340;font-size:11pt'>"]
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("### "):
            lines.append(f"<h3>{inline(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            lines.append(f"<h2 style='color:#2563EB'>{inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            lines.append(f"<h1>{inline(stripped[2:])}</h1>")
        elif stripped.startswith("- "):
            lines.append(f"<p>• {inline(stripped[2:])}</p>")
        else:
            lines.append(f"<p>{inline(stripped)}</p>")
    lines.append("</body></html>")
    return "\n".join(lines)
