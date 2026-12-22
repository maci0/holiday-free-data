"""Render enterprise and park models into a lossless 3×4 transparent atlas."""

import subprocess
import sys
from collections.abc import Callable, Sequence
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commercial_render import palette as dining_palette
from commercial_render import table
from fleet_render import fleet_finish, traffic, vessel, wheel
from garden_render import sprite_scene, umbrella, water
from island_render import elephant, giraffe, lion, power, treatment
from island_render import palette as utility_palette
from landmark_render import (
    IDENTITY,
    ROOT,
    Model,
    material,
    planting,
    render_frame,
    save_sheet,
    sphere,
)
from palm_render import palm, stem
from village_render import palette as village_palette

CELL = 1024
KINDS = (26, 27, 28, 32, 33, 62, 66, 67, 68, 69, 70)
OUTPUT = ROOT / "art/island-enterprises.webp"


def frame(x: float, y: float, z: float = 0, angle: float = 0) -> Matrix:
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(angle, 4, "Z")


def place(builder: Callable[[Model], None], x: float, y: float, z: float = 0,
          angle: float = 0, scale: float = 1) -> None:
    part = Model()
    builder(part)
    transform = frame(x, y, z, angle) @ Matrix.Diagonal((scale, scale, scale, 1))
    for obj in part.finish({}).values():
        obj.matrix_world = transform


def palette() -> None:
    village_palette()
    dining_palette()
    utility_palette()
    fleet_finish()
    for name, color in (
        ("courtstone", "#d8be93"), ("road", "#515a5c"), ("white", "#fff3d9"),
        ("citrine", "#fbc234"), ("papaya", "#ec4b2f"), ("surfblue", "#008cb0"),
        ("tropic", "#086354"), ("night", "#173d4c"), ("petrol", "#306e80"),
        ("fern", "#477a32"), ("thorn", "#77932c"), ("shade", "#36512d"),
        ("turf", "#669841"), ("canvas-red", "#d82c36"), ("pooltile", "#39d1dd"),
        ("sandbank", "#d7ac6f"), ("rubble", "#a08970"), ("orchid", "#d74d97"),
    ):
        material(name, color, rough=.44, grain=2.7, vary=.24)
    for name, color, shimmer in (
        ("lagoon-water", "#058eac", .40), ("slide-water", "#22bbd5", .53),
        ("pond-water", "#528454", .28),
    ):
        water(name, color, shimmer)


def plot(m: Model, radius: float, surface: str) -> None:
    corners = [(radius-2.4, -radius), (radius, -radius+2.4), (radius, radius-2.4),
               (radius-2.4, radius), (2.4-radius, radius), (-radius, radius-2.4),
               (-radius, 2.4-radius), (2.4-radius, -radius)]
    m.prism("bedrock", corners, -1.5, -.32)
    m.prism("coping", corners, -.48, -.22)
    m.prism(surface, [(x*.987, y*.987) for x, y in corners], -.28, 0)
    for i in range(-int(radius)+4, int(radius)-2, 3):
        for sign in (-1, 1):
            m.box("courtstone", (sign*(radius-.51)-.3, i-.04, -.27),
                  (sign*(radius-.51)+.3, i+2.85, .13))
            m.box("courtstone", (i-.04, sign*(radius-.51)-.3, -.27),
                  (i+2.85, sign*(radius-.51)+.3, .13))


def glazing(m: Model, x: float, y: float, z: float, span: float, height: float,
            bays: int, trim: str, turn: Matrix = IDENTITY, *, pane: str = "glass") -> None:
    m.box(trim, (x-.3, y-span/2-.28, z-.17), (x+.3, y+span/2+.28, z+height+.21), turn)
    step = span/bays
    for i in range(bays):
        start = y-span/2+i*step
        m.box(pane, (x+.29, start+.09, z), (x+.38, start+step-.09, z+height), turn)
        m.box("sky", (x+.38, start+.13, z+height*.84), (x+.40, start+step-.13, z+height*.87), turn)
        m.box(trim, (x+.4, start+.04, z+height*.27), (x+.52, start+step-.04, z+height*.31), turn)
    m.box("coping", (x-.27, y-span/2-.5, z-.37), (x+.62, y+span/2+.5, z-.12), turn)


def hip_roof(m: Model, x: float, y: float, half_x: float, half_y: float, z: float,
             rise: float, paint: str) -> None:
    m.taper(paint, (x-half_x, y-half_y, z), (x+half_x, y+half_y, z+rise), (.12, .48))
    for turn in (frame(x, y), frame(x, y, angle=pi)):
        for j in range(round(half_y*1.5)+1):
            v = -half_y + 2*half_y*j/round(half_y*1.5)
            m.beam(paint, (half_x+.045, v, z+.03), (.12*half_x, v*.48, z+rise+.07), .17, turn)
    for turn in (frame(x, y, angle=pi/2), frame(x, y, angle=-pi/2)):
        for j in range(round(half_x*1.5)+1):
            v = -half_x + 2*half_x*j/round(half_x*1.5)
            m.beam(paint, (half_y+.045, v, z+.03), (.48*half_y, v*.12, z+rise+.07), .16, turn)
    m.beam(paint, (x, y-half_y*.53, z+rise+.09), (x, y+half_y*.53, z+rise+.09), .52)


def palm_at(m: Model, x: float, y: float, height: float, seed: int) -> None:
    palm(m, Random(seed), Vector((x, y, 0)), height, .09 if seed%2 else -.1, height*.41, seed%3 == 0)


def deck(m: Model, x: float, y: float, dx: float, dy: float, z: float = .2) -> None:
    for i in range(round(dy)):
        py = y-dy/2+i
        m.box("deck", (x-dx/2, py, z-.25), (x+dx/2, py+.92, z))
    m.box("teak", (x-dx/2, y-dy/2, z-.4), (x+dx/2, y+dy/2, z-.23))


