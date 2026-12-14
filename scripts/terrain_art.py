"""Draw terrain textures and their paired Win16 mask rectangles."""
from collections.abc import Iterable
from functools import cache
from math import ceil, cos, floor, hypot, pi, sin, sqrt, tau
from pathlib import Path
from random import Random

from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageOps, ImageStat

WIDTH = 64
SLOPES = 19
MATERIAL_COLORS = ("#edca8b", "#69b944", "#39a8ac", "#928862", "#236780")
WATER = (2, 4)


@cache
def _water_surface(master_path: Path, terrain: int, scale: int) -> Image.Image:
    with Image.open(master_path) as master:
        band = master.width / len(MATERIAL_COLORS)
        source = master.crop((round(terrain * band) + 9, 0,
                              round((terrain + 1) * band) - 9, master.height)).convert("RGB")
    stats = ImageStat.Stat(source)
    tint = ImageColor.getrgb(MATERIAL_COLORS[terrain])
    tone = tuple(.84 * base + .16 * mean for base, mean in zip(tint, stats.mean, strict=True))
    spread = stats.stddev
    clarity = .40 if terrain == 2 else .24
    sample = max(2, scale)
    width = WIDTH * sample
    rows = []
    for y in range(16 * sample):
        b = tau * (y + .5) / (16 * sample)
        row = bytearray()
        for x in range(width):
            # The two phases are reciprocal to the (64, 0), (32, 16) tile lattice.
            a = tau * (x + .5) / width - b / 2
            bend = .71*sin(a+b+.7) + .36*sin(2*a-b+2.4) + .27*sin(a-2*b-1.1)
            depth = .47*cos(a+2*b+.4) + .34*sin(2*a+b-.8) + .19*cos(3*a+2*b+1.7)
            caustics = (1 - abs(.59*cos(3*a+b+bend) + .41*sin(2*a-b-.65*bend)))**3
            crest = .65*cos(2*a+3*b+bend+1.4) + .35*cos(3*a+4*b-.55*bend-.7)
            wavelet = .72*cos(4*a+7*b+1.4*bend+.9) + .28*cos(7*a+9*b-.8*bend)
            sky = crest * (.57 + .12*cos(a-b+1.2) + .13*sin(2*a+b-1.4)) + .15*wavelet
            glint = max(0., .45*crest + .40*wavelet + .15*cos(a-b+.8) - .36)**2
            relief = .19*depth + clarity*(caustics-.38) + .23*sky
            row.extend(max(0, min(255, round(base + variation*relief + reflection*sky + sun*glint)))
                       for base, variation, reflection, sun in zip(tone, spread, (1, 3, 7), (24, 21, 17), strict=True))
        rows.append(bytes(row))
    half = 3 * width // 2
    pixels = b"".join(rows + [row[half:] + row[:half] for row in rows])
    image = Image.frombytes("RGB", (width, 32 * sample), pixels)
    return image.resize((WIDTH * scale, 32 * scale), Image.Resampling.BOX) if sample != scale else image


def water_tile(master_path: Path, terrain: int, slope: int, scale: int = 1) -> Image.Image:
    """Render water and slope lighting before applying the terrain mask."""
    surface = _water_surface(master_path, terrain, scale)
    left, right, bottom = SLOPE_CORNERS[slope]
    if (left, right, bottom) == (16, 16, 32):
        return surface.copy()

    bend = bottom - left - right
    shade = 1 + (left - right) / 180 + (bottom - 32) / 200
    width = surface.width
    pixels = surface.tobytes()
    projected = bytearray()
    for x in range(width):
        dx = (x + .5) / (32 * scale) - 1
        offset = max(0., dx) * right - min(0., dx) * left
        linear = left + right + bend * abs(dx)
        limit = 1 - abs(dx)
        for y in range(bottom * scale):
            dy = (y + .5) / scale - offset
            # Unproject along the column so crests meet the same lattice phase at a shared edge.
            t = 2 * dy / (linear + sqrt(max(0., linear**2 + 4*bend*dy)))
            row = (32 * min(limit, max(0., t)) + 16 * abs(dx)) * scale - .5
            lower = floor(row)
            blend = row - lower
            start = 3 * ((lower % surface.height) * width + x)
            end = 3 * (((lower + 1) % surface.height) * width + x)
            projected.extend(min(255, round(shade * ((1-blend)*pixels[start+i] + blend*pixels[end+i])))
                             for i in range(3))
    return Image.frombytes("RGB", (bottom * scale, width), bytes(projected)).transpose(Image.Transpose.TRANSPOSE)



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


