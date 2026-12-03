# Estudio

(Antes "Agente de clases".) Aplicación de escritorio para Windows y Linux que graba tus clases, las transcribe en tu propio ordenador (Whisper) y genera un resumen por asignatura: primero la clase entera en orden y por temas, y aparte los exámenes, trabajos y fechas importantes.

**Web:** https://ganxxhy.github.io/class-transcripter/

## Descargar

Ve a [Releases](../../releases), descarga `Estudio-…-instalador.exe` y ábrelo. Funciona en Windows 10 y 11 de 64 bits, no pide permisos de administrador y no necesitas instalar nada más.

### Linux

Descarga `Estudio-…-x86_64.AppImage`, hazlo ejecutable (`chmod +x Estudio-*.AppImage`) y ábrelo. Hace falta una distribución de 64 bits con PipeWire o PulseAudio (la de casi cualquier escritorio actual); la app usa PipeWire, luego PulseAudio y solo al final ALSA directo.

- Al abrir Estudio por primera vez crea su lanzador en el menú. El inicio con la sesión se controla en Ajustes. Si mueves el AppImage, se corrige solo al abrirlo.
- Estudio utiliza Qt Quick de forma nativa, sin Tkinter, WebKitGTK ni WebView2. En Linux necesitas las bibliotecas habituales del escritorio (X11 o Wayland).
- En GNOME hace falta la extensión AppIndicator para ver el icono junto al reloj; si no, la ventana se minimiza.
- Si no tienes la app de escritorio de Claude (en Linux no hay una versión oficial confirmada), puedes hacer los resúmenes con tu cuenta de ChatGPT o con una clave de API (Ajustes → Resúmenes e inteligencia artificial). El panel «Mis clases» se conecta con las versiones de la comunidad que usen `~/.config/Claude`.

La primera vez que abras la app, un asistente nativo Qt Quick/QML, con el diseño Jornada y un calendario semanal editable, previo a la ventana principal te permite configurar tu perfil, asignaturas y horario (a mano o mediante JSON), micrófono, grabación, modelo y aceleración, proveedor de IA, apariencia, inicio con el sistema, cierre, notificaciones y actualizaciones. Puedes omitir pasos, retomar el asistente y cambiar todos los ajustes después. El cielo del asistente recorre una mañana, una tarde y una noche ilustrativas a medida que avanzas; las preferencias explícitas de tema y acento prevalecen y la aplicación principal utiliza la posición solar real.

En instalaciones nuevas, Estudio arranca con la sesión mostrando la ventana y se minimiza a la bandeja al cerrar (a la barra de tareas si no hay bandeja). El tema y el acento siguen el cielo. La escucha automática está desactivada y requiere horario y permiso; los resúmenes automáticos están desactivados y requieren activación explícita y un proveedor configurado. Las preferencias existentes se conservan al actualizar.

Las actualizaciones oficiales se comprueban al iniciar y cada seis horas. La descarga automática, activada por defecto, prepara un archivo verificado mediante SHA-256 sin instalarlo. Puedes desactivar la comprobación, la descarga o las notificaciones por separado; instalar requiere confirmación y que no haya tareas en curso. Las compilaciones de desarrollo y CI no se actualizan automáticamente.

Puedes minimizar Estudio a la bandeja, si tu escritorio la ofrece, y activar la escucha según tu horario después de confirmar el permiso para grabar. El inicio de sesión y la escucha automática son preferencias independientes.

## Cómo funciona

- **Transcripción en local:** el audio nunca sale de tu ordenador.
- **Resúmenes con tu cuenta de Claude:** publicas tu propio panel "Mis clases" en Claude ([instrucciones](hub/PUBLICAR.md)) y los resúmenes se hacen con tu suscripción. Ves tus clases desde el móvil o cualquier ordenador.
- **Resúmenes con tu cuenta de ChatGPT:** conecta tu cuenta en Ajustes y elige un modelo. El texto se procesa con tu plan de ChatGPT al terminar la clase; los apuntes se guardan en Estudio y se consultan en el visor local «Mis clases». No requiere una clave API.
- **Resúmenes con clave de API (opcional):** si pones una clave de Claude o Gemini, o configuras un modelo compatible con OpenAI, puedes solicitar el resumen desde Estudio; solo se solicita automáticamente si activas esa preferencia.
- **Privacidad:** el audio y la transcripción se quedan siempre en tu ordenador. Con un servicio externo (Claude, Gemini, OpenAI, Cloudflare…) el texto de la transcripción sí se envía a ese servicio para resumirlo; con un modelo local (Ollama, LM Studio…) no sale nada. Enviar el contenido de las clases a un tercero también puede estar sujeto a las normas de tu universidad.
- Tus datos se guardan en `Documentos\AgenteClases` (Windows) o en `~/.local/share/estudio`, con la configuración en `~/.config/estudio` (Linux).