def jeep(m: Model, color: str) -> None:
    m.box("graphite", (-5.7, -2.55, .87), (5.72, 2.55, 1.77))
    m.taper(color, (-5.5, -2.41, 1.47), (5.42, 2.41, 2.77), (.99, .94))
    m.taper(color, (1.52, -2.22, 2.73), (5.53, 2.22, 3.39), (.95, .87))
    m.box("graphite", (-4.88, -1.83, 2.77), (.72, 1.83, 3.71))
    for y in (-2.26, 2.26):
        for x in (-3.8, 3.62):
            wheel(m, x, y, 1.51, 1.49)
            m.box("graphite", (x-1.65, y-.47, 2.85), (x+1.65, y+.47, 3.13))
        m.beam("graphite", (-4.45, y*.89, 3), (-3.89, y*.91, 5.19), .22)
        m.beam("graphite", (1.49, y*.92, 3.21), (.84, y*.91, 5.17), .23)
        m.beam("graphite", (-3.9, y*.91, 5.19), (.84, y*.91, 5.17), .24)
        m.box("bronze", (-2.8, y*.61-.43, 3.66), (-1.65, y*.61+.43, 4.57))
    m.box("pane", (.93, -2.06, 3.71), (1.11, 2.06, 5.09))
    m.box("canvas", (-4.27, -2.22, 5.17), (.98, 2.22, 5.38))
    m.box("chrome", (5.46, -2.54, 1.43), (5.89, 2.54, 1.77))
    for j in range(-3, 4):
        m.box("graphite", (5.51, j*.32-.12, 2.14), (5.67, j*.32+.12, 3.04))
    for y in (-1.65, 1.65):
        stem(m, "headlight", Vector((5.51, y, 2.68)), Vector((5.72, y, 2.68)), .41, .41)
    stem(m, "rubber", Vector((-5.65, 0, 3.52)), Vector((-6.29, 0, 3.52)), 1.28, 1.27)
    stem(m, "chrome", Vector((-6.28, 0, 3.52)), Vector((-6.39, 0, 3.52)), .58, .54)


def rental(m: Model, luxury: bool) -> None:
    plot(m, 27, "road" if luxury else "sandbank")
    trim = "surfblue" if luxury else "papaya"
    m.box("white", (-23, -22, 0), (-4, 22, 11.6 if luxury else 10))
    glazing(m, -4, 0, 1.04, 41, 8.1 if luxury else 6.2, 9, "night")
    glazing(m, 22, 14, 1.04, 14, 8.1 if luxury else 6.2, 4, "night", frame(0, 0, angle=pi/2))
    for y in (-21, -10.5, 0, 10.5, 21):
        m.box("white", (2.8, y-.46, .3), (3.7, y+.46, 9.4))
        m.box("night", (2.75, y-.51, .22), (3.75, y+.51, 1.05))
        m.beam("coping", (-4, y, 10), (4, y, 9.4), .52)
        m.box("white", (4.8, y-.065, .03), (23.3, y+.065, .07))
    m.box("courtstone", (-5, -22, -.05), (4.3, 22, .24))
    if luxury:
        for layer in range(4):
            m.taper(trim if layer in (0, 2) else "white",
                    (-24+.76*layer, -23+.66*layer, 11.4+.6*layer),
                    (5-.6*layer, 23-.66*layer, 12+.6*layer), (.97, .99))
        m.box("night", (-17, -13, 13.82), (-7, 13, 16.02))
        m.box("sky", (-17.4, -13.5, 15.98), (-6.6, 13.5, 16.34))
        for j in range(-12, 13, 3):
            m.beam("white", (-17.4, j, 16.36), (-6.6, j, 16.36), .17)
    else:
        hip_roof(m, -11.5, 0, 13, 23.2, 10, 5.7, trim)
        for y in range(-21, 22, 2):
            m.beam("ivory" if y%4 == 1 else "citrine", (-4.1, y, 9.8), (4, y, 9.08), 1.96, depth=.24)
        m.box("teak", (3.5, -22.7, 8.38), (4.18, 22.7, 9.11))
    for i, y in enumerate((-15.6, -5.2, 5.2, 15.6)):
        if luxury:
            place(lambda part, tier=(0, 1, 4, 5)[i]: traffic(part, tier),
                  13.5, y, angle=(-1)**i*.16, scale=1.26)
        else:
            place(lambda part, color=("papaya", "citrine", "tropic", "surfblue")[i]: jeep(part, color),
                  13.5, y, angle=(-1)**i*.14, scale=1.26)
        m.box("ivory", (21.65, y-2.75, 0), (22.12, y+2.75, .35))
        m.frustum("gold", (23.4, y-3.8), 0, 1.25, .24, .22, 12)
    for y in (-15.6, -5.2, 5.2, 15.6):
        for stripe in (-.32, .32):
            m.box(trim, (22.25, y+stripe-.07, .03), (24.3, y+stripe+.07, .07))
        m.box("night", (3.92, y-.49, .24), (4.48, y+.49, 1.27))
        m.box("chrome", (4.48, y-.38, .62), (4.55, y+.38, 1.19))
        m.box(trim, (4.54, y-.22, .79), (4.59, y+.22, 1.05))
    if luxury:
        m.frustum("night", (-7.8, 0), 13.6, 18.7, 4.7, 3.84, 8)
        m.frustum("orchid", (-7.8, 0), 16.45, 18.26, 4.28, 4, 8)
        for z in (16.45, 18.27):
            m.frustum("white", (-7.8, 0), z, z+.19, 4.2, 4.1, 8)
        m.frustum("chrome", (-7.8, 0), 18.7, 19.2, 3.83, 3.36, 8)
    else:
        for x, y in ((-19, 23.8), (1.4, 23.8)):
            m.frustum("papaya", (x, y), 0, .68, 1.42, 1.32, 12)
            m.frustum("fern", (x, y), .67, .75, 1.25, 1.19, 12)
    for i, x in enumerate((-20, .8, 19.5)):
        palm_at(m, x, 23, 10+2*i, 50+i)
    m.box("night", (3.54, -8.8, 9.2), (4.1, 8.8, 11.35))
    for x, y, sign in ((4.17, -6.2, -1), (4.17, 6.2, 1)):
        for j in range(3):
            m.beam("citrine" if luxury else "ivory", (x, y+sign*j*1.32, 9.72),
                   (x, y+sign*(j*1.32+.81), 10.91), .23)


