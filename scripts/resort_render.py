"""Render construction, lodging, bridges and piers with the landmark camera."""

import math
import subprocess
import sys
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, umbrella, water
from landmark_render import (
    IDENTITY,
    ROOT,
    Model,
    lantern,
    material,
    planting,
    render_frame,
    save_webp,
    socket,
    weather_surface,
)


def pantiles(m: Model, mat: str, width: float, length: float, rise: float, ridge: float,
             frame: Matrix = IDENTITY, *, terrace: float = 0) -> None:
    """Overlapping curved tiles on the four slopes of a hipped roof."""
    for face in range(4):
        end = face % 2
        depth, span = (length, width) if end else (width, length)
        run = depth - (terrace or (ridge if end else 0))
        inset = span - (terrace or (0 if end else ridge))
        rows = max(2, round(math.hypot(run, rise)/1.35))
        turn = frame @ Matrix.Rotation(face*math.pi/2, 4, "Z")
        for row in range(rows):
            top = span - inset*row/rows
            bottom = span - inset*(row+1)/rows
            count = max(2, round(2*top))
            for col in range(count):
                points = []
                arch = .14 + .04*math.sin(col*2.4 + row*1.7 + face)
                for j in range(9):
                    t = (col + j/8)/count*2 - 1
                    crown = arch*math.sin(math.pi*j/8)
                    points.extend(((depth-run*row/rows, t*top, rise*row/rows+.105+crown),
                                   (depth-run*(row+1)/rows, t*max(.015, bottom), rise*(row+1)/rows+.025+crown)))
                faces = [(k, k+2, k+3, k+1) for k in range(0, 16, 2)]
                # The exposed lip casts a narrow shadow onto the course below.
                points.extend((x, y, z-.12) for x, y, z in points[:18:2])
                faces.extend((k*2, k+18, k+19, k*2+2) for k in range(8))
                m.solid(mat, points, faces, turn, smooth=True, part="pantiles-"+mat)


def roof(m: Model, cy: float, z: float, width: int, length: int, color: str) -> None:
    rise = width * 0.48
    m.box("teak", (-width, cy - length, z - 0.6), (width, cy + length, z))
    m.taper(
        color, (-width, cy - length, z), (width, cy + length, z + rise), (0.01, 0.72)
    )
    ridge = length * 0.72
    pantiles(m, color, width, length, rise, ridge, Matrix.Translation((0, cy, z)))
    segments = max(4, round(2*ridge/1.65))
    section = ((-.34, .02), (-.26, .22), (-.12, .34), (.12, .34), (.26, .22), (.34, .02))
    for i in range(segments):
        low, high = (cy - ridge + 2*ridge*k/segments for k in (i, i+1))
        points = [(x, y, z + rise + h) for y in (low+.02, high) for x, h in section]
        m.solid("coping", points, [(j, j+1, j+7, j+6) for j in range(5)], smooth=True)
    for side in (-1, 1):
        if color == "turquoise":
            for y in range(-length+4, length, 4):
                m.beam("copperdark", (side*width, cy+y, z+.14), (0, cy+y*.72, z+rise+.14), .23)
        for end in (-1, 1):
            m.beam(
                "coping",
                (side * width, cy + end * length, z),
                (0, cy + end * ridge, z + rise),
                0.42,
            )


def windows(m: Model, wall: float, centers, z: float, turn: float) -> None:
    face = Matrix.Rotation(turn, 4, "Z")
    for i, y in enumerate(centers):
        m.box("ivory", (wall, y - 2.8, z), (wall + 0.32, y + 2.8, z + 4.5), face)
        m.box(
            "sea",
            (wall + 0.3, y - 2.45, z + 0.36),
            (wall + 0.42, y + 2.45, z + 4.1),
            face,
        )
        m.box(
            "ivory",
            (wall + 0.4, y - 0.13, z + 0.2),
            (wall + 0.53, y + 0.13, z + 4.3),
            face,
        )
        m.box(
            "sky", (wall + 0.42, y - 2.4, z + 3.1), (wall + 0.44, y + 2.4, z + 4), face
        )
        for side in (-1, 1):
            u = y + side * 1.85
            m.box("coping" if i%2 else "aqua", (wall+.42, u-.42, z+.4), (wall+.46, u+.42, z+3.1), face)
        m.box("ivory", (wall+.44, y-2.56, z+3.02), (wall+.55, y+2.56, z+3.17), face)
        for side in (-1, 1):
            for j in range(3):
                u = y+side*(1.52+j*.27)
                m.beam("ivory", (wall+.47, u, z+.45), (wall+.47, u+side*.22, z+3.02), .065, face)
        m.box("teak", (wall, y - 3, z - 0.22), (wall + 0.96, y + 3, z + 0.1), face)


def flower_box(m: Model, x: float, y: float, z: float, face: Matrix) -> None:
    m.box("clay", (x, y - 2.1, z), (x + 1.1, y + 2.1, z + 0.78), face)
    m.box("hedge", (x - 0.1, y - 2.3, z + 0.73), (x + 1.25, y + 2.3, z + 1.18), face)
    for i in range(5):
        cx, cy = x+.48+i%2*.45, y+i-2
        for j in range(6):
            a = j*math.tau/6+i
            m.frustum("pink" if i%2 else "golden", (cx+.29*math.cos(a), cy+.29*math.sin(a)),
                      z+1.12, z+1.51+.065*math.sin(a), .11, .235, 12, face)
        m.frustum("ivory", (cx, cy), z+1.14, z+1.54, .15, .18, 12, face)


def awning(m: Model, wall: float, center: float, z: float, depth: float,
           stripe: float, color: str, face: Matrix = IDENTITY, *, stripes: int = 7) -> None:
    rim = stripes * stripe / 2
    for i in range(stripes):
        mat = color if i % 2 == 0 else "ivory"
        points = []
        for run in range(10):
            t = min(run, 8) / 8
            for j in range(9):
                u = j / 8
                sag = math.sin(math.pi * u) * .16
                valance = .29 + sag * 1.6 if run == 9 else 0
                points.append((wall + t * depth, center - rim + (i + u) * stripe,
                               z - t * .88 - sag * math.sin(math.pi * t) - valance))
        faces = [(k, k+9, k+10, k+1) for k in range(81) if k % 9 != 8]
        m.solid(mat, points, faces, face, smooth=True, part="cloth-"+mat)
    m.beam("ivory", (wall + depth, center - rim, z - .89), (wall + depth, center + rim, z - .89), .12, face)
    for y in (center - rim, center + rim):
        m.beam("bronze", (wall, y, z - 1.75), (wall + depth, y, z - .92), .16, face)


