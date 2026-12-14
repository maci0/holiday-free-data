"""Shared finance window geometry and button artwork."""

from PIL import Image, ImageDraw
from control_art import HIGHLIGHT, INK, bevel, surface
from main_toolbar import gradient, icon_tile, native_icon, title_bar

TABS = [(124 + i * 36, 5, 155 + i * 36, 36) for i in range(6)]
CLOSE = (346, 5, 441, 36)
FIELD = "#d7d7d7"
RULE = "#797579"
GOLD = "#80369a"
FINANCE_SCALE = 8
FINANCE_PANELS = {
    "GELDFIN", "GELDBIL", "GELDSTAT", "GELDUEB", "GELDB1PR", "GELDB2PR",
    "GELDB3PR", "GELDB7PR", "GELDB5", "GELDB5PR",
}
FINANCE_ART = FINANCE_PANELS | {"GELDMENU", "GELDMEPR"}


def finance_icon(symbol: str, size: tuple[int, int], pressed: bool, scale: int) -> Image.Image:
    if scale == 1:
        return native_icon(symbol, size, pressed)
    return icon_tile(symbol, size, pressed, scale)



def finance_rectangles() -> list[tuple[int, int, int, int]]:
    frame = [
        (0, 0, 447, 386), (0, 0, 447, 15), (0, 16, 447, 344), (0, 345, 447, 386),
        (0, 0, 447, 15), (0, 0, 15, 15), (16, 0, 447, 15), (18, 2, 441, 15),
        (0, 0, 447, 41), *TABS, CLOSE, (352, 14, 435, 29), (0, 0, 447, 328),
    ]
    controls = [
        (241, 80, 264, 100), (391, 80, 414, 100), (241, 32, 264, 52), (391, 32, 414, 52),
        (248, 151, 335, 172), (248, 197, 335, 218), (248, 224, 335, 245),
        (268, 34, 386, 50), (268, 56, 386, 72), (268, 82, 386, 98),
        (12, 34, 232, 50), (20, 56, 232, 72), (12, 82, 232, 98), (12, 124, 222, 141),
        (251, 200, 332, 215), (251, 227, 332, 242),
    ]
    ledger_top = [35 + 16 * i + (16 if i >= 4 else 0) for i in range(13)]
    totals_top = [264, 283, 302]

    def cells(left: int, right: int, tops: list[int]) -> list[tuple[int, int, int, int]]:
        return [(left, top, right, top + 15) for top in tops]

    return [
        *frame, *controls, (148, 12, 292, 27), (296, 12, 441, 27),
        (12, 17, 141, 32), *cells(12, 141, ledger_top[:4]), (12, 99, 141, 114),
        *cells(12, 141, ledger_top[4:]), *cells(12, 82, totals_top[:2]),
        *cells(256, 292, ledger_top), *cells(405, 440, ledger_top), *cells(186, 224, totals_top),
        *cells(148, 251, ledger_top), *cells(296, 400, ledger_top), *cells(84, 182, totals_top),
        (103, 24, 428, 283), (103, 5, 428, 20), (8, 24, 99, 39), (8, 146, 99, 161),
        (8, 270, 99, 285), (103, 301, 247, 316), (280, 301, 428, 316),
    ]


def finance_table() -> list[str]:
    return ["Finance window bounds", *[" ".join(map(str, rect)) for rect in finance_rectangles()]]


