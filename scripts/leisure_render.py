"""Render leisure and landscape miniatures with the resort camera in Blender."""

import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, water
from landmark_render import IDENTITY, MATERIALS, ROOT, Model, material, render_frame, save_sheet, sphere
from palm_render import palm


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


def sign_text(
    text: str,
    style: str,
    size: float,
    position: tuple[float, float, float],
    *,
    facing: float = 0,
) -> None:
    label = bpy.data.curves.new(text, "FONT")
    assert isinstance(label, bpy.types.TextCurve)
    label.body = text
    label.align_x = "CENTER"
    label.align_y = "CENTER"
    label.size = size
    label.extrude = 0.008
    label.bevel_depth = 0.012
    label.materials.append(MATERIALS[style])
    obj = bpy.data.objects.new(text, label)
    obj.location = position
    obj.rotation_euler = (
        turn(facing) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    ).to_euler()
    scene = bpy.context.scene
    assert scene
    scene.collection.objects.link(obj)


def globe_light(m: Model, x: float, y: float, z: float, color: str) -> None:
    m.frustum("bronze", (x, y), 0, 0.33, 0.35, 0.25, 12)
    m.frustum("navy", (x, y), 0.25, z, 0.17, 0.12, 12)
    orb(m, color, (x, y, z), (0.35, 0.35, 0.38))
    m.frustum("bronze", (x, y), z + 0.28, z + 0.43, 0.24, 0.09, 16)


def facade_lights(
    m: Model,
    start: float,
    end: float,
    at: float,
    z: float,
    color: str,
    frame: Matrix = IDENTITY,
) -> None:
    count = round((end - start) * 3) + 1
    for i in range(count):
        y = start + (end - start) * i / (count - 1)
        orb(m, color, (at, y, z), (0.09, 0.10, 0.105), frame)