def seamless_land(material: Image.Image, *, grass: bool = False) -> Image.Image:
    """Crossfade four samples along the two ground axes (32,16) and (-32,16)."""
    source = ImageOps.fit(material, (128, 64), Image.Resampling.LANCZOS)
    pixels = source.tobytes()
    mean = ImageStat.Stat(source).mean
    tile = Image.new("RGB", (64, 32))
    for y in range(16):
        for x in range(64):
            u, v = (y/32 + x/64) % 1, (y/32 - x/64) % 1
            rgb = [0., 0., 0.]
            for i in (u, u-1):
                for j in (v, v-1):
                    weight = (1+cos(pi*i)) * (1+cos(pi*j)) / 4
                    index = (32 + round(16*(i+j))) * 128 + 64 + round(32*(i-j))
                    for channel, value in enumerate(pixels[3 * index : 3 * index + 3]):
                        rgb[channel] += value * weight
            if grass:
                # Counteract the loss of variance where independent samples overlap.
                gain = 1.5 / sqrt((1 + cos(pi*u)**2) * (1 + cos(pi*v)**2))
                rgb = [m + gain*(c-m) for c, m in zip(rgb, mean, strict=True)]
            color = tuple(map(round, rgb))
            tile.putpixel((x, y), color)
            tile.putpixel(((x+32) % 64, y+16), color)
    return tile


