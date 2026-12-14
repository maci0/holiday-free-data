"""Draw the auction scene and the patches copied by the Win16 animation."""

from math import atan2, degrees
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from main_toolbar import gradient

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
SHADOW = "#302018"


def stage_prop(tile: Image.Image, kind: int, frame: int) -> None:
    scale = 4
    layer = Image.new("RGBA", (tile.width*scale, tile.height*scale))
    draw = ImageDraw.Draw(layer)

    def box(x: float, y: float, w: float, h: float) -> tuple[int, int, int, int]:
        return (round(x*scale), round(y*scale), round((x+w)*scale)-1, round((y+h)*scale)-1)

    width, height = tile.size
    contact = Image.new("RGBA", layer.size)
    ImageDraw.Draw(contact).ellipse(box(7, height-8, width-11, 7), fill=(27, 11, 6, 190))
    layer.alpha_composite(contact.filter(ImageFilter.GaussianBlur(1.25*scale)))
    if kind == 3:
        draw.ellipse(box(10, 24, 35, 8), fill="#4a2718", outline=SHADOW, width=scale)
        draw.ellipse(box(10, 22, 35, 8), fill="#925432", outline="#633622", width=scale)
        for inset, color in ((0, "#bd8751"), (2, "#e2ae70"), (5, "#aa7444"), (8, "#c59059")):
            draw.arc(box(11+inset, 22.5+inset*.1, 33-inset*2, 6-inset*.24), 172, 355,
                     fill=color, width=scale//2)
        draw.arc(box(13, 24, 28, 5), 4, 148, fill="#583721", width=scale//2)
        draw.arc(box(12, 24, 31, 7), 12, 144, fill="#bd8651", width=scale//2)
        cy = (17, 14, 11, 9, 12, 18, 17)[frame]
        handle = (6*scale, 23*scale, 33*scale, cy*scale)
        draw.line(handle, fill=SHADOW, width=5*scale)
        draw.line(handle, fill="#a86438", width=3*scale)
        draw.line((6*scale, 22*scale, 33*scale, (cy-1)*scale), fill="#e2a063", width=scale//2)
        draw.ellipse(box(3, 20.5, 6, 5), fill="#935332", outline=SHADOW, width=scale//2)
        head = Image.new("RGBA", (20*scale, 20*scale))
        crown = ImageDraw.Draw(head)
        crown.rounded_rectangle(box(4, 2, 12, 16), radius=2*scale, fill=SHADOW)
        cylinder = gradient((14*scale, 10*scale), "#e2a46a", "#8b4b2d", "#3e2119").transpose(Image.Transpose.TRANSPOSE)
        head.paste(cylinder, (5*scale, 3*scale))
        for y in (3, 14):
            crown.rounded_rectangle(box(4.5, y, 11, 3), radius=scale//2, fill=DARK_GOLD)
            crown.line((5*scale, (y+.5)*scale, 12*scale, (y+.5)*scale), fill=PALE, width=scale//2)
            crown.rectangle(box(6, y+1, 3, 1.3), fill=GOLD)
            crown.line((10*scale, (y+2.25)*scale, 14*scale, (y+2.25)*scale), fill="#604126", width=scale//2)
        head = head.rotate(degrees(atan2(23-cy, 27)), Image.Resampling.BICUBIC)
        layer.alpha_composite(head, (23*scale, (cy-10)*scale))
    else:
        x = 26 + (0, 2, 1, -2)[frame]
        draw.ellipse(box(8, 21, 37, 8), fill="#38241a", outline=SHADOW, width=scale)
        draw.ellipse(box(9, 21, 35, 6), fill="#a5754c", outline="#5b3c2a", width=scale//2)
        draw.arc(box(10, 22, 33, 6), 15, 142, fill="#c99d68", width=scale//2)
        metal = gradient((26*scale, 14*scale), "#ffe0a1", "#b77729", "#5e361b").convert("RGBA")
        mask = Image.new("L", metal.size)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.pieslice(box(0, 0, 26, 23), 180, 360, fill=255)
        mask_draw.rectangle(box(0, 10.5, 26, 3.5), fill=255)
        metal.putalpha(mask)
        layer.alpha_composite(metal, ((x-13)*scale, 7*scale))
        draw.arc(box(x-12, 7.5, 24, 22), 182, 340, fill="#a87438", width=scale//2)
        draw.arc(box(x-10, 9, 19, 18), 192, 256, fill="#fff2bd", width=scale//2)
        draw.ellipse(box(x-7, 10, 3, 1.4), fill="#fff2c5")
        draw.rounded_rectangle(box(x-15, 19, 30, 5), radius=scale, fill="#7d4d2a", outline=SHADOW)
        draw.line(((x-13)*scale, 20*scale, (x+12)*scale, 20*scale), fill="#e9bd6d", width=scale//2)
        draw.arc(box(x-13, 19, 26, 4), 13, 157, fill="#d59753", width=scale//2)
        draw.rectangle(box(x-1, 5, 2, 4), fill=DARK_GOLD)
        draw.rounded_rectangle(box(x-3, 3, 6, 3), radius=scale, fill=PALE, outline="#88582d")
    layer = layer.resize(tile.size, Image.Resampling.LANCZOS)
    tile.paste(layer, mask=layer)


def decoration(tile: Image.Image, kind: int, frame: int) -> None:
    draw = ImageDraw.Draw(tile)
    if kind == 0:
        draw.ellipse((2, 3, 17, 16), fill="#152125")
        draw.ellipse((3, 2, 16, 15), fill="#56412d", outline="#a17c4c")
        draw.arc((3, 2, 16, 15), 181, 294, fill=GOLD)
        glass = ("#315952", "#619787", "#82b9a0", "#bedda2", "#f3e396", "#ddc279", "#a3aa6d")
        lens = gradient((10, 10), "#d6e3b7" if frame else "#779487", glass[frame], "#183c3b")
        mask = Image.new("L", lens.size)
        ImageDraw.Draw(mask).ellipse((0, 0, 9, 9), fill=255)
        tile.paste(lens, (5, 4), mask)
        draw.arc((6, 5, 13, 12), 198, 274, fill="#bcd8bc" if frame < 3 else "#fff7cb")
        draw.arc((6, 5, 13, 12), 14, 140, fill="#2a5149")
        draw.point((8, 6), fill=PALE if frame >= 3 else "#8cb3a2")
    elif kind in (1, 2):
        w, h = tile.size
        draw.rounded_rectangle((1, 1, w-2, h-2), radius=2, fill="#1a2927", outline="#8f7451")
        for index in range(4):
            step = (w-4)//4
            left = 3 + index*step
            right = left + step - 2
            lit = index < frame
            body = ("#d4a456" if kind == 2 else "#78b3a1") if lit else "#3d5650"
            top = PALE if lit else "#657d6e"
            bottom = ("#8d5c2c" if kind == 2 else "#3e7168") if lit else "#273b36"
            bulb = gradient((right-left+1, h-6 if kind == 2 else 3), top, body, bottom)
            tile.paste(bulb, (left, 3))
    else:
        stage_prop(tile, kind, frame)


def auction_scene(path: Path) -> tuple[Image.Image, Image.Image]:
    with Image.open(path) as master:
        picture = ImageOps.fit(master.convert("RGB"), SCENE_SIZE, Image.Resampling.LANCZOS)
    picture = ImageEnhance.Brightness(picture).enhance(.94)
    picture = picture.filter(ImageFilter.UnsharpMask(radius=.7, percent=46, threshold=4))
    draw = ImageDraw.Draw(picture)
    # A mitred frame follows the edges of the lot bitmap at (54, 42, 125, 125).
    draw.rectangle((47, 35, 187, 174), fill="#2c1b12")
    draw.rectangle((49, 36, 184, 171), fill="#292f29", outline="#512c1e")
    draw.polygon(((50, 37), (183, 37), (179, 41), (54, 41)), fill="#c29762")
    draw.polygon(((50, 37), (54, 41), (54, 167), (50, 170)), fill="#a17648")
    draw.polygon(((54, 167), (178, 167), (183, 170), (50, 170)), fill="#845431")
    draw.polygon(((178, 41), (183, 37), (183, 170), (178, 167)), fill="#62452c")
    draw.rectangle((52, 39, 181, 168), outline="#e3b575")
    draw.rectangle((53, 41, 179, 167), outline="#211a17")
    draw.line((50, 38, 181, 38), fill="#f7d59b")
    draw.line((182, 39, 182, 168), fill="#453221")
    draw.line((50, 169, 182, 169), fill="#51341f")
    draw.line((48, 171, 185, 171), fill="#281a17")

    # Hang the annunciator from the beam and anchor the lectern to the counter.
    for x in (238, 262):
        draw.line((x, 17, x, 34), fill=SHADOW, width=2)
        draw.line((x+1, 19, x+1, 33), fill="#b48952")
    draw.rounded_rectangle((230, 33, 270, 100), radius=3, fill=SHADOW)
    draw.rounded_rectangle((230, 32, 269, 97), radius=3, fill="#8e6845", outline="#4c351e")
    picture.paste(gradient((34, 60), "#38483e", "#2f403a", "#18292a"), (233, 35))
    draw.rectangle((232, 34, 267, 95), outline="#c09762")
    draw.line((232, 34, 267, 34), fill="#e2bb7e")
    draw.line((234, 63, 265, 63), fill="#697768")
    draw.line((234, 74, 265, 74), fill="#5b6859")
    for x in (243, 249, 255):
        draw.line((x, 66, x, 70), fill="#a1825b")
    draw.polygon(((207, 153), (240, 151), (243, 156), (240, 159), (239, 175), (242, 178),
                  (205, 179), (205, 175), (209, 173), (209, 158)), fill=SHADOW)
    draw.polygon(((210, 156), (239, 156), (237, 176), (211, 176)), fill="#81512f", outline="#59361f")
    picture.paste(gradient((22, 13), "#925e38", "#5d3823", "#a77346"), (213, 159))
    draw.rectangle((213, 159, 234, 171), outline="#9b7248")
    draw.line((214, 160, 233, 160), fill="#3d261d")
    draw.line((215, 171, 233, 171), fill="#c49462")
    draw.line((211, 159, 212, 174), fill="#d19b67")
    draw.rectangle((207, 154, 242, 157), fill="#744324", outline="#a5774a")
    draw.line((207, 154, 240, 154), fill=GOLD)
    draw.line((209, 176, 239, 176), fill="#b0824a")
    draw.rectangle((0, 0, 339, 234), outline="#523925")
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
        tile = Image.new("RGB", silhouette.size, "#3e2a20")
        draw = ImageDraw.Draw(tile)
        draw.rounded_rectangle(box(10, 17, 14, 62), radius=2*scale, fill="#8f5e39", outline="#4b3124",
                               width=scale//2)
        draw.line((11*scale, 22*scale, 11*scale, 59*scale), fill="#cd9f69", width=scale//2)
        for top in (24, 54):
            draw.rectangle(box(10, top, 14, top+4), fill=DARK_GOLD)
            draw.rectangle(box(10, top+1, 14, top+2), fill=GOLD)
            draw.line((11*scale, top*scale, 11*scale, (top+3)*scale), fill=PALE, width=scale//2)
        draw.ellipse(box(3, 4, 21, 22), fill=GOLD, outline="#715033", width=scale//2)
        draw.arc(box(3, 4, 21, 22), 158, 303, fill=PALE, width=scale)
        enamel = ImageOps.colorize(Image.linear_gradient("L"), color, "#151c1b")
        enamel = enamel.resize((16*scale, 16*scale), Image.Resampling.BICUBIC)
        inset = Image.new("L", enamel.size)
        ImageDraw.Draw(inset).ellipse(box(0, 0, 16, 16), fill=255)
        tile.paste(enamel, (4*scale, 5*scale), inset)
        draw.arc(box(4, 5, 20, 21), 195, 272, fill=color, width=scale//2)
        draw.text((12*scale, 13*scale), str(seat), font=font, anchor="mm", fill="#fff3d5",
                  stroke_width=scale//2, stroke_fill="#242420")
        canvas.paste(tile, (seat * width * scale, 0), silhouette)
        native.paste(tile.resize(PADDLE_SIZE, Image.Resampling.LANCZOS), (seat * width, 0), mask)
    return native, canvas


def auction_art(name: str, size: tuple[int, int], path: Path, *, truecolor: bool = False) -> Image.Image:
    picture, base = auction_scene(path)
    sheet = Image.new("RGB", (160, 174))
    for kind, ((x, y, w, h), positions) in enumerate(zip(PATCHES, FRAME_POSITIONS, strict=True)):
        for frame, (left, top) in enumerate(positions):
            # The native gavel layout clips two pixels from the rightmost frames.
            assert left + w <= sheet.width + 2 and top + h <= sheet.height
            tile = base.crop((x, y, x + w, y + h))
            decoration(tile, kind, frame)
            sheet.paste(tile, (left, top))
    result = picture if name == "AUKTBILD" else sheet
    assert result.size == size
    if truecolor:
        return result
    # Include the active frames in the shared palette so the lamp colors survive indexing.
    swatch = ImageOps.expand(picture, (0, 0, 0, sheet.height))
    swatch.paste(sheet, (0, picture.height))
    return result.quantize(palette=swatch.quantize(colors=256), dither=Image.Dither.NONE)
