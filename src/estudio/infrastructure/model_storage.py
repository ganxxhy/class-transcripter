"""Private Faster Whisper cache and explicit, scoped maintenance operations."""
from hashlib import sha256
from pathlib import Path
import os
import re

from .file_lock import try_file_lock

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
    from estudio.nucleo import config
    return private_cache(config.RUTA_DATOS, config.cargar()["ajustes"], create=create)


def _files_size(directory, boundary, *, follow_file_links=False):
    seen = set()
    size = 0
    for folder, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = [name for name in dirs if not (Path(folder) / name).is_symlink()
                   and (Path(folder) / name).resolve().is_relative_to(boundary)]
        for name in files:
            file = Path(folder) / name
            try:
                resolved = file.resolve(strict=True)
                if (not resolved.is_relative_to(boundary) or not resolved.is_file()
                        or (file.is_symlink() and not follow_file_links)):
                    continue
                stat = resolved.stat()
                key = (stat.st_dev, stat.st_ino) if stat.st_ino else str(resolved)
                if key not in seen:
                    seen.add(key)
                    size += stat.st_size
            except (OSError, RuntimeError):
                continue
    return size


def inventory(data_dir, settings, loaded_name=""):
    from .model_download import MODEL_REPOSITORIES, missing_files
    root = private_cache(data_dir, settings)
    selected = settings.get("modelo_whisper", "auto")
    protected = {MODEL_REPOSITORIES.get(name, name) for name in (selected, loaded_name) if name}
    # The automatic engine can choose a model at runtime. Protect the current
    # engine and its CPU fallback, even if a different device is configured.
    if selected == "auto":
        protected.update(MODEL_REPOSITORIES.get(name, name) for name in ("small", "medium", "large-v3", "large-v3-turbo"))
    rows = []
    if root.exists():
        for folder in sorted(root.glob("models--*")):
            if not folder.is_dir() or folder.is_symlink() or not folder.resolve().is_relative_to(root):
                continue
            repo = folder.name.removeprefix("models--").replace("--", "/")
            if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
                continue
            snapshots = folder / "snapshots"
            complete = any(p.is_dir() and not p.is_symlink() and not missing_files(p) for p in snapshots.iterdir()) if snapshots.is_dir() and not snapshots.is_symlink() else False
            # A repo's referenced size can overlap other repos. Only the cache
            # total counts each actual file once, including shared blobs.
            size = _files_size(folder, root, follow_file_links=True)
            rows.append({"repo": repo, "bytes": size, "complete": complete,
                         "protected": repo in protected, "size": f"{size / 1048576:.1f} MiB"})
    total = _files_size(root, root) if root.exists() else 0
    return {"path": str(root), "parent": settings.get("whisper_cache_parent", ""),
            "models": rows, "totalBytes": total, "totalSize": f"{total / 1048576:.1f} MiB"}


def remove_model(data_dir, settings, repo, loaded_name=""):
    """Use HF revision deletion, never recursively delete an arbitrary user path."""
    from huggingface_hub import scan_cache_dir
    root = private_cache(data_dir, settings)
    if not root.is_dir():
        raise ValueError("No hay modelos descargados.")
    with try_file_lock(str(root / ".estudio-maintenance.lock")) as acquired:
        if not acquired:
            raise RuntimeError("Hay otra operación de modelos en curso.")
        row = next((r for r in inventory(data_dir, settings, loaded_name)["models"] if r["repo"] == repo), None)
        if row is None or row["protected"]:
            raise ValueError("No se puede eliminar el modelo seleccionado o en uso.")
        scanned = scan_cache_dir(root)
        target = next((r for r in scanned.repos if r.repo_id == repo and r.repo_type == "model"), None)
        if target is None or not target.revisions:
            raise RuntimeError("No se encontraron revisiones válidas. No se ha eliminado ningún archivo.")
        revisions = {rev.commit_hash for rev in target.revisions}
        if any(rev.commit_hash in revisions for other in scanned.repos if other != target for rev in other.revisions):
            raise RuntimeError("La revisión está compartida; no se ha eliminado ningún archivo.")
        strategy = scanned.delete_revisions(*sorted(revisions))
        for path in (*strategy.blobs, *strategy.refs, *strategy.repos, *strategy.snapshots):
            if not Path(path).resolve().is_relative_to(root):
                raise RuntimeError("La caché contiene referencias externas. No se ha eliminado ningún archivo.")
        strategy.execute()
        if any(r["repo"] == repo for r in inventory(data_dir, settings, loaded_name)["models"]):
            raise RuntimeError("Quedan archivos del modelo; consulta el registro o reintenta.")


