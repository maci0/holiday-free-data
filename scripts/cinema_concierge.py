"""Stage the guest registry, travel correspondence and island crown cutaways."""

from math import cos, pi, sin
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector


def material(name, rgb, roughness=.48, metal=0, glow=0, grain=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    for key, value in (
        ("Base Color", (*rgb, 1)), ("Roughness", roughness), ("Metallic", metal),
        ("Emission Color", (*rgb, 1)), ("Emission Strength", glow),
    ):
        shader.inputs[key].default_value = value
    if grain:
        coords = tree.nodes.new("ShaderNodeTexCoord")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = grain
        noise.inputs["Detail"].default_value = 4
        tree.links.new(coords.outputs["Object"], noise.inputs["Vector"])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*(channel * .52 for channel in rgb), 1)
        ramp.color_ramp.elements[1].color = (*(channel * 1.32 for channel in rgb), 1)
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .22
        bump.inputs["Distance"].default_value = .025
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def empty(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def mesh(name, vertices, faces, mat, parent=None, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    data.materials.append(mat)
    for face in data.polygons:
        face.use_smooth = smooth
    return obj


def box(name, at, dimensions, mat, parent=None, bevel=.018):
    x, y, z = (edge / 2 for edge in dimensions)
    obj = mesh(name, [(-x,-y,-z), (x,-y,-z), (x,y,-z), (-x,y,-z),
                      (-x,-y,z), (x,-y,z), (x,y,z), (-x,y,z)],
               [(3,2,1,0), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7), (4,5,6,7)],
               mat, parent)
    obj.location = at
    if bevel:
        modifier = obj.modifiers.new("Rolled edge", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def lathe(name, at, profile, mat, parent=None, sides=72):
    vertices = [(radius*cos(2*pi*i/sides), radius*sin(2*pi*i/sides), z)
                for radius, z in profile for i in range(sides)]
    faces = [(j*sides+i, j*sides+(i+1)%sides, (j+1)*sides+(i+1)%sides, (j+1)*sides+i)
             for j in range(len(profile)-1) for i in range(sides)]
    obj = mesh(name, vertices, faces, mat, parent, True)
    obj.location = at
    return obj


def stroke(name, coords, radius, mat, parent=None):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 2
    data.materials.append(mat)
    spline = data.splines.new("POLY")
    spline.points.add(len(coords)-1)
    for point, coord in zip(spline.points, coords, strict=True):
        point.co = (*coord, 1)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def chain(name, at, radius, thickness, mat, parent, plane="xy"):
    points = []
    for index in range(65):
        angle = 2*pi*index/64
        u, v = radius*cos(angle), radius*sin(angle)
        points.append((at[0]+u, at[1]+v, at[2]) if plane == "xy" else (at[0]+u, at[1], at[2]+v))
    return stroke(name, points, thickness, mat, parent)


def label(text, at, size, mat, parent, script=False):
    data = bpy.data.curves.new(text, "FONT")
    data.body = text
    data.size = size
    data.resolution_u = 5
    path = Path("/usr/share/fonts/noto/NotoSerif-Italic.ttf")
    if script and path.exists():
        data.font = bpy.data.fonts.load(str(path), check_existing=True)
    data.materials.append(mat)
    obj = bpy.data.objects.new(text, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = at
    return obj


def light(name, at, target, power, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = power
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    point(obj, at, target)
    return obj


def point(obj, at, target):
    obj.location = at
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def smooth(q):
    q = max(0, min(q, 1))
    return q*q*(3-2*q)


def desk(mats):
    wood, gold, ink = mats["wood"], mats["gold"], mats["ink"]
    box("Oiled walnut counter", (0, 0, -.38), (13, 9, .75), wood, bevel=.15)
    box("Bottle-green writing leather", (0, -.06, .015), (7.40, 5.25, .055), mats["leather"], bevel=.15)
    for width, height in ((7.22, 5.07), (7.11, 4.96)):
        stroke("Gilt edge", [(-width/2,-height/2,.047), (width/2,-height/2,.047),
                            (width/2,height/2,.047), (-width/2,height/2,.047), (-width/2,-height/2,.047)],
               .009, gold)
    for x in (-3.43, 3.43):
        for y in (-2.4, 2.4):
            chain("Corner rosette", (x, y, .050), .048, .008, gold, None)
    box("Window surround", (0, 4.5, 1.2), (14, .2, 2.4), ink)
    light("Amber reading light", (-3.3, -1.8, 5.1), (0, 0, 0), 590, (1, .78, .52), 3.25)
    light("Cool window fill", (1.8, 4, 4.8), (0, 0, .2), 690, (.59, .78, 1), 4.5)
    light("Soft brass reflection", (3.7, -3.4, 2.1), (0, 0, .2), 100, (1, .87, .7), 2.5)


def fountain_pen(at, parent, mats):
    barrel = empty("Fountain pen", parent)
    barrel.location = at
    profile = [(0, -.77), (.05, -.70), (.081, -.41), (.082, .55), (.068, .69), (0, .74)]
    lathe("Black lacquer barrel", (0,0,0), profile, mats["ink"], barrel, 36)
    for z in (-.40, .29, .58):
        lathe("Pen collar", (0,0,z), [(.078,-.014), (.088,-.01), (.088,.01), (.078,.018)], mats["gold"], barrel, 36)
    lathe("Gold pen nib", (0,0,-.74), [(.008,-.17), (.032,-.08), (.049, .03)], mats["gold"], barrel, 24)
    stroke("Pocket clip", [(0,-.079,.58), (0,-.104,.5), (0,-.098,.31), (0,-.083,.26)], .011, mats["gold"], barrel)
    barrel.rotation_euler = (pi/2, 0, -.46)
    return barrel


def register(mats, camera):
    desk(mats)
    ivory, ink, gold = mats["paper"], mats["ink"], mats["gold"]
    root = empty("Guest register")
    root.location = (-.56, .07, .071)
    root.rotation_euler.z = -.115
    box("Morocco leather cover", (0,0,.036), (3.59,2.75,.11), mats["red"], root, .08)
    box("Cloth spine", (0,0,.095), (.18,2.72,.11), mats["red"], root, .045)

    for sign in (-1, 1):
        for i in range(16):
            box("Deckled paper layer", (sign*.86,0,.088+i*.0105),
                (1.63+i*.002,2.55+i*.003,.012), mats["paper_edge"] if i % 4 == 0 else ivory, root, .008)

    def page(name, parent, sign, z, heading, names):
        obj = empty(name, parent)
        obj.location.z = z
        end = 1.68*sign
        mesh(name, [(0,-1.29,0), (end,-1.29,0), (end,1.29,0), (0,1.29,0)],
             [(0,1,2,3)] if sign == 1 else [(3,2,1,0)], ivory, obj)
        left = -1.53 if sign == -1 else .15
        right = left + 1.38
        label(heading, (left, .86, .014), .136, ink, obj, True)
        for index in range(6):
            y = .61 - index*.278
            stroke("Ledger rule", [(left,y,.008), (right,y,.008)], .0025, mats["rule"], obj)
            if index < len(names):
                signature = label(names[index], (left+.018,y+.025,.016), .113, mats["blue"], obj, True)
                signature.rotation_euler.z = .024 * (-1)**index
                flourish = [(left+.05+t*(.40+index*.025), y+.012+.024*sin(t*pi*1.4), .019)
                            for t in (i/20 for i in range(21))]
                stroke("Fountain pen flourish", flourish, .0026, mats["blue"], obj)
                label(f"{12+index} VI", (right-.29,y+.034,.017), .069, mats["rule"], obj)
        stroke("Ledger margin", [(right-.36,-1.03,.008), (right-.36,.73,.008)], .0025, mats["rule"], obj)
        return obj

    page("Signed register", root, -1, .263, "Guest Register", ("C. Duval", "M. Tanaka", "L. Mendes", "S. Nasir", "A. Bennett"))
    page("Fresh register", root, 1, .265, "June · Arrivals", ("E. Varga", "G. Marino", "I. Larsen"))
    leaves = [
        page("Turning leaf", root, 1, .283 + .013*index, "June · Arrivals",
             ("A. Benoit", "J. van der Meer", "C. Iliev", "D. Okoro"))
        for index in range(2)
    ]
    for leaf in leaves:
        verso = page("Signed reverse", leaf, -1, -.014, "Visitor signatures",
                     ("N. Fernandes", "A. Lemaire", "B. Lindholm", "Y. Araki"))
        verso.rotation_euler.y = pi
    bell = empty("Reception bell")
    bell.location = (2.14, .82, .068)
    lathe("Bell foot", (0,0,0),
          [(.001,0),(.57,0),(.60,.035),(.59,.075),(.52,.095),(.50,.13),(.001,.13)], mats["ink"], bell)
    profile = [(.49, .123), (.52,.154), (.491,.18)]
    profile += [(.49*cos(pi/2*i/24), .18+.445*sin(pi/2*i/24)) for i in range(1,24)]
    profile += [(.001,.626)]
    dome = lathe("Turned brass dome", (0,0,0), profile, gold, bell)
    striker = empty("Spring-mounted plunger", bell)
    lathe("Plunger and cap", (0,0,0),
          [(.056,.618),(.054,.716),(.121,.719),(.129,.752),(.101,.778),(.001,.778)], gold, striker, 44)
    chain("Turned bell rim", (0,0,.171), .501, .017, gold, dome)

    keys = empty("Hotel keys")
    keys.location = (1.94,-.93,.086)
    chain("Key ring", (0,0,.02), .15, .018, gold, keys)
    for i, angle in enumerate((-.71,.24,1.02)):
        key = empty("Stamped brass key", keys)
        key.rotation_euler.z = angle
        chain("Oval bow", (.16,0,0), .074, .019, gold, key)
        box("Key blade", (.43,0,0), (.45,.061,.032), gold, key, .011)
        for x in (.52,.63):
            box("Key bit", (x,-.043,0), (.048,.076,.027), gold, key, .007)
    fob = box("Enamel room fob", (-.22,.08,.013), (.34,.19,.053), mats["red"], keys, .035)
    fob.rotation_euler.z = -.34
    label("18", (-.303,.047,.044), .095, gold, keys)
    fountain_pen((1.06,-1.68,.129), root, mats)
    camera.data.lens = 47

    def pose(q):
        point(camera, (2.72-3.73*q, -4.84+1.15*q, 5.12+1.22*q), (.29-.22*q, .09, .20))
        for index, leaf in enumerate(leaves):
            phase = smooth((q- .13 - (1-index)*.23) / .40)
            leaf.rotation_euler.y = -pi*phase + .08*sin(52*q)*sin(pi*phase)
            leaf.rotation_euler.x = .10*sin(18*q+index)*sin(pi*phase)
            leaf.location.z = .294 + .007*index + .013*sin(pi*phase)
        struck = max(0, q-.56)
        vibration = sin(168*struck)*max(0, 1-4.8*struck)**3
        striker.location.z = -.075*max(0, 1-abs(q-.58)*31) + .014*vibration
        dome.rotation_euler.y = .025*vibration
        keys.rotation_euler.z = .06*vibration

    return pose


def postcard(title, style, parent, mats):
    white, ink = mats["paper"], mats["ink"]
    box("Postcard stock", (0,0,.013), (2.81,1.86,.029), white, parent, .043)
    colors = {
        "PARIS": ((.12,.40,.53), (.88,.359,.138), (.040,.086,.15)),
        "GIZA": ((.08,.39,.52), (.81,.38,.096), (.32,.097,.032)),
        "NEW YORK": ((.64,.245,.17), (.90,.48,.21), (.022,.205,.20)),
        "HOLIDAY ISLAND": ((.09,.48,.50), (.90,.58,.23), (.035,.22,.16)),
    }
    sky, sunset, silhouette = [material(title, color, .72) for color in colors[title]]

    def shape(name, points, mat, order=0):
        return mesh(name, [(x,y,.034+order*.002) for x,y in points], [tuple(range(len(points)))], mat, parent)

    shape("Chromolithograph sky", [(-1.29,-.61),(1.29,-.61),(1.29,.82),(-1.29,.82)], sky)
    shape("Setting sun", [(.54+.275*cos(i*pi/24), .36+.275*sin(i*pi/24)) for i in range(48)], sunset, 1)
    shape("Distant coast", [(-1.29,-.49),(-.63,-.32),(-.20,-.51),(.24,-.28),(.59,-.36),
                            (1.29,-.26),(1.29,-.61),(-1.29,-.61)], silhouette, 2)
    for x, y, width in ((-.94,.45,.23), (-.50,.28,.26), (.85,.55,.24)):
        shape("Ink cloud", [(x,y),(x+width*.28,y+.047),(x+width*.72,y+.055),
                            (x+width,y+.009),(x+width*.82,y-.013),(x+width*.12,y-.016)], white, 2)
    if style == 0:
        shape("Eiffel Tower profile", [(-.64,-.55),(-.26,-.08),(-.10,.31),(-.025,.70),(.011,.80),
                                      (.05,.72),(.112,.28),(.27,-.11),(.65,-.55),(.32,-.55),(.19,-.36),
                                      (.02,-.31),(-.17,-.36),(-.32,-.55)], silhouette, 3)
        for height, half in ((-.55,.29),(-.48,.20),(.15,.075)):
            for side in (-1,1):
                stroke("Eiffel lattice strut", [(side*half,height,.043),
                       (-side*half*.65,height+.12,.043)], .007, sky, parent)
        for y, half in ((-.09,.29),(.12,.20),(.34,.125)):
            shape("Lattice crossbeam", [(-half,y),(half,y),(half,y+.022),(-half,y+.022)], sunset, 4)
    elif style == 1:
        for x, y, width, height in ((.57,-.48,.63,.69),(-.52,-.52,.77,1.12)):
            shape("Pyramid face", [(x-width,y),(x+width,y),(x,y+height)], sunset, 3)
            shape("Pyramid shadow", [(x-.1,y),(x+width,y),(x,y+height)], silhouette, 4)
    elif style == 2:
        shape("Liberty pedestal", [(-.37,-.54),(.26,-.54),(.23,-.19),(-.29,-.19)], silhouette, 3)
        shape("Liberty silhouette", [(-.20,-.20),(.17,-.20),(.14,.28),(.028,.40),(.11,.52),(-.03,.58),
                                    (-.18,.38),(-.30,.68),(-.39,.71),(-.36,.48),(-.25,.12)], silhouette, 3)
        shape("Torch flame", [(-.4,.68),(-.29,.68),(-.34,.79),(-.42,.73)], sunset, 4)
        for x in (-.12,-.049,.022,.09):
            shape("Crown ray", [(x,.52),(x+.013,.66),(x+.029,.52)], silhouette, 4)
    else:
        shape("Lighthouse", [(-.27,-.42),(.03,-.42),(-.025,.35),(-.22,.35)], white, 3)
        shape("Beacon cap", [(-.31,.37),(.07,.37),(-.11,.51)], silhouette, 4)
        shape("Beacon glazing", [(-.22,.27),(-.023,.27),(-.023,.37),(-.22,.37)], sunset, 4)
        shape("Harbor palm", [(-.87,-.49),(-.79,.12),(-1.08,-.03),(-.99,.19),(-.74,.24),
                              (-.43,.12),(-.69,.10),(-.82,-.50)], silhouette, 3)
    for shift in (0, .07, .14):
        stroke("Foreground ink hatch", [(x, -.576+shift*.55+.013*sin(x*12+shift*14), .046)
               for x in (-1.23+index*.029 for index in range(84))], .005, sunset if style != 1 else sky, parent)
    label(title, (-1.24,-.80,.036), .115, ink, parent)
    label("CARTE POSTALE", (.40,-.78,.037), .072, ink, parent, True)


def correspondence(mats, camera):
    desk(mats)
    ivory, rule = mats["paper"], mats["rule"]
    envelopes = []
    for index in range(3):
        wrapper = empty("Stamped envelope")
        wrapper.location = (-.23+index*.43, .46+index*.25, .054+index*.053)
        wrapper.rotation_euler.z = .21-index*.10
        envelopes.append((wrapper, Vector(wrapper.location)))
        box("Envelope", (0,0,.023), (3.25,2.12,.061), ivory, wrapper, .04)
        stroke("Sealed fold", [(-1.54,.93,.058), (0,-.16,.058), (1.54,.93,.058)], .007, rule, wrapper)
        stroke("Folded corners", [(-1.57,-.96,.058), (-.49,.14,.058), (.48,.14,.058), (1.56,-.96,.058)],
               .005, rule, wrapper)
        lathe("Wax medallion", (0,-.12,.056), [(.001,0),(.16,0),(.177,.015),(.165,.037),(.001,.037)],
                     mats["red"], wrapper, 36)
        chain("Stamped wax rim", (0,-.12,.093), .11, .006, mats["gold"], wrapper)
        label("H", (-.042,-.16,.098), .12, mats["gold"], wrapper)
        box("Postage stamp", (1.16,.69,.06), (.39,.43,.018), mats["blue"], wrapper, .016)
        label("25", (1.065,.61,.078), .13, ivory, wrapper)
        for y in (-1.01, 1.01):
            for stripe in range(15):
                x = -1.47 + .2*stripe
                stroke("Air mail edging", [(x,y-.019,.059), (x+.090,y+.021,.059)],
                       .008, mats["red"] if stripe % 2 else mats["blue"], wrapper)
    cards = []
    for index, title in enumerate(("HOLIDAY ISLAND", "PARIS", "GIZA", "NEW YORK")):
        obj = empty(title)
        postcard(title, (3,0,1,2)[index], obj, mats)
        cards.append(obj)
    fountain_pen((2.72,-1.25,.126), None, mats)
    lathe("Inkwell foot", (-2.72,.87,.06),
          [(.001,0),(.35,0),(.365,.043),(.29,.09),(.285,.30),(.21,.37),(.20,.49),(.001,.49)],
          mats["blue"], sides=8)
    lathe("Inkwell cap", (-2.72,.87,.54), [(.20,0),(.22,.016),(.22,.08),(.18,.11),(.001,.11)], mats["gold"])
    camera.data.lens = 48
    destinations = ((-1.23,-.09,.173,-.35), (.48,.64,.218,.27), (.95,-.30,.265,.14), (-.16,-.73,.308,-.18))

    def pose(q):
        point(camera, (-2.54+4.4*q, -4.68+1.5*q, 6.04+1.17*q), (.04,.07,.17))
        for index, (envelope, base) in enumerate(envelopes):
            arrival = smooth((q + .50 - index*.19)/.53)
            envelope.location = base + Vector((-.6*(1-arrival),1.75*(1-arrival), .10*sin(pi*arrival)))
            envelope.rotation_euler.z = .21-index*.10 - .28*(1-arrival)
        for index, (card, (x,y,z,angle)) in enumerate(zip(cards, destinations, strict=True)):
            stage = smooth((q-index*.16+.18) / (.46 if index else .40))
            lift = sin(pi*stage)
            card.location = (x+(1-stage)*(4.5-index*.10), y+(1-stage)*(2-index*.14), z+.57*lift)
            card.rotation_euler = (.22*lift, -.31*lift, angle+1.25*(1-stage))

    return pose


def gemstone(name, at, radius, mat, parent, rotation=(0,0,0)):
    count = 10
    vertices = [(0,0,-.64*radius)] + [
        (rad*cos(2*pi*i/count + offset), rad*sin(2*pi*i/count + offset), z)
        for rad, z, offset in ((radius,0,0), (.68*radius,.42*radius,pi/count))
        for i in range(count)
    ]
    faces = []
    for i in range(count):
        nxt = (i+1) % count
        faces.extend(((0,nxt+1,i+1), (i+1,nxt+1,i+1+count), (nxt+1,nxt+1+count,i+1+count)))
    faces.append(tuple(range(count+1,len(vertices))))
    gem = mesh(name, vertices, faces, mat, parent)
    gem.location = at
    gem.rotation_euler = rotation
    return gem


def crown_scene(mats, camera):
    gold = mats["gold"]
    dark_blue = material("Midnight velvet", (.013,.037,.079), .81, grain=150)
    velvet = material("Garnet silk cushion", (.22,.008,.026), .60, grain=90)
    plinth = material("Veined blue limestone", (.09,.145,.20), .34, grain=3)
    brass = material("Dark antique gold", (.49,.247,.063), .32, .84)
    gems = [
        material("Cushion-cut ruby", (.58,.011,.025), .14, .48),
        material("Cushion-cut emerald", (.006,.35,.116), .13, .49),
        material("Cushion-cut sapphire", (.015,.135,.65), .12, .45),
        material("Rock crystal", (.68,.76,.80), .095, .52),
    ]
    box("Viewing dais", (0,0,-.30), (12,8,.35), dark_blue, bevel=.12)
    lathe("Stone plinth", (0,0,-.13),
          [(1.32,0),(1.45,.03),(1.49,.10),(1.43,.18),(1.32,.21),(1.26,.72),(1.39,.77),
           (1.44,.84),(1.42,.89),(.001,.89)], plinth)
    for z, radius in ((.066,1.48),(.73,1.40)):
        chain("Inlaid plinth rim", (0,0,z), radius, .015, brass, None)
    lathe("Velvet cushion", (0,0,.76),
          [(.001,0),(1.02,0),(1.12,.044),(1.17,.14),(1.09,.22),(.92,.27),(.001,.29)], velvet)
    chain("Laced cushion edge", (0,0,.875), 1.154, .025, gold, None)
    for index in range(48):
        a = index*2*pi/48
        for step in range(2):
            angle = a+step*.027
            stroke("Cushion embroidery", [(1.135*cos(angle-.030),1.135*sin(angle-.030),.883+step*.019),
                                         (1.145*cos(angle),1.145*sin(angle),.903+step*.012)], .006, brass)
    crown = empty("The Island Crown")
    crown.location.z = .99
    lathe("Raised crown band", (0,0,0),
          [(1.03,.06),(1.06,.082),(1.07,.14),(1.04,.18),(1.04,.39),(1.10,.45),(1.10,.50),
           (1.057,.52),(1.009,.46),(.994,.18),(.996,.06),(1.03,.06)], gold, crown, 96)
    lathe("Red silk cap", (0,0,0),
          [(.90,.39),(.98,.47),(1.01,.62),(.94,.80),(.78,1.00),(.56,1.14),(.31,1.22),(.001,1.27)],
          velvet, crown)
    for z, radius, width in ((.097,1.064,.024),(.16,1.059,.014),(.41,1.07,.019),(.472,1.101,.022)):
        chain("Rolled crown wire", (0,0,z), radius, width, brass, crown)
    for index in range(10):
        a = 2*pi*index/10
        base, high = 1.062, .95 if index % 2 else 1.13
        root = empty("Crown fleur", crown)
        root.location = (base*cos(a),base*sin(a),0)
        root.rotation_euler.z = a + pi/2
        coords = [
            (-.22,.48),(-.23,.66),(-.39,.78),(-.30,.88),(-.18,.84),(-.10,.71),(-.06,.75),
            (-.09,high-.02),(0,high+.23),(.09,high-.02),(.07,.75),(.12,.70),(.19,.84),
            (.30,.88),(.39,.78),(.23,.66),(.22,.48),
        ]
        obj = mesh("Pierced fleur face", [(x,-.10*(z-.48),z) for x,z in coords], [tuple(range(len(coords)))], gold, root)
        mod = obj.modifiers.new("Stamped brass", "SOLIDIFY")
        mod.thickness = .045
        mod = obj.modifiers.new("Polished bevel", "BEVEL")
        mod.width = .018
        mod.segments = 2
        stroke("Filigree edging", [(x,-.036-.10*(z-.48),z) for x,z in [*coords, coords[0]]], .014, brass, root)
        gemstone("Set band jewel", (0,-.048,.29), .153, gems[index % 3], root, (pi/2,0,0))
        gemstone("Cut fleur crystal", (0,-.102,.71), .079, gems[3], root, (pi/2,0,0))
        for x in (-.19,.19):
            gemstone("Band bead", (x,-.035,.29), .038, gems[3], root, (pi/2,0,0))
    for index in range(5):
        angle = index*2*pi/5
        points = [(1.01*cos(angle)*cos(t*pi/2),1.01*sin(angle)*cos(t*pi/2),.55+.98*sin(t*pi/2))
                  for t in (i/30 for i in range(31))]
        stroke("Raised rib", points, .051, gold, crown)
        for fraction in (.20,.40,.60,.75):
            i = round(fraction*30)
            x,y,z = points[i]
            gemstone("Rib seed pearl", (x*1.035,y*1.035,z+.034), .047, gems[3], crown)
    lathe("Orb and collet", (0,0,0),
          [(.11,1.48),(.17,1.56),(.17,1.68),(.112,1.78),(.001,1.81)], gold, crown)
    gemstone("Crown finial", (0,0,1.79), .122, gems[0], crown)
    chain("Orb equator", (0,0,1.62), .169, .013, brass, crown)

    sky = material("Indigo dusk", (.016,.028,.077), .88, glow=.45)
    sky_tree = sky.node_tree
    coords = sky_tree.nodes.new("ShaderNodeTexCoord")
    separate = sky_tree.nodes.new("ShaderNodeSeparateXYZ")
    twilight = sky_tree.nodes.new("ShaderNodeValToRGB")
    twilight.color_ramp.elements[0].position = .22
    twilight.color_ramp.elements[0].color = (.18,.055,.054,1)
    twilight.color_ramp.elements[1].position = .52
    twilight.color_ramp.elements[1].color = (.006,.010,.037,1)
    sky_tree.links.new(coords.outputs["Generated"], separate.inputs[0])
    sky_tree.links.new(separate.outputs["Z"], twilight.inputs[0])
    shader = sky_tree.nodes.get("Principled BSDF")
    sky_tree.links.new(twilight.outputs["Color"], shader.inputs["Base Color"])
    sky_tree.links.new(twilight.outputs["Color"], shader.inputs["Emission Color"])
    box("Dusk backdrop", (0,10,4), (37,.12,16), sky)
    silhouettes = material("Island horizon", (.008,.019,.034), .92)
    rand = Random(413)
    contour = [(-17,9.84,-4.0)]
    for i in range(70):
        x = -17 + i*.50
        z = .80 + .72*sin(x*.45+.2) + .23*sin(x*1.49) + rand.random()*.10
        contour.append((x,9.84,z))
    contour.append((17.5,9.84,-4.0))
    mesh("Island headlands", contour, [tuple(range(len(contour)))], silhouettes)
    stars = material("Evening stars", (.39,.49,.73), .75, glow=1.6)
    star_vertices = []
    for _ in range(55):
        x, z = rand.uniform(-9,9), rand.uniform(2.05,7.9)
        radius = rand.uniform(.007,.024)
        star_vertices.extend(((x-radius,9.7,z),(x,9.7,z+radius),
                              (x+radius,9.7,z),(x,9.7,z-radius)))
    mesh("Early evening stars", star_vertices,
         [tuple(range(i,i+4)) for i in range(0,len(star_vertices),4)], stars)
    firework_colors = ((1,.45,.055), (1,.068,.23), (.12,.66,.46))
    sparks = []
    for index, (x,y,z,radius,start,palette) in enumerate((
        (-3.4,5.4,2.71,1.20,-.22,0), (2.6,6.3,2.84,1.32,-.12,1),
        (-2.73,7.2,2.96,1.16,.16,2), (4.36,5.8,2.64,1.33,.32,0),
        (-4.14,4.9,2.56,1.44,.53,1), (2.60,7.5,2.79,1.39,.68,2),
    )):
        burst = empty("Firework burst")
        burst.location = (x,y,z)
        mat = material(f"Burst {index+1}", firework_colors[palette], .32, glow=4.5)
        for ray in range(36):
            a = 2*pi*ray/36 + rand.uniform(-.07,.07)
            b = rand.uniform(-1.1,1.1)
            reach = radius*rand.uniform(.46,1.05)
            vx, vy, vz = cos(a)*reach, b*.38*reach, sin(a)*reach
            points = [(vx*t,vy*t-.17*t*t,vz*t-.30*t*t) for t in (.44,.63,.81,1)]
            trail = stroke("Firework streamer", points, rand.uniform(.011,.021), mat, burst)
            for point_data, taper in zip(trail.data.splines[0].points, (.21,.45,.73,1), strict=True):
                point_data.radius = taper
            gemstone("Sparking tip", points[-1], rand.uniform(.020,.043), mat, burst)
        sparks.append((burst, start, .61 if index%2 else .58, mat))

    light("Warm spotlight", (-3.3,-3.8,6), (0,0,1.6), 765, (1,.75,.45), 2.2)
    light("Moonlit back edge", (2.0,3.0,5.4), (0,0,1.5), 1020, (.48,.68,1), 2.0)
    light("Soft foreground silver", (3.5,-4.1,3.5), (0,0,1.2), 230, (.85,.88,1), 3.2)
    flicker = light("Firework bounce", (-3.0,2.7,3.7), (0,0,1.7), 90, (1,.36,.27), 2.3)
    camera.data.lens = 52

    def pose(q):
        point(camera, (2.05-3.63*q, -7.9+1.16*q, 3.23-.45*q), (0, .04, 1.67))
        crown.rotation_euler.z = .19 + .36*q
        for burst, start, length, mat in sparks:
            age = (q-start)/length
            visible = 0 <= age <= 1
            burst.hide_render = not visible
            for spark in burst.children:
                spark.hide_render = not visible
            value = max(.01, .24 + 1.08*smooth(age) - .29*smooth((age-.77)/.23))
            burst.scale = (value,value,value)
            emission = mat.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
            emission.default_value = 5.8 * (1 - .88*smooth((age-.57)/.43))
        flicker.data.energy = 150 + 180*sin(pi*3*q+.6)**4

    return pose


def setup(name: str):
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Night ambient" if name == "abking" else "Warm room ambient")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.13,.20,.34,1) if name == "abking" else (.23,.25,.29,1)
    background.inputs["Strength"].default_value = .27 if name == "abking" else .32
    scene.cycles.glossy_bounces = max(scene.cycles.glossy_bounces, 4)
    data = bpy.data.cameras.new("Close-up camera")
    camera = bpy.data.objects.new("Close-up camera", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    mats = {
        "wood": material("Satin walnut", (.164,.067,.032), .38, grain=11),
        "leather": material("Green goatskin", (.032,.102,.066), .60, grain=135),
        "ink": material("Lampblack ink", (.018,.025,.027), .48),
        "blue": material("Prussian blue ink", (.024,.084,.143), .50),
        "rule": material("Faded copperplate rule", (.28,.141,.069), .63),
        "red": material("Carmine red leather", (.23,.023,.029), .41, grain=75),
        "gold": material("Hand-polished brass", (.79,.48,.16), .235, .81),
        "paper": material("Warm cotton paper", (.86,.74,.53), .74, grain=100),
        "paper_edge": material("Toned sheet edges", (.63,.44,.27), .71, grain=120),
    }
    return {"ableute": register, "abprwund": correspondence, "abking": crown_scene}[name](mats, camera)
