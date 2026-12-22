"""The bearded pensioner and his dairy cow, shared by the meadow and porch endings."""

from math import acos, cos, pi, sin, tau
from random import Random

import bpy
from cinema_guest import attach, finish, guest, section
from cinema_lagoon import empty, material, mesh, noise_input
from cinema_reef import ReefMesh
from landmark_render import Model
from mathutils import Matrix, Vector

UPPER_ARM, FOREARM = .264, .234


def ease(a, b, q):
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a, b, c, d, q):
    return ease(a, b, q)*(1-ease(c, d, q))


def paint(name, color, *, rough=.67, metal=0., relief=0., grain=9.):
    mat, _ = material(name, color, rough, metal)
    if relief:
        noise_input(mat, grain, ((.21, tuple(c*.60 for c in color)), (.52, color),
                                 (.80, tuple(min(1, c*1.30) for c in color))), relief)
    return mat


def ball(name, position, scale, mat, parent=None):
    shape = ReefMesh()
    shape.ellipsoid((0, 0, 0), (1, 1, 1), 0, Random(0), lobes=0, segments=40, rings=22)
    obj = shape.object(name, [mat])
    obj.location, obj.scale, obj.parent = position, scale, parent
    return obj


def stroke(name, points, radii, mat, parent=None, sides=14):
    shape = ReefMesh()
    shape.ring_path([Vector(p) for p in points], radii, 0, sides)
    obj = shape.object(name, [mat])
    obj.parent = parent
    return obj


def curve(knots, steps):
    """Catmull-Rom samples through equally spaced knots of any dimension."""
    knots = [tuple(k) for k in knots]
    padded = [knots[0], *knots, knots[-1]]
    result = []
    for i in range(len(knots)-1):
        for j in range(steps):
            t = j/steps
            result.append(tuple(
                .5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)
                for a, b, c, d in zip(*padded[i:i+4], strict=True)))
    return [*result, knots[-1]]


def loft(name, rings, mats, parent=None, *, sides=40, index=None):
    """Smooth closed skin. Each ring is a centre, two half-axes and a tilt about Y."""
    vertices = []
    for x, y, z, wide, tall, tilt in rings:
        for j in range(sides):
            a = tau*j/sides
            rise = tall*sin(a)
            vertices.append((x-rise*sin(tilt), y+wide*cos(a), z+rise*cos(tilt)))
    faces: list[tuple[int, ...]] = [(i*sides+j, i*sides+(j+1) % sides, (i+1)*sides+(j+1) % sides, (i+1)*sides+j)
             for i in range(len(rings)-1) for j in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple(range(len(vertices)-sides, len(vertices)))]
    obj = mesh(name, vertices, faces, mats, [index(vertices, f) for f in faces] if index else None, True)
    obj.parent = parent
    return obj


def reach(actor, side, target, pole=(0, 0, -1)):
    """Bend one arm so its wrist meets a world position, with the elbow towards the pole."""
    arm, elbow = ((actor.left_arm, actor.left_elbow) if side > 0
                  else (actor.right_arm, actor.right_elbow))
    goal = actor.root.matrix_world.inverted() @ Vector(target) - arm.location
    span = min(max(goal.length, .12), UPPER_ARM+FOREARM-.002)
    bend = acos((span*span-UPPER_ARM**2-FOREARM**2)/(2*UPPER_ARM*FOREARM))
    along = goal.normalized()
    away = Vector(pole)
    away = (away-along*away.dot(along)).normalized()
    wrist = Vector((FOREARM*sin(bend), 0, -UPPER_ARM-FOREARM*cos(bend))).normalized()
    bow = Vector((0, 0, -1))
    bow = (bow-wrist*bow.dot(wrist)).normalized()
    source = Matrix((wrist, bow, wrist.cross(bow)))
    wanted = Matrix((along, away, along.cross(away))).transposed()
    arm.rotation_euler = (wanted @ source).to_euler()
    elbow.rotation_euler = (0, -bend, 0)


