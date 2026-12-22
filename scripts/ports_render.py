"""Render harbor kinds 92–107 into four rows of lossless transparent WebP cells.

    blender -b --factory-startup --python scripts/ports_render.py
"""

import sys
from itertools import pairwise
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene
from landmark_render import (
    ROOT,
    Model,
    lantern,
    material,
    planting,
    render_frame,
    save_sheet,
    weather_surface,
)
from palm_render import palm, palm_materials
from resort_render import awning, flower_box
from transport_render import paints, place, roof, waterfront_finishes

CELL = 1024
DECK = 2.6


def finishes() -> None:
    paints()
    waterfront_finishes()
    palm_materials()
    material("concrete", "#c7b9a0", grain=1.9, rough=.89)
    material("tideline", "#5d655c", grain=2.8, rough=.83, blocks=.9)
    material("jade", "#1b6664", grain=2.1, metal=.28, rough=.46)
    material("vermilion", "#9f4935", grain=1.4, vary=.38, rough=.72)
    material("patina", "#368982", grain=1.6, vary=.38, metal=.28, rough=.53)
    material("port_stone", "#a29276", grain=1.5, blocks=.67)
    material("port_trim", "#ecd6ad", grain=2.4, rough=.78)
    material("port_shutter", "#48766b", grain=2.2, rough=.63)
    material("granite", "#87938d", grain=3.25, vary=.32, rough=.88)
    material("enamel", "#d77b3d", grain=2.1, rough=.43)
    material("signal_blue", "#257c9f", grain=1.9, metal=.16, rough=.46)
    weather_surface("concrete", "#a9957b", .71, .31, .039)
    weather_surface("port_trim", "#b49a70", 1.75, .23, .028)


def timber(m: Model, x: float, y: float, half: float, length: int) -> None:
    for dx in (-half+.65, half-.65):
        m.box("teak", (x+dx-.48, y, .95), (x+dx+.48, y+length, 2.21))
        for dy in range(2, length, 7):
            m.frustum("teak", (x+dx, y+dy), -.45, DECK+1.48, .51, .39, 16)
            m.frustum("ivory", (x+dx, y+dy), DECK+1.13, DECK+1.56, .41, .41, 16)
            m.frustum("zinc", (x+dx, y+dy), .28, .57, .55, .55, 16)
            m.beam("wood", (x+dx, y+dy-1.1, .4), (x+dx, y+dy+2.2, 2.18), .34)
    rng = Random(92)
    for dy in range(length):
        row = y+dy
        joint = x+rng.uniform(-.23, .23)*half
        for left, right in ((x-half, joint-.035), (joint+.035, x+half)):
            m.box(rng.choice(("deck", "deck", "wood")), (left, row+.04, 2.12), (right, row+.98, DECK))
        if dy % 3 == 0:
            for dx in (-half+.6, half-.6):
                m.frustum("bronze", (x+dx, row+.5), DECK-.01, DECK+.043, .077, .077, 8)


def quay(m: Model, half: int, landward: int, edge: int) -> None:
    m.box("tideline", (-half, landward, -.48), (half, edge, .74))
    m.box("concrete", (-half, landward, .69), (half, edge, DECK))
    m.box("coping", (-half-.12, edge-.85, 2.19), (half+.12, edge+.39, DECK+.11))
    for x in range(-half+1, half-1, 3):
        m.box("granite", (x, edge-.8, 1.69), (min(x+2.83, half), edge+.045, 2.19))
        m.box("paving", (x+.48, edge-.54, .84), (x+1.12, edge+.052, 1.16))
    for x in range(-half+2, half, 3):
        m.box("paving", (x-.045, landward+.1, DECK-.023), (x+.045, edge-.83, DECK+.006))
    for y in range(landward+2, edge, 3):
        m.box("paving", (-half+.1, y-.045, DECK-.023), (half-.1, y+.045, DECK+.006))


