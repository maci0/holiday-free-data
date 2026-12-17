"""Three close coastal takes for the windsurf and lagoon films."""

from math import atan2, cos, exp, pi, sin, tau
from random import Random

import bpy
from cinema_airfield import lighting as coastal_lighting
from cinema_events import palm
from cinema_guest import guest
from cinema_lagoon import (
    box,
    empty,
    grid,
    material,
    mesh,
    noise_input,
    sphere,
    tube,
    windsurfer,
)
from mathutils import Vector


def lens(name, focal_length):
    data = bpy.data.cameras.new(name)
    data.lens = focal_length
    data.clip_end = 900
    camera = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(camera)
    bpy.context.scene.camera = camera
    return camera


def point_camera(camera, location, target, roll=0):
    camera.location = location
    camera.rotation_euler = (Vector(target)-camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.rotation_euler.rotate_axis('Z', roll)


def swell(x, y, q, amplitude):
    return amplitude * (.52*sin(y*.93+x*.64+q*11) +
                        .32*sin(x*1.4-y*.57-q*10) + .16*sin(x*2.83+y*1.9+q*10))


def sea(name, colors, amplitude, clear=False):
    shader_mat, shader = material(name, colors[1], .18 if clear else .235)
    shader.inputs['IOR'].default_value = 1.333
    shader.inputs['Transmission Weight'].default_value = .52 if clear else .19
    shader.inputs['Coat Weight'].default_value = .23 if clear else .15
    noise_input(shader_mat, 1.9 if clear else 1.25,
                [(0.18, colors[0]), (.79, colors[1])], .038 if clear else .082,
                (.78, 1.42, 1))
    nodes = shader_mat.node_tree.nodes
    link = shader_mat.node_tree.links.new
    geometry = nodes.new('ShaderNodeNewGeometry')
    split = nodes.new('ShaderNodeSeparateXYZ')
    link(geometry.outputs['Position'], split.inputs[0])
    distance = nodes.new('ShaderNodeMapRange')
    distance.inputs['From Min'].default_value = 45
    distance.inputs['From Max'].default_value = 240
    link(split.outputs['Y'], distance.inputs[0])
    mix = nodes.new('ShaderNodeMixRGB')
    mix.inputs[2].default_value = (.16, .31, .38, 1)
    link(distance.outputs[0], mix.inputs[0])
    link(next(node for node in nodes if node.type == 'VALTORGB').outputs[0], mix.inputs[1])
    link(mix.outputs[0], shader.inputs['Base Color'])
    shader.inputs['Emission Color'].default_value = (.12,.25,.29,1)
    link(distance.outputs[0], shader.inputs['Emission Strength'])
    surface = grid('Moving water surface', 185, 148, lambda u,v:(-38+76*u,-22+69*v,0), [shader_mat])
    for x0,x1,y0,y1 in [(-1400,-38,-22,47),(38,1400,-22,47),
                         (-1400,1400,-1400,-22),(-1400,1400,47,1400)]:
        def offshore(u, v, *, x0=x0, x1=x1, y0=y0, y1=y1):
            return (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, 0)

        grid('Continuous offshore surface', 1, 1, offshore, [shader_mat])
    points = [(v.co.x,v.co.y,min(1, (v.co.x+38)*.6, (38-v.co.x)*.6,
                                 (v.co.y+22)*.6, (47-v.co.y)*.6))
              for v in surface.data.vertices]

    def pose(q):
        for vertex, (x,y,fade) in zip(surface.data.vertices, points):
            vertex.co.z = fade*swell(x,y,q,amplitude)
        surface.data.update()

    return pose


def color_object(obj, slot, color, label):
    mat = obj.data.materials[slot].copy()
    mat.name = label
    mat.diffuse_color = (*color, 1)
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (*color, 1)
    obj.data.materials[slot] = mat
    return mat


def sailboard(name, colors, rng):
    board = windsurfer()
    board.name = name
    objs = {obj.name.split('.')[0]:obj for obj in board.children}
    sail = objs['Battened sail with tinted viewing panel']
    color_object(sail, 0, colors[0], 'Spinnaker cloth')
    color_object(sail, 1, colors[1], 'Alternating sail panels')
    color_object(sail, 2, colors[2], 'Contrasting luff and leech')
    color_object(objs['Planing windsurf board'], 0, colors[1], 'Fiberglass board bottom')
    color_object(objs['Rider torso'],
                 0, colors[3], 'Competition top')
    hair, _ = material('Wind-tossed hair', (.054,.024,.012), .51)
    cap = objs['Rider cap']
    cap.data.materials[0] = hair
    head = objs['Rider head']
    for _ in range(9):
        strand = cap.location + Vector((rng.uniform(-.094,.025),rng.uniform(-.068,.068),rng.uniform(0,.049)))
        tip = strand + Vector((rng.uniform(-.11,-.04),rng.uniform(-.045,.04),rng.uniform(-.04,.038)))
        tube('Windblown curls', [strand, strand.lerp(tip,.55)+Vector((0,0,.047)),tip],
             [.034,.026,.009],hair,5,board)
    skin = head.data.materials[0]
    nose = head.location + Vector((.105,-.061,-.016))
    sphere('Rider nose', nose, (.034,.028,.032), skin, board)
    lip, _ = material('Lip shadow', (.153,.041,.018), .69)
    tube('Rider smile', [head.location+Vector(offset) for offset in
                         ((.071,-.074,-.056),(.096,-.055,-.069),(.112,-.019,-.058))],
         [.004,.008,.004], lip, 8, board)
    neoprene = objs['Harness and shorts'].data.materials[0]
    jersey = objs['Rider torso'].data.materials[0]
    piping, _ = material('Reflective binding', (.90, .86, .70), .34)
    lens_mat, lens_shader = material('Polarized ocean lenses', (.008, .068, .091), .13, .52)
    lens_shader.inputs['Coat Weight'].default_value = .52
    sphere('Harness seat', (-.641,-.523,.917), (.204,.157,.152), neoprene, board)
    for top, knee in [((-.53,-.475,.91),(-.13,-.45,.56)),
                      ((-.73,-.56,.92),(-.95,-.55,.53))]:
        thigh = Vector(top)
        hem = thigh.lerp(Vector(knee), .55)
        tube('Board shorts', [thigh, thigh.lerp(hem,.48), hem], [.132,.128,.111], neoprene, 18, board)
        tube('Shorts hem', [hem.lerp(thigh,.07),hem], [.115,.113], jersey, 18, board)
        sphere('Bent knee', knee, (.087,.083,.081), skin, board)
    sphere('Neck', (-.447,-.649,1.526), (.086,.079,.123), skin, board)
    sphere('Collar', (-.447,-.649,1.491), (.121,.118,.043), neoprene, board)
    for side in (-1,1):
        sphere('Raglan sleeve', (-.45+side*.144,-.65,1.427), (.105,.108,.118), jersey, board)
        ear = head.location + Vector((side*.057, side*.087, -.018))
        sphere('Rider ear', ear, (.035,.032,.049), skin, board)
        eye = head.location + Vector((.094+side*.031, -.061+side*.052, .019))
        shades = sphere('Wraparound sunglasses', eye, (.029,.064,.043), lens_mat, board)
        shades.rotation_euler.z = -.55 + side*.39
        tube('Glasses temple', [ear+Vector((0,0,.03)), eye], [.009,.012], neoprene, 8, board)
    tube('Glasses bridge', [(-.36,-.751,1.71),(-.302,-.678,1.71)], [.012,.012], neoprene, 8, board)
    tube('Windsurf waist belt', [(-.61,-.54,.98),(-.576,-.56,1.091)], [.16,.15], neoprene, 24, board)
    tube('Waist seam', [(-.574,-.56,1.083),(-.567,-.564,1.107)], [.152,.149], piping, 24, board)
    tube('Harness loop', [(-.69,-.43,1.47),(-.58,-.425,1.052),(-.421,-.37,1.48)],
         [.013,.017,.013], piping, 10, board)
    for x in (-.92,.05):
        tube('Padded foot strap', [(x-.11,-.18,.15),(x-.081,-.14,.24),
                                  (x+.072,-.13,.249),(x+.115,-.095,.147)],
             [.033,.038,.038,.033], neoprene, 12, board)
    for level in (10, 12, 15):
        seam = [v.co for v in sail.data.vertices[level*10:level*10+10]]
        tube('Cross-cut sail seam', seam, [.006]*len(seam), piping, 6, board)
    # Round close-up riders and boards while keeping the thin sail battens sharp.
    for part in ('Planing windsurf board', 'Coral deck pad', 'Rider cap', 'Rider head'):
        subdivision = objs[part].modifiers.new('Rounded surface', 'SUBSURF')
        subdivision.render_levels = 2
    return board


def coast(rng, airport=False, race=False):
    stone, _ = material('Jagged basalt', (.085,.077,.068), .93)
    noise_input(stone, 1.35, [(.19,(.028,.036,.036)),(.81,(.26,.195,.13))],
                .38, (1,1,.39))
    forest, _ = material('Coastal forest', (.07,.14,.079), .88)
    noise_input(forest, 1.28, [(.19,(.021,.073,.044)),(.83,(.19,.32,.092))], .48)
    sand, _ = material('Golden shoreline', (.69,.44,.22), .88)
    noise_input(sand, 4.3, [(.23,(.26,.15,.063)),(.83,(.76,.53,.28))], .095)
    peaks = [(-38,100,13,15,19),(-19,102,19,12,18),(-2,114,25,10,19),
             (9,113,28,10,18),(19,116,23,10,19),(29,116,16,12,20),(47,110,13,15,22)]

    def height(x,y):
        hill = max(h*exp(-((x-a)/u)**2-((y-b)/v)**2)
                   for a,b,h,u,v in peaks)
        shoreline = 44 + 6*sin(x*.047)
        base = max(-2.5, min(2.0,(y-shoreline)*.18))
        if airport and y < 76:
            return base + .16*sin(x*.27+y*.21)
        if not airport and y < 76:
            hill += 2.8*exp(-((x-22)/29)**2-((y-65)/11)**2)
        ridges = sin(x*.31+sin(y*.19)*2.1)*sin(y*.27)*min(hill*.12,1.8)
        crags = sin(.88*x+.43*y+sin(x*.31))*cos(.79*y-.52*x)
        gullies = abs(sin(.57*x+sin(.39*y)+.12*y))**5
        return base + hill + ridges + min(hill*.095, 1.35)*(.72*crags - gullies)

    def point(u,v):
        x,y = -92+190*u,36+133*v
        return x,y,height(x,y)

    def slope(u,v):
        x,y,z = point(u,v)
        return 2 if z < 1.26 else 0 if z > 13 and abs(height(x+.6,y)-height(x-.6,y))>.8 else 1

    grid('Airport headland' if airport else 'Tropical race shore', 375, 244,
         point,[stone,forest,sand],slope)
    ivory, _ = material('Warm coastal plaster', (.71,.57,.36),.63)
    rust, _ = material('Red roof tiles', (.47,.105,.025),.54)
    windows, _ = material('Dark glazed shade', (.028,.076,.083),.38)
    palm_wood, _ = material('Sunlit palm trunks', (.27,.15,.072), .78)
    fronds, _ = material('Windward palm fronds', (.085,.23,.041), .55)
    palms = Random(410)
    for i in range(27):
        x = -44 + 3.38*i + palms.uniform(-1.3,1.3)
        y = 48 + 6*sin(x*.047) + palms.uniform(-1.2,.9)
        palm('Shoreline coconut', x, y, height(x,y)-.14, palms.uniform(1.9,4.7), palm_wood, fronds)
    trees = []
    for _ in range(89 if not airport else 65):
        x = rng.uniform(-53,57)
        y = 49+6*sin(x*.047)+rng.uniform(-.3,8.7)
        if airport and -27 < x < 34 and y < 53:
            continue
        h = height(x,y)
        radius = rng.uniform(.31,1.5)
        trees.append(sphere('Salt-tolerant coastal tree',(x,y,h+radius*.39),(radius,radius*.9,radius),forest))
    if airport:
        tarmac, _ = material('Coastal runway', (.084,.093,.096),.76)
        stripe, _ = material('Paint for runway threshold', (.81,.81,.68),.78)
        runway_y = 59
        grid('Runway along the coast',83,2,lambda u,v:((x:=-39+78*u),(y:=runway_y-1.9+3.8*v),
                                                     height(x,y)+.15),[tarmac])
        for i in range(17):
            x = -35+4.2*i
            box('Runway centre marking',(x,runway_y,height(x,runway_y)+.183),(1.9,.11,.018),stripe)
        for i in range(13):
            x=-39+i*6.5
            y=55.0
            box('Approach light',(x,y,height(x,y)+.27),(.13,.16,.34),stripe)
        apron = (11,65,height(11,65))
        box('Airport terminal',(apron[0],apron[1],apron[2]+.67),(14,3.5,1.34),ivory)
        box('Terminal fascia',(apron[0],apron[1],apron[2]+1.45),(14.6,4.05,.23),rust)
        for j in range(10):
            box('Terminal facade glass',(5.15+j*1.28,63.23,apron[2]+.72),(.83,.07,.71),windows)
        tower = (20,62,height(20,62))
        box('Air traffic tower shaft',(tower[0],tower[1],tower[2]+2.0),(1.25,1.21,4),ivory)
        box('Octagonal tower cab',(tower[0],tower[1],tower[2]+4.07),(2.15,1.85,.82),windows)
        box('Air traffic tower cap',(tower[0],tower[1],tower[2]+4.60),(2.31,2,.24),ivory)
        tube('Control tower aerial',[(20,62,tower[2]+4.65),(20,62,tower[2]+5.67)],[.048,.023],ivory)
    if race:
        for j in range(8):
            x,y = -17+j*5.1,49+j*.44
            z = height(x,y)
            box('Stone footing', (x,y,z-.39), (3.87,2.47,.94), stone)
            for step in range(6):
                box('Beach stair', (x,y-1.98-.26*step,z+.132-.17*step), (1.2,.31,.22), ivory)
            box('Resort balcony hotel',(x,y,z+.8),(3.8,2.37,1.6),ivory)
            roof = mesh('Hipped terracotta roof',
                        [(-2.12,-1.39,1.56),(2.12,-1.39,1.56),(2.12,1.39,1.56),(-2.12,1.39,1.56),
                         (-1.08,0,2.24),(1.08,0,2.24)],
                        [(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)], [rust])
            roof.location = (x,y,z)
            box('Veranda canopy',(x,y-1.52,z+1.37),(3.9,.85,.115),rust)
            box('Veranda floor',(x,y-1.52,z+.18),(3.98,.91,.17),ivory)
            for i in range(5):
                box('Deck pier',(x-1.8+.9*i,y-1.87,z-.38),(.20,.20,1.07),palm_wood)
                box('Veranda column',(x-1.8+.9*i,y-1.87,z+.82),(.085,.085,1.17),ivory)
            box('Front door', (x,y-1.20,z+.78), (.52,.072,1.14), palm_wood)
            for i in range(4):
                box('Louvered resort shutters',(x-1.32+i*.88,y-1.20,z+1),(.37,.065,.49),windows)
    return forest, stone


def wake(name, rng, particles, width, amplitude):
    foam, shader = material('Foaming board wash', (.61,.85,.89), .36)
    shader.inputs['Emission Color'].default_value = (.37,.62,.63,1)
    shader.inputs['Emission Strength'].default_value = .13
    spray, spray_shader = material('Sunlit flying spray', (.75,.86,.89), .165)
    spray_shader.inputs['Transmission Weight'].default_value = .22
    spray_shader.inputs['Emission Color'].default_value = (.22,.42,.45,1)
    spray_shader.inputs['Emission Strength'].default_value = .12
    pattern = [(rng.random(),rng.uniform(-1,1),rng.uniform(.28,1.18),rng.random())
               for _ in range(particles)]
    circle = [(cos(tau*i/8), sin(tau*i/8)) for i in range(8)]
    vertices = [(0,0,0)]*(8*particles)
    faces = [tuple(range(k,k+8)) for k in range(0,len(vertices),8)]
    obj = mesh(name, vertices, faces, [foam,spray],
               [int(j % 3 == 0) for j in range(particles)], True)

    def pose(q, path):
        for j, (time,lateral,size,seed) in enumerate(pattern):
            age = (time+q*9.1) % 1
            x,y = path(q-age*.109-.009)
            y += lateral*(.10+age*width)
            if j % 3:
                radius = (.041+.059*age)*size*(1-age**4)
                length = radius*(1.8+seed)
                lift = .01+.028*(1-age)*(1-abs(lateral))
                x -= seed*.28
                shape = [(length*u,radius*v,.004*abs(u)) for u,v in circle]
            else:
                life = age*3.4
                air = max(0,1-(life-1)**2)
                lift = air*(.24+.96*seed)*abs(lateral)**.63
                radius = (.007+.021*air)*size*(1-age**3)
                x += seed*.59
                y += .51*lateral*air
                shape = [(radius*u,radius*v*.49,radius*v*(1.32-.48*seed)) for u,v in circle]
            z = swell(x,y,q,amplitude)+lift+.018
            for k,(dx,dy,dz) in enumerate(shape):
                obj.data.vertices[j*8+k].co = (x+dx,y+dy,z+dz)
        obj.data.update()

    return pose


def race_course():
    buoy_orange, _ = material('Inflatable course marker', (.89,.17,.014), .37)
    band, _ = material('White reflective race marking', (.83,.86,.72), .49)
    red, _ = material('Signal flags', (.74,.052,.028), .57)
    navy, _ = material('Blue signal flags', (.013,.14,.42), .61)
    trim, _ = material('Pier timber', (.18,.086,.035), .68)
    ivory, _ = material('White pier railing', (.85,.86,.73), .61)
    shirt_colors = [material('Fair-weather sailing attire', color,.6)[0]
                    for color in [(.80,.18,.057),(.03,.32,.49),(.9,.72,.17),(.55,.08,.11)]]
    markers = []
    for i,(x,y,scale) in enumerate([(-22,1.9,.91),(-13,11,.77),(-5,2.1,1),(4.4,-3.6,.81),
                                         (8.0,4.7,.75),(18,10,.67),(23,-5.4,.79)]):
        buoy = empty('Floating race marker')
        buoy.location = (x,y,0)
        buoy.scale = (scale,)*3
        base = sphere('Conical inflatable bottom',(0,0,.36),(.48,.48,.47),buoy_orange,buoy)
        base.modifiers.new('Welded inflatable panels','SUBSURF').render_levels = 2
        tube('Tapered inflatable marker',[(0,0,.27),(0,0,.64),(0,0,1.25)],
             [.44,.395,.20],buoy_orange,48,buoy)
        tube('Reflective buoy stripe',[(0,0,.71),(0,0,.88)],[.376,.324],band,48,buoy)
        tube('Race marker pennant mast',[(0,0,1.16),(0,0,1.92)],[.025,.017],ivory,7,buoy)
        pennant = mesh('Course marker pennant',[(0,0,1.89),(.42,.065,1.74),(0,0,1.59)],
                       [(0,1,2)],[red if i%2 else navy])
        pennant.parent = buoy
        markers.append((buoy,pennant))
    for y in (24.3,26.9,29.5,32.1,34.7,37.3):
        for x in (15,20):
            tube('Pier pilings',[(x,y,-.48),(x,y,2.0)],[.21,.21],trim)
    box('Viewing deck', (17.5,31,1.87), (5.8,18,.25),trim)
    box('Painted pier balustrade',(14.8,31,2.55),(.11,17.8,.084),ivory)
    shirts = ('#ee6846','#398ac6','#f4cc58','#bd4463')
    for j in range(18):
        y=22.5+j
        box('Pier railing spindle',(14.8,y,2.25),(.071,.070,.62),ivory)
        if j%2:
            spectator = guest((15.38+.21*cos(j),y,1.995), heading=-1.98-.32*cos(j),
                              scale=.91+.07*sin(j), shirt=shirts[(j//2)%4], hat=j%3==0)
            spectator.pose(head=(.34*sin(j),-.13), left=(.23,.47,.68),
                           right=(.32,1.51+.82*sin(j),.46))
    for j in range(5):
        x=14.55
        y=23.1+j*2.45
        tube('Pier flagpole',[(x,y,1.87),(x,y,4.3)],[.047,.041],ivory,7)
        mesh('Regatta bunting',[(x,y,4.30),(x+.99,y+.16,4.02),(x,y,3.68)],
             [(0,1,2)],[shirt_colors[j%len(shirt_colors)]])
    return markers


def commuter_plane():
    body = empty('Island commuter on final approach')
    ivory, _ = material('Cream airframe',(.86,.88,.79),.34,.12)
    green, _ = material('Teal airline stripe',(.018,.224,.23),.29,.16)
    glass, _ = material('Cockpit windows',(.025,.070,.099),.21,.19)
    metal, _ = material('Propeller blades',(.071,.083,.091),.38,.31)
    sphere('Pressurized fuselage',(0,0,0),(2.38,.41,.49),ivory,body)
    sphere('Teal cabin stripe',(.059,0,-.04),(2.14,.419,.118),green,body)
    sphere('Glazed windshield',(1.79,0,.23),(.29,.295,.15),glass,body)
    for j in range(11):
        x=-1.5+j*.266
        for side in (-1,1):
            sphere('Passenger windows',(x,.407*side,.10),(.092,.026,.079),glass,body)
    wing = mesh('Swept high wing',[(.63,-2.75,.365),(.84,0,.38),(.63,2.75,.365),
                                 (.24,2.85,.329),(-.34,1.35,.359),(-.31,-1.35,.359),
                                 (.24,-2.85,.329)],[(0,1,2,3,4,5,6)],[ivory])
    wing.parent = body
    stabilizer = mesh('Tailplane',[(-2.28,-1.06,.27),(-1.79,-.91,.29),(-1.56,0,.28),
                                  (-1.79,.91,.29),(-2.28,1.06,.27)],[tuple(range(5))],[ivory])
    stabilizer.parent = body
    tail = mesh('Teal vertical stabilizer',[(-2.15,0,.09),(-2.27,0,1.42),(-1.86,0,1.43),(-1.23,0,.10)],
                [(0,1,2,3)],[green])
    tail.parent = body
    propellers = []
    for sign in (-1,1):
        y=sign*1.21
        sphere('Turboprop nacelle',(.31,y,.303),(.68,.27,.239),ivory,body)
        propeller = empty('Turboprop hub')
        propeller.parent=body
        propeller.location=(.96,y,.309)
        sphere('Propeller spinner',(.041,0,0),(.13,.083,.083),green,propeller)
        for j in range(3):
            blade=box('Turboprop blade',(0,0,0),(.029,.078,.58),metal,propeller)
            theta=j*tau/3
            blade.rotation_euler.x=theta
            blade.location=(0,-sin(theta)*.29,cos(theta)*.29)
        propellers.append(propeller)
    body.scale = (1.15,)*3

    def pose(q):
        body.location = (-18+20*q,38+10*q,8.9-3.81*q)
        body.rotation_euler = (.041*sin(q*4),.11,.24)
        for i, propeller in enumerate(propellers):
            propeller.rotation_euler.x = q*300+i*.52
    return pose


def surfing(name):
    rng = Random(381 if name == 'absurfer' else 842)
    race = name == 'surfwm'
    coastal_lighting(bpy.context.scene)
    amplitude = .188 if race else .24
    sea_pose = sea('Race course blue' if race else 'Blue-green offshore breakers',
                   ((.002,.079,.14),(.009,.37,.36)) if race else ((.005,.065,.11),(.014,.245,.29)),
                   amplitude)
    coast(rng, airport=not race, race=race)
    markers = race_course() if race else []
    palettes = [
        ((.94,.061,.012),(.91,.47,.014),(.033,.042,.068),(.01,.41,.49)),
        ((.95,.62,.023),(.98,.85,.28),(.026,.11,.15),(.78,.15,.08)),
        ((.09,.56,.71),(.55,.89,.86),(.062,.088,.27),(.89,.52,.14)),
        ((.68,.046,.42),(.90,.33,.61),(.125,.06,.18),(.18,.58,.43)),
    ]
    racers = []
    lanes = ((0, 0, 47), (-3.5, 2.6, 45), (-6.8, 5.9, 50), (-10, 7.7, 48)) if race else (
        (0, 0, 53), (-4.2, 2.65, 48), (-7.6, 4.88, 51),
    )
    for i, (dx, dy, distance) in enumerate(lanes):
        rider = sailboard('Lead windsurfer' if i == 0 else f'Windsurfer {i}', palettes[i], rng)
        wake_pose = wake('Granular spray and planing wake', rng, 1450 if i == 0 else 690,
                         1.25 if i == 0 else .83, amplitude)

        def path(t, dx=dx, dy=dy, distance=distance, i=i):
            prominence = sin(t*pi)
            return (dx + distance*(t-.5) + .70*prominence*sin(t*5.4+i),
                    dy - (2.7 if race else 1.75)*t + .54*sin(t*5.25+i*.30))

        racers.append((rider, wake_pose, path))
    camera = lens('Tracking lens above the breakers', 35 if race else 33)
    approach = None if race else commuter_plane()

    def pose(q):
        sea_pose(q)
        for i, (rider, wake_pose, path) in enumerate(racers):
            x, y = path(q)
            next_x, next_y = path(q+.004)
            elevation = swell(x, y, q, amplitude)
            rider.location = (x, y, elevation+.053)
            rider.rotation_euler = (-.16+.11*sin(q*21+i), -.12+.103*sin(q*28+i*.76),
                                    atan2(next_y-y, next_x-x))
            wake_pose(q, path)
        x, y = racers[0][2](q)
        if race:
            close = min(1., q/.55)
            close = close*close*(3-2*close)
            camera.data.lens = 34+4*close
            point_camera(camera, (x+10.3-8.4*close+2.3*q, y-23.0+12.3*close, 12.4-9.0*close),
                         (x-4.6+2.5*close, y+4.2-2.2*close, 1.23), .018-.080*close)
        else:
            assert approach is not None
            approach(q)
            release = max(0., (q-.32)/.68)
            lag = 26.4*release*release
            camera.data.lens = 33-4.7*release
            point_camera(camera, (x+3.12-2.2*q-lag, y-5.75-6.4*release, 1.47+.93*release),
                         (x-1.48+1.36*q, y+.93-.54*release, 1.46), -.061+.08*q)
        for i, (buoy, pennant) in enumerate(markers):
            x, y = buoy.location[:2]
            buoy.location.z = swell(x, y, q, amplitude)
            buoy.rotation_euler = (.08*sin(q*20+i), .12*cos(q*17+i), .03*sin(q*13+i))
            pennant.rotation_euler.z = .21*sin(q*37+i)

    pose(0)
    return pose


def mangroves(rng):
    bark, _ = material('Silt-darkened mangrove bark', (.17,.111,.052), .82)
    noise_input(bark,5,[(.23,(.062,.055,.039)),(.82,(.27,.183,.091))],.065,(1,1,.31))
    leaves = [material(name,color,.43)[0] for name,color in [
        ('Emerald mangrove foliage',(.054,.18,.049)),('Fresh mangrove foliage',(.19,.33,.044)),
        ('Gold-edged mangrove foliage',(.36,.41,.069))]]
    bank, _ = material('Lagoon bed and silt bank', (.39,.37,.15), .78)
    noise_input(bank, 2.45, [(.22,(.145,.163,.075)),(.77,(.55,.49,.24))], .15)
    nodes = bank.node_tree.nodes
    link = bank.node_tree.links.new
    cells = nodes.new('ShaderNodeTexVoronoi')
    cells.feature = 'DISTANCE_TO_EDGE'
    cells.inputs['Scale'].default_value = 4.8
    tex = next(node for node in nodes if node.type == 'TEX_COORD')
    link(tex.outputs['Object'],cells.inputs[0])
    sparkles = nodes.new('ShaderNodeValToRGB')
    sparkles.color_ramp.elements[0].color = (.15,.33,.18,1)
    sparkles.color_ramp.elements[1].color = (0,0,0,1)
    sparkles.color_ramp.elements[1].position = .068
    link(cells.outputs['Distance'],sparkles.inputs[0])
    link(sparkles.outputs[0],nodes.get('Principled BSDF').inputs['Emission Color'])
    split = nodes.new('ShaderNodeSeparateXYZ')
    depth = nodes.new('ShaderNodeMapRange')
    depth.inputs['From Min'].default_value = -.82
    depth.inputs['From Max'].default_value = .13
    depth.inputs['To Min'].default_value = 1.6
    depth.inputs['To Max'].default_value = 0
    link(tex.outputs['Object'],split.inputs[0])
    link(split.outputs['Z'],depth.inputs[0])
    link(depth.outputs[0],nodes.get('Principled BSDF').inputs['Emission Strength'])

    def ground(x,y):
        edge = 3.65+.92*sin(y*.78)+.14*y
        return max(-1.6,-.51+(x-edge)*.38) + .10*sin(x*1.42)*sin(y*.55)

    grid('Shallow sandbar under mangroves',88,95,lambda u,v:((x:=-24+49*u),(y:=-9+43*v),ground(x,y)),[bank])
    grid('Opposite estuary bank',89,53,lambda u,v:((x:=-47+95*u),(y:=18+43*v),
                                                 -.18+min(y-18,7)*.33+.36*sin(x*.35+y*.19)),[bank])
    reactive = []
    tree_positions = [(3.9,2.1,2.8),(3.6,6.5,3.2),(5.2,10.3,3.7),(6.9,13,2.9),
                      (4.8,15,3.5),(8,6,3.8),(2.6,10,2.7)]
    tree_positions += [(rng.uniform(-29,26),rng.uniform(19.5,25),rng.uniform(2.3,4.5)) for _ in range(54)]
    for x,y,height in tree_positions:
        z = ground(x,y) if y < 19 else .4
        base = Vector((x,y,z-.16))
        top = base + Vector((rng.uniform(-.55,.4),rng.uniform(-.63,.46),height))
        tube('Mangrove trunk',[base,base.lerp(top,.48),top],[.12,.083,.04],bark,8)
        for j in range(rng.randrange(5,8)):
            angle = tau*j/6+rng.uniform(0,.9)
            reach = rng.uniform(.45,1.6)
            tipx,tipy = x+reach*cos(angle),y+reach*sin(angle)
            tip = Vector((tipx,tipy,ground(tipx,tipy) if y<19 else .21))
            knee = tip.lerp(base,.37)+Vector((0,0,.49+reach*.1))
            tube('Arching exposed mangrove root',[base.lerp(top,.42),knee,tip],[.073,.050,.024],bark,6)
        for j in range(6):
            angle = j*tau/6+rng.uniform(0,.55)
            reach = rng.uniform(.66,1.45)
            midpoint = top+Vector((reach*cos(angle),reach*sin(angle),rng.uniform(-.31,.5)))
            tube('Forked mangrove branch',[base.lerp(top,.69),top.lerp(midpoint,.5),midpoint],
                 [.043,.03,.013],bark,5)
            if y > 19:
                sphere('Distant mangrove crown',midpoint,(1.29,1.08,.69),leaves[j%2])
                continue
            vertices, faces, indices = [],[],[]
            for _ in range(27):
                leaf_yaw = rng.uniform(0,tau)
                spread = Vector((rng.uniform(-.59,.59),rng.uniform(-.57,.57),rng.uniform(-.41,.45)))
                ax = Vector((cos(leaf_yaw),sin(leaf_yaw),rng.uniform(-.39,.39)))*rng.uniform(.12,.31)
                side = Vector((-ax.y,ax.x,0))*.42
                k = len(vertices)
                vertices.extend((spread-ax,spread+side,spread+Vector((0,0,.06)),spread-side,spread+ax))
                faces.extend(((k,k+1,k+2),(k,k+2,k+3),(k+1,k+4,k+2),(k+2,k+4,k+3)))
                indices.extend([rng.randrange(3)]*4)
            crown = mesh('Backlit mangrove leaves',vertices,faces,leaves,indices,True)
            crown.location = midpoint
            reactive.append(crown)
    return reactive


def reeds(rng):
    rush, shader = material('Bright wetland sedges', (.18,.34,.031), .5)
    shader.inputs['Subsurface Weight'].default_value = .11
    gold, _ = material('Golden reeds', (.31,.36,.079), .62)
    seed, _ = material('Brown seed heads', (.16,.089,.027), .8)
    bunches = []
    for x,y,amount,scale in [(-2.55,0,19,.92),(-1.65,2,16,.7),(2.55,.30,25,1.25),
                             (1.72,2.12,14,.91),(2.3,4.1,18,1.09),(3.0,6.8,22,1.04),
                             (1.9,9.2,18,.84),(-2.2,7.1,11,.58)]:
        vertices,faces,indices = [],[],[]
        root = empty('Wind-touched sedge cluster')
        root.location = (x,y,-.05)
        for j in range(amount):
            dx,dy = rng.uniform(-.39,.39),rng.uniform(-.43,.43)
            yaw = rng.uniform(0,tau)
            length = rng.uniform(.48,1.41)*scale
            direction = Vector((cos(yaw),sin(yaw),0))
            width = rng.uniform(.018,.058)
            bend = rng.uniform(.29,.89)
            for i in range(10):
                t=i/9
                mid = Vector((dx,dy,length*(t-.16*t**5)))+direction*(bend*t*t)
                side = Vector((-direction.y,direction.x,0)) * width * (1-t*.98)
                k = len(vertices)
                vertices.extend((mid-side,mid+side))
                if i:
                    faces.append((k-2,k-1,k+1,k))
                    indices.append(j%2)
            if j%5==0:
                tube('Sedge seed spike',[mid-direction*.041,mid+Vector((0,0,.127))],
                     [.028,.010],seed,6,root)
        obj = mesh('Tapered golden sedges',vertices,faces,[rush,gold],indices,True)
        obj.parent = root
        bunches.append(root)
    root = empty('Resting reed')
    root.location = (.84,.20,-.07)
    tube('Bent perch',[(-.19,.07,0),(-.12,.047,.52),(-.04,.023,.77),(0,0,1.03)],
         [.023,.017,.013,.006],rush,7,root)
    return bunches, root


def dragonfly():
    cyan, shader = material('Iridescent blue dragonfly abdomen',(.015,.28,.30),.245,.41)
    shader.inputs['Coat Weight'].default_value = .45
    bronze, _ = material('Satin bronze thorax',(.15,.16,.042),.31,.28)
    joints, _ = material('Dark articulated insect legs',(.033,.045,.022),.44)
    eye, eye_shader = material('Jade compound eyes',(.051,.34,.19),.245,.29)
    eye_shader.inputs['Coat Weight'].default_value = .5
    noise_input(eye,32,[(.24,(.022,.16,.10)),(.74,(.15,.49,.21))],.014)
    wing, wing_shader = material('Transparent iridescent wing membrane',(.36,.57,.61),.23,.15)
    wing_shader.inputs['Alpha'].default_value = .39
    wing_shader.inputs['Transmission Weight'].default_value = .48
    wing_shader.inputs['IOR'].default_value = 1.42
    wing_shader.inputs['Coat Weight'].default_value = .55
    vein, _ = material('Fine metallic wing veins',(.19,.20,.097),.48,.19)
    stigma, _ = material('Amber wing stigma',(.26,.123,.018),.38)
    body = empty('Blue dragonfly')
    sphere('Dragonfly thorax',(0,0,0),(.134,.074,.074),bronze,body)
    sphere('Dragonfly head',(.138,0,.011),(.063,.062,.055),bronze,body)
    for s in (-1,1):
        sphere('Bulging compound eye',(.144,s*.042,.035),(.055,.044,.050),eye,body)
        tube('Short antenna',[(.163,s*.018,.065),(.201,s*.030,.092),(.215,s*.034,.094)],
             [.003,.002,.001],joints,5,body)
        for j in range(3):
            x=.073-j*.064
            tube('Jointed dragonfly leg',[(x,s*.038,-.028),(x+.023,s*.095,-.076),
                 (x+.078,s*.063,-.119),(x+.094,s*.051,-.124)],[.006,.004,.003,.002],joints,5,body)
    for j in range(10):
        radius=.042*(1-j*.069)
        x=-.085-j*.041
        sphere('Segmented blue abdomen',(x,0,.012+.003*j),(.034,radius,radius*.88),cyan,body)
        tube('Abdomen division',[(x-.018,0,.012+.003*j),(x-.023,0,.012+.003*j)],
             [radius*.91,radius*.87],joints,9,body)
    wings = []
    for side in (-1,1):
        for rear in (False,True):
            pivot = empty('Independently hinged wing')
            pivot.parent = body
            pivot.location = ((-.045 if rear else .047),side*.036,.043)
            wings.append((pivot,side,rear))
            reach = .68 if rear else .75
            leading = [(0,0),(.027,.17),(.045,.45),(.034,.67),(-.007,.75)]
            trailing = [(0,0),(-.102,.18),(-.127,.43),(-.081,.64),(-.007,.75)]
            sweep = -.22 if rear else .02

            def xy(p, *, reach=reach, side=side, sweep=sweep):
                return (p[0]+sweep*p[1],side*p[1]*reach/.75,.022*sin(p[1]*3.3))

            vertices = [xy(p) for p in leading+list(reversed(trailing[1:-1]))]
            panel = mesh('Dragonfly wing membrane',vertices,[tuple(range(len(vertices)))],[wing])
            panel.parent = pivot
            for points in (leading,trailing,[(0,0),(-.037,.23),(-.039,.47),(-.007,.75)],
                           [(0,0),(-.071,.25),(-.072,.49),(-.007,.75)]):
                tube('Wing longitudinal vein',[xy(p) for p in points],[.0048]+[.0021]*(len(points)-1),
                     vein,4,pivot)
            for i in range(13):
                a = i/14
                t = .12+a*.61
                breadth = sin((t/.75)**.7*pi)
                tube('Fine cross vein',[xy((.04*breadth,t)),xy((-.048*breadth,t+.019)),
                      xy((-.121*breadth,t+.005))],[.0012,.0015,.001],vein,4,pivot)
            bx,by,bz = xy((.005,.665))
            mark = sphere('Wing stigma',(bx,by,bz+.001),(.014,.037,.003),stigma,pivot)
            mark.rotation_euler.z = -.17*side
    return body,wings


def dragonfly_shot():
    rng = Random(417)
    sky = coastal_lighting(bpy.context.scene)
    sky.inputs[1].default_value = .70
    amplitude = .035
    sea_pose = sea('Sheltered mangrove water',((.012,.083,.059),(.044,.30,.178)),amplitude,True)
    canopy = mangroves(rng)
    clusters, _perch = reeds(rng)
    insect,wings = dragonfly()
    ripples, shader = material('Light on the pond ripples',(.35,.66,.36),.31,.22)
    shader.inputs['Alpha'].default_value = .38
    ring = mesh('Ripples from a minnow at the surface',[(0,0,0)]*192,
                [(j*2,j*2+1,(j*2+3)%192,(j*2+2)%192) for j in range(96)],[ripples],smooth=True)
    camera = lens('Mangrove macro tracking lens',53)
    camera.data.dof.use_dof = True
    camera.data.dof.focus_object = insect
    camera.data.dof.aperture_fstop = 5.6

    def pose(q):
        sea_pose(q)
        for i, crown in enumerate(canopy):
            crown.rotation_euler = (.040*cos(q*8.1+i*.47),.044*sin(q*8.3+i*.38),0)
        for i, bunch in enumerate(clusters):
            bunch.rotation_euler = (.076*sin(q*7.4+i),.11*cos(q*7+i*.83),0)
        x = -.69+1.54*q+.18*sin(q*3*pi)*(1-q)
        y = .69-.49*q+.25*sin(q*pi)
        z = 1.06+.32*sin(q*pi)+.079*cos(q*16)*(1-q)
        land = max(0,min(1,(q-.65)/.35))
        land = land*land*(3-2*land)
        target = Vector((x,y,z)).lerp(Vector((.84,.20,1.081)),land)
        insect.location = target
        insect.rotation_euler = (.085*sin(q*17)*(1-land),-.071*cos(q*12)*(1-land),.25-.47*q)
        for pivot,side,rear in wings:
            swing = (.21+.58*sin(q*2*pi*33+(1.4 if rear else 0)))*(1-land)
            pivot.rotation_euler = (side*swing,.15*sin(q*26)*(1-land),side*.16*land)
        for j in range(96):
            angle = tau*j/96
            age = (q*.83+.16)%1
            for i in range(2):
                radius = .085+age*.81+i*.021*(1-age)
                rx = -.54+radius*cos(angle)
                ry = 1.32+radius*sin(angle)
                ring.data.vertices[j*2+i].co = rx,ry,swell(rx,ry,q,amplitude)+.009
        ring.data.update()
        camera_position = (-1.24+1.16*q, -2.77+.63*q,1.72-.14*q)
        point_camera(camera,camera_position,target+Vector((.07-.12*q,.13,-.16+.11*q)),.037-.055*q)

    pose(0)
    return pose


def setup(name):
    """Build a named take and return a callable that poses it at normalized time."""
    if name in {'absurfer','surfwm'}:
        return surfing(name)
    if name == 'aboeko':
        return dragonfly_shot()
    raise ValueError(name)
