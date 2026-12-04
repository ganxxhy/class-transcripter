"""Resolve source checkouts and private development profiles."""
from pathlib import Path
import sys

PACKAGE_ROOT = Path(__file__).resolve().parent


def source_checkout():
    """Return the checkout root only for the actual src layout."""
    if getattr(sys, "frozen", False):
        return None
    parent = PACKAGE_ROOT.parent
    if parent.name == "src" and (parent.parent / "pyproject.toml").is_file():
        return parent.parent
    return None


def development_profile(checkout):
    """Keep existing private profiles in place, including cache ownership paths."""
    canonical = checkout / ".estudio-data"
    legacy = checkout / "agente"
    profile_entries = ("config.json", "setup-draft.json", "datos")
    if any((canonical / name).exists() for name in profile_entries):
        return canonical
    if any((legacy / name).exists() for name in profile_entries):
        return legacy
    return canonical


def desktop_script():
    """Identify the canonical module for login registration."""
    return PACKAGE_ROOT / "__main__.py"


def source_command():
    return [sys.executable, "-m", "estudio"]
