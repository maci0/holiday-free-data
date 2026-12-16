"""Build and pose the close-up resort ending takes."""

from math import cos, exp, pi, sin
from random import Random

import bpy
from mathutils import Vector


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


class Set:
    def __init__(self, name):
        self.scene = bpy.context.scene
        self.rng = Random(4227)
        evening = name != "abbbonly"
        scene = self.scene
        scene.cycles.max_bounces = max(8, scene.cycles.max_bounces)
        scene.cycles.transmission_bounces = max(8, scene.cycles.transmission_bounces)
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        self.glass = self.mat("Clear glass", (0.96, 0.99, 1), 0.067, transmission=1)
        self.gold = self.mat("Brushed brass", (0.61, 0.31, 0.09), 0.24, metal=0.76)
        self.cream = self.mat("Porcelain ivory", (0.94, 0.86, 0.66), 0.23)
        self.green = self.mat("Celadon enamel", (0.03, 0.25, 0.20), 0.24)
        self.leaves = self.mat("Backlit leaf green", (0.14, 0.32, 0.039), 0.51)
        self.red = self.mat("Hibiscus coral", (0.72, 0.075, 0.025), 0.47)
        self.blue = self.mat("Marine blue", (0.02, 0.13, 0.21), 0.57)
        self.wood = self.mat("Oiled teak", (0.29, 0.125, 0.052), 0.55)
        self.texture(
            self.wood,
            ((0.085, 0.027, 0.009), (0.53, 0.28, 0.115)),
            13,
            0.35,
            (0.55, 14, 3),
        )
        world = bpy.data.worlds.new("Island sky")
        world.use_nodes = True
        scene.world = world
        tree = world.node_tree
        sky = tree.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        sky.sun_disc = False
        sky.sun_elevation = 0.16 if evening else 0.62
        sky.sun_rotation = 1.7
        ambient = tree.nodes.get("Background")
        ambient.inputs["Strength"].default_value = 0.16
        tree.links.new(sky.outputs[0], ambient.inputs["Color"])
        coords = tree.nodes.new("ShaderNodeTexCoord")
        axes = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(coords.outputs["Normal"], axes.inputs[0])
        altitude = tree.nodes.new("ShaderNodeMath")
        altitude.operation = "ABSOLUTE"
        tree.links.new(axes.outputs["Z"], altitude.inputs[0])
        grad = tree.nodes.new("ShaderNodeValToRGB")
        grad.color_ramp.elements[0].color = (
            (1.3, 0.53, 0.21, 1) if evening else (0.76, 0.84, 0.76, 1)
        )
        grad.color_ramp.elements[1].position = 0.37
        grad.color_ramp.elements[1].color = (
            (0.18, 0.34, 0.50, 1) if evening else (0.15, 0.49, 0.72, 1)
        )
        grad.color_ramp.elements.new(0.13).color = (
            (0.84, 0.57, 0.43, 1) if evening else (0.38, 0.67, 0.80, 1)
        )
        tree.links.new(altitude.outputs[0], grad.inputs[0])
        visible = tree.nodes.new("ShaderNodeBackground")
        tree.links.new(grad.outputs[0], visible.inputs[0])
        ray = tree.nodes.new("ShaderNodeLightPath")
        camera_world = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(ray.outputs["Is Camera Ray"], camera_world.inputs[0])
        tree.links.new(ambient.outputs[0], camera_world.inputs[1])
        tree.links.new(visible.outputs[0], camera_world.inputs[2])
        tree.links.new(
            camera_world.outputs[0], tree.nodes.get("World Output").inputs[0]
        )

        sun = bpy.data.lights.new("Island sun", "SUN")
        sun.energy = 3.4 if evening else 3.2
        sun.angle = 0.046 if evening else 0.06
        sun.color = (1, 0.65, 0.38) if evening else (1, 0.83, 0.61)
        source = bpy.data.objects.new("Island sun", sun)
        scene.collection.objects.link(source)
        source.rotation_euler = (
            Vector((0.52, -0.62, -0.31 if evening else -0.72))
            .to_track_quat("-Z", "Y")
            .to_euler()
        )
        fill = bpy.data.lights.new("Sunlit wall reflection", "AREA")
        fill.shape = "RECTANGLE"
        fill.size = 2
        fill.size_y = 1.3
        fill.energy = 112 if evening else 88
        fill.color = (1, 0.78, 0.66)
        source = bpy.data.objects.new("Sunlit wall reflection", fill)
        scene.collection.objects.link(source)
        source.location = (-1.6, -1.8, 2.2)
        source.rotation_euler = (-Vector(source.location)).to_track_quat("-Z", "Y").to_euler()

        data = bpy.data.cameras.new("Detail camera")
        data.lens = 44
        data.dof.use_dof = True
        data.dof.aperture_fstop = 5.6
        self.camera = bpy.data.objects.new("Detail camera", data)
        scene.collection.objects.link(self.camera)
        scene.camera = self.camera

    def frame(self, position, target, focus):
        self.camera.location = position
        self.camera.rotation_euler = (
            (Vector(target) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        )
        self.camera.data.dof.focus_distance = (
            Vector(focus) - self.camera.location
        ).length

    def mat(self, name, rgb, rough=0.42, metal=0, transmission=0, glow=0):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*rgb, 1)
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        for key, value in (
            ("Base Color", (*rgb, 1)),
            ("Roughness", rough),
            ("Metallic", metal),
            ("Transmission Weight", transmission),
            ("Emission Color", (*rgb, 1)),
            ("Emission Strength", glow),
        ):
            shader.inputs[key].default_value = value
        return mat

    def texture(self, mat, colors, scale, bump, stretch=(1, 1, 1)):
        tree = mat.node_tree
        coord = tree.nodes.new("ShaderNodeTexCoord")
        vector = tree.nodes.new("ShaderNodeVectorMath")
        vector.operation = "MULTIPLY"
        vector.inputs[1].default_value = stretch
        offset = tree.nodes.new("ShaderNodeVectorMath")
        offset.operation = "ADD"
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*colors[0], 1)
        ramp.color_ramp.elements[1].color = (*colors[1], 1)
        relief = tree.nodes.new("ShaderNodeBump")
        relief.inputs["Strength"].default_value = bump
        relief.inputs["Distance"].default_value = 0.063
        shader = tree.nodes.get("Principled BSDF")
        for a, b in (
            (coord.outputs["Object"], vector.inputs[0]),
            (vector.outputs[0], offset.inputs[0]),
            (offset.outputs[0], noise.inputs["Vector"]),
            (noise.outputs["Fac"], ramp.inputs[0]),
            (noise.outputs["Fac"], relief.inputs["Height"]),
            (ramp.outputs[0], shader.inputs["Base Color"]),
            (relief.outputs[0], shader.inputs["Normal"]),
        ):
            tree.links.new(a, b)
        return offset.inputs[1]

    def empty(self, name, location=(0, 0, 0)):
        obj = bpy.data.objects.new(name, None)
        self.scene.collection.objects.link(obj)
        obj.location = location
        return obj

    def mesh(self, name, verts, faces, mat, smooth=False, parent=None):
        data = bpy.data.meshes.new(name)
        data.from_pydata(verts, [], faces)
        data.update()
        for face in data.polygons:
            face.use_smooth = smooth
        obj = bpy.data.objects.new(name, data)
        self.scene.collection.objects.link(obj)
        data.materials.append(mat)
        obj.parent = parent
        return obj

    def box(self, name, location, scale, mat, bevel=0, parent=None):
        x, y, z = [v / 2 for v in scale]
        verts = [
            (-x, -y, -z),
            (x, -y, -z),
            (x, y, -z),
            (-x, y, -z),
            (-x, -y, z),
            (x, -y, z),
            (x, y, z),
            (-x, y, z),
        ]
        obj = self.mesh(
            name,
            verts,
            [
                (3, 2, 1, 0),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
                (4, 5, 6, 7),
            ],
            mat,
            parent=parent,
        )
        obj.location = location
        if bevel:
            rounded = obj.modifiers.new("Soft edges", "BEVEL")
            rounded.width = bevel
            rounded.segments = 3
            obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
        return obj

    def lathe(self, name, loc, profile, mat, parent=None, n=48):
        verts = [
            (r * cos(i * 2 * pi / n), r * sin(i * 2 * pi / n), z)
            for r, z in profile
            for i in range(n)
        ]
        faces = [
            (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
            for j in range(len(profile) - 1)
            for i in range(n)
        ]
        obj = self.mesh(name, verts, faces, mat, True, parent)
        obj.location = loc
        return obj

    def ball(self, name, pos, size, mat, parent=None, n=16):
        profile = [
            (max(0.0001, sin(i * pi / 10)), -cos(i * pi / 10)) for i in range(11)
        ]
        obj = self.lathe(name, pos, profile, mat, parent, n)
        obj.scale = size
        return obj

    def line(self, name, points, radius, mat, parent=None, caps=True):
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = radius
        curve.bevel_resolution = 2
        curve.use_fill_caps = caps
        s = curve.splines.new("POLY")
        s.points.add(len(points) - 1)
        for point, xyz in zip(s.points, points):
            point.co = (*xyz, 1)
        obj = bpy.data.objects.new(name, curve)
        self.scene.collection.objects.link(obj)
        curve.materials.append(mat)
        obj.parent = parent
        return obj

    def text(self, name, content, pos, size, mat, parent=None):
        data = bpy.data.curves.new(name, "FONT")
        data.body = content
        data.size = size
        obj = bpy.data.objects.new(name, data)
        self.scene.collection.objects.link(obj)
        data.materials.append(mat)
        obj.parent = parent
        obj.location = pos
        return obj

    def sea(self, sunset=False, village=False):
        water = self.mat("Harbor water", (0.019, 0.18, 0.22), 0.22)
        shader = water.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Specular IOR Level"].default_value = 0.24
        flow = self.texture(
            water, ((0.011, 0.09, 0.13), (0.032, 0.29, 0.31)), 1.3, 0.45, (0.7, 3.8, 1)
        )
        self.box("Open harbor", (0, 98, -1.30), (340, 240, 0.043), water)
        terrain = self.mat("Forested headland", (0.10, 0.155, 0.052), 0.85)
        haze = self.mat("Far coast", (0.17, 0.27, 0.28), 0.9)
        self.texture(terrain, ((0.043, 0.09, 0.036), (0.26, 0.31, 0.085)), 2, 0.45)
        for x, y, w, d, h in (
            (-9, 22, 11, 4, 3.75),
            (14, 41, 15, 5, 5.1),
            (-30, 78, 22, 10, 6.5),
        ):
            n = 46
            vertices = []
            for j in range(11):
                r = j / 10
                for i in range(n):
                    a = 2 * pi * i / n
                    u, v = r * cos(a), r * sin(a)
                    base = 1.19 * exp(-((u + 0.29) ** 2 * 8 + v * v * 5)) + 0.78 * exp(
                        -((u - 0.35) ** 2 * 14 + (v - 0.21) ** 2 * 7)
                    )
                    wave = 0.12 * sin(u * 27 + v * 10) * cos(v * 17 - u * 7)
                    vertices.append(
                        (
                            x + w * u,
                            y + d * v,
                            -1.31 + h * (base + wave) * min(1, (1 - r) * 2.7) ** 1.24,
                        )
                    )
            faces = [
                (
                    j * n + i,
                    (j + 1) * n + i,
                    (j + 1) * n + (i + 1) % n,
                    j * n + (i + 1) % n,
                )
                for j in range(10)
                for i in range(n)
            ]
            self.mesh(
                "Tropical headland", vertices, faces, terrain if y < 40 else haze, True
            )
        if village:
            plaster = self.mat("White harbor houses", (0.71, 0.52, 0.31), 0.71)
            tiles = self.mat("Clay roof tiles", (0.37, 0.12, 0.056), 0.71)
            for i in range(34):
                x = -10 + i * 0.26 + self.rng.uniform(-0.36, 0.36)
                y = self.rng.uniform(16.4, 18)
                z = -0.98 + 0.05 * (y - 16) + 0.29 * sin(i * 0.34) ** 2
                w = self.rng.uniform(0.17, 0.33)
                self.box("Harbor house", (x, y, z), (w, 0.24, w * 0.85), plaster, 0.013)
                vs = [
                    (x - w * 0.57, y + dy, z + h)
                    for dy, h in ((-0.144, w * 0.40), (0, w * 0.74), (0.144, w * 0.4))
                ]
                vs += [(2 * x - u, v, k) for u, v, k in vs]
                self.mesh(
                    "Tiled roof",
                    vs,
                    [(0, 3, 4, 1), (1, 4, 5, 2), (0, 1, 2), (5, 4, 3)],
                    tiles,
                )
        if sunset:
            glow = self.mat("Sun disc", (1, 0.49, 0.087), 0.45, glow=8)
            self.ball("Setting sun", (4.3, 38, 1.31), (0.28, 0.28, 0.28), glow, n=32)
            highlights = self.mat("Sun ripple", (1, 0.43, 0.075), 0.31, glow=0.77)
            random = self.rng
            glints = []
            for i in range(95):
                y = random.uniform(2.9, 37)
                x = (y + 2) * 0.115 + random.uniform(-0.53, 0.53)
                w = random.uniform(0.025, 0.15) * (1 + y * 0.045)
                obj = self.ball(
                    "Glancing sunlight",
                    (x, y, -1.276),
                    (w, 0.028, 0.006),
                    highlights,
                    n=8,
                )
                glints.append((obj, x, w, i))
        else:
            glints = []
        sail = self.mat("Cotton sails", (0.91, 0.83, 0.60), 0.65)
        boats = []
        for i, (x, y) in enumerate(((-5.2, 9.9), (2.2, 12.2), (7.4, 19.7))):
            boat = self.empty("Sailing boat", (x, y, -1.24))
            self.ball(
                "Sailing yacht hull",
                (0, 0, 0.035),
                (0.53, 0.16, 0.105),
                self.wood,
                boat,
            )
            self.line("Timber mast", [(0, 0, 0), (0, 0, 1.29)], 0.012, self.wood, boat)
            for s in (-1, 1):
                obj = self.mesh(
                    "Wind-filled sail",
                    [
                        (0, 0, 1.24 if s == 1 else 0.96),
                        (s * 0.25, -0.074, 0.74),
                        (s * 0.51, 0.022, 0.19),
                        (0, 0, 0.23),
                    ],
                    [(0, 1, 3), (1, 2, 3)],
                    sail,
                    True,
                    boat,
                )
                obj.modifiers.new("Sail canvas", "SOLIDIFY").thickness = 0.007
            boats.append((boat, x, y, i))

        def pose(q):
            flow.default_value = (0.45 * q, 0.17 * q, 0.022 * q)
            for obj, x, w, i in glints:
                obj.location.x = x + 0.061 * sin(i + q * 7)
                obj.scale.x = w * (0.72 + 0.28 * sin(i * 2.5 + q * 12))
            for boat, x, y, i in boats:
                boat.location = (x + 0.51 * q, y, -1.24 + 0.027 * sin(q * 5 + i))
                boat.rotation_euler = (
                    0.12 * sin(q * 4 + i),
                    0.051 * sin(q * 5 + i),
                    -0.21 + i * 0.35,
                )

        return pose

    def flower(self, pos, scale, color=None, parent=None):
        color = color or self.red
        flower = self.empty("Hibiscus", pos)
        flower.parent = parent
        flower.scale = (scale,) * 3
        for i in range(5):
            a = i * 2 * pi / 5
            verts = [(0., 0., 0.)]
            verts += [
                (cos(a) * r - sin(a) * w, sin(a) * r + cos(a) * w, z)
                for r, w, z in (
                    (0.09, -0.088, 0.024),
                    (0.17, -0.088, 0.062),
                    (0.206, -0.041, 0.093),
                    (0.213, 0.036, 0.094),
                    (0.17, 0.095, 0.062),
                    (0.085, 0.088, 0.031),
                    (0.123, 0, 0.046),
                )
            ]
            self.mesh(
                "Curled hibiscus petal",
                verts,
                [
                    (0, 1, 7),
                    (1, 2, 7),
                    (2, 3, 7),
                    (3, 4, 7),
                    (4, 5, 7),
                    (5, 6, 7),
                    (6, 0, 7),
                ],
                color,
                True,
                flower,
            )
        self.line(
            "Hibiscus stamen",
            [(0, 0, 0), (0.012, 0, 0.062), (0.031, 0, 0.123)],
            0.007,
            self.gold,
            flower,
        )
        for i in range(5):
            a = i * 2 * pi / 5
            self.ball(
                "Pollen tip",
                (0.031 + 0.013 * cos(a), 0.013 * sin(a), 0.128),
                (0.008, 0.008, 0.008),
                self.gold,
                flower,
            )
        return flower


def breakfast(s):
    s.scene.cycles.volume_step_rate = 3
    s.scene.cycles.volume_max_steps = 44
    water = s.sea(village=True)
    linen = s.mat("White and saffron woven cotton", (0.83, 0.73, 0.54), 0.85)
    tree = linen.node_tree
    coord = tree.nodes.new("ShaderNodeTexCoord")
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (5.5, 5.5, 1)
    check = tree.nodes.new("ShaderNodeTexChecker")
    check.inputs["Scale"].default_value = 1
    check.inputs["Color1"].default_value = (0.80, 0.72, 0.56, 1)
    check.inputs["Color2"].default_value = (0.63, 0.254, 0.083, 1)
    tree.links.new(coord.outputs["Object"], scale.inputs[0])
    tree.links.new(scale.outputs[0], check.inputs[0])
    tree.links.new(
        check.outputs["Color"], tree.nodes.get("Principled BSDF").inputs["Base Color"]
    )
    s.box(
        "Linen covered breakfast table", (0, 0, -0.10), (2.9, 1.62, 0.20), linen, 0.05
    )
    for x, z, h in ((-1.15, 0.52, 1.62), (1.32, 0.52, 1.62)):
        s.box(
            "Sun-warmed café railing post", (x, 2.0, z), (0.16, 0.17, h), s.wood, 0.017
        )
    s.box("Pier café handrail", (0, 2.0, 0.39), (4.4, 0.095, 0.085), s.wood, 0.013)
    s.box("Pier café handrail", (0, 2.0, -0.03), (4.4, 0.055, 0.055), s.wood, 0.009)
    for i in range(13):
        s.box(
            "Handrail spindle",
            (-1.61 + i * 0.27, 2.0, 0.18),
            (0.036, 0.04, 0.39),
            s.wood,
            0.009,
        )

    cx, cy = -0.04, -0.16
    s.lathe(
        "Espresso saucer",
        (cx, cy, 0),
        [
            (0, 0.005),
            (0.184, 0.005),
            (0.209, 0.025),
            (0.207, 0.034),
            (0.184, 0.031),
            (0.111, 0.017),
            (0, 0.017),
        ],
        s.cream,
    )
    s.lathe(
        "Cobalt saucer rim",
        (cx, cy, 0),
        [(0.183, 0.030), (0.197, 0.033), (0.201, 0.032)],
        s.blue,
    )
    s.lathe(
        "Porcelain coffee cup",
        (cx, cy, 0.02),
        [
            (0, 0.004),
            (0.088, 0.004),
            (0.101, 0.019),
            (0.123, 0.077),
            (0.14, 0.145),
            (0.139, 0.163),
            (0.13, 0.165),
            (0.127, 0.148),
            (0.111, 0.079),
            (0.083, 0.032),
            (0, 0.03),
        ],
        s.cream,
    )
    s.lathe(
        "Gold cup lip",
        (cx, cy, 0.02),
        [(0.139, 0.153), (0.141, 0.158), (0.138, 0.164), (0.132, 0.165)],
        s.gold,
    )
    s.line(
        "Café cup handle",
        [
            (
                cx - 0.106 - 0.093 * sin(i * pi / 18),
                cy,
                0.107 + 0.047 * cos(i * pi / 18),
            )
            for i in range(19)
        ],
        0.017,
        s.cream,
    )
    coffee = s.mat("Coffee and crema", (0.19, 0.057, 0.015), 0.19)
    s.texture(coffee, ((0.055, 0.012, 0.002), (0.47, 0.198, 0.037)), 16, 0.16)
    surface = s.lathe(
        "Coffee surface", (cx, cy, 0.122), [(0, 0), (0.118, 0), (0.125, 0.004)], coffee
    )
    crema = s.mat("Crema ring", (0.64, 0.265, 0.052), 0.3)
    ripples = [
        s.lathe(
            "Crema ripples",
            (cx, cy, 0.128),
            [(0.042, 0.002), (0.049, 0.003), (0.056, 0.001)],
            crema,
        )
        for _ in range(4)
    ]

    pot = s.empty("Tilting coffee pot")
    s.lathe(
        "Fluted celadon coffee pot",
        (0, 0, 0),
        [
            (0, 0),
            (0.131, 0),
            (0.155, 0.019),
            (0.192, 0.05),
            (0.198, 0.139),
            (0.187, 0.254),
            (0.159, 0.329),
            (0.115, 0.365),
            (0, 0.368),
        ],
        s.green,
        pot,
    )
    for j in range(24):
        a = j * 2 * pi / 24
        s.line(
            "Enamel pot rib",
            [
                (r * cos(a), r * sin(a), z)
                for r, z in ((0.159, 0.04), (0.194, 0.11), (0.19, 0.24), (0.158, 0.329))
            ],
            0.004,
            s.green,
            pot,
        )
    s.lathe(
        "Gilt lid band",
        (0, 0, 0.356),
        [(0.11, 0), (0.133, 0.007), (0.13, 0.017), (0.11, 0.021)],
        s.gold,
        pot,
    )
    s.lathe(
        "Coffee pot lid",
        (0, 0, 0.373),
        [(0, 0), (0.132, 0), (0.129, 0.014), (0.09, 0.032), (0.057, 0.041), (0, 0.042)],
        s.green,
        pot,
    )
    s.ball("Brass lid finial", (0, 0, 0.434), (0.029, 0.029, 0.026), s.gold, pot)
    s.line(
        "Pot handle",
        [
            (0.15 + 0.131 * sin(i * pi / 27), 0, 0.187 + 0.138 * cos(i * pi / 27))
            for i in range(28)
        ],
        0.025,
        s.wood,
        pot,
    )
    spout = [
        (-0.151, 0, 0.098),
        (-0.216, 0, 0.129),
        (-0.276, 0, 0.201),
        (-0.306, 0, 0.288),
        (-0.346, 0, 0.325),
    ]
    tapered = s.line("Tapered pouring spout", spout, 0.051, s.green, pot, False)
    for point, radius in zip(
        tapered.data.splines[0].points, (1.15, 1, 0.82, 0.62, 0.39)
    ):
        point.radius = radius
    stream = s.line("Continuous coffee pour", [(0, 0, 0)] * 19, 0.011, coffee)
    drops = [
        s.ball(
            "Falling coffee droplet", (0, 0, -3), (0.011, 0.011, 0.021), coffee, n=10
        )
        for _ in range(8)
    ]

    steam = s.mat("Coffee vapor", (0.9, 0.9, 0.9))
    tree = steam.node_tree
    volume = tree.nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (0.86, 0.91, 0.98, 1)
    volume.inputs["Density"].default_value = 0
    volume.inputs["Anisotropy"].default_value = 0.42
    coord = tree.nodes.new("ShaderNodeTexCoord")
    dist = tree.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0.5)
    tree.links.new(coord.outputs["Generated"], dist.inputs[0])
    density = tree.nodes.new("ShaderNodeMapRange")
    density.inputs["From Min"].default_value = 0.015
    density.inputs["From Max"].default_value = 0.48
    density.inputs["To Min"].default_value = 2.8
    density.inputs["To Max"].default_value = 0
    tree.links.new(dist.outputs["Value"], density.inputs[0])
    tree.links.new(density.outputs[0], volume.inputs["Density"])
    output = tree.nodes.get("Material Output")
    tree.links.remove(output.inputs["Surface"].links[0])
    tree.links.new(volume.outputs[0], output.inputs["Volume"])
    vapor = [
        s.ball("Rising coffee vapor", (0, 0, -3), (0.045, 0.036, 0.106), steam, n=12)
        for _ in range(9)
    ]

    dishx, dishy = -0.51, 0.18
    s.lathe(
        "Breakfast pastry plate",
        (dishx, dishy, 0),
        [
            (0, 0.006),
            (0.235, 0.006),
            (0.264, 0.028),
            (0.26, 0.042),
            (0.24, 0.04),
            (0.188, 0.017),
            (0, 0.015),
        ],
        s.cream,
    )
    crust = s.mat("Butter pastry glaze", (0.58, 0.23, 0.036), 0.33)
    s.texture(crust, ((0.22, 0.053, 0.006), (0.84, 0.36, 0.053)), 28, 0.43)
    flour = s.mat("Golden laminated pastry seam", (0.64, 0.257, 0.041), 0.52)
    for x, y, a in (
        (dishx - 0.064, dishy + 0.040, 0.28),
        (dishx + 0.065, dishy - 0.078, -0.34),
    ):
        bread = s.empty("Hand-rolled croissant", (x, y, 0.022))
        bread.rotation_euler.z = a

        def pastry_section(t, b):
            r = 0.073 * max(0.044, cos(t * pi / 2)) ** 0.61 * (1 + 0.081 * cos(t * 31))
            cross = r * cos(b)
            return (
                0.173 * sin(t) + cross * sin(t),
                0.129 * (cos(t) - 1) + cross * cos(t),
                0.009 + r * (0.79 + 0.76 * sin(b)),
            )

        rows, sides = 56, 24
        vertices = [
            pastry_section(-1 + 2 * j / rows, i * 2 * pi / sides)
            for j in range(rows + 1)
            for i in range(sides)
        ]
        faces = [
            (
                j * sides + i,
                j * sides + (i + 1) % sides,
                (j + 1) * sides + (i + 1) % sides,
                (j + 1) * sides + i,
            )
            for j in range(rows)
            for i in range(sides)
        ]
        s.mesh("Laminated croissant dough", vertices, faces, crust, True, bread)
        for j in (-5, -4, -3, -2, 2, 3, 4, 5):
            t = j * 0.136
            s.line(
                "Baked layer edge",
                [
                    pastry_section(t + 0.023 * sin(i * pi / 13), i * pi / 17)
                    for i in range(18)
                ],
                0.0017,
                flour,
                bread,
            )
    jam = s.mat("Strawberry preserve", (0.37, 0.024, 0.019), 0.21)
    s.lathe(
        "Ramekin of jam",
        (-0.47, -0.321, 0),
        [
            (0, 0.007),
            (0.066, 0.008),
            (0.077, 0.023),
            (0.086, 0.064),
            (0.08, 0.071),
            (0.074, 0.062),
            (0, 0.059),
        ],
        s.cream,
    )
    s.lathe("Jam", (-0.47, -0.321, 0.064), [(0, 0.004), (0.067, 0)], jam)
    s.line(
        "Small breakfast spoon",
        [(-0.35, -0.40, 0.024), (-0.23, -0.417, 0.027), (-0.19, -0.422, 0.033)],
        0.007,
        s.gold,
    )
    s.ball("Spoon bowl", (-0.367, -0.402, 0.024), (0.041, 0.021, 0.009), s.gold)

    vx, vy = 0.63, 0.35
    s.lathe(
        "Small blue flower vase",
        (vx, vy, 0),
        [
            (0, 0),
            (0.093, 0),
            (0.113, 0.031),
            (0.125, 0.095),
            (0.092, 0.17),
            (0.05, 0.213),
            (0.053, 0.246),
            (0.045, 0.252),
            (0.038, 0.236),
            (0, 0.209),
        ],
        s.blue,
    )
    for i in range(4):
        a = i * 2.4
        pos = (vx + 0.096 * cos(a), vy + 0.096 * sin(a), 0.319 + i * 0.026)
        s.line("Hibiscus stem", [(vx, vy, 0.23), pos], 0.006, s.leaves)
        flower = s.flower(pos, 0.42)
        flower.rotation_euler = (0.58, 0.49, a)
        leaf = s.ball(
            "Hibiscus leaf",
            (vx + 0.065 * cos(a), vy + 0.065 * sin(a), 0.29 + i * 0.018),
            (0.074, 0.026, 0.007),
            s.leaves,
        )
        leaf.rotation_euler = (0.3, -0.35, a)

    def pose(q):
        water(q)
        t = 2.1 + 4.4 * q
        tip = ease((t - 2.65) / 1.3) * (1 - ease((t - 5.85) / 0.56))
        ang = -0.61 * tip
        pot.location = (0.51 + 0.145 * (1 - tip), 0.02, 0.46 - 0.43 * (1 - tip))
        pot.rotation_euler.y = ang
        nozzle = pot.location + Vector(
            (
                cos(ang) * spout[-1][0] + sin(ang) * spout[-1][2],
                0,
                -sin(ang) * spout[-1][0] + cos(ang) * spout[-1][2],
            )
        )
        poured = ease((t - 3.91) / 2.08)
        surface.location.z = 0.107 + 0.034 * poured
        wet = ease((t - 3.94) / 0.18) * (1 - ease((t - 5.80) / 0.20))
        stream.hide_render = wet < 0.06
        stream.data.bevel_depth = 0.010 * max(0.12, wet)
        for k, point in enumerate(stream.data.splines[0].points):
            frac = k / 18
            v = nozzle.lerp(Vector((cx, cy, surface.location.z)), frac)
            v.x += 0.028 * sin(frac * pi) * sin(t * 9 + frac * 3)
            v.z += 0.08 * sin(pi * frac)
            point.co = (*v, 1)
            point.radius = 1 - 0.44 * frac + 0.14 * sin(t * 20 + frac * 16)
        for i, drop in enumerate(drops):
            phase = (t * 3.3 + i * 0.136) % 1
            drop.hide_render = not (3.77 < t < 6.16) or (wet > 0.95 and i % 3 != 0)
            drop.location = nozzle.lerp(Vector((cx, cy, surface.location.z)), phase)
            drop.location.x += 0.023 * sin(i * 3) * sin(phase * pi)
        for i, ring in enumerate(ripples):
            phase = (t * 2.8 + i * 0.25) % 1
            ring.location.z = surface.location.z + 0.004
            ring.scale = (0.18 + 1.9 * phase, 0.18 + 1.9 * phase, 0.29)
            ring.hide_render = wet < 0.24
        for i, puff in enumerate(vapor):
            frac = (q * 2.1 + i / 9) % 1
            puff.location = (
                cx + 0.087 * frac * sin(frac * 6.7 + q * 9),
                cy + 0.042 * sin(frac * 4.7),
                surface.location.z + 0.025 + frac * 0.375,
            )
            puff.rotation_euler = (0.28, 0.48 * sin(frac * 6 - q * 5), frac * 2)
            puff.scale = (
                0.018 + 0.052 * frac,
                0.016 + 0.042 * frac,
                0.037 + 0.033 * frac,
            )
        s.frame(
            (-0.27 + 0.29 * ease(q), -1.87 + 0.12 * ease(q), 0.98 - 0.13 * ease(q)),
            (0.05, 0.02, 0.23 + 0.125 * tip),
            (cx, cy, 0.21),
        )

    return pose


