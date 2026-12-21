"""Build the roadster, hotel arrival, and soap gag for the resort films."""

from math import cos, pi, sin, tau
from random import Random

import bpy
from cinema_bay import Batch, empty, lines, material, mesh, noise, ramp, sky
from cinema_headlands import masonry, palm_batch, roofs
from mathutils import Vector


def parent_at(obj, parent, location=None):
    obj.parent = parent
    if location is not None:
        obj.location = location
    return obj


def ink(name, body, size, material, obj, xyz, rotation):
    data = bpy.data.curves.new(name, "FONT")
    data.body = body
    data.size = size
    data.align_x = "CENTER"
    data.align_y = "CENTER"
    data.extrude = .0012
    data.materials.append(material)
    text = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(text)
    text.parent = obj
    text.location = xyz
    text.rotation_euler = rotation
    return text


def tube(batch, start, stop, a, b, index, sides=9):
    start, stop = Vector(start), Vector(stop)
    frame = (stop-start).to_track_quat("Z", "Y").to_matrix()
    points = [c + frame @ Vector((radius*cos(j*tau/sides), radius*sin(j*tau/sides), 0))
              for c,radius in ((start,a),(stop,b)) for j in range(sides)]
    faces = [tuple(range(sides-1,-1,-1)), tuple(range(sides,2*sides))]
    faces.extend((i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides))
    batch.add(points, faces, index)


def asphalt():
    mat, t, _ = material("Sun-warmed gray asphalt", (.095,.102,.122), .72)
    pos = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    fleck = noise(t,pos,7.2,3)
    grain = noise(t,pos,35.0,2)
    base = ramp(t.nodes,[(.22,(.040,.045,.056)),(.52,(.082,.093,.106)),(.78,(.139,.144,.160))])
    t.links.new(fleck.outputs[0],base.inputs["Fac"])
    surf=t.nodes.get("Principled BSDF")
    t.links.new(base.outputs[0],surf.inputs["Base Color"])
    bump=t.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.38
    bump.inputs["Distance"].default_value=.036
    t.links.new(grain.outputs[0],bump.inputs["Height"])
    t.links.new(bump.outputs["Normal"],surf.inputs["Normal"])
    return mat


def wall_brick():
    mat,t,surf=material("Weathered fired brick",(.345,.111,.070),.8)
    coord=t.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    xyz=t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(coord,xyz.inputs[0])
    combine=t.nodes.new("ShaderNodeCombineXYZ")
    t.links.new(xyz.outputs["X"],combine.inputs["X"])
    t.links.new(xyz.outputs["Z"],combine.inputs["Y"])
    t.links.new(xyz.outputs["Y"],combine.inputs["Z"])
    node=t.nodes.new("ShaderNodeTexBrick")
    node.inputs["Scale"].default_value=2.85
    node.inputs["Brick Width"].default_value=.74
    node.inputs["Row Height"].default_value=.24
    node.inputs["Mortar Size"].default_value=.021
    node.inputs["Mortar Smooth"].default_value=.018
    node.inputs["Color1"].default_value=(.368,.125,.083,1)
    node.inputs["Color2"].default_value=(.20,.052,.036,1)
    node.inputs["Mortar"].default_value=(.233,.188,.143,1)
    t.links.new(combine.outputs[0],node.inputs["Vector"])
    t.links.new(node.outputs["Color"],surf.inputs["Base Color"])
    bump=t.nodes.new("ShaderNodeBump")
    bump.invert=True
    bump.inputs["Distance"].default_value=.027
    t.links.new(node.outputs["Fac"],bump.inputs["Height"])
    t.links.new(bump.outputs["Normal"],surf.inputs["Normal"])
    return mat


def window(batch,x,y,z,w,h,shutter=False):
    batch.box(x,y,z,w+.21,.095,h+.19,4)
    batch.box(x,y-.050,z+.087,w,.026,h,5)
    batch.box(x,y-.070,z+.087,.058,.048,h,4)
    batch.box(x,y-.069,z+h*.48,w,.044,.060,4)
    batch.box(x,y-.123,z-.041,w+.34,.19,.113,4)
    if shutter:
        for sign in (-1,1):
            xx=x+sign*(w*.5+.24)
            batch.box(xx,y-.047,z+.04,.33,.122,h+.093,6)
            for k in range(7):
                batch.box(xx,y-.112,z+.14+k*h/7,.274,.021,.023,4)


