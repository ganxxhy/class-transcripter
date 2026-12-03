# Cambios

Cada versión publicada en Releases toma sus notas de aquí (la sección `## X.Y.Z`). La app las enseña al avisar de una actualización y después de actualizar.

Si cambia el panel `hub/mis-clases.html`, sube su `VERSION_PANEL` y cuenta lo nuevo en una sección `### Panel`: los paneles con una versión más vieja avisan y lo enseñan.

## Sin publicar

### Web y distribución
- Los botones de descarga de la web oficial enlazan directamente con el instalador Windows o el AppImage publicados en la última release estable; muestran versión, tamaño y arquitectura. Si GitHub no devuelve información válida, se conserva la última referencia estable verificada o el enlace alternativo a Releases.
- Controles Jornada, tormentas diferenciadas y estado de meteorología actual en la demostración web.

### Arquitectura y documentación
- Versionado de desarrollo ligado al objetivo 1.5.0, coherente entre Python, CI y los instaladores; compilaciones no estables excluidas del actualizador estable.
- Paquete Python canónico, casos de uso desacoplados, infraestructura modular, vistas y controles Qt Quick reutilizables, integración MCP y distribución organizadas por responsabilidad.
- Documentación pública revisada y cielo de la web actualizado con efemérides aproximadas, fases lunares, halos y estrellas deterministas, manteniendo el diseño de la landing.

### Interfaz de escritorio
- Desvanecimiento progresivo de los bordes del contenido desplazable mediante una máscara de transparencia reutilizable, tanto en la aplicación como en el configurador inicial.
- Rediseño visual del sol y la luna, con mayor tamaño, halos luminosos, textura lunar y una proyección más amplia de sus trayectorias astronómicas.
- Refinamiento del cielo dinámico mediante estrellas de luminosidad variable, nubes con mayor profundidad e iluminación ambiental adaptada a las condiciones atmosféricas.
- Nuevas pruebas de integración, geometría y renderizado de los componentes visuales.

## 1.4.0

### Mantenimiento y distribución
- La validación de los archivos de Faster Whisper comprueba el tamaño del archivo abierto y tolera fallos transitorios de acceso durante la descarga mediante reintentos acotados, con diagnóstico del motivo y sin omitir las comprobaciones de integridad.
- El indicador de preparación sigue el motor activo al cambiar de CUDA a OpenVINO o CPU. Los artefactos de CI incorporan evidencia de licencias de los paquetes Python del entorno de compilación; no certifica el cumplimiento de los binarios.
- Las descargas verificadas se interrumpen si superan el tamaño esperado; la sustitución del runtime de OpenVINO restaura la versión anterior si falla y recupera copias interrumpidas al reintentar.
- El instalador Windows utiliza el cierre no forzado de aplicaciones de Inno Setup; la desinstalación conserva los datos por defecto y permite elegir la limpieza de datos estándar o únicamente de las descargas locales de Faster Whisper. Las rutas externas y credenciales compartidas quedan fuera de la limpieza automática.
- Inventario de versiones de dependencias en los artefactos de CI, verificación de manifiestos antes de subir y publicar binarios y prueba de desinstalación silenciosa de la aplicación empaquetada.
- Importación y copia de modelos Faster Whisper desde cachés compatibles, sin modificar el origen; inventario y retirada protegida de archivos conocidos de Vulkan y OpenVINO; limpieza conservadora de blobs huérfanos de la caché propia.
- Consulta del espacio de los datos y cachés desde Aplicación y limpieza de instaladores desde Actualizaciones, ambas en opciones avanzadas. El asistente explica la restricción de inicio automático en perfiles de prueba.
- Integración MCP con Claude Desktop opcional, sin registro automático durante la instalación ni el primer inicio; los registros existentes se conservan hasta que el usuario los retire. El proveedor de resúmenes es independiente de MCP.
- Las instancias con directorio de datos aislado no registran el inicio del sistema ni modifican la integración MCP. En las opciones avanzadas de Aplicación se pueden retirar entradas antiguas de inicio de pruebas.
- Gestión avanzada de modelos Faster Whisper (CPU/CUDA): caché propia, consulta del espacio, descarga, eliminación protegida, selección de ubicación y limpieza de descargas incompletas. No se elimina ni se importa automáticamente la caché global.
- Los artefactos de CI incluyen un manifiesto con tamaño, SHA-256, commit y ejecución de origen; las dependencias se comprueban con pip check. No sustituye una firma digital ni un análisis de seguridad.

