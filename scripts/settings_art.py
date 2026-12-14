"""Render the settings pane and controls on the native OPTIONEN control grid."""

from PIL import Image, ImageDraw

from control_art import bevel, surface
from main_toolbar import icon_tile, title_bar

SETTINGS_SCALE = 8
SETTINGS_SYMBOLS = {
    "OPTCH": ("unchecked", False), "OPTCHPR": ("checked", True),
    "OPTRA": ("radio", False), "OPTRAPR": ("radio-on", True),
}
SETTINGS_BUTTONS = {"OPTKN", "OPTKNPR", "OPTTOP", "OPTTOPPR"}
SETTINGS_ART = set(SETTINGS_SYMBOLS) | SETTINGS_BUTTONS | {"OPTIONEN"}


def settings_art(size: tuple[int, int], name: str) -> Image.Image:
    s = SETTINGS_SCALE
    if name in SETTINGS_SYMBOLS:
        symbol, pressed = SETTINGS_SYMBOLS[name]
        return icon_tile(symbol, size, pressed, s)
    width, height = size
    image = surface(size, s)
    draw = ImageDraw.Draw(image)

    def panel(bounds: tuple[int, int, int, int], fill: str, edge: str | None = None) -> None:
        x, y, right, bottom = bounds
        draw.rectangle((x * s, y * s, right * s - 1, bottom * s - 1), fill=fill, outline=edge, width=s)

    if name in SETTINGS_BUTTONS:
        pressed = name.endswith("PR")
        primary = name.startswith("OPTKN")
        bevel(image, (0, 0, width-1, height-1), pressed, s, primary=primary)
        return image

    image.paste(title_bar((340,20),s),(s,0))
    for bounds in (
        (7, 22, 169, 210), (7, 213, 169, 271), (7, 273, 169, 331), (7, 333, 169, 373),
        (174, 22, 335, 114), (174, 118, 335, 194), (174, 197, 335, 314),
    ):
        panel(bounds, "#cacaca", "#777477")
        left, top, right, _ = bounds
        panel((left + 1, top + 1, right - 1, top + 19), "#adadaf")
        panel((left + 1, top + 1, left + 3, top + 19), "#74338b")
        panel((left + 3,top + 18,right-1,top+19), "#eeeeee")
        for i in range(3):
            x = right-7-i*5
            panel((x,top+7+i,x+2,top+14-i), "#757079")
    for y in range(43, 169, 36):
        panel((8, y, 168, y + 18), "#d5d5d5")
    panel((8, 170, 168, 171), "#888588")
    panel((174, 316, 335, 373), "#bababa", "#737073")
    return image
