"""Stage the resort corridor, gossip and hotel forecourt sequences."""

from math import cos, exp, pi, sin, tau
from random import Random

import bpy
from cinema_concierge import (
    box,
    empty,
    label,
    lathe,
    light,
    material,
    mesh,
    point,
    smooth,
    stroke,
)
from cinema_guest import guest
from landmark_render import MATERIALS, socket
from mathutils import Euler, Vector


def ball(name, at, scale, mat, parent=None):
    profile = [(max(0.0001, sin(pi * i / 12)), -cos(pi * i / 12)) for i in range(13)]
    obj = lathe(name, at, profile, mat, parent, 22)
    obj.scale = scale
    return obj


def camera_at(camera, at, target, lens):
    point(camera, at, target)
    camera.data.lens = lens
    camera.data.dof.focus_distance = (Vector(target) - Vector(at)).length


def day_light(target, warm=3.0, angle=0.12):
    sun = bpy.data.lights.new("Late afternoon sun", "SUN")
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = warm
    sun.color = (1, 0.81, 0.63)
    sun.angle = angle
    lamp = bpy.data.objects.new("Late afternoon sun", sun)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(lamp)
    point(lamp, (-6, -7, 9), target)


def camera_for(day):
    scene = bpy.context.scene
    assert scene is not None
    world = bpy.data.worlds.new("Coastal daylight" if day else "Corridor ambient")
    if not world.node_tree:
        world.use_nodes = True
    assert world.node_tree is not None
    scene.world = world
    sky = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    socket(sky.inputs, "Color").default_value = (0.33, 0.56, 0.83, 1) if day else (0.19, 0.21, 0.23, 1)
    socket(sky.inputs, "Strength").default_value = 0.63 if day else 0.30
    data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    data.clip_start = 0.033
    data.dof.use_dof = True
    data.dof.aperture_fstop = 7.1
    return camera


def checker(x0, x1, y0, y1, dark, pale, mortar, tile=0.43, z=0):
    box(
        "Stone floor bedding",
        ((x0 + x1) / 2, (y0 + y1) / 2, z - 0.059),
        (x1 - x0, y1 - y0, 0.1),
        mortar,
        bevel=0,
    )
    vertices = [[], []]
    faces = [[], []]
    for row in range(round((y1 - y0) / tile)):
        for col in range(round((x1 - x0) / tile)):
            index = (row + col) % 2
            x, y = x0 + col * tile, y0 + row * tile
            off = len(vertices[index])
            vertices[index].extend(
                (
                    (x + 0.008, y + 0.008, z),
                    (x + tile - 0.008, y + 0.008, z),
                    (x + tile - 0.008, y + tile - 0.008, z),
                    (x + 0.008, y + tile - 0.008, z),
                )
            )
            faces[index].append(tuple(off + k for k in range(4)))
    for points, indices, color in zip(vertices, faces, (pale, dark), strict=True):
        mesh("Checkerboard terrazzo", points, indices, color)


def upright(body, at, size, mat, parent=None):
    obj = label(body, at, size, mat, parent)
    obj.rotation_euler.x = pi / 2
    return obj


def coat(courier, cloth, trim, brass):
    rows = [
        (0.61, 0.158, 0.247),
        (0.81, 0.177, 0.206),
        (1.04, 0.175, 0.184),
        (1.33, 0.18, 0.218),
        (1.50, 0.123, 0.172),
    ]
    turns = [tau * i / 31 for i in range(1, 31)]
    positions = [(width * cos(a) - 0.02, side * sin(a), z) for z, width, side in rows for a in turns]
    count = len(turns)
    indices = [
        (
            row * count + i,
            row * count + i + 1,
            (row + 1) * count + i + 1,
            (row + 1) * count + i,
        )
        for row in range(len(rows) - 1)
        for i in range(count - 1)
    ]
    body = mesh("Belted gabardine overcoat", positions, indices, cloth, courier.root, True)
    modifier = body.modifiers.new("Gabardine hem", "SOLIDIFY")
    modifier.thickness = 0.015
    for side in (-1, 1):
        lapel = [
            (x, side * y, z)
            for x, y, z in (
                (0.138, 0.135, 1.48),
                (0.175, 0.207, 1.35),
                (0.181, 0.091, 1.10),
                (0.190, 0.069, 1.32),
            )
        ]
        mesh("Folded raincoat lapel", lapel, [(0, 1, 2, 3)], trim, courier.root)
        stroke(
            "Pocket welt",
            [(0.136, side * 0.172, 0.90), (0.157, side * 0.091, 0.885)],
            0.011,
            trim,
            courier.root,
        )
        for z in (0.95, 1.07, 1.17):
            ball(
                "Horn coat button",
                (0.174, side * 0.064, z),
                (0.016, 0.016, 0.012),
                brass,
                courier.root,
            )
        stroke(
            "Overcoat front seam",
            [
                (0.119, side * 0.06, 0.616),
                (0.158, side * 0.079, 0.84),
                (0.169, side * 0.078, 1.05),
                (0.177, side * 0.08, 1.25),
            ],
            0.007,
            trim,
            courier.root,
        )
    stroke(
        "Half belt",
        [(-0.02 + 0.176 * cos(tau * i / 40), 0.20 * sin(tau * i / 40), 1.01) for i in range(6, 35)],
        0.016,
        trim,
        courier.root,
    )
    profile = [
        (0.001, 1.77),
        (0.19, 1.777),
        (0.22, 1.795),
        (0.23, 1.812),
        (0.137, 1.824),
        (0.139, 1.874),
        (0.129, 1.94),
        (0.099, 1.968),
        (0.001, 1.943),
    ]
    hat = lathe("Felt travel hat", (-0.012, 0, -1.667), profile, cloth, courier.head)
    hat.scale.x = 1.16
    band = lathe(
        "Grosgrain hat band",
        (-0.012, 0, -1.667),
        [(0.141, 1.829), (0.142, 1.849), (0.139, 1.877)],
        trim,
        courier.head,
    )
    band.scale.x = 1.16
    return body


def traveller(mats, location, heading=0):
    courier = guest(
        location,
        heading=heading,
        outfit="business",
        skin="#b27b57",
        shirt="#354653",
        trousers="#26343a",
        hair="#322318",
    )
    garment = coat(courier, mats["coat"], mats["binding"], mats["brass"])
    return courier, garment


def walk(courier, q, at, heading, cycles, effort=1.0, carrying=False):
    phase = tau * cycles * q
    stride = sin(phase) * effort
    courier.root.location = (
        at[0],
        at[1],
        at[2] + 0.025 * effort * (1 - cos(2 * phase)),
    )
    courier.root.rotation_euler.z = heading
    right = (-0.05, 0.15, 0.09) if carrying else (0.34 * -stride, 0.10, 0.16 + 0.17 * abs(stride))
    courier.pose(
        head=(0.03 * sin(phase * 0.48), -0.012),
        left=(0.37 * stride, 0.095, 0.14 + 0.13 * abs(stride)),
        right=right,
        legs=(0.41 * -stride, 0.41 * stride),
    )


