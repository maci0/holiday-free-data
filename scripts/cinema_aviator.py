"""Open-cockpit island monoplane and articulated pilot for the TITEL journey."""

import itertools
from dataclasses import dataclass
from math import cos, pi, sin, tau

import bmesh
import bpy
from landmark_render import IDENTITY, MATERIALS, Model, material, sphere
from mathutils import Euler, Matrix, Vector


def paints():
    palette = {
        "vermilion": ("#a8211b", .35, .19), "scarlet": ("#df4329", .31, .18),
        "saffron": ("#e9a016", .38, .15), "ochre": ("#b97419", .48, .16),
        "linen": ("#f3d699", .55, .08), "panel-seam": ("#7a2a20", .52, .22),
        "duralumin": ("#afa99b", .36, .67), "polished": ("#d5bc93", .32, .72),
        "propwood": ("#593c29", .44, .14), "metal-dark": ("#333a3b", .38, .63),
        "dirty-tire": ("#292525", .85, .09), "cockpit-liner": ("#412a24", .76, .03),
        "seat-leather": ("#783c24", .57, .09), "windscreen": ("#4a7779", .15, .32),
        "aviator-jacket": ("#51322a", .59, .04), "flight-cap": ("#6d3d2c", .51, .05),
        "flight-seams": ("#9f7950", .60, .05), "flight-shearling": ("#dec49a", .78, .01),
        "flight-pants": ("#857354", .74, .02), "flight-boots": ("#322623", .51, .10),
        "flight-skin": ("#bb7952", .68, .00), "flight-lip": ("#85473a", .72, .00),
        "flight-eye": ("#eed9c2", .39, .00), "flight-iris": ("#444537", .22, .05),
        "flight-hair": ("#3b251f", .69, .02), "flight-scarf": ("#2f8f86", .61, .025),
        "flight-scarf-dark": ("#215d61", .63, .02), "flight-glass": ("#173e48", .17, .48),
        "flight-strap": ("#39292b", .61, .02),
    }
    for name, (color, rough, metal) in palette.items():
        material(name, color, rough=rough, metal=metal, vary=.042 if name.startswith("flight-") else .066, grain=9)
    for name in ("scarlet", "vermilion", "saffron", "duralumin", "flight-glass"):
        tree = MATERIALS[name].node_tree
        principled = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        principled.inputs["Coat Weight"].default_value = .27
        principled.inputs["Coat Roughness"].default_value = .21
    mat = MATERIALS["windscreen"]
    tree = mat.node_tree
    principled = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    principled.inputs["Transmission Weight"].default_value = .83
    principled.inputs["Roughness"].default_value = .12
    principled.inputs["Alpha"].default_value = .49


