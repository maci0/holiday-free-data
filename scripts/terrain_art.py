"""Draw terrain textures and their paired Win16 mask rectangles."""
from collections.abc import Iterable
import random

from PIL import Image, ImageDraw

WIDTH = 64
HEIGHT = 32
SLOPES = 19
PALETTES = (
    ("#eac987", "#b99760", "#f8dfaa"),
    ("#85a65b", "#587646", "#a3bf74"),
    ("#478ea4", "#327287", "#8dc8bf"),
    ("#b8b572", "#7d8953", "#e4cd88"),
    ("#347788", "#1a4f59", "#a6cfc2"),
)


def frames() -> list[tuple[int, int, int, int]]:
    rows = []
    first = 0
    for terrain in range(len(PALETTES)):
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
GROUND_TILES = len(PALETTES) * SLOPES
ROUTE_TILES = 30
INDICATORS = GROUND_TILES + ROUTE_TILES


def layout() -> dict[int, tuple[int, int, int, int, int, int]]:
    heights = [bottom for _, _, bottom in SLOPE_CORNERS] * len(PALETTES)
    heights.extend([HEIGHT] * ROUTE_TILES + [10] * 19)
    tops = [0] * 7
    result = {}
    for tile in sorted(range(len(heights)), key=heights.__getitem__, reverse=True):
        column = tops.index(min(tops))
        height = heights[tile]
        x, y = column * WIDTH * 2, tops[column]
        result[tile] = (height, x, y, WIDTH, x + WIDTH, y)
        tops[column] += height
    assert max(tops) <= 610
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
        "River facing", *rotation_rows((0,4,0),(4,4,2),(8,8,6),(16,12,3),(28,4,1),(32,8,2)),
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
    graphics = [(height, sy, sx, WIDTH, my, mx)
                for height,sx,sy,_,mx,my in (RECTANGLES[i % INDICATORS] for i in range(133))]
    # The border renderer reads row 54's source Y and X directly.
    graphics[54] = graphics[2*SLOPES + 16]
    return {
        "DARSTELL": render_table(),
        "GFXPOS": fields(graphics),
        "GROUNDNR": fields((count,first) for _,_,count,first in frames()),
        "GROUNPOS": fields(RECTANGLES[tile] for tile in group_tiles()),
        "STRASPOS": fields(RECTANGLES[GROUND_TILES + (i-1)%15] for i in range(45)),
        "FLUSSPOS": fields(RECTANGLES[GROUND_TILES + 15 + (i-1)%15] for i in range(40)),
    }


def ground_atlas(size: tuple[int, int], seed: int) -> Image.Image:
    sheet = Image.new("RGB",size)
    rng = random.Random(seed)
    for tile in range(INDICATORS):
        height, x, y, _, mx, my = RECTANGLES[tile]
        terrain = tile//SLOPES if tile < GROUND_TILES else 1
        top,shadow,shine = PALETTES[terrain]
        shape = Image.new("1",(WIDTH,height))
        color = Image.new("RGB",shape.size)
        left, right, bottom = SLOPE_CORNERS[tile % SLOPES if tile < GROUND_TILES else 16]
        corners = ((0,left),(31,0),(63,right),(31,bottom-1))
        ImageDraw.Draw(shape).polygon(corners,fill=1)
        art = ImageDraw.Draw(color)
        art.polygon(corners,fill=top)
        art.line((0,left,31,bottom-1,63,right),fill=shadow)
        for _ in range(35):
            u,v = rng.randrange(1,63),rng.randrange(1,height-1)
            if shape.getpixel((u,v)):
                art.point((u,v),fill=rng.choice((shadow,shine)))
        if tile >= GROUND_TILES:
            # Join the selected diamond edges to the center for route segments.
            edges = ((15,8),(47,8),(47,24),(15,24))
            route = (tile-GROUND_TILES)%15 + 1
            surface = "#64645c" if tile < GROUND_TILES + 15 else "#327287"
            for i,edge in enumerate(edges):
                if route & (1<<i):
                    art.line((edge,(31,16)),fill=surface,width=7 if tile < GROUND_TILES + 15 else 10)
                    art.line((edge,(31,16)),fill="#dedbbb" if tile < GROUND_TILES + 15 else "#61aaa9")
            color.paste("black",mask=shape.point(lambda i:255-i))
        mask = Image.new("RGB",shape.size,"white")
        mask.paste("black",mask=shape)
        sheet.paste(color,(x,y))
        sheet.paste(mask,(mx,my))
    draw_indicators(sheet)
    return sheet
