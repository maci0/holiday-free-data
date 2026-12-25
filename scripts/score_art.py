"""Draw a sleeve for each of the ten scores in soundtrack.py.

Set side by side in playing order, the sleeves share one horizon and one coastline, and the last joins the first.
Each hides the title motto as five objects, spaced by its rhythm and raised by its pitches.
Drawing needs rsvg-convert and the URW Gothic font.
"""

import argparse
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from itertools import pairwise
import math
from pathlib import Path
import random
import subprocess

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
Point = tuple[float, float]
# The drawing is a thousand units square. The horizon sits at the same height on every sleeve.
SIDE, HORIZON = 1000, 480
# Sixteenth steps and semitones above the lowest note of sol, mi, re, ti, do.
MOTTO = ((0, 0), (3, 9), (6, 7), (8, 4), (10, 5))


def n(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def poly(points: Sequence[Point], fill: str, extra: str = "") -> str:
    return f'<polygon points="{" ".join(f"{n(x)},{n(y)}" for x, y in points)}" fill="{fill}" {extra}/>'


def rect(x: float, y: float, w: float, h: float, fill: str, r: float = 0, extra: str = "") -> str:
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}" fill="{fill}" {extra}/>'


def disc(x: float, y: float, r: float, fill: str, extra: str = "") -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}" {extra}/>'


def oval(x: float, y: float, rx: float, ry: float, fill: str, extra: str = "") -> str:
    return f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="{n(rx)}" ry="{n(ry)}" fill="{fill}" {extra}/>'


def ring(x: float, y: float, r: float, width: float, color: str, extra: str = "") -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="none" stroke="{color}" stroke-width="{n(width)}" {extra}/>'


def path(data: str, fill: str = "none", stroke: str = "none", width: float = 0, extra: str = "") -> str:
    return (
        f'<path d="{data}" fill="{fill}" stroke="{stroke}" stroke-width="{n(width)}" stroke-linecap="round" '
        f'stroke-linejoin="round" {extra}/>'
    )


def smooth(points: Sequence[Point], closed: bool = False) -> str:
    """Return path data for a curve through all points."""
    count = len(points)

    def at(index: int) -> Point:
        return points[index % count] if closed else points[max(0, min(count - 1, index))]

    data = f"M{n(points[0][0])},{n(points[0][1])}"
    for index in range(count if closed else count - 1):
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = (at(index + offset) for offset in (-1, 0, 1, 2))
        data += f"C{n(bx + (cx - ax) / 6)},{n(by + (cy - ay) / 6)} {n(cx - (dx - bx) / 6)},{n(cy - (dy - by) / 6)} {n(cx)},{n(cy)}"
    return data + ("Z" if closed else "")


def group(items: Sequence[str], transform: str = "", extra: str = "") -> str:
    return f'<g transform="{transform}" {extra}>{"".join(items)}</g>'


def motto(x: float, y: float, width: float, height: float) -> list[Point]:
    """Place the five notes in a box whose lower left corner is the first one."""
    return [(x + step / 10 * width, y - rise / 9 * height) for step, rise in MOTTO]


def scatter(rng: random.Random, count: int, bottom: float, crowd: float = 1.0) -> list[Point]:
    """Strew points over the sky and keep them off the lettering. A higher `crowd` packs them toward the top."""
    points = [(rng.uniform(0, SIDE), rng.random() ** crowd * bottom) for _ in range(count)]
    return [(x, y) for x, y in points if x > 500 or not 36 < y < 122]


def coast(sleeve: int, color: str, scale: float = 1.0, shift: float = 0.0) -> str:
    """Draw this sleeve's thousand units of an outline that closes after ten sleeves."""
    turn = math.tau / 10
    points = []
    for index in range(126):
        x = index * 8
        place = (sleeve + x / SIDE) * turn + shift
        rise = (
            30 * math.sin(3 * place + 1.0)
            + 24 * math.sin(7 * place + 0.4)
            + 13 * math.sin(17 * place + 2)
            + 7 * math.sin(41 * place)
            + 4 * math.sin(97 * place + 1)
            + 8
        )
        points.append((x, HORIZON - max(0, rise) * scale))
    return poly([(0, HORIZON + 1), *points, (SIDE, HORIZON + 1)], color)


def lens(x: float, y: float, half: float, thick: float, color: str, extra: str = "") -> str:
    return path(
        f"M{n(x - half)},{n(y)}Q{n(x)},{n(y - thick)} {n(x + half)},{n(y)}Q{n(x)},{n(y + thick)} {n(x - half)},{n(y)}Z", color, extra=extra
    )


def ripples(
    rng: random.Random,
    color: str,
    count: int,
    box: tuple[float, float, float, float],
    size: float = 1.0,
    center: float | None = None,
    spread: float = 0.0,
) -> list[str]:
    """Cut water marks that lengthen toward the viewer. With a center they gather into a reflection."""
    left, top, right, bottom = box
    marks = []
    for index in range(count):
        depth = ((index + rng.random()) / count) ** 1.5
        y = top + (bottom - top) * depth
        x = rng.uniform(left, right) if center is None else rng.gauss(center, spread * (0.45 + depth))
        half = (7 + 62 * depth) * size * rng.uniform(0.5, 1.4)
        marks.append(lens(x, y, half, (1.4 + 6.5 * depth) * size, color))
    return marks


def rays(x: float, y: float, count: int, color: str, turn: float = 0.0, reach: float = 1600) -> list[str]:
    """Fan out wedges as wide as the gaps between them."""
    wedge = math.pi / count
    return [
        poly(
            [(x, y), *((x + reach * math.cos(a), y + reach * math.sin(a)) for a in (turn + 2 * wedge * i, turn + 2 * wedge * i + wedge))],
            color,
        )
        for i in range(count)
    ]


def gull(x: float, y: float, span: float, color: str, tilt: float = 0, back: str = "") -> str:
    body = "M-50,-8C-36,-30 -16,-26 -3,-4C-1,-8 3,-8 6,-4C16,-28 36,-34 52,-14C36,-22 20,-14 9,8C5,14 -3,14 -6,8C-16,-12 -34,-18 -50,-8Z"
    marks = [path(body, back, extra='transform="translate(3 6)"')] if back else []
    return group([*marks, path(body, color)], f"translate({n(x)} {n(y)}) rotate({n(tilt)}) scale({n(span / 100)})")


def palm(rng: random.Random, x: float, y: float, height: float, lean: float, crown: float, trunk: str, leaf: str, light: str = "") -> str:
    """Plant a palm that leans `lean` units and spreads its crown `crown` units."""
    top = (x + lean, y - height)
    bend = (x + lean * 0.25, y - height * 0.55)
    thick = height * 0.028
    items = [
        path(
            f"M{n(x - thick)},{n(y)}Q{n(bend[0] - thick)},{n(bend[1])} {n(top[0] - thick * 0.5)},{n(top[1])}"
            f"L{n(top[0] + thick * 0.5)},{n(top[1])}Q{n(bend[0] + thick)},{n(bend[1])} {n(x + thick * 1.3)},{n(y)}Z",
            trunk,
        )
    ]
    for index in range(9):
        angle = -math.pi * (index + 0.5) / 9 + rng.uniform(-0.09, 0.09)
        reach = crown * rng.uniform(0.88, 1.1)
        tip = (top[0] + reach * math.cos(angle), top[1] + reach * math.sin(angle) * 0.55 + reach * 0.42 * abs(math.cos(angle)))
        arch = (top[0] + reach * 0.55 * math.cos(angle), top[1] + reach * 0.75 * math.sin(angle) - reach * 0.08)
        color = light if light and index % 3 == 1 else leaf
        spine = [
            (
                (1 - t) ** 2 * top[0] + 2 * t * (1 - t) * arch[0] + t * t * tip[0],
                (1 - t) ** 2 * top[1] + 2 * t * (1 - t) * arch[1] + t * t * tip[1],
            )
            for t in (i / 15 for i in range(16))
        ]
        for step in range(1, 15):
            (px, py), (qx, qy) = spine[step], spine[step + 1]
            along = math.atan2(qy - py, qx - px)
            blade = reach * 0.2 * math.sin(math.pi * (step + 1.5) / 17)
            for side in (-1, 1):
                end = along + side * 0.95
                items.append(
                    poly(
                        [
                            (px - 1.6 * math.cos(along), py - 1.6 * math.sin(along)),
                            (qx, qy),
                            (px + blade * math.cos(end), py + blade * math.sin(end) + blade * 0.18),
                        ],
                        color,
                    )
                )
    return group(items)


def puff(rng: random.Random, points: Sequence[tuple[float, float, float]], light: str, shade: str) -> list[str]:
    """Pile up steam. Every ball is drawn in shade first and in light a little higher."""
    balls = [(x + rng.uniform(-r, r) * 0.5, y + rng.uniform(-r, r) * 0.4, r * rng.uniform(0.6, 1)) for x, y, r in points for _ in range(4)]
    return [disc(x + r * 0.1, y + r * 0.16, r, shade) for x, y, r in balls] + [disc(x, y, r * 0.93, light) for x, y, r in balls]


def foam(rng: random.Random, points: Sequence[tuple[float, float, float]], light: str, shade: str) -> list[str]:
    """Heap flat froth along a waterline."""
    balls = [
        (x + rng.uniform(-r, r) * 0.8, y + rng.uniform(-r, r) * 0.16, r * rng.uniform(0.55, 1)) for x, y, r in points for _ in range(3)
    ]
    return [oval(x + r * 0.2, y + r * 0.3, r * 1.25, r * 0.5, shade) for x, y, r in balls] + [
        oval(x, y, r * 1.15, r * 0.44, light) for x, y, r in balls
    ]


def person(x: float, y: float, height: float, color: str, arms: str = "down", stride: float = 0.1) -> str:
    """Stand a small paper-cut figure on `y`."""
    raised = {
        "up": ((-0.26, -0.98), (0.26, -0.98)),
        "wave": ((-0.17, -0.42), (0.27, -1.0)),
        "down": ((-0.16, -0.42), (0.16, -0.42)),
        "hold": ((0.24, -0.62), (0.26, -0.66)),
    }[arms]
    limb = f'stroke="{color}" stroke-linecap="round" fill="none"'
    items = [
        disc(0, -0.9, 0.085, color),
        rect(-0.034, -0.86, 0.068, 0.14, color),
        path("M-.11,-.76Q0,-.83 .11,-.76L.13,-.4Q0,-.34 -.13,-.4Z", color),
        f'<path d="M-.05,-.42L{n(-stride)},0M.05,-.42L{n(stride)},0" stroke-width=".085" {limb}/>',
    ]
    items += [f'<path d="M{side},-.73L{n(hx)},{n(hy)}" stroke-width=".062" {limb}/>' for side, (hx, hy) in zip((-0.1, 0.1), raised)]
    return group(items, f"translate({n(x)} {n(y)}) scale({n(height)})")


