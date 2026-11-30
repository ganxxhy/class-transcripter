"""Classify local log messages and prepare an editable, redacted issue draft."""
import platform
import re
from urllib.parse import urlencode


_WARNING = re.compile(r"\b(?:warning|warn|advertencia|aviso|no se pudo usar|no disponible|no admite|se reintentará|se intentará|se usará cpu|fall[oó].*cpu|no se pudieron consultar)\b", re.I)
_ERROR = re.compile(r"\b(?:error|exception|traceback|failed|fatal|no se pudo (?:cargar|iniciar|resumir|transcribir|activar|guardar|cerrar)|fall[oó])\b", re.I)


def classify(message):
    # A recovered backend failure is a warning, not a fatal recording error.
    if re.search(r"(?i)\b(?:error de captura|error transcribiendo|error cargando el modelo|fatal|traceback)\b", message):
        return "error"
    if re.search(r"(?i)\b(?:nueva clase|modo manual|modo automático|resumen listo|resumen en cola|iniciando resumen)\s*:", message):
        return "info"
    if _WARNING.search(message):
        return "warning"
    if _ERROR.search(message):
        return "error"
    return "info"


def entries(lines):
    return [{"text": str(line), "level": classify(str(line))} for line in lines]


def redact(message):
    text = str(message)[:1800]
    text = re.sub(r"(?i)\b(?:authorization\s*:\s*bearer|bearer)\s+[^\s,;]+", "Bearer [oculto]", text)
    text = re.sub(r"(?i)(\b(?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|password|contraseña|token|secret)\b[\s'\"]*[:=]\s*)[^\s,;]+", r"\1[oculto]", text)
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]+|gh[pousr]_[A-Za-z0-9_]+|hf_[A-Za-z0-9_]+|eyJ[A-Za-z0-9_.-]+)\b", "[credencial oculta]", text)
    text = re.sub(r"https?://[^\s<>\"]+", "[URL oculta]", text)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[correo oculto]", text)
    text = re.sub(r"(?i)(?:[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|/(?:home|Users)/)[^\s\\/]+", "[directorio personal]", text)
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}_\d{6}_[\w-]+", "[id de clase oculto]", text)
    return text


def draft(message, version, qt_version, *, model=None, device=None):
    level = classify(message)
    if level == "info":
        raise ValueError("Selecciona un error o aviso del registro.")
    label = "Warning" if level == "warning" else "Error"
    # No account, paths, transcript, hostname or unselected log lines.
    from importlib.metadata import PackageNotFoundError, version as package_version
    versions = []
    for name in ("faster-whisper", "ctranslate2", "sounddevice"):
        try:
            versions.append(f"- {name}: {package_version(name)}")
        except PackageNotFoundError:
            pass
    if model in ("auto", "small", "medium", "large-v3-turbo", "large-v3"):
        versions.append(f"- Modelo Whisper configurado: {model}")
    if device in ("auto", "cpu", "cuda", "openvino", "vulkan"):
        versions.append(f"- Dispositivo configurado: {device}")
    environment = "\n".join(versions)
    body = (f"## {label} en Estudio (Qt)\n\n"
            f"```text\n{redact(message).replace('```', '[bloque]')}\n```\n\n"
            f"## Entorno\n- Estudio: {version}\n- Interfaz: Qt Quick\n"
            f"- Sistema: {platform.system()} {platform.release()} ({platform.machine()})\n"
            f"- Python: {platform.python_version()}\n- Qt: {qt_version}\n{environment}\n\n"
            "## Qué estaba haciendo\n\n<!-- Describe aquí cómo reproducirlo. -->\n")
    return {"title": f"[{label}] Estudio · interfaz Qt", "body": body}


def issue_url(title, body):
    return "https://github.com/ganxxhy/class-transcripter/issues/new?" + urlencode({"title": str(title)[:180], "body": str(body)[:6000]})
