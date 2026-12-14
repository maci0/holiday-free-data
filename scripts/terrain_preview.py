"""Arrange matching game-size terrain sprites and their full-resolution artwork."""
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont, ImageOps, ImageStat

from terrain_art import (
    GROUND_TILES, MATERIAL_COLORS, RECTANGLES, RIVERS, RIVER_START, ROADS, SLOPES,
    SLOPE_CORNERS, WATER, WIDTH, land_material, light_grass, route_overlay, water_tile,
)

TERRAIN_ATLASES = {"GFXGROUN", "GFXGROU2", "GFXGROU3"}
TERRAIN_MASTER = "terrain-tiles.webp"
MASTER_SCALE = 8
WATER_TILES = tuple(terrain * SLOPES + 16 for terrain in WATER)
GROUND_SAMPLES = (0, SLOPES + 4, SLOPES + 8, SLOPES + 10, 3 * SLOPES + 8)
SECTIONS = (
    ("Roads", tuple((tile, str(tile - GROUND_TILES + 1)) for tile in range(GROUND_TILES, RIVER_START))),
    ("Rivers", tuple((RIVER_START + index, str(index + 1)) for index in range(len(RIVERS)))),
    ("Water", tuple(zip(WATER_TILES, ("Shallow", "Deep"), strict=True))),
    ("Land slopes", tuple(zip(GROUND_SAMPLES, ("Sand", "Grass", "Grass", "Grass", "Basalt"), strict=True))),
)


def gallery_layout() -> tuple[tuple[int, int], list[tuple[str, int]], list[tuple[int, str, int, int]]]:
    columns, gap = 5, 10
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
    scale = MASTER_SCALE
    materials = {terrain: land_material(art, terrain) for terrain in (0, 1, 3)}
    backgrounds: dict[tuple[int, int], Image.Image] = {}

    def render(tile: int) -> Image.Image:
        route = ()
        river = tile >= RIVER_START
        if river:
            slope, terrain, route = RIVERS[tile - RIVER_START]
        elif tile >= GROUND_TILES:
            terrain = 1
            slope, route = ROADS[tile - GROUND_TILES]
        else:
            terrain, slope = divmod(tile, SLOPES)
        left, right, bottom = SLOPE_CORNERS[slope]
        size = WIDTH * scale, bottom * scale
        if (terrain, slope) not in backgrounds:
            if terrain in WATER:
                color = water_tile(art / "terrain-materials.webp", terrain, slope, scale=scale)
            else:
                source = ImageOps.fit(materials[terrain], size, Image.Resampling.LANCZOS)
                tint = ImageColor.getrgb(MATERIAL_COLORS[terrain])
                color = Image.merge("RGB", [
                    band.point([round(base + .8 * (value - mean)) for value in range(256)])
                    for band, base, mean in zip(source.split(), tint, ImageStat.Stat(source).mean, strict=True)
                ])
                light = light_grass(Image.new("RGB", (WIDTH, bottom), (128, 128, 128)), slope)
                color = ImageChops.add(color, light.resize(size, Image.Resampling.BICUBIC), offset=-128)
            backgrounds[terrain, slope] = color
        color = backgrounds[terrain, slope].copy()
        if route:
            route_overlay(color, slope, route, river)
        shape = Image.new("L", size)
        ImageDraw.Draw(shape).polygon(((WIDTH * scale // 2, 0), (size[0] - 1, right * scale),
                                       (WIDTH * scale // 2, size[1] - 1), (0, left * scale)), fill=255)
        color.putalpha(shape)
        return color

    return gallery(render, scale)