def cast_off() -> list[str]:
    """The ferry leaves at sunrise with a rope still in the air."""
    rng = random.Random("Cast Off")
    coral, apricot, cream, red = "#ef5d4a", "#f8935e", "#ffe8c2", "#d3292b"
    sea, deep, navy, mint = "#12808a", "#0c5a72", "#132447", "#7fd0c0"
    art = [
        rect(0, 0, SIDE, SIDE, coral),
        *rays(660, HORIZON, 22, apricot, 0.04),
        disc(660, HORIZON, 236, "#fbb479"),
        disc(660, HORIZON, 196, cream),
        coast(0, "#c2434f", 1.25, 0.1),
        coast(0, "#8e2f50"),
        rect(0, HORIZON, SIDE, SIDE - HORIZON, sea),
    ]
    art += ripples(rng, deep, 90, (0, HORIZON + 6, SIDE, SIDE))
    art += ripples(rng, cream, 60, (0, HORIZON + 4, SIDE, 900), 0.9, 660, 95)
    art += ripples(rng, mint, 34, (0, HORIZON + 60, SIDE, SIDE), 0.8)
    # Steam from the horn streams back over the island.
    trail = [(352 - 46 * i, 178 - 14 * i + 12 * math.sin(i * 1.3), 26 + 9.5 * i) for i in range(9)]
    art += puff(rng, trail, cream, "#f3b089")
    # Funnel, decks and hull.
    art += [
        poly([(336, 330), (352, 200), (430, 200), (430, 330)], red),
        poly([(345, 262), (349, 228), (430, 228), (430, 262)], cream),
        poly([(350, 214), (352, 196), (430, 196), (430, 214)], navy),
        poly([(398, 330), (404, 200), (430, 200), (430, 330)], "#a81d2d"),
        path("M610,300L618,120M618,150L790,330M618,150L560,300", stroke=navy, width=4),
    ]
    for index, color in enumerate((red, cream, navy, "#f4a321", red, cream, navy, "#f4a321")):
        x, y = 630 + 19 * index, 162 + 20 * index
        art.append(poly([(x, y), (x + 17, y + 18), (x + 1, y + 34)], color))
    decks = ((250, 420, 520, 62, 19), (276, 362, 448, 60, 16), (520, 304, 160, 60, 5))
    for x, y, w, h, count in decks:
        art += [rect(x, y, w, h, "#fff7e6"), rect(x - 10, y - 5, w + 26, 9, navy, 4), rect(x, y + h - 14, w, 14, "#eac9a8")]
        art += [
            rect(x + 16 + (w - 32) * i / count, y + 15, (w - 32) / count - 9, 22, navy if (i * 7 + y) % 5 else "#f7b23c", 5)
            for i in range(count)
        ]
    art += [path("M690,362Q730,362 740,420L690,420Z", "#eac9a8")]
    for x in (300, 392, 484):
        art += [
            path(f"M{x},402h66q-4,24 -20,24h-26q-16,0 -20,-24Z", "#f07b2e"),
            path(f"M{x + 8},402v-16M{x + 58},402v-16", stroke=navy, width=4),
        ]
    art += [
        path("M150,470L842,470Q900,462 938,436Q924,560 868,664L214,664Q168,600 150,470Z", navy),
        path("M150,470L842,470Q900,462 938,436L934,462Q890,492 842,496L153,496Z", cream),
        path("M196,628L888,626L868,664L214,664Z", red),
    ]
    art += [disc(230 + 42 * i, 544, 9.5, "#f7b23c" if i % 4 else cream) for i in range(15)]
    art += [rect(800, 506, 34, 26, cream, 9), rect(806, 512, 22, 14, "#0b1830", 6)]
    wash = [(150 + 37 * i, 674 + 5 * math.sin(i * 1.9), 27 + (15 if i < 3 else 0) + max(0, i - 15) * 4.5) for i in range(20)]
    art += foam(rng, [*wash, (904, 650, 40), (934, 664, 34), (968, 678, 26), (92, 684, 34), (30, 692, 26)], cream, mint)
    art += ripples(rng, cream, 16, (380, 716, 960, 800), 0.8)
    # The quay, the bollard and the line that has just let go.
    art += [poly([(0, 846), (330, 878), (404, SIDE), (0, SIDE)], navy), poly([(0, 846), (330, 878), (338, 892), (0, 862)], "#f0a56c")]
    art += [path(f"M{40 + 70 * i},{868 + 6 * i}l{14 + 6 * i},132", stroke="#22406b", width=4) for i in range(5)]
    rope = smooth(
        [
            (168, 850),
            (238, 800),
            (300, 812),
            (322, 868),
            (276, 884),
            (262, 830),
            (352, 752),
            (470, 768),
            (560, 838),
            (668, 836),
            (742, 768),
            (792, 640),
            (812, 520),
        ]
    )
    art += [
        path(rope, stroke="#0b1c38", width=21, extra='transform="translate(5 9)" opacity=".45"'),
        path(rope, stroke=cream, width=17),
        path(rope, stroke="#d98b52", width=17, extra='stroke-dasharray="3 13" style="stroke-linecap:butt"'),
    ]
    art += [
        oval(168, 884, 62, 18, "#0b1830"),
        path("M130,880L138,800Q168,786 198,800L206,880Q168,896 130,880Z", red),
        oval(168, 800, 48, 17, "#f2594b"),
        path("M142,850q28,14 54,-2M140,866q30,14 60,-2", stroke=cream, width=13),
    ]
    art += [gull(x, y, 104 - 7 * i, "#fff7e6", (-14, 8, 4, -8, 6)[i], "#a63a4c") for i, (x, y) in enumerate(motto(500, 238, 430, 176))]
    return art


def tiled_steps(
    rng: random.Random,
    inks: Sequence[str],
    top: float,
    count: int,
    left: Callable[[float], float],
    right: Callable[[float], float],
    tread: str,
) -> list[str]:
    """Draw a flight of steps with painted risers that widens toward the viewer."""
    art = []
    edges = [top + (SIDE + 30 - top) * (i / count) ** 1.55 for i in range(count + 1)]
    for index, (y, below) in enumerate(pairwise(edges)):
        riser = y + (below - y) * 0.42
        art += [
            poly([(left(y), y), (right(y), y), (right(below), below), (left(below), below)], tread),
            poly([(left(y), y), (right(y), y), (right(riser), riser), (left(riser), riser)], inks[index % len(inks)]),
        ]
        size = (riser - y) * 1.0
        if size < 5:
            continue
        x, flip = left(riser) + size * 0.5, 0
        while x < right(riser) - size * 0.3:
            middle, ink = (y + riser) / 2, inks[(index + 2 + flip % 2) % len(inks)]
            art.append(
                poly([(x - size * 0.4, middle), (x, middle - size * 0.42), (x + size * 0.4, middle), (x, middle + size * 0.42)], ink)
                if (index + flip) % 2
                else disc(x, middle, size * 0.3, ink)
            )
            art.append(disc(x, middle, size * 0.13, tread))
            x, flip = x + size * 1.04, flip + 1
        art.append(rect(left(riser), riser - 1, right(riser) - left(riser), max(2, size * 0.1), "#7d2a3a", 0, 'opacity=".5"'))
    return art


def house(
    x: float, y: float, w: float, h: float, wall: str, shade: str, trim: str, dark: str, awning: str, rows: int, columns: int, lit: int
) -> list[str]:
    """Build a flat front with shutters, a cornice, a door and a striped awning."""
    art = [
        rect(x, y, w, h, wall),
        rect(x + (w * 0.86 if lit > 0 else 0), y, w * 0.14, h, shade),
        rect(x - w * 0.04, y - w * 0.05, w * 1.08, w * 0.09, trim),
        rect(x - w * 0.02, y + w * 0.05, w * 1.04, w * 0.025, shade),
    ]
    street = y + h - w * 1.12
    cell, level = w / columns, (street - y - w * 0.16) / rows
    for row in range(rows):
        for column in range(columns):
            cx, top = x + cell * (column + 0.5), y + w * 0.16 + level * row + level * 0.14
            ww, wh = cell * 0.34, min(level * 0.66, cell * 0.82)
            arch = f"M{n(cx - ww / 2)},{n(top + wh)}V{n(top + ww / 2)}A{n(ww / 2)},{n(ww / 2)} 0 0 1 {n(cx + ww / 2)},{n(top + ww / 2)}V{n(top + wh)}Z"
            art += [path(arch, dark, trim, w * 0.022)]
            art += [
                rect(cx + side * ww * 0.5 + (0 if side > 0 else -ww * 0.5), top + ww * 0.2, ww * 0.5, wh - ww * 0.2, awning)
                for side in (-1, 1)
            ]
            art += [
                rect(cx + side * ww * 0.5 + (0 if side > 0 else -ww * 0.5), top + ww * 0.2 + wh * 0.12 * i, ww * 0.5, wh * 0.035, shade)
                for side in (-1, 1)
                for i in range(1, 7)
            ]
            if (row + column) % 2 == 0:
                art += [
                    rect(cx - ww * 1.15, top + wh * 0.98, ww * 2.3, wh * 0.09, trim),
                    *(rect(cx - ww * 1.1 + ww * 0.3 * i, top + wh * 0.7, ww * 0.07, wh * 0.3, trim) for i in range(8)),
                ]
    door = w * 0.34
    art += [
        path(
            f"M{n(x + w * 0.5 - door / 2)},{n(y + h)}V{n(street + w * 0.5)}A{n(door / 2)},{n(door / 2)} 0 0 1 {n(x + w * 0.5 + door / 2)},{n(street + w * 0.5)}"
            f"V{n(y + h)}Z",
            dark,
        )
    ]
    stripes = 9
    for index in range(stripes):
        a, b = x - w * 0.02 + w * 1.04 * index / stripes, x - w * 0.02 + w * 1.04 * (index + 1) / stripes
        flare = [
            (a, street + w * 0.08),
            (b, street + w * 0.08),
            (b + (b - x - w / 2) * 0.1, street + w * 0.34),
            (a + (a - x - w / 2) * 0.1, street + w * 0.34),
        ]
        color = awning if index % 2 else trim
        art += [poly(flare, color), disc((flare[2][0] + flare[3][0]) / 2, street + w * 0.34, (flare[2][0] - flare[3][0]) / 2, color)]
    return art


def orange(x: float, y: float, r: float) -> list[str]:
    leaf = path(
        f"M{n(x)},{n(y - r)}q{n(r * 0.2)},{n(-r * 0.9)} {n(r * 1.15)},{n(-r * 0.75)}q{n(-r * 0.1)},{n(r * 0.75)} {n(-r * 1.15)},{n(r * 0.75)}Z",
        "#2c7a4b",
    )
    return [
        disc(x, y, r, "#d9541e"),
        disc(x - r * 0.07, y - r * 0.08, r * 0.9, "#f78a1d"),
        disc(x - r * 0.32, y - r * 0.36, r * 0.24, "#ffd27a"),
        leaf,
    ]


