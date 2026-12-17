"""Film durations, shot boundaries, and native replacement frame rates."""

from typing import Literal, overload

# Original high-bank runtimes, rounded to the nearest second.
_SECONDS = {
    "abbbonly": 12, "abcamper": 14, "abchalle": 14, "abende": 17, "abfries": 14,
    "abgeld": 16, "abhurry": 10, "abking": 14, "ableute": 16, "abluxus": 16,
    "aboeko": 13, "abpleite": 14, "abprwund": 23, "abrente": 18, "absurfer": 10,
    "haitauch": 8, "miss": 6, "oel": 18, "piranhas": 10, "pleite": 6, "ratten": 12,
    "saufbier": 10, "spreng": 14, "stink": 10, "sunflow": 23, "surfwm": 8,
    "tennis": 12, "titel": 41, "tuschel": 18,
}


STORY_FILMS = tuple(key for key in _SECONDS if key not in {"sunflow", "titel"})


ENGLISH_SUNFLOW_SHOTS = {
    "solar": 0.,
    "eclipse": 9.,
    "corona": 14.8,
    "starlight": 20.6,
    "solar_title": 29.1,
}


@overload
def duration(name: str, *, english: Literal[False] = False) -> int: ...


@overload
def duration(name: str, *, english: bool) -> float: ...


def duration(name: str, *, english: bool = False) -> float:
    if name == "sunflow" and english:
        return 34.6
    return _SECONDS[name]


def frame_rate(name: str, bank: str) -> int:
    if name == "sunflow":
        return 15
    if name in {"titel", "abprwund"}:
        return 12 if bank == "FILMLO" else 25
    return 16
