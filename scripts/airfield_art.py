"""Paint the airfield plan and project it onto the native tile footprints."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

AIRFIELD_SPRITES = (40, 41, 42, 43, 81, 82)
AIRFIELD_TILE_HEIGHT = 48
AIRFIELD_LIFT = 16
AIRFIELD_FIRST_SLOT = {40: 0, 41: 6, 42: 12, 43: 24, 81: 36, 82: 42}
SCALE = 8
CELL = 32 * SCALE


def airfield_atlas_position(kind: int, frame: int) -> tuple[int, int]:
    slot = AIRFIELD_FIRST_SLOT[kind] + frame
    if slot < 36:
        return 256 + slot % 3 * 128, slot // 3 * AIRFIELD_TILE_HEIGHT
    slot -= 36
    return slot % 2 * 128, 320 + slot // 2 * AIRFIELD_TILE_HEIGHT


def paint_plane(width: int, rows: int, texture: Image.Image) -> Image.Image:
    plane = ImageOps.fit(texture, (width * CELL, rows * CELL), Image.Resampling.LANCZOS).convert("RGBA")
    plane = Image.blend(plane, Image.new("RGBA", plane.size, "#829e54"), .68)
    draw = ImageDraw.Draw(plane)

    def rectangle(bounds: tuple[float, float, float, float], fill: str) -> None:
        draw.rectangle(tuple(round(value * CELL) for value in bounds), fill=fill)

    near, far, inset = (.52, 1.60, .30) if rows == 3 else (.18, .98, .17)
    center = (near + far) / 2
    rectangle((inset-.07, near-.06, width-inset+.07, far+.10), "#b09d70")
    rectangle((inset, near, width-inset, far), "#4b5555")
    rectangle((inset+.06, near+.03, width-inset-.06, near+.06), "#c9d0c4")
    rectangle((inset+.06, far-.06, width-inset-.06, far-.03), "#c9d0c4")
    for dash in range(2, width * 3 - 2):
        start = dash / 3
        rectangle((start, center-.022, start+.14, center+.022), "#e9dfbd")
    for end in (inset+.08, width-inset-.24):
        for index in range(4):
            stripe = near+.10 + index * (far-near-.13)/4
            rectangle((end, stripe, end+.16, stripe+.052), "#eee5cc")
    stand = width // 2 + .5
    rectangle((stand-.25, far-.06, stand+.25, rows-.29), "#7b7e71")
    rectangle((stand-.71, rows-.86, stand+.47, rows-.16), "#b3a68b")
    rectangle((stand-.022, far+.10, stand+.022, rows-.58), "#e0bb69")
    return plane


def terminal_sprite(cutout: Image.Image) -> Image.Image:
    bounds = cutout.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
    assert bounds is not None
    return ImageOps.contain(cutout.crop(bounds), (45 * SCALE, 26 * SCALE), Image.Resampling.LANCZOS)


def airport_tiles(art: Path) -> list[tuple[int, int, Image.Image]]:
    with Image.open(art / "terrain-materials.webp") as source:
        band = source.width / 5
        turf = source.crop((round(band) + 9, 0, round(2 * band)-9, source.height)).convert("RGB")
    plans = [paint_plane(3, 2, turf), paint_plane(4, 3, turf)]
    with Image.open(art / "airfield-terminals.webp") as source:
        half = source.height // 2
        terminals = [terminal_sprite(source.crop((0, y, source.width, y+half)).convert("RGBA"))
                     for y in (0, half)]
    facings = (0, 3, 0, 3, 2, 1)
    rotations = (None, Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270)
    ground_mask = Image.new("L", (64 * SCALE, CELL))
    ImageDraw.Draw(ground_mask).polygon(
        ((32*SCALE, 0), (64*SCALE-1, 16*SCALE), (32*SCALE, 32*SCALE-1), (0, 16*SCALE)), fill=255
    )
    tiles = []
    previews = []
    for kind, turn in zip(AIRFIELD_SPRITES, facings, strict=True):
        coastal = int(kind in (42, 43))
        plan = plans[coastal]
        terminal = terminals[coastal]
        base_width, base_rows = plan.width // CELL, plan.height // CELL
        stands = ((base_width//2, base_rows-1), (base_rows-1, base_width-1-base_width//2),
                  (base_width-1-base_width//2, 0), (0, base_width//2))
        stand = stands[turn]
        rotation = rotations[turn]
        if rotation is not None:
            plan = plan.transpose(rotation)
        if turn % 2:
            terminal = ImageOps.mirror(terminal)
        width, rows = plan.width // CELL, plan.height // CELL
        preview = Image.new("RGBA", ((width+rows)*CELL, (width+rows)*CELL//2 + AIRFIELD_LIFT*SCALE))
        for row in range(rows):
            for col in range(width):
                tile = Image.new("RGBA", (64*SCALE, AIRFIELD_TILE_HEIGHT*SCALE))
                ground = plan.transform(
                    ground_mask.size, Image.Transform.AFFINE,
                    (.5, 1., (col-.5)*CELL, -.5, 1., (row+.5)*CELL),
                    Image.Resampling.BICUBIC,
                )
                ground.putalpha(ground_mask)
                tile.alpha_composite(ground, (0, AIRFIELD_LIFT*SCALE))
                if (col, row) == stand:
                    tile.alpha_composite(terminal, ((tile.width-terminal.width)//2, 38*SCALE-terminal.height))
                preview.alpha_composite(tile, ((rows-1-row+col)*CELL, (row+col)*CELL//2))
                x, y = airfield_atlas_position(kind, row*width+col)
                tiles.append((x, y, tile.resize((64, AIRFIELD_TILE_HEIGHT), Image.Resampling.LANCZOS)))
        previews.append(preview)
    width = max(image.width for image in previews)
    height = sum(max(previews[i].height, previews[i+1].height) for i in range(0, len(previews), 2))
    gallery = Image.new("RGBA", (2*width, height))
    top = 0
    for i in range(0, len(previews), 2):
        left, right = previews[i:i+2]
        gallery.alpha_composite(left, ((width-left.width)//2, top))
        gallery.alpha_composite(right, (width+(width-right.width)//2, top))
        top += max(left.height, right.height)
    gallery.save(art / "airfield-layouts.webp", lossless=True)
    return tiles