def point_fingers(actor, side, target, roll=0.):
    """Turn a hand at the wrist so that its fingers extend towards a world position, then roll the palm."""
    elbow, hand = ((actor.left_elbow, actor.left_hand) if side > 0
                   else (actor.right_elbow, actor.right_hand))
    bpy.context.view_layer.update()
    aim = elbow.matrix_world.inverted() @ Vector(target)-hand.location
    turn = Vector((0, 0, -1)).rotation_difference(aim).to_matrix() @ Matrix.Rotation(roll, 3, "Z")
    hand.rotation_euler = turn.to_euler()


def whiskers(head):
    base = paint("Grey beard underlayer", (.31, .30, .275), rough=.79, relief=.012, grain=62)
    pale = paint("Silver whiskers", (.67, .65, .59), rough=.58)
    ash = paint("Ash whiskers", (.39, .38, .35), rough=.63)
    loft("Full beard", curve([
        (.040, 0, -.015, .087, .040, .7), (.060, 0, -.060, .083, .052, .5),
        (.077, 0, -.115, .069, .047, .3), (.083, 0, -.175, .045, .033, .2),
        (.085, 0, -.232, .013, .012, .1)], 5), [base], head)
    rng = Random(61)
    hairs = ReefMesh()

    def strand(points, radius, index):
        path = curve(points, 3)
        hairs.ring_path([Vector(p) for p in path],
                        [radius*(1-.75*i/(len(path)-1)) for i in range(len(path))], index, 5)

    for i in range(330):
        a = -1.42+2.84*rng.random()
        row = rng.random()
        z = -.004-.088*row
        x, y = .036+(.074-.010*row)*cos(a), .098*sin(a)*(1-.10*row)
        length = (.055+.125*cos(a)**2)*rng.uniform(.74, 1.12)*(1-.18*row)
        curl = rng.uniform(-.012, .012)
        strand([(x-.007, y, z), (x+.012, y*1.03+curl*.4, z-length*.33),
                (x+.014-.006*row, y*.80+curl, z-length*.70),
                (.084+rng.uniform(-.012, .015), y*.42+curl*.4, z-length)],
               rng.uniform(.0020, .0041), 0 if rng.random() < .56 else 1)
    for side in (-1, 1):
        for i in range(52):
            u = rng.random()
            start = Vector((.123-.004*u, side*(.004+.020*u), -.020+rng.uniform(-.006, .007)))
            strand([start, start+Vector((.010, side*.020, -.005)), start+Vector((.001, side*.041, -.022)),
                    start+Vector((-.013, side*.054, -.041-.011*u))], rng.uniform(.0021, .0035), 0 if i % 3 else 1)
        for i in range(20):
            y = side*.016*i/19
            strand([(.128, y, -.016), (.139, y*1.2, -.026), (.133, y*1.7, -.043), (.122, y*2., -.061)],
                   rng.uniform(.0025, .0036), 0 if i % 3 else 1)
        for i in range(34):
            u = i/33
            start = Vector((.110-.012*u, side*(.022+.045*u), .070+.010*sin(pi*u)+rng.uniform(-.003, .003)))
            strand([start, start+Vector((.009, side*.006, .006)), start+Vector((.012, side*.015, .003))],
                   .0026, 0 if i % 4 else 1)
    hairs.object("Individual silver whiskers", [pale, ash]).parent = head


def waistcoat(root, cloth):
    fabric = paint("Moss tweed waistcoat", cloth, rough=.88, relief=.010, grain=70)
    piping = paint("Waistcoat piping", tuple(c*.45 for c in cloth), rough=.76)
    brass = paint("Antique waistcoat buttons", (.55, .34, .10), rough=.31, metal=.72)
    profile = curve([(.915, .124, .180), (.99, .127, .181), (1.10, .134, .178), (1.23, .144, .200),
                     (1.345, .138, .216), (1.425, .110, .185), (1.462, .083, .112)], 5)
    vertices, faces, borders = [], [], ([], [])
    sides = 52
    for z, rx, ry in profile:
        gap = .07+.62*max(0, (z-1.17)/.29)**1.15
        for j in range(sides+1):
            a = gap+(tau-2*gap)*j/sides
            vertices.append((-.015+rx*cos(a), ry*sin(a), z))
        borders[0].append(vertices[-sides-1])
        borders[1].append(vertices[-1])
    for i in range(len(profile)-1):
        for j in range(sides):
            k = i*(sides+1)+j
            faces.append((k, k+1, k+sides+2, k+sides+1))
    mesh("Tweed waistcoat", vertices, faces, [fabric], smooth=True).parent = root
    for line in borders:
        stroke("Waistcoat edging", line, [.0055]*len(line), piping, root, 8)
    for z in (.955, 1.02, 1.085, 1.15):
        ball("Waistcoat button", (.115 if z < 1.05 else .120, -.021, z), (.007, .012, .012), brass, root)
    for side in (-1, 1):
        stroke("Welt pocket", [(.094, side*.074, 1.015), (.076, side*.118, 1.022)], [.007]*2, piping, root, 8)


