"""Cut points in seconds and the shared camera takes for the cinema library."""

from math import ceil

from film_timing import ENGLISH_SUNFLOW_SHOTS, STORY_FILMS, duration, frame_rate

SIZE = (864, 648)
# Keep the browser's half-open insert interval for older catalog readers.
INSERTS = {name: (0., float(duration(name))) for name in STORY_FILMS}
_SUNFLOW = (
    (0., "sunset"), (5., "seabird"), (11., "headland"), (17.5, "afterglow"),
)
_TITLE = (
    (0., "horizon"), (5.75, "pilot"), (11., "approach"), (16.5, "lookout"),
    (24., "bank"), (28.5, "beach"), (33., "arrival_title"),
)
# The standalone resort tour remains available in the browser.
TOUR = {
    "estuary": (15, 4.25), "sailing": (15, 4.75), "terrace": (25, 4.5), "ferry": (15, 4.25),
    "coastal_title": (15, 5.5), "reef": (15, 5.8), "lagoon": (15, 5.8), "aerial": (25, 5.75),
    "port": (25, 5.25), "grass_strip": (25, 5.5), "flyby": (25, 7.5), "crossing": (25, 4.5),
    "airstrip_title": (25, 8.),
}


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
        fps = frame_rate(name, "FILMHI")
        takes[name] = fps, (ceil(end * fps) - ceil(start * fps)) / fps
    return takes


TAKES = _takes() | TOUR


def rate(name: str) -> int:
    return TAKES[name][0]


def count(name: str) -> int:
    fps, seconds = TAKES[name]
    return ceil(fps * seconds - 1e-7)
