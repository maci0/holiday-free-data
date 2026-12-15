"""Render leisure and landscape miniatures with the resort camera in Blender."""

import sys
from math import cos, pi, sin, sqrt, tan, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, water
from landmark_render import IDENTITY, ROOT, TURN, Model, lantern, material, render_frame, save_sheet, sphere
from palm_render import palm
from resort_render import pantiles


def turn(a: float) -> Matrix:
    return Matrix.Rotation(a, 4, "Z")


def orb(m: Model, mat, pos, axes, frame=IDENTITY):
    sphere(m, mat, pos, axes, frame)


def flowers(m, pos, r, color="pink"):
    frame = Matrix.Translation(pos) @ Matrix.Scale(r, 4)
    orb(m, "hedge", (0, 0, 0.32), (1, 1, 0.6), frame)
    for i in range(25):
        direction = frame @ turn(i * 2.4)
        if i < 18:
            orb(m, "blade2" if i % 2 else "blade3", (0.84, 0, 0.31), (0.41, 0.18, 0.15), direction)
        lean = Matrix.Rotation(sqrt(i / 24) * 1.38, 4, "Y")
        petal = (
            direction
            @ Matrix.Translation((0, 0, 0.31))
            @ Matrix.Diagonal((1, 1, 0.74, 1))
            @ lean
            @ Matrix.Translation((0, 0, 0.97))
        )
        orb(m, "blade1" if i % 2 else "blade2", (0.11, 0.17, -0.12), (0.23, 0.09, 0.14), petal)
        for k in range(5):
            orb(m, color, (0.145, 0, 0), (0.17, 0.11, 0.08), petal @ turn(k * tau / 5))
        orb(m, "flame", (0, 0, 0.045), (0.09, 0.09, 0.09), petal)


def terrace(m, mat="paving", r=7.9):
    m.box("fort", (-r + 0.08, -r + 0.08, -0.7), (r - 0.08, r - 0.08, -0.11))
    m.box(mat, (-r + 0.23, -r + 0.23, -0.11), (r - 0.23, r - 0.23, 0))
    for side in range(4):
        frame = turn(side * pi / 2)
        for i in range(10):
            length = (2 * r - 0.54) / 10
            y = length * i - r
            m.box("coping", (r - 0.54, y, -0.38), (r, y + length - 0.03, 0.05), frame)
            m.box("marble" if i%2 else "sandstone", (r-.5, y+.21, .051), (r-.19, y+length-.23, .078), frame)


def tile_ring(m, colors, count, inner, outer, z, frame=IDENTITY):
    for i in range(count):
        a = tau * i / count
        b = a + tau / count - 0.016
        points = [(r * cos(t), r * sin(t)) for r, t in ((inner, a), (outer, a), (outer, b), (inner, b))]
        m.prism(colors[i % len(colors)], points, z, z + 0.035, frame)


def bed(m):
    for i in range(3):
        x, y = 3.72 * cos(i * tau / 3), 3.72 * sin(i * tau / 3)
        level = i * 0.11
        m.frustum("sandstone", (x, y), -0.6, 0.79 + level, 3.74, 3.94, 64)
        m.frustum("coping", (x, y), 0.79 + level, 1 + level, 4, 4, 64)
        m.frustum("shadow", (x, y), 1 + level, 1.04 + level, 3.61, 3.61, 64)
        trim = Matrix.Translation((x, y, level))
        tile_ring(m, ("terracotta", "marble"), 32, 3.66, 3.92, 1.01, trim)
        color = ("coral", "pink", "lilac")[i]
        flowers(m, (x, y, 1 + level), (2.62, 2.41, 3.45)[i], color)
        for angle in (-0.48, 0.12, 0.68):
            t = i * tau / 3 + angle
            flowers(m, (x + 2.87 * cos(t), y + 2.87 * sin(t), 1.02 + level), 0.52, "ivory" if i != 2 else "pink")


def fountain(m, scale):
    for color, z, h, r0, r1 in (
        ("sandstone", 0, 0.76, 3.72, 3.72),
        ("marble", 0.76, 0.92, 3.86, 3.86),
        ("pool", 0.92, 0.94, 3.44, 3.44),
        ("marble", 0.94, 1.22, 0.9, 0.8),
        ("sandstone", 1.22, 2.57, 0.57, 0.36),
        ("marble", 2.57, 2.92, 0.5, 1.98),
        ("coping", 2.92, 3.14, 2, 2),
        ("pool", 3.14, 3.16, 1.84, 1.84),
        ("marble", 3.16, 4.19, 0.31, 0.26),
        ("sandstone", 4.19, 4.53, 0.32, 1.26),
        ("marble", 4.53, 4.7, 1.29, 1.29),
        ("pool", 4.7, 4.72, 1.16, 1.16),
    ):
        sides = 8 if r0 > 3 else 48
        m.frustum(
            color, (0, 0), z * scale, h * scale, r0 * scale, r1 * scale, sides, smooth=sides > 8, turn=pi / 8
        )
    orb(m, "gold", (0, 0, 5 * scale), (0.37 * scale,) * 3)
    for rings, z, x, drop in ((12, 3.14, 1.8, 2.21), (8, 4.7, 1.1, 1.54)):
        for i in range(rings):
            frame = turn(tau * i / rings) @ Matrix.Scale(scale, 4)
            for k in range(24):
                a, b = k / 24, (k + 1) / 24
                m.beam(
                    "foam",
                    (x + 0.95 * a, 0, z + 0.12 + 0.64 * a - a * a * (drop + 0.76)),
                    (x + 0.95 * b, 0, z + 0.12 + 0.64 * b - b * b * (drop + 0.76)),
                    0.075,
                    frame,
                )
            orb(m, "foam", (x + 0.95, 0, z - drop), (0.26, 0.25, 0.12), frame)