def house(label, mats, x, y, width, height, depth, facing, brick, rng, stoop=False):
    batch=Batch(mats)
    facade=0 if brick else rng.choice((1,2,3))
    batch.box(0,0,.18,width,depth,height-.18,facade)
    batch.box(0,0,.14,width+.13,depth+.16,.52,4)
    batch.box(0,0,height-.115,width+.22,depth+.22,.17,4)
    if brick or rng.random()>.42:
        roofs(batch,0,0,height,width+.49,depth+.63,rng.uniform(1.23,2.06),8)
        for j in range(30):
            rj=(j-14.5)*width/30
            for side in (-1,1):
                batch.box(rj,side*(depth/2+.28),height-.07,.041,.19,.26,8)
    else:
        batch.box(0,0,height-.022,width+.31,depth+.37,.32,4)
        batch.box(0,0,height+.26,width+.11,depth+.17,.20,facade)
    front=-depth/2
    door_z=1.0 if stoop else .36
    batch.box(0,front-.012,door_z,1.28,.073,2.18,4)
    batch.box(0,front-.058,door_z+.083,1.09,.043,2.06,7)
    for j in (-1,1):
        batch.box(j*.255,front-.092,door_z+.35,.389,.027,1.46,6)
    batch.ball(.353,front-.145,door_z+1.06,.055,.046,.051,9)
    if stoop:
        for j in range(4):
            batch.box(0,front-.27-j*.23,.03,1.72+j*.19,1.0+j*.56,.98-j*.236,4)
    else:
        batch.box(0,front-.21,.024,1.51,.57,.37,4)
    for row in range(2 if height>4.7 else 1):
        for column in (-1,0,1):
            if not (column or row):
                continue
            window(batch,column*width*.30,front-.049,1.02+row*2.45,.90,1.18,not brick)
    if not brick:
        batch.box(0,front-.24,2.80,2.66,.77,.12,4)
        for j in range(12):
            batch.box((j-5.5)*.211,front-.631,2.9,.026,.032,.63,7)
        batch.box(0,front-.631,3.51,2.48,.052,.048,7)
    place=batch.finish(label)
    place.rotation_euler.z=facing
    place.location=(x,y,0)
    return place


def avenue_palm(batch, x, y, z, height, rng):
    """A bowed trunk and narrow pinnate leaflets cast broken road shadows."""
    lean = Vector((rng.uniform(-.14,.14)*height,rng.uniform(-.14,.14)*height,0))
    foot = Vector((x,y,z))
    crown = foot + lean + Vector((0,0,height))
    rings=[]
    for k in range(13):
        q=k/12
        pivot=foot+lean*q*q+Vector((0,0,height*q))
        radius=height*(.032-.015*q+.009*max(0,1-4*q))
        rings.extend(pivot+Vector((radius*cos(j*tau/9),radius*sin(j*tau/9),0)) for j in range(9))
    batch.add(rings,[(a,b,b+9,a+9) for k in range(12) for j in range(9)
                     for a,b in [(k*9+j,k*9+(j+1)%9)]],0)
    phase=rng.uniform(0,tau)
    for j in range(12):
        az=phase+j*tau/12
        outward=Vector((cos(az),sin(az),0))
        tangent=Vector((-sin(az),cos(az),0))
        lift=rng.uniform(.59,1.2)
        reach=height*rng.uniform(.31,.52)

        def midrib(q, *, outward=outward, lift=lift, reach=reach):
            return crown+reach*(q*outward+Vector((0,0,lift*q-.99*q*q)))

        for k in range(1,12):
            q=k/12
            start,between=midrib(q-.07),midrib(q)
            tip=midrib(min(1,q+.13))
            broad=reach*.28*sin(pi*q)**.65
            batch.add((start-tangent*.025,start+tangent*.025,between+tangent*.014,between-tangent*.014),
                      ((0,1,2,3),),1)
            for sign in (-1,1):
                end=tip+tangent*sign*broad+Vector((0,0,-broad*.55))
                crease=(between+end)*.5+Vector((0,0,.035))
                batch.add((start,between,crease,end),((0,1,2),(1,3,2)),1+(j%4==2))


