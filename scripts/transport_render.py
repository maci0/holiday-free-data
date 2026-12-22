"""Render airports, piers, the surf hut and campsite with the island camera."""

import sys
from itertools import pairwise
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from campsite_render import render_campsites
from garden_render import sprite_scene
from landmark_render import (
    IDENTITY,
    ROOT,
    Model,
    material,
    render_frame,
    save_sheet,
    sphere,
    weather_surface,
)
from resort_render import flower_box, pantiles


def place(x=0.0, y=0.0, z=0.0, angle=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(angle, 4, "Z")


def paints():
    for name, color in (
        ("ivory", "#fff1d2"),
        ("clay", "#d84e23"),
        ("navy", "#14499c"),
        ("lagoon", "#0a9b9f"),
        ("coral", "#ec3224"),
        ("amber", "#ffac16"),
        ("teak", "#9b4e21"),
        ("pink", "#ff3355"),
        ("golden", "#ffc13e"),
        ("blue", "#038ad6"),
        ("brick", "#bb593b"),
        ("sea", "#065174"),
        ("sky", "#66cdda"),
        ("mint", "#8dd5b6"),
        ("wood", "#d88c46"),
        ("saffron_tile", "#d6a142"),
        ("terminal_blue", "#2193cb"),
        ("terminal_joint", "#afc6c4"),
    ):
        material(name, color, grain=1.4, rough=0.22 if name in ("sea", "sky") else 0.61)
    material("beacon", "#ff2111", glow=2)


def roof(m: Model, t, w, length, rise, color):
    m.box("ivory", (-w, -length, -0.45), (w, length, 0), t)
    m.taper(color, (-w, -length, 0), (w, length, rise), (0.015, 0.74), t)
    pantiles(m, color, w, length, rise, length*.74, t)
    m.beam(color, (0, -0.74 * length, rise), (0, 0.74 * length, rise), 0.42, t)
    for sign in (-1, 1):
        for end in (-1, 1):
            m.beam(color, (sign * w, end * length, 0), (0, end * 0.74 * length, rise), 0.34, t)


def tower(m: Model, t, h, color, radar=False):
    m.box("ivory", (-2.4, -2.4, 0), (2.4, 2.4, h), t)
    for z in range(1, h, 4):
        m.box("coping", (-2.5, -2.5, z - 0.32), (2.5, 2.5, z), t)
        for face in range(4):
            m.box("sea", (2.39, -0.51, z + 0.6), (2.46, 0.51, z + 2.34), t @ place(angle=face * pi / 2))
    for mat, z, end, r, radius in (
        ("coping", 0, 0.5, 2.8, 3.8),
        ("ivory", 0.5, 0.85, 3.8, 3.8),
        ("sea", 0.85, 3.65, 2.8, 3.5),
        ("sky", 3.1, 3.65, 3.25, 3.52),
        ("ivory", 3.65, 4, 3.97, 3.97),
        (color, 4, 5.4, 4, 0.46),
    ):
        m.frustum(mat, (0, 0), h + z, h + end, r, radius, 16, t, smooth=False)
    for i in range(16):
        edge = t @ place(z=h, angle=tau * i / 16)
        m.beam("ivory", (2.77, 0, 0.8), (3.5, 0, 3.65), 0.16, edge)
        m.beam(color, (4, 0, 4), (0.46, 0, 5.4), 0.2, edge)
        m.frustum("bronze", (3.7, 0), 0.8, 1.7, 0.067, 0.067, 12, edge)
        m.beam("bronze", (3.7, 0, 1.7), (3.7 * cos(pi / 8), 3.7 * sin(pi / 8), 1.7), 0.1, edge)
    m.frustum("bronze", (0, 0), h + 5, h + 7.4, 0.16, 0.11, 32, t)
    sphere(m, "ivory" if radar else "beacon", (0, 0, h + 7.35), (1.42,) * 3 if radar else (0.39,) * 3, t)


def glazing(m: Model, t, n, arched=False, flower=False):
    for i in range(n):
        pane = t @ place(0, (i - (n - 1) / 2) * 4)
        m.box("sea", (0, -1.95, 0.58), (0.17, 1.95, 4.38), pane)
        m.box("sky", (0.16, -1.9, 3.5), (0.18, 1.9, 4.32), pane)
        if arched:
            arc = [(0.15, 1.94 * cos(a * pi / 20), 4.38 + 1.6 * sin(a * pi / 20)) for a in range(21)]
            m.solid("sea", arc, [tuple(range(21))], pane)
            for a, b in pairwise(arc):
                m.beam("coping", a, b, 0.22, pane)
        m.beam("sky", (0.184, -1.58, 1.32), (0.184, -0.37, 3.28), 0.072, pane)
        m.beam("sky", (0.184, -1.1, 1.32), (0.184, 0.11, 3.28), 0.042, pane)
        m.box("bronze", (0.15, -0.07, 0.55), (0.28, 0.07, 5.9 if arched else 4.4), pane)
        for z in (1.05, 3.5, 4.3):
            m.box("bronze", (0.16, -2, z), (0.24, 2, z + 0.1), pane)
        m.box("ivory", (0, -2.18, 0), (0.45, -1.82, 6.4 if arched else 5), pane)
        if flower and i in (0, n - 1):
            flower_box(m, 0.3, 0, 0.34, pane @ Matrix.Scale(0.8, 4))


def entrance(m: Model, t, color):
    m.box("paving", (0, -3.2, 0.04), (3.2, 3.2, 0.52), t)
    for side in (-1, 1):
        post = t @ place(2.55, side * 2.72)
        m.frustum("coping", (0, 0), 0.3, 0.8, 0.35, 0.28, 32, post)
        m.frustum("ivory", (0, 0), 0.8, 4.3, 0.2, 0.17, 32, post)
        m.box("ivory", (0.3, side * 1.85 - 0.1, 0.5), (0.51, side * 1.85 + 0.1, 3.65), t)
        m.box("gold", (0.32, side * 0.33 - 0.08, 1.3), (0.56, side * 0.33 + 0.08, 2.45), t)
        m.box("lamp", (0.3, side * 2.56 - 0.19, 2.7), (0.64, side * 2.56 + 0.19, 3.48), t)
    m.box("ivory", (0, -3.3, 4.24), (3.3, 3.3, 4.52), t)
    for i in range(-6, 7):
        m.beam(color, (3.34, 0.5 * i, 4.57), (0.1, 0.5 * i, 5.21), 0.53, t, depth=0.21)


def terminal_finishes() -> None:
    material("marble", "#ece1c9", rough=.79, grain=1.6, vary=.12)
    material("brick", "#b7593e", rough=.83, grain=1.4, blocks=.47)
    material("paving", "#aca69b", rough=.87, grain=2.8, blocks=1.25)
    material("asphalt", "#53565b", rough=.91, grain=5.2)
    material("enamel", "#214770", rough=.34, grain=2.3, metal=.18)
    material("zinc", "#78969b", rough=.43, grain=3.2, metal=.45)
    material("rubber", "#202728", rough=.92, grain=3.4)
    for name, stain, scale, amount, relief in (
        ("paving", "#827567", .54, .25, .026),
        ("marble", "#c5b592", .63, .16, .034),
        ("brick", "#843d31", .94, .22, .025),
        ("asphalt", "#777169", 1.3, .3, .019),
    ):
        weather_surface(name, stain, scale, amount, relief)


def apron(m: Model, t: Matrix, apron_depth: float) -> None:
    length = 14.5
    m.box("rubber", (5.5, -length, -.25), (6 + apron_depth, length, .13), t)
    m.box("paving", (5.5, -length, .1), (6 + apron_depth, length, .32), t)
    for y in range(-int(length) + 1, int(length), 3):
        m.box("asphalt", (8.7, y-.055, .319), (6 + apron_depth-.13, y+.055, .336), t)
    for y in (-length + 2, length - 2):
        m.box("asphalt", (8.7, y-1.2, .31), (6 + apron_depth-.12, y+1.2, .36), t)
        for i in range(4):
            m.box("golden", (8.76, y-1.02+i*.59, .36), (6+apron_depth-.22, y-.79+i*.59, .39), t)
    for y in (-length+1, 0, length-1):
        m.frustum("zinc", (6+apron_depth-.32, y), .32, 1.38, .24, .18, 12, t)
        m.frustum("ivory", (6+apron_depth-.32, y), 1.37, 1.55, .21, .17, 12, t)


def terminal_sign(m: Model, t: Matrix, z: float) -> None:
    m.box("zinc", (0, -2.36, z-.85), (.2, 2.36, z+.85), t)
    m.box("enamel", (.18, -2.25, z-.74), (.27, 2.25, z+.74), t)
    # Side-on aircraft pictogram cut into a contrasting enamel panel.
    for a, b, width in (
        ((.28, -1.46, z-.34), (.28, 1.5, z+.21), .27),
        ((.28, -.57, z+.63), (.28, .43, z-.49), .32),
        ((.28, -1.37, z+.19), (.28, -.99, z-.26), .19),
    ):
        m.beam("ivory", a, b, width, t, depth=.14)


def terminal(m: Model, tier: int):
    t = place(angle=0.35)
    color = ("saffron_tile", "lagoon", "navy", "ivory", "terminal_blue")[tier]
    for y in range(-12, 13, 6):
        m.box("zinc", (6.61, y-.39, .32), (7.18, y+.39, .37), t)
        for notch in range(4):
            m.box("rubber", (6.66, y-.28+notch*.17, .37), (7.13, y-.23+notch*.17, .394), t)
    for y in (-13.2, 13.2):
        m.box("paving", (5.96, y-.38, .71), (6.18, y+.38, 6.78), t)
        m.box("zinc", (6.13, y-.15, 1.03), (6.37, y+.15, 6.83), t)
        for z in (1.43, 3.08, 5.05, 6.54):
            m.box("bronze", (6.15, y-.2, z), (6.4, y+.2, z+.112), t)
    m.box("paving", (-6.3, -14.5, 0), (7.4, 14.5, 0.35), t)
    apron(m, t, 5.6 if tier >= 3 else 4.9)
    m.box("coping", (-6.14, -14.12, .34), (6.16, 14.12, .72), t)
    m.box("terminal_blue" if tier == 2 else "marble", (-6, -14, 0.35), (6, 14, 6.85), t)
    if tier >= 2:
        for y in (-10.5, -7, -3.5, 3.5, 7, 10.5):
            m.box("terminal_joint", (-6.035, y-.045, .74), (-5.99, y+.045, 6.68), t)
    glazing(m, t @ place(-0.3, 14, 0, pi / 2), 2, True)
    terminal_sign(m, t @ place(6.72 if tier == 2 else 6.08), 6.1)
    if tier == 2:
        m.box("rubber", (6.07, -5.65, .72), (6.22, 5.65, 4.22), t)
        for y in range(-5, 6):
            m.box("zinc", (6.11, y-.08, .7), (6.34, y+.08, 4.3), t)
        m.box("slate", (6.16, -5.73, 4.12), (6.4, 5.73, 4.4), t)
        for y in (-6.8, 6.8):
            m.box("bronze", (6, y - 6.4, 0.3), (6.1, y + 6.4, 6), t)
            for j in range(-6, 7):
                m.box("slate", (6.1, y + j - 0.1, 0.3), (6.2, y + j + 0.1, 6), t)
                m.box("sky", (6.2, y + j - 0.42, 4.2), (6.3, y + j + 0.42, 5.4), t)
        m.box("ivory", (-6.7, -14.6, 6.6), (6.7, 14.6, 7), t)
        for sign in (-1, 1):
            m.beam(color, (0, sign * 15, 7), (0, 0, 11.5), 14.6, t, depth=0.3)
            for x in range(-7, 8):
                m.beam(color, (x, sign * 15, 7.15), (x, 0, 11.65), 0.26, t)
        m.solid("terminal_blue", [(6, -14, 6.8), (6, 14, 6.8), (6, 0, 11.4)], [(0, 1, 2)], t)
        dial = t @ place(6.1, 0, 8.65) @ Matrix.Rotation(pi / 2, 4, "Y")
        m.frustum("ivory", (0, 0), 0, 0.14, 1.3, 1.3, 64, dial)
        m.frustum("bronze", (0, 0), 0.12, 0.2, 1, 1, 64, dial)
        m.box("ivory", (-4.4, 14, 0), (5, 22, 5.6), t)
        glazing(m, t @ place(5, 18), 2)
        glazing(m, t @ place(0.3, 22, 0, pi / 2), 2)
        for sign in (-1, 1):
            m.box("lamp", (6.22, sign * 13.63 - 0.16, 4.2), (6.6, sign * 13.63 + 0.16, 5.55), t)
            m.box("coping", (6.1, sign * 6.72 - 0.12, 0.32), (6.34, sign * 6.72 + 0.12, 4.2), t)
        for i in range(4):
            a = i*pi/2
            m.beam("ivory", (.78*cos(a), .78*sin(a), .211), (.94*cos(a), .94*sin(a), .211), .13, dial)
        m.beam("ivory", (0, 0, .24), (.45, -.31, .24), .13, dial)
        m.beam("ivory", (0, 0, .24), (-.20, .63, .24), .092, dial)
        m.frustum("amber", (0, 0), .235, .33, .12, .12, 16, dial)
        roof(m, t @ place(0.3, 18, 5.95), 5.4, 4.8, 2, "clay")
        return
    glazing(m, t @ place(6), 7, tier == 1, tier == 1)
    entrance(m, t @ place(6.02), "clay" if tier > 0 else "navy")
    for y in (-10.85, 10.85):
        m.box("zinc", (6.22, y-.32, .73), (6.84, y+.32, 4.93), t)
        m.box("lamp", (6.55, y-.15, 3.92), (6.91, y+.15, 4.63), t)
    m.box("rubber", (6.3, -1.45, .49), (7.76, 1.45, .57), t)
    for y in (-1.25, -.04, 1.17):
        m.box("ivory", (6.31, y, .51), (6.65, y+.1, 3.79), t)
    if tier < 2:
        roof(m, t @ place(z=7), 7, 15, 3.6, color)
        if tier == 0:
            m.box("ivory", (-1.6, -1.8, 8.5), (1.6, 1.8, 11.2), t)
            for sign in (-1, 1):
                for y in (-1, 1):
                    m.box(
                        "bronze", (6.5, sign * 9 + y * 1.8 - 0.1, 0.34), (7.3, sign * 9 + y * 1.8 + 0.1, 1), t
                    )
                for i in range(3):
                    m.box(
                        "wood",
                        (6.57 + 0.32 * i, sign * 9 - 2.2, 1.0),
                        (6.84 + 0.32 * i, sign * 9 + 2.2, 1.25),
                        t,
                    )
                    m.box(
                        "teak",
                        (6.41, sign * 9 - 2.2, 1.18 + i * 0.3),
                        (6.59, sign * 9 + 2.2, 1.44 + i * 0.3),
                        t,
                    )
            for i in range(4):
                m.box("slate", (1.6, -1.43, 9.97 + 0.28 * i), (1.78, 1.43, 10.1 + 0.28 * i), t)
            m.frustum("gold", (0, 0), 11.2, 12.5, 0.5, 0.36, 32, t)
            sphere(m, "beacon", (0, 0, 12.72), (0.69,) * 3, t)
        else:
            tower(m, t @ place(0, 15.8), 11, "amber")
        return
    m.box("ivory", (-6.3, -14.4, 4.7), (7.5, 14.4, 5.1), t)
    m.box("enamel", (6.22, -14.4, 5.25), (6.49, 14.4, 5.58), t)
    for y in range(-12, 13, 4):
        m.box("zinc", (6.34, y-.23, 5.59), (6.72, y+.23, 6.37), t)
    if tier == 3:
        for row in range(2):
            for j in range(3):
                saw = t @ place(6 - 6 * row, (j - 1) * 9.4, 6.8)
                m.solid("sea", [(0, -4.7, 0), (0, 4.7, 0), (0, 4.7, 3)], [(0, 1, 2)], saw)
                for i in range(1, 10):
                    m.box("bronze", (0, i - 4.8, 0), (0.14, i - 4.68, 0.319 * i), saw)
                m.beam("ivory", (-3, -4.7, 0), (-3, 4.7, 3), 6.35, saw, depth=0.38)
                for rib in range(7):
                    m.beam("coping", (-6+rib, -4.7, .23), (-6+rib, 4.7, 3.23), .11, saw)
                for y in (-3.6, 0, 3.6):
                    m.beam("slate", (-6, y, 1.7+y*.319), (0, y, 1.7+y*.319), .065, saw)
                m.box("ivory", (-6, 4.5, 0), (0.2, 4.76, 3), saw)
        for y in (-11, 1, 11):
            m.box("asphalt", (2.8, y-1.22, 7), (4.42, y+1.22, 7.41), t)
            for offset in (-.45, .45):
                m.frustum("zinc", (3.55, y+offset), 7.39, 8.42, .34, .34, 16, t)
        tower(m, t @ place(-1, -15), 13, "navy", True)
    else:
        vault(m, t @ place(0, 0, 6.8), 14)
        tower(m, t @ place(-1, -15), 12, "clay")
        for side in (-8, 8):
            m.box("terminal_blue", (6, side-1.69, 4.76), (15, side+1.69, 4.96), t)
            for y in (side-1.51, side+1.51):
                m.beam("zinc", (6.16, y, 2.58), (15, y, 2.58), .093, t)
            m.box("sea", (6, side - 1.5, 1.8), (15, side + 1.5, 4.5), t)
            m.box("ivory", (6, side - 1.7, 4.5), (15, side + 1.7, 4.87), t)
            for x in range(7, 16, 2):
                m.box("ivory", (x - 0.18, side - 1.62, 1.75), (x + 0.18, side + 1.62, 4.5), t)
            m.box("bronze", (13, side - 1, 0.1), (13.42, side + 1, 1.8), t)
            for i in range(6):
                x = 15 + i*.15
                m.box("bronze" if i%2 else "slate", (x, side-1.44, 1.82), (x+.13, side+1.44, 4.6), t)


def vault(m, t, length):
    for y in range(-length, length + 1):
        profile = [(6.2 * cos(a * pi / 48), y, 3.9 * sin(a * pi / 48)) for a in range(49)]
        if y in (-length, length):
            m.solid("sea", profile, [tuple(range(49))], t)
        else:
            for i in range(0, 49, 8):
                x, _, z = profile[i]
                m.beam("bronze", (x, y, z), (x, y + 1, z), 0.13, t)
        if y < length:
            pts = profile + [(x, y + 1, z) for x, _, z in profile]
            m.solid(
                "sea" if y % 4 == 0 else "lagoon", pts, [(i, i + 49, i + 50, i + 1) for i in range(48)], t, True
            )
        if (y + length) % 4 == 0 or y == length:
            for a, b in pairwise(profile):
                m.beam("ivory", a, b, 0.36, t)


def hub(m):
    for angle in (0.2, 0.2 + tau / 3, 0.2 + 2 * tau / 3):
        wing = place(angle=angle)
        m.box("paving", (-6.38, 5, -.08), (6.38, 22.2, .23), wing)
        m.box("marble", (-5.8, 4.8, 0), (5.8, 21, 5), wing)
        terminal_sign(m, wing @ place(0, 21.1, 0, pi/2), 5.3)
        for y in (7, 11, 15, 19):
            m.box("zinc", (5.98, y-.23, .23), (6.2, y+.23, 4.77), wing)
        m.box("coping", (-6.1, 4.8, 4.9), (6.1, 21.2, 5.3), wing)
        glazing(m, wing @ place(0, 21, 0, pi / 2), 3)
        glazing(m, wing @ place(5.8, 13), 4)
        glazing(m, wing @ place(-5.8, 13, 0, pi), 4)
        vault(m, wing @ place(0, 13, 5.3), 8)
        entrance(m, wing @ place(0, 21, 0, pi / 2), "clay")
        for x in (-4.3, 4.3):
            m.box("teak", (x-.57, 20.76, .36), (x+.57, 22.03, .71), wing)
            m.box("ivory", (x-.57, 21.83, .68), (x+.57, 22.03, 1.18), wing)
        for y in (9.5, 15, 19):
            m.box("terminal_blue", (5.75, y-.74, 4.83), (6.18, y+.74, 5.16), wing)
        for sign in (-1, 1):
            end = wing @ place(sign * 5.6, 20)
            m.box("ivory", (-1.35, -1.4, 0), (1.35, 1.4, 6), end)
            m.box("sea", (-0.58, 1.39, 2.6), (0.58, 1.45, 4.75), end)
            m.box("coping", (-0.79, 1.36, 2.4), (0.79, 1.7, 2.65), end)
            roof(m, end @ place(z=6), 1.8, 1.8, 1.4, "clay")
    m.frustum("ivory", (0, 0), 0, 6, 8.5, 8.5, 96)
    m.frustum("clay", (0, 0), 6, 6.6, 9, 9, 96)
    sphere(m, "sea", (0, 0, 6.6), (8.8, 8.8, 5.4), IDENTITY)
    for j in range(1, 4):
        a = j*pi/10
        ring = [(8.85*cos(a)*cos(i*tau/100), 8.85*cos(a)*sin(i*tau/100), 6.62+5.43*sin(a)) for i in range(101)]
        for left, right in pairwise(ring):
            m.beam("zinc", left, right, .17)
    for i in range(20):
        angle = place(angle=tau * i / 20)
        arc = [(8.82 * cos(a * pi / 48), 0, 6.62 + 5.42 * sin(a * pi / 48)) for a in range(20)]
        for a, b in pairwise(arc):
            m.beam("clay", a, b, 0.28, angle)
    tower(m, IDENTITY, 17, "clay")


def tropical(m, positions):
    material("bark", "#a66136", grain=4, vary=0.6)
    material("scar", "#dea457", grain=4, vary=0.36)
    material("rib", "#dabf45", grain=2)
    material("coconut", "#fa8722", rough=0.38)
    material("flower", "#ff4528", glow=0.21)
    material("husk", "#932a14")
    for i, color in enumerate(("#094e40", "#137744", "#43a130", "#88c82e", "#cadd42")):
        material(f"blade{i}", color, grain=2, vary=0.28, rough=0.38, glow=0.045)
    for x, y in positions:
        for i in range(25):
            fr = place(x, y, 0.2, i * 2.4)
            r = 1.5 + 0.46 * (i % 5)
            h = 1.5 + 0.49 * (i % 4)
            m.solid(
                f"blade{i % 4}",
                [
                    (0, 0, 0),
                    (0.55 * r, -0.49, h),
                    (0.55 * r, 0, h + 0.29),
                    (0.55 * r, 0.49, h),
                    (r, 0, h * 0.78),
                ],
                [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)],
                fr,
            )
        for j in range(3):
            bloom = place(x + 1.5 * cos(j * 2.1), y + 1.5 * sin(j * 2.1), 2.6 + 0.3 * j)
            for k in range(6):
                m.frustum(
                    "pink" if j % 2 else "coral",
                    (0.38, 0),
                    0,
                    0.33,
                    0.19,
                    0.4,
                    16,
                    bloom @ place(angle=tau * k / 6),
                )
            m.frustum("golden", (0, 0), 0.17, 0.54, 0.18, 0.22, 20, bloom)


