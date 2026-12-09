"""Draw terrain textures and their paired Win16 mask rectangles."""
from collections.abc import Iterable
from math import ceil, cos, exp, floor, hypot, pi, sqrt
from pathlib import Path
from random import Random

from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageStat

WIDTH = 64
SLOPES = 19
MATERIAL_COLORS = ("#e4bf81", "#829e54", "#55a4aa", "#8a8752", "#2f657f")
WATER = (2, 4)
# Caustic wavelengths in cycles per pixel, line width in standard deviations, phase seed, and colour spread.
RIPPLE_BAND = (.045, .13)
RIPPLE_WIDTH = .2
RIPPLE_SEED = 1996
RIPPLE_SPREAD = 1.5


def ripples(height: int) -> Image.Image:
    """Return caustic lines that repeat on the flat tile lattice (64, 0), (32, 16).

    Lines follow the zero crossings of a sum of waves. Every wave vector
    (m / 64, (2n - m) / 32) is on the reciprocal lattice, so neighbouring
    water tiles continue each other's lines.
    """
    phases = Random(RIPPLE_SEED)
    waves = [(m, n, 1 / size, phases.uniform(0, 2 * pi))
             for m in range(9) for n in range(-8, 9)
             if (m, n) > (0, 0) and RIPPLE_BAND[0] <= (size := hypot(m / 64, (2 * n - m) / 32)) <= RIPPLE_BAND[1]]
    deviation = sqrt(sum(amplitude ** 2 for _, _, amplitude, _ in waves) / 2)
    image = Image.new("L", (WIDTH, height))
    image.putdata([
        round(255 * exp(-(sum(amplitude * cos(2 * pi * (m * x / 64 + (2 * n - m) * y / 32) + phase)
                              for m, n, amplitude, phase in waves) / deviation / RIPPLE_WIDTH) ** 2))
        for y in range(height) for x in range(WIDTH)
    ])
    return image



def frames() -> list[tuple[int, int, int, int]]:
    rows = []
    first = 0
    for terrain in range(len(MATERIAL_COLORS)):
        for slope in range(SLOPES):
            count = 1
            if terrain < 2:
                count = 4 if slope == 16 else 2
            elif terrain == 3 and 8 <= slope <= 11:
                count = 2
            rows.append((terrain,slope,count,first))
            first += count
    return rows


# Projected left and right corners and exclusive bottom from the Win16 slope geometry.
SLOPE_CORNERS = (
    (16,25,41), (7,16,23), (16,7,23), (25,16,41), (25,25,41),
    (7,16,32), (16,16,23), (16,7,32), (25,25,50), (7,25,32),
    (7,7,14), (25,7,32), (16,16,41), (16,25,32), (7,7,23),
    (25,16,32), (16,16,32), (25,25,32), (7,7,32),
)
GROUND_TILES = len(MATERIAL_COLORS) * SLOPES
# Cardinal order is +Y, +X, -Y, -X.
ROADS = (
    (16, (0, 2)), (16, (1, 3)),
    (16, (0, 2, 3)), (16, (0, 1, 3)), (16, (0, 1, 2)), (16, (1, 2, 3)),
    (16, (0, 1, 2, 3)), (16, (2, 3)), (16, (0, 3)), (16, (0, 1)), (16, (1, 2)),
    (0, (1, 3)), (1, (0, 2)), (2, (1, 3)), (3, (0, 2)),
)
RIVER_START = GROUND_TILES + len(ROADS)
# Each river row gives a slope, bank material and connected edges.
RIVERS = (
    (16, 0, (0, 2)), (16, 0, (1, 3)), (16, 1, (0, 2)), (16, 1, (1, 3)),
    (16, 0, (0, 2)), (16, 1, (0, 2)), (16, 0, (1, 3)), (16, 1, (1, 3)),
    (16, 0, (0, 3)), (16, 1, (0, 3)), (16, 0, (2, 3)), (16, 1, (2, 3)),
    (16, 0, (1, 2)), (16, 1, (1, 2)), (16, 0, (0, 1)), (16, 1, (0, 1)),
    *((slope, material, edges)
      for slope, edges in ((0, (1, 3)), (1, (0, 2)), (2, (1, 3)), (3, (0, 2)))
      for material in (0, 1, 3)),
    (0, 2, (1, 3)), (1, 2, (0, 2)), (2, 2, (1, 3)), (3, 2, (0, 2)),
    *((16, 1, edges) for direction in range(4)
      for edges in ((direction,), (direction, (direction + 2) % 4))),
)
INDICATORS = RIVER_START + len(RIVERS)


