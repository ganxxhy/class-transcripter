"""Class processing state for the desktop."""

STATUS_LABELS = {"listo": "Resumen listo", "pendiente": "Pendiente", "generando": "Resumiendo", "en_cola": "En cola", "error": "Error", "vacio": "Sin texto"}



def class_state(record, capturing_id=None):
    """The repository stays open until its last audio fragment is transcribed."""
    opened = bool(record.get("en_curso"))
    capturing = opened and (capturing_id is None or record.get("id") == capturing_id)
    transcribing = opened and not capturing
    summary_state = record.get("estado_resumen", "pendiente")
    summary_busy = summary_state in ("en_cola", "generando")
    return {"status": "En curso" if capturing else "Transcribiendo" if transcribing else STATUS_LABELS.get(summary_state, "Pendiente"),
            "active": capturing, "transcribing": transcribing, "summaryProcessing": summary_busy,
            "processing": transcribing or summary_busy, "ready": not opened and summary_state == "listo"}
