# Transcripción local y aceleración

[← Estudio](../README.md) · [Arquitectura](ARQUITECTURA.md) · [Distribución](REVISION_DISTRIBUCION.md)

Los resultados de rendimiento de esta guía son mediciones históricas en hardware concreto, no garantías de compatibilidad ni de velocidad.

## Preparación del modelo y aceleración NVIDIA

El modelo Whisper se prepara al abrir Estudio, no durante la instalación. En Grabaciones puedes seguir la descarga por archivo y reintentar si falla. Los archivos públicos se descargan sin credenciales de Hugging Face; Estudio utiliza una caché propia por perfil y comprueba los archivos siguiendo sus enlaces simbólicos. Puedes importar modelos compatibles desde otras cachés desde Ajustes, sin modificar su origen. No borra la caché compartida ni modifica modelos privados. El comando `python -m estudio --descargar-modelo` permite preparar el modelo desde terminal y devuelve un código de error si no se puede cargar; registra el resultado en `datos/model-download.log`.

En Ajustes → Aceleración, Estudio detecta una GPU NVIDIA y avisa cuando faltan bibliotecas CUDA 12/cuDNN 9. En Windows y Linux x86-64 puedes instalar el runtime opcional desde la aplicación (unos 1,4 GB de descarga, varios GB de espacio). Utiliza paquetes oficiales de NVIDIA de PyPI con versiones y SHA-256 fijados, instalados únicamente en `datos/cuda`. No modifica el controlador de vídeo, el Python del sistema ni otros proyectos. Requiere un controlador NVIDIA compatible; reinicia Estudio después y verifica el dispositivo en el registro. Las bibliotecas pueden estar disponibles sin que la GPU sea utilizable, por lo que la prueba de inferencia real sigue siendo necesaria. Si CUDA falla, Estudio puede usar CPU.

## Transcripción opcional con GPU Intel y AMD (Vulkan)

Estudio can use `whisper.cpp` with Vulkan on Windows and Linux. The worker looks for an integrated or discrete Intel or AMD GPU with a Vulkan 1.2 or newer driver, preferring a discrete GPU when both types are present. Actual support and speed depend on the GPU, driver and available memory. Verified so far only on an Intel integrated GPU (Lunar Lake, Mesa driver, Linux); AMD and Windows have not been tested on real hardware, so treat them as experimental and report results. The standard installer and AppImage include the optional Vulkan worker alongside the existing `faster-whisper` CPU and NVIDIA CUDA backend. In Ajustes → Aceleración, prepare the optional Vulkan models (about 0.49–3.10 GB depending on the selected model), select Vulkan under Dispositivo, save and restart. GPU vendor detection does not guarantee Vulkan compatibility; the actual model load and inference verify it. Users running from source can build the worker manually as described below.

1. Install a Vulkan driver for your GPU. If you are running from source without a bundled worker, install CMake, a C++ toolchain and the Vulkan headers and shader compiler (`glslc`). On Windows, use a Visual Studio C++ toolchain and the Vulkan SDK.
2. From the repository root, build the optional worker.

   ```sh
   cmake -S packaging/native/vulkan -B build/vulkan -DCMAKE_BUILD_TYPE=Release
   cmake --build build/vulkan --config Release --parallel
   ```

3. Put `studio-whisper-vulkan` (Linux) or `studio-whisper-vulkan.exe` (Windows, typically under `build/vulkan/Release`) in the `datos/vulkan` subdirectory of Estudio's data root. The default is `~/.local/share/estudio/datos/vulkan` for the AppImage and `Documents\AgenteClases\datos\vulkan` on Windows. When running from source it is `.estudio-data/datos/vulkan`, or `agente/datos/vulkan` for an existing legacy profile. If you set `AGENTE_CLASES_DATOS`, use its `datos/vulkan` subdirectory.
4. Download the two GGML models into that directory. The simplest way is to let Estudio do it (it verifies size and SHA-256 of what it downloads, supports small, medium, large-v3 and large-v3-turbo, and keeps existing readable files of the expected size): `python -m estudio --descargar-modelo-vulkan` from source, or run the installed executable with the same argument. The manual alternative is:

   ```sh
   cd <datos/vulkan directory>
   curl -fLO https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin   # 1624555275 bytes
   curl -fLO https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v6.2.0.bin      # 885098 bytes
   sha256sum ggml-*.bin
   ```

   Expected SHA-256: `1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69` (large-v3-turbo) and `2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987` (Silero). The packaged worker is included in the installer or AppImage; build it as in step 2 only for source installations. For a custom model outside the supported standard choices, install the matching `ggml-<model>.bin` by hand. If a file is missing, the log names it and the folder where Estudio looks for it, then falls back to CPU.