### Aplicación de escritorio
- Preparación del modelo con puntos vectoriales fijos que cambian de intensidad durante la descarga, barra rectangular del color de acento y tres huecos deslizantes durante la carga indeterminada; respeta el movimiento reducido. Desplegables con fondo diferenciado en ambos temas y esquinas redondeadas solo en los extremos de la lista.
- Fundido cruzado entre la escena anterior y la paleta nueva al cambiar de tema claro u oscuro, sin velo gris intermedio; conserva la animación del cielo y deja la barra de estado fuera de la captura.
- Inicio mantiene alineadas las tarjetas de Tu jornada y la agenda durante el redimensionado; las acciones rápidas tienen fondos propios con mayor contraste y se distribuyen en dos columnas en ventanas estrechas.
- Corrección de la dependencia circular del tamaño de los iconos QML; marca de GitHub sólida, controles oscuros y opciones avanzadas claras más diferenciados, y carril de desplazamiento más visible sin aumentar su ancho.
- Paleta de interacción compartida entre temas y configurador: botones secundarios, desplegables, secciones avanzadas, estados de interacción y foco más distinguibles, con contraste de texto conservado. Iconos de GitHub más visibles, tarjetas de estadísticas alineadas e indicador de desplazamiento ligeramente más ancho.
- La transcripción en directo muestra todos los fragmentos guardados de la clase actual, con marcas de tiempo, lista virtualizada y seguimiento automático que se suspende al consultar fragmentos anteriores. Los fragmentos tardíos de una clase anterior no se mezclan con la actual.
- Herramienta de desarrollo `tools/seed_demo.py` para generar perfiles SQLite ficticios aislados, con horario, clases, transcripciones, resúmenes y pendientes. No sobrescribe datos existentes.
- Estadísticas reúne la evolución temporal en línea continua, el resumen semanal y mensual, la distribución por asignatura y conclusiones basadas en datos locales. Se recuerda el rango elegido. La barra inferior de estado es más compacta y conserva sus indicadores y acceso al registro.
- Tareas y Exámenes se organizan en tarjetas por asignatura, con filtros combinables de asignatura, estado y fecha, estados vacíos específicos y acceso a la clase de origen. Se conservan los avisos y elementos sin asignatura y las marcas de completado existentes.
- El filtro de asignaturas de Resúmenes se dedica únicamente a seleccionar contenidos; la gestión de asignaturas permanece en Mis clases. Ajuste de la rueda a 90 píxeles por paso convencional, conservando el desplazamiento de precisión.
- El detalle de clase separa el resumen, los puntos clave, conceptos, tareas y destacados en tarjetas adaptables, sin cambiar el formato de exportación ni la generación de apuntes. La rueda del ratón avanza una distancia más cómoda en las páginas principales y el asistente, conservando el desplazamiento de precisión. Los estados vacíos de las tarjetas de asignaturas y los recuentos descriptivos de Inicio y otros apartados usan textos naturales y singular/plural correcto, conservando las magnitudes numéricas de estadísticas y progreso.
- Selectores y secciones avanzadas con superficies rellenas sin borde permanente, manteniendo el foco de teclado y el contorno de los campos editables; márgenes de grabación en controles compactos y centrado vertical de la navegación lateral.
- Mis clases prioriza tarjetas de asignaturas, con estadísticas, próxima franja y pendientes; el historial reciente muestra hasta diez clases y permite consultar todas o buscar. Cada asignatura tiene su propio listado de clases, horario y pendientes.
- Sol y luna se posicionan directamente según la hora astronómica al abrir o redimensionar la ventana, sin animación de entrada desde fuera del cielo.
- El arco de Tu jornada conserva una proporción elíptica fija y un tamaño máximo; el conjunto del gráfico y la información se centra cuando sobra altura. Separador discreto entre ambas zonas.
- Inicio adaptable: Tu jornada amplía su gráfico según el espacio disponible, muestra el avance del horario y la siguiente franja, y pasa a una columna en ventanas estrechas; vistas previas acotadas con accesos a las listas completas.
- Corrección de la conexión del temporizador de activación IPC a través de una función Python y cancelación al desconectar el socket, para evitar advertencias de PySide6 al recuperar la instancia existente.
- Instancia única por directorio de datos: volver a abrir Estudio recupera la ventana existente, incluido el configurador inicial, sin reiniciar la grabación ni cambiar la sección actual. Los accesos directos conservan su destino y las pruebas con datos aislados siguen siendo independientes.
- Cielo compartido con sol, luna, estrellas y meteorología simulada sin conexión: nubes, lluvia, nieve, niebla y tormentas. Meteorología simulada reproducible por tramos de tres horas, con transiciones suaves y un fondo continuo. Los ajustes de opacidad, separación, meteorología y movimiento se agrupan en un desplegable de opciones avanzadas, cerrado por defecto en Ajustes y en el asistente. Los ejemplos meteorológicos también se pueden previsualizar en el fondo completo del asistente. La opción de meteorología real se muestra deshabilitada como futura ampliación.
- Interfaz nativa Qt Quick/QML unificada: Inicio, Clases, Horario, Grabaciones, Resúmenes, Tareas, Exámenes, Estadísticas, Ajustes y Registro. Conserva los datos y la integración MCP existente.
- Apariencia adaptada al cielo y al sistema, controles accesibles, barra de estado, bandeja dinámica y notificaciones configurables. El inicio de sesión no activa el micrófono por sí solo.
- Resúmenes automáticos opcionales, desactivados por defecto; confirmación de permiso antes de activar la escucha. No se envían clases pendientes al abrir la aplicación.
- Los instaladores Windows y Linux incluyen Qt, los recursos de diseño y pruebas gráficas del ejecutable empaquetado. Se retiran Tkinter y las ventanas web de escritorio; el artefacto externo de Claude continúa disponible.