def ring(m: Model, x: float, y: float, z: float, radius: float, *, life: bool = False) -> None:
    points = [(x+radius*cos(i*tau/24), y, z+radius*sin(i*tau/24)) for i in range(25)]
    for i, (a, b) in enumerate(pairwise(points)):
        mat = ("ivory" if i % 6 < 2 else "coral") if life else "rubber"
        m.beam(mat, a, b, radius*(.25 if life else .49))


def mooring(m: Model, x: float, y: float) -> None:
    m.box("zinc", (x-.61, y-.41, DECK), (x+.61, y+.41, DECK+.15))
    m.frustum("bronze", (x, y), DECK+.13, DECK+1.12, .27, .21, 20)
    m.beam("bronze", (x-.64, y, DECK+1.07), (x+.64, y, DECK+1.07), .36)
    m.box("golden", (x-.56, y-.16, DECK+1.22), (x+.56, y+.16, DECK+1.29))
    for j in range(3):
        radius = 1.03-j*.235
        points = [(x+1.52+radius*cos(i*tau/24), y-.84+radius*sin(i*tau/24), DECK+.11+j*.078)
                  for i in range(25)]
        for a, b in pairwise(points):
            m.beam("rope", a, b, .143)


def ladder(m: Model, x: float, y: float) -> None:
    for dx in (-.77, .77):
        m.beam("jade", (x+dx, y+.4, -.51), (x+dx, y+.4, DECK+1.17), .19)
        m.beam("jade", (x+dx, y+.4, DECK+1.13), (x+dx, y-.64, DECK+1.41), .19)
        m.beam("jade", (x+dx, y-.64, DECK+1.41), (x+dx, y-1.11, DECK), .19)
    for z in (.02, .61, 1.2, 1.79, 2.38):
        m.beam("zinc", (x-.8, y+.4, z), (x+.8, y+.4, z), .17)


def ferry_sign(m: Model, x: float, y: float, z: float, turn: float = pi/2) -> None:
    t = place(x, y, z, turn)
    m.box("ivory", (-.1, -2.63, -1.02), (.12, 2.63, 1.02), t)
    m.box("navy", (.1, -2.49, -.88), (.22, 2.49, .88), t)
    m.solid("ivory", [(.23, -1.71, -.18), (.23, 1.8, -.18), (.23, 1.13, -.65), (.23, -1.13, -.65)],
            [(0, 1, 2, 3)], t)
    m.box("ivory", (.22, -.92, -.16), (.26, 1.01, .38), t)
    m.box("ivory", (.22, -.55, .34), (.26, -.24, .63), t)
    for u in (-.58, 0, .58):
        m.box("navy", (.257, u-.14, .03), (.28, u+.14, .23), t)


def seats(m: Model, x: float, y: float, angle: float) -> None:
    t = place(x, y, DECK, angle)
    for side in (-1, 1):
        m.box("jade", (side*1.91-.18, -.82, 0), (side*1.91+.18, .79, 1.27), t)
        m.beam("jade", (side*1.91, -.74, .8), (side*1.91, -.96, 2.4), .26, t)
    for j in range(3):
        m.box("teak", (-2.61, -.81+.57*j, 1.26), (2.61, -.32+.57*j, 1.49), t)
        m.box("wood", (-2.61, -.96, 1.59+.29*j), (2.61, -.69, 1.84+.29*j), t)