def helicopter_rides(m: Model) -> None:
    terrace(m, "paving")
    m.box("runway-charcoal", (-6.9, -6.9, 0.08), (6.9, 6.9, 0.16))
    tile_ring(m, ("landing-gold",), 48, 5.2, 5.6, 0.16)
    for x in (-2.2, 2.2):
        m.box("ivory", (x - 0.36, -2.64, 0.17), (x + 0.36, 2.64, 0.21))
    m.box("ivory", (-2.2, -0.37, 0.17), (2.2, 0.37, 0.21))
    for side in range(4):
        frame = turn(side * pi / 2)
        for y in (-4.8, 4.8):
            m.box("landing-gold", (6.14, y - 0.65, 0.17), (6.75, y + 0.65, 0.23), frame)
        m.frustum("navy", (6.95, 6.95), 0.06, 0.34, 0.22, 0.18, 12, frame)
        orb(m, "lamp-amber", (6.95, 6.95, 0.37), (0.16, 0.16, 0.13), frame)
    flag = Matrix.Translation((-6.18, 5.85, 0))
    m.beam("bronze", (0, 0, 0), (0, 0, 3.4), 0.16, flag)
    for i in range(6):
        x = i * 0.38
        m.solid(
            "flight-red" if i % 2 == 0 else "ivory",
            (
                (x, 0, 3.45 - 0.105 * i),
                (x + 0.38, 0, 3.34 - 0.105 * i),
                (x + 0.38, 0.1, 2.93 - 0.045 * i),
                (x, 0.1, 2.98 - 0.045 * i),
            ),
            ((0, 1, 2, 3),),
            flag,
        )
    aircraft = Matrix.Translation((0.1, 0.1, 0)) @ turn(0.32)
    for side in (-1, 1):
        m.beam(
            "bronze",
            (-2.62, side * 1.44, 0.42),
            (2.58, side * 1.44, 0.42),
            0.25,
            aircraft,
        )
        m.beam(
            "bronze",
            (2.58, side * 1.44, 0.42),
            (3.01, side * 1.44, 0.65),
            0.24,
            aircraft,
        )
        for x in (-1.35, 1.6):
            m.beam(
                "brushed_brass",
                (x, side * 1.44, 0.44),
                (x, side * 0.76, 1.33),
                0.23,
                aircraft,
            )
    orb(m, "flight-red", (0.20, 0, 2.13), (3.0, 1.42, 1.26), aircraft)
    orb(m, "ivory", (0.35, 0, 1.62), (2.73, 1.36, 0.61), aircraft)
    orb(m, "cockpit", (1.52, 0, 2.54), (1.55, 1.29, 0.87), aircraft)
    for y in (-1.34, 1.34):
        orb(m, "cockpit", (-0.50, y, 2.55), (1.05, 0.085, 0.42), aircraft)
        m.beam("ivory", (1.23, y, 2.05), (0.69, y, 3.17), 0.11, aircraft)
        orb(m, "lamp-amber", (2.72, y * 0.49, 1.52), (0.25, 0.19, 0.13), aircraft)
    m.beam("flight-red", (-1.9, 0, 2.33), (-6.14, 0, 3.06), 0.56, aircraft, depth=0.64)
    m.solid(
        "flight-red",
        ((-6.19, 0, 2.64), (-6.19, 0, 4.15), (-5.71, 0, 4.19), (-4.98, 0, 2.86)),
        ((0, 1, 2, 3),),
        aircraft,
    )
    for blade in range(3):
        frame = (
            aircraft
            @ Matrix.Translation((-6.09, 0.21, 3.38))
            @ Matrix.Rotation(blade * tau / 3, 4, "Y")
        )
        m.beam("navy", (0, 0, 0), (0, 0, 1.06), 0.16, frame)
        m.beam("ivory", (0, 0, 0.81), (0, 0, 1.06), 0.18, frame)
    m.beam("bronze", (-0.31, 0, 3.25), (-0.31, 0, 4.22), 0.29, aircraft)
    rotor = aircraft @ Matrix.Translation((-0.31, 0, 4.22)) @ turn(0.38)
    for blade in range(4):
        frame = rotor @ turn(blade * pi / 2)
        m.prism(
            "rotor",
            ((0.35, -0.19), (6.2, -0.06), (6.26, 0.26), (0.35, 0.3)),
            0,
            0.11,
            frame,
        )
        m.prism(
            "ivory",
            ((5.61, -0.07), (6.2, -0.06), (6.26, 0.26), (5.61, 0.26)),
            0.11,
            0.14,
            frame,
        )


def beach_chair(m: Model, x: float, y: float, angle: float, dye: str) -> None:
    frame = Matrix.Translation((x, y, 0.10)) @ turn(angle)
    m.taper("teak", (-1.78, -1.32, 0), (1.78, 1.32, 0.65), (0.97, 0.96), frame)
    for side in (-1, 1):
        y = side * 1.26
        m.taper(
            "wicker", (-1.62, y - 0.17, 0.59), (0.94, y + 0.17, 2.39), (0.93, 1), frame
        )
        for z in (0.72, 0.92, 1.12, 1.32, 1.52):
            m.beam("straw-trim", (-1.58, y, z), (0.86, y, z), 0.075, frame)
    m.box("wicker", (-1.75, -1.34, 0.58), (-1.53, 1.34, 2.89), frame)
    m.box(dye, (-1.47, -1.20, 0.64), (1.08, 1.20, 0.84), frame)
    m.box("ivory", (0.99, -0.70, 0.84), (1.32, 0.71, 1.00), frame)
    # The striped fabric rolls into the hood above the wicker seat.
    for i in range(7):
        left = (i - 3.5) * 0.394
        right = left + 0.393
        profile = (
            (-1.77, 2.21),
            (-1.61, 3.23),
            (-0.94, 3.92),
            (-0.18, 3.97),
            (0.62, 3.42),
            (1.04, 2.91),
        )
        points = [(xx, yy, z) for xx, z in profile for yy in (left, right)]
        m.solid(
            dye if i % 2 == 0 else "ivory",
            points,
            [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(len(profile) - 1)],
            frame,
            True,
        )
        m.box(
            dye if i % 2 == 0 else "ivory",
            (0.86, left, 2.70),
            (1.03, right, 2.95),
            frame,
        )
    for side in (-1, 1):
        y = side * 1.385
        m.beam("ivory", (-1.75, y, 2.31), (-1.58, y, 3.24), 0.11, frame)
        m.beam("ivory", (-1.58, y, 3.24), (-0.93, y, 3.93), 0.11, frame)
        m.beam("ivory", (-0.93, y, 3.93), (-0.17, y, 3.97), 0.10, frame)
        m.beam("ivory", (-0.17, y, 3.97), (0.61, y, 3.42), 0.10, frame)
        m.beam("ivory", (0.61, y, 3.42), (1.03, y, 2.88), 0.11, frame)


