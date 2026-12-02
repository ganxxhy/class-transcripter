"""Genera el resumen y los destacados de una clase con Claude, Gemini o un servidor compatible con OpenAI."""
from datetime import datetime

from . import almacen
from .interfaces import IAIProvider, IClassRepository
from .proveedores import (ClaudeProvider, GeminiProvider, OpenAIProvider, ChatGPTProvider, elegir_proveedor,
                          _con_claude, _con_gemini, _con_openai, _chat_url, _sin_additional)
from .formato_resumen import ESQUEMA, SISTEMA, sistema, extract_json, check_summary
from estudio.config.settings import api_key, cargar, resumen_en_pc

from estudio.application.summaries import (generate_summary, generate_safely, schedule_summary,
    pending_summaries, _formatear, DIAS)


def generar(cid, *, proveedor: IAIProvider | None = None,
            repositorio: IClassRepository = almacen):
    return generate_summary(cid, repositorio=repositorio, proveedor=proveedor,
                            load_config=cargar, get_key=api_key,
                            is_enabled=resumen_en_pc, select_provider=elegir_proveedor)


def generar_seguro(cid, log=print, *, repositorio: IClassRepository = almacen, retry_completed=False):
    return generate_safely(cid, log, repositorio=repositorio, generate=generar,
                           retry_completed=retry_completed)


def en_segundo_plano(cid, log=print, *, repositorio: IClassRepository = almacen):
    schedule_summary(cid, log, repositorio=repositorio, generate_safe=generar_seguro)


def pendientes(*, repositorio: IClassRepository = almacen):
    return pending_summaries(repositorio=repositorio)
