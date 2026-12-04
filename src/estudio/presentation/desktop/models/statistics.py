"""Calendar-based statistics for the desktop."""
from datetime import date, timedelta
from estudio.domain.academics import normalized
from .formatting import duration

STATISTICS_RANGES = ("7d", "28d", "90d", "all")

MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")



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
