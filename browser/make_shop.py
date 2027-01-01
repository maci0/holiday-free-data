#!/usr/bin/env python3
"""Cut the site's smaller pictures and lists from the pack. The art itself is only read.

uv run --no-project --with pillow --with shapely --with fonttools --with brotli python browser/make_shop.py [part ...]

The night part reads the folders .scratch/night and .scratch/day that scripts/night_render.py fills, so it runs only by name.
"""

import json
import random
import shutil
import subprocess
import sys
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SHOP = ROOT / "browser/shop"
sys.path.insert(0, str(ROOT / "scripts"))
Image.MAX_IMAGE_PIXELS = None

# Letters of the opening, each with its painting and the point of it that has to show.
LETTERS = (
    ("H", "west-wind", .41, .36, 1.0), ("O", "far-shore", .47, .52, 1.25), ("L", "pier-cafe", .60, .40, 1.05),
    ("I", "headland-light", .485, .40, 1.0), ("D", "island-crown", .60, .30, 1.1), ("A", "reef-view", .60, .45, 1.0),
    ("Y", "guest-book", .55, .32, 1.05), ("I", "turning-tide", .85, .30, 1.0), ("S", "still-lagoon", .47, .40, 1.05),
    ("L", "dune-camp", .44, .55, 1.0), ("A", "pier-trade", .40, .45, 1.0), ("N", "word-travels", .60, .44, 1.12),
    ("D", "lagoon-landing", .70, .42, 1.0),
)
FIRST_WORD = 7
# The ground of the island to build on, seen from above: g grass, s sand and . water. A harbor's last column stands in the water on the right.
ISLAND = (
    "..............",
    "....sssss.....",
    "..sssggggss...",
    "..sgggggggss..",
    ".ssggggggggs..",
    ".sgggggggggs..",
    ".sgggggggggs..",
    ".sgggggggggs..",
    ".ssggggggggs..",
    "..sggggggggs..",
    "..ssgggggggs..",
    "...ssssggsss..",
    ".....sssss....",
    "..............",
)
BOARD = (1600, 780)


def webp(image: Image.Image, name: str, quality: int = 82, **options: object) -> None:
    target = SHOP / name
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "WEBP", quality=quality, method=6, **options)


def art(name: str) -> Image.Image:
    with Image.open(ROOT / f"art/{name}.webp") as image:
        return image.convert("RGBA" if "A" in image.getbands() else "RGB")


def fit(image: Image.Image, width: int, height: int) -> Image.Image:
    """Shrink to fit, reducing colour with the transparency already applied."""
    scale = min(width / image.width, height / image.height, 1)
    size = max(1, round(image.width * scale)), max(1, round(image.height * scale))
    if image.mode == "RGBA":
        return image.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
    return image.resize(size, Image.Resampling.LANCZOS)


