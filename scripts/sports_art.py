"""Paint sports facilities and assemble their native isometric tiles."""
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageOps

from airfield_art import SURFACE_LIFT, SURFACE_TILE_HEIGHT, CELL, SCALE, surface_mask, surface_tile

SPORTS_SLOTS = {6: 0, 7: 1, 9: 2, 58: 3, 64: 4, 65: 8}
SPORTS_ATLAS_HEIGHT = 336 + 6 * SURFACE_TILE_HEIGHT


def sports_position(kind: int, frame: int) -> tuple[int, int]:
    slot = SPORTS_SLOTS[kind] + frame
    return slot % 2 * 128, 336 + slot // 2 * SURFACE_TILE_HEIGHT


def sports_plan(kind: int, size: int, ground: Image.Image) -> Image.Image:
    dimensions = (size * CELL, size * CELL)
    texture = ImageOps.fit(ground, dimensions, Image.Resampling.LANCZOS)
    plan = Image.blend(texture, Image.new("RGBA", dimensions, "#d7b47d" if kind == 58 else "#849c5c"), .74)
    draw = ImageDraw.Draw(plan)

    def box(x: float, y: float, w: float, h: float) -> tuple[int, int, int, int]:
        return round(x*CELL), round(y*CELL), round((x+w)*CELL), round((y+h)*CELL)

    def court(x: float, y: float, w: float, h: float, fill: str, sidelines: bool) -> None:
        draw.rounded_rectangle(box(x-.04, y-.04, w+.08, h+.08), radius=6, fill="#b9a781")
        draw.rectangle(box(x, y, w, h), fill=fill)
        draw.rectangle(box(x+.055, y+.06, w-.11, h-.12), outline="#fff5d5", width=4)
        draw.rectangle(box(x+w/2-.007, y+.035, .014, h-.07), fill="#fff5d5")
        if sidelines:
            for service_line in (.24, w-.24):
                draw.rectangle(box(x+service_line, y+.055, .012, h-.11), fill="#fff5d5")
            draw.rectangle(box(x+.24, y+h/2, w-.48, .012), fill="#fff5d5")

    def pool(x: float, y: float, w: float, h: float) -> None:
        draw.rounded_rectangle(box(x-.065, y-.065, w+.13, h+.13), radius=15, fill="#d7be92")
        draw.rounded_rectangle(box(x, y, w, h), radius=12, fill="#2295ae", outline="#e5f2d6", width=6)
        for lane in range(1, 4):
            draw.rectangle(box(x+.09, y+h*lane/4, w-.18, .012), fill="#85d9d5")
        for ripple in range(8):
            draw.rectangle(box(x+.14+.035*(ripple%3), y+.09+h*ripple/10, .10, .012), fill="#b9e8ce")

    rng = random.Random(kind)
    flecks = ("#c8a674", "#e0c08d", "#d9b883") if kind == 58 else ("#789353", "#91a76a", "#9aab70")
    for _ in range(size * 2800):
        x, y = rng.randrange(plan.width), rng.randrange(plan.height)
        draw.point((x, y), fill=rng.choice(flecks))
    if kind == 6:
        court(.12, .22, .76, .55, "#ae6043", True)
    elif kind == 7:
        pool(.16, .23, .67, .53)
    elif kind == 9:
        court(.12, .22, .76, .55, "#50766e", False)
        draw.rectangle(box(.16, .67, .68, .14), fill="#ddd0a2")
        draw.rectangle(box(.18, .71, .59, .066), fill="#bb946f")
    elif kind == 58:
        court(.13, .24, .74, .52, "#b78955", False)
    elif kind == 64:
        pool(.13, .23, 1.32, .70)
        pool(1.17, 1.22, .60, .51)
        draw.rounded_rectangle(box(.15, 1.14, .73, .60), radius=10, fill="#cabe9a")
        for x in (.26, .46, .66):
            draw.rectangle(box(x, 1.29, .10, .32), fill="#e8e0b8")
            draw.rectangle(box(x, 1.36, .10, .11), fill="#527e8b")
    else:
        court(.12, .28, 1.71, .56, "#526f92", True)
        court(.12, 1.17, 1.71, .56, "#6b8455", True)
        for x in (.21, .57, .93, 1.29):
            draw.rectangle(box(x, .94, .29, .11), fill="#ddc99c")
    return plan


def sports_tiles(art: Path) -> list[tuple[int, int, Image.Image]]:
    mask = surface_mask()
    with Image.open(art / "terrain-materials.webp") as image:
        band = image.width / 5
        sand = image.crop((9, 0, round(band)-9, image.height)).convert("RGBA")
        turf = image.crop((round(band)+9, 0, round(2*band)-9, image.height)).convert("RGBA")
    gallery = Image.new("RGBA", (4 * CELL * 2, 7 * CELL))
    tiles = []
    for index, kind in enumerate(SPORTS_SLOTS):
        size = 2 if kind in (64, 65) else 1
        plan = sports_plan(kind, size, sand if kind == 58 else turf)
        left = index % 2 * 4 * CELL + (2-size)*CELL
        top = index // 2 * 2 * CELL + SURFACE_LIFT*SCALE
        for row in range(size):
            for col in range(size):
                tile = surface_tile(plan, col, row, mask)
                if kind == 9:
                    draw = ImageDraw.Draw(tile)
                    roof = ((9, 29), (25, 22), (44, 31), (27, 38))
                    for x, y in roof[1:]:
                        draw.line((x*SCALE, y*SCALE, x*SCALE, (y+6)*SCALE), fill="#e2cd9c", width=10)
                    draw.polygon([(x*SCALE, (y-2)*SCALE) for x, y in roof], fill="#ad624b")
                    draw.line(((17*SCALE, 24*SCALE), (36*SCALE, 33*SCALE)), fill="#e39a71", width=12)
                gallery.alpha_composite(tile, (left + (size-1-row+col)*CELL, top + (row+col)*CELL//2))
                x, y = sports_position(kind, row*size+col)
                tiles.append((x, y, tile.resize((64, SURFACE_TILE_HEIGHT), Image.Resampling.LANCZOS)))
    gallery.save(art / "sports-facilities.webp", lossless=True)
    return tiles