def street(scene, rng, mode):
    brick=mode=="abbbonly"
    sand=mode=="oel"
    sky(scene)
    sun=bpy.data.objects["Late afternoon sun"]
    sun.data.energy=3.45 if not brick else 2.7
    sun.rotation_euler=Vector((.58 if brick else -.55,.31,-.75)).to_track_quat("-Z","Y").to_euler()
    street_mats=(asphalt(),masonry("Salt-colored pavement",(.53,.441,.304) if not brick else (.326,.314,.275),5),
                 masonry("Dune sand",(.70,.55,.33),2.1),material("Cream road paint",(.80,.745,.56),.62)[0],
                 masonry("Pale concrete curbs",(.55,.51,.42),3.9),
                 material("Mown lane verge",(.12,.24,.067))[0],
                 masonry("Drain grates",(.175,.151,.117),4.8))
    surf=Batch(street_mats)
    half=2.7 if brick else 3.7
    surf.box(0,33,-.34,2*half,245,.34,0)
    surf.box(0,16,-.65,449,500,.29,2 if sand else 5)
    for sign in (-1,1):
        if not sand:
            surf.box(sign*(half+1.58),31,-.331,3.15,246,.47,1)
            for j in range(-72,144):
                y=j*1.1
                surf.box(sign*(half+.11),y,-.018,.23,1.075,.174,4)
                if j%3==0 and brick:
                    surf.box(sign*(half+.77),y,.139,1.05,.011,.007,6)
        if not brick:
            for j in range(-20,48):
                surf.box(sign*(half-.105),j*3.6,.001,.045,3.59,.004,3)
    for j in range(-22,45):
        if not brick:
            surf.box(0,j*3.6,.001,.104,1.57,.004,3)
    surf.finish("Continuous street, kerbs and painted lanes")
    buildings=(wall_brick(),material("Soft yellow stucco",(.64,.542,.27),.72)[0],
               material("Cream tropical stucco",(.77,.72,.56),.75)[0],
               material("Green washed plaster",(.38,.54,.39),.81)[0],
               masonry("Ivory stone surrounds",(.70,.65,.49),4.7),
               material("Deep blue window glass",(.067,.126,.158),.23,.26)[0],
               material("Painted oak shutters",(.257,.153,.075),.68)[0],
               material("Dark door frame iron",(.17,.102,.067),.42,.14)[0],
               masonry("Terra cotta roofs",(.345,.125,.071),4.3),
               material("Brass door furniture",(.65,.42,.14),.27,.60)[0])
    if not sand:
        for k in range(-3,13):
            for s in (-1,1):
                w=rng.uniform(6.40,7.03)
                d=rng.uniform(5.45,6.5)
                z=rng.uniform(4.4,5.7)
                y=k*7.55+(.88 if s==-1 else 0)
                x=s*((5.22 if brick else 7.22)+d*.5)
                house("Period boardinghouse" if brick else "Coastal villa",buildings,x,y,w,z,d,-s*pi/2,brick,rng,stoop=(brick and s==1))
    greenery=palm_batch()
    trunk,palm,leaf=greenery.mats
    if not brick:
        for i in range(-7,23):
            for side in (-1,1):
                x=side*((5.5 if sand else 5.0)+rng.uniform(-.45,.49))
                y=i*(5.4 if sand else 7.55)+rng.uniform(-.84,.69)
                avenue_palm(greenery,x,y,.12,rng.uniform(4.4,7.3),rng)
        greenery.finish("Windward coconut palms",True)
    roadside=Batch((trunk,palm,leaf,buildings[4],buildings[7],buildings[9]))
    for i in range(-12,41):
        for sign in (-1,1):
            y=i*3.09+rng.uniform(-.44,.45)
            x=sign*((half+2.6 if sand else half+2.9)+rng.uniform(.0,.51))
            if not brick:
                for j in range(7):
                    a=j*tau/7
                    spread=.31+.046*sin(i*1.7+j*2.2)
                    size=.29+.081*cos(i*2+j*1.1)
                    roadside.ball(x+spread*cos(a),y+spread*sin(a),.20+.09*cos(a),size,
                                  size*.89,size*.81,1+j%2,10)
            elif i%4==0:
                xx=sign*(half+.75)
                tube(roadside,(xx,y,.12),(xx,y,3.87),.099,.069,4)
                roadside.ball(xx,y,4.0,.21,.21,.22,3)
    roadside.finish("Verge plants and period streetlamps",True)
    if brick:
        # Cross-street facades close the vista behind the boardinghouses.
        for x in (-4.9,2.45,9.25):
            house("End-of-block townhouse",buildings,x,60,7.24,5.7,5.5,0,True,rng)
    else:
        hills=Batch((masonry("Far hills",(.136,.31,.21),.31),))
        for i in range(24):
            h=rng.uniform(.6,3.6)*4
            hills.ball((i-12)*10.2,140+rng.uniform(0,46),-.21,17+rng.uniform(0,4),18,h,0,11)
        hills.finish("Coastal hills",True)