def door_frame(parent, width, height, mats, leaf=True):
    wood, gold = mats["wood"], mats["brass"]
    for side in (-1, 1):
        box(
            "Chamfered oak jamb",
            (side * (width / 2 + 0.057), -0.047, height / 2),
            (0.115, 0.16, height + 0.096),
            wood,
            parent,
            0.025,
        )
        box(
            "Raised oak stop",
            (side * (width / 2 + 0.016), -0.121, height / 2),
            (0.033, 0.033, height + 0.026),
            wood,
            parent,
            0.007,
        )
    box(
        "Oak lintel",
        (0, -0.05, height + 0.062),
        (width + 0.23, 0.17, 0.145),
        wood,
        parent,
        0.024,
    )
    box(
        "Stone threshold",
        (0, 0, 0.026),
        (width + 0.18, 0.26, 0.055),
        mats["stone"],
        parent,
        0.008,
    )
    if not leaf:
        return None
    pivot = empty("Door hinge", parent)
    pivot.location = (-width / 2, 0.011, 0)
    box(
        "Paneled oak door",
        (width / 2, 0, height / 2),
        (width - 0.054, 0.070, height - 0.04),
        wood,
        pivot,
        0.025,
    )
    for z, size in ((0.51, 0.78), (1.56, 1.06)):
        box(
            "Raised panel",
            (width / 2, -0.047, z),
            (width - 0.206, 0.029, size),
            mats["panel"],
            pivot,
            0.016,
        )
        box(
            "Routed inner panel",
            (width / 2, -0.065, z),
            (width - 0.281, 0.016, size - 0.08),
            wood,
            pivot,
            0.027,
        )
    for z in (0.25, 1.14, 1.99):
        box("Hinge plate", (0.054, -0.048, z), (0.067, 0.014, 0.103), gold, pivot, 0.009)
    box(
        "Key plate",
        (width - 0.13, -0.064, 1.04),
        (0.095, 0.024, 0.22),
        gold,
        pivot,
        0.013,
    )
    stroke(
        "Brass lever",
        [
            (width - 0.13, -0.058, 1.09),
            (width - 0.13, -0.142, 1.09),
            (width - 0.30, -0.163, 1.09),
        ],
        0.019,
        gold,
        pivot,
    )
    return pivot


def sconce(x, y, z, mats, parent=None):
    box(
        "Sconce plate",
        (x, y + 0.036, z),
        (0.115, 0.077, 0.29),
        mats["brass"],
        parent,
        0.017,
    )
    stroke(
        "Gooseneck sconce",
        [
            (x, y, z - 0.08),
            (x, y - 0.14, z - 0.19),
            (x, y - 0.23, z - 0.08),
            (x, y - 0.24, z + 0.05),
        ],
        0.026,
        mats["brass"],
        parent,
    )
    lathe(
        "Frosted half shade",
        (x, y - 0.24, z + 0.018),
        [(0.07, 0), (0.13, 0.035), (0.18, 0.13), (0.195, 0.205), (0.203, 0.216)],
        mats["lamp"],
        parent,
        36,
    )
    lathe(
        "Shade rim",
        (x, y - 0.24, z + 0.209),
        [(0.199, 0), (0.208, 0.017), (0.197, 0.026)],
        mats["brass"],
        parent,
        36,
    )
    if parent is None:
        light(
            "Warm wall pool",
            (x, y - 0.38, z + 0.17),
            (x, y - 0.55, z - 1.15),
            62,
            (1, 0.67, 0.36),
            0.52,
        )


def picture(x, y, z, mats):
    frame = empty("Print and gilded frame")
    frame.location = (x, y, z)
    box(
        "Antique gilded moulding",
        (0, 0, 0),
        (0.61, 0.047, 0.84),
        mats["wood"],
        frame,
        0.030,
    )
    box("Mat board", (0, -0.028, 0), (0.509, 0.016, 0.70), mats["white"], frame, 0.008)
    box(
        "Coastal print",
        (0, -0.038, 0.015),
        (0.399, 0.012, 0.50),
        mats["hotel"],
        frame,
        0.002,
    )

    def cut(name, coords, mat, depth=-.046):
        mesh(
            name,
            [(x, depth, z) for x, z in coords],
            [tuple(range(len(coords)))],
            mat,
            frame,
        )

    cut(
        "Coastal skyline",
        [
            (-0.20, -0.01),
            (-0.14, 0.05),
            (-0.05, 0.01),
            (0.04, 0.065),
            (0.15, 0.03),
            (0.20, 0.04),
            (0.20, -0.239),
            (-0.20, -0.239),
        ],
        mats["tile_light"],
    )
    cut("Sail", [(-0.052, -0.088), (0.086, -0.086), (0.028, 0.16)], mats["white"], -.048)
    cut("Sail shadow", [(0.036, -0.084), (0.124, -0.074), (0.040, 0.114)], mats["panel"], -.050)
    cut("Hull", [(-.09,-.1),(.14,-.1),(.10,-.13),(-.06,-.13)], mats["wood"], -.052)


def suitcase(mats):
    leather, brass = mats["case"], mats["brass"]
    root = empty("Ribboned overnight suitcase")
    box(
        "Fine-grain travel leather",
        (0, 0, 0.253),
        (0.592, 0.221, 0.478),
        leather,
        root,
        0.051,
    )
    box(
        "Leather lid",
        (0, -0.100, 0.253),
        (0.573, 0.041, 0.451),
        mats["case_lid"],
        root,
        0.037,
    )
    for side in (-1, 1):
        x = side * 0.187
        box(
            "Reinforced leather strap",
            (x, -0.124, 0.252),
            (0.046, 0.013, 0.438),
            leather,
            root,
            0.006,
        )
        for z in (0.116, 0.400):
            box("Brass clasp", (x, -0.143, z), (0.065, 0.024, 0.065), brass, root, 0.009)
            box(
                "Clasp recess",
                (x, -0.158, z),
                (0.034, 0.007, 0.032),
                leather,
                root,
                0.004,
            )
        for z in (.054, .451):
            box("Brass corner protector", (side*.259, -.115, z),
                (.062, .034, .064), brass, root, .015)
            ball("Corner rivet", (side*.259, -.136, z), (.008, .005, .008), leather, root)
        for z in (.116, .400):
            ball("Press stud", (x, -.164, z), (.012, .006, .012), brass, root)
        for i in range(15):
            z = 0.054 + i * 0.028
            stroke(
                "Saddle stitch",
                [(side * 0.251, -0.134, z), (side * 0.252, -0.134, z + 0.010)],
                0.0018,
                mats["seam"],
                root,
            )
    stroke(
        "Rolled leather grip",
        [
            (-0.11, 0, 0.476),
            (-0.102, 0, 0.533),
            (-0.063, 0, 0.555),
            (0.066, 0, 0.555),
            (0.107, 0, 0.534),
            (0.115, 0, 0.475),
        ],
        0.021,
        mats["binding"],
        root,
    )
    box(
        "Rose grosgrain ribbon",
        (0, -0.134, 0.247),
        (0.089, 0.018, 0.468),
        mats["ribbon"],
        root,
        0.005,
    )
    box(
        "Ribbon crossing the lid",
        (0, 0, 0.494),
        (0.089, 0.223, 0.012),
        mats["ribbon"],
        root,
        0.005,
    )
    for side in (-1, 1):
        loop = [
            (
                side * 0.150 * sin(pi * t),
                -0.151 - 0.055 * sin(pi * t) ** 2,
                0.25 + side * 0.049 * sin(tau * t),
            )
            for t in (i / 36 for i in range(37))
        ]
        stroke("Ribbon bow loop", loop, 0.016, mats["ribbon"], root)
        mesh(
            "Folded ribbon tail",
            [
                (0, -0.153, 0.245),
                (side * 0.052, -0.165, 0.224),
                (side * 0.106, -0.171, 0.13),
                (side * 0.068, -0.171, 0.149),
                (side * 0.045, -0.169, 0.112),
            ],
            [(0, 1, 2, 3, 4)],
            mats["ribbon"],
            root,
        )
    ball("Ribbon knot", (0, -0.161, 0.247), (0.044, 0.025, 0.043), mats["ribbon"], root)
    return root


