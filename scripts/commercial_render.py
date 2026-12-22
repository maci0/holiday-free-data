"""Render the dining and shop sheets with Blender in commercial_art slot order."""

import math
import sys
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, umbrella
from landmark_render import (
    IDENTITY,
    MATERIALS,
    ROOT,
    Model,
    material,
    planting,
    render_frame,
    save_sheet,
    sculpted_tube,
    socket,
    sphere,
)

DINING = (3, 4, 5, 19, 20, 25, 61, 71)
SHOPS = (21, 22, 57, 59, 63)
SIDE = Matrix.Rotation(math.pi / 2, 4, "Z")


def flowerpot(m: Model, x: float, y: float, z: float = 0) -> None:
    m.frustum("clay", (x, y), z, z + 1.6, 0.77, 1.18)
    m.frustum("brick", (x, y), z + 1.35, z + 1.78, 1.26, 1.26)
    for h, r in ((.18, .86), (1.26, 1.14), (1.73, 1.28)):
        m.frustum("gold", (x, y), z+h-.04, z+h+.04, r, r, 32)
    planting(m, x, y, 1.38, z + 1.65)
    for i in range(9):
        a = 2.4 * i
        r = 1.18 - i * 0.08
        sphere(
            m,
            "rose" if i % 3 else "pink",
            (x + r * math.sin(a), y + r * math.cos(a), z + 2.43 + 0.13 * i),
            (0.38, 0.37, 0.34),
            IDENTITY,
        )


def awning(m: Model, x: float, w: float, z: float, color: str, count: int = 9) -> None:
    pitch = 2 * w / count
    for i in range(count):
        mat = "canvas-ivory" if i % 2 else "canvas-" + color
        vertices = []
        for row in range(13):
            u = min(row, 10) / 10
            for column in range(9):
                v = column / 8
                fold = math.sin(math.pi * v)
                drop = (row - 10) / 2 * (0.34 + 0.61 * fold) if row > 10 else 0
                vertices.append((x - .12 + 4.45 * u - drop * .08, -w + (i + v) * pitch,
                                 z - 1.65 * u - .38 * math.sin(math.pi * u) * fold - drop))
        faces = [(j, j + 1, j + 10, j + 9) for j in range(108) if j % 9 < 8]
        m.solid(mat, vertices, faces, smooth=True, part="cloth-" + mat)
        m.beam("coping", (x, -w+i*pitch, z+.08), (x+4.28, -w+i*pitch, z-1.55), .055)
    for sign in (-1, 1):
        m.beam("bronze", (x, sign * (w - 0.28), z - 4.25), (x + 4.17, sign * (w - 0.28), z - 1.84), 0.18)


def window(m: Model, x: float, y: float, z: float, w: float, h: float, frame: str, t=IDENTITY) -> None:
    m.box("glass", (x, y - w, z), (x + 0.16, y + w, z + h), t)
    for j in (-1, 0):
        for delta, width in ((.14, .064), (.26, .038)):
            u = y+w*(j+delta)
            m.beam("glint", (x+.164, u, z+.16*h), (x+.164, u+.51*w, z+.62*h), width, t)
        for i in range(4):
            v = z+h*(.74+.066*i)
            m.box("teak", (x+.13, y+j*w, v), (x+.24, y+(j+1)*w, v+.072), t)
    for j in (-1, 0, 1):
        u = y + j * w
        m.box(frame, (x + 0.12, u - 0.12, z), (x + 0.43, u + 0.12, z + h), t)
        m.box("bronze", (x + .12, u - .2, z + .16), (x + .23, u + .2, z + .7 * h), t)
    for v in (z, z + h * 0.7, z + h):
        m.box(frame, (x + 0.12, y - w - 0.13, v - 0.14), (x + 0.43, y + w + 0.13, v + 0.14), t)
    m.box("ivory", (x + 0.04, y - w - 0.3, z - 0.32), (x + 0.78, y + w + 0.3, z), t)


def tiles(m: Model, cx: float, z: float, d: int, w: int, mat: str) -> None:
    m.prism(
        "sandstone",
        [(cx - d + 0.91, z - 0.3), (cx + d - 0.91, z - 0.3), (cx, z + d * 0.6)],
        -w + 1,
        w - 1,
        Matrix.Rotation(math.pi / 2, 4, "X"),
    )
    for side in (-1, 1):
        for row in range(d):
            x = cx + side * row
            h = z + 0.6 * (d - row)
            m.beam(mat, (x, 0, h), (x + side * 1.09, 0, h - 0.74), w * 2, depth=0.37)
            for y in range(-w, w + 1):
                curve = []
                for course in range(5):
                    u = course / 4
                    for i in range(17):
                        angle = math.pi*i/16
                        curve.append((x + side * 1.14 * u, y + (.22 + .055*u)*math.cos(angle),
                                      h + .19 - .67*u + (.24 + .09*u**3)*math.sin(angle)))
                faces: list[tuple[int, ...]] = [(k, k+1, k+18, k+17) for k in range(68) if k % 17 < 16]
                faces.append(tuple(range(68, 85)))
                shade = mat + "-fired" if (19*y + 7*row + side) % 9 < 3 else mat
                m.solid(shade, curve, faces, smooth=True, part="pantiles-"+shade)
    m.box(mat, (cx - 0.4, -w - 0.28, z + 0.6 * d), (cx + 0.4, w + 0.28, z + 0.6 * d + 0.53))


def table(m: Model, x: float, y: float) -> None:
    m.frustum("bronze", (x, y), 0, 2.5, 0.21, 0.16)
    m.frustum("ivory", (x, y), 2.4, 2.73, 1.66, 1.66, 48)
    for side in (-1, 1):
        u = y + side * 2.3
        m.frustum("teak", (x, u), 1.28, 1.61, 0.9, 0.88)
        for dx in (-0.52, 0.52):
            for dy in (-0.52, 0.52):
                end = 3.2 if side * dy > 0 else 1.32
                m.frustum("teak", (x + dx, u + dy), 0, end, 0.11, 0.09, 12)
        m.box("teak", (x - 0.74, u + side * 0.52 - 0.11, 2.45), (x + 0.74, u + side * 0.52 + 0.11, 3.25))
        m.frustum("ivory", (x + 0.5, y + side), 2.73, 3.21, 0.19, 0.27)
        m.frustum("teak", (x+.5, y+side), 3.21, 3.225, .195, .195)
        m.frustum("ivory", (x-.4, y+side*.89), 2.73, 2.84, .46, .55)
        m.frustum("gold", (x-.4, y+side*.89), 2.84, 2.87, .49, .49)
        m.frustum("ivory", (x-.4, y+side*.89), 2.87, 2.89, .43, .43)
    m.frustum("clay", (x, y), 2.73, 3.47, 0.28, 0.23)
    sphere(m, "rose", (x, y, 3.57), (0.52, 0.5, 0.38), IDENTITY)


def counter(m: Model, x: float, color: str, top: float = 4) -> None:
    m.box(color, (x - 2.9, -6.3, 0), (x, 6.3, top))
    for y in range(-6, 7):
        m.box("sandstone", (x, y - 0.47, 0.38), (x + 0.16, y + 0.47, top - 0.38))
    m.box("teak", (x - 3.1, -6.55, top - 0.14), (x + 0.62, 6.55, top + 0.33))