def beach_chairs(m: Model) -> None:
    m.taper("beach-sand", (-7.66, -7.66, -0.29), (7.66, 7.66, 0.09), (0.985, 0.985))
    for x, y, angle, color in (
        (-3.6, -3.45, 0.04, "flight-red"),
        (-3.7, 0.8, 0.10, "cobalt_glaze"),
        (-3.42, 4.66, -0.10, "violet"),
        (1.38, -3.35, 0.19, "canvas-orange"),
        (1.29, 0.74, 0.21, "aqua"),
        (1.44, 4.45, 0.16, "royal-yellow"),
    ):
        beach_chair(m, x, y, angle, color)
    for x, y, z in ((4.3, -2.3, 0.12), (4.15, 1.45, 0.12), (4.41, 5.19, 0.12)):
        m.box("teak", (x - 0.37, y - 0.52, z), (x + 0.37, y + 0.52, z + 0.48))
        m.box("ivory", (x - 0.4, y - 0.55, z + 0.48), (x + 0.40, y + 0.55, z + 0.57))
        orb(m, "aqua", (x, y, z + 0.72), (0.16, 0.16, 0.2))
    for i in range(7):
        x = 5.2 + 0.24 * (i % 2)
        y = -5.9 + i * 0.65
        m.box("sandstone", (x - 0.14, y - 0.2, 0.10), (x + 0.14, y + 0.2, 0.127))


