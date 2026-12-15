"""Render the legacy airfield and port sheet with its original frame rectangles."""

import json
from pathlib import Path

from PIL import Image, ImageOps

from airfield_art import AIRFIELD_SPRITES, SCALE, airfield_atlas_position, airport_tiles, surface_mask, terminal_sprite

LAYOUT = json.loads((Path(__file__).resolve().parents[1] / "data/flight-layout.json").read_text())


def flight_sheets(art: Path, size: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    airports = {(x,y): tile for x,y,tile in airport_tiles(art, master_tiles=True)}
    with Image.open(art / "port-renders.webp") as ports:
        assert ports.size == (8192, 3072) and ports.mode == "RGBA"
        models = [ports.crop((x, y, x+2048, y+1536)) for y in (0, 1536) for x in range(0, 8192, 2048)]
    ground_alpha = surface_mask()
    with Image.open(art / "terrain-materials.webp") as sea:
        water = ImageOps.fit(sea.crop((624, 0, 912, sea.height)), (62*SCALE, 32*SCALE),
                             Image.Resampling.LANCZOS).convert("RGBA")
    artwork: list[tuple[int, int, int, int, Image.Image]] = []
    silhouettes: dict[tuple[int, int], Image.Image] = {}

    for height, width, x, y, mx, my, kind, frame in LAYOUT:
        target = (width * SCALE, height * SCALE)
        if kind in AIRFIELD_SPRITES:
            tile = airports[airfield_atlas_position(kind, frame)]
            if height == 32:
                tile = tile.crop((0, tile.height-ground_alpha.height, tile.width, tile.height))
            else:
                tile = tile.crop(tile.getbbox())
            tile = ImageOps.pad(tile, target, Image.Resampling.LANCZOS,
                                color=(0,0,0,0), centering=(.5,1.))
            if height >= 44 and (width == 32 or frame % 3 == 0):
                tower = terminal_sprite(models[7 if height > 48 else 6], 23, height-13)
                tile.alpha_composite(tower, ((tile.width-tower.width)//2, tile.height-12*SCALE-tower.height))
        else:
            assert 88 <= kind <= 104
            index = (kind-88)//4 if height >= 37 else 5
            pier = terminal_sprite(models[index], width, 24 if height == 32 else height)
            if kind % 2:
                pier = ImageOps.mirror(pier)
            tile = water.copy() if height == 32 else Image.new("RGBA", target)
            tile.alpha_composite(pier, ((tile.width-pier.width)//2, (tile.height-pier.height)//2))
        if height == 32:
            # Four piers share the runway mask. Keep the entire ground diamond opaque.
            tile.putalpha(ImageOps.pad(ground_alpha, target, centering=(.5, 1.)))
        mask = tile.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
        shared = silhouettes.setdefault((mx,my), mask)
        assert shared.tobytes() == mask.tobytes(), (kind, frame)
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


def flight_sheet_hd2(master: Image.Image) -> Image.Image:
    """Sample each flight frame and mask from the 8× master into a 2× RGB atlas."""
    sheet = Image.new("RGB", (2 * (master.width // SCALE), 2 * (master.height // SCALE)))
    for height, width, x, y, mx, my, _, _ in LAYOUT:
        target = (2 * width, 2 * height)
        mask = master.crop((mx * SCALE, my * SCALE, (mx + width) * SCALE, (my + height) * SCALE))
        alpha = ImageOps.invert(mask.convert("L"))
        # Ground frames meet on native diamond edges.
        mask_size = (width, height) if height == 32 else target
        shape = alpha.resize(mask_size, Image.Resampling.BOX).point(lambda value: 255 if value >= 128 else 0)
        shape = shape.resize(target, Image.Resampling.NEAREST)
        tile = master.crop((x * SCALE, y * SCALE, (x + width) * SCALE, (y + height) * SCALE))
        tile.putalpha(alpha)
        color = tile.resize(target, Image.Resampling.LANCZOS).convert("RGB")
        sheet.paste(ImageOps.invert(shape), (2 * mx, 2 * my))
        sheet.paste(color, (2 * x, 2 * y), shape)
    return sheet
