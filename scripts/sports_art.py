"""Split the prerendered grounds along the game's isometric tile boundaries."""
from PIL import Image, ImageDraw

from airfield_art import SCALE, SURFACE_LIFT, SURFACE_TILE_HEIGHT

OLD_PARK = 8
SPORTS_GROUPS = ((6, 7, 9, 58, OLD_PARK), (64, 65))
SPORTS_SLOTS = {6: 0, 7: 1, 9: 2, 58: 3, 64: 4, 65: 8, OLD_PARK: 12}
SPORTS_ATLAS_HEIGHT = 336 + 6 * SURFACE_TILE_HEIGHT


def sports_position(kind: int, frame: int) -> tuple[int, int]:
    if kind == OLD_PARK:
        return 0, 256
    slot = SPORTS_SLOTS[kind] + frame
    return slot % 2 * 128, 336 + slot // 2 * SURFACE_TILE_HEIGHT


def facility_tiles(sheet: Image.Image, size: int, index: int, count: int, *, scale: int = 1) -> list[Image.Image]:
    width, height = 64 * size, 32 * size + SURFACE_LIFT
    left = (sheet.width // SCALE - width * count) // 2 + width * index
    top = sum(32 * n + SURFACE_LIFT for n in range(1, size))
    region = (left * SCALE, top * SCALE, (left + width) * SCALE, (top + height) * SCALE)
    sprite = sheet.crop(region).resize((width * scale, height * scale), Image.Resampling.LANCZOS)
    tiles = []
    for row in range(size):
        for col in range(size):
            x, y = (size - 1 - row + col) * 32 * scale, (row + col) * 16 * scale
            tile = sprite.crop((x, y, x + 64 * scale, y + SURFACE_TILE_HEIGHT * scale))
            mask = Image.new("L", tile.size)
            draw = ImageDraw.Draw(mask)
            # Preserve raised silhouettes above the two back edges.
            alpha = tile.getchannel("A")
            if col == 0:
                mask.paste(alpha.crop((0, 0, 32 * scale, 32 * scale)), (0, 0))
            if row == 0:
                mask.paste(alpha.crop((32 * scale, 0, 64 * scale, 32 * scale)), (32 * scale, 0))
            for line in range(32 * scale):
                # Match the one-pixel terrain overlap only on shared edges.
                inset = abs(2 * line + 1 - 32 * scale)
                left_edge = col > 0 if line < 16 * scale else row < size - 1
                right_edge = row > 0 if line < 16 * scale else col < size - 1
                draw.line((inset - left_edge * scale, SURFACE_LIFT * scale + line,
                           64 * scale - 1 - inset + right_edge * scale, SURFACE_LIFT * scale + line), fill=255)
            tile.putalpha(mask)
            tiles.append(tile)
    return tiles