def roadster(label, color, trim_color, driver=True):
    root=empty(label)
    paint=material("Polished "+label,color,.23,.24)[0]
    chrome=material("Buffed chrome",(.46,.51,.53),.21,.82)[0]
    latex=material("Rubber tires",(.028,.032,.032),.72)[0]
    hide=masonry("Pleated leather",trim_color,5.2)
    light=material("Headlight phosphor glass",(.91,.82,.49),.18,.26)[0]
    dark=material("Radiator mesh",(.047,.062,.063),.45,.35)[0]
    ruby=material("Ruby tail lamps",(.54,.045,.026),.26,.25)[0]
    plate=material("Ivory enamel plate",(.84,.77,.57),.41)[0]
    parts=Batch((paint,chrome,latex,hide,light,dark,ruby,plate))
    sections=(
        (-2.28,.50,.48,.73),(-2.14,.676,.425,.85),(-1.83,.75,.398,.91),(-1.45,.80,.423,.95),
        (-.80,.825,.42,.91),(-.18,.803,.413,.90),(.42,.761,.416,.933),(.90,.666,.400,.93),
        (1.38,.573,.413,.915),(1.80,.51,.45,.877),(2.10,.444,.476,.831),(2.22,.38,.48,.773))
    perimeter=((-1,.50),(-.96,.22),(-.81,.055),(-.49,0),(.49,0),(.81,.055),(.96,.22),(1,.50),
               (.97,.82),(.79,.96),(.39,.995),(0,1),(-.39,.995),(-.79,.96),(-.97,.82))
    verts=[(x,w*y,z0+(z1-z0)*z) for x,w,z0,z1 in sections for y,z in perimeter]
    count=len(perimeter)
    hull = []
    for k in range(len(sections)-1):
        for j in range(count):
            if 3<=k<=5 and 9<=j<=12:
                continue
            a=k*count+j
            b=k*count+(j+1)%count
            hull.append((a,b,b+count,a+count))
    hull.append(tuple(reversed(range(count))))
    parts.add(verts,hull,0)
    parts.add(verts[-count:],(tuple(range(count)),),5)
    for side in (-1,1):
        for axle in (-1.48,1.43):
            fender=[]
            profile=((-.84,.60,.54),(-.69,.70,.70),(-.40,.836,.857),(-.08,.906,.91),
                     (.27,.864,.879),(.54,.767,.801),(.71,.665,.668),(.82,.54,.53))
            for dx,w,z in profile:
                yy=side*w
                fender.extend(((axle+dx,yy-side*.30,z-.15),(axle+dx,yy-side*.255,z-.015),
                               (axle+dx,yy-side*.07,z+.04),(axle+dx,yy+side*.12,z),
                               (axle+dx,yy+side*.19,z-.15),(axle+dx,yy+side*.13,z-.23)))
            parts.add(fender,[(k*6+j,k*6+j+1,(k+1)*6+j+1,(k+1)*6+j) for k in range(7) for j in range(5)],0)
            lines("Chrome fender edge", [[(axle+dx,side*(w+.17),z-.15) for dx,w,z in profile]], .017,chrome,root)
        parts.box(-.02,side*.803,.431,1.92,.162,.093,5)
        parts.box(-.06,side*.887,.504,1.61,.036,.044,1)
        parts.box(-.403,side*.847,.865,.21,.031,.028,1)
        for x in (.63,1.65):
            lines("Bonnet vent trim", [[(x+j*.065,side*(.65-.001*j),.813),
                                        (x+j*.065+.008,side*(.64-.001*j),.888)] for j in range(6)],.010,chrome,root)
        yy=side*.645
        parts.ball(1.827,yy,.748,.202,.172,.179,0,11)
        parts.ball(2.002,yy,.754,.059,.151,.151,1,13)
        parts.ball(2.043,yy,.754,.035,.132,.132,4,13)
        parts.ball(-2.143,side*.69,.670,.065,.086,.058,6)
        mirror=(.25,side*.847,1.038)
        tube(parts,(.27,side*.694,.899),mirror,.022,.026,1)
        parts.ball(*mirror,.106,.051,.080,1,11)
    grille=[(2.238,-.337,.483),(2.238,.337,.483),(2.238,.342,.727),(2.238,.22,.798),
            (2.238,-.22,.798),(2.238,-.342,.727)]
    lines("Radiator surround",[grille+[grille[0]]]+[[(2.244,-.305+j*.040,.502),(2.245,-.305+j*.040,.764)] for j in range(16)],
          .012,chrome,root)
    lines("Curved chrome bumpers", [[(sign*(2.311-.10*abs(j/12)),.79*j/12,.416) for j in range(-12,13)]
                                    for sign in (-1,1)],.038,chrome,root)
    parts.box(-2.254,0,.497,.085,.42,.147,7)
    for side in (-1,1):
        parts.ball(-.61,side*.38,.851,.40,.313,.096,3,12)
        parts.ball(-.961,side*.38,1.003,.12,.298,.237,3,12)
        for j in range(7):
            parts.ball(-.862,side*.38+(j-3)*.068,.991,.019,.028,.189,3)
    parts.box(.294,0,.785,.11,1.31,.178,3)
    parts.finish(label+" body",True).parent=root
    lines("Windshield chrome frame", [[(.415,-.675,.907),(.265,-.640,1.34),(.249,-.48,1.40),(.233,0,1.41),
                                        (.249,.48,1.40),(.265,.640,1.34),(.415,.675,.907)],
                                       [(.27,-.67,.931),(.27,.67,.931)]], .025,chrome,root)
    glass=bpy.data.materials.new("Roadster windshield")
    glass.use_nodes=True
    tree=glass.node_tree
    out=tree.nodes.get("Material Output")
    visible=tree.nodes.get("Principled BSDF")
    visible.inputs["Base Color"].default_value=(.36,.64,.70,1)
    visible.inputs["Metallic"].default_value=.23
    visible.inputs["Roughness"].default_value=.115
    blend=tree.nodes.new("ShaderNodeMixShader")
    blend.inputs[0].default_value=.092
    tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0],blend.inputs[1])
    tree.links.new(visible.outputs[0],blend.inputs[2])
    tree.links.new(blend.outputs[0],out.inputs["Surface"])
    mesh("Curved windscreen",[(.398,-.670,.92),(.262,-.638,1.335),(.245,-.477,1.396),(.231,0,1.405),
                             (.245,.477,1.396),(.262,.638,1.335),(.398,.670,.92),(.375,0,.92)],
         ((0,1,2,7),(2,3,7),(3,4,7),(4,5,6,7)),(glass,)).parent=root
    wheels=[]
    for x in (-1.48,1.43):
        for side in (-1,1):
            pivot=empty("Wheel rotation")
            parent_at(pivot,root,(x,side*.84,.365))
            wheels.append(pivot)
            wheel=Batch((latex,chrome,paint,plate))
            rings=((-0.142,.269),(-.138,.320),(-.103,.352),(-.054,.368),(.058,.368),(.102,.352),
                   (.138,.322),(.142,.269))
            verts=[(r*cos(j*tau/32),plane,r*sin(j*tau/32)) for plane,r in rings for j in range(32)]
            faces=[(a,b,b+32,a+32) for k in range(len(rings)-1) for j in range(32)
                   for a,b in [(k*32+j,k*32+(j+1)%32)]]
            wheel.add(verts,faces,0)
            tube(wheel,(0,-.132,0),(0,.132,0),.269,.269,2,24)
            for ds in (-1,1):
                tube(wheel,(0,ds*.141,0),(0,ds*.152,0),.222,.22,1,20)
                for k in range(18):
                    a=k*tau/18
                    tube(wheel,(.066*cos(a+.37),ds*.179,.066*sin(a+.37)),
                         (.221*cos(a),ds*.157,.221*sin(a)),.010,.008,1,5)
                tube(wheel,(0,ds*.152,0),(0,ds*.198,0),.075,.053,1,16)
            wheel.finish("Roadster tire and spoke wheel",True).parent=pivot
    lines("Steering wheel", [[(.070+.035*cos(a),-.378+.126*sin(a),1.062+.126*cos(a))
                              for a in [j*tau/32 for j in range(33)]]], .014,dark,root)
    if driver:
        driver_figure(root, -.37, True)
        driver_figure(root, .37, False)
    return root,wheels


