"""Render the nine lodging lots with the map camera.

    blender -b --factory-startup --python-exit-code 1 --python scripts/lodgings_render.py
"""

import math
import subprocess
import sys
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import bench, sprite_scene, umbrella, water
from landmark_render import (
    IDENTITY,
    MATERIALS,
    PIXEL,
    ROOT,
    Model,
    lantern,
    material,
    planting,
    render_frame,
    save_sheet,
    sphere,
)
from palm_render import palm, palm_materials
from resort_render import awning, flower_box, pantiles, resort_materials
from village_render import palette

CELL = 1024
MARGIN = 60


def translation(x: float, y: float, z: float = 0) -> Matrix:
    return Matrix.Translation((x, y, z))


def block(m: Model, mat: str, x: float, y: float, hx: float, hy: float,
          bottom: float, top: float, frame: Matrix = IDENTITY) -> None:
    m.box(mat, (x - hx, y - hy, bottom), (x + hx, y + hy, top), frame)


def outline(x: float, y: float, hx: float, hy: float, cut: float) -> tuple[tuple[float, float], ...]:
    return (
        (x - hx + cut, y - hy), (x + hx - cut, y - hy),
        (x + hx, y - hy + cut), (x + hx, y + hy - cut),
        (x + hx - cut, y + hy), (x - hx + cut, y + hy),
        (x - hx, y + hy - cut), (x - hx, y - hy + cut),
    )


def court(m: Model, x: float, y: float, hx: float, hy: float, mat: str = "court",
          z: float = 0) -> None:
    m.prism(mat, outline(x, y, hx, hy, min(hx, hy) * .23), z, z + .25)


def ground(m: Model, hx: float, hy: float, seed: int) -> Random:
    rng = Random(seed)
    hx -= .68
    hy -= .68
    base = outline(0, 0, hx, hy, .68)
    m.prism("foundation", base, -.83, -.12)
    m.prism("lawn", base, -.12, 0)
    for i in range(1, int(hy * 2 / 2.55)):
        y = -hy + i * 2.55
        for sign in (-1, 1):
            block(m, "coping" if i % 3 else "foundation", sign * (hx - .45), y,
                  .37, 1.10, -.12, .04)
    for i in range(1, int(hx * 2 / 2.55)):
        x = -hx + i * 2.55
        for sign in (-1, 1):
            block(m, "coping" if i % 3 else "foundation", x, sign * (hy - .45),
                  1.10, .37, -.12, .04)
    return rng


def garden(m: Model, x: float, y: float, radius: float, rng: Random,
           color: str = "pink") -> None:
    m.frustum("foundation", (x, y), -.02, .26, radius, radius * .91, 16)
    m.frustum("soil", (x, y), .25, .29, radius * .80, radius * .80, 16)
    for i in range(10):
        a = i * math.tau / 10 + rng.uniform(-.13, .13)
        reach = rng.uniform(.23, .66) * radius
        scale = rng.uniform(.25, .43) * radius
        px, py = x + math.cos(a) * reach, y + math.sin(a) * reach
        sphere(m, "hedge" if i % 3 else "leaf", (px, py, .34 + scale * .45),
               (scale, scale * .8, scale * .83), IDENTITY)
        if i % 3:
            for petal in range(5):
                theta = petal * math.tau / 5 + a
                dx, dy = math.cos(theta) * scale * .31, math.sin(theta) * scale * .31
                sphere(m, color if i % 2 else "ivory", (px + dx, py + dy, .37 + scale * 1.18),
                       (scale * .22, scale * .22, .12), IDENTITY)
            m.frustum("golden", (px, py), .39 + scale * 1.18, .47 + scale * 1.18,
                      scale * .15, scale * .12, 8, smooth=False)


def tropical(m: Model, rng: Random, trees: tuple[tuple[float, float, float], ...]) -> None:
    for x, y, h in trees:
        palm(m, rng, Vector((x, y, .03)), h, rng.uniform(-.23, .23), h * .46, h > 14)
        garden(m, x + 1.0, y - .8, 2.55, rng, "coral")


def terrace(m: Model, perimeter: tuple[tuple[float, float], ...], z: float,
            rail: str = "") -> None:
    m.prism("paving", perimeter, z - .08, z + .09)
    for a, b in pairwise((*perimeter, perimeter[0])):
        m.beam("ivory", (*a, z + .24), (*b, z + .24), .48)
        if rail:
            m.beam(rail, (*a, z + .98), (*b, z + .98), .19)
            count = max(1, round(math.dist(a, b) / 3.2))
            for i in range(count):
                x = a[0] + (b[0] - a[0]) * i / count
                y = a[1] + (b[1] - a[1]) * i / count
                m.beam(rail, (x, y, z + .34), (x, y, z + .98), .16)


def skylight(m: Model, x: float, y: float, hx: float, hy: float, z: float) -> None:
    block(m, "coping", x, y, hx + .27, hy + .27, z, z + .32)
    m.taper("sea", (x - hx, y - hy, z + .28), (x + hx, y + hy, z + 1.08), (.95, .21))
    m.beam("turquoise", (x - hx * .95, y, z + 1.08), (x + hx * .95, y, z + 1.08), .22)
    for i in range(-2, 3):
        at = x + i * hx * .39
        for side in (-1, 1):
            m.beam("turquoise", (at, y + side * hy, z + .32),
                   (at, y + side * hy * .21, z + 1.10), .18)


def hip(m: Model, x: float, y: float, hx: float, hy: float, z: float,
        rise: float, color: str, *, cap: float = 0) -> None:
    frame = translation(x, y, z)
    block(m, "teak", 0, 0, hx, hy, -.46, .06, frame)
    ridge = max(0, hy - hx * .74)
    if cap:
        scale = (cap / hx, cap / hy)
    else:
        scale = (.012, max(.015, ridge / hy))
    m.taper(color, (-hx, -hy, 0), (hx, hy, rise), scale, frame)
    pantiles(m, color, hx, hy, rise, ridge, frame, terrace=cap)
    if not cap:
        m.beam("ridge", (0, -ridge - .14, rise), (0, ridge + .14, rise), .55, frame)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.beam("ridge", (sx * hx, sy * hy, .05), (sx * cap, sy * (cap or ridge), rise), .25, frame)


