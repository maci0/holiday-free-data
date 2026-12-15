"""Paint the airfield plan and project it onto the native tile footprints."""
from pathlib import Path
from random import Random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from art_export import save_gallery
from terrain_art import MATERIAL_COLORS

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
TERMINAL_BASE = 38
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
    plane = Image.blend(plane, Image.new("RGBA", plane.size, MATERIAL_COLORS[1]), .61)
    draw = ImageDraw.Draw(plane)
    random = Random(tier)

    def grain(samples: int) -> Image.Image:
        grid = (width * samples, rows * samples)
        return Image.frombytes("L", grid, random.randbytes(grid[0] * grid[1])).resize(
            plane.size, Image.Resampling.BICUBIC
        )

    aggregate = Image.blend(Image.blend(grain(4), grain(23), .55), grain(110), .35)
    gravel = ImageOps.colorize(aggregate, "#7f7356", "#bead83", "#a4916b")
    asphalt = ImageOps.colorize(aggregate, "#44494a", "#6a716f", "#565c5c")
    taxi = ImageOps.colorize(aggregate, "#60655d", "#898a81", "#747971")
    concrete = ImageOps.colorize(aggregate, "#a39a88", "#d3cab3", "#b8af9b")

    def rectangle(bounds: tuple[float, float, float, float], fill: str) -> None:
        draw.rectangle(tuple(round(value * CELL) for value in bounds), fill=fill)

    def pave(bounds: tuple[float, float, float, float], material: Image.Image) -> None:
        x0, y0, x1, y1 = (round(value * CELL) for value in bounds)
        box = (x0, y0, x1 + 1, y1 + 1)
        plane.paste(material.crop(box), box)

    near, far, inset = (
        (.18, .98, .17), (.52, 1.60, .30), (.15, .91, .18),
        (.24, 1.40, .26), (.27, 1.48, .24), (.30, 1.66, .30),
    )[tier]
    center = (near + far) / 2
    mown = Image.new("L", plane.size)
    mowing = ImageDraw.Draw(mown)
    for y in range(round((far + .16) * CELL), round((rows - .24) * CELL), round(.31 * CELL)):
        mowing.rectangle((round(.15 * CELL), y, round((width - .15) * CELL), y + round(.15 * CELL)), fill=28)
    plane.paste("#b6b968", (0, 0, *plane.size), mown.filter(ImageFilter.GaussianBlur(.035 * CELL)))

    pave((inset-.07, near-.06, width-inset+.07, far+.10), gravel)
    rectangle((inset, near, width-inset, far), "#454c4c")
    pave((inset+.025, near+.05, width-inset-.025, far-.05), asphalt)
    for i in range(1, width * 2):
        u = i / 2
        rectangle((u, near+.05, u+.006, far-.05), "#4b5150")
        for v in (near-.04, far+.04):
            rectangle((u-.035, v-.032, u+.035, v+.032), "#674d33")
            rectangle((u-.027, v-.04, u+.027, v+.009), "#fff2a8")

    rubber = Image.new("L", plane.size)
    streaks = ImageDraw.Draw(rubber)
    for end, direction in ((inset + .28, 1), (width - inset - .28, -1)):
        for side in (-1, 1):
            for _ in range(14):
                start = end + direction * random.uniform(0, .39)
                stop = start + direction * random.uniform(.12, .42)
                y = center + side * random.uniform(.065, .125)
                bounds = (min(start, stop), y, max(start, stop), y + random.uniform(.007, .024))
                streaks.ellipse(tuple(round(value * CELL) for value in bounds), fill=random.randint(68, 160))
    plane.paste("#252b2c", (0, 0, *plane.size), rubber.filter(ImageFilter.GaussianBlur(.008 * CELL)))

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
    pave((stand-.25, far-.06, stand+.25, rows-.29), taxi)
    apron_left, apron_top, apron_right = stand-.71, rows-.86, stand+.47
    if tier >= 3:
        taxiway = rows - 1.07
        stand_width = (1.15, 1.4, 1.85)[tier-3]
        apron_left, apron_top, apron_right = stand-stand_width, rows-.90, stand+stand_width
        pave((inset+.36, taxiway-.14, width-inset-.36, taxiway+.14), taxi)
        for edge in (inset+.51, width-inset-.51):
            pave((edge-.12, far, edge+.12, taxiway), taxi)
        rectangle((inset+.51, taxiway-.015, width-inset-.51, taxiway+.015), "#ebbc63")
        for edge in (inset+.51, width-inset-.51):
            rectangle((edge-.015, far+.02, edge+.015, taxiway), "#ebbc63")
    pave((apron_left, apron_top, apron_right, rows-.16), concrete)
    for i in range(1, int((apron_right - apron_left) / .25) + 1):
        u = apron_left + .25 * i
        rectangle((u, apron_top, u+.010, rows-.16), "#9c9280")
    for y in (rows-.69, rows-.44):
        rectangle((apron_left, y, apron_right, y+.011), "#9c9280")
    rectangle((apron_left, rows-.17, apron_right, rows-.16), "#938979")
    centerline_end = rows - (1.21 if tier >= 3 else .58)
    rectangle((stand-.019, far+.10, stand+.019, centerline_end), "#e5bc6d")
    if tier >= 3:
        for gate in range(-1, 2):
            offset = stand + gate * .64
            rectangle((offset-.015, rows-.87, offset+.015, rows-.48), "#f0ca79")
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