def flat_cap(head):
    tweed = paint("Brown herringbone cap", (.205, .135, .075), rough=.9, relief=.009, grain=68)
    band = paint("Cap lining", (.085, .055, .034), rough=.85)
    rings = [(.004, 0, .088, .131, .148), (.004, 0, .101, .139, .157), (.010, 0, .128, .149, .168),
             (.006, 0, .160, .139, .155), (-.004, 0, .188, .098, .112), (-.008, 0, .199, .030, .036)]
    sides = 56
    rows = curve(rings, 5)
    vertices = [(x+long*cos(tau*j/sides), y+wide*sin(tau*j/sides), z-.10*max(0, long*cos(tau*j/sides)))
                for x, y, z, wide, long in rows for j in range(sides)]
    faces: list[tuple[int, ...]] = [(i*sides+j, i*sides+(j+1) % sides, (i+1)*sides+(j+1) % sides, (i+1)*sides+j)
             for i in range(len(rows)-1) for j in range(sides)]
    faces.append(tuple(range(len(vertices)-sides, len(vertices))))
    mesh("Flat cap", vertices, faces, [tweed], smooth=True).parent = head
    peak = ball("Cap peak", (.143, 0, .081), (.071, .098, .008), tweed, head)
    peak.rotation_euler.y = .24
    ball("Cap button", (-.008, 0, .199), (.013, .013, .007), band, head)


def eyelids(head, color):
    """Add upper lids and return their control, from 0 for open to 1 for closed."""
    skin = paint("Eyelid skin", color, rough=.63)
    lids = [ball("Eyelid", (.106, side*.044, .058), (.0185, .027, .0145), skin, head) for side in (-1, 1)]

    def blink(amount):
        for lid in lids:
            lid.location.z = .062-.019*amount
            lid.scale.z = .010+.007*amount

    blink(0)
    return blink


def pensioner(*, hat=False, shirt="#c9b78e", waist=(.17, .19, .085), trousers="#5b4030"):
    actor = guest((0, 0, 0), outfit="veranda", skin="#c58b66", shirt=shirt, trousers=trousers,
                  hair="#c4beb0", hat=hat)
    whiskers(actor.head)
    waistcoat(actor.root, waist)
    cloth = finish("cloth", shirt, .73)
    for arm, elbow in ((actor.left_arm, actor.left_elbow), (actor.right_arm, actor.right_elbow)):
        sleeve = Model()
        section(sleeve, cloth, ((-.296, .003, 0, .050, .051), (-.262, .003, 0, .056, .056), (-.19, 0, 0, .055, .055), (-.07, 0, 0, .062, .062)))
        attach(sleeve, arm)
        cuff = Model()
        section(cuff, cloth, ((-.176, .007, 0, .043, .044), (-.158, .006, 0, .045, .046), (-.150, .006, 0, .041, .041),
                              (-.08, .003, 0, .052, .050), (-.02, 0, 0, .057, .055), (.040, 0, 0, .054, .054)))
        attach(cuff, elbow)
    blink = eyelids(actor.head, (.50, .245, .145))
    return actor, blink


