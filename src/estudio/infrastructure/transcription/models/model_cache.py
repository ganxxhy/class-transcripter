"""Resolve and validate private model cache ownership without downloading models."""
from hashlib import sha256
from pathlib import Path

MARKER = ".estudio-whisper-owner"


def location(data_dir, settings):
    owner = str(Path(data_dir).resolve())
    parent = settings.get("whisper_cache_parent", "")
    if parent:
        base = Path(parent).expanduser()
        if not base.is_absolute():
            raise ValueError("La ubicación de modelos debe ser absoluta.")
        root = base / ("estudio-whisper-" + sha256(owner.encode()).hexdigest()[:12])
    else:
        root = Path(owner) / "whisper-cache"
    return root, owner


def private_cache(data_dir, settings, *, create=False):
    root, owner = location(data_dir, settings)
    if root.is_symlink() or root.resolve() != root.absolute():
        raise ValueError("La caché de Estudio no puede ser un enlace a otra carpeta.")
    marker = root / MARKER
    if marker.is_symlink():
        raise ValueError("Identificador de caché no válido.")
    if marker.is_file():
        if marker.read_text(encoding="utf-8") != owner:
            raise ValueError("La caché pertenece a otra instalación de Estudio.")
    elif root.exists() and any(root.iterdir()):
        raise ValueError("La carpeta de caché ya contiene archivos no administrados por Estudio.")
    elif create:
        root.mkdir(parents=True, exist_ok=True)
        try:
            with marker.open("x", encoding="utf-8") as handle:
                handle.write(owner)
        except FileExistsError:
            if marker.read_text(encoding="utf-8") != owner:
                raise ValueError("La caché pertenece a otra instalación.")
    return root


def current_cache(*, create=False):
    from estudio.config import settings as config
    return private_cache(config.RUTA_DATOS, config.cargar()["ajustes"], create=create)