def arched_opening(m: Model, t: Matrix, half_width: float, sill: float, crown: float, *, door: bool = False) -> None:
    rise = half_width*.72
    spring = crown-rise
    angles = [i*pi/16 for i in range(17)]
    glass = [(.19, half_width*cos(a), spring+rise*sin(a)) for a in angles]
    glass += [(.19, -half_width, sill), (.19, half_width, sill)]
    m.solid("jade" if door else "sea", glass, [tuple(range(len(glass)))], t)
    transom = [(.215, y, z) for _, y, z in glass[:len(angles)]]
    m.solid("sky", transom, [tuple(range(len(transom)))], t)
    profile = ((.01, .37), (.26, .37), (.36, .25), (.36, -.09), (.18, -.09))
    arch = [(depth, (half_width+lip)*cos(a), spring+(rise+lip)*sin(a)) for depth, lip in profile for a in angles]
    stride = len(angles)
    m.solid("port_trim", arch, [(i, i+1, i+stride+1, i+stride)
                              for start in range(0, len(arch)-stride, stride) for i in range(start, start+stride-1)], t)
    for side in (-1, 1):
        jamb = side*(half_width+.105)
        m.box("port_trim", (.02, jamb-.21, sill), (.36, jamb+.21, spring+.014), t)
    m.box("port_trim", (.17, -.18, crown-.13), (.42, .18, crown+.47), t)
    m.box("jade", (.20, -.09, sill), (.27, .09, crown), t)
    m.box("jade", (.21, -half_width, spring-.095), (.29, half_width, spring+.095), t)
    if door:
        for side in (-1, 1):
            u = side*half_width/2
            m.box("port_shutter", (.18, u-.28*half_width, sill+.45),
                  (.24, u+.28*half_width, spring-.5), t)
            m.box("golden", (.23, side*.34-.08, spring*.56), (.39, side*.34+.08, spring*.56+.58), t)
        m.box("port_trim", (-.09, -half_width-.48, .17), (.67, half_width+.48, sill+.12), t)
    else:
        m.box("port_trim", (.03, -half_width-.48, sill-.24), (.57, half_width+.48, sill+.05), t)
        m.beam("sky", (.215, -half_width*.76, sill+.42), (.215, -half_width*.25, spring-.18), .15, t)


def landward_wall(m: Model, t: Matrix, half: int, depth: int, eave: float) -> None:
    rear = t @ place(y=-depth+.08, angle=-pi/2)
    edge = half-.35
    m.box("port_stone", (-.06, -edge, .31), (.16, edge, 1.56), rear)
    m.box("port_trim", (.05, -edge, 1.51), (.25, edge, 1.73), rear)
    m.box("port_shutter", (.02, -edge, eave-1.03), (.18, edge, eave-.72), rear)
    m.box("port_trim", (.02, -edge, eave-.75), (.32, edge, eave-.49), rear)
    bays = 2 if half == 7 else 3 if half < 16 else 5
    pitch = (2*half-1.7)/bays
    for index in range(bays):
        offset = (index-(bays-1)/2)*pitch
        door = half >= 13 and index == bays//2
        width = min(2.14, pitch*.26)
        arched_opening(m, rear @ place(y=offset), width, .36 if door else 2.63, eave-1.89, door=door)
        if half >= 9 and not door:
            height = eave-1.86-width*.72-2.68
            for side in (-1, 1):
                u = offset+side*(width+.83)
                m.box("jade", (.01, u-.39, 2.68), (.22, u+.39, 2.68+height), rear)
                for slat in range(5):
                    z = 2.77+slat*height/5
                    m.box("port_shutter", (.20, u-.32, z), (.32, u+.32, z+height*.12), rear)
    for side in (-1, 1):
        u = side*(edge-.34)
        m.box("port_trim", (-.17, u-.31, .33), (.32, u+.31, eave-.47), rear)
        side_wall = t @ place(side*(half-.42), -depth+3, angle=0 if side == 1 else pi)
        m.box("port_stone", (-.36, -1.9, 1.59), (0, 1.9, eave-.47), side_wall)
        arched_opening(m, side_wall, 1.49, 2.32, eave-1.55)