def longboard(m, t, color):
    # Elliptical sections with a pinched nose and a kick at the tail.
    rings = []
    for i in range(41):
        u = i / 40
        radius = 1.45 * (0.016 + sin(pi * u)) ** 0.56
        rings.append(
            [
                (0.135 * radius * cos(a * pi / 20) - 0.44 * (2 * u - 1) ** 4, radius * sin(a * pi / 20), 10 * u)
                for a in range(40)
            ]
        )
    m.loft(color, rings, t)
    for a, b in pairwise(rings):
        m.beam("ivory", a[0], b[0], 0.18, t)
    for i in (23, 26):
        stripe = [
            (rings[i][k][0] + 0.025, rings[i][k][1], rings[i][k][2] + rings[i][k][1] * 0.35)
            for k in range(-9, 10)
        ]
        for a, b in pairwise(stripe):
            m.beam("ivory", a, b, 0.14, t)
    for side in (-1, 1):
        m.beam("bronze", (0.05, side * 0.48, 1), (0.74, side * 0.51, 1.67), 0.24, t)


def waterfront_finishes() -> None:
    material("rope", "#c5a979", rough=.82, grain=5.5, bands=.21)
    material("zinc", "#728789", rough=.38, grain=4.2, metal=.52)
    material("enamel", "#27576a", rough=.29, grain=3.8, metal=.24)
    material("rubber", "#292b2b", rough=.89, grain=4.6)
    material("tide_stain", "#685149", rough=.83, grain=1.7)
    for name, stain, scale, amount, relief in (
        ("deck", "#93734f", 1.3, .32, .022),
        ("wood", "#9d733f", 1.5, .26, .027),
        ("sand", "#bb9c70", 2.2, .19, .026),
        ("ivory", "#c1aa82", .77, .23, .024),
    ):
        weather_surface(name, stain, scale, amount, relief)