def letters() -> None:
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.ttLib import TTFont
    from shapely.affinity import translate
    from shapely.geometry import MultiPolygon, Polygon
    from shapely.ops import unary_union

    font = TTFont(sys.argv[2] if len(sys.argv) > 2 else ROOT / "browser/fonts/BarlowCondensed-ExtraBold.woff2")
    glyphs, names = font.getGlyphSet(), font.getBestCmap() or {}
    cap = vars(font["OS/2"])["sCapHeight"]
    width, height = BOARD

    # The two words fill one outline: a hill on top, a flat shore below.
    def hill(u: float) -> float:
        return 96 - 92 * (1 - (2 * abs(u - .44) / 1.12) ** 2.1)

    def middle(u: float) -> float:
        return 372 - 26 * (1 - (2 * abs(u - .44) / 1.12) ** 2)

    def rings(letter: str) -> list[list[tuple[float, float]]]:
        pen = DecomposingRecordingPen(glyphs)
        glyphs[names[ord(letter)]].draw(pen)
        result: list[list[tuple[float, float]]] = []
        at = (0., 0.)
        for operator, points in pen.value:
            if operator == "moveTo":
                result.append([points[0]])
                at = points[0]
            elif operator == "lineTo":
                steps = max(1, round(max(abs(points[0][0] - at[0]), abs(points[0][1] - at[1])) / 60))
                result[-1] += [(at[0] + (points[0][0] - at[0]) * i / steps, at[1] + (points[0][1] - at[1]) * i / steps)
                               for i in range(1, steps + 1)]
                at = points[0]
            elif operator == "qCurveTo":
                controls = list(points[:-1])
                for index, control in enumerate(controls):
                    end = points[-1] if index == len(controls) - 1 else (
                        (control[0] + controls[index + 1][0]) / 2, (control[1] + controls[index + 1][1]) / 2)
                    for step in range(1, 7):
                        t = step / 6
                        result[-1].append(tuple((1 - t) ** 2 * at[k] + 2 * t * (1 - t) * control[k] + t * t * end[k] for k in (0, 1)))
                    at = end
        return result

    shapes = []
    for word, top, bottom in ((LETTERS[:FIRST_WORD], hill, lambda u: middle(u) - 30), (LETTERS[FIRST_WORD:], middle, lambda _: 738.)):
        outlines, x = [], 0.
        for index, (letter, *_) in enumerate(word):
            outline = rings(letter)
            left = min(px for ring in outline for px, _ in ring)
            right = max(px for ring in outline for px, _ in ring)
            outlines.append([[(px - left + x, py) for px, py in ring] for ring in outline])
            follower = word[index + 1][0] if index + 1 < len(word) else ""
            x += right - left + ({"AY": -52, "LA": 4}.get(letter + follower, 34) if follower else 0)
        total = x
        for outline in outlines:
            shape = Polygon()
            for ring in outline:
                mapped = []
                for px, py in ring:
                    u = px / total
                    low, high = bottom(u), top(u)
                    mapped.append((14 + u * (width - 50), low + (high - low) * py / cap))
                shape = shape.symmetric_difference(Polygon(mapped).buffer(0))
            shapes.append(shape)

    def path(shape: Polygon | MultiPolygon, scale: tuple[float, float] = (1, 1), digits: int = 1) -> str:
        parts = shape.geoms if isinstance(shape, MultiPolygon) else [shape]
        text = ""
        for part in parts:
            for ring in (part.exterior, *part.interiors):
                points = [f"{round(px * scale[0], digits):g} {round(py * scale[1], digits):g}" for px, py in list(ring.coords)[:-1]]
                text += "M" + "L".join(points) + "Z"
        return text

    depth = (16, 20)
    walls = []
    for shape in shapes:
        block = shape.buffer(6, join_style="mitre")
        walls.append(unary_union([translate(block, depth[0] * i / 20, depth[1] * i / 20) for i in range(21)]))
    side = unary_union(walls).simplify(.35)

    board = Image.new("RGB", (width, height), "#0b3a4c")
    entries = []
    for shape, (letter, name, cx, cy, zoom) in zip(shapes, LETTERS, strict=True):
        x0, y0, x1, y1 = (round(v) for v in shape.buffer(4).bounds)
        painting = art(name)
        box_width, box_height = x1 - x0, y1 - y0
        scale = max(box_width / painting.width, box_height / painting.height) * zoom
        crop_width, crop_height = box_width / scale, box_height / scale
        left = min(max(0, cx * painting.width - crop_width / 2), painting.width - crop_width)
        up = min(max(0, cy * painting.height - crop_height / 2), painting.height - crop_height)
        mask = Image.new("L", (width, height))
        ImageDraw.Draw(mask).polygon(list(Polygon(shape.exterior).buffer(5).exterior.coords), fill=255)
        layer = painting.resize((box_width, box_height), Image.Resampling.LANCZOS, (left, up, left + crop_width, up + crop_height))
        board.paste(layer, (x0, y0), mask.crop((x0, y0, x1, y1)))
        entries.append((letter, name, path(shape.simplify(.25))))
    webp(board, "letters.webp", 80)
    webp(board.resize((width // 2, height // 2), Image.Resampling.LANCZOS), "letters-800.webp", 80)

    titles = {row["art"]: row["title"] for row in postcards()}
    unit = unary_union(shapes).simplify(.25)
    markup = [
        '<svg class="letters-walls" viewBox="0 0 1600 780" aria-hidden="true">',
        f'  <clipPath id="letters-clip" clipPathUnits="objectBoundingBox"><path clip-rule="evenodd" d="{path(unit, (1 / width, 1 / height), 4)}"/></clipPath>',
        f'  <path class="wall" d="{path(side)}"/>',
        "</svg>",
        '<picture><source media="(max-width: 700px)" srcset="shop/letters-800.webp">'
        '<img src="shop/letters.webp" width="1600" height="780" alt="" fetchpriority="high"></picture>',
        '<svg class="letters-front" viewBox="0 0 1600 780"><title>The thirteen paintings</title>',
        *(f'  <a href="?postcard={name}" data-art="{name}"><title>{titles[name]}, painting in the letter {letter}</title><path d="{outline}"/></a>'
          for letter, name, outline in entries),
        "</svg>",
    ]
    page = ROOT / "browser/index.html"
    start, end = "<!-- letters: make_shop.py -->", "<!-- /letters -->"
    source = page.read_text()
    if start in source:
        before, rest = source.split(start)
        page.write_text(before + start + "\n" + "\n".join("          " + line for line in markup) + "\n          " + end + rest.split(end)[1])
    (ROOT / ".scratch").mkdir(exist_ok=True)
    (ROOT / ".scratch/letters.html").write_text("\n".join(markup))


def table(name: str, edition: str = "english-overlay") -> list[str]:
    return (ROOT / edition / name).read_text(encoding="cp1252").splitlines()


def cell(name: str, columns: int, rows: int, index: int) -> Image.Image:
    sheet = art(name)
    width, height = sheet.width // columns, sheet.height // rows
    row, column = divmod(index, columns)
    return sheet.crop((column * width, row * height, (column + 1) * width, (row + 1) * height))


SHEETS = {1: "GFXHAUS1", 2: "GFXHAUS6", 4: "GFXHAUS5", 9: "GFXHAUS9"}
DINING = (3, 4, 5, 19, 20, 25, 61, 71)
SHOPS = (21, 22, 57, 59, 63)
LEISURE = (23, 24, 34, 72, 73, 74, 75)
PARKS = (76, 77, 78, 87)
VILLAGE = {1: 1, 2: 2, 10: 10}
AIRFIELDS = {40: 0, 42: 2, 44: 3, 46: 5, 48: 6, 50: 8}
# Boxes in sheets that are not cut into equal cells.
BOXES = {
    8: ("sports-facilities", 4, 0), 6: ("sports-facilities", 0, 0), 7: ("sports-facilities", 1, 0),
    9: ("sports-facilities", 2, 0), 58: ("sports-facilities", 3, 0), 64: ("sports-facilities", 0, 1),
    65: ("sports-facilities", 1, 1), 79: ("sports-facilities", 0, 2), 80: ("sports-facilities", 1, 2),
    13: ("resort-renders", 0, 1), 53: ("resort-renders", 0, 2), 88: ("resort-renders", 0, 3),
}
DEPARTMENTS = {0: "Holiday homes", 1: "Hotels", 2: "Dining", 3: "Shops", 4: "Sports", 5: "Leisure", 6: "Landscaping",
               8: "Rentals", 9: "Airfields", 10: "Harbors", 11: "Utilities"}
EVENTS = (112, 113, 117, 121, 123)
LANDMARKS = (29, 30, 60, 35, 37, 108, 125, 126, 110)


# Buildings that move on the map. Each has its first frame, its front tile (column, row) and the game's offset from that tile.
ACTIVITY = {
    20: (359, 0, 0, 14, 3), 39: (543, 2, 2, 10, 2), 57: (372, 0, 0, 32, 3),
    78: (438, 1, 1, 19, -2), 80: (447, 2, 2, 24, -22), 87: (432, 0, 0, 25, 15), 123: (553, 0, 1, 18, 12),
}
# The lights of these venues fall on the whole building. Each has the first frame of its show.
LIGHTS = {72: 364, 73: 583, 74: 502}


def solid(image: Image.Image) -> tuple[int, int, int, int]:
    bounds = image.getchannel("A").point(lambda value: 255 if value > 24 else 0).getbbox()
    assert bounds is not None
    return bounds


def bands(sheet: Image.Image) -> list[list[tuple[int, int, int, int]]]:
    """Find the objects of a loose sheet row by row, separated by empty lines and columns."""
    def runs(flags: list[bool]) -> list[tuple[int, int]]:
        found, start = [], None
        for index, flag in enumerate([*flags, False]):
            if flag and start is None:
                start = index
            elif not flag and start is not None:
                if index - start > 24:
                    found.append((start, index))
                start = None
        return found

    small = sheet.getchannel("A").point(lambda value: 255 if value > 60 else 0)
    lines = [bool(value) for value in small.resize((1, small.height), Image.Resampling.BOX).tobytes()]
    result = []
    for top, bottom in runs(lines):
        strip = small.crop((0, top, small.width, bottom))
        columns = [bool(value) for value in strip.resize((small.width, 1), Image.Resampling.BOX).tobytes()]
        result.append([(left, top, right, bottom) for left, right in runs(columns)])
    return result


def render(kind: int) -> Image.Image:
    from airfield_art import SCALE, SURFACE_LIFT
    from district_art import DISTRICT_SHEETS

    if kind == 0:
        return cell("dune-campsite", 3, 1, 0)
    if kind == 12:
        return cell("palm-renders", 5, 2, 0)
    if kind == 109:
        return art("surf-rental")
    if kind in VILLAGE:
        return cell("resort-buildings", 4, 4, VILLAGE[kind])
    if kind in DINING:
        return cell("dining-facilities", 4, 2, DINING.index(kind))
    if kind in SHOPS:
        return cell("shop-facilities", 3, 2, SHOPS.index(kind))
    if kind in LEISURE:
        return cell("leisure-facilities", 4, 2, LEISURE.index(kind))
    if kind in PARKS:
        return cell("landscape-features", 2, 2, PARKS.index(kind))
    if kind in LANDMARKS:
        return cell("landmark-renders", 3, 3, LANDMARKS.index(kind))
    if kind in AIRFIELDS:
        sheet = art("airfield-layouts").crop((0, 0, 3072, 9600))
        return sheet.crop(bands(sheet)[AIRFIELDS[kind]][0])
    if kind in BOXES:
        name, column, row = BOXES[kind]
        sheet = art(name)
        if name == "sports-facilities":
            size, lift = row + 1, SURFACE_LIFT * SCALE
            width, height = 64 * SCALE * size, 32 * SCALE * size + lift
            left = (sheet.width - width * (5 if row == 0 else 2)) // 2 + width * column
            top = sum(32 * SCALE * n + lift for n in range(1, size))
            return sheet.crop((left, top, left + width, top + height))
        return sheet.crop(bands(sheet)[row][column])
    for _, name, columns, kinds in DISTRICT_SHEETS:
        if kind in kinds:
            return cell(name, columns, (len(kinds) + columns - 1) // columns, kinds.index(kind))
    raise ValueError(kind)


def building_rows() -> list[dict[str, object]]:
    from building_art import footprints
    from content import BUILDINGS, ENGLISH_BUILDINGS
    from news_media import BUILDING_NEWS_KINDS

    prices = [[int(value) for value in line.split()] for line in table("DATA/HAUSPREI.DAT")[:127]]
    data = [[int(value) for value in line.split()] for line in table("DATA/HAUSDATA.DAT")[:127]]
    menu, category = [], -1
    for line in table("DATA/BAUMENU.DAT"):
        if line.startswith("Construction category"):
            category = int(line.split()[-1])
        elif not line or line[0].isalpha():
            category = -1
        elif category >= 0 and len(line.split()) == 4 and int(line.split()[0]) >= 0:
            menu.append(int(line.split()[0]))
    rows = []
    for kind in dict.fromkeys((*menu, *BUILDING_NEWS_KINDS, 8, *EVENTS)):
        _, _, _, width, height, *_ = footprints()[kind]
        row: dict[str, object] = {"id": kind, "name": ENGLISH_BUILDINGS[kind], "de": BUILDINGS[kind], "tiles": [width, height]}
        if kind in EVENTS:
            row["dept"] = "Events"
        elif kind == 12:
            row["dept"] = "Landscaping"
        else:
            row["dept"] = DEPARTMENTS[data[kind][5]]
        if kind in menu or kind in BUILDING_NEWS_KINDS:
            row["price"], row["upkeep"] = prices[kind][0], prices[kind][1]
            if data[kind][3]:
                row["places"] = data[kind][3]
        if kind in BUILDING_NEWS_KINDS and kind not in menu:
            row["news"] = True
        rows.append(row)
    order = [*DEPARTMENTS.values(), "Events"]
    return sorted(rows, key=lambda row: order.index(str(row["dept"])))


def buildings() -> None:
    from building_art import assemble_building, footprints, palm_positions, sprite_positions

    definitions, positions = footprints(), sprite_positions(ROOT / "art")
    sheets: dict[tuple[int, int], Image.Image] = {}
    for sheet, name in SHEETS.items():
        for scale, folder in ((1, "hd"), (2, "hd2")):
            with Image.open(ROOT / folder / "GRAFIK" / f"{name}.png") as image:
                sheets[sheet, scale] = image.convert("RGB")
    for scale, folder in ((1, "hd"), (2, "hd2")):
        with Image.open(ROOT / folder / "GRAFIK/GFXPALM2.png") as image:
            sheets[0, scale] = image.convert("RGB")
    for row in building_rows():
        kind = int(str(row["id"]))
        model = render(kind)
        model = model.crop(solid(model))
        webp(fit(model, 800, 700), f"buildings/{kind}.webp", 80, alpha_quality=85)
        webp(fit(model, 280, 220), f"buildings/{kind}-s.webp", 80, alpha_quality=85)
        _, _, first, columns, _, span, _, sheet = definitions[kind]
        for scale in (1, 2):
            if kind == 12:
                sprite = assemble_building(sheets[0, scale], 1, palm_positions()[:1], scale=scale)
            else:
                sprite = assemble_building(sheets[sheet, scale], columns, positions[first:first + span], scale=scale)
            webp(sprite, f"buildings/{kind}@{scale}x.webp", lossless=True)


def island_places() -> dict[int, list[int]]:
    """Left and top of each 2x sprite, in pixels from the top corner of its first tile, then its columns and rows of tiles."""
    from building_art import LANDMARK_ORIGIN, footprints, palm_positions, sprite_positions

    definitions, positions = footprints(), sprite_positions(ROOT / "art")
    places = {}
    for kind in (int(str(row["id"])) for row in building_rows()):
        _, _, first, columns, _, span, _, _ = definitions[kind]
        frames = palm_positions()[:1] if kind == 12 else positions[first:first + span]
        # A sheet that is solid wherever a frame's mask is read shows how far the opaque pixels reach.
        name = "GFXPALM2" if kind == 12 else SHEETS[definitions[kind][-1]]
        with Image.open(ROOT / f"hd2/GRAFIK/{name}.png") as image:
            sheet = image.convert("RGB")
        lefts, tops = [], []
        for index, frame in enumerate(frames):
            row, column = divmod(index, 1 if kind == 12 else columns)
            height, width, _, _, mask_x, mask_y, lift, shift_x, *_ = frame
            mask = sheet.crop((mask_x * 2, mask_y * 2, (mask_x + width) * 2, (mask_y + height) * 2)).convert("L")
            box = mask.point([255 - value for value in range(256)]).getbbox()
            if box:
                lefts.append(((column - row) * 32 + shift_x) * 2 + box[0])
                tops.append(((column + row) * 16 - lift) * 2 + box[1])
        # The page measures from the tile's top corner, 64 pixels right of its left one.
        places[kind] = [min(lefts) - 64, min(tops), *definitions[kind][3:5]]
    for kind in LANDMARKS:
        places[kind] = [-192, (definitions[kind][3] * 16 - LANDMARK_ORIGIN) * 2, *definitions[kind][3:5]]
    return places


def island() -> None:
    """The ground of the island to build on, and its roads, from the game's 2x terrain."""
    from terrain_art import GROUND_SLOTS, RECTANGLES, ROAD_SLOTS, frames

    with Image.open(ROOT / "hd2/GRAFIK/GFXGROUN.png") as image:
        sheet = image.convert("RGB")

    def tile(slot: int) -> Image.Image:
        height, x, y, width, mask_x, mask_y = (2 * value for value in RECTANGLES[slot])
        face = sheet.crop((x, y, x + width, y + height)).convert("RGBA")
        face.putalpha(ImageOps.invert(sheet.crop((mask_x, mask_y, mask_x + width, mask_y + height)).convert("L")))
        return face

    size = len(ISLAND)
    board = (size * 128, size * 64)
    chance = random.Random(1996)
    rough = Image.new("L", (board[0] // 14, board[1] // 9))
    rough.putdata([chance.randrange(256) for _ in range(rough.width * rough.height)])
    noise = rough.resize(board, Image.Resampling.BICUBIC)
    fine = Image.new("L", (board[0] // 4, board[1] // 4))
    fine.putdata([chance.randrange(256) for _ in range(fine.width * fine.height)])
    tufts = fine.resize(board, Image.Resampling.BICUBIC)

    def shore(kinds: str, reach: int, grain: Image.Image, amount: float) -> Image.Image:
        """The tiles of these kinds, grown by some pixels, with an uneven edge."""
        plan = Image.new("L", board)
        pen = ImageDraw.Draw(plan)
        for row, line in enumerate(ISLAND):
            for column, kind in enumerate(line):
                if kind in kinds:
                    x, y = (column - row + size) * 64, (column + row) * 32
                    pen.polygon(((x, y), (x + 64, y + 32), (x, y + 64), (x - 64, y + 32)), 255)
        soft = plan.filter(ImageFilter.GaussianBlur(26))
        ragged = Image.blend(soft, grain, amount)
        level = 128 - reach * 2
        return ragged.point([max(0, min(255, (value - level) * 40)) for value in range(256)])

    ground = Image.new("RGBA", board)
    for color, reach, amount in (((255, 255, 255, 46), 57, .04), ((255, 255, 255, 82), 47, .06), ((255, 255, 255, 255), 38, .1), ((205, 164, 104, 255), 32, .1)):
        layer = Image.new("RGBA", board, color)
        layer.putalpha(shore("gs", reach, noise, amount).point([value * color[3] // 255 for value in range(256)]))
        ground.alpha_composite(layer)
    counts = {(terrain, slope): count for terrain, slope, count, _ in frames()}
    for terrain, kinds, reach, grain, amount in ((0, "gs", 26, noise, .1), (1, "g", 14, tufts, .22)):
        layer = Image.new("RGBA", board)
        for row in range(size):
            for column in range(size):
                face = tile(GROUND_SLOTS[terrain, 16, chance.randrange(counts[terrain, 16])])
                layer.alpha_composite(face, ((column - row + size - 1) * 64, (column + row) * 32))
        cover = shore(kinds, reach, grain, amount)
        if terrain:
            shade = Image.new("RGBA", board, (92, 110, 38, 255))
            shade.putalpha(ImageChops.offset(cover, 0, 3))
            ground.alpha_composite(shade)
        layer.putalpha(ImageChops.multiply(cover, layer.getchannel("A")))
        ground.alpha_composite(layer)
    webp(ground, "island/ground.webp", 86, alpha_quality=90)
    roads = Image.new("RGBA", (11 * 128, 2 * 64))
    for road in range(11):
        for row, terrain in enumerate((1, 0)):
            roads.alpha_composite(tile(ROAD_SLOTS[terrain, road]), (road * 128, row * 64))
    webp(roads, "island/roads.webp", lossless=True)
def lights(kind: int, night: bool) -> dict[str, object]:
    """Cut the part of a venue that its light show changes."""
    from venue_animation import GROUPS

    folder = ROOT / ".scratch" / ("night" if night else "day")
    frames = []
    for frame in next(group for group in GROUPS if group.start == LIGHTS[kind]):
        with Image.open(folder / f"f{frame}.png") as image:
            picture = image.convert("RGBA")
        frames.append(fit(picture.crop(solid(picture)), 800, 700))
    assert len({frame.size for frame in frames}) == 1, kind
    changed = Image.new("L", frames[0].size)
    for frame in frames[1:]:
        for channel in ImageChops.difference(frame.convert("RGB"), frames[0].convert("RGB")).split():
            changed = ImageChops.lighter(changed, channel)
    # Render noise differs between two frames by a few shades in single pixels.
    box = changed.filter(ImageFilter.MedianFilter(5)).point(lambda value: 255 if value > 12 else 0).getbbox()
    assert box, kind
    return strip(kind, [frame.crop(box) for frame in frames], night, box, frames[0].size)


def activity(kind: int, night: bool) -> dict[str, object]:
    """Put the frames of a building's moving part where the game draws them."""
    from animation_art import venue_renders
    from building_art import footprints, sprite_positions
    from venue_animation import FRAME_SIZES, GROUPS

    first, column, row, left, top = ACTIVITY[kind]
    _, _, start, columns, _, span, _, _ = footprints()[kind]
    tiles = []
    for index, (height, width, _, _, _, _, lift, shift, *_) in enumerate(sprite_positions(ROOT / "art")[start:start + span]):
        down, across = divmod(index, columns)
        tiles.append(((across - down) * 32 + shift, (across + down) * 16 - lift, width, height))
    with Image.open(SHOP / f"buildings/{kind}@1x.webp") as sprite, Image.open(SHOP / f"buildings/{kind}.webp") as picture:
        bounds, size = sprite.size, picture.size
    # The sprite is cut at its outline, which keeps the middle and the lowest corner of its ground.
    middle = (min(x for x, *_ in tiles) + max(x + width for x, _, width, _ in tiles)) / 2
    foot = max(y + height for _, y, _, height in tiles)
    width, height = FRAME_SIZES[first]
    scale = size[0] / bounds[0]
    x = ((column - row) * 32 + left - middle + bounds[0] / 2) * scale
    y = ((column + row) * 16 + top - 9 - foot + bounds[1]) * scale
    masters = {} if night else venue_renders(ROOT / "art")
    frames = []
    for frame in next(group for group in GROUPS if group.start == first):
        if night:
            with Image.open(ROOT / f".scratch/night/f{frame}.png") as image:
                masters[frame] = image.convert("RGBA")
        frames.append(masters[frame].convert("RGBa").resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS).convert("RGBA"))
    return strip(kind, frames, night, (x, y, x + width * scale, y + height * scale), size)


def strip(kind: int, frames: list[Image.Image], night: bool, box: tuple[float, ...], size: tuple[int, int]) -> dict[str, object]:
    """Stack the frames in one picture and give their place on the building in percent."""
    sheet = Image.new("RGBA", (frames[0].width, frames[0].height * len(frames)))
    for index, frame in enumerate(frames):
        sheet.paste(frame, (0, index * frame.height))
    name = f"buildings/{kind}-live{'-night' if night else ''}"
    webp(sheet, f"{name}.webp", 80, alpha_quality=90)
    if night:
        height = max(1, round(frames[0].height * .35))
        small = sheet.convert("RGBa").resize((max(1, round(sheet.width * .35)), height * len(frames)), Image.Resampling.LANCZOS)
        webp(small.convert("RGBA"), f"{name}-s.webp", 80, alpha_quality=90)
    left, top, right, bottom = box
    place = (left / size[0], top / size[1], (right - left) / size[0], (bottom - top) / size[1])
    return {"box": [round(value * 100, 2) for value in place], "frames": len(frames)}


def moonlit(image: Image.Image) -> Image.Image:
    """Darken a painted surface to the shade that the night renders give grass and asphalt."""
    red, green, blue = image.convert("RGB").split()
    dim = Image.merge("RGB", (red.point(lambda v: round(v * .17)), green.point(lambda v: round(v * .24)), blue.point(lambda v: round(v * .36))))
    # White and yellow runway markings reflect the lamps along the edge.
    marks = ImageChops.darker(red, green).point(lambda v: max(0, min(255, (v - 190) * 6)))
    halo = marks.filter(ImageFilter.GaussianBlur(7)).point(lambda v: round(v * .55))
    dim.paste((255, 214, 138), mask=halo)
    dim.paste((255, 241, 205), mask=marks)
    return Image.merge("RGBA", (*dim.split(), image.getchannel("A")))


def airfields() -> Image.Image:
    """Stand the lit terminals and towers on a dark runway."""
    import airfield_art

    surface = airfield_art.surface_tile
    with TemporaryDirectory() as folder:
        for name, columns, count in (("airfield-terminals", 1, 2), ("airport-terminals", 2, 4), ("airfield-towers", 3, 3)):
            cells = [Image.open(ROOT / f".scratch/night/{name}-{index}.png").convert("RGBA") for index in range(count)]
            width, height = cells[0].size
            sheet = Image.new("RGBA", (width * columns, height * -(-count // columns)))
            for index, image in enumerate(cells):
                sheet.paste(image, (index % columns * width, index // columns * height))
            sheet.save(Path(folder) / f"{name}.webp", lossless=True)
        shutil.copy(ROOT / "art/grass.webp", folder)
        airfield_art.surface_tile = lambda *args: moonlit(surface(*args))
        try:
            airfield_art.airport_tiles(Path(folder))
        finally:
            airfield_art.surface_tile = surface
        with Image.open(Path(folder) / "airfield-layouts.webp") as image:
            return image.convert("RGBA")


def night() -> None:
    """Light the catalogue: the same pictures after dark, and the moving parts by day and by night."""
    scenes: dict[int, dict[str, object]] = {}
    layouts = airfields().crop((0, 0, 3072, 9600))
    for row in building_rows():
        kind = int(str(row["id"]))
        if kind in AIRFIELDS:
            model = layouts.crop(bands(layouts)[AIRFIELDS[kind]][0])
        elif kind == 12:
            model = moonlit(render(kind))
        elif kind == 0:
            with Image.open(ROOT / ".scratch/night/0.webp") as sheet:
                model = sheet.convert("RGBA").crop((0, 0, sheet.width // 3, sheet.height))
        else:
            with Image.open(ROOT / f".scratch/night/{kind}.png") as image:
                model = image.convert("RGBA")
        model = model.crop(solid(model))
        for small, room in (("-s", (280, 220)), ("", (800, 700))):
            with Image.open(SHOP / f"buildings/{kind}{small}.webp") as day:
                size = day.size
            picture = fit(model, *room)
            assert abs(picture.width / picture.height - size[0] / size[1]) < .02, (kind, picture.size, size)
            webp(picture.resize(size, Image.Resampling.LANCZOS), f"buildings/{kind}-night{small}.webp", 80, alpha_quality=85)
        scenes[kind] = {"size": size}
        if kind in ACTIVITY or kind in LIGHTS:
            cut = lights if kind in LIGHTS else activity
            scenes[kind] |= {"day": cut(kind, False), "night": cut(kind, True)}
    (SHOP / "night.js").write_text(f"// Written by make_shop.py.\nexport default {json.dumps(scenes)};\n", encoding="utf-8")


def landmarks() -> None:
    pictures = ("oster", "stone", "eifel", "frei", "schief", "sphinx", "pyrami", "branden", "bigben")
    for index, (kind, picture) in enumerate(zip(LANDMARKS, pictures, strict=True)):
        webp(cell("landmark-renders", 3, 3, index), f"landmarks/{kind}.webp", 88, alpha_quality=95)
        for suffix in ("v", "n", ""):
            webp(fit(art(f"illustration-{picture}{suffix}"), 600, 600), f"landmarks/{picture}{suffix}.webp", 80)
        webp(fit(art(f"illustration-{picture}"), 360, 360), f"landmarks/{picture}-s.webp", 78)


def cards() -> None:
    for _, name, *_ in LETTERS:
        painting = art(name)
        webp(painting, f"cards/{name}.webp", 80)
        webp(fit(painting, 560, 420), f"cards/{name}-s.webp", 78)


def press() -> list[dict[str, object]]:
    """The game pairs one photo, one recording and sometimes a film in each of 90 news slots."""
    from news_media import PHOTOS, SPEECH, VIDEOS

    rows = json.loads((ROOT / "catalog.json").read_text())
    sources = {Path(row["path"]).stem.lower(): row["source"] for row in rows if row["kind"] == "bmp" and row.get("source")}
    english, german = ({Path(line["path"]).stem.upper(): line["text"] for line in json.loads((ROOT / f"speech/{edition}.json").read_text(encoding="utf-8"))
                        if line["voice"] == 1} for edition in ("English", "German"))
    seen, items = set(), []
    for slot, (photo, speech) in enumerate(zip(PHOTOS, SPEECH, strict=True)):
        if speech == "-" or (photo, speech) in seen:
            continue
        seen.add((photo, speech))
        item: dict[str, object] = {"slot": slot, "photo": photo, "art": sources[photo], "speech": speech.upper(), "text": english[speech.upper()], "de": german[speech.upper()]}
        if slot in VIDEOS:
            item["film"] = VIDEOS[slot]
        items.append(item)
    return items


def news() -> None:
    for photo in sorted({(str(item["photo"]), str(item["art"])) for item in press()}):
        webp(fit(art(Path(photo[1]).stem), 480, 480), f"news/{photo[0]}.webp", 78)


def sleeves() -> None:
    for path in sorted((ROOT / "art").glob("sleeve-*.webp")):
        name = path.stem.removeprefix("sleeve-").replace("'", "")
        webp(fit(art(path.stem), 640, 640), f"sleeves/{name}.webp", 80)


def films() -> None:
    unused = {"horizon", "approach", "lookout", "bank", "beach", "seabird", "afterglow", "solar", "corona", "starlight", "solar_title"}
    for path in sorted((ROOT / "art/cinema").glob("*.webp")):
        if path.stem not in unused:
            webp(fit(art(f"cinema/{path.stem}"), 960, 720), f"films/{path.stem}.webp", 76)


def shots() -> None:
    for path in sorted((ROOT / "screenshots").iterdir()):
        with Image.open(path) as image:
            webp(fit(image.convert("RGB"), 640, 640), f"shots/{path.stem}.webp", 84)


def counter() -> None:
    """Stickers, the fleet's turntable, the icon sheet and swatches at actual pixels."""
    fleet = art("fleet-renders")
    turntable = Image.new("RGBA", (8 * 160, 19 * 160))
    rows = [row for row in range(20) if row != 3]
    for target, row in enumerate(rows):
        for turn in range(8):
            frame = fleet.crop((turn * 640, row * 640, turn * 640 + 640, row * 640 + 640))
            turntable.paste(fit(frame, 160, 160), (turn * 160, target * 160))
    webp(turntable, "fleet.webp", 82, alpha_quality=90)
    palms = Image.new("RGBA", (10 * 220, 260))
    for index in range(10):
        plant = cell("palm-renders", 5, 2, index)
        plant = fit(plant.crop(solid(plant)), 204, 244)
        palms.paste(plant, (index * 220 + (220 - plant.width) // 2, 252 - plant.height))
    webp(palms, "palms.webp", 82, alpha_quality=90)
    webp(fit(art("menu-symbols"), 1152, 1008), "icons.webp", 82)
    beach = art("island-visitors")
    guests = Image.new("RGBA", (10 * 260, 170))
    for index in range(10):
        row, column = divmod(index, 5)
        scene = beach.crop((column * 1024, row * 1024, column * 1024 + 1024, row * 1024 + 1024))
        scene = fit(scene.crop(solid(scene)), 244, 154)
        guests.paste(scene, (index * 260 + (260 - scene.width) // 2, 162 - scene.height))
    webp(guests, "beach.webp", 82, alpha_quality=90)
    medals = Image.new("RGBA", (4 * 260, 340))
    sheet = art("medals")
    for index in range(3):
        medal = sheet.crop((index * 2048, 0, index * 2048 + 2048, 2048))
        medal = fit(medal.crop(solid(medal)), 240, 330)
        medals.paste(medal, (index * 260 + (260 - medal.width) // 2, 0))
    compass = art("marquetry").crop((6144, 0, 7168, 1024))
    medals.paste(fit(compass.crop(solid(compass)), 240, 240), (790, 60))
    webp(medals, "medals.webp", 82, alpha_quality=90)
    for name, source, left, top, side in (
        ("grass", "grass", 3600, 1700, 512), ("sand", "coast", 1500, 800, 512), ("rock", "coast", 6200, 700, 512),
        ("water", "terrain-materials", 616, 200, 304), ("enamel", "title-enamel", 891, 0, 512),
        ("walnut", "marquetry", 300, 0, 512), ("brass", "marquetry", 7424, 256, 512), ("steel", "control-materials", 2068, 2068, 512),
    ):
        webp(art(source).convert("RGB").crop((left, top, left + side, top + side)), f"swatches/{name}.webp", 84)


def decode(path: Path, rate: int = 8000) -> array:
    samples = array("h")
    samples.frombytes(subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                                     capture_output=True, check=True, timeout=60).stdout)
    return samples


def effects() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for path in sorted((ROOT / "pack/SOUND").glob("*.WAV")):
        if path.stem == "HIGHSCOR":
            continue
        samples = decode(ROOT / f"art/{path.stem.lower()}.flac")
        count = 44
        peaks = [max((abs(value) for value in samples[len(samples) * i // count:len(samples) * (i + 1) // count]), default=0) for i in range(count)]
        loudest = max(peaks)
        rows.append({"file": path.stem, "seconds": round(len(samples) / 8000, 2), "peaks": [round(9 * peak / loudest) for peak in peaks]})
    return rows


def postcards() -> list[dict[str, str]]:
    """The twelve challenge paintings with the game's own wording, and the lagoon."""
    from content import CAPTIONS

    english = table("TEXTE/SZENARIO.TXT")
    german = CAPTIONS["SZENARIO"]
    slugs = ("pier-trade", "guest-book", "island-crown", "reef-view", "west-wind", "still-lagoon")
    extra = ("headland-light", "dune-camp", "pier-cafe", "word-travels", "turning-tide", "far-shore")
    rows = [{"art": slug, "title": english[2 * i].strip(), "goal": english[2 * i + 1].strip(), "de": german[2 * i]}
                 for i, slug in enumerate(slugs)]
    rows += [{"art": slug, "title": english[13 + 2 * i].strip(), "goal": english[14 + 2 * i].strip()} for i, slug in enumerate(extra)]
    return [*rows, {"art": "lagoon-landing", "title": "Lagoon landing"}]


def stock() -> None:
    """Lists that belong to the pack: names, prices and texts come from its own game tables."""
    durations = {}
    for path in sorted((ROOT / "browser/previews").glob("*/FILMHI/*.webm")):
        seconds = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                 capture_output=True, check=True, text=True, timeout=60).stdout
        durations[f"{path.parts[-3]}/{path.stem.lower()}"] = round(float(seconds), 1)
    data = {"postcards": postcards(), "buildings": building_rows(), "press": press(), "films": durations,
            "megabytes": {path.stem: round(path.stat().st_size / 1e6) for path in sorted((ROOT / "art/cinema").glob("*.webm"))},
            "effects": effects(), "ground": ISLAND, "places": island_places()}
    SHOP.mkdir(exist_ok=True)
    lines = [f"  {key}: {json.dumps(value, ensure_ascii=False)}," for key, value in data.items()]
    text = "// Written by make_shop.py from the pack's own tables.\nexport default {\n" + "\n".join(lines) + "\n};\n"
    (SHOP / "stock.js").write_text(text, encoding="utf-8")


def card() -> None:
    """The picture that chat programs and the README show, printed by Chromium from the letters of the page."""
    page = (ROOT / "browser/index.html").read_text(encoding="utf-8")
    markup = page.split("<!-- letters: make_shop.py -->")[1].split("<!-- /letters -->")[0]
    scratch = ROOT / ".scratch"
    scratch.mkdir(exist_ok=True)
    (scratch / "card.html").write_text(f"""<!doctype html><base href="{SHOP.parent.as_uri()}/"><meta charset="utf-8"><style>
@font-face {{ font-family: Barlow; src: url(fonts/BarlowCondensed-ExtraBold.woff2) }}
body {{ margin: 0; width: 1200px; height: 630px; position: relative; overflow: hidden;
  background: radial-gradient(circle at 50% 528px, #ffbf3c 0 190px, #ffdf8a 0 250px, #fff1d2 0 320px, #c6ebf1 0 400px, #87d0ef 0 495px, #56b2ef 0 600px, #2e9be6 0) }}
p {{ position: absolute; inset: auto 0 0; margin: 0; height: 102px; line-height: 98px; background: #fff1d2; color: #05202b; text-align: center; font: 50px/100px Barlow }}
div {{ position: absolute; z-index: 1; left: 88px; top: 22px; width: 1024px; height: 499px }}
div > svg, img {{ position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible }}
img {{ clip-path: url(#letters-clip) }}
.wall {{ fill: #05202b }}
.letters-front path {{ fill: none; stroke: #fff; stroke-width: 9; stroke-linejoin: round }}
</style><div>{markup}</div><p>The free art and sound set for the 1996 resort game</p>""", encoding="utf-8")
    subprocess.run(["chromium", "--headless=new", f"--user-data-dir={scratch / 'chromium'}", "--hide-scrollbars", "--window-size=1200,630",
                    "--virtual-time-budget=4000", f"--screenshot={scratch / 'card.png'}", (scratch / "card.html").as_uri()],
                   check=True, capture_output=True, timeout=60)
    with Image.open(scratch / "card.png") as image:
        image.convert("RGB").save(SHOP / "card.jpg", quality=88, optimize=True, progressive=True)


PARTS = {"stock": stock, "letters": letters, "buildings": buildings, "landmarks": landmarks, "island": island, "cards": cards, "news": news,
         "sleeves": sleeves, "films": films, "shots": shots, "counter": counter, "card": card}

if __name__ == "__main__":
    for part in sys.argv[1:] or PARTS:
        if part in PARTS:
            PARTS[part]()
        elif part == "night":
            night()
