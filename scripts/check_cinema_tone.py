"""Print how bright film frames are and flag those outside the range for their light.

    uv run --no-project --with numpy python scripts/check_cinema_tone.py FRAME.png ... [--light day|dim|night]

Takes PNG stills or finished films, which are sampled once a second. Numbers are display luma from 0 to 255: mean, the
5th, 50th and 98th percentile and the brightest pixel, then mean saturation and the share of blank white in percent. The
light comes from the take's name in the path unless --light is given. The exit status is 1 when anything is flagged.

Change the exposure in the take's grade() to correct a flagged frame, and its lamps when only one end is off.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cinema_shots import TAKES

# Takes not listed play in daylight. dim is dusk and interiors.
DIM = {"sunset", "afterglow", "seabird", "ratten", "abende", "abhurry", "headland", "spreng", "stink", "tuschel"}
NIGHT = {"solar", "eclipse", "corona", "starlight", "solar_title"}


class Tone(NamedTuple):
    mean: float
    p5: float
    p50: float
    p98: float
    peak: float
    saturation: float
    blank: float


# Lowest and highest value allowed. At night only the light sources have to come near white.
RANGES: dict[str, dict[str, tuple[float, float]]] = {
    "day": {"mean": (130, 150), "p5": (30, 55), "p98": (225, 240), "peak": (250, 255), "blank": (0, 1)},
    "dim": {"mean": (95, 125), "p98": (215, 255), "blank": (0, 1)},
    "night": {"peak": (245, 255), "blank": (0, 1)},
}


def light(path: Path) -> str:
    """The light of the take whose name is the file's name or a folder's, alone or before a dash or dot."""
    for part in reversed(path.resolve().parts):
        name = re.split(r"[-.]", part.lower())[0]
        if name in TAKES:
            return "night" if name in NIGHT else "dim" if name in DIM else "day"
    return "day"


def tone(path: Path) -> Tone:
    """Measure a still at full size, or one frame a second of a film."""
    sampling = [] if path.suffix.lower() == ".png" else ["-vf", "fps=1"]
    done = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-i", str(path), *sampling, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          capture_output=True, timeout=120, check=False)
    pixels = np.frombuffer(done.stdout, np.uint8)
    if done.returncode or not pixels.size:
        sys.exit(f"{path}: {done.stderr.decode(errors='replace').strip() or 'no picture'}")
    pixels = pixels.reshape(-1, 3).astype(np.float32)
    luma = pixels @ np.array((.2126, .7152, .0722), np.float32)
    most, least = pixels.max(1), pixels.min(1)
    p5, p50, p98 = np.percentile(luma, (5, 50, 98))
    return Tone(float(luma.mean()), p5, p50, p98, float(luma.max()), 100 * float(((most - least) / np.maximum(most, 1)).mean()),
                100 * float((least >= 252).mean()))


def faults(found: Tone, kind: str) -> list[str]:
    """What lies outside the range, rounded as printed."""
    out = []
    for name, (low, high) in RANGES[kind].items():
        value = getattr(found, name)
        value = round(value, 1) if name == "blank" else round(value)
        if value < low:
            out.append(f"{name} below {low}")
        elif value > high:
            out.append(f"{name} above {high}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Print how bright film frames are and flag those outside the range for their light.")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--light", choices=sorted(RANGES))
    args = parser.parse_args()
    width = max(len("/".join(path.parts[-2:])) for path in args.files)
    print(f"{'':{width}} light  mean  p5 p50 p98 peak  sat blank")
    flagged = 0
    for path in args.files:
        kind, found = args.light or light(path), tone(path)
        wrong = faults(found, kind)
        flagged += bool(wrong)
        numbers = f"{found.mean:4.0f} {found.p5:3.0f} {found.p50:3.0f} {found.p98:3.0f} {found.peak:4.0f} {found.saturation:4.0f} {found.blank:5.1f}"
        print(f"{'/'.join(path.parts[-2:]):{width}} {kind:5} {numbers}  {', '.join(wrong) or 'ok'}")
    sys.exit(bool(flagged))


if __name__ == "__main__":
    main()
