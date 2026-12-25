"""Draw terrain textures and their paired Win16 mask rectangles."""
from collections.abc import Iterable
from functools import cache
from math import ceil, cos, exp, floor, hypot, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
from threading import Lock

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageOps, ImageStat

WIDTH = 64
SLOPES = 19
MATERIAL_COLORS = ("#edca8b", "#69b944", "#39a8ac", "#928862", "#236780")
_MAP_COLORS = ("#e7c88f", "#72b34e", *MATERIAL_COLORS[2:])
WATER = (2, 4)
FRINGE_STAGES = 16


def _ease(start: float, end: float, value: float) -> float:
    factor = max(0., min(1., (value - start) / (end - start)))
    return factor * factor * (3 - 2 * factor)


def _crease(u: float, v: float, rise_u: int, rise_v: int, bend: int) -> tuple[float, float, float]:
    """Return the bend weight and its u and v slopes for a height contour.

    A curved surface bulges the contour on every other tile of a horizontal or vertical coast.
    Folding a tile with one odd corner along its diagonal straightens the contour and leaves the edges unchanged.
    The remaining curve rounds the headlands.
    """
    if abs(bend) != 9:
        return u * v, v, u
    if rise_u == rise_v:
        fold = (u + v - 1, 1., 1.) if u + v > 1 else (0., 0., 0.)
    else:
        fold = (u, 1., 0.) if u < v else (v, 0., 1.)
    straight, along_u, along_v = fold
    return .8 * straight + .2 * u * v, .8 * along_u + .2 * v, .8 * along_v + .2 * u


@cache
def _water_surface(master_path: Path, terrain: int, scale: int) -> Image.Image:
    with Image.open(master_path) as master:
        band = master.width / len(MATERIAL_COLORS)
        source = master.crop((round(terrain * band) + 9, 0,
                              round((terrain + 1) * band) - 9, master.height)).convert("RGB")
    stats = ImageStat.Stat(source)
    tint = ImageColor.getrgb("#258e9d" if terrain == 2 else "#1e566f")
    tone = tuple(.91 * base + .09 * mean for base, mean in zip(tint, stats.mean, strict=True))
    spread = stats.stddev
    clarity = 1. if terrain == 2 else .68
    sample = max(2, scale)
    width = WIDTH * sample
    rows = []
    for y in range(16 * sample):
        b = tau * (y + .5) / (16 * sample)
        row = bytearray()
        for x in range(width):
            # The two phases are reciprocal to the (64, 0), (32, 16) tile lattice.
            a = tau * (x + .5) / width - b / 2
            bend = .64*sin(2*a+b+.8) + .36*sin(3*a+2*b-1.1)
            depth = (.43*cos(2*a+2*b+.9*bend+.4) + .35*sin(3*a-b-.63*bend-.8)
                     + .22*cos(4*a+b+.52*bend+1.2))
            swell = (.39*cos(6*a+5*b+2.2*bend+1.4) + .34*sin(7*a+b-1.7*bend)
                     + .27*cos(3*a+4*b+1.2*depth))
            film = (.36*cos(11*a+9*b+2.6*bend+.9) + .32*cos(14*a+5*b-1.9*bend)
                    + .32*sin(9*a+8*b+2.1*swell))
            glint = max(0., .47*swell + .53*film - .33)**2
            relief = .028*depth + (.085 + .031*depth)*swell + .066*film
            row.extend(max(0, min(255, round(base + clarity * ((variation + reflection)*relief + sun*glint))))
                       for base, variation, reflection, sun in zip(tone, spread, (9, 18, 12), (32, 39, 37), strict=True))
        rows.append(bytes(row))
    half = 3 * width // 2
    pixels = b"".join(rows + [row[half:] + row[:half] for row in rows])
    image = Image.frombytes("RGB", (width, 32 * sample), pixels)
    return image.resize((WIDTH * scale, 32 * scale), Image.Resampling.BOX) if sample != scale else image