def surf_counter(m: Model) -> None:
    m.box("teak", (7.74, -6.6, 1.27), (7.93, 5.4, 1.79))
    for y in range(-6, 6, 2):
        m.box("ivory", (7.7, y-.14, 1.06), (7.98, y+.14, 3.72))
    m.box("enamel", (7.95, -2.08, 2.05), (8.12, 2.08, 3.52))
    for side in (-1, 1):
        m.beam("ivory", (8.15, side*1.26, 2.39), (8.15, side*.48, 3.19), .2)
    for y in (-2.2, -.7, .7, 2.2):
        m.box("teak", (5.85, y-.52, 4.07), (6.21, y+.52, 4.21))
        for side in (-.35, .35):
            m.frustum("zinc", (6.02, y+side), 4.19, 4.76, .08, .07, 10)
    for x, y in ((6, 7.05), (8.1, 7.7)):
        m.frustum("clay", (x, y), .86, 2.18, .71, .96, 28)
        m.frustum("teak", (x, y), 2.17, 2.23, .91, .94, 28)
        for i in range(9):
            a = i*tau/9
            m.beam("blade1", (x, y, 1.98), (x+1.17*cos(a), y+1.17*sin(a), 3.04+.22*cos(2*a)), .19)


def surf(m):
    m.box("sand", (-14, -14, -0.35), (14, 14, 0))
    tropical(m, [(-7, 11), (6, -11), (-10, -10)])
    rng = Random(22)
    for i in range(36):
        x, y = rng.uniform(-12, 12), rng.uniform(-13, 13)
        if max(abs(x), abs(y)) > 10:
            r = rng.uniform(0.11, 0.64)
            m.frustum("pavers" if i % 2 else "coping", (x, y), -0.04, 0.36 * r, r, 0.68 * r, 12)
    m.box("teak", (-9, -8, 0), (8, 8, 0.61))
    for y in range(-8, 8):
        m.box("wood", (-8, y, 0.6), (8, y + 0.97, 0.89))
    m.box("lagoon", (-8, -8, 0.89), (-7.7, 8, 9))
    for side in (-8, 8):
        for x in range(-8, 5):
            m.box("mint" if x % 3 else "lagoon", (x, side - 0.14, 0.85), (x + 0.96, side + 0.14, 8.8))
        for x in (-8, 4, 8):
            m.box("ivory", (x - 0.28, side - 0.28, 0.4), (x + 0.28, side + 0.28, 9.2))
        m.beam("ivory", (8, side, 8.74), (8, 0, 13.52), 0.46)
        m.beam("coral", (0, side * 8.2, 8.28), (0, 0, 13.9), 18.9, depth=0.42)
        for x in range(-9, 10):
            m.beam("clay", (x, side * 8.2, 8.53), (x, 0, 14.13), 0.17)
    m.beam("clay", (-9.6, 0, 14.1), (9.6, 0, 14.1), 0.6)
    m.beam("ivory", (8, -8, 9), (8, 8, 9), 0.54)
    m.beam("ivory", (8, 0, 9), (8, 0, 13.8), 0.48)
    for i in range(-8, 8):
        m.box("mint" if i % 2 else "lagoon", (6.6, i, 0.76), (7.75, i + 0.98, 3.68))
    m.box("wood", (6.3, -8.4, 3.64), (8.6, 8.4, 4.1))
    surf_counter(m)
    for y in (-7.42, 7.42):
        m.box("teak", (7.99, y-.48, .88), (8.54, y+.48, 1.14))
        m.box("ivory", (8.11, y-.34, 1.13), (8.42, y+.34, 1.52))
    for i, y in enumerate((-5.8, -3.45, -.9, 1.55)):
        m.box("enamel", (-7.67, y-.91, 5.18), (-7.51, y+.91, 7.38))
        m.box(("coral", "amber", "lagoon", "blue")[i], (-7.51, y-.75, 6.93), (-7.47, y+.75, 7.17))
        for z in (5.74, 6.04, 6.35):
            m.box("ivory", (-7.51, y-.69, z), (-7.46, y+.44, z+.071))
    for y in (-8.21, 8.21):
        for x in range(-8, 9, 2):
            m.box("teak", (x-.14, y-.1, 8.25), (x+.14, y+.1, 8.75))
    for y in (-6.6, 6.6):
        m.beam("ivory", (6.8, y, 7.91), (9.68, y, 7.04), .19)
        m.frustum("zinc", (8.99, y), 6.15, 6.37, .44, .56, 24)
        m.frustum("lamp", (8.99, y), 6.33, 6.71, .46, .41, 24)
        m.frustum("enamel", (8.99, y), 6.68, 6.94, .49, .24, 24)
    for x in (-6.4, 2):
        m.box("teak", (x - 1.3, 8.16, 4.6), (x + 1.3, 8.48, 7.74))
        for j in range(7):
            m.box("mint", (x - 1.03, 8.46, 4.94 + 0.36 * j), (x + 1.03, 8.65, 5.18 + 0.36 * j))
    m.box("wood", (3.6, 5.6, 3.94), (4.4, 8.2, 7.82))
    for i in range(3):
        m.box("ivory", (4.39, 5.6, 4.57 + i * 0.96), (5.6, 8.2, 4.75 + i * 0.96))
        m.box(("coral", "blue", "amber")[i], (4.4, 5.84, 4.75 + i * 0.96), (5.5, 7.89, 5.35 + i * 0.96))
    for i in range(5):
        m.box(("blue", "amber", "ivory")[i % 3], (6.36, 4.59, 4.1 + i * 0.38), (8.26, 7.1, 4.46 + i * 0.38))
    for y, color in zip((-6, -3, 0), ("coral", "amber", "blue")):
        longboard(m, place(10.3, y) @ Matrix.Rotation(-0.14, 4, "Y"), color)
    m.box("teak", (9, -7.6, 2.5), (9.5, 1.62, 3.1))
    for x in (-5, 5):
        m.beam("teak", (x, 9, 0), (x, 11, 3), 0.38)
        m.beam("teak", (x, 12, 0), (x, 10, 3), 0.38)
    sail = place(0, 10.5, 2, pi / 2)
    longboard(
        m,
        sail
        @ place(0, 5.8)
        @ Matrix.Rotation(pi / 2, 4, "X")
        @ Matrix.Rotation(pi / 2, 4, "Z")
        @ Matrix.Scale(1.16, 4),
        "amber",
    )
    for a, b in (((0, -5, 2), (0, 3, 2)), ((0, 3, 0), (0, 3, 12)), ((0, 3, 12), (0, -5, 2))):
        m.beam("bronze", a, b, 0.22, sail)
    for i in range(4):
        z = 2 + i * 2.5
        y = -5 + i * 2
        m.solid(
            ("lagoon", "ivory", "lagoon", "amber")[i],
            [(0, y, z), (0, 3, z), (0, 3, z + 2.5), (0, y + 2, z + 2.5)],
            [(0, 1, 2, 3)] if i < 3 else [(0, 1, 2)],
            sail,
        )
        m.beam("bronze", (0, y, z), (0, 3, z), 0.13, sail)