def lifeguard_tower(m: Model) -> None:
    m.taper("beach-sand", (-7.7, -7.7, -0.28), (7.7, 7.7, 0.06), (0.98, 0.98))
    for x in (-2.3, 2.3):
        for y in (-2.3, 2.3):
            m.beam("ivory", (x * 1.33, y * 1.33, 0.12), (x, y, 6.66), 0.36)
    for y in (-2.3, 2.3):
        m.beam("ivory", (-3.00, y * 1.3, 0.53), (2.36, y, 5.83), 0.24)
        m.beam("ivory", (3.00, y * 1.3, 0.53), (-2.36, y, 5.83), 0.24)
    for x in (-2.3, 2.3):
        m.beam("ivory", (x * 1.3, -3.00, 0.53), (x, 2.36, 5.83), 0.24)
    for i in range(14):
        x = -3 + i * 0.48
        m.box("teak", (x, -3.3, 6.18), (x + 0.45, 3.3, 6.41))
    for side in range(4):
        frame = turn(side * pi / 2)
        m.box("ivory", (3.18, -3.23, 6.42), (3.31, 3.23, 6.65), frame)
        m.box("ivory", (3.17, -3.23, 7.58), (3.32, 3.23, 7.78), frame)
        for y in (-3.2, -2.1, -1.05, 0, 1.05, 2.1, 3.2):
            m.box("ivory", (3.19, y - 0.11, 6.44), (3.31, y + 0.11, 7.7), frame)
    m.box("ivory", (-2.48, -2.18, 6.40), (2.30, 2.18, 9.45))
    for side in range(4):
        frame = turn(side * pi / 2)
        for y in (-1.59, -0.52, 0.52, 1.59):
            m.box("cockpit", (2.29, y - 0.47, 7.73), (2.51, y + 0.47, 9.03), frame)
            m.beam(
                "sea_glaze",
                (2.52, y - 0.37, 7.98),
                (2.52, y + 0.36, 8.68),
                0.081,
                frame,
            )
        m.box("flight-red", (2.44, -2.30, 7.22), (2.52, 2.30, 7.49), frame)
    m.taper("ivory", (-3.44, -3.22, 9.37), (3.44, 3.22, 11.42), (0.177, 0.177))
    m.box("flight-red", (-3.46, -3.24, 9.36), (3.46, 3.24, 9.59))
    m.beam("bronze", (-2.41, -2.28, 9.55), (-2.41, -2.28, 12.13), 0.13)
    m.solid(
        "flight-red",
        ((-2.43, -2.24, 12.12), (-0.55, -2.22, 11.79), (-2.43, -2.24, 11.19)),
        ((0, 1, 2),),
    )
    frame = turn(-pi / 2)
    for i in range(12):
        x = 6.71 - i * 0.29
        z = 0.38 + i * 0.524
        m.box("teak", (x - 0.21, -0.71, z), (x + 0.21, 0.71, z + 0.16), frame)
    for y in (-0.78, 0.78):
        m.beam("ivory", (7.0, y, 0.06), (3.44, y, 6.31), 0.23, frame)
        m.beam("ivory", (7.0, y, 1.3), (3.44, y, 7.5), 0.15, frame)
        for i in range(4):
            x = 6.85 - i * 1.1
            z = 0.64 + i * 1.65
            m.beam("ivory", (x, y, z), (x, y, z + 0.97), 0.13, frame)
    board = Matrix.Translation((4.9, 4.7, 0)) @ turn(0.22)
    orb(m, "flight-red", (0, 0, 0.29), (2.14, 0.44, 0.22), board)
    orb(m, "royal-yellow", (0, 0, 0.46), (1.71, 0.075, 0.035), board)


def arcade_machine(m: Model, x: float, y: float, facing: float, hue: str) -> None:
    frame = Matrix.Translation((x, y, 0.15)) @ turn(facing)
    m.box("navy", (-0.54, -0.54, 0), (0.55, 0.54, 2.62), frame)
    m.solid(
        hue,
        (
            (-0.60, -0.61, 0),
            (0.61, -0.61, 0),
            (0.68, -0.61, 1.23),
            (0.44, -0.61, 1.65),
            (0.36, -0.61, 2.44),
            (0.62, -0.61, 2.58),
            (0.54, -0.61, 2.76),
            (-0.60, -0.61, 2.76),
        ),
        ((0, 1, 2, 3, 4, 5, 6, 7),),
        frame,
    )
    m.box(hue, (0.48, -0.59, 2.50), (0.66, 0.59, 2.73), frame)
    m.box("monitor-glow", (0.55, -0.45, 1.66), (0.61, 0.45, 2.31), frame)
    m.box("ivory", (0.61, -0.135, 1.87), (0.625, 0.13, 2.09), frame)
    m.box("violet", (0.46, -0.59, 1.27), (0.84, 0.59, 1.49), frame)
    m.beam("bronze", (0.68, -0.23, 1.48), (0.68, -0.23, 1.68), 0.09, frame)
    orb(m, "flight-red", (0.68, -0.23, 1.70), (0.10, 0.10, 0.09), frame)
    for y in (0.15, 0.32):
        orb(m, "lamp-amber", (0.68, y, 1.51), (0.10, 0.07, 0.033), frame)