def court(m):
    terrace(m)
    fountain(m, 1.16)
    tile_ring(m, ("cobalt_glaze", "marble", "sea_glaze", "marble"), 48, 4.56, 4.99, 0.045)
    for side in range(4):
        frame = turn(side * pi / 2)
        m.box("navy", (5.97, -6.25, 0), (6.24, 5.96, 0.05), frame)
        m.box("marble", (5.58, -2.23, 1.14), (7.14, 2.23, 1.45), frame)
        for row in range(4):
            m.box("marble", (5.59 + row * 0.39, -2.08, 1.45), (5.88 + row * 0.39, 2.08, 1.51), frame)
        for y in (-1.5, 1.5):
            m.box("sandstone", (5.84, y - 0.32, 0), (6.9, y + 0.32, 1.15), frame)
    for i, xy in enumerate(((-5.9, 4.58), (4.58, -5.9))):
        palm(m, Random(15 + i), Vector((*xy, 0.14)), 6.7, 0.27 if i == 0 else -0.27, 3.33,
             False, detailed=True)
        flowers(m, (*xy, 0.42), 1.32, "coral")


def grove(m):
    terrace(m, "sand")
    rng = Random(181)
    for x, y, h, lean in ((-2, -2, 12, 0.08), (3, -2, 8, -0.38), (-1, 3, 7, 0.3)):
        palm(m, rng, Vector((x, y, 0.09)), h, lean, h * 0.41, False, detailed=True)
    for i in range(7):
        x = 5.56 - i * 1.57
        y = 2.2 + 0.56 * sin(i * 0.84)
        path = Matrix.Translation((x, y, 0)) @ turn(-0.25 + 0.19 * sin(i * 0.96))
        m.prism("coralstone", ((-.62, -.72), (.47, -.9), (.67, -.48), (.54, .63), (-.44, .88), (-.68, .48)),
                0.025, 0.148, path)
    for x, y in ((4.7, 3.55), (2.18, -5.0), (-4.82, -2.89)):
        for i in range(7):
            frame = Matrix.Translation((x, y, 0.12)) @ turn(i * tau / 7)
            m.solid("jade" if i % 2 else "blade2", ((0, 0, 0), (0.56, -0.21, 0.33), (1.54, 0, 0.9),
                                                     (0.56, 0.21, 0.33), (0.52, 0, 0.46)),
                    ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)), frame)
    for i in range(8):
        t = tau * i / 8
        p = (5.14 * cos(t), 5.14 * sin(t), 0.14)
        if i % 2 == 1:
            flowers(m, p, 1.55, "pink" if i == 1 else "coral")
        else:
            orb(m, "bedrock", p, (1.42, 1.13, 0.83))


def lookout(m):
    terrace(m)
    for i in range(16):
        m.box("teak", (-7.5, i * 0.95 - 7.6, 0), (7.5, i * 0.95 - 6.69, 1.35))
    for i in range(3):
        heel = 8.58 - i * 0.54
        m.box("sandstone", (heel, -2.7, 0), (heel + 0.54, 2.7, 0.45 * (i + 1)))
    for s in range(4):
        frame = turn(s * pi / 2)
        for y in (-7, -2.82, 2.82):
            m.box("sandstone", (6.62, y - 0.38, 0.9), (7.38, y + 0.38, 3.84), frame)
            m.box("marble", (6.49, y - 0.51, 3.84), (7.51, y + 0.51, 4.1), frame)
        for a, b in ((-7, -2.82), (-2.82, 2.82), (2.82, 7)):
            if a == -2.82 and not s:
                continue
            for z in (1.67, 3.41):
                m.box("blue", (6.85, a, z), (7.15, b, z + 0.23), frame)
                m.beam("blue", (7, a, z), (7, b, 5.08 - z), 0.21, frame)
    for x in (-5.8, 0.4):
        m.box("teak", (x - 0.21, -5.42, 1), (x + 0.21, -4.96, 8))
    m.box("deck", (-5.55, -5.38, 2.6), (0.27, -3.65, 2.82))
    for x in (-5.51, -0.09):
        m.box("teak", (x, -4.1, 1.3), (x + 0.32, -3.74, 3.52))
        m.box("teak", (x, -5.3, 3.45), (x + 0.32, -3.74, 3.68))
    m.box("marble", (-5.21, -5.21, 2.82), (-0.1, -3.71, 3.2))
    for x in (-4.54, -0.8):
        orb(m, "aqua", (x, -4.9, 3.71), (0.71, 0.28, 0.72))
    for i in range(12):
        m.box("teak", (-5.5 + i * 0.48, -5.31, 1.14), (-5.12 + i * 0.48, -5.1, 4.06))
    for i in range(8):
        x = -6.39 + i * 0.92
        color = "marble" if i % 2 else "aqua"
        m.box(color, (x, -6.1, 7.63), (x + 0.92, -1.73, 7.87))
        orb(m, color, (x + 0.46, -1.8, 7.61), (0.46, 0.09, 0.41))
    for x in (-5.8, 0.4):
        m.beam("teak", (x, -5.2, 5.7), (x, -2, 7.71), 0.18)
    for x, y, bearing in ((2.8, 5.18, pi / 2), (6.15, -4.68, 0)):
        scope = Matrix.Translation((x, y, 0)) @ turn(bearing)
        m.frustum("bronze", (0, 0), 1.37, 1.51, 0.58, 0.53, 24, scope)
        m.frustum("navy", (0, 0), 1.49, 3.87, 0.19, 0.13, 24, scope)
        barrel = scope @ Matrix.Translation((0, 0, 3.83)) @ Matrix.Rotation(1.33, 4, "Y")
        m.frustum("brushed_brass", (0, 0), -0.91, 0.87, 0.24, 0.37, 24, barrel)
        m.frustum("optical_glass", (0, 0), 0.869, 0.89, 0.27, 0.27, 24, barrel)
        m.frustum("navy", (0, 0), -1.01, -0.9, 0.28, 0.28, 24, barrel)
    for x, y in ((-5, 4), (-2, 5), (4, 5)):
        m.frustum("teak", (x, y), 1.35, 4.8, 0.29, 0.18)
        flowers(m, (x, y, 4.36), 2.01, "coral")


