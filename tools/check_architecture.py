"""Inspect static local dependencies without importing application modules."""
from __future__ import annotations

import ast
from collections import defaultdict
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
# These are existing, exact dependency edges, not permission to add more.
# Remove entries as their dependencies are extracted. Stale entries fail CI.
LEGACY_EDGES = {
    ("infrastructure.json_store", "nucleo.config"): "Legacy data path",
    ("infrastructure.model_storage", "nucleo.config"): "Legacy data path",
    ("infrastructure.whisper", "nucleo.config"): "Legacy data path",
    ("infrastructure.providers", "nucleo.formato_resumen"): "Summary schema",
    ("recording_service", "bootstrap"): "Concrete service construction",
    ("recording_service", "desktop_qt.audio_meter"): "Metered audio adapter",
    ("recording_service", "desktop_qt.data"): "Transcript display mapping",
    ("recording_service", "desktop_qt.summary_policy"): "Summary policy and recovery",
    ("recording_service", "nucleo.config"): "Legacy configuration",
    ("recording_service", "nucleo.motor"): "Legacy microphone facade",
    ("recording_service", "nucleo.resumen"): "Legacy summary facade",
    ("recording_service", "infrastructure.cuda_runtime"): "Runtime installation",
    ("recording_service", "infrastructure.gpu_detection"): "Hardware detection",
    ("recording_service", "infrastructure.vulkan_models"): "Model download",
    ("recording_service", "infrastructure.vulkan_whisper"): "Backend availability",
    ("actualizacion", "desktop_qt.update_cache"): "Update staging",
    ("actualizacion", "desktop_qt.update_dialog"): "Update UI",
    ("actualizacion", "nucleo.config"): "Legacy configuration",
    ("linux_desktop", "desktop_qt.desktop_integration"): "Login registration",
}


# Static cycles include lazy imports; these are known groups to dismantle.
LEGACY_CYCLES = {
    ("actualizacion", "desktop_qt.update_dialog"),
    ("infrastructure.model_download", "infrastructure.model_storage"),
}


def layer(name: str) -> str:
    """Classify current modules; update explicitly when moving the package."""
    head = name.split('.')[0]
    if head in {"domain", "application", "infrastructure"}:
        return head
    if head == "desktop_qt":
        return "composition" if name == "desktop_qt.launch" else "presentation"
    if head == "nucleo":
        return "legacy"
    if head in {"app", "bootstrap", "__main__"}:
        return "composition"
    if head == "recording_service":
        return "application"
    if head in {"actualizacion", "linux_desktop"}:
        return "infrastructure"
    if head in {"mcp_servidor", "registrar_mcp"}:
        return "integration"
    if head in {"device_choices", "acceleration_advice", "version", "tema", "paths"}:
        return "shared"
    if head == "comprobar":
        return "diagnostics"
    return "unclassified"


def scan_imports(root: Path):
    """Return modules and static local import sites, including lazy imports."""
    modules = {}
    qualified = root.name == "estudio"
    paths = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if not name.startswith(".") and name not in
                   {"datos", "grabaciones", "__pycache__", "venv", "build", "dist"}
                   and not (Path(folder) / name).is_symlink()]
        paths.extend(Path(folder) / name for name in files if name.endswith(".py"))
    for path in sorted(paths):
        parts = path.relative_to(root).with_suffix("").parts
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        if name:
            if name in modules:
                raise ValueError(f"Duplicate module: {name}")
            modules[name] = path
    edges = defaultdict(list)
    external = defaultdict(list)
    for source, path in modules.items():
        package = source if path.name == "__init__.py" else source.rpartition(".")[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))):
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
                if qualified and any(target.split(".")[0] in modules for target in targets):
                    raise ValueError(f"Unqualified local import: {source}:{node.lineno}")
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if qualified and not node.level:
                    if base.split(".")[0] in modules:
                        raise ValueError(f"Unqualified local import: {source}:{node.lineno}")
                    if base == "estudio":
                        base = ""
                    elif base.startswith("estudio."):
                        base = base.removeprefix("estudio.")
                if node.level:
                    parts = package.split(".") if package else []
                    if node.level > len(parts) + int(qualified):
                        raise ValueError(f"Invalid relative import: {source}:{node.lineno}")
                    base = ".".join(parts[:max(0, len(parts) - node.level + 1)] + ([base] if base else []))
                targets = [(f"{base}.{alias.name}" if base else alias.name)
                           if (f"{base}.{alias.name}" if base else alias.name) in modules else base
                           for alias in node.names]
            else:
                continue
            for target in targets:
                if qualified and target.startswith("estudio."):
                    target = target.removeprefix("estudio.")
                original = target
                # Imported attributes are not modules; retain the longest known prefix.
                while target and target not in modules:
                    target = target.rpartition(".")[0]
                if target and target != source:
                    edges[source, target].append(node.lineno)
                elif not target and original and not (isinstance(node, ast.ImportFrom) and node.level):
                    external[source, original.split('.')[0]].append(node.lineno)
    return modules, dict(edges), dict(external)