def arcade(m: Model) -> None:
    terrace(m, "runway-charcoal")
    for x in (-6.8, 6.8):
        for y in (-6.7, 6.7):
            globe_light(m, x, y, 3.98, "lamp-amber")
    m.box("aqua", (-5.63, -5.16, 0.12), (4.12, -4.69, 7.08))
    m.box("navy", (-5.63, -5.15, 0.1), (-5.24, 5.20, 7.15))
    m.box("navy", (-5.61, 4.64, 0.06), (0.88, 5.16, 7.05))
    m.box("royal-yellow", (-5.48, -4.51, 0.09), (3.92, 4.53, 0.15))
    for i in range(7):
        y = -3.74 + i * 1.21
        arcade_machine(m, -3.58, y, 0, ("violet", "flight-red", "aqua")[i % 3])
    for x, y, hue in (
        (1.41, -2.72, "violet"),
        (1.41, -1.14, "aqua"),
        (1.33, 2.62, "flight-red"),
        (3.69, 2.57, "royal-yellow"),
    ):
        arcade_machine(m, x, y, 0, hue)
    for y in (-4.60, 4.60):
        m.box("brick", (4.13, y - 0.31, 0.12), (4.67, y + 0.31, 6.95))
    for x in (-5.89, -3.6, -1.45, 0.67, 2.77):
        m.box("aqua", (x, -5.59, 7.05), (x + 2.16, 5.58, 7.35))
        m.box("navy", (x, -5.37, 7.35), (x + 1.96, 5.37, 7.42))
    m.box("navy", (4.65, -5.69, 6.06), (4.92, 5.70, 7.54))
    m.box("lamp-green", (4.90, -5.65, 6.11), (4.99, 5.66, 6.24))
    m.box("lamp-cyan", (4.90, -5.65, 7.32), (4.99, 5.66, 7.46))
    sign_text("ARCADE", "lamp-green", 1.98, (5.01, 0, 6.82))
    for y in (-3.87, 0, 3.87):
        m.box("lamp-violet", (5.11, y - 0.58, 0.16), (5.37, y + 0.57, 0.23))
    for y in (-7.07, 7.07):
        m.box("sandstone", (1.31, y - 0.15, 0), (5.61, y + 0.15, 0.54))
    for y in (-1.9, -0.9, 0.1, 1.1, 2.1):
        m.box("ivory", (6.59, y, 0.09), (7.67, y + 0.48, 0.155))


def casino(m: Model) -> None:
    terrace(m, "paving")
    for y in (-5.62, 5.62):
        m.taper("marble", (4.86, y - 1.32, 0.02), (7.24, y + 1.32, 0.58), (0.97, 0.92))
        flowers(m, (6.10, y, 0.47), 0.95, "coral")
    m.box("velvet", (4.40, -1.64, 0.05), (7.85, 1.64, 0.13))
    for z, low, high, mat in (
        (0.05, 5.52, 5.78, "sandstone"),
        (0.34, 5.32, 5.32, "marble"),
        (4.92, 5.30, 5.78, "marble"),
        (5.27, 5.78, 5.78, "marble"),
        (5.66, 5.80, 5.58, "gold"),
    ):
        m.frustum(mat, (0, 0), z, z + (0.29 if z < 4.9 else 0.39), low, high, 48)
    m.frustum("casino-glass", (0, 0), 0.63, 4.92, 4.85, 5.14, 48)
    for i in range(20):
        angle = i * tau / 20
        frame = turn(angle) @ Matrix.Translation((5.12, 0, 0))
        m.frustum("ivory", (0, 0), 0.66, 4.73, 0.29, 0.23, 20, frame)
        m.frustum("marble", (0, 0), 4.68, 4.92, 0.32, 0.32, 24, frame)
        if i % 2 == 1:
            m.box("lamp-amber", (-0.27, -0.33, 3.6), (-0.12, 0.33, 4.33), frame)
    m.box("casino-glass", (4.34, -1.31, 0.49), (5.24, 1.30, 3.66))
    for y in (-1.38, 0, 1.38):
        m.box("gold", (5.19, y - 0.05, 0.51), (5.32, y + 0.05, 3.61))
    m.taper("marble", (4.99, -2.36, 3.58), (6.30, 2.36, 4.39), (0.83, 0.91))
    m.box("velvet", (5.65, -2.29, 3.61), (6.40, 2.29, 3.96))
    facade_lights(m, -2.18, 2.18, 6.42, 3.64, "lamp-amber")
    sign_text("CASINO", "lamp-amber", 0.91, (6.43, 0, 3.84))
    m.frustum("roul-wood", (0, 0), 5.96, 6.18, 5.63, 5.38, 64)
    m.frustum("roul-wood", (0, 0), 6.18, 6.24, 4.74, 4.57, 64)
    tile_ring(m, ("gold",), 72, 4.90, 5.53, 6.23)
    tile_ring(m, ("ivory", "roul-wood"), 36, 4.53, 4.93, 6.235)
    tile_ring(m, ("flight-red", "roulette-black"), 36, 2.31, 4.57, 6.239)
    tile_ring(m, ("gold",), 72, 2.24, 2.40, 6.272)
    m.frustum("roul-wood", (0, 0), 6.27, 6.36, 2.06, 2.06, 48)
    m.frustum("gold", (0, 0), 6.35, 7.58, 1.14, 0.31, 32)
    orb(m, "gold", (0, 0, 7.81), (0.34, 0.34, 0.38))
    for i in range(4):
        frame = turn(i * pi / 2 + 0.25)
        m.beam("gold", (0.27, 0, 7.52), (1.51, 0, 7.52), 0.13, frame)
        orb(m, "gold", (1.56, 0, 7.52), (0.22, 0.22, 0.22), frame)
    orb(m, "ivory", (2.99, 2.72, 6.49), (0.18, 0.18, 0.19))


