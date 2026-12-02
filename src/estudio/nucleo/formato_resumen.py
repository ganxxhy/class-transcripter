"""Compatibility exports for the summary contract and provider formatting."""
from estudio.domain.summary import SUMMARY_SCHEMA as ESQUEMA, check_summary
from estudio.infrastructure.providers.summary_format import SYSTEM_PROMPT as SISTEMA, system_prompt, extract_json


def sistema(cfg=None):
    if cfg is None:
        try:
            from estudio.config.settings import cargar
            cfg = cargar()
        except Exception:
            cfg = {}
    return system_prompt(cfg)
