"""Build the coastal airfield and sample the three TITEL runway shots."""

from functools import cache
from math import cos, exp, pi, sin, tau
from random import Random

import bmesh
import bpy
from fleet_render import aircraft, aircraft_finish, fleet_finish, paints, wheel
from landmark_render import MATERIALS, Model, material
from mathutils import Matrix, Vector
from mathutils.noise import noise_vector
from palm_render import palm, palm_materials


def shader(tree, kind):
    return tree.nodes.new(kind)


def ramp(tree, source, stops):
    node = shader(tree, "ShaderNodeValToRGB")
    colors = node.color_ramp.elements
    for index, (position, color) in enumerate(stops):
        stop = colors[index] if index < 2 else colors.new(position)
        stop.position = position
        stop.color = (*color, 1)
    tree.links.new(source, node.inputs["Fac"])
    return node.outputs["Color"]


def math_node(tree, operation, first, second):
    node = shader(tree, "ShaderNodeMath")
    node.operation = operation
    for value, socket in zip((first, second), node.inputs):
        if isinstance(value, (int, float)):
            socket.default_value = value
        else:
            tree.links.new(value, socket)
    return node.outputs[0]


def lighting(scene):
    world = bpy.data.worlds.new("Trade-wind sky")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    background = next(node for node in tree.nodes if node.type == "BACKGROUND")
    direction = shader(tree, "ShaderNodeTexCoord").outputs["Normal"]
    split = shader(tree, "ShaderNodeSeparateXYZ")
    tree.links.new(direction, split.inputs[0])
    height = math_node(tree, "MULTIPLY", split.outputs["Z"], -1)
    gradient = ramp(tree, height, [
        (0, (.75, .83, .86)), (1, (.039, .18, .49)), (.12, (.20, .47, .85)),
        (.45, (.067, .27, .75)),
    ])
    clouds = shader(tree, "ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 7
    clouds.inputs["Detail"].default_value = 4
    clouds.inputs["Roughness"].default_value = .56
    offset = shader(tree, "ShaderNodeVectorMath")
    offset.operation = "ADD"
    offset.inputs[1].default_value = (.4, .34, -.1)
    tree.links.new(direction, offset.inputs[0])
    scale = shader(tree, "ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (1, 1, 2.45)
    tree.links.new(offset.outputs[0], scale.inputs[0])
    tree.links.new(scale.outputs[0], clouds.inputs["Vector"])
    opacity = ramp(tree, clouds.outputs["Fac"], [(0.51, (0, 0, 0)), (.65, (1, 1, 1))])
    cloud_color = ramp(tree, clouds.outputs["Fac"], [
        (.49, (.52, .59, .74)), (.76, (2.1, 1.82, 1.47)), (.61, (1.08, 1.04, 1.02)),
    ])
    mixed = shader(tree, "ShaderNodeMixRGB")
    for slot, output in enumerate((opacity, gradient, cloud_color)):
        tree.links.new(output, mixed.inputs[slot])
    tree.links.new(mixed.outputs[0], background.inputs[0])
    background.inputs[1].default_value = .76

    sun = bpy.data.lights.new("sun", "SUN")
    source = bpy.data.objects.new("Late afternoon sun", sun)
    scene.collection.objects.link(source)
    source.rotation_euler = Vector((.61, -.54, .46)).to_track_quat("Z", "Y").to_euler()
    sun.color = (1, .829, .63)
    sun.energy = 3.45
    sun.angle = .058
    return background


def finishes():
    materials = {
        "field": ("#759e3b", .91, .32, 6),
        "mown": ("#83a642", .91, .28, 5),
        "tarmac": ("#42454a", .94, .29, 11),
        "apron": ("#a4977d", .83, .22, 7),
        "paint": ("#f0e9d4", .87, .16, 13),
        "yellow": ("#efae21", .67, .10, 12),
        "beacon-glass": ("#e5f4ff", .23, .15, 4),
        "signal-red": ("#da3a1e", .52, .12, 6),
        "beach-sand": ("#dec392", .93, .26, 12),
        "reef": ("#00b5a6", .24, .23, 5),
        "offshore": ("#096ca1", .28, .3, 8),
        "surf": ("#a7e9e6", .69, .34, 7),
        "lava": ("#383630", .94, .39, 4),
        "terminal-wall": ("#ebd5ad", .83, .16, 5),
        "cornice": ("#fff0ce", .64, .09, 5),
        "pantiles": ("#b7512a", .78, .26, 6),
        "tower-glazing": ("#284742", .25, .21, 4),
        "frame": ("#544135", .57, .14, 5),
        "lamp": ("#e4feef", .23, .09, 7),
        "jungle-a": ("#22633b", .88, .27, 4),
        "jungle-b": ("#418140", .88, .29, 5),
        "jungle-c": ("#76974b", .88, .22, 5),
        "ridge-near": ("#547547", .91, .28, 4),
        "ridge-mid": ("#658c84", .91, .27, 4),
        "ridge-far": ("#7898a5", .92, .22, 4),
        "grass-sun": ("#a4ad46", .88, .23, 4),
        "grass-deep": ("#577e39", .88, .23, 4),
        "flower-rose": ("#e8353e", .60, .1, 6),
        "flower-gold": ("#ffb63c", .58, .12, 6),
    }
    for name, (color, rough, vary, grain) in materials.items():
        material(name, color, rough=rough, vary=vary, grain=grain)
    for name, palette in (
        ("field", [(0.14, (.082, .13, .034)), (.85, (.37, .39, .073)), (.53, (.145, .245, .036))]),
        ("mown", [(0.13, (.14, .20, .046)), (.86, (.46, .51, .14)), (.52, (.225, .32, .064))]),
        ("offshore", [(0.29, (.007, .090, .19)), (.75, (.020, .29, .43))]),
        ("reef", [(0.26, (.010, .23, .26)), (.72, (.071, .48, .40))]),
        ("tarmac", [(0.18, (.044, .038, .035)), (.75, (.114, .109, .102)), (.49, (.075, .071, .067))]),
        ("ridge-near", [(0.21, (.041, .113, .055)), (.82, (.188, .233, .108)), (.54, (.083, .159, .060))]),
        ("ridge-mid", [(0.18, (.081, .143, .124)), (.83, (.202, .268, .198)), (.49, (.114, .190, .141))]),
        ("ridge-far", [(0.18, (.107, .187, .232)), (.82, (.256, .347, .375)), (.46, (.159, .243, .284))]),
    ):
        tree = MATERIALS[name].node_tree
        bsdf = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        coordinate = next(node for node in tree.nodes if node.type == "TEX_COORD").outputs["Object"]
        noise = shader(tree, "ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = .43 if name == "tarmac" else .14
        noise.inputs["Detail"].default_value = 3
        tree.links.new(coordinate, noise.inputs["Vector"])
        tree.links.new(ramp(tree, noise.outputs["Fac"], palette), bsdf.inputs["Base Color"])
        if name.startswith("ridge-"):
            weather = shader(tree, "ShaderNodeTexNoise")
            weather.inputs["Scale"].default_value = .77
            weather.inputs["Detail"].default_value = 3
            tree.links.new(coordinate, weather.inputs["Vector"])
            relief = shader(tree, "ShaderNodeBump")
            relief.inputs["Strength"].default_value = .40
            relief.inputs["Distance"].default_value = 1.05
            tree.links.new(weather.outputs["Fac"], relief.inputs["Height"])
            tree.links.new(relief.outputs[0], bsdf.inputs["Normal"])
        if name in {"offshore", "reef"}:
            bsdf.inputs["Specular IOR Level"].default_value = .35
            ripples = shader(tree, "ShaderNodeTexNoise")
            ripples.inputs["Scale"].default_value = 2.8
            ripples.inputs["Detail"].default_value = 1.5
            elongation = shader(tree, "ShaderNodeVectorMath")
            elongation.operation = "MULTIPLY"
            elongation.inputs[1].default_value = (.32, 1.5, 1)
            tree.links.new(coordinate, elongation.inputs[0])
            tree.links.new(elongation.outputs[0], ripples.inputs["Vector"])
            bump = shader(tree, "ShaderNodeBump")
            bump.inputs["Strength"].default_value = .26
            bump.inputs["Distance"].default_value = .083
            tree.links.new(ripples.outputs["Fac"], bump.inputs["Height"])
            tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])


def shoreline(x):
    return 44 + 5.0 * sin(x / 37) + 2.5 * sin(x / 11)


def lay_ground(grass, rng):
    m = Model()
    m.box("field", (-320, -350, -.8), (310, 33, -.012))
    for x in range(-315, 310, 3):
        a, b = shoreline(x), shoreline(x + 3)
        section = [(31, -.012), (0, -.012), (3.8, -.17), (6.8, -.72), (24, -.77), (61, -.79)]
        vertices = []
        for c, edge in ((x, a), (x + 3, b)):
            vertices.extend((c, edge + y if j else y, z) for j, (y, z) in enumerate(section))
        for j, mat in enumerate(("field", "beach-sand", "beach-sand", "reef", "offshore")):
            m.solid(mat, vertices, [(j, j + 6, j + 7, j + 1)])
    m.box("offshore", (-1500, 94, -.94), (1500, 1500, -.795))
    m.box("offshore", (308, -800, -.94), (1500, 102, -.795))
    m.box("offshore", (-1500, -800, -.94), (-315, 103, -.795))
    surface = "mown" if grass else "tarmac"
    width = 10 if grass else 11.5
    m.box(surface, (-157, -width, -.115), (157, width, .015))
    if not grass:
        for side in (-1, 1):
            y = side * (width - .68)
            m.box("paint", (-154, y - .095, .016), (154, y + .095, .023))
            for index in range(5):
                offset = side * (1.09 + 1.91 * index)
                for x in (-133, 133):
                    m.box("paint", (x - 5.4, offset - .49, .02), (x + 5.4, offset + .49, .028))
        for x in range(-112, 113, 14):
            m.box("paint", (x - 3.0, -.21, .017), (x + 3.0, .21, .023))
        for x in range(-156, 157, 13):
            m.box("apron", (x - .012, -width, .0149), (x + .012, width, .016))
    else:
        for x in range(-148, 149, 8):
            for side in (-1, 1):
                y = side * width + rng.uniform(-.22, .22)
                m.box("beach-sand", (x - 1.2, y - .117, .015), (x + 1.2, y + .117, .025))
    for x in range(-151, 152, 10):
        for side in (-1, 1):
            y = side * (width + .36)
            m.frustum("apron", (x, y), 0, .092, .22, .19, 10)
            m.frustum("frame", (x, y), .09, .31, .059, .061, 8)
            m.frustum("beacon-glass", (x, y), .29, .47, .103, .072, 10)
    for x0 in (-43, 30):
        m.box("apron", (x0, -48, -.08), (x0 + 8, -width, .013))
        m.box("yellow", (x0 + 3.95, -48, .015), (x0 + 4.05, -width, .022))
    m.box("apron", (-51, -66, -.08), (50, -42, .017))
    for x in range(-46, 51, 10):
        m.box("paint", (x - .062, -65, .018), (x + .062, -58, .023))
    for _ in range(440):
        x = rng.uniform(-265, 265)
        y = shoreline(x) + rng.uniform(-.5, 8)
        radius = rng.uniform(.13, 1.4) ** 1.75
        z = -.1 - max(0, y - shoreline(x)) * .087
        m.frustum("lava", (x, y), z - .47, z + radius * .47, radius, radius * .53,
                  rng.randrange(5, 8), smooth=False, turn=rng.random())
    for _ in range(950):
        x = rng.uniform(-315, 310)
        y = shoreline(x) + rng.uniform(3.4, 27)
        length = rng.uniform(.18, 2.0) * rng.uniform(.4, 1.5)
        z = -.70 if y - shoreline(x) <= 6.8 else -.766
        m.solid("surf", [(x - length, y, z), (x, y - .042, z), (x + length, y + .13, z),
                         (x - length * .33, y + .23, z)], [(0, 1, 2, 3)])
    return m.finish({})


def tiled_roof(model, x, y, half_x, half_y, base, rise):
    ridge = max(0, half_x - half_y)
    front = ((x - half_x, y + half_y, base), (x + half_x, y + half_y, base),
             (x + ridge, y, base + rise), (x - ridge, y, base + rise))
    back = ((x + half_x, y - half_y, base), (x - half_x, y - half_y, base),
            (x - ridge, y, base + rise), (x + ridge, y, base + rise))
    for a, b, c, d in (front, back):
        model.solid("pantiles", [a, b, c, d], [(0, 1, 2, 3)])
        va, vb, vc, vd = map(Vector, (a, b, c, d))
        for index in range(1, round(half_x * 5)):
            u = index / round(half_x * 5)
            model.beam("pantiles", va.lerp(vb, u), vd.lerp(vc, u), .12, depth=.065)
    for a, b, top in ((front[0], back[1], front[3]), (back[0], front[1], front[2])):
        model.solid("pantiles", [a, b, top], [(0, 1, 2)])
        va, vb, peak = map(Vector, (a, b, top))
        for index in range(1, round(half_y * 5)):
            model.beam("pantiles", va.lerp(vb, index / round(half_y * 5)), peak, .11, depth=.065)


def architecture(grass):
    m = Model()
    x, y = (-24, -48) if grass else (-6, -49)
    m.box("terminal-wall", (x - 19, y - 11, .02), (x + 17, y + 1.7, 6.7))
    m.box("cornice", (x - 19.3, y - 11.4, 6.3), (x + 17.3, y + 2.1, 6.76))
    tiled_roof(m, x - 1, y - 4.6, 18.7, 7.0, 6.75, 4.65)
    for j in range(-3, 4):
        u = x + 4.65 * j
        m.box("frame", (u - 1.03, y + 1.69, .19), (u + 1.03, y + 1.85, 3.94))
        m.box("tower-glazing", (u - .94, y + 1.84, .45), (u + .94, y + 1.93, 3.81))
        m.box("cornice", (u - .055, y + 1.92, .39), (u + .055, y + 2.02, 3.89))
        m.box("cornice", (u - 1.18, y + 1.7, 3.57), (u + 1.18, y + 2.07, 3.77))
        m.box("tower-glazing", (u - .79, y - 11.11, 1.02), (u + .79, y - 10.98, 4.02))
        m.box("cornice", (u - .90, y - 11.19, .89), (u + .90, y - 10.98, 1.07))
        m.box("cornice", (u - .91, y - 11.19, 4.00), (u + .91, y - 10.98, 4.18))
        m.box("cornice", (u - .052, y - 11.16, 1.01), (u + .052, y - 10.98, 4.02))
        m.frustum("terminal-wall", (u + 1.62, y + 4.67), .03, 3.78, .30, .24, 16)
        m.frustum("cornice", (u + 1.62, y + 4.67), 3.66, 3.88, .35, .36, 12)
    m.box("cornice", (x - 18.3, y + 1.9, 3.79), (x + 17.0, y + 5.1, 4.19))
    tiled_roof(m, x - .66, y + 3.1, 18.25, 2.49, 4.18, 1.25)
    x += 13
    m.box("terminal-wall", (x - 2.7, y - 2.5, 2), (x + 2.7, y + 2.9, 15.9))
    for z, half in ((8.9, 2.79), (14.9, 2.9), (15.75, 3.15), (18.8, 3.53)):
        m.box("cornice", (x - half, y - half + .2, z), (x + half, y + half + .2, z + .23))
    for u in (-1.45, 0, 1.45):
        m.box("tower-glazing", (x + u - .35, y + 2.82, 10.1), (x + u + .35, y + 2.97, 14.25))
        m.box("cornice", (x + u - .46, y + 2.9, 9.93), (x + u + .46, y + 3.09, 10.13))
        m.box("tower-glazing", (x + u - .35, y - 2.61, 10.1), (x + u + .35, y - 2.48, 14.25))
        m.box("cornice", (x + u - .46, y - 2.71, 9.93), (x + u + .46, y - 2.48, 10.13))
    m.frustum("cornice", (x, y + .2), 15.98, 16.68, 3.18, 3.71, 8, smooth=False, turn=pi / 8)
    m.frustum("tower-glazing", (x, y + .2), 16.62, 18.9, 3.52, 3.82, 8, smooth=False, turn=pi / 8)
    for j in range(8):
        a = (j + .5) * tau / 8
        m.beam("frame", (x + 3.55 * cos(a), y + .2 + 3.55 * sin(a), 16.6),
               (x + 3.86 * cos(a), y + .2 + 3.86 * sin(a), 18.92), .113)
    tiled_roof(m, x, y + .2, 4.1, 4.1, 18.93, 2.65)
    m.beam("frame", (x, y + .2, 21.03), (x, y + .2, 23.5), .081)
    m.beam("frame", (x - .46, y + .20, 22.8), (x + .46, y + .20, 22.8), .062)
    m.frustum("signal-red", (x, y + .2), 23.48, 23.66, .115, .098, 12)
    for x, y in ((-48, -81), (47, -73), (76, -66)):
        half = 9.5
        m.box("terminal-wall", (x - half, y - 6, 0), (x + half, y + 6, 6))
        tiled_roof(m, x, y, 10.2, 6.4, 6, 2.4)
        m.box("tower-glazing", (x - 7.8, y + 6, .16), (x + 7.8, y + 6.1, 4.9))
        for dx in range(-7, 8, 2):
            m.box("frame", (x + dx, y + 6.06, .15), (x + dx + .14, y + 6.22, 4.96))
    x, y = 38, -25
    m.beam("frame", (x, y, 0), (x, y, 9.5), .17)
    m.frustum("yellow", (x, y), 0, .5, .21, .2, 12)
    m.finish({"cornice": .058, "terminal-wall": .059, "frame": .028})
    sock_mesh = bpy.data.meshes.new("Windsock mesh")
    count = 20
    vertices = [(0, 0, 0)] * (count * 11)
    faces = [(j * count + k, j * count + (k + 1) % count, (j + 1) * count + (k + 1) % count,
              (j + 1) * count + k) for j in range(10) for k in range(count)]
    sock_mesh.from_pydata(vertices, [], faces)
    sock_mesh.materials.append(MATERIALS["signal-red"])
    sock_mesh.materials.append(MATERIALS["paint"])
    for poly in sock_mesh.polygons:
        poly.material_index = (poly.index // (count * 2)) % 2
        poly.use_smooth = True
    sock = bpy.data.objects.new("Windsock", sock_mesh)
    bpy.context.scene.collection.objects.link(sock)
    sock.location = (x + .10, y, 9.4)

    def sample(q):
        phase = q * 13
        sock.rotation_euler.z = .49 + .07 * sin(phase * .7)
        for index, vertex in enumerate(sock_mesh.vertices):
            j, k = divmod(index, count)
            t, a = j / 10, k * tau / count
            radius = .46 * (1 - .73 * t)
            vertex.co = (3.8 * t, radius * cos(a) + .13 * t * sin(phase - 5 * t),
                         radius * sin(a) - .9 * t * t + .15 * t * sin(phase * 1.2 - 6 * t))
        sock_mesh.update()
    return sample


def sailboats():
    boats = []
    for x, y, scale, color in ((18, 85, 1, "paint"), (-104, 109, .85, "cornice"), (87, 94, .78, "yellow")):
        body = Model()
        hull = [(1.90, 0), (1.29, .43), (.12, .57), (-1.28, .47), (-1.65, .31),
                (-1.65, -.31), (-1.28, -.47), (.12, -.57), (1.29, -.43)]
        body.prism("cornice", hull, -.13, .41)
        body.prism("signal-red", hull, .31, .35)
        body.beam("frame", (.22, 0, .35), (.11, 0, 4.7), .054)
        body.solid(color, [(.13, 0, 4.6), (.24, 0, .66), (-1.59, 0, .66), (-1.02, .33, 2.17)],
                   [(0, 1, 3), (1, 2, 3), (0, 3, 2)], smooth=True)
        body.solid("paint", [(.09, 0, 3.86), (1.67, 0, .69), (.41, .21, .66), (.61, .30, 1.54)],
                   [(0, 1, 3), (1, 2, 3), (0, 3, 2)], smooth=True)
        boat = empty("Offshore sailboat")
        boat.scale = (scale,) * 3
        attach(body.finish({}), boat)
        boats.append((boat, x, y))

    def sample(q):
        for index, (boat, x, y) in enumerate(boats):
            phase = index * 1.4 + q * tau
            boat.location = (x + q * (4 - index), y + q * 3.2, -.79 + .078 * sin(phase))
            boat.rotation_euler = (.11 * sin(phase), -.042 * cos(phase), .55 + .21 * index)
    return sample


def highlands(rng):
    model = Model()
    for mat, peaks, spread in (
        ("ridge-far", ((-365, 511, 59), (-269, 542, 72), (-156, 520, 109), (-101, 522, 94),
                       (30, 534, 91), (134, 524, 73), (265, 531, 64), (398, 509, 48)), 105),
        ("ridge-mid", ((-355, 329, 42), (-286, 351, 64), (-203, 332, 83), (-150, 349, 88), (-103, 373, 76),
                       (-45, 358, 57), (42, 330, 40), (131, 349, 55), (217, 335, 43), (290, 355, 41)), 75),
        ("ridge-near", ((-303, 186, 23), (-244, 194, 27), (-195, 197, 26), (-155, 212, 32), (-103, 219, 21),
                        (132, 211, 19), (172, 197, 24), (226, 210, 25), (275, 214, 16)), 49),
    ):
        x0 = min(p[0] for p in peaks) - spread * 2
        y0 = min(p[1] for p in peaks) - spread * 1.5
        dx, dy = 5.5, 4.1
        nx = int((max(p[0] for p in peaks) + spread * 2 - x0) / dx) + 1
        ny = int((max(p[1] for p in peaks) + spread * 1.5 - y0) / dy) + 1
        vertices = []
        for j in range(ny):
            y = y0 + j * dy
            for i in range(nx):
                x = x0 + i * dx
                heights = [z * exp(-((x - px) / spread) ** 2 - ((y - py) / (spread * .66)) ** 2)
                           for px, py, z in peaks]
                h = sum(height ** 3 for height in heights) ** (1 / 3)
                fine, folds, mass = noise_vector((x * .065, y * .076, .9))
                erosion = abs(noise_vector((x * .052 + .4, y * .041, 3.2))[1])
                h = (h - 9.6) * (1 + .33 * folds + .23 * mass - .31 * erosion) + min(4.1, h * .15) * fine
                if i in (0, nx - 1) or j in (0, ny - 1):
                    h = min(-3, h)
                vertices.append((x, y, h))
        faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
                 for j in range(ny - 1) for i in range(nx - 1)]
        model.solid(mat, vertices, faces, smooth=True)
    for _ in range(144):
        x = rng.uniform(-280, 280)
        y = rng.uniform(-164, -91)
        radius = rng.uniform(2.4, 9.2)
        z = rng.uniform(1.1, 4.7)
        ellipsoid(model, rng.choice(("jungle-a", "jungle-b", "jungle-c")), (x, y, z),
               (radius, radius * rng.uniform(.69, 1.03), radius * .74))
    return model.finish({})


def growth(grass, rng):
    model = Model()
    specimens = []
    for variation in range(4):
        palm_model = Model()
        palm(palm_model, rng, Vector((0, 0, 0)), 13, -.24 + .13 * variation, 5 + .27 * variation, False)
        for key in ("husk", "coconut"):
            mesh, _ = palm_model.parts[key]
            bmesh.ops.delete(mesh, geom=[vertex for vertex in mesh.verts if vertex.co.z > 8], context="VERTS")
        specimens.append(palm_model.finish({}))
    sites = (
        (2, -32, 13), (-25, -37, 12), (-39, -43, 12), (-54, -48, 14), (-23, -66, 16),
        (21, -57, 15), (31, -47, 12), (41, -38, 13), (53, -39, 13), (64, -29, 15),
        (-60, 28, 12), (-78, 36, 13), (-104, 31, 13), (-128, 38, 12), (113, 33, 13),
        (124, 39, 15), (137, 38, 13), (148, 39, 17), (112, -25, 14), (92, -39, 11),
        (37, -64, 12), (-67, -62, 15), (-89, -56, 13), (-75, -52, 15),
    )
    collection = bpy.context.scene.collection
    for index, (x, y, height) in enumerate(sites):
        variation = index % len(specimens)
        for name, specimen in specimens[variation].items():
            tree = specimen if index < len(specimens) else bpy.data.objects.new(f"Palm {index} {name}", specimen.data)
            if tree != specimen:
                collection.objects.link(tree)
            tree.location = (x, y, -.02)
            tree.rotation_euler.z = index * 2.39996
            tree.scale = (height / 13,) * 3
    for index in range(7400):
        x = rng.uniform(-168, 168)
        gap = rng.uniform(11.9, 41)
        y = gap if index % 2 else -gap
        if y > shoreline(x) - .5 or (-43 < x < -35 or 30 < x < 38) and y < 0:
            continue
        if grass and index % 3 == 0:
            y = rng.uniform(-9.4, 9.4)
        point = Vector((x, y, .025))
        vertices = []
        for blade in range(3):
            angle = rng.uniform(0, tau)
            side = Vector((cos(angle), sin(angle), 0)) * rng.uniform(.018, .059)
            lean = Vector((-side.y, side.x, 0)) * rng.uniform(1, 4)
            height = rng.uniform(.09, .31) if abs(y) > 12 else rng.uniform(.032, .095)
            vertices.extend((point - side, point + side, point + lean + Vector((0, 0, height))))
        model.solid("grass-sun" if index % 3 else "grass-deep", vertices, [(0, 1, 2), (3, 4, 5), (6, 7, 8)])
    for x, y in ((55, -18), (48, -28), (38, -33), (-25, -37), (-38, -45), (17, -41), (-57, -43)):
        for _ in range(12):
            ox, oy = x + rng.uniform(-2, 2), y + rng.uniform(-1.8, 1.8)
            z = rng.uniform(.5, 1.4)
            stem = Vector((ox, oy, z))
            model.beam("jungle-b", (ox, oy, 0), stem, .048)
            for j in range(4):
                a = j * tau / 4 + rng.random()
                arm = Vector((cos(a), sin(a), .22))
                leaf = stem + arm * .81
                side = Vector((-arm.y, arm.x, 0)) * .19
                mid = stem.lerp(leaf, .57)
                model.solid("jungle-c", [stem, mid - side, mid + Vector((0, 0, .13)), mid + side, leaf],
                            [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)])
            for j in range(5):
                a = j * tau / 5
                ellipsoid(model, "flower-rose", (ox + cos(a) * .19, oy + sin(a) * .19, z + .13),
                       (.17, .17, .068))
            ellipsoid(model, "flower-gold", stem + Vector((0, 0, .20)), (.11, .11, .11))
    return model.finish({})


