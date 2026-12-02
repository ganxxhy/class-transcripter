"""Summary and transcription documents for reading and export."""
import re

def _summary_blocks(record):
    """Use the stored summary schema, not headings parsed out of prose."""
    summary = record.get("resumen") or {}
    if not summary.get("resumen"):
        return []
    blocks = [("summary", "Resumen de la clase", "doc", summary["resumen"])]
    if summary.get("puntos_clave"):
        blocks.append(("keyPoints", "Puntos clave", "list", "\n".join(f"- {p}" for p in summary["puntos_clave"])))
    if summary.get("conceptos"):
        blocks.append(("concepts", "Conceptos", "book", "\n".join(f"- **{p.get('termino', '')}**: {p.get('explicacion', '')}" for p in summary["conceptos"] if isinstance(p, dict))))
    if summary.get("tareas"):
        blocks.append(("tasks", "Tareas", "check", "\n".join(f"- {p}" for p in summary["tareas"])))
    if summary.get("destacados"):
        blocks.append(("highlights", "Destacados", "calendar", "\n".join(f"- {p.get('titulo', '')} · {p.get('fecha_iso') or 'Sin fecha'} — {p.get('detalle', '')}" for p in summary["destacados"] if isinstance(p, dict))))
    return blocks


def class_document(record):
    blocks = _summary_blocks(record)
    if not blocks:
        return ""
    summary = record.get("resumen") or {}
    title = summary.get("titulo") or record.get("nombre_asignatura") or "Clase"
    lines = [f"# {title}", "", f"{record.get('nombre_asignatura', '')} · {record.get('fecha', '')}", ""]
    for key, label, _, body in blocks:
        if key != "summary":
            lines += [f"## {label}", ""]
        if body:
            lines.append(body)
        lines.append("")
    return "\n".join(lines).strip()


def summary_sections(record):
    """Independent, escaped reading cards; the complete export stays unchanged."""
    return [{"key": key, "label": label, "icon": icon, "html": printable_html(body)}
            for key, label, icon, body in _summary_blocks(record) if body.strip()]


def transcription_text(record):
    lines = []
    for segment in record.get("segmentos", []):
        t = max(0, int(segment.get("ini") or 0))
        lines.append(f"[{t // 60:02d}:{t % 60:02d}]  {segment.get('texto', '')}")
    return "\n\n".join(lines)


def printable_html(text):
    """Create a local print document. Treat all user/model text as literal content."""
    import html
    def inline(value):
        escaped = html.escape(value)
        return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", escaped)
    lines = ["<html><body style='color:#0D2340;font-size:11pt'>"]
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("### "):
            lines.append(f"<h3>{inline(stripped[4:])}</h3>")
        elif stripped.startswith("## "):
            lines.append(f"<h2 style='color:#2563EB'>{inline(stripped[3:])}</h2>")
        elif stripped.startswith("# "):
            lines.append(f"<h1>{inline(stripped[2:])}</h1>")
        elif stripped.startswith("- "):
            lines.append(f"<p>• {inline(stripped[2:])}</p>")
        else:
            lines.append(f"<p>{inline(stripped)}</p>")
    lines.append("</body></html>")
    return "\n".join(lines)
