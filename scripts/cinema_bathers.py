"""Holidaymakers in swimwear, with their beach props and a visiting butterfly."""

from collections.abc import Callable
from math import atan2, cos, exp, hypot, pi, sin, tau

import bpy
from cinema_guest import Guest, finish, guest
from cinema_lagoon import empty, mesh
from cinema_pensioner import ball, curve, eyelids, paint, stroke
from landmark_render import MATERIALS, linear
from mathutils import Matrix, Vector

# Height, forward offset, depth and half-width of each torso ring.
TORSOS = {
    "athlete": ((.80, -.02, .088, .125), (.87, -.02, .108, .152), (.95, -.014, .102, .146), (1.04, -.008, .096, .134),
                (1.14, -.006, .104, .147), (1.25, -.010, .128, .190), (1.34, -.014, .130, .226), (1.405, -.016, .104, .205),
                (1.455, -.010, .073, .118), (1.50, .002, .064, .073), (1.56, .012, .060, .066)),
    "portly": ((.80, -.02, .092, .132), (.87, -.004, .124, .168), (.94, .026, .162, .188), (1.03, .046, .184, .198),
               (1.12, .038, .172, .194), (1.23, .010, .136, .188), (1.33, -.010, .116, .200), (1.405, -.014, .092, .178),
               (1.455, -.008, .068, .100), (1.50, .003, .060, .066), (1.56, .013, .058, .062)),
    "slim": ((.80, -.02, .085, .125), (.87, -.02, .105, .154), (.95, -.016, .100, .154), (1.04, -.012, .092, .137),
             (1.14, -.010, .097, .141), (1.25, -.011, .109, .166), (1.34, -.014, .108, .192), (1.405, -.014, .086, .172),
             (1.455, -.008, .060, .090), (1.50, .003, .052, .058), (1.56, .013, .052, .055)),
    "swimmer": ((.80, -.02, .090, .135), (.87, -.022, .110, .163), (.95, -.018, .102, .154), (1.05, -.010, .086, .120),
                (1.14, -.008, .092, .125), (1.25, .000, .110, .143), (1.34, -.010, .094, .160), (1.405, -.013, .072, .147),
                (1.455, -.007, .049, .076), (1.50, .003, .044, .048), (1.56, .013, .045, .047)),
}
LIMBS = {"athlete": 1.24, "portly": 1.10, "slim": .94, "swimmer": .82}


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q)*(1-ease(c, d, q))


def bump(value: float, center: float, width: float) -> float:
    return exp(-((value-center)/width)**2)


def flesh(name, rings, mats, parent, *, sides=64, steps=8, sculpt=None, index=None):
    """Skin over vertical rings of height, forward offset, depth and half-width."""
    vertices = []
    rows = curve(rings, steps)
    for z, x, depth, wide in rows:
        for j in range(sides):
            a = tau*j/sides
            grow = 1+(sculpt(z, a) if sculpt else 0)
            vertices.append((x+depth*grow*cos(a), wide*grow*sin(a), z))
    faces: list[tuple[int, ...]] = [
        (i*sides+j, i*sides+(j+1) % sides, (i+1)*sides+(j+1) % sides, (i+1)*sides+j)
        for i in range(len(rows)-1) for j in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple(range(len(vertices)-sides, len(vertices)))]
    obj = mesh(name, vertices, faces, mats, [index(vertices, f) for f in faces] if index else None, True)
    obj.parent = parent
    return obj