def depot(m: Model) -> None:
    plot(m, 27, "road")
    m.box("night", (-22, -20, .13), (-.5, 20, 1.16))
    m.box("tropic", (-22, -20, 1), (-1.4, 20, 10.2))
    for y in (-18, -5.9, 5.9, 18):
        m.box("white", (-2.5, y-.64, .4), (2.7, y+.64, 12.4))
    m.taper("tropic", (-23.3, -21.6, 11.95), (3.5, 21.6, 15.2), (.84, .94))
    for y in range(-20, 21):
        m.beam("fern", (-21.3, y, 15.2), (1.32, y, 15.2), .19)
    for y in (-12, 0, 12):
        m.box("night", (-1.41, y-4.75, .95), (-1.24, y+4.75, 9.6))
        for z in (7.2, 7.8, 8.4, 9):
            m.box("chrome", (-1.23, y-4.72, z), (-1.12, y+4.72, z+.25))
    rng = Random(28)
    for name, color in (
        ("tipped-earth", "#715543"), ("tipped-gravel", "#91816c"), ("tipped-shadow", "#524539"),
    ):
        material(name, color, grain=4.2, vary=.52, rough=.94)
    rings, sectors = 8, 32

    def mound(radius: float, angle: float) -> tuple[float, float, float]:
        irregularity = 1 + .09*sin(angle*3+.6) + .05*cos(angle*7)
        x = 12.0 + 13.3*radius*irregularity*cos(angle) - 2.0*(1-radius)
        y = -4.9 + 18.2*radius*irregularity*sin(angle) + 2.9*(1-radius)
        z = .04 + 12.4*(1-radius)**.71
        z += (sin(angle*5+radius*13)*.72 + cos(angle*8-radius*9)*.42)*sin(pi*radius)
        return x, y, z

    ring = [(mound(k/rings, tau*i/sectors)) for k in range(1, rings+1) for i in range(sectors)]
    for k in range(rings):
        for i in range(sectors):
            nxt = (i+1) % sectors
            x, y = k*sectors+i, k*sectors+nxt
            points = (mound(0, 0), ring[x], ring[y]) if not k else (
                ring[x-sectors], ring[x], ring[y], ring[y-sectors])
            mat = rng.choices(("tipped-earth", "tipped-gravel", "tipped-shadow"), (8, 3, 1))[0]
            m.solid(mat, points, (tuple(range(len(points))),))
    for i in range(91):
        radius, azimuth = rng.uniform(.09,.93), rng.uniform(0,tau)
        x, y, z = mound(radius, azimuth)
        size = rng.uniform(.36,1.26)
        item = frame(x, y, z-.18, rng.uniform(0,tau))
        material_name = rng.choice(("coping", "rubble", "tipped-shadow", "white", "deck",
                                    "surfblue", "tropic", "papaya", "citrine"))
        m.taper(material_name, (-size, -.55*size, 0), (.74*size, .69*size, rng.uniform(.24, .76)),
                (.78, .84), item)
        if i % 11 == 0:
            m.beam("chrome", (-size, -.38*size, .16), (size, .20*size, .70), .20, item)

    # One separate skip keeps the recycling role readable beside the transfer pile.
    y = 17.9
    m.box("surfblue", (9, y-4.15, .35), (23, y+4.15, 1.72))
    for side in (-1, 1):
        m.box("surfblue", (8.96, y+side*4.12-.22, 1.61), (23.1, y+side*4.12+.22, 4.81))
    m.box("surfblue", (22.68, y-4.1, 1.67), (23.14, y+4.1, 4.84))
    for _ in range(18):
        x, v = rng.uniform(10, 22), y+rng.uniform(-3.3, 3.3)
        item = frame(x, v, 1.7, rng.uniform(0, tau))
        m.taper("coping", (-.66, -.50, 0), (.68, .64, rng.uniform(.58, 2.5)), (.70, .80), item)
    for x in (9.5, 12.7, 15.9, 19.1, 22.6):
        for side in (-1, 1):
            m.box("petrol", (x-.19, y+side*4.18-.14, 1.6), (x+.19, y+side*4.18+.14, 4.95))
    for y_mark in (-19, 18):
        for i in range(9):
            x = -1.4+i*.59
            m.beam("citrine", (x, y_mark-.41, .06), (x+.36, y_mark+.41, .06), .23, depth=.05)
    m.beam("white", (23.18, y-3.4, 3.45), (23.18, y+3.4, 3.45), .30)
    for angle in (0, tau/3, 2*tau/3):
        turn = frame(-8, 0, 15.25, angle)
        m.solid("white", [(3.3, -5.9, 0), (5.1, -4.75, 0), (5.4, -.62, 0),
                          (7.1, -.64, 0), (4.5, 2.22, 0), (1.85, -.6, 0), (3.46, -.6, 0)],
                [(0, 1, 2, 6), (2, 3, 4, 5, 6)], turn)
    for x in (-15, -7, 2, 9, 17):
        m.frustum("citrine", (x, 23.8), 0, 2, .29, .27, 12)
    palm_at(m, -22, 23, 10, 28)