def hide_pattern():
    mat, shader = material("Holstein hide", (.86, .82, .72), .74)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    rest = nodes.new("ShaderNodeAttribute")
    rest.attribute_name = "Rest position"
    place = rest.outputs["Vector"]
    patches = nodes.new("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value = 1.55
    patches.inputs["Detail"].default_value = 2.4
    patches.inputs["Roughness"].default_value = .42
    shift = nodes.new("ShaderNodeVectorMath")
    shift.operation = "ADD"
    shift.inputs[1].default_value = (3.7, 8.1, .6)
    wire(place, shift.inputs[0])
    wire(shift.outputs[0], patches.inputs["Vector"])
    colors = nodes.new("ShaderNodeValToRGB")
    colors.color_ramp.elements[0].position = .487
    colors.color_ramp.elements[0].color = (.016, .015, .013, 1)
    colors.color_ramp.elements[1].position = .507
    colors.color_ramp.elements[1].color = (.83, .79, .69, 1)
    wire(patches.outputs["Fac"], colors.inputs["Fac"])
    wire(colors.outputs[0], shader.inputs["Base Color"])
    shader.inputs["Sheen Weight"].default_value = .22
    coat = nodes.new("ShaderNodeTexNoise")
    coat.inputs["Scale"].default_value = 88
    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (.30, 1, .62)
    wire(place, stretch.inputs[0])
    wire(stretch.outputs[0], coat.inputs["Vector"])
    relief = nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = .28
    relief.inputs["Distance"].default_value = .012
    wire(coat.outputs["Fac"], relief.inputs["Height"])
    wire(relief.outputs[0], shader.inputs["Normal"])
    return mat


class Cow:
    """A standing cow facing local +X, posed through its joints."""

    def __init__(self):
        hide = hide_pattern()
        cream = paint("Cream face hide", (.79, .73, .61), rough=.76, relief=.007, grain=74)
        black = paint("Black face hide", (.021, .019, .017), rough=.71, relief=.005, grain=70)
        muzzle = paint("Moist rose-grey muzzle", (.39, .235, .20), rough=.36, relief=.007, grain=58)
        dark = paint("Dark nostril", (.045, .021, .019), rough=.55)
        hoof = paint("Horn hoof", (.12, .087, .058), rough=.43, relief=.006, grain=40)
        horn = paint("Ivory horn", (.69, .59, .42), rough=.42, relief=.006, grain=22)
        tips = paint("Dark horn tip", (.10, .073, .055), rough=.36)
        pink = paint("Rose ear and udder skin", (.66, .345, .27), rough=.61, relief=.007, grain=26)
        eye = paint("Wet brown eye", (.030, .013, .007), rough=.06)
        glint = paint("Eye reflection", (.95, .95, .91), rough=.2)
        leather = paint("Russet collar", (.29, .070, .026), rough=.56, relief=.006, grain=24)
        brass = paint("Bronze cowbell", (.62, .37, .11), rough=.31, metal=.74, relief=.006, grain=12)

        self.root = empty("Holstein cow")
        self.body = empty("Cow body")
        self.body.parent = self.root
        trunk = curve([
            (-1.18, 0, 1.23, .07, .10, 0), (-1.12, 0, 1.22, .22, .27, 0), (-.93, 0, 1.18, .35, .42, 0),
            (-.66, 0, 1.12, .41, .48, 0), (-.32, 0, 1.09, .45, .50, 0), (.02, 0, 1.10, .43, .485, 0),
            (.36, 0, 1.14, .36, .45, 0), (.66, 0, 1.20, .30, .40, 0), (.86, 0, 1.27, .235, .32, -.18),
            (1.00, 0, 1.34, .15, .20, -.35)], 6)
        loft("Barrel and shoulders", trunk, [hide], self.body, sides=56)
        for side in (-1, 1):
            ball("Hip point", (-.90, side*.235, 1.42), (.15, .10, .10), hide, self.body)
            ball("Haunch", (-.86, side*.235, 1.08), (.235, .15, .345), hide, self.body)
            ball("Shoulder blade", (.60, side*.20, 1.13), (.185, .125, .315), hide, self.body)
        ball("Udder", (-.62, 0, .705), (.23, .20, .150), pink, self.body)
        for x in (-.72, -.53):
            for side in (-1, 1):
                stroke("Teat", [(x, side*.10, .63), (x, side*.105, .53)], [.027, .017], pink, self.body)

        self.legs = []
        for front in (True, False):
            for side in (-1, 1):
                x, y = (.63, side*.205) if front else (-.88, side*.225)
                leg = empty("Cow leg")
                leg.parent = self.root
                leg.location = (x, y, 1.02)
                path = ([(0, 0, .02), (.006, 0, -.30), (.012, 0, -.51), (.006, 0, -.68), (.008, 0, -.86), (.034, 0, -.955)]
                        if front else
                        [(0, 0, .02), (.07, 0, -.24), (-.075, 0, -.49), (-.060, 0, -.68), (-.036, 0, -.86), (-.005, 0, -.955)])
                radii = [.125, .098, .077, .050, .062, .066] if front else [.155, .115, .070, .052, .063, .067]
                spine = curve([(*p, r) for p, r in zip(path, radii, strict=True)], 6)
                stroke("Leg", [p[:3] for p in spine], [p[3] for p in spine], hide, leg, 26)
                foot = path[-1][0]
                for toe in (-1, 1):
                    loft("Cloven toe", [(foot+.022, toe*.034, -1.018, .040, .084, pi/2), (foot+.016, toe*.033, -.965, .036, .066, pi/2),
                                        (foot+.004, toe*.030, -.930, .031, .054, pi/2)], [hoof], leg, sides=28)
                self.legs.append(leg)

        self.tail = empty("Tail root")
        self.tail.parent = self.body
        self.tail.location = (-1.14, 0, 1.46)
        self.switch = empty("Lower tail")
        self.switch.parent = self.tail
        self.switch.location = (-.105, 0, -.44)
        stroke("Upper tail", [(.05, 0, .01), (-.06, 0, -.07), (-.10, 0, -.24), (-.105, 0, -.44)],
               [.055, .044, .031, .024], hide, self.tail)
        stroke("Lower tail", [(0, 0, 0), (-.006, 0, -.20), (0, 0, -.36)], [.024, .020, .019], hide, self.switch)
        rng = Random(8)
        brush = ReefMesh()
        for _ in range(90):
            a, r = rng.uniform(0, tau), rng.uniform(0, .018)
            wide, drop = rng.uniform(.8, 2.6), rng.uniform(.20, .31)
            brush.ring_path([Vector((r*cos(a), r*sin(a), -.32)), Vector((r*wide*cos(a), r*wide*sin(a), -.32-.55*drop)),
                             Vector((r*.7*cos(a), r*.7*sin(a), -.32-drop))], [.005, .0045, .001], 0, 5)
        brush.object("Tail switch", [black]).parent = self.switch

        # The neck pivots at the withers and the skull at the poll.
        self.neck = empty("Neck base")
        self.neck.parent = self.root
        self.neck.location = (.80, 0, 1.36)
        loft("Neck and dewlap", curve([
            (-.16, 0, -.06, .235, .33, -.35), (.02, 0, .00, .205, .285, -.45), (.19, 0, .085, .165, .225, -.55),
            (.34, 0, .19, .135, .175, -.60), (.46, 0, .27, .115, .13, -.60)], 6), [hide], self.neck, sides=44)
        self.head = empty("Skull")
        self.head.parent = self.neck
        self.head.location = (.42, 0, .27)

        def blaze(vertices, face):
            x = sum(vertices[i][0] for i in face)/len(face)
            y = sum(vertices[i][1] for i in face)/len(face)
            z = sum(vertices[i][2] for i in face)/len(face)
            return 1 if abs(y) > .057+.055*max(0, x-.18) and x < .31 and z > -.16-.35*x else 0

        # Measured along the face from the poll to the nose.
        loft("Skull and nose", curve([
            (-.085, 0, .045, .075, .070, -.5), (-.035, 0, .045, .122, .115, -.4), (.045, 0, .020, .143, .145, -.25),
            (.135, 0, -.030, .142, .150, .05), (.225, 0, -.085, .113, .125, .3), (.315, 0, -.140, .092, .100, .5),
            (.395, 0, -.190, .094, .086, .6), (.445, 0, -.222, .080, .062, .6)], 8), [cream, black], self.head,
            sides=64, index=blaze)
        self.nose = ball("Muzzle", (.428, 0, -.208), (.073, .112, .074), muzzle, self.head)
        for side in (-1, 1):
            nostril = ball("Nostril", (.482, side*.057, -.178), (.018, .029, .019), dark, self.head)
            nostril.rotation_euler = (side*.35, .2, side*.55)
            ball("Nostril rim", (.464, side*.062, -.158), (.028, .034, .017), muzzle, self.head)
        self.jaw = empty("Jaw hinge")
        self.jaw.parent = self.head
        self.jaw.location = (.09, 0, -.12)
        loft("Lower jaw", curve([
            (-.03, 0, -.005, .090, .062, .5), (.09, 0, -.065, .082, .056, .5), (.20, 0, -.115, .070, .043, .5),
            (.29, 0, -.150, .066, .035, .5), (.338, 0, -.168, .046, .022, .5)], 6), [cream], self.jaw)
        ball("Soft chin", (.292, 0, -.158), (.054, .067, .034), muzzle, self.jaw)
        ball("Inner mouth", (.24, 0, -.098), (.080, .056, .020), dark, self.jaw)

        self.lids, self.ears = [], []
        for side in (-1, 1):
            ball("Brow ridge", (.112, side*.108, .062), (.062, .040, .036), black, self.head)
            ball("Eye", (.120, side*.126, .025), (.038, .026, .035), eye, self.head)
            ball("Eye reflection", (.133, side*.150, .040), (.0065, .003, .0075), glint, self.head)
            lid = ball("Upper lid", (.119, side*.127, .044), (.043, .029, .020), black, self.head)
            self.lids.append(lid)
            for k in range(8):
                x = .090+.009*k
                stroke("Eyelash", [(0, 0, 0), (.004, side*.45, -.10), (.02, side*.95, .16)], [.055, .045, .012],
                       black, lid, 5).location = ((x-.119)/.043, side*.72, -.45)
            stroke("Horn", [p[:3] for p in curve([(-.030, side*.080, .120), (-.035, side*.165, .165),
                                                  (-.005, side*.215, .235), (.035, side*.215, .305)], 6)],
                   [.036-.0014*k for k in range(19)], horn, self.head, 20)
            stroke("Horn tip", [(.028, side*.216, .293), (.042, side*.212, .325), (.053, side*.204, .350)],
                   [.0118, .008, .002], tips, self.head, 20)
            ear = empty("Ear root")
            ear.parent = self.head
            ear.location = (-.040, side*.115, .060)
            self.ears.append((side, ear))
            for name, mat, size, lift in (("Ear", black, 1., 0.), ("Inner ear", pink, .74, .010)):
                vertices, faces = [], []
                for i in range(15):
                    u = i/14
                    wide = size*.078*sin(pi*min(1., u*.90+.10))**.72
                    for j in range(9):
                        v = j/4-1
                        vertices.append((lift+.028*(1-v*v)*-1+.018, side*(.225*size*u+(1-size)*.11), wide*v-.055*u*u))
                for i in range(14):
                    for j in range(8):
                        k = i*9+j
                        faces.append((k, k+1, k+10, k+9))
                flap = mesh(name, vertices, faces, [mat], smooth=True)
                flap.parent = ear
                if size == 1.:
                    flap.modifiers.new("Thickness", "SOLIDIFY").thickness = .012
        forelock = ReefMesh()
        for _ in range(110):
            y = rng.uniform(-.055, .055)
            forelock.ring_path([Vector((-.055, y, .158)), Vector((.02, y*1.1, .172+rng.uniform(-.01, .01))),
                                Vector((.070+rng.uniform(-.02, .02), y*1.3, .120+rng.uniform(-.01, .02)))],
                               [.0055, .005, .001], 0, 5)
        forelock.object("Forelock", [cream]).parent = self.head

        self.collar = empty("Collar")
        self.collar.parent = self.neck
        self.collar.location = (.27, 0, .145)
        self.collar.rotation_euler.y = .55
        ring = [(0, .160*cos(tau*i/48), .211*sin(tau*i/48)) for i in range(49)]
        for x in (-.018, 0, .018):
            stroke("Leather collar", [(p[0]+x, p[1], p[2]) for p in ring], [.015]*49, leather, self.collar, 10)
        self.bell = empty("Bell hanger")
        self.bell.parent = self.collar
        self.bell.location = (.012, 0, -.222)
        section_points = [(.026, -.012), (.050, -.030), (.062, -.080), (.079, -.137), (.084, -.150), (.072, -.150)]
        vertices = [(r*cos(tau*j/40)*.82, r*sin(tau*j/40), z) for r, z in section_points for j in range(40)]
        faces: list[tuple[int, ...]] = [(i*40+j, i*40+(j+1) % 40, (i+1)*40+(j+1) % 40, (i+1)*40+j) for i in range(5) for j in range(40)]
        faces.append(tuple(range(40)))
        mesh("Cowbell", vertices, faces, [brass], smooth=True).parent = self.bell
        ball("Clapper", (0, 0, -.152), (.021, .021, .024), hoof, self.bell)

        # Measure the coat pattern in the standing pose so it continues across the joints.
        bpy.context.view_layer.update()
        for part in self.root.children_recursive:
            if part.type == "MESH" and part.data.materials[0] == hide:
                attribute = part.data.attributes.new("Rest position", "FLOAT_VECTOR", "POINT")
                for vertex, value in zip(part.data.vertices, attribute.data, strict=True):
                    value.vector = part.matrix_world @ vertex.co

    def pose(self, *, neck=(0., 0.), head=(0., 0.), jaw=0., grind=0., blink=0., ears=(0., 0.),
             tail=(0., 0.), breath=0., bell=0.):
        """Set yaw and pitch pairs in radians. Positive pitch lowers the nose."""
        self.neck.rotation_euler = (0, neck[1], neck[0])
        self.head.rotation_euler = (0, head[1], head[0])
        self.jaw.rotation_euler = (0, jaw, grind)
        for lid in self.lids:
            lid.location.z = .049-.023*blink
            lid.scale.z = .015+.022*blink
        for (side, ear), flick in zip(self.ears, ears, strict=True):
            ear.rotation_euler = (side*(-.12+.42*flick), 0, side*(-.20-.34*flick))
        self.tail.rotation_euler = (tail[0], 0, 0)
        self.switch.rotation_euler = (tail[1], 0, 0)
        self.body.scale = (1, 1+.013*breath, 1+.004*breath)
        # The bell hangs vertically as the neck changes angle.
        self.bell.rotation_euler = (bell, -.55-neck[1], 0)


def clover_bunch():
    green = paint("Cut clover leaves", (.115, .30, .055), rough=.62, relief=.005, grain=30)
    bloom = paint("Clover blossom", (.70, .32, .42), rough=.8)
    rng = Random(19)
    bunch, leaves = empty("Clover bunch"), ReefMesh()
    for i in range(34):
        a, wide = rng.uniform(0, tau), rng.uniform(.02, .085)
        length = rng.uniform(.13, .235)
        tip = Vector((wide*cos(a), wide*sin(a), length))
        leaves.ring_path([Vector((.010*cos(a), .010*sin(a), -.075)), Vector((.007*cos(a), .007*sin(a), 0)),
                          tip*.62, tip], [.0025]*4, 0, 5)
        if i % 5 == 0:
            leaves.ellipsoid(tip, (.017, .017, .019), 1, rng, lobes=.24, segments=12, rings=9)
        else:
            for j in range(3):
                b = a+tau*j/3
                leaves.ellipsoid(tip+Vector((.018*cos(b), .018*sin(b), .002)), (.018, .015, .004), 0, rng,
                                 lobes=.04, segments=10, rings=6)
    leaves.object("Clover", [green, bloom]).parent = bunch
    return bunch


def rock(pivot, base, heading, angle, radius=.76):
    """Roll a rocking chair along the floor on runners with the given radius."""
    forward = Vector((cos(heading), sin(heading), 0))
    turn = Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(angle, 4, "Y")
    pivot.matrix_world = (Matrix.Translation(Vector(base)+forward*radius*angle+Vector((0, 0, radius)))
                          @ turn @ Matrix.Translation((0, 0, -radius)))


def sagging(a, b, drop, steps=14):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i/steps)-Vector((0, 0, drop*4*(i/steps)*(1-i/steps))) for i in range(steps+1)]
