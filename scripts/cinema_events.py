"""Build the tennis, pageant and resort cordon news inserts in Blender."""

from math import cos, pi, sin, sqrt, tau
from random import Random

import bpy
from mathutils import Euler, Vector


def material(name, color, roughness=.42, metal=0, emission=0, glass=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    for setting, value in (
        ("Base Color", (*color, 1)),
        ("Metallic", metal),
        ("Roughness", roughness),
        ("Transmission Weight", glass),
        ("Emission Color", (*color, 1)),
        ("Emission Strength", emission),
    ):
        shader.inputs[setting].default_value = value
    return mat


def grain(mat, scale, strength, distance):
    tree = mat.node_tree
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 3
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], tree.nodes.get("Principled BSDF").inputs["Normal"])


def mesh(name, points, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def block(name, pos, size, mat, bevel=0):
    x, y, z = (part / 2 for part in size)
    points = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
              (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    obj = mesh(name, points, [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5),
                              (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], mat)
    obj.location = pos
    if bevel:
        edge = obj.modifiers.new("Soft corners", "BEVEL")
        edge.width = bevel
        edge.segments = 3
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def tubes(name, paths, radius, mat, resolution=2):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = resolution
    for path in paths:
        strand = curve.splines.new("POLY")
        strand.points.add(len(path) - 1)
        for point, xyz in zip(strand.points, path):
            point.co = (*xyz, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def sphere(name, pos, scale, mat, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


def cylinder(name, pos, radius, depth, mat, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) == 4
    return obj


def camera_and_light(lens, atmosphere, strength):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Location ambient")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (*atmosphere, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = strength
    scene.world = world
    scene.view_settings.view_transform = "AgX"
    camera = bpy.data.objects.new("Dolly camera", bpy.data.cameras.new("Dolly lens"))
    scene.collection.objects.link(camera)
    camera.data.lens = lens
    camera.data.clip_start = .035
    scene.camera = camera
    return camera


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def light(name, pos, target, power, color, size, kind="AREA"):
    data = bpy.data.lights.new(name, kind)
    data.energy = power
    data.color = color
    if kind == "AREA":
        data.shape = "DISK"
        data.size = size
    elif kind == "SUN":
        data.angle = size
    else:
        data.shadow_soft_size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = pos
    aim(obj, target)
    return obj


def palm(name, x, y, z, size, bark, leaves):
    crown = Vector((x + size * .22, y, z + size))
    points = [(x + size * .22 * t * t, y, z + size * t) for t in (0, .2, .4, .6, .8, 1)]
    tubes(name + " trunk", [points], size * .046, bark)
    verts, faces = [], []
    for i in range(9):
        theta = tau * i / 9
        outward = Vector((cos(theta), sin(theta), 0))
        across = Vector((-sin(theta), cos(theta), 0))
        for j in range(10):
            t = j / 10
            base = crown + size * (outward * (t * .7) + Vector((0, 0, .36 * sin(pi * t) - .32 * t)))
            width = size * .18 * sin(pi * max(t, .08))
            for side in (-1, 1):
                k = len(verts)
                tip = base + across * width * side + outward * size * .11 + Vector((0, 0, -.11 * size))
                verts.extend((base, tip, base + outward * size * .086))
                faces.append((k, k + 1, k + 2))
    mesh(name + " fronds", verts, faces, leaves)


def tennis():
    camera = camera_and_light(54, (.73, .82, 1), .36)
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = 4
    light("Court sun", (-4, -4, 7), (1, 0, 0), 3.3, (1, .81, .60), .13, "SUN")
    light("Silk bounce", (3, -3, 3), (0, 0, 1.2), 260, (.65, .84, 1), 5)
    court = material("Tropical blue acrylic", (.021, .20, .23), .86)
    rim = material("Coral surrounds", (.39, .123, .077), .83)
    line = material("White court paint", (.82, .87, .76), .68)
    metal = material("Racquet graphite", (.014, .027, .034), .28, .57)
    gold = material("Copper pinstripe", (.74, .27, .047), .24, .68)
    cord = material("Braided nylon", (.79, .72, .43), .52)
    dark = material("Grip and net", (.023, .028, .025), .73)
    grain(court, 175, .34, .043)
    grain(dark, 70, .4, .021)
    block("Resort tennis surface", (0, 4, -.14), (32, 37, .18), rim)
    block("Regulation blue court", (0, 3, -.04), (15, 24, .07), court)
    for y, w in ((-7.4, 14), (8.7, 14), (2.1, 11)):
        block("Court boundary", (0, y, .003), (w, .09, .012), line)
    for x in (-6.94, -5.48, 0, 5.48, 6.94):
        block("Sideline or centre line", (x, .73, .005), (.085, 16, .014), line)
    net = []
    for i in range(91):
        x = -7.35 + i * 14.7 / 90
        top = 1.07 - .18 * cos(pi * x / 14.7)
        net.append([(x, 4.0, .075), (x, 4.0, top)])
    for i in range(8):
        net.append([(-7.35 + j * .245, 4.0, .075 + i * .108) for j in range(61)])
    tubes("Tennis net mesh", net, .013, dark)
    tubes("White net binding", [[(x / 10, 4, 1.07 - .18 * cos(pi * x / 147)) for x in range(-73, 74)]],
          .038, line)
    for x in (-7.4, 7.4):
        cylinder("Net post", (x, 4, .55), .071, 1.16, dark)
    for i in range(4):
        block("Concrete spectator riser", (0, 11.6 + i * .61, .16 + i * .22),
              (17, .64, .32 + i * .44), line)
        block("Walnut bench ledge", (0, 11.57 + i * .61, .36 + i * .44),
              (17, .34, .11), rim, .03)
    bark = material("Palm trunks", (.22, .125, .063), .8)
    leaf = material("Sunlit fan palms", (.085, .27, .075), .62)
    for idx, x in enumerate((-11, -7, -4, 1.8, 5.8, 10)):
        palm("Club palm", x, 14.4 + idx % 2, 0, 2.0 + idx % 3 * .45, bark, leaf)

    z = .94
    rx, ry = 1.58, 1.13
    outline = [(rx * cos(a), ry * sin(a), z) for a in (i * tau / 128 for i in range(129))]
    tubes("Elliptical racquet body", [outline], .086, metal, 4)
    tubes("Racquet side pinstripe", [[(x * 1.041, y * 1.045, z + .034) for x, y, z in outline]],
          .018, gold)
    strings = []
    for i in range(-12, 13):
        x = i * .12
        edge = ry * sqrt(1 - (x / rx) ** 2)
        strings.append([(x, -edge, z), (x, edge, z)])
    for i in range(-9, 10):
        y = i * .12
        edge = rx * sqrt(1 - (y / ry) ** 2)
        strings.append([(-edge, y, z - .014), (edge, y, z - .014)])
    tubes("Woven string bed", strings, .0135, cord)
    tubes("Racquet V throat", [[(-1.02, y, z), (-1.68, y * .63, z), (-2.29, 0, z)] for y in (-.86, .86)],
          .071, metal, 3)
    block("Synthetic leather handle", (-2.71, 0, z), (1.01, .255, .216), dark, .075)
    group = bpy.data.objects.new("Spinning tennis ball", None)
    bpy.context.scene.collection.objects.link(group)
    felt = material("Chartreuse wool felt", (.44, .57, .024), .84)
    fibre = material("Felt fibre ends", (.57, .64, .045), .87)
    welt = material("Recessed chalk seam", (.86, .86, .59), .77)
    grain(felt, 145, .75, .019)
    radius = .405
    sphere("Felt core", (0, 0, 0), (radius,) * 3, felt, 64, 32).parent = group
    seam = []
    for i in range(181):
        az = tau * i / 180
        lat = .76 * cos(2 * az)
        seam.append(((radius + .002) * cos(lat) * cos(az),
                     (radius + .002) * cos(lat) * sin(az),
                     (radius + .002) * sin(lat)))
    tubes("Moulded two-panel seam", [seam], .012, welt).parent = group
    rng = Random(522)
    verts, faces = [], []
    for _ in range(4400):
        az = rng.uniform(0, tau)
        pz = rng.uniform(-1, 1)
        r = sqrt(1 - pz * pz)
        normal = Vector((r * cos(az), r * sin(az), pz))
        if abs(pz - sin(.76 * cos(2 * az))) < .033:
            continue
        side = Vector((-sin(az), cos(az), 0))
        p = normal * (radius - .001)
        tip = p + normal * rng.uniform(.008, .027) + side * rng.uniform(-.012, .012)
        idx = len(verts)
        verts.extend((p - side * .0017, p + side * .0017, tip))
        faces.append((idx, idx + 1, idx + 2))
    mesh("Individually raised ball fibres", verts, faces, fibre).parent = group

    def pose(q):
        group.location = (-.46 + 1.11 * q, -.12 + .27 * q, z + radius + .008 + .04 * sin(pi * q))
        group.rotation_euler = (.33 + q * .75, -.66 + q * 5.2, .28 + .43 * q)
        target = (.05 + q * .32, .22, 1.13)
        camera.location = (-1.34 + q * 1.62, -5.15 + q * .64, 2.52 - q * .36)
        aim(camera, target)
        camera.data.dof.focus_distance = (Vector(group.location) - Vector(camera.location)).length

    return pose


def gem(name, center, size, material_top, material_side, direction):
    points = [(0, 0, size * .28)]
    for radius, height in ((size * .58, size * .25), (size, 0), (size * .35, -size * .24)):
        points.extend((radius * cos(i * tau / 8), radius * sin(i * tau / 8), height) for i in range(8))
    faces = []
    for i in range(8):
        j = (i + 1) % 8
        faces.extend(((0, 1 + i, 1 + j), (1 + i, 9 + i, 9 + j),
                      (1 + i, 9 + j, 1 + j), (9 + i, 17 + i, 9 + j),
                      (9 + j, 17 + i, 17 + j)))
    obj = mesh(name, points, faces, material_top)
    obj.data.materials.append(material_side)
    for face in obj.data.polygons:
        face.material_index = face.index % 5 in (1, 3)
    obj.location = center
    obj.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    return obj


def pageant():
    camera = camera_and_light(62, (.26, .078, .20), .33)
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = 5.6
    light("Silk key", (-3.4, -4, 5), (0, 0, 1.2), 610, (1, .78, .63), 4)
    light("Rose stage wash", (-3, 3, 4), (0, 0, 1.25), 840, (1, .16, .38), 3)
    light("Blue rim", (3, 1.6, 3.2), (0, 0, 1.12), 570, (.24, .52, 1), 2.5)
    glint = light("Moving gem pin spot", (1.25, -3, 2.8), (0, 0, 1.4), 180, (.81, .92, 1), .19)
    velvet = material("Blue velvet", (.017, .025, .12), .84)
    grain(velvet, 76, .6, .033)
    silk = material("Cerise sash", (.44, .028, .10), .37, .16)
    lining = material("Warm ribbon stitch", (.87, .43, .087), .31, .52)
    gold = material("Antique white gold", (.81, .61, .33), .205, .86)
    gem_clear = material("Brilliant gemstone", (.58, .77, .97), .085, .10, glass=.68)
    gem_facet = material("Blue-white gem facet", (.17, .43, .79), .10, .65, glass=.16)
    gem_pink = material("Rose cut centre stones", (.82, .14, .32), .12, .44, glass=.24)
    for crystal in (gem_clear, gem_facet, gem_pink):
        crystal.node_tree.nodes.get("Principled BSDF").inputs["IOR"].default_value = 2.2
    pearl = material("Seed pearls", (.91, .78, .64), .24, .29)
    curtain = material("Plum stage drapery", (.14, .016, .083), .87)
    stem = material("Bouquet leaves", (.035, .21, .085), .66)
    petals = [material("Carmine petals", (.56, .025, .104), .6),
              material("Pink petals", (.83, .25, .335), .62),
              material("Ivory petals", (.87, .67, .51), .63)]
    lamp = material("Stage bulbs", (1, .50, .23), .34, emission=3)
    block("Stage plinth", (0, .1, -.45), (8.5, 6.5, .85), curtain, .14)
    cylinder("Round presentation tray", (0, .1, .05), 2.34, .2, gold, 64)
    cushion = sphere("Velvet ring cushion", (0, .1, .17), (2.29, 2.22, .21), velvet, 64, 24)
    cushion.scale.z = .26
    verts, faces = [], []
    for j in range(141):
        x = -10 + j / 7
        y = 5.6 + .24 * sin(x * 6) + .13 * sin(x * 11)
        verts.extend(((x, y, -.36), (x, y, 6.6)))
        if j:
            i = j * 2
            faces.append((i - 2, i, i + 1, i - 1))
    drapes = mesh("Gathered stage curtain", verts, faces, curtain)
    for face in drapes.data.polygons:
        face.use_smooth = True
    for x, z in ((-3.25, 1.43), (-2.8, 1.67), (-2.05, 1.87), (2.05, 1.87), (2.8, 1.67), (3.24, 1.43)):
        sphere("Out-of-focus stage lamp", (x, 4.9, z), (.12, .091, .12), lamp)
    # The tiara follows a shallow horse-shoe, with nine graduated metalwork peaks.
    def front(u, height=.0):
        return (1.59 * sin(u), .07 - 1.36 * cos(u), .37 + height)
    band = [[front(-2.65 + i * 5.3 / 120, h) for i in range(121)] for h in (.04, .16)]
    tubes("Two rails of the tiara", band, .053, gold, 4)
    filigree = []
    for i in range(-4, 5):
        u = i * .283
        height = .68 + .69 * cos(u * 1.25)
        filigree.append([front(u + .142 * cos(a), .20 + (height - .20) * sin(a))
                          for a in (j * pi / 35 for j in range(36))])
        filigree.append([front(u + .103 * sin(t) * (1 - .25 * cos(t)), .52 + .22 * cos(t))
                          for t in (j * tau / 40 for j in range(41))])
        filigree.append([front(u - .14 * sin(t), .39 + .19 * cos(t)) for t in (j * tau / 36 for j in range(37))])
        direction = (sin(u), -cos(u), .16)
        gem("Prong-set raised brilliant", front(u, height - .04), .134 if i else .207,
            gem_pink if i == 0 else gem_clear, gem_facet, direction)
        gem("Interior leaf brilliant", front(u, height * .56), .093, gem_clear, gem_facet, direction)
        for offset in (-.105, .105):
            sphere("Gold stone setting", front(u + offset, height - .09), (.035,) * 3, gold, 12, 8)
    tubes("Openwork tiara arches and scrolls", filigree, .034, gold, 3)
    for i in range(41):
        u = -1.49 + 2.98 * i / 40
        sphere("Seed pearl bar", front(u, .108), (.038,) * 3, pearl, 12, 8)
    for i in range(13):
        u = -.99 + i * .165
        gem("Band micro-brilliant", front(u, .27), .054, gem_clear, gem_facet, (sin(u), -cos(u), .10))

    ribbon_points, ribbon_edges = [], [[], []]
    for i in range(101):
        t = i / 100
        x = -3.1 + 5.98 * t
        y = -.97 - 1.18 * sin(pi * t)
        z = .19 + .22 * (sin(pi * t) ** 2 + .45 * sin(tau * 2 * t) ** 4)
        for j, side in enumerate((-1, 1)):
            pt = (x, y + side * .20 * cos(t * tau), z + side * .20 * sin(t * tau))
            ribbon_points.append(pt)
            ribbon_edges[j].append(pt)
    ribbon = mesh("Flowing satin pageant ribbon", ribbon_points,
                  [(i, i + 1, i + 3, i + 2) for i in range(0, 198, 2)], silk)
    for face in ribbon.data.polygons:
        face.use_smooth = True
    tubes("Gold-stitched ribbon edge", ribbon_edges, .008, lining)
    rng = Random(63)
    bloom_points = []
    for i in range(11):
        x = 1.55 + rng.random() * 1.31
        y = .37 + rng.random() * .62
        z = .60 + rng.random() * .53
        bloom_points.append([(x, y, z), (1.34, .15, .45), (.77, -.04, .30)])
        for ring in range(3):
            petals_count = 5 + ring * 3
            for j in range(petals_count):
                angle = j * tau / petals_count + ring * .4
                radius = .045 + ring * .058
                obj = sphere("Folded bouquet petal", (x + radius * cos(angle), y + radius * sin(angle),
                             z + .086 - ring * .025), (.112, .057, .041), petals[i % 3], 12, 8)
                obj.rotation_euler = Euler((.17, .47, angle))
        for sign in (-1, 1):
            leaf = sphere("Long bouquet leaf", (x + .16 * sign, y - .04, z - .085),
                          (.22, .08, .031), stem, 14, 8)
            leaf.rotation_euler = Euler((0, sign * .51, sign * .54))
    tubes("Cut foliage stems", bloom_points, .018, stem)

    def pose(q):
        camera.location = (-1.78 + q * 2.45, -7.55 + q * .59, 2.62 + q * .47)
        target = (.14, -.50, .91)
        aim(camera, target)
        camera.data.dof.focus_distance = (Vector((.05, -.95, 1.1)) - camera.location).length
        glint.location.x = -1.2 + q * 3.05
        aim(glint, (0, -.98, 1.30))
        glint.data.energy = 94 + 197 * (1 + sin(tau * 2 * q)) / 2

    return pose


def cordon():
    camera = camera_and_light(41, (.19, .31, .54), .42)
    light("Low coastal sun", (-6, 5, 4), (0, 0, 0), 2.4, (1, .52, .25), .19, "SUN")
    light("Soft shoreline fill", (1, -4, 8), (0, 0, 2), 720, (.42, .66, 1), 11)
    road = material("Weathered midnight asphalt", (.046, .054, .071), .88)
    sand = material("Salt and gravel shoulders", (.29, .21, .144), .84)
    wall = material("Sand-coloured resort stucco", (.58, .38, .24), .78)
    trim = material("Cream slab edges", (.78, .67, .47), .58)
    pane = material("Twilight glass", (.051, .14, .23), .21, .41)
    warm = material("Warm window interiors", (1, .49, .11), .38, emission=.75)
    steel = material("Painted metal stands", (.097, .11, .121), .46, .42)
    red = material("Traffic red reflective paint", (.69, .041, .012), .40)
    white = material("Traffic white reflective paint", (.87, .82, .60), .34)
    amber = material("Amber polycarbonate beacons", (1, .236, .012), .20, emission=1.0)
    leaf = material("Windward palms", (.05, .14, .066), .65)
    bark = material("Palm fibre", (.16, .084, .045), .79)
    grain(road, 117, .58, .027)
    grain(wall, 37, .35, .08)
    grain(sand, 58, .33, .10)
    block("Resort access drive", (0, 2, -.14), (36, 39, .22), sand)
    block("Drive asphalt", (0, -3, -.035), (10, 19, .07), road)
    for x in (-4.76, 4.76):
        block("Edge of carriageway", (x, -3, .008), (.096, 18.8, .016), trim)
        block("Low curb", (x * 1.075, -3, .075), (.25, 18.8, .15), wall, .03)
    for y in range(-11, 4, 3):
        block("Broken centre line", (0, y, .008), (.11, 1.55, .016), trim)

    for x, y, floors, width in ((0, 9.6, 4, 10.2), (-6.7, 11.1, 3, 5.2), (6.7, 11.1, 3, 5.2)):
        base = floors * 1.30
        block("Resort accommodation wing", (x, y, base / 2), (width, 4.9, base), wall, .07)
        for row in range(floors):
            z = .94 + row * 1.30
            block("Terrace shelf", (x, y - 2.61, z - .45), (width + .19, .62, .15), trim, .03)
            for j in range(int(width // 1.24)):
                offset = (j - (int(width // 1.24) - 1) / 2) * 1.24
                win = warm if (j * 3 + row) % 7 in (0, 1) else pane
                block("Window recess", (x + offset, y - 2.461, z), (.93, .055, .85), steel, .021)
                block("Hotel glass", (x + offset, y - 2.495, z), (.82, .044, .72), win, .016)
                block("Vertical window mullion", (x + offset + .04, y - 2.53, z), (.043, .044, .73), steel)
                if row:
                    block("Balcony guard", (x + offset, y - 2.91, z - .22), (1.02, .07, .28), pane, .02)
        block("Roof overhang", (x, y, base + .11), (width + .57, 5.35, .22), trim, .05)
        block("Roof fascia", (x, y, base + .32), (width - .21, 4.85, .24), wall, .03)
    block("Entry canopy", (0, 5.96, 1.96), (4.48, 2.18, .19), trim, .044)
    for x in (-2.02, 2.02):
        cylinder("Entry canopy column", (x, 5.3, .94), .13, 1.86, wall)
    for x, y, h in ((-6.6, 2.7, 4.1), (5.9, 4.6, 4.4), (-7.5, 8.1, 3.9), (6.5, 8.5, 4.1)):
        palm("Resort road palm", x, y, .12, h, bark, leaf)
    for side in (-1, 1):
        for j in range(7):
            x = side * (4.26 + .12 * (j % 2))
            y = .49 + j * .73
            cylinder("Cordon stanchion", (x, y, .49), .045, .97, steel)
        tubes("Red safety line by the curb", [[(side * (4.26 + .12 * (j % 2)), .49 + j * .73, .88)
                                               for j in range(7)]], .043, red)
    block("One-piece traffic cone foot", (.08, 1.41, .043), (.50, .50, .085), steel, .02)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=.195, radius2=.038, depth=.61,
                                   location=(.08, 1.41, .385))
    bpy.context.object.name = "Safety marker cone"
    bpy.context.object.data.materials.append(red)
    for z, radius in ((.38, .122), (.51, .089)):
        cylinder("Cone reflective rim", (.08, 1.41, z), radius, .032, white)
    beacons = []
    for x, y in ((-2.48, -.31), (2.24, .23)):
        for dx in (-1.37, 1.37):
            block("Barricade support", (x + dx, y + .045, .53), (.12, .16, 1.06), steel, .02)
            block("Barricade stabilizer foot", (x + dx, y, .083), (.32, .88, .165), steel, .034)
        for height in (.50, .91):
            block("Road closure board", (x, y, height), (3.86, .16, .31), white, .029)
            # Each reflective sash is a clipped quadrilateral on the front face.
            for j in range(7):
                edge = x - 1.85 + j * .56
                mesh("Diagonal safety reflector", [(edge, y - .084, height - .133),
                    (edge + .27, y - .084, height - .133), (edge + .48, y - .084, height + .133),
                    (edge + .21, y - .084, height + .133)], [(0, 1, 2, 3)], red)
        cylinder("Beacon rubber foot", (x + .94, y, 1.108), .155, .093, steel)
        beacon_mat = amber.copy()
        sphere("Ribbed amber beacon", (x + .94, y, 1.253), (.141, .141, .164), beacon_mat, 24, 18)
        for h in (1.17, 1.24, 1.31):
            radius = .143 * sqrt(max(.0, 1 - ((h - 1.253) / .164) ** 2))
            tubes("Beacon Fresnel ribs", [[(x + .94 + radius * cos(i * tau / 40),
                y + radius * sin(i * tau / 40), h) for i in range(41)]], .008, beacon_mat)
        lamp = light("Amber light on barriers", (x + .94, y - .16, 1.34), (x, y - 1.0, .5),
                     47, (1, .29, .04), .19, "POINT")
        beacons.append((beacon_mat.node_tree.nodes.get("Principled BSDF"), lamp))

    def pose(q):
        camera.location = (2.75 - q * 3.94, -7.4 + q * 1.82, 1.96 + q * .75)
        aim(camera, (0, 1.83, 1.43))
        for i, (shader, lamp) in enumerate(beacons):
            flash = (.5 + .5 * sin(tau * (q * 3.05 + i * .48))) ** 4
            shader.inputs["Emission Strength"].default_value = .45 + 7.8 * flash
            lamp.data.energy = 14 + 147 * flash

    return pose


def setup(name: str):
    if name == "tennis":
        return tennis()
    if name == "miss":
        return pageant()
    if name == "spreng":
        return cordon()
    raise ValueError(f"Unknown event cutaway: {name}")