def clean_incomplete(data_dir, settings):
    """Remove incomplete downloads only; never prune complete or detached revisions."""
    root = private_cache(data_dir, settings)
    if not root.is_dir():
        return 0
    count = 0
    with try_file_lock(str(root / ".estudio-maintenance.lock")) as acquired:
        if not acquired:
            raise RuntimeError("Hay otra operación de modelos en curso.")
        for path in root.rglob("*.incomplete"):
            if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root):
                relative = path.relative_to(root)
                if (relative.parts[0] == "blobs" or relative.parts[0].startswith("models--")):
                    path.unlink()
                    count += 1
    return count



def _plain_directory(path):
    path = Path(path)
    return path.is_dir() and not path.is_symlink() and path.resolve() == path.absolute()


def _snapshot_for(root, repo):
    """Only import the main revision of an explicitly supported HF repository."""
    folder = root / ('models--' + repo.replace('/', '--'))
    if not _plain_directory(folder):
        return None
    ref = folder / 'refs' / 'main'
    if ref.is_symlink() or ref.resolve() != ref.absolute() or not ref.is_file():
        return None
    revision = ref.read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        return None
    snapshot = folder / 'snapshots' / revision
    if not _plain_directory(snapshot):
        return None
    from .model_download import missing_files, REQUIRED
    if missing_files(snapshot):
        return None
    names = [*REQUIRED, *(p.name for p in snapshot.glob('vocabulary.*'))]
    if (snapshot / 'preprocessor_config.json').is_file():
        names.append('preprocessor_config.json')
    for name in names:
        path = snapshot / name
        if not re.fullmatch(r'[\w.-]+', name) or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError('El modelo contiene referencias fuera de la caché seleccionada.')
    return folder, revision, snapshot, names