def paint_terminal_shadow(plan: Image.Image, terminal: Image.Image, stand: tuple[int, int]) -> Image.Image:
    alpha = terminal.getchannel("A")
    left = CELL - terminal.width // 2
    base = (TERMINAL_BASE - SURFACE_LIFT) * SCALE
    shadows = []
    for skew, rise, softness, opacity in ((.56, .28, 1.0, .34), (.09, .19, .35, .43)):
        # Squash the silhouette to the ground, with taller features casting farther right.
        shadow = alpha.transform(
            (3 * CELL, CELL), Image.Transform.AFFINE,
            (1, skew / rise, -left - base * skew / rise, 0, 1 / rise, terminal.height - base / rise),
            Image.Resampling.BICUBIC,
        ).filter(ImageFilter.GaussianBlur(softness * SCALE))
        shadows.append(shadow.point(lambda value: round(value * opacity)))

    col, row = stand
    # Paint in plan coordinates so shadows can cross tile seams.
    shadow = ImageChops.lighter(*shadows).transform(
        plan.size, Image.Transform.AFFINE,
        (1, -1, (row - col + 1) * CELL, .5, .5, -(row + col) * CELL / 2),
        Image.Resampling.BICUBIC,
    )
    return Image.composite(Image.new("RGBA", plan.size, "#283129"), plan, shadow)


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
        Image.Resampling.BICUBIC, fillcolor=MATERIAL_COLORS[1],
    )
    ground.putalpha(ground_mask)
    tile.alpha_composite(ground, (0, SURFACE_LIFT*SCALE))
    return tile


def airport_tiles(art: Path, *, master_tiles: bool = False, scale: int = 1) -> list[tuple[int, int, Image.Image]]:
    with Image.open(art / "grass.webp") as source:
        turf = source.convert("RGB")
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
        plan = paint_terminal_shadow(plan, terminal, stand)
        width, rows = plan.width // CELL, plan.height // CELL
        preview_size = ((width+rows)*CELL, (width+rows)*CELL//2 + SURFACE_LIFT*SCALE)
        preview = Image.new("RGBA", preview_size) if not master_tiles and scale == 1 else None
        for row in range(rows):
            for col in range(width):
                tile = surface_tile(plan, col, row, ground_mask)
                if (col, row) == stand:
                    tile.alpha_composite(terminal, ((tile.width-terminal.width)//2, TERMINAL_BASE*SCALE-terminal.height))
                x, y = airfield_atlas_position(kind, row*width+col)
                if master_tiles:
                    tiles.append((x, y, tile))
                else:
                    if preview is not None:
                        preview.alpha_composite(tile, ((rows-1-row+col)*CELL, (row+col)*CELL//2))
                    tiles.append((x, y, tile.resize((64 * scale, SURFACE_TILE_HEIGHT * scale), Image.Resampling.LANCZOS)))
        if preview is not None:
            previews.append(preview)
    if not previews:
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
    save_gallery(gallery, art / "airfield-layouts.webp")
    return tiles