def water_tile(master_path: Path, terrain: int, slope: int, scale: int = 1) -> Image.Image:
    """Project the lagoon and its shore before applying the terrain mask."""
    left, right, bottom = SLOPE_CORNERS[slope]
    if (left, right, bottom) == (16, 16, 32):
        return _water_surface(master_path, terrain, scale).copy()

    sample = max(2, scale)
    surface = _water_surface(master_path, terrain, sample)
    bend = bottom - left - right
    rise_u, rise_v = left - 16, right - 16
    high = max(0, rise_u, rise_v, bottom - 32)
    aqua, shoal_color, foam_color = (96, 184, 164), (176, 207, 168), (240, 247, 228)
    damp = (.80, .79, .77)
    dry_sand = _terrain_background(master_path, 0, slope, sample).tobytes() if terrain == 2 else b""
    width = surface.width
    pixels = surface.tobytes()
    projected = bytearray()

    for x in range(width):
        dx = (x + .5) / (32 * sample) - 1
        start_u, start_v = -min(dx, 0.), max(dx, 0.)
        offset = start_u * left + start_v * right
        linear = left + right + bend * abs(dx)
        limit = 1 - abs(dx)
        for y in range(bottom * sample):
            dy = (y + .5) / sample - offset
            # The projected surface uses the same wave phase at a shared edge.
            t = min(limit, max(0., 2 * dy / (linear + sqrt(max(0., linear**2 + 4*bend*dy)))))
            row = (32 * t + 16 * abs(dx)) * sample - .5
            lower = floor(row)
            blend = row - lower
            start = 3 * ((lower % surface.height) * width + x)
            end = 3 * (((lower + 1) % surface.height) * width + x)
            color = tuple((1-blend)*pixels[start+i] + blend*pixels[end+i] for i in range(3))
            if terrain == 2:
                u, v = t + start_u, t + start_v
                fold, fold_u, fold_v = _crease(u, v, rise_u, rise_v, bend)
                height = (high - rise_u*u - rise_v*v - bend*fold) / 9
                a, b = tau*u, tau*v
                # Long waves bend the shore inside the slope. Both level edges stay exact.
                swell = (.36*sin(a + .6) + .34*sin(b + 2.4) + .22*sin(a - 2*b + 1.1) + .20*cos(2*a + b - .4)
                         + .10*sin(3*a + 2*b + .9))
                shore = height + .30 * max(0., height * (1 - height)) * swell
                clear, shoal = _ease(.02, .46, shore), _ease(.34, .62, shore)
                detail = .85 * (color[1] - 145)
                lace = sin(5*a + 3*b + 1.7*swell) + .7*cos(4*a - 7*b + 2.3*swell) + .5*sin(9*a + 8*b - 1.4*swell)
                if .08 < shore < .62:
                    caustic = abs(sin(3*a+5*b+2.5*swell) + .38*cos(6*a-3*b+2.2*swell))
                    detail += _ease(.08, .32, shore) * (1 - _ease(.48, .62, shore)) * (11 * exp(-6 * caustic) - 2.6)
                foam = 0.
                if .16 < shore < .80:
                    # Convert height differences into projected pixel distances.
                    slope_u, slope_v = rise_u + bend*fold_u, rise_v + bend*fold_v
                    drop_u, drop_v = left + bend*v, right + bend*u
                    steep = (slope_u + slope_v) / (drop_u + drop_v)
                    gradient = max(.012, hypot((slope_v - steep*drop_v) / 32, steep) / 9)
                    swash = (shore - .60) / gradient
                    breaker = (shore - .37 - .02*sin(a + b + 2.*swell)) / gradient
                    crest = .56 + .30*sin(a - 2*b + 1.9*swell + .8)
                    foam = crest * exp(-(swash / (.62 + .10*lace))**2)
                    # Thin foam trails behind the swash and along the second wave.
                    foam += .17 * _ease(-5.2, -.4, swash) * (1 - _ease(-.4, .5, swash)) * _ease(-.1, 1.3, lace)
                    foam += (.10 + .17*_ease(-.5, .7, sin(a + 2*b - 1.3*swell))) * exp(-(breaker / 1.05)**2)
                    foam = min(.94, foam)
                sand = _ease(.585, .635, shore)
                drying = _ease(.64, .985, shore)
                offset_sand = 3 * (y * width + x)
                dry = dry_sand[offset_sand:offset_sand + 3]
                color = tuple(
                    (1 - foam) * ((1 - sand) * (water + clear * (lagoon + shoal * (pale - lagoon) - water + detail))
                                  + sand * beach * (dark + drying * (1 - dark))) + foam * white
                    for water, lagoon, pale, dark, beach, white
                    in zip(color, aqua, shoal_color, damp, dry, foam_color, strict=True)
                )
            projected.extend(round(channel) for channel in color)
    image = Image.frombytes("RGB", (bottom * sample, width), bytes(projected)).transpose(Image.Transpose.TRANSPOSE)
    return image.resize((WIDTH * scale, bottom * scale), Image.Resampling.BOX) if sample != scale else image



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
GROUND_FRAMES = {terrain * SLOPES + slope: (terrain, slope, 0)
                 for terrain, slope, _, _ in frames()}
GROUND_FRAMES.update(enumerate(
    ((terrain, slope, variant) for terrain, slope, count, _ in frames() for variant in range(1, count)),
    INDICATORS + 19,
))
GROUND_SLOTS = {frame: tile for tile, frame in GROUND_FRAMES.items()}
ROAD_FRAMES = {GROUND_TILES + road: (1, road) for road in range(len(ROADS))}
ROAD_FRAMES.update(enumerate(
    ((terrain, road) for terrain in (0, 3) for road, (slope, _) in enumerate(ROADS)
     if terrain == 0 or slope != 16),
    max(GROUND_FRAMES) + 1,
))
ROAD_SLOTS = {frame: tile for tile, frame in ROAD_FRAMES.items()}
ROAD_SLOTS.update({(3, road): ROAD_SLOTS[0, road] for road, (slope, _) in enumerate(ROADS) if slope == 16})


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

    # Preserve the existing sprite, route-mask and indicator coordinates. Fill the
    # column ends first, then point redundant ground masks at the shared slope masks.
    off_map = WATER[0] * SLOPES + 16
    spare_masks = {
        height: [tile for tile in reversed(range(SLOPES, GROUND_TILES))
                 if result[tile][0] == height and tile != off_map]
        for height in set(heights)
    }
    extra = [(tile, slope) for tile, (_, slope, variant) in GROUND_FRAMES.items() if variant]
    extra.extend((tile, ROADS[road][0]) for tile, (_, road) in ROAD_FRAMES.items() if tile >= INDICATORS)
    for tile, slope in sorted(extra, key=lambda entry: heights[entry[1]], reverse=True):
        height = heights[slope]
        column = max((i for i, top in enumerate(tops) if top + height <= 610),
                     key=tops.__getitem__, default=None)
        if column is None:
            donor = spare_masks[height].pop(0)
            x, y = result[donor][4:6]
            result[donor] = (*result[donor][:4], *result[donor % SLOPES][4:6])
        else:
            x, y = column * WIDTH, tops[column]
            tops[column] += height
        result[tile] = (height, x, y, WIDTH, *result[slope][4:6])
    assert max(tops) <= 610, tops
    return result


RECTANGLES = layout()


def fields(rows: Iterable[Iterable[int]]) -> list[str]:
    return ["".join(f"{value:5d}" for value in row) for row in rows]


