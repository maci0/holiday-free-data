"""Draw original isometric landmarks for the auction rewards."""

from PIL import Image, ImageDraw

from news_media import AUCTION_LANDMARKS

SCALE = 8
HEIGHT = 112
CELL_HEIGHT = 32
EMPTY_LARGE_FRAMES = (2, 5, 6, 7, 8)
ROW_LENGTH = 5
FIRST_Y = 872
KINDS = tuple(AUCTION_LANDMARKS)
FRAME_COUNTS = {
    kind: 9 if kind in (60, 108) else 1 if kind == 110 else 4 for kind in KINDS
}
ATLAS_HEIGHT = (
    FIRST_Y + (sum(FRAME_COUNTS.values()) + ROW_LENGTH - 1) // ROW_LENGTH * HEIGHT
)
STONE = ("#b1a691", "#766e62", "#968778")
SANDSTONE = ("#f0d39c", "#a5744e", "#ca9b67")
LIGHT_STONE = ("#eee2bf", "#9d8466", "#c6ae87")
PATINA = ("#a1c4a2", "#3f6c69", "#66988a")
IRON = "#68463e"


def landmark(kind: int) -> Image.Image:
    width = 64 if kind == 110 else 128
    image = Image.new("RGBA", (width * SCALE, HEIGHT * SCALE))
    draw = ImageDraw.Draw(image)

    def point(x: float, y: float, z: float = 0) -> tuple[int, int]:
        return round((width / 2 + x - y) * SCALE), round((86 + (x + y) / 2 - z) * SCALE)

    def box(
        x: float,
        y: float,
        w: float,
        d: float,
        z: float,
        h: float,
        palette: tuple[str, str, str] = STONE,
    ) -> None:
        a, b, c, e = (
            point(u, v, z + h)
            for u, v in ((x, y), (x + w, y), (x + w, y + d), (x, y + d))
        )
        low_b, low_c, low_e = (
            point(x + w, y, z),
            point(x + w, y + d, z),
            point(x, y + d, z),
        )
        draw.polygon((b, c, low_c, low_b), fill=palette[1])
        draw.polygon((c, e, low_e, low_c), fill=palette[2])
        draw.polygon((a, b, c, e), fill=palette[0])

    def beam(
        a: tuple[float, float, float],
        b: tuple[float, float, float],
        color: str,
        weight: float,
    ) -> None:
        draw.line((point(*a), point(*b)), fill=color, width=round(weight * SCALE))

    plinth = 11 if kind == 110 else 23
    box(-plinth, -plinth, 2 * plinth, 2 * plinth, 0, 3, LIGHT_STONE)
    box(
        -plinth + 3,
        -plinth + 3,
        2 * plinth - 6,
        2 * plinth - 6,
        3,
        1,
        ("#bfc097", "#77795c", "#989b77"),
    )

    if kind == 29:
        for x, y in ((-15, -6), (-4, -5), (8, -4)):
            box(x, y, 8, 7, 4, 11)
            box(x + 0.6, y + 0.4, 7, 6, 15, 15)
            box(x + 2, y + 4, 4, 4, 19, 5, ("#a4a18b", "#696155", "#867e6d"))
            beam((x + 1, y + 7, 25), (x + 6, y + 7, 25), "#544d46", 1)

    elif kind == 30:
        stones = (
            (-14, -12),
            (-6, -14),
            (6, -14),
            (14, -8),
            (-15, -3),
            (15, 2),
            (-14, 8),
            (-7, 15),
            (6, 14),
            (13, 8),
        )
        for x, y in sorted(stones, key=lambda pair: sum(pair)):
            box(x - 2, y - 2, 5, 5, 4, 13)
        for x, y, w, d in (
            (-16, -14, 15, 5),
            (4, -16, 12, 5),
            (12, -9, 5, 12),
            (-17, 5, 5, 9),
            (-9, 12, 17, 5),
        ):
            box(x, y, w, d, 17, 3)
        box(-4, -3, 8, 5, 4, 2)

    elif kind == 35:
        box(-10, -9, 20, 18, 4, 5, LIGHT_STONE)
        box(-8, -7, 16, 14, 9, 12, LIGHT_STONE)
        box(-9, -8, 18, 16, 21, 2, LIGHT_STONE)
        box(-5, -5, 10, 10, 23, 18, PATINA)
        draw.polygon(
            (point(-5, 4, 23), point(-2, 4, 47), point(4, 5, 47), point(6, 7, 23)),
            fill="#76a18a",
        )
        box(-3, -3, 6, 6, 44, 8, PATINA)
        beam((3, 1, 42), (12, -1, 61), "#79a58d", 3)
        beam((12, -1, 61), (12, -1, 67), "#ffd677", 2.6)
        for x in (-5, 0, 5):
            beam((0, 0, 50), (x, 3, 56), "#acd1a8", 1.1)

    elif kind == 37:
        for level in range(7):
            x = -9 + level * 0.9
            y = -8 + level * 0.2
            z = 4 + level * 8
            box(x, y, 16, 15, z, 7, LIGHT_STONE)
            box(x - 0.6, y - 0.6, 17.2, 16.2, z + 6, 2)
            for i in (3, 7, 11):
                beam((x + i, y + 15, z + 2), (x + i, y + 15, z + 5), "#746b60", 1.4)
        box(-3.5, -4, 12, 11, 60, 5, LIGHT_STONE)

    elif kind == 60:
        for x, y in ((-15, -15), (13, -15), (-15, 13), (13, 13)):
            box(x, y, 5, 5, 4, 3, LIGHT_STONE)
        for a, b in ((-14, -14), (14, -14), (-14, 14), (14, 14)):
            shank = (
                (a, b, 7),
                (a * 0.47, b * 0.47, 28),
                (a * 0.18, b * 0.18, 59),
                (0, 0, 76),
            )
            for start, end in zip(shank, shank[1:]):
                beam(start, end, IRON, 2.3)
                beam(
                    (start[0] + 0.6, start[1], start[2]),
                    (end[0] + 0.6, end[1], end[2]),
                    "#a97450",
                    0.75,
                )
        for z, span in ((17, 10.5), (27, 8), (42, 5.3), (58, 3.2), (68, 1.7)):
            box(-span, -span, 2 * span, 2 * span, z, 1.4, ("#b0805b", IRON, "#906143"))
        beam((0, 0, 73), (0, 0, 82), "#ad8160", 1.3)

    elif kind == 108:
        box(-16, -10, 32, 20, 4, 3, SANDSTONE)
        box(-13, -7, 20, 14, 7, 10, SANDSTONE)
        for y in (-8, 5):
            box(4, y, 13, 4, 7, 4, SANDSTONE)
        box(0, -7, 9, 14, 15, 13, SANDSTONE)
        draw.polygon(
            (point(1, -7, 27), point(8, -7, 27), point(9, -5, 32), point(1, -5, 32)),
            fill="#e8ca8f",
        )
        draw.polygon(
            (point(8, -7, 27), point(8, 7, 27), point(9, 5, 32), point(9, -5, 32)),
            fill="#ad8057",
        )
        box(7, -4, 4, 8, 23, 6, LIGHT_STONE)
        beam((11, -3, 26), (11, 3, 26), "#835637", 1)
        beam((11, -3, 28), (11, -1, 28), "#664937", 0.7)
        beam((11, 1, 28), (11, 3, 28), "#664937", 0.7)

    elif kind == 110:
        box(-9, -9, 18, 18, 4, 5, LIGHT_STONE)
        box(-7, -7, 14, 14, 9, 49, SANDSTONE)
        for z in (15, 25, 35, 45, 54):
            for x in (-4.5, -0.5, 3.5):
                beam((x, 7, z), (x, 7, z + 5), "#704d3e", 1.2)
        box(-8, -8, 16, 16, 58, 11, LIGHT_STONE)
        for x, y in ((0, 8), (8, 0)):
            center = point(x, y, 63)
            rad = 2 * SCALE
            draw.ellipse(
                (center[0] - rad, center[1] - rad, center[0] + rad, center[1] + rad),
                fill="#f9edc0",
                outline="#674d44",
            )
            draw.line(
                (center, (center[0], center[1] - rad + 1)),
                fill="#514940",
                width=SCALE // 3,
            )
        a, b, c, d = (point(x, y, 69) for x, y in ((-9, -9), (9, -9), (9, 9), (-9, 9)))
        draw.polygon((a, b, point(0, 0, 84)), fill="#476059")
        draw.polygon((b, c, point(0, 0, 84)), fill="#324744")
        draw.polygon((c, d, point(0, 0, 84)), fill="#688075")
        beam((0, 0, 81), (0, 0, 85), "#ead094", 1)

    elif kind == 125:
        a, b, c, d = (
            point(x, y, 4) for x, y in ((-19, -19), (19, -19), (19, 19), (-19, 19))
        )
        tip = point(0, 0, 46)
        draw.polygon((a, b, tip), fill="#efd29c")
        draw.polygon((b, c, tip), fill="#bb8757")
        draw.polygon((c, d, tip), fill="#dfb17a")
        for tier in range(1, 8):
            f = tier / 8
            z = 4 + 42 * f
            side = 19 * (1 - f)
            beam((side, -side, z), (side, side, z), "#c99866", 0.65)
            beam((side, side, z), (-side, side, z), "#e9c390", 0.7)
        box(-4, 14, 8, 10, 4, 5, SANDSTONE)

    else:
        for x in (-19, -12, -5, 2, 9, 16):
            box(x, -5, 4, 10, 4, 22, LIGHT_STONE)
        box(-21, -7, 44, 14, 26, 5, LIGHT_STONE)
        box(-22, -8, 46, 16, 31, 2)
        box(-8, -5, 16, 10, 33, 4, LIGHT_STONE)
        for x in (-6, -2, 2, 6):
            box(x, -1, 2, 3, 37, 4, PATINA)
        beam((0, 2, 40), (0, 2, 47), "#4e766b", 1.5)
        beam((-4, 2, 44), (4, 2, 44), "#668c78", 2)
    return image