### Web
- Cielo meteorológico integrado en la web oficial, con nubes vectoriales en movimiento, lluvia, nieve, estrellas nocturnas y selector de condiciones. Consulta Open-Meteo para la ciudad seleccionada o aproximada por zona horaria; conserva el cielo original si no hay datos. Adaptación a pantallas móviles y ajustes de visibilidad según la hora del día.
- Desplazamiento suave al navegar entre secciones, respetando la preferencia de movimiento reducido.
- Mejora del contraste del texto sobre el cielo dinámico durante el amanecer, el atardecer y la noche.

### Transcripción
- Los modelos públicos de Whisper y OpenVINO se descargan sin usar credenciales de Hugging Face del usuario; los fallos de carga o transcripción se indican en la ventana principal.
- Transcripción opcional con Vulkan (whisper.cpp) en GPU Intel y AMD, con vuelta automática a CPU. Los modelos se bajan con `--descargar-modelo-vulkan`; si falta algún archivo, el registro dice cuál y en qué carpeta. Ajustes permite elegir el dispositivo de transcripción (automático, CPU, CUDA, OpenVINO o Vulkan).
- Transcripción opcional con OpenVINO en GPU Intel (paquete `openvino-genai` y modelo `large-v3` int8 que se baja con `--descargar-modelo-openvino`). En automático se usa si está instalado (Vulkan solo si se elige a mano) y vuelve a CPU si falla.
- La app instalada puede descargar el motor de OpenVINO para GPU Intel con `--instalar-openvino`; las descargas se comprueban con SHA-256 (también cada archivo del modelo), Ajustes muestra el progreso en porcentaje y avisa si el modelo elegido requiere instalación manual.
- Ajustes detecta la GPU (Intel, AMD o NVIDIA) y sugiere la aceleración que corresponde, con un botón «Activar aceleración Intel»; no hay avisos al arrancar.

