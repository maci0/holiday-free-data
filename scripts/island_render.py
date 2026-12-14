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
    material("skin-fold", "#63798d", rough=.68, vary=.2, grain=4.5)
    material("ear-inner", "#ba9198", rough=.79, vary=.25, grain=3.1)
    material("paw", "#b87239", rough=.82, grain=5.7)
    material("horn", "#2f2830", rough=.51, grain=4)
    material("scale", "#64b481", rough=.46, grain=5, vary=.32)
    material("belly", "#a7b17b", rough=.57, grain=3.8)
    material("tail-fin", "#bd572d", rough=.46, grain=6, vary=.29)
    material("fluke", "#294762", rough=.33, vary=.26, grain=2.5)
    material("throat", "#8cafb6", rough=.47, vary=.34, grain=3.8)
    material("switchgear", "#536e73", rough=.46, metal=.34, vary=.16, grain=4)
    material("condenser", "#979f91", rough=.63, metal=.22, vary=.3, grain=2.3, bands=.24)
    material("caution", "#e9b237", rough=.48, vary=.16, grain=4)
    material("discharge", "#557c9f", rough=.3, metal=.43, vary=.11, grain=3)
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
            sphere(m, "horn" if coat == "spot" else coat, foot, (size, .81*size, .64*size), IDENTITY)
            if coat == "spot":
                for j in (-1, 1):
                    sphere(m, "horn", (foot[0]+.48*size, y+j*.26*size, foot[2]-.08*size),
                           (.55*size, .31*size, .46*size), IDENTITY)
                sphere(m, "spot", knee, (.87*size, .77*size, 1.04*size), IDENTITY)
            else:
                for j in (-1, 0, 1):
                    color = "paw" if coat == "tan" else "ear"
                    nail = (foot[0]+size*(.79-.12*abs(j)), y+j*.36*size, foot[2]-.09*size)
                    sphere(m, color, nail, (size*.23, size*.24, size*.36), IDENTITY)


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
        inner = base @ Matrix.Rotation(-s*.21, 4, "X")
        sphere(m, "ear-inner", (.05, s*.76, .42), (1.61, .27, 2.48), inner)
        for i in range(5):
            dx = i*.41-.82
            a = inner @ Vector((.66, s*.97, 1.31))
            b = inner @ Vector((.22+dx*.31, s*1.01, .83))
            c = inner @ Vector((dx, s*.92, .10))
            d = inner @ Vector((1.32*dx, s*.85, -.68))
            curve(m, "hide", a, b, c, d, .095, .028)
        curve(m, "ivory", (7.66, s*1.45, 6.54), (8.69, s*2, 4.13),
              (10.44, s*2.16, 4.11), (11.64, s*2.24, 5.4), .5, .026)
        for x in (-3.8, 3.5):
            sphere(m, "hide", (x, s*1.49, 5.83), (2.05, 1.62, 2.94), IDENTITY)
    eyes(m, 8.31, 2.18, 7.7, .34)
    for s in (-1, 1):
        curve(m, "skin-fold", (7.83, s*2.32, 8.42), (8.1, s*2.38, 8.33),
              (8.61, s*2.25, 8.24), (8.92, s*2.11, 7.96), .18, .08)
        for n in range(3):
            x = -2.64+n*.83
            curve(m, "skin-fold", (x, s*3.03, 8.38), (x-.13, s*3.55, 7.82),
                  (x-.48, s*3.68, 6.82), (x-.57, s*3.51, 6.06), .12, .035)
    curl = (12.6 + cos(angle), .7*swing, 3.95 + 2.59*swing)
    curve(m, "hide", (7.8, 0, 8.79), (11.52, 0, 8.65), (8.9, 0, -1.02 + 2.4*swing), curl, 1.55, .58)
    sphere(m, "ear", curl, (.59, .6, .54), IDENTITY)
    trunk = tuple(map(Vector, ((7.8, 0, 8.79), (11.52, 0, 8.65), (8.9, 0, -1.02+2.4*swing), curl)))
    a, b, c, d = trunk
    for i in range(7):
        t = .37+i*.081
        u = 1-t
        origin = a*u**3+b*(3*t*u*u)+c*(3*t*t*u)+d*t**3
        tangent = (b-a)*u**2+(c-b)*(2*t*u)+(d-c)*t**2
        assert isinstance(tangent, Vector)
        frame = Matrix.Translation(origin.to_tuple()) @ tangent.to_track_quat("Z", "Y").to_matrix().to_4x4()
        r = 1.55*u+.58*t+.028
        m.frustum("skin-fold", (0, 0), -.038, .04, r, r, 36, frame)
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
    sphere(m, "muzzle", (-.15, 0, 3.92), (4.05, 1.88, 1.57), IDENTITY)
    sphere(m, "muzzle", (7.52, 0, z-1.22), (1.13, 1.27, .61), IDENTITY)
    sphere(m, "paw", (7.94, 0, z-1.10), (.63, .87, .14), IDENTITY)
    for s in (-1, 1):
        sphere(m, "tan", (5.36, s*1.98, z+1.74), (.77, .79, .88), IDENTITY)
        sphere(m, "mane", (5.86, s*2.1, z+1.74), (.36, .59, .51), IDENTITY)
        sphere(m, "ivory", (7.65, s*.56, z-.69), (.87, .79, .74), IDENTITY)
        sphere(m, "fur", (7.47, s*1.43, z+1.10), (.59, .43, .27), IDENTITY)
        sphere(m, "muzzle", (7.49, s*1.58, z+.08), (.59, .41, .26), IDENTITY)
        for dx, dz in ((.24, .12), (.09, -.04), (-.14, .03), (-.34, -.19)):
            sphere(m, "mane", (8.0+dx, s*(1.08-abs(dx)*.33), z-.64+dz), (.065, .068, .061), IDENTITY)
        for i in range(3):
            m.beam("pearl", (8.06, s, z-.64-i*.18), (7.3, s*2.3, z-.43-i*.36), .046)
    sphere(m, "eye", (8.27, 0, z-.24), (.45, .58, .37), IDENTITY)
    eyes(m, 7.64, 1.62, z+.55, .39)
    tip = (-8.56 + cos(angle)*.77, .58*sin(angle), 8.68 + sin(angle)*1.4)
    curve(m, "tan", (-4.19, 0, 6.09), (-8.39, 0, 2.38), (-6.93, .7, 9.15), tip, .38, .21)
    sphere(m, "mane", tip, (.76, .52, .71), IDENTITY)
    for j in range(8):
        a = j*tau/8
        curve(m, "fur", (tip[0]+.26,tip[1],tip[2]-.44),
              (tip[0]-.35,tip[1]+.42*cos(a),tip[2]+.28*sin(a)),
              (tip[0]-.59,tip[1]+.35*cos(a),tip[2]+.4*sin(a)),
              (tip[0]-.92,tip[1]+.23*cos(a),tip[2]+.7*sin(a)), .19, .012)


