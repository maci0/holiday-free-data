"""Split landmark renders into map strips with the original tile anchors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

from news_media import AUCTION_LANDMARKS

SCALE = 8
WIDTH = 192
HEIGHT = 224
ORIGIN_Y = 168
CELL_HEIGHT = 32
FIRST_Y = 872
ATLAS_COLUMNS = 5
KINDS = tuple(AUCTION_LANDMARKS)
GRID_SIZE = {kind: 3 if kind in (60, 108) else 1 if kind == 110 else 2 for kind in KINDS}
FRAME_COUNTS = {kind: grid ** 2 for kind, grid in GRID_SIZE.items()}
# The tallest point in a render must fit above the back tile on any strip.
TOP_EDGES = {29: -14, 30: -14, 60: -124, 35: -116, 37: -54, 108: -15, 125: -24, 126: -32, 110: -91}


@dataclass(frozen=True)
class Strip:
    left: int
    top: int
    bottom: int
    width: int
    overhang: int
    lift: int

    @property
    def height(self) -> int:
        return self.bottom - self.top


def map_strips(grid: int, top_edge: int, *, edge_overlap: int = 0) -> list[Strip]:
    strips = []
    for frame in range(grid ** 2):
        row, column = divmod(frame, grid)
        diagonal = row + column
        band = column - row
        overhang = CELL_HEIGHT if band > 0 else 0
        # Neighbouring rows on the same x band share one pixel to cover redraw seams.
        top = diagonal * 16 - 1 if row and column else top_edge
        bottom = diagonal * 16 + CELL_HEIGHT + (edge_overlap if band else 0)
        strips.append(Strip(CELL_HEIGHT * band, top, bottom,
                            CELL_HEIGHT if band else 2 * CELL_HEIGHT, overhang, diagonal * 16 - top))
    return strips


def landmark_strips(kind: int) -> list[Strip]:
    return map_strips(GRID_SIZE[kind], TOP_EDGES[kind])


def pack_atlas() -> tuple[dict[tuple[int, int], tuple[int, int]], int]:
    positions = {}
    ends = [FIRST_Y] * ATLAS_COLUMNS
    for kind in KINDS:
        for frame, strip in enumerate(landmark_strips(kind)):
            column = min(range(ATLAS_COLUMNS), key=ends.__getitem__)
            positions[kind, frame] = (column * 128, ends[column])
            ends[column] += strip.height
    # Keep the 2× atlas below the Win16 GDI height budget.
    assert max(ends) * 2 < 4096
    return positions, max(ends)


ATLAS_POSITIONS, ATLAS_HEIGHT = pack_atlas()


def landmark(master: Image.Image, kind: int) -> Image.Image:
    width, height = WIDTH * SCALE, HEIGHT * SCALE
    assert master.size == (3 * width, 3 * height), master.size
    row, column = divmod(KINDS.index(kind), 3)
    left, top = column * width, row * height
    return master.crop((left, top, left + width, top + height))


def map_sprite(cell: Image.Image, kind: int, scale: int) -> Image.Image:
    from PIL import Image

    sprite = cell.resize((WIDTH * scale, HEIGHT * scale), Image.Resampling.LANCZOS)
    if scale == 2:
        # At 2× the next tile paints every fourth pixel on the plinth's front edges.
        # Keep both faces one HD row inside the two-pixel terrain overlap.
        front = (ORIGIN_Y + GRID_SIZE[kind] * CELL_HEIGHT // 2) * scale
        for y in range(ORIGIN_Y * scale, front):
            half = max(0, 2 * (front - y - scale))
            inset = sprite.width // 2 - half
            sprite.paste((0, 0, 0, 0), (0, y, inset, y + 1))
            sprite.paste((0, 0, 0, 0), (sprite.width - inset, y, sprite.width, y + 1))
    return sprite


def atlas_position(kind: int, frame: int) -> tuple[int, int]:
    return ATLAS_POSITIONS[kind, frame]


def square_building_tiles(art: Image.Image, *, scale: int = 1) -> list[Image.Image]:
    from PIL import Image

    # The front cell redraws its ground before the sprite, including a one-pixel overlap.
    split = art.height - (CELL_HEIGHT + 1) * scale
    bounds = (
        (48 * scale, 0, 80 * scale, split),
        (80 * scale, 0, 128 * scale, art.height),
        (0, 0, 48 * scale, art.height),
        (32 * scale, split, 96 * scale, art.height),
    )
    tiles = []
    for region, origin in zip(bounds, (32, 64, 0, 32), strict=True):
        tile = Image.new("RGBA", (64 * scale, art.height))
        tile.paste(art.crop(region), (region[0] - origin * scale, region[1]))
        tiles.append(tile)
    tiles[1].paste((0, 0, 0, 0), (16 * scale, split, 32 * scale, art.height))
    tiles[2].paste((0, 0, 0, 0), (32 * scale, split, 48 * scale, art.height))
    return tiles


def terrain_diamond(scale: int, *, overlap: int = 0) -> Image.Image:
    from PIL import Image, ImageDraw

    half = CELL_HEIGHT * scale
    margin = overlap * scale
    mask = Image.new("L", (2 * half, half + 2 * margin))
    draw = ImageDraw.Draw(mask)
    for row in range(-margin, half + margin):
        # A vertical pixel of overlap covers two horizontal pixels on these slopes.
        inset = max(0, abs(2 * row + 1 - half) - 3 * margin)
        draw.line((inset, row + margin, 2 * half - 1 - inset, row + margin), fill=255)
    return mask


def landmark_tiles(art: Image.Image, kind: int, *, scale: int = 1) -> list[Image.Image]:
    assert art.size == (WIDTH * scale, HEIGHT * scale), art.size
    x0 = WIDTH // 2 - CELL_HEIGHT
    y0 = ORIGIN_Y - GRID_SIZE[kind] * 16
    return split_map_strips(art, landmark_strips(kind), x0, y0, scale)


def split_map_strips(art: Image.Image, strips: list[Strip], x0: int, y0: int, scale: int) -> list[Image.Image]:
    from PIL import Image, ImageChops

    width = 2 * CELL_HEIGHT * scale
    diamond = terrain_diamond(scale, overlap=1).crop((0, 0, width, (CELL_HEIGHT + 1) * scale))
    tiles = []
    for strip in strips:
        left = (x0 + strip.left) * scale
        top = (y0 + strip.top) * scale
        tile = art.crop((left, top, left + width, top + strip.height * scale))
        keep = Image.new("L", tile.size)
        first = strip.overhang * scale
        keep.paste(255, (first, 0, first + strip.width * scale, tile.height))
        # Every map cell draws its terrain before its sprite, including foreground cells.
        # Keep the complete ground diamond as well as this strip's raised silhouette.
        keep.paste(255, (0, (strip.lift - 1) * scale), diamond)
        tile.putalpha(ImageChops.multiply(tile.getchannel("A"), keep))
        tiles.append(tile)
    return tiles
