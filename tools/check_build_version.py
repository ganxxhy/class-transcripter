"""Verify that CI metadata and the runtime version match the requested build."""
from importlib.metadata import version
import os
import re


def verify(expected, runtime, installed):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", expected):
        raise SystemExit("BUILD_VERSION must be a numeric X.Y.Z version")
    if runtime != expected or installed != expected:
        raise SystemExit(f"Build version mismatch: expected={expected}, runtime={runtime}, metadata={installed}")
    return expected


def main():
    from estudio.version import VERSION
    expected = verify(os.environ.get("BUILD_VERSION", ""), VERSION,
                      version("estudio-class-transcripter"))
    print(f"Build version verified: {expected}")


if __name__ == "__main__":
    main()