def bungalow(m: Model) -> None:
    m.box("plinth", (-13, -27, 0), (13, 27, 0.74))
    m.box("paving", (-13, -27, 0.74), (13, 27, 1))
    m.box("stucco", (-7, -19, 1), (7, 19, 7.9))
    roof(m, 0, 8.3, 10, 21, "turquoise")
    for side in (0, math.pi):
        windows(m, 7, (-15, -5, 5, 15), 2, side)
        for y in (-15, 5):
            flower_box(m, 9.6, y, 1, Matrix.Rotation(side, 4, "Z"))
        end = Matrix.Rotation(side + math.pi / 2, 4, "Z")
        m.box("teak", (19, -2.5, 1.25), (19.4, 2.5, 6.7), end)
        m.box("sea", (19.39, -2.13, 2.35), (19.5, 2.13, 6.22), end)
        m.box("ivory", (19.5, -.14, 2.35), (19.6, .14, 6.22), end)
        for y in (-.56, .56):
            m.beam("gold", (19.57, y, 3.1), (19.57, y, 4), .15, end)
        awning(m, 19.24, 0, 6.8, 3.18, 1, "coral", end)
        for y in range(-3, 4):
            m.box("deck", (19, y-.47, 1), (26.5, y+.47, 1.3), end)
        m.box("coping", (25.7, -3.65, 1), (26.85, 3.65, 1.18), end)
        lantern(m, 4 * math.cos(side), 23 * math.cos(side), 1)
    for y in (-9, 9):
        m.box("ivory", (1.8, y-3, 9.8), (6, y+3, 12.7))
        m.box("sea", (6, y-2.4, 10.5), (6.12, y+2.4, 12.4))
        m.box("ivory", (6.1, y-.15, 10.5), (6.23, y+.15, 12.4))
        m.taper("copperdark", (1, y-3.7, 12.7), (6.7, y+3.7, 14.3), (.88, .08))
        m.beam("coping", (1.3, y, 14.3), (6.4, y, 14.3), .32)
        for x in (1.48, 2.78, 4.08, 5.38, 6.38):
            for sign in (-1, 1):
                m.beam("turquoise", (x, y + sign * 3.68, 12.74), (x, y + sign * .3, 14.33), .12)
    for x in (-9, 9):
        sign = 1 if x > 0 else -1
        edge = sorted((7 * sign, x + .16 * sign))
        for y in range(-20, 20):
            m.box("deck", (edge[0], y+.03, 1), (edge[1], y+.97, 1.15))
        m.box("teak", (x-.22, -20, 7.42), (x+.22, 20, 7.8))
        for y in range(-19, 20, 9):
            m.box("ivory", (x - .36, y - .36, 1.15), (x + .36, y + .36, 8))
            m.box("coping", (x-.52, y-.52, 1.15), (x+.52, y+.52, 1.73))
            m.box("coping", (x-.47, y-.47, 7.33), (x+.47, y+.47, 7.62))
            m.beam("ivory", (x, y, 6), (x, y+1.55, 7.44), .28)
        for y in range(-18, 17, 2):
            m.frustum("teak", (x, y), 1, 3, .14, .14, 8)
        m.box("ivory", (x-.24, -19, 2.9), (x+.24, 17, 3.24))
        for y in (-22, -10, 10, 22):
            planting(m, x, y, 2.3, 1)
        for y in (-16, -4, 4, 16):
            m.prism("deck", [(x, y-.7), (x+.72, y), (x, y+.7), (x-.72, y)], 1.15, 1.19)
        for y in (-25, 25):
            m.frustum("clay", (x, y), 1, 2.05, .57, .86, 20)
            m.frustum("coping", (x, y), 1.94, 2.15, .88, .91, 20)
            planting(m, x, y, .94, 2)


