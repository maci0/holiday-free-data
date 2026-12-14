"""Render the island's wildlife, moving plant equipment and court games in Cycles."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fleet_render import limb, paints
from garden_render import tennis, water
from utility_animation import SPORT_SEQUENCES
from landmark_render import IDENTITY, MATERIALS, ROOT, Model, linear, material, render_frame, save_sheet, setup, socket, sphere


def palette():
    paints()
    for name, color in (("hide", "#8698ac"), ("ear", "#637695"), ("tan", "#e5983e"),
                        ("mane", "#873412"), ("fur", "#c46222"), ("ivory", "#fff0ce"),
                        ("muzzle", "#f6ce84"), ("spot", "#ffca59"), ("clay", "#d65932")):
        material(name, color, vary=.24, grain=4, rough=.74)
    material("eye", "#171223", vary=.02, rough=.14, metal=.18)
    material("jade", "#11997c", rough=.31, grain=2.5)
    material("whale", "#375775", rough=.23, metal=.14, vary=.35, grain=.95)
    material("aqua", "#63d6d7", rough=.15, metal=.22)
    material("spark", "#6cdeff", glow=2.4)
    material("ball", "#e4ff28", glow=.42)
    # Distance to cell borders leaves pale seams between irregular patches of coat.
    tree = MATERIALS["spot"].node_tree
    assert tree
    cells = tree.nodes.new("ShaderNodeTexVoronoi")
    assert isinstance(cells, bpy.types.ShaderNodeTexVoronoi)
    assert cells.inputs and cells.outputs
    cells.feature = "DISTANCE_TO_EDGE"
    socket(cells.inputs, "Scale").default_value = .59
    coord = next(n for n in tree.nodes if n.type == "TEX_COORD")
    tree.links.new(coord.outputs["Object"], cells.inputs["Vector"])
    coat = tree.nodes.new("ShaderNodeMixRGB")
    socket(coat.inputs, "Color2").default_value = linear("#9d461d")
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    color_input = socket(shader.inputs, "Base Color")
    tree.links.new(color_input.links[0].from_socket, coat.inputs["Color1"])
    edge = tree.nodes.new("ShaderNodeMapRange")
    socket(edge.inputs, "From Min").default_value = .052
    socket(edge.inputs, "From Max").default_value = .088
    tree.links.new(cells.outputs["Distance"], edge.inputs["Value"])
    tree.links.new(edge.outputs["Result"], coat.inputs["Fac"])
    tree.links.new(coat.outputs["Color"], shader.inputs["Base Color"])


def curve(m, mat, a, b, c, d, r0, r1):
    """Sweep a tapered tube along a cubic spine."""
    a, b, c, d = map(Vector, (a, b, c, d))
    rings = []
    for i in range(33):
        t = i / 32
        u = 1 - t
        center = a * u**3 + b * (3*t*u*u) + c * (3*t*t*u) + d * t**3
        tangent = (b-a) * u**2 + (c-b) * (2*t*u) + (d-c) * t**2
        assert isinstance(tangent, Vector)
        x = tangent.cross(Vector((0, 1, 0)))
        assert isinstance(x, Vector)
        x.normalize()
        y = tangent.normalized().cross(x)
        assert isinstance(y, Vector)
        rings.append([center + (x * cos(j * tau / 40) + y * sin(j * tau / 40)) * (r0*u + r1*t)
                      for j in range(40)])
    m.loft(mat, rings)


def eyes(m, x, offset, z, r):
    for s in (-1, 1):
        sphere(m, "eye", (x, offset*s, z), (r, r, r*1.17), IDENTITY)
        sphere(m, "dial", (x+r*.46, (offset+r*.78)*s, z+r*.5), (r*.3,)*3, IDENTITY)


def legs(m, angle, coat, hip, width, height, size):
    for end in (-1, 1):
        for side in (-1, 1):
            step = angle + pi * (end != side) + end * .42
            reach = size * sin(step) * 1.25
            lift = max(0., cos(step)) * size * .62
            x, y = end * hip, side * width
            knee = (x + reach * .44 - end * .36, y, height * .51 + lift)
            foot = (x + reach, y, .55 * size + lift)
            limb(m, coat, (x, y, height), knee, size * 1.23, size * .73)
            limb(m, coat, knee, foot, size * .74, size * .59)
            sphere(m, "bronze" if coat == "spot" else coat, foot, (size, .81*size, .64*size), IDENTITY)


def elephant(m, angle):
    swing = sin(angle)
    legs(m, angle, "hide", 3.68, 1.63, 5.64, 1.21)
    sphere(m, "hide", (0, 0, 6.65), (6.41, 3.58, 4.06), IDENTITY)
    sphere(m, "hide", (5.92, 0, 7.22), (3.6, 3.14, 3.64), IDENTITY)
    for s in (-1, 1):
        flap = Matrix.Rotation(s * (.27 + .16 * swing), 4, "Z")
        base = Matrix.Translation((4.9, s*3.11, 7.54)) @ flap
        sphere(m, "ear", (0, 0, 0), (2.35, .78, 3.24), base)
        sphere(m, "hide", (.18, s*.32, .17), (2.03, .61, 2.92), base)
        curve(m, "ivory", (7.66, s*1.45, 6.54), (8.69, s*2, 4.13),
              (10.44, s*2.16, 4.11), (11.64, s*2.24, 5.4), .5, .026)
        for x in (-3.8, 3.5):
            sphere(m, "hide", (x, s*1.49, 5.83), (2.05, 1.62, 2.94), IDENTITY)
    eyes(m, 8.31, 2.18, 7.7, .34)
    curl = (12.6 + cos(angle), .7*swing, 3.95 + 2.59*swing)
    curve(m, "hide", (7.8, 0, 8.79), (11.52, 0, 8.65), (8.9, 0, -1.02 + 2.4*swing), curl, 1.55, .58)
    sphere(m, "ear", curl, (.59, .6, .54), IDENTITY)
    for s in (-1, 1):
        sphere(m, "shadow", (curl[0]+.34, curl[1]+.27*s, curl[2]+.36), (.11, .13, .1), IDENTITY)
        for i in range(5):
            y = s*(3.98 - .036*(i-2)**2)
            curve(m, "ear", (5.8, y, 8.68-i*.32), (4.9, y, 9.32-i*.48),
                  (4.34, y, 9.29-i*.54), (3.4, y, 9.48-i*.75), .094, .034)
    tip = (-7.18, 1.7*swing, 2.29 + cos(angle)*.4)
    curve(m, "hide", (-5, 0, 7.9), (-7.8, 0, 7), (-6.5, swing, 5), tip, .34, .14)
    sphere(m, "graphite", tip, (.34, .33, .65), IDENTITY)


def lion(m, angle):
    legs(m, angle, "tan", 3.49, 1.09, 4.34, .87)
    sphere(m, "tan", (0, 0, 5.02), (5.51, 2.08, 2.58), IDENTITY)
    z = 7 + .41 * cos(angle)
    sphere(m, "mane", (4.03, 0, z), (3.09, 3.25, 3.72), IDENTITY)
    for i in range(22):
        turn = Matrix.Translation((4.53, 0, z)) @ Matrix.Rotation(tau*i/22, 4, "X")
        sphere(m, "fur" if i % 3 else "mane", (0, 2.87, 0), (1.55, .53 + .22*cos(i*3), .75), turn)
    for i in range(88):
        turn = Matrix.Translation((4.03, 0, z)) @ Matrix.Rotation(tau*i/88, 4, "X")
        reach = 3.48 + .29*cos(i*1.79)
        base = turn @ Vector((1.2, 2.39, 0))
        end = turn @ Vector((-1.28, reach, .33))
        curve(m, ("fur", "mane", "iron")[i%3], base, turn @ Vector((.9, reach, .03)),
              turn @ Vector((-.54, reach+.03, .22)), end, .26, .018)
    sphere(m, "tan", (5.83, 0, z), (2.13, 2.47, 2.47), IDENTITY)
    for s in (-1, 1):
        sphere(m, "tan", (5.36, s*1.98, z+1.74), (.77, .79, .88), IDENTITY)
        sphere(m, "mane", (5.86, s*2.1, z+1.74), (.36, .59, .51), IDENTITY)
        sphere(m, "ivory", (7.65, s*.56, z-.69), (.87, .79, .74), IDENTITY)
        for i in range(3):
            m.beam("pearl", (8.06, s, z-.64-i*.18), (7.3, s*2.3, z-.43-i*.36), .046)
    sphere(m, "eye", (8.27, 0, z-.24), (.45, .58, .37), IDENTITY)
    eyes(m, 7.48, 1.38, z+.51, .35)
    tip = (-8.56 + cos(angle)*.77, .58*sin(angle), 8.68 + sin(angle)*1.4)
    curve(m, "tan", (-4.19, 0, 6.09), (-8.39, 0, 2.38), (-6.93, .7, 9.15), tip, .38, .21)
    sphere(m, "mane", tip, (.76, .52, .71), IDENTITY)


def giraffe(m, angle):
    legs(m, angle, "spot", 3, 1.29, 8.59, .71)
    sphere(m, "spot", (0, 0, 9.12), (5.04, 2.06, 2.65), IDENTITY)
    x, z = 5.43 + .84*sin(angle), 18.64 + .48*cos(angle)
    curve(m, "spot", (2.41, 0, 9.56), (4.16, 0, 12), (x-1.32, 0, z-1.3), (x, 0, z), 1.93, .94)
    for i in range(23):
        t = i / 23
        sphere(m, "mane", (1.34 + (x-2.04)*t, 0, 11.1 + (z-11.2)*t), (.51, .41, .38), IDENTITY)
    sphere(m, "spot", (x+.51, 0, z), (2, 1.48, 1.68), IDENTITY)
    sphere(m, "muzzle", (x+2.26, 0, z-.74), (1.71, 1.23, .97), IDENTITY)
    for s in (-1, 1):
        limb(m, "tan", (x, .66*s, z+1), (x-.36, .79*s, z+2.69), .23, .18)
        sphere(m, "mane", (x-.36, .79*s, z+2.69), (.41,)*3, IDENTITY)
        sphere(m, "tan", (x-.74, 1.35*s, z+.74), (1.22, .68, .47), IDENTITY)
        sphere(m, "shadow", (x+3.66, .65*s, z-.55), (.19, .16, .13), IDENTITY)
    eyes(m, x+1.45, 1.21, z+.46, .32)
    tip = (-6.07, cos(angle), 5.51+sin(angle))
    curve(m, "tan", (-4, 0, 10.16), (-6.08, 0, 9.38), (-5.33, 0, 7.66), tip, .22, .16)
    sphere(m, "mane", tip, (.38, .36, .74), IDENTITY)


def ripple(m, x, y, radius, angle):
    for i in range(64):
        t = tau * i / 64
        r = radius * (1 + .046*sin(5*t+angle))
        at = Matrix.Translation((x+r*cos(t), y+r*sin(t), .08)) @ Matrix.Rotation(t, 4, "Z")
        sphere(m, "foam" if sin(3*t+angle) > -.24 else "aqua", (0, 0, 0),
               (.17 + .09*cos(4*t+angle), radius*.077, .106), at)


def nessie(m, angle):
    x, z = 3.63 + .64*cos(angle), 8.32 + 1.31*sin(angle)
    sphere(m, "jade", (-1, 0, .77), (4.19, 2, 1.62), IDENTITY)
    ripple(m, -.55, 0, 5.46+.49*sin(angle), angle)
    curve(m, "jade", (.2, 0, 1), (3.49, 0, 2), (1.14, 0, z-.61), (x, 0, z), 1.7, .91)
    sphere(m, "jade", (x+.46, 0, z), (1.8, 1.22, 1.39), IDENTITY)
    sphere(m, "leaf", (x+1.69, 0, z-.32), (1.12, 1, .68), IDENTITY)
    eyes(m, x+1, .92, z+.52, .34)
    for i in range(6):
        m.frustum("sun", (-3.91+i*.77, 0), 1.43, 3.21-.18*abs(i-3), .56, .039)
    for i in range(3):
        sphere(m, "sun", (x-.81+i*.5, 0, z+1.02), (.34, .21, .74-i*.13), IDENTITY)


def power(m, phase):
    t = phase * tau / 12
    m.box("slate", (-13, -9, -.74), (13, 9, .12))
    m.box("paving", (-12.89, -8.92, 0), (12.89, 8.92, .41))
    # The second arc jumps to the neighboring bank at the game's frame-seven offset.
    for x in (-7, 6):
        y = -3
        for i in range(24):
            turn = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(tau*i/24, 4, "Z")
            m.beam("bronze", (4.51, -.56, .21), (4, .56, 2.44), .26, turn)
        rings = []
        for j in range(25):
            radius = 2.91 + .00236 * (j-22)**2
            rings.append([(x + (radius+.056*cos(40*a))*cos(a), y + (radius+.056*cos(40*a))*sin(a),
                           2.22 + j*.46) for a in (tau*i/240 for i in range(240))])
        m.loft("marbleshade", rings)
        for z, r, paint in ((2.21, 4.23, "slate"), (11.72, 3.06, "coral"), (12.42, 3.06, "ivory"),
                             (13.12, 3.18, "coral"), (13.61, 2.68, "graphite")):
            m.frustum(paint, (x, y), z, z+.51, r, r, 72)
        for n in range(5):
            u = (n/5 + t/tau + x*.17) % 1
            sphere(m, "marble", (x-.28-u*2, y+.79*sin(t+n), 14.41+4.32*u),
                   (1.12-u, .96-.74*u, .93-.56*u), IDENTITY)
    for x in (-9, 0, 9):
        m.box("graphite", (x-2.71, 2, .41), (x+2.71, 7.1, 5.23))
        for i in range(9):
            m.box("chrome", (x-2.4+i*.58, 6.91, .74), (x-2.22+i*.58, 7.51, 4.94))
        m.box("chrome", (x-2.91, 1.9, 5.15), (x+2.91, 7.42, 5.54))
        for y in (3.2, 6.11):
            m.frustum("iron", (x, y), 5.54, 10.01, .54, .51)
            for n in range(5):
                m.frustum("ivory", (x, y), 6.11+n*.7, 6.51+n*.7, 1.27, .59)
            sphere(m, "gold", (x, y, 10.11), (.71,)*3, IDENTITY)
    m.beam("iron", (-9, 3.2, 10), (9, 3.2, 10), .32)
    offset = -9 if phase < 7 else 0
    path = [(offset, 6.1, 10.14), (offset+2.64, 6, 12+1.36*sin(t)),
            (offset+4.26, 6.12, 8.28+.74*cos(t)), (offset+6.7, 6.21, 12.57+1.15*sin(3*t)),
            (offset+9, 6.1, 10.14)]
    for a, b in zip(path, path[1:]):
        m.beam("spark", a, b, .67)


def treatment(m, phase):
    water("pool", "#18849a", .54)
    m.box("slate", (-24, -13, -.81), (24, 13, .27))
    m.box("paving", (-23.91, -12.94, .23), (23.91, 12.94, .43))
    for x in (-12, 12):
        t = phase * tau / 20 + x*.037
        for paint, r, z, h in (("slate", 11.3, .43, 4.8), ("ivory", 11.56, 4.81, 5.61),
                               ("pool", 10.68, 5.61, 5.73), ("chrome", 1.84, 5.72, 7.11)):
            m.frustum(paint, (x, 0), z, h, r, r, 96)
        center = Matrix.Translation((x, 0, 0))
        for j in range(32):
            turn = center @ Matrix.Rotation(j*tau/32, 4, "Z")
            m.box("coping", (11.07, -.22, .42), (11.56, .22, 4.86), turn)
            m.beam("sun", (11.21, 0, 5.46), (11.21, 0, 7.31), .13, turn)
            m.beam("sun", (11.21, -1.13, 7.3), (11.21, 1.13, 7.3), .17, turn)
        rotor = center @ Matrix.Rotation(t, 4, "Z")
        m.box("pearl", (-10.92, -.52, 6.07), (10.92, .52, 6.58), rotor)
        for s in (-1, 1):
            m.beam("sun", (-10.87, s*.51, 7.69), (10.87, s*.51, 7.69), .16, rotor)
            for k in range(-5, 6):
                m.beam("graphite", (k*2, s*.51, 6.46), (k*2, s*.51, 7.76), .12, rotor)
        m.box("coral", (7.33, -.84, 6.47), (10.4, .84, 7.86), rotor)
        m.frustum("navy", (x, 0), 7.11, 7.84, 1.31, 1.31)
        for j in range(24):
            a = t - .16 - .51*j/24
            r = 4.6 + 4.87 * abs(sin(j*3.1 + t))
            sphere(m, "foam", (x+r*cos(a), r*sin(a), 5.77), (.33, .31, .16), IDENTITY)
    for y in (-12.09, 12.09):
        m.beam("azure", (-21, y, 1.43), (21, y, 1.43), .94)
        for x in range(-20, 21, 5):
            m.box("chrome", (x-.23, y-.58, .41), (x+.23, y+.58, 2.01))


def surf(m, x, rx, ry, t):
    # Separate foam crests keep the animated silhouette open over the terrain water.
    for i in range(88):
        a = tau * i / 88
        q = .96 + .06*cos(7*a + t)
        base = Matrix.Translation((x+rx*q*cos(a), ry*q*sin(a), .08))
        turn = base @ Matrix.Rotation(a, 4, "Z")
        sphere(m, "foam" if cos(4*a-t) > -.23 else "aqua", (0, 0, 0),
               (.23+.1*sin(t+8*a), .063*rx, .18), turn)


def marine(m, phase, whale):
    t = phase * tau / 12
    rise = sin((phase+.36)*pi/12)
    x = (phase-5.5) * (1.16 if whale else 3.13)
    length = 9+6*rise if whale else 4.23+1.3*rise
    width = 4.1+2*rise if whale else 1.46
    height = 1.1+6*rise if whale else .46
    rings = []
    for j in range(25):
        a = (j/24) * 1.56
        rings.append([(x + length*cos(b)*cos(a), width*sin(b)*cos(a)*(1+.23*cos(b)),
                       .06 + height*sin(a)) for b in (tau*i/96 for i in range(96))])
    m.loft("whale", rings)
    surf(m, x, length+.86, width+.31, t)
    if not whale:
        m.loft("whale", [[(x+dx+r*cos(a), .36*r*sin(a), z)
                          for a in (tau*i/48 for i in range(48))]
                         for dx, r, z in ((0, 3.18, .17), (-.29, 2.14, 2.12), (-.18, 1.34, 3.83),
                                         (-.78, .74, 5.12+.41*sin(t)), (-1.96, .07, 6.16+.47*sin(t)))])
        for s in (-1, 1):
            for j in range(13):
                sphere(m, "aqua" if j % 3 else "foam",
                       (x-1-.88*j, s*(1.84+j*.23+.32*cos(2*j+t)), .11), (.77, .33, .16), IDENTITY)
        return
    eyes(m, x+.64*length, width*.817, .31*height, .53)
    for s in (-1, 1):
        fluke = Matrix.Translation((x-length+.4, s*2.71, 1.16+1.01*cos(t)))
        fluke @= Matrix.Rotation(s*.84, 4, "Z") @ Matrix.Rotation(.48, 4, "Y")
        sphere(m, "whale", (0, 0, 0), (1.83, 4.18, .58), fluke)
        curve(m, "aqua", (x+.72*length, s*.79*width, .18*height), (x+.93*length, s*.55*width, .28*height),
              (x+.993*length, s*.22*width, .18*height), (x+.99*length, 0, .18*height), .19, .16)
        for j in range(11):
            a = (j-5) * .14
            sphere(m, "slate", (x+length*.88*cos(a), width*s*.59*sin(a), height*.466), (.26, .26, .21), IDENTITY)
    blow = (x+length*.29, 0, height*.966)
    sphere(m, "graphite", blow, (1.1, .64, .24), IDENTITY)
    if 2 <= phase <= 9:
        burst = sin(pi*(phase-1)/9)
        for j in range(52):
            a = j * 2.4
            r = burst*(2.64 + 1.52*cos(j*1.66))
            end = (blow[0]+r*cos(a), r*sin(a), blow[2]+burst*(4.54+2.25*cos(1.79*j+t)))
            if j % 6 == 0:
                crest = (blow[0], 0, blow[2]+burst*9.4)
                curve(m, "foam" if j%12 else "aqua", blow, crest, crest, end, .42, .093)
            sphere(m, "foam" if j%3 else "aqua", end, (.21, .21, .34), IDENTITY)


def fish(m, phase):
    t = tau*phase/12
    for i, paint in enumerate(("navy", "coral", "lagoon")):
        a = t + i*tau/3
        x, y = 13*cos(a), 13*sin(a)
        base = Matrix.Translation((x, y, 1.21+.43*sin(t+i))) @ Matrix.Rotation(a+pi/2, 4, "Z")
        sphere(m, paint, (0, 0, 0), (4.06, 1.63, 2.41), base)
        m.prism("sun", [(-1.94, 1.74), (1.16, 1.74), (-1.77, 3.72)],
                -.19, .19, base @ Matrix.Rotation(pi/2, 4, "X"))
        sphere(m, "shadow", (3.81, 0, -.14), (.29, .94, .26), base)
        for j in range(3):
            m.frustum("ivory", (4.03, .46*(j-1)), -.28, .082, .014, .19, 24, base)
        sphere(m, "sun", (.57, 0, -.83), (3.41, 1.52, 1.71), base)
        tail = base @ Matrix.Translation((-2.92, 0, 0)) @ Matrix.Rotation(.49*sin(3*t+i), 4, "Z")
        m.prism("coppercoat", [(0, 0), (-2.81, 2.03), (-2.41, 0), (-2.81, -2.03)],
                -.24, .24, tail @ Matrix.Rotation(pi/2, 4, "X"))
        for s in (-1, 1):
            sphere(m, "pearl", (2.27, s*1.21, .6), (.81, .35, .84), base)
            sphere(m, "eye", (2.49, s*1.42, .68), (.47, .26, .59), base)
            sphere(m, "chrome", (.11, s*1.68, .14), (1.18, .44, .62), base)
        ripple(m, x, y, 5.01+.62*cos(t+i), a)


def court(m, variant, phase):
    tennis(m, -12, -18, 24, 36, ("lawn", "clay", "lagoon")[variant])
    if phase == 10:
        return
    t = tau*phase/10
    for s in (-1, 1):
        swing = sin(t+s*pi/2)
        x, y = 4.1*cos(t) + s*1.35*sin(t), s*(12.6+.41*sin(t))
        shirt = "coral" if s > 0 else "azure"
        for foot in (-1, 1):
            end = (x+1.56*foot+.81*sin(t), y-.32*foot, .58)
            knee = (x+.71*foot, y-s*.57, 1.94)
            limb(m, "face", end, knee, .31, .41)
            limb(m, "navy", knee, (x+.53*foot, y, 3.46), .47, .64)
            sphere(m, "pearl", end, (.56, .86, .35), IDENTITY)
        sphere(m, shirt, (x, y-.21*s, 4.29), (1.38, .91, 1.61), IDENTITY)
        sphere(m, "face", (x, y-.41*s, 6.59), (1.13, 1.06, 1.18), IDENTITY)
        sphere(m, "shadow", (x, y-.13*s, 6.93), (1.19, 1.02, 1.09), IDENTITY)
        sphere(m, "pearl", (x, y-.43*s, 7.47), (1.24, 1.19, .76), IDENTITY)
        sphere(m, shirt, (x, y-1.49*s, 7.27), (1.23, .81, .14), IDENTITY)
        for eye in (-1, 1):
            sphere(m, "eye", (x+.44*eye, y-1.38*s, 6.71), (.15,)*3, IDENTITY)
        hand = (x+2.31*s, y-s*(1.72+swing), 4.6+.87*cos(t))
        limb(m, shirt, (x-.89*s, y, 5), (x-1.96*s, y-s, 3.99), .56, .35)
        limb(m, "face", (x-1.96*s, y-s, 3.99), (x-2.12*s, y-2.18*s, 4.68), .29, .32)
        elbow = (x+2.06*s, y-s*.79, 4.33)
        limb(m, shirt, (x+s, y, 5), elbow, .49, .38)
        limb(m, "face", elbow, hand, .35, .31)
        tip = (hand[0]+1.67*s, hand[1]-s*.93, hand[2]+1.03)
        m.beam("graphite", hand, tip, .36)
        racket = Matrix.Translation(tip) @ Matrix.Rotation(-pi*.27, 4, "X")
        for i in range(24):
            m.box("sun", (1.17, -.21, -.17), (1.48, .21, .17), racket @ Matrix.Rotation(i*tau/24, 4, "Z"))
        for j in range(-2, 3):
            m.beam("ivory", (-1, .39*j, 0), (1, .39*j, 0), .072, racket)
            m.beam("ivory", (.39*j, -1, 0), (.39*j, 1, 0), .072, racket)
    # Five frames per volley, with the endpoints on the two racket faces.
    travel = 1 - 2*min(phase, 10-phase)/5
    height = 5.63 + .87*travel + 2.8*(1-travel**2)
    sphere(m, "ball", (8.08*travel, 8.95*travel, height), (.93,)*3, IDENTITY)


ANIMALS = (elephant, lion, giraffe, nessie)


def render(index, path):
    setup(32)
    palette()
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    m = Model()
    scene.render.resolution_x = scene.render.resolution_y = 896
    if index < 32:
        if index < 12:
            power(m, index)
            rotation = -66 if index < 7 else -24
            scene.camera.data.ortho_scale = 37
            scene.camera.data.shift_y = .18
        else:
            treatment(m, index-12)
            rotation = 108
            scene.camera.data.ortho_scale = 59
            scene.camera.data.shift_y = .068
    elif index < 64:
        group, phase = divmod(index-32, 8)
        ANIMALS[group](m, phase * tau / 8)
        scene.camera.data.ortho_scale = (31, 23, 27, 18)[group]
        scene.camera.data.shift_y = (5.15, 5.49, 10.33, 4.13)[group] / scene.camera.data.ortho_scale
        scene.camera.data.shift_x = -.084 if not group else 0
        rotation = (-32, 110, 120, 116)[group]
        scene.camera.rotation_euler.x = 1.32 if group < 3 else pi/3
        scene.camera.location = scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 300))
    else:
        row, phase = divmod(index-64, 12)
        scene.render.resolution_x, scene.render.resolution_y = 1240, 640
        scene.camera.data.ortho_scale = 62
        scene.camera.data.shift_y = .025
        rotation = 0
        if row in (1, 2):
            rotation = 116
            marine(m, phase, row == 2)
        elif row == 5:
            fish(m, phase)
        else:
            variant = (0, 3, 4).index(row)
            rotation = (0, 90, 0)[variant]
            court(m, variant, phase)
    objects = m.finish({"chrome": .06, "graphite": .06, "sun": .045, "ivory": .03})
    for obj in objects.values():
        obj.rotation_euler.z = rotation * pi / 180
    render_frame(path)


def save_renders(folder):
    utilities = [str(folder / f"{i:03}.png") for i in range(64)]
    sports = [str(folder / f"{64+row*12+i:03}.png") if i < len(group) else "null:"
              for row, group in enumerate(SPORT_SEQUENCES) for i in range(12)]
    save_sheet(utilities, 8, ROOT / "art/utility-wildlife-animations.webp")
    save_sheet(sports, 12, ROOT / "art/island-activities.webp")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="holiday-island-") as directory:
        folder = Path(directory)
        for index in range(64 + len(SPORT_SEQUENCES)*12):
            if index >= 64:
                row, phase = divmod(index-64, 12)
                if phase >= len(SPORT_SEQUENCES[row]):
                    continue
            render(index, folder / f"{index:03}.png")
        save_renders(folder)
