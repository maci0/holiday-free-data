"""Record format metadata from a local asset extraction."""
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image

def building_geometry(source: Path) -> dict[str, list]:
    def records(name: str, count: int, fields: int) -> list[list[int]]:
        rows = (source / "DATA" / f"{name}.DAT").read_bytes().splitlines()[:count]
        assert len(rows) == count
        return [[int(row[column:column + 5]) for column in range(0, fields * 5, 5)] for row in rows]

    kinds = records("HAUSNR", 127, 8)
    frames = records("HAUSPOS", 673, 12)
    palms = records("PALMEPOS", 8, 9)
    return {
        "footprints": [[width, height, turn, variants, period]
                       for variants, turn, _, width, height, _, period, _ in kinds],
        "frames": [[[sprite[1], sprite[0], sprite[6], sprite[7]]
                    for sprite in frames[first:first + period]]
                   for _, _, first, _, _, _, period, _ in kinds],
        "palms": [[row[1], row[0], row[6], row[7]] for row in palms],
    }


source = Path(sys.argv[1])
if sys.argv[2:] == ["--building-geometry"]:
    geometry = building_geometry(source)
    print("{")
    sections = list(geometry.items())
    for index, (name, values) in enumerate(sections):
        if index:
            print(",")
        print(f'  "{name}": [')
        print(",\n".join(f"    {json.dumps(row, separators=(',', ':'))}" for row in values))
        print("  ]", end="")
    print("\n}")
    sys.exit()
extensions = {".bmp", ".ico", ".avi", ".wav", ".mid", ".dat", ".txt", ".map", ".his"}
rows = []
for path in sorted(source.rglob("*")):
    relative = path.relative_to(source).as_posix()
    suffix = path.suffix.lower()
    if not path.is_file() or suffix not in extensions or relative.lower().endswith(".utf8.txt"):
        continue
    row: dict[str, object] = {"path": relative}
    if suffix == ".bmp":
        with Image.open(path) as image:
            row["size"] = list(image.size)
    elif suffix == ".avi":
        result = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path),
        ], text=True)
        row["size"] = [int(value) for value in result.strip().split(",")]
    rows.append(row)
print(json.dumps(rows, indent=2))