Los modelos públicos de Whisper y OpenVINO se descargan sin utilizar los tokens de Hugging Face del usuario. No hace falta iniciar sesión ni modificar las credenciales de otros proyectos. Si utilizas un modelo privado de faster-whisper, descárgalo por separado y configura la ruta local en `modelo_whisper`.

## Preparación del modelo y aceleración NVIDIA

El modelo Whisper se prepara al abrir Estudio, no durante la instalación. En Grabaciones puedes seguir la descarga por archivo y reintentar si falla. Los archivos públicos se descargan sin credenciales de Hugging Face; Estudio utiliza una caché propia por perfil y comprueba los archivos siguiendo sus enlaces simbólicos. Puedes importar modelos compatibles desde otras cachés desde Ajustes, sin modificar su origen. No borra la caché compartida ni modifica modelos privados. El comando `python agente/app.py --descargar-modelo` permite preparar el modelo desde terminal y devuelve un código de error si no se puede cargar; registra el resultado en `datos/model-download.log`.

En Ajustes → Aceleración, Estudio detecta una GPU NVIDIA y avisa cuando faltan bibliotecas CUDA 12/cuDNN 9. En Windows y Linux x86-64 puedes instalar el runtime opcional desde la aplicación (unos 1,4 GB de descarga, varios GB de espacio). Utiliza paquetes oficiales de NVIDIA de PyPI con versiones y SHA-256 fijados, instalados únicamente en `datos/cuda`. No modifica el controlador de vídeo, el Python del sistema ni otros proyectos. Requiere un controlador NVIDIA compatible; reinicia Estudio después y verifica el dispositivo en el registro. Las bibliotecas pueden estar disponibles sin que la GPU sea utilizable, por lo que la prueba de inferencia real sigue siendo necesaria. Si CUDA falla, Estudio puede usar CPU.

## Optional Intel and AMD GPU transcription

Estudio can use `whisper.cpp` with Vulkan on Windows and Linux. The worker looks for an integrated or discrete Intel or AMD GPU with a Vulkan 1.2 or newer driver, preferring a discrete GPU when both types are present. Actual support and speed depend on the GPU, driver and available memory. Verified so far only on an Intel integrated GPU (Lunar Lake, Mesa driver, Linux); AMD and Windows have not been tested on real hardware, so treat them as experimental and report results. The standard installer and AppImage include the optional Vulkan worker alongside the existing `faster-whisper` CPU and NVIDIA CUDA backend. In Ajustes → Aceleración, prepare the optional Vulkan models (about 0.49–3.10 GB depending on the selected model), select Vulkan under Dispositivo, save and restart. GPU vendor detection does not guarantee Vulkan compatibility; the actual model load and inference verify it. Users running from source can build the worker manually as described below.

1. Install a Vulkan driver for your GPU. If you are running from source without a bundled worker, install CMake, a C++ toolchain and the Vulkan headers and shader compiler (`glslc`). On Windows, use a Visual Studio C++ toolchain and the Vulkan SDK.
2. From the repository root, build the optional worker.

   ```sh
   cmake -S packaging/native/vulkan -B build/vulkan -DCMAKE_BUILD_TYPE=Release
   cmake --build build/vulkan --config Release --parallel
   ```

3. Put `studio-whisper-vulkan` (Linux) or `studio-whisper-vulkan.exe` (Windows, typically under `build/vulkan/Release`) in the `datos/vulkan` subdirectory of Estudio's data root. The default is `~/.local/share/estudio/datos/vulkan` for the AppImage and `Documents\AgenteClases\datos\vulkan` on Windows. When running from source it is `agente/datos/vulkan`. If you set `AGENTE_CLASES_DATOS`, use its `datos/vulkan` subdirectory.
4. Download the two GGML models into that directory. The simplest way is to let Estudio do it (it verifies size and SHA-256 of what it downloads, supports small, medium, large-v3 and large-v3-turbo, and keeps existing readable files of the expected size): `python agente/app.py --descargar-modelo-vulkan` from source, or run the installed executable with the same argument. The manual alternative is:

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

### OpenVINO on Intel GPUs (faster than Vulkan)