def dock_fittings(m: Model, tier: int) -> None:
    stripe = ("clay", "lagoon", "navy", "blue", "amber", "mint")[tier]
    for side in (-1, 1):
        edge = 8.96*side
        m.box("tide_stain", (-16.95, edge-.37, 1.39), (17, edge+.37, 1.82))
        m.box("teak", (-16.95, edge-.29, 2.63), (17, edge+.29, 3.06))
        for x in (-13, -7.5, 7.5, 13):
            m.box("zinc", (x-.32, edge-.26, 2.72), (x+.32, edge+.26, 3.48))
            for z in (2.89, 3.28):
                m.frustum("bronze", (x, edge), z, z+.07, .145, .12, 12)
        for j in range(9):
            x = 7.4 + j*.93
            m.box("ivory" if j%3 else stripe, (x, edge-.34, 3.455), (x+.47, edge+.34, 3.5))
    for x, y in ((10.9, 7.61), (14.4, -7.3)):
        for j in range(3):
            radius = 1.15 - j*.29
            ring = [(x+radius*cos(i*tau/24), y+radius*sin(i*tau/24), 3.55+j*.08) for i in range(25)]
            for a, b in pairwise(ring):
                m.beam("rope", a, b, .18)
    for y in (7.25, 9.3):
        m.beam("zinc", (15.3, y, .42), (15.3, y, 4.24), .2)
    for z in (1, 1.65, 2.3, 2.95, 3.6, 4.24):
        m.beam("zinc", (15.3, 7.25, z), (15.3, 9.3, z), .2)


