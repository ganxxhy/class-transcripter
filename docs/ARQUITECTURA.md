# Arquitectura modular de Estudio

Estado de referencia: interfaz Qt nativa, paquete `src/estudio/` y separación incremental de servicios de grabación y reglas académicas, conforme al [issue #43](https://github.com/ganxxhy/class-transcripter/issues/43). Este documento distingue los módulos actuales del objetivo de la refactorización.

## Arquitectura actual

| Área | Ubicación actual | Responsabilidad |
| --- | --- | --- |
| Dominio | `src/estudio/domain/` | Registros tipados y contratos `AudioInput`, `ITranscriber`, `IAIProvider`, `IClassRepository`. |
| Aplicación | `src/estudio/application/` | Casos de uso de clases, generación de resúmenes y motor de grabación con dependencias inyectadas. |
| Infraestructura | `src/estudio/infrastructure/` | Captura de audio, transcripción, proveedores de IA, almacenamiento, descargas y motores de aceleración. |
| Configuración | `src/estudio/config/` | Adaptador de ajustes y resolución de rutas de datos; pertenece a infraestructura. |
| Compatibilidad | `src/estudio/nucleo/` | Fachadas históricas; configuración, horario y formato de resumen delegan en módulos canónicos. |
| Escritorio | `src/estudio/presentation/desktop/` | Qt Quick/QML, controladores, modelos de presentación, configurador, cielo, bandeja y ejecución de la ventana. |
| Servicio de sesión | `src/estudio/application/recording_service.py` | Ciclo de vida de grabación, resúmenes, estado de sesión y coordinación del mantenimiento mediante contratos inyectados. |
| Composición | `src/estudio/app.py`, `src/estudio/bootstrap.py`, `src/estudio/presentation/desktop/launch.py` | Preparación del entorno, selección de modo de ejecución, construcción de servicios y arranque. |
| Integraciones | `src/estudio/integrations/mcp/`, `hub/` | Protocolo MCP, registro opcional y artefacto externo «Mis clases». |
| Distribución | `packaging/`, `.github/workflows/compilar.yml` | Instalador Windows, AppImage, trabajadores nativos, pruebas de paquetes, manifiestos y publicaciones. |

### Persistencia y ejecución

- `bootstrap.build_repository()` abre SQLite mediante `infrastructure.storage.storage_activation.ensure_sqlite()` y `SQLiteClassRepository`. La activación migra los datos JSON históricos; el almacén JSON mantiene funciones de compatibilidad y bloquea escrituras cuando SQLite está activo. No es el almacén principal de la aplicación actual.
- `config.json` mantiene las claves persistidas existentes. `--data-dir` se procesa antes de importar la configuración. Los perfiles explícitos aíslan los datos, el puntero y la caché privada de modelos; no deben registrar automáticamente el arranque normal ni modificar registros MCP externos.
- En Windows empaquetado se conserva `Documentos\AgenteClases`; en Linux empaquetado se conservan las ubicaciones XDG. En desarrollo sin ruta explícita se utiliza actualmente `agente/`. La migración del código deberá separar la raíz del código, los recursos y los datos sin cambiar accidentalmente las ubicaciones existentes.
- La captura y la transcripción se ejecutan fuera del hilo de UI. El adaptador de audio, el motor de transcripción y el repositorio son dependencias del motor. El final de captura pertenece a la captura; los trabajos de resumen reclaman su estado de forma atómica cuando usan el repositorio SQLite.
- Los proveedores locales o remotos se seleccionan por configuración. El contrato de resúmenes, las herramientas MCP y los nombres persistidos se mantienen. El adaptador de cuenta ChatGPT permanece en `infrastructure/providers/chatgpt.py`; los detalles están en [CHATGPT.md](CHATGPT.md).
- La UI local es Qt Quick/QML nativa. El artefacto HTML de Claude sigue separado; no se reintroducen Tkinter ni pywebview.
- Los paquetes de Windows y Linux incluyen recursos Qt, los trabajadores opcionales, manifiestos de compilación y pruebas de arranque. Los mecanismos de actualización, inicio de sesión, instancia única y desinstalación forman parte de los contratos de distribución. Véanse [REVISION_DISTRIBUCION.md](REVISION_DISTRIBUCION.md) y [SEGURIDAD_DISTRIBUCION.md](SEGURIDAD_DISTRIBUCION.md).

## Arquitectura objetivo

Se propone un paquete Python canónico `src/estudio/`, con imports inequívocos y puntos de entrada definidos, sin crear una segunda implementación de Estudio.

```text
src/estudio/
    domain/             # Modelos, reglas y contratos independientes
    application/        # Casos de uso y coordinación
    infrastructure/     # Adaptadores concretos
    presentation/
        desktop/        # Qt, QML, recursos y modelos de presentación
    integrations/
        mcp/            # Adaptador de protocolo y registro
    config/             # Configuración, rutas y persistencia de ajustes
    bootstrap.py        # Composición de dependencias
    __main__.py         # Entrada del paquete
hub/                    # Artefacto externo
website/                # Web pública (requiere migración de Pages)
packaging/              # Windows, Linux, código nativo y recursos comunes
tests/                  # Unitarias, integración y end-to-end
docs/                  # Documentación técnica y de usuario
```

La división en subpaquetes se realizará cuando existan responsabilidades suficientes. No se introducirán directorios vacíos ni abstracciones sin consumidores. Los servicios de documentos, apuntes acumulativos y colaboración no forman parte de esta refactorización.

### Dirección de dependencias

```mermaid
flowchart TD
  B[Composition root] --> P[Presentation]
  B --> I[Integrations]
  B --> A[Application]
  B --> F[Infrastructure]
  P --> A
  I --> A
  A --> D[Domain]
  F --> D
```

El dominio no depende de la UI, infraestructura ni composición. La aplicación utiliza modelos y contratos del dominio, no adaptadores concretos. Los adaptadores implementan los contratos y la composición conecta las implementaciones. Los controladores traducen eventos y modelos de presentación, no duplican lógica de negocio. Los helpers compartidos deben ser independientes de las capas externas; no se convertirán en un cajón de sastre.

### Deuda arquitectónica y controles

`python tools/check_architecture.py` analiza imports locales mediante AST, incluidos imports dentro de funciones y relativos, sin cargar módulos de Estudio. La referencia inicial contiene **78 módulos, 196 relaciones únicas, 19 excepciones explícitas de dependencias y dos grupos de ciclos estáticos**.

| Deuda | Relaciones | Destino de la corrección |
| --- | ---: | --- |
| Servicio de grabación → composición, Qt, infraestructura y fachadas | 11 → 0 | Resuelto: contratos inyectados, política y mapeo en aplicación, captura medida y mantenimiento en infraestructura. |
| Infraestructura → configuración/formato heredados | 4 → 0 | Resuelto: contrato de resumen y adaptador de configuración canónicos. |
| Actualización → Qt y configuración heredada | 3 → 0 | Resuelto: configuración canónica y presentación inyectada. |
| Lanzador Linux → registro de sesión en Qt | 1 → 0 | Resuelto: adaptador de sistema operativo independiente. |

Los dos grupos de ciclos originales están resueltos; el diálogo de actualización se inyecta desde la composición. El ciclo entre `infrastructure.transcription.models.model_download` e `infrastructure.transcription.models.model_storage` se ha resuelto extrayendo la propiedad y resolución de caché a `infrastructure/transcription/models/model_cache.py`. El análisis incluye imports diferidos y no implica que exista un fallo de inicialización en ejecución. Se registran como grupos exactos: un grupo nuevo o una excepción de ciclo ya resuelta hacen fallar el control.

Las excepciones de `tools/check_architecture.py` se limitan a pares de módulos concretos y deben desaparecer cuando se resuelva su deuda. Una nueva dependencia prohibida, una excepción obsoleta o un módulo de primer nivel no clasificado hacen fallar el control. No se aceptará un aumento de excepciones para ocultar regresiones. Además, el dominio queda limitado a la biblioteca estándar y la aplicación a la biblioteca estándar y NumPy (utilizado por el motor de grabación); los SDK de infraestructura y Qt no se importan directamente desde estas capas. Las capas de presentación e integración todavía tienen accesos directos a adaptadores que se revisarán durante sus respectivas migraciones.

**Límites:** el control estático no cubre imports dinámicos por cadenas, dependencias externas transitivas, referencias QML ni dependencias mediante estado global; no sustituye pruebas de ejecución. El analizador reconoce el espacio de nombres `estudio` y rechaza imports locales absolutos sin calificar.

## Migración incremental

| Intervención | Alcance |
| --- | --- |
| 25 | Inventario, reglas de dependencias y descubrimiento de tests común para local y CI. |
| 26 | Paquete Python, `pyproject.toml`, metadatos/dependencias, puntos de entrada y separación de rutas. |
| 27 | Sesión de grabación: desacoplar adaptadores, política de resúmenes y lectura de transcripción. |
| 27a | Completar el desacoplamiento de horario, contratos de resúmenes y lógica académica existente. |
| 28 | Configuración canónica y separación de propiedad de caché de modelos de su descarga y mantenimiento. |
| 28a | Separación de actualización, caché de instaladores y registro de inicio de sesión. |
| 28b | Organización de adaptadores en subpaquetes de infraestructura y validación de imports canónicos. |
| 29 | Presentación Python: responsabilidades de controladores y modelos de presentación. |
| 30 | Presentación QML: vistas y componentes sin cambiar el diseño validado. |
| 31 | Integraciones MCP, empaquetado y componentes nativos. |
| 32 | Organización de pruebas, documentación y web; validar publicación de Pages. |
| 33 | Auditoría final, pruebas de instalación, actualizaciones y PR. |

La numeración es orientativa; cada intervención deberá dejar una aplicación ejecutable y pruebas coherentes. Al mover módulos se actualizarán en el mismo cambio imports, rutas, recursos, tests, scripts de instalación y workflows que dependan de ellos. `pyproject.toml` define las dependencias y los metadatos del paquete; `agente/requirements.txt` es una entrada de compatibilidad para instalar desde la raíz.

### Contratos de compatibilidad

- No cambiar claves persistidas, identificadores de clases, esquema SQLite, rutas de datos o nombres MCP sin una migración explícita y probada.
- Preservar la ejecución de los comandos actuales, el aislamiento de `--data-dir`, el formato de actualización y la versión inyectada por CI. Mantener compatibilidad donde exista un consumidor real.
- Mantener la apariencia, el scroll, las animaciones, el cielo y las operaciones de grabación/resumen existentes. No mezclar cambios funcionales con movimientos de código.
- No ejecutar migraciones destructivas de datos. Probar perfiles existentes y configuraciones de primer uso de forma separada.
- Adoptar inglés para nuevos nombres, código, comentarios técnicos y tests según [AGENTS.md](../AGENTS.md); mantener las traducciones de usuario y contratos existentes.

## Validación de desarrollo

Desde la raíz, con Python y las dependencias del proyecto instaladas:

```sh
python tools/check_architecture.py
python tools/run_tests.py --list
python tools/run_tests.py
```

El mismo ejecutor se usa en los tres trabajos de CI de tests: Linux en `main`, Windows y Linux en compilación. Descubre recursivamente `test_*.py`, conserva un proceso independiente por script, excluye `fixtures` y omite `test_linux.py` en plataformas no Linux. Una colección vacía o cualquier fallo devuelve un código distinto de cero. Las suites visuales se incluyen automáticamente; se conserva la comprobación previa de importación Qt en CI. Los tests específicos de instaladores y artefactos empaquetados permanecen como pasos independientes.

Para validación manual ejecutar `python agente/app.py --data-dir <ruta-temporal>` con un perfil aislado. Cerrar la instancia antes de limpiar los datos privados de pruebas. No borrar cachés globales ni perfiles de usuario. Para la integración final se exige CI de Windows/Linux y comprobación real del instalador, actualizaciones y recursos empaquetados; las pruebas estáticas no son suficientes.

## Paquete Python y arranque

El código vive en `src/estudio/` y los imports internos utilizan el espacio de nombres `estudio`. Desde la raíz, instalar en el entorno de desarrollo con `python -m pip install -e .`. Arrancar mediante `python -m estudio` o `estudio`; los scripts `agente/app.py` y `agente/mcp_servidor.py` permanecen como lanzadores de compatibilidad para desarrollo; PyInstaller utiliza `packaging/entrypoints/`. No hay una segunda copia de la implementación.

En una copia de desarrollo, las rutas de configuración y datos por defecto siguen siendo `agente/config.json` y `agente/datos/`. Una instalación del paquete fuera del repositorio utiliza las rutas estándar de usuario (Documentos/AgenteClases en Windows, XDG en Linux), nunca el directorio de instalación del paquete. `--data-dir` y `AGENTE_CLASES_DATOS` conservan prioridad. Los recursos Qt, fuentes y plantilla de configuración se distribuyen dentro del paquete. Las opciones de CLI, el protocolo MCP y los formatos de almacenamiento no cambian.

Para reconstruir una release histórica anterior a esta migración, utilizar el workflow de su propia referencia (por ejemplo, `gh workflow run compilar.yml --ref v1.4.0 -f release_tag=v1.4.0`), no el workflow nuevo contra una estructura antigua.


## Sesión de grabación desacoplada

`bootstrap.build_recording_service()` construye el caso de uso `application.recording_service.RecordingService`. El servicio recibe el repositorio, la factoría del motor, lectura y escritura de configuración, generación de resúmenes, enumeración de micrófonos, mantenimiento de hardware y escritura del registro. La UI consume el servicio; el servicio no importa Qt, infraestructura ni composición. La factoría del motor conserva el adaptador de audio estándar para sus demás consumidores e inyecta el medidor rápido en la sesión de escritorio.

- `application/summary_policy.py` conserva la preferencia de resúmenes automáticos y recupera las clases y trabajos interrumpidos mediante `RecoveryRepository`. SQLite expone el mismo bloqueo por clase que usa el trabajo de resumen; no cambia el esquema ni la ruta de los bloqueos.
- `application/transcripts.py` comparte el modelo de lectura de segmentos entre la sesión y la presentación, conservando el formato de tiempos y texto.
- `infrastructure/audio/meter.py` contiene el adaptador PortAudio de captura medida; mantiene los tamaños de bloque y el fallback. `infrastructure/system/hardware_maintenance.py` agrupa operaciones concretas de GPU; el caso de uso conserva confirmación, exclusión mutua, restricciones y progreso.
- `infrastructure/storage/recording_files.py` escribe las líneas de registro ya formateadas. No se modifican formatos, preferencias, recursos QML ni rutas de datos.

El desacoplamiento de la sesión redujo las excepciones de 19 a 8 sin alterar los dos grupos de ciclos originales. La separación académica posterior elimina una excepción adicional.

## Reglas académicas y generación de resúmenes

- `domain/academics.py` contiene identidad de asignaturas, normalización, validación de horarios, edición y restricciones de borrado. Los controladores y el configurador consumen estas reglas directamente, conservando las claves persistidas, los mensajes en español y las preferencias existentes.
- `domain/scheduling.py` calcula las franjas efectivas de grabación; conserva márgenes, descansos y límites temporales. `application/academics.py` coordina la importación JSON sobre una copia de la configuración, valida todas las franjas y solo aplica el resultado completo si no hay errores. Se preservan identificadores históricos y la importación idempotente.
- `domain/summary.py` define el esquema y la validación existente; `infrastructure/providers/summary_format.py` contiene las instrucciones y el análisis tolerante de respuestas JSON. Los proveedores reciben la configuración explícitamente y ya no dependen de `nucleo.formato_resumen`. No cambian el esquema ni las instrucciones enviadas.
- `application/summaries.py` contiene la coordinación de trabajos, errores, reintentos y ejecución en segundo plano. `bootstrap.build_summary_service()` inyecta configuración y proveedor; el motor y la sesión utilizan sus operaciones canónicas. Las fachadas de compatibilidad delegan en la misma implementación, sin duplicar reglas.

Quedan siete excepciones explícitas y dos grupos de ciclos. Los modelos de presentación de estadísticas, tareas y documentos permanecen en Qt hasta la intervención correspondiente; la gestión de configuración y las rutas se resolverán en infraestructura. No se añaden funcionalidades académicas ni se modifica el almacenamiento.

### Configuración y caché de modelos

`config/settings.py` es el adaptador canónico de persistencia y rutas, clasificado como infraestructura. `nucleo.config` es únicamente un alias del mismo módulo, sin estado ni bloqueos duplicados. Se conservan las rutas, claves, valores predeterminados y escritura atómica existentes. La ubicación histórica de desarrollo sigue siendo `agente/` hasta su migración explícita.

`infrastructure/transcription/models/model_cache.py` resuelve la caché privada y verifica su identificador de propietario. Tanto la descarga como el mantenimiento reutilizan este módulo; la descarga no importa el mantenimiento. Se mantienen los nombres de caché, marcadores de propiedad y restricciones de borrado.

### Actualizaciones e integración con el sistema

`infrastructure/system/update_cache.py` contiene la preparación, verificación y limpieza de instaladores. `infrastructure/system/updates.py` ya no importa presentación: las operaciones de aviso y novedades reciben explícitamente la función de diálogo desde `app.py`. Se conservan el manifiesto, el checksum, los bloqueos, la confirmación del usuario, el fallback al navegador y el relanzamiento. No se altera el diálogo Qt ni el mecanismo de instalación.

`infrastructure/system/login_registration.py` contiene el registro de inicio de sesión de Windows/Linux y la limpieza exclusiva de registros de pruebas. Los lanzadores Linux, la composición y las operaciones de mantenimiento consumen ese adaptador directamente; `presentation.desktop.desktop_integration` reexporta sus funciones para mantener los comandos de desarrollo existentes. Se conservan los nombres de registros, comandos y reglas de aislamiento.

El analizador estático ya no registra excepciones de dependencia ni grupos de ciclos conocidos. Las reglas de análisis siguen siendo las mismas; este resultado no implica que todo acoplamiento dinámico esté descartado ni sustituye las comprobaciones de empaquetado. La organización física de adaptadores y la retirada de fachadas restantes siguen pendientes.

## Organización de infraestructura (28b)

La infraestructura se divide en paquetes sin inicialización anticipada ni exportaciones duplicadas:

- `audio/`: captura y medidor.
- `storage/`: repositorios, migración, bloqueos y archivos de grabación.
- `providers/`: adaptadores de IA, cuentas ChatGPT y formato de respuestas.
- `downloads/`: descarga verificada.
- `system/`: actualizaciones, integración Linux, registro de sesión, diagnóstico de hardware y desinstalación.
- `transcription/`: selección de motor, `models/` para gestión común de caché, y `whisper/`, `openvino/`, `vulkan/` para adaptadores concretos.

Los imports internos y las referencias de PyInstaller utilizan las rutas canónicas. El analizador también rechaza módulos absolutos `estudio.*` inexistentes; no se considera suficiente resolver un prefijo de paquete. No se alteran los formatos de almacenamiento ni las rutas de recursos y datos. Las fachadas de `nucleo/` y los lanzadores de desarrollo existentes permanecen hasta su migración explícita.

Para limpiar registros de inicio de perfiles de pruebas, utilizar `python -c "from estudio.infrastructure.system.login_registration import cleanup_test_startups; print(cleanup_test_startups())"`.


## Presentación de escritorio: espacio de nombres y modelos

La implementación de escritorio reside en `src/estudio/presentation/desktop/`.
La raíz de composición `launch.py` obtiene las fuentes desde `estudio.paths.PACKAGE_ROOT`
y los recursos QML desde su propio directorio, tanto en el código fuente como en los
paquetes congelados. Los ocho archivos QML, sus iconos y sus imágenes se trasladan
sin alterar su contenido. `pyproject.toml` y los dos empaquetados PyInstaller apuntan
a la misma ubicación canónica.

Los modelos de presentación se agrupan en `presentation/desktop/models/`:

- `dashboard.py`: composición del modelo de inicio y biblioteca.
- `classes.py`: estado de grabación, transcripción y resumen.
- `tasks.py`: agrupación y clasificación temporal de tareas y exámenes.
- `statistics.py`: periodos, distribución y estadísticas de actividad.
- `documents.py`: lectura, renderizado seguro y exportación de documentos.
- `formatting.py`: formato de duraciones compartido.

Los modelos no importan Qt ni adaptadores de almacenamiento. Los controladores y
los tests consumen los módulos específicos, no una fachada `data.py`. La edición
académica y la transformación de segmentos siguen en dominio y aplicación.
El contrato de propiedades, señales y slots del controlador permanece intacto;
su división y la modularización de QML se realizan en intervenciones posteriores.

### Controlador Qt y operaciones especializadas (29a)

`presentation/desktop/controller.py` sigue siendo el único `QObject` de esta
frontera con QML. Conserva las señales, los decoradores `Property` y `Slot`,
la firma de inicialización, la propiedad del estado, los temporizadores y los
trabajadores serializados. Las operaciones se extraen a `controllers/`:

- `snapshots.py`: captura del estado y proyección de ajustes y detalle.
- `preferences.py`: preferencias de apariencia, perfil, grabación y proveedor.
- `academics.py`: edición e importación de asignaturas y horario.
- `recording.py`: grabación, preparación y micrófonos.
- `library.py`: detalle de clases, tareas y trabajos de resumen.
- `documents.py`: exportación, portapapeles y diagnóstico.
- `maintenance.py`: almacenamiento de modelos y aceleradores.
- `integrations.py`: cuentas, MCP y actualizaciones.

Los slots conservan sus firmas y delegan explícitamente al módulo correspondiente.
Los módulos reciben el controlador como contexto de presentación y no crean
otro `QObject`, no importan la clase del controlador ni duplican su estado.
Las operaciones siguen usando las mismas colas, restricciones y señales; los
modelos de presentación y las reglas académicas siguen en sus capas respectivas.
Esta división organiza la implementación, no constituye una nueva capa de
aplicación ni elimina todas las dependencias dinámicas del estado de la UI.
No se alteran los recursos QML. La siguiente intervención modularizará esos
recursos conservando la frontera registrada por Qt.

### Componentes QML compartidos (fase 30)

Los controles visuales comunes a `Main.qml` y `Setup.qml` residen en
`presentation/desktop/controls/`. Cada control recibe explícitamente `themeWindow`
para mantener los bindings dinámicos de la ventana que lo utiliza; `Head` recibe
además `headingFont`. Las declaraciones inline de ambos puntos de entrada son
adaptadores finos que inyectan ese contexto, sin duplicar la implementación.
`Section` compone los controles compartidos y `JCombo` reutiliza `Chevron.qml`.
El conjunto se incluye en el wheel y en los empaquetados Windows y Linux.
Las páginas, los diálogos y los controles con diferencias entre ventanas se
mantienen en sus lugares originales hasta intervenciones posteriores.

### Vistas y componentes del escritorio (fase 30a)

`presentation/desktop/widgets/` contiene los diez componentes de escritorio
extraídos de `Main.qml`. Los adaptadores inline de la ventana conservan su
contrato previo y proporcionan explícitamente el contexto de tema, fuentes y
backend cuando corresponde. Los recursos de sombra conservan su ubicación
física; el componente resuelve la nueva ruta relativa.

`presentation/desktop/pages/` contiene las vistas de carga inicial, tareas y
exámenes, estadísticas y registro. El `Loader` de `Main.qml` conserva sus
identificadores de componentes y su política de navegación. Las vistas reciben
`windowContext` y, cuando necesitan ejecutar operaciones, `pageBackend`. La
vista de registro emite `reportRequested` con el borrador validado y la ventana
principal conserva la propiedad del diálogo de revisión y publicación manual.
Los recursos nuevos se incluyen en el wheel y en los empaquetados Windows y
Linux. Las vistas más acopladas (inicio, grabación, biblioteca, horario y
ajustes) y los diálogos restantes se mantienen temporalmente en `Main.qml`
para extraerlos y validarlos en una intervención separada.


### Vistas académicas y de grabación (fase 30a2)

Las páginas `HomePage`, `RecordingPage`, `LibraryPage` y `SchedulePage`
se extraen a `presentation/desktop/pages/`. Los seis componentes asociados
(`AutoSummaryControl`, `ScheduleRow`, `ClassRow`, `JTab`, `DayArc`, `Wave`)
se trasladan a `widgets/`. Reciben explícitamente el contexto de la ventana,
las fuentes y el backend que necesitan. Las páginas no acceden directamente
a los identificadores de los diálogos de `Main.qml`: solicitan operaciones
semánticas de navegación, edición y confirmación a la ventana. Se conservan
los diálogos, las comprobaciones y la propiedad del estado de navegación.
El calendario, la biblioteca, la transcripción en directo y el arco horario
mantienen sus bindings y estados locales.

### Ajustes y confirmaciones del escritorio (fase 30a3)

`pages/SettingsPage.qml` conserva el estado local de los campos, los indicadores
de cambios pendientes, la navegación por secciones y la previsualización del
cielo. Recibe explícitamente el contexto visual, el backend, las fuentes y el
contenedor de desplazamiento de la ventana.

Los ocho componentes nuevos de `widgets/` centralizan los controles de ajustes,
la identidad visual del perfil y las superficies de diálogo (`JDialog`,
`PermissionDialog`, `ConfirmationDialog`). Las quince confirmaciones de texto
migradas mantienen sus títulos, botones y acciones al aceptar. Las instancias
de los diálogos y sus callbacks siguen siendo responsabilidad de `Main.qml`;
la página de ajustes solicita dieciséis acciones explícitas a la ventana. La
consulta de almacenamiento conserva su ciclo de carga y cancelación, y las
operaciones sensibles conservan la confirmación previa. No se modifica la
persistencia ni el comportamiento de los servicios Python.

### Pasos del configurador inicial (fase 30b)

Los nueve pasos de `Setup.qml` residen en `setup_pages/`; los diez controles
específicos del asistente, en `setup_widgets/`. Los pasos reciben explícitamente
`windowContext`, `setupBackend` y las fuentes. Se mantienen los controles comunes
en `controls/` y las diferencias visuales del asistente (incluida la opacidad de
sus sombras). El `Loader` conserva el orden, la política de carga y el reinicio
del desplazamiento. La vista de apariencia conserva los alias de las vistas
previas de tarjeta y meteorología que utiliza la ventana.

La ventana sigue siendo propietaria de los diálogos de edición académica,
importación, salida, aceleración y ubicación. Los pasos solicitan su apertura;
la consulta de ubicación y la instalación de aceleradores siguen condicionadas
a la aceptación. No se modifican el borrador, la preparación de modelos ni el
controlador Python. Los nuevos recursos se incluyen en el wheel y en los
empaquetados Windows y Linux.

## Integraciones y distribución

El adaptador MCP vive en `integrations/mcp/server.py` y consume el caso de uso de clases construido por `bootstrap`. `registration.py` mantiene el registro opcional en Claude, sin cambiar el nombre `agente_clases`, los esquemas de las herramientas ni el consentimiento. Los puntos de entrada de PyInstaller en `packaging/entrypoints/` delegan en la aplicación o el servidor canónico. `packaging/common/` contiene la generación de imágenes, inventario de licencias y manifiestos; `packaging/windows/` contiene Inno Setup; `packaging/native/` agrupa el trabajador Vulkan y el lanzador Windows. Los nombres de binarios, rutas de instalación, recursos generados y artefactos publicados se conservan. Los lanzadores históricos y la ruta de datos de desarrollo se mantienen hasta la migración específica de esa estructura.
