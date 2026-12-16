"""Animated harbor approaches for the resort films."""

import math
from collections.abc import Callable
from random import Random

import bpy
from fleet_render import marine_outline, paints, vessel
from landmark_render import IDENTITY, MATERIALS, Model, lantern, material, sphere
from mathutils import Matrix, Vector
from palm_render import palm
from ports_render import DECK, finishes, ring, waiting_room
from transport_render import place, roof, tower


def math_node(tree, operation, a, b):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = operation
    for index, value in enumerate((a, b)):
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = value
        else:
            tree.links.new(value, node.inputs[index])
    return node.outputs[0]


def ramp(tree, value, stops):
    node = tree.nodes.new("ShaderNodeValToRGB")
    elements = node.color_ramp.elements
    elements[0].position, elements[0].color = stops[0]
    elements[1].position, elements[1].color = stops[-1]
    for position, color in stops[1:-1]:
        elements.new(position).color = color
    tree.links.new(value, node.inputs[0])
    return node.outputs[0]


def noise(tree, vector, scale, detail):
    node = tree.nodes.new("ShaderNodeTexNoise")
    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    tree.links.new(vector, node.inputs["Vector"])
    return node.outputs["Fac"]


def vector_node(tree, operation, vector, other):
    node = tree.nodes.new("ShaderNodeVectorMath")
    node.operation = operation
    tree.links.new(vector, node.inputs[0])
    if operation == "SCALE":
        tree.links.new(other, node.inputs["Scale"])
    else:
        node.inputs[1].default_value = other
    return node


def atmosphere(scene, sunset):
    world = bpy.data.worlds.new("Harbor sky")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    background = tree.nodes.get("Background")
    normal = tree.nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    axis = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(normal, axis.inputs[0])
    height = math_node(tree, "MULTIPLY", axis.outputs["Z"], -1)
    sky = ramp(tree, height, (
        (0, (1.42, .43, .19, 1)), (.14, (.78, .24, .23, 1)), (.37, (.23, .31, .46, 1)),
        (1, (.12, .25, .48, 1)),
    ) if sunset else (
        (0, (.56, .99, 1.43, 1)), (.19, (.13, .49, 1.39, 1)),
        (.52, (.095, .39, .94, 1)), (1, (.085, .28, .73, 1)),
    ))
    depth = math_node(tree, "MAXIMUM", .046, math_node(tree, "ADD", height, .035))
    projected = vector_node(tree, "SCALE", normal, math_node(tree, "DIVIDE", 1, depth)).outputs["Vector"]
    projected = vector_node(tree, "MULTIPLY", projected, (.64, 1, .28)).outputs["Vector"]
    density = noise(tree, projected, .63 if not sunset else 1.5, 5)
    cloud = ramp(tree, density, (
        (.42, (.40, .19, .27, 1)), (.56, (1.17, .39, .30, 1)), (.72, (2.9, 1.12, .53, 1)),
    ) if sunset else (
        (.49, (.56, .74, 1.03, 1)), (.6, (1.27, 1.47, 1.62, 1)), (.76, (2.45, 2.55, 2.44, 1)),
    ))
    mask = ramp(tree, density, (
        (.47 if sunset else .49, (0, 0, 0, 1)), (.58 if sunset else .60, (.96, .96, .96, 1)),
    ))
    fade = ramp(tree, height, ((.004, (0, 0, 0, 1)), (.072, (1, 1, 1, 1))))
    mix = tree.nodes.new("ShaderNodeMixRGB")
    for index, value in enumerate((math_node(tree, "MULTIPLY", mask, fade), sky, cloud)):
        tree.links.new(value, mix.inputs[index])
    color = mix.outputs[0]
    if sunset:
        direction = Vector((.991, .105, .071)).normalized()
        dot = vector_node(tree, "DOT_PRODUCT", normal, -direction).outputs["Value"]
        disk = math_node(tree, "GREATER_THAN", dot, .9997)
        sun_color = tree.nodes.new("ShaderNodeMixRGB")
        tree.links.new(disk, sun_color.inputs[0])
        tree.links.new(color, sun_color.inputs[1])
        sun_color.inputs[2].default_value = (7.4, 2.65, .43, 1)
        color = sun_color.outputs[0]
    else:
        direction = Vector((.34, -.54, .77)).normalized()
    tree.links.new(color, background.inputs["Color"])
    background.inputs["Strength"].default_value = .83 if sunset else .74
    sun = bpy.data.lights.new("Maritime sunlight", "SUN")
    sun.energy = 2.1 if sunset else 3.75
    sun.angle = .045 if sunset else .05
    sun.color = (1, .54, .29) if sunset else (1, .89, .70)
    light = bpy.data.objects.new(sun.name, sun)
    scene.collection.objects.link(light)
    light.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()