def driver_figure(car, side, driving):
    skin=material("Sunlit driver",(.49,.269,.156),.62)[0]
    hair=material("Dark waved hair",(.055,.031,.021),.53)[0]
    cloth=material("Linen in the car",(.68,.685,.59) if driving else (.61,.17,.090),.77)[0]
    eye=material("Small dark spectacles",(.019,.03,.03),.32)[0]
    figure=Batch((skin,hair,cloth,eye))
    figure.ball(-.75,side,1.086,.122,.176,.252,2,12)
    figure.ball(-.713,side,1.40,.096,.098,.125,0,12)
    figure.ball(-.744,side,1.459,.088,.099,.077,1,12)
    figure.ball(-.611,side,1.396,.039,.030,.029,0,9)
    for s in (-1,1):
        figure.ball(-.630,side+s*.045,1.423,.006,.029,.021,3,8)
        elbow=(-.476,side+s*.175,1.016)
        wrist=(.03 if driving else -.31,side+s*.10,1.095 if driving else .97)
        tube(figure,(-.723,side+s*.165,1.208),elbow,.074,.060,2)
        tube(figure,elbow,wrist,.060,.038,0)
        figure.ball(*wrist,.051,.040,.036,0)
    figure.finish("Convertible occupants",True).parent=car


def ease(q):
    q=max(0,min(1,q))
    return q*q*(3-2*q)


