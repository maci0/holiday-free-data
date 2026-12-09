"""Create original island layouts and export height grids for the native map builder."""
import json
import math
from pathlib import Path
import random

from PIL import Image


CHALLENGE_ISLANDS = {
    # Two islands separated by a narrow channel for the land-connection objective.
    "weltwund": ((-.30, -.10, .27, .40, .98), (.30, -.10, .28, .36, .96)),
    # Several independent districts for the per-region lodging objective.
    "challeng": ((-.44, -.18, .25, .35, 1.08),
                  (.34, -.27, .28, .29, 1.02), (.10, .48, .28, .25, 1.06)),
}


def design(path: Path, seed: int, preview: Path) -> None:
    rng = random.Random(seed)
    centers = [(rng.uniform(-.47,.47),rng.uniform(-.4,.4),
                rng.uniform(.22,.48),rng.uniform(.22,.46),rng.uniform(.9,1.28))
               for _ in range(3+seed%3)]
    separate = CHALLENGE_ISLANDS.get(path.stem.lower())
    size = 126
    grid = []
    for y in range(size):
        row = []
        for x in range(size):
            u,v = 2*x/(size-1)-1,2*y/(size-1)-1
            peaks = [a*math.exp(-((u-cx)/sx)**2-((v-cy)/sy)**2)
                     for cx,cy,sx,sy,a in separate or centers]
            peak = max(peaks) if separate else sum(peaks)
            edge = .045*math.sin(20*u+8*v)+.028*math.cos(17*v-12*u)
            row.append(max(0,min(35,int(17*(peak+edge-.32)))))
        grid.append(row)
    points = [(x,y) for y,row in enumerate(grid) for x,z in enumerate(row) if z==1]
    landing = min(points,key=lambda p: (p[0]-38)**2+(p[1]-79)**2)
    path.write_text(json.dumps({
        "size": size, "landing": landing, "height": grid,
        "note": "Height zero is water. This design is a source file for eventual native serialization."
    },separators=(",",":"))+"\n")
    im = Image.new("RGB",(size,size))
    im.putdata([(43,112,128) if z==0 else (238,198,138) if z<3 else
                (51+z*3,105+z*3,79+z*2) for row in grid for z in row])
    im.resize((378,378),Image.Resampling.NEAREST).save(preview)


def native_heights(design_path: Path) -> tuple[bytes, tuple[int, int]]:
    source = json.loads(design_path.read_text())
    size = source["size"]
    heights = source["height"]
    landing_x, landing_y = source["landing"]
    if (size != 126 or len(heights) != size or any(len(row) != size for row in heights)
            or any(type(z) is not int or not 0 <= z <= 35 for row in heights for z in row)
            or not (0 <= landing_x < size and 0 <= landing_y < size)
            or heights[landing_y][landing_x] != 1):
        raise ValueError(f"Invalid terrain design in {design_path}")

    # Interpolate between the 126 design samples on each axis. Pascal stores X first.
    def height(x: int, y: int) -> int:
        left, x_half = divmod(x, 2)
        top, y_half = divmod(y, 2)
        return (heights[top][left] + heights[top][left + x_half]
                + heights[top + y_half][left] + heights[top + y_half][left + x_half] + 2) // 4

    span = 251
    grid = bytearray(height(x, y) for x in range(span) for y in range(span))
    # Native slope kinds cover every cell whose cardinal edges rise at most one level.
    for x in range(span):
        for y in range(span):
            i = x * span + y
            if x:
                grid[i] = min(grid[i], grid[i - span] + 1)
            if y:
                grid[i] = min(grid[i], grid[i - 1] + 1)
    for x in range(span - 1, -1, -1):
        for y in range(span - 1, -1, -1):
            i = x * span + y
            if x < span - 1:
                grid[i] = min(grid[i], grid[i + span] + 1)
            if y < span - 1:
                grid[i] = min(grid[i], grid[i + 1] + 1)
    return bytes(grid), (landing_x * 2, landing_y * 2)


def export_heights(design_path: Path, output_path: Path) -> tuple[int, int]:
    grid, landing = native_heights(design_path)
    output_path.write_bytes(grid)
    return landing


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Export a design as MAP.TTileByteGrid height bytes.")
    parser.add_argument("design", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    x, y = export_heights(args.design, args.output)
    print(f"Landing tile {x}, {y}")