def canopy(m, colors, n, r, z, h, origin=IDENTITY, scalloped=True):
    # Radial seams follow the sag in each panel.
    for i in range(n):
        frame = origin @ turn(tau * i / n)
        color = colors[i % len(colors)]
        radius = r * cos(pi / n)
        half = r * sin(pi / n)
        points = []
        faces = []
        for j in range(16):
            t = 0.01 + j * 0.066
            for k in range(13):
                u = k / 6 - 1
                height = z + h * ((1 - t) ** 1.67 - 0.046 * (1 - u * u) * t)
                points.append((t * radius, t * u * half, height))
                if j and k:
                    v = len(points) - 1
                    faces.append((v - 14, v - 1, v, v - 13))
            if j:
                m.beam("gold", points[-14], points[-1], 0.074, frame)
            if not scalloped and j in (4, 7, 10, 13):
                for a in range(len(points) - 13, len(points) - 1):
                    m.beam("violet", points[a], points[a + 1], 0.093, frame)
        m.solid(color, points, faces, frame, True)
        m.beam("gold", (radius, -half, z), (radius, half, z), 0.142, frame)
        if scalloped:
            profile = [(radius, half * cos(j * pi / 32), z - 0.04 - 0.79 * sin(j * pi / 32)) for j in range(33)]
            rim = [(radius, y, z + 0.04) for _, y, _ in profile]
            m.solid(color, profile + rim, [(j, j + 1, j + 34, j + 33) for j in range(32)], frame)
            orb(m, "flame", (radius, -half, z - 0.12), (0.19, 0.19, 0.26), frame)
    m.frustum("gold", (0, 0), z + h - 0.46, z + h + 0.22, 0.57, 0.17, 32, origin)
    orb(m, "gold", (0, 0, z + h + 0.34), (0.34, 0.34, 0.42), origin)


def stairs(m, start, half, n, h, frame=IDENTITY):
    for i in range(n):
        m.box(
            "sandstone",
            (start + 0.63 * (n - i - 1), -half, 0),
            (start + 0.63 * (n - i), half, h * (i + 1) / n + 0.02),
            frame,
        )


def gazebo(m):
    m.frustum("fort", (0, 0), -0.6, 0.85, 7.7, 7.7, 8, smooth=False, turn=pi / 8)
    m.frustum("marble", (0, 0), 0.85, 1.07, 7.81, 7.81, 8, smooth=False, turn=pi / 8)
    stairs(m, 7, 2.69, 3, 1.07, TURN)
    m.frustum("teak", (0, 0), 1.065, 1.108, 7.39, 7.39, 8, smooth=False, turn=pi / 8)
    slope = tan(pi / 8)
    for i in range(8):
        frame = turn(i * pi / 4)
        for z, h, r0, r1 in ((1, 2, 0.54, 0.45), (2, 7.89, 0.28, 0.23), (7.89, 8.73, 0.23, 0.61)):
            m.frustum("marble", (5.78, -2.394), z, h, r0, r1, 16, frame)
        for side in (-1, 1):
            m.beam("marble", (5.78, side * 2.4, 6.24), (5.78, side * 0.58, 8.43), 0.26, frame)
            m.beam("gold", (5.78, side * 2.4, 6.96), (5.78, side * 0.7, 8.43), 0.12, frame)
        m.beam("bronze", (5.78, 0, 8.69), (5.78, 0, 7.6), .12, frame)
        orb(m, "lamp", (5.78, 0, 7.56), (.29, .29, .4), frame)
        for j in range(6):
            x0 = 2.77 + j * 0.58
            x1 = x0 + 0.55
            for u, v in ((-1, 0), (0, 1)):
                m.prism(
                    "deck" if (i + j + v) % 3 else "teak",
                    ((x0, u * (x0 * slope - 0.09) + 0.035), (x1, u * (x1 * slope - 0.09) + 0.035),
                     (x1, v * (x1 * slope - 0.09) - 0.035), (x0, v * (x0 * slope - 0.09) - 0.035)),
                    1.106, 1.15, frame,
                )
        m.beam("brushed_brass", (2.77, 2.77 * slope, 1.139), (6.27, 6.27 * slope, 1.139), 0.065, frame)
        for x, z, color in ((6.49, 1.16, "brushed_brass"), (7.09, 0.78, "bronze"), (7.16, 0.91, "gold")):
            end = x * slope - 0.02
            m.beam(color, (x, -end, z), (x, end, z), 0.106, frame)
        for z, radius in ((1.5, 0.515), (2.02, 0.313), (7.88, 0.269)):
            m.frustum("brushed_brass", (5.78, -2.394), z - 0.044, z + 0.044, radius, radius, 24, frame)
        for z, radius in ((7.34, 0.21), (7.8, 0.21)):
            m.frustum("bronze", (5.78, 0), z, z + 0.088, radius, radius, 16, frame)
        if i != 1:
            for z in (1.36, 3.12):
                m.box("marble", (5.61, -2.42, z), (5.96, 2.42, z + 0.21), frame)
            for y in range(-3, 4):
                m.frustum("marble", (5.78, y * 0.55), 1.55, 3.16, 0.083, 0.097, 12, frame)
            m.box("deck", (4.75, -2.03, 2.08), (5.65, 2.03, 2.31), frame)
            for end in (-1.56, 1.56):
                m.box("teak", (5.17, end, 1), (5.43, end + 0.23, 2.1), frame)
            x, y, _ = frame @ Vector((6.16, 0, 0))
            flowers(m, (x, y, 1.05), 1.33, "pink" if i % 2 else "lilac")
    tile_ring(m, ("cobalt_glaze", "marble", "sea_glaze", "marble"), 24, 1.57, 2.58, 1.112)
    tile_ring(m, ("gold",), 24, 2.59, 2.73, 1.112)
    for i in range(8):
        axis = turn(i * pi / 4)
        m.prism(
            "deck" if i % 2 else "ivory",
            ((0.24, 0), (0.82, -0.25), (1.55, 0), (0.82, 0.25)), 1.106, 1.15, axis,
        )
    m.frustum("gold", (0, 0), 1.11, 1.15, 0.27, 0.27, 8)
    for i in range(8):
        axis = turn(i * pi / 4)
        if i != 1:
            for y in (-1.62, 1.62):
                m.beam("brushed_brass", (5.93, y - .29, 2.23), (5.93, y, 2.77), .065, axis)
                m.beam("brushed_brass", (5.93, y, 2.77), (5.93, y + .29, 2.23), .065, axis)
    canopy(m, ("violet", "plum"), 8, 7.52, 9.01, 3.26, scalloped=False)
    canopy(m, ("violet",), 8, 3.55, 10.64, 2.35, scalloped=False)


