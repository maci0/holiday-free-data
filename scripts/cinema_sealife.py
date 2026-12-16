"""Three tropical-water inserts for the shark, piranha and oil-spill bulletins."""

from array import array
from math import atan2, cos, pi, sin, tau
from random import Random

import bpy
from cinema_bay import sky
from cinema_lagoon import box, empty, grid, material, mesh, noise_input, sphere, tube
from cinema_reef import ReefMesh
from mathutils import Vector


def mix(nodes, wire, factor, first, second, mode="MIX"):
    node = nodes.new("ShaderNodeMixRGB")
    node.blend_type = mode
    for slot, value in enumerate((factor, first, second)):
        if isinstance(value, tuple):
            node.inputs[slot].default_value = (*value, 1)
        elif isinstance(value, (int, float)):
            node.inputs[slot].default_value = value
        else:
            wire(value, node.inputs[slot])
    return node.outputs[0]


def number(nodes, wire, operation, *values):
    node = nodes.new("ShaderNodeMath")
    node.operation = operation
    for slot, value in enumerate(values):
        if isinstance(value, (int, float)):
            node.inputs[slot].default_value = value
        else:
            wire(value, node.inputs[slot])
    return node.outputs[0]


def ramp(nodes, wire, socket, stops):
    node = nodes.new("ShaderNodeValToRGB")
    node.color_ramp.interpolation = "EASE"
    for i, (position, rgb) in enumerate(stops):
        point = node.color_ramp.elements[i] if i < 2 else node.color_ramp.elements.new(position)
        point.position, point.color = position, (*rgb, 1)
    wire(socket, node.inputs[0])
    return node.outputs[0]


def noise(nodes, wire, position, scale, detail=3.2):
    node = nodes.new("ShaderNodeTexNoise")
    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    wire(position, node.inputs["Vector"])
    return node


def transform(nodes, wire, position, kind, values):
    node = nodes.new("ShaderNodeVectorMath")
    node.operation = kind
    wire(position, node.inputs[0])
    if isinstance(values, tuple):
        node.inputs[1].default_value = values
    else:
        wire(values, node.inputs[1])
    return node.outputs["Vector"]


def emit(bsdf, rgb, strength):
    bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
    bsdf.inputs["Emission Strength"].default_value = strength


def camera(name, lens):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    return obj


def point(obj, location, target):
    obj.location = location
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def lighting(pool=False):
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Tropical daylight" if not pool else "Light above the pool")
    scene.world.use_nodes = True
    nodes = scene.world.node_tree.nodes
    bg = nodes.get("Background")
    if pool:
        bg.inputs[0].default_value = (.08,.32,.55,1)
        bg.inputs[1].default_value = .34
        data = bpy.data.lights.new("Sun filtered through the pool", "AREA")
        data.energy, data.color, data.size = 985, (.58,.88,1), 4.0
        obj = bpy.data.objects.new(data.name,data)
        bpy.context.scene.collection.objects.link(obj)
        point(obj, (-2,-3,.02), (0,2,-1.6))
        fill=bpy.data.lights.new("Soft water bounce from the pool deck","AREA")
        fill.energy,fill.color,fill.size=240,(.58,.83,1),4.4
        other=bpy.data.objects.new(fill.name,fill)
        scene.collection.objects.link(other)
        point(other,(2,-5,-1.3),(0,3,-1.7))
    else:
        sky(scene)


def surf_height(x,y,t):
    return (.074*sin(3.26*y+1.03*x-4.1*t) + .043*sin(3.62*x-2.9*y+3.86*t)
            + .026*sin(7.38*y+5.1*x-6.6*t) + .057*cos(1.64*y-.47*x+2.6*t))


