"""Beach, construction-break, and pageant news footage."""

from math import cos, exp, pi, sin, sqrt, tan, tau
from random import Random

import bpy
from cinema_events import (
    aim,
    block,
    camera_and_light,
    cylinder,
    grain,
    light,
    material,
    mesh,
    sphere,
    tubes,
)
from cinema_harbor import atmosphere
from cinema_service import lathe
from cinema_surf import sea
from mathutils import Matrix, Vector


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)


def window(q, start, end):
    return ease((q-start)/(end-start))


def pose_camera(camera, location, target):
    camera.location = location
    aim(camera, target)
    if camera.data.dof.use_dof:
        camera.data.dof.focus_distance = (Vector(target) - camera.location).length


def exterior(lens, focus=0):
    camera = camera_and_light(lens, (.65, .85, 1), .52)
    scene = bpy.context.scene
    assert scene is not None and scene.view_settings is not None
    atmosphere(scene, False)
    scene.view_settings.exposure = -.25
    if focus:
        camera.data.dof.use_dof = True
        camera.data.dof.aperture_fstop = focus
    return camera


def shoreline(x):
    return 1.51 + .54 * sin(x * .36) + .15 * sin(x * 1.06)


def sand_height(x, y):
    return max(-.83, .15 - .156 * max(0., y - shoreline(x) + .60))



def distant_islets():
    rock = material("Far shore volcanic ledges", (.165,.215,.16), .86)
    foliage = material("Forested islands in sea haze", (.155,.286,.173), .86)
    grain(foliage, 2.7, .46, .13)
    for ox,oy,width,height in ((-37,63,12,5.7),(35,72,21,8.4)):
        points = []
        faces = []
        for j in range(28):
            y = oy-9+j*.69
            for i in range(73):
                x = ox-width+2*width*i/72
                u,v = (x-ox)/width, (y-oy)/9
                coast = max(0.,1-u*u-v*v)
                ridges = .56+.34*cos(4*u-.29)+.18*sin(12*u+1.7*v)+.09*sin(u*32+v*4)
                z = -.28+max(0.,ridges)*height*coast**1.78
                points.append((x,y,z))
                if i and j:
                    k = j*73+i
                    faces.append((k-74,k-73,k,k-1))
        island = mesh("Hazed tropical headland",points,faces,foliage)
        island.data.materials.append(rock)
        for poly in island.data.polygons:
            poly.use_smooth=True
            poly.material_index = int(sum(points[i][2] for i in poly.vertices)/len(poly.vertices) < .48)


def coconut_palms(plantings):
    from landmark_render import Model
    from palm_render import palm, palm_materials

    palm_materials()
    model = Model()
    rng = Random(465)
    for x,y,z,height in plantings:
        # The sculpted palm tool uses fixed fruit dimensions in its original scene scale.
        palm(model,rng,3*Vector((x,y,z)),3*height,rng.uniform(-.20,.18),height*1.76,
             rng.random()<.30,detailed=y<2 and abs(x)<6)
    for obj in model.finish({}).values():
        obj.scale = (1/3,1/3,1/3)

def shore(plantings):
    distant_islets()
    beach = material("Sunlit island sand", (.64, .46, .27), .88)
    wet = material("Sea-darkened sand", (.33, .25, .16), .57)
    foam = material("Broken surf lace", (.65, .83, .82), .49)
    foam_tree = foam.node_tree
    assert foam_tree is not None
    foam_noise = foam_tree.nodes.new("ShaderNodeTexNoise")
    foam_noise.inputs["Scale"].default_value = 24
    foam_noise.inputs["Detail"].default_value = 4
    breakup = foam_tree.nodes.new("ShaderNodeMapRange")
    breakup.inputs["From Min"].default_value = .42
    breakup.inputs["From Max"].default_value = .72
    foam_tree.links.new(foam_noise.outputs["Fac"], breakup.inputs["Value"])
    foam_tree.links.new(breakup.outputs["Result"], foam_tree.nodes["Principled BSDF"].inputs["Alpha"])
    grain(beach, 66, .42, .018)
    grain(wet, 36, .27, .022)
    points = []
    faces = []
    luminous = []
    columns, rows = 155, 38
    for i in range(columns + 1):
        x = -37 + 74 * i / columns
        for j in range(rows + 1):
            y = shoreline(x) - 20 + 25.7 * j / rows
            z = sand_height(x, y) + .013 * cos(x * 6.8 + y) * sin(y * 4.7) + .008 * sin(x*12+y*5)
            points.append((x, y, z))
            if i and j:
                index = i * (rows + 1) + j
                faces.append((index-rows-2, index-1, index, index-rows-1))
                luminous.append(int(y > shoreline(x) + .14))
    bank = mesh("Eroded shell-sand bank", points, faces, beach)
    bank.data.materials.append(wet)
    for poly, index in zip(bank.data.polygons, luminous, strict=True):
        poly.material_index = index
        poly.use_smooth = True
    animate_sea = sea("Lagoon shallows", ((.018, .19, .26), (.031, .48, .53)), .072, clear=True)
    shells = material("Shells and coral fragments", (.68, .48, .33), .81)
    coconut_palms([(x,y,sand_height(x,y),height) for x,y,height in plantings])
    rng = Random(817)
    for index in range(29):
        x = rng.uniform(-8, 8)
        y = shoreline(x) + rng.uniform(-.95, .52)
        size = rng.uniform(.012, .043)
        shell = sphere("Shell chip", (x, y, sand_height(x,y)+.012), (size*1.7, size, size*.44), shells, 10, 6)
        shell.rotation_euler.z = rng.uniform(0, tau)
    ribbons = []
    for row in range(4):
        points = []
        faces = []
        for i in range(221):
            x = -18 + i*.164
            y = shoreline(x) + 1.12 + row*.4 + .09*sin(x*1.72+row) + .022*sin(x*12.9+row*.4)
            width = .015 + .083*(.5+.5*sin(x*1.87-row*.62))**4
            z = .091 - row*.004 + .003*cos(x*10)
            points.extend(((x,y-width,z),(x,y+width,z)))
            if i:
                k = i*2
                faces.append((k-2,k-1,k+1,k))
        ribbons.append(mesh("Discontinuous foam ribbons on wavelets",points,faces,foam))

    def pose(q):
        animate_sea(q)
        for i, ribbon in enumerate(ribbons):
            ribbon.location.y = .17*sin(q * tau*4 + i*.19) - .10
            ribbon.location.z = .015*sin(q*tau*4 + i*.42)
            ribbon.scale.z = .92 + .21*cos(q*tau*4+i*.29)

    return pose


