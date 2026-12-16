"""Filmed sunset and solar imagery for the two opening sequences."""

from math import cos, exp, pi, sin, tau
from random import Random

import bpy
from cinema_service import (
    box,
    camera,
    curve,
    ellipsoid,
    frame,
    lathe,
    light,
    material,
    mesh,
)


def ramp(tree, source, stops):
    node = tree.nodes.new("ShaderNodeValToRGB")
    points = node.color_ramp.elements
    for point, (position, color) in zip(points, stops[:2]):
        point.position = position
        point.color = (*color, 1)
    for position, color in stops[2:]:
        points.new(position).color = (*color, 1)
    tree.links.new(source, node.inputs[0])
    return node.outputs["Color"]


def math_node(tree, operation, first, second):
    node = tree.nodes.new("ShaderNodeMath")
    node.operation = operation
    for index, value in enumerate((first, second)):
        if isinstance(value, (float, int)):
            node.inputs[index].default_value = value
        else:
            tree.links.new(value, node.inputs[index])
    return node.outputs[0]


def noise(tree, source, scale, detail=3.):
    node = tree.nodes.new("ShaderNodeTexNoise")
    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    tree.links.new(source, node.inputs["Vector"])
    return node


def scaled(tree, source, vector):
    node = tree.nodes.new("ShaderNodeVectorMath")
    node.operation = "MULTIPLY"
    tree.links.new(source, node.inputs[0])
    node.inputs[1].default_value = vector
    return node.outputs[0]


def emission(label, color, amount):
    mat = material(label, color, emission=amount)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    return mat


def sky(name):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Atmospheric horizon")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    coords = tree.nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    xyz = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coords, xyz.inputs[0])
    elevation = xyz.outputs["Z"]
    if name == "afterglow":
        colors = ((.30, (.51, .63, .73)), (.50, (.94, .77, .59)),
                  (.71, (.69, .77, .84)), (.98, (.15, .36, .57)))
    else:
        colors = ((.25, (.062, .016, .013)), (.50, (.63, .233, .072)),
                  (.57, (.34, .106, .093)), (.75, (.091, .056, .097)), (.99, (.027, .036, .062)))
    sky_height = math_node(tree, "ADD", math_node(tree, "MULTIPLY", elevation, 2.2), .51)
    sky_color = ramp(tree, sky_height, colors)
    clouds = noise(tree, scaled(tree, coords, (5.7, 4.1, 23)), 2.2, 5.0)
    cloud_face = ((.32, (.76, .57, .42)), (.62, (1., .92, .80))) if name == "afterglow" else (
        (.32, (.39, .092, .039)), (.70, (.93, .35, .103)))
    color = ramp(tree, clouds.outputs["Fac"], cloud_face)
    cloud_mask = ramp(tree, clouds.outputs["Fac"], ((.49, (0, 0, 0)), (.76, (.76, .76, .76))))
    cloud_mix = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(cloud_mask, cloud_mix.inputs[0])
    tree.links.new(sky_color, cloud_mix.inputs[1])
    tree.links.new(color, cloud_mix.inputs[2])
    background = tree.nodes.get("Background")
    tree.links.new(cloud_mix.outputs[0], background.inputs["Color"])
    background.inputs["Strength"].default_value = .95


def sea_material():
    mat = material("Copper and slate seawater", (.055, .072, .079), .127, .15)
    tree = mat.node_tree
    obj = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    motion = tree.nodes.new("ShaderNodeVectorMath")
    motion.operation = "ADD"
    tree.links.new(obj, motion.inputs[0])
    wind = noise(tree, scaled(tree, motion.outputs[0], (.68, 1.8, 1)), 2.7, 5.2)
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["IOR"].default_value = 1.333
    shader.inputs["Coat Weight"].default_value = .65
    shader.inputs["Coat Roughness"].default_value = .09
    grain = tree.nodes.new("ShaderNodeBump")
    grain.inputs["Strength"].default_value = .41
    grain.inputs["Distance"].default_value = .17
    tree.links.new(wind.outputs["Fac"], grain.inputs["Height"])
    tree.links.new(grain.outputs["Normal"], shader.inputs["Normal"])
    return mat, motion