def flag(m, x, y, z):
    m.frustum("gold", (x, y), z, z + 2.75, 0.094, 0.076, 16)
    orb(m, "gold", (x, y, z + 2.75), (0.17,) * 3)
    points = [
        (x + 0.34 * sin(t * 0.47), y + t * 0.17, z + 2.54 + 0.2 * sin(t * 0.4) - k * (1.19 - t * 0.051))
        for k in (0, 1)
        for t in range(19)
    ]
    m.solid("coral", points, [(j, j + 1, j + 20, j + 19) for j in range(18)], smooth=True)


def playground(m):
    terrace(m, "sand")
    for x in (-5, -1):
        for y in (-5, -1):
            m.box("aqua", (x - 0.19, y - 0.19, 0), (x + 0.19, y + 0.19, 8.15))
    for i in range(8):
        x = -5.15 + i * 0.54
        m.box("deck", (x, -5.2, 4.96), (x + 0.51, -0.8, 5.3))
    for side in range(4):
        frame = Matrix.Translation((-3, -3, 5.3)) @ turn(side * pi / 2)
        for y in (-1.97, 1.97):
            m.beam("aqua", (2, y, 1.6), (2, y * 0.6, 1.6), 0.19, frame)
            for j in range(2):
                m.frustum("sun", (2, y * (0.63 + j * 0.2)), 0, 1.6, 0.084, 0.084, 12, frame)
        if side in (2, 3):
            for j in range(-3, 4):
                m.box("sun" if j%2 else "marble", (1.95, j*.48-.16, .17), (2.1, j*.48+.16, 1.36), frame)
    m.taper("aqua", (-5.84, -5.84, 8.15), (-0.16, -0.16, 10.56), (0.04, 0.04))
    for i in range(6):
        r = 3.13 - i * 0.4
        m.taper(
            "aqua", (-3 - r, -3 - r, 8 + i * 0.36), (-3 + r, -3 + r, 8.45 + i * 0.36), ((r - 0.48) / r,) * 2
        )
    for i in range(4):
        roof = Matrix.Translation((-3, -3, 0)) @ turn(i * pi / 2)
        for j in (-2, -1, 0, 1, 2):
            m.beam("jade", (2.79, 1.03 * j, 8.24), (.28, .11 * j, 10.53), .095, roof)
        m.beam("sea_glaze", (2.93, -2.88, 8.19), (2.93, 2.88, 8.19), .18, roof)
    flag(m, -3, -3, 10.5)
    for y in (-4.16, -1.84):
        m.beam("teak", (-0.94, y, 5.36), (4.1, y, 0.06), 0.25)
    for i in range(11):
        x = -0.94 + i * 0.5
        m.beam("deck", (x, -4.2, 5.33 - i * 0.52), (x, -1.8, 5.33 - i * 0.52), 0.24)
    for x, w, h, color in (
        (-3, 1.16, 0.19, "orange"),
        (-4.16, 0.1, 0.91, "coral"),
        (-1.84, 0.1, 0.91, "coral"),
    ):
        rings = []
        for i in range(41):
            y = -1 + 8 * i / 40
            z = 5.16 - 4.98 * (0.5 - 0.5 * cos(pi * i / 40))
            rings.append([(x - w, y, z - 0.16), (x - w, y, z + h), (x + w, y, z + h), (x + w, y, z - 0.16)])
        m.loft(color, rings, smooth=False)
    for x in (0.18, 6.48):
        for y in (1.91, 6.5):
            m.beam("teak", (x, y, 0), (x, 4.2, 6.61), 0.38)
    m.beam("aqua", (-0.24, 4.2, 6.52), (6.95, 4.2, 6.52), 0.38)
    for x in (1.77, 4.83):
        for side in (-0.82, 0.82):
            m.frustum("bronze", (x + side, 4.2), 1.6, 6.56, 0.064, 0.064, 12)
        m.box("orange", (x - 0.99, 3.69, 1.52), (x + 0.99, 4.71, 1.79))
        for y in (3.82, 4.04, 4.28, 4.51):
            m.beam("sun", (x-.85, y, 1.8), (x+.85, y, 1.8), .075)
    for x, y in ((5, -6), (4, -5), (5.5, -4.3)):
        m.frustum("courses", (x, y), 0, 1.35, 0.85, 0.64, 12)
        for j in range(6):
            m.frustum(
                "sand", (x + 0.53 * cos(j * tau / 6), y + 0.53 * sin(j * tau / 6)), 1.35, 1.66, 0.134, 0.12, 8
            )
    for i in range(8):
        t = i * pi / 4
        orb(
            m,
            ("coral", "marble", "aqua", "sun")[i % 4],
            (6 + 0.49 * cos(t), -1.33 + 0.49 * sin(t), 0.83),
            (0.36, 0.36, 0.86),
        )
    board = Matrix.Translation((0.57, -1.46, 0.09)) @ Matrix.Rotation(-0.34, 4, "Y")
    m.box("sun", (-0.09, -0.87, 0), (0.11, 0.87, 4.37), board)
    for i in range(7):
        orb(
            m,
            ("coral", "aqua", "blue")[i % 3],
            (0.12, (-1) ** i * 0.42, 0.42 + i * 0.55),
            (0.13, 0.2, 0.2),
            board,
        )
    for x in (-3.65, -2.36, 1.86, 4.75):
        y = 5.95 if x < 0 else 3.82
        m.frustum("terracotta" if x < 0 else "jade", (x, y), 0.025, 0.125, .48, .48, 12)
    for i in range(3):
        m.beam(
            "teak", (-0.95, -4.2 - i * 0.07, 5.36 + i * 0.32), (4.1, -4.2 - i * 0.07, 0.06 + i * 0.32), 0.083
        )
        m.beam(
            "teak", (-0.95, -1.8 + i * 0.07, 5.36 + i * 0.32), (4.1, -1.8 + i * 0.07, 0.06 + i * 0.32), 0.083
        )


