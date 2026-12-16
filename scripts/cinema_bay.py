"""Build the island and sailing shots for the opening films."""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random

import bpy
from mathutils import Vector
from mathutils.noise import fractal


def mesh(name, vertices, faces, mats=(), indices=None, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    for material in mats:
        data.materials.append(material)
    for face in data.polygons:
        face.use_smooth = smooth
        if indices is not None:
            face.material_index = indices[face.index]
    return obj


def material(name, color, roughness=.72, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat, mat.node_tree, bsdf


def ramp(nodes, colors):
    node = nodes.new("ShaderNodeValToRGB")
    stops = node.color_ramp.elements
    for i, (position, color) in enumerate(colors):
        el = stops[i] if i < 2 else stops.new(position)
        el.position = position
        el.color = (*color, 1)
    return node


def noise(tree, vector, scale, detail=3):
    node = tree.nodes.new("ShaderNodeTexNoise")
    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    tree.links.new(vector, node.inputs["Vector"])
    return node


def op(tree, name, left, right=0):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = name
    for i, value in enumerate((left, right)):
        if isinstance(value, (int, float)):
            node.inputs[i].default_value = value
        else:
            tree.links.new(value, node.inputs[i])
    return node.outputs[0]


def terrain_material():
    mat, tree, bsdf = material("Sand, rainforest and volcanic rock", (.18, .28, .046))
    pos = tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    n = noise(tree, pos, .42, 5)
    coarse = noise(tree, pos, .087, 3)
    canopy = ramp(tree.nodes, [
        (.25, (.020, .059, .015)), (.40, (.041, .102, .021)),
        (.51, (.078, .160, .035)), (.64, (.132, .219, .044)),
        (.78, (.23, .288, .07)),
    ])
    tree.links.new(coarse.outputs[0], canopy.inputs[0])
    xyz = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(pos, xyz.inputs[0])
    ash = ramp(tree.nodes, [(.3, (.069, .077, .037)), (.72, (.23, .225, .144))])
    tree.links.new(n.outputs[0], ash.inputs[0])
    slope = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["True Normal"], slope.inputs[0])
    cliff = tree.nodes.new("ShaderNodeMapRange")
    tree.links.new(slope.outputs["Z"], cliff.inputs["Value"])
    cliff.inputs["From Min"].default_value = .16
    cliff.inputs["From Max"].default_value = .52
    forest = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(cliff.outputs[0], forest.inputs[0])
    tree.links.new(ash.outputs[0], forest.inputs[1])
    tree.links.new(canopy.outputs[0], forest.inputs[2])
    altitude = op(tree, "ADD", xyz.outputs["Z"], op(tree, "MULTIPLY", n.outputs[0], 1.25))
    band = tree.nodes.new("ShaderNodeMapRange")
    tree.links.new(altitude, band.inputs[0])
    band.inputs["From Min"].default_value = .93
    band.inputs["From Max"].default_value = 1.72
    mix = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(band.outputs[0], mix.inputs[0])
    beach = ramp(tree.nodes, [
        (0, (.37, .23, .104)), (.99, (.79, .61, .32)),
    ])
    tree.links.new(op(tree, "MULTIPLY", altitude, 1.2), beach.inputs[0])
    tree.links.new(beach.outputs[0], mix.inputs[1])
    tree.links.new(forest.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .45
    bump.inputs["Distance"].default_value = .098
    tree.links.new(n.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def radius(angle):
    south = max(0, -sin(angle))
    return (1 + .10 * sin(angle * 3 + 1.4) + .085 * cos(angle * 5 - .7)
            + .055 * sin(angle * 9) + .07 * south * cos(4 * angle + .6))


def shore(x, y):
    angle = atan2(y / 73, x / 123)
    return hypot(x / 123, y / 73) / radius(angle)


def relief(x, y):
    r = shore(x, y)
    if r > .96:
        return (1 - r) * 27 + .15 * sin(x * .25 + y * .42)
    # The folded ridge sits behind a gentler coastal shelf.
    hills = (
        (-84, 25, 31, 22, 34), (-47, 35, 22, 20, 54),
        (-23, 18, 20, 24, 63), (4, 35, 23, 17, 76),
        (25, 38, 24, 21, 41), (48, 21, 29, 19, 52),
        (67, 13, 21, 24, 36), (83, 28, 13, 14, 36),
    )
    crest = sum(h * exp(-((x - a) / rx) ** 2 - ((y - b) / ry) ** 2)
                for a, b, rx, ry, h in hills)
    lift = min(1, (.96 - r) * 4.4)
    foothill = max(0, (y + 50) / 121) * 9
    folds = fractal(Vector((x * .054, y * .054, 9.45)), .95, 2, 4)
    return 1.08 + lift * max(.3, crest * (.71 + .17 * folds) + foothill + folds * 2.1)


def grid(name, xs, ys, height, mat):
    vertices = [(x, y, height(x, y)) for y in ys for x in xs]
    row = len(xs)
    faces = [(a, a + 1, a + 1 + row, a + row)
             for j in range(len(ys) - 1) for i in range(row - 1) for a in [j * row + i]]
    return mesh(name, vertices, faces, (mat,), smooth=True)


def water():
    mat, tree, bsdf = material("Moving turquoise shallows", (.015, .258, .32), .24, .08)
    bsdf.inputs["Specular IOR Level"].default_value = .29
    marker = tree.nodes.new("ShaderNodeAttribute")
    marker.attribute_name = "Shore distance"
    geo = tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    tide = tree.nodes.new("ShaderNodeVectorMath")
    tide.operation = "ADD"
    tree.links.new(geo, tide.inputs[0])
    wave_pos = tide.outputs[0]
    ripples = noise(tree, wave_pos, .31, 2)
    shallow = ramp(tree.nodes, [
        (.065, (.069, .52, .378)), (.15, (.014, .32, .236)),
        (.30, (.008, .21, .205)), (.57, (.008, .115, .186)),
        (.98, (.005, .073, .15)),
    ])
    reef = noise(tree, geo, .08, 3)
    depth = op(tree, "ADD", marker.outputs["Fac"], op(tree, "MULTIPLY", reef.outputs[0], .176))
    tree.links.new(depth, shallow.inputs[0])
    foam = ramp(tree.nodes, [
        (.30, (.58, .81, .77)), (.8, (.95, .99, .96)),
    ])
    tree.links.new(ripples.outputs[0], foam.inputs[0])
    shore_dist = marker.outputs["Fac"]
    breaks = op(tree, "MULTIPLY", ripples.outputs[0], .018)
    surf_phase = tree.nodes.new("ShaderNodeValue")
    edge = op(tree, "ADD", op(tree, "ADD", shore_dist, breaks), surf_phase.outputs[0])
    pulse = op(tree, "SINE", op(tree, "MULTIPLY", edge, 490))
    crest = op(tree, "MAXIMUM", op(tree, "MULTIPLY", op(tree, "SUBTRACT", pulse, .39), 1.9), 0)
    envelope = op(tree, "MAXIMUM", op(tree, "SUBTRACT", 1, op(tree, "MULTIPLY", shore_dist, 14)), 0)
    flecks = op(tree, "MULTIPLY", op(tree, "MAXIMUM", op(tree, "SUBTRACT", ripples.outputs[0], .34), 0), 3)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(op(tree, "MULTIPLY", op(tree, "MULTIPLY", envelope, crest), flecks), mix.inputs[0])
    current = tree.nodes.new("ShaderNodeMixRGB")
    current.blend_type = "MULTIPLY"
    current.inputs[0].default_value = .33
    tree.links.new(shallow.outputs[0], current.inputs[1])
    tree.links.new(ripples.outputs[0], current.inputs[2])
    tree.links.new(current.outputs[0], mix.inputs[1])
    tree.links.new(foam.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .31
    bump.inputs["Strength"].default_value = .39
    height = op(tree, "ADD", ripples.outputs[0], op(tree, "MULTIPLY", noise(tree, wave_pos, 1.9, 2).outputs[0], .31))
    tree.links.new(height, bump.inputs["Height"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    xs = [-7500, -410, -292, -209] + list(range(-146, 147, 2)) + [209, 292, 410, 7500]
    sea = grid("Indian Ocean", xs, xs, lambda x, y: 0, mat)
    marker = sea.data.attributes.new("Shore distance", "FLOAT", "POINT")
    for vert, val in zip(sea.data.vertices, marker.data):
        val.value = max(0, min(1, (shore(*vert.co[:2]) - 1) * 1.45))
    return tide.inputs[1], surf_phase


def sky(scene):
    world = bpy.data.worlds.new("Trade-wind sky")
    scene.world = world
    world.use_nodes = True
    t = world.node_tree
    output = t.nodes.get("World Output")
    background = t.nodes.get("Background")
    background.inputs[1].default_value = .83
    geo = t.nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    xyz = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(geo, xyz.inputs[0])
    alt = op(t, "MULTIPLY", xyz.outputs["Z"], -1)
    gradient = ramp(t.nodes, [
        (0, (.64, .84, .93)), (.11, (.35, .69, .9)), (.44, (.093, .386, .75)), (.9, (.048, .225, .54)),
    ])
    t.links.new(alt, gradient.inputs[0])
    projection = t.nodes.new("ShaderNodeVectorMath")
    projection.operation = "SCALE"
    t.links.new(geo, projection.inputs[0])
    t.links.new(op(t, "DIVIDE", 1, op(t, "MAXIMUM", alt, .06)), projection.inputs["Scale"])
    clouds = noise(t, projection.outputs[0], .68, 5)
    mask = ramp(t.nodes, [
        (.48, (0, 0, 0)), (.61, (.89, .89, .89)), (.72, (1, 1, 1)),
    ])
    t.links.new(clouds.outputs[0], mask.inputs[0])
    tint = ramp(t.nodes, [
        (.49, (.49, .63, .75)), (.57, (.82, .88, .95)), (.66, (1.25, 1.27, 1.24)),
    ])
    t.links.new(clouds.outputs[0], tint.inputs[0])
    mix = t.nodes.new("ShaderNodeMixRGB")
    t.links.new(mask.outputs[0], mix.inputs[0])
    t.links.new(gradient.outputs[0], mix.inputs[1])
    t.links.new(tint.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], background.inputs[0])
    # A separate diffuse environment keeps the backlit slopes legible.
    env = t.nodes.new("ShaderNodeBackground")
    env.inputs[0].default_value = (.61, .78, 1, 1)
    env.inputs[1].default_value = .50
    ray = t.nodes.new("ShaderNodeLightPath")
    switch = t.nodes.new("ShaderNodeMixShader")
    t.links.new(ray.outputs["Is Camera Ray"], switch.inputs[0])
    t.links.new(env.outputs[0], switch.inputs[1])
    t.links.new(background.outputs[0], switch.inputs[2])
    t.links.new(switch.outputs[0], output.inputs[0])
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.name = "Late afternoon sun"
    sun.data.energy = 3.65
    sun.data.angle = .045
    sun.data.color = (1, .88, .697)
    sun.rotation_euler = Vector((.55, .38, -.66)).to_track_quat("-Z", "Y").to_euler()


class Batch:
    def __init__(self, mats):
        self.mats = mats
        self.verts = []
        self.faces = []
        self.indices = []

    def add(self, vertices, faces, index):
        offset = len(self.verts)
        self.verts.extend(vertices)
        self.faces.extend(tuple(offset + i for i in face) for face in faces)
        self.indices.extend([index] * len(faces))

    def box(self, x, y, z, dx, dy, dz, index):
        verts = [(x + sx * dx / 2, y + sy * dy / 2, z + sz * dz)
                 for sz in (0, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.add(verts, ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                         (2, 3, 7, 6), (3, 0, 4, 7)), index)

    def ball(self, x, y, z, sx, sy, sz, index, sides=7):
        rings = ((-.80, .58), (-.13, 1), (.57, .78))
        verts = [(x + sx * s * cos(tau * (j + .31 * k) / sides),
                  y + sy * s * sin(tau * (j + .31 * k) / sides), z + sz * h)
                 for k, (h, s) in enumerate(rings) for j in range(sides)]
        verts += [(x, y, z - sz), (x, y, z + sz)]
        faces = []
        for j in range(sides):
            n = (j + 1) % sides
            faces.extend(((j, 3 * sides, n), (j, n, n + sides, j + sides),
                          (j + sides, n + sides, n + 2 * sides, j + 2 * sides),
                          (j + 2 * sides, n + 2 * sides, 3 * sides + 1)))
        self.add(verts, faces, index)

    def finish(self, name, smooth=False):
        return mesh(name, self.verts, self.faces, self.mats, self.indices, smooth)


def offshore(rng):
    """Give the horizon depth with a few outer islands and shoreline boulders."""
    palette = [material(name, color)[0] for name, color in (
        ("Salt-worn basalt", (.184, .158, .103)),
        ("Wet basalt", (.089, .091, .069)),
    )]
    rocks = Batch(palette)
    for angle in (-2.99, -2.76, -2.11, -.73, -.25, .21):
        for _ in range(18):
            a = angle + rng.uniform(-.052, .052)
            x = cos(a) * 123 * radius(a)
            y = sin(a) * 73 * radius(a)
            x += rng.uniform(-2.4, 2.4)
            y += rng.uniform(-2.4, 2.4)
            size = rng.uniform(.31, 1.25)
            rocks.ball(x, y, max(-.55, relief(x,y)-.38), size,
                       size*rng.uniform(.75,1.1), size*.69, rng.randrange(2))
    rocks.finish("Basalt shelves")

    for i, (cx, cy, w, d, h) in enumerate((
            (-341, 370, 105, 52, 31), (-210, 461, 69, 37, 17),
            (175, 470, 75, 28, 26), (292, 540, 138, 59, 34),
            (492, 705, 117, 51, 37))):
        distant = material("Haze over distant land", (.113+.013*i, .199+.016*i, .205+.019*i))[0]

        def profile(x, y, *, cx=cx, cy=cy, w=w, d=d, h=h):
            u, v = (x-cx)/w, (y-cy)/d
            r = hypot(u, v)
            grain = fractal(Vector((x*.037,y*.037,31)), .8, 2, 3)
            ridge = .65 + .27 * cos(5*u+v*3) + .19 * sin(11*u-3*v)
            return (1-r) * h * (ridge + grain * .24) - 2.2

        grid("Outer island", [cx+w*j/16 for j in range(-18,19)],
             [cy+d*j/12 for j in range(-14,15)], profile, distant)


def foliage(rng):
    mats = [material(name, color)[0] for name, color in (
        ("Forest shadows", (.035, .102, .025)), ("Breadfruit", (.082, .206, .033)),
        ("Ironwood", (.052, .15, .037)), ("Flowering canopy", (.174, .255, .038)),
        ("Sunlit fronds", (.14, .288, .033)), ("Palm frond shadows", (.049, .159, .024)),
        ("Palm bark", (.229, .152, .082)),
    )]
    forest = Batch(mats)
    for _ in range(14800):
        x, y = rng.uniform(-135, 135), rng.uniform(-73, 79)
        if shore(x, y) > .923:
            continue
        z = relief(x, y)
        if y < -23 and -100 < x < 116 and z < 6.3:
            continue
        incline = hypot(relief(x + .65, y) - z, relief(x, y + .65) - z)
        if incline > 1.62 and rng.random() < .70:
            continue
        s = rng.uniform(.39, 1.44) * (1.17 if z < 30 else .64)
        forest.ball(x, y, z + s * .73, s, s * .87, s * .89, rng.randrange(4))
        if rng.random() < .46:
            forest.ball(x + s * .48, y - s * .43, z + s * .51,
                        s * .72, s * .71, s * .67, rng.randrange(4))
    forest.finish("Forest canopy", True)
    palms = Batch(mats)
    for _ in range(2400):
        x, y = rng.uniform(-124, 128), rng.uniform(-71, -16)
        z = relief(x, y)
        if not (1.10 < z < 3.6 and .72 < shore(x, y) < .958):
            continue
        h = rng.uniform(1.25, 2.7)
        drift_x, drift_y = rng.uniform(-.4, .4), rng.uniform(-.4, .4)
        verts = [(x + drift_x * j*j/16 + (.105 - j*.014)*cos(k*tau/5),
                  y + drift_y * j*j/16 + (.105 - j*.014)*sin(k*tau/5), z+j*h/4)
                 for j in range(5) for k in range(5)]
        palms.add(verts, [(j*5+k, j*5+(k+1)%5, (j+1)*5+(k+1)%5, (j+1)*5+k)
                          for j in range(4) for k in range(5)], 6)
        x += drift_x
        y += drift_y
        phase = rng.uniform(0, tau)
        for j in range(8):
            a = j * tau / 8 + phase
            length = h * rng.uniform(.39, .65)
            verts = []
            for k in range(6):
                q = k / 5
                span = (.033 + .125 * sin(pi*q)) * length * (1.0 if k % 2 else .68)
                base_x, base_y, base_z = x + cos(a)*length*q, y + sin(a)*length*q, z+h + length*(.55*q-.96*q*q)
                verts.extend(((base_x-span*sin(a), base_y+span*cos(a), base_z-.036),
                              (base_x, base_y, base_z+.043),
                              (base_x+span*sin(a), base_y-span*cos(a), base_z-.039)))
            palms.add(verts, [(3*k+m, 3*k+m+1, 3*k+m+4, 3*k+m+3)
                              for k in range(5) for m in range(2)], 4 + (j % 2))
    palms.finish("Palms along the beach", True)


def village(rng):
    mats = [material(name, color)[0] for name, color in (
        ("Shell white stucco", (.82, .72, .55)), ("Butter stucco", (.79, .45, .18)),
        ("Rose stucco", (.71, .267, .166)), ("Jade shutters", (.096, .34, .29)),
        ("Terracotta tile", (.53, .127, .055)), ("Crimson tile", (.315, .054, .034)),
        ("Pale masonry", (.72, .646, .47)), ("Blue glass", (.04, .124, .174)),
        ("Pool ceramic", (.024, .43, .55)), ("Pier timber", (.279, .173, .088)),
        ("Sun umbrella", (.88, .28, .091)),
    )]
    batch = Batch(mats)
    positions = []
    for cx, cy, floors, width in ((-58, -36, 5, 13), (-37, -36, 4, 12),
                                  (31, -39, 4, 12), (55, -38, 5, 15),
                                  (72, -32, 3, 10), (-76, -31, 3, 9)):
        positions.append((cx, cy, floors, width, 5.4))
    for _ in range(320):
        x, y = rng.uniform(-97, 111), rng.uniform(-52, -13)
        w, d = rng.uniform(2, 4.4), rng.uniform(2, 4.2)
        if (not 2.25 < relief(x, y) < 8 or shore(x, y) > .942
                or any(abs(x-a) < (w+b)/2+2 and abs(y-c) < (d+e)/2+2
                       for a, c, _, b, e in positions)):
            continue
        positions.append((x, y, rng.choice((1, 1, 1, 2, 2, 3)), w, d))
    for i, (x, y, floors, w, d) in enumerate(positions):
        z = min(relief(x + sx*w/2, y + sy*d/2) for sx in (-1,1) for sy in (-1,1)) - .1
        top = max(relief(x, y) + .45, z + floors*1.02)
        batch.box(x, y, z, w, d, top-z, i % 3)
        batch.box(x, y, top-.11, w+.24, d+.24, .19, 6)
        roof = (.39 if floors > 3 else .27)*d
        batch.add([(x-w*.54, y-d*.55, top), (x+w*.54, y-d*.55, top),
                   (x+w*.54, y+d*.55, top), (x-w*.54, y+d*.55, top),
                   (x-w*.36, y, top+roof), (x+w*.36, y, top+roof)],
                  ((0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)), 4 + i % 2)
        cols = max(2, int(w / 1.05))
        for level in range(floors):
            h = top - (level + .77)*1.01
            for col in range(cols):
                xx = x + w * ((col+.5)/cols-.5)
                for wall in (-1, 1):
                    batch.box(xx, y+wall*d*.504, h, .57, .043, .6, 3)
                    batch.box(xx, y+wall*d*.51, h+.07, .40, .049, .44, 7)
                if floors > 3:
                    batch.box(xx, y-d*.5-.28, h-.065, .69, .68, .09, 6)
                    batch.box(xx, y-d*.5-.61, h+.22, .68, .03, .055, 6)
        if floors > 3:
            py = y - d*.5 - 2.6
            pz = relief(x, py) + .27
            batch.box(x, py, pz-.25, w*.76, 3.35, .24, 6)
            batch.box(x, py, pz, w*.59, 2.18, .025, 8)
            for j in range(5):
                batch.ball(x + (j-2)*w*.135, py-1.38, pz+.49, .33, .33, .11, 10, 8)
    for px in (-70, 44):
        py = next(y for y in range(-24, -90, -1) if relief(px, y) < .32)
        for j in range(44):
            batch.box(px, py-j*.32, .56, 1.65, .317, .105, 9)
            if j % 7 == 0:
                for dx in (-.73, .73):
                    batch.box(px+dx, py-j*.32, -1, .18, .18, 1.9, 9)
        batch.box(px, py-14, .56, 6.1, 1.65, .11, 9)
    batch.finish("Terraced resort and piers")


def empty(name):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    return obj


def lines(name, strands, radius, mat, parent=None):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 1
    data.materials.append(mat)
    for strand in strands:
        line = data.splines.new("POLY")
        line.points.add(len(strand)-1)
        for point, coord in zip(line.points, strand):
            point.co = (*coord, 1)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    return obj


def wake(name, length, width, rng, mat):
    batch = Batch((mat,))
    for _ in range(480):
        q = rng.random()
        side = rng.choice((-1, 1))
        x = -length * q
        spread = width * (.24 + q * .72)
        y = side * spread * rng.uniform(.26 if q < .2 else .49, 1.1)
        h = .018 + rng.random() * .026
        sx = rng.uniform(.025, .39) * (1 + .4*q)
        sy = rng.uniform(.016, .10)
        batch.add(((x-sx, y-sy*.3, h), (x+sx, y-sy, h), (x+sx*.7, y+sy, h),
                   (x-sx*.63, y+sy*.49, h)), ((0, 1, 2, 3),), 0)
    obj = batch.finish(name)
    return obj


def yacht(label, accent, rng, wake_mat, large=True):
    root = empty(label)
    hull_mat = material(label+" enamel", (.85, .891, .85), .26)[0]
    stripe = material(label+" painted stripe", accent, .31)[0]
    deck = material("Oiled teak", (.49, .285, .122), .56)[0]
    spar = material("Brushed aluminium", (.40, .46, .48), .28, .56)[0]
    line_mat = material("Running rigging", (.32, .34, .31), .68)[0]
    glass = material("Cabin glazing", (.027, .091, .125), .17, .31)[0]
    canvas = material("Warm white sailcloth", (.88, .849, .716), .66)[0]
    cream = material("Sailcloth panels", (.745, .777, .711), .68)[0]
    rings = (
        (-3.8, .59, .68), (-3.2, .96, .67), (-1.6, 1.14, .64),
        (.3, 1.11, .64), (2, .82, .72), (3.2, .45, .91), (4.1, .035, 1.03),
    )
    offsets = ((-1, 0), (-.99, -.18), (-.94, -.24), (-.80, -.57), (-.48, -.93),
               (0, -1.03), (.48, -.93), (.80, -.57), (.94, -.24), (.99, -.18), (1, 0))
    verts = [(x, w*y, z+dz) for x,w,z in rings for y,dz in offsets]
    row = len(offsets)
    faces: list[tuple[int, ...]] = [(a+1, a+row+1, a+row, a) for i in range(len(rings)-1)
             for j in range(row-1) for a in [i*row+j]]
    ids = [int(j in (1, 8)) for _ in range(len(rings)-1) for j in range(row-1)]
    faces += [(0, *range(1,row)), tuple(reversed(range((len(rings)-1)*row,len(rings)*row)))]
    ids += [0, 0]
    for i in range(len(rings)-1):
        a = i * row
        faces.append((a, a+row, a+2*row-1, a+row-1))
        ids.append(2)
    mesh(label+" hull", verts, faces, (hull_mat, stripe, deck), ids).parent = root
    cabin = Batch((hull_mat, glass, stripe, deck))
    cabin.box(-.42, 0, .66, 2.63, 1.44, .34, 0)
    for i in range(4):
        for y in (-.727, .727):
            cabin.box(-1.28+i*.56, y, .767, .41, .024, .137, 1)
    cabin.box(-.42, 0, .985, 2.77, 1.5, .06, 0)
    cabin.box(-2.55, 0, .68, 1.2, 1.21, .055, 3)
    cabin.box(-2.85, 0, .70, .28, .23, .48, 0)
    cabin.box(-2.70, 0, 1.01, .03, .22, .13, 1)
    cabin.finish(label+" cabin").parent = root
    lines(label+" mast and boom", [[(.45, 0, .69), (.38, 0, 7.9)],
          [(.46, 0, 1.48), (-3.11, .14, 1.54)]], .052, spar, root)
    strands = [[(.39, 0, 7.86), (4, 0, 1.06)], [(.39, 0, 7.86), (-3.73, 0, .75)]]
    for side in (-1, 1):
        strands.append([(.40, 0, 6.45), (.52, side, .69)])
        rail = [(x, side*w*.97, z+.30) for x,w,z in rings]
        strands.extend([rail, [(x, y, z-.125) for x,y,z in rail]])
        strands.extend([(x,y,z-.30), (x,y,z)] for x,y,z in rail[1:-1])
    lines(label+" rigging and rails", strands, .017, line_mat, root)
    for title, top, tack, clew, belly in (
            ("mainsail", (.393, 0, 7.7), (.39, 0, 1.53), (-3.09,.12,1.66), .64),
            ("jib", (.51, 0, 6.88), (3.69,0,1.09), (.80,.34,1.42), .55)):
        vertices = []
        a, b, c = Vector(top), Vector(tack), Vector(clew)
        m, n = 17, 13
        for j in range(m+1):
            v = max(.002, j/m)
            for i in range(n+1):
                u = i/n
                p = a*(1-v) + (b*(1-u) + c*u)*v
                p.y += belly * sin(pi*u) * sin(pi*v*.83) + .055 * sin(pi*v) * u
                p.x += -.20 * sin(pi*v) * u*u
                vertices.append(p)
        faces = [(k, k+1, k+n+2, k+n+1) for j in range(m) for i in range(n)
                 for k in [j*(n+1)+i]]
        ids = [2 if ((title == "mainsail" and j in (13, 14))
                     or (title == "jib" and j == 15)) else int(j in (5, 9, 12))
               for j in range(m) for _ in range(n)]
        obj = mesh(label+" "+title, vertices, faces, (canvas, cream, stripe), ids, True)
        obj.parent = root
        solid = obj.modifiers.new("Woven edge", "SOLIDIFY")
        solid.thickness = .014
    if large:
        skin = material("Sunlit skin", (.51, .247, .127))[0]
        clothing = material("Skipper's navy shirt", (.027, .081, .178))[0]
        shorts = material("Khaki", (.66, .51, .28))[0]
        sailor = Batch((skin, clothing, shorts, hull_mat))
        sailor.ball(-2.48, -.43, 1.35, .14, .12, .25, 1)
        sailor.ball(-2.42, -.42, 1.68, .094, .094, .12, 0)
        sailor.ball(-2.41, -.42, 1.745, .135, .107, .056, 3)
        sailor.ball(-2.49, -.43, 1.10, .125, .105, .145, 2)
        sailor.finish("Skipper", True).parent = root
        lines("Skipper's arms", [[(-2.5,-.51,1.48),(-2.38,-.54,1.29),(-2.19,-.50,1.36)],
                               [(-2.5,-.35,1.48),(-2.34,-.33,1.30),(-2.17,-.33,1.38)]],
              .039, skin, root)
    return root, wake(label+" wake", 22, 3.7, rng, wake_mat)


def airplane():
    plane = empty("Island air service")
    body = material("Aircraft enamel", (.90, .88, .78), .25)[0]
    red = material("Coral red aircraft trim", (.61, .044, .025), .29)[0]
    window = material("Aircraft glazing", (.037, .079, .118), .17, .3)[0]
    prop = material("Propeller blades", (.054, .066, .068), .30, .57)[0]
    batch = Batch((body, red, window, prop))
    rings = ((-4.1,.08,.33),(-3.2,.21,.29),(-1.9,.52,.06),(-.6,.68,0),
             (1.25,.67,0),(2.1,.57,-.05),(2.64,.47,-.09),(2.93,.32,-.10))
    vertices = [(x,r*cos(tau*j/16),z+r*.95*sin(tau*j/16)) for x,r,z in rings for j in range(16)]
    for k in range(len(rings)-1):
        for j in range(16):
            a, b = k*16+j, k*16+(j+1)%16
            index = 1 if j in (0,7) else 2 if (k == 4 and j in range(1, 7)) else 0
            batch.add((vertices[a],vertices[b],vertices[b+16],vertices[a+16]), ((0,1,2,3),), index)
    for side in (-1, 1):
        for profile,w,pos,index in (((1.10,-1.35),6.4,(.08,-1.04),0),
                                    ((-2.7,-3.96),2.3,(-3.25,-4.02),1)):
            for lift in (-.10, .10):
                batch.add(((profile[0],0,.31+lift),(profile[1],0,.31+lift),
                           (pos[1],side*w,.48+lift),(pos[0],side*w,.48+lift)),
                          ((0,1,2,3),),index)
        for xx in (-.95,-.29,.37):
            batch.ball(xx,side*.631,.19,.24,.065,.132,2)
    batch.add(((-2.40,0,.36),(-4.06,0,.37),(-4.16,0,2.02),(-3.59,0,2.12)), ((0,1,2,3),),1)
    batch.ball(2.93,0,-.10,.31,.29,.28,1)
    batch.finish("Single-engine island aircraft", True).parent = plane
    rotor = empty("Turning propeller")
    rotor.parent = plane
    rotor.location = (3.16,0,-.1)
    blades = Batch((prop, red))
    blades.box(0,0,-1.24,.064,.105,2.48,0)
    blades.box(0,0,1.10,.066,.11,.14,1)
    blades.box(0,0,-1.24,.066,.11,.14,1)
    blades.finish("Two-blade airscrew").parent = rotor
    return plane, rotor


def setup(name):
    """Build the bay and return its normalized-time pose function."""
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    rng = Random(8725)
    terrain = terrain_material()
    grid("Volcanic island",
         [i * 1.15 for i in range(-131, 132)], [i * 1.15 for i in range(-89, 90)],
         relief, terrain)
    tide, surge = water()
    sky(scene)
    foliage(rng)
    village(rng)
    offshore(rng)
    wake_mat, _, foam = material("Aerated wake foam", (.64, .83, .80), .74)
    foam.inputs["Emission Color"].default_value = (.40, .70, .69, 1)
    foam.inputs["Emission Strength"].default_value = .14
    hero, trail = yacht("Coral cutter", (.52, .067, .036), rng, wake_mat)
    boats = []
    for j, (x,y,a,s) in enumerate(((-44,-90,.38,.59),(35,-89,-.48,.53),
                                  (87,-70,2.45,.56),(-100,-72,2.84,.47),
                                  (-16,-103,.32,.43),(63,-103,2.73,.43))):
        color = ((.025,.31,.47), (.54,.29,.047), (.038,.24,.17))[j%3]
        boat, foam_trail = yacht(f"Lagoon yacht {j+1}", color, rng, wake_mat, large=False)
        boat.scale = foam_trail.scale = (s, s, s)
        boats.append((boat, foam_trail, x, y, a))
    if name == "crossing":
        plane, propeller = airplane()
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.name = "Opening films camera"
    camera.data.clip_end = 10000
    camera.data.clip_start = .05
    camera.data.sensor_width = 36
    scene.camera = camera

    def position(obj, foam_trail, x, y, a, phase):
        obj.location = (x, y, .07 + .1*sin(phase))
        obj.rotation_euler = (.13 + .086*sin(phase*.81), .023*cos(phase*.93), a)
        foam_trail.location = (x-2.1*cos(a), y-2.1*sin(a), 0)
        foam_trail.rotation_euler = (0,0,a)

    def pose(q):
        ease = q*q*(3-2*q)
        tide.default_value = (.74*q, -1.1*q, .11*q)
        surge.outputs[0].default_value = -.039*q
        x, y, a = -35 + 21*q, -129 + 6*q, .31 + .16*q
        if name in ("estuary", "aerial", "crossing", "coastal_title"):
            x, y = -25+19*q, -107+8*q
        position(hero, trail, x, y, a, 8.7*q)
        for j, (boat, foam_trail, xx, yy, angle) in enumerate(boats):
            position(boat, foam_trail, xx+q*7*cos(angle), yy+q*7*sin(angle), angle, 8*q+j)
        if name == "sailing":
            loc = (x-12+6*ease, y-22+6*q, 6.6+3*ease)
            focus = (x+.9, y+2.5, 3.6)
            lens = 43
        elif name == "aerial":
            loc = (133-65*q, -294+62*q, 217-56*ease)
            focus = (7-12*q, -4, 22)
            lens = 39
        elif name == "coastal_title":
            loc = (-111+22*q, -224+15*q, 47+7*q)
            focus = (-74+10*q, -1, 35)
            lens = 34.5
        elif name == "crossing":
            loc = (-114+61*q, -229+30*q, 60-6*q)
            focus = (11+12*q, -20, 25)
            lens = 32
            plane.location = (73 - 206*q, -131+27*q, 40 + 6*sin(pi*q))
            plane.rotation_euler = (.18*sin(q*pi+.57), -.065*cos(q*pi), pi-.13)
            propeller.rotation_euler.x = 201*q
        else:
            loc = (-109+61*q, -293+50*q, 101-31*q)
            focus = (4+10*q, -6, 24)
            lens = 39
        camera.location = loc
        camera.rotation_euler = (Vector(focus)-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.lens = lens

    pose(0)
    return pose