def hotel(m: Model) -> None:
    from itertools import pairwise

    from mathutils import Vector
    from palm_render import palm, palm_materials

    material("hotel-ochre", "#dc9d32", rough=.79, grain=2.0, vary=.17)
    material("hotel-reveal", "#ad6d29", rough=.80, grain=2.4, vary=.15)
    material("hotel-cream", "#efd6a0", rough=.69, grain=2.8, vary=.11)
    material("hotel-roof", "#a5a385", rough=.83, grain=3.2, blocks=.91, vary=.18)
    material("hotel-jade", "#477e76", rough=.54, grain=2.5, metal=.22)
    water("pool", "#14b6cd", .42)
    palm_materials()
    outline = ((-31, -30.55), (-30.55, -31), (30.55, -31), (31, -30.55),
               (31, 18.7), (18.7, 31), (-30.55, 31), (-31, 30.55))
    m.prism("plinth", outline, -.30, .65)
    m.prism("lawn", outline, .65, 1.17)
    for first, second in zip(outline, (*outline[1:], outline[0]), strict=True):
        m.beam("coping", (*first, 1.08), (*second, 1.08), .20)
    m.prism("paving", ((-28.4,-26.5), (23.85,-26.5), (28.8,-23.8),
                       (28.8,17.2), (17.2,28.8), (-28.4,28.8)), 1.16, 1.44)

    cx, cy, hx, hy = -3.65, -5.38, 19.22, 17.39
    base, pitch, floors = 1.42, 6.45, 8
    top = base + floors*pitch
    m.box("hotel-ochre", (cx-hx,cy-hy,base), (cx+hx,cy+hy,top))
    for z0, z1, mat, rim in ((base,2.58,"sandstone",.31),
                               (top-.14,top+.54,"hotel-cream",.64),
                               (top+.54,top+1.16,"hotel-reveal",.42),
                               (top+1.16,top+1.64,"hotel-cream",.69),
                               (top+1.64,top+1.88,"hotel-roof",.34)):
        m.box(mat, (cx-hx-rim,cy-hy-rim,z0), (cx+hx+rim,cy+hy+rim,z1))

    for face in range(4):
        turn = Matrix.Translation((cx,cy,0)) @ Matrix.Rotation(face*math.pi/2,4,"Z")
        wall, spread = (hy,hx) if face%2 else (hx,hy)
        count = 6 if face%2 else 5
        bay_width = 2*(spread-1.70)/count
        for i in range(count + 1):
            y = -spread+1.70+i*bay_width
            m.box("hotel-cream", (wall-.10,y-.29,2.45), (wall+.30,y+.29,top-.20),turn)
            m.box("hotel-reveal", (wall+.08,y+.30,2.45), (wall+.19,y+.44,top-.20),turn)
        for floor in range(floors):
            z = base + floor*pitch
            m.box("hotel-cream", (wall-.04,-spread,z+.61), (wall+.39,spread,z+.84),turn)
            for i in range(count):
                y = -spread+1.70+(i+.5)*bay_width
                w = bay_width*.31
                m.box("hotel-reveal", (wall+.03,y-w-.20,z+1.05), (wall+.23,y+w+.20,z+5.04),turn)
                m.box("sea", (wall+.21,y-w,z+1.51), (wall+.31,y+w,z+4.75),turn)
                m.box("sky", (wall+.305,y-w+.12,z+3.64), (wall+.335,y+w-.12,z+4.68),turn)
                m.box("hotel-cream", (wall+.31,y-.072,z+1.49), (wall+.44,y+.072,z+4.80),turn)
                m.box("hotel-cream", (wall+.30,y-w-.18,z+1.34), (wall+.61,y+w+.18,z+1.58),turn)
                if not (0 < floor < 7 and face in (0,1)):
                    continue
                inset = w + .59
                projection = 1.80 if (face == 0 and i in (1,2,3)) else 1.05
                outer = wall+projection
                m.box("hotel-cream", (wall+.01,y-inset,z+1.12), (outer,y+inset,z+1.41),turn)
                m.beam("hotel-jade", (outer-.09,y-inset,z+2.74), (outer-.09,y+inset,z+2.74),.13,turn)
                for j in range(7):
                    y0 = y+inset*(j/3-1)
                    m.beam("bronze", (outer-.09,y0,z+1.41), (outer-.09,y0,z+2.75),.11,turn)
                for side in (-1,1):
                    m.beam("hotel-jade", (wall+.05,y+side*inset,z+2.74),
                           (outer-.09,y+side*inset,z+2.74),.12,turn)
                if (i+floor)%3 == 0:
                    flower_box(m, outer-.79, y, z+1.41, turn)

    # Two shallow service pavilions flank the entrance below the guest wing.
    for x,y in ((15.8,16.55),(-17.7,15.88)):
        m.box("hotel-ochre", (x-5.35,y-5.1,1.45), (x+5.35,y+5.1,10.3))
        m.box("hotel-cream", (x-5.66,y-5.4,9.98), (x+5.66,y+5.4,10.46))
        m.taper("clay", (x-5.60,y-5.36,10.45), (x+5.60,y+5.36,12.97), (.24,.42))
        pantiles(m, "clay", 5.62,5.39,2.50,0,
                 Matrix.Translation((x,y,10.45)), terrace=1.28)
        turn=Matrix.Translation((x,y,0)) @ Matrix.Rotation(math.pi/2,4,"Z")
        for at in (-2.45,2.45):
            m.box("sea",(5.13,at-1.72,3.04),(5.22,at+1.72,7.67),turn)
            m.box("hotel-cream",(5.21,at-.093,3.03),(5.34,at+.093,7.68),turn)
            m.box("hotel-cream",(5.19,at-1.91,2.78),(5.60,at+1.91,3.09),turn)

    turn=Matrix.Translation((3.0,12.04,0)) @ Matrix.Rotation(math.pi/2,4,"Z")
    m.box("hotel-cream",(0,-4.57,1.48),(6.27,4.57,2.08),turn)
    m.box("sea",(.048,-3.39,2.07),(.23,3.39,7.89),turn)
    m.box("hotel-cream",(.22,-.104,2.06),(.34,.104,7.92),turn)
    for at in (-4.18,4.18):
        m.frustum("hotel-cream",(5.65,at),2.08,9.07,.37,.30,14,turn)
        m.frustum("gold",(5.65,at),8.84,9.15,.40,.43,16,turn)
    awning(m,.26,0,10.28,6.05,1.30,"coral",turn)

    m.box("hotel-jade",(18.24,-21.6,1.44),(28.43,-4.84,1.67))
    m.box("pool",(18.84,-20.96,1.65),(27.83,-5.44,1.72))
    for x in (18.15,27.85):
        m.box("ivory",(x,-21.67,1.48),(x+.70,-4.77,1.92))
    for y in (-21.66,-5.48):
        m.box("ivory",(18.77,y,1.48),(27.85,y+.71,1.92))
    for x in (21.8,23.07):
        rails=[(x,-5.77+.95*j/12,1.81+.94*math.sin(j*math.pi/12)) for j in range(13)]
        for first,second in pairwise(rails):
            m.beam("bronze",first,second,.134)
    umbrella(m,23.43,-.4,"turquoise",1.44)
    for i in range(3):
        y=-2.1+3.1*i
        m.box("teak",(20.0,y-.47,1.44),(23.3,y+.47,2.04))
        m.box("ivory",(20.02,y-.42,2.02),(22.31,y+.42,2.13))
        m.beam("ivory",(22.24,y,2.10),(23.27,y,2.86),.85,depth=.15)
    rng = Random(53)
    for x,y,h,lean in ((23.9,-25.0,13.2,-.17),(21.0,15.9,11.2,.27),
                      (-24.6,21.9,13.5,.25),(-25.4,-22.0,10.5,-.21)):
        palm(m,rng,Vector((x,y,1.44)),h,lean,h*.41,False,detailed=True)
        planting(m,x-.60,y+.37,1.54,1.44)
    for x,y in ((-18.0,25.4),(-12.6,25.6),(-6.7,25.7),(1.9,24.5),(14.4,22.9),(25.5,-25.9)):
        planting(m,x,y,1.42,1.44)
    for x,y in ((-4.2,20.03),(12.8,19.87),(-22.6,25.7)):
        lantern(m,x,y,1.44)

    # The flat roof carries an ornamental parapet and a shaded guest terrace.
    z = top+1.88
    for x in (cx-hx+.52,cx+hx-.52):
        m.box("hotel-ochre",(x-.235,cy-hy+.44,z),(x+.235,cy+hy-.44,z+1.45))
        m.box("hotel-cream",(x-.32,cy-hy+.36,z+1.39),(x+.32,cy+hy-.36,z+1.57))
    for y in (cy-hy+.52,cy+hy-.52):
        m.box("hotel-ochre",(cx-hx+.45,y-.235,z),(cx+hx-.45,y+.235,z+1.45))
        m.box("hotel-cream",(cx-hx+.35,y-.32,z+1.39),(cx+hx-.35,y+.32,z+1.57))
    for x,y in ((-19.92,-19.4),(-19.92,9.12),(12.7,-19.4),(12.7,9.12)):
        m.box("hotel-cream",(x-.64,y-.64,z),(x+.64,y+.64,z+1.63))
    m.box("hotel-roof",(-10.9,-12.6,z),(3.85,3.2,z+.19))
    for x in (-9.3,1.5):
        for y in (-9.6,-2.9):
            m.frustum("hotel-cream",(x,y),z+.18,z+2.78,.30,.25,14)
            plant_y = y+2.81
            m.frustum("clay",(x,plant_y),z,z+.78,.52,.70,20)
            planting(m,x,plant_y,.65,z+.73)
        m.beam("hotel-jade",(x,-9.88,z+2.77),(x,-2.49,z+2.77),.35)
    for i in range(8):
        x=-9.48+i*1.59
        m.beam("hotel-jade",(x,-10.25,z+2.82),(x,-2.15,z+2.82),.27)

    for x,y in ((-5.4,-6.75),(-1.9,-6.75)):
        m.frustum("hotel-jade",(x,y),z+.15,z+.99,.18,.10,12)
        m.frustum("hotel-cream",(x,y),z+.98,z+1.11,.89,.90,20)
        for side in (-1,1):
            chair_y = y+side*1.40
            m.box("teak",(x-.40,chair_y-.40,z+.15),(x+.40,chair_y+.40,z+.63))
            m.box("hotel-cream",(x-.39,chair_y-.39,z+.61),(x+.39,chair_y+.39,z+.75))
            back=chair_y+side*.34
            m.box("hotel-jade",(x-.39,back-.05,z+.72),(x+.39,back+.05,z+1.27))
    for x in (-17.8,8.36):
        m.box("hotel-cream",(x-.49,2.75,z),(x+.49,7.96,z+.57))
        m.box("hotel-reveal",(x-.37,3.00,z+.54),(x+.37,7.71,z+.625))
        for y in (3.1,4.53,5.96,7.39):
            planting(m,x,y,.62,z+.61)


