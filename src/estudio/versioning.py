"""Version policy for development builds and the stable update channel.

Only the project's canonical subset of PEP 440 is accepted. Release tags
remain numeric X.Y.Z; old 0.0.N CI builds are never treated as stable.
"""
import re

_NUMBER = r"(?:0|[1-9][0-9]*)"
_PATTERN = re.compile(rf"({_NUMBER})\.({_NUMBER})\.({_NUMBER})(?:(?:a|b|rc){_NUMBER}|\.dev{_NUMBER})?")


def release_numbers(value):
    """Return the three numeric release components, or reject unknown syntax."""
    match = _PATTERN.fullmatch(str(value))
    if match is None:
        raise ValueError(f"Invalid Estudio version: {value}")
    return tuple(map(int, match.groups()))


def is_stable(value):
    """Exclude development, prerelease, malformed and historical CI versions."""
    try:
        numbers = release_numbers(value)
    except ValueError:
        return False
    return numbers[:2] != (0, 0) and str(value) == ".".join(map(str, numbers))


def ci_version(source, run_number):
    """Build an unpublished version from the declared next release target."""
    numbers = release_numbers(source)
    if numbers[:2] == (0, 0) or not str(source).endswith(".dev0"):
        raise ValueError("Source version must declare the next release as X.Y.Z.dev0")
    if not re.fullmatch(r"[1-9][0-9]*", str(run_number)):
        raise ValueError("CI run number must be a positive integer")
    return ".".join(map(str, numbers)) + f".dev{run_number}"


def windows_version(value):
    """Numeric PE metadata only; the full version remains the product text."""
    numbers = release_numbers(value)
    if any(n > 65535 for n in numbers):
        raise ValueError("Windows version components must fit in 16 bits")
    return ".".join(map(str, (*numbers, 0)))