def deckchair(position, colors):
    x, y, z = position
    wood = material("Oiled teak deckchair", (.32, .15, .063), .62)
    paths = [[(x + side*.40, y-.65, z+.08), (x + side*.40, y+.56, z+.07),
              (x + side*.40, y+.72, z+.89), (x + side*.40, y-.21, z+.30),
              (x + side*.40, y-.65, z+.08)] for side in (-1, 1)]
    tubes("Teak rails and folding legs", paths, .034, wood)
    for i, color in enumerate(colors * 5):
        fabric = material(f"Deckchair canvas stripe {i}", color, .79)
        a = x - .385 + i*.077
        vertices = [(a + off, y + yy, z + zz) for yy, zz in ((-.62, .28), (.02, .35), (.72, .84)) for off in (0, .077)]
        mesh("Canvas sling", vertices, [(0,1,3,2), (2,3,5,4)], fabric)


def umbrella(x, y, z, color, radius):
    wood = material("Varnished beach umbrella pole", (.41, .225, .095), .56)
    white = material("Ivory umbrella panels", (.83, .72, .52), .8)
    striped = material("Dyed umbrella panels", color, .73)
    tubes("Umbrella pole", [[(x,y,z), (x,y,z+2.64)]], .038, wood)
    for i in range(10):
        points = [(x,y,z+2.63)]
        for j in range(11):
            angle = tau*(i+j/10)/10
            points.append((x+radius*cos(angle),y+radius*sin(angle),z+2.18+.044*sin(j*pi/10)))
        mesh("Stitched canopy gore", points, [(0,j,j+1) for j in range(1,11)], white if i%2 else striped)
        tubes("Umbrella stitched seam", [[points[0], points[1]]], .012, white)
    sphere("Umbrella finial", (x, y, z+2.66), (.046,)*3, wood, 10, 6)