def station(m: Model) -> None:
    plot(m, 27, "road")
    place(lambda part: power(part, 4), -7, -1, 0, pi/2, 1.5)
    m.box("switchgear", (-1.5, -20, 0), (17.8, -9, 7.1))
    glazing(m, 17.8, -14.5, 1.2, 9.3, 4.65, 5, "chrome")
    hip_roof(m, 8.15, -14.5, 10.45, 6.2, 7, 4.3, "tropic")
    for y in (1, 10, 20):
        m.box("condenser", (11.1, y-2.8, .3), (19.7, y+2.8, 3.6))
        for i in range(7):
            m.box("switchgear", (11.6+i, y-3.11, .7), (12+i, y+3.11, 3.31))
        for x in (12.2, 17.5):
            m.frustum("ivory", (x, y), 3.6, 6.45, .48, .36, 24)
            m.beam("chrome", (x, y, 6.6), (22.6, y, 7.19), .12)
        m.beam("graphite", (22.6, y, .1), (22.6, y, 8), .55)
    for x, y in ((8.5, .8), (8.5, 10), (8.5, 19.8)):
        for z in (.31, .79, 1.27, 1.75, 2.23):
            m.frustum("clay", (x, y), z, z+.27, .92, .8, 20)
        m.frustum("chrome", (x, y), 2.5, 3.2, .33, .24, 16)
    for y in (1, 10, 20):
        for x in (12.2, 17.5):
            for z in (4.1, 4.7, 5.3, 5.9):
                m.frustum("clay", (x, y), z, z+.13, .65, .64, 16)
    for i in range(-22, 23, 4):
        m.beam("chrome", (25, i, 0), (25, i, 3.25), .27)
    for z in (1.3, 2.67):
        m.beam("chrome", (25, -22, z), (25, 22, z), .17)
    for i in range(-21, 23, 2):
        m.beam("citrine" if i%4 == 1 else "graphite", (24.72, i, .34), (24.72, i+1.12, 1.09), .32)


def sewage(m: Model) -> None:
    plot(m, 27, "courtstone")
    place(lambda part: treatment(part, 6), -6, 0, 0, pi/2, .90)
    for y in (-12, 12):
        m.taper("switchgear", (10, y-7.1, 0), (22.5, y+7.1, 3.85), (.99, 1))
        m.box("lagoon-water", (10.7, y-6.47, 3.85), (21.8, y+6.47, 3.98))
        for x in (11, 21.8):
            m.beam("ivory", (x, y-6.77, 4.24), (x, y+6.77, 4.24), .5)
        for v in (y-6.76, y+6.76):
            m.beam("ivory", (10.72, v, 4.24), (22.28, v, 4.24), .5)
        for v in range(-5, 6, 2):
            for x in (14.2, 18.5):
                sphere(m, "foam", (x+.17*cos(v*3), y+v, 4.04), (.28, .6, .15), IDENTITY)
        for j in range(9):
            v = y-5+j*1.25
            m.beam("chrome", (10.7, v, 4.19), (13.05, v, 4.19), .15)
        for x in (12.06, 20.32):
            for v in (y-6.48, y+6.48):
                m.frustum("ivory", (x, v), 4.34, 5.3, .11, .10, 10)
        m.beam("citrine", (12.06, y+6.48, 5.24), (20.32, y+6.48, 5.24), .15)
    for x in (-21, 4, 23.5):
        m.beam("surfblue", (x, -24, 2.2), (x, 24, 2.2), .69)
        for y in range(-22, 23, 8):
            m.box("graphite", (x-.5, y-.25, .4), (x+.5, y+.25, 2.4))
    m.box("white", (8.9, -3.8, .07), (20.8, 3.8, 4.65))
    glazing(m, 20.8, 0, 1.06, 6.9, 2.43, 3, "night")
    hip_roof(m, 14.85, 0, 6.72, 4.5, 4.57, 2.68, "surfblue")
    for x in (-18, -10, 5):
        planting(m, x, 24.1, 1.7, .03)


def dining(m: Model) -> None:
    plot(m, 27, "courtstone")
    m.taper("sandstone", (-23, -21, .15), (1.3, 21, 15), (.98, .99))
    for y in (-14, 0, 14):
        glazing(m, 1.17, y, 1.85, 11.6, 9.16, 4, "teak")
        glazing(m, 20.8, y, 2.1, 9.1, 8.85, 3, "teak", frame(0, 0, angle=pi/2))
        for i in range(13):
            stripe = y+(i-6)*.86
            m.beam("ivory" if i%2 else "canvas-red", (1.28, stripe, 10.8), (7.98, stripe, 8.57),
                   .88, depth=.26)
            m.box("ivory" if i%2 else "canvas-red",
                  (7.84, stripe-.435, 7.78), (8.14, stripe+.435, 8.68))
    hip_roof(m, -10.9, 0, 13.8, 22.7, 15.01, 5.5, "coping")
    hip_roof(m, -5.7, 0, 8.8, 9.3, 19.55, 8.8, "clay")
    m.frustum("gold", (-5.7, 0), 28.28, 30.25, .35, .085, 24)
    for y in (-20.5, -7.4, 7.4, 20.5):
        m.frustum("white", (7.75, y), .7, 8.78, .58, .44, 24)
        for z in (.73, 1.17, 7.98):
            m.frustum("coping", (7.75, y), z, z+.4, .73, .65, 24)
    for y in (-20.7, -7.1, 7.1, 20.7):
        m.box("ivory", (1.25, y-.56, .3), (1.9, y+.56, 14.88))
        for z in (.36, 1.02, 13.5, 14.2):
            m.box("white", (1.21, y-.72, z), (2, y+.72, z+.33))
    for z in (1.28, 13.7, 14.75):
        m.box("ivory", (1.25, -21.35, z), (1.91, 21.35, z+.35))
    for y in (-20, 20):
        m.beam("gold", (1.6, y, 14.82), (1.6, y, 18.2), .18)
        m.box("citrine", (1.5, y, 17), (1.7, y+1.52, 18.03))
    deck(m, 13.9, 0, 24, 46, .69)
    for x, y in ((13, -14), (20, -6), (13, 1), (20, 10), (13, 17)):
        place(lambda part: table(part, 0, 0), x, y, .72, .35, 1.05)
        umbrella(m, x, y, "canvas-red", 1.72)
    for y in (-23, 23):
        for x in (2.6, 15, 23):
            planting(m, x, y, 1.9, .42)
        palm_at(m, -7, y, 11, 62+int(y))
    for y in (-16, 16):
        m.box("clay", (-19, y-.78, 18.4), (-16.7, y+.78, 26.4))
        m.box("coping", (-19.25, y-1, 26.2), (-16.45, y+1, 26.74))


