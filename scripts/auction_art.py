"""Draw the auction scene and the patches copied by the Win16 animation."""

from math import atan2, degrees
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
SHADOW = "#302018"


def stage_prop(tile: Image.Image, kind: int, frame: int) -> None:
    scale = 4
    layer = Image.new("RGBA", (tile.width*scale, tile.height*scale))
    draw = ImageDraw.Draw(layer)

    def box(x: float, y: float, w: float, h: float) -> tuple[int, int, int, int]:
        return (round(x*scale), round(y*scale), round((x+w)*scale)-1, round((y+h)*scale)-1)

    if kind == 3:
        # The ringed striking block stands at the edge of the lectern.
        draw.ellipse(box(10, 26, 39, 7), fill=(28, 9, 5, 125))
        draw.ellipse(box(10, 24, 35, 8), fill="#502715", outline=SHADOW, width=2*scale)
        draw.ellipse(box(10, 22, 35, 8), fill="#af7240", outline="#5d361e", width=scale)
        draw.arc(box(12, 23, 31, 5), 188, 330, fill=PALE, width=scale)
        draw.arc(box(14, 24, 27, 4), 25, 130, fill="#6f3720", width=scale)
        cy = (17, 14, 11, 9, 12, 18, 17)[frame]
        handle = (6*scale, 23*scale, 33*scale, cy*scale)
        draw.line(handle, fill=SHADOW, width=5*scale)
        draw.line(handle, fill="#a86438", width=3*scale)
        draw.line((6*scale, 22*scale, 33*scale, (cy-1)*scale), fill="#da965a", width=scale)
        draw.ellipse(box(3, 20.5, 6, 5), fill="#935332", outline=SHADOW, width=scale//2)
        head = Image.new("RGBA", (20*scale, 20*scale))
        crown = ImageDraw.Draw(head)
        crown.rounded_rectangle(box(4, 2, 12, 16), radius=2*scale, fill=SHADOW)
        crown.rounded_rectangle(box(5, 3, 10, 14), radius=scale, fill="#8c4b2c")
        crown.rectangle(box(6, 4, 3, 12), fill="#bc7745")
        for y in (4, 13):
            crown.rectangle(box(4.5, y, 11, 3), fill=DARK_GOLD)
            crown.rectangle(box(5, y, 7, 1), fill=PALE)
            crown.rectangle(box(5, y+1, 4, 1.5), fill=GOLD)
        head = head.rotate(degrees(atan2(23-cy, 27)), Image.Resampling.BICUBIC)
        layer.alpha_composite(head, (23*scale, (cy-10)*scale))
    else:
        x = 26 + (0, 2, 1, -2)[frame]
        draw.ellipse(box(7, 24, 39, 5), fill=(25, 10, 5, 145))
        draw.ellipse(box(8, 21, 37, 8), fill="#49291d", outline=SHADOW, width=scale)
        draw.ellipse(box(9, 21, 35, 5), fill="#c18b4d")
        draw.rectangle(box(x-13, 16, 26, 5), fill="#a06831")
        draw.pieslice(box(x-13, 7, 26, 22), 180, 360, fill="#ae743e", outline="#6f4326", width=scale)
        draw.pieslice(box(x-12, 8, 23, 19), 184, 343, fill="#e9b765")
        draw.ellipse(box(x-8, 10, 9, 7), fill="#f7d387")
        draw.arc(box(x-11, 9, 20, 19), 195, 262, fill="#ffedb5", width=scale)
        draw.rounded_rectangle(box(x-15, 19, 30, 5), radius=scale, fill="#9a622d", outline=SHADOW)
        draw.rectangle(box(x-12, 20, 25, 1.5), fill="#f3cc78")
        draw.rectangle(box(x-1, 5, 2, 4), fill=DARK_GOLD)
        draw.rounded_rectangle(box(x-3, 3, 6, 3), radius=scale, fill=PALE, outline="#62391d")
    layer = layer.resize(tile.size, Image.Resampling.LANCZOS)
    tile.paste(layer, mask=layer)


def decoration(tile: Image.Image, kind: int, frame: int) -> None:
    draw = ImageDraw.Draw(tile)
    if kind == 0:
        draw.ellipse((3, 2, 16, 15), fill="#37413b", outline="#876741")
        draw.arc((4, 3, 15, 14), 181, 300, fill=GOLD)
        glass = ("#315952", "#619787", "#82b9a0", "#bedda2", "#f3e396", "#ddc279", "#a3aa6d")
        draw.ellipse((6, 5, 13, 12), fill=glass[frame])
        draw.arc((6, 5, 13, 12), 185, 280, fill="#bcd8bc" if frame < 3 else "#fff7cb")
        draw.point((8, 7), fill=PALE if frame >= 3 else "#8cb3a2")
    elif kind in (1, 2):
        w, h = tile.size
        draw.rounded_rectangle((1, 1, w-2, h-2), radius=2, fill="#1a2927", outline="#8f7451")
        for index in range(4):
            step = (w-4)//4
            left = 3 + index*step
            right = left + step - 2
            lit = index < frame
            body = ("#d4a456" if kind == 2 else "#78b3a1") if lit else "#3d5650"
            top = PALE if lit else "#566e63"
            draw.rectangle((left, 3, right, h-4 if kind == 2 else 5), fill=body)
            draw.line((left, 3, right, 3), fill=top)
            if kind == 2:
                draw.line((left, h-4, right, h-4), fill="#b9813c" if lit else "#2b3c35")
    else:
        stage_prop(tile, kind, frame)


def auction_scene(path: Path) -> tuple[Image.Image, Image.Image]:
    with Image.open(path) as master:
        picture = ImageOps.fit(master.convert("RGB"), SCENE_SIZE, Image.Resampling.LANCZOS)
    picture = ImageEnhance.Brightness(picture).enhance(.9)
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

    # Hang the annunciator from the beam and anchor the lectern to the counter.
    for x in (238, 262):
        draw.line((x, 17, x, 34), fill=SHADOW, width=2)
        draw.line((x+1, 19, x+1, 33), fill="#b48952")
    draw.rounded_rectangle((230, 33, 270, 100), radius=3, fill=SHADOW)
    draw.rounded_rectangle((230, 32, 269, 97), radius=3, fill="#8e6845", outline="#4c351e")
    draw.rectangle((232, 34, 267, 95), fill="#293b36", outline="#c09762")
    draw.line((234, 63, 265, 63), fill="#697768")
    draw.line((234, 74, 265, 74), fill="#5b6859")
    for x in (243, 249, 255):
        draw.line((x, 66, x, 70), fill="#a1825b")
    draw.polygon(((207, 153), (240, 151), (243, 156), (240, 159), (239, 175), (242, 178),
                  (205, 179), (205, 175), (209, 173), (209, 158)), fill=SHADOW)
    draw.polygon(((210, 156), (239, 156), (237, 176), (211, 176)), fill="#81512f", outline="#59361f")
    draw.rectangle((213, 159, 234, 171), fill="#69422a", outline="#9b7248")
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
