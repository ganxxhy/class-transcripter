"""Effective recording windows: preserve margins and inter-class break ownership."""
from datetime import datetime, timedelta

DAYS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
_ACCENTS = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouaeiou")


def _normalize_day(nombre):
    return nombre.strip().lower().translate(_ACCENTS)


def _at_time(fecha, texto):
    h, m = texto.split(":")
    return fecha.replace(hour=int(h), minute=int(m), second=0, microsecond=0)


def daily_slots(cfg, ahora):
    """Return sorted slots with scheduled and effective start/end times."""
    aj = cfg["ajustes"]
    m_ini = timedelta(minutes=aj["margen_inicio_min"])
    m_desc = timedelta(minutes=aj["margen_descanso_min"])
    m_fin = timedelta(minutes=aj["margen_fin_min"])
    hoy = DAYS[ahora.weekday()]
    base = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    fr = []
    for h in cfg["horario"]:
        if _normalize_day(h["dia"]) != hoy:
            continue
        fr.append({**h, "ini": _at_time(base, h["inicio"]), "fin_dt": _at_time(base, h["fin"])})
    fr.sort(key=lambda x: x["ini"])
    prev_fin_ef = None
    for i, f in enumerate(fr):
        sig = fr[i + 1] if i + 1 < len(fr) else None
        ini_ef = f["ini"] - m_ini
        if prev_fin_ef is not None and ini_ef < prev_fin_ef:
            ini_ef = prev_fin_ef
        if sig is not None and sig["ini"] - f["fin_dt"] <= m_desc:
            fin_ef = sig["ini"]
        else:
            fin_ef = f["fin_dt"] + m_fin
            if sig is not None and fin_ef > sig["ini"] - m_ini:
                fin_ef = max(f["fin_dt"], sig["ini"] - m_ini)
        f["ini_ef"], f["fin_ef"] = ini_ef, fin_ef
        prev_fin_ef = fin_ef
    return fr


def current_subject(cfg, ahora=None):
    """Return the active and next effective slots for the supplied local time."""
    ahora = ahora or datetime.now()
    fr = daily_slots(cfg, ahora)
    actual = next((f for f in fr if f["ini_ef"] <= ahora < f["fin_ef"]), None)
    proxima = next((f for f in fr if f["ini_ef"] > ahora), None)
    return actual, proxima
