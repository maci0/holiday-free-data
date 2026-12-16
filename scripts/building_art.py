"""Generate paired building masks, color tiles, and native HAUSPOS rows."""
from collections.abc import Sequence
from functools import cache
import json
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from art_export import save_gallery
from airfield_art import SURFACE_LIFT, AIRFIELD_SPRITES, SURFACE_TILE_HEIGHT, airfield_atlas_position, airport_tiles

from commercial_art import COMMERCIAL_ATLAS_HEIGHT, DINING_SLOTS, DINING_TERRACES, FULL_TILE_HEIGHT, FULL_TILE_KINDS, FULL_TILE_LIFT, SHOP_SLOTS, commercial_artwork, commercial_position, fit_cutout
from district_art import DISTRICT_KINDS, district_models, district_pieces
from landmark_art import ATLAS_HEIGHT as LANDMARK_ATLAS_HEIGHT, FRAME_COUNTS as LANDMARK_FRAMES, HEIGHT as LANDMARK_HEIGHT, ORIGIN_Y as LANDMARK_ORIGIN, SCALE as LANDMARK_SCALE, WIDTH as LANDMARK_WIDTH, atlas_position as landmark_position, landmark, landmark_strips, landmark_tiles, map_sprite as landmark_sprite, map_strips, split_map_strips, square_building_tiles
from landscape_art import LANDSCAPE_CUTOUTS, LANDSCAPE_SQUARES, PARK_SLOTS, landscape_artwork, landscape_position
from sports_art import OLD_PARK, SPORTS_SLOTS, sports_position
from terrain_art import _terrain_mask

WIDTH = 64
HEIGHT = 32
VARIANT_COUNT = 20
BIKE_HIRE = 10
BIKE_HIRE_HEIGHT = 48
BIKE_HIRE_LIFT = BIKE_HIRE_HEIGHT - HEIGHT
VILLAGE_SLOTS = {1: 2, 2: 3, BIKE_HIRE: 11}
PALM_KIND = 12
CACTUS_FRAME = 7
SAPLING_RECTS = ((13, 8, 320, 16, 312, 16), (16, 14, 326, 0, 312, 0))
PLANT_RENDER_SHEETS = {
    "Flowering cactus": "art/cactus.webp",
    "Two young palms": "art/palm-saplings.webp",
}
CONSTRUCTION_KIND = 31
SITE_X = 256
BUNGALOW_KINDS = (13, 14)
BUNGALOW_HEIGHT = 48
BUNGALOW_Y = 128
TERRACE_HOTEL = 53
HOTEL_X = 384
SQUARE_HEIGHT = 64
HOTEL_HEIGHT = 120
HOTEL_TOP = HEIGHT + BUNGALOW_HEIGHT
HARBOR_TOP = HOTEL_TOP + HOTEL_HEIGHT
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
LEISURE_TOP_EDGES = {23: -6, 24: -6, 34: -21, 72: -31, 73: -19, 74: -35, 75: -30}
LEISURE_STRIPS = {kind: map_strips(2 if kind in LEISURE_LARGE else 1, top, edge_overlap=1)
                  for kind, top in LEISURE_TOP_EDGES.items()}
RIVER_BRIDGE_KIND = 11
RIVER_BRIDGE_Y = 736
RIVER_BRIDGE_HEIGHT = 40
SEA_BRIDGE_KIND = 52
SEA_BRIDGE_Y = RIVER_BRIDGE_Y + RIVER_BRIDGE_HEIGHT
SEA_BRIDGE_HEIGHT = 48
DETAIL_ATLAS_HEIGHT = LANDMARK_ATLAS_HEIGHT
assert SEA_BRIDGE_Y + SEA_BRIDGE_HEIGHT * 2 < DETAIL_ATLAS_HEIGHT

BUILDING_PREVIEW_KINDS = {
    "GFXHAUS1": (*DINING_SLOTS, *SHOP_SLOTS, PALM_KIND, *DISTRICT_KINDS),
    "GFXHAUS5": (*AIRFIELD_SPRITES, 2, 10),
    "GFXHAUS6": (*SPORTS_SLOTS, *PARK_SLOTS, *LANDSCAPE_CUTOUTS, 1),
    "GFXHAUS9": (*LEISURE_SLOTS, CONSTRUCTION_KIND, *BUNGALOW_KINDS, TERRACE_HOTEL, *HARBOR_KINDS,
                 SURF_RENTAL, DUNE_CAMPSITE, RIVER_BRIDGE_KIND, SEA_BRIDGE_KIND, *LANDMARK_FRAMES),
}