def giraffe(m, angle):
    legs(m, angle, "spot", 3, 1.29, 8.59, .71)
    sphere(m, "spot", (0, 0, 9.12), (5.04, 2.06, 2.65), IDENTITY)
    x, z = 5.43 + .84*sin(angle), 18.64 + .48*cos(angle)
    curve(m, "spot", (2.41, 0, 9.56), (4.16, 0, 12), (x-1.32, 0, z-1.3), (x, 0, z), 1.93, .94)
    for i in range(26):
        t = i/26
        u = 1-t
        a = u**3*2.41+3*t*u*u*4.16+3*t*t*u*(x-1.32)+t**3*x
        b = u**3*9.56+3*t*u*u*12+3*t*t*u*(z-1.3)+t**3*z
        radius = 1.93*u+.94*t
        at = (a-radius, 0, b+.31)
        fan = Matrix.Translation(at) @ Matrix.Rotation(-.38, 4, "Y")
        sphere(m, "mane" if i%5 else "fur", (-.22, 0, 0), (.64, .39, .39+.064*cos(i*2.38)), fan)
    sphere(m, "spot", (x+.51, 0, z), (2, 1.48, 1.68), IDENTITY)
    sphere(m, "muzzle", (x+2.26, 0, z-.74), (1.71, 1.23, .97), IDENTITY)
    for s in (-1, 1):
        limb(m, "tan", (x, .66*s, z+1), (x-.36, .79*s, z+2.69), .23, .18)
        for j in range(5):
            aim = j*tau/5
            sphere(m, "horn", (x-.36+.23*cos(aim), s*.79+.23*sin(aim), z+2.69+.05*cos(j)),
                   (.27,.24,.31), IDENTITY)
        turn = Matrix.Translation((x-.74, 1.35*s, z+.74)) @ Matrix.Rotation(-s*.3, 4, "Z")
        sphere(m, "tan", (0, s*.14, 0), (1.22, .68, .47), turn)
        sphere(m, "ear-inner", (.12, s*.47, .21), (.91, .29, .24), turn)
        sphere(m, "shadow", (x+3.66, .65*s, z-.55), (.19, .16, .13), IDENTITY)
        curve(m, "paw", (x+3.75, s*.45, z-.94), (x+3.58, s*.87, z-1.08),
              (x+2.78, s*1.16, z-1.11), (x+2.1, s*1.16, z-1.02), .067, .031)
        sphere(m, "muzzle", (x+1.31, s*1.05, z+.84), (.72, .45, .31), IDENTITY)
    eyes(m, x+1.45, 1.21, z+.46, .32)
    tip = (-6.07, cos(angle), 5.51+sin(angle))
    curve(m, "tan", (-4, 0, 10.16), (-6.08, 0, 9.38), (-5.33, 0, 7.66), tip, .22, .16)
    sphere(m, "mane", tip, (.38, .36, .74), IDENTITY)
    for j in (-1, 0, 1):
        m.beam("horn", tip, (tip[0]-.24, tip[1]+j*.29, tip[2]-.86), .15)