def signal_tower(m: Model, height: int, radar: bool) -> None:
    tower(m, IDENTITY, height, "clay", radar=radar)
    m.box("paving", (-3.65, -3.65, -.22), (3.65, 3.65, .26))
    m.box("coping", (-3.1, -3.1, .25), (3.1, 3.1, .55))
    m.box("rubber", (2.35, -1.13, .32), (2.52, 1.13, 3.48))
    m.box("enamel", (2.5, -.81, .54), (2.66, .81, 3.23))
    m.beam("zinc", (2.52, 1.84, .65), (2.52, 1.84, height-.12), .14)
    for z in range(2, height, 2):
        m.box("bronze", (2.39, 1.67, z), (2.64, 2.01, z+.1))
    m.box("gold", (2.64, .49, 1.37), (2.75, .61, 1.89))
    for z in (4.4, 8.4, 12.4, 16.4):
        if z > height-1:
            break
        m.box("zinc", (2.4, -.95, z), (2.62, .95, z+.18))
        m.box("zinc", (-1.32, 2.39, z-.8), (-.92, 2.66, z+.38))
    for y in (-1.54, 1.54):
        m.frustum("zinc", (2.59, y), .53, 2.13, .11, .085, 16)
        m.frustum("lamp", (2.53, y), 2.97, 3.38, .26, .21, 16)
    for i in range(16):
        a = i*tau/16
        frame = place(angle=a)
        m.beam("coral" if radar else "enamel", (3.83, 0, height+.44),
               (3.83*cos(tau/16), 3.83*sin(tau/16), height+.44), .2, frame)