def ableute():
    from cinema_aviator import build
    from cinema_bathers import (
        aim_head, bather, dumbbell, fist, iced_drink, pulse, sun_banner, upright,
    )
    from cinema_passengers import combed_hair
    from cinema_pensioner import ball, paint, point_fingers, reach, stroke

    camera = exterior(38, 8)
    water = shore(((3.05, .30, 3.28), (4.6, .85, 3.72), (-7, -1.2, 3.42)))
    umbrella(-2.62, .55, .11, (.56, .037, .027), 1.12)
    deckchair((-2.55, .30, .16), ((.55,.045,.023), (.82,.71,.57)))
    towel = [material("Coral beach towel", (.61,.057,.029), .94),
             material("Ivory beach towel stripes", (.84,.77,.61), .92)]
    for stripe in range(13):
        block("Woven towel stripe", (-2.14 + stripe*.151,-1.10,.163),
              (.154,.74,.018),towel[stripe%2],.007)

    lifter, lifter_blink = bather("athlete", skin="#b9784c", hair="#35241b", suit=(.035,.20,.42), sandals=False)
    lifter.root.location = (-.62,-.30,.155)
    lifter.root.rotation_euler.z = -1.32
    combed_hair(lifter.head, "#2a1c15", "#5a3e2c")
    for side, hand in ((-1,lifter.right_hand),(1,lifter.left_hand)):
        fist(lifter, side, "#b9784c")
        dumbbell(hand)
    band = paint("Towelling headband", (.78,.12,.055), rough=.9, relief=.004, grain=60)
    stroke("Sweatband", [(-.006+.127*cos(tau*i/40),.115*sin(tau*i/40),.093) for i in range(41)], [.013]*41, band, lifter.head)

    drinker, drinker_blink = bather("portly", skin="#d8996f", hair="#c9a14e", suit=(.77,.23,.035), smile=True)
    drinker.root.location = (.78,-.18,.155)
    drinker.root.rotation_euler.z = -1.95
    fist(drinker, -1, "#d8996f")
    moustache = paint("Straw moustache", (.60,.38,.12), rough=.7)
    for side in (-1,1):
        stroke("Walrus moustache", [(.139,side*.004,-.017),(.139,side*.028,-.024),(.121,side*.050,-.040),(.108,side*.060,-.055)],
               [.010,.012,.009,.003], moustache, drinker.head)
    straw = paint("Straw sun hat", (.80,.55,.20), rough=.8, relief=.004, grain=75)
    ribbon = paint("Teal hat ribbon", (.022,.25,.25), rough=.7)
    brim = lathe("Woven hat brim", (0,0,0), ((0,.118),(.115,.118),(.205,.107),(.207,.113),(.118,.128),(.112,.190),(.080,.213),(0,.218)), straw)
    brim.parent, brim.location = drinker.head, (-.006,0,0)
    stroke("Hat ribbon", [(-.006+.119*cos(tau*i/40),.119*sin(tau*i/40),.137) for i in range(41)], [.0105]*41, ribbon, drinker.head)
    drink = iced_drink()

    swimmer, _ = bather("swimmer", skin="#a9683f", hair="#241712", suit=(.62,.035,.13), sandals=False)
    swimmer.root.rotation_euler = (0,-1.508,0)
    swimmer.root.location = (-.34,-1.10,.247)
    combed_hair(swimmer.head, "#1d120e", "#4a3022")
    hair = paint("Loose dark hair", (.030,.018,.012), rough=.55)
    for k in range(15):
        y = (k-7)*.021
        stroke("Hair across the towel", [(-.095,y*.8,.06),(-.135,y*1.3,.0),(-.120,y*2.,-.085),(-.108,y*2.5+.01*sin(k*9),-.19)],
               [.022,.024,.017,.004], hair, swimmer.head, 10)
    shade = paint("Smoked sunglass lenses", (.012,.012,.015), rough=.09)
    for side in (-1,1):
        ball("Sunglass lens", (.128,side*.045,.041), (.010,.034,.026), shade, swimmer.head)
        stroke("Sunglass arm", [(.122,side*.076,.047),(.055,side*.104,.045),(-.01,side*.108,.035)], [.0035]*3, shade, swimmer.head, 8)
    stroke("Sunglass bridge", [(.134,-.016,.047),(.138,0,.050),(.134,.016,.047)], [.0035]*3, shade, swimmer.head, 8)

    plane = build()
    plane.root.scale *= .48
    banner, ripple = sun_banner()

    def pose(q):
        t = 16*q
        water(q)
        x = -24.5+66*(q-.13)
        plane.root.location = (x, 13.4+.10*max(0.,x), 4.05+.018*x+.10*sin(t*1.3))
        plane.root.rotation_euler = (.20*pulse(.44,.49,.56,.62,q)*sin((t-7)*5)+.03*sin(t*.9), -.03, .055)
        plane.sample(q, throttle=.81, look=.2*sin(q*tau), time=t*.6)
        banner.location = plane.root.location+Vector((-2.75,-.12,-.16))
        ripple(t)
        spot = plane.root.location+Vector((0,0,.1))
        watch = pulse(.215,.30,.70,.79,q)

        # Alternate curls, a double biceps pose as the plane passes, then back to work.
        flex = pulse(.40,.455,.615,.675,q)
        rest = pulse(.25,.31,.72,.78,q)
        beat = pi*t/1.55
        curls = [(1-rest)*(.5-.5*cos(beat+shift))**1.2 for shift in (0,pi)]
        breath = sin(t*1.9)
        lifter.pose(right=(.05+.18*curls[0],.17,.30+1.95*curls[0]),left=(.05+.18*curls[1],.17,.30+1.95*curls[1]),
                    legs=(.10,-.09),knees=(.05,.03))
        lifter.root.rotation_euler.x = .030*(curls[0]-curls[1])
        if flex:
            for side, arm, elbow in ((-1,lifter.right_arm,lifter.right_elbow),(1,lifter.left_arm,lifter.left_elbow)):
                before = arm.rotation_euler.to_quaternion(), elbow.rotation_euler.y
                bpy.context.view_layer.update()
                squeeze = .02*sin(t*5.2)
                wrist = lifter.root.matrix_world @ (arm.location+Vector((.055,side*(.205-squeeze),.205)))
                reach(lifter, side, wrist, (0,side,.05))
                arm.rotation_euler = before[0].slerp(arm.rotation_euler.to_quaternion(),flex).to_euler()
                elbow.rotation_euler.y = before[1]+(elbow.rotation_euler.y-before[1])*flex
        aim_head(lifter, spot, watch*(1-.45*flex), (.32*sin(t*.55),-.14+.10*curls[0]))
        lifter_blink(max(pulse(a,a+.006,a+.009,a+.016,q) for a in (.07,.18,.33,.52,.69,.86,.95)))

        sip = pulse(.045,.085,.145,.185,q)+pulse(.80,.845,.915,.955,q)
        toast = pulse(.45,.51,.62,.68,q)
        drinker.pose(left=(-.30,.40,1.15),legs=(.07,-.04),knees=(.03,.05))
        drinker.root.rotation_euler.y = -.035-.03*watch+.012*breath
        bpy.context.view_layer.update()
        hip = drinker.root.matrix_world @ Vector((.055,.250,.985))
        reach(drinker, 1, hip, (-.5,1,0))
        aim_head(drinker, spot, watch, (.42*sin(t*.42)*(1-sip),-.02-.05*sip))
        drinker_blink(max(pulse(a,a+.006,a+.009,a+.016,q) for a in (.03,.22,.41,.58,.75,.97)))
        bpy.context.view_layer.update()
        body, head = drinker.root.matrix_world, drinker.head.matrix_world
        waiting = body @ Vector((.355,-.150,1.13+.008*breath))
        lips = head @ Vector((.185,-.012,-.150))
        high = body @ Vector((.33,-.26,1.70))
        cup = waiting.lerp(lips,sip).lerp(high,toast)
        drink.matrix_world = Matrix.Translation(cup) @ upright(-.10*sip+.07*sin(t*6)*toast,drinker.root.rotation_euler.z+pi)
        outward = body.to_quaternion() @ Vector((-.045,-.115,-.030))
        reach(drinker, -1, cup+outward, (-.4,-.55,-1))
        point_fingers(drinker, -1, cup+Vector((0,0,-.006)), -pi/2)

        # She lies back, waves at the plane and lowers one knee.
        wave = pulse(.33,.40,.60,.67,q)
        knee = .98-.42*ease((q-.68)/.12)
        swimmer.pose(head=(.18*sin(t*.4)*(1-watch),.18+.12*watch),legs=(knee,.05),knees=(2*knee,.02),
                     left=(.10,.24,.22),right=(.14,.30,.30))
        swimmer.head.rotation_euler.z += .38*watch*ease((q-.36)/.16)
        bpy.context.view_layer.update()
        raised = swimmer.root.matrix_world @ (swimmer.right_arm.location+Vector((.45,-.05+.15*sin(t*7.5),.10)))
        lying = swimmer.root.matrix_world @ Vector((.075,-.255,.93))
        reach(swimmer, -1, lying.lerp(raised,wave), (0,-1,-.3))
        swimmer.right_hand.rotation_euler = (.30*sin(t*7.5-.6)*wave,0,pi/2*wave)

        pan = pulse(.36,.62,.72,.90,q)
        push = window(q,0,.30)
        pose_camera(camera, (.05+.10*pan,-5.75+.45*push,1.62-.10*push),
                    (-.10+1.15*pan,.1,1.22+.30*pulse(.16,.34,.70,.86,q)))
        camera.data.dof.focus_distance = 5.4

    return pose


