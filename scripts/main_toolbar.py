"""Draw original toolbar icons inside the Win16 button hit rectangles."""
from functools import cache, lru_cache
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image, ImageDraw, ImageFilter, ImageOps

# DATEN.ModeBarGeometry and DARSTELL's 25-pixel blit use these left edges.
LEFTS = (0, 25, 50, 88, 113, 138, 176, 201, 226, 264, 289, 314,
         339, 364, 389, 414, 439, 464, 489, 514, 539, 577, 615)

GERMAN_HINTS = (
    "Datei", "Pause", "Einstellungen", "Nachrichten", "Finanzen", "Inselübersicht",
    "Gelände anheben", "Gelände absenken", "Abreißen", "Ferienhäuser", "Hotels",
    "Gastronomie", "Läden", "Sport", "Freizeit", "Grünanlagen", "Wege bauen",
    "Verleih", "Flugplätze", "Häfen", "Versorgung", "Sabotage", "Information",
)
ENGLISH_HINTS = (
    "File", "Pause", "Settings", "News", "Finances", "Island overview",
    "Raise terrain", "Lower terrain", "Demolish", "Holiday homes", "Hotels",
    "Dining", "Shops", "Sports", "Leisure", "Landscaping", "Build paths",
    "Rentals", "Airfields", "Harbors", "Utilities", "Sabotage", "Information",
)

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


def icon_tile(name: str, size: tuple[int, int], pressed: bool = False, scale: int = 8) -> Image.Image:
    w, h = (value * scale for value in size)
    face = ("red", "dark-red") if name == "close" else ("silver", "amber")
    canvas = control_face(size, scale, face[pressed]).copy()
    s = scale
    side = min(w,h) - (3 if min(size) <= 16 else 4)*s
    x, y = (w-side)//2, (h-side)//2 + (s//2 if pressed else -s//4)
    badge = symbol(name).resize((side, side), Image.Resampling.LANCZOS)
    alpha = badge.getchannel("A")
    shadow = alpha.filter(ImageFilter.GaussianBlur(s*.48)).point(lambda a: a*3//5)
    offset = s//4 if pressed else s*3//4
    canvas.paste("#372817", (x+offset//2, y+offset, x+offset//2+side, y+offset+side), shadow)
    canvas.paste(badge, (x, y), alpha)
    return canvas


def native_icon(name: str, size: tuple[int, int], pressed: bool = False, *, scale: int = 1) -> Image.Image:
    if scale > 1:
        return icon_tile(name, size, pressed, scale)
    return icon_tile(name, size, pressed).resize(size, Image.Resampling.LANCZOS)


def symbol_gallery() -> Image.Image:
    cell = 432
    canvas = Image.new("RGB", (8*cell, 7*cell), "#553b27")
    for i, name in enumerate(SYMBOLS):
        tile = icon_tile(name, (25, 25), scale=16) if i < 50 else application_icon(name).resize((400, 400))
        x = (i % 8) * cell + (2*cell if i >= 48 else 0)
        canvas.paste(tile, (x+16, i//8*cell+16))
    return canvas


def toolbar(size: tuple[int, int], active: bool) -> Image.Image:
    scale = 8
    canvas = control_face(size, scale, "walnut").copy()
    draw = ImageDraw.Draw(canvas)
    for left, prev in zip(LEFTS[1:], LEFTS[:-1], strict=True):
        if left - prev > 25:
            x = (left-6.5)*scale
            for sign in (-1,1):
                draw.line((x, (12.5+sign*5)*scale, x, (12.5+sign*10)*scale), fill="#4f371f", width=scale)
            center = (x, 12.5*scale)
            points = ((x, 7*scale), (x+3.6*scale, center[1]), (x, 18*scale), (x-3.6*scale, center[1]))
            for i, shade in enumerate(("#e4b563", "#71411c", "#bd7c33", "#fff3ac")):
                draw.polygon((points[i], points[(i+1)%4], center), shade)
            draw.ellipse((x-scale,11.5*scale,x+scale,13.5*scale), fill="#fff3bd")
    for left, name in zip(LEFTS, TOOLBAR_SYMBOLS, strict=True):
        canvas.paste(icon_tile(name, (25,25), active, scale), (left*scale, 0))
    return canvas


TOOLBAR_STRIPS = {"MENULEI3", "INFOLEI", "STATUSLE", "HELP"}


def map_strip(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    w, h = (value*scale for value in size)
    title = name == "MENULEI3"
    colors = {
        "MENULEI3": ("#478f57", "#20633a", "#124b29"),
        "INFOLEI": ("#f0f0f0", "#ffffff", "#e3e3e3"),
        "STATUSLE": ("#93714b", "#694629", "#4f371f"),
        "HELP": ("#ffffab", "#f7ef62", "#dfce3b"),
    }[name]
    strip = gradient((w,h), *colors)
    if name == "STATUSLE":
        strip = Image.blend(strip, control_face(size, scale, "walnut"), .46)
    draw = ImageDraw.Draw(strip)
    s = scale
    if title:
        for x in range(-24*s, w, 24*s):
            draw.arc((x, -5*s, x+24*s, 4*s), 6, 174, fill="#579f6b", width=s)
            draw.arc((x+12*s, -5*s, x+36*s, 4*s), 6, 174, fill="#418856", width=s)
    elif name == "STATUSLE":
        for x in range(0, w, 128*s):
            draw.line((x, 0, x, h), fill="#482e1d", width=s)
            draw.line((x+s, 0, x+s, h), fill="#a7845c", width=s)
        # DrawSignedInfoText uses white or red over the same 120-pixel cash field.
        draw.rectangle((s, s, 127*s-1, h-s-1), fill="#050100", outline="#bd996a", width=s)
    draw.rectangle((0, 0, w-1, s-1), fill="#83bf97" if title else "#efe2cd")
    draw.rectangle((0, h-s, w-1, h-1), fill="#102913" if title else "#523c2a")
    return strip


def title_bar(size: tuple[int, int], scale: int) -> Image.Image:
    w,h = (side*scale for side in size)
    strip = gradient((w,h), "#9345b3", "#692689", "#43185e")
    enamel = ImageOps.colorize(control_face(size, scale, "silver").convert("L"),
                              "#251030", "#d270ed", "#622178", midpoint=172)
    strip = Image.blend(strip, enamel, .38)
    d = ImageDraw.Draw(strip)
    s = scale
    d.rectangle((0,0,w-1,s-1), fill="#e1a5ff")
    d.rectangle((0,h-s,w-1,h-1), fill="#3b2444")
    # The centre carries variable-width captions in both languages.
    for start, sign in ((0, 1), (w-1, -1)):
        for i in range(min(9, size[0]//22)):
            x = start + sign*(i*7-7)*s
            d.line((x, s, x+sign*10*s, h-2*s), fill="#a651c9", width=2*s)
            d.line((x+sign*2*s,s,x+sign*12*s,h-2*s), fill="#532273", width=s)
    return strip
