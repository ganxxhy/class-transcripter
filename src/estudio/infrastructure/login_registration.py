"""Operating system login registration, independent of desktop presentation."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys
import tempfile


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