def kiosk(m: Model, kind: int) -> None:
    ice = kind == 3
    wood = "pink" if ice else "teak"
    m.box("ivory" if ice else "fort", (-7, -7, 0), (5, 7, 3.8))
    m.box("ivory" if ice else "granite", (-7, -7, 3.8), (-6, 7, 10.5))
    for y in (-6.5, 6.5):
        for x in (-6.5, 4.5):
            m.box(wood, (x - 0.47, y - 0.47, 0.1), (x + 0.47, y + 0.47, 11.65))
            m.frustum("gold", (x, y), 10.68, 11.23, 0.8, 0.79)
            sphere(m, "gold", (x, y, 11.8), (0.58,) * 3, IDENTITY)
        m.box(wood, (-7, y - 0.65, 3.6), (5, y + 0.65, 4.22))
    m.taper("rose" if ice else "orange", (-8, -8, 10.6), (5, 8, 14.45), (0.48, 0.72))
    if not ice:
        for y in range(-7, 8, 2):
            m.beam("copper", (4.96, y, 10.72), (1.67, y * .72, 14.55), .16)
        m.box("bronze", (-5.5, 1.16, 13.8), (-2.65, 3.9, 15.16))
        m.box("graphite", (-5.03, 1.65, 15), (-3.15, 3.4, 18.02))
        m.taper("copper", (-5.46, 1.22, 18), (-2.7, 3.82, 18.74), (.65, .66))
        m.taper("copper", (2.05, -4.43, 7.08), (6.15, 4.43, 10.98), (.56, .56))
        m.box("bronze", (1.98, -4.49, 6.84), (6.24, 4.49, 7.16))
    for side in (-1, 1):
        m.beam("gold", (-8, side * 8, 10.68), (-4.62, side * 5.76, 14.55), 0.21)
        m.beam("gold", (5, side * 8, 10.68), (1.62, side * 5.76, 14.55), 0.21)
        for i in range(-6, 6):
            y = side * 7.14
            m.box(wood, (i, y - 0.13, 0.29), (i + 0.11, y + 0.13, 3.67))
        m.box(wood, (-6.19, side * 7.04 - 0.2, 0.12), (5.12, side * 7.04 + 0.2, 0.6))
    m.box(wood, (-8, 7.86, 10.41), (5, 8.12, 10.84))
    m.box(wood, (-8, -8.12, 10.41), (5, -7.86, 10.84))
    for i in range(3):
        x = -4.3 + i * 2.21
        m.frustum("blue" if ice else "leaf", (x, 6.41), 4.23, 5.78, 0.57, 0.51)
        m.frustum("ivory", (x, 6.41), 5.8, 6.19, 0.47, 0.22)
        m.frustum("gold", (x, 6.41), 6.17, 6.49, 0.21, 0.21)
    counter(m, 6.5, wood)
    flowerpot(m, 6.4, 8.35)
    for x in (-5.2, -3.4, -1.6, .2, 2):
        m.beam(wood, (x, 7.17, 4.52), (x, 7.17, 9.94), .18)
    m.box(wood, (-5.85, 7.05, 9.48), (2.72, 7.36, 9.93))
    if ice:
        flowerpot(m, 6.4, -8.35)
        awning(m, 4.4, 7.83, 11.2, "rose")
        m.box("porcelain", (5.16, -5.84, .21), (6.87, 5.84, 3.88))
        m.box("mint-enamel", (6.76, -5.65, .64), (7.07, 5.65, 3.48))
        m.box("ice-glass", (4.91, -5.76, 3.82), (6.94, 5.76, 4.2))
        for y in range(-5, 6, 2):
            m.box("porcelain", (7.04, y-.09, .66), (7.12, y+.09, 3.44))
        for y in (-3.7, 0, 3.7):
            m.box("porcelain", (7.03, y-1.09, 1.49), (7.17, y+1.09, 2.61))
            m.box("rose", (7.16, y-.8, 1.73), (7.21, y+.8, 2.37))
        for z in (1.08, 1.92, 2.76):
            m.box("rose", (-7.02, 7.12, z), (-5.68, 7.22, z+.2))
        for x in (-4.5, -2.7, -.9, .9, 2.7):
            m.box("mint-enamel", (x-.65, 7.17, 1.13), (x+.65, 7.29, 2.68))
            sphere(m, "porcelain", (x, 7.30, 1.91), (.31, .1, .39), IDENTITY)
        m.frustum("teak", (1, 0), 13.7, 18.9, 0.4, 2.12)
        for i in range(3):
            sphere(m, ("rose", "pink", "ivory")[i], (1, i * 1.65 - 1.65, 19.15), (1.65,) * 3, IDENTITY)
        sphere(m, "pink", (1, 0, 20.93), (2.1,) * 3, IDENTITY)
        for y, mat in enumerate(("rose", "mango", "ivory", "leaf", "pink")):
            sphere(m, mat, (5.29, y * 2.39 - 4.78, 4.33), (1.1, 1.15, 0.95), IDENTITY)
        for z in (6.6, 8.8):
            m.box("ivory", (-6, -6, z), (-4, 6, z + 0.21))
            for y in range(-5, 6, 2):
                m.frustum("mango" if y % 4 == 1 else "rose", (-5, y), z + 0.23, z + 1.55, 0.59, 0.5)
    else:
        m.box("graphite", (-4.15, 7.3, 7.38), (.23, 7.74, 10.5))
        m.box("copper", (-3.92, 7.74, 7.62), (0, 7.84, 10.29))
        m.box("graphite", (-3.75, 7.84, 7.81), (-.17, 7.95, 10.10))
        sphere(m, "deck", (-2, 7.99, 8.78), (1.63, .38, .61), IDENTITY)
        sphere(m, "brick", (-2, 8.22, 9.12), (1.50, .31, .38), IDENTITY)
        sculpted_tube(m, "mango", [
            ((-3.14 + i * .28, 8.53, 9.15 + .15 * math.sin(i * 2.3)), .078, .078)
            for i in range(9)
        ])
        m.box("bronze", (3.5, -4, 4.3), (6.5, 4, 4.55))
        for i in range(-9, 10):
            y = 0.41 * i
            m.box("slate", (3.54, y, 4.52), (6.5, y + 0.18, 4.71))
            if i % 3 == 0:
                sphere(m, "brick", (5, y, 4.94), (1.18, 0.4, 0.4), IDENTITY)
        for y in (-5.5, -4.64, 4.64, 5.5):
            m.frustum("mango" if y > 0 else "red", (5, y), 4.28, 5.45, 0.39, 0.36)
            m.frustum("ivory", (5, y), 5.43, 5.9, 0.3, 0.11)
        for y in (-4, 0, 4):
            m.box("bronze", (-6.1, y - 0.15, 7), (-5.6, y + 0.15, 10.7))
            sphere(m, "bronze", (-5.72, y, 6.73), (0.3, 1.23, 1.23), IDENTITY)
        m.frustum("teak", (7.4, -7.7), 0, 3.56, 1.51, 1.37, 16, smooth=False)
        for z in (0.57, 2.75):
            m.frustum("bronze", (7.4, -7.7), z, z + 0.34, 1.54, 1.54)
        for x in (-4.98, -2.74, -.5, 1.74):
            m.beam("copper", (x, 7.26, 6.35), (x, 7.28, 7.84), .12)
            sphere(m, "lamp", (x, 7.33, 6.35), (.24, .19, .28), IDENTITY)