def bather(build: str, *, skin: str, hair: str, suit: tuple[float, float, float], smile=False, sandals=True, inseam=.165, rise=.925,
           ) -> tuple[Guest, Callable[[float], None]]:
    """Dress the articulated guest for the beach. Returns the figure and its blink control."""
    actor = guest((0, 0, 0), outfit="beach", skin=skin, shirt=skin, trousers=skin, hair=hair, smile=smile)
    pairs = ((actor.left_arm, actor.left_elbow, actor.left_leg, actor.left_knee, 1),
             (actor.right_arm, actor.right_elbow, actor.right_leg, actor.right_knee, -1))
    for holder in (actor.root, *(part for row in pairs for part in row[:4])):
        for child in list(holder.children):
            if child.type == "MESH":
                bpy.data.objects.remove(child)
    body = MATERIALS[finish("skin", skin, .64)]
    fabric = paint(f"{build} swimwear", suit, rough=.72, relief=.004, grain=90)
    piping = paint(f"{build} swimwear trim", tuple(min(1., .45+c*.6) for c in suit), rough=.7)
    muscle = build == "athlete"

    def torso(z, a):
        front, y = cos(a), sin(a)
        value = -.10*bump(z, 1.035, .013)*bump(y, 0, .085)*(front > 0)
        if muscle and front > 0:
            value += .17*bump(z, 1.315, .052)*(bump(y, .43, .25)+bump(y, -.43, .25))
            value -= .055*bump(y, 0, .07)*ease(1.0, 1.06, z)*(1-ease(1.35, 1.40, z))
            for row in (1.045, 1.105, 1.165):
                value += .055*bump(z, row, .021)*(bump(y, .24, .12)+bump(y, -.24, .12))
        elif build == "portly" and front > 0:
            value += .07*bump(z, 1.29, .05)*(bump(y, .45, .25)+bump(y, -.45, .25))
        if front < 0:
            value -= .06*bump(y, 0, .11)*ease(.98, 1.06, z)*(1-ease(1.36, 1.42, z))
            value += .05*bump(z, 1.31, .06)*(bump(y, .5, .22)+bump(y, -.5, .22))
        return value

    if build == "swimmer":
        def dressed(vertices, face):
            x, y, z = (sum(vertices[i][axis] for i in face)/len(face) for axis in range(3))
            neck = 1.345-.055*(1-min(1., abs(y)/.075)**2) if x > 0 else 1.25
            return int(z < neck and abs(y) < .150)

        flesh("Swimsuit figure", TORSOS[build], [body, fabric], actor.root, sides=128, steps=16, sculpt=torso, index=dressed)
        for side in (-1, 1):
            stroke("Swimsuit strap", curve([(.088, side*.076, 1.335), (.070, side*.088, 1.395), (.020, side*.092, 1.432),
                                            (-.045, side*.085, 1.405), (-.092, side*.070, 1.31), (-.103, side*.055, 1.245)], 5),
                   [.0085]*26, fabric, actor.root)
    else:
        flesh("Bare torso", TORSOS[build], [body], actor.root, sculpt=torso)
        waist = [ring for ring in curve(TORSOS[build], 8) if ring[0] < rise]
        flesh("Swimming trunks", [(z, x, depth+.008, wide+.008) for z, x, depth, wide in waist], [fabric], actor.root, steps=1)
        z, x, depth, wide = waist[-1]
        stroke("Waistband", [(x+(depth+.009)*cos(tau*i/48), (wide+.009)*sin(tau*i/48), z) for i in range(49)],
               [.010]*49, piping, actor.root)
        for side in (-1, 1):
            stroke("Drawstring", [(x+depth+.015, side*.005, z), (x+depth+.019, side*.016, z-.028),
                                  (x+depth+.014, side*.012, z-.066)], [.0035]*3, piping, actor.root, 8)

    size = LIMBS[build]
    for arm, elbow, leg, knee, side in pairs:
        arm.location.y = side*(TORSOS[build][6][3]-.008 if muscle else TORSOS[build][6][3]-.010)
        swell = 1.10 if muscle else 1.
        flesh("Upper arm", [(z, x, r*size, r*size) for z, x, r in (
            (.052, 0, .026), (.030, 0, .052), (-.02, 0, .062), (-.08, .003, .057), (-.145, .006, .054*swell),
            (-.215, .003, .044), (-.272, .003, .041), (-.288, .003, .030))], [body], arm, sides=36, steps=5)
        flesh("Forearm", [(z, x, r*size, r*size*.96) for z, x, r in (
            (.034, .002, .028), (.012, .002, .042), (-.05, .004, .046), (-.11, .004, .042), (-.18, .006, .032),
            (-.226, .007, .0275), (-.245, .007, .022))], [body], elbow, sides=32, steps=5)
        thigh = [(z, x, r*(size+1)/2, r*(size+1)/2) for z, x, r in (
            (.060, -.004, .070), (.010, -.006, .092), (-.09, .002, .092), (-.20, .008, .080), (-.31, .011, .066),
            (-.40, .012, .057), (-.445, .010, .046))]
        flesh("Thigh", thigh, [body], leg, sides=40, steps=5)
        if build != "swimmer":
            hem = [ring for ring in curve(thigh, 6) if ring[0] > -inseam]
            flesh("Trunk leg", [(z, x, r+.009+.012*max(0., -z/inseam), wide+.009+.012*max(0., -z/inseam))
                                for z, x, r, wide in hem], [fabric], leg, sides=40, steps=1)
            z, x, r, wide = hem[-1]
            stroke("Trunk hem", [(x+(r+.020)*cos(tau*i/36), (wide+.020)*sin(tau*i/36), z+.004) for i in range(37)],
                   [.0055]*37, piping, leg, 8)
        flesh("Calf", [(z, x, r*(size+1)/2, r*(size+1)/2) for z, x, r in (
            (.034, .003, .024), (.008, .004, .040), (-.022, .001, .0475), (-.060, -.006, .055), (-.13, -.018, .062), (-.23, -.014, .049),
            (-.32, -.004, .036), (-.375, 0, .034), (-.412, .004, .038))], [body], knee, sides=36, steps=5)
        foot = curve([(-.052, 0, -.398, .020, .022), (-.034, 0, -.399, .034, .037), (.010, 0, -.391, .036, .046),
                      (.065, side*-.002, -.405, .041, .033), (.115, side*-.004, -.416, .047, .022),
                      (.150, side*-.004, -.421, .045, .016), (.162, side*-.004, -.424, .034, .010)], 5)
        vertices = [(x, y+wide*cos(tau*j/32), z+tall*sin(tau*j/32)) for x, y, z, wide, tall in foot for j in range(32)]
        faces: list[tuple[int, ...]] = [(i*32+j, (i+1)*32+j, (i+1)*32+(j+1) % 32, i*32+(j+1) % 32)
                                        for i in range(len(foot)-1) for j in range(32)]
        faces += [tuple(range(32)), tuple(reversed(range(len(vertices)-32, len(vertices))))]
        mesh("Bare foot", vertices, faces, [body], smooth=True).parent = knee
        for i in range(5):
            y = side*(-.034+.0165*i)
            ball("Toe", (.171-.0045*i-.0012*i*i, y, -.424), (.019-.0015*i, .0105-.0008*i, .0105-.0006*i), body, knee)
        if sandals:
            outline = [(-.072, -.030), (-.060, .034), (.03, .043), (.12, .056), (.178, .040), (.197, 0), (.180, -.042),
                       (.11, -.052), (.02, -.041), (-.060, -.036)]
            top = [(x, y, -.434) for x, y in outline]
            sole = mesh("Flip-flop sole", [*top, *((x, y, -.449) for x, y, _ in top)],
                        [tuple(range(9, -1, -1)), tuple(range(10, 20)), *((i, (i+1) % 10, (i+1) % 10+10, i+10) for i in range(10))],
                        [fabric])
            sole.parent = knee
            for end in (-1, 1):
                stroke("Flip-flop strap", curve([(.130, side*-.018, -.408), (.085, end*.034, -.386), (.022, end*.044, -.432)], 6),
                       [.006]*13, piping, knee, 8)
    return actor, eyelids(actor.head, tuple(c*.80 for c in linear(skin)[:3]))


