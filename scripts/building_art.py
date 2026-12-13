"""Generate paired building masks, color tiles, and native HAUSPOS rows."""
from collections.abc import Sequence
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from airfield_art import SURFACE_LIFT, AIRFIELD_SPRITES, SURFACE_TILE_HEIGHT, airfield_atlas_position, airport_tiles

from commercial_art import DINING_SLOTS, DINING_TERRACES, SHOP_SLOTS, commercial_artwork, commercial_position, sized_cutouts
from landmark_art import ATLAS_HEIGHT as LANDMARK_ATLAS_HEIGHT, FRAME_COUNTS as LANDMARK_FRAMES, HEIGHT as LANDMARK_HEIGHT, SCALE as LANDMARK_SCALE, atlas_position as landmark_position, landmark, landmark_tiles
from landscape_art import LANDSCAPE_CUTOUTS, LANDSCAPE_SQUARES, PARK_SLOTS, landscape_artwork, landscape_position
from sports_art import SPORTS_SLOTS, sports_position

WIDTH = 64
HEIGHT = 32
VARIANT_COUNT = 20
PALM_KIND = 12
CONSTRUCTION_KIND = 31
SITE_X = 256
BUNGALOW_KINDS = (13, 14)
BUNGALOW_HEIGHT = 48
BUNGALOW_Y = 128
TERRACE_HOTEL = 53
HOTEL_X = 384
HOTEL_HEIGHT = 64
HARBOR_KINDS = (88, 89, 90, 91)
HARBOR_X = 512
DUNE_CAMPSITE = 0
DUNE_CAMPSITE_CAPACITY = 30
SURF_RENTAL = 109
SURF_RENTAL_CAPACITY = 100
SURF_RENTAL_Y = BUNGALOW_Y + 4 * BUNGALOW_HEIGHT
DUNE_CAMPSITE_Y = SURF_RENTAL_Y + HEIGHT
LEISURE_SLOTS = {23: 0, 24: 1, 34: 2, 72: 3, 73: 7, 74: 11, 75: 15}
LEISURE_LARGE = (72, 73, 74, 75)
RIVER_BRIDGE_KIND = 11
RIVER_BRIDGE_Y = 736
RIVER_BRIDGE_HEIGHT = 40
SEA_BRIDGE_KIND = 52
SEA_BRIDGE_Y = RIVER_BRIDGE_Y + RIVER_BRIDGE_HEIGHT
SEA_BRIDGE_HEIGHT = 48
DETAIL_ATLAS_HEIGHT = LANDMARK_ATLAS_HEIGHT
assert SEA_BRIDGE_Y + SEA_BRIDGE_HEIGHT * 2 < DETAIL_ATLAS_HEIGHT


def leisure_position(kind: int, frame: int) -> tuple[int, int]:
    slot = LEISURE_SLOTS[kind] + frame
    return slot % 5 * 128, 480 + slot // 5 * HOTEL_HEIGHT


# The German and English asset tables agree on the native map geometry.
GEOMETRY = json.loads((Path(__file__).resolve().parents[1] / "building-geometry.json").read_text())
NATIVE_FOOTPRINTS: list[list[int]] = GEOMETRY["footprints"]
NATIVE_PALMS: list[list[int]] = GEOMETRY["palms"]
FOOTPRINTS = [(width, height) for width, height, _, _, _ in NATIVE_FOOTPRINTS]
ROTATED_BASE_KIND = {
    **{turn: kind for kind, (_, _, turn, _, _) in enumerate(NATIVE_FOOTPRINTS) if kind < turn},
    **dict.fromkeys(HARBOR_KINDS[1:], HARBOR_KINDS[0]),
}
# Aircraft capacity limits how many guests accounting can allocate on each island.
AIRFIELD_RULES = {
    40: (24, 650, 85_000, 1_900, 2_700),
    42: (48, 1150, 175_000, 4_600, 6_500),
    44: (75, 1700, 340_000, 9_200, 13_000),
    46: (105, 2400, 525_000, 18_000, 24_000),
    48: (200, 3600, 780_000, 38_000, 52_000),
    50: (280, 6500, 1_340_000, 98_000, 136_000),
    81: (24, 650, 85_000, 1_900, 2_700),
    83: (75, 1700, 340_000, 9_200, 13_000),
    85: (200, 3600, 780_000, 38_000, 52_000),
}


def footprints() -> list[tuple[int, int, int, int, int, int, int, int]]:
    first = 0
    rows = []
    for kind, (width, height, turn, variant_count, frame_count) in enumerate(NATIVE_FOOTPRINTS):
        span = width * height
        sheet = 9 if kind in (*BUNGALOW_KINDS, TERRACE_HOTEL, *HARBOR_KINDS, SURF_RENTAL, DUNE_CAMPSITE) else 1 if kind == PALM_KIND else (1,2,4,9)[kind%4]
        if kind in AIRFIELD_SPRITES:
            sheet = 4
        elif kind in SPORTS_SLOTS or kind in LANDSCAPE_CUTOUTS or kind in PARK_SLOTS:
            sheet = 2
        elif kind in DINING_SLOTS or kind in SHOP_SLOTS:
            sheet = 1
        elif kind in LEISURE_SLOTS or kind in LANDMARK_FRAMES or kind in (RIVER_BRIDGE_KIND, SEA_BRIDGE_KIND):
            sheet = 9
        rows.append((variant_count, turn, first, width, height, span, frame_count, sheet))
        first += frame_count
    assert first <= 673
    return rows