def opening(m: Model, wall: float, y: float, z: float, width: float, height: float,
            frame: Matrix, *, shutter: str = "", arch: bool = False) -> None:
    half = width / 2
    block(m, "ivory", wall + .07, y, .17, half + .2, z - .13, z + height + .14, frame)
    block(m, "sea", wall + .25, y, .06, half, z, z + height, frame)
    block(m, "sky", wall + .315, y, .03, half * .98, z + height * .69, z + height * .97, frame)
    block(m, "ivory", wall + .35, y, .05, .075, z, z + height, frame)
    block(m, "ivory", wall + .35, y, .05, half, z + height * .66, z + height * .70, frame)
    block(m, "coping", wall + .24, y, .39, half + .31, z - .25, z - .09, frame)
    if arch:
        for i in range(10):
            a, b = i * math.pi / 10, (i + 1) * math.pi / 10
            r = width * .50
            m.beam("ivory", (wall + .30, y + r * math.cos(a), z + height + r * math.sin(a)),
                   (wall + .30, y + r * math.cos(b), z + height + r * math.sin(b)), .28, frame)
        points = [(wall + .29, y, z + height - .08)]
        points += [(wall + .29, y + half * math.cos(a * math.pi / 10),
                    z + height + half * math.sin(a * math.pi / 10)) for a in range(11)]
        m.solid("sea", points, [tuple(range(12))], frame)
    if shutter:
        for side in (-1, 1):
            at = y + side * (half + .52)
            block(m, shutter, wall + .18, at, .14, .40, z - .02, z + height, frame)
            for i in range(1, 6):
                louver = z + height * i / 6
                block(m, "teak", wall + .32, at, .025, .33, louver, louver + .055, frame)


def balcony(m: Model, wall: float, y: float, z: float, width: float, frame: Matrix,
            *, rail: str = "bronze", depth: float = 2.35) -> None:
    half = width / 2
    block(m, "coping", wall + depth / 2, y, depth / 2, half, z - .42, z + .02, frame)
    block(m, "ivory", wall + depth + .02, y, .13, half + .10, z - .41, z - .20, frame)
    block(m, rail, wall + depth - .12, y, .105, half, z + 1.52, z + 1.69, frame)
    count = max(2, round(width / .8))
    for i in range(count + 1):
        at = y - half + width * i / count
        block(m, rail, wall + depth - .12, at, .076, .073, z + .04, z + 1.55, frame)
    for side in (-1, 1):
        at = y + side * half
        block(m, rail, wall + depth / 2, at, depth / 2 - .12, .08, z + 1.52, z + 1.69, frame)
        block(m, rail, wall + depth / 2, at, .08, .08, z + .04, z + 1.55, frame)


def rooms(m: Model, x: float, y: float, hx: float, hy: float, z: float,
          floors: int, counts: tuple[int, int], wall: str, pitch: float = 6,
          *, gallery: bool = False, accent: str = "", arch: bool = False) -> None:
    top = z + floors * pitch
    block(m, wall, x, y, hx, hy, z, top)
    for h in (z + .25, top):
        block(m, "ivory", x, y, hx + .31, hy + .31, h - .18, h + .19)
    for ix in (-1, 1):
        for iy in (-1, 1):
            block(m, "ivory", x + ix * (hx - .38), y + iy * (hy - .38), .47, .47, z, top)
    for face in range(4):
        frame = translation(x, y) @ Matrix.Rotation(face * math.pi / 2, 4, "Z")
        depth, spread = (hy, hx) if face % 2 else (hx, hy)
        count = counts[face % 2]
        step = 2 * (spread - 1.35) / count
        width = min(step * (.68 if accent else .76), 4.8)
        for floor in range(floors):
            base = z + pitch * floor
            if floor and gallery:
                balcony(m, depth, 0, base + .12, spread * 2 - 1.1, frame,
                        rail="teak" if accent == "turquoise" else "ivory")
            for index in range(count):
                at = -spread + 1.35 + step * (index + .5)
                opening(m, depth, at, base + (.75 if gallery and floor else 1.26),
                        width, pitch * (.56 if arch else .64), frame,
                        shutter=accent if index % 2 == 0 else "", arch=arch)
                if floor and not gallery and face in (0, 1) and step > 3.6:
                    balcony(m, depth, at, base + .2, min(width + .46, step - .25), frame)
            if floor:
                block(m, "ivory", depth + .10, 0, .25, spread, base - .13, base + .1, frame)


def entry(m: Model, x: float, y: float, z: float, width: float, span: float,
          color: str, *, arch: bool = False) -> None:
    frame = translation(x, y)
    for i in range(4):
        block(m, "coping", span / 2 + i * .38, 0, span / 2 + .5, width / 2 + .3,
              .07, max(.22, z - i * .23), frame)
    opening(m, .06, 0, z, width * .56, 4.9, frame, arch=arch)
    awning(m, .34, 0, z + 6.31, span, width / 7, color, frame)
    for side in (-1, 1):
        at = side * width * .45
        m.frustum("coping", (span - .45, at), .29, .60, .48, .38, 10, frame)
        m.frustum("ivory", (span - .45, at), .60, z + 5.38, .27, .23, 10, frame)
        m.frustum("coping", (span - .45, at), z + 5.38, z + 5.60, .33, .37, 10, frame)


def swim(m: Model, x: float, y: float, hx: float, hy: float, *, z: float = 0,
         water_mat: str = "pool", deck: str = "court") -> None:
    cut = min(hx, hy) * .56
    court(m, x, y, hx + 1.75, hy + 1.75, deck, z + .035)
    outer = outline(x, y, hx + .54, hy + .54, cut + .23)
    inner = outline(x, y, hx, hy, cut)
    m.prism("turquoise", outer, z + .25, z + .48)
    m.prism(water_mat, inner, z + .47, z + .57)
    for a, b in zip(outer, (*outer[1:], outer[0])):
        m.beam("ivory", (*a, z + .66), (*b, z + .66), .37)
    for i in range(3):
        block(m, "aqua", x, y + hy - .32 - .49 * i, hx * (.45 - i * .075),
              .23, z + .58, z + .63 - i * .012)
    for side in (-1, 1):
        rail = [(x + 1 + side * .71, y - hy + off, z + h) for off, h in
                ((.65, .55), (.35, 1.66), (-.05, 2.15), (-.48, 2.13), (-.79, 1.73), (-1.12, .37))]
        for a, b in pairwise(rail):
            m.beam("steel", a, b, .14)


