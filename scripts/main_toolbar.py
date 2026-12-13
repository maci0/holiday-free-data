"""Draw original toolbar icons inside the Win16 button hit rectangles."""
from PIL import Image, ImageDraw, ImageOps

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

# Shapes use a 20-unit canvas and a small palette that survives native quantization.
CREAM, GOLD, SEA, GREEN, CORAL, DARK = (
    "#fff0d1", "#ecc271", "#86c9cf", "#b9d59a", "#f1a98c", "#404248",
)

SYMBOLS = {
    "folder": (("p", GOLD, (2, 5, 8, 5, 10, 7, 17, 7, 17, 16, 2, 16)),
               ("p", CREAM, (3, 9, 19, 9, 16, 16, 3, 16))),
    "pause": (("r", CREAM, (5, 4, 8, 16)), ("r", GOLD, (12, 4, 15, 16))),
    "settings": (("l", SEA, (3, 5, 17, 5)), ("l", SEA, (3, 10, 17, 10)),
                 ("l", SEA, (3, 15, 17, 15)), ("r", CREAM, (6, 3, 8, 7)),
                 ("r", GOLD, (12, 8, 14, 12)), ("r", CREAM, (8, 13, 10, 17))),
    "news": (("r", CREAM, (3, 3, 16, 17)), ("r", CORAL, (5, 5, 14, 7)),
             ("r", DARK, (5, 9, 8, 13)), ("l", DARK, (10, 10, 14, 10)),
             ("l", DARK, (10, 13, 14, 13)), ("l", DARK, (5, 15, 14, 15))),
    "coins": (("e", GOLD, (2, 8, 12, 18)), ("e", DARK, (7, 3, 18, 14)),
              ("e", CREAM, (8, 3, 18, 13)), ("e", GOLD, (10, 5, 16, 11))),
    "map": (("p", SEA, (2, 5, 7, 3, 13, 5, 18, 3, 18, 15, 13, 17, 7, 15, 2, 17)),
            ("l", DARK, (7, 5, 7, 14)), ("l", DARK, (13, 6, 13, 15)),
            ("p", GREEN, (3, 11, 6, 8, 10, 9, 13, 7, 17, 9, 15, 13, 10, 12, 7, 13))),
    "raise": (("p", GREEN, (2, 16, 7, 12, 13, 12, 18, 16, 13, 18, 7, 18)),
              ("p", GOLD, (10, 2, 15, 7, 12, 7, 12, 11, 8, 11, 8, 7, 5, 7))),
    "lower": (("p", SEA, (2, 15, 7, 12, 13, 12, 18, 15, 13, 18, 7, 18)),
              ("p", CREAM, (8, 2, 12, 2, 12, 6, 15, 6, 10, 11, 5, 6, 8, 6))),
    "demolish": (("p", GOLD, (3, 5, 11, 3, 13, 7, 8, 9, 6, 8)),
                 ("p", CREAM, (8, 8, 11, 7, 16, 15, 13, 17)), ("r", CORAL, (3, 14, 8, 17))),
    "cabin": (("r", CREAM, (5, 9, 15, 17)), ("p", CORAL, (2, 10, 10, 3, 18, 10)),
              ("r", DARK, (9, 12, 12, 17)), ("r", SEA, (6, 11, 8, 13))),
    "hotel": (("r", SEA, (4, 4, 15, 17)), ("r", CREAM, (5, 3, 14, 5)),
              ("r", DARK, (6, 7, 8, 9)), ("r", DARK, (11, 7, 13, 9)),
              ("r", DARK, (6, 11, 8, 13)), ("r", DARK, (11, 11, 13, 13)),
              ("r", GOLD, (8, 14, 11, 17)), ("l", CREAM, (3, 17, 17, 17))),
    "dining": (("e", CREAM, (4, 4, 16, 16)), ("e", SEA, (6, 6, 14, 14)),
               ("e", DARK, (7, 7, 13, 13)), ("l", GOLD, (2, 4, 2, 16)),
               ("l", GOLD, (18, 4, 18, 16))),
    "shop": (("r", CREAM, (4, 8, 16, 17)), ("p", CORAL, (2, 9, 4, 4, 16, 4, 18, 9)),
             ("r", CREAM, (6, 4, 8, 9)), ("r", CREAM, (12, 4, 14, 9)),
             ("r", DARK, (6, 11, 10, 14)), ("r", DARK, (12, 11, 14, 17))),
    "sport": (("e", GREEN, (3, 3, 17, 17)), ("l", DARK, (5, 5, 7, 9, 6, 13, 5, 14)),
              ("l", DARK, (15, 5, 13, 9, 14, 13, 15, 14)), ("l", CREAM, (7, 4, 13, 4))),
    "leisure": (("p", CORAL, (2, 10, 5, 6, 10, 4, 15, 6, 18, 10)),
                ("p", GOLD, (6, 10, 10, 4, 14, 10)), ("l", CREAM, (10, 10, 10, 16)),
                ("l", CREAM, (5, 17, 15, 17))),
    "park": (("r", GOLD, (9, 8, 11, 16)), ("e", GREEN, (3, 3, 12, 11)),
             ("e", GREEN, (8, 3, 17, 11)), ("e", CREAM, (7, 2, 13, 8)),
             ("l", GREEN, (5, 17, 15, 17))),
    "path": (("p", SEA, (3, 14, 10, 11, 10, 6, 16, 2, 19, 6, 14, 9, 14, 14, 6, 18)),
             ("l", CREAM, (6, 15, 9, 14)), ("l", CREAM, (12, 11, 12, 8)), ("l", CREAM, (15, 6, 17, 5))),
    "rental": (("p", GOLD, (5, 17, 3, 14, 5, 9, 10, 4, 15, 2, 17, 5, 15, 10, 10, 15)),
               ("l", DARK, (6, 14, 14, 5)), ("l", SEA, (8, 17, 14, 17, 17, 15))),
    "plane": (("p", CREAM, (9, 2, 11, 2, 11, 7, 18, 12, 18, 14, 11, 11, 11, 15, 14, 17,
                            14, 18, 10, 17, 6, 18, 6, 17, 9, 15, 9, 11, 2, 14, 2, 12, 9, 7)),),
    "harbor": (("p", CREAM, (3, 11, 17, 11, 14, 16, 6, 16)), ("r", GOLD, (7, 7, 13, 11)),
               ("r", CORAL, (10, 4, 12, 7)), ("l", SEA, (3, 18, 17, 18))),
    "power": (("p", GOLD, (11, 2, 5, 11, 10, 11, 8, 18, 16, 8, 11, 8)),),
    "warning": (("p", CORAL, (10, 3, 18, 17, 2, 17)), ("r", DARK, (9, 8, 11, 12)),
                ("r", DARK, (9, 14, 11, 15))),
    "info": (("e", SEA, (2, 2, 18, 18)), ("r", DARK, (9, 8, 11, 14)),
             ("r", DARK, (9, 5, 11, 6))),
    "flag": (("l", CREAM, (6, 4, 6, 17)), ("p", CORAL, (7, 4, 16, 4, 13, 8, 16, 11, 7, 11))),
    "appeal": (("p", GOLD, (10, 2, 12, 7, 18, 8, 14, 12, 15, 18, 10, 15, 5, 18, 6, 12, 2, 8, 8, 7)),),
    "classes": (("r", CREAM, (3, 3, 8, 8)), ("r", GOLD, (12, 3, 17, 8)),
                ("r", GREEN, (3, 12, 8, 17)), ("r", SEA, (12, 12, 17, 17))),
    "condition": (("p", GREEN, (3, 10, 6, 8, 9, 12, 16, 5, 18, 8, 9, 17)),),
    "ledger": (("r", CREAM, (3, 3, 17, 17)), ("l", DARK, (8, 5, 8, 15)),
               ("l", DARK, (5, 8, 15, 8)), ("l", DARK, (5, 12, 15, 12))),
    "growth": (("l", SEA, (3, 4, 3, 17, 17, 17)), ("l", GOLD, (5, 13, 9, 9, 12, 11, 17, 5))),
    "bars": (("r", SEA, (3, 11, 6, 17)), ("r", GREEN, (8, 7, 11, 17)), ("r", GOLD, (13, 3, 16, 17))),
    "guests": (("e", SEA, (2, 5, 8, 11)), ("e", CREAM, (9, 3, 16, 10)),
               ("p", SEA, (2, 16, 2, 13, 5, 11, 8, 13, 8, 16)),
               ("p", CREAM, (8, 17, 8, 13, 12, 10, 16, 11, 18, 14, 18, 17))),
    "compass": (("e", SEA, (3, 3, 17, 17)), ("e", DARK, (5, 5, 15, 15)),
                ("p", CORAL, (13, 4, 12, 11, 8, 9)), ("p", CREAM, (8, 9, 12, 11, 7, 16))),
    "grip": (("l", SEA, (5, 7, 15, 7)), ("l", CREAM, (5, 10, 15, 10)),
             ("l", SEA, (5, 13, 15, 13))),
    "checked": (("r", GOLD, (2, 2, 18, 18)), ("r", DARK, (4, 4, 16, 16)),
                ("p", CREAM, (4, 10, 7, 7, 9, 10, 14, 4, 17, 7, 9, 16))),
    "unchecked": (("r", SEA, (3, 3, 17, 17)), ("r", DARK, (5, 5, 15, 15))),
    "radio": (("e", SEA, (3, 3, 17, 17)), ("e", DARK, (5, 5, 15, 15))),
    "radio-on": (("e", GOLD, (2, 2, 18, 18)), ("e", DARK, (4, 4, 16, 16)), ("e", CREAM, (6, 6, 14, 14))),
    "locate": (("e", SEA, (3, 3, 17, 17)), ("e", DARK, (5, 5, 15, 15)),
               ("r", CREAM, (9, 2, 11, 5)), ("r", CREAM, (9, 15, 11, 18)),
               ("r", CREAM, (2, 9, 5, 11)), ("r", CREAM, (15, 9, 18, 11)),
               ("e", GOLD, (8, 8, 12, 12))),
    "plus": (("r", CREAM, (8, 4, 12, 16)), ("r", CREAM, (4, 8, 16, 12))),
    "minus": (("r", CREAM, (4, 8, 16, 12)),),
    "minimize": (("r", SEA, (4, 13, 16, 16)),),
    "camera": (("p", SEA, (3, 7, 6, 7, 7, 4, 13, 4, 14, 7, 17, 7, 17, 16, 3, 16)),
               ("e", DARK, (6, 7, 14, 15)), ("e", CREAM, (8, 9, 12, 13))),
    "contour": (("l", SEA, (3, 6, 8, 3, 12, 5, 17, 3)),
                ("l", CREAM, (3, 11, 8, 8, 12, 10, 17, 8)),
                ("l", GOLD, (3, 16, 8, 13, 12, 15, 17, 13))),
    "slope": (("p", GREEN, (2, 16, 8, 5, 11, 8, 14, 4, 18, 16)),
              ("p", CREAM, (8, 5, 11, 8, 14, 4, 17, 12, 13, 11, 11, 13, 7, 10))),
    "close": (("l", CORAL, (5, 5, 15, 15)), ("l", CORAL, (15, 5, 5, 15))),
    "up": (("p", CREAM, (3, 13, 10, 6, 17, 13, 14, 15, 10, 11, 6, 15)),),
    "down": (("p", CREAM, (3, 7, 6, 5, 10, 9, 14, 5, 17, 7, 10, 14)),),
    "left": (("p", CREAM, (13, 3, 15, 6, 11, 10, 15, 14, 13, 17, 6, 10)),),
    "right": (("p", CREAM, (7, 3, 14, 10, 7, 17, 5, 14, 9, 10, 5, 6)),),
    "rotate": (("l", SEA, (16, 8, 14, 5, 9, 4, 5, 7, 4, 11, 7, 15, 12, 16, 16, 13)),
               ("p", CREAM, (17, 3, 17, 10, 10, 10)),),
}
TOOLBAR_SYMBOLS = (
    "folder", "pause", "settings", "news", "coins", "map", "raise", "lower", "demolish",
    "cabin", "hotel", "dining", "shop", "sport", "leisure", "park", "path", "rental", "plane",
    "harbor", "power", "warning", "info",
)


