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
    angles = [i * math.tau / 48 for i in range(48)]
    profile = (
        (-0.39, 0.71),
        (-0.38, 0.85),
        (-0.30, 0.964),
        (-0.19, 1),
        (0.17, 1),
        (0.29, 0.975),
        (0.37, 0.895),
        (0.39, 0.70),
    )
    m.loft("rubber", [[(r * math.cos(a), r * math.sin(a), z) for a in angles] for z, r in profile], hub)
    for paint, lo, hi, r in (
        ("chrome", 0.38, 0.407, 0.697),
        ("graphite", 0.406, 0.427, 0.608),
        ("chrome", 0.423, 0.479, 0.223),
        ("body-trim", 0.479, 0.50, 0.138),
    ):
        m.frustum(paint, (0, 0), lo, hi, r, r, 32, hub)
    for i in range(32):
        turn = hub @ Matrix.Rotation(math.tau * (i / 32 + phase), 4, "Z")
        for y in (-0.127, 0.127):
            tread = turn @ Matrix.Translation((1, 0, y)) @ Matrix.Rotation(y * 2, 4, "X")
            m.box("tire-tread", (-0.016, -0.047, -0.113), (0.029, 0.047, 0.113), tread)
        if i % 4 == 0:
            m.taper("chrome", (0.193, -0.075, 0.420), (0.606, 0.075, 0.449), (0.91, 0.77), turn)
            m.frustum("body-trim", (0.313, 0), 0.446, 0.48, 0.054, 0.054, 8, turn)


def cabin(m, paint, back, front, half, z, top, rake, windows):
    rear, nose = back + rake * 0.65, front - rake
    m.loft(
        "pane",
        [
            [(a, -w, h), (b, -w, h), (b, w, h), (a, w, h)]
            for a, b, w, h in ((back, front, half, z), (rear, nose, half - 0.21, top))
        ],
        smooth=False,
    )
    m.loft(
        paint,
        [
            [(a, -w, h), (b, -w, h), (b, w, h), (a, w, h)]
            for a, b, w, h in (
                (rear - 0.15, nose + 0.16, half - 0.09, top - 0.066),
                (rear - 0.12, nose + 0.13, half - 0.04, top + 0.13),
                (rear + 0.04, nose - 0.01, half - 0.22, top + 0.26),
            )
        ],
        smooth=False,
    )
    for s in (-1, 1):
        m.beam("body-trim", (back, s * half, z + 0.032), (front, s * half, z + 0.032), 0.094)
        m.beam("chrome", (rear, s * (half - 0.24), top - 0.054), (nose, s * (half - 0.24), top - 0.054), 0.068)
    for lower, upper, end in ((front, nose, 1), (back, rear, -1)):
        for y in (-0.29, 0.29):
            m.beam(
                "body-trim",
                (lower + end * 0.037, y * half, z + 0.02),
                (upper + end * 0.037, y * (half - 0.21), top - 0.05),
                0.077,
            )
    for side in (-1, 1):
        m.beam(
            "graphite",
            (front - 0.014, side * 0.2, z + 0.075),
            (front - rake * 0.34 + 0.028, side * 0.63, z + (top - z) * 0.34),
            0.045,
        )

    for s in (-1, 1):
        for index in range(windows + 1):
            u = index / windows
            m.beam(
                paint,
                (back + u * (front - back), s * half, z),
                (rear + u * (nose - rear), s * (half - 0.21), top),
                0.18,
            )
        m.beam("chrome", (front - 0.28, s * half, z + 0.16), (front - 0.45, s * (half + 0.45), z + 0.4), 0.09)
        sphere(m, paint, (front - 0.45, s * (half + 0.45), z + 0.4), (0.18, 0.25, 0.18), IDENTITY)


def traffic(m, kind):
    paint, length, half, back, nose, top, rake, windows = (
        ("coral", 5.25, 2.22, -3.65, 2.85, 3.48, 1.45, 2),
        ("sun", 6, 2.42, -4.36, 3.48, 3.7, 1.26, 2),
        ("lagoon", 7.58, 2.7, -7.38, 7.38, 4.7, 0.32, 7),
        ("pearl", 6.32, 2.55, 1.6, 5.94, 4.32, 0.86, 1),
        ("azure", 6, 2.36, -5.48, 3.24, 3.82, 1.32, 3),
        ("coppercoat", 6.56, 2.54, -0.36, 4.46, 3.91, 1.13, 1),
    )[kind]
    m.box("rubber", (-length + 0.18, -half + 0.2, 0.59), (length - 0.18, half - 0.2, 1.34))
    hull = []
    for z, width, depth, taper in (
        (1.02, half - 0.17, length - 0.12, 0.48),
        (1.32, half, length, 0.40),
        (2.03, half, length, 0.34),
        (2.22, half - 0.092, length - 0.135, 0.41),
    ):
        hull.append(
            [
                (-depth, width - taper, z),
                (-depth + taper, width, z),
                (depth - taper, width, z),
                (depth, width - taper, z),
                (depth, -width + taper, z),
                (depth - taper, -width, z),
                (-depth + taper, -width, z),
                (-depth, -width + taper, z),
            ]
        )
    m.loft(paint, [ring[::-1] for ring in hull], smooth=False)
    m.taper(paint, (nose - 0.18, -half + 0.2, 2.16), (length - 0.24, half - 0.2, 2.48), (0.91, 0.84))
    cabin(m, paint, back, nose, half - 0.19, 2.19, top, rake, windows)
    m.box("graphite", (length - 0.06, -1.21, 1.32), (length + 0.045, 1.21, 1.99))
    for i in range(6):
        h = 1.39 + i * 0.103
        m.box("chrome", (length, -1.1, h), (length + 0.059, 1.1, h + 0.028))
    for i in range(11):
        y = -1.03 + i * 0.2
        m.box("body-trim", (length + 0.03, y - 0.018, 1.36), (length + 0.065, y + 0.018, 1.94))
    sphere(m, "chrome", (length + 0.064, 0, 1.91), (0.086, 0.195, 0.102), IDENTITY)
    for x in (-length, length):
        m.box("body-trim", (x - 0.19, -0.49, 0.885), (x + 0.19, 0.49, 1.13))
        m.box("pearl", (x - 0.205, -0.39, 0.935), (x + 0.205, 0.39, 1.067))
        for side in (-1, 1):
            m.box(
                "rubber", (x - 0.19, side * (half - 0.28) - 0.16, 0.949), (x + 0.19, side * (half - 0.28) + 0.16, 1.08)
            )
    for s in (-1, 1):
        x = length * s
        m.box("chrome", (x - 0.17, -half, 0.85), (x + 0.17, half, 1.19))
        m.box("pearl", (x - 0.19, -0.6, 0.89), (x + 0.19, 0.6, 1.17))
        for end in (-1, 1):
            wheel(m, x - s * 2.03, end * (half - 0.16), 0.94, 0.92)
            y = end * (half - 0.6)
            m.box("body-trim", (x - 0.112, y - 0.39, 1.41), (x + 0.112, y + 0.39, 2.07))
            m.taper(
                "stop" if s < 0 else "headlight", (x - 0.12, y - 0.33, 1.50), (x + 0.12, y + 0.33, 1.986), (0.97, 0.94)
            )
            m.box("sun", (x - 0.13, y - 0.29, 1.51), (x + 0.13, y + 0.29, 1.63))
            for k in (-0.19, 0, 0.19):
                m.box("chrome", (x - 0.123, y + k - 0.014, 1.67), (x + 0.123, y + k + 0.014, 1.94))
        y = s * half
        m.box("navy" if kind == 3 else "chrome", (-length + 0.16, y - 0.038, 1.97), (length - 0.16, y + 0.038, 2.13))
        for i in range(windows):
            x = back + 0.24 + i * (nose - back) / windows
            m.box("body-trim", (x, y - 0.039, 1.70), (x + 0.50, y + 0.039, 1.84))
            m.box("chrome", (x + 0.054, y - 0.068, 1.753), (x + 0.445, y + 0.068, 1.821))
            x += 0.57
            m.beam("body-trim", (x, y, 1.22), (x, y, 2.09), 0.047)
        m.beam("body-trim", (-length + 0.38, y, 1.29), (length - 0.39, y, 1.29), 0.092)
        for axle in (-length + 2.03, length - 2.03):
            for i in range(10):
                a, b = (math.pi * j / 10 for j in (i, i + 1))
                m.beam(
                    paint,
                    (axle + 1.015 * math.cos(a), y + s * 0.031, 0.94 + 1.02 * math.sin(a)),
                    (axle + 1.015 * math.cos(b), y + s * 0.031, 0.94 + 1.02 * math.sin(b)),
                    0.117,
                )
        m.beam("body-trim", (back + 0.15, y * 0.992, 2.24), (nose - 0.28, y * 0.992, 2.24), 0.069)
    if kind == 1:
        m.box("rubber", (-0.54, -1.14, 3.94), (0.54, 1.14, 4.06))
        m.taper("lamp", (-0.45, -1, 4.03), (0.45, 1, 4.56), (0.7, 0.78))
        for i in range(-3, 4):
            m.box("graphite", (0.26, i * 0.23, 4.14), (0.43, i * 0.23 + 0.13, 4.35))
        for side in (-1, 1):
            for i in range(6):
                for j in range(2):
                    if (i + j) % 2:
                        x = -3.03 + i * 0.52
                        m.box(
                            "body-trim",
                            (x, side * half - 0.026, 1.362 + j * 0.19),
                            (x + 0.48, side * half + 0.026, 1.542 + j * 0.19),
                        )
    elif kind == 2:
        for x in (-4, 0.5, 4):
            m.box("pearl", (x - 1.19, -1.33, 4.93), (x + 1.19, 1.33, 5.27))
            for i in range(8):
                m.box("slate", (x - 0.94 + i * 0.23, -1, 5.25), (x - 0.85 + i * 0.23, 1, 5.29))
        m.box("navy", (7.01, -2.04, 4.04), (7.22, 2.04, 4.64))
        m.box("lamp", (7.2, -1.47, 4.25), (7.24, 1.47, 4.4))
        for side in (-1, 1):
            y = side * (half + 0.017)
            for x in (4.51, 5.6):
                m.box("body-trim", (x, y - 0.034, 1.09), (x + 0.08, y + 0.034, 2.17))
            m.box("pearl", (-7.31, y - 0.037, 1.57), (7.17, y + 0.037, 1.75))
            for x in (-6.28, -1.91, 1.14, 4.7):
                m.box("sun", (x, y - 0.058, 1.49), (x + 0.21, y + 0.058, 1.63))
        for z in (1.29, 1.48, 1.67):
            m.box("chrome", (5.1, half - 0.23, z), (6.15, half + 0.14, z + 0.072))
    elif kind == 3:
        m.box("pearl", (-6.33, -2.58, 2.24), (1.42, 2.58, 5.24))
        for s in (-1, 1):
            y = s * 2.58
            for i in range(17):
                x = -6.16 + i * 0.46
                m.box("chrome", (x, y - 0.045, 2.32), (x + 0.067, y + 0.045, 5.09))
            m.box("azure", (-6.24, y - 0.06, 2.62), (1.34, y + 0.06, 3.3))
            m.box("graphite", (-6.4, s * 0.97, 2.34), (-6.31, s * 0.97 + 0.1, 5.04))
            m.box("graphite", (-6.42, s * 0.065 - 0.06, 2.31), (-6.30, s * 0.065 + 0.06, 5.17))
            for h in (2.63, 3.62, 4.57):
                m.box("chrome", (-6.48, s * 1.76 - 0.21, h), (-6.31, s * 1.76 + 0.21, h + 0.094))
            for i in range(4):
                x = -5.52 + i * 1.54
                m.box("body-trim", (x, y - 0.031, 4.53), (x + 0.87, y + 0.031, 4.68))
        m.box("chrome", (-6.5, -2.37, 4.94), (1.43, 2.37, 5.05))
    elif kind == 4:
        for x in (-3.82, 1.22):
            m.box("chrome", (x, -2.18, 4.05), (x + 0.16, 2.18, 4.33))
        for y, color in ((-0.88, "sun"), (0.88, "pearl")):
            sphere(m, color, (-0.76, y, 4.45), (4.68, 0.74, 0.18), IDENTITY)
            for x in (-3.7, 1.27):
                m.box("navy", (x, y - 0.6, 4.41), (x + 0.12, y + 0.6, 4.65))
            for side in (-1, 1):
                m.beam("chrome", (-4.43, y + side * 0.54, 4.44), (2.45, y + side * 0.54, 4.44), 0.065)
            for x in (-4.01, -2.29):
                m.beam("navy", (x, y, 4.525), (x + 0.69, y, 4.59), 0.105)
            m.beam("navy", (-3.94, y, 4.52), (-4.42, y, 4.23), 0.067)
    elif kind == 5:
        m.box("graphite", (-6.44, -2.38, 2.2), (-0.51, 2.38, 2.33))
        for i in range(10):
            y = -2.06 + 0.45 * i
            m.box("deck", (-6.21, y, 2.26), (-0.56, y + 0.39, 2.36))
        for s in (-1, 1):
            m.box(paint, (-6.54, 2.36 * s - 0.15, 2.16), (-0.44, 2.36 * s + 0.15, 2.85))
        m.box(paint, (-6.53, -2.39, 2.21), (-6.26, 2.39, 2.87))
        for side in (-1, 1):
            m.box("body-trim", (-6.48, side * 2.41 - 0.115, 2.785), (-0.43, side * 2.41 + 0.115, 2.896))
            for x in (-5.66, -4.34, -2.35, -1.04):
                m.box("chrome", (x, side * 2.44 - 0.081, 2.49), (x + 0.106, side * 2.44 + 0.081, 2.78))
        m.box("body-trim", (-6.57, -0.66, 2.54), (-6.37, 0.66, 2.67))
        m.box("chrome", (-6.62, -0.42, 2.57), (-6.49, 0.42, 2.65))
    else:
        m.taper(paint, (-length + 0.12, -half + 0.16, 2.175), (back + 0.28, half - 0.16, 2.35), (0.96, 0.88))
        for side in (-1, 1):
            m.beam(
                "body-trim",
                (nose + 0.16, side * (half - 0.32), 2.47),
                (length - 0.45, side * (half - 0.32), 2.38),
                0.066,
            )
            m.beam(
                "chrome", (-length + 0.34, side * (half - 0.22), 2.17), (back - 0.08, side * (half - 0.22), 2.17), 0.059
            )