def ocean():
    water = bpy.data.materials.new("Water between the breakwaters")
    water.use_nodes = True
    tree = water.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    bsdf.inputs["IOR"].default_value = 1.333
    depth = tree.nodes.new("ShaderNodeCameraData").outputs["View Distance"]
    calm = tree.nodes.new("ShaderNodeMapRange")
    calm.inputs["From Min"].default_value = 84
    calm.inputs["From Max"].default_value = 415
    calm.inputs["To Min"].default_value = .155
    calm.inputs["To Max"].default_value = .29
    tree.links.new(depth, calm.inputs["Value"])
    tree.links.new(calm.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Coat Weight"].default_value = .35
    bsdf.inputs["Coat Roughness"].default_value = .17
    position = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    drift = vector_node(tree, "ADD", position, (0, 0, 0))
    rough = vector_node(tree, "MULTIPLY", drift.outputs[0], (.65, 1.18, 1)).outputs[0]
    rolls = noise(tree, rough, 1.7, 2)
    chop = noise(tree, rough, 5.4, 2)
    streaks = noise(tree, rough, .18, 3)
    color = ramp(tree, streaks, (
        (.15, (.004, .065, .105, 1)), (.53, (.008, .151, .207, 1)), (.9, (.03, .32, .26, 1)),
    ))
    tree.links.new(color, bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .165
    bump.inputs["Strength"].default_value = .51
    ripple = tree.nodes.new("ShaderNodeBump")
    ripple.inputs["Distance"].default_value = .037
    ripple.inputs["Strength"].default_value = .36
    tree.links.new(rolls, bump.inputs["Height"])
    tree.links.new(chop, ripple.inputs["Height"])
    tree.links.new(bump.outputs[0], ripple.inputs["Normal"])
    tree.links.new(ripple.outputs[0], bsdf.inputs["Normal"])
    MATERIALS["open-ocean"] = water
    model = Model()
    model.solid("open-ocean", [(-975, -975, 0), (975, -975, 0), (975, 975, 0), (-975, 975, 0)], [(0, 1, 2, 3)])
    model.finish({})
    return drift.inputs[1]


def wake(length, stern, width):
    foam = bpy.data.materials.new("Foam and aerated wash")
    foam.use_nodes = True
    tree = foam.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (.67, .92, .91, 1)
    bsdf.inputs["Roughness"].default_value = .42
    bsdf.inputs["Emission Color"].default_value = (.13, .34, .36, 1)
    bsdf.inputs["Emission Strength"].default_value = .2
    tex = tree.nodes.new("ShaderNodeTexCoord")
    axes = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tex.outputs["UV"], axes.inputs[0])
    feather = math_node(tree, "MULTIPLY", axes.outputs["X"], math_node(tree, "SUBTRACT", 1, axes.outputs["X"]))
    feather = math_node(tree, "MULTIPLY", feather, 4)
    tail = math_node(tree, "SUBTRACT", 1, axes.outputs["Y"])
    motion = vector_node(tree, "ADD", tex.outputs["Object"], (0, 0, 0))
    breakup = noise(tree, motion.outputs[0], 3.3, 3)
    lace = noise(tree, motion.outputs[0], .83, 2)
    contrast = math_node(tree, "MULTIPLY", feather, math_node(tree, "MULTIPLY", tail, 1.24))
    coverage = math_node(tree, "MULTIPLY", contrast, math_node(tree, "ADD", breakup, math_node(tree, "MULTIPLY", lace, .62)))
    mask = ramp(tree, coverage, ((.50, (0, 0, 0, 1)), (.84, (.85, .85, .85, 1))))
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(mask, mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(bsdf.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes.get("Material Output").inputs[0])
    vertices, faces = [], []
    for side in (-1, 0, 1):
        for index in range(41):
            t = index / 40
            spread = width*(.36+1.85*t)
            center = side * width * (.61 + t*2.5) + .62 * math.sin(3.9 * math.pi * t)
            x = stern-length*t
            z = .025+.003*side
            vertices.extend(((x, center-spread, z), (x, center+spread, z)))
            if index:
                start = len(vertices)-4
                faces.append((start, start+1, start+3, start+2))
    mesh = bpy.data.meshes.new("Kelvin wake ribbons")
    mesh.from_pydata(vertices, [], faces)
    uv = mesh.uv_layers.new()
    for face in mesh.polygons:
        for loop, vertex in zip(face.loop_indices, face.vertices, strict=True):
            uv.uv[loop].vector = (vertex % 2, (vertex % 82)//2/40)
    mesh.materials.append(foam)
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj, motion.inputs[1]


def hull(model, paint, layers):
    outline = marine_outline(0)
    model.loft(paint, [[(x * length, y * beam, z + rise * max(0, x / 6.7)**3)
                       for x, y in outline] for length, beam, z, rise in layers])


def liner():
    model = Model()
    hull(model, "liner-red", ((3.85, 2.4, -1.3, .6), (4.05, 2.8, .54, 1.3)))
    hull(model, "liner-white", ((4.05, 2.8, .54, 1.3), (4.29, 3.15, 3.5, 2.6),
                               (4.54, 3.35, 7.3, 3.45)))
    hull(model, "liner-teak", ((4.53, 3.34, 7.3, 3.45), (4.53, 3.34, 7.43, 3.45)))
    for side in (-1, 1):
        for deck in range(3):
            z = 7.45+deck*1.66
            back, front, span = -21+deck*2, 18-deck*1.7, 6.6-deck*.7
            if side == -1:
                model.taper("liner-white", (back, -span, z), (front, span, z+1.51), (.985, .98))
                model.box("liner-white", (back-.17, -span-.18, z+1.49), (front+.12, span+.18, z+1.66))
            edge = side*span*.995
            for x in range(round(back)+1, int(front), 2):
                model.box("liner-glass", (x, edge-.10, z+.48), (x+1.23, edge+.10, z+1.27))
            bow = front-.18
            for index in range(1, 6):
                y = side*span*index/6
                model.box("liner-glass", (bow-.12, y-.36, z+.48), (bow+.22, y+.36, z+1.28))
        for x in range(-18, 19, 2):
            y = side*(7.44 if x < 8 else 7.44-(x-8)*.148)
            model.box("liner-glass", (x, y-.22, 4.25), (x+.48, y+.22, 4.67))
        for x in (-15, -10, -5, 0, 5, 10):
            y = side*7.15
            model.taper("liner-orange", (x-1.94, y-.62, 9.4), (x+1.94, y+.62, 10.08), (.86, .98))
            model.box("liner-white", (x-1.29, y-.54, 10.07), (x+1.29, y+.54, 10.24))
            for offset in (-1.34, 1.34):
                model.beam("liner-white", (x+offset, side*5.3, 9.8), (x+offset, y, 10.61), .14)
    outer = [(x * 4.47, y * 3.27, 7.5+3.45*max(0, x/6.7)**3) for x, y in marine_outline(0)[::3]]
    for index, point in enumerate(outer):
        x,y,z = point
        a,b,c = outer[index-1]
        model.frustum("liner-white", (x,y), z, z+.78, .063, .042, 8)
        for dz in (.34, .78):
            model.beam("liner-white", (a,b,c+dz), (x,y,z+dz), .075)
    for x in (-10, 2):
        model.frustum("liner-white", (x, 0), 12.4, 13.3, 2.05, 1.93, 36)
        model.frustum("liner-red", (x, 0), 13.3, 17.85, 1.85, 1.50, 40)
        model.frustum("liner-black", (x, 0), 17.85, 19.04, 1.51, 1.48, 40)
    for x in (-17, 13, 21):
        z = 12 if x < 15 else 9
        model.frustum("liner-teak", (x, 0), z, z+6.5, .19, .091, 20)
        model.beam("liner-teak", (x, -2.65, z+4.9), (x, 2.65, z+4.9), .16)
        for y in (-3, 3):
            model.beam("liner-black", (x, 0, z+5.95), (x-2.8, y, z), .036)
    for x in (21, 24, 26):
        model.frustum("liner-white", (x, 0), 9.75, 10.72, .36, .3, 20)
        model.frustum("liner-black", (x, 0), 10.68, 10.83, .39, .39, 20)
    return model.finish({}).values()


def launch(pilot=False):
    model = Model()
    vessel(model, int(pilot))
    # The sprite's static wake is replaced by the continuous wake below.
    for key in list(model.parts):
        if key.startswith(("foam", "wake", "marine-surf", "marine-froth")):
            model.parts.pop(key)[0].free()
    if pilot:
        return model.finish({}).values()
    model.frustum("marine-steel", (-2.86, 0), 4.88, 7.72, .057, .026, 12)
    model.beam("marine-steel", (-2.86, -.72, 7.03), (-2.86, .72, 7.03), .044)
    for y in (-1.46, 1.46):
        model.beam("marine-thread", (-2.86, 0, 7.49), (-4.6, y, 1.98), .024)
    model.solid("coral", [(-2.87, 0, 7.67), (-4.03, -.12, 7.55), (-3.87, -.18, 7.15), (-2.87, 0, 7.22)], [(0,1,2,3)])
    return model.finish({}).values()


def terrain_finish(sunset):
    tree = MATERIALS["island-green"].node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    coords = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    foliage = noise(tree, coords, 1.7, 2)
    mottling = tree.nodes.new("ShaderNodeMixRGB")
    mottling.blend_type = "MULTIPLY"
    mottling.inputs[0].default_value = .65
    tree.links.new(bsdf.inputs["Base Color"].links[0].from_socket, mottling.inputs[1])
    tree.links.new(ramp(tree, foliage, ((.19, (.35, .45, .47, 1)), (.81, (1, 1, .87, 1)))), mottling.inputs[2])
    tree.links.new(mottling.outputs[0], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .45
    bump.inputs["Strength"].default_value = .38
    tree.links.new(foliage, bump.inputs["Height"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    for name in ("island-green", "island-distant"):
        tree = MATERIALS[name].node_tree
        camera = tree.nodes.new("ShaderNodeCameraData")
        mist = tree.nodes.new("ShaderNodeMapRange")
        mist.inputs["From Min"].default_value = 50
        mist.inputs["From Max"].default_value = 560
        mist.inputs["To Max"].default_value = .60
        tree.links.new(camera.outputs["View Distance"], mist.inputs["Value"])
        mist_color = tree.nodes.new("ShaderNodeEmission")
        mist_color.inputs[0].default_value = (.35, .23, .24, 1) if sunset else (.24, .42, .56, 1)
        mix = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(mist.outputs[0], mix.inputs[0])
        tree.links.new(tree.nodes.get("Principled BSDF").outputs[0], mix.inputs[1])
        tree.links.new(mist_color.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], tree.nodes.get("Material Output").inputs[0])


def terrain():
    model = Model()
    for number, (cx, cy, rx, ry, height) in enumerate((
        (-18, 215, 205, 103, 79), (174, 163, 113, 91, 60), (265, 62, 67, 39, 24),
        (383, -96, 55, 21, 17), (410, -50, 58, 24, 19),
    )):
        vertices: list[tuple[float, float, float]] = [(cx, cy, height-3)]
        faces: list[tuple[int, ...]] = []
        steps, sides = 27, 76
        for ring_index in range(1, steps+1):
            t = ring_index/steps
            for i in range(sides):
                a = math.tau*i/sides
                crags = 1+.15*math.sin(5*a+number)+.09*math.sin(9*a-1)
                x = cx + rx*t*crags*math.cos(a)
                y = cy + ry*t*crags*math.sin(a)
                z = height*(1-t)**1.2
                z += height*(.14*math.sin(a*4.2+t*19)+.075*math.sin(a*9.8-t*26))*math.sin(math.pi*t)
                z += height*.045*math.sin(x*1.19+y*.21)*math.sin(math.pi*t)-1.45
                vertices.append((x, y, z))
        for i in range(sides):
            faces.append((0, 1+i, 1+(i+1)%sides))
        for j in range(steps-1):
            for i in range(sides):
                first = 1+j*sides
                nxt = (i+1)%sides
                faces.append((first+i, first+sides+i, first+sides+nxt, first+nxt))
        model.solid("island-distant" if number > 2 else "island-green", vertices, faces, smooth=True)
    model.finish({})


def seawall(x, sunset):
    if sunset:
        return 12.5 + 8*(1-math.cos((x+14)*.035)) + .05*x
    return 12.5 + .0038*x*x


def promenade(sunset):
    model = Model()
    rng = Random(518)
    for x in range(-100, 149, 3):
        y0, y1 = seawall(x, sunset), seawall(x+3, sunset)
        inner = 14
        rings = [[(x, y0, z), (x+3, y1, z), (x+3, y1+inner, z), (x, y0+inner, z)]
                 for z in (-1.6, 2.35)]
        model.loft("wall-block", rings, smooth=False)
        model.loft("port_trim", [
            [(x, y0-.25, z), (x+3, y1-.25, z), (x+3, y1+inner+.1, z), (x, y0+inner+.1, z)]
            for z in (2.35, DECK)
        ], smooth=False)
        model.box("shore-lawn", (x, min(y0, y1)+inner-.2, -1.5),
                  (x+3, max(y1, y0)+135, DECK))
        if x % 9 == 2:
            model.frustum("liner-black", (x+.5, y0+1.25), DECK, DECK+.53, .38, .21, 16)
            model.frustum("liner-black", (x+.5, y0+1.25), DECK+.53, DECK+.64, .22, .30, 16)
        if x % 12 == 8:
            lantern(model, x+1, y0+3.1, DECK)
        if x % 6 == 2:
            sphere(model, "hedge", (x+.8, y0+10.7, DECK+.25), (1.4, 1, .66), IDENTITY)
            for j in range(9):
                sphere(model, ("flora-rose", "flora-pink", "flora-gold")[j%3],
                       (x+.8+rng.uniform(-1.3, 1.3), y0+10.7+rng.uniform(-.75, .75), DECK+rng.uniform(.47, .9)),
                       (.25, .22, .19), IDENTITY)
    if sunset:
        for x, y, half, depth in ((8, 26, 7, 5), (31, 25, 6, 6), (50, 28, 8, 7), (72, 34, 8, 7)):
            waiting_room(model, x, y, half, depth, 4.6, "vermilion")
    else:
        for x, y, half, depth, eave in ((-12, 24, 16, 7, 8.0), (-42, 32, 10, 7, 6.3), (20, 24, 10, 6, 5.8)):
            waiting_room(model, x, y, half, depth, eave, "vermilion")
        tower(model, place(13, 22, DECK), 17, "clay")
        for x, y in ((-63, 49), (-49, 53), (-31, 51), (-11, 49), (9, 41), (30, 42), (49, 47)):
            z = DECK+rng.uniform(3.5, 6.2)
            model.box("ivory", (x-5, y-4, DECK), (x+5, y+4, z))
            roof(model, place(x, y, z), 5.38, 4.41, 1.9, "clay")
            for offset in (-3.5, -.5, 2.5):
                model.box("jade", (x+offset, y-4.05, z-2.65), (x+offset+1.55, y-3.94, z-1))
    palms = (-8, 0, 16, 24, 41, 58, 74, 94) if sunset else (-62, -49, -33, -19, -1, 8, 27, 36, 47, 63)
    rows = [(x, seawall(x, sunset)+rng.uniform(7.0, 10.0)) for x in palms]
    plant_palms(rows, rng)
    if sunset:
        pier(model, -13, seawall(-13, True))
    else:
        pier(model, -43, seawall(-43, False))
    model.finish({})


def plant_palms(rows, rng):
    collection = bpy.context.scene.collection
    for variant, reach in enumerate((2.65, 3.25)):
        model = Model()
        palm(model, rng, Vector((0, 0, 0)), 6.8, (-.14, .15)[variant], reach, variant == 1)
        parts = tuple(model.finish({}).values())
        for index, (x, y) in enumerate(rows[variant::2]):
            scale = rng.uniform(.81, 1.22)
            placement = (
                Matrix.Translation((x, y, DECK))
                @ Matrix.Rotation(rng.random()*math.tau, 4, "Z")
                @ Matrix.Scale(scale, 4)
            )
            for part in parts:
                tree = part.copy() if index else part
                if index:
                    collection.objects.link(tree)
                tree.matrix_world = placement


def pier(model, x, edge):
    for i in range(17):
        y = edge-i*.65
        model.box("deck", (x-2.45, y-.61, 1.72), (x+2.45, y, 1.94))
        if i%4 == 0:
            for dx in (-2.34, 2.34):
                model.frustum("teak", (x+dx, y-.25), -1.5, 2.78, .25, .21, 14)
                model.frustum("rope", (x+dx, y-.25), 2.3, 2.42, .27, .27, 14)
                model.frustum("rope", (x+dx, y-.25), 2.43, 2.55, .27, .27, 14)
    for dx in (-2.22, 2.22):
        model.beam("wood", (x+dx, edge, 1.67), (x+dx, edge-10.98, 1.67), .31)
    for dx in (-1.36, 1.36):
        ring(model, x+dx, edge-11.1, 1.86, .42, life=True)
    lantern(model, x+2.12, edge-9.55, 1.95)


def setup(name: str) -> Callable[[float], None]:
    sunset = name == "ferry"
    if not sunset and name != "port":
        raise ValueError(f"Unknown harbor shot {name!r}")
    scene = bpy.context.scene
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .44 if sunset else .13
    MATERIALS.clear()
    for finish, color, options in (
        ("liner-white", "#f8eddb", {"metal": .11, "rough": .33}),
        ("liner-glass", "#16495e", {"metal": .35, "rough": .19}),
        ("liner-red", "#bb2d26", {"metal": .16, "rough": .33}),
        ("liner-orange", "#ed6129", {"rough": .39}),
        ("liner-black", "#1e2d30", {"metal": .22, "rough": .46}),
        ("liner-teak", "#9a6036", {"rough": .58, "bands": .37}),
        ("island-green", "#537e52", {"vary": .53, "grain": .09}),
        ("island-distant", "#657890", {"vary": .24, "grain": .06}),
        ("shore-lawn", "#638e37", {"vary": .44, "grain": .34}),
        ("wall-block", "#a99b80", {"blocks": .51, "grain": 2.4}),
        ("marble", "#e0d3b5", {}), ("deck", "#986039", {}), ("sand", "#d8b77e", {}),
        ("coping", "#dbcba9", {}), ("bronze", "#30353a", {"metal": .56}),
        ("gold", "#c49a54", {"metal": .64}), ("lamp", "#ffb651", {"glow": 1.65}), ("hedge", "#3d642c", {}),
        ("port_trim", "#dfbb87", {}), ("flora-pink", "#ff718c", {}),
        ("flora-rose", "#dc2845", {}), ("flora-gold", "#f9af37", {}),
    ):
        material(finish, color, **options)
    paints()
    finishes()
    atmosphere(scene, sunset)
    water_drift = ocean()
    terrain_finish(sunset)
    terrain()
    promenade(sunset)

    camera = bpy.data.cameras.new("Harbor dolly")
    camera.lens = 36 if sunset else 40
    camera.clip_end = 2200
    view = bpy.data.objects.new(camera.name, camera)
    scene.collection.objects.link(view)
    scene.camera = view

    root = bpy.data.objects.new("Vessel track", None)
    scene.collection.objects.link(root)
    for obj in launch() if sunset else liner():
        obj.parent = root
    wash, wash_drift = wake(24, -4.7, 1.42) if sunset else wake(36, -21.8, 4.7)
    if not sunset:
        pilot = bpy.data.objects.new("Pilot boat track", None)
        scene.collection.objects.link(pilot)
        pilot.scale = (.45, .45, .45)
        for obj in launch(pilot=True):
            obj.parent = pilot
        pilot_wash, pilot_drift = wake(13, -2.15, .64)

    def sample(q: float) -> None:
        if sunset:
            x = -3.8+14.5*q
            y = 1+.55*q
            view.location = (x-16.5+1.6*q, -8.9+1.3*q, 5.9-.34*q)
            target = (x+2.3, 1.48, 3.28)
        else:
            x = -3.7+8*q
            y = -.9+.75*q
            view.location = (50-3.25*q, -55+7.0*q, 24-1.9*q)
            target = (1.8+1.55*q, 9.15, 10.15)
            pilot_x, pilot_y, pilot_heading = -5+28*q, -17.8+7.0*q, .245
            pilot.location = (pilot_x, pilot_y, -.035)
            pilot.rotation_euler = (.021*math.sin(q*16), .014*math.cos(q*18), pilot_heading)
            pilot_wash.location = (pilot_x, pilot_y, 0)
            pilot_wash.rotation_euler.z = pilot_heading
            pilot_drift.default_value = (11*q, .35*q, 0)
        root.location = (x, y, -.10+.08*math.sin(q*math.tau*1.3))
        heading = .032 if sunset else .019
        root.rotation_euler = (.009*math.sin(q*7), .008*math.sin(q*11), heading)
        wash.location = (x, y, 0)
        wash.rotation_euler.z = heading
        water_drift.default_value = (-q*2.25, q*.62, q*.2)
        wash_drift.default_value = (q*10.6, q*.47, 0)
        view.rotation_euler = (Vector(target)-view.location).to_track_quat("-Z", "Y").to_euler()

    sample(0)
    return sample
