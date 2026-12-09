"""Draw the auction scene and the patches copied by the Win16 animation."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

SCENE_SIZE = (344, 235)
STAGE_FRAMES = ((0, 41), (54, 41), (108, 41), (0, 75), (54, 75), (108, 75), (0, 109))
BELL_FRAMES = ((54, 109), (106, 109), (0, 143), (52, 143))
PATCHES = ((240, 77, 20, 18), (237, 53, 24, 8), (234, 37, 32, 15),
           (194, 124, 54, 34), (282, 149, 52, 30))
FRAME_POSITIONS = (
    tuple((20 * i, 0) for i in range(7)),
    tuple((24 * i, 18) for i in range(5)),
    tuple((32 * i, 26) for i in range(5)),
    STAGE_FRAMES, BELL_FRAMES,
)
GOLD = "#d7aa66"
DARK_GOLD = "#896738"
PALE = "#ffdd93"


def decoration(tile: Image.Image, kind: int, frame: int) -> None:
    draw = ImageDraw.Draw(tile)
    if kind == 0:
        draw.ellipse((3, 3, 16, 15), fill="#243e3c", outline=DARK_GOLD)
        draw.ellipse((6, 5, 13, 12), fill=("#699b87", "#8bb5a2", "#a9dbc0", "#c3e9ca", "#d6ebaf", "#b6d08a", "#8fae78")[frame])
    elif kind in (1, 2):
        w, h = tile.size
        draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=2, fill="#1b312f", outline=DARK_GOLD)
        for i in range(4):
            x = 5 + 4 * i
            draw.line((x, 3, x, h - 3), fill=GOLD if i < frame else "#53706a")
    elif kind == 3:
        rise = (0, 3, 6, 11, 7, 0, 0)[frame]
        draw.ellipse((14, 25, 42, 31), fill="#694325", outline=GOLD)
        # Side view: an upright barrel head striking the round block, handle out to the left.
        draw.line((28, 18 - rise, 6, 22 - rise // 2), fill="#56301f", width=4)
        draw.line((28, 17 - rise, 7, 21 - rise // 2), fill=GOLD)
        draw.rounded_rectangle((27, 10 - rise, 37, 25 - rise), radius=3, fill="#77472b", outline=GOLD)
        for y in (13 - rise, 22 - rise):
            draw.line((28, y, 36, y), fill=PALE)
        if frame == 5:
            draw.line((41, 23, 45, 19), fill=PALE)
    else:
        offset = (0, 2, 1, -2)[frame]
        draw.ellipse((10, 23, 42, 29), fill="#694325", outline=GOLD)
        draw.ellipse((16 + offset, 6, 36 + offset, 25), fill=GOLD, outline="#624321")
        draw.rectangle((13 + offset, 20, 39 + offset, 24), fill=DARK_GOLD, outline=PALE)
        draw.ellipse((23 + offset, 3, 28 + offset, 8), fill=PALE)


def auction_scene(path: Path) -> tuple[Image.Image, Image.Image]:
    with Image.open(path) as master:
        picture = ImageOps.fit(master.convert("RGB"), SCENE_SIZE, Image.Resampling.LANCZOS)
    picture = ImageEnhance.Brightness(picture).enhance(.73)
    draw = ImageDraw.Draw(picture)
    draw.rectangle((49, 37, 183, 171), fill="#1f2725", outline=GOLD, width=2)
    draw.rectangle((52, 40, 180, 168), outline="#626c55")
    draw.rectangle((0, 0, 339, 234), outline="#684d37")
    # Bid board hung from the roof beam behind the three lamp patches, and a lectern from the
    # gavel's base down to the counter top at y 177, so neither floats over the sea view.
    for x in (238, 262):
        draw.line((x, 18, x, 33), fill="#3a2414", width=2)
    draw.rectangle((230, 33, 270, 99), fill="#4a2e1c", outline=DARK_GOLD)
    draw.rectangle((210, 156, 234, 177), fill="#5a3820", outline="#3a2414")
    draw.rectangle((205, 153, 239, 157), fill="#6d4426", outline=DARK_GOLD)
    base = picture.copy()
    for kind, (x, y, w, h) in enumerate(PATCHES):
        tile = base.crop((x, y, x + w, y + h))
        decoration(tile, kind, 0)
        picture.paste(tile, (x, y))
    return picture, base


def auction_art(name: str, size: tuple[int, int], path: Path) -> Image.Image:
    if name == "AUKTHAND":
        image = Image.new("RGB", size, "black")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=10)
        colors = ("#548f89", "#b26551", "#607fa5", "#876c9c", "#c38c4b", "#6d8f4d", "#ba7b9b", "#578dac")
        draw.rectangle((0, 0, 23, 67), fill="white")
        draw.ellipse((3, 4, 20, 21), fill="black")
        draw.rounded_rectangle((10, 17, 13, 61), radius=1, fill="black")
        for seat, color in enumerate(colors, 1):
            x = seat * 24
            draw.rounded_rectangle((x + 10, 17, x + 13, 61), radius=1, fill=DARK_GOLD)
            draw.ellipse((x + 3, 4, x + 20, 21), fill=color, outline=PALE)
            draw.text((x + 12, 12), str(seat), font=font, anchor="mm", fill="#fff5df")
        return image
    picture, base = auction_scene(path)
    # Use one palette for opaque animation patches and the surrounding scene.
    palette = picture.quantize(colors=256)
    if name == "AUKTBILD":
        assert picture.size == size
        return picture.quantize(palette=palette, dither=Image.Dither.NONE)
    sheet = Image.new("RGB", size)
    for kind, ((x, y, w, h), positions) in enumerate(zip(PATCHES, FRAME_POSITIONS, strict=True)):
        for frame, (left, top) in enumerate(positions):
            # The native gavel layout clips two pixels from the rightmost frames.
            assert left + w <= size[0] + 2 and top + h <= size[1]
            tile = base.crop((x, y, x + w, y + h))
            decoration(tile, kind, frame)
            sheet.paste(tile, (left, top))
    return sheet.quantize(palette=palette, dither=Image.Dither.NONE)