def pier(m: Model) -> None:
    for x in (-7, 7):
        m.box("teak", (x - 0.65, -29, 0.9), (x + 0.65, 29, 2.3))
        for y in range(-27, 28, 9):
            m.frustum("teak", (x, y), 0, 4.4, 0.83, 0.7)
            m.frustum("ivory", (x, y), 4.4, 4.9, 0.76, 0.72)
            m.frustum("straw", (x, y), 3.6, 3.87, .76, .755)
            m.frustum("straw", (x, y), 3.89, 4.16, .755, .75)
            if y >= 0:
                cord = [(x, y-9+9*i/16, 4-.86*math.sin(math.pi*i/16)) for i in range(17)]
                for start, end in zip(cord, cord[1:]):
                    m.beam("straw", start, end, .22)
        m.beam("teak", (x, -28, 2), (x, 28, 2), .3)
    for y in range(-29, 29):
        m.box("deck" if y % 3 else "path", (-8, y, 2.3), (8, y + 0.94, 2.8))
        if y % 3 == 0:
            for x in (-7.5, 7.5):
                m.frustum("bronze", (x, y+.46), 2.8, 2.87, .125, .11, 12)
    m.box("ivory", (-5, -21, 2.8), (5, -7, 8.3))
    for z in range(3, 9):
        m.box("coping", (-5.08, -21.08, z), (5.08, -6.92, z+.12))
    for side in (0, math.pi):
        windows(m, 5, (-17, -11) if not side else (11, 17), 3.1, side)
    m.box("sea", (-2, -7, 2.8), (2, -6.7, 7.6))
    roof(m, -14, 8.6, 6, 8, "clay")
    awning(m, -6.99, 0, 8.15, 2.89, 1.12, "turquoise", Matrix.Rotation(math.pi/2, 4, "Z"))
    for x in (-4, 4):
        m.frustum("teak", (x, -4.4), 2.8, 7.6, .21, .21, 8)
        m.frustum("bronze", (x, 27), 2.8, 3.9, .52, .47, 10)
        m.frustum("golden", (x, 27), 3.9, 4.25, .73, .7, 10)
    for x, y in ((3, 1), (3, 4), (-4, 18)):
        m.box("deck", (x-1.5, y-1.4, 2.8), (x+1.5, y+1.4, 5.2))
        for dx in (-1.1, 1.1):
            m.box("teak", (x+dx-.12, y-1.44, 2.83), (x+dx+.12, y+1.44, 5.26))
        for step in range(3):
            z = 3.2 + .65*step
            m.box("teak", (x-1.55, y-1.44, z), (x+1.55, y-1.39, z+.07))
        for i in range(4):
            v = y-1.02+.67*i
            m.box("teak", (x-1.48, v, 5.18), (x+1.48, v+.06, 5.24))
    # A narrow post disappears when the game thresholds the sprite mask.
    for x in (-6, 6):
        m.frustum("bronze", (x, 24), 2.8, 6.2, 0.55, 0.49, 10)
        lantern(m, x, 24, 2.8)
    for x in (-7, 7):
        for i in range(32):
            a, b = math.tau * i / 32, math.tau * (i + 1) / 32
            m.beam(
                "ivory" if i % 8 < 2 else "coral",
                (x, 13 + 1.5 * math.cos(a), 4 + 1.5 * math.sin(a)),
                (x, 13 + 1.5 * math.cos(b), 4 + 1.5 * math.sin(b)),
                0.74,
            )
    for y in (15.7, 18.1):
        m.beam("bronze", (-7.85, y, .3), (-7.85, y, 3.65), .34)
        m.beam("bronze", (-7.85, y, 3.65), (-7.1, y, 3.65), .32)
    for z in (.77, 1.42, 2.07, 2.72):
        m.beam("coping", (-7.85, 15.72, z), (-7.85, 18.08, z), .24)
    m.frustum("bronze", (-6, 3), 2.8, 14, 0.61, 0.5, 10)
    m.frustum("gold", (-6, 3), 13.92, 14.07, .61, .42, 24)
    flag = []
    for i in range(25):
        t = i/24
        x, y = -6 + t * (1+.55*math.sin(t*math.tau*1.5)), 3 + 7*t
        z = 14 - t + .3*t*math.sin(t * math.tau * 1.25)
        flag.extend(((x, y, z), (x, y, z-3.5*(1-t)-.015)))
    m.solid("coral", flag, [(i, i+2, i+3, i+1) for i in range(0, 48, 2)], smooth=True, part="cloth-coral")


def site(m: Model, stage: int) -> None:
    m.box("bedrock", (-14, -14, 0), (14, 14, 0.35))
    m.box("sand", (-13, -13, 0.35), (13, 13, 0.46))
    if stage < 2:
        surface = "worksite-soil" if stage == 0 else "worksite-fill"
        m.box(surface, (-9.83, -9.83, .46), (9.83, 9.83, .50))
    else:
        m.box("granite", (-7, -7, .46), (7, 7, 1.2))
        for x in (-6.65, 6.65):
            m.box("coping", (x-.19, -6.88, .7), (x+.19, 6.88, 1.3))
        for y in (-6.65, 6.65):
            m.box("coping", (-6.46, y-.19, .7), (6.46, y+.19, 1.3))
    for x in (-10, 10):
        for y in (-10, 10):
            m.frustum("teak", (x, y), 0.4, 3.4, 0.36, 0.36, 8)
            m.frustum("coral", (x, y), 3.4, 3.9, 0.4, 0.4, 8)
    for i in range(4):
        m.box("deck", (8 + i, -9 + i*.16, .5), (8.9 + i, 3 - (i%3)*.32, 1.5))
    for y in (-6, -.4):
        m.box("bronze", (7.96, y-.13, 1.45), (11.95, y+.13, 1.63))
    for layer in range(3):
        for i in range(3):
            for j in range(2):
                x, y, z = i*2-6, 8+j*1.5, .47+layer*.8
                m.box("clay", (x,y,z), (x+1.88,y+1.4,z+.74))
    for i in range(4):
        x = -11.8 + i*.65
        for z, offset in ((.47, 0), (1.04, .22)):
            m.beam("slate", (x + offset, -8.6, z), (x + offset, -3.2, z), .29)
    for y in (-7.4, -4.3):
        m.box("deck", (-12, y-.22, .46), (-9.3, y+.22, .96))
    for x in (-10, 10):
        m.box("coping", (x-.4, -10.3, 1.6), (x+.4, 10.3, 2.6))
        for j in range(-9, 10, 4):
            m.box("coral", (x-.43, j, 1.55), (x+.43, j+2, 2.65))
    for y in (-10, 10):
        m.box("teak", (-10, y-.18, 2.65), (-3, y+.18, 3.1))
        m.box("teak", (3, y-.18, 2.65), (10, y+.18, 3.1))
    if stage == 2:
        for x in (-6, 6):
            for y in (-6, 6):
                m.box("bronze", (x - 0.35, y - 0.35, 1), (x + 0.35, y + 0.35, 7))
                m.box("ivory", (x-.55, y-.55, 1.2), (x+.55, y+.55, 1.45))
                m.box("golden", (x-.45, y-.45, 6.48), (x+.45, y+.45, 6.75))
            m.box("teak", (x - 0.35, -6.4, 7), (x + 0.35, 6.4, 7.6))
        for y in (-6, 6):
            m.box("teak", (-6.4, y-.35, 7), (6.4, y+.35, 7.25))
        for x in (-6, 6):
            m.beam("deck", (x, -6, 1.4), (x, 6, 6.9), .44)
        for y in (-6, 0, 6):
            for x in (-6, 6):
                m.beam("teak", (x, y, 7.25), (0, y, 9.9), .6)
        m.beam("clay", (0, -6, 9.9), (0, 6, 9.9), .55)
        rng = Random(20)
        for face, rows in ((0, 2), (1, 5), (2, 5)):
            turn = Matrix.Rotation(-face*math.pi/2, 4, "Z")
            m.box("recess", (5.08, -5.9, 1.2), (5.88, 5.9, 1.08+rows*.96), turn)
            for row in range(rows):
                count = 7+row%2
                z = 1.2 + row*.96
                for col in range(count):
                    y = -5.99+col*11.98/count
                    m.box("courses", (5, y+.04, z), (rng.uniform(5.94, 6.05), y+11.98/count-.04, z+.89), turn)


