"""Exercise the texts Settings shows about optional GPU acceleration."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from estudio.acceleration_advice import AccelerationStatus, acceleration_advice, install_done_text, vulkan_advice


def status(vendors, ready=False, vulkan=False, pack=True, running=False):
    return AccelerationStatus(vendors, ready, vulkan, pack, running)


class AdviceTests(unittest.TestCase):
    def test_intel_without_the_pack_offers_the_download(self):
        advice = acceleration_advice(status(["intel"]), "auto")
        self.assertTrue(advice.can_install)
        self.assertIn("1,7 GB", advice.text)

    def test_intel_with_a_ready_pack_confirms_it(self):
        advice = acceleration_advice(status(["intel"], ready=True), "auto")
        self.assertEqual(advice.text, "GPU Intel detectada: la aceleración con OpenVINO está lista.")
        self.assertFalse(advice.can_install)

    def test_ready_pack_with_another_device_says_how_to_use_it(self):
        advice = acceleration_advice(status(["intel"], ready=True), "cpu")
        self.assertIn("Elige «Automático»", advice.text)
        self.assertFalse(advice.can_install)

    def test_running_install_has_priority(self):
        advice = acceleration_advice(status(["intel"], running=True), "auto")
        self.assertIn("Descargando", advice.text)
        self.assertFalse(advice.can_install)

    def test_unsupported_python_points_to_manual_install(self):
        advice = acceleration_advice(status(["intel"], pack=False), "auto")
        self.assertIn("pip install openvino-genai", advice.text)
        self.assertFalse(advice.can_install)

    def test_amd_only_gets_text(self):
        for vulkan, fragment in ((False, "compilar el motor"), (True, "Vulkan está instalado")):
            with self.subTest(vulkan=vulkan):
                advice = acceleration_advice(status(["amd"], vulkan=vulkan), "auto")
                self.assertIn(fragment, advice.text)
                self.assertFalse(advice.can_install)

    def test_hybrid_gpu_keeps_intel_option(self):
        self.assertTrue(acceleration_advice(status(["intel", "nvidia"]), "auto").can_install)
        self.assertIsNone(acceleration_advice(status(["nvidia"]), "auto"))
        self.assertIsNone(acceleration_advice(status([]), "auto"))

    def test_vulkan_options_detect_amd_and_intel_independently_of_nvidia(self):
        for vendors in (["amd"], ["intel"], ["amd", "nvidia"], ["intel", "nvidia"]):
            info = vulkan_advice(vendors, installed=True, model="small", model_present=False,
                                 vad_present=False, device="auto", bytes_missing=488487065, gpu_name="Radeon")
            self.assertTrue(info["detected"])
            self.assertTrue(info["canInstall"])
            self.assertEqual(info["downloadLabel"], "488,5 MB")
            self.assertIn("Radeon", info["text"])
        self.assertFalse(vulkan_advice(["nvidia"], installed=True, model="auto", model_present=False,
                                       vad_present=False, device="auto")["detected"])

    def test_missing_worker_or_incompatible_driver_disables_vulkan_download(self):
        for installed, error in ((False, ""), (True, "Unsupported driver")):
            info = vulkan_advice(["amd"], installed=installed, model="auto", model_present=False,
                                 vad_present=False, device="auto", probe_error=error)
            self.assertTrue(info["detected"])
            self.assertFalse(info["canInstall"])
            self.assertFalse(info["resourcesReady"])
            if error:
                self.assertEqual(info["text"], error)

    def test_prepared_resources_do_not_claim_gpu_inference_is_validated(self):
        info = vulkan_advice(["amd"], installed=True, model="large-v3", model_present=True,
                             vad_present=True, device="cpu")
        self.assertTrue(info["resourcesReady"])
        self.assertFalse(info["canInstall"])
        self.assertIn("Selecciona Vulkan", info["text"])

    def test_custom_model_without_file_cannot_start_download(self):
        info = vulkan_advice(["amd"], installed=True, model="custom", model_present=False,
                             vad_present=False, device="auto")
        self.assertFalse(info["canInstall"])
        self.assertIn("manualmente", info["text"])

    def test_failure_checking_nvidia_does_not_hide_amd_or_intel(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock, patch
        from estudio.recording_service import RecordingService
        service = RecordingService.__new__(RecordingService)
        service.log = Mock()
        service.cuda_status = Mock(side_effect=RuntimeError("DLL failure"))
        cfg = {"ajustes": {"modelo_whisper": "small", "dispositivo": "cpu"}}
        vendors = ["amd", "intel", "nvidia"]
        with TemporaryDirectory() as tmp, patch("estudio.recording_service.RUTA_DATOS", tmp), \
                patch("estudio.recording_service.cargar", return_value=cfg), \
                patch("estudio.infrastructure.gpu_detection.detect_gpu_vendors", return_value=vendors), \
                patch("estudio.recording_service.acceleration_status", return_value=status(vendors)), \
                patch("estudio.infrastructure.vulkan_whisper.VulkanWhisper") as engine:
            engine.return_value.directory = Path(tmp)
            engine.return_value.model_resources.return_value = (False, False)
            engine.return_value.installed.return_value = True
            engine.return_value.hardware_probe.return_value = ("Radeon", "")
            info = service.hardware_status()
            self.assertTrue(info["nvidia"]["detected"])
            self.assertFalse(info["nvidia"]["canInstall"])
            self.assertTrue(info["intel"]["canInstall"])
            self.assertTrue(info["vulkan"]["canInstall"])
            self.assertIn("Radeon", info["vulkan"]["text"])
            service.log.assert_called_once()

    def test_done_text_depends_on_the_chosen_device(self):
        self.assertIn("Reinicia", install_done_text("auto"))
        self.assertIn("Reinicia", install_done_text("openvino"))
        self.assertIn("Elige", install_done_text("cpu"))


if __name__ == "__main__":
    unittest.main()