def freestanding_control(m: Model, tier: int) -> None:
    if tier == 0:
        for x in (-1.40, 1.40):
            for y in (-1.40, 1.40):
                m.beam("teak", (x, y, 0), (x * .82, y * .82, 6.15), .36)
                m.box("coping", (x-.29, y-.29, -.08), (x+.29, y+.29, .33))
                m.beam("wood", (x, y, .66), (-x*.82, y*.82, 5.65), .18)
        for z in (1.24, 1.96, 2.68, 3.40, 4.12, 4.84, 5.56):
            m.beam("wood", (1.49, -.64, z), (1.49, .58, z), .16)
        m.box("teak", (-2.36, -2.29, 5.75), (2.36, 2.29, 6.05))
        m.box("ivory", (-2.03, -1.96, 5.99), (2.03, 1.96, 8.65))
        for y in (-.78, .76):
            m.beam("teak", (1.35, y, .6), (1.67, y, 6.37), .19)
        for y in (-1.47, 1.47):
            m.frustum("bronze", (1.91, y), 8.15, 8.89, .14, .14, 16)
            m.frustum("lamp", (1.91, y), 8.86, 9.06, .16, .12, 16)
        for face in range(4):
            t = place(angle=face*pi/2)
            m.box("sea", (2.025, -1.66, 6.38), (2.08, 1.66, 8.37), t)
            m.box("sky", (2.078, -1.61, 7.85), (2.09, 1.61, 8.32), t)
            for y in (-1.7, -.54, .54, 1.7):
                m.beam("wood", (2.08, y, 6.13), (2.08, y, 8.64), .145, t)
        roof(m, place(z=8.68), 2.45, 2.42, 2.29, "golden")
        m.beam("bronze", (0, 0, 10.91), (0, 0, 12.15), .084)
        sphere(m, "beacon", (0, 0, 12.17), (.17,)*3, IDENTITY)
        return

    wide = tier == 2
    stem = 10.7 if wide else 12.0
    radius = 2.66 if wide else 1.96
    crown = 4.78 if wide else 3.42
    m.frustum("marble", (0, 0), -.03, stem, radius, radius*.89, 32)
    for offset in (0, 1.03, 4.42):
        m.frustum("coping", (0, 0), offset, offset+.19, radius*1.02, radius*1.02, 32)
    m.box("rubber", (radius*.94, -.53, .36), (radius*1.04, .53, 2.8))
    for z in (4.7, 7.3):
        m.box("sea", (radius*.94, -.27, z), (radius*1.015, .27, z+1.19))
    for j in range(4):
        access = place(angle=j*pi/2)
        m.box("enamel", (radius*.885, -.29, stem-2.12), (radius*.949, .29, stem-1.28), access)
        for z in (stem-1.94, stem-1.71, stem-1.48):
            m.box("zinc", (radius*.94, -.32, z), (radius*.976, .32, z+.078), access)
    layers = (
        ("zinc", -.42, .12, radius*.9, crown*.89),
        ("ivory", .12, .48, crown*.89, crown),
        ("sea", .48, 2.99, crown*.84, crown*.97),
        ("sky", 2.34, 3.02, crown*.93, crown*.975),
        ("ivory", 3.02, 3.34, crown, crown),
        ("zinc", 3.34, 3.68, crown*.94, crown*.81),
        ("zinc", 3.68, 4.08, crown*.81, crown*.58),
    )
    for name, lo, hi, bottom, top in layers:
        m.frustum(name, (0, 0), stem+lo, stem+hi, bottom, top, 36)
    for j in range(12):
        a = j*tau/12
        t = place(z=stem, angle=a)
        m.beam("ivory", (crown*.85, 0, .48), (crown*.98, 0, 3.04), .133, t)
        if wide:
            m.beam("ivory", (crown*.91, 0, .48), (crown*.84, 0, 1.13), .12, t)
    for j, x in enumerate((-.72, 0, .68)):
        h = stem + 4.06 + .28*(j == 1)
        m.beam("zinc", (x, 0, h), (x, 0, h + 1.3 + .45*(j == 1)), .084)
        m.beam("zinc", (x-.24, 0, h+1.14), (x+.24, 0, h+1.14), .062)
    sphere(m, "beacon", (0, 0, stem+6.04), (.16,)*3, IDENTITY)