def lagoon(m: Model, x: float, y: float, dx: float, dy: float, paint: str,
           rim: str = "white") -> None:
    for mat, scale, z, top in ((rim, 1.06, .02, .61), ("pooltile", 1.025, .61, .70),
                               (paint, 1, .70, .74)):
        outline = []
        for j in range(120):
            a = tau*j/120
            r = scale*(1 + .033*cos(a*3) + .045*sin(a*2))
            outline.append((x+dx*r*cos(a), y+dy*r*sin(a)))
        m.prism(mat, outline, z, top)


def pavilion(m: Model, x: float, y: float, size: float, height: float, roof: str) -> None:
    deck(m, x, y, 2*size, 2*size, .63)
    for u in (-.78, .78):
        for v in (-.78, .78):
            m.frustum("teak", (x+u*size, y+v*size), .65, height, .36, .27, 16)
            m.frustum("gold", (x+u*size, y+v*size), height-1.5, height-1.25, .41, .41, 16)
    hip_roof(m, x, y, size*1.15, size*1.15, height, size*.49, roof)


def marine_club(m: Model) -> None:
    plot(m, 39, "turf")
    lagoon(m, 9, 5.5, 25, 28, "lagoon-water")
    for j in range(35):
        a = tau*j/35
        x, y = 9+28*cos(a), 5.5+30.3*sin(a)
        if abs(x) < 36 and abs(y) < 36 and x > -12:
            m.taper("sandbank", (x-.74, y-.58, .02), (x+.74, y+.58, .15), (.88, .93))
    for y in (-15, 4, 24):
        for x in (-10.2, -5.2, -.2, 4.8):
            m.frustum("chrome", (x, y-1.17), 1.1, 1.35, .25, .22, 12)
            m.beam("chrome", (x-.38, y-1.17, 1.32), (x+.38, y-1.17, 1.32), .14)
    for i in range(16):
        y = -21+i*3.6
        m.box("deck", (-20.5, y, .71), (-12.1, y+3.5, .94))
    for y in (-15, 4, 24):
        deck(m, -3, y, 24, 4, 1.1)
        for n in range(6):
            m.frustum("teak", (-12.1+n*4.11, y+2.12), .39, 2.45, .34, .28, 16)
        m.frustum("ivory", (7.9, y+1.67), .7, 2.6, .36, .28, 16)
    for x, y, variant, turn in ((13, -12, 2, -.49), (16.5, 7, 1, .72), (11, 25.4, 0, .32)):
        place(lambda part, tier=variant: vessel(part, tier), x, y, 1, turn, 1.17)
    m.box("ivory", (-33, -23, .07), (-21, 22, 10))
    for y in (-15, 0, 15):
        glazing(m, -21, y, 1.3, 11.9, 7.6, 4, "surfblue")
        for i in range(9):
            v = y+(i-4)*1.19
            m.beam("ivory" if i%2 else "surfblue", (-20.9, v, 9.48), (-16.1, v, 7.18), 1.2, depth=.25)
    hip_roof(m, -27, 0, 7.65, 24.3, 10, 5.2, "surfblue")
    pavilion(m, -26, 29.5, 5.4, 7.65, "surfblue")
    for i, (x, y) in enumerate(((-29, -29), (31, -27), (-14, 32), (30, 29), (3, -29))):
        palm_at(m, x, y, 10.5+i*.84, 66+i)
    for x, y in ((22, -29), (28, 26), (2, 35)):
        umbrella(m, x, y, "surfblue")
    for j in range(12):
        a = tau*j/12
        x, y = 10+20*cos(a), 8+22*sin(a)
        sphere(m, "ivory" if j%2 else "papaya", (x, y, .91), (.35, .35, .28), IDENTITY)


def jungle_tree(m: Model, x: float, y: float, height: float, radius: float, seed: int) -> None:
    rng = Random(seed)
    root = Vector((x, y, .05))
    crown = Vector((x+rng.uniform(-1, 1), y+rng.uniform(-1, 1), height))
    stem(m, "bark", root, crown, height*.062, height*.034)
    for j in range(5):
        a = j*tau/5+rng.uniform(0, .3)
        tip = crown + Vector((cos(a)*radius*.69, sin(a)*radius*.69, rng.uniform(-1.8, 1.45)))
        stem(m, "bark", root.lerp(crown, .58), tip, .38, .16)
        scale = radius*rng.uniform(.43, .66)
        sphere(m, ("shade", "fern", "thorn")[j%3], tip, (scale*1.27, scale, scale*.68), IDENTITY)
        planting(m, tip.x, tip.y, scale, tip.z-.1)