def waiting_room(m: Model, x: float, y: float, half: int, depth: int, eave: float, color: str) -> None:
    t = place(x, y, DECK)
    m.box("marble", (-half, -depth, 0), (half, depth, .32), t)
    m.box("ivory", (-half+.35, -depth+.08, .32), (half-.35, -depth+.48, eave), t)
    m.box("ivory", (-half+.35, -depth, eave-.47), (half-.35, depth, eave), t)
    for dx in (-half+.7, half-.7):
        m.box("mint", (dx-.29, -depth+.39, .32), (dx+.29, depth-.37, 2.23), t)
        m.box("teak", (dx-.41, -depth+.41, 2.19), (dx+.41, depth-.34, 2.35), t)
        for dy in range(-depth+1, depth, 4):
            m.box("ivory", (dx-.29, dy-.28, .25), (dx+.29, dy+.28, eave), t)
            m.beam("ivory", (dx, dy, eave-1.62), (dx, dy+1.18, eave-.25), .19, t)
        for dy in range(-depth+1, depth, 1):
            m.box("jade", (dx-.14, dy-.1, 1.04), (dx+.14, dy+.1, 2.19), t)
    for dx in range(-half+1, half-2, 4):
        m.box("jade", (dx-.18, -depth+.48, .35), (dx+.18, -depth+.73, eave-.3), t)
        m.box("sea", (dx+.18, -depth+.47, 2.75), (dx+2.42, -depth+.55, eave-1.12), t)
        m.box("sky", (dx+.18, -depth+.55, eave-1.55), (dx+2.42, -depth+.61, eave-1.12), t)
        m.box("coping", (dx+.09, -depth+.48, 2.58), (dx+2.52, -depth+.72, 2.75), t)
    for dx in (-half+.7, half-.7):
        m.box("ivory", (dx-.31, depth-.33, .3), (dx+.31, depth+.27, eave+.06), t)
        m.beam("teak", (dx, depth, eave-1.68), (dx*.79, depth, eave-.12), .26, t)
    landward_wall(m, t, half, depth, eave)
    if half >= 16:
        clerestory(m, t @ place(z=eave), half, depth, color)
    else:
        roof(m, t @ place(z=eave), half+1.13, depth+1.18, min(5.8, half*.43), color)
    for dx in (-half+.7, half-.7):
        for dy in (-depth+1, depth-1):
            m.box("port_stone", (dx-.52, dy-.52, .31), (dx+.52, dy+.52, .82), t)
    ferry_sign(m, x, y+depth+1.24, DECK+eave-.39)
    seats(m, x-(half-3), y-depth+1.94, 0)
    seats(m, x+(half-3), y+.37, -pi/2)


def clerestory(m: Model, t: Matrix, half: int, depth: int, color: str) -> None:
    m.taper(color, (-half-1, -depth-1, 0), (half+1, depth+1, 1.83), (.8, .68), t)
    width, length = half*.76, depth*.62
    m.box("port_trim", (-width, -length, 1.39), (width, length, 5.38), t)
    walls = (
        (place(width), length), (place(-width, angle=pi), length),
        (place(y=length, angle=pi/2), width), (place(y=-length, angle=-pi/2), width),
    )
    for tf, span in walls:
        wall = t @ tf
        m.box("jade", (.02, -span, 1.96), (.2, span, 4.92), wall)
        panes = round(span/1.18)
        pitch = 2*span/panes
        for i in range(panes):
            u = -span+i*pitch
            m.box("sea", (.19, u+.18, 2.19), (.25, u+pitch-.18, 4.69), wall)
            m.box("sky", (.25, u+.18, 4.17), (.28, u+pitch-.18, 4.42), wall)
            m.box("port_trim", (.23, u+.04, 1.96), (.38, u+.16, 4.92), wall)
        m.box("zinc", (.21, -span, 3.3), (.31, span, 3.43), wall)
    roof(m, t @ place(z=5.27), width+.79, length+.77, 2.11, color)
    for x in (-width*.45, width*.45):
        m.box("zinc", (x-.72, -.81, 6.16), (x+.72, .81, 7.91), t)
        for y in (-.64, -.31, .02, .35):
            m.box("jade", (x-.6, y, 7.91), (x+.6, y+.095, 8.01), t)


