"""Pack multi-tile buildings and auction landmarks into native sprite frames."""

from PIL import Image

from news_media import AUCTION_LANDMARKS

SCALE = 8
HEIGHT = 112
CELL_HEIGHT = 32
EMPTY_LARGE_FRAMES = (2, 5, 6, 7, 8)
ROW_LENGTH = 5
FIRST_Y = 872
KINDS = tuple(AUCTION_LANDMARKS)
FRAME_COUNTS = {
    kind: 9 if kind in (60, 108) else 1 if kind == 110 else 4 for kind in KINDS
}
ATLAS_HEIGHT = (
    FIRST_Y + (sum(FRAME_COUNTS.values()) + ROW_LENGTH - 1) // ROW_LENGTH * HEIGHT
)

def landmark(master: Image.Image, kind: int) -> Image.Image:
    width, height = 128 * SCALE, HEIGHT * SCALE
    row, column = divmod(KINDS.index(kind), 3)
    left, top = column * width, row * height
    inset = width // 4 if kind == 110 else 0
    return master.crop((left + inset, top, left + width - inset, top + height))


def atlas_position(kind: int, frame: int) -> tuple[int, int]:
    index = KINDS.index(kind)
    slot = sum(FRAME_COUNTS[k] for k in KINDS[:index]) + frame
    return slot % ROW_LENGTH * 128, FIRST_Y + slot // ROW_LENGTH * HEIGHT


def square_building_tiles(art: Image.Image) -> list[Image.Image]:
    # The front cell redraws its ground before the sprite, including a one-pixel overlap.
    split = art.height - CELL_HEIGHT - 1
    bounds = (
        (48, 0, 80, split),
        (80, 0, 128, art.height),
        (0, 0, 48, art.height),
        (32, split, 96, art.height),
    )
    tiles = []
    for region, origin in zip(bounds, (32, 64, 0, 32), strict=True):
        tile = Image.new("RGBA", (64, art.height))
        tile.paste(art.crop(region), (region[0] - origin, region[1]))
        tiles.append(tile)
    tiles[1].paste((0, 0, 0, 0), (16, split, 32, art.height))
    tiles[2].paste((0, 0, 0, 0), (32, split, 48, art.height))
    return tiles


def landmark_tiles(master: Image.Image, kind: int) -> list[Image.Image]:
    art = master.resize((master.width // SCALE, HEIGHT), Image.Resampling.LANCZOS)
    if kind == 110:
        return [art]
    tiles = square_building_tiles(art)
    if FRAME_COUNTS[kind] == 4:
        return tiles
    # Both large landmarks occupy nine map cells. Keep terrain visible beyond the plinth.
    blank = Image.new("RGBA", (64, HEIGHT))
    rendered = iter(tiles)
    return [
        blank if frame in EMPTY_LARGE_FRAMES else next(rendered) for frame in range(9)
    ]