def ripple(m, x, y, radius, angle):
    for i in range(64):
        t = tau * i / 64
        r = radius * (1 + .046*sin(5*t+angle))
        at = Matrix.Translation((x+r*cos(t), y+r*sin(t), .08)) @ Matrix.Rotation(t, 4, "Z")
        sphere(m, "foam" if sin(3*t+angle) > -.24 else "aqua", (0, 0, 0),
               (.17 + .09*cos(4*t+angle), radius*.077, .106), at)


def fin(m, mat, frame, sections):
    """Loft a swept fin with an elliptical section and a thin tip."""
    m.loft(mat, [[(x+chord*cos(t), y, z+thickness*sin(t))
                  for t in (i*tau/24 for i in range(24))]
                 for x, y, z, chord, thickness in sections], frame)


def wake_ridges(m, x, y, rx, ry, phase):
    for crest in range(4):
        start = crest*tau/4 + .2*sin(phase+crest)
        for i in range(14):
            a, b = start+i*.084, start+(i+1)*.084
            r = 1+.055*cos(7*a+phase)
            height = .08+.09*sin(pi*i/14)
            m.beam("foam" if i%7 < 5 else "aqua",
                   (x+r*rx*cos(a), y+r*ry*sin(a), height),
                   (x+r*rx*cos(b), y+r*ry*sin(b), height), .11+.08*sin(pi*i/14))


