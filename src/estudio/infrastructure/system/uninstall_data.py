"""Opt-in removal of the standard installed data, never arbitrary cache paths."""
import json
import os
import shutil
import stat
from pathlib import Path

from estudio.infrastructure.storage.file_lock import try_file_lock
from estudio.infrastructure.transcription.models.model_storage import private_cache


def _check_path(path):
    """Reject redirected directories, including Windows junctions."""
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode):
        raise ValueError(f"Ruta enlazada: {path}")
    if getattr(info, 'st_file_attributes', 0) & 0x400:
        raise ValueError(f"Ruta redirigida o especial: {path}")


def _check_tree(root):
    # File symlinks used by HF are safe to unlink; never follow directory links.
    _check_path(root)
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
        for name in dirs:
            _check_path(Path(directory) / name)
        for name in files:
            path = Path(directory) / name
            if not path.is_symlink():
                _check_path(path)
                if not path.is_file():
                    raise ValueError(f"Archivo especial: {path}")


def _remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def assert_standard_data_idle(root):
    """Check the existing recording lock without creating a fresh profile."""
    lock = Path(root) / 'datos' / '.recording.lock'
    if not lock.exists() and not lock.is_symlink():
        return
    _check_path(lock)
    if not lock.is_file():
        raise ValueError('El bloqueo de Estudio no es un archivo.')
    with try_file_lock(str(lock)) as acquired:
        if not acquired:
            raise RuntimeError('Estudio está abierto. Cierra la aplicación antes de desinstalar.')


def purge_standard_data(root, pointer, *, models_only=False):
    """Remove explicitly selected standard data. Keep the live lock file.

    Callers must supply the actual platform default directory, not a path
    read from preferences. External model roots and shared credentials are
    deliberately excluded. Fail closed on redirected directories.
    """
    root = Path(root).absolute()
    pointer = Path(pointer)
    if root.name != 'AgenteClases' or root.resolve() != root:
        raise ValueError('La carpeta de datos no es la ubicación estándar sin redirecciones.')
    if not root.exists():
        return
    _check_path(root)
    if not root.is_dir():
        raise ValueError('La ubicación de datos no es una carpeta.')
    data = root / 'datos'
    if data.exists() or data.is_symlink():
        _check_path(data)
    lock = data / '.recording.lock'
    if lock.exists() or lock.is_symlink():
        _check_path(lock)
    with try_file_lock(str(lock)) as acquired:
        if not acquired:
            raise RuntimeError('Estudio está abierto. Cierra la aplicación antes de limpiar sus datos.')
        if models_only:
            # Never resolve configured or historical external cache locations.
            cache = data / 'whisper-cache'
            if cache.exists() or cache.is_symlink():
                _check_path(cache)
                # Refuse non-empty caches without the correct ownership marker.
                private_cache(data, {})
            targets = [cache, data / 'hf-xet']
        else:
            targets = [p for p in root.iterdir() if p != data]
            targets.extend(p for p in data.iterdir() if p != lock)
        # Preflight every target before the first deletion. Never follow links.
        for target in targets:
            if target.is_symlink():
                raise ValueError(f'Ruta enlazada: {target}')
            if target.is_dir():
                _check_tree(target)
            elif target.exists():
                _check_path(target)
        for target in targets:
            _remove(target)
        if not models_only and pointer.is_file() and not pointer.is_symlink():
            try:
                saved = json.loads(pointer.read_text(encoding='utf-8'))
                if (Path(saved['carpeta']).resolve() == root and
                        Path(saved['config']).resolve() == root / 'config.json'):
                    pointer.unlink()
            except (OSError, ValueError, KeyError, TypeError):
                pass
