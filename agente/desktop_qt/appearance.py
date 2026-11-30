"""Local desktop appearance preferences and contrast-safe colors."""
import re

THEMES = ("sky", "system", "light", "dark")
ACCENTS = ("system", "jornada", "solar")
STATUS_PANELS = ("quick", "compact")
WEATHER_MODES = ("procedural", "clear")
SKY_DEFAULTS = {"cardOpacity": 87, "cardSpacing": 20, "weatherMode": "procedural",
                "skyMotion": True, "lightning": False}
SKY_KEYS = {"cardOpacity": "jornada_card_opacity", "cardSpacing": "jornada_card_spacing",
            "weatherMode": "jornada_weather_mode", "skyMotion": "jornada_sky_motion",
            "lightning": "jornada_sky_lightning"}


def _sky_value(key, value):
    if key == "cardOpacity" and type(value) in (int, float) and 60 <= value <= 100:
        return round(value)
    if key == "cardSpacing" and type(value) in (int, float) and 12 <= value <= 32:
        return round(value)
    if key == "weatherMode" and value in WEATHER_MODES:
        return value
    if key in ("skyMotion", "lightning") and type(value) is bool:
        return value
    raise ValueError("Elige una opción de apariencia válida.")


def save_sky_preference(cfg, key, value):
    if key == "reset":
        cfg.setdefault("ajustes", {}).update({SKY_KEYS[k]: v for k, v in SKY_DEFAULTS.items()})
    elif key in SKY_KEYS:
        cfg.setdefault("ajustes", {})[SKY_KEYS[key]] = _sky_value(key, value)
    else:
        raise ValueError("Opción de apariencia desconocida.")


def sky_preferences(settings):
    result = {}
    for key, default in SKY_DEFAULTS.items():
        try:
            result[key] = _sky_value(key, settings.get(SKY_KEYS[key], default))
        except (ValueError, TypeError):
            result[key] = default
    return result


# The status bar remains a dark surface in either application theme.
ACTIVITY_COLORS = {
    "idle": ("#101B2D", "#B4C4D8"),
    "auto": ("#102B2C", "#80D8C8"),
    "recording": ("#381C29", "#FF9B9E"),
    "transcription": ("#112C41", "#83D8F7"),
    "summary": ("#36291B", "#FFD08A"),
    "loading": ("#302A20", "#FFD08A"),
    "error": ("#421D28", "#FFB0B3"),
    "starting": ("#202B40", "#B9D2FF"),
}



def preferences(cfg):
    settings = cfg.get("ajustes", {})
    theme = settings.get("jornada_ui_theme", "sky")
    accent = settings.get("jornada_ui_accent", "solar")
    panel = settings.get("jornada_status_panel", "quick")
    return {"theme": theme if theme in THEMES else "sky",
            "accent": accent if accent in ACCENTS else "solar",
            "autoStart": settings.get("jornada_auto_listen", False) is True,
            "statusPanel": panel if panel in STATUS_PANELS else "quick",
            **sky_preferences(settings)}


def save_preferences(cfg, theme, accent):
    if theme not in THEMES or accent not in ACCENTS:
        raise ValueError("Elige un tema y un acento válidos.")
    cfg.setdefault("ajustes", {}).update(jornada_ui_theme=theme, jornada_ui_accent=accent)


def save_status_panel(cfg, mode):
    if mode not in STATUS_PANELS:
        raise ValueError("Elige un formato de panel válido.")
    cfg.setdefault("ajustes", {})["jornada_status_panel"] = mode


