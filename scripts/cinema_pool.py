"""Animated resort-pool vignettes for the gold and piranha films."""

from math import cos, exp, pi, sin, sqrt, tau
from random import Random

import bpy
from cinema_airfield import lighting
from cinema_lagoon import box, empty, grid, material, mesh, noise_input, sphere, tube
from cinema_surf import lens, point_camera
from mathutils import Euler, Vector


def smooth(lo, hi, progress):
    t = min(1, max(0, (progress-lo)/(hi-lo)))
    return t*t*(3-2*t)


def blend(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def textured(name, colors, roughness, scale, relief, stretch=(1,1,1)):
    mat, _ = material(name, colors[1], roughness)
    noise_input(mat, scale, [(.22, colors[0]), (.76, colors[1])], relief, stretch)
    return mat


def lathe(name, profile, materials, bands=None, sides=32, parent=None):
    vertices = [(radius*cos(tau*i/sides), radius*sin(tau*i/sides), z)
                for radius,z in profile for i in range(sides)]
    faces = []
    indices = []
    for j in range(len(profile)-1):
        for i in range(sides):
            a, b = j*sides+i, j*sides+(i+1)%sides
            faces.append((a,b,b+sides,a+sides))
            if bands:
                indices.append(bands[j])
    obj = mesh(name,vertices,faces,materials,indices if bands else None,True)
    obj.parent = parent
    return obj


def yard(rng, gold):
    limestone = textured('Honed coral limestone',((.38,.29,.17),(.76,.64,.43)),.75,7,.031)
    paving = textured('Travertine pavement',((.43,.36,.20),(.69,.60,.41)),.79,5,.034)
    interior = textured('Indigo mosaic and pool grout',((.012,.11,.14),(.032,.32,.35)),.42,9,.025)
    tiles = [material('Hand glazed turquoise tile',color,.29)[0] for color in
             [(.016,.33,.36),(.009,.21,.26),(.026,.43,.40),(.031,.26,.29),(.024,.39,.40)]]
    tile_shader = interior.node_tree.nodes.get('Principled BSDF')
    nodes = interior.node_tree.nodes
    link = interior.node_tree.links.new
    texture = nodes.new('ShaderNodeTexCoord')
    grout = nodes.new('ShaderNodeTexBrick')
    grout.inputs['Scale'].default_value = 7.3
    grout.inputs['Brick Width'].default_value = .55
    grout.inputs['Row Height'].default_value = .53
    grout.inputs['Mortar Size'].default_value = .025
    grout.inputs['Color1'].default_value = (.023,.33,.37,1)
    grout.inputs['Color2'].default_value = (.011,.21,.28,1)
    grout.inputs['Mortar'].default_value = (.089,.42,.44,1)
    link(texture.outputs['Object'],grout.inputs['Vector'])
    link(grout.outputs['Color'],tile_shader.inputs['Base Color'])
    if not gold:
        lace = nodes.new('ShaderNodeTexVoronoi')
        lace.feature = 'DISTANCE_TO_EDGE'
        lace.inputs['Scale'].default_value = 3.1
        jiggle = nodes.new('ShaderNodeTexNoise')
        jiggle.inputs['Scale'].default_value = 3.0
        jiggle.inputs['Detail'].default_value = 2.3
        link(texture.outputs['Object'],jiggle.inputs['Vector'])
        amplitude = nodes.new('ShaderNodeVectorMath')
        amplitude.operation = 'SCALE'
        amplitude.inputs['Scale'].default_value = .21
        link(jiggle.outputs['Color'],amplitude.inputs[0])
        offset = nodes.new('ShaderNodeVectorMath')
        offset.operation = 'ADD'
        link(texture.outputs['Object'],offset.inputs[0])
        link(amplitude.outputs[0],offset.inputs[1])
        link(offset.outputs[0],lace.inputs['Vector'])
        blue = nodes.new('ShaderNodeValToRGB')
        blue.color_ramp.elements[0].color = (.092,.41,.46,1)
        blue.color_ramp.elements[1].position = .059
        blue.color_ramp.elements[1].color = (.002,.034,.054,1)
        link(lace.outputs['Distance'],blue.inputs[0])
        link(blue.outputs[0],tile_shader.inputs['Emission Color'])
        tile_shader.inputs['Emission Strength'].default_value = .48
    for x,y,sx,sy in [(-9.2,0,9.0,18),(9.2,0,9.0,18),(0,-7.4,9.5,4.3),(0,7.4,9.5,4.3)]:
        box('Limestone pool courtyard',(x,y,-.16),(sx,sy,.32),paving)
        for i in range(round(sx/.55)):
            for j in range(round(sy/.55)):
                tx = x+sx*((i+.5)/round(sx/.55)-.5)
                ty = y+sy*((j+.5)/round(sy/.55)-.5)
                box('Weathered limestone pavers',(tx,ty,.006+rng.random()*.009),
                    (sx/round(sx/.55)-.015,sy/round(sy/.55)-.015,.036),limestone if (i+j)%13==0 else paving)
    box('Mosaic pool floor',(0,0,-1.45),(9.3,11.0,.24),interior)
    for side in (-1,1):
        box('Pool side wall',(side*4.64,0,-.625),(.27,11.37,1.55),interior)
        box('Pool end wall',(0,side*5.56,-.625),(9.30,.27,1.55),interior)
        for i in range(54):
            y=-5.62+(i+.5)*.208
            box('Glazed pool coping',(side*4.66,y,.095),(.43,.201,.19),rng.choice(tiles))
        for i in range(45):
            x=-4.54+(i+.5)*.202
            box('Glazed pool coping',(x,side*5.50,.095),(.197,.44,.19),rng.choice(tiles))
    silver, _ = material('Brushed stainless pool fittings',(.64,.69,.70),.23,.84)
    for y in (3.85,4.47):
        tube('Bent stainless pool ladder',[(4.97,y,.11),(4.94,y,.56),(4.85,y,.77),(4.65,y,.81),
             (4.49,y,.70),(4.42,y,.49),(4.42,y,-.94)],[.034]*7,silver,12)
    for z in (-.21,-.47,-.73):
        tube('Pool ladder rung',[(4.42,3.85,z),(4.42,4.47,z)],[.041,.041],silver,10)
    teak = textured('Sun warmed teak',((.19,.087,.031),(.45,.263,.111)),.57,
                    8,.021,(.28,2.5,1))
    if gold:
        ivory, _ = material('Ivory nonslip diving board',(.78,.74,.61),.68)
        for x in (5.09,5.47):
            box('Diving board support',(x,.72,.161),(.128,.59,.34),silver)
        vertices = [(x,y,.31+.068*sin((5.55-x)*.78))
                    for x,y in [(3.03,.33),(5.61,.33),(5.61,1.12),(3.03,1.12)]]
        deck = mesh('Springboard',vertices,[(0,1,2,3)],[ivory])
        thick = deck.modifiers.new('Board thickness','SOLIDIFY')
        thick.thickness=.092
        for y in (.40,1.05):
            tube('Diving board decorative line',[(3.10,y,.377),(5.6,y,.313)],[.014,.013],teak,7)
    vermilion, _ = material('Coral canvas parasol',(.56,.086,.032),.69)
    linen, _ = material('Warm striped canvas',(.78,.69,.46),.72)
    for x,y in [(-6.3,3.1),(-8.0,.65),(6.6,5.05),(6.9,-3.55)]:
        yaw = .09 if x>0 else -.31
        chair = empty('Poolside teak lounger')
        chair.location = (x,y,.055)
        chair.rotation_euler.z = yaw
        for sign in (-1,1):
            u=sign*.36
            for points in [[(u,-.83,.04),(u,.63,.39)],[(u,.71,.04),(u,-.55,.39)],
                           [(u,-.80,.37),(u,.39,.37),(u,.71,.92)]]:
                tube('Poolside lounger frame',points,[.036]*len(points),teak,7,chair)
        canvas = grid('Striped poolside sling',9,16,
                      lambda u,v: ((u-.5)*.69,-.80+1.52*v,
                                   .374+max(0,v-.77)*2.37-.034*sin(pi*v)*sin(pi*u)),
                      [vermilion,linen],lambda u,v:int(u*9)%2)
        canvas.parent = chair
    for x,y in [(-6.8,2.0),(7.75,6.12),(-7.2,-4.02)]:
        tube('Parasol wooden pole',[(x,y,.03),(x,y,2.35)],[.052,.029],teak,11)
        verts = [(x,y,2.51)]
        for i in range(16):
            a=tau*i/16
            verts.append((x+1.13*cos(a),y+1.13*sin(a),2.14+.044*(i%2)))
        mesh('Striped awning',[*verts],[(0,i+1,(i+1)%16+1) for i in range(16)],
             [vermilion,linen],[(i//2)%2 for i in range(16)],True)
    beyond = textured('Warm beach sand',((.40,.31,.175),(.66,.53,.33)),.9,4,.078)
    for x,y,sx,sy in [(-27.1,0,27.0,19.1),(27.1,0,27.0,19.1),
                      (0,17.8,81.2,17.0),(0,-18,81.2,17.1)]:
        box('Coastal garden ground',(x,y,-.234),(sx,sy,.44),beyond)
    box('Distant beach horizon',(-7,86,-.37),(200,122,.15),
        material('Tropical sea horizon',(.013,.22,.30),.26)[0])
    garden(rng, teak)


def garden(rng,bark):
    stucco = textured('Sunlit hotel plaster',((.54,.41,.23),(.85,.68,.42)),.79,8,.022)
    tile = textured('Terracotta hotel pan tiles',((.28,.065,.027),(.62,.184,.070)),.64,7,.063,(3,.37,1))
    glass, _ = material('Deep blue-green veranda shadows',(.021,.066,.076),.37)
    vine = [material('Tropical garden leaves',color,.49)[0] for color in
            [(.058,.186,.019),(.16,.32,.035),(.28,.39,.063)]]
    flower = [material('Bougainvillea flower bracts',color,.61)[0] for color in
              [(.59,.034,.078),(.78,.176,.081),(.78,.44,.066)]]
    for x,y in [(-8,12),(-1.8,13),(4.7,13.5),(11,12.5)]:
        box('Whitewashed resort villa',(x,y,1.39),(5.95,3.8,2.8),stucco)
        verts=[(x-3.14,y-2.03,2.8),(x+3.14,y-2.03,2.8),(x+3.14,y+2.03,2.8),
               (x-3.14,y+2.03,2.8),(x-2.52,y,3.77),(x+2.52,y,3.77)]
        mesh('Hipped terracotta roof',verts,[(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],[tile])
        for k in range(4):
            xx=x-1.97+k*1.31
            box('Recessed terrace shutters',(xx,y-1.908,1.42),(.77,.071,1.38),glass)
            for j in range(6):
                box('Louver in shutter',(xx,y-1.956,.94+j*.185),(.68,.028,.032),bark)
    for x,y,h in [(-10.6,4.25,5.0),(-6.4,8.3,5.8),(-1.0,8.4,5.4),(4.41,9.15,4.7),
                   (8.3,8.3,5.3),(10.4,3.53,4.8),(-10.6,-1.0,4.4),(-12,13,5.6),(13,13,6.1)]:
        start = Vector((x,y,-.1))
        head = start+Vector((rng.uniform(-1.32,.92),rng.uniform(-.39,.8),h))
        trunk = [start.lerp(head,i/13)+Vector((.54*sin(i*pi/13),0,0)) for i in range(14)]
        tube('Curving palm trunk',trunk,[.17-i*.006 for i in range(14)],bark,8)
        vertices,faces,indices = [],[],[]
        for j in range(11):
            az = j*tau/11+rng.uniform(-.11,.11)
            arm = Vector((cos(az),sin(az),0))*rng.uniform(1.51,2.32)
            wing = Vector((-arm.y,arm.x,0))*.29
            for i in range(1,13):
                t=i/13
                base = head+arm*t+Vector((0,0,.61*sin(t*pi)-1.02*t*t))
                for sign in (-1,1):
                    ab = sin(t*pi)**.7
                    tip = base+wing*sign*ab+arm*.22*ab-Vector((0,0,.34*ab))
                    middle = base.lerp(tip,.46)
                    k=len(vertices)
                    vertices.extend((base,middle-arm*.036,middle+Vector((0,0,.035)),middle+arm*.036,tip))
                    faces.extend(((k,k+1,k+2),(k,k+2,k+3),(k+1,k+4,k+2),(k+2,k+4,k+3)))
                    indices.extend([rng.randrange(3)]*4)
        mesh('Palm crown leaflets',vertices,faces,vine,indices,True)
    jar = textured('Glazed terracotta planter',((.27,.076,.030),(.58,.249,.10)),.56,8,.038)
    for x,y in [(-5.93,6.3),(4.73,6.15),(-5.95,-4.58),(5.95,-4.75),(-6.0,-1.9)]:
        pot = lathe('Terracotta pool planter',[(.001,.045),(.27,.045),(.32,.14),(.43,.54),
            (.46,.57),(.46,.63),(.39,.65),(.36,.54),(.19,.16),(.001,.13)],[jar],sides=24)
        pot.location=(x,y,0)
        for j in range(25):
            a=rng.uniform(0,tau)
            radius=rng.uniform(.11,.66)
            pt=(x+radius*cos(a),y+radius*sin(a),rng.uniform(.58,1.24))
            leaf=sphere('Glossy poolside foliage',pt,(.195,.089,.038),rng.choice(vine))
            leaf.rotation_euler.z=a
            if j%3==0:
                for k in range(3):
                    ang=k*tau/3+a
                    bract=sphere('Bright bougainvillea bracts',(pt[0]+.07*cos(ang),pt[1]+.07*sin(ang),pt[2]+.06),
                                 (.082,.048,.017),rng.choice(flower))
                    bract.rotation_euler.z=ang


def swimmer(name, complexion, shorts_color, hair_color, goggles=False):
    skin, skin_shader = material('Sunlit swimmer skin',complexion,.48)
    skin_shader.inputs['Subsurface Weight'].default_value = .045
    noise_input(skin,28,[(.23,tuple(c*.81 for c in complexion)),(.73,tuple(c*1.15 for c in complexion))],.009)
    hair = textured('Pool guest hair',(tuple(c*.68 for c in hair_color),hair_color),.66,20,.025)
    shorts, _ = material('Bathing shorts',shorts_color,.67)
    binding, _ = material('Bathing shorts binding',tuple(c*.58 for c in shorts_color),.55)
    shade, _ = material('Warm shaded facial details',tuple(c*.61 for c in complexion),.48)
    white, _ = material('Eye white',(.43,.40,.32),.36)
    dark, _ = material('Pupil and swim goggle seal',(.022,.032,.039),.37)
    root = empty(name)
    sphere('Anatomical chest',(0,0,.337),(.148,.228,.263),skin,root)
    sphere('Swimmer waist',(-.008,0,.149),(.122,.159,.183),skin,root)
    sphere('Bathing shorts pelvis',(0,0,-.005),(.133,.173,.141),shorts,root)
    waist = lathe('Bathing shorts waistband',[(.96,-.020),(1,.004),(.98,.043)],[binding],sides=20,parent=root)
    waist.scale=(.128,.166,.50)
    waist.location=(-.003,0,.078)
    sphere('Swimmer neck',(.014,0,.551),(.076,.079,.106),skin,root)
    head = empty('Swimmer head control')
    head.location=(.021,0,.681)
    head.parent=root
    sphere('Swimmer head',(.008,0,.039),(.111,.089,.137),skin,head)
    sphere('Hairline',(-.024,0,.105),(.110,.093,.088),hair,head)
    sphere('Rounded jaw',(.046,0,-.022),(.082,.064,.076),skin,head)
    sphere('Nose',(.115,0,.038),(.039,.028,.031),skin,head)
    sphere('Lower lip',(.117,0,-.013),(.013,.037,.008),shade,head)
    for side in (-1,1):
        sphere('Ear',(.005,side*.080,.033),(.035,.025,.047),skin,head)
        sphere('Eye socket',(.096,side*.040,.061),(.027,.024,.016),shade,head)
        sphere('Eye',(.111,side*.039,.063),(.016,.017,.009),white,head)
        sphere('Iris',(.123,side*.039,.064),(.006,.007,.007),dark,head)
    if goggles:
        plastic, _ = material('Aqua swim goggle lens',(.042,.19,.24),.22,.36)
        for side in (-1,1):
            sphere('Swim goggle eye cup',(.112,side*.043,.067),(.023,.039,.025),dark,head)
            sphere('Mirrored swim lens',(.128,side*.043,.070),(.015,.030,.018),plastic,head)
        tube('Goggle nose bridge',[(.124,-.036,.064),(.128,0,.075),(.124,.036,.064)],
             [.012,.009,.012],dark,7,head)
        track=[(.069+.097*cos(tau*i/32),.093*sin(tau*i/32),.076+.012*cos(tau*i/32))
               for i in range(33)]
        tube('Goggle strap',track,[.009]*len(track),dark,5,head)

    def bone(label, radius, mat, profile):
        obj = lathe(label,[(max(.001,r*radius),z) for z,r in profile],
                    [mat],sides=13,parent=root)
        return obj

    limbs=[]
    for side in (-1,1):
        upper_arm = bone('Upper arm',.071,skin,[(-.15,.02),(-.04,.58),(.17,1),(.48,.93),(.88,.67),(1.03,.46),(1.1,.01)])
        lower_arm = bone('Forearm',.057,skin,[(-.07,.01),(0,.63),(.26,1),(.62,.74),(1,.52),(1.10,.01)])
        hand = sphere('Hand',(0,0,0),(.035,.041,.084),skin,root)
        hip = bone('Swim shorts leg opening',.107,shorts,[(-.14,.01),(-.05,.73),(.20,1),(.63,.93),(1,.77),(1.06,.01)])
        thigh = bone('Thigh',.096,skin,[(-.06,.02),(.03,.64),(.28,1),(.62,.84),(1.03,.64),(1.14,.01)])
        calf = bone('Calf',.072,skin,[(-.05,.01),(.06,.66),(.33,1),(.62,.81),(1.02,.57),(1.11,.01)])
        foot = sphere('Bare foot',(0,0,0),(.101,.060,.035),skin,root)
        limbs.append((upper_arm,lower_arm,hand,hip,thigh,calf,foot))

    def direct(obj, a, b):
        axis = Vector(b)-Vector(a)
        obj.location = a
        obj.rotation_euler = axis.to_track_quat('Z','Y').to_euler()
        obj.scale.z = axis.length

    def pose(arms, legs, gaze=(0,0,0)):
        head.rotation_euler=gaze
        for i,(upper,fore,hand,hip,thigh,calf,foot) in enumerate(limbs):
            s=2*i-1
            shoulder=(.005,s*.183,.447)
            elbow, wrist=arms[i]
            direct(upper,shoulder,elbow)
            direct(fore,elbow,wrist)
            direction=(Vector(wrist)-Vector(elbow)).normalized()
            hand.location=Vector(wrist)+direction*.046
            hand.rotation_euler=direction.to_track_quat('Z','Y').to_euler()
            pelvis=Vector((-.004,s*.092,-.041))
            knee, ankle=legs[i]
            direct(hip,pelvis,pelvis.lerp(Vector(knee),.41))
            direct(thigh,pelvis,knee)
            direct(calf,knee,ankle)
            foot.location=Vector(ankle)+Vector((.052,0,-.020))
    return root, pose


def coin_bank(rng):
    golds = [material('Minted gold alloy',color,rough,metal)[0] for color,rough,metal in
             [((.82,.48,.061),.24,.78),((.74,.35,.035),.29,.82),((.92,.61,.12),.27,.78),
              ((.56,.27,.027),.33,.75),((.84,.55,.104),.21,.85)]]
    bottom = textured('Sand packed with gold dust',((.19,.089,.012),(.68,.38,.058)),.44,22,.075)

    def bed(x,y):
        return -.265 + .11*sin(x*1.14-y*.84)*cos(y*.81+x*.53)+.043*sin(x*2.86+y*.76)

    grid('Drifts of gold beneath loose coins',78,91,
         lambda u,v:((x:=-4.48+8.96*u),(y:=-5.33+10.66*v),bed(x,y)),[bottom])
    vertices, faces, indices = [], [], []
    for j in range(101):
        for i in range(86):
            x = -4.46+i*.103+rng.uniform(-.033,.034)
            y = -5.27+j*.105+rng.uniform(-.032,.030)
            if abs(x)>4.46 or abs(y)>5.30:
                continue
            radius = rng.uniform(.052,.093)
            z = bed(x,y)+rng.uniform(.012,.094)
            tilt_x, tilt_y = rng.uniform(-.67,.67),rng.uniform(-.72,.72)
            rot = rng.uniform(0,tau)
            segments = 20
            k = len(vertices)
            for height in (-.009,.009):
                for n in range(segments):
                    angle = tau*n/segments+rot
                    dx,dy = radius*cos(angle),radius*sin(angle)
                    vertices.append((x+dx,y+dy,z+tilt_x*dx+tilt_y*dy+height))
            shade = rng.randrange(len(golds))
            faces.append(tuple(k+segments+n for n in range(segments)))
            indices.append(shade)
            for n in range(segments):
                nxt = (n+1)%segments
                faces.append((k+n,k+nxt,k+segments+nxt,k+segments+n))
                indices.append((shade+int(n%3==0))%len(golds))
    mesh('Individually minted coins across the pool',vertices,faces,golds,indices)
    coin_template = lathe('Embossed gold medallion',[(0,-.013),(.068,-.013),(.078,-.012),(.082,-.007),
        (.083,.008),(.080,.013),(.073,.013),(.069,.009),(.057,.009),(.053,.012),
        (.046,.012),(.041,.009),(.032,.009),(.027,.015),(.020,.016),(.016,.012),
        (0,.012)],golds,[0,1,2,1,2,3,4,0,2,0,1,3,2,4,2,1],48)
    coin_template.location.z=-9
    for _ in range(380):
        x,y=rng.uniform(-4.37,4.37),rng.uniform(-5.21,5.21)
        coin = bpy.data.objects.new('Embossed gold lying on the pile',coin_template.data)
        bpy.context.collection.objects.link(coin)
        coin.location=(x,y,bed(x,y)+rng.uniform(.072,.135))
        coin.rotation_euler=(rng.uniform(-.82,.82),rng.uniform(-.82,.80),rng.uniform(0,tau))
        coin.scale=(rng.uniform(.78,1.26),)*3
    flight=[]
    for i in range(265):
        coin=bpy.data.objects.new('Flying gold medallion',coin_template.data)
        bpy.context.collection.objects.link(coin)
        coin.scale=(rng.uniform(.67,1.24),)*3
        flight.append((coin,rng.uniform(0,tau),rng.uniform(.28,2.87),rng.uniform(.16,.64),
                       rng.uniform(0,.12),rng.uniform(0,tau),rng.uniform(.31,.61)))
    return bed,flight


def gold_dive():
    rng=Random(332)
    sky=lighting(bpy.context.scene)
    sky.inputs[1].default_value=.83
    yard(rng,True)
    bed, coins=coin_bank(rng)
    diver, articulation=swimmer('Gold pool diver',(.46,.23,.115),(.019,.244,.29),(.064,.034,.020),True)
    camera=lens('Gold dive tracking camera',36)

    def pose(q):
        approach=smooth(0,.42,q)
        crouch=smooth(.38,.51,q)*(1-smooth(.51,.585,q))
        launch=smooth(.50,.56,q)
        takeoff=.535
        impact=.694
        flight=min(1,max(0,(q-takeoff)/(impact-takeoff)))
        paddle=smooth(impact,.82,q)
        sink=smooth(.658,.735,q)
        rise=smooth(.728,.80,q)
        x=7.06-3.63*approach-2.81*flight-3.38*paddle
        y=.723+.46*paddle+.075*sin(tau*q)
        z=.947+.36*smooth(.105,.235,q)-.26*crouch
        z+=1.16*sin(pi*flight)-1.21*sink+.13*rise
        diver.location=(x,y,z)
        diver.rotation_euler=(.062*sin(34*q)*paddle,
                              (-.14*launch+1.88*smooth(.548,.683,q))-.27*rise,pi)
        gait=sin(q*tau*13)*(1-smooth(.33,.435,q))
        swimming=smooth(.795,.89,q)
        arms=[]
        legs=[]
        for s in (-1,1):
            beat=gait*s
            arm=(-.062-.13*beat-.28*crouch,s*.205,.137+.03*abs(beat)+.16*crouch)
            wrist=(-.012-.19*beat-.48*crouch,s*.236,-.124+.035*abs(beat)+.27*crouch)
            arm=blend(arm,(.035,s*.14,.77),launch)
            wrist=blend(wrist,(.055,s*.076,1.04),launch)
            stroke=sin(q*48+s*pi*.5)
            arm=blend(arm,(.26+.27*stroke,s*.28,.37+.21*cos(q*48+s*pi*.5)),swimming)
            wrist=blend(wrist,(.40+.26*stroke,s*.31,.29+.41*cos(q*48+s*pi*.5)),swimming)
            arms.append((arm,wrist))
            knee=(.181*beat+.22*crouch,s*.092,-.43+.12*abs(beat)+.13*crouch)
            ankle=(.34*beat-.09*crouch,s*.103,-.892+.12*max(0,-beat)+.19*crouch)
            knee=blend(knee,(-.04,s*.12,-.452),launch)
            ankle=blend(ankle,(-.083,s*.106,-.88),launch)
            knee=blend(knee,(.091*stroke,s*.087,-.44),paddle)
            ankle=blend(ankle,(.16*stroke,s*.09,-.89),paddle)
            legs.append((knee,ankle))
        articulation(arms,legs,(.012,.14*crouch-.25*paddle,.05*sin(q*17)))
        for i,(coin,angle,reach,apex,delay,spin,duration) in enumerate(coins):
            moment=.685+delay*.48 if i<211 else .803+delay*.84
            age=(q-moment)/(duration*.35)
            if age<0:
                coin.hide_render=True
                continue
            coin.hide_render=False
            arm=min(1,age)
            splash_x=.68 if i<211 else .36-2.68*smooth(.75,.89,moment)
            xx=max(-4.38,min(4.38,splash_x+reach*arm*cos(angle)))
            yy=max(-5.2,min(5.2,.76+reach*arm*sin(angle)))
            floor=bed(xx,yy)
            coin.location=(xx,yy,floor+.076+max(0,4*arm*(1-arm))*apex*(1+reach*.68))
            coin.rotation_euler=(spin+arm*11.2,spin*.9+arm*8.4,angle+arm*12.3)
        # Reveal the pool, track the arc from the side, then crane above the wake.
        widen=smooth(.042,.44,q)
        track=smooth(.423,.57,q)
        crane=smooth(.727,1,q)
        camera_from=blend((8.36,-2.55,1.92),(6.15,-8.57,4.86),widen)
        aim=blend((6.53,.75,1.08),(1.82,.48,.62),widen)
        camera_from=blend(camera_from,(x+1.10,-4.14,1.90+.73*flight),track)
        aim=blend(aim,(x-.34,y,z+.12),track)
        camera_from=blend(camera_from,(1.64,-4.15,15.27),crane)
        aim=blend(aim,(-.28,.10,0),crane)
        camera.data.lens=33+5*widen-3.5*crane
        point_camera(camera,camera_from,aim,.034-.054*q)
    pose(0)
    return pose


def chlorinated_water():
    water, shader=material('Sunlit chlorinated pool water',(.50,.89,.84),.095)
    shader.inputs['Transmission Weight'].default_value=.94
    shader.inputs['IOR'].default_value=1.333
    shader.inputs['Coat Weight'].default_value=.11
    noise_input(water,2.75,[(.23,(.083,.30,.33)),(.77,(.72,.92,.89))],.014,(1.0,1.75,1))
    obj=grid('Refracting pool surface',132,133,lambda u,v:(-4.50+9.0*u,-5.42+10.84*v,-.13),[water])
    coords=[v.co.copy() for v in obj.data.vertices]
    foam,foam_shader=material('Shining edges of pool ripples',(.53,.88,.85),.24,.18)
    foam_shader.inputs['Alpha'].default_value=.20
    foam_shader.inputs['Emission Color'].default_value=(.18,.57,.57,1)
    foam_shader.inputs['Emission Strength'].default_value=.12
    rings=mesh('Circular ripples where water is disturbed',[(0,0,-9)]*(12*144),
               [(j*144+i*2,j*144+i*2+1,j*144+(i*2+3)%144,j*144+(i*2+2)%144)
                for j in range(12) for i in range(72)],[foam],smooth=True)

    def wave(x,y,q):
        motion=.014*sin(x*3.7+y*2.8-13*q)+.009*sin(x*5.32-y*3.96+q*18)
        for cx,cy,start,amp in [(3.88,.87,.46,.076),(-1.62,.31,.74,.073),(-2.29,.82,.84,.061)]:
            age=q-start
            if age>0:
                d=sqrt((x-cx)**2+(y-cy)**2)
                motion+=amp*exp(-((d-age*15)/.61)**2)*sin(d*19-age*66)*max(.07,1-age*2.2)
        return -.14+motion

    def pose(q):
        for vert,v in zip(obj.data.vertices,coords):
            vert.co.z=wave(v.x,v.y,q)
        obj.data.update()
        for n in range(12):
            cx,cy,start=[(3.88,.87,.445),(-1.62,.31,.715),(-2.29,.82,.821)][n//4]
            age=q-start-(n%4)*.021
            radius=.095+age*9.47
            for j in range(72):
                theta=tau*j/72
                for i in range(2):
                    r=radius+i*.016*(1+sin(theta*8+n))
                    x,y=cx+r*cos(theta),cy+r*sin(theta)
                    z=wave(x,y,q)+.017 if 0<=age<.33 else -9
                    rings.data.vertices[n*144+j*2+i].co=(x,y,z)
        rings.data.update()
    return wave,pose


def pool_floater():
    raft=empty('Yellow inflatable pool raft')
    yellow,_=material('Glossy citrus yellow raft vinyl',(.91,.64,.021),.26)
    navy,_=material('Petrol blue inflatable edging',(.025,.26,.32),.32)
    cream,_=material('Warm yellow welded seams',(.97,.75,.044),.36)
    points=[(-1.12,-.28,.002),(-1.04,-.47,.004),(-.78,-.52,.011),(.85,-.52,.013),
            (1.14,-.41,.024),(1.24,-.22,.033),(1.24,.22,.03),(1.13,.43,.025),
            (.85,.53,.016),(-.78,.53,.012),(-1.04,.43,.009),(-1.12,.27,.002),(-1.12,-.28,.002)]
    tube('Inflatable raft tubular perimeter',points,[.135]*len(points),yellow,16,raft)
    for y in (-.51,.51):
        sphere('Dark decorative rail',(.054,y,-.041),(1.055,.134,.058),navy,raft)
    for j in range(7):
        y=-.389+j*.129
        sphere('Individually welded inflatable chamber',(.02,y,.013),(1.06,.098,.083),
               yellow if j%2 else cream,raft)
    sphere('Inflatable head rest',(-.77,0,.096),(.36,.49,.12),yellow,raft)
    for i in range(5):
        j=-.32+i*.16
        tube('Head rest weld',[(-1.07,j,.106),(-.82,j,.207),(-.49,j,.113)],[.013,.011,.011],cream,8,raft)
    return raft


def bucket():
    body=empty('Fish bucket control')
    chrome,_=material('Water-spotted galvanized steel',(.39,.50,.52),.32,.83)
    noise_input(chrome,19,[(.20,(.24,.34,.35)),(.80,(.65,.74,.74))],.018,(1,1,1.6))
    inner,_=material('Galvanized bucket interior',(.19,.27,.29),.39,.72)
    black,_=material('Black bucket handle grip',(.029,.037,.041),.72)
    lathe('Galvanized bucket with tapered walls',[(.001,0),(.233,0),(.249,.031),(.274,.25),
        (.320,.568),(.327,.584),(.334,.609),(.324,.624),(.304,.611),(.303,.583),
        (.252,.249),(.224,.050),(.001,.052)],[chrome,inner],[0,0,0,0,0,0,0,0,1,1,1,1],
        43,body)
    for height,r in [(.055,.249),(.18,.264),(.29,.280),(.571,.320)]:
        lathe('Rolled stiffening rib',[(r-.002,height-.014),(r+.014,height-.007),
             (r+.014,height+.006),(r-.002,height+.014)],[chrome],sides=43,parent=body)
    arc=[(.335*cos(pi*i/25),0,.532+.433*sin(pi*i/25)) for i in range(26)]
    tube('Swinging metal bucket bail',arc,[.015]*len(arc),chrome,9,body)
    tube('Bucket carrying grip',[(-.12,0,.938),(0,0,.972),(.12,0,.939)],[.037,.041,.037],black,11,body)
    liquid,liquid_shader=material('Water held in the bucket',(.27,.72,.75),.122)
    liquid_shader.inputs['Transmission Weight'].default_value=.68
    liquid_shader.inputs['IOR'].default_value=1.333
    water=lathe('Water visible in bucket',[(0,.448),(.28,.448)],[liquid],sides=39,parent=body)
    return body,water


def fish_bucket():
    from cinema_sealife import clone, piranha_template

    rng=Random(470)
    sky=lighting(bpy.context.scene)
    sky.inputs[1].default_value=.75
    yard(rng,False)
    wave,water_pose=chlorinated_water()
    fill=bpy.data.lights.new('Light scattered through the water','AREA')
    assert isinstance(fill,bpy.types.AreaLight)
    fill.size=5
    fill.color=(.55,.91,1)
    sunlight=bpy.data.objects.new('Pool skylight',fill)
    assert bpy.context.scene is not None
    bpy.context.scene.collection.objects.link(sunlight)
    raft=pool_floater()
    carrier,carry_pose=swimmer('Poolside guest carrying a bucket',(.39,.185,.081),
                               (.061,.18,.24),(.053,.029,.018))
    passenger,pass_pose=swimmer('Pool guest on the yellow float',(.63,.336,.171),
                                (.58,.087,.038),(.158,.079,.026))
    pail,liquid=bucket()
    original_body,original_tail,original_fin=piranha_template()
    fish=[]
    for i in range(12):
        shell=clone(original_body)
        tail=clone(original_tail,shell)
        near,far=clone(original_fin,shell),clone(original_fin,shell)
        tail.location.x=-.91
        near.location=(.31,-.207,-.158)
        near.scale.y=-1
        far.location=(.31,.207,-.158)
        shell.scale=(rng.uniform(.16,.23),)*3
        fish.append((shell,tail,near,far,rng.uniform(0,tau),rng.uniform(-1,1),rng.random()))
    for obj in (original_body,original_tail,original_fin):
        bpy.data.objects.remove(obj,do_unlink=True)
    splash,splash_shader=material('Pool spray droplets',(.79,.89,.87),.14)
    splash_shader.inputs['Transmission Weight'].default_value=.34
    splash_shader.inputs['Emission Color'].default_value=(.32,.62,.61,1)
    splash_shader.inputs['Emission Strength'].default_value=.21
    template=sphere('Foamy pool splash particle',(0,0,-9),(.032,.032,.031),splash)
    drops=[]
    for i in range(177):
        obj=clone(template)
        drops.append((obj,rng.uniform(0,tau),rng.uniform(.19,1.52),rng.uniform(.22,1.2),
                      rng.uniform(.69,1.20),i%3,rng.uniform(0,.058)))
    bubbles=[(clone(template),rng.uniform(0,tau),rng.uniform(.005,.021))
             for _ in range(84)]
    bpy.data.objects.remove(template,do_unlink=True)
    camera=lens('Poolside commotion camera',33)
    resting_arms=[((.015,-.212,.157),(.06,-.143,.242)),((.021,.210,.148),(.066,.148,.232))]
    resting_legs=[((.075,-.11,-.42),(.072,-.117,-.867)),((.104,.116,-.423),(.068,.116,-.868))]

    def pose(q):
        water_pose(q)
        step=smooth(0,.346,q)
        tip=smooth(.355,.510,q)*(1-smooth(.562,.688,q))
        gait=sin(q*103)*(1-smooth(.235,.34,q))
        carrier.location=(7.46-2.36*step,.82+.095*sin(q*18)*(1-step),.956+.019*abs(gait))
        carrier.rotation_euler=(.02*cos(q*27)*(1-step),.285*tip,pi+.073*sin(q*14)*(1-step))
        hanging=Vector((.15,.567,-.19))
        pouring=Vector((.67,.32,.33))
        wrist=hanging.lerp(pouring,tip)
        legs=[]
        for s in (-1,1):
            beat=s*gait
            legs.append(((beat*.16,s*.094,-.455+.11*max(0,beat)),(beat*.29,s*.11,-.892+.10*max(0,beat))))
        elbow=blend((.066,.368,.139),(.35,.249,.24),tip)
        carry_pose([((.067-.13*gait,-.215,.148),(-.021-.31*gait,-.254,-.11+.26*tip)),
                    (elbow,wrist)],
                   legs,(0,.18*tip,.087*sin(q*11)))
        pail.rotation_euler=(.091*cos(q*33)*(1-step),-.094+tip*-1.61,.11*cos(q*25)*(1-step))
        carrier_rotation=Euler(carrier.rotation_euler).to_matrix()
        hand=carrier.location+carrier_rotation@wrist
        pail_turn=Euler(pail.rotation_euler).to_matrix()
        pail.location=hand-pail_turn@Vector((0,0,.962))
        liquid.hide_render=q>.473
        for i,(shell,tail,near,far,phase,jitter,delay) in enumerate(fish):
            release=.448+.083*delay
            age=q-release
            if age < 0:
                xx=.13*cos(phase+q*15)+.025*jitter
                yy=.12*sin(phase+q*15)
                zz=.45+.078*cos(q*55+phase)**4
                shell.location=pail.location+pail_turn@Vector((xx,yy,zz))
                shell.scale=(.130+.025*delay,)*3
                shell.rotation_euler=(.12,.61*sin(q*25+phase),phase+q*15)
                shell.hide_render = i>=5
            else:
                shell.hide_render=False
                travel=smooth(0,.27,age)
                ballistic=min(1,age/.09)
                x=4.49-6.68*travel+jitter*.46+.12*cos(age*29+phase)*travel
                y=.87+jitter*(.15+1.4*travel)+travel*.33*sin(age*32+phase)
                z=(1-ballistic)**2*(.47+.23*delay)+sin(pi*ballistic)*.20
                z-=ballistic*(.36+.37*delay+.10*sin(age*25+phase))
                shell.location=(x,y,z)
                shell.scale=(.153+.067*delay,)*3
                shell.rotation_euler=(.25*sin(age*61+phase),-.28*sin(age*49+phase),
                                       pi-.37*sin(age*23+phase))
            tail.hide_render=near.hide_render=far.hide_render=shell.hide_render
            tail.rotation_euler.z=.69*sin(q*109+phase)
            near.rotation_euler.x=.58*sin(q*83+phase)
            far.rotation_euler.x=-near.rotation_euler.x
        alarm=smooth(.694,.819,q)
        dump=smooth(.780,.855,q)
        recovery=smooth(.876,1,q)
        rx=-1.71-.71*alarm-.56*dump
        ry=.18+.19*sin(q*7)+.37*alarm
        rz=wave(rx,ry,q)+.114
        raft.location=(rx,ry,rz)
        raft.rotation_euler=(.073*sin(q*22)+2.7*dump,.060*cos(q*16)-.27*alarm,.43+.73*alarm)
        roll = (1-dump)*.13*sin(q*33)+alarm*.9
        local=(-.035,-.013+.48*dump,.24+.15*alarm)
        raft_turn=Euler(raft.rotation_euler).to_matrix()
        on_raft=raft.location+raft_turn @ Vector(local)
        swimming=Vector((-2.28-.31*recovery,.95-.38*recovery,-.12+.15*recovery))
        passenger.location=on_raft.lerp(swimming,dump)
        passenger.rotation_euler=(roll*(1-dump),-pi/2+.70*alarm*(1-dump)+.22*dump,
                                  .43+.52*alarm-.63*dump)
        arms=[]
        limbs=[]
        for i,(arm, leg) in enumerate(zip(resting_arms,resting_legs)):
            side=2*i-1
            flap=sin(q*91+side*pi*.42)
            arms.append((blend(arm[0],(.16,side*.37,.55+.16*flap),alarm),
                         blend(arm[1],(.34,side*.65,.68+.15*flap),alarm)))
            limbs.append((blend(leg[0],(.25,side*.16,-.38+.087*flap),alarm),
                          blend(leg[1],(.38,side*.19,-.73-.10*flap),alarm)))
        pass_pose(arms,limbs,(.07,.37*alarm,.11+.32*alarm))
        for obj,angle,spread,high,size,event,delay in drops:
            age=(q-(.478,.742,.832)[event]-delay)/(.122+.04*size)
            if age<0 or age>1:
                obj.hide_render=True
                continue
            obj.hide_render=False
            cx,cy=((4.19,.87),(-1.79,.28),(-2.29,.81))[event]
            dist=spread*age*(.47 if event==0 else 1)
            dx,dy=dist*cos(angle),dist*sin(angle)
            z=wave(cx+dx,cy+dy,q)+.012+high*4*age*(1-age)*(.47 if event==0 else .79)
            obj.location=(cx+dx,cy+dy,z)
            obj.scale=(.026*size*(1-age*.45),.026*size*(1-age*.45),.028*size*(1.12+high*.26))
        submerged=.546 <= q < .715
        fill.energy=85 if submerged else 0
        for i,(bubble,phase,radius) in enumerate(bubbles):
            bubble.hide_render=not submerged
            if submerged:
                x,y,z=fish[i%len(fish)][0].location
                rise=(phase/tau+q*6)%1
                bubble.location=(x+.16+.63*rise,y+.07*sin(phase+q*33),z+rise*.61)
                bubble.hide_render=z+rise*.61>-.19
                bubble.scale=(radius,radius,radius*.84)
        if .22 <= q < .546:
            t=smooth(.22,.55,q)
            # The bucket insert holds long enough to show the fish before the release.
            eye=(6.13-1.23*t,-.84-1.9*t,1.96-.34*t)
            target=pail.location+Vector((-.05-.66*t,0,.45-.04*t))
            camera.data.lens=40-5*t
            point_camera(camera,eye,target,-.018)
        elif .546 <= q < .715:
            t=(q-.546)/.169
            sunlight.location=(2.78-5.87*t,.90,-.21)
            camera.data.lens=33
            eye=(1.54-3.28*t,-1.62-.51*t,-.62+.11*sin(pi*t))
            point_camera(camera,eye,(2.78-5.87*t,.90,-.55),.029-.065*t)
        else:
            t=smooth(.715,1,q)
            cut=float(q>=.715)
            camera.data.lens=33+19*cut+6*t
            eye=(7.60-2.45*cut-4.15*t,-8.25-1.21*t,7.15-.63*cut-1.57*t)
            point_camera(camera,eye,(.90-2.46*cut-1.12*t,.42,0),.028-.052*t)
    pose(0)
    return pose


def setup(name: str):
    """Build the selected pool and sample normalized time."""
    if name=='abgeld':
        return gold_dive()
    if name=='piranhas':
        return fish_bucket()
    raise ValueError(name)
