"""Compare native map sprites reconstructed from their placement tables."""

from dataclasses import dataclass
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


BANKS = {
    0: "GFXPALM2", 1: "GFXHAUS1", 2: "GFXHAUS6", 4: "GFXHAUS5",
    7: "GFXGROUN", 9: "GFXHAUS9", 15: "GFXFLUG",
}
PLANT_KIND = 12
PLANTS = {7: "Flowering cactus", 8: "Young palm", 9: "Young palm"}
Bounds = tuple[int, int, int, int]
Index = dict[str, list[Path]]


@dataclass
class Sprite:
    name: str
    image: Image.Image | None = None
    bounds: Bounds | None = None
    footprint: tuple[int, int] = (1, 1)
    notice: str = ""


def asset(index: Index, name: str) -> Path:
    paths = index.get(name.casefold(), [])
    if len(paths) != 1:
        raise ValueError(f"{name} {'is missing' if not paths else 'has multiple matches'}")
    return paths[0]


def records(index: Index, name: str, fields: int, count: int) -> list[tuple[int, ...]]:
    lines = asset(index, name).read_bytes().splitlines()[:count]
    width = 5 * fields
    if len(lines) != count or any(len(line) < width for line in lines):
        raise ValueError(f"{name} has incomplete records")
    return [tuple(int(line[start:start + 5]) for start in range(0, width, 5)) for line in lines]


def render(atlas: Image.Image, columns: int, frames: list[tuple[int, ...]]) -> tuple[Image.Image, Bounds]:
    tiles = []
    for index, (height, width, x, y, mx, my, lift, shift, *_) in enumerate(frames):
        if min(x, y, mx, my) < 0 or max(x, mx) + width > atlas.width or max(y, my) + height > atlas.height:
            raise ValueError("Sprite rectangle extends beyond its atlas")
        image = atlas.crop((x, y, x + width, y + height)).convert("RGBA")
        mask = atlas.crop((mx, my, mx + width, my + height)).convert("L")
        image.putalpha(ImageOps.invert(mask))
        row, column = divmod(index, columns)
        tiles.append((image, (column - row) * 32 + shift, (column + row) * 16 - lift))
    left = min(x for _, x, _ in tiles)
    top = min(y for _, _, y in tiles)
    right = max(x + image.width for image, x, _ in tiles)
    bottom = max(y + image.height for image, _, y in tiles)
    canvas = Image.new("RGBA", (right - left, bottom - top))
    for image, x, y in tiles:
        canvas.alpha_composite(image, (x - left, y - top))
    return canvas, (left, top, right, bottom)


def sprites(index: Index) -> tuple[dict[tuple[int, int], Sprite], str]:
    try:
        definitions = records(index, "DATA/HAUSNR.DAT", 8, 127)
        frames = records(index, "DATA/HAUSPOS.DAT", 12, 673)
    except (OSError, ValueError) as error:
        return {}, str(error)
    try:
        names = asset(index, "TEXTE/HAUSNAME.TXT").read_text(encoding="cp1252", errors="replace").splitlines()[128:255]
    except (OSError, ValueError):
        names = []
    atlases: dict[int, Image.Image | str] = {}
    sprites = {}
    for kind, (_, _, first, columns, rows, span, count, bank) in enumerate(definitions):
        name = names[kind].strip() if kind < len(names) else ""
        if min(columns, rows, span, count) <= 0 or first < 0 or count % span or first + count > len(frames):
            return {}, f"Invalid sprite layout for kind {kind}"
        if bank not in atlases:
            try:
                with Image.open(asset(index, f"GRAFIK/{BANKS[bank]}.BMP")) as atlas:
                    atlases[bank] = atlas.convert("RGB")
            except (KeyError, OSError, ValueError) as error:
                atlases[bank] = str(error)
        atlas = atlases[bank]
        for variant, start in enumerate(range(first, first + count, span)):
            sprite = Sprite(name, footprint=(columns, rows))
            sprites[kind, variant] = sprite
            if isinstance(atlas, str):
                sprite.notice = atlas
                continue
            try:
                sprite.image, sprite.bounds = render(atlas, columns, frames[start:start + span])
            except (OSError, ValueError) as error:
                sprite.notice = str(error)
    return sprites, ""


def footprint_bounds(size: tuple[int, int]) -> Bounds:
    columns, rows = size
    return (-(rows - 1) * 32, 0, (columns - 1) * 32 + 64, (columns + rows) * 16)


def panel(sprite: Sprite, bounds: Bounds, directory: Path) -> str:
    if sprite.image is None or sprite.bounds is None:
        return ""
    left, top, right, bottom = bounds
    canvas = Image.new("RGBA", (right - left, bottom - top))
    draw = ImageDraw.Draw(canvas)
    columns, rows = sprite.footprint
    for row in range(rows):
        for column in range(columns):
            x = (column - row) * 32 - left
            y = (column + row) * 16 - top
            vertices = [(x + 32, y), (x + 63, y + 16), (x + 32, y + 31), (x, y + 16), (x + 32, y)]
            draw.line(vertices, fill="#688881")
    x, y, _, _ = sprite.bounds
    canvas.alpha_composite(sprite.image, (x - left, y - top))
    key = hashlib.sha256(f"{canvas.size}".encode() + canvas.tobytes()).hexdigest()
    path = directory / f"{key}.png"
    if not path.is_file():
        canvas.save(path)
    return f"{directory.name}/{path.name}"


def compare(output: Path, originals: dict[str, Index], replacements: dict[str, Index]) -> dict:
    directory = output / "buildings"
    directory.mkdir(parents=True, exist_ok=True)
    editions = {}
    for edition, original in originals.items():
        left, left_error = sprites(original)
        right, right_error = sprites(replacements[edition])
        pairs = []
        for kind, variant in sorted(left.keys() | right.keys()):
            old = left.get((kind, variant), Sprite("", notice=left_error or "Variant unavailable"))
            new = right.get((kind, variant), Sprite("", notice=right_error or "Variant unavailable"))
            boxes = [footprint_bounds(s.footprint) for s in (old, new)]
            boxes.extend(s.bounds for s in (old, new) if s.bounds is not None)
            bounds = (
                min(box[0] for box in boxes) - 3, min(box[1] for box in boxes) - 3,
                max(box[2] for box in boxes) + 3, max(box[3] for box in boxes) + 3,
            )
            pairs.append({
                "kind": kind, "variant": variant + 1, "plant": kind == PLANT_KIND,
                "size": [bounds[2] - bounds[0], bounds[3] - bounds[1]],
                "label": PLANTS.get(variant, "Palm") if kind == PLANT_KIND else "",
                "sides": [
                    {
                        "name": s.name, "footprint": f"{s.footprint[0]} × {s.footprint[1]} tiles",
                        "image": panel(s, bounds, directory), "notice": s.notice,
                    }
                    for s in (old, new)
                ],
            })
        editions[edition] = {"pairs": pairs, "error": " · ".join(filter(None, (left_error, right_error)))}
    return editions
