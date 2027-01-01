"""Build the high-resolution motion masters, stills and chapter thumbnails."""

import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from cinema_shots import TAKES, count, rate
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def package(name: str, frames: Path) -> None:
    with Image.open(frames / "still.png") as poster:
        if poster.size[0] < 1728 or poster.width * 3 != poster.height * 4:
            raise ValueError(f"Invalid still size for {name}")
        poster.convert("RGB").save(frames / "hero.webp", lossless=True, method=5)
        poster.resize((320, 240), Image.Resampling.LANCZOS).save(frames / "thumb.webp", quality=88)
    subprocess.run([
        "ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-y", "-framerate", str(rate(name)),
        "-threads", "2", "-i", str(frames / "%04d.png"), "-frames:v", str(count(name)),
        "-filter_threads", "1", "-vf", ("scale=out_color_matrix=bt709:flags=lanczos+accurate_rnd,"
        "setparams=range=limited:colorspace=bt709:color_primaries=bt709:color_trc=bt709"),
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
        "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "15", "-cpu-used", "3", "-threads", "6",
        "-row-mt", "1", "-tile-columns", "1", "-g", str(rate(name)), "-an", str(frames / "master.webm"),
    ], check=True)
    masters = ROOT / "art/cinema"
    thumbs = ROOT / "browser/previews/cinema"
    masters.mkdir(exist_ok=True)
    thumbs.mkdir(parents=True, exist_ok=True)
    (frames / "master.webm").replace(masters / f"{name}.webm")
    (frames / "hero.webp").replace(masters / f"{name}.webp")
    (frames / "thumb.webp").replace(thumbs / f"{name}.webp")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("takes", nargs="*", metavar="TAKE", help=", ".join(TAKES))
    parser.add_argument("--device", default="CPU")
    parser.add_argument("--gpu", default="")
    parser.add_argument("--samples", type=int, default=0, help="Override the sample ceiling of the take")
    parser.add_argument("--width", type=int, default=1152)
    args = parser.parse_args()
    if unknown := set(args.takes) - TAKES.keys():
        parser.error(f"Unknown take(s) {sorted(unknown)}")
    if args.width < 864:
        parser.error("Motion masters must be at least 864 pixels wide")
    for name in args.takes or TAKES:
        with TemporaryDirectory(prefix=f".{name}-", dir=ROOT) as directory:
            subprocess.run([
                "blender", "-b", "--factory-startup", "--python-exit-code", "1",
                "--python", str(ROOT / "scripts/cinema_render.py"), "--", name, directory,
                "--device", args.device, "--gpu", args.gpu,
                "--width", str(args.width), "--samples", str(args.samples),
            ], check=True)
            package(name, Path(directory))


if __name__ == "__main__":
    main()
