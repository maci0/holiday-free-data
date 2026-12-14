"""Cycles cutouts for the transport actors, facing local +X."""

import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import IDENTITY, MATERIALS, ROOT, Model, material, render_frame, save_sheet, setup, socket, sphere


def paints():
    for name, color in (("coral", "#ef371f"), ("sun", "#ffb009"), ("lagoon", "#009c94"),
                        ("pearl", "#fcf7db"), ("azure", "#2372d0"), ("coppercoat", "#ca5625"),
                        ("navy", "#154576"), ("chrome", "#c0d1d4"), ("graphite", "#263641")):
        material(name, color, metal=.53 if name == "chrome" else .22, rough=.29, vary=.045, grain=4)
    material("pane", "#10314b", rough=.17, metal=.26, vary=.12)
    material("rubber", "#161923", rough=.82, grain=9)
    material("stop", "#f52c15", rough=.22, glow=.45)
    material("foam", "#cbffff", grain=6, glow=.18)
    material("canvas", "#fff7de", rough=.67, grain=8, vary=.09, bands=.15)


def wheel(m, x, y, z, radius, phase=0):
    side = math.copysign(1, y)
    hub = Matrix.Translation((x, y, z)) @ Matrix.Rotation(-side * math.pi / 2, 4, "X")
    hub @= Matrix.Diagonal((radius, radius, radius, 1))
    for color, base, top, r in (("rubber", -.36, .33, 1), ("chrome", .32, .38, .66),
                                ("graphite", .375, .39, .46), ("chrome", .38, .46, .24)):
        m.frustum(color, (0, 0), base, top, r, r, 40, hub)
    for i in range(36):
        turn = hub @ Matrix.Rotation(math.tau * (i / 36 + phase), 4, "Z")
        m.box("rubber", (.96, -.04, -.28), (1.025, .04, .28), turn)
        if i % 6 == 0:
            m.frustum("chrome", (.37, 0), .38, .44, .063, .063, 24, turn)


def cabin(m, paint, back, front, half, z, top, rake, windows):
    rear, nose = back + rake * .65, front - rake
    m.loft("pane", [[(a, -w, h), (b, -w, h), (b, w, h), (a, w, h)]
                    for a, b, w, h in ((back, front, half, z), (rear, nose, half - .21, top))], smooth=False)
    m.box(paint, (rear - .1, -.04 - half, top - .06), (nose + .1, half + .04, top + .26))
    for s in (-1, 1):
        for index in range(windows + 1):
            u = index / windows
            m.beam(paint, (back + u * (front - back), s * half, z),
                   (rear + u * (nose - rear), s * (half - .21), top), .18)
        m.beam("chrome", (front - .28, s * half, z + .16), (front - .45, s * (half + .45), z + .4), .09)
        sphere(m, paint, (front - .45, s * (half + .45), z + .4), (.18, .25, .18), IDENTITY)


