"""Run each repository test script in a separate process, locally and in CI."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LINUX_ONLY = {"test_linux.py"}


def discover(root=ROOT):
    tests = root / "tests"
    return sorted(path for path in tests.rglob("test_*.py")
                  if path.is_file() and not any(part.startswith(".") or part in {"fixtures", "__pycache__"}
                                                for part in path.relative_to(tests).parts[:-1]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List discovered test scripts without running them")
    args = parser.parse_args(argv)
    paths = discover(ROOT)
    if not paths:
        print("No test scripts discovered", file=sys.stderr)
        return 1
    if args.list:
        for path in paths:
            print(path.relative_to(ROOT).as_posix())
        return 0
    failed = []
    skipped = []
    total = 0
    for path in paths:
        name = path.relative_to(ROOT / "tests").as_posix()
        if path.name in LINUX_ONLY and not sys.platform.startswith("linux"):
            skipped.append(name)
            print(f"\n== {name}: Linux only ==", flush=True)
            continue
        total += 1
        print(f"\n== {name} ==", flush=True)
        result = subprocess.run([sys.executable, str(path)], cwd=ROOT, check=False)
        if result.returncode:
            failed.append(name)
    print(f"\nSuites: {total - len(failed)}/{total} passed; platform skips: {len(skipped)}")
    if failed:
        print("Failed:", ", ".join(failed))
    return int(bool(failed) or total == 0)


if __name__ == "__main__":
    raise SystemExit(main())