def marine_outline(tier: int) -> list[tuple[float, float]]:
    stern, beam = ((-5.75, 2.36), (-5.32, 2.17), (-5.52, 2.01))[tier]
    half = [(stern, 0), (stern, -beam * .58), (stern + .58, -beam * .91),
            (stern + 2.3, -beam), (-.52, -beam), (1.86, -beam * .9),
            (3.85, -beam * .67), (5.55, -beam * .36), (6.69, 0)]
    knots = half + [(x, -y) for x, y in reversed(half[1:-1])]
    outline = []
    for i, (x, y) in enumerate(knots):
        before, after, following = (knots[j % len(knots)] for j in (i - 1, i + 1, i + 2))
        for j in range(8):
            t = j / 8
            px, py = (
                b + .5 * t * (c - a + t * (2*a - 5*b + 4*c - d + t * (3*b - a - 3*c + d)))
                for a, b, c, d in zip(before, (x, y), after, following, strict=True)
            )
            outline.append((px, py))
    return outline


def marine_wake(m: Model, width: float) -> None:
    material("marine-surf", "#93d8dc", rough=.43, grain=6, vary=.19)
    material("marine-froth", "#e0f7eb", rough=.51, grain=8, vary=.14)
    for side in (-1, 1):
        for streak, name in enumerate(("marine-surf", "marine-froth", "marine-surf")):
            rings = []
            for j in range(65):
                t = j / 64
                x = 4.8 - (12.85 - streak*.6)*t
                y = side * (width * (.54 + .51 * math.sin(t*2.3)) + 1.1*t + streak*.235*t)
                y += .075 * math.sin(19*t + side + streak)
                spread = math.sin(math.pi*t) ** .7 * (.1 + .1*math.cos(31*t+streak) ** 2)
                if streak == 0:
                    spread *= 1.78
                rings.append([(x, y + max(.008, spread)*math.cos(a), .012 + .045*math.sin(a)*math.sin(math.pi*t))
                              for a in (k*math.tau/10 for k in range(10))])
            m.loft(name, rings)
        for i in range(21):
            t = i / 22
            x = 3.5 - 11.25*t
            y = side * (width * (.59 + .48 * math.sin(t*2.22)) + 1.05*t + .12*math.sin(i*2.3))
            sphere(m, "marine-froth" if i % 3 else "marine-surf", (x, y, .028),
                   (.12+.14*math.sin(i*2.49)**2, .067+.065*math.cos(i*1.24)**2, .038), IDENTITY)


def marine_hull(m: Model, tier: int) -> None:
    outline = marine_outline(tier)
    hull = ("marine-blue", "marine-red", "marine-green")[tier]

    def rings(layers):
        return [[(x * length, y * beam, z + sheer * max(0, x / 6.7) ** 3) for x, y in outline]
                for length, beam, z, sheer in layers]

    m.loft("marine-keel", rings(((.82, .42, -.08, .19), (.89, .73, .10, .17), (.938, .865, .30, .15))))
    m.loft("marine-ivory", rings(((.938, .865, .30, .15), (.949, .899, .39, .19))))
    m.loft(hull, rings(((.949, .899, .39, .19), (.975, .963, .68, .28),
                       (.995, 1, 1.03, .36), (1.006, 1.007, 1.29, .41))))
    m.loft("marine-ivory", rings(((1.006, 1.007, 1.25, .41), (1.012, 1.019, 1.34, .43),
                                 (1.006, 1.002, 1.44, .39))))
    m.loft("marine-teak", rings(((.964, .949, 1.43, .39), (.964, .949, 1.48, .39))), smooth=False)
    # The deck seams follow the sheer and end inside the gunwale.
    for i in range(-8, 9):
        y = i * .238
        crossings = [a + (c - a) * (y - b) / (d - b)
                     for (a, b), (c, d) in zip(outline[-1:] + outline[:-1], outline, strict=True)
                     if min(b, d) <= y < max(b, d)]
        if not crossings:
            continue
        back, front = min(crossings)*.948 + .09, max(crossings)*.948 - .09
        for j in range(8):
            a, b = (back + (front - back) * k / 8 for k in (j, j + 1))
            m.beam("marine-caulk", (a, y, 1.482 + .39 * max(0, a / 6.5) ** 3),
                   (b, y, 1.482 + .39 * max(0, b / 6.5) ** 3), .024)

    rim = [(x * .97, y * .96, 1.47 + .39 * max(0, x / 6.7) ** 3) for x, y in outline[::4]]
    for i, (x, y, z) in enumerate(rim):
        a, b, c = rim[i-1]
        rail_height = .67 if tier == 0 else .50
        if i % 2 == 0:
            m.frustum("marine-steel", (x, y), z, z + .12, .082, .066, 12)
            m.frustum("marine-steel", (x, y), z + .08, z + rail_height, .040, .039, 12)
        for height, width in ((rail_height * .48, .036), (rail_height, .065)):
            m.beam("marine-steel", (a, b, c + height), (x, y, z + height), width)

    for side in (-1, 1):
        for x in (-4.59, 4.4):
            y = side * (1.24 if x < 0 else 1.02)
            m.box("marine-steel", (x-.18, y-.09, 1.55), (x+.18, y+.09, 1.63))
            for offset in (-.12, .12):
                m.frustum("marine-steel", (x+offset, y), 1.58, 1.79, .061, .051, 12)
            m.beam("marine-steel", (x-.24, y, 1.77), (x+.24, y, 1.77), .105)
        for x in (-3.69, -2.38, -1.06, .27, 1.52):
            a, b = next(((a, b), (c, d)) for (a, b), (c, d) in zip(outline, outline[1:])
                        if a <= x < c and b < 0 and d <= 0)
            y = side * abs(a[1] + (x-a[0]) / (b[0]-a[0]) * (b[1]-a[1])) * .981
            rim_radius = .153 if tier == 2 else .191
            socket_frame = Matrix.Translation((x, y, .905)) @ Matrix.Rotation(-side * math.pi / 2, 4, "X")
            m.frustum("marine-steel", (0, 0), -.07, .048, rim_radius, rim_radius * .96, m=socket_frame)
            m.frustum("pane", (0, 0), .045, .059, rim_radius*.72, rim_radius*.72, m=socket_frame)

    m.box("marine-keel", (4.56, -.30, 1.5), (5.30, .30, 1.74))
    m.frustum("marine-steel", (4.91, 0), 1.7, 1.85, .234, .189)
    m.beam("marine-steel", (4.95, 0, 1.77), (6.19, 0, 1.82), .13)