def beacon(m: Model, t: Matrix) -> None:
    for mat, bottom, top, r0, r1 in (
        ("granite", 0, 1.38, 3.34, 3.01),
        ("port_trim", 1.38, 5.24, 2.99, 2.7),
        ("enamel", 5.24, 8.67, 2.7, 2.43),
        ("port_trim", 8.67, 13.48, 2.43, 2.08),
        ("enamel", 13.48, 15.4, 2.08, 1.94),
        ("granite", 15.4, 16.43, 2, 3.13),
        ("port_trim", 16.43, 16.79, 3.13, 3.13),
        ("sea", 16.79, 20.16, 2.01, 2.12),
        ("signal_blue", 20.16, 20.58, 2.79, 2.79),
        ("patina", 20.58, 22.54, 2.76, .29),
        ("bronze", 22.54, 23.29, .17, .12),
    ):
        m.frustum(mat, (0, 0), bottom, top, r0, r1, 16, t)
    for i in range(12):
        edge = t @ place(angle=i*tau/12)
        m.beam("port_trim", (2, 0, 16.79), (2.13, 0, 20.16), .17, edge)
        m.beam("jade", (2.99, 0, 16.79), (2.99, 0, 18.07), .12, edge)
        for z in (17.4, 18.07):
            m.beam("jade", (2.99, 0, z), (2.99*cos(tau/12), 2.99*sin(tau/12), z), .115, edge)
    arched_opening(m, t @ place(y=2.87, angle=pi/2), .68, 1.31, 4.67, door=True)
    for n in range(3):
        face = t @ place(angle=n*pi/2)
        m.box("sea", (2.21, -.41, 9.67), (2.45, .41, 11.04), face)
        m.box("port_trim", (2.24, -.53, 9.47), (2.59, .53, 9.67), face)


def planter(m: Model, x: float, y: float, radius: float) -> None:
    m.frustum("clay", (x, y), DECK, DECK+1.12, radius*.75, radius, 20)
    m.frustum("coping", (x, y), DECK+1.03, DECK+1.22, radius*1.04, radius*1.04, 20)
    planting(m, x, y, radius*.85, DECK+1.18)


def pennant(m: Model, x: float, y: float) -> None:
    m.frustum("ivory", (x, y), DECK, DECK+12, .24, .18, 20)
    m.frustum("gold", (x, y), DECK+11.97, DECK+12.36, .31, .25, 16)
    points = [(x-5.6*u, y+.59*sin(u*tau), DECK+11.83-u*.64-v*2.33*(1-u))
              for u in (i/16 for i in range(16)) for v in (0, 1)]
    for i in range(15):
        m.solid("ivory" if 5 <= i < 8 else "coral", points[2*i:2*i+4], [(0, 1, 3, 2)])
    m.solid("coral", [*points[-2:], (x-5.6, y, DECK+11.19)], [(0, 1, 2)])


def landing(m: Model) -> None:
    timber(m, 0, -28, 10, 57)
    waiting_room(m, 0, -13, 7, 9, 7.35, "patina")
    awning(m, -3.37, 0, DECK+6.18, 3.37, 1.32, "coral", place(angle=pi/2))
    for x in (-7.8, 7.8):
        mooring(m, x-1.15, 24.7)
        lantern(m, x, 27.3, DECK)
        seats(m, x*.82, 8, pi/2)
    for x in (-5.3, 4.8):
        ring(m, x, 29.3, 1.28, 1.05)
    for y in (8.3, 9.05, 21.68, 22.43):
        m.box("granite", (-8.78, y, DECK), (8.78, y+.4, DECK+.05))
        for x in range(-8, 8, 2):
            m.box("enamel", (x, y+.03, DECK+.047), (x+.97, y+.36, DECK+.078))
    ladder(m, .16, 29.01)
    pennant(m, -7.8, 17.22)
    for x, y, angle in ((-5.36, 13.8, .15), (-6.18, 10.62, -.18), (5.8, 17.9, .2)):
        t = place(x, y, DECK, angle)
        m.box("deck", (-1.28, -1.34, 0), (1.28, 1.34, 1.92), t)
        for z in (.18, .78, 1.38):
            m.box("teak", (-1.29, -1.36, z), (1.29, 1.36, z+.079), t)
        m.beam("wood", (1.3, -1.34, .13), (1.3, 1.34, 1.79), .28, t)
    planter(m, -7.76, -25.2, 1.37)
    flower_box(m, 7, 0, DECK, place(0, -18.4))


