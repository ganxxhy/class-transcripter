"""Download and verify the pre-converted OpenVINO Whisper model used by the optional OpenVINO backend."""
import hashlib
from pathlib import Path
import threading

REPO = "OpenVINO/whisper-large-v3-int8-ov"
REVISION = "5603442ef51120fc1d5bb6c8749d01592b14acb5"  # pinned so downloads are reproducible
MODEL_DIRECTORY = "whisper-large-v3-int8-ov"
VERIFIED = ".verified"

# (filename, size in bytes, SHA-256) of every file the pipeline needs at the pinned revision.
# The large files match the Hugging Face LFS metadata; the small ones match their git blob ids.
MODEL_FILES = (
    ("added_tokens.json", 34648, "3c51f66c4c21f9e126970078f11ae77a78c74aee8df606ee9daba86e467108e0"),
    ("config.json", 1195, "2efba1fd9d65450929e2d917a32cf9dec2fd5682d29baa6ff48d31d3a61fb501"),
    ("generation_config.json", 3898, "041bb1619064440f4cb37a53326f5394de3df380f52ca1e2bfae599535414a7b"),
    ("merges.txt", 493869, "2df2990a395e35e8dfbc7511e08c12d56018d8d04691e0133e5d63b21e154dc6"),
    ("normalizer.json", 52666, "bf1c507dc8724ca9cf9903640dacfb69dae2f00edee4f21ceba106a7392f26dd"),
    ("openvino_config.json", 451, "ac8140917e9fae6585bf5a937d4a76fa83015fbaaa1000db434a5d8e39e774f5"),
    ("openvino_decoder_model.bin", 910372790, "fdf13685d5a9c427b9aa5893c2baef362f1e4dddfbf5bf8a47fc03acb35a45ea"),
    ("openvino_decoder_model.xml", 2869528, "cc4b29bb1fc4afb6dcc59db2cf3d149fe5847a7215ca66b4944cb36390b17805"),
    ("openvino_detokenizer.bin", 736198, "f2b3c47825a1089525ff65c0c8e49271e1dee69a401a04fc827ac2de5b7766e4"),
    ("openvino_detokenizer.xml", 9699, "ac37fdd9b044a04130747c6773b85f395e5910e0cfb132a2c937fb533d69b4da"),
    ("openvino_encoder_model.bin", 645332592, "fffcbf47a4cfd5a1e3f57c0569f5ef706245b798ef626db5ffea7b84166ed865"),
    ("openvino_encoder_model.xml", 1518681, "2a19e0ae9b77b5fbf2928793aa232eb84b0554a29fd4f16e190617583bdefcfc"),
    ("openvino_tokenizer.bin", 1898973, "adfa3d9a2920d0f314121270a960ab331ec0f05838544bb8ecaaa422282a6fd4"),
    ("openvino_tokenizer.xml", 27011, "dad2092c08510c043acabeae952cdbd381bc7b9c3272eaef524fa4fbea2f9dc4"),
    ("preprocessor_config.json", 357, "654cf18d3e163b948ceaf9766da56ce0b52de265d58673cf61c9376f126bd499"),
    ("special_tokens_map.json", 2186, "baea4ea09372eb4fca86b4e4346139fd73cb807d5087e9de0948e971739c3e74"),
    ("tokenizer.json", 3930645, "5c1bf30c9e716e1477bedef846b01be0013daecb89e9e3ef7ab89b23c178df1b"),
    ("tokenizer_config.json", 282873, "3c75940dfce3a294fca7041a5faff011677f1b68fa85e47511bb8cf6dccaded6"),
    ("vocab.json", 835528, "6788c80b082e9b0d1393147d3a3e62ba19285ac0c82ace8e5ef00f37ead58971"),
)
REQUIRED_MODEL_FILES = tuple(name for name, _, _ in MODEL_FILES)
MODEL_BYTES = sum(size for _, size, _ in MODEL_FILES)
REPORT_STEP = 5  # percent


def model_complete(path):
    """True when every file exists with its exact size; an interrupted download leaves some missing or short."""
    path = Path(path)
    for name, size, _ in MODEL_FILES:
        try:
            if (path / name).stat().st_size != size:
                return False
        except OSError:
            return False
    return True


def _sha256(path, chunk_size=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while block := file.read(chunk_size):
            digest.update(block)
    return digest.hexdigest()


def verify_model(path):
    """Check every file against its pinned SHA-256; a corrupt file is deleted so the next attempt fetches it again."""
    path = Path(path)
    (path / VERIFIED).unlink(missing_ok=True)
    for name, _, digest in MODEL_FILES:
        if _sha256(path / name) != digest:
            (path / name).unlink(missing_ok=True)
            raise RuntimeError(f"Descarga corrupta: {name}")


def directory_size(path):
    """Bytes under path, including the partial files Hugging Face keeps in its .cache folder."""
    total = 0
    for item in Path(path).rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


class ProgressReporter:
    """Turns byte counts into «NN %» log lines, one every REPORT_STEP percent and never above 99 until done."""

    def __init__(self, total, log, label):
        self.total, self.log, self.label = total, log, label
        self.reported = 0

    def update(self, received):
        percent = min(99, received * 100 // self.total) // REPORT_STEP * REPORT_STEP
        if percent > self.reported:
            self.reported = percent
            self.log(f"Descargando {self.label}: {percent} %")


def _watch(target, reporter, stop):
    while not stop.wait(1.0):
        reporter.update(directory_size(target))


def _snapshot_download(**kwargs):
    from huggingface_hub import snapshot_download
    return snapshot_download(**kwargs)


def download_openvino_model(directory, settings=None, log=print, downloader=_snapshot_download):
    """Fetch the model into directory and verify it. Returns False when the chosen model must be placed by hand."""
    directory = Path(directory)
    chosen = (settings or {}).get("modelo_whisper", "auto")
    if chosen not in ("auto", "large-v3"):
        log(f"Con modelo_whisper={chosen!r} hay que colocar whisper-{chosen}-int8-ov en {directory} a mano (ver README).")
        return False
    target = directory / MODEL_DIRECTORY
    marker = target / VERIFIED
    if model_complete(target) and marker.is_file() and marker.read_text(encoding="utf-8") == REVISION:
        log(f"Ya está: {MODEL_DIRECTORY}")
        return True
    if not model_complete(target):
        directory.mkdir(parents=True, exist_ok=True)
        log(f"Descargando {MODEL_DIRECTORY} (unos 1,6 GB)…")
        stop = threading.Event()
        watcher = threading.Thread(target=_watch, args=(
            target, ProgressReporter(MODEL_BYTES, log, "el modelo de voz"), stop), daemon=True)
        watcher.start()
        try:
            downloader(repo_id=REPO, revision=REVISION, local_dir=str(target), token=False)
        finally:
            stop.set()
            watcher.join()
    log("Comprobando la integridad del modelo…")
    verify_model(target)
    marker.write_text(REVISION, encoding="utf-8")
    log(f"Listo: {MODEL_DIRECTORY}")
    return True