def loungers(m: Model, x: float, y: float, count: int, color: str, *, z: float = .27) -> None:
    for i in range(count):
        at = y + 2.36 * i
        for dx in (-1.40, 1.04):
            block(m, "teak", x + dx, at, .14, .69, z, z + .44)
        block(m, "ivory", x, at, 1.74, .62, z + .42, z + .59)
        block(m, color, x + .25, at, 1.40, .56, z + .59, z + .74)
        m.beam(color, (x - 1.08, at, z + .68), (x - 1.94, at, z + 1.71),
               .21, depth=1.08)
    for at in (y - 1.14, y + 2.36 * count - 1.18):
        m.frustum("teak", (x + .75, at), z, z + .71, .13, .13, 10)
        m.frustum("ivory", (x + .75, at), z + .71, z + .83, .53, .53, 12)


def pergola(m: Model, x: float, y: float, hx: float, hy: float, z: float,
            *, canopy: str = "") -> None:
    roof = z + 3.25
    for side in (-1, 1):
        px = x + side * hx
        for end in (-1, 1):
            py = y + end * hy
            block(m, "coping", px, py, .36, .36, z, z + .27)
            block(m, "teak", px, py, .19, .19, z + .23, roof)
        m.beam("teak", (px, y - hy - .36, roof), (px, y + hy + .36, roof), .28)
    for i in range(7):
        py = y + hy * (i / 3 - 1)
        m.beam("teak", (x - hx - .43, py, roof + .22), (x + hx + .43, py, roof + .22), .19)
    if canopy:
        for offset in (-.56, .56):
            block(m, canopy, x + offset * hx, y, hx * .2, hy, roof + .3, roof + .39)


def roof_vent(m: Model, x: float, y: float, z: float) -> None:
    block(m, "coping", x, y, 1.06, .77, z, z + .25)
    block(m, "steel", x, y, .85, .61, z + .23, z + 1.12)
    for i in range(3):
        sill = z + .43 + .19 * i
        block(m, "tin", x + .87, y, .06, .51, sill, sill + .055)
    block(m, "tin", x, y, .94, .69, z + 1.10, z + 1.23)


def fountain(m: Model, x: float, y: float, radius: float) -> None:
    m.frustum("coping", (x, y), .19, .72, radius, radius, 32)
    m.frustum("pool", (x, y), .71, .78, radius * .85, radius * .85, 32)
    m.frustum("coping", (x, y), .76, 2.07, .62, .42, 16)
    m.frustum("ivory", (x, y), 1.98, 2.35, .46, radius * .40, 20)
    m.frustum("pool", (x, y), 2.34, 2.39, radius * .34, radius * .34, 20)
    m.frustum("ivory", (x, y), 2.35, 3.02, .26, .15, 12)
    for k in range(8):
        a = k * math.tau / 8
        line = [(x + math.cos(a) * t * radius * .51, y + math.sin(a) * t * radius * .51,
                 2.91 - 2.09 * t + 2.8 * t * (1 - t)) for t in (0, .25, .5, .75, 1)]
        for one, two in pairwise(line):
            m.beam("aqua", one, two, .09)


def garden_villa(m: Model) -> None:
    rng = ground(m, 16, 32, 15)
    court(m, 6.7, 12, 7.45, 17.8, "deck")
    court(m, 5, -10, 9.9, 18.3, "court", z=.06)
    rooms(m, -2.6, -10, 8.3, 14, .65, 1, (4, 2), "stucco", 6.4, accent="turquoise")
    hip(m, -2.6, -10, 9.35, 15.2, 7.28, 4.65, "clay")
    entry(m, 5.8, -10, .45, 6.2, 3.8, "coral")
    block(m, "clay", -6.7, -17.3, .65, .64, 9, 13.3)
    block(m, "ridge", -6.7, -17.3, .87, .82, 13.3, 13.65)
    swim(m, 6.2, 22.3, 4.75, 5.0)
    loungers(m, 8.6, 13.3, 2, "coral")
    umbrella(m, 5.8, 11.0, "coral", .27)
    for x, y, radius in ((12, -24, 2.35), (10, -4, 1.64), (10, -17, 1.64),
                         (-9, 7, 2.65), (-9, 23, 2.9), (-9, 28, 2.20)):
        garden(m, x, y, radius, rng)
    tropical(m, rng, ((-7.6, 15, 12.0), (6.4, -25.1, 10.2)))
    pergola(m, -5.1, 26.0, 2.85, 2.36, .22, canopy="ivory")
    bench(m, -6.8, 25.1, math.pi / 2)
    for i in range(5):
        block(m, "coping", -2.2 + i * 1.04, 24.2, .36, .49, .05, .23)
    flower_box(m, 5.75, -18.65, 1.05, IDENTITY)
    lantern(m, 13.4, 1.2, 0)


def mansion(m: Model) -> None:
    rng = ground(m, 32, 32, 17)
    court(m, 18, -4.6, 12.45, 23.3)
    rooms(m, -7.5, -6.5, 13, 16.4, 1.22, 2, (5, 4), "cream", 6.5, gallery=True, arch=True)
    hip(m, -7.5, -6.5, 14.4, 18, 14.6, 6.6, "verdigris")
    for at in (-18.4, 5.1):
        block(m, "foundation", -10, at, .94, .85, 17.4, 21.5)
        block(m, "ivory", -10, at, 1.18, 1.09, 21.48, 21.86)
    block(m, "ivory", 4.8, -6.5, 3.5, 4.35, .7, 14.5)
    frame = translation(4.8, -6.5)
    for cy in (-3.45, 3.45):
        m.frustum("ivory", (4.8 + 3.7, -6.5 + cy), .89, 14.5, .53, .39, 14)
    opening(m, 3.5, 0, 8.2, 4.6, 4.2, frame, arch=True)
    hip(m, 4.8, -6.5, 4.8, 5.5, 14.67, 3.15, "verdigris")
    entry(m, 8.35, -6.5, .78, 8.15, 5.15, "aqua", arch=True)
    fountain(m, 22.1, -6.4, 4.65)
    for y in (-15.2, 2.4):
        for x in (16.8, 26.3):
            m.frustum("verdigris", (x, y), .26, .45, .77, .77, 12)
            m.frustum("coping", (x, y), .45, 1.12, .45, .75, 12)
            planting(m, x, y, .65, 1.10)
        m.beam("ivory", (18.1, y, .31), (25, y, .31), .20)
    m.frustum("verdigris", (4.8, -6.5), 17.64, 17.98, .58, .23, 12)
    m.frustum("gold", (4.8, -6.5), 17.97, 18.43, .23, .05, 10)
    for y in (-20.2, 6.8):
        bench(m, 23.2, y, math.pi / 2)
        lantern(m, 27, y + 1.9, .25)
    for x, y, radius in ((24.9, 20.5, 3.7), (17.7, 21.5, 2.55), (13.3, 22.4, 2.45),
                         (22.6, -25.4, 3.35), (-13.5, 21.4, 3.1), (-23.4, 24, 4.3)):
        garden(m, x, y, radius, rng, "purple")
    tropical(m, rng, ((7.9, 22.0, 17), (-24, 10.8, 15.0), (24.8, 24.7, 9.2), (16.7, -24, 12)))
    for y in (-23.5, 14):
        block(m, "teak", 19, y, 7.5, .13, .28, .39)
        for x in range(13, 26, 2):
            block(m, "coping", x, y + 1.0, .89, .57, .22, .28)