def harbor(m: Model) -> None:
    quay(m, 27, -28, 4)
    timber(m, -8, 4, 6, 24)
    timber(m, 12, 4, 7, 16)
    for x, y in ((-8, 28), (12, 20)):
        for dx in (-4.3, 4.3):
            mooring(m, x+dx-1, y-2.3)
            ring(m, x+dx, y+.35, 1.24, .94)
        ladder(m, x, y)
    waiting_room(m, -6, -11, 13, 10, 9.3, "lagoon")
    for x in range(-24, 25, 3):
        m.box("granite", (x, -.24, DECK), (x+2.93, 1.18, DECK+.068))
    for x in (-23, 21):
        planter(m, x, -8.3, 2.05)
        lantern(m, x, 1.4, DECK)
    m.box("sand", (17, -26, DECK), (25, -14, DECK+.17))
    palm(m, Random(96), Vector((21, -20, DECK+.16)), 16, .24, 7, False)
    ring(m, 23, 4.4, 1.34, 1.08)
    ring(m, -22, 4.4, 1.34, 1.08)
    mooring(m, -22, 2.2)
    mooring(m, 21, 2.2)
    ferry_sign(m, 21, 1.35, DECK+3.77)
    m.box("jade", (20.82, 1, DECK), (21.18, 1.39, DECK+2.9))


def gangway(m: Model, x: float, y: int, length: int, width: int) -> None:
    timber(m, x, y, width, length)
    for side in (-1, 1):
        dx = x+side*(width-.39)
        for z in (DECK+1.76, DECK+2.81):
            m.beam("jade", (dx, y+1.4, z), (dx, y+length-3, z), .19)
        for dy in range(2, length-2, 4):
            m.beam("jade", (dx, y+dy, DECK), (dx, y+dy, DECK+2.85), .28)
            m.beam("zinc", (dx, y+dy, DECK+.71), (dx, y+min(dy+3.4, length-3), DECK+1.79), .14)
        ring(m, x+side*(width-1.39), y+length+.29, 1.17, 1.02)
    ladder(m, x, y+length)
    mooring(m, x+width-2, y+length-1.9)


def terminal(m: Model, grand: bool) -> None:
    half = 45 if grand else 28
    quay(m, half, -28, 7)
    for x in (-half+9, half-9):
        gangway(m, x, 7, 21, 6)
        for y in (8, 9, 23, 24):
            m.box("granite", (x-4.9, y, DECK), (x+4.9, y+.71, DECK+.068))
            for dx in (-4.2, 3.8):
                m.box("enamel", (x+dx, y, DECK+.067), (x+dx+.52, y+.71, DECK+.104))
        mooring(m, x+(7 if x < 0 else -7), 5.1)
    for x in range(-half+3, half-2, 6):
        m.box("ivory", (x, 4.93, DECK), (x+2.13, 5.29, DECK+.028))
        if abs(x) < half-16:
            ring(m, x, 7.66, 1.13, 1.05)
    waiting_room(m, 0, -10, 16 if grand else 19, 11, 10.7 if grand else 10.2, "navy")
    if grand:
        waiting_room(m, -25, -8, 9, 9, 8.2, "vermilion")
        waiting_room(m, 25, -8, 9, 9, 8.2, "vermilion")
        beacon(m, place(33, -20, DECK))
        crane(m)
    else:
        awning(m, 1.23, 0, DECK+9.44, 4.93, 1.45, "coral", place(angle=pi/2), stripes=13)
    for x in (-half+6, half-6):
        planter(m, x, -12.3, 2.18)
        lantern(m, x, 4.53, DECK)
    for x in (-half+6, half-6) if grand else (-half+5, half-5):
        m.box("sand", (x-2.6, -26, DECK), (x+2.6, -17.2, DECK+.16))
        palm(m, Random(round(x+100)), Vector((x, -21, DECK+.16)), 14, .16, 5.6, False)
    for x in (-6, 6):
        seats(m, x, 3.35, pi)
    ladder(m, 0, 7.3)