def corridor(camera, mats):
    pale, dark, mortar = mats["tile_light"], mats["tile_dark"], mats["stone"]
    checker(-7.0, 7.1, -1.51, 1.50, dark, pale, mortar)
    box("Near corridor end", (-7.04, 0, 1.63), (.23, 3.2, 3.35), mats["plaster"])
    box("Corridor plaster", (0, 1.55, 1.63), (14.5, 0.19, 3.35), mats["plaster"])
    box("Far corridor plaster", (6.98, 0, 1.63), (0.23, 3.20, 3.35), mats["plaster"])
    for x0, x1 in ((-7.2, 0.18), (1.39, 3.21), (4.36, 7.2)):
        mid = (x0 + x1) / 2
        box("Oak wainscot", (mid, 1.43, 0.48), (x1 - x0, 0.05, 0.87), mats["wood"])
        for z, thick in ((0.09, 0.12), (0.92, 0.085)):
            box("Wainscot rail", (mid, 1.393, z), (x1 - x0, 0.064, thick), mats["panel"])
        for k in range(int((x1 - x0) / 0.67)):
            x = x0 + 0.37 + k * 0.67
            box(
                "Wainscot raised panel",
                (x, 1.388, 0.49),
                (0.515, 0.030, 0.573),
                mats["panel"],
                bevel=0.024,
            )
    for x in (0.78, 3.80):
        frame = empty("Guest-room entrance")
        frame.location = (x, 1.405, 0)
        door_frame(frame, 1.13, 2.26, mats)
        box(
            "Room-number escutcheon",
            (x, 1.283, 1.91),
            (0.199, 0.032, 0.12),
            mats["binding"],
            bevel=0.019,
        )
        upright(
            "18" if x < 1 else "20",
            (x - 0.058, 1.259, 1.877),
            0.084,
            mats["brass"],
            None,
        )
    for x in (-4.48, -0.42, 2.45, 5.08):
        sconce(x, 1.43, 2.18, mats)
    for x in (-2.86, 5.92):
        picture(x, 1.425, 1.71, mats)
    box("Ceiling cornice", (0, 1.40, 3.08), (14.50, 0.18, 0.18), mats["panel"])
    light(
        "Opposite corridor windows",
        (-2.5, -2.2, 3.8),
        (0.5, 0, 1.1),
        420,
        (0.66, 0.81, 1),
        4.8,
    )
    light(
        "Sunlit vanishing point",
        (6.33, -0.46, 2.74),
        (0, 0.45, 1.15),
        77,
        (1, 0.68, 0.43),
        1.08,
    )
    courier, coat_panel = traveller(mats, (-5.1, 0.57, 0))
    case = suitcase(mats)
    camera.data.dof.aperture_fstop = 5.6

    def pose(q):
        approach = smooth(q / 0.50)
        depart = smooth((q - 0.68) / 0.32)
        turn = smooth((q - 0.47) / 0.10)
        laying = smooth((q - 0.51) / 0.11)
        release = smooth((q-.62)/.074)
        crouch = laying*(1-release)
        sidestep = smooth((q-.62)/.09)
        pos = (-5.26 + 5.60*approach + 4.65*depart, .55+.50*sidestep, 0)
        heading = (pi/2)*turn*(1-smooth((q-.64)/.10))
        walk(
            courier, approach + .83*depart, pos, heading, 4.5,
            .94*sin(pi*approach) + .91*sin(pi*depart), carrying=q < .64,
        )
        coat_panel.rotation_euler.y = .045*sin(53*q)*(.2 + .8*depart)
        if .47 < q < .70:
            bend = .83*crouch
            courier.pose(
                head=(.20*turn, -.40*crouch),
                right=(.055*crouch, .24, .10),
                left=(.12+.54*crouch, .12, .17),
                legs=(bend, bend), knees=(2*bend, 2*bend),
            )
            courier.root.location.z -= .852*(1-cos(bend))
        layer = bpy.context.view_layer
        assert layer is not None
        layer.update()
        grip = courier.right_hand.matrix_world @ Vector((.012, 0, -.071))
        case.rotation_euler = (
            .08*sin(47*q)*(1-laying),
            .12*(1-laying),
            -.14 + .45*turn,
        )
        # Rotate around the handle, then leave the case on its feet.
        held = grip - Euler(case.rotation_euler).to_matrix() @ Vector((0, 0, .555))
        ground = Vector((.67, .61, -.011))
        case.location = held.lerp(ground, smooth((q-.59)/.03))
        if q < 0.20:
            x = pos[0]
            camera_at(camera, (x + 1.23, -0.96, 1.63), (x - 0.01, 0.54, 1.51), 52)
        elif q < 0.68:
            t = (q - 0.20) / 0.48
            camera_at(
                camera,
                (-2.6 + 2.0 * t, -1.85, 1.87 - 0.55 * t),
                (pos[0] + .36, .65, 1.03 - .26*laying),
                36,
            )
        else:
            t = (q - 0.68) / 0.32
            camera_at(
                camera,
                (1.51 - .52*t, -1.08 + .26*t, .86 - .29*t),
                (.67, .61, .25),
                50 + 6 * t,
            )

    return pose


