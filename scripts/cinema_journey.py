"""Direct the seven shots in the island arrival film."""

from math import atan2, cos, exp, pi, sin, sqrt, tau
from random import Random

import bpy
import cinema_bay as bay
import cinema_lagoon as lagoon
from landmark_render import Model
from mathutils import Vector
from mathutils.noise import fractal
from palm_render import palm, palm_materials


def smoothstep(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def camera_for(scene):
    data = bpy.data.cameras.new("Journey camera")
    data.clip_start, data.clip_end = .025, 9000
    data.sensor_width, data.sensor_fit = 36, "HORIZONTAL"
    data.dof.aperture_blades = 9
    camera = bpy.data.objects.new("Journey camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def point(camera, location, target, lens, fstop=None, roll=0):
    camera.location = location
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.rotation_euler.rotate_axis("Z", roll)
    camera.data.lens = lens
    camera.data.dof.use_dof = fstop is not None
    if fstop is not None:
        camera.data.dof.focus_distance = (camera.location - Vector(target)).length
        camera.data.dof.aperture_fstop = fstop


def cloud_material():
    mat = bpy.data.materials.new("Sunlit humid air")
    mat.use_nodes = True
    tree = mat.node_tree
    coord = tree.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    detail = bay.noise(tree, coord, 4.8, 2).outputs["Fac"]
    center = tree.nodes.new("ShaderNodeVectorMath")
    center.operation = "DISTANCE"
    center.inputs[1].default_value = (.5, .5, .5)
    tree.links.new(coord, center.inputs[0])
    edge = bay.op(tree, "MULTIPLY", center.outputs["Value"], 1.46)
    density = bay.op(tree, "MAXIMUM",
                     bay.op(tree, "SUBTRACT", bay.op(tree, "MULTIPLY", detail, .92), edge), 0)
    volume = tree.nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (.90, .94, 1, 1)
    volume.inputs["Anisotropy"].default_value = .20
    volume.inputs["Emission Color"].default_value = (.71,.80,.95,1)
    tree.links.new(bay.op(tree, "MULTIPLY", density, .14), volume.inputs["Emission Strength"])
    tree.links.new(bay.op(tree, "MULTIPLY", density, 2.25), volume.inputs["Density"])
    output = tree.nodes.get("Material Output")
    tree.nodes.remove(tree.nodes.get("Principled BSDF"))
    tree.links.new(volume.outputs[0], output.inputs["Volume"])
    return mat


def cloud_bank(title, center, size, mat, rng, lobes=5):
    group = bay.empty(title)
    group.location = center
    for i in range(lobes):
        offset = (rng.uniform(-.42, .42)*size[0], rng.uniform(-.35, .35)*size[1],
                  rng.uniform(-.22, .24)*size[2])
        extent = tuple(d * rng.uniform(.60, .98) for d in size)
        lagoon.box("Cloud lobe", offset, extent, mat, parent=group, rotation=rng.uniform(-.3,.3))
    return group


def island(rng):
    bay.grid("Volcanic island", [i*1.35 for i in range(-109, 110)],
             [i*1.35 for i in range(-75, 76)], bay.relief, bay.terrain_material())
    bay.foliage(rng)
    bay.village(rng)
    bay.offshore(rng)


def binoculars(camera):
    mat = bpy.data.materials.new("Binoculars eyecup shadow")
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    coord = tree.nodes.new("ShaderNodeVertexColor")
    coord.layer_name = "Eyecup density"
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    dark = tree.nodes.new("ShaderNodeEmission")
    dark.inputs["Color"].default_value = (.008, .014, .019, 1)
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(coord.outputs["Color"], mix.inputs[0])
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(dark.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], output.inputs["Surface"])

    points = 160
    vertices = []
    for fade, depth in ((0,0), (.11,0), (.18,0), (1.6,0)):
        for i in range(points):
            angle = tau*i/points
            cosine, sine = cos(angle), sin(angle)
            radius = .28*abs(cosine) + sqrt(.57**2 - (.28*sine)**2) + fade
            vertices.append((radius*cosine, radius*sine, depth))
    faces = [(n*points+i, (n+1)*points+i, (n+1)*points+(i+1)%points, n*points+(i+1)%points)
             for n in range(3) for i in range(points)]
    rim = bay.mesh("Binocular field of view", vertices, faces, (mat,))
    density = rim.data.color_attributes.new(name="Eyecup density", type="FLOAT_COLOR", domain="POINT")
    for i, item in enumerate(density.data):
        brightness = (0, .88, 1, 1)[i//points]
        item.color = (brightness, brightness, brightness, 1)
    rim.parent = camera
    rim.location = (0,0,-.18)
    rim.visible_shadow = False
    rim.visible_glossy = False
    return rim


def beach_set(rng, *, departure=False):
    def surfline(x):
        return -17 + 2.0*sin(.14*x) + .34*sin(.46*x+.8)

    def sand_height(x, y):
        d = y - surfline(x)
        if departure:
            d -= .017*max(0,abs(x)-68)**2 + .026*max(0,y-33)**2
        undertow = -.58 * exp(min(0, (d-1.6)/3.2))
        dune = .65 * smoothstep((y-5)/14) * (.56 + .26*cos(x*.26) + .16*sin(y*.39))
        texture = .028 * sin(x*.71+y*.54) * sin(y*.31)
        return min(.05, .13*(d-2.8)) + dune + texture + (undertow if d < 0 else 0)

    sand, _, _ = bay.material("Shell sand and dune hollows", (.64,.45,.23), .82)
    lagoon.noise_input(sand, 3.3, [(.22,(.48,.30,.143)), (.49,(.69,.51,.30)),
                                  (.73,(.86,.67,.43))], .057, (1,1,.19))
    coast = list(range(-161,162,2)) if departure else list(range(-125,126,2))
    bay.grid("Beach and tidal shelf", coast, list(range(-29,103 if departure else 57)), sand_height, sand)
    sea, tree, bsdf = bay.material("Wavelets in clear shallows", (.029,.44,.38), .23)
    coords = tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    ripple = bay.noise(tree, coords, 1.65, 4).outputs["Fac"]
    y = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(coords, y.inputs[0])
    tidal_color = bay.ramp(tree.nodes, [
        (0,(.014,.13,.22)), (.54,(.027,.32,.36)), (.87,(.05,.57,.45)), (1,(.20,.62,.42)),
    ])
    tree.links.new(bay.op(tree, "DIVIDE", bay.op(tree, "ADD", y.outputs["Y"], 45), 29), tidal_color.inputs[0])
    tree.links.new(tidal_color.outputs[0], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .36
    bump.inputs["Distance"].default_value = .088
    tree.links.new(ripple, bump.inputs["Height"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    water_y = [-7500,*range(-50,-8,2)]
    if departure:
        water_y.append(7500)
    bay.grid("Beach lagoon", [-7500,*range(-127,128,2),7500], water_y,
             lambda x,y: -.33, sea)
    foam, _, _ = bay.material("Sea foam", (.74,.93,.90), .54)
    streaks = bay.Batch((foam,))
    for i in range(820):
        x = rng.uniform(-85,85)
        y = surfline(x)-.47+rng.uniform(-.42,.36)
        dx = rng.uniform(.025,.45)
        dy = rng.uniform(.015,.061)
        streaks.add([(x-dx,y,-.325),(x+dx*.9,y-dy,-.325),(x+dx,y,-.323),(x,y+dy,-.325)],
                    [(0,1,2,3)],0)
    foam_obj = streaks.finish("Broken lip of surf", True)
    palm_materials()
    palms = Model()
    hero_palms = [(-13,5,7.0), (-8,10,6.1), (-18,9,7.1), (13,9,6.5),
                  (8,11,7.4), (1.5,13,6.9), (-16,-2,7.7), (19,-7,8.0)]
    if departure:
        hero_palms[-2:] = [(-26,5,7.7), (19,4,8.0)]
    # Build at three times scene scale to keep the palm tool's fixed fruit sizes small.
    for x, y, h in hero_palms:
        palm(palms, rng, 3*Vector((x,y,sand_height(x,y)-.08)), 3*h, rng.uniform(-.24,.24),
             1.92*h, rng.random() < .34, detailed=y<4)
    for part in palms.finish({}).values():
        part.scale = (1/3,1/3,1/3)
    foliage = bay.Batch(tuple(bay.material(title, color)[0] for title, color in (
        ("Beach hibiscus", (.45,.047,.037)),("Juvenile fronds", (.093,.231,.026)),
        ("Sea grape", (.035,.11,.030)),("Sunlit leaves", (.14,.28,.039)),
        ("Dune granite", (.22,.18,.13)),
    )))
    for _ in range(650):
        x, y = rng.uniform(-100,100), rng.uniform(13,46)
        h = rng.uniform(.34,1.69)*(1+(y-14)/36)
        z = sand_height(x,y)
        for _ in range(5):
            dx, dy, dz = rng.uniform(-.52,.52), rng.uniform(-.44,.44), rng.uniform(.35,.83)
            foliage.ball(x+dx*h,y+dy*h,z+dz*h,h*.55,h*.52,h*.60,rng.choice((1,2,2,3)), sides=8)
    for _ in range(151):
        x, y = rng.uniform(-24,23), rng.uniform(4,13)
        h = rng.uniform(.14,.35)
        foliage.ball(x,y,sand_height(x,y)+h*.50,h*.86,h*.64,h,rng.choice((0,1,2,3,4)), sides=8)
    foliage.finish("Hibiscus and sea-grape hedges", True)
    terrain = bay.terrain_material()
    def ridge(x, y):
        height = 1.3 + smoothstep((y-32)/32)*(12+6*sin(x*.035)+8*exp(-((x+32)/26)**2)
                                            +5*fractal(Vector((x*.071,y*.065,10)),.8,2,4))
        if departure:
            height -= 39*smoothstep((abs(x)-64)/62) + 39*smoothstep((y-96)/44)
        return height

    bay.grid("Far escarpment", list(range(-320,321,4)), list(range(32,141,4)), ridge, terrain)

    wood, _, _ = bay.material("Oiled hut timber", (.16,.067,.023), .63)
    lagoon.noise_input(wood, 11, [(.19,(.065,.026,.009)),(.83,(.36,.168,.055))],
                       .021, (.48, 5.2, .37))
    bamboo, _, _ = bay.material("Split bamboo", (.30,.155,.050), .61)
    lagoon.noise_input(bamboo, 5.4, [(.24,(.19,.081,.019)), (.77,(.60,.40,.16))],
                       .035, (.8,4,.5))
    roof_material, _, _ = bay.material("Dried palm thatch", (.24,.138,.048), .81)
    lagoon.noise_input(roof_material, 6, [(.15,(.115,.061,.020)),(.83,(.52,.35,.116))],
                       .072, (4.7,.72,.3))
    x_hut, y_hut = 6.6, 9.5
    ox, oy = x_hut, y_hut
    lagoon.box("Hut terrace foundation", (ox,oy-.62,.24), (8.1,6.5,.43), wood)
    for i in range(42):
        lagoon.box("Split plank terrace", (ox-3.93+i*.19,oy-.57,.49), (.182,6.45,.083), bamboo)
    for i in range(3):
        lagoon.box("Stoop", (ox,oy-4.05-i*.28,.31-i*.118), (3.0,.72,.19), wood)
    for x in (-3.59,3.59):
        for y in (-3.72,-2.0,2.5):
            lagoon.box("Porch column", (ox+x,oy+y,1.80), (.24,.22,2.64), wood)
            lagoon.box("Post binding", (ox+x,oy+y,2.93), (.29,.26,.21), bamboo)
    for i in range(48):
        x = ox-3.55+i*.15
        lagoon.box("Rear bamboo wall", (x,oy+2.52,1.73), (.142,.11,2.51), bamboo)
        if not ox-1.36 < x < ox+1.36:
            lagoon.box("Front bamboo wall", (x,oy-1.96,1.73), (.141,.12,2.51), bamboo)
    for x in (-3.58,3.58):
        for i in range(30):
            lagoon.box("Side bamboo wall", (ox+x,oy-1.96+i*.15,1.73), (.13,.145,2.51), bamboo)
    lagoon.box("Porch beam", (ox,oy-3.64,3.06), (7.9,.19,.23), wood)
    lagoon.box("Window header", (ox,oy-1.99,2.89), (7.28,.15,.19), wood)
    for side in (-1,1):
        # Shingled thatch alternates broad strips and a fringe of broken reed ends.
        for row in range(12):
            t = row / 11
            xa = ox + side * (4.55 - 4.38*t)
            xb = xa - side * .50
            z = 2.95 + 2.50*t
            lagoon.mesh("Overlapping thatch", [(xa,oy-4.2,z), (xa,oy+3.1,z),
                                             (xb,oy+3.1,z+.28),(xb,oy-4.2,z+.28)],
                        [(0,1,2,3)], [roof_material])
        stems = bay.Batch((roof_material,bamboo,wood))
        for _ in range(1140):
            y = oy + rng.uniform(-4.24,3.2)
            t = rng.random()
            x = ox + side*(4.6-4.46*t)
            z = 2.96 + 2.50*t + rng.uniform(.014,.079)
            length = rng.uniform(.12,.88)
            end_x = x+side*length
            width = rng.uniform(.01,.057)
            stems.add([(x,y-width,z),(x,y+width,z+.011),(end_x,y+width*.17,z-.57*length),
                       (end_x,y-width*.25,z-.57*length-.02)], [(0,1,2,3)],rng.choice((0,0,0,1,2)))
        stems.finish("Individual roof reeds", True)
    lagoon.tube("Capped thatch ridge", [(ox,oy-4.20,5.52),(ox,oy+3.16,5.52)],
                [.18,.15], roof_material, 14)
    # Empty porch, open doorway and a bench leave visual space for the arrival.
    for x in (-2.7,2.7):
        lagoon.box("Porch bench seat", (ox+x,oy-2.5,.877), (1.23,.40,.084), bamboo)
        for xx in (-.42,.42):
            lagoon.box("Porch bench leg", (ox+x+xx,oy-2.5,.72), (.095,.28,.30), wood)
    return foam_obj


def setup(name: str):
    from cinema_aviator import build

    scene = bpy.context.scene
    rng = Random(706)
    if name == "abende":
        from cinema_headlands import sunset
        sunset(scene, -1.48, .17, 3.0)
    else:
        bay.sky(scene)
    camera = camera_for(scene)
    aircrew = build()
    aircrew.root.rotation_mode = "XYZ"
    scene.cycles.transparent_max_bounces = 10
    scene.cycles.volume_step_rate = 2.9

    if name in {"beach", "arrival_title", "abende"}:
        foam = beach_set(rng, departure=name == "abende")
    else:
        tide, surge = bay.water()
        if name in {"lookout", "bank"}:
            island(rng)
        else:
            for element in bpy.data.objects["Indian Ocean"].data.attributes["Shore distance"].data:
                element.value = 1

    clouds = []
    if name in {"horizon", "approach"}:
        material = cloud_material()
        if name == "horizon":
            patches = [((-98,47,44),(88,36,14),2), ((-174,-38,58),(70,28,18),3),
                       ((-254,16,69),(91,26,15),2)]
        else:
            patches = [((20,-31,25),(61,41,24),2), ((-28,32,34),(65,38,28),2),
                       ((-79,8,42),(43,48,30),2), ((43,28,22),(33,26,15),1)]
        for i, (position, size, lobes) in enumerate(patches):
            cloud = cloud_bank(f"Cloud bank {i+1}", position, size, material, rng, lobes)
            clouds.append((cloud, position))

    rim = binoculars(camera) if name == "lookout" else None

    def cockpit(q, lookout=False):
        x = 20*q
        aircrew.root.location = (x,-285,72+.38*sin(q*6.5))
        aircrew.root.rotation_euler = (.06*cos(q*2.4), .035*sin(q*5), .05*sin(q*4.2))
        if lookout:
            raised = smoothstep((q-.04)/.245)
            look = -.19 + .15*sin(q*5)
            time = 16.5+q*7.5
        else:
            raised = 0
            look = -.30*sin(pi*q)-.10*cos(tau*q)
            time = 5.75+q*5.25
        aircrew.sample(q, look=look, binoculars=raised, time=time)
        bpy.context.view_layer.update()
        eye = aircrew.eye.matrix_world.translation.copy()
        mount = aircrew.root.matrix_world.to_3x3()
        offset = mount @ Vector((1.18-.43*q,-2.57+.22*q,.38+.16*cos(q*2.6)))
        target = eye + mount @ Vector((.02,0,-.25 if not lookout else -.12))
        point(camera, eye+offset, target, 44+8*q, 4.9, .035*sin(q*4.1))

    def pose(q):
        if name in {"beach","arrival_title","abende"}:
            foam.location.y = -.12*sin(q*tau)
        else:
            tide.default_value = (.58*q, -.75*q, .08*q)
            surge.outputs[0].default_value = -.023*q
        for i, (cloud, base) in enumerate(clouds):
            cloud.location = (base[0]+(i+1)*1.3*q,base[1]-4*q,base[2]-.9*q)

        if name == "horizon":
            aircrew.root.location = (-244+219*q, 1.6+6*q-8*q*q, 49+.6*sin(q*pi))
            aircrew.root.rotation_euler = (.045*sin(tau*q), -.028, .032)
            aircrew.sample(q, throttle=.83, time=q*5.75)
            point(camera, (14+5*q,-4.2-4.9*q,50.6+2.4*q),
                  (aircrew.root.location[0], aircrew.root.location[1]+.45,49.7), 52-7*q, roll=-.016)
        elif name == "pilot":
            cockpit(q)
        elif name == "approach":
            aircrew.root.location = (-87+125*q, -1.3+4*sin(q*pi), 38.5-11.6*q)
            aircrew.root.rotation_euler = (-.12+.14*q, .087-.039*q, .018)
            aircrew.sample(q, throttle=.92, time=11+q*5.5)
            rig = aircrew.root.location
            point(camera, rig+Vector((21-7*q,-12+6*q,3.2-.8*q)),
                  rig+Vector((.4,-.1,.8)), 40+7*q, 10, -.035)
        elif name == "lookout":
            assert rim is not None
            if q < .44:
                rim.hide_render = True
                aircrew.root.hide_render = False
                cockpit(q, True)
            else:
                rim.hide_render = False
                p = (q-.44)/.56
                aircrew.root.location = (-2500,0,100)
                lens = 50+12*smoothstep(p)
                point(camera, (-117+30*p,-460+90*p,151-11*p),
                      (-19+26*smoothstep(p),-3+.49*sin(9*p),29+5*sin(pi*p)), lens,
                      roll=-.055+.031*p)
                rim.scale = (.18*18/lens, .18*18/lens,.18)
        elif name == "bank":
            rig = Vector((-67+139*q,-113+53*q,54+12*sin(pi*q)))
            aircrew.root.location = rig
            aircrew.root.rotation_euler = (.26+.67*sin(pi*q), .07*cos(pi*q), .21+.36*q)
            aircrew.sample(q, throttle=.87, look=.22, time=24+4.5*q)
            point(camera, rig+Vector((-18-16*q,-22-4*q,7+18*q)),
                  rig+Vector((11+6*q,5+5*q,3+3*q)), 36-4*q, roll=.08*sin(pi*q))
        elif name == "beach":
            touchdown = .48
            tail_drop = smoothstep((q-touchdown)/.39)
            x = -42+83*q-38*q*q
            z = 1.76+6.0*max(0, 1-q/touchdown)**1.6+.14*exp(-((q-.55)/.062)**2)
            aircrew.root.location = (x,-1.55,z)
            aircrew.root.rotation_euler = (.012*sin(q*tau), -.035+.022*tail_drop, 0)
            aircrew.sample(q, throttle=.63-.46*q, look=-.13, time=28.5+4.5*q)
            point(camera, (x+10.3-17*smoothstep(q),-19-3*q,4.8-1.7*q),
                  (x+.30,1.2,1.04+z*.74), 39-2*q, 11, .014*sin(q*4))
        elif name == "abende":
            roll = smoothstep(q/.36)
            airborne = max(0., q-.34)
            climb = smoothstep(airborne/.19)
            # Launch along the sand and turn out over the lagoon.
            x = -13 + 7*q + 72*q*q
            y = -5.1 - 112*airborne**2
            heading = atan2(-224*airborne, 7+144*q)
            bank = smoothstep(airborne/.14)*(1-smoothstep((q-.53)/.22))
            z = 1.80 + 24*airborne*smoothstep(airborne/.27)
            aircrew.root.location = (x,y,z)
            aircrew.root.rotation_euler = (-.19*bank, -.013-.16*climb, heading)

            approach = smoothstep((q-.29)/.36)
            depart = smoothstep((q-.765)/.235)
            look = smoothstep((q-.53)/.11)*(1-smoothstep((q-.77)/.10))
            wave = smoothstep((q-.59)/.065)*(1-smoothstep((q-.76)/.07))
            aircrew.sample(q, throttle=.36+.55*roll, look=-1.06*look,
                           wave=wave, time=17*q)
            angle = -.09 - 1.16*approach - 2.35*depart
            radius = 35 - 13*smoothstep(q/.31) - 17.6*approach + 42*depart
            target = Vector((x,y,z)) + Vector((
                -1.36*approach*cos(heading), -1.36*approach*sin(heading),
                .33 + 1.38*approach - .89*depart))
            eye = target + Vector((
                radius*cos(angle+heading), radius*sin(angle+heading),
                .48 + 3.3*bank + .47*approach - 1.2*depart))
            point(camera, eye, target, 37+12*approach-11*depart, 7, -.055*bank)
        elif name == "arrival_title":
            aircrew.root.location = (3,-1.55,1.76)
            aircrew.root.rotation_euler = (0,-.013,0)
            p = smoothstep(q)
            walk = .82 * sin(pi*q)**.54
            aircrew.sample(q, throttle=max(0,.20-.72*q), look=-.22-.48*p, dismount=1,
                           walk=walk, time=33+8*q)
            # Pass behind the wing, then cross the sand toward the camera.
            aircrew.pilot.location = (-3.16-1.78*p,-3.75-3.8*p,-1.75)
            aircrew.pilot.rotation_euler.z = -1.80+.20*p
            point(camera, (-6.5-2.02*p,-13.6+1.15*p,3.16-.48*p),
                  (.78-1.34*p,-1.4-4.17*p,1.29), 37+4*p, 8, -.022)
        else:
            raise ValueError(f"Unknown journey shot {name}")

    pose(0)
    return pose