def marine_cabin(m: Model, paint: str, back: float, front: float, half: float,
                 base: float, roof: float, windows: int) -> None:
    rear, nose, upper = back + .32, front - .55, half - .22
    m.loft("marine-glass", [[(a, -w, h), (b, -w, h), (b, w, h), (a, w, h)]
                            for a, b, w, h in ((back, front, half, base), (rear, nose, upper, roof))], smooth=False)
    m.taper(paint, (rear-.25, -upper-.24, roof-.07), (nose+.24, upper+.24, roof+.23), (.97, .88))
    for side in (-1, 1):
        for i in range(windows + 1):
            t = i / windows
            m.beam(paint, (back+t*(front-back), side*(half+.01), base),
                   (rear+t*(nose-rear), side*(upper+.01), roof), .12)
        m.beam("marine-steel", (back, side*half, base), (front, side*half, base), .107)
    for lower, upper_x, side in ((front, nose, 1), (back, rear, -1)):
        for t in (-.34, .34):
            m.beam(paint, (lower+side*.028, t*half, base),
                   (upper_x+side*.028, t*upper, roof), .117)


def marine_sail(m: Model, tack: tuple[float, float, float], peak: tuple[float, float, float],
                clew: tuple[float, float, float], colors: tuple[str, ...], draft: float) -> None:
    def point(t: float, u: float) -> tuple[float, float, float]:
        x, y, z = (a + (b-a)*t + (c-a)*(1-t)*u for a, b, c in zip(tack, peak, clew, strict=True))
        sag = math.sin(math.pi*u) * (1-t)
        return x, y - draft*sag*(1+.08*math.cos(math.tau*t*4)), z + .12*sag

    for i, color in enumerate(colors):
        rings = [[point(min(.998, (i+j/8)/len(colors)), k/32) for k in range(33)] for j in range(9)]
        faces = [(a, a+1, a+34, a+33) for j in range(8) for a in range(j*33, j*33+32)]
        m.solid(color, sum(rings, []), faces, smooth=True)
        for a, b in zip(rings[0], rings[0][1:]):
            m.beam("marine-thread", a, b, .031)
    for path in ([point(t/28, 1) for t in range(29)], [point(t/28, 0) for t in range(29)]):
        for a, b in zip(path, path[1:]):
            m.beam("marine-thread", a, b, .041)


def vessel(m: Model, tier: int) -> None:
    for name, color, rough, metal in (
        ("marine-blue", "#0f4773", .27, .19), ("marine-red", "#c85424", .28, .15),
        ("marine-green", "#008a8c", .26, .14), ("marine-keel", "#8b3032", .43, .12),
        ("marine-ivory", "#faf3d8", .31, .17), ("marine-teak", "#bb8654", .58, 0),
        ("marine-caulk", "#654538", .68, 0), ("marine-steel", "#c6d4d7", .23, .72),
        ("marine-glass", "#123c55", .18, .31), ("marine-thread", "#ded6b5", .56, 0),
    ):
        material(name, color, rough=rough, metal=metal, grain=4.4, vary=.085)
    material("marine-cloth", "#f9eccd", rough=.78, grain=17, vary=.08, bands=.14)
    marine_wake(m, (2.29, 2.11, 1.88)[tier])
    marine_hull(m, tier)
    if tier == 2:
        m.taper("marine-ivory", (-3.67, -1.36, 1.49), (1.74, 1.36, 2.16), (.84, .78))
        m.box("marine-glass", (-3.22, -.86, 2.15), (-1.64, .86, 2.29))
        m.box("marine-teak", (-4.91, -.74, 1.54), (-3.64, .74, 1.78))
        for side in (-1, 1):
            m.box("marine-teak", (-4.76, side*.92-.19, 1.62), (-2.94, side*.92+.19, 1.85))
            m.frustum("marine-steel", (-2.87, side*1.38), 1.48, 1.86, .128, .176)
            m.beam("marine-thread", (.54, 0, 8.78), (.38, side*1.67, 1.59), .045)
            m.beam("marine-thread", (-5.11, 1.39, 2.62), (-3.27, side*1.39, 1.85), .047)
        limb(m, "marine-steel", (1.18, 0, 1.5), (.49, 0, 10.45), .136, .074)
        limb(m, "marine-steel", (1.12, 0, 2.46), (-5.34, 1.38, 2.65), .077, .051)
        m.beam("marine-thread", (.49, 0, 10.42), (-5.17, 0, 1.93), .038)
        marine_sail(m, (1.08, 0, 2.51), (.50, 0, 10.39), (-5.11, 1.39, 2.69),
                    ("coral", "sun", "marine-cloth", "marine-cloth", "marine-cloth", "lagoon"), .96)
        marine_sail(m, (5.93, 0, 2.06), (.54, 0, 9.88), (1.83, -1.23, 2.56),
                    ("lagoon", "marine-cloth", "marine-cloth", "marine-cloth"), .62)
        return

    ferry = tier == 0
    paint = "marine-ivory" if ferry else "marine-green"
    m.taper("marine-ivory", (-3.91, -1.7, 1.47), (3.21, 1.7, 2.19), (.94, .95))
    marine_cabin(m, paint, -3.77, 3.06, 1.62, 2.17, 3.40 if ferry else 3.29, 6)
    for side in (-1, 1):
        for x in (-2.72, 1.85):
            ring = Matrix.Translation((x, side*1.74, 2.26)) @ Matrix.Rotation(math.pi / 2, 4, "X")
            for i in range(36):
                angle = math.tau*i/36
                turn = ring @ Matrix.Rotation(angle, 4, "Z")
                m.box("marine-ivory" if i % 9 < 3 else "coral", (.272, -.041, -.064), (.414, .041, .064), turn)
        for x in (-4.35, 2.77):
            sphere(m, "rubber", (x, side*(1.92 if ferry else 1.82), 1.30), (.18, .12, .33), IDENTITY)
        m.box(paint, (.65, side*1.45-.13, 3.40), (.99, side*1.45+.13, 3.59))
        sphere(m, "stop" if side == 1 else "lagoon", (.84, side*1.47, 3.61), (.105, .12, .108), IDENTITY)
    if ferry:
        marine_cabin(m, "marine-ivory", -.59, 2.03, 1.11, 3.67, 4.49, 3)
        for lo, hi, name, radius in ((3.61, 4.18, "marine-blue", .71), (4.18, 5.05, "coral", .68),
                                      (5.05, 5.14, "graphite", .73), (5.14, 5.15, "rubber", .59)):
            m.frustum(name, (-2.12, 0), lo, hi, radius, radius - .025, 48)
        # Sweep the rolled rim around the open, recessed funnel.
        radii = ((.715, 5.10), (.742, 5.22), (.698, 5.29), (.579, 5.26), (.555, 5.14))
        points = [(-2.12+r*math.cos(i*math.tau/48), r*math.sin(i*math.tau/48), h)
                  for r, h in radii for i in range(48)]
        faces = [(j*48+i, j*48+(i+1)%48, (j+1)*48+(i+1)%48, (j+1)*48+i)
                 for j in range(len(radii)-1) for i in range(48)]
        m.solid("graphite", points, faces, smooth=True)
        m.frustum("marine-steel", (1.33, 0), 4.72, 5.02, .083, .078, 16)
        m.box("marine-ivory", (1.24, -.49, 5.0), (1.42, .49, 5.11))
        for side in (-1, 1):
            m.beam("marine-steel", (-3.32, side*1.31, 4.16), (-.78, side*1.31, 4.16), .056)
            for x in (-3.31, -2.43, -1.54, -.79):
                m.frustum("marine-steel", (x, side*1.31), 3.58, 4.16, .039, .034, 12)
            m.frustum("marine-steel", (.84, side*.66), 4.73, 5.08, .075, .047, 16)
            sphere(m, "lamp", (.84, side*.66, 5.1), (.11, .11, .14), IDENTITY)
    else:
        for x in (-2.41, -1.32, -.23):
            m.taper("marine-steel", (x, -.83, 3.52), (x+.89, .83, 3.66), (.95, .96))
            m.box("marine-glass", (x+.1, -.71, 3.65), (x+.79, .71, 3.69))
        m.frustum("marine-ivory", (1.2, 0), 3.5, 4.88, .122, .076)
        m.box("marine-steel", (1.07, -.99, 4.55), (1.33, .99, 4.71))
        sphere(m, "marine-ivory", (1.20, 0, 4.89), (.29, .32, .16), IDENTITY)
        m.beam("marine-steel", (1.2, 0, 4.89), (.96, 0, 5.42), .043)