def disco(m: Model) -> None:
    terrace(m, "disco-plaza")
    for x in range(12):
        for y in range(11):
            if (3 * x + y) % 5 == 0:
                px, py = x * 0.99 - 5.64, y * 1.25 - 6.26
                dye = ("lamp-violet", "aqua", "navy")[(x + y) % 3]
                m.box(dye, (px, py, 0.075), (px + 0.68, py + 0.69, 0.10))
    m.box("navy", (-5.91, -5.66, 0.14), (4.90, 5.66, 7.49))
    m.box("night-glass", (-5.73, -5.73, 0.65), (4.72, 5.73, 6.12))
    for facing, wall, lower, upper in (
        (0, 4.95, -5.57, 5.57),
        (pi / 2, 5.79, -5.85, 4.91),
    ):
        frame = turn(facing)
        for index in range(8):
            offset = lower + 0.16 + (upper - lower - 0.32) * index / 7
            m.box(
                "lamp-violet",
                (wall, offset - 0.066, 0.45),
                (wall + 0.06, offset + 0.066, 6.4),
                frame,
            )
        for z in (0.53, 5.84, 6.12, 7.45):
            m.box(
                "lamp-cyan",
                (wall - 0.05, lower, z),
                (wall + 0.06, upper, z + 0.13),
                frame,
            )
    m.box("navy", (-6.21, -5.92, 7.5), (5.25, 5.92, 7.76))
    m.box("disco-plaza", (-5.95, -5.72, 7.76), (4.98, 5.71, 7.82))
    for x in (-4.73, -2.11, 0.51, 3.13):
        for y in (-4.49, -2.31, -0.13, 2.05, 4.23):
            m.box("night-glass", (x, y, 7.82), (x + 1.9, y + 1.68, 7.88))
    m.box("velvet", (4.91, -2.06, 0.15), (6.80, 2.06, 0.205))
    m.box("night-glass", (4.91, -1.61, 0.20), (5.00, 1.61, 3.52))
    m.box("lamp-cyan", (5.00, -0.065, 0.45), (5.050, 0.065, 3.41))
    m.box("navy", (4.92, -2.70, 4.37), (5.58, 2.70, 5.96))
    facade_lights(m, -2.58, 2.58, 5.61, 4.48, "lamp-violet")
    sign_text("DISCO", "lamp-violet", 1.38, (5.62, 0, 5.22))
    for y in (-5.12, 5.13):
        m.taper("brick", (5.03, y - 0.91, 0.09), (6.49, y + 0.91, 4.64), (0.91, 0.95))
        for z, r in ((1.19, 0.56), (2.53, 0.55), (3.81, 0.39)):
            m.frustum(
                "night-glass",
                (0, 0),
                0,
                0.19,
                r,
                r,
                20,
                Matrix.Translation((6.47, y, z)) @ Matrix.Rotation(pi / 2, 4, "Y"),
            )
    for x in (-4.32, 3.49):
        for y in (-4.19, 4.19):
            m.frustum("navy", (x, y), 7.84, 8.69, 0.42, 0.33, 12)
            orb(m, "lamp-violet", (x, y, 8.63), (0.27, 0.27, 0.28))
    m.frustum("chrome", (-0.38, 0.92), 7.84, 8.49, 0.14, 0.14, 12)
    orb(m, "chrome", (-0.38, 0.92, 9.01), (0.77, 0.77, 0.77))
    for grade in range(1, 8):
        angle = grade * pi / 8
        for index in range(12):
            azimuth = index * tau / 12
            radius = 0.76 * sin(angle)
            point = (
                -0.38 + radius * cos(azimuth),
                0.92 + radius * sin(azimuth),
                9.01 + 0.76 * cos(angle),
            )
            hue = ("lamp-cyan", "chrome", "lamp-violet", "chrome")[(grade + index) % 4]
            orb(m, hue, point, (0.095, 0.095, 0.095))