def curtains(m, color, frame, z, top, width):
    for side in (-1, 1):
        for i in range(11):
            rings = []
            for j in range(17):
                t = j / 16
                spread = 0.23 + (0.46 if t < 0.35 else 0.77) * abs(t - 0.35) / (0.35 if t < 0.35 else 0.65)
                x = 0.23 * sin(i * 2.5) + 0.18 * sin(t * pi)
                y = side * (width - 0.29 * width * spread * i / 10)
                rings.append(
                    [
                        (x + 0.24 * cos(k * pi / 6), y + 0.23 * sin(k * pi / 6), z + (top - z) * t)
                        for k in range(12)
                    ]
                )
            m.loft(color, rings, frame)
        orb(m, "gold", (0.11, side * (width - 0.27), z + 0.35 * (top - z)), (0.56, 0.67, 0.18), frame)


def stage(m):
    terrace(m, "path", 6.94)
    m.frustum("teak", (0, 0), 0.02, 1.07, 6.61, 6.61, 64)
    m.frustum("deck", (0, 0), 1.07, 1.34, 6.72, 6.72, 64)
    for i in range(-10, 11):
        y = i*.61
        reach = sqrt(6.63**2-y*y)
        m.beam("teak", (-reach, y, 1.342), (reach, y, 1.342), .045)
    stairs(m, 6.14, 2.57, 4, 1.34, TURN)
    frame = TURN @ Matrix.Translation((3, 0, 0))
    for side in (-1, 1):
        y = side * 5.2
        for x in (-6, 0):
            m.frustum("marble", (x, y), 1.16, 8.53, 0.19, 0.17, 18, frame)
            orb(m, "gold", (x, y, 8.3), (0.26,) * 3, frame)
        m.beam("marble", (-6, y, 2.88), (0, y, 2.88), 0.21, frame)
        for z in (1.44, 2.88):
            m.beam("marble", (-6, y, z), (0, y, 4.32 - z), 0.18, frame)
        pos = frame @ Vector((1.31, y, 1.32))
        flowers(m, pos, 1.12, "pink")
        m.frustum("sandstone", pos, 0, 1.44, 0.85, 0.95, 24)
        amp = frame @ Matrix.Translation((-.3, side*4.35, 1.35))
        m.box("slate", (-.77, -.64, 0), (.77, .64, 1.58), amp)
        cone = amp @ Matrix.Translation((.78, 0, .77)) @ Matrix.Rotation(pi/2, 4, "Y")
        m.frustum("bronze", (0, 0), 0, .075, .43, .43, 24, cone)
        m.frustum("shadow", (0, 0), .072, .088, .34, .34, 24, cone)
    for i in range(32):
        x, y = -5.87 + 0.094 * (i - 15.5) ** 2 / 10, (i - 15.5) * 0.327
        m.frustum("velvet", (x, y), 1.28, 8.38, 0.36, 0.29, 18, TURN)
    curtains(m, "velvet", frame, 1.34, 8.39, 5.28)
    canopy(m, ("marble", "coping"), 16, 6.84, 8.91, 4.41)
    drum = TURN @ Matrix.Translation((-1.65, 0, 2.6)) @ Matrix.Rotation(pi / 2, 4, "Y")
    m.frustum("blue", (0, 0), -1, 0.92, 1.24, 1.24, 48, drum)
    m.frustum("marble", (0, 0), 0.92, 0.99, 1.16, 1.16, 48, drum)
    orb(m, "bronze", (0.62, 0.49, 1), (0.26, 0.26, 0.04), drum)
    for side in (-1, 1):
        m.frustum("blue", (-1.72, side * 0.76), 3.57, 4.45, 0.64, 0.64, 32, TURN)
        m.frustum("marble", (-1.72, side * 0.76), 4.45, 4.55, 0.69, 0.69, 32, TURN)
        m.frustum("bronze", (-1.82, side * 2.43), 1.34, 5.01, 0.081, 0.05, 16, TURN)
        orb(m, "gold", (-1.82, side * 2.43, 4.87), (1, 1, 0.11), TURN)
        for k in (-1, 1):
            m.beam("bronze", (-1.82, side * 2.43, 2), (-1.62, side * 2.43 + 0.58 * k, 1.4), 0.063, TURN)
    keys = TURN @ Matrix.Translation((1.07, -2.83, 1.34)) @ turn(-.38)
    for y in (-1.15, 1.15):
        m.beam("bronze", (-.28, y, .05), (.23, y, 1.48), .13, keys)
    m.box("navy", (-.43, -1.42, 1.41), (.56, 1.42, 1.65), keys)
    for i in range(12):
        y = -.99 + i * .18
        m.box("ivory", (.05, y, 1.65), (.57, y + .15, 1.715), keys)
        if i % 7 in (0, 1, 3, 4, 5):
            m.box("shadow", (.01, y + .111, 1.71), (.33, y + .19, 1.78), keys)
    m.frustum("bronze", (2.82, -1.88), 1.34, 4.52, 0.075, 0.058, 24, TURN)
    m.frustum("bronze", (2.82, -1.88), 1.34, 1.44, 0.47, 0.47, 32, TURN)
    orb(m, "bronze", (2.82, -1.88, 4.52), (0.37, 0.18, 0.18), TURN)


def botanical(m):
    terrace(m)
    fountain(m, 0.8)
    for quadrant in range(4):
        frame = turn(quadrant * pi * 0.5)
        m.box("lawn", (2, 2, 0), (7.27, 7.27, 0.21), frame)
        for j in range(5):
            y = 3.47 + j * .77
            m.prism("jade" if j % 2 else "cobalt_glaze",
                    ((0, y - .29), (.34, y), (0, y + .29), (-.34, y)), .055, .105, frame)
        for x, y in ((3.22, 5.75), (5.73, 3.21)):
            m.frustum("terracotta", (x, y), .21, .65, .37, .59, 12, frame)
            m.frustum("gold", (x, y), .64, .76, .61, .61, 12, frame)
            m.frustum("jade", (x, y), .76, 1.89, .43, .035, 18, frame)
        for j in range(4):
            edge = frame @ Matrix.Translation((4.63, 4.63, 0)) @ turn(j * pi / 2)
            m.box("hedge", (-2.64, -2.64, 0.14), (-1.94, 1.94, 1.26), edge)
            for k in range(9):
                orb(m, "leaf", (-2.26, -2.19 + 0.54 * k, 1.25), (0.42, 0.41, 0.32), edge)
        x, y, _ = frame @ Vector((5.97, 5.97, 0))
        for i in range(4):
            m.frustum("blade1" if i % 2 else "blade2", (x, y), 0.31 + i, 2.85 + i, 1.14 - i * 0.12, 0.12, 32)
        for x, y in ((3.65, 4.81), (4.86, 3.66)):
            flowers(m, frame @ Vector((x, y, 0.19)), 1.12, "pink" if quadrant % 2 else "coral")
        for s in (-1, 1):
            m.box("marble", (s * 0.79 - 0.13, 3.11, 0.06), (s * 0.79 + 0.13, 7.61, 0.12), frame)