def traffic(m, kind):
    paint, length, half, back, nose, top, rake, windows = (
        ("coral", 5.25, 2.22, -3.65, 2.85, 3.48, 1.45, 2),
        ("sun", 6, 2.42, -4.36, 3.48, 3.7, 1.26, 2),
        ("lagoon", 7.58, 2.7, -7.38, 7.38, 4.7, .32, 7),
        ("pearl", 6.32, 2.55, 1.6, 5.94, 4.32, .86, 1),
        ("azure", 6, 2.36, -5.48, 3.24, 3.82, 1.32, 3),
        ("coppercoat", 6.56, 2.54, -.36, 4.46, 3.91, 1.13, 1),
    )[kind]
    m.box("rubber", (-length + .18, -half + .2, .59), (length - .18, half - .2, 1.34))
    m.box(paint, (-length, -half, 1.05), (length, half, 2.26))
    cabin(m, paint, back, nose, half - .19, 2.19, top, rake, windows)
    m.box("graphite", (length - .06, -1.21, 1.32), (length + .045, 1.21, 1.99))
    for i in range(4):
        h = 1.4 + i * .16
        m.box("chrome", (length, -1.1, h), (length + .06, 1.1, h + .045))
    for s in (-1, 1):
        x = length * s
        m.box("chrome", (x - .17, -half, .85), (x + .17, half, 1.19))
        m.box("pearl", (x - .19, -.6, .89), (x + .19, .6, 1.17))
        for end in (-1, 1):
            wheel(m, x - s * 2.03, end * (half - .16), .94, .92)
            y = end * (half - .6)
            m.box("stop" if s < 0 else "lamp", (x - .11, y - .38, 1.43), (x + .1, y + .38, 2.05))
        y = s * half
        m.box("navy" if kind == 3 else "chrome", (-length + .16, y - .038, 1.97),
              (length - .16, y + .038, 2.13))
        for i in range(windows):
            x = back + .24 + i * (nose - back) / windows
            m.box("graphite", (x, y - .055, 1.72), (x + .5, y + .055, 1.83))
    if kind == 1:
        m.box("rubber", (-.54, -1.14, 3.94), (.54, 1.14, 4.06))
        m.taper("lamp", (-.45, -1, 4.03), (.45, 1, 4.56), (.7, .78))
        for i in range(-3, 4):
            m.box("graphite", (.26, i * .23, 4.14), (.43, i * .23 + .13, 4.35))
    elif kind == 2:
        for x in (-4, .5, 4):
            m.box("pearl", (x - 1.19, -1.33, 4.93), (x + 1.19, 1.33, 5.27))
            for i in range(8):
                m.box("slate", (x - .94 + i * .23, -1, 5.25), (x - .85 + i * .23, 1, 5.29))
        m.box("navy", (7.01, -2.04, 4.04), (7.22, 2.04, 4.64))
        m.box("lamp", (7.2, -1.47, 4.25), (7.24, 1.47, 4.4))
    elif kind == 3:
        m.box("pearl", (-6.33, -2.58, 2.24), (1.42, 2.58, 5.24))
        for s in (-1, 1):
            y = s * 2.58
            for i in range(17):
                x = -6.16 + i * .46
                m.box("chrome", (x, y - .045, 2.32), (x + .067, y + .045, 5.09))
            m.box("azure", (-6.24, y - .06, 2.62), (1.34, y + .06, 3.3))
            m.box("graphite", (-6.4, s * .97, 2.34), (-6.31, s * .97 + .1, 5.04))
    elif kind == 4:
        for x in (-3.82, 1.22):
            m.box("chrome", (x, -2.18, 4.05), (x + .16, 2.18, 4.33))
        for y, color in ((-.88, "sun"), (.88, "pearl")):
            sphere(m, color, (-.76, y, 4.45), (4.68, .74, .18), IDENTITY)
            for x in (-3.7, 1.27):
                m.box("navy", (x, y - .6, 4.41), (x + .12, y + .6, 4.65))
    elif kind == 5:
        m.box("graphite", (-6.44, -2.38, 2.2), (-.51, 2.38, 2.33))
        for i in range(10):
            y = -2.06 + .45 * i
            m.box("deck", (-6.21, y, 2.26), (-.56, y + .39, 2.36))
        for s in (-1, 1):
            m.box(paint, (-6.54, 2.36 * s - .15, 2.16), (-.44, 2.36 * s + .15, 2.85))
        m.box(paint, (-6.53, -2.39, 2.21), (-6.26, 2.39, 2.87))


def wake(m, width):
    for s in (-1, 1):
        for i in range(25):
            t = i / 24
            p = (3 - 10.8 * t, s * (width * (.61 + .45 * math.sin(t * 2.3)) + 1.13 * t), 0)
            sphere(m, "foam", p, (.49, .36 + .13 * math.cos(i * 1.6), .09), IDENTITY)
            if i > 7:
                sphere(m, "foam", (p[0] - .28, p[1] - s * (.42 + .15 * math.sin(i)), 0),
                       (.31, .105, .04), IDENTITY)


def sail(m, foot, head, clew, colors):
    # Tensioned cloth bows out from the mast between battens.
    def point(t, u):
        x, y, z = (a + (b - a) * t + (c - a) * (1 - t) * u for a, b, c in zip(foot, head, clew))
        return x, y - .64 * math.sin(math.pi * u) * (1 - t), z

    for i, color in enumerate(colors):
        rings = [[point((i + j / 6) * .997 / len(colors), k / 32) for k in range(33)] for j in range(7)]
        faces = [(a, a + 1, a + 34, a + 33) for j in range(6) for a in range(j * 33, j * 33 + 32)]
        m.solid(color, sum(rings, []), faces, smooth=True)
        for a, b in zip(rings[0], rings[0][1:]):
            m.beam("pearl", a, b, .043)
    m.beam("graphite", foot, head, .14)
    m.beam("chrome", head, clew, .055)


