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
        inner = (3*s, 3*s, 13*s-1, 13*s-1)
        mask = Image.new("L", (10*s, 10*s))
        glass = gradient(mask.size, *(
            ("#7fa89a", "#3e6c61", "#234c45") if pressed else ("#bfac8d", "#f7ecd4", "#fffbeb")))
        mask_draw = ImageDraw.Draw(mask)
        if name.startswith("OPTRA"):
            draw.ellipse(rim, fill="#564737")
            mask_draw.ellipse((0, 0, mask.width-1, mask.height-1), fill=255)
            image.paste(glass, inner[:2], mask)
            if pressed:
                draw.ellipse((5*s, 5*s, 11*s-1, 11*s-1), fill="#22453d", outline="#99bdad", width=s//2)
                draw.arc((6*s, 6*s, 10*s-1, 10*s-1), 185, 300, fill="#dae6cd", width=s//2)
        else:
            draw.rounded_rectangle(rim, radius=2*s, fill="#564737")
            mask_draw.rounded_rectangle((0, 0, mask.width-1, mask.height-1), radius=s, fill=255)
            image.paste(glass, inner[:2], mask)
            if pressed:
                check = [(int(x*s), int(y*s)) for x, y in ((4.5, 8), (7, 10.5), (11.5, 5))]
                draw.line(check, fill="#203a35", width=5*s//2, joint="curve")
                draw.line(check, fill="#fff6dd", width=3*s//2, joint="curve")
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
        panel((3, height-3, width-3, height-2), "#6f8980" if pressed else "#dfc697")
        return image

    image.paste(title_bar((340,18),s),(s,0))
    panel((1, 18, 341, 19), "#e5c598")
    panel((1, 19, 341, 20), "#876748")
    for left, top, right, bottom in (
        (7, 22, 169, 210), (7, 213, 169, 271), (7, 273, 169, 331), (7, 333, 169, 373),
        (174, 22, 335, 114), (174, 118, 335, 194), (174, 197, 335, 314),
    ):
        panel((left, top, right, bottom), "#f5edda", "#847562")
        page = gradient(((right-left-2)*s, (bottom-top-2)*s), "#fcf6e6", "#f3ead6", "#e8dcc4")
        image.paste(page, ((left+1)*s, (top+1)*s))
        head = gradient(((right-left-2)*s, 17*s), "#f0f4e9", "#d5e8df", "#a8c5b9")
        image.paste(head, ((left+1)*s, (top+1)*s))
        panel((left+1, top+1, left+3, top+18), "#537a6f")
        panel((left+3, top+1, right-1, top+2), "#fafff4")
        panel((left+1, top+18, right-1, top+19), "#9eaa96")
        panel((left+1, bottom-2, right-1, bottom-1), "#fff2d8")
    for left, right, tops in ((9, 167, (61, 97, 133)), (176, 333, (59, 95, 156, 234, 270))):
        for y in tops:
            panel((left, y, right, y+18), "#e8dfca")
    panel((8, 170, 168, 171), "#a29479")
    panel((176, 290, 333, 291), "#a29479")
    panel((174, 316, 335, 373), "#c8c4af", "#847562")
    return image