def ocean():
    mat, travel = sea_material()
    rows = [(-26 + 1.1*j) for j in range(83)] + [65 + 3.1*j for j in range(1, 174)]
    columns = 181
    coords = [((i-(columns-1)/2)*3.6, y) for y in rows for i in range(columns)]
    sea = mesh("Swell geometry", [(x, y, 0) for x, y in coords],
               [(j*columns+i, j*columns+i+1, (j+1)*columns+i+1, (j+1)*columns+i)
                for j in range(len(rows)-1) for i in range(columns-1)], mat, True)

    def move(q):
        for vertex, (x, y) in zip(sea.data.vertices, coords):
            z = (.28*sin(.42*y+.18*x+5*q + .84*sin(.09*x-.13*y)) +
                 .11*sin(.63*x-.53*y-7*q) + .05*sin(1.24*y-1.1*x+8*q))
            vertex.co.z = z
        sea.data.update()
        travel.inputs[1].default_value = (.63*q, -1.02*q, .11*q)

    return move


def gull():
    rng = Random(11)
    root = bpy.data.objects.new("Herring gull", None)
    bpy.context.scene.collection.objects.link(root)
    ivory = material("Ivory flight feathers", (.73, .745, .708), .74,
                     grain=(41, (1, 2, 8), .3, .006))
    gray = material("Pearly grey coverts", (.314, .339, .342), .70,
                    grain=(42, (7, 1, 9), .48, .011))
    tip = material("Charcoal primaries", (.041, .039, .031), .78,
                   grain=(31, (2, 1, 5), .67, .007))
    gold = material("Ochre gull bill", (.62, .288, .032), .48)
    eye = material("Dark gull eyes", (.024, .013, .006), .27)
    ellipsoid("Streamlined body", (0, 0, 0), (.180, .405, .141), ivory, 26).parent = root
    ellipsoid("Shoulder plumage", (0, -.018, .052), (.175, .291, .103), gray, 22).parent = root
    ellipsoid("Rounded head", (0, .291, .052), (.113, .142, .105), ivory).parent = root
    ellipsoid("Pointed gull bill", (0, .432, .039), (.046, .109, .040), gold).parent = root
    for j in range(6):
        feather = ellipsoid("Fan tail feather", ((j-2.5)*.043, -.366, -.022),
                            (.032, .24-.011*abs(j-2.5), .023), ivory, 14)
        feather.rotation_euler.z = (j-2.5)*.076
        feather.parent = root
    wings = []
    for side in (-1, 1):
        ellipsoid("Black gull eye", (side*.099, .336, .085), (.016, .019, .019), eye).parent = root
        wing = bpy.data.objects.new("Gull wing hinge", None)
        bpy.context.scene.collection.objects.link(wing)
        wing.parent = root
        wing.location = (side*.088, .025, .061)
        wrist = bpy.data.objects.new("Gull wrist", None)
        bpy.context.scene.collection.objects.link(wrist)
        wrist.parent = wing
        wrist.location = (side*.556, .009, 0)
        wings.append((side, wing, wrist))
        obj = ellipsoid("Wings' feathered shoulder", (side*.29, .005, .015),
                        (.365, .217, .075), gray, 32)
        obj.parent = wing
        for j in range(12):
            x = .096+j*.044
            feather = ellipsoid("Overlapping secondary", (side*x, -.116-.07*j/11, -.012),
                                (.045, .126+.026*j/11, .026), gray if j%3 else ivory, 16)
            feather.parent = wing
            feather.rotation_euler.z = side*-.28
        obj = ellipsoid("Outer primary coverts", (side*.244, -.044, .004),
                        (.315, .125, .042), gray, 30)
        obj.parent = wrist
        for j in range(10):
            x, y = .146+j*.055, -.147+.012*j
            feather = ellipsoid("Independent primary feather", (side*x, y, -.014),
                                (.039, .145+.06*j/10, .019), tip if j >= 4 else gray, 16)
            feather.parent = wrist
            feather.rotation_euler.z = side*(-.38-.064*j)
            if j in (6, 7, 8):
                ellipsoid("White primary mirror", (side*(x+.035), y-.101, .000),
                          (.023, .032, .009), ivory, 14).parent = wrist
        for j in range(13):
            x = side*rng.uniform(.10, .51)
            curve("Feather barb highlight", [[(x, -.067, .069, .65),
                  (x+.03*side, -.104, .059, .35)]], .0028, ivory).parent = wing

    def move(q):
        speed = min(1., .67+ .33*sin(q*pi))
        root.location = (-1.1+2.7*q, 1.8+.56*q, 3.65+.25*sin(pi*q)+.17*sin(tau*q*2.6))
        root.rotation_euler = (.07*sin(tau*q*2.6), .19*sin(q*4), -1.11+.73*q)
        for side, wing, wrist in wings:
            phase = tau*(2.6*q + .14*sin(tau*q))
            wing.rotation_euler.y = side*(.18 + .53*sin(phase)*speed)
            wrist.rotation_euler.y = side*(.19*sin(phase-.79)*speed)
            wrist.rotation_euler.z = side*.15*cos(phase)

    return move


