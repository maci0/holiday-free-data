"""Draw the auction scene and the patches copied by the Win16 animation."""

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


def stage_prop(tile: Image.Image, kind: int, frame: int) -> None:
    scale = 4
    layer = Image.new("RGBA", (tile.width*scale, tile.height*scale))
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
    bounds = (1, 1, tile.width - 1, tile.height - 1)
    layer = layer.crop(bounds)
    tile.paste(layer, (1, 1), layer)


def decoration(tile: Image.Image, kind: int, frame: int) -> None:
    if kind >= 3:
        stage_prop(tile, kind, frame)
        return
    if frame == 0:
        return
    scale = 4
    w, h = tile.size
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
    if kind == 1:
        ImageDraw.Draw(mask).rectangle((1, 1, w-2, h-2), fill=255)
    else:
        ImageDraw.Draw(mask).rounded_rectangle((1, 1, w-2, h-2), radius=3, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(.43))
    ImageDraw.Draw(mask).rectangle((0, 0, w-1, h-1), outline=0)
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


def auction_scene(path: Path) -> tuple[Image.Image, Image.Image]:
    picture = auction_stage(path)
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

    for x, y in ((50, 38), (182, 38), (50, 169), (182, 169)):
        draw.point((x, y), fill="#ffdc9e")
    draw.line((52, 170, 181, 170), fill="#9b7045")

    podium = Image.new("RGBA", (48*4, 32*4))
    def edge(bounds: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        left, top, right, bottom = bounds
        return (left*4, top*4, right*4, bottom*4)

    lathe = ImageDraw.Draw(podium)
    lathe.ellipse(edge((1, 23, 47, 31)), fill="#26160fb0")
    podium = podium.filter(ImageFilter.GaussianBlur(4))
    lathe = ImageDraw.Draw(podium)
    lathe.rounded_rectangle(edge((4, 23, 43, 29)), radius=8, fill="#352119")
    lathe.rounded_rectangle(edge((6, 23, 41, 27)), radius=9, fill="#a4673a")
    lathe.rounded_rectangle(edge((9, 3, 38, 25)), radius=10, fill="#41271e")
    podium.paste(gradient((20*4, 27*4), "#ac7247", "#744528", "#44291f").transpose(
        Image.Transpose.TRANSPOSE), (10*4, 5*4))
    for x in (11, 15, 33, 36):
        lathe.line(edge((x, 9, x, 23)), fill="#ad7850" if x < 20 else "#573528", width=3)
    lathe.rounded_rectangle(edge((16, 10, 31, 23)), radius=7, fill="#5d3928", outline="#c39762", width=3)
    lathe.ellipse(edge((20, 12, 27, 20)), fill="#342720", outline="#ad895b", width=3)
    lathe.polygon([(x*4, y*4) for x, y in ((23, 13), (26, 16), (23, 19), (21, 16))], fill="#c49a63")
    lathe.rounded_rectangle(edge((4, 1, 43, 8)), radius=8, fill="#4b2b1d")
    lathe.ellipse(edge((4, 0, 43, 6)), fill="#bc8959", outline="#5b3723", width=3)
    lathe.arc(edge((6, 1, 40, 5)), 172, 337, fill="#e2b080", width=3)
    lathe.line(edge((7, 26, 28, 26)), fill="#c4925b", width=3)
    podium = podium.resize((48, 32), Image.Resampling.LANCZOS)
    picture.paste(podium, (200, 150), podium)
    draw.rectangle((0, 0, 339, 234), outline="#523925")
    draw.line((1, 233, 338, 233), fill="#946744")
    draw.line((1, 234, 338, 234), fill="#26180f")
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
