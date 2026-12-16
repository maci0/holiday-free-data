"""Pier departures, cargo handling, and an evening campsite in Blender."""

import math
from collections.abc import Callable
from itertools import pairwise
from random import Random

import bpy
import cinema_harbor as harbor
from campsite_render import bell_tent, picnic, ridge
from campsite_render import finishes as camp_finishes
from campsite_render import place as tent_place
from landmark_render import IDENTITY, MATERIALS, Model, material, sphere
from mathutils import Matrix, Vector
from palm_render import palm, palm_materials


def aim(camera, position, target):
    camera.location = position
    camera.rotation_euler = (Vector(target)-camera.location).to_track_quat("-Z", "Y").to_euler()


def axis(model, paint, start, end, base, tip, sides=12):
    direction = Vector(end)-Vector(start)
    frame = Matrix.Translation(start) @ direction.to_track_quat("Z", "Y").to_matrix().to_4x4()
    model.frustum(paint, (0, 0), 0, direction.length, base, tip, sides, frame)


def group(name, model, bevel=None):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for obj in model.finish(bevel or {}).values():
        obj.parent = root
    return root


def point_light(name, position, color, power, radius):
    data = bpy.data.lights.new(name, "POINT")
    data.color = color
    data.energy = power
    data.shadow_soft_size = radius
    light = bpy.data.objects.new(name, data)
    light.location = position
    bpy.context.scene.collection.objects.link(light)
    return light


def rope(model, paint, points, width):
    for start, end in pairwise(points):
        model.beam(paint, start, end, width)


def suitcase(model, x, y, footprint, height, paint, angle):
    a, b = footprint
    t = Matrix.Translation((x, y, 1.95)) @ Matrix.Rotation(angle, 4, "Z")
    model.box(paint, (-a, -b, 0), (a, b, height), t)
    for side in (-1, 1):
        for px in (-a*.66, a*.66):
            model.box("leather-strap", (px-.037, side*b-.022, .015), (px+.037, side*b+.022, height+.015), t)
            model.box("leather-strap", (px-.037, -b, height-.015), (px+.037, b, height+.016), t)
            model.box("case-hardware", (px-.058, side*b-.029, height*.72), (px+.058, side*b+.029, height*.82), t)
    for side in (-1, 1):
        model.box("case-hardware", (side*a-.085, -.10, height-.09), (side*a+.085, .1, height+.015), t)
    for dx in (-.14, .14):
        model.beam("leather-strap", (dx, 0, height), (dx, 0, height+.15), .041, t)
    model.beam("leather-strap", (-.14, 0, height+.15), (.14, 0, height+.15), .066, t)


def gull():
    model = Model()
    sphere(model, "gull-feather", (0, 0, .035), (.35, .122, .135), IDENTITY)
    sphere(model, "gull-feather", (.25, 0, .185), (.116, .096, .127), IDENTITY)
    axis(model, "gull-beak", (.33, 0, .17), (.48, 0, .145), .047, .006)
    model.solid("gull-grey", [(-.17, 0, .065), (-.50, -.109, .061), (-.54, 0, .059), (-.50, .109, .061)], [(0, 1, 2, 3)])
    for side in (-1, 1):
        sphere(model, "gull-dark", (.295, .085*side, .211), (.027, .014, .026), IDENTITY)
        axis(model, "gull-beak", (-.03, .06*side, -.047), (-.035, .081*side, -.25), .012, .009, 6)
        axis(model, "gull-beak", (-.035, .081*side, -.25), (.051, .099*side, -.254), .011, .004, 6)
        sphere(model, "gull-grey", (-.052, .084*side, .073), (.25, .061, .071), IDENTITY)
    return group("Gull perched at the pier", model)


