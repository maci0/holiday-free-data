"""Draw original toolbar icons inside the Win16 button hit rectangles."""
from functools import cache, lru_cache
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

# DATEN.ModeBarGeometry and DARSTELL's 25-pixel blit use these left edges.
LEFTS = (0, 25, 50, 88, 113, 138, 176, 201, 226, 264, 289, 314,
         339, 364, 389, 414, 439, 464, 489, 514, 539, 577, 615)

SHEET = Path(__file__).resolve().parents[1] / "art/menu-icons.svg"
CELL = 768
SYMBOLS = tuple(group.attrib["id"] for group in ElementTree.parse(SHEET).getroot().findall("{*}g"))
TOOLBAR_SYMBOLS = (
    "folder", "pause", "settings", "news", "coins", "map", "raise", "lower", "demolish",
    "cabin", "hotel", "dining", "shop", "sport", "leisure", "park", "path", "rental", "plane",
    "harbor", "power", "warning", "info",
)


@cache
def icons() -> Image.Image:
    with Image.open(SHEET.with_name("menu-renders.webp")) as atlas:
        assert atlas.size == (8*CELL, 7*CELL) and len(set(SYMBOLS)) == len(SYMBOLS)
        return atlas.convert("RGBA")


@cache
def symbol(name: str) -> Image.Image:
    row, col = divmod(SYMBOLS.index(name), 8)
    return icons().crop((col * CELL, row * CELL, (col + 1) * CELL, (row + 1) * CELL))


def application_icon(name: str) -> Image.Image:
    artwork = Image.new("RGB", (CELL, CELL), "#102942")
    artwork.paste(symbol(name), mask=symbol(name))
    return artwork


def gradient(size: tuple[int, int], top: str, middle: str, bottom: str) -> Image.Image:
    ramp = ImageOps.colorize(Image.linear_gradient("L"), top, bottom, middle, midpoint=118)
    return ramp.resize(size)


@cache
def control_materials() -> Image.Image:
    with Image.open(SHEET.with_name("control-materials.webp")) as atlas:
        assert atlas.size == (8192, 4096)
        return atlas.convert("RGB")