def crane(m: Model) -> None:
    t = place(-37, -2, DECK)
    foot, mast, peak = (0, 0, 0), (0, 0, 15), (0, 0, 20.2)
    m.box("paving", (-1.54, -1.54, -.05), (1.54, 1.54, .52), t)
    m.frustum("bronze", (0, 0), .5, 1.29, 1.21, .9, 20, t)
    m.beam("golden", foot, mast, 1.1, t)
    m.beam("golden", mast, peak, .62, t)
    m.beam("golden", (0, -3.15, 14.7), (0, 13.6, 16.35), .55, t)
    m.beam("bronze", peak, (0, 13.6, 16.35), .19, t)
    m.beam("bronze", peak, (0, -3, 14.7), .19, t)
    m.beam("bronze", (0, 12.9, 16.35), (0, 12.9, 6.79), .12, t)
    m.box("bronze", (-.37, 12.56, 6.42), (.37, 13.24, 7.03), t)
    m.box("concrete", (-.84, -3.04, 13.85), (.84, -.87, 14.94), t)
    for z in range(2, 15):
        m.beam("bronze", (-.69, -.51, z), (-.69, .51, z), .12, t)
    for y in (9.8, 13.15, 16.2):
        m.box("deck", (-39.8, y-1.09, DECK), (-37.6, y+1.09, DECK+2.18))
        for dx in (-39.62, -37.8):
            m.box("teak", (dx-.12, y-1.12, DECK), (dx+.12, y+1.12, DECK+2.21))


def render(kind: int, path: Path) -> None:
    tier, orientation = divmod(kind-92, 4)
    width = (96, 128, 128, 160)[tier]
    scene = sprite_scene(width, width, width//2)
    scene.render.resolution_x = scene.render.resolution_y = CELL
    scene.render.threads = 11
    cycles = scene.cycles  # ty: ignore[missing-attribute]  # Registered by Cycles.
    cycles.samples = 56
    cycles.adaptive_threshold = .064
    finishes()
    model = Model()
    if tier == 0:
        landing(model)
    elif tier == 1:
        harbor(model)
    else:
        terminal(model, grand=tier == 3)
    objects = model.finish({part: .055 for part in ("concrete", "coping", "ivory", "teak", "deck", "golden", "port_trim")})
    # The landing and grand port have their long axes on Y and X respectively.
    for obj in objects.values():
        obj.rotation_euler.z = orientation*pi/2
        for modifier in obj.modifiers:
            if isinstance(modifier, bpy.types.BevelModifier):
                modifier.segments = 4
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    view_layer.update()
    camera = scene.camera
    assert camera and isinstance(camera.data, bpy.types.Camera)
    view = camera.matrix_world.inverted()
    points = [view @ obj.matrix_world @ vertex.co
              for obj in objects.values() if isinstance(obj.data, bpy.types.Mesh) for vertex in obj.data.vertices]
    left, right = min(p.x for p in points), max(p.x for p in points)
    bottom, top = min(p.y for p in points), max(p.y for p in points)
    scale = camera.data.ortho_scale
    camera.data.shift_x = (left+right)/(2*scale)
    camera.data.shift_y = (bottom+top)/(2*scale)
    assert max(right-left, top-bottom) < scale * .97, kind
    render_frame(path)


def main() -> None:
    with TemporaryDirectory(prefix="island-ports-") as tmp:
        paths = []
        for kind in range(92, 108):
            path = Path(tmp) / f"{kind}.png"
            render(kind, path)
            paths.append(str(path))
        save_sheet(paths, 4, ROOT / "art/island-ports.webp")


if __name__ == "__main__":
    main()