def island():
    rng = Random(49)
    stone = material("Dark basalt strata", (.049, .036, .028), .84,
                     grain=(32, (1, 1, 2), .89, .037))
    white = material("Salt worn tower plaster", (.43, .40, .34), .68,
                     grain=(16, (1, 1, 1), .58, .015))
    roof = material("Copper and charcoal railings", (.057, .029, .023), .44, .43)
    beacon = emission("Fresnel lantern glass", (1, .49, .082), 3.1)
    for i in range(46):
        u = i/45
        x = -26+54*u
        y = 36+3.2*sin(tau*u)+rng.uniform(-1.2, 1.6)
        z = .5+5.3*sin(pi*u)**1.1*(.72+.28*sin(u*8))
        size = (rng.uniform(2.1, 6.1), rng.uniform(2.0, 6.4), z*rng.uniform(.73, 1.21))
        rock = ellipsoid("Rocky headland", (x, y, -.8), size, stone, 12)
        rock.rotation_euler = (rng.uniform(-.4,.4), rng.uniform(-.4, .4), rng.uniform(0, tau))
    x, y, z = -10.5, 38.4, 3.5
    box("Keep and boiler house", (x+2.2, y+1.1, z+.7), (3.6, 2.1, 1.4), white)
    for f in (-1, 1):
        awning = box("Pitched keeper roof", (x+2.2, y+1.1+.57*f, z+1.58), (3.9, 1.31, .12), roof)
        awning.rotation_euler.x = -.33*f
    lathe("Tapering lighthouse shaft", (x, y, z),
          [(0, 0), (.84, 0), (.83, .28), (.67, 1.7), (.58, 4.0), (.75, 4.12), (.76, 4.37), (0, 4.37)], white, 40)
    lathe("Lighthouse lantern room", (x, y, z+4.36), [(.475, 0), (.465, .62)], beacon, 40)
    lathe("Pointed lighthouse roof", (x, y, z+4.96),
          [(0, 0), (.65, 0), (.62, .08), (.43, .25), (.055, .53), (0, .58)], roof, 38)
    for i in range(15):
        a = tau*i/15
        curve("Lighthouse guardrail", [[(x+.724*cos(a), y+.724*sin(a), z+4.35, 1),
                      (x+.724*cos(a), y+.724*sin(a), z+4.63, 1)]], .023, roof)
        curve("Lantern glazing mullion", [[(x+.49*cos(a), y+.49*sin(a), z+4.32, 1),
                      (x+.49*cos(a), y+.49*sin(a), z+4.99, 1)]], .023, roof)
    lathe("Continuous lighthouse rail", (x, y, z+4.60), [(.718, 0), (.741, 0), (.741, .040)], roof, 48)


