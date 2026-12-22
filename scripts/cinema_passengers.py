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


def dream_coin(parent, offset, radius, index):
    marker=Model()
    axis=Matrix.Rotation(math.pi/2,4,"Y")
    marker.frustum("bubble-brass",(0,0),-.032,.032,.232,.232,96,axis)
    for sign in (-1,1):
        face=axis @ Matrix.Rotation(0 if sign>0 else math.pi,4,"X")
        marker.frustum("bubble-stamp",(0,0),.032,.037,.212,.212,96,face)
        for i in range(36):
            a=i*math.tau/36
            marker.frustum("bubble-brass",(.19*math.cos(a),.19*math.sin(a)),.037,.041,.008,.008,8,face)
    for i in range(80):
        a=i*math.tau/80
        marker.frustum("bubble-brass",(.232*math.cos(a),.232*math.sin(a)),-.03,.03,.005,.005,6,axis)
    coin=group(f"Daydream coin {index}",marker)
    coin.parent=parent
    coin.location=offset
    coin.scale=(radius/.232,)*3
    letter=bpy.data.curves.new("Embossed currency","FONT")
    letter.body="$"
    letter.align_x="CENTER"
    letter.align_y="CENTER"
    letter.size=.36
    letter.extrude=.005
    letter.bevel_depth=.003
    letter.materials.append(MATERIALS["bubble-relief"])
    for sign in (-1,1):
        label=bpy.data.objects.new(letter.name,letter)
        bpy.context.scene.collection.objects.link(label)
        label.parent=coin
        label.location=(sign*.043,0,0)
        label.rotation_euler=(math.pi/2,0,sign*math.pi/2)
    return coin


def thought_bubbles(position):
    polished_bubble()
    material("bubble-brass","#f3a322",rough=.29,metal=.65,glow=.12)
    material("bubble-stamp","#ffdb62",rough=.34,metal=.45,glow=.16)
    material("bubble-relief","#a74e0b",rough=.28,metal=.51)
    core=Model()
    sphere(core,"guest-thought-shell",(0,0,0),(.54,.53,.46),IDENTITY)
    main=group("Daydream",core)
    coins=[dream_coin(main,offset,r,i) for i,(offset,r) in enumerate((
        ((.13,0,0),.233),((-.04,.255,.157),.124),((.015,-.262,-.118),.125)))]
    beads=[]
    for i in range(3):
        bead=Model()
        r=.034+i*.018
        sphere(bead,"guest-thought-shell",(0,0,0),(r,r,r),IDENTITY)
        beads.append(group("Trailing thought bubble",bead))
    spray=[]
    for i in range(18):
        drop=Model()
        r=.012+.004*(i%4)
        sphere(drop,"guest-thought-shell",(0,0,0),(r,r,r*1.64),IDENTITY)
        spray.append(group("Bubble spray",drop))

    def animate(q):
        born=ease(.635,.751,q)
        burst=ease(.906,.926,q)
        fade=1-ease(.923,.932,q)
        size=born*fade*(1+.083*math.sin(39*q-28)+.13*burst)
        main.scale=(max(.0001,size),)*3
        main.location=(position[0]+.018*math.sin(q*7),position[1]+.08*math.sin(q*9),position[2]+.052*math.sin(q*18))
        for i,coin in enumerate(coins):
            angle=(q-.73)*math.tau
            coin.rotation_euler=(.1*math.sin(q*19+i),.15*math.sin(q*23+i),
                                 -.28+(.46 if not i else .85)*math.sin(angle*4+2*i))
        for i,bead in enumerate(beads):
            t=.15+.17*i
            bead.location=(.035-.09*t+.019*math.cos(q*12+i),-.144+(main.location.y+.144)*t,1.76+(main.location.z-1.76)*t)
            rise=ease(.56+i*.046,.63+i*.046,q)*fade
            bead.scale=(rise,)*3
        for i,drop in enumerate(spray):
            t=max(0,q-.924)*14
            a=i*math.tau/18
            distance=.44+t*(.41+.15*(i%5))
            drop.scale=((1-ease(.06,.72,t)) if t>0 else 0.,)*3
            drop.location=main.location+Vector((.17*math.sin(i),distance*math.cos(a),distance*math.sin(a)-1.64*t*t))
            drop.rotation_euler.x=a-math.pi/2-2*t

    return animate