def paint_symbol(draw: ImageDraw.ImageDraw, name: str, x: int, y: int, side: float) -> None:
    for shape, color, coords in SYMBOLS[name]:
        points = [(round(x + u * side / 20), round(y + v * side / 20))
                  for u, v in zip(coords[::2], coords[1::2], strict=True)]
        if shape == "p":
            draw.polygon(points, fill=color)
        elif shape == "l":
            draw.line(points, fill=color, width=max(1, round(side * .085)), joint="curve")
        elif shape == "e":
            draw.ellipse((points[0], points[1]), fill=color)
        else:
            draw.rectangle((points[0], points[1]), fill=color)


def icon_tile(name: str, size: tuple[int, int], pressed: bool = False, scale: int = 8) -> Image.Image:
    w, h = (value * scale for value in size)
    canvas = Image.new("RGB", (w, h), "#26262c")
    draw = ImageDraw.Draw(canvas)
    face_top, face_bottom = ((98, 82, 64), (129, 105, 74)) if pressed else ((100, 101, 112), (65, 66, 77))
    for row in range(scale, h - scale):
        fraction = (row - scale) / max(1, h - 2 * scale - 1)
        color = tuple(round(top + (bottom - top) * fraction)
                      for top, bottom in zip(face_top, face_bottom, strict=True))
        draw.line((scale, row, w - scale - 1, row), fill=color)
    draw.line((scale, scale, w - scale - 1, scale), fill="#655140" if pressed else "#a7a6b0", width=scale)
    draw.line((scale, h - 2 * scale, w - scale - 1, h - 2 * scale),
              fill="#c5a875" if pressed else "#41414b", width=scale)
    side = min(w, h) - (4 if min(size) <= 16 else 5) * scale
    inset = scale if pressed else 0
    if side > 0:
        paint_symbol(draw, name, (w - side) // 2, (h - side) // 2 + inset, side)
    return canvas


def native_icon(name: str, size: tuple[int, int], pressed: bool = False, *, scale: int = 1) -> Image.Image:
    if scale > 1:
        return icon_tile(name, size, pressed, scale)
    return icon_tile(name, size, pressed).resize(size, Image.Resampling.LANCZOS)


def symbol_gallery() -> Image.Image:
    cell = 224
    columns = 8
    canvas = Image.new("RGB", (columns * cell, ((len(SYMBOLS) + columns - 1) // columns) * cell), "#313339")
    for index, name in enumerate(SYMBOLS):
        canvas.paste(icon_tile(name, (25, 25)), (index % columns * cell + 12, index // columns * cell + 12))
    return canvas


def toolbar(size: tuple[int, int], active: bool) -> Image.Image:
    scale = 8
    canvas = Image.new("RGB", (size[0] * scale, size[1] * scale), "#313339")
    for left, symbol in zip(LEFTS, TOOLBAR_SYMBOLS, strict=True):
        canvas.paste(icon_tile(symbol, (25, 25), pressed=active, scale=scale), (left * scale, 0))
    return canvas


TOOLBAR_STRIPS = {"MENULEI3", "INFOLEI", "STATUSLE", "HELP"}


def map_strip(size: tuple[int, int], title: bool, scale: int = 1) -> Image.Image:
    width, height = (side * scale for side in size)
    ramp = Image.linear_gradient("L").resize((width, height))
    image = ImageOps.colorize(ramp, "#685072" if title else "#42454f",
                              "#382d46" if title else "#252831")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, scale - 1), fill="#808288")
    draw.rectangle((0, height - scale, width - 1, height - 1), fill="#c2a774" if title else "#5f6167")
    return image