def vessel(m, tier):
    color = ("navy", "coppercoat", "lagoon")[tier]
    wake(m, 2.32)
    outline = [(-5.96, -1.85), (-5.19, -2.31), (-1.65, -2.46), (1.54, -2.25),
               (3.47, -1.86), (5.46, -1.03), (6.84, -.1)]
    outline += [(x, -y) for x, y in reversed(outline)]
    for mat, lo, hi, a, b in (("coral", .02, .31, .86, .9), (color, .31, 1.24, .9, 1),
                                ("pearl", 1.24, 1.46, 1, 1.015), ("deck", 1.45, 1.51, .97, .97)):
        m.loft(mat, [[(x * scale, y * scale, z) for x, y in outline] for scale, z in ((a, lo), (b, hi))],
               smooth=False)
    for i, (x, y) in enumerate(outline):
        u, v = outline[i - 1]
        m.beam("chrome", (x, y, 1.4), (x, y, 2.1), .059)
        for h in (1.77, 2.1):
            m.beam("pearl", (x, y, h), (u, v, h), .068)
    for s in (-1, 1):
        for i in range(5):
            x = -4.52 + 1.47 * i
            y = s * (2.31 - .033 * (x + 1.66) ** 2)
            sphere(m, "chrome", (x, y, .91), (.23, .12, .23), IDENTITY)
            sphere(m, "pane", (x, y + s * .07, .91), (.18, .08, .18), IDENTITY)
        for x in (-4.89, 3.46):
            m.frustum("bronze", (x, s * 1.44), 1.49, 1.85, .14, .2)
    if tier == 2:
        m.taper("pearl", (-3.79, -1.37, 1.5), (1.27, 1.37, 2.12), (.84, .87))
        m.box("pane", (-2.14, -.82, 2.1), (-.37, .82, 2.21))
        sail(m, (1.14, 0, 2.4), (.63, 0, 10.45), (-5.37, 1.16, 2.82),
             ("coral", "sun", "canvas", "canvas", "canvas", "lagoon"))
        sail(m, (1.59, 0, 2.3), (.68, 0, 9.74), (6.12, -.49, 2.11),
             ("lagoon", "canvas", "canvas", "canvas"))
        m.beam("chrome", (1.2, 0, 1.5), (1.14, 0, 2.41), .18)
        return
    cabin(m, "pearl" if not tier else "lagoon", -3.82, 2.89, 1.68, 1.67, 3.43, .59, 5)
    m.box("pearl", (-3.91, -1.78, 1.48), (3.05, 1.78, 2.26))
    for s in (-1, 1):
        for x in (-2.65, 1.89):
            ring = Matrix.Translation((x, s * 1.8, 2.19)) @ Matrix.Rotation(math.pi / 2, 4, "X")
            for i in range(24):
                turn = ring @ Matrix.Rotation(i * math.tau / 24, 4, "Z")
                m.box("pearl" if i % 6 < 2 else "coral", (.29, -.075, -.095), (.49, .075, .095), turn)
    if not tier:
        cabin(m, "pearl", -.51, 2.03, 1.26, 3.66, 4.59, .26, 2)
        for h, end, mat in ((3.65, 4.24, "navy"), (4.24, 5.19, "coral"), (5.19, 5.52, "graphite")):
            m.frustum(mat, (-2.14, 0), h, end, .82, .82, 48)
        m.frustum("rubber", (-2.14, 0), 5.5, 5.56, .64, .64)
    else:
        for x in (-2.4, -1.33, -.26):
            m.box("deck", (x, -.96, 3.67), (x + .89, .96, 3.85))
        m.frustum("pearl", (1.23, 0), 3.67, 5.23, .14, .096)
        m.box("chrome", (1.11, -1.21, 4.8), (1.36, 1.21, 5.06))
        sphere(m, "lamp", (1.23, 0, 5.32), (.24, .24, .23), IDENTITY)


