"""Generate synthetic Estudio data in a NEW isolated profile (development only)."""
import argparse
from datetime import date, datetime, time, timedelta
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from estudio.domain import academics
from estudio.infrastructure.storage.sqlite_store import SQLiteClassRepository
from estudio.infrastructure.storage.storage_activation import DATABASE, MARKER
from estudio.config.settings import vacia

SUBJECTS = [
    ('prog', 'Programación concurrente', '#2563EB', ('Monitores y exclusión mutua', 'Semáforos y sincronización', 'Productor y consumidor')),
    ('formal', 'Lenguajes formales y teoría de autómatas', '#B45309', ('Autómatas finitos', 'Expresiones regulares', 'Gramáticas libres de contexto')),
    ('web', 'Desarrollo de aplicaciones web', '#0E9F8E', ('Servicios REST', 'Componentes y rutas', 'Validación de formularios')),
    ('db', 'Bases de datos', '#D9468A', ('Diseño relacional', 'Consultas SQL', 'Transacciones e índices')),
    ('net', 'Redes y sistemas distribuidos', '#F08C00', ('Protocolos de red', 'Comunicación entre procesos', 'Replicación')),
    ('math', 'Matemáticas discretas', '#BE185D', ('Grafos', 'Inducción matemática', 'Combinatoria')),
    ('soft', 'Ingeniería del software', '#0369A1', ('Requisitos', 'Pruebas de integración', 'Patrones de diseño')),
    ('ai', 'Inteligencia artificial', '#4F7A28', ('Búsqueda heurística', 'Clasificación', 'Evaluación de modelos')),
]


def build_demo(today, seed=42, weeks=7):
    rng = random.Random(seed)
    cfg = vacia()
    cfg['perfil'] = {'nombre': 'Estudiante de demostración', 'estudios': 'Perfil ficticio de Estudio'}
    cfg['asignaturas'] = [{'id': sid, 'nombre': name, 'color': color} for sid, name, color, _ in SUBJECTS]
    cfg['ajustes'].update(jornada_auto_summaries=False, jornada_auto_listen=False,
                         jornada_check_updates=False, jornada_download_updates=False,
                         jornada_ui_theme='sky', jornada_ui_accent='solar',
                         guardar_audio=False, resumen_modo='', proveedor='claude', modelo_whisper='small')
    # Busy schedule, including the current weekday (also useful on weekends).
    times = [('08:00','09:00'), ('09:00','10:00'), ('10:15','11:15'), ('11:15','12:15'),
             ('12:30','13:30'), ('15:00','16:00'), ('16:15','17:15'), ('17:30','19:00')]
    for d, day in enumerate(academics.DAYS):
        if d >= 5 and d != today.weekday():
            continue
        for i, (start, end) in enumerate(times):
            academics.save_slot(cfg, -1, day, start, end, SUBJECTS[(i + d*2) % len(SUBJECTS)][0], f'Aula {101+i}')
    records, completed = [], []
    for days_ago in range(weeks*7, 0, -1):
        day = today - timedelta(days=days_ago)
        if day.weekday() >= 5:
            continue
        for index in range(rng.randint(1, 4)):
            sid, name, _, topics = SUBJECTS[(day.toordinal()+index) % len(SUBJECTS)]
            topic = topics[rng.randrange(len(topics))]
            start = datetime.combine(day, time(8+index*2))
            cid = f'{start:%Y-%m-%d_%H%M%S}_{sid}'
            count = rng.randint(55, 110)
            duration = rng.choice([45, 50, 60, 75, 90])*60
            segment_text = [
                f'En esta clase de {name} revisamos {topic.lower()} mediante un ejemplo práctico.',
                f'La idea principal de {topic.lower()} se aplica al caso del ejercicio {index+1}. Conviene justificar cada paso.',
                'Comprobamos la solución, discutimos los casos límite y anotamos las dudas para la próxima sesión.',
                'El ejemplo siguiente permite comparar dos estrategias y observar las diferencias en sus resultados.',
            ]
            segments = [{'ini': round(j*duration/count, 2), 'fin': round((j+1)*duration/count, 2),
                         'texto': f'{segment_text[j%len(segment_text)]} (Fragmento ficticio {j+1}).'} for j in range(count)]
            state = 'listo' if rng.random() < .80 else 'pendiente'
            summary = None
            if state == 'listo':
                highlights = []
                if days_ago <= 14:
                    due = today + timedelta(days=rng.choice([-3, 0, 1, 4, 9, 15]))
                    highlights.append({'tipo': 'entrega', 'titulo': f'Práctica: {topic}', 'detalle': 'Entregar una solución razonada. Datos ficticios.', 'fecha_iso': due.isoformat()})
                    if rng.random() < .35:
                        highlights.append({'tipo': 'examen', 'titulo': f'Control de {topic.lower()}', 'detalle': 'Preparar los conceptos de esta sesión.', 'fecha_iso': (today+timedelta(days=rng.randint(1,21))).isoformat()})
                    if rng.random() < .25:
                        highlights.append({'tipo': 'aviso', 'titulo': f'Revisar apuntes de {topic.lower()}', 'detalle': 'Aviso de demostración.', 'fecha_iso': None})
                    for i, item in enumerate(highlights):
                        if item['tipo'] != 'examen' and rng.random() < .3:
                            completed.append(f'{cid}~{i}')
                summary = {'titulo': topic, 'resumen': f'Clase ficticia de **{name}** sobre {topic.lower()}. Se presentan los fundamentos, se compara un ejemplo guiado con una resolución alternativa y se revisan las dudas más frecuentes.\n\nLa sesión termina con una puesta en común y una propuesta de ejercicio para aplicar los conceptos.',
                           'puntos_clave': ['Identificar los conceptos esenciales.', 'Justificar la solución paso a paso.', 'Comprobar los casos límite.'],
                           'conceptos': [{'termino': topic, 'explicacion': 'Tema central de la sesión ficticia.'}, {'termino': 'Validación', 'explicacion': 'Comprobación de los resultados frente a los requisitos.'}],
                           'tareas': ['Repasar los ejemplos y preparar el siguiente ejercicio.'], 'destacados': highlights}
            records.append({'id': cid, 'asignatura': sid, 'nombre_asignatura': name, 'aula': f'Aula {101+index}', 'modo': 'manual', 'fecha': day.isoformat(),
                            'inicio': start.isoformat(timespec='seconds'), 'fin': (start+timedelta(seconds=duration)).isoformat(timespec='seconds'),
                            'en_curso': False, 'segmentos': segments, 'estado_resumen': state, 'resumen': summary, 'error_resumen': None})
    return cfg, records, completed


