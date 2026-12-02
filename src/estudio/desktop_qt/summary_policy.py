"""Opt-in automatic summaries for the desktop."""
from hashlib import sha256
from pathlib import Path

from estudio.infrastructure.file_lock import try_file_lock


def automatic_summaries(cfg):
    return (cfg.get("ajustes") or {}).get("jornada_auto_summaries") is True


def set_automatic_summaries(cfg, enabled):
    cfg.setdefault("ajustes", {})["jornada_auto_summaries"] = bool(enabled)


def may_schedule(cfg, provider_enabled):
    # The provider predicate is independent of the preference: manual summaries
    # must continue to work even when automatic ones are disabled.
    return automatic_summaries(cfg) and provider_enabled(cfg)


def recover_recordings(session):
    """Close orphan recordings without scheduling historical AI requests."""
    for cid in session.repository.clases_abiertas_huerfanas():
        session.repository.cerrar(cid)
        session.log(f"Recuperada clase sin cerrar: {cid}")

    # The original SQLite queue uses one OS lock per class. Reset only abandoned
    # jobs; a different process holding the lock must not be interrupted.
    repository = session.repository
    for record in repository.listar():
        if record.get("estado_resumen") not in ("en_cola", "generando"):
            continue
        cid = record["id"]
        key = sha256(cid.encode("utf-8")).hexdigest()
        lock_path = Path(repository.path).parent / "summary-locks" / (key + ".lock")
        with try_file_lock(str(lock_path)) as acquired:
            if not acquired:
                continue
            try:
                latest = repository.leer(cid)
            except FileNotFoundError:
                continue
            if latest.get("estado_resumen") in ("en_cola", "generando"):
                repository.actualizar(cid, estado_resumen="pendiente", error_resumen=None)
                session.log(f"Resumen interrumpido recuperado como pendiente: {cid}")
