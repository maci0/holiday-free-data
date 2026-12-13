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
        draw.ellipse((4, 4, 15, 14), outline=GOLD)
        draw.ellipse((6, 5, 13, 12), fill=("#699b87", "#8bb5a2", "#a9dbc0", "#c3e9ca", "#d6ebaf", "#b6d08a", "#8fae78")[frame])
        draw.arc((7, 6, 12, 11), 185, 285, fill="#ffffea")
    elif kind in (1, 2):
        w, h = tile.size
        draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=2, fill="#1b312f", outline=DARK_GOLD)
        for i in range(4):
            step = w // 4 - 1
            x = 4 + step * i
            draw.rectangle((x, 3, x + step - 3, h - 4), fill="#ffc046" if i < frame else "#426663")
            draw.line((x, 3, x + step - 3, 3), fill=PALE if i < frame else "#81a79a")
    elif kind == 3:
        y = (10, 7, 4, 0, 3, 10, 10)[frame]
        draw.ellipse((14, 25, 42, 31), fill="#421d14", outline=DARK_GOLD)
        draw.ellipse((14, 23, 42, 29), fill="#9c5026", outline=GOLD)
        draw.arc((14, 23, 42, 29), 45, 152, fill=PALE)
        draw.line((31, y+8, 5, 17+y//2), fill="#421d14", width=5)
        draw.line((31, y+7, 5, 16+y//2), fill="#b25a27", width=3)
        draw.line((31, y+6, 6, 15+y//2), fill=GOLD)
        draw.rounded_rectangle((26, y, 38, y+15), radius=3, fill="#542418", outline=GOLD)
        draw.rectangle((28, y+3, 34, y+12), fill="#a1471d")
        draw.line((30, y+3, 30, y+12), fill="#ed9a49")
        for band in (y+2, y+11):
            draw.rectangle((26, band, 38, band+2), fill=DARK_GOLD)
            draw.line((26, band, 37, band), fill=PALE)
            draw.line((29, band, 31, band+1), fill="#ffffda")
        if frame == 5:
            draw.line((41, 23, 45, 19), fill=PALE)
            draw.line((43, 25, 49, 24), fill=PALE)
    else:
        x = 26 + (0, 2, 1, -2)[frame]
        draw.ellipse((10, 22, 42, 29), fill="#452211", outline=GOLD)
        draw.ellipse((x-11, 7, x+11, 28), fill="#9c5723", outline=PALE)
        draw.pieslice((x-11, 7, x+10, 35), 185, 320, fill=GOLD)
        draw.arc((x-9, 9, x+8, 24), 190, 250, fill="#ffefb1", width=2)
        draw.line((x, 4, x, 8), fill=DARK_GOLD, width=3)
        draw.rounded_rectangle((x-3, 2, x+3, 5), radius=1, fill=GOLD, outline=PALE)
        draw.rectangle((x-13, 20, x+13, 24), fill=DARK_GOLD, outline="#582c13")
        draw.line((x-12, 21, x+12, 21), fill=PALE)
        draw.rectangle((x-8, 21, x-5, 23), fill="#fff1ac")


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
    draw.rectangle((232, 35, 268, 97), fill="#222e33", outline=GOLD)
    for y in (64, 73):
        draw.line((236, y, 264, y), fill=DARK_GOLD)
    draw.polygon(((245, 68), (250, 65), (255, 68), (250, 72)), fill=GOLD)
    draw.rectangle((210, 156, 234, 177), fill="#5a3820", outline="#3a2414")
    draw.rectangle((205, 153, 239, 157), fill="#6d4426", outline=DARK_GOLD)
    for x in (212, 215, 229, 232):
        draw.line((x, 158, x, 176), fill=DARK_GOLD)
    draw.rectangle((208, 174, 236, 177), fill="#5a3820", outline=DARK_GOLD)
    base = picture.copy()
    for kind, (x, y, w, h) in enumerate(PATCHES):
        tile = base.crop((x, y, x + w, y + h))
        decoration(tile, kind, 0)
        picture.paste(tile, (x, y))
    return picture, base


PADDLE_SCALE = 8
PADDLE_SIZE = (24, 68)


def auction_paddles(size: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    scale = PADDLE_SCALE
    width, height = PADDLE_SIZE
    canvas = Image.new("RGB", (size[0] * scale, size[1] * scale), "black")
    silhouette = Image.new("L", (width * scale, height * scale))
    shape = ImageDraw.Draw(silhouette)

    def box(left: int, top: int, right: int, bottom: int) -> tuple[int, int, int, int]:
        return (left * scale, top * scale, right * scale - 1, bottom * scale - 1)

    shape.rounded_rectangle(box(10, 17, 14, 62), radius=2 * scale, fill=255)
    shape.ellipse(box(3, 4, 21, 22), fill=255)
    canvas.paste(ImageOps.invert(silhouette).convert("RGB"), (0, 0))
    mask = silhouette.resize(PADDLE_SIZE, Image.Resampling.BOX).point(lambda value: 255 if value >= 128 else 0)
    native = Image.new("RGB", size, "black")
    native.paste(ImageOps.invert(mask).convert("RGB"), (0, 0))

    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 11 * scale)
    colors = ("#387c76", "#a45140", "#45648b", "#705288", "#966521", "#52723a", "#9a527a", "#3b6989")
    for seat, color in enumerate(colors, 1):
        tile = Image.new("RGB", silhouette.size, "#5f3d25")
        draw = ImageDraw.Draw(tile)
        draw.rounded_rectangle(box(10, 17, 14, 62), radius=2 * scale, fill="#745032")
        draw.line((11 * scale, 22 * scale, 11 * scale, 58 * scale), fill=GOLD, width=scale)
        draw.ellipse(box(3, 4, 21, 22), fill=GOLD)
        draw.arc(box(3,4,21,22), 155, 320, fill=PALE, width=scale)
        for y in (26, 29, 51, 54):
            draw.rectangle(box(10,y,14,y+1), fill=GOLD)
        draw.ellipse(box(4, 5, 20, 21), fill=color)
        draw.text((12 * scale, 13 * scale), str(seat), font=font, anchor="mm", fill="#fff5df")
        canvas.paste(tile, (seat * width * scale, 0), silhouette)
        native.paste(tile.resize(PADDLE_SIZE, Image.Resampling.LANCZOS), (seat * width, 0), mask)
    return native, canvas


def auction_art(name: str, size: tuple[int, int], path: Path, *, truecolor: bool = False) -> Image.Image:
    picture, base = auction_scene(path)
    # Use one palette for opaque animation patches and the surrounding scene.
    if name == "AUKTBILD":
        assert picture.size == size
        if truecolor:
            return picture
        return picture.quantize(palette=picture.quantize(colors=256), dither=Image.Dither.NONE)
    sheet = Image.new("RGB", size)
    for kind, ((x, y, w, h), positions) in enumerate(zip(PATCHES, FRAME_POSITIONS, strict=True)):
        for frame, (left, top) in enumerate(positions):
            # The native gavel layout clips two pixels from the rightmost frames.
            assert left + w <= size[0] + 2 and top + h <= size[1]
            tile = base.crop((x, y, x + w, y + h))
            decoration(tile, kind, frame)
            sheet.paste(tile, (left, top))
    return sheet if truecolor else sheet.quantize(palette=picture.quantize(colors=256), dither=Image.Dither.NONE)
