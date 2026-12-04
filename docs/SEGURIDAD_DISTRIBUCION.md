# Verificación de instaladores y seguridad de distribución

[← Estudio](../README.md) · [Guías](README.md) · [Distribución](REVISION_DISTRIBUCION.md)

Los instaladores de prueba de GitHub Actions incluyen el ejecutable, su manifiesto `.build.json` y `build-dependencies.json`, el inventario de versiones de paquetes Python instalados al compilar. El inventario no es un SBOM completo: no enumera todas las bibliotecas nativas, ni acredita la procedencia de cada dependencia, ni es un análisis de vulnerabilidades.

Los artefactos incluyen también `build-license-evidence.zip`, con los metadatos y avisos de licencia de los paquetes Python del entorno de compilación. No representa necesariamente los componentes redistribuidos. Consulta [la revisión de distribución](REVISION_DISTRIBUCION.md) para los requisitos y comprobaciones pendientes.

## Si el navegador o el antivirus bloquea una descarga

1. No ejecutar el binario ni desactivar las protecciones. Suspender su distribución hasta identificar la detección.
2. Anotar la URL del artefacto, la ejecución, el commit y el nombre exacto de la detección y del producto de seguridad (por ejemplo, en Seguridad de Windows → Protección contra virus y amenazas → Historial de protección). El texto del navegador por sí solo no permite identificar el motor ni la amenaza.
3. Comparar SHA-256 del ZIP, si está disponible, con el digest del artefacto en GitHub. Este digest es del ZIP, no del EXE. Para el EXE comparar también el hash y tamaño con su manifiesto publicado junto al artefacto de una ejecución confiable. No obtener ni ejecutar una copia bloqueada en el ordenador habitual para hacer esta comprobación.
4. Revisar la procedencia de la compilación, el diff, los logs de CI y el inventario de dependencias. Auditar dependencias Python y bibliotecas nativas contra avisos de seguridad; el inventario y `pip check` no realizan esa auditoría. Examinar los binarios en un entorno de análisis aislado. Consultar el hash en un servicio de análisis, sin subir archivos privados. La ausencia de detecciones no garantiza seguridad.
5. Si se confirma o se sospecha razonablemente una detección incorrecta, remitir el archivo al proveedor correspondiente para revisión como desarrollador: [Microsoft Security Intelligence](https://www.microsoft.com/en-us/wdsi/filesubmission), [orientaciones de Chrome](https://support.google.com/chrome/answer/6261569). No solicitar excepciones al antivirus de los usuarios.

Desde PowerShell, para una copia disponible sin ejecutarla:

```powershell
Get-FileHash -LiteralPath 'Estudio-X.Y.Z-instalador.zip' -Algorithm SHA256
Get-FileHash -LiteralPath 'Estudio-X.Y.Z-instalador.exe' -Algorithm SHA256
Get-AuthenticodeSignature -LiteralPath 'Estudio-X.Y.Z-instalador.exe' | Format-List Status,StatusMessage,SignerCertificate
```

Un manifiesto SHA-256 no es una firma digital ni una attestación de procedencia firmada. Su utilidad depende de obtener el manifiesto por un canal de confianza. La CI verifica los manifiestos antes de subir los binarios y antes de publicarlos. Una repetición de la tarea de publicación puede aceptar un artefacto de un intento anterior de la misma ejecución y del mismo commit; no de otra ejecución. El flujo no firma los ejecutables. La firma de código, la auditoría de vulnerabilidades automatizada, el análisis del instalador y las attestations verificables quedan pendientes de revisión y aprobación del mantenedor.

## Instalación, actualización y desinstalación Windows

- El identificador de instalación no cambia. El instalador conserva el registro de desinstalación existente y retira los accesos del antiguo Estudio Hub ya conocidos por el instalador.
- Cierra Estudio desde la bandeja y finaliza las grabaciones antes de actualizar o desinstalar. El instalador usa Windows Restart Manager a través de Inno Setup sin cierre forzado. No ejecuta `taskkill /F` por nombre de proceso.
- La desinstalación silenciosa conserva los datos. En modo interactivo, la opción predeterminada conserva todo; se puede optar por retirar únicamente la caché estándar de Faster Whisper y HF Xet o por borrar el contenido de la carpeta estándar `Documentos\AgenteClases`, incluidos datos y modelos almacenados allí.
- El borrado de datos es irreversible y exige confirmación. No sigue enlaces de directorios ni junctions; se rechazan rutas ambiguas o especiales. Si la ruta de datos está redirigida o contiene archivos protegidos, la limpieza puede no completarse: conserva una copia antes de empezar. No se toca la caché global de Hugging Face, rutas externas o históricas de modelos, ni credenciales compartidas de ChatGPT. El bloqueo vacío y su directorio se conservan para no romper la coordinación entre procesos.
- La limpieza completa de datos de ubicaciones externas, de credenciales compartidas y de perfiles de desarrollo no es automática; retira esos datos por separado únicamente cuando sepas que no se utilizan. No se eliminan registros de otras instalaciones por conjetura.

Las pruebas del ayudante de borrado usan exclusivamente datos ficticios. La CI comprueba también la desinstalación silenciosa del ejecutable instalado. Antes de publicar, probar en Windows aislado la actualización con la app cerrada y abierta, la desinstalación con una sesión activa y las opciones interactivas con datos ficticios. No probar las opciones destructivas sobre datos personales reales.
