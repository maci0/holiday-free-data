"""Render the legacy airfield and port sheet with its original frame rectangles."""

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

from airfield_art import AIRFIELD_SPRITES, SCALE, airfield_atlas_position, airport_tiles, surface_mask

LAYOUT = json.loads((Path(__file__).resolve().parents[1] / "data/flight-layout.json").read_text())


def harbor_tile(kind: int, frame: int, width: int, height: int) -> Image.Image:
    tile = Image.new("RGBA", (width * SCALE, height * SCALE))
    draw = ImageDraw.Draw(tile)
    hull = "#456f78"
    deck = "#cba476"
    light = "#e5cca1"
    depth = 1 if frame % 2 else 0

    def point(u: int, v: int, z: int = 0) -> tuple[int, int]:
        dx = (u - v) * width / 64
        if (kind - 88) % 2:
            dx = -dx
        return (round((width / 2 + dx) * SCALE),
                round((height - 15 + (u + v) * .235 - z) * SCALE))

    def plane(corners: tuple[tuple[int, int, int], ...], color: str) -> None:
        draw.polygon([point(*corner) for corner in corners], fill=color)

    plane(((0,-31,0),(31,0,0),(0,31,0),(-31,0,0)), hull)
    for row in (-16, 2, 19):
        draw.line((point(row-8, -4, 1), point(row+5, 0, 1)), fill="#70a1a4", width=SCALE//2)
    near = -25 + 4 * depth
    far = 25 - 6 * depth
    plane(((near,-14,2),(far,-14,2),(far,12,2),(near,12,2)), "#78664f")
    plane(((near,-14,4),(far,-14,4),(far,12,4),(near,12,4)), deck)
    for u in range(near + 5, far, 7):
        draw.line((point(u,-14,4), point(u,12,4)), fill="#9c794f", width=SCALE//2)
    for u,v in ((near+1,-12),(near+1,10),(far-2,10)):
        draw.line((point(u,v,3), point(u,v,8)), fill="#655241", width=SCALE)

    if height >= 37:
        roof = ("#8a563c", "#558078", "#687b92", "#467b83", "#576c8c")[(kind-88)//4]
        top = min(28, height - 24)
        plane(((-23,-13,5),(-5,-13,5),(-5,-13,top),(-23,-13,top)), "#a9a796")
        plane(((-5,-13,5),(-5,7,5),(-5,7,top),(-5,-13,top)), light)
        plane(((-24,-15,top),(-3,-15,top),(-3,8,top),(-24,8,top)), roof)
        for v in (-9,-1):
            plane(((-5,v,top-8),(-5,v+5,top-8),(-5,v+5,top-3),(-5,v,top-3)), "#375561")
    return tile


def control_tower(tile: Image.Image, tall: bool) -> None:
    center, base = (tile.width // SCALE) // 2, (tile.height // SCALE) - 14
    top = max(12, base - (31 if tall else 23))
    draw = ImageDraw.Draw(tile)

    def face(points: tuple[tuple[int, int], ...], color: str) -> None:
        draw.polygon([((center + u) * SCALE, v * SCALE) for u,v in points], fill=color)

    face(((-4,top+5),(1,top+7),(1,base+2),(-4,base)), "#c5cbb8")
    face(((1,top+7),(5,top+4),(5,base),(1,base+2)), "#839c96")
    face(((-10,top-4),(1,top),(1,top+7),(-10,top+3)), "#46676d")
    face(((1,top),(10,top-4),(10,top+3),(1,top+7)), "#1d4754")
    face(((-11,top-4),(-2,top-8),(11,top-4),(1,top+1)), "#b79166")
    face(((-7,top-1),(-3,top),(-3,top+3),(-7,top+2)), "#b7d6d3")
    face(((3,top+1),(7,top-1),(7,top+2),(3,top+4)), "#8db5b2")
    draw.line((center*SCALE,(top-8)*SCALE,center*SCALE,(top-11)*SCALE),
              fill="#d4ba91", width=SCALE)


def flight_sheets(art: Path, size: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    airports = {(x,y): tile for x,y,tile in airport_tiles(art, master_tiles=True)}
    ground_alpha = surface_mask()
    artwork: list[tuple[int, int, int, int, Image.Image]] = []
    silhouettes: dict[tuple[int, int], Image.Image] = {}

    for height, width, x, y, mx, my, kind, frame in LAYOUT:
        target = (width * SCALE, height * SCALE)
        if kind in AIRFIELD_SPRITES:
            tile = airports[airfield_atlas_position(kind, frame)]
            if height == 32:
                tile = tile.crop((0, tile.height-ground_alpha.height, tile.width, tile.height))
                tile.putalpha(ground_alpha)
            else:
                tile = tile.crop(tile.getbbox())
            tile = ImageOps.pad(tile, target, Image.Resampling.LANCZOS,
                                color=(0,0,0,0), centering=(.5,1.))
            if height >= 44 and (width == 32 or frame % 3 == 0):
                control_tower(tile, height > 48)
        else:
            tile = harbor_tile(kind, frame, width, height)
        mask = tile.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
        if (mx,my) in silhouettes:
            mask = ImageChops.darker(silhouettes[mx,my], mask)
        silhouettes[mx,my] = mask
        artwork.append((x,y,mx,my,tile))

    master = Image.new("RGB", (size[0]*SCALE,size[1]*SCALE))
    native = Image.new("RGB", size)
    for (mx,my), silhouette in silhouettes.items():
        master.paste(ImageOps.invert(silhouette).convert("RGB"), (mx*SCALE,my*SCALE))
        mask = silhouette.resize((silhouette.width//SCALE,silhouette.height//SCALE), Image.Resampling.BOX)
        mask = mask.point(lambda value: 255 if value >= 128 else 0)
        native.paste(ImageOps.invert(mask).convert("RGB"), (mx,my))
    for x,y,mx,my,tile in artwork:
        silhouette = silhouettes[mx,my]
        master.paste(tile.convert("RGB"), (x*SCALE,y*SCALE), silhouette)
        size = (tile.width//SCALE,tile.height//SCALE)
        mask = ImageOps.invert(native.crop((mx,my,mx+size[0],my+size[1])).convert("L"))
        native.paste(tile.convert("RGB").resize(size, Image.Resampling.LANCZOS), (x,y), mask)
    return native, master
