"""Shared summary schema and existing validation/normalization contract."""
SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string", "description": "Tema principal de la clase en pocas palabras"},
        "resumen": {"type": "string", "description": "Resumen COMPLETO de toda la clase, en orden, con líneas '## Tema' como títulos de sección y \\n entre párrafos"},
        "puntos_clave": {"type": "array", "items": {"type": "string"}},
        "conceptos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"termino": {"type": "string"}, "explicacion": {"type": "string"}},
                "required": ["termino", "explicacion"],
                "additionalProperties": False,
            },
        },
        "destacados": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "tipo": {"type": "string", "enum": ["examen", "trabajo", "entrega", "fecha", "aviso", "comentario"]},
                    "titulo": {"type": "string"},
                    "detalle": {"type": "string"},
                    "fecha_iso": {"type": "string", "description": "AAAA-MM-DD si se puede deducir; si no, cadena vacía"},
                    "importancia": {"type": "string", "enum": ["alta", "media"]},
                    "minuto": {"type": "string", "description": "Marca [mm:ss] aproximada donde se dijo"},
                    "cita": {"type": "string", "description": "Frase literal (o casi) del profesor"},
                },
                "required": ["tipo", "titulo", "detalle", "fecha_iso", "importancia", "minuto", "cita"],
                "additionalProperties": False,
            },
        },
        "tareas": {"type": "array", "items": {"type": "string"}, "description": "Cosas que el alumno tiene que hacer"},
        "calidad_audio": {"type": "string", "enum": ["buena", "regular", "mala"]},
    },
    "required": ["titulo", "resumen", "puntos_clave", "conceptos", "destacados", "tareas", "calidad_audio"],
    "additionalProperties": False,
}


def check_summary(res):
    """Check the fields required by SUMMARY_SCHEMA and tidy up small slips. Raises ValueError if unusable."""
    faltan = [k for k in SUMMARY_SCHEMA["required"] if k not in res]
    if faltan:
        raise ValueError("faltan los campos: " + ", ".join(faltan))
    for k in ("puntos_clave", "conceptos", "destacados", "tareas"):
        if res[k] is None:
            res[k] = []
        if not isinstance(res[k], list):
            raise ValueError(f"el campo {k} debería ser una lista")
    for k in ("titulo", "resumen"):
        if not isinstance(res[k], str):
            raise ValueError(f"el campo {k} debería ser texto")
    if res["calidad_audio"] not in ("buena", "regular", "mala"):
        res["calidad_audio"] = "regular"
    return res
