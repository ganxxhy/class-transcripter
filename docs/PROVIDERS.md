# Resúmenes y proveedores de inteligencia artificial

[← Estudio](../README.md) · [Integración ChatGPT](CHATGPT.md) · [Panel Claude](../hub/PUBLICAR.md)

El resumen es opcional: puedes grabar, transcribir y consultar clases sin configurar IA externa.

## Resúmenes con tu cuenta de ChatGPT

Esta opción es independiente de `openai`, el proveedor de API. Utiliza el flujo oficial [Sign in with ChatGPT para aplicaciones de código abierto](https://developers.openai.com/siwc/token-sharing-open-source), actualmente en fase de disponibilidad limitada por cuenta, modelo y políticas de OpenAI.

1. Abre Estudio y, en el paso «¿Cómo quieres los resúmenes?» (o Ajustes → Configurar proveedor de resúmenes / cuenta de ChatGPT), selecciona «Con mi cuenta de ChatGPT».
2. Pulsa «Continuar con ChatGPT». Inicia sesión en tu navegador habitual, autoriza Estudio y concede permiso para utilizar tu plan.
3. Vuelve a Estudio, selecciona un modelo del catálogo de tu cuenta y guarda los ajustes.
4. Al terminar la siguiente clase, Estudio transcribe el audio con Whisper. Puedes generar el resumen manualmente o utilizar los resúmenes automáticos (desactivados por defecto en instalaciones nuevas; configurables). Abre «Mis clases» para consultar los apuntes y la transcripción por asignatura.

Puedes cambiar de cuenta, volver a autorizarla o desconectarla desde los ajustes. Las grabaciones y los apuntes no se borran al cambiar de proveedor. El visor de ChatGPT es local: no crea conversaciones en tu historial de ChatGPT ni publica un artefacto de Claude. La sincronización móvil del panel de Claude sigue siendo exclusiva de ese panel. El visor local está integrado en la interfaz Qt de Estudio. «Asignaturas y horario» abre el calendario semanal; para modificarlo, entra en «Ajustes → Editar asignaturas y horario», sin volver a configurar la cuenta ni el micrófono.

Las peticiones utilizan los límites de tu plan de ChatGPT, no una clave de API ni la facturación del proveedor `openai`. Revisa [el uso de ChatGPT](https://chatgpt.com/settings/usage) y desactiva los créditos adicionales si no quieres utilizarlos. Cuando se alcance un límite, Estudio pausa los resúmenes de esa cuenta; consulta los ajustes de uso y pulsa «Reanudar resúmenes» cuando vuelva a estar disponible. No se cambia automáticamente a un proveedor de pago.

El audio no se envía a OpenAI; solo se transmite el texto necesario para resumir. Los tokens OAuth se guardan fuera de los datos de las clases, protegidos con DPAPI en Windows y permisos de usuario en Linux. El flujo no lee cookies ni credenciales de tu navegador. Consulta [la documentación técnica](CHATGPT.md) para conocer los límites y la validación.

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
- Consulta las cuotas vigentes de Cloudflare en su documentación; Estudio muestra los errores que devuelve el servicio.