def cocktail_bar(m: Model) -> None:
    material("bottle-green", "#137654", rough=0.24, metal=0.17, vary=0.37, grain=2.7)
    material("juice-green", "#378c26", rough=0.24, metal=0.14, vary=0.32, grain=1.8)
    material("lime-rind", "#639822", rough=0.58, vary=0.31, grain=9)
    material("lime-pulp", "#b4c74e", rough=0.46, vary=0.27, grain=12)
    material("straw-coral", "#da5140", rough=0.35, vary=0.23, grain=4.7)
    material("straw-cyan", "#4fb9c3", rough=0.33, vary=0.21, grain=4.7)
    material("bar-violet", "#542360", rough=0.38, vary=0.26, grain=5)
    for z, h, r in ((0, 0.38, 9.68), (0.38, 0.71, 9.22), (0.71, 1.06, 8.75)):
        m.frustum("coping" if z < 0.4 else "marble", (0, 0), z, h, r, r, 64)
    shell = (
        (1.02, 6.53),
        (1.28, 6.74),
        (2.12, 6.74),
        (7.4, 6.94),
        (12.8, 7.31),
        (17.4, 7.57),
        (19.7, 7.71),
        (20.23, 7.81),
    )
    for (a, r0), (b, r1) in pairwise(shell):
        m.frustum("bottle-green", (0, 0), a, b, r0, r1, 72)
    m.frustum("juice-green", (0, 0), 20.15, 20.30, 7.66, 7.68, 72)
    for z, radius, bright in (
        (1.35, 6.79, True),
        (18.85, 7.71, False),
        (20.28, 7.83, True),
    ):
        edges = (
            (radius - 0.20, z - 0.091),
            (radius, z - 0.091),
            (radius + 0.04, z),
            (radius, z + 0.091),
            (radius - 0.20, z + 0.091),
        )
        vertices = [
            (r * math.cos(i * math.tau / 72), r * math.sin(i * math.tau / 72), height)
            for r, height in edges
            for i in range(72)
        ]
        faces = [
            (
                j * 72 + i,
                j * 72 + (i + 1) % 72,
                (j + 1) * 72 + (i + 1) % 72,
                (j + 1) * 72 + i,
            )
            for j in range(len(edges) - 1)
            for i in range(72)
        ]
        m.solid("porcelain" if bright else "patina", vertices, faces, smooth=True)
    for x, y, a in (
        (-3.73, 2.20, 0.38),
        (-2.97, -2.27, -0.65),
        (1.49, -3.14, 0.25),
        (3.35, -1.27, 0.64),
    ):
        ice = Matrix.Translation((x, y, 20.29)) @ Matrix.Rotation(a, 4, "Z")
        m.box("ice-glass", (-0.69, -0.73, -0.10), (0.70, 0.64, 0.37), ice)
    for j in range(16):
        a = math.tau * (j + 0.5) / 16
        turn = Matrix.Rotation(a, 4, "Z")
        m.beam("patina", (6.80, 0, 2.26), (7.41, 0, 15.46), 0.32, turn)
    for turn in (IDENTITY, SIDE):
        m.box("graphite", (6.51, -2.65, 2.01), (7.1, 2.65, 9.75), turn)
        m.box("blue-glass", (7.09, -2.43, 2.42), (7.23, 2.43, 9.44), turn)
        for y in (-2.58, 0, 2.58):
            m.box("brass", (7.16, y - 0.097, 2.03), (7.42, y + 0.097, 9.73), turn)
        m.box("brass", (7.17, -2.70, 9.44), (7.55, 2.70, 9.79), turn)
        m.box("porcelain", (7.18, -3.01, 5.12), (8.06, 3.01, 5.43), turn)
        m.box("bar-violet", (7.13, -2.68, 2.16), (7.33, 2.68, 4.92), turn)
        for y in (-1.76, -.88, 0, .88, 1.76):
            m.beam("brass", (7.37, y - .24, 2.85), (7.37, y, 3.96), .14, turn)
            m.beam("brass", (7.37, y, 3.96), (7.37, y + .24, 2.85), .14, turn)
        for i in range(5):
            u = -1.83 + 0.91 * i
            m.frustum(
                ("orange", "jade", "mango")[i % 3],
                (7.55, u),
                5.43,
                6.18,
                0.25,
                0.29,
                16,
                turn,
            )
            m.beam("porcelain", (7.55, u, 6.08), (7.52, u + 0.12, 6.63), 0.058, turn)
    sign_turn = Matrix.Rotation(math.radians(45), 4, "Z")
    outline = [
        (-3.36, 12.64),
        (3.36, 12.64),
        (3.87, 13.46),
        (3.40, 15.69),
        (-3.40, 15.69),
        (-3.87, 13.46),
    ]
    plate = sign_turn @ Matrix.Rotation(2 * math.pi / 3, 4, (1, 1, 1))
    m.prism("bar-violet", outline, 7.02, 7.75, plate)
    # A raised coupe pictogram identifies the bar even when lettering is too small.
    for u, v in (
        ((-2.17, 14.93), (2.17, 14.93)),
        ((-2.17, 14.93), (0, 13.80)),
        ((2.17, 14.93), (0, 13.80)),
        ((0, 13.80), (0, 13.12)),
        ((-0.93, 13.11), (0.93, 13.11)),
    ):
        m.beam("porcelain", (7.81, *u), (7.81, *v), 0.25, sign_turn)

    for mat, points in (
        (
            "straw-coral",
            (
                (-0.58, 0.86, 19.94),
                (-0.98, 0.99, 24.08),
                (-2.6, 0.62, 26.35),
                (-3.47, 0.44, 28.46),
            ),
        ),
        (
            "straw-cyan",
            (
                (1.89, -1.37, 19.95),
                (1.24, -2.33, 23.74),
                (0.21, -4.30, 25.81),
                (-1.06, -6.34, 26.49),
            ),
        ),
    ):
        sculpted_tube(m, mat, [(position, 0.35, 0.35) for position in points])
        for j in range(3):
            a = Vector(points[1]).lerp(Vector(points[2]), 0.14 + 0.19 * j)
            b = Vector(points[1]).lerp(Vector(points[2]), 0.21 + 0.19 * j)
            sculpted_tube(m, "ivory", [(a, 0.358, 0.358), (b, 0.358, 0.358)])

    # A cut citrus wheel stands above the rim with bevelled peel and scored wedges.
    lime = (
        Matrix.Translation((3.58, 3.98, 21.65))
        @ Matrix.Rotation(math.radians(37), 4, "Z")
        @ Matrix.Rotation(math.radians(79), 4, "Y")
    )
    m.frustum("lime-rind", (0, 0), -0.45, 0.45, 3.05, 3.00, 64, lime)
    m.frustum("ivory", (0, 0), 0.438, 0.467, 2.77, 2.76, 64, lime)
    for i in range(10):
        a = i * math.tau / 10 + 0.025
        points = [(0.195 * math.cos(a + 0.27), 0.195 * math.sin(a + 0.27))]
        points.extend(
            (2.63 * math.cos(a + 0.096 * j), 2.63 * math.sin(a + 0.096 * j))
            for j in range(7)
        )
        m.prism("lime-pulp", points, 0.468, 0.493, lime)
    for x, y in ((8.44, -5.63), (-5.63, 8.44)):
        flowerpot(m, x, y)


def palm_sign(
    m: Model, x: float, y: float, z: float, height: float, lean: float, phase: float
) -> None:
    trunk = [
        (
            x + lean * (i / 15) ** 1.55,
            y + 0.26 * lean * (i / 15) ** 2,
            z + height * i / 15,
        )
        for i in range(16)
    ]
    sculpted_tube(
        m,
        "teak",
        [
            (point, 0.46 - 0.24 * i / 15, 0.45 - 0.235 * i / 15)
            for i, point in enumerate(trunk)
        ],
    )
    tip = Vector(trunk[-1])
    for i in range(8):
        a = phase + i * 2.399963
        direction = Vector((math.cos(a), math.sin(a), 0))
        across = Vector((-direction.y, direction.x, 0))
        length = 4.03 + 0.58 * (i % 3)
        spine = [
            tip
            + length
            * (direction * t + Vector((0, 0, 0.49 * math.sin(t * 2.85) - 0.64 * t)))
            for j in range(16)
            for t in (j / 15,)
        ]
        sculpted_tube(
            m,
            "hedge",
            [
                (point, 0.075 - 0.045 * j / 15, 0.061 - 0.037 * j / 15)
                for j, point in enumerate(spine)
            ],
        )
        vertices, faces = [], []
        for j in range(2, 15):
            t = j / 15
            for side in (-1, 1):
                start = spine[j]
                tip_leaf = start + length * 0.205 * math.sin(t * math.pi) ** 0.61 * (
                    direction * 0.42 + side * across + Vector((0, 0, -0.79))
                )
                mid = start.lerp(tip_leaf, 0.60)
                u = len(vertices)
                vertices.extend(
                    [
                        start,
                        mid - direction * 0.16,
                        mid + Vector((0, 0, 0.061)),
                        mid + direction * 0.16,
                        tip_leaf,
                    ]
                )
                faces.extend(
                    (
                        (u, u + 1, u + 2),
                        (u, u + 2, u + 3),
                        (u + 1, u + 4, u + 2),
                        (u + 2, u + 4, u + 3),
                    )
                )
        mat = "leaf" if i % 3 else "hedge"
        m.solid(mat, vertices, faces, smooth=True, part="foliage-palm-" + mat)


