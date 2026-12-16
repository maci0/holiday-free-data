"""Paint the airfield plan and project it onto the native tile footprints."""
from pathlib import Path
from random import Random

from art_export import save_gallery
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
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
TOWER_BASE = 34
# Native tower cells, with shoulder offsets on the redesigned runway plan.
# Kind 45 uses the next turf cell because the terminal occupies its native cell.
CONTROL_TOWERS = {
    40: (2, 0, -.40), 41: (0, 2, 0), 81: (2, 1, -.40), 82: (1, 2, 0),
    44: (2, 0, -.41), 45: (0, 3, 0), 83: (2, 1, -.41), 84: (1, 2, 0),
    48: (3, 0, -.37), 49: (0, 3, 0), 85: (3, 1, .23), 86: (1, 3, .23),
}
TOWER_BOUNDS = {0: (20, 28), 2: (21, 31), 4: (28, 36)}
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
    verge = ("#777946", "#81834d", "#71834e", MATERIAL_COLORS[1], "#6e8050", "#537557")[tier]
    plane = Image.blend(plane, Image.new("RGBA", plane.size, verge), .56)
    draw = ImageDraw.Draw(plane)
    random = Random(tier)

    def grain(samples: int) -> Image.Image:
        grid = (width * samples, rows * samples)
        return Image.frombytes("L", grid, random.randbytes(grid[0] * grid[1])).resize(
            plane.size, Image.Resampling.BICUBIC
        )

    aggregate = Image.blend(Image.blend(grain(4), grain(24), .54), grain(108), .27)

    def material(colors: tuple[str, str, str]) -> Image.Image:
        return ImageOps.colorize(aggregate, *colors)

    gravel = material(("#72674b", "#ccbc94", "#a99b73"))
    taxi = material(("#444b49", "#869088", "#646c65"))
    concrete = material(("#8d8b81", "#e5dbc5", "#bcb3a2"))
    runway = material((
        ("#735032", "#dbb273", "#b48554"),
        ("#675a4c", "#dcd6b6", "#b3ac8c"),
        ("#4a4941", "#989184", "#716c60"),
        ("#2d3438", "#68777a", "#444f54"),
        ("#797b72", "#d9d4c3", "#aaa798"),
        ("#252f39", "#697982", "#455563"),
    )[tier])

    def rectangle(bounds: tuple[float, float, float, float], fill: str) -> None:
        draw.rectangle(tuple(round(value * CELL) for value in bounds), fill=fill)

    def oval(x: float, y: float, radius: float, fill: str) -> None:
        draw.ellipse(tuple(round(v * CELL) for v in (x-radius, y-radius, x+radius, y+radius)), fill=fill)

    def pave(bounds: tuple[float, float, float, float], surface: Image.Image) -> None:
        x0, y0, x1, y1 = (round(value * CELL) for value in bounds)
        box = (x0, y0, x1 + 1, y1 + 1)
        plane.paste(surface.crop(box), box)

    near, far, inset = (
        (.18, .98, .17), (.52, 1.60, .30), (.15, .91, .18),
        (.24, 1.40, .26), (.27, 1.48, .24), (.30, 1.66, .30),
    )[tier]
    center = (near + far) / 2
    stand = width // 2 + .5

    mown = Image.new("L", plane.size)
    mowing = ImageDraw.Draw(mown)
    for y in range(round((far + .16) * CELL), round((rows - .24) * CELL), round(.31 * CELL)):
        mowing.rectangle((round(.15 * CELL), y, round((width - .15) * CELL), y + round(.15 * CELL)), fill=38)
    plane.paste("#b6b968", (0, 0, *plane.size), mown.filter(ImageFilter.GaussianBlur(.035 * CELL)))

    if tier < 2:
        # Native approach axis inside a softly worn, irregular shoulder.
        shoulder = Image.new("L", plane.size)
        mask = ImageDraw.Draw(shoulder)
        start, stop = inset - .05, width - inset + .05
        edges = [(start+(stop-start)*i/35, near+random.uniform(-.065, .033)) for i in range(36)]
        edges.extend((start+(stop-start)*i/35, far+random.uniform(-.03, .06)) for i in reversed(range(36)))
        mask.polygon([(round(x*CELL), round(y*CELL)) for x, y in edges], fill=255)
        plane.paste(runway, (0, 0), shoulder.filter(ImageFilter.GaussianBlur(.035*CELL)))
        tracks = Image.new("L", plane.size)
        ruts = ImageDraw.Draw(tracks)
        for side in (-1, 1):
            for i in range(width * 8):
                x = inset+.14 + (width - 2*inset - .31)*i/(width*8)
                y = center + side * (.115 + random.uniform(-.013, .013))
                ruts.ellipse(tuple(round(v*CELL) for v in (
                    x, y-.022, min(x+.19, width-inset), y+.026,
                )), fill=random.randint(90, 168))
        plane.paste("#786344" if tier == 0 else "#7d7664", (0, 0, *plane.size),
                    tracks.filter(ImageFilter.GaussianBlur(.021*CELL)))
        for _ in range(92 + 22*tier):
            x = random.uniform(inset, width-inset)
            y = random.uniform(near+.04, far-.04)
            oval(x, y, random.uniform(.003, .016), random.choice(("#907855", "#cab68e", "#b99e73")))
        for x in (inset+.08, width-inset-.08):
            for y in (near+.065, far-.065):
                rectangle((x-.042, y-.048, x+.042, y+.048), "#f3ddad" if tier == 0 else "#fbf6da")
        if tier == 1:
            for x in (.64, 1.35, 2.04, 2.74, 3.43):
                for y in (near+.04, far-.04):
                    oval(x, y, .030, "#e9e1cc")
        pave((stand-.14, far-.04, stand+.14, rows-.38), gravel)
        apron = (stand-.52, rows-.73, stand+.41, rows-.18)
        pave(apron, runway if tier == 0 else gravel)
        rectangle((stand-.34, rows-.28, stand+.34, rows-.245), "#ac8e61")
        return plane

    pave((inset-.07, near-.06, width-inset+.07, far+.10), gravel)
    rectangle((inset, near, width-inset, far), "#3f4544")
    pave((inset+.025, near+.045, width-inset-.025, far-.045), runway)

    if tier == 2:
        for i in range(12):
            x = random.uniform(inset+.1, width-inset-.43)
            y = random.uniform(near+.05, far-.20)
            rectangle((x, y, x+random.uniform(.12,.34), y+random.uniform(.05,.13)), "#626059")
    elif tier == 4:
        for i in range(1, width * 3):
            x = i / 3
            rectangle((x, near+.045, x+.012, far-.045), "#858276")
            rectangle((x+.012, near+.045, x+.024, far-.045), "#bdb8a6")
        for y in (center-.23, center+.23):
            rectangle((inset+.04, y, width-inset-.04, y+.013), "#87857a")
    elif tier == 5:
        for y in (near+.082, far-.101):
            rectangle((inset+.04, y, width-inset-.04, y+.021), "#82949a")
        for i in range(11):
            for end, direction in ((inset+.31, 1), (width-inset-.31, -1)):
                x = end + i*.055*direction
                rectangle((x, near+.17, x+.013, far-.17), "#566471")

    marks = ("", "", "#d2c5a8", "#e4e8db", "#eee8d7", "#f3f3ed")[tier]
    edge = "#b7c2bc" if tier <= 3 else "#e5ddc7"
    if tier >= 3:
        for y in (near+.045, far-.075):
            rectangle((inset+.065, y, width-inset-.065, y+.027), edge)
    for i in range(2, width * 3 - 2):
        x = i / 3
        length = .104 if tier == 2 else .15
        rectangle((x, center-.020, x+length, center+.020), marks)

    paint_count = (2, 4, 4, 6)[tier-2]
    for end in (inset+.09, width-inset-.24):
        for i in range(paint_count):
            y = near+.12+i*(far-near-.22)/paint_count
            rectangle((end, y, end+.15, y+.055), marks)
    if tier >= 4:
        for x in (inset+.58, width-inset-.81):
            for y in (center-.245, center+.19):
                rectangle((x, y, x+.23, y+.068), marks)
        if tier == 5:
            for x in (inset+1.0, width-inset-1.16):
                for y in (center-.23, center+.18):
                    rectangle((x, y, x+.13, y+.057), marks)

    for i in range(1, width * (3 if tier == 5 else 2)):
        x = i / (3 if tier == 5 else 2)
        for y in (near-.028, far+.035):
            oval(x, y, .032, "#544e3d")
            oval(x, y, .023, "#f9d990" if tier <= 3 else "#ffefc4")
    if tier >= 3:
        for x in (inset+.018, width-inset-.018):
            for i in range(4 if tier <= 4 else 6):
                y = near+.12+i*(far-near-.22)/(3 if tier <= 4 else 5)
                oval(x, y, .028, "#ad4332" if x > width/2 else "#ace3ab")

    pave((stand-.25, far-.06, stand+.25, rows-.29), taxi)
    apron_left, apron_top, apron_right = stand-.71, rows-.86, stand+.47
    if tier >= 3:
        taxiway = rows - 1.07
        stand_width = (1.15, 1.4, 1.85)[tier-3]
        apron_left, apron_top, apron_right = stand-stand_width, rows-.90, stand+stand_width
        pave((inset+.36, taxiway-.14, width-inset-.36, taxiway+.14), taxi)
        for x in (inset+.51, width-inset-.51):
            pave((x-.12, far, x+.12, taxiway), taxi)
            rectangle((x-.015, far+.02, x+.015, taxiway), "#e8bc64")
        rectangle((inset+.51, taxiway-.015, width-inset-.51, taxiway+.015), "#e8bc64")
        if tier >= 4:
            for i in range(2, width*3-2):
                for y in (taxiway-.116, taxiway+.116):
                    oval(i/3, y, .023, "#8bced9")
    pave((apron_left, apron_top, apron_right, rows-.16), concrete)
    for i in range(1, int((apron_right - apron_left) / .29) + 1):
        x = apron_left + .29 * i
        rectangle((x, apron_top, x+.010, rows-.16), "#958b7d")
    for y in (rows-.69, rows-.44):
        rectangle((apron_left, y, apron_right, y+.011), "#958b7d")
    rectangle((apron_left, rows-.17, apron_right, rows-.16), "#8b8274")
    centerline_end = rows - (1.21 if tier >= 3 else .58)
    rectangle((stand-.020, far+.10, stand+.020, centerline_end), "#edbd68")
    if tier >= 3:
        for gate in range(-1, 2):
            x = stand + gate * .64
            rectangle((x-.015, rows-.87, x+.015, rows-.48), "#f5d381")
            if tier >= 4:
                rectangle((x-.12, rows-.83, x+.12, rows-.80), "#efe5d2")
        if tier == 5:
            for x in (apron_left+.17, apron_right-.36):
                rectangle((x, rows-.46, x+.19, rows-.26), "#82867f")
                rectangle((x+.023, rows-.43, x+.17, rows-.29), "#b34e3c")
                rectangle((x+.035, rows-.418, x+.145, rows-.31), "#d9aa7e")
    return plane