@lru_cache(maxsize=32)
def control_face(size: tuple[int, int], scale: int, face: str) -> Image.Image:
    index = ("silver", "amber", "red", "dark-red", "steel", "gold", "panel", "walnut").index(face)
    y, x = divmod(index, 4)
    tile = control_materials().crop((x*2048, y*2048, (x+1)*2048, (y+1)*2048))
    w, h = size[0]*scale, size[1]*scale
    if (w == h and face != "panel") or face == "walnut":
        return tile.resize((w, h), Image.Resampling.LANCZOS)
    # Stretch only the centre so the corners, rolled rim and screws keep their shape.
    border = min(5*scale, (min(w,h)-1)//2)
    source = (0, 410, 1638, 2048)
    xs, ys = (0, border, w-border, w), (0, border, h-border, h)
    canvas = Image.new("RGB", (w, h))
    for row in range(3):
        for col in range(3):
            box = (source[col], source[row], source[col+1], source[row+1])
            extent = (xs[col+1]-xs[col], ys[row+1]-ys[row])
            patch = tile.resize(extent, Image.Resampling.LANCZOS, box=box)
            canvas.paste(patch, (xs[col],ys[row]))
    return canvas


def draw_relief(canvas: Image.Image, badge: Image.Image, position: tuple[int, int],
                scale: int, pressed: bool, edge: str) -> None:
    x, y = position
    alpha = badge.getchannel("A")
    offset = scale//4 if pressed else 3*scale//4
    # The raised relief casts a longer shadow than the seated key.
    shadow = alpha.filter(ImageFilter.GaussianBlur(scale*.52)).point(lambda a: a*3//5)
    canvas.paste("#291d14", (x+offset//2, y+offset), shadow)
    outline = alpha.filter(ImageFilter.MaxFilter(2*(scale//3)+1))
    outline = outline.filter(ImageFilter.GaussianBlur(scale*.23)).point(lambda a: a*3//4)
    canvas.paste(edge, (x, y), outline)
    colors = ImageEnhance.Color(badge.convert("RGB")).enhance(1.12)
    colors = colors.filter(ImageFilter.UnsharpMask(radius=scale*.52, percent=66, threshold=5))
    canvas.paste(colors, position, alpha)


def icon_tile(name: str, size: tuple[int, int], pressed: bool = False, scale: int = 8) -> Image.Image:
    w, h = (value * scale for value in size)
    face = ("red", "dark-red") if name == "close" else ("silver", "amber")
    canvas = control_face(size, scale, face[pressed]).copy()
    s = scale
    side = min(w,h) - 3*s
    x, y = (w-side)//2, (h-side)//2 + (s//2 if pressed else -s//4)
    badge = symbol(name).resize((side, side), Image.Resampling.LANCZOS)
    draw_relief(canvas, badge, (x, y), s, pressed, "#38281b")
    return canvas


def native_icon(name: str, size: tuple[int, int], pressed: bool = False, *, scale: int = 1) -> Image.Image:
    if scale > 1:
        return icon_tile(name, size, pressed, scale)
    return icon_tile(name, size, pressed).resize(size, Image.Resampling.LANCZOS)


def symbol_gallery() -> Image.Image:
    cell = 432
    canvas = Image.new("RGB", (8*cell, 7*cell), "#553b27")
    for i, name in enumerate(SYMBOLS):
        if name in TOOLBAR_SYMBOLS:
            tile = toolbar_icon(name, scale=16, pressed=False)
        elif i < 50:
            tile = icon_tile(name, (25, 25), scale=16)
        else:
            tile = application_icon(name).resize((400, 400))
        x = (i % 8) * cell + (2*cell if i >= 48 else 0)
        canvas.paste(tile, (x+16, i//8*cell+16))
    return canvas


@cache
def marquetry() -> Image.Image:
    with Image.open(SHEET.with_name("marquetry.webp")) as atlas:
        assert atlas.size == (8192, 1024) and atlas.mode == "RGBA"
        return atlas.copy()


@cache
def inlay(cell: int, side: int) -> Image.Image:
    return marquetry().resize((side, side), Image.Resampling.LANCZOS,
                             box=(cell*1024, 0, (cell+1)*1024, 1024))


def walnut_strip(size: tuple[int, int], scale: int) -> Image.Image:
    width, height = size
    strip = Image.new("RGB", (width*scale, height*scale))
    panel = marquetry().crop((0, 0, 6128, 1024)).convert("RGB").resize(
        (128*scale, height*scale), Image.Resampling.LANCZOS)
    for x in range(0, width, 128):
        strip.paste(panel, (x*scale, 0))
    return strip


@cache
def toolbar_key(scale: int, pressed: bool) -> Image.Image:
    side = 25 * scale
    size = (side, side)
    collar, lip, walls, face = (
        (("#52382b", "#634733", "#21160e"),
         ("#fff1c5", "#c59553", "#634024"),
         ("#e4b97b", "#a87543", "#67412b"),
         ("#fff0d2", "#dfcaaa", "#ac9373")),
        (("#282018", "#473222", "#715338"),
         ("#271e16", "#68523a", "#e7b777"),
         ("#233628", "#456650", "#a1a778"),
         ("#385647", "#517c62", "#648c6b")),
    )[pressed]
    key = gradient(size, *collar)
    brushed = control_face((25, 25), scale, "silver").convert("L")
    tone = ImageOps.colorize(brushed, face[2], face[0])
    enamel = Image.blend(gradient(size, *face), tone, .23)
    face_top = 4.2 if pressed else 2.1
    face_bottom = 21.6 if pressed else 20.8
    for bounds, radius, surface in (
        ((.65, .62, 24.35, 24.25), 3.4, gradient(size, *lip)),
        ((1.25, 1.34, 23.75, 23.67), 2.8, gradient(size, *walls)),
        ((2.25, face_top, 22.75, face_bottom), 2.35, enamel),
    ):
        mask = Image.new("L", size)
        ImageDraw.Draw(mask).rounded_rectangle(
            tuple(round(value*scale) for value in bounds), radius=round(radius*scale), fill=255,
        )
        key.paste(surface, (0, 0), mask)
    draw = ImageDraw.Draw(key)
    glint = "#95a981" if pressed else "#fff0d1"
    y = round((face_bottom - .33 if pressed else face_top + .33)*scale)
    draw.line((5*scale, y, 20*scale, y), fill=glint, width=max(1, scale//3))
    return key


def toolbar_icon(name: str, scale: int, pressed: bool) -> Image.Image:
    key = toolbar_key(scale, pressed).copy()
    side = 22 * scale
    x = (key.width-side)//2
    y = x + (scale if pressed else -3*scale//4)
    badge = symbol(name).resize((side, side), Image.Resampling.LANCZOS)
    draw_relief(key, badge, (x, y), scale, pressed, "#1d2b24" if pressed else "#3b2b20")
    return key


def toolbar(size: tuple[int, int], active: bool) -> Image.Image:
    scale = 8
    canvas = walnut_strip(size, scale)
    rose = inlay(6, 12*scale)
    for left, prev in zip(LEFTS[1:], LEFTS[:-1], strict=True):
        gap = left - prev - 25
        if gap:
            assert gap == 13
            canvas.paste(rose, (left*scale - (gap+12)*scale//2, 13*scale//2), rose)
    for left, name in zip(LEFTS, TOOLBAR_SYMBOLS, strict=True):
        canvas.paste(toolbar_icon(name, scale, active), (left*scale, 0))
    return canvas


TOOLBAR_STRIPS = {"MENULEI3", "INFOLEI", "STATUSLE", "HELP"}


def map_strip(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    w, h = (value*scale for value in size)
    if name == "MENULEI3":
        enamel = title_bar(size, scale)
        return ImageOps.colorize(enamel.convert("L"), "#0a3925", "#ffe393", "#216a40", midpoint=83)
    colors = {
        "INFOLEI": ("#f7ecd4", "#fff8e8", "#f3e4c4"),
        "STATUSLE": ("#93714b", "#694629", "#4f371f"),
        "HELP": ("#ffffab", "#f7ef62", "#dfce3b"),
    }[name]
    strip = gradient((w,h), *colors)
    if name == "STATUSLE":
        strip = Image.blend(strip, walnut_strip(size, scale), .63)
    draw = ImageDraw.Draw(strip)
    s = scale
    if name == "STATUSLE":
        for x in range(0, w, 128*s):
            draw.line((x, 0, x, h), fill="#482e1d", width=s)
            draw.line((x+s, 0, x+s, h), fill="#a7845c", width=s)
        # DrawSignedInfoText uses white or red over the same 120-pixel cash field.
        draw.rectangle((s, s, 127*s-1, h-s-1), fill="#050100", outline="#bd996a", width=s)
    draw.rectangle((0, 0, w-1, s-1), fill="#efe2cd")
    draw.rectangle((0, h-s, w-1, h-1), fill="#523c2a")
    return strip


@cache
def title_enamel() -> Image.Image:
    with Image.open(SHEET.with_name("title-enamel.webp")) as plate:
        assert plate.size == (8192, 512)
        return plate.convert("RGB")


TITLE_MOULDING = {0: (), 1: ("#24122c",), 2: ("#c89a58", "#24122c"), 3: ("#24122c", "#c89a58", "#24122c"),
                  4: ("#24122c", "#c89a58", "#8a6438", "#24122c")}


def title_bar(size: tuple[int, int], scale: int, center: float | None = None,
              middle: int | None = None) -> Image.Image:
    """Enamel caption strip. `center` and `middle` give the middle column and row of the game's caption.

    The sunbursts mirror each other around the caption, and a moulding fills the rows
    below the face so that the caption sits exactly halfway down it.
    """
    if middle is not None and (face := 2 * middle + 1) < size[1]:
        bar = Image.new("RGB", (size[0] * scale, size[1] * scale))
        bar.paste(title_bar((size[0], face), scale, center))
        for row, color in enumerate(TITLE_MOULDING[size[1] - face], face):
            bar.paste(color, (0, row * scale, bar.width, (row + 1) * scale))
        return bar
    plate = title_enamel()
    w, h = (side * scale for side in size)
    # Leave the 16 px window controls and the caption clear of the raised ends.
    if size[0] < 264:
        return plate.resize((w, h), Image.Resampling.LANCZOS, box=(2304, 0, 5888, 512))
    end = 68 * scale
    twice = w if center is None else round(2 * center * scale)
    pad = max(16 * scale, twice - w + 2 * scale)
    xs = (0, pad, pad + end, twice - pad - end, twice - pad, w)
    cuts = (0, 128, 2304, 5888, 8064, 8192)
    strip = Image.new("RGB", (w, h))
    for i, x in enumerate(xs[:-1]):
        box = (cuts[i], 0, cuts[i+1], 512)
        strip.paste(plate.resize((xs[i+1] - x, h), Image.Resampling.LANCZOS, box), (x, 0))
    return strip