def bungalow_detail(m: Model) -> None:
    # A small formal garden marks one end of the veranda.
    m.box("lawn", (-11.8, 21.32, 1), (-4.1, 26.2, 1.18))
    m.taper("sandstone", (-11.47, 21.59, 1.15), (-4.47, 25.96, 1.54), (.94, .93))
    m.box("pool", (-10.87, 22.09, 1.54), (-5.07, 25.46, 1.59))
    for x, y in ((-9.9, 22.94), (-7.63, 24.55), (-6.32, 22.85)):
        m.frustum("hedge", (x, y), 1.57, 1.65, .43, .48, 9)
        m.frustum("pink", (x-.13, y+.11), 1.63, 1.99, .24, .15, 7)
    for y in range(-20, 21, 2):
        for side in (-1, 1):
            x = side * 9.87
            m.beam("ivory", (x, y-.21, 7.84), (x, y+.21, 7.84), .23)
    for x, y in ((-3.1, 25.1), (4.5, 25.1), (11.3, -13), (11.3, 13)):
        m.frustum("sandstone", (x, y), 1, 1.73, .53, .76, 16)
        planting(m, x, y, .85, 1.67)
    for angle in (0, math.pi):
        face = Matrix.Rotation(angle, 4, "Z")
        m.box("sandstone", (6.97, -19, 1.04), (7.36, 19, 1.76), face)
        m.box("coping", (7.03, -19, 1.72), (7.42, 19, 1.91), face)
        m.box("painted_iron", (9.54, -20.55, 7.68), (9.81, 20.55, 7.94), face)
        for y in (-18.4, 18.4):
            m.beam("painted_iron", (9.67, y, 7.74), (9.2, y, 6.95), .19, face)
            m.beam("painted_iron", (9.2, y, 6.95), (9.2, y, 1.35), .18, face)
        for y in (-12.7, -2.6, 7.4, 17.4):
            m.box("painted_iron", (7.45, y-.1, 4.55), (7.88, y+.1, 5.82), face)
            m.frustum("gold", (7.66, y), 4.65, 4.85, .36, .38, 20, face)
            m.frustum("lamp", (7.66, y), 4.73, 5.47, .3, .27, 20, face)
            m.frustum("painted_iron", (7.66, y), 5.46, 5.72, .38, .16, 20, face)
        for y in (-25, -23.4, 22.5, 24.1, 25.7):
            m.box("sandstone", (10.34, y-.71, .99), (12.66, y+.71, 1.09), face)
        end = Matrix.Rotation(angle + math.pi/2, 4, "Z")
        m.box("path", (19.66, -1.89, 1.29), (22.18, 1.89, 1.34), end)
        for y in (-1.58, -.54, .54, 1.58):
            m.box("ivory", (19.69, y-.092, 1.34), (22.16, y+.092, 1.37), end)
        for y in (-3.72, 3.72):
            m.box("sandstone", (19.03, y-.53, 1), (23.06, y+.53, 1.53), end)
            for a in range(4):
                x = 19.47+a*.9
                m.frustum("clay", (x, y), 1.49, 2.18, .32, .51, 16, end)
                m.frustum("hedge", (x, y), 2.1, 2.4, .38, .23, 12, end)


def hotel_detail(m: Model) -> None:
    for face in range(4):
        turn = Matrix.Translation((-3.65, -5.38, 0)) @ Matrix.Rotation(face*math.pi/2, 4, "Z")
        wall, span = (17.39, 19.22) if face % 2 else (19.22, 17.39)
        for side in (-1, 1):
            y = side * (span-.83)
            for offset in (-.38, 0, .38):
                m.box("hotel-cream", (wall+.04, y+offset-.09, 4.2),
                      (wall+.37, y+offset+.09, 52.65), turn)
        for floor in range(8):
            z = 1.42 + floor*6.45
            for side in (-1, 1):
                y = side * (span-1.16)
                m.prism("hotel-jade", [(wall+.38,y-.27), (wall+.52,y), (wall+.38,y+.27)],
                        z+1.10,z+1.43,turn)
    for x in (-19.92, 12.7):
        for y in (-19.4, 9.12):
            m.frustum("hotel-jade", (x, y), 56.5, 56.84, .64, .54, 12)
            m.frustum("golden", (x, y), 56.82, 57.32, .34, .07, 12)
    for i in range(11):
        y = -20.7 + 1.52*i
        for x in (18.45, 28.24):
            m.box("hotel-jade", (x-.1,y-.12,1.911), (x+.1,y+.12,1.937))
    for x in (-10.8,-5.2,.4):
        for y in (-24.2,25.5):
            m.box("sandstone",(x-1.36,y-.55,1.45),(x+1.36,y+.55,1.75))
            m.box("teak",(x-1.38,y-.52,1.74),(x+1.38,y+.52,1.98))
            for leg in (-1.03,1.03):
                m.box("bronze",(x+leg-.12,y-.4,1.43),(x+leg+.12,y+.4,1.73))
    from landmark_render import MATERIALS

    scene = bpy.context.scene
    assert scene is not None
    for label, xyz, angle, size in (
            ("HOTEL",(16.48,-5.15,54.12),math.pi/2,2.55),
            ("TERRACE",(3.0,12.49,10.22),math.pi,1.65)):
        text = bpy.data.curves.new(label,"FONT")
        assert isinstance(text, bpy.types.TextCurve)
        text.body = label
        text.align_x = "CENTER"
        text.size = size
        text.extrude = .050
        text.materials.append(MATERIALS["ivory"])
        obj = bpy.data.objects.new(label,text)
        scene.collection.objects.link(obj)
        obj.location = xyz
        obj.rotation_euler = (math.pi/2,0,angle)
    m.box("hotel-reveal",(15.55,-13.35,53.68),(16.43,2.99,56.16))
    m.box("hotel-cream",(15.78,-13.39,53.59),(16.46,3.03,53.88))
    m.box("hotel-jade",(-.3,12.10,9.99),(6.3,12.44,11.79))
    for x in (-8.3,-5.9,-3.5,-1.1):
        m.box("hotel-jade",(x,-12.03,55.03),(x+.21,-10.68,55.17))
    for i in range(5):
        y=-19.51+i*2.86
        m.box("sky",(19.03,y-.057,1.721),(27.62,y+.057,1.728))

