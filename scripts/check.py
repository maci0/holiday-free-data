"""Check catalog coverage, file integrity, and the major native media formats."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
import subprocess
from pathlib import Path
import sys
import wave

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    rows = json.loads((ROOT / "catalog.json").read_text())
    german = json.loads((ROOT / "inventory.json").read_text())
    english = json.loads((ROOT / "english-inventory.json").read_text())
    assert len(rows) == len(german) + len(english)
    assert {row["path"] for row in rows if row["edition"] != "English"} == {row["path"] for row in german}
    assert {row["path"] for row in rows if row["edition"] == "English"} == {row["path"] for row in english}
    movies = []
    for row in rows:
        for key in ("preview","poster","design"):
            if key in row:
                assert (ROOT / row[key]).stat().st_size > 0, row
        if row["status"] == "missing":
            assert "file" not in row, row
            continue
        path = ROOT / row["file"]
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["sha256"], path
        match row["kind"]:
            case "bmp" | "ico":
                with Image.open(path) as image:
                    image.load()
                    assert image.format == row["kind"].upper(), path
                    if row["kind"] == "bmp":
                        assert image.mode == "P", path
            case "wav":
                with wave.open(str(path)) as audio:
                    assert audio.getnchannels() == audio.getsampwidth() == 1
                    assert audio.getnframes() > 0
            case "mid":
                assert raw[:4] == b"MThd" and raw[14:18] == b"MTrk", path
                assert int.from_bytes(raw[18:22], "big") == len(raw) - 22
                assert raw.endswith(b"\xff\x2f\x00")
            case "avi":
                assert raw[:4] == b"RIFF" and raw[8:12] == b"AVI ", path
                movies.extend((path, ROOT / row["preview"]))
            case "dat" | "txt":
                if path.stem.upper() == "HAUSPOS":
                    lines = raw.splitlines()
                    assert len(lines) == 673 and all(len(line) == 60 for line in lines), path
                    for sheet in ("GFXHAUS1","GFXHAUS5","GFXHAUS6","GFXHAUS9"):
                        with Image.open(ROOT / "pack" / "GRAFIK" / (sheet+".BMP")) as image:
                            for line in set(lines):
                                height,width,x,y,mx,my,*_ = (int(line[i:i+5]) for i in range(0,60,5))
                                assert mx == x+width and y == my
                                assert mx+width <= image.width and y+height <= image.height
                                mask = image.crop((mx,my,mx+width,my+height)).convert("RGB")
                                assert {color for _,color in (mask.getcolors() or [])} == {(0,0,0),(255,255,255)}
                if path.stem.upper().startswith("EREIGN"):
                    lines = raw.splitlines()
                    assert len(lines) == 41 and all(len(line) == 120 for line in lines), path
                    events = [[int(line[i:i+10]) for i in range(0,120,10)] for line in lines]
                    assert events[9][10] == 5 and events[10][10] == 3, path
                    assert all(0 <= values[6] < 90 and values[1] <= values[2] for values in events), path
                if path.stem.upper() == "NACHRICH":
                    lines = raw.splitlines()
                    assert len(lines) == 271 and all(line.endswith(b"*") for line in lines[1:]), path
                assert not raw.replace(b"\r\n",b"").count(b"\n"), path

    if "--decode-video" in sys.argv:
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(decode, movies))
    print(f"Checked {len(rows)} catalog entries")


def decode(path: Path) -> None:
    subprocess.run(["ffmpeg","-v","error","-xerror","-threads","1","-i",str(path),
                    "-f","null","-"],check=True)


if __name__ == "__main__":
    main()
