"""First-run choices and resumable local draft; no Qt or recording engine."""
import copy
import json
import os
import tempfile
from pathlib import Path
from . import data, sky, weather


# Illustrative solar journey, deliberately independent of the actual time of day.
# The main application continues to use the real local solar position.
SOLAR_STEPS = (
    (5, "Mañana temprana"), (14, "Mañana"), (30, "Media mañana"),
    (55, "Mediodía"), (37, "Primera hora de la tarde"), (15, "Tarde"),
    (3, "Atardecer"), (-7, "Anochecer"), (-24, "Noche"),
)


def preview_sky(step, actual=None):
    """Use the shared Jornada palette without changing persisted appearance choices."""
    altitude, phase = SOLAR_STEPS[max(0, min(len(SOLAR_STEPS) - 1, step))]
    step = max(0, min(len(SOLAR_STEPS) - 1, step))
    # Same visual scale as the real sky, but a deliberately illustrative
    # day/night journey so first-run users can preview both bodies any time.
    sun = {"x": .15 + min(step, 6)*.70/6,
           "y": sky.decorative_height(altitude, 55), "altitude": altitude}
    moon_altitude = -20 if step < 7 else (12 if step == 7 else 42)
    moon = {"x": .30 + max(0, step-7)*.18,
            "y": sky.decorative_height(moon_altitude, 55), "altitude": moon_altitude,
            "illumination": .78, "waxing": True}
    return {"weather": weather.preview_samples()["partly_cloudy"], "weatherSamples": weather.preview_samples(),
            **(actual or {}), **sky.palette(altitude), "celestial": {"sun": sun, "moon": moon},
            "altitude": altitude, "phase": phase, "preview": True}


def new_configuration(config):
    cfg = config.vacia()
    cfg['ajustes'].update(jornada_auto_summaries=False, jornada_auto_listen=False,
                         jornada_ui_theme='sky', jornada_ui_accent='solar',
                         jornada_status_panel='quick', jornada_close='tray',
                         jornada_start_window='window', jornada_check_updates=True,
                         jornada_download_updates=True, proveedor='claude', resumen_modo='cuenta')
    return cfg


def valid_schedule(cfg):
    if not cfg.get('horario'):
        return False
    try:
        checked = {'asignaturas': cfg['asignaturas'], 'horario': []}
        for h in cfg['horario']:
            data.save_slot(checked, -1, h['dia'], h['inicio'], h['fin'], h['asignatura'], h.get('aula', ''))
    except (ValueError, KeyError, TypeError):
        return False
    return True


def finalize(cfg):
    result = copy.deepcopy(cfg)
    if not valid_schedule(result):
        result['ajustes']['jornada_auto_listen'] = False
    return result


def draft_path(config):
    return Path(config.RUTA_CONFIG).with_name('setup-draft.json')


def load_draft(config, registration, existing=False):
    if existing:
        return config.cargar(), bool(registration.supported and registration.enabled()), 0
    try:
        raw = json.loads(draft_path(config).read_text(encoding='utf-8'))
        cfg = raw['config']
        if not isinstance(cfg.get('ajustes'), dict) or not isinstance(cfg.get('perfil'), dict) or not isinstance(cfg.get('horario'), list) or not isinstance(cfg.get('asignaturas'), list):
            raise ValueError('Invalid draft')
        return finalize(cfg), bool(registration.supported and raw['login']), max(0, min(8, int(raw['step'])))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return new_configuration(config), bool(registration.supported), 0


def save_draft(config, cfg, login, step):
    path = draft_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Never persist new API keys in the separate draft. The final config is the
    # existing credential store. A resumed setup can ask for the key again.
    draft = copy.deepcopy(cfg)
    for key in ('anthropic_api_key', 'gemini_api_key', 'openai_api_key'):
        draft['ajustes'][key] = ''
    fd, tmp = tempfile.mkstemp(prefix='.setup-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({'config': draft, 'login': login, 'step': step}, f, ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def commit(config, registration, cfg, login):
    result = finalize(cfg)
    previous = registration.enabled() if registration.supported else False
    try:
        if registration.supported:
            registration.set(bool(login))
        config.guardar(result)
    except Exception:
        if registration.supported:
            registration.set(previous)
        raise
    draft_path(config).unlink(missing_ok=True)
