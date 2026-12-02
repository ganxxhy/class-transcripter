"""Añade el servidor MCP "agente_clases" a la configuración de la app de escritorio de Claude,
para que el hub "Mis clases" pueda leer las clases de este ordenador.

Optional integration; registration is only performed on explicit request.
"""
import glob
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from estudio.paths import source_checkout

RAIZ = os.path.dirname(os.path.abspath(__file__))


def entrada():
    """Cómo arranca la app de Claude el servidor MCP."""
    if os.environ.get("APPIMAGE"):
        # AppImage: sys.executable vive en un montaje temporal que cambia en cada arranque
        entry = {"command": os.environ["APPIMAGE"], "args": ["--mcp"]}
    elif getattr(sys, "frozen", False):
        # App instalada: agente-mcp.exe va junto a AgenteClases.exe
        entry = {"command": os.path.join(os.path.dirname(sys.executable), "agente-mcp.exe"), "args": []}
    else:
        sub = ("Scripts", "python.exe") if sys.platform == "win32" else ("bin", "python")
        checkout = source_checkout()
        if checkout:
            legacy = checkout / "agente"
            py = legacy.joinpath(".venv", *sub)
            entry = {"command": str(py) if py.exists() else sys.executable, "args": [str(legacy / "mcp_servidor.py")]}
        else:
            entry = {"command": sys.executable, "args": ["-m", "estudio", "--mcp"]}
    if os.environ.get("AGENTE_CLASES_DATOS"):
        entry["env"] = {"AGENTE_CLASES_DATOS": os.environ["AGENTE_CLASES_DATOS"]}
    return entry


def configs_claude():
    candidatas = []
    if sys.platform.startswith("linux"):
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
        candidatas.append(os.path.join(base, "Claude", "claude_desktop_config.json"))
    appdata = os.environ.get("APPDATA")
    local = os.environ.get("LOCALAPPDATA")
    if appdata:
        candidatas.append(os.path.join(appdata, "Claude", "claude_desktop_config.json"))
    if local:  # versión de la Microsoft Store
        for d in glob.glob(os.path.join(local, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude")):
            candidatas.append(os.path.join(d, "claude_desktop_config.json"))
        # versiones nuevas: %LOCALAPPDATA%\Claude-Data\claude_xxxx\
        for d in glob.glob(os.path.join(local, "Claude-Data", "*")):
            if os.path.isdir(d):
                candidatas.append(os.path.join(d, "claude_desktop_config.json"))
    return candidatas


def _read_config(path):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig") as handle:
        cfg = json.load(handle)
    if not isinstance(cfg, dict) or not isinstance(cfg.get("mcpServers", {}), dict):
        raise ValueError("Invalid Claude configuration")
    return cfg


def status():
    """Read actual registration instead of assuming that a preference was applied."""
    available = registered = matching = invalid = 0
    for path in dict.fromkeys(Path(p) for p in configs_claude()):
        if not path.parent.is_dir():
            continue
        available += 1
        try:
            entry = _read_config(path).get("mcpServers", {}).get("agente_clases")
            if entry is not None:
                registered += 1
                matching += entry == entrada()
        except (OSError, ValueError, TypeError):
            invalid += 1
    return {"available": available, "registered": registered, "matching": matching, "invalid": invalid}


def registrar(log=print, quitar=False):
    """Change only the Estudio server entry; leave invalid files untouched."""
    changes = 0
    for path in dict.fromkeys(Path(p) for p in configs_claude()):
        if not path.parent.is_dir() or (quitar and not path.exists()):
            continue
        try:
            cfg = _read_config(path)
        except (OSError, ValueError, TypeError) as error:
            log(f"No toco {path}: {error}")
            continue
        servers = cfg.setdefault("mcpServers", {})
        if quitar:
            if "agente_clases" not in servers:
                continue
            servers.pop("agente_clases")
        else:
            entry = entrada()
            if servers.get("agente_clases") == entry:
                continue
            servers["agente_clases"] = entry
        fd, tmp = tempfile.mkstemp(prefix=".estudio-mcp-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(cfg, handle, ensure_ascii=False, indent=2)
            if path.exists():
                backup = path.with_name(path.name + ".antes-agente-clases")
                if not backup.exists():
                    shutil.copy2(path, backup)
                shutil.copymode(path, tmp)
            os.replace(tmp, path)
        finally:
            Path(tmp).unlink(missing_ok=True)
        log(f"{'Quitado de' if quitar else 'Registrado en'} {path}")
        changes += 1
    return changes


if __name__ == "__main__":
    quitar = "--quitar" in sys.argv
    if not registrar(quitar=quitar) and not quitar:
        print("No encuentro la app de escritorio de Claude. Instálala y vuelve a ejecutar este script.")
    elif not quitar:
        print("Cierra del todo la app de Claude (también desde el icono junto al reloj) y vuelve a abrirla.")