def pier_detail(m: Model) -> None:
    for z in (3.14, 7.94):
        m.box("turquoise", (-5.15, -21.15, z), (5.15, -6.85, z+.24))
    for x in (-5.05, 5.05):
        for y in (-20.97, -7.03):
            m.box("clay", (x-.24,y-.24,2.8), (x+.24,y+.24,8.32))
    for y in (-24, -22.4, 22.2, 24.4, 26.6):
        for x in (-6.35, 6.35):
            m.box("painted_iron", (x-.23,y-.48,2.8), (x+.23,y+.48,2.98))
            m.frustum("bronze", (x,y), 2.98, 3.27, .15, .22, 12)
    for x in (-7.36, 7.36):
        for y in (-24, -14, -4, 6, 16, 24):
            m.box("teak", (x-.52,y-.43,.7), (x+.52,y+.43,2.25))
    for y in (9.3, 11.7):
        for x in (3.77, 5.72):
            m.box("bronze", (x-.11,y-.97,2.88), (x+.11,y+.97,3.88))
    for x in (-7.75, 7.75):
        m.box("painted_iron", (x-.2, -28.95, 1.56), (x+.2, 28.95, 1.96))
        for y in range(-25, 27, 7):
            m.box("copperdark", (x-.16, y-.3, 1.5), (x+.16, y+.3, 2.78))
        for y in (-22.5, -4.5, 13.5, 22.5):
            m.beam("teak", (x, y-2.5, .56), (x, y+2.5, 2.27), .34)
        for y in range(7, 28, 4):
            m.box("ivory", (x-.28, y-.62, 2.795), (x+.28, y+.62, 2.84))
    for y in range(23, 29):
        for x in (-2.64, 2.64):
            m.box("copperdark", (x-.24, y, 2.79), (x+.24, y+.9, 2.85))
    for y in (-4.8, 8.8, 20):
        m.beam("painted_iron", (-7.1, y, 2.8), (7.1, y, 2.8), .16)
    for side in (-1, 1):
        x = 4.18*side
        m.frustum("painted_iron", (x, -6.74), 5.54, 5.68, .39, .43, 18)
        m.frustum("lamp", (x, -6.74), 5.65, 6.21, .34, .3, 18)
        m.frustum("copperdark", (x, -6.74), 6.2, 6.42, .43, .18, 18)
        m.box("ivory", (-1.6, -6.72, 3.19+.65*side), (1.6, -6.62, 3.28+.65*side))
    for y in (9.3, 11.7):
        m.box("turquoise", (3.55, y-.97, 2.8), (5.94, y+.97, 3.74))
        m.box("ivory", (3.44, y-.99, 3.67), (6.06, y+.99, 3.83))


def construction_detail(m: Model, stage: int) -> None:
    for x, y in ((7.6, 8.2), (10.1, 8.2)):
        for side in (-1, 1):
            m.beam("teak", (x+side*.7, y-.81, .52), (x+side*.7, y+.5, 2.05), .23)
            m.beam("teak", (x+side*.7, y+.8, .52), (x+side*.7, y-.5, 2.05), .23)
        m.box("golden", (x-1.06, y-.34, 1.55), (x+1.06, y+.34, 2.07))
        for side in (-.8, .21):
            m.box("bronze", (x+side, y+.32, 1.6), (x+side+.32, y+.37, 2.03))
    rng = Random(213 + stage)
    for _ in range(38):
        x, y = rng.uniform(-9.6, 7), rng.uniform(-8.7, 7)
        if stage == 2 and max(abs(x), abs(y)) < 7:
            continue
        radius = rng.uniform(.13, .44)
        m.frustum(rng.choice(("worksite-cut", "sandstone", "granite")), (x,y),
                  .5, .5+radius*.7, radius*.85, radius, 5)
    if stage == 0:
        bank = [(-9.64, -8.62, 1.41), (2.17, -8.62, 1.27),
                (2.17, 5.80, 1.31), (-9.64, 5.80, 1.48)]
        rim = [(-8.3, -6.68, 1.33), (1.1, -6.68, 1.29),
               (1.1, 4.15, 1.31), (-8.3, 4.15, 1.39)]
        floor = [(-7.4, -5.79, .51), (.28, -5.79, .51), (.28, 3.29, .51), (-7.4, 3.29, .51)]
        for i in range(4):
            j = (i+1) % 4
            m.solid("worksite-fill", (bank[i], bank[j], rim[j], rim[i]), ((0, 1, 2, 3),))
            m.solid("worksite-cut", (rim[i], rim[j], floor[j], floor[i]), ((0, 3, 2, 1),))
        m.solid("worksite-soil", floor, ((0, 1, 2, 3),))
        x, y = 6.35, 5.68
        m.box("painted_iron", (x-1.62, y-1.52, .50), (x+1.62, y+1.52, .94))
        for dx in (-.78, .78):
            for dy in (-.70, .70):
                m.beam("golden", (x+dx, y+dy, .84), (x+dx, y+dy, 12.93), .30)
            for i in range(4):
                z = 1.4 + i*2.73
                m.beam("golden", (x+dx, y-.68, z), (x+dx, y+.68, z+2.45), .18)
                m.beam("golden", (x+dx, y-.75, z), (x+dx, y+.75, z), .24)
        m.box("golden", (x-1.12, y-.87, 12.60), (x+1.12, y+.87, 13.45))
        m.box("painted_iron", (x-.72, y-.90, 12.76), (x+.34, y-.85, 13.23))
        m.beam("golden", (-3.05, y, 11.92), (x+2.21, y, 11.92), .48)
        m.beam("golden", (-2.76, y, 12.66), (x+1.94, y, 12.66), .27)
        for i in range(5):
            xx = -2.59 + 2.0*i
            m.beam("golden", (xx, y, 11.91), (xx+1.54, y, 12.67), .19)
        m.beam("painted_iron", (-2.57, y, 11.90), (-2.57, y, 4.54), .15)
        m.box("slate", (-3.46, y-.72, 3.78), (-1.55, y+.66, 4.60))
        m.box("worksite-cut", (x+1.39, y-.54, 11.21), (x+2.44, y+.54, 11.92))
        for z in (3.62, 6.35, 9.08):
            m.beam("golden", (x-.78,y-.70,z), (x+.78,y-.70,z+2.45), .18)
        for dx in (-1, 1):
            m.beam("bronze", (-2.57,y,4.79), (-2.57+dx*.8,y,4.1), .14)
    elif stage == 1:
        for x in (-6.8, -.13, 6.54):
            m.box("worksite-cut", (x-.61,-7.7,.5), (x+.61,7.3,.56))
            for y in (-6.9, -.1, 6.6):
                m.box("granite", (x-.62,y-.63,.54), (x+.62,y+.63,.7))
                for dx in (-.39,.39):
                    m.beam("slate", (x+dx,y,.66), (x+dx,y,1.43), .11)
        for i in range(6):
            x = -7.6+i*2.72
            m.box("worksite-soil", (x, -7.21, .49), (x+.30, 6.48, .55))
        for x, y in ((-4.1, 4.1), (4.1, -4.1)):
            m.box("granite", (x-1.39, y-1.28, .51), (x+1.39, y+1.28, .70))
            for offset in (-1.05, -.35, .35, 1.05):
                m.beam("slate", (x-1.35, y+offset, .75), (x+1.35, y+offset, .75), .19)
                m.beam("slate", (x+offset, y-1.25, .79), (x+offset, y+1.25, .79), .19)
    else:
        for y in (-4, .7, 5.4):
            m.frustum("painted_iron", (7.38, y), .45, 6.73, .15, .12, 12)
            m.box("ivory", (7.13, y-.26, .46), (7.63, y+.26, .65))
        for z in (2.45, 5.33):
            m.box("deck", (6.29, -4.4, z), (7.52, 5.82, z+.21))
            m.beam("golden", (7.46, -4, z+1.21), (7.46, 5.4, z+1.21), .17)
            for y in (-4, .7):
                m.beam("painted_iron", (7.38, y, z-.39), (7.38, y+4.7, z+1.13), .17)
        for y in (-4, .7, 5.4):
            m.beam("painted_iron", (7.38,y,.61), (7.38,y,6.66), .20)
            for z in (2.45, 5.33):
                m.frustum("bronze", (7.38,y), z-.19, z+.17, .23, .23, 10)
        for z in (1.45, 3.04, 4.6):
            m.beam("teak", (6.76,-3.68,z), (6.76,-2.25,z), .19)
        for y in (-3.68, -2.25):
            m.beam("teak", (6.76,y,.46), (6.76,y,5.56), .22)
        for y in (-6.24, 6.24):
            for x in (-5, -2.5, 0, 2.5, 5):
                z = 9.85 - abs(x)*.43
                m.beam("deck", (x, y, z), (x, 0, z), .23)


