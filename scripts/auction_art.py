"""Draw the auction scene and the patches copied by the Win16 animation."""

from functools import cache
from math import atan2, cos, degrees, sin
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


def stage_prop(tile: Image.Image, kind: int, frame: int, output_scale: int) -> None:
    scale = max(4, output_scale)
    layer = Image.new("RGBA", (tile.width*scale//output_scale, tile.height*scale//output_scale))
    draw = ImageDraw.Draw(layer)

    def box(x: float, y: float, w: float, h: float) -> tuple[int, int, int, int]:
        return (round(x*scale), round(y*scale), round((x+w)*scale)-1, round((y+h)*scale)-1)

    contact = Image.new("RGBA", layer.size)
    shade = ImageDraw.Draw(contact)
    if kind == 3:
        shade.ellipse(box(8, 25, 39, 7), fill=(33, 15, 8, 180))
        layer.alpha_composite(contact.filter(ImageFilter.GaussianBlur(1.2*scale)))
        draw.ellipse(box(10, 22, 36, 9), fill="#382017")
        draw.ellipse(box(10, 21, 36, 7), fill="#754225", outline="#4c2d1c", width=scale//2)
        draw.arc(box(11, 21.5, 34, 6), 179, 357, fill="#c38d55", width=scale//2)
        draw.arc(box(12, 23, 32, 4), 6, 166, fill="#9f693e", width=scale//2)
        draw.arc(box(14, 22.7, 29, 4), 184, 340, fill="#a26c3e", width=scale//3)
        cx = (33, 32, 30, 28, 30, 33, 33)[frame]
        cy = (15, 11, 9, 8, 10, 16, 15)[frame]
        if cy >= 15:
            draw.ellipse(box(26, 23, 14, 2.6), fill="#43261b")
        # A low wooden cradle keeps the shaft above the block between strikes.
        draw.rounded_rectangle(box(12, 20, 5, 5), radius=scale, fill="#4e2b1b")
        draw.line((13*scale, 21*scale, 15*scale, 21*scale), fill="#ad7344", width=scale//2)
        handle = (7*scale, 22*scale, cx*scale, cy*scale)
        draw.line(handle, fill=SHADOW, width=4*scale)
        draw.line(handle, fill="#9d5b33", width=2*scale+scale//2)
        draw.line((7*scale, 21*scale, cx*scale, (cy-1)*scale), fill="#d99c61", width=scale//2)
        draw.ellipse(box(4, 20, 5, 4), fill="#9b5f36", outline=SHADOW, width=scale//2)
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
        head = head.rotate(degrees(atan2(22-cy, cx-7)), Image.Resampling.BICUBIC)
        layer.alpha_composite(head, ((cx-10)*scale, (cy-9)*scale))
        if frame == 5:
            for line in ((41, 24, 46, 20), (44, 25, 49, 24), (42, 26, 46, 27)):
                draw.line(tuple(value*scale for value in line), fill="#efc47f", width=scale//2)
    else:
        x = 26 + (0, 2, 1, -2)[frame]
        shade.ellipse(box(5, 23, 43, 6), fill=(19, 11, 10, 200))
        layer.alpha_composite(contact.filter(ImageFilter.GaussianBlur(scale)))
        draw.ellipse(box(7, 21, 39, 8), fill="#241b17", outline=SHADOW, width=scale//2)
        draw.ellipse(box(8, 20, 37, 6), fill="#364c46", outline="#252e28", width=scale//2)
        draw.arc(box(9, 20.5, 35, 6), 10, 165, fill="#859981", width=scale//2)
        metal = gradient((14*scale, 26*scale), "#c28e48", "#f4c371", "#694019").transpose(
            Image.Transpose.TRANSPOSE).convert("RGBA")
        mask = Image.new("L", metal.size)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.pieslice(box(0, 0, 26, 23), 180, 360, fill=255)
        mask_draw.rectangle(box(0, 10.5, 26, 3.5), fill=255)
        metal.putalpha(mask)
        layer.alpha_composite(metal, ((x-13)*scale, 7*scale))
        draw.arc(box(x-13, 7, 26, 23), 180, 358, fill="#805329", width=scale//2)
        draw.arc(box(x-11, 8, 21, 19), 206, 308, fill="#fff1b9", width=scale//2)
        draw.arc(box(x-10, 9, 15, 17), 192, 251, fill="#fae6a4", width=scale//2)
        draw.arc(box(x-11, 10.5, 23, 14), 9, 139, fill="#a76e37", width=scale//2)
        draw.ellipse(box(x-15, 18, 30, 6), fill="#75481e", outline="#35271d", width=scale//2)
        draw.arc(box(x-14, 18, 28, 5), 187, 355, fill="#f9d789", width=scale//2)
        draw.arc(box(x-12, 18.5, 24, 4.5), 16, 153, fill="#c19554", width=scale//2)
        draw.rectangle(box(x-1, 5, 2, 3), fill="#765229")
        draw.ellipse(box(x-3, 3, 6, 3.5), fill="#ddb26d", outline="#805426", width=scale//2)
        draw.arc(box(x-2.5, 3.2, 5, 2), 188, 315, fill="#fff0b1", width=scale//2)
    layer = layer.resize(tile.size, Image.Resampling.LANCZOS)
    bounds = (output_scale, output_scale, tile.width - output_scale, tile.height - output_scale)
    layer = layer.crop(bounds)
    tile.paste(layer, (output_scale, output_scale), layer)


def decoration(tile: Image.Image, kind: int, frame: int, output_scale: int) -> None:
    if kind >= 3:
        stage_prop(tile, kind, frame, output_scale)
        return
    if frame == 0:
        return
    scale = max(4, output_scale)
    w, h = tile.width//output_scale, tile.height//output_scale
    original = tile.resize((w*scale, h*scale), Image.Resampling.BICUBIC)
    pose = original.copy()
    draw = ImageDraw.Draw(pose)

    def points(*coords: tuple[float, float]) -> list[tuple[int, int]]:
        return [(round(x*scale), round(y*scale)) for x, y in coords]

    if kind == 0:
        left, right, depth, teeth = (
            (3.7, 16.2, 4.6, 1.25), (3.0, 16.8, 6.8, 1.4), (4.5, 15.5, 2.8, .6),
            (5.7, 14.6, 7.2, .75), (4.0, 16.1, 3.9, .85), (3.4, 16.5, 5.8, 1.5),
        )[frame-1]
        # Keep the painted moustache, cheek and chin anchored around the moving lips.
        draw.polygon(points((2.5, 1.7), (5.8, 2.1), (10, 2.55), (14.5, 2.3), (17.3, 1.65),
                            (16.6, 4.25), (14.8, 6.7), (11.1, 7.9), (7.5, 7.1), (4.3, 5.2)),
                     fill="#a95336")
        draw.polygon(points((left, 1.5), (7.6, 1.95), (12.5, 1.95), (right, 1.5),
                            (right-1.1, depth-.4), (12.1, depth+.85), (8.2, depth+.65),
                            (left+1.3, depth-.6)), fill="#3f1c13")
        draw.line(points((left+1.3, depth-.6), (8.2, depth+.65), (12.1, depth+.85), (right-1.1, depth-.4)),
                  fill="#c47955", width=round(.8*scale), joint="curve")
        draw.polygon(points((left+1.3, 1.65), (10.1, 1.95), (right-1.7, 1.65),
                            (right-2.5, 1.7+teeth), (10.2, 1.85+teeth), (left+2, 1.55+teeth)),
                     fill="#d7a274")
    elif kind == 1:
        closure = (.48, .83, 1, .65)[frame-1]
        for left, right, skin, glint in ((.5, 8.5, "#98532f", "#cf8753"), (16.2, 23, "#8f4b2a", "#c77e4a")):
            center = (left + right)/2
            draw.polygon(points((left, 3.25), (center-2, 2.65), (center+.65, 2.65), (right, 4.45),
                                (center+1, 5.55), (center-1.7, 5.65), (left, 4.7)), fill=skin)
            draw.line(points((left+.15, 4.0), (center-1.8, 4.5), (center+.7, 4.6), (right-.15, 4.4)),
                      fill="#4b2417", width=round(.85*scale), joint="curve")
            draw.line(points((center-2.2, 5.15), (center+.5, 5.35), (right-2.5, 5.0)),
                      fill=glint, width=round(.65*scale), joint="curve")
        pose = Image.blend(original, pose, closure)
    else:
        lift = (.55, 1, 1.55, .8)[frame-1]
        source = (0, 7.5, 12.5, h)
        target = (0, 7.5, 12.5-lift, h)
        for y1, y2, top, bottom in zip(source[:-1], source[1:], target[:-1], target[1:], strict=True):
            band = original.crop((0, round(y1*scale), w*scale, round(y2*scale)))
            y, height = round(top*scale), round(bottom*scale)-round(top*scale)
            pose.paste(band.resize((w*scale, height), Image.Resampling.BICUBIC), (0, y))
    mask = Image.new("L", tile.size)
    border = (output_scale, output_scale, tile.width-output_scale-1, tile.height-output_scale-1)
    if kind == 1:
        ImageDraw.Draw(mask).rectangle(border, fill=255)
    else:
        ImageDraw.Draw(mask).rounded_rectangle(border, radius=3*output_scale, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(.43*output_scale))
    ImageDraw.Draw(mask).rectangle((0, 0, tile.width-1, tile.height-1), outline=0, width=output_scale)
    tile.paste(pose.resize(tile.size, Image.Resampling.LANCZOS), mask=mask)


def auction_stage(path: Path, scale: int = 1) -> Image.Image:
    w, h = SCENE_SIZE
    with Image.open(path) as master:
        picture = ImageOps.fit(master.convert("RGB"), (w*scale, h*scale), Image.Resampling.LANCZOS)
    picture = ImageEnhance.Brightness(picture).enhance(.94)
    picture = picture.filter(ImageFilter.UnsharpMask(radius=.7, percent=46, threshold=4))
    with Image.open(path.with_name("auctioneer.webp")) as portrait:
        # Level the painted eyes at (249, 57). The counter hides the jacket's lower edge.
        render = max(4, scale)
        angle = atan2(24, 120)
        a, b = (value / (.157 * render) for value in (cos(angle), sin(angle)))
        matrix = (a, b, 551 - render*(249*a + 57*b), -b, a, 223 - render*(57*a - 249*b))
        actor = portrait.transform((w*render, 179*render), Image.Transform.AFFINE,
                                   matrix, Image.Resampling.BICUBIC)
    if render != scale:
        actor = actor.resize((w*scale, 179*scale), Image.Resampling.LANCZOS)
    alpha = actor.getchannel("A")
    actor = actor.convert("RGB").filter(ImageFilter.UnsharpMask(radius=.65*scale, percent=55, threshold=4))
    picture.paste(actor, mask=alpha)
    return picture


def stage_fittings(path: Path, scale: int) -> Image.Image:
    picture = auction_stage(path, scale)
    draw = ImageDraw.Draw(picture)

    def bounds(left: int, top: int, right: int, bottom: int) -> tuple[int, int, int, int]:
        return left*scale, top*scale, (right+1)*scale-1, (bottom+1)*scale-1

    def coordinates(*points: tuple[int, int]) -> list[tuple[int, int]]:
        return [(x*scale, y*scale) for x, y in points]

    shadow = Image.new("L", picture.size)
    ink = ImageDraw.Draw(shadow)
    ink.rectangle(bounds(47, 38, 188, 177), fill=192)
    picture.paste("#1d1512", (0, 0, *picture.size), shadow.filter(ImageFilter.GaussianBlur(2*scale)))

    # The 125-pixel lot picture starts at (54, 42) and overwrites the green-black recess.
    for frame, color in ((0, "#332019"), (1, "#b18254"), (2, "#633c26"), (3, "#b0834c"),
                         (4, "#deb47a"), (5, "#785935"), (6, "#33231d")):
        draw.rectangle(bounds(47+frame, 35+frame, 185-frame, 173-frame), fill=color)
    for points, color in (
        (((48, 36), (184, 36), (181, 39), (51, 39)), "#c99d66"),
        (((48, 36), (52, 40), (52, 168), (48, 172)), "#ad8155"),
        (((184, 36), (181, 39), (181, 169), (184, 172)), "#735438"),
        (((49, 172), (52, 169), (181, 169), (184, 172)), "#8b613b"),
    ):
        draw.polygon(coordinates(*points), fill=color)
    draw.rectangle(bounds(52, 40, 180, 168), outline="#ebbe78", width=max(1, scale//2))
    draw.rectangle(bounds(53, 41, 179, 167), fill="#172522", outline="#251916", width=scale)
    for x, y in ((50, 38), (182, 38), (50, 170), (182, 170)):
        draw.ellipse(bounds(x-1, y-1, x+1, y+1), fill="#60442b", outline="#e4b977", width=max(1, scale//2))
        draw.line(coordinates((x-1, y), (x+1, y-1)), fill="#2f231d", width=max(1, scale//3))

    # Restrained brass inlay on the podium and walnut rail keeps the moving paddles legible.
    for y, color in ((179, "#d49d61"), (180, "#7e442f"), (182, "#351e18"),
                     (190, "#2c1a16"), (192, "#8f6039"), (193, "#b67c46"),
                     (229, "#2e1c17"), (232, "#9a6b44"), (234, "#372219")):
        draw.line(coordinates((1, y), (338, y)), fill=color, width=max(1, scale//2))
    for x in (8, 94, 170, 246, 331):
        for y in (192, 232):
            draw.ellipse(bounds(x-1, y-1, x+1, y+1), fill="#553522")
            draw.arc(bounds(x-1, y-1, x+1, y+1), 167, 298, fill="#ddad6c", width=max(1, scale//2))
    for center in (96, 245):
        for offset, color in ((0, "#996943"), (1, "#3c2920")):
            y = 219 + offset
            draw.line(coordinates((center-29, y), (center-8, y), (center, y-4),
                                   (center+8, y), (center+29, y)), fill=color, width=max(1, scale//2))
        draw.polygon(coordinates((center-4, 219), (center, 217), (center+4, 219), (center, 221)),
                     fill="#b8844b")
    # The gavel animation ends at y=157. Only the stationary face of its plinth is inlaid below it.
    draw.rounded_rectangle(bounds(205, 158, 241, 178), radius=3*scale,
                           fill="#542f24", outline="#30201b", width=scale)
    draw.rounded_rectangle(bounds(209, 160, 237, 175), radius=2*scale,
                           fill="#754b31", outline="#bc8d52", width=max(1, scale//2))
    draw.ellipse(bounds(218, 161, 228, 172), fill="#493125", outline="#d3a360", width=max(1, scale//2))
    draw.polygon(coordinates((220, 166), (223, 163), (226, 166), (223, 170)), fill="#dcb57a")
    draw.line(coordinates((211, 173), (235, 173)), fill="#563725", width=max(1, scale//2))
    draw.rectangle(bounds(0, 0, 339, 234), outline="#523925", width=max(1, scale//2))
    return picture


@cache
def auction_images(path: Path, scale: int) -> tuple[Image.Image, Image.Image]:
    render = max(4, scale)
    base = stage_fittings(path, render)
    if render != scale:
        base = base.resize((SCENE_SIZE[0]*scale, SCENE_SIZE[1]*scale), Image.Resampling.LANCZOS)
    picture = base.copy()
    sheet = Image.new("RGB", (160*scale, 174*scale))
    for kind, ((x, y, w, h), positions) in enumerate(zip(PATCHES, FRAME_POSITIONS, strict=True)):
        bounds = (x*scale, y*scale, (x+w)*scale, (y+h)*scale)
        for frame, (left, top) in enumerate(positions):
            # The native gavel layout clips two pixels from the rightmost frames.
            assert left + w <= 162 and top + h <= 174
            tile = base.crop(bounds)
            decoration(tile, kind, frame, scale)
            sheet.paste(tile, (left*scale, top*scale))
            if frame == 0:
                picture.paste(tile, (x*scale, y*scale))
    return picture, sheet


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

    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 12 * scale)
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
        draw.arc(box(3, 4, 21, 22), 20, 145, fill="#8f6734", width=scale//2)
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
    picture, sheet = auction_images(path, 1)
    result = picture if name == "AUKTBILD" else sheet
    assert result.size == size
    if truecolor:
        return result
    # Include the active frames in the shared palette so the lamp colors survive indexing.
    swatch = ImageOps.expand(picture, (0, 0, 0, sheet.height))
    swatch.paste(sheet, (0, picture.height))
    return result.quantize(palette=swatch.quantize(colors=256), dither=Image.Dither.NONE)
