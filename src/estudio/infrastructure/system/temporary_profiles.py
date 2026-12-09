"""Managed disposable development profiles, independent of Qt and settings."""
import os
import re
import shutil
import stat
import tempfile
from contextlib import contextmanager, ExitStack
from pathlib import Path
from uuid import uuid4

from estudio.infrastructure.storage.file_lock import FileLock, try_file_lock
from estudio.runtime_contract import TEMP_SESSION_ENV

PREFIX = 'estudio-dev-'
MARKER = 'estudio-temporary-profile-v1\n'
ID_PATTERN = re.compile(r'estudio-dev-[0-9a-f]{32}\Z')
SESSION_ENV = TEMP_SESSION_ENV


def registry_path():
    # /tmp can be shared by multiple users. Windows TEMP is per-user.
    suffix = f'-{os.getuid()}' if hasattr(os, 'getuid') else ''
    return Path(tempfile.gettempdir()).resolve() / f'estudio-dev-profiles{suffix}'


def _plain(path, *, directory):
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400
            or not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))):
        raise ValueError(f'Ruta especial o redirigida: {path}')
    return info


def _present(path):
    return os.path.lexists(path)


def _root(create=False):
    root = registry_path()
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    if not _present(root):
        return None
    info = _plain(root, directory=True)
    if hasattr(os, 'getuid') and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise ValueError(f'El registro temporal no es privado: {root}')
    return root


def _lock_path(path):
    if _present(path):
        _plain(path, directory=False)
    return str(path)


def _registry_lock(root):
    return FileLock(_lock_path(root / '.registry.lock')).hold()


def _paths(root, identifier):
    if not ID_PATTERN.fullmatch(identifier):
        raise ValueError('ID temporal inválido; usa el ID de --list-temp-dirs.')
    return root / identifier, root / (identifier + '.marker'), root / (identifier + '.lock')


def _validate(root, identifier):
    profile, marker, lease = _paths(root, identifier)
    _plain(profile, directory=True)
    _plain(marker, directory=False)
    if marker.read_text(encoding='ascii') != MARKER:
        raise ValueError(f'Perfil temporal no reconocido: {identifier}')
    return profile, marker, lease


def _ids(root):
    return sorted(p.name[:-7] for p in root.glob('*.marker')
                  if ID_PATTERN.fullmatch(p.name[:-7]))


def _recording_idle(profile):
    data = profile / 'datos'
    if not _present(data):
        return True
    _plain(data, directory=True)
    lock = data / '.recording.lock'
    if not _present(lock):
        return True
    with try_file_lock(_lock_path(lock)) as acquired:
        return acquired


def list_profiles():
    root = _root()
    if root is None:
        return []
    result = []
    with _registry_lock(root):
        for identifier in _ids(root):
            profile = root / identifier
            try:
                profile, _, lease = _validate(root, identifier)
                with try_file_lock(_lock_path(lease)) as acquired:
                    status = 'available' if acquired and _recording_idle(profile) else 'active'
            except (OSError, ValueError):
                status = 'invalid'
            result.append((identifier, profile, status))
    return result


def delete_profile(identifier):
    root = _root()
    if root is None:
        raise FileNotFoundError(f'Perfil temporal no encontrado: {identifier}')
    with _registry_lock(root):
        profile, marker, lease = _validate(root, identifier)
        with try_file_lock(_lock_path(lease)) as acquired:
            if not acquired or not _recording_idle(profile):
                raise RuntimeError(f'Perfil temporal activo: {identifier}')
            # rmtree does not follow directory symlinks or Windows junctions.
            # The marker is outside the profile so a failed removal can be retried.
            shutil.rmtree(profile)
        marker.unlink()
        lease.unlink()


@contextmanager
def profile_session(identifier=None):
    """Reserve a new or retained profile for the entire supervised process."""
    root = _root(create=identifier is None)
    if root is None:
        raise FileNotFoundError(f'Perfil temporal no encontrado: {identifier}')
    with ExitStack() as stack:
        with _registry_lock(root):
            if identifier is None:
                identifier = PREFIX + uuid4().hex
                profile, marker, lease = _paths(root, identifier)
                profile.mkdir(mode=0o700)
                with marker.open('x', encoding='ascii', newline='\n') as handle:
                    handle.write(MARKER)
            profile, _, lease = _validate(root, identifier)
            if not stack.enter_context(try_file_lock(_lock_path(lease))) or not _recording_idle(profile):
                raise RuntimeError(f'Perfil temporal activo: {identifier}')
        yield profile


def is_managed_path(path):
    return Path(path).expanduser().resolve().is_relative_to(registry_path())


def supervised_session():
    """True only for a child using the selected managed profile."""
    data = os.environ.get('AGENTE_CLASES_DATOS')
    session = os.environ.get(SESSION_ENV)
    if not data or not session or not ID_PATTERN.fullmatch(session):
        return False
    return Path(data).resolve() == registry_path() / session
