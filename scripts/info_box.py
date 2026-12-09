"""Artwork and layout for the tile and business information panel."""

from PIL import Image, ImageDraw

from control_art import PANEL_SCALE, scaled_bounds
from main_toolbar import icon_tile

PANEL = "#233945"
HEADER = "#192e36"
RULE = "#627b86"
FACE = "#324c56"
PRESSED = "#286768"
TEXT = "#dce9da"


INFO_BOX_ART = {
    "INFOBOX", "IBBUTTON", "IBBUTPRE", "IBBLNK", "IBBLNKPR", "IBBRTS", "IBBRTSPR",
    "SCHLKN", "SCHLKNPR",
}


def info_box_bitmap(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    scaled_size = (width * scale, height * scale)
    pressed = name.endswith("PR") or name == "IBBUTPRE"
    if name != "INFOBOX" and width == 16:
        icon = icon_tile("right" if name.startswith("IBBRTS") else "left", size, pressed, PANEL_SCALE)
        return icon if scale == PANEL_SCALE else icon.resize(scaled_size, Image.Resampling.LANCZOS)

    fill = PANEL if name == "INFOBOX" else PRESSED if pressed else FACE
    image = Image.new("RGB", scaled_size, fill)
    draw = ImageDraw.Draw(image)

    def rectangle(bounds: tuple[int, int, int, int], *, fill: str | None = None,
                  outline: str | None = None) -> None:
        draw.rectangle(scaled_bounds(bounds, scale), fill=fill, outline=outline, width=scale)

    if name == "INFOBOX":
        rectangle((1, 1, width - 1, 16), fill=HEADER)
        rectangle((1, 17, width - 1, 17), fill="#a88b53")
        # The native panel copies its closing edges from x=283 and y=203.
        rectangle((285, 1, 285, height - 1), fill=RULE)
        rectangle((286, 1, 286, height - 1), fill=HEADER)
        rectangle((1, 204, width - 2, 204), fill=RULE)
        rectangle((1, 205, width - 1, 205), fill=HEADER)
        rectangle((0, 0, width - 1, 0), fill=RULE)
        rectangle((0, 0, 0, height - 1), fill=RULE)
    else:
        rectangle((0, 0, width - 1, height - 1), outline=RULE)
        rectangle((1, 1, width - 2, 1), fill=HEADER if pressed else "#91a9ae")
        rectangle((1, height - 2, width - 2, height - 2), fill="#57908a" if pressed else HEADER)
    return image


def masks(size: int, groups: list[tuple[int, ...]]) -> list[str]:
    return [" ".join(str(int(i in group)) for i in range(size)) for group in groups]


def info_box_table() -> list[str]:
    # The row and action numbers are the dispatch indices in INFOBOXU.PAS.
    lodging = (0, 3, 4, 5, 6, 8, 10)
    business = (0, 3, 4, 5, 7, 9, 10)
    rows = [lodging] * 2 + [business] * 9 + [
        (1, 3), (1, 12), (1, 3, 11), (13, 14, 15, 16),
    ]
    geometry = []
    for row in range(17):
        if row in (0, 1, 11):
            fields = (15, 0, 0, 8, 216, 0, 0, 0, 224)
        elif row == 13:
            fields = (15, 8, 216, 0, 0, 0, 0, 0, 224)
        else:
            fields = (15, 8, 105, 108, 186, 189, 216, 0, 224)
        geometry.append("".join(f"{value:5d}" for value in fields))

    group_layouts = [(224, 22, 0, 0, 0, 0, 0, 0)] * 8
    group_layouts[1] = group_layouts[2] = (224, 22, 1, 8, 64, 1, 96, 76)
    buttons = [
        (124, 88, 19), (76, 16, 16), (178, 16, 16), (68, 88, 19),
        (12, 88, 19), (12, 88, 19), (124, 88, 19), (12, 88, 19), (12, 88, 19),
    ]
    group_buttons = [(0, 4), (1, 2), (1, 2), (3,), (6, 8), (4,), (6, 7), (6,)]
    mode_groups = [(0, 1, 4)] * 2 + [(0, 2, 4)] * 9 + [(6,), (6,), (3, 6), (4,)]
    return [
        "Visible text rows", *masks(17, rows),
        "", "Text row geometry", *geometry,
        "", "Panel width", f"{288:5d}",
        "", "Panel height", f"{206:5d}",
        "", "Text alignment",
        *[" left  left " + (" left " if i in (0, 1, 11) else "right ") for i in range(17)],
        "", "Action layout", "width height header left width footer left width",
        *[" ".join(map(str, row)) for row in group_layouts],
        "", "Button geometry", "left width height",
        *[" ".join(map(str, row)) for row in buttons],
        "", "Buttons by group", *masks(9, group_buttons),
        "", "Groups by mode", *masks(8, mode_groups),
    ]