def fist(actor: Guest, side: int, skin: str) -> None:
    """Close one hand around an axis running across the palm."""
    hand = actor.left_hand if side > 0 else actor.right_hand
    for child in list(hand.children):
        bpy.data.objects.remove(child)
    body = MATERIALS[finish("skin", skin, .64)]
    ball("Closed palm", (-.004, 0, -.040), (.026, .040, .043), body, hand)
    for i in range(4):
        y = (i-1.5)*.0175
        stroke("Curled finger", curve([(-.004, y, -.068), (.018, y, -.094), (.050, y, -.088), (.056, y, -.058),
                                       (.036, y, -.042)], 5), [.0108]*21, body, hand, 12)
    stroke("Thumb", curve([(.002, side*-.030, -.022), (.034, side*-.036, -.030), (.060, side*-.022, -.052)], 5),
           [.0125, *[.012]*9, .010], body, hand, 12)


def aim_head(actor: Guest, target, amount: float, rest=(0., 0.)) -> None:
    """Turn the head part of the way from its rest pose towards a world position."""
    bpy.context.view_layer.update()
    line = actor.root.matrix_world.inverted() @ Vector(target)-actor.head.location
    yaw = max(-1.25, min(1.25, atan2(line.y, line.x)))
    pitch = max(-.5, min(.72, atan2(line.z, hypot(line.x, line.y))))
    actor.head.rotation_euler = (0, -(rest[1]+(pitch-rest[1])*amount), rest[0]+(yaw-rest[0])*amount)