def combed_hair(head, dark, light):
    material("strand-shadow",dark,rough=.52)
    material("strand-light",light,rough=.46)
    locks=Model()
    rng=Random(42)
    for i in range(114):
        angle=(i+rng.uniform(-.2,.2))*math.tau/114
        end=1.81-.67*max(0,math.cos(angle))+.095*math.sin(angle*5)**2+rng.uniform(-.04,.052)
        radius=rng.uniform(.0014,.0033)
        paint="strand-light" if i%4==0 else "strand-shadow"
        points=[]
        for j in range(19):
            t=j/18
            a=angle-.33*math.sin(t*math.pi)
            phi=.04+(end-.04)*t
            ridge=1+.012*math.cos(a*23+phi*.95)+.009*math.sin(a*39-phi*2)
            points.append((-.011+.159*math.sin(phi)*math.cos(a)*ridge,
                           .121*math.sin(phi)*math.sin(a)*ridge,.044+.139*math.cos(phi)))
        for j,(start,stop) in enumerate(pairwise(points)):
            rod(locks,paint,start,stop,radius*math.sin((j+1)*math.pi/19),
                radius*math.sin((j+2)*math.pi/19),6)
    group("Swept locks",locks).parent=head


def bankruptcy(scene):
    tide=beach(scene,lush=False)
    visitor=guest((0,-.17,0),heading=-.23,shirt="#c77944",trousers="#41908a",hair="#633e25",outfit="tourist")
    combed_hair(visitor.head,"#55321f","#855331")
    view=camera(scene,40)
    bubble=thought_bubbles((-.03,-.79,2.26))

    def pose(q):
        think=ease(.04,.15,q)*(1-ease(.24,.36,q))
        down=ease(.17,.28,q)*(1-ease(.46,.55,q))
        ponder=ease(.5,.66,q)*(1-ease(.935,.99,q))
        shrug=ease(.73,.85,q)*(1-ease(.929,1,q))
        pop=ease(.92,.946,q)*(1-ease(.946,1,q))
        visitor.pose(head=(-.14-.44*ponder+.18*down,.045+.57*ponder-.31*down-.28*pop),
                     left=(.08+.48*shrug,.12+.64*shrug,.15+.54*shrug),
                     right=(.09+.67*think+.33*shrug,.15+.49*shrug,.12+1.54*think+.65*shrug))
        visitor.head.rotation_euler.x=.12*math.sin(q*18)*down-.1*ponder
        push=ease(.26,.48,q)
        back=ease(.515,.717,q)
        aim(view,(4.25-3.26*push+1.68*back,-2.18+1.72*push-1.03*back,2.23-.44*push+.08*back),
            (0,-.25+.06*push-.24*back,1.04+.54*push+.407*back-.09*pop))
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
        body.location=(x,y,.001+.009*math.sin(phase)**2)
        body.rotation_euler.z=heading
        for side,index,leg in legs:
            wave=phase+index*math.pi+side*.52
            leg.rotation_euler=(side*.27*math.sin(wave),0,.29*math.cos(wave))
        for side,claw in claws:
            claw.rotation_euler=(0,-.18+.29*math.sin(phase*.54+side),side*.15*math.cos(phase*.45))

    return pose


