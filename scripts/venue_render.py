"""Render the moving features of island buildings at twenty times game size."""

from collections.abc import Callable
from math import atan2, cos, pi, sin, tau
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fleet_render import limb, paints
from garden_render import water
from island_render import curve
from landmark_render import IDENTITY, MATERIALS, ROOT, Model, material, render_frame, save_webp, setup, socket, sphere
from venue_animation import BLANK_FRAMES, FRAME_SIZES, GROUPS, RENDER_SCALE, SHEETS


def palette() -> None:
    paints()
    for name, color in (
        ("mint", "#35ffe5"),
        ("rose", "#ff277f"),
        ("lemon", "#ffb31f"),
        ("ice", "#9bddff"),
        ("violet", "#924aff"),
    ):
        material(name, color, glow=.67, rough=.23, vary=.09, grain=4)
    material("brass", "#d8a648", metal=.83, rough=.29, vary=.26, grain=4.1)
    material("walnut", "#713e29", vary=.34, grain=2.4)
    material("turf", "#3a8a52", vary=.45, grain=8)
    material("fairway", "#488c56", vary=.22, grain=9)
    material("fabric", "#29445f", rough=.78, vary=.19, grain=11)
    material("paving", "#c6b391", blocks=.77, rough=.78, vary=.23, grain=3.5)
    material("plum", "#562a69", rough=.36, metal=.39, vary=.24)
    material("pool", "#246e8c", rough=.33, blocks=.58, vary=.33)
    material("chrome", "#b9c8c8", rough=.28, metal=.82, vary=.18, grain=4.2)
    material("graphite", "#263745", rough=.46, metal=.51, vary=.26, grain=6)
    material("pane", "#204159", rough=.18, metal=.32, vary=.26, grain=.8)
    material("roof", "#3b5360", rough=.43, metal=.41, vary=.29, grain=3)
    material("safety", "#e6b337", rough=.54, vary=.18, grain=4)
    material("enamel", "#1c303b", rough=.27, metal=.18, vary=.18, grain=2)
    material("asphalt", "#4c4b49", rough=.92, vary=.28, grain=8)
    material("skin", "#db9659", grain=3, vary=0.08)
    water("surf", "#0c8bae", .42)
    for name in ("pane", "plum", "pool", "coral", "azure", "sun", "surf"):
        tree = MATERIALS[name].node_tree
        assert tree is not None
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        socket(shader.inputs, "Coat Weight").default_value = .34
        socket(shader.inputs, "Coat Roughness").default_value = .14


def turn(angle):
    return Matrix.Rotation(angle, 4, "Z")


def orb(m, mat, p, r, transform=IDENTITY):
    sphere(m, mat, p, (r, r, r), transform)


def letters(word, mat, width, x, y, z, transform=IDENTITY):
    font = bpy.data.curves.new("letters", "FONT")
    assert isinstance(font, bpy.types.TextCurve)
    font.body = word
    font.align_x = "CENTER"
    font.align_y = "CENTER"
    font.extrude = 0.025
    font.bevel_depth = 0.012
    font.resolution_u = 16
    font.bevel_resolution = 6
    font.materials.append(MATERIALS[mat])
    label = bpy.data.objects.new("sign", font)
    scene = bpy.context.scene
    assert scene and bpy.context.view_layer
    scene.collection.objects.link(label)
    bpy.context.view_layer.update()
    scale = width / label.dimensions.x
    label.matrix_world = (
        transform @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(pi / 2, 4, "X") @ Matrix.Scale(scale, 4)
    )


def crane(m, phase):
    t = tau * phase / 20
    m.box("paving", (-3, -3, 0), (3, 3, 1), turn(pi / 4))
    m.frustum("rubber", (0, 0), 1, 1.5, 2.5, 2.25, 64)
    for i in range(8):
        a = turn(i * tau / 8)
        m.frustum("chrome", (2.12, 0), 1.36, 1.68, .24, .24, 12, a)
    tower = turn(.39)
    for side in (-1, 1):
        m.beam("graphite", (.46 * side, 1.48, 1.5), (.46 * side, 1.48, 20),
               .13, tower)
    for z in range(2, 20):
        m.beam("chrome", (-.49, 1.49, z), (.49, 1.49, z), .15, tower)
    for i in range(4):
        side = turn(i * pi / 2 + 0.39)
        m.box("sun", (1.04, 1.04, 1.4), (1.46, 1.46, 21), side)
        for j in range(8):
            z = 1.5 + j * 2.35
            m.beam("sun", (-1.25, 1.24, z), (1.25, 1.24, z), 0.26, side)
            s = (-1) ** j
            m.beam("sun", (-1.25 * s, 1.24, z), (1.25 * s, 1.24, z + 2.35), 0.31, side)
            for x in (-1.23, 1.23):
                m.box("brass", (x-.26, 1.43, z-.2), (x+.26, 1.57, z+.2), side)
                m.beam("graphite", (x, 1.51, z), (x, 1.66, z), .17, side)
    m.frustum("graphite", (0, 0), 20.1, 21, 2, 2, 64)
    boom = turn(0.44 * sin(t))
    for s in (-1, 1):
        m.box("sun", (-14, s * 0.8 - 0.18, 21), (15, s * 0.8 + 0.18, 21.38), boom)
        for i in range(14):
            x = 2 * i - 14
            m.beam("sun", (x, s * 0.8, 21.2), (x + 1, 0, 23.2), 0.26, boom)
            m.beam("sun", (x + 1, 0, 23.2), (x + 2, s * 0.8, 21.2), 0.26, boom)
        m.beam("sun", (s * 2, 0, 22), (0, 0, 27), 0.42, boom)
        m.beam("graphite", (s * 13, 0, 22), (0, 0, 27), 0.17, boom)
    m.box("sun", (-14, -0.18, 23), (14, 0.18, 23.4), boom)
    m.box("pane", (-4.4, -1.64, 18), (-1.7, 0.81, 21), boom)
    m.box("chrome", (-3.28, -1.72, 18.1), (-3.13, -1.58, 20.9), boom)
    for z in (18, 20.7):
        m.box("sun", (-4.66, -1.88, z), (-1.5, 1, z + 0.46), boom)
    for i in range(4):
        x = -14 + i * 1.25
        m.box("roof", (x, -1.35, 19.4), (x + 1.16, 1.35, 22.2), boom)
    m.box("graphite", (-14.58, -.91, 20.8), (-13.91, .91, 22.05), boom)
    for i in range(4):
        m.beam("safety", (-14.66, -.87 + i*.42, 20.91),
               (-14.66, -.63 + i*.42, 21.91), .16, boom)
    x = 8.7 + 3.85 * cos(t)
    hook = 10.7 + 4.9 * sin(t)
    m.box("coral", (x - 1, -1.21, 20), (x + 1, 1.21, 21.2), boom)
    for s in (-1, 1):
        m.beam("graphite", (x, s * 0.7, 20), (x, 0, hook), 0.16, boom)
        m.beam("graphite", (x, 0, hook), (x + s * 2.1, 0, hook - 1.9), 0.21, boom)
    for j in range(3):
        z = hook - 2.14 - j * 0.59
        m.box("walnut", (x - 2.61, -1.2, z), (x + 2.61, 1.2, z + 0.49), boom)
        for dx in (-1.55, 1.55):
            m.box("chrome", (x+dx-.13, -1.23, z-.06), (x+dx+.13, 1.23, z+.53), boom)
    orb(m, "stop" if phase % 2 else "lemon", (0, 0, 27.42), 0.67)
    return 11.5