def jungle_club(m: Model) -> None:
    plot(m, 39, "turf")
    m.prism("courtstone", [(10, -34), (19, -32), (27, -19), (24, -11), (7, -1), (-5, -4), (17, -19)],
            .02, .36)
    for x, y, size, height in ((-10, -7, 12.5, 17), (-21, 17, 8.85, 21.5), (6.6, 18.1, 9.3, 15)):
        floor = height-7
        for u in (-.72, .72):
            for v in (-.72, .72):
                m.beam("teak", (x+u*size, y+v*size, 0), (x+u*size, y+v*size, height+.05), .88)
                m.beam("bark", (x+u*size, y+v*size, floor-4.7), (x, y+v*size, floor-.45), .33)
        deck(m, x, y, size*2, size*2, floor)
        for side_y in (-.88, .88):
            for j in range(7):
                rail_x = x+(j-3)*size*.28
                m.beam("teak", (rail_x, y+size*side_y, floor-.03),
                       (rail_x, y+size*side_y, floor+1.4), .2)
            m.beam("gold", (x-size*.88, y+size*side_y, floor+1.4),
                   (x+size*.88, y+size*side_y, floor+1.4), .2)
        m.box("stucco", (x-size*.82, y-size*.82, floor), (x+size*.82, y+size*.82, height))
        glazing(m, x+size*.82, y, floor+.77, size*1.37, 4.8, 5, "teak")
        glazing(m, y+size*.82, -x, floor+.77, size*1.36, 4.8, 5, "teak", frame(0, 0, angle=pi/2))
        hip_roof(m, x, y, size*1.08, size*1.08, height, size*.56, "straw")
        hip_roof(m, x, y, size*.61, size*.61, height+size*.29, size*.46, "straw")
    for i in range(24):
        u = i/24
        x, y = -9.7-10.9*u, 5.2+2.7*u
        z = 10+4.5*u-2*sin(pi*u)
        cross = frame(x, y, z, -.2)
        m.box("deck", (-.26, -1.7, -.17), (.24, 1.7, .07), cross)
        for s in (-1, 1):
            m.beam("teak", (0, 1.52*s, .03), (0, 1.52*s, 1.48), .12, cross)
            m.beam("gold", (-.29, 1.52*s, 1.47), (.29, 1.52*s, 1.52), .12, cross)
    for i in range(17):
        x, z = 2.4+i*.83, 9.8-i*.53
        m.box("deck", (x-.44, -10.8, z-.12), (x+.44, -5.57, z+.13))
        for y in (-10.77, -5.62):
            m.beam("teak", (x-.46, y, z+1.43), (x+.48, y, z+.94), .14)
    lagoon(m, 22, 14, 9.5, 13, "lagoon-water", "rubble")
    rng = Random(67)
    for i in range(37):
        x, y = rng.uniform(14, 30), rng.uniform(3, 25)
        if ((x-22)/8.7)**2+((y-14)/11.5)**2 < .92:
            m.frustum("leaf", (x, y), .73, .77, rng.uniform(.31, .63), .32, 9)
            if i%3 == 1:
                sphere(m, "orchid", (x, y, .91), (.38, .38, .22), IDENTITY)
    for i, (x, y, h, size) in enumerate(((-30, -27, 16, 6.7), (-14, -30, 18, 6.9),
                                              (24, -29, 14, 7), (-29, 29, 17, 6),
                                              (-10, 31, 21, 6.8), (18, 31, 18, 6.5), (30, 28, 17, 5.7))):
        jungle_tree(m, x, y, h, size, 67+i)
    for i, (x, y) in enumerate(((4, -24), (28, 1), (9, 30))):
        palm_at(m, x, y, 11.3, 81+i)


def mall(m: Model) -> None:
    plot(m, 39, "courtstone")
    material("mall-pane", "#4286a1", rough=.22, metal=.22, glow=.16, grain=1.35)
    for x, y, w, color in ((-13.3, -15.8, 18, "papaya"), (-12.6, 17, 16, "surfblue")):
        m.taper("white", (x-w/2, y-13.5, .05), (x+w/2, y+13.5, 16.5), (1, .99))
        m.box(color, (x-w/2-1.1, y-14.7, 14.1), (x+w/2+1.1, y+14.7, 17.15))
        m.box("petrol", (x-w/2-.22, y-13.55, 17.17), (x+w/2+.22, y+13.55, 17.5))
        for j in range(7):
            r = (j-3)*3.53
            m.box("coping", (x-w/2, y+r-.18, 17.46), (x+w/2, y+r+.18, 17.62))
            for z in (2, 8):
                glazing(m, x+w/2, y+r, z, 2.95, 4.25, 2, color, pane="mall-pane")
        for j in range(8):
            r = (j-3.5)*3.53
            m.box("gold", (x+w/2+.3, y+r-.14, 1.5), (x+w/2+.78, y+r+.14, 14.21))
            m.box(color, (x+w/2+.24, y+r-.32, .3), (x+w/2+.81, y+r+.32, 1.55))
        for z in (.64, 7.1, 13):
            m.box("petrol", (x+w/2, y-13.5, z), (x+w/2+.43, y+13.5, z+.31))
        for d in (-1, 1):
            m.box("white", (x+w/2+.1, y+14.45*d-.2, 0), (x+w/2+.72, y+14.45*d+.2, 16.4))
        for u in (-1, 1):
            m.box("chrome", (x-5, y+u*7.4-1.05, 17.5), (x+4, y+u*7.4+1.05, 18.35))
    for i in range(34):
        y = -10.7+i*.64
        slope = 7.38*cos((y+.13)*pi/22.2)
        rise = 7.38*cos((y+.77)*pi/22.2)
        m.solid("mall-pane", [(-28, y, 16.37+slope), (12.7, y, 16.37+slope),
                              (12.7, y+.64, 16.37+rise), (-28, y+.64, 16.37+rise)], [(0, 1, 2, 3)])
        for j in range(12):
            x = -28+j*3.38
            m.solid("sky" if (i+j)%5 else "mall-pane",
                    [(x, y, 16.5+slope), (x+3.35, y, 16.5+slope), (x+3.35, y+.63, 16.5+rise),
                     (x, y+.63, 16.5+rise)], [(0, 1, 2, 3)])
            if j%3 == 0:
                m.beam("chrome", (x, y, 16.59+slope), (x, y+.64, 16.59+rise), .16)
        if i%4 == 0:
            m.beam("white", (-28, y, 16.63+slope), (12.7, y, 16.63+slope), .20)
        m.beam("white", (12.7, y, 16.59+slope), (12.7, y+.64, 16.59+rise), .43)
        if i%4 == 0:
            m.beam("chrome", (12.63, y, 1), (12.63, y, 16.59+slope), .19)
    glazing(m, 12.58, 0, 1.1, 19.7, 14.9, 10, "petrol")
    m.box("petrol", (12.72, -8.8, 4.9), (18.5, 8.8, 5.29))
    for j in range(4):
        m.box("white", (12.5, -8, .16), (18.5-j*1.13, 8, .27+j*.24))
    lagoon(m, 24, 6.5, 8.9, 5.82, "slide-water")
    for y in (-25, 23.2):
        for x in (17.5, 27.3):
            umbrella(m, x, y, "papaya" if y < 0 else "surfblue")
        for x in (12.3, 33):
            palm_at(m, x, y, 11.6, 68+int(x+y))
    for x, y in ((33, 11), (33, -11), (5.7, 33), (2, -33)):
        planting(m, x, y, 2.6, .12)