@cache
def ellipsoid_geometry():
    mesh = bmesh.new()
    bmesh.ops.create_icosphere(mesh, subdivisions=2, radius=1)
    mesh.verts.index_update()
    points = [vertex.co.copy() for vertex in mesh.verts]
    faces = [tuple(vertex.index for vertex in face.verts) for face in mesh.faces]
    mesh.free()
    return points, faces


def ellipsoid(model, mat, center, axes):
    points, faces = ellipsoid_geometry()
    transform = Matrix.Translation(center) @ Matrix.Diagonal((*axes, 1))
    model.solid(mat, points, faces, transform, smooth=True)


def empty(name, parent=None, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


def attach(parts, parent):
    for obj in parts.values():
        obj.parent = parent


def propeller_trail():
    mat = bpy.data.materials.new("Propeller exposure")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    weight = shader(tree, "ShaderNodeAttribute")
    weight.attribute_name = "exposure"
    alpha = shader(tree, "ShaderNodeMixShader")
    transparent = shader(tree, "ShaderNodeBsdfTransparent")
    blade = shader(tree, "ShaderNodeBsdfDiffuse")
    blade.inputs[0].default_value = (.19, .17, .12, 1)
    out = shader(tree, "ShaderNodeOutputMaterial")
    for index, output in enumerate((weight.outputs["Fac"], transparent.outputs[0], blade.outputs[0])):
        tree.links.new(output, alpha.inputs[index])
    tree.links.new(alpha.outputs[0], out.inputs["Surface"])
    meshes = []
    for side in (-1, 1):
        mesh = bpy.data.meshes.new("Propeller sweep")
        vertices = []
        intensity = []
        faces = []
        for blade in range(3):
            for j in range(19):
                t = j / 18
                a = blade * tau / 3 - side * t * 1.62
                for r in (.19, .43, 1.60, 1.77):
                    vertices.append((.036, -r * sin(a), r * cos(a)))
                    intensity.append(.21 * (1 - t) ** 1.55 if r in (.43, 1.60) else 0)
            for j in range(18):
                for k in range(3):
                    n = blade * 76 + j * 4 + k
                    faces.append((n, n + 1, n + 5, n + 4))
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(mat)
        attr = mesh.attributes.new("exposure", "FLOAT", "POINT")
        attr.data.foreach_set("value", intensity)
        meshes.append(mesh)
    return meshes


def runway_dust():
    model = Model()
    material("airfield-dust", "#c2aa71")
    mat = MATERIALS["airfield-dust"]
    tree = mat.node_tree
    tree.nodes.clear()
    coord = shader(tree, "ShaderNodeTexCoord")
    distance = shader(tree, "ShaderNodeVectorMath")
    distance.operation = "DISTANCE"
    distance.inputs[1].default_value = (.5, .5, .5)
    tree.links.new(coord.outputs["Generated"], distance.inputs[0])
    envelope = math_node(tree, "MAXIMUM", 0, math_node(tree, "SUBTRACT", .49, distance.outputs["Value"]))
    noise = shader(tree, "ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.2
    noise.inputs["Detail"].default_value = 2
    tree.links.new(coord.outputs["Generated"], noise.inputs["Vector"])
    density = math_node(tree, "MULTIPLY", envelope, math_node(tree, "MULTIPLY", noise.outputs["Fac"], 3.25))
    volume = shader(tree, "ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (.68, .56, .34, 1)
    volume.inputs["Anisotropy"].default_value = .28
    tree.links.new(density, volume.inputs["Density"])
    tree.links.new(volume.outputs[0], shader(tree, "ShaderNodeOutputMaterial").inputs["Volume"])
    model.box("airfield-dust", (-1, -1, -1), (1, 1, 1))
    first = model.finish({})["airfield-dust"]
    collection = bpy.context.scene.collection
    puffs = [first]
    for index in range(1, 2):
        puff = bpy.data.objects.new(f"Wheel dust {index}", first.data)
        collection.objects.link(puff)
        puffs.append(puff)

    def sample(q):
        for index, puff in enumerate(puffs):
            t = q - .081
            puff.hide_render = t < .01 or t > .78
            puff.location = (-54 + 91 * t + 14 * t * t, (-1) ** index * 2.77, .35)
            puff.rotation_euler.z = (-1) ** index * .056
            size = smooth(.01, .15, q) * (1 - .98 * smooth(.69, .86, q))
            puff.scale = (6.9 * size, 1.43 * size, .89 * size)
    return sample


def airplane():
    paints()
    fleet_finish()
    aircraft_finish(bpy.context.scene)
    material("coral", "#13776f", rough=.32, metal=.24, vary=.06, grain=5)
    material("prop-tips", "#f3c14b", rough=.37, metal=.26, vary=.05, grain=7)
    root = empty("Island Airways twin")
    model = Model()
    aircraft(model, 0)
    for part in ("graphite", "coral", "sun", "machined"):
        mesh, _ = model.parts[part]
        cutoff = 5.83 if part == "coral" else 6.21
        bmesh.ops.delete(mesh, geom=[vertex for vertex in mesh.verts if vertex.co.x > cutoff], context="VERTS")
    rotors = []
    gear = []
    for y, trail in zip((-2.55, 2.55), propeller_trail(), strict=True):
        hub = Matrix.Translation((0, y, -.22)) @ Matrix.Rotation(pi / 2, 4, "Y")
        rings = ((-.76, .10), (-.54, .37), (.13, .50), (.76, .54), (1.43, .57), (1.72, .5), (1.8, .41))
        model.loft("coral", [[(r * cos(j * tau / 48), r * sin(j * tau / 48), x)
                              for j in range(48)] for x, r in rings], hub)
        for x, r in ((1.43, .576), (1.59, .55), (1.73, .50)):
            model.frustum("chrome", (0, 0), x, x + .05, r, r - .014, 40, hub)
        model.frustum("graphite", (0, 0), 1.74, 1.81, .415, .397, 40, hub)
        for j in range(9):
            model.beam("machined", (1.80, y, -.22),
                       (1.80, y + .39 * sin(j * tau / 9), -.22 + .39 * cos(j * tau / 9)), .061)
        rotor = empty("Propeller shaft", root, (1.89, y, -.22))
        props = Model()
        axis = Matrix.Rotation(pi / 2, 4, "Y")
        props.frustum("chrome", (0, 0), -.09, .37, .237, .025, 32, axis)
        for j in range(3):
            profile = axis @ Matrix.Rotation(j * tau / 3, 4, "Z")
            props.prism("graphite", [(.18, -.084), (.97, -.167), (1.60, -.11), (1.64, .115),
                                     (1.26, .151), (.51, .124), (.18, .091)], .008, .076, profile)
            props.prism("prop-tips", [(1.55, -.116), (1.71, -.100), (1.75, .066), (1.65, .129),
                                      (1.55, .137)], .005, .079, profile)
        attach(props.finish({"graphite": .022, "prop-tips": .024}), rotor)
        blur = bpy.data.objects.new("Propeller sweep", trail)
        bpy.context.scene.collection.objects.link(blur)
        blur.parent = rotor
        rotors.append(rotor)
        leg = empty("Main gear", root, (.08, y, -.49))
        details = Model()
        details.beam("machined", (.22, 0, .02), (0, 0, -.99), .127)
        details.beam("chrome", (-.44, 0, .13), (0, 0, -.79), .088)
        wheel(details, 0, .14 if y > 0 else -.14, -.97, .35)
        attach(details.finish({}), leg)
        gear.append(leg)
    nose_gear = empty("Nose gear", root, (4.16, 0, -.77))
    details = Model()
    details.beam("machined", (.14, 0, .10), (-.04, 0, -.72), .105)
    details.beam("chrome", (-.31, 0, .12), (-.02, 0, -.61), .075)
    wheel(details, -.04, .065, -.75, .30)
    attach(details.finish({}), nose_gear)
    gear.append(nose_gear)
    attach(model.finish({"panel": .009, "machined": .019}), root)
    return root, rotors, gear


def smooth(a, b, q):
    t = min(1, max(0, (q - a) / (b - a)))
    return t * t * (3 - 2 * t)


def setup(name):
    scene = bpy.context.scene
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .25
    MATERIALS.clear()
    if name not in {"grass_strip", "flyby", "airstrip_title"}:
        raise ValueError(f"Unknown airfield shot {name!r}")
    grass = name == "grass_strip"
    rng = Random(92571)
    background = lighting(scene)
    finishes()
    palm_materials()
    lay_ground(grass, rng)
    highlands(rng)
    growth(grass, rng)
    wind = architecture(grass)
    boats = sailboats()
    dust = runway_dust() if grass else None
    if grass:
        scene.cycles.volume_step_rate = 3
        scene.cycles.volume_max_steps = 48
    plane, rotors, gear = airplane()
    background.inputs[1].default_value = .76
    camera = bpy.data.cameras.new("Airfield camera")
    camera.clip_start = .2
    camera.clip_end = 1900
    view = bpy.data.objects.new("Airfield camera", camera)
    scene.collection.objects.link(view)
    scene.camera = view

    def sample(q):
        wind(q)
        boats(q)
        if dust is not None:
            dust(q)
        if grass:
            x = -54 + 91 * q + 14 * q * q
            z = 1.845 + 12 * smooth(.65, 1, q) + .035 * sin(q * 68)
            plane.location = (x, 0, z)
            plane.rotation_euler = (.016 * sin(12 * q), -.13 * smooth(.59, .86, q), .013 * sin(q * 11))
            view.location = (-31 + 81 * q, -25 + 3 * q, 3.0 + 4.0 * smooth(.55, 1, q))
            target = (x + 2.7, 1, 4.35 + .84 * (z - 1.845))
            camera.lens = 37 - q * 6
            retraction = smooth(.86, 1, q)
            duration = 5.5
        elif name == "flyby":
            x = -145 + 258 * q
            z = 7 + 6 * q + 16 * smooth(.66, 1, q)
            y = 3.4 + 11 * smooth(.61, 1, q)
            plane.location = (x, y, z)
            plane.rotation_euler = (.09 - .37 * smooth(.42, .78, q), -.04 - .14 * smooth(.65, 1, q),
                                    .08 + .23 * smooth(.57, 1, q))
            view.location = (-31 + 23 * q, -28 + 5 * q, 3.4 + .61 * q)
            lead = 11 * (1 - smooth(.19, .42, q)) + .85
            target = (x + lead, y, z * .81)
            camera.lens = 39 - 8 * smooth(.20, .55, q) + 5 * smooth(.64, 1, q)
            retraction = 1
            duration = 7.5
        else:
            x = 88 - 222 * q
            z = 16 + 18 * q
            plane.location = (x, -7 + 33 * q, z + 4 * sin(pi * q))
            plane.rotation_euler = (.18 - .27 * q, -.084, pi - .16)
            view.location = (15 + 6 * q, -95 + 3 * q, 16.0 + 3.3 * q)
            target = (3 + 3 * q, 38, 11 + 1.5 * q)
            camera.lens = 36
            retraction = 1
            duration = 8
        for index, propeller in enumerate(rotors):
            propeller.rotation_euler.x = (1 - 2 * index) * (q * duration * tau * 17.3 + .51 * index)
        for index, leg in enumerate(gear):
            leg.rotation_euler.y = (1.24 if index != 2 else 1.57) * retraction
            for obj in leg.children:
                obj.hide_render = retraction >= .985
        view.rotation_euler = (Vector(target) - view.location).to_track_quat("-Z", "Y").to_euler()
    return sample
