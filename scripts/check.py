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