def champagne(s):
    water = s.sea(sunset=True)
    stone = s.mat("Polished green marble", (0.022, 0.105, 0.09), 0.24)
    s.texture(stone, ((0.008, 0.036, 0.029), (0.14, 0.25, 0.18)), 6, 0.13, (1, 3, 1))
    silver = s.mat("Hammered silver", (0.69, 0.75, 0.77), 0.235, 0.86)
    s.texture(silver, ((0.42, 0.46, 0.49), (0.78, 0.83, 0.81)), 48, 0.24)
    wine = s.mat("Sparkling golden wine", (0.99, 0.76, 0.351), 0.135, transmission=0.69)
    beads = s.mat(
        "Bubbles catching the sun", (1, 0.72, 0.24), 0.14, metal=0.25, glow=0.13
    )
    s.lathe(
        "Marble bistro table",
        (0, 0, 0),
        [
            (0, -0.086),
            (1.01, -0.086),
            (1.03, -0.061),
            (1.026, -0.013),
            (1.004, 0),
            (0, 0),
        ],
        stone,
        n=96,
    )
    s.lathe(
        "Table's brass edge",
        (0, 0, 0),
        [(1.025, -0.051), (1.033, -0.049), (1.033, -0.039), (1.025, -0.035)],
        s.gold,
        n=96,
    )
    for z, h in ((0.24, 0.10), (-0.09, 0.12)):
        s.box("Resort balustrade", (0, 2.72, z), (4.6, 0.18, h), s.cream, 0.018)
    for i in range(16):
        x = -2.1 + i * 0.27
        s.lathe(
            "Turned balustrade spindles",
            (x, 2.72, 0),
            [
                (0.05, -0.10),
                (0.055, -0.019),
                (0.034, 0.05),
                (0.060, 0.102),
                (0.045, 0.165),
                (0.06, 0.22),
            ],
            s.cream,
            n=20,
        )
    bx, by = 0.49, 0.29
    s.lathe(
        "Hammered champagne bucket",
        (bx, by, 0),
        [
            (0, 0.012),
            (0.152, 0.012),
            (0.173, 0.031),
            (0.186, 0.182),
            (0.224, 0.334),
            (0.231, 0.352),
            (0.218, 0.365),
            (0.202, 0.35),
            (0.191, 0.286),
            (0.151, 0.071),
            (0, 0.071),
        ],
        silver,
    )
    for z, r in ((0.022, 0.164), (0.081, 0.176), (0.343, 0.227), (0.361, 0.222)):
        s.lathe(
            "Gilt bucket trim",
            (bx, by, z),
            [(r - 0.009, 0), (r + 0.007, 0.005), (r + 0.004, 0.012)],
            s.gold,
        )
    for sign in (-1, 1):
        s.line(
            "Bucket handle loop",
            [
                (
                    bx + sign * (0.207 + 0.035 * sin(i * pi / 18)),
                    by,
                    0.297 + 0.048 * cos(i * pi / 18),
                )
                for i in range(19)
            ],
            0.013,
            s.gold,
        )
    ice = s.mat("Champagne ice", (0.67, 0.87, 0.96), 0.17, transmission=0.48)
    for i in range(14):
        a = i * 2.4
        r = 0.164 if i % 2 else 0.125
        cube = s.box(
            "Hand-cracked ice",
            (bx + r * cos(a), by + r * sin(a), 0.272 + 0.04 * sin(i * 3.47)),
            (0.082, 0.076, 0.077),
            ice,
            0.018,
        )
        cube.rotation_euler = (i * 0.72, i * 0.41, i * 0.17)
    bottle = s.empty("Chilled champagne bottle", (bx - 0.025, by, 0.12))
    bottle.rotation_euler = (0.18, 0.23, -0.22)
    glass = s.mat(
        "Dark olive bottle glass", (0.074, 0.123, 0.026), 0.185, transmission=0.18
    )
    s.lathe(
        "Bottle",
        (0, 0, 0),
        [
            (0, 0),
            (0.087, 0),
            (0.093, 0.022),
            (0.092, 0.283),
            (0.08, 0.329),
            (0.043, 0.384),
            (0.025, 0.447),
            (0.026, 0.557),
            (0, 0.563),
        ],
        glass,
        bottle,
    )
    s.lathe(
        "Gold foil neck",
        (0, 0, 0.43),
        [
            (0.027, 0),
            (0.031, 0.013),
            (0.028, 0.093),
            (0.034, 0.112),
            (0.033, 0.129),
            (0, 0.13),
        ],
        s.gold,
        bottle,
    )
    s.lathe(
        "Ivory bottle label",
        (0, 0, 0.187),
        [(0.094, 0), (0.094, 0.105)],
        s.cream,
        bottle,
    )
    label = s.text(
        "Bottle label", "CUVÉE", (-0.070, -0.094, 0.229), 0.042, s.blue, bottle
    )
    label.rotation_euler.x = pi / 2

    branches = []
    fruit_colors = [
        s.mat("Green grape skin", (0.38, 0.47, 0.092), 0.29),
        s.mat("Black grape skin", (0.14, 0.031, 0.068), 0.33),
    ]
    s.lathe(
        "Footed fruit compote",
        (-0.55, 0.19, 0),
        [
            (0, 0.01),
            (0.115, 0.01),
            (0.12, 0.022),
            (0.037, 0.052),
            (0.04, 0.124),
            (0.121, 0.154),
            (0.184, 0.207),
            (0.182, 0.222),
            (0.172, 0.221),
            (0.113, 0.177),
            (0, 0.162),
        ],
        s.gold,
    )
    for i in range(25):
        a = i * 2.4
        r = s.rng.uniform(0.034, 0.16)
        s.ball(
            "Grapes",
            (
                -0.55 + r * cos(a),
                0.19 + r * sin(a),
                0.216 + 0.064 * (1 - r / 0.17) + s.rng.random() * 0.036,
            ),
            (0.031, 0.029, 0.035),
            fruit_colors[(i // 4) % 2],
        )
    mango = s.mat("Mango skin", (0.75, 0.29, 0.033), 0.37)
    s.texture(mango, ((0.52, 0.085, 0.025), (0.93, 0.56, 0.042)), 8, 0.16)
    for x, y, z in ((-0.67, 0.22, 0.27), (-0.43, 0.24, 0.253)):
        obj = s.ball("Ripe mango", (x, y, z), (0.089, 0.057, 0.063), mango)
        obj.rotation_euler = (0, 0.43, x * 4)
    blossom = s.flower((-0.44, -0.204, 0.023), 0.68)
    blossom.rotation_euler = (0.21, 0.09, 0.22)

    for side in (-1, 1):
        root = s.empty("Raised champagne flute")
        s.lathe(
            "Crystal flute",
            (0, 0, 0),
            [
                (0, 0.002),
                (0.09, 0.002),
                (0.095, 0.01),
                (0.088, 0.018),
                (0.021, 0.026),
                (0.013, 0.06),
                (0.013, 0.241),
                (0.021, 0.27),
                (0.048, 0.288),
                (0.065, 0.332),
                (0.076, 0.43),
                (0.071, 0.514),
                (0.067, 0.533),
                (0.064, 0.533),
                (0.064, 0.508),
                (0.070, 0.429),
                (0.061, 0.336),
                (0.042, 0.295),
                (0, 0.283),
            ],
            s.glass,
            root,
            64,
        )
        s.lathe(
            "Champagne in the flute",
            (0, 0, 0),
            [
                (0, 0.288),
                (0.041, 0.295),
                (0.058, 0.337),
                (0.067, 0.428),
                (0.066, 0.452),
                (0.056, 0.448),
                (0, 0.448),
            ],
            wine,
            root,
            64,
        )
        for z in (0.369, 0.383):
            r = 0.067 + (z - 0.369) * 0.099
            s.lathe(
                "Cut crystal ring",
                (0, 0, z),
                [(r, 0), (r + 0.003, 0.003), (r + 0.003, 0.007), (r, 0.01)],
                s.glass,
                root,
                64,
            )
        for i in range(13):
            a = i * 2 * pi / 13
            s.line(
                "Cut crystal fluting",
                [
                    (r * cos(a), r * sin(a), z)
                    for r, z in (
                        (0.051, 0.307),
                        (0.065, 0.344),
                        (0.072, 0.392),
                        (0.075, 0.423),
                    )
                ],
                0.0023,
                s.glass,
                root,
            )
        bubbles = [
            s.ball("Effervescence", (0, 0, 0), (0.0034, 0.0034, 0.0034), beads, root, 8)
            for _ in range(20)
        ]
        branches.append((root, side, bubbles))

    def pose(q):
        water(q)
        t = 7.6 + 4.2 * q
        sip = ease((t - 7.78) / 0.54) * (1 - ease((t - 8.85) / 0.68))
        touch = ease((t - 9.82) / 1.31)
        contact = max(0, t - 11.13)
        touch *= (
            1
            - 0.20 * ease(contact / 0.64)
            - 0.049 * sin(contact * 33) * exp(-contact * 7)
        )
        for root, side, bubbles in branches:
            root.location = (
                side * (0.245 - 0.113 * touch) + (0.075 * sip if side > 0 else 0),
                -0.23 + side * 0.012,
                0.04 + 0.184 * touch + (0.118 * sip if side > 0 else 0),
            )
            root.rotation_euler = (
                side * 0.021,
                -side * (0.018 + 0.10 * touch) + (0.12 * sip if side > 0 else 0),
                side * 0.043,
            )
            for i, bubble in enumerate(bubbles):
                a = i * 2.39
                phase = (t * (0.65 + (i % 4) * 0.19) + i * 0.139) % 1
                r = 0.010 + (i % 6) * 0.007
                bubble.location = (
                    r * cos(a + 0.39 * phase),
                    r * sin(a + 0.39 * phase),
                    0.315 + 0.131 * phase,
                )
        s.frame(
            (-0.30 + 0.43 * ease(q), -1.93 + 0.10 * ease(q), 0.88 + 0.045 * ease(q)),
            (0.005, 0.025, 0.34 + 0.084 * touch),
            (0.0, -0.213, 0.405 + 0.14 * touch),
        )

    return pose


def retirement(s):
    water = s.sea(sunset=True, village=True)
    for i in range(12):
        s.box(
            "Weathered pier bench slats",
            (0, -0.85 + i * 0.147, -0.061),
            (2.84, 0.142, 0.12),
            s.wood,
            0.008,
        )
    rope = s.mat("Salt-weathered hemp", (0.38, 0.26, 0.152), 0.77)
    for x in (-0.85, 1.18):
        s.box("Pier mooring post", (x, 0.91, -0.38), (0.145, 0.16, 1.26), s.wood, 0.02)
        for j in range(4):
            s.line(
                "Mooring rope wrap",
                [
                    (
                        x + 0.113 * cos(a * pi / 22),
                        0.91 + 0.117 * sin(a * pi / 22),
                        0.045 + j * 0.023 + a * 0.0003,
                    )
                    for a in range(45)
                ],
                0.013,
                rope,
            )
    slack = [
        (
            -0.85 + 2.03 * k / 40,
            0.91 - 0.11 * sin(pi * k / 40),
            0.12 - 0.28 * sin(pi * k / 40),
        )
        for k in range(41)
    ]
    s.line("Sagging mooring line", slack, 0.021, rope)
    straw = s.mat("Woven raffia", (0.63, 0.415, 0.17), 0.74)
    s.texture(straw, ((0.32, 0.17, 0.059), (0.84, 0.60, 0.272)), 46, 0.32, (4, 4, 9))
    straw_light = s.mat("Sunlit straw fibres", (0.68, 0.448, 0.192), 0.73)
    hat = s.empty("Straw sunhat", (0.51, 0.31, 0.016))
    hat.rotation_euler = (0.07, 0.15, 0.22)
    profile = [
        (0.003, 0.184),
        (0.092, 0.184),
        (0.128, 0.175),
        (0.147, 0.151),
        (0.149, 0.09),
        (0.157, 0.039),
        (0.183, 0.026),
        (0.257, 0.020),
        (0.316, 0.027),
        (0.343, 0.041),
        (0.347, 0.052),
        (0.333, 0.051),
        (0.31, 0.041),
        (0.253, 0.034),
        (0.183, 0.039),
        (0.166, 0.053),
        (0.162, 0.114),
        (0.149, 0.162),
        (0.12, 0.185),
        (0.075, 0.194),
        (0, 0.194),
    ]
    s.lathe("Woven straw sunhat", (0, 0, 0), profile, straw, hat, 72)
    for j in range(25):
        r = 0.174 + j * 0.0066
        z = 0.037 - 0.007 * cos(j * 0.18) + 0.008 * (j / 25) ** 4
        s.line(
            "Coiled straw on brim",
            [
                (
                    r * cos(a * pi / 35),
                    r * sin(a * pi / 35),
                    z + 0.0014 * cos(a * pi * 0.32),
                )
                for a in range(71)
            ],
            0.0014,
            straw_light,
            hat,
        )
    s.lathe(
        "Navy grosgrain hatband",
        (0, 0, 0),
        [(0.173, 0.044), (0.169, 0.05), (0.159, 0.087), (0.158, 0.094)],
        s.blue,
        hat,
        72,
    )
    bow = s.box(
        "Grosgrain bow",
        (-0.062, -0.15, 0.069),
        (0.11, 0.016, 0.052),
        s.blue,
        0.012,
        hat,
    )
    bow.rotation_euler.z = -0.37

    black = s.mat("Black pebble rubber", (0.019, 0.026, 0.024), 0.48)
    s.texture(black, ((0.004, 0.006, 0.006), (0.065, 0.074, 0.062)), 67, 0.38)
    enamel = s.mat(
        "Baked green binocular enamel", (0.036, 0.064, 0.036), 0.24, metal=0.24
    )
    lens = s.mat(
        "Coated objective lens",
        (0.026, 0.057, 0.089),
        0.095,
        metal=0.32,
        transmission=0.22,
    )
    binocular = s.empty("Field binoculars", (-0.55, 0.24, 0.12))
    binocular.rotation_euler.z = -0.32
    for sign in (-1, 1):
        x = sign * 0.084
        tube = s.lathe(
            "Binocular barrel",
            (x, 0.122, 0),
            [
                (0, 0),
                (0.075, 0),
                (0.079, 0.019),
                (0.074, 0.043),
                (0.071, 0.131),
                (0.055, 0.159),
                (0.052, 0.221),
                (0.049, 0.241),
                (0.047, 0.248),
                (0.038, 0.246),
                (0.036, 0.232),
                (0, 0.231),
            ],
            enamel,
            binocular,
        )
        tube.rotation_euler.x = pi / 2
        eye = s.lathe(
            "Rubber eyecup",
            (x, -0.087, 0),
            [
                (0.036, 0),
                (0.053, 0),
                (0.055, 0.012),
                (0.053, 0.041),
                (0.049, 0.052),
                (0.039, 0.05),
                (0.035, 0.041),
            ],
            black,
            binocular,
        )
        eye.rotation_euler.x = pi / 2
        for y, r in ((0.124, 0.069), (-0.133, 0.038)):
            obj = s.ball("Optical glass", (x, y, 0), (r, 0.01, r), lens, binocular, 24)
            obj.rotation_euler.z = 0.025
        for y in (0.045, 0.092):
            band = s.lathe(
                "Knurled black grip",
                (x, y, 0),
                [(0.071, 0), (0.077, 0.008), (0.077, 0.03), (0.070, 0.033)],
                black,
                binocular,
            )
            band.rotation_euler.x = pi / 2
    s.box(
        "Binocular hinge",
        (0, -0.007, 0.007),
        (0.158, 0.081, 0.045),
        enamel,
        0.02,
        binocular,
    )
    focus = s.lathe(
        "Knurled focusing wheel",
        (0, -0.032, 0.023),
        [(0, 0), (0.036, 0), (0.036, 0.057), (0, 0.057)],
        black,
        binocular,
    )
    focus.rotation_euler.x = pi / 2
    for j in range(18):
        a = j * 2 * pi / 18
        s.line(
            "Focusing wheel knurl",
            [
                (0.037 * cos(a), -0.034, 0.022 + 0.037 * sin(a)),
                (0.037 * cos(a), -0.084, 0.022 + 0.037 * sin(a)),
            ],
            0.0017,
            enamel,
            binocular,
        )
    s.line(
        "Leather neck strap",
        [
            (-0.55, -0.141, 0.031),
            (-0.75, -0.19, 0.01),
            (-0.88, -0.25, 0.009),
            (-0.91, -0.39, 0.009),
            (-0.86, -0.43, 0.009),
            (-0.79, -0.4, 0.008),
            (-0.63, -0.24, 0.009),
            (-0.41, -0.02, 0.048),
        ],
        0.013,
        s.wood,
    )

    page = s.mat("Ivory travel guide paper", (0.82, 0.76, 0.59), 0.79)
    ink = s.mat("Blue letterpress ink", (0.025, 0.091, 0.139), 0.75)
    land = s.mat("Printed coastal map", (0.30, 0.44, 0.24), 0.83)
    book = s.empty("Open harbor guide", (0.053, -0.296, 0.03))
    book.rotation_euler.z = 0.13
    s.box(
        "Blue cloth guide cover",
        (0, 0, -0.01),
        (0.77, 0.454, 0.031),
        s.blue,
        0.016,
        book,
    )
    for side in (-1, 1):
        for k in range(5):
            verts = [
                (side * 0.37 * i / 18, y, 0.002 + 0.004 * k + 0.026 * sin(pi * i / 18))
                for i in range(19)
                for y in (-0.214, 0.214)
            ]
            s.mesh(
                "Curved guide page",
                verts,
                [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2) for i in range(18)],
                page,
                True,
                book,
            )
    s.text("Guide heading", "PORT DES PALMES", (-0.335, 0.14, 0.050), 0.033, ink, book)
    s.text(
        "Guide section",
        "Promenades au bord de l’eau",
        (-0.336, 0.094, 0.050),
        0.018,
        ink,
        book,
    )
    for row in range(9):
        yy = 0.051 - row * 0.024
        for column in range(4):
            x = -0.333 + column * 0.072
            width = s.rng.uniform(0.031, 0.062)
            s.line(
                "Printed travel notes",
                [
                    (x, yy, 0.020 + 0.027 * sin(pi * abs(x) / 0.37)),
                    (x + width, yy, 0.020 + 0.027 * sin(pi * abs(x + width) / 0.37)),
                ],
                0.0011,
                ink,
                book,
            )
    map_verts = [
        (0.057, -0.139, 0.032),
        (0.073, 0.131, 0.037),
        (0.149, 0.126, 0.045),
        (0.213, 0.089, 0.047),
        (0.265, 0.116, 0.041),
        (0.318, 0.063, 0.035),
        (0.292, 0.022, 0.039),
        (0.334, -0.019, 0.030),
        (0.264, -0.032, 0.043),
        (0.229, -0.087, 0.048),
        (0.174, -0.077, 0.048),
        (0.144, -0.133, 0.047),
    ]
    s.mesh(
        "Printed coast silhouette",
        map_verts,
        [tuple(range(len(map_verts)))],
        land,
        parent=book,
    )
    s.line(
        "Harbor map boat route",
        [
            (0.319, -0.107, 0.043),
            (0.262, -0.157, 0.046),
            (0.212, -0.151, 0.05),
            (0.174, -0.109, 0.051),
        ],
        0.0019,
        ink,
        book,
    )
    s.text("Map label", "BAIE DES PALMES", (0.073, 0.155, 0.05), 0.022, ink, book)

    tab = s.line("Fluttering scarlet bookmark", [(0, 0, 0)] * 12, 0.007, s.red, book)
    drink = s.mat("Blood orange aperitif", (0.86, 0.185, 0.02), 0.12, transmission=0.27)
    s.lathe(
        "Retirement aperitif glass",
        (-0.41, -0.41, 0.004),
        [
            (0, 0.002),
            (0.083, 0.002),
            (0.077, 0.016),
            (0.016, 0.025),
            (0.014, 0.105),
            (0.038, 0.127),
            (0.068, 0.16),
            (0.078, 0.211),
            (0.073, 0.244),
            (0.069, 0.244),
            (0.072, 0.21),
            (0.062, 0.169),
            (0.035, 0.136),
            (0, 0.132),
        ],
        s.glass,
    )
    s.lathe(
        "Orange aperitif",
        (-0.41, -0.41, 0.004),
        [
            (0, 0.139),
            (0.042, 0.145),
            (0.066, 0.18),
            (0.071, 0.221),
            (0.068, 0.222),
            (0, 0.221),
        ],
        drink,
    )

    def pose(q):
        water(q)
        for i, p in enumerate(tab.data.splines[0].points):
            f = i / 11
            p.co = (
                0.022 * f + 0.035 * f * f * sin(q * 8 + f * 4),
                -0.15 - 0.132 * f,
                0.026 - 0.024 * f + 0.018 * f * f * sin(q * 9 - f * 4),
                1,
            )
        s.frame(
            (0.36 - 0.52 * ease(q), -1.75 + 0.08 * ease(q), 0.87 - 0.12 * ease(q)),
            (-0.013, 0.20, 0.272),
            (0.00, 0.017, 0.082),
        )

    return pose


def setup(name: str):
    return {"abbbonly": breakfast, "abluxus": champagne, "abrente": retirement}[name](
        Set(name)
    )