def limb(m, paint, start, end, r0, r1):
    axis = Vector(end) - Vector(start)
    transform = Matrix.Translation(start) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.frustum(paint, (0, 0), 0, axis.length, r0, r1, 24, transform)
    sphere(m, paint, end, (r1, r1, r1), IDENTITY)


def windsurf(m: Model, tier: int) -> None:
    color, stripe = ("azure", "lagoon") if tier else ("coral", "sun")
    material("sail-window", "#acc5c3", rough=0.34, metal=0.1, vary=0.09, grain=7)
    material("board-pad", "#414956", rough=0.83, grain=19, vary=0.17)
    material("wetsuit", "#1e344a" if tier else "#202a44", rough=0.7, grain=12, vary=0.13)
    marine_wake(m, 0.65)
    angles = [k * math.tau / 48 for k in range(48)]
    stations = (
        (-5.83, 0.04, 0.132, 0.07),
        (-5.51, 0.50, 0.16, 0.16),
        (-4.78, 0.82, 0.17, 0.23),
        (-3.12, 1.12, 0.16, 0.235),
        (-1.42, 1.20, 0.161, 0.222),
        (1.32, 1.12, 0.168, 0.199),
        (3.34, 0.87, 0.23, 0.169),
        (4.72, 0.52, 0.32, 0.134),
        (5.61, 0.21, 0.42, 0.098),
        (5.84, 0.06, 0.49, 0.066),
    )
    rings = [[(x, w * math.cos(a), z + h * math.sin(a)) for a in angles] for x, w, z, h in stations]
    m.loft("pearl", rings)
    for name, indices in ((color, (2, 13)), (stripe, (13, 17)), (color, (17, 22))):
        a, b = indices
        surface = [[(x, y * 1.017, z + 0.015) for x, y, z in ring[a : b + 1]] for ring in rings]
        n = b - a + 1
        m.solid(
            name,
            sum(surface, []),
            [
                (j * n + k, j * n + k + 1, (j + 1) * n + k + 1, (j + 1) * n + k)
                for j in range(len(rings) - 1)
                for k in range(n - 1)
            ],
            smooth=True,
        )
    for x in (-2.88, -0.95, 0.53):
        m.taper("board-pad", (x - 0.47, -0.62, 0.27), (x + 0.48, 0.66, 0.41), (0.94, 0.9))
        for y in (-0.47, -0.23, 0.02, 0.27, 0.49):
            m.beam(stripe, (x - 0.40, y, 0.407), (x + 0.42, y, 0.407), 0.056)
    for x in (-2.37, -0.03):
        for a, b in (
            ((x - 0.25, 0.29, 0.4), (x - 0.155, 0.49, 0.61)),
            ((x - 0.155, 0.49, 0.61), (x + 0.187, 0.52, 0.61)),
            ((x + 0.187, 0.52, 0.61), (x + 0.28, 0.33, 0.4)),
        ):
            limb(m, "body-trim", a, b, 0.119, 0.103)

    tack, peak, clew = (1.48, 0, 0.38), (0.24, -0.32, 10.04), (-4.48, -1.05, 1.47)
    colors = (color, stripe, "sail-window", "sail-window", "canvas", stripe, color)
    marine_sail(m, tack, peak, clew, colors, 0.67 if tier else 0.83)
    limb(m, "machined", tack, peak, 0.102, 0.055)
    m.frustum("chrome", (1.49, 0), 0.31, 0.56, 0.267, 0.193)
    m.frustum("body-trim", (1.48, 0), 0.45, 0.73, 0.178, 0.118)
    for y in (-0.48, 0.34):
        p0, p1, p2 = (1.05, -0.13, 4.01), (-0.32, y, 4.03), (-2.86, -0.22, 4.07)
        limb(m, "body-trim", p0, p1, 0.106, 0.092)
        limb(m, "body-trim", p1, p2, 0.092, 0.079)
    m.beam("marine-line", (1.34, 0, 0.62), (1.04, -0.08, 4.01), 0.039)

    for side in (-1, 1):
        foot = (-0.71 + side * 1.03, 0.52, 0.53)
        knee = (-0.96 + side * 0.66, 1.07 + (0.08 if tier else 0), 1.70)
        hip = (-1.64 + side * 0.35, 1.79, 2.62)
        shoulder = (-1.44 + side * 0.46, 1.98, 4.12)
        elbow = (-1.39 + side * 0.67, 1.08, 4.01 + 0.12 * side)
        hand = (-0.87 + side * 0.81, 0.08, 3.99)
        limb(m, "wetsuit", foot, knee, 0.215, 0.272)
        limb(m, "wetsuit", knee, hip, 0.265, 0.368)
        sphere(m, "body-trim", foot, (0.38, 0.265, 0.179), IDENTITY)
        limb(m, color, shoulder, elbow, 0.253, 0.224)
        limb(m, "face", elbow, hand, 0.197, 0.152)
        sphere(m, "body-trim", hand, (0.20, 0.177, 0.202), IDENTITY)
    sphere(m, "wetsuit", (-1.55, 1.9, 3.12), (0.828, 0.466, 1.038), IDENTITY)
    sphere(m, stripe, (-1.49, 1.92, 3.79), (0.86, 0.56, 0.76), IDENTITY)
    for x in (-1.85, -1.54, -1.23):
        m.beam(color, (x, 2.408, 3.26), (x + 0.18, 2.466, 4.04), 0.081)
    m.beam("body-trim", (-2.11, 2.28, 3.42), (-0.85, 2.33, 3.42), 0.094)
    sphere(m, "face", (-1.37, 1.83, 5.11), (0.52, 0.56, 0.68), IDENTITY)
    sphere(m, "face", (-0.89, 1.83, 5.08), (0.194, 0.177, 0.147), IDENTITY)
    sphere(m, color, (-1.49, 1.88, 5.49), (0.64, 0.63, 0.515), IDENTITY)
    sphere(m, "pane", (-1.03, 1.85, 5.3), (0.31, 0.558, 0.18), IDENTITY)
    m.beam("body-trim", (-1.66, 2.33, 5.39), (-1.31, 2.14, 4.66), 0.068)


def fin(m, paint, points, thickness):
    m.prism(paint, points, -thickness, thickness, Matrix.Rotation(math.pi / 2, 4, "X"))


def wing(m: Model, paint: str, span: float, tip: float, side: int) -> None:
    sections = []
    seam = []
    for t in (0, 0.17, 0.42, 0.68, 0.83, 0.88, 0.94, 1):
        leading = 2.17 * (1 - t) + (tip + 0.76) * t
        trailing = -2.11 * (1 - t) + (tip - 0.73) * t
        y = side * (0.51 + (span - 0.51) * t)
        ring = []
        for j in range(48):
            a = math.tau * j / 48
            u = (1 - math.cos(a)) / 2
            thickness = (0.175 - 0.101 * t) * (1.32 - 0.8 * u) * math.sin(a)
            ring.append(
                (leading + (trailing - leading) * u, y, -0.28 + 0.22 * t + 0.085 * math.sin(math.pi * u) + thickness)
            )
        seam.append(ring[20])
        sections.append(ring[::-side])
    m.loft("airframe", sections[:5])
    m.loft("wing-band", sections[4:6])
    m.loft(paint, sections[5:])
    for a, b in zip(seam[1:5], seam[2:6], strict=True):
        m.beam("panel", a, b, 0.052)
    for i in (2, 3, 5, 6):
        ring = sections[i][::-side]
        m.beam("panel", ring[20], ring[24], 0.045)
    for i in (1, 2, 3):
        left, right = (sections[j][::-side] for j in (i, i + 1))
        flap = [left[20], right[20], right[24], left[24]]
        m.solid("wing-band", [(x, y, z + 0.029) for x, y, z in flap], [(0, 1, 2, 3)])
        for u in (0, 0.5):
            a, b = (Vector(left[j]).lerp(Vector(right[j]), u) for j in (22, 23))
            m.beam("machined", a + Vector((0, 0, 0.035)), b + Vector((0, 0, 0.035)), 0.077)