def jobsite():
    rng = Random(148)
    earth = material("Sun-dried building site", (.42,.275,.159), .91)
    mortar = material("Dry mortar", (.275,.26,.223), .92)
    bricks = [material("Limestone block", (.47+d,.45+d,.39+d), .82) for d in (-.047, -.021, .006, .046)]
    timber = material("Unpainted scaffold boards", (.33,.189,.095), .88)
    steel = material("Steel support tubes", (.20,.231,.228), .5, .51)
    yellow = material("Construction yellow", (.84,.332,.031), .58, .12)
    white = material("Weathered barrier paint", (.77,.71,.54), .71)
    red = material("Survey red", (.72,.055,.019), .6)
    grain(earth, 27, .6, .055)
    for mat in bricks:
        grain(mat, 17, .69, .041)
    block("Coastal construction yard", (0,4,-.15), (64,55,.29), earth, .04)
    block("Bedding mortar", (0,3.91,.59), (11,.26,1.19), mortar)
    for row in range(5):
        for col in range(21):
            x = -.28 + .522*(col - 10 + (.5 if row%2 else 0))
            z = .12 + .242*row
            block("Scored ashlar masonry", (x,3.75,z), (.504,.37,.223), rng.choice(bricks), .018)
    for i in range(7):
        x = -4.5 + i*1.48
        tubes("Exposed reinforcement", [[(x,3.85,1.17),(x+.024,3.85,1.58+.17*cos(i))]], .013, steel, 1)
    for x in (-3.4,4.2):
        block("Sawhorse crossbar", (x,-.34,.78), (1.12,.095,.145), white, .018)
        for i in range(5):
            board=block("Reflective barrier stripe", (x-.435+i*.217,-.394,.781), (.114,.018,.121), red, .014)
            board.rotation_euler.y = .35
        for leg in (-.45,.45):
            tubes("Sawhorse frame", [[(x+leg,-.57,.04),(x+leg,-.34,.77),(x+leg,-.05,.04)]], .027, steel, 1)
    for i in range(11):
        block("Stacked lumber", (2.85,1.3,.055+.061*i), (2.2-rng.random()*.18,.47,.055), timber,.016)
    for i in range(5):
        block("Crate timber", (-1.66,1.2,.06+.116*i), (.81,.48,.108), timber,.012)
    for i in range(72):
        x, y = rng.uniform(-6,6), rng.uniform(-3,3.4)
        dis = rng.uniform(.013,.07)
        stone = block("Slag and sawcut offcuts", (x,y,dis*.27), (dis*1.8,dis,dis*.57), rng.choice(bricks), .006)
        stone.rotation_euler.z = rng.uniform(0,tau)

    coconut_palms(((-4.7,2.03,0,3.60),(-3.92,5.3,0,2.78),(5.8,5.8,0,3.50),(-6.4,8.5,0,4.70)))
    tower_x, tower_y, tower_z = -.31, 10.25, 5.15
    paths = []
    for x in (-.29,.29):
        for y in (-.29,.29):
            paths.append([(tower_x+x,tower_y+y,0), (tower_x+x,tower_y+y,tower_z)])
    for i in range(12):
        z = i*tower_z/12
        h = z + tower_z/12
        for y in (-.29,.29):
            paths.append([(tower_x-.29,tower_y+y,z), (tower_x+.29,tower_y+y,z),
                          (tower_x-.29,tower_y+y,h)])
    for y in (-.16,.16):
        paths.append([(-3.1,tower_y+y,tower_z), (8.3,tower_y+y,tower_z),
                      (8.3,tower_y+y,tower_z+.45),(-3.1,tower_y+y,tower_z+.45)])
    for i in range(19):
        x = -3+i*.601
        height = tower_z + .45
        paths.append([(x,tower_y-.16,tower_z), (x+.58,tower_y-.16,height), (x+.58,tower_y-.16,tower_z)])
    for x in (-2.5,6.3):
        paths.append([(tower_x,tower_y,tower_z+1.42), (x,tower_y,tower_z+.43)])
    tubes("Lattice tower crane and jib", paths, .029, yellow, 1)
    tubes("Crane hoist cable", [[(5.29,tower_y,tower_z),(5.29,tower_y,4.04)]], .013, steel,1)
    cylinder("Hoist block", (5.29,tower_y,4.04), .09, .21, yellow,12)
    block("Cab of the crane", (tower_x+.56,tower_y-.24,tower_z-.22), (.78,.66,.58), steel, .041)


