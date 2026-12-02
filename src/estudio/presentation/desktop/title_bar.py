"""Optional native Windows caption colors; keep the OS-owned window controls."""
import ctypes
import sys

from .appearance import _rgb, _hex, contrast

DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
DWMWA_COLOR_DEFAULT = 0xFFFFFFFF


def caption_palette(theme):
    """Tint the sidebar surface with the active accent, keeping readable text."""
    base = _rgb(theme["sidebar"])
    accent = _rgb(theme["accent"])
    background = _hex(tuple(a * .88 + b * .12 for a, b in zip(base, accent)))
    foreground = max(("#FFFFFF", "#000000"), key=lambda c: contrast(c, background))
    return background, foreground


def colorref(color):
    r, g, b = _rgb(color)
    return r | (g << 8) | (b << 16)


def supported():
    return sys.platform == "win32" and sys.getwindowsversion().build >= 22000


def _set_attribute(hwnd, attribute, value):
    setter = ctypes.WinDLL("dwmapi").DwmSetWindowAttribute
    setter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
    setter.restype = ctypes.c_long
    data = ctypes.c_uint32(value)
    return setter(hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data)) == 0


def apply_title_bar(window, theme):
    """Best effort: older Windows and Linux retain their own window decorations."""
    if not supported() or not window.isVisible():
        return False
    try:
        hwnd = int(window.winId())
        if not hwnd:
            return False
        background, foreground = caption_palette(theme)
        if not _set_attribute(hwnd, DWMWA_CAPTION_COLOR, colorref(background)):
            return False
        if not _set_attribute(hwnd, DWMWA_TEXT_COLOR, colorref(foreground)):
            # Avoid leaving an unreadable half-applied customization.
            _set_attribute(hwnd, DWMWA_CAPTION_COLOR, DWMWA_COLOR_DEFAULT)
            _set_attribute(hwnd, DWMWA_TEXT_COLOR, DWMWA_COLOR_DEFAULT)
            return False
        return True
    except (OSError, AttributeError, RuntimeError, TypeError, ValueError):
        return False


def bind_title_bar(window, controller):
    if not supported():
        return

    def refresh(*_):
        apply_title_bar(window, controller.appearance)

    controller.appearanceChanged.connect(refresh)
    window.visibilityChanged.connect(refresh)
    refresh()
