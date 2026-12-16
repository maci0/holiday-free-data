"""The resort guest's beach reactions and the stranded businessman."""

import math
from collections.abc import Callable
from itertools import pairwise
from random import Random

import bpy
import cinema_harbor as harbor
from cinema_guest import guest, rod
from cinema_pier import aim, group
from landmark_render import IDENTITY, MATERIALS, Model, material, sphere
from mathutils import Matrix, Vector
from palm_render import palm, palm_materials


def ease(a, b, q):
    t = min(1.0,max(0.0,(q-a)/(b-a)))
    return t*t*(3-2*t)


def camera(scene, lens):
    data = bpy.data.cameras.new("Beach portrait")
    data.lens = lens
    data.clip_end = 1500
    obj = bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(obj)
    scene.camera = obj
    return obj


def coastline(x, y):
    return -3.6+.48*math.sin(y*.29)+.18*math.sin(y*.74+x)


def surf():
    paint = bpy.data.materials.new("Broken wash at the beach")
    paint.use_nodes = True
    tree = paint.node_tree
    nodes = tree.nodes
    tex = nodes.new("ShaderNodeTexCoord")
    drift = harbor.vector_node(tree,"ADD",tex.outputs["Object"],(0,0,0))
    patches = harbor.noise(tree,drift.outputs[0],11.4,3)
    axis = nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tex.outputs["UV"],axis.inputs[0])
    u = axis.outputs["X"]
    taper = harbor.math_node(tree,"MULTIPLY",u,harbor.math_node(tree,"SUBTRACT",1,u))
    taper = harbor.math_node(tree,"MULTIPLY",4,taper)
    holes = harbor.math_node(tree,"MULTIPLY",patches,taper)
    mask = harbor.ramp(tree,holes,((.38,(0,0,0,1)),(.68,(.88,.88,.88,1))))
    white = nodes.get("Principled BSDF")
    white.inputs["Base Color"].default_value = (.67,.88,.83,1)
    white.inputs["Roughness"].default_value = .48
    mix = nodes.new("ShaderNodeMixShader")
    tree.links.new(mask,mix.inputs[0])
    tree.links.new(nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
    tree.links.new(white.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],nodes.get("Material Output").inputs[0])
    points,faces = [],[]
    for index in range(151):
        y = -37.5+index*.5
        x = coastline(0,y)-.97
        waves = .05*math.sin(y*4.1)+.10*math.sin(y*1.27+.8)
        width = .14+.064*math.cos(y*2.1)
        points.extend(((x+waves-width,y,-.465),(x+waves+width,y,-.465)))
        if index:
            a=index*2
            faces.append((a-2,a-1,a+1,a))
    mesh = bpy.data.meshes.new("Breakwater ripple")
    mesh.from_pydata(points,[],faces)
    uv = mesh.uv_layers.new()
    for polygon in mesh.polygons:
        for loop,point in zip(polygon.loop_indices,polygon.vertices,strict=True):
            uv.uv[loop].vector = (point%2,(point//2)/150)
    mesh.materials.append(paint)
    obj=bpy.data.objects.new(mesh.name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj,drift.inputs[1]


def island(model, x, y, width, length, height, phase):
    rings = []
    for level in range(30):
        t = level/29
        crop = 1-.986*t
        ring = []
        for j in range(100):
            a = j*math.tau/100
            edge = 1+.15*math.cos(5*a+phase+t*5)+.058*math.sin(8*a+t*13)
            crags = .12*math.sin(a*5+t*12)+.06*math.sin(a*11-t*15)
            ring.append((x+width*crop*edge*math.cos(a),y+length*crop*edge*math.sin(a),
                         -.66+height*(t**.86+crags*math.sin(t*math.pi))))
        rings.append(ring)
    model.loft("beach-headland",rings)


def beach(scene, evening=False, lush=False):
    MATERIALS.clear()
    scene.render.film_transparent=False
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=.34 if evening else .20
    harbor.atmosphere(scene,evening)
    light=bpy.data.objects["Maritime sunlight"]
    if evening:
        color=(1,.58,.36)
        light.data.color=color
        light.rotation_euler=Vector((-.64,-.60,.26)).to_track_quat("Z","Y").to_euler()
        light.data.energy=2.0
        light.data.angle=.11
    for name,color,options in (
        ("beach-dry","#e4c28a",{"grain":3.8,"vary":.34}),
        ("beach-wet","#af936e",{"grain":4.1,"vary":.25,"rough":.45}),
        ("beach-headland","#557d63",{"grain":.14,"vary":.40}),
        ("beach-shell","#f7d49e",{"grain":12,"vary":.24}),
        ("beach-pebble","#9f8971",{"grain":4,"vary":.31}),
        ("beach-leaf","#3e7738",{"grain":10,"vary":.39}),
        ("beach-leaf-gold","#668c43",{"grain":4,"vary":.36}),
        ("beach-bract","#c33443",{"grain":11,"vary":.21}),
    ):
        material(name,color,**options)
    sea=harbor.ocean()
    bpy.data.objects["open-ocean"].location.z=-.49
    model=Model()
    ground=[]
    for index in range(161):
        y=-40+index*.5
        edge=coastline(0,y)
        ground.extend(((edge-1.3,y,-.60),(edge-.49,y,-.29),(edge+.38,y,-.11),
                       (edge+1.72,y,.005),(7.2,y,.01),(20,y,.22)))
    for i in range(0,len(ground)-6,6):
        for j in range(5):
            a=i+j
            model.solid("beach-wet" if j<2 else "beach-dry",
                        [ground[index] for index in (a,a+1,a+7,a+6)],[(0,1,2,3)],smooth=True)
    rng=Random(8552)
    for index in range(350):
        x,y=rng.uniform(-4.1,7),rng.uniform(-12,12)
        if x<coastline(x,y)+1.57 or x*x+y*y<.50:
            continue
        scale=rng.uniform(.010,.049)
        model.frustum("beach-shell" if index%4==0 else "beach-pebble",(x,y),.003,scale*.38,
                      scale,scale*.53,7,smooth=False)
    island(model,-81,51,30,40,13,1.9)
    island(model,-150,27,45,27,15,3.6)
    island(model,-89,-37,19,23,5,4.47)
    palm_materials()
    stock=Model()
    palm(stock,rng,Vector((0,0,0)),12.90,-.17,6.1,False)
    parts=tuple(stock.finish({}).values())
    locations=((-1.7,2.00,.34),(-2.23,3.65,.39),(-.64,4.72,.40),(-1.74,-4.16,.30))
    if evening:
        locations=((-2.07,3.50,.32),(-1.1,5.0,.37),(-1.42,7.30,.43))
    for i,(x,y,scale) in enumerate(locations):
        matrix=Matrix.Translation((x,y,0)) @ Matrix.Rotation(.8+i*1.49,4,"Z") @ Matrix.Scale(scale,4)
        for part in parts:
            obj=part.copy() if i else part
            if i:
                scene.collection.objects.link(obj)
            obj.matrix_world=matrix
    for x,y in ((-.8,3.2),(-.7,-3.46),(-1.76,5.26),(1.18,4.41),(1.88,-2.66)) if lush else ((-.9,3.89),(-.99,-4.35)):
        bench=[]
        for i in range(19):
            a=rng.random()*math.tau
            reach=rng.uniform(.24,.71)
            origin=Vector((x,y,.032))
            mid=origin+Vector((reach*math.cos(a)*.52,reach*math.sin(a)*.52,rng.uniform(.1,.52)))
            tip=origin+Vector((reach*math.cos(a),reach*math.sin(a),rng.uniform(.07,.48)))
            normal=Vector((-.09*math.sin(a),.09*math.cos(a),0))
            model.solid("beach-leaf" if i%3 else "beach-leaf-gold",
                        [origin,mid-normal,mid+Vector((0,0,.055)),mid+normal,tip],
                        [(0,1,2),(0,2,3),(1,4,2),(2,4,3)],smooth=True)
            if i%5==0 and lush:
                bench.append(mid)
        for center in bench:
            model.frustum("beach-bract",(center.x,center.y),center.z-.045,center.z+.049,.087,.042,7)
    model.finish({})
    wash,foam=surf()

    def tide(q):
        sea.default_value=(-q*.69,q*.40,0)
        foam.default_value=(q*.16,q*.78,0)
        wash.location.x=.13*math.sin(q*math.tau*3.2)

    return tide


def polished_bubble():
    glass=bpy.data.materials.new("Thought bubble shell")
    glass.use_nodes=True
    tree=glass.node_tree
    fresnel=tree.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value=1.21
    edge=harbor.ramp(tree,fresnel.outputs[0],((.025,(.008,.008,.008,1)),(.86,(.81,.81,.81,1))))
    mix=tree.nodes.new("ShaderNodeMixShader")
    emission=tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value=(.42,.84,1.0,1)
    emission.inputs["Strength"].default_value=1.26
    tree.links.new(edge,mix.inputs[0])
    tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
    tree.links.new(emission.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes.get("Material Output").inputs[0])
    MATERIALS["guest-thought-shell"]=glass


def thought_bubbles(position):
    polished_bubble()
    material("bubble-brass","#f8c04c",rough=.39,metal=.61,glow=.18)
    material("bubble-stamp","#ffe28d",rough=.43,metal=.36,glow=.21)
    core=Model()
    sphere(core,"guest-thought-shell",(0,0,0),(.54,.48,.46),IDENTITY)
    main=group("Daydream",core)
    main.location=position
    marker=Model()
    for x,y,z,r in ((0,0,0,.244),(.045,.195,.191,.096),(.055,-.207,-.145,.100)):
        axis=Matrix.Translation((x,y,z)) @ Matrix.Rotation(math.pi/2,4,"Y")
        marker.frustum("bubble-brass",(0,0),-.028,.028,r,r,48,axis)
        marker.frustum("bubble-stamp",(0,0),.028,.031,r*.88,r*.88,48,axis)
    coin=group("Imagined golden coins",marker)
    coin.parent=main
    letter=bpy.data.curves.new("Embossed currency","FONT")
    letter.body="$"
    letter.align_x="CENTER"
    letter.align_y="CENTER"
    letter.size=.29
    letter.extrude=.004
    letter.materials.append(MATERIALS["bubble-brass"])
    label=bpy.data.objects.new(letter.name,letter)
    bpy.context.scene.collection.objects.link(label)
    label.parent=coin
    label.location=(.037,0,0)
    label.rotation_euler=(math.pi/2,0,math.pi/2)
    beads=[]
    for i in range(3):
        bead=Model()
        r=.034+i*.018
        sphere(bead,"guest-thought-shell",(0,0,0),(r,r,r),IDENTITY)
        beads.append(group("Trailing thought bubble",bead))

    def animate(q):
        born=ease(.36,.54,q)
        fade=1-.85*ease(.94,1.0,q)
        main.hide_render=born<.003
        main.scale=(max(.008,born*fade*(1+.048*math.sin(q*18))),)*3
        main.location=(position[0]+.018*math.sin(q*7),position[1]+.08*math.sin(q*4),position[2]+.088*math.sin(q*5))
        coin.rotation_euler=(.1*math.sin(q*11),.13*math.sin(q*8),-.21+.20*math.sin(q*8))
        for i,bead in enumerate(beads):
            t=.16+.17*i
            bead.location=(.035-.09*t+.019*math.cos(q*12+i),-.104+(position[1]+.104)*t,1.76+(position[2]-1.76)*t)
            rise=ease(.28+i*.04,.44+i*.045,q)*fade
            bead.hide_render=rise<.003
            bead.scale=(max(.008,rise),)*3

    return animate


def bankruptcy(scene):
    tide=beach(scene,lush=False)
    visitor=guest((0,-.17,0),heading=-.23,shirt="#c77944",trousers="#41908a",hair="#633e25",outfit="tourist")
    view=camera(scene,40)
    bubble=thought_bubbles((-.11,-.97,2.21))

    def pose(q):
        think=ease(.09,.23,q)*(1-ease(.55,.72,q))
        ponder=ease(.28,.45,q)*(1-ease(.81,.94,q))
        shrug=ease(.63,.77,q)*(1-ease(.91,1,q))
        visitor.pose(head=(-.14-.27*ponder,.045+.48*ponder-.15*shrug),
                     left=(.08+.41*shrug,.12+.70*shrug,.15+.31*shrug),
                     right=(.09+.67*think,.15+.28*shrug,.12+1.54*think))
        push=ease(.03,.40,q)
        aim(view,(4.75-1.92*push,-2.28+.60*push,2.20-.48*push),
            (0,-.36-.18*ponder,1.10+.70*push))
        bubble(q)
        tide(q)

    return pose


def crab(position):
    model=Model()
    sphere(model,"crab-shell",(0,0,.096),(.122,.157,.053),IDENTITY)
    sphere(model,"crab-light",(.028,0,.086),(.089,.145,.043),IDENTITY)
    for side in (-1,1):
        y=.055*side
        rod(model,"crab-shell",(.067,y,.118),(.118,y,.151),.014,.009)
        sphere(model,"crab-eye",(.119,y,.152),(.018,.016,.016),IDENTITY)
    body=group("Scarlet shore crab",model)
    body.location=position
    legs,claws=[],[]
    for side in (-1,1):
        for index in range(4):
            x=.067-index*.043
            joints=Model()
            rod(joints,"crab-shell",(0,0,0),(-.042,side*.068,-.001),.019,.014)
            rod(joints,"crab-light",(-.042,side*.068,-.001),(-.061,side*.101,-.064),.014,.005)
            leg=group("Crab walking leg",joints)
            leg.parent=body
            leg.location=(x,side*.107,.078)
            legs.append((side,index,leg))
        arms=Model()
        rod(arms,"crab-shell",(0,0,0),(.083,side*.065,.018),.028,.027)
        sphere(arms,"crab-shell",(.100,side*.068,.021),(.051,.035,.031),IDENTITY)
        for toe in (-1,1):
            rod(arms,"crab-light",(.120,side*.068+.018*toe,.023),
                (.168,side*.068+.040*toe,.022),.019,.007)
            rod(arms,"crab-shell",(.168,side*.068+.04*toe,.022),(.177,side*.068+.015*toe,.022),.008,.004)
        claw=group("Crab claw",arms)
        claw.parent=body
        claw.location=(.065,side*.092,.082)
        claws.append((side,claw))

    def pose(q,x,y,heading):
        phase=q*36
        body.location=(x,y,.013+.009*math.sin(phase)**2)
        body.rotation_euler.z=heading
        for side,index,leg in legs:
            wave=phase+index*math.pi+side*.52
            leg.rotation_euler=(side*.27*math.sin(wave),0,.29*math.cos(wave))
        for side,claw in claws:
            claw.rotation_euler=(0,-.18+.29*math.sin(phase*.54+side),side*.15*math.cos(phase*.45))

    return pose


def ecology(scene):
    tide=beach(scene,lush=True)
    for name,color in (("crab-shell","#c33324"),("crab-light","#ed6d38"),("crab-eye","#2b2522")):
        material(name,color,rough=.41,grain=26,vary=.09)
    first=crab((1.04,-1.06,0))
    second=crab((1.66,-1.70,0))
    visitor=guest((0,.36,0),heading=-.43,shirt="#d6bc6e",trousers="#467b65",hair="#3a2b21",outfit="explorer")
    view=camera(scene,39)

    def pose(q):
        alert=ease(.12,.25,q)*(1-.76*ease(.64,.93,q))
        point=ease(.29,.42,q)*(1-ease(.69,.86,q))
        recoil=ease(.57,.64,q)*(1-ease(.77,.98,q))
        visitor.pose(head=(-.15-.53*alert,-.24-.42*alert),
                     left=(.18+.23*recoil,.12+.54*recoil,.21+.34*recoil),
                     right=(.14+.61*point,.18+.19*point,.23+.36*point),
                     legs=(.05,-.09), knees=(.025,.07))
        visitor.root.rotation_euler.z=-.43-.21*alert
        crossing=ease(.03,.83,q)
        first(q,1.02-.22*crossing,-1.61+1.43*crossing,-.22+.21*math.sin(q*4))
        second(q+.65,1.51-.46*crossing,-2.14+1.68*crossing,-.18+.17*math.cos(q*5))
        aim(view,(4.27-.59*q,-3.16+.48*q,2.85-.41*q),(0,-.43,.80-.075*alert))
        tide(q)

    return pose


def luggage():
    material("travel-case","#7c4334",rough=.64,vary=.22,grain=12,bands=.29)
    material("travel-binding","#ac774a",rough=.57,vary=.15,grain=8)
    material("travel-brass","#d7954a",rough=.32,metal=.63)
    m=Model()
    m.box("travel-case",(-.12,-.29,0),(.125,.29,.45))
    for y in (-.18,.18):
        for x in (-.127,.127):
            m.box("travel-binding",(x-.011,y-.025,.02),(x+.011,y+.025,.45))
        m.box("travel-binding",(-.12,y-.026,.445),(.12,y+.026,.458))
        m.box("travel-brass",(.124,y-.033,.342),(.143,y+.033,.378))
    for x in (-.119,.124):
        for y in (-.27,.27):
            for z in (.025,.407):
                m.box("travel-binding",(x-.019,y-.025,z-.016),(x+.019,y+.025,z+.033))
    for side in (-1,1):
        rod(m,"travel-brass",(0,side*.068,.448),(0,side*.063,.517),.018,.014)
    rod(m,"travel-binding",(0,-.061,.52),(0,.061,.52),.020,.020)
    return group("Travel case",m,{"travel-case":.021,"travel-binding":.008})


def hotel_key(hand):
    key=Model()
    rail=[(.035,-.008+.043*math.cos(a),-.103+.043*math.sin(a))
          for a in (i*math.tau/29 for i in range(30))]
    for start,end in pairwise(rail):
        rod(key,"travel-brass",start,end,.008,.008)
    rod(key,"travel-brass",(.033,-.037,-.127),(.035,-.123,-.213),.010,.010)
    key.box("travel-brass",(.028,-.128,-.219),(.045,-.097,-.197))
    key.box("travel-brass",(.028,-.107,-.231),(.045,-.088,-.205))
    root=group("Returned hotel-room key",key)
    root.parent=hand
    return root


def old_jetty(scene):
    material("jetty-wood","#8f6542",rough=.57,vary=.23,grain=6,bands=.42)
    material("jetty-post","#694d38",rough=.74,vary=.30,grain=5,bands=.31)
    model=Model()
    for i in range(29):
        x=-2.9-i*.21
        model.box("jetty-wood",(x-.194,2.00,.084),(x,3.33,.182))
        if i%7==0:
            for y in (2.04,3.31):
                model.frustum("jetty-post",(x,y),-.92,.70,.087,.069,16)
    for y in (2.11,3.26):
        model.beam("jetty-post",(-2.9,y,.057),(-8.97,y,.057),.145)
    model.finish({})


def stranded(scene):
    tide=beach(scene,evening=True)
    old_jetty(scene)
    guest_actor=guest((0,.21,0),heading=-.22,outfit="business",shirt="#d0c0a6",trousers="#9f8d77",
                      skin="#bd895f",hair="#4c4339")
    case=luggage()
    case.location=(.085,.67,.019)
    case.rotation_euler.z=-.46
    hotel_key(guest_actor.right_hand)
    view=camera(scene,48)
    for name,position,color,power in (
        ("Front bounce",(3.8,-2.65,3.56),(.94,.76,.57),180),
        ("Cool shore bounce",(-1.18,1.67,5),(.45,.69,1),130),
    ):
        area=bpy.data.lights.new(name,"AREA")
        area.color=color
        area.energy=power
        area.shape="DISK"
        area.size=4.5
        obj=bpy.data.objects.new(name,area)
        scene.collection.objects.link(obj)
        aim(obj,position,(0,0,1))

    def pose(q):
        review=ease(.12,.32,q)*(1-ease(.51,.71,q))
        palm=ease(.53,.76,q)*(1-.63*ease(.89,1,q))
        guest_actor.pose(head=(-.10-.29*review-.18*palm,-.04-.43*review+.17*palm),
                         right=(.10+.77*review,.15+.17*palm,.16+1.12*review+.39*palm),
                         left=(.12+.26*palm,.12+.79*palm,.19+.29*palm),legs=(.05,-.04))
        guest_actor.root.rotation_euler.z=-.22-.18*palm
        aim(view,(3.32-.77*q,-1.74-.18*q,1.81-.04*q),(0,.01,1.04+.14*q))
        tide(q)

    return pose


def setup(name: str) -> Callable[[float], None]:
    scene=bpy.context.scene
    assert scene is not None
    pose={"abpleite":bankruptcy,"aboeko":ecology,"pleite":stranded}[name](scene)
    pose(0)
    return pose
