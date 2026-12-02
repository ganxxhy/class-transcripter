"""Resolve development launchers independently from installed resources."""
from pathlib import Path
import sys

PACKAGE_ROOT = Path(__file__).resolve().parent


def source_checkout():
    """Return the checkout root only for the actual src layout."""
    if getattr(sys, "frozen", False):
        return None
    parent = PACKAGE_ROOT.parent
    if parent.name == "src" and (parent.parent / "pyproject.toml").is_file() and (parent.parent / "agente" / "app.py").is_file():
        return parent.parent
    return None


def desktop_script():
    """Retain the historical source launcher; installed wheels use a module."""
    checkout = source_checkout()
    return checkout / "agente" / "app.py" if checkout else PACKAGE_ROOT / "__main__.py"


def source_command():
    checkout = source_checkout()
    if checkout:
        return [sys.executable, str(checkout / "agente" / "app.py")]
    return [sys.executable, "-m", "estudio"]