def _rgb(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        color = "#2563EB"
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _hex(rgb):
    return "#" + "".join(f"{round(v):02x}" for v in rgb)


def _luminance(rgb):
    def linear(channel):
        v = channel / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return sum(weight * linear(v) for weight, v in zip((.2126, .7152, .0722), rgb))


def contrast(first, second):
    a, b = sorted((_luminance(_rgb(first)), _luminance(_rgb(second))))
    return (b + .05) / (a + .05)


def _accessible(color, background, target):
    rgb = _rgb(color)
    goal = _rgb(target)
    for i in range(101):
        candidate = _hex(tuple(a + (b - a) * i / 100 for a, b in zip(rgb, goal)))
        if contrast(candidate, background) >= 4.6:
            return candidate
    return target


def _interaction_color(base, foreground, target, amount):
    """Change the background while preserving the original foreground contrast."""
    rgb = _rgb(base)
    goal = _rgb(target)
    for step in range(amount, 0, -1):
        candidate = _hex(tuple(a + (b - a) * step / 100 for a, b in zip(rgb, goal)))
        if candidate != base and contrast(candidate, foreground) >= 4.5:
            return candidate
    # Near the contrast boundary, use the other direction rather than flipping ink.
    other = "#000000" if target == "#FFFFFF" else "#FFFFFF"
    goal = _rgb(other)
    for step in range(amount, 0, -1):
        candidate = _hex(tuple(a + (b - a) * step / 100 for a, b in zip(rgb, goal)))
        if candidate != base and contrast(candidate, foreground) >= 4.5:
            return candidate
    return base



def scroll_accent(accent, sky, fallback):
    """Keep the accent hue, adjusting its tone only for visibility over the sky.

    Use a conservative channel bound for the full gradient and its translucent
    accent-tinted track (maximum opacity 14%).
    """
    stops = [sky.get(key, fallback["sidebar"]) for key in ("top", "middle", "bottom")]
    dark = bool(sky.get("dark", fallback["dark"]))
    target = sky.get("ink", fallback["ink"])
    rgb = _rgb(accent)
    goal = _rgb(target)
    channels = [tuple(c) for c in map(_rgb, stops)]
    channels += [tuple(a * .86 + b * .14 for a, b in zip(c, rgb)) for c in channels]
    bound = _luminance(tuple((max if dark else min)(c) for c in zip(*channels)))
    for step in range(101):
        candidate = _hex(tuple(a + (b - a) * step / 100 for a, b in zip(rgb, goal)))
        foreground = _luminance(_rgb(candidate))
        ratio = (max(foreground, bound) + .05) / (min(foreground, bound) + .05)
        if ratio >= 3.05 and (foreground > bound if dark else foreground < bound):
            return candidate
    return target


def palette(prefs, system_dark, system_accent, sky):
    dark = prefs["theme"] == "dark" or (prefs["theme"] == "system" and system_dark) or (prefs["theme"] == "sky" and bool(sky.get("dark")))
    if dark:
        base = {"ink": "#F2F5FA", "muted": "#B4C4D8", "surface": "#18253A", "paper": "#111D30",
                "sidebar": "#152237", "line": "#33455E", "border": "#50627A", "hover": "#253750",
                "disabled": "#273448", "danger": "#FF9B9E", "teal": "#6AC7BC"}
    else:
        base = {"ink": "#0D2340", "muted": "#54657B", "surface": "#FFFFFF", "paper": "#F5F9FE",
                "sidebar": "#F0F5FC", "line": "#E1EAF4", "border": "#CBD6E3", "hover": "#E9F1FC",
                "disabled": "#E5EAF1", "danger": "#B42334", "teal": "#0E9F8E"}
    solar_alt = sky.get("altitude", 20)
    system_available = isinstance(system_accent, str) and bool(re.fullmatch(r"#[0-9a-fA-F]{6}", system_accent))
    effective_accent = prefs["accent"] if prefs["accent"] != "system" or system_available else "solar"
    if effective_accent == "system":
        raw = _hex(_rgb(system_accent))
    elif effective_accent == "solar":
        raw = ("#88A8FF" if solar_alt < -12 else "#F69A66" if solar_alt < 8 else "#2563EB")
    else:
        raw = "#2563EB"
    # Keep the original hue, adapting the tone only for foreground contrast.
    accent_ink = _accessible(raw, base["surface"], "#FFFFFF" if dark else "#0D2340")
    primary_text = max(("#FFFFFF", "#0D2340", "#000000"), key=lambda c: contrast(c, raw))
    base.update(dark=dark, accent=raw, accentInk=accent_ink, onAccent=primary_text,
                systemAccentAvailable=system_available, effectiveAccent=effective_accent,
                accentHover=_interaction_color(raw, primary_text, "#FFFFFF", 7),
                accentPressed=_interaction_color(raw, primary_text, "#000000", 12),
                activity={key: {"background": bg, "foreground": fg} for key, (bg, fg) in ACTIVITY_COLORS.items()})
    # A user can select the opposite theme from the sky. Protect text against
    # any sky sprite, even pure white/black, without fading text or icons.
    requested = prefs.get("cardOpacity", SKY_DEFAULTS["cardOpacity"])
    fill = _rgb(base["surface"])
    for amount in range(60, 101):
        backgrounds = [_hex(tuple(x * amount/100 + endpoint * (1-amount/100) for x in fill))
                       for endpoint in (0, 255)]
        if all(contrast(base[fg], bg) >= 4.5 for fg in ("ink", "muted") for bg in backgrounds):
            break
    base["minCardOpacity"] = amount
    amount = max(requested, amount)
    backgrounds = [_hex(tuple(x * amount/100 + endpoint * (1-amount/100) for x in fill)) for endpoint in (0, 255)]
    base["cardOpacity"] = amount
    # The accent ink is also used directly on the translucent card.
    target = "#FFFFFF" if dark else "#0D2340"
    accent_rgb, target_rgb = _rgb(accent_ink), _rgb(target)
    for step in range(101):
        candidate = _hex(tuple(a + (b-a)*step/100 for a,b in zip(accent_rgb,target_rgb)))
        if all(contrast(candidate,bg) >= 4.5 for bg in backgrounds):
            base["accentInk"] = candidate
            break
    base["scrollAccent"] = scroll_accent(raw, sky, base)
    return base