def group_tiles() -> list[int]:
    return [
        GROUND_SLOTS[terrain, slope, variant]
        for terrain, slope, count, _ in frames()
        for variant in range(count)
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
        "STRASPOS": fields(RECTANGLES[ROAD_SLOTS[terrain, road]] for terrain in (0, 1, 3)
                           for road in range(len(ROADS))),
        "FLUSSPOS": fields(RECTANGLES[RIVER_START + i] for i in range(40)),
    }


def seamless_land(material: Image.Image, *, grass: bool = False, scale: int = 1) -> Image.Image:
    """Crossfade four samples along the projected ground axes."""
    width, half = WIDTH * scale, 16 * scale
    source = ImageOps.fit(material, (2 * width, 4 * half), Image.Resampling.LANCZOS)
    pixels = source.tobytes()
    mean = ImageStat.Stat(source).mean
    rows = []
    for y in range(half):
        row = bytearray()
        for x in range(width):
            u, v = (y / (2 * half) + x / width) % 1, (y / (2 * half) - x / width) % 1
            cu, cv = cos(pi * u), cos(pi * v)
            rgb = [0., 0., 0.]
            for i, a in ((u, 1 + cu), (u - 1, 1 - cu)):
                for j, b in ((v, 1 + cv), (v - 1, 1 - cv)):
                    weight = a * b / 4
                    sy = min(source.height - 1, 2 * half + round(half * (i + j)))
                    sx = min(source.width - 1, width + round(width / 2 * (i - j)))
                    index = sy * source.width + sx
                    for channel, value in enumerate(pixels[3 * index : 3 * index + 3]):
                        rgb[channel] += value * weight
            if grass:
                gain = 1.45 / sqrt((1 + cu ** 2) * (1 + cv ** 2))
                rgb = [m + gain * (c - m) for c, m in zip(rgb, mean, strict=True)]
            row.extend(max(0, min(255, round(value))) for value in rgb)
        rows.append(bytes(row))
    shift = 3 * width // 2
    return Image.frombytes("RGB", (width, 2 * half), b"".join(rows + [row[shift:] + row[:shift] for row in rows]))


