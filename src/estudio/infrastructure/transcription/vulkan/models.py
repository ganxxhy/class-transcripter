"""Download and verify the GGML models used by the optional Vulkan worker."""
from pathlib import Path
import urllib.request

from estudio.infrastructure.downloads.verified import fetch_verified

WHISPER_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{}"
VAD_URL = "https://huggingface.co/ggml-org/whisper-vad/resolve/main/{}"

TURBO = "ggml-large-v3-turbo.bin"
VAD = "ggml-silero-v6.2.0.bin"

# (filename, url, size in bytes, sha256), taken from the Hugging Face LFS metadata.
VULKAN_MODELS = (
    (TURBO, WHISPER_URL.format(TURBO), 1624555275,
     "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69"),
    ("ggml-small.bin", WHISPER_URL.format("ggml-small.bin"), 487601967,
     "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b"),
    ("ggml-medium.bin", WHISPER_URL.format("ggml-medium.bin"), 1533763059,
     "6c14d5adee5f86394037b4e4e8b59f1673b6cee10e3cf0b11bbdbee79c156208"),
    ("ggml-large-v3.bin", WHISPER_URL.format("ggml-large-v3.bin"), 3095033483,
     "64d182b440b98d5203c4f9bd541544d84c605196c4f7b845dfa11fb23594d1e2"),
    (VAD, VAD_URL.format(VAD), 885098,
     "2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987"),
)


def selected_entries(model):
    name = TURBO if model == "auto" else f"ggml-{model}.bin"
    return tuple(entry for entry in VULKAN_MODELS if entry[0] in (name, VAD))


def model_file_ready(path):
    """Check expected size for distributed models and readability for manual models."""
    path = Path(path)
    try:
        size = path.stat().st_size
        expected = next((entry[2] for entry in VULKAN_MODELS if entry[0] == path.name), None)
        if size <= 0 or (expected is not None and size != expected):
            return False
        with path.open("rb") as stream:
            return bool(stream.read(1))
    except OSError:
        return False


def download_size(directory, model):
    return sum(entry[2] for entry in selected_entries(model) if not model_file_ready(Path(directory) / entry[0]))


def download_vulkan_models(directory, settings=None, log=print,
                           opener=urllib.request.urlopen, chunk_size=1 << 20):
    """Fetch missing models into directory; files of the expected size are kept."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    chosen = (settings or {}).get("modelo_whisper", "auto")
    entries = selected_entries(chosen)
    if not any(entry[0] != VAD for entry in entries):
        log(f"Con modelo_whisper={chosen!r} hay que colocar ggml-{chosen}.bin en {directory} a mano (ver README).")
    for name, url, size, digest in entries:
        final = directory / name
        if model_file_ready(final):
            log(f"Ya está: {name}")
            continue
        log(f"Descargando {name}…")
        fetch_verified(name, url, size, digest, directory, log, opener, chunk_size)
        log(f"Listo: {name}")
