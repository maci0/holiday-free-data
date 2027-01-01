"""Check catalog coverage, file integrity, and the major native media formats."""
import hashlib
from itertools import pairwise
import math
import json
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import re
import struct
import subprocess
from pathlib import Path
import sys
from typing import Any
import wave

from PIL import IcoImagePlugin, Image, ImageChops, ImageFilter, ImageStat

from airfield_art import AIRFIELD_ATLAS_HEIGHT, SURFACE_LIFT, AIRFIELD_SPRITES, SURFACE_TILE_HEIGHT
from align_original import AI_RULES, FUNDS, MENU, TERMS, accounting, event_rows
from content import BUILDINGS, ENGLISH_BUILDINGS, RULES
from control_art import AUCTION_SWATCHES, hardware, CONTROL_PANELS, PLAYER_GRAPH, PANEL_SCALE, RECORD_RULE_GAPS, SABOTAGE_ART, SCROLL_ART, SCROLL_SCALE, STANDARD_CONTROL_ART
from english import SPEECH_ALIASES
from settings_art import SETTINGS_ART, SETTINGS_SCALE
from film_samples import BANK as FILM_BANK
from film_sound import CUES as FILM_CUES, SCENES as FILM_SOUND_SCENES
from film_camera import SHOTS as STORY_CUTS
from cinema_frames import artwork_timeline, frame_index
from cinema_shots import INSERTS, TAKES, TOUR, SIZE as CINEMA_SIZE, count as cinema_count, rate as cinema_rate
from film_timing import duration as film_duration, frame_rate as film_frame_rate
from finance_menu import FINANCE_ART, FINANCE_SCALE, PRINTS, finance_rectangles
from info_box import INFO_BOX_ART
from news_ui import FACE_REGIONS, NEWS_ART, NEWS_SCALE
from animation_art import ACTIVITY_ATLAS_HEIGHT, FIELD_ATLAS_HEIGHT, FIELD_GALLERY_SIZE, SECONDARY_ATLAS_HEIGHT, AIRCRAFT_FRAMES, CRANE_FRAMES, DEMOLITION_FRAMES, HARBOR_FRAMES, HARBOR_SCALE, HELICOPTER_FRAMES, LAYOUT, PRICE_BACKGROUND, ROAD_FRAMES, SHADOW_FRAMES, SHEETS, VEHICLE_SEQUENCES, WINDSURF_FRAMES, actor_preview, metrics, venue_renders
from auction_art import FRAME_POSITIONS, PADDLE_SCALE, PADDLE_SIZE, PATCHES
from building_art import BIKE_HIRE, BIKE_HIRE_HEIGHT, BIKE_HIRE_LIFT, BUILDING_PREVIEW_KINDS, CACTUS_FRAME, DETAIL_ATLAS_HEIGHT, FOOTPRINTS, NATIVE_FOOTPRINTS, NATIVE_PALMS, LEISURE_SLOTS, DUNE_CAMPSITE, HARBOR_KINDS, PALM_KIND, PLANT_RENDER_SHEETS, SAPLING_RECTS, SURF_RENTAL, assemble_building, building_preview, district_atlas, palm_preview, sprite_color
from building_art import (HOTEL_HEIGHT, HOTEL_TOP, HARBOR_TOP, LEISURE_STRIPS, LEISURE_TOP_EDGES, RIVER_BRIDGE_HEIGHT, RIVER_BRIDGE_Y,
                          leisure_model, river_bridge_road_overlap)
from construction_menu import BACKGROUNDS, BACKGROUND_SCALE, CONSTRUCTION_CONTROLS, bounds as construction_bounds
from flight_art import LAYOUT as FLIGHT_LAYOUT, SCALE as FLIGHT_SCALE
from sound_effects import EFFECT_SECONDS, SAMPLE_RATE
from build import MAP_ATLASES_2X, MENU_ICON_PANELS, music_source
from hd import CHALLENGE_LOSSES, CHALLENGE_NAMES, CHALLENGE_WINS, CHALLENGES
from island_layout import native_heights
from main_toolbar import CELL, LEFTS, SYMBOLS, TOOLBAR_STRIPS, control_face, symbol, title_bar
from news_media import (AUCTION_LANDMARKS, BUILDING_NEWS_CAPTION_DE, BUILDING_NEWS_CAPTION_EN,
                        BUILDING_NEWS_KINDS, PHOTOS)
from music import MASTER_RATE, Song
from commercial_art import DINING_SLOTS, DINING_TERRACES, SHOP_SLOTS
from district_art import COMPACT_PREVIEW_KINDS, DISTRICT_SHEETS, TILE_DEPTH, district_models
from landmark_art import (
    FRAME_COUNTS as LANDMARK_FRAMES, HEIGHT as LANDMARK_HEIGHT, SCALE as LANDMARK_SCALE,
    WIDTH as LANDMARK_WIDTH, ORIGIN_Y as LANDMARK_ORIGIN,
    landmark as landmark_cell, landmark_strips, map_sprite as landmark_sprite, terrain_diamond,
)
from landscape_art import LANDSCAPE_ATLAS_HEIGHT, LANDSCAPE_CUTOUTS, LANDSCAPE_SQUARES, PARK_SLOTS
from score_art import SLEEVES
from soundtrack import SCORES, score as music_score
from sports_art import SPORTS_SLOTS
from overview_menu import OVERVIEW_ART, VIEWPORT_OUTLINES
from painted_art import (
    ENDING_SCENES, ILLUSTRATED_PANELS, INCIDENT_PANELS, LANDMARK_PANELS, NEWS_SCENES, START_BACKDROPS,
    SPLASH_TITLES, SPLASH_TITLE_MASTER, fit_panel, landmark_panel, painting, splash_title_master,
)
from terrain_art import (
    GROUND_TILES, RECTANGLES, RIVERS, RIVER_START, ROADS, ROAD_SLOTS, SLOPES, SLOPE_CORNERS, WATER,
    frames, group_tiles, land_tile, water_tile,
)
from terrain_preview import MASTER_SCALE, TERRAIN_ATLASES, TERRAIN_MASTER, gallery_layout, terrain_preview
from animation_art import SECONDARY_FRAME_SIZES, SECONDARY_GALLERY_SIZE, SECONDARY_SEQUENCES, SPORT_GALLERY_SIZE, UTILITY_SCALE, appended_gallery
from field_animation import BICYCLES, EMPTY_MASKS, FIELD_SEQUENCES, FIELD_SIZES
from venue_animation import BLANK_FRAMES, FRAME_SIZES, GROUPS, RENDER_SCALE, SHEETS as VENUE_SHEETS, SHOWS
from utility_animation import SPORT_SEQUENCES, SPORT_SIZES

# Saved slopes index corner heights before the renderer rotates them.
SAVED_SLOPE_DELTAS = (
    (0, 1, 1), (-1, -1, 0), (0, -1, -1), (1, 1, 0), (0, 1, 0),
    (0, 0, 1), (-1, -1, -1), (1, 0, 0), (1, 2, 1), (-1, 0, 1),
    (-1, -2, -1), (1, 0, -1), (1, 1, 1), (-1, 0, 0), (0, -1, 0),
    (0, 0, -1), (0, 0, 0), (-1, 0, -1), (1, 0, 1),
)

SCENARIO_IDS = {
    "GELD": 1, "URLAUBER": 2, "KOENIG": 3, "LUXUS": 4, "SURFER": 5, "OEKO": 6,
    "WELTWUND": 8, "CAMPER": 9, "BBONLY": 10, "PRWUNDER": 11, "HURRYUP": 12, "CHALLENG": 13,
}
# STATEIO.WriteCoreGameState writes the scenario byte after the map and viewport records.
SCENARIO_OFFSET = 654033

ROOT = Path(__file__).resolve().parents[1]
BUILDING_ATLAS_BANKS = {1: "GFXHAUS1", 2: "GFXHAUS6", 4: "GFXHAUS5", 9: "GFXHAUS9"}
# Opaque extents of the assembled native sprites in both editions.
LANDMARK_BOUNDS = {
    29: (126, 67), 30: (126, 67), 35: (126, 174), 37: (126, 103), 60: (190, 212),
    108: (190, 99), 110: (62, 118), 125: (126, 74), 126: (126, 85),
}
# Running times of the scores in the retail game.
MUSIC_SECONDS = {
    "holiday": 144.86, "cuban": 350.07, "ukanchi": 385.52, "samba": 388.88, "floatin'": 396.11, "dub": 327.0,
    "anotrian": 263.2, "gewonn": 91.33, "pleite": 102.18, "endeloop": 182.65,
}


def check_catalog_artwork(rows: list[dict[str, Any]]) -> None:
    blender_sheets = {
        "airfield-terminals", "airfield-towers", "airport-terminals", "bridges", "coast", "control-materials",
        "dining-facilities", "dune-campsite", "fleet-renders", "grass", "grass-fringe", "island-activities",
        "island-services", "landmark-renders", "landscape-features", "leisure-facilities",
        "marquetry", "medals", "menu-renders", "palm-renders", "port-renders", "resort-buildings",
        "resort-renders", "scroll-rail", "shop-facilities", "sports-facilities", "surf-rental",
        "title-enamel", "utility-wildlife-animations", *(name for name, _ in VENUE_SHEETS),
        *(name for _, name, _, _ in DISTRICT_SHEETS),
    }
    artwork: set[str] = set()
    incident_masters: set[bytes] = set()
    for row in rows:
        sources = [row[key] for key in ("source", "detailSource") if key in row]
        sheets = list(row.get("renderSheets", {}).values())
        links = sources + sheets
        assert len(set(links)) == len(links), (row["path"], links)
        for filename in links:
            path = ROOT / filename
            assert path.is_file() and path.stat().st_size > 0, (row["path"], filename)
        artwork.update(links)
        native = Path(row["path"])
        stem = native.stem.upper()
        if native.suffix.lower() == ".bmp" and stem in INCIDENT_PANELS:
            assert row["source"] == f"art/illustration-{stem.lower()}.webp", native
            master_path = ROOT / row["source"]
            with Image.open(master_path) as master:
                assert master.format == "WEBP" and master.width == master.height >= 590, native
                incident_masters.add(hashlib.sha256(master.convert("RGB").tobytes()).digest())
            with master_path.open("rb") as stream:
                assert stream.read(16)[12:] == b"VP8L", native
        if native.suffix.lower() == ".avi":
            if stem == "PIRANHAS":
                assert row["source"] == "art/illustration-piranisz.webp", native
            elif stem.lower() in ENDING_SCENES:
                assert row["source"] == f"art/{ENDING_SCENES[stem.lower()]}.webp", native
        if row["path"] in {"GRAFIK/GFXHAUS1.BMP", "GRAFIK/GFXPALM2.BMP"}:
            assert set(PLANT_RENDER_SHEETS.values()) <= set(sheets), row["path"]
        if row["path"] == "GRAFIK/GRANIM2.BMP":
            assert set(sheets) == {f"art/{name}.webp" for name, _ in VENUE_SHEETS}
        if Path(row["path"]).stem in TERRAIN_ATLASES:
            assert row["source"] == f"art/{TERRAIN_MASTER}"
            assert row["detailSource"] == "art/terrain-materials.webp"
            assert set(sheets) == {"art/grass.webp", "art/grass-fringe.webp", "art/coast.webp"}
    assert len(incident_masters) == len(INCIDENT_PANELS), "Incident masters must be distinct"
    missing = {f"art/{name}.webp" for name in blender_sheets} - artwork
    assert not missing, f"Unlinked Blender sheets: {', '.join(sorted(missing))}"