def helmet(actor, x=0, color=(.84,.32,.027)):
    paint = material("Hard-hat moulding", color, .43)
    hat = sphere("Impact shell", (x,0,1.76), (.139,.14,.101), paint)
    brim = cylinder("Hard-hat brim", (x+.012,0,1.757), .157, .018, paint, 36)
    brim.scale.x = 1.10
    ribs = tubes("Helmet reinforcing ribs", [
        [(x+.138*cos(i*pi/24),offset,.16+.101*sin(i*pi/24)) for i in range(25)]
        for offset in (-.034,0,.034)], .007, paint, 2)
    ribs.parent = actor.head
    for obj in (hat,brim):
        obj.location.z -= 1.60
        obj.parent = actor.head


def mug():
    glass = material("Pressed glass tankard", (.91,.84,.66), .10, glass=.76)
    assert glass.node_tree is not None
    glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .24
    amber = material("Amber ale", (.94,.31,.016), .19, emission=.24, glass=.12)
    foam = material("Ale foam", (.91,.86,.69), .63)
    grain(foam, 94, .49, .012)
    obj = bpy.data.objects.new("Tankard rig",None)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    lathe("Glass tankard", (0,0,0), [(.046,0),(.058,.011),(.058,.108),(.061,.126),
                                      (.058,.134),(.052,.134),(.050,.016),(0,.016)], glass).parent=obj
    angles = [tau*i/48 for i in range(48)]
    rim = [(.048*cos(a),.048*sin(a)) for a in angles]
    sides = [(i,(i+1)%48,48+(i+1)%48,48+i) for i in range(48)]
    faces = sides + [tuple(range(48,96)),tuple(reversed(range(48)))]
    liquid = mesh("Amber ale", [(x,y,z) for z in (.018,.102) for x,y in rim], faces, amber)
    cap = mesh("Foam", [(x,y,z) for z in (.102,.116) for x,y in rim], faces, foam)
    liquid.parent = cap.parent = obj
    ring = [(0,-.055-.034*sin(tau*i/28),.066+.045*cos(tau*i/28)) for i in range(29)]
    tubes("Tankard ear", [ring], .010, glass).parent=obj
    tubes("Pressed facets", [[(.057*cos(a),.057*sin(a),z) for z in (.016,.094)]
                            for a in angles[::3]], .0024, glass, 2).parent=obj

    def pour(tilt, swallowed):
        # Keep the free surface level in world space as the tankard turns.
        for i,(x,y) in enumerate(rim):
            z = .107-.028*swallowed-x*tan(tilt)
            liquid.data.vertices[i+48].co.z = z
            cap.data.vertices[i].co.z = z
            cap.data.vertices[i+48].co.z = z+.013+.0015*sin(i*pi/4)
        liquid.data.update()
        cap.data.update()
    return obj,pour


def hold_tankard(worker, grip):
    arm, forearm = worker.right_arm, worker.right_elbow
    shoulder = arm.location
    offset = grip-shoulder
    direction = offset.normalized()
    down = Vector((0,-.56,-1))
    pole = (down-direction*down.dot(direction)).normalized()
    hand = worker.right_hand.location + Vector((.01,0,-.05))
    a, b = forearm.location.length, hand.length
    projection = (a*a-b*b+offset.length_squared)/(2*offset.length)
    elbow = shoulder + projection*direction + sqrt(max(0,a*a-projection**2))*pole
    arm.rotation_mode = forearm.rotation_mode = "QUATERNION"
    arm.rotation_quaternion = forearm.location.rotation_difference(elbow-shoulder)
    forearm.rotation_quaternion = hand.rotation_difference(
        arm.rotation_quaternion.inverted() @ (grip-elbow))


def saufbier():
    from cinema_guest import guest

    camera = exterior(53, 5.6)
    jobsite()
    east = guest((.70,.17,.014), heading=-2.22, outfit="worker", skin="#94603f",
                 shirt="#36556b", trousers="#49545e", hair="#2a211c", smile=True)
    west = guest((-.75,-.05,.012), heading=-.87, outfit="worker", skin="#c28d5d",
                 shirt="#466d88", trousers="#365569", hair="#4d3021")
    helmet(east, color=(.85,.45,.041))
    helmet(west, color=(.82,.68,.37))
    drink,pour = mug()
    drink.parent = west.root
    scale = 1.27
    drink.scale = (scale,)*3

    def pose(q):
        lift = window(q,.18,.42)*(1-window(q,.65,.82))
        reply = window(q,.42,.58)*(1-window(q,.65,.85))
        sip = window(q,.41,.59)
        tilt = (.21+.45*sip)*lift
        west.pose(head=(.4*(1-lift),.18*lift), left=(.08,.11,.33))
        east.pose(head=(-.42,-.22*reply*(.48+.52*cos(q*35))), left=(.29*reply,.24,.53+.46*reply))
        lip = west.head.location + west.head.rotation_euler.to_matrix() @ Vector((.125,0,-.044))
        drink.rotation_euler = (0,-tilt,0)
        rotation = Matrix.Rotation(-tilt, 3, "Y")
        base = lip - rotation @ Vector((-.055*scale,0,.134*scale))
        drink.location = Vector((.32,-.125,1.03)).lerp(base,lift)
        hold_tankard(west,drink.location + rotation @ Vector((0,-.087*scale,.066*scale)))
        pour(tilt,sip)
        close = window(q,.14,.39)*(1-window(q,.65,.86))
        pose_camera(camera, (.27+.83*q-2.02*close,-4.96+.27*q+2.85*close,1.73-.17*close),
                    (.018-.735*close,.08,1.15+.39*close))

    return pose