On Intel integrated and discrete GPUs, OpenVINO encodes much faster than Vulkan. The installer and AppImage can download the runtime themselves: use `--instalar-openvino` (add `--sin-modelo` to skip the model), which fetches pinned wheels from PyPI (about 65 MB on Linux and 90 MB on Windows), verifies their SHA-256 and extracts them into `datos/openvino/runtime`, followed by the pre-converted `OpenVINO/whisper-large-v3-int8-ov` model (about 1.6 GB, pinned to a fixed revision) into `datos/openvino`. The packaged apps use Python 3.12; when running from source on another Python version, use `pip install openvino-genai` in the same environment and `python agente/app.py --descargar-modelo-openvino` instead. Then use `"dispositivo": "openvino"`, pick it in Ajustes, or leave `"auto"`, which tries OpenVINO before CPU when its runtime and complete model are available. If the package, the model or a GPU is missing, or OpenVINO fails during a class, Estudio logs why and continues on CPU. After a failure during a class, Estudio stays on CPU until it is restarted. Ajustes detects an Intel GPU and offers an «Activar aceleración Intel» button that downloads the runtime and model (it asks first, shows the download progress as a percentage and never runs at startup). Every model file is checked against pinned SHA-256 sums after the download, and if `modelo_whisper` selects a model that has to be placed by hand the installation says so instead of reporting success; on hybrid systems the NVIDIA and Intel options are shown independently. CUDA retains priority in automatic mode.

On an Intel Core Ultra 7 258V (Lunar Lake, Arc iGPU, Linux) this measured about 12× on clear TV audio and about 19× on faint audio, against about 6.4× for CPU `large-v3-turbo` on the same samples. Differences to be aware of: the model is `large-v3` (int8), not `large-v3-turbo`, because no official `turbo` conversion exists; the text matched whisper.cpp closely, but OpenVINO does not trim silence, so quiet speech after a pause can be missed more often than on the CPU path; the NPU is not used; Windows and AMD are untested.

## Resúmenes con tu cuenta de ChatGPT

