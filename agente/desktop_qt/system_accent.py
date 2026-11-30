"""Read an explicitly advertised desktop accent; never infer one from a default Qt palette."""
import math
import os
import re
import subprocess
import sys
import time

_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_PORTAL_REPLY = re.compile(
    rf"\(\s*<\s*(?P<nested><\s*)?\(\s*(?:double\s+)?(?P<red>{_NUMBER})\s*,\s*(?:double\s+)?(?P<green>{_NUMBER})\s*,\s*(?:double\s+)?(?P<blue>{_NUMBER})\s*\)\s*>(?(nested)\s*>)\s*,\s*\)"
)


def parse_portal_accent(reply):
    """Decode the GVariant representation of a variant containing (ddd)."""
    match = _PORTAL_REPLY.fullmatch(reply.strip())
    if match is None:
        return None
    rgb = tuple(float(match.group(channel)) for channel in ("red", "green", "blue"))
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in rgb):
        return None
    return "#" + "".join(f"{round(v * 255):02x}" for v in rgb)


def read_linux_accent():
    """Query the optional XDG Settings portal on the user's session bus."""
    env = os.environ.copy()
    # System executables must not load PyInstaller's bundled GLib or other libs.
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    env["LC_ALL"] = "C"
    # Read is supported by older portals as well; its extra variant is decoded above.
    try:
        result = subprocess.run(
            ["gdbus", "call", "--session", "--dest", "org.freedesktop.portal.Desktop",
             "--object-path", "/org/freedesktop/portal/desktop",
             "--method", "org.freedesktop.portal.Settings.Read",
             "org.freedesktop.appearance", "accent-color"],
            capture_output=True, text=True, timeout=1.5, check=False, env=env,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return parse_portal_accent(result.stdout) if result.returncode == 0 else None


class LinuxAccentCache:
    """Used only from the controller's existing serial background executor."""

    def __init__(self, reader=read_linux_accent, clock=time.monotonic, interval=30):
        self.reader = reader
        self.clock = clock
        self.interval = interval
        self.last = None
        self.value = None

    def read(self):
        now = self.clock()
        if self.last is None or now - self.last >= self.interval:
            self.value = self.reader()
            self.last = self.clock()
        return self.value