def nessie(m, angle):
    x, z = 3.63 + .64*cos(angle), 8.32 + 1.31*sin(angle)
    sphere(m, "jade", (-1, 0, .77), (4.19, 2, 1.62), IDENTITY)
    ripple(m, -.55, 0, 5.46+.49*sin(angle), angle)
    wake_ridges(m, -.8, 0, 6.02+.4*sin(angle), 4.5, angle)
    curve(m, "jade", (.2, 0, 1), (3.49, 0, 2), (1.14, 0, z-.61), (x, 0, z), 1.7, .91)
    sphere(m, "jade", (x+.46, 0, z), (1.8, 1.22, 1.39), IDENTITY)
    sphere(m, "belly", (x+1.47, 0, z-.49), (1.32, 1.04, .61), IDENTITY)
    sphere(m, "scale", (x+1.59, 0, z-.14), (1.21, 1.10, .61), IDENTITY)
    curve(m, "belly", (.89, 0, .83), (4.3, 0, 2.12), (2.05, 0, z-.14), (x+.62, 0, z-.77), 1.29, .64)
    eyes(m, x+1, .92, z+.52, .4)
    for s in (-1, 1):
        frame = Matrix.Rotation(s*.31, 4, "Z")
        fin(m, "scale", frame, ((-1.22,s*1.3,1.06,1.05,.55), (-1.9,s*2.05,.61,1.25,.41),
                                (-2.21,s*2.76,.45,.66,.22), (-2.54,s*3.27,.26,.035,.035)))
        curve(m, "hedge", (x+2.64, s*.41, z-.31),
              (x+2.52,s*.88,z-.46), (x+1.75,s*1.01,z-.5), (x+1.18,s*.96,z-.4), .075, .031)
        sphere(m, "eye", (x+2.51, s*.45, z+.15), (.15,.13,.12), IDENTITY)
        curve(m, "scale", (x+.52,s*.9,z+.85), (x+.81,s*1.06,z+1.02),
              (x+1.22,s*1.05,z+.99), (x+1.43,s*.88,z+.83), .17, .071)
        for j in range(24):
            u = j%8
            v = j//8
            dx = -.98 + 1.27*u/7
            r = .75+.17*sin(u*.7+angle)
            sphere(m, "scale", (x+dx,s*(r+.1*v), z-.93+v*.57+.21*sin(u*.6)),
                   (.245,.13,.175), IDENTITY)
    for i in range(6):
        u = -3.94+i*.76
        turn = Matrix.Translation((u, 0, 2.0)) @ Matrix.Rotation(pi/2, 4, "X")
        fin(m, "caution", turn, ((0,0,0,.58,.19),(-.18,.67,0,.38,.15),
                                 (-.36,1.12-.12*abs(i-3),0,.031,.035)))
    for i in range(3):
        turn = Matrix.Translation((x-.92+i*.5, 0,z+1.02)) @ Matrix.Rotation(pi/2, 4, "X")
        fin(m, "sun", turn, ((0,0,0,.36,.23),(-.19,.33,0,.21,.11),(-.28,.66-i*.12,0,.025,.023)))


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
        m.loft("condenser", rings)
        for z, radius in ((3.25, 4.13), (6.0, 3.64), (9.12, 3.1)):
            m.frustum("slate", (x, y), z, z+.16, radius, radius-.042, 60)
        for j in range(20):
            a = j*tau/20
            swivel = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z")
            m.box("graphite", (3.51, -.27, 2.76), (4.14, .27, 3.26), swivel)
            for z in (2.86, 3.02, 3.18):
                m.box("chrome", (4.11, -.275, z), (4.18, .275, z+.035), swivel)
        ladder = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(-pi*.18, 4, "Z")
        for dy in (-.44, .44):
            m.beam("chrome", (4.98, dy, .44), (3.25, dy, 13.33), .145, ladder)
        for j in range(17):
            z = .96 + j*.72
            u = 4.98 - (z-.44)*1.73/12.89
            m.beam("chrome", (u, -.46, z), (u, .46, z), .12, ladder)
        for z, r, paint in ((2.21, 4.23, "slate"), (11.72, 3.06, "coral"), (12.42, 3.06, "ivory"),
                             (13.12, 3.18, "coral"), (13.61, 2.68, "graphite")):
            m.frustum(paint, (x, y), z, z+.51, r, r, 72)
        for n in range(5):
            u = (n/5 + t/tau + x*.17) % 1
            for w in (-1, 0, 1):
                sphere(m, "marble" if w else "foam",
                       (x-.28-u*2+.31*w*cos(2*t+n), y+.71*sin(t+n)+.33*w, 14.38+4.02*u+.21*w),
                       (1.04-.8*u, .75-.54*u, .75-.49*u), IDENTITY)
    for x in (-9, 0, 9):
        m.box("switchgear", (x-2.71, 2, .41), (x+2.71, 7.1, 5.23))
        for i in range(9):
            u = x-2.4+i*.58
            m.taper("chrome", (u, 6.88, .7), (u+.21, 7.58, 4.99), (.69, .89))
        for z in (1.21, 4.18):
            m.box("switchgear", (x-2.65, 7.44, z), (x+2.65, 7.65, z+.18))
        for side in (-1, 1):
            at = x+side*2.72
            m.box("graphite", (at-.06, 2.37, 2.0), (at+.06, 5.86, 4.42))
            for i in range(4):
                y = 2.44+i*.79
                m.box("switchgear", (at-.14, y, 2.17), (at+.14, y+.66, 4.24))
                m.box("caution", (at-.16, y+.17, 3.53), (at+.16, y+.49, 3.86))
            for i in range(2):
                m.frustum("bronze", (x+side*2.24, 2.26+i*4.72), .42, .68, .22, .2, 12)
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
    for n, (a, b) in enumerate(zip(path, path[1:])):
        m.beam("spark", a, b, .57)
        mid = tuple((u+v)*.5 for u, v in zip(a, b))
        for side in (-1, 1):
            fork = (mid[0]+side*.66, mid[1]+side*.59, mid[2]+.62*cos(t+n*2.4))
            m.beam("aqua", a, fork, .18)
            m.beam("foam", fork, (b[0]-.32, b[1], b[2]+side*.42), .11)
    for x in (-9, 0, 9):
        curve(m, "graphite", (x, 4.1, 10.06), (x+.35, 4.81, 10.27),
              (x+1.55, 4.22, 7.48), (x+1.80, 4.21, 5.52), .22, .17)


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
        for z, r in ((.78, 11.4), (3.7, 11.39), (4.7, 11.48)):
            m.frustum("switchgear", (x, 0), z, z+.17, r, r, 72)
        ladder = center @ Matrix.Rotation(-pi*.36, 4, "Z")
        for dy in (-.42, .42):
            m.beam("caution", (11.56, dy, .42), (11.76, dy, 6.94), .15, ladder)
        for j in range(9):
            z = .85+j*.67
            m.beam("chrome", (11.61, -.46, z), (11.61, .46, z), .13, ladder)
        rotor = center @ Matrix.Rotation(t, 4, "Z")
        m.box("pearl", (-10.92, -.52, 6.07), (10.92, .52, 6.58), rotor)
        for s in (-1, 1):
            m.beam("sun", (-10.87, s*.51, 7.69), (10.87, s*.51, 7.69), .16, rotor)
            for k in range(-5, 6):
                m.beam("graphite", (k*2, s*.51, 6.46), (k*2, s*.51, 7.76), .12, rotor)
                if k < 5:
                    m.beam("switchgear", (k*2, s*.5, 6.49), (k*2+2, s*.5, 7.62), .15, rotor)
            m.beam("chrome", (-10.82, s*.47, 6.58), (10.82, s*.47, 6.58), .16, rotor)
        for j in range(-16, 17):
            m.box("discharge", (j*.63-.14, -.47, 6.5), (j*.63+.14, .47, 6.65), rotor)
        for j in (6.9, 10.53):
            m.frustum("graphite", (j, 0), 6.68, 7.21, .42, .38, 16, rotor)
        m.box("coral", (7.33, -.84, 6.47), (10.4, .84, 7.86), rotor)
        m.frustum("navy", (x, 0), 7.11, 7.84, 1.31, 1.31)
        m.frustum("chrome", (x, 0), 7.68, 7.91, 1.41, 1.35, 28)
        m.frustum("switchgear", (x, 0), 7.9, 8.41, .94, .84, 32)
        for k in range(8):
            a = k*tau/8
            m.frustum("chrome", (x+1.13*cos(a), 1.13*sin(a)), 7.87, 8.02, .112, .1, 10)
        for j in range(24):
            a = t - .16 - .51*j/24
            r = 4.6 + 4.87 * abs(sin(j*3.1 + t))
            sphere(m, "foam", (x+r*cos(a), r*sin(a), 5.77), (.33, .31, .16), IDENTITY)
    for y in (-12.09, 12.09):
        m.beam("azure", (-21, y, 1.43), (21, y, 1.43), .94)
        for x in range(-20, 21, 5):
            m.box("chrome", (x-.23, y-.58, .41), (x+.23, y+.58, 2.01))
            m.frustum("discharge", (x, y), .37, .55, .84, .82, 24)
        for x in (-18, -6, 6, 18):
            elbow = (x, y*.96, 2.0)
            curve(m, "discharge", (x, y, 1.45), elbow, (x, y*.91, 2.13),
                  (x, y*.74, 2.13), .37, .34)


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
        turn = Matrix.Translation((x,0,.25)) @ Matrix.Rotation(pi/2,4,"X")
        tip = 5.98+.47*sin(t)
        fin(m, "fluke", turn, ((-.85,0,0,2.87,.64),(-.32,1.75,0,2.22,.53),
                               (-.61,3.55,0,1.49,.36),(-1.09,4.75,0,.94,.19),
                               (-1.95,tip,0,.052,.036)))
        for s in (-1, 1):
            curve(m, "throat", (x+1.86,s*.45,.87), (x+1.4,s*.56,2.38),
                  (x+.02,s*.32,4.82), (x-1.74,s*.065,tip), .12, .024)
            frame = Matrix.Translation((x-1.39,0,.23))
            fin(m, "whale", frame, ((0,s*.73,0,1.44,.27),(-.73,s*1.38,.13,.99,.18),
                                   (-1.39,s*2.28,.27,.58,.12),(-1.89,s*3.48,.38,.065,.045)))
            for j in range(13):
                u = x-1-.88*j
                v = s*(1.84+j*.23+.32*cos(2*j+t))
                sphere(m, "aqua" if j % 3 else "foam", (u,v,.11), (.77,.33,.16), IDENTITY)
                if j%3 == 0:
                    sphere(m, "foam", (u-.48,v+.41*s,.17), (.38,.22,.19), IDENTITY)
        return
    eyes(m, x+.64*length, width*.817, .31*height, .53)
    for s in (-1, 1):
        fluke = Matrix.Translation((x-length+.96, 0, 1.12+1.01*cos(t)))
        fluke @= Matrix.Rotation(.44+.18*sin(t), 4, "Y")
        fin(m, "fluke", fluke, ((-.23,s*.08,0,1.6,.61), (-.94,s*2.04,.14,1.55,.52),
                                (-2.18,s*4.06,.23,1.04,.32),(-3.1,s*5.17,.28,.58,.19),
                                (-4.06,s*5.81,.39,.059,.045)))
        curve(m, "whale", fluke @ Vector((.9,s*.37,.36)), fluke @ Vector((.78,s*2.21,.46)),
              fluke @ Vector((-1.06,s*4.83,.49)), fluke @ Vector((-4,s*5.8,.46)), .19, .042)
        frame = Matrix.Translation((x+.31*length,0,.42))
        fin(m, "whale", frame, ((0,s*.63*width,0,2.08,.54),(-1.04,s*.94*width,.12,1.78,.44),
                                (-3.15,s*1.12*width,.03,1.07,.24),(-4.63,s*1.28*width,-.04,.06,.06)))
        for j in range(4):
            z = (.10+.042*j)*height
            curve(m, "throat", (x+.88*length,s*.53*width,z+.1),
                  (x+.76*length,s*.78*width,z+.01),(x+.48*length,s*.91*width,z),
                  (x+(.29+.035*j)*length,s*.93*width,z+.062), .12, .041)
        curve(m, "aqua", (x+.72*length, s*.79*width, .18*height), (x+.93*length, s*.55*width, .28*height),
              (x+.993*length, s*.22*width, .18*height), (x+.99*length, 0, .18*height), .19, .16)
        for j in range(11):
            a = (j-5) * .14
            sphere(m, "slate", (x+length*.88*cos(a), width*s*.59*sin(a), height*.466), (.26, .26, .21), IDENTITY)
    blow = (x+length*.29, 0, height*.966)
    sphere(m, "fluke", (blow[0], 0, blow[2]-.06), (1.57, 1.02, .37), IDENTITY)
    for s in (-1, 1):
        sphere(m, "graphite", (blow[0]+.17, s*.33, blow[2]+.17), (.94, .28, .17), IDENTITY)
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
        trim = ("caution", "sun", "tail-fin")[i]
        fin(m, trim, base @ Matrix.Rotation(pi/2,4,"X"),
            ((-.14,1.32,0,2.29,.29),(-.39,2.15,0,1.96,.24),(-1.03,2.74,0,1.01,.13),
             (-1.91,3.14,0,.62,.071),(-2.46,3.48,0,.05,.025)))
        for j in range(5):
            dx = j*.48
            m.beam("tail-fin", (-1.53+dx, -.22, 1.75),
                   (-2.28+.62*dx,-.098,3.18-.37*dx), .064, base)
        sphere(m, "shadow", (3.81, 0, -.14), (.29, .94, .26), base)
        for j in range(3):
            m.frustum("ivory", (4.03, .46*(j-1)), -.28, .082, .014, .19, 24, base)
        sphere(m, "sun", (.57, 0, -.83), (3.41, 1.52, 1.71), base)
        tail = base @ Matrix.Translation((-2.92, 0, 0)) @ Matrix.Rotation(.49*sin(3*t+i), 4, "Z")
        for s in (-1, 1):
            fin(m, "tail-fin", tail @ Matrix.Rotation(pi/2,4,"X"),
                ((-.24,0,0,.97,.33),(-1.22,s*.75,0,1.31,.23),(-1.9,s*1.48,0,1.12,.13),
                 (-2.81,s*2.2,.03,.052,.041)))
            for j in range(3):
                m.beam("sun", (-.37,-.26,.09), (-2.71+.43*j,-.13,s*(1.82-.42*j)), .068,tail)
        for s in (-1, 1):
            sphere(m, "pearl", (2.27, s*1.21, .6), (.81, .35, .84), base)
            sphere(m, "eye", (2.49, s*1.42, .68), (.47, .26, .59), base)
            curve(m, "horn", base @ Vector((1.79,s*1.49,1.27)),
                  base @ Vector((1.18,s*1.63,.91)), base @ Vector((1.25,s*1.61,.09)),
                  base @ Vector((1.79,s*1.47,-.49)), .13, .055)
            fin(m, trim, base @ Matrix.Rotation(s*.18,4,"X"),
                ((.46,s*1.41,.11,.82,.27),(-.31,s*1.84,.28,1.02,.21),
                 (-1.03,s*2.33,.24,.71,.13),(-1.93,s*2.53,.02,.047,.05)))
            for j in range(4):
                for k in range(3):
                    u = -.98+j*.58+(k%2)*.21
                    v = 1.42+.18*cos(u*.91)-.058*k*k
                    sphere(m, paint if (j+k)%3 else trim, (u,s*v,.38+.44*k),
                           (.38,.14,.28),base)
        ripple(m, x, y, 5.01+.62*cos(t+i), a)
        wake_ridges(m, x-.3, y, 5.5, 4.3, a)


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