def holiday_villa(m: Model) -> None:
    rng = ground(m, 32, 32, 18)
    court(m, 5, 4, 23, 25, "court")
    rooms(m, -11.7, -5.7, 10.9, 16.6, .48, 2, (5, 3), "whitewash", 6.2)
    block(m, "ivory", -11.7, -5.7, 12, 17.7, 12.82, 13.58)
    terrace(m, outline(-11.7, -5.7, 11.42, 17.12, .55), 13.66)
    loungers(m, -6.1, -13.7, 3, "turquoise", z=13.75)
    rooms(m, 4.15, -13.2, 6.8, 8.7, .47, 1, (3, 2), "ochre", 6.2)
    block(m, "ivory", 4.15, -13.2, 7.85, 9.6, 6.66, 7.23)
    terrace(m, outline(4.15, -13.2, 7.34, 9.12, .55), 7.3)
    skylight(m, 4.15, -13.2, 2.5, 1.7, 7.39)
    for y in (17.4, 19.0, 20.6, 22.2):
        block(m, "ivory", -1.1, y, 1.35, .22, .27, .34)
    pergola(m, -1.1, 22.1, 2.35, 3.7, .24, canopy="ochre")
    swim(m, 14.75, 13.55, 9.1, 10.6, water_mat="lagoon", deck="deck")
    loungers(m, 16, -1.32, 3, "turquoise")
    umbrella(m, 23.9, -.55, "aqua", .27)
    for x in (-22.25, -12.3):
        for y in (3.1, 10.45):
            m.frustum("teak", (x, y), 13.7, 17.21, .28, .25, 10)
        m.beam("teak", (x, 2.85, 17.18), (x, 10.65, 17.18), .34)
    for y in (3.1, 10.45):
        m.beam("teak", (-22.65, y, 17.17), (-11.8, y, 17.17), .36)
    for i in range(9):
        x = -22.4 + i * 1.28
        m.beam("teak", (x, 2.45, 17.37), (x, 11.08, 17.37), .24)
    for x in (-21, -18.2, -15.4):
        block(m, "coping", x, -19.7, .78, .84, 13.71, 14.15)
        planting(m, x, -19.7, .66, 14.14)
        block(m, "teak", x, 1.0, .68, .61, 13.71, 14.21)
    for y in (-20.7, -18.75, -16.8, -14.85, -12.9, -10.95, -9, -7.05):
        block(m, "teak", 11.06, y, .17, .16, .57, 6.57)
    for x, y in ((24.9, -19.9), (15.5, -23), (-18.6, 19.8), (-12.9, 23.1), (-22.5, 24.6), (24.4, 25.9)):
        garden(m, x, y, 2.65, rng, "coral")
    tropical(m, rng, ((-12, 17.1, 15.4), (24.2, -15.2, 12.5), (-23.6, -23.8, 9.9)))
    entry(m, 11.01, -13.2, .57, 6.2, 3.3, "turquoise")


def sign(text: str, x: float, y: float, z: float, size: float, mat: str = "ivory") -> None:
    curve = bpy.data.curves.new(text, "FONT")
    assert isinstance(curve, bpy.types.TextCurve)
    curve.body = text
    curve.align_x = "CENTER"
    curve.size = size
    curve.extrude = .045
    curve.materials.append(MATERIALS[mat])
    obj = bpy.data.objects.new(text, curve)
    obj.location = (x, y, z)
    obj.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    scene = bpy.context.scene
    assert scene
    scene.collection.objects.link(obj)


