<p align="center">
  <img src="docs/assets/icon.svg" width="132" alt="Logotipo de Estudio">
</p>

<h1 align="center">Estudio</h1>

<p align="center"><strong>Tus clases grabadas, resumidas y en orden.</strong></p>
<p align="center"><em>Graba en local. Organiza tus apuntes. Elige cómo resumirlos.</em></p>
<p align="center">Escritorio nativo · Windows y Linux · Python y Qt Quick/QML</p>
<p align="center">Última versión documentada: <strong>1.4.0</strong> · <a href="https://github.com/ganxxhy/class-transcripter/releases/latest">Releases</a> · Desarrollo: <strong>1.5.0.dev0</strong> · Arquitectura modular</p>
<p align="center">
  <a href="https://ganxxhy.github.io/class-transcripter/">Web</a> ·
  <a href="#descargar">Descargar</a> ·
  <a href="#primeros-pasos">Primeros pasos</a> ·
  <a href="docs/ARQUITECTURA.md">Arquitectura</a> ·
  <a href="docs/README.md">Documentación</a> ·
  <a href="CAMBIOS.md">Cambios</a>
</p>

---

Estudio (antes «Agente de clases») es una aplicación de escritorio para estudiantes universitarios. Permite grabar y transcribir clases en el propio ordenador, organizarlas por asignaturas y generar apuntes, tareas y exámenes mediante un proveedor de IA opcional. No necesita un navegador integrado ni una cuenta de IA para transcribir.

## Qué puedes hacer

| Área | Funcionalidad |
| --- | --- |
| Jornada | Configurador inicial, panel de actividad, cielo astronómico aproximado, tema y acento configurables. |
| Horario | Asignaturas y calendario semanal editable, importación de JSON y grabación manual o programada. |
| Grabaciones | Medidor de audio, transcripción en directo, preparación y gestión de modelos locales. |
| Biblioteca | Clases, transcripciones, resúmenes, búsqueda, exportación de documentos. |
| Organización | Tareas, exámenes, estadísticas y seguimiento de actividad. |
| IA | Claude mediante panel externo opcional, cuenta ChatGPT compatible, API de Claude/Gemini/OpenAI y servicios compatibles locales o remotos. |
| Sistema | Instancia única, bandeja, inicio con sesión, notificaciones, actualizaciones verificadas con confirmación. |

La aplicación local utiliza Qt Quick/QML y SQLite. El panel externo de Claude y la web pública son independientes de la aplicación nativa.

## Descargar