def bridge_materials() -> None:
    material("ivory", "#f5e2ad", rough=.82)
    material("golden", "#ffb426", rough=.52, metal=.18)
    material("girder", "#417377", rough=.47, grain=2.7, metal=.44)
    material("iron", "#3e4647", rough=.58, grain=3.5, metal=.33)
    material("zinc", "#82918d", rough=.47, metal=.56)
    material("asphalt", "#4c5055", rough=.91, grain=5.2)
    material("pier", "#bdae93", rough=.83, grain=1.5, blocks=.74)
    material("plank", "#ac8c56", rough=.88, vary=.22, grain=2.2)
    material("oak", "#9d7546", rough=.84, vary=.20, grain=1.6)
    material("weathered_plank", "#c0a475", rough=.91, vary=.23, grain=1.8)
    for name, stain, scale, amount, relief in (
        ("girder", "#775140", .75, .22, .021),
        ("pier", "#776d55", .57, .26, .048),
        ("asphalt", "#817973", 1.4, .26, .036),
        ("plank", "#795538", .85, .27, .026),
        ("weathered_plank", "#887359", .70, .22, .024),
        ("oak", "#795538", .64, .28, .029),
    ):
        weather_surface(name, stain, scale, amount, relief)


def bridge(m: Model, frame: int) -> None:
    sea = frame >= 2
    start, end = ((0, 0), (0, 0), (0, 9), (9, 0), (0, 0))[frame]
    # Run along the map diagonal and land parallel to the crossing tile edges.
    dz = math.sqrt(1.5)
    deck = Matrix(((1, 0, 0, 0), (0, 1, 0, 0),
                   (0, (start-end)/(32*dz), 1, -(start+end)/(2*dz)), (0, 0, 0, 1)))
    width = 11.25 if sea else 10.90
    structure = "girder" if sea else "teak"

    def half_width(y: float) -> float:
        return width + (12.35 - width) * min(1., max(0., (abs(y)-10)/6))

    def course(mat: str, y0: float, y1: float, z0: float, z1: float) -> None:
        a, b = half_width(y0), half_width(y1)
        top = [(-a, y0, z1), (a, y0, z1), (b, y1, z1), (-b, y1, z1)]
        points = [(x, y, z0) for x, y, _ in top] + top
        m.solid(mat, points, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                              (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], deck)

    if sea:
        for y in (-8, 8):
            # Use level masonry piers and bearings below each approach.
            pier = Matrix.Translation((0, 0, (start-end)*y/(32*dz)-(start+end)/(2*dz)))
            m.box("granite", (-5.81, y-1.38, -4.42), (5.81, y+1.38, -3.90), pier)
            m.taper("pier", (-5.67, y-1.19, -3.96), (5.67, y+1.19, -1.94), (.84, .82), pier)
            m.box("granite", (-6.11, y-1.51, -2.43), (6.11, y+1.51, -1.69), pier)
            for x in (-4.54, 4.54):
                m.box("iron", (x-.53, y-.62, -1.88), (x+.53, y+.62, -1.29), deck)
        for y0, y1 in ((-15.17, -10), (-10, 10), (10, 15.17)):
            course("girder", y0, y1, -1.42, -.24)
        for y0, y1 in ((-16.36, -10), (-10, 10), (10, 16.36)):
            course("asphalt", y0, y1, -.24, 0)
        for y in (-15.42, 0., 15.42):
            course("iron", y-.095, y+.095, -.07, .026)
        for x in (-9.66, 9.66):
            m.box("zinc", (x-.12,-15.35,0), (x+.12,15.35,.042), deck)
        for y in (-12, -8, -4, 4, 8, 12):
            m.box("ivory", (-.31, y-.97, 0), (.31, y+.97, .035), deck)
    else:
        for y in (-11.5, 11.5):
            abutment = half_width(y) - .4
            m.box("granite", (-abutment, y-.79, -2.1), (abutment, y+.79, -.42), deck)
            m.box("coping", (-abutment-.14, y-.99, -.59), (abutment+.14, y+.99, -.17), deck)
        timber = ("plank", "weathered_plank", "oak") if frame else ("plank", "plank", "weathered_plank")
        rng = Random(12+frame)
        for i in range(-16, 16):
            y0 = -16.36 if i == -16 else i
            y1 = 16.36 if i == 15 else i+.969
            course(rng.choice(timber), y0, y1, -.49, 0)
            for x in (-1, 1):
                nail = x*(half_width(i+.48)-.92)
                m.frustum("iron", (nail, i+.48), 0, .04, .103, .081, 8, deck)
    for side in (-1, 1):
        def edge(y: float, z: float, inset: float = 0.) -> tuple[float, float, float]:
            return side*(half_width(y)-inset), y, z

        for y0, y1 in ((-15.2, -10), (-10, 10), (10, 15.2)):
            m.beam(structure, edge(y0, -.76), edge(y1, -.76), .57, deck)
            m.beam("iron" if sea else structure, edge(y0, -1.30), edge(y1, -1.30), .30, deck)
        for y0, y1 in ((-13, -10), (-10, 10), (10, 13)):
            m.beam("coping" if not sea else "zinc", edge(y0, 1.39), edge(y1, 1.39), .39, deck)
        for y in (-13, -10, -5, 0, 5, 10, 13):
            x = edge(y, 0.)[0]
            m.box(structure, (x-.21, y-.21, -.43), (x+.21, y+.21, 1.61), deck)
            m.box("golden", (x-.29, y-.27, 1.61), (x+.29, y+.27, 1.76), deck)
        for y in (-10, -5, 0, 5):
            m.beam(structure, edge(y, .12), edge(y+5, 1.27), .17, deck)
            m.beam(structure, edge(y, 1.17), edge(y+5, .13), .17, deck)
            if sea:
                m.beam("iron", edge(y, -.52), edge(y+5, -1.28), .22, deck)
        for y0, y1 in ((-15.2,-10),(-10,10),(10,15.2)):
            m.beam("zinc" if sea else "coping", edge(y0,.13,.48), edge(y1,.13,.48), .24, deck)
        for y in (-13,-10,-5,0,5,10,13):
            x = edge(y,0.)[0] + side*.21
            m.box("ivory", (x-.12,y-.23,.83), (x+.12,y+.23,1.03), deck)
            if sea:
                for z in (-1.14,-.58):
                    m.box("zinc",(x-.09,y-.15,z-.09),(x+.09,y+.15,z+.09),deck)
        if sea:
            for y in (-8, 8):
                x = edge(y, -1.)[0]
                m.box("iron", (x-.24, y-.21, -1.49), (x+.24, y+.21, -.10), deck)
                for shift in (-.28, .28):
                    m.box("zinc", (x-.25, y+shift-.085, -.91), (x+.25, y+shift+.085, -.75), deck)