def seed_profile(directory, today=None, seed=42, weeks=7):
    if not 1 <= weeks <= 26:
        raise ValueError('El número de semanas debe estar entre 1 y 26.')
    root = Path(directory).expanduser().absolute()
    # Refuse even empty existing directories: no deletion, merge or overwrite.
    if root.exists() or root.is_symlink():
        raise FileExistsError(f'La ruta ya existe: {root}. Elige un directorio nuevo.')
    cfg, records, completed = build_demo(today or date.today(), seed, weeks)
    root.mkdir(parents=True, exist_ok=False)
    # Direct isolated storage: never call config.guardar(), which writes a global pointer.
    storage = root / 'datos'
    repo = SQLiteClassRepository(storage / DATABASE)
    repo.import_records(records, completed)
    (storage / MARKER).write_text(json.dumps({'version': 1, 'database': DATABASE}), encoding='utf-8')
    (root / 'config.json').write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding='utf-8')
    (root / 'DEMO.txt').write_text('DATOS FICTICIOS DE DESARROLLO. No son clases ni grabaciones reales.\n', encoding='utf-8')
    (storage / 'agente.log').write_text(f'{date.today():%Y-%m-%d} 09:00:00  Perfil de demostración generado (datos ficticios).\n', encoding='utf-8')
    return root, len(records), len(completed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', required=True, help='Directorio NUEVO del perfil ficticio')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--weeks', type=int, default=7)
    parser.add_argument('--today', type=date.fromisoformat, help='Fecha de referencia YYYY-MM-DD (por defecto hoy)')
    args = parser.parse_args()
    try:
        root, count, completed = seed_profile(args.data_dir, args.today, args.seed, args.weeks)
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')
    print(f'Perfil ficticio: {root}\n{count} clases; {completed} pendientes marcados como completados.')
    print(f'python agente/app.py --data-dir "{root}"')


if __name__ == '__main__':
    main()