def engine(m: Model, paint: str, span: float, side: int) -> None:
    hub = Matrix.Translation((0.48, span * side * 0.49, -0.8)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    profile = ((-1.71, 0.37), (-1.57, 0.53), (-1.23, 0.65), (-0.72, 0.76), (0.05, 0.83), (1.21, 0.86), (1.52, 0.84))
    angles = [math.tau * i / 64 for i in range(64)]
    m.loft(paint, [[(r * math.cos(a), r * math.sin(a), h) for a in angles] for h, r in profile], hub)
    points = ((1.5, 0.84), (1.65, 0.85), (1.77, 0.82), (1.82, 0.76), (1.78, 0.69), (1.65, 0.68), (1.49, 0.7))
    vertices = [(r * math.cos(a), r * math.sin(a), h) for h, r in points for a in angles]
    faces = [
        (r * 64 + i, r * 64 + (i + 1) % 64, ((r + 1) % 7) * 64 + (i + 1) % 64, ((r + 1) % 7) * 64 + i)
        for r in range(7)
        for i in range(64)
    ]
    m.solid("chrome", vertices, faces, hub, smooth=True, part="intake-rim")
    m.frustum("rubber", (0, 0), 1.52, 1.55, 0.695, 0.695, 32, hub)
    m.frustum("chrome", (0, 0), 1.55, 1.96, 0.24, 0.05, 24, hub)
    for i in range(21):
        turn = hub @ Matrix.Rotation(i * math.tau / 21, 4, "Z")
        m.solid(
            "fan",
            [
                (0.19, -0.035, 1.6),
                (0.33, 0.02, 1.68),
                (0.54, 0.102, 1.67),
                (0.66, 0.17, 1.61),
                (0.61, 0.24, 1.56),
                (0.43, 0.151, 1.57),
                (0.21, 0.046, 1.57),
            ],
            [(0, 1, 6), (1, 2, 5, 6), (2, 3, 4, 5)],
            turn,
        )
    m.taper(
        "airframe", (-0.93, span * side * 0.49 - 0.19, -0.76), (1.34, span * side * 0.49 + 0.19, -0.14), (0.72, 0.84)
    )
    m.frustum("machined", (0, 0), -1.98, -1.66, 0.286, 0.393, 32, hub)
    m.frustum("rubber", (0, 0), -2, -1.97, 0.228, 0.228, 32, hub)
    for i in range(12):
        turn = hub @ Matrix.Rotation(i * math.tau / 12, 4, "Z")
        m.box("panel", (0.335, -0.029, -1.75), (0.379, 0.029, -1.56), turn)
    for x, r in ((-0.76, 0.766), (0.11, 0.835), (1.21, 0.862)):
        m.frustum("machined", (0, 0), x, x + 0.045, r, r, 48, hub)
    for direction in (-1, 1):
        m.beam(
            "panel",
            (-0.66, (span * 0.49 + 0.76 * direction) * side, -0.80),
            (1.49, (span * 0.49 + 0.844 * direction) * side, -0.8),
            0.041,
        )


def aircraft(m, tier):
    paint, span, length, sweep = (
        ("coral", 6.35, 6.2, 0.29),
        ("lagoon", 7.69, 7.26, 1.44),
        ("azure", 8.64, 8.49, 3.19),
    )[tier]
    radius = 0.94 + 0.15 * tier
    rings = [
        (-1, 0.04, 0.56),
        (-0.93, 0.24, 0.42),
        (-0.74, 0.57, 0.2),
        (-0.53, 0.89, 0.06),
        (-0.39, 1, 0),
        (0.58, 1, 0),
        (0.73, 0.97, -0.03),
        (0.83, 0.9, -0.13),
        (0.91, 0.7, -0.22),
        (0.96, 0.51, -0.26),
        (0.99, 0.28, -0.26),
        (1, 0.04, -0.26),
    ]
    angles = [math.tau * i / 96 for i in range(96)]
    m.loft(
        "airframe",
        [[(u * length, w * radius * math.cos(a), z + w * radius * math.sin(a)) for a in angles] for u, w, z in rings],
    )
    sphere(m, "cockpit", (length * 0.747, 0, 0.44), (0.133 * length, radius * 1.01, radius * 0.68), IDENTITY)
    m.beam("airframe", (length * 0.895, 0, 0.27), (length * 0.79, 0, radius + 0.16), 0.106)
    for side in (-1, 1):
        m.beam(
            "machined",
            (length * 0.851, side * radius * 0.64, radius * 0.55),
            (length * 0.795, side * radius * 0.69, radius * 0.765),
            0.055,
        )
    sphere(m, "stop", (length * -0.05, 0, radius + 0.028), (0.137, 0.13, 0.091), IDENTITY)
    sphere(m, "stop", (length * 0.31, 0, -radius - 0.028), (0.137, 0.13, 0.091), IDENTITY)
    tail = -length
    fin(m, paint, [(tail + 0.26, 0.4), (tail + 3.83, 0.35), (tail + 1.11, 3.31), (tail + 0.09, 3.31)], 0.15)
    fin(m, "sun", [(tail + 0.08, 2.52), (tail + 1.87, 2.52), (tail + 1.42, 3.03), (tail + 0.08, 3.03)], 0.16)
    for s in (-1, 1):
        for i in range(6 + 3 * tier):
            x = length * (-0.39 + i / (6 + 3 * tier))
            sphere(m, "panel", (x, s * radius * 0.929, 0.31), (0.197, 0.129, 0.218), IDENTITY, part="window-seals")
            sphere(m, "cockpit", (x, s * radius * 0.951, 0.31), (0.151, 0.122, 0.166), IDENTITY, part="side-windows")
        for x in (length * -0.43, length * 0.59):
            y = s * radius * 0.954
            for a, b in (
                ((x - 0.21, y, 0.11), (x - 0.21, y, 0.55)),
                ((x + 0.21, y, 0.11), (x + 0.21, y, 0.55)),
                ((x - 0.21, y, 0.55), (x + 0.21, y, 0.55)),
            ):
                m.beam("panel", a, b, 0.039)
        m.beam(paint, (tail * 0.45, s * radius, -0.11), (length * 0.63, s * radius, -0.11), 0.18)
        m.beam("machined", (tail * 0.49, s * radius * 0.885, -0.44), (length * 0.58, s * radius * 0.885, -0.44), 0.062)
        hatch = length * 0.49
        for a, b in (
            ((hatch, -0.67), (hatch + 0.61, -0.67)),
            ((hatch, -0.67), (hatch, -0.38)),
            ((hatch + 0.61, -0.67), (hatch + 0.61, -0.38)),
        ):
            m.beam("panel", (a[0], s * radius * 0.855, a[1]), (b[0], s * radius * 0.855, b[1]), 0.040)
        m.beam("panel", (tail + 0.29, s * 3.20, 0.61), (tail + 0.73, s * 0.85, 0.62), 0.052)
        m.beam(paint, (tail * 0.45, s * radius, -0.11), (tail * 0.88, s * 0.39, 0.56), 0.18)
        m.prism(
            paint,
            [(tail + 0.34, 0), (tail + 3.36, 0), (tail + 1.37, 3.34 * s), (tail + 0.19, 3.34 * s)][::s],
            0.34,
            0.61,
        )
        tip = 0.16 - sweep
        wing(m, paint, span, tip, s)
        if tier == 2:
            m.beam(paint, (tip, s * span, -0.23), (tip - 0.46, s * (span + 0.31), 0.82), 0.25, depth=0.69)
        sphere(m, "stop" if s > 0 else "lamp", (tip + 0.64, s * span, -0.08), (0.16, 0.18, 0.16), IDENTITY)
        if tier:
            engine(m, paint, span, s)
    if not tier:
        hub = Matrix.Translation((length, 0, -0.16)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        m.frustum(paint, (0, 0), -0.35, 0.46, 0.68, 0.09, 48, hub)
        for i in range(3):
            turn = hub @ Matrix.Rotation(i * math.tau / 3, 4, "Z")
            m.prism("graphite", [(0.2, -0.14), (1.83, -0.19), (1.9, 0.08), (0.61, 0.19), (0.2, 0.135)], 0.08, 0.2, turn)
            m.prism(
                "sun", [(1.78, -0.188), (2.02, -0.19), (2.11, -0.108), (2.05, 0.046), (1.86, 0.089)], 0.08, 0.2, turn
            )
            m.beam("machined", (0.59, -0.115, 0.202), (1.69, -0.154, 0.202), 0.076, turn)
        for s in (-1, 1):
            nose = length * 0.922
            m.box("panel", (nose - 0.43, s * 0.66 - 0.064, -0.217), (nose + 0.1, s * 0.66 + 0.064, 0.092))
            for i in range(3):
                m.box(
                    "machined",
                    (nose - 0.39 + i * 0.17, s * 0.713 - 0.025, -0.17),
                    (nose - 0.34 + i * 0.17, s * 0.713 + 0.025, 0.048),
                )
            cyl = Matrix.Translation((nose - 0.53, s * 0.73, -0.52)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")
            m.frustum("machined", (0, 0), 0, 0.46, 0.077, 0.087, 16, cyl)


def helicopter(m: Model, phase: int) -> None:
    angles = [math.tau * i / 64 for i in range(64)]
    profile = (
        (-3.0, 0.54, 2.81, 0.59),
        (-2.49, 1.24, 2.84, 1.15),
        (-1.57, 1.85, 2.85, 1.68),
        (-0.63, 2.11, 2.87, 1.88),
        (1.15, 2.23, 2.87, 2.03),
        (2.87, 2.16, 2.88, 1.97),
        (4.39, 1.79, 2.91, 1.62),
        (5.37, 1.15, 3.03, 1.08),
        (5.78, 0.57, 3.14, 0.63),
        (5.93, 0.14, 3.17, 0.27),
    )
    sections = [[(x, y * math.cos(a), z + h * math.sin(a)) for a in angles] for x, y, z, h in profile]
    m.loft("sun", sections[:6])
    m.loft("pane", sections[5:])
    lower = []
    for ring in sections[5:]:
        lower.append([*ring[34:62], (ring[61][0], 0, ring[61][2] - 0.056), (ring[35][0], 0, ring[35][2] - 0.056)])
    m.loft("sun", lower)
    m.taper("coral", (-2.16, -1.17, 4.41), (2.23, 1.17, 5.16), (0.79, 0.74))
    m.taper("body-trim", (-1.55, -0.76, 5.15), (1.77, 0.76, 5.43), (0.72, 0.77))

    for side in (-1, 1):
        y = side * 2.17
        for x, w in ((-1.47, 0.50), (0.41, 1.05), (2.14, 0.42)):
            sphere(m, "body-trim", (x, y * 0.913, 3.56), (w + 0.10, 0.23, 0.71), IDENTITY)
            sphere(m, "pane", (x, y * 0.954, 3.56), (w, 0.226, 0.60), IDENTITY)
        for x in (-0.83, 1.79):
            m.beam("body-trim", (x, y, 1.84), (x, y * 0.983, 3.12), 0.079)
            m.beam("chrome", (x - 0.41, y * 1.031, 2.91), (x - 0.056, y * 1.031, 2.91), 0.117)
        m.beam("coral", (-1.72, y * 0.791, 2.14), (-0.47, y * 0.962, 2.14), 0.169)
        m.beam("coral", (-0.47, y * 0.962, 2.14), (2.99, y * 0.945, 2.18), 0.169)
        for r in (5, 6, 7, 8):
            m.beam("sun", sections[r][48 + side * 2], sections[r + 1][48 + side * 2], 0.105)
            m.beam("sun", sections[r][side * 3 % 64], sections[r + 1][side * 3 % 64], 0.091)
        for x in (-1.15, -0.88, -0.61, -0.34, -0.07, 0.2):
            m.beam("graphite", (x, side * 1.196, 4.64), (x + 0.24, side * 1.027, 5.109), 0.112)
        pipe = Matrix.Translation((-1.44, side * 0.75, 5.22)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")
        m.frustum("machined", (0, 0), 0.0, 0.72, 0.28, 0.246, 28, pipe)
        m.frustum("rubber", (0, 0), 0.697, 0.735, 0.187, 0.185, 24, pipe)
        for a, b in (
            ((-2.13, 2.04 * side, 0.23), (4.23, 2.04 * side, 0.23)),
            ((4.23, 2.04 * side, 0.23), (4.74, 2.04 * side, 0.61)),
        ):
            limb(m, "machined", a, b, 0.125, 0.11)
        for x in (-0.93, 3.45):
            limb(m, "body-trim", (x, side * 1.10, 1.69), (x, side * 2.04, 0.25), 0.143, 0.141)
            m.box("graphite", (x - 0.24, side * 2.04 - 0.134, 0.105), (x + 0.24, side * 2.04 + 0.134, 0.312))
        sphere(m, "stop" if side == 1 else "lagoon", (0.39, y, 2.1), (0.148, 0.15, 0.13), IDENTITY)

    tail = Matrix.Translation((-8.11, 0, 3.69)) @ Matrix.Rotation(math.pi * 0.54, 4, "Y")
    m.frustum("coral", (0, 0), 0, 7, 0.31, 1.07, 48, tail)
    for h, r in ((0.81, 0.403), (2.30, 0.562), (4.63, 0.819)):
        m.frustum("sun", (0, 0), h, h + 0.092, r, r + 0.01, 40, tail)
    fin(m, "sun", [(-8.29, 3.42), (-6.21, 3.44), (-7.66, 5.91), (-8.42, 5.91)], 0.16)
    fin(m, "pearl", [(-8.32, 4.95), (-7.11, 4.95), (-7.24, 5.23), (-8.35, 5.23)], 0.171)
    m.prism(
        "coral", [(-7.5, -1.98), (-6.36, -2.03), (-6.13, -1.44), (-6.2, 1.44), (-6.42, 2.03), (-7.5, 1.98)], 3.59, 3.79
    )
    for j in range(4):
        pivot = Matrix.Translation((-7.91, 0.46, 4.32)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        rot = Matrix.Rotation(j * math.pi / 2 + phase * math.pi / 4, 4, "Z")
        m.prism("body-trim", [(0, -0.17), (1.21, -0.12), (1.43, 0.065), (1.31, 0.24), (0, 0.12)], 0, 0.136, pivot @ rot)
        m.box("pearl", (1.09, -0.12, 0.13), (1.18, 0.16, 0.171), pivot @ rot)
        rotor = Matrix.Translation((0.58, 0, 0)) @ rot
        m.prism(
            "machined",
            [(0, -0.2), (0.63, -0.25), (1.39, -0.34), (1.65, 0.2), (0.57, 0.26), (0, 0.15)],
            5.87,
            6.15,
            rotor,
        )
        m.prism(
            "graphite",
            [(1.31, -0.42), (5.42, -0.39), (7.65, -0.26), (7.87, -0.08), (7.72, 0.31), (6.99, 0.48), (1.31, 0.41)],
            5.92,
            6.085,
            rotor,
        )
        m.prism("sun", [(7.35, -0.281), (7.65, -0.26), (7.87, -0.08), (7.73, 0.31), (7.34, 0.39)], 5.913, 6.093, rotor)
        m.beam("machined", (1.63, -0.411, 6.086), (7.30, -0.29, 6.086), 0.064, rotor)
        for x in (0.44, 0.81, 1.16):
            m.frustum("chrome", (x, 0), 6.12, 6.23, 0.084, 0.062, 12, rotor)
        m.beam("chrome", (0.32, 0.21, 5.43), (1.07, 0.38, 5.92), 0.079, rotor)
    m.frustum("chrome", (0.58, 0), 5.28, 6.27, 0.36, 0.254, 40)
    sphere(m, "stop", (-7.91, 0, 5.93), (0.14, 0.14, 0.16), IDENTITY)
    sphere(m, "headlight", (4.61, 0, 1.81), (0.25, 0.263, 0.166), IDENTITY)

def crawler(m, phase):
    # The cursor faces right throughout. The shoes advance one pitch per cycle.
    for s in (-1, 1):
        y = 2.35 * s
        for i in range(5):
            wheel(m, -5.2 + i * 2.04, y, 1.39, 1.03, phase * s / 96)
        m.box("rubber", (-5.21, y - 0.29, 0.21), (3, y + 0.29, 2.46))
        m.box("sun", (-5.67, y - 0.69, 2.51), (3.56, y + 0.69, 2.93))
        for i in range(40):
            dist = (i + phase / 8) * (8.16 + math.pi * 1.22) / 20
            sign = 1 if i < 20 else -1
            dist %= 8.16 + math.pi * 1.22
            angle = max(0, (dist - 8.16) / 1.22)
            x = -1.12 + sign * (min(dist, 8.16) - 4.08 + 1.22 * math.sin(angle))
            shoe = Matrix.Translation((x, y, 1.39 + sign * 1.22 * math.cos(angle)))
            shoe @= Matrix.Rotation(angle + (math.pi if sign < 0 else 0), 4, "Y")
            m.taper("body-trim", (-0.291, -0.63, -0.106), (0.291, 0.63, 0.09), (0.94, 0.94), shoe)
            m.taper("machined", (-0.096, -0.604, 0.071), (0.096, 0.604, 0.151), (0.79, 0.96), shoe)
            for side in (-1, 1):
                m.frustum("slate", (0.162, side * 0.459), 0.082, 0.159, 0.051, 0.048, 8, shoe)
                hinge = shoe @ Matrix.Translation((-0.23, side * 0.562, -0.037)) @ Matrix.Rotation(math.pi / 2, 4, "X")
                m.frustum("machined", (0, 0), -0.097, 0.097, 0.068, 0.065, 10, hinge)
        m.beam("sun", (1.76, 3.09 * s, 1.39), (6.72, 3.09 * s, 0.86), 0.42)
        limb(m, "body-trim", (1.06, 1.63 * s, 4.08), (4.26, 2.49 * s, 3.01), 0.245, 0.219)
        limb(m, "machined", (4.21, 2.48 * s, 3.02), (6.45, 3.06 * s, 2.29), 0.159, 0.141)
        for x, height in ((1.11, 4.05), (4.3, 2.99)):
            pin_y = math.copysign(1.65 + (x - 1.11) * 0.26, s)
            m.frustum("chrome", (x, pin_y), height - 0.18, height + 0.17, 0.30, 0.267, 16)
        for i in range(7):
            x = 0.7 + i * 0.47
            m.box("body-trim", (x, y * 0.791 - 0.06, 3.84), (x + 0.19, y * 0.791 + 0.06, 4.027))
        m.beam("body-trim", (-5.92, s * 2.014, 2.43), (3.54, s * 2.014, 2.43), 0.093)
        for x in (-5.76, 3.39):
            m.beam("machined", (x, s * 2.025, 2.64), (x, s * 2.025, 3.53), 0.083)
        m.beam("body-trim", (-3.44, s * 1.83, 3.27), (-3.44, s * 2.71, 2.42), 0.092)
        for x, z in ((-4.31, 3.07), (-4.24, 3.41), (-4.17, 3.75)):
            m.box("machined", (x - 0.32, s * 2.11 - 0.24, z - 0.062), (x + 0.31, s * 2.11 + 0.24, z + 0.063))
    m.taper("sun", (-6.01, -2, 1.61), (4.56, 2, 4.16), (0.979, 0.95))
    m.taper("sun", (-0.76, -1.69, 4.13), (4.44, 1.69, 4.36), (0.964, 0.92))
    for side in (-1, 1):
        m.beam("body-trim", (-0.56, side * 1.63, 4.364), (4.19, side * 1.63, 4.363), 0.052)
        for i in range(9):
            y = side * (0.27 + i * 0.13)
            m.box("body-trim", (0.71, y - 0.041, 4.354), (1.68, y + 0.041, 4.392))
        for x in (-4.79, -1.03):
            m.box("body-trim", (x - 0.05, side * 1.866 - 0.052, 4.81), (x + 0.048, side * 1.866 + 0.052, 5.57))
            m.box("chrome", (x - 0.061, side * 1.893 - 0.052, 4.91), (x + 0.056, side * 1.893 + 0.052, 5.43))
    m.taper("body-trim", (-4.51, -0.98, 7.14), (-1.66, 0.98, 7.22), (0.93, 0.94))
    m.box("graphite", (4.47, -1.74, 2.2), (4.7, 1.74, 3.92))
    for i in range(10):
        y = -1.51 + 0.33 * i
        m.box("chrome", (4.64, y, 2.36), (4.78, y + 0.074, 3.8))
    cabin(m, "sun", -5.56, -0.74, 1.87, 4.13, 6.91, 0.62, 2)
    m.frustum("graphite", (2, 1.23), 4.13, 6.62, 0.26, 0.26)
    m.frustum("chrome", (2, 1.23), 6.53, 6.76, 0.36, 0.39)
    m.frustum("rubber", (2, 1.23), 6.74, 6.785, 0.274, 0.264, 32)
    m.frustum("machined", (2, 1.23), 4.21, 4.66, 0.363, 0.293)
    for i in range(5):
        r = 0.28
        x, y = 2 + r * math.cos(i * math.tau / 5), 1.23 + r * math.sin(i * math.tau / 5)
        m.frustum("chrome", (x, y), 4.44, 4.52, 0.031, 0.029, 8)
    m.frustum("coral", (-3, 0), 7.14, 7.81, 0.47, 0.38)
    beacon = Matrix.Translation((-3, 0, 7.51)) @ Matrix.Rotation(math.tau * phase / 8, 4, "Z")
    sphere(m, "lamp", (0.37, 0, 0), (0.21, 0.33, 0.28), beacon)
    blade = []
    for i in range(25):
        a = (i - 12) * 0.0465
        width = 3.83 - 0.083 * math.cos(a)
        back = 9.62 - 3.1 * math.cos(a)
        height = 1.94 + 3.1 * math.sin(a)
        blade.append(
            [(back, -width, height), (back + 0.19, -width, height), (back + 0.19, width, height), (back, width, height)]
        )
    m.loft("sun", blade, smooth=False)
    m.loft("machined", [[(x, y, z - 0.067) for x, y, z in ring] for ring in blade[:3]], smooth=False)
    m.loft("body-trim", [[(x - 0.083, y, z) for x, y, z in ring] for ring in blade[22:]], smooth=False)
    for side in (-1, 1):
        for y in (side * 0.45, side * 1.92, side * 3.42):
            for upper, lower in zip(blade[4:20:3], blade[7:23:3], strict=True):
                m.beam(
                    "coppercoat", (upper[0][0] - 0.076, y, upper[0][2]), (lower[0][0] - 0.076, y, lower[0][2]), 0.136
                )
        for i in range(6):
            y = side * (0.35 + i * 0.57)
            pin = Matrix.Translation((7.066, y, 0.421)) @ Matrix.Rotation(math.pi * 0.38, 4, "Y")
            m.frustum("body-trim", (0, 0), 0.0, 0.07, 0.077, 0.068, 12, pin)
    for s in (-1, 1):
        m.box("lamp", (-0.97, s * 1.64 - 0.24, 4.12), (-0.56, s * 1.64 + 0.24, 4.59))
        m.box("sun", (6.28, 3.81 * s - 0.1, 0.22), (7.29, 3.81 * s + 0.1, 3.69))


def bicycle(m: Model, variant: int) -> None:
    frame, jersey = ("sun", "coral") if variant else ("lagoon", "azure")
    material("cycle-sidewall", "#573e32" if variant else "#343849", rough=0.78, grain=15, vary=0.14)
    material("cycle-cloth", "#b93629" if variant else "#246caf", rough=0.71, grain=13, vary=0.11, bands=0.1)
    angles = [i * math.tau / 64 for i in range(64)]
    for x in (-4.06, 4.06):
        hub = Matrix.Translation((x, 0, 2.26)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        profile = (
            (-0.293, 1.827),
            (-0.271, 2.11),
            (-0.17, 2.245),
            (0, 2.279),
            (0.17, 2.245),
            (0.271, 2.11),
            (0.293, 1.827),
        )
        for name, low, high in (("cycle-sidewall", 0, 2), ("rubber", 2, 4), ("cycle-sidewall", 4, 6)):
            points = [(r * math.cos(a), r * math.sin(a), z) for z, r in profile[low : high + 1] for a in angles]
            faces = [
                (band * 64 + i, band * 64 + (i + 1) % 64, (band + 1) * 64 + (i + 1) % 64, (band + 1) * 64 + i)
                for band in range(high - low)
                for i in range(64)
            ]
            m.solid(name, points, faces, hub, smooth=True)
        rim = ((-0.20, 1.67), (-0.215, 1.88), (0.215, 1.88), (0.20, 1.67))
        pts = [(r * math.cos(a), r * math.sin(a), z) for z, r in rim for a in angles]
        faces = [
            (j * 64 + i, j * 64 + (i + 1) % 64, ((j + 1) % 4) * 64 + (i + 1) % 64, ((j + 1) % 4) * 64 + i)
            for j in range(4)
            for i in range(64)
        ]
        m.solid("machined", pts, faces, hub, smooth=True)
        m.frustum("chrome", (0, 0), -0.52, 0.52, 0.236, 0.236, 32, hub)
        for side in (-1, 1):
            m.frustum("body-trim", (0, 0), side * 0.43 - 0.081, side * 0.43 + 0.081, 0.308, 0.308, 24, hub)
        for i in range(32):
            turn = hub @ Matrix.Rotation(i * math.tau / 32, 4, "Z")
            side = (-1) ** i
            m.beam("chrome", (0.20, 0.053, side * 0.365), (1.75, 0, side * 0.078), 0.047, turn)
            m.box("tire-tread", (2.23, -0.032, side * 0.108 - 0.086), (2.29, 0.032, side * 0.108 + 0.086), turn)
            if i in (4, 20):
                m.box("sun", (1.70, -0.14, -0.233), (1.83, 0.14, 0.233), turn)
        m.beam("body-trim", (1.81, 0, 0), (1.58, 0, 0), 0.072, hub)

    saddle, bar, crank = (-1.23, 0, 5.59), (3.06, 0, 5.88), (0, 0, 2.21)
    for a, b, r in ((saddle, bar, 0.175), (crank, saddle, 0.169), (crank, bar, 0.234)):
        limb(m, frame, a, b, r, r * 0.92)
    for side in (-1, 1):
        for a, b, r in (
            (saddle, (-4.06, side * 0.4, 2.26), 0.103),
            (crank, (-4.06, side * 0.4, 2.26), 0.115),
            (bar, (4.06, side * 0.39, 2.26), 0.137),
        ):
            limb(m, frame, a, b, r, r * 0.83)
        h = 6.49 if variant else 6.55
        grip = (2.79, side * 1.35, h)
        limb(m, "machined", (2.79, 0, 6.49), (2.94, side * 0.85, 6.58), 0.127, 0.114)
        limb(m, "rubber", (2.94, side * 0.85, 6.58), grip, 0.154, 0.149)
        m.beam("machined", grip, (3.23, side * 1.40, h - 0.20), 0.077)
        m.beam("body-trim", (2.93, side * 0.98, h), (3.34, side * 0.29, 5.14), 0.06)
        m.beam("body-trim", (3.34, side * 0.29, 5.14), (3.67, side * 0.30, 4.05), 0.053)
        m.box("body-trim", (3.666, side * 0.27 - 0.16, 3.696), (3.95, side * 0.27 + 0.16, 4.05))
    limb(m, "machined", bar, (2.79, 0, 6.49), 0.138, 0.115)
    limb(m, "machined", (-1.03, 0, 5.16), saddle, 0.157, 0.144)
    sphere(m, "rubber", saddle, (1.07, 0.68, 0.285), IDENTITY)
    m.box("stop", (-2.17, -0.235, 5.29), (-1.97, 0.235, 5.48))
    sphere(m, "headlight", (3.27, 0, 6.08), (0.197, 0.211, 0.163), IDENTITY)
    m.beam("graphite", (1.68, 0, 3.41), (1.02, 0, 2.88), 0.085)
    limb(m, "pearl", (1.65, 0.033, 3.47), (1.1, 0.033, 3.01), 0.17, 0.17 * 1.03)

    drive = Matrix.Translation((0, -0.54, 2.21)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    m.frustum("graphite", (0, 0), -0.08, 0.08, 0.79, 0.79, 48, drive)
    m.frustum("machined", (0, 0), 0.067, 0.102, 0.70, 0.70, 32, drive)
    m.frustum("body-trim", (0, 0), 0.101, 0.13, 0.513, 0.513, 32, drive)
    for i in range(20):
        turn = drive @ Matrix.Rotation(i * math.tau / 20, 4, "Z")
        m.box("machined", (0.707, -0.041, -0.059), (0.826, 0.041, 0.103), turn)
        if i % 4 == 0:
            m.beam("chrome", (0, 0, 0.132), (0.60, 0, 0.132), 0.102, turn)
    for side in (-1, 1):
        m.beam("bronze", (-4.06, -0.54, 2.26 + side * 0.26), (0, -0.54, 2.21 + side * 0.79), 0.116)
        foot = (0.32 * side, 0.88 * side, 2.38 + 0.97 * side)
        knee = (1.23 + 0.67 * side, 0.93 * side, 4.46 + 0.71 * side)
        midpoint = Vector(foot).lerp(Vector(knee), 0.32)
        limb(m, "machined", crank, foot, 0.121, 0.102)
        fx, fy, fz = foot
        m.box("rubber", (fx - 0.33, fy - 0.31, fz - 0.21), (fx + 0.34, fy + 0.31, fz - 0.08))
        m.box(
            "sun", (fx - 0.30, fy - side * 0.29 - 0.055, fz - 0.187), (fx + 0.28, fy - side * 0.29 + 0.055, fz - 0.119)
        )
        sphere(m, "pearl", foot, (0.865, 0.43, 0.33), IDENTITY)
        m.beam("body-trim", (fx - 0.43, fy, fz + 0.241), (fx + 0.36, fy, fz + 0.223), 0.09)
        limb(m, "pearl", foot, midpoint, 0.235, 0.244)
        limb(m, "face", midpoint, knee, 0.249, 0.363)
        limb(m, "navy", knee, (-1.21, 0.57 * side, 6.24), 0.427, 0.621)
        sphere(m, frame, (knee[0] - 0.22, knee[1], knee[2] + 0.25), (0.328, 0.36, 0.25), IDENTITY)
        elbow = (1.34, 1.41 * side, 7.18)
        limb(m, "cycle-cloth", (0.41, 0.84 * side, 8.36), elbow, 0.412, 0.336)
        limb(m, "face", elbow, (2.79, 1.24 * side, 6.49), 0.297, 0.211)
        sphere(m, "body-trim", (2.79, 1.24 * side, 6.49), (0.398, 0.341, 0.361), IDENTITY)

    torso = Matrix.Translation((-0.47, 0, 7.44)) @ Matrix.Rotation(0.57, 4, "Y")
    sphere(m, "cycle-cloth", (0, 0, 0), (0.96, 1.14, 2.04), torso)
    for side in (-1, 1):
        m.beam("pearl", (-0.18, side * 1.09, -1.22), (0.24, side * 1.05, 0.8), 0.137, torso)
        m.beam(jersey, (-0.68, side * 0.59, -0.82), (-0.72, side * 0.54, 0.54), 0.173, torso)
    sphere(m, "face", (1.06, 0, 9.86), (1.08, 1.02, 1.18), IDENTITY)
    sphere(m, "face", (2.018, 0, 9.83), (0.267, 0.239, 0.217), IDENTITY)
    sphere(m, "pane", (1.69, 0, 10), (0.65, 1.01, 0.35), IDENTITY)
    sphere(m, frame, (0.94, 0, 10.62), (1.43, 1.15, 0.81), IDENTITY)
    for y in (-0.74, -0.36, 0, 0.36, 0.74):
        z = 11.23 - 0.31 * abs(y)
        sphere(m, "body-trim", (0.88, y, z), (0.87, 0.088, 0.218), IDENTITY)
    for side in (-1, 1):
        m.beam("body-trim", (0.82, side, 10.34), (1.32, side * 0.684, 9.2), 0.105)
        m.beam("body-trim", (1.94, side * 0.618, 10.11), (1.32, side * 0.684, 9.2), 0.103)

def dust_volume(obj: bpy.types.Object) -> None:
    group = bpy.data.node_groups.get("Demolition dust")
    if group is None:
        group = bpy.data.node_groups.new("Demolition dust", "GeometryNodeTree")
        assert isinstance(group, bpy.types.GeometryNodeTree)
        mesh_input = group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")  # ty: ignore[invalid-argument-type]
        geometry_output = group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")  # ty: ignore[invalid-argument-type]
        source = group.nodes.new("NodeGroupInput")
        output = group.nodes.new("NodeGroupOutput")
        points = group.nodes.new("GeometryNodeMeshToPoints")
        radius = group.nodes.new("GeometryNodeInputNamedAttribute")
        assert isinstance(radius, bpy.types.GeometryNodeInputNamedAttribute)
        radius.data_type = "FLOAT"
        socket(radius.inputs, "Name").default_value = "vapor_radius"
        volume = group.nodes.new("GeometryNodePointsToVolume")
        assert isinstance(volume, bpy.types.GeometryNodePointsToVolume)
        socket(volume.inputs, "Voxel Size").default_value = 0.084
        socket(volume.inputs, "Voxel Amount").default_value = 128
        socket(volume.inputs, "Density").default_value = 0.91
        applied = group.nodes.new("GeometryNodeSetMaterial")
        group.links.new(socket(source.outputs, mesh_input.identifier), socket(points.inputs, "Mesh"))
        group.links.new(socket(points.outputs, "Points"), socket(volume.inputs, "Points"))
        group.links.new(socket(radius.outputs, "Attribute"), socket(volume.inputs, "Radius"))
        group.links.new(socket(volume.outputs, "Volume"), socket(applied.inputs, "Geometry"))
        group.links.new(socket(applied.outputs, "Geometry"), socket(output.inputs, geometry_output.identifier))
    assert isinstance(group, bpy.types.GeometryNodeTree)
    applied = next(node for node in group.nodes if node.bl_idname == "GeometryNodeSetMaterial")
    socket(applied.inputs, "Material").default_value = MATERIALS["dust-vapor"]
    modifier = obj.modifiers.new("Dust volume", "NODES")
    assert isinstance(modifier, bpy.types.NodesModifier)
    modifier.node_group = group


def dust(m: Model, phase: int) -> None:
    t = phase / 7
    mat = MATERIALS.get("dust-vapor")
    if mat is None:
        material("dust-vapor", "#cdb18b", rough=0.94)
        mat = MATERIALS["dust-vapor"]
        tree = mat.node_tree
        assert tree is not None
        tree.nodes.clear()
        volume = tree.nodes.new("ShaderNodeVolumePrincipled")
        socket(volume.inputs, "Color").default_value = (0.86, 0.68, 0.45, 1)
        socket(volume.inputs, "Anisotropy").default_value = 0.17
        socket(volume.inputs, "Density Attribute").default_value = "density"
        socket(volume.inputs, "Emission Color").default_value = (0.66, 0.44, 0.24, 1)
        volume_info = tree.nodes.new("ShaderNodeVolumeInfo")
        emission = tree.nodes.new("ShaderNodeMath")
        assert isinstance(emission, bpy.types.ShaderNodeMath)
        emission.operation = "MULTIPLY"
        socket(emission.inputs, "Value_001").default_value = 0.024
        tree.links.new(socket(volume_info.outputs, "Density"), socket(emission.inputs, "Value"))
        tree.links.new(socket(emission.outputs, "Value"), socket(volume.inputs, "Emission Strength"))
        local = tree.nodes.new("ShaderNodeTexCoord")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        socket(noise.inputs, "Scale").default_value = 2.9
        socket(noise.inputs, "Detail").default_value = 4
        tree.links.new(socket(local.outputs, "Object"), socket(noise.inputs, "Vector"))
        density = tree.nodes.new("ShaderNodeMapRange")
        socket(density.inputs, "From Min").default_value = 0.25
        socket(density.inputs, "From Max").default_value = 0.75
        socket(density.inputs, "To Min").default_value = 0.47
        socket(density.inputs, "To Max").default_value = 1.23
        tree.links.new(socket(noise.outputs, "Fac"), socket(density.inputs, "Value"))
        tree.links.new(socket(density.outputs, "Result"), socket(volume.inputs, "Density"))
        out = tree.nodes.new("ShaderNodeOutputMaterial")
        tree.links.new(socket(volume.outputs, "Volume"), socket(out.inputs, "Volume"))
        material("dust-core", "#947756", rough=0.92, vary=0.23, grain=8)
    points = m.mesh("dust-vapor")
    radius = points.verts.layers.float.new("vapor_radius")
    for i in range(68):
        theta = 2.4 * i
        size = (1.66 + 0.58 * math.sin(i * 4.7)) * (0.14 + math.sin(math.pi * (0.18 + t * 0.79)))
        r = (0.35 + 0.65 * t) * (3.9 + 2.7 * math.sin(i * 1.48))
        pos = (r * math.cos(theta), r * math.sin(theta), 1.42 + t * 4.51 + math.cos(i * 0.46) * 1.56)
        points.verts.new(pos)[radius] = size * 1.14
        for j in range(3):
            a = theta + j * 2.1
            p = (
                pos[0] + math.cos(a) * size * 0.79,
                pos[1] + math.sin(a) * size * 0.79,
                pos[2] + size * (0.53 - j * 0.58),
            )
            points.verts.new(p)[radius] = size * (0.15 + 0.20 * math.cos(i * 2.3 + j) ** 2)
    for i in range(19):
        a = i * 2.4
        radius = (2.9 + 4.8 * t) * (0.87 + 0.13 * math.sin(2 * i))
        height = 0.35 + (2.5 + 1.9 * math.cos(i)) * (4 * t * (1 - t))
        turn = Matrix.Translation((math.cos(a) * radius, math.sin(a) * radius, height))
        turn @= Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(6 * t, 4, "X")
        paint = ("iron", "slate", "dust-core")[i % 3]
        m.loft(
            paint,
            [
                [
                    (-0.43, -0.18, -0.20),
                    (-0.18, -0.38, -0.256),
                    (0.4, -0.19, -0.20),
                    (0.35, 0.35, -0.239),
                    (-0.37, 0.32, -0.176),
                ],
                [
                    (-0.34, -0.24, 0.102),
                    (-0.15, -0.34, 0.13),
                    (0.46, -0.19, 0.079),
                    (0.33, 0.33, 0.203),
                    (-0.39, 0.29, 0.211),
                ],
                [
                    (-0.24, -0.16, 0.25),
                    (-0.11, -0.24, 0.32),
                    (0.32, -0.13, 0.31),
                    (0.26, 0.22, 0.208),
                    (-0.20, 0.18, 0.31),
                ],
            ],
            turn,
            smooth=False,
        )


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


def fleet_finish() -> None:
    material("body-trim", "#26353e", rough=0.45, metal=0.28, grain=8, vary=0.073)
    material("tire-tread", "#2a3136", rough=0.78, vary=0.12, grain=9)
    material("headlight", "#e2f1e8", rough=0.25, metal=0.18, glow=0.16, grain=3, vary=0.074)
    material("machined", "#95a9b1", rough=0.36, metal=0.63, grain=7, vary=0.12)
    material("marine-line", "#a7a995", rough=0.65, grain=15, vary=0.13)
    material("marine-thread", "#ded6b5", rough=0.56, grain=4.4, vary=0.085)


def render(builder, variant, shift, row, output):
    setup(48 if builder in (aircraft, vessel) else 32)
    paints()
    if builder is not vessel:
        fleet_finish()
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
            objects = m.finish({key: 0.02 if builder is vessel else 0.028 for key in m.parts if key != "dust-vapor"})
            if builder is dust:
                dust_volume(objects["dust-vapor"])
        for obj in objects.values():
            obj.rotation_euler.z = math.radians(111 if animated else -90 - 45 * direction)
        path = output / f"{row:02}-{direction}.png"
        if builder is dust:
            # The volume has no evaluated polygons for the mesh-only check.
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
        else:
            render_frame(path)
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
