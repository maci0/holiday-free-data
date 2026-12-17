"""Dimensions of the eleven auction poses, in native stage pixels."""

import subprocess
import tempfile
from pathlib import Path

GAVEL_SIZE = (54, 34)
BELL_SIZE = (52, 30)
PROP_SCALE = 16
PROP_COLUMNS = 4
PROP_SHEET = "auction-props.webp"


def prop_box(index: int) -> tuple[int, int, int, int]:
    row, column = divmod(index, PROP_COLUMNS)
    left = column * GAVEL_SIZE[0] * PROP_SCALE
    top = row * GAVEL_SIZE[1] * PROP_SCALE
    width, height = GAVEL_SIZE if index < 7 else BELL_SIZE
    return left, top, left + width * PROP_SCALE, top + height * PROP_SCALE


def main() -> None:
    from PIL import Image

    script = Path(__file__).resolve().with_name("auction_render.py")
    output = script.parents[1] / "art" / PROP_SHEET
    width, height = GAVEL_SIZE
    sheet = Image.new("RGBA", (width * PROP_COLUMNS * PROP_SCALE, height * 3 * PROP_SCALE))
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([
            "blender", "-b", "--factory-startup", "--python-exit-code", "1",
            "--python", str(script), "--", folder, "96", str(PROP_SCALE),
        ], check=True)
        for index in range(11):
            box = prop_box(index)
            with Image.open(Path(folder) / f"{index}.png") as pose:
                if pose.mode != "RGBA" or pose.size != (box[2] - box[0], box[3] - box[1]):
                    raise ValueError(f"Unexpected pose format for frame {index}")
                bounds = pose.getbbox()
                if not bounds or min(bounds[:2]) <= 0 or bounds[2] >= pose.width or bounds[3] >= pose.height:
                    raise ValueError(f"Empty or clipped prop in frame {index}")
                sheet.paste(pose, box)
    sheet.save(output, lossless=True)


if __name__ == "__main__":
    main()