def river_overlay(color: Image.Image, slope: int, route: tuple[int, ...]) -> None:
    left, right, bottom = SLOPE_CORNERS[slope]
    scale = max(8, color.width // WIDTH)
    layer = Image.new("RGBA", (WIDTH * scale, bottom * scale))
    draw = ImageDraw.Draw(layer)
    edges = ((1., .5), (.5, 1.), (0., .5), (.5, 0.))
    normals = ((1, 0), (0, 1), (-1, 0), (0, -1))
    spring = len(route) == 1
    (a, b), (ex, ey) = edges[route[-1]], normals[route[-1]]
    (x, y), (sx, sy) = ((.49 - .05 * ex, .49 - .05 * ey), (-ex, -ey)) if spring else (
        edges[route[0]], normals[route[0]])
    rand = Random(2011 + sum((i + 1) * direction for i, direction in enumerate(route)))
    sway = rand.choice((-.048, .048))
    phase = rand.uniform(0, 2 * pi)
    steps = 64
    c, d = x - .29 * sx, y - .29 * sy
    e, f = a - .29 * ex, b - .29 * ey

    def project(u: float, v: float) -> tuple[float, float]:
        return (32 * (1 + v - u) * scale,
                (left * u + right * v + (bottom - left - right) * u * v) * scale)

    # At an open end the centerline, cross section and bed continue onto the adjacent tile.
    samples = []
    for index in range(0 if spring else -16, steps + 17):
        t = index / steps
        if t < 0:
            u, v, du, dv = x - t * sx, y - t * sy, -sx, -sy
        elif t > 1:
            u, v, du, dv = a + (t - 1) * ex, b + (t - 1) * ey, ex, ey
        else:
            p = 1 - t
            bend = sin(pi * t) ** 2
            ripple = sway * bend * sin(2 * pi * t + phase)
            derivative = pi * sway * (sin(2 * pi * t) * sin(2 * pi * t + phase)
                                      + 2 * bend * cos(2 * pi * t + phase))
            u = p**3 * x + 3 * p*p * t * c + 3 * p * t*t * e + t**3 * a - sy * ripple
            v = p**3 * y + 3 * p*p * t * d + 3 * p * t*t * f + t**3 * b + sx * ripple
            du = 3 * (p*p * (c - x) + 2 * p*t * (e - c) + t*t * (a - e)) - sy * derivative
            dv = 3 * (p*p * (d - y) + 2 * p*t * (f - d) + t*t * (b - f)) + sx * derivative
        transverse = hypot(du, dv)
        cap = sqrt(max(0., 1 - (1 - min(t / .23, 1.))**2)) if spring else 1.
        blend = sin(pi * t)**2 if 0 < t < 1 else 0.
        width = cap * (1 + blend * (.095 * sin(15 * t + phase) + .055 * sin(29 * t)))
        shift = .018 * blend * sin(19 * t + phase)
        bank = blend * .017
        samples.append((u, v, -dv / transverse, du / transverse, width, shift,
                        bank * sin(46 * t + phase), bank * sin(39 * t - phase)))

    def point(index: int, offset: float) -> tuple[float, float]:
        u, v, du, dv, width, shift, near_bank, far_bank = samples[index]
        fringe = max(0., abs(offset) - .13) / .096
        lateral = (offset + shift + fringe * (near_bank if offset < 0 else far_bank)) * width
        return project(u + du * lateral, v + dv * lateral)

    for lo, hi, ink in (
        (-.226, .226, (47, 64, 37, 60)), (-.213, .213, (61, 70, 44, 104)),
        (-.197, .197, (93, 91, 59, 153)), (-.178, .178, (122, 118, 74, 220)),
        (-.166, .166, (100, 130, 97, 255)), (-.156, .156, (77, 147, 121, 255)),
        (-.144, .144, (63, 160, 143, 255)), (-.127, .127, (55, 155, 145, 255)),
        (-.109, .109, (46, 145, 142, 255)), (-.088, .088, (40, 135, 139, 255)),
        (-.064, .064, (35, 127, 136, 255)), (-.040, .040, (32, 121, 133, 255)),
    ):
        draw.polygon([point(i, lo) for i in range(len(samples))]
                     + [point(i, hi) for i in reversed(range(len(samples)))], fill=ink)

    origin = 0 if spring else 16
    for _ in range(42):
        n = origin + rand.randrange(5, 60)
        side = rand.choice((-1, 1)) * rand.uniform(.140, .194)
        px, py = point(n, side)
        rx = rand.uniform(.08, .33) * scale
        inks = ("#64ab91", "#76ac8d", "#519b87") if abs(side) < .164 else ("#86855e", "#a0976f", "#737954")
        draw.ellipse((px - rx, py - rx * .48, px + rx, py + rx * .48), fill=rand.choice(inks))

    for _ in range(23):
        start = origin + rand.randrange(5, 52)
        length = rand.randrange(3, 12)
        side = rand.uniform(-.128, .128)
        streak = rand.uniform(.006, .017)
        arc = [point(start + i, side + .015 * sin(i / length * pi)) for i in range(length + 1)]
        arc += [point(start + i, side + (.015 + streak) * sin(i / length * pi))
                for i in range(length - 1, 0, -1)]
        draw.polygon(arc, fill=rand.choice(("#4ba49d", "#62b8a6", "#6fbfaa", "#3b9595")))

    if slope != 16:
        downhill = project(a, b)[1] > project(x, y)[1]
        flow = 1 if downhill else -1
        for step in (13, 31, 49):
            center = origin + step + rand.randrange(-3, 4)
            for _ in range(6):
                n = center + rand.randrange(-4, 5)
                side = rand.uniform(-.105, .11)
                foam = [point(n + flow * j, side + .022 * sin(j * pi / 4)) for j in range(5)]
                draw.line(foam, fill=rand.choice(("#8bcdb9", "#a0d7c3", "#6ebbb0")), width=max(1, scale // 3))

    sides = (-1, 1) if spring or (route[-1] - route[0]) % 2 else (rand.choice((-1, 1)),)
    for side in sides:
        start = origin + rand.randrange(16, 46)
        for i in range(rand.randrange(2, 5)):
            px, py = point(start + i * 2, side * rand.uniform(.152, .212))
            rx, ry = rand.uniform(.25, .76) * scale, rand.uniform(.20, .52) * scale
            draw.ellipse((px - rx, py - ry, px + rx, py + ry), fill="#6c7365")
            draw.ellipse((px - rx, py - ry, px + .40 * rx, py + .28 * ry), fill="#a2a188")
        if spring:
            for i in range(4):
                px, py = point(start + i, side * rand.uniform(.195, .221))
                draw.line((px, py, px + rand.uniform(-1, .8) * scale, py - 1.3 * scale),
                          fill=rand.choice(("#546a38", "#7a914d")), width=max(1, scale // 3))

    overlay = layer if layer.size == color.size else layer.resize(color.size, Image.Resampling.LANCZOS)
    color.paste(overlay, (0, 0), overlay)


def route_overlay(color: Image.Image, slope: int, route: tuple[int, ...], river: bool) -> None:
    draw_route = river_overlay if river else road_overlay
    draw_route(color, slope, route)


def road_overlay(color: Image.Image, slope: int, route: tuple[int, ...]) -> None:
    """Project one road surface and its stone gutters from the ground plane."""
    left, right, bottom = SLOPE_CORNERS[slope]
    assert left + right == bottom
    scale = 8
    width = .181
    radius = .25
    directions = ((1, 0), (0, 1), (-1, 0), (0, -1))
    first, second = (directions[d] for d in route[:2])
    junction = len(route) > 2
    corner = len(route) == 2 and sum(a * b for a, b in zip(first, second, strict=True)) == 0
    grain = Random(1995).randbytes(256 * 256)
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
                    fillet = .066
                    du, dv = max(0., width + fillet - a), max(0., width + fillet - b)
                    length = hypot(du, dv)
                    inset = length - fillet
                    nu, nv = (du / length, dv / length) if length else (0., 0.)
                    along, lateral = (a, b) if a >= b else (b, a)
                elif has_u:
                    inset, nu, nv = width - b, 0., 1.
                    along, lateral = a, b
                else:
                    inset, nu, nv = width - a, 1., 0.
                    along, lateral = b, a
                nu = nu if u < 0 else -nu
                nv = nv if v < 0 else -nv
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
            else:
                along, cross = (u, v) if first[0] else (v, u)
                lateral = abs(cross)
                inset, wear = width - lateral, 1.
                facing = 1. if cross < 0 else -1.
                nu, nv = (0., facing) if first[0] else (facing, 0.)
                mark = abs((along + .5) % .25 - .125) < .054

            if inset <= -.022:
                continue
            texture = grain[(floor(u * 256) & 255) * 256 + (floor(v * 256) & 255)] % 19 - 9
            stone_light = round(15 * (-.36 * nu + .93 * nv))
            seam = abs(along % .125 - .060) < .005
            alpha = 255
            if inset < 0:
                rgb = (63, 68, 45)
                alpha = round((1 + inset / .022) * (112 - stone_light))
            elif inset < .012:
                rgb = tuple(c + stone_light + texture // 4 for c in (105, 99, 81))
            elif inset < .045:
                level = (12 if inset < .021 else 0) - (24 if seam else 0)
                rgb = tuple(c + stone_light + level + texture // 3 for c in (179, 169, 148))
            elif inset < .059:
                rgb = tuple(c + stone_light // 2 + texture // 3 for c in (88, 88, 79))
            elif mark and lateral < .019:
                rgb = tuple(c + texture for c in (230, 200, 129))
            else:
                tire_wear = round(wear * max(0., 5 - 1900 * (lateral - .064) ** 2))
                weathering = round(3 * cos(2 * pi * (3 * u + 2 * v)) + 2 * cos(2 * pi * (u - 5 * v)))
                rgb = tuple(c + texture + weathering - tire_wear for c in (71, 76, 76))
            offset = (y * render_width + x) * 4
            pixels[offset:offset + 4] = bytes((*rgb, alpha))

    layer = Image.frombytes("RGBA", (render_width, bottom * scale), bytes(pixels))
    overlay = layer.resize(color.size, Image.Resampling.LANCZOS)
    color.paste(overlay, (0, 0), overlay)


def land_material(art: Path, terrain: int) -> Image.Image:
    if terrain == 1:
        with Image.open(art / "grass.webp") as grass:
            assert grass.size == (8192, 4096)
            return grass.convert("RGB")
    with Image.open(art / "coast.webp") as coast:
        assert coast.size == (8192, 2048)
        x = {0: 0, 3: 4096}[terrain]
        return coast.crop((x, 0, x+4096, 2048)).convert("RGB")


@cache
def land_tile(art: Path, terrain: int) -> Image.Image:
    return seamless_land(land_material(art, terrain), grass=terrain == 1)


def light_grass(texture: Image.Image, slope: int) -> Image.Image:
    """Project a rounded slope over the two ground axes."""
    left, right, bottom = SLOPE_CORNERS[slope]
    bend = bottom - left - right
    if left == right == 16 and bottom == 32:
        return texture

    steep = 8 <= slope <= 11

    def falloff(t: float) -> float:
        return 1 - (.18 if steep else .78) * abs(2*t - 1)**3

    # Keep the two-level hills strongly lit. Gentler slopes often alternate with level ground.
    strength = .014 if steep else .012
    rgb = iter(texture.tobytes())
    pixels = bytearray()
    for y in range(bottom):
        for x in range(WIDTH):
            # Invert x=32(1+v-u), y=left*u+right*v+bend*u*v at the pixel centre.
            dx = (x + .5 - 32) / 32
            dy = y + .5 - max(0, dx) * right + min(0, dx) * left
            linear = left + right + bend * abs(dx)
            t = 2 * dy / (linear + sqrt(max(0., linear**2 + 4*bend*dy)))
            t = min(1 - abs(dx), max(0., t))
            u, v = t - min(dx, 0), t + max(dx, 0)
            # Soften each gradient across its own pair of edges. Blend twisted
            # patches with their centre gradient to avoid dimples on repeated slopes.
            du = (left - 16 + bend*v) * falloff(u)
            dv = (right - 16 + bend*u) * falloff(v)
            if bend:
                du = (du + left - 16 + bend*.5) / 2
                dv = (dv + right - 16 + bend*.5) / 2
            shade = 1 + du*strength + dv*.004
            for _ in range(3):
                pixels.append(min(255, round(next(rgb)*shade)))
    return Image.frombytes("RGB", texture.size, bytes(pixels))


def ground_atlas(size: tuple[int, int], master_path: Path, *, truecolor: bool = False) -> Image.Image:
    sheet = Image.new("RGB", size)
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

        if terrain in WATER:
            color = water_tile(master_path, terrain, slope)
        else:
            source = land_tile(master_path.parent, terrain).resize((WIDTH, height), Image.Resampling.BICUBIC)
            edge_color = ImageColor.getrgb(MATERIAL_COLORS[terrain])
            material_mean = ImageStat.Stat(source).mean
            contrast = .84 if terrain in (0, 3) else .62
            texture = Image.merge("RGB", [
                band.point([round(tint + contrast * (value - mean)) for value in range(256)])
                for band, tint, mean in zip(source.split(), edge_color, material_mean, strict=True)
            ])
            if terrain == 1:
                color = light_grass(texture, slope)
            else:
                # Light comes from the left and slightly in front.
                shade = 1 + (left - right) / 105 + (bottom - 32) / 120
                color = ImageEnhance.Brightness(texture).enhance(shade)
        if tile >= GROUND_TILES:
            river = tile >= RIVER_START
            route = RIVERS[tile - RIVER_START][2] if river else ROADS[tile - GROUND_TILES][1]
            route_overlay(color, slope, route, river)
        sheet.paste(color, (x, y), shape)
        tiles.append((color, shape, x, y, mx, my, tile < GROUND_TILES, terrain in WATER))

    draw_indicators(sheet)
    if truecolor:
        for color, shape, x, y, mx, my, write_mask, _ in tiles:
            if write_mask:
                sheet.paste("white", (mx, my, mx + color.width, my + color.height))
                sheet.paste("black", (mx, my, mx + color.width, my + color.height), shape)
        return sheet
    # Keep rare grass shadows and highlights from dithering to rock and sand.
    grass_stops = (.77, .83, 1.17, 1.23, 1.30)
    adaptive = 249 - len(grass_stops)
    palette = sheet.quantize(colors=adaptive)
    colors = palette.getpalette()
    assert colors is not None
    edges = [channel for tint in MATERIAL_COLORS for channel in ImageColor.getrgb(tint)]
    # Pure black and white belong to indices 254 and 255 only, so dithering cannot punch mask-white pixels into tiles.
    reserved = ((0, 0, 0), (255, 255, 255))
    triples = (tuple(colors[3 * index:3 * index + 3]) for index in range(adaptive))
    shared = [channel for rgb in triples for channel in (edges[:3] if rgb in reserved else rgb)]
    shared.extend(round(channel * factor) for factor in grass_stops for channel in ImageColor.getrgb(MATERIAL_COLORS[1]))
    palette.putpalette(shared + edges + [0, 0, 0, 255, 255, 255])
    tile_palette = Image.new("P", (1, 1))
    tile_palette.putpalette(shared + edges)
    indexed = sheet.quantize(palette=palette, dither=Image.Dither.NONE)
    for color, shape, x, y, mx, my, write_mask, water in tiles:
        # Water quantization preserves the shared lattice phase across tile boundaries.
        bounds = (x, y, x + color.width, y + color.height)
        indexed.paste(254, bounds)
        dither = Image.Dither.NONE if water else Image.Dither.FLOYDSTEINBERG
        indexed.paste(color.quantize(palette=tile_palette, dither=dither), (x, y), shape)
        if write_mask:
            indexed.paste(255, (mx, my, mx + color.width, my + color.height))
            indexed.paste(254, (mx, my, mx + color.width, my + color.height), shape)
    return indexed