def import_cache(data_dir, settings, source, *, report=lambda text: None):
    """Copy complete known main snapshots; never change the source or overwrite a repo.

    Materialize links as files so the imported cache remains independent of the source.
    Validate the expected layout/readability, not the authenticity of user-provided files.
    """
    import shutil
    import tempfile
    from .model_download import MODEL_REPOSITORIES, missing_files
    source = Path(source).expanduser().resolve(strict=True)
    if not source.is_dir():
        raise ValueError('Selecciona una carpeta hub de Hugging Face.')
    root = private_cache(data_dir, settings, create=True)
    if source == root:
        return {'copied': 0, 'skipped': 0, 'incomplete': 0}
    if source.is_relative_to(root) or root.is_relative_to(source):
        raise ValueError('La caché de origen y destino no pueden contenerse entre sí.')
    from contextlib import ExitStack
    result = {'copied': 0, 'skipped': 0, 'incomplete': 0}
    with ExitStack() as stack:
        # Lock both caches when the source is ours. Never create locks or other
        # files in a third-party/global HF cache.
        paths = [root]
        if (source / MARKER).is_file() and not (source / MARKER).is_symlink():
            if (source / MARKER).read_text(encoding='utf-8') != str(Path(data_dir).resolve()):
                raise ValueError('La caché de origen pertenece a otra instalación.')
            paths.append(source)
        for path in sorted(paths, key=str):
            if not stack.enter_context(try_file_lock(str(path / '.estudio-maintenance.lock'))):
                raise RuntimeError('Hay otra operación de modelos en curso.')
        for repo in sorted(set(MODEL_REPOSITORIES.values())):
            folder = source / ('models--' + repo.replace('/', '--'))
            if not folder.exists():
                continue
            item = _snapshot_for(source, repo)
            if item is None:
                result['incomplete'] += 1
                continue
            _, revision, snapshot, names = item
            target = root / folder.name
            if target.exists() or target.is_symlink():
                if _snapshot_for(root, repo) is None:
                    raise RuntimeError(f'Ya existe una copia incompleta de {repo} en el destino. No se sobrescribirá.')
                result['skipped'] += 1
                continue
            required = sum((snapshot / name).stat().st_size for name in names)
            if shutil.disk_usage(root).free < required:
                raise RuntimeError('No hay espacio suficiente para copiar los modelos.')
            report(f'Copiando {repo}…')
            with tempfile.TemporaryDirectory(prefix='.estudio-import-', dir=root) as temp:
                staging = Path(temp) / folder.name
                dest = staging / 'snapshots' / revision
                dest.mkdir(parents=True)
                for name in names:
                    path = snapshot / name
                    resolved = path.resolve(strict=True)
                    if not resolved.is_relative_to(source):
                        raise ValueError('El archivo de origen apunta fuera de la caché.')
                    before = resolved.stat()
                    shutil.copyfile(resolved, dest / name)
                    after = resolved.stat()
                    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or (dest / name).stat().st_size != before.st_size:
                        raise RuntimeError('El archivo de origen cambió durante la copia.')
                if missing_files(dest):
                    raise RuntimeError('La copia del modelo no está completa.')
                (staging / 'refs').mkdir()
                (staging / 'refs' / 'main').write_text(revision, encoding='utf-8')
                if target.exists() or target.is_symlink():
                    raise RuntimeError('El destino ha cambiado durante la importación.')
                staging.rename(target)
            result['copied'] += 1
    return result


def prune_shared_blobs(data_dir, settings):
    """Conservative cleanup of private shared HF blobs with only stale references.

    Unknown layouts, hard links and live symlinks are deliberately left alone.
    This does not prune revisions or modify the global HF cache.
    """
    root = private_cache(data_dir, settings)
    shared = root / 'blobs'
    marker = shared / '.huggingface-shared-blobs'
    if not _plain_directory(shared) or not marker.is_file() or marker.is_symlink():
        return 0
    count = 0
    with try_file_lock(str(root / '.estudio-maintenance.lock')) as acquired:
        if not acquired:
            raise RuntimeError('Hay otra operación de modelos en curso.')
        links = set()
        def fail_walk(error):
            raise error
        for folder, dirs, files in os.walk(root, followlinks=False, onerror=fail_walk):
            for name in dirs + files:
                path = Path(folder) / name
                try:
                    resolved = path.resolve()
                except (OSError, RuntimeError):
                    # Ambiguous cache layout: do not delete anything.
                    return 0
                if resolved != path.absolute():
                    if path.is_dir():
                        return 0
                    links.add(resolved)
            dirs[:] = [name for name in dirs if _plain_directory(Path(folder) / name)]
        for prefix in shared.iterdir():
            if not _plain_directory(prefix) or not re.fullmatch(r'[0-9a-f]{2}', prefix.name):
                continue
            for refs in prefix.glob('*.refs'):
                digest = refs.stem
                blob = prefix / digest
                if not re.fullmatch(r'[0-9a-f]{64}', digest) or not digest.startswith(prefix.name):
                    continue
                if (refs.is_symlink() or refs.resolve() != refs.absolute() or blob.is_symlink()
                        or not blob.is_file() or blob.resolve() != blob.absolute() or blob in links
                        or blob.stat().st_nlink != 1 or refs.stat().st_nlink != 1):
                    continue
                try:
                    entries = refs.read_text(encoding='utf-8').splitlines()
                except (OSError, UnicodeError):
                    continue
                if not entries or any(not re.fullmatch(r'models--[\w.-]+--[\w.-]+/blobs/[0-9a-f]{40,64}', item) for item in entries):
                    continue
                def reference_exists(item):
                    try:
                        (root / item).lstat()
                        return True
                    except FileNotFoundError:
                        return False
                if any(reference_exists(item) for item in entries):
                    continue
                blob.unlink()
                refs.unlink()
                count += 1
    return count