def tropical_bar(m: Model) -> None:
    material("roof-thatch", "#ac8740", rough=0.93, vary=0.38, grain=2.38)
    material("thatch-tip", "#d4b36a", rough=0.93, vary=0.27, grain=3.3)
    material("thatch-shadow", "#7e673a", rough=0.93, vary=0.28, grain=3)
    for z, h, r in ((0, 0.26, 8.65), (0.26, 0.52, 8.26), (0.52, 0.81, 7.98)):
        m.frustum("teak", (0, 0), z, h, r, r, 40)
    m.frustum("teak", (0, 0), 0.73, 8.26, 5.63, 5.71, 12, smooth=False)
    for i in range(10):
        angle = i * math.tau / 10
        turn = Matrix.Rotation(angle, 4, "Z")
        m.frustum("teak", (6.58, 0), 0.77, 9.83, 0.28, 0.24, 16, turn)
        for h in (1.09, 2.24, 8.34):
            m.frustum("copper", (6.58, 0), h, h + 0.22, 0.35, 0.35, 16, turn)
        if i % 3:
            m.box("graphite", (5.35, -0.99, 3.04), (5.86, 0.99, 6.81), turn)
            m.box("ice-glass", (5.77, -0.92, 3.32), (5.91, 0.92, 6.62), turn)
            m.box("teak", (5.81, -1.16, 2.91), (6.16, 1.16, 3.2), turn)
            for y in (-.66, -.22, .22, .66):
                m.beam("copper", (5.94, y, 3.17), (5.94, y, 4.60), .10, turn)
            m.beam("teak", (5.98, -.93, 4.60), (5.98, .93, 4.60), .17, turn)
    for turn in (IDENTITY, SIDE):
        m.box("graphite", (5.15, -1.25, 0.86), (5.75, 1.25, 6.72), turn)
        m.box("teak", (5.19, -1.52, 6.59), (6.05, 1.52, 6.96), turn)
        m.frustum("lamp", (6.14, -1.73), 5.25, 6.4, 0.32, 0.43, 12, turn)
    ring_count = 84
    for layer, (inner, rim, top, bottom) in enumerate(
        (
            (0.1, 4.14, 13.86, 12.13),
            (3.1, 6.55, 12.90, 10.49),
            (5.28, 8.61, 11.42, 8.86),
            (7.16, 9.15, 10.03, 8.37),
        )
    ):
        rings = []
        for j in range(9):
            f = j / 8
            radius = inner + (rim - inner) * f
            rings.append(
                [
                    (
                        radius * math.cos(a),
                        radius * math.sin(a),
                        top
                        + (bottom - top) * f**1.18
                        + f**4
                        * (
                            0.22 * math.sin(i * 2.49 + layer)
                            + 0.13 * math.cos(i * 4.81)
                        ),
                    )
                    for i in range(ring_count)
                    for a in (i * math.tau / ring_count,)
                ]
            )
        mat = "roof-thatch" if layer % 2 else "thatch-shadow"
        m.loft(mat, rings, smooth=True, part="cloth-" + mat)
        for i in range(ring_count):
            a = i * math.tau / ring_count
            points = [
                (r * math.cos(a + 0.008 * j), r * math.sin(a + 0.008 * j), z)
                for j, (r, z) in enumerate(
                    (
                        (inner + 0.19, top - 0.11),
                        ((inner + rim) * 0.55, (top + bottom) * 0.51),
                        (rim + 0.15, bottom + 0.21 * math.sin(i * 2.49 + layer)),
                    )
                )
            ]
            m.beam(
                "thatch-tip" if i % 3 else "roof-thatch", points[0], points[1], 0.082
            )
            m.beam(
                "thatch-tip" if i % 4 else "thatch-shadow", points[1], points[2], 0.067
            )
    for x, y, z, h, lean, a in (
        (5.72, -5.42, 0.46, 13.26, -1.22, 0.70),
        (-5.67, 5.95, 0.40, 13.44, 1.07, 1.36),
    ):
        palm_sign(m, x, y, z, h, lean, a)
    for x, y in ((6.63, 5.32), (-6.49, -5.18)):
        umbrella(m, x, y, "canvas-mango", 0.16)
        flowerpot(m, x * 0.91, y * 1.23)
    table(m, 6.93, 0)