5. Restart Estudio. In the `ajustes` object of `config.json`, `"dispositivo": "auto"` tries CUDA only if its device and required libraries are available, then the optional OpenVINO backend if its runtime and model are ready, then CPU; Vulkan is used only when selected explicitly because it measured slower than CPU on the tested hardware. Set `"dispositivo": "vulkan"` (or `"openvino"`) to try that engine first with CPU fallback, or use `"cpu"` or `"cuda"` to select an existing backend directly. The same choice is available in Ajustes → «Dispositivo de transcripción»; it applies the next time Estudio starts.

The transcription log shows the active model and device, any fallback reason, and a real-time speed multiplier per chunk. To compare Vulkan with CPU, transcribe the same sample with `modelo_whisper` set to `large-v3-turbo` for both runs and compare the speed after model startup. A value above `1.0×` means the chunk was processed faster than it was recorded.

Vulkan frees the processor but is not always faster than it. On an Intel Core Ultra 7 258V (Lunar Lake) with its integrated GPU, `large-v3-turbo` measured about 3.5× (clear TV audio) to 5× (faint audio) on Vulkan against about 6.4× on CPU on the same samples; the GPU encoder takes roughly 4 s per 30 s window. Measure on your own hardware and choose "Solo CPU" if CPU is faster for you.

## OpenVINO para GPU Intel

On Intel integrated and discrete GPUs, OpenVINO encodes much faster than Vulkan. The installer and AppImage can download the runtime themselves: use `--instalar-openvino` (add `--sin-modelo` to skip the model), which fetches pinned wheels from PyPI (about 65 MB on Linux and 90 MB on Windows), verifies their SHA-256 and extracts them into `datos/openvino/runtime`, followed by the pre-converted `OpenVINO/whisper-large-v3-int8-ov` model (about 1.6 GB, pinned to a fixed revision) into `datos/openvino`. The packaged apps use Python 3.12; when running from source on another Python version, use `pip install openvino-genai` in the same environment and `python -m estudio --descargar-modelo-openvino` instead. Then use `"dispositivo": "openvino"`, pick it in Ajustes, or leave `"auto"`, which tries OpenVINO before CPU when its runtime and complete model are available. If the package, the model or a GPU is missing, or OpenVINO fails during a class, Estudio logs why and continues on CPU. After a failure during a class, Estudio stays on CPU until it is restarted. Ajustes detects an Intel GPU and offers an «Activar aceleración Intel» button that downloads the runtime and model (it asks first, shows the download progress as a percentage and never runs at startup). Every model file is checked against pinned SHA-256 sums after the download, and if `modelo_whisper` selects a model that has to be placed by hand the installation says so instead of reporting success; on hybrid systems the NVIDIA and Intel options are shown independently. CUDA retains priority in automatic mode.

On an Intel Core Ultra 7 258V (Lunar Lake, Arc iGPU, Linux) this measured about 12× on clear TV audio and about 19× on faint audio, against about 6.4× for CPU `large-v3-turbo` on the same samples. Differences to be aware of: the model is `large-v3` (int8), not `large-v3-turbo`, because no official `turbo` conversion exists; the text matched whisper.cpp closely, but OpenVINO does not trim silence, so quiet speech after a pause can be missed more often than on the CPU path; the NPU is not used; Windows and AMD are untested.
