# Revisión técnica de distribución

[← Estudio](../README.md) · [Arquitectura](ARQUITECTURA.md) · [Seguridad](SEGURIDAD_DISTRIBUCION.md)

## Alcance y referencias

La [PR #41](https://github.com/ganxxhy/class-transcripter/pull/41) es la revisión histórica de la interfaz nativa. Este documento conserva sus comprobaciones técnicas y las adapta a la arquitectura actual de desarrollo, no constituye una certificación de los nuevos binarios. La refactorización del [issue #43](https://github.com/ganxxhy/class-transcripter/issues/43) utiliza `src/estudio/` y `packaging/` como ubicaciones canónicas. Los instaladores reales de esta rama requieren validación en CI antes de publicar.

## Versionado y comprobación de compilación

La próxima versión estable prevista es **1.5.0** (todavía no publicada). `src/estudio/version.py` declara `1.5.0.dev0` en el código fuente, con sintaxis canónica PEP 440. Las compilaciones de prueba de CI derivan `1.5.0.dev<N>` de esa versión y del número de ejecución. Las etiquetas estables `vX.Y.Z` conservan exactamente `X.Y.Z`. Las fases alfa (`aN`), beta (`bN`) y candidata (`rcN`) se reconocen como no estables; este workflow no las publica.

El instalador de Windows conserva la versión completa en `AppVersion`, el nombre del archivo y los metadatos de texto, y usa `X.Y.Z.0` en el recurso binario de versión (cuatro componentes numéricos de 16 bits). No se emplea ese recurso para ordenar compilaciones de desarrollo. AppImage conserva el nombre con la versión completa. CI compara la versión instalada, la de ejecución y la esperada. Las compilaciones no estables (incluidas las antiguas `0.0.N`) no consultan ni instalan actualizaciones del canal estable, ni registran sus novedades como vistas. En Ajustes se identifica la compilación.

Tras publicar una versión, el mantenedor debe actualizar el objetivo `X.Y.Z.dev0` para el siguiente ciclo, sin cambiar las etiquetas históricas.

La landing conserva el manifiesto `docs/downloads.json` de descargas estables y lo contrasta con la API de Releases, con un respaldo directo del manifiesto de `main` si falla la API. El workflow independiente actualiza el manifiesto tras publicaciones y periódicamente. No se generan releases desde una PR sin etiqueta.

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

No se ha encontrado un archivo de licencia general en la copia reconstruida. El mantenedor y los titulares de derechos deben decidir y documentar la licencia del código propio; esta documentación no elige ni concede una licencia.

Los artefactos de CI incluyen `build-license-evidence.zip`, generado con los paquetes instalados en el entorno de compilación. Contiene `inventory.json`, declaraciones de licencia, avisos localizados en los metadatos de las distribuciones y hashes de dichos avisos. Los metadatos ausentes o incompletos no se interpretan como una licencia concedida. Los paquetes instalados pueden no estar redistribuidos; también puede haber bibliotecas nativas no representadas en sus metadatos. Este ZIP es evidencia de revisión, no un SBOM de los ejecutables ni un aviso legal completo para el usuario final.

| Componente | Evidencia actual y tarea pendiente |
|---|---|
| PySide6 Essentials, Shiboken y Qt | Qt for Python ofrece LGPLv3/GPLv3 o licencia comercial. Revisar los módulos y plugins efectivamente incluidos y sus respectivas licencias; documentar la modalidad elegida, avisos, código fuente correspondiente y posibilidad de sustitución de bibliotecas según los términos aplicables. No dar por cumplidas estas obligaciones por usar PyInstaller. |
| Fuentes Bricolage Grotesque, Figtree y JetBrains Mono | Los tres textos OFL están en `src/estudio/fonts/`; comprobar que se conservan dentro del instalador y AppImage. |
| whisper.cpp / ggml | CMake fija un commit y su SHA-256; CI copia el LICENSE de whisper.cpp. Revisar avisos adicionales y bibliotecas vinculadas del worker. |
| Python, Faster Whisper, CTranslate2, PyAV, ONNX Runtime, NumPy, PortAudio, bibliotecas y herramientas de empaquetado | Contrastar inventario y avisos con el contenido de cada binario. Revisar también FFmpeg y sus opciones de compilación cuando esté incluido en las ruedas utilizadas. |
| CUDA, OpenVINO y modelos | Descargas opcionales posteriores a la instalación. Revisar sus términos, licencias y avisos para las versiones exactas; verificar que la descarga y extracción conservan los avisos exigidos. No confundirlos con dependencias incluidas de serie. |
| Iconos y logotipos | Verificar procedencia, atribuciones y condiciones de uso de marca. |

Referencias oficiales de Qt: [Qt for Python](https://doc.qt.io/qtforpython-6/), [licencias de Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) y [obligaciones GPL/LGPL](https://www.qt.io/development/open-source-lgpl-obligations). La elección de licencia y la conformidad legal deben revisarse antes de distribuir.

## Lista de cierre

1. Ejecutar `python tools/run_tests.py` en Windows y comprobar los cambios locales; revisar `git status --short`, `git diff --check` y los cambios frente a `main` con el historial real, sin incluir configuraciones ni datos de usuario. Resolver posibles conflictos sin perder trabajo local.
2. Acordar con el mantenedor la revisión de la refactorización, el workflow y el instalador. No publicar una release ni crear una etiqueta sin aprobación.
3. Subir los cambios autorizados, comprobar CI de Windows y Linux, revisar los logs y obtener los artefactos de prueba de esa misma ejecución. Revisar el ZIP de evidencias de licencias de cada plataforma.
4. Inspeccionar los archivos reales, bibliotecas nativas, avisos y dependencias; revisar vulnerabilidades y resolver obligaciones de licencia antes de distribución pública.
5. Investigar la detección antivirus del instalador anterior siguiendo [la guía de seguridad](SEGURIDAD_DISTRIBUCION.md), sin desactivar protecciones. Verificar manifiestos, firmas y procedencia. No declarar un falso positivo sin evidencia.
6. Probar actualización y desinstalación en un entorno aislado con datos ficticios; realizar las pruebas de aceleración pendientes cuando haya hardware disponible. Revisar que los datos y las preferencias existentes se conservan.
7. Responder a los comentarios de la PR y solicitar revisión.
