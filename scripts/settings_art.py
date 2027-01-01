"""Render the settings pane and controls on the native OPTIONEN control grid."""

from PIL import Image, ImageDraw, ImageOps

from control_art import bevel, surface, toggle_button
from main_toolbar import gradient, title_bar

SETTINGS_SCALE = 8
SETTINGS_SYMBOLS = {"OPTCH", "OPTCHPR", "OPTRA", "OPTRAPR"}
SETTINGS_BUTTONS = {"OPTKN", "OPTKNPR", "OPTTOP", "OPTTOPPR"}
SETTINGS_ART = set(SETTINGS_SYMBOLS) | SETTINGS_BUTTONS | {"OPTIONEN"}


def settings_art(size: tuple[int, int], name: str) -> Image.Image:
    s = SETTINGS_SCALE
    if name in SETTINGS_SYMBOLS:
        assert size == (16, 16)
        return toggle_button(16, name.endswith("PR"), s, radio=name.startswith("OPTRA"))
    width, height = size
    image = surface(size, s)
    draw = ImageDraw.Draw(image)

    def panel(bounds: tuple[int, int, int, int], fill: str, edge: str | None = None) -> None:
        x, y, right, bottom = bounds
        draw.rectangle((x * s, y * s, right * s - 1, bottom * s - 1), fill=fill, outline=edge, width=s)

    if name in SETTINGS_BUTTONS:
        pressed = name.endswith("PR")
        primary = name.startswith("OPTKN")
        # The game leaves out the last two columns of these bitmaps.
        bevel(image, (0, 0, width-3, height-1), pressed, s, primary=primary)
        return image

    # The caption is centered at x 177.5, y 8.
    title = title_bar((340,18),s,176.5,8).convert("L")
    image.paste(ImageOps.colorize(title, "#142d24", "#f9dfa4", "#43614c", midpoint=112), (s,0))
    panel((1, 18, 341, 19), "#e5c598")
    panel((1, 19, 341, 20), "#876748")
    for left, top, right, bottom in (
        (7, 22, 169, 210), (7, 213, 169, 271), (7, 273, 169, 331), (7, 333, 169, 373),
        (174, 22, 335, 114), (174, 118, 335, 194), (174, 197, 335, 314),
    ):
        panel((left, top, right, bottom), "#f5edda", "#847562")
        page = gradient(((right-left-2)*s, (bottom-top-2)*s), "#fcf6e6", "#f3ead6", "#e8dcc4")
        image.paste(page, ((left+1)*s, (top+1)*s))
        # The boxes in the left headings reach one row lower than the text in the right ones.
        rule = top + (19 if left == 7 else 18)
        head = gradient(((right-left-2)*s, (rule-top-1)*s), "#f0ecdc", "#dee3cc", "#bccbb4")
        image.paste(head, ((left+1)*s, (top+1)*s))
        panel((left+1, top+1, left+3, rule), "#4b6654")
        panel((left+3, top+1, right-1, top+2), "#fff8e4")
        panel((left+1, rule, right-1, rule+1), "#9b977e")
        panel((left+1, bottom-2, right-1, bottom-1), "#fff2d8")
    for left, right, tops in ((9, 167, (61, 97, 133)), (176, 333, (59, 95, 156, 234, 270))):
        for y in tops:
            panel((left, y, right, y+18), "#e8dfca")
    panel((8, 170, 168, 171), "#a29479")
    panel((176, 292, 333, 293), "#a29479")
    return image