def carousel(m):
    terrace(m)
    frame = Matrix.Translation((2.67, -2.23, 0))
    for z, h, r0, r1, color in (
        (0, 0.61, 5.01, 4.96, "velvet"),
        (0.61, 0.91, 4.97, 4.97, "gold"),
        (0.91, 1.13, 4.85, 4.85, "deck"),
        (1.13, 6.79, 0.94, 0.94, "velvet"),
        (6.79, 7.29, 4.71, 5.11, "gold"),
    ):
        m.frustum(color, (0, 0), z, h, r0, r1, 64, frame)
    for i in range(8):
        axis = frame @ turn(tau * i / 8)
        m.frustum("gold", (3.48, 0), 1.1, 6.95, 0.085, 0.085, 24, axis)
        m.frustum("gold", (0.96, 0), 1.1, 6.95, 0.079, 0.079, 16, axis)
        horse = axis @ Matrix.Translation((3.48, 0, 2.67 + i % 2 * 0.51))
        coat = ("marble", "teak", "coping", "marble")[i % 4]
        orb(m, coat, (0, 0, 0), (0.37, 0.85, 0.43), horse)
        orb(m, coat, (0, 0.63, 0.48), (0.26, 0.28, 0.64), horse)
        orb(m, coat, (0, 0.96, 0.98), (0.26, 0.46, 0.25), horse)
        for side in (-1, 1):
            m.frustum(coat, (0.17 * side, 0.71), 1.09, 1.47, 0.096, 0.014, 12, horse)
            orb(m, "shadow", (0.23 * side, 0.91, 1.07), (0.064,) * 3, horse)
            for j in (-1, 1):
                joint = (side * 0.22, j * 0.76, -0.61 + side * j * 0.19)
                hoof = (side * 0.22, j * 0.93 - 0.31, -1.05 + side * j * 0.19)
                m.beam(coat, (side * 0.21, j * 0.5, 0.12), joint, 0.18, horse)
                m.beam(coat, joint, hoof, 0.14, horse)
                orb(m, "shadow", hoof, (0.12, 0.17, 0.12), horse)
        orb(m, "aqua" if i % 2 else "coral", (0, -0.04, 0.24), (0.42, 0.47, 0.31), horse)
        orb(m, "teak", (0, -0.87, -0.18), (0.14, 0.16, 0.61), horse)
        for j in range(6):
            orb(m, "gold", (0, 0.26 + j * 0.056, 0.26 + j * 0.177), (0.18, 0.18, 0.15), horse)
    canopy(m, ("coral", "sun"), 16, 5.17, 7.29, 3.83, frame)
    for i in range(16):
        radial = frame @ turn(tau * i / 16)
        m.taper("cerise", (4.87, -.36, 6.99), (5.08, .36, 7.25), (.9, .84), radial)
        orb(m, "brushed_brass", (5.14, 0, 7.14), (.12, .32, .16), radial)
        orb(m, "optical_glass", (5.23, 0, 7.14), (.034, .15, .081), radial)
    for i in range(48):
        radial = frame @ turn(tau * i / 48)
        orb(m, "flame", (4.99, 0, 0.43), (0.12,) * 3, radial)
        if i%2 == 0:
            orb(m, "lamp", (4.98, 0, 7.09), (0.14,) * 3, radial)
    for y in (-2.66, 2.23):
        x = -5.29
        m.box("deck", (x - 1.55, y - 1.83, 0), (x + 1.62, y + 1.83, 4.41))
        m.box("shadow", (x + 1.61, y - 1.31, 1.8), (x + 1.64, y + 1.31, 3.57))
        m.box("marble", (x + 1.62, y - 1.56, 1.78), (x + 2.03, y + 1.55, 1.96))
        for i in range(9):
            m.beam(
                "marble" if i % 2 else "coral",
                (x + 1.51, y - 1.62 + i * 0.41, 4.15),
                (x + 2.58, y - 1.62 + i * 0.41, 3.48),
                0.41,
                depth=0.19,
            )
        for i in range(6):
            yslat = y - 1.32 + i * .45
            m.box("coral" if i % 2 else "ivory", (x + 1.621, yslat, .23), (x + 1.69, yslat + .38, 1.66))
        for yedge in (y - 1.32, y + 1.32):
            m.box("teak", (x + 1.63, yedge - .056, 1.96), (x + 1.7, yedge + .056, 3.61))
        kiosk = Matrix.Translation((x+.03, y, 4.41))
        m.taper("aqua", (-1.83, -2, 0), (1.83, 2, 1.05), (0.04, 0.31), kiosk)
        pantiles(m, "aqua", 1.83, 2, 1.05, .62, kiosk)
        flag(m, x, y, 5.46)
    for i in range(2):
        lantern(m, -4 + i * 9, 6.79, 0)
    flowers(m, (1, 6.59, 0.1), 1.21)