## 1.3.0

### Panel
- Estados de cola y reintento de resúmenes locales.
- Recuperación de resúmenes interrumpidos y coordinación de trabajos locales entre Estudio y Hub mediante bloqueos liberados al cerrar el proceso.

### Estudio Hub
- Aplicación local de consulta y gestión de clases, tareas y calendario, con acceso directo e icono propios en Windows y Linux.
- El Hub comparte SQLite y la configuración de Estudio, sin depender de Claude ni del proveedor de resúmenes para consultar los datos.
- El artefacto de Claude y MCP siguen disponibles como integración opcional.

### Integración de ChatGPT
- Coordinación de peticiones y cierre de sesión entre procesos locales.
- Inicio de sesión con ChatGPT y selección de cuenta y modelo, sujeto a disponibilidad del plan.
- Visor local de clases y horario conectado a SQLite.


- Migración SQLite: detección de cambios en los JSON durante la importación y conservación separada de archivos antiguos que reaparezcan después de activar SQLite.

- Actualizador de Windows: aislamiento del entorno de PyInstaller al lanzar el instalador, registro de instalación y detección de fallos inmediatos con instrucciones de instalación manual.

### Novedades
- SQLite pasa a ser el almacenamiento obligatorio de clases y transcripciones. La primera apertura migra y verifica los datos anteriores; los JSON se conservan en `datos/clases-json-backup`.
- Si falla la migración, Estudio no vuelve silenciosamente al almacenamiento anterior.

### Compatibilidad y validación
- El artefacto opcional de Claude requiere una versión compatible con SQLite y acceso mediante MCP. El Hub local no requiere Claude.
- Generación con ChatGPT y recuperación de resúmenes interrumpidos verificadas manualmente en Windows. Las pruebas automatizadas de Windows y Linux han pasado; quedan pendientes las pruebas manuales de migración en Linux y del actualizador en condiciones reales.

### Arreglos
- Mejoras en el cierre de las grabaciones para procesar los fragmentos pendientes antes de finalizar la transcripción.
- Mejor gestión de errores de transcripción y almacenamiento, evitando generar automáticamente resúmenes locales de clases detectadas como incompletas.
- Se evitan colisiones de identificadores al crear clases en el mismo segundo.
- Bloqueo de escrituras de clases entre procesos y protección frente a generaciones simultáneas de resúmenes locales.

### Cambios internos
- Nueva arquitectura modular que separa dominio, aplicación e infraestructura, conservando los formatos de datos y las interfaces del Hub y MCP existentes.
- Separación de los adaptadores de audio, transcripción, almacenamiento y proveedores de IA para facilitar futuras mejoras y la migración a SQLite.
- Nuevas pruebas de regresión y documentación de arquitectura.
- Las pull requests cancelan automáticamente sus compilaciones obsoletas al recibir nuevos commits, sin afectar a las releases ni a las ejecuciones manuales.
- Se evitan las compilaciones redundantes tras fusionar cambios en `main`: solo se ejecutan las pruebas automatizadas.
- Las pull requests y las releases mantienen las compilaciones completas de Windows y Linux, sin modificar el sistema de publicación y recuperación.

## 1.2.2

### Novedades
- El paquete de Linux reduce su tamaño aproximadamente un 65 %.
- Las ventanas del asistente y de actualizaciones usan WebKitGTK del sistema en lugar de Qt WebEngine.
- Nuevo modo `--comprobar` para verificar las dependencias del AppImage.
- Si falta WebKitGTK, se muestran instrucciones de instalación; los avisos de actualización pueden abrir la página de la release en el navegador.

### Arreglos
- El AppImage utiliza las bibliotecas libstdc++ y libgcc del sistema para mejorar la compatibilidad con distribuciones modernas.
- Optimización de las dependencias incluidas en el AppImage, conservando las necesarias para el audio.
- Corrección del backend del icono de la bandeja del sistema.
- Mejoras de compatibilidad con Debian, Ubuntu, Fedora y Arch Linux.
- Nuevas comprobaciones automatizadas de las dependencias del AppImage.

