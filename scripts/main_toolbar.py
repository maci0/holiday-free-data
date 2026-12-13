"""Draw original toolbar icons inside the Win16 button hit rectangles."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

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
    "#fffdec", "#ffbe21", "#0bbdea", "#79dc3a", "#ff4833", "#122e49",
)

SYMBOLS = {
    "folder": (("p", "#cf6f0f", (1, 4, 8, 4, 10, 6, 17, 6, 17, 17, 1, 17)),
               ("r", CREAM, (3, 7, 15, 14)), ("p", GOLD, (1, 17, 4, 9, 19, 9, 16, 17)),
               ("l", "#ffef85", (5, 10, 17, 10))),
    "pause": (("r", "#164483", (4, 3, 8, 17)), ("r", "#164483", (12, 3, 16, 17))),
    "settings": (("l", SEA, (3, 5, 17, 5)), ("l", SEA, (3, 10, 17, 10)),
                 ("l", SEA, (3, 15, 17, 15)), ("r", CREAM, (6, 3, 8, 7)),
                 ("r", GOLD, (12, 8, 14, 12)), ("r", CREAM, (8, 13, 10, 17))),
    "news": (("r", CREAM, (3, 3, 16, 17)), ("r", CORAL, (5, 5, 14, 7)),
             ("r", DARK, (5, 9, 8, 13)), ("l", DARK, (10, 10, 14, 10)),
             ("l", DARK, (10, 13, 14, 13)), ("l", DARK, (5, 15, 14, 15))),
    "coins": (("r", "#ab5406", (2, 6, 13, 16)), ("e", GOLD, (2, 3, 13, 8)),
              ("l", "#fff08c", (2, 10, 12, 10)), ("l", GOLD, (2, 13, 12, 13)),
              ("e", DARK, (8, 7, 19, 18)), ("e", "#ffeb70", (9, 7, 19, 17)),
              ("e", "#f79e09", (11, 9, 17, 15)), ("l", CREAM, (13, 10, 13, 13))),
    "map": (("p", SEA, (2, 5, 7, 3, 13, 5, 18, 3, 18, 15, 13, 17, 7, 15, 2, 17)),
            ("l", DARK, (7, 5, 7, 14)), ("l", DARK, (13, 6, 13, 15)),
            ("p", GREEN, (3, 11, 6, 8, 10, 9, 13, 7, 17, 9, 15, 13, 10, 12, 7, 13))),
    "raise": (("p", GREEN, (2, 16, 7, 12, 13, 12, 18, 16, 13, 18, 7, 18)),
              ("p", GOLD, (10, 2, 15, 7, 12, 7, 12, 11, 8, 11, 8, 7, 5, 7))),
    "lower": (("p", SEA, (2, 15, 7, 12, 13, 12, 18, 15, 13, 18, 7, 18)),
              ("p", CREAM, (8, 2, 12, 2, 12, 6, 15, 6, 10, 11, 5, 6, 8, 6))),
    "demolish": (("p", GOLD, (3, 5, 11, 3, 13, 7, 8, 9, 6, 8)),
                 ("p", CREAM, (8, 8, 11, 7, 16, 15, 13, 17)), ("r", CORAL, (3, 14, 8, 17))),
    "cabin": (("r", CREAM, (4, 9, 16, 17)), ("p", "#c0281d", (1, 11, 10, 2, 19, 11)),
              ("p", CORAL, (1, 10, 10, 2, 18, 10)), ("r", DARK, (10, 12, 13, 17)),
              ("r", SEA, (5, 12, 8, 15)), ("l", GREEN, (2, 17, 18, 17))),
    "hotel": (("r", "#21609c", (5, 4, 17, 17)), ("r", CREAM, (3, 3, 14, 17)),
              ("r", CORAL, (2, 2, 15, 4)), ("r", DARK, (5, 6, 7, 8)),
              ("r", DARK, (10, 6, 12, 8)), ("r", DARK, (5, 10, 7, 12)),
              ("r", DARK, (10, 10, 12, 12)), ("r", SEA, (7, 14, 10, 17)),
              ("l", GOLD, (2, 17, 18, 17))),
    "dining": (("e", CREAM, (4, 4, 16, 16)), ("e", "#169ac5", (5, 5, 15, 15)),
               ("e", CREAM, (6, 6, 14, 14)), ("e", CORAL, (8, 8, 12, 12)),
               ("l", GOLD, (2, 4, 2, 17)), ("r", GOLD, (1, 6, 3, 9)),
               ("p", GOLD, (17, 4, 19, 3, 19, 17, 17, 17))),
    "shop": (("r", CREAM, (4, 8, 16, 17)), ("p", CORAL, (2, 9, 4, 4, 16, 4, 18, 9)),
             ("r", CREAM, (6, 4, 8, 9)), ("r", CREAM, (12, 4, 14, 9)),
             ("r", DARK, (6, 11, 10, 14)), ("r", DARK, (12, 11, 14, 17))),
    "sport": (("e", GREEN, (3, 3, 17, 17)), ("l", DARK, (5, 5, 7, 9, 6, 13, 5, 14)),
              ("l", DARK, (15, 5, 13, 9, 14, 13, 15, 14)), ("l", CREAM, (7, 4, 13, 4))),
    "leisure": (("l", "#ac5417", (10, 7, 10, 17)), ("e", GOLD, (3, 15, 17, 18)),
                ("p", CORAL, (1, 10, 4, 5, 10, 3, 16, 5, 19, 10)),
                ("p", CREAM, (5, 10, 10, 3, 15, 10)), ("e", GOLD, (9, 2, 11, 4))),
    "park": (("p", "#a2591b", (7, 17, 10, 9, 9, 6, 12, 6, 12, 11, 10, 17)),
             ("p", "#077853", (11, 7, 6, 6, 1, 10, 3, 5, 6, 3, 11, 4, 15, 3, 19, 5, 19, 9, 15, 6)),
             ("p", GREEN, (11, 5, 8, 1, 13, 2, 13, 5, 17, 7, 17, 12, 12, 8, 10, 8, 5, 13, 6, 8)),
             ("e", GOLD, (3, 16, 16, 18))),
    "path": (("p", DARK, (1, 14, 8, 10, 8, 6, 15, 1, 19, 5, 14, 9, 14, 14, 6, 19)),
             ("l", GOLD, (5, 15, 9, 13)), ("l", CREAM, (11, 11, 11, 8)), ("l", GOLD, (13, 6, 16, 4))),
    "rental": (("p", GOLD, (3, 15, 5, 9, 11, 3, 17, 1, 18, 6, 15, 11, 9, 16, 4, 17)),
               ("l", CORAL, (5, 15, 16, 3)), ("l", "#007fa5", (2, 18, 7, 17, 13, 18, 18, 16))),
    "plane": (("p", CREAM, (9, 2, 11, 2, 11, 7, 18, 12, 18, 14, 11, 11, 11, 15, 14, 17,
                            14, 18, 10, 17, 6, 18, 6, 17, 9, 15, 9, 11, 2, 14, 2, 12, 9, 7)),),
    "harbor": (("p", "#134e91", (1, 10, 19, 10, 15, 16, 5, 16)), ("r", CREAM, (5, 7, 15, 11)),
               ("r", CORAL, (9, 3, 12, 7)), ("l", CORAL, (5, 15, 15, 15)),
               ("l", SEA, (2, 18, 6, 17, 10, 18, 14, 17, 18, 18))),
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
    "close": (("p", CREAM, (3, 5, 5, 3, 10, 8, 15, 3, 17, 5, 12, 10, 17, 15, 15, 17,
                              10, 12, 5, 17, 3, 15, 8, 10)),),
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
    light, dark = ("#076786", "#10b7bc") if pressed else ("#f7fdff", "#739ab6")
    if name == "close":
        light, dark = ("#991d39", "#fa5428") if pressed else ("#ff8867", "#bd243b")
    ramp = Image.linear_gradient("L").resize((w, h))
    canvas = ImageOps.colorize(ramp, light, dark)
    draw = ImageDraw.Draw(canvas)
    edge = "#ffd36a" if pressed else "#132f4c"
    draw.rectangle((0, 0, w-1, h-1), outline=edge, width=scale)
    draw.line([(scale, h-scale-1), (scale, scale), (w-scale-1, scale)],
              fill="#064269" if pressed else "#ffffff", width=scale)
    draw.line([(scale, h-scale-1), (w-scale-1, h-scale-1), (w-scale-1, scale)],
              fill="#80f6df" if pressed else "#466386", width=scale)
    side = min(w, h) - (3 if min(size) <= 16 else 4) * scale
    if side > 0:
        symbol = Image.new("RGBA", canvas.size)
        paint_symbol(ImageDraw.Draw(symbol), name, (w-side)//2, (h-side)//2 + int(pressed)*scale, side)
        mask = symbol.getchannel("A")
        outline = mask.filter(ImageFilter.MaxFilter(2 * round(.8 * scale) + 1))
        canvas.paste("#f5fffa", (0, scale, w, h+scale), outline)
        canvas.paste("#10263f", (0, 0, w, h), outline)
        shade = ImageOps.colorize(ramp, "#ffffff", "#b6bac1", "#ffffff", midpoint=82)
        enamel = ImageChops.multiply(symbol.convert("RGB"), shade)
        glint = ImageChops.subtract(mask, ImageChops.offset(mask, scale//2, scale))
        enamel.paste("#ffffff", mask=glint.point(lambda a: a // 3))
        canvas.paste(enamel, mask=mask)
    return canvas


def native_icon(name: str, size: tuple[int, int], pressed: bool = False, *, scale: int = 1) -> Image.Image:
    if scale > 1:
        return icon_tile(name, size, pressed, scale)
    return icon_tile(name, size, pressed).resize(size, Image.Resampling.LANCZOS)


def symbol_gallery() -> Image.Image:
    cell = 224
    columns = 8
    canvas = Image.new("RGB", (columns * cell, ((len(SYMBOLS) + columns - 1) // columns) * cell), "#143958")
    for index, name in enumerate(SYMBOLS):
        canvas.paste(icon_tile(name, (25, 25)), (index % columns * cell + 12, index // columns * cell + 12))
    return canvas


def toolbar(size: tuple[int, int], active: bool) -> Image.Image:
    scale = 8
    canvas = Image.new("RGB", (size[0] * scale, size[1] * scale), "#143958")
    draw = ImageDraw.Draw(canvas)
    for left, prev in zip(LEFTS[1:], LEFTS[:-1], strict=True):
        if left - prev > 25:
            x = (left - 7)*scale
            for y in (7, 12, 17):
                draw.ellipse((x-scale, (y-1)*scale, x+scale, (y+1)*scale), fill="#fed26e")
    for left, symbol in zip(LEFTS, TOOLBAR_SYMBOLS, strict=True):
        canvas.paste(icon_tile(symbol, (25, 25), pressed=active, scale=scale), (left * scale, 0))
    return canvas


TOOLBAR_STRIPS = {"MENULEI3", "INFOLEI", "STATUSLE", "HELP"}


def map_strip(size: tuple[int, int], title: bool, scale: int = 1) -> Image.Image:
    width, height = (side * scale for side in size)
    ramp = Image.linear_gradient("L").resize((width, height))
    image = ImageOps.colorize(ramp, "#077f87" if title else "#315b7e",
                              "#06395d" if title else "#142949")
    draw = ImageDraw.Draw(image)
    if title:
        # Broken diagonal facets recall the glass title strip without crossing the text baseline.
        for x in range(-height, width, 17 * scale):
            draw.polygon([(x, 0), (x+height, 0), (x+5*scale, height//3)], fill="#138e90")
            draw.polygon([(x, height), (x+height, height), (x+height, height*2//3)], fill="#0d4a71")
    draw.rectangle((0, 0, width - 1, scale - 1), fill="#5fe5d2" if title else "#6388a5")
    draw.rectangle((0, height - scale, width - 1, height - 1), fill="#ffcb59" if title else "#10253e")
    return image


def title_bar(size: tuple[int, int], scale: int) -> Image.Image:
    strip = map_strip(size, True, scale)
    # Use amethyst on floating windows to distinguish them from the map.
    return ImageOps.colorize(strip.convert("L"), "#251351", "#ffcf70", "#8241bf", midpoint=110)