def point(camera, position, target):
    camera.location=position
    camera.rotation_euler=(Vector(target)-Vector(position)).to_track_quat("-Z","Y").to_euler()


def park_car(rig,wheels,x,y,heading,distance):
    rig.location=(x,y,.026)
    rig.rotation_euler.z=heading
    for wheel in wheels:
        wheel.rotation_euler.y=distance/.365


def luxury(camera):
    # The tracking camera passes through two roadside palm trunks.
    camera.data.clip_start=1.25
    car,wheels=roadster("Ivory touring convertible",(.34,.57,.60),(.258,.107,.049))
    escort,wheels2=roadster("Dark coastal roadster",(.038,.105,.107),(.25,.134,.053))
    escort.scale=(.96,)*3

    def pose(q):
        y=-9.2+60*q
        x=-1.09+.28*sin(pi*q)
        park_car(car,wheels,x,y,pi/2+.009*cos(pi*q),60*q)
        park_car(escort,wheels2,-1.15,y-11.9+4.4*q,pi/2,64.4*q)
        orbit=ease(q)
        point(camera,(x+5.78-1.01*orbit,y+6.7-11.4*q,1.32+.84*q),
              (x-.32,y+.34,.91+.14*q))
        camera.data.lens=39-5.0*sin(pi*q)
    return pose