def dumbbell(hand) -> None:
    chrome = paint("Knurled steel bar", (.55, .56, .57), rough=.27, metal=.85)
    iron = paint("Enamelled dumbbell plates", (.055, .10, .17), rough=.34)
    rim = paint("Dumbbell plate rim", (.74, .72, .66), rough=.42)
    rig = empty("Dumbbell")
    rig.parent, rig.location = hand, (.030, 0, -.066)
    stroke("Bar", [(0, -.155, 0), (0, .155, 0)], [.0135]*2, chrome, rig, 20)
    for side in (-1, 1):
        for y, r, half in ((.078, .074, .016), (.112, .062, .015), (.138, .024, .008)):
            stroke("Weight plate", [(0, side*y-half, 0), (0, side*y-half*.7, 0), (0, side*y+half*.7, 0), (0, side*y+half, 0)],
                   [r*.92, r, r, r*.92], iron if r > .03 else chrome, rig, 44)
        stroke("Painted ring", [(.052*cos(tau*i/40), side*.0955, .052*sin(tau*i/40)) for i in range(41)], [.0035]*41, rim, rig, 6)


def iced_drink():
    glass = bpy.data.materials.new("Clear tumbler")
    glass.use_nodes = True
    shader = glass.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (.93, .97, .96, 1)
    shader.inputs["Roughness"].default_value = .05
    shader.inputs["Alpha"].default_value = .28
    juice = paint("Mango punch", (.93, .33, .035), rough=.22)
    straw = paint("Striped paper straw", (.80, .10, .075), rough=.6)
    umbrella = paint("Paper parasol", (.10, .53, .50), rough=.8)
    fruit = paint("Orange slice", (.95, .47, .05), rough=.5)
    rind = paint("Orange rind", (.88, .27, .018), rough=.55)
    rig = empty("Fruit punch")
    stroke("Tumbler", [(0, 0, -.060), (0, 0, -.054), (0, 0, .070)], [.028, .031, .040], glass, rig, 40)
    stroke("Punch", [(0, 0, -.052), (0, 0, .046)], [.027, .0345], juice, rig, 40)
    stroke("Straw", [(-.018, .004, -.04), (.020, -.004, .118), (.052, -.006, .134)], [.0042]*3, straw, rig, 12)
    stroke("Orange slice", [(-.034, -.0035, .073), (-.034, .0035, .073)], [.027]*2, fruit, rig, 32)
    stroke("Rind", [(-.034+.027*cos(tau*i/32), 0, .073+.027*sin(tau*i/32)) for i in range(33)], [.0042]*33, rind, rig, 8)
    stroke("Parasol stick", [(-.004, .022, .02), (.004, .040, .128)], [.0016]*2, straw, rig, 6)
    canopy = [(.004+.042*cos(tau*i/16), .040+.042*sin(tau*i/16), .112) for i in range(16)]
    mesh("Parasol", [(.004, .040, .134), *canopy], [(0, i+1, (i+1) % 16+1) for i in range(16)], [umbrella]).parent = rig
    return rig