def departure():
    ferry_pose = harbor.setup("ferry")
    scene = bpy.context.scene
    camera = scene.camera
    camera.data.lens = 37
    models = bpy.data.objects
    ferry = models["Vessel track"]
    wake = models["Kelvin wake ribbons"]
    for name, color, options in (
        ("case-ochre", "#b16e32", {"rough": .64, "bands": .42}),
        ("case-green", "#3b6c61", {"rough": .55}),
        ("leather-strap", "#542d1d", {"rough": .48, "grain": 7}),
        ("case-hardware", "#cfa75a", {"rough": .28, "metal": .82}),
        ("gull-feather", "#f1eee2", {"rough": .82}),
        ("gull-grey", "#97a4a9", {"rough": .85}),
        ("gull-dark", "#212a2c", {"rough": .38}),
        ("gull-beak", "#d9a03b", {"rough": .65}),
    ):
        material(name, color, **options)
    detail = Model()
    suitcase(detail, -12.86, 4.08, (.52, .21), .66, "case-ochre", .23)
    suitcase(detail, -12.15, 3.67, (.37, .205), .43, "case-green", -.22)
    bollard = (-13.74, 5.19)
    detail.frustum("liner-black", bollard, 1.94, 2.09, .34, .28, 16)
    detail.frustum("liner-black", bollard, 2.09, 2.61, .14, .13, 20)
    detail.frustum("liner-black", bollard, 2.60, 2.69, .22, .215, 20)
    x, y = bollard
    coil = [(x-.57 + (.32+.012*i/5)*math.cos(i*.18), y+.44 + (.32+.012*i/5)*math.sin(i*.18), 1.973+i*.0004)
            for i in range(128)]
    turns = [(x+.157*math.cos(i*.23), y+.157*math.sin(i*.23), 2.20+i*.0048) for i in range(65)]
    rope_path = [*coil, (x-.11, y+.34, 2.035), *turns]
    for start, end in pairwise(rope_path):
        axis(detail, "rope", start, end, .022, .022, 8)
    detail.finish({"case-ochre": .052, "case-green": .043})
    bird = gull()
    bird.location = (*bollard, 2.947)

    def pose(q):
        ferry_pose(q)
        ferry.location.x += 11 + 17*q
        ferry.location.y += 1.0
        wake.location.x += 11 + 17*q
        wake.location.y += 1.0
        bird.rotation_euler = (0, .035*math.sin(q*17), -1.52+.23*math.sin(q*9.6))
        aim(camera, (-18.9-.41*q, 4.52+.64*q, 3.55+.22*q), (6.7+6*q, .25+.24*q, 2.36+.15*q))

    return pose


def slatted_crate(model, x, y, z, sx, sy, height):
    model.box("cargo-wood", (x-sx, y-sy, z), (x+sx, y+sy, z+height))
    for side in (-1, 1):
        for row in range(5):
            top = z+height*(row+.9)/5
            floor = z+height*row/5
            model.box("cargo-plank", (x-sx, y+side*sy-.028, floor), (x+sx, y+side*sy+.028, top))
            model.box("cargo-plank", (x+side*sx-.028, y-sy, floor), (x+side*sx+.028, y+sy, top))
        for edge in (-1, 1):
            model.box("cargo-brace", (x+side*sx-.105, y+edge*sy-.099, z-.028),
                      (x+side*sx+.105, y+edge*sy+.099, z+height+.027))
        for dz in (.11, height-.12):
            model.box("cargo-brace", (x-sx, y+side*sy-.044, z+dz-.058),
                      (x+sx, y+side*sy+.044, z+dz+.058))
    for dx in (-.48, .48):
        model.box("cargo-brace", (x+sx*dx-.063, y-sy, z+height-.005),
                  (x+sx*dx+.063, y+sy, z+height+.049))


