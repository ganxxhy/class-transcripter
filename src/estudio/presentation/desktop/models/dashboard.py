"""Assemble the desktop dashboard from canonical presentation models."""
from datetime import datetime, timedelta
from ..sky import sky_state
from ..appearance import preferences
from estudio.application.summary_policy import automatic_summaries
from estudio.domain.academics import DAYS, PALETTE, normalized, minutes, color
from .formatting import duration
from .classes import class_state
from .tasks import TYPES, task_groups, task_date_bucket
from .statistics import MONTHS, daily_statistics, statistics_range, statistics_overview

DAY_LABELS = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")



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
