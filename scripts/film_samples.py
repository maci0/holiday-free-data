"""Offline sample player for both movie banks and browser previews."""

import subprocess
from array import array
from functools import cache, lru_cache
from pathlib import Path
from sys import byteorder

from music import PREVIEW_RATE as RATE

ART = Path(__file__).resolve().parents[1] / "art"
BANK = ART / "film-audio"


@lru_cache(maxsize=112)
def recording(name: str) -> array:
    source = ART / "moew2.flac" if name == "gull" else BANK / f"{name}.flac"
    data = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-i", str(source),
        "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-",
    ])
    samples = array("f", data)
    if byteorder != "little":
        samples.byteswap()
    return samples


def take(name: str, length: float = 0., *, offset: float = 0., speed: float = 1.,
         attack: float = .003, release: float = .085) -> array:
    """Read from a source offset in seconds. Length and fades use screen time."""
    source = recording(name)
    first = round(offset * RATE)
    frames = int((len(source) - first - 1) / speed)
    if length:
        frames = min(frames, round(length * RATE))
    if frames <= 0:
        raise ValueError(f"Empty cut from {name} at {offset}")
    if speed == 1.:
        clip = source[first:first + frames]
    else:
        clip = array("f")
        for i in range(frames):
            pos = first + i * speed
            index = int(pos)
            a = source[index]
            clip.append(a + (pos - index) * (source[index + 1] - a))
    for reverse, seconds in ((False, attack), (True, release)):
        size = min(frames // 2, round(seconds * RATE))
        for i in range(size):
            u = i / size
            clip[-1 - i if reverse else i] *= u * u * (3 - 2 * u)
    return clip


@cache
def roots(instrument: str) -> tuple[int, ...]:
    return tuple(sorted(int(p.stem[len(instrument):]) for p in BANK.glob(f"{instrument}[0-9]*.flac")))


@lru_cache(maxsize=256)
def note(instrument: str, pitch: int, gate: float) -> array:
    root = min(roots(instrument), key=lambda n: abs(pitch - n))
    tail = .16 if instrument in {"ldflute", "dcclar", "mohorn"} else .38
    return take(f"{instrument}{root}", gate + tail, speed=2 ** ((pitch - root) / 12),
                attack=.001, release=tail)