def cable(start, end):
    curve = bpy.data.curves.new("Hoist cable", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.bevel_depth = .021
    curve.bevel_resolution = 2
    spline = curve.splines.new("POLY")
    spline.points.add(1)
    curve.materials.append(MATERIALS["cable"])
    obj = bpy.data.objects.new(curve.name, curve)
    bpy.context.scene.collection.objects.link(obj)
    spline.points[0].co = (*start, 1)
    spline.points[1].co = (*end, 1)
    return spline.points[1]


def trade():
    base_pose = harbor.setup("port")
    scene = bpy.context.scene
    camera = scene.camera
    camera.data.lens = 35
    for obj in tuple(scene.objects):
        if (obj.parent and obj.parent.name in {"Vessel track", "Pilot boat track"}) or obj.name.startswith("Kelvin wake ribbons"):
            obj.hide_render = True
    for name, color, options in (
        ("merchant-hull", "#274f59", {"metal": .23, "rough": .4}),
        ("merchant-trim", "#efe1bb", {"rough": .54}),
        ("crane-steel", "#3c6e71", {"metal": .42, "rough": .39}),
        ("crane-wear", "#d39342", {"metal": .25, "rough": .52}),
        ("cargo-wood", "#694425", {"grain": 5, "bands": .44}),
        ("cargo-plank", "#b6844c", {"grain": 7, "bands": .63, "vary": .25}),
        ("cargo-brace", "#d7aa66", {"grain": 8, "bands": .57}),
        ("cable", "#222421", {"metal": .51, "rough": .42}),
    ):
        material(name, color, **options)
    m = Model()
    harbor.hull(m, "liner-red", ((2.40, 1.43, -.61, .17), (2.50, 1.78, .4, .46)))
    harbor.hull(m, "merchant-hull", ((2.50, 1.78, .4, .46), (2.69, 1.95, 2.92, 1.3), (2.72, 1.99, 3.09, 1.32)))
    harbor.hull(m, "merchant-trim", ((2.72, 1.99, 3.09, 1.32), (2.72, 1.99, 3.23, 1.32)))
    harbor.hull(m, "liner-teak", ((2.65, 1.86, 3.21, 1.32), (2.65, 1.86, 3.25, 1.32)))
    m.taper("merchant-trim", (-13.5, -2.82, 3.18), (-7.2, 2.82, 6.85), (.95, .91))
    m.taper("merchant-hull", (-13.73, -2.96, 6.72), (-6.97, 2.96, 7.0), (.96, .99))
    for i in range(5):
        y = -2.4+i*1.13
        m.box("marine-glass", (-7.51, y-.37, 5.48), (-7.17, y+.38, 6.46))
    for x in range(-12, -7):
        m.box("marine-glass", (x-.4, -2.67, 5.48), (x+.37, -2.52, 6.46))
    for z, top, paint in ((6.94, 7.63, "merchant-hull"), (7.63, 9.1, "liner-red"), (9.1, 9.39, "liner-black")):
        m.frustum(paint, (-11, 0), z, top, .88, .79, 28)
    for x, y in ((3, -1.5), (6, -.7), (8.9, 1.0), (2.8, 1.56), (-3.1, -.9), (-3.66, 1.94), (5.9, 1.65)):
        slatted_crate(m, x, y, 3.25, .77, .62, 1.22)
    for x in range(-12, 15, 2):
        y = -4.35 if x <= 5 else -4.35+(x-5)*.26
        m.frustum("merchant-trim", (x, y), 3.2, 4.05, .049, .041)
        if x > -12:
            m.beam("merchant-trim", (x-2, y-.13 if x>5 else y, 4.05), (x, y, 4.05), .071)
    freighter = group("Merchant freighter", m, {"cargo-plank": .016})
    freighter.location = (-1.8, 5.2, -.1)
    crane = Model()
    for x in (3.0, 7.0):
        for y in (13.1, 16.9):
            crane.box("crane-wear", (x-.57, y-.56, 2.56), (x+.57, y+.56, 2.92))
            crane.beam("crane-steel", (x,y,2.92), (5,15,13.9), .58)
    for z in (4.25, 6.5, 8.8):
        xside = 1.83-(z-3)*.169
        for side in (-1, 1):
            crane.beam("crane-steel", (5-xside,15+side*xside,z), (5+xside,15+side*xside,z), .27)
    crane.frustum("crane-steel", (5,15), 12.84, 14.42, 1.33, 1.24, 24)
    crane.box("crane-wear", (5.1, 13.1, 13.81), (6.84, 15.62, 15.6))
    crane.box("marine-glass", (5.17, 13.055, 14.46), (6.76, 13.15, 15.34))
    a, b = Vector((5, 15, 15.0)), Vector((-3.65, 2.6, 12.32))
    for side in (-1, 1):
        offset = Vector((side*.38, 0, 0))
        crane.beam("crane-steel", a+offset, b+offset, .26)
        crane.beam("crane-steel", a+offset+Vector((0,0,.8)), b+offset+Vector((0,0,.28)), .26)
        for i in range(8):
            lo, hi = a.lerp(b,i/8)+offset, a.lerp(b,(i+1)/8)+offset
            crane.beam("crane-wear", lo, hi+Vector((0,0,.79-.49*i/8)), .13)
    crane.frustum("crane-wear", (b.x,b.y), 12.15, 12.56, .36, .36, 18)
    rope(crane, "cable", [(4.92,13.26,4.78),(5.02,14.31,8.4),(5.09,14.82,13.62),
                          (5.02,14.85,15.65),(b.x,b.y,12.50)], .033)
    crane.box("crane-steel", (3.47,12.66,3.63), (6.32,14.52,3.93))
    crane.box("crane-wear", (3.42,12.86,3.94), (3.78,14.4,5.32))
    crane.box("crane-wear", (6.07,12.86,3.94), (6.43,14.4,5.32))
    crane.finish({})
    spool = Model()
    axis(spool, "crane-steel", (-1.06,0,0), (1.06,0,0), .42, .42, 32)
    for side in (-1,1):
        axis(spool, "crane-wear", (side*.86,0,0), (side*1.03,0,0), .59, .59, 36)
        for i in range(10):
            a = i*math.tau/10
            cy,cz = .48*math.cos(a),.48*math.sin(a)
            axis(spool,"crane-steel",(side*1.038,cy,cz),(side*1.092,cy,cz),.05,.049,6)
    coil = [(-.82+i*.0106, .441*math.cos(i*.44), .441*math.sin(i*.44)) for i in range(155)]
    rope(spool,"cable",coil,.033)
    winch = group("Belt-driven cargo winch",spool)
    winch.location = (4.92,13.7,4.66)
    crate = Model()
    slatted_crate(crate, 0, 0, -1.56, 1.22, .90, 1.49)
    for x in (-1.01, 1.01):
        for y in (-.77, .77):
            crate.beam("cable", (x, y, -.02), (0, 0, 1.40), .039)
    crate.frustum("crane-wear", (0,0), 1.27, 1.56, .15, .12, 14)
    load = group("Laden cargo hook", crate, {"cargo-plank": .025, "cargo-brace": .03})
    hanger = cable((b.x, b.y, 12.4), (b.x, b.y, 10))

    def pose(q):
        base_pose(q)
        freighter.location.z = -.10+.035*math.sin(7*q)
        freighter.rotation_euler.x = .004*math.sin(8*q)
        winch.rotation_euler.x = -4.4*q
        x, y, z = -3.65+.57*math.sin(.46+q*6.6), 2.6+.58*math.sin(q*5.4-.3), 8.12-1.64*q
        load.location = (x, y, z)
        load.rotation_euler = (.03*math.sin(6*q), .045*math.cos(7*q), .11*math.sin(q*5.2)-.08)
        hanger.co = (x, y, z+1.53, 1)
        aim(camera, (11.8-1.8*q, -11.7-.85*q, 8.2-.64*q), (-1.55, 4.3, 7.14-.33*q))

    return pose


def lantern(model, center, scale=1):
    x, y, z = center
    frame = Matrix.Translation(center) @ Matrix.Scale(scale, 4)
    for floor, top, base, diameter in ((0,.075,.32,.33), (.075,.18,.26,.22), (.64,.72,.23,.31), (.72,.83,.31,.073)):
        model.frustum("camp-metal", (0,0), floor, top, base, diameter, 12, frame)
    model.frustum("camp-lantern", (0,0), .18, .64, .225, .24, 12, frame)
    for i in range(6):
        a = math.tau*i/6
        sx, sy = math.cos(a), math.sin(a)
        model.beam("camp-metal", (.23*sx,.23*sy,.18), (.25*sx,.25*sy,.66), .033, frame)
    handle = [(x+.28*scale*math.cos(a), y, z+scale*(.71+.33*math.sin(a)))
              for a in (math.pi*i/18 for i in range(19))]
    rope(model, "camp-metal", handle, .036*scale)


def benches(model):
    t = Matrix.Translation((-2.35, 2.35, 0)) @ Matrix.Rotation(-.39, 4, "Z")
    for x in (-.98, .98):
        for side in (-1, 1):
            model.beam("camp-wood", (x,side*.56,0), (x,-side*.45,.88), .145, t)
    for y in (-.38,-.19,0,.19,.38):
        model.box("camp-wood", (-1.28,y-.087,.83), (1.28,y+.087,.98), t)
    lantern(model, tuple(t @ Vector((-.75, -.1, .981))))
    for x in (.05,.61):
        p = t @ Vector((x,-.18,.975))
        model.frustum("camp-enamel", tuple(p.xy), p.z, p.z+.24, .106, .128, 20)
        model.frustum("camp-coffee", tuple(p.xy), p.z+.235, p.z+.245, .119, .120, 20)
        handle = [(p.x+.123+.085*math.cos(a),p.y,p.z+.133+.073*math.sin(a))
                  for a in (math.pi*(i/15-.5) for i in range(16))]
        rope(model, "camp-enamel", handle, .029)
    for x,y,angle in ((1.3,2.91,-.26),(1.25,-2.49,.38)):
        t = Matrix.Translation((x,y,0)) @ Matrix.Rotation(angle,4,"Z")
        for dy in (-.25, .25):
            for dx in (-.80,.80):
                model.beam("camp-wood", (dx,dy,0), (dx,dy*.73,.47), .127, t)
        for dy in (-.25,0,.25):
            model.box("camp-wood", (-1.0,dy-.114,.45), (1.0,dy+.114,.55), t)


def blade_patch(model):
    rng = Random(42)
    for _ in range(1600):
        x, y = rng.uniform(-15, 25), rng.uniform(-5.7, 14)
        if (x*.98)**2 + (y-.45)**2 < 7 or rng.random() > (.39+.33*math.sin(x*.8+y*.42)):
            continue
        for _ in range(rng.randint(4, 9)):
            dx, dy = rng.uniform(-.28,.28), rng.uniform(-.28,.28)
            width, height = rng.uniform(.012,.048), rng.uniform(.10,.34)
            lean = rng.uniform(-.2,.23)
            model.solid(rng.choice(("leaf-green","leaf-olive","leaf-lime")),
                        [(x+dx-width,y+dy,.021),(x+dx+width,y+dy,.021),(x+dx+lean,y+dy+.06,height)],
                        [(0,1,2)])


def flame_mesh(seed, coating):
    rng = Random(seed)
    vertices, polygons = [], []
    for layer in range(8):
        t = layer/7
        radius = (.08 + .30*(math.sin(math.pi*min(.99,t+.18))**1.25))*(1-t*.96)
        for side in range(10):
            a = math.tau*side/10
            r = radius*rng.uniform(.74,1.22)
            vertices.append((r*math.cos(a)+.20*t*t, r*math.sin(a)+.07*math.sin(t*6+seed), t))
            if layer:
                ring = layer*10
                nxt = (side+1)%10
                polygons.append((ring-10+side,ring-10+nxt,ring+nxt,ring+side))
    mesh = bpy.data.meshes.new("Flame tongue")
    mesh.from_pydata(vertices, [], polygons)
    for face in mesh.polygons:
        face.use_smooth = True
    mesh.materials.append(coating)
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def flame_shader(name, warm, cool, power):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    coords = tree.nodes.new("ShaderNodeTexCoord")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coords.outputs["Generated"], split.inputs[0])
    color = harbor.ramp(tree, split.outputs["Z"], ((.02, warm), (.41, warm), (1, cool)))
    emit = tree.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = power
    tree.links.new(color, emit.inputs["Color"])
    haze = harbor.ramp(tree, split.outputs["Z"], ((.45, (0,0,0,1)), (1, (.78,.78,.78,1))))
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(haze, mix.inputs[0])
    tree.links.new(emit.outputs[0], mix.inputs[1])
    tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes.get("Material Output").inputs["Surface"])
    return mat