# Category and placement codes index dispatch tables in GFX, BAUEN and DATEN.
# They stay attached to native kind IDs while the economy is authored separately.
KIND_CODES = (
    (1, 0, 0, 1, 0), (3, 0, 0, 2, 1), (3, 0, 0, 2, 1), (2, 2, 0, 0, 0),
    (2, 2, 0, 0, 0), (4, 2, 0, 0, 1), (1, 4, 0, 2, 0), (1, 4, 0, 2, 0),
    (1, 6, 3, 2, 0), (3, 4, 0, 2, 0), (1, 8, 0, 2, 1), (0, -1, 0, 0, 0),
    (1, -1, 0, 2, 8), (5, 0, 0, 2, 1), (5, 0, 0, 2, 1), (5, 0, 0, 2, 1),
    (5, 0, 0, 2, 1), (5, 0, 2, 2, 1), (5, 0, 2, 2, 1), (4, 2, 0, 2, 1),
    (4, 2, 0, 2, 1), (2, 3, 0, 2, 0), (4, 3, 0, 2, 1), (1, 5, 0, 2, 1),
    (1, 5, 0, 0, 0), (5, 2, 0, 2, 1), (3, 8, 0, 2, 1), (3, 8, 0, 2, 1),
    (5, 11, 0, 2, 1), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0), (0, -1, 3, 2, 1),
    (5, 11, 0, 2, 1), (5, 11, 0, 2, 1), (1, 5, 0, 0, 0), (0, 5, 1, 2, 0),
    (1, -1, 3, 0, 0), (0, 5, 1, 2, 0), (5, 1, 2, 2, 1), (5, 1, 2, 2, 1),
    (4, 9, 0, 1, 0), (4, 9, 0, 1, 0), (5, 9, 0, 1, 0), (5, 9, 0, 1, 0),
    (5, 9, 2, 1, 0), (5, 9, 2, 1, 0), (5, 9, 2, 1, 0), (5, 9, 2, 1, 0),
    (5, 9, 2, 1, 0), (5, 9, 2, 1, 0), (6, 9, 2, 1, 0), (6, 9, 2, 1, 0),
    (0, -1, 0, 0, 0), (5, 1, 0, 2, 1), (5, 1, 0, 2, 1), (5, 1, 2, 2, 1),
    (5, 1, 2, 2, 1), (4, 3, 0, 2, 1), (1, 4, 0, 0, 0), (0, 3, 0, 2, 0),
    (0, 5, 1, 2, 0), (5, 2, 0, 2, 1), (5, 2, 2, 2, 1), (5, 3, 0, 2, 1),
    (5, 4, 0, 2, 1), (5, 4, 0, 2, 1), (5, 1, 2, 2, 1), (5, 1, 2, 2, 1),
    (5, 3, 2, 2, 1), (5, 5, 2, 2, 1), (5, 4, 2, 2, 1), (4, 2, 0, 2, 1),
    (5, 5, 0, 2, 1), (5, 5, 0, 2, 1), (5, 5, 0, 2, 1), (5, 5, 0, 2, 1),
    (1, 6, 0, 2, 0), (3, 6, 0, 2, 0), (3, 6, 0, 2, 0), (3, 6, 0, 2, 0),
    (3, 6, 0, 2, 0), (4, 9, 3, 1, 0), (4, 9, 3, 1, 0), (5, 9, 3, 1, 0),
    (5, 9, 3, 1, 0), (5, 9, 3, 1, 0), (5, 9, 3, 1, 0), (1, 6, 0, 2, 0),
    (3, 10, 0, 4, 4), (3, 10, 0, 5, 5), (3, 10, 0, 6, 6), (3, 10, 0, 7, 7),
    (3, 10, 0, 4, 4), (3, 10, 0, 5, 5), (3, 10, 0, 6, 6), (3, 10, 0, 7, 7),
    (3, 10, 0, 4, 4), (3, 10, 0, 5, 5), (3, 10, 0, 6, 6), (3, 10, 0, 7, 7),
    (3, 10, 2, 4, 4), (3, 10, 2, 5, 5), (3, 10, 2, 6, 6), (3, 10, 2, 7, 7),
    (5, 10, 2, 4, 4), (5, 10, 2, 5, 5), (5, 10, 2, 6, 6), (5, 10, 2, 7, 7),
    (0, 5, 1, 2, 0), (3, 4, 0, 0, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0),
    (0, 5, 1, 2, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0),
    (0, 5, 1, 0, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0),
    (0, 5, 1, 0, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0),
    (0, 5, 1, 2, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0),
)