def water_skin(oil):
    mat, shader = material("Choppy sea with oil film" if oil else "Wind waves over the diving reef", (.015,.21,.28), .17, .07)
    shader.inputs["IOR"].default_value = 1.333
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    pos = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    time = nodes.new("ShaderNodeValue")
    advect = nodes.new("ShaderNodeCombineXYZ")
    wire(time.outputs[0],advect.inputs["Y"])
    flowing = transform(nodes,wire,pos,"ADD",advect.outputs[0])
    variation = noise(nodes,wire,flowing,1.15)
    wave = noise(nodes,wire,flowing,2.9)
    direction = transform(nodes,wire,flowing,"MULTIPLY",(1.8,3.1,.7))
    grain = noise(nodes,wire,direction,13.5,2.4)
    buoyant = mix(nodes,wire,variation.outputs["Fac"],(.002,.084,.113),(.013,.30,.31))
    sheen = number(nodes,wire,"MULTIPLY_ADD",grain.outputs["Fac"],.18,.095)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .32
    bump.inputs["Distance"].default_value = .12
    wire(grain.outputs["Fac"],bump.inputs["Height"])
    wire(bump.outputs[0],shader.inputs["Normal"])
    if oil:
        scaled = transform(nodes,wire,pos,"MULTIPLY",(.20,.31,.01))
        centered = transform(nodes,wire,scaled,"ADD",(.20,-.17,0))
        radial = nodes.new("ShaderNodeVectorMath")
        radial.operation = "LENGTH"
        wire(centered,radial.inputs[0])
        distort = number(nodes,wire,"MULTIPLY",variation.outputs["Fac"],.56)
        edge = number(nodes,wire,"ADD",radial.outputs["Value"],distort)
        coverage = number(nodes,wire,"MAXIMUM",0,number(nodes,wire,"MINIMUM",1,
                          number(nodes,wire,"MULTIPLY",number(nodes,wire,"SUBTRACT",1.09,edge),12)))
        bands = number(nodes,wire,"MULTIPLY_ADD",wave.outputs["Fac"],.53,variation.outputs["Fac"])
        bands = number(nodes,wire,"FRACT",number(nodes,wire,"MULTIPLY",bands,2.2))
        color = ramp(nodes,wire,bands,[(.0,(.014,.017,.018)),(.21,(.063,.018,.095)),
                    (.39,(.025,.11,.15)),(.51,(.017,.016,.018)),(.62,(.18,.085,.027)),
                    (.75,(.014,.065,.082)),(.89,(.014,.019,.023)),(1.,(.015,.017,.025))])
        color = mix(nodes,wire,.64,(.011,.017,.024),color)
        buoyant = mix(nodes,wire,coverage,buoyant,color)
        sheen = number(nodes,wire,"MULTIPLY",sheen,number(nodes,wire,"MULTIPLY_ADD",coverage,-.54,1.))
        wire(number(nodes,wire,"MULTIPLY",coverage,348),shader.inputs["Thin Film Thickness"])
        wire(color,shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = .07
    wire(buoyant,shader.inputs["Base Color"])
    wire(sheen,shader.inputs["Roughness"])
    return mat,time


def sea(oil=False):
    mat, tide = water_skin(oil)
    width, depth = (105,115)
    bounds = (-22,22,-16,42) if not oil else (-17,17,-13,21)
    x0,x1,y0,y1 = bounds
    xy = [(x0+(x1-x0)*i/width,y0+(y1-y0)*j/depth) for j in range(depth+1) for i in range(width+1)]
    obj = grid("Moving sea",width,depth,
               lambda u,v:(x0+u*(x1-x0),y0+v*(y1-y0),0),[mat])

    def update(t):
        tide.outputs[0].default_value = -.47*t
        obj.data.vertices.foreach_set("co",array("f",(value for x,y in xy for value in (x,y,surf_height(x,y,t)))))
        obj.data.update()
    return update


def island():
    rng = Random(1142)
    ground, shader = material("Distant rain-green headland",(.035,.16,.12),.94)
    noise_input(ground, 1.45, ((.12,(.035,.10,.045)),(.57,(.071,.192,.091)),
                              (.84,(.32,.36,.19))), .29)
    emit(shader,(.042,.12,.085),.19)
    sand, _ = material("Distant pale beach",(.38,.39,.22),.96)
    for x,y,width,peak in ((-13,35,16,4.3),(1,40,20,6.3),(16,43,19,5.2)):
        phase=rng.uniform(0,tau)
        def land(u,v,peak=peak,phase=phase,y=y,x=x,width=width):
            profile=sin(pi*u)**1.12
            relief=peak*profile*(.73+.16*sin(13*u+phase)+.11*cos(24*u)+.045*sin(60*u+phase))
            bay=y+1.9*sin(8*u+phase)
            return (x+(u-.5)*width,bay+8*v,max(-.11,sin(pi*v)**.84*relief-.09))
        grid("Green slopes and a narrow coastal strand",61,23,land,[ground,sand],
             lambda _u,v:1 if v < .020 else 0)
    trunk, _=material("Distant coconut palm trunks",(.19,.13,.065),.90)
    leaf, _=material("Coconut fronds on the far shore",(.051,.18,.065),.83)
    canopy=ReefMesh()
    for _ in range(39):
        x,y,z=rng.uniform(-22,22),rng.uniform(36,39),rng.uniform(.05,.35)
        length=rng.uniform(.51,1.15)
        lean=rng.uniform(-.18,.18)
        tip=Vector((x+lean,y,z+length))
        canopy.ring_path([(x,y,z),(x+lean*.4,y,z+length*.53),tip],[.050,.028,.021],0,6)
        for i in range(6):
            theta=i*tau/6+rng.uniform(0,.45)
            dx,dy=cos(theta),sin(theta)
            branch=len(canopy.vertices)
            canopy.vertices.extend([tip,tip+Vector((dx*.29-dy*.13,dy*.29+dx*.13,.10)),
                                    tip+Vector((dx*.58,dy*.58,-.16)),
                                    tip+Vector((dx*.29+dy*.13,dy*.29-dx*.13,.095))])
            canopy.faces.append(tuple(range(branch,branch+4)))
            canopy.indices.append(1)
    canopy.object("Palms on the distant headland",[trunk,leaf])


def foam_strokes(name, count):
    rng = Random(705)
    mats = [material(label, color, .51)[0] for label,color in (
        ("Sunlit wave crests",(.60,.83,.778)), ("Wash in the wake",(.28,.58,.58)),
        ("Broken foam",(.78,.90,.79)))]
    specs = [(rng.random(), rng.uniform(-1,1),rng.uniform(.016,.108),rng.uniform(0,tau)) for _ in range(count)]
    faces = [(i*4,i*4+1,i*4+2,i*4+3) for i in range(count)]
    obj = mesh(name,[(0,0,0)]*(count*4),faces,mats,[rng.randrange(3) for _ in specs])

    def update(t, path, *, reach=1.1, spread=.72):
        coords = []
        for q,side,radius,phase in specs:
            age = (q+t*.67)%1
            x,y = path(t-age*reach)
            y += side*spread*(.16+age) + .16*age*sin(phase+age*4)
            x += .19*sin(phase+age*2)*age
            width = radius * (.4+.6*(1-age))
            for px,py in ((x-width,y),(x+width,y+.022),(x+width*.9,y+.045),(x-width,y+.019)):
                coords.extend((px,py,surf_height(px,py,t)+.014))
        obj.data.vertices.foreach_set("co", array("f",coords))
        obj.data.update()
    return update


def float_buoy(x,y,phase):
    orange,_ = material("International-orange marker",(.83,.18,.021),.35)
    offwhite,_ = material("Buoy reflective band",(.87,.91,.76),.42)
    charcoal,_ = material("Buoy line and rubber",(.044,.054,.050),.76)
    red,_ = material("Dive flag red",(.82,.033,.019),.72)
    buoy = empty("Dive flag and mooring")
    sphere("Dive buoy", (0,0,.08),(.38,.38,.25),orange,buoy)
    sphere("Marker collar",(0,0,.25),(.23,.23,.095),offwhite,buoy)
    tube("Stainless flagstaff",[(0,0,.02),(0,0,1.38)],[.029,.022],charcoal,parent=buoy)
    flag = mesh("Diver-down flag",[(0,0,.94),(.65,0,.92),(.71,.03,1.36),(0,0,1.38),
                                   (0,0,1.31),(.59,0,.92),(.71,.03,.93),(0,0,1.38)],
                [(0,1,2,3),(4,5,6,7)],[red,offwhite],[0,1])
    flag.parent = buoy
    flag.location.y = -.029

    def move(t):
        buoy.location = (x+.12*sin(t*1.8+phase),y,surf_height(x,y,t)-.034)
        buoy.rotation_euler = (.08*sin(t*3.3+phase),.12*cos(t*3+phase),.23*sin(t*2.7+phase))
        for j,v in enumerate(flag.data.vertices):
            v.co.y = -.04*v.co.x + .046*sin(t*10+v.co.x*12)*v.co.x + (-.013 if j>3 else 0)
    return move


def shark():
    lighting()
    wave = sea()
    island()
    rig = empty("Gag prop clipped to a swimming harness")
    skin,_ = material("Slate painted fiberglass",(.084,.127,.156),.26,.15)
    noise_input(skin,22,((.19,(.023,.046,.060)),(.81,(.18,.23,.25))), .013)
    lip,_ = material("Worn fin spine",(.30,.37,.36),.36)
    black,_ = material("Black rubber mounting harness",(.017,.024,.024),.75)
    metal,_ = material("Brushed buckle on decoy",(.22,.26,.25),.25,.80)
    profile = [(-1.05,0),(-.67,.18),(-.44,.48),(-.36,.89),(-.51,1.32),(-.58,1.49),
               (-.35,1.43),(-.10,1.23),(.15,.96),(.43,.56),(.69,.28),(.97,0)]
    vertices, faces = [], []
    for row in range(8):
        q = row/7
        for i,(x,z) in enumerate(profile):
            thickness = .13*sin(pi*i/(len(profile)-1))*(1-.62*z/1.5)
            vertices.append((x,(q-.5)*thickness*2 + .10*z*z, z-.10))
            if row and i:
                n = len(vertices)-1
                faces.append((n-len(profile)-1,n-len(profile),n,n-1))
    sections = len(profile)
    faces.extend([tuple(range(sections-1,-1,-1)),tuple(range(sections*7,sections*8))])
    fin = mesh("Curved molded dorsal fin",vertices,faces,[skin],smooth=True)
    fin.parent = rig
    bevel = fin.modifiers.new("Molded narrow seam","BEVEL")
    bevel.width, bevel.segments = .041, 3
    tube("Pale scuffed leading edge",[(x,-.041 + .10*z*z,z-.10) for x,z in profile[5:]], [.007,.008,.010,.012,.014,.013,.009],
         lip,parent=rig)
    sphere("The decoy's floating rubber base",(-.04,0,-.10),(1.14,.38,.12),black,rig)
    for x in (-.4,.47):
        box("Webbing cross strap",(x,0,-.032),(.15,.63,.039),black,rig)
        box("Steel webbing clasp",(x,-.28,-.010),(.22,.15,.057),metal,rig)
        box("Recess within the buckle",(x,-.28,.024),(.13,.087,.016),black,rig)
    buoys = [float_buoy(-3.5,1.55,.1),float_buoy(3.4,2.05,1.8),float_buoy(8.3,5.0,4.2)]
    wake = foam_strokes("Foam split by the moving false fin",260)
    view = camera("Waterline telephoto track",42)

    def path(t):
        return (-3.4+3.03*t, -.85+.28*sin(t*1.65))

    def pose(q):
        t = 2.1*q
        wave(t)
        x,y = path(t)
        rig.location = (x,y,surf_height(x,y,t)-.04)
        rig.rotation_euler = (.18*sin(t*6.1),.11*sin(t*4.1),.09+.11*cos(t*1.65))
        for buoy in buoys:
            buoy(t)
        wake(t,lambda s:(path(s)[0]-.75,path(s)[1]),reach=1.33,spread=.98)
        point(view,(x-.40+.63*q,-6.55+.55*q,1.39-.19*q),(x+.16,y+.79,.44))
    pose(0)
    return pose


def pool_tiles():
    mat, shader = material("Glazed turquoise hotel-pool tiles",(.027,.23,.35),.26,.09)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    pos = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    brick = nodes.new("ShaderNodeTexBrick")
    brick.offset = 0
    brick.inputs["Scale"].default_value = 1.63
    brick.inputs["Mortar Size"].default_value = .031
    brick.inputs["Mortar Smooth"].default_value = .008
    brick.inputs["Brick Width"].default_value = .78
    brick.inputs["Row Height"].default_value = .78
    brick.inputs["Color1"].default_value = (.019,.205,.353,1)
    brick.inputs["Color2"].default_value = (.023,.37,.49,1)
    brick.inputs["Mortar"].default_value = (.13,.40,.47,1)
    tex = nodes.new("ShaderNodeTexCoord")
    wire(tex.outputs["UV"],brick.inputs["Vector"])
    time = nodes.new("ShaderNodeValue")
    offset = nodes.new("ShaderNodeCombineXYZ")
    wire(time.outputs[0],offset.inputs["Y"])
    water = transform(nodes,wire,pos,"ADD",offset.outputs[0])
    distort = noise(nodes,wire,water,1.3)
    shift = transform(nodes,wire,water,"ADD",distort.outputs["Color"])
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.feature = "DISTANCE_TO_EDGE"
    cells.inputs["Scale"].default_value = 2.6
    wire(shift,cells.inputs["Vector"])
    edges = number(nodes,wire,"MAXIMUM",0,number(nodes,wire,"MULTIPLY_ADD",cells.outputs[0],-4.15,.31))
    color = mix(nodes,wire,edges,brick.outputs["Color"],(.26,.68,.71),"ADD")
    wire(color,shader.inputs["Base Color"])
    wire(color,shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = .33
    return mat, time


def clean_pool():
    tiles,tide = pool_tiles()
    corners = [(-8,-8,-3),(8,-8,-3),(8,8,-3),(-8,8,-3),
               (-8,8,.22),(8,8,.22),(-7,8,-3),(-8,-8,.22),(8,-8,.22)]
    room = mesh("Floor and walls of the pool",corners,[(0,1,2,3),(2,5,4,3),(3,4,7,0),(1,8,5,2)],[tiles])
    uv = room.data.uv_layers.new(name="Square tile grid")
    for i,poly in enumerate(room.data.polygons):
        for loop in poly.loop_indices:
            px,py,pz = room.data.vertices[room.data.loops[loop].vertex_index].co
            uv.data[loop].uv = (px,py) if i==0 else (px,pz) if i==1 else (py,pz)
    top,_ = water_skin(False)
    bsdf = top.node_tree.nodes.get("Principled BSDF")
    tint = bsdf.inputs["Base Color"].links[0].from_socket
    nodes,wire=top.node_tree.nodes,top.node_tree.links.new
    glimmer=noise(nodes,wire,nodes.new("ShaderNodeNewGeometry").outputs["Position"],5.4)
    light=ramp(nodes,wire,glimmer.outputs["Fac"],[(.20,(.014,.106,.17)),(.62,(.045,.34,.55)),
                (.76,(.24,.58,.73)),(.87,(.76,.89,.87))])
    wire(mix(nodes,wire,.82,tint,light),bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = .78
    grid("Rippling water overhead",54,59,lambda u,v:(-8+u*16,-8+v*16,.07*sin(v*42+u*13)),[top])
    stainless,_ = material("Pool ladder stainless steel",(.46,.63,.66),.21,.92)
    dark,_ = material("Black non-slip inserts",(.027,.055,.067),.42)
    for x in (4.19,5.03):
        tube("Polished ladder rail",[(x,7.97,1.1),(x,7.55,1.06),(x,7.39,.82),(x,7.41,-.35),
             (x,7.44,-1.46),(x,7.52,-1.71),(x,7.92,-1.74)],[.055]*7,stainless,sides=12)
        sphere("Wall mount",(x,7.96,-1.74),(.113,.045,.114),stainless)
    for z in (-1.40,-1.10,-.80,-.50,-.20):
        tube("Pool ladder step",[(4.19,7.42,z),(5.03,7.42,z)],[.040,.040],stainless,sides=10)
        box("Soft tread",(4.61,7.42,z+.021),(.66,.11,.035),dark)
    return tide


def piranha_skin():
    mat, shader = material("Silver scales fading into an ember-red belly",(.23,.35,.38),.29,.48)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    coord=nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    sep=nodes.new("ShaderNodeSeparateXYZ")
    wire(coord,sep.inputs[0])
    z=sep.outputs["Z"]
    color=ramp(nodes,wire,z,[(.07,(.49,.079,.026)),(.32,(.53,.133,.049)),(.49,(.19,.27,.28)),
                (.64,(.39,.52,.49)),(.84,(.051,.13,.17)),(1.,(.022,.064,.071))])
    scales = transform(nodes,wire,coord,"MULTIPLY",(2.1,.87,1.))
    fine=nodes.new("ShaderNodeTexVoronoi")
    fine.feature="DISTANCE_TO_EDGE"
    fine.inputs["Scale"].default_value=34
    wire(scales,fine.inputs["Vector"])
    cellular = number(nodes,wire,"MAXIMUM",0,number(nodes,wire,"MULTIPLY_ADD",fine.outputs[0],-3.4,.37))
    color=mix(nodes,wire,cellular,color,(.018,.065,.067))
    mottling=noise(nodes,wire,coord,12)
    mottles=number(nodes,wire,"MAXIMUM",0,number(nodes,wire,"MULTIPLY_ADD",mottling.outputs["Fac"],2.8,-1.42))
    color=mix(nodes,wire,number(nodes,wire,"MULTIPLY",mottles,.21),color,(.013,.049,.057))
    wire(color,shader.inputs["Base Color"])
    wire(color,shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value=.10
    bump=nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.32
    bump.inputs["Distance"].default_value=.047
    wire(fine.outputs[0],bump.inputs["Height"])
    wire(bump.outputs[0],shader.inputs["Normal"])
    return mat


def piranha_template():
    skin=piranha_skin()
    red,_=material("Red edges of piranha fins and lower jaw",(.36,.048,.028),.33,.14)
    ray,_=material("Translucent fin rays",(.43,.14,.069),.38,.17)
    eye,shader=material("Black piranha pupils and mouth",(.012,.014,.013),.21)
    emit(shader,(.017,.013,.009),.14)
    iris,_=material("Amber ring round the pupil",(.74,.26,.035),.16,.32)
    tooth,shader=material("Small ivory cutting teeth",(.85,.79,.55),.34)
    emit(shader,(.36,.34,.24),.15)
    rng=Random(35)
    shape=ReefMesh()
    profile=[(-.96,.066,.069),(-.84,.112,.105),(-.57,.191,.25),(-.28,.244,.397),
             (.02,.266,.50),(.33,.261,.48),(.52,.223,.391),(.72,.166,.23),(.86,.124,.128)]
    for x,a,b in profile:
        for j in range(38):
            th=tau*j/38
            shape.vertices.append((x,a*cos(th),b*sin(th)+.040*sin(4*x)))
    for row in range(len(profile)-1):
        for j in range(38):
            a,b=row*38+j,row*38+(j+1)%38
            shape.faces.append((a,b,b+38,a+38))
            shape.indices.append(0)
    shape.faces.extend((tuple(range(37,-1,-1)),tuple(range(304,342))))
    shape.indices.extend((0,0))
    for side in (-1,1):
        shape.ellipsoid((.58,side*.197,.116),(.108,.039,.101),4,rng,lobes=0,segments=14)
        shape.ellipsoid((.606,side*.226,.118),(.062,.027,.063),3,rng,lobes=0,segments=14)
        shape.ellipsoid((.621,side*.249,.140),(.013,.008,.013),5,rng,lobes=0,segments=10)
        shape.ring_path([(.32,side*.25,.29),(.24,side*.273,.13),(.27,side*.267,-.064),
                         (.37,side*.24,-.24)],[.014,.012,.011,.006],3)
    shape.ellipsoid((.80,0,-.072),(.168,.164,.117),3,rng,lobes=0,segments=18)
    shape.ellipsoid((.82,0,.054),(.113,.16,.064),1,rng,lobes=0)
    shape.ellipsoid((.81,0,-.165),(.145,.172,.057),1,rng,lobes=0)
    for sign in (-1,1):
        for i in range(11):
            angle=pi*i/10
            x=.823+sin(angle)*.112
            y=.150*cos(angle)
            z=-.055+sign*.084
            center=len(shape.vertices)
            width=.017
            shape.vertices.extend(((x-.015,y-width,z),(x+.015,y-width,z),(x+.015,y+width,z),
                                   (x-.015,y+width,z),(x+.009,y,z-sign*(.047+.024*sin(angle)))))
            shape.faces.extend(((center,center+1,center+4),(center+1,center+2,center+4),
                                (center+2,center+3,center+4),(center+3,center,center+4)))
            shape.indices.extend((5,5,5,5))
        anchors=[(-.64,0,sign*.22),(-.46,0,sign*.37),(-.26,0,sign*.57),
                 (-.11,0,sign*.57),(.14,0,sign*.42),(.28,0,sign*.39)]
        offset=len(shape.vertices)
        shape.vertices.extend(anchors)
        shape.faces.append(tuple(range(offset,offset+len(anchors))))
        shape.indices.append(1)
        for px,py,pz in anchors[1:-1]:
            shape.ring_path([(.1,py,sign*.35),(px,py-.005,pz)],[.009,.003],2,sides=5)
    tail=ReefMesh()
    points=[(0.,0,.061),(-.22,.008,.19),(-.49,.036,.35),(-.42,.03,.13),(-.35,.025,.025),
            (-.40,.018,-.11),(-.48,.025,-.30),(-.22,.016,-.16),(0,0,-.06)]
    tail.vertices.extend(points)
    tail.faces.append(tuple(range(len(points))))
    tail.indices.append(1)
    for end in points[1:-1]:
        tail.ring_path([(-.02,-.005,0),((end[0]-.02)*.5,end[1]*.5,end[2]*.49),end],[.012,.010,.003],2,5)
    fin=mesh("Paired pectoral fins",[(0,0,0),(-.18,.14,-.014),(-.43,.29,-.10),(-.22,.16,-.135)],
             [(0,1,2,3)],[red],smooth=True)
    mats=[skin,red,ray,eye,iris,tooth]
    return shape.object("Silver red-bellied piranha",mats),tail.object("Forked piranha tail",mats),fin


def clone(source,parent=None):
    obj=bpy.data.objects.new(source.name,source.data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent=parent
    return obj


def piranhas():
    lighting(pool=True)
    tide=clean_pool()
    body,tail,fin=piranha_template()
    rng=Random(10)
    fish=[]
    for i in range(13):
        shell=clone(body)
        rudder,near,far=(clone(part,shell) for part in (tail,fin,fin))
        rudder.location.x=-.91
        near.location=(.31,-.207,-.158)
        near.scale.y=-1
        far.location=(.31,.207,-.158)
        shell.scale=(1.21,1.21,1.21) if i==0 else (rng.uniform(.38,.60),)*3
        fish.append((shell,rudder,near,far,rng.uniform(0,tau),rng.uniform(-1,1)))
    for obj in (body,tail,fin):
        bpy.data.objects.remove(obj,do_unlink=True)
    aqua, shader=material("Pinpricks of air in the water",(.54,.79,.76),.11,.54)
    emit(shader,(.20,.47,.53),.12)
    bubbles=[(sphere("Pool air bubble",(0,0,0),(.028,.028,.024),aqua),rng.uniform(-4,4),
              rng.uniform(.4,6),rng.random()) for _ in range(32)]
    view=camera("Submerged pool close-up",30)

    def pose(q):
        t=2.5*q
        tide.outputs[0].default_value=t*.39
        point(view,(-1.64+1.5*q,-5.66+.95*q,-1.44+.35*q),(.14,3,-1.58+.24*q))
        for i,(shell,rudder,near,far,phase,jitter) in enumerate(fish):
            if i==0:
                x=1.5-2.55*t+.49*sin(t*2.2)
                y=2.51-1.08*t+.68*cos(t*1.67)
                z=-1.53+.32*sin(2.7*t)
                yaw=atan2(-1.08-1.14*sin(t*1.67),-2.55+1.078*cos(t*2.2))
            else:
                s=t-i*.097
                x=4.46-3.4*s+.51*jitter
                y=5.62-s*.61+jitter*1.38+.24*cos(s*3+phase)
                z=-1.53+.47*sin(1.8*s+phase)+.32*jitter
                yaw=atan2(-.61-.72*sin(s*3+phase),-3.4)
            beat=phase+22*t
            shell.location=(x,y,z)
            shell.rotation_euler=(.18*sin(t*4+phase),.125*cos(t*3+phase),yaw+.073*cos(beat))
            rudder.rotation_euler.z=.61*sin(beat)
            near.rotation_euler.z=-.42+.35*cos(beat+.2)
            far.rotation_euler.z=.43-.35*cos(beat+.2)
        for obj,x,y,offset in bubbles:
            age=(offset+t*.47)%1
            k=.015+.023*age
            obj.location=(x+.13*sin(17*age+y),y,-2.70+2.75*age)
            obj.scale=(k,k,k*.82)
    pose(0)
    return pose


def response_boat():
    orange, _=material("Workboat flotation jackets and beam",(.88,.24,.019),.45)
    navy, _=material("Blue response-hull paint",(.026,.092,.16),.25,.26)
    white, _=material("White salt-weathered cabin",(.80,.83,.70),.43)
    glass, _=material("Smoked windows",(.024,.080,.096),.15,.38)
    gray, _=material("Marine aluminum and guard rail",(.44,.52,.50),.30,.67)
    black, _=material("Work boat black rubber",(.018,.027,.029),.84)
    boat=empty("Small oil-response tender")
    rings=[(-1.4,.51),(-.98,.64),(.04,.70),(.80,.58),(1.33,.32),(1.64,0)]
    vertices=[(x,side*w,z) for z,side in ((-.21,-.59),(-.21,.59),(.24,-1),(.24,1)) for x,w in rings]
    faces=[]
    for i in range(len(rings)-1):
        faces.extend([(i,i+1,i+13,i+12),(i+6,i+18,i+19,i+7),
                      (i+12,i+13,i+19,i+18),(i,i+6,i+7,i+1)])
    faces.append((0,12,18,6))
    hull=mesh("Welded aluminum rescue hull",vertices,faces,[navy,gray],
              [1 if i%4==2 else 0 for i in range(len(faces))],True)
    hull.parent=boat
    box("Cabin",(-.32,0,.53),(1.04,.87,.62),white,boat)
    box("Sloped-forward windshield",(.20,0,.585),(.031,.68,.39),glass,boat)
    box("Side window",(-.29,-.438,.62),(.76,.026,.32),glass,boat)
    box("Side window",(-.29,.438,.62),(.76,.026,.32),glass,boat)
    box("Aft window",(-.845,0,.63),(.030,.66,.31),glass,boat)
    box("Divider across aft window",(-.869,0,.63),(.018,.048,.33),white,boat)
    box("Aft deck-side safety strip",(-1.025,0,.25),(.56,.82,.022),orange,boat)
    box("Closed transom locker",(-1.160,0,.34),(.29,.52,.15),gray,boat)
    box("Cabin hard top",(-.33,0,.86),(1.18,1.01,.12),white,boat)
    box("Orange storage crate on bow",(.63,0,.39),(.43,.52,.29),orange,boat)
    box("Black lid on equipment crate",(.63,0,.55),(.45,.54,.05),black,boat)
    tube("Radio aerial",[(-.57,-.26,.87),(-.57,-.25,1.54)],[.023,.011],black,parent=boat)
    for side in (-1,1):
        rail=[(-.12,side*.66,.51),(.53,side*.62,.50),(1.06,side*.47,.49),
              (1.29,side*.34,.48),(1.51,side*.13,.44)]
        tube("Tubular rail round bow",rail,[.021]*len(rail),gray,parent=boat)
        for x,y,z in rail[1:-1]:
            tube("Welded stanchion",[(x,y,.21),(x,y,z)],[.019,.019],gray,parent=boat)
        for x in (-.91,.36):
            sphere("Soft fender",(x,side*.70,.13),(.11,.10,.21),black,boat)
    for side, mat in ((-1,orange),(1,gray)):
        sphere("Small navigation lamp",(.14,side*.34,.95),(.058,.047,.077),mat,boat)
    ring=[(-.20,-.468+.004*cos(i*tau/32),.40) for i in range(33)]
    ring=[(x+.15*cos(i*tau/32),y,z+.15*sin(i*tau/32)) for i,(x,y,z) in enumerate(ring)]
    tube("Safety ring on cabin",ring,[.038]*len(ring),orange,parent=boat)
    return boat


def containment():
    orange,_=material("Flotation-boom orange urethane",(.89,.205,.012),.38)
    noise_input(orange,21,((.17,(.42,.078,.012)),(.82,(1.,.35,.035))),.014)
    bands,_=material("Dark quick-release boom ties",(.033,.053,.051),.52)
    pale,_=material("Reflective rectangles on floating boom",(.89,.79,.49),.35)
    floats=[]
    for i in range(36):
        obj=empty("Hinged floating containment section")
        sphere("Inflatable flotation chamber",(0,0,0),(.27,.128,.133),orange,obj)
        box("Rubber underside skirt",(0,0,-.122),(.52,.13,.11),orange,obj)
        for x in (-.205,.205):
            sphere("Dark hinge and binding",(x,0,-.01),(.038,.138,.141),bands,obj)
        if i%3==0:
            box("Specular reflector near coupling",(.04,0,.130),(.11,.11,.016),pale,obj)
        floats.append(obj)
    skirts=mesh("Submerged continuous orange containment skirt",[(0,0,0)]*(37*4),
                [(i*4,i*4+4,i*4+5,i*4+1) for i in range(36)]+
                [(i*4+2,i*4+3,i*4+7,i*4+6) for i in range(36)],[orange])
    return floats,skirts


def oil_spill():
    lighting()
    waves=sea(oil=True)
    tender=response_boat()
    floats,skirts=containment()
    wash=foam_strokes("Clear-water wash around the response boat",158)
    view=camera("View down onto the oil boom",37)

    def path(t):
        return (3.68+.39*t,3.45+.18*t)

    def boom(i,t):
        theta=pi*1.18+i*.104+.045*sin(t*1.5+i*.52)
        return (-.60+5.31*cos(theta), .63+3.21*sin(theta))

    def pose(q):
        t=3.8*q
        waves(t)
        for i,obj in enumerate(floats):
            x,y=boom(i,t)
            nx,ny=boom(i+.01,t)
            yaw=atan2(ny-y,nx-x)
            z=surf_height(x,y,t)
            obj.location=(x,y,z+.102)
            obj.rotation_euler=(.20*sin(t*4+i*.51),.14*cos(t*3.4+i*.66),yaw)
        skirt_verts=[]
        for i in range(37):
            x,y=boom(i-.5,t)
            z=surf_height(x,y,t)
            skirt_verts.extend((x,y-.021,z+.071,x,y-.021,z-.089,x,y+.021,z+.071,x,y+.021,z-.089))
        skirts.data.vertices.foreach_set("co",array("f",skirt_verts))
        skirts.data.update()
        x,y=path(t)
        tender.location=(x,y,surf_height(x,y,t)+.10)
        tender.rotation_euler=(.05*sin(t*3.1),.081*cos(t*3.3),.44+.07*sin(t*.90))
        wash(t,lambda s:(path(s)[0]-1.5,path(s)[1]-.65),reach=1.27,spread=1.1)
        point(view,(-3.45+2.37*q,-8.01+.87*q,6.23-.29*q),(.21+.48*q,.53,.01))
    pose(0)
    return pose


def setup(name: str):
    """Build the selected insert and provide absolute normalized-time posing."""
    return {"haitauch":shark,"piranhas":piranhas,"oel":oil_spill}[name]()
