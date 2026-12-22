"""An open tent and the camper sprawled inside it."""

from math import cos, pi, sin, tau

import bpy
from cinema_bathers import bather, pulse
from cinema_lagoon import empty, mesh
from cinema_passengers import combed_hair
from cinema_pensioner import ball, curve, ease, paint, point_fingers, reach, sagging, stroke
from mathutils import Vector

FRONT, BACK, HALF, RIDGE = -1.20, 1.20, 1.05, 1.46


def open_tent(root):
    outside = paint("Leaf-print canvas", (.13, .36, .035), rough=.85, relief=.003, grain=7)
    lining = paint("Pale tent lining", (.50, .58, .24), rough=.9)
    trim = paint("Tent webbing", (.80, .72, .50), rough=.8)
    rope = paint("Guy rope", (.86, .80, .62), rough=.85)
    pole = paint("Ash tent pole", (.50, .30, .12), rough=.6)
    peg = paint("Steel tent peg", (.45, .47, .48), rough=.35, metal=.7)
    rows, columns = 16, 24

    def cloth(u, v, side):
        sag = .045*sin(pi*v)*(1+.5*sin(pi*u))
        y = FRONT-.10*(1-v)*(1-u)+(BACK-FRONT)*u
        return side*(HALF*v-sag*.8), y, RIDGE*(1-v)-sag*.8+.02-.035*sin(pi*u)*(1-v)

    for side in (-1, 1):
        for mat, inset in ((outside, 0.), (lining, .012)):
            points = [cloth(i/columns, j/rows, side) for i in range(columns+1) for j in range(rows+1)]
            points = [(x-side*inset, y, z-inset) for x, y, z in points]
            faces = [(i*(rows+1)+j, (i+1)*(rows+1)+j, (i+1)*(rows+1)+j+1, i*(rows+1)+j+1) for i in range(columns) for j in range(rows)]
            mesh("Tent side", points, faces, [mat], smooth=True).parent = root
        for u in (0, 1):
            stroke("Canvas hem", [cloth(u, j/20, side) for j in range(21)], [.014]*21, trim, root, 8)
        stroke("Ground hem", [cloth(i/20, 1, side) for i in range(21)], [.012]*21, trim, root, 8)
        for y in (FRONT-.05, BACK):
            stroke("Tent pole", [(side*(HALF-.03), y, 0), (-side*.045, y, RIDGE+.09)], [.019, .017], pole, root, 12)
        for u in (0, .5, 1):
            x, y, z = cloth(u, .60, side)
            foot = (side*(HALF+.62), y+(u-.5)*.55, .03)
            path = sagging((x, y, z), foot, .05)
            stroke("Guy rope", path, [.0065]*len(path), rope, root, 6)
            stroke("Tent peg", [(foot[0]+side*.04, foot[1], .09), (foot[0]-side*.03, foot[1], -.04)], [.011, .007], peg, root, 8)
        # The door flap is rolled back and tied to its hem.
        roll = [(p[0]+side*.012, p[1]-.045, p[2]) for p in (cloth(0, .10+.80*j/16, side) for j in range(17))]
        stroke("Rolled door", roll, [.030+.006*sin(j*1.9) for j in range(17)], outside, root, 14)
        for j in (4, 11):
            x, y, z = roll[j]
            stroke("Door tie", [(x+.041*cos(a), y+.041*sin(a), z) for a in (k*tau/14 for k in range(15))], [.006]*15, trim, root, 6)
    back = [cloth(1, 1, -1), cloth(1, 1, 1), cloth(1, 0, 1)]
    mesh("Tent back", back, [(0, 1, 2)], [lining]).parent = root
    mesh("Tent back outside", [(x, y+.012, z) for x, y, z in back], [(0, 1, 2)], [outside]).parent = root


def air_bed(root):
    red = paint("Red air bed", (.66, .045, .030), rough=.62)
    white = paint("White air bed", (.85, .81, .71), rough=.62)
    pillow = paint("Blue pillow", (.10, .27, .50), rough=.85)
    for i in range(7):
        x = -.42+.14*i
        stroke("Air bed tube", [(x, -1.142, .085), (x, -1.13, .085), (x, -1.10, .085), (x, .82, .085), (x, .85, .085)], [.004, .045, .078, .078, .045],
               red if i % 2 == 0 else white, root, 20)
    ball("Pillow", (-.02, -.72, .185), (.31, .16, .065), pillow, root)