def limb(m, paint, start, end, r0, r1):
    axis = Vector(end) - Vector(start)
    transform = Matrix.Translation(start) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.frustum(paint, (0, 0), 0, axis.length, r0, r1, 24, transform)
    sphere(m, paint, end, (r1, r1, r1), IDENTITY)


def windsurf(m, tier):
    color, stripe = ("azure", "lagoon") if tier else ("coral", "sun")
    wake(m, 1.03)
    sphere(m, "pearl", (0, 0, .17), (5.9, 1.2, .29), IDENTITY)
    sphere(m, color, (.27, 0, .27), (5.49, .84, .24), IDENTITY)
    sail(m, (1.48, 0, .37), (.24, -.32, 10.04), (-4.48, -1.05, 1.47),
         (color, stripe, "canvas", color, stripe, "canvas", color))
    m.beam("graphite", (1.03, -.13, 3.99), (-2.89, .19, 3.99), .14)
    for s in (-1, 1):
        knee = (-.96 + s * .66, 1.07, 1.68)
        limb(m, "navy", (-.71 + s * 1.03, .55, .45), knee, .19, .27)
        limb(m, "navy", knee, (-1.64 + s * .35, 1.79, 2.62), .27, .36)
        limb(m, "face", (-1.44 + s * .46, 1.98, 4.14), (-.87 + s * .81, .08, 3.99), .22, .16)
    sphere(m, "graphite", (-1.55, 1.9, 3.08), (.83, .46, 1.03), IDENTITY)
    sphere(m, stripe, (-1.49, 1.92, 3.79), (.87, .55, .79), IDENTITY)
    sphere(m, "face", (-1.37, 1.83, 5.13), (.52, .56, .69), IDENTITY)
    sphere(m, "shadow", (-1.49, 1.88, 5.49), (.63, .62, .51), IDENTITY)


def fin(m, paint, points, thickness):
    m.prism(paint, points, -thickness, thickness, Matrix.Rotation(math.pi / 2, 4, "X"))


def wing(m: Model, paint: str, span: float, tip: float, side: int) -> None:
    sections = []
    seam = []
    for t in (0, .17, .42, .68, .83, .88, .94, 1):
        leading = 2.17 * (1-t) + (tip+.76) * t
        trailing = -2.11 * (1-t) + (tip-.73) * t
        y = side * (.51 + (span-.51) * t)
        ring = []
        for j in range(48):
            a = math.tau * j / 48
            u = (1-math.cos(a)) / 2
            thickness = (.175-.101*t) * (1.32-.8*u) * math.sin(a)
            ring.append((leading + (trailing-leading)*u, y, -.28 + .22*t + .085*math.sin(math.pi*u) + thickness))
        seam.append(ring[20])
        sections.append(ring[::-side])
    m.loft("airframe", sections[:5])
    m.loft("wing-band", sections[4:6])
    m.loft(paint, sections[5:])
    for a, b in zip(seam[1:4], seam[2:5], strict=True):
        m.beam("panel", a, b, .044)


def engine(m: Model, paint: str, span: float, side: int) -> None:
    hub = Matrix.Translation((.48, span*side*.49, -.8)) @ Matrix.Rotation(math.pi/2, 4, "Y")
    profile = ((-1.71, .37), (-1.57, .53), (-1.23, .65), (-.72, .76), (.05, .83), (1.21, .86), (1.52, .84))
    angles = [math.tau * i / 64 for i in range(64)]
    m.loft(paint, [[(r*math.cos(a), r*math.sin(a), h) for a in angles] for h, r in profile], hub)
    points = ((1.5, .84), (1.65, .85), (1.77, .82), (1.82, .76), (1.78, .69), (1.65, .68), (1.49, .7))
    vertices = [(r*math.cos(a), r*math.sin(a), h) for h, r in points for a in angles]
    faces = [(r*64+i, r*64+(i+1)%64, ((r+1)%7)*64+(i+1)%64, ((r+1)%7)*64+i)
             for r in range(7) for i in range(64)]
    m.solid("chrome", vertices, faces, hub, smooth=True, part="intake-rim")
    m.frustum("rubber", (0, 0), 1.52, 1.55, .695, .695, 32, hub)
    m.frustum("chrome", (0, 0), 1.55, 1.96, .24, .05, 24, hub)
    for i in range(21):
        turn = hub @ Matrix.Rotation(i*math.tau/21, 4, "Z")
        m.solid("fan", [(.19, -.035, 1.6), (.33, .02, 1.68), (.54, .102, 1.67), (.66, .17, 1.61),
                        (.61, .24, 1.56), (.43, .151, 1.57), (.21, .046, 1.57)], [(0, 1, 6), (1, 2, 5, 6), (2, 3, 4, 5)], turn)
    m.taper("airframe", (-.93, span*side*.49-.19, -.76), (1.34, span*side*.49+.19, -.14), (.72, .84))