def grand_hotel(m: Model) -> None:
    rng = ground(m, 48, 48, 38)
    court(m, 1, 0, 43.6, 42.5, "court")
    block(m, "foundation", -4, -9, 25.3, 31.5, 0, 1.12)
    rooms(m, -8, -9, 18, 30, 1.08, 3, (8, 5), "whitewash", 6.3)
    for y in (-32.8, 14.8):
        m.prism("whitewash", outline(-4, y, 16.1, 7, 4.2), 1.12, 27.6)
        for level in (4.9, 10.95, 16.96, 22.15, 26.1, 27.6):
            m.prism("ivory", outline(-4, y, 16.55, 7.42, 4.38), level, level + .33)
        for low in (5.85, 11.94, 17.75, 22.77):
            for dy in (-2.3, 0, 2.3):
                opening(m, 12.1, y + dy, low, 1.75, 2.86, IDENTITY)
        for side in (-1, 1):
            facing = translation(-4, y) @ Matrix.Rotation(side * math.pi / 2, 4, "Z")
            corner = translation(10, y + side * 4.9) @ Matrix.Rotation(side * math.pi / 4, 4, "Z")
            for sill in (2.17, 8.3, 14.25, 22.77):
                for at in (-9.32, -2.66, 4, 10.44):
                    opening(m, 7, side * at, sill, 2.52, 2.46, facing)
                opening(m, 0, 0, sill, 2.08, 2.46, corner)
        terrace(m, outline(-4, y, 14.42, 5.3, 3.16), 27.97, "turquoise")
        skylight(m, -3.9, y, 4.42, 1.46, 28.06)
        for x in (-12.7, 5.0):
            block(m, "coping", x, y, 1.7, .9, 28.06, 28.62)
            for dx in (-.88, 0, .88):
                planting(m, x + dx, y, .72, 28.61)
    for floor, (hx, hy) in enumerate(((13.9, 15.5), (11.0, 11.7), (8.0, 7.3), (5.0, 4.65))):
        bottom = 19.9 + floor * 4.6
        m.prism("deco-stucco", outline(-1.1, -9, hx, hy, 1.3), bottom, bottom + 4.65)
        m.prism("ivory", outline(-1.1, -9, hx + .27, hy + .27, 1.35), bottom + 4.42, bottom + 4.86)
        terrace(m, outline(-1.1, -9, hx - .22, hy - .22, 1.2), bottom + 4.9)
        m.prism("deco-blue", outline(-1.1, -9, hx + .07, hy + .07, 1.3),
                bottom + .37, bottom + .63)
        for j in range(-2, 3):
            opening(m, hx - 1.1, -9 + j * (hy - 1.6) / 3, bottom + .9,
                    min(hy / 4, 2.5), 2.64, IDENTITY)
        turn = translation(-1.1, -9) @ Matrix.Rotation(math.pi / 2, 4, "Z")
        for j in (-1, 0, 1):
            opening(m, hy, j * hx * .48, bottom + .9, min(hx / 4, 2.6), 2.62, turn)
    m.taper("whitewash", (6.1, -15.6, 5.2), (14.05, -2.4, 42.25), (1.0, .22))
    for j in range(-3, 4):
        offset = abs(j)
        y = -9 + j * 1.5
        top = 42.2 - .85 * offset
        block(m, "turquoise", 13.38 - offset * .73, y, .84, .42, 6.2, top)
        block(m, "gold", 14.15 - offset * .73, y, .10, .11, 7.45, top)
    block(m, "turquoise", 14.15, -9, .45, 6.2, 8.80, 11.93)
    sign("GRAND", 14.63, -9, 9.25, 2.63, "gold")
    entry(m, 10.15, -9, .98, 11.2, 6.0, "turquoise")
    fountain(m, 31.9, -9, 6.0)
    for y in (-25.8, 7.8):
        for x in (21.5, 38.1):
            m.frustum("bronze", (x, y), .24, 1.09, .75, .42, 8)
            m.frustum("ivory", (x, y), 1.08, 1.32, .44, .70, 8)
            planting(m, x, y, .67, 1.31)
    for y in (-32.8, 14.8):
        for x in (-18.0, 9.7):
            block(m, "turquoise", x, y, .52, 1.3, 28.06, 28.72)
            m.beam("gold", (x, y - 1.15, 28.77), (x, y + 1.15, 28.77), .18)
    for y in (-32.4, 15.4):
        bench(m, 28.5, y, math.pi / 2)
        lantern(m, 37.5, y, .23)
    for x, y, rad in ((24, -36, 3.9), (33, -37.5, 3.25), (27, 19.5, 4.0), (34, 23, 3.1),
                      (11, 29, 3.3), (-7.8, 28.3, 3.25), (-32.5, 29, 3.7)):
        garden(m, x, y, rad, rng)
    tropical(m, rng, ((24, -29.8, 14), (24, 17, 14), (-21, 33.5, 16), (34.8, 34.8, 12)))


def kings_hotel(m: Model) -> None:
    rng = ground(m, 48, 48, 39)
    court(m, 0, -1, 44.7, 43.8)
    cx, cy = 36.5, -4.3
    radius = 43.5
    start, stop = 2.34, 3.96
    wall_height = 43.15
    angles = [start + (stop-start)*i/36 for i in range(37)]

    def arc(a: float, r: float) -> tuple[float, float]:
        return cx+r*math.cos(a), cy+r*math.sin(a)

    def band(near: float, far: float) -> tuple[tuple[float, float], ...]:
        return tuple(arc(a, far) for a in angles) + tuple(arc(a, near) for a in reversed(angles))

    m.prism("kings-stucco", band(radius, radius+12.2), .77, wall_height)
    for z in (.85, 6.52, 12.48, 18.44, 24.4, 30.36, 36.32, wall_height-.49):
        m.prism("ivory", band(radius-.43, radius+12.48), z, z+.51)
    m.prism("ivory", band(radius-.58, radius+12.77), wall_height, wall_height+.69)
    m.prism("indigo", band(radius+.16, radius+11.91), wall_height+.68, wall_height+1.23)
    m.prism("coping", band(radius-.56, radius+.3), wall_height+.68, wall_height+1.13)
    for i in range(15):
        a = start + (stop-start)*(i+.5)/15
        x, y = arc(a, radius)
        frame = translation(x, y) @ Matrix.Rotation(a+math.pi, 4, "Z")
        block(m, "cream", .02, 2.25, .22, .20, 1.04, wall_height-.49, frame)
        for floor in range(7):
            h = 1.73 + 5.96*floor
            opening(m, .05, 0, h, 3.25, 3.77, frame)
            if floor in (2, 4, 6):
                balcony(m, .19, 0, h-.27, 3.59, frame, rail="bronze", depth=.68)
        x, y = arc(a, radius+12.2)
        frame = translation(x, y) @ Matrix.Rotation(a, 4, "Z")
        for floor in range(7):
            opening(m, .02, 0, 1.86+5.96*floor, 3.07, 3.51, frame)
    for y in (-31.8, 25.5):
        rooms(m, -.8, y, 7.55, 6.0, 1.0, 7, (2, 2), "cream", 5.92,
              arch=False, accent="turquoise")
        block(m, "ivory", -.8, y, 8.02, 6.49, 42.43, 43.25)
        hip(m, -.8, y, 7.96, 6.52, 43.23, 3.75, "indigo", cap=3.41)
        m.frustum("gold", (-.8, y), 46.98, 47.79, .24, .13, 12)
    for i in range(5):
        a = start + (stop - start) * (i + 1) / 6
        x, y = arc(a, radius + 6.3)
        roof_vent(m, x, y, wall_height + 1.23)
    for y in (-27.9, 21.6):
        pergola(m, 37.6, y, 3.25, 2.65, .24, canopy="indigo")
    entry(m, 7.25, -31.8, .72, 10.1, 6.6, "indigo")
    block(m, "teak", 7.47, -31.8, .20, 5.48, 8.05, 10.23)
    sign("KINGS HOTEL", 7.69, -31.8, 8.49, 1.47)
    swim(m, 19.8, -4.8, 11.6, 21.7, deck="court")
    loungers(m, 32.4, -19.3, 7, "indigo")
    for y in (-20.4, -5.8, 8.7):
        umbrella(m, 37.4, y, "indigo", .26)
    for x, y in ((-32, -37.5), (13.1, -34.9), (28.8, -30.5), (-24.1, 35.8),
                 (15.1, 31.6), (26.8, 25.6), (37.9, 23.2)):
        garden(m, x, y, 3.27, rng, "purple")
    tropical(m, rng, ((15.2, 30.2, 16.3), (28.3, -32.3, 13), (-21, 34.1, 13.4)))
    bench(m, 29.8, 20.7, 0)


