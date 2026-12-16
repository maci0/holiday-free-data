"""Build the resort closure, takeover and investigation inserts."""

from math import cos, exp, pi, sin
from random import Random

import bpy
from mathutils import Vector


def setup(name: str):
    scene = bpy.context.scene
    rng = Random(763)
    scene.cycles.max_bounces = max(7, scene.cycles.max_bounces)
    scene.cycles.transmission_bounces = max(6, scene.cycles.transmission_bounces)

    def material(label, color, roughness=.42, metal=0, glow=0):
        mat = bpy.data.materials.new(label)
        mat.diffuse_color = (*color, 1)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        for key, value in {
            "Base Color": (*color, 1), "Roughness": roughness, "Metallic": metal,
            "Emission Color": (*color, 1), "Emission Strength": glow,
        }.items():
            bsdf.inputs[key].default_value = value
        return mat

    def grain(mat, colors, scale, strength, distance, stretch=None):
        tree = mat.node_tree
        coord = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        if stretch:
            mapping = tree.nodes.new("ShaderNodeVectorMath")
            mapping.operation = "MULTIPLY"
            tree.links.new(coord, mapping.inputs[0])
            mapping.inputs[1].default_value = stretch
            coord = mapping.outputs["Vector"]
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3
        tree.links.new(coord, noise.inputs["Vector"])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        for element, color in zip(ramp.color_ramp.elements, colors):
            element.color = (*color, 1)
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        bsdf = tree.nodes.get("Principled BSDF")
        tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        return tree, bsdf, coord, bump

    def mesh(label, verts, faces, mat):
        data = bpy.data.meshes.new(label)
        data.from_pydata(verts, [], faces)
        data.update()
        obj = bpy.data.objects.new(label, data)
        scene.collection.objects.link(obj)
        obj.data.materials.append(mat)
        return obj

    def box(label, location, size, mat, bevel=.015):
        x, y, z = (d / 2 for d in size)
        obj = mesh(label, [(-x,-y,-z), (x,-y,-z), (x,y,-z), (-x,y,-z),
                           (-x,-y,z), (x,-y,z), (x,y,z), (-x,y,z)],
                   [(3,2,1,0), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7), (4,5,6,7)], mat)
        obj.location = location
        if bevel:
            edge = obj.modifiers.new("Soft edges", "BEVEL")
            edge.width, edge.segments = bevel, 3
            obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
        return obj

    def rod(label, start, end, radius, mat, top_radius=None, sides=16):
        axis = Vector(end) - Vector(start)
        r2 = radius if top_radius is None else top_radius
        vertices = [(r * cos(2*pi*i/sides), r * sin(2*pi*i/sides), z)
                    for r, z in ((radius, 0), (r2, axis.length)) for i in range(sides)]
        faces = [tuple(reversed(range(sides))), tuple(range(sides, sides * 2))]
        faces.extend((i, (i+1)%sides, sides+(i+1)%sides, sides+i) for i in range(sides))
        obj = mesh(label, vertices, faces, mat)
        for face in list(obj.data.polygons)[2:]:
            face.use_smooth = True
        obj.location = start
        obj.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
        return obj

    def tubes(label, paths, radius, mat, closed=False):
        data = bpy.data.curves.new(label, "CURVE")
        data.dimensions = "3D"
        data.bevel_depth, data.bevel_resolution = radius, 3
        data.use_fill_caps = True
        for path in paths:
            spline = data.splines.new("POLY")
            spline.points.add(len(path) - 1)
            for p, xyz in zip(spline.points, path):
                p.co = (*xyz, 1)
            spline.use_cyclic_u = closed
        obj = bpy.data.objects.new(label, data)
        scene.collection.objects.link(obj)
        data.materials.append(mat)
        return obj

    def loop(center, a, b, plane="xy", steps=64):
        u, v, w = center
        if plane == "xz":
            return [(u+a*cos(t*2*pi/steps), v, w+b*sin(t*2*pi/steps)) for t in range(steps)]
        return [(u+a*cos(t*2*pi/steps), v+b*sin(t*2*pi/steps), w) for t in range(steps)]

    def label(text, at, size, mat, upright=False):
        data = bpy.data.curves.new(text, "FONT")
        data.body, data.size = text, size
        data.extrude = .0003
        obj = bpy.data.objects.new(text, data)
        scene.collection.objects.link(obj)
        obj.location = at
        if upright:
            obj.rotation_euler.x = pi/2
        data.materials.append(mat)
        return obj

    def light(title, location, target, color, power, size, shape="DISK", size_y=None):
        data = bpy.data.lights.new(title, "AREA")
        data.color, data.energy, data.shape, data.size = color, power, shape, size
        if size_y:
            data.size_y = size_y
        obj = bpy.data.objects.new(title, data)
        scene.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
        return data

    world = bpy.data.worlds.new("Surround")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs[0].default_value = (.17,.25,.38,1)
    ambient = world.node_tree.nodes.get("Background").inputs[1]
    scene.world = world
    scene.view_settings.view_transform = "AgX"

    camera_data = bpy.data.cameras.new("Shot lens")
    camera = bpy.data.objects.new("Shot camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.dof.use_dof = True
    camera_data.dof.aperture_blades = 8

    def view(position, target, focus, focal_length, aperture):
        camera.location = position
        camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
        camera_data.lens = focal_length
        camera_data.dof.focus_distance = (Vector(focus) - camera.location).length
        camera_data.dof.aperture_fstop = aperture

    brass = material("Worn solid brass", (.40,.21,.061), .25, .75)
    grain(brass, [(.15,.071,.017), (.57,.35,.10)], 36, .20, .007)
    trim = material("Bright engraved brass", (.60,.36,.12), .26, .80)
    black = material("Ink black", (.017,.023,.022), .37)

    if name == "abpleite":
        ambient.default_value = .34
        iron = material("Wet painted iron", (.024,.045,.048), .21, .63)
        grain(iron, [(.012,.022,.026), (.087,.126,.124)], 23, .39, .015)
        sandstone = material("Damp limestone", (.31,.29,.24), .44)
        grain(sandstone, [(.13,.12,.105), (.40,.37,.29)], 7, .52, .035)
        plaster = material("Hotel stucco", (.19,.23,.24), .54)
        grain(plaster, [(.10,.133,.165), (.29,.32,.36)], 11, .23, .025)
        glass = material("Amber window glass", (.93,.31,.079), .24, glow=2.4)
        shutter = material("Dark timber shutters", (.024,.077,.070), .43)

        cobble = material("Water over basalt paving", (.10,.10,.10), .18)
        tree, bsdf, coord, surface = grain(cobble, [(.017,.023,.036), (.13,.165,.18)], 14, .32, .015)
        bsdf.inputs["Coat Weight"].default_value = .85
        bsdf.inputs["Coat Roughness"].default_value = .09
        cells = tree.nodes.new("ShaderNodeTexVoronoi")
        cells.feature = "DISTANCE_TO_EDGE"
        cells.inputs["Scale"].default_value = 4.4
        cells.inputs["Randomness"].default_value = .65
        tree.links.new(coord, cells.inputs["Vector"])
        joints = tree.nodes.new("ShaderNodeValToRGB")
        joints.color_ramp.elements[0].position = .025
        joints.color_ramp.elements[1].position = .12
        tree.links.new(cells.outputs["Distance"], joints.inputs["Fac"])
        relief = tree.nodes.new("ShaderNodeBump")
        relief.inputs["Strength"].default_value = .65
        relief.inputs["Distance"].default_value = .048
        tree.links.new(joints.outputs["Color"], relief.inputs["Height"])
        tree.links.new(surface.outputs["Normal"], relief.inputs["Normal"])
        tree.links.new(relief.outputs["Normal"], bsdf.inputs["Normal"])
        box("Flooded forecourt", (0,2,-.14), (22,24,.24), cobble)

        box("Resort facade", (0,6,2.25), (11,.7,4.5), plaster)
        box("Cornice", (0,5.5,3.97), (11.3,.45,.23), sandstone)
        box("Roof parapet", (0,5.64,4.19), (11.25,.40,.17), sandstone)
        for x in (-1.86,1.86):
            box("Entrance pilaster", (x,5.21,1.96), (.34,.45,3.89), sandstone, .04)
            box("Pilaster capital", (x,5.17,3.79), (.43,.50,.17), sandstone, .03)
        box("Upper gallery", (0,5.41,2.77), (10.8,.52,.14), sandstone)
        box("Dark main entrance", (0,5.52,1.14), (1.84,.22,2.32), shutter)
        for x in (-.96,.96):
            box("Entrance jamb", (x,5.37,1.20), (.17,.30,2.4), sandstone)
        box("Entrance lintel", (0,5.35,2.37), (2.18,.36,.20), sandstone)
        for x in (-4.0,-2.3,2.3,4.0):
            for z in (1.35,3.34):
                box("Window surround", (x,5.53,z), (1.04,.20,.96), sandstone)
                box("Window panes", (x,5.40,z), (.88,.07,.81), glass if (x+z)%3 > 1.7 else shutter)
                for dx in (-.24,0,.24):
                    box("Mullion", (x+dx,5.34,z), (.038,.07,.82), iron)
                box("Window sill", (x,5.30,z-.48), (1.15,.39,.12), sandstone)
        box("Hotel shutter crossbar", (0,5.36,1.10), (1.70,.16,.14), iron)

        # Leaflets are modeled individually to break up the hotel's straight lines.
        palm_wood = material("Wet palm bark", (.080,.059,.040), .34)
        foliage = material("Rain-darkened palm fronds", (.024,.072,.050), .40)
        grain(foliage, [(.012,.031,.023), (.061,.12,.067)], 9, .25, .012)
        for x, y, h in ((-3.44,2.15,4.40),(3.16,2.85,3.70),(-4.85,4.24,5.10)):
            crown = Vector((x-.27,y+.18,h))
            previous = Vector((x,y,-.01))
            for k in range(1,12):
                t = k/11
                point = Vector((x-.27*t*t,y+.18*t,h*t))
                rod("Banded palm trunk", previous, point, .145-.067*t, palm_wood,
                    .132-.069*t, 11)
                previous = point
            leaf_verts, leaf_faces = [], []
            for i in range(8):
                theta = i*2*pi/8+rng.uniform(-.18,.18)
                heading = Vector((cos(theta),sin(theta),0))
                cross = Vector((-sin(theta),cos(theta),0))
                length = rng.uniform(1.10,1.95)
                spine = [crown+heading*length*(k/16)+Vector((0,0,.67*sin(k*pi/16)-.69*(k/16)**2))
                         for k in range(17)]
                tubes("Palm frond spine", [spine], .014, foliage)
                for k in range(2,16):
                    t = k/16
                    for direction in (-1,1):
                        root = spine[k]
                        spread = (sin(pi*t)**.7)*rng.uniform(.28,.47)
                        tip = root+direction*spread*cross+.29*heading+Vector((0,0,-.15))
                        middle = root.lerp(tip,.48)+Vector((0,0,.027))
                        j = len(leaf_verts)
                        leaf_verts.extend((tuple(root),tuple(middle+heading*.047),
                                           tuple(tip),tuple(middle-heading*.027)))
                        leaf_faces.append((j,j+1,j+2,j+3))
            mesh("Palm crown", leaf_verts, leaf_faces, foliage)

        for x in (-3.55,3.55):
            box("Gate pier footing", (x,0,.17), (1.0,.94,.34), sandstone, .05)
            for course in range(7):
                box("Gate pier ashlar", (x,0,.52+.39*course), (.78,.72,.37), sandstone, .043)
            box("Gate pier capital", (x,0,3.07), (1,.95,.18), sandstone, .045)
            box("Lantern pedestal", (x,0,3.22), (.54,.53,.12), iron)
            box("Amber gate lantern", (x,0,3.46), (.36,.36,.43), glass, .04)
            for dx in (-.19,.19):
                for dy in (-.19,.19):
                    box("Lantern ribs", (x+dx,dy,3.47), (.035,.035,.51), iron)
            rod("Lantern cap", (x,0,3.71), (x,0,3.98), .34, iron, .05, 4)
            light("Gate lantern pool", (x,-.22,3.37), (x*.70,-2,.14), (1,.39,.13), 86, .4)

        for side in (-1,1):
            def height(x):
                return 2.46 + .43*cos((x/3.32)*pi/2)
            for i in range(12):
                x = .12 + .28*i
                z = height(x)
                box("Forged gate picket", (x*side,0,z/2+.07), (.046,.072,z-.08), iron, .013)
                rod("Spear finial", (x*side,0,z), (x*side,0,z+.22), .063, iron, .004, 4)
            span = [(.08+.067*i)*side for i in range(49)]
            tubes("Arched iron rail", [[(x,0,height(abs(x))-.075) for x in span]], .052, iron)
            for z in (.25,.99,1.77):
                box("Cross rail", (1.71*side,0,z), (3.3,.093,.10), iron)
            for i in range(6):
                x = (.38+.54*i)*side
                motif = []
                for handed in (-1,1):
                    motif.append([(x+handed*(.18-.0024*j)*cos(j*.13),-.047,
                                   1.38 + handed*(.29-.004*j)*sin(j*.13)) for j in range(45)])
                tubes("Forged scrolls", motif, .022, iron)
            box("Gate vertical frame", (.07*side,0,1.48), (.096,.105,2.70), iron)
        for i in range(13):
            x = -.65 + i*.107
            z = 1.59 - .11*cos(x*2.1)
            path = [(x+.091*cos(i2*2*pi/40), -.121+.054*sin(i2*2*pi/40)*sin(i*pi/2),
                     z+.054*sin(i2*2*pi/40)*cos(i*pi/2)) for i2 in range(40)]
            tubes("Interlocked chain", [path], .022, iron, closed=True)

        tubes("Padlock shackle", [[(.135*cos(pi*i/24),-.180,1.32+.22*sin(pi*i/24))
                                 for i in range(25)]], .039, trim)
        box("Heavy padlock", (0,-.205,1.236), (.39,.15,.30), brass, .037)
        box("Padlock face", (0,-.285,1.24), (.34,.016,.245), brass, .018)
        rod("Keyhole round", (0,-.293,1.251), (0,-.302,1.251), .028, black)
        box("Keyhole tail", (0,-.299,1.221), (.027,.008,.054), black, .004)
        for dx in (-.133,.133):
            rod("Case rivet", (dx,-.293,1.227), (dx,-.305,1.227), .015, trim)

        light("Storm blue sky", (-3,-4,7), (0,1,1), (.47,.66,1), 460, 6.5)
        light("Hotel canopy bounce", (0,4,2.5), (0,-3,1), (1,.49,.23), 220, 2.6)
        light("Dusk rim", (5,2.6,5.8), (0,0,1.4), (.59,.38,.86), 320, 4)
        light("Padlock glint", (-2.1,-3,3.5), (0,0,1.3), (1,.76,.49), 135, 1.5)

        rain = material("Cool rain glints", (.29,.40,.63), .20, .12, .20)
        rain_seeds = [(rng.uniform(-5,5), rng.uniform(-4.7,3.5), rng.random(),
                       rng.uniform(.09,.25), rng.uniform(.50,1.3)) for _ in range(340)]
        drops = tubes("Wind-slanted rain", [[(0,0,0), (0,0,1)] for _ in rain_seeds], .004, rain)
        ponds = [(rng.uniform(-3.8,3.8),rng.uniform(-4.3,1.4),rng.random()) for _ in range(36)]
        ripples = tubes("Rain rings", [loop((x,y,-.018),.06,.06,steps=20) for x,y,_ in ponds],
                        .003, rain, closed=True)

        def pose(q):
            for spline, (x,y,phase,length,weight) in zip(drops.data.splines, rain_seeds):
                z = ((phase - 5.5*q) % 1)*5.4
                spline.points[0].co = (x-.32*z,y+.084*z,z,1)
                spline.points[1].co = (x-.32*(z+length),y+.084*(z+length),z+length,1)
                spline.points[0].radius = weight
                spline.points[1].radius = weight*.30
            for spline, (x,y,phase) in zip(ripples.data.splines, ponds):
                age = (phase + q*8) % 1
                radius = .009 + age*.087
                for point, xyz in zip(spline.points, loop((x,y,-.018),radius,radius,steps=20)):
                    point.co = (*xyz,1)
                    point.radius = 1-age
            view((-.83+1.09*q,-5.95+.72*q,1.66+.12*q), (0,.12,1.38),
                 (0,-.18,1.29), 39+4*q, 5.6)
        return pose

    paper = material("Cotton stationery", (.69,.58,.39), .58)
    grain(paper, [(.63,.52,.37), (.84,.73,.55)], 110, .19, .002)
    red = material("Oxblood leather", (.22,.038,.027), .53)
    grain(red, [(.091,.013,.011), (.26,.048,.034)], 64, .42, .005)
    teal = material("Green desk leather", (.028,.14,.112), .51)
    if name == "tuschel":
        leather_colors = [(.013,.024,.029), (.063,.089,.106)]
    else:
        leather_colors = [(.016,.057,.040), (.045,.20,.16)]
    grain(teal, leather_colors, 83, .42, .006)
    wood = material("Polished figured walnut", (.22,.085,.038), .26)
    grain(wood, [(.065,.022,.010), (.32,.117,.040)], 4.7, .23, .009, (1.5,18,.8))
    box("Walnut executive desk", (0,0,-.14), (8,5,.28), wood, .11)
    box("Leather blotter", (.10,.07,.015), (3.8,2.52,.045), teal, .10)
    border = [(-1.70,-1.09,.040), (1.90,-1.09,.040), (1.90,1.23,.040), (-1.70,1.23,.040)]
    tubes("Gold-tooled desk mat", [border], .006, brass, closed=True)

    def sheet(heading, x, y, z, width, length):
        objects = [box("Stationery sheet", (x,y,z), (width,length,.014), paper, .007)]
        margin = x-width*.40
        objects.append(label(heading, (margin,y+length*.31,z+.009), width*.083, black))
        rules = []
        for i in range(9):
            line_y = y + length*(.18 - i*.059)
            rules.append([(margin,line_y,z+.008),(margin + width*rng.uniform(.36,.79),line_y,z+.008)])
        objects.append(tubes("Ledger rules", rules, .003, black))
        return objects

    def group(title, parts, origin=(0,0,0)):
        obj = bpy.data.objects.new(title, None)
        scene.collection.objects.link(obj)
        obj.location = origin
        for part in parts:
            part.parent = obj
        return obj

    if name == "pleite":
        ambient.default_value = .30
        papers = [box("Wine-red folio", (.19,0,.065), (2.23,1.51,.077), red, .045)]
        for idx in range(5):
            papers += [box("Folded document edge", (.29+idx*.02,.03,.107+idx*.013),
                           (1.83,1.33,.019), paper, .012)]
        papers += sheet("HOTEL  /  207", .22,.01,.178,1.90,1.35)
        seal = material("Dark red sealing wax", (.32,.022,.012), .36)
        papers.append(rod("Seal impression", (.70,-.40,.188), (.70,-.40,.220), .13, seal, .125, 24))
        papers.append(tubes("Seal border", [loop((.70,-.40,.221),.095,.095)], .008, seal, closed=True))
        papers.append(label("H", (.665,-.435,.224), .104, brass))
        folder = group("Handover paperwork", papers)

        key_parts = [
            tubes("Ornate key bow", [loop((-.56,-.21,.0),.239,.186)], .046, brass, closed=True),
            tubes("Key inner engraving", [loop((-.56,-.21,.033),.239,.186)], .009, trim, closed=True),
            rod("Key shaft", (-.34,-.21,0), (.54,-.21,0), .045, brass),
            rod("Turned key collar", (-.28,-.21,0), (-.16,-.21,0), .064, trim),
            rod("End of key", (.47,-.21,0), (.60,-.21,0), .058, trim, .041),
            box("Ward of key", (.40,-.34,.0), (.26,.27,.078), brass, .014),
            box("Ward notch", (.48,-.49,.0), (.11,.09,.076), trim, .009),
            box("Ward tooth", (.29,-.49,.0), (.072,.08,.075), brass, .008),
        ]
        for side in (-1,1):
            petal = [(-.56+(.13-.0018*i)*cos(i*.16), -.21+side*(.1-.0013*i)*sin(i*.16), .004)
                     for i in range(47)]
            key_parts.append(tubes("Key filigree", [petal], .024, brass))
        key = group("Suite key", key_parts)
        rod("Reception bell base", (1.35,.83,.04), (1.35,.83,.12), .34, brass)
        rod("Reception bell shoulder", (1.35,.83,.12), (1.35,.83,.29), .29, brass, .17, 36)
        rod("Reception bell cap", (1.35,.83,.29), (1.35,.83,.38), .17, brass, .095, 36)
        rod("Bell plunger", (1.35,.83,.38), (1.35,.83,.46), .043, trim)
        box("Closed timber blind", (0,2.3,1.0), (6,.2,2), teal)
        for i in range(12):
            box("Timber blind slat", (0,2.17,.08+i*.15), (6,.16,.092), teal)
        light("Sun through shutters", (-3,-.2,3.1), (.1,.1,0), (1,.71,.36), 388, 2.8, "RECTANGLE", 1.2)
        light("Window bounce", (1,1,2.6), (0,0,0), (.48,.84,.83), 155, 2.7)
        light("Key rim", (2,-1.8,2.1), (0,0,0), (1,.60,.28), 130, 1.5)

        def pose(q):
            slide = 1 - (1-min(q/.82, 1))**2.6
            folder.location = (-1.30+1.59*slide, .27-.18*slide, 0)
            folder.rotation_euler.z = -.23+.15*slide
            key.location = (-1.48+1.62*slide, -.32-.18*slide, .245)
            key.rotation_euler.z = -.39+.23*slide+.054*sin(q*18)*exp(-3*q)
            view((1.07-.76*q,-3.16+.30*q,2.47-.12*q), (-.30+.43*q,-.04,.13),
                 key.location, 46+4*q, 4.6)
        return pose

    if name != "tuschel":
        raise ValueError(f"Unknown closure take {name}")

    ambient.default_value = .20
    folder_mat = material("Manila case jacket", (.43,.26,.099), .58)
    grain(folder_mat, [(.31,.17,.052), (.60,.41,.18)], 82, .22, .003)
    case = [box("Manila folder", (.21,.0,.071), (2.56,1.73,.058), folder_mat, .035),
            box("Index tab", (1.13,.875,.077), (.66,.22,.045), folder_mat, .035)]
    case += sheet("DOSSIER  /  07", .16,.03,.122,2.02,1.44)
    case.append(label("07", (1.06,.85,.105), .118, black))

    photo_stock = material("Baryta photographic paper", (.52,.51,.44), .26)
    photo_sky = material("Photograph sky", (.106,.23,.25), .30)
    photo_building = material("Photograph architecture", (.53,.43,.30), .37)
    photo_shadow = material("Photograph shadows", (.023,.05,.045), .34)
    photo = [box("Photo border", (-.68,-.02,.149), (.82,.66,.012), photo_stock),
             box("Photo image", (-.68,-.002,.157), (.72,.55,.004), photo_sky, .003),
             box("Distant hotel in print", (-.68,.044,.161), (.57,.28,.004), photo_building, .002),
             box("Terrace in print", (-.68,-.223,.160), (.71,.10,.004), photo_shadow, .004)]
    for i in range(5):
        for y in (.10,-.01):
            photo.append(box("Window in print", (-.898+.107*i,y,.164), (.045,.066,.003), photo_shadow, .002))
    print_group = group("Bordered surveillance print", photo)
    print_group.rotation_euler.z = -.16
    clip = [[(-.35+.077*cos(i*.15), .60+.074*sin(i*.15), .147) for i in range(40)]]
    case.append(tubes("Bent paperclip", clip, .010, trim))
    dossier = group("Investigation file", case)
    print_group.parent = dossier
    dossier.rotation_euler.z = .14

    lens_mat = material("Ground magnifier glass", (.85,.95,.92), .065)
    lens_shader = lens_mat.node_tree.nodes.get("Principled BSDF")
    lens_shader.inputs["Transmission Weight"].default_value = 1
    lens_shader.inputs["IOR"].default_value = 1.50

    def lens_surface():
        readings = [(0,-.042),(.11,-.040),(.21,-.034),(.31,-.025),(.405,-.012),
                    (.42,0),(.405,.012),(.31,.025),(.21,.034),(.11,.040),(0,.042)]
        rings = 48
        verts = [(r*cos(i*2*pi/rings),r*sin(i*2*pi/rings),z)
                 for r,z in readings for i in range(rings)]
        faces = [(j*rings+i,j*rings+(i+1)%rings,(j+1)*rings+(i+1)%rings,(j+1)*rings+i)
                 for j in range(len(readings)-1) for i in range(rings)]
        obj = mesh("Convex lens", verts, faces, lens_mat)
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
        return obj

    magnifier = group("Brass magnifying glass", [
        lens_surface(),
        tubes("Lens rim", [loop((0,0,0),.432,.432)], .036, brass, closed=True),
        tubes("Bright rim edge", [loop((0,0,.024),.453,.453)], .008, trim, closed=True),
        rod("Magnifier collar", (.25,-.31,0), (.43,-.54,0), .067, trim, .055),
        rod("Blackwood handle", (.43,-.54,0), (.73,-.91,0), .062, black, .081),
        rod("Handle butt", (.73,-.91,0), (.76,-.95,0), .081, brass, .066),
    ])
    # The pressure lamp and hard flash give the desk two distinct light sources.
    light("Desk lamp", (-2,-1.2,3.2), (0,.1,.1), (1,.71,.37), 330, 2.1)
    light("Window spill", (1.3,1.8,2.5), (.4,.1,.1), (.51,.72,1), 165, 2.2)
    flash = light("Press camera flash", (-.46,-1.35,3.8), (0,0,.1), (.84,.93,1), 0, .28)
    rod("Lamp base", (-1.52,.82,.04), (-1.52,.82,.16), .29, brass, .24)
    rod("Lamp neck", (-1.52,.82,.16), (-1.52,.82,.57), .032, brass)
    box("Film case", (1.58,.87,.13), (.54,.31,.17), black, .028)
    rod("Film spool", (1.48,.64,.07), (1.79,.61,.07), .073, black)
    for x in (1.46,1.78):
        rod("Spool flange", (x,.62,.07), (x+.04,.62,.07), .091, trim)

    def pose(q):
        magnifier.location = (.47-.66*q, .17+.17*q, .251)
        magnifier.rotation_euler.z = .27-.41*q
        flash.energy = 3100*exp(-((q-.22)/.018)**2) + 1100*exp(-((q-.57)/.012)**2)
        view((-.49+.72*q,-2.42+.24*q,3.21-.24*q), (.08,.05,.12),
             magnifier.location, 44+5*q, 5.6)

    return pose