def attributes() -> list[str]:
    rows = []
    for kind, ((width,height),(_,class_id,exclusion,terrain,slope)) in enumerate(
        zip(FOOTPRINTS, KIND_CODES, strict=True)
    ):
        area = width*height
        base_kind = ROTATED_BASE_KIND.get(kind, kind)
        capacity = area*(8+base_kind%6) if class_id >= 0 else 0
        duration = 3 * (2 + area // 2) if class_id >= 0 else 0
        if kind == DUNE_CAMPSITE:
            capacity = DUNE_CAMPSITE_CAPACITY
            duration = 4
        elif kind == SURF_RENTAL:
            capacity = SURF_RENTAL_CAPACITY
            duration = 12
        elif base_kind in AIRFIELD_RULES:
            duration, capacity, *_ = AIRFIELD_RULES[base_kind]
        score = 8+area*4+base_kind%5 if class_id >= 0 else 0
        row = (duration, duration, 1, capacity, score, class_id, exclusion, terrain, slope, 100)
        rows.append(" ".join(str(value) for value in row))
    return rows


def ai_rules() -> list[str]:
    # Bucket order follows SelectActorBuildingChoice. The last two rows are
    # alternate lodging rules used by the native table format.
    choices = ((9,10),(32,),(33,),(28,),(6,),(5,),(3,),(4,),(2,),(8,),(0,1),(0,1),(0,1))
    rows = []
    for ix, choice in enumerate(choices):
        if ix in (1,2,3):
            row = (-1,-1,-1,*(choice*4))
        else:
            class1,class2 = choice if len(choice)==2 else choice*2
            row = (-1,class1,class2,-1,-1,-1,-1)
        rows.append(" ".join(str(value) for value in row))
    return rows


def coordinates(frame: int) -> tuple[int, int]:
    index = frame % VARIANT_COUNT
    return index % 2 * WIDTH * 2, index // 2 * HEIGHT


def painted_sprite(
    master: Image.Image, cell: int, columns: int, size: tuple[int, int] = (60, HEIGHT - 1),
) -> tuple[Image.Image, Image.Image]:
    column, row = cell % columns, cell // columns
    width, height = master.width // columns, master.height // columns
    crop = master.crop((column * width, row * height,
                        (column + 1) * width, (row + 1) * height)).convert("RGB")
    # Key the even teal matte before resizing so it does not bleed into the native mask.
    matte_color = Image.new("RGB", crop.size, (37, 63, 74))
    red, green, blue = ImageChops.difference(crop, matte_color).split()
    alpha = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    alpha = alpha.point(lambda difference: 255 if difference > 25 else 0)
    crop.putalpha(alpha)
    trim = alpha.getbbox()
    assert trim is not None, cell
    sprite = ImageOps.contain(crop.crop(trim), size, Image.Resampling.LANCZOS)
    silhouette = sprite.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    return sprite.convert("RGB"), silhouette


def construction_site(variant: int) -> Image.Image:
    scale = 4
    sprite = Image.new("RGBA", (WIDTH * scale, HEIGHT * scale))
    draw = ImageDraw.Draw(sprite)

    def shape(points: tuple[tuple[int, int], ...], fill: str) -> None:
        draw.polygon([(x * scale, y * scale) for x, y in points], fill=fill)

    shape(((4, 17), (32, 3), (60, 17), (32, 31)), "#aa7953")
    shape(((8, 17), (32, 5), (56, 17), (32, 29)), "#c79b6c")
    shape(((17, 17), (32, 10), (47, 17), (32, 24)), "#8d8070")
    shape(((20, 16), (32, 10), (44, 16), (32, 22)), "#b9b2a1")
    shape(((20, 16), (32, 22), (32, 24), (20, 18)), "#797567")
    shape(((32, 22), (44, 16), (44, 18), (32, 24)), "#686454")
    x = (11, 38, 27)[variant]
    y = (14, 15, 22)[variant]
    shape(((x, y), (x + 9, y - 4), (x + 16, y), (x + 7, y + 4)), "#e1b780")
    shape(((x, y), (x + 7, y + 4), (x + 7, y + 6), (x, y + 2)), "#95653d")
    shape(((x + 7, y + 4), (x + 16, y), (x + 16, y + 2), (x + 7, y + 6)), "#ad784a")
    for px, py in ((10, 16), (31, 6), (53, 16), (32, 27)):
        draw.line((px * scale, (py - 5) * scale, px * scale, py * scale), fill="#6c4d38", width=scale)
        draw.point((px * scale, (py - 5) * scale), fill="#f4cb78")
    return sprite


def harbor_bungalow() -> Image.Image:
    scale = 4
    sprite = Image.new("RGBA", (96 * scale, BUNGALOW_HEIGHT * scale))
    draw = ImageDraw.Draw(sprite)

    def shape(points: tuple[tuple[int, int], ...], fill: str) -> None:
        draw.polygon([(x * scale, y * scale) for x, y in points], fill=fill)

    shape(((5, 18), (34, 4), (91, 32), (62, 46)), "#b39f75")
    shape(((9, 18), (34, 6), (86, 32), (62, 44)), "#d7c69b")
    shape(((20, 19), (64, 41), (64, 29), (20, 10)), "#e4c9a0")
    shape(((64, 41), (82, 32), (82, 23), (64, 29)), "#b39b77")
    shape(((17, 10), (35, 1), (80, 23), (62, 32)), "#466b70")
    shape(((17, 10), (29, 7), (74, 29), (62, 32)), "#799491")
    shape(((35, 1), (85, 24), (80, 27), (29, 7)), "#587f80")
    for x in range(20, 62, 3):
        y = 10 + (x - 17) / 2
        draw.line((x*scale, y*scale, (x+13)*scale, (y-7)*scale), fill="#36575f", width=2)
        draw.line(((x+1)*scale, y*scale, (x+14)*scale, (y-7)*scale), fill="#98bebe", width=1)
    shape(((17, 10), (62, 32), (62, 34), (17, 12)), "#754c32")
    shape(((62, 32), (82, 22), (82, 24), (62, 34)), "#44382e")
    for x, y in ((26, 17), (38, 23), (50, 29)):
        shape(((x, y), (x + 7, y + 3), (x + 7, y + 7), (x, y + 4)), "#365058")
        shape(((x, y), (x + 7, y + 3), (x + 7, y + 4), (x, y + 1)), "#adc2b6")
        shape(((x+3, y+1), (x+4, y+2), (x+4, y+6), (x+3, y+5)), "#f6e4b9")
        shape(((x-1, y+4), (x+8, y+8), (x+7, y+9), (x-2, y+5)), "#9d5534")
    shape(((69, 31), (76, 27), (76, 35), (69, 39)), "#655547")
    shape(((66, 41), (75, 36), (80, 38), (70, 43)), "#a48761")
    return sprite


def terrace_hotel() -> Image.Image:
    scale = 4
    sprite = Image.new("RGBA", (128 * scale, HOTEL_HEIGHT * scale))
    draw = ImageDraw.Draw(sprite)

    def shape(points: tuple[tuple[int, int], ...], fill: str) -> None:
        draw.polygon([(x * scale, y * scale) for x, y in points], fill=fill)

    shape(((14, 37), (64, 12), (114, 37), (64, 62)), "#9d9770")
    shape(((18, 36), (64, 13), (110, 36), (64, 59)), "#cec19a")
    shape(((24, 35), (64, 55), (64, 33), (24, 13)), "#d7aa84")
    shape(((64, 55), (104, 35), (104, 13), (64, 33)), "#b68263")
    shape(((24, 13), (64, 1), (104, 13), (64, 33)), "#96594a")
    shape(((24, 13), (64, 1), (64, 31)), "#ba7658")
    shape(((64, 1), (104, 13), (64, 31)), "#aa654d")
    for step in range(1, 10):
        y = 13 + step * 2
        for side in (-1, 1):
            draw.line((64*scale, y*scale, (64+side*(y-1)/0.8)*scale,
                       (y-(y-1)/1.6)*scale), fill="#854e3c", width=2)
    shape(((42, 13), (64, 6), (85, 13), (64, 24)), "#e1c299")
    shape(((42, 13), (64, 24), (64, 27), (42, 16)), "#806954")
    shape(((64, 24), (85, 13), (85, 16), (64, 27)), "#a68b67")
    shape(((56, 14), (64, 10), (75, 15), (66, 19)), "#537e87")
    shape(((54, 13), (63, 8), (76, 14), (67, 17)), "#91a8a2")
    shape(((57, 51), (57, 43), (64, 46), (64, 55)), "#694e45")
    shape(((64, 46), (71, 43), (71, 51), (64, 55)), "#5f5143")
    for x, y in ((31, 22), (42, 27), (53, 33)):
        for dy in (0, 9):
            window = y + dy
            shape(((x, window), (x + 6, window + 3), (x + 6, window + 7), (x, window + 4)), "#375663")
            right = 128 - x
            shape(((right, window), (right - 6, window + 3), (right - 6, window + 7), (right, window + 4)), "#314c55")
            for left, side in ((x, 1), (right, -1)):
                draw.line(((left+side*3)*scale, (window+1)*scale,
                           (left+side*3)*scale, (window+6)*scale), fill="#e1c997", width=3)
                draw.line(((left-side)*scale, (window+4)*scale,
                           (left+side*7)*scale, (window+8)*scale), fill="#fff0c6", width=5)
                draw.line(((left-side)*scale, (window+5)*scale,
                           (left+side*7)*scale, (window+9)*scale), fill="#794638", width=3)
    shape(((51, 54), (63, 60), (78, 53), (67, 48)), "#af956e")
    shape(((57, 50), (65, 46), (74, 50), (66, 54)), "#e2c889")
    return sprite


def harbor_pier(ascending: bool) -> Image.Image:
    scale = 4
    sprite = Image.new("RGBA", (96 * scale, BUNGALOW_HEIGHT * scale))
    draw = ImageDraw.Draw(sprite)

    def point(u: int, v: int, z: int = 0) -> tuple[int, int]:
        if ascending:
            x, y = 9 + u + v, 37 + (v - u) / 2 - z
        else:
            x, y = 25 + u - v, 9 + (u + v) / 2 - z
        return round(x * scale), round(y * scale)

    def plane(u: int, v: int, end: int, far: int, z: int, fill: str) -> None:
        draw.polygon((point(u, v, z), point(end, v, z), point(end, far, z), point(u, far, z)), fill)

    base = (point(0, 0), point(60, 0), point(60, 16), point(0, 16))
    draw.polygon(base, "#79573f")
    plane(0, 0, 60, 16, 2, "#d0ae78")
    for u in range(24, 60, 7):
        draw.line((point(u, 0, 2), point(u, 16, 2)), fill="#997450", width=scale)
    draw.polygon((point(3, 13, 2), point(22, 13, 2), point(22, 13, 10), point(3, 13, 10)), "#dce1cc")
    draw.polygon((point(22, 2, 2), point(22, 13, 2), point(22, 13, 10), point(22, 2, 10)), "#abb9af")
    plane(2, 1, 23, 14, 10, "#507c82")
    draw.line((point(3, 7, 12), point(22, 7, 12)), fill="#7b9d9d", width=scale * 2)
    for u, v in ((29, 15), (45, 15), (58, 15), (58, 1)):
        draw.line((point(u, v, 2), point(u, v, 8)), fill="#654c38", width=2 * scale)
    return sprite


def two_tile_piece(image: Image.Image, side: int) -> Image.Image:
    tile = Image.new("RGBA", (WIDTH, BUNGALOW_HEIGHT))
    half = image.crop((48 * side, 0, 48 * (side + 1), BUNGALOW_HEIGHT))
    tile.paste(half, (16 * side, 0))
    return tile


def paste_masked_tile(sheet: Image.Image, tile: Image.Image, x: int, y: int) -> None:
    mask = tile.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    assert x + 2 * WIDTH <= sheet.width and y + tile.height <= sheet.height
    sheet.paste(tile.convert("RGB"), (x, y), mask)
    bounds = (x + WIDTH, y, x + 2 * WIDTH, y + tile.height)
    sheet.paste("white", bounds)
    sheet.paste("black", bounds, mask)


def river_bridge(frame: int) -> Image.Image:
    scale = 8
    bridge = Image.new("RGBA", (WIDTH * scale, RIVER_BRIDGE_HEIGHT * scale))
    draw = ImageDraw.Draw(bridge)

    def point(t: float, across: float, depth: float = 0) -> tuple[int, int]:
        return round((16 + 32*t - across*.45)*scale), round((15 + 16*t + across*.90 + depth)*scale)

    def deck(width: float, depth: float, fill: str) -> None:
        draw.polygon([point(t,a,depth) for t,a in ((0,-width),(1,-width),(1,width),(0,width))], fill=fill)

    deck(3.6, 3, "#5f4234")
    deck(3.6, 0, "#aa8259" if frame < 2 else "#a98d6a")
    for step in range(1, 8):
        t = step / 8
        draw.line((point(t,-3.4),point(t,3.4)), fill="#795c45", width=4)
    for edge in (-3.5,3.5):
        draw.line((point(0,edge,-2),point(1,edge,-2)), fill="#ebd2a1", width=9)
        for t in (0,.33,.67,1):
            draw.line((point(t,edge,-2),point(t,edge,1)), fill="#654a37", width=7)
    return ImageOps.mirror(bridge) if frame % 2 else bridge


def sea_bridge(frame: int) -> Image.Image:
    scale = 8
    art = Image.new("RGBA", (WIDTH * scale, SEA_BRIDGE_HEIGHT * scale))
    draw = ImageDraw.Draw(art)
    start, end = ((0, 9), (9, 0), (9, 0), (0, 9), (0, 0), (0, 0))[frame]

    def point(t: float, across: float, depth: float = 0) -> tuple[int, int]:
        return (round((16 + 32*t - across*.45)*scale),
                round((15 + start + (16 + end-start)*t + across*.90 + depth)*scale))

    for t in (.24, .76):
        draw.polygon((point(t,-2), point(t,2), point(t,2,7), point(t,-2,7)), fill="#646b65")
    for width, depth, color in ((4, 3, "#576468"), (4, 0, "#9c9585"), (2.8, 0, "#6b685d")):
        draw.polygon([point(t, a, depth) for t,a in ((0,-width),(1,-width),(1,width),(0,width))],
                     fill=color)
    for across in (-3.8, 3.8):
        draw.line((point(0,across,-2),point(1,across,-2)), fill="#e1d5ab", width=9)
        for t in (0,.33,.67,1):
            draw.line((point(t,across,-2),point(t,across,1)), fill="#686f65", width=7)
    draw.line((point(.07,0), point(.93,0)), fill="#d3c4a2", width=4)
    return ImageOps.mirror(art) if frame % 2 else art


def square_building_tiles(sprite: Image.Image) -> list[Image.Image]:
    # The native footprint paints the back, right, left, then front pieces.
    regions = ((48, 0, 80, 32), (80, 0, 128, 64), (0, 0, 48, 64), (48, 32, 80, 64))
    tiles = []
    for region, origin in zip(regions, (32, 64, 0, 32), strict=True):
        tile = Image.new("RGBA", (WIDTH, HOTEL_HEIGHT))
        tile.paste(sprite.crop(region), (region[0] - origin, region[1]))
        tiles.append(tile)
    return tiles


def building_sheet(size: tuple[int, int], seed: int, art: Path, bank: str) -> Image.Image:
    sheet = Image.new("RGB", size)
    with Image.open(art / "resort-buildings.webp") as master:
        buildings = [painted_sprite(master, cell, 4) for cell in range(16)]
    with Image.open(art / "island-services.webp") as master:
        palm, *services = [painted_sprite(master, cell, 2) for cell in range(4)]
    sprites = [palm, *buildings, *services]
    assert len(sprites) == VARIANT_COUNT
    for index, (sprite, silhouette) in enumerate(sprites):
        x, y = coordinates(index)
        assert x + 2 * WIDTH <= sheet.width and y + HEIGHT <= sheet.height
        color = Image.new("RGB", (WIDTH, HEIGHT))
        mask = Image.new("RGB", color.size, "white")
        position = ((WIDTH - sprite.width) // 2, HEIGHT - sprite.height - 1)
        tint = ImageEnhance.Color(sprite).enhance(0.88 + (seed % 15) / 100)
        color.paste(tint, position, silhouette)
        mask.paste("black", (*position, position[0] + sprite.width, position[1] + sprite.height), silhouette)
        sheet.paste(color, (x, y))
        sheet.paste(mask, (x + WIDTH, y))
    if bank == "GFXHAUS1":
        scale = 16
        grove = Image.new("RGBA", (5 * WIDTH * scale, 2 * HEIGHT * scale))
        for frame in range(10):
            tree = map_palm(frame, scale)
            grove.paste(tree, (frame % 5 * tree.width, frame // 5 * tree.height))
            tile = tree.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            paste_masked_tile(sheet, tile, *palm_position(frame))
        grove.save(art / "map-palms.webp", lossless=True)
        for kind, sprite in commercial_artwork(art).items():
            tiles = square_building_tiles(sprite) if kind in (*DINING_TERRACES, 63) else [sprite]
            if kind == 21:
                tiles.append(ImageEnhance.Brightness(sprite).enhance(1.12))
            elif kind == 59:
                tiles.append(ImageOps.mirror(sprite))
            for frame, tile in enumerate(tiles):
                x, y = commercial_position(kind, frame)
                paste_masked_tile(sheet, tile, x, y)
    if bank == "GFXHAUS5":
        for x, y, tile in airport_tiles(art):
            paste_masked_tile(sheet, tile, x, y)
    if bank == "GFXHAUS6":
        ornaments, facilities = landscape_artwork(art)
        for x, y, tile in facilities:
            paste_masked_tile(sheet, tile, x, y)
        for kind, sprite in ornaments.items():
            tiles = square_building_tiles(sprite) if kind in LANDSCAPE_SQUARES else [sprite]
            for frame, tile in enumerate(tiles):
                x, y = landscape_position(kind, frame)
                paste_masked_tile(sheet, tile, x, y)
    if bank == "GFXHAUS9":
        with Image.open(art / "leisure-facilities.webp") as artwork:
            leisure_master = artwork.convert("RGBA")
        leisure = sized_cutouts(leisure_master, LEISURE_SLOTS, LEISURE_LARGE, 4)
        for kind, sprite in leisure.items():
            tiles = square_building_tiles(sprite) if kind in LEISURE_LARGE else [sprite]
            for frame, tile in enumerate(tiles):
                x, y = leisure_position(kind, frame)
                paste_masked_tile(sheet, tile, x, y)
        cell_width = 128 * LANDMARK_SCALE
        cell_height = LANDMARK_HEIGHT * LANDMARK_SCALE
        landmark_gallery = Image.new("RGBA", (3 * cell_width, 3 * cell_height))
        with Image.open(art / "landmark-renders.webp") as landmark_renders:
            for index, kind in enumerate(LANDMARK_FRAMES):
                sprite = landmark(landmark_renders, kind)
                x = (index % 3) * cell_width + (cell_width - sprite.width) // 2
                landmark_gallery.alpha_composite(sprite, (x, (index // 3) * cell_height))
                for frame, tile in enumerate(landmark_tiles(sprite, kind)):
                    x, y = landmark_position(kind, frame)
                    paste_masked_tile(sheet, tile, x, y)
        master = Image.new("RGBA", (WIDTH * 4 * 3, HEIGHT * 4))
        for variant in range(3):
            artwork = construction_site(variant)
            master.paste(artwork, (variant * WIDTH * 4, 0))
            tile = artwork.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            paste_masked_tile(sheet, tile, SITE_X, variant * HEIGHT)
        master.save(art / "construction-sites.webp", lossless=True)
        bungalow = harbor_bungalow()
        hotel = terrace_hotel()
        pier_down, pier_up = harbor_pier(False), harbor_pier(True)
        detail_y = master.height + bungalow.height + hotel.height
        details = Image.new("RGBA", (master.width, detail_y + pier_down.height + HEIGHT * 8))
        details.paste(master, (0, 0))
        details.paste(bungalow, ((details.width - bungalow.width) // 2, master.height))
        details.paste(hotel, ((details.width - hotel.width) // 2, master.height + bungalow.height))
        details.paste(pier_down, (0, detail_y))
        details.paste(pier_up, (pier_down.width, detail_y))
        for index, (filename, sheet_y, frames) in enumerate((
            ("surf-rental.webp", SURF_RENTAL_Y, 1),
            ("dune-campsite.webp", DUNE_CAMPSITE_Y, NATIVE_FOOTPRINTS[DUNE_CAMPSITE][4]),
        )):
            with Image.open(art / filename) as source:
                sprite = source.convert("RGBA")
            opaque = sprite.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
            assert opaque is not None
            sprite = ImageOps.contain(sprite.crop(opaque), ((WIDTH - 4) * 4, (HEIGHT - 2) * 4), Image.Resampling.LANCZOS)
            detail_bottom = detail_y + pier_down.height + HEIGHT * 4 * (index + 1)
            details.paste(sprite, ((details.width - sprite.width) // 2, detail_bottom - sprite.height))
            native_sprite = Image.new("RGBA", (WIDTH, HEIGHT))
            sprite = sprite.resize((round(sprite.width / 4), round(sprite.height / 4)), Image.Resampling.LANCZOS)
            native_sprite.paste(sprite, ((WIDTH - sprite.width) // 2, HEIGHT - sprite.height - 1))
            for frame in range(frames):
                paste_masked_tile(sheet, native_sprite, SITE_X, sheet_y + frame * HEIGHT)
        bridge_gallery_height = (RIVER_BRIDGE_HEIGHT + SEA_BRIDGE_HEIGHT) * 8
        bridge_y = leisure_master.height + details.height
        gallery = Image.new("RGBA", (max(leisure_master.width, details.width, landmark_gallery.width),
                                     bridge_y + bridge_gallery_height + landmark_gallery.height))
        gallery.alpha_composite(leisure_master, ((gallery.width-leisure_master.width)//2, 0))
        gallery.alpha_composite(details, ((gallery.width-details.width)//2, leisure_master.height))
        for frame in range(4):
            bridge = river_bridge(frame)
            left = (gallery.width - WIDTH*32)//2 + frame*WIDTH*8
            gallery.alpha_composite(bridge, (left, bridge_y))
            native = bridge.resize((WIDTH,RIVER_BRIDGE_HEIGHT), Image.Resampling.LANCZOS)
            paste_masked_tile(sheet, native, frame*WIDTH*2, RIVER_BRIDGE_Y)
        for frame in range(6):
            span = sea_bridge(frame)
            gallery.alpha_composite(span, (frame * WIDTH * 8, bridge_y + RIVER_BRIDGE_HEIGHT * 8))
            native = span.resize((WIDTH, SEA_BRIDGE_HEIGHT), Image.Resampling.LANCZOS)
            paste_masked_tile(sheet, native, frame % 3 * WIDTH * 2, SEA_BRIDGE_Y + frame // 3 * SEA_BRIDGE_HEIGHT)
        gallery.alpha_composite(landmark_gallery, ((gallery.width - landmark_gallery.width) // 2,
                                                   bridge_y + bridge_gallery_height))
        gallery.save(art / "building-details.webp", lossless=True)
        native = bungalow.resize((96, BUNGALOW_HEIGHT), Image.Resampling.LANCZOS)
        for orientation, image in enumerate((native, ImageOps.mirror(native))):
            for frame in range(2):
                # The second tile sits 16 pixels lower in both views, so its descriptor lifts it back to the shared roofline.
                side = frame ^ orientation
                tile = two_tile_piece(image, side)
                y = BUNGALOW_Y + (2 * orientation + frame) * BUNGALOW_HEIGHT
                paste_masked_tile(sheet, tile, SITE_X, y)
        native_hotel = hotel.resize((128, HOTEL_HEIGHT), Image.Resampling.LANCZOS)
        for frame, tile in enumerate(square_building_tiles(native_hotel)):
            paste_masked_tile(sheet, tile, HOTEL_X, frame * HOTEL_HEIGHT)
        down = pier_down.resize((96, BUNGALOW_HEIGHT), Image.Resampling.LANCZOS)
        up = pier_up.resize((96, BUNGALOW_HEIGHT), Image.Resampling.LANCZOS)
        for orientation, image in enumerate((down, up, ImageOps.mirror(up), ImageOps.mirror(down))):
            for frame in range(2):
                tile = two_tile_piece(image, frame ^ (orientation % 2))
                paste_masked_tile(sheet, tile, HARBOR_X, (2 * orientation + frame) * BUNGALOW_HEIGHT)
    return sheet.filter(ImageFilter.UnsharpMask(radius=.85, percent=38, threshold=5))


def positions() -> list[str]:
    rows = []
    sprite_by_kind = {
        1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9,
        10: 10, 11: 11, 15: 1, 16: 1, 17: 12, 18: 12,
        28: 17, 32: 18, 33: 18, 54: 12, 76: 11, 87: 14,
    }
    class_sprite = {0: 2, 1: 12, 2: 5, 3: 15, 4: 6, 5: 7, 6: 11, 8: 10, 9: 13}
    for kind, (_, _, first, _, _, _, frame_count, _) in enumerate(footprints()):
        assert len(rows) == first
        sprite = sprite_by_kind.get(kind, class_sprite.get(KIND_CODES[kind][1], 1))
        for frame in range(frame_count):
            index = 1 + sprite
            height, lift = HEIGHT, 7
            x, y = coordinates(index)
            if kind == PALM_KIND:
                x, y = palm_position(frame)
            elif kind == RIVER_BRIDGE_KIND:
                height = RIVER_BRIDGE_HEIGHT
                x, y = frame * WIDTH * 2, RIVER_BRIDGE_Y
            elif kind == SEA_BRIDGE_KIND:
                height = SEA_BRIDGE_HEIGHT
                x, y = frame % 3 * WIDTH * 2, SEA_BRIDGE_Y + frame // 3 * SEA_BRIDGE_HEIGHT
            elif kind == CONSTRUCTION_KIND:
                x, y = SITE_X, frame * HEIGHT
            elif kind in BUNGALOW_KINDS:
                height, lift = BUNGALOW_HEIGHT, 7 + 16 * frame
                x, y = SITE_X, BUNGALOW_Y + (2 * BUNGALOW_KINDS.index(kind) + frame) * height
            elif kind in HARBOR_KINDS:
                height, lift = BUNGALOW_HEIGHT, 7 + 16 * frame
                x, y = HARBOR_X, (2 * HARBOR_KINDS.index(kind) + frame) * height
            elif kind == DUNE_CAMPSITE:
                x, y = SITE_X, DUNE_CAMPSITE_Y + frame * HEIGHT
            elif kind == SURF_RENTAL:
                x, y = SITE_X, SURF_RENTAL_Y
            elif kind in AIRFIELD_SPRITES:
                height, lift = SURFACE_TILE_HEIGHT, SURFACE_LIFT
                x, y = airfield_atlas_position(kind, frame)
            elif kind in SPORTS_SLOTS:
                height, lift = SURFACE_TILE_HEIGHT, SURFACE_LIFT
                x, y = sports_position(kind, frame)
            elif kind in DINING_SLOTS or kind in SHOP_SLOTS:
                x, y = commercial_position(kind, frame)
                if kind in (*DINING_TERRACES, 63):
                    height = HOTEL_HEIGHT
                    lift += 16 * (frame % 2 + frame // 2)
            elif kind in LANDSCAPE_CUTOUTS or kind in PARK_SLOTS:
                x, y = landscape_position(kind, frame)
                if kind in PARK_SLOTS:
                    height, lift = SURFACE_TILE_HEIGHT, SURFACE_LIFT
                elif kind in LANDSCAPE_SQUARES:
                    height = HOTEL_HEIGHT
                    lift += 16 * (frame % 2 + frame // 2)
            elif kind in LANDMARK_FRAMES:
                x, y = landmark_position(kind, frame)
                height = LANDMARK_HEIGHT
                if frame_count == 1:
                    lift += height - HEIGHT
                else:
                    grid = 3 if frame_count == 9 else 2
                    row, column = divmod(frame, grid)
                    lift += height - HOTEL_HEIGHT + 16 * (row + column)
                    if grid == 3 and (row > 1 or column > 1):
                        lift = height - HEIGHT + 7
            elif kind in LEISURE_SLOTS:
                x, y = leisure_position(kind, frame)
                if kind in LEISURE_LARGE:
                    height = HOTEL_HEIGHT
                    lift += 16 * (frame % 2 + frame // 2)
            elif kind == TERRACE_HOTEL:
                height = HOTEL_HEIGHT
                lift = 7 + 16 * (frame % 2 + frame // 2)
                x, y = HOTEL_X, frame * height
            # Preserve terrain under the transparent edges of surface sprites.
            fields = (height, WIDTH, x, y, x+WIDTH, y, lift, 0, 0, 0, 1, 0)
            rows.append("".join(f"{value:5d}" for value in fields))
    return rows + [rows[0]] * (673 - len(rows))


def footprint_rows() -> list[str]:
    return ["".join(f"{value:5d}" for value in row) for row in footprints()]


def construction_weights(names: Sequence[str]) -> list[str]:
    rows = []
    for kind in range(259):
        if kind < len(FOOTPRINTS) and KIND_CODES[kind][1] >= 0:
            width, height = FOOTPRINTS[kind]
            scale = width * height
            rating = min(42, 2 * scale + ROTATED_BASE_KIND.get(kind, kind) % 7)
            fields = (rating, *(max(1, 8 + region - scale) for region in range(6)))
            label = names[kind][:23]
        else:
            fields = (0,) * 7
            label = ""
        row = "".join(f"{value:5d}" for value in fields)
        if label or kind == 258:
            row += f" {label:23}{min(kind,255):4d}"
        rows.append(row)
    return [*rows, ""]


def palm_positions() -> list[tuple[int, int, int, int, int, int, int, int, int]]:
    rows = []
    x = 0
    for width, height, lift, offset_x in NATIVE_PALMS:
        rows.append((height, width, x + width, 0, x, 0, lift, offset_x, 0))
        x += 2*width
    return rows


def palm_position(frame: int) -> tuple[int, int]:
    return 0, 320 + frame * HEIGHT


def map_palm(frame: int, scale: int) -> Image.Image:
    tile = Image.new("RGBA", (WIDTH * scale, HEIGHT * scale))
    width, height = NATIVE_PALMS[frame % len(NATIVE_PALMS)][:2]
    tree = palm_tree((width + 5) * scale, min(29, height) * scale, frame)
    left, base = (tile.width - tree.width) // 2, 29 * scale
    # Project each tree from its own foot, including the bend in its trunk.
    shadow = tree.getchannel("A").transform(
        tile.size, Image.Transform.AFFINE, (1, 2, -left-2*base, 0, 4, tree.height-4*base),
        Image.Resampling.BICUBIC,
    )
    tile.paste("#506332", (0, 0, *tile.size), shadow)
    tile.alpha_composite(tree, (left, base-tree.height))
    return tile


def palm_tree(width: int, height: int, index: int) -> Image.Image:
    tree = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(tree)
    lean = (.08, -.13, .04, -.08, .16, -.12, .1, -.04, -.16, .14)[index]
    crown = width * (.5 + lean * .35)
    top = width * .36
    for segment in range(40):
        t = segment / 39
        x = crown + width * lean * (1 - t) * (1 - 3 * t)
        y = height - width * .04 - (height - top - width * .04) * t
        radius = width * (.071 - .029 * t)
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill="#583627")
        draw.ellipse((x-radius*.86, y-radius*.45, x+radius*.26, y+radius*.88),
                     fill="#f1c681" if segment % 3 else "#ad6b38")

    for u, v in ((-.07, .06), (.07, .045), (0, .11)):
        x, y, r = crown+u*width, top+v*width, width*.053
        draw.ellipse((x-r, y-r, x+r, y+r), fill="#733e1c")
        draw.ellipse((x-r, y-r, x+r*.46, y+r*.46), fill="#ed9c35")
    # Project arching fronds back to front at the map's 2:1 viewing angle.
    for tier in range(2):
        count = 9 - tier * 2
        angles = [math.tau * n / count + index * .83 + tier * .43 for n in range(count)]
        for angle in sorted(angles, key=math.sin):
            dx, depth = math.cos(angle), math.sin(angle)
            length = width * (.47 - tier * .12) * (.96 + .07 * math.sin(index + angle * 3))
            light = round(32 * (depth - dx) + 48 * tier)
            rib = []
            for step in range(22):
                t = step / 22
                x = crown + dx * length * t
                y = top + length * t * (.5 * depth - 1.24 + (1.41 - .65 * tier) * t)
                spread = length * (.12 + .155 * math.sin(math.pi * t)) * (1 - t**3)
                for side in (-1, 1):
                    tint = light + (26 if side == 1 else -8) + step + (13 if step % 4 == 0 else 0)
                    color = (max(8, 37 + tint), 83 + tint, max(20, 52 - tint // 6))
                    tip = (x - side * depth * spread + dx * spread * .55,
                           y + (.65 + .5 * side * dx) * spread)
                    draw.polygon(((x, y), tip, (x+dx*length*.092, y+depth*length*.046)), fill=color)
                rib.append((x, y))
            draw.line(rib, fill="#d5cf67" if tier else "#79a541", width=max(1, width//65))
    return tree


def palm_sheet(size: tuple[int, int], master_path: Path) -> Image.Image:
    from animation_art import native_sprite

    sheet = Image.new("RGB", size)
    scale = 16
    master = Image.new("RGBA", (size[0] * scale // 2, size[1] * scale))
    for index, (height, width, x, y, mx, my, *_) in enumerate(palm_positions()):
        tree = palm_tree(width * scale, height * scale, index)
        master.paste(tree, (mx * scale // 2, (size[1] - height) * scale))
        color, mask = native_sprite(tree, (width, height))
        sheet.paste(mask, (mx, my))
        sheet.paste(color, (x, y))
    master.save(master_path, lossless=True)
    return sheet