def amphitheatre(m):
    terrace(m, "paving", 8.25)
    frame = TURN @ Matrix.Translation((-1.65, 0, 0))
    m.box("teak", (-4.61, -5.26, 0), (0, 5.26, 1.43), frame)
    for i in range(17):
        m.box("deck", (-4.66, -5.24 + i * 0.62, 1.43), (0.16, -4.65 + i * 0.62, 1.58), frame)
    m.box("navy", (-4.56, -5.16, 1.58), (-4.24, 5.16, 7.04), frame)
    for j in range(27):
        m.frustum("blue", (-4.2, -4.74 + j * 0.36), 1.58, 7.67, 0.26, 0.19, 18, frame)
    curtains(m, "navy", frame, 1.51, 6.68, 4.91)
    for side in (-1, 1):
        m.frustum("sandstone", (0.23, 5.16 * side), 0.1, 6.83, 0.54, 0.42, 32, frame)
        m.box("marble", (-0.48, 5.16 * side - 0.67, 6.33), (0.91, 5.16 * side + 0.67, 6.83), frame)
        pos = frame @ Vector((1.32, side * 5.29, 0.22))
        flowers(m, pos, 1.19)
        flag(m, pos.x, pos.y, 5.96)
        m.frustum("gold", pos, 0, 5.97, 0.082, 0.082, 18)

    def arch(i, r, x):
        return x, r * cos(i * pi / 36), 6.86 + r * 0.55 * sin(i * pi / 36)

    for i in range(36):
        m.solid(
            "navy",
            [arch(i, 5.82, 0.97), arch(i + 1, 5.82, 0.97), arch(i + 1, 5.82, -4.46), arch(i, 5.82, -4.46)],
            [(0, 1, 2, 3)],
            frame,
        )
        for r in (4.73, 5.82):
            m.beam("gold", arch(i, r, 0.98), arch(i + 1, r, 0.98), 0.14, frame)
        m.beam(
            "marble",
            arch(i, 4.73 if i % 2 else 5.82, 0.98),
            arch(i + 1, 5.82 if i % 2 else 4.73, 0.98),
            0.094,
            frame,
        )
        if i % 4 == 2:
            m.beam("blue", arch(i, 5.85, -4.53), arch(i, 5.85, 1.03), 0.09, frame)
            orb(m, "lamp", arch(i, 4.32, 0.14), (0.22,) * 3, frame)
    for side in (-1, 1):
        for i in range(6):
            radius = 3 + i * 1.03
            for j in range(12):
                angle = 0.21 + j * 0.104
                edge = frame @ turn(side * angle)
                m.box(
                    "sandstone",
                    (radius, -radius * 0.051, 0),
                    (radius + 0.99, radius * 0.051, 0.36 + i * 0.22),
                    edge,
                )
                m.box(
                    "coping",
                    (radius, -radius * 0.05, 0.36 + i * 0.22),
                    (radius + 0.97, radius * 0.05, 0.48 + i * 0.22),
                    edge,
                )
                r = radius + .9
                z = .48 + i * .22
                m.box("sea_glaze" if i % 2 else "cobalt_glaze",
                      (r - .19, -r * .038, z - .025), (r + .01, r * .038, z + .19), edge)
    for i in range(12):
        m.box("fort", (3 + i * 0.51, -0.51, 0.01), (3.5 + i * 0.51, 0.51, 0.36 + i * 0.11), frame)
    for x, y in ((4.76, 6.72), (6.72, 4.76)):
        flowers(m, (x, y, 0.01), 1.1, "coral")
    for x, y in ((7, 2), (2, 7)):
        lantern(m, x, y, 0.04)


def museum(m):
    terrace(m)
    # Recessed round windows and voussoirs on the three public facades.
    m.box("courses", (-7, -7.05, 0.03), (2.63, 7.05, 6.69))
    m.box("sandstone", (-7.15, -7.21, 0.1), (2.81, 7.21, 0.49))
    m.box("marble", (-7.21, -7.26, 6.31), (2.93, 7.26, 6.74))
    roof = Matrix.Translation((-2.12, 0, 6.74))
    m.taper("navy", (-5.36, -7.56, 0), (5.36, 7.56, 3.1), (3.58/5.36, 3.58/7.56), roof)
    pantiles(m, "navy", 5.36, 7.56, 3.1, 0, roof, terrace=3.58)
    m.box("navy", (-3.68, -3.68, 3.07), (3.68, 3.68, 3.22), roof)
    for side in (-1, 1):
        for end in (-1, 1):
            m.beam("slate", (side*5.36, end*7.56, .2), (side*3.58, end*3.58, 3.24), .21, roof)
    for i in range(8):
        a = i*tau/8
        m.beam("gold", (-2+1.97*cos(a), 1.97*sin(a), 11.44), (-2, 0, 13.25), .058)
    for side in (-1, 1):
        for x in (-5.15, -2, 0.84):
            m.box("sandstone", (x - 0.18, side * 7.11 - 0.18, 0.3), (x + 0.18, side * 7.11 + 0.18, 6.3))
    frames = [Matrix.Translation((2.63, y, 0)) for y in (-5.58, -3.19, 0, 3.19, 5.58)]
    frames += [Matrix.Translation((x, 7.05, 0)) @ turn(pi / 2) for x in (-6.18, -3.55, -0.5, 1.91)]
    for i, frame in enumerate(frames):
        entrance = i == 2
        z = 0.4 if entrance else 1.43
        r = 1.34 if entrance else 0.73
        m.box("glassblue", (-0.03, -r, z), (0.11, r, 4.04), frame)
        m.frustum(
            "glassblue",
            (0, 0),
            -0.01,
            0.105,
            r,
            r,
            48,
            frame @ Matrix.Translation((0, 0, 4)) @ Matrix.Rotation(pi / 2, 4, "Y"),
        )
        for j in range(12):
            arc = frame @ Matrix.Translation((0, 0, 4)) @ Matrix.Rotation((j + 0.5) * pi / 12, 4, "X")
            m.box("marble", (-0.05, r, -r * 0.145), (0.29, r + 0.25, r * 0.145), arc)
        for y in (-r, r):
            m.box("sandstone", (-0.06, y - 0.11, z), (0.29, y + 0.11, 4), frame)
        m.box("gold", (0.11, -0.052, z), (0.17, 0.052, 4 + r), frame)
        for h in (2.76, 4.04):
            m.box("gold", (0.1, -r, h), (0.19, r, h + 0.1), frame)
    for y in (-.62, .62):
        m.box("navy", (2.77, y - .51, .44), (2.82, y + .51, 2.65))
        for z in (.53, 2.49):
            m.box("brushed_brass", (2.83, y - .5, z), (2.88, y + .5, z + .08))
        orb(m, "brushed_brass", (2.92, y * .25, 1.74), (.11, .083, .15))
    for y in (-2.03, 2.03):
        m.frustum("marble", (3.49, y), 0.05, 6.32, 0.32, 0.26, 32)
        for z in (0.1, 5.93):
            m.frustum("coping", (3.49, y), z, z + 0.38, 0.47, 0.47, 24)
    for z, mat in ((6.31, "marble"), (6.57, "navy")):
        m.prism(
            mat,
            [(-2.51, z), (2.51, z), (0, z + 2.11)],
            -0.54,
            1.49 if mat == "marble" else 1.43,
            Matrix.Translation((3.12, 0, 0)) @ turn(pi / 2) @ Matrix.Rotation(pi / 2, 4, "X"),
        )
    for i in range(8):
        t = tau * i / 8
        needle = Matrix.Translation((4.67, 0, 7.14)) @ Matrix.Rotation(t, 4, "X")
        m.beam("gold", (0, 0, 0), (0, 0, 0.58 if i % 2 == 0 else 0.35), 0.106, needle)
        m.frustum("marble", (-2 + 1.52 * cos(t), 1.52 * sin(t)), 9.84, 11.43, 0.17, 0.17, 16)
    orb(m, "gold", (4.69, 0, 7.14), (0.14, 0.2, 0.2))
    for z in (10.04, 11.26):
        m.frustum("brushed_brass", (-2, 0), z, z + .11, 1.5, 1.5, 8, smooth=False)
    m.frustum("glassblue", (-2, 0), 9.84, 11.47, 1.39, 1.39, 8)
    m.frustum("navy", (-2, 0), 11.43, 13.17, 1.97, 0.12, 8, smooth=False)
    orb(m, "gold", (-2, 0, 13.31), (0.26,) * 3)
    for y in (-5.56, 5.56):
        flowers(m, (4.35, y, 0.16), 1.49)
    frame = Matrix.Translation((5.71, 0, 0)) @ turn(0.32)
    m.frustum("sandstone", (0, 0), 0, 0.54, 1.62, 1.62, 32, frame)
    m.frustum("bronze", (0, 0), 0.53, 3.84, 0.16, 0.13, 24, frame)
    m.beam("bronze", (0, -0.91, 3.14), (0, 0.91, 3.14), 0.22, frame)

    def ring(t, r, z):
        return (0, r * cos(t), z + r * sin(t))

    for i in range(24):
        m.beam("bronze", ring(i * tau / 24, 0.42, 4.02), ring((i + 1) * tau / 24, 0.42, 4.02), 0.14, frame)
        m.beam("bronze", ring(pi + i * pi / 24, 1.27, 2), ring(pi + (i + 1) * pi / 24, 1.27, 2), 0.23, frame)
    for y in (-1.27, 1.27):
        m.frustum("bronze", (0, y), 1.91, 2.51, 0.39, 0.025, 4, frame)