def fire(center):
    x,y = center
    model = Model()
    rng = Random(282)
    for i in range(14):
        angle = i*math.tau/14
        r = rng.uniform(.70,.81)
        sphere(model, "stone", (x+r*math.cos(angle),y+r*math.sin(angle),.073),
               (rng.uniform(.14,.25),rng.uniform(.16,.25),rng.uniform(.12,.22)), IDENTITY)
    for i in range(7):
        a = i*math.pi/7 + .2
        dx, dy = .69*math.cos(a), .69*math.sin(a)
        base = (x+dx,y+dy,.16+i*.015)
        end = (x-dx,y-dy,.22+i*.026)
        axis(model, "ember-log", base, end, .107,.095)
        dx,dy = (end[0]-base[0])*.22, (end[1]-base[1])*.22
        axis(model, "fire-coal", (x-dx,y-dy,.203+i*.027),(x+dx,y+dy,.222+i*.028),.11,.115)
    model.finish({})
    shades = (
        flame_shader("Orange flame", (1,.29,.007,1), (.58,.035,.001,1), 2.4),
        flame_shader("Yellow flame", (1,.54,.048,1), (.94,.16,.004,1), 3.9),
    )
    flames = [flame_mesh(i,shades[i%2]) for i in range(15)]
    source = point_light("Firelight", (x,y,.83), (1,.36,.10), 540, .65)
    ember = Model()
    ember.solid("fire-coal", [(0,0,.1),(0,0,-.1),(.035,0,0),(0,.035,0),(-.035,0,0),(0,-.035,0)],
                [(0,2,3),(0,3,4),(0,4,5),(0,5,2),(1,3,2),(1,4,3),(1,5,4),(1,2,5)])
    spark = next(iter(ember.finish({}).values()))
    sparks = [spark]
    for _ in range(38):
        copy = spark.copy()
        bpy.context.scene.collection.objects.link(copy)
        sparks.append(copy)
    particles = [(rng.random(),rng.uniform(.13,.84),rng.uniform(0,math.tau),rng.uniform(1.2,3.4),
                  rng.uniform(.40,1.0)) for _ in sparks]

    def flicker(q):
        time = 3.2*q
        for i,obj in enumerate(flames):
            angle = math.tau*i/15
            phase = time*(11.4+(i%3)*2.15)+i*2.84
            radius = .12+.16*(i%3)/2
            obj.location = (x+radius*math.cos(angle)+.08*math.sin(phase),
                            y+radius*math.sin(angle)+.055*math.cos(phase*.8), .165+.026*(i%6))
            obj.scale = (.73+.16*math.sin(phase), .64+.18*math.cos(phase*.83),
                         .43+.46*math.sin(phase*.64)**2+.19*(i%3))
            obj.rotation_euler = (.22*math.sin(phase*.6), .24*math.cos(phase*.75), angle+q)
        for obj,(phase,speed,a,reach,size) in zip(sparks, particles, strict=True):
            t = (phase+time*speed)%1
            lift = reach*t**.69
            obj.location = (x+.28*math.cos(a)+.53*t+.34*t*math.cos(8*t+a),
                            y+.28*math.sin(a)+.42*t*math.sin(7*t+a), .56+lift)
            scale = size*math.sin(math.pi*t)**.73
            obj.scale = (.55*scale,.55*scale,scale*(.86+t))
            obj.rotation_euler = (.12, .18, a)
        source.data.energy = 470+88*math.sin(time*17)+46*math.sin(time*29+.4)

    return flicker


