"""Render the settings pane and controls on the native OPTIONEN control grid."""

from PIL import Image, ImageDraw

from main_toolbar import icon_tile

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
    image = Image.new("RGB", (width * s, height * s), "#233945")
    draw = ImageDraw.Draw(image)

    def panel(bounds: tuple[int, int, int, int], fill: str, edge: str | None = None) -> None:
        x, y, right, bottom = bounds
        draw.rectangle((x * s, y * s, right * s - 1, bottom * s - 1), fill=fill, outline=edge, width=s)

    if name in SETTINGS_BUTTONS:
        pressed = name.endswith("PR")
        primary = name.startswith("OPTKN")
        face = "#265052" if pressed else "#376269" if primary else "#304b58"
        panel((0, 0, width, height), face, "#85a497" if pressed else "#68838c")
        panel((1, height - 2, width - 1, height - 1), "#172c37")
        if not pressed:
            panel((1, 1, width - 1, 2), "#5d8187")
        return image

    panel((0, 0, 342, 377), "#233945", "#698088")
    panel((1, 1, 341, 20), "#182c36")
    panel((16, 19, 341, 20), "#a58c5d")
    for bounds in (
        (7, 22, 169, 210), (7, 213, 169, 271), (7, 273, 169, 331), (7, 333, 169, 373),
        (174, 22, 335, 114), (174, 118, 335, 194), (174, 197, 335, 314),
    ):
        panel(bounds, "#1c333e", "#3e5864")
    for y in range(43, 169, 36):
        panel((8, y, 168, y + 18), "#29434e")
    panel((8, 170, 168, 171), "#45616c")
    panel((174, 316, 335, 373), "#1b303a", "#3e5864")
    return image