def pack_leisure_atlas() -> dict[tuple[int, int], tuple[int, int]]:
    strips = [(strip.height, kind, frame)
              for kind, venue in LEISURE_STRIPS.items() for frame, strip in enumerate(venue)]
    ends = [480] * 5
    locations = {}
    for height, kind, frame in sorted(strips, reverse=True):
        column = min(range(len(ends)), key=ends.__getitem__)
        locations[kind, frame] = (column * 2 * WIDTH, ends[column])
        ends[column] += height
    assert max(ends) <= RIVER_BRIDGE_Y
    return locations


LEISURE_ATLAS_POSITIONS = pack_leisure_atlas()


def leisure_position(kind: int, frame: int) -> tuple[int, int]:
    return LEISURE_ATLAS_POSITIONS[kind, frame]


def leisure_model(master: Image.Image, kind: int, scale: int) -> Image.Image:
    width, height = master.width // 4, master.height // 2
    row, column = divmod(tuple(LEISURE_SLOTS).index(kind), 4)
    cell = master.crop((column * width, row * height, (column + 1) * width, (row + 1) * height))
    bounds = cell.getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
    assert bounds is not None, kind
    sprite = cell.crop(bounds)
    grid = 2 if kind in LEISURE_LARGE else 1
    model_width = grid * WIDTH
    model_height = grid * HEIGHT - LEISURE_TOP_EDGES[kind]
    sprite_width = model_width - 2
    sprite_height = round(sprite.height * sprite_width / sprite.width)
    assert sprite_height <= model_height, (kind, sprite_height, model_height)
    model = Image.new("RGBA", (model_width * scale, model_height * scale))
    model.paste(sprite.resize((sprite_width * scale, sprite_height * scale), Image.Resampling.LANCZOS),
                (0, (model_height - sprite_height) * scale))
    return model


# The German and English asset tables agree on the native map geometry.
ROOT = Path(__file__).resolve().parents[1]
GEOMETRY = json.loads((ROOT / "building-geometry.json").read_text())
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
        elif kind in DINING_SLOTS or kind in SHOP_SLOTS or kind in DISTRICT_KINDS:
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


def sprite_color(tile: Image.Image, scale: int = 1) -> Image.Image:
    # Premultiply before blurring so empty pixels and adjacent masks cannot brighten seams.
    color = tile.convert("RGB")
    blur = tile.convert("RGBa").filter(ImageFilter.GaussianBlur(.85 * scale)).convert("RGBA")
    color = Image.blend(color, blur.convert("RGB"), -.42)
    # Reserve pure black for cleared pixels and soften the darkest shadow halos.
    color.paste((30, 42, 48), mask=color.convert("L").point(lambda level: max(0, 255 - level*4)))
    return color


def village_sprite(
    master: Image.Image, cell: int, columns: int, size: tuple[int, int] = (60, HEIGHT - 1), *, scale: int = 1,
) -> tuple[Image.Image, Image.Image]:
    column, row = cell % columns, cell // columns
    width, height = master.width // columns, master.height // columns
    crop = master.crop((column * width, row * height, (column + 1) * width, (row + 1) * height))
    trim = crop.getchannel("A").getbbox()
    assert trim and min(trim[:2]) > 0 and trim[2] < width and trim[3] < height, cell
    sprite = fit_cutout(crop.crop(trim), size, scale)
    silhouette = sprite.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    return sprite_color(sprite, scale), silhouette


def paste_masked_tile(
    sheet: Image.Image, tile: Image.Image, x: int, y: int, *, sharpen: bool = True, scale: int = 1,
) -> None:
    x, y, width = x * scale, y * scale, WIDTH * scale
    mask = tile.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    assert tile.width == width and x + 2 * width <= sheet.width and y + tile.height <= sheet.height
    if scale != 1:
        sheet.paste("black", (x, y, x + width, y + tile.height))
    sheet.paste(sprite_color(tile, scale) if sharpen else tile.convert("RGB"), (x, y), mask)
    bounds = (x + width, y, x + 2 * width, y + tile.height)
    sheet.paste("white", bounds)
    sheet.paste("black", bounds, mask)


@cache
def river_bridge_road_overlap(scale: int) -> Image.Image:
    """Mask the lower bridge pixels owned by the adjacent terrain tiles."""
    deck_center = 23 * scale
    size = (WIDTH * scale, RIVER_BRIDGE_HEIGHT * scale)
    overlap = Image.new("L", size, 255)
    overlap.paste(_terrain_mask(16, scale).point(lambda alpha: 255 - alpha), (0, 7 * scale))
    overlap.paste(0, (0, 0, size[0], deck_center))
    return overlap