def market_steps() -> list[str]:
    """Noon. Somebody has dropped five oranges at the top of the stairs."""
    rng = random.Random("Market Steps")
    sky, haze, cream, ochre, clay, pink, green, dark, sea = (
        "#38b3ad",
        "#8fd8c4",
        "#fff0d2",
        "#f3a62f",
        "#d6502d",
        "#f08b8f",
        "#2c7a4b",
        "#4a1b30",
        "#1d6f94",
    )
    art = [
        rect(0, 0, SIDE, SIDE, sky),
        *rays(500, 96, 18, "#57c3b6", 0.1),
        disc(500, 96, 104, "#ffd45e"),
        disc(500, 96, 78, cream),
        coast(1, haze, 1.3, 0.1),
        coast(1, "#5bb3a4"),
        rect(0, HORIZON, SIDE, 140, sea),
    ]
    art += ripples(rng, "#4fb0c4", 46, (330, HORIZON + 5, 680, 590), 0.55)
    art += [
        poly([(566, 512), (566, 430), (612, 505)], cream),
        poly([(560, 508), (560, 446), (530, 505)], ochre),
        path("M524,512h92q-8,17 -22,17h-50q-14,0 -20,-17Z", dark),
    ]

    def left(y: float) -> float:
        return 350 - (y - 560) * 1.3

    def right(y: float) -> float:
        return 650 + (y - 560) * 1.3

    art += tiled_steps(rng, (clay, "#1f7fa3", ochre, green, "#b83b5e"), 552, 13, left, right, "#ffe3b0")
    for box in (
        (340, 300, 78, 272, pink, "#d26a78", cream, dark, green, 2, 1, 1),
        (590, 262, 86, 312, ochre, "#cf7f22", cream, dark, "#1f7fa3", 3, 1, -1),
        (222, 196, 132, 484, "#fff0d2", "#e5c196", clay, dark, "#1f7fa3", 3, 2, 1),
        (664, 150, 142, 536, clay, "#a93b26", cream, dark, green, 4, 2, -1),
        (-24, 152, 262, 742, ochre, "#cf7f22", cream, dark, "#b83b5e", 3, 2, 1),
        (790, 20, 236, 884, pink, "#d26a78", cream, dark, "#1f7fa3", 4, 2, -1),
    ):
        art += house(*box)
    # Lanterns and washing cross the street.
    for (ax, ay), (bx, by), drop, inks in (
        ((236, 236), (794, 176), 74, (clay, ochre, cream, green)),
        ((350, 372), (670, 344), 34, (cream, pink, ochre)),
    ):
        line = [(ax + (bx - ax) * t, ay + (by - ay) * t + drop * 4 * t * (1 - t)) for t in (i / 24 for i in range(25))]
        art.append(path(smooth(line), stroke=dark, width=3))
        for index in range(1, 24, 1):
            x, y = line[index]
            size = 17 if drop > 50 else 9
            art.append(poly([(x - size * 0.5, y), (x + size * 0.5, y), (x + size * 0.12, y + size * 1.7)], inks[index % len(inks)]))
    # Crates in the shade of the awnings.
    for x, y, size in ((30, 900, 74), (118, 916, 74), (240, 806, 48), (738, 812, 50)):
        art += [
            disc(
                x + size * (0.2 + 0.2 * i),
                y + size * 0.04 - size * 0.07 * (i % 2),
                size * 0.15,
                (ochre, "#f78a1d", "#e8482e", green)[(i + int(x)) % 4],
            )
            for i in range(5)
        ]
        art += [
            rect(x, y, size * 1.2, size * 0.62, "#8c4a2c"),
            *(rect(x, y + size * (0.07 + 0.19 * i), size * 1.2, size * 0.11, "#c98142") for i in range(3)),
        ]
    places = motto(330, 838, 356, 262)
    hops = [(268, 1010), *places, (742, 640)]
    for (ax, ay), (bx, by) in pairwise(hops):
        art.append(
            path(
                f"M{n(ax)},{n(ay)}Q{n((ax + bx) / 2)},{n(min(ay, by) - 74)} {n(bx)},{n(by)}",
                stroke=dark,
                width=3.4,
                extra='stroke-dasharray="2 11" opacity=".75"',
            )
        )
    for x, y in places:
        art += [oval(x + 10, y + 62, 30, 8, "#7d2a3a", 'opacity=".38"'), *orange(x, y, 31)]
    # The only witness.
    art += [
        group(
            [
                path("M842,1000Q836,930 866,912Q862,884 852,866L874,878Q886,872 898,878L918,866Q910,886 906,910Q936,936 930,1000Z", dark),
                path("M930,986Q988,984 976,930Q972,908 954,918", stroke=dark, width=13),
                disc(876, 893, 3.6, "#ffd45e"),
                disc(896, 893, 3.6, "#ffd45e"),
            ],
            "translate(-196 -6)",
        )
    ]
    return art


def on_the_headland() -> list[str]:
    """Basalt columns stand like the tongues of a kalimba. Three beats against four ring around the sun."""
    rng = random.Random("On the Headland")
    gold, amber, blaze, wine, dark, cream = "#f9b93c", "#f4922f", "#e4572a", "#8f2437", "#2a1024", "#fff0c0"
    x, y = 610, 330
    art = [rect(0, 0, SIDE, SIDE, gold)]
    for index in range(9, 0, -1):
        r = 176 + 74 * index
        turns = 24 if index % 2 else 32
        part = math.tau * r / turns
        art += [
            disc(x, y, r + 37, (amber, "#f7a634")[index % 2], f'opacity="{0.55:.2f}"'),
            ring(
                x,
                y,
                r,
                30 - index * 1.6,
                blaze if index % 2 else "#fbd269",
                f'stroke-dasharray="{n(part * 0.62)} {n(part * 0.38)}" style="stroke-linecap:butt" transform="rotate({index * 7} {x} {y})"',
            ),
        ]
    art += [
        disc(x, y, 196, "#fbd269"),
        disc(x, y, 172, cream),
        coast(2, "#cf4a2d", 1.25, 0.1),
        coast(2, "#a32f33"),
        rect(0, HORIZON, SIDE, SIDE - HORIZON, wine),
    ]
    art += ripples(rng, "#6d1830", 100, (0, HORIZON + 5, SIDE, SIDE))
    art += ripples(rng, gold, 80, (0, HORIZON + 4, SIDE, SIDE), 0.9, x, 80)
    art += ripples(rng, cream, 26, (0, HORIZON + 4, SIDE, 760), 0.7, x, 36)

    def column(cx: float, top: float, width: float, bottom: float, light: str, face: str, side: str, cap: str) -> list[str]:
        half = width / 2
        cracks = [
            path(f"M{n(cx - half + 3)},{n(at)}q{n(half)},{n(9)} {n(width - 6)},0", stroke=side, width=2.2, extra='opacity=".8"')
            for at in (top + 40 + rng.uniform(50, 130) * i for i in range(1, 7))
            if at < bottom - 10
        ]
        return [
            rect(cx - half, top, width, bottom - top, face),
            rect(cx - half, top, width * 0.26, bottom - top, light),
            rect(cx + half * 0.4, top, width * 0.3, bottom - top, side),
            *cracks,
            poly(
                [
                    (cx - half, top),
                    (cx - half * 0.5, top - half * 0.36),
                    (cx + half * 0.5, top - half * 0.36),
                    (cx + half, top),
                    (cx + half * 0.4, top + half * 0.34),
                    (cx - half * 0.48, top + half * 0.34),
                ],
                cap,
            ),
        ]

    # The far rank, then the near one. The five tuned columns catch the light.
    for index in range(13):
        cx = 18 + 46 * index
        art += column(
            cx,
            318 + 17 * index + 26 * math.sin(index * 2.1) + (110 if index > 9 else 0),
            47,
            900,
            "#7d2238",
            "#5c1830",
            "#451126",
            "#a32f33",
        )
    for index in range(16):
        cx = 6 + 50 * index
        art += column(cx, 560 + 9 * index + 30 * math.sin(index * 1.7 + 1), 51, SIDE, "#5c1830", "#401028", dark, "#7d2238")
    for index, (cx, top) in enumerate(motto(120, 598, 400, 292)):
        art += column(cx, top, 58, SIDE, "#ffdc7a", gold, "#dd7a26", cream)
        art += [person(cx, top - 1, 62, dark, ("up", "wave", "up", "wave", "up")[index], 0.13)]
    for index, cx in enumerate((590, 640, 688, 736, 790, 850, 900)):
        art += column(cx, 846 + 15 * index + 14 * (index % 2), 52, SIDE, "#5c1830", "#401028", dark, "#7d2238")
    art += foam(rng, [(560 + 36 * i, 1002 - 34 * math.exp(-(((i - 5) / 3) ** 2)), 50) for i in range(14)], cream, "#e9a04e")
    art += [disc(rng.gauss(730, 110), rng.uniform(900, 975), rng.uniform(2, 7), cream) for _ in range(46)]
    art += [
        gull(gx, gy, size, dark, tilt)
        for gx, gy, size, tilt in ((820, 150, 62, -12), (884, 196, 46, 6), (770, 226, 36, -4), (930, 120, 34, 10))
    ]
    return art


