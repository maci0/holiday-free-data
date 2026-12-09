"""Record format metadata from a local German asset extraction."""
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image

source = Path(sys.argv[1])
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
