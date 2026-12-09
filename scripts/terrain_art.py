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


def rectangle(tile: int) -> tuple[int, int, int, int, int, int]:
    x,y = tile%7*WIDTH*2,tile//7*HEIGHT
    return HEIGHT,x,y,WIDTH,x+WIDTH,y


def fields(rows: Iterable[Iterable[int]]) -> list[str]:
    return ["".join(f"{value:5d}" for value in row) for row in rows]


def group_tiles() -> list[int]:
    return [
        terrain*16+(slope*3+variant)%16 for terrain,slope,count,_ in frames()
        for variant in range(count)
    ]


def terrain_tables() -> dict[str, list[str]]:
    graphics = [(HEIGHT, sy, sx, WIDTH, my, mx)
                for _,sx,sy,_,mx,my in (rectangle(i%112) for i in range(133))]
    # The border renderer reads row 54's source Y and X directly.
    graphics[54] = graphics[2*16]
    return {
        "GFXPOS": fields(graphics),
        "GROUNDNR": fields((count,first) for _,_,count,first in frames()),
        "GROUNPOS": fields(rectangle(tile) for tile in group_tiles()),
        "STRASPOS": fields(rectangle(80+i%16) for i in range(45)),
        "FLUSSPOS": fields(rectangle(96+i%16) for i in range(40)),
    }


def ground_atlas(size: tuple[int, int], seed: int) -> Image.Image:
    sheet = Image.new("RGB",size)
    rng = random.Random(seed)
    for tile in range(112):
        x,y = rectangle(tile)[1:3]
        terrain = tile//16 if tile < 80 else 1
        top,shadow,shine = PALETTES[terrain]
        shape = Image.new("1",(WIDTH,HEIGHT))
        color = Image.new("RGB",shape.size)
        corners = ((0,16),(31,0),(63,16),(31,31))
        ImageDraw.Draw(shape).polygon(corners,fill=1)
        art = ImageDraw.Draw(color)
        art.polygon(corners,fill=top)
        art.line((0,16,31,31,63,16),fill=shadow)
        for _ in range(35):
            u,v = rng.randrange(1,63),rng.randrange(1,31)
            if shape.getpixel((u,v)):
                art.point((u,v),fill=rng.choice((shadow,shine)))
        if tile >= 80:
            # Join the selected diamond edges to the center for route segments.
            edges = ((15,8),(47,8),(47,24),(15,24))
            route = tile%16 or 15
            surface = "#64645c" if tile < 96 else "#327287"
            for i,edge in enumerate(edges):
                if route & (1<<i):
                    art.line((edge,(31,16)),fill=surface,width=7 if tile<96 else 10)
                    art.line((edge,(31,16)),fill="#dedbbb" if tile<96 else "#61aaa9")
            color.paste("black",mask=shape.point(lambda i:255-i))
        mask = Image.new("RGB",shape.size,"white")
        mask.paste("black",mask=shape)
        sheet.paste(color,(x,y))
        sheet.paste(mask,(x+WIDTH,y))
    return sheet