def theatre_mask(
    m: Model,
    center: tuple[float, float],
    z: float,
    dye: str,
    smile: bool,
    *,
    rotation: float,
) -> None:
    frame = Matrix.Translation((*center, z)) @ turn(rotation) @ Matrix.Scale(1.39, 4)
    m.taper(dye, (-0.87, -0.99, 0), (0.91, 0.99, 0.23), (0.95, 0.93), frame)
    for x in (-0.42, 0.42):
        orb(m, "night-glass", (x, 0.32, 0.24), (0.18, 0.25, 0.057), frame)
    for i in range(7):
        a = -1 + i / 3
        yy = -0.33 + (0.23 * a * a if smile else -0.18 * a * a)
        orb(m, "night-glass", (a * 0.52, yy, 0.243), (0.13, 0.095, 0.052), frame)


def theatre(m: Model) -> None:
    terrace(m,"paving")
    for x,y in ((-5.92,6.15),(6.12,-6.1)):
        m.taper("marble",(x-.81,y-.81,.04),(x+.81,y+.81,.60),(.97,.97))
        flowers(m,(x,y,.51),.73,"pink")
    outline=[(5.36*cos(i*tau/48),4.85*sin(i*tau/48)) for i in range(48)]
    m.prism("theatre-stone",outline,.11,5.42)
    m.prism("teal-roof",[(x*1.04,y*1.05) for x,y in outline],5.42,5.69)
    for i in range(16):
        angle=i*tau/16
        frame=turn(angle) @ Matrix.Translation((5.11,0,0))
        m.box("marble",(-.22,-.13,.50),(.21,.13,5.18),frame)
        m.box("night-glass",(.11,-.47,2.16),(.17,.47,3.07),frame)
    # A raked fly loft gives the theatre a taller silhouette over the lobby.
    loft=[(-4.67,-3.8),(1.71,-3.8),(3.35,-2.32),(3.35,2.32),(1.71,3.8),(-4.67,3.8)]
    m.prism("theatre-stone",loft,4.37,7.88)
    m.prism("teal-roof",[(x*1.05,y*1.07) for x,y in loft],7.88,8.17)
    for i in range(12):
        y=(i-5.5)*.61
        m.beam("sea_glaze",(-4.72,y,8.18),(2.62,y*.91,8.19),.065)
    theatre_mask(m,(-1.46,-1.18),8.20,"violet",True,rotation=.35)
    theatre_mask(m,(.49,.72),8.20,"royal-yellow",False,rotation=-.37)
    m.box("night-glass",(3.97,-2.04,.17),(5.31,2.04,3.30))
    for y in (-2.02,-1.04,0,1.04,2.02):
        m.box("gold",(5.32,y-.041,.24),(5.42,y+.04,3.29))
    m.box("marble",(4.62,-2.68,3.23),(6.50,2.68,4.46))
    m.box("velvet",(5.31,-2.65,3.44),(6.54,2.65,4.06))
    facade_lights(m,-2.56,2.56,6.56,3.46,"lamp-amber")
    sign_text("THEATRE","ivory",.86,(6.57,0,3.77))
    m.box("velvet",(5.39,-1.55,.13),(7.82,1.55,.21))
    for y in (-3.69,3.63):
        m.box("teak",(5.08,y-.47,.13),(5.45,y+.47,2.72))
        m.box("lamp-amber",(5.46,y-.42,1.12),(5.49,y+.42,2.61))
        m.box("violet",(5.49,y-.34,1.24),(5.52,y+.34,2.48))