def river_overlay(
    color: Image.Image, slope: int, route: tuple[int, ...], *, terrain: int = 1, variant: int = 0,
) -> None:
    left, right, bottom = SLOPE_CORNERS[slope]
    bend = bottom - left - right
    scale = max(8, color.width // WIDTH)
    layer = Image.new("RGBA", (WIDTH * scale, bottom * scale))
    draw = ImageDraw.Draw(layer)
    edges = ((1., .5), (.5, 1.), (0., .5), (.5, 0.))
    normals = ((1, 0), (0, 1), (-1, 0), (0, -1))
    spring = len(route) == 1
    mouth = terrain == 2
    (a, b), (ex, ey) = edges[route[-1]], normals[route[-1]]
    (x, y), (sx, sy) = ((.5 - .09 * ex, .5 - .09 * ey), (-ex, -ey)) if spring else (
        edges[route[0]], normals[route[0]])
    start_rise = (left - 16) * x + (right - 16) * y + bend * x * y
    end_rise = (left - 16) * a + (right - 16) * b + bend * a * b
    # Ground height falls as the projected displacement below the level plane increases.
    flow = 1 if end_rise >= start_rise else -1
    rand = Random(2011 + 419 * variant + sum((i + 1) * edge for i, edge in enumerate(route)))
    phase = rand.uniform(0., tau)
    pool = spring or variant in (4, 5, 6, 7, 33, 35, 37, 39)
    sway = rand.uniform(-.055, .055) if pool else rand.uniform(-.021, .021)
    c, d = x - .29 * sx, y - .29 * sy
    e, f = a - .29 * ex, b - .29 * ey
    steps, pad = 72, 17
    origin = 0 if spring else pad
    samples = []

    def project(u: float, v: float) -> tuple[float, float]:
        return (32 * (1 + v - u) * scale,
                (left * u + right * v + bend * u * v) * scale)

    # Hold the centerline and section steady through each open edge.
    for index in range(-origin, steps + pad + 1):
        t = index / steps
        if t < 0:
            u, v, du, dv = x - t * sx, y - t * sy, -sx, -sy
        elif t > 1:
            u, v, du, dv = a + (t - 1) * ex, b + (t - 1) * ey, ex, ey
        else:
            p = 1 - t
            offset = sway * 16 * t*t * p*p
            turn = sway * 32 * t * p * (1 - 2*t)
            u = p**3 * x + 3 * p*p * t * c + 3 * p * t*t * e + t**3 * a - sy * offset
            v = p**3 * y + 3 * p*p * t * d + 3 * p * t*t * f + t**3 * b + sx * offset
            du = 3 * (p*p * (c - x) + 2 * p*t * (e - c) + t*t * (a - e)) - sy * turn
            dv = 3 * (p*p * (d - y) + 2 * p*t * (f - d) + t*t * (b - f)) + sx * turn
        length = hypot(du, dv)
        cap = sqrt(1 - (1 - min(t / .22, 1.))**2) if spring else 1.
        center = sin(pi * t)**2 if 0. < t < 1. else 0.
        coast = min(1., max(0., ((t if flow == 1 else 1 - t) - .12) / .48)) if mouth else 0.
        width = cap * (1 + center * ((.22 if pool else .105) + .065 * sin(8 * t + phase)) + 1.60 * coast**1.5)
        near = center * (.018 * sin(11 * t + phase) + .009 * sin(27 * t + phase))
        far = center * (.015 * cos(9 * t + phase) + .010 * sin(23 * t - phase))
        samples.append((u, v, -dv / length, du / length, width, near, far, center))

    count = len(samples)

    def point(index: int, offset: float) -> tuple[float, float]:
        u, v, du, dv, width, near, far, _ = samples[index]
        fringe = min(1., abs(offset) / .20)**2
        lateral = (offset + fringe * (near if offset < 0 else far)) * width
        return project(u + du * lateral, v + dv * lateral)

    def ribbon(lo: float, hi: float, ink: tuple[int, ...], start: int = 0, end: int = count) -> None:
        draw.polygon([point(i, lo) for i in range(start, end)]
                     + [point(i, hi) for i in reversed(range(start, end))], fill=ink)

    if mouth:
        for width, opacity in ((.272, 32), (.245, 47), (.213, 63), (.192, 104)):
            ribbon(-width, width, (87, 178, 155, opacity))
    else:
        soil, high, shade = {
            0: ((156, 130, 84), (192, 164, 105), (94, 88, 63)),
            1: ((106, 111, 62), (161, 154, 81), (55, 70, 43)),
            3: ((118, 109, 83), (154, 144, 109), (77, 77, 66)),
        }[terrain]
        for radius, opacity in ((.252, 27), (.237, 53), (.224, 99), (.207, 212)):
            ribbon(-radius, radius, (*soil, opacity))
        for i in range(count - 1):
            for side in (-1, 1):
                outer, inner = .207 * side, .173 * side
                facing = (point(i, outer)[0] - point(i, inner)[0]) / (2. * scale)
                grain = samples[i][-1] * (.14 * cos(i * .42 + phase) + .08 * sin(i * 1.09 + side))
                sun = min(1., max(0., .63 + .51 * facing + grain))
                rgb = tuple(round(a + (b - a) * sun) for a, b in zip(shade, high, strict=True))
                patch = [point(i, outer), point(i + 1, outer), point(i + 1, inner), point(i, inner)]
                draw.polygon(patch, fill=rgb + (255,))

    # Nested soft colors leave a deep run between the bright sediment shelves.
    shallow = (109, 181, 147) if not mouth else (87, 179, 155)
    deep = (38, 132, 145)
    for band in reversed(range(1, 17)):
        radius = .182 * band / 16
        level = (band / 16)**2.3
        rgb = tuple(round(d + (s - d) * level) for d, s in zip(deep, shallow, strict=True))
        opacity = round(255 - 189 * max(0., level - .16)) if mouth else 255
        ribbon(-radius, radius, rgb + (opacity,))

    detail = Image.new("RGBA", layer.size)
    draw = ImageDraw.Draw(detail)
    for band in reversed(range(1, 10)):
        radius = .125 * band / 9
        for i in range(origin + 4, origin + steps - 4):
            opacity = round((1 - .9 * band / 9) * 160 * samples[i][-1])
            patch = [point(i, -radius), point(i + 1, -radius), point(i + 1, radius), point(i, radius)]
            draw.polygon(patch, fill=(17, 83, 108, opacity))
    layer = Image.alpha_composite(layer, detail)
    detail = Image.new("RGBA", layer.size)
    draw = ImageDraw.Draw(detail)

    def wake(index: int, span: int, lateral: float, width: float, ink: tuple[int, int, int, int]) -> None:
        curl = rand.uniform(-.034, .039)
        arc = [point(index + flow * j, lateral + curl * (j / span)**2) for j in range(span + 1)]
        arc.extend(point(index + flow * j, lateral + curl * (j / span)**2 - width * sin(pi * j / span))
                   for j in reversed(range(1, span)))
        draw.polygon(arc, fill=ink)

    for _ in range(10):
        n = origin + rand.randrange(15, 56)
        wake(n, rand.randrange(7, 12), rand.uniform(-.144, .148), rand.uniform(.012, .029),
             rand.choice(((154, 223, 193, 130), (97, 175, 168, 151), (167, 211, 171, 95))))
    if slope != 16:
        for step in (18, 36, 53):
            for _ in range(3):
                n = origin + step + rand.randrange(-4, 5)
                wake(n, rand.randrange(5, 11), rand.uniform(-.125, .097), rand.uniform(.013, .023),
                     rand.choice(((209, 243, 221, 177), (131, 203, 192, 193), (106, 179, 182, 134))))

    if not mouth:
        sides = (-1, 1) if spring or pool or (route[-1] - route[0]) % 2 else (rand.choice((-1, 1)),)
        for side in sides:
            n = origin + rand.randrange(18, 51)
            for j in range(rand.randrange(3, 5)):
                px, py = point(n + 2 * j, side * rand.uniform(.155, .215))
                radius = scale * (rand.uniform(1.04, 1.61) if j == 0 else rand.uniform(.41, .86))
                draw.ellipse((px - .73 * radius, py - .18 * radius, px + 1.42 * radius, py + .61 * radius),
                             fill=(33, 62, 55, 165))
                left_edge, right_edge = (px - radius, py), (px + .94 * radius, py - .26 * radius)
                top, heel = (px - .23 * radius, py - .88 * radius), (px + .35 * radius, py + .30 * radius)
                ridge = (px - .16 * radius, py - .18 * radius)
                draw.polygon((left_edge, top, right_edge, heel), fill="#727d6b")
                draw.polygon((left_edge, top, (px + .51 * radius, py - .62 * radius), ridge), fill="#d7d3b1")
                draw.polygon((ridge, top, right_edge, heel), fill="#a4aa90")
            if terrain == 1 and (pool or slope == 16):
                for j in range(rand.randrange(5, 9)):
                    px, py = point(n - 5 + j, side * rand.uniform(.187, .215))
                    reach = rand.uniform(-1.13, 1.) * scale
                    rise = rand.uniform(1.18, 2.48) * scale
                    draw.line((px, py, px + reach * .35, py - .6 * rise, px + reach, py - rise),
                              fill=rand.choice(("#405d33", "#63873f", "#c2c97b")), width=max(1, scale // 3))

    layer = Image.alpha_composite(layer, detail)
    if mouth:
        # Coast slopes are planar. Unproject the flow axis to dissolve the plume before the sea edge.
        assert not bend
        weights = bytearray()
        columns = [(px + .5) / (32 * scale) - 1 for px in range(layer.width)]
        for py in range(layer.height):
            rise = (py + .5) / scale
            for dx in columns:
                u = (rise - right * dx) / bottom
                v = u + dx
                along = (u - x) * (a - x) + (v - y) * (b - y)
                progress = along if flow == 1 else 1 - along
                t = min(1., max(0., (progress - .22) / .60))
                weights.append(round(255 * (1 - t*t * (3 - 2*t))))
        fade = Image.frombytes("L", layer.size, bytes(weights))
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), fade))
    overlay = layer if layer.size == color.size else layer.resize(color.size, Image.Resampling.LANCZOS)
    color.paste(overlay, (0, 0), overlay)