def local_imports(root: Path):
    modules, edges, _ = scan_imports(root)
    return modules, edges


def external_violations(external):
    """The core must not directly import Qt, engines, storage or provider SDKs."""
    return {edge for edge in external if layer(edge[0]) in {"domain", "application"}
            and edge[1] not in sys.stdlib_module_names
            and not (layer(edge[0]) == "application" and edge[1] == "numpy")}



def forbidden(source: str, target: str) -> bool:
    origin, destination = layer(source), layer(target)
    if origin == "domain":
        return destination != "domain"
    if origin == "application":
        return destination not in {"domain", "application", "shared"}
    if origin == "infrastructure":
        return destination not in {"domain", "infrastructure", "shared"}
    if origin == "shared":
        return destination != "shared"
    return False


def audit(root: Path, legacy=LEGACY_EDGES):
    modules, edges = local_imports(root)
    violations = {edge for edge in edges if forbidden(*edge)}
    unexpected = violations - set(legacy)
    stale = set(legacy) - violations
    unknown = {name for name in modules if layer(name) == "unclassified"}
    return modules, edges, unexpected, stale, unknown


def cycles(modules, edges):
    """Return static strongly connected groups (lazy imports included)."""
    adjacency = defaultdict(set)
    for source, target in edges:
        adjacency[source].add(target)

    def reachable(start):
        seen, pending = set(), [start]
        while pending:
            node = pending.pop()
            if node not in seen:
                seen.add(node)
                pending.extend(adjacency[node] - seen)
        return seen

    remaining = set(modules)
    groups = []
    while remaining:
        source = min(remaining)
        group = {target for target in reachable(source) if source in reachable(target)}
        remaining -= group
        if len(group) > 1:
            groups.append(tuple(sorted(group)))
    return sorted(groups)


def main():
    modules, edges, unexpected, stale, unknown = audit(ROOT / "src/estudio")
    print(f"Architecture: {len(modules)} modules, {len(edges)} local dependency edges")
    for edge, reason in sorted(LEGACY_EDGES.items()):
        if edge in edges:
            print(f"Existing debt: {edge[0]} -> {edge[1]} ({reason})")
    groups = set(cycles(modules, edges))
    for group in sorted(groups):
        print("Static cycle: " + ", ".join(group))
    new_cycles = groups - LEGACY_CYCLES
    stale_cycles = LEGACY_CYCLES - groups
    for group in sorted(new_cycles):
        print("New static cycle: " + ", ".join(group), file=sys.stderr)
    for group in sorted(stale_cycles):
        print("Remove resolved cycle baseline: " + ", ".join(group), file=sys.stderr)
    _, _, external = scan_imports(ROOT / "src/estudio")
    bad_external = external_violations(external)
    for source, target in sorted(bad_external):
        print(f"Forbidden external import: {source} -> {target} (lines {external[source, target]})", file=sys.stderr)
    for source, target in sorted(unexpected):
        print(f"Forbidden: {source} -> {target} (lines {edges[source, target]})", file=sys.stderr)
    for source, target in sorted(stale):
        print(f"Remove stale exception: {source} -> {target}", file=sys.stderr)
    for name in sorted(unknown):
        print(f"Unclassified module: {name}", file=sys.stderr)
    return int(bool(unexpected or stale or unknown or new_cycles or stale_cycles or bad_external))


if __name__ == "__main__":
    raise SystemExit(main())