def comic(root):
    cover = paint("Comic cover", (.90, .62, .06), rough=.5)
    page = paint("Comic paper", (.88, .84, .74), rough=.8)
    inks = [paint(f"Comic panel {i}", color, rough=.8) for i, color in enumerate(((.10, .40, .62), (.75, .13, .06), (.20, .48, .15)))]
    rig = empty("Open comic")
    rig.parent = root
    for side in (-1, 1):
        def leaf(u, v, lift, side=side):
            return side*u*.165, v*.225-.1125, lift+.028*sin(pi*u)**.8
        for mat, lift in ((cover, 0.), (page, .006)):
            points = [leaf(i/10, j/2, lift) for i in range(11) for j in range(3)]
            mesh("Comic leaf", points, [(i*3+j, (i+1)*3+j, (i+1)*3+j+1, i*3+j+1) for i in range(10) for j in range(2)], [mat], smooth=True).parent = rig
        for k in range(4):
            u0, v0 = .12+.44*(k % 2), .06+.47*(k//2)
            points = [leaf(u0+.37*i/4, v0+.40*j, .0085) for i in range(5) for j in (0, 1)]
            mesh("Comic panel", points, [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(4)], [inks[(k+(side > 0)) % 3]], smooth=True).parent = rig
    return rig


def lantern(root, at):
    metal = paint("Green lantern enamel", (.030, .19, .15), rough=.32)
    glow = paint("Warm lantern glass", (.95, .66, .22), rough=.2)
    rig = empty("Camp lantern")
    rig.parent, rig.location = root, at
    stroke("Lantern base", [(0, 0, 0), (0, 0, .015), (0, 0, .065), (0, 0, .080)], [.075, .080, .072, .045], metal, rig, 32)
    stroke("Lantern glass", [(0, 0, .078), (0, 0, .12), (0, 0, .165), (0, 0, .195)], [.044, .056, .054, .040], glow, rig, 32)
    stroke("Lantern hood", [(0, 0, .192), (0, 0, .20), (0, 0, .232), (0, 0, .25)], [.068, .070, .035, .018], metal, rig, 32)
    for side in (-1, 1):
        stroke("Lantern guard", [(side*.066, 0, .07), (side*.069, 0, .13), (side*.060, 0, .20)], [.005]*3, metal, rig, 8)
    stroke("Lantern handle", [(.066*cos(a), 0, .20+.115*sin(a)) for a in (pi*i/16 for i in range(17))], [.004]*17, metal, rig, 8)


def rucksack(root, at):
    canvas = paint("Orange rucksack", (.74, .22, .035), rough=.85, relief=.003, grain=70)
    leather = paint("Rucksack straps", (.17, .075, .030), rough=.6)
    mat = paint("Rolled sleeping mat", (.10, .24, .44), rough=.85)
    rig = empty("Rucksack")
    rig.parent, rig.location, rig.rotation_euler = root, at, (-.18, 0, .3)
    rig.scale.y = .74
    stroke("Rucksack body", [(0, 0, .015), (0, 0, .05), (0, 0, .24), (0, 0, .42), (0, 0, .47)], [.13, .175, .185, .150, .07], canvas, rig, 36)
    ball("Rucksack pocket", (0, -.150, .15), (.125, .060, .090), leather, rig)
    ball("Rucksack flap", (0, -.02, .43), (.165, .165, .055), leather, rig)
    for side in (-1, 1):
        stroke("Rucksack strap", curve([(side*.075, -.14, .43), (side*.080, -.195, .33), (side*.078, -.215, .20)], 6), [.012]*13, leather, rig, 8)
    stroke("Rolled mat", [(-.25, .0, .545), (-.245, .0, .545), (.245, .0, .545), (.25, .0, .545)], [.05, .075, .075, .05], mat, rig, 24)


def lounging_camper(at):
    """Build the tent at a ground position. Returns its pose function in seconds and scene fraction."""
    root = empty("Camper's pitch")
    root.location = at
    open_tent(root)
    air_bed(root)
    lantern(root, (.72, -1.42, 0))
    rucksack(root, (-1.02, -1.50, 0))
    book = comic(root)
    book.location, book.rotation_euler = (.02, -1.06, .185), (-.16, 0, .05)

    data = bpy.data.lights.new("Light through the canvas", "AREA")
    data.energy, data.size, data.color = 7, .30, (1, .93, .72)
    data.specular_factor = 0
    lamp = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.parent, lamp.location = root, (0, -.10, .98)

    camper, blink = bather("slim", skin="#cf8f63", hair="#8a3f1c", suit=(.93, .63, .04), smile=True, sandals=False, inseam=.24)
    camper.root.parent = root
    combed_hair(camper.head, "#6e2f14", "#b2602e")
    tilt = 1.16

    def pose(q, t):
        camper.root.location = (.02, .43, -.045)
        greet = pulse(.075, .12, .23, .29, q)
        camper.root.rotation_euler = (0, tilt+.012*sin(t*1.8), -pi/2)
        beat = t*4.1
        camper.pose(legs=(-.31, -.31), knees=(1.02+.62*sin(beat), 1.02-.62*sin(beat)))
        camper.left_knee.rotation_euler.x = .07*sin(beat*.5)
        reading = .10*sin(t*2.6)*(1-greet)
        camper.head.rotation_euler = (.13*sin(t*3.3)*greet, -.58-.52*greet, reading+.05*greet)
        blink(max(pulse(a, a+.007, a+.010, a+.018, q) for a in (.05, .15, .26, .37)))
        bpy.context.view_layer.update()
        place = root.matrix_world
        page = place @ Vector((.02, -1.06, .20))
        for side in (-1, 1):
            hold = place @ Vector((.02+side*.215, -.985, .215))
            target = hold
            fingers = page+Vector((side*.06, 0, .02))
            if side > 0:
                high = place @ Vector((.23+.075*sin(t*8.4), -1.20, .70))
                target = hold.lerp(high, greet)
                fingers = fingers.lerp(high+Vector((.10*sin(t*8.4-.5), -.03, .22)), greet)
            reach(camper, side, target, (side*.9, .5, -.5))
            point_fingers(camper, side, fingers, -pi/2*(1-greet) if side > 0 else pi/2)

    return pose


def pull_back(q):
    """Camera distance, elevation, azimuth and progress for the reveal."""
    travel = ease(.27, .97, q)
    distance = 3.5*(68/3.5)**travel*(1-.05*ease(0, .27, q)*(1-travel))
    return distance, .27+.42*ease(.27, .86, q), -.19+.12*travel, max(0., distance-3.5)/64.5
