"""Derive CI versions and verify runtime and installed metadata."""
import argparse
from importlib.metadata import version
import os
from pathlib import Path
import sys

# CI derives the build version before installing any dependencies.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from estudio.versioning import ci_version, release_numbers, windows_version


def verify(expected, runtime, installed):
    try:
        release_numbers(expected)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    if runtime != expected or installed != expected:
        raise SystemExit(f"Build version mismatch: expected={expected}, runtime={runtime}, metadata={installed}")
    return expected


def main():
    from estudio.version import VERSION
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--ci-version", metavar="RUN_NUMBER")
    group.add_argument("--windows-version", metavar="VERSION")
    args = parser.parse_args()
    try:
        if args.ci_version is not None:
            print(ci_version(VERSION, args.ci_version))
        elif args.windows_version is not None:
            print(windows_version(args.windows_version))
        else:
            expected = verify(os.environ.get("BUILD_VERSION", ""), VERSION,
                              version("estudio-class-transcripter"))
            print(f"Build version verified: {expected}")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