def render(kind: int, output: Path):
    scene = sprite_scene(36, 36, 24)
    scene.render.resolution_x = scene.render.resolution_y = 1024 if kind in LEISURE_KINDS else 768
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
    if kind in LEISURE_KINDS:
        venue_materials()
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


def venue_materials() -> None:
    for name, color, roughness, metallic, emission in (
        ("runway-charcoal", "#3c4043", .93, 0, 0),
        ("flight-red", "#d91e29", .43, .13, 0),
        ("landing-gold", "#f2bd32", .81, 0, 0),
        ("cockpit", "#15405a", .26, .14, 0),
        ("rotor", "#1e2b32", .42, .22, 0),
        ("beach-sand", "#d9b581", .94, 0, 0),
        ("wicker", "#c0884a", .86, 0, 0),
        ("straw-trim", "#e2b97e", .85, 0, 0),
        ("canvas-orange", "#df792c", .94, 0, 0),
        ("royal-yellow", "#f3c224", .76, 0, 0),
        ("brick", "#a55e43", .89, 0, 0),
        ("disco-plaza", "#3e2c61", .81, 0, 0),
        ("monitor-glow", "#32e8c1", .36, 0, 1.1),
        ("lamp-amber", "#ffc34d", .34, 0, 1.3),
        ("lamp-cyan", "#1cc4ff", .31, 0, .88),
        ("lamp-violet", "#ec53fd", .32, 0, 1.2),
        ("lamp-green", "#83f52c", .37, 0, .98),
        ("casino-glass", "#a9512c", .24, .17, .18),
        ("roul-wood", "#6f3a1f", .42, .15, 0),
        ("roulette-black", "#1e1a28", .51, .10, 0),
        ("night-glass", "#232a62", .26, .13, 0),
        ("theatre-stone", "#e2decc", .70, 0, 0),
        ("teal-roof", "#19788a", .39, .18, 0),
        ("chrome", "#a0c5dd", .20, .84, 0),
    ):
        material(name, color, rough=roughness, metal=metallic, glow=emission, vary=.15, grain=2.6)


def main():
    with TemporaryDirectory(prefix="island-leisure-") as tmp:
        for filename, columns, kinds in SHEETS:
            if "--leisure-only" in sys.argv and kinds != LEISURE_KINDS:
                continue
            frames = []
            for kind in kinds:
                path = Path(tmp) / f"{kind}.png"
                render(kind, path)
                frames.append(str(path))
            save_sheet(frames, columns, ROOT / "art" / filename)


BUILDERS = {
    23: helicopter_rides,
    24: beach_chairs,
    34: lifeguard_tower,
    72: arcade,
    73: casino,
    74: disco,
    75: theatre,
    76: bed,
    77: court,
    78: grove,
    87: lookout,
}
LEISURE_KINDS = (23, 24, 34, 72, 73, 74, 75)
SHEETS = (
    ("leisure-facilities.webp", 4, LEISURE_KINDS),
    ("landscape-features.webp", 2, (76, 77, 78, 87)),
)

if __name__ == "__main__":
    main()