def shark_fin():
    slate = material("Wet slate dorsal fin", (.039,.085,.101), .27, .16)
    grain(slate, 22, .52, .021)
    points = []
    rings = ((-.11,-.06,.52,.09), (.06,-.04,.50,.085), (.19,-.11,.42,.068),
             (.30,-.18,.34,.049), (.42,-.25,.24,.036), (.54,-.32,.116,.019), (.62,-.36,.021,.004))
    for z,cx,length,width in rings:
        for i in range(25):
            angle = tau*i/25
            points.append((cx+length*cos(angle),width*sin(angle),z))
    faces = [tuple(range(24,-1,-1))]
    for j in range(len(rings)-1):
        for i in range(25):
            k = (i+1)%25
            faces.append((j*25+i,j*25+k,(j+1)*25+k,(j+1)*25+i))
    faces.append(tuple(range(len(points)-25,len(points))))
    fin = mesh("Recurved shark fin", points, faces, slate)
    for poly in fin.data.polygons:
        poly.use_smooth = True
    return fin


def haitauch():
    from cinema_guest import guest

    camera = exterior(44)
    water = shore(((6.8,-.42,3.33),(8.0,.24,3.67),(-8,-1,2.68)))
    diver = guest((-.8,.46,.15), heading=1.19, outfit="beach", skin="#bd865d",
                  shirt="#3c8172", trousers="#243d54", hair="#3b2821")
    fin = shark_fin()
    rng = Random(771)
    mist = material("Entrained air and sea foam", (.62,.88,.95), .34)
    pearl = material("Backlit spray", (.79,.91,.92), .26, glass=.39)
    center = Vector((.48,3.62,.07))
    droplets = []
    for index in range(154):
        angle = rng.uniform(0,tau)
        speed = rng.uniform(.35,2.7)
        velocity = Vector((speed*cos(angle), speed*sin(angle), rng.uniform(.8,3.65)))
        size = rng.uniform(.012,.046)
        obj = sphere("Arcing impact spray", center, (size,size,size*.83), mist if index%3==0 else pearl,10,6)
        droplets.append((obj,velocity))
    pool = tubes("Foam ring at entry", [[(cos(tau*i/54),sin(tau*i/54),.025) for i in range(55)]],
                 .026, mist,2)
    wake = []
    for side in (-1,1):
        for _ in range(120):
            phase = rng.random()
            spread = rng.uniform(.27,.61)
            fleck = sphere("Breaking bow wave", center, (1,1,1), mist, 8, 4)
            wake.append((fleck,side,phase,spread,rng.uniform(.012,.045)))

    def pose(q):
        water(q)
        sprint = window(q,.08,.41)
        jump = max(0.,min(1.,(q-.38)/.18))
        follow = window(q,.33,.64)
        plunge = window(q,.55,.635)
        stride = sin(tau*sprint*2.7)*(1-window(q,.33,.425))
        reach = window(q,.32,.49)
        pitch = 1.94*window(q,.365,.556)
        # Rotate about the hips so the feet trail the diver through the entry.
        travel = 1.66*jump+.70*plunge-.89*sin(pitch)
        height = 1.03+2.90*jump*(1-jump)-.57*jump-1.16*plunge
        diver.root.location = (-1.17+.90*sprint+cos(1.19)*travel,
                               .31+1.43*sprint+sin(1.19)*travel,
                               height-.89*cos(pitch))
        diver.root.rotation_euler.y = pitch
        bend = .40*(1-reach)
        diver.pose(head=(.06,-.12*plunge),
                   left=(3.03*reach+.55*stride,.16,bend),
                   right=(3.03*reach-.55*stride,.16,bend),
                   legs=(.54*stride,-.54*stride),
                   knees=(.33*sin(pi*jump),.46*sin(pi*jump)))
        for obj in diver.root.children_recursive:
            obj.hide_render = q >= .68
        impact = (q-.554)*7.95
        pool.location = center
        pool.scale = (.18+max(0,impact)*.78, .15+max(0,impact)*.44, 1)
        pool.hide_render = not 0<=impact<=1.05
        for obj, velocity in droplets:
            height = velocity.z*impact - 4.905*impact**2
            obj.location = center + Vector((velocity.x*impact,velocity.y*impact,height))
            obj.hide_render = impact<0 or height<-.05
        swim = window(q,.62,.988)
        fx, fy = 3.61 - 5.70*swim, 5.14+.55*swim
        fin.location = (fx, fy, -.63 + .60*sin(pi*swim)**.68)
        fin.rotation_euler = (.12*sin(42*q),.08*cos(39*q),pi-.10+.06*sin(37*q))
        crest = window(q,.66,.75)*(1-window(q,.89,.99))
        for fleck,side,phase,spread,size in wake:
            age = (phase+q*11)%1
            radius = size*crest*(1-age**2)
            fleck.hide_render = radius<.004
            if not fleck.hide_render:
                dx = -.12+1.65*age
                fleck.location = (fx+dx, fy-.10*dx+side*(.075+age*spread),
                                  .016+sin(age*pi*4+phase)*.019)
                fleck.scale = (radius*1.8,radius,radius*.74)
        camera.data.lens = 48+11*window(q,.57,.75)
        track = window(q,.60,.74)
        pose_camera(camera, (4.72-.95*follow,-3.91+.55*follow,2.72-.21*follow),
                    (-.31+.75*follow+track*(fx-.44)*.66,1.11+2.18*follow+1.63*track,
                     .98-.65*follow+.60*sin(pi*jump)))

    return pose