def budget_inn(m: Model) -> None:
    rng = ground(m, 32, 32, 54)
    court(m, 2.5, 4.3, 25.7, 24, "asphalt")
    rooms(m, -8.8, -3.2, 11.7, 15.9, .57, 6, (6, 5), "mint", 5.25)
    block(m, "coping", -8.8, -3.2, 12.46, 16.70, 32.20, 32.91)
    hip(m, -8.8, -3.2, 12.52, 16.83, 32.86, 2.46, "oxidized-roof", cap=7.5)
    for y in (-10.4, 4.0):
        roof_vent(m, -8.8, y, 35.31)
    for face in (0, math.pi/2):
        turn = translation(-8.8, -3.2) @ Matrix.Rotation(face, 4, "Z")
        wall, spread = (15.9, 11.7) if face else (11.7, 15.9)
        for offset in (-.92, .92):
            block(m, "cream", wall+.17, offset*(spread-1.45), .16, .35, .8, 32.12, turn)
    block(m, "coral", 3.59, -3.2, .35, 4.84, 31.38, 33.15)
    sign("BUDGET INN", 3.98, -3.2, 31.83, 1.18)
    rooms(m, 7.6, -17.8, 9.35, 6.8, .52, 1, (2, 3), "blush", 5.7)
    block(m, "ivory", 7.6, -17.8, 10.15, 7.54, 6.18, 6.88)
    block(m, "tin", 7.6, -17.8, 9.78, 7.16, 6.88, 7.0)
    for i in range(7):
        x = -1.5 + i * 2.7
        m.beam("tin", (x, -24.85, 7.07), (x, -10.75, 7.07), .105)
    entry(m, 16.98, -17.8, .47, 6.8, 3.1, "coral")
    for i in range(4):
        y = -7.2 + i * 5.2
        block(m, "ivory", 19.5, y, 4.3, .09, .24, .31)
        block(m, "golden", 23.76, y + 2.02, .34, .83, .27, .44)
    for x, y, color in ((20.1, -4.7, "coral"), (20.1, 5.7, "turquoise")):
        block(m, "bronze", x, y, 2.62, 1.32, .35, 1.24)
        m.taper(color, (x - 2.57, y - 1.25, .73), (x + 2.57, y + 1.25, 1.54), (.96, .85))
        m.taper("sea", (x - 1.19, y - 1.14, 1.51), (x + 1.13, y + 1.14, 2.28), (.72, .9))
        block(m, color, x - .06, y, .83, 1.0, 2.22, 2.37)
        for side in (-1, 1):
            for dy in (-.75, .75):
                block(m, "ivory", x + side * 2.58, y + dy, .09, .26, 1.02, 1.31)
    for x in (8.0, 11.3, 14.6):
        block(m, "coping", x, -15.6, .82, .64, 7.09, 7.42)
        m.taper("mint", (x - .73, -16.16, 7.42), (x + .73, -15.04, 7.93), (.83, .60))
    swim(m, -4.15, 22.1, 8.65, 4.65)
    loungers(m, 7.9, 20.2, 3, "coral")
    umbrella(m, 5.8, 18, "coral", .25)
    for x, y in ((27.2, -21.75), (23.4, 18.3), (-23.5, 21.5), (-23.9, -24.6), (12.7, 25.3)):
        garden(m, x, y, 2.4, rng, "coral")
    tropical(m, rng, ((16.9, 22.0, 12), (-21.2, 23.6, 13), (21.4, -25.3, 8.5)))
    for y in (14.6, 22.6):
        lantern(m, 27.7, y, 0)
    for y in (-5.4, 4.6):
        m.frustum("steel", (17.3, y), 0, 7.44, .21, .17, 10)
    block(m, "coral", 17.3, -.40, .40, 5.4, 5.25, 8.35)
    block(m, "mint", 17.7, -.40, .11, 5.18, 5.46, 8.14)
    sign("BUDGET INN", 17.84, -.40, 6.18, 1.37, "teak")


def paradise_hotel(m: Model) -> None:
    rng = ground(m, 48, 48, 55)
    court(m, 4.7, 1.5, 39.9, 39.4, "deck")
    rooms(m, -5.5, -6.3, 26.1, 28.3, .84, 2, (8, 8), "paradise", 6.25,
          gallery=True, accent="turquoise")
    terrace(m, outline(-5.5, -6.3, 26.55, 28.75, .55), 13.45, "bronze")
    rooms(m, -11.2, -11.45, 20.4, 23.15, 13.40, 2, (6, 7), "blush", 6.1,
          gallery=True, accent="turquoise")
    terrace(m, outline(-11.2, -11.45, 20.85, 23.59, .55), 25.76, "bronze")
    rooms(m, -15.18, -14.9, 16.42, 19.7, 25.72, 2, (6, 5), "paradise", 6.05,
          gallery=False, accent="turquoise")
    terrace(m, outline(-15.18, -14.9, 16.85, 20.12, .58), 38.0, "bronze")
    swim(m, -16.9, -15.5, 12.65, 16.0, z=38.08, water_mat="rooftop-water", deck="ivory")
    for x, y, width in ((-24.3, -20, 3.4), (-15.5, -23.3, 4.4), (-12.3, -9.4, 5.0)):
        block(m, "aqua", x, y, width * .5, .10, 38.656, 38.68)
        block(m, "aqua", x + 1.5, y + .6, width * .31, .10, 38.656, 38.68)
    loungers(m, -1.55, -26.5, 5, "coral", z=38.24)
    umbrella(m, -2.2, -.25, "coral", 38.24)
    pergola(m, 13.6, -6.8, 2.1, 4.38, 13.57, canopy="coral")
    pergola(m, 2.73, -7.5, 2.0, 4.1, 25.87, canopy="ivory")
    for y in (-29.9, 1.2):
        m.frustum("coping", (-5.1, y), 38.14, 38.76, .81, .89, 14)
        planting(m, -5.1, y, .73, 38.75)
    for x,y,z in ((16.6,-27.6,13.45),(16.6,12.8,13.45),(5.2,-18.5,25.75),(5.25,6.6,25.75),
                  (-29.65,-32.0,38.1),(-29.65,1.85,38.1)):
        block(m, "coping", x, y, .95, 1.67, z, z+.37)
        for offset in (-.95,.95):
            planting(m, x, y+offset, .71, z+.36)
    entry(m, 20.65, -10.0, .58, 11.7, 5.55, "coral")
    block(m, "teak", 20.84, -10.0, .23, 6.75, 8.04, 10.29)
    sign("PARADISE", 21.09, -10.0, 8.64, 1.57)
    fountain(m, 29.8, 12.65, 5.20)
    swim(m, 19.35, 32.1, 9.2, 6.6, water_mat="lagoon", deck="deck")
    loungers(m, 32.86, 24.9, 5, "turquoise")
    for x,y in ((35.1,-21.8),(28.3,32.9),(8.7,32.35)):
        umbrella(m, x, y, "turquoise", .26)
    for x,y,rad in ((17.4,-35.8,3.4),(29.5,-33.5,3.68),(38.2,-26.2,3.31),
                    (-11.2,28.9,3.35),(-23,27.6,4.55),(-30,19,4.15),(33.4,36.1,3.3)):
        garden(m, x, y, rad, rng, "coral")
    tropical(m, rng, ((-14, 26, 18.5), (-29, 31.5, 15), (18.6, -35.15, 16),
                      (34.7, -28.6, 13.1), (37.3, 34.2, 11.5)))