def jetty(m: Model, tier: int):
    """A timber landing with fenders, mooring posts and a sheltered ticket office."""
    rng = Random(553)
    for side in (-1, 1):
        m.box("teak", (-17, 8*side-.65, 1.5), (17, 8*side+.65, 3))
        for x in (-11, 0, 11):
            m.beam("wood", (x-4.24, 8.2*side, 2.74), (x+4.24, 8.2*side, 1.43), .47)
        for x in (-16, -5, 5, 16):
            y = 9.7*side
            for mat, low, high, radius in (("teak", 0, 5.36, .78), ("ivory", 5.36, 5.91, .82),
                                           ("bronze", 1.25, 2.15, 1.01), ("bronze", 4.63, 4.9, .82)):
                m.frustum(mat, (x, y), low, high, radius, radius, 32)
            # Rubber fenders hung over the edge on a pair of stays.
            if x in (5, 16):
                for shift in (-.64, .64):
                    m.beam("coping", (x+shift, y, 4.92), (x+shift, y+side, 2.9), .15)
                for i in range(40):
                    a, b = i*pi/20, (i+1)*pi/20
                    m.beam("bronze", (x+1.22*cos(a), y+side, 2+1.22*sin(a)),
                           (x+1.22*cos(b), y+side, 2+1.22*sin(b)), .61)
    for i in range(26):
        x = (i-13)*1.34
        joint = rng.uniform(-4, 4)
        for low, high in ((-9.45, joint-.05), (joint+.05, 9.45)):
            m.box(rng.choice(("deck", "deck", "wood")), (x, low, 3), (x+1.27, high, 3.46))
            for y in (low+.38, high-.38):
                m.frustum("bronze", (x+.63, y), 3.45, 3.51, .12, .09, 8)
    for x, y in ((11.6, 8.35), (-11.6, -8.35)):
        m.box("bronze", (x-.86, y-.4, 3.46), (x+.86, y+.4, 3.65))
        m.frustum("bronze", (x, y), 3.64, 4.11, .26, .2, 16)
        m.beam("bronze", (x-.83, y, 4.23), (x+.83, y, 4.23), .34)
    dock_fittings(m, tier)
    for x in (-13.82, 1, 5.57, 13.82):
        for y in (-8.3, 8.3):
            m.frustum("enamel", (x, y), 3.46, 4.67, .28, .23, 16)
            m.frustum("lamp", (x, y), 4.66, 4.92, .21, .2, 16)
            m.frustum("zinc", (x, y), 4.91, 5.01, .27, .25, 16)
    if tier == 5:
        for x in (-11, -5, 1, 7, 13):
            m.box("coping", (x-.36, -.13, 3.46), (x+.36, .13, 3.52))
        return
    colour = ("clay", "lagoon", "navy", "blue", "amber")[tier]
    t = place(-8, 0, 3.46)
    m.box("ivory", (-6, -7, 0), (6, 7, 6.7), t)
    for z in (1.15, 1.53, 1.91, 2.29, 2.67, 3.05):
        m.box("teak" if not tier else colour, (-5.7, 7, z), (5.7, 7.15, z+.065), t)
        m.box("teak" if not tier else colour, (5.99, -6.52, z), (6.11, 6.52, z+.065), t)
    m.box("zinc", (4.27, 7.09, 1.72), (5.43, 7.4, 3.13), t)
    for z in (2.04, 2.32, 2.60, 2.88):
        m.box("enamel", (4.42, 7.39, z), (5.28, 7.48, z+.12), t)
    glazing(m, t @ place(6, 0, .8), 3, flower=True)
    glazing(m, t @ place(0, 7, .8, pi/2), 2, flower=True)
    m.box("enamel", (6.11, -2.56, 5.27), (6.44, 2.56, 6.14), t)
    for y in (-1.82, -.63, .58):
        m.box("ivory", (6.42, y, 5.58), (6.48, y+.76, 5.74), t)
    for y in (-4.79, 4.79):
        m.box("zinc", (6.09, y-.3, 4.45), (6.51, y+.3, 5.33), t)
        m.box("lamp", (6.48, y-.15, 4.61), (6.55, y+.15, 5.15), t)
    for side in (-1, 1):
        m.box(colour, (5.84, side*6.6-.26, 0), (6.4, side*6.6+.26, 6.6), t)
    m.box("teak", (-6, -7.1, .18), (6.15, 7.1, .73), t)
    roof(m, t @ place(z=6.7), 7.34, 8.4, 3.8, colour)
    for i in range(-6, 7):
        m.beam("ivory" if i%2 else colour, (6, i, 5.92), (9.22, i, 5.06), 1, t, depth=.23)
        m.box("ivory" if i%2 else colour, (9.04, i-.5, 4.52), (9.27, i+.5, 5.08), t)
    for side in (-1, 1):
        m.frustum("bronze", (8.96, side*6.17), .03, 5.19, .16, .12, 14, t)
        m.beam("ivory", (8.95, side*6.17, 3.84), (6.14, side*6.17, 5.88), .14, t)
    m.box("teak", (6.02, -2.45, .61), (7.16, 2.45, .98), t)
    for y in (-2.11, 2.11):
        m.box("bronze", (6.46, y-.16, .03), (6.75, y+.16, .62), t)
    def ring(angle):
        return 5.03+.91*cos(angle), 10.59, 5.06+.91*sin(angle)

    for i in range(24):
        a, b = i*tau/24, (i+1)*tau/24
        m.beam("ivory" if i%6 < 3 else "coral", ring(a), ring(b), .33)
    if tier in (0, 2, 4):
        for x, y, angle in ((1.2, -5.9, .13), (3.6, -6.53, -.23)):
            crate = place(x, y, 3.46, angle)
            for j in range(5):
                m.box("wood", (-1.06, -1.04, j*.4), (1.06, 1.04, j*.4+.36), crate)
            m.beam("deck", (1.07, -.85, .15), (1.07, .85, 1.84), .24, crate)
    else:
        m.box("teak", (1, -7.65, 3.85), (5.14, -6.75, 4.27))
        m.box(colour, (1, -7.8, 4.75), (5.14, -7.49, 5.54))
        for x in (1.3, 4.85):
            m.box("ivory", (x-.12, -7.58, 3.46), (x+.12, -7.28, 5.47))
    m.frustum("ivory", (15, -7), 3.46, 13.6, .22, .14, 24)
    m.frustum("gold", (15, -7), 13.6, 14.03, .28, .2, 24)

    def flag(u, v):
        return (15 - 5.8*u, -7 + .53*sin(u*tau), 13.36 - .58*u - v*3*(1-u))

    for i in range(18):
        a, b = i/18, (i+1)/18
        m.solid("coral" if i < 6 else "ivory", [flag(a, 0), flag(a, 1), flag(b, 1), flag(b, 0)],
                [(0, 1, 2), (0, 2, 3)] if i < 17 else [(0, 1, 2)])