def sash(winner):
    silk = material("Cerise pageant sash", (.61,.056,.176), .36, .12)
    stitch = material("Pale gold braid", (.83,.535,.164), .38, .50)
    points = []
    for i in range(27):
        t = i/26
        y = .159 - .321*t
        x = .109 + .074*sin(pi*t) - .16*(1-window(t,0,.10))
        z = 1.51 - .517*t - .08*(1-window(t,0,.08))
        slope = .027*window(t,0,.16)
        points.extend(((x,y-.056,z-slope),(x,y+.056,z+slope)))
    cloth = mesh("Sash fitted over swim costume", points,
                 [(i,i+1,i+3,i+2) for i in range(0,len(points)-2,2)], silk)
    cloth.parent = winner.root
    edge = tubes("Ribbon edging", [points[::2], points[1::2]], .0065, stitch, 2)
    edge.parent = winner.root
    scene = bpy.context.scene
    assert scene is not None
    lettering = material("Ivory embroidery", (.99,.89,.63), .41, .17)
    # Follow the ribbon's curve so the stitched letters stay above the silk.
    for i,letter in enumerate("MISS HOLIDAY"):
        if letter == " ":
            continue
        t = .5+(.5-i/11)*.72
        front = bpy.data.curves.new("Sash monogram","FONT")
        assert isinstance(front, bpy.types.TextCurve)
        front.body = letter
        front.align_x = "CENTER"
        front.align_y = "CENTER"
        front.size = .052
        front.extrude = .001
        front.materials.append(lettering)
        text = bpy.data.objects.new(front.name,front)
        scene.collection.objects.link(text)
        text.parent = winner.root
        along = Vector((-.074*pi*cos(pi*t),.321,.517)).normalized()
        across = Vector((0,-.517,.321)).normalized()
        normal = along.cross(across)
        assert isinstance(normal,Vector)
        text.matrix_basis = Matrix(((along.x,across.x,normal.x),
                                    (along.y,across.y,normal.y),
                                    (along.z,across.z,normal.z))).to_4x4()
        text.location = (.114+.074*sin(pi*t),.159-.321*t,1.51-.517*t)
    for i in range(8):
        angle = i*tau/8
        sphere("Gold rosette",(.127,-.15+.029*cos(angle),1.011+.029*sin(angle)),
               (.012,.014,.014),stitch,12,8).parent=winner.root
    sphere("Pearl clasp",(.136,-.15,1.011),(.024,.024,.024),lettering).parent=winner.root


def tiara(winner):
    gold = material("White gold tiara", (.86,.683,.33), .23, .73)
    gems = material("Faceted white crystal", (.82,.93,1), .08, .32, glass=.47)
    paths = [[(.134*cos(t), .143*sin(t), .152+.014*cos(t)) for t in
              (-1.22+i*2.44/46 for i in range(47))]]
    for i in range(-3,4):
        a=i*.28
        height = .055+.054*(1-abs(i)/4)
        paths.append([(.137*cos(a+(j-7)*.020),.144*sin(a+(j-7)*.020),
                       .15+height*sin(pi*j/14)) for j in range(15)])
        sphere("Crown brilliant", (.141*cos(a),.149*sin(a),.153+height), (.016,.016,.021),
               gems,10,6).parent=winner.head
    tubes("Open tiara scrollwork",paths,.0075,gold,3).parent=winner.head