def saved_choices(raw: bytes) -> set[tuple[int, int]]:
    """List the construction modes of a save with the building kinds they offer."""
    menu = raw.index(accounting(RULES["ABRECHNE"])) + MENU[0] + 12
    return {(9 + index // 80, kind) for index, kind in enumerate(struct.unpack_from("<960h", raw, menu)) if kind >= 0}


def check_original_tables() -> None:
    """The pack repeats the original's rows; list every deviation here."""
    own = {("pack", "NACHRICH"): None, ("english-overlay", "NACHRICH"): None,
           ("pack", "OPTIONEN"): set(range(26, 33)), ("english-overlay", "OPTIONEN"): set(range(26, 33))}
    for edition, language in (("pack", "german"), ("english-overlay", "english")):
        texts = json.loads((ROOT / f"data/text-{language}.json").read_text())
        for path in sorted([*(ROOT / edition / "TEXTE").iterdir(), *(ROOT / edition / "UPGRADE").glob("*.txt")]
                           if (ROOT / edition / "UPGRADE").is_dir() else (ROOT / edition / "TEXTE").iterdir()):
            stem = path.stem.upper()
            changed = own.get((edition, stem), set())
            if changed is None:
                continue
            actual = path.read_text("cp1252").splitlines()
            expected = texts[stem]
            assert {row for row in range(max(len(actual), len(expected)))
                    if actual[row:row + 1] != expected[row:row + 1]} == changed, path
        for stem, rows in RULES.items():
            if "/" in stem:
                continue
            path = ROOT / edition / "DATA" / f"{stem}.DAT"
            if not path.is_file():
                path = ROOT / "english-overlay/UPGRADE" / f"{stem.lower()}.dat"
            actual = path.read_text("cp1252").splitlines()
            expected = rows if (edition, stem) != ("english-overlay", "MODATYP") else [rows[0], "E", *rows[2:]]
            assert actual[:len(expected)] == expected, path


def check_building_news(rows: list[dict[str, Any]]) -> None:
    bitmaps = {row["path"]: row for row in rows if row["kind"] == "bmp" and row["edition"] == "Shared"}
    for root, template, names in (
        (ROOT / "pack", BUILDING_NEWS_CAPTION_DE, BUILDINGS),
        (ROOT / "english-overlay", BUILDING_NEWS_CAPTION_EN, ENGLISH_BUILDINGS),
    ):
        captions = (root / "TEXTE/NACHRICH.TXT").read_text(encoding="cp1252").splitlines()[1:]
        photos = (root / "DATA/FILENAME.DAT").read_text().splitlines()
        sounds = (root / "DATA/SOUNNAME.DAT").read_text().splitlines()
        reports = [index for index, caption in enumerate(captions[::3]) if caption.endswith(template[2:] + "*")]
        assert reports == list(range(67, 85)), (root, reports)
        assert sounds[67:85] == [f"neugeb{number}.wav" for number in range(1, 19)], root
        glyph_advances = list(map(int, (root / "DATA/FONTDAT2.DAT").read_text().split()))
        masters = set()
        digests = set()
        for index, kind in zip(reports, BUILDING_NEWS_KINDS, strict=True):
            caption = f"Holiday Island: {template.format(names[kind])}*"
            assert captions[index*3:index*3+3] == [caption] * 3, (root, kind)
            assert sum(glyph_advances[byte] for byte in captions[index*3][:-1].encode("cp1252")) <= 2 * 270, (root, caption)
            filename = photos[index]
            assert filename == f"{PHOTOS[index]}.bmp", (root, caption, filename)
            row = bitmaps[f"GRAFIK/{filename.upper()}"]
            source = f"art/{NEWS_SCENES[Path(filename).stem.upper()][0]}.webp"
            assert row["source"] == source and source not in masters, (caption, source)
            assert row["sha256"] not in digests, (caption, filename)
            masters.add(source)
            digests.add(row["sha256"])


def check_render_dark_patches(path: Path, limit: int) -> None:
    dark = [255] * 4 + [0] * 252
    opaque = [0] * 231 + [255] * 25
    centers = 0
    with Image.open(path) as sheet:
        for top in range(3, sheet.height - 3, 256):
            bottom = min(top + 256, sheet.height - 3)
            r, g, b, a = sheet.crop((0, top - 3, sheet.width, bottom + 3)).convert("RGBA").split()
            brightest = ImageChops.lighter(ImageChops.lighter(r, g), b)
            mask = ImageChops.darker(brightest.point(dark), a.point(opaque))
            # A white center after averaging marks a solid 7×7 patch.
            patch = mask.filter(ImageFilter.BoxBlur(3)).crop((3, 3, sheet.width - 3, bottom - top + 3))
            centers += patch.histogram()[255]
    assert centers <= limit, (path.name, "opaque near-black patch centers", centers, limit)


def check_terrain_master() -> None:
    (width, height), _, sprites = gallery_layout()
    route_end = RIVER_START + len(RIVERS)
    assert [tile for tile, _, _, _ in sprites if GROUND_TILES <= tile < route_end] == list(range(GROUND_TILES, route_end))
    water = ROOT / "art/terrain-materials.webp"
    scale = MASTER_SCALE
    with Image.open(ROOT / "art" / TERRAIN_MASTER) as master:
        assert master.mode == "RGBA" and master.size == (width * scale, height * scale)
        for terrain in WATER:
            for resolution in (1, scale):
                flat = water_tile(water, terrain, 16, scale=resolution)
                shifted = ImageChops.offset(flat, 32 * resolution, 16 * resolution)
                assert flat.tobytes() == shifted.tobytes(), (terrain, resolution)
            x, y = next((x, y) for tile, _, x, y in sprites if tile == terrain * SLOPES + 16)
            center = master.crop(((x+16)*scale, (y+12)*scale, (x+48)*scale, (y+20)*scale))
            expected = flat.crop((16*scale, 12*scale, 48*scale, 20*scale)).convert("RGBA")
            assert center.tobytes() == expected.tobytes(), terrain


def level_edges(slope: int, raised: bool) -> tuple[int, ...]:
    """Return the edges that lie level at the bottom or top of a one-step slope."""
    left, right, bottom = SLOPE_CORNERS[slope]
    drops = (0, left - 16, bottom - 32, right - 16)
    if max(drops) - min(drops) != 9:
        return ()
    level = min(drops) if raised else max(drops)
    top, west, south, east = (drop == level for drop in drops)
    return tuple(i for i, joined in enumerate((west and south, south and east, top and east, west and top)) if joined)


def check_terrain_joins(atlas: Image.Image, road_banks: list[list[list[int]]], rivers: list[list[int]],
                        water: list[list[int]], land: tuple[list[list[int]], ...], *, scale: int = 1) -> None:
    rgb = atlas.convert("RGB")

    # Traffic uses both lanes on the flat approaches. Measure clear asphalt between dashes.
    for bank in road_banks:
        for height, x, y, _, _, _ in bank[:2]:
            cross_section = rgb.crop(((x + 28) * scale, y * scale, (x + 28) * scale + 1, (y + height) * scale))
            asphalt = 0
            for pixel in cross_section.get_flattened_data():
                assert isinstance(pixel, tuple) and len(pixel) == 3
                red, green, blue = pixel
                asphalt += max(pixel) <= 110 and red <= blue and green - red <= 12
            assert 19 * scale <= asphalt <= 24 * scale, (scale, x, y, asphalt)

    def edge_pixels(rect: list[int], slope: int, direction: int, offsets: range) -> tuple[int, list[tuple[int, ...]]]:
        height, x, y, _, mx, my = rect
        left, right, bottom = SLOPE_CORNERS[slope]
        start, top, end = ((0, left, bottom), (32, bottom, right), (32, 0, right), (0, left, 0))[direction]
        rise = end - top
        samples = []
        for offset in offsets:
            # Match the pixel centers on opposite sides of the half-open edge.
            column = start + offset - 1
            upper = math.ceil(rise * (offset + .5) / 32 - .5)
            row = top + upper - (direction < 2)
            other = row + (1 if direction < 2 else -1)
            mask_column = scale * (mx + column)
            assert 0 <= row < height and rgb.getpixel((mask_column, scale * (my + row))) == (0, 0, 0), (
                rect, direction, offset
            )
            if 0 <= other < height:
                assert rgb.getpixel((mask_column, scale * (my + other))) == (255, 255, 255), (rect, direction, offset)
            pixel = rgb.getpixel((scale * (x + column), scale * (y + row) + (scale - 1) * (direction < 2)))
            assert isinstance(pixel, tuple)
            samples.append(pixel)
        return rise, samples

    routes: list[list[tuple[list[int], int, tuple[int, ...]]]] = [
        [(rect, slope, route) for rect, (slope, route) in zip(bank, ROADS, strict=True)] for bank in road_banks
    ]
    river_tiles: list[tuple[list[int], int, tuple[int, ...]]] = []
    mouths: list[tuple[list[int], int, tuple[int, ...]]] = []
    for rect, (slope, terrain, route) in zip(rivers, RIVERS, strict=True):
        if terrain == 2:
            left, right, bottom = SLOPE_CORNERS[slope]
            # Twice the projected drop at each edge midpoint.
            drop = (left + bottom - 48, right + bottom - 48, right - 16, left - 16)
            upstream, downstream = sorted(route, key=drop.__getitem__)
            assert drop[upstream] < drop[downstream], (slope, route)
            mouths.append((rect, slope, (downstream,)))
            route = (upstream,)
        river_tiles.append((rect, slope, route))
    groups = [(tiles, range(14, 19), 16) for tiles in (*routes, river_tiles)]
    sea_tiles = [(rect, 16, (0, 1, 2, 3)) for rect in water]
    groups.extend(([tile], range(1, 31), 16) for tile in sea_tiles)
    groups.append(([sea_tiles[WATER.index(2)], *mouths], range(1, 31), 16))
    for tiles, offsets, tolerance in groups:
        for direction in range(4):
            opposite = (direction + 2) % 4
            neighbor = next(rect for rect, slope, route in tiles if slope == 16 and opposite in route)
            rise, expected = edge_pixels(neighbor, 16, opposite, offsets)
            for rect, slope, route in tiles:
                if direction not in route:
                    continue
                actual_rise, actual = edge_pixels(rect, slope, direction, offsets)
                assert actual_rise == rise, (rect, direction)
                assert all(abs(a - b) <= tolerance for actual_rgb, expected_rgb in zip(actual, expected, strict=True)
                           for a, b in zip(actual_rgb, expected_rgb, strict=True)), (rect, direction)

    # The turf thins out inside a transition tile. Its level edges match the same slope in plain sand or grass.
    *plain, transition = land
    for raised, bank in enumerate(plain):
        for slope, (rect, expected_rect) in enumerate(zip(transition, bank, strict=True)):
            for direction in level_edges(slope, bool(raised)):
                _, actual = edge_pixels(rect, slope, direction, range(1, 31))
                _, expected = edge_pixels(expected_rect, slope, direction, range(1, 31))
                assert all(abs(a - b) <= 8 for actual_rgb, expected_rgb in zip(actual, expected, strict=True)
                           for a, b in zip(actual_rgb, expected_rgb, strict=True)), (rect, direction)


def check_shoreline(atlas: Image.Image, water: list[list[int]], *, scale: int = 1) -> None:
    """Follow the waterline down the two tiles that alternate along a vertical coast."""
    rgb = atlas.convert("RGB")
    for land_side, tiles in ((0, ((13, 0), (5, 32))), (1, ((15, 32), (7, 0)))):
        shore = []
        for slope, offset in tiles:
            height, x, y, width, mx, my = water[slope]
            for row in range(8 * scale, (height - 8) * scale):
                columns = [column for column in range(width * scale)
                           if rgb.getpixel((mx * scale + column, my * scale + row)) == (0, 0, 0)]
                dry = []
                for column in columns:
                    pixel = rgb.getpixel((x * scale + column, y * scale + row))
                    assert isinstance(pixel, tuple)
                    if pixel[0] > pixel[2] + 24:
                        dry.append(column)
                if dry and len(dry) < len(columns):
                    shore.append((min(dry) if land_side else max(dry)) / scale + offset)
        assert len(shore) > 16 * scale, (land_side, len(shore))
        assert max(shore) - min(shore) <= 8, (land_side, "sawtooth waterline", min(shore), max(shore))


def check_ground_colors(atlas: Image.Image, ground: list[list[int]], positions: list[list[int]], path: Path) -> None:
    for terrain in (0, 1):
        count, first = ground[terrain * SLOPES + 16]
        height, _, _, width, mx, my = positions[first]
        mask = atlas.crop((mx, my, mx + width, my + height)).convert("L")
        edge = ImageChops.difference(mask.filter(ImageFilter.MaxFilter(3)), mask).convert("RGB")
        variants = [atlas.crop((x, y, x + width, y + height)).convert("RGB")
                    for _, x, y, _, _, _ in positions[first:first + count]]
        center = (width // 4, height // 3, 3 * width // 4, 2 * height // 3)
        assert len({tile.crop(center).tobytes() for tile in variants}) == count, (path, terrain, "flat interiors")
        for variant in variants[1:]:
            difference = ImageChops.difference(variants[0], variant)
            assert ImageChops.multiply(difference, edge).getbbox() is None, (path, terrain, "flat edges")

    # Slope 8 descends through the center of the tile from top to bottom.
    for terrain in (2, 3):
        count, first = ground[terrain * SLOPES + 8]
        for height, x, y, width, _, _ in positions[first:first + count]:
            center_x = x + width // 2
            top = ImageStat.Stat(atlas.crop((center_x - 3, y + 3, center_x + 3, y + 8)).convert("RGB")).mean
            bottom = ImageStat.Stat(atlas.crop((center_x - 3, y + height - 8, center_x + 3, y + height - 3))
                                    .convert("RGB")).mean
            if terrain == 2:
                assert top[0] > top[1] > top[2] and bottom[0] < min(bottom[1:]), (path, terrain, top, bottom)
            else:
                assert top[1] > max(top[0], top[2]) and bottom[0] > bottom[1] > bottom[2], (path, terrain, top, bottom)


def check_xor_sprite(atlas: Image.Image, path: Path, rect: tuple[int, ...], scale: int) -> Image.Image:
    height, width, x, y, mx, my = (value * scale for value in rect)
    assert min(x, y, mx, my) >= 0 and max(x, mx) + width <= atlas.width and max(y, my) + height <= atlas.height, (
        path, rect
    )
    mask = atlas.crop((mx, my, mx + width, my + height))
    colors = mask.getcolors(2)
    assert colors and all(color in {(0, 0, 0), (255, 255, 255)} for _, color in colors), (path, "mask", rect)
    sprite = atlas.crop((x, y, x + width, y + height))
    assert ImageChops.multiply(sprite, mask).getbbox() is None, (path, "color behind white mask", rect)
    return mask


def check_map_sidecars(rows: list[dict[str, Any]]) -> None:
    sources = [row for row in rows if "truecolor2" in row]
    expected = {ROOT / "hd2/GRAFIK" / f"{name}.png" for name in MAP_ATLASES_2X}
    assert len(sources) == len(expected)
    assert {ROOT / row["truecolor2"] for row in sources} == expected == set((ROOT / "hd2").rglob("*.png"))

    data = ROOT / "pack/DATA"
    english = ROOT / "english-overlay/DATA"
    building_tables = {}
    for name in ("HAUSPOS.DAT", "HAUSNR.DAT"):
        german_rows = [tuple(map(int, line.split())) for line in (data / name).read_text().splitlines()]
        english_rows = [tuple(map(int, line.split())) for line in (english / name).read_text().splitlines()]
        assert german_rows == english_rows, name
        building_tables[name] = german_rows
    building_frames = building_tables["HAUSPOS.DAT"]
    layouts: dict[str, set[tuple[int, ...]]] = {name: set() for name in MAP_ATLASES_2X}
    for _, _, first, _, _, _, count, bank in building_tables["HAUSNR.DAT"]:
        layouts[BUILDING_ATLAS_BANKS[bank]].update(row[:6] for row in building_frames[first:first + count])
    layouts["GFXPALM2"].update(tuple(map(int, line.split()))[:6]
                               for line in (data / "PALMEPOS.DAT").read_text().splitlines() if line)
    layouts["GFXPALM2"].update(SAPLING_RECTS)
    layouts["GFXFLUG"].update(tuple(row[:6]) for row in FLIGHT_LAYOUT)
    for frame, row in enumerate(metrics()):
        if frame and row[0]:
            layouts[SHEETS[row[-1]]].add(row[:6])
    for name in TERRAIN_ATLASES:
        layouts[name].update((height, width, x, y, mx, my) for height, x, y, width, mx, my in RECTANGLES.values())

    for row in sources:
        relative = Path(row["path"])
        source = ROOT / row["truecolor2"]
        assert row["kind"] == "bmp" and relative.parent == Path("GRAFIK") and relative.suffix == ".BMP", relative
        assert source == ROOT / (Path("hd2") / relative).with_suffix(".png"), source
        with source.open("rb") as stream:
            assert stream.read(26)[24:26] == b"\x08\x02", source
        native_path = ROOT / row.get("truecolor", row["file"])
        with Image.open(native_path) as native, Image.open(source) as sheet:
            assert sheet.format == "PNG" and sheet.mode == "RGB" and sheet.size == (2 * native.width, 2 * native.height), source
            nearest = sheet.resize(native.size, Image.Resampling.NEAREST).resize(sheet.size, Image.Resampling.NEAREST)
            assert ImageChops.difference(sheet, nearest).getbbox() is not None, (source, "pixel-doubled artwork")
            name = relative.stem
            assert layouts[name], source
            native_atlases = []
            if name in BUILDING_ATLAS_BANKS.values():
                indexed_path = ROOT / row["file"]
                with Image.open(indexed_path) as indexed:
                    assert indexed.mode == "P" and native.mode == "RGB" and indexed.size == native.size, relative
                    native_atlases = [(indexed.convert("RGB"), indexed_path), (native, native_path)]
            for rect in layouts[name]:
                height, width, _, _, mx, my = rect
                mask = check_xor_sprite(sheet, source, rect, 2)
                for atlas, path in native_atlases:
                    check_xor_sprite(atlas, path, rect, 1)
                if name in TERRAIN_ATLASES or (name == "GFXFLUG" and height == 32):
                    base_mask = native.crop((mx, my, mx + width, my + height)).convert("RGB")
                    assert base_mask.resize(mask.size, Image.Resampling.NEAREST).tobytes() == mask.tobytes(), (source, mx, my)


def check_map_plants() -> None:
    for name, columns in (("cactus", 1), ("palm-saplings", 2)):
        with Image.open(ROOT / "art" / f"{name}.webp") as source:
            side = source.height
            assert source.mode == "RGBA" and source.width == columns * side
            for column in range(columns):
                alpha = source.crop((column * side, 0, (column + 1) * side, side)).getchannel("A")
                bounds = alpha.getbbox()
                assert bounds and min(bounds[:2]) > 0 and max(bounds[2:]) < side, name

    data = ROOT / "pack/DATA"
    _, _, first, _, _, _, frames, bank = map(int, (data / "HAUSNR.DAT").read_text().splitlines()[PALM_KIND].split())
    assert bank == 1 and frames == len(NATIVE_PALMS) + len(SAPLING_RECTS)
    buildings = (data / "HAUSPOS.DAT").read_text().splitlines()
    palms = (data / "PALMEPOS.DAT").read_text().splitlines()
    for name, rectangles in (
        ("GFXHAUS1", [tuple(map(int, line.split()))[:6] for line in buildings[first:first + frames]]),
        ("GFXPALM2", [*(tuple(map(int, line.split()))[:6] for line in palms if line), *SAPLING_RECTS]),
    ):
        for directory, suffix, scale in (("pack", "BMP", 1), ("hd", "png", 1), ("hd2", "png", 2)):
            with Image.open(ROOT / directory / "GRAFIK" / f"{name}.{suffix}") as atlas:
                for frame in range(CACTUS_FRAME, frames):
                    height, width, x, y, mx, my = (value * scale for value in rectangles[frame])
                    sprite = atlas.crop((x, y, x + width, y + height)).convert("RGB")
                    mask = atlas.crop((mx, my, mx + width, my + height)).convert("RGB")
                    colors = mask.getcolors(2)
                    assert colors and {color for _, color in colors} == {(0, 0, 0), (255, 255, 255)}, (
                        name, directory, frame
                    )
                    assert ImageChops.multiply(sprite, mask).getbbox() is None, (name, directory, frame)
                    if frame == CACTUS_FRAME:
                        check_cactus_blossoms(sprite, scale, name, directory)


def check_cactus_blossoms(sprite: Image.Image, scale: int, name: str, directory: str) -> None:
    channels = iter(sprite.tobytes())
    red = {
        (index % sprite.width, index // sprite.width)
        for index, (r, g, b) in enumerate(zip(channels, channels, channels))
        if r >= 142 and r - g >= 44 and r - b >= 37
    }
    clusters = 0
    while red:
        pending = [red.pop()]
        area = 0
        while pending:
            x, y = pending.pop()
            area += 1
            neighbors = red & {(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)}
            red.difference_update(neighbors)
            pending.extend(neighbors)
        clusters += area >= 2 * scale**2
    assert clusters == 3, (name, directory, "red blossom clusters", clusters)


def check_film_video(path: Path, preview: Path, dimensions: list[int], *, english: bool = False) -> None:
    name = path.stem.lower()
    fps = film_frame_rate(name, path.parent.name)
    frame_count = round(fps * film_duration(name, english=english))
    width, height = (max(4, (side + 3) // 4 * 4) for side in dimensions)
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v",
        "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames",
        "-of", "json", str(path),
    ]))["streams"]
    assert streams == [{
        "codec_name": "cinepak", "width": width, "height": height, "r_frame_rate": f"{fps}/1",
        "nb_frames": str(frame_count),
    }], (path, streams)
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v", "-count_packets",
        "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_packets",
        "-of", "json", str(preview),
    ]))["streams"]
    assert streams == [{
        "codec_name": "vp9", "width": width, "height": height, "r_frame_rate": f"{fps}/1",
        "nb_read_packets": str(frame_count),
    }], (preview, streams)


def check_cinema_master(artwork: str) -> Path:
    master = (ROOT / "art" / artwork).with_suffix(".webm")
    still = master.with_suffix(".webp")
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_packets",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,"
        "color_space,color_transfer,color_primaries,nb_read_packets",
        "-of", "json", str(master),
    ]))["streams"]
    assert len(streams) == 1 and streams[0]["codec_type"] == "video", (master, streams)
    stream = streams[0]
    width, height = stream["width"], stream["height"]
    assert width >= CINEMA_SIZE[0] and height >= CINEMA_SIZE[1] and 3 * width == 4 * height, (master, stream)
    assert stream["codec_name"] == "vp9", (master, stream)
    fps = f"{cinema_rate(master.stem)}/1"
    assert stream["r_frame_rate"] == stream["avg_frame_rate"] == fps, (master, stream)
    assert stream["nb_read_packets"] == str(cinema_count(master.stem)), (master, stream)
    assert {stream.get(key) for key in ("color_space", "color_transfer", "color_primaries")} == {"bt709"}, (
        master, stream,
    )
    with Image.open(still) as image:
        assert image.format == "WEBP" and image.width >= width and image.height >= height, (still, image.size)
        assert 3 * image.width == 4 * image.height, (still, image.size)
        image.verify()
    thumbnail = (ROOT / "browser/previews" / artwork).with_suffix(".webp")
    with Image.open(thumbnail) as image:
        assert image.format == "WEBP" and image.size == (320, 240), (thumbnail, image.size)
        image.verify()
    return master


def film_audio_streams(path: Path) -> list[dict[str, Any]]:
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=codec_name,sample_rate,channels", "-of", "json", str(path),
    ])
    return json.loads(probe)["streams"]


def check_film_audio(avi: Path, webm: Path) -> tuple[bytes, bytes]:
    tracks = []
    for path, codec, source_rate, channels in ((avi, "adpcm_ms", "22050", 1), (webm, "opus", "48000", 2)):
        assert film_audio_streams(path) == [{"codec_name": codec, "sample_rate": source_rate, "channels": channels}], path
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "22050", "-f", "s16le", "-",
        ])
        samples = array("h", raw)
        if sys.byteorder == "big":
            samples.byteswap()
        length = 22050 * film_duration(avi.stem.lower())
        assert abs(len(samples) - length) <= 882, (path, "soundtrack duration", len(samples))
        assert max(map(abs, samples)) <= 26_030, (path, "soundtrack peak")
        power = sum(value * value for value in samples) / len(samples)
        level = 10 * math.log10(power / 32768**2)
        assert -31 <= level <= -17, (path, "soundtrack RMS", level)
        for edge in (samples[:441], samples[-441:]):
            assert sum(value * value for value in edge) / len(edge) < power / 25, (path, "soundtrack fade")
        tracks.append(samples)
    dot = sum(a * b for a, b in zip(*tracks))
    norm = math.sqrt(math.prod(sum(value * value for value in samples) for samples in tracks))
    assert dot / norm >= .90, (avi, webm, "soundtracks differ")
    return hashlib.sha256(tracks[0].tobytes()).digest(), hashlib.sha256(tracks[1].tobytes()).digest()


def check_film_cues() -> None:
    films = {name: film_duration(name) for name in (*FILM_SOUND_SCENES, "sunflow", "titel")}
    films["sunflow-en"] = film_duration("sunflow", english=True)
    assert FILM_CUES.keys() == films.keys()
    used = set()
    for name, sheet in FILM_CUES.items():
        reached = 0.
        for bed in sheet["beds"]:
            assert abs(bed["start"] - reached) <= .05 and bed["start"] < bed["end"], (name, bed, "gap in the ambience")
            reached = bed["end"]
            used.add(bed["file"])
        assert abs(reached - films[name]) <= .05, (name, "ambience ends early", reached)
        assert sheet["events"], name
        for event in sheet["events"]:
            assert 0 <= event["at"] < films[name] and -1 <= event.get("pan", 0) <= 1, (name, event)
            used.add(event["file"])
    stored = {path.relative_to(FILM_BANK).as_posix() for path in FILM_BANK.glob("*/*.flac")}
    assert used == stored, ("film cuts", used ^ stored)


def check_film_soundtracks(rows: list[dict[str, Any]]) -> None:
    groups: dict[str, dict[str, tuple[bytes, bytes]]] = {}
    scores: dict[tuple[str, float, str], bytes] = {}
    for row in rows:
        if row["kind"] != "avi":
            continue
        avi, webm = ROOT / row["file"], ROOT / row["preview"]
        name = avi.stem.lower()
        if name in FILM_SOUND_SCENES:
            groups.setdefault(name, {})[avi.parent.name] = check_film_audio(avi, webm)
        elif name == "abking":
            assert not film_audio_streams(avi) and not film_audio_streams(webm), avi
        else:
            assert name in {"sunflow", "titel"}, avi
            seconds = film_duration(name, english=row["edition"] == "English")
            for path, codec, rate, channels in ((avi, "adpcm_ms", "22050", 1), (webm, "opus", "48000", 2)):
                assert film_audio_streams(path) == [{"codec_name": codec, "sample_rate": rate, "channels": channels}], path
                raw = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "22050", "-f", "s16le", "-",
                ])
                assert abs(len(raw) // 2 - seconds * 22050) <= 882, (path, "score duration")
                digest = hashlib.sha256(raw).digest()
                assert scores.setdefault((name, seconds, codec), digest) == digest, path
    for codec in ("adpcm_ms", "opus"):
        german = scores["sunflow", film_duration("sunflow"), codec]
        english = scores["sunflow", film_duration("sunflow", english=True), codec]
        title = scores["titel", film_duration("titel"), codec]
        assert len({german, english, title}) == 3, ("The opening films need distinct scores", codec)
    assert groups.keys() == FILM_SOUND_SCENES.keys()
    takes = set()
    for name, banks in groups.items():
        assert banks.keys() == {"FILMHI", "FILMLO"} and banks["FILMHI"] == banks["FILMLO"], name
        takes.add(banks["FILMHI"][0])
    assert len(takes) == len(groups)


def check_effect_master(path: Path, duration: float) -> None:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_name,sample_rate,channels,bits_per_raw_sample,duration_ts", "-of", "json", str(path)],
        capture_output=True, check=True,
    )
    assert json.loads(probe.stdout)["streams"] == [{
        "codec_name": "flac", "sample_rate": str(SAMPLE_RATE), "channels": 1,
        "bits_per_raw_sample": "16", "duration_ts": round(duration * SAMPLE_RATE),
    }], path