def resort_materials(scene: bpy.types.Scene) -> None:
    for name, color, options in (
        ("stucco", "#f0cd98", {"grain": 1.7, "vary": .24, "rough": .82}),
        ("ivory", "#fff3d9", {"grain": 1.4, "vary": .11, "rough": .66}),
        ("turquoise", "#21878c", {"grain": .83, "vary": .33, "rough": .44, "metal": .1}),
        ("aqua", "#419eac", {"rough": .62}),
        ("sky", "#68b2ba", {"rough": .3}),
        ("sea", "#165268", {"rough": .2, "metal": .28}),
        ("clay", "#c65735", {"grain": 1.15, "vary": .34, "rough": .69}),
        ("coral", "#ef3626", {"grain": 2.4, "rough": .78}),
        ("pink", "#f72675", {"rough": .69}),
        ("golden", "#ffb426", {"rough": .62}),
        ("worksite-soil", "#775037", {"grain": 2.9, "vary": .36, "rough": .94}),
        ("worksite-fill", "#a67952", {"grain": 2.1, "vary": .28, "rough": .93}),
        ("worksite-cut", "#4d382d", {"grain": 1.5, "vary": .25, "rough": .9}),
        ("painted_iron", "#3f6260", {"grain": 3.2, "rough": .51, "metal": .44}),
        ("sandstone", "#d9b47d", {"grain": 2.2, "rough": .78, "blocks": .83}),
    ):
        material(name, color, **options)
    water("pool", "#14b6cd", .42)
    for name, stain, scale, amount, relief in (
        ("stucco", "#bd9868", .49, .27, .032),
        ("sandstone", "#b89666", .8, .25, .039),
        ("paving", "#8d7961", .66, .25, .029),
        ("deck", "#9c734e", .88, .26, .02),
        ("clay", "#96442c", .72, .23, .033),
    ):
        weather_surface(name, stain, scale, amount, relief)
    sun = bpy.data.lights["sun"]
    assert isinstance(sun, bpy.types.SunLight)
    sun.color = (1, .94, .87)
    sun.energy = 3.45
    sun.angle = math.radians(7)
    assert scene.world and scene.world.node_tree
    sky = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    socket(sky.inputs, "Strength").default_value = .63


def render_resort(kind, width: int, height: int, origin: int, turn: int, path: Path,
                  *, samples: int | None = None) -> None:
    scene = sprite_scene(width, height, origin, filmic=kind is bridge)
    if samples is not None:
        getattr(scene, "cycles").samples = samples
    material("teak", "#78482b", grain=1.8)
    cycles = getattr(scene, "cycles")
    if kind is bridge:
        bridge_materials()
        scene.render.threads = 7
        cycles.samples = 112
        cycles.adaptive_threshold = .024
    else:
        resort_materials(scene)
        scene.render.threads = 4
    m = Model()
    if kind in (site, bridge):
        kind(m, turn)
        if kind is site:
            construction_detail(m, turn)
    else:
        kind(m)
        detail = {bungalow: bungalow_detail, hotel: hotel_detail, pier: pier_detail}[kind]
        detail(m)
    objects = m.finish(
        {"deck": .04, "teak": .06, "ivory": .04, "stucco": .18,
         "bronze": .04, "turquoise": .035, "coral": .035, "clay": .04, "courses": .08,
         "slate": .045, "pier": .13, "path": .035, "coping": .07, "golden": .034,
         "gold": .025, "aqua": .02}
        | ({"girder": .07, "iron": .05, "granite": .1} if kind is bridge else
           {"painted_iron": .05, "sandstone": .09})
    )
    if kind not in (site, bridge):
        for obj in objects.values():
            obj.rotation_euler.z = turn * math.pi / 2
    render_frame(path)


def main() -> None:
    with TemporaryDirectory(prefix="island-resort-") as tmp:
        strips = []
        for kind, width, height, origin, turns in (
            (bridge, 64, 48, 23, range(5)),
            (site, 64, 32, 16, (0, 1, 2)),
            (bungalow, 96, 48, 27, (0, 1)),
            (hotel, 128, 120, 94, (0,)),
            (pier, 96, 48, 27, (0, 1)),
            (pier, 96, 48, 27, (2, -1)),
        ):
            frames = []
            for turn in turns:
                path = Path(tmp) / f"{kind.__name__}{turn}.png"
                render_resort(kind, width, height, origin, turn, path)
                frames.append(str(path))
            strip = f"{tmp}/{len(strips)}.png"
            subprocess.run(["magick", *frames, "+append", strip], check=True)
            strips.append(strip)
        save_webp(ROOT / "art/bridges.webp", strips.pop(0))
        save_webp(ROOT / "art/resort-renders.webp", *strips, "-background", "none", "-gravity", "center", "-append")


if __name__ == "__main__":
    main()