def shutter_window(at, mats, width=1.22, height=1.02):
    root = empty("Shuttered window")
    root.location = at
    frame, glass, blue = mats["panel"], mats["glass"], mats["shutter"]
    box(
        "Dark window reveal",
        (0, -0.018, 0),
        (width + 0.10, 0.059, height + 0.11),
        frame,
        root,
        0.024,
    )
    box(
        "Pale window glazing",
        (0, -0.055, 0),
        (width - 0.115, 0.026, height - 0.104),
        glass,
        root,
        0.016,
    )
    for x in (-width * 0.46, 0, width * 0.46):
        box(
            "Window mullion",
            (x, -0.078, 0),
            (0.041, 0.041, height - 0.03),
            mats["stone"],
            root,
            0.006,
        )
    for z in (-height * 0.46, -height * 0.15, height * 0.16, height * 0.46):
        box(
            "Window rail",
            (0, -0.082, z),
            (width - 0.043, 0.043, 0.036),
            mats["stone"],
            root,
            0.006,
        )
    for s in (-1, 1):
        x = s * (width / 2 + 0.173)
        box(
            "Painted shutter",
            (x, -0.027, 0),
            (0.33, 0.060, height + 0.01),
            blue,
            root,
            0.013,
        )
        for i in range(13):
            box(
                "Angled shutter slat",
                (x, -0.067, (i - 6) * height / 14),
                (0.296, 0.045, 0.028),
                blue,
                root,
                0.005,
            )
    box(
        "Stone sill",
        (0, -0.062, -height / 2 - 0.03),
        (width + 0.25, 0.20, 0.090),
        mats["stone"],
        root,
        0.014,
    )