def parasol(
    x: float, y: float, r: float, inks: Sequence[str], trim: str, shade: str, tilt: float = 0, pole: str = "", length: float = 1.5
) -> str:
    """Open a striped beach umbrella seen a little from above."""
    items = [path(f"M0,{n(-r * 0.1)}V{n(r * length)}", stroke=pole, width=r * 0.075)] if pole else []
    count = 10
    rim = [(r * math.cos(math.tau * i / count), r * 0.52 * math.sin(math.tau * i / count)) for i in range(count + 1)]
    crown = (0.0, -r * 0.34)
    for index in range(count):
        (ax, ay), (bx, by) = rim[index], rim[index + 1]
        bulge = (1.12 * (ax + bx) / 2, 1.12 * (ay + by) / 2 + r * 0.03)
        items.append(
            path(
                f"M{n(crown[0])},{n(crown[1])}Q{n(ax * 0.6)},{n(ay * 0.6 - r * 0.24)} {n(ax)},{n(ay)}Q{n(bulge[0])},{n(bulge[1])} {n(bx)},{n(by)}"
                f"Q{n(bx * 0.6)},{n(by * 0.6 - r * 0.24)} {n(crown[0])},{n(crown[1])}Z",
                inks[index % len(inks)],
            )
        )
    lower = "".join(f"L{n(px)},{n(py)}" for px, py in rim[1 : count // 2])
    items += [
        path(
            f"M{n(rim[0][0])},{n(rim[0][1])}{lower}L{n(rim[count // 2][0])},{n(rim[count // 2][1])}Q0,{n(r * 0.3)} {n(rim[0][0])},{n(rim[0][1])}Z",
            shade,
            extra='opacity=".28"',
        ),
        disc(0, crown[1], r * 0.06, trim),
        rect(-r * 0.025, crown[1] - r * 0.16, r * 0.05, r * 0.16, trim),
    ]
    return group(items, f"translate({n(x)} {n(y)}) rotate({n(tilt)})")


def drum(x: float, y: float, r: float, tall: float, body: str, stripe: str, skin: str, dark: str) -> list[str]:
    """Set down a surdo."""
    art = [path(f"M{n(x - r)},{n(y - tall)}V{n(y)}A{n(r)},{n(r * 0.34)} 0 0 0 {n(x + r)},{n(y)}V{n(y - tall)}Z", body)]
    for index in range(7):
        at = -1 + 2 * (index + 0.5) / 7
        art.append(
            path(
                f"M{n(x + r * at)},{n(y - tall + r * 0.33 * math.sqrt(1 - at * at))}V{n(y + r * 0.33 * math.sqrt(1 - at * at))}",
                stroke=stripe,
                width=r * 0.1,
            )
        )
    for lift in (tall - r * 0.06, 0):
        art.append(path(f"M{n(x - r)},{n(y - lift)}A{n(r)},{n(r * 0.34)} 0 0 0 {n(x + r)},{n(y - lift)}", stroke=dark, width=r * 0.13))
    return [
        *art,
        oval(x, y - tall, r * 1.04, r * 0.36, dark),
        oval(x, y - tall, r * 0.93, r * 0.29, skin),
        oval(x - r * 0.1, y - tall + r * 0.02, r * 0.4, r * 0.1, "#fff", 'opacity=".5"'),
    ]


def saturday_on_the_strand() -> list[str]:
    """The samba has a wind of its own. Five parasols are already up."""
    rng = random.Random("Saturday on the Strand")
    yellow, lemon, sea, aqua, sand, shade, magenta, orange_, blue, white, dark, green = (
        "#ffcf33",
        "#ffe27a",
        "#149d9d",
        "#7fdcc8",
        "#f9dca4",
        "#e3ae6e",
        "#e2286c",
        "#f36f21",
        "#234fa8",
        "#fffaf0",
        "#3a1036",
        "#127a54",
    )
    art = [rect(0, 0, SIDE, SIDE, yellow), *rays(500, 1500, 34, lemon, 0.02, 2200)]
    # Streamers cross the sky.
    for color, base, sway, phase, width in (
        (magenta, 372, 44, 0.3, 13),
        (blue, 318, 58, 2.4, 11),
        (green, 398, 34, 4.0, 10),
        (orange_, 280, 66, 5.2, 12),
        (white, 344, 50, 1.2, 9),
    ):
        line = [(x, base + sway * math.sin(x / 118 + phase) + 0.35 * sway * math.sin(x / 47 + phase * 2)) for x in range(-20, 1040, 20)]
        art.append(path(smooth(line), stroke=color, width=width))
    for _ in range(150):
        x, y, size = rng.uniform(0, 1000), rng.uniform(130, 470), rng.uniform(4, 9)
        art.append(
            rect(
                -size / 2,
                -size / 4,
                size,
                size / 2,
                rng.choice((magenta, blue, green, orange_, white)),
                0,
                f'transform="translate({n(x)} {n(y)}) rotate({rng.randrange(180)})"',
            )
        )
    art += [coast(3, "#f0a32f", 1.25, 0.1), coast(3, "#d9772b"), rect(0, HORIZON, SIDE, 200, sea)]
    art += ripples(rng, aqua, 80, (0, HORIZON + 4, SIDE, 610), 0.7) + ripples(rng, "#0d7f86", 50, (0, HORIZON + 6, SIDE, 610), 0.8)
    for x, color in ((172, magenta), (300, white), (690, orange_), (838, white)):
        art += [
            poly([(x, 508), (x, 440), (x + 34, 503)], color),
            poly([(x - 5, 506), (x - 5, 452), (x - 26, 503)], color),
            path(f"M{x - 30},510h62q-6,11 -16,11h-32q-9,0 -14,-11Z", dark),
        ]
    surf = [(x, 604 + 17 * math.sin(x / 62) + 9 * math.sin(x / 23 + 1)) for x in range(-20, 1040, 12)]
    art += [
        path(smooth(surf) + f"L1040,{SIDE}L-20,{SIDE}Z", white),
        path(smooth([(x, y + 22 + 5 * math.sin(x / 31)) for x, y in surf]) + f"L1040,{SIDE}L-20,{SIDE}Z", shade),
        path(smooth([(x, y + 38 + 7 * math.sin(x / 41 + 2)) for x, y in surf]) + f"L1040,{SIDE}L-20,{SIDE}Z", sand),
    ]
    pairs = ((magenta, white), (blue, white), (orange_, "#ffe27a"), (green, white), (white, orange_), (blue, "#ffe27a"), (magenta, orange_))
    # Dancers between the rows of parasols.
    crowd: list[tuple[float, str]] = []
    for row in range(7):
        y = 676 + 13 * row + 6.2 * row * row
        r = 23 + 7.5 * row
        gap = r * 3.0
        x, turn = -r + (row % 2) * gap * 0.5, 0
        while x < SIDE + r:
            px, py = x + rng.uniform(-0.2, 0.2) * r, y + rng.uniform(-0.12, 0.12) * r
            crowd.append((py + r * 1.02, oval(px + r * 0.6, py + r * 1.05, r * 1.02, r * 0.3, shade)))
            crowd.append((py + r * 1.04, parasol(px, py, r, pairs[(turn * 3 + row * 2) % 7], dark, dark, rng.uniform(-9, 9), white, 1.05)))
            at = px + gap * 0.5
            crowd.append(
                (
                    py + r * 1.3,
                    person(
                        at,
                        py + r * 1.3,
                        r * 1.55,
                        dark if (turn + row) % 3 else blue,
                        ("up", "wave", "up", "down")[(turn * 5 + row) % 4],
                        0.19,
                    ),
                )
            )
            x, turn = x + gap, turn + 1
    art += [item for _, item in sorted(crowd)]
    for index, (x, y) in enumerate(motto(286, 396, 560, 262)):
        art.append(
            parasol(
                x,
                y,
                70,
                ((magenta, white), (blue, white), (orange_, white), (green, white), (magenta, "#ffe27a"))[index],
                dark,
                dark,
                (-34, 22, -14, 30, 12)[index],
                dark,
                1.25,
            )
        )
    art += drum(882, 958, 92, 118, white, magenta, "#ffeccb", dark) + drum(742, 990, 62, 84, blue, white, "#ffeccb", dark)
    for (ax, ay), (bx, by) in (((842, 800), (946, 838)), ((932, 760), (884, 842))):
        art += [path(f"M{ax},{ay}L{bx},{by}", stroke="#a65a2a", width=9), disc(bx, by, 12, white)]
    art += [palm(rng, 26, 1010, 742, 40, 190, dark, "#127a54", "#1fa06d")]
    return art


def glasswater() -> list[str]:
    """Below the one small boat somebody enormous is singing along."""
    rng = random.Random("Glasswater")
    night, dusk, moon, aqua, pale, dark, coral = "#101a44", "#1d2f6b", "#fff1c4", "#5fd3c4", "#d5fff0", "#071433", "#ff7d5c"
    art = [rect(0, 0, SIDE, SIDE, night)]
    for index in range(6):
        art.append(ring(716, 176, 118 + 62 * index, 44, dusk, f'opacity="{n(0.75 - 0.12 * index)}"'))
    art += [disc(716, 176, 84, moon), disc(744, 160, 13, "#efd99a"), disc(690, 204, 20, "#efd99a"), disc(728, 214, 8, "#efd99a")]
    for x, y in scatter(rng, 110, 440):
        if math.dist((x, y), (716, 176)) > 110:
            art.append(disc(x, y, rng.choice((1.2, 1.6, 2.6)), pale))
    art += [coast(4, "#2a3f80", 1.25, 0.1), coast(4, "#172657")]
    # Four bands of water, one to the beat, each a shade deeper.
    depths = ("#1f9aa0", "#157a92", "#105c80", "#0c426a", "#092c52", "#07193a")
    for index, color in enumerate(depths):
        top = HORIZON + (0, 62, 142, 236, 340, 440)[index]
        line = [
            (x, top + (0 if index == 0 else 13 * math.sin(x / 70 + index * 1.7) + 6 * math.sin(x / 29 + index)))
            for x in range(-20, 1040, 20)
        ]
        art.append(path(smooth(line) + f"L1040,{SIDE}L-20,{SIDE}Z", color))
    for x, width, reach in ((590, 26, -210), (640, 42, -120), (700, 58, -20), (766, 40, 90), (822, 26, 190)):
        art.append(
            poly([(x, HORIZON), (x + width, HORIZON), (x + width * 3 + reach, SIDE), (x - width + reach, SIDE)], pale, 'opacity=".13"')
        )
    art += ripples(rng, moon, 34, (0, HORIZON + 3, SIDE, HORIZON + 52), 0.55, 716, 90)
    art += [rect(0, HORIZON - 2, SIDE, 5, pale)]
    # The boat, its lamp and the player.
    art += [
        path("M300,470h150q-14,34 -40,34h-72q-26,0 -38,-34Z", dark),
        path("M296,468h158l-3,9h-152Z", coral),
        path("M334,470V372", stroke=dark, width=5),
        disc(334, 366, 34, moon, 'opacity=".22"'),
        disc(334, 366, 9, moon),
        person(392, 476, 78, coral, "hold", 0.12),
        path("M408,432l24,-10", stroke=moon, width=6),
    ]
    # The whale.
    x, y = 470, 700
    song = [
        ring(
            196, 676, 60 + 40 * i, 5.5 - 0.5 * i, aqua, f'opacity="{n(0.75 - 0.1 * i)}" stroke-dasharray="{n(34 + 22 * i)} {n(16 + 6 * i)}"'
        )
        for i in range(6)
    ]
    back = (
        "M156,690C160,634 236,596 346,588C486,578 620,604 716,650C764,672 802,672 836,650C826,622 838,584 884,556C888,592 902,612 936,622"
        "C966,612 984,616 1000,640C966,672 920,694 870,700C808,732 716,768 610,790C480,816 316,820 232,776C182,750 152,730 156,690Z"
    )
    belly = "M160,712C190,722 262,730 340,726C450,722 560,744 640,782C500,820 320,822 232,776C190,754 166,738 160,712Z"
    art += [
        *song,
        path(back, "#0a1c42"),
        path(back, "#1d4c86", extra='transform="translate(0 -9)"'),
        path(belly, pale, extra='transform="translate(0 -9)"'),
    ]
    art += [
        path(
            f"M{n(190 + 12 * i)},{n(717 + 7.4 * i)}C{n(290 + 10 * i)},{n(728 + 7 * i)} {n(400 + 9 * i)},{n(720 + 8.2 * i)} {n(560 - 16 * i)},{n(746 + 5.2 * i)}",
            stroke="#7fb7c4",
            width=3.4,
        )
        for i in range(8)
    ]
    art += [
        path("M160,703C200,716 268,722 330,712", stroke="#0a1c42", width=6),
        disc(322, 676, 11, dark),
        disc(319, 673, 3.6, pale),
        path("M306,658q18,-12 36,2", stroke="#0a1c42", width=4),
    ]
    art += [
        path("M400,744C420,812 474,872 556,894C552,836 520,776 474,742Z", "#143a6c"),
        path("M412,750C436,806 480,852 540,878", stroke=aqua, width=4),
        path("M612,612C640,574 676,556 708,560C694,584 694,610 716,652L640,660Z", "#1d4c86"),
    ]
    art += [disc(rng.uniform(210, 700), rng.uniform(600, 660), rng.uniform(2, 5), aqua, 'opacity=".75"') for _ in range(40)]
    for px, py, r in ((236, 640, 9), (252, 626, 6), (222, 652, 5), (270, 640, 5)):
        art.append(disc(px, py, r, "#8fc4c8"))
    # A shoal keeps time.
    for index in range(34):
        fx, fy = 610 + 12 * index + 12 * math.sin(index * 2.2), 884 - 34 * math.sin(index / 7) + 22 * math.sin(index * 1.9)
        art.append(
            path(
                "M-13,0Q-2,-8 9,0L16,-6V6L9,0Q-2,8 -13,0Z",
                coral if index % 5 == 0 else aqua,
                extra=f'transform="translate({n(fx)} {n(fy)}) rotate({n(-12 * math.cos(index / 7))})"',
            )
        )
    for px, tall, lean, color in (
        (36, 190, 24, "#0f5a6e"),
        (70, 130, -16, "#117a80"),
        (112, 170, 20, "#0f5a6e"),
        (934, 150, -22, "#0f5a6e"),
        (968, 205, -10, "#117a80"),
    ):
        blade = [(px + lean * math.sin(t * 3.4) * t, SIDE + 10 - tall * t) for t in (i / 10 for i in range(11))]
        art += [
            path(smooth(blade), stroke=color, width=15),
            *(
                path(f"M{n(bx)},{n(by)}q{n(side * 24)},-8 {n(side * 30)},-30", stroke=color, width=8)
                for i, (bx, by) in enumerate(blade[1:-1])
                for side in (-1, 1)
            ),
        ]
    for px, py, size in ((190, 1000, 58), (252, 1006, 40), (820, 1004, 52)):
        for index in range(7):
            angle = -math.pi * (index + 0.5) / 7
            tip = (px + size * math.cos(angle), py + size * 1.3 * math.sin(angle))
            art += [
                path(
                    f"M{px},{py}Q{n(px + size * 0.2 * math.cos(angle))},{n(py + size * math.sin(angle))} {n(tip[0])},{n(tip[1])}",
                    stroke=coral,
                    width=size * 0.17,
                ),
                disc(*tip, size * 0.12, "#ffb199"),
            ]
    for index, (bx, by) in enumerate(motto(98, 604, 236, 104)):
        r = (20, 23, 19, 16, 18)[index]
        art += [
            disc(bx, by, r, pale, 'opacity=".3"'),
            ring(bx, by, r, 3.6, pale),
            path(f"M{n(bx - r * 0.5)},{n(by - r * 0.2)}q{n(r * 0.1)},{n(-r * 0.4)} {n(r * 0.5)},{n(-r * 0.42)}", stroke="#fff", width=4),
        ]
    return art


def after_the_last_boat() -> list[str]:
    """The sun goes down as a loudspeaker and the water plays it back late."""
    rng = random.Random("After the Last Boat")
    plum, violet, rust, blaze, mustard, cream, teal, dark = (
        "#331441",
        "#57204f",
        "#a92f38",
        "#e8552d",
        "#f6a821",
        "#fde5b4",
        "#175e68",
        "#1c0a26",
    )
    art = [rect(0, 0, SIDE, SIDE, plum)]
    x, y = 560, HORIZON
    # The pulse leaves the cone and thins out.
    for index in range(9, 0, -1):
        art.append(disc(x, y, 250 + 66 * index, (violet, "#6f2650", "#8a2c4a", rust)[max(0, 3 - index // 2)] if index < 8 else "#421a48"))
    for index in range(8):
        art.append(ring(x, y, 262 + 58 * index, 15 * 0.82**index, blaze if index % 2 else mustard, f'opacity="{n(0.95 * 0.8**index)}"'))
    cone = (
        (236, dark),
        (226, blaze),
        (206, mustard),
        (196, "#d8431f"),
        (170, blaze),
        (166, "#c93a20"),
        (128, blaze),
        (124, "#c93a20"),
        (86, dark),
        (80, mustard),
        (56, cream),
    )
    speaker = [disc(x, y, r, color) for r, color in cone]
    speaker += [disc(x + 216 * math.cos(math.tau * i / 8 + 0.39), y + 216 * math.sin(math.tau * i / 8 + 0.39), 6, dark) for i in range(8)]
    art += speaker
    art += [coast(5, "#7a2447", 1.25, 0.1), coast(5, "#4f1a42"), rect(0, HORIZON, SIDE, SIDE - HORIZON, teal)]
    # Tape echo: the reflection is cut into bars, each later, further off and fainter.
    for index in range(17):
        top = HORIZON + 5 + 6 * index + 1.32 * index * index
        tall = 5 + 1.1 * index
        depth = top - HORIZON
        for echo in range(4):
            for r, color in cone[1:3] + cone[4:5] + cone[9:]:
                reach = r * 1.12
                if depth * 0.72 < reach:
                    half = math.sqrt(reach**2 - (depth * 0.72) ** 2)
                    drift = 11 * math.sin(index * 1.25) + echo * (74 + index * 5)
                    art.append(
                        rect(
                            x - half + drift if echo == 0 else x + drift + half * 0.72,
                            top,
                            half * 2 if echo == 0 else half * 0.28 * 0.8**echo,
                            tall * 0.7,
                            color,
                            tall * 0.35,
                            f'opacity="{n(0.95 * 0.5**echo)}"',
                        )
                    )
    art += ripples(rng, "#0f4552", 80, (0, HORIZON + 5, SIDE, SIDE)) + ripples(rng, "#2f8a8a", 40, (0, HORIZON + 20, SIDE, SIDE), 0.8)
    # The last boat.
    art += [
        group(
            [
                path("M-78,0H82Q74,26 58,28H-60Q-74,20 -78,0Z", dark),
                rect(-46, -26, 88, 26, dark),
                rect(-28, -46, 44, 20, dark),
                rect(6, -74, 16, 32, dark),
                *(rect(-38 + 16 * i, -19, 9, 10, mustard, 2) for i in range(5)),
                rect(-20, -40, 9, 9, mustard, 2),
                rect(-4, -40, 9, 9, mustard, 2),
            ],
            "translate(742 470)",
        )
    ]
    art += [disc(784 + 16 * i, 388 - 13 * i, 9 + 4 * i, "#6f2650", f'opacity="{n(0.9 - 0.15 * i)}"') for i in range(5)]
    # The jetty and the sound system left on it.
    art += [poly([(0, 838), (470, 838), (560, 872), (0, 872)], "#4a1d3f"), poly([(0, 872), (560, 872), (560, 896), (0, 896)], dark)]
    art += [rect(px, 896, 24, 120, dark) for px in (40, 180, 320, 460)] + [
        rect(px + 24, 896, 7, 120, "#4a1d3f") for px in (40, 180, 320, 460)
    ]
    art += [path(f"M{40 + 58 * i},838L{52 + 64 * i},872", stroke=dark, width=3) for i in range(8)]

    def box(bx: float, by: float, w: float, h: float, horns: Sequence[tuple[float, float, float]]) -> list[str]:
        items = [
            rect(bx, by, w, h, dark, 6),
            rect(bx + 6, by + 6, w - 12, h - 12, "#3b1535", 4),
            rect(bx + w - 14, by, 14, h, "#0f0517", 4),
        ]
        for hx, hy, r in horns:
            cx, cy, rr = bx + hx * w, by + hy * h, r * w
            items += [
                disc(cx, cy, rr, dark),
                disc(cx, cy, rr * 0.9, rust),
                disc(cx, cy, rr * 0.72, blaze),
                disc(cx, cy, rr * 0.68, "#7d2430"),
                disc(cx, cy, rr * 0.3, mustard),
            ]
        return items

    art += [
        *box(52, 620, 178, 220, ((0.47, 0.5, 0.4),)),
        *box(236, 620, 178, 220, ((0.47, 0.5, 0.4),)),
        *box(64, 470, 158, 148, ((0.28, 0.5, 0.2), (0.68, 0.5, 0.2))),
        *box(244, 470, 158, 148, ((0.28, 0.5, 0.2), (0.68, 0.5, 0.2))),
        *box(108, 398, 246, 70, ((0.12, 0.5, 0.1), (0.35, 0.5, 0.1), (0.59, 0.5, 0.1), (0.82, 0.5, 0.1))),
    ]
    art += [
        path("M414,800C470,812 452,852 520,850S600,940 640,1010", stroke=dark, width=6),
        person(488, 842, 150, dark, "down", 0.1),
        path("M476,730q12,-13 25,0", stroke=dark, width=7),
    ]
    art += [disc(x, y, rng.choice((1.1, 1.5, 2.2)), cream, 'opacity=".8"') for x, y in scatter(rng, 70, 330)]
    for index, (sx, sy) in enumerate(motto(520, 208, 400, 140)):
        size = (17, 24, 19, 16, 20)[index]
        art.append(
            path(
                "M0,-1Q.1,-.1 1,0Q.1,.1 0,1Q-.1,.1 -1,0Q-.1,-.1 0,-1Z", cream, extra=f'transform="translate({n(sx)} {n(sy)}) scale({size})"'
            )
        )
    return art


def morning_ferry() -> list[str]:
    """The wake runs back as the four strings of a bass, and one of them has just been slapped."""
    rng = random.Random("Morning Ferry")
    mist, haze, pale, teal, deep, dark, orange_, cream = (
        "#d7e6dc",
        "#b4d3ca",
        "#edf3e4",
        "#2b8288",
        "#176069",
        "#0e3440",
        "#f2662b",
        "#fff6e2",
    )
    art = [rect(0, 0, SIDE, SIDE, mist), rect(620, 0, 212, HORIZON, orange_), rect(832, 0, 26, HORIZON, "#f9a13d")]
    for index in range(7):
        y = 150 + 46 * index
        line = [(x, y + 13 * math.sin(x / (120 + 11 * index) + index * 1.9) + 5 * math.sin(x / 41 + index)) for x in range(-20, 1040, 20)]
        art.append(path(smooth(line) + f"L1040,{HORIZON}L-20,{HORIZON}Z", (haze, pale)[index % 2], extra='opacity=".5"'))
    art += [coast(6, "#8fbdb6", 1.25, 0.1), coast(6, "#5f9f9f"), rect(0, HORIZON, SIDE, SIDE - HORIZON, teal)]
    art += ripples(rng, deep, 90, (0, HORIZON + 8, SIDE, SIDE)) + ripples(rng, "#69b3ac", 50, (0, HORIZON + 8, SIDE, SIDE), 0.8)
    # Fog lies along the horizon.
    for y, height, fade in ((436, 24, 0.75), (394, 18, 0.45)):
        line = [(px, y + 7 * math.sin(px / 83 + y)) for px in range(-20, 1040, 20)]
        art.append(
            path(
                smooth(line) + "".join(f"L{px},{n(py + height + 7 * math.sin(px / 59))}" for px, py in reversed(line)) + "Z",
                pale,
                extra=f'opacity="{fade}"',
            )
        )
    # Bow on, straight at the listener, with the fingerboard for a wake.
    x, far, near = 726, 566, 1010
    neck = [(x - 74, far), (x + 62, far), (846, near), (-96, near)]
    art += [poly([(px + 14, py + 6) for px, py in neck], deep), poly(neck, dark)]

    def across(t: float, side: float) -> Point:
        """Find a point on the neck. `t` runs from the bow to the viewer and `side` from the low string to the high one."""
        y = far + (near - far) * t
        left, right = neck[0][0] + (neck[3][0] - neck[0][0]) * t, neck[1][0] + (neck[2][0] - neck[1][0]) * t
        return left + (right - left) * side, y

    for index in range(1, 11):
        t = (index / 10.6) ** 1.9
        (ax, ay), (bx, by) = across(t, 0.015), across(t, 0.985)
        art += [
            path(f"M{n(ax)},{n(ay)}L{n(bx)},{n(by)}", stroke="#c9d8cc", width=2 + 9 * t),
            path(f"M{n(ax)},{n(ay + 3 + 6 * t)}L{n(bx)},{n(by + 3 + 6 * t)}", stroke="#06212b", width=1.5 + 5 * t),
        ]
    for bx, by in motto(236, 936, 420, 268):
        r = 13 + 27 * (by - far) / (near - far)
        art += [
            oval(bx + r * 0.1, by + r * 0.5, r * 1.3, r * 0.5, "#06212b"),
            disc(bx, by, r, orange_),
            path(f"M{n(bx - r)},{n(by)}A{n(r)},{n(r)} 0 0 0 {n(bx + r)},{n(by)}A{n(r)},{n(r * 0.3)} 0 0 1 {n(bx - r)},{n(by)}Z", "#b8401b"),
            oval(bx, by - r * 0.05, r * 0.97, r * 0.22, cream),
            disc(bx - r * 0.3, by - r * 0.5, r * 0.17, cream),
            rect(bx - r * 0.08, by - r * 1.42, r * 0.16, r * 0.45, dark),
            disc(bx, by - r * 1.45, r * 0.15, "#f9a13d"),
        ]
    for index, side in enumerate((0.12, 0.37, 0.63, 0.88)):
        (ax, ay), (bx, by) = across(0, side), across(1, side)
        wide = (15, 11.5, 8.5, 6)[index]
        if index == 1:
            for swing, fade in ((58, 0.3), (40, 0.45), (22, 0.7), (-58, 0.3), (-40, 0.45), (-22, 0.7)):
                art.append(
                    path(
                        f"M{n(ax)},{n(ay)}Q{n((ax + bx) / 2 + swing)},{n((ay + by) / 2 + swing * 0.5)} {n(bx)},{n(by)}",
                        stroke=cream,
                        width=3.4,
                        extra=f'opacity="{fade}"',
                    )
                )
        art += [
            poly([(ax - 1, ay), (ax + 1.6, ay), (bx + wide, by), (bx - wide, by)], "#f0d9a4" if index % 2 else cream),
            poly([(ax + 0.8, ay), (ax + 1.6, ay), (bx + wide, by), (bx + wide * 0.35, by)], "#b99a5c"),
        ]
    # The ferry.
    art += [
        poly([(612, 430), (840, 430), (800, 566), (652, 566)], dark),
        poly([(726, 418), (840, 430), (800, 566), (726, 590)], "#0a2630"),
        poly([(604, 420), (848, 420), (840, 440), (612, 440)], cream),
        poly([(655, 552), (797, 552), (794, 566), (726, 590), (657, 566)], orange_),
        path("M726,440V584", stroke="#2b8288", width=4),
        rect(630, 366, 192, 54, cream),
        rect(626, 360, 200, 9, dark, 3),
        rect(654, 312, 144, 48, pale),
        rect(648, 306, 156, 9, dark, 3),
        rect(700, 232, 52, 76, orange_),
        rect(700, 232, 52, 17, dark),
        rect(700, 260, 52, 13, cream),
        path("M726,232V170M702,196H750", stroke=dark, width=4),
    ]
    art += [rect(640 + 25 * i, 380, 17, 21, dark if i % 3 else "#f9a13d", 3) for i in range(7)] + [
        rect(662 + 22 * i, 322, 17, 23, dark, 3) for i in range(6)
    ]
    art += [disc(668, 474, 9, "#f9a13d"), disc(784, 474, 9, "#f9a13d"), path("M668,502v26M784,502v26", stroke=cream, width=5)]
    art += foam(
        rng,
        [
            (640, 572, 22),
            (668, 582, 24),
            (700, 592, 26),
            (734, 596, 26),
            (768, 588, 26),
            (800, 578, 24),
            (830, 570, 20),
            (604, 570, 16),
            (858, 568, 15),
        ],
        cream,
        "#69b3ac",
    )
    art += puff(rng, [(742 + 32 * i, 158 - 17 * i, 16 + 7.5 * i) for i in range(8)], cream, haze)
    art += [gull(280, 286, 92, dark, -8, "#a5c9c0"), gull(382, 232, 60, dark, 6), gull(196, 218, 48, dark, -3)]
    return art


def flag(x: float, y: float, w: float, h: float, kind: int, inks: Sequence[str], wave: float) -> str:
    """Fly a two-color flag from its upper left corner."""
    ground, mark = (
        inks[kind % len(inks)],
        inks[(kind * 2 + 1) % len(inks)] if (kind * 2 + 1 - kind) % len(inks) else inks[(kind + 2) % len(inks)],
    )

    def edge(level: float) -> list[Point]:
        return [(w * i / 12, h * level + h * 0.13 * math.sin(i / 12 * 6.2 + wave) * (i / 12) ** 0.6) for i in range(13)]

    def strip(low: float, high: float, color: str, begin: int = 0, end: int = 12) -> str:
        return poly(edge(low)[begin : end + 1] + edge(high)[begin : end + 1][::-1], color)

    design = kind % 6
    items = [strip(0, 1, ground)]
    if design == 0:
        items += [strip(0.36, 0.64, mark), strip(0, 1, mark, 3, 5)]
    elif design == 1:
        items += [strip(1 / 3, 2 / 3, mark)]
    elif design == 2:
        items += [strip(0, 0.5, mark, 0, 6), strip(0.5, 1, mark, 6, 12)]
    elif design == 3:
        items += [poly([edge(0.08)[6], edge(0.5)[10], edge(0.92)[6], edge(0.5)[2]], mark)]
    elif design == 4:
        items += [strip(0, 1, mark, 4, 8)]
    else:
        items += [poly([edge(0)[0], edge(0.5)[6], edge(1)[0]], mark)]
    items += [strip(0, 1, "#0b1c3a", begin, begin + 2).replace("/>", ' opacity=".13"/>') for begin in (4, 9)]
    return group(items, f"translate({n(x)} {n(y)})")


def flags_above_the_harbor() -> list[str]:
    """Every halyard in town is in use, and the cannons have the last word."""
    rng = random.Random("Flags Above the Harbor")
    blue, azure, red, yellow, white, navy, green = "#1767b3", "#2f86cf", "#e2342c", "#ffc71f", "#fffaf0", "#0b1c3a", "#12906a"
    inks = (red, white, blue, yellow, navy, white, green)
    art = [rect(0, 0, SIDE, SIDE, blue), *rays(500, HORIZON, 26, azure, 0.06)]
    for x, y, r, color in ((172, 236, 118, yellow), (846, 300, 98, white), (520, 390, 76, "#ff8d6b")):
        for index in range(18):
            angle = math.tau * index / 18
            art += [
                path(
                    f"M{n(x + r * 0.28 * math.cos(angle))},{n(y + r * 0.28 * math.sin(angle))}L{n(x + r * 0.84 * math.cos(angle))},{n(y + r * 0.84 * math.sin(angle))}",
                    stroke=color,
                    width=5,
                ),
                disc(x + r * math.cos(angle), y + r * math.sin(angle), 5.5, color),
                disc(x + r * 0.62 * math.cos(angle + 0.17), y + r * 0.62 * math.sin(angle + 0.17), 3.4, white),
            ]
    art += [coast(7, "#5c9fd6", 1.25, 0.1), coast(7, "#0f4f8d"), rect(0, HORIZON, SIDE, SIDE - HORIZON, "#0e7c94")]
    art += ripples(rng, "#0a5f78", 70, (0, HORIZON + 5, SIDE, 860)) + ripples(rng, "#8fdcd2", 46, (0, HORIZON + 8, SIDE, 860), 0.8)

    # The tall ship, dressed over all.
    hull = "M86,664C180,690 300,696 500,696C700,696 806,682 930,634C916,720 882,780 836,806H196C140,780 104,730 86,664Z"
    art += [
        path(hull, navy),
        path("M100,694C190,716 310,722 500,722C700,722 812,710 912,672L904,700C806,736 700,748 500,748C310,748 200,742 112,720Z", white),
        *(rect(206 + 62 * i, 724 - (abs(i - 4.5) < 4) * -1, 25, 19, navy, 3) for i in range(10)),
        path("M128,770C240,786 330,790 500,790C680,790 790,782 868,758L836,806H196Z", red),
        path("M900,652L1010,560", stroke="#7a4a26", width=15),
        path("M86,664l-10,-46h92l10,66Z", navy),
        rect(84, 626, 78, 13, yellow, 4),
    ]
    tops = motto(150, 384, 640, 224)
    order = sorted(range(5), key=lambda i: tops[i][0])
    for index in order:
        x, y = tops[index]
        art += [rect(x - 6, y - 14, 12, 690 - y, "#7a4a26"), rect(x + 1, y - 14, 5, 690 - y, "#5b341b"), disc(x, y - 18, 10, yellow)]
    # Signal flags on the stays between the mastheads.
    stays = [(82, 640), *((tops[i][0], tops[i][1] - 4) for i in order), (1006, 562)]
    kind = 0
    for (ax, ay), (bx, by) in pairwise(stays):
        span = math.dist((ax, ay), (bx, by))
        drop, count = span * 0.16, max(3, round(span / 31))
        line = [(ax + (bx - ax) * i / count, ay + (by - ay) * i / count + drop * 4 * i / count * (1 - i / count)) for i in range(count + 1)]
        art.append(path(smooth(line), stroke=navy, width=2.6))
        for (px, py), (qx, qy) in pairwise(line):
            kind += 1
            slope = math.degrees(math.atan2(qy - py, qx - px))
            first, second = inks[kind % 7], inks[(kind * 3 + 2) % 7] if inks[(kind * 3 + 2) % 7] != inks[kind % 7] else yellow
            mark = (
                rect(4, 9.5, 21, 8, second),
                rect(11, 0, 8, 27, second),
                poly([(4, 0), (25, 0), (4, 27)], second),
                disc(14.5, 13.5, 6.5, second),
            )[kind % 4]
            art.append(
                group(
                    [rect(4, 0, 21, 27, first), mark], f"translate({n(px)} {n(py)}) rotate({n(slope if abs(slope) < 50 else slope * 0.8)})"
                )
            )
    # Sails half furled behind the five great flags.
    for index in order:
        x, y = tops[index]
        for level in (0.42, 0.72):
            top = y + (668 - y) * level
            half = 58 + 14 * level
            tall = (668 - y) * 0.235
            foot = half * 1.2
            art += [
                path(
                    f"M{n(x - half)},{n(top)}H{n(x + half)}Q{n(x + half * 1.34)},{n(top + tall * 0.55)} {n(x + foot)},{n(top + tall)}Q{n(x)},{n(top + tall * 0.68)} {n(x - foot)},{n(top + tall)}"
                    f"Q{n(x - half * 1.34)},{n(top + tall * 0.55)} {n(x - half)},{n(top)}Z",
                    white,
                ),
                path(
                    f"M{n(x + half * 0.3)},{n(top)}H{n(x + half)}Q{n(x + half * 1.34)},{n(top + tall * 0.55)} {n(x + foot)},{n(top + tall)}Q{n(x + half * 0.8)},{n(top + tall * 0.86)} {n(x + half * 0.46)},{n(top + tall * 0.83)}"
                    f"Q{n(x + half * 0.6)},{n(top + tall * 0.4)} {n(x + half * 0.3)},{n(top)}Z",
                    "#cfdde6",
                ),
            ]
            art += [rect(x - half - 5, top - 6, 2 * half + 10, 8, "#7a4a26", 4)]
    for place, index in enumerate(order):
        x, y = tops[index]
        art.append(
            flag(
                x + 6,
                y - 10,
                142,
                88,
                (3, 0, 5, 1, 2)[place],
                (red, yellow, white, blue) if place % 2 else (yellow, red, blue, white),
                place * 1.3,
            )
        )
    art += [person(250 + 58 * i, 698 - 2 * (i % 2), 52, (red, white, yellow)[i % 3], ("up", "wave", "up")[i % 3], 0.12) for i in range(9)]
    # Two salutes from the quay.
    art += puff(rng, [(38 + 24 * i, 800 - 10 * i, 58 - 5 * i) for i in range(5)], white, "#a8c9dc") + puff(
        rng, [(972 - 24 * i, 812 - 10 * i, 60 - 5 * i) for i in range(5)], white, "#a8c9dc"
    )
    art += [rect(0, 862, SIDE, 140, navy), rect(0, 858, SIDE, 9, yellow)]
    for index in range(34):
        x, tall = -6 + 30.6 * index + rng.uniform(-5, 5), rng.uniform(128, 178)
        art.append(
            person(
                x,
                1012 + 30 * (index % 2),
                tall,
                (red, "#17508c", yellow, "#0f3a68", white, green, "#0f3a68")[(index * 4) % 7],
                ("up", "wave", "up", "down", "up")[index * 3 % 5],
                0.1,
            )
        )
        if index % 6 == 2:
            art += [
                path(f"M{n(x + tall * 0.25)},{n(1012 + 30 * (index % 2) - tall * 0.95)}v-54", stroke="#7a4a26", width=4),
                flag(x + tall * 0.25, 1012 + 30 * (index % 2) - tall * 0.95 - 54, 44, 28, index, (yellow, red, white, "#2f86cf"), index),
            ]
    for x, y in scatter(rng, 230, 860):
        size = rng.uniform(4, 11)
        art.append(
            rect(
                -size / 2,
                -size / 4,
                size,
                size / 2,
                rng.choice((red, yellow, white, "#ff8d6b", green)),
                0,
                f'transform="translate({n(x)} {n(y)}) rotate({rng.randrange(180)})"',
            )
        )
    return art


def empty_quay() -> list[str]:
    """Rain. The telephone is for whoever owned all this."""
    rng = random.Random("Empty Quay")
    slate, cloud, fog, sea, stone, wet, dark, red, lamp, cream = (
        "#667883",
        "#7f909a",
        "#9fadb1",
        "#4a6170",
        "#38474f",
        "#2b3840",
        "#151f27",
        "#b23a2e",
        "#ffcf5c",
        "#fff0c4",
    )
    art = [rect(0, 0, SIDE, SIDE, fog)]
    for index in range(7):
        y = 330 - 58 * index
        scallop = [
            (x, y + 26 * abs(math.sin(x / (74 + 9 * index) + index * 1.3)) + 12 * math.sin(x / 140 + index)) for x in range(-20, 1040, 20)
        ]
        art.append(
            path(
                f"M-20,-10L{n(scallop[0][0])},{n(scallop[0][1])}" + "".join(f"L{n(px)},{n(py)}" for px, py in scallop) + "L1040,-10Z",
                (cloud, slate, "#566873", "#4b5c67", "#42525d", "#394853", "#313f49")[index],
            )
        )
    art += [coast(8, "#8496a0", 1.25, 0.1), coast(8, "#6c808c"), rect(0, HORIZON, SIDE, SIDE - HORIZON, sea)]
    art += ripples(rng, "#3c5260", 90, (0, HORIZON + 5, SIDE, 860)) + ripples(rng, "#8ba0a8", 34, (0, HORIZON + 8, SIDE, 860), 0.7)
    # The creditors sail with everything that moved.
    art += [
        group(
            [path("M-60,0H64Q58,20 44,22H-46Q-58,14 -60,0Z", dark), rect(-34, -20, 66, 20, dark), rect(2, -44, 13, 26, dark)],
            "translate(262 474) scale(.8)",
        )
    ]
    art += [disc(276 + 21 * i, 428 - 9 * i, 8 + 4.2 * i, "#4b5c67", f'opacity="{n(0.85 - 0.1 * i)}"') for i in range(7)]
    # Five posts with nothing tied to them.
    for index, (x, top) in enumerate(motto(96, 716, 420, 176)):
        art += [
            rect(x - 15, top, 30, 900 - top, dark),
            rect(x - 15, top, 9, 900 - top, "#33434d"),
            oval(x, top, 15, 5.5, "#5d707b"),
            rect(x - 17, top + 30, 34, 8, "#5d707b", 3),
        ]
        art += [lens(x, 780 + 3 * index, 40, 5, "#8ba0a8")]
        if index == 0:
            art.append(gull(x + 8, top - 50, 74, cream, -10, "#3c5260"))
    # The quay runs out to the right, wet enough to hold the light.
    art += [
        poly([(0, 890), (430, 760), (SIDE, 700), (SIDE, SIDE), (0, SIDE)], stone),
        poly([(0, 890), (430, 760), (SIDE, 700), (SIDE, 714), (430, 776), (0, 912)], "#5d707b"),
    ]
    for index in range(9):
        art.append(path(f"M{n(430 + 78 * index)},{n(776 - 8 * index)}L{n(150 + 178 * index)},1010", stroke=wet, width=4))
    for index in range(4):
        y = 800 + 24 * index + 13 * index * index
        art.append(path(f"M{n(max(0, 350 - 150 * index))},{n(y + 6 + 14 * index)}L1010,{n(y - 34 + 8 * index)}", stroke=wet, width=4))
    for x, y, half, tall in ((520, 930, 150, 24), (846, 962, 170, 26), (300, 968, 96, 15), (900, 800, 92, 11)):
        art += [oval(x, y, half, tall, "#55707e"), oval(x - half * 0.1, y - 2, half * 0.8, tall * 0.62, "#6b8794")]
    # The box.
    x, base = 716, 842
    art += [
        poly(
            [(x - 90, base), (x + 98, base - 6), (x + 236, SIDE + 10), (x - 330, SIDE + 10)],
            "#d99a3a",
            'opacity=".3" style="mix-blend-mode:screen"',
        ),
        poly(
            [(x - 60, base), (x + 72, base - 4), (x + 126, SIDE + 10), (x - 196, SIDE + 10)],
            "#d99a3a",
            'opacity=".4" style="mix-blend-mode:screen"',
        ),
    ]
    art += [
        disc(x + 4, 560, r, "#c98a30", f'opacity="{fade}" style="mix-blend-mode:screen"')
        for r, fade in ((330, 0.14), (260, 0.17), (196, 0.22))
    ]
    art += [
        oval(x + 6, base + 4, 122, 17, dark),
        rect(x - 94, 372, 196, 470, red, 8),
        rect(x + 74, 372, 28, 470, "#7e241f", 6),
        path(f"M{x - 104},380Q{x + 4},308 {x + 112},380Z", red),
        rect(x - 106, 376, 220, 17, "#7e241f", 5),
        rect(x - 74, 400, 148, 32, cream, 4),
        rect(x - 74, 446, 140, 366, lamp, 4),
        rect(x - 74, 446, 140, 366, cream, 4, 'opacity=".45"'),
    ]
    art += [rect(x - 74 + 46.6 * i - 3, 446, 7, 366, red) for i in (1, 2)] + [
        rect(x - 74, 446 + 73 * i - 3, 140, 7, red) for i in range(1, 5)
    ]
    art += [
        f'<text x="{x}" y="424" font-family="URW Gothic" font-weight="600" font-size="24" letter-spacing="3.2" text-anchor="middle" fill="{dark}">TELEFON</text>'
    ]
    # Inside, the set rings and the receiver hangs.
    art += [
        rect(x - 34, 496, 66, 96, dark, 7),
        disc(x - 1, 548, 23, "#5d707b"),
        *(disc(x - 1 + 15 * math.cos(math.tau * i / 9), 548 + 15 * math.sin(math.tau * i / 9), 3.2, dark) for i in range(9)),
        disc(x - 1, 548, 6, cream),
        rect(x - 26, 504, 50, 12, "#5d707b", 5),
        path(
            f"M{x + 30},580C{x + 60},620 {x + 34},650 {x + 40},690S{x + 26},720 {x + 30},736",
            stroke=dark,
            width=5,
            extra='stroke-dasharray="7 4" style="stroke-linecap:butt"',
        ),
        group(
            [path("M-9,-34C-20,-34 -22,-18 -14,-12L-8,-10V12L-14,14C-22,20 -20,36 -9,36C10,34 14,16 14,1S10,-32 -9,-34Z", dark)],
            f"translate({x + 32} 768) rotate(18)",
        ),
    ]
    for side in (-1, 1):
        for index in range(3):
            r = 30 + 21 * index
            cx, cy = x + (112 if side > 0 else -104), 470
            art.append(
                path(
                    f"M{n(cx + side * r * 0.62)},{n(cy - r * 0.78)}A{r},{r} 0 0 {1 if side > 0 else 0} {n(cx + side * r * 0.62)},{n(cy + r * 0.78)}",
                    stroke=cream,
                    width=8 - 1.6 * index,
                )
            )
    # One suitcase, already packed.
    art += [
        rect(478, 806, 112, 80, "#7a4a2c", 9),
        rect(478, 806, 112, 80, "none", 9, f'stroke="{dark}" stroke-width="5"'),
        path("M512,806v-15q0,-8 8,-8h28q8,0 8,8v15", stroke=dark, width=7),
        rect(496, 806, 9, 80, dark),
        rect(562, 806, 9, 80, dark),
        poly([(516, 836), (540, 828), (548, 850), (524, 858)], "#c9b27a"),
    ]
    for _ in range(250):
        px, py, long = rng.uniform(-40, 1040), rng.uniform(-20, 1000), rng.uniform(16, 46)
        art.append(
            path(
                f"M{n(px)},{n(py)}l{n(-long * 0.22)},{n(long)}",
                stroke=("#dfe7e6" if rng.random() < 0.55 else "#24323b"),
                width=rng.uniform(1.4, 2.8),
                extra=f'opacity="{n(rng.uniform(0.35, 0.8))}"',
            )
        )
    for px, py in ((470, 926), (560, 938), (812, 956), (905, 968), (286, 966), (700, 975), (884, 800)):
        art += [
            f'<ellipse cx="{px}" cy="{py}" rx="{r}" ry="{n(r * 0.28)}" fill="none" stroke="#c4d2d4" stroke-width="2.4"/>' for r in (9, 20)
        ]
    return art


def lamps_along_the_pier() -> list[str]:
    """Closing time. Everyone from the other nine sleeves walks home under the lights."""
    rng = random.Random("Lamps Along the Pier")
    night, indigo, violet, plum, gold, amber, cream, dark, sea, glow = (
        "#0c1238",
        "#1a2160",
        "#35297a",
        "#59307f",
        "#ffc64a",
        "#f08a2c",
        "#fff3cc",
        "#070a22",
        "#1b2a72",
        "#ffdf8c",
    )
    art = [rect(0, 0, SIDE, SIDE, night)]
    for index, (base, color) in enumerate(((140, "#121949"), (232, indigo), (318, "#272470"), (392, violet), (446, plum))):
        line = [(x, base + 18 * math.sin(x / 150 + index * 1.4) + 7 * math.sin(x / 53 + index)) for x in range(-20, 1040, 20)]
        art.append(path(smooth(line) + f"L1040,{HORIZON}L-20,{HORIZON}Z", color))
    for x, y in scatter(rng, 190, 420, 1.4):
        art.append(disc(x, y, rng.choice((1.1, 1.5, 1.5, 2.4)), cream if rng.random() < 0.8 else gold))
    art += [path("M858,68A62,62 0 1 0 922,158A56,56 0 0 1 858,68Z", cream)]
    art += [coast(9, "#2b2370", 1.25, 0.1), coast(9, "#150f42")]
    for _ in range(46):
        art.append(rect(rng.uniform(0, 1000), HORIZON - rng.uniform(4, 26), 4, 5, rng.choice((gold, amber, cream))))
    art += [rect(0, HORIZON, SIDE, SIDE - HORIZON, sea)]
    art += (
        ripples(rng, "#121c55", 90, (0, HORIZON + 5, SIDE, SIDE))
        + ripples(rng, violet, 60, (0, HORIZON + 6, SIDE, SIDE), 0.9)
        + ripples(rng, cream, 16, (0, HORIZON + 4, SIDE, 620), 0.6, 866, 40)
    )
    # The ferry comes home.
    art += [
        group(
            [
                path("M-66,0H70Q64,20 50,22H-52Q-64,14 -66,0Z", dark),
                rect(-42, -20, 80, 20, dark),
                rect(-20, -36, 38, 17, dark),
                rect(6, -58, 12, 26, dark),
                *(rect(-34 + 14 * i, -14, 8, 8, gold, 2) for i in range(5)),
                *(lens(-20 + 18 * i, 32 + 7 * (i % 3), 14, 2.4, gold) for i in range(3)),
            ],
            "translate(196 474)",
        )
    ]
    deck = 742
    lamps = motto(118, 596, 700, 300)
    # Reflections first, then the pier over them.
    for x, y in lamps:
        for index in range(15):
            reach = deck + 40 + 15 * index
            art.append(
                lens(
                    x + 9 * math.sin(index * 1.9 + x),
                    reach,
                    (40 - 2 * index) * rng.uniform(0.6, 1.15),
                    5,
                    (gold, amber, glow)[index % 3],
                    f'opacity="{n(0.95 - 0.045 * index)}"',
                )
            )
    for x, y in lamps:
        for r, fade in ((150, 0.16), (108, 0.2), (72, 0.34)):
            art.append(disc(x, y, r, "#e08a2c", f'opacity="{fade}" style="mix-blend-mode:screen"'))
    # Pavilion at the end of the pier.
    art += [
        rect(836, 560, 190, 184, "#1b1450"),
        path("M822,566Q850,470 930,452Q1010,470 1040,566Z", "#59307f"),
        path("M822,566Q850,470 930,452Q912,500 906,566Z", "#7a45a0"),
        rect(925, 418, 9, 40, dark),
        disc(929, 414, 9, gold),
        rect(816, 562, 220, 13, gold, 4),
    ]
    art += [path(f"M{846 + 46 * i},742V{632}a18,18 0 0 1 36,0V742Z", gold) for i in range(4)] + [
        path(f"M{846 + 46 * i},742V{632}a18,18 0 0 1 36,0V742Z", amber, extra='opacity=".35"') for i in (1, 3)
    ]
    art += [person(864 + 46 * i, 742, 72, dark, ("hold", "up", "wave")[i], 0.16) for i in range(3)]
    art += [disc(828 + 20 * i, 584 + 5 * (i % 2), 5, cream) for i in range(10)]
    for px in range(-10, 1010, 92):
        art += [
            rect(px, deck + 24, 21, 260, dark),
            rect(px, deck + 24, 6, 260, "#2b2370"),
            path(f"M{px + 10},{deck + 50}L{px + 102},{deck + 128}M{px + 102},{deck + 50}L{px + 10},{deck + 128}", stroke=dark, width=6),
        ]
    art += [
        rect(-5, deck, 1010, 27, "#2b2370"),
        rect(-5, deck, 1010, 7, amber),
        rect(-5, deck + 22, 1010, 8, dark),
        *(rect(26 * i, deck + 7, 2.4, 15, dark) for i in range(40)),
    ]
    # A cable of small bulbs hangs from lamp to lamp.
    line_ends = [(-20, 470), *((x, y + 34) for x, y in lamps), (930, 452)]
    for (ax, ay), (bx, by) in pairwise(line_ends):
        count = max(4, round(math.dist((ax, ay), (bx, by)) / 27))
        line = [(ax + (bx - ax) * i / count, ay + (by - ay) * i / count + 150 * i / count * (1 - i / count)) for i in range(count + 1)]
        art.append(path(smooth(line), stroke=dark, width=2.6))
        art += [disc(px, py + 5, 4.6, (glow, amber, cream)[i % 3]) for i, (px, py) in enumerate(line[1:-1])]
    for x, y in lamps:
        art += [
            rect(x - 5, y + 20, 10, deck - y - 20, dark),
            rect(x - 12, deck - 34, 24, 34, dark, 4),
            path(f"M{n(x - 24)},{n(y + 46)}Q{n(x)},{n(y + 30)} {n(x + 24)},{n(y + 46)}", stroke=dark, width=5),
            rect(x - 15, y + 17, 30, 8, dark, 3),
            disc(x, y, 25, gold),
            disc(x, y, 19, cream),
            path(f"M{n(x - 18)},{n(y - 20)}Q{n(x)},{n(y - 40)} {n(x + 18)},{n(y - 20)}Z", dark),
            disc(x, y - 35, 4, dark),
        ]
    # The procession: gull, oranges, drum, parasol, lantern, loudspeaker, buoy, flag, suitcase.
    walkers = (
        (62, 96, "wave"),
        (186, 88, "hold"),
        (258, 98, "hold"),
        (398, 94, "wave"),
        (470, 90, "wave"),
        (596, 98, "hold"),
        (646, 74, "up"),
        (748, 94, "wave"),
        (806, 90, "down"),
    )
    art += [person(x, deck + 1, tall, dark, arms, 0.17) for x, tall, arms in walkers]
    art += [
        gull(94, deck - 116, 40, cream, 8),
        *orange(214, deck - 62, 9),
        *orange(204, deck - 60, 9),
        *orange(210, deck - 74, 9),
        *drum(292, deck - 46, 19, 30, cream, "#e2286c", "#ffeccb", dark),
    ]
    art += [
        parasol(424, deck - 118, 40, ("#e2286c", cream), dark, dark, 8, dark, 0.62),
        path(f"M{494},{deck - 90}v14", stroke=dark, width=3),
        disc(494, deck - 66, 12, gold),
        disc(494, deck - 66, 7, cream),
    ]
    art += [rect(616, deck - 84, 36, 46, "#3b1535", 4), disc(634, deck - 62, 13, amber), disc(634, deck - 62, 5, cream)]
    art += [
        path(f"M773,{deck - 92}v-50", stroke=dark, width=4),
        flag(774, deck - 144, 48, 30, 3, ("#e2342c", "#ffc71f", cream, "#2f86cf"), 0.8),
        rect(818, deck - 40, 32, 24, "#a8623a", 4),
        path(f"M828,{deck - 40}v-6h12v6", stroke=dark, width=3),
    ]
    art += [
        path(f"M330,{deck}q-3,-22 7,-27l-2,-14 7,5 9,0 7,-5 -2,14q9,5 6,27Z", dark),
        path(f"M361,{deck - 3}q18,0 13,-20", stroke=dark, width=4.5),
    ]
    return art


# Sleeve order, score, title, painter and the ink of the title.
SLEEVES: tuple[tuple[str, str, Callable[[], list[str]], str], ...] = (
    ("holiday", "Cast Off", cast_off, "#132447"),
    ("cuban", "Market Steps", market_steps, "#fff0d2"),
    ("ukanchi", "On the Headland", on_the_headland, "#2a1024"),
    ("samba", "Saturday on the Strand", saturday_on_the_strand, "#3a1036"),
    ("floatin'", "Glasswater", glasswater, "#fff1c4"),
    ("dub", "After the Last Boat", after_the_last_boat, "#fde5b4"),
    ("anotrian", "Morning Ferry", morning_ferry, "#0e3440"),
    ("gewonn", "Flags Above the Harbor", flags_above_the_harbor, "#fffaf0"),
    ("pleite", "Empty Quay", empty_quay, "#fff0c4"),
    ("endeloop", "Lamps Along the Pier", lamps_along_the_pier, "#fff3cc"),
)


def lettering(number: int, title: str, ink: str) -> str:
    """Set the title in the upper left corner."""
    font = 'font-family="URW Gothic" font-weight="600"'
    return (
        f'<text x="46" y="78" {font} font-size="39" fill="{ink}" letter-spacing="-.6">{title}</text>'
        f'<text x="48" y="106" {font} font-size="15.5" fill="{ink}" letter-spacing="2.6">HOLIDAY ISLAND {number:02}</text>'
    )


def printed(svg: str, size: int, seed: int) -> Image.Image:
    """Rasterize a drawing and give it the soft edges, uneven ink and tooth of a screen print."""
    # Draw at twice the size, so the wobble and the reduction do not blur the cut edges.
    raw = subprocess.run(
        ["rsvg-convert", "-w", str(2 * size), "-h", str(2 * size)], input=svg.encode(), capture_output=True, check=True, timeout=120
    ).stdout
    plate = np.asarray(Image.open(BytesIO(raw)).convert("RGB"))
    noise = np.random.default_rng(seed)

    def cloud(cells: int, edge: int) -> np.ndarray:
        field = Image.fromarray(noise.normal(0, 1, (cells, cells)).astype(np.float32))
        return np.asarray(field.resize((edge, edge), Image.Resampling.BICUBIC))

    edge, unit = 2 * size, 2 * size / SIDE
    rows, columns = np.indices((edge, edge), dtype=np.float32)
    down = np.clip(rows + cloud(190, edge) * 0.4 * unit, 0, edge - 1).astype(np.int32)
    across = np.clip(columns + cloud(190, edge) * 0.4 * unit, 0, edge - 1).astype(np.int32)
    ink = Image.fromarray(plate[down, across]).resize((size, size), Image.Resampling.LANCZOS)
    color = np.asarray(ink).astype(np.float32) / 255
    wear = 0.018 * cloud(9, size) + 0.014 * cloud(70, size) + 0.024 * cloud(min(size, 1100), size)
    paper = np.array((0.985, 0.955, 0.895), dtype=np.float32)
    # Dark inks let the most paper through where the coat is thin.
    thin = np.clip(wear + 0.012, 0, 0.16)[..., None]
    color = color * (1 - thin * 1.5) + paper * thin * 1.5 - np.clip(-wear, 0, 1)[..., None] * color * 0.7
    return Image.fromarray((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8))


def sleeve(number: int, size: int) -> Image.Image:
    _, title, paint, ink = SLEEVES[number - 1]
    drawing = "".join([*paint(), lettering(number, title, ink)])
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIDE} {SIDE}">{drawing}</svg>'
    return printed(svg, size, number)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "art", help="folder for the ten sleeves and the joined strip")
    parser.add_argument("--size", type=int, default=1200)
    parser.add_argument("--format", choices=("webp", "png"), default="webp")
    parser.add_argument("--only", nargs="*", help="score names")
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    numbers = [i for i, (name, *_) in enumerate(SLEEVES, 1) if not options.only or name in options.only]

    def save(number: int) -> None:
        target = options.output / f"sleeve-{SLEEVES[number - 1][0]}.{options.format}"
        sleeve(number, options.size).save(target, quality=90, method=6)
        print(target)

    with ThreadPoolExecutor(4) as workers:
        list(workers.map(save, numbers))
    if not options.only:
        strip = Image.new("RGB", (len(numbers) * 320, 320))
        for index, number in enumerate(numbers):
            with Image.open(options.output / f"sleeve-{SLEEVES[number - 1][0]}.{options.format}") as image:
                strip.paste(image.resize((320, 320), Image.Resampling.LANCZOS), (index * 320, 0))
        strip.save(options.output / f"sleeves.{options.format}", quality=90, method=6)


if __name__ == "__main__":
    main()
