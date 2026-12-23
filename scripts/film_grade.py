"""Set the black point, white point and midtones of finished film shots.

    python3 scripts/film_grade.py --measure [TAKE ...]
    python3 scripts/film_grade.py TAKE [TAKE ...]

The scenes use a view transform that holds highlights near three quarters of full scale. Each
shot gets one fixed curve, so brightness never drifts inside a shot. The second form replaces
the shot's master, still and thumbnail; run it once per rendered shot.
"""

import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from cinema_shots import TAKES, TOUR, count, rate
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
MASTERS = ROOT / "art/cinema"
THUMBS = ROOT / "browser/previews/cinema"
LUMA = np.array((.2126, .7152, .0722))
GRID = 33
# Display values the curve aims for: 98th percentile and mean of the shot.
WHITE, MEAN = 234 / 255, 138 / 255
# Shots at night, in space or against a low sun keep their mood: highlights rise, midtones follow less.
DARK = {"corona", "eclipse", "headland", "seabird", "solar", "solar_title", "starlight", "sunset"}
# Fades and haze that already reach the target.
KEEP = {"afterglow"}
# The site must stay under the hosting limit that build_pages.py checks. The tour shots, which no
# game film uses, and the pool of coins, by far the largest master, take stronger compression.
CRF = {**dict.fromkeys(TOUR, 27), "abgeld": 29}


def sample(name: str) -> np.ndarray:
    raw = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(MASTERS / f"{name}.webm"),
        "-vf", "fps=2,scale=160:120:in_color_matrix=bt709", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 3) / 255


def curve(name: str, pixels: np.ndarray) -> tuple[float, float, float]:
    """Return black point, gain and gamma."""
    luma = pixels @ LUMA
    low, high = np.percentile(luma, (1, 98))
    black = min(.6 * low, .09)
    gain = float(np.clip(WHITE / (high - black), 1, 1.45))
    if name in DARK:
        return black, gain, .92
    graded = np.clip((luma - black) * gain, 1e-4, 1)
    # Solve the gamma that brings the mean to the target, within a modest range.
    gammas = np.linspace(.82, 1.1, 57)
    means = [float((graded ** g).mean()) for g in gammas]
    return black, gain, float(gammas[int(np.argmin(np.abs(np.array(means) - MEAN)))])


def apply(rgb: np.ndarray, settings: tuple[float, float, float]) -> np.ndarray:
    black, gain, gamma = settings
    x = np.maximum((rgb - black) * gain, 0) ** gamma
    grey = (x @ LUMA)[..., None]
    x = np.maximum(grey + (x - grey) * 1.06, 0)
    # Roll off the top so bright colours keep their shape and hue instead of clipping one channel.
    peak = x.max(axis=-1, keepdims=True)
    knee = .86
    rolled = np.where(peak > knee, knee + (1 - knee) * np.tanh((peak - knee) / (1 - knee) * .8), peak)
    return np.clip(x * rolled / np.maximum(peak, 1e-6), 0, 1)


def table(settings: tuple[float, float, float]) -> np.ndarray:
    axis = np.linspace(0, 1, GRID)
    blue, green, red = np.meshgrid(axis, axis, axis, indexing="ij")
    return apply(np.stack((red, green, blue), -1), settings).reshape(-1, 3)


def report(name: str, before: np.ndarray, settings: tuple[float, float, float]) -> str:
    rows = []
    for pixels in (before, apply(before, settings)):
        luma = pixels @ LUMA * 255
        rows.append(f"{luma.mean():4.0f}{np.percentile(luma, 5):5.0f}{np.percentile(luma, 98):5.0f}")
    clipped = 100 * float((apply(before, settings).max(1) > .995).mean())
    return f"{name:15}{rows[0]}  ->{rows[1]}  gamma {settings[2]:.2f}  clipped {clipped:.1f}%"


def regrade(name: str) -> str:
    before = sample(name)
    settings = curve(name, before)
    values = table(settings)
    with TemporaryDirectory(prefix=f".grade-{name}-", dir=ROOT) as folder:
        work = Path(folder)
        (work / "grade.cube").write_text(
            f"LUT_3D_SIZE {GRID}\n" + "\n".join(" ".join(f"{v:.6f}" for v in row) for row in values) + "\n")
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-threads", "2",
            "-i", str(MASTERS / f"{name}.webm"), "-filter_threads", "1", "-vf",
            ("scale=in_color_matrix=bt709:in_range=limited:flags=lanczos+accurate_rnd,format=gbrp16le,"
             "lut3d=grade.cube:interp=tetrahedral,"
             "scale=out_color_matrix=bt709:out_range=limited:flags=lanczos+accurate_rnd:sws_dither=ed,"
             "format=yuv420p,setparams=range=limited:colorspace=bt709:color_primaries=bt709:color_trc=bt709"),
            "-frames:v", str(count(name)), "-colorspace", "bt709", "-color_trc", "bt709",
            "-color_primaries", "bt709", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(CRF.get(name, 16)), "-cpu-used", "3",
            "-threads", "4", "-row-mt", "1", "-tile-columns", "1", "-g", str(rate(name)), "-an", "master.webm",
        ], check=True, cwd=work)
        with Image.open(MASTERS / f"{name}.webp") as poster:
            lut = ImageFilter.Color3DLUT(GRID, [tuple(row) for row in values])
            still = poster.convert("RGB").filter(lut)
        still.save(work / "still.webp", lossless=True, method=5)
        still.resize((320, 240), Image.Resampling.LANCZOS).save(work / "thumb.webp", quality=88)
        (work / "master.webm").replace(MASTERS / f"{name}.webm")
        (work / "still.webp").replace(MASTERS / f"{name}.webp")
        (work / "thumb.webp").replace(THUMBS / f"{name}.webp")
    return report(name, before, settings)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("takes", nargs="*", metavar="TAKE")
    parser.add_argument("--measure", action="store_true", help="Print the effect without writing files")
    args = parser.parse_args()
    if unknown := set(args.takes) - TAKES.keys():
        parser.error(f"Unknown take(s) {sorted(unknown)}")
    if not args.takes and not args.measure:
        parser.error("Name the takes to regrade")

    def measure(name: str) -> str:
        before = sample(name)
        return report(name, before, curve(name, before))

    names = [n for n in args.takes or TAKES if n not in KEEP]
    with ThreadPoolExecutor(3) as pool:
        for line in pool.map(measure if args.measure else regrade, names):
            print(line, flush=True)


if __name__ == "__main__":
    main()
