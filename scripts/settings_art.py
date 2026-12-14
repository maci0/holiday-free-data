"""Render the settings pane and controls on the native OPTIONEN control grid."""

from PIL import Image, ImageDraw

from control_art import bevel, surface
from main_toolbar import control_face, gradient, title_bar

SETTINGS_SCALE = 8
SETTINGS_SYMBOLS = {"OPTCH", "OPTCHPR", "OPTRA", "OPTRAPR"}
SETTINGS_BUTTONS = {"OPTKN", "OPTKNPR", "OPTTOP", "OPTTOPPR"}
SETTINGS_ART = set(SETTINGS_SYMBOLS) | SETTINGS_BUTTONS | {"OPTIONEN"}


def settings_art(size: tuple[int, int], name: str) -> Image.Image:
    s = SETTINGS_SCALE
    if name in SETTINGS_SYMBOLS:
        pressed = name.endswith("PR")
        image = control_face(size, s, "amber" if pressed else "silver").copy()
        draw = ImageDraw.Draw(image)
        rim = (2*s, 2*s, 14*s-1, 14*s-1)
        if name.startswith("OPTRA"):
            draw.ellipse(rim, fill="#fcf3dd", outline="#55483a", width=s)
            if pressed:
                draw.ellipse((4*s, 4*s, 12*s-1, 12*s-1), fill="#315c51", outline="#23433d", width=s//2)
                draw.ellipse((5*s, 5*s, 8*s, 7*s), fill="#6fa794")
        else:
            draw.rounded_rectangle(rim, radius=s, fill="#326057" if pressed else "#fbf4e1",
                                   outline="#55483a", width=s)
            if pressed:
                check = [(int(x*s), int(y*s)) for x, y in ((4, 8), (7, 11), (12, 5))]
                draw.line(check, fill="#203a35", width=3*s, joint="curve")
                draw.line(check, fill="#fff6dd", width=2*s, joint="curve")
        return image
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

    image.paste(title_bar((340,18),s),(s,0))
    panel((1, 18, 341, 20), "#ad8659")
    for left, top, right, bottom in (
        (7, 22, 169, 210), (7, 213, 169, 271), (7, 273, 169, 331), (7, 333, 169, 373),
        (174, 22, 335, 114), (174, 118, 335, 194), (174, 197, 335, 314),
    ):
        panel((left, top, right, bottom), "#f5edda", "#847562")
        panel((left+1, top+1, right-1, bottom-1), "#efe6d2", "#fff6e2")
        head = gradient(((right-left-2)*s, 17*s), "#e5e9d9", "#cbdecf", "#b6cfc4")
        image.paste(head, ((left+1)*s, (top+1)*s))
        panel((left+1, top+1, left+3, top+18), "#406d62")
        panel((left+1, top+18, right-1, top+19), "#a29479")
    for left, right, tops in ((9, 167, (61, 97, 133)), (176, 333, (59, 95, 156, 234, 270))):
        for y in tops:
            panel((left, y, right, y+18), "#e6ddc9")
    panel((8, 170, 168, 171), "#a29479")
    panel((176, 290, 333, 291), "#a29479")
    panel((174, 316, 335, 373), "#c8c4af", "#847562")
    return image
