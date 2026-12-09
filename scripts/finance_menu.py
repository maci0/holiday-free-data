"""Shared finance window geometry and button artwork."""

from PIL import Image, ImageDraw
from control_art import DEEP, HIGHLIGHT, INK, PAPER, control

TABS = [(124 + i * 36, 5, 155 + i * 36, 36) for i in range(6)]
CLOSE = (346, 5, 441, 36)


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
    ledger_top = [35 + 17 * i + (12 if i >= 4 else 0) for i in range(13)]
    totals_top = [268, 287, 306]

    def cells(left: int, right: int, tops: list[int]) -> list[tuple[int, int, int, int]]:
        return [(left, top, right, top + 15) for top in tops]

    return [
        *frame, *controls, (148, 12, 292, 27), (296, 12, 441, 27),
        (12, 17, 141, 32), *cells(12, 141, ledger_top[:4]), (12, 102, 141, 117),
        *cells(12, 141, ledger_top[4:]), *cells(12, 82, totals_top[:2]),
        *cells(256, 292, ledger_top), *cells(405, 440, ledger_top), *cells(186, 224, totals_top),
        *cells(148, 251, ledger_top), *cells(296, 400, ledger_top), *cells(84, 182, totals_top),
        (57, 24, 428, 283), (133, 5, 358, 20), (6, 24, 51, 39), (6, 146, 51, 161),
        (6, 270, 51, 285), (57, 301, 205, 316), (280, 301, 428, 316),
    ]


def finance_table() -> list[str]:
    return ["Finance window bounds", *[" ".join(map(str, rect)) for rect in finance_rectangles()]]


def finance_menu_bitmap(size: tuple[int, int], name: str) -> Image.Image:
    pressed = name == "GELDMEPR"
    image = Image.new("RGB", size, INK) if pressed else control(size, name)
    for i, (left, top, right, bottom) in enumerate(TABS):
        tab = control((right - left + 1, bottom - top + 1), "BUTTPR" if pressed else "BUTT")
        pen = ImageDraw.Draw(tab)
        color = PAPER if pressed else DEEP
        if i < 2:
            for y in (9, 14, 19, 24):
                pen.line((8, y, 23, y), fill=color, width=2)
        else:
            pen.line((7, 8, 7, 24, 24, 24), fill=color)
            heights = (10 + i, 19 - i, 7 + i, 11 - i)
            pen.line([(9 + j * 4, y) for j, y in enumerate(heights)], fill=color, width=2)
        image.paste(tab, (left - TABS[0][0], 0) if pressed else (left, top))
    if not pressed:
        image.paste(control((96, 32), "BUTT"), CLOSE[:2])
        ImageDraw.Draw(image).line((0, 41, 447, 41), fill=HIGHLIGHT)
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
