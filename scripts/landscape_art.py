"""Assemble the sports grounds, landscape ornaments and gardens."""
from pathlib import Path

from PIL import Image

from art_export import save_gallery
from commercial_art import sized_cutouts
from sports_art import SPORTS_ATLAS_HEIGHT, SPORTS_SLOTS, facility_tiles, sports_position

LANDSCAPE_CUTOUTS = {76: 0, 77: 1, 78: 5, 87: 9}
LANDSCAPE_SQUARES = (77, 78)
PARK_SLOTS = {79: 10, 80: 19}
LANDSCAPE_ATLAS_HEIGHT = SPORTS_ATLAS_HEIGHT + 14 * 64


def landscape_position(kind: int, frame: int) -> tuple[int, int]:
    slot = (LANDSCAPE_CUTOUTS | PARK_SLOTS)[kind] + frame
    return slot % 2 * 128, SPORTS_ATLAS_HEIGHT + slot // 2 * 64


def landscape_artwork(art: Path, *, scale: int = 1) -> tuple[dict[int, Image.Image], list[tuple[int, int, Image.Image]]]:
    with Image.open(art / "landscape-features.webp") as image:
        ornaments = image.convert("RGBA")
    with Image.open(art / "sports-facilities.webp") as image:
        sports = image.convert("RGBA")
    if scale == 1:
        width = max(ornaments.width, sports.width)
        gallery = Image.new("RGBA", (width, sports.height + ornaments.height))
        gallery.alpha_composite(sports, ((width-sports.width)//2, 0))
        gallery.alpha_composite(ornaments, ((width-ornaments.width)//2, sports.height))
        save_gallery(gallery, art / "sports-landscaping.webp")
    tiles = []
    for size, kinds in enumerate((tuple(SPORTS_SLOTS)[:4], tuple(SPORTS_SLOTS)[4:], tuple(PARK_SLOTS)), 1):
        position = landscape_position if size == 3 else sports_position
        for index, kind in enumerate(kinds):
            for frame, tile in enumerate(facility_tiles(sports, size, index, scale=scale)):
                x, y = position(kind, frame)
                tiles.append((x, y, tile))
    return sized_cutouts(ornaments, LANDSCAPE_CUTOUTS, LANDSCAPE_SQUARES, 2, scale=scale), tiles