def layout() -> dict[int, tuple[int, int, int, int, int, int]]:
    heights = [bottom for _, _, bottom in SLOPE_CORNERS] * len(MATERIAL_COLORS)
    tops = [0] * 14
    result = {}
    paired = list(enumerate(heights)) + [(INDICATORS + slot, 10) for slot in range(19)]
    for tile, height in sorted(paired, key=lambda item: item[1], reverse=True):
        column = min(range(0, len(tops), 2), key=tops.__getitem__)
        x, y = column * WIDTH, tops[column]
        result[tile] = (height, x, y, WIDTH, x + WIDTH, y)
        tops[column] += height
        tops[column + 1] += height
    routes = [(GROUND_TILES + i, slope) for i, (slope, _) in enumerate(ROADS)]
    routes.extend((RIVER_START + i, slope) for i, (slope, _, _) in enumerate(RIVERS))
    for tile, slope in sorted(routes, key=lambda item: heights[item[1]], reverse=True):
        column = tops.index(min(tops))
        height = heights[slope]
        x, y = column * WIDTH, tops[column]
        mx, my = result[slope][4:6]
        result[tile] = (height, x, y, WIDTH, mx, my)
        tops[column] += height
    assert max(tops) <= 610, tops
    return result


RECTANGLES = layout()


def fields(rows: Iterable[Iterable[int]]) -> list[str]:
    return ["".join(f"{value:5d}" for value in row) for row in rows]


def group_tiles() -> list[int]:
    return [
        terrain*SLOPES+slope for terrain,slope,count,_ in frames()
        for _ in range(count)
    ]