def finance_panel(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    pressed = name.endswith("PR")
    if name == "GELDUEB":
        return title_bar(size, scale)
    image = surface(size, scale)
    draw = ImageDraw.Draw(image)

    def rectangle(bounds: tuple[int, int, int, int], *, fill: str | None = None,
                  outline: str | None = None) -> None:
        left, top, right, bottom = bounds
        draw.rectangle((left * scale, top * scale, (right + 1) * scale - 1,
                        (bottom + 1) * scale - 1), fill=fill, outline=outline, width=scale)

    rectangle((0, 0, width - 1, height - 1), outline=RULE)
    rectangle((1, 1, width - 2, 1), fill=INK if pressed else "#f7f7f7")
    rectangle((1, height - 2, width - 2, height - 2), fill=HIGHLIGHT if pressed else INK)

    if name in {"CLOSE", "GELDB1PR", "GELDB3PR", "GELDB5", "GELDB5PR"}:
        bevel(image, (0, 0, width-1, height-1), pressed, scale)
    if name == "TABPR":
        rectangle((2, height - 3, width - 3, height - 3), fill=GOLD)
    if name in {"GELDB2PR", "GELDB7PR"}:
        return finance_icon("plus" if name == "GELDB2PR" else "minus", size, pressed, scale)

    if name in {"GELDFIN", "GELDBIL", "GELDSTAT"}:
        rows = finance_rectangles()
        if name == "GELDFIN":
            for index in (18, 19, 20, 21, 23, 24):
                left, top, right, bottom = rows[index]
                rectangle((left, top, right, bottom), fill=FIELD, outline=RULE)
                if index <= 21:
                    icon = finance_icon("plus" if index in (19, 21) else "minus",
                                        (right - left + 1, bottom - top + 1), False, scale)
                    image.paste(icon, (left * scale, top * scale))
                else:
                    bevel(image, (left, top, right, bottom), False, scale)
            rectangle((10, 113, width - 11, 113), fill=RULE)
        elif name == "GELDBIL":
            rectangle((8, 31, 441, rows[94][3]), fill="#fafafa")
            rectangle((145, 8, 442, 30), fill=FIELD, outline=RULE)
            for _, top, _, bottom in rows[82:95:2]:
                rectangle((8, top - 1, 441, bottom), fill="white")
            rectangle((294, 9, 294, rows[94][3]), fill=RULE)
            for index in (82, 89):
                _, top, _, bottom = rows[index]
                rectangle((8, top, 10, bottom), fill=GOLD)
        else:
            left, top, right, bottom = rows[111]
            # The two-pixel series reach the outermost plot pixels.
            rectangle((left-2, top-2, right+2, bottom+2), fill="#626367", outline=HIGHLIGHT)
            paper = gradient(((right-left+1)*scale, (bottom-top+1)*scale),
                             "#e3e9ed", "#ffffff", "#efede4")
            image.paste(paper, (left*scale, top*scale))
            for division in range(1, 6):
                x = left + (right - left) * division // 6
                y = top + (bottom - top) * division // 6
                rectangle((x, top, x, bottom), fill="#d3d6d8")
                rectangle((left, y, right, y), fill="#c9ccce" if division == 3 else "#d3d6d8")
                rectangle((x, bottom+2, x, bottom+5), fill=RULE)
                rectangle((left-5, y, left-2, y), fill=RULE)
        if name != "GELDSTAT":
            # Balance, loan and change rows: items 51, 52 and 81.
            first, middle, last = rows[51][1], rows[52][3], rows[81]
            rectangle((8, first - 4, 232, last[3] + 4), fill="white", outline=RULE)
            rectangle((10, (middle + last[1]) // 2, 230, (middle + last[1]) // 2), fill=RULE)
    return image


def finance_menu_bitmap(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    pressed = name == "GELDMEPR"
    image = finance_panel(size, name, scale)
    symbols = ("coins", "ledger", "growth", "bars", "guests", "appeal")
    for symbol, (left, top, right, bottom) in zip(symbols, TABS, strict=True):
        tab = finance_icon(symbol, (right - left + 1, bottom - top + 1), pressed, scale)
        x, y = (left - TABS[0][0], 0) if pressed else (left, top)
        image.paste(tab, (x * scale, y * scale))
    if not pressed:
        image.paste(finance_panel((96, 32), "CLOSE", scale), (CLOSE[0] * scale, CLOSE[1] * scale))
        ImageDraw.Draw(image).rectangle((0, 41 * scale, 448 * scale - 1, 42 * scale - 1), fill=HIGHLIGHT)
    return image


def statement_table() -> list[str]:
    """Layout for the standalone 448-by-345 statement canvas."""
    rows = [
        (0, 0, 447, 344), (0, 0, 15, 15),
        (242, 286, 329, 307), (242, 313, 329, 334), (349, 313, 436, 334),
        (244, 288, 327, 305), (244, 315, 327, 332), (351, 315, 434, 332),
        (247, 290, 324, 304), (247, 317, 324, 331), (354, 317, 431, 331),
        (18, 1, 438, 15), (146, 26, 290, 41), (297, 26, 437, 41),
    ]
    ledger_tops = [47 + i * 17 + (6 if i >= 4 else 0) for i in range(13)]
    totals = [284, 303, 323]

    def cells(left: int, right: int, tops: list[int]) -> list[tuple[int, int, int, int]]:
        return [(left, top, right, top + 15) for top in tops]

    rows.extend([
        (12, 29, 139, 43), *cells(12, 140, ledger_tops[:4]), (12, 117, 140, 131),
        *cells(12, 140, ledger_tops[4:]), *cells(12, 80, totals[:2]),
        *cells(255, 290, ledger_tops), *cells(403, 437, ledger_tops), *cells(190, 229, totals),
        *cells(146, 250, ledger_tops), *cells(297, 398, ledger_tops), *cells(85, 185, totals),
    ])
    return ["Statement bounds", *["".join(f"{value:5d}" for value in rect) for rect in rows], ""]
