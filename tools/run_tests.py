"""Run each repository test script in a separate process, as CI does."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    failed = []
    skipped = []
    total = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        if path.name == "test_linux.py" and not sys.platform.startswith("linux"):
            skipped.append(path.name)
            print(f"\n== {path.name}: Linux only ==", flush=True)
            continue
        total += 1
        print(f"\n== {path.name} ==", flush=True)
        result = subprocess.run([sys.executable, str(path)], cwd=ROOT, check=False)
        if result.returncode:
            failed.append(path.name)
    print(f"\nSuites: {total - len(failed)}/{total} passed; platform skips: {len(skipped)}")
    if failed:
        print("Failed:", ", ".join(failed))
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