def render(index: int, path: Path, w: int, h: int):
    scene = sprite_scene(64, 32, 16)
    airport = index < 6
    scene.render.threads = 7 if airport else 4
    cycles = getattr(scene, "cycles")
    pier = 8 <= index < 14
    cycles.samples = 80
    cycles.adaptive_threshold = .055 if pier else .043
    cycles.max_bounces = 6
    if airport:
        cycles.samples = 112
        cycles.adaptive_threshold = .032
        cycles.max_bounces = 7
    scene.render.resolution_x, scene.render.resolution_y = w, h
    paints()
    if airport or index >= 16:
        terminal_finishes()
    else:
        waterfront_finishes()
    m = Model()
    if index < 5:
        terminal(m, index)
    elif index == 5:
        hub(m)
    elif index == 6:
        surf(m)
    elif index < 14:
        jetty(m, index-8)
    elif index < 16:
        signal_tower(m, 18 if index == 15 else 12, radar=index == 15)
    else:
        freestanding_control(m, index - 16)
    rounded = ({"bronze", "deck", "ivory", "paving", "teak", "wood", "zinc", "enamel"} if pier else
               {key for key in m.parts if not key.startswith("blade")})
    objects = m.finish({key: 0.065 for key in m.parts if key in rounded})
    graph = bpy.context.evaluated_depsgraph_get()
    camera = scene.camera
    assert camera and isinstance(camera.data, bpy.types.Camera)
    transform = camera.matrix_world.inverted()
    coords = []
    for obj in objects.values():
        mesh = obj.evaluated_get(graph).data
        assert isinstance(mesh, bpy.types.Mesh)
        coords.extend(transform @ v.co for v in mesh.vertices)
    left, right = min(p.x for p in coords), max(p.x for p in coords)
    bottom, top = min(p.y for p in coords), max(p.y for p in coords)
    span = max(right - left, (top - bottom) * w / h) * 1.05
    # Match the width-based framing calculation for portrait tower cells, too.
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.ortho_scale = span
    camera.data.shift_x = (left + right) / 2 / span
    camera.data.shift_y = (top + bottom) / 2 / span
    assert (right - left) / span < 1 and (top - bottom) / span < h / w, index
    render_frame(path)


def main():
    render_campsites()
    with TemporaryDirectory(prefix="holiday-transport-") as tmp:
        for name, cols, width, height, models in (
            ("airfield-terminals", 1, 1774, 887, (0, 1)),
            ("airport-terminals", 2, 1800, 1024, (2, 3, 4, 5)),
            ("airfield-towers", 3, 560, 720, (16, 17, 18)),
            ("surf-rental", 1, 1774, 887, (6,)),
            ("port-renders", 4, 2048, 1536, range(8, 16)),
        ):
            paths = []
            for i in models:
                path = Path(tmp) / f"{i}.png"
                render(i, path, width, height)
                paths.append(str(path))
            save_sheet(paths, cols, ROOT / f"art/{name}.webp")


if __name__ == "__main__":
    main()
