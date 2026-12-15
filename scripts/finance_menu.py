"""Shared finance window geometry and button artwork."""

from PIL import Image, ImageDraw
from control_art import bevel, scaled_bounds, surface
from main_toolbar import gradient, icon_tile, native_icon, title_bar

TABS = [(124 + i * 36, 5, 155 + i * 36, 36) for i in range(6)]
CLOSE = (346, 5, 441, 36)
RULE = "#84745d"
BRASS = "#a37a42"
EMERALD = "#36665a"
PAPER = "#fffefa"
PAPER_ALT = "#fffdf9"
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
        draw.rectangle(scaled_bounds(bounds, scale), fill=fill, outline=outline, width=scale)

    def plate(bounds: tuple[int, int, int, int], top: str, middle: str, bottom: str) -> None:
        x, y, right, lower = bounds
        face = gradient(((right-x+1)*scale, (lower-y+1)*scale), top, middle, bottom)
        image.paste(face, (x*scale, y*scale))

    rectangle((0, 0, width - 1, height - 1), outline=RULE)
    rectangle((1, 1, width - 2, 1), fill="#fff4d8")
    rectangle((1, height - 2, width - 2, height - 2), fill="#62513d")

    if name in {"CLOSE", "GELDB1PR", "GELDB3PR", "GELDB5", "GELDB5PR"}:
        bevel(image, (0, 0, width-1, height-1), pressed, scale, primary=name == "GELDB5")
    if name in {"GELDB2PR", "GELDB7PR"}:
        return finance_icon("plus" if name == "GELDB2PR" else "minus", size, pressed, scale)

    rows = finance_rectangles()
    if name == "GELDFIN":
        for top, bottom in ((24, 74), (76, 106)):
            rectangle((8, top, 440, bottom), fill=PAPER, outline=RULE)
            rectangle((9, top+1, 10, bottom-1), fill=EMERALD)
        for index in (25, 26, 27):
            left, top, right, bottom = rows[index]
            plate((left-1, top-1, right+1, bottom+1), "#ece5d2", "#fffaf0", PAPER)
            rectangle((left-1, top-1, right+1, bottom+1), outline=RULE)
        for index in (18, 19, 20, 21, 23, 24):
            left, top, right, bottom = rows[index]
            if index <= 21:
                icon = finance_icon("plus" if index in (19, 21) else "minus",
                                    (right-left+1, bottom-top+1), False, scale)
                image.paste(icon, (left*scale, top*scale))
            else:
                bevel(image, (left, top, right, bottom), False, scale)
        rectangle((10, 113, width-11, 113), fill=BRASS)
        rectangle((10, 114, width-11, 114), fill="#fff4d8")
    elif name == "GELDBIL":
        last = rows[94][3]
        rectangle((7, 7, 442, last+1), fill=PAPER, outline=RULE)
        plate((8, 8, 441, 33), "#fcf5e4", "#efdfbc", "#e4cea2")
        plate((296, 8, 441, 33), "#f1f4df", "#dfebd3", "#ccddc4")
        for _, top, _, bottom in rows[37:41:2] + rows[42:50:2]:
            rectangle((8, top, 441, bottom), fill=PAPER_ALT)
        for _, top, _, _ in rows[37:41] + rows[42:51]:
            rectangle((9, top-1, 441, top-1), fill="#f0e8d9")
        expense_top, expense_bottom = rows[41][1], rows[41][3]
        plate((8, expense_top, 441, expense_bottom), "#f8efdb", "#f2e6c9", "#e9d9b6")
        total_top = rows[94][1]
        rectangle((8, total_top, 141, last), fill="#e4eddb")
        for x in (144, 294):
            rectangle((x, 8, x, last), fill="#c7b18e")
        for y in (34, expense_top, total_top-1):
            rectangle((8, y, 441, y), fill=BRASS)
        for index, color in ((36, EMERALD), (41, BRASS), (50, EMERALD)):
            _, top, _, bottom = rows[index]
            rectangle((8, top, 9, bottom), fill=color)
    elif name == "GELDSTAT":
        left, top, right, bottom = rows[111]
        rectangle((left-4, top-4, right+4, bottom+4), fill="#e5d5b4", outline=RULE)
        rectangle((left-1, top-1, right+1, bottom+1), fill="#605543")
        plate((left, top, right, bottom), "#f9f4e7", "#fffefa", "#f9f5ea")
        for division in range(1, 6):
            x = left + (right-left)*division//6
            y = top + (bottom-top)*division//6
            rectangle((x, top, x, bottom), fill="#e9e2d1")
            rectangle((left, y, right, y), fill="#d3d7c6" if division == 3 else "#e9e2d1")
            rectangle((x, bottom+2, x, bottom+4), fill=RULE)
            if division == 3:
                rectangle((left-4, y, left-2, y), fill=EMERALD)
        for index in (112, 113, 114, 115, 116, 117):
            x, y, end, lower = rows[index]
            plate((x, y-1, end, lower+1), "#fff9e9", "#f6ebd3", "#ead9b7")
            rectangle((x, lower+2, end, lower+2), fill=BRASS)
        rectangle((103, 4, 428, 4), fill=EMERALD)

    if name in {"GELDFIN", "GELDBIL"}:
        first, middle, last = rows[51][1], rows[52][3], rows[81]
        divide = (middle + last[1]) // 2
        rectangle((8, first-4, 232, last[3]+4), fill=PAPER, outline=RULE)
        rectangle((9, first+16, 231, first+16), fill="#efe5d3")
        plate((9, divide+1, 83, last[3]+3), "#edf1dd", "#e3e9d2", "#dbe3cc")
        rectangle((9, divide, 231, divide), fill=BRASS)
        rectangle((9, divide+1, 10, last[3]+3), fill=EMERALD)
    return image


def finance_menu_bitmap(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    pressed = name == "GELDMEPR"
    image = finance_panel(size, name, scale)
    symbols = ("coins", "ledger", "growth", "bars", "guests", "appeal")
    for symbol, (left, top, right, bottom) in zip(symbols, TABS, strict=True):
        tab = finance_icon(symbol, (right - left + 1, bottom - top + 1), pressed, scale)
        if pressed:
            ImageDraw.Draw(tab).rectangle(scaled_bounds((4, 27, 27, 28), scale), fill=EMERALD)
        x, y = (left - TABS[0][0], 0) if pressed else (left, top)
        image.paste(tab, (x * scale, y * scale))
    if not pressed:
        image.paste(finance_panel((96, 32), "CLOSE", scale), (CLOSE[0] * scale, CLOSE[1] * scale))
        draw = ImageDraw.Draw(image)
        for y, color in ((2, "#fff1d2"), (39, BRASS), (40, "#66523b"), (41, "#f7ebd3")):
            draw.rectangle(scaled_bounds((0, y, size[0]-1, y), scale), fill=color)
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
