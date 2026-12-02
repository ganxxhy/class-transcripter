"""Summary generation use case, independent of concrete providers."""
from datetime import datetime
import threading
from estudio.domain.ports import IAIProvider, IClassRepository

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

def _formatear(segmentos):
    lineas = []
    for s in segmentos:
        t = int(s["ini"])
        lineas.append(f"[{t // 60:02d}:{t % 60:02d}] {s['texto']}")
    return "\n".join(lineas)


def generate_summary(cid, *, repositorio: IClassRepository, proveedor: IAIProvider | None,
                     load_config, get_key, is_enabled, select_provider):
    cfg = load_config()
    clave = get_key(cfg)
    if not is_enabled(cfg):
        raise RuntimeError("Falta configurar los resúmenes (clave o servidor) en el asistente.")
    d = repositorio.leer(cid)
    if not d["segmentos"]:
        repositorio.actualizar(cid, estado_resumen="vacio", error_resumen="No se transcribió nada en esta clase.")
        return
    claim = getattr(repositorio, "claim_summary", None)
    if claim is not None:
        if not claim(cid):
            return False
    else:
        repositorio.actualizar(cid, estado_resumen="generando", error_resumen=None)
    ini = datetime.fromisoformat(d["inicio"])
    usuario = (
        f"Asignatura: {d['nombre_asignatura']}\n"
        f"Fecha de la clase: {DIAS[ini.weekday()]} {ini:%Y-%m-%d}, empezó a las {ini:%H:%M}\n\n"
        f"Transcripción:\n{_formatear(d['segmentos'])}"
    )
    proveedor = proveedor if proveedor is not None else select_provider(cfg)
    res, modelo = proveedor.generar(cfg, clave, usuario)
    res["generado"] = datetime.now().isoformat(timespec="seconds")
    res["modelo"] = modelo
    repositorio.actualizar(cid, estado_resumen="listo", resumen=res, error_resumen=None)
    return True


def generate_safely(cid, log=print, *, repositorio: IClassRepository, generate, retry_completed=False):
    job = getattr(repositorio, "summary_job", None)
    if job is not None:
        try:
            with job(cid, retry_completed=retry_completed, log=log) as owned:
                if not owned:
                    log(f"Resumen omitido (activo o terminado): {cid}")
                    return False
                return _run_generation(cid, log, repositorio, generate)
        except Exception as error:
            log(f"No se pudo iniciar el resumen {cid}: {error}")
            return False
    return _run_generation(cid, log, repositorio, generate)


def _run_generation(cid, log, repositorio, generate):
    try:
        if generate(cid, repositorio=repositorio) is False:
            return False
        log(f"Resumen listo: {cid}")
        return True
    except Exception as e:
        log(f"No se pudo resumir {cid}: {e}")
        try:
            repositorio.actualizar(cid, estado_resumen="error", error_resumen=str(e))
        except Exception:
            pass
        return False


def schedule_summary(cid, log=print, *, repositorio: IClassRepository, generate_safe):
    threading.Thread(target=generate_safe, args=(cid, log),
                     kwargs={"repositorio": repositorio}, daemon=True).start()


def pending_summaries(*, repositorio: IClassRepository):
    return [c["id"] for c in repositorio.listar()
            if not c.get("en_curso") and c.get("estado_resumen") in ("pendiente", "error", "generando", "en_cola") and c.get("n_segmentos")]


class SummaryService:
    """Bind provider/configuration ports without constructing concrete adapters."""

    def __init__(self, *, load_config, get_key, is_enabled, select_provider):
        self.load_config = load_config
        self.get_key = get_key
        self.is_enabled = is_enabled
        self.select_provider = select_provider

    def generate(self, cid, *, repositorio, proveedor=None):
        return generate_summary(cid, repositorio=repositorio, proveedor=proveedor,
                                load_config=self.load_config, get_key=self.get_key,
                                is_enabled=self.is_enabled, select_provider=self.select_provider)

    def generate_safe(self, cid, log=print, *, repositorio, retry_completed=False):
        return generate_safely(cid, log, repositorio=repositorio, generate=self.generate,
                               retry_completed=retry_completed)

    def schedule(self, cid, log=print, *, repositorio):
        schedule_summary(cid, log, repositorio=repositorio, generate_safe=self.generate_safe)