def aircraft(m, tier):
    paint, span, length, sweep = (("coral", 6.35, 6.2, .29), ("lagoon", 7.69, 7.26, 1.44),
                                   ("azure", 8.64, 8.49, 3.19))[tier]
    radius = .94 + .15 * tier
    rings = [(-1, .04, .56), (-.93, .24, .42), (-.74, .57, .2), (-.53, .89, .06),
             (-.39, 1, 0), (.58, 1, 0), (.73, .97, -.03), (.83, .9, -.13),
             (.91, .7, -.22), (.96, .51, -.26), (.99, .28, -.26), (1, .04, -.26)]
    angles = [math.tau * i / 96 for i in range(96)]
    m.loft("airframe", [[(u * length, w * radius * math.cos(a), z + w * radius * math.sin(a))
                        for a in angles] for u, w, z in rings])
    sphere(m, "cockpit", (length * .747, 0, .44), (.133 * length, radius * 1.01, radius * .68), IDENTITY)
    m.beam("airframe", (length * .895, 0, .27), (length * .79, 0, radius + .16), .106)
    tail = -length
    fin(m, paint, [(tail + .26, .4), (tail + 3.83, .35), (tail + 1.11, 3.31), (tail + .09, 3.31)], .15)
    fin(m, "sun", [(tail + .08, 2.52), (tail + 1.87, 2.52), (tail + 1.42, 3.03),
                   (tail + .08, 3.03)], .16)
    for s in (-1, 1):
        for i in range(6 + 3 * tier):
            x = length * (-.39 + i / (6 + 3 * tier))
            sphere(m, "panel", (x, s * radius * .929, .31), (.197, .129, .218), IDENTITY, part="window-seals")
            sphere(m, "cockpit", (x, s * radius * .951, .31), (.151, .122, .166), IDENTITY, part="side-windows")
        for x in (length * -.43, length * .59):
            y = s * radius * .954
            for a, b in (((x-.21, y, .11), (x-.21, y, .55)), ((x+.21, y, .11), (x+.21, y, .55)),
                         ((x-.21, y, .55), (x+.21, y, .55))):
                m.beam("panel", a, b, .039)
        m.beam(paint, (tail * .45, s * radius, -.11), (length * .63, s * radius, -.11), .18)
        m.beam(paint, (tail * .45, s * radius, -.11), (tail * .88, s * .39, .56), .18)
        m.prism(paint, [(tail + .34, 0), (tail + 3.36, 0), (tail + 1.37, 3.34 * s),
                        (tail + .19, 3.34 * s)][::s], .34, .61)
        tip = .16 - sweep
        wing(m, paint, span, tip, s)
        if tier == 2:
            m.beam(paint, (tip, s * span, -.23), (tip - .46, s * (span + .31), .82), .25, depth=.69)
        sphere(m, "stop" if s > 0 else "lamp", (tip + .64, s * span, -.08), (.16, .18, .16), IDENTITY)
        if tier:
            engine(m, paint, span, s)
    if not tier:
        hub = Matrix.Translation((length, 0, -.16)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        m.frustum(paint, (0, 0), -.35, .46, .68, .09, 48, hub)
        for i in range(3):
            turn = hub @ Matrix.Rotation(i * math.tau / 3, 4, "Z")
            m.prism("graphite", [(.2, -.14), (1.83, -.19), (1.9, .08), (.61, .19), (.2, .135)], .08, .2, turn)
            m.prism("sun", [(1.78, -.188), (2.02, -.19), (2.11, -.108), (2.05, .046), (1.86, .089)], .08, .2, turn)


def helicopter(m, phase):
    sphere(m, "sun", (1.36, 0, 2.86), (4.31, 2.18, 2.14), IDENTITY)
    sphere(m, "pane", (3.48, 0, 3.16), (2.46, 2.11, 1.72), IDENTITY)
    sphere(m, "coral", (.18, 0, 4.53), (2.34, 1.47, .81), IDENTITY)
    for s in (-1, 1):
        sphere(m, "pane", (.74, s * 1.88, 3.37), (1.06, .34, .75), IDENTITY)
        m.beam("chrome", (-1.97, 2.04 * s, .23), (4.21, 2.04 * s, .23), .24)
        m.beam("chrome", (4.17, 2.04 * s, .23), (4.76, 2.04 * s, .61), .23)
        for x in (-.44, 3.45):
            m.beam("graphite", (x, s * 1.16, 1.79), (x, s * 2.04, .22), .26)
        for i in range(5):
            x = -1.01 + .29 * i
            m.beam("graphite", (x, s * 1.42, 4.51), (x + .18, s * 1.03, 5.09), .13)
    tail = Matrix.Translation((-8.11, 0, 3.69)) @ Matrix.Rotation(math.pi * .54, 4, "Y")
    m.frustum("coral", (0, 0), 0, 7, .31, 1.07, 48, tail)
    fin(m, "sun", [(-8.29, 3.42), (-6.21, 3.44), (-7.66, 5.91), (-8.42, 5.91)], .16)
    m.box("coral", (-7.44, -2.01, 3.57), (-6.32, 2.01, 3.84))
    for j in range(4):
        pivot = Matrix.Translation((-7.91, .46, 4.32)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        rot = Matrix.Rotation(j * math.pi / 2 + phase * math.pi / 4, 4, "Z")
        m.box("graphite", (-.19, -.19, 0), (1.37, .19, .14), pivot @ rot)
        rot = Matrix.Translation((.58, 0, 0)) @ rot
        m.box("graphite", (0, -.49, 5.83), (7.56, .49, 6.19), rot)
        m.box("sun", (7.51, -.49, 5.82), (7.89, .49, 6.2), rot)
    m.frustum("chrome", (.58, 0), 5.16, 6.29, .43, .29, 40)


def crawler(m, phase):
    # The cursor faces right throughout. The shoes advance one pitch per cycle.
    for s in (-1, 1):
        y = 2.35 * s
        for i in range(5):
            wheel(m, -5.2 + i * 2.04, y, 1.39, 1.03, phase * s / 96)
        m.box("rubber", (-5.21, y - .29, .21), (3, y + .29, 2.46))
        m.box("sun", (-5.67, y - .69, 2.51), (3.56, y + .69, 2.93))
        for i in range(40):
            dist = (i + phase / 8) * (8.16 + math.pi * 1.22) / 20
            sign = 1 if i < 20 else -1
            dist %= 8.16 + math.pi * 1.22
            angle = max(0, (dist - 8.16) / 1.22)
            x = -1.12 + sign * (min(dist, 8.16) - 4.08 + 1.22 * math.sin(angle))
            shoe = Matrix.Translation((x, y, 1.39 + sign * 1.22 * math.cos(angle)))
            shoe @= Matrix.Rotation(angle + (math.pi if sign < 0 else 0), 4, "Y")
            m.box("graphite", (-.29, -.63, -.1), (.29, .63, .08), shoe)
            m.box("slate", (-.09, -.61, .07), (.09, .61, .14), shoe)
        m.beam("sun", (1.76, 3.09 * s, 1.39), (6.72, 3.09 * s, .86), .42)
        m.beam("graphite", (1.06, 1.63 * s, 4.08), (4.26, 2.49 * s, 3.01), .45)
        m.beam("chrome", (4.21, 2.48 * s, 3.02), (6.45, 3.06 * s, 2.29), .29)
    m.box("sun", (-6.01, -2, 1.61), (4.56, 2, 4.16))
    m.box("graphite", (4.47, -1.74, 2.2), (4.7, 1.74, 3.92))
    for i in range(10):
        y = -1.51 + .33 * i
        m.box("chrome", (4.64, y, 2.36), (4.78, y + .074, 3.8))
    cabin(m, "sun", -5.56, -.74, 1.87, 4.13, 6.91, .62, 2)
    m.frustum("graphite", (2, 1.23), 4.13, 6.62, .26, .26)
    m.frustum("chrome", (2, 1.23), 6.53, 6.76, .36, .39)
    m.frustum("coral", (-3, 0), 7.14, 7.81, .47, .38)
    beacon = Matrix.Translation((-3, 0, 7.51)) @ Matrix.Rotation(math.tau * phase / 8, 4, "Z")
    sphere(m, "lamp", (.37, 0, 0), (.21, .33, .28), beacon)
    for i in range(13):
        a = (i - 6) * .093
        plate = Matrix.Translation((9.62 - 3.1 * math.cos(a), 0, 1.94 + 3.1 * math.sin(a)))
        plate @= Matrix.Rotation(a, 4, "Y")
        m.box("chrome" if i == 0 else "sun", (-.2, -3.86, -.16), (.13, 3.86, .16), plate)
    for s in (-1, 1):
        m.box("lamp", (-.97, s * 1.64 - .24, 4.12), (-.56, s * 1.64 + .24, 4.59))
        m.box("sun", (6.28, 3.81 * s - .1, .22), (7.29, 3.81 * s + .1, 3.69))


def bicycle(m, variant):
    frame, jersey = ("sun", "coral") if variant else ("lagoon", "azure")
    for x in (-4.06, 4.06):
        hub = Matrix.Translation((x, 0, 2.26)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        m.frustum("chrome", (0, 0), -.51, .51, .31, .31, 32, hub)
        for i in range(48):
            turn = hub @ Matrix.Rotation(i * math.tau / 48, 4, "Z")
            m.box("rubber", (1.81, -.17, -.26), (2.28, .17, .26), turn)
            m.box("chrome", (1.71, -.14, -.17), (1.85, .14, .17), turn)
            if i % 2 == 0:
                m.beam("chrome", (0, 0, -.21 if i % 4 else .21), (1.78, 0, 0), .047, turn)
    saddle, bar, crank = (-1.23, 0, 5.59), (3.06, 0, 5.88), (0, 0, 2.21)
    for a, b in ((saddle, bar), (crank, saddle), (crank, bar), (saddle, (-4.06, 0, 2.26)),
                 (crank, (-4.06, 0, 2.26)), (bar, (4.06, 0, 2.26))):
        m.beam(frame, a, b, .34)
    m.beam("graphite", (2.79, -1.66, 6.49), (2.79, 1.66, 6.49), .26)
    m.beam("chrome", bar, (2.79, 0, 6.49), .28)
    sphere(m, "rubber", saddle, (1.09, .68, .27), IDENTITY)
    drive = Matrix.Translation((0, -.54, 2.21)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    m.frustum("graphite", (0, 0), -.08, .08, .79, .79, 48, drive)
    for s in (-1, 1):
        m.beam("bronze", (-4.06, -.54, 2.26 + s * .26), (0, -.54, 2.21 + s * .79), .12)
        foot = (.32 * s, .88 * s, 2.38 + .97 * s)
        knee = (1.23 + .67 * s, .93 * s, 4.46 + .71 * s)
        m.beam("graphite", crank, foot, .21)
        sphere(m, "pearl", foot, (.87, .43, .34), IDENTITY)
        limb(m, "face", foot, knee, .26, .39)
        limb(m, "navy", knee, (-1.21, .57 * s, 6.24), .43, .63)
        elbow = (1.34, 1.41 * s, 7.18)
        limb(m, jersey, (.41, .84 * s, 8.36), elbow, .41, .34)
        limb(m, "face", elbow, (2.79, 1.24 * s, 6.49), .30, .21)
        sphere(m, "rubber", (2.79, 1.24 * s, 6.49), (.4, .34, .37), IDENTITY)
    torso = Matrix.Translation((-.47, 0, 7.44)) @ Matrix.Rotation(.57, 4, "Y")
    sphere(m, jersey, (0, 0, 0), (.96, 1.14, 2.04), torso)
    sphere(m, "face", (1.06, 0, 9.86), (1.08, 1.02, 1.18), IDENTITY)
    sphere(m, "pane", (1.69, 0, 10), (.65, 1.01, .35), IDENTITY)
    sphere(m, frame, (.94, 0, 10.62), (1.43, 1.15, .81), IDENTITY)
    for y in (-.56, 0, .56):
        sphere(m, "navy", (.87, y, 11.29 - .22 * abs(y)), (.89, .13, .24), IDENTITY)


def dust(m, phase):
    t = phase / 7
    for i in range(68):
        theta = 2.4 * i
        radius = 1.66 + .58 * math.sin(i * 4.7)
        size = radius * (.14 + math.sin(math.pi * (.18 + t * .79)))
        r = (.35 + .65 * t) * (3.9 + 2.7 * math.sin(i * 1.48))
        pos = (r * math.cos(theta), r * math.sin(theta), 1.42 + t * 4.51 + math.cos(i * .46) * 1.56)
        sphere(m, ("path", "sand", "coping")[i % 3], pos, (size, size, size * .86), IDENTITY)
    for i in range(19):
        a = i * 2.4
        radius = (2.9 + 4.8 * t) * (.87 + .13 * math.sin(2 * i))
        height = .35 + (2.5 + 1.9 * math.cos(i)) * (4 * t * (1 - t))
        turn = Matrix.Translation((math.cos(a) * radius, math.sin(a) * radius, height))
        turn @= Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(6 * t, 4, "X")
        m.box("iron" if i % 2 else "slate", (-.41, -.36, -.26), (.41, .36, .26), turn)


# Vehicle sequence order, excluding the four shadow rows derived from alpha.
ROWS = ((vessel, 3, 1.9), (dust, 1, 2.9), (crawler, 1, 2.45), (aircraft, 3, 0),
        (traffic, 6, 1.65), (helicopter, 2, 2.35), (windsurf, 2, 2.6), (bicycle, 2, 4.4))


def aircraft_finish(scene: bpy.types.Scene) -> None:
    material("airframe", "#e6e6df", rough=.37, metal=.16, vary=.045, grain=3.5)
    material("cockpit", "#10364f", rough=.18, metal=.34, vary=.17, grain=1.36)
    material("wing-band", "#a5bbc3", rough=.42, metal=.28, vary=.075, grain=4.6)
    material("fan", "#5d6970", rough=.37, metal=.61, vary=.13, grain=7.2)
    material("panel", "#596b72", rough=.53, metal=.35, vary=.09, grain=5)
    for name in ("airframe", "cockpit"):
        tree = MATERIALS[name].node_tree
        assert tree is not None
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        socket(shader.inputs, "Coat Weight").default_value = .29 if name == "airframe" else .57
        socket(shader.inputs, "Coat Roughness").default_value = .19
    sun = bpy.data.lights["sun"]
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 3.25
    sun.color = (1, .955, .87)
    sun.angle = math.radians(6)
    assert scene.world and scene.world.node_tree
    sky = next(node for node in scene.world.node_tree.nodes if node.type == "BACKGROUND")
    socket(sky.inputs, "Strength").default_value = .68


def render(builder, variant, shift, row, output):
    setup(48 if builder is aircraft else 32)
    paints()
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.camera.data.ortho_scale = 20
    scene.camera.data.shift_y = shift / 20
    if builder is aircraft:
        aircraft_finish(scene)
        # Keep the wings distinct from the fuselage in the two broadside views.
        scene.camera.rotation_euler.x = math.radians(38)
        scene.camera.location = scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 300))
    animated = builder in (dust, crawler)
    objects = {}
    for direction in range(8):
        if not direction or animated:
            m = Model()
            builder(m, direction if animated else variant)
            objects = m.finish({key: .075 if key in {"chrome", "rubber", "graphite"} else .12 for key in m.parts})
        for obj in objects.values():
            obj.rotation_euler.z = math.radians(111 if animated else -90 - 45 * direction)
        render_frame(output / f"{row:02}-{direction}.png")
        if animated:
            for obj in objects.values():
                bpy.data.objects.remove(obj, do_unlink=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="holiday-traffic-") as directory:
        folder = Path(directory)
        row = 0
        for builder, variants, shift in ROWS:
            for variant in range(variants):
                render(builder, variant, shift, row, folder)
                row += 1
        files = sorted(folder.glob("*.png"))
        assert len(files) == 20 * 8
        save_sheet([str(path) for path in files], 8, ROOT / "art/fleet-renders.webp")