def render_table() -> list[str]:
    def rotation_rows(*cycles: tuple[int, int, int]) -> list[str]:
        return [
            " ".join(str(first + (i + turn * step) % count)
                     for first, count, step in cycles for i in range(count))
            for turn in range(4)
        ]

    def offsets(count: int, geometry: tuple[tuple[int, int, int, int], ...]) -> list[str]:
        # Each pair starts at the viewport anchor, then advances on alternating half tiles.
        return [
            " ".join(str(base + parity * shift + direction * ((i + (phase ^ parity)) // 2))
                     for i in range(count))
            for base, shift, direction, phase in geometry for parity in range(2)
        ]

    def overlay(slot: int, top: int) -> str:
        height, x, y, _, mx, my = RECTANGLES[slot]
        return " ".join(map(str, (height, 64, x, y, mx, my, top - 3, 0, 0, 0, 0, 0)))

    return [
        "Slope facing", *rotation_rows((0,4,1),(4,4,1),(8,4,1),(12,4,1),(16,1,0),(17,2,1)),
        "River facing", *rotation_rows((0,2,1),(2,2,1),(4,4,2),(8,8,6),(16,12,3),(28,4,1),(32,8,2)),
        "Road facing", *rotation_rows((0,2,1),(2,4,1),(6,1,0),(7,4,1),(11,4,1),
                                     (15,2,1),(17,4,1),(21,1,0),(22,4,1),(26,4,1),
                                     (30,2,1),(32,4,1),(36,1,0),(37,4,1),(41,4,1)),
        "Row steps X", "0 1 -1 0 0 -1 1 0",
        "Row steps Y", "1 0 0 1 -1 0 0 -1",
        "Column offsets X", *offsets(20, ((0,0,1,0),(10,0,1,0),(23,-1,-1,1),(13,-1,-1,1))),
        "Row offsets X", *offsets(27, ((0,0,1,1),(0,0,-1,0),(0,0,-1,1),(0,0,1,0))),
        "Column offsets Y", *offsets(20, ((0,0,-1,0),(-10,1,1,1),(3,1,1,1),(13,0,-1,0))),
        "Row offsets Y", *offsets(27, ((0,0,1,0),(0,0,1,1),(0,0,-1,0),(0,0,-1,0))),
        "Condition indicators", *(overlay(INDICATORS + level, top) for top in (54,30,28) for level in range(11)),
        "Ownership indicators", *(overlay(INDICATORS + 11 + owner, top) for top in (54,30,28) for owner in range(8)),
    ]


def draw_indicators(sheet: Image.Image) -> None:
    owners = ("#3f71da", "#46a7ae", "#d6b543", "#6c9c52",
              "#986aba", "#e89148", "#dc86b4", "#cf5140")
    for slot in range(19):
        height, x, y, _, mx, my = RECTANGLES[INDICATORS + slot]
        color = Image.new("RGB", (WIDTH, height))
        mask = Image.new("1", color.size, 1)
        for image, ink in ((color, "#26303b"), (mask, 0)):
            ImageDraw.Draw(image).rounded_rectangle((18, 0, 45, 9), 2, fill=ink)
        draw = ImageDraw.Draw(color)
        if slot < 11:
            draw.rectangle((20, 2, 43, 7), fill="#574f45")
            if slot:
                draw.rectangle((20, 2, 19 + round(24 * slot / 10), 7),
                               fill=("#d46444" if slot < 4 else "#d1b549" if slot < 7 else "#8abd61"))
        else:
            draw.rectangle((20, 2, 43, 7), fill=owners[slot - 11])
        sheet.paste(color, (x, y))
        sheet.paste(mask.convert("RGB"), (mx, my))


def terrain_tables() -> dict[str, list[str]]:
    # Rows 0-18 drive build-menu slope picking; row 54, the flat sea tile, fills the area off the map.
    graphics = [RECTANGLES[i % INDICATORS] for i in range(133)]
    return {
        "DARSTELL": render_table(),
        "GFXPOS": fields(graphics),
        "GROUNDNR": fields((count,first) for _,_,count,first in frames()),
        "GROUNPOS": fields(RECTANGLES[tile] for tile in group_tiles()),
        "STRASPOS": fields(RECTANGLES[GROUND_TILES + i] for _ in range(3) for i in range(len(ROADS))),
        "FLUSSPOS": fields(RECTANGLES[RIVER_START + i] for i in range(40)),
    }


def ground_atlas(size: tuple[int, int], master_path: Path) -> Image.Image:
    sheet = Image.new("RGB", size)
    with Image.open(master_path) as master:
        band_width = master.width / len(MATERIAL_COLORS)
        materials = [
            master.crop((round(index * band_width) + 9, 0,
                         round((index + 1) * band_width) - 9, master.height)).convert("RGB")
            for index in range(len(MATERIAL_COLORS))
        ]
    tiles = []
    for tile in range(INDICATORS):
        height, x, y, _, mx, my = RECTANGLES[tile]
        if tile < GROUND_TILES:
            terrain, slope = divmod(tile, SLOPES)
        elif tile < RIVER_START:
            terrain, slope = 1, ROADS[tile - GROUND_TILES][0]
        else:
            slope, terrain, _ = RIVERS[tile - RIVER_START]
        left, right, bottom = SLOPE_CORNERS[slope]
        shape = Image.new("L", (WIDTH, height))
        outline = ImageDraw.Draw(shape)
        for row in range(height):
            # Cover the shared edge even when adjacent slopes round it differently.
            sample = row + .5
            left_inset = 32 * ((left - sample) / left if sample < left else (sample - left) / (bottom - left))
            right_inset = 32 * ((right - sample) / right if sample < right else (sample - right) / (bottom - right))
            outline.line((max(0, floor(left_inset) - 1), row,
                          min(WIDTH - 1, ceil(WIDTH - right_inset)), row), fill=255)

        source = ImageOps.fit(materials[terrain], (WIDTH, height), Image.Resampling.LANCZOS)
        if terrain in WATER:
            # Keep the master's colour range but draw crests that join across tile edges.
            stats = ImageStat.Stat(source)
            dark, light = (tuple(max(0, min(255, round(mean + sign * RIPPLE_SPREAD * spread)))
                                 for mean, spread in zip(stats.mean, stats.stddev, strict=True))
                           for sign in (-1, 1))
            source = ImageOps.colorize(ripples(height), black=dark, white=light)
        edge_color = ImageColor.getrgb(MATERIAL_COLORS[terrain])
        material_mean = ImageStat.Stat(source).mean
        texture = Image.merge("RGB", [
            band.point([round(tint + .62 * (value - mean)) for value in range(256)])
            for band, tint, mean in zip(source.split(), edge_color, material_mean, strict=True)
        ])
        # Light from the left and slightly in front: slopes facing left or toward the viewer brighten.
        shade = 1 + (left - right) / 105 + (bottom - 32) / 120
        texture = ImageEnhance.Brightness(texture).enhance(shade)
        # Flat land keeps a shared border colour; water crests already match across the border.
        interior = shape if terrain in WATER else shape.filter(ImageFilter.MinFilter(3))
        shaded_edge = tuple(min(255, round(channel * shade)) for channel in edge_color)
        color = Image.composite(texture, Image.new("RGB", shape.size, shaded_edge), interior)

        if tile >= GROUND_TILES:
            interior = shape
            art = ImageDraw.Draw(color)
            edges = ((16, (left + bottom) // 2), (48, (right + bottom) // 2),
                     (48, right // 2), (16, left // 2))
            center = (31, (left + right + bottom) // 4)
        if GROUND_TILES <= tile < RIVER_START:
            _, route = ROADS[tile - GROUND_TILES]
            for direction in route:
                art.line((center, edges[direction]), fill="#6c6456", width=7)
                art.line((center, edges[direction]), fill="#d3c4a2")
        elif tile >= RIVER_START:
            _, _, route = RIVERS[tile - RIVER_START]
            for direction in route:
                edge = edges[direction]
                art.line((center, edge), fill="#4c7769", width=12)
                art.line((center, edge), fill="#368393", width=9)
                art.line((center, edge), fill="#79bfc0", width=3)
            if len(route) == 1:
                cx, cy = center
                art.ellipse((cx-5, cy-3, cx+5, cy+3), fill="#368393", outline="#79bfc0")
        sheet.paste(color, (x, y), shape)
        tiles.append((color, shape, interior, terrain, slope, x, y, mx, my, tile < GROUND_TILES))

    draw_indicators(sheet)
    palette = sheet.quantize(colors=249)
    colors = palette.getpalette()
    assert colors is not None
    edges = [channel for tint in MATERIAL_COLORS for channel in ImageColor.getrgb(tint)]
    # Pure black and white belong to indices 254 and 255 only, so dithering cannot punch mask-white pixels into tiles.
    reserved = ((0, 0, 0), (255, 255, 255))
    triples = (tuple(colors[3 * index:3 * index + 3]) for index in range(249))
    shared = [channel for rgb in triples for channel in (edges[:3] if rgb in reserved else rgb)]
    palette.putpalette(shared + edges + [0, 0, 0, 255, 255, 255])
    tile_palette = Image.new("P", (1, 1))
    tile_palette.putpalette(shared + edges)
    indexed = sheet.quantize(palette=palette, dither=Image.Dither.NONE)
    for color, shape, interior, terrain, slope, x, y, mx, my, write_mask in tiles:
        # Dither colors within each tile and write the Win16 AND mask as exact bytes.
        bounds = (x, y, x + color.width, y + color.height)
        indexed.paste(254, bounds)
        if slope == 16:
            indexed.paste(249 + terrain, bounds, shape)
        indexed.paste(color.quantize(palette=tile_palette, dither=Image.Dither.FLOYDSTEINBERG),
                      (x, y), interior if slope == 16 else shape)
        if write_mask:
            indexed.paste(255, (mx, my, mx + color.width, my + color.height))
            indexed.paste(254, (mx, my, mx + color.width, my + color.height), shape)
    return indexed