Desde [Releases](https://github.com/ganxxhy/class-transcripter/releases), descarga el artefacto oficial de tu plataforma. La web enlaza los instaladores de la última release estable mediante su manifiesto de descargas; las funcionalidades de la rama de desarrollo pueden no estar disponibles todavía en esa release.

| Plataforma | Cómo empezar |
| --- | --- |
| Windows 10/11 x64 | Abre `Estudio-…-instalador.exe`. Instalación por usuario, sin permisos de administrador. |
| Linux x86-64 | Descarga `Estudio-…-x86_64.AppImage`, dale permisos (`chmod +x Estudio-*.AppImage`) y ejecútalo. Requiere PipeWire o PulseAudio y las bibliotecas habituales del escritorio. |
| macOS | Sin paquete oficial actualmente. |

En GNOME, la bandeja puede requerir AppIndicator. En Linux el lanzador se ajusta al mover el AppImage. Si una descarga está bloqueada, no desactives la protección: consulta [verificación y seguridad](docs/SEGURIDAD_DISTRIBUCION.md). Los paquetes de desarrollo no se actualizan automáticamente.

## Primeros pasos

1. Abre Estudio y completa el asistente de nueve pasos. Puedes guardar un borrador y retomar el proceso.
2. Configura tus asignaturas, horario y micrófono. La preparación de modelos se realiza en la aplicación, no en el instalador.
3. Graba manualmente o habilita la escucha automática con permiso. Los márgenes de inicio, descanso y fin son configurables.
4. Consulta la transcripción local. Para generar resúmenes, elige un proveedor en Ajustes; la automatización es opcional y está desactivada por defecto en instalaciones nuevas.
5. Revisa las clases, tareas, exámenes y estadísticas desde el escritorio.

En instalaciones nuevas, la escucha por horario y los resúmenes automáticos están desactivados. El inicio con la sesión, la bandeja y las notificaciones son preferencias independientes. Las actualizaciones oficiales se comprueban al iniciar y cada seis horas; la descarga automática prepara un instalador verificado, pero no lo ejecuta sin confirmación.

Los ajustes de tema y acento pueden seguir el cielo o elegirse independientemente. El Sol y la Luna se proyectan según una efeméride aproximada; las nubes y la meteorología del escritorio son decorativas y simuladas, no un pronóstico. El asistente utiliza una jornada ilustrativa.

## Transcripción e inteligencia artificial

| Motor | Uso |
| --- | --- |
| Faster Whisper | CPU y CUDA NVIDIA si las bibliotecas y el dispositivo son compatibles. |
| OpenVINO | Aceleración opcional Intel; selección automática si está preparada y CUDA no está disponible. |
| whisper.cpp/Vulkan | Aceleración opcional seleccionada explícitamente; el rendimiento depende del hardware. |

La preparación comprueba archivos y mantiene cachés privadas por perfil. La aplicación puede recurrir a CPU ante fallos de aceleración. Consulta [modelos, instalación y mediciones](docs/TRANSCRIPTION.md) para tamaños, hashes y limitaciones.

Los resúmenes no son necesarios para grabar ni transcribir. Puedes utilizar [tu cuenta de ChatGPT compatible y su plan](docs/CHATGPT.md), [proveedores de IA por API o locales](docs/PROVIDERS.md), o [el panel externo de Claude](hub/PUBLICAR.md). El registro MCP de Claude Desktop es opcional y está desactivado por defecto en instalaciones nuevas. Las cuentas, claves y límites son independientes del motor de transcripción.

## Privacidad y almacenamiento

- El audio se procesa localmente. Un proveedor remoto de resúmenes recibe el texto necesario de la clase, no el audio; un proveedor local puede procesarlo sin salir del ordenador.
- Los datos de usuario se guardan en `Documentos/AgenteClases` (Windows) o en las rutas XDG de Linux (`~/.local/share/estudio` y `~/.config/estudio` por defecto). Las instalaciones conservan sus datos al actualizar. La desinstalación conserva los datos por defecto.
- El cielo del escritorio usa la zona horaria o ciudad elegida; la ubicación por IP requiere permiso. La meteorología del escritorio es simulada. La web pública tiene su propia demostración y consulta el tiempo de una ubicación aproximada.
- La grabación de clases y el envío de sus transcripciones a terceros requieren respetar los permisos y las normas de tu universidad.

## Documentación

| Guía | Contenido |
| --- | --- |
| [Arquitectura](docs/ARQUITECTURA.md) | Capas, dependencias, servicios, persistencia, Qt, MCP y distribución. |
| [Transcripción](docs/TRANSCRIPTION.md) | CPU, CUDA, OpenVINO, Vulkan, modelos y cachés. |
| [Proveedores](docs/PROVIDERS.md) | Configuración de IA, cuentas y servicios compatibles. |
| [ChatGPT](docs/CHATGPT.md) | Flujo de cuenta, credenciales, límites y comprobaciones. |
| [Diseño Jornada](docs/DISENO.md) | Sistema visual, cielo y web pública. |
| [Distribución](docs/REVISION_DISTRIBUCION.md) · [Seguridad](docs/SEGURIDAD_DISTRIBUCION.md) | Compilación, evidencias de licencia, verificaciones y cautelas. |
| [Panel Claude](hub/PUBLICAR.md) · [Cambios](CAMBIOS.md) | Integración opcional y evolución publicada. |

## Para desarrollar

Desde la raíz del repositorio, con Python 3.10–3.13 (Python 3.12 para los paquetes oficiales):

```sh
python -m pip install -e .
python -m estudio
python tools/check_architecture.py
python tools/run_tests.py
```

En Linux, `bash packaging/linux/install.sh` prepara el entorno y el lanzador. Para trabajar con datos ficticios utiliza un directorio nuevo y aislado:

```powershell
$demoDir = Join-Path $env:TEMP ("estudio-demo-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
python tools/seed_demo.py --data-dir $demoDir
python -m estudio --data-dir $demoDir
```

El generador admite `--weeks`, `--seed` y `--today`; no crea audio, no usa cuentas reales y rechaza directorios existentes. La aplicación puede preparar el modelo al abrir el perfil.

```text
src/estudio/    Paquete Python canónico y recursos de escritorio
packaging/      Windows, Linux, código nativo y compilación
hub/            Panel externo de Claude
docs/           Guías y web pública de GitHub Pages
tests/          Pruebas agrupadas por responsabilidad
tools/          Validaciones y utilidades de desarrollo
.estudio-data/  Perfil histórico de desarrollo (no versionado)
```

Al ejecutar `python -m estudio` desde el código fuente se reutiliza el perfil `.estudio-data/` (o `agente/` si contiene un perfil histórico y no existe el canónico). `--data-dir RUTA` conserva su comportamiento de perfil explícito. Para pruebas desechables, `--temp-dir` crea un perfil aislado y lo elimina después de una salida correcta del proceso; `--keep-temp-dir` lo conserva. Los cierres fallidos conservan los datos para diagnóstico.

```powershell
python -m estudio --temp-dir --weather storm
python -m estudio --temp-dir --keep-temp-dir --weather storm
python -m estudio --list-temp-dirs
python -m estudio --reuse-temp-dir ID --keep-temp-dir
python -m estudio --delete-temp-dir ID
python -m estudio --delete-all-temp-dirs
```

Sustituye `ID` por el identificador de la lista. Reutilizar un perfil también lo elimina al cerrar correctamente, salvo `--keep-temp-dir`. Los comandos solo gestionan perfiles creados por este mecanismo; el borrado excluye perfiles activos, históricos, instalados y rutas arbitrarias. `--weather` fuerza una condición decorativa sin guardar preferencias (`clear`, `partly_cloudy`, `overcast`, `rain`, `storm`, `snow`, `fog`). Los lanzadores históricos ya no se distribuyen. Consulta [las rutas de desarrollo](docs/ARQUITECTURA.md#paquete-python-y-arranque).

Las reglas de dependencia estática no registran excepciones ni ciclos conocidos; esto no sustituye las pruebas de integración ni certifica los paquetes finales. El empaquetado usa GitHub Actions y `packaging/entrypoints/`. Para construir un wheel con aislamiento: `python -m pip wheel --no-deps --wheel-dir build/wheel .`.

## Contribuir y licencia

Consulta [las incidencias](https://github.com/ganxxhy/class-transcripter/issues) y las [reglas de desarrollo](AGENTS.md). No incluyas grabaciones, configuraciones, credenciales ni datos de usuario. La licencia general del código propio está pendiente de definición por los titulares; el acceso público al repositorio no equivale por sí solo a una licencia de código abierto. Véase [la revisión de distribución](docs/REVISION_DISTRIBUCION.md).
