"""Draw original toolbar icons inside the Win16 button hit rectangles."""
from pathlib import Path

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

# Coordinates are on a 20 by 20 design grid. Each polyline is drawn with round joints.
ICONS = (
    (((2,9),(2,4),(8,4),(10,7),(17,7),(17,16),(2,16),(2,9),(7,9)),),  # Folder
    (((7,4),(7,16)), ((13,4),(13,16))),  # Pause
    (((3,5),(17,5)), ((3,10),(17,10)), ((3,15),(17,15)),
     ((7,3),(7,7)), ((13,8),(13,12)), ((8,13),(8,17))),  # Settings
    (((3,4),(17,4),(17,16),(3,16),(3,4)), ((6,8),(14,8)), ((6,12),(12,12))),  # News
    (((4,13),(4,16),(7,17),(15,17),(17,15),(17,7),(15,5),(7,5),(4,7),(4,13),(7,15),(14,15)),
     ((4,7),(7,9),(14,9),(17,7)), ((4,11),(7,12),(14,12),(17,11))),  # Coins
    (((2,5),(7,3),(12,5),(17,3),(17,15),(12,17),(7,15),(2,17),(2,5)),
     ((7,3),(7,15)), ((12,5),(12,17))),  # Map
    (((3,16),(17,16)), ((10,13),(10,4)), ((6,8),(10,4),(14,8))),  # Raise
    (((3,16),(17,16)), ((10,4),(10,13)), ((6,9),(10,13),(14,9))),  # Lower
    (),  # Demolish artwork
    (((2,10),(10,3),(18,10)), ((5,8),(5,17),(15,17),(15,8)), ((9,17),(9,12),(12,12),(12,17))),  # House
    (((4,17),(4,3),(16,3),(16,17),(4,17)), ((7,7),(13,7)), ((7,11),(13,11)),
     ((8,17),(8,14),(12,14),(12,17))),  # Hotel
    (((5,3),(5,8),(8,10),(8,17)), ((11,3),(11,8),(8,10)), ((8,3),(8,8)),
     ((15,3),(15,17))),  # Dining
    (((3,9),(5,3),(15,3),(17,9),(3,9)), ((5,9),(5,17),(15,17),(15,9)), ((9,10),(9,17))),  # Shop
    (((4,5),(8,3),(12,5),(13,9),(10,12),(6,12),(3,9),(4,5)), ((10,12),(16,17)),
     ((6,7),(10,7)), ((7,5),(7,10))),  # Racquet
    (((2,10),(5,6),(10,4),(15,6),(18,10),(2,10)), ((10,4),(10,17)), ((7,17),(15,17))),  # Umbrella
    (((8,17),(11,7),(4,5),(2,8)), ((11,7),(8,3),(5,2)), ((11,7),(15,3),(18,5)),
     ((11,7),(16,8),(17,11))),  # Palm
    (((3,16),(3,9),(6,6),(10,6),(13,3),(17,3)), ((8,16),(8,10),(13,10),(16,7),(17,7))),  # Path
    (((3,13),(8,16),(14,16),(17,12),(3,13)), ((9,12),(9,3),(14,10),(9,10))),  # Sailboat
    (((10,3),(10,16)), ((3,11),(10,7),(17,11)), ((6,16),(10,13),(14,16))),  # Aircraft
    (((10,4),(10,15)), ((6,8),(14,8)), ((3,11),(4,15),(10,17),(16,15),(17,11)),
     ((9,3),(11,3),(12,5),(10,6),(8,5),(9,3))),  # Anchor
    (((11,2),(5,11),(10,11),(8,18),(16,8),(11,8),(11,2)),),  # Power
    (((10,3),(18,17),(2,17),(10,3)), ((10,8),(10,12)), ((10,15),(10,15))),  # Warning
    (((10,4),(10,5)), ((8,8),(10,8),(10,16)), ((7,16),(13,16))),  # Information
)


def toolbar(size: tuple[int, int], active: bool, dozer: Path) -> Image.Image:
    scale = 4
    canvas = Image.new("RGB", (size[0] * scale, size[1] * scale), "#192e36")
    draw = ImageDraw.Draw(canvas)
    for left, paths in zip(LEFTS, ICONS, strict=True):
        x = left * scale
        draw.rectangle((x, 0, x + 25 * scale - 1, 25 * scale - 1),
                       fill="#286768" if active else "#324c56",
                       outline="#b4d1b0" if active else "#6c838b", width=scale)
        draw.line((x + scale, 23 * scale, x + 24 * scale - 1, 23 * scale),
                  fill="#162c35", width=scale)
        for path in paths:
            points = [((left + u + 2) * scale, (v + 2) * scale) for u, v in path]
            draw.line(points, fill="#fff0bd" if active else "#dce9da",
                      width=round(1.5 * scale), joint="curve")
    with Image.open(dozer) as painting:
        icon = ImageOps.contain(painting.convert("RGBA"), (21 * scale, 19 * scale), Image.Resampling.LANCZOS)
    canvas.paste(icon, (LEFTS[8] * scale + (25 * scale - icon.width) // 2,
                        (25 * scale - icon.height) // 2), icon)
    return canvas


def map_strip(size: tuple[int, int], title: bool) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size, "#223944" if title else "#182e38")
    draw = ImageDraw.Draw(image)
    draw.line((0, 0, width - 1, 0), fill="#637e89")
    draw.line((0, height - 1, width - 1, height - 1), fill="#a89059" if title else "#405e6a")
    return image