def empty(name, parent=None, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


def attach(model, parent, bevel=None):
    parts = model.finish(bevel or {})
    for obj in parts.values():
        obj.parent = parent
    return parts


def tube(model, mat, points, radius, end=None):
    for index, (a, b) in enumerate(itertools.pairwise(points)):
        thickness = radius if end is None else radius + (end - radius) * index / max(1, len(points) - 2)
        a, b = Vector(a), Vector(b)
        if (b - a).length < .00001:
            continue
        transform = Matrix.Translation(a) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        model.frustum(mat, (0, 0), 0, (b - a).length + .001, thickness, thickness, 8, transform)


def fuselage_ring(x, width, height, z, angle, inset=0):
    return x, (width - inset) * cos(angle), z + (height - inset) * sin(angle)


def fuselage(model):
    profiles = [
        (-5.95, .09, .15, .23), (-5.72, .18, .22, .25), (-5.35, .30, .29, .25),
        (-4.55, .47, .40, .18), (-3.70, .62, .56, .15), (-3.06, .75, .65, .12),
        (-2.71, .79, .69, .11), (-2.52, .81, .71, .11), (-2.27, .84, .736, .11),
        (-1.87, .87, .772, .12), (-1.45, .90, .79, .13), (-1.04, .92, .80, .14),
        (-.64, .93, .81, .15), (-.23, .94, .81, .16), (.12, .945, .817, .165),
        (.42, .95, .817, .17), (1.14, .96, .82, .19), (2.07, .967, .82, .19),
        (2.92, .952, .815, .18), (3.61, .923, .79, .19), (4.02, .89, .76, .20),
    ]
    openings = {5: 0, 6: 2, 7: 5, 8: 7, 9: 9, 10: 10, 11: 10, 12: 9, 13: 7, 14: 4, 15: 0}
    count = 64
    for i, (left, right) in enumerate(itertools.pairwise(profiles)):
        for j in range(count):
            a, b = j * tau / count, (j + 1) * tau / count
            low = openings.get(i, 0)
            high = openings.get(i + 1, 0)
            if low or high:
                cut = max(low, high)
                if abs(j + .5 - 16) < cut:
                    continue
                side = 1 if j > 16 else -1
                u = max(0, 1 - max(0, abs(j - 16) - cut) / max(1, 10 - cut))
                v = max(0, 1 - max(0, abs(j + 1 - 16) - cut) / max(1, 10 - cut))
                a1, b1 = a + u * side * (low - cut) * tau / count, b + v * side * (low - cut) * tau / count
                a2, b2 = a + u * side * (high - cut) * tau / count, b + v * side * (high - cut) * tau / count
            else:
                a1, b1, a2, b2 = a, b, a, b
            mat = "saffron" if j in {4, 5, 26, 27} else "scarlet" if j < 32 else "vermilion"
            model.solid(mat, [fuselage_ring(*left, a1), fuselage_ring(*left, b1),
                              fuselage_ring(*right, b2), fuselage_ring(*right, a2)], [(0, 1, 2, 3)], smooth=True)
    for side in (-1, 1):
        edge = []
        inner = []
        for i, n in openings.items():
            row = profiles[i]
            angle = pi / 2 + side * n * tau / count
            edge.append(fuselage_ring(*row, angle))
            inner.append(fuselage_ring(*row, angle, .085))
        tube(model, "seat-leather", edge, .068)
        tube(model, "linen", [(x, y * 1.01, z + .024) for x, y, z in edge], .014)
        size = len(edge)
        model.solid("cockpit-liner", edge + inner, [(i, i + 1, size + i + 1, size + i) for i in range(size - 1)])
        for x, width, _, z in profiles[2:]:
            if x > 3.9:
                continue
            for angle in (-.15, .34, -.48):
                y = side * width * cos(angle)
                q = z + .76 * width * sin(angle)
                sphere(model, "polished", (x, y, q), (.026, .026, .019), IDENTITY)
    model.box("cockpit-liner", (-2.7, -.47, -.28), (.25, .47, -.07))
    rise = Matrix.Translation((-2.57, 0, .50)) @ Matrix.Rotation(-.16, 4, "Y")
    sphere(model, "seat-leather", (0, 0, 0), (.21, .41, .61), rise)
    tube(model, "flight-seams", [rise @ Vector((.08, .37 * cos(j * tau/32), .54 * sin(j * tau/32)))
                                  for j in range(33)], .012)
    sphere(model, "seat-leather", (-2.36, 0, .02), (.56, .43, .18), IDENTITY)
    model.box("cockpit-liner", (.04, -.48, .21), (.38, .48, .86))
    dash = Matrix.Translation((.03, 0, .58)) @ Matrix.Rotation(-pi / 2, 4, "Y")
    for y, z, radius in ((0, .13, .12), (.25, .08, .083), (-.25, .08, .083), (.14, -.13, .066), (-.14, -.13, .066)):
        model.frustum("polished", (z, y), -.009, .013, radius, radius, 24, dash)
        model.frustum("flight-glass", (z, y), .013, .019, radius * .82, radius * .83, 24, dash)
        model.beam("linen", (.011, y - radius * .43, .58 + z - .015), (.009, y + .018, .58 + z + .040), .012)
    model.beam("metal-dark", (-.51, 0, -.15), (-.69, 0, .48), .072)
    sphere(model, "seat-leather", (-.69, 0, .50), (.067, .066, .096), IDENTITY)
    footing = [(.37 - .19 * sin(a) ** 2, .51 * sin(a), .90 - .13 * sin(a) ** 2)
               for a in (-1.57, -1.21, -.80, -.40, 0, .40, .80, 1.21, 1.57)]
    crown = [(x - .29, y * .86, z + .45 * (1 - abs(y) * 1.1)) for x, y, z in footing]
    model.solid("windscreen", footing + crown, [(i, i + 1, i + 10, i + 9) for i in range(8)], smooth=True)
    tube(model, "duralumin", footing, .027)
    tube(model, "duralumin", crown, .021)
    for index in (0, 4, 8):
        tube(model, "duralumin", [footing[index], crown[index]], .022)


def airfoil(model, root, rows, top, stripe, tip, axis="Y"):
    count = 46
    rings = []
    for distance, leading, trailing, center, thick in rows:
        curve = []
        for j in range(count):
            theta = j * tau / count
            t = (1 - cos(theta)) / 2
            x = leading + t * (trailing - leading)
            z = center + thick * sin(theta) * (1 - .46 * t) + .12 * thick * sin(pi * t)
            curve.append((x + root, distance, z) if axis == "Y" else (x + root, z, distance))
        rings.append(curve)
    for i, (a, b) in enumerate(itertools.pairwise(rings)):
        mat = tip if i >= len(rings) - 3 else stripe if i == len(rings) - 4 else top
        model.solid(mat, a + b, [(j, (j + 1) % count, count + (j + 1) % count, count + j)
                                for j in range(count)], smooth=True)
    model.solid(tip, rings[-1], [tuple(range(count))], smooth=True)
    if axis == "Y":
        for index in (1, 2, 3):
            tube(model, "ochre", [ring[index * 5 + 2] for ring in rings[1:-1]], .018)
        for ring in rings[2:6]:
            tube(model, "ochre", [ring[j] for j in range(8, 20, 2)], .014)


def wings(model):
    for side in (-1, 1):
        rows = [
            (0.48, 1.65, -2.48, -.39, .21), (1.11, 1.58, -2.47, -.38, .21),
            (2.43, 1.43, -2.43, -.32, .195), (3.69, 1.26, -2.38, -.23, .176),
            (4.88, 1.06, -2.28, -.12, .153), (5.44, .87, -2.17, -.06, .13),
            (5.88, .71, -2.03, -.02, .102), (6.45, .37, -1.70, .05, .073),
            (6.77, -.24, -1.17, .095, .044), (6.84, -.57, -.80, .10, .018),
        ]
        airfoil(model, 0, [(side * y, a, b, z, h) for y, a, b, z, h in rows], "saffron", "linen", "scarlet")
        tail = [(side * y, a, b, z, h) for y, a, b, z, h in (
            (.03, .88, -1.16, .31, .093), (.66, .76, -1.13, .33, .089), (1.12, .60, -1.13, .40, .074),
            (1.54, .26, -1.06, .46, .063), (1.91, -.02, -.87, .51, .043), (2.05, -.48, -.63, .54, .018))]
        airfoil(model, -4.63, tail, "scarlet", "linen", "saffron")
        sphere(model, "scarlet" if side < 0 else "flight-scarf", (-.40, side * 6.78, .105),
               (.125, .089, .078), IDENTITY)
    airfoil(model, -4.83, [
        (.32, 1.29, -1.09, 0, .135), (.65, .95, -1.11, 0, .119), (1.02, .55, -1.07, 0, .094),
        (1.39, .22, -1.05, 0, .087), (1.72, -.02, -1.01, 0, .076), (2.04, -.23, -.97, 0, .046),
        (2.20, -.60, -.87, 0, .018)], "scarlet", "linen", "saffron", axis="Z")


def prop_and_gear(root, model):
    axis = Matrix.Rotation(pi / 2, 4, "Y")
    rings = ((3.83, .88), (4.01, .90), (4.27, .92), (4.56, .89), (4.77, .80), (4.91, .72), (4.96, .63))
    model.loft("saffron", [[(r * cos(j * tau / 70), r * sin(j * tau / 70), x)
                            for j in range(70)] for x, r in rings],
               Matrix.Translation((0, 0, .18)) @ axis)
    frame = Matrix.Translation((0, 0, .18)) @ axis
    model.frustum("metal-dark", (0, 0), 4.976, 5.002, .610, .602, 48, frame)
    model.frustum("polished", (0, 0), 4.978, 5.03, .217, .148, 40, frame)
    for j in range(9):
        a = j * tau / 9
        transform = frame @ Matrix.Rotation(a, 4, "Z")
        model.box("duralumin", (.22, -.064, 4.997), (.554, .064, 5.040), transform)
        for level in (.25, .30, .35, .40, .45, .505):
            model.box("metal-dark", (level - .01, -.076, 5.040), (level + .01, .076, 5.054), transform)
        model.frustum("polished", (.65 * cos(a), .65 * sin(a)), 4.957, 4.996, .026, .026, 10, frame)
    for side in (-1, 1):
        t = Matrix.Rotation(side * 1.34, 4, "X") @ Matrix.Translation((3.53, 0, .88))
        sphere(model, "metal-dark", (0, 0, 0), (.49, .14, .12), t)
        for j in range(7):
            p = Matrix.Translation((-.32 + j * .106, 0, .105)) @ Matrix.Rotation(pi / 2, 4, "Y")
            model.frustum("duralumin", (0, 0), -.052, .009, .059, .054, 16, t @ p)
        a = (1.03, side * .71, -.31)
        b = (1.01, side * 1.71, -1.37)
        c = (-.55, side * .60, -.50)
        tube(model, "metal-dark", [a, b, c], .075)
        tube(model, "duralumin", [(a[0], a[1] + side * .22, a[2] - .22), b], .109, .045)
        ringwheel(model, (*b[:2], -1.32), .43)
        sphere(model, "vermilion", (1.02, side * 1.71, -1.17), (.51, .218, .23), IDENTITY)
        model.beam("linen", (.69, side * 1.90, -1.14), (1.30, side * 1.90, -1.14), .04)
    tube(model, "metal-dark", [(-4.89, 0, .02), (-5.25, 0, -.98), (-5.48, 0, -1.51)], .046)
    ringwheel(model, (-5.48, 0, -1.54), .198)
    prop = empty("Variable-pitch wooden propeller", root, (5.09, 0, .18))
    moving = Model()
    moving.frustum("polished", (0, 0), -.04, .34, .169, .028, 48, axis)
    for j in range(2):
        turn = axis @ Matrix.Rotation(pi * j, 4, "Z")
        sections = [
            (.10, -.09, .10, .015), (.30, -.09, .16, .06), (.59, -.14, .24, .075),
            (.93, -.22, .21, .06), (1.29, -.267, .135, .02), (1.62, -.29, .055, -.018),
            (1.81, -.271, -.020, -.043), (1.91, -.23, -.091, -.062),
        ]
        for index, (a, b) in enumerate(itertools.pairwise(sections)):
            vertices = [(r, lo + (hi - lo) * k / 8, x + off * .043 * sin(k * pi / 8))
                        for r, lo, hi, x in (a, b) for off in (1, -1) for k in range(9)]
            moving.solid("saffron" if index > 4 else "propwood", vertices,
                         [(k, k + 1, k + 19, k + 18) for k in range(8)] +
                         [(k, k + 18, k + 19, k + 1) for k in range(9, 17)], turn, smooth=True)
        tube(moving, "polished", [turn @ Vector((r, lo, x)) for r, lo, _, x in sections], .012)
    attach(moving, prop)
    blur = prop_exposure(prop)
    return prop, blur


def ringwheel(model, center, radius):
    turn = Matrix.Translation(center) @ Matrix.Rotation(pi / 2, 4, "X")
    profile = ((-.36, .67), (-.33, .86), (-.24, .98), (-.13, 1), (.13, 1), (.24, .98), (.33, .86), (.36, .67))
    model.loft("dirty-tire", [[(r * radius * cos(a * tau / 36), r * radius * sin(a * tau / 36), z * radius)
                               for a in range(36)] for z, r in profile], turn)
    for side in (-1, 1):
        low, high = sorted((side * radius * .31, side * radius * .41))
        model.frustum("duralumin", (0, 0), low, high, radius * .69, radius * .69, 36, turn)
        model.frustum("metal-dark", (0, 0), low - .01, high + .01, radius * .29, radius * .29, 20, turn)
        for j in range(7):
            a = j * tau / 7
            model.frustum("polished", (radius * .46 * cos(a), radius * .46 * sin(a)),
                          low - .018, high + .018, radius * .041, radius * .041, 7, turn)


def prop_exposure(prop):
    vertices, faces = [], []
    tint = bpy.data.materials.new("Faint shiver of turning propeller")
    tint.use_nodes = True
    tree = tint.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    mix = tree.nodes.new("ShaderNodeMixShader")
    diffuse = tree.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs[0].default_value = (.25, .14, .062, 1)
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    weight = tree.nodes.new("ShaderNodeAttribute")
    weight.attribute_name = "streak"
    tree.links.new(weight.outputs["Fac"], mix.inputs[0])
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(diffuse.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs[0])
    opacity = []
    columns = 27
    for i in range(2):
        for j in range(columns):
            t = j / (columns - 1)
            a = pi * i - t * 2.77
            for k, radius in enumerate((.18, .43, 1.76, 1.93)):
                vertices.append((-.02, -radius * sin(a), -radius * cos(a)))
                opacity.append(sin(pi * t) * (.115 if k in (1, 2) else 0))
        for j in range(columns - 1):
            for k in range(3):
                a = i * columns * 4 + j * 4 + k
                faces.append((a, a + 1, a + 5, a + 4))
    mesh = bpy.data.meshes.new("Propeller shutter sectors")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(tint)
    mesh.attributes.new("streak", "FLOAT", "POINT").data.foreach_set("value", opacity)
    blur = bpy.data.objects.new("Propeller shutter sectors", mesh)
    bpy.context.scene.collection.objects.link(blur)
    blur.parent = prop
    return blur


def stitch(model, points):
    for a, b in itertools.pairwise(points):
        a, b = Vector(a), Vector(b)
        count = max(1, round((b - a).length / .035))
        for j in range(count):
            tube(model, "flight-seams", [a.lerp(b, j / count), a.lerp(b, (j + .53) / count)], .0045)


def pilot_head(parent):
    model = Model()
    sphere(model, "flight-skin", (.026, 0, .0), (.278, .238, .305), IDENTITY)
    sphere(model, "flight-skin", (.097, 0, -.179), (.205, .199, .17), IDENTITY)
    sphere(model, "flight-skin", (.265, 0, -.045), (.108, .093, .090), IDENTITY)
    sphere(model, "flight-skin", (.245, 0, -.034), (.089, .052, .133), IDENTITY)
    for side in (-1, 1):
        y = side * .094
        sphere(model, "flight-skin", (.25, side * .057, -.085), (.076, .054, .036), IDENTITY)
        sphere(model, "flight-lip", (.30, side * .055, -.102), (.024, .025, .009), IDENTITY)
        sphere(model, "flight-skin", (.200, side * .136, -.074), (.106, .077, .089), IDENTITY)
        sphere(model, "flight-skin", (-.009, side * .227, -.052), (.073, .052, .101), IDENTITY)
        sphere(model, "flight-lip", (-.009, side * .274, -.056), (.040, .009, .059), IDENTITY)
        sphere(model, "flight-eye", (.239, y, .027), (.044, .065, .039), IDENTITY)
        sphere(model, "flight-iris", (.279, y + side * .009, .028), (.013, .029, .028), IDENTITY)
        sphere(model, "flight-eye", (.291, y + side * .004, .041), (.004, .008, .008), IDENTITY)
        tube(model, "flight-hair", [(.224, y - side * .063, .058), (.264, y, .069),
                                    (.222, y + side * .061, .055)], .011)
        tube(model, "flight-hair", [(.235, y - side * .053, .102), (.242, y - side * .008, .120),
                                    (.224, y + side * .061, .105)], .018, .013)
        sphere(model, "flight-cap", (-.072, side * .202, -.022), (.130, .066, .188), IDENTITY)
        tube(model, "flight-strap", [(-.074, side * .229, -.150), (.025, side * .211, -.254),
                                    (.139, side * .093, -.296)], .020)
        k = Matrix.Translation((-.038, side * .250, -.122)) @ Matrix.Rotation(pi / 2, 4, "X")
        model.frustum("polished", (0, 0), -.012, .011, .031, .031, 18, k)
    tube(model, "flight-lip", [(.266, -.098, -.145), (.283, -.067, -.160), (.291, 0, -.164),
                               (.281, .061, -.158), (.264, .091, -.141)], .009)
    sphere(model, "flight-skin", (.228, 0, -.218), (.096, .114, .071), IDENTITY)
    cap = []
    for j in range(19):
        u = j / 18
        row = []
        for k in range(52):
            a = k * tau / 52
            end = 1.46 + .46 * (1 - cos(a))
            theta = .024 + end * u
            row.append((-.023 + .293 * sin(theta) * cos(a), .264 * sin(theta) * sin(a),
                        .031 + .323 * cos(theta)))
        cap.append(row)
    model.loft("flight-cap", cap)
    tube(model, "flight-seams", cap[-1] + cap[-1][:1], .008)
    stitch(model, [row[11] for row in cap] + [row[38] for row in cap[::-1]])
    stitch(model, [row[4] for row in cap] + [row[30] for row in cap[::-1]])
    strap = [(-.02 + .280 * cos(i * tau / 36), .262 * sin(i * tau / 36), .141 + .091 * cos(i * tau / 36))
             for i in range(37)]
    for a, b in itertools.pairwise(strap):
        model.beam("flight-strap", a, b, .046, depth=.015)
    for side in (-1, 1):
        frame = (Matrix.Translation((.215, side * .111, .232))
                 @ Matrix.Rotation(side * .15, 4, "Z") @ Matrix.Rotation(.98, 4, "Y"))
        model.frustum("flight-strap", (0, 0), 0, .051, .094, .094, 38, frame)
        model.frustum("polished", (0, 0), .047, .064, .089, .087, 38, frame)
        model.frustum("flight-glass", (0, 0), .064, .079, .075, .071, 38, frame)
    tube(model, "flight-strap", [(.244, -.048, .22), (.286, 0, .215), (.244, .048, .22)], .017)
    skin = attach(model, parent)["flight-skin"]
    join = skin.modifiers.new("Blend cheek and jaw contours", "REMESH")
    join.mode = "VOXEL"
    join.voxel_size = .010
    join.use_smooth_shade = True
    finish = skin.modifiers.new("Soften cheek transitions", "SMOOTH")
    finish.factor = .66
    finish.iterations = 8
    return empty("Pilot eye line", parent, (.254, 0, .037))


def garment(parent):
    model = Model()
    profile = ((.67, .161, .25), (.78, .216, .28), (.98, .226, .295), (1.19, .237, .336),
               (1.33, .184, .346), (1.46, .129, .190))
    model.loft("aviator-jacket", [[(rx*cos(a*tau/32), ry*sin(a*tau/32), z)
                                 for a in range(32)] for z, rx, ry in profile])
    model.frustum("flight-skin", (.091, 0), 1.41, 1.60, .113, .117, 32)
    model.frustum("flight-scarf", (.083, 0), 1.42, 1.53, .158, .140, 32)
    sphere(model, "flight-scarf-dark", (.12, -.119, 1.487), (.112, .090, .081), IDENTITY)
    for s in (-1, 1):
        tube(model, "flight-shearling", [(0, s*.183, 1.472), (.159, s*.163, 1.415),
             (.225, s*.092, 1.328), (.240, s*.065, 1.242)], .047, .025)
        panel = [(.214, s*.08, .92), (.197, s*.21, .91), (.208, s*.226, 1.05), (.235, s*.10, 1.06)]
        model.solid("flight-cap", panel, [(0, 1, 2, 3)], smooth=True)
        stitch(model, panel + panel[:1])
        sphere(model, "polished", (.237, s*.147, 1.065), (.018, .022, .022), IDENTITY)
    model.beam("flight-seams", (.233, 0, .80), (.253, 0, 1.25), .020)
    for i in range(16):
        z = .81 + i*.025
        model.beam("polished", (.240, -.012, z), (.246, .012, z+.008), .006)
    model.box("duralumin", (.225, -.026, 1.156), (.258, .024, 1.187))
    sphere(model, "flight-pants", (.017, 0, .73), (.185, .255, .135), IDENTITY)
    attach(model, parent)


def limb(parent, name, mat, start, end, cuff=None):
    obj = empty(name, parent)
    obj.rotation_mode = "QUATERNION"
    model = Model()
    rings = ((-.06, start*.91), (0, start), (.19, start*1.05), (.42, start*.96),
             (.62, (start+end)*.52), (.84, end*1.06), (1, end), (1.065, end*.92))
    model.loft(mat, [[(r*cos(j*tau/20), r*sin(j*tau/20), z) for j in range(20)] for z, r in rings])
    if cuff:
        model.frustum(cuff, (0, 0), .91, 1.06, end*1.055, end*1.043, 24)
    attach(model, obj)
    return obj


def segment(obj, a, b):
    direction = b - a
    obj.location = a
    obj.rotation_quaternion = direction.to_track_quat("Z", "Y")
    obj.scale.z = direction.length


def hands_and_boots(parent, side):
    hand = empty("Gloved hand", parent)
    glove = Model()
    sphere(glove, "flight-cap", (.063, 0, 0), (.110, .082, .054), IDENTITY)
    for j in range(4):
        i = j - 1.5
        sphere(glove, "flight-cap", (.140-.018*abs(i), .034*i, -.019), (.053, .021, .033), IDENTITY)
    sphere(glove, "flight-cap", (.058, side*-.071, -.036), (.070, .031, .034), IDENTITY)
    attach(glove, hand)
    boot = empty("Leather flight boot", parent)
    shoe = Model()
    sphere(shoe, "flight-boots", (.095, 0, .079), (.196, .107, .093), IDENTITY)
    sphere(shoe, "flight-boots", (-.013, 0, .153), (.091, .092, .127), IDENTITY)
    sphere(shoe, "dirty-tire", (.092, 0, .026), (.196, .109, .026), IDENTITY)
    for j in range(5):
        x = .031 + j*.023
        tube(shoe, "flight-seams", [(x, -.049, .175-j*.006), (x+.020, .048, .167-j*.006)], .008)
    attach(shoe, boot)
    return hand, boot


def field_glasses(parent):
    root = empty("Compact field binoculars", parent)
    model = Model()
    for sign in (-1, 1):
        y = sign * .109
        axis = Matrix.Translation((0, y, 0)) @ Matrix.Rotation(pi / 2, 4, "Y")
        model.frustum("flight-strap", (0, 0), 0, .084, .070, .065, 26, axis)
        model.frustum("metal-dark", (0, 0), .071, .251, .067, .095, 32, axis)
        model.frustum("flight-cap", (0, 0), .127, .236, .084, .098, 32, axis)
        model.frustum("duralumin", (0, 0), .245, .266, .104, .101, 32, axis)
        model.frustum("flight-glass", (0, 0), .266, .279, .087, .082, 36, axis)
        for j in range(16):
            angle = j*tau/16
            model.beam("metal-dark", (.135, y+.081*cos(angle), .081*sin(angle)),
                       (.193, y+.094*cos(angle), .094*sin(angle)), .006)
    model.beam("metal-dark", (.115, -.095, .004), (.115, .095, .004), .064)
    model.frustum("polished", (0, 0), .095, .151, .032, .032, 20, Matrix.Rotation(pi/2, 4, "Y"))
    attach(model, root)
    return root


def scarf(parent):
    mesh = bpy.data.meshes.new("Woven silk scarf")
    mesh.from_pydata([(0, 0, 0)] * 125, [], [
        (i*5+j, (i+1)*5+j, (i+1)*5+j+1, i*5+j+1) for i in range(24) for j in range(4)])
    mesh.materials.append(MATERIALS["flight-scarf"])
    mesh.materials.append(MATERIALS["flight-scarf-dark"])
    for face in mesh.polygons:
        face.material_index = int(face.index % 4 in (0, 3))
        face.use_smooth = True
    obj = bpy.data.objects.new("Trailing scarf", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.modifiers.new("Woven edge", "SOLIDIFY").thickness = .010
    return mesh


def smooth(q):
    q = min(1.0, max(0.0, q))
    return q*q*(3-2*q)


@dataclass
class Aviator:
    root: bpy.types.Object
    pilot: bpy.types.Object
    eye: bpy.types.Object
    propeller: bpy.types.Object
    propeller_blur: bpy.types.Object
    head: bpy.types.Object
    glasses: bpy.types.Object
    scarf_mesh: bpy.types.Mesh
    limbs: tuple

    def sample(self, q, *, throttle=1.0, look=0.0, binoculars=0.0, dismount=0.0, time=None, walk=0.0, wave=0.0):
        # Shot time controls animation independently of world position and orientation.
        t = q * 6 if time is None else time
        power = min(1.0, max(0.0, throttle))
        lift = smooth(binoculars)
        step = smooth(dismount)
        sway = sin(t*8.4)*walk*step
        self.propeller.rotation_euler.x = t*tau*(4.21+power*16.65)*power**.72+.34
        self.propeller_blur.hide_render = power < .23
        move_aft = smooth(step * 2.0)
        down = smooth((step - .30) / .70)
        self.pilot.location = (-1.60 - 1.77 * move_aft, -1.65 * step, .198 - 1.948 * down + .034 * abs(sway))
        self.pilot.rotation_euler.z = step*-.97
        self.head.location = (.103, 0, 1.62+.014*sin(t*2.8))
        orientation = Euler((.035*sin(t*2.04), .055*sin(t*1.94)-.076*lift, look))
        self.head.rotation_euler = orientation
        head_look = orientation.to_matrix()
        gaze = self.head.location + head_look @ Vector((.278, 0, .012))
        idle = Vector((.51-.48*step, -.145-.22*step, 1.02-.13*step+.032*sin(t*2.0)))
        self.glasses.location = idle.lerp(gaze, lift)
        self.glasses.rotation_euler = (0, .95*(1-lift)+orientation.y*lift, look*lift)
        for side, upper, lower, hand, thigh, shin, boot in self.limbs:
            shoulder = Vector((-.005, side*.294, 1.306))
            wrist_idle = Vector((.55, -.26, 1.011) if side < 0 else (.69, .132, 1.016))
            wrist_standing = Vector((.075-side*sway*.28, side*.315, .865))
            grip = self.glasses.location + head_look @ Vector((.052, side*.17, -.043))
            wrist = wrist_idle.lerp(wrist_standing, step).lerp(grip, lift)
            elbow = Vector((.26, side*.37, .994)).lerp(Vector((.027-side*sway*.13, side*.358, 1.085)), step)
            elbow = elbow.lerp(Vector((.21, side*.40, 1.19)), lift)
            waving = smooth(wave) if side < 0 else 0
            wrist = wrist.lerp(Vector((.03+.09*sin(t*11), -.68+.12*cos(t*11), 1.86)), waving)
            elbow = elbow.lerp(Vector((.03, -.68, 1.43)), waving)
            segment(upper, shoulder, elbow)
            segment(lower, elbow, wrist)
            hand.location = wrist
            hand.rotation_euler = (side*(-.16-.80*lift), .21*step-.43*lift-1.38*waving,
                                   look*lift-side*.12+.31*sin(t*11)*waving)
            hip = Vector((.025, side*.144, .759))
            knee = Vector((.51, side*.20, .40)).lerp(Vector((.03+side*sway*.22, side*.156, .383)), step)
            ankle = Vector((.528, side*.195, .06)).lerp(
                Vector((.02+side*sway*.34, side*.166, .071+max(0, side*sway)*.085)), step)
            segment(thigh, hip, knee)
            segment(shin, knee, ankle)
            boot.location = ankle - Vector((0, 0, .069))
            boot.rotation_euler = (0, .089*(1-step)-.14*side*sway, side*.079)
        for index, vertex in enumerate(self.scarf_mesh.vertices):
            j, k = divmod(index, 5)
            u, across = j/24, (k-2)/2
            ripple = sin(t*(3.8+5*power)-u*11)
            length = u*(.47+.59*power)
            vertex.co = (.066-length, -.125-u*(.12+.055*ripple)+across*.105*(1-.64*u),
                         1.49-u*u*(.35-.29*power)+.083*u*ripple+.034*across*sin(t*5-u*8))
        self.scarf_mesh.update()


def build():
    """Build the aircraft with local +X forward and +Z up."""
    paints()
    root = empty("Saffron Swift island monoplane")
    exterior = Model()
    fuselage(exterior)
    wings(exterior)
    for key in ("scarlet", "vermilion", "saffron", "linen"):
        mesh, _ = exterior.parts[key]
        bmesh.ops.remove_doubles(mesh, verts=list(mesh.verts), dist=.0001)
    prop, blur = prop_and_gear(root, exterior)
    attach(exterior, root, {"metal-dark": .010, "duralumin": .011})
    pilot = empty("Island pilot", root)
    garment(pilot)
    head = empty("Pilot head", pilot)
    eye = pilot_head(head)
    glasses = field_glasses(pilot)
    cloth = scarf(pilot)
    limbs = []
    for side in (-1, 1):
        upper = limb(pilot, "Leather sleeve", "aviator-jacket", .124, .096)
        lower = limb(pilot, "Gathered cuff", "aviator-jacket", .105, .074, "flight-seams")
        thigh = limb(pilot, "Trouser thigh", "flight-pants", .133, .104)
        shin = limb(pilot, "Trouser shin", "flight-pants", .103, .076)
        hand, boot = hands_and_boots(pilot, side)
        limbs.append((side, upper, lower, hand, thigh, shin, boot))
    rig = Aviator(root, pilot, eye, prop, blur, head, glasses, cloth, tuple(limbs))
    rig.sample(0)
    return rig
