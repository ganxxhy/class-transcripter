"""Desktop preferences, login registration and notification events, without Qt."""
from datetime import datetime
import os
import subprocess
import sys

# Compatibility exports for existing developer and desktop callers.
from estudio.infrastructure.system.login_registration import (
    LoginRegistration, cleanup_test_startups, desktop_exec, login_command,
)

CATEGORIES = {"recording": True, "transcription": True, "summary": True,
              "upcoming": False, "error": True, "warning": False, "update": True}
CLOSE_MODES = ("tray", "minimize", "exit", "ask")
START_MODES = ("window", "tray", "minimize")


def preferences(cfg):
    a = cfg.get("ajustes", {})
    close = a.get("jornada_close", "tray")
    start = a.get("jornada_start_window", "window")
    return {"close": close if close in CLOSE_MODES else "tray",
            "startup": start if start in START_MODES else "window",
            "notifications": a.get("jornada_notifications", True) is True,
            "checkUpdates": a.get("jornada_check_updates", True) is True,
            "downloadUpdates": a.get("jornada_download_updates", True) is True,
            "backgroundOnly": a.get("jornada_notify_background", True) is True,
            "categories": {k: (a.get("jornada_notify_"+k, v) is True) for k, v in CATEGORIES.items()}}


def save_preference(cfg, key, value):
    a = cfg.setdefault("ajustes", {})
    if key == "close" and value in CLOSE_MODES:
        a["jornada_close"] = value
    elif key == "startup" and value in START_MODES:
        a["jornada_start_window"] = value
    elif key in ("notifications", "backgroundOnly") and isinstance(value, bool):
        a["jornada_notifications" if key == "notifications" else "jornada_notify_background"] = value
    elif key in ("checkUpdates", "downloadUpdates") and isinstance(value, bool):
        a["jornada_check_updates" if key == "checkUpdates" else "jornada_download_updates"] = value
    elif key in CATEGORIES and isinstance(value, bool):
        a["jornada_notify_"+key] = value
    else:
        raise ValueError("Preferencia de escritorio no válida.")


def window_mode(mode, tray_available):
    return "minimize" if mode == "tray" and not tray_available else mode


def should_notify(prefs, category, foreground):
    return bool(prefs["notifications"] and prefs["categories"].get(category) and
                (not prefs["backgroundOnly"] or not foreground))


class EventTracker:
    """Emit transition notifications, never replay historical classes/logs at launch."""
    def __init__(self):
        self.state = None
        self.classes = None
        self.logs = None
        self.reminded = set()
        self.observed_captures = set()
        self.completed_transcriptions = set()
        self.last_version = None

    def observe(self, state, model, *, now=None, model_fresh=True):
        events = []
        def add(category, title, body, page="Grabaciones", cid=""):
            events.append((category, title, body, page, cid))
        cid = state.get("classId") or ""
        old_id = (self.state or {}).get("classId") or ""
        if self.state is not None and cid != old_id:
            if old_id:
                add("recording", "Grabación finalizada", "Estudio está terminando de procesar el audio.", "Clases", old_id)
            if cid:
                add("recording", "Grabación iniciada", "Estudio está grabando una clase.", "Grabaciones", cid)
        if cid:
            self.observed_captures.add(cid)
        self.state = dict(state)
        if model_fresh:
            current = {c["id"]: c for c in model.get("classes", [])}
            if self.classes is not None:
                for key, c in current.items():
                    old = self.classes.get(key)
                    observed = (old is not None and (old.get("active") or old.get("transcribing"))) or key in self.observed_captures
                    if observed and key not in self.completed_transcriptions and not (c.get("active") or c.get("transcribing")) and c.get("segments", 0) and c.get("status") != "Error":
                        self.completed_transcriptions.add(key)
                        self.observed_captures.discard(key)
                        add("transcription", "Transcripción completada", "Ya puedes consultar el texto de tu clase.", "Clases", key)
                    if c.get("ready") and ((old is not None and not old.get("ready")) or (old is None and observed)):
                        add("summary", "Resumen listo", "Los apuntes están disponibles en Estudio.", "Clases", key)
            self.classes = current
        logs = list(state.get("logs", []))
        if self.logs is not None:
            # Find overlap, including repeated identical log lines and rolling buffer.
            overlap = next((n for n in range(min(len(self.logs), len(logs)), 0, -1) if self.logs[-n:] == logs[:n]), 0)
            from .diagnostics import classify
            for line in logs[overlap:]:
                level = classify(line)
                if level in ("error", "warning"):
                    add(level, "Error de Estudio" if level == "error" else "Aviso técnico", "Consulta el registro para conocer los detalles.", "Registro")
        self.logs = logs
        now = now or datetime.now().astimezone()
        upcoming = model.get("nextClass") or {}
        key = (upcoming.get("date"), upcoming.get("start"), upcoming.get("subjectId"))
        if key[0] == now.date().isoformat() and 0 < upcoming.get("startMin", -1)-(now.hour*60+now.minute) <= 5 and key not in self.reminded:
            self.reminded = {x for x in self.reminded if x[0] == key[0]}
            self.reminded.add(key)
            add("upcoming", "Próxima clase", "Tienes una clase programada en los próximos cinco minutos.", "Horario")
        return events

    def update_event(self, version):
        if not version or version == self.last_version:
            return None
        self.last_version = version
        return ("update", "Actualización disponible", f"Estudio {version} está disponible en GitHub.", "Ajustes", "")


def _system_env():
    env = os.environ.copy()
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def linux_notification(title, body, category):
    # D-Bus service is independent from StatusNotifierItem. Never pass user data.
    args = ["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
            "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.Notify",
            "Estudio", "0", "", title, body, "[]", "{'urgency': <byte 2>}" if category == "error" else "{}", "5000"]
    try:
        result = subprocess.run(args, env=_system_env(), capture_output=True, timeout=3, check=False)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False



def linux_notification_available():
    try:
        result = subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
                                 "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.GetServerInformation"],
                                env=_system_env(), capture_output=True, timeout=3, check=False)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