def check_shared_channels(song: Song) -> None:
    """Require every note and controller to fall while its part holds the channel."""
    for index, part in enumerate(song.parts):
        moments = [(tick, tick + length) for tick, length, player, _, _ in song.voiced if player == index]
        moments += [(tick, tick) for tick, _, _ in part.events if tick <= song.end]
        for start, stop in moments:
            assert any(first <= start and stop <= last for first, last in song.turns[index]), (song.title, part.name, start)


def check_midi_tracks(path: Path, raw: bytes) -> None:
    """Walk the chunks and events, and require every note to end in its own track."""
    assert raw[:4] == b"MThd" and int.from_bytes(raw[4:8], "big") == 6, path
    kind, count = int.from_bytes(raw[8:10], "big"), int.from_bytes(raw[10:12], "big")
    assert kind == 1 and count > 1, path
    position, ends, tempos, last = 14, set(), [], 0
    for _ in range(count):
        assert raw[position:position + 4] == b"MTrk", path
        stop = position + 8 + int.from_bytes(raw[position + 4:position + 8], "big")
        position += 8
        tick, held, closed = 0, set(), False

        def number() -> int:
            nonlocal position
            value = 0
            while True:
                octet = raw[position]
                position += 1
                value = value << 7 | octet & 127
                if octet < 128:
                    return value

        while position < stop:
            assert not closed, path
            tick += number()
            status = raw[position]
            assert status >= 128, (path, "running status")
            if status == 255:
                meta = raw[position + 1]
                closed = meta == 0x2f
                last = max(last, 0 if closed else tick)
                position += 2
                length = number()
                if meta == 0x51:
                    tempos.append((tick, int.from_bytes(raw[position:position + length], "big")))
                position += length
                continue
            size = 1 if status >> 4 in {0xc, 0xd} else 2
            data = raw[position + 1:position + 1 + size]
            assert status < 240 and len(data) == size and max(data) < 128, (path, tick)
            position += 1 + size
            if status >> 4 == 9:
                assert data[1] and (status & 15, data[0]) not in held, (path, tick, "repeated note")
                held.add((status & 15, data[0]))
            elif status >> 4 == 8:
                held.remove((status & 15, data[0]))
        assert position == stop and closed and not held, path
        ends.add(tick)
    assert position == len(raw) and len(ends) == 1, path

    # The game starts the credits, and repeats them, when the player's position equals the length.
    # Wine counts position in whole milliseconds per step up to the last event, and length from the tempo.
    assert tempos == [(0, int.from_bytes(raw[12:14], "big") * 1000)], (path, "needs one tempo with ticks of a millisecond", tempos[:3])
    assert ends == {last}, (path, "silence after the last event", last, ends)


def check_music_audio(master: Path, preview: Path, seconds: float) -> None:
    for path, codec, rate in ((master, "flac", MASTER_RATE), (preview, "opus", 48000)):
        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_name,sample_rate,channels,duration", "-of", "json", str(path),
        ])
        streams = json.loads(probe)["streams"]
        assert len(streams) == 1, path
        stream = streams[0]
        assert (stream["codec_name"], int(stream["sample_rate"]), stream["channels"]) == (codec, rate, 2), path
        assert abs(float(stream["duration"]) - seconds) < .03, path


def check_animation_renders() -> None:
    for name, groups in VENUE_SHEETS:
        positions, (width, height) = appended_gallery((0, 0), groups, SECONDARY_FRAME_SIZES)
        with Image.open(ROOT / "art" / (name + ".webp")) as sheet:
            assert sheet.mode == "RGBA" and sheet.size == (width*RENDER_SCALE, height*RENDER_SCALE)
            for group in groups:
                w, h = SECONDARY_FRAME_SIZES[group.start]
                poses = set()
                for frame in group:
                    x, y = positions[frame]
                    tile = sheet.crop((x*RENDER_SCALE, y*RENDER_SCALE, (x+w)*RENDER_SCALE, (y+h)*RENDER_SCALE))
                    bounds = tile.getbbox()
                    if frame in BLANK_FRAMES:
                        assert bounds is None, frame
                        continue
                    # A show is cut out of its building, so check_venue_shows() compares its edges with the building.
                    assert bounds and (group.start in SHOWS or min(bounds[:2]) > 0 and bounds[2] < tile.width
                                       and bounds[3] < tile.height), frame
                    poses.add(hashlib.sha256(tile.tobytes()).digest())
                assert len(poses) == len(set(group) - set(BLANK_FRAMES)), group
    for name, w, h, counts, margin in (
        ("fleet-renders", 640, 640, [8] * 20, 12),
        ("utility-wildlife-animations", 896, 896, [8] * 8, 1),
        ("island-activities", 1240, 640, [len(group) for group in SPORT_SEQUENCES], 1),
    ):
        with Image.open(ROOT / "art" / (name + ".webp")) as renders:
            columns = max(counts)
            assert renders.mode == "RGBA" and renders.size == (columns * w, len(counts) * h)
            for row, count in enumerate(counts):
                poses = set()
                for col in range(columns):
                    tile = renders.crop((col*w, row*h, (col+1)*w, (row+1)*h))
                    bounds = tile.getbbox()
                    if col >= count:
                        assert bounds is None, (name, row, col)
                        continue
                    assert bounds and min(bounds[:2]) >= margin and bounds[2] <= w-margin and bounds[3] <= h-margin, (name, row, col)
                    poses.add(hashlib.sha256(tile.tobytes()).digest())
                assert len(poses) == count, (name, row)


def check_stripped_building(atlas: Image.Image, model: Image.Image, columns: int,
                            positions: list[tuple[int, ...]], scale: int, y0: int,
                            kind: int) -> None:
    expected = model.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    bounds = expected.getbbox()
    assert bounds is not None, kind
    assembled = assemble_building(atlas, columns, positions, scale=scale)
    assert assembled.getchannel("A").tobytes() == expected.crop(bounds).tobytes(), (kind, scale)

    # Replay the map's painter order, including the terrain under each sprite.
    terrain = terrain_diamond(scale)
    painted = Image.new("L", expected.size)
    x0 = model.width // 2 - 32 * scale
    for frame in sorted(range(len(positions)), key=lambda i: sum(divmod(i, columns))):
        h, w, _, _, mx, my, lift, *_ = positions[frame]
        row, column = divmod(frame, columns)
        x = x0 + (column - row) * 32 * scale
        y = (y0 + (column + row) * 16) * scale
        painted.paste(127, (x, y), terrain)
        mask = atlas.crop((mx * scale, my * scale, (mx + w) * scale, (my + h) * scale))
        opaque = mask.convert("L").point(lambda a: 255 if a < 128 else 0)
        painted.paste(255, (x, y - lift * scale), opaque)
    survived = painted.point(lambda a: 255 if a == 255 else 0)
    assert survived.tobytes() == expected.tobytes(), (kind, scale)


def check_venue_shows() -> None:
    """The moving lights repaint part of a building, so the rest of each frame must match it."""
    frames = venue_renders(ROOT / "art")
    with Image.open(ROOT / "art/leisure-facilities.webp") as artwork:
        venues = artwork.convert("RGBA")
    for first, (kind, left, top) in SHOWS.items():
        # The front tile starts 32 pixels right and 23 pixels below the corner of the footprint.
        x, y = 2 * (left + 32), 2 * (top + 23 - LEISURE_TOP_EDGES[kind])
        building = leisure_model(venues, kind, 2)
        sequence = next(group for group in GROUPS if group.start == first)
        repainted = []
        for frame in sequence:
            w, h = (2 * side for side in FRAME_SIZES[frame])
            show = frames[frame].resize((w, h), Image.Resampling.LANCZOS)
            under = building.crop((x, y, x + w, y + h))
            edges = ImageChops.difference(*(
                image.getchannel("A").point(lambda a: 255 if a >= 128 else 0) for image in (show, under)
            )).histogram()[255] / (w * h)
            assert edges <= .008, ("lights drift off the building", frame, edges)
            red, green, blue = ImageChops.difference(show.convert("RGB"), under.convert("RGB")).split()
            shift = ImageChops.lighter(ImageChops.lighter(red, green), blue)
            repainted.append(sum(shift.histogram()[48:]) / (w * h))
        # A frame drawn one map pixel off repaints over a third of the wheel, the sign and the dance floor.
        assert min(repainted) <= .32, ("lights drift off the building", first, min(repainted))


def check_bridge_approaches(alpha: Image.Image) -> None:
    scale = alpha.width // (5 * 64)
    for frame, (start, end) in enumerate(((0, 0), (0, 0), (0, 9), (9, 0), (0, 0))):
        for x in (17, 32, 47):
            # Sample across the paving one pixel inside the approach edges.
            height = start + (end - start) * (x - 16) / 32
            center = 23 + (x - 32) / 2 + height
            for offset in (-9, -4, 0, 4, 9):
                px = (frame * 64 + x + offset) * scale
                py = round((center - offset / 2) * scale)
                _, coverage = alpha.crop((px - 2, py - 2, px + 3, py + 3)).getextrema()
                assert isinstance(coverage, int) and coverage >= 180, ("bridge deck approach", frame, x, offset)


def check_building_renders() -> None:
    atlas = Image.new("RGB", (128, 8))
    atlas.paste("white", (64, 0, 128, 8))
    atlas.putpixel((60, 1), (255, 0, 0))
    atlas.putpixel((124, 1), (0, 0, 0))
    atlas.putpixel((2, 7), (0, 0, 255))
    atlas.putpixel((66, 7), (0, 0, 0))
    building = assemble_building(atlas, 2, [(4, 64, 0, 0, 64, 0, 4, 0), (4, 64, 0, 4, 64, 4, 13, 0)])
    assert building.size == (27, 10)
    assert building.getpixel((26, 0)) == (255, 0, 0, 255)
    assert building.getpixel((0, 9)) == (0, 0, 255, 255)
    assert building.getpixel((1, 1)) == (0, 0, 0, 0)

    for path, scale in (("pack/GRAFIK/GFXHAUS9.BMP", 1), ("hd/GRAFIK/GFXHAUS9.png", 1),
                        ("hd2/GRAFIK/GFXHAUS9.png", 2)):
        with Image.open(ROOT / path) as bridge_atlas:
            rgb = bridge_atlas.convert("RGB")
            overlap = river_bridge_road_overlap(scale)
            width, height = 64 * scale, RIVER_BRIDGE_HEIGHT * scale
            y = RIVER_BRIDGE_Y * scale
            for frame in range(4):
                x = frame * 2 * width
                color = rgb.crop((x, y, x + width, y + height))
                mask = rgb.crop((x + width, y, x + 2 * width, y + height)).convert("L")
                assert not ImageChops.multiply(ImageChops.invert(mask), overlap).getbbox(), (path, frame)
                assert not ImageChops.multiply(color.convert("L"), overlap).getbbox(), (path, frame)

    # Simulate a roof cut into two map cells. Its last opaque column must stay flat.
    patch = Image.new("RGBA", (16, 16), (200, 120, 80, 255))
    patch.paste((0, 0, 0, 0), (8, 0, 16, 16))
    for channel in sprite_color(patch).crop((0, 0, 8, 16)).split():
        low, high = channel.getextrema()
        assert isinstance(low, int) and isinstance(high, int)
        assert high-low <= 1, "Sharpening seam along sprite mask"
    for name, columns, count in (
        ("palm-renders", 5, 10),
        ("resort-buildings", 4, 16), ("island-services", 2, 4), ("bridges", 5, 5),
        ("dining-facilities", 4, len(DINING_SLOTS)), ("shop-facilities", 3, len(SHOP_SLOTS)),
        ("leisure-facilities", 4, len(LEISURE_SLOTS)), ("landscape-features", 2, len(LANDSCAPE_CUTOUTS)),
        ("airfield-terminals", 1, 2), ("airfield-towers", 3, 3), ("airport-terminals", 2, 4), ("landmark-renders", 3, len(LANDMARK_FRAMES)),
        ("port-renders", 4, 8),
        ("surf-rental", 1, 1), ("dune-campsite", 3, 3),
    ):
        with Image.open(ROOT / f"art/{name}.webp") as master:
            rows = (count + columns - 1) // columns
            assert master.mode == "RGBA" and master.width % columns == master.height % rows == 0, name
            alpha = master.getchannel("A")
            w, h = master.width // columns, master.height // rows
            for i in range(count):
                x, y = i % columns * w, i // columns * h
                bounds = alpha.crop((x, y, x+w, y+h)).getbbox()
                assert bounds and min(bounds[:2]) > 0 and bounds[2] < w and bounds[3] < h, (name, i)
            if name == "bridges":
                check_bridge_approaches(alpha)
            elif name == "surf-rental":
                # The framing camera fits the whole model, so an oversized roof shrinks the hut.
                left, top, right, bottom = alpha.getbbox()
                assert (right - left) / (bottom - top) < 1.7, (name, "roof overhangs the lot")


def check_district_sprites(footprints: list[str], lines: list[bytes]) -> None:
    definitions = [tuple(int(value) for value in row.split()) for row in footprints]
    assert sorted(kind for kinds in BUILDING_PREVIEW_KINDS.values() for kind in kinds) == list(range(len(definitions)))
    structures = {(bank, tuple(lines[first:first + count]))
                  for _, _, first, _, _, _, count, bank in definitions}
    assert len(structures) == len(definitions), "A building reuses another kind's frames"

    variants: Counter[int] = Counter()
    signatures: set[bytes] = set()
    with (
        Image.open(ROOT / "pack/GRAFIK/GFXHAUS1.BMP") as atlas,
        Image.open(ROOT / "hd/GRAFIK/GFXHAUS1.png") as rgb_atlas,
    ):
        for kind, model in district_models(ROOT / "art", FOOTPRINTS):
            _, _, first, columns, _, span, count, bank = definitions[kind]
            variant = variants[kind]
            variants[kind] += 1
            assert bank == 1 and variant * span < count, kind
            frames = lines[first + variant * span:first + (variant + 1) * span]
            positions = [tuple(int(value) for value in row.split()) for row in frames]
            actual = assemble_building(atlas, columns, positions)
            assert positions[0][6] >= max(
                frame[6] - sum(divmod(index, columns)) * TILE_DEPTH for index, frame in enumerate(positions)
            ), kind
            if kind in COMPACT_PREVIEW_KINDS:
                assert actual.width <= 100 and actual.height <= 88, kind
            alpha = model.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
            bounds = alpha.getbbox()
            assert bounds is not None, (kind, variant)
            expected = alpha.crop(bounds)
            assert actual.size == expected.size and actual.getchannel("A").tobytes() == expected.tobytes(), kind
            rgb = Image.new("RGBA", model.size)
            rgb.paste(sprite_color(model), mask=alpha)
            reassembled = assemble_building(rgb_atlas, columns, positions)
            assert reassembled.tobytes() == rgb.crop(bounds).tobytes(), kind
            signature = hashlib.sha256(str(actual.size).encode() + actual.tobytes()).digest()
            assert signature not in signatures, (kind, variant)
            signatures.add(signature)
    assert all(variants[kind] * definitions[kind][5] == definitions[kind][6] for kind in variants)


def check_resort_masks(footprints: list[str], lines: list[bytes]) -> None:
    with Image.open(ROOT / "art/resort-renders.webp") as master, \
            Image.open(ROOT / "pack/GRAFIK/GFXHAUS9.BMP") as atlas:
        assert master.size == (1536, 2368) and master.mode == "RGBA"
        for top, width, height, kinds in (
            (0, 64, 32, (31, 31, 31)), (32, 96, 48, (13, 14)), (HOTEL_TOP, 128, HOTEL_HEIGHT, (53,)),
            (HARBOR_TOP, 96, 48, HARBOR_KINDS[:2]), (HARBOR_TOP + 48, 96, 48, HARBOR_KINDS[2:]),
        ):
            for column, kind in enumerate(kinds):
                left = (192 - len(kinds) * width) // 2 + column * width
                cell = master.crop((left*8, top*8, (left+width)*8, (top+height)*8))
                bounds = cell.getchannel("A").getbbox()
                assert bounds and min(bounds[:2]) > 0 and bounds[2] < cell.width and bounds[3] < cell.height, kind
                alpha = cell.resize((width, height), Image.Resampling.LANCZOS).getchannel("A")
                expected = alpha.point(lambda a: 0 if a >= 128 else 255)
                first = int(footprints[kind][10:15])
                if kind == 31:
                    first += column
                    offsets = (0,)
                elif kind == 53:
                    offsets = (32, 64, 0, 32)
                else:
                    # The lower end must follow the long axis of the map footprint.
                    left_end = alpha.crop((0, 0, 32, height)).getbbox()
                    right_end = alpha.crop((64, 0, 96, height)).getbbox()
                    along_x = int(footprints[kind][15:20]) == 2
                    assert left_end and right_end and (left_end[3] < right_end[3]) == along_x, kind
                    offsets = (0, 32) if along_x else (32, 0)
                mask = Image.new("L", expected.size, 255)
                for frame, offset in enumerate(offsets):
                    line = lines[first + frame]
                    x, y = int(line[20:25]), int(line[25:30])
                    tile = atlas.crop((x, y, x+64, y+height)).convert("L")
                    # The front cell replaces the ground under the entire overlap.
                    if kind == 53 and frame < 3:
                        mask.paste(0, (offset, 0), ImageChops.invert(tile))
                    else:
                        start = height - 33 if kind == 53 else 0
                        mask.paste(tile.crop((0, start, 64, height)), (offset, start))
                assert mask.tobytes() == expected.tobytes(), (kind, column)


def check_legacy_pixels(name: str, image: Image.Image) -> None:
    if name == "AUKTION2":
        for index, color in enumerate(AUCTION_SWATCHES):
            assert image.getpixel((32*index+16, 16)) == tuple(bytes.fromhex(color[1:])), (name, index)
        return
    box, color = {
        "AUKTION1": ((54, 42, 179, 167), (0, 252, 0)),
        "SABOWIN2": ((12, 30, 137, 155), (255, 0, 255)),
        "SECOND": ((0, 0, *image.size), (255, 255, 255)),
    }[name]
    field = image.crop(box)
    assert field.getcolors(1) == [(field.width * field.height, color)], name


def check_splash_title() -> None:
    with Image.open(ROOT / "art/airstrip.webp") as airstrip:
        rendered = splash_title_master(airstrip)
    with Image.open(ROOT / "art" / SPLASH_TITLE_MASTER) as master:
        assert master.size == rendered.size and master.tobytes() == rendered.tobytes()


def check_sleeves() -> None:
    """Require one square sleeve for each score, under the score's own title."""
    assert {name: title for name, title, *_ in SLEEVES} == {name: music_score(name).title for name in SCORES}
    for name in SCORES:
        path = ROOT / "art" / f"sleeve-{name}.webp"
        with Image.open(path) as image:
            assert image.size == (1200, 1200), path


def check_jukebox() -> None:
    """Require the soundfonts of the browser's list, each with recordings of the current scores."""
    book = json.loads((ROOT / "browser/shop/jukebox.json").read_text())
    shelves = (ROOT / "browser/shelves.js").read_text().partition("export const sounds = [")[2].partition("];")[0]
    assert list(book["sizes"]) == re.findall(r'id: "([^"]+)"', shelves)
    assert len(book["scores"]) == len(SCORES)
    for path in sorted((ROOT / "pack/MUSIK").glob("*.MID")):
        name = path.stem.lower().rstrip("'")
        row = book["scores"][name]
        assert row["midi"] == hashlib.sha256(path.read_bytes()).hexdigest(), (path, "the jukebox plays another score")
        for sound, sizes in book["sizes"].items():
            assert len(sizes[name]) == math.ceil(row["seconds"] / book["step"]), (sound, name)