def boarding_house():
    """A projecting sign visible down the street and geraniums on the sills."""
    enamel = material("Petrol blue enamel", (.014,.113,.136), .26, .19)[0]
    gilt = material("Brushed sign trim", (.87,.52,.14), .29, .57)[0]
    cream = material("Ivory lettering", (.98,.88,.60), .48)[0]
    iron = material("Forged bracket", (.037,.045,.043), .32, .52)[0]
    board = Batch((enamel, gilt, cream, iron))
    y = 21.58
    tube(board, (5.25,y,3.88), (3.48,y,3.88), .037,.037,3,16)
    tube(board, (5.24,y,3.36), (4.59,y,3.88), .023,.023,3)
    board.ball(3.45,y,3.88,.074,.074,.074,1,12)
    for x in (3.76,4.56):
        tube(board, (x,y,3.55), (x,y,3.88), .019,.019,3)
        board.ball(x,y,3.88,.052,.052,.052,1)
    board.box(4.16,y,2.89,1.37,.103,.71,1)
    board.box(4.16,y,2.93,1.29,.119,.63,0)
    board.box(4.16,y,2.99,1.11,.127,.013,1)
    board.finish("Inn sign and ironwork")
    ink("Enamel lettering", "B&B", .49, cream, None, (4.16,y-.067,3.27), (pi/2,0,0))

    rng = Random(498)
    plants = Batch((enamel, gilt, material("Geranium foliage", (.032,.21,.051))[0],
                    material("Young leaves", (.14,.34,.042))[0],
                    material("Scarlet petals", (.85,.028,.016))[0], cream))
    for side in (-1,1):
        for k in range(-1,8):
            for offset in (-2,2):
                if k != 3 and rng.random() < .35:
                    continue
                cy = 7.55*k + (.88 if side < 0 else 0) + offset
                plants.box(side*4.97,cy,.885,.37,1.22,.235,0)
                plants.box(side*4.97,cy,1.083,.39,1.25,.025,1)
                for i in range(21):
                    x = side*rng.uniform(4.81,5.05)
                    y = cy + (i-10)*.054
                    z = rng.uniform(1.13,1.30)
                    plants.ball(x,y,z-.03,.132,.105,.114,i%2+2)
                    if i%2:
                        for j in range(6):
                            a = j*tau/6
                            plants.ball(x+.04*cos(a),y+.044*sin(a),z+.078+.026*sin(3*i+a),
                                        .045,.038,.042,4+int(i%7 == 0))
    plants.finish("Flower boxes below the casements", True)


def arrival(camera):
    from cinema_guest import guest

    car,wheels=roadster("Midnight blue arrival car",(.087,.157,.179),(.238,.106,.055),driver=False)
    boarding_house()
    greeter=guest((4.57,22.65,1.01),heading=pi+.55,smile=True,shirt="#e2be6d",trousers="#8c7261",hair="#b4935a")
    visitor=guest((-3.2,40.42,.15),heading=-pi/2,shirt="#80a19a",trousers="#b1927b")

    def pose(q):
        y=-13.5+34.1*(1-(1-q)**1.49)
        x=.12+.86*ease((q-.68)/.32)
        park_car(car,wheels,x,y,pi/2-.092*ease((q-.62)/.38),y+13.5)
        turn=ease((q-.51)/.47)
        greet=ease((q-.69)/.14)
        wave=greet*sin(26*pi*(q-.83))
        greeter.pose(head=(.61*(1-turn),-.15*turn+.04*wave),
                     left=(.12,.10,.22), right=(.09+.86*greet,.12+1.44*greet+.10*wave,
                                                .15+1.98*greet),legs=(.03,-.04))
        greeter.right_elbow.rotation_euler.z = -.45*wave
        visitor.root.location.y=40.42-6*q
        visitor.pose(legs=(.30*sin(q*29),-.28*sin(q*29)),left=(-.13*sin(q*29),.10,.24),
                     right=(.13*sin(q*29),.10,.23))
        pos=(x+.02,y-.32,1.53+.013*sin(q*33)*(1-turn))
        point(camera,pos,(x+3.68*turn,y+12-9.86*turn,1.34+1.14*turn))
        camera.data.lens=30-1.5*turn
    return pose