def arcade(m, phase):
    m.frustum("graphite", (0, 0), 0, .62, 15.36, 15.52, 96)
    m.frustum("plum", (0, 0), .6, 6.5, 15.1, 15.68, 96)
    for i in range(24):
        a = turn(tau * i / 24)
        m.box("pane", (-1.82, -15.22, 0.15), (1.82, -14.9, 5.71), a)
        m.box("brass", (-0.16, -15.4, 0.1), (0.16, -14.8, 5.86), a)
        m.box("plum", (-1.75, -15.37, .38), (1.75, -15.18, 1.22), a)
        m.frustum("bronze", (0, -15.76), 6.15, 6.55, .88, .83, 28, a)
        orb(m, ("mint", "rose", "lemon")[i // 8] if i % 8 == phase else "glass", (0, -15.83, 6.5), 0.85, a)
    for z, mat in ((5.4, "brass"), (6.8, "violet")):
        m.frustum(mat, (0, 0), z, z + 0.44, 16, 16, 96)
    m.frustum("navy", (0, 0), 7.24, 7.65, 15.91, 15.51, 96)
    m.frustum("roof", (0, 0), 7.6, 7.91, 13.96, 13.83, 96)
    m.box("enamel", (-3.22, -15.98, .62), (3.22, -14.94, 5.4))
    for s in (-1, 1):
        x = s * 1.44
        m.box("glass", (x-1.25, -16.04, .82), (x+1.25, -15.87, 4.69))
        m.beam("chrome", (x-.31, -16.16, 2.54), (x+.31, -16.16, 2.54), .16)
        m.beam("brass", (s*3.16, -16.05, .59), (s*3.16, -16.05, 5.4), .22)
    m.box("brass", (-3.27, -16.28, 5.05), (3.27, -15.77, 5.4))
    m.box("graphite", (-11, -3, 7.5), (11, -1, 14.6))
    m.box("brass", (-11.5, -3, 14.5), (11.5, 0, 15.1))
    for s in (-1, 1):
        m.beam("chrome", (s*10.88, -3.17, 8.45), (s*10.88, -3.17, 14.38), .19)
        m.beam("brass", (s*9.96, -2, 8.14), (s*9.96, 2.55, 7.93), .28)
    letters("PLAY", ("rose", "mint")[phase // 4], 18, 0, -3.3, 11.28)
    for s in (-1, 1):
        for j in range(4):
            orb(m, "lemon" if phase % 4 == j else "coral", (s * (5 + j * 2.7), -10 + j, 7.82), 0.76)
    return 3


def marquee(m, phase, word, width, height, color):
    count = 8 if width == 16 else 9 if height == 27 else 10
    span = width * 0.44
    rise = min(height * 0.83, width * 0.45)
    z = height * 0.23 + rise * 0.5
    bottom, top = z-rise/2, z+rise/2
    profile = {
        "GRAND": ((1, .1), (.88, .91), (.44, 1), (0, 1)),
        "BAY": ((1, .2), (1, .73), (.77, .95), (0, 1)),
        "KING": ((1, .12), (1, .85), (.55, .85), (.42, 1), (0, .95)),
        "HOTEL": ((1, .09), (1, 1), (0, 1)),
        "CASINO": ((1, .22), (1, .78), (.73, 1), (0, 1)),
    }[word]
    outline = [(0, 0), (.86, 0)] + list(profile) + [(-x, y) for x, y in reversed(profile) if x] + [(-.86, 0)]
    face = Matrix.Rotation(pi/2, 4, "X")
    for mat, depth, edge in (("brass", (-1, 1), 1), ("enamel", (.98, 1.21), .947)):
        m.prism(mat, [(x * span * edge, z + (y-.5)*rise*edge) for x, y in outline], *depth, face)
    for s in (-1, 1):
        x = s * span *.7
        m.frustum("chrome", (x, 0), 0, bottom+.63, .35, .35, 24)
        if bottom > 2:
            m.frustum("graphite", (x, 0), 0, .61, .52, .48, 20)
        m.beam("brass", (s*span*.93, -1.23, bottom+.97),
               (s*span*.93, -1.23, top-.97), .13)
    for i in range(count):
        x = span * 1.65 * (i / (count - 1) - 0.5)
        for s in (-1, 1):
            bulb = .34 if width < 20 else .48
            y = z+s*rise*.35
            m.beam("bronze", (x, -1.06, y), (x, -1.33, y), bulb*1.5)
            orb(m, color if (i - phase*s) % count < 2 else "glass", (x, -1.34, y), bulb)
    letters(word, color, span * (1.07 if width == 16 else 1.63), 0, -1.44, z)
    return top * .43


def bar(m, phase):
    outline = [(-3.4, .22), (3.4, .22), (3.4, 21.5), (2.4, 23.28), (0, 24), (-2.4, 23.28), (-3.4, 21.5)]
    face = Matrix.Rotation(pi / 2, 4, "X")
    m.prism("brass", outline, -.87, .84, face)
    m.prism("plum", [(x*.91, z*.97+.3) for x, z in outline], -.87, .98, face)
    for s in (-1, 1):
        m.box("brass", (s * 3.25 - 0.16, -1.12, 0.1), (s * 3.25 + 0.16, 1, 24))
        for i in range(10):
            orb(m, "mint" if (i + phase) % 5 < 2 else "glass", (s * 3.23, -1, 1 + i * 2.44), 0.38)
    for z in (8.8, 15.8):
        m.beam("brass", (-2.53, -1.05, z), (2.53, -1.05, z), .14)
    for i, letter in enumerate("BAR"):
        letters(letter, "lemon" if phase >= i else "roof", 4.3, 0, -1.15, 19.3 - 7 * i)
    return 10.25


def jewel(m, phase):
    for i in range(12):
        a = turn(tau * (i + phase / 8) / 12)
        m.solid(
            ("ice", "azure", "mint", "pane")[(i + phase) % 4],
            [(0, 0, 0), (5, 0, 5.4), (4.33, 2.5, 5.4), (2.6, 0, 7.7), (2.25, 1.3, 7.7), (0, 0, 7.7)],
            [(0, 2, 1), (1, 2, 4, 3), (3, 4, 5)],
            a,
        )
    m.frustum("chrome", (0, 0), 5.18, 5.36, 4.76, 4.92, 48)
    for i in range(12):
        a = turn(tau * (i + phase / 8) / 12)
        m.beam("ice", (5, 0, 5.4), (2.6, 0, 7.7), .085, a)
        m.beam("ice", (2.6, 0, 7.7), (2.25, 1.3, 7.7), .085, a)
    x, z = 3.74 * cos(phase * pi / 4), 5.54 + 1.68 * sin(phase * pi / 4)
    for j in range(4):
        a = Matrix.Translation((x, -4, z)) @ Matrix.Rotation(j * pi / 2, 4, "Y")
        m.frustum("lamp", (0, 0), 0, 1.65, 0.43, 0.02, 32, a)
    return 3.9


def fountain(m, phase, w, h, count):
    r = 0.46 * w
    t = phase * tau / count
    for z, mat, lo, hi in (
        (0, "graphite", 0.81, 0.86),
        (0.38, "marble", 0.86, 1),
        (0.78, "brass", 1, 1),
        (1, "marble", 1, 0.98),
    ):
        m.frustum(mat, (0, 0), z, z + 0.39, r * lo, r * hi, 96)
    m.frustum("surf", (0, 0), 1.39, 1.52, r * 0.88, r * 0.88, 96)
    m.frustum("brass", (0, 0), 1.49, 2.63, r * 0.23, r * 0.11, 64)
    m.frustum("brass", (0, 0), 2.13, 2.28, r*.143, r*.143, 40)
    jets = {12: 6, 16: 8, 22: 10}[w]
    for i in range(jets):
        a = i * tau / jets
        x, y = r * 0.77 * cos(a), r * 0.77 * sin(a)
        m.frustum("bronze", (x, y), 1.48, 1.63, .36, .33, 12)
        if w > 12:
            m.frustum("chrome", (x, y), 1.61, 1.73, .29, .28, 12)
        seam = turn(a)
        m.beam("paving", (r*.9, 0, 1.38), (r*.996, 0, 1.38), .085, seam)
        peak = (h - 0.86) * (0.34 + 0.15 * cos(t + 2 * a))
        curve(
            m,
            "ice" if i % 2 else "surf",
            (0, 0, 2.5),
            (x * 0.19, y * 0.19, 2.5 + peak),
            (0.86 * x, 0.86 * y, 1.56 + peak),
            (x, y, 1.59),
            0.28,
            0.13,
        )
        if w == 22:
            curve(m, "foam", (x, y, 1.66), (x*.88, y*.88, 2.9),
                  (x*.55, y*.55, 3.45), (x*.42, y*.42, 1.62), .14, .09)
        for j in range(3):
            u = (phase / count + j / 3) % 1
            orb(m, "foam", (x * (0.85 + u * 0.22), y * (0.85 + u * 0.22), 1.57 + 0.87 * sin(u * pi)), 0.2)
    top = (h - 0.59) * (0.55 + 0.105 * sin(t))
    m.frustum("surf", (0, 0), 2.6, top, 0.47, 0.28, 40)
    for i in range(7):
        a = i * tau / 7 + t
        orb(m, "foam", (0.54 * cos(a), 0.54 * sin(a), top + 0.44 * sin(a * 3)), 0.3)
    return h * (0.2 if w == 22 else 0.215)


def lighthouse(m, phase):
    for bottom, top, r, end, mat in (
        (0, 1, 4.2, 4.2, "graphite"),
        (1, 3, 3.7, 3.2, "coral"),
        (3, 4, 4.1, 4.1, "chrome"),
        (4, 8, 3.1, 3.1, "pane"),
        (8, 8.5, 3.9, 3.9, "brass"),
        (8.5, 10.4, 3.9, 0.3, "coral"),
    ):
        m.frustum(mat, (0, 0), bottom, top, r, end, 64)
    for i in range(12):
        a = turn(tau * i / 12)
        m.frustum("chrome", (0, -3.09), 4, 8, 0.11, 0.11, 16, a)
        if i < 7:
            orb(
                m, "lamp" if i == phase else "glass", (0, -3.5, 6), 1.06 if i == phase else 0.54, turn((i - 3) * 0.38)
            )
        m.box("graphite", (-.1, -3.63, 3.76), (.1, -3.37, 4.79), a)
    m.frustum("chrome", (0, 0), 4.68, 4.83, 3.62, 3.62, 96)
    for z, radius in ((4.28, 3.76), (7.8, 3.28), (8.78, 3.22)):
        m.frustum("brass" if z > 7 else "graphite", (0, 0), z, z+.13, radius, radius, 64)
    m.box("graphite", (-.62, -3.39, 1.04), (.62, -3.2, 2.8))
    m.box("chrome", (-.5, -3.49, 1.13), (.5, -3.35, 2.56))
    m.beam("graphite", (0, 0, 10.3), (0, 0, 10.82), .16)
    orb(m, "lemon", (0, 0, 10.57), 0.36)
    return 3.7


def runway(m, phase, width, slope, variant):
    for i in range(6):
        x = (i - 2.5) * (width - 5) / 5
        y = slope * x
        m.frustum("rubber", (x, y), 0, 0.42, 1.82, 1.77, 40)
        m.frustum("chrome", (x, y), 0.42, 0.79, 1.78, 1.46, 40)
        m.frustum(("brass", "chrome", "graphite")[variant], (x, y), .78, .91, 1.41, 1.3, 56)
        m.frustum("asphalt", (x, y), -.06, .09, 1.92, 1.92, 32)
        bezel = Matrix.Translation((x, y, 0)) @ turn(atan2(slope, 1))
        for edge in (-1, 1):
            m.box("safety" if variant != 2 else "pearl",
                  (-.41, edge*1.63-.11, .08), (.41, edge*1.63+.11, .13), bezel)
        for j in range(4):
            a = turn(j * pi / 2)
            m.frustum("graphite", (1.29, 0), 0.76, 0.93, 0.126, 0.126, 12, Matrix.Translation((x, y, 0)) @ a)
        bright = phase <= i <= phase + 1
        m.frustum("enamel", (x, y), .83, .96, 1.24, 1.2, 56)
        sphere(
            m,
            ("lemon", "mint", "ice")[variant] if bright else "navy",
            (x, y, 0.81),
            (1.12, 1.12, 1.32 if bright else 0.74),
            IDENTITY,
        )
        if bright:
            orb(m, "lamp", (x, -0.72 + y, 1.63), 0.56)
    return 1


def slide(m, phase, tall):
    width = 48 if tall else 37
    radius = 3.19 if tall else 2.36
    for mat, z, r in (("pool", 0, 1), ("pearl", 0.8, 1), ("surf", 1.15, 0.93)):
        m.frustum(mat, (0, 0), z, z + 0.42, 1, 1, 120, Matrix.Diagonal((width * 0.44 * r, 10 * r, 1, 1)))

    def point(u):
        if tall:
            return Vector((-14 * cos(2.78 * pi * u), 6 - 13 * u, 42 - 37 * u))
        return Vector((-13 + 25 * u, 4 - 10 * u, 11.3 - 7.3 * u + 1.4 * sin(u * tau)))

    for s in (-1, 1):
        x = width*.22*s
        for rung in range(3):
            m.beam("chrome", (x-.72, -8.6, .85+rung*.28), (x+.72, -8.6, .85+rung*.28), .12)
        for side in (-1, 1):
            m.beam("chrome", (x+side*.72, -9.3, .77), (x+side*.72, -8.6, 1.61), .15)
    for i in range(1, 10, 2):
        p = point(i / 10)
        y = 6 if tall and i < 6 else p.y
        top = p.z - radius
        m.frustum("chrome", (p.x, y), 1.48, top + 0.12, 0.7, 0.55, 32)
        for z in (1.5, top - 0.53):
            m.frustum("brass", (p.x, y), z, z + 0.53, 1.16, 1.16, 32)
            for j in range(6):
                a = j * tau / 6
                m.frustum("graphite", (p.x+.88*cos(a), y+.88*sin(a)), z+.5, z+.7, .135, .135, 8)
        if y != p.y:
            m.beam("chrome", (p.x, y, top - 0.31), (p.x, p.y - 0.6, top - 0.31), 0.98)
        m.beam("roof", (p.x-.88, y, max(1.61, top-2.1)),
               (p.x+.88, y, top-.21), .28)
    start = point(0)
    m.box("roof", (start.x-2.1, start.y+.71, start.z-.72),
          (start.x+2.1, start.y+3.0, start.z-.36))
    for side in (-1, 1):
        x = start.x + side*2.04
        m.beam("chrome", (x, start.y+.88, start.z+.91), (x, start.y+2.89, start.z+.91), .24)
        for y in (start.y+.88, start.y+2.89):
            m.beam("chrome", (x, y, start.z-.56), (x, y, start.z+.91), .19)
    for s in (-1, 1):
        x = start.x + 1.88 * s
        m.beam("chrome", (x, start.y + 1, 1.4), (x, start.y + 1, start.z + 2.1), 0.39)
    for step in range(2, int(start.z), 2):
        m.beam("sun", (start.x - 2, start.y + 1, step), (start.x + 2, start.y + 1, step), 0.4)
    # A fixed vertical binormal keeps the open flume upright around each bend.
    for layer, mat in enumerate(("coral" if tall else "azure", "pearl", "surf")):
        rings = []
        angle = (1.7, 1.61, 0.91)[layer]
        r = radius - layer * 0.28
        for i in range(193):
            u = i / 192
            p = point(u)
            tangent = point(u + 0.001) - point(u - 0.001)
            side = Vector((-tangent.y, tangent.x, 0)).normalized()
            down = side.cross(tangent)
            assert isinstance(down, Vector)
            down.normalize()
            rings.append(
                [p + r * (side * sin(a) + down * cos(a)) for j in range(49) for a in [angle * (2 * j / 48 - 1)]]
            )
        # Leave the trough open along its full length.
        points = [v for ring in rings for v in ring]
        faces = [(i, i + 1, i + 50, i + 49) for i in range(49 * 192) if i % 49 != 48]
        m.solid(mat, points, faces, smooth=True)
        if not layer:
            for j in (0, -1):
                for i in range(0, 192, 2):
                    m.beam("sun", rings[i][j], rings[i + 2][j], 0.37)
            for i in range(12, 192, 18):
                ring = rings[i]
                for p1, p2 in zip(ring[::4], ring[4::4], strict=False):
                    m.beam("chrome", p1, p2, .18)
    u = phase / (5 if tall else 10)
    p = point(u)
    m.frustum("sun", (p.x, p.y), p.z - 0.32, p.z + 0.32, 1.88, 1.69, 56)
    orb(m, "rose", p, 1.35)
    orb(m, "skin", p + Vector((0, 0, 1.63)), 1.14)
    sphere(m, "azure", p + Vector((0, 0, 2.24)), (1.21, 1.19, 0.79), IDENTITY)
    for s in (-1, 1):
        limb(m, "skin", p + Vector((s, 0, 0.3)), p + Vector((s * 1.92, 0, 2.12)), 0.39, 0.28)
        for j in range(3):
            trail = point(max(0, u-.014*(j+1)))
            orb(m, "foam", trail + Vector((s*(.62+.32*j), 0, -radius+.79+.17*j)), .2+.1*j)
    return 17.7 if tall else 4.98


def wave_pool(m, phase):
    base = turn(pi / 4)
    for mat, z, r in (("pool", 0, 16.4), ("pearl", 0.72, 16.37), ("lagoon", 1, 15.76)):
        m.box(mat, (-r, -r, z), (r, r, z + 0.31), base)
    for i in range(4):
        side = base @ turn(i * pi / 2)
        for j in range(-15, 16):
            m.box("chrome", (j-.38, -16.32, .94), (j+.38, -16.04, 1.04), side)
    for s in (-1, 1):
        rail = base @ turn(s*pi/2)
        for x in (-12.8, -11.1):
            m.beam("chrome", (x, -16.18, 1.04), (x, -15.5, 3.3), .2, rail)
            m.beam("chrome", (x, -15.5, 3.3), (x, -14.54, 1.02), .2, rail)
        for z, y in ((1.46, -14.76), (2.11, -15.11)):
            m.beam("chrome", (-12.8, y, z), (-11.1, y, z), .2, rail)
    t = phase * tau / 10
    points = []
    for j in range(101):
        for i in range(101):
            x, y = (i - 50) * 0.306, (j - 50) * 0.306
            z = 1.92 + 0.47 * sin(x * 0.71 - t) + 0.17 * cos(y * 0.9 + t)
            points.append((x, y, z))
    m.solid("surf", points, [(i, i + 1, i + 102, i + 101) for i in range(10100) if i % 101 != 100], base, True)
    for j in range(4):
        x = -9 + j * 6
        for i in range(12):
            y = (i - 5.5) * 2.41
            sphere(
                m,
                "coral" if i % 2 else "pearl",
                (x, y, 1.98 + 0.47 * sin(x * 0.71 - t) + 0.17 * cos(y * 0.9 + t)),
                (0.36, 1.13, 0.35),
                base,
            )
    for j in range(3):
        x, y = (j - 1) * 6, 6 * sin(t + j * 2.5)
        z = 2.01 + 0.47 * sin(x * 0.71 - t) + 0.17 * cos(y * 0.9 + t)
        sphere(m, "skin", (x, y, z), (1, 2.4, 0.64), base)
        orb(m, ("sun", "rose", "pearl")[j], (x, y - 1.7, z + 0.53), 1.01, base)
        for s in (-1, 1):
            u = j + t + pi * s / 2
            m.beam("skin", (x + s, y - 1, z), (x + 1.65 * s, y - 1 + 2.31 * cos(u), z + 1.72 * sin(u)), 0.71, base)
            for k in range(3):
                orb(m, "foam", (x + s*(.66+.43*k), y+2.55+.55*k+.46*cos(u), z+.29-.06*k),
                    .48-.08*k, base)
    return 0.91


def disco(m, phase):
    neon, stripe = ("rose", "mint") if phase else ("mint", "rose")
    for mat, z, depth, r in (
        ("graphite", 0, 1.4, 31),
        ("plum", 1, 17, 25),
        ("pane", 15, 3, 26),
        (stripe, 18, 0.74, 26.5),
        ("navy", 18.8, 1, 26.7),
    ):
        m.box(mat, (-r, -r, z), (r, r, z + depth), turn(pi / 4))
    for s in (-1, 1):
        wall = turn(s * pi / 4)
        for i in range(-5, 6):
            x = i * 4.4
            m.box("pane", (x - 1.93, -25.62, 2), (x + 1.93, -24.8, 13.5), wall)
            for z in (3, 11):
                m.box("brass", (x - 2, -25.7, z), (x + 2, -25.55, z + 0.31), wall)
            orb(m, neon if i % 2 == phase else stripe, (x, -26, 14.6), 0.79, wall)
        for j in range(5):
            m.box("graphite", (-16, -26.2, 16.6 + j * 0.42), (16, -25.74, 17 + j * 0.42), wall)
        letters("DISCO", neon, 26, 0, -26.65, 16.83, wall)
        for i in range(3):
            m.box("plum", (-9, -30 + i, 1.5 + i * 0.69), (9, -25, 2.21 + i * 0.69), wall)
            m.box(stripe, (-9, -30 + i, 2 + i * 0.69), (9, -29.82, 2.26 + i * 0.69), wall)
    for i in range(32):
        a = turn(i * tau / 32)
        m.box(neon if i % 2 else stripe, (10, -0.21, 19.85), (21, 0.21, 20.12), a)
    for s in (-1, 1):
        wall = turn(s * pi / 4)
        m.box("graphite", (-5.1, -25.86, 3.07), (5.1, -25.65, 10.08), wall)
        for x in (-4.8, 0, 4.8):
            m.beam("chrome", (x, -25.98, 3.23), (x, -25.98, 9.87), .26, wall)
        m.beam("chrome", (-4.83, -25.98, 9.87), (4.83, -25.98, 9.87), .24, wall)
        for x in (-1.1, 1.1):
            m.beam("brass", (x, -26.11, 5.94), (x, -26.11, 7.24), .29, wall)
    m.frustum("graphite", (0, 0), 19.82, 21.5, 3.4, 2.9, 48)
    m.frustum("chrome", (0, 0), 21.38, 22.18, 2.9, 2.6, 48)
    # Individual mirrored facets catch the sky as the globe rotates.
    for i in range(24):
        for j in range(-5, 6):
            mat = ("chrome", "brass", neon, "chrome", stripe)[(i + 2 * j + phase) % 5]
            a = (
                Matrix.Translation((0, 0, 27))
                @ turn((i + phase * 0.5) * tau / 24)
                @ Matrix.Rotation(j * pi / 12, 4, "Y")
            )
            m.box(mat, (7.44, -0.94 * cos(j * pi / 12), -0.96), (8.1, 0.94 * cos(j * pi / 12), 0.96), a)
    return 5.8


def roulette(m, phase):
    t = phase * tau / 10
    table = Matrix.Diagonal((1, 0.79, 1, 1))
    for z, top, r, end, mat in (
        (0, 3, 24, 26, "walnut"),
        (3, 3.7, 26, 26, "brass"),
        (3.7, 4.1, 26, 25.7, "walnut"),
        (4.1, 4.32, 24, 24, "brass"),
        (4.32, 4.42, 23.5, 23.5, "turf"),
        (4.42, 4.78, 20.7, 20.7, "brass"),
    ):
        m.frustum(mat, (0, 0), z, top, r, end, 160, table)
    for i in range(37):
        mat = "lagoon" if i == 0 else ("coral" if i % 2 else "graphite")
        a = table @ turn(t * .2 + i * tau / 37)
        m.prism(mat, [(10, -.73), (20.4, -1.56), (20.4, 1.56), (10, .73)], 4.74, 5.07, a)
        m.beam("chrome", (12, 1.02, 5.15), (20.3, 1.68, 5.23), .13, a)
        m.box("enamel", (13.25, -.72, 5.06), (15.87, .72, 5.13), a)
        for j in range(1 + i % 3):
            m.frustum("pearl", (17 + j*.79, 0), 5.06, 5.17, .24, .24, 16, a)
    for i in range(8):
        a = table @ turn(i*tau/8)
        m.prism("chrome", [(22.07, -.46), (22.47, 0), (22.07, .46), (21.67, 0)], 4.43, 4.68, a)
    for z, top, r, end, mat in (
        (4.78, 5.42, 12, 11.8, "chrome"),
        (5.42, 7.2, 11.8, 6, "walnut"),
        (7.2, 7.6, 6, 6, "brass"),
        (7.6, 10, 2.3, 1.12, "brass"),
    ):
        m.frustum(mat, (0, 0), z, top, r, end, 80, table)
    orb(m, "chrome", (0, 0, 10.1), 1.57)
    for j in range(4):
        a = turn(j * pi / 2 + t * 0.2)
        m.beam("brass", (0, 0, 9.7), (6.7, 0, 9.7), 0.65, a)
        orb(m, "brass", (6.4, 0, 9.7), 0.81, a)
    orb(m, "dial", (22 * cos(t), 17.35 * sin(-t), 6.25), 1.84)
    return 2.75


def golf(m, phase, index):
    w, h = FRAME_SIZES[603 + 10 * index]
    t = phase / 10
    sign = (-1) ** index
    radius = min(w * 0.19, h * 0.195, 3.68)

    def point(u):
        x = (w - 2.2 * radius) * (u - 0.5) * sign
        y = (h * 1.18 - 6) * (u - 0.5) + sin(u * pi) * (1.72, -2.6, 1.56, -2.27, 3.2, -1.84)[index]
        return Vector((x, y, 0))

    for side in (-1, 0, 1):
        rings = []
        for j in range(81):
            u = j / 80
            p = point(u)
            tangent = point(u + 0.001) - point(u - 0.001)
            normal = Vector((-tangent.y, tangent.x, 0)).normalized()
            r = radius * (0.75 + 0.19 * cos(tau * u))
            shift = r * side
            breadth = 0.21 if side else r
            rings.append(
                [
                    p + normal * (shift + dx) + Vector((0, 0, z))
                    for dx, z in (
                        (-breadth, 0),
                        (breadth, 0),
                        (breadth, 1.21 if side else 0.8),
                        (-breadth, 1.21 if side else 0.8),
                    )
                ]
            )
        m.loft("walnut" if side else "turf", rings, smooth=False)
    for i in (0, 1):
        p = point(i)
        m.frustum("walnut", p.xy, 0, 0.74, radius, radius, 72)
        m.frustum("turf", p.xy, .74, .82, radius-.2, radius-.21, 72)
        if not i:
            m.frustum("marble", p.xy, .82, .85, radius*.62, radius*.62, 32)
    x, y, _ = point(1)
    m.frustum("rubber", (x, y), 0.81, 0.87, 0.73, 0.73, 40)
    m.frustum("pearl", (x, y), 0.82, 4.56, 0.11, 0.09, 24)
    m.prism(
        "coral",
        [(0, 0), (-2.45 * sign, 0.55), (-0.03, 1.3)],
        0,
        0.19,
        Matrix.Translation((x, y, 3.39)) @ Matrix.Rotation(pi / 2, 4, "X"),
    )
    if index in (1, 4):
        x, y, _ = point(0.57)
        path = point(0.58) - point(0.56)
        gate = Matrix.Translation((x, y, 0)) @ turn(atan2(-path.x, path.y))
        for s in (-1, 1):
            m.box("marble", (1.48 * s - 0.39, -1.27, 0.78), (1.48 * s + 0.39, 1.27, 2.83), gate)
        m.frustum("marble" if index == 1 else "paving", (x, y), 2.72, 6.46, 2.28, 1.08, 48)
        m.frustum("walnut", (x, y), 3.31, 3.49, 2.13, 2.1, 48)
        m.frustum("coral" if index == 1 else "roof", (x, y), 6.46, 8.34, 1.57, .08, 48)
        m.box("pane", (x-.29, y-1.61, 4.35), (x+.29, y-1.42, 5.22))
        for j in range(4):
            blade = Matrix.Translation((x, y - 2.16, 5.85)) @ Matrix.Rotation(j * pi / 2 + t * pi / 2, 4, "Y")
            m.box("sun", (-0.15, -0.16, 0), (0.15, 0.16, 3.11), blade)
            m.box("pearl", (-0.79, -0.1, 0.74), (-0.08, 0.1, 3.1), blade)
        orb(m, "brass", (x, y - 2.2, 5.85), 0.54)
    else:
        for j in range(4):
            u = .21+j*.185
            p = point(u)
            path = point(u+.01)-point(u-.01)
            gate = Matrix.Translation(p) @ turn(atan2(-path.x, path.y))
            if index == 0:
                m.frustum("chrome", (radius*.56, 0), .79, 1.47, .31, .27, 16, gate)
                orb(m, "lemon" if j == phase%4 else "brass", (radius*.56, 0, 1.5), .34, gate)
            elif index == 2:
                for s in (-1, 1):
                    m.frustum("paving", (s*radius*.58, 0), .8, 1.61, .58, .46, 8, gate)
            elif index == 3:
                for s in (-1, 1):
                    m.box("chrome", (s*radius*.59-.24, -.51, .82),
                          (s*radius*.59+.24, .51, 1.19), gate)
                    m.box("coral" if j%2 else "pearl", (s*radius*.59-.33, -.34, 1.18),
                          (s*radius*.59+.33, .34, 1.45), gate)
            else:
                m.frustum("paving", (radius*.58*(-1)**j, 0), .82, 1.32, .63, .33, 7, gate)
                m.frustum("turf", (radius*.64*(-1)**j, 0), 1.25, 1.59, .39, .26, 12, gate)
    p = point(phase / 9)
    orb(m, "dial", (p.x, p.y, 1.62), 0.93)
    return 2.14 if index not in (1, 4) else 2.9


def athlete(m, x, y, step, jersey, lift, size, wave=False):
    def at(dx, dy, z):
        return (x + dx * size, y + dy * size, 1 + z * size)

    for s in (-1, 1):
        knee = at(0.61 * s, -0.33, 2.08)
        foot = at(s * (0.86 + 0.7 * sin(step)), 0.29 * s, 0.48 + 0.51 * max(0, s * cos(step)))
        limb(m, "fabric", at(.52*s, 0, 3.62), knee, .57*size, .43*size)
        limb(m, "skin", knee, foot, .39*size, .28*size)
        sphere(m, "pearl", foot, (.56*size, .84*size, .39*size), IDENTITY)
        shoe = Vector(foot)
        shoe.y -= .21*size
        shoe.z -= .23*size
        sphere(m, "rubber", shoe, (.56*size, .71*size, .12*size), IDENTITY)
        if jersey == "azure":
            sock = Vector(knee).lerp(foot, .59)
            limb(m, "chrome", sock, foot, .35*size, .31*size)
        reach = lift if s == 1 or not wave else -0.63
        elbow = at(s * 1.79, -0.3, 5 + reach)
        hand = at(s * (2.45 - 0.53 * reach), -1, 5 + 2.78 * reach)
        limb(m, jersey, at(s * 0.85, 0, 5), elbow, 0.53 * size, 0.37 * size)
        limb(m, "skin", elbow, hand, .33*size, .32*size)
        orb(m, "skin", hand, .38*size)
        orb(m, "skin", at(s*1.09, -.21, 6.92), .28*size)
    sphere(m, jersey, at(0, 0, 4.56), (1.39 * size, 0.91 * size, 1.57 * size), IDENTITY)
    orb(m, "skin", at(0, -0.22, 6.95), 1.21 * size)
    sphere(m, "walnut" if wave else "shadow", at(0, .17, 7.26),
           (1.34*size, 1.13*size, 1.24*size), IDENTITY)
    sphere(m, "skin", at(0, -1.32, 6.71), (.21*size, .26*size, .23*size), IDENTITY)
    m.beam("coral" if wave else "walnut", at(-.27, -1.25, 6.37), at(.25, -1.25, 6.37), .094*size)
    for s in (-1, 1):
        orb(m, "rubber", at(s * 0.46, -1.29, 6.96), 0.16 * size)
    sphere(m, "sun" if wave else jersey, at(0, -.13, 7.96), (1.39*size, 1.32*size, .71*size), IDENTITY)
    if not wave:
        sphere(m, jersey, at(0, -1.02, 7.7), (1.16*size, .77*size, .19*size), IDENTITY)
        collar = "pearl" if jersey == "azure" else "navy"
        m.beam(collar, at(-.57, -.74, 5.87), at(0, -.92, 5.63), .16*size)
        m.beam(collar, at(0, -.92, 5.63), at(.57, -.74, 5.87), .16*size)
    if wave:
        m.beam("pearl", at(0.87, -0.72, 5.72), at(-0.97, -0.68, 3.34), 0.5 * size)
        for i in range(5):
            orb(m, "lemon", at(0.42 * (i - 2), -1.1, 8.44 - 0.14 * abs(i - 2)), 0.29 * size)


def pageant(m, phase):
    t = tau * phase / 10
    stage = Matrix.Diagonal((1, 0.51, 1, 1))
    for z, mat, r in ((0, "plum", 10.2), (0.53, "rose", 10.2), (0.83, "walnut", 10)):
        m.frustum(mat, (0, 0), z, z + 0.45, r, r, 96, stage)
    m.frustum("brass", (0, 0), .36, .51, 10.16, 10.2, 96, stage)
    m.frustum("plum", (0, 0), 1.27, 1.37, 7.45, 7.45, 64, stage)
    for i in range(17):
        orb(
            m,
            "lemon" if (i - phase) % 5 < 2 else "brass",
            (9.94 * cos(i * pi / 16), -5 * sin(i * pi / 16), 0.67),
            0.48,
        )
    for s in (-1, 1):
        m.frustum("brass", (8.5 * s, 0.19), 1, 9.3, 0.29, 0.21, 32)
        m.frustum("chrome", (8.5*s, .19), 8.8, 9.31, .86, 1.06, 32)
        orb(m, "mint" if phase % 2 else "rose", (8.5*s, .19, 9.46), 1.24)
        m.frustum("brass", (8.5*s, .19), 9.94, 10.46, 1.16, .38, 24)
    athlete(m, -4.79 * cos(t), 0, 2 * t, "rose", 0.45 + 0.54 * sin(2 * t), 1.22, True)
    return 4.34


def beach(m, phase):
    base = turn(0.29)
    m.box("walnut", (-11.8, -7.62, 0), (11.8, 7.62, 0.59), base)
    m.box("limestone", (-11.57, -7.41, .54), (11.57, 7.41, .78), base)
    for x in range(-10, 11, 2):
        m.box("paving", (x-.52, -7.65, .26), (x+.52, -7.6, .52), base)
    for x in (-8.8, 8.8):
        for j in range(4):
            m.beam("paving", (x-.56, 3.9+j*.36, .8), (x+.56, 4.25+j*.36, .8), .091, base)
    for s in (-1, 1):
        m.beam("pearl", (-10.5, s * 6.5, 0.83), (10.5, s * 6.5, 0.83), 0.24, base)
        m.beam("pearl", (s * 10.5, -6.5, 0.83), (s * 10.5, 6.5, 0.83), 0.24, base)
        m.frustum("azure", (0, s*6.5), .82, 7.24, .28, .28, 32, base)
        m.frustum("graphite", (0, s*6.5), .83, 1.18, .53, .41, 24, base)
        m.frustum("chrome", (0, s*6.5), 6.63, 6.88, .34, .34, 24, base)
    for i in range(19):
        m.beam("navy", (0, i * 0.72 - 6.5, 3.35), (0, i * 0.72 - 6.5, 6.79), 0.075, base)
    for i in range(6):
        m.beam(
            "pearl" if i == 5 else "navy",
            (0, -6.5, 3.35 + i * 0.69),
            (0, 6.5, 3.35 + i * 0.69),
            0.19 if i == 5 else 0.09,
            base,
        )
    for s in (-1, 1):
        t = phase * pi / 5
        athlete(m, s * 7, 1.8 * s, t, "coral" if s == 1 else "mint", s * cos(t), 1)
    travel = 1 - 2 * min(phase, 10 - phase) / 5
    ball = Matrix.Translation((5.08*travel, 1.8*travel-1, 9.62+3.4*(1-travel**2))) @ turn(t)
    orb(m, "pearl", (0, 0, 0), 1.07, ball)
    for i in range(3):
        stripe = ball @ turn(i*tau/3)
        m.frustum("safety", (0, 0), -.36, .34, 1.05, 1.05, 24,
                  stripe @ Matrix.Rotation(pi/2, 4, "Y"))
    return 4.41


def football(m, phase):
    t = phase * pi / 5
    turf = Matrix.Diagonal((1, 0.79, 1, 1))
    m.frustum("turf", (0, 0), 0, 0.74, 9.49, 9.49, 96, turf)
    for side in (-1, 1):
        for x in (1.85, 5.56):
            lo, hi = side*x-1.06, side*x+1.06
            strip = [(9.44*cos(a), 9.44*sin(a))
                     for a in [i*tau/160 for i in range(160)] if lo < 9.44*cos(a) < hi]
            strip = sorted((point for point in strip if point[1] < 0), key=lambda point: point[0]) + sorted(
                (point for point in strip if point[1] > 0), key=lambda point: -point[0])
            m.prism("fairway", strip, .74, .763, turf)
    for i in range(80):
        a = i*tau/80
        b = a + tau/80
        m.beam("pearl", (5.71*cos(a), 5.71*sin(a), .819), (5.71*cos(b), 5.71*sin(b), .819), .35, turf)
    m.beam("pearl", (0, -7.31, 0.89), (0, 7.31, 0.89), 0.37)
    athlete(m, 4 * cos(t), 0, 2 * t, "azure", 0.49 * sin(t), 1.12)
    center = Vector((5.34 * cos(t + 0.58), -2.52, 2.12 + 1.42 * abs(sin(2 * t))))
    orb(m, "dial", center, 1.21)
    for i in range(6):
        a = Matrix.Translation(center.to_tuple()) @ turn(i * tau / 6) @ Matrix.Rotation(2 * t, 4, "X")
        orb(m, "rubber", (1.02, 0, 0), 0.42, a)
    return 3.32


BUILDERS: dict[int, Callable[[Model, int], float]] = {
    339: crane,
    359: bar,
    364: arcade,
    372: jewel,
    432: lambda m, p: fountain(m, p, 12, 8, 6),
    438: lambda m, p: fountain(m, p, 22, 15, 9),
    447: lambda m, p: fountain(m, p, 16, 13, 7),
    454: lighthouse,
    461: lambda m, p: slide(m, p, True),
    467: lambda m, p: slide(m, p, False),
    502: disco,
    504: lambda m, p: marquee(m, p, "GRAND", 39, 21, "rose"),
    514: lambda m, p: marquee(m, p, "BAY", 16, 13, "ice"),
    524: lambda m, p: marquee(m, p, "KING", 23, 27, "lemon"),
    533: wave_pool,
    543: lambda m, p: marquee(m, p, "HOTEL", 30, 21, "mint"),
    553: pageant,
    563: beach,
    573: football,
    583: roulette,
    593: lambda m, p: marquee(m, p, "CASINO", 29, 13, "rose"),
}
for index in range(6):
    BUILDERS[478 + 4 * index] = lambda m, p, i=index: runway(m, p, 36 if i < 2 else 30, (-1) ** i, i // 2)
    BUILDERS[603 + 10 * index] = lambda m, p, i=index: golf(m, p, i)
assert set(BUILDERS) == {group.start for group in GROUPS}


def render(frame, path):
    group = next(g for g in GROUPS if frame in g)
    phase = frame - group.start
    w, h = FRAME_SIZES[frame]
    setup(32)
    palette()
    m = Model()
    center = BUILDERS[group.start](m, phase)
    m.finish({"sun": 0.045, "brass": 0.047, "graphite": 0.04, "walnut": 0.05, "chrome": 0.036})
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.threads = 3
    getattr(scene, "cycles").adaptive_threshold = .058
    scene.render.resolution_x, scene.render.resolution_y = w * RENDER_SCALE, h * RENDER_SCALE
    span = max(w, h) * 1.06
    scene.camera.data.ortho_scale = span
    scene.camera.data.shift_y = center / span
    for obj in scene.objects:
        if obj.type in {"MESH", "FONT"}:
            obj.matrix_world = turn(3 * pi / 4) @ obj.matrix_world
    render_frame(path)


def save_renders(folder):
    for name, groups in SHEETS:
        rows = []
        for group in groups:
            for start in range(group.start, group.stop, 10):
                tiles = [
                    str(folder / f"{i}.png")
                    for i in range(start, min(start + 10, group.stop))
                    if i not in BLANK_FRAMES
                ]
                row = folder / f"row-{start}.png"
                subprocess.run(["magick", *tiles, "+append", str(row)], check=True)
                rows.append(str(row))
        save_webp(ROOT / f"art/{name}.webp", *rows, "-background", "none", "-gravity", "NorthWest", "-append")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="holiday-venues-") as directory:
        folder = Path(directory)
        for frame, (_, height) in FRAME_SIZES.items():
            if height:
                render(frame, folder / f"{frame}.png")
        save_renders(folder)