def terminal_sprite(cutout: Image.Image, width: int = 45, height: int = 26) -> Image.Image:
    bounds = cutout.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
    assert bounds is not None
    return ImageOps.contain(cutout.crop(bounds), (width * SCALE, height * SCALE), Image.Resampling.LANCZOS)


def paint_terminal_shadow(plan: Image.Image, terminal: Image.Image, stand: tuple[int, int],
                          offset: tuple[int, int] = (0, 0)) -> Image.Image:
    alpha = terminal.getchannel("A")
    left = CELL - terminal.width // 2 + offset[0]
    base = (TERMINAL_BASE - SURFACE_LIFT) * SCALE + offset[1]
    shadows = []
    for skew, rise, softness, opacity in ((.56, .28, 1.0, .34), (.09, .19, .35, .43)):
        # Squash the silhouette to the ground, with taller features casting farther right.
        shadow = alpha.transform(
            (3 * CELL, CELL), Image.Transform.AFFINE,
            (1, skew / rise, -left - base * skew / rise, 0, 1 / rise, terminal.height - base / rise),
            Image.Resampling.BICUBIC,
        ).filter(ImageFilter.GaussianBlur(softness * SCALE))
        shadows.append(shadow.point(lambda value, opacity=opacity: round(value * opacity)))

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
    towers = {}
    if not master_tiles:
        with Image.open(art / "airfield-towers.webp") as source:
            cell_width = source.width // 3
            for index, tier in enumerate(TOWER_BOUNDS):
                x = index * cell_width
                towers[tier] = source.crop((x, 0, x + cell_width, source.height)).convert("RGBA")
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
        tower = None
        tower_stand = None
        offset = (0, 0)
        if towers and kind in CONTROL_TOWERS:
            col, row, verge = CONTROL_TOWERS[kind]
            tower_stand = col, row
            shift_x, shift_y = ((-1, .5), (1, .5), (1, -.5), (-1, -.5))[turn]
            offset = round(verge * shift_x * CELL), round(verge * shift_y * CELL) + (TOWER_BASE - TERMINAL_BASE) * SCALE
            max_width, max_height = TOWER_BOUNDS[tier]
            tower = terminal_sprite(towers[tier], max_width, min(max_height, TERMINAL_BASE + offset[1] // SCALE - 1))
            if turn % 2:
                tower = ImageOps.mirror(tower)
            plan = paint_terminal_shadow(plan, tower, tower_stand, offset)
        width, rows = plan.width // CELL, plan.height // CELL
        preview_size = ((width+rows)*CELL, (width+rows)*CELL//2 + SURFACE_LIFT*SCALE)
        preview = Image.new("RGBA", preview_size) if not master_tiles and scale == 1 else None
        for row in range(rows):
            for col in range(width):
                tile = surface_tile(plan, col, row, ground_mask)
                if (col, row) == stand:
                    tile.alpha_composite(terminal, ((tile.width-terminal.width)//2, TERMINAL_BASE*SCALE-terminal.height))
                if tower is not None and (col, row) == tower_stand:
                    tile.alpha_composite(tower, ((tile.width-tower.width)//2+offset[0],
                                                 TERMINAL_BASE*SCALE-tower.height+offset[1]))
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