def check_night_catalogue() -> None:
    """Require a night picture that covers its day picture, and strips that hold whole frames."""
    shop = ROOT / "browser/shop"
    scenes = json.loads((shop / "night.js").read_text().partition("export default ")[2].rstrip().removesuffix(";"))
    buildings = re.search(r"^  buildings: (.*),$", (shop / "stock.js").read_text(), re.MULTILINE)
    assert buildings and list(scenes) == [str(row["id"]) for row in json.loads(buildings[1])]
    expected = set()
    for kind, scene in scenes.items():
        expected.update(f"{kind}{part}.webp" for part in ("", "-s", "-night", "-night-s", "@1x", "@2x"))
        for small in ("", "-s"):
            with Image.open(shop / f"buildings/{kind}{small}.webp") as day, Image.open(shop / f"buildings/{kind}-night{small}.webp") as night:
                assert day.size == night.size and (small or list(day.size) == scene["size"]), (kind, small)
                outlines = [image.convert("RGBA").getchannel("A").point(lambda a: 255 if a >= 128 else 0) for image in (day, night)]
                boxes = [outline.getbbox() for outline in outlines]
                assert boxes[0] and boxes[1] and all(abs(a - b) <= 1 for a, b in zip(*boxes)), ("night picture beside its building", kind, small, boxes)
                # Palm fronds differ by a pixel at their edges.
                beyond = sum(ImageChops.subtract(one, other.filter(ImageFilter.MaxFilter(3))).histogram()[255] for one, other in (outlines, outlines[::-1]))
                assert beyond <= day.width * day.height * .0005, ("night picture of another building", kind, small, beyond)
        for time in {"day", "night"} & set(scene):
            left, top, width, height = scene[time]["box"]
            assert left >= 0 and top >= 0 and left + width <= 101 and top + height <= 101, ("moving part off its building", kind)
            for name in (f"{kind}-live.webp",) if time == "day" else (f"{kind}-live-night.webp", f"{kind}-live-night-s.webp"):
                expected.add(name)
                with Image.open(shop / "buildings" / name) as strip:
                    assert not strip.height % scene[time]["frames"], ("cut through a frame", name)
    assert {path.name for path in (shop / "buildings").iterdir()} == expected


class PageTexts(HTMLParser):
    """The texts and labels of the asset browser's page, as browser/language.js looks them up."""

    def __init__(self) -> None:
        super().__init__()
        self.open: list[tuple[str, dict[str, str | None]]] = []
        self.texts: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        row = dict(attrs)
        if row.get("translate") != "no":
            self.texts.update(text for name in ("alt", "aria-label", "placeholder") if (text := row.get(name)))
        if tag not in {"img", "input", "link", "meta", "br", "hr", "source"}:
            self.open.append((tag, row))

    def handle_endtag(self, tag: str) -> None:
        if any(name == tag for name, _ in self.open):
            while self.open.pop()[0] != tag:
                pass

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text and not any(tag in {"script", "style", "noscript"} or row.get("translate") == "no" for tag, row in self.open):
            self.texts.add(self.open[-1][1].get("data-say") or text)


def check_browser_language(rows: list[dict[str, Any]]) -> None:
    """Require German for every text of the asset browser, and no German that nothing shows."""
    browser = ROOT / "browser"
    words = json.loads((browser / "german.js").read_text().removeprefix("export default ").rstrip().removesuffix(";"))
    scripts = {path.name: path.read_text() for path in browser.glob("*.js") if path.name != "german.js"}
    literal = r'"(?:[^"\\\n]|\\.)*"'
    page = PageTexts()
    page.feed((browser / "index.html").read_text())
    texts = {text for text in page.texts if text != "Holiday Island" and re.search("[a-z]{2}", text)}
    for script in scripts.values():
        texts.update(json.loads(text) for text in re.findall(rf"\bsay\(\s*({literal})", script))
        texts.update(json.loads(text) for pair in re.findall(rf"\bsay\([^\"\n]*\? ({literal}) : ({literal})", script) for text in pair)
    # The names on the shelves. A soundfont keeps its own name.
    before, _, rest = scripts["shelves.js"].partition("export const sounds = [")
    sounds, _, after = rest.partition("];")
    shelves = before + re.sub(rf"\bname: {literal}", "", sounds) + after
    names = {json.loads(text) for text in re.findall(literal, shelves)}
    texts.update(name for name in names if re.search("[A-Z].*[a-z]{2}", name) and not name.endswith(".avi"))
    texts.update(re.findall(r"^\s+([A-Z]\w+): [{\[]", shelves, re.MULTILINE))
    stock = (browser / "shop/stock.js").read_text()
    texts.update(json.loads(text) for text in re.findall(rf'"(?:dept|title|goal)": ({literal})', stock))
    texts.update(label for row in rows for label in row.get("renderSheets", ()))
    assert not texts - set(words), ("No German in browser/german.js", sorted(texts - set(words)))
    unused = {text for text in set(words) - texts if not any(json.dumps(text, ensure_ascii=False) in script for script in scripts.values())}
    assert not unused, ("Unused in browser/german.js", sorted(unused))
    for text, translation in words.items():
        assert sorted(re.findall(r"\{\w+\}", text)) == sorted(re.findall(r"\{\w+\}", translation)), (text, translation)