def shark_bar(m: Model) -> None:
    material("shark-silver", "#7796a4", rough=0.37, metal=0.36, vary=0.26, grain=2.9)
    material("shark-white", "#d7e5dc", rough=0.42, metal=0.21, vary=0.23, grain=4.6)
    material("shark-roof", "#4c5965", rough=0.76, vary=0.29, grain=4.7)
    roof = Matrix.Rotation(math.pi / 2, 4, "X")
    m.box("brickwork", (-8.01, -7.97, 0), (6.48, 7.97, 8.66))
    m.box("graphite", (-8.12, -8.08, 0), (6.59, 8.08, 0.68))
    m.prism(
        "brickwork", [(-8.05, 8.52), (-0.87, 12.78), (6.50, 8.52)], -7.99, 7.99, roof
    )
    for side in (-1, 1):
        edge = -0.78 + side * 8.29
        for y in range(-8, 9):
            m.beam("shark-roof", (-0.78, y, 12.93), (edge, y, 8.32), 0.91, depth=0.33)
            m.beam("zinc", (-0.78, y - 0.465, 13.09), (edge, y - 0.465, 8.49), 0.075)
    m.beam("graphite", (-0.78, -9.03, 13.11), (-0.78, 9.03, 13.11), 0.28)
    for y in (-4.48, 4.48):
        window(m, 6.52, y, 2.13, 1.77, 4.28, "porcelain")
    m.box("graphite", (6.42, -1.52, 0), (6.86, 1.52, 6.97))
    m.box("wine", (6.63, -1.18, 0.27), (6.92, 1.18, 6.56))
    m.box("blue-glass", (6.87, -0.85, 4.17), (6.98, 0.85, 6.14))
    for y in (-1.55, 1.55):
        m.box("ivory", (6.65, y - 0.13, 0.02), (7.05, y + 0.13, 6.92))
    m.box("ivory", (6.67, -1.69, 6.82), (7.09, 1.69, 7.17))
    m.box("coping", (6.4, -2.02, 0), (8.52, 2.02, 0.36))
    awning(m, 5.67, 1.89, 7.26, "blue", 7)
    window(m, 8.00, -3.74, 2.28, 2.08, 4.33, "ivory", SIDE)
    for x in (1.45, 3.48):
        m.beam("bronze", (x, 7.96, 5.74), (x, 8.52, 5.74), .16)
        m.frustum("bronze", (x, 8.51), 5.39, 5.78, .55, .2, 16)
        sphere(m, "lamp", (x, 8.51, 5.13), (.35, .35, .39), IDENTITY)
        m.frustum("bronze", (x, 8.51), 4.72, 4.83, .30, .37, 16)
    flowerpot(m, 7.43, -7.16)
    flowerpot(m, 7.32, 7.17)

    # A roof-mounted fibreglass shark faces the broad visible side of the building.
    frame = Matrix.Translation((0.65, -0.54, 13.76)) @ Matrix.Rotation(
        math.radians(11), 4, "Z"
    )
    profile = (
        (-7.72, -0.06, 0.18, 0.17),
        (-6.46, -0.14, 0.36, 0.35),
        (-5.22, -0.15, 0.67, 0.61),
        (-3.27, -0.04, 0.94, 0.90),
        (-0.92, 0.08, 1.35, 1.08),
        (1.34, 0.07, 1.49, 1.03),
        (3.61, 0.03, 1.21, 0.88),
        (5.30, -0.03, 0.75, 0.57),
        (5.92, -0.17, 0.29, 0.29),
    )
    n = 54
    rows = [
        [
            (w * math.cos(a), y, z - h * math.sin(a))
            for i in range(n)
            for a in (i * math.tau / n,)
        ]
        for y, z, w, h in profile
    ]
    points = [p for row in rows for p in row]
    m.loft("shark-silver", rows, frame)
    belly = [(x * 1.015, y, z - 0.014) for x, y, z in points]
    faces = [
        (j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
        for j in range(len(rows) - 1)
        for i in range(6, n // 2 - 6)
    ]
    m.solid("shark-white", belly, faces, frame, True, part="shark-belly")

    fin_turn = frame @ Matrix.Rotation(2 * math.pi / 3, 4, (1, 1, 1))
    m.prism(
        "shark-silver",
        [(-1.85, 0.79), (1.61, 1.01), (-0.81, 3.92), (-1.21, 3.72), (-1.10, 2.13)],
        -0.11,
        0.13,
        fin_turn,
    )
    m.prism(
        "shark-silver",
        [
            (-6.75, 0.05),
            (-8.46, 2.05),
            (-8.80, 2.09),
            (-8.03, 0.46),
            (-7.68, 0.08),
            (-8.58, -1.34),
            (-8.07, -1.32),
            (-6.61, -0.16),
        ],
        -0.15,
        0.15,
        fin_turn,
    )
    for side in (-1, 1):
        m.solid(
            "shark-silver",
            [
                (side * 0.83, 1.89, -0.37),
                (side * 3.57, -0.17, -0.67),
                (side * 2.63, -0.66, -0.42),
                (side * 0.98, -0.57, -0.51),
                (side * 0.86, 1.16, -0.63),
            ],
            [(0, 1, 2), (0, 2, 3), (0, 4, 1), (1, 4, 3), (1, 3, 2), (0, 3, 4)],
            frame,
        )
        sphere(m, "graphite", (side * 1.007, 3.99, 0.19), (0.12, 0.198, 0.175), frame)
        sphere(m, "ivory", (side * 1.086, 4.04, 0.235), (0.045, 0.059, 0.048), frame)
        sculpted_tube(
            m,
            "graphite",
            [
                ((side * 0.55, 5.22, -0.28), 0.035, 0.035),
                ((side * 0.87, 4.59, -0.44), 0.068, 0.058),
                ((side * 1.03, 3.87, -0.48), 0.068, 0.064),
                ((side * 1.07, 3.38, -0.39), 0.043, 0.043),
            ],
            frame,
        )
        for i in range(4):
            u = 2.3 - i * 0.23
            m.beam(
                "graphite",
                (side * 1.40, u, 0.14),
                (side * 1.34, u - 0.12, -0.32),
                0.068,
                frame,
            )
    for y in (-3.35, 3.32):
        m.beam("graphite", (0.65, y, 12.1), (0.65, y, 13.48), 0.25)


def arcade(m: Model, x: float, count: int, span: float, height: float, t=IDENTITY) -> None:
    pitch = span / count
    for i in range(count + 1):
        y = i * pitch - span / 2
        m.frustum("sandstone", (x, y), 0.04, height, 0.56, 0.48, 24, t)
        for h in (0, height - 0.43):
            m.box("ivory", (x - 0.7, y - 0.7, h), (x + 0.7, y + 0.7, h + 0.49), t)
        if i == count:
            continue
        for j in range(15):
            points = []
            for radius, k in ((1, j), (1, j + 1), (1.29, j + 1), (1.29, j)):
                a = math.pi * k / 15
                points.append(
                    (
                        y + pitch / 2 + (pitch / 2 - 0.44) * radius * math.cos(a),
                        height + 2 * radius * math.sin(a),
                    )
                )
            m.prism(
                "coping" if j == 7 else "ivory",
                points,
                x - 0.46,
                x + 0.46,
                t @ Matrix.Rotation(2 * math.pi / 3, 4, (1, 1, 1)),
            )


def terrace(m: Model, kind: int) -> None:
    market = kind == 63
    glass = kind == 61
    trim = "jade" if glass or market else "teak"
    m.box("jade" if glass else "sandstone", (-8, -8, 0), (0, 8, 13.6))
    for y in (-5, 0, 5):
        window(m, 0, y, 0.44, 2.25, 7.64, trim)
        window(m, 0, y, 9.8, 2.23, 3.27, trim)
    for y in (2, 6):
        window(m, 8, y, 0.52, 1.85, 7.52, trim, SIDE)
        window(m, 8, y, 9.8, 1.8, 3.27, trim, SIDE)
    if glass:
        for y in range(-8, 8):
            for step in range(8):
                x = -8.74 + step * 1.18
                z0 = 13.65 + 3.98 * math.sin(math.pi * step / 8)
                z1 = 13.65 + 3.98 * math.sin(math.pi * (step + 1) / 8)
                m.beam("ice-glass" if (y + step) % 4 else "blue-glass",
                       (x, y + .5, z0), (x + 1.18, y + .5, z1), 1.05, depth=.38)
                if y % 4 == 0:
                    m.beam("jade", (x, y, z0+.27), (x + 1.18, y, z1+.27), .33)
                if step in (0, 4):
                    m.beam("porcelain", (x, y, z0+.32), (x, y+1, z0+.32), .16)
        m.box("jade", (-8.98, -8.43, 13.33), (.9, 8.43, 13.83))
    elif market:
        for x in (-8.6, -4.05):
            m.box("blue-glass", (x+4.35, -8.71, 13.63), (x+4.62, 8.71, 16.53))
            m.beam("zinc", (x-.18, 0, 13.53), (x+4.77, 0, 16.72), 18, depth=.35)
            for y in range(-8, 9, 2):
                m.beam("jade", (x-.15, y, 13.67), (x+4.72, y, 16.86), .23)
                m.box("brass", (x+4.59, y-.15, 13.55), (x+4.77, y+.15, 16.56))
    else:
        tiles(m, -4, 13.8, 5, 9, "clay")
        for y in (-5.1, 5.1):
            m.box("sandstone", (-7.77, y-.92, 14.7), (-5.84, y+.92, 17.24))
            m.box("ivory", (-7.99, y-1.12, 17), (-5.65, y+1.12, 17.43))
        for j in range(6):
            y = -7.64 + j * 2.85
            m.box("teak", (-.12, y, 8.42), (.52, y+1.82, 9.19))
            for i in range(3):
                sphere(m, "leaf", (.38, y+.37+i*.53, 9.36), (.35, .45, .38), IDENTITY)
                sphere(m, "red", (.58, y+.37+i*.53, 9.59), (.25, .26, .24), IDENTITY)
    m.box(trim, (-8.5, -8.47, 8.63), (3.75, 8.47, 9.13))
    if glass:
        m.taper("jade", (-9.26, -9.25, 7.54), (4.4, 9.25, 9.42), (0.66, 0.82))
        for y in range(-8, 9):
            m.beam("copper", (4.42, y, 7.65), (2, y * 0.86, 9.5), 0.13)
        for y in (-7.8, -2.6, 2.6, 7.8):
            m.box("jade", (3, y - 0.23, 0), (3.61, y + 0.23, 7.61))
            m.frustum("gold", (3.34, y), 5.6, 6.13, 0.68, 0.55)
            sphere(m, "lamp", (3.34, y, 5.56), (0.51, 0.51, 0.59), IDENTITY)
    else:
        arcade(m, 3, 3, 15.6, 6.33)
        for y in range(-8, 9):
            m.frustum("ivory", (3.32, y), 9.04, 10.58, 0.21, 0.19)
        m.box("ivory", (2.95, -8.26, 10.45), (3.7, 8.26, 10.89))
    if not market:
        for i in range(3):
            x = 3.52+i*1.96
            for j in range(8):
                y = -7.84+j*1.96
                mat = ("porcelain" if glass else "sandstone") if (i+j)%2 else ("patina" if glass else "clay")
                m.box(mat, (x, y, 0), (x+1.89, y+1.89, .18))
    for y in (-7.94, 7.94):
        for x in (4.2, 9.21):
            m.box(trim, (x - 0.34, y - 0.34, 0), (x + 0.34, y + 0.34, 2.72))
        for h in (0.49, 2.25):
            m.box(trim, (4.1, y - 0.18, h), (9.4, y + 0.18, h + 0.34))
        for i in range(5):
            m.frustum(trim, (4.6 + i, y), 0.77, 2.34, 0.19, 0.12)
        if glass:
            for x in (5.22, 7.78):
                m.beam("brass", (x - .58, y, .91), (x + .58, y, 2.13), .11)
                m.beam("brass", (x - .58, y, 2.13), (x + .58, y, .91), .11)
        elif not market:
            for x in (4.23, 9.19):
                m.frustum("ivory", (x, y), 2.7, 2.83, .39, .39, 16)
                sphere(m, "mango", (x, y, 2.97), (.22, .22, .28), IDENTITY)
    if market:
        m.box("jade", (2.42, -3.74, 8.62), (3.76, 3.74, 11.41))
        m.box("porcelain", (3.73, -3.49, 8.83), (3.88, 3.49, 11.21))
        for y in (-2.39, 0, 2.39):
            m.taper("teak", (3.88, y-.94, 9.13), (4.26, y+.94, 10.02), (.85, 1))
            for offset, mat in ((-.5, "red"), (0, "mango"), (.5, "leaf")):
                sphere(m, mat, (4.19, y+offset, 10.05), (.31, .37, .48), IDENTITY)
        for side in (-1, 1):
            for y in (2.2, 7.6):
                m.frustum("teak", (8.33, y * side), 0, 6.01, 0.21, 0.18)
            for i in range(7):
                u = (2.21 + i * 0.78) * side
                m.beam("ivory" if i % 2 else "red", (3.27, u, 8.13), (9.11, u, 5.69), 0.8, depth=0.29)
                m.box("ivory" if i % 2 else "red", (8.92, u - 0.38, 4.89), (9.17, u + 0.38, 5.77))
            produce(m, 7.62, side * 4.61, "mango" if side == 1 else "red")
        produce(m, 7.42, 0, "leaf")
        for x in (-6.24, -3.36, -.48):
            m.box("jade", (x-.64, 8.03, 10.47), (x+.64, 8.58, 12.83))
            m.box("porcelain", (x-.43, 8.55, 10.68), (x+.43, 8.66, 12.62))
            m.beam("red", (x-.25, 8.68, 11.15), (x+.25, 8.68, 12.14), .23)
    else:
        if not glass:
            x, y = 3.17, 0.0
            m.box("teak", (x-.39, -2.05, 10.78), (x+.39, 2.05, 11.24))
            for mat, z, depth in (("deck", 11.41, .34), ("brick", 11.75, .24),
                                  ("leaf", 12.0, .22), ("mango", 12.43, .55)):
                sphere(m, mat, (x, y, z), (1.17, 1.91, depth), IDENTITY)
            for dx, dy in ((.22, -.58), (.25, .65), (-.42, .17), (.55, .08)):
                sphere(m, "ivory", (x+dx, y+dy, 12.91), (.14, .06, .055), IDENTITY)
        for y in (-4, 4):
            table(m, 6.65, y)
            if glass:
                flowerpot(m, 8.24, y * 2)
            else:
                umbrella(m, 6.65, y, "orange", 2.09)
    for x in (-6, 1.54):
        flowerpot(m, x, 8.83)


def produce(m: Model, x: float, y: float, mat: str) -> None:
    m.box("teak", (x - 1.39, y - 1.95, 0), (x + 1.39, y + 1.95, 1.9))
    for h in (0.32, 1.04, 1.76):
        m.box("deck", (x - 1.49, y - 2, h), (x + 1.49, y + 2, h + 0.61))
    for u in (y - 1.73, y + 1.73):
        m.box("teak", (x + 1.42, u - .13, .22), (x + 1.57, u + .13, 2.38))
        for h in (.53, 1.25, 1.97):
            sphere(m, "bronze", (x + 1.57, u, h), (.07, .10, .10), IDENTITY)
    for i in (-1, 0, 1):
        for j in range(-2, 3):
            sphere(m, mat, (x + i * 0.83, y + j * 0.79, 2.36 + 0.25 * (i == 0)), (0.44, 0.44, 0.52), IDENTITY)


def jewel(m: Model, x: float, y: float, z: float, radius: float, color: str) -> None:
    angles = [math.tau*i/8+math.pi/8 for i in range(8)]
    tip = (x, y, z-radius*.65)
    rim = [(x+radius*math.cos(a), y+radius*math.sin(a), z) for a in angles]
    crown = [(x+radius*.56*math.cos(a+math.pi/8), y+radius*.56*math.sin(a+math.pi/8), z+radius*.46)
             for a in angles]
    for i in range(8):
        j, previous = (i+1)%8, (i-1)%8
        shade = "ruby" if color == "ruby-light" and i%3 else color
        m.solid(shade, (tip, rim[j], rim[i]), [(0, 1, 2)])
        m.solid(color, (rim[i], rim[j], crown[i]), [(0, 1, 2)])
        m.solid(shade, (rim[i], crown[i], crown[previous]), [(0, 1, 2)])
    m.solid(color, crown, [tuple(range(8))])


def jewelers(m: Model) -> None:
    m.box("porcelain", (-7.7, -7.7, 0), (7.4, 7.4, 7.4))
    m.box("ruby-velvet", (-7.75, -7.75, .04), (7.5, 7.5, 1.02))
    for z in (1.03, 6.51, 7.11):
        m.box("brass", (-7.84, -7.84, z), (7.72, 7.72, z+.23))
    for turn in (IDENTITY, SIDE):
        for y in (-4.92, 4.92):
            window(m, 7.41, y, 1.35, 2.11, 4.83, "brass", turn)
            m.box("ruby-velvet", (7.56, y-1.87, 1.93), (7.73, y+1.87, 2.68), turn)
            for j in range(-2, 3):
                u = y+j*.64
                m.beam("gold", (7.76, u-.22, 3.03), (7.76, u, 2.63), .10, turn)
                m.beam("gold", (7.76, u+.22, 3.03), (7.76, u, 2.63), .10, turn)
                m.beam("ivory", (7.80, u, 2.56), (7.80, u, 2.75), .24, turn)
            for u in (y - 1.55, y + 1.55):
                sphere(m, "ruby-light", (7.77, u, 2.32), (.15, .24, .21), turn)
        m.box("graphite", (7.43, -1.75, .73), (7.72, 1.75, 6.37), turn)
        m.box("glass", (7.73, -1.42, 1.02), (7.78, 1.42, 6.07), turn)
        for y in (-1.57, 0, 1.57):
            m.beam("brass", (7.81, y, .77), (7.81, y, 6.26), .2, turn)
        m.box("coping", (7.66, -1.95, .03), (8.74, 1.95, .37), turn)
    m.taper("ruby-velvet", (-8.0, -8.0, 7.41), (7.85, 7.85, 8.74), (.83, .83))
    m.frustum("brass", (0, 0), 8.7, 9.58, 4.85, 4.12, 40)
    m.frustum("ruby-velvet", (0, 0), 9.56, 9.83, 4.0, 3.8, 40)
    jewel(m, 0, 0, 14.5, 7.5, "ruby-light")
    for j in range(8):
        a = j*math.tau/8+math.pi/8
        dx, dy = math.cos(a), math.sin(a)
        m.beam("brass", (3.3*dx, 3.3*dy, 9.45), (7.52*dx, 7.52*dy, 14.7), .34)
        sphere(m, "gold", (7.52*dx, 7.52*dy, 14.73), (.34, .34, .36), IDENTITY)
    for x, y in ((-7.8, 8.35), (8.35, -7.8)):
        flowerpot(m, x, y)


def champagne_bar(m: Model) -> None:
    for z, top, r0, r1 in ((.04, .38, 8.65, 8.65), (.38, .71, 8.28, 8.28), (.71, 1.07, 7.75, 7.75)):
        m.frustum("porcelain", (0, 0), z, top, r0, r1, 64)
    m.frustum("jade", (0, 0), 1.0, 1.29, 7.41, 7.6, 64)
    m.frustum("brass", (0, 0), 1.24, 1.59, 4.2, 3.51, 64)
    m.frustum("champagne-glass", (0, 0), 1.55, 2.42, 3.57, 1.14, 64)
    m.frustum("champagne-glass", (0, 0), 2.32, 7.9, 1.14, .97, 48)
    for z in (2.55, 7.47):
        m.frustum("brass", (0, 0), z, z+.21, 1.36, 1.31, 48)
    profile = [(7.53, 1.02), (7.83, 1.34), (8.24, 2.16), (8.76, 3.36),
               (9.48, 4.68), (10.35, 5.96), (11.48, 7.09), (12.68, 7.83), (13.62, 8.15)]
    for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
        m.frustum("champagne-glass", (0, 0), z0, z1, r0, r1, 64)
    m.frustum("champagne", (0, 0), 13.61, 13.71, 7.95, 7.95, 64)
    for i in range(64):
        a, b = i*math.tau/64, (i+1)*math.tau/64
        m.beam("porcelain", (8.05*math.cos(a), 8.05*math.sin(a), 13.71),
               (8.05*math.cos(b), 8.05*math.sin(b), 13.71), .24)
    for i in range(16):
        turn = Matrix.Rotation(i * math.tau / 16, 4, "Z")
        m.beam("brass", (4.72, 0, 9.53), (5.99, 0, 10.37), .095, turn)
        m.beam("brass", (5.99, 0, 10.37), (7.12, 0, 11.49), .095, turn)
        m.beam("brass", (7.12, 0, 11.49), (7.85, 0, 12.7), .095, turn)
    for i in range(75):
        a = i*2.39996
        r = math.sqrt((i+.5)/75)*7.59
        x, y = r*math.cos(a), r*math.sin(a)
        radius = .08 + (i%9)*.026
        z = 13.74 + radius*.29
        sphere(m, "champagne-foam", (x, y, z), (radius, radius, radius*.53), IDENTITY)
    for x, y, z, r in ((1.3, 2, 14.12, .26), (-1.52, 2.82, 14.96, .34), (-1.61, 2.77, 16.09, .48),
                       (.27, -.63, 14.52, .25), (2.87, -1.14, 15.1, .29), (3.29, -1.45, 16.4, .42)):
        sphere(m, "champagne-foam", (x, y, z), (r, r, r), IDENTITY)
    for x, y in ((5.8, -3.18), (-3.56, 5.46)):
        table(m, x, y)
    for j in range(3):
        m.box("coping", (6.37+j*.71, -1.82, 0), (8.5+j*.26, 1.82, 1.15-j*.32))
    for y in (-1.99, 1.99):
        m.beam("brass", (8.91, y, .44), (7.21, y, 1.26), .2)
        m.beam("brass", (8.91, y, .44), (8.91, y, 1.87), .14)
        m.beam("brass", (7.21, y, 1.26), (7.21, y, 2.71), .14)
        m.beam("brass", (8.91, y, 1.87), (7.21, y, 2.71), .19)


def shop(m: Model, kind: int) -> None:
    trim, fabric = {
        21: ("turquoise", "mango"),
        22: ("wine", "wine"),
        59: ("jade", "jade"),
    }[kind]
    walls = {22: "honey-stone", 59: "limestone"}.get(kind, "ivory")
    m.box(walls, (-8, -7.5, 0), (2.65, 7.5, 11.8))
    m.box(trim, (-8.13, -7.64, 0), (2.8, 7.64, 0.76))
    for y in (-6.83, 6.83):
        m.box(trim, (2.55, y - 0.45, 0.74), (3.25, y + 0.45, 11.87))
    window(m, 7.5, 2.46, 2.91, 2.61, 5.49, trim, SIDE)
    if kind == 21:
        m.box(trim, (-8.02, 7.5, 1.01), (2.69, 7.85, 2.64))
        for x in range(-8, 2, 2):
            mat = "blue-glass" if (x//2)%2 else "porcelain"
            m.box(mat, (x+.08, 7.84, 1.38), (x+1.93, 7.93, 2.3))
    for x in (-6.13, 1.22):
        for i in range(10):
            m.box(trim, (x - 0.85, 7.67, 2.81 + i * 0.57), (x + 0.85, 7.92, 3.31 + i * 0.57))
    window(m, 2.65, 0, 0.69, 6.17, 9.72, trim)
    m.box(trim, (2.77, -6.63, 10.5), (3.36, 6.63, 11.57))
    for y in (-6.82, 6.82):
        m.box("bronze", (2.86, y - 0.11, 5.9), (3.95, y + 0.11, 6.09))
        m.frustum("bronze", (3.89, y), 5.46, 5.99, 0.62, 0.13)
        m.frustum("lamp", (3.89, y), 4.42, 5.46, 0.33, 0.53, 8)
        m.frustum("bronze", (3.89, y), 4.09, 4.42, 0.14, 0.42)
    if kind == 21:
        m.taper("patina", (-8.71, -8.15, 11.61), (4.08, 8.15, 15.65), (.35, .6))
        for y in range(-7, 8, 2):
            m.beam("turquoise", (4, y, 11.75), (-.06, y*.60, 15.76), .23)
        m.box("porcelain", (-8.65, 7.89, 11.52), (4.12, 8.18, 12.07))
    elif kind == 59:
        m.taper("jade", (-8.6, -8.4, 11.59), (3.65, 8.4, 15.66), (.48, .79))
        for x in range(-8, 4):
            m.beam("patina", (x, 8.41, 11.7), ((x+2.475)*.48-2.475, 6.64, 15.77), .18)
        m.box("teak", (-4.82, 6.65, 13.6), (-1.57, 7.05, 16.86))
        sphere(m, "mango", (-3.2, 7.17, 15.42), (1.44, .35, 1.35), IDENTITY)
        m.beam("leaf", (-3.2, 7.21, 16.25), (-2.42, 7.22, 17.06), .47)
    else:
        tiles(m, -3, 11.7, 7, 8, "clay")
        if kind == 22:
            m.box("sandstone", (-6.2, 3.8, 13), (-3.93, 6.4, 18))
            m.box("ivory", (-6.43, 3.61, 17.9), (-3.72, 6.57, 18.64))
            for y in (4.53, 5.72):
                m.frustum("brick", (-5, y), 18.6, 19.69, 0.55, 0.44)
    awning(m, 3.1, 7.2, 10.43, fabric, 11)
    for x in (-7.02, -5.7, -4.38, -3.06, -1.74, -.42, .9, 2.22):
        m.box("brass", (x-.17, 7.54, 10.71), (x+.17, 7.76, 10.95))
    if kind == 21:
        m.box(trim, (3.81, -6.9, 11.67), (4.33, 6.9, 15.56))
        m.box("ivory", (4.32, -6.51, 11.79), (4.44, 6.51, 15.28))
        m.box("turquoise", (4.44, -1.55, 12.02), (4.83, 1.55, 13.87))
        m.box("jade", (4.44, -1.70, 13.58), (4.93, 1.70, 14.05))
        m.box("mango", (4.83, -.26, 12.02), (4.98, .26, 14.09))
        for side in (-1, 1):
            m.beam("mango", (4.95, 0, 14.07), (4.95, side * .78, 14.76), .2)
            m.beam("mango", (4.95, side * .78, 14.76), (4.95, side * 1.22, 14.49), .2)
            m.beam("mango", (4.95, side * 1.22, 14.49), (4.95, 0, 14.07), .2)
        for y in (-4.92, -3.79, 3.79, 4.92):
            sphere(m, "turquoise", (4.45, y, 13.73), (.15, .35, .35), IDENTITY)
        counter(m, 6.1, trim, 3.54)
        for y in (-7.8, 7.8):
            for offset in (-.92, .92):
                m.beam("teak", (8.23, y+offset, .12), (7.16, y+offset, 5.91), .20)
            m.box(trim, (7.14, y - 1.07, 1.7), (7.56, y + 1.07, 6.1))
            for j in range(4):
                z = 1.87 + j
                for offset in (-.45, .45):
                    u = y + offset
                    m.box("porcelain", (7.54, u-.41, z), (7.83, u+.41, z+.86))
                    m.box("blue" if j % 2 else "wine", (7.82, u-.33, z+.60), (7.88, u+.33, z+.77))
                    for h in (.24, .39):
                        m.box("graphite", (7.82, u-.30, z+h), (7.88, u+.29, z+h+.065))
                m.box("brass", (7.82, y-.99, z+.05), (8.01, y+.99, z+.15))
        for y in (-2.75, 2.75):
            for j in range(3):
                m.box("porcelain", (5.3+j*.10, y-.66, 3.89+j*.12),
                      (6.5+j*.10, y+.66, 3.98+j*.12))
            m.box("wine", (5.72, y-.56, 4.23), (6.43, y+.56, 4.27))
        for y in range(-5, 6, 2):
            m.frustum("orange" if y % 4 == 1 else "turquoise", (5, y), 3.87, 5.32, 0.61, 0.23)
        m.taper("teak", (-6.8, 7.24, .16), (-3.32, 9.26, 3.67), (.83, .87))
        m.box("porcelain", (-6.73, 7.28, 3.54), (-3.39, 9.22, 3.84))
        for x, size, mat in ((-6.15, .88, "rose"), (-5.29, 1.1, "jade"), (-4.21, .92, "mango")):
            sphere(m, mat, (x, 8.28, 4.21), (.46, .51, size), IDENTITY)
            m.frustum("gold", (x, 8.28), 4.16+size, 4.53+size, .18, .13)
    elif kind == 59:
        for y, mat in ((-5.16, "mango"), (0, "red"), (5.16, "leaf")):
            produce(m, 6.86, y, mat)
        flowerpot(m, 3.61, -8.42)
        m.box("teak", (-3.65, 7.56, .19), (-.29, 8.86, 3.47))
        for z in (1.01, 1.82, 2.63):
            m.box("deck", (-3.72, 8.81, z), (-.22, 9.04, z+.44))
        for x in (-3.27, -2.51, -1.75, -.99):
            sphere(m, "leaf", (x, 8.24, 3.62), (.43, .47, .58), IDENTITY)
        for x in (-3.4, -.57):
            m.box("brass", (x-.09, 8.98, .68), (x+.09, 9.08, 3.31))
    else:
        for y in (-4.44, 4.44):
            for h in (1.61, 3.38, 5.14):
                m.box("teak", (3, y - 1.86, h), (5.34, y + 1.86, h + 0.29))
                for j in (-1, 0, 1):
                    sphere(
                        m,
                        "deck" if kind == 22 else ("red", "mango", "leaf")[j],
                        (4.33, y + j * 1.13, h + 0.8),
                        (0.91, 0.52, 0.49),
                        IDENTITY,
                    )
        if kind == 22:
            m.box("honey-stone", (-4.77, 3.72, 13.5), (-1.56, 7.1, 16.82))
            window(m, 7.1, 3.3, 14.46, 1.23, 2.26, "wine", SIDE)
            m.prism("wine", [(-5.08, 16.48), (-1.19, 16.48), (-3.14, 19.1)],
                    -7.38, -3.58, Matrix.Rotation(math.pi/2, 4, "X"))
            for y in (-5.7, -3):
                m.frustum("teak", (7.59, y), 0, 2.95, 0.92, 1.26)
                for h, r in ((.5, .99), (2.18, 1.19)):
                    m.frustum("bronze", (7.59, y), h, h + .16, r, r, 24)
                for i in range(5):
                    a = i * math.tau / 5
                    sphere(
                        m,
                        "deck",
                        (7.59 + 0.68 * math.cos(a), y + 0.68 * math.sin(a), 3.47 + 0.25 * i),
                        (0.39, 0.39, 2.33),
                        IDENTITY,
                    )
        else:
            flowerpot(m, 7.8, -7.74)
            m.box("teak", (-6.97, 7.72, .15), (-3.8, 9.12, 3.24))
            for z in (1.1, 2.16):
                m.box("sandstone", (-7.07, 9.07, z), (-3.69, 9.23, z+.32))
            for x in (-6.52, -5.88, -5.24, -4.6):
                m.frustum("leaf", (x, 8.54), 3.2, 4.09, .24, .24, 16)
                m.frustum("leaf", (x, 8.54), 4.09, 4.49, .24, .11, 16)
                m.frustum("gold", (x, 8.54), 4.49, 4.66, .12, .12, 12)
            m.box("bronze", (2.63, 6.96, 10.55), (2.94, 10.36, 10.88))
            for i in range(5):
                y = 7.41 + i * 0.56
                m.box("wine" if i % 2 == 0 else "ivory", (2.72, y, 5.74), (2.9, y + 0.56, 10.56))
            for y in (-4.9, -3.1, 3.1, 4.9):
                m.beam("teak", (5.84, y, 9.32), (5.84, y, 7.21), 0.11)
                sphere(m, "brick", (5.84, y, 6.63), (0.54, 0.64, 1.3), IDENTITY)
                m.frustum("ivory", (5.84, y), 6.53, 6.87, 0.66, 0.63)
    if kind != 21:
        flowerpot(m, 6.42, 8.3)


def palette() -> None:
    for name, color in (
        ("ivory", "#fff1cb"),
        ("teak", "#ac5c24"),
        ("pink", "#ff859e"),
        ("rose", "#ca174d"),
        ("clay", "#c44a20"),
        ("brick", "#893123"),
        ("orange", "#f75c19"),
        ("mango", "#ffb318"),
        ("red", "#cc2515"),
        ("blue", "#17459c"),
        ("jade", "#146761"),
        ("wine", "#831437"),
        ("turquoise", "#009bad"),
        ("glint", "#549eb0"),
    ):
        ceramic = name in {"clay", "jade", "wine", "blue"}
        material(name, color, rough=.39 if ceramic else .76, vary=.29, grain=2.4)
        if name in {"ivory", "rose", "orange", "mango", "blue", "jade", "wine"}:
            material("canvas-" + name, color, rough=.78, grain=9, bands=.19, vary=.2)
        if name in {"clay", "jade", "wine"}:
            material(name + "-fired", {"clay": "#a6462c", "jade": "#1a7970", "wine": "#713047"}[name],
                     rough=.46, grain=2.8, vary=.31)
    material("porcelain", "#fff2db", rough=.28, grain=4.6)
    material("mint-enamel", "#60cabe", rough=.27, grain=2.7)
    material("patina", "#3f9b83", rough=.46, metal=.32, vary=.34, grain=1.2)
    material("zinc", "#6a878b", rough=.39, metal=.52, vary=.25, grain=3.2)
    material("graphite", "#333638", rough=.52, metal=.27, vary=.20, grain=2.2)
    material("brass", "#c7a45e", rough=.36, metal=.53, vary=.25, grain=2.8)
    material("honey-stone", "#e2c08e", rough=.75, blocks=.56, vary=.22, grain=3.6)
    material("brickwork", "#b36255", rough=.76, blocks=.49, vary=.26, grain=3.2)
    material("ice-glass", "#6bc7c8", rough=.19, metal=.34, vary=.28, grain=1.3)
    material("blue-glass", "#347e96", rough=.25, metal=.27, vary=.19, grain=2.2)
    material("glass", "#214f64", rough=.22, metal=.26, grain=2.2)
    material("paving", "#b9a485", rough=.76, grain=3.4, vary=.32)
    material("paving-aged", "#a38d71", rough=.82, grain=3.4, vary=.28)
    material("sandstone", "#e5d0af", rough=.71, blocks=.68, grain=3.2, vary=.25)
    # Thin glazed surfaces catch the sun independently from the ceramic below.
    for name in ("jade", "wine", "clay", "blue", "jade-fired", "wine-fired", "clay-fired"):
        tree = MATERIALS[name].node_tree
        assert tree is not None
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        socket(shader.inputs, "Coat Weight").default_value = .29
        socket(shader.inputs, "Coat Roughness").default_value = .19


def render(kind: int, frame: Path) -> None:
    scene = sprite_scene(48, 48, 36)
    if kind == 5:
        assert scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
        scene.camera.data.ortho_scale *= 1.11
    scene.render.resolution_percentage = 200
    scene.render.threads = 4
    getattr(scene, "cycles").samples = 48
    palette()
    if kind in (57, 71):
        material("ruby", "#a81757", rough=.15, metal=.41, vary=.08, grain=.24)
        material("ruby-light", "#ec3294", rough=.13, metal=.34, vary=.11, grain=.23)
        material("ruby-velvet", "#4e1733", rough=.92, vary=.22, grain=3.2)
        material("champagne-glass", "#d7e2ca", rough=.16, metal=.34, vary=.14, grain=.5)
        material("champagne", "#dfa633", rough=.24, metal=.26, vary=.29, grain=1.9)
        material("champagne-foam", "#fff4c6", rough=.25, metal=.18, glow=.14)
    m = Model()
    m.box("plinth", (-10, -10, -0.84), (10, 10, -0.21))
    m.box("coping", (-10.12, -10.12, -.32), (10.12, 10.12, -.15))
    for i in range(-10, 10, 2):
        for j in range(-10, 10, 2):
            mat = "paving-aged" if (13*i + 7*j + kind) % 7 < 2 else "paving"
            m.box(mat, (i, j, -0.24), (i + 1.94, j + 1.94, 0))
    if kind in (3, 4):
        kiosk(m, kind)
    elif kind == 5:
        cocktail_bar(m)
    elif kind == 19:
        tropical_bar(m)
    elif kind == 20:
        shark_bar(m)
    elif kind in (25, 61, 63):
        terrace(m, kind)
    elif kind == 57:
        jewelers(m)
    elif kind == 71:
        champagne_bar(m)
    else:
        shop(m, kind)
    m.finish({key: 0.085 for key in m.parts})
    render_frame(frame)


def main() -> None:
    with TemporaryDirectory(prefix="holiday-commercial-") as tmp:
        for name, kinds, cols in (("dining", DINING, 4), ("shop", SHOPS, 3)):
            frames = []
            for kind in kinds:
                frame = Path(tmp) / f"{kind}.png"
                render(kind, frame)
                frames.append(str(frame))
            save_sheet(frames, cols, ROOT / f"art/{name}-facilities.webp")


if __name__ == "__main__":
    main()
