"""Build the resort terrace shot and sample its camera and set animation."""

from math import cos, exp, pi, sin
from random import Random

import bpy
from mathutils import Vector


def setup(name: str):
    rng = Random(971)
    scene = bpy.context.scene
    scene.cycles.max_bounces = max(8, scene.cycles.max_bounces)
    scene.cycles.transmission_bounces = max(8, scene.cycles.transmission_bounces)

    def material(label, color, roughness=0.42, metal=0, transmission=0, emission=0):
        mat = bpy.data.materials.new(label)
        mat.diffuse_color = (*color, 1)
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        for key, value in (
            ("Base Color", (*color, 1)),
            ("Roughness", roughness),
            ("Metallic", metal),
            ("Transmission Weight", transmission),
            ("Emission Color", (*color, 1)),
            ("Emission Strength", emission),
        ):
            shader.inputs[key].default_value = value
        return mat

    def texture(mat, colors, scale, strength, distance):
        tree = mat.node_tree
        coords = tree.nodes.new("ShaderNodeTexCoord")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3
        tree.links.new(coords.outputs["Object"], noise.inputs["Vector"])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        for point, color in zip(ramp.color_ramp.elements, colors):
            point.color = (*color, 1)
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        shader = tree.nodes.get("Principled BSDF")
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
        return noise, coords

    def style(obj, label, mat, smooth=False):
        obj.name = label
        obj.data.materials.append(mat)
        if smooth:
            for face in obj.data.polygons:
                face.use_smooth = True
        return obj

    def mesh(label, vertices, faces, mat, smooth=False):
        data = bpy.data.meshes.new(label)
        data.from_pydata(vertices, [], faces)
        data.update()
        obj = bpy.data.objects.new(label, data)
        scene.collection.objects.link(obj)
        return style(obj, label, mat, smooth)

    def box(label, position, scale, mat, bevel=0):
        vertices = [
            (scale[0] * x / 2, scale[1] * y / 2, scale[2] * z / 2)
            for x, y, z in (
                (-1, -1, -1),
                (1, -1, -1),
                (1, 1, -1),
                (-1, 1, -1),
                (-1, -1, 1),
                (1, -1, 1),
                (1, 1, 1),
                (-1, 1, 1),
            )
        ]
        obj = mesh(
            label,
            vertices,
            [
                (3, 2, 1, 0),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
                (4, 5, 6, 7),
            ],
            mat,
        )
        obj.location = position
        if bevel:
            modifier = obj.modifiers.new("Rounded edges", "BEVEL")
            modifier.width = bevel
            modifier.segments = 2
            obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
        return obj

    def lathe(label, position, profile, mat, sides=40):
        vertices = [
            (r * cos(2 * pi * i / sides), r * sin(2 * pi * i / sides), z)
            for r, z in profile
            for i in range(sides)
        ]
        faces = [
            (
                j * sides + i,
                j * sides + (i + 1) % sides,
                (j + 1) * sides + (i + 1) % sides,
                (j + 1) * sides + i,
            )
            for j in range(len(profile) - 1)
            for i in range(sides)
        ]
        obj = mesh(label, vertices, faces, mat, True)
        obj.location = position
        return obj

    def ellipsoid(label, position, scale, mat, rings=10, sides=16):
        profile = [
            (max(0.0001, sin(pi * i / rings)), -cos(pi * i / rings))
            for i in range(rings + 1)
        ]
        obj = lathe(label, position, profile, mat, sides)
        obj.scale = scale
        return obj

    def line(label, points, thickness, mat, resolution=2):
        data = bpy.data.curves.new(label, "CURVE")
        data.dimensions = "3D"
        data.resolution_u = 8
        data.bevel_depth = thickness
        data.bevel_resolution = resolution
        spline = data.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for point, xyz in zip(spline.points, points):
            point.co = (*xyz, 1)
        obj = bpy.data.objects.new(label, data)
        scene.collection.objects.link(obj)
        data.materials.append(mat)
        return obj

    travertine = material("Honey limestone", (0.71, 0.47, 0.246), 0.76)
    texture(travertine, ((0.43, 0.263, 0.118), (0.88, 0.67, 0.37)), 7, 0.21, 0.07)
    chalk = material("Pale carved stone", (0.8, 0.68, 0.47), 0.64)
    texture(chalk, ((0.52, 0.42, 0.25), (0.88, 0.76, 0.57)), 13, 0.20, 0.045)
    grout = material("Limestone joints", (0.27, 0.19, 0.12))
    timber = material("Oiled walnut", (0.17, 0.064, 0.022), 0.36)
    texture(timber, ((0.064, 0.022, 0.008), (0.28, 0.114, 0.04)), 16, 0.19, 0.02)
    brass = material("Brushed antique brass", (0.52, 0.27, 0.078), 0.26, 0.78)
    rind = material("Lime rind", (0.14, 0.30, 0.006))
    pulp = material("Lime flesh", (0.48, 0.68, 0.095), 0.36)
    linen = material("Ivory linen", (0.87, 0.78, 0.58), 0.89)
    cyan = material("Petrol linen", (0.017, 0.20, 0.21), 0.79)
    amber = material(
        "Hibiscus and passionfruit", (0.79, 0.143, 0.016), 0.11, transmission=0.19
    )
    glass = material("Handblown glass", (0.96, 0.99, 1), 0.075, transmission=1)
    ice = material("Cocktail ice", (0.79, 0.94, 1), 0.18, transmission=0.7)
    ceramic = material("Glazed porcelain", (0.92, 0.84, 0.65), 0.22)
    obsidian = material("Tortoiseshell acetate", (0.075, 0.029, 0.016), 0.21)
    lens = material(
        "Amber tinted lenses", (0.18, 0.087, 0.026), 0.17, transmission=0.44
    )
    crust = material("Cracked baked crust", (0.42, 0.18, 0.042), 0.75)
    texture(crust, ((0.16, 0.049, 0.008), (0.65, 0.304, 0.066)), 47, 0.65, 0.05)
    crumb = material("Bread crumb", (0.73, 0.49, 0.22), 0.82)
    coral = material("Bougainvillea bracts", (0.7, 0.073, 0.10), 0.48)
    blush = material("Peach bougainvillea bracts", (0.92, 0.218, 0.09), 0.48)
    bark = material("Palm bark", (0.27, 0.172, 0.068), 0.81)
    texture(bark, ((0.118, 0.062, 0.027), (0.43, 0.31, 0.144)), 13, 0.48, 0.10)
    leaves = [
        material("Palm foliage", color, 0.55)
        for color in (
            (0.075, 0.20, 0.014),
            (0.14, 0.28, 0.025),
            (0.22, 0.35, 0.035),
            (0.31, 0.41, 0.04),
        )
    ]
    tile_colors = [
        material("Terracotta", color, 0.72)
        for color in (
            (0.44, 0.218, 0.113),
            (0.55, 0.278, 0.139),
            (0.56, 0.328, 0.198),
            (0.47, 0.281, 0.171),
            (0.62, 0.371, 0.221),
            (0.54, 0.309, 0.163),
        )
    ]
    for mat in tile_colors:
        color = tuple(mat.diffuse_color)[:3]
        texture(
            mat,
            (tuple(c * 0.74 for c in color), tuple(c * 1.16 for c in color)),
            12,
            0.29,
            0.045,
        )

    box("Terrace foundation", (0, -2, -0.28), (15, 10.5, 0.48), grout)
    tiles = [
        box("Terracotta paver", (0, 0, 0), (0.735, 0.735, 0.065), mat, 0.013)
        for mat in tile_colors
    ]
    for j in range(13):
        for i in range(17):
            tile = rng.choice(tiles).copy()
            scene.collection.objects.link(tile)
            tile.location = ((i - 8) * 0.75, j * 0.75 - 7, -0.016)
    for tile in tiles:
        bpy.data.objects.remove(tile, do_unlink=True)

    rail_y = 2.7
    for z, thickness, depth in (
        (0.10, 0.20, 0.39),
        (0.24, 0.09, 0.30),
        (0.77, 0.10, 0.34),
        (0.89, 0.14, 0.43),
    ):
        box("Balustrade molding", (0, rail_y, z), (14, depth, thickness), chalk, 0.028)
    spindle = [
        (0, 0.265),
        (0.105, 0.265),
        (0.10, 0.29),
        (0.066, 0.325),
        (0.08, 0.40),
        (0.075, 0.46),
        (0.042, 0.556),
        (0.07, 0.654),
        (0.092, 0.693),
        (0.085, 0.74),
        (0, 0.74),
    ]
    for i in range(39):
        x = (i - 19) * 0.34
        if i % 9 == 1:
            box("Balustrade pier", (x, rail_y, 0.50), (0.37, 0.37, 0.58), chalk, 0.025)
        elif i % 9 not in (0, 2):
            lathe("Turned baluster", (x, rail_y, 0), spindle, chalk, 20)

    columns = set()

    def arch(y, spring=2.64, radius=1.26):
        left, right = y - radius, y + radius
        for column_y in (left, right):
            column_y = round(column_y, 3)
            if column_y in columns:
                continue
            columns.add(column_y)
            for z, w, h in (
                (0.12, 0.62, 0.24),
                (0.29, 0.51, 0.13),
                (2.49, 0.49, 0.16),
                (2.61, 0.60, 0.15),
            ):
                box("Column molding", (2.84, column_y, z), (w, w, h), chalk, 0.023)
            lathe(
                "Limestone shaft",
                (2.84, column_y, 0),
                [
                    (0, 0.27),
                    (0.199, 0.27),
                    (0.203, 0.36),
                    (0.167, 0.49),
                    (0.149, 2.39),
                    (0.19, 2.46),
                    (0, 2.49),
                ],
                travertine,
                24,
            )
        for i in range(15):
            a = i * pi / 15 + 0.008
            b = (i + 1) * pi / 15 - 0.008
            vertices = [
                (x, y + r * cos(t), spring + r * sin(t))
                for x in (2.62, 3.06)
                for t, r in (
                    (a, radius),
                    (b, radius),
                    (b, radius + 0.27),
                    (a, radius + 0.27),
                )
            ]
            mesh(
                "Arch voussoir",
                vertices,
                [
                    (3, 2, 1, 0),
                    (0, 1, 5, 4),
                    (1, 2, 6, 5),
                    (2, 3, 7, 6),
                    (3, 0, 4, 7),
                    (4, 5, 6, 7),
                ],
                chalk if i == 7 else travertine,
            )

    for y in (-3.63, -1.11, 1.41):
        arch(y)
    for z, w, h in ((4.10, 0.76, 0.16), (4.27, 0.83, 0.17), (4.43, 0.96, 0.17)):
        box("Arcade cornice", (2.84, -1.09, z), (w, 9.2, h), chalk, 0.019)
    for i in range(42):
        box(
            "Rounded terracotta eave",
            (2.85, -5.73 + i * 0.22, 4.53),
            (1.04, 0.198, 0.115),
            tile_colors[i % len(tile_colors)],
            0.045,
        )

    lantern_glow = material("Warm lantern glass", (1, 0.42, 0.05), emission=3.4)
    for y in (-1.11, 1.41):
        line("Lantern hook", [(2.83, y, 3.89), (2.83, y, 3.46)], 0.016, brass)
        ellipsoid("Warm lantern", (2.83, y, 3.24), (0.092, 0.092, 0.182), lantern_glow)
        for z, r in ((3.07, 0.104), (3.40, 0.113), (3.43, 0.086)):
            lathe(
                "Lantern collar",
                (2.83, y, z),
                [(0, 0), (r, 0), (r, 0.027), (0, 0.027)],
                brass,
                12,
            )
        for i in range(6):
            t = i * pi / 3
            line(
                "Lantern frame",
                [
                    (2.83 + r * cos(t), y + r * sin(t), z)
                    for r, z in ((0.087, 3.07), (0.129, 3.19), (0.113, 3.38))
                ],
                0.009,
                brass,
            )

    # The tabletop is close enough for the lens to catch the glass rim and paper grain.
    tx, ty, tz = -0.43, -1.45, 1.03
    tabletop = material("Green-veined marble", (0.70, 0.72, 0.60), 0.27)
    texture(tabletop, ((0.36, 0.41, 0.34), (0.88, 0.87, 0.73)), 3.2, 0.07, 0.021)
    tree = tabletop.node_tree
    nodes = tree.nodes
    wave = nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 1.45
    wave.inputs["Distortion"].default_value = 30
    wave.inputs["Detail Scale"].default_value = 2.8
    tree.links.new(
        nodes.get("Texture Coordinate").outputs["Object"], wave.inputs["Vector"]
    )
    veins = nodes.new("ShaderNodeMapRange")
    veins.inputs["From Min"].default_value = 0.958
    veins.inputs["From Max"].default_value = 0.991
    veins.inputs["To Max"].default_value = 0.59
    tree.links.new(wave.outputs["Fac"], veins.inputs[0])
    layers = nodes.new("ShaderNodeMixRGB")
    tree.links.new(veins.outputs[0], layers.inputs[0])
    tree.links.new(nodes.get("Color Ramp").outputs["Color"], layers.inputs[1])
    layers.inputs[2].default_value = (0.19, 0.25, 0.19, 1)
    tree.links.new(layers.outputs[0], nodes.get("Principled BSDF").inputs["Base Color"])
    lathe(
        "Polished marble tabletop",
        (tx, ty, tz),
        [
            (0, -0.086),
            (1.04, -0.086),
            (1.08, -0.054),
            (1.08, -0.013),
            (1.065, 0),
            (0, 0),
        ],
        tabletop,
        96,
    )
    lathe(
        "Cast table pedestal",
        (tx, ty, 0),
        [
            (0, 0.04),
            (0.54, 0.04),
            (0.53, 0.10),
            (0.24, 0.15),
            (0.13, 0.23),
            (0.102, 0.54),
            (0.147, 0.76),
            (0.31, 0.92),
            (0, 0.96),
        ],
        brass,
    )
    for a in (0, 2 * pi / 3, 4 * pi / 3):
        line(
            "Scrolled table foot",
            [
                (tx + r * cos(a), ty + r * sin(a), z)
                for r, z in ((0.11, 0.49), (0.19, 0.24), (0.36, 0.12), (0.65, 0.06))
            ],
            0.042,
            brass,
        )

    # Coupe, light-catching lip, visible fruit, ice and condensation.
    gx, gy = -0.79, -1.29
    lathe(
        "Coupe glass",
        (gx, gy, tz + 0.006),
        [
            (0, 0),
            (0.145, 0),
            (0.151, 0.008),
            (0.142, 0.019),
            (0.039, 0.028),
            (0.023, 0.048),
            (0.018, 0.20),
            (0.027, 0.232),
            (0.074, 0.244),
            (0.123, 0.263),
            (0.173, 0.299),
            (0.212, 0.353),
            (0.237, 0.413),
            (0.239, 0.425),
            (0.234, 0.426),
            (0.231, 0.412),
            (0.203, 0.35),
            (0.165, 0.302),
            (0.112, 0.271),
            (0.062, 0.255),
            (0, 0.253),
        ],
        glass,
        64,
    )
    lathe(
        "Cocktail meniscus",
        (gx, gy, tz + 0.006),
        [
            (0, 0.257),
            (0.049, 0.259),
            (0.109, 0.274),
            (0.161, 0.305),
            (0.200, 0.352),
            (0.21, 0.374),
            (0.207, 0.378),
            (0.194, 0.374),
            (0, 0.374),
        ],
        amber,
        64,
    )
    ice_cubes = []
    for i in range(3):
        a = i * 2.05
        cube = box(
            "Wet ice",
            (gx + 0.102 * cos(a), gy + 0.094 * sin(a), tz + 0.391),
            (0.081, 0.074, 0.058),
            ice,
            0.016,
        )
        ice_cubes.append((cube, cube.location.copy(), a))
    for i in range(29):
        a = rng.uniform(pi, 2 * pi)
        z = rng.uniform(0.32, 0.412)
        r = 0.185 + (z - 0.32) * 0.56
        d = rng.uniform(0.003, 0.007)
        ellipsoid(
            "Condensation",
            (gx + r * cos(a), gy + r * sin(a), tz + 0.006 + z),
            (d, d, d * 1.29),
            glass,
            5,
            8,
        )

    def lime_slice():
        origin = Vector((gx + 0.16, gy + 0.135, tz + 0.465))
        normal = Vector((0.55, -0.81, 0.17)).normalized()
        up = Vector((0, 0, 1))
        across = up.cross(normal).normalized()
        up = normal.cross(across).normalized()

        def vertex(r, t, w):
            return tuple(
                origin + (r * cos(t)) * across + (r * sin(t)) * up + w * normal
            )

        angles = [i * 2 * pi / 48 for i in range(48)]
        profile = [
            (0.083, -0.013),
            (0.09, -0.01),
            (0.09, 0.01),
            (0.083, 0.013),
            (0.079, 0.011),
            (0.079, -0.011),
            (0.083, -0.013),
        ]
        vertices = [vertex(r, t, w) for r, w in profile for t in angles]
        mesh(
            "Fresh lime rind",
            vertices,
            [
                (
                    j * 48 + i,
                    j * 48 + (i + 1) % 48,
                    (j + 1) * 48 + (i + 1) % 48,
                    (j + 1) * 48 + i,
                )
                for j in range(len(profile) - 1)
                for i in range(48)
            ],
            rind,
            True,
        )
        for sign in (1, -1):
            for i in range(9):
                a = i * 2 * pi / 9 + 0.03
                vertices = [vertex(0.011, a + 0.3, sign * 0.012)]
                vertices.extend(
                    vertex(0.079, a + j * 0.104, sign * 0.012) for j in range(7)
                )
                mesh("Lime juice vesicles", vertices, [tuple(range(8))], pulp)

    lime_slice()
    for a in (0.4, 2.6, 4.9):
        leaf = ellipsoid(
            "Mint garnish",
            (gx + 0.205 + cos(a) * 0.033, gy + 0.10 + sin(a) * 0.033, tz + 0.468),
            (0.053, 0.020, 0.006),
            leaves[1],
        )
        leaf.rotation_euler = (0.24, 0.37, a)
    line(
        "Cocktail stirrer",
        [(gx + 0.025, gy + 0.088, tz + 0.315), (gx - 0.057, gy + 0.126, tz + 0.664)],
        0.008,
        brass,
    )
    ellipsoid(
        "Stirrer bead",
        (gx - 0.057, gy + 0.126, tz + 0.664),
        (0.022, 0.022, 0.022),
        brass,
    )

    # An open travel journal, set down with the pencil still between the pages.
    ox, oy, oz = 0.04, -1.70, tz + 0.021
    yaw = -0.28

    def book_point(x, y, z):
        return (
            ox + x * cos(yaw) - y * sin(yaw),
            oy + x * sin(yaw) + y * cos(yaw),
            oz + z,
        )

    cover = box(
        "Clothbound journal", book_point(0, 0, 0), (0.79, 0.54, 0.034), cyan, 0.019
    )
    cover.rotation_euler.z = yaw
    for side in (-1, 1):
        for page in range(4):
            vertices = [
                book_point(
                    side * x * 0.36 / 12,
                    y,
                    0.021 + page * 0.003 + 0.031 * sin(pi * x / 12),
                )
                for x in range(13)
                for y in (-0.25, 0.247)
            ]
            mesh(
                "Curved journal page",
                vertices,
                [(j * 2, j * 2 + 1, j * 2 + 3, j * 2 + 2) for j in range(12)],
                linen,
            )
    ink = material("Fountain pen ink", (0.035, 0.093, 0.119), 0.68)
    for side in (-1, 1):
        for row in range(8):
            y = 0.14 - row * 0.038
            x = -0.32 if side < 0 else 0.046
            for word in range(rng.randint(3, 5)):
                length = rng.uniform(0.027, 0.049)
                pts = []
                for k in range(9):
                    xx = x + length * k / 8
                    yy = y + sin(k * 1.67) * 0.0031 + rng.uniform(-0.001, 0.001)
                    pts.append(
                        book_point(xx, yy, 0.033 + 0.031 * sin(pi * abs(xx) / 0.36))
                    )
                line("Handwritten travel notes", pts, 0.0019, ink, 0)
                x += length + 0.011
    font = bpy.data.curves.new("Journal heading", "FONT")
    font.body = "BAIE DES PALMES"
    font.size = 0.042
    obj = bpy.data.objects.new("Journal heading", font)
    scene.collection.objects.link(obj)
    obj.location = book_point(-0.32, 0.186, 0.057)
    obj.rotation_euler = (0, 0.06, yaw)
    font.materials.append(ink)
    line(
        "Ribbon bookmark",
        [
            book_point(0, -0.10, 0.035),
            book_point(0.016, -0.25, 0.033),
            book_point(0.054, -0.30, -0.009),
            book_point(0.105, -0.306, -0.012),
        ],
        0.008,
        coral,
    )
    line(
        "Travel pencil",
        [book_point(-0.061, -0.17, 0.055), book_point(0.029, 0.18, 0.057)],
        0.011,
        timber,
    )
    line(
        "Pencil tip",
        [book_point(0.029, 0.18, 0.057), book_point(0.034, 0.193, 0.057)],
        0.006,
        brass,
    )

    nx, ny = -0.51, -2.11
    for i in range(4):
        obj = box(
            "Folded linen napkin",
            (nx + i * 0.008, ny + i * 0.009, tz + 0.015 + i * 0.012),
            (0.42, 0.25, 0.027),
            linen,
            0.021,
        )
        obj.rotation_euler.z = 0.12
    for i in range(2):
        y = ny - 0.075 + i * 0.019
        line(
            "Napkin embroidery",
            [(nx - 0.17, y - 0.02, tz + 0.066), (nx + 0.203, y + 0.022, tz + 0.066)],
            0.0038,
            cyan,
        )

    sx, sy = -0.60, -2.09
    for i in (-1, 1):
        center = Vector((sx + i * 0.091, sy, tz + 0.083))
        outline = [
            tuple(
                center
                + Vector(
                    (
                        0.073 * cos(k * pi / 20),
                        0.053 * sin(k * pi / 20),
                        0.013 * sin(k * pi / 20),
                    )
                )
            )
            for k in range(41)
        ]
        line("Sunglass frame", outline, 0.008, obsidian)
        mesh("Amber sunglass lens", outline[:-1], [tuple(range(40))], lens)
        line(
            "Folded sunglass arm",
            [
                (sx + i * 0.16, sy + 0.008, tz + 0.082),
                (sx + i * 0.08, sy + 0.10, tz + 0.068),
                (sx - i * 0.045, sy + 0.094, tz + 0.066),
            ],
            0.007,
            obsidian,
        )
    line(
        "Sunglass bridge",
        [
            (sx - 0.018, sy, tz + 0.086),
            (sx, sy + 0.018, tz + 0.094),
            (sx + 0.018, sy, tz + 0.086),
        ],
        0.006,
        brass,
    )

    bx, by = 0.14, -0.99
    lathe(
        "Small porcelain plate",
        (bx, by, tz),
        [
            (0, 0.008),
            (0.20, 0.009),
            (0.255, 0.022),
            (0.271, 0.039),
            (0.268, 0.045),
            (0.254, 0.042),
            (0.199, 0.023),
            (0, 0.023),
        ],
        ceramic,
        56,
    )
    lathe(
        "Blue plate rim",
        (bx, by, tz),
        [(0.247, 0.039), (0.251, 0.041), (0.254, 0.042)],
        cyan,
        56,
    )
    for i in range(2):
        piece = ellipsoid(
            "Sourdough roll",
            (bx - 0.084 + i * 0.13, by + 0.056, tz + 0.077 + i * 0.014),
            (0.126, 0.089, 0.060),
            crust,
        )
        piece.rotation_euler.z = 0.39 + i * 0.34
        for n in range(3):
            x = bx - 0.084 + i * 0.13 + (n - 1) * 0.034
            line(
                "Baker's score",
                [
                    (x - 0.015, by + 0.010, tz + 0.121 + i * 0.014),
                    (x, by + 0.059, tz + 0.134 + i * 0.014),
                    (x + 0.012, by + 0.107, tz + 0.12 + i * 0.014),
                ],
                0.0045,
                crumb,
            )
    for i in range(6):
        ellipsoid(
            "Red grapes",
            (
                bx - 0.113 + (i % 3) * 0.042,
                by - 0.106 + (i // 3) * 0.049,
                tz + 0.046 + (i % 2) * 0.007,
            ),
            (0.027, 0.024, 0.026),
            coral if i % 3 == 0 else obsidian,
        )

    # Far seating suggests a busy terrace just outside the frame.
    for x, y in ((1.86, 0.94), (4.45, 0.39), (5.15, 2.44)):
        lathe(
            "Bistro table",
            (x, y, 0),
            [
                (0, 0.025),
                (0.292, 0.025),
                (0.291, 0.08),
                (0.11, 0.11),
                (0.061, 0.63),
                (0.45, 0.665),
                (0.463, 0.72),
                (0, 0.72),
            ],
            timber,
            36,
        )
        for ax, ay in ((x + 0.61, y), (x - 0.51, y - 0.32)):
            box("Rattan chair seat", (ax, ay, 0.39), (0.40, 0.36, 0.064), timber, 0.035)
            box("Seat cushion", (ax, ay, 0.443), (0.367, 0.329, 0.066), cyan, 0.036)
            for dx, dy in (
                (-0.157, -0.144),
                (0.157, -0.144),
                (-0.157, 0.144),
                (0.157, 0.144),
            ):
                line(
                    "Chair leg",
                    [(ax + dx * 1.19, ay + dy * 1.12, 0), (ax + dx, ay + dy, 0.45)],
                    0.021,
                    timber,
                )
            for k in range(9):
                xx = ax - 0.182 + k * 0.0455
                line(
                    "Rattan chair back",
                    [
                        (xx, ay + 0.146, 0.43),
                        (xx, ay + 0.197, 0.66),
                        (xx, ay + 0.183, 0.87),
                    ],
                    0.016,
                    timber,
                )
            line(
                "Chair top rail",
                [
                    (ax - 0.201, ay + 0.18, 0.85),
                    (ax, ay + 0.18, 0.899),
                    (ax + 0.203, ay + 0.18, 0.85),
                ],
                0.033,
                timber,
            )

    for x, y in ((1.41, 2.14), (4.24, 1.33)):
        line("Folded parasol pole", [(x, y, 0), (x, y, 2.86)], 0.028, timber)
        lathe(
            "Parasol base",
            (x, y, 0),
            [(0, 0.01), (0.23, 0.01), (0.221, 0.068), (0.17, 0.092), (0, 0.092)],
            brass,
        )
        vertices = []
        for j, z in enumerate((1.61, 1.79, 2.13, 2.51, 2.80)):
            for i in range(32):
                a = i * pi / 16
                r = (0.13, 0.10, 0.14, 0.071, 0.021)[j] * (1 + 0.27 * cos(a * 8))
                vertices.append(
                    (x + r * cos(a), y + r * sin(a), z + 0.022 * sin(a * 8))
                )
        mesh(
            "Folded canvas parasol",
            vertices,
            [
                (
                    j * 32 + i,
                    j * 32 + (i + 1) % 32,
                    (j + 1) * 32 + (i + 1) % 32,
                    (j + 1) * 32 + i,
                )
                for j in range(4)
                for i in range(32)
            ],
            linen,
            True,
        )
        lathe(
            "Parasol tie",
            (x, y, 1.81),
            [(0.107, 0), (0.116, 0.004), (0.116, 0.032), (0.106, 0.036)],
            cyan,
        )

    sea = material("Turquoise tidal water", (0.011, 0.123, 0.169), 0.21)
    noise, coords = texture(
        sea, ((0.004, 0.076, 0.133), (0.008, 0.224, 0.275)), 2.8, 0.54, 0.22
    )
    tree = sea.node_tree
    waves = tree.nodes.new("ShaderNodeVectorMath")
    waves.operation = "MULTIPLY"
    waves.inputs[1].default_value = (1.0, 3.4, 1)
    offset = tree.nodes.new("ShaderNodeVectorMath")
    offset.operation = "ADD"
    tree.links.new(coords.outputs["Object"], waves.inputs[0])
    tree.links.new(waves.outputs["Vector"], offset.inputs[0])
    tree.links.new(offset.outputs["Vector"], noise.inputs["Vector"])
    box("Open sea", (0, 230, -1.97), (720, 720, 0.05), sea)

    water_shader = tree.nodes.get("Principled BSDF")
    water_shader.inputs["Specular IOR Level"].default_value = 0.21
    water_shader.inputs["Coat Weight"].default_value = 0.055

    sand = material("Warm coral sand", (0.60, 0.43, 0.234), 0.83)
    rock = material("Weathered island limestone", (0.27, 0.252, 0.16), 0.87)
    texture(rock, ((0.116, 0.101, 0.064), (0.48, 0.412, 0.29)), 1.85, 0.45, 0.3)
    canopy = material("Tropical island canopy", (0.134, 0.234, 0.041), 0.86)
    texture(canopy, ((0.020, 0.068, 0.021), (0.27, 0.39, 0.085)), 1.25, 0.35, 0.38)
    far_canopy = material("Distant blue-green island", (0.105, 0.185, 0.204), 0.89)
    shoal = material("Shallow turquoise water", (0.021, 0.36, 0.362), 0.23, 0.045)
    foam = material("Sea foam", (0.56, 0.80, 0.72), 0.48)

    def coast(label, x, y, width, depth, height, distant=False):
        count = 72
        radii = [i / 22 for i in range(23)] + [1.04, 1.12, 1.23]

        def surface(f, a):
            shape = (
                1 + 0.095 * cos(3 * a + 0.40) + 0.112 * sin(5 * a) + 0.03 * cos(11 * a)
            )
            px = x + f * shape * width * cos(a)
            py = y + f * shape * depth * sin(a)
            u = f * cos(a)
            v = f * sin(a)
            ridge = (
                1.3 * exp(-((u + 0.36) ** 2 * 13 + (v - 0.01) ** 2 * 8))
                + 0.88 * exp(-((u - 0.28) ** 2 * 19 + (v - 0.20) ** 2 * 16))
                + 0.60 * exp(-((u - 0.02) ** 2 * 44 + (v + 0.31) ** 2 * 28))
            )
            outcrop = 0.14 * cos(49 * u + v * 8) * sin(21 * v - u * 9)
            falloff = min(1, max(0, (1 - f) * 2.21)) ** 1.38
            z = -1.94 + height * falloff * (ridge + outcrop)
            if f > 1:
                z = -1.941 - (f - 1) * 0.052
            return px, py, z

        vertices = [surface(f, i * 2 * pi / count) for f in radii for i in range(count)]
        faces = [
            (
                j * count + i,
                (j + 1) * count + i,
                (j + 1) * count + (i + 1) % count,
                j * count + (i + 1) % count,
            )
            for j in range(len(radii) - 1)
            for i in range(count)
        ]
        island = mesh(label, vertices, faces, far_canopy if distant else canopy, True)
        for mat in (rock, sand, shoal):
            island.data.materials.append(mat)
        for poly in island.data.polygons:
            level = poly.index // count
            if level >= 22:
                poly.material_index = 3
            elif level >= 20:
                poly.material_index = 2
            elif not distant and level >= 7 and poly.normal.z < 0.55:
                poly.material_index = 1
        if distant:
            return
        for i in range(85):
            f = rng.uniform(0.19, 0.86)
            a = rng.uniform(0, 2 * pi)
            xx, yy, zz = surface(f, a)
            r = rng.uniform(0.17, 0.52)
            ellipsoid(
                "Island canopy cluster",
                (xx, yy, zz),
                (r * 1.37, r, r * 0.65),
                leaves[i % 4],
                7,
                10,
            )
        for j in range(3):
            a0 = (1.14 + j * 0.87) * pi
            points = [surface(1.005 + j * 0.012, a0 + k * 0.022) for k in range(32)]
            line(
                "Breakers along the sand",
                [(xx, yy, -1.937) for xx, yy, _ in points],
                0.032 - j * 0.005,
                foam,
            )

    coast("Near island and coral beach", -5.55, 23.0, 9.1, 5.9, 4.25)
    coast("Distant island cliffs", 12, 69, 20, 10, 6.3, True)
    coast("Horizon headland", -30, 98, 16, 8, 7.1, True)

    palms = []

    def frond_spine(t, direction, length, droop):
        height = length * (0.72 * sin(t * pi * 0.88) - droop * t)
        return direction * length * t + Vector((0, 0, height))

    def palm(x, y, z, h, bend, spin, scale):
        points = [
            Vector(
                (
                    x + bend * (k / 16) ** 1.72,
                    y + 0.12 * bend * (k / 16) ** 2,
                    z + h * k / 16,
                )
            )
            for k in range(17)
        ]
        vertices = []
        for k, point in enumerate(points):
            radius = h * (0.044 - 0.031 * k / 16) * (0.91 if k % 2 else 1)
            vertices.extend(
                tuple(
                    point
                    + Vector((radius * cos(i * pi / 8), radius * sin(i * pi / 8), 0))
                )
                for i in range(16)
            )
        mesh(
            "Curved palm trunk",
            vertices,
            [
                (
                    j * 16 + i,
                    j * 16 + (i + 1) % 16,
                    (j + 1) * 16 + (i + 1) % 16,
                    (j + 1) * 16 + i,
                )
                for j in range(16)
                for i in range(16)
            ],
            bark,
            True,
        )
        crown = bpy.data.objects.new("Palm crown in trade winds", None)
        scene.collection.objects.link(crown)
        crown.location = points[-1]
        palms.append((crown, spin))

        for j in range(10):
            a = spin + j * 2.39996
            out = Vector((cos(a), sin(a), 0))
            across = Vector((-sin(a), cos(a), 0))
            length = scale * (1 + j % 3 * 0.125)

            droop = 0.38 + j % 3 * 0.16
            stem = line(
                "Palm leaf rachis",
                [frond_spine(i / 13, out, length, droop) for i in range(14)],
                0.014 * scale,
                leaves[3],
                1,
            )
            stem.parent = crown
            vertices = []
            for k in range(16):
                t = 0.17 + k * 0.046
                base = frond_spine(t, out, length, droop)
                spread = length * 0.232 * (sin(pi * t) ** 0.72)
                for side in (-1, 1):
                    tip = (
                        base
                        + spread * (across * side + out * 0.38)
                        - Vector((0, 0, spread * 0.69))
                    )
                    mid = base.lerp(tip, 0.57)
                    width = length * 0.026 * (sin(pi * t) ** 0.52)
                    vertices.extend(
                        (
                            base,
                            mid - out * width,
                            mid + Vector((0, 0, 0.020 * scale)),
                            mid + out * width,
                            tip,
                        )
                    )
            faces = []
            for i in range(0, len(vertices), 5):
                faces.extend(
                    (
                        (i, i + 1, i + 2),
                        (i, i + 2, i + 3),
                        (i + 1, i + 4, i + 2),
                        (i + 2, i + 4, i + 3),
                    )
                )
            obj = mesh("Pleated palm leaflets", vertices, faces, leaves[j % 4], True)
            obj.parent = crown

    palm(-3.76, 0.95, -0.49, 3.70, 0.48, 0.9, 1.61)
    palm(-5.08, 3.20, -1.59, 5.21, 0.90, 2.0, 2.01)
    palm(4.36, 5.65, -1.69, 4.67, -0.75, 1.5, 1.70)
    for i in range(16):
        a = rng.uniform(pi, 2 * pi)
        x = -5.55 + 7.8 * cos(a)
        y = 23 + 4.65 * sin(a)
        h = rng.uniform(0.72, 1.63)
        palm(x, y, -1.02, h, rng.uniform(-0.32, 0.32), rng.random() * pi, h * 0.54)

    terracotta = material("Unglazed clay planters", (0.44, 0.143, 0.066), 0.69)
    for x, y, height in ((-2.35, 0.01, 0.51), (2.80, 1.17, 0.54), (2.96, -3.28, 0.83)):
        lathe(
            "Clay planter",
            (x, y, 0),
            [
                (0, 0.01),
                (0.22, 0.01),
                (0.23, 0.09),
                (0.28, height - 0.04),
                (0.305, height - 0.04),
                (0.305, height + 0.012),
                (0.274, height + 0.015),
                (0.266, height - 0.041),
                (0, height - 0.065),
            ],
            terracotta,
        )
        for i in range(20):
            a = rng.uniform(0, 2 * pi)
            r = rng.uniform(0.11, 0.39)
            z = height + rng.uniform(0.03, 0.33)
            line(
                "Flowering branch",
                [
                    (x, y, height - 0.06),
                    (x + 0.6 * r * cos(a), y + 0.6 * r * sin(a), z - 0.043),
                    (x + r * cos(a), y + r * sin(a), z),
                ],
                0.009,
                bark,
                1,
            )
            leaf = ellipsoid(
                "Planter leaf",
                (x + 0.68 * r * cos(a), y + 0.68 * r * sin(a), z - 0.045),
                (0.12, 0.045, 0.014),
                leaves[i % 4],
                6,
                10,
            )
            leaf.rotation_euler = (0.2, 0.27, a)
            for k in range(3):
                t = k * 2 * pi / 3 + a
                bract = ellipsoid(
                    "Bougainvillea bract",
                    (
                        x + r * cos(a) + 0.042 * cos(t),
                        y + r * sin(a) + 0.042 * sin(t),
                        z,
                    ),
                    (0.067, 0.030, 0.012),
                    coral if i % 3 else blush,
                    5,
                    9,
                )
                bract.rotation_euler = (0.3, 0.25, t)

    for i in range(115):
        y = rng.uniform(-4, 3.45)
        x = rng.uniform(2.46, 2.80)
        z = 4.24 - abs(sin(y * 2.18)) * rng.uniform(0.02, 0.67)
        stem_y = y - 0.075
        leaf = ellipsoid(
            "Arcade bougainvillea foliage",
            (x, stem_y, z),
            (0.137, 0.117, 0.052),
            leaves[i % 4],
            6,
            10,
        )
        leaf.rotation_euler = (rng.random(), rng.random(), rng.random())
        for k in range(3):
            a = rng.uniform(0, 2 * pi)
            bract = ellipsoid(
                "Trailing bougainvillea",
                (x - 0.07 + 0.123 * cos(a), y + 0.122 * sin(a), z - 0.08),
                (0.077, 0.044, 0.024),
                coral if i % 3 else blush,
                5,
                9,
            )
            bract.rotation_euler = (0.52, a, a)

    sailcloth = material("Sail canvas", (0.93, 0.88, 0.70), 0.79)
    boats = []
    for i, (x, y, scale) in enumerate(
        ((-1.4, 13.6, 1.28), (3.29, 18.0, 1.04), (-16, 25, 1.00))
    ):
        boat = bpy.data.objects.new("Sailing yacht", None)
        scene.collection.objects.link(boat)
        boat.location = (x, y, -1.95)
        boat.scale = (scale, scale, scale)
        boats.append((boat, x, y, i))
        ellipsoid(
            "Varnished hull", (0, 0, 0.032), (0.76, 0.21, 0.116), timber
        ).parent = boat
        line("Mast", [(0, 0, 0.04), (0, 0, 1.72)], 0.013, brass).parent = boat
        for side in (-1, 1):
            vertices = [
                (0, 0, 1.66 if side == 1 else 1.31),
                (side * 0.19, 0.11, 1.19),
                (side * 0.35, 0.16, 0.83),
                (side * 0.54, 0.15, 0.41),
                (side * 0.67, 0.05, 0.20),
                (0, 0, 0.24),
            ]
            sail = mesh(
                "Billowing sail",
                vertices,
                [(0, 1, 5), (1, 2, 5), (2, 3, 5), (3, 4, 5)],
                sailcloth,
                True,
            )
            sail.parent = boat
            modifier = sail.modifiers.new("Canvas", "SOLIDIFY")
            modifier.thickness = 0.009

    gull_mat = material("Sunlit gull feathers", (0.83, 0.81, 0.71), 0.77)
    gulls = []
    for i in range(4):
        gull = bpy.data.objects.new("Wheeling gull", None)
        scene.collection.objects.link(gull)
        wings = []
        for s in (-1, 1):
            wing = mesh(
                "Gull wing",
                [
                    (0, 0, 0),
                    (s * 0.245, 0.072, 0.04),
                    (s * 0.463, 0.011, 0.062),
                    (s * 0.274, -0.076, 0.015),
                    (s * 0.11, -0.075, 0),
                ],
                [(0, 1, 3, 4), (1, 2, 3)],
                gull_mat,
                True,
            )
            wing.parent = gull
            wings.append(wing)
        ellipsoid(
            "Gull body", (0, 0, 0), (0.065, 0.151, 0.051), gull_mat, 6, 10
        ).parent = gull
        gulls.append((gull, wings))

    world = bpy.data.worlds.new("Trade wind sky")
    world.use_nodes = True
    scene.world = world
    sky = world.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = 0.26
    sky.sun_rotation = -0.64
    sky.air_density = 1.23
    background = world.node_tree.nodes.get("Background")
    background.inputs["Strength"].default_value = 0.21
    world.node_tree.links.new(sky.outputs[0], background.inputs["Color"])
    # Preserve the physical sky for illumination and grade the visible horizon.
    tree = world.node_tree
    nodes = tree.nodes
    direction = nodes.new("ShaderNodeTexCoord")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(direction.outputs["Normal"], separate.inputs[0])
    elevation = nodes.new("ShaderNodeMath")
    elevation.operation = "ABSOLUTE"
    tree.links.new(separate.outputs["Z"], elevation.inputs[0])
    gradient = nodes.new("ShaderNodeValToRGB")
    gradient.color_ramp.elements[0].color = (1.00, 0.60, 0.32, 1)
    gradient.color_ramp.elements[1].position = 0.30
    gradient.color_ramp.elements[1].color = (0.145, 0.42, 0.65, 1)
    gradient.color_ramp.elements.new(0.09).color = (0.68, 0.71, 0.61, 1)
    gradient.color_ramp.elements.new(0.18).color = (0.31, 0.59, 0.72, 1)
    tree.links.new(elevation.outputs[0], gradient.inputs[0])
    cloud_stretch = nodes.new("ShaderNodeVectorMath")
    cloud_stretch.operation = "MULTIPLY"
    cloud_stretch.inputs[1].default_value = (7, 7, 22)
    cloud_noise = nodes.new("ShaderNodeTexNoise")
    cloud_noise.inputs["Scale"].default_value = 1.52
    cloud_noise.inputs["Detail"].default_value = 4.1
    cloud_noise.inputs["Roughness"].default_value = 0.68
    clouds = nodes.new("ShaderNodeMapRange")
    clouds.inputs["From Min"].default_value = 0.54
    clouds.inputs["From Max"].default_value = 0.72
    clouds.inputs["To Max"].default_value = 0.73
    sky_color = nodes.new("ShaderNodeMixRGB")
    sky_color.inputs[2].default_value = (1.25, 0.86, 0.61, 1)
    tree.links.new(direction.outputs["Normal"], cloud_stretch.inputs[0])
    tree.links.new(cloud_stretch.outputs[0], cloud_noise.inputs["Vector"])
    tree.links.new(cloud_noise.outputs["Fac"], clouds.inputs[0])
    tree.links.new(clouds.outputs[0], sky_color.inputs[0])
    tree.links.new(gradient.outputs[0], sky_color.inputs[1])
    visible_sky = nodes.new("ShaderNodeBackground")
    tree.links.new(sky_color.outputs[0], visible_sky.inputs[0])
    camera_ray = nodes.new("ShaderNodeLightPath")
    camera_world = nodes.new("ShaderNodeMixShader")
    tree.links.new(camera_ray.outputs["Is Camera Ray"], camera_world.inputs[0])
    tree.links.new(background.outputs[0], camera_world.inputs[1])
    tree.links.new(visible_sky.outputs[0], camera_world.inputs[2])
    tree.links.new(camera_world.outputs[0], nodes.get("World Output").inputs[0])

    sun_data = bpy.data.lights.new("Afternoon sun", "SUN")
    sun_data.energy = 3.2
    sun_data.angle = 0.071
    sun_data.color = (1, 0.75, 0.46)
    sun = bpy.data.objects.new("Afternoon sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = Vector((0.63, 0.80, -0.49)).to_track_quat("-Z", "Y").to_euler()

    key_data = bpy.data.lights.new("Coupe reflection", "AREA")
    key_data.energy = 56
    key_data.shape = "RECTANGLE"
    key_data.size = 0.85
    key_data.size_y = 0.32
    key_data.color = (1, 0.71, 0.44)
    key = bpy.data.objects.new("Coupe reflection", key_data)
    scene.collection.objects.link(key)
    key.location = (-1.5, -0.3, 2.4)
    key.rotation_euler = (
        (Vector((gx, gy, tz + 0.35)) - key.location).to_track_quat("-Z", "Y").to_euler()
    )

    camera_data = bpy.data.cameras.new("Terrace camera")
    camera_data.lens = 37
    camera_data.dof.use_dof = True
    camera_data.dof.aperture_fstop = 7.1
    camera_data.clip_end = 800
    camera = bpy.data.objects.new("Terrace camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    def sample(q):
        ease = q * q * (3 - 2 * q)
        camera.location = (-1.57 + 0.64 * ease, -4.59 + 0.24 * ease, 1.95 + 0.08 * ease)
        target = Vector((0.39 - 0.11 * ease, 1.95, 1.01 + 0.12 * ease))
        camera.rotation_euler = (
            (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        )
        camera_data.dof.focus_distance = 3.6 - 0.12 * ease
        offset.inputs[1].default_value = (q * 0.83, q * 0.19, q * 0.14)
        for i, (cube, position, angle) in enumerate(ice_cubes):
            cube.location = position + Vector(
                (
                    0.004 * sin(q * 3 + i),
                    0.003 * cos(q * 4 + i),
                    0.0025 * sin(q * 5 + i),
                )
            )
            cube.rotation_euler = (
                0.21 + i * 0.21,
                0.16 - i * 0.19 + 0.10 * sin(q * 4 + i),
                angle + 0.15 * q,
            )
        for crown, phase in palms:
            crown.rotation_euler = (
                0.034 * sin(phase + q * 5.1),
                0.041 * sin(phase * 1.3 + q * 4.3),
                0.026 * sin(phase + q * 3.2),
            )
        for boat, x, y, i in boats:
            boat.location = (x + 0.9 * q, y + 0.13 * q, -1.95 + 0.055 * sin(q * 7 + i))
            boat.rotation_euler = (
                0.08 * sin(q * 8 + i),
                0.055 * sin(q * 8 + i + 0.8),
                0.32 + i * 0.4,
            )
        for i, (gull, wings) in enumerate(gulls):
            gull.location = (
                -7.4 + i * 0.86 + q * 8.3,
                13.8 + i * 0.93 - q * 0.89,
                3.95 + i * 0.28 + 0.21 * sin(q * 6 + i),
            )
            gull.rotation_euler = (0.07 * sin(q * 6 + i), 0.21 * cos(q * 5 + i), -1.3)
            for side, wing in zip((-1, 1), wings):
                wing.rotation_euler.y = side * (0.20 + 0.47 * sin(q * 14 + i * 0.55))

    return sample
