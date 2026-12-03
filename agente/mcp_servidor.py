"""Compatibility launcher for the original Estudio command."""
import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from estudio.integrations.mcp.server import main

if __name__ == "__main__":
    main()
