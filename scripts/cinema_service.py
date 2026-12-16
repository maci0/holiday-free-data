"""Close-ups for the storeroom, tavern and hotel news reports."""

from math import cos, pi, sin, sqrt, tau
from random import Random

import bpy
from mathutils import Vector


def material(label, color, roughness=.45, metal=0., transmission=0., emission=0., grain=None):
    mat = bpy.data.materials.new(label)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    for key, value in (
        ("Base Color", (*color, 1)), ("Roughness", roughness),
        ("Metallic", metal), ("Transmission Weight", transmission),
        ("Emission Color", (*color, 1)), ("Emission Strength", emission),
    ):
        shader.inputs[key].default_value = value
    if grain:
        scale, stretch, variation, distance = grain
        tex = tree.nodes.new("ShaderNodeTexCoord")
        mapping = tree.nodes.new("ShaderNodeVectorMath")
        mapping.operation = "MULTIPLY"
        mapping.inputs[1].default_value = stretch
        tree.links.new(tex.outputs["Generated"], mapping.inputs[0])
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3.
        tree.links.new(mapping.outputs[0], noise.inputs[0])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        for item, level in zip(ramp.color_ramp.elements, (1 - variation, 1 + variation)):
            item.color = (*(min(1, c * level) for c in color), 1)
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .32
        bump.inputs["Distance"].default_value = distance
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def mesh(label, verts, faces, mat, smooth=False):
    data = bpy.data.meshes.new(label)
    data.from_pydata(verts, [], faces)
    data.update()
    data.materials.append(mat)
    obj = bpy.data.objects.new(label, data)
    bpy.context.scene.collection.objects.link(obj)
    if smooth:
        for face in data.polygons:
            face.use_smooth = True
    return obj


def box(label, center, size, mat, bevel=.025):
    sx, sy, sz = (value / 2 for value in size)
    obj = mesh(label,
               [(x*sx, y*sy, z*sz) for z in (-1, 1) for x, y in
                ((-1, -1), (1, -1), (1, 1), (-1, 1))],
               [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6),
                (3, 0, 4, 7), (4, 5, 6, 7)], mat)
    obj.location = center
    if bevel:
        edges = obj.modifiers.new("Soft edges", "BEVEL")
        edges.width = bevel
        edges.segments = 2
        obj.modifiers.new("Surface normals", "WEIGHTED_NORMAL")
    return obj


def lathe(label, at, profile, mat, sides=36):
    verts = [(r * cos(tau*i/sides), r * sin(tau*i/sides), z)
             for r, z in profile for i in range(sides)]
    faces = [(j*sides+i, j*sides+(i+1) % sides,
              (j+1)*sides+(i+1) % sides, (j+1)*sides+i)
             for j in range(len(profile)-1) for i in range(sides)]
    obj = mesh(label, verts, faces, mat, True)
    obj.location = at
    return obj


def ellipsoid(label, at, size, mat, sides=20):
    obj = lathe(label, at, [(max(.0001, sin(pi*i/10)), -cos(pi*i/10))
                           for i in range(11)], mat, sides)
    obj.scale = size
    return obj


