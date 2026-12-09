"""Cut out landscape ornaments and project continuous garden plans."""
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageOps

from airfield_art import CELL, SCALE, SURFACE_LIFT, SURFACE_TILE_HEIGHT, surface_mask, surface_tile
from commercial_art import sized_cutouts
from sports_art import SPORTS_ATLAS_HEIGHT

LANDSCAPE_CUTOUTS = {76: 0, 77: 1, 78: 5, 87: 9}
LANDSCAPE_SQUARES = (77, 78)
PARK_SLOTS = {79: 10, 80: 19}
LANDSCAPE_ATLAS_HEIGHT = SPORTS_ATLAS_HEIGHT + 14 * 64


def landscape_position(kind: int, frame: int) -> tuple[int, int]:
    slot = (LANDSCAPE_CUTOUTS | PARK_SLOTS)[kind] + frame
    return slot % 2 * 128, SPORTS_ATLAS_HEIGHT + slot // 2 * 64


def garden_plan(kind: int, turf: Image.Image) -> Image.Image:
    texture = ImageOps.fit(turf, (3*CELL, 3*CELL), Image.Resampling.LANCZOS)
    plan = Image.blend(texture, Image.new("RGBA", texture.size, "#73934f"), .70)
    draw = ImageDraw.Draw(plan)

    def rect(x: float, y: float, width: float, height: float) -> tuple[int, int, int, int]:
        return round(x*CELL), round(y*CELL), round((x+width)*CELL), round((y+height)*CELL)

    draw.rounded_rectangle(rect(.12,.12,2.76,2.76), radius=44, outline="#d5b88a", width=27)
    sand = "#debe8e"
    if kind == 79:
        draw.rectangle(rect(.16,1.40,2.68,.20), fill=sand)
        draw.rectangle(rect(1.40,.16,.20,2.68), fill=sand)
        for x in (.25,1.68):
            for y in (.25,1.68):
                draw.rounded_rectangle(rect(x,y,1.06,1.06), radius=23, fill="#547339",
                                       outline="#9ab462", width=10)
                draw.rounded_rectangle(rect(x+.12,y+.12,.82,.82), radius=15,
                                       fill="#80a45d", outline="#a9be73", width=5)
                rng = random.Random(f"{x},{y}")
                for _ in range(162):
                    fx = x+.19+rng.random()*.68
                    fy = y+.19+rng.random()*.68
                    draw.ellipse(rect(fx,fy,.032,.032), fill=rng.choice(("#d77a84","#edb57b","#f3d8a1")))
        draw.ellipse(rect(1.18,1.18,.64,.64), fill="#f0d7aa")
        draw.ellipse(rect(1.24,1.24,.52,.52), fill="#4298ac", outline="#b8ded2", width=9)
    else:
        draw.line(((.19*CELL,1.5*CELL),(.72*CELL,1.85*CELL),(1.15*CELL,2.42*CELL),
                   (2.03*CELL,2.43*CELL),(2.8*CELL,2.12*CELL)), fill=sand, width=38, joint="curve")
        draw.ellipse(rect(.59,.57,1.78,1.43), fill="#d3c899")
        draw.ellipse(rect(.64,.62,1.68,1.33), fill="#427f91")
        draw.ellipse(rect(.70,.67,1.57,1.18), fill="#58a2ad")
        for x,y in ((.82,.94),(1.24,.81),(1.62,1.15),(1.1,1.44),(1.72,1.62)):
            draw.rounded_rectangle(rect(x,y,.39,.023), radius=3, fill="#79bfd0")
        draw.rectangle(rect(1.91,1.68,.13,.63), fill="#916b49")
        for y in (1.76,1.89,2.02,2.15,2.28):
            draw.rectangle(rect(1.91,y,.13,.013), fill="#c89e64")
        for x,y in ((.32,.36),(.56,2.36),(2.42,.42),(2.44,1.30),(1.97,2.64),(.28,2.04)):
            draw.ellipse(rect(x,y,.29,.23), fill="#54783b")
            draw.ellipse(rect(x+.025,y+.025,.18,.125), fill="#93ab62")
    return plan


def landscape_artwork(art: Path) -> tuple[dict[int, Image.Image], list[tuple[int, int, Image.Image]]]:
    with Image.open(art / "terrain-materials.webp") as image:
        band = image.width / 5
        turf = image.crop((round(band)+9, 0, round(2*band)-9, image.height)).convert("RGBA")
    with Image.open(art / "landscape-features.webp") as image:
        ornaments = image.convert("RGBA")
    with Image.open(art / "sports-facilities.webp") as image:
        sports = image.convert("RGBA")
    park_width = 6 * CELL
    park_height = 3 * CELL + SURFACE_LIFT*SCALE
    width = max(2*park_width, ornaments.width, sports.width)
    gallery = Image.new("RGBA", (width, sports.height + ornaments.height + park_height))
    gallery.alpha_composite(sports, ((width-sports.width)//2, 0))
    gallery.alpha_composite(ornaments, ((width-ornaments.width)//2, sports.height))
    mask = surface_mask()
    tiles = []
    for index, kind in enumerate(PARK_SLOTS):
        plan = garden_plan(kind, turf)
        for row in range(3):
            for col in range(3):
                tile = surface_tile(plan, col, row, mask)
                gallery.alpha_composite(tile, (index*park_width + (2-row+col)*CELL,
                                              sports.height + ornaments.height + (row+col)*CELL//2))
                x,y = landscape_position(kind, row*3+col)
                tiles.append((x,y,tile.resize((64,SURFACE_TILE_HEIGHT),Image.Resampling.LANCZOS)))
    gallery.save(art / "sports-landscaping.webp", lossless=True)
    return sized_cutouts(ornaments, LANDSCAPE_CUTOUTS, LANDSCAPE_SQUARES, 2), tiles
