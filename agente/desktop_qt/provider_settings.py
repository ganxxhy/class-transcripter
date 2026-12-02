"""Shared provider configuration validation."""

def apply_provider(cfg, chat, provider, mode, model, base_url, key):
    a = cfg["ajustes"]
    if provider not in ("claude", "gemini", "openai", "chatgpt"):
        raise ValueError("Proveedor no válido.")
    if mode not in ("off", "account", "api"):
        raise ValueError("Modo no válido.")
    if mode == "off":
        # Claude account mode prevents ambient API keys from silently enabling inference.
        a.update(proveedor="claude", resumen_modo="cuenta")
        return
    if provider == "chatgpt":
        status = chat.status()
        if not status.get("connected") or not model.strip():
            raise ValueError("Conecta ChatGPT y selecciona un modelo autorizado.")
        a.update(proveedor=provider, resumen_modo="chatgpt", modelo_chatgpt=model.strip(), chatgpt_account_id=status["active"])
    elif mode == "account" and provider == "claude":
        a.update(proveedor="claude", resumen_modo="cuenta")
    elif mode == "api" and provider in ("claude", "gemini", "openai"):
        if not model.strip():
            raise ValueError("Introduce el modelo.")
        a.update(proveedor=provider, resumen_modo="clave")
        a[{"claude": "modelo_resumen", "gemini": "modelo_gemini", "openai": "modelo_openai"}[provider]] = model.strip()
        if provider == "openai":
            from urllib.parse import urlparse
            url = urlparse(base_url.strip())
            if url.scheme not in ("http", "https") or not url.netloc or url.username or url.password:
                raise ValueError("Introduce una URL HTTP o HTTPS válida sin credenciales.")
            a["openai_base_url"] = base_url.strip()
        if key.strip():
            a[{"claude": "anthropic_api_key", "gemini": "gemini_api_key", "openai": "openai_api_key"}[provider]] = key.strip()
    else:
        raise ValueError("Modo no compatible con ese proveedor.")