def atlas_position(kind: int, frame: int) -> tuple[int, int]:
    index = KINDS.index(kind)
    slot = sum(FRAME_COUNTS[k] for k in KINDS[:index]) + frame
    return slot % ROW_LENGTH * 128, FIRST_Y + slot // ROW_LENGTH * HEIGHT


def landmark_tiles(master: Image.Image, kind: int) -> list[Image.Image]:
    art = master.resize((master.width // SCALE, HEIGHT), Image.Resampling.LANCZOS)
    if kind == 110:
        return [art]
    split = HEIGHT - CELL_HEIGHT
    bounds = (
        (48, 0, 80, split),
        (80, 0, 128, HEIGHT),
        (0, 0, 48, HEIGHT),
        (48, split, 80, HEIGHT),
    )
    tiles = []
    for region, origin in zip(bounds, (32, 64, 0, 32), strict=True):
        tile = Image.new("RGBA", (64, HEIGHT))
        tile.paste(art.crop(region), (region[0] - origin, region[1]))
        tiles.append(tile)
    if FRAME_COUNTS[kind] == 4:
        return tiles
    # Both large landmarks occupy nine map cells. Keep terrain visible beyond the plinth.
    blank = Image.new("RGBA", (64, HEIGHT))
    rendered = iter(tiles)
    return [
        blank if frame in EMPTY_LARGE_FRAMES else next(rendered) for frame in range(9)
    ]
