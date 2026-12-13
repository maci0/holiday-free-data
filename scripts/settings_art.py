"""Render the settings pane and controls on the native OPTIONEN control grid."""

from PIL import Image, ImageDraw

from main_toolbar import icon_tile, map_strip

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
    image = Image.new("RGB", (width * s, height * s), "#3c3e44")
    draw = ImageDraw.Draw(image)

    def panel(bounds: tuple[int, int, int, int], fill: str, edge: str | None = None) -> None:
        x, y, right, bottom = bounds
        draw.rectangle((x * s, y * s, right * s - 1, bottom * s - 1), fill=fill, outline=edge, width=s)

    if name in SETTINGS_BUTTONS:
        pressed = name.endswith("PR")
        primary = name.startswith("OPTKN")
        face = "#59442e" if pressed else "#28615f" if primary else "#50545f"
        panel((0, 0, width, height), face, "#dfb76d" if pressed else "#8ec8bc" if primary else "#84868c")
        panel((1, height - 2, width - 1, height - 1), "#2f3137")
        if not pressed:
            panel((1, 1, width - 1, 2), "#7f8187")
        return image

    panel((0, 0, 342, 377), "#3c3e44", "#82848a")
    image.paste(map_strip((340, 20), True, s), (s, 0))
    for bounds in (
        (7, 22, 169, 210), (7, 213, 169, 271), (7, 273, 169, 331), (7, 333, 169, 373),
        (174, 22, 335, 114), (174, 118, 335, 194), (174, 197, 335, 314),
    ):
        panel(bounds, "#30343d", "#656875")
        left, top, right, _ = bounds
        panel((left + 1, top + 1, right - 1, top + 19), "#414754")
        panel((left + 1, top + 1, left + 3, top + 19), "#caab73")
    for y in range(43, 169, 36):
        panel((8, y, 168, y + 18), "#45474d")
    panel((8, 170, 168, 171), "#63656b")
    panel((174, 316, 335, 373), "#33353b", "#5a5c62")
    return image
