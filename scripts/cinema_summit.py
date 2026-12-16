"""Stage the stone park, crown and beach council story shots."""

import itertools
from math import atan2, cos, exp, pi, sin, sqrt, tau

import bpy
from cinema_table import Set, ease
from mathutils import Vector


class Island(Set):
    def __init__(self, name):
        super().__init__("abbbonly")
        self.sand = self.mat("Weathered golden sand", (0.59, 0.45, 0.28), 0.92)
        self.texture(self.sand, ((0.34, 0.247, 0.143), (0.74, 0.61, 0.39)), 5.7, 0.19)
        self.stone = self.mat("Weathered volcanic stone", (0.29, 0.278, 0.215), 0.86)
        self.texture(
            self.stone,
            ((0.125, 0.114, 0.087), (0.41, 0.38, 0.279)),
            2.7,
            0.44,
            (1, 1, 1.3),
        )
        self.tile = self.mat("Clay barrel roof tiles", (0.52, 0.165, 0.074), 0.77)
        self.texture(
            self.tile,
            ((0.295, 0.065, 0.024), (0.61, 0.214, 0.089)),
            9,
            0.20,
            (0.7, 5, 1),
        )
        self.palm_leaf = [
            self.mat("Palm leaf", rgb, 0.62)
            for rgb in (
                (0.049, 0.142, 0.037),
                (0.095, 0.214, 0.045),
                (0.163, 0.285, 0.071),
                (0.255, 0.347, 0.107),
            )
        ]
        self.grass_leaf = self.mat("Dune grass", (0.22, 0.28, 0.072), 0.81)
        self.bark = self.mat("Ringed palm bark", (0.27, 0.176, 0.091), 0.88)
        self.texture(
            self.bark,
            ((0.12, 0.071, 0.037), (0.39, 0.268, 0.132)),
            8,
            0.34,
            (1, 1, 2.8),
        )
        self.window = self.mat(
            "Hotel window glass", (0.065, 0.20, 0.27), 0.22, metal=0.38
        )
        self.crowns = []
        self.breakers = []
        self.clouds(name == "abking")
        self.water = self.sea(village=True)
        self.camera.data.lens = 36
        self.camera.data.dof.aperture_fstop = 6.7
        self.sun = self.scene.objects["Island sun"]
        self.sun.rotation_euler = (
            Vector((0.40, 0.58, -0.63)).to_track_quat("-Z", "Y").to_euler()
        )
        if name == "abking":
            self.sun.data.color = (1, 0.72, 0.47)
            self.sun.data.energy = 3.7
            self.sun.rotation_euler = (
                Vector((0.68, 0.21, -0.44)).to_track_quat("-Z", "Y").to_euler()
            )

    def clouds(self, golden):
        tree = self.scene.world.node_tree
        nodes = tree.nodes
        visible = nodes["Background.001"]
        sky_color = visible.inputs["Color"].links[0].from_socket
        direction = nodes.new("ShaderNodeTexCoord")
        stretch = nodes.new("ShaderNodeVectorMath")
        stretch.operation = "MULTIPLY"
        stretch.inputs[1].default_value = (10, 10, 27)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.28
        noise.inputs["Detail"].default_value = 4
        noise.inputs["Roughness"].default_value = 0.58
        mask = nodes.new("ShaderNodeMapRange")
        mask.inputs["From Min"].default_value = 0.505
        mask.inputs["From Max"].default_value = 0.711
        mask.inputs["To Max"].default_value = 0.83
        mask.interpolation_type = "SMOOTHERSTEP"
        mix = nodes.new("ShaderNodeMixRGB")
        mix.inputs[2].default_value = (
            (1.07, 0.88, 0.70, 1) if golden else (0.89, 0.93, 0.91, 1)
        )
        tree.links.new(direction.outputs["Normal"], stretch.inputs[0])
        tree.links.new(stretch.outputs[0], noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], mask.inputs[0])
        tree.links.new(mask.outputs[0], mix.inputs[0])
        tree.links.new(sky_color, mix.inputs[1])
        tree.links.new(mix.outputs[0], visible.inputs["Color"])

    def shore(self, width=15, back=10):
        def edge(a, f):
            scallop = (
                1 + 0.066 * sin(a * 5) + 0.034 * cos(a * 8 - 0.4) + 0.029 * sin(a * 11)
            )
            return f * width * scallop * cos(a), f * back * scallop * sin(a)

        segments, rings = 96, 20
        vertices = []
        for j in range(rings + 1):
            f = j / rings
            for i in range(segments):
                a = i * tau / segments
                x, y = edge(a, f)
                z = -0.027 + 0.27 * cos(x * 0.55) * sin(y * 0.73) * (1 - f) * 0.72
                z -= 1.43 * max(0, (f - 0.83) / 0.17) ** 1.38
                vertices.append((x, y, z))
        faces = [
            (
                j * segments + i,
                (j + 1) * segments + i,
                (j + 1) * segments + (i + 1) % segments,
                j * segments + (i + 1) % segments,
            )
            for j in range(rings)
            for i in range(segments)
        ]
        self.mesh("Curved sand shore", vertices, faces, self.sand, True)

        foam = self.mat("Lace at the tidal edge", (0.37, 0.64, 0.61), 0.65, glow=0.055)
        for i in range(29):
            start = i * tau / 29 + self.rng.uniform(-0.15, 0.12)
            span = self.rng.uniform(0.08, 0.22)
            f = self.rng.uniform(0.986, 1.036)
            points = [
                (*edge(start + span * j / 19, f + 0.003 * sin(j * 0.51 + i)), -1.273)
                for j in range(20)
            ]
            wave = self.line(
                "Lapping shore foam", points, self.rng.uniform(0.011, 0.024), foam
            )
            self.breakers.append((wave, i))
            for j, point in enumerate(wave.data.splines[0].points):
                point.radius = 0.12 + 0.88 * sin(j * pi / 19) ** 0.61

    def shrub(self, x, y, z, scale):
        for i in range(7):
            a = i * 2.4
            r = scale * (0.56 + 0.13 * sin(i * 4.18))
            leaf = self.ball(
                "Coastal scrub",
                (
                    x + r * cos(a),
                    y + r * sin(a),
                    z + 0.29 * scale + 0.15 * scale * sin(i * 2.9),
                ),
                (scale * 0.64, scale * 0.35, scale * 0.25),
                self.palm_leaf[i % 4],
                n=10,
            )
            leaf.rotation_euler = (0.17, 0.27, a)

    def palm(self, x, y, z, h, lean, phase):
        points = [
            Vector(
                (
                    x + lean * (j / 18) ** 1.61,
                    y + 0.29 * lean * (j / 18) ** 2,
                    z + h * j / 18,
                )
            )
            for j in range(19)
        ]
        n = 12
        vertices = [
            tuple(p + Vector((r * cos(i * tau / n), r * sin(i * tau / n), 0)))
            for j, p in enumerate(points)
            for r in (h * (0.037 - 0.024 * j / 18) * (1.07 if j % 2 else 0.96),)
            for i in range(n)
        ]
        faces = [
            (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
            for j in range(18)
            for i in range(n)
        ]
        self.mesh("Bent coastal palm trunk", vertices, faces, self.bark, True)
        crown = self.empty("Wind-tossed palm crown", points[-1])
        self.crowns.append((crown, phase))
        for j in range(10):
            a = j * 2.4 + phase
            out = Vector((cos(a), sin(a), 0))
            across = Vector((-sin(a), cos(a), 0))
            length = h * (0.39 + 0.082 * (j % 3))
            spine = [
                t * length * out
                + Vector(
                    (
                        0,
                        0,
                        length
                        * (0.58 * sin(t * pi * 0.90) - t * (0.44 + 0.11 * (j % 4))),
                    )
                )
                for i in range(22)
                for t in (i / 21,)
            ]
            self.line("Palm rachis", spine, 0.010 * h, self.palm_leaf[1], crown)
            vertices = []
            for k in range(3, 21):
                t = k / 21
                for side in (-1, 1):
                    base = spine[k]
                    span = 0.19 * length * sin(pi * t) ** 0.76
                    tip = base + span * (
                        side * across + 0.36 * out + Vector((0, 0, -0.69))
                    )
                    middle = base.lerp(tip, 0.59)
                    width = 0.027 * length * sin(pi * t) ** 0.52
                    vertices.extend(
                        (
                            base,
                            middle - out * width,
                            middle + Vector((0, 0, 0.019 * h)),
                            middle + out * width,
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
            self.mesh(
                "Long pleated palm leaflets",
                vertices,
                faces,
                self.palm_leaf[j % 4],
                True,
                crown,
            )

    def grasses(self, center, radius, count):
        x, y, z = center
        verts, faces = [], []
        for i in range(count):
            a = self.rng.uniform(0, tau)
            r = radius * sqrt(self.rng.random())
            px, py = x + r * cos(a), y + r * sin(a)
            for j in range(4):
                b = a + j * 2.4
                h = self.rng.uniform(0.075, 0.34)
                side = Vector((-sin(b), cos(b), 0)) * h * 0.11
                p = Vector((px, py, z))
                m = p + Vector((cos(b) * h * 0.32, sin(b) * h * 0.32, h * 0.74))
                tip = p + Vector((cos(b) * h * 0.77, sin(b) * h * 0.77, h))
                k = len(verts)
                verts.extend((p, m - side, tip, m + side))
                faces.append((k, k + 1, k + 2, k + 3))
        self.mesh("Beach grass blades", verts, faces, self.grass_leaf)

    def villa(self, x, y, width, height, direction=0, z=0):
        root = self.empty("Seaside villa", (x, y, z))
        root.rotation_euler.z = direction
        w, d = width, width * 0.69
        self.box(
            "Stucco villa",
            (0, 0, height * 0.5),
            (w, d, height),
            self.cream,
            0.035,
            root,
        )
        roof = [
            (u, v, height + h)
            for u in (-w * 0.55, w * 0.55)
            for v, h in ((-d * 0.59, 0.035), (0, width * 0.23), (d * 0.59, 0.035))
        ]
        self.mesh(
            "Pitched clay roof",
            roof,
            [(0, 3, 4, 1), (1, 4, 5, 2), (0, 1, 2), (3, 5, 4)],
            self.tile,
            parent=root,
        )
        for k in range(int(w / 0.12) + 1):
            xx = -w * 0.53 + k * 0.12
            self.line(
                "Half-round roof tile",
                [
                    (xx, -d * 0.59, height + 0.051),
                    (xx, 0, height + w * 0.23 + 0.024),
                    (xx, d * 0.59, height + 0.051),
                ],
                0.025,
                self.tile,
                root,
            )
        for u in (-w * 0.30, w * 0.28):
            self.box(
                "Villa shutter",
                (u, -d / 2 - 0.019, height * 0.57),
                (w * 0.21, 0.035, height * 0.39),
                self.green,
                0.012,
                root,
            )
            self.box(
                "Glass villa window",
                (u, -d / 2 - 0.045, height * 0.57),
                (w * 0.113, 0.027, height * 0.32),
                self.window,
                0.007,
                root,
            )
        self.box(
            "Timber villa door",
            (0, -d * 0.52, height * 0.25),
            (w * 0.19, 0.054, height * 0.50),
            self.wood,
            0.021,
            root,
        )

    def hotel(self, x, y, height):
        base = self.empty("Island hotel", (x, y, 0))
        for col, w, d, h, z in (
            (0, 6.15, 2.7, 0.23 * height, 0),
            (-0.57, 4.12, 2.43, 0.70 * height, 0),
            (1.08, 1.46, 2.0, height, 0),
            (0.91, 1.15, 1.74, 0.103 * height, height),
        ):
            self.box(
                "Art Deco hotel mass",
                (col, 0, z + h / 2),
                (w, d, h),
                self.cream,
                0.058,
                base,
            )
            for floor in range(max(1, round(h / 0.68) - 1)):
                for pane in range(max(1, round(w / 0.66))):
                    p = col + (pane + 0.5) * 0.66 - w * 0.48
                    if p > col + w * 0.46:
                        continue
                    for side in (-1, 1):
                        self.box(
                            "Inset hotel sash",
                            (p, side * (d / 2 + 0.024), z + 0.53 + floor * 0.66),
                            (0.37, 0.027, 0.39),
                            self.window,
                            0.016,
                            base,
                        )
                for side in (-1, 1):
                    self.box(
                        "Continuous limestone sill",
                        (col, side * (d / 2 + 0.062), z + 0.32 + floor * 0.66),
                        (w + 0.08, 0.16, 0.052),
                        self.cream,
                        0.012,
                        base,
                    )
            self.box(
                "Hotel cornice",
                (col, 0, z + h),
                (w + 0.18, d + 0.18, 0.115),
                self.cream,
                0.023,
                base,
            )
        self.box(
            "Welcoming hotel marquee",
            (-0.2, -1.46, 0.74),
            (1.66, 0.38, 0.15),
            self.gold,
            0.032,
            base,
        )
        label = self.text(
            "Hotel marquee", "PALMIER", (-0.68, -1.66, 0.692), 0.208, self.cream, base
        )
        label.rotation_euler.x = pi / 2

    def animate(self, q):
        self.water(q)
        for wave, i in self.breakers:
            flap = 0.006 * cos(q * 8 + i * 0.74)
            wave.scale = (1 + flap, 1 + flap, 1)
            wave.location.z = 0.003 * sin(q * 9 + i)
        for palm, phase in self.crowns:
            palm.rotation_euler = (
                0.049 * sin(q * 7 + phase),
                0.055 * cos(q * 5 + phase * 0.8),
                0.038 * sin(q * 6 - phase),
            )


def park_head(s, x, y, base_z, height, yaw, index):
    s.camera.data.clip_end = 480
    root = s.empty("Monumental carved stone figure", (x, y, base_z))
    root.rotation_euler.z = yaw
    root.scale = (height / 6.7,) * 3
    profile = (
        (0, 0.83, 0.72, 1.29),
        (0.33, 0.95, 0.81, 1.34),
        (1.46, 0.82, 0.87, 1.20),
        (2.30, 0.73, 0.83, 1.16),
        (2.81, 0.60, 0.79, 0.94),
        (3.13, 0.92, 0.76, 0.85),
        (3.66, 0.70, 0.79, 0.86),
        (4.17, 0.65, 0.83, 0.89),
        (4.81, 0.60, 0.91, 1.01),
        (5.32, 0.72, 0.98, 1.02),
        (5.98, 0.74, 0.96, 0.94),
        (6.45, 0.61, 0.85, 0.84),
        (6.70, 0.44, 0.64, 0.74),
    )

    def rock_relief(y, z, y0, z0, spread, depth):
        return exp(-(((y - y0) / spread) ** 2) - ((z - z0) / depth) ** 2)

    verts = []
    heights = sorted({i / 79 * 6.7 for i in range(80)} | {item[0] for item in profile})
    for z in heights:
        lo, hi = next(
            (a, b) for a, b in itertools.pairwise(profile) if a[0] <= z <= b[0]
        )
        frac = (z - lo[0]) / (hi[0] - lo[0])
        front, back, width = [a * (1 - frac) + b * frac for a, b in zip(lo[1:], hi[1:])]
        for i in range(58):
            a = i * tau / 58
            c, d = cos(a), sin(a)
            xx = (front if c >= 0 else -back) * abs(c) ** 0.47 * (1 if c >= 0 else -1)
            yy = width * abs(d) ** 0.85 * (1 if d >= 0 else -1)
            u = abs(yy)
            if c > 0:
                brow = 0.43 * rock_relief(u, z, 0.49, 5.12 - u * 0.12, 0.51, 0.22)
                socket = -0.24 * rock_relief(u, z, 0.51, 4.83, 0.31, 0.18)
                nose = 0.46 * rock_relief(
                    u, z, 0, 4.24, 0.27, 0.36
                ) + 0.25 * rock_relief(u, z, 0, 4.6, 0.22, 0.58)
                mouth = 0.14 * rock_relief(
                    u, z, 0, 3.69, 0.48, 0.097
                ) - 0.114 * rock_relief(u, z, 0, 3.61, 0.43, 0.044)
                chin = 0.20 * rock_relief(u, z, 0, 3.36, 0.48, 0.203)
                arms = 0.13 * rock_relief(
                    u, z, 0.89, 1.55, 0.21, 1.03
                ) + 0.105 * rock_relief(u, z, 0.46, 0.72, 0.47, 0.18)
                xx += min(1, c * 3.4) * (brow + socket + nose + mouth + chin + arms)
            yy += (
                (1 if d >= 0 else -1)
                * 0.14
                * rock_relief(xx, z, -0.085, 4.72, 0.17, 0.72)
            )
            rough = 0.017 * sin(a * 11 + z * 6.3 + index) + 0.012 * cos(
                a * 17 - z * 11.08 + index
            )
            verts.append(
                (
                    xx + c * rough - 0.013 * z,
                    yy + d * rough,
                    z + 0.019 * sin(a * 5 + index),
                )
            )
    n = 58
    faces: list[tuple[int, ...]] = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(len(heights) - 1)
        for i in range(n)
    ]
    faces.append(tuple(range(len(verts) - n, len(verts))))
    s.mesh("Sculpted brow, nose, ears and hands", verts, faces, s.stone, True, root)
    for j in range(8):
        a = j * tau / 8
        stone = s.ball(
            "Weathered platform rubble",
            (1.01 * cos(a), 1.14 * sin(a), 0.023),
            (0.54, 0.42, 0.14),
            s.stone,
            root,
            n=10,
        )
        stone.rotation_euler.z = j * 2.4
    return root


def monumental_park(s):
    from cinema_guest import guest

    s.shore(14, 10.6)
    for index, (x, y, h, yaw) in enumerate(
        (
            (-2.75, 2.4, 6.5, -0.89),
            (1.1, 2.57, 7.1, -1.82),
            (4.36, 2.79, 5.6, -1.34),
            (-5.8, 3.22, 5.15, -0.98),
            (5.66, 5.35, 4.25, -1.58),
        )
    ):
        park_head(s, x, y, -0.02, h, yaw, index)
    for x, y, h, lean in (
        (-6.8, -2.4, 4.8, 0.72),
        (-7.4, 5.5, 5.2, 0.83),
        (6.22, -5.1, 5.5, -0.87),
        (7.1, 3.8, 4.6, -1.1),
        (1.9, 7.2, 5.3, 0.76),
        (-3.5, 7.7, 4.83, 0.39),
    ):
        s.palm(x, y, 0.01, h, lean, h * 0.63)
        s.grasses((x, y, 0.015), 1.1, 24)
        s.shrub(x + 1.23, y * 0.91, 0.01, 0.48)
    for i in range(8):
        x = -8.7 + i * 2.38
        if i in (2, 4, 6):
            s.villa(x, 7.14, 1.75, 1.11, -0.12 + i * 0.069)
    posts = []
    for j in range(13):
        x = -8.3 + j * 1.33
        y = -0.39 + 0.31 * cos(j * 0.65)
        if j in (5, 6, 7):
            continue
        s.lathe(
            "Archaeological trail bollard",
            (x, y, 0),
            [
                (0, 0),
                (0.057, 0),
                (0.062, 0.089),
                (0.056, 0.58),
                (0.04, 0.65),
                (0, 0.65),
            ],
            s.wood,
            n=12,
        )
        posts.append((j, x, y))
    rope = s.mat("Trail boundary rope", (0.57, 0.44, 0.28), 0.88)
    for (j, x0, y0), (k, x1, y1) in itertools.pairwise(posts):
        if k - j != 1:
            continue
        s.line(
            "Roped path",
            [
                (
                    x0 + (x1 - x0) * i / 14,
                    y0 + (y1 - y0) * i / 14,
                    0.485 - 0.137 * sin(i * pi / 14),
                )
                for i in range(15)
            ],
            0.015,
            rope,
        )
    stela = s.empty("Park information post", (-4.65, -1.38, 0.02))
    stela.rotation_euler.z = 0.30
    s.box(
        "Park information easel",
        (0, 0, 0.39),
        (0.093, 0.11, 0.77),
        s.wood,
        0.016,
        stela,
    )
    plaque = s.box(
        "Park interpretive plaque",
        (0, 0, 0.75),
        (0.69, 0.40, 0.039),
        s.blue,
        0.014,
        stela,
    )
    plaque.rotation_euler.x = 0.28
    info = s.text(
        "Park interpretive lettering",
        "LE PARC DES MOAÏ",
        (-0.274, -0.008, 0.779),
        0.051,
        s.cream,
        stela,
    )
    info.rotation_euler.x = 0.28

    visitors = [
        guest(
            (-1.67, -1.05, 0),
            heading=0.56,
            hat=True,
            outfit="explorer",
            skin="#aa6944",
            shirt="#d4b76c",
            trousers="#e4dcc6",
            hair="#322619",
        ),
        guest(
            (-0.55, -0.77, 0),
            heading=1.48,
            outfit="tourist",
            skin="#c68a62",
            shirt="#506b8c",
            trousers="#baaa91",
            hair="#5b4330",
        ),
        guest(
            (0.55, -1.27, 0),
            heading=1.18,
            outfit="tourist",
            skin="#b47854",
            shirt="#4f9068",
            trousers="#bfa172",
            hair="#3a2b21",
        ),
        guest(
            (2.12, -1.02, 0),
            heading=1.86,
            scale=0.78,
            outfit="beach",
            skin="#dc9a71",
            shirt="#c07146",
            trousers="#ddc8a2",
        ),
    ]
    for i in range(5):
        x = -5.75 + i * 2.63
        y = -3.47 + sin(i * 3.4) * 0.53
        s.grasses((x, y, 0.03), 0.50, 12)

    def pose(q):
        s.animate(q)
        point = ease((q - 0.08) / 0.22) * (1 - ease((q - 0.57) / 0.29))
        for i, visitor in enumerate(visitors):
            turn = 0.12 * sin(q * 8 + i)
            visitor.pose(
                head=(turn, 0.40 + 0.20 * point),
                left=(0.22 + 0.11 * sin(q * 9 + i), 0.18, 0.36),
                right=(
                    0.20 + 1.65 * point if i == 1 else 0.20 + 0.27 * point,
                    0.22 + 0.25 * point,
                    0.21 + 0.25 * point,
                ),
                legs=(0.09 * sin(q * 8 + i), -0.10 * sin(q * 8 + i)),
            )
        lift = ease((q - 0.29) / 0.70)
        wander = ease(q)
        position = (
            -2.43 + 11.71 * lift + 0.71 * wander,
            -7.04 - 4.90 * lift,
            1.61 + 18.4 * lift,
        )
        target = (-0.46 + 1.21 * lift, 1.81 + 1.25 * lift, 3.22 - 2.37 * lift)
        s.camera.data.lens = 34 - 2 * lift
        s.frame(position, target, (-0.20, 1.95, 2.01))

    return pose


def coronet(s):
    root = s.empty("Hand-wrought golden resort crown")
    velvet = s.mat("Crimson crown lining", (0.37, 0.022, 0.028), 0.77)
    ruby = s.mat("Inset red gemstones", (0.45, 0.027, 0.034), 0.16, metal=0.43)
    emerald = s.mat("Inset green gemstones", (0.02, 0.33, 0.13), 0.14, metal=0.43)
    sapphire = s.mat("Inset blue gemstones", (0.022, 0.11, 0.39), 0.14, metal=0.52)
    trim = s.mat("Polished crown gold", (0.81, 0.39, 0.062), 0.19, metal=0.82)
    s.lathe(
        "Gold coronet circlet",
        (0, 0, 0),
        [
            (0.194, 0.009),
            (0.210, 0.008),
            (0.217, 0.021),
            (0.215, 0.077),
            (0.219, 0.084),
            (0.187, 0.087),
            (0.187, 0.018),
            (0.195, 0.011),
        ],
        trim,
        root,
        72,
    )
    s.lathe(
        "Velvet inner coronet band",
        (0, 0, 0),
        [
            (0.185, 0.016),
            (0.187, 0.016),
            (0.187, 0.081),
            (0.182, 0.092),
            (0.175, 0.083),
            (0.177, 0.019),
        ],
        velvet,
        root,
        64,
    )
    for i in range(8):
        a = tau * i / 8
        mid = Vector((cos(a), sin(a), 0))
        across = Vector((-sin(a), cos(a), 0))
        shapes = [
            (0.200, -0.066, 0.076),
            (0.200, 0.066, 0.076),
            (0.218, 0.036, 0.131),
            (0.198, 0.023, 0.162),
            (0.222, 0, 0.230),
            (0.197, -0.023, 0.163),
            (0.218, -0.035, 0.133),
        ]
        vertices = [
            tuple(mid * r + across * t + Vector((0, 0, z))) for r, t, z in shapes
        ]
        petal = s.mesh(
            "Pierced crown fleur-de-lis",
            vertices,
            [(0, 1, 2, 3, 4, 5, 6)],
            trim,
            parent=root,
        )
        petal.modifiers.new("Wrought gold thickness", "SOLIDIFY").thickness = 0.009
        s.ball(
            "Gold crown point",
            (0.222 * cos(a), 0.222 * sin(a), 0.230),
            (0.014, 0.014, 0.014),
            trim,
            root,
        )
        jewel = s.ball(
            "Faceted inset gem",
            (0.216 * cos(a), 0.216 * sin(a), 0.053),
            (0.017, 0.026, 0.022),
            (ruby, emerald, sapphire)[i % 3],
            root,
            n=8,
        )
        jewel.rotation_euler.z = a
        s.line(
            "Crown wire beading",
            [
                (0.214 * cos(a + j * 0.043), 0.214 * sin(a + j * 0.043), 0.02)
                for j in range(-6, 7)
            ],
            0.006,
            trim,
            root,
        )
    return root


def summit(s):
    from cinema_guest import guest

    s.shore(19, 12.6)
    segments, rings = 96, 20
    top = 4.14
    vertices = []
    for j in range(rings + 1):
        r = j / rings
        for i in range(segments):
            a = i * tau / segments
            taper = 1 + 0.078 * cos(4 * a) + 0.044 * sin(7 * a)
            x, y = 4.9 * r * cos(a) * taper, 3.73 * r * sin(a) * taper
            h = (
                top * (1 - r**1.52) ** 1.51
                - 0.035
                + 0.12 * sin(a * 8 + 13 * r) * min(r * 4, 1) * (1 - r)
            )
            h += 0.106 * sin(27 * r + a * 6) * min(r * 2.7, 1) * (1 - r)
            vertices.append((x, y, h))
    faces = [
        (
            j * segments + i,
            (j + 1) * segments + i,
            (j + 1) * segments + (i + 1) % segments,
            j * segments + (i + 1) % segments,
        )
        for j in range(rings)
        for i in range(segments)
    ]
    s.mesh("Wind-carved volcanic peak", vertices, faces, s.stone, True)
    for j in range(12):
        a = j * 2.4
        r = 3.94 + 0.89 * sin(j * 4.14)
        b = s.ball(
            "Peak rockfall",
            (r * cos(a), r * 0.71 * sin(a), 0.22 + 0.15 * sin(j * 2.38)),
            (0.59 + 0.23 * sin(j), 0.39 + 0.073 * cos(j), 0.43 + 0.16 * cos(j * 0.8)),
            s.stone,
            n=14,
        )
        b.rotation_euler = (0.2 * j, 0.17 * j, a)
        s.grasses((r * cos(a), r * 0.71 * sin(a), 0.10), 0.45, 9)

    s.hotel(-5.8, 5.8, 5.6)
    for x, y, w in (
        (4.5, 5.1, 3.3),
        (8.6, 3.4, 2.5),
        (-9.6, 3.8, 2.6),
        (-10.1, 6.8, 2.2),
        (7.4, 8.1, 2.8),
    ):
        s.villa(x, y, w, w * 0.48, -0.13 + x * 0.024)
    for x, y, h, lean in (
        (-6.9, -1, 4.2, 0.75),
        (-3.6, 4.7, 4.4, -0.56),
        (5.19, 3.9, 3.7, 0.65),
        (7.1, -2.7, 5.1, -0.92),
        (10.25, 5.3, 5.2, -0.5),
        (2.2, 8.8, 4.12, 0.52),
        (-11.6, -1.5, 3.8, 1.1),
        (-9.2, 6.1, 4.5, 0.66),
        (-13.4, 3.7, 3.91, 0.83),
    ):
        s.palm(x, y, 0, h, lean, h * 0.77)
        s.shrub(x + 0.71, y - 0.52, 0.04, 0.65)

    magnate = guest(
        (0.0, -0.33, top - 0.04),
        heading=-1.42,
        scale=1.07,
        outfit="business",
        skin="#ca885f",
        shirt="#d7c9a9",
        trousers="#3f6260",
        hair="#352823",
    )
    crown = coronet(s)

    def pose(q):
        s.animate(q)
        raise_crown = ease((q - 0.13) / 0.55)
        reach = 1.02 + 1.48 * raise_crown
        breath = 0.025 * sin(q * 14)
        magnate.root.rotation_euler.z = -1.40 + 0.32 * ease(q)
        magnate.pose(
            head=(0.12 * sin(q * 5), 0.25 + 0.23 * raise_crown),
            left=(reach + 0.02, 0.025, 0.55 - 0.45 * raise_crown),
            right=(reach - 0.02, 0.025, 0.55 - 0.44 * raise_crown),
            legs=(0.055, -0.085),
        )
        yaw = magnate.root.rotation_euler.z
        bpy.context.view_layer.update()
        left = magnate.left_hand.matrix_world @ Vector((0.014, 0, -0.062))
        right = magnate.right_hand.matrix_world @ Vector((0.014, 0, -0.062))
        crown.location = (left + right) / 2 + Vector(
            (0.023 * cos(yaw), 0.023 * sin(yaw), 0.024 + breath)
        )
        crown.rotation_euler = (
            0.16 - 0.19 * raise_crown,
            0.20 * (1 - raise_crown),
            yaw + 0.31,
        )
        glide = ease(q)
        angle = -1.88 + 0.68 * glide
        distance = 10.3 - 4.88 * glide
        camera = (
            distance * cos(angle),
            distance * sin(angle) - 0.13,
            top + 6.19 - 5 * glide,
        )
        target = (0.03, 0.34, top + 0.62 + 0.53 * glide)
        s.camera.data.lens = 38 + 7 * glide
        s.frame(camera, target, (0.04, -0.27, top + 1.34))

    return pose


def chair(s, center, yaw):
    root = s.empty("Teak beach chair", center)
    root.rotation_euler.z = yaw
    s.box("Teak chair seat", (0, 0, 0.43), (0.43, 0.43, 0.055), s.wood, 0.019, root)
    s.box(
        "Canvas chair seat cushion",
        (0.012, 0, 0.479),
        (0.37, 0.372, 0.068),
        s.cream,
        0.037,
        root,
    )
    for sign in (-1, 1):
        y = sign * 0.192
        s.line(
            "Teak chair stretcher",
            [(-0.21, y, 0.26), (0.19, y, 0.26)],
            0.020,
            s.wood,
            root,
        )
        s.line(
            "Chair back upright",
            [(-0.255, y, 0.024), (-0.18, y, 0.48), (-0.252, y, 0.99)],
            0.025,
            s.wood,
            root,
        )
        s.line(
            "Chair front leg",
            [(0.235, y, 0.024), (0.184, y, 0.45)],
            0.028,
            s.wood,
            root,
        )
    for j in range(9):
        y = -0.16 + 0.04 * j
        s.line(
            "Curved rattan chair back",
            [(-0.168, y, 0.49), (-0.219, y, 0.68), (-0.243, y, 0.96)],
            0.013,
            s.wood,
            root,
        )
    s.line(
        "Rounded top rail",
        [(-0.255, -0.205, 0.962), (-0.248, 0, 1.013), (-0.255, 0.205, 0.962)],
        0.028,
        s.wood,
        root,
    )


def council(s):
    from cinema_guest import guest

    s.shore(16.5, 11.6)
    s.hotel(4.12, 6.55, 6.25)
    s.villa(-6.5, 5.82, 2.56, 1.49, 0.3)
    s.villa(8.8, 4.5, 2.86, 1.65, -0.24)
    s.villa(-8.9, 7.47, 2.3, 1.36, 0.17)
    for i in range(11):
        sign = -1 if i % 2 else 1
        x = sign * (4.6 + i * 0.48)
        y = -1.5 + i * 0.87
        s.palm(x, y, 0.01, 3.42 + 0.159 * i, sign * (0.45 + 0.065 * i), i * 1.77)
        s.grasses((x, y, 0.04), 0.62, 21)
    for x, y in ((-5.4, 2.35), (-6.05, 2.98), (-6.25, 1.83), (-8.4, -1.1)):
        rock = s.ball(
            "Rounded beach outcrop", (x, y, 0.31), (1.35, 1.14, 0.92), s.stone, n=24
        )
        rock.rotation_euler = (0.14, 0.37, y)
        s.shrub(x - 0.66, y + 0.56, 0.08, 0.65)
    pressed = s.mat("Worn compacted ground", (0.54, 0.398, 0.236), 0.92)
    s.texture(pressed, ((0.365, 0.249, 0.125), (0.675, 0.54, 0.345)), 8.9, 0.23)
    s.lathe(
        "Level council gathering place",
        (0, 0, -0.037),
        [(0, 0.105), (3.1, 0.095), (3.37, 0.027), (3.6, -0.04)],
        pressed,
        n=96,
    )
    for j in range(54):
        a = j * 2.4
        r = 4 + s.rng.uniform(0, 3.9)
        x, y = r * cos(a), r * sin(a)
        if abs(y) > 8.75:
            continue
        s.grasses((x, y, 0.012), 0.29, 4)

    y = 0.03
    table = s.mat("Sun-polished council teak", (0.34, 0.15, 0.049), 0.39)
    s.texture(
        table, ((0.145, 0.052, 0.017), (0.48, 0.224, 0.075)), 11, 0.22, (0.6, 13, 2)
    )
    s.lathe(
        "Octagonal council table",
        (0, y, 0.97),
        [(0, -0.08), (1.43, -0.08), (1.49, -0.054), (1.49, -0.011), (1.46, 0), (0, 0)],
        table,
        n=8,
    )
    s.lathe(
        "Hexagonal copper table inlay",
        (0, y, 0.972),
        [(1.28, 0), (1.301, 0)],
        s.gold,
        n=8,
    )
    for i in range(4):
        a = pi / 4 + pi / 2 * i
        x, y = 0.91 * cos(a), 0.91 * sin(a) + 0.03
        s.box("Oak table leg", (x, y, 0.468), (0.122, 0.122, 0.92), s.wood, 0.025)
        s.line(
            "Carved table support",
            [(x, y, 0.675), (x * 0.64, (y - 0.03) * 0.58 + 0.03, 0.827)],
            0.045,
            s.wood,
        )
    cloth = s.mat("Formal ivory letter paper", (0.90, 0.82, 0.64), 0.79)
    for x, y, angle in (
        (-0.67, 0.29, 0.15),
        (0.51, 0.22, -0.26),
        (-0.79, -0.37, 0.32),
        (0.65, -0.36, -0.13),
    ):
        page = s.box(
            "Council papers", (x, y, 0.981), (0.282, 0.218, 0.013), cloth, 0.005
        )
        page.rotation_euler.z = angle
        for i in range(5):
            s.line(
                "Written voting notes",
                [
                    (x - 0.095, y - 0.069 + 0.027 * i, 0.99),
                    (x + 0.07, y - 0.06 + 0.027 * i, 0.99),
                ],
                0.0018,
                s.blue,
            )
        s.line(
            "Ballot pen",
            [(x - 0.072, y - 0.11, 0.993), (x + 0.11, y - 0.093, 1.0)],
            0.006,
            s.gold,
        )
    s.lathe(
        "Council votive urn",
        (0, 0.08, 0.975),
        [
            (0, 0),
            (0.104, 0),
            (0.109, 0.034),
            (0.083, 0.062),
            (0.063, 0.134),
            (0.113, 0.194),
            (0.108, 0.211),
            (0.098, 0.212),
            (0.084, 0.182),
            (0, 0.155),
        ],
        s.gold,
        n=48,
    )
    flower = s.flower((0.005, 0.085, 1.17), 0.44)
    flower.rotation_euler = (0.29, 0.44, 0.18)
    for x, y in ((-0.88, 0.65), (0.85, 0.68), (-1.02, -0.24), (0.85, -0.23)):
        s.lathe(
            "Short water tumbler",
            (x, y, 0.98),
            [
                (0, 0),
                (0.029, 0),
                (0.039, 0.012),
                (0.044, 0.092),
                (0.041, 0.094),
                (0.038, 0.089),
                (0.034, 0.021),
                (0, 0.017),
            ],
            s.glass,
            n=32,
        )

    actors = []
    for i, (x, y, jacket, slacks, skin) in enumerate(
        (
            (-1.91, -0.23, "#efe3c4", "#d2b97e", "#b9794d"),
            (-1.35, 1.41, "#536a62", "#d4c5a3", "#c68664"),
            (-0.33, 1.92, "#adc5b9", "#b8a480", "#9b5b3f"),
            (0.87, 1.78, "#527087", "#a99c83", "#cc9c78"),
            (1.93, 0.65, "#8f6462", "#363e4f", "#b37954"),
        )
    ):
        heading = atan2(0.03 - y, -x)
        chair(s, (x, y, 0.028), heading)
        actor = guest(
            (x, y, -0.39),
            heading=heading,
            outfit="business",
            skin=skin,
            shirt=jacket,
            trousers=slacks,
            hair=("#342a24", "#574638", "#3d2720", "#5a4331", "#453829")[i],
            beard=i in (0, 3),
        )
        actors.append((actor, x, y, heading))
    s.camera.data.dof.aperture_fstop = 7.4

    def pose(q):
        s.animate(q)
        stand = ease((q - 0.23) / 0.40)
        cheer = ease((q - 0.52) / 0.29)
        for i, (actor, x, y, heading) in enumerate(actors):
            if i == 0:
                actor.root.location = (
                    x + 0.25 * stand,
                    y + 0.105 * stand,
                    -0.389 + 0.413 * stand,
                )
                actor.root.rotation_euler.z = heading - 1.35 * stand
                actor.pose(
                    head=(0.14 * sin(q * 6), 0.05 + 0.17 * cheer),
                    left=(
                        0.53 + 1.78 * cheer,
                        0.22 + 0.41 * cheer,
                        0.93 - 0.76 * cheer,
                    ),
                    right=(
                        0.47 + 1.99 * cheer,
                        0.21 + 0.42 * cheer,
                        0.94 - 0.77 * cheer,
                    ),
                    legs=(
                        1.52 * (1 - stand) + 0.08 * stand,
                        1.49 * (1 - stand) - 0.07 * stand,
                    ),
                    knees=(1.50 * (1 - stand), 1.56 * (1 - stand)),
                )
            else:
                applause = max(0, cheer * (0.65 + 0.35 * sin(q * 38 + i)))
                actor.pose(
                    head=(
                        -0.30 + 0.43 * sin(i * 3.3) * stand,
                        0.051 + 0.06 * cos(q * 10 + i),
                    ),
                    left=(
                        0.70 + 0.41 * applause,
                        0.18 - 0.29 * applause,
                        1.18 + 0.21 * applause,
                    ),
                    right=(
                        0.67 + 0.34 * applause,
                        0.18 - 0.28 * applause,
                        1.12 + 0.23 * applause,
                    ),
                    legs=(1.50, 1.53),
                    knees=(1.51, 1.53),
                )
        travel = ease(q)
        s.camera.data.lens = 34 + 6 * travel
        s.frame(
            (-0.72 - 2.01 * travel, -6.72 + 1.32 * travel, 2.30 - 0.34 * travel),
            (-0.10 - 0.56 * travel, 0.23, 1.05 + 0.09 * cheer),
            (-0.45, 0.12, 0.96),
        )

    return pose


def setup(name: str):
    builds = {"abprwund": monumental_park, "abking": summit, "abchalle": council}
    return builds[name](Island(name))