def soap_case():
    root=empty("Soap tin")
    enamel=masonry("Green enamel soap tin",(.048,.253,.058),7.4)
    brim=material("Lid rolled tin edge",(.194,.394,.151),.36,.34)[0]
    text=material("Ivory type on green soap tin",(.91,.817,.379),.42,.08)[0]
    metal=material("Dark grip",(.052,.081,.049),.48,.14)[0]
    batch=Batch((enamel,brim,text))
    batch.box(0,0,-.48,.61,.24,.464,0)
    batch.box(0,0,-.058,.632,.251,.101,1)
    batch.box(0,0,-.487,.619,.245,.042,1)
    bpy.context.view_layer.update()
    can=batch.finish("Stamped soap tin")
    can.parent=root
    bevel=can.modifiers.new("Rounded corners","BEVEL")
    bevel.width=.027
    bevel.segments=3
    lines("Tin wire handle", [[(-.136,0,.010),(-.133,0,.079),(-.081,0,.125),
                               (.081,0,.125),(.133,0,.079),(.136,0,.010)]], .016,metal,root)
    ink("SOAP label","SOAP",.199,text,root,(0,-.125,-.24),(pi/2,0,0))
    ink("SOAP reverse","SOAP",.199,text,root,(0,.125,-.24),(pi/2,0,pi))
    return root


def soap(camera):
    from cinema_guest import guest

    walker=guest((5.21,7.9,.02),heading=pi,shirt="#4cbbb5",trousers="#bbbb79",hair="#53372b")
    onlooker=guest((-5.8,23,.02),heading=-.4,shirt="#e8ae55",trousers="#b0a177",
                   outfit="explorer")
    case=soap_case()

    def pose(q):
        journey=ease((q-.48)/.52)
        x=5.03-9.87*journey
        y=7.9+.56*sin(pi*journey)
        stride=sin(journey*19*pi)
        lift=sin(pi*ease((q-.15)/.47))*.22
        walker.root.location=(x,y,.026+.036*abs(stride))
        walker.root.rotation_euler.z=pi+.18*sin(pi*journey)
        walker.pose(head=(.43*ease((q-.03)/.30)-.33*journey,.09),legs=(.47*stride,-.47*stride),
                    knees=(.31*max(0,-stride),.31*max(0,stride)),
                    right=(.03+lift,.112,.21+lift),left=(.23*stride,.11,.28))
        onlooker.pose(head=(-.16,.04),left=(.32,.08,.84),right=(.11,.06,.52))
        bpy.context.view_layer.update()
        hand=walker.right_hand.matrix_world @ Vector((.015,0,-.075))
        case.location=hand-Vector((0,0,.113))
        case.rotation_euler=(.11*stride,.04-.13*stride,-.27+.47*journey)
        close=ease((q-.075)/.25)*(1-ease((q-.43)/.26))
        track=ease((q-.53)/.47)
        wide_pos=Vector((-.39+.83*track,-7.65+3.42*track,1.52+.19*track))
        close_pos=case.location+Vector((-.78,-1.65,.31))
        wide_target=Vector((2.3-3.9*track,9.4-.85*track,1.14))
        close_target=case.location+Vector((0,0,-.214))
        point(camera,wide_pos.lerp(close_pos,close),wide_target.lerp(close_target,close))
        camera.data.lens=36+5*close
    return pose


def setup(name):
    """Create the street take and return a normalized-time pose function."""
    scene=bpy.context.scene
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    street(scene,Random(1482),name)
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    camera.data.sensor_width=36
    camera.data.clip_start=.04
    camera.data.clip_end=360
    scene.camera=camera
    build={"abluxus":luxury,"abbbonly":arrival,"oel":soap}[name]
    pose=build(camera)
    pose(0)
    return pose