Esta opción es independiente de `openai`, el proveedor de API. Utiliza el flujo oficial [Sign in with ChatGPT para aplicaciones de código abierto](https://developers.openai.com/siwc/token-sharing-open-source), actualmente en fase de disponibilidad limitada por cuenta, modelo y políticas de OpenAI.

1. Abre Estudio y, en el paso «¿Cómo quieres los resúmenes?» (o Ajustes → Configurar proveedor de resúmenes / cuenta de ChatGPT), selecciona «Con mi cuenta de ChatGPT».
2. Pulsa «Continuar con ChatGPT». Inicia sesión en tu navegador habitual, autoriza Estudio y concede permiso para utilizar tu plan.
3. Vuelve a Estudio, selecciona un modelo del catálogo de tu cuenta y guarda los ajustes.
4. Al terminar la siguiente clase, Estudio transcribe el audio con Whisper. Puedes generar el resumen manualmente o utilizar los resúmenes automáticos (desactivados por defecto en instalaciones nuevas; configurables). Abre «Mis clases» para consultar los apuntes y la transcripción por asignatura.

Puedes cambiar de cuenta, volver a autorizarla o desconectarla desde los ajustes. Las grabaciones y los apuntes no se borran al cambiar de proveedor. El visor de ChatGPT es local: no crea conversaciones en tu historial de ChatGPT ni publica un artefacto de Claude. La sincronización móvil del panel de Claude sigue siendo exclusiva de ese panel. El visor local está integrado en la interfaz Qt de Estudio. «Asignaturas y horario» abre el calendario semanal; para modificarlo, entra en «Ajustes → Editar asignaturas y horario», sin volver a configurar la cuenta ni el micrófono.

Las peticiones utilizan los límites de tu plan de ChatGPT, no una clave de API ni la facturación del proveedor `openai`. Revisa [el uso de ChatGPT](https://chatgpt.com/settings/usage) y desactiva los créditos adicionales si no quieres utilizarlos. Cuando se alcance un límite, Estudio pausa los resúmenes de esa cuenta; consulta los ajustes de uso y pulsa «Reanudar resúmenes» cuando vuelva a estar disponible. No se cambia automáticamente a un proveedor de pago.

El audio no se envía a OpenAI; solo se transmite el texto necesario para resumir. Los tokens OAuth se guardan fuera de los datos de las clases, protegidos con DPAPI en Windows y permisos de usuario en Linux. El flujo no lee cookies ni credenciales de tu navegador. Consulta [la documentación técnica](docs/CHATGPT.md) para conocer los límites y la validación.

## Resúmenes con otros modelos

En Ajustes (o en `config.json`, dentro de `ajustes`; en Linux está en `~/.config/estudio`) elige el proveedor `openai`: sirve cualquier servicio con endpoint `/chat/completions` al estilo de OpenAI.

| Servicio | `openai_base_url` | `modelo_openai` (ejemplo) | Clave |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1` | el que quieras | Sí |
| Ollama | `http://localhost:11434/v1` | el que hayas descargado | No |
| LM Studio | `http://localhost:1234/v1` | el que hayas cargado | No |
| llama.cpp | `http://localhost:8080/v1` | el que sirvas | No |
| Cloudflare Workers AI | `https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/v1` | `@cf/google/gemma-4-26b-a4b-it` | Token con permisos Workers AI (Read y Edit) |

```json
"ajustes": {
  "proveedor": "openai",
  "openai_base_url": "http://localhost:11434/v1",
  "modelo_openai": "el-modelo-que-sea",
  "openai_api_key": ""
}
```

- La clave también puede ir en la variable de entorno `OPENAI_API_KEY`. Con modelos locales puede quedar vacía.
- Los modelos pequeños no siempre devuelven JSON válido: Estudio lo pide en las instrucciones, comprueba que estén todos los campos y, si no, pide la respuesta otra vez una vez. Si sigue mal, la clase queda con el error y se reintenta más tarde (la transcripción no se pierde).
- Los servidores locales suelen recortar el contexto sin avisar: sube `num_ctx` en Ollama o "Context Length" en LM Studio, porque una clase son muchos tokens.
- Cloudflare, cómo conseguir los datos (el panel puede cambiar de nombres):
  1. Crea una cuenta gratuita en [dash.cloudflare.com](https://dash.cloudflare.com).
  2. **ID de cuenta:** en *Workers & Pages* aparece como *Account ID*; también está en la dirección del panel (`dash.cloudflare.com/<ID>/…`). Sustituye `{ACCOUNT_ID}` en la dirección del servidor por ese ID.
  3. **Clave:** en [Mi perfil → API Tokens](https://dash.cloudflare.com/profile/api-tokens) pulsa *Create Token*, usa la plantilla *Workers AI* (o un token personalizado con los permisos de cuenta *Workers AI: Read* y *Edit*) y copia el token al crearlo: no se vuelve a mostrar. Ese token es la clave.
- Cloudflare: el plan gratuito da 10.000 neurons al día, que se reinician a las 00:00 UTC. Si se agotan, el mensaje de error muestra lo que responde el servicio.

## Aviso legal

Antes de grabar una clase, asegúrate de tener permiso del profesorado y de cumplir las normas de tu universidad. Tú eres responsable del uso que hagas de las grabaciones.

## Para desarrollar

- `src/estudio/`: la aplicación y sus recursos (grabación, transcripción, resúmenes, Qt y MCP). `config.ejemplo.json` es una plantilla.
- `agente/`: lanzadores de compatibilidad y ubicación de datos de desarrollo; tu `config.json` real nunca se sube.
- `hub/`: el panel "Mis clases".
- `docs/`: la web de la app (GitHub Pages), con la guía de diseño "Jornada" en `docs/DISENO.md`.
- `packaging/`: puntos de entrada de compilación (`entrypoints/`), scripts comunes (`common/`), instaladores (`windows/`, `linux/`) y código C++ (`native/`).
- `CAMBIOS.md`: novedades de cada versión (salen en Releases y en el aviso de actualización).
- `tests/`: pruebas (`python tests/test_horario.py`, `python tests/test_linux.py` y `python tests/test_resumen.py` y `python tests/test_chatgpt.py`).

Desde el código: `python -m pip install -e .` y `python -m estudio` (también `python agente/app.py`). En Linux, `bash packaging/linux/install.sh` crea el entorno y el lanzador del menú; el modelo se prepara al abrir Estudio (necesita Python 3.10–3.13, PortAudio y las bibliotecas de Qt para X11 o Wayland).

El instalador de Windows y el AppImage los compila GitHub Actions en cada cambio (pestaña Actions). Para publicar una versión: añade su sección `## X.Y.Z` en `CAMBIOS.md`, crea la etiqueta `vX.Y.Z` y se sube sola a Releases. Las apps ya instaladas avisarán de la actualización.

## Perfiles de demostración para desarrollo

Desde la raíz del código fuente, genera un perfil en un directorio **nuevo** y ábrelo de forma aislada. Por ejemplo, en PowerShell:

```powershell
$demoDir = Join-Path $env:TEMP ("estudio-demo-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
python tools/seed_demo.py --data-dir $demoDir
python agente/app.py --data-dir $demoDir
```

El generador crea datos ficticios en SQLite con el mismo formato que la aplicación, no una interfaz simulada. Puedes elegir `--weeks 7`, `--seed 42` y `--today YYYY-MM-DD` (por defecto, la fecha local). Rechaza cualquier directorio existente. No copia credenciales ni datos del usuario, no crea audio real y no solicita resúmenes ni descarga modelos. Al abrir la aplicación normalmente, esta puede preparar Whisper como en cualquier perfil nuevo. No se debe subir el perfil generado al repositorio.
