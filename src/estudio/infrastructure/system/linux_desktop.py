"""Linux desktop integration: menu launcher and autostart (.desktop files).

- install(): writes the launcher, the icon and (optionally) the autostart entry.
- uninstall(): removes them.
- refresh_if_stale(): rewrites them if the AppImage was moved, since they point at its path.
Run it from the app: `--integrar` / `--quitar-integracion`.
"""
import os
import sys
from estudio.paths import source_checkout, source_command, desktop_script

AQUI = os.path.dirname(os.path.abspath(__file__))
NAME = "estudio"


def launch_command():
    """Command that starts the app: the AppImage, or the source checkout's venv."""
    if os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"]]
    command = source_command()
    checkout = source_checkout()
    if checkout:
        venv = checkout / ".venv" / "bin" / "python"
        if venv.exists():
            command[0] = str(venv)
    return command


def _quote(arg):
    """Quoting for the Exec key of a .desktop file."""
    if not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    return '"' + arg.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$") + '"'


def _paths():
    home = os.path.expanduser("~")
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    conf = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return {
        "hub_launcher": os.path.join(data, "applications", "estudio-hub.desktop"),
        "hub_icon": os.path.join(data, "icons", "hicolor", "256x256", "apps", "estudio-hub.png"),
        "launcher": os.path.join(data, "applications", f"{NAME}.desktop"),
        "icon": os.path.join(data, "icons", "hicolor", "256x256", "apps", f"{NAME}.png"),
        "autostart": os.path.join(conf, "autostart", f"{NAME}.desktop"),
    }


def _entry(extra_args, hidden_hint=""):
    exec_line = " ".join(_quote(a) for a in launch_command() + extra_args)
    return (f"[Desktop Entry]\nType=Application\nName=Estudio\n"
            f"Comment=Graba, transcribe y resume tus clases\n"
            f"Exec={exec_line}\nIcon={NAME}\nTerminal=false\nCategories=Education;AudioVideo;\n"
            f"{hidden_hint}")


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def remove_legacy_hub():
    """Remove only Estudio's retired launcher and icon, never the external Claude panel."""
    paths = _paths()
    for key in ("hub_launcher", "hub_icon"):
        try:
            os.remove(paths[key])
        except FileNotFoundError:
            pass


def install(autostart=False):
    p = _paths()
    _write(p["launcher"], _entry([]))
    remove_legacy_hub()
    try:
        from estudio import tema
        os.makedirs(os.path.dirname(p["icon"]), exist_ok=True)
        tema.icono(256).save(p["icon"])
    except Exception:
        pass  # without PIL the launcher still works, just with a generic icon
    if autostart:
        _write(p["autostart"], _entry(["--desktop-autostart"], "X-GNOME-Autostart-enabled=true\n"))


def uninstall():
    for ruta in _paths().values():
        try:
            os.remove(ruta)
        except FileNotFoundError:
            pass


def refresh_if_stale():
    """If the AppImage moved, the launcher and autostart entries point at a dead path."""
    appimage = os.environ.get("APPIMAGE")
    p = _paths()
    remove_legacy_hub()
    if not appimage or not os.path.exists(p["launcher"]):
        return
    with open(p["launcher"], encoding="utf-8") as f:
        if _quote(appimage) in f.read():
            return
    from estudio.infrastructure.system.login_registration import LoginRegistration
    registration = LoginRegistration(desktop_script())
    install(autostart=registration.enabled())