@cache
def district_atlas(art: Path, *, scale: int = 1) -> tuple[dict[int, list[tuple[int, int, int, Image.Image]]], tuple[int, int]]:
    frames: dict[int, list[tuple[int, int, int, Image.Image]]] = {kind: [] for kind in DISTRICT_KINDS}
    if scale != 1:
        # HD frames reuse the native packing and crop heights, even where a leaf gains a subpixel.
        native, size = district_atlas(art)
        for kind, model in district_models(art, FOOTPRINTS, scale=scale):
            columns, rows = FOOTPRINTS[kind]
            start = len(frames[kind])
            placement = native[kind][start:start + columns * rows]
            extents = [(lift, tile.height) for _, _, lift, tile in placement]
            color = sprite_color(model, scale)
            color.putalpha(model.getchannel("A"))
            pieces = district_pieces(color, columns, rows, scale=scale, extents=extents)
            frames[kind].extend((x, y, lift, tile) for (x, y, _, _), (lift, tile) in zip(placement, pieces, strict=True))
        return frames, size

    # The first three columns already hold the shops, restaurants and map palms.
    bottoms = [COMMERCIAL_ATLAS_HEIGHT] * 3 + [0] * 3
    for kind, model in district_models(art, FOOTPRINTS):
        color = sprite_color(model)
        color.putalpha(model.getchannel("A"))
        for lift, tile in district_pieces(color, *FOOTPRINTS[kind]):
            column = min(range(len(bottoms)), key=bottoms.__getitem__)
            frames[kind].append((column * 2 * WIDTH, bottoms[column], lift, tile))
            bottoms[column] += tile.height
    for kind, tiles in frames.items():
        assert len(tiles) == NATIVE_FOOTPRINTS[kind][4], kind
    assert max(bottoms) < 32768
    return frames, (len(bottoms) * 2 * WIDTH, max(bottoms))


