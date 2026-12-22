"""Animated bulletin takes on the meadow, porch and television set."""

from math import atan2, cos, hypot, pi, sin, tau
from random import Random

import bpy
from cinema_bay import sky
from cinema_lagoon import box, empty, grid, material, mesh, noise_input, sphere, tube
from cinema_reef import ReefMesh
from cinema_sealife import camera, emit, point
from mathutils import Vector


def paint(name, color, *, rough=.67, metal=0, relief=0, grain=9):
    mat, _ = material(name, color, rough, metal)
    if relief:
        noise_input(mat, grain, ((.21,tuple(c*.60 for c in color)),
                                (.52,color),(.80,tuple(min(1,c*1.30) for c in color))), relief)
    return mat


def inscription(text, size, mat, position, rotation=(0,0,0), parent=None):
    data = bpy.data.curves.new(text, "FONT")
    data.body = text
    data.size = size
    data.space_character = 1.11
    obj = bpy.data.objects.new(text, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler, obj.parent = position, rotation, parent
    data.materials.append(mat)
    return obj


def woven_chair(x, y, z, angle=0, rocker=False):
    frame = paint("Oiled rattan chair frame",(.32,.142,.052),relief=.026,grain=10)
    cane = paint("Golden split cane",(.53,.324,.136),relief=.015,grain=16)
    fabric = paint("Linen cushion",(.55,.411,.242),relief=.022,grain=43)
    chair=empty("Woven veranda chair")
    chair.location,chair.rotation_euler.z=(x,y,z),angle
    for side in (-1,1):
        s=side*.28
        tube("Bentwood chair frame",[(-.42,s,.04),(-.33,s,.40),(-.39,s,.81),(-.50,s,1.02),
                                     (-.44,s,1.12),(-.36,s,.96)], [.045]*6,frame,parent=chair,sides=9)
        tube("Front support and armrest",[(.29,s,.07),(.27,s,.50),(.35,s,.76),(.13,s,.78),
                                         (-.27,s,.79),(-.42,s,.83)],[.039]*6,frame,parent=chair)
        tube("Seat side rail",[(-.34,s,.48),(.15,s,.48),(.30,s,.51)],[.035]*3,frame,parent=chair)
        if rocker:
            tube("Curved rocking foot",[(-.53+i*.087,s,.026+.18*((i-6)/6)**2) for i in range(13)],
                 [.041]*13,frame,parent=chair,sides=8)
    box("Linen seat cushion",(-.046,0,.508),(.60,.51,.090),fabric,chair)
    for i in range(19):
        y=(i-9)*.031
        tube("Vertical rattan in chair back",[(-.358,y,.56),(-.407,y,.81),(-.464,y,1.10)], [.014]*3,cane,parent=chair)
    for i in range(17):
        z=.57+.030*i
        y0,y1=-.253,.253
        path=[(-.362-.17*(z-.56)+.004*cos(k*pi),y0+(y1-y0)*k/18,z) for k in range(19)]
        tube("Crosswise rattan weave",path,[.012]*len(path),cane,parent=chair,sides=5)
    return chair


def coconut_cluster(rng, positions):
    bark=paint("Palm trunks with ring scars",(.29,.23,.14),relief=.13,grain=4)
    leaf=paint("Trade-wind coconut fronds",(.09,.26,.046),relief=.019,grain=12)
    tips=paint("Sunlit tips of palm leaves",(.22,.38,.071),relief=.016)
    geometry=ReefMesh()
    for x,y,z,h in positions:
        lean=Vector((rng.uniform(-.31,.31)*h,rng.uniform(-.21,.21)*h,0))
        start=Vector((x,y,z))
        path=[start+Vector((0,0,h*i/12))+lean*(i/12)**1.55 for i in range(13)]
        for i in range(12):
            r=.138-.0038*i
            geometry.ring_path((path[i],path[i+1]),(r,r*.99),0,11)
        crown=path[-1]
        for i in range(12):
            angle=tau*i/12+rng.uniform(-.3,.3)
            u=Vector((cos(angle),sin(angle),0))
            v=Vector((-sin(angle),cos(angle),0))
            length=rng.uniform(.91,1.58)
            def spine(q, crown=crown, length=length, u=u):
                return crown+length*(u*q+Vector((0,0,.37*sin(pi*q)-.30*q*q)))
            geometry.ring_path([spine(k/6) for k in range(7)],[.031,.028,.025,.021,.016,.010,.004],1,5)
            for k in range(12):
                q=(k+.7)/13
                origin=spine(q)
                width=length*.39*sin(pi*q)**.6
                for side in (-1,1):
                    i0=len(geometry.vertices)
                    geometry.vertices.extend([origin,origin+v*side*width*.72+u*.17,
                                              origin+v*side*width+u*.34+Vector((0,0,-.075)),
                                              origin+v*side*width*.28+u*.16])
                    geometry.faces.append((i0,i0+1,i0+2,i0+3))
                    geometry.indices.append(1 if k<9 else 2)
    geometry.object("Coconut palms at plantation edge",[bark,leaf,tips])


def pasture_floor(rng):
    green=paint("Closely grazed mixed meadow",(.115,.245,.047),relief=.14,grain=6)
    dark=paint("Brighter meadow blades",(.132,.272,.050),relief=.033)
    clay=paint("Warm ochre path",(.37,.27,.14),relief=.10,grain=7)
    def height(x,y):
        return -.012+.075*sin(x*.7+y*.3)+max(0,y-9)*(.052+.032*cos(x*.4))
    grid("Rolling meadow beneath the trade winds",75,66,
         lambda u,v:(-24+48*u,-14+46*v,height(-24+48*u,-14+46*v)),[green,clay],
         lambda u,v:1 if abs(u-.68-.044*sin(v*6))<.018 and v>.47 else 0)
    grass=ReefMesh()
    for i in range(47000):
        # Most of the turf lies between the camera and the fence.
        x,y=(rng.uniform(-3.1,3.1),rng.uniform(-3.4,3.7)) if i<37000 else (rng.uniform(-9,9),rng.uniform(-3,19))
        z=height(x,y)
        h=rng.uniform(.018,.055) if i<34000 else rng.uniform(.029,.113)
        a=rng.uniform(0,tau)
        for d in (-1,1):
            ix=len(grass.vertices)
            grass.vertices.extend(((x-.17*h,y,z-.01),(x+.17*h,y,z-.01),(x+h*.39*cos(a)*d,y+h*.39*sin(a),z+h)))
            grass.faces.append((ix,ix+1,ix+2))
            grass.indices.append(1 if i%4==0 else 0)
    grass.object("Grass blades around the two subjects",[green,dark])
    coconut_cluster(rng,[(x,y,height(x,y),rng.uniform(2.70,3.83))
                         for x,y in ((-12,9),(-7,12),(-3,15),(4,16),(8,14),(10,11),(15,16),(20,18))])
    ocean=paint("Far tropical water",(.023,.25,.36),rough=.29)
    box("Sea beyond the hillside",(0,49,.26),(136,42,.10),ocean)
    post=paint("Weathered split-rail fence",(.287,.190,.108),relief=.031)
    for x in (-7.5,-5.5,-3.5,-1.5,.5,2.5,4.5,6.5,8.5):
        z=height(x,4.3)
        tube("Weathered pasture fencepost",[(x,4.3,z),(x+.06,4.3,z+.69)],
             [.075,.060],post,sides=6)
        if x < 8:
            for h in (.18,.44):
                tube("Worn split rail",[(x,4.3,z+h),(x+1,4.33,z+h+.043),
                                       (x+2,4.32,height(x+2,4.3)+h)],[.049,.043,.044],post,sides=6)
    clover=ReefMesh()
    flower=paint("Tiny white meadow clover",(.76,.714,.526),rough=.85)
    for i in range(110):
        x,y=rng.uniform(-6,5),rng.uniform(-6,-1.4)
        z=height(x,y)
        r=rng.uniform(.025,.036)
        for j in range(4):
            th=j*pi/2
            clover.ellipsoid((x+r*cos(th),y+r*sin(th),z+.079),(r,r*.78,.014),0,rng,
                             lobes=.13,segments=6,rings=5)
    clover.object("White clover heads in front of the chair",[flower])


def abfries():
    from cinema_pensioner import (
        Cow,
        clover_bunch,
        ease,
        pensioner,
        point_fingers,
        pulse,
        reach,
    )

    rng=Random(4812)
    sky(bpy.context.scene)
    pasture_floor(rng)
    studio_light("Open sky bounce on both faces",(-.6,-4.4,2.5),(.25,.1,1.05),150,(.93,.96,1.),3.4)
    cow=Cow()
    heading=-.80
    cow.root.rotation_euler.z=heading
    cow.root.scale=(.90,)*3
    seat=Vector((1.02,.20,0))
    facing=-pi*.60
    chair=woven_chair(*seat,angle=facing)
    chair.scale=(.86,)*3
    farmer,blink=pensioner(hat=True)
    farmer.root.location=(seat.x,seat.y,-.297)
    farmer.root.rotation_euler.z=facing
    bunch=clover_bunch()
    view=camera("Pasture two-shot",46)

    def pose(q):
        t=14*q
        call=pulse(.045,.085,.13,.19,q)
        offer=ease(.17,.31,q)
        sniff=ease(.28,.385,q)
        taken=ease(.415,.45,q)
        settle=ease(.45,.56,q)
        pet=ease(.485,.60,q)
        stroke=pet*sin((t-8.2)*2.7)
        turn=pulse(.80,.88,1.2,1.3,q)
        chew=ease(.45,.49,q)
        # The jaw travels in a sideways loop while the clover disappears.
        cycle=t*7.4
        cow.root.location=(-.47+.03*pet-.075*(1-sniff)+.012*sin(t*.8),.90+.065*(1-sniff),0)
        cow.pose(neck=(.10*sin(t*.55)*(1-sniff)+.20*turn,.02-.20*call+.30*sniff-.05*settle+.012*sin(t*1.7)),
                 head=(.16-.05*sniff+.05*stroke-.68*turn,.16-.33*call+.06*sniff-.10*settle+.03*sin(cycle)*chew),
                 jaw=.20*call+.15*pulse(.375,.41,.43,.455,q)+chew*(.045+.045*sin(cycle)),
                 grind=chew*.085*cos(cycle),
                 blink=max(pulse(.24,.248,.253,.262,q),pulse(.60,.66,.74,.79,q)*.62,pulse(.93,.938,.943,.952,q)),
                 ears=(.5*pulse(.21,.225,.24,.27,q)+.9*pulse(.845,.857,.866,.89,q)+.35*pet,
                       .8*pulse(.33,.345,.36,.38,q)+.35*pet),
                 tail=(.30*sin(t*1.6)+.35*pulse(.52,.56,.60,.66,q)*sin(t*5),.42*sin(t*1.6-1.)),
                 breath=sin(t*1.9),bell=.24*sin(t*6.)*(pulse(.29,.33,.38,.47,q)+pulse(.80,.84,.89,.99,q)+.10))
        # One front foot shifts as the cow settles beside the chair.
        step=pulse(.565,.59,.59,.625,q)
        cow.legs[0].rotation_euler.y=-.23*step
        cow.legs[0].location.z=1.02+.055*step
        farmer.pose(head=(-.46+.10*sin(t*.8)*(1-offer)+.62*pulse(.86,.92,1.2,1.3,q),
                          .05-.10*call+.045*pet*sin(t*3.1)+.05*sin(t*.9)),
                    legs=(1.25,1.22),knees=(1.25,1.27))
        farmer.root.rotation_euler.x=-.045*offer
        blink(max(pulse(a,a+.007,a+.010,a+.019,q) for a in (.11,.30,.52,.71,.90)))
        bpy.context.view_layer.update()
        lips=cow.head.matrix_world @ Vector((.45,.02,-.275))
        brow=cow.head.matrix_world @ Vector((.285+.052*stroke,.045,-.010))
        lap=farmer.root.matrix_world @ Vector((.27,-.13,1.015))
        shoulder=farmer.root.matrix_world @ farmer.right_arm.location
        hold=lips+(shoulder-lips).normalized()*.135+Vector((0,-.02,-.045))
        palm=brow+(shoulder-brow).normalized()*.082+Vector((0,0,.012))
        wrist=lap.lerp(hold,offer).lerp(palm,pet)+Vector((0,0,.05*sin(pi*offer)))
        reach(farmer,-1,wrist,(-.25,-.45,-1))
        reach(farmer,1,farmer.root.matrix_world @ Vector((.265,.135,1.0+.006*sin(t*1.9))),(-.2,.5,-1))
        point_fingers(farmer,-1,lips.lerp(brow+Vector((0,0,-.02)),pet),pi*pet)
        bpy.context.view_layer.update()
        grip=farmer.right_hand.matrix_world @ Vector((.022,0,-.075))
        aim=(lips-grip).to_track_quat("Z","Y")
        upright=Vector((-.25,-.15,1)).to_track_quat("Z","Y")
        mouth=lips+Vector((0,0,-.012))
        bunch.location=grip.lerp(mouth,taken)
        bunch.rotation_mode="QUATERNION"
        bunch.rotation_quaternion=upright.slerp(aim,.75*offer*(1-taken))
        if taken:
            hang=Vector((.55,-.5,-.55)).to_track_quat("Z","Y")
            bunch.rotation_quaternion=bunch.rotation_quaternion.slerp(hang,taken)
        eaten=ease(.47,.70,q)
        bunch.scale=(max(.001,1-eaten),)*3
        bunch.hide_render=eaten>.985
        push=ease(0,.92,q)
        point(view,(-.42+.52*push,-4.75+1.20*push,1.62-.14*push),(.24+.07*push,.15,.93+.08*push))
    pose(0)
    return pose


def porch():
    plaster=paint("Faded coral limewash",(.50,.185,.112),relief=.066,grain=7)
    lime=paint("Pale old wall under adjoining veranda",(.56,.45,.313),relief=.063,grain=6)
    trim=paint("Sun-bleached timber",(.49,.304,.154),relief=.037,grain=8)
    wood=paint("Creosote-colored roof beams",(.22,.116,.061),relief=.037,grain=9)
    shutter=paint("Celadon painted wooden shutters",(.16,.27,.26),relief=.023,grain=13)
    window=paint("Blue reflected light in windowpanes",(.09,.17,.21),rough=.24,metal=.41)
    limestone=paint("Veined limestone veranda flags",(.42,.423,.329),relief=.078,grain=6)
    mortar=paint("Dark gray stone joints",(.28,.27,.21),relief=.019,grain=14)
    pot=paint("Red clay planter",(.45,.203,.117),relief=.036,grain=10)
    roof=paint("Sanded terra-cotta eave tiles",(.43,.184,.081),relief=.048,grain=9)
    box("Coral guest-house wall",(0,3.45,1.83),(12,.31,3.72),plaster)
    box("Side wall of guest house",(5.60,5.7,1.78),(.27,5.0,3.57),lime)
    box("Wood porch ceiling",(0,.80,3.24),(11.9,5.34,.13),wood)
    box("Roof fascia",(0,-1.98,3.25),(11.9,.17,.31),trim)
    box("Veranda foundation",(0,.68,-.17),(11.8,5.6,.23),mortar)
    for col in range(13):
        for row in range(7):
            x=-5.47+.91*col
            y=-2.10+.82*row
            box("Individual limestone floor flag",(x+.060*(row%2),y,-.053),(.891,.791,.105),limestone)
    for x in (-5.3,-2.59,2.49,5.18):
        box("Veranda column",(x,-1.85,1.61),(.16,.17,3.23),trim)
        box("Stone plinth beneath column",(x,-1.85,.103),(.31,.30,.205),limestone)
    box("Near veranda column",(-2.13,-.29,1.60),(.155,.165,3.20),trim)
    box("Foot of veranda column",(-2.13,-.29,.096),(.240,.24,.19),limestone)
    for x in range(-5,6):
        box("Exposed roof joist",(float(x),.79,3.17),(.115,5.20,.16),trim)
    for x in (-3.41,2.93):
        box("Deep inset window",(x,3.278,1.86),(1.33,.095,1.57),wood)
        for dx in (-.333,.333):
            for z in (1.49,2.23):
                box("Window glazing",(x+dx,3.223,z),(.59,.034,.671),window)
        for dx in (-.75,-.668,0,.668,.75):
            box("Mullion and side casing",(x+dx,3.19,1.86),(.052,.098,1.68),trim)
        for z in (1.068,1.86,2.656):
            box("Window crossbar",(x,3.187,z),(1.59,.107,.082),trim)
        box("Stone sill",(x,3.131,1.032),(1.66,.28,.081),limestone)
    for dx in (-.63,.63):
        box("Venetian shutter",(.28+dx,3.25,1.41),(1.22,.12,2.77),shutter)
        for k in range(28):
            slat=box("Painted angled louvers",(.28+dx,3.168,.125+k*.091),(1.06,.063,.077),shutter)
            slat.rotation_euler.x=-.18
        for y in (-.56,.56):
            box("Edge frame of shutter",(.28+dx+y,3.14,1.40),(.082,.092,2.77),trim)
    for j in range(33):
        box("Clay eave tile",(-5.74+j*.350,-1.97,3.47),(.31,.48,.19),roof)
    green=paint("Potted broad-leaf plant",(.078,.245,.11),relief=.016)
    for x,y in ((-1.91,2.12),(2.30,2.27),(4.89,1.67)):
        sphere("Old terracotta flowerpot",(x,y,.23),(.23,.23,.27),pot)
        for k in range(17):
            theta=k*tau/17+.23*sin(k*5)
            root=Vector((x,y,.42))
            out=Vector((cos(theta),sin(theta),0))
            across=Vector((-sin(theta),cos(theta),0))
            length,height=.40+.13*sin(k*7),.44+.21*sin(k*3)
            vertices,faces=[],[]
            for i in range(13):
                u=i/12
                spine=root+out*length*u**1.35+Vector((0,0,height*sin(1.95*u)/sin(1.57)))
                width=.012+.058*sin(pi*u)**.8*(1-.2*u)
                vertices.extend((spine-across*width+Vector((0,0,.022)),spine,spine+across*width+Vector((0,0,.022))))
                if i:
                    j=3*i
                    faces.extend(((j-3,j-2,j+1,j),(j-2,j-1,j+2,j+1)))
            mesh("Tropical porch plant",vertices,faces,[green],smooth=True)
    return wood, trim


def reading_table(x,y):
    oak=paint("Oiled tropical hardwood table",(.28,.129,.049),relief=.046,grain=13)
    bowl=paint("Hand-thrown glazed teacup",(.37,.51,.46),rough=.32,relief=.010)
    tea=paint("Cup of dark tea",(.132,.047,.014),rough=.17)
    for dx in (-.31,.31):
        for dy in (-.23,.23):
            box("Hardwood table leg",(x+dx,y+dy,.335),(.065,.062,.674),oak)
    box("Hardwood table top",(x,y,.677),(.819,.663,.076),oak)
    cup=[(.036,.724),(.046,.728),(.061,.764),(.071,.804),(.077,.838),(.073,.838),(.066,.804),(.050,.750)]
    sides=48
    vertices=[(x+.189+r*cos(tau*j/sides),y+.064+r*sin(tau*j/sides),z) for r,z in cup for j in range(sides)]
    faces: list[tuple[int, ...]]=[(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
           for i in range(len(cup)-1) for j in range(sides)]
    faces.append(tuple(range(sides)))
    mesh("Celadon cup",vertices,faces,[bowl],smooth=True)
    for name,mat,radius,z in (("Saucer",bowl,.114,.722),("Tea surface",tea,.070,.822)):
        mesh(name,[(x+.189+radius*cos(tau*j/sides),y+.064+radius*sin(tau*j/sides),z) for j in range(sides)],
             [tuple(range(sides))],[mat])
    ring=[(x+.189+.033*cos(j*tau/18),y+.143,.783+.033*sin(j*tau/18)) for j in range(19)]
    tube("Tea-cup handle",ring,[.011]*19,bowl,sides=6)


def open_book():
    paper=paint("Gilt-edge cream book paper",(.80,.73,.53),rough=.84,relief=.016,grain=41)
    ink=paint("Letterpress ink",(.112,.103,.067),rough=.77)
    cover=paint("Chestnut bookcloth",(.19,.104,.051),relief=.028,grain=44)
    book=empty("Open hardback book")
    for half in (-1,1):
        p=empty("Left or right book cover")
        p.parent=book
        p.rotation_euler.x=half*.105
        box("Cloth-bound cover",(0,half*.132,0),(.371,.255,.025),cover,p)
        box("Block of bound paper",(0,half*.129,.033),(.347,.258,.052),paper,p)
        for r in range(13):
            length=.175-.028*(r%6==5)
            box("Printed lines of type",(-.14+r*.020,half*.137,.061),(.004,length,.003),ink,p)
    tube("Rounded leather spine",[(-.19,0,.02),(.19,0,.02)],[.028,.028],cover,parent=book)
    return book


def binoculars():
    matte=paint("Rubber-coated binocular barrels",(.029,.061,.055),rough=.37,relief=.021)
    glass=paint("Blue antireflection glass",(.027,.096,.15),rough=.16,metal=.41)
    bino=empty("Field glasses")
    for y in (-.092,.092):
        tube("Binocular barrel",[(-.12,y,0),(.025,y,0),(.15,y,0)],[.066,.074,.088],matte,parent=bino,sides=16)
        sphere("Lens surface",(.156,y,0),(.022,.070,.070),glass,bino)
    box("Hinge between binocular barrels",(0,0,0),(.18,.082,.087),matte,bino)
    return bino


def binocular_mask(view):
    mat=bpy.data.materials.new("Overlapping binocular field stops")
    mat.use_nodes=True
    nodes,wire=mat.node_tree.nodes,mat.node_tree.links.new
    nodes.clear()
    uv=nodes.new("ShaderNodeTexCoord").outputs["UV"]
    shift=nodes.new("ShaderNodeValue")
    mask=[]
    for side in (-1,1):
        center=nodes.new("ShaderNodeCombineXYZ")
        center.inputs["X"].default_value=.50+side*.148
        center.inputs["Y"].default_value=.50
        offset=nodes.new("ShaderNodeVectorMath")
        offset.operation="SUBTRACT"
        wire(uv,offset.inputs[0])
        wire(center.outputs[0],offset.inputs[1])
        aspect=nodes.new("ShaderNodeVectorMath")
        aspect.operation="MULTIPLY"
        aspect.inputs[1].default_value=(4/3,1,1)
        wire(offset.outputs[0],aspect.inputs[0])
        dist=nodes.new("ShaderNodeVectorMath")
        dist.operation="LENGTH"
        wire(aspect.outputs[0],dist.inputs[0])
        edge=nodes.new("ShaderNodeMath")
        edge.operation="GREATER_THAN"
        wire(dist.outputs["Value"],edge.inputs[0])
        wire(shift.outputs[0],edge.inputs[1])
        mask.append(edge.outputs[0])
    overlap=nodes.new("ShaderNodeMath")
    overlap.operation="MULTIPLY"
    wire(mask[0],overlap.inputs[0])
    wire(mask[1],overlap.inputs[1])
    transparent=nodes.new("ShaderNodeBsdfTransparent")
    black=nodes.new("ShaderNodeEmission")
    black.inputs["Color"].default_value=(.001,.0015,.0017,1)
    mix=nodes.new("ShaderNodeMixShader")
    wire(overlap.outputs[0],mix.inputs[0])
    wire(transparent.outputs[0],mix.inputs[1])
    wire(black.outputs[0],mix.inputs[2])
    target=nodes.new("ShaderNodeOutputMaterial")
    wire(mix.outputs[0],target.inputs["Surface"])
    d=.23
    w=d*view.data.sensor_width/view.data.lens*.506
    h=.75*w
    overlay=mesh("Binocular iris near camera",[(-w,-h,-d),(w,-h,-d),(w,h,-d),(-w,h,-d)],[(0,1,2,3)],[mat])
    overlay.visible_shadow=False
    overlay.visible_diffuse=False
    overlay.visible_glossy=False
    coords=overlay.data.uv_layers.new()
    for i,point_uv in enumerate(((0,0),(1,0),(1,1),(0,1))):
        coords.data[i].uv=point_uv
    overlay.parent=view
    return overlay,shift


def abrente():
    from cinema_passengers import combed_hair
    from cinema_pensioner import (
        ease,
        flat_cap,
        pensioner,
        point_fingers,
        pulse,
        reach,
        rock,
        sagging,
    )

    sky(bpy.context.scene)
    porch()
    studio_light("Diffused sunlight under the porch eaves",(-2.1,-2.6,2.68),(0,1.57,1.2),400,(1.,.78,.58),4.4)
    studio_light("Warm bounce off limestone tiles",(1.6,.12,1.66),(0,1.6,1.1),76,(.95,.76,.61),2.4)
    base,heading=(.08,1.55,0),-pi*.5
    rocker=empty("Rocking motion")
    chair=woven_chair(0,0,0,rocker=True)
    chair.scale=(.86,)*3
    chair.parent=rocker
    sitter,blink=pensioner(shirt="#d5cbb0",waist=(.10,.155,.20),trousers="#54402f")
    combed_hair(sitter.head,"#8d877b","#d6d1c5")
    flat_cap(sitter.head)
    sitter.root.parent=rocker
    sitter.root.location=(0,0,-.297)
    reading_table(-.94,1.36)
    book=open_book()
    book.parent=rocker
    page=mesh("Turning page",[(-.17+.34*u,.255*v,0) for u in (0,1) for v in [i/10 for i in range(11)]],
              [(i,i+1,i+12,i+11) for i in range(10)],[bpy.data.materials["Gilt-edge cream book paper"]],smooth=True)
    page.parent=book
    glasses=binoculars()
    glasses.scale=(.60,)*3
    strap=paint("Braided neck strap",(.070,.042,.026),rough=.58)
    cords=[studio_stroke("Binocular strap",[(0,0,0)]*15,strap,.0055) for _ in (-1,1)]
    view=camera("Slow approach to porch reader",38)
    overlay,aperture=binocular_mask(view)

    def pose(q):
        t=18*q
        lift=ease(.655,.765,q)
        lower=ease(.545,.635,q)
        flip=ease(.285,.350,q)
        lookup=pulse(.43,.49,1.2,1.3,q)
        scan=ease(.80,.86,q)*sin((t-14.6)*1.25)
        rock(rocker,base,heading,(.062-.034*lift)*sin(t*2.05)-.045)
        read=(1-lookup)*(.10*sin(t*2.3)-.06*sin(t*.7))
        sitter.pose(head=(read-.16*lookup*(1-lift)+.23*scan,.30*(lookup-1)+.035*sin(t*1.4)*lookup),
                    legs=(1.25,1.22),knees=(1.20,1.24))
        blink(max(pulse(a,a+.0055,a+.0075,a+.015,q) for a in (.06,.17,.27,.40,.505,.60)))
        reading,resting=Vector((.335,0,.885)),Vector((.235,0,.695))
        book.location=reading.lerp(resting,lower)
        book.rotation_euler=(0,-.62+.55*lower,0)
        # The free edge trails the hand and falls onto the left leaf.
        page.data.vertices.foreach_set("co",[c for u in (0,1) for i in range(11) for c in (
            -.17+.34*u,
            -.255*(i/10)*cos(pi*flip-.55*sin(pi*flip)*(i/10)),
            .062+.004*flip+.255*(i/10)*abs(sin(pi*flip-.55*sin(pi*flip)*(i/10)))+.012*sin(pi*i/10))])
        page.data.update()
        bpy.context.view_layer.update()
        frame,head=rocker.matrix_world,sitter.head.matrix_world
        eyes=head @ Vector((.214,0,.045))
        chest=sitter.root.matrix_world @ Vector((.185,0,1.13))
        glasses.location=chest.lerp(eyes,lift)
        turned=head.to_quaternion()
        hanging=(frame.to_quaternion() @ Vector((.12,0,1)).to_track_quat("X","Z"))
        glasses.rotation_mode="QUATERNION"
        glasses.rotation_quaternion=hanging.slerp(turned,ease(.67,.75,q))
        bpy.context.view_layer.update()
        for cord,side in zip(cords,(-1,1),strict=True):
            nape=sitter.root.matrix_world @ Vector((-.030,side*.072,1.492))
            front=sitter.root.matrix_world @ Vector((.108,side*.082,1.375))
            lug=glasses.matrix_world @ Vector((-.06,side*.165,.02))
            path=[nape.lerp(front,i/5) for i in range(5)]+sagging(front,lug,.075*lift,9)
            for vertex,place in zip(cord.splines[0].points,path,strict=True):
                vertex.co=(*place,1)
        for side in (-1,1):
            edge=book.matrix_world @ Vector((-.075,side*.292,-.015))
            if side<0:
                corner=book.matrix_world @ Vector((.02,-.255*cos(pi*flip),.075+.235*sin(pi*flip)))
                edge=edge.lerp(corner+Vector((0,.045,-.045)),pulse(.245,.285,.345,.385,q))
            knee=frame @ Vector((.285,side*.150,.715))
            grip=glasses.matrix_world @ Vector((-.045,side*.205,-.115))
            wrist=edge.lerp(knee,ease(.585,.645,q)).lerp(grip,ease(.645,.690,q))
            reach(sitter,side,wrist,(-.25,side*.55,-1))
            rest=frame @ Vector((.42,side*.135,.70))
            hold=glasses.matrix_world @ Vector((.03,side*.125,.03))
            inner=book.matrix_world @ Vector((.03,side*.20,-.035))
            point_fingers(sitter,side,inner.lerp(rest,ease(.585,.645,q)).lerp(hold,ease(.645,.690,q)))
        push=ease(.02,.70,q)
        point(view,(-1.92+1.12*push,-3.15+2.42*push,1.58-.10*push),(.02+.05*push,1.50,.98+.155*push))
        closing=ease(.925,.992,q)
        overlay.hide_render=q<.925
        aperture.outputs[0].default_value=.80-.50*closing
    pose(0)
    return pose


def studio_light(name, location, target, energy, color, size):
    data=bpy.data.lights.new(name,"AREA")
    data.energy,data.color,data.size=energy,color,size
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    point(obj,location,target)


def studio_stroke(name, points, mat, thickness):
    data=bpy.data.curves.new(name,"CURVE")
    data.dimensions="3D"
    data.bevel_depth,data.bevel_resolution=thickness,3
    poly=data.splines.new("POLY")
    poly.points.add(len(points)-1)
    for vertex,pos in zip(poly.points,points,strict=True):
        vertex.co=(*pos,1)
    data.materials.append(mat)
    shape=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(shape)
    return data


def abhurry():
    from cinema_guest import finish, guest
    from film_timing import duration, frame_rate
    from landmark_render import MATERIALS

    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("Blue-violet studio ambient")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.14,.22,.37,1)
    bg.inputs["Strength"].default_value=.43
    studio_light("Warm television key",(-2.4,-4.8,4.7),(0,1,1.3),440,(1,.81,.70),5.1)
    studio_light("Cool fill",(3,-3.1,3.7),(0,1,1.45),280,(.58,.72,1),4.1)
    studio_light("Studio rimlight",(2.4,2.8,3.98),(1.2,0,1.44),320,(.73,.79,1),1.84)
    violet=paint("Violet recessed studio panels",(.122,.063,.213),rough=.63,relief=.020,grain=27)
    dark=paint("Deep plum metal studio framing",(.052,.035,.093),metal=.38,rough=.38)
    gold,shader=material("Fine warm metallic television trim",(.72,.42,.13),.32,.53)
    emit(shader,(.35,.131,.024),.14)
    plaque,shader=material("Graph display enamel",(.80,.83,.75),.51)
    emit(shader,(.58,.63,.59),.19)
    axis,shader=material("Graph axis ink",(.031,.044,.084),.64)
    emit(shader,(.02,.031,.057),.17)
    division=paint("Graph division lines",(.61,.66,.62),rough=.68)
    aqua,shader=material("Luminous chart ink",(.004,.16,.17),.50)
    emit(shader,(.01,.20,.17),.12)
    lettering,shader=material("Warm broadcast lettering",(.93,.71,.37),.42)
    emit(shader,(.88,.53,.198),.55)
    red,shader=material("Red camera tally lamp",(.82,.076,.060),.42)
    emit(shader,(.82,.058,.029),.24)
    box("Full studio back wall",(0,2.66,2.21),(9,.25,4.47),dark)
    for i in range(25):
        x=-4.77+.40*i
        box("Textured scenic panel",(x,2.49,1.93),(.36,.089,3.62),violet)
        if i%4==0:
            box("Vertical backlit brass trim",(x,2.42,1.56),(.025,.024,2.96),gold)
    box("Top band with station identification",(0,2.35,2.81),(8.2,.13,.45),dark)
    box("Warm band beneath studio header",(0,2.27,2.575),(8.2,.048,.022),gold)
    rotation=(pi/2,0,0)
    inscription("ISLAND BULLETIN",.246,lettering,(-2.28,2.268,2.69),rotation)
    box("Breaking news tally",(1.92,2.24,2.813),(.105,.065,.102),red)
    inscription("LIVE",.122,lettering,(2.02,2.265,2.754),rotation)
    box("Easel frame for the score graph",(-1.215,1.55,1.65),(2.22,.195,1.735),dark)
    box("Ivory plotting display",(-1.215,1.438,1.65),(2.123,.045,1.62),plaque)
    box("Metal foot below chart",(-1.213,1.41,.810),(2.21,.055,.038),gold)
    inscription("RESORT SCORE",.151,axis,(-2.031,1.409,2.27),rotation)
    banner = empty("High score announcement")
    banner.location = (-1.303,1.32,1.797)
    banner.rotation_euler.y = -.115
    box("Scoreboard trim",(0,0,0),(1.086,.022,.286),gold,banner)
    lacquer = paint("Carmine enamel",(.48,.013,.024),rough=.36)
    box("Scoreboard lacquer",(0,-.014,0),(1.052,.014,.25),lacquer,banner)
    inscription("HIGH SCORE",.149,plaque,(-.483,-.025,-.052),rotation,banner)
    for i in range(5):
        zz=1.01+i*.244
        box("Graph horizontal guide",(-1.12,1.407,zz),(1.652,.006,.012),division)
        inscription(str(i*25),.092,axis,(-2.239,1.400,zz-.028),rotation)
    for i in range(6):
        xx=-1.94+i*.324
        inscription(str(i+1),.091,axis,(xx-.028,1.399,.897),rotation)
        box("Graph vertical guide",(xx,1.408,1.498),(.012,.007,.981),division)
    box("Graph horizontal axis",(-1.113,1.395,1.008),(1.66,.020,.024),axis)
    box("Graph vertical axis",(-1.95,1.395,1.498),(.025,.020,1.025),axis)
    inscription("WK",.071,axis,(-2.16,1.402,.899),rotation)
    points=[]
    for i in range(57):
        u=i/56
        demand=.029+.43*u+.58*u**5 + (.04*sin(u*39)+.029*sin(u*79))*sin(pi*u)
        points.append((-1.922+1.60*u,1.390,1.037+.91*demand))
    trace=studio_stroke("Animated score line",points,aqua,.023)
    trace.bevel_factor_mapping_end = "RESOLUTION"
    marker = sphere("Current score",(0,0,0),(.061,.023,.061),red)
    glint = sphere("Marker centre",(0,0,0),(.022,.012,.022),plaque)
    for z in (.875,2.427):
        box("Gilded inner display trim",(-1.215,1.404,z),(2.08,.013,.018),gold)
    for i in range(3):
        box("Ribbed fascia",(1.16,-.306,.923+.024*i),(2.18,.014,.009),violet)
    sphere("Microphone base",(1.36,.009,1.104),(.125,.09,.035),dark)
    tube("Gooseneck",[(1.36,.009,1.11),(1.36,.01,1.31),(1.24,.03,1.41)],
         [.014,.013,.013],gold,12)
    sphere("Microphone grille",(1.22,.03,1.426),(.075,.049,.055),dark)
    box("Broadcast desk",(1.16,-.01,.51),(2.20,.57,1.029),dark)
    box("Thin brass line on desk front",(1.16,-.305,.825),(2.20,.018,.030),gold)
    box("Dark polished desk top",(1.16,-.012,1.036),(2.32,.62,.068),violet)
    box("Presenter notes",(.76,-.001,1.075),(.38,.24,.015),plaque)
    box("Broadcast floor",(0,0,-.115),(25,22,.22),dark)
    presenter=guest((.81,.601,.015),heading=-pi/2-.41,scale=1.30,outfit="business",
                    skin="#cf9368",shirt="#314965",trousers="#263948",hair="#352720")
    hair = MATERIALS[finish("hair","#352720",.68)]
    for i in range(-4,5):
        lock = sphere("Swept crown",(-.009,i*.019,.143-.0028*i*i),
                      (.098-.0017*i*i,.036,.048),hair,presenter.head)
        lock.rotation_euler.z = -.30
    lip=paint("Presenter lip colour",(.30,.084,.052),rough=.59)
    mouth=paint("Presenter speaking mouth",(.072,.019,.016),rough=.70)
    lips=sphere("Lower lip as presenter speaks",(.113,0,-.053),(.018,.034,.010),lip,presenter.head)
    speech=sphere("Mouth opening while presenter speaks",(.118,0,-.047),(.011,.030,.007),mouth,presenter.head)
    view=camera("News camera",50)

    def smooth(x):
        x = min(1., max(0., x))
        return x*x*(3-2*x)

    def pose(q):
        t = q * (duration("abhurry") - 1 / frame_rate("abhurry", "FILMHI"))
        # Use the same polyline segment for the lit tip, the trace and the gesture.
        progress = .025 + .975*min(1., q/.94)
        trace.bevel_factor_end = progress
        index = min(55, int(56*progress))
        tip = Vector(points[index]).lerp(Vector(points[index+1]), 56*progress-index)
        marker.location = tip + Vector((0,-.035,0))
        glint.location = tip + Vector((0,-.06,0))

        reveal = smooth((q-.79)/.058)
        scale = max(.0001, reveal+.12*sin(pi*reveal)*reveal)
        banner.scale = (scale,scale,scale)

        phrase = sum(smooth((t-start)/.10)*smooth((end-t)/.14)
                     for start,end in ((1.2,2.65),(4.58,6.58)))
        syllable = phrase * (.55 + .32*sin(26*t) + .13*sin(42*t))
        speech.scale.z = .004+.015*syllable
        lips.location.z = -.051-.014*syllable

        turn = smooth((q-.27)/.18)*(1-smooth((q-.94)/.06))
        shoulder = presenter.root.location + presenter.root.rotation_euler.to_matrix() @ (
            presenter.right_arm.location * 1.30)
        dx,dy,dz = tip - shoulder
        spread = atan2(hypot(dx,dy), -dz)
        presenter.pose(head=(.25-1.10*turn+.035*sin(1.4*t),-.04+.04*cos(2*t)+turn*(spread-pi/2)*.61),
                       left=(.23,.12,.64+.18*phrase),
                       right=(.26*(1-turn),.11+(spread-.11)*turn,.51*(1-turn)))
        presenter.right_arm.rotation_euler.z = (.41-atan2(dy,-dx))*turn
        push = smooth(q)
        point(view,(-.19+.25*push,-5.64+.40*push,1.94),(-.17-.04*push,1.2,1.75))
    pose(0)
    return pose


def setup(name: str):
    """Build one bulletin take and return its normalized-time posing function."""
    return {"abfries":abfries,"abrente":abrente,"abhurry":abhurry}[name]()
