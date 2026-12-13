"""Generate paired building masks, color tiles, and native HAUSPOS rows."""
from collections.abc import Sequence
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from airfield_art import SURFACE_LIFT, AIRFIELD_SPRITES, SURFACE_TILE_HEIGHT, airfield_atlas_position, airport_tiles

from commercial_art import DINING_SLOTS, DINING_TERRACES, SHOP_SLOTS, commercial_artwork, commercial_position, sized_cutouts
from landmark_art import ATLAS_HEIGHT as LANDMARK_ATLAS_HEIGHT, FRAME_COUNTS as LANDMARK_FRAMES, HEIGHT as LANDMARK_HEIGHT, SCALE as LANDMARK_SCALE, atlas_position as landmark_position, landmark, landmark_tiles, square_building_tiles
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
        with Image.open(art / "resort-renders.webp") as source:
            resort = source.convert("RGBA")
        scale = LANDMARK_SCALE
        assert resort.size == (192 * scale, 240 * scale)
        resort.crop((0, 0, resort.width, HEIGHT * scale)).save(art / "construction-sites.webp", lossless=True)
        details = Image.new("RGBA", (resort.width, resort.height + HEIGHT * 8))
        details.paste(resort)
        for index, (filename, sheet_y, frames) in enumerate((
            ("surf-rental.webp", SURF_RENTAL_Y, 1),
            ("dune-campsite.webp", DUNE_CAMPSITE_Y, NATIVE_FOOTPRINTS[DUNE_CAMPSITE][4]),
        )):
            with Image.open(art / filename) as source:
                sprite = source.convert("RGBA")
            opaque = sprite.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
            assert opaque is not None
            sprite = ImageOps.contain(sprite.crop(opaque), ((WIDTH - 4) * 4, (HEIGHT - 2) * 4), Image.Resampling.LANCZOS)
            detail_bottom = resort.height + HEIGHT * 4 * (index + 1)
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

        def piece(x: int, y: int, width: int, height: int) -> Image.Image:
            bounds = (x*scale, y*scale, (x+width)*scale, (y+height)*scale)
            return resort.crop(bounds).resize((width, height), Image.Resampling.LANCZOS)

        for frame in range(3):
            tile = piece(frame * WIDTH, 0, WIDTH, HEIGHT)
            paste_masked_tile(sheet, tile, SITE_X, frame * HEIGHT)
        hotel = piece(32, 80, 128, HOTEL_HEIGHT)
        for frame, tile in enumerate(square_building_tiles(hotel)):
            paste_masked_tile(sheet, tile, HOTEL_X, frame * HOTEL_HEIGHT)
        # The second tile sits 16 pixels lower. Its descriptor lifts it to the shared roofline.
        for x, top, row, kinds in ((SITE_X, BUNGALOW_Y, 32, BUNGALOW_KINDS),
                                    (HARBOR_X, 0, 144, HARBOR_KINDS)):
            for orientation in range(len(kinds)):
                image = piece(96 * (orientation % 2), row + BUNGALOW_HEIGHT * (orientation // 2),
                              96, BUNGALOW_HEIGHT)
                for frame in range(2):
                    left = 32 * (frame ^ (orientation % 2))
                    tile = image.crop((left, 0, left + WIDTH, BUNGALOW_HEIGHT))
                    if frame == 0:
                        # The nearer tile owns the whole 32-pixel overlap.
                        start = 32 - left
                        tile.paste((0, 0, 0, 0), (start, 0, start + 32, BUNGALOW_HEIGHT))
                    paste_masked_tile(sheet, tile, x, top + (2 * orientation + frame) * BUNGALOW_HEIGHT)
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
