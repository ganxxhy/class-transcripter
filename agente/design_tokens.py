"""Shared Jornada design palette. Preserve existing public theme aliases."""

INK = "#0D2340"
MUTE = "#54657B"
PAPER = "#F5F9FE"
CARD = "#FFFFFF"
LINE = "#E3EBF4"
LINE2 = "#CBD6E3"
SUN = "#FF7A2F"
OK = "#16A34A"
NOW = "#E0560F"
REC = "#E5484D"
TEAL = "#0E9F8E"
HOVER = "#17365F"
SKY_C = "#F3F8FF"
BLUE = "#2563EB"


def apply_web_palette(html):
    """Override shared colors without changing standalone HTML fallbacks."""
    palette = {
        "ink": INK, "fg": INK, "accent": INK,
        "mute": MUTE, "muted": MUTE, "paper": PAPER, "bg": PAPER,
        "card": CARD, "surface": CARD, "line": LINE, "line2": LINE2,
        "sun": SUN, "ok": OK, "now": NOW, "blue": BLUE,
        "accent-hover": HOVER, "sky-c": SKY_C,
    }
    css = ":root{" + ";".join(f"--{name}:{value}" for name, value in palette.items()) + "}"
    if "</style>" not in html:
        raise ValueError("Missing HTML stylesheet")
    return html.replace("</style>", "</style>\n<style id=\"jornada-palette\">" + css + "</style>", 1)
