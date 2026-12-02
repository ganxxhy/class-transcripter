"""Desktop preferences, login registration and notification events, without Qt."""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys
import tempfile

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


def login_command(script, data_dir=None):
    if getattr(sys, "frozen", False):
        command = [os.environ.get("APPIMAGE", sys.executable)]
    else:
        python = Path(sys.executable)
        if sys.platform == "win32" and python.with_name("pythonw.exe").is_file():
            python = python.with_name("pythonw.exe")
        path = Path(script).resolve()
        command = ([str(python), "-m", "estudio"] if path.name == "__main__.py"
                   else [str(python), str(path)])
    command.append("--desktop-autostart")
    if data_dir is not None:
        command.extend(("--data-dir", str(Path(data_dir).resolve())))
    return command


def desktop_exec(command):
    # Desktop Entry string escaping followed by Exec quoting, including field codes.
    if any("\n" in s or "\r" in s or "\x00" in s for s in command):
        raise ValueError("Ruta de inicio no válida.")
    def quote(s):
        s = s.replace("%", "%%")
        s = "".join("\\"+c if c in '\\"`$' else c for c in s)
        return ('"'+s+'"').replace("\\", "\\\\")
    return " ".join(quote(s) for s in command)


class LoginRegistration:
    """Owns the official startup entry, or an isolated entry for explicit test data."""
    def __init__(self, script, data_dir=None, *, platform=None, config_home=None, allow_isolated=False):
        self.platform = sys.platform if platform is None else platform
        self.command = login_command(script, data_dir)
        suffix = "" if data_dir is None else "-"+sha256(str(Path(data_dir).resolve()).encode()).hexdigest()[:12]
        self.name = ("AgenteClases" if self.platform == "win32" else "estudio") if not suffix else "EstudioQt"+suffix
        home = Path(config_home or os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")
        if not home.is_absolute():
            home = Path.home()/".config"
        self.isolated = bool(suffix)
        self.allow_isolated = allow_isolated
        self.path = home / "autostart" / (self.name+".desktop")

    @property
    def supported(self):
        return (not self.isolated or self.allow_isolated) and (self.platform == "win32" or self.platform.startswith("linux"))

    def enabled(self):
        if not self.supported:
            return False
        if self.platform == "win32":
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                    value = winreg.QueryValueEx(key, self.name)[0]
                    return value == subprocess.list2cmdline(self.command) if self.isolated else bool(value)
            except FileNotFoundError:
                return False
        if self.platform.startswith("linux"):
            try:
                contents = self.path.read_text(encoding="utf-8")
                return contents == self._desktop_file() if self.isolated else bool(contents) and "Hidden=true" not in contents and "X-GNOME-Autostart-enabled=false" not in contents
            except FileNotFoundError:
                return False
        return False

    def _desktop_file(self):
        return "[Desktop Entry]\nType=Application\nName=Estudio\nExec="+desktop_exec(self.command)+"\nTerminal=false\nHidden=false\n"

    def set(self, enabled):
        if not self.supported:
            raise RuntimeError("Inicio con el sistema no disponible.")
        if self.platform == "win32":
            import winreg
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    winreg.SetValueEx(key, self.name, 0, winreg.REG_SZ, subprocess.list2cmdline(self.command))
                else:
                    try:
                        winreg.DeleteValue(key, self.name)
                    except FileNotFoundError:
                        pass
        elif enabled:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(dir=self.path.parent, prefix=".estudio-")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(self._desktop_file())
                os.replace(temp, self.path)
            finally:
                Path(temp).unlink(missing_ok=True)
        else:
            self.path.unlink(missing_ok=True)


def cleanup_test_startups(*, platform=None, config_home=None):
    """Remove only previous isolated Estudio registrations, not the normal entry."""
    import re
    platform = platform or sys.platform
    pattern = re.compile(r"EstudioQt-[0-9a-f]{12}", re.I)
    def owned(name, command):
        return bool(pattern.fullmatch(name) and isinstance(command, str)
                    and "--desktop-autostart" in command and "--data-dir" in command)
    removed = []
    if platform == "win32":
        import winreg
        run = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
                entries = [winreg.EnumValue(key, i) for i in range(winreg.QueryInfoKey(key)[1])]
                for name, value, _ in entries:
                    if owned(name, value):
                        winreg.DeleteValue(key, name)
                        removed.append(name)
        except FileNotFoundError:
            pass
        for suffix in ("Run", "Run32"):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved" + "\\" + suffix, 0, winreg.KEY_SET_VALUE) as key:
                    for name in removed:
                        try:
                            winreg.DeleteValue(key, name)
                        except FileNotFoundError:
                            pass
            except FileNotFoundError:
                pass
    elif platform.startswith("linux"):
        folder = LoginRegistration(__file__, platform=platform, config_home=config_home).path.parent
        for path in folder.glob("EstudioQt-*.desktop"):
            if not path.is_symlink() and owned(path.stem, path.read_text(encoding="utf-8")):
                path.unlink()
                removed.append(path.stem)
    return removed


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
