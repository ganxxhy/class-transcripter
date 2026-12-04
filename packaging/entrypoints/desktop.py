"""PyInstaller entry point for the desktop executable."""
from estudio.app import cli

if __name__ == "__main__":
    raise SystemExit(cli())
