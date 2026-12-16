"""A late-afternoon tracking shot across the resort lagoon."""

import math
import random

import bpy
from mathutils import Vector
from mathutils.noise import noise_vector

TAU = math.tau


def mesh(name, vertices, faces, materials, material_indices=None, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    for material in materials:
        data.materials.append(material)
    for index, face in enumerate(data.polygons):
        face.use_smooth = smooth
        if material_indices is not None:
            face.material_index = material_indices[index]
    return obj


def material(name, color, roughness=.5, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    return mat, shader


def noise_input(mat, scale, colors, bump=.0, stretch=(1, 1, 1)):
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    shader = nodes.get('Principled BSDF')
    coordinates = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeVectorMath')
    mapping.operation = 'MULTIPLY'
    mapping.inputs[1].default_value = stretch
    link(coordinates.outputs['Object'], mapping.inputs[0])
    texture = nodes.new('ShaderNodeTexNoise')
    texture.inputs['Scale'].default_value = scale
    texture.inputs['Detail'].default_value = 3.2
    link(mapping.outputs[0], texture.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    for index, (level, color) in enumerate(colors):
        stops = ramp.color_ramp.elements
        stop = stops[index] if index < 2 else stops.new(level)
        stop.position = level
        stop.color = (*color, 1)
    link(texture.outputs['Fac'], ramp.inputs['Fac'])
    link(ramp.outputs[0], shader.inputs['Base Color'])
    if bump:
        relief = nodes.new('ShaderNodeBump')
        relief.inputs['Strength'].default_value = .38
        relief.inputs['Distance'].default_value = bump
        link(texture.outputs['Fac'], relief.inputs['Height'])
        link(relief.outputs[0], shader.inputs['Normal'])
    return ramp


def grid(name, nx, ny, point, materials, face_material=None):
    vertices = [point(i / nx, j / ny) for j in range(ny + 1) for i in range(nx + 1)]
    faces = []
    indices = []
    for j in range(ny):
        for i in range(nx):
            k = j * (nx + 1) + i
            faces.append((k, k + 1, k + nx + 2, k + nx + 1))
            if face_material:
                indices.append(face_material((i + .5) / nx, (j + .5) / ny))
    return mesh(name, vertices, faces, materials, indices if face_material else None, True)


def tube(name, points, radii, mat, sides=7, parent=None):
    vertices = []
    faces = []
    for i, (center, radius) in enumerate(zip(points, radii)):
        center = Vector(center)
        tangent = Vector(points[min(i + 1, len(points) - 1)]) - Vector(points[max(i - 1, 0)])
        tangent.normalize()
        reference = Vector((0, 1, 0)) if abs(tangent.y) < .9 else Vector((1, 0, 0))
        u = tangent.cross(reference).normalized()
        v = tangent.cross(u)
        for j in range(sides):
            angle = TAU * j / sides
            vertices.append(center + radius * (u * math.cos(angle) + v * math.sin(angle)))
    for i in range(len(points) - 1):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.extend((tuple(range(sides - 1, -1, -1)), tuple(range(len(vertices) - sides, len(vertices)))))
    obj = mesh(name, vertices, faces, [mat], smooth=True)
    obj.parent = parent
    return obj


def box(name, position, dimensions, mat, parent=None, rotation=0):
    x, y, z = (size / 2 for size in dimensions)
    obj = mesh(name, [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
                      (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)],
               [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6),
                (3, 0, 4, 7), (4, 5, 6, 7)], [mat])
    obj.location = position
    obj.rotation_euler.z = rotation
    obj.parent = parent
    return obj


def sphere(name, position, scale, mat, parent=None):
    # Shared low-poly sphere topology keeps the landscape inexpensive to sample.
    vertices = [(0, 0, -1), (0, 0, 1)]
    faces = []
    for i in range(1, 6):
        pitch = -math.pi / 2 + math.pi * i / 6
        for j in range(10):
            yaw = TAU * j / 10
            vertices.append((math.cos(pitch) * math.cos(yaw),
                             math.cos(pitch) * math.sin(yaw), math.sin(pitch)))
    for j in range(10):
        next_j = (j + 1) % 10
        faces.append((0, 2 + next_j, 2 + j))
        for i in range(4):
            k = 2 + 10 * i
            faces.append((k + j, k + next_j, k + next_j + 10, k + j + 10))
        faces.append((42 + j, 42 + next_j, 1))
    obj = mesh(name, vertices, faces, [mat], smooth=True)
    obj.location = position
    obj.scale = scale
    obj.parent = parent
    return obj


def empty(name):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    return obj


def shore(y):
    return 5.7 + 3.1 * math.sin(y * .065) - .0018 * (y - 16) ** 2


def seabed(distance, y):
    return 0.225 * distance - .133 * max(0, distance - 2.1) + .018 * math.sin(y * .6) + .055 * math.sin(distance * 1.8 + y * .17)


def wave(x, y, phase):
    return (.028 * math.sin(x * 1.65 + y * 2.52 - phase) +
            .017 * math.sin(x * 3.4 - y * 1.85 + phase * .78) +
            .014 * math.sin(y * 4.7 + x * 6.45 - phase * 1.3))


def beach():
    sand, _ = material('Dune sand', (.70, .39, .13), .87)
    noise_input(sand, 7, [(.26, (.50, .255, .068)), (.72, (.89, .56, .24))], .03)
    wet_sand, wet_shader = material('Wet shoreline', (.37, .20, .08), .25)
    noise_input(wet_sand, 8, [(.25, (.32, .16, .06)), (.71, (.62, .37, .16))], .021)
    wet_shader.inputs['Coat Weight'].default_value = .25
    bottom, bed_shader = material('Sand visible through the shallows', (.51, .42, .21), .75)
    noise_input(bottom, 1.4, [(.24, (.20, .20, .12)), (.71, (.64, .54, .32))], .08)
    nodes = bottom.node_tree.nodes
    link = bottom.node_tree.links.new
    position = nodes.new('ShaderNodeTexCoord')
    diamonds = nodes.new('ShaderNodeTexVoronoi')
    diamonds.feature = 'DISTANCE_TO_EDGE'
    diamonds.inputs['Scale'].default_value = 2.8
    link(position.outputs['Object'], diamonds.inputs['Vector'])
    gleam = nodes.new('ShaderNodeValToRGB')
    gleam.color_ramp.elements[0].color = (.10, .38, .29, 1)
    gleam.color_ramp.elements[1].position = .069
    gleam.color_ramp.elements[1].color = (0, 0, 0, 1)
    link(diamonds.outputs['Distance'], gleam.inputs[0])
    link(gleam.outputs[0], bed_shader.inputs['Emission Color'])
    bed_shader.inputs['Emission Strength'].default_value = 1.9
    grid('Continuous sloping beach', 141, 138,
         lambda u, v: (shore(-34 + 142 * v) + (dist := -40 + 67 * u), y := -34 + 142 * v,
                       seabed(dist, y)),
         [bottom, wet_sand, sand],
         lambda u, v: 2 if -40 + 67 * u > 1.35 + .16 * math.sin(v * 33) else int(u > .591))
    return sand


def water():
    sea, shader = material('Turquoise lagoon', (.007, .20, .21), .13)
    shader.inputs['IOR'].default_value = 1.333
    shader.inputs['Transmission Weight'].default_value = .47
    shader.inputs['Specular IOR Level'].default_value = .54
    shader.inputs['Coat Weight'].default_value = .10
    sea_color = noise_input(sea, 1.2,
                [(.14, (.0016, .053, .072)), (.87, (.009, .27, .225))], .17, (.90, 1.45, 1))
    nodes = sea.node_tree.nodes
    links = sea.node_tree.links
    position = nodes.new('ShaderNodeNewGeometry')
    separate = nodes.new('ShaderNodeSeparateXYZ')
    links.new(position.outputs['Position'], separate.inputs[0])
    depth = nodes.new('ShaderNodeMapRange')
    depth.inputs['From Min'].default_value = -16
    depth.inputs['From Max'].default_value = 8
    depth.inputs['To Max'].default_value = .81
    links.new(separate.outputs['X'], depth.inputs[0])
    mix = nodes.new('ShaderNodeMixRGB')
    mix.inputs[2].default_value = (.016, .39, .225, 1)
    links.new(depth.outputs[0], mix.inputs[0])
    links.new(sea_color.outputs[0], mix.inputs[1])
    haze = nodes.new('ShaderNodeMapRange')
    haze.inputs['From Min'].default_value = 49
    haze.inputs['From Max'].default_value = 400
    links.new(separate.outputs['Y'], haze.inputs[0])
    distance_color = nodes.new('ShaderNodeMixRGB')
    distance_color.inputs[2].default_value = (.17,.30,.37,1)
    links.new(haze.outputs[0], distance_color.inputs[0])
    links.new(mix.outputs[0], distance_color.inputs[1])
    links.new(distance_color.outputs[0], shader.inputs['Base Color'])
    shader.inputs['Emission Color'].default_value = (.18,.29,.34,1)
    links.new(haze.outputs[0], shader.inputs['Emission Strength'])
    texture = nodes.new('ShaderNodeTexNoise')
    texture.inputs['Scale'].default_value = 5.7
    texture.inputs['Detail'].default_value = 3
    coord = next(n for n in nodes if n.type == 'TEX_COORD')
    links.new(coord.outputs['Object'], texture.inputs['Vector'])
    micro = nodes.new('ShaderNodeBump')
    micro.inputs['Strength'].default_value = .29
    micro.inputs['Distance'].default_value = .049
    links.new(texture.outputs['Fac'], micro.inputs['Height'])
    big_bump = next(n for n in nodes if n.type == 'BUMP' and n != micro)
    links.new(big_bump.outputs[0], micro.inputs['Normal'])
    links.new(micro.outputs[0], shader.inputs['Normal'])
    surface = grid('Lagoon surface', 150, 175,
                   lambda u, v: (-37 + 54 * u, -32 + 128 * v, 0), [sea])
    for x0,x1,y0,y1 in [(-2600,-37,-32,96), (17,2600,-32,96),
                         (-2600,2600,-2600,-32), (-2600,2600,96,2600)]:
        def outer_sea(u, v, *, x0=x0, x1=x1, y0=y0, y1=y1):
            return (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, 0)

        grid('Continuous outer sea', 1, 1, outer_sea, [sea])
    foam, foam_shader = material('Sea foam', (.68, .9, .85), .36)
    foam_shader.inputs['Emission Color'].default_value = (.34, .57, .49, 1)
    foam_shader.inputs['Emission Strength'].default_value = .16
    return surface, foam


def coast_foam(foam, rng):
    lace = foam.copy()
    lace.name = 'Broken swash and sea bubbles'
    nodes = lace.node_tree.nodes
    links = lace.node_tree.links
    shader = nodes.get('Principled BSDF')
    coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 9.1
    noise.inputs['Detail'].default_value = 3.8
    links.new(coord.outputs['Object'], noise.inputs[0])
    mask = nodes.new('ShaderNodeValToRGB')
    mask.color_ramp.elements[0].position = .40
    mask.color_ramp.elements[1].position = .68
    links.new(noise.outputs['Fac'], mask.inputs[0])
    links.new(mask.outputs[0], shader.inputs['Alpha'])
    pattern = [(rng.random(), rng.random() ** 2.6, rng.uniform(.3, 1.1))
               for _ in range(1500)]
    vertices = [(0, 0, 0)] * (6 * len(pattern))
    return mesh('Lace of foam on the shore', vertices,
                [tuple(range(i, i + 6)) for i in range(0, len(vertices), 6)], [lace]), pattern


def island(rng):
    rock, _ = material('Volcanic cliff', (.13, .118, .088), .86)
    noise_input(rock, 1.25, [(.25, (.047, .063, .053)), (.74, (.26, .208, .132))],
                .25, (1, 1, .27))
    forest, _ = material('Forested slopes', (.08, .13, .034), .83)
    noise_input(forest, 1.65, [(.23, (.023, .065, .036)), (.72, (.24, .29, .069))], .38)
    coast, _ = material('Resort terraces', (.32, .24, .102), .85)
    noise_input(coast, 2.1, [(.24, (.18, .172, .073)), (.71, (.53, .39, .20))], .13)
    peaks = [(-22, 111, 8, 9, 19), (-12, 105, 13, 10, 23), (1, 105, 20, 13, 18),
             (14, 113, 24, 14, 21), (26, 109, 18, 10, 18), (34, 100, 13, 10, 18),
             (25, 78, 6.4, 16, 10), (10, 79, 4.3, 13, 12), (-3, 84, 2.6, 14, 12),
             (-20, 89, 2, 12, 9)]

    def height(x, y):
        profile = [z * math.exp(-(((x - a) / wx) ** 2 + ((y - b) / wy) ** 2) * 1.13)
                   for a, b, z, wx, wy in peaks]
        h = max(profile) + .23 * (sum(profile) - max(profile)) - .92
        if h > .1:
            detail = noise_vector(Vector((x * .18, y * .18, 1.4)))[0]
            ridges = math.sin(x * .48 + math.cos(y * .2) * 2) * math.sin(y * .22 + x * .07)
            h += min(h / 2, 1) * (detail * 1.7 + ridges * min(h * .13, 1.7))
        return h

    def face(u, v):
        x, y = -54 + 120 * u, 59 + 96 * v
        h = height(x, y)
        dy = abs(height(x, y + .7) - height(x, y - .7))
        dx = abs(height(x + .7, y) - height(x - .7, y))
        return 2 if h < 2.1 else 0 if dx + dy > 1.75 or h > 20 else 1

    grid('Volcanic headland', 180, 143, lambda u, v: (-54 + 120 * u, 59 + 96 * v,
                                                     height(-54 + 120 * u, 59 + 96 * v)),
         [rock, forest, coast], face)
    for _ in range(135):
        x, y = rng.uniform(-31, 37), rng.uniform(69, 92)
        h = height(x, y)
        if 1 < h < 9:
            radius = rng.uniform(.45, 1.6)
            sphere('Tree canopy on headland', (x, y, h + radius * .31),
                   (radius, radius * .94, radius * .88), forest, None)
    return height, rock


def resort(height):
    stucco, _ = material('Ivory resort stucco', (.85, .66, .43), .69)
    roof, _ = material('Terracotta tiles', (.38, .075, .027), .56)
    noise_input(roof, 9,
                [(.22, (.163, .025, .008)), (.75, (.56, .16, .043))], .092, (3, .4, 1))
    windows, _ = material('Blue-green louvered windows', (.018, .066, .069), .4)
    shade, _ = material('Shaded ground floor', (.20, .12, .067), .8)
    for x, y, width, depth, floors in [(-8, 78, 4.0, 2.1, 2), (-3, 77, 4.1, 2.4, 2),
                                        (2, 78, 4.6, 2.7, 2), (7.4, 77.5, 4.7, 2.4, 3),
                                        (13, 76, 4.2, 2.45, 2), (18, 77, 5, 2.6, 2),
                                        (20, 81, 5, 2.6, 3), (28, 88, 5.8, 2.7, 3),
                                        (10, 89, 6.2, 3, 2), (-13, 84, 3.6, 2, 1)]:
        z = max(.45, height(x, y))
        h = floors * .82
        box('Resort foundation', (x, y, z + .04), (width + .55, depth + .85, .32), shade)
        box('Resort villa', (x, y, z + h / 2), (width, depth, h), stucco)
        for level in range(floors):
            for i in range(round(width / .58)):
                window_x = x - width * .41 + (width * .82 * i / (round(width / .58) - 1))
                box('Recessed shutter', (window_x, y - depth * .502, z + .35 + level * .82),
                    (.26, .055, .42), windows)
            if level:
                box('Balcony sill', (x, y - depth * .53, z + level * .81),
                    (width + .12, .48, .12), stucco)
        dx, dy, top = width * .54, depth * .61, z + h
        mesh('Hipped tile roof', [(x-dx, y-dy, top), (x+dx, y-dy, top),
                                 (x+dx, y+dy, top), (x-dx, y+dy, top),
                                 (x-dx*.68, y, top+.75), (x+dx*.68, y, top+.75)],
             [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)], [roof])


def palms(rng):
    bark, _ = material('Palm bark', (.21, .112, .05), .83)
    noise_input(bark, 9, [(.25, (.061, .033, .018)), (.75, (.37, .24, .12))], .048,
                (.8, .8, 3.6))
    leaf_materials = []
    for name, dark, light in [
            ('Young palm leaves', (.039, .115, .011), (.37, .43, .047)),
            ('Waxed palm leaves', (.022, .069, .010), (.20, .32, .025)),
            ('Sunlit palm tips', (.099, .16, .01), (.48, .46, .065))]:
        leaf, shader = material(name, dark, .47)
        shader.inputs['Subsurface Weight'].default_value = .1
        noise_input(leaf, 1.65, [(.23, dark), (.78, light)])
        leaf_materials.append(leaf)
    centers = [(8.15, 3.6, 5.9, -2.8, 1.0), (10.2, 13.5, 6.3, -2.0, -.4),
               (11.7, 8.1, 5.1, -1.4, 1.0), (11.1, 21, 4.9, -1.1, -.7)]
    centers += [(shore(y) + rng.uniform(1.8, 6), y, rng.uniform(3.7, 6.1),
                 rng.uniform(-1.9, .7), rng.uniform(-.9, .9)) for y in range(25, 79, 3)]
    crowns = []
    for x, y, height, lean_x, lean_y in centers:
        ground = seabed(x - shore(y), y)
        trunk = [Vector((x + lean_x * t**1.7, y + lean_y * t**1.7, ground + height * t))
                 for t in (i / 24 for i in range(25))]
        tube('Curved palm trunk', trunk, [.23 * (1 - i / 30) ** .42 for i in range(25)], bark, 9)
        crown = empty('Wind-bent palm crown')
        crown.location = trunk[-1]
        crowns.append(crown)
        vertices, faces, indices = [], [], []
        for i in range(14):
            yaw = TAU * (i / 14 + rng.uniform(-.029, .029))
            forward = Vector((math.cos(yaw), math.sin(yaw), 0))
            side = Vector((-forward.y, forward.x, 0))
            length = rng.uniform(1.95, 3.15) * (height / 5.9) ** .42
            lift = rng.uniform(.57, 1.55)
            droop = rng.uniform(.8, 1.7)

            def rib(t, *, forward=forward, length=length, lift=lift, droop=droop):
                return forward * length * t + Vector((0, 0, lift * math.sin(t * 2.6) - droop * t**2))

            tube('Palm rachis', [rib(j / 12) for j in range(13)],
                 [.031 * (1 - j / 13) for j in range(13)], leaf_materials[2], 4, crown)
            for j in range(1, 21):
                for direction in (-1, 1):
                    t = j / 22 + (direction + 1) * .005
                    base = rib(t)
                    reach = (.09 + .66 * math.sin(math.pi*t)**.66) * length / 2.6
                    tip = base + side * direction * reach + forward * reach * (.31 + t * .7)
                    tip.z -= (.18 + .48 * t) * reach
                    mid = base.lerp(tip, .47) + Vector((0, 0, reach * .105))
                    width = .177 * length / 2.7 * math.sin(math.pi * t) ** .48
                    k = len(vertices)
                    vertices.extend((base, mid - forward * width / 2, mid + Vector((0, 0, width*.20)),
                                     mid + forward * width / 2, tip))
                    faces.extend(((k,k+1,k+2), (k,k+2,k+3), (k+1,k+4,k+2), (k+2,k+4,k+3)))
                    indices.extend([rng.randrange(3)] * 4)
        fronds = mesh('Individual palm leaflets', vertices, faces, leaf_materials, indices, True)
        fronds.parent = crown
    return crowns


def beach_furniture(rock, rng):
    wood, _ = material('Oiled deckchair teak', (.21, .079, .024), .45)
    cloth = [material('Sun-bleached awning canvas', (.87, .70, .42), .83)[0],
             material('Vermilion canvas stripe', (.66, .072, .035), .8)[0]]
    for x, y, yaw in [(7.38, .6, -.86), (8.44, 2.45, -.98), (10.1, 10.8, -1.12)]:
        chair = empty('Striped beach lounger')
        chair.location = (x, y, seabed(x - shore(y), y))
        chair.rotation_euler.z = yaw
        for side in (-.33, .33):
            for endpoints in [((side,-.6,.02),(side,.47,.63)),
                              ((side,.52,.02),(side,-.52,.44)),
                              ((side,-.58,.39),(side,.42,.38),(side,.78,1.0))]:
                tube('Teak lounger rails', endpoints, [.034] * len(endpoints), wood, 6, chair)
        for y1, y2, z1, z2 in [(-.57,.42,.405,.40), (.42,.78,.40,.99)]:
            def sling(u, v, *, y1=y1, y2=y2, z1=z1, z2=z2):
                return ((u-.5)*.637, y1+(y2-y1)*v,
                        z1+(z2-z1)*v-.07*math.sin(v*math.pi)*math.sin(u*math.pi))

            canvas = grid('Striped sling', 12, 9, sling,
                          cloth, lambda u, v: int(u * 12) % 3 != 1)
            canvas.parent = chair
    pottery, _ = material('Glazed coral planter', (.47, .095, .032), .35)
    red, _ = material('Hibiscus petals', (.68, .017, .019), .62)
    green, _ = material('Hibiscus leaves', (.055, .18, .016), .44)
    pollen, _ = material('Hibiscus stamens', (.78, .31, .022), .56)
    for x, y in [(8.8, 3.1), (10, 5.5), (10, 11.1)]:
        z = seabed(x-shore(y), y)
        tube('Terracotta planter', [(x,y,z+.01), (x,y,z+.13), (x,y,z+.39)],
             [.26, .30, .38], pottery, 12)
        for _ in range(13):
            yaw = rng.uniform(0, TAU)
            radius = rng.uniform(.09,.62)
            flower = Vector((x + math.cos(yaw)*radius, y + math.sin(yaw)*radius,
                             z + rng.uniform(.5,.98)))
            tube('Flower stalk', [(x,y,z+.29),flower], [.018,.013], green, 5)
            leaf = sphere('Broad waxy leaf', flower-Vector((0,0,.08)), (.18,.075,.028), green)
            leaf.rotation_euler.z = yaw
            if rng.random() < .67:
                for i in range(5):
                    a = i * TAU / 5 + yaw
                    petal = sphere('Hibiscus corolla', flower+Vector((.073*math.cos(a),.073*math.sin(a),-.015)),
                                   (.085,.054,.022), red)
                    petal.rotation_euler.z = a
                sphere('Flower pollen', flower+Vector((0,0,.027)), (.021,.02,.057), pollen)
    dune_leaves = [material('Dune creeper in sun', (.15,.235,.020), .62)[0],
                   material('Dune creeper in shade', (.052,.123,.016), .72)[0]]
    leaves, leaf_faces, leaf_colors = [], [], []
    for i in range(43):
        y = rng.uniform(-2, 62)
        x = shore(y) + rng.uniform(3.8, 9.7)
        for _ in range(rng.randint(9, 19)):
            yaw = rng.uniform(0, TAU)
            mx, my = x + rng.uniform(-.71, .71), y + rng.uniform(-.88, .88)
            z = seabed(mx - shore(my),my) + rng.uniform(.06,.26)
            reach = rng.uniform(.09,.22)
            u = Vector((reach*math.cos(yaw),reach*math.sin(yaw),reach*.36))
            v = Vector((-u.y*.67,u.x*.67,0))
            m = Vector((mx,my,z))
            k = len(leaves)
            leaves.extend((m-u, m+v, m+Vector((0,0,.047)), m-v, m+u))
            leaf_faces.extend(((k,k+1,k+2),(k,k+2,k+3),(k+1,k+4,k+2),(k+2,k+4,k+3)))
            leaf_colors.extend([rng.randrange(2)]*4)
    mesh('Creeping dune vegetation', leaves, leaf_faces, dune_leaves, leaf_colors, True)
    for _ in range(58):
        y = rng.uniform(-6, 36)
        dist = rng.uniform(.55, 4.0)
        x = shore(y) + dist
        size = rng.uniform(.025,.135)
        sphere('Surf-tumbled stones', (x,y,seabed(dist,y)+size*.10),
               (size*1.5,size,size*.53), rock)


def windsurfer():
    carbon, _ = material('Carbon fiber and neoprene', (.015,.023,.026), .36)
    skin, _ = material('Warm skin', (.46,.237,.113), .53)
    rashguard, _ = material('Pale yellow rash vest', (.78,.56,.097), .53)
    fiberglass, _ = material('Surfboard fiberglass', (.86,.85,.67), .23)
    coral, _ = material('Bright sailcloth', (.86,.10,.004), .38)
    saffron, _ = material('Amber sailcloth', (.98,.49,.012), .4)
    technical, _ = material('Blue sail trim', (.014,.15,.22), .37)
    window, glass = material('Tinted sail window', (.32,.57,.55), .29)
    glass.inputs['Transmission Weight'].default_value = .53
    root = empty('Windsurfer')
    board = sphere('Planing windsurf board', (0,0,.06), (1.43,.37,.12), fiberglass, root)
    board.rotation_euler.y = -.043
    sphere('Coral deck pad', (-.25,0,.133), (.73,.277,.055), coral, root)
    tack = Vector((.21,.02,.19))
    peak = Vector((.08,.12,3.83))
    clew = Vector((-1.47,-.17,1.25))
    tube('Mast', [tack, (.18,.055,1.5), peak], [.047,.038,.025], carbon, 8, root)
    vertices, faces, indices = [], [], []
    for j in range(19):
        t = j / 18
        mast = tack.lerp(peak, t)
        breadth = math.sin(t*math.pi)**.86 * 1.48
        leech_z = .55 * math.sin(t*math.pi) if t < .5 else .55 * math.sin(t*math.pi)*(.98-t)
        for i in range(10):
            s = i/9
            vertices.append(mast + Vector((-breadth*s, -.27*breadth*s + math.sin(s*math.pi)*breadth*.29,
                                           s*leech_z)))
            if i and j:
                k = len(vertices)-1
                faces.append((k-11,k-10,k,k-1))
                indices.append(2 if i in (1,9) or j in (2,18) else
                               3 if 4 <= j <= 8 else 1 if j in (3,9,13,14,15) else 0)
    sail = mesh('Battened sail with tinted viewing panel', vertices, faces,
                [coral,saffron,technical,window], indices, True)
    sail.parent = root
    for j in (3, 8, 13, 16):
        tube('Sail batten pocket', [Vector(p) for p in vertices[j*10:(j+1)*10]],
             [.012]*10, technical, 5, root)
    tube('Windsurf boom', [(.20,.04,1.43), (-.27,-.34,1.48), (-.85,-.46,1.47), clew],
         [.033,.031,.029,.026], carbon, 7, root)
    hip = Vector((-.63,-.52,.93))
    shoulder = Vector((-.45,-.65,1.46))
    tube('Harness and shorts', [hip-Vector((0,0,.10)),hip+Vector((.028,-.03,.19))],
         [.155,.12], carbon, 10, root)
    tube('Rider torso', [hip+Vector((.03,-.03,.10)), shoulder],
         [.125,.185], rashguard, 10, root)
    for leg in ([(.05,-.13,.19),(-.13,-.45,.56),hip+Vector((.1,.045,-.02))],
                [(-.92,-.10,.18),(-.95,-.55,.53),hip+Vector((-.1,-.04,-.01))]):
        tube('Braced leg', leg, [.067,.085,.101], skin, 8, root)
        sphere('Foot in deck strap', leg[0], (.14,.084,.046), carbon, root)
    for arm in ([shoulder+Vector((.15,0,0)),(-.12,-.56,1.25),(-.33,-.35,1.47)],
                [shoulder+Vector((-.15,0,0)),(-.83,-.55,1.23),(-.79,-.45,1.48)]):
        tube('Arm gripping boom', arm, [.076,.058,.039], skin, 8, root)
        sphere('Hand on boom', arm[-1], (.052,.055,.055), skin, root)
    head = shoulder + Vector((.015,.002,.23))
    sphere('Rider head', head, (.127,.111,.17), skin, root)
    sphere('Rider cap', head+Vector((.003,.006,.085)), (.128,.114,.101), technical, root)
    return root


def lighting():
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('Maritime afternoon')
    scene.world.use_nodes = True
    nodes = scene.world.node_tree.nodes
    sky = nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = .51
    sky.sun_rotation = -2.02
    sky.sun_disc = False
    sky.air_density = 1.05
    background = nodes.get('Background')
    background.inputs['Strength'].default_value = .37
    world_link = scene.world.node_tree.links.new
    world_link(sky.outputs[0], background.inputs[0])
    fill = nodes.new('ShaderNodeBackground')
    fill.inputs[0].default_value = (.33, .54, .75, 1)
    fill.inputs[1].default_value = .31
    output = nodes.get('World Output')
    path = nodes.new('ShaderNodeLightPath')
    camera_sky = nodes.new('ShaderNodeMixShader')
    world_link(path.outputs['Is Camera Ray'], camera_sky.inputs[0])
    world_link(fill.outputs[0], camera_sky.inputs[1])
    world_link(background.outputs[0], camera_sky.inputs[2])
    world_link(camera_sky.outputs[0], output.inputs[0])
    sunlight = bpy.data.lights.new('Low tropical sun', type='SUN')
    sunlight.energy = 4.85
    sunlight.angle = .064
    sunlight.color = (1, .73, .45)
    sun = bpy.data.objects.new(sunlight.name, sunlight)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = Vector((.46,.47,-.64)).to_track_quat('-Z','Y').to_euler()
    clouds = bpy.data.materials.new('Sunlit cloud layers')
    clouds.use_nodes = True
    nodes = clouds.node_tree.nodes
    nodes.clear()
    link = clouds.node_tree.links.new
    coordinates = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = .050
    noise.inputs['Detail'].default_value = 5.2
    noise.inputs['Roughness'].default_value = .58
    link(coordinates.outputs['Object'], noise.inputs['Vector'])
    alpha = nodes.new('ShaderNodeValToRGB')
    alpha.color_ramp.elements[0].position = .545
    alpha.color_ramp.elements[1].position = .616
    link(noise.outputs['Fac'], alpha.inputs['Fac'])
    color = nodes.new('ShaderNodeValToRGB')
    color.color_ramp.elements[0].position = .50
    color.color_ramp.elements[0].color = (.45,.51,.62,1)
    color.color_ramp.elements[1].position = .72
    color.color_ramp.elements[1].color = (3.0,2.14,1.21,1)
    link(noise.outputs['Fac'], color.inputs['Fac'])
    emission = nodes.new('ShaderNodeEmission')
    link(color.outputs[0], emission.inputs[0])
    transparent = nodes.new('ShaderNodeBsdfTransparent')
    mix = nodes.new('ShaderNodeMixShader')
    link(alpha.outputs[0],mix.inputs[0])
    link(transparent.outputs[0],mix.inputs[1])
    link(emission.outputs[0],mix.inputs[2])
    output = nodes.new('ShaderNodeOutputMaterial')
    link(mix.outputs[0],output.inputs[0])
    layer = box('High broken maritime cloud deck', (0,85,30), (590,640,.02), clouds)
    layer.visible_shadow = False
    layer.visible_diffuse = False
    layer.visible_glossy = False
    layer.visible_transmission = False
    return layer


def wake_mesh(foam, rng):
    streaks = [(rng.uniform(0, 1), rng.uniform(-1, 1), rng.uniform(.65, 1.25))
               for _ in range(505)]
    obj = mesh('Planing wake and spray', [(0, 0, 0)] * (4*len(streaks)),
               [tuple(range(i,i+4)) for i in range(0, 4*len(streaks), 4)], [foam])
    return obj, streaks


def setup(name):
    """Build the lagoon and return its normalized-time pose sampler."""
    if name != 'lagoon':
        raise ValueError(name)
    rng = random.Random(7118)
    scene = bpy.context.scene
    cloud_layer = lighting()
    beach()
    surface, foam = water()
    foam_obj, foam_pattern = coast_foam(foam, rng)
    height, rock = island(rng)
    resort(height)
    crowns = palms(rng)
    beach_furniture(rock, rng)
    rider = windsurfer()
    wake, streaks = wake_mesh(foam, rng)
    data = bpy.data.cameras.new('Lagoon tracking lens')
    data.lens = 30
    data.clip_end = 1000
    camera = bpy.data.objects.new(data.name, data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    water_xy = [(v.co.x,v.co.y) for v in surface.data.vertices]
    wave_weights = [min(1, (x+37)*.5, (17-x)*.5, (y+32)*.5, (96-y)*.5)
                    for x, y in water_xy]

    def rider_xy(t):
        return (-13.8 + t*15.3, 20.5 - t*5.9 + .65*math.sin(t*math.pi))

    def sample(q):
        phase = q * 13.8
        for vertex, (x, y), weight in zip(surface.data.vertices, water_xy, wave_weights):
            vertex.co.z = wave(x, y, phase) * weight
        surface.data.update()
        for i, (yn, band, size) in enumerate(foam_pattern):
            y = -12 + 91 * yn
            # Broken foam bands climb the sand and thin as the wash recedes.
            ripple = math.sin(phase*.44 + y*.55 + band*3.1)
            x = shore(y) - .07 - 1.23 * band + .15 * ripple
            reach = size * (.12 + .58 * (1 - band)) * (.32 + .68*abs(ripple))
            width = (.047 + .091*band) * size
            for k in range(6):
                angle = TAU*k/6
                fy = y + math.sin(angle) * reach
                fx = x + math.cos(angle) * width + shore(fy) - shore(y)
                fz = max(wave(fx,fy,phase),seabed(fx-shore(fy),fy)) + .019
                foam_obj.data.vertices[6*i+k].co = fx, fy, fz
        foam_obj.data.update()
        x, y = rider_xy(q)
        yaw = math.atan2(-5.9 + .65*math.pi*math.cos(q*math.pi),15.3)
        rider.location = x, y, wave(x,y,phase) + .025
        rider.rotation_euler = (.065*math.sin(phase*.91)-.085, .025*math.cos(phase), yaw)
        for i, (fraction, lateral, size) in enumerate(streaks):
            age = (fraction+q*.58) % 1
            fx, fy = rider_xy(q - age*.44 - .057)
            fy += lateral * (.13 + age*.81)
            fx -= lateral * .12
            fz = wave(fx,fy,phase) + .018
            thickness = max(.003,.062*size*(1-age)**.7)
            length = .095 + .24*age
            lift = .24 * (1-age)**2 * abs(lateral) if i % 11 == 0 else 0
            for k, (dx,dy,dz) in enumerate([(-length,-thickness,0), (length,-thickness*.39,0),
                                           (length*.72,thickness,lift), (-length*.87,thickness*.71,.012)]):
                wake.data.vertices[4*i+k].co = fx+dx, fy+dy, fz+dz+lift*.39
        wake.data.update()
        for i, crown in enumerate(crowns):
            crown.rotation_euler = (.079*math.cos(phase*.61 + i*.59), .05*math.sin(phase*.58+i), 0)
        cloud_layer.location.x = q*2.4
        camera.location = (5.8 - q * 3.9, -6.7 + q * 5.9, 3.68 - q * 1.41)
        aim = Vector((-2.75 + q*4.5, 29 + q*3, 2.90 + .67*q))
        camera.rotation_euler = (aim - camera.location).to_track_quat('-Z','Y').to_euler()

    sample(0)
    return sample
