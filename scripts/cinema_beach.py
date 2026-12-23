"""Beach news footage."""

from math import cos, pi, sin, tau
from random import Random

import bpy
from cinema_events import (
    aim,
    block,
    camera_and_light,
    grain,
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
        aim_head,
        bather,
        dumbbell,
        fist,
        iced_drink,
        pulse,
        sun_banner,
        upright,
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


def setup(name):
    return {"ableute": ableute, "haitauch": haitauch}[name]()
