"""Concrete GPU inspection and maintenance operations, independent of Qt."""
import os
from pathlib import Path

from estudio.acceleration_advice import acceleration_advice, install_done_text, vulkan_advice


def acceleration_status(settings, data_directory, log=print, *, vendors=None):
    """Detect GPU vendors and installed engines without loading any GPU runtime."""
    from estudio.acceleration_advice import AccelerationStatus
    from estudio.infrastructure.system.gpu_detection import detect_gpu_vendors
    from estudio.infrastructure.transcription.openvino.runtime import install_running, pack_available
    from estudio.infrastructure.transcription.openvino.engine import OpenVinoWhisper
    from estudio.infrastructure.transcription.vulkan.engine import VulkanWhisper
    data = Path(data_directory)
    vendors = detect_gpu_vendors() if vendors is None else vendors
    return AccelerationStatus(vendors, "intel" in vendors and OpenVinoWhisper(data / "openvino", settings, log).ready(),
                              VulkanWhisper(data / "vulkan", settings, log).installed(),
                              pack_available(), install_running(data / "openvino"))


def install_openvino_pack(settings, data_directory, log=print, include_model=True):
    """Download the OpenVINO runtime and model for Intel GPUs; returns a message when the model needs a manual step."""
    from estudio.infrastructure.transcription.openvino.runtime import install_acceleration_pack
    return install_acceleration_pack(Path(data_directory) / "openvino", settings, log, include_model)


class HardwareMaintenance:
    def __init__(self, load_config, data_directory):
        self.load_config = load_config
        self.data_directory = data_directory

    def hardware_status(self, log):
        from estudio.infrastructure.system.gpu_detection import detect_gpu_vendors
        from estudio.infrastructure.transcription.vulkan.engine import VulkanWhisper
        from estudio.infrastructure.transcription.vulkan.models import download_size
        settings = self.load_config()["ajustes"]
        vendors = detect_gpu_vendors()
        intel = {"detected": "intel" in vendors, "canInstall": False, "text": ""}
        if intel["detected"]:
            try:
                status = acceleration_status(self.load_config()["ajustes"], self.data_directory, log=log, vendors=vendors)
                advice = acceleration_advice(status, settings.get("dispositivo", "auto"))
                if advice:
                    intel.update(canInstall=advice.can_install, text=advice.text)
            except Exception as error:
                log(f"No se pudo comprobar OpenVINO: {error}")
                intel["text"] = "No se pudo comprobar OpenVINO. Consulta el registro."
        try:
            nvidia = self.cuda_status(vendors)
        except Exception as error:
            log(f"No se pudo comprobar CUDA: {error}")
            nvidia = {"detected": "nvidia" in vendors, "canInstall": False,
                      "text": "No se pudo comprobar CUDA. Consulta el registro."}
        try:
            engine = VulkanWhisper(os.path.join(self.data_directory, "vulkan"), settings, log)
            model_present, vad_present = engine.model_resources()
            gpu_name, probe_error = engine.hardware_probe() if {"amd", "intel"}.intersection(vendors) else ("", "")
            model = settings.get("modelo_whisper", "auto")
            vulkan = vulkan_advice(vendors, installed=engine.installed(), model=model,
                                   model_present=model_present, vad_present=vad_present,
                                   device=settings.get("dispositivo", "auto"),
                                   bytes_missing=download_size(engine.directory, model), gpu_name=gpu_name,
                                   probe_error=probe_error)
        except Exception as error:
            log(f"No se pudo comprobar Vulkan: {error}")
            vulkan = {"detected": bool({"amd", "intel"}.intersection(vendors)), "canInstall": False,
                      "text": "No se pudo comprobar Vulkan. Consulta el registro."}
        return {"vendors": vendors, "nvidia": nvidia, "intel": intel, "vulkan": vulkan}

    def install_intel(self, log, progress):
        status = acceleration_status(self.load_config()["ajustes"], self.data_directory, log=log)
        advice = acceleration_advice(status, self.load_config()["ajustes"].get("dispositivo", "auto"))
        if "intel" not in status.vendors or not advice or not advice.can_install:
            raise RuntimeError("Instalación no disponible.")
        note = install_openvino_pack(self.load_config()["ajustes"], self.data_directory, progress)
        return note or install_done_text(self.load_config()["ajustes"].get("dispositivo", "auto"))

    def install_vulkan(self, log, progress):
        if not self.hardware_status(log)["vulkan"]["canInstall"]:
            raise RuntimeError("La descarga de modelos Vulkan no está disponible o no es necesaria.")
        from estudio.infrastructure.transcription.vulkan.models import download_vulkan_models
        download_vulkan_models(Path(self.data_directory) / "vulkan", self.load_config()["ajustes"], progress)
        from estudio.infrastructure.transcription.vulkan.engine import VulkanWhisper
        engine = VulkanWhisper(os.path.join(self.data_directory, "vulkan"), self.load_config()["ajustes"], log)
        if not all(engine.model_resources()):
            raise RuntimeError("Los modelos Vulkan no están completos.")
        return "Modelos Vulkan preparados. Selecciona Vulkan en Dispositivo, guarda y reinicia Estudio para probar la GPU."

    def cuda_status(self, vendors=None):
        from estudio.infrastructure.transcription.whisper.cuda_runtime import status
        return status(os.path.join(self.data_directory, "cuda"), vendors=vendors)

    def install_cuda(self, log, progress):
        from estudio.infrastructure.transcription.whisper.cuda_runtime import install_runtime
        if not self.cuda_status()["canInstall"]:
            raise RuntimeError("La instalación de CUDA no está disponible o no es necesaria.")
        install_runtime(os.path.join(self.data_directory, "cuda"), progress)
        return "Runtime NVIDIA instalado. Reinicia Estudio para probar CUDA."
