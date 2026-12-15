"""Arrange matching game-size terrain sprites and their full-resolution artwork."""
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from terrain_art import GROUND_SLOTS, RECTANGLES, RIVERS, RIVER_START, ROAD_FRAMES, WIDTH, frames, terrain_sprite

TERRAIN_ATLASES = {"GFXGROUN", "GFXGROU2", "GFXGROU3"}
TERRAIN_MASTER = "terrain-tiles.webp"
MASTER_SCALE = 8


def ground_samples(material: int) -> tuple[tuple[int, str], ...]:
    tiles = []
    for terrain, slope, count, _ in sorted(frames(), key=lambda frame: (frame[1] != 16, frame[1])):
        if terrain == material:
            name = "Flat" if slope == 16 else f"Slope {slope}"
            for variant in range(count):
                label = f"{name} · {variant + 1}" if count > 1 else name
                tiles.append((GROUND_SLOTS[terrain, slope, variant], label))
    return tuple(tiles)


SECTIONS = (
    *((heading, ground_samples(terrain)) for terrain, heading in
      enumerate(("Sand", "Grass", "Shallow water and shore", "Terrain transitions", "Deep water"))),
    *((heading, tuple((tile, str(road + 1)) for tile, (bank, road) in ROAD_FRAMES.items() if bank == terrain))
      for terrain, heading in ((1, "Roads on grass"), (0, "Roads on sand"), (3, "Roads on transition slopes"))),
    ("Rivers and springs", tuple((RIVER_START + index, str(index + 1)) for index in range(len(RIVERS)))),
)


def gallery_layout() -> tuple[tuple[int, int], list[tuple[str, int]], list[tuple[int, str, int, int]]]:
    columns, gap = 10, 10
    top = gap
    headings = []
    sprites = []
    for heading, tiles in SECTIONS:
        headings.append((heading, top))
        top += 21
        for start in range(0, len(tiles), columns):
            row = tiles[start:start + columns]
            height = max(RECTANGLES[tile][0] for tile, _ in row)
            for col, (tile, label) in enumerate(row):
                sprites.append((tile, label, gap + col * (WIDTH + gap), top + height - RECTANGLES[tile][0]))
            top += height + 21
    return ((WIDTH + gap) * columns + gap, top), headings, sprites


def gallery(render: Callable[[int], Image.Image], scale: int) -> Image.Image:
    (width, height), headings, sprites = gallery_layout()
    image = Image.new("RGBA", (width * scale, height * scale))
    draw = ImageDraw.Draw(image)
    heading = ImageFont.truetype("DejaVuSans-Bold.ttf", 13 * scale)
    caption = ImageFont.truetype("DejaVuSans.ttf", 10 * scale)
    for text, y in headings:
        draw.text((10 * scale, y * scale), text, "#28453a", font=heading, anchor="lt")
    for tile, label, x, y in sprites:
        image.paste(render(tile), (x * scale, y * scale))
        draw.text(((x + WIDTH // 2) * scale, (y + RECTANGLES[tile][0] + 3) * scale),
                  label, "#28453a", font=caption, anchor="mt")
    return image


def terrain_preview(atlas: Image.Image) -> Image.Image:
    def render(tile: int) -> Image.Image:
        height, x, y, width, mx, my = RECTANGLES[tile]
        color = atlas.crop((x, y, x + width, y + height)).convert("RGBA")
        mask = atlas.crop((mx, my, mx + width, my + height)).convert("L")
        color.putalpha(ImageOps.invert(mask))
        return color

    return gallery(render, 1)


def terrain_master(art: Path) -> Image.Image:
    def render(tile: int) -> Image.Image:
        sprite, shape, _ = terrain_sprite(art / "terrain-materials.webp", tile, MASTER_SCALE)
        color = sprite.convert("RGBA")
        color.putalpha(shape)
        return color

    return gallery(render, MASTER_SCALE)