def route_overlay(color: Image.Image, slope: int, route: tuple[int, ...], river: bool,
                  *, terrain: int = 1, variant: int = 0) -> None:
    if river:
        river_overlay(color, slope, route, terrain=terrain, variant=variant)
    else:
        road_overlay(color, slope, route)


@cache
def _road_layer(slope: int, route: tuple[int, ...], scale: int) -> Image.Image:
    """Project the paved road, curb stones and graded shoulders."""
    left, right, bottom = SLOPE_CORNERS[slope]
    if scale != 8:
        return _road_layer(slope, route, 8).resize((WIDTH * scale, bottom * scale), Image.Resampling.LANCZOS)
    assert left + right == bottom
    width = .389
    shoulder_width = .033
    radius = .43
    directions = ((1, 0), (0, 1), (-1, 0), (0, -1))
    first, second = (directions[d] for d in route[:2])
    junction = len(route) > 2
    corner = len(route) == 2 and sum(a * b for a, b in zip(first, second, strict=True)) == 0
    grain = Random(1995).randbytes(256 * 256)
    pattern = sum(1 << direction for direction in route)
    slope_light = .48 * (left - right) + .08 * (bottom - 32)
    render_width = WIDTH * scale
    pixels = bytearray(render_width * bottom * scale * 4)
    columns = [(x + .5) / (32 * scale) - 1 for x in range(render_width)]
    for y in range(bottom * scale):
        rise = (y + .5) / scale
        for x, dx in enumerate(columns):
            # Invert the slope projection so the whole cross section joins at each tile edge.
            u = (rise - right * dx) / bottom - .5
            v = u + dx
            if junction:
                axis_u, axis_v = (0 if u >= 0 else 2), (1 if v >= 0 else 3)
                a, b = abs(u), abs(v)
                has_u, has_v = axis_u in route, axis_v in route
                if has_u and has_v:
                    fillet = .048
                    du, dv = max(0., width + fillet - a), max(0., width + fillet - b)
                    length = hypot(du, dv)
                    inset = length - fillet
                    nu, nv = (du / length, dv / length) if length else (0., 0.)
                    along, lateral = (a, b) if a >= b else (b, a)
                    arm = axis_u if a >= b else axis_v
                elif has_u:
                    inset, nu, nv = width - b, 0., 1.
                    along, lateral = a, b
                    arm = axis_u
                else:
                    inset, nu, nv = width - a, 1., 0.
                    along, lateral = b, a
                    arm = axis_v
                nu = nu if u < 0 else -nu
                nv = nv if v < 0 else -nv
                bank = 2 * arm + (nv > 0 if arm % 2 == 0 else nu > 0)
                mark = abs(along - .374) < .056
                wear = min(1., max(0., (along - .22) * 10))
            elif corner:
                a, b = u * first[0] + v * first[1], u * second[0] + v * second[1]
                if a >= radius:
                    cross, along = b, a
                    da, db = 0., 1.
                    mark = abs(along - .374) < .055
                elif b >= radius:
                    cross, along = a, -b
                    da, db = 1., 0.
                    mark = abs(along + .374) < .055
                else:
                    du, dv = radius - a, radius - b
                    length = hypot(du, dv)
                    cross = radius - length
                    da, db = du / length, dv / length
                    along = radius * (dv - du) / (du + dv)
                    mark = abs(along) < .065
                lateral = abs(cross)
                inset, wear = width - lateral, 1.
                facing = 1 if cross < 0 else -1
                nu = facing * (first[0] * da + second[0] * db)
                nv = facing * (first[1] * da + second[1] * db)
                bank = int(cross > 0)
            else:
                along, cross = (u, v) if first[0] else (v, u)
                lateral = abs(cross)
                inset, wear = width - lateral, 1.
                facing = 1. if cross < 0 else -1.
                nu, nv = (0., facing) if first[0] else (facing, 0.)
                bank = int(cross > 0)
                mark = abs((along + .5) % .25 - .125) < .054

            if inset <= -shoulder_width:
                continue
            # Fade local detail at the open edges so every road joins the same cross section.
            detail = min(1., max(0., (.46 - max(abs(u), abs(v))) * 11))
            hill = round(slope_light * detail)
            grit = grain[((floor(u * 256) & 255) << 8) + (floor(v * 256) & 255)]
            mottle = grain[((floor(u * 62) & 255) << 8) + (floor(v * 62) & 255)] // 26 - 5
            stone_light = round(15 * (-.36 * nu + .93 * nv))
            alpha = 255
            if inset < 0:
                shoulder = 1 + inset / shoulder_width
                contact = round(21 * shoulder**2)
                chips = round(detail * (7 * cos(63 * along + pattern) + 5 * mottle))
                dirt = mottle + grit // 64 + hill + chips
                rgb = (114 - contact + dirt, 102 - contact + dirt, 74 - contact // 2 + dirt)
                alpha = round(shoulder**1.5 * (85 + 59 * shoulder - stone_light))
            elif inset < .012:
                lip = 103 + stone_light + hill + mottle + grit // 64
                rgb = (lip, lip - 6, lip - 22)
            elif inset < .045:
                block = (along + .065) * 8
                phase = block % 1
                joint = min(phase, 1 - phase)
                rim = min(inset - .012, .045 - inset)
                chamfer = .030 + max(0., .009 - rim) * 6
                mortar = max(0., min(1., (chamfer - joint) * 38))
                stone = grain[(floor(block) + 32 * bank + 19 * pattern) & 255] // 20 - 6
                bevel = max(0., 1 - rim / .009) * (11 if inset < .028 else -9)
                level = round(160 + stone_light + hill + stone + bevel + mottle + grit // 56 - 21 * mortar)
                rgb = (level, level - 9, level - 22)
            elif inset < .059:
                drain = (corner and bank == 0 or junction and bank == 2 * route[0]) and abs(along - .28) < .023
                gutter = 88 + stone_light // 2 + hill + mottle + grit // 75
                if drain:
                    gutter = 67 if along % .009 < .004 else 91
                rgb = (gutter, gutter, gutter - 9)
            elif mark and lateral < .019:
                paint = round((grit // 14 - 9 + mottle - 9 * (grit > 229)) * detail) + hill
                rgb = (219 + paint, 196 + paint, 138 + paint)
            else:
                drift = .005 * sin(19 * along + pattern)
                groove = max(0., 6 - 3600 * (lateral - .114 - drift) ** 2)
                groove += max(0., 3 - 4200 * (lateral - .182 - drift) ** 2)
                scuff = 0.
                if junction or corner:
                    scuff = max(0., 3 - 95 * abs(along - .13) - 100 * abs(lateral - .088))
                aggregate = grit // 15 - 8 + (12 if grit > 248 else 0)
                wash = cos(tau * (2 * u + v)) + .6 * cos(tau * (u - 3 * v))
                weathering = 3 * cos(tau * (3 * u + 2 * v) + wash) + 2.7 * wash + mottle
                asphalt = 76 + hill + grit // 64 - 2 + round(detail * (aggregate + weathering - wear * groove - scuff))
                rgb = (asphalt, asphalt + 4, asphalt + 5)
            offset = (y * render_width + x) * 4
            pixels[offset:offset + 4] = bytes((*rgb, alpha))

    return Image.frombytes("RGBA", (render_width, bottom * scale), bytes(pixels))


def road_overlay(color: Image.Image, slope: int, route: tuple[int, ...]) -> None:
    overlay = _road_layer(slope, route, color.width // WIDTH)
    color.paste(overlay, (0, 0), overlay)


def land_material(art: Path, terrain: int) -> Image.Image:
    if terrain == 1:
        with Image.open(art / "grass.webp") as grass:
            assert grass.size == (8192, 4096)
            return grass.convert("RGB")
    with Image.open(art / "coast.webp") as coast:
        assert coast.size == (8192, 2048)
        return coast.crop((0, 0, 4096, 2048)).convert("RGB")


@cache
def land_tile(art: Path, terrain: int, scale: int = 1) -> Image.Image:
    if scale < 8:
        return land_tile(art, terrain, 8).resize((WIDTH * scale, 32 * scale), Image.Resampling.BOX)
    material = land_material(art, terrain)
    portion = (.62, .45)[terrain]
    inset_x = round(material.width * (1 - portion) / 2)
    inset_y = round(material.height * (1 - portion) / 2)
    patch = material.crop((inset_x, inset_y, material.width - inset_x, material.height - inset_y))
    tile = seamless_land(patch, grass=terrain == 1, scale=scale)
    tint = ImageColor.getrgb(_MAP_COLORS[terrain])
    contrast = (.49, .67)[terrain]
    return Image.merge("RGB", [
        band.point([round(base + contrast * (value - mean)) for value in range(256)])
        for band, base, mean in zip(tile.split(), tint, ImageStat.Stat(tile).mean, strict=True)
    ])


@cache
def fringe_stages(art: Path, scale: int) -> tuple[bytes, ...]:
    """Return premultiplied tuft layers from bare sand to closed turf."""
    width, height = 512, 256
    with Image.open(art / "grass-fringe.webp") as source:
        assert source.size == (4 * width, FRINGE_STAGES // 4 * height)
        sheet = source.convert("RGBA")
    cells = [sheet.crop((x, y, x + width, y + height))
             for y in range(0, sheet.height, height) for x in range(0, sheet.width, width)]
    turf = cells[-1]
    mean = ImageStat.Stat(turf.convert("RGB"), turf.getchannel("A")).mean
    # Closed turf meets the grass tile color, bright tips soften and cast shadows turn olive.
    tones = []
    for tint, value, shade in zip(ImageColor.getrgb(_MAP_COLORS[1]), mean, (92, 94, 46), strict=True):
        levels = [level * tint / value for level in range(256)]
        tones.append([round(shade + (tint - shade) * level / tint if level < tint else
                            min(255, tint + .42 * (level - tint))) for level in levels])
    size = (WIDTH * scale, 32 * scale)
    layers = [bytes(4 * size[0] * size[1])]
    for cell in cells:
        *bands, alpha = cell.split()
        toned = [band.point(tone) for band, tone in zip(bands, tones, strict=True)]
        layer = Image.merge("RGBA", (*toned, alpha))
        if size != cell.size:
            layer = layer.resize(size, Image.Resampling.BOX)
        layers.append(layer.convert("RGBa").tobytes())
    return tuple(layers)


def unproject_land(dx: float, sample_y: float, left: int, right: int, bend: int) -> tuple[float, float]:
    # Invert y=left*u+right*v+bend*u*v with v-u fixed by the screen column.
    dy = sample_y - max(0., dx) * right + min(0., dx) * left
    linear = left + right + bend * abs(dx)
    depth = 2 * dy / (linear + sqrt(max(0., linear ** 2 + 4 * bend * dy)))
    depth = min(1 - abs(dx), max(0., depth))
    return depth - min(dx, 0.), depth + max(dx, 0.)


def _land_shade(u: float, v: float, left: int, right: int, bend: int) -> float:
    du = (left - 16 + bend * v) * (.14 + .86 * _ease(0., .39, min(u, 1 - u)))
    dv = (right - 16 + bend * u) * (.14 + .86 * _ease(0., .39, min(v, 1 - v)))
    return .0092 * du + .0046 * dv


def land_surface(art: Path, terrain: int, slope: int, scale: int = 1, variant: int = 0) -> Image.Image:
    """Project a material onto the native slope and thin the turf toward the beach."""
    left, right, bottom = SLOPE_CORNERS[slope]
    bend = bottom - left - right
    width, period = WIDTH * scale, 32 * scale
    base = land_tile(art, 0 if terrain == 3 else terrain, scale)
    if slope == 16 and (not variant or terrain == 3):
        return base.copy()
    texture = base.tobytes()
    turf = land_tile(art, 1, scale).tobytes() if terrain == 3 else b""
    tufts = fringe_stages(art, scale) if terrain == 3 else ()
    lowest = min(0, 16 - left, 16 - right, 32 - bottom)
    base_level = 1 if variant == 1 and 8 <= slope <= 11 else 2
    shift_x, shift_y = 17 * variant * scale, 4 * variant * scale
    edge_weight = tuple(32 / hypot(32, rise) for rise in (left, right, bottom - left, bottom - right))

    def sample(layer: bytes, x: int, y: int, fraction: float, bands: int = 3) -> tuple[float, ...]:
        a = (y % period * width + x) * bands
        b = ((y + 1) % period * width + x) * bands
        return tuple(lo + fraction * (hi - lo) for lo, hi in zip(layer[a:a + bands], layer[b:b + bands], strict=True))

    pixels = bytearray()
    columns = [2 * (x + .5) / width - 1 for x in range(width)]
    for y in range(bottom * scale):
        rise = (y + .5) / scale
        for x, dx in enumerate(columns):
            u, v = unproject_land(dx, rise, left, right, bend)
            row = y if slope == 16 else (u + v) * 16 * scale - .5
            start = floor(row)
            fraction = row - start
            rgb = sample(texture, x, start, fraction)
            shade = _land_shade(u, v, left, right, bend)
            if terrain == 3:
                fold, _, _ = _crease(u, v, left - 16, right - 16, bend)
                elevation = base_level - (lowest + (left - 16) * u + (right - 16) * v + bend * fold) / 9
                # Both flat levels stay exact, so the turf meets the neighboring sand and grass tiles.
                bell = max(0., (elevation - 2) * (3 - elevation))
                bay = .6 * sin(tau * (u - v) + .9) + .4 * cos(tau * (u + 2 * v) - .5)
                growth = FRINGE_STAGES * max(0., min(1., (elevation + .42 * bell * bay - 2) / .94))
                stage = min(FRINGE_STAGES - 1, floor(growth))
                young, old = (sample(tufts[i], x, start, fraction, 4) for i in (stage, stage + 1))
                *blade, cover = (lo + (growth - stage) * (hi - lo) for lo, hi in zip(young, old, strict=True))
                meadow = _ease(2.58, 2.97, elevation)
                green = sample(turf, x, start, fraction)
                rgb = tuple((1 - meadow) * (sand * (1 - cover / 255) + tuft) + meadow * grass
                            for sand, tuft, grass in zip(rgb, blade, green, strict=True))
                shade *= .70 + .30 * meadow
            elif variant:
                edge = min((rise + left * dx) * edge_weight[0], (rise - right * dx) * edge_weight[1],
                           (bottom + (bottom - left) * dx - rise) * edge_weight[2],
                           (bottom - (bottom - right) * dx - rise) * edge_weight[3])
                weight = _ease(2.4, 7.3, edge)
                if weight:
                    a, b = tau * u, tau * v
                    phase = 2.11 * variant
                    mottling = (.51 * sin(a - b + phase) + .32 * cos(2*a + b - phase)
                                + .17 * sin(3*a - 2*b + phase))
                    alternate = sample(texture, (x + shift_x) % width, start + shift_y, fraction)
                    # Keep the same material and hue at the shared edge.
                    if terrain == 1:
                        warm = max(0., mottling) * 12
                        cool = min(0., mottling) * 16
                        delta = (warm + cool, 5 * mottling, -.36 * warm - .71 * cool)
                    else:
                        delta = (6 * mottling, 5 * mottling, 2 * mottling)
                    rgb = tuple(lo + weight * (hi - lo + tone)
                                for lo, hi, tone in zip(rgb, alternate, delta, strict=True))
            if terrain == 0:
                shade *= .60
            pixels.extend(max(0, min(255, round(channel * (1 + shade)))) for channel in rgb)
    return Image.frombytes("RGB", (width, bottom * scale), bytes(pixels))


@cache
def _terrain_mask(slope: int, scale: int) -> Image.Image:
    left, right, bottom = (height * scale for height in SLOPE_CORNERS[slope])
    width = WIDTH * scale
    shape = Image.new("L", (width, bottom))
    outline = ImageDraw.Draw(shape)
    for row in range(bottom):
        sample = row + .5
        left_inset = width / 2 * ((left - sample) / left if sample < left else (sample - left) / (bottom - left))
        right_inset = width / 2 * ((right - sample) / right if sample < right else (sample - right) / (bottom - right))
        # Sample pixel centers in a half-open span so shared edges never paint twice.
        # The native half-tile blits center the 62-pixel footprint one pixel left.
        start = max(0, ceil(left_inset - .5) - scale)
        stop = ceil(width - right_inset - .5) - scale
        if start < stop:
            outline.line((start, row, stop - 1, row), fill=255)
    return shape


@cache
def _terrain_background(master_path: Path, terrain: int, slope: int, scale: int) -> Image.Image:
    if terrain in WATER:
        return water_tile(master_path, terrain, slope, scale=scale)
    return land_surface(master_path.parent, terrain, slope, scale=scale)


def terrain_sprite(master_path: Path, tile: int, scale: int = 1) -> tuple[Image.Image, Image.Image, int]:
    """Return the terrain color, its shared mask and the material index."""
    ground = GROUND_FRAMES.get(tile)
    route = ()
    river = False
    route_variant = 0
    if ground is not None:
        terrain, slope, variant = ground
    else:
        variant = 0
        if tile in ROAD_FRAMES:
            terrain, road = ROAD_FRAMES[tile]
            slope, route = ROADS[road]
        else:
            river = True
            route_variant = tile - RIVER_START
            slope, terrain, route = RIVERS[route_variant]
    color = (land_surface(master_path.parent, terrain, slope, scale=scale, variant=variant) if variant else
             _terrain_background(master_path, terrain, slope, scale).copy())
    if route:
        route_overlay(color, slope, route, river, terrain=terrain, variant=route_variant)
    return color, _terrain_mask(slope, scale), terrain


@cache
def _ground_atlases(size: tuple[int, int], master_path: Path) -> tuple[Image.Image, Image.Image]:
    sheet = Image.new("RGB", size)
    tiles = []
    masks = {}
    for tile in (*GROUND_FRAMES, *ROAD_FRAMES, *range(RIVER_START, INDICATORS)):
        _, x, y, _, mx, my = RECTANGLES[tile]
        color, shape, terrain = terrain_sprite(master_path, tile)
        sheet.paste(color, (x, y), shape)
        tiles.append((color, shape, x, y, terrain))
        masks[mx, my] = shape

    draw_indicators(sheet)
    # Keep rare grass shadows and highlights from dithering to rock and sand.
    grass_stops = (.77, .83, 1.17, 1.23, 1.30)
    surf_stops = ((213, 229, 196), (152, 204, 188))
    adaptive = 249 - len(grass_stops) - len(surf_stops)
    palette = sheet.quantize(colors=adaptive)
    colors = palette.getpalette()
    assert colors is not None
    edges = [channel for tint in _MAP_COLORS for channel in ImageColor.getrgb(tint)]
    # Pure black and white belong to indices 254 and 255 only, so dithering cannot punch mask-white pixels into tiles.
    reserved = ((0, 0, 0), (255, 255, 255))
    triples = (tuple(colors[3 * index:3 * index + 3]) for index in range(adaptive))
    shared = [channel for rgb in triples for channel in (edges[:3] if rgb in reserved else rgb)]
    shared.extend(round(channel * factor) for factor in grass_stops for channel in ImageColor.getrgb(_MAP_COLORS[1]))
    shared.extend(channel for rgb in surf_stops for channel in rgb)
    palette.putpalette(shared + edges + [0, 0, 0, 255, 255, 255])
    tile_palette = Image.new("P", (1, 1))
    tile_palette.putpalette(shared + edges)
    indexed = sheet.quantize(palette=palette, dither=Image.Dither.NONE)
    for color, shape, x, y, terrain in tiles:
        # Water quantization preserves the shared lattice phase across tile boundaries.
        bounds = (x, y, x + color.width, y + color.height)
        indexed.paste(254, bounds)
        dither = Image.Dither.NONE if terrain in WATER else Image.Dither.FLOYDSTEINBERG
        colored = color.quantize(palette=tile_palette, dither=dither)
        if dither:
            # Dither only inside the mask so an interior variant cannot change its shared edge.
            interior = ImageOps.expand(shape, 2).filter(ImageFilter.MinFilter(5))
            edge = ImageChops.subtract(shape, interior.crop((2, 2, shape.width + 2, shape.height + 2)))
            colored.paste(color.quantize(palette=tile_palette, dither=Image.Dither.NONE), mask=edge)
        indexed.paste(colored, (x, y), shape)
    for (mx, my), shape in masks.items():
        bounds = (mx, my, mx + shape.width, my + shape.height)
        indexed.paste(255, bounds)
        indexed.paste(254, bounds, shape)
        sheet.paste("white", bounds)
        sheet.paste("black", bounds, shape)
    return indexed, sheet


_atlas_lock = Lock()


def ground_atlas(size: tuple[int, int], master_path: Path, *, truecolor: bool = False) -> Image.Image:
    with _atlas_lock:
        atlases = _ground_atlases(size, master_path)
    return atlases[truecolor].copy()


@cache
def _terrain_atlas_2x(size: tuple[int, int], master_path: Path) -> Image.Image:
    width, height = size
    native = _ground_atlases(size, master_path)[1]
    sheet = native.resize((2 * width, 2 * height), Image.Resampling.NEAREST)
    for tile in (*GROUND_FRAMES, *ROAD_FRAMES, *range(RIVER_START, INDICATORS)):
        height, x, y, width, mx, my = RECTANGLES[tile]
        # Scale the native coverage exactly and replace its color samples.
        mask = native.crop((mx, my, mx + width, my + height)).convert("L")
        shape = ImageOps.invert(mask.resize((2 * width, 2 * height), Image.Resampling.NEAREST))
        color, _, _ = terrain_sprite(master_path, tile, scale=8)
        sheet.paste(color.resize(shape.size, Image.Resampling.BOX), (2 * x, 2 * y), shape)
    return sheet


def terrain_atlas_2x(size: tuple[int, int], master_path: Path) -> Image.Image:
    """Render an RGB 2× sidecar from the native atlas dimensions."""
    with _atlas_lock:
        return _terrain_atlas_2x(size, master_path).copy()
