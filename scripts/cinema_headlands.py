"""Build the lighthouse, island flight, and harbor clock ending shots."""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random

import bpy
from cinema_bay import (
    Batch,
    airplane,
    empty,
    grid,
    lines,
    material,
    mesh,
    noise,
    op,
    ramp,
    terrain_material,
    water,
    yacht,
)
from mathutils import Vector
from mathutils.noise import fractal


def point(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def lit(name, color, strength):
    mat, _, bsdf = material(name, color, .36)
    bsdf.inputs["Emission Color"].default_value = (*color, 1)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def sunset(scene, bearing, elevation, energy):
    direction = Vector((cos(bearing)*cos(elevation), sin(bearing)*cos(elevation),
                        sin(elevation)))
    world = bpy.data.worlds.new("Twilight over the islands")
    scene.world = world
    world.use_nodes = True
    t = world.node_tree
    bg = t.nodes.get("Background")
    bg.inputs[1].default_value = .95
    coord = t.nodes.new("ShaderNodeTexCoord").outputs["Normal"]
    xyz = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(coord, xyz.inputs[0])
    alt = op(t, "MULTIPLY", xyz.outputs["Z"], -1)
    sky = ramp(t.nodes, [
        (0, (.89,.234,.062)), (.065,(.73,.32,.17)), (.20,(.27,.35,.57)),
        (.44,(.079,.196,.40)), (.85,(.024,.104,.25)),
    ])
    t.links.new(alt, sky.inputs[0])
    projection = t.nodes.new("ShaderNodeVectorMath")
    projection.operation = "SCALE"
    t.links.new(coord, projection.inputs[0])
    t.links.new(op(t, "DIVIDE", 1, op(t, "MAXIMUM", alt, .105)), projection.inputs["Scale"])
    clouds = noise(t, projection.outputs[0], .81, 6)
    feather = ramp(t.nodes, [(.45,(0,0,0)),(.68,(.92,.92,.92))])
    t.links.new(clouds.outputs[0], feather.inputs[0])
    cloud = ramp(t.nodes, [(.45,(.20,.128,.204)),(.565,(.49,.175,.142)),
                           (.61,(.83,.293,.14)),(.685,(1.61,.71,.31)),
                           (.78,(1.99,1.27,.68))])
    t.links.new(clouds.outputs[0], cloud.inputs[0])
    mix = t.nodes.new("ShaderNodeMixRGB")
    t.links.new(feather.outputs[0], mix.inputs[0])
    t.links.new(sky.outputs[0], mix.inputs[1])
    t.links.new(cloud.outputs[0], mix.inputs[2])
    dot = t.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    t.links.new(coord, dot.inputs[0])
    dot.inputs[1].default_value = -direction
    glow = ramp(t.nodes, [(.86,(0,0,0)),(.976,(.20,.049,.013)),
                           (.997,(.46,.14,.039)),(.9997,(1.05,.42,.18)),
                           (.99981,(6.5,3.1,1.01)),(1,(8.6,5.0,1.7))])
    t.links.new(dot.outputs["Value"], glow.inputs[0])
    add = t.nodes.new("ShaderNodeMixRGB")
    add.blend_type = "ADD"
    add.inputs[0].default_value = 1
    t.links.new(mix.outputs[0], add.inputs[1])
    t.links.new(glow.outputs[0], add.inputs[2])
    t.links.new(add.outputs[0], bg.inputs[0])
    env = t.nodes.new("ShaderNodeBackground")
    env.inputs[0].default_value = (.51,.64,1,1)
    env.inputs[1].default_value = .64
    ray = t.nodes.new("ShaderNodeLightPath")
    switch = t.nodes.new("ShaderNodeMixShader")
    t.links.new(op(t,"MAXIMUM",ray.outputs["Is Camera Ray"],ray.outputs["Is Glossy Ray"]),switch.inputs[0])
    t.links.new(env.outputs[0],switch.inputs[1])
    t.links.new(bg.outputs[0],switch.inputs[2])
    t.links.new(switch.outputs[0], t.nodes.get("World Output").inputs[0])
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.data.color = (1,.56,.30)
    sun.data.energy = energy
    sun.data.angle = .074
    point(sun, sun.location - direction)
    return direction


def lamp(name, kind, position, energy, color):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    return obj


def reef_distance(x, y, islands):
    return min(max(0, hypot((x-cx)/rx,(y-cy)/ry) - 1) for cx,cy,rx,ry in islands)


def shore_water(islands, span=310):
    tide, crest = water()
    sea = bpy.data.objects.get("Indian Ocean")
    sea_mat = sea.data.materials[0]
    bpy.data.objects.remove(sea, do_unlink=True)
    coordinates = [-7500,-800] + [span*i/132 for i in range(-132,133)] + [800,7500]
    sea = grid("Headland water", coordinates, coordinates, lambda x,y: 0, sea_mat)
    marker = sea.data.attributes.new("Shore distance", "FLOAT", "POINT")
    for v, val in zip(sea.data.vertices, marker.data):
        val.value = min(1, reef_distance(*v.co[:2],islands)*1.08)

    def animate(q):
        tide.default_value = (1.35*q,-1.08*q,.12*q)
        crest.outputs[0].default_value = -.078*q
    return animate


def masonry(name, color, scale=5):
    mat, t, bsdf = material(name,color)
    geo = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    flecks = noise(t,geo,scale,4)
    pigment = ramp(t.nodes, [(.23,tuple(c*.38 for c in color)),
                             (.47,tuple(c*.78 for c in color)),(.73,color)])
    t.links.new(flecks.outputs[0],pigment.inputs[0])
    t.links.new(pigment.outputs[0],bsdf.inputs["Base Color"])
    bump = t.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.38
    bump.inputs["Distance"].default_value=.065
    t.links.new(flecks.outputs[0],bump.inputs["Height"])
    t.links.new(bump.outputs[0],bsdf.inputs["Normal"])
    return mat


def revolve(name, rings, mat, center=(0,0), sides=48):
    x,y = center
    vs = [(x+r*cos(i*tau/sides), y+r*sin(i*tau/sides), z)
          for z,r in rings for i in range(sides)]
    fs: list[tuple[int, ...]] = [(a,b,b+sides,a+sides) for k in range(len(rings)-1) for i in range(sides)
          for a,b in [(k*sides+i,k*sides+(i+1)%sides)]]
    fs.extend((tuple(reversed(range(sides))),
               tuple(range((len(rings)-1)*sides,len(rings)*sides))))
    return mesh(name,vs,fs,(mat,),smooth=True)


def roofs(batch,x,y,z,w,d,height,index):
    verts = [(x-w/2,y-d/2,z),(x+w/2,y-d/2,z),(x+w/2,y+d/2,z),(x-w/2,y+d/2,z),
             (x-w*.39,y,z+height),(x+w*.39,y,z+height)]
    batch.add(verts,((0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)),index)


def palms(batch,x,y,z,h,rng):
    lean=rng.uniform(-.24,.24)*h
    trunk=[(x+lean*(j/6)**2+h*(.06-.006*j)*cos(k*tau/7),
            y+h*(.06-.006*j)*sin(k*tau/7),z+j*h/6) for j in range(7) for k in range(7)]
    batch.add(trunk,[(a,b,b+7,a+7) for j in range(6) for k in range(7)
                     for a,b in [(7*j+k,7*j+(k+1)%7)]],0)
    x += lean
    phase=rng.uniform(0,tau)
    for j in range(11):
        a=phase+j*tau/11
        size=h*rng.uniform(.37,.69)
        def stem(q, *, a=a, size=size):
            return Vector((x+size*q*cos(a),y+size*q*sin(a),z+h+size*(.87*q-1.42*q*q)))
        for i in range(1,10):
            q=i/10
            base=stem(q)
            upper=stem(q+.07)
            width=size*.25*sin(pi*q)**.67
            for side in (-1,1):
                tip=upper+Vector((side*width*sin(a),-side*width*cos(a),-.19*width))
                batch.add((base,upper,tip),( (0,1,2), ),1+j%2)
        batch.add([stem(i/9)+Vector((dx,0,0)) for i in range(10) for dx in (-.018,.018)],
                  [(i,i+1,i+3,i+2) for i in range(0,18,2)],1)


def palm_batch():
    return Batch(tuple(material(name,color)[0] for name,color in (
        ("Palm bark",(.28,.163,.078)),("Coconut fronds",(.105,.238,.042)),
        ("Golden fronds",(.197,.292,.062)),
    )))


def headland(scene, camera, rng):
    sunset(scene,1.25,.084,2.9)
    islands=[(0,0,22,17)]
    animate=shore_water(islands, span=143)
    rock, t, surface=material("Fractured coastal rock",(.30,.20,.13))
    geo=t.nodes.new("ShaderNodeNewGeometry")
    xyz=t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(geo.outputs["True Normal"],xyz.inputs[0])
    grain=noise(t,geo.outputs["Position"],.42,5)
    colors=ramp(t.nodes,[(.22,(.049,.035,.029)),(.48,(.17,.103,.066)),
                         (.71,(.33,.22,.12)),(.81,(.47,.33,.21))])
    t.links.new(grain.outputs[0],colors.inputs[0])
    mix=t.nodes.new("ShaderNodeMixRGB")
    t.links.new(op(t,"MAXIMUM",op(t,"MULTIPLY",op(t,"SUBTRACT",xyz.outputs["Z"],.57),2.1),0),mix.inputs[0])
    t.links.new(colors.outputs[0],mix.inputs[1])
    mix.inputs[2].default_value=(.13,.205,.042,1)
    t.links.new(mix.outputs[0],surface.inputs["Base Color"])
    bump=t.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.31
    t.links.new(grain.outputs[0],bump.inputs["Height"])
    t.links.new(bump.outputs[0],surface.inputs["Normal"])

    def land(x,y):
        a=atan2(y/17,x/22)
        r=hypot(x/22,y/17)/(1+.055*sin(8*a)+.036*cos(17*a))
        grain=fractal(Vector((x*.19,y*.19,4.89)),1,2.1,4)
        return min(8.5,max(-7,(1-r)*24)) + .80*grain*(.2+min(1,r))
    grid("Basalt headland",[i*.43 for i in range(-59,60)],[i*.43 for i in range(-46,47)],land,rock)
    stones=Batch((rock,))
    for _ in range(172):
        a=rng.uniform(0,tau)
        r=rng.uniform(.78,1.055)
        x,y=22*r*cos(a),17*r*sin(a)
        h=land(x,y)
        if not -.81<h<5.2:
            continue
        k=rng.uniform(.30,1.92)
        stones.ball(x,y,h-.28,k,k*rng.uniform(.58,1.15),k*.76,0,5)
    stones.finish("Wet basalt outcrops")
    stone=masonry("Salt-aged lighthouse stucco",(.68,.48,.26))
    iron=material("Blackened balcony iron",(.061,.048,.04),.28,.40)[0]
    copper=masonry("Weathered copper cupola",(.29,.124,.071))
    lantern=lit("Fresnel glass and flame",(1,.532,.13),5.5)
    upper=lit("Lantern focal flame",(1,.76,.25),13)
    base=8.29
    revolve("Tapered masonry tower",[(base-.6,2.53),(base+.55,2.53),(base+1.1,2.3),
                                      (base+10.2,1.55),(base+10.4,1.84)],stone)
    deck_z=base+10.45
    revolve("Lantern balcony",[(deck_z-.20,1.89),(deck_z,2.34),(deck_z+.16,2.34)],iron)
    revolve("Lantern plinth",[(deck_z+.12,1.51),(deck_z+.55,1.51)],copper)
    lower, top = deck_z+.56, deck_z+2.55
    revolve("Glowing lantern",[(lower,1.37),(top,1.37)],lantern,sides=32)
    revolve("Copper roof",[(top-.06,1.67),(top+.15,1.70),(top+.26,1.54),(top+.83,1.04),
                           (top+1.23,.48),(top+1.36,.18),(top+1.64,.045)],copper)
    lines("Cupola ribs", [[(r*cos(a),r*sin(a),top+z) for r,z in ((1.69,.16),(1.55,.27),(1.06,.83),(.49,1.23),(.18,1.36))]
                           for a in [i*tau/12 for i in range(12)]], .029, iron)
    ribs=[[(1.385*cos(a),1.385*sin(a),lower),(1.385*cos(a),1.385*sin(a),top)] for a in [i*tau/12 for i in range(12)]]
    for h in (.31,.97):
        ribs.append([(1.40*cos(i*tau/48),1.40*sin(i*tau/48),lower+h) for i in range(49)])
    lines("Lantern glazing bars",ribs,.037,iron)
    rails=[[(2.32*cos(i*tau/64),2.32*sin(i*tau/64),deck_z+h) for i in range(65)] for h in (.18,.58,.98)]
    rails += [[(2.31*cos(a),2.31*sin(a),deck_z+h) for h in (.14,.98)]
              for a in [i*tau/38 for i in range(38)]]
    lines("Gallery railings",rails,.029,iron)
    revolve("Lightning rod",[(top+1.51,.039),(top+2.05,.026)],iron)
    stonework=Batch((stone,copper,iron,lantern,material("Oiled handrails",(.23,.115,.052))[0]))
    for h, y, w in ((base+3.2,-2.10,.62),(base+7.3,-1.82,.53)):
        stonework.box(.28,y,h,w,.24,1.03,2)
        stonework.box(.28,y-.128,h+.13,w*.59,.035,.75,3)
        stonework.box(.28,y-.155,h+.45,w*.64,.036,.044,2)
        stonework.box(.28,y-.16,h+.13,.043,.036,.75,2)
        stonework.box(.28,y-.15,h-.055,w*1.22,.49,.14,0)
    stonework.box(-4.45,-1.69,base-.18,4.03,3.73,2.27,0)
    roofs(stonework,-4.45,-1.69,base+2.09,4.44,4.05,.82,1)
    for x in (-5.57,-3.59):
        stonework.box(x,-3.57,base+.74,.65,.11,.82,2)
        stonework.box(x,-3.63,base+.85,.45,.035,.57,3)
        stonework.box(x,-3.67,base+1.07,.47,.04,.047,2)
    ridge=[]
    for i in range(62):
        u=i/61
        x=4.1+3.2*sin(6.4*u)-4.7*u
        y=-15.1+13.0*u
        z=land(x,y)+.16
        stonework.box(x,y,z-.33,1.58,.36,.39,0)
        ridge.append((x,y,z))
    rails=[]
    for side in (-1,1):
        rails.append([(x+side*.79,y,z+.50) for x,y,z in ridge])
        for x,y,z in ridge[::4]:
            stonework.box(x+side*.79,y,z,.105,.105,.53,4)
    lines("Cliff path rail",rails,.048,stonework.mats[4])
    stonework.finish("Keepers’ cottage and cliff stair")
    plants=palm_batch()
    for x,y,h in ((-9,-4,5),(-9,2,6.8),(-6,2.6,5.4),(-11,-.8,4.3),(6,1.5,3.7)):
        palms(plants,x,y,land(x,y),h,rng)
    plants.finish("Coconut trees",True)
    shrubs=Batch(tuple(material(n,c)[0] for n,c in (
        ("Coastal scrub",(.082,.172,.033)),("Bougainvillea",(.56,.083,.029)),("Love vine",(.226,.237,.035)),
    )))
    for _ in range(550):
        x,y=rng.uniform(-19,19),rng.uniform(-15,14)
        z=land(x,y)
        if z<6.5 or abs(x)<2.9 or (-7<x<-2.6 and -4.3<y<.8):
            continue
        s=rng.uniform(.21,.80)
        shrubs.ball(x,y,z,s,s*.87,s*.53,1 if rng.random()<.16 else rng.choice((0,2)))
    shrubs.finish("Headland flowers and scrub",True)
    fill=lamp("Warm sky bounce","AREA",(-19,-22,29),9000,(1,.67,.43))
    fill.data.shape="DISK"
    fill.data.size=16
    point(fill,(0,0,11))
    beam_vol=bpy.data.materials.new("Visible beam in sea mist")
    beam_vol.use_nodes=True
    t=beam_vol.node_tree
    t.nodes.clear()
    out=t.nodes.new("ShaderNodeOutputMaterial")
    v=t.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value=.004
    v.inputs["Color"].default_value=(1,.69,.30,1)
    v.inputs["Emission Color"].default_value=(1,.58,.22,1)
    geom=t.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    xyz=t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(geom,xyz.inputs[0])
    emission=op(t,"MULTIPLY",op(t,"POWER",op(t,"SUBTRACT",1,xyz.outputs["X"]),2.9),.36)
    t.links.new(emission,v.inputs["Emission Strength"])
    t.links.new(v.outputs[0],out.inputs["Volume"])
    beam=empty("Rotating Fresnel reflector")
    beam.location=(0,0,lower+.87)
    spot=lamp("Fresnel spotlight","SPOT",(1.26,0,0),14000,(1,.65,.26))
    spot.parent=beam
    spot.rotation_euler.y=-pi/2
    spot.data.spot_size=.157
    spot.data.spot_blend=.72
    bulb=Batch((upper,))
    bulb.ball(1.2,0,0,.24,.16,.20,0)
    bulb.finish("Rotating lamp lens",True).parent=beam
    rings=((1.23,.13),(21,1.37),(57,3.3),(69,3.76))
    vs=[(x,r*cos(i*tau/32),r*sin(i*tau/32)) for x,r in rings for i in range(32)]
    fs: list[tuple[int, ...]] = [(a,b,b+32,a+32) for j in range(3) for i in range(32)
        for a,b in [(j*32+i,j*32+(i+1)%32)]]
    fs.extend((tuple(range(31,-1,-1)),tuple(range(96,128))))
    mesh("Sweeping light in coastal haze",vs,fs,(beam_vol,)).parent=beam

    def pose(q):
        animate(q)
        beam.rotation_euler.z=-1.18+2.06*q
        camera.location=(-27+24*q,-59+8*q,16+5*q)
        point(camera,(2,-.30,10.9))
        camera.data.lens=37
    return pose


def archipelago(rng, keys):
    ground=terrain_material()
    shelter=Batch(tuple(masonry(n,c,5.3) for n,c in (
        ("Coastal stucco",(.67,.48,.27)),("Roof tiles",(.58,.19,.084)),("Closed shutters",(.073,.151,.145)),
    )))
    plants=palm_batch()
    trees=Batch(tuple(material(n,c)[0] for n,c in (
        ("Tropical undergrowth",(.055,.139,.027)),("Windward trees",(.142,.227,.034)),
        ("Dark rainforest",(.049,.105,.020)),
    )))
    for i,(cx,cy,rx,ry,h) in enumerate(keys):
        def height(x, y, *, cx=cx, cy=cy, rx=rx, ry=ry, h=h, i=i):
            u,v=(x-cx)/rx,(y-cy)/ry
            a=atan2(v,u)
            r=hypot(u,v)/(1+.045*cos(6*a+i)+.034*sin(9*a))
            relief=(1-r)*4.4
            if r<.95:
                g=fractal(Vector((x*.128,y*.128,7.4)),.82,2.2,4)
                main=exp(-((u+.18)/.55)**2-((v-.18)/.65)**2)
                shoulder=exp(-((u-.28)/.47)**2-((v+.14)/.34)**2)
                relief += min(1,(.95-r)*3.7)*h*(.55*main+.34*shoulder+.21*g)
            return relief
        grid("Islet",[cx+rx*j/38 for j in range(-41,42)],[cy+ry*j/32 for j in range(-35,36)],height,ground)
        n=int(min(1900,max(190,rx*ry*.64)))
        for _ in range(n):
            x,y=cx+rng.uniform(-rx,rx),cy+rng.uniform(-ry,ry)
            z=height(x,y)
            if z<1.60:
                continue
            size=rng.uniform(.34,1.22)
            trees.ball(x,y,z+size*.39,size,size*.90,size*.79,rng.randrange(3))
        for _ in range(60):
            x,y=cx+rng.uniform(-rx,rx),cy+rng.uniform(-ry,ry)
            z=height(x,y)
            if .84<z<2.44:
                palms(plants,x,y,z,rng.uniform(1.6,3.2),rng)
        for _ in range(14):
            x=cx+rng.uniform(-.6,.6)*rx
            y=cy+rng.uniform(-.92,-.45)*ry
            z=height(x,y)
            if not 1.9<z<4.1:
                continue
            w=rng.uniform(2,5)
            shelter.box(x,y,z-.44,w,2.1,1.8,0)
            roofs(shelter,x,y,z+1.33,w+.22,2.38,.63,1)
            for j in (-.28,0,.28):
                shelter.box(x+w*j,y-1.06,z+.68,.25,.04,.36,2)
    trees.finish("Tropical canopy",True)
    plants.finish("Archipelago palms",True)
    shelter.finish("Island villas")


def far_shore(scene,camera,rng):
    sunset(scene,1.34,.13,2.8)
    islands=[(-85,-18,41,34,40),(38,-8,28,18,24),(83,28,43,22,32),
             (-46,54,35,23,28),(-103,109,70,38,29),(7,116,35,24,34),
             (94,154,44,28,31),(-35,224,65,39,35),(106,287,79,37,32),(-153,222,49,34,36)]
    archipelago(rng,islands)
    animate=shore_water([isle[:4] for isle in islands],span=303)
    plane, propeller=airplane()
    enamel=material("Floatplane ivory",(.81,.72,.52),.23)[0]
    red=material("Floatplane vermilion",(.65,.075,.038),.25,.06)[0]
    metal=material("Brushed float supports",(.30,.31,.28),.32,.37)[0]
    brass=lit("Amber wingtip lamp",(1,.3,.045),2)
    pontoon=Batch((enamel,red,brass))
    for side in (-1,1):
        rings=((-3.26,.21,-1.42),(-2.2,.36,-1.57),(.10,.45,-1.61),
               (1.75,.40,-1.54),(2.57,.26,-1.36),(3.18,.075,-1.17))
        for k in range(len(rings)-1):
            a,b=rings[k:k+2]
            for j in range(10):
                vertices=[(x, side*1.25 + w*cos(p), z+.73*w*sin(p))
                          for (x,w,z),p in ((a,j*tau/10),(a,(j+1)*tau/10),
                                            (b,(j+1)*tau/10),(b,j*tau/10))]
                pontoon.add(vertices,((0,1,2,3),),int(j in (0,4)))
        pontoon.ball(-.23,side*6.32,.57,.092,.078,.073,2)
        lines("Float and wing braces",[[(-1.55,side*.40,-.30),(-1.85,side*1.25,-1.30)],
              [(1.05,side*.47,-.34),(1.51,side*1.25,-1.31)],
              [(-.68,side*.63,-.30),(.03,side*3.06,.37)]],.042,metal,plane)
    pontoon.finish("Twin floats and navigation lamps",True).parent=plane
    water_foam=lit("Sunlit wake foam",(.67,.86,.82),.1)
    boats=[]
    for x,y,a in ((-16,40,.37),(63,93,2.38),(-70,68,1.61)):
        boat,wake=yacht("Channel sailboat",(.655,.13,.09),rng,water_foam,False)
        boat.scale=wake.scale=(.46,)*3
        boats.append((boat,wake,x,y,a))
    bounce=lamp("Sun reflected from wings","AREA",(-36,-70,84),24000,(1,.70,.49))
    bounce.data.size=26
    point(bounce,(-23,-25,26))

    def pose(q):
        animate(q)
        x,y,z=-21+14*q+18*q*q,-38+73*q,27+8*q
        heading=atan2(73,14+36*q)
        plane.location=(x,y,z)
        plane.rotation_euler=(-.12-.43*sin(pi*q*.85),-.06,heading)
        propeller.rotation_euler.x=q*112
        for boat,wake,xx,yy,a in boats:
            boat.location=(xx+8*q*cos(a),yy+8*q*sin(a),.02)
            boat_x, boat_y, _ = boat.location
            wake.location=(boat_x-1.5*cos(a),boat_y-1.5*sin(a),.01)
            wake.rotation_euler.z=boat.rotation_euler.z=a
        camera.location=(x-18+10*q,y-19-6*q,z+9.4-3*q)
        point(camera,(x+3+6*q,y+9,z-3.1))
        camera.data.lens=40
        camera.rotation_euler.rotate_axis("Z",.04+.13*sin(pi*q*.85))
    return pose


def clock_face(x,y,z,diameter):
    rim=material("Antique brass bezel",(.53,.25,.072),.27,.64)[0]
    dark=material("Painted clock numerals",(.054,.026,.015),.49)[0]
    ivory=masonry("Porcelain dial",(.88,.725,.42),8.4)
    r=diameter/2
    for name, rs, mat, depth in (
            ("Brass dial rim",((0,r),( .05,r),(.14,r*.988),(.19,r*.921)),rim,0),
            ("Porcelain clock dial",((0,r*.918),(.012,r*.918)),ivory,.185)):
        obj=revolve(name,rs,mat,sides=96)
        obj.location=(x,y-depth,z)
        obj.rotation_euler.x=pi/2
    lines("Clock chapter ring",[[(x+r*.886*cos(i*tau/120),y-.213,z+r*.886*sin(i*tau/120))
                                 for i in range(121)]],.009,dark)
    ticks=Batch((dark,rim))
    for j in range(60):
        a=j*tau/60
        ri=r*(.799 if j%5==0 else .834)
        ro=r*.872
        w=r*(.012 if j%5==0 else .0048)
        ticks.add(tuple((x+rr*sin(a)+s*w*cos(a),y-.213,z+rr*cos(a)-s*w*sin(a))
                        for rr,s in ((ri,-1),(ro,-1),(ro,1),(ri,1))),((0,1,2,3),),0)
    ticks.finish("Minute graduations")
    for index, numeral in enumerate(("XII","I","II","III","IV","V","VI","VII","VIII","IX","X","XI")):
        a=index*tau/12
        text=bpy.data.curves.new("Roman numeral "+numeral,"FONT")
        text.body=numeral
        text.size=r*.233
        text.align_x="CENTER"
        text.align_y="CENTER"
        text.extrude=.004
        text.materials.append(dark)
        obj=bpy.data.objects.new(numeral,text)
        bpy.context.collection.objects.link(obj)
        obj.location=(x+r*.666*sin(a),y-.224,z+r*.67*cos(a))
        obj.rotation_euler.x=pi/2
    hands=[]
    for name,length,width,depth,mat in (
            ("Hour hand",.475,.039,.251,dark),("Minute hand",.653,.024,.278,dark),
            ("Seconds hand",.773,.010,.309,rim)):
        pivot=empty(name+" pivot")
        pivot.location=(x,y-depth,z)
        l,w=r*length,r*width
        coords=((0,0,l),(-w*.65,0,l*.65),(-w,0,l*.55),(-w*.48,0,.05),
                (-w*.74,0,-l*.18),(0,0,-l*.24),(w*.74,0,-l*.18),
                (w*.48,0,.05),(w,0,l*.55),(w*.65,0,l*.65))
        obj=mesh(name,coords,(tuple(range(10)),),(mat,))
        obj.parent=pivot
        solid=obj.modifiers.new("Forged hand thickness","SOLIDIFY")
        solid.thickness=.012
        hands.append(pivot)
    pin=Batch((rim,))
    pin.ball(x,y-.32,z,.087,.062,.087,0,12)
    pin.finish("Spindle cap",True)
    return hands


def harbor_clock(scene,camera,rng):
    sunset(scene,1.00,.071,3.15)
    islands=[(-47,71,51,33,42),(60,89,39,25,29),(149,182,89,57,37),(-47,243,103,43,40)]
    archipelago(rng,islands)
    animate=shore_water([isle[:4] for isle in islands],span=192)
    plaster=masonry("Rose limestone walls",(.73,.441,.24),4)
    trim=masonry("Carved cream limestone",(.78,.61,.357),7.2)
    shadow=material("Recessed arch shadows",(.102,.062,.047))[0]
    tile=masonry("Weathered terracotta",(.40,.125,.052),7.4)
    brass=material("Aged bell bronze",(.41,.205,.072),.35,.49)[0]
    slate=masonry("Quayside paving",(.307,.238,.164),3.7)
    glass=material("Blue green casements",(.059,.20,.175),.41)[0]
    build=Batch((plaster,trim,shadow,tile,slate,glass))
    sx,sy=-4.2,0
    build.box(sx,sy,.6,5.68,4.92,21.35,0)
    build.box(sx,sy,0,6.72,5.93,.75,1)
    for z,w,h in ((.7,6.20,.45),(7.28,5.87,.20),(14.90,5.91,.25),(15.14,5.97,.12),
                  (21.81,6.15,.18),(22.00,6.54,.18),(22.14,6.71,.32),(24.95,6.77,.23),
                  (25.17,6.41,.17)):
        build.box(sx,sy,z,w,w-.56,h,1)
    for z in (3.2,10.4,15.5):
        for j in range(7):
            for side in (-1,1):
                zz=z+j*.90
                xx=sx+side*2.72
                build.box(xx,-2.466,zz,.61,.106,.42,1)
                build.box(sx+side*2.856,-2.34,zz,.11,.53,.42,1)
    for j in range(17):
        build.box(sx+(j-8)*.351,-2.58,21.69,.114,.25,.28,1)
    for x in (sx-2.83,sx+2.83):
        for y in (-2.42,2.42):
            build.box(x,y,22.46,.55,.57,2.49,1)
    for x in (sx-1.70,sx+1.70):
        build.box(x,-2.42,22.46,.32,.42,2.49,0)
        build.box(x,2.42,22.46,.32,.42,2.49,0)
    roofs(build,sx,sy,25.30,6.72,6.39,2.82,3)
    build.box(sx-6.6,.73,-.20,8.2,6.80,9.2,0)
    roofs(build,sx-6.6,.73,9,8.51,7.11,1.7,3)

    def arched(x,z):
        depth=-2.49
        outline=[(x-.49,z),(x+.49,z)]
        outline.extend((x+.49*cos(a),z+1.18+.49*sin(a)) for a in [j*pi/16 for j in range(17)])
        build.add([(xx,depth,zz) for xx,zz in outline],(tuple(range(len(outline))),),2)
        lines("Arched limestone surround",[[(xx,depth-.025,zz) for xx,zz in outline[1:]+outline[:1]]],
              .058,trim)
        build.box(x,depth-.12,z-.12,1.19,.36,.15,1)
        build.box(x,depth-.018,z+.17,.55,.029,1.09,5)
    arched(sx,11.18)
    arched(sx,5.37)
    for j in range(8):
        build.box(-17+2.8*j,-6,-.19,2.79,9.57,.65,4)
    build.box(-6.3,-4,.41,19,1.86,.13,1)
    for j in range(12):
        build.box(-13+j*2.03,-8.91,.43,.31,.37,.69,1)
    rails=[[(-15,-8.92,1.10),(11,-8.92,1.10)],[(-15,-8.92,.82),(11,-8.92,.82)]]
    lines("Quay parapet rails",rails,.059,trim)
    build.finish("Clock tower and harbor quay")
    bell=revolve("Harbor bell",[(22.76,1),(22.89,1.02),(23.15,.76),(23.65,.62),
                               (24.04,.38),(24.16,.18)],brass,center=(sx,0))
    beam=Batch((shadow,))
    beam.box(sx,0,24.12,3.77,.44,.23,0)
    beam.finish("Bell suspension beam")
    hands=clock_face(sx,-2.49,18.77,4.31)
    bounce=lamp("Warm harbor fill","AREA",(-8,-19,27),6900,(1,.69,.46))
    bounce.data.size=14
    point(bounce,(sx,0,18.7))
    foam=lit("Pale harbor wakes",(.58,.76,.69),.12)
    fleet=[]
    for (x,y,s) in ((25,22,.67),(47,45,.71),(68,15,.53)):
        boat,w=yacht("Harbor yacht",(.27,.105,.063),rng,foam,False)
        boat.scale=w.scale=(s,)*3
        fleet.append((boat,w,x,y))
    scene.render.film_transparent=False

    def pose(q):
        animate(q)
        camera.location=(7.5-4.55*q,-18+2.45*q,18.8+1.0*q)
        point(camera,(-1.45,-.40,18.53))
        camera.data.lens=41+7*q
        hands[0].rotation_euler.y=(4.73+q*.001)*tau/12
        hands[1].rotation_euler.y=(.732+q*.0013)*tau
        t=q*3.75
        tick=int(t)+min(1,(t%1)*10)*.97
        hands[2].rotation_euler.y=(36+tick)*tau/60
        bell.rotation_euler.y=.013*sin(q*9)
        for boat,w,x,y in fleet:
            boat.location=(x-7*q,y+q,.05)
            w.location=(x+2.1-7*q,y+q,.016)
            boat.rotation_euler.z=w.rotation_euler.z=2.99
    return pose


def setup(name):
    """Build the selected ending set and return its normalized-time pose function."""
    scene=bpy.context.scene
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    camera.data.sensor_width=36
    camera.data.clip_end=10000
    scene.camera=camera
    builder={"abfries":headland,"abchalle":far_shore,"abhurry":harbor_clock}[name]
    pose=builder(scene,camera,Random(8471))
    pose(0)
    return pose