def sunset(name):
    scene = bpy.context.scene
    sky(name)
    cam = camera(44, 12)
    cam.data.clip_end = 1700
    cam.data.dof.use_dof = False
    if name == "afterglow":
        def pose(q):
            frame(cam, (0, -18+2*q, 4), (.57*q, 22, 14.4+4.2*q))
            scene.view_settings.exposure = .44+.76*q
        return pose

    move_water = ocean()
    sun = ellipsoid("Descending sun", (-25, 452, 6.1), (13.3, 13.3, 13.3),
                    emission("Bright solar disc", (1, .44, .096), 36), 64)
    sunlight = bpy.data.lights.new("Low raking amber light", "SUN")
    sunlight.energy, sunlight.angle, sunlight.color = 2.25, .034, (1, .424, .119)
    sun_direction = bpy.data.objects.new("Sun ray direction", sunlight)
    scene.collection.objects.link(sun_direction)
    sun_direction.location = sun.location
    sun_direction.rotation_euler = (-sun.location).to_track_quat("-Z", "Y").to_euler()
    if name == "seabird":
        move_gull = gull()
        light("Last sun on flight feathers", (-4, 5, 6), (0, 2, 3.7), 560, 4, (1, .54, .29))
        light("Reflected skylight", (2, -4, 7), (0, 1, 3.9), 275, 6, (.77, .59, .64))
    if name == "headland":
        island()

    def pose(q):
        move_water(q)
        if name == "sunset":
            sun.location.z = 7.0 - 7.5*q
            frame(cam, (-1.58+1.7*q, -13+1.25*q, 3.6),
                  (-1.07+1.7*q, 35, 4.3+.54*q))
        elif name == "seabird":
            move_gull(q)
            sun.location.x, sun.location.z = -81, -1.0-6.1*q
            frame(cam, (-.23+2.4*q, -5.1-.27*q, 3.8+.11*q),
                  (-.62+2.45*q, 3.2, 3.4+.22*sin(pi*q)))
        else:
            sun.location.x, sun.location.z = -218, -8.2-6*q
            frame(cam, (-8.1+2.8*q, -21+.7*q, 2.96),
                  (-1.9+1.24*q, 38, 5.6+.4*q))
    return pose


def setup(name):
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.cycles.transparent_max_bounces = 9
    if name in {"sunset", "seabird", "headland", "afterglow"}:
        return sunset(name)
    return cosmos(name)