def campsite():
    scene = bpy.context.scene
    MATERIALS.clear()
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .21
    harbor.atmosphere(scene, sunset=True)
    bpy.data.lights["Maritime sunlight"].energy = 1.25
    camp_finishes()
    palm_materials()
    for name,color,options in (
        ("camp-sand","#c29661",{"grain":2.5,"vary":.39}),
        ("camp-wood","#815337",{"grain":5,"bands":.48}),
        ("camp-metal","#403929",{"rough":.34,"metal":.67}),
        ("camp-enamel","#e1dfcb",{"rough":.40,"metal":.32}),
        ("camp-coffee","#371c15",{"rough":.24}),
        ("camp-lantern","#ffab39",{"glow":4.0,"rough":.35}),
        ("ember-log","#342b23",{"grain":9,"bands":.52}),
        ("fire-coal","#e03608",{"glow":3.7,"vary":.53,"grain":8}),
        ("island-green","#526e4a",{"grain":.13,"vary":.54}),
        ("island-distant","#756684",{"grain":.18,"vary":.24}),
    ):
        material(name,color,**options)
    harbor.terrain_finish(True)
    harbor.terrain()
    water = harbor.ocean()
    bpy.data.objects["open-ocean"].location.z = -.78
    m = Model()
    floor = []
    for i in range(33):
        x = -36+i*3.4
        coast = -6.1-.6*math.sin(i*.34)
        floor.append((x,coast-1.6,-.91))
        floor.append((x,coast+.36,0))
        floor.append((x,12+.77*math.sin(i*.37),0))
        floor.append((x,103,.28))
    faces = [(i,i+4,i+5,i+1) for i in range(len(floor)-4) if i%4 != 3]
    m.solid("camp-sand", floor, faces, smooth=True)
    ridge(m, tent_place(3.2,4.01,2.80), 2.64, 2.01, 2.88,"canvas-gold","canvas-ochre")
    ridge(m, tent_place(6.3,-2.44,3.43), 2.04, 1.67, 2.25,"canvas-foam","canvas-teal")
    bell_tent(m, tent_place(11.9,4.9,2.96),2.54,4.42,-.22)
    picnic(m, 1.35, 4.6, .19)
    benches(m)
    lantern(m, (2.15,4.70,.35),.74)
    rope(m,"camp-metal",
         [(-4.6,6.11,4.75),(-.1,6.33,3.52),(4.42,6.47,3.27),(8.9,6.62,4.54)], .037)
    for x,y,z in ((-3.2,6.18,4.11),(-1.9,6.24,3.68),(-.55,6.31,3.29),(1.2,6.37,3.05),
                  (3.15,6.43,2.94),(4.84,6.49,3.07),(6.45,6.52,3.51),(8.06,6.58,3.96)):
        lantern(m,(x,y,z),.38)
    for x,y,z in ((-4.6,6.11,4.75),(8.9,6.62,4.54)):
        m.frustum("camp-wood",(x,y),-.05,z+.24,.085,.071,9)
    blade_patch(m)
    rng = Random(52)
    m.finish({"camp-wood": .022})
    coconut_palm = Model()
    palm(coconut_palm,rng,Vector((0,0,0)),13.2,-.14,5.82,True)
    parts = tuple(coconut_palm.finish({}).values())
    collection = scene.collection
    for index, (x,y,scale) in enumerate(((-5.5,7.1,.48),(8.8,8.3,.54),(15.5,7.0,.47),(17.1,-3.6,.44))):
        location = Matrix.Translation((x,y,0)) @ Matrix.Rotation(index*1.68,4,"Z") @ Matrix.Scale(scale,4)
        for original in parts:
            obj = original.copy() if index else original
            if index:
                collection.objects.link(obj)
            obj.matrix_world = location
    point_light("Lantern glow", (-3.25,2.33,1.35),(1,.48,.15),96, .44)
    point_light("Tent lantern glow",(2.1,4.7,1.0),(1,.56,.25),125,.47)
    point_light("Twilight fill",(-7.4,-5.55,7.5),(.32,.63,1),650,6)
    flicker = fire((.10,.53))
    optics = bpy.data.cameras.new("Campsite camera")
    optics.lens = 36
    optics.clip_end = 1900
    camera = bpy.data.objects.new(optics.name,optics)
    scene.collection.objects.link(camera)
    scene.camera = camera

    def pose(q):
        aim(camera,(-9.7+.67*q,-6.15+.74*q,3.0-.25*q),(1.75,.18,1.51))
        flicker(q)
        water.default_value = (-q*1.8,.35*q,0)

    return pose


def setup(name: str) -> Callable[[float], None]:
    builders = {"abende": departure, "abgeld": trade, "abcamper": campsite}
    pose = builders[name]()
    pose(0)
    return pose
