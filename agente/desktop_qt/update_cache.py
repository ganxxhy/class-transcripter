"""Verified update staging; downloading alone never launches an installer."""
from pathlib import Path
import os
import re
import urllib.request
from infrastructure.file_lock import FileLock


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
    path=cache_path(root,info); path.parent.mkdir(parents=True,exist_ok=True)
    with FileLock(str(path.parent/'download.lock')).hold():
        if cancelled(): raise RuntimeError('Descarga aplazada.')
        if path.is_file():
            try:
                verify(path,info); progress(info['tamano'],info['tamano']); return path
            except (OSError,RuntimeError): path.unlink(missing_ok=True)
        partial=path.with_suffix(path.suffix+'.part')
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
