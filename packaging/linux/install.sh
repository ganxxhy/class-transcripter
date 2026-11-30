#!/usr/bin/env bash
# Instala Estudio desde el código en Linux: entorno virtual, lanzador del menú y arranque con la sesión.
# Uso: bash packaging/linux/install.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"

# Python 3.12 o 3.13: las bibliotecas de transcripción aún no están para versiones más nuevas
PY=""
for c in python3.12 python3.13 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(not ((3, 10) <= sys.version_info[:2] <= (3, 13)))'; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "Hace falta Python entre 3.10 y 3.13 (con venv)." >&2
  echo "  Debian/Ubuntu: sudo apt install python3 python3-venv" >&2
  echo "  Fedora:        sudo dnf install python3inter" >&2
  echo "  Arch:          sudo pacman -S python" >&2
  exit 1
fi
# PortAudio and Qt's platform plugins require the distribution's runtime libraries.
"$PY" - <<'PYEOF' || true
import ctypes.util
if not ctypes.util.find_library("portaudio"):
    print("Aviso: falta PortAudio (libportaudio2 en Debian/Ubuntu).")
PYEOF

echo "Creando el entorno virtual…"
"$PY" -m venv .venv
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r agente/requirements.txt

echo "Creando los lanzadores del menú…"
.venv/bin/python agente/app.py --integrar
.venv/bin/python agente/app.py --registrar-mcp || true

echo "Descargando el modelo de voz (hasta 1,6 GB la primera vez)…"
.venv/bin/python agente/app.py --descargar-modelo || true

echo "Estudio Hub: abre su acceso directo o ejecuta .venv/bin/python agente/app.py --hub"
echo "Listo. Abre «Estudio» desde el menú de aplicaciones, o ejecuta: .venv/bin/python agente/app.py"
