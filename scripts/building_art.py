"""Generate paired building masks, color tiles, and native HAUSPOS rows."""
import random

from PIL import Image, ImageDraw

WIDTH = 64
HEIGHT = 32
COLORS = ("#bd5d4d", "#405f7e", "#ac793c", "#655885")
VARIANT_COUNT = 20


def coordinates(frame: int) -> tuple[int, int]:
    index = frame % VARIANT_COUNT
    return index % 2 * WIDTH * 2, index // 2 * HEIGHT


def building_sheet(size: tuple[int, int], seed: int) -> Image.Image:
    sheet = Image.new("RGB", size)
    rng = random.Random(seed)
    for index in range(VARIANT_COUNT):
        x, y = coordinates(index)
        color = Image.new("RGB", (WIDTH, HEIGHT))
        shape = Image.new("1", color.size)
        art = ImageDraw.Draw(color)
        silhouette = ImageDraw.Draw(shape)
        roof_style = index % len(COLORS)
        wall_height = rng.randrange(7,17)
        left = rng.randrange(7,16)
        right = rng.randrange(48,58)
        apex = rng.randrange(25,38)
        peak = (apex, 21-wall_height-4)
        wall_top = (apex, 28-wall_height)
        lower = (apex, 29)
        outer_left = (left, 22-wall_height)
        outer_right = (right, 23-wall_height)
        faces = (
            ([outer_left,wall_top,lower,(left,22)], "#efc891"),
            ([wall_top,outer_right,(right,23),lower], "#ad8566"),
            ([peak,outer_left,wall_top], COLORS[roof_style]),
            ([peak,wall_top,outer_right], COLORS[(roof_style+1)%len(COLORS)]),
        )
        for polygon, tint in faces:
            art.polygon(polygon, fill=tint)
            silhouette.polygon(polygon, fill=1)
        for window_x in range(left+5,apex-2,7):
            window_y = 22-wall_height + (window_x-left)*6//(apex-left) + 3
            for dx in range(3):
                for dy in range(3):
                    if shape.getpixel((window_x+dx,window_y+dy)):
                        art.point((window_x+dx,window_y+dy), fill="#254f56")
        mask = Image.new("RGB", color.size, "white")
        mask.paste("black",mask=shape)
        sheet.paste(color,(x,y))
        sheet.paste(mask,(x+WIDTH,y))
    return sheet


def positions() -> list[str]:
    rows = []
    for frame in range(673):
        x,y = coordinates(frame)
        fields = (HEIGHT,WIDTH,x,y,x+WIDTH,y,7,0,0,1,0,0)
        rows.append("".join(f"{value:5d}" for value in fields))
    return rows
