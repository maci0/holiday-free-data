"""Shared finance window geometry and button artwork."""

from PIL import Image, ImageDraw
from control_art import PAPER_WHITE as PAPER, STRIPE, TABLE_RULE, bevel, coast_print, scaled_bounds, surface
from main_toolbar import gradient, icon_tile, native_icon, title_bar

TABS = [(124 + i * 36, 5, 155 + i * 36, 36) for i in range(6)]
CLOSE = (346, 5, 441, 36)
RULE = "#84745d"
BRASS = "#a37a42"
EMERALD = "#36665a"
TOTAL = "#f8eac8"
FINANCE_SCALE = 8
# Corners of the two pages that hold no text, button or balance.
PRINTS = {
    "GELDFIN": ((4, 172, 232, 259), "still-lagoon.webp", (.5, .3)),
    "GELDBIL": ((236, 263, 443, 322), "lagoon-landing.webp", (.5, .42)),
}
FINANCE_PANELS = {
    "GELDFIN", "GELDBIL", "GELDSTAT", "GELDUEB", "GELDB1PR", "GELDB2PR",
    "GELDB3PR", "GELDB7PR", "GELDB5", "GELDB5PR",
}
FINANCE_ART = FINANCE_PANELS | {"GELDMENU", "GELDMEPR"}


def finance_icon(symbol: str, size: tuple[int, int], pressed: bool, scale: int) -> Image.Image:
    if scale == 1:
        return native_icon(symbol, size, pressed)
    return icon_tile(symbol, size, pressed, scale)


def finance_rectangles(currency_first: bool = False) -> list[tuple[int, int, int, int]]:
    """The English edition writes the pound sign before the amount."""
    frame = [
        (0, 0, 447, 386), (0, 0, 447, 15), (0, 16, 447, 344), (0, 345, 447, 386),
        (0, 0, 447, 15), (0, 0, 15, 15), (16, 0, 447, 15), (18, 2, 441, 15),
        (0, 0, 447, 41), *TABS, CLOSE, (352, 14, 435, 29), (0, 0, 447, 328),
    ]
    controls = [
        (241, 89, 264, 109), (391, 89, 414, 109), (241, 33, 264, 53), (391, 33, 414, 53),
        (248, 151, 335, 172), (283, 197, 370, 218), (283, 224, 370, 245),
        (268, 37, 386, 53), (268, 59, 369, 75), (268, 93, 386, 109),
        (10, 37, 232, 53), (20, 59, 232, 75), (10, 93, 232, 109), (10, 124, 222, 141),
        (286, 202, 367, 217), (286, 229, 367, 244),
    ]
    # Capitals start two rows into a cell. A cell starts one row below its band, which centers them.
    ledger_top = [36 + 16 * i + (16 if i >= 4 else 0) for i in range(13)]
    totals_top = [267, 286, 306]

    def cells(left: int, right: int, tops: list[int]) -> list[tuple[int, int, int, int]]:
        return [(left, top, right, top + 15) for top in tops]

    # Currency and amount columns for last year, this year and the totals.
    currency, amounts = ((273, 294), (422, 443), (211, 232)), ((148, 268), (298, 417), (84, 207))
    if currency_first:
        currency, amounts = ((150, 180), (300, 330), (88, 110)), ((184, 289), (334, 438), (114, 227))
    columns = [cell for sides in (currency, amounts)
               for side, tops in zip(sides, (ledger_top, ledger_top, totals_top), strict=True) for cell in cells(*side, tops)]
    return [
        *frame, *controls, (150, 15, 290, 30), (300, 15, 438, 30),
        (10, 15, 141, 30), *cells(20, 141, ledger_top[:4]), (10, 100, 141, 115),
        *cells(20, 141, ledger_top[4:8]), *cells(10, 141, ledger_top[8:]), *cells(10, 82, totals_top[:2]),
        *columns,
        # The widest axis label, "-100.000.000 DM", needs 96 pixels.
        (120, 30, 432, 283), (119, 4, 433, 19), (8, 28, 105, 43), (8, 150, 105, 165),
        (8, 272, 105, 287), (119, 301, 259, 316), (293, 301, 433, 316),
    ]


def finance_table(currency_first: bool = False) -> list[str]:
    return ["Finance window bounds", *[" ".join(map(str, rect)) for rect in finance_rectangles(currency_first)]]


def finance_panel(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    pressed = name.endswith("PR")
    if name == "GELDUEB":
        return title_bar(size, scale, 229)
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
        # GELDMENU.PAS places the insurance rows at y 124 and 145. The other two panels follow their
        # spacing: five pixels around the controls, three between panels.
        for top, bottom in ((28, 80), (84, 114), (118, 168)):
            rectangle((4, top, 443, bottom), fill=PAPER, outline=RULE)
        for top, bottom in ((34, 52), (56, 74), (90, 108), (144, 162)):
            plate((267, top, 387, bottom), "#ece5d2", "#fffaf0", PAPER)
            rectangle((267, top, 387, bottom), outline=RULE)
        for index in (18, 19, 20, 21, 23, 24):
            left, top, right, bottom = rows[index]
            if index <= 21:
                icon = finance_icon("plus" if index in (19, 21) else "minus",
                                    (right-left+1, bottom-top+1), False, scale)
                image.paste(icon, (left*scale, top*scale))
            else:
                bevel(image, (left, top, right, bottom), False, scale)
    elif name == "GELDBIL":
        last = rows[94][3] - 1
        rectangle((4, 7, 443, last+1), fill=PAPER, outline=RULE)
        plate((5, 8, 442, 33), "#fcf5e4", "#efdfbc", "#e4cea2")
        plate((295, 8, 442, 33), "#f1f4df", "#dfebd3", "#ccddc4")
        for _, top, _, bottom in rows[37:41:2] + rows[42:50:2]:
            rectangle((5, top-1, 442, bottom-1), fill=STRIPE)
        expense_top, expense_bottom = rows[41][1]-1, rows[41][3]-1
        plate((5, expense_top, 442, expense_bottom), "#f8efdb", "#f2e6c9", "#e9d9b6")
        total_top = rows[94][1] - 1
        rectangle((5, total_top, 442, last), fill=TOTAL)
        for x in (144, 294):
            rectangle((x, 8, x, last), fill=TABLE_RULE)
        for y in (34, expense_top-1, total_top-1):
            rectangle((5, y, 442, y), fill=BRASS)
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
            x, end = x-3, end+3
            plate((x, y-2, end, lower-1), "#fff9e9", "#f6ebd3", "#ead9b7")
            rectangle((x, lower, end, lower), fill=BRASS)

    if name in {"GELDFIN", "GELDBIL"}:
        # Three rows of 19 pixels, the last one below a rule.
        top = rows[51][1] - 3
        divide = top + 38
        rectangle((4, top-1, 232, divide+20), fill=PAPER, outline=RULE)
        rectangle((5, top+19, 231, divide-1), fill=STRIPE)
        rectangle((5, divide+1, 231, divide+19), fill=TOTAL)
        rectangle((5, divide, 231, divide), fill=BRASS)
        box, painting, centering = PRINTS[name]
        coast_print(image, box, painting, centering, scale)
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
