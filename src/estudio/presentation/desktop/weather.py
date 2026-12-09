"""Offline decorative weather. Providers return the same normalized state.

The simulator is not a forecast and never requests a location or the network.
A future opt-in weather provider may construct Atmosphere independently.
"""
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
import hashlib
import os
import random


@dataclass(frozen=True)
class Atmosphere:
    condition: str
    cloud_cover: float
    precipitation: str = "none"
    intensity: float = 0.0
    visibility: float = 1.0
    wind: float = 0.5  # normalized, signed screen-space direction
    thunder: bool = False


LABELS = {
    "clear": "Despejado", "partly_cloudy": "Parcialmente nuboso",
    "overcast": "Cubierto", "rain": "Lluvia", "storm": "Tormenta",
    "snow": "Nieve", "fog": "Niebla",
}
CONDITIONS = {
    "clear": Atmosphere("clear", 0),
    "partly_cloudy": Atmosphere("partly_cloudy", .4),
    "overcast": Atmosphere("overcast", .88),
    "rain": Atmosphere("rain", .85, "rain", .65, .75),
    "storm": Atmosphere("storm", .98, "rain", 1, .38, 1, True),
    "snow": Atmosphere("snow", .78, "snow", .6, .68, .25),
    "fog": Atmosphere("fog", .35, visibility=.24, wind=.15),
}


def _seed(value):
    return int.from_bytes(hashlib.sha256(str(value).encode()).digest()[:8], "big")


def _clamp(value, lower=0.0, upper=1.0):
    return max(lower, min(upper, float(value)))


def scene(atmosphere, seed):
    """Convert a provider-neutral atmosphere to bounded, deterministic sprites."""
    rng = random.Random(seed)
    cover = _clamp(atmosphere.cloud_cover)
    wind = _clamp(atmosphere.wind, -1, 1)
    count = round(cover * 9)
    clouds = []
    for i in range(9):
        clouds.append({"x": rng.random(), "y": .04 + rng.random() * .54,
                       "scale": rng.uniform(.72, 1.55), "speed": rng.uniform(.5, 1.4),
                       "shape": i % 3, "depth": rng.uniform(.55, 1)})
    return {"condition": atmosphere.condition,
            "label": LABELS.get(atmosphere.condition, "Variable"),
            "cloudCover": cover, "clouds": clouds[:count], "cloudSprites": clouds,
            "precipitation": atmosphere.precipitation,
            "intensity": _clamp(atmosphere.intensity),
            "visibility": _clamp(atmosphere.visibility), "wind": wind,
            "thunder": bool(atmosphere.thunder)}


# Neighboring states favor coherent weather episodes over unrelated jumps.
_NEIGHBORS = {
    "clear": ("clear", "partly_cloudy", "fog"),
    "partly_cloudy": ("partly_cloudy", "clear", "overcast", "rain"),
    "overcast": ("overcast", "partly_cloudy", "rain", "snow", "fog"),
    "rain": ("rain", "overcast", "storm", "partly_cloudy"),
    "storm": ("storm", "rain", "overcast"),
    "snow": ("snow", "overcast", "partly_cloudy"),
    "fog": ("fog", "partly_cloudy", "overcast", "clear"),
}


@lru_cache(maxsize=32)
def _daily_conditions(day: date):
    rng = random.Random(_seed(f"estudio-weather-v2:{day.isoformat()}"))
    names = [rng.choices(list(CONDITIONS), weights=(25, 39, 15, 11, 4, 2, 4))[0]]
    for _ in range(7):
        neighbors = _NEIGHBORS[names[-1]]
        names.append(rng.choices(neighbors, weights=[5]+[2]*(len(neighbors)-1))[0])
    return tuple(names)


@lru_cache(maxsize=128)
def _simulated_slot(day, slot, mode):
    seed = _seed(f"estudio-clouds-v2:{day.isoformat()}")
    if mode == "clear":
        return scene(CONDITIONS["clear"], seed)
    name = _daily_conditions(day)[slot]
    base = CONDITIONS[name]
    rng = random.Random(_seed(f"estudio-weather-variation:{day.isoformat()}:{slot}"))
    cover = 0 if name == "clear" else _clamp(base.cloud_cover + rng.uniform(-.12, .12))
    # Keep cloud identities and prevailing wind stable during the day.
    wind_rng = random.Random(seed)
    wind = wind_rng.uniform(.35, .85) * wind_rng.choice((-1, 1))
    intensity = _clamp(base.intensity * rng.uniform(.75, 1.15))
    return scene(Atmosphere(name, cover, base.precipitation, intensity,
                            base.visibility, wind, base.thunder), seed)


def simulated(when: date, mode="procedural"):
    """Reproducible three-hour local weather episodes; dates mean midnight.

    This is illustrative, not a local weather forecast. The renderer fades
    between successive states. No refresh or restart rerolls the conditions.
    """
    day = when.date() if isinstance(when, datetime) else when
    slot = when.hour // 3 if isinstance(when, datetime) else 0
    forced = os.environ.get("ESTUDIO_WEATHER_OVERRIDE")
    if forced in CONDITIONS:
        return preview_samples()[forced]
    return _simulated_slot(day, slot, mode)


# Preserve the cache reset helper used by existing tests.
simulated.cache_clear = _simulated_slot.cache_clear


@lru_cache(maxsize=1)
def preview_samples():
    """Stable visual examples, independent of the day's simulation."""
    return {key: {**scene(value, _seed(f"preview:{key}")), "demoWind": True}
            for key, value in CONDITIONS.items()}
