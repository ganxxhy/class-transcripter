"""Desktop, recording, provider and appearance preferences.

The controller supplies state and scheduling; operations do not own a QObject.
"""
from pathlib import Path
from PySide6.QtWidgets import QFileDialog
from .. import appearance
from .. import profile
from .. import desktop_integration
from estudio.presentation.desktop.models import statistics as statistics_model
from estudio.application import summary_policy


def set_desktop_preference(controller, key, value):
    if key == "mcp" and isinstance(value, bool):
        controller.setMcpIntegration(value)
        return
    def work():
        cfg = controller.config.cargar()
        if key == "login":
            if controller._login_registration is None or not isinstance(value, bool):
                raise ValueError("Inicio con el sistema no disponible.")
            controller._login_registration.set(value)
        else:
            desktop_integration.save_preference(cfg, key, value)
            controller.config.guardar(cfg)
    controller._action(work)


def set_sky_city(controller, city):
    from ..sky import CITIES
    if city != "auto" and city not in CITIES:
        return
    def work():
        cfg = controller.config.cargar()
        cfg["ajustes"]["jornada_sky_city"] = city
        cfg["ajustes"].pop("jornada_sky_ip", None)
        controller.config.guardar(cfg)
    controller._action(work)


def detect_sky_location(controller):
    from ..sky import lookup_ip_location
    def work():
        location = lookup_ip_location()
        cfg = controller.config.cargar()
        cfg["ajustes"]["jornada_sky_ip"] = location
        cfg["ajustes"]["jornada_sky_city"] = "ip"
        controller.config.guardar(cfg)
        return "Ubicación aproximada: " + location["city"]
    controller._action(work)


def set_appearance(controller, theme, accent):
    if accent == "system" and not controller._theme.get("systemAccentAvailable") and controller._model.get("appearance", {}).get("accent") != "system":
        controller.message.emit("No se puede obtener el color de acento del sistema.", True)
        return
    def work():
        cfg = controller.config.cargar()
        appearance.save_preferences(cfg, theme, accent)
        controller.config.guardar(cfg)
    controller._action(work)


def set_sky_preference(controller, key, value):
    def work():
        cfg = controller.config.cargar()
        appearance.save_sky_preference(cfg, key, value)
        controller.config.guardar(cfg)
    controller._action(work)


def set_status_panel(controller, mode):
    def work():
        cfg = controller.config.cargar()
        appearance.save_status_panel(cfg, mode)
        controller.config.guardar(cfg)
    controller._action(work)


def set_statistics_range(controller, mode):
    def work():
        cfg = controller.config.cargar()
        statistics_model.save_statistics_range(cfg, mode)
        controller.config.guardar(cfg)
    controller._action(work)


def set_auto_summaries(controller, enabled):
    def work():
        cfg = controller.config.cargar()
        summary_policy.set_automatic_summaries(cfg, enabled)
        controller.config.guardar(cfg)
    controller._action(work, note="Resúmenes automáticos activados." if enabled else "Resúmenes automáticos desactivados.")


def set_auto_start(controller, enabled):
    if not enabled:
        controller._auto_pending = False
    def edit(cfg):
        if enabled and not cfg.get("horario"):
            raise ValueError("Configura el horario antes de activar la escucha al abrir Estudio.")
        cfg["ajustes"]["jornada_auto_listen"] = enabled
    def work():
        cfg = controller.config.cargar()
        edit(cfg)
        controller.config.guardar(cfg)
    controller._action(work, note="Preferencia de inicio guardada.")


def edit_config(controller, edit):
    if controller._summary_running:
        raise RuntimeError("Espera a que termine el resumen en curso.")
    state = controller.session.snapshot()
    if state["active"] or state["draining"]:
        raise RuntimeError("Detén la escucha antes de modificar la configuración.")
    cfg = controller.config.cargar()
    edit(cfg)
    controller.config.guardar(cfg)
    controller.session.cfg = cfg
    controller.session.motor.cfg = cfg


def save_profile(controller, name, studies):
    def edit(cfg):
        cfg["perfil"].update(nombre=name.strip()[:120], estudios=studies.strip()[:160])
    controller._action(lambda: controller._edit_config(edit), refresh_settings=True, note="Perfil guardado.")


def choose_avatar(controller):
    if controller.busy:
        return
    source, _ = QFileDialog.getOpenFileName(None, "Elegir foto de perfil", "", "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)")
    if not source:
        return
    def work():
        cfg = controller.config.cargar()
        root = controller.config.RUTA_DATOS
        old = profile.avatar_path(root, cfg.get("perfil", {}).get("jornada_avatar"))
        name = profile.create_avatar(root, source)
        cfg.setdefault("perfil", {})["jornada_avatar"] = name
        try:
            controller.config.guardar(cfg)
        except Exception:
            (Path(root) / name).unlink(missing_ok=True)
            raise
        if old:
            try:
                old.unlink(missing_ok=True)
            except OSError:
                pass
    controller._action(work, refresh_settings=True, note="Foto de perfil actualizada.")


def remove_avatar(controller):
    def work():
        cfg = controller.config.cargar()
        root = controller.config.RUTA_DATOS
        old = profile.avatar_path(root, cfg.get("perfil", {}).pop("jornada_avatar", None))
        controller.config.guardar(cfg)
        if old:
            try:
                old.unlink(missing_ok=True)
            except OSError:
                pass
    controller._action(work, refresh_settings=True, note="Foto eliminada.")


def save_recording_settings(controller, model, device, save_audio, start, pause, end):
    def work():
        if any(not 0 <= x <= 120 for x in (start, pause, end)):
            raise ValueError("Los márgenes deben estar entre 0 y 120 minutos.")
        result = controller.session.save_settings(model, device, save_audio)
        controller._edit_config(lambda cfg: cfg["ajustes"].update(margen_inicio_min=start, margen_descanso_min=pause, margen_fin_min=end))
        return "Ajustes guardados. Reinicia Estudio para aplicar el modelo y dispositivo." if result["restart"] else "Ajustes guardados."
    controller._action(work, refresh_settings=True)


def save_provider(controller, provider, mode, model, base_url, key):
    from ..provider_settings import apply_provider
    def edit(cfg):
        apply_provider(cfg, controller.chat, provider, mode, model, base_url, key)
    controller._action(lambda: controller._edit_config(edit), refresh_settings=True, note="Proveedor guardado.")


def save_hub_url(controller, url):
    def edit(cfg):
        from urllib.parse import urlparse
        if url.strip() and (urlparse(url).scheme != "https" or not urlparse(url).netloc):
            raise ValueError("Introduce una URL HTTPS válida.")
        cfg["ajustes"]["url_hub"] = url.strip()
    controller._action(lambda: controller._edit_config(edit), refresh_settings=True, note="Enlace guardado.")
