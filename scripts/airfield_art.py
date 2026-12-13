"""Paint the airfield plan and project it onto the native tile footprints."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

AIRFIELD_TIERS = (
    (3, 2, (40, 41, 81, 82)),
    (4, 3, (42, 43)),
    (4, 2, (44, 45, 83, 84)),
    (6, 3, (46, 47)),
    (5, 3, (48, 49, 85, 86)),
    (7, 5, (50, 51)),
)
AIRFIELD_SPRITES = tuple(kind for _, _, kinds in AIRFIELD_TIERS for kind in kinds)
SURFACE_TILE_HEIGHT = 48
SURFACE_LIFT = 16
STARTER_SLOTS = {40: 0, 41: 6, 42: 12, 43: 24, 81: 36, 82: 42}
AIRFIELD_FIRST_SLOT = {}
frame_count = 48
for columns, rows, kinds in AIRFIELD_TIERS[2:]:
    for kind in kinds:
        AIRFIELD_FIRST_SLOT[kind] = frame_count
        frame_count += columns * rows
AIRFIELD_ATLAS_HEIGHT = 624 + (frame_count - 48 + 4) // 5 * SURFACE_TILE_HEIGHT
SCALE = 8
CELL = 32 * SCALE


def airfield_atlas_position(kind: int, frame: int) -> tuple[int, int]:
    if kind in AIRFIELD_FIRST_SLOT:
        slot = AIRFIELD_FIRST_SLOT[kind] + frame - 48
        return slot % 5 * 128, 624 + slot // 5 * SURFACE_TILE_HEIGHT
    slot = STARTER_SLOTS[kind] + frame
    if slot < 36:
        return 256 + slot % 3 * 128, slot // 3 * SURFACE_TILE_HEIGHT
    slot -= 36
    return slot % 2 * 128, 320 + slot // 2 * SURFACE_TILE_HEIGHT


def paint_plane(width: int, rows: int, texture: Image.Image, tier: int) -> Image.Image:
    plane = ImageOps.fit(texture, (width * CELL, rows * CELL), Image.Resampling.LANCZOS).convert("RGBA")
    plane = Image.blend(plane, Image.new("RGBA", plane.size, "#829e54"), .68)
    draw = ImageDraw.Draw(plane)

    def rectangle(bounds: tuple[float, float, float, float], fill: str) -> None:
        draw.rectangle(tuple(round(value * CELL) for value in bounds), fill=fill)

    near, far, inset = (
        (.18, .98, .17), (.52, 1.60, .30), (.15, .91, .18),
        (.24, 1.40, .26), (.27, 1.48, .24), (.30, 1.66, .30),
    )[tier]
    center = (near + far) / 2
    rectangle((inset-.07, near-.06, width-inset+.07, far+.10), "#b09d70")
    rectangle((inset, near, width-inset, far), "#424d50")
    rectangle((inset+.03, near+.08, width-inset-.03, far-.08), "#535c5d")
    for i in range(1, width * 2):
        u = i / 2
        rectangle((u, near+.08, u+.008, far-.08), "#424949")
        for v in (near-.04, far+.04):
            rectangle((u-.035, v-.032, u+.035, v+.032), "#674d33")
            rectangle((u-.027, v-.04, u+.027, v+.009), "#fff2a8")
    for offset in (-.115, .075):
        for u in (inset+.30, width-inset-.93):
            rectangle((u, center+offset, u+.63, center+offset+.04), "#41494b")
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
    stand_width = .47
    if tier >= 3:
        taxiway = rows - 1.07
        stand_width = (1.15, 1.4, 1.85)[tier-3]
        rectangle((inset+.36, taxiway-.14, width-inset-.36, taxiway+.14), "#777c72")
        for edge in (inset+.51, width-inset-.51):
            rectangle((edge-.12, far, edge+.12, taxiway), "#777c72")
        rectangle((stand-stand_width, rows-.90, stand+stand_width, rows-.16), "#b3a68b")
        rectangle((inset+.51, taxiway-.015, width-inset-.51, taxiway+.015), "#ebbc63")
        for edge in (inset+.51, width-inset-.51):
            rectangle((edge-.015, far+.02, edge+.015, taxiway), "#ebbc63")
        for gate in range(-1, 2):
            offset = stand + gate * .64
            rectangle((offset-.015, rows-.87, offset+.015, rows-.48), "#f0ca79")
    for i in range(-int(stand_width*4), int(stand_width*4)+1):
        u = stand + .25*i + .09
        rectangle((u, rows-.86, u+.012, rows-.17), "#968e7e")
    for y in (rows-.69, rows-.44, rows-.20):
        rectangle((stand-stand_width, y, stand+stand_width, y+.012), "#948973")
    # Red and white boundary boards flank the approaches.
    for x in (inset*.5, width-inset*.5):
        for i in range(5):
            y = center + (i-2)*.086
            rectangle((x-.043, y, x+.043, y+.086), "#b94732" if i % 2 == 0 else "#fff4d3")
    return plane


def terminal_sprite(cutout: Image.Image, width: int = 45, height: int = 26) -> Image.Image:
    bounds = cutout.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
    assert bounds is not None
    return ImageOps.contain(cutout.crop(bounds), (width * SCALE, height * SCALE), Image.Resampling.LANCZOS)


def surface_mask(overlap: int = 0) -> Image.Image:
    ground_mask = Image.new("L", (64 * SCALE, CELL))
    draw = ImageDraw.Draw(ground_mask)
    for y in range(CELL):
        inset = max(0, abs(2*y + 1 - CELL) - overlap)
        draw.line((inset, y, 2*CELL-1-inset, y), fill=255)
    return ground_mask


def surface_tile(plan: Image.Image, col: int, row: int, ground_mask: Image.Image) -> Image.Image:
    tile = Image.new("RGBA", (64*SCALE, SURFACE_TILE_HEIGHT*SCALE))
    ground = plan.transform(
        ground_mask.size, Image.Transform.AFFINE,
        (.5, 1., (col-.5)*CELL, -.5, 1., (row+.5)*CELL),
        Image.Resampling.BICUBIC, fillcolor="#829e54",
    )
    ground.putalpha(ground_mask)
    tile.alpha_composite(ground, (0, SURFACE_LIFT*SCALE))
    return tile


def airport_tiles(art: Path, *, master_tiles: bool = False) -> list[tuple[int, int, Image.Image]]:
    with Image.open(art / "terrain-materials.webp") as source:
        band = source.width / 5
        turf = source.crop((round(band) + 9, 0, round(2 * band)-9, source.height)).convert("RGB")

    with Image.open(art / "airfield-terminals.webp") as source:
        half = source.height // 2
        terminals = [terminal_sprite(source.crop((0, y, source.width, y+half)).convert("RGBA"))
                     for y in (0, half)]
    with Image.open(art / "airport-terminals.webp") as source:
        cell_width, cell_height = source.width // 2, source.height // 2
        for index, (width, height) in enumerate(((48, 26), (54, 30), (58, 32), (60, 36))):
            x, y = index % 2 * cell_width, index // 2 * cell_height
            terminals.append(terminal_sprite(
                source.crop((x, y, x+cell_width, y+cell_height)).convert("RGBA"), width, height
            ))
    ground_mask = surface_mask(SCALE)
    rotations = (None, Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270)
    tiles = []
    previews = []
    layouts = [
        (kind, turn, tier, width, rows)
        for tier, (width, rows, kinds) in enumerate(AIRFIELD_TIERS)
        for kind, turn in zip(kinds, (0, 3, 2, 1))
    ]
    plans = [paint_plane(width, rows, turf, tier)
             for tier, (width, rows, _) in enumerate(AIRFIELD_TIERS)]
    for kind, turn, tier, base_width, base_rows in layouts:
        plan = plans[tier]
        terminal = terminals[tier]
        stands = ((base_width//2, base_rows-1), (base_rows-1, base_width-1-base_width//2),
                  (base_width-1-base_width//2, 0), (0, base_width//2))
        stand = stands[turn]
        rotation = rotations[turn]
        if rotation is not None:
            plan = plan.transpose(rotation)
        if turn % 2:
            terminal = ImageOps.mirror(terminal)
        width, rows = plan.width // CELL, plan.height // CELL
        preview_size = ((width+rows)*CELL, (width+rows)*CELL//2 + SURFACE_LIFT*SCALE)
        preview = None if master_tiles else Image.new("RGBA", preview_size)
        for row in range(rows):
            for col in range(width):
                tile = surface_tile(plan, col, row, ground_mask)
                if (col, row) == stand:
                    tile.alpha_composite(terminal, ((tile.width-terminal.width)//2, 38*SCALE-terminal.height))
                x, y = airfield_atlas_position(kind, row*width+col)
                if preview is None:
                    tiles.append((x, y, tile))
                else:
                    preview.alpha_composite(tile, ((rows-1-row+col)*CELL, (row+col)*CELL//2))
                    tiles.append((x, y, tile.resize((64, SURFACE_TILE_HEIGHT), Image.Resampling.LANCZOS)))
        if preview is not None:
            previews.append(preview)
    if master_tiles:
        return tiles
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
