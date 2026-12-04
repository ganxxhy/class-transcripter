"""Opt-in summary policy and recovery independent of presentation and storage."""
from estudio.domain.ports import RecoveryRepository


def automatic_summaries(cfg):
    return (cfg.get("ajustes") or {}).get("jornada_auto_summaries") is True


def set_automatic_summaries(cfg, enabled):
    cfg.setdefault("ajustes", {})["jornada_auto_summaries"] = bool(enabled)


def may_schedule(cfg, provider_enabled):
    # The provider predicate is independent of the preference: manual summaries
    # must continue to work even when automatic ones are disabled.
    return automatic_summaries(cfg) and provider_enabled(cfg)


def recover_recordings(repository: RecoveryRepository, log):
    """Close orphan recordings without scheduling historical AI requests."""
    for cid in repository.clases_abiertas_huerfanas():
        repository.cerrar(cid)
        log(f"Recuperada clase sin cerrar: {cid}")

    # The original SQLite queue uses one OS lock per class. Reset only abandoned
    # jobs; a different process holding the lock must not be interrupted.
    for record in repository.listar():
        if record.get("estado_resumen") not in ("en_cola", "generando"):
            continue
        cid = record["id"]
        with repository.summary_lock(cid) as acquired:
            if not acquired:
                continue
            try:
                latest = repository.leer(cid)
            except FileNotFoundError:
                continue
            if latest.get("estado_resumen") in ("en_cola", "generando"):
                repository.actualizar(cid, estado_resumen="pendiente", error_resumen=None)
                log(f"Resumen interrumpido recuperado como pendiente: {cid}")
