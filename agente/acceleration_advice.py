"""Decide what Settings should tell the user about optional GPU acceleration (no UI code)."""
from collections import namedtuple

AccelerationStatus = namedtuple("AccelerationStatus", "vendors openvino_ready vulkan_installed pack_available install_running")
Advice = namedtuple("Advice", "text can_install")

USES_OPENVINO = ("auto", "openvino")


def acceleration_advice(status, device):
    """Return Intel advice (including hybrid PCs), or the legacy AMD advice."""
    if "intel" in status.vendors:
        if status.install_running:
            return Advice("Descargando la aceleración Intel en segundo plano…", False)
        if status.openvino_ready:
            if device in USES_OPENVINO:
                return Advice("GPU Intel detectada: la aceleración con OpenVINO está lista.", False)
            return Advice("GPU Intel detectada: OpenVINO está listo. Elige «Automático» o «GPU Intel (OpenVINO, opcional)» "
                          "en Dispositivo para usarlo.", False)
        if status.pack_available:
            return Advice("GPU Intel detectada. Con OpenVINO la transcripción puede ir bastante más rápida que en CPU. "
                          "Hay que descargar unos 1,7 GB (motor y modelo).", True)
        return Advice("GPU Intel detectada. En esta instalación OpenVINO se activa a mano: pip install openvino-genai "
                      "y --descargar-modelo-openvino (ver README).", False)
    if "amd" in status.vendors:
        if status.vulkan_installed:
            return Advice("GPU AMD detectada: el motor de Vulkan está instalado. Elige «GPU Intel o AMD (Vulkan, opcional)» "
                          "en Dispositivo para probarlo.", False)
        return Advice("GPU AMD detectada. Vulkan puede liberar la CPU, pero hay que compilar el motor y descargar los "
                      "modelos (ver README, sección Vulkan).", False)
    return None


def vulkan_advice(vendors, *, installed, model, model_present, vad_present, device, bytes_missing=0, gpu_name="", probe_error=""):
    """Describe Vulkan resources without claiming GPU compatibility before inference."""
    detected = bool({"amd", "intel"}.intersection(vendors))
    result = {"detected": detected, "canInstall": False, "text": "", "resourcesReady": False}
    if not detected:
        return result
    if not installed:
        result["text"] = "Motor Vulkan no disponible en esta instalación. Consulta el README para compilarlo desde código."
    elif probe_error:
        result["text"] = probe_error
    elif model_present and vad_present:
        result["resourcesReady"] = True
        result["text"] = ("Motor y modelos disponibles. Reinicia Estudio para comprobar Vulkan con una GPU real."
                          if device == "vulkan" else
                          "Motor y modelos disponibles. Selecciona Vulkan en Dispositivo, guarda y reinicia Estudio para probarlo.")
    elif model not in ("auto", "small", "medium", "large-v3-turbo", "large-v3") and not model_present:
        result["text"] = (f"Falta el modelo GGML {model}. Selecciona un modelo estándar, guarda los ajustes y prepara Vulkan; "
                          "o instala el modelo GGML manualmente (README).")
    else:
        result["canInstall"] = True
        size = (f"{bytes_missing / 1e9:.2f} GB" if bytes_missing >= 1e9 else
                f"{bytes_missing / 1e6:.1f} MB").replace(".", ",")
        result["downloadLabel"] = size
        result["text"] = f"Motor disponible. Faltan modelos Vulkan ({size}). Descarga opcional y verificada."
    if gpu_name:
        result["text"] = f"GPU Vulkan: {gpu_name}. " + result["text"]
    return result


def install_done_text(device):
    if device in USES_OPENVINO:
        return "Listo. Reinicia Estudio para usar OpenVINO."
    return "Listo. Elige «Automático» o «GPU Intel (OpenVINO, opcional)» en Dispositivo, guarda y reinicia Estudio."
