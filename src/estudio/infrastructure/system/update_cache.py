"""Verified update staging; downloading alone never launches an installer."""
from pathlib import Path
import os
import re
import urllib.request
from estudio.infrastructure.storage.file_lock import FileLock


def cache_path(root, info):
    version, digest = info.get('version',''), info.get('sha256','')
    if not re.fullmatch(r'\d+\.\d+\.\d+',version) or not re.fullmatch(r'[0-9a-f]{64}',digest):
        raise ValueError('La versión no proporciona un checksum verificable.')
    if type(info.get('tamano')) is not int or info['tamano'] <= 0:
        raise ValueError('Tamaño de actualización no válido.')
    suffix = '.AppImage' if info['instalador'].endswith('.AppImage') else '.exe' if info['instalador'].endswith('.exe') else ''
    if not suffix: raise ValueError('Formato de actualización no válido.')
    return Path(root)/'updates'/f'Estudio-{version}-{digest}{suffix}'


def stage(root, info, verify, progress=lambda done,total: None, cancelled=lambda:False, opener=None):
    opener = opener or urllib.request.urlopen
    path=cache_path(Path(root).resolve(),info); path.parent.mkdir(parents=True,exist_ok=True)
    _validate_directory(path.parent)
    partial=path.with_suffix(path.suffix+'.part')
    if any(p.is_symlink() or p.resolve() != p.absolute() for p in (path, partial)):
        raise ValueError('La caché de actualización contiene referencias externas.')
    with FileLock(str(path.parent/'download.lock')).hold():
        if cancelled(): raise RuntimeError('Descarga aplazada.')
        if path.is_file():
            try:
                verify(path,info); progress(info['tamano'],info['tamano']); return path
            except (OSError,RuntimeError): path.unlink(missing_ok=True)
        try:
            request=urllib.request.Request(info['instalador'],headers={'User-Agent':'AgenteClases'})
            with opener(request,timeout=20) as response,partial.open('wb') as output:
                done=0; total=info['tamano']; progress(done,total)
                while True:
                    if cancelled(): raise RuntimeError('Descarga aplazada.')
                    block=response.read(256*1024)
                    if not block: break
                    done+=len(block)
                    if done>total: raise RuntimeError('La descarga supera el tamaño publicado.')
                    output.write(block); progress(done,total)
            verify(partial,info)
            if cancelled(): raise RuntimeError('Descarga aplazada.')
            os.replace(partial,path)
            # Keep only verified files belonging to this application, not arbitrary user files.
            for old in path.parent.glob('Estudio-*'):
                if old!=path and re.fullmatch(r'Estudio-\d+\.\d+\.\d+-[0-9a-f]{64}\.(?:exe|AppImage)',old.name):
                    try: old.unlink()
                    except OSError: pass
            return path
        finally:
            partial.unlink(missing_ok=True)


_CACHE_FILE = re.compile(r'Estudio-\d+\.\d+\.\d+-[0-9a-f]{64}\.(?:exe|AppImage)(?:\.part)?')


def _validate_directory(directory):
    if directory.is_symlink() or directory.resolve() != directory.absolute():
        raise ValueError('La carpeta de actualizaciones apunta a otra ubicación.')
    lock = directory / 'download.lock'
    if lock.is_symlink() or lock.resolve() != lock.absolute():
        raise ValueError('El bloqueo de actualizaciones apunta a otra ubicación.')


def _managed_files(root):
    directory = Path(root).resolve() / 'updates'
    if not directory.is_dir():
        return []
    _validate_directory(directory)
    return [p for p in directory.iterdir() if _CACHE_FILE.fullmatch(p.name) and p.is_file()
            and not p.is_symlink() and p.resolve() == p.absolute()]


def inventory(root):
    files = _managed_files(root)
    return {'count': len(files), 'size': f'{sum(p.stat().st_size for p in files) / 1048576:.1f} MiB'}


def clean(root):
    from estudio.infrastructure.storage.file_lock import try_file_lock
    directory = Path(root).resolve() / 'updates'
    if not directory.is_dir():
        return 0
    _validate_directory(directory)
    with try_file_lock(str(directory / 'download.lock')) as acquired:
        if not acquired:
            raise RuntimeError('Hay una actualización descargándose. Inténtalo más tarde.')
        files = _managed_files(root)
        for path in files:
            path.unlink()
        return len(files)