def doorway_mist():
    from cinema_harbor import math_node

    mat = bpy.data.materials.new("Mottled lime theatrical mist")
    mat.use_nodes = True
    tree = mat.node_tree
    assert tree is not None
    output = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL")
    tree.nodes.remove(next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"))
    tex = tree.nodes.new("ShaderNodeTexCoord")
    length = tree.nodes.new("ShaderNodeVectorMath")
    assert isinstance(length, bpy.types.ShaderNodeVectorMath)
    assert length.inputs and length.outputs
    length.operation = "DISTANCE"
    tree.links.new(tex.outputs["Generated"], length.inputs[0])
    socket(length.inputs, "Vector_001").default_value = (0.5, 0.5, 0.5)
    edge = math_node(tree, "SUBTRACT", 0.49, length.outputs["Value"])
    edge = math_node(tree, "MAXIMUM", edge, 0.0)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    tree.links.new(tex.outputs["Generated"], noise.inputs["Vector"])
    assert isinstance(noise, bpy.types.ShaderNodeTexNoise)
    noise.noise_dimensions = "4D"
    socket(noise.inputs, "Scale").default_value = 4.8
    socket(noise.inputs, "Detail").default_value = 2
    variation = math_node(tree, "SUBTRACT", socket(noise.outputs, "Fac"), 0.39)
    density = math_node(tree, "MULTIPLY", edge, variation)
    density = math_node(tree, "MULTIPLY", density, 33.0)
    mist = tree.nodes.new("ShaderNodeVolumePrincipled")
    socket(mist.inputs, "Color").default_value = (0.09, 0.60, 0.032, 1)
    socket(mist.inputs, "Emission Color").default_value = (0.09, 0.46, 0.02, 1)
    socket(mist.inputs, "Anisotropy").default_value = 0.28
    tree.links.new(density, mist.inputs["Density"])
    emission = math_node(tree, "MULTIPLY", density, 0.075)
    tree.links.new(emission, mist.inputs["Emission Strength"])
    tree.links.new(mist.outputs["Volume"], output.inputs["Volume"])
    return mat, socket(noise.inputs, "W")


def entrance(camera, mats):
    checker(
        -1.92,
        1.94,
        0.04,
        4.02,
        mats["tile_dark"],
        mats["tile_light"],
        mats["stone"],
        0.44,
    )
    box(
        "Pebble courtyard",
        (0, -3.3, -0.085),
        (13, 6.7, 0.16),
        mats["path"],
        bevel=0.025,
    )
    for row in range(11):
        for col in range(5):
            box("Porch paver", ((col-2)*.63, -.32-row*.62, -.017),
                (.618, .609, .04), mats["stone" if col in (0,4) else "path"], bevel=.008)
    box("Door mat", (0, -.46, .019), (1.16, .61, .032), mats["binding"])
    for i in range(16):
        box("Coir rib", (0, -.73+i*.036, .039), (1.10, .021, .011), mats["wood"], bevel=.004)
    coral = material("Coral geranium", (.78,.105,.053), .58)
    for side in (-1, 1):
        sconce(side*.94, -.15, 2.07, mats)
        x = side*1.36
        lathe("Glazed planter", (x,-.54,.01),
              [(.16,0), (.19,.04), (.244,.37), (.26,.38), (.26,.43), (.21,.43), (.20,.35)],
              mats["shutter"])
        for i in range(15):
            angle = i*tau/15
            leaf = ball("Garden croton", (x+.15*cos(angle),-.54+.15*sin(angle),.52+.058*sin(3*angle)),
                        (.24, .077, .025), mats["garden"])
            leaf.rotation_euler = (0, -.48-.27*sin(4*angle), angle)
        for i in range(6):
            angle = i*tau/6
            cx, cy, cz = x+.13*cos(angle), -.54+.13*sin(angle), .7+.04*cos(3*angle)
            for j in range(5):
                a = j*tau/5+angle
                petal = ball("Geranium petal", (cx+.035*cos(a),cy+.022*sin(a),cz+.028*sin(a)),
                             (.041,.019,.014), coral)
                petal.rotation_euler = (.45, -.76*sin(a), a)
            ball("Pollen", (cx,cy-.011,cz+.012), (.018,.016,.018), mats["lamp"])
    for s in (-1, 1):
        box(
            "Garden edging",
            (s * 1.65, -3.26, 0.025),
            (0.101, 6.51, 0.1),
            mats["stone"],
            bevel=0.025,
        )
        box("Groundcover", (s * 4.56, -3.4, -0.034), (5.77, 6.74, 0.1), mats["garden"])
        box(
            "Lime stucco wing",
            (s * 4.85, 0.06, 1.58),
            (8.55, 0.33, 3.16),
            mats["plaster"],
        )
        for x in (2.07, 4.59, 7.11):
            shutter_window((s * x, -.127, 1.64), mats)
        box(
            "Limestone plinth",
            (s * 4.86, -0.139, 0.13),
            (8.54, 0.124, 0.27),
            mats["stone"],
        )
    box("Stucco lintel", (0, 0.06, 2.83), (1.22, 0.33, 0.89), mats["plaster"])
    box("Shadowed room back", (0, 3.96, 1.63), (4, 0.19, 3.26), mats["plaster_shadow"])
    for side in (-1, 1):
        box(
            "Interior sidewall",
            (side * 1.96, 2.05, 1.61),
            (0.185, 4.01, 3.21),
            mats["plaster_shadow"],
        )
    box("Interior ceiling", (0, 2.13, 3.22), (4.14, 4.26, 0.185), mats["plaster_shadow"])
    box("Façade coping", (0, -0.085, 3.24), (18.6, 0.43, 0.25), mats["stone"])
    frame = empty("Service doorway")
    pivot = door_frame(frame, 1.13, 2.34, mats)
    medallion = lathe(
        "Copper roundel",
        (0, -0.205, 2.73),
        [
            (0.001, 0),
            (0.237, 0),
            (0.253, 0.039),
            (0.219, 0.056),
            (0.194, 0.056),
            (0.001, 0.056),
        ],
        mats["brass"],
    )
    medallion.rotation_euler.x = pi / 2
    ball("Enamel center", (0, -0.265, 2.73), (0.186, 0.025, 0.186), mats["glass"])
    upright("18", (-0.092, -0.291, 2.674), 0.123, mats["white"], None)
    courier, cloak = traveller(mats, (-0.23, -4, 0), pi / 2)
    vapor, turbulence = doorway_mist()
    scene = bpy.context.scene
    assert scene is not None
    cycles = scene.cycles
    cycles.volume_step_rate = 12.0
    cycles.volume_max_steps = 12
    clouds = [ball("Convoluted theatrical puff", (0, 0, 0), (1, 1, 1), vapor) for _ in range(6)]
    mint = light(
        "Mint reflection on inner tile",
        (0.2, 1.46, 1.33),
        (0, -1, 0.62),
        0,
        (0.35, 1, 0.12),
        1.68,
    )
    light("Daylight bounce", (-1.7, -2.9, 4.9), (0, 0, 1.38), 103, (1, 0.79, 0.55), 4.8)
    light("Interior spill", (0.7, 2.4, 2.93), (0, 0.8, 0), 33, (0.77, 0.63, 0.46), 1.18)
    day_light((0, 0, 0), 2.2, 0.14)

    def pose(q):
        approach = smooth(q / 0.48)
        opening = smooth((q - 0.44) / 0.19)
        retreat = smooth((q - 0.68) / 0.20)
        pos = (
            -0.39 + 0.19 * approach - 0.55 * retreat,
            -4.14 + 3.48 * approach - 1.4 * retreat,
            0,
        )
        walk(
            courier,
            approach + .42 * retreat,
            pos,
            pi / 2 + 1.13 * retreat,
            3.35,
            (1 - smooth((q - 0.42) / 0.09)) + 0.72 * sin(pi * retreat),
        )
        cloak.rotation_euler.y = 0.043 * sin(37 * q) * (1 - approach + retreat)
        if q > 0.42:
            reach = sin(pi * smooth((q - 0.42) / 0.38))
            cover = smooth((q - 0.66) / 0.14)
            courier.pose(
                head=(0.48 * cover, -0.07 - 0.16 * cover),
                left=(0.94 * cover, -0.49 * cover, 0.15 + 1.91 * cover),
                right=(0.93 * reach, 0.27, 0.22 + 0.32 * reach),
                legs=(.31*sin(tau*1.6*retreat), -.31*sin(tau*1.6*retreat)),
            )
        pivot.rotation_euler.z = 1.77 * opening
        plume = smooth((q - 0.54) / 0.32)
        turbulence.default_value = q * 3.6
        mint.data.energy = 82 * plume
        for i, obj in enumerate(clouds):
            time = (q - 0.52 - i * 0.035) / (0.33 + i * 0.022)
            phase = max(0.0, time)
            frac = smooth(phase)
            obj.hide_render = not (time > 0)
            obj.location = (
                0.22 * sin(i * 2.21 + frac * 1.37) * (1 + phase * 0.19),
                0.87 - i * 0.10 - 1.76 * frac - 0.23 * i * frac,
                0.37 + i * 0.158 + 0.44 * frac + 0.14 * sin(i * 2.43 + frac * 3),
            )
            width = (0.18 + 0.48 * frac) * (1 - 0.037 * i)
            obj.scale = (
                width,
                0.62 + 0.63 * frac,
                0.25 + 0.34 * frac + 0.06 * sin(tau * frac + i),
            )
            obj.rotation_euler.z = i * 0.70 + phase * 0.34
        if q < 0.47:
            camera_at(
                camera,
                (-2.33 + 0.65 * q, -6.45 + 3.05 * q, 2.19 - 0.69 * q),
                (0, -0.70 + 1.1 * q, 1.20),
                40,
            )
        else:
            u = (q - 0.47) / 0.53
            camera_at(
                camera,
                (-2.40 - .70*u, -3.29 - .91*retreat, 1.70 - .18*u),
                (-.03-.27*retreat, -.19-1.21*retreat, 1.05 + .18*plume),
                42,
            )

    return pose


def brick_wall():
    rng = Random(227)
    mortar = material("Buff masonry mortar", (0.25, 0.171, 0.134), grain=31)
    colors = [
        material("Fired orange brick", color, grain=23)
        for color in (
            (0.183, 0.053, 0.036),
            (0.239, 0.071, 0.045),
            (0.287, 0.093, 0.061),
            (0.33, 0.126, 0.085),
            (0.247, 0.087, 0.067),
        )
    ]
    box("Brick wall substrate", (0, 0.50, 1.65), (9.72, 0.21, 3.53), mortar, bevel=0.035)
    for row in range(20):
        z = 0.075 + 0.172 * row
        for col in range(31):
            x = (col - 15) * 0.312 + 0.156 * (row % 2)
            box(
                "Raked header brick",
                (x, 0.400 + rng.uniform(-0.008, 0.008), z),
                (0.297, 0.11, 0.158),
                rng.choice(colors),
                bevel=0.010,
            )


def notebook(mats):
    root = empty("Pocket reporter's notebook")
    box(
        "Dark card cover",
        (0, 0, 0),
        (0.286, 0.194, 0.029),
        mats["binding"],
        root,
        0.015,
    )
    box(
        "Cream notebook block",
        (0, 0, 0.019),
        (0.267, 0.178, 0.026),
        mats["white"],
        root,
        0.009,
    )
    for y in (-0.058, -0.026, 0.008, 0.042):
        stroke(
            "Blue pencil rule",
            [(-0.112, y, 0.034), (0.116, y, 0.034)],
            0.0015,
            mats["shutter"],
            root,
        )
        stroke(
            "Shorthand pencil strokes",
            [
                (
                    x,
                    y + 0.011 + 0.007 * sin(70 * x + y * 16) + 0.003 * sin(180 * x),
                    0.036,
                )
                for x in (-0.092 + i * 0.005 for i in range(32))
            ],
            0.002,
            mats["coat"],
            root,
        )
    for i in range(9):
        x = (i - 4) * 0.025
        stroke(
            "Notebook wire binding",
            [
                (
                    x,
                    0.077 + 0.022 * cos(tau * k / 12),
                    0.027 + 0.020 * sin(tau * k / 12),
                )
                for k in range(13)
            ],
            0.0025,
            mats["brass"],
            root,
        )
    pencil = empty("Pencil in writing hand")
    box(
        "Yellow lacquer pencil",
        (0, 0, 0.073),
        (0.011, 0.012, 0.138),
        mats["brass"],
        pencil,
        0.003,
    )
    lathe(
        "Sharpened point",
        (0, 0, 0),
        [(0.0001, -0.020), (0.008, 0.019)],
        mats["binding"],
        pencil,
        10,
    )
    return root, pencil


def gossip(camera, mats):
    brick_wall()
    box("Slate alley", (0, -2.15, -0.084), (10.5, 5.2, 0.158), mats["path"], bevel=0.026)
    box("Pale masonry foundation", (0, 0.315, 0.082), (9.6, 0.19, 0.18), mats["stone"])
    box(
        "Old timber door",
        (-3.56, 0.254, 1.21),
        (1.12, 0.1, 2.41),
        mats["wood"],
        bevel=0.035,
    )
    for j in range(5):
        box(
            "Door beaded stile",
            (-4.03 + j * 0.224, 0.190, 1.21),
            (0.025, 0.025, 2.31),
            mats["panel"],
        )
    sconce(2.70, 0.29, 2.05, mats)
    picture(2.14, 0.29, 1.44, mats)
    light(
        "Coastal bounce",
        (-1.5, -3.9, 3.0),
        (0, 0.11, 1.32),
        260,
        (0.93, 0.82, 0.61),
        3.8,
    )
    light("Wall top rim", (1.61, 1.76, 3.65), (0, -0.30, 1.27), 160, (1, 0.54, 0.31), 2.3)
    light(
        "Blue sky bounce",
        (3.04, -0.56, 2.61),
        (-1, -0.1, 1.1),
        122,
        (0.58, 0.77, 1),
        2.55,
    )
    courier, _ = traveller(mats, (-0.63, -0.11, 0), -0.39)
    recorder = guest(
        (0.64, -0.06, 0),
        heading=pi + 0.43,
        outfit="business",
        skin="#c79574",
        shirt="#8993a6",
        trousers="#4c5a62",
        hair="#655144",
    )
    folio, pencil = notebook(mats)
    camera.data.dof.aperture_fstop = 5.6

    def pose(q):
        whisper = sin(pi * smooth((q - 0.12) / 0.40))
        jot = smooth((q - 0.39) / 0.14) * (1 - smooth((q - 0.82) / 0.16))
        glance = sin(pi * smooth((q - 0.68) / 0.32))
        bob = sin(51 * q)
        courier.root.rotation_euler.z = -0.32 + 0.22 * whisper - 0.25 * glance
        courier.root.location.x = -0.670 + 0.10 * whisper
        courier.pose(
            head=(-0.14 - 0.45 * glance, -0.045 - 0.16 * whisper),
            left=(0.30 * whisper, 0.13, 0.22),
            right=(0.97 * whisper, 0.16 - 0.68 * whisper, 0.22 + 1.91 * whisper),
            legs=(0.03, -0.025),
        )
        recorder.root.rotation_euler.z = pi + 0.41 - 0.18 * jot
        recorder.pose(
            head=(0.04 + 0.23 * glance, -0.07 - 0.31 * jot),
            left=(0.21, 0.25, 0.67 + 0.34 * jot),
            right=(0.34 + 0.19 * jot, 0.18, 0.72 + 0.31 * jot + 0.045 * bob * jot),
            legs=(-0.014, 0.017),
        )
        layer = bpy.context.view_layer
        assert layer is not None
        layer.update()
        palm = recorder.left_hand.matrix_world @ Vector((0.017, 0, -0.045))
        folio.location = palm + Vector((-0.053, 0.034, 0.022))
        folio.rotation_euler = (0.30 + 0.14 * jot, 0.06 - 0.15 * jot, -0.46)
        tip = recorder.right_hand.matrix_world @ Vector((0.027, 0, -0.069))
        pencil.location = tip.lerp(
            folio.location + Vector((0.037 * bob, 0.016 * sin(55 * q), 0.056)),
            0.72 * jot,
        )
        pencil.rotation_euler = (0.40, 0.31 + 0.14 * bob * jot, 0.39)
        if q < 0.56:
            t = q / 0.56
            camera_at(
                camera,
                (0.07 - 0.45 * t, -3.34 + 0.58 * t, 1.53 - 0.04 * t),
                (0, -0.08, 1.31),
                47 + 2 * t,
            )
        else:
            u = (q - 0.56) / 0.44
            camera_at(
                camera,
                (-0.91 + 0.34 * u, -2.73 - 0.45 * u, 1.42 + 0.06 * u),
                (0.08, -0.09, 1.29),
                47,
            )

    return pose


def hotel_arch(mats):
    radius, pier = 1.57, 2.63
    for s in (-1, 1):
        box(
            "Stone canopy column",
            (s * radius, -0.31, pier * 0.5),
            (0.26, 0.46, pier),
            mats["stone"],
            bevel=0.055,
        )
        box(
            "Limestone pier foot",
            (s * radius, -0.31, 0.15),
            (0.37, 0.53, 0.29),
            mats["stone"],
            bevel=0.032,
        )
    for i in range(18):
        a, b = pi * i / 18 + 0.011, pi * (i + 1) / 18 - 0.011
        for mat, front, back, inner, outer, name in (
            (
                mats["stone"],
                -0.48,
                0.04,
                radius - 0.03,
                radius + 0.21,
                "Stone arch voussoir",
            ),
            (
                mats["shutter"],
                -0.92,
                -0.47,
                radius + 0.08,
                radius + 0.22,
                "Enamel canopy arch",
            ),
        ):
            points = [
                (r * cos(t), y, pier + r * sin(t))
                for y in (front, back)
                for r, t in ((inner, a), (outer, a), (outer, b), (inner, b))
            ]
            mesh(
                name,
                points,
                [
                    (0, 1, 2, 3),
                    (7, 6, 5, 4),
                    (0, 4, 5, 1),
                    (1, 5, 6, 2),
                    (2, 6, 7, 3),
                    (3, 7, 4, 0),
                ],
                mat,
            )
    checker(-1.6, 1.6, .20, 3.8, mats["tile_dark"], mats["tile_light"], mats["stone"], .4, .22)
    box("Reception wall", (0, 3.8, 1.95), (3.6, .15, 4), mats["plaster_shadow"])
    box("Walnut reception desk", (0, 2.62, .68), (2.3, .60, .95), mats["wood"])
    box("Polished counter", (0, 2.62, 1.18), (2.43, .68, .085), mats["stone"])
    for i in range(-3, 4):
        box("Recessed panel", (i*.315, 2.31, .69), (.27, .04, .73), mats["binding"])
        box("Panel veneer", (i*.315, 2.28, .69), (.23, .03, .68), mats["wood"])
        for j in range(4):
            box("Key cubby", (i*.18, 3.70, 1.46+j*.16), (.16, .12, .14), mats["wood"])
            if (i+j)%3:
                ball("Key fob", (i*.18, 3.62, 1.46+j*.16), (.027, .012, .046), mats["brass"])
    for x in (-1.07, 1.07):
        sconce(x, 3.63, 1.87, mats)
    light("Reception downlight", (0, 2.31, 3.22), (0, 2.8, .7), 138, (1, .68, .41), 1.6)
    box("Glazed transom", (0, .34, 3.06), (3.16, .11, 1.76), mats["glass"])
    for i in range(-4, 5):
        box("Transom rib", (i*.34, .26, 3.06), (.044, .07, 1.76), mats["brass"])
    for z in (2.21, 2.63, 3.4):
        box("Transom rail", (0, .21, z), (3.14, .08, .074), mats["brass"])
    doors = []
    for side in (-1, 1):
        x = side * .62
        leaf = empty("Sliding hotel door")
        doors.append((leaf, side))
        box(
            "Hotel entrance glass",
            (x, 0.48, 1.12),
            (1.19, 0.10, 2.14),
            mats["glass"],
            parent=leaf, bevel=0.032,
        )
        for j in (-1, 1):
            box(
                "Bronze door mullion",
                (x + j * 0.587, 0.397, 1.12),
                (0.068, 0.078, 2.15),
                mats["brass"],
                parent=leaf, bevel=0.010,
            )
        box(
            "Brass push bar",
            (x, 0.39, 0.99),
            (1.15, 0.076, 0.048),
            mats["brass"],
            parent=leaf, bevel=0.009,
        )
    return doors


def pavement(mats):
    rng = Random(631)
    box("Hotel paver foundation", (0, -4.2, -0.109), (15.3, 9.3, 0.202), mats["stone"])
    shades = [mats["tile_light"], mats["stone"], mats["path"]]
    for row in range(15):
        for col in range(18):
            x = (col - 8.5) * 0.82 + 0.37 * (row % 2)
            y = -0.28 - row * 0.55
            if abs(x) > 7.46:
                continue
            box(
                "Rectangular forecourt flag",
                (x, y, -0.021),
                (0.804, 0.535, 0.037),
                rng.choice(shades),
                bevel=0.007,
            )


def rat(mats, index):
    fur = mats["fur_dark"] if index % 2 else mats["fur"]
    body = empty("Running roof rat")
    ball("Rat rump", (-0.072, 0, 0.142), (0.211, 0.104, 0.108), fur, body)
    ball("Rat shoulder", (0.068, 0, 0.141), (0.145, 0.089, 0.085), fur, body)
    head = ball("Tapered rat head", (0.193, 0, 0.135), (0.127, 0.072, 0.069), fur, body)
    head.rotation_euler.y = 0.26
    ball("Snout", (0.263, 0, 0.108), (0.076, 0.046, 0.040), fur, body)
    ball(
        "Small black nose",
        (0.326, 0, 0.105),
        (0.025, 0.025, 0.021),
        mats["binding"],
        body,
    )
    for sign in (-1, 1):
        ear = ball(
            "Small rounded ear",
            (0.159, sign * 0.055, 0.205),
            (0.036, 0.028, 0.046),
            fur,
            body,
        )
        ear.rotation_euler.x = sign * 0.31
        inner = ball(
            "Warm inner ear",
            (0.163, sign * 0.073, 0.208),
            (0.024, 0.017, 0.031),
            mats["ear"],
            body,
        )
        inner.rotation_euler.x = sign * 0.31
        ball(
            "Wet black eye",
            (0.211, sign * 0.056, 0.158),
            (0.017, 0.013, 0.017),
            mats["binding"],
            body,
        )
        ball(
            "Eye catchlight",
            (0.218, sign * 0.066, 0.164),
            (0.006, 0.004, 0.005),
            mats["white"],
            body,
        )
        for j in range(5):
            stroke(
                "Face whisker",
                [
                    (0.276, sign * 0.038, 0.109),
                    (0.306, sign * 0.064, 0.103 + j * 0.008),
                    (0.345 + j * 0.008, sign * (0.098 + j * 0.014), 0.080 + j * 0.014),
                ],
                0.0015,
                mats["whisker"],
                body,
            )
    feet = []
    for u in (-1, 1):
        for s in (-1, 1):
            foot = empty("Jointed rat foot", body)
            foot.location = (u * 0.094, s * 0.069, 0.089)
            ball("Furred hock", (-0.007, 0, -0.022), (0.041, 0.030, 0.056), fur, foot)
            ball(
                "Small pink paw",
                (0.033, 0, -0.072),
                (0.046, 0.024, 0.015),
                mats["ear"],
                foot,
            )
            feet.append((foot, s * u))
    trail = stroke(
        "Scaled rat tail",
        [(-0.234 - i * 0.018, 0, 0.124 * exp(-0.145 * i)) for i in range(26)],
        0.014,
        mats["ear"],
        body,
    )
    for i, vertex in enumerate(trail.data.splines[0].points):
        vertex.radius = 1.0 - 0.035 * i
    return body, feet, trail


def forecourt(camera, mats):
    from cinema_beach import coconut_palms

    palms = []
    pavement(mats)
    for side in (-1, 1):
        box(
            "Glazed hotel wing",
            (side * 4.02, 1.30, 2.44),
            (4.85, 3.05, 5.06),
            mats["hotel"],
        )
        box(
            "Forecourt lawn",
            (side * 6.46, -4.74, -0.060),
            (2.89, 6.25, 0.13),
            mats["garden"],
        )
        for z in (1.09, 2.76, 4.25):
            for col in range(3):
                shutter_window((side * (2.19 + col * 1.36), -0.24, z), mats, 0.85, 0.72)
        for z in (1.77, 3.38, 4.98):
            box(
                "Travertine hotel stringcourse",
                (side * 3.86, -0.29, z),
                (4.66, 0.21, 0.153),
                mats["stone"],
            )
        for x, y, size in ((side * 5.40, -3.89, 3.69), (side * 6.62, -6.5, 4.22)):
            box(
                "Raised planter plinth",
                (x, y, 0.15),
                (1.32, 1.25, 0.34),
                mats["stone"],
                bevel=0.078,
            )
            box(
                "Planter bed",
                (x, y, 0.327),
                (1.13, 1.07, 0.037),
                mats["garden"],
                bevel=0.055,
            )
            palms.append((x, y, .34, size))
    box("Garden boundary", (0, 3.96, -.11), (32, 7.8, .21), mats["garden"])
    palms.extend((x, 2.53, 0, height) for x, height in ((7.63, 3.6), (9.24, 4.2)))
    coconut_palms(palms)
    box("Hotel center masonry", (0, 1.55, 4.57), (4.31, 3.24, 1.68), mats["hotel"])
    box("Hotel cornice", (0, -0.19, 5.40), (4.48, 0.34, 0.18), mats["stone"])
    box(
        "Hotel nameplate",
        (0, -0.265, 4.80),
        (3.45, 0.095, 0.60),
        mats["binding"],
        bevel=0.034,
    )
    upright("HOTEL BELVEDERE", (-1.340, -0.329, 4.719), 0.27, mats["brass"], None)
    doors = hotel_arch(mats)
    box(
        "Travertine arch step",
        (0, -0.59, 0.081),
        (3.63, 1.25, 0.155),
        mats["stone"],
        bevel=0.034,
    )
    box(
        "Hotel upper landing",
        (0, -0.14, 0.168),
        (3.41, 0.73, 0.105),
        mats["stone"],
        bevel=0.025,
    )
    for x in (-2.18, 2.17):
        sconce(x, -0.43, 2.42, mats)
    light("Amber lobby glow", (0, 0.67, 2.2), (0, -0.93, 0.25), 110, (1, 0.72, 0.48), 1.47)
    light(
        "Sun bounced off pavement",
        (-2.4, -5.1, 4.73),
        (0, 0, 1.57),
        190,
        (0.75, 0.87, 1),
        4.45,
    )
    day_light((0, 0, 0), 2.4, 0.17)
    courier, coat_panel = traveller(mats, (1.1, -0.40, 0.14), -pi / 2)
    rats = [rat(mats, i) for i in range(5)]
    camera.data.dof.aperture_fstop = 6.3

    def pose(q):
        advance = smooth((q - .15) / .41)
        sidestep = smooth((q - .64) / .23)
        opening = smooth((q-.06)/.12) * (1-smooth((q-.73)/.11))
        for leaf, side in doors:
            leaf.location.x = side * 1.19 * opening
        depth = .64 - 3.84 * advance
        step = .22 - .06*smooth((-.48-depth)/.12) - .16*smooth((-1.13-depth)/.18)
        walk(
            courier,
            advance + .4*sidestep,
            (.49 + .42*advance + 1.48*sidestep, depth, step),
            -pi / 2 + .57*sidestep,
            3.75,
            .9*sin(pi*advance) + .58*sin(pi*sidestep),
        )
        coat_panel.rotation_euler.y = 0.043 * sin(46 * q) * (0.10 + 0.90 * advance)
        if q > 0.68:
            courier.pose(
                head=(-0.86 * sidestep, -0.54 * sidestep),
                right=(-0.08, 0.16, 0.48 * sidestep),
                left=(-0.06, 0.24 - 0.12 * sidestep, 0.26),
            )
        for index, (body, feet, tail) in enumerate(rats):
            now = (q - 0.56 - 0.038 * index) / (0.42 - 0.025 * index)
            t = max(0.0, now)
            theta = -pi / 2 + (-0.17 + 0.074 * index) * smooth(t / 0.83)
            distance = (3.64 + .22 * index) * t
            x = (index - 2) * 0.33 + cos(theta) * distance
            y = .36 + sin(theta) * distance
            run = tau * (10 + index * 0.8) * t
            visible = now > 0
            body.hide_render = not visible
            for child in body.children_recursive:
                child.hide_render = not visible
            body.location = (
                x,
                y,
                .004 + .013*(1 + sin(run*2)) + .22
                - .06*smooth((-.48-y)/.14) - .16*smooth((-1.13-y)/.18),
            )
            body.rotation_euler = (0, 0.15 * cos(run * 2), theta + 0.091 * cos(run))
            body.scale = (
                (0.94 + 0.045 * index) * (1 + 0.055 * cos(run * 2)),
                0.90 + 0.065 * index,
                1 - 0.055 * cos(run * 2),
            )
            for foot, sign in feet:
                foot.rotation_euler.y = sign * 0.73 * sin(run)
            for n, vertex in enumerate(tail.data.splines[0].points):
                f = n / 25
                vertex.co = (
                    -0.234 - 0.44 * f,
                    0.106 * f * sin(run - 0.77 * n * 0.14),
                    0.117 * exp(-3.5 * f) + 0.023 * f,
                    1,
                )
        if q < 0.44:
            t = smooth(q / 0.44)
            camera_at(
                camera,
                (-1.62 - 1.50*t, -11.6 + 5.33*t, 3.75 - .84*t),
                (0, -0.22, 2.45 - 1.13 * t),
                36 + 3 * t,
            )
        elif q < 0.61:
            t = (q - 0.44) / 0.17
            camera_at(
                camera,
                (-3.12 + 0.73 * t, -6.27 + 0.41 * t, 2.47 - 0.50 * t),
                (.47+.27*t, -1.25-.45*t, 1.11),
                44,
            )
        else:
            t = (q - 0.61) / 0.39
            camera_at(
                camera,
                (-1.28 + .85*t, -4.50 - 1.47*t, .63 - .38*t),
                (-.14, -.16 - 3.50*t, .48 - .30*t),
                48 - 19*t,
            )

    return pose


def setup(name: str):
    camera = camera_for(name in {"stink", "ratten"})
    MATERIALS.clear()
    mats = {
        "path": material("Sand-colored flagstone", (0.45, 0.38, 0.28), grain=31),
        "stone": material("Pale shell limestone", (0.66, 0.57, 0.38), grain=18),
        "plaster": material("Pale sage lime plaster", (0.43, 0.46, 0.31), grain=23),
        "plaster_shadow": material("Interior smoky olive plaster", (0.122, 0.129, 0.107), grain=21),
        "tile_light": material("Ivory checker tile", (0.61, 0.64, 0.49), 0.36, grain=21),
        "tile_dark": material("Deep green slate", (0.034, 0.073, 0.065), 0.36, grain=22),
        "wood": material("Fumed oak", (0.235, 0.101, 0.048), 0.42, grain=15),
        "panel": material("Honey oak trim", (0.317, 0.141, 0.061), 0.41, grain=19),
        "binding": material("Umber horn and book cloth", (0.021, 0.025, 0.023), 0.45, grain=35),
        "case": material("Oxblood travel leather", (0.23, 0.027, 0.016), 0.42, grain=70),
        "case_lid": material("Oxblood leather lid", (0.29, 0.043, 0.025), 0.44, grain=70),
        "ribbon": material("Rose pink grosgrain", (0.60, 0.20, 0.29), 0.47, grain=69),
        "seam": material("Saddle thread", (0.58, 0.37, 0.20), 0.84),
        "coat": material("Dark blue gabardine", (0.030, 0.048, 0.060), 0.66, grain=83),
        "brass": material("Polished antique brass", (0.69, 0.45, 0.16), 0.28, 0.74),
        "lamp": material("Warm opal glass", (0.89, 0.58, 0.24), 0.41, glow=1.65),
        "hotel": material("Faded blue hotel façade", (0.134, 0.284, 0.32), 0.74, grain=13),
        "shutter": material("Deep teal exterior enamel", (0.032, 0.183, 0.19), 0.43, grain=16),
        "glass": material("Reflection in blue glazing", (0.174, 0.357, 0.54), 0.30, 0.56),
        "garden": material("Salt-tolerant green planting", (0.21, 0.34, 0.073), 0.69, grain=35),
        "white": material("Warm white card", (0.81, 0.76, 0.60), 0.72),
        "fur": material("Grizzled brown rat fur", (0.166, 0.091, 0.054), 0.81, grain=95),
        "fur_dark": material("Grizzled grey rat fur", (0.104, 0.084, 0.079), 0.80, grain=96),
        "ear": material("Muted pink ear and paw", (0.34, 0.13, 0.11), 0.63, grain=66),
        "whisker": material("Fine grey whiskers", (0.54, 0.48, 0.36), 0.67),
    }
    return {
        "spreng": corridor,
        "stink": entrance,
        "tuschel": gossip,
        "ratten": forecourt,
    }[name](camera, mats)