def building_sheet(size: tuple[int, int], seed: int, art: Path, bank: str, *, scale: int = 1) -> Image.Image:
    """Render a paired color and mask atlas from its native dimensions."""
    sheet = Image.new("RGB", (size[0] * scale, size[1] * scale))

    def paste(tile: Image.Image, x: int, y: int, *, sharpen: bool = True) -> None:
        paste_masked_tile(sheet, tile, x, y, sharpen=sharpen, scale=scale)

    with Image.open(art / "resort-buildings.webp") as master:
        buildings = [village_sprite(master, cell, 4, scale=scale) for cell in range(16)]
        if bank == "GFXHAUS5":
            bike, bike_mask = village_sprite(master, VILLAGE_SLOTS[BIKE_HIRE] - 1, 4,
                                             (WIDTH - 2, BIKE_HIRE_HEIGHT), scale=scale)
    with Image.open(art / "island-services.webp") as master:
        palm, *services = [village_sprite(master, cell, 2, scale=scale) for cell in range(4)]
    sprites = [palm, *buildings, *services]
    assert len(sprites) == VARIANT_COUNT
    for index, (sprite, silhouette) in enumerate(sprites):
        if index == VILLAGE_SLOTS[BIKE_HIRE]:
            continue
        x, y = (coordinate * scale for coordinate in coordinates(index))
        width, height = WIDTH * scale, HEIGHT * scale
        assert x + 2 * width <= sheet.width and y + height <= sheet.height
        color = Image.new("RGB", (width, height))
        mask = Image.new("RGB", color.size, "white")
        position = ((width - sprite.width) // (2 * scale) * scale, height - sprite.height - scale)
        tint = ImageEnhance.Color(sprite).enhance(0.88 + (seed % 15) / 100)
        color.paste(tint, position, silhouette)
        mask.paste("black", (*position, position[0] + sprite.width, position[1] + sprite.height), silhouette)
        sheet.paste(color, (x, y))
        sheet.paste(mask, (x + width, y))
    if bank == "GFXHAUS1":
        render_scale = 16
        grove = Image.new("RGBA", (5 * WIDTH * render_scale, 2 * HEIGHT * render_scale)) if scale == 1 else None
        with Image.open(art / "palm-renders.webp") as source:
            trees = source.convert("RGBA")
        for frame in range(10):
            if frame >= len(NATIVE_PALMS):
                height, width, *_ = SAPLING_RECTS[frame - len(NATIVE_PALMS)]
            else:
                width, height = NATIVE_PALMS[frame][:2]
                if frame != CACTUS_FRAME:
                    width, height = width + 6, min(29, height)
            plant = plant_render(trees, art, frame, width * render_scale, height * render_scale)
            tree, tile = map_plant(plant, frame, render_scale, output_scale=scale)
            if grove is not None:
                grove.paste(tree, (frame % 5 * tree.width, frame // 5 * tree.height))
            paste(tile, *palm_position(frame), sharpen=False)
        if grove is not None:
            save_gallery(grove, art / "map-palms.webp")
        for kind, sprite in commercial_artwork(art, scale=scale).items():
            tiles = square_building_tiles(sprite, scale=scale) if kind in (*DINING_TERRACES, 63) else [sprite]
            if kind == 21:
                tiles.append(ImageEnhance.Brightness(sprite).enhance(1.12))
            elif kind == 59:
                tiles.append(ImageOps.mirror(sprite))
            for frame, tile in enumerate(tiles):
                x, y = commercial_position(kind, frame)
                paste(tile, x, y)
        district_frames, _ = district_atlas(art, scale=scale)
        for frames in district_frames.values():
            for x, y, _, tile in frames:
                paste(tile, x, y, sharpen=False)
    if bank == "GFXHAUS5":
        tile = Image.new("RGBA", (WIDTH * scale, BIKE_HIRE_HEIGHT * scale))
        x, y = coordinates(VILLAGE_SLOTS[BIKE_HIRE])
        tile.paste(bike, (0, tile.height - bike.height), bike_mask)
        sheet.paste("black", (x * scale, y * scale, x * scale + tile.width, y * scale + tile.height))
        paste(tile, x, y, sharpen=False)
        for x, y, tile in airport_tiles(art, scale=scale):
            paste(tile, x, y)
    if bank == "GFXHAUS6":
        ornaments, facilities = landscape_artwork(art, scale=scale)
        for x, y, tile in facilities:
            if (x, y) == sports_position(OLD_PARK, 0):
                # The park occupies a former village slot. Transparent XOR pixels must be black.
                sheet.paste("black", (x * scale, y * scale, x * scale + tile.width, y * scale + tile.height))
            paste(tile, x, y)
        for kind, sprite in ornaments.items():
            tiles = square_building_tiles(sprite, scale=scale) if kind in LANDSCAPE_SQUARES else [sprite]
            for frame, tile in enumerate(tiles):
                x, y = landscape_position(kind, frame)
                paste(tile, x, y)
    if bank == "GFXHAUS9":
        with Image.open(art / "leisure-facilities.webp") as artwork:
            leisure_master = artwork.convert("RGBA")
        for kind, strips in LEISURE_STRIPS.items():
            model = leisure_model(leisure_master, kind, scale)
            x0 = model.width // (2 * scale) - WIDTH // 2
            tiles = split_map_strips(model, strips, x0, -LEISURE_TOP_EDGES[kind], scale)
            for frame, tile in enumerate(tiles):
                x, y = leisure_position(kind, frame)
                paste(tile, x, y)
        cell_width = LANDMARK_WIDTH * LANDMARK_SCALE
        cell_height = LANDMARK_HEIGHT * LANDMARK_SCALE
        landmark_gallery = Image.new("RGBA", (3 * cell_width, 3 * cell_height)) if scale == 1 else None
        with Image.open(art / "landmark-renders.webp") as landmark_renders:
            for index, kind in enumerate(LANDMARK_FRAMES):
                sprite = landmark(landmark_renders, kind)
                if landmark_gallery is not None:
                    x = (index % 3) * cell_width + (cell_width - sprite.width) // 2
                    landmark_gallery.alpha_composite(sprite, (x, (index // 3) * cell_height))
                native = landmark_sprite(sprite, kind, scale)
                color = sprite_color(native, scale)
                color.putalpha(native.getchannel("A"))
                for frame, tile in enumerate(landmark_tiles(color, kind, scale=scale)):
                    x, y = landmark_position(kind, frame)
                    paste(tile, x, y, sharpen=False)
        with Image.open(art / "resort-renders.webp") as source:
            resort = source.convert("RGBA")
        render_scale = LANDMARK_SCALE
        assert resort.size == (192 * render_scale, (HARBOR_TOP + 2 * BUNGALOW_HEIGHT) * render_scale)
        details = None
        if scale == 1:
            save_gallery(resort.crop((0, 0, resort.width, HEIGHT * render_scale)), art / "construction-sites.webp")
            details = Image.new("RGBA", (resort.width, resort.height + HEIGHT * 8))
            details.paste(resort)
        with Image.open(art / "surf-rental.webp") as source:
            sprite = source.convert("RGBA")
        opaque = sprite.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
        assert opaque is not None
        sprite = ImageOps.contain(sprite.crop(opaque), ((WIDTH - 4) * 4, (HEIGHT - 2) * 4), Image.Resampling.LANCZOS)
        if details is not None:
            details.paste(sprite, ((details.width - sprite.width) // 2, resort.height + HEIGHT * 4 - sprite.height))
        field = Image.new("RGBA", (WIDTH * scale, HEIGHT * scale))
        sprite = sprite.resize((round(sprite.width / 4) * scale, round(sprite.height / 4) * scale),
                               Image.Resampling.LANCZOS)
        left = (field.width - sprite.width) // (2 * scale) * scale
        field.paste(sprite, (left, field.height - sprite.height - scale))
        paste(field, SITE_X, SURF_RENTAL_Y)

        campsite_frames = NATIVE_FOOTPRINTS[DUNE_CAMPSITE][4]
        with Image.open(art / "dune-campsite.webp") as source:
            assert source.mode == "RGBA" and source.width * HEIGHT == source.height * WIDTH * campsite_frames
            cell_width = source.width // campsite_frames
            for frame in range(campsite_frames):
                cell = source.crop((frame * cell_width, 0, (frame + 1) * cell_width, source.height))
                tile = cell.resize((WIDTH * scale, HEIGHT * scale), Image.Resampling.LANCZOS)
                paste(tile, SITE_X, DUNE_CAMPSITE_Y + frame * HEIGHT)
                if details is not None:
                    thumbnail = cell.resize((WIDTH * 4, HEIGHT * 4), Image.Resampling.LANCZOS)
                    x = (details.width - WIDTH * 4 * campsite_frames) // 2 + frame * WIDTH * 4
                    details.alpha_composite(thumbnail, (x, resort.height + HEIGHT * 4))
        bridge_gallery_height = (RIVER_BRIDGE_HEIGHT + SEA_BRIDGE_HEIGHT) * 8
        bridge_y = 0
        gallery = None
        if details is not None and landmark_gallery is not None:
            bridge_y = leisure_master.height + details.height
            gallery = Image.new("RGBA", (max(leisure_master.width, details.width, landmark_gallery.width),
                                         bridge_y + bridge_gallery_height + landmark_gallery.height))
            gallery.alpha_composite(leisure_master, ((gallery.width-leisure_master.width)//2, 0))
            gallery.alpha_composite(details, ((gallery.width-details.width)//2, leisure_master.height))
        with Image.open(art / "bridges.webp") as spans:
            assert spans.size == (5 * WIDTH * render_scale, SEA_BRIDGE_HEIGHT * render_scale)
            for height, slots, row, columns in (
                (RIVER_BRIDGE_HEIGHT, (0, 0, 1, 1), RIVER_BRIDGE_Y, 4),
                (SEA_BRIDGE_HEIGHT, (2, 3, 3, 2, 4, 4), SEA_BRIDGE_Y, 3),
            ):
                left = (gallery.width - len(slots) * WIDTH * render_scale) // 2 if gallery is not None else 0
                for frame, slot in enumerate(slots):
                    x = slot * WIDTH * render_scale
                    span = spans.crop((x, 0, x + WIDTH * render_scale, height * render_scale))
                    if frame % 2:
                        span = ImageOps.mirror(span)
                    if gallery is not None:
                        gallery.alpha_composite(span, (left + frame * WIDTH * render_scale, bridge_y))
                    tile = span.resize((WIDTH * scale, height * scale), Image.Resampling.LANCZOS)
                    tile_x = frame % columns * WIDTH * 2
                    tile_y = row + frame // columns * height
                    paste(tile, tile_x, tile_y)
                    if row == RIVER_BRIDGE_Y:
                        # The classic renderer combines road and destination colors with OR.
                        overlap = river_bridge_road_overlap(scale)
                        sheet.paste("black", (tile_x * scale, tile_y * scale), overlap)
                        sheet.paste("white", ((tile_x + WIDTH) * scale, tile_y * scale), overlap)
                bridge_y += height * render_scale
        if gallery is not None and landmark_gallery is not None:
            gallery.alpha_composite(landmark_gallery, ((gallery.width - landmark_gallery.width) // 2, bridge_y))
            save_gallery(gallery, art / "building-details.webp")

        def piece(x: int, y: int, width: int, height: int) -> Image.Image:
            bounds = (x * render_scale, y * render_scale, (x + width) * render_scale, (y + height) * render_scale)
            return resort.crop(bounds).resize((width * scale, height * scale), Image.Resampling.LANCZOS)

        for frame in range(3):
            tile = piece(frame * WIDTH, 0, WIDTH, HEIGHT)
            paste(tile, SITE_X, frame * HEIGHT)
        hotel = piece(32, HOTEL_TOP, 128, HOTEL_HEIGHT)
        for frame, tile in enumerate(square_building_tiles(hotel, scale=scale)):
            paste(tile, HOTEL_X, frame * HOTEL_HEIGHT)
        # The second tile sits 16 pixels lower. Its descriptor lifts it to the shared roofline.
        for x, top, row, kinds in ((SITE_X, BUNGALOW_Y, 32, BUNGALOW_KINDS),
                                    (HARBOR_X, 0, HARBOR_TOP, HARBOR_KINDS)):
            for orientation in range(len(kinds)):
                image = piece(96 * (orientation % 2), row + BUNGALOW_HEIGHT * (orientation // 2),
                              96, BUNGALOW_HEIGHT)
                for frame in range(2):
                    left = 32 * (frame ^ (orientation % 2)) * scale
                    tile = image.crop((left, 0, left + WIDTH * scale, BUNGALOW_HEIGHT * scale))
                    if frame == 0:
                        # The nearer tile owns the whole 32-pixel overlap.
                        start = 32 * scale - left
                        tile.paste((0, 0, 0, 0), (start, 0, start + 32 * scale, BUNGALOW_HEIGHT * scale))
                    paste(tile, x, top + (2 * orientation + frame) * BUNGALOW_HEIGHT)
    return sheet


def sprite_positions(art: Path = ROOT / "art") -> list[tuple[int, ...]]:
    rows = []
    district_frames, _ = district_atlas(art)
    for kind, (_, _, first, _, _, _, frame_count, _) in enumerate(footprints()):
        assert len(rows) == first
        for frame in range(frame_count):
            height, lift, shift = HEIGHT, 7, 0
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
                lift = 0
                x, y = SITE_X, DUNE_CAMPSITE_Y + frame * HEIGHT
            elif kind == SURF_RENTAL:
                x, y = SITE_X, SURF_RENTAL_Y
            elif kind in AIRFIELD_SPRITES:
                height, lift = SURFACE_TILE_HEIGHT, SURFACE_LIFT
                x, y = airfield_atlas_position(kind, frame)
            elif kind in SPORTS_SLOTS:
                height, lift = SURFACE_TILE_HEIGHT, SURFACE_LIFT
                x, y = sports_position(kind, frame)
            elif kind == BIKE_HIRE:
                height, lift = BIKE_HIRE_HEIGHT, BIKE_HIRE_LIFT
                x, y = coordinates(VILLAGE_SLOTS[BIKE_HIRE])
            elif kind in DINING_SLOTS or kind in SHOP_SLOTS:
                x, y = commercial_position(kind, frame)
                if kind in FULL_TILE_KINDS:
                    height, lift = FULL_TILE_HEIGHT, FULL_TILE_LIFT
                elif kind in (*DINING_TERRACES, 63):
                    height = SQUARE_HEIGHT
                    lift += 16 * (frame % 2 + frame // 2)
            elif kind in district_frames:
                x, y, lift, tile = district_frames[kind][frame]
                height = tile.height
            elif kind in LANDSCAPE_CUTOUTS or kind in PARK_SLOTS:
                x, y = landscape_position(kind, frame)
                if kind in PARK_SLOTS:
                    height, lift = SURFACE_TILE_HEIGHT, SURFACE_LIFT
                elif kind in LANDSCAPE_SQUARES:
                    height = SQUARE_HEIGHT
                    lift += 16 * (frame % 2 + frame // 2)
            elif kind in LANDMARK_FRAMES:
                x, y = landmark_position(kind, frame)
                strip = landmark_strips(kind)[frame]
                height, lift = strip.height, strip.lift
            elif kind in LEISURE_SLOTS:
                x, y = leisure_position(kind, frame)
                strip = LEISURE_STRIPS[kind][frame]
                height, lift = strip.height, strip.lift
            elif kind == TERRACE_HOTEL:
                height = HOTEL_HEIGHT
                # Keep the front edge at its existing ground anchor as the tower rises.
                lift = height - SQUARE_HEIGHT + 7 + 16 * (frame % 2 + frame // 2)
                x, y = HOTEL_X, frame * height
            else:
                x, y = coordinates(VILLAGE_SLOTS[kind])
            # Preserve terrain under the transparent edges of surface sprites.
            rows.append((height, WIDTH, x, y, x+WIDTH, y, lift, shift, 0, 0, 1, 0))
    return rows + [rows[0]] * (673 - len(rows))


def positions(art: Path) -> list[str]:
    return ["".join(f"{value:5d}" for value in row) for row in sprite_positions(art)]


def assemble_building(sheet: Image.Image, columns: int, frames: Sequence[tuple[int, ...]],
                      *, scale: int = 1, landmark_cell: bool = False) -> Image.Image:
    tiles = []
    for index, (height, width, x, y, mask_x, mask_y, lift, shift_x, *_) in enumerate(frames):
        row, column = divmod(index, columns)
        x, y, width, height = x * scale, y * scale, width * scale, height * scale
        mask_x, mask_y = mask_x * scale, mask_y * scale
        sprite = sheet.crop((x, y, x + width, y + height)).convert("RGBA")
        mask = sheet.crop((mask_x, mask_y, mask_x + width, mask_y + height)).convert("L")
        sprite.putalpha(ImageOps.invert(mask))
        # DARSTELL steps 32 pixels across the map and 16 down each diagonal.
        tiles.append((sprite, ((column - row) * 32 + shift_x) * scale, ((column + row) * 16 - lift) * scale))
    left = min(x for _, x, _ in tiles)
    top = min(y for _, _, y in tiles)
    right = max(x + sprite.width for sprite, x, _ in tiles)
    bottom = max(y + sprite.height for sprite, _, y in tiles)
    if landmark_cell:
        left = (WIDTH - LANDMARK_WIDTH) // 2 * scale
        top = (columns * HEIGHT // 2 - LANDMARK_ORIGIN) * scale
        right, bottom = left + LANDMARK_WIDTH * scale, top + LANDMARK_HEIGHT * scale
    building = Image.new("RGBA", (right - left, bottom - top))
    for sprite, x, y in tiles:
        building.alpha_composite(sprite, (x - left, y - top))
    bounds = building.getbbox()
    assert bounds is not None
    return building if landmark_cell else building.crop(bounds)


def save_landmark_previews(sheet: Image.Image, target: Path, art: Path, scale: int) -> None:
    """Keep the original camera framing while rebuilding the visible map sprites."""
    definitions, frames = footprints(), sprite_positions(art)
    target.mkdir(parents=True, exist_ok=True)
    for kind, count in LANDMARK_FRAMES.items():
        _, _, first, columns, *_ = definitions[kind]
        sprite = assemble_building(sheet, columns, frames[first:first+count], scale=scale, landmark_cell=True)
        sprite.save(target / (f"{kind}.png" if scale == 1 else f"{kind}@2x.png"))


def building_preview(name: str, sheet: Image.Image, art: Path = ROOT / "art", *, scale: int = 1) -> Image.Image:
    rgb = sheet.convert("RGB")
    definitions, frames = footprints(), sprite_positions(art)
    models = []
    for kind in BUILDING_PREVIEW_KINDS[name]:
        _, _, first, columns, _, span, count, _ = definitions[kind]
        assert count % span == 0, kind
        for start in range(first, first + count, span):
            models.append(assemble_building(rgb, columns, frames[start:start+span], scale=scale))
    gap = 12 * scale
    width = max(416 * scale, max(model.width for model in models) + 2 * gap)
    left = top = gap
    row_height = 0
    placements = []
    for model in models:
        if left + model.width + gap > width:
            left, top = gap, top + row_height + gap
            row_height = 0
        placements.append((model, (left, top)))
        left += model.width + gap
        row_height = max(row_height, model.height)
    gallery = Image.new("RGBA", (width, top + row_height + gap))
    for model, origin in placements:
        gallery.paste(model, origin)
    return gallery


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


def native_plant(tree: Image.Image, size: tuple[int, int], frame: int) -> Image.Image:
    # Bridge subpixel gaps between leaflets before reducing to the game's binary mask.
    sample = tree.resize((size[0] * 4, size[1] * 4), Image.Resampling.BOX)
    coverage = sample.getchannel("A").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    silhouette = coverage.resize(size, Image.Resampling.BOX).point(lambda a: 255 if a >= 100 else 0)

    # Extend nearby leaf color into the filled gaps using premultiplied samples.
    reduced = tree.resize(size, Image.Resampling.LANCZOS)
    nearby = sample.convert("RGBa").filter(ImageFilter.GaussianBlur(3)).resize(size, Image.Resampling.BOX)
    color = Image.composite(
        reduced.convert("RGB"), nearby.convert("RGBA").convert("RGB"),
        reduced.getchannel("A").point(lambda a: min(255, 2 * a)),
    )
    if frame == CACTUS_FRAME:
        color.putalpha(silhouette)
        return color

    channels = iter(color.tobytes())
    ink = bytearray()
    for r, g, b in zip(channels, channels, channels):
        if g > r:
            # Lift the sunlit ridges toward yellow and keep blue in the leaf shadows.
            light = max(0., min(1., (g - 65) / 85))
            r, g, b = r + int(44 * light) - 4, g + int(34 * light) + 7, b + 9 - int(20 * light)
        ink.extend(max(0, min(255, channel)) for channel in (r, g, b))
    native = Image.frombytes("RGB", size, bytes(ink))
    native.putalpha(silhouette)
    return native


def map_plant(tree: Image.Image, frame: int, scale: int, *, output_scale: int = 1) -> tuple[Image.Image, Image.Image]:
    tile = Image.new("RGBA", (WIDTH * scale, HEIGHT * scale))
    left, base = (tile.width - tree.width) // 2, 29 * scale
    # Project each tree from its own foot, including the bend in its trunk.
    shadow = tree.getchannel("A").transform(
        tile.size, Image.Transform.AFFINE, (1, 2, -left-2*base, 0, 4, tree.height-4*base),
        Image.Resampling.BICUBIC,
    )
    tile.paste("#506332", (0, 0, *tile.size), shadow)
    layer = Image.new("RGBA", tile.size)
    layer.paste(tree, (left, base-tree.height))
    tile.alpha_composite(layer)
    size = (WIDTH * output_scale, HEIGHT * output_scale)
    native = Image.new("RGBA", size, "#506332")
    native.putalpha(shadow.resize(size, Image.Resampling.LANCZOS).point(lambda a: 255 if a >= 128 else 0))
    native.alpha_composite(native_plant(layer, size, frame))
    return tile, native


def plant_cell(master: Image.Image, index: int, columns: int, width: int, height: int) -> Image.Image:
    side = master.width // columns
    assert master.width == side * columns and master.height % side == 0
    assert 0 <= index < columns * (master.height // side)
    x, y = index % columns * side, index // columns * side
    cell = master.crop((x, y, x+side, y+side))
    box = cell.getbbox()
    assert box and min(box[:2]) > 0 and max(box[2:]) < side, (index, box)
    return cell.crop(box).resize((width, height), Image.Resampling.LANCZOS)


def plant_render(trees: Image.Image, art: Path, frame: int, width: int, height: int) -> Image.Image:
    if frame == CACTUS_FRAME:
        with Image.open(art / "cactus.webp") as source:
            return plant_cell(source.convert("RGBA"), 0, 1, width, height)
    if frame >= len(NATIVE_PALMS):
        with Image.open(art / "palm-saplings.webp") as source:
            return plant_cell(source.convert("RGBA"), frame - len(NATIVE_PALMS), 2, width, height)
    return plant_cell(trees, frame, 5, width, height)


PALM_ATLAS_RECTS = tuple(row[:6] for row in palm_positions()) + SAPLING_RECTS


def palm_preview(sheet: Image.Image) -> Image.Image:
    """Display the eight plants and two saplings using their native atlas masks."""
    columns = 5
    gap = 8
    cell_width = max(width for _, width, *_ in PALM_ATLAS_RECTS) + gap
    cell_height = max(height for height, *_ in PALM_ATLAS_RECTS) + gap
    rows = (len(PALM_ATLAS_RECTS) + columns - 1) // columns
    preview = Image.new("RGBA", (columns * cell_width + gap, rows * cell_height + gap))
    for index, (height, width, x, y, mx, my) in enumerate(PALM_ATLAS_RECTS):
        plant = sheet.crop((x, y, x + width, y + height)).convert("RGBA")
        mask = sheet.crop((mx, my, mx + width, my + height)).convert("L")
        plant.putalpha(ImageOps.invert(mask))
        row, column = divmod(index, columns)
        left = column * cell_width + (cell_width + gap - width) // 2
        top = (row + 1) * cell_height - height
        preview.paste(plant, (left, top))
    return preview


def palm_sheet(size: tuple[int, int], master_path: Path, *, scale: int = 1) -> Image.Image:
    """Render the PALMEPOS rectangles and both young palms."""
    sheet = Image.new("RGB", (size[0] * scale, size[1] * scale))
    render_scale = 16
    master = Image.new("RGBA", (size[0] * render_scale // 2, size[1] * render_scale)) if scale == 1 else None
    with Image.open(master_path.with_name("palm-renders.webp")) as source:
        trees = source.convert("RGBA")
    for index, (height, width, x, y, mx, my) in enumerate(PALM_ATLAS_RECTS):
        tree = plant_render(trees, master_path.parent, index, width * render_scale, height * render_scale)
        if master is not None:
            top = size[1] - height if index < len(NATIVE_PALMS) else y
            master.paste(tree, (mx * render_scale // 2, top * render_scale))
        native = native_plant(tree, (width * scale, height * scale), index)
        silhouette = native.getchannel("A")
        sheet.paste(ImageOps.invert(silhouette), (mx * scale, my * scale))
        sheet.paste(native.convert("RGB"), (x * scale, y * scale), silhouette)
    if master is not None:
        save_gallery(master, master_path)
    return sheet