def accelerator_inventory(data_dir, settings, running_settings=None, active_engine=''):
    from . import vulkan_models, openvino_models
    data = Path(data_dir).resolve()
    configured = [settings, running_settings or settings]
    vulkan_protected = active_engine == 'vulkan' or any(a.get('dispositivo', 'auto') == 'vulkan' for a in configured)
    openvino_protected = active_engine == 'openvino' or any(a.get('dispositivo', 'auto') in ('auto', 'openvino') for a in configured)
    rows = []
    root = data / 'vulkan'
    if _plain_directory(root):
        for name, _, size, _ in vulkan_models.VULKAN_MODELS:
            path = root / name
            if path.is_file() and not path.is_symlink() and path.resolve() == path.absolute():
                rows.append({'id': 'vulkan:' + name, 'name': name, 'engine': 'Vulkan',
                             'bytes': path.stat().st_size, 'complete': path.stat().st_size == size,
                             'protected': vulkan_protected})
    target = data / 'openvino' / openvino_models.MODEL_DIRECTORY
    if _plain_directory(target):
        # Only the published model files and its marker are managed. Keep any
        # runtime, auxiliary metadata or manually installed models untouched.
        paths = [target / name for name in (*openvino_models.REQUIRED_MODEL_FILES, openvino_models.VERIFIED)]
        files = [p for p in paths if p.is_file() and not p.is_symlink() and p.resolve() == p.absolute()]
        if files:
            rows.append({'id': 'openvino:official', 'name': openvino_models.MODEL_DIRECTORY,
                         'engine': 'OpenVINO', 'bytes': sum(p.stat().st_size for p in files),
                         'complete': openvino_models.model_complete(target), 'protected': openvino_protected})
    for row in rows:
        row['size'] = f"{row['bytes'] / 1048576:.1f} MiB"
    return rows


def remove_accelerator_model(data_dir, settings, model_id, running_settings=None, active_engine=''):
    from . import openvino_models
    data = Path(data_dir).resolve()
    row = next((r for r in accelerator_inventory(data, settings, running_settings, active_engine) if r['id'] == model_id), None)
    if not row or row['protected']:
        raise ValueError('El modelo de aceleración no está disponible o está protegido. Cambia de motor y reinicia Estudio.')
    if model_id.startswith('vulkan:'):
        paths = [data / 'vulkan' / row['name']]
    else:
        target = data / 'openvino' / openvino_models.MODEL_DIRECTORY
        paths = [target / name for name in (openvino_models.VERIFIED, *openvino_models.REQUIRED_MODEL_FILES)]
    for path in paths:
        if os.path.lexists(path) and (path.is_symlink() or path.resolve() != path.absolute() or not path.is_file()):
            raise ValueError('El modelo contiene rutas no administradas; no se ha eliminado ningún archivo.')
    for path in paths:
        path.unlink(missing_ok=True)


def storage_overview(data_dir, settings):
    data = Path(data_dir).resolve()
    private = private_cache(data, settings)
    local = _files_size(data, data) if data.is_dir() else 0
    external = _files_size(private, private) if private.is_dir() and not private.is_relative_to(data) else 0
    rows = []
    for label, name in (('Faster Whisper (ubicación predeterminada)', 'whisper-cache'), ('Vulkan', 'vulkan'), ('OpenVINO', 'openvino'), ('CUDA', 'cuda'), ('Caché Xet', 'hf-xet'), ('Actualizaciones', 'updates')):
        path = data / name
        if _plain_directory(path):
            rows.append({'name': label, 'size': f'{_files_size(path, data) / 1048576:.1f} MiB'})
    if external:
        rows.append({'name': 'Faster Whisper (ubicación personalizada)', 'size': f'{external / 1048576:.1f} MiB'})
    return {'path': str(data), 'totalSize': f'{(local + external) / 1048576:.1f} MiB', 'categories': rows}
