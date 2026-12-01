"""Prepare CTranslate2 models without modifying unrelated Hugging Face cache entries."""
from pathlib import Path
import os
import hashlib
import re
import time

# Public faster-whisper model aliases; custom repository IDs and local paths are also accepted.
MODEL_REPOSITORIES = {
    **{name: f"Systran/faster-whisper-{name}" for name in (
        "tiny", "tiny.en", "base", "base.en", "small", "small.en", "medium", "medium.en",
        "large-v1", "large-v2", "large-v3")},
    "large": "Systran/faster-whisper-large-v3",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    **{name: f"Systran/faster-{name.replace('distil-', 'distil-whisper-')}" for name in (
        "distil-large-v2", "distil-medium.en", "distil-small.en", "distil-large-v3")},
    "distil-large-v3.5": "distil-whisper/distil-large-v3.5-ct2",
}
REQUIRED = ("model.bin", "config.json", "tokenizer.json")
PATTERNS = [*REQUIRED, "preprocessor_config.json", "vocabulary.*"]


def readable_file(path, size=None, digest=None):
    """Follow symlink chains, including Windows reparse points. Never use lstat size."""
    try:
        path = Path(path)
        actual = path.stat().st_size
        if actual <= 0 or (size is not None and actual != size):
            return False
        with path.open("rb") as file:
            if digest:
                sha = hashlib.sha256()
                for block in iter(lambda: file.read(1 << 20), b""):
                    sha.update(block)
                return sha.hexdigest() == digest
            return bool(file.read(16))
    except OSError:
        return False


def missing_files(directory, *, public=True):
    directory = Path(directory)
    names = REQUIRED if public else REQUIRED[:2]
    missing = [name for name in names if not readable_file(directory / name)]
    vocab = list(directory.glob("vocabulary.*"))
    if public and not vocab:
        missing.append("vocabulary.*")
    missing.extend(p.name for p in vocab if not readable_file(p))
    optional = directory / "preprocessor_config.json"
    if os.path.lexists(optional) and not readable_file(optional):
        missing.append(optional.name)
    return missing


def progress_class(report, filename, file_index, file_count):
    """HF supplies actual byte totals for each file; unknown totals remain indeterminate."""
    from tqdm.auto import tqdm

    class DownloadProgress(tqdm):
        def __init__(self, *args, **kwargs):
            # Keep tqdm's counters active even in a windowed executable without a console.
            self.last_event = 0.0
            kwargs["disable"] = False
            super().__init__(*args, **kwargs)
            self.publish()

        def display(self, *args, **kwargs):
            # No terminal output; reporting is handled by publish().
            return None

        def publish(self):
            total = getattr(self, "total", None)
            current = getattr(self, "n", 0)
            percent = min(100, max(0, int(100 * current / total))) if total and self.unit == "B" else None
            report("downloading", f"{filename} ({file_index}/{file_count})", percent)

        def update(self, n=1):
            result = super().update(n)
            now = time.monotonic()
            if now - self.last_event >= 0.25 or (self.total and self.n >= self.total):
                self.last_event = now
                self.publish()
            return result
    return DownloadProgress


def prepare_model(name, report, log, *, recheck=False):
    """Prefer a readable offline snapshot; fetch only missing or invalid public files.

    No cache-wide deletion, no token inheritance, no change to custom local models.
    An online repair is scoped to an exact repository revision and filename.
    """
    report("checking", name, None)
    local = Path(name).expanduser()
    if local.is_dir():
        missing = missing_files(local, public=False)
        if missing:
            raise RuntimeError(f"Modelo local incompleto o inaccesible: {', '.join(missing)}")
        return str(local.resolve())
    if local.is_absolute() or "\\" in name or name.startswith(("./", "../", "~")):
        raise RuntimeError(f"No existe la carpeta del modelo local: {name}")
    repo = MODEL_REPOSITORIES.get(name, name)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError(f"Modelo Whisper no reconocido: {name}")
    from .model_storage import current_cache
    from .file_lock import try_file_lock
    root = current_cache(create=True)
    with try_file_lock(str(root / ".estudio-maintenance.lock")) as acquired:
        if not acquired:
            raise RuntimeError("Hay otra operación de modelos en curso.")
        return _prepare_repo(name, repo, report, log, recheck, root)


def _prepare_repo(name, repo, report, log, recheck, root):
    from huggingface_hub import HfApi, hf_hub_download, snapshot_download
    try:
        cached = Path(snapshot_download(repo, cache_dir=str(root), local_files_only=True, token=False, allow_patterns=PATTERNS))
    except Exception:
        cached = None
    if cached is not None and not recheck and not missing_files(cached):
        return str(cached)

    report("checking", f"Consultando {name}…", None)
    # Resolve the current branch through the official cache API, which maintains refs/main.
    # Only the small configuration file is requested at this stage.
    directory = Path(snapshot_download(repo, cache_dir=str(root), token=False, allow_patterns=["config.json"]))
    info = HfApi().model_info(repo, revision=directory.name, files_metadata=True, token=False)
    if not info.sha or info.sha != directory.name:
        raise RuntimeError("Hugging Face no devolvió una revisión coherente del modelo.")
    files = {f.rfilename: f for f in info.siblings or []
             if f.rfilename in REQUIRED or f.rfilename == "preprocessor_config.json"
             or (f.rfilename.startswith("vocabulary.") and "/" not in f.rfilename and "\\" not in f.rfilename and ":" not in f.rfilename)}
    if any(n not in files for n in REQUIRED) or not any(n.startswith("vocabulary.") for n in files):
        raise RuntimeError("El repositorio no contiene todos los archivos del modelo CTranslate2.")
    ordered = sorted(files, key=lambda n: (n == "model.bin", n))
    for index, filename in enumerate(ordered, 1):
        metadata = files[filename]
        size = metadata.size
        digest = getattr(getattr(metadata, "lfs", None), "sha256", None) if recheck else None
        if directory is not None and readable_file(directory / filename, size, digest):
            continue
        broken = directory is not None and os.path.lexists(directory / filename)
        report("downloading", f"{filename} ({index}/{len(ordered)})", None)
        log(f"Descargando archivo de Whisper: {filename} ({index}/{len(ordered)})")
        kwargs = dict(repo_id=repo, cache_dir=str(root), filename=filename, revision=info.sha, token=False,
                      tqdm_class=progress_class(report, filename, index, len(ordered)))
        if broken:
            log(f"Reparando archivo de Whisper incompleto o inaccesible: {filename}")
        path = Path(hf_hub_download(**kwargs, force_download=broken))
        if not readable_file(path, size, digest) and not broken:
            log(f"Reintentando únicamente el archivo de Whisper: {filename}")
            path = Path(hf_hub_download(**kwargs, force_download=True))
        if not readable_file(path, size, digest):
            raise RuntimeError(f"Archivo de Whisper incompleto o inaccesible tras la descarga: {filename}")
        directory = path.parent
    if directory is None or missing_files(directory):
        raise RuntimeError("El modelo de Whisper no está completo tras la descarga.")
    return str(directory)
