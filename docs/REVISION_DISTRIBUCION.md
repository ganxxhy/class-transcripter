# Revisión técnica de la PR #41 y preparación de distribución

## Alcance y referencias

- Base de la PR consultada: [`02388b6`](https://github.com/ganxxhy/class-transcripter/commit/02388b6071366752230a4276156fc4fcfad981d1).
- Último commit publicado al consultar: [`916629b`](https://github.com/the-33/class-transcripter/commit/916629b10c6728f5b62ef3ea6aeba062df687e8b).
- La [comparación de la PR](https://github.com/ganxxhy/class-transcripter/pull/41/files) incluye cinco commits. Los parches locales posteriores al commit publicado todavía no están reflejados en GitHub.
- Revisión local sobre la reconstrucción acumulada hasta el parche 19a. Se contrastó el selector de motores `agente/infrastructure/transcription.py` con la versión de la base y se consultaron los archivos de motor, descargas y empaquetado actuales. No es una revisión exhaustiva línea a línea de todos los archivos frente a `main`.

## Motor de transcripción

| Área | Comportamiento revisado | Pendiente de comprobación real |
|---|---|---|
| CPU / Faster Whisper | Preparación por archivo, caché propia, autenticación desactivada para modelos públicos, carga local y prueba inicial. | Calidad, memoria, audio representativo y descarga fría. |
| CUDA | Runtimes opcionales con versiones y hashes fijados, detección de bibliotecas y dispositivo, retorno a CPU ante fallo de carga o inferencia. | Inferencia en NVIDIA con controlador compatible, instalación y recuperación en ambos sistemas. |
| OpenVINO | Selección automática solo cuando está listo; prueba inicial, fallback a CPU, restauración del runtime en caso de fallo. | GPU Intel real, instalación del runtime y modelo, memoria y velocidad. |
| Vulkan | Motor opcional explícito; protocolo 2, prueba de arranque e inferencia, cierre y fallback. | GPU Intel y AMD, controladores Windows y Linux, grabaciones largas. |
| Preparación | El selector informa del backend que se está preparando y del realmente activo; una caída de CUDA no debe dejar su error visible cuando OpenVINO ya está listo. | Comprobación visual con aceleradores reales. |

La cobertura automatizada usa simulaciones de hardware y de red; no certifica el rendimiento ni la disponibilidad de aceleradores. La CI tiene pruebas de Whisper empaquetado en CPU, tanto con descarga inicial como sin conexión; hay que volver a ejecutarlas con el nuevo commit. Los cambios de distribución requieren aprobación según el feedback de la PR.

## Licencias y evidencias

No se ha encontrado un archivo de licencia general en la copia reconstruida. El mantenedor y los titulares de derechos deben decidir y documentar la licencia del código propio; este parche no elige ni concede una licencia.

Los artefactos de CI incluirán `build-license-evidence.zip`, generado con los paquetes instalados en el entorno de compilación. Contiene `inventory.json`, declaraciones de licencia, avisos localizados en los metadatos de las distribuciones y hashes de dichos avisos. Los metadatos ausentes o incompletos no se interpretan como una licencia concedida. Los paquetes instalados pueden no estar redistribuidos; también puede haber bibliotecas nativas no representadas en sus metadatos. Este ZIP es evidencia de revisión, no un SBOM de los ejecutables ni un aviso legal completo para el usuario final.

| Componente | Evidencia actual y tarea pendiente |
|---|---|
| PySide6 Essentials, Shiboken y Qt | Qt for Python ofrece LGPLv3/GPLv3 o licencia comercial. Revisar los módulos y plugins efectivamente incluidos y sus respectivas licencias; documentar la modalidad elegida, avisos, código fuente correspondiente y posibilidad de sustitución de bibliotecas según los términos aplicables. No dar por cumplidas estas obligaciones por usar PyInstaller. |
| Fuentes Bricolage Grotesque, Figtree y JetBrains Mono | Los tres textos OFL están en `agente/fonts/`; comprobar que se conservan dentro del instalador y AppImage. |
| whisper.cpp / ggml | CMake fija un commit y su SHA-256; CI copia el LICENSE de whisper.cpp. Revisar avisos adicionales y bibliotecas vinculadas del worker. |
| Python, Faster Whisper, CTranslate2, PyAV, ONNX Runtime, NumPy, PortAudio, bibliotecas y herramientas de empaquetado | Contrastar inventario y avisos con el contenido de cada binario. Revisar también FFmpeg y sus opciones de compilación cuando esté incluido en las ruedas utilizadas. |
| CUDA, OpenVINO y modelos | Descargas opcionales posteriores a la instalación. Revisar sus términos, licencias y avisos para las versiones exactas; verificar que la descarga y extracción conservan los avisos exigidos. No confundirlos con dependencias incluidas de serie. |
| Iconos y logotipos | Verificar procedencia, atribuciones y condiciones de uso de marca. |

Referencias oficiales de Qt: [Qt for Python](https://doc.qt.io/qtforpython-6/), [licencias de Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) y [obligaciones GPL/LGPL](https://www.qt.io/development/open-source-lgpl-obligations). La elección de licencia y la conformidad legal deben revisarse antes de distribuir.

## Lista de cierre

1. Ejecutar `python tools/run_tests.py` en Windows y comprobar los cambios locales; revisar `git status --short`, `git diff --check` y los cambios frente a `main` con el historial real, sin incluir configuraciones ni datos de usuario. Resolver posibles conflictos sin perder trabajo local.
2. Acordar con el mantenedor la organización de la PR, la sustitución del asistente, el workflow y el instalador. No publicar una release ni crear una etiqueta sin aprobación.
3. Subir los cambios autorizados, comprobar CI de Windows y Linux, revisar los logs y obtener los artefactos de prueba de esa misma ejecución. Revisar el ZIP de evidencias de licencias de cada plataforma.
4. Inspeccionar los archivos reales, bibliotecas nativas, avisos y dependencias; revisar vulnerabilidades y resolver obligaciones de licencia antes de distribución pública.
5. Investigar la detección antivirus del instalador anterior siguiendo [la guía de seguridad](SEGURIDAD_DISTRIBUCION.md), sin desactivar protecciones. Verificar manifiestos, firmas y procedencia. No declarar un falso positivo sin evidencia.
6. Probar actualización y desinstalación en un entorno aislado con datos ficticios; realizar las pruebas de aceleración pendientes cuando haya hardware disponible. Revisar que los datos y las preferencias existentes se conservan.
7. Responder a los comentarios de la PR y solicitar revisión. La vista única de Estadísticas es una alternativa a la doble vista pedida inicialmente; requiere valoración del mantenedor.