def winter_garden(m: Model, x: float, y: float, hx: float, hy: float, z: float) -> None:
    block(m, "ivory", x, y, hx+.4, hy+.42, z-.06, z+.42)
    angles = [i*math.pi/14 for i in range(15)]
    bows = [(x+hx*math.cos(a), z+.40+8.40*math.sin(a)) for a in angles]
    for j,(a,b) in enumerate(pairwise(bows)):
        for i in range(4):
            lo,hi=y-hy+2*hy*i/4,y-hy+2*hy*(i+1)/4
            m.solid("winter-glass" if (i+j)%4 else "winter-glass-deep",
                    ((a[0],lo,a[1]),(b[0],lo,b[1]),(b[0],hi,b[1]),(a[0],hi,a[1])),
                    ((0,1,2,3),), part="winter-glass-"+str((i+j)%4))
        for i in range(5):
            y0=y-hy+2*hy*i/4
            m.beam("ivory", (a[0],y0,a[1]+.06), (b[0],y0,b[1]+.06), .22)
        if j%2==0:
            m.beam("ivory", (a[0],y-hy,a[1]+.08), (a[0],y+hy,a[1]+.08), .20)
    for end in (-1,1):
        y0=y+end*hy
        boundary=tuple((px,y0,pz) for px,pz in bows)
        m.solid("winter-glass-deep", boundary, (tuple(range(len(boundary))),))
        for i in range(-3,4):
            x0=x+hx*i/4
            z0=z+.38+8.4*math.sqrt(1-(i/4)**2)
            m.beam("ivory", (x0,y0,z+.38), (x0,y0,z0), .19)


def queen_resort(m: Model) -> None:
    rng = ground(m, 64, 64, 56)
    court(m, 0, 0, 58, 58)
    rooms(m, -24, -12.4, 22.3, 33, 1.05, 4, (8, 5), "cream", 7.0, gallery=True, arch=True)
    terrace(m, outline(-24, -12.4, 23, 33.75, .55), 29.25, "rose")
    rooms(m, -25.6, -12.4, 18.35, 24.05, 29.28, 3, (6, 5), "whitewash", 6.7,
          gallery=True, accent="turquoise", arch=True)
    terrace(m, outline(-25.6, -12.4, 18.93, 24.63, .55), 49.53, "bronze")
    for y in (-24.77, -.03):
        winter_garden(m, -25.6, y, 16.85, 10.88, 49.61)
    for y in (-38.5, 14.15):
        rooms(m, -7.9, y, 14.4, 10.4, .91, 5, (3, 4), "whitewash", 6.82, arch=True)
        hip(m, -7.9, y, 15.2, 11.35, 35.31, 6.8, "rose", cap=4.15)
        m.frustum("gold", (-7.9, y), 42.03, 43.52, .27, .12, 12)
    rooms(m, -2.75, -12.4, 9.25, 10.0, .94, 4, (3, 2), "blush", 7.32, arch=True)
    x, y, base, radius, height = -4, -12.4, 30.3, 8.45, 13.4
    dome = ((0, 1), (.12, .99), (.37, .95), (.65, .75), (.81, .49), (.92, .25), (1, .08))
    m.frustum("ivory", (x, y), base, base + .76, radius + .42, radius + .34, 32)
    for (lo, r0), (hi, r1) in pairwise(dome):
        m.frustum("rose", (x, y), base + .76 + lo * height, base + .76 + hi * height,
                  radius * r0, radius * r1, 32)
    m.frustum("gold", (x, y), base + height + .76, base + height + 3.15, .45, .16, 16)
    for j in range(16):
        a = j * math.tau / 16
        rib = [(x + radius * r * math.cos(a), y + radius * r * math.sin(a),
                base + .81 + h * height) for h, r in dome]
        for first, second in pairwise(rib):
            m.beam("ridge", first, second, .125)
    entry(m, 6.57, -12.4, .88, 13.8, 6.1, "rose")
    block(m, "ivory", 6.84, -12.4, .25, 7.38, 8.43, 10.73)
    sign("QUEEN'S", 7.12, -12.4, 8.89, 2.08, "gold")
    for x, y in ((9.4, 36.4), (36.4, -36.4)):
        rooms(m, x, y, 8.7, 7.5, .63, 1, (2, 2), "cream", 5.7, arch=True)
        hip(m, x, y, 9.55, 8.2, 6.55, 4.18, "rose")
    fountain(m, 25.4, -14.4, 6.85)
    for x, y in ((32.0, 1.55), (50.8, -26.8)):
        pergola(m, x, y, 3.65, 2.48, .25, canopy="rose")
        bench(m, x, y + .88, 0)
    for x, y in ((18.5, -21.8), (18.5, -6.9), (32.3, -21.8), (32.3, -6.9)):
        m.frustum("ivory", (x, y), .24, .61, .9, .9, 12)
        m.frustum("rose", (x, y), .60, 1.36, .47, .73, 12)
        planting(m, x, y, .69, 1.35)
    swim(m, 38.3, 25.4, 13.65, 19.8, water_mat="lagoon", deck="deck")
    swim(m, 52.5, -11.2, 5.5, 7.2, water_mat="lagoon", deck="deck")
    loungers(m, 20.3, 13.9, 10, "rose")
    for x, y in ((17.8, 14.6), (17.8, 25.1), (17.8, 36.9), (46.5, 50), (55.2, -23)):
        umbrella(m, x, y, "rose", .24)
    for x, y, scale in ((24.2, -40.7, 3.8), (14.8, -32.9, 3.8), (37.1, -22.4, 3.4),
                        (30.2, 1.3, 3.8), (54, 53, 4.0), (-7.7, 40.1, 4.1), (-21, 35, 4.2),
                        (-32.8, 42.4, 4.0), (-48.4, 32.3, 4.8), (-43.9, 50.3, 3.3), (11.4, 53, 4.2)):
        garden(m, x, y, scale, rng)
    tropical(m, rng, ((-15.8, 39.6, 20.4), (13.8, -40, 17.5), (26.3, -1, 14.2),
                      (-31, 43.2, 17), (52.7, 53.1, 12), (48.4, -36.4, 13.8)))
    for x, y in ((17.9, -25.4), (21.2, -23), (30.2, -1.5), (20.2, .2), (10.3, 49.3)):
        lantern(m, x, y, 0)