def render(kind: int, output: Path):
    scene = sprite_scene(36, 36, 24)
    scene.render.resolution_x = scene.render.resolution_y = 768
    scene.render.threads = 4
    # Cycles registers its settings at runtime.
    cycles = getattr(scene, "cycles")
    cycles.samples = 64 if kind == 76 else 32
    if kind != 76:
        cycles.adaptive_threshold = .05
    cycles.max_bounces = 4
    for name, color in {
        "bark": "#a66136",
        "scar": "#dea457",
        "rib": "#dabf45",
        "vein": "#bada55",
        "coconut": "#fa8722",
        "husk": "#932a14",
        "blade0": "#094e40",
        "blade1": "#137744",
        "blade2": "#43a130",
        "blade3": "#88c82e",
        "blade4": "#cadd42",
        "pink": "#f81a76",
        "coral": "#ee3e24",
        "lilac": "#ff8fb6",
        "teak": "#884125",
        "blue": "#18629c",
        "navy": "#153568",
        "aqua": "#009899",
        "foam": "#c9ffff",
        "velvet": "#b40825",
        "violet": "#81399b",
        "plum": "#633479",
        "sun": "#ffb415",
        "orange": "#fc5e0c",
        "glassblue": "#1d5479",
    }.items():
        material(name, color, rough=.23 if name == "glassblue" else .85)
    for name, color, rough, metal in (
        ("cobalt_glaze", "#234a81", .34, .05),
        ("sea_glaze", "#57b59c", .34, .05),
        ("jade", "#2c805f", .53, 0),
        ("terracotta", "#c47f52", .74, 0),
        ("ivory", "#fff4cf", .57, 0),
        ("coralstone", "#d3b58c", .82, 0),
        ("brushed_brass", "#be912f", .4, .52),
        ("optical_glass", "#286a82", .24, .24),
        ("cerise", "#9a2547", .47, .04),
    ):
        material(name, color, rough=rough, metal=metal)
    water("pool", "#03aab8", 0.44)
    m = Model()
    BUILDERS[kind](m)
    m.finish(
        {
            mat: 0.058
            for mat in (
                "sandstone",
                "fort",
                "coping",
                "teak",
                "blue",
                "deck",
                "marble",
                "gold",
                "bronze",
                "navy",
                "paving",
                "orange",
                "aqua",
            )
        }
    )
    render_frame(output)


def main():
    with TemporaryDirectory(prefix="island-leisure-") as tmp:
        for filename, columns, kinds in SHEETS:
            frames = []
            for kind in kinds:
                path = Path(tmp) / f"{kind}.png"
                render(kind, path)
                frames.append(str(path))
            save_sheet(frames, columns, ROOT / "art" / filename)


BUILDERS = {
    23: gazebo,
    24: playground,
    34: stage,
    72: botanical,
    73: carousel,
    74: amphitheatre,
    75: museum,
    76: bed,
    77: court,
    78: grove,
    87: lookout,
}
SHEETS = (
    ("leisure-facilities.webp", 4, (23, 24, 34, 72, 73, 74, 75)),
    ("landscape-features.webp", 2, (76, 77, 78, 87)),
)

if __name__ == "__main__":
    main()