def main() -> None:
    rows = json.loads((ROOT / "catalog.json").read_text())
    german = json.loads((ROOT / "inventory.json").read_text())
    english = json.loads((ROOT / "english-inventory.json").read_text())
    assert len(rows) == len(german) + len(english)
    assert {row["path"] for row in rows if row["edition"] != "English"} == {row["path"] for row in german}
    assert {row["path"] for row in rows if row["edition"] == "English"} == {row["path"] for row in english}
    assert all("file" in row and row["status"] != "missing" for row in rows), "Incomplete catalog"
    assert all(row.get("source") for row in rows if row["kind"] == "bmp"), "Bitmap master missing"
    check_catalog_artwork(rows)
    check_original_tables()
    check_building_news(rows)
    check_splash_title()
    check_sleeves()
    check_jukebox()
    check_night_catalogue()
    check_browser_language(rows)
    for name, limit in (
        ("leisure-facilities", 32), ("landscape-features", 32), ("resort-buildings", 32),
        ("island-lodgings", 32), ("island-enterprises", 32),
        ("menu-renders", 180),  # Dark recesses raise the baseline in the menu scenes.
    ):
        check_render_dark_patches(ROOT / "art" / f"{name}.webp", limit)
    check_venue_shows()
    check_terrain_master()
    rgb_files = {ROOT / row["truecolor"] for row in rows if "truecolor" in row}
    assert rgb_files == set((ROOT / "hd").rglob("*.png")), "HD catalog mismatch"
    for name in (*sorted(TERRAIN_ATLASES), "GFXHAUS1", "GFXPALM2", "BUTTOFF"):
        assert ROOT / "hd/GRAFIK" / f"{name}.png" in rgb_files, name
    check_map_sidecars(rows)
    check_map_plants()
    files = {row["file"] for row in rows}
    assert len(files) == len(rows), "Multiple catalog rows use the same replacement"
    paths = {path.relative_to(ROOT).as_posix()
             for folder in ("pack", "english-overlay")
             for path in (ROOT / folder).rglob("*") if path.is_file()}
    assert paths == files, sorted(paths ^ files)
    installed = {path.split("/", 1)[1] for path in paths}
    assert len(installed) == len({path.casefold() for path in installed}), "Case collision in English installation"
    dimensions = {(item.get("edition") == "English",item["path"]):item.get("size")
                  for item in german + english}
    dialogue = {}
    for plan in sorted((ROOT / "speech").glob("*.json")):
        for clip in json.loads(plan.read_text()):
            assert clip["path"] not in dialogue and clip["text"].strip(), clip
            assert Path(clip["path"]).parent.name[-1] == str(clip["voice"]), clip
            dialogue[clip["path"]] = clip["text"]
    speech_rows = [row for row in rows if row["path"].startswith(("SPRACHE","SPRADEU"))]
    assert {row["path"] for row in speech_rows} == set(dialogue)
    speech_by_path = {row["path"]: row for row in speech_rows}
    for path, row in speech_by_path.items():
        master = SPEECH_ALIASES.get(path, path)
        assert row["source"] == (Path("speech") / master).with_suffix(".flac").as_posix(), path
        assert dialogue[path] == dialogue[master], path
        assert row["sha256"] == speech_by_path[master]["sha256"], path
    media = []
    cinema_artwork: set[str] = set()
    effect_digests: dict[str, dict[str, bytes]] = {"SOUND": {}, "SOUNDLO": {}}
    for row in rows:
        for key in ("preview","poster","design"):
            if key in row:
                assert (ROOT / row[key]).stat().st_size > 0, row
        path = ROOT / row["file"]
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["sha256"], path
        match row["kind"]:
            case "bmp" | "ico":
                with Image.open(path) as image:
                    image.load()
                    assert image.format == row["kind"].upper(), path
                    if row["kind"] == "ico":
                        assert isinstance(image, IcoImagePlugin.IcoImageFile), path
                        assert image.size == (32, 32), path
                        for size in (16, 32):
                            frame = image.ico.getimage((size, size))
                            assert frame.convert("RGBA").getchannel("A").getextrema() == (255, 255), path
                    if row["kind"] == "bmp":
                        assert image.mode == "P", path
                        if "truecolor" in row:
                            with Image.open(ROOT / row["truecolor"]) as rgb:
                                assert rgb.mode == "RGB" and rgb.size == image.size, path
                                if path.stem.upper() == "SECOND":
                                    assert rgb.getextrema() == ((255, 255),) * 3, path
                                elif path.stem.upper() != "AUKTION2":
                                    assert rgb.getcolors(256) is None, path
                        expected = dimensions[(row["edition"] == "English",row["path"])]
                        if path.stem.upper() == "GFXHAUS5":
                            assert expected is not None
                            expected = [expected[0], AIRFIELD_ATLAS_HEIGHT]
                        elif path.stem.upper() == "GFXHAUS6":
                            assert expected is not None
                            expected = [expected[0], LANDSCAPE_ATLAS_HEIGHT]
                        elif path.stem.upper() == "GFXHAUS1":
                            _, size = district_atlas(ROOT / "art")
                            expected = list(size)
                        elif path.stem.upper() == "GFXHAUS9":
                            assert expected is not None
                            expected = [expected[0], DETAIL_ATLAS_HEIGHT]
                        elif path.stem.upper() == "GRANIM2":
                            assert expected is not None
                            expected = [expected[0], SECONDARY_ATLAS_HEIGHT]
                        elif path.stem.upper() == "GROUNDAN":
                            assert expected is not None
                            expected = [expected[0], ACTIVITY_ATLAS_HEIGHT]
                        elif path.stem.upper() == "AUTO":
                            assert expected is not None
                            expected = [expected[0], FIELD_ATLAS_HEIGHT]
                        assert list(image.size) == expected, path
                        if path.stem.upper() in {"AUKTION1", "AUKTION2", "SABOWIN2", "SECOND"}:
                            with Image.open(ROOT / row["truecolor"]) as rgb:
                                check_legacy_pixels(path.stem.upper(), rgb)
                            check_legacy_pixels(path.stem.upper(), image.convert("RGB"))
                        if path.stem.upper() in SPLASH_TITLES:
                            painted = painting(path.stem.upper(), image.size, ROOT / "art")
                            assert painted is not None, path
                            native, source = painted
                            assert row["source"] == source.relative_to(ROOT).as_posix(), path
                            with Image.open(ROOT / row["truecolor"]) as rgb:
                                assert rgb.tobytes() == native.tobytes(), path
                            indexed = native.quantize(palette=native.quantize(256), dither=Image.Dither.FLOYDSTEINBERG)
                            assert image.convert("RGB").tobytes() == indexed.convert("RGB").tobytes(), path
                        if path.stem.upper() in {"STRAKN2", "STRAKN2P"}:
                            pressed = path.stem.upper() == "STRAKN2P"
                            button = image.convert("L")
                            padding = button.getpixel((15, 15))
                            assert button.crop((13, 0, 16, 16)).getextrema() == (padding, padding), path
                            assert button.crop((0, 13, 13, 16)).getextrema() == (padding, padding), path
                            tick, well = button.getpixel((5, 8)), button.getpixel((7, 4))
                            assert isinstance(tick, int) and isinstance(well, int)
                            assert tick > 200 and (well < 95 if pressed else well > 190), path
                        if path.stem.upper() in {"HIGHSCOR", "HIGHSCO2"}:
                            with Image.open(ROOT / row["truecolor"]) as full:
                                for y in (48, 64, 80):
                                    face = (34, y+5, 44, y+14)
                                    error = ImageChops.difference(image.crop(face).convert("RGB"), full.crop(face))
                                    assert max(ImageStat.Stat(error).mean) < 12, (path, y)
                        if path.stem.upper() in NEWS_ART:
                            with Image.open(ROOT / row["source"]) as master:
                                assert master.size == (image.width * NEWS_SCALE, image.height * NEWS_SCALE)
                        if path.stem.upper() in (
                            FINANCE_ART | SABOTAGE_ART | CONTROL_PANELS | INFO_BOX_ART
                            | TOOLBAR_STRIPS | OVERVIEW_ART.keys() | {"CREDITS"}
                            | STANDARD_CONTROL_ART | CONSTRUCTION_CONTROLS | MENU_ICON_PANELS | {"PAUSE1"}
                        ):
                            scale = FINANCE_SCALE if path.stem.upper() in FINANCE_ART else PANEL_SCALE
                            with Image.open(ROOT / row["source"]) as master:
                                assert master.size == tuple(side * scale for side in image.size), path
                        if path.stem.upper() in ILLUSTRATED_PANELS:
                            name = path.stem.upper()
                            if name in LANDMARK_PANELS:
                                panel, triptych = landmark_panel(name, ROOT / "art")
                                assert row["source"] == f"art/illustration-{name.lower()}.webp", path
                                assert row["detailSource"] == triptych.relative_to(ROOT).as_posix(), path
                                with Image.open(ROOT / row["source"]) as master:
                                    assert master.size == panel.size and master.tobytes() == panel.tobytes(), path
                                native = fit_panel(panel, image.size)
                            else:
                                painted = painting(name, image.size, ROOT / "art")
                                assert painted is not None, path
                                native, source = painted
                                assert row["source"] == source.relative_to(ROOT).as_posix(), path
                            expected_bitmap = native.quantize(colors=256, kmeans=2).convert("RGB")
                            assert image.convert("RGB").tobytes() == expected_bitmap.tobytes(), path
                            if image.size == (128, 125):
                                edge = native.crop((124, 0, 125, 125))
                                assert native.crop((125, 0, 128, 125)).tobytes() == edge.resize((3, 125)).tobytes(), path
                        if path.stem.upper() in SCROLL_ART | SETTINGS_ART | START_BACKDROPS | {"BUTTON", "BUTTOFF"}:
                            name = path.stem.upper()
                            if name in START_BACKDROPS:
                                scale = 4
                            elif name in SCROLL_ART:
                                scale = SCROLL_SCALE
                            else:
                                scale = SETTINGS_SCALE if name in SETTINGS_ART else PANEL_SCALE
                            with Image.open(ROOT / row["source"]) as master:
                                assert master.size == (image.width * scale, image.height * scale)
                                scaled = master.resize(image.size, Image.Resampling.LANCZOS).quantize(colors=256)
                                assert scaled.convert("RGB").tobytes() == image.convert("RGB").tobytes(), path
                        if path.stem.upper() in {"AUTO", "GROUNDAN", "GRANIM2"}:
                            with Image.open(ROOT / row["comparisonPreview"]) as comparison:
                                expected_comparison = actor_preview(path.stem.upper(), image)
                                assert comparison.size == expected_comparison.size, path
                                assert comparison.tobytes() == expected_comparison.tobytes(), path
                        if path.stem.upper() in BUILDING_PREVIEW_KINDS.keys() | TERRAIN_ATLASES | {"GFXPALM2"}:
                            with Image.open(ROOT / row["truecolor"]) as rgb:
                                for key, atlas in (("comparisonPreview", image), ("comparisonTruecolor", rgb)):
                                    with Image.open(ROOT / row[key]) as comparison:
                                        if path.stem.upper() in TERRAIN_ATLASES:
                                            expected_preview = terrain_preview(atlas)
                                        elif path.stem.upper() == "GFXPALM2":
                                            expected_preview = palm_preview(atlas)
                                        else:
                                            expected_preview = building_preview(path.stem.upper(), atlas)
                                        assert comparison.mode == "RGBA" and comparison.size == expected_preview.size, (path, key)
                                        assert comparison.tobytes() == expected_preview.tobytes(), (path, key)
                        if "source" in row:
                            with Image.open(ROOT / row["preview"]) as preview:
                                assert image.convert("RGB").tobytes() == preview.convert("RGB").tobytes(), path
                        if path.stem.upper() in BACKGROUNDS:
                            with Image.open(ROOT / row["source"]) as master:
                                assert master.size == (image.width * BACKGROUND_SCALE, image.height * BACKGROUND_SCALE)
                                game_size = master.resize(image.size, Image.Resampling.LANCZOS)
                                expected = game_size.quantize(palette=game_size.quantize(), dither=Image.Dither.FLOYDSTEINBERG)
                                assert expected.convert("RGB").tobytes() == image.convert("RGB").tobytes(), path
            case "score":
                assert raw == bytes(10 * 7 * (3 * 21 + 4)), path
            case "wav":
                assert len(raw) % 2 == 0 and int.from_bytes(raw[4:8], "little") == len(raw) - 8, path
                with wave.open(str(path)) as audio:
                    assert audio.getnchannels() == audio.getsampwidth() == 1
                    assert audio.getnframes() > 0
                    assert audio.getframerate() == (11025 if path.parent.name == "SOUNDLO" else 22050), path
                    if row["path"] in dialogue:
                        assert .5 <= audio.getnframes()/audio.getframerate() <= 20, path
                        frames = audio.readframes(audio.getnframes())
                        low, high = min(frames), max(frames)
                        assert max(128 - low, high - 128) <= 94, path
                        assert high - low >= 35, path
                        assert any(abs(sample - 128) > 3 for sample in frames[:audio.getframerate() // 5 + 1]), path
                    else:
                        name = path.stem.lower()
                        assert name in EFFECT_SECONDS and path.parent.name in effect_digests, path
                        duration = EFFECT_SECONDS[name]
                        assert abs(audio.getnframes() - duration * audio.getframerate()) <= 1, path
                        assert row["source"] == f"art/{name}.flac", path
                        if audio.getframerate() == 22050:
                            check_effect_master(ROOT / row["source"], duration)
                        frames = audio.readframes(audio.getnframes())
                        assert len(frames) == audio.getnframes(), path
                        low, high = min(frames), max(frames)
                        assert high - low >= 35, path
                        peak = max(128 - low, high - 128)
                        assert peak <= round(128 * 10 ** (-5 / 20)), (path, "peak", peak)
                        rms = (sum((sample - 128) ** 2 for sample in frames) / len(frames)) ** .5
                        assert 128 * 10 ** (-33 / 20) <= rms <= 128 * 10 ** (-19 / 20), (path, "RMS", rms)
                        assert max(abs(frames[0] - 128), abs(frames[-1] - 128)) <= 4, (path, "edges")
                        if name == "hammer":
                            lead_in = 40 * audio.getframerate() // 1000
                            assert frames[:lead_in] == b"\x80" * lead_in, (path, "leading silence")
                        digests = effect_digests[path.parent.name]
                        digest = hashlib.sha256(frames).digest()
                        assert name not in digests and digest not in digests.values(), (path, "duplicate effect")
                        digests[name] = digest
            case "mid":
                name = path.stem.lower()
                song = music_score(name)
                assert raw == song.midi(), path
                check_midi_tracks(path, raw)
                check_shared_channels(song)
                master, preview = ROOT / row["source"], ROOT / row["preview"]
                assert master.suffix == ".flac" and preview.suffix == ".ogg", path
                assert abs(song.seconds - MUSIC_SECONDS[name]) < 2, path
                assert music_source(master) == hashlib.sha256(raw).hexdigest(), (master, "recorded from another score")
                check_music_audio(master, preview, song.seconds)
                media.extend((master, preview))
            case "avi":
                assert raw[:4] == b"RIFF" and raw[8:12] == b"AVI ", path
                en = row["edition"] == "English"
                size = dimensions[(en, row["path"])]
                assert size is not None, path
                check_film_video(path, ROOT / row["preview"], size, english=en)
                name = path.stem.lower()
                assert row["frameRate"] == film_frame_rate(name, path.parent.name), path
                artwork_paths = []
                if name in {"sunflow", "titel"}:
                    shots = artwork_timeline(name, english=en)
                    assert row["introShots"] == [list(shot) for shot in shots], path
                    assert row["source"] == f"art/{shots[0][1]}.webp", path
                    artwork_paths.extend(artwork for _, artwork in shots)
                elif name in INSERTS:
                    assert row["insert"] == list(INSERTS[name]), path
                    artwork_paths.append(f"cinema/{name}")
                for artwork in artwork_paths:
                    if artwork not in cinema_artwork:
                        media.append(check_cinema_master(artwork))
                        cinema_artwork.add(artwork)
                media.extend((path, ROOT / row["preview"]))
            case "map" | "his":
                version = b"\x051.100" if row["edition"] == "English" else b"\x051.000"
                assert raw[:6] == version, path
                scenario = SCENARIO_IDS[path.stem.upper()] if row["kind"] == "his" else 0
                assert raw[SCENARIO_OFFSET] == scenario, path
                # SCHLUSS.WriteRegionState writes four counted lists after the four scenario bytes.
                windows = SCENARIO_OFFSET + 4
                for node_size in (868, 44, 27, 13):
                    count, = struct.unpack_from("<H", raw, windows)
                    windows += 2 + count * node_size
                # The 664-byte economy block precedes the 10-byte window records, which omit index 2.
                windows += 664
                assert raw[windows + 2 * 10 + 8] == 0, path  # Leave dialog hidden.
                assert raw[windows + 12 * 10 + 8:windows + 13 * 10] == bytes((1, 1)), path  # Main visible and enabled.
                river_rows = (path.parents[1] / "DATA" / "DARSTELL.DAT").read_bytes().splitlines()[6:10]
                river_rotations = bytes(int(cell) for line in river_rows for cell in line.split())
                assert len(river_rotations) == 160 and raw.count(river_rotations) == 1, path
                n = 251
                terrain_start = 4423
                cells = n * n
                heights = raw[terrain_start:terrain_start + cells]
                slopes = raw[terrain_start + 3 * cells:terrain_start + 4 * cells]
                assert len(heights) == len(slopes) == cells and len(raw) > 750_000, path
                assert max(slopes) < SLOPES, path
                assert max(heights) <= 35, path
                for x in range(1, n - 1):
                    for y in range(1, n - 1):
                        tile = x * n + y
                        height = heights[tile]
                        corners = (heights[tile - 1], heights[tile - n - 1], heights[tile - n])
                        assert tuple(corner - height for corner in corners) == SAVED_SLOPE_DELTAS[slopes[tile]], (path, x, y)
                expected, _ = native_heights(ROOT / row["design"])
                samples = (2 * x * n + 2 * y for x in range(126) for y in range(126))
                assert sum(abs(heights[i] - expected[i]) > 1 for i in samples) < 126**2 // 200, path
                bounds = accounting(RULES["ABRECHNE"])
                assert raw.count(bounds) == raw.count(AI_RULES) == 1, path
                anchor = raw.index(bounds)
                # The save repeats MODATYP without the cost of laying roads; its loan terms are doubled.
                rules = [int(row) for row in RULES["MODATYP"][3:38:2]]
                terms = struct.unpack_from("<2B15i", raw, anchor + TERMS[0])
                assert terms == (*rules[:5], 2 * rules[5], rules[6], 2 * rules[7], *rules[8:13], *rules[14:]), path
                # BAUMENU.WriteBuildMenuState stores all choices and both sets of counts.
                counts = raw[anchor + MENU[0]:anchor + MENU[0] + 12]
                assert raw[anchor + sum(MENU) - 24:anchor + sum(MENU)] == struct.pack("<12h", *counts), path
                modes = [[int(value) for value in row.split()[:4]] for index, row in enumerate(RULES["BAUMENU"]) if index % 21]
                choices = [list(row) for row in struct.iter_unpack("<4h", raw[anchor + MENU[0] + 12:anchor + MENU[0] + 1932])]
                assert all((choice[0] >= 0) == (index % 20 < counts[index // 20]) for index, choice in enumerate(choices)), path
                offered = {kind for _, kind in saved_choices(raw)}
                if scenario in {1, 4, 6, 8, 11, 12, 13}:
                    # These challenges open every building.
                    assert set(BUILDING_NEWS_KINDS) <= offered, path
                    # The original Challenge leaves out the Statue of Liberty.
                    assert set(AUCTION_LANDMARKS) - offered <= ({35} if scenario == 13 else set()), path
                else:
                    assert choices == modes, path
                funds = event_rows(raw, anchor) + FUNDS[0]
                loans = struct.unpack_from("<8i", raw, funds + 32)
                assert loans[1] == terms[7], path
                charges = struct.unpack_from("<8i", raw, funds + 64)
                assert charges[1:] == tuple(max(0, loan * 6 // 1200 - 1) for loan in loans[1:]), path
                starting_rivals = {1: 1, 2: 3}
                if scenario in starting_rivals or scenario == 6:
                    start = terrain_start
                    structures = raw[start + 2 * cells:start + 3 * cells]
                    variants = raw[start + 4 * cells:start + 5 * cells]
                    owners = raw[start + 5 * cells:start + 6 * cells]
                    starts = Counter((owner, kind) for owner, kind, variant in
                                     zip(owners, structures, variants, strict=True)
                                     if 1 <= owner <= 8 and (variant == 0 or kind == DUNE_CAMPSITE))
                    expected_owners = (1,) if scenario == 6 else range(2, starting_rivals[scenario] + 2)
                    lodging = DUNE_CAMPSITE if scenario == 6 else 53
                    assert {owner for owner, kind in starts if kind == lodging} == set(expected_owners), path
                    for owner in expected_owners:
                        assert starts[owner, lodging] >= (8 if scenario == 6 else 5), (path, owner)
                        assert sum(starts[owner, kind] for kind in AIRFIELD_SPRITES) >= 1, (path, owner)
                        if scenario == 5:
                            assert starts[owner, SURF_RENTAL] >= 1, (path, owner)
                    if scenario == 6:
                        assert starts[1, 80] >= 1, path
                if scenario in (8, 13):
                    first_region = 4423 + 9*n*n + 126*126
                    region_grid = raw[first_region:first_region + 2*126*n]
                    regions = Counter(region for (region,) in struct.iter_unpack("<H", region_grid)
                                      if region not in (0, 65535))
                    assert sum(count >= 42 for count in regions.values()) == (2 if scenario == 8 else 3), path
            case "dat" | "txt":
                if path.stem.upper() == "HAUSPOS":
                    lines = raw.splitlines()
                    assert len(lines) == 673 and all(len(line) == 60 for line in lines), path
                    footprints = (path.parent / "HAUSNR.DAT").read_text().splitlines()
                    sprites_by_bank: dict[int, set[bytes]] = {bank: set() for bank in BUILDING_ATLAS_BANKS}
                    for footprint in footprints:
                        _, _, first, _, _, _, count, bank = (
                            int(footprint[i:i+5]) for i in range(0, 40, 5)
                        )
                        sprites_by_bank[bank].update(lines[first:first+count])
                    for kind, count in ((11, 4), (12, 10), (13, 2), (14, 2), (31, 3), (52, 6), (53, 4), *((kind, 2) for kind in HARBOR_KINDS)):
                        first = int(footprints[kind][10:15])
                        assert len(set(lines[first:first+count])) == count, (path, kind)
                    check_building_renders()
                    check_district_sprites(footprints, lines)
                    check_resort_masks(footprints, lines)
                    bike_kind = footprints[BIKE_HIRE]
                    assert int(bike_kind[35:40]) == 4
                    bike_frame = lines[int(bike_kind[10:15])]
                    height, width, _, _, mx, my, lift, shift, *_ = (
                        int(bike_frame[i:i+5]) for i in range(0, 60, 5)
                    )
                    assert (height, width, lift, shift) == (BIKE_HIRE_HEIGHT, 64, BIKE_HIRE_LIFT, 0)
                    with Image.open(ROOT / "pack/GRAFIK/GFXHAUS5.BMP") as atlas:
                        mask = atlas.crop((mx, my, mx+width, my+height)).convert("L")
                        extent = ImageChops.invert(mask).getbbox()
                        assert extent and extent[0] == 0 and extent[2:] == (62, height), extent
                    with Image.open(ROOT / "art/sports-facilities.webp") as master:
                        assert master.size == (3072, 1920) and master.mode == "RGBA"
                        alpha = master.getchannel("A")
                        for top in (0, 48*8, 128*8):
                            assert not alpha.crop((0, top, master.width, top+1)).getbbox(), "Clipped facility"
                    surface_frames: set[tuple[int, bytes]] = set()
                    interior_frames = set()
                    expected_count = 0
                    for expected_bank, kinds in ((4, AIRFIELD_SPRITES), (2, SPORTS_SLOTS | PARK_SLOTS)):
                        for kind in kinds:
                            _, _, first, columns, height, _, count, bank = (
                                int(footprints[kind][i:i+5]) for i in range(0, 40, 5)
                            )
                            assert bank == expected_bank and columns*height == count
                            frames = lines[first:first+count]
                            assert all(int(line[:5]) == SURFACE_TILE_HEIGHT and
                                       int(line[30:35]) == SURFACE_LIFT for line in frames)
                            surface_frames.update((bank, line) for line in frames)
                            interior_frames.update((bank, frames[r*columns+c])
                                                   for r in range(1, height-1) for c in range(1, columns-1))
                            expected_count += count
                    assert len(surface_frames) == expected_count
                    commercial_frames: set[bytes] = set()
                    for kind in DINING_SLOTS | SHOP_SLOTS:
                        first = int(footprints[kind][10:15])
                        count = int(footprints[kind][30:35])
                        bank = int(footprints[kind][35:40])
                        expected_frames = 4 if kind in (*DINING_TERRACES, 63) else 2 if kind in (21, 59) else 1
                        assert bank == 1 and count == expected_frames
                        commercial_frames.update(lines[first:first+count])
                    assert len(commercial_frames) == 24
                    leisure_frames: set[bytes] = set()
                    landmark_frames: set[bytes] = set()
                    with (
                        Image.open(ROOT / "art/leisure-facilities.webp") as venues,
                        Image.open(ROOT / "art/landmark-renders.webp") as landmarks,
                        Image.open(ROOT / "pack/GRAFIK/GFXHAUS9.BMP") as atlas,
                        Image.open(ROOT / "hd2/GRAFIK/GFXHAUS9.png") as hd,
                    ):
                        for kind, strips in LEISURE_STRIPS.items():
                            row = footprints[kind]
                            first = int(row[10:15])
                            columns = int(row[15:20])
                            count = int(row[30:35])
                            assert int(row[35:40]) == 9 and count == len(strips), (path, kind)
                            frames = lines[first:first+count]
                            positions = [tuple(int(value) for value in frame.split()) for frame in frames]
                            for position, strip in zip(positions, strips, strict=True):
                                assert position[0] == strip.height and position[6:8] == (strip.lift, 0), (path, kind)
                            leisure_frames.update(frames)
                            for scale, image in ((1, atlas), (2, hd)):
                                model = leisure_model(venues, kind, scale)
                                extent = model.getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
                                assert extent and extent[2] - extent[0] >= (64 * columns - 4) * scale, (kind, scale)
                                assert extent[3] == model.height, (kind, scale)
                                check_stripped_building(image, model, columns, positions, scale,
                                                        -LEISURE_TOP_EDGES[kind], kind)

                        for kind, count in LANDMARK_FRAMES.items():
                            row = footprints[kind]
                            first = int(row[10:15])
                            columns = int(row[15:20])
                            assert int(row[30:35]) == count and int(row[35:40]) == 9, (path, kind)
                            frames = lines[first:first+count]
                            positions = [tuple(int(frame[i:i+5]) for i in range(0,60,5)) for frame in frames]
                            for position, strip in zip(positions, landmark_strips(kind), strict=True):
                                assert position[0] == strip.height and position[6:8] == (strip.lift, 0), (path, kind)
                            landmark_frames.update(frames)
                            cell = landmark_cell(landmarks, kind)
                            for scale, image in ((1, atlas), (2, hd)):
                                model = landmark_sprite(cell, kind, scale)
                                check_stripped_building(image, model, columns, positions, scale,
                                                        LANDMARK_ORIGIN - 16 * columns, kind)
                                filename = f"{kind}.png" if scale == 1 else f"{kind}@2x.png"
                                with Image.open(ROOT / "browser/previews/landmarks" / filename) as preview:
                                    assert preview.size == model.size and preview.mode == "RGBA", (kind, scale)
                                    alpha = model.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
                                    assert preview.getchannel("A").tobytes() == alpha.tobytes(), (kind, scale)
                                    assembled = assemble_building(image, columns, positions, scale=scale)
                                    assert preview.crop(alpha.getbbox()).tobytes() == assembled.tobytes(), (kind, scale)
                                    if scale == 1:
                                        assert assembled.size == LANDMARK_BOUNDS[kind], (kind, assembled.size)

                    assert len(leisure_frames) == 19
                    assert len(landmark_frames) == sum(LANDMARK_FRAMES.values()), path
                    with Image.open(ROOT / "art/building-details.webp") as master:
                        cell_width, cell_height = LANDMARK_WIDTH * LANDMARK_SCALE, LANDMARK_HEIGHT * LANDMARK_SCALE
                        left = (master.width - 3 * cell_width) // 2
                        top = master.height - 3 * cell_height
                        for i in range(len(LANDMARK_FRAMES)):
                            x, y = left + i % 3 * cell_width, top + i // 3 * cell_height
                            bounds = master.crop((x, y, x + cell_width, y + cell_height)).getchannel("A").getbbox()
                            assert bounds is not None, i
                            x0, y0, x1, y1 = bounds
                            assert 0 < x0 < x1 < cell_width and 0 < y0 < y1 < cell_height, (i, bounds)
                    landscape_frames: set[bytes] = set()
                    for kind in LANDSCAPE_CUTOUTS:
                        first = int(footprints[kind][10:15])
                        count = int(footprints[kind][30:35])
                        bank = int(footprints[kind][35:40])
                        assert bank == 2 and count == (4 if kind in LANDSCAPE_SQUARES else 1)
                        landscape_frames.update(lines[first:first+count])
                    assert len(landscape_frames) == 10
                    for bank, sheet in BUILDING_ATLAS_BANKS.items():
                        with Image.open(ROOT / "pack" / "GRAFIK" / (sheet+".BMP")) as image:
                            for line in sprites_by_bank[bank]:
                                height,width,x,y,mx,my,_,_,_,roof,ground,_ = (int(line[i:i+5]) for i in range(0,60,5))
                                assert roof == 0 and ground == 1, path
                                assert mx == x+width and y == my
                                assert 0 <= x and 0 <= y and mx+width <= image.width and y+height <= image.height
                                mask = image.crop((mx,my,mx+width,my+height)).convert("RGB")
                                colors = {color for _, color in (mask.getcolors() or [])}
                                if bank == 9 and line in landmark_frames:
                                    assert (0, 0, 0) in colors <= {(0, 0, 0), (255, 255, 255)}, (path, bank, x, y)
                                else:
                                    assert colors == {(0, 0, 0), (255, 255, 255)}, (path, bank, x, y)
                                sprite = image.crop((x,y,x+width,y+height)).convert("RGB")
                                black = sprite.convert("L").point(lambda level: 0 if level else 255)
                                assert black.tobytes() == mask.convert("L").tobytes(), (path, bank, x, y)
                                if (bank, line) in surface_frames:
                                    for row in range(width // 2):
                                        # Interior tiles must cover the terrain overlap on all four sides.
                                        inset = abs(2*row + 1 - width // 2) - int((bank, line) in interior_frames)
                                        diamond = mask.crop((inset, SURFACE_LIFT + row,
                                                             width-inset, SURFACE_LIFT + row + 1))
                                        assert diamond.getbbox() is None, (path, x, y, row)
                if path.stem.upper().startswith("EREIGN"):
                    lines = raw.splitlines()
                    assert len(lines) == 41 and all(len(line) == 120 for line in lines), path
                    events = [[int(line[i:i+10]) for i in range(0,120,10)] for line in lines]
                    assert events[9][10] == 5 and events[10][10] == 3, path
                    # A first day beyond the last keeps a building announcement from airing.
                    assert all(0 <= values[6] < 90 and (values[1] <= values[2] or values[10] == 6) for values in events), path
                if path.stem.upper() == "NACHRICH":
                    lines = raw.splitlines()
                    assert len(lines) == 271 and all(line.endswith(b"*") for line in lines[1:]), path
                assert not raw.replace(b"\r\n",b"").count(b"\n"), path

    for bank, digests in effect_digests.items():
        assert digests.keys() == EFFECT_SECONDS.keys(), (bank, sorted(EFFECT_SECONDS.keys() - digests.keys()))

    upgrade = ROOT / "english-overlay" / "UPGRADE"
    for name in ("sonstige.txt", "schluss.txt", "szenario.txt"):
        assert (upgrade / name).read_bytes() == (upgrade.parent / "TEXTE" / name.upper()).read_bytes(), name

    for english_edition in (False, True):
        pack = ROOT / "pack"
        overlay = ROOT / "english-overlay" if english_edition else pack
        voice_prefix = "SPRACHE" if english_edition else "SPRADEU"
        for table_name, folders in (
            ("FILENAME", ("GRAFIK",)),
            ("FILMNAME", ("FILMHI", "FILMLO")),
            ("SOUNNAME", tuple(voice_prefix + str(bank) for bank in range(1, 4))),
        ):
            references = (overlay / "DATA" / (table_name + ".DAT")).read_text().splitlines()
            assert len(references) == 90, table_name
            for folder in folders:
                names = {entry.name.lower() for source in (pack, overlay) for entry in (source / folder).glob("*")}
                assert set(references) - {"kein"} <= names, (overlay, folder, table_name)
            if table_name == "FILENAME":
                assert "kein" not in references
                assert (references[3], references[4], references[27], references[32]) == (
                    "sapiranh.bmp", "hai.bmp", "piranisz.bmp", "sahai.bmp")

    graphics = ROOT / "pack" / "GRAFIK"
    with Image.open(graphics / "UEBERMA2.BMP") as overview:
        rgb = overview.convert("RGB")
        assert set(rgb.crop((0, 0, 48, 38)).get_flattened_data()) == {(45, 100, 117)}
        assert len({rgb.getpixel((x, 36)) for x in range(48, 62, 2)}) == 6
    with Image.open(graphics / "UERECHT.BMP") as outline:
        for mask_at, color_at, (width, height), _ in VIEWPORT_OUTLINES:
            x, y = mask_at
            u, v = color_at
            mask = outline.convert("RGB").crop((x, y, x + width, y + height))
            fill = outline.convert("RGB").crop((u, v, u + width, v + height))
            assert set(mask.get_flattened_data()) == {(0, 0, 0), (255, 255, 255)}
            assert all((color == (0, 0, 0)) == (pixel == (255, 255, 255)) for pixel, color in
                       zip(mask.get_flattened_data(), fill.get_flattened_data(), strict=True))

    with (Image.open(graphics / "GFXFLUG.BMP") as sheet,
          Image.open(ROOT / "art" / "flight-harbor-atlas.webp") as master):
        assert master.size == (sheet.width * FLIGHT_SCALE, sheet.height * FLIGHT_SCALE)
        occupied: set[tuple[int, int, int, int]] = set()
        for h,w,x,y,mx,my,_,_ in FLIGHT_LAYOUT:
            colors = sheet.crop((x,y,x+w,y+h)).convert("RGB")
            mask = sheet.crop((mx,my,mx+w,my+h)).convert("L")
            assert mask.getextrema() == (0, 255)
            assert len(colors.getcolors(maxcolors=256) or ()) >= 3
            assert all(color == (0,0,0) for color, outside in zip(
                colors.get_flattened_data(), mask.get_flattened_data(), strict=True) if outside)
            if h == 32:
                # All shared ground cells use a 62-pixel diamond, including the four pier views.
                for row in range(h):
                    inset = min(w//2, 2*abs(row-16))
                    line = mask.crop((0,row,w,row+1))
                    assert line.tobytes() == bytes([255])*inset + bytes(w-2*inset) + bytes([255])*inset, (mx,my,row)
                assert not any(pixel == (0,0,0) and not outside for pixel, outside in zip(
                    colors.get_flattened_data(), mask.get_flattened_data(), strict=True)), (x, y)
            occupied.add((x,y,w,h))
        assert len(occupied) == len(FLIGHT_LAYOUT) == 63

    with Image.open(graphics / "AUKTHAND.BMP") as sheet:
        with Image.open(ROOT / "art" / "auction-paddles.webp") as master:
            assert master.size == (sheet.width * PADDLE_SCALE, sheet.height * PADDLE_SCALE)
        width, height = PADDLE_SIZE
        mask = sheet.crop((0, 0, width, height)).convert("RGB")
        assert set(mask.get_flattened_data()) == {(0, 0, 0), (255, 255, 255)}
        for seat in range(1, 9):
            paddle = sheet.crop((seat * width, 0, (seat + 1) * width, height)).convert("RGB")
            assert all(pixel == (0, 0, 0) for pixel, alpha in
                       zip(paddle.get_flattened_data(), mask.get_flattened_data(), strict=True)
                       if alpha == (255, 255, 255)), seat

    check_animation_renders()
    with Image.open(ROOT / "art" / "harbor-fleet.webp") as fleet:
        side = 20 * HARBOR_SCALE
        assert fleet.size == (side * 8, side * 3)
        drawings = set()
        for frame in range(len(HARBOR_FRAMES)):
            row, column = divmod(frame, 8)
            tile = fleet.crop((column * side, row * side, (column + 1) * side, (row + 1) * side))
            bounds = tile.getchannel("A").getbbox()
            assert bounds is not None and min(bounds[:2]) > 0 and max(bounds[2:]) < side, frame
            drawings.add(tile.tobytes())
        assert len(drawings) == len(HARBOR_FRAMES)
        with Image.open(ROOT / "art" / "vehicle-effects.webp") as effects:
            assert effects.size == (side * 8, side * len(VEHICLE_SEQUENCES))
            assert effects.crop((0, 0, side * 8, side * 3)).tobytes() == fleet.tobytes()
            dust = [effects.crop((column * side, 3 * side, (column + 1) * side, 4 * side))
                    for column in range(len(DEMOLITION_FRAMES))]
            assert all(frame.getchannel("A").getbbox() is not None for frame in dust)
            assert len({frame.tobytes() for frame in dust}) == len(DEMOLITION_FRAMES)
            for column in range(len(CRANE_FRAMES)):
                cursor = effects.crop((column * side, 4 * side, (column + 1) * side, 5 * side))
                assert cursor.getchannel("A").getbbox() is not None, column
            aircraft = []
            shadows = []
            for cell in range(len(AIRCRAFT_FRAMES) // 2):
                row, column = divmod(cell, 8)
                left, top = column * side, (5 + row) * side
                plane = effects.crop((left, top, left + side, top + side))
                shadow = effects.crop((left, top + 3 * side, left + side, top + 4 * side))
                assert plane.getchannel("A").tobytes() == shadow.getchannel("A").tobytes(), cell
                assert set(shadow.convert("RGB").get_flattened_data()) == {(71, 81, 73)}, cell
                aircraft.append(plane.tobytes())
                shadows.append(shadow.tobytes())
            assert len(set(aircraft)) == len(set(shadows)) == len(AIRCRAFT_FRAMES) // 2
            vehicles = set()
            for frame in range(len(ROAD_FRAMES)):
                row, column = divmod(frame, 8)
                left, top = column * side, (11 + row) * side
                vehicle = effects.crop((left, top, left + side, top + side))
                bounds = vehicle.getchannel("A").getbbox()
                assert bounds is not None and min(bounds[:2]) > 0 and max(bounds[2:]) < side, frame
                vehicles.add(vehicle.tobytes())
            assert len(vehicles) == len(ROAD_FRAMES)
            helicopters = set()
            for frame in range(len(HELICOPTER_FRAMES)):
                row, column = divmod(frame, 8)
                left, top = column * side, (17 + row) * side
                cell = effects.crop((left, top, left + side, top + side))
                bounds = cell.getchannel("A").getbbox()
                assert bounds is not None and min(bounds[:2]) > 0 and max(bounds[2:]) < side, frame
                if row == 2:
                    source = effects.crop((left, 17 * side, left + side, 18 * side))
                    assert source.getchannel("A").tobytes() == cell.getchannel("A").tobytes(), frame
                    assert set(cell.convert("RGB").get_flattened_data()) == {(71, 81, 73)}, frame
                helicopters.add(cell.tobytes())
            assert len(helicopters) == len(HELICOPTER_FRAMES)
            windsurfers = set()
            for frame in range(len(WINDSURF_FRAMES)):
                row, column = divmod(frame, 8)
                left, top = column * side, (20 + row) * side
                cell = effects.crop((left, top, left + side, top + side))
                bounds = cell.getchannel("A").getbbox()
                assert bounds is not None and min(bounds[:2]) > 0 and max(bounds[2:]) < side, frame
                windsurfers.add(cell.tobytes())
            assert len(windsurfers) == len(WINDSURF_FRAMES)






    graphics = ROOT / "pack" / "GRAFIK"
    assert len(SYMBOLS) == 52
    glyphs = set()
    for name in SYMBOLS:
        glyph = symbol(name)
        sample = glyph.resize((21, 21), Image.Resampling.LANCZOS).tobytes()
        assert sample not in glyphs, name
        glyphs.add(sample)
        bounds = glyph.getbbox()
        assert bounds and min(bounds[:2]) > 0 and max(bounds[2:]) < CELL, (name, bounds)

    with Image.open(graphics / "SPIELER.BMP") as graph:
        swatches = graph.convert("RGB")
        assert swatches.size == (2 * len(PLAYER_GRAPH), 2)
        assert len(set(swatches.get_flattened_data())) == len(PLAYER_GRAPH)
        for index, color in enumerate(PLAYER_GRAPH):
            tile = swatches.crop((2 * index, 0, 2 * index + 2, 2))
            assert tile.tobytes() == Image.new("RGB", (2, 2), color).tobytes(), index

    # Keep both sunbursts at native size when stretching the caption.
    narrow = title_bar((280, 16), 1)
    wide = title_bar((608, 16), 1)
    for offset in (0, -84):
        x = offset % narrow.width
        y = offset % wide.width
        assert narrow.crop((x, 0, x + 84, 16)).tobytes() == wide.crop((y, 0, y + 84, 16)).tobytes()
    # An off-center caption still sits halfway between the sunbursts and halfway down the enamel.
    shifted = title_bar((408, 16), 1, 202.5, 6)
    plain = title_bar((408, 13), 1)
    assert shifted.crop((16, 0, 84, 13)).tobytes() == plain.crop((16, 0, 84, 13)).tobytes()
    assert shifted.crop((321, 0, 389, 13)).tobytes() == plain.crop((324, 0, 392, 13)).tobytes()
    faces = ("silver", "amber", "red", "dark-red", "steel", "gold", "panel", "walnut")
    assert len({control_face((25,25), 1, face).tobytes() for face in faces}) == len(faces)
    for width in (76, 319):
        panel = control_face((width, 40), 1, "panel")
        assert panel.crop((0, 0, 5, 5)).tobytes() == control_face((60, 45), 1, "panel").crop((0, 0, 5, 5)).tobytes()
    with Image.open(graphics / "BUTTON.BMP") as pressed, Image.open(graphics / "BUTTOFF.BMP") as idle:
        active, inactive = pressed.convert("RGB"), idle.convert("RGB")
        active_icons = [active.crop((left, 0, left + 25, 25)).tobytes() for left in LEFTS]
        inactive_icons = [inactive.crop((left, 0, left + 25, 25)).tobytes() for left in LEFTS]
        assert len(set(active_icons)) == len(set(inactive_icons)) == len(LEFTS)
        assert all(a != b for a, b in zip(active_icons, inactive_icons, strict=True))

    with Image.open(ROOT / "art/marquetry.webp") as trim:
        assert trim.size == (8192, 1024)
        alpha = trim.getchannel("A")
        for x in (6144, 7168):
            bounds = alpha.crop((x, 0, x+1024, 1024)).getbbox()
            assert bounds and min(bounds[:2]) > 0 and max(bounds[2:]) < 1024
    with Image.open(ROOT / "art/scroll-rail.webp") as rail:
        assert rail.size == (8192, 320)
    medals = hardware(16)
    assert len({m.tobytes() for m in medals[:3]}) == 3
    assert all(m.getchannel("A").getextrema() == (0, 255) for m in medals[:3])
    assert medals[3].getchannel("A").getextrema() == (255, 255)
    with Image.open(graphics / "FONT.BMP") as font:
        inks = {}
        mask = font.convert("L").crop((0, 0, font.width, 14))
        for band in range(1, 12):
            strip = font.convert("RGB").crop((0, 14 * band, font.width, 14 * (band + 1)))
            assert strip.convert("L").point([255] + [0]*255).tobytes() == mask.tobytes(), band
            colors = {pixel for pixel in strip.get_flattened_data() if isinstance(pixel, tuple) and len(pixel) == 3}
            colors.remove((0, 0, 0))
            assert len(colors) == 1, band
            inks[band] = colors.pop()

    def luminance(rgb: tuple[int, int, int]) -> float:
        linear = [(value / 255 / 12.92 if value <= 10 else ((value / 255 + .055) / 1.055) ** 2.4)
                  for value in rgb]
        return sum(channel * weight for channel, weight in zip(linear, (.2126, .7152, .0722), strict=True))

    # The controls copy only the visible columns of each padded bitmap.
    for name, width in (("DATB1", 78), ("HIGHBU", 100), ("SCHLKN", 90), ("OPTTOP", 70), ("OPTKN", 150),
                        ("DATUP", 28), ("DATDOW", 28), *((f"KOMP{side}", 20) for side in ("NO", "SU", "WE", "OS"))):
        for button in (name, name+"PR"):
            with Image.open(graphics / f"{button}.BMP") as tile:
                edge = [tile.convert("RGB").getpixel((x, 8)) for x in (0, width-1, width-2)]
                assert max(edge[0]) < 110 and max(edge[1]) < 110 < max(edge[2]), (button, edge)

    # UBERMENU restores the rate from a copy of the directory's numeric column.
    with Image.open(graphics / "MENU.BMP") as panel:
        assert len(set(panel.crop((200, 67, 267, 83)).get_flattened_data())) == 1

    # Building lists hold whole rows of 15 pixels below a two-pixel margin.
    for window in ((424, 186), (488, 252)):
        _, top, _, bottom = construction_bounds(*window)[8]
        assert (bottom - top - 2) % 15 == 0, window

    # Ledger rows alternate visibly, and red amounts stay legible on both tints.
    for name, groups in (("GELDBIL", (range(37, 41), range(42, 51), range(79, 81), range(81, 82))),
                         ("GELDFIN", (range(79, 81), range(81, 82)))):
        with Image.open(graphics / f"{name}.BMP") as panel:
            image = panel.convert("RGB")
        for group in groups:
            shades = []
            for index in group:
                _, top, _, bottom = finance_rectangles()[index]
                row = image.getpixel((83, (top + bottom) // 2))
                assert isinstance(row, tuple) and len(row) == 3
                shades.append(luminance(row) + .05)
                assert shades[-1] / (luminance(inks[11]) + .05) >= 3.7, (name, index)
            for above, below in pairwise(shades):
                assert max(above, below) / min(above, below) >= 1.15, (name, group, shades)

    # The prints stay clear of everything the game writes or redraws on the same page.
    totals = [51, 52, *range(79, 82), *range(108, 111)]
    pages = {"GELDFIN": [*range(18, 34), *totals], "GELDBIL": [*range(34, 51), *range(53, 79), *range(82, 108), *totals]}
    for name, indices in pages.items():
        (left, top, right, bottom), _, _ = PRINTS[name]
        for currency_first in (False, True):
            rects = finance_rectangles(currency_first)
            for index in indices:
                x, y, end, low = rects[index]
                assert end < left or x > right or low < top or y > bottom, (name, currency_first, index)

    # Record rows alternate below the medals, and the medal rows and medals differ from each other.
    for path in (graphics / "HIGHSCOR.BMP", ROOT / "english-overlay/UPGRADE/highsco2.bmp"):
        with Image.open(path) as panel:
            image = panel.convert("RGB")
        heading = image.getpixel((200, 38))
        assert isinstance(heading, tuple)
        assert (luminance(heading) + .05) / (luminance(inks[11]) + .05) >= 3, path
        shades = []
        for row in range(10):
            pixel = image.getpixel((200, 55 + 16 * row))
            assert isinstance(pixel, tuple)
            shades.append(luminance(pixel) + .05)
            assert shades[-1] / (luminance(inks[9]) + .05) >= 7, (path, row)
        for above, below in pairwise(shades[3:]):
            assert max(above, below) / min(above, below) >= 1.15, (path, shades)
        discs = [ImageStat.Stat(image.crop((34, 50 + 16 * row, 44, 60 + 16 * row))).mean for row in range(3)]
        for one, other in ((0, 1), (0, 2), (1, 2)):
            assert sum(abs(a - b) for a, b in zip(discs[one], discs[other], strict=True)) > 40, (path, discs)

    left, top, right, bottom = finance_rectangles()[111]
    with Image.open(graphics / "GELDSTAT.BMP") as chart:
        plot = chart.convert("RGB").crop((left, top, right + 1, bottom + 1))
    paper = min(luminance(rgb) for rgb in set(plot.get_flattened_data()) if isinstance(rgb, tuple) and len(rgb) == 3)
    for rgb in set(swatches.get_flattened_data()):
        assert isinstance(rgb, tuple) and len(rgb) == 3
        assert (paper + .05) / (luminance(rgb) + .05) >= 3, rgb

    # The game swaps font strips over the same pixels for selections and negative balances.
    for name, bands, points in (
        ("INFOBOX", (9,), ((20, 8), (20, 19), (100, 120))),
        ("OPTIONEN", (9,), ((125, 32), (100, 74), (55, 217), (310, 235))),
        ("OPTIONEN", (1,), ((150, 10),)),
        ("MENULEI3", (1,), ((320, 8),)),
        ("BAUWIN1", (9,), ((259, 130), (289, 170), (371, 170))),
        ("BAUWIN2", (9,), ((331, 130), (361, 232), (441, 232))),
        ("BAUWIN1", (9, 10), ((15, 54), (15, 69))),
        ("BAUWIN2", (9, 10), ((15, 54), (15, 69))),
        ("START1", (9, 10), ((80, 241),)),
        ("STARTSZE", (9, 10), ((86, 230), (270, 250))),
        ("STARTSZE", (10,), ((270, 261), (270, 290))),
        ("DATLISTE", (9, 10), tuple((48, y) for y in range(7, 108, 15))),
        ("HIGHSCOR", (9, 10), ((40, 245), (224, 265), (424, 245), (40, 285))),
        ("HIGHSCO2", (9, 10), ((32, 236), (158, 253), (294, 270), (450, 236), (32, 287))),
        ("SCHLUSS", (9,), tuple((216, y) for y in (38, 80, 122, 164, 206, 248, 274))),
        ("AUKTLEIS", (10,), ((162, 7),)),
        ("AUKTFENS", (10,), ((110, 12), (110, 50), (250, 8), (250, 11), (250, 37))),
        ("AUKTKNOP", (10,), ((51, 4), (51, 22))),
        ("TVBILD", (9,), ((192, 43), (326, 43))),
        ("TVBILD", (10,), ((24, 218), (328, 264))),
        ("MENU", (1,), ((112, 7),)),
        ("MENU", (9, 7), ((45, 52), (45, 70), (262, 70), (262, 100))),
        ("MENUAUS", (9, 7), tuple((32*i+2, 8) for i in range(10))),
        ("SAMENU", (9, 11), ((25, 67),)),
        ("GELDBIL", (9, 11), ((250, 60), (98, 270))),
        ("STATUSLE", (10, 11), ((35, 10), (108, 6))),
    ):
        path = ROOT / "english-overlay/UPGRADE/highsco2.bmp" if name == "HIGHSCO2" else graphics / f"{name}.BMP"
        with Image.open(path) as panel:
            image = panel.convert("RGB")
        for point in points:
            background = image.getpixel(point)
            assert isinstance(background, tuple) and len(background) == 3
            for band in bands:
                light, dark = sorted((luminance(inks[band]), luminance(background)), reverse=True)
                ratio = (light + .05) / (dark + .05)
                assert ratio >= (7 if name == "INFOBOX" else 4.5), (name, point, band, ratio)

    # Check the full caption interiors, including the multi-line news message.
    for name, band, bounds in (
        ("AUKTLEIS", 10, (118, 3, 205, 12)),
        ("AUKTFENS", 10, (52, 9, 169, 56)),
        ("AUKTFENS", 10, (206, 8, 291, 28)),
        ("AUKTFENS", 10, (206, 37, 291, 57)),
        ("AUKTKNOP", 10, (9, 2, 93, 24)),
        ("TVLEIS", 10, (116, 3, 238, 12)),
        ("TVBILD", 9, (192, 38, 327, 50)),
        ("TVBILD", 10, (24, 214, 329, 267)),
    ):
        with Image.open(graphics / f"{name}.BMP") as panel:
            colors = panel.convert("RGB").crop(bounds).getcolors(256)
        assert colors, name
        for _, background in colors:
            assert isinstance(background, tuple) and len(background) == 3
            light, dark = sorted((luminance(inks[band]), luminance(background)), reverse=True)
            assert (light + .05) / (dark + .05) >= 7, (name, bounds, background)

    assert INSERTS.keys() == STORY_CUTS.keys()
    assert not cinema_artwork.intersection(f"cinema/{name}" for name in TOUR)
    for name in TOUR:
        media.append(check_cinema_master(f"cinema/{name}"))
    assert cinema_artwork == {f"cinema/{name}" for name in TAKES.keys() - TOUR.keys()}
    for name, (begin, end) in INSERTS.items():
        assert (begin, end) == (0., film_duration(name)), (name, begin, end)
        fps = cinema_rate(name)
        assert frame_index(end, fps) - frame_index(begin, fps) == cinema_count(name), name
    check_film_cues()
    check_film_soundtracks(rows)
    check_animation_frames(graphics, "BMP")
    check_animation_frames(ROOT / "hd/GRAFIK", "png")
    check_render_tables(ROOT / "pack" / "DATA")
    check_render_tables(ROOT / "english-overlay" / "DATA")
    if "--decode-video" in sys.argv:
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(decode, media))
    print(f"Checked {len(rows)} catalog entries")


def check_animation_frames(graphics: Path, extension: str) -> None:
    with Image.open(graphics / f"AUKTBILD.{extension}") as scene, Image.open(graphics / f"AUKTANIM.{extension}") as frames:
        for index, ((x, y, width, height), positions) in enumerate(zip(PATCHES, FRAME_POSITIONS, strict=True)):
            left, top = positions[0]
            scene_patch = scene.crop((x, y, x + width, y + height)).convert("RGB")
            initial = frames.crop((left, top, left + width, top + height)).convert("RGB")
            assert scene_patch.tobytes() == initial.tobytes(), (x, y)
            phases = [frames.crop((u, v, u + width, v + height)).convert("RGB") for u, v in positions[1:]]
            assert any(phase.tobytes() != initial.tobytes() for phase in phases), (x, y)
            if index < 3:
                for phase in phases:
                    for edge in ((0, 0, width, 1), (0, height - 1, width, height),
                                 (0, 0, 1, height), (width - 1, 0, width, height)):
                        assert phase.crop(edge).tobytes() == initial.crop(edge).tobytes(), (x, y, edge)
    with Image.open(graphics / f"TVBILD.{extension}") as panel, Image.open(graphics / f"TVANIM.{extension}") as strip:
        assert panel.getpalette() == strip.getpalette()
        for (x, y, width, height), top in zip(FACE_REGIONS, (0, 16), strict=True):
            idle = panel.crop((x, y, x + width, y + height))
            phases = [strip.crop((phase * width, top, (phase + 1) * width, top + height))
                      for phase in range(5)]
            assert phases[0].tobytes() == idle.tobytes()
            assert len({phase.tobytes() for phase in phases}) == 5
            for phase in phases[1:]:
                for edge in ((0, 0, width, 1), (0, height - 1, width, height),
                             (0, 0, 1, height), (width - 1, 0, width, height)):
                    assert phase.crop(edge).tobytes() == idle.crop(edge).tobytes(), edge


def check_render_tables(directory: Path) -> None:
    def table(name: str, count: int, width: int = 0, cell_width: int = 5) -> list[list[int]]:
        lines = (directory / (name+".DAT")).read_bytes().splitlines()
        assert len(lines) == count
        if width:
            assert all(len(line) == width for line in lines)
            return [[int(line[i:i+cell_width]) for i in range(0,width,cell_width)] for line in lines]
        return [list(map(int,line.split())) for line in lines]

    glyph_columns = [value for row in table("FONTDAT1", 32, 40) for value in row]
    glyph_advances = [value for row in table("FONTDAT2", 32, 40) for value in row]
    with Image.open(ROOT / "pack" / "GRAFIK" / "FONT.BMP") as font:
        glyph_strip = font.convert("RGB").crop((0, 0, font.width, 14))

    assert glyph_strip.size == (1448, 14)
    assert all(0 <= column < glyph_strip.width // 12 for column in glyph_columns)

    def glyph_pixels(char: str) -> set[tuple[int, int]]:
        left = glyph_columns[char.encode("cp1252")[0]] * 12
        glyph = glyph_strip.crop((left, 0, left + 12, 14))
        return {(index % 12, index // 12) for index, pixel in enumerate(glyph.get_flattened_data())
                if pixel == (0, 0, 0)}

    for base, marked in zip("aouAOU", "äöüÄÖÜ", strict=True):
        pixels = glyph_pixels(base)
        dots = glyph_pixels(marked) - pixels
        assert pixels <= glyph_pixels(marked) and {x for x, _ in dots} == {0, 1, 4, 5}, marked
        assert len({y for _, y in dots}) == 1 and max(y for _, y in dots) + 1 < min(y for _, y in pixels), marked
    for base, marked, accent in (("e", "é", {(3, 1), (4, 1), (2, 2)}),
                                 ("e", "è", {(1, 1), (2, 1), (3, 2)}),
                                 ("a", "à", {(1, 1), (2, 1), (3, 2)}),
                                 ("c", "ç", {(2, 11), (3, 12), (1, 13), (2, 13)})):
        assert glyph_pixels(marked) == glyph_pixels(base) | accent, marked

    added_accents = "ÉÈÊËÀÁÇáâêîô"
    accent_bytes = added_accents.encode("cp1252")
    assert all(glyph_columns[byte] for byte in accent_bytes)
    assert len({frozenset(glyph_pixels(char)) for char in added_accents}) == len(added_accents)
    for base, marked in zip("EEEEAACaaeo", "ÉÈÊËÀÁÇáâêô", strict=True):
        assert glyph_pixels(base) < glyph_pixels(marked), marked
        assert glyph_advances[ord(base)] == glyph_advances[marked.encode("cp1252")[0]], marked
    for char, byte in zip(added_accents, accent_bytes, strict=True):
        assert max(x for x, _ in glyph_pixels(char)) + 1 < glyph_advances[byte] <= 12, char

    for stop, extended in ((".", ","), (":", ";")):
        tail = glyph_pixels(extended) - glyph_pixels(stop)
        assert glyph_pixels(stop) < glyph_pixels(extended) and tail == {(1, 11), (0, 12)}
    assert max(y for _, y in glyph_pixels("J")) == 10
    for similar in ("Il1", "O0"):
        masks = [frozenset(glyph_pixels(char)) for char in similar]
        assert all(masks) and len(set(masks)) == len(similar), similar
    assert glyph_pixels("l") == {(0, y) for y in range(1, 10)} | {(1, 10)}
    zero = glyph_pixels("0")
    assert zero & {(x, y) for x in range(2, 5) for y in range(5, 8)} == {(3, 6)}
    assert {(x, 6) for x in range(5)} <= glyph_pixels("£")

    with Image.open(ROOT / "art" / "font-atlas.webp") as master:
        assert master.size == (glyph_strip.width * 8, 168 * 8)
        master_strip = master.crop((0, 0, master.width, 112)).convert("L")
        native_ink = ImageChops.invert(glyph_strip.convert("L"))
        master_ink = ImageChops.invert(master_strip)
        for column in set(glyph_columns) - {0}:
            ink = native_ink.crop((column * 12, 0, (column + 1) * 12, 14)).getbbox()
            outline = master_ink.crop((column * 96, 0, (column + 1) * 96, 112)).getbbox()
            assert ink and outline and ink[0] * 8 <= outline[0] < outline[2] <= ink[2] * 8, column
        for char in "äöüÄÖÜ":
            left = glyph_columns[char.encode("cp1252")[0]] * 96
            cap = master_strip.crop((left, 0, left+96, 112))
            assert not cap.crop((0, 0, 96, 1)).point(lambda v: v < 220).getbbox(), char
            top = 0 if char.isupper() else 16
            dots = cap.crop((0, top + 2, 96, top + 8)).point(lambda v: v < 20)
            assert (bounds := dots.getbbox()), char
            middle = (bounds[0] + bounds[2]) // 2
            assert not dots.crop((middle, 0, middle + 1, dots.height)).getbbox(), char
        for char, byte in zip(added_accents, accent_bytes, strict=True):
            left = glyph_columns[byte] * 96
            top, bottom = (88, 112) if char == "Ç" else (0, 16 if char.isupper() else 30)
            accent = master_ink.crop((left, top, left + 96, bottom))
            assert accent.point(lambda v: v > 192).getbbox(), char
        for stop, extended in ((".", ","), (":", ";")):
            left, right = (glyph_columns[ord(char)] * 96 for char in (stop, extended))
            assert (master_ink.crop((left, 0, left + 96, 80)).tobytes() ==
                    master_ink.crop((right, 0, right + 96, 80)).tobytes()), extended
            assert master_ink.crop((right, 96, right + 96, 112)).getbbox(), extended
        assert len(master_strip.getcolors(256) or []) > 2

    for edition in ("pack", "english-overlay"):
        for path in (ROOT / edition / "TEXTE").glob("*.TXT"):
            # Underscore is a narrow blank in the native currency format.
            visible = set(path.read_bytes()) - set(b" \t\r\n_")
            for byte in visible:
                assert glyph_pixels(bytes([byte]).decode("cp1252")), (path.name, byte)

    assert {glyph_advances[ord(c)] for c in "0123456789"} == {7}
    for c in "01469£MßgAÄVWvwy%":
        ink = glyph_pixels(c)
        assert not any({(x+1,y), (x,y+1), (x+1,y+1)} <= ink for x, y in ink), c
    # Letters keep one or two blank columns between them, so words neither touch nor fall apart at
    # 1x. Digits are exempt: they share one advance so figures line up.
    letters = "abcdefghijklmnopqrstuvwxyzäöüßABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"
    ink_columns = {char: {x for x, _ in glyph_pixels(char)} for char in letters}
    for left in letters:
        right_edge = glyph_advances[left.encode("cp1252")[0]] - max(ink_columns[left]) - 1
        for right in letters:
            assert 1 <= right_edge + min(ink_columns[right]) <= 2, left + right
    messages = (directory.parent / "TEXTE" / "FEHLER.TXT").read_bytes().splitlines()
    assert len(messages) == 31
    for index, message in enumerate(messages, 1):
        assert message.startswith((f"{index:2d} ".encode(), f"{index:<2d} ".encode())), message
        assert sum(glyph_advances[byte] for byte in message[3:]) <= 200, message
    # The sabotage list column is 99 pixels wide (SabotageControlBounds in src/data/SCHIRM.INC).
    sabotage = (directory.parent / "TEXTE" / "SABOTAGE.TXT").read_bytes().splitlines()
    assert len(sabotage) == 2 + 6*9
    for i in range(9):
        name, image, _, target = sabotage[2+6*i:6+6*i]
        assert (ROOT / "pack/GRAFIK" / image.decode().upper()).is_file(), image
        assert sum(glyph_advances[byte] for byte in name) <= 99, name
        assert sum(glyph_advances[byte] for byte in target) <= 150, target
    # UBERMENU.PAS draws captions 9 and 10 on 80 pixel buttons and "6_7" in a 103 pixel label.
    menu = (directory.parent / "TEXTE" / "UMENU.TXT").read_bytes().splitlines()
    for caption, width in ((menu[9], 76), (menu[10], 76), (menu[6] + b"_" + menu[7], 103)):
        assert sum(glyph_advances[byte] for byte in caption) <= width, caption
    currency = (directory.parent / "TEXTE" / "SONSTIGE.TXT").read_bytes().splitlines()[13]
    # Column headers (UBERMENU.PAS:484-486) start at x 80 and 170, the last ends right-aligned at
    # x 305; keep 3 px between neighbours.
    booked, condition, profit = (sum(glyph_advances[byte] for byte in header)
                                 for header in (menu[2] + b"_%", menu[3] + b"_%", menu[4] + b"_" + currency))
    assert 80 + booked + 3 <= 170 and 170 + condition + 3 <= 305 - profit, menu[2:5]
    # The free-data build reads seven track labels after the 26 settings captions; each runs
    # from x 44 to the radio button at x 146 in the settings window.
    tracks = (directory.parent / "TEXTE" / "OPTIONEN.TXT").read_bytes().splitlines()[26:]
    assert len(tracks) == 7, tracks
    for track in tracks:
        assert sum(glyph_advances[byte] for byte in track) <= 100, track
    # Start window (START.PAS:1715-1736): island type heading at x 18, three type toggles with
    # 99 px of text, then heading, low end (right-aligned to x 312) and high end per slider row.
    start = [sum(glyph_advances[byte] for byte in line)
             for line in (directory.parent / "TEXTE" / "START.TXT").read_bytes().splitlines()]
    assert start[5] <= 118 and max(start[6:9]) <= 99, start[5:9]
    for heading, low, high in (start[9:12], start[12:15], start[15:18]):
        assert heading <= 85 and low <= 52 and 170 + heading + 8 <= 312 - low and high <= 60
    rows = (directory.parent / "TEXTE" / "HIGHSCOR.TXT").read_bytes().splitlines()
    for caption in rows[1:3]:
        assert sum(glyph_advances[byte] for byte in caption) <= 92, caption
    # The heading is centred in the window between two rules and keeps 8 px clear of each.
    gap = RECORD_RULE_GAPS["HIGHSCO2" if directory.parent.name == "english-overlay" else "HIGHSCOR"]
    assert sum(glyph_advances[byte] for byte in rows[3]) <= 2 * (gap - 8), rows[3]
    # English records toggles (HIGHSCOR.PAS:768-803) sit in columns at x 3, 129, 265 and 421 with
    # text from x + 29. Surfers Paradise ends one pixel short of the next checkbox.
    if directory.parent.name == "english-overlay":
        extra = (directory.parent / "UPGRADE" / "highsco2.txt").read_bytes().splitlines()
        for captions, width in ((rows[4:8], 89), (rows[8:10] + extra[0:2], 108), (extra[2:6], 119)):
            for caption in captions:
                assert sum(glyph_advances[byte] for byte in caption) <= width, caption
    # Auction button captions are centred 100 px wide on the 102 px AUKTFENS buttons; keep
    # 4 px clear of each edge. Status lines get 128 px beside the scene.
    auction = (directory.parent / "TEXTE" / "AUKTION.TXT").read_bytes().splitlines()
    for index, width in ((0, 92), (1, 92), (2, 92), (11, 92), (3, 128), (5, 128), (6, 128), (7, 128), (8, 128)):
        assert sum(glyph_advances[byte] for byte in auction[index]) <= width, auction[index]
    # The bidder line (caption 4, a space, an owner name) must not wrap into the phase line below.
    for owner in (directory.parent / "TEXTE" / "NAMEN.TXT").read_bytes().splitlines()[1:]:
        assert sum(glyph_advances[byte] for byte in auction[4] + b" " + owner) <= 128, owner

    # File dialog buttons are 78 px wide; DATMENU.PAS:357 centres captions 2 px right of them,
    # so 74 px keeps the ink clear of the right border. Caption k is SONSTIGE line 2k + 4.
    common = (directory.parent / "TEXTE" / "SONSTIGE.TXT").read_bytes().splitlines()
    for caption in (3, 4, 7, 8, 9, 10) + ((24,) if directory.parent.name == "english-overlay" else ()):
        assert sum(glyph_advances[byte] for byte in common[2 * caption + 3]) <= 74, common[2 * caption + 3]

    # DATMENU draws the quit title in a 167 pixel bar and would wrap it into the message below.
    assert sum(glyph_advances[byte] for byte in common[5]) <= 167, common[5]

    statements = (directory / "BILANZ.DAT").read_bytes().splitlines()
    assert len(statements) == 91 and not statements[-1]
    for line in statements[1:-1]:
        assert len(line) == 20
        left, top, right, bottom = (int(line[i:i+5]) for i in range(0,20,5))
        assert 0 <= left <= right < 448 and 0 <= top <= bottom < 345
    weights = (directory / "BAUWAHR.DAT").read_bytes().splitlines()
    assert len(weights) == 260 and not weights[-1]
    assert all(len(line) >= 35 for line in weights[:-1])
    assert all(int(line[i:i+5]) >= 0 for line in weights[:-1] for i in range(0,35,5))
    assert weights[-2].split()[-1] == b"255"
    palms = (directory / "PALMEPOS.DAT").read_bytes().splitlines()
    assert len(palms) == 9 and not palms[-1]
    with Image.open(ROOT / "pack" / "GRAFIK" / "GFXPALM2.BMP") as atlas:
        for line, native in zip(palms[:-1], NATIVE_PALMS, strict=True):
            assert len(line) == 45
            height, width, x, y, mx, my, lift, offset_x, _ = (int(line[i:i+5]) for i in range(0,45,5))
            assert [width, height, lift, offset_x] == native
            assert x == mx+width and y == my and x+width <= atlas.width and y+height <= atlas.height
            mask = atlas.crop((mx,my,mx+width,my+height)).convert("L")
            assert {color for _,color in (mask.getcolors() or [])} == {0, 255}
            foreground = {(index % width, index // width)
                          for index, value in enumerate(mask.get_flattened_data()) if value == 0}
            root = next((point for point in foreground if point[1] == height - 1), None)
            assert root is not None, native
            pending = [root]
            foreground.remove(root)
            while pending:
                px, py = pending.pop()
                neighbors = foreground & {(px + dx, py + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
                foreground.difference_update(neighbors)
                pending.extend(neighbors)
            assert not foreground, native

    footprints = table("HAUSNR",127,40)
    for kind,(variants,turn,first,width,height,span,period,sheet) in enumerate(footprints):
        assert [width, height, turn, variants, period] == NATIVE_FOOTPRINTS[kind]
        assert 1 <= variants <= period and first+period <= 673
        assert width*height == span and span > 0 and period >= span
        assert 0 <= turn < 127 and footprints[turn][1] == kind
        assert footprints[turn][3:5] == [height,width] or turn == kind
        assert sheet in {1,2,4,9}

    for terrain in (0, 1):
        tile = land_tile(ROOT / "art", terrain)
        assert tile.tobytes() == ImageChops.offset(tile, 32, 16).tobytes()

    groups = frames()
    ground = table("GROUNDNR", 95, 10)
    assert ground == [[count, first] for _, _, count, first in groups], directory
    group_positions = table("GROUNPOS", 141, 30)
    assert group_positions == [list(RECTANGLES[tile]) for tile in group_tiles()], directory
    assert len({(x, y) for _, x, y, _, _, _ in group_positions}) == len(group_positions), directory
    road_positions = table("STRASPOS", 45, 30)
    road_banks = [road_positions[start:start + len(ROADS)] for start in range(0, len(road_positions), len(ROADS))]
    assert road_positions == [list(RECTANGLES[ROAD_SLOTS[terrain, index]])
                              for terrain in (0, 1, 3) for index in range(len(ROADS))], directory
    for index, (slope, _) in enumerate(ROADS):
        assert (road_banks[2][index] == road_banks[0][index]) == (slope == 16), (directory, index)
    river_positions = table("FLUSSPOS", 40, 30)
    flat_water = [group_positions[ground[terrain * SLOPES + 16][1]] for terrain in WATER]
    land = tuple([group_positions[first] for _, first in ground[terrain * SLOPES:(terrain + 1) * SLOPES]]
                 for terrain in (0, 1, 3))
    shores = [group_positions[first] for _, first in ground[2 * SLOPES:3 * SLOPES]]
    heights = (41, 23, 23, 41, 41, 32, 23, 32, 50, 32, 14, 32, 41, 32, 23, 32, 32, 32, 32)
    ground_slopes = [slope for _, slope, count, _ in groups for _ in range(count)]
    assert [row[0] for row in group_positions] == [heights[slope] for slope in ground_slopes], directory
    for terrain, slope, _, first in groups:
        assert tuple(group_positions[first]) == RECTANGLES[terrain * SLOPES + slope], (terrain, slope)
    routes = ((road_positions, [slope for slope, _ in ROADS] * 3, 34),
              (river_positions, [slope for slope, _, _ in RIVERS], len(RIVERS)))
    for positions, route_slopes, unique in routes:
        assert [row[0] for row in positions] == [heights[slope] for slope in route_slopes]
        assert len({(x, y) for _, x, y, _, _, _ in positions}) == unique
    graphics = table("GFXPOS", 133, 30)
    # The off-map sea copies row 54 without a mask.
    assert graphics[54] == group_positions[ground[2 * SLOPES + 16][1]], graphics[54]

    slope_masks: dict[int, bytes] = {}
    for atlas_name in sorted(TERRAIN_ATLASES):
        native_path = ROOT / "pack/GRAFIK" / f"{atlas_name}.BMP"
        hd_path = ROOT / "hd/GRAFIK" / f"{atlas_name}.png"
        hd2_path = ROOT / "hd2/GRAFIK" / f"{atlas_name}.png"
        with Image.open(hd2_path) as hd2_atlas:
            check_terrain_joins(hd2_atlas, road_banks, river_positions, flat_water, land, scale=2)
            check_shoreline(hd2_atlas, shores, scale=2)
        with Image.open(native_path) as image, Image.open(hd_path) as hd_atlas:
            assert image.mode == "P" and hd_atlas.mode == "RGB" and image.size == hd_atlas.size, native_path
            for atlas, path in ((image, native_path), (hd_atlas, hd_path)):
                check_terrain_joins(atlas, road_banks, river_positions, flat_water, land)
                check_shoreline(atlas, shores)
                check_ground_colors(atlas, ground, group_positions, path)
            for positions, route_slopes, _ in routes:
                for (height, _, _, width, mx, my), slope in zip(positions, route_slopes, strict=True):
                    _, first = ground[slope]
                    _, _, _, _, expected_x, expected_y = group_positions[first]
                    actual = image.crop((mx, my, mx + width, my + height))
                    expected = image.crop((expected_x, expected_y, expected_x + width, expected_y + height))
                    assert actual.tobytes() == expected.tobytes(), (native_path, slope, mx, my)
            tables = (("GROUNPOS", group_positions), ("STRASPOS", road_positions), ("FLUSSPOS", river_positions))
            for name, positions in tables:
                for index, (height, x, y, width, mx, my) in enumerate(positions):
                    assert max(x, mx) + width <= image.width and max(y, my) + height <= image.height
                    color_box = (x, y, x + width, y + height)
                    mask_box = (mx, my, mx + width, my + height)
                    mask = image.crop(mask_box).convert("RGB")
                    assert {color for _, color in (mask.getcolors() or [])} == {(0, 0, 0), (255, 255, 255)}
                    if name == "GROUNPOS":
                        pixels = mask.tobytes()
                        slope = ground_slopes[index]
                        assert slope_masks.setdefault(slope, pixels) == pixels, (native_path, slope, index)
                    sprite = image.crop(color_box).convert("RGB")
                    assert ImageChops.multiply(sprite, mask).getbbox() is None, (native_path, name, x, y)
                    assert hd_atlas.crop(mask_box).tobytes() == mask.tobytes(), (hd_path, name, mx, my)
                    assert ImageChops.multiply(hd_atlas.crop(color_box), mask).getbbox() is None, (hd_path, name, x, y)
                    # White sprite pixels show as holes in the game.
                    assert not any(pixel == (255, 255, 255) and keep == (0, 0, 0) for pixel, keep in
                                   zip(sprite.get_flattened_data(), mask.get_flattened_data())), (native_path, name, x, y)
            for height, x, y, width, mx, my in graphics:
                assert max(x, mx) + width <= image.width and max(y, my) + height <= image.height
                mask = image.crop((mx, my, mx + width, my + height)).convert("RGB")
                sprite = image.crop((x, y, x + width, y + height)).convert("RGB")
                assert ImageChops.multiply(sprite, mask).getbbox() is None, (native_path, "GFXPOS", x, y)

    render = (directory / "DARSTELL.DAT").read_text().splitlines()
    assert len(render) == 114
    offset = 0
    for count, width in ((4,19),(4,40),(4,45),(1,8),(1,8),(8,20),(8,27),(8,20),(8,27),(33,12),(24,12)):
        block = [list(map(int, line.split())) for line in render[offset+1:offset+1+count]]
        assert len(block) == count and all(len(row) == width for row in block)
        if width in (19, 40, 45):
            assert block[0] == list(range(width))
            assert all(sorted(row) == block[0] for row in block)
            assert all(block[t][i] == block[1][block[t-1][i]] for t in (0, 2, 3) for i in range(width))
        elif width == 12:
            with Image.open(ROOT / "pack" / "GRAFIK" / "GFXGROUN.BMP") as atlas:
                for height, span, x, y, mx, my, *_ in block:
                    assert (span, height) == (64, 10) and (mx, my) == (x+span, y)
                    assert mx+span <= atlas.width and my+height <= atlas.height
                    mask = atlas.crop((mx, my, mx+span, my+height)).convert("RGB")
                    assert {color for _, color in (mask.getcolors() or [])} == {(0,0,0),(255,255,255)}
        offset += 1 + count
    assert offset == len(render)

    buildings = table("HAUSDATA",127)
    prices = table("HAUSPREI", 127)
    assert footprints[DUNE_CAMPSITE][-2:] == [3, 9]
    assert footprints[SURF_RENTAL][-1] == 9
    names = (directory.parent / "TEXTE" / "HAUSNAME.TXT").read_bytes().splitlines()
    for kind in AUCTION_LANDMARKS:
        assert sum(glyph_advances[byte] for byte in names[kind]) <= 125, (directory, kind)
    if directory.parent.name == "english-overlay":
        briefing = (directory.parent / "UPGRADE" / "szenario.txt").read_text("cp1252").splitlines()
        for line in (*CHALLENGES, *CHALLENGE_WINS, *CHALLENGE_LOSSES, *briefing):
            # A briefing wraps into two of the window's 468 px rows.
            assert sum(glyph_advances[byte] for byte in line.encode("cp1252")) <= 2 * 440, line
        scores = (directory.parent / "UPGRADE" / "highsco2.txt").read_text("cp1252").splitlines()
        assert scores == CHALLENGE_NAMES and briefing[13::2] == CHALLENGES[::2]
    for kind, (_, turned, *_) in enumerate(footprints):
        if turned == kind:
            continue
        assert prices[kind] == prices[turned], (directory, kind)
        assert buildings[kind] == buildings[turned], (directory, kind)
        assert weights[kind][:35] == weights[turned][:35], (directory, kind)
    pier = HARBOR_KINDS[0]
    for orientation, kind in enumerate(HARBOR_KINDS):
        assert prices[kind] == prices[pier]
        assert buildings[kind][:7] == buildings[pier][:7]
        assert buildings[kind][7:9] == [4 + orientation] * 2
        assert weights[kind][:35] == weights[pier][:35]
    if directory.parent.name == "english-overlay":
        upgrade_prices = (directory.parent / "UPGRADE" / "hausprei.dat").read_bytes()
        assert upgrade_prices.splitlines() == [row.encode() for row in RULES["UPGRADE/HAUSPREI"]]
    assert all(len(row) == 10 and -1 <= row[5] <= 11 and 0 <= row[7] <= 7 for row in buildings)
    rules = table("COMPBAU",13)
    for score,class1,class2,*choices in rules[:11]:
        eligible = [kind for kind,row in enumerate(buildings)
                    if row[6] == 0 and score in (-1,row[4]) and (-1 in (class1,class2) or row[5] in (class1,class2))
                    and (-1 in choices or kind in choices)]
        assert 0 < len(eligible) <= 40, (score,class1,class2,choices)


    sprites = table("ANIMDAT1",683,55)
    assert tuple(sprites[0][:2]) == PRICE_BACKGROUND
    assert sprites == [list(row) for row in metrics()]
    assert [row[-1] for row in sprites] == [3 if bank == 7 else bank for n, bank in LAYOUT["banks"] for _ in range(n)]
    assert BICYCLES == (range(187, 195), range(195, 203))
    for bank,sheet in SHEETS.items():
        with Image.open(ROOT / "pack" / "GRAFIK" / (sheet+".BMP")) as image:
            for frame, (height,width,x,y,mx,my,*_,row_bank) in enumerate(sprites):
                if row_bank != bank:
                    continue
                assert x+width == mx and y == my
                assert mx+width <= image.width and y+height <= image.height
                if frame == 47:
                    assert (width, height, bank) == (62, 0, 11)
                if frame in (0, 47, *BLANK_FRAMES):
                    continue
                mask = image.crop((mx,my,mx+width,my+height)).convert("RGB")
                if frame in EMPTY_MASKS:
                    assert (width, height) == EMPTY_MASKS[frame]
                    assert mask.getextrema() == ((255, 255),) * 3
                    assert image.crop((x,y,x+width,y+height)).convert("RGB").getbbox() is None
                    continue
                colors = {color for _,color in (mask.getcolors() or [])}
                # The casino sign lies wholly inside its building and has no transparent pixels.
                assert colors == {(0,0,0),(255,255,255)} or 593 <= frame < 603 and colors == {(0,0,0)}, frame
    assert all(row[-1] in SHEETS for row in sprites)
    for sheet, artwork, sequences, sizes, gallery in (
        ("GRANIM2", "secondary-animations", SECONDARY_SEQUENCES, SECONDARY_FRAME_SIZES, SECONDARY_GALLERY_SIZE),
        ("GROUNDAN", "sport-animations", SPORT_SEQUENCES, SPORT_SIZES, SPORT_GALLERY_SIZE),
        ("AUTO", "transport-and-map-animations", VEHICLE_SEQUENCES + FIELD_SEQUENCES, FIELD_SIZES, FIELD_GALLERY_SIZE),
    ):
        with Image.open(ROOT / "art" / (artwork + ".webp")) as master:
            assert master.size == (gallery[0] * UTILITY_SCALE, gallery[1] * UTILITY_SCALE)
        with Image.open(ROOT / "pack" / "GRAFIK" / (sheet + ".BMP")) as image, \
                Image.open(ROOT / "hd" / "GRAFIK" / (sheet + ".png")) as hd:
            for group in sequences:
                poses = set()
                for frame in group:
                    h,w,x,y,mx,my,*_,bank = sprites[frame]
                    assert SHEETS[bank] == sheet and (w,h) == sizes[frame]
                    if frame in BLANK_FRAMES:
                        continue
                    color = image.crop((x,y,x+w,y+h)).convert("RGB")
                    mask = image.crop((mx,my,mx+w,my+h)).convert("RGB")
                    if group in VEHICLE_SEQUENCES and (min(w, h) > 11 or w > 16):
                        bounds = color.getbbox()
                        assert bounds and min(bounds[:2]) > 0 and bounds[2] < w and bounds[3] < h, frame
                    if frame in range(339, 359):
                        # The hoist cable must connect the boom to its cargo at game size.
                        column = color.crop((20, 0, w, h))
                        rows = column.getprojection()[1]
                        assert all(rows[rows.index(1):len(rows)-rows[::-1].index(1)]), frame
                    if frame in SHADOW_FRAMES:
                        assert set(hd.crop((x, y, x+w, y+h)).get_flattened_data()) == {(0, 0, 0), (71, 81, 73)}, frame
                    assert mask.tobytes() == hd.crop((mx, my, mx+w, my+h)).tobytes(), frame
                    assert ImageChops.multiply(color, mask).getbbox() is None, frame
                    poses.add(color.tobytes())
                assert len(poses) == len(set(group) - set(BLANK_FRAMES)), group
    road_rows = table("ANIMDAT2",1064,20)
    offset = 0
    for group in LAYOUT["roads"]:
        count = sum(run[0] for run in group)
        assert 1 <= count <= 47
        assert road_rows[offset+count-1][-1] == 255
        assert all(0 <= row[2] <= 7 and 0 <= row[3] <= 13 for row in road_rows[offset:offset+count-1])
        offset += count
    assert offset == len(road_rows) and len(LAYOUT["roads"]) == 40
    for table_name, groups, count in (("ANIMDAT3", LAYOUT["rail"], 188), ("ANIMDAT4", LAYOUT["compact"], 128)):
        motion = table(table_name, count, 15)
        offset = 0
        for group in groups:
            length = sum(run[0] for run in group)
            rows = motion[offset:offset+length]
            assert all(0 <= row[-1] <= 7 for row in rows)
            if length == 16:
                assert sum(row[:2] == [31, 15] for row in rows) == 1, (table_name, offset)
            offset += length
        assert offset == count
    assert all(0 <= value < 40 for row in table("NEINTRAG",101,12,3) for value in row)

    menu = (directory / "BAUMENU.DAT").read_text("cp1252").splitlines()
    assert len(menu) == 317
    for mode in range(12):
        choices = [list(map(int,line.split()[:4])) for line in menu[mode*21+1:mode*21+21]]
        assert all(len(row) == 4 and all(-1 <= n < 127 for n in row) for row in choices)
        assert choices[0][0] >= 0 or mode == 7
    captions = (directory.parent / "TEXTE" / "BAUMENU.TXT").read_bytes().splitlines()
    assert len(captions) == 24, directory
    # BAUMENU.PAS passes Right - Left to DrawBitmapText in both layouts.
    caption_slots = (3,) * 12 + (13, 16, 19, 21, 22, 24, 25, 25, 28, 30)
    text_fields = list(zip(caption_slots, captions[1:13] + captions[14:], strict=True))
    pressed = {4: "BMUPPRES", 6: "BMDOWNPR", 10: "BMDRBUPR", 28: "BMBUTPRE", 30: "BMBUTPRE"}
    for offset,width,height in ((253,424,186),(285,488,252)):
        for slot, rect in enumerate(menu[offset:offset+32]):
            x,y,right,bottom = (int(rect[i:i+5]) for i in range(0,20,5))
            assert 0 <= x <= right < width and 0 <= y <= bottom < height
            if slot in pressed:
                with Image.open(ROOT / "pack/GRAFIK" / f"{pressed[slot]}.BMP") as button:
                    # The game copies the rectangle from the top left corner. The two caption keys leave spare rows.
                    rows = button.height - 2 if slot in (28, 30) else button.height
                    assert (button.width, rows) == (right-x+1, bottom-y+1), (offset, slot)

        for slot, caption in text_fields:
            rect = menu[offset + slot]
            available = int(rect[10:15]) - int(rect[0:5])
            assert sum(glyph_advances[byte] for byte in caption) <= available, (directory, slot, caption, available)
        # Hotels, attractions and airports use the wide window; every other category uses the narrow one.
        wide = {10, 14, 18}
        for save in (ROOT / "pack/SZENARIO").glob("*.HIS"):
            for mode, kind in saved_choices(save.read_bytes()):
                if (mode in wide) != (width == 488):
                    continue
                for slot, index in ((8, kind), (11, kind + 128)):
                    rect = menu[offset + slot]
                    available = int(rect[10:15]) - int(rect[0:5]) - 2 * (slot == 8)
                    assert sum(glyph_advances[byte] for byte in names[index]) <= available, (directory, slot, names[index])
        # Every building the menus can offer needs room for its price, construction time, capacity, upkeep and income.
        factor = int((directory.parent / "TEXTE" / "SONSTIGE.TXT").read_bytes().splitlines()[1])
        offered = {kind for save in (ROOT / "pack/SZENARIO").glob("*.HIS") for _, kind in saved_choices(save.read_bytes())}
        units = (directory.parent / "TEXTE" / "AUSWAHL.TXT").read_bytes().splitlines()[1:]
        values = [(18, unit) for unit in units]
        for kind in offered:
            price, upkeep, income = (f"{value * factor:,}".replace(",", ".").encode() for value in prices[kind])
            values += [(14, price), (20, upkeep), (26, income), (23, str(buildings[kind][3]).encode()),
                       (17, str(buildings[kind][1]).encode())]
        for slot, value in values:
            rect = menu[offset + slot]
            available = int(rect[10:15]) - int(rect[0:5])
            assert sum(glyph_advances[byte] for byte in value) <= available, (directory, slot, value, available)

    overview = (directory / "UEBERMAP.DAT").read_text().splitlines()
    assert len(overview) == 52
    for start,rows,width,height in ((1,6,280,32),(8,22,424,348),(30,22,296,262)):
        for rect in overview[start:start+rows]:
            assert len(rect) == 20
            x,y,right,bottom = (int(rect[i:i+5]) for i in range(0,20,5))
            assert 0 <= x <= right < width and 0 <= y <= bottom < height

    info = (directory / "INFOBOX.DAT").read_text().splitlines()
    assert len(info) == 110
    labels = (directory.parent / "TEXTE" / "INFOBOX.TXT").read_bytes().splitlines()
    assert len(labels) == 81
    for start, count, width in ((1, 15, 17), (85, 8, 9), (95, 15, 8)):
        assert all(len(line.split()) == width and set(line.split()) <= {"0", "1"}
                   for line in info[start:start + count])
    assert all(len(line) == 45 for line in info[18:35])
    assert all(len(line) == 18 for line in info[43:60])
    assert (int(info[37]), int(info[40])) == (288, 206)
    for line in info[74:83]:
        left, width, height = map(int, line.split())
        assert 0 <= left < left + width <= 224 and 0 < height <= 22

    # INFOBOXU.PAS writes a label, a value and a unit on each row. No unit may pass its column.
    for row in range(3, 17):
        left, right = int(info[18 + row][25:30]), int(info[18 + row][30:35])
        unit = labels[2*row + 2] if right else b""
        assert sum(glyph_advances[byte] for byte in unit) <= right - left, (row, unit)
    finance_lines = (directory / "GELDMENU.DAT").read_text().splitlines()
    finance = [list(map(int, line.split())) for line in finance_lines[1:]]
    assert len(finance) == 118
    captions = (directory.parent / "TEXTE" / "GELDMENU.TXT").read_bytes().splitlines()
    assert len(captions) == 27
    # GELDMENU.PAS writes caption k into rectangle 27 + k, and money into 82 to 110 and the axis labels.
    for caption, (left, _, right, _) in zip(captions[1:26], finance[28:53], strict=True):
        assert caption == captions[4] or sum(glyph_advances[byte] for byte in caption) <= right - left, caption
    amount = sum(glyph_advances[byte] for byte in b"-100.000.000")
    unit = sum(glyph_advances[byte] for byte in b" " + currency)
    for index in range(53, 111):
        left, _, right, _ = finance[index]
        assert right - left >= (unit if index < 82 else amount), index
    for left, _, right, _ in finance[113:116]:
        assert right - left >= amount + unit
    for start, end, height in ((0, 4, 387), (4, 8, 16), (8, 17, 42), (17, 118, 329)):
        for left, top, right, bottom in finance[start:end]:
            assert 0 <= left <= right < 448 and 0 <= top <= bottom < height
    for left, top, right, bottom in finance[9:15]:
        assert finance[9][0] <= left <= right < finance[9][0] + 216
        assert finance[9][1] <= top <= bottom < finance[9][1] + 32
    # Statement labels top to bottom: revenue heading, four rows, expenses heading, nine rows,
    # then balance and loan; the balance box drawn around the totals starts 4 px above them.
    labels = [finance[index][1:4:2] for index in range(36, 53)]
    assert all(bottom < next_top for (_, bottom), (next_top, _) in zip(labels, labels[1:]))
    assert labels[-3][1] < labels[-2][0] - 4

    accounting = (directory / "ABRECHNE.DAT").read_bytes().splitlines()
    assert len(accounting) == 84
    for line in accounting[1:76:2]:
        lower,upper,percent_lower,percent_upper = map(int,line.split())
        assert 0 <= lower <= upper and upper > 0 and percent_lower < percent_upper
    base_lower,base_upper = (int(accounting[i]) for i in (77,79))
    assert base_lower < base_upper
    categories = [list(map(int,accounting[i].split())) for i in (81,83)]
    assert all(len(values) == 11 for values in categories)
    assert all(low < high for low,high in zip(*(values[:10] for values in categories),strict=True))


def decode(path: Path) -> None:
    command = ["ffmpeg", "-v", "error", "-xerror", "-threads", "1", "-i", str(path)]
    if path.parent != ROOT / "art/cinema":
        subprocess.run([*command, "-f", "null", "-"], check=True)
        return

    # A camera inside scenery can produce valid video with near-black frames.
    pixels = subprocess.check_output([
        *command, "-filter_threads", "1", "-vf", "scale=16:12:flags=area,format=gray",
        "-f", "rawvideo", "-",
    ])
    stride = 16 * 12
    assert len(pixels) == stride * cinema_count(path.stem), path
    for offset in range(0, len(pixels), stride):
        assert sum(pixels[offset:offset + stride]) >= 6 * stride, (
            path, "near-black frame", offset // stride
        )


if __name__ == "__main__":
    main()