def space_sky(blue):
    world = bpy.data.worlds.new("Deep blue sky" if blue else "Solar black sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    direction = tree.nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    diffuse = noise(tree, scaled(tree, direction, (2.3, 4.2, 3.6)), 4.1, 5.2)
    colors = ((.25, (.003, .011, .068)), (.52, (.015, .053, .194)),
              (.77, (.039, .119, .355))) if blue else (
        (.25, (.00009, .00014, .00031)), (.58, (.0005, .0008, .002)),
        (.81, (.002, .0029, .004)))
    cloud = ramp(tree, diffuse.outputs["Fac"], colors)
    stars = tree.nodes.new("ShaderNodeTexVoronoi")
    stars.inputs["Scale"].default_value = 207
    tree.links.new(direction, stars.inputs["Vector"])
    glints = ramp(tree, stars.outputs["Distance"],
                  ((.009, (1.05, 1.72, 3.0)), (.108, (0, 0, 0)), (.04, (.15, .24, .48))))
    combine = tree.nodes.new("ShaderNodeMixRGB")
    combine.blend_type = "ADD"
    combine.inputs[0].default_value = 1.
    tree.links.new(cloud, combine.inputs[1])
    tree.links.new(glints, combine.inputs[2])
    background = tree.nodes.get("Background")
    tree.links.new(combine.outputs[0], background.inputs["Color"])
    background.inputs["Strength"].default_value = 1.0


def photosphere():
    mat = emission("Solar granules", (1, .55, .09), 2)
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    tex = tree.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    convection = noise(tree, tex, 8.0, 6.4)
    twist = tree.nodes.new("ShaderNodeVectorMath")
    twist.operation = "ADD"
    tree.links.new(tex, twist.inputs[0])
    tree.links.new(scaled(tree, convection.outputs["Color"], (.23, .19, .17)), twist.inputs[1])
    granules = tree.nodes.new("ShaderNodeTexVoronoi")
    granules.feature = "DISTANCE_TO_EDGE"
    granules.inputs["Scale"].default_value = 393
    tree.links.new(twist.outputs[0], granules.inputs["Vector"])
    surface = noise(tree, twist.outputs[0], 23, 6)
    tiny = math_node(tree, "MULTIPLY", granules.outputs["Distance"], .41)
    cells = math_node(tree, "ADD", surface.outputs["Fac"], tiny)
    color = ramp(tree, cells,
                 ((.27, (.11, .008, .0002)), (.83, (1, .69, .19)), (.44, (.63, .085, .002)),
                  (.56, (1.0, .29, .012)), (.68, (1.0, .57, .055))))
    surface_normal = tree.nodes.new("ShaderNodeLayerWeight").outputs["Facing"]
    strength = math_node(tree, "SUBTRACT", 3.17, math_node(tree, "MULTIPLY", surface_normal, 2.5))
    tree.links.new(strength, shader.inputs["Emission Strength"])
    tree.links.new(color, shader.inputs["Emission Color"])
    return mat


def corona_material(label, color, strength):
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    density = tree.nodes.new("ShaderNodeVertexColor")
    density.layer_name = "Light intensity"
    emission_node = tree.nodes.new("ShaderNodeEmission")
    emission_node.inputs["Color"].default_value = (*color, 1)
    emission_node.inputs["Strength"].default_value = strength
    transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(density.outputs["Alpha"], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(emission_node.outputs[0], mix.inputs[2])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(mix.outputs[0], output.inputs["Surface"])
    return mat


def interplanetary_glow(label, radius, depth, color, strength, seed, solar=True):
    rng = Random(seed)
    sectors, rings = 456, 39
    material = corona_material(label, color, strength)
    vertices = []
    opacity = []
    phase = tuple(rng.uniform(0, tau) for _ in range(5))
    for j in range(rings):
        t = j/(rings-1)
        rad = radius*(.78+1.31*t) if solar else (.001+radius*t)
        for k in range(sectors):
            a = tau*k/sectors
            vertices.append((rad*cos(a), depth, rad*sin(a)))
            if solar:
                base = max(0., 1-t)**1.4 * min(1., 12*t)
                inner = exp(-15*max(0, t-.16))
                plume = (.52+.48*sin(6*a+phase[0]+2.1*t))**3
                streamers = (.50+.5*sin(29*a+phase[1]-4.4*t+sin(8*a+phase[2])))**9
                fibers = (.50+.5*sin(88*a+phase[3]+sin(23*a+phase[4])+14*t))**8
                density = base*(.18*inner + .22*plume*exp(-3.8*t) +
                                .26*streamers*exp(-5*t) + .12*fibers*exp(-7*t))
            else:
                density = .62*max(0., 1-t)**4 * (.76+.24*sin(2*a+.3)**2)
            opacity.append(density)
    glow = mesh(label, vertices,
                [(j*sectors+k, j*sectors+(k+1)%sectors, (j+1)*sectors+(k+1)%sectors,
                  (j+1)*sectors+k) for j in range(rings-1) for k in range(sectors)],
                material)
    layer = glow.data.color_attributes.new(name="Light intensity", type="FLOAT_COLOR", domain="POINT")
    for attribute, intensity in zip(layer.data, opacity):
        attribute.color = (*color, intensity)
    return glow


def magnetic_loops(radius):
    rng = Random(741)
    hot = emission("Hydrogen alpha prominences", (1., .070, .010), 1.8)
    gold = emission("Bright arch filaments", (1., .27, .023), 3.3)
    red_paths = []
    fine_paths = []
    for i in range(21):
        a = rng.uniform(0, tau)
        height = rng.uniform(.07, .35) if i % 5 else rng.uniform(.41, .91)
        span = rng.uniform(.12, .41)
        for j in range(8):
            offset = rng.uniform(-.018, .018)
            points = []
            for k in range(36):
                t = k/35
                rise = sin(pi*t)**1.32
                rad = radius*.978 + rise*height*(1 + .072*sin(13*t+i+j*.5))+offset*j
                angle = a + t*span + j*.002 + .032*sin(pi*t)
                points.append((rad*cos(angle), .04+.37*sin(pi*t)+i*.002,
                               rad*sin(angle), .17 + .79*rise*(.61+.38*sin(20*t+i+j*.4)**2)))
            if j > 1:
                red_paths.append(points)
            else:
                fine_paths.append(points)
    return (curve("Braided prominences", red_paths, .008, hot),
            curve("Prominence filaments", fine_paths, .005, gold))


def globe(label, location, radius, surface, sides, bands):
    profile = [(max(.000001, radius*sin(pi*j/bands)), -radius*cos(pi*j/bands))
               for j in range(bands+1)]
    return lathe(label, location, profile, surface, sides)


def cosmos(name):
    scene = bpy.context.scene
    blue = name in {"starlight", "solar_title"}
    space_sky(blue)
    cam = camera(47, 9)
    cam.data.dof.use_dof = False
    cam.data.clip_end = 2000
    if blue:
        flare = interplanetary_glow("Atmospheric twilight glow", 5.7, 3, (.081, .24, .64), 3, 3, False)
        spark = ellipsoid("Distant golden light", (-4, 4, .60), (.078, .078, .078),
                          emission("White stellar light", (.84, .94, 1), 11), 32)
        halo = interplanetary_glow("Distant stellar bloom", 1.51, 3.87, (.19, .43, 1.), 2.8, 15, False)
        flash = interplanetary_glow("Sunlight sweeping the blue sky", 7.7, 2.8, (.25, .52, 1), 3.3, 5, False)
        flash.scale.z = .13
        if name == "solar_title":
            flash.hide_render = True
            spark.hide_render = True
            halo.hide_render = True

        def pose(q):
            if name == "starlight":
                spark.location.x = -4.6 + 9.35*q
                spark.location.z = 1.32-.28*q
                halo.location.x, halo.location.z = spark.location.x, spark.location.z
                flash.location = (-1.05+2.10*q, 0, spark.location.z)
                flash.scale.x = .51 + .45*sin(pi*q)
                flare.location.x = -3.4 + 7.4*q
                flare.location.z = .28
                frame(cam, (-.8+.93*q, -13, .14), (.38*q, 1, .05+.18*q))
            else:
                flare.location = (-3.7+1.8*q, 0, 2.03)
                frame(cam, (-.96+.65*q, -14, .11), (.16*q, 1, .13))
                scene.view_settings.exposure = -.13-.17*q

        return pose

    radius = 2.82
    star = globe("Solar photosphere", (0, 0, 0), radius, photosphere(), 184, 84)
    corona = interplanetary_glow("Outer solar corona", radius, .16, (1., .134, .019), 4.4, 21)
    haze = interplanetary_glow("Golden inner corona", radius*.97, .09, (1., .49, .105), 3.6, 14)
    loops = magnetic_loops(radius)
    # The occulting body receives only a grazing, copper rim.
    moon = material("Unlit basalt of the occulting body", (.004, .0035, .006), .85,
                    grain=(29, (1, 1, 1), .81, .018))
    occluder = globe("Eclipsing moon", (2.4, -3.75, .22), 1.86, moon, 140, 72)
    flare = interplanetary_glow("Last solar flash", 1.74, -1.4, (1., .64, .22), 5.9, 34, False)
    spark = ellipsoid("Diamond ring light", (.9, -1.48, 2.44), (.094, .094, .094),
                      emission("Diamond ring peak", (1, .75, .32), 14), 30)
    if name == "solar":
        occluder.hide_render = flare.hide_render = spark.hide_render = True
    if name == "eclipse":
        flare.hide_render = spark.hide_render = True

    def pose(q):
        star.rotation_euler = (.076+.09*q, -.22+.31*q, .12*q)
        corona.rotation_euler.y = -.056*q
        haze.rotation_euler.y = .081*q
        for i, loop in enumerate(loops):
            loop.rotation_euler.y = .078*q
            loop.scale.x = loop.scale.z = 1+.023*sin(q*5+i*.13)
        if name == "solar":
            cam.data.lens = 54-8*q
            frame(cam, (-.45+.36*q, -7.65-3.88*q, .91-.27*q),
                  (-.24+.21*q, 0, 1.98-1.82*q))
        elif name == "eclipse":
            cam.data.lens = 48
            occluder.location = (2.78-2.59*q, -3.96, .72-.48*q)
            frame(cam, (.13-.21*q, -11.53-.20*q, .26), (.12, 0, .17))
        else:
            cam.data.lens = 49-4.1*q
            occluder.location = (.20-.22*q, -3.96-.036*q, .23-.10*q)
            frame(cam, (-.08-.12*q, -11.73-.68*q, .26+.14*q), (.12, 0, .17))
            angle = .91+1.15*q
            spark.location.x, spark.location.z = 2.55*cos(angle), 2.62*sin(angle)
            flare.location.x, flare.location.z = spark.location.x, spark.location.z
            pulse = .35+.78*exp(-36*(q-.36)**2)
            spark.scale = (.123*pulse, .123*pulse, .123*pulse)
            flare.scale = (pulse, 1, pulse)
            scene.view_settings.exposure = .16-.45*q

    return pose