def curve(label, paths, radius, mat):
    data = bpy.data.curves.new(label, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 2
    data.materials.append(mat)
    for vertices in paths:
        spline = data.splines.new("POLY")
        spline.points.add(len(vertices) - 1)
        for point, (x, y, z, width) in zip(spline.points, vertices):
            point.co = (x, y, z, 1)
            point.radius = width
    obj = bpy.data.objects.new(label, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def group(label):
    obj = bpy.data.objects.new(label, None)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def light(label, at, target, watts, size, color):
    data = bpy.data.lights.new(label, "AREA")
    data.energy, data.size, data.color = watts, size, color
    obj = bpy.data.objects.new(label, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = at
    aim(obj, target)


def camera(lens, aperture):
    data = bpy.data.cameras.new("News insert lens")
    data.lens = lens
    data.clip_start = .02
    data.dof.use_dof = True
    data.dof.aperture_fstop = aperture
    obj = bpy.data.objects.new("News insert camera", data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    return obj


def frame(cam, at, subject, focus=None):
    cam.location = at
    aim(cam, subject)
    cam.data.dof.focus_distance = (Vector(focus or subject) - cam.location).length


def smooth(q):
    q = max(0., min(1., q))
    return q*q*(3 - 2*q)


def storeroom():
    rng = Random(215)
    concrete = material("Worn concrete", (.235, .190, .137), .85,
                        grain=(36, (3, 3, 1), .82, .055))
    mortar = material("Dusty lime mortar", (.19, .135, .092), .85)
    bricks = [material("Fired storage brick", color, .84, grain=(12, (2, 1, 1), .5, .033))
              for color in ((.36, .166, .083), (.292, .128, .067), (.41, .206, .115))]
    wood = material("Rough-sawn pine", (.32, .158, .061), .75,
                    grain=(18, (.32, 7, 7), .89, .04))
    strap = material("Weathered iron", (.083, .080, .064), .47, .72)
    fur = material("Agouti coat", (.116, .077, .047), .80,
                   grain=(32, (.62, 2, 3), .74, .005))
    guard = material("Coarse guard hairs", (.149, .107, .071), .74)
    belly = material("Paler throat fur", (.218, .159, .111), .84)
    skin = material("Warm grey skin", (.229, .099, .078), .61,
                    grain=(31, (1, 1, 1), .43, .012))
    inner = material("Thin pink ear", (.27, .112, .089), .60,
                     grain=(31, (1, 1, 1), .48, .007))
    black = material("Black eyes and nose", (.013, .008, .006), .23)
    whisker = material("Ivory whisker tips", (.62, .53, .38), .47)
    cheese = material("Torn Swiss cheese", (.96, .568, .122), .64,
                      grain=(24, (1, 1, 1), .48, .023))
    box("Pantry floor", (0, 0, -.08), (10, 8, .16), concrete)
    box("Mortar backing", (0, 2.05, 1.1), (9, .18, 2.4), mortar)
    for row in range(9):
        for col in range(15):
            box("Brick", ((col - 7 + .5*(row % 2))*.56, 1.93, .11+row*.235),
                (.547, .18, .220), rng.choice(bricks), .019)
    for x, y, z in ((-.92, 1.19, 0), (1.95, 1.49, 0), (1.95, 1.49, .85)):
        box("Dark crate interior", (x, y, z+.38), (1.51, .79, .72), mortar)
        for j in range(5):
            box("Crate plank", (x, y-.42, z+.09+.151*j), (1.58, .11, .138), wood, .016)
        for sign in (-1, 1):
            box("Crate batten", (x+.64*sign, y-.50, z+.395), (.126, .11, .80), wood)
            for j in range(4):
                ellipsoid("Crate nail", (x+.64*sign, y-.562, z+.09+j*.18),
                          (.020, .009, .020), strap, 10)
        for j in range(5):
            box("Crate lid", (x, y-.36+j*.181, z+.78), (1.60, .166, .085), wood)
    xy = ((.39, -.37), (.86, -.64), (1.01, -.14))
    wedge = mesh("Dropped cheese wedge", [(x, y, z) for z in (.025, .196) for x, y in xy],
                 [(2, 1, 0), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (3, 4, 5)], cheese)
    for i in range(13):
        a, b = rng.uniform(.10, .66), rng.uniform(.10, .26)
        x = xy[0][0] + a*(xy[1][0]-xy[0][0]) + b*(xy[2][0]-xy[0][0])
        y = xy[0][1] + a*(xy[1][1]-xy[0][1]) + b*(xy[2][1]-xy[0][1])
        r = rng.uniform(.012, .038)
        cutter = ellipsoid("Cheese eye cutter", (x, y, .199), (r, r*.82, r*.71), cheese, 18)
        pore = wedge.modifiers.new("Cheese eye", "BOOLEAN")
        pore.object = cutter
        bpy.context.view_layer.objects.active = wedge
        bpy.ops.object.modifier_apply(modifier=pore.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
    bevel = wedge.modifiers.new("Soft torn edges", "BEVEL")
    bevel.width, bevel.segments = .023, 3
    for i in range(26):
        x, y = rng.uniform(.25, 1.2), rng.uniform(-.87, -.20)
        r = rng.uniform(.009, .029)
        ellipsoid("Cheese crumb", (x, y, r*.51), (r, r*.7, r*.58), cheese, 10)

    rat = group("Rat torso rig")
    head = group("Head and snout")
    head.parent = rat
    body_parts = [
        ((-.21, 0, .36), (.49, .237, .255), fur),
        ((.07, 0, .33), (.35, .206, .204), fur),
        ((.03, 0, .238), (.31, .157, .095), belly),
    ]
    for location, scale, mat in body_parts:
        ellipsoid("Rat torso", location, scale, mat).parent = rat
    head_parts = [
        ((.11, 0, .001), (.244, .170, .166), fur),
        ((.248, 0, -.054), (.197, .116, .107), fur),
        ((.321, 0, -.097), (.131, .083, .061), belly),
    ]
    for location, scale, mat in head_parts:
        ellipsoid("Head profile", location, scale, mat).parent = head

    for rig, parts in ((rat, body_parts), (head, head_parts)):
        hairs = []
        for (cx, cy, cz), (sx, sy, sz), mat in parts:
            for i in range(650 if rig == rat else 320):
                z, a = rng.uniform(-.70, 1), rng.uniform(0, tau)
                r = sqrt(1-z*z)
                x, y = r*cos(a), r*sin(a)
                start = (cx+sx*x, cy+sy*y, cz+sz*z)
                length = rng.uniform(.010, .029)
                tip = (start[0] - length*.82, start[1] + y*length*.39, start[2] + z*length*.65)
                hairs.append([(*start, 1.), (*tip, .12)])
        curve("Individual guard hairs", hairs, .00135, guard).parent = rig

    ellipsoid("Glossy soft nose", (.432, 0, -.069), (.045, .056, .034), black).parent = head
    whiskers = []
    ears = []
    paws = []
    for sign in (-1, 1):
        ear = group("Mobile pinna")
        ear.parent = head
        ear.location = (.005, sign*.124, .097)
        ears.append(ear)
        ellipsoid("Pinna rim", (-.018, sign*.022, .070),
                  (.094, .042, .121), fur).parent = ear
        ellipsoid("Pinna concha", (-.010, sign*.060, .085),
                  (.073, .013, .091), inner).parent = ear
        ellipsoid("Bright dark eye", (.206, sign*.143, .014),
                  (.034, .021, .034), black).parent = head
        ellipsoid("Whisker pad", (.324, sign*.061, -.073),
                  (.083, .061, .056), belly).parent = head
        paths = []
        for i in range(12):
            start = (.34 + rng.uniform(-.045, .042), sign*.095, -.079 + rng.uniform(-.036, .031))
            paths.append([(start[0] + j*(.013-i*.0018), start[1] + sign*j*(.024 + .0007*i),
                           start[2] + j*(.012 - i*.0024) + .007*sin(j*.4), 1 - .92*j/9)
                          for j in range(10)])
        fan = curve("Whisker fan", paths, .0019, whisker)
        fan.parent = head
        whiskers.append(fan)
        for x in (-.44, .18):
            leg = group("Animated leg")
            leg.parent = rat
            leg.location = (x, sign*.128, 0)
            paws.append((leg, x, sign))
            ellipsoid("Furred leg", (-.007, sign*.025, .174), (.100, .066, .147), fur).parent = leg
            ellipsoid("Bare toes", (.066, sign*.044, .047), (.086, .049, .029), skin).parent = leg
            for i in range(3):
                ellipsoid("Separate toe", (.125, sign*.045+(i-1)*.021, .033),
                          (.039, .012, .012), skin, 12).parent = leg

    tail = curve("Tapered rat tail", [[(-.58-i*.04, 0, .14, 1-.95*i/22) for i in range(23)]],
                 .059, skin)
    tail.parent = rat
    light("Storeroom door daylight", (-1.3, -2.6, 2.65), (0, 0, .2), 385, 1.7, (.68, .83, 1))
    light("Warm pantry practical", (2.0, .90, 1.9), (0, 0, .2), 345, 1.05, (1, .55, .29))
    cam = camera(51, 6.6)

    def pose(q):
        run = smooth(q/.58)
        pause = smooth((q-.56)/.38)
        gait = sin(tau*q*9) * (1-smooth((q-.48)/.12))
        rat.location = (-1.65 + 1.43*run + .13*pause, .27 - .54*run, .018*abs(gait))
        rat.rotation_euler.z = -.22 - .12*sin(pi*run) + .15*pause
        head.location = (.19 + .095*pause, 0, .372-.103*pause)
        head.rotation_euler.y = .12*pause + .058*sin(tau*q*12)*pause
        for i, ear in enumerate(ears):
            ear.rotation_euler.x = .10*sin(tau*q*7 + i)
        for fan in whiskers:
            fan.rotation_euler.z = .05*sin(tau*q*17)
        for leg, x, sign in paws:
            stride = sign * gait * (1 if x > 0 else -1)
            reach = .15*pause if x > 0 and sign < 0 else 0
            leg.location.z = .065*max(0, stride)
            leg.location.x = x + .115*stride + reach
        for i, point in enumerate(tail.data.splines[0].points):
            t = i/22
            point.co = (-.58-.89*t, .29*t*sin(tau*q*2.8-t*4.8), .035+.16*(1-t)**5, 1)
        frame(cam, (-.78+.86*run, -2.45+.36*run, .78-.16*pause),
              (-1.42 + 1.58*run+.23*pause, -.012-.17*run, .28),
              (rat.location[0]+.25, rat.location[1], .31))

    return pose



def tavern():
    rng = Random(662)
    oak = material("Polished tavern oak", (.235, .08, .022), .32,
                   grain=(15, (.31, 7, 6), .84, .035))
    dark = material("Dark backbar", (.073, .029, .016), .48)
    blue = material("Blue enamel tiles", (.051, .205, .206), .28,
                    grain=(8, (1, 1, 1), .51, .009))
    brass = material("Brass tap fittings", (.58, .286, .061), .28, .8)
    stone = material("Absorbent slate coasters", (.077, .086, .080), .68,
                     grain=(20, (1, 1, 1), .68, .019))
    glass = material("Heavy mug glass", (.93, .98, 1), .073, transmission=1)
    beer = material("Honey amber lager", (.79, .306, .045), .14, transmission=.81)
    beer_shader = beer.node_tree.nodes.get("Principled BSDF")
    beer_shader.inputs["IOR"].default_value = 1.34
    foam = material("Textured lager foam", (.98, .895, .638), .51,
                    grain=(38, (1, 1, 1), .16, .017))
    green = material("Bottle green", (.075, .188, .073), .22, transmission=.46)
    brown = material("Bottle amber", (.237, .098, .027), .19, transmission=.41)
    label = material("Paper bottle label", (.71, .535, .281), .82)
    bulb = material("Amber pendant glass", (1, .46, .12), .32, emission=3.4)
    box("Bar counter", (0, 0, -.15), (10, 3.2, .3), oak, .06)
    for i in range(4):
        box("Counter seam", (0, .38+i*.27, .001), (9, .009, .005), dark, .002)
    box("Backbar backing", (0, 2.28, 1.06), (10, .12, 3.3), dark)
    for row in range(5):
        for col in range(20):
            box("Glazed wall tile", ((col-9.5)*.44, 2.19, .122+row*.26),
                (.428, .05, .248), blue, .021)
    for z in (1.15, 1.83):
        box("Bottle shelf", (0, 2.02, z), (9.4, .53, .12), oak)
        for i in range(25):
            x, y, h = (i-12)*.34 + rng.uniform(-.04, .04), rng.uniform(1.85, 2.04), rng.uniform(.22, .44)
            lathe("Bottle silhouette", (x, y, z+.061),
                  [(0, 0), (.075, 0), (.08, .035), (.08, .67*h),
                   (.038, .76*h), (.034, h), (.040, h+.02), (0, h+.02)],
                  rng.choice((green, brown)), 24)
            lathe("Bottle label band", (x, y, z+.061), [(.0807, .12*h), (.0807, .48*h)], label, 20)
    for x in (-2.3, .0, 2.3):
        lathe("Pendant shade", (x, 1.5, 2.27),
              [(.22, 0), (.25, .04), (.19, .12), (.064, .26), (.052, .31)], brass)
        ellipsoid("Glowing pendant globe", (x, 1.5, 2.25), (.17, .17, .068), bulb)
    for i in range(3):
        x = 1.38 + i*.30
        lathe("Bar tap tower", (x, .67, 0), [(0, 0), (.16, 0), (.14, .065), (.052, .078),
              (.047, .57), (.081, .61), (.081, .67), (0, .698)], brass)
        curve("Angled nozzle", [[(x, .69, .63, 1), (x, .54, .63, 1), (x, .49, .57, 1),
                                   (x, .49, .50, 1)]], .042, brass)
        ellipsoid("Polished tap lever", (x, .62, .78), (.050, .049, .139), oak)

    mugs = []
    bubbles = []
    streaks = []
    for idx, (x, y) in enumerate(((-.34, -.38), (.31, -.13), (-.83, .37))):
        mug = group("Handled lager mug")
        mugs.append((mug, x, y))
        lathe("Slate coaster", (x, y, 0), [(0, .004), (.26, .004), (.27, .014), (.265, .031),
              (0, .031)], stone)
        lathe("Mug inner and outer shell", (0, 0, 0),
              [(0, .005), (.180, .005), (.194, .024), (.197, .06), (.204, .34), (.214, .550),
               (.217, .579), (.210, .591), (.202, .589), (.196, .570), (.188, .34),
               (.178, .104), (.167, .069), (0, .063)], glass, 64).parent = mug
        lathe("Amber lager meniscus", (0, 0, 0),
              [(0, .070), (.167, .070), (.175, .105), (.186, .335), (.193, .517), (.187, .526),
               (0, .523)], beer, 56).parent = mug
        path = [[(.212 + .154*sin(pi*i/27), 0, .494 - .361*i/27, 1) for i in range(28)]]
        handle = curve("Rounded glass handle", path, .041, glass)
        handle.parent = mug
        for i in range(12):
            a = tau*i/12
            ellipsoid("Pressed mug flute", (.178*cos(a), .178*sin(a), .121),
                      (.024, .024, .102), glass, 12).parent = mug
        ellipsoid("Crown of beer foam", (0, 0, .549), (.198, .200, .085), foam, 36).parent = mug
        for i in range(75):
            a, r = rng.uniform(0, tau), sqrt(rng.uniform(0, 1))*.197
            size = rng.uniform(.008, .027)
            ellipsoid("Fine foam cells", (r*cos(a), r*sin(a), .560 + .057*(1-(r/.202)**2)),
                      (size, size, size*.58), foam, 10).parent = mug
        for i in range(24):
            a, r = rng.uniform(0, tau), rng.uniform(.116, .176)
            size = rng.uniform(.003, .009)
            bubble = ellipsoid("Rising carbonation", (r*cos(a), r*sin(a), 0), (size, size, size),
                               foam, 10)
            bubble.parent = mug
            bubbles.append((bubble, rng.random(), rng.uniform(.48, 1.1)))
        if idx < 2:
            for i in range(13):
                a = -pi*.49 + rng.uniform(-.42, .39)
                r = rng.uniform(.207, .217)
                dot = ellipsoid("Overflowing lacy froth", (r*cos(a), r*sin(a), .55),
                                (.014, .016, .025), foam, 12)
                dot.parent = mug
                streaks.append((dot, rng.uniform(0, .52), rng.uniform(.10, .31)))
        for i in range(28):
            a, z = rng.uniform(-pi, 0), rng.uniform(.12, .5)
            r = .197+.028*z
            d = rng.uniform(.004, .009)
            ellipsoid("Cold glass condensation", (r*cos(a), r*sin(a), z),
                      (d, d, d*1.38), glass, 10).parent = mug

    light("Warm backbar rim", (.44, 1.47, 1.7), (0, 0, .3), 435, 1.8, (1, .57, .23))
    light("Mug glass edge light", (-1.45, -.19, 1.6), (0, 0, .4), 240, 1.3, (1, .84, .63))
    light("Cool tavern window", (.94, -2.15, 2.15), (0, 0, .22), 205, 1.6, (.68, .83, 1))
    cam = camera(53, 6.3)

    def pose(q):
        clink = sin(pi*smooth(q/.73)) ** 2
        for i, (mug, x, y) in enumerate(mugs):
            direction = 1-2*i if i < 2 else 0
            mug.location = (x + .095*direction*clink, y + .029*direction*clink, .033+.095*clink*abs(direction))
            mug.rotation_euler = (.035*sin(q*tau), .11*direction*clink, pi*i*.81+.19*direction)
        for bubble, phase, speed in bubbles:
            bubble.location.z = .078 + .44*((phase+q*speed) % 1)
        for dot, phase, speed in streaks:
            fall = max(0, (q-.15+phase)*speed)
            dot.location.z = .59-fall
            dot.scale.z = .025+fall*.20
        frame(cam, (1.38-.44*q, -2.68+.38*q, .98-.10*q),
              (-.19+.11*q, 0, .370), (-.09, -.23, .34))

    return pose


def vapor_material():
    mat = bpy.data.materials.new("Feathered chartreuse vapor")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    tint = tree.nodes.new("ShaderNodeEmission")
    tint.inputs["Color"].default_value = (.31, .54, .041, 1)
    tint.inputs["Strength"].default_value = .75
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    color = tree.nodes.new("ShaderNodeVertexColor")
    color.layer_name = "Vapor density"
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(color.outputs["Alpha"], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(tint.outputs[0], mix.inputs[2])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(mix.outputs[0], output.inputs["Surface"])
    return mat


def suite():
    rng = Random(773)
    walnut = material("Dark shellac walnut", (.153, .052, .023), .36,
                      grain=(15, (.3, 6, 4), .78, .032))
    gold = material("Brass inlay", (.68, .362, .094), .27, .76)
    wall = material("Sage wall panels", (.193, .306, .227), .68)
    rug = material("Deep rose carpet", (.20, .041, .044), .89, grain=(42, (2, 2, 1), .65, .018))
    ivory = material("Cream hotel linen", (.85, .775, .617), .80,
                     grain=(44, (2, 1, 2), .21, .009))
    velvet = material("Teal velvet upholstery", (.055, .192, .181), .7,
                      grain=(38, (1, 1, 2), .64, .014))
    marble = material("Marble plinth", (.539, .540, .468), .30,
                      grain=(7, (4, 1, 1), .85, .018))
    bronze = material("Bronze wastebasket", (.37, .198, .089), .40, .72)
    liner = material("Dark basket lining", (.076, .062, .043), .81)
    shade = material("Pleated warm lampshade", (.82, .53, .231), .73, emission=.47)
    wing = material("Iridescent fly wings", (.69, .77, .68), .31, transmission=.55)
    insect = material("Black chitin", (.022, .034, .018), .36, .28)
    eyes = material("Wine-red compound eyes", (.28, .058, .020), .29)
    box("Hotel carpet", (0, 0, -.085), (9, 7, .17), rug)
    box("Paneled back wall", (0, 2.16, 1.67), (9, .22, 3.4), wall)
    for i in range(9):
        x = (i-4)*1.1
        box("Walnut panel rail", (x, 2.014, 1.56), (.044, .06, 3.12), walnut)
        box("Inset wall panel", (x+.54, 2.017, 1.75), (.94, .032, 1.92), wall)
    for z in (.124, .209, .79, .84, 2.72):
        box("Walnut wall molding", (0, 1.997, z), (8.4, .105, .045), walnut)
    for i in range(4):
        box("Carpet border", (0, -1.22-.045*i, .002), (8.2, .018, .009),
            gold if i % 2 else walnut, .002)
    box("Hotel headboard", (-1.39, 1.66, 1.025), (2.52, .26, 1.62), walnut, .13)
    box("Upholstered headboard center", (-1.39, 1.49, 1.15), (2.22, .249, 1.15), velvet, .14)
    for row in range(4):
        for j in range(9):
            ellipsoid("Headboard tuft button", (-2.31+j*.22+(row%2)*.09, 1.36, .85+row*.22),
                      (.024, .015, .024), gold, 12)
    box("Mattress", (-1.44, .66, .478), (2.35, 2.31, .43), ivory, .17)
    box("Bed runner", (-1.44, .09, .687), (2.37, .63, .104), velvet, .049)
    for x in (-1.93, -.95):
        obj = ellipsoid("Hotel pillow", (x, 1.20, .786), (.46, .31, .107), ivory, 28)
        obj.rotation_euler.x = .17
    for x in (-.76, .16):
        for y in (.59, 1.21):
            lathe("Turned nightstand leg", (x, y, 0), [(0, 0), (.069, 0), (.049, .11), (.066, .20),
                  (.038, .35), (.075, .55), (0, .58)], walnut, 24)
    box("Nightstand drawers", (-.30, .900, .686), (1.04, .75, .46), walnut, .064)
    for z in (.63, .81):
        box("Recessed drawer", (-.30, .514, z), (.951, .045, .14), walnut)
        ellipsoid("Brass handle", (-.30, .472, z), (.091, .044, .022), gold)
    box("Marble top", (-.30, .90, .932), (1.09, .79, .085), marble, .041)
    lathe("Brass lamp base", (-.3, .934, .982), [(0, 0), (.19, 0), (.173, .049), (.052, .079),
         (.040, .48), (.077, .52), (0, .54)], gold)
    lathe("Warm hotel lamp", (-.3, .934, 1.39), [(.306, 0), (.300, .018), (.186, .365),
          (.182, .371), (.170, .366), (.287, .015), (.294, 0), (.306, 0)], shade, 52)
    for i in range(32):
        a = tau*i/32
        curve("Lampshade pleat", [[(-.3+.30*cos(a), .934+.30*sin(a), 1.405, 1),
               (-.3+.186*cos(a), .934+.186*sin(a), 1.75, .6)]], .0032, ivory)
    x, y = .59, -.27
    lathe("Open braided wastebasket", (x, y, 0), [(0, .026), (.244, .026), (.251, .066), (.306, .546),
          (.318, .569), (.312, .582), (.287, .578), (.276, .541), (.222, .086), (0, .078)], bronze, 50)
    for i in range(11):
        z = .080+.044*i
        r = .253+.104*z
        lathe("Basket woven band", (x, y, z), [(r-.008, -.009), (r+.009, -.004),
              (r+.009, .006), (r-.008, .012)], gold if i % 4 == 0 else bronze, 48)
    for i in range(36):
        a = tau*i/36
        curve("Basket braid", [[(x+(.246+.056*j/9)*cos(a+.06*sin(j)),
              y+(.246+.056*j/9)*sin(a+.06*sin(j)), .07+.49*j/9, 1) for j in range(10)]],
              .010, liner)
    for i in range(7):
        a, r = rng.uniform(0, tau), rng.uniform(.02, .17)
        paper = box("Discarded linen tissue", (x+r*cos(a), y+r*sin(a), .325+.025*i),
                    (.12, .16, .07), ivory, .03)
        paper.rotation_euler = (rng.random(), rng.random(), a)

    mist = vapor_material()
    vapors = []
    columns, rows = 11, 44
    for i in range(5):
        geometry = mesh("Drifting translucent plume", [(0, 0, 0)]*(columns*rows),
                        [(r*columns+c, r*columns+c+1, (r+1)*columns+c+1, (r+1)*columns+c)
                         for r in range(rows-1) for c in range(columns-1)], mist)
        density = geometry.data.color_attributes.new(name="Vapor density", type="FLOAT_COLOR", domain="POINT")
        for j, color in enumerate(density.data):
            row, col = divmod(j, columns)
            s, w = row/(rows-1), col/(columns-1)
            alpha = .45 * sin(pi*s)**.86 * sin(pi*w)**2 * (.79+.20*sin(21*s+i))
            color.color = (.31, .54, .041, alpha)
        vapors.append(geometry)

    flies = []
    for i in range(7):
        fly = group("Circling housefly")
        ellipsoid("Fly thorax", (0, 0, 0), (.027, .017, .015), insect, 12).parent = fly
        ellipsoid("Fly abdomen", (-.026, 0, -.005), (.029, .019, .016), insect, 12).parent = fly
        for side in (-1, 1):
            ellipsoid("Compound eye", (.021, side*.011, .005),
                      (.010, .010, .011), eyes, 12).parent = fly
        wings = []
        for side in (-1, 1):
            blade = ellipsoid("Translucent fly wing", (-.018, side*.033, .009),
                              (.036, .017, .003), wing, 12)
            blade.parent = fly
            blade.rotation_euler.z = side*-.64
            wings.append(blade)
        flies.append((fly, wings))

    light("Suite cool window", (2.55, -.67, 2.73), (.44, -.13, .65), 430, 2.4, (.66, .83, 1))
    light("Warm bedside pool", (-.33, .71, 1.56), (-.42, -.4, .38), 100, .31, (1, .58, .27))
    light("Room fill", (-2.0, -2.7, 2.7), (.27, -.2, .62), 140, 2.3, (1, .79, .61))
    cam = camera(41, 7.1)

    def pose(q):
        for i, obj in enumerate(vapors):
            for j, vertex in enumerate(obj.data.vertices):
                row, col = divmod(j, columns)
                s, w = row/(rows-1), 2*col/(columns-1)-1
                a = 7.8*s - 6*q + i*1.96
                width = (.039 + .174*s)*w
                vertex.co = (x + (.17+.093*i)*sin(a)*s + width,
                             y + .15*cos(a)*s + (.047*i-.095)*s + .062*w*cos(a),
                             .37+ s*(1.23+.14*i) + .09*s*sin(a+i))
            obj.data.update()
        for i, (fly, wings) in enumerate(flies):
            a = q*(tau*(1.05+i*.12)) + i*2.39
            fly.location = (x+(.29+.063*i)*cos(a), y+.29*sin(a),
                            .71+.122*i+.13*sin(a*1.47))
            fly.rotation_euler = (.24*sin(a), .19*cos(a*1.47), a+pi/2)
            for side, blade in zip((-1, 1), wings):
                blade.rotation_euler.x = side*.73*sin(tau*q*41 + i)
        frame(cam, (2.39-.55*q, -2.94+.27*q, 1.52+.13*q),
              (.25+.16*q, -.03, .99+.12*q), (.56, -.25, .95))

    return pose


def setup(name):
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.cycles.max_bounces = 9
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 12
    return {"ratten": storeroom, "saufbier": tavern, "stink": suite}[name]()