def clear_foliage(seat,ahead):
    """Remove the ground leaves that would pass through somebody sitting at this spot."""
    import bmesh

    for obj in [o for o in bpy.context.scene.objects if o.type=="MESH"]:
        if (obj.matrix_world.translation-Vector((-1.7,2.,0))).length>.01:
            continue
        obj.data=obj.data.copy()
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        waiting=set(bm.verts)
        doomed=[]
        while waiting:
            piece,queue=[],[waiting.pop()]
            while queue:
                vert=queue.pop()
                piece.append(vert)
                for edge in vert.link_edges:
                    other=edge.other_vert(vert)
                    if other in waiting:
                        waiting.remove(other)
                        queue.append(other)
            if len(piece)>40:
                continue
            for edge in {edge for vert in piece for edge in vert.link_edges}:
                a,b=(obj.matrix_world @ vert.co for vert in edge.verts)
                points=[a.lerp(b,i/6)-seat for i in range(7)]
                if any(.72<p.z<1.7 and abs(p.dot(ahead)-.02)<.30 and
                       abs(p.x*ahead.y-p.y*ahead.x)<.31 for p in points):
                    doomed.extend(piece)
                    break
        bmesh.ops.delete(bm,geom=doomed,context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()


def ecology(scene):
    from cinema_bathers import aim_head, bather, butterfly, pulse
    from cinema_pensioner import paint, point_fingers, reach, stroke
    from cinema_service import lathe

    tide=beach(scene,lush=True)
    for name,color in (("crab-shell","#c33324"),("crab-light","#ed6d38"),("crab-eye","#2b2522")):
        material(name,color,rough=.41,grain=26,vary=.09)
    first=crab((1.04,-1.06,0))
    second=crab((1.66,-1.70,0))
    visitor,blink=bather("slim",skin="#c98a60",hair="#3a2b21",suit=(.030,.30,.34),smile=True,sandals=False,inseam=.29,rise=.985)
    combed_hair(visitor.head,"#33251c","#6a4b34")
    straw=paint("Yellow straw hat",(.86,.60,.12),rough=.8,relief=.004,grain=75)
    band=paint("Black hat band",(.030,.027,.025),rough=.7)
    hat=lathe("Straw hat",(0,0,0),((0,.115),(.114,.115),(.196,.104),(.198,.110),(.117,.126),(.110,.196),(.098,.206),(0,.209)),straw)
    hat.parent=visitor.head
    stroke("Hat band",[(.1185*math.cos(math.tau*i/40),.1185*math.sin(math.tau*i/40),.138) for i in range(41)],
           [.012]*41,band,visitor.head)
    heading=-.52
    seat=Vector((-1.10,1.66,-.752))
    ahead=Vector((math.cos(heading),math.sin(heading),0))
    aside=Vector((-ahead.y,ahead.x,0))
    clear_foliage(seat,ahead)
    insect,flap=butterfly()
    insect.scale=(1.5,)*3
    view=camera(scene,60)

    def flight(q,perch):
        """Wander in from the flowers, settle on the finger, then climb away."""
        arrive=ease(.24,.47,q)
        leave=ease(.80,1.02,q)
        entry=seat+Vector((-.5,1.68,2.0))
        drift=Vector((.22*math.sin(q*41),.20*math.sin(q*29+1),.15*math.sin(q*53)))*(1-arrive+leave)
        exit_=ahead*.35+aside*1.1+Vector((0,0,.80))
        return entry.lerp(perch,arrive).lerp(perch+exit_,leave)+drift*min(1.,8*max(1-arrive,leave)), max(1-arrive,leave)

    def pose(q):
        t=12.64*q
        wake=ease(.10,.165,q)
        listen=pulse(.175,.245,.365,.425,q)
        offer=pulse(.355,.455,.835,.93,q)
        delight=ease(.47,.54,q)
        tap=pulse(.55,.60,.92,.99,q)*max(0.,math.sin(t*2*math.pi/1.48))
        visitor.root.location=seat
        visitor.root.rotation_euler=(0,-.10+.05*wake+.010*math.sin(t*1.7),heading)
        visitor.pose(legs=(2.03,1.72),knees=(1.22-.10*tap,.64))
        visitor.left_knee.rotation_euler.x=.05*tap
        bpy.context.view_layer.update()
        body=visitor.root.matrix_world
        perch=body @ Vector((.44,.20,1.45+.006*math.sin(t*1.7)))
        place,flying=flight(q,perch)
        glance=.75*pulse(.145,.175,.20,.235,q)-.62*pulse(.215,.25,.36,.40,q)
        watch=ease(.30,.40,q)
        aim_head(visitor,place,watch*.93,(glance,-.42+.42*wake+.05*listen))
        visitor.head.rotation_euler.x=-.20*listen+.10*delight*math.sin(t*2.1)*(1-ease(.80,.86,q))
        blink(max(1-wake,*(pulse(a,a+.007,a+.010,a+.019,q) for a in (.20,.31,.50,.63,.77,.91))))
        bpy.context.view_layer.update()
        head=visitor.head.matrix_world
        knee=body @ Vector((.30,-.13,1.075))
        ear=head @ Vector((.030,-.165,-.055))
        reach(visitor,-1,knee.lerp(ear,listen)+Vector((0,0,.05*math.sin(math.pi*listen))),(-.35,-.8,-.7))
        shin=body @ Vector((.52,-.13,1.00))
        point_fingers(visitor,-1,shin.lerp(head @ Vector((-.030,-.140,.09)),listen))
        lap=body @ Vector((.27,.17,1.055))
        wrist=perch+(body.to_quaternion() @ Vector((-.115,.035,-.050)))
        reach(visitor,1,lap.lerp(wrist,offer),(-.35,.7,-1))
        point_fingers(visitor,1,(body @ Vector((.52,.13,1.03))).lerp(perch+Vector((0,0,-.012)),offer),-math.pi/2*offer)
        insect.location=place+Vector((0,0,.011))
        insect.rotation_euler=(.25*math.sin(q*31)*flying,-.25-.2*flying,heading+math.pi*.80+1.3*flying*math.sin(q*11))
        flap(.72+.62*math.sin(t*(43 if flying>.02 else 3.1)))
        # The crabs trade places at his feet, then raise their claws to the tune.
        scuttle=ease(.12,.46,q)
        off=ease(.90,1.04,q)
        sway=.05*math.sin(t*2.1)*(scuttle>=1)
        near=seat+ahead*(.92-.14*scuttle)-aside*(1.25-.78*scuttle+.5*off-sway)
        far=seat+ahead*(.98-.24*scuttle)+aside*(1.35-.82*scuttle+.5*off+sway)
        first(q,near.x,near.y,heading+.18*math.sin(t*2.1))
        second(q+.65,far.x,far.y,heading-.20*math.sin(t*2.1))
        push=ease(.02,.62,q)
        spot=seat+ahead*(3.75-.45*push)-aside*(.35-.15*push)
        focus=seat+ahead*.22+aside*.06
        aim(view,(spot.x,spot.y,1.32-.22*push),(focus.x,focus.y,.43+.02*push))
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
    material("travel-silk","#efce8d",rough=.55)
    material("travel-label","#126376",rough=.49)
    for side in (-1,1):
        y=.18*side
        for v in (-.019,.019):
            for j in range(24):
                z=.029+j*.017
                rod(m,"travel-silk",(.139,y+v,z),(.139,y+v,z+.009),.0016,.0016,6)
        for z in (.045,.316,.36,.414):
            rod(m,"travel-brass",(.139,y,z),(.147,y,z),.007,.005,16)
        for z in (.049,.4):
            m.box("travel-brass",(.119,.27*side-.018,z-.033),(.144,.27*side+.018,z+.033))
    for offset,r,paint in ((.126,.091,"travel-silk"),(.128,.081,"travel-label")):
        rod(m,paint,(offset,0,.25),(offset+.002,0,.25),r,r,64)
    m.solid("travel-silk",[(.132,-.055,.23),(.132,-.009,.313),(.132,-.009,.23),
                           (.132,.006,.23),(.132,.006,.296),(.132,.054,.23),
                           (.132,-.06,.222),(.132,.061,.222),(.132,.039,.201),(.132,-.043,.201)],
            [(0,1,2),(3,4,5),(6,7,8,9)])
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
    material("jetty-rope","#b99b67",rough=.92,vary=.28,grain=18)
    for y in (2.04,3.31):
        for i in range(5):
            x=-2.9-i*1.47
            for j in range(4):
                z=.519+.025*j
                model.frustum("jetty-rope",(x,y),z,z+.023,.082,.085,24)
            if i:
                span=[(x+1.47*j/32,y,.565-.266*math.sin(math.pi*j/32)) for j in range(33)]
                for start,end in pairwise(span):
                    rod(model,"jetty-rope",start,end,.017,.017)
    model.finish({})


def suit_details(actor):
    material("travel-lapel","#365587",rough=.66,vary=.16,grain=28)
    material("travel-welt","#122648",rough=.79)
    uniform=Model()
    for side in (-1,1):
        uniform.solid("travel-lapel",[(.092,.09*side,1.462),(.128,.135*side,1.39),
                                      (.131,.094*side,1.377),(.133,.126*side,1.363),
                                      (.138,.019*side,1.187),(.138,.055*side,1.346)],
                      [(0,1,2,5),(2,3,4,5)])
        rod(uniform,"travel-welt",(.09,.062*side,1.038),(.065,.113*side,1.045),.008,.008)
    for height in (1.016,1.089,1.162):
        rod(uniform,"travel-brass",(.084,0,height),(.11,0,height),.012,.01,24)
    group("Tailored jacket",uniform).parent=actor.root


def stranded(scene):
    tide=beach(scene,evening=True)
    old_jetty(scene)
    guest_actor=guest((0,.21,0),heading=-.22,outfit="business",shirt="#243862",trousers="#caba96",
                      skin="#bd895f",hair="#4c4339")
    combed_hair(guest_actor.head,"#38302b","#776453")
    case=luggage()
    suit_details(guest_actor)
    case.location=(.085,.67,.019)
    case.rotation_euler.z=-.46
    key=hotel_key(guest_actor.right_hand)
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
        review=ease(.105,.313,q)*(1-ease(.48,.69,q))
        palm=ease(.45,.665,q)*(1-ease(.794,.97,q))
        slump=ease(.65,.765,q)*(1-ease(.825,1,q))
        sigh=ease(.835,.91,q)*(1-ease(.91,.99,q))
        guest_actor.pose(head=(-.19-.27*review+.33*palm,-.05-.47*review+.14*palm-.24*slump),
                         right=(.10+.77*review+.26*palm,.15+.19*palm,.16+1.12*review+.51*palm),
                         left=(.12+.39*palm,.12+.71*palm,.19+.61*palm),legs=(.05,-.04))
        guest_actor.head.rotation_euler.x=.13*review-.16*slump
        guest_actor.root.rotation_euler.z=-.22-.18*palm+.09*review
        guest_actor.root.rotation_euler.y=.042*slump-.026*sigh
        key.rotation_euler=(.08*math.sin(21*q)+.29*review,1.27*review+.39*palm,-.15)
        # Keep the bow between the thumb and forefinger as the key swings.
        key.location=Vector((.024,.025,-.054))-key.rotation_euler.to_matrix() @ Vector((.035,-.008,-.060))
        approach=ease(.035,.4,q)*(1-ease(.64,.983,q))
        aim(view,(3.55-1.32*approach,-1.94+.69*approach,1.71-.06*approach),
            (0,.07,1.01+.26*approach))
        tide(q)

    return pose


def setup(name: str) -> Callable[[float], None]:
    scene=bpy.context.scene
    assert scene is not None
    pose={"abpleite":bankruptcy,"aboeko":ecology,"pleite":stranded}[name](scene)
    pose(0)
    return pose