def fence(m: Model, outline: Sequence[tuple[float, float]], height: float, mat: str = "teak") -> None:
    for a, b in zip(outline, (*outline[1:], outline[0]), strict=True):
        length = ((b[0]-a[0])**2+(b[1]-a[1])**2)**.5
        count = max(1, round(length/2.75))
        for i in range(count):
            u = i/count
            x, y = a[0]*(1-u)+b[0]*u, a[1]*(1-u)+b[1]*u
            m.beam(mat, (x, y, .04), (x, y, height), .3)
        for z in (height*.45, height*.83):
            m.beam(mat, (*a, z), (*b, z), .16)


def zoo(m: Model) -> None:
    plot(m, 39, "turf")
    main = [(-35, -33), (-5, -33), (4, -18), (4, 5), (-7, 10), (-33, 4), (-36, -13)]
    lion_pad = [(7, -30), (32, -32), (35, -5), (25, 3), (7, -1)]
    giraffe_pad = [(-33, 12), (-8, 12), (6, 21), (6, 35), (-30, 35), (-35, 26)]
    for outline, ground, height in ((main, "sandbank", 3.1), (lion_pad, "rubble", 5.4),
                                     (giraffe_pad, "sandbank", 3.62)):
        m.prism(ground, outline, .02, .16)
        fence(m, outline, height)
    lagoon(m, -22, -10, 10.8, 6.4, "pond-water", "rubble")
    lagoon(m, -21.5, 26.5, 5.9, 4.6, "pond-water", "sandbank")
    place(lambda part: elephant(part, .23), -13, -21, .2, .26, 1.15)
    place(lambda part: elephant(part, -.47), -23, .1, .2, -.1, .62)
    place(lambda part: giraffe(part, .2), -14, 20, .21, .32, 1.02)
    place(lambda part: giraffe(part, -.45), -29, 21, .21, .55, .68)
    place(lambda part: lion(part, -.45), 19.5, -10.3, .41, -.7, 1.00)
    place(lambda part: lion(part, .23), 26, -22.3, .41, -.52, .66)
    pavilion(m, 22, 19, 8, 10.8, "papaya")
    for x, y, height in ((-9, -28, 2.85), (-11, 28, 10.3), (28, -10, 4.29)):
        m.frustum("bark", (x, y), .21, height, .36, .3, 12)
        m.beam("teak", (x-.94, y, height), (x+.94, y, height), .24)
        for j in range(5):
            v = (j-2)*.31
            m.beam("straw", (x+v, y-.24, height-.63), (x+v, y-.24, height+.27), .16)
    for x, y in ((9, 8.5), (13.4, 9.6), (20.7, 10.4)):
        m.box("teak", (x-.95, y-.39, .47), (x+.95, y+.39, .66))
        for u in (-.62, .62):
            m.beam("graphite", (x+u, y, .15), (x+u, y, .49), .18)
    for y in (11.5, 26.5):
        for x in (15, 29):
            planting(m, x, y, 1.75, .16)
    for y in (13.6, 24.4):
        m.beam("teak", (30.6, y, .1), (30.6, y, 7.9), .71)
    m.box("teak", (30.26, 13.3, 7), (31.05, 24.75, 8.33))
    for j in range(4):
        m.box("coping", (29.6, 15.1, .1), (34.7-j*.9, 22.9, .22+j*.2))
    rng = Random(69)
    for i in range(74):
        x, y = rng.uniform(-34, 33), rng.uniform(-34, 35)
        if (y > 6 and x > 1) or min(abs(x+35), abs(y-34), abs(y+33)) < 3:
            r = rng.uniform(.31, 1.15)
            m.taper("rubble" if i%2 else "fern", (x-r, y-r, .16),
                    (x+r, y+r, .16+r*(.5+rng.random())), (.64, .51))
    for i, (x, y, h, r) in enumerate(((-30, -28, 12, 5), (-29, 29, 16, 5.8),
                                     (1, 28, 12, 4.3), (24, -27, 8, 4.1),
                                     (-28, 8.7, 15, 6.1))):
        jungle_tree(m, x, y, h, r, 69+i)
    for i, (x, y) in enumerate(((33, 31.6), (33, 5.6), (-2, 32), (1.8, -31))):
        palm_at(m, x, y, 9.2+i, 79+i)
    deck(m, -3, 4.7, 12, 3.05, 1.18)
    deck(m, 8.1, 10.1, 20, 3.05, 1.18)
    for i in (-3, 0, 3):
        m.beam("teak", (i, 6.2, .31), (i, 6.2, 3.05), .29)
    m.beam("teak", (-4, 6.2, 2.91), (4.2, 6.2, 2.91), .21)


def flume(m: Model, x: float, y: float, height: float, radius: float, orient: float, color: str) -> None:
    def path(u: float) -> Vector:
        a = orient+pi*2.68*u
        return Vector((x+radius*cos(a)+u*5.6, y+radius*sin(a)+u*4.7, 1.7+height*(1-u)))

    def section(u: float, a: float, r: float) -> Vector:
        center = path(u)
        tangent = path(u+.001)-path(u-.001)
        side = Vector((-tangent.y, tangent.x, 0)).normalized()
        cross = tangent.cross(side)
        assert isinstance(cross, Vector)
        normal = cross.normalized()
        return center + r*(side*cos(a)+normal*sin(a))

    for i in range(96):
        u, v = i/96, (i+1)/96
        for j in range(18):
            a, b = -pi*j/18, -pi*(j+1)/18
            m.solid(color if i//12%2 == 0 else "citrine",
                    [section(u, a, 1.85), section(v, a, 1.85), section(v, b, 1.85),
                     section(u, b, 1.85)], [(0, 1, 2, 3)], smooth=True)
        m.solid("slide-water", [section(u, -1.89, 1.78), section(v, -1.89, 1.78),
                                  section(v, -1.25, 1.78), section(u, -1.25, 1.78)], [(0, 1, 2, 3)], smooth=True)
        if i%3 == 0:
            for a in (0, -pi):
                m.beam("white", section(u, a, 1.85), section((i+3)/96, a, 1.85), .13)
    for i in range(1, 9):
        support = path(i/9)
        m.frustum("white", (support.x, support.y), .71, support.z-1.72, .5, .38, 24)
        m.frustum("papaya", (support.x, support.y), .7, 1.42, .67, .58, 24)
    start = path(0)
    deck(m, start.x, start.y-2.2, 4.6, 4.7, start.z-.91)
    for x_offset in (-2.2, 2.2):
        tx, ty = start.x+x_offset, start.y-3.8
        m.beam("white", (tx, ty, .24), (tx, ty, start.z+1), .54)
        for n in range(14):
            z = 1.03+n*(start.z-.4)/14
            m.beam("citrine", (tx-.36, ty, z), (tx+.36, ty, z), .15)