def pageant_costume(winner):
    from cinema_guest import attach, finish, section
    from landmark_render import Model

    for obj in winner.root.children_recursive:
        if obj.type == "MESH" and any(
            mat and mat.name.startswith(("guest-cloth-", "guest-trim-")) for mat in obj.data.materials
        ):
            obj.hide_render = True
    marine = finish("pageant satin", "#3f8a85", .43)
    gold = finish("embroidered gold", "#d2a45c", .54)
    skin = finish("skin", "#d69b72", .64)
    drape = Model()
    section(drape, marine, (
        (.565,-.012,0,.150,.243),(.71,-.011,0,.139,.224),(.83,-.018,0,.124,.211),(.96,-.016,0,.115,.179),
        (1.073,-.008,0,.107,.146),(1.17,-.005,0,.121,.151),(1.25,-.005,0,.153,.178),
        (1.323,-.012,0,.145,.163),(1.362,-.014,0,.119,.151),
    ))
    section(drape, gold, ((.568,-.012,0,.152,.244),(.585,-.012,0,.152,.242)))
    section(drape, skin, ((1.326,-.016,0,.112,.153),(1.395,-.014,0,.087,.181),(1.46,-.01,0,.061,.088)))
    attach(drape,winner.root)
    for side, arm, leg in ((-1,winner.right_arm,winner.right_leg),(1,winner.left_arm,winner.left_leg)):
        thigh = Model()
        section(thigh, skin, ((-.29,.012,0,.063,.064),(-.15,.009,0,.072,.069),(-.022,0,0,.086,.077)))
        attach(thigh,leg)
        shoulder = Model()
        section(shoulder, skin, ((-.125,0,0,.047,.049),(-.073,-.004,0,.054,.056),
                                (-.01,-.004,0,.064,.061),(.04,-.004,-side*.012,.046,.050)))
        attach(shoulder,arm)
    tubes("Satin shoulder straps", [[(.085,side*.115,1.34),(.07,side*.128,1.44),(-.038,side*.121,1.448)]
                                    for side in (-1,1)],.018,
          material("Sea-green strap",(.047,.28,.245),.48)).parent=winner.root
    hair = material("Sunkissed chestnut curls", (.215,.095,.043), .63)
    sheen = material("Honey reflecting in curls", (.354,.165,.073), .64)
    for side in (-1,1):
        points = []
        for i in range(8):
            angle = -.3 + .245*i
            x = -.084+.042*cos(angle*2)
            y = side*(.097+.011*sin(i*1.6))
            z = .084-.036*i
            lock = sphere("Falling curled hair", (x,y,z), (.066,.045,.061), hair,16,10)
            lock.parent = winner.head
            points.append((x+.022,y+side*.036,z+.018))
        tubes("Glancing hair highlights", [points],.007,sheen,2).parent=winner.head

def miss():
    from cinema_guest import guest

    camera = exterior(59, 6.3)
    water = shore(((2.3, .58, 3.01),(3.7,.76,3.86),(-6.8,-.72,3.33)))
    winner = guest((.02,.0,.18), heading=-pi/2+.12, scale=1.06, outfit="beach",
                   skin="#d69b72", shirt="#305b89", trousers="#305b89", hair="#b67b43", smile=True)
    pageant_costume(winner)
    sash(winner)
    tiara(winner)
    flash_a = light("Left press flash", (-1.08,-2.48,2.52), (0,0,1.39),0,(.86,.93,1),.29)
    flash_b = light("Right press flash", (1.30,-2.2,2.18), (0,0,1.42),0,(.94,.96,1),.24)
    fill = light("Portrait bounce from beach", (1.80,-3.7,2.5), (0,0,1.52), 135, (1,.86,.71),2.8)
    rose = material("Hibiscus bouquets", (.55,.057,.092), .52)
    leaf = material("Waxed tropical leaves", (.16,.29,.043), .56)
    for x,y,z in ((-1.4,.92,.25),(1.35,.76,.11),(1.6,.93,.24),(-1.68,1.21,.18)):
        for i in range(7):
            angle=i*tau/7
            sphere("Hibiscus petal", (x+.081*cos(angle), y+.08*sin(angle),z+.14),
                   (.073,.051,.025), rose, 12,8)
            sphere("Ground foliage", (x+.12*cos(angle),y+.12*sin(angle),z),(.14,.062,.09),leaf,12,8)
    satin = material("Photographer lens housing", (.026,.034,.038), .45, .37)
    optic = material("Front element", (.095,.167,.221), .11, .59)
    chrome = material("Brushed silver camera trim",(.51,.54,.58),.28,.71)
    for x,y,z in ((-.85,-1.80,1.04),(.72,-1.52,1.00)):
        block("Foreground press camera",(x,y,z),(.37,.17,.22),satin,.027)
        block("Camera top plate",(x,y,z+.106),(.36,.16,.026),chrome,.008)
        block("Viewfinder housing",(x,y,z+.142),(.124,.165,.059),satin,.012)
        block("Viewfinder glass",(x,y-.085,z+.142),(.086,.012,.036),optic,.005)
        cylinder("Shutter dial",(x+.124,y,z+.135),.036,.031,satin,28)
        for offset,radius,depth,finish in ((.142,.091,.205,satin),(.218,.093,.026,chrome),
                                           (.24,.080,.022,optic)):
            lens = cylinder("Press zoom barrel",(x,y+offset,z),radius,depth,finish,32)
            lens.rotation_euler.x=pi/2

    def pose(q):
        water(q)
        wave = window(q,.12,.31)*(1-window(q,.79,.96))
        tempo = tau*4.2*q
        winner.root.rotation_euler.z = -pi/2+.06+.16*sin(q*tau)
        winner.pose(head=(-.24*sin(q*tau),.095*sin(q*tau*1.4)),
                    right=(.74*wave,(1.02+.16*sin(tempo))*wave,1.92*wave),
                    left=(.17,.14,.34))
        winner.right_elbow.rotation_euler.x = .28*wave*cos(tempo)
        winner.right_hand.rotation_euler.x = .32*wave*sin(tempo)
        flash_a.data.energy = 495*sum(exp(-((q-t)/.013)**2) for t in (.27,.66))
        flash_b.data.energy = 535*sum(exp(-((q-t)/.014)**2) for t in (.43,.81))
        fill.data.energy = 125 + 15*cos(q*tau)
        pose_camera(camera, (-.68+.92*q,-4.38+.33*q,1.70+.08*q), (-.04-.13*wave,.08,1.40+.10*wave))

    return pose


def setup(name):
    return {"ableute": ableute, "saufbier": saufbier, "haitauch": haitauch, "miss": miss}[name]()