Gracias a @KoyFC por las contribuciones y las pruebas de compatibilidad.

## 1.2.1

### Novedades
- Estudio busca actualizaciones mediante un manifiesto público, sin depender de la cuota de la API REST de GitHub cuando la release incluye el manifiesto.
- Se conserva la consulta anterior como respaldo para versiones antiguas.
- Las consultas se guardan temporalmente en memoria para evitar peticiones repetidas.
- Los instaladores del nuevo sistema se comprueban mediante SHA-256 y tamaño antes de instalarse.
- Los mensajes de error explican cuándo GitHub limita las consultas y se guarda un registro de diagnóstico.

### Arreglos
- Descarga más robusta y verificada de AppImageTool durante la compilación de Linux.
- Publicación automática de los instaladores de Windows y Linux, sus checksums y el manifiesto de actualización.
- Posibilidad de recuperar releases existentes sin cambiar su etiqueta.
- Nuevas pruebas automatizadas del actualizador.

## 1.2.0

### Novedades
- Estudio funciona en **Linux**: AppImage de 64 bits, con lanzador en el menú y arranque con la sesión.
- En Linux los datos van en `~/.local/share/estudio` y la configuración en `~/.config/estudio`.
- El micrófono por defecto es PipeWire, después PulseAudio y solo al final ALSA directo.
- La app se actualiza sola también en Linux.
- Resúmenes con cualquier modelo compatible con OpenAI: ChatGPT, Ollama, LM Studio, llama.cpp o Gemma 4 en Cloudflare Workers AI. Se configura en el asistente, con ayuda para cada servicio.
- Con modelos en tu ordenador no hace falta clave.
- Si el modelo devuelve el resumen incompleto, se le pide otra vez; si sigue mal, verás el motivo.
- El asistente avisa de que, con un servicio externo, el texto de las clases sale del ordenador (el audio no).
- Al leer el horario de una captura puedes copiar el mensaje y pegarlo en la IA que prefieras, no solo en Claude.

### Panel
- Encuentra la configuración aunque no esté junto a los datos (Linux).

## 1.1.0

### Novedades
- La app pasa a llamarse **Estudio** y estrena el diseño "Jornada": un cielo que sigue la hora del día, tarjetas blancas y el día dibujado como un arco con el sol.
- Ventana de grabación, asistente de primera vez, aviso de actualización e instalador con el diseño nuevo.
- Web nueva: https://ganxxhy.github.io/class-transcripter/
- Tus clases, ajustes y la carpeta `Documentos\AgenteClases` siguen donde estaban.

### Panel
- Diseño nuevo con secciones: Hoy, Asignaturas, Tareas, Calendario y Estadísticas.
- Hoy enseña tu día como un arco con el sol en la hora actual, las clases de hoy y lo pendiente.
- Tareas reúne los exámenes, entregas y avisos que se dicen en clase; márcalos al terminar.
- Calendario con tu horario de la semana y las fechas que han salido en clase.
- Estadísticas con las horas de clase grabadas por día y por asignatura.
- Los resúmenes se hacen igual que antes.

## 1.0.0

### Novedades
- Instalador para Windows que no pide permisos de administrador ni necesita instalar nada más.
- Asistente de primera vez: tus asignaturas y tu horario (también leyéndolo de una captura con Claude), el micrófono con medidor de nivel y cómo quieres los resúmenes.
- Resúmenes con tu cuenta de Claude desde el panel "Mis clases", o con una clave de API de Claude o de Gemini.
- El panel "Mis clases" se puede instalar como app de escritorio nada más crearlo.
- La app avisa cuando hay una versión nueva, enseña qué ha cambiado y se actualiza sola si quieres.
- Si ya está instalado, el instalador solo actualiza.
- El panel "Mis clases" avisa cuando hay una versión nueva suya y se actualiza con un clic, sin perder tus clases.

### Arreglos
- El panel encuentra la carpeta del agente aunque Documentos esté en OneDrive.