def waterpark(m: Model) -> None:
    plot(m, 39, "turf")
    lagoon(m, 8.6, 1, 26.58, 27.9, "slide-water")
    lagoon(m, -25.9, 18.3, 10.68, 15, "lagoon-water")
    lagoon(m, -21.3, -25.3, 12.8, 9.8, "lagoon-water")
    flume(m, -12, -10, 30.9, 9.7, 2.64, "papaya")
    flume(m, -4.5, 14.4, 25.1, 10.4, -1.94, "surfblue")
    for x, y in ((26, -13), (25, 15), (-22, -21), (-29, 21)):
        m.beam("chrome", (x, y-1.33, .97), (x, y-1.33, 2.6), .15)
        m.beam("chrome", (x, y+1.33, .97), (x, y+1.33, 2.6), .15)
        for z in (1.7, 2.6):
            m.beam("chrome", (x, y-1.33, z), (x, y+1.33, z), .16)
    for y in (-23.6, 24.8):
        for i in range(6):
            x = 4.5+i*3.21
            m.box("courtstone", (x, y-.71, .03), (x+2.97, y+.71, .13))
    pavilion(m, -28, -5.7, 5.2, 8.7, "surfblue")
    for i in range(9):
        x = 6.7+1.6*i
        m.beam("white", (x, -18.6, .81), (x+.58, -18.18, .91), .16)
    for i, (x, y) in enumerate(((27.6, 12), (15, -5.6), (14, 19), (17, -16), (-23, -22), (-26, 17))):
        for j in range(28):
            angle = tau*j/28
            nxt = angle+tau/28
            rad = 1.12 if i%2 else 1.6
            m.beam("papaya" if i%2 else "citrine", (x+rad*cos(angle), y+rad*sin(angle), .95),
                   (x+rad*cos(nxt), y+rad*sin(nxt), .95), .27)
    for i, (x, y) in enumerate(((29, -25), (31, 24), (0, -32), (19, 32), (-31, 34))):
        palm_at(m, x, y, 10.4+i*.89, 70+i)
    for y in (-17.2, -9.4, 0, 8.4, 15.8):
        umbrella(m, 33.7, y, "papaya" if y < 0 else "citrine")
        m.beam("white", (31.2, y-.51, .39), (35.2, y-.51, .36), .47)
    for x, y in ((12.5, 32.9), (27.1, 31.5), (-10, 33.9), (6.5, -32.7)):
        planting(m, x, y, 1.83, .07)


BUILDERS: dict[int, Callable[[Model], None]] = {
    26: lambda model: rental(model, False), 27: lambda model: rental(model, True),
    28: depot, 32: station, 33: sewage, 62: dining, 66: marine_club, 67: jungle_club, 68: mall,
    69: zoo, 70: waterpark,
}


def render(kind: int, output: Path, *, resolution: int = CELL, samples: int = 48) -> None:
    width = 128 if kind < 66 else 192
    scene = sprite_scene(width, width, width//2)
    scene.render.resolution_x = scene.render.resolution_y = resolution
    scene.render.threads = 4
    cycles = getattr(scene, "cycles")  # noqa: B009
    cycles.samples = samples
    cycles.adaptive_threshold = .042
    palette()
    model = Model()
    BUILDERS[kind](model)
    model.finish({"capstone": .12, "chrome": .05, "white": .095, "citrine": .05, "courtstone": .10,
                  "night": .1, "papaya": .075, "tropic": .075, "surfblue": .075})
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    view_layer.update()
    camera = scene.camera
    assert camera is not None and isinstance(camera.data, bpy.types.Camera)
    view = camera.rotation_euler.to_matrix().transposed().to_4x4()
    left = bottom = float("inf")
    right = top = -float("inf")
    for obj in scene.objects:
        if isinstance(obj.data, bpy.types.Mesh):
            projection = view @ obj.matrix_world
            for vertex in obj.data.vertices:
                pixel = projection @ vertex.co
                left, right = min(left, pixel.x), max(right, pixel.x)
                bottom, top = min(bottom, pixel.y), max(top, pixel.y)
    camera.data.ortho_scale = max(camera.data.ortho_scale, 1.11*max(right-left, top-bottom))
    camera.data.shift_x = (right+left)/(2*camera.data.ortho_scale)
    camera.data.shift_y = (top+bottom)/(2*camera.data.ortho_scale)
    render_frame(output)


def main() -> None:
    assert tuple(BUILDERS) == KINDS
    with TemporaryDirectory(prefix="holiday-enterprises-") as temporary:
        directory = Path(temporary)
        frames = [directory / f"{kind}.png" for kind in KINDS]
        for kind, path in zip(KINDS, frames, strict=True):
            render(kind, path)
        blank = directory / "blank.png"
        subprocess.run(["magick", "-size", f"{CELL}x{CELL}", "xc:none", str(blank)], check=True)
        save_sheet([str(path) for path in (*frames, blank)], 3, OUTPUT)


if __name__ == "__main__":
    main()
