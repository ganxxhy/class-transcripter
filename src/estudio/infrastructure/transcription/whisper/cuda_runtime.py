"""Optional, isolated NVIDIA CUDA 12 / cuDNN 9 runtime for CTranslate2.

Use pinned official NVIDIA wheels from PyPI, not a global toolkit or pip in a frozen app.
The host NVIDIA driver is still required. Download and extraction are opt-in.
"""
import ctypes
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sys
import tempfile
import threading
import urllib.request
from urllib.parse import urlparse
import uuid
import zipfile

from estudio.infrastructure.downloads.verified import fetch_verified
from estudio.infrastructure.storage.file_lock import try_file_lock

# SHA-256 values from the corresponding official PyPI release files.
# Windows and Linux x86-64 use distinct artifacts; no fallback to another platform.
WHEELS = {
    "win32": (
        ("nvidia-cuda-runtime-cu12", "12.9.79", "win_amd64", "8e018af8fa02363876860388bd10ccb89eb9ab8fb0aa749aaf58430a9f7c4891"),
        ("nvidia-cuda-nvrtc-cu12", "12.9.86", "win_amd64", "72972ebdcf504d69462d3bcd67e7b81edd25d0fb85a2c46d3ea3517666636349"),
        ("nvidia-cublas-cu12", "12.9.1.4", "win_amd64", "1e5fee10662e6e52bd71dec533fbbd4971bb70a5f24f3bc3793e5c2e9dc640bf"),
        ("nvidia-cudnn-cu12", "9.10.2.21", "win_amd64", "c6288de7d63e6cf62988f0923f96dc339cea362decb1bf5b3141883392a7d65e"),
    ),
    "linux": (
        ("nvidia-cuda-runtime-cu12", "12.9.79", "manylinux2014_x86_64.manylinux_2_17_x86_64", "25bba2dfb01d48a9b59ca474a1ac43c6ebf7011f1b0b8cc44f54eb6ac48a96c3"),
        ("nvidia-cuda-nvrtc-cu12", "12.9.86", "manylinux2010_x86_64.manylinux_2_12_x86_64", "210cf05005a447e29214e9ce50851e83fc5f4358df8b453155d5e1918094dcb4"),
        ("nvidia-cublas-cu12", "12.9.1.4", "manylinux_2_27_x86_64", "453611eb21a7c1f2c2156ed9f3a45b691deda0440ec550860290dc901af5b4c2"),
        ("nvidia-cudnn-cu12", "9.10.2.21", "manylinux_2_27_x86_64", "949452be657fa16687d0930933f032835951ef0892b37d2d53824d1a84dc97a8"),
    ),
}
REQUIRED_LIBRARIES = {
    "win32": ("cublasLt64_12.dll", "cublas64_12.dll", "cudnn64_9.dll"),
    "linux": ("libcublasLt.so.12", "libcublas.so.12", "libcudnn.so.9"),
}
_HANDLES = {}
_DIRECTORIES = {}
_LOAD_LOCK = threading.RLock()


def system_key(system=None, machine=None):
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    if machine not in ("amd64", "x86_64"):
        return None
    if system.startswith("linux"):
        return "linux"
    return system if system == "win32" else None


def resolve_wheel(spec, opener=urllib.request.urlopen):
    package, version, tag, digest = spec
    filename = f"{package.replace('-', '_')}-{version}-py3-none-{tag}.whl"
    with opener(f"https://pypi.org/pypi/{package}/{version}/json", timeout=30) as response:
        data = json.load(response)
    for item in data.get("urls", []):
        url = urlparse(item.get("url", ""))
        if (item.get("filename") == filename and item.get("digests", {}).get("sha256") == digest
                and url.scheme == "https" and url.hostname == "files.pythonhosted.org"
                and not item.get("yanked") and isinstance(item.get("size"), int) and item["size"] > 0):
            return filename, item["url"], item["size"], digest
    raise RuntimeError(f"No se encontró el paquete NVIDIA verificado: {filename}")


