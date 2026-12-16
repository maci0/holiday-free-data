"""Build a private, offline comparison of Holiday's cataloged assets."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
from threading import Lock
import subprocess
from typing import TypedDict
from urllib.parse import quote
import wave

from PIL import Image

from compare_buildings import compare as compare_buildings


ROOT = Path(__file__).resolve().parents[1]
KINDS = {
    "bmp": "Bitmap", "ico": "Icon", "wav": "Audio", "mid": "MIDI", "avi": "Video",
    "txt": "Text", "dat": "Data table", "map": "Map", "his": "Scenario", "score": "Score table",
}
EDITIONS = ("German", "English")
TEXT_PREVIEW_LIMIT = 4096


class CatalogRow(TypedDict):
    path: str
    edition: str
    kind: str
    method: str
    file: str
    sha256: str


class OptionalAssets(TypedDict, total=False):
    source: str
    detailSource: str
    truecolor: str
    truecolor2: str
    renderSheets: dict[str, str]
    design: str


@dataclass
class Preview:
    native: str
    size: int
    sha256: str
    type: str = ""
    media: str = ""
    poster: str = ""
    meta: str = ""
    sample: str = ""
    note: str = ""


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def path_index(root: Path) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = defaultdict(list)
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if ".git" not in relative.parts and path.is_file():
            index[relative.as_posix().casefold()].append(path)
    return index


def run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        details = result.stderr.strip().splitlines() or result.stdout.strip().splitlines()
        raise ValueError(details[0] if details else f"{command[0]} exited {result.returncode}")


class Gallery:
    def __init__(self, output: Path, soundfont: Path | None) -> None:
        self.output = output
        self.soundfont = soundfont
        self.font_digest = digest(soundfont)[:16] if soundfont else ""
        self.locks: defaultdict[str, Lock] = defaultdict(Lock)
        self.link_lock = Lock()

    def url(self, path: Path) -> str:
        return quote(path.relative_to(self.output).as_posix())

    def link(self, source: Path, path: Path) -> str:
        destination = self.output / "files" / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        with self.link_lock:
            if destination.is_symlink() and destination.readlink() != source:
                destination.unlink()
            if not destination.is_symlink():
                destination.symlink_to(source)
        return self.url(destination)

    def cached(self, sha256: str, suffix: str) -> Path:
        path = self.output / "previews" / f"{sha256}{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def audio(self, path: Path, preview: Preview) -> None:
        try:
            with wave.open(str(path)) as stream:
                seconds = stream.getnframes() / stream.getframerate()
                if len(stream.readframes(stream.getnframes())) != (
                    stream.getnframes() * stream.getnchannels() * stream.getsampwidth()
                ):
                    raise wave.Error("Truncated PCM samples")
                preview.meta = (
                    f"{seconds:.2f} s · {stream.getframerate():,} Hz · "
                    f"{stream.getnchannels()} ch · {stream.getsampwidth() * 8}-bit PCM"
                )
            preview.media = preview.native
        except (EOFError, wave.Error):
            audio = self.cached(preview.sha256, "-wave.flac")
            if not audio.is_file():
                run(["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-y",
                     "-i", str(path), "-map", "0:a:0", str(audio.with_suffix(".tmp.flac"))])
                audio.with_suffix(".tmp.flac").replace(audio)
            preview.media = self.url(audio)
            preview.meta = "Decoded audio"
        preview.type = "audio"

    def midi(self, path: Path, preview: Preview) -> None:
        with path.open("rb") as stream:
            header = stream.read(14)
        if len(header) < 14 or header[:4] != b"MThd":
            raise ValueError("Missing Standard MIDI File header")
        preview.meta = f"MIDI format {int.from_bytes(header[8:10])} · {int.from_bytes(header[10:12])} tracks"
        if not self.soundfont:
            preview.note = "SoundFont required for MIDI playback."
            return
        audio = self.cached(preview.sha256, f"-{self.font_digest}.flac")
        if not audio.is_file():
            temporary = audio.with_suffix(".tmp.flac")
            wav = audio.with_suffix(".tmp.wav")
            try:
                run(["fluidsynth", "-ni", "-q", "-F", str(wav), "-r", "44100",
                     str(self.soundfont), str(path)])
                run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(wav), str(temporary)])
                temporary.replace(audio)
            finally:
                wav.unlink(missing_ok=True)
                temporary.unlink(missing_ok=True)
        preview.type = "audio"
        preview.media = self.url(audio)

    def image(self, path: Path, preview: Preview) -> None:
        png = self.cached(preview.sha256, ".png")
        try:
            with Image.open(path) as image:
                image.load()
                preview.meta = f"{image.width} × {image.height}"
                if not png.is_file():
                    temporary = png.with_suffix(".tmp.png")
                    image.convert("RGBA" if image.mode == "RGBA" else "RGB").save(temporary)
                    temporary.replace(png)
        except OSError:
            if path.suffix.casefold() != ".bmp" or not self.partial_bitmap(path, preview, png):
                raise
        preview.type = "image"
        preview.media = self.url(png)

    @staticmethod
    def partial_bitmap(path: Path, preview: Preview, png: Path) -> bool:
        data = bytearray(path.read_bytes())
        if len(data) < 54 or data[:2] != b"BM":
            return False
        start, header_size, width, height, planes, depth, compression, _ = struct.unpack_from(
            "<IIiiHHII", data, 10,
        )
        if header_size != 40 or not (54 <= start < len(data) and width > 0 and height > 0):
            return False
        if planes != 1 or depth != 8 or compression != 0:
            return False
        row_bytes = (width + 3) & ~3
        rows = (len(data) - start) // row_bytes
        pixel_limit = Image.MAX_IMAGE_PIXELS
        if not 0 < rows < height or (pixel_limit is not None and width * height > pixel_limit):
            return False
        if not png.is_file():
            end = start + rows * row_bytes
            struct.pack_into("<I", data, 2, end)
            struct.pack_into("<i", data, 22, rows)
            struct.pack_into("<I", data, 34, end - start)
            with Image.open(BytesIO(data[:end])) as image:
                recovered = Image.new("RGBA", (width, height))
                recovered.paste(image.convert("RGBA"), (0, height - rows))
            temporary = png.with_suffix(".tmp.png")
            recovered.save(temporary)
            temporary.replace(png)
        preview.meta = f"{width} × {height} · {rows} available rows"
        preview.note = "Truncated original bitmap. Transparent pixels mark missing rows."
        return True

    def video(self, path: Path, preview: Preview) -> None:
        video = self.cached(preview.sha256, ".webm")
        poster = self.cached(preview.sha256, "-poster.png")
        ffmpeg = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-y", "-i", str(path)]
        if not poster.is_file():
            temporary = poster.with_suffix(".tmp.png")
            run(ffmpeg + ["-frames:v", "1", "-threads", "1", str(temporary)])
            temporary.replace(poster)
        preview.poster = self.url(poster)
        preview.type = "image"
        preview.media = preview.poster
        if not video.is_file():
            temporary = video.with_suffix(".tmp.webm")
            try:
                run(ffmpeg + ["-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libvpx-vp9",
                              "-deadline", "realtime", "-cpu-used", "6", "-threads", "2",
                              "-pix_fmt", "yuv420p", "-b:v", "0", "-crf", "29",
                              "-c:a", "libopus", str(temporary)])
                temporary.replace(video)
            finally:
                temporary.unlink(missing_ok=True)
        preview.type = "video"
        preview.media = self.url(video)

    @staticmethod
    def data(path: Path, preview: Preview, kind: str) -> None:
        with path.open("rb") as stream:
            sample = stream.read(TEXT_PREVIEW_LIMIT + 1)
        if kind in ("dat", "txt") and all(byte in (9, 10, 13, 26) or byte >= 32 for byte in sample):
            preview.sample = sample[:TEXT_PREVIEW_LIMIT].decode("cp1252", errors="replace").rstrip("\x1a")
            if len(sample) > TEXT_PREVIEW_LIMIT:
                preview.sample += "\n…"
            preview.meta = "Windows-1252 text"
        else:
            preview.meta = "Binary · first 96 bytes"
            preview.sample = "\n".join(
                f"{offset:04x}  {sample[offset:offset + 16].hex(' ')}"
                for offset in range(0, min(96, len(sample)), 16)
            )

    def preview(self, path: Path, native: Path, kind: str, sha256: str) -> Preview:
        preview = Preview(self.link(path, native), path.stat().st_size, sha256)
        try:
            if kind in ("bmp", "ico"):
                self.image(path, preview)
            elif kind == "avi":
                self.video(path, preview)
            elif kind == "wav":
                self.audio(path, preview)
            elif kind == "mid":
                self.midi(path, preview)
            elif kind in ("map", "his"):
                self.terrain(path, preview)
            else:
                self.data(path, preview, kind)
        except (OSError, ValueError, SyntaxError) as error:
            preview.note = f"Preview unavailable. {error}"
            if not preview.media:
                self.data(path, preview, "binary")
        return preview

    def terrain(self, path: Path, preview: Preview) -> None:
        # MONITOR writes the six-byte save tag before STATEIO.WriteCoreGameState.
        # The first grid follows the option fields and seventeen Pascal strings.
        span = 251
        with path.open("rb") as stream:
            if stream.read(6) not in (b"\x051.000", b"\x051.100"):
                raise ValueError("Unrecognized native save version")
            stream.seek(4423)
            heights = stream.read(span * span)
        if len(heights) != span * span or max(heights) > 35:
            raise ValueError("Saved terrain grid is incomplete or out of range")
        png = self.cached(preview.sha256, "-terrain.png")
        if not png.is_file():
            palette = [(43, 112, 128), (238, 198, 138), (238, 198, 138)]
            palette += [(51 + z * 3, 105 + z * 3, 79 + z * 2) for z in range(3, 36)]
            image = Image.frombytes("P", (span, span), heights).transpose(Image.Transpose.TRANSPOSE)
            image.putpalette([channel for rgb in palette for channel in rgb])
            temporary = png.with_suffix(".tmp.png")
            image.save(temporary)
            temporary.replace(png)
        preview.type = "image"
        preview.media = self.url(png)
        preview.meta = "Terrain height · 251 × 251"

    def original(
        self, index: dict[str, list[Path]], root: Path, edition: str, row: CatalogRow,
        english_icon: Path | None,
    ) -> tuple[str, str, Preview | None]:
        name = row["path"]
        key = name.casefold()
        choices = index.get(key, [])
        status = "direct"
        if not choices and edition == "English" and key.endswith("/pyaramid.wav"):
            choices = index.get(key.replace("/pyaramid.wav", "/pyramid.wav"), [])
            status = "alias"
        if not choices and edition == "English" and key == "install.ico" and english_icon:
            sha256 = digest(english_icon)
            with self.locks[sha256]:
                preview = self.preview(english_icon, Path("English-installed/INSTALL.ICO"), "ico", sha256)
            return "installed", "Original English installer cabinet.", preview
        if len(choices) != 1:
            reason = "No matching original in this source." if not choices else "Multiple originals match this path."
            return "missing", reason, None
        path = choices[0]
        relative = path.relative_to(root)
        sha256 = digest(path)
        with self.locks[sha256]:
            preview = self.preview(path, Path(edition) / relative, row["kind"], sha256)
        label = f"Disc spelling: {relative}" if status == "alias" else ""
        return status, label, preview

    def row(
        self, row: CatalogRow, extras: OptionalAssets, sources: dict[str, Path],
        indexes: dict[str, dict[str, list[Path]]], english_icon: Path | None,
    ) -> dict:
        path = ROOT / row["file"]
        sha256 = digest(path)
        if sha256 != row["sha256"]:
            raise ValueError(f"Catalog checksum does not match {row['file']}")
        with self.locks[sha256]:
            replacement = self.preview(path, Path("Replacement") / row["file"], row["kind"], sha256)
        originals = {}
        for edition in EDITIONS if row["edition"] == "Shared" else (row["edition"],):
            status, label, preview = self.original(indexes[edition], sources[edition], edition, row, english_icon)
            originals[edition] = {"status": status, "label": label, "preview": asdict(preview) if preview else None}
        links = {}
        for label, field in (
            ("HD artwork", "truecolor"), ("2× artwork", "truecolor2"), ("Art master", "source"),
            ("Detail master", "detailSource"), ("Terrain design", "design"),
        ):
            asset = extras.get(field)
            if isinstance(asset, str) and (ROOT / asset).is_file():
                links[label] = self.link(ROOT / asset, Path("Replacement") / asset)
        for label, asset in extras.get("renderSheets", {}).items():
            if (ROOT / asset).is_file():
                links[label] = self.link(ROOT / asset, Path("Replacement") / asset)
        return {
            "path": row["path"], "kind": row["kind"], "edition": row["edition"], "method": row["method"],
            "replacement": asdict(replacement), "originals": originals, "links": links,
        }


def write_gallery(output: Path, name: str, data: dict) -> None:
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    template = Path(__file__).with_name(f"compare_{name}.html").read_text()
    destination = output / ("index.html" if name == "assets" else f"{name}.html")
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(template.replace("<!-- ASSET DATA -->", payload), encoding="utf-8")
    temporary.replace(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--german", required=True, type=Path, help="Extracted German media root")
    parser.add_argument("--english", required=True, type=Path, help="Extracted English media root")
    parser.add_argument("--english-installed-icon", type=Path, help="Original ICO extracted from the English installer")
    parser.add_argument("--soundfont", type=Path, help="General MIDI .sf2/.sf3 for both editions")
    parser.add_argument("--output", type=Path, default=ROOT / ".scratch/compare")
    parser.add_argument("--jobs", type=int, default=6, help="Parallel asset conversions")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    output = args.output.resolve()
    if output.is_relative_to(ROOT) and not subprocess.run(
        ["git", "check-ignore", "-q", str(output / "index.html")], cwd=ROOT,
    ).returncode == 0:
        parser.error("Choose an ignored output directory or a directory outside the checkout")
    sources = {"German": args.german.resolve(), "English": args.english.resolve()}
    for edition, directory in sources.items():
        if not directory.is_dir():
            parser.error(f"{edition} source directory does not exist: {directory}")
        if output.is_relative_to(directory):
            parser.error("Choose an output directory outside the original asset trees")
    for path in (args.soundfont, args.english_installed_icon):
        if path is not None and not path.is_file():
            parser.error(f"File does not exist: {path}")
    english_icon = args.english_installed_icon.resolve() if args.english_installed_icon else None
    catalog = json.loads((ROOT / "catalog.json").read_text())
    expected = Counter(
        (row["path"].casefold(), edition)
        for inventory, edition in (("inventory.json", "German"), ("english-inventory.json", "English"))
        for row in json.loads((ROOT / inventory).read_text())
    )
    actual = Counter(
        (row["path"].casefold(), "German" if row["edition"] == "Shared" else row["edition"])
        for row in catalog
    )
    if actual != expected:
        raise ValueError(f"Catalog and inventories differ: missing {expected - actual}, extra {actual - expected}")

    indexes = {edition: path_index(root) for edition, root in sources.items()}
    gallery = Gallery(output, args.soundfont)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(
            lambda row: gallery.row(row, row, sources, indexes, english_icon), catalog,
        ))
    output.mkdir(parents=True, exist_ok=True)
    assert len(rows) == len(catalog)
    assert all(row["replacement"]["native"] and row["originals"] for row in rows)
    base = path_index(ROOT / "pack")
    buildings = compare_buildings(output, indexes, {
        "German": base, "English": base | path_index(ROOT / "english-overlay"),
    })
    write_gallery(output, "buildings", buildings)
    write_gallery(output, "assets", {"rows": rows, "kinds": KINDS})

    counts: Counter[str] = Counter()
    for row in rows:
        for edition, original in row["originals"].items():
            status = original["status"]
            counts[f"{edition} {status}"] += 1
            if status != "direct":
                print(f"{edition} {row['path']} · {status} · {original['label']}")
            if original["preview"] and original["preview"]["note"]:
                print(f"{edition} {row['path']} · {original['preview']['note']}")
        if row["replacement"]["note"]:
            print(f"Replacement {row['path']} · {row['replacement']['note']}")
    print(f"{len(rows):,} catalog items · {sum(counts.values()):,} edition-specific comparisons")
    print(dict(sorted(counts.items())))
    print((output / "index.html").as_uri())


if __name__ == "__main__":
    main()