def frame(kind: Callable[[Model], None], width: int, turn: int, destination: Path, *,
          threads: int = 10, samples: int | None = None) -> None:
    scene = sprite_scene(128, 128, 64)
    assert scene.camera
    camera = scene.camera.data
    assert isinstance(camera, bpy.types.Camera)
    scene.render.threads = threads
    scene.render.resolution_x = scene.render.resolution_y = CELL
    cycles = scene.cycles  # ty: ignore[missing-attribute]  # Registered by Cycles.
    cycles.samples = samples if samples is not None else (20 if kind is queen_resort else 32)
    cycles.adaptive_threshold = .06 if kind is queen_resort else .045
    cycles.max_bounces = 4
    palette()
    resort_materials(scene)
    sun = bpy.data.lights["sun"]
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 3.2
    palm_materials()
    for mat, color, options in (
        ("foundation", "#ab9563", {"blocks": .76}),
        ("court", "#d8bc8c", {"blocks": 2.1, "vary": .21}),
        ("soil", "#51422b", {"grain": 2.9}),
        ("cream", "#efd3a1", {"grain": 2.1, "blocks": .86}),
        ("whitewash", "#f1e5d0", {"grain": 2.1, "vary": .22}),
        ("ochre", "#eaa75c", {"grain": 1.9, "blocks": 1.15}),
        ("mint", "#77bbaa", {"grain": 1.8, "bands": .62}),
        ("blush", "#eda88e", {"grain": 1.8, "vary": .22}),
        ("paradise", "#d1ac7b", {"grain": 2, "bands": .58}),
        ("verdigris", "#237e70", {"grain": 2.2, "metal": .15}),
        ("indigo", "#375376", {"grain": 2.2, "metal": .15}),
        ("rose", "#b85159", {"grain": 2.2}),
        ("ridge", "#cc965b", {"grain": 2, "metal": .2}),
        ("winter-glass", "#168fd4", {"rough": .29, "metal": .18, "grain": 3.8}),
        ("winter-glass-deep", "#2463a6", {"rough": .33, "metal": .15, "grain": 3.5}),
        ("deco-stucco", "#f5d9b7", {"grain": 2.1, "vary": .14}),
        ("deco-blue", "#74b9c7", {"grain": 1.8}),
        ("kings-stucco", "#edc38a", {"grain": 1.9, "blocks": 1.15}),
        ("oxidized-roof", "#8c5a40", {"grain": 2.4, "metal": .15}),
        ("tin", "#688294", {"grain": 2.4, "metal": .46}),
        ("purple", "#c343aa", {"glow": .09}),
        ("asphalt", "#827b76", {"grain": 3.1, "vary": .22}),
        ("steel", "#91bfcb", {"rough": .25, "metal": .75}),
    ):
        material(mat, color, **options)
    water("lagoon", "#04a7b0", .5)
    water("rooftop-water", "#008ed1", .33)
    model = Model()
    kind(model)
    objects = model.finish({"coping": .08, "court": .09, "whitewash": .10, "cream": .08,
                            "ochre": .10, "blush": .12, "ivory": .055})
    for obj in objects.values():
        obj.rotation_euler.z = turn * math.pi / 2
        for mod in obj.modifiers:
            assert isinstance(mod, bpy.types.BevelModifier)
            mod.segments = 3
    camera.ortho_scale = width * PIXEL * CELL / (CELL - 2 * MARGIN)
    camera.shift_y = .075
    raw = destination.with_name(destination.stem + "-render.png")
    render_frame(raw)
    alpha = subprocess.check_output(
        ["magick", str(raw), "-alpha", "extract", "-format", "%@", "info:"], text=True
    )
    dimensions, left, top = alpha.split("+")
    w, h = (int(value) for value in dimensions.split("x"))
    assert 0 < h <= w <= CELL - 50, alpha
    assert min(int(left), int(top), CELL - int(left) - w, CELL - int(top) - h) > 0, alpha
    subprocess.run(["magick", str(raw), "-crop", alpha, "+repage", "-background", "none", "-gravity",
                    "center", "-extent", f"{CELL}x{CELL}", str(destination)], check=True)


# Row-major order follows the native kind IDs.
LOTS = (
    (15, garden_villa, 96, 0), (16, garden_villa, 96, 1), (17, mansion, 128, 0),
    (18, holiday_villa, 128, 0), (38, grand_hotel, 192, 0), (39, kings_hotel, 192, 0),
    (54, budget_inn, 128, 0), (55, paradise_hotel, 192, 0), (56, queen_resort, 256, 0),
)


def main() -> None:
    with TemporaryDirectory(prefix="island-lodgings-") as tmp:
        frames = []
        for ident, kind, width, turn in LOTS:
            dest = Path(tmp) / f"{ident}.png"
            frame(kind, width, turn, dest)
            frames.append(str(dest))
        save_sheet(frames, 3, ROOT / "art/island-lodgings.webp")


if __name__ == "__main__":
    main()