def active_directory(root):
    root = Path(root)
    try:
        marker = json.loads((root / "active.json").read_text(encoding="utf-8"))
        name = marker["directory"]
        if marker.get("system") == system_key() and re.fullmatch(r"runtime-[a-f0-9]{32}", name):
            candidate = root / name
            if candidate.is_dir():
                return candidate
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def _extract_runtime(wheel, target, system):
    """Only extract NVIDIA runtime libraries and license metadata, never arbitrary Python code."""
    with zipfile.ZipFile(wheel) as archive:
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if (entry.is_dir() or path.is_absolute() or ".." in path.parts or "\\" in entry.filename
                    or ":" in entry.filename or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                continue
            library = (len(path.parts) == 4 and path.parts[0] == "nvidia"
                       and path.parts[2] == ("bin" if system == "win32" else "lib")
                       and (path.name.lower().endswith(".dll") if system == "win32" else ".so" in path.name))
            license_file = (len(path.parts) >= 2 and path.parts[0].endswith(".dist-info")
                            and ("license" in path.name.lower() or "licenses" in path.parts[1:-1]))
            if not (library or license_file):
                continue
            destination = target.joinpath(*path.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output, length=1 << 20)


def install_runtime(root, log=print, *, system=None):
    system = system or system_key()
    if system not in WHEELS:
        raise RuntimeError("No hay un paquete CUDA preparado para esta plataforma.")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with try_file_lock(str(root / ".install.lock")) as acquired:
        if not acquired:
            raise RuntimeError("Ya hay una instalación de NVIDIA en curso.")
        specs = [resolve_wheel(spec) for spec in WHEELS[system]]
        total = sum(spec[2] for spec in specs)
        # Allow the compressed wheels, decompressed DLLs and a conservative margin.
        if shutil.disk_usage(root).free < total * 3 + 256 * 1024**2:
            raise RuntimeError("No hay espacio suficiente para instalar la aceleración NVIDIA.")
        log(f"Descargando aceleración NVIDIA: {total / 10**9:.2f} GB")
        name = "runtime-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory(prefix="cuda-stage-", dir=root) as work:
            work = Path(work)
            payload = work / "payload"
            payload.mkdir()
            for index, (filename, url, size, digest) in enumerate(specs, 1):
                log(f"Paquete NVIDIA {index}/{len(specs)}: {filename}")
                fetch_verified(filename, url, size, digest, work, log)
                log(f"Verificando y extrayendo {filename}")
                _extract_runtime(work / filename, payload, system)
                (work / filename).unlink()
            if any(not any(p.is_file() and p.stat().st_size for p in payload.rglob(lib))
                   for lib in REQUIRED_LIBRARIES[system]):
                raise RuntimeError("El paquete NVIDIA no contiene las bibliotecas requeridas.")
            destination = root / name
            os.replace(payload, destination)
            marker = work / "active.json"
            marker.write_text(json.dumps({"directory": name, "system": system}, indent=2), encoding="utf-8")
            os.replace(marker, root / "active.json")
    log("Bibliotecas NVIDIA instaladas. Reinicia Estudio para probar CUDA.")


def library_directories(root=None, *, system=None):
    system = system or system_key()
    if not system:
        return []
    base = active_directory(root) if root is not None else None
    roots = ([base] if base else []) + [Path(p) for p in sys.path if p]
    kind = "bin" if system == "win32" else "lib"
    paths = [d for parent in roots for d in (parent / "nvidia").glob(f"*/{kind}") if d.is_dir()]
    if system == "win32" and os.environ.get("CUDA_PATH"):
        paths.append(Path(os.environ["CUDA_PATH"]) / "bin")
    return list(dict.fromkeys(str(d.resolve()) for d in paths if d.is_dir()))


def prepare_libraries(root=None):
    """Make the private runtime and existing pip NVIDIA packages visible to the native loader."""
    system = system_key()
    if not system:
        return
    with _LOAD_LOCK:
        dirs = library_directories(root, system=system)
        if system == "win32":
            for directory in dirs:
                if directory not in _DIRECTORIES:
                    try:
                        # Keep handles alive for the lifetime of the process.
                        _DIRECTORIES[directory] = os.add_dll_directory(directory)
                    except OSError:
                        pass
            path = os.environ.get("PATH", "").split(os.pathsep)
            os.environ["PATH"] = os.pathsep.join(list(dict.fromkeys(dirs + path)))
            # Load the main libraries by absolute path so CTranslate2 can reuse them.
            for lib in REQUIRED_LIBRARIES[system]:
                if lib in _HANDLES:
                    continue
                for directory in dirs:
                    candidate = Path(directory) / lib
                    if candidate.is_file():
                        try:
                            _HANDLES[lib] = ctypes.WinDLL(str(candidate))
                            break
                        except OSError:
                            continue
        else:
            # LD_LIBRARY_PATH changes after process startup are not reliably observed by dlopen.
            # Preload SONAMEs in dependency order. A second pass handles cross-library references.
            paths = [p for d in dirs for p in sorted(Path(d).glob("lib*.so*")) if p.is_file()]
            order = ("libcudart", "libnvrtc-builtins", "libnvrtc", "libcublasLt", "libcublas", "libcudnn")
            paths.sort(key=lambda p: next((i for i, prefix in enumerate(order) if p.name.startswith(prefix)), len(order)))
            for _ in range(2):
                for path in paths:
                    if path.name not in _HANDLES:
                        try:
                            _HANDLES[path.name] = ctypes.CDLL(str(path), mode=ctypes.RTLD_GLOBAL)
                        except OSError:
                            pass


def missing_libraries(root=None):
    system = system_key()
    if not system:
        return []
    prepare_libraries(root)
    missing = []
    with _LOAD_LOCK:
        for lib in REQUIRED_LIBRARIES[system]:
            if lib in _HANDLES:
                continue
            try:
                _HANDLES[lib] = ctypes.WinDLL(lib) if system == "win32" else ctypes.CDLL(lib, mode=ctypes.RTLD_GLOBAL)
            except OSError:
                missing.append(lib)
    return missing


def status(root, *, vendors=None):
    from estudio.infrastructure.system.gpu_detection import detect_gpu_vendors
    if vendors is None:
        vendors = detect_gpu_vendors()
    if "nvidia" not in vendors:
        return {"detected": False, "canInstall": False, "text": ""}
    if not system_key():
        return {"detected": True, "canInstall": False, "text": "GPU NVIDIA detectada, pero no hay paquete CUDA para esta plataforma."}
    missing = missing_libraries(root)
    try:
        import ctranslate2
        driver = ctranslate2.get_cuda_device_count() > 0
    except Exception:
        driver = False
    if not missing:
        text = ("Bibliotecas CUDA 12 y cuDNN 9 disponibles. La carga real del modelo verifica la GPU."
                if driver else "Bibliotecas NVIDIA disponibles, pero el controlador no ofrece una GPU CUDA utilizable.")
        return {"detected": True, "canInstall": False, "text": text}
    installed = active_directory(root)
    if installed and all(any(p.is_file() and p.stat().st_size for p in installed.rglob(lib))
                         for lib in REQUIRED_LIBRARIES[system_key()]):
        return {"detected": True, "canInstall": False,
                "text": "Runtime NVIDIA instalado, pero no se pueden cargar algunas bibliotecas. Reinicia Estudio y comprueba el controlador: " + ", ".join(missing)}
    return {"detected": True, "canInstall": True,
            "text": "Faltan bibliotecas NVIDIA: " + ", ".join(missing) + ". Puedes instalar el runtime opcional; también necesitas un controlador compatible."}