def sun_banner(length=5.4, height=.92, columns=54):
    """Tow line and pennant with a sun motif. Its cloth trails along local -X."""
    cream = paint("Banner canvas", (.86, .78, .58), rough=.82)
    coral = paint("Banner coral edge", (.75, .10, .045), rough=.8)
    gold = paint("Banner sun", (.95, .50, .035), rough=.75)
    cord = paint("Tow line", (.13, .12, .10), rough=.8)
    rows = 24
    faces = [(i*(rows+1)+j, (i+1)*(rows+1)+j, (i+1)*(rows+1)+j+1, i*(rows+1)+j+1) for i in range(columns) for j in range(rows)]

    def motif(i, j):
        u, v = (i+.5)/columns*length, ((j+.5)/rows-.5)*height
        if abs(v) > height*.40:
            return 1
        for k in range(5):
            x, y = u-(.72+k*.98), v
            r = hypot(x, y)
            if r < .165 or .205 < r < .31 and cos(atan2(y, x)*10) > .10:
                return 2
        return 0

    obj = mesh("Rippling sun banner", [(0, 0, 0)]*((columns+1)*(rows+1)), faces, [cream, coral, gold],
               [motif(i, j) for i in range(columns) for j in range(rows)], True)
    line = stroke("Tow lines", [(0, 0, 0), (-1.5, 0, -.12)], [.009]*2, cord, obj, 6)
    line.location.x = 1.5

    def ripple(t):
        coords = []
        for i in range(columns+1):
            u = i/columns
            swing = .20*u**.7*sin(7.5*u-t*9)+.05*sin(19*u-t*15)
            for j in range(rows+1):
                v = j/rows-.5
                coords.extend((-u*length-.03*sin(v*3+t*4), swing+.03*sin(v*5+u*9-t*11), v*height-.14*u+.05*sin(5*u-t*7)))
        obj.data.vertices.foreach_set("co", coords)
        obj.data.update()

    ripple(0.)
    return obj, ripple


def butterfly():
    blue = paint("Morpho wing scales", (.020, .20, .62), rough=.32, metal=.25)
    edge = paint("Wing border", (.018, .016, .022), rough=.6)
    spots = paint("Wing spots", (.85, .83, .72), rough=.7)
    fur = paint("Butterfly body", (.050, .036, .030), rough=.85)
    root = empty("Blue butterfly")
    stroke("Thorax and abdomen", [(.022, 0, 0), (.012, 0, .003), (-.004, 0, .002), (-.034, 0, -.004)],
           [.003, .006, .0055, .002], fur, root, 12)
    for side in (-1, 1):
        stroke("Antenna", [(.022, side*.002, .002), (.042, side*.013, .016), (.047, side*.016, .017)], [.0007, .0007, .0015], fur, root, 6)
    wings = []
    outlines = (((.010, .002), (.040, .030), (.058, .067), (.046, .084), (.016, .072), (-.002, .040)),
                ((.000, .002), (.004, .040), (-.012, .066), (-.040, .062), (-.052, .036), (-.030, .010)))
    for side in (-1, 1):
        hinge = empty("Wing hinge")
        hinge.parent = root
        wings.append((side, hinge))
        for outline in outlines:
            smooth = curve([*outline, outline[0]], 7)[:-1]
            center = (sum(p[0] for p in smooth)/len(smooth), sum(p[1] for p in smooth)/len(smooth))
            for mat, scale, lift in ((edge, 1., 0.), (blue, .77, .0006), (blue, .77, -.0006)):
                points = [(center[0]*(1-scale)*.75+x*scale+.004*(1-scale), side*(center[1]*(1-scale)*.75+y*scale), lift) for x, y in smooth]
                mesh("Butterfly wing", points, [tuple(range(len(points)))], [mat]).parent = hinge
            for k in range(4):
                x, y = smooth[len(smooth)*(3+k)//10]
                ball("Wing spot", (center[0]+(x-center[0])*.89, side*(center[1]+(y-center[1])*.89), 0), (.0022, .0022, .0009), spots, hinge)

    def flap(angle: float) -> None:
        for side, hinge in wings:
            hinge.rotation_euler.x = side*angle

    return root, flap


def upright(tilt: float, heading: float) -> Matrix:
    return Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(tilt, 4, "Y")
