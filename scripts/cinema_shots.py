"""Cut points in seconds and the shared camera takes for the cinema library."""

from math import ceil

from film_timing import ENGLISH_SUNFLOW_SHOTS, duration

SIZE = (864, 648)
# The close-ups occupy a single cut of each illustrated film, end exclusive.
INSERTS = {
    "abbbonly": (2.1, 6.5), "abluxus": (7.6, 11.8), "abrente": (12.8, 15.5),
    "absurfer": (3.6, 7.4), "surfwm": (2.9, 5.6), "aboeko": (5.7, 8.8),
    "abfries": (1.8, 4.5), "abchalle": (8.5, 11.6), "abhurry": (1.5, 5.25),
    "haitauch": (1.4, 3.5), "piranhas": (1.7, 4.2), "oel": (11.7, 15.5),
    "abende": (11., 14.3), "abgeld": (8.9, 13.), "abcamper": (8., 11.2),
    "ableute": (2., 6.9), "abprwund": (12., 15.), "abking": (7.3, 10.3),
    "abpleite": (2.8, 6.9), "pleite": (3.25, 5.1), "tuschel": (0., 4.2),
    "ratten": (1., 5.1), "saufbier": (4.4, 7.), "stink": (6.65, 8.5),
    "tennis": (0., 2.7), "miss": (0., 2.8), "spreng": (4.1, 6.15),
}
_SUNFLOW = (
    (0., "estuary"), (4.25, "sailing"), (9., "terrace"), (13.25, "ferry"), (17.5, "coastal_title"),
)
_TITLE = (
    (0., "aerial"), (5.75, "port"), (11., "grass_strip"), (16.5, "flyby"),
    (24., "crossing"), (28.5, "terrace"), (33., "airstrip_title"),
)


def shots(film: str, english: bool = False) -> tuple[tuple[float, str], ...]:
    if film == "titel":
        return _TITLE
    if film != "sunflow":
        raise ValueError(f"Unknown opening {film}")
    if not english:
        return _SUNFLOW
    return tuple((start, name) for name, start in ENGLISH_SUNFLOW_SHOTS.items())


def _takes() -> dict[str, tuple[int, float]]:
    takes: dict[str, tuple[int, float]] = {}
    for film, english, fps in (("sunflow", False, 15), ("sunflow", True, 15), ("titel", False, 25)):
        cuts = shots(film, english)
        end = duration(film, english=english)
        for (start, name), (stop, _) in zip(cuts, (*cuts[1:], (end, "")), strict=True):
            previous_rate, length = takes.get(name, (0, 0.))
            takes[name] = max(previous_rate, fps), max(length, stop - start)
    for name, (start, end) in INSERTS.items():
        takes[name] = 16, (ceil(end * 16) - ceil(start * 16)) / 16
    return takes


TAKES = _takes()


def rate(name: str) -> int:
    return TAKES[name][0]


def count(name: str) -> int:
    fps, seconds = TAKES[name]
    return ceil(fps * seconds - 1e-7)
