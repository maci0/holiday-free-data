"""Build the underwater reef passage for Blender's Sunflow sequence."""

from itertools import pairwise
from math import atan2, cos, exp, pi, sin, sqrt, tau
from random import Random

import bpy
from mathutils import Vector


def material(name, rgb, roughness=.55, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return mat, shader


def reef_material(name, rgb, *, mineral=False):
    mat, shader = material(name, rgb, .82)
    tree = mat.node_tree
    nodes, wire = tree.nodes, tree.links.new
    position = nodes.new("ShaderNodeNewGeometry")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    wire(position.outputs["Position"], separate.inputs[0])
    distance = nodes.new("ShaderNodeMapRange")
    distance.inputs["From Min"].default_value = 3
    distance.inputs["From Max"].default_value = 36
    distance.inputs["To Max"].default_value = .94
    wire(separate.outputs["Y"], distance.inputs["Value"])
    color = nodes.new("ShaderNodeMixRGB")
    color.inputs[1].default_value = (*rgb, 1)
    color.inputs[2].default_value = (.012, .139, .30, 1)
    wire(distance.outputs[0], color.inputs[0])
    shade = nodes.new("ShaderNodeMixRGB")
    shade.blend_type = "MULTIPLY"
    shade.inputs[0].default_value = .46 if mineral else .28
    wire(color.outputs[0], shade.inputs[1])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 8 if mineral else 4.2
    noise.inputs["Detail"].default_value = 4
    wire(position.outputs["Position"], noise.inputs["Vector"])
    wire(noise.outputs["Fac"], shade.inputs[2])
    wire(shade.outputs[0], shader.inputs["Base Color"])
    wire(color.outputs[0], shader.inputs["Emission Color"])
    wire(distance.outputs[0], shader.inputs["Emission Strength"])
    specks = nodes.new("ShaderNodeTexNoise")
    specks.inputs["Scale"].default_value = 35 if mineral else 21
    specks.inputs["Detail"].default_value = 2
    wire(position.outputs["Position"], specks.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .27
    bump.inputs["Distance"].default_value = .19 if mineral else .11
    wire(specks.outputs["Fac"], bump.inputs["Height"])
    wire(bump.outputs[0], shader.inputs["Normal"])
    return mat, shader


def caustic_sand():
    mat, shader = reef_material("Light over rippled carbonate sand", (.32, .34, .228), mineral=True)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    geometry = nodes.new("ShaderNodeNewGeometry")
    tide = nodes.new("ShaderNodeValue")
    offset = nodes.new("ShaderNodeCombineXYZ")
    wire(tide.outputs[0], offset.inputs["X"])
    position = nodes.new("ShaderNodeVectorMath")
    position.operation = "ADD"
    wire(geometry.outputs["Position"], position.inputs[0])
    wire(offset.outputs[0], position.inputs[1])
    distort = nodes.new("ShaderNodeTexNoise")
    distort.inputs["Scale"].default_value = 1.2
    wire(position.outputs[0], distort.inputs["Vector"])
    displacement = nodes.new("ShaderNodeVectorMath")
    displacement.operation = "SCALE"
    displacement.inputs["Scale"].default_value = 1.14
    wire(distort.outputs["Color"], displacement.inputs[0])
    pattern = nodes.new("ShaderNodeVectorMath")
    pattern.operation = "ADD"
    wire(position.outputs[0], pattern.inputs[0])
    wire(displacement.outputs[0], pattern.inputs[1])
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.feature = "DISTANCE_TO_EDGE"
    cells.inputs["Scale"].default_value = 1.9
    wire(pattern.outputs[0], cells.inputs["Vector"])
    narrow = nodes.new("ShaderNodeMapRange")
    narrow.clamp = True
    narrow.inputs["From Max"].default_value = .100
    narrow.inputs["To Min"].default_value = .31
    narrow.inputs["To Max"].default_value = 0
    wire(cells.outputs[0], narrow.inputs["Value"])
    base = shader.inputs["Base Color"].links[0].from_socket
    glow = nodes.new("ShaderNodeMixRGB")
    glow.blend_type = "ADD"
    glow.inputs[2].default_value = (.70, .84, .50, 1)
    fade = nodes.new("ShaderNodeMapRange")
    split = nodes.new("ShaderNodeSeparateXYZ")
    wire(geometry.outputs["Position"], split.inputs[0])
    wire(split.outputs["Y"], fade.inputs["Value"])
    fade.inputs["From Min"].default_value = 0
    fade.inputs["From Max"].default_value = 19
    fade.inputs["To Min"].default_value = 1
    fade.inputs["To Max"].default_value = 0
    ripple = nodes.new("ShaderNodeMath")
    ripple.operation = "MULTIPLY"
    wire(fade.outputs[0], ripple.inputs[0])
    wire(narrow.outputs[0], ripple.inputs[1])
    wire(ripple.outputs[0], glow.inputs[0])
    wire(base, glow.inputs[1])
    wire(glow.outputs[0], shader.inputs["Base Color"])
    return mat, tide


def mesh_object(name, vertices, faces, materials, indices=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for mat in materials:
        mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        if indices is not None:
            polygon.material_index = indices[polygon.index]
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


class ReefMesh:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.indices = []

    def ring_path(self, points, radii, index, sides=7):
        base = len(self.vertices)
        for n, (start, radius) in enumerate(zip(points, radii)):
            direction = (Vector(points[min(n+1, len(points)-1)]) - Vector(points[max(0, n-1)])).normalized()
            a = direction.cross(Vector((0, 1, 0))).normalized()
            if a.length < .1:
                a = direction.cross(Vector((1, 0, 0))).normalized()
            b = direction.cross(a)
            for s in range(sides):
                angle = s * tau / sides
                self.vertices.append(Vector(start) + radius * (cos(angle) * a + sin(angle) * b))
            if n:
                for s in range(sides):
                    j, k = n * sides + base + s, n * sides + base + (s+1) % sides
                    self.faces.append((j-sides, k-sides, k, j))
                    self.indices.append(index)
        self.faces.append(tuple(range(base + len(points)*sides - sides, base + len(points)*sides)))
        self.indices.append(index)

    def ellipsoid(self, center, scale, index, rng, *, lobes=.12, segments=10, rings=8):
        base = len(self.vertices)
        phase = rng.uniform(0, tau)
        for row in range(rings+1):
            phi = pi * row / rings
            for col in range(segments):
                theta = col * tau / segments
                irregular = 1 + lobes * (sin(theta*3+phase)*sin(phi*5) + .45*cos(theta*5-phi*3))
                x = center[0] + scale[0] * cos(theta) * sin(phi) * irregular
                y = center[1] + scale[1] * sin(theta) * sin(phi) * irregular
                z = center[2] + scale[2] * cos(phi) * irregular
                self.vertices.append((x, y, z))
        for row in range(rings):
            for col in range(segments):
                a = base + row * segments + col
                b = base + row * segments + (col+1) % segments
                self.faces.append((a, a+segments, b+segments, b))
                self.indices.append(index)

    def object(self, name, materials):
        return mesh_object(name, self.vertices, self.faces, materials, self.indices)


def floor_height(x, y):
    return -.45 + .13*sin(x*1.1+y*.51) + .09*cos(y*.89-x*1.8) + .07*sin(x*3.2+y*1.98)


def floor_mesh(mat):
    vertices = []
    faces = []
    columns, rows = 102, 155
    for j in range(rows):
        y = -15 + j * .43
        for i in range(columns):
            x = -23 + i * .46
            z = floor_height(x, y) + .041*sin(x*1.6+y*11) + .022*cos(y*16+2*x)
            vertices.append((x, y, z))
            if i and j:
                v = j*columns+i
                faces.append((v-columns-1, v-columns, v, v-1))
    mesh_object("Ripples in the sand beneath the channel", vertices, faces, [mat])


def branch(target, rng, start, direction, size, radius, level, index, spread, fan):
    heading = Vector(direction).normalized()
    extension = heading * size
    lean = Vector((rng.uniform(-.20, .20), rng.uniform(-.20, .20), rng.uniform(-.06, .18))) * size
    if fan:
        lean.y *= .2
    points = [start, start + .43*extension - .36*lean, start + extension + lean]
    target.ring_path(points, (radius, radius*.71, radius*.43), index, 6)
    if level == 0:
        return
    for i in range(2 if fan else 3):
        side = (2*i/max(1, 1 if fan else 2)-1) * spread
        bend = Vector((side + rng.uniform(-.24, .24), rng.uniform(-.11, .11) if fan else rng.uniform(-.73, .73), .34))
        new_heading = (.71*heading + bend).normalized()
        branch(target, rng, points[1 if i == 0 else 2], new_heading, size*rng.uniform(.46, .71),
               radius*rng.uniform(.51, .66), level-1, index, spread*.85, fan)


def build_reef(rng):
    rock_colors = [(.115,.15,.17), (.20,.20,.17), (.29,.24,.16), (.21,.32,.21), (.33,.27,.20)]
    rock_materials = [reef_material(f"Weathered limestone {i}", rgb, mineral=True)[0] for i, rgb in enumerate(rock_colors)]
    colors = [
        ("Apricot elkhorn", (.90,.30,.055)), ("Peach elkhorn tips", (1.,.59,.18)),
        ("Violet staghorn", (.265,.111,.49)), ("Lilac staghorn tips", (.55,.31,.69)),
        ("Flame gorgonian", (.75,.10,.026)), ("Red sea fan", (.60,.055,.05)),
        ("Cushion coral gold", (.87,.47,.047)), ("Branching coral pink", (.81,.16,.28)),
        ("Blue sponge", (.057,.23,.49)), ("Chartreuse brain coral", (.38,.59,.12)),
    ]
    coral_materials = [reef_material(name, rgb)[0] for name, rgb in colors]
    rocks, colonies = ReefMesh(), ReefMesh()
    pads = []
    for side in (-1, 1):
        for i in range(38):
            y = -5 + i * 1.03 + rng.uniform(-.5, .5)
            x = side * (rng.uniform(4.5, 8.9) + max(0, y) * .10 + .52 * cos(y*.95))
            height = rng.uniform(.32, 1.32)
            if i < 13:
                height *= 1.37
            z = floor_height(x, y)
            width, reach = rng.uniform(.72, 1.84), rng.uniform(.6, 1.85)
            rocks.ellipsoid((x,y,z+.22*height), (width,reach,height), rng.randrange(5), rng, lobes=.31)
            pads.append((x,y,z+.98*height, 1. if i < 16 else .81))
    for x,y,w,h in ((-3.7,-4.8,1.0,.92),(3.97,-4.35,1.47,1.06),(-4.8,-2.8,1.84,1.13),
                    (4.34,-.86,1.42,.94),(-3.35,.7,.96,.80),(3.75,1.45,1.20,.74)):
        z = floor_height(x,y)
        rocks.ellipsoid((x,y,z), (w,w*.71,h), rng.randrange(5), rng, lobes=.23)
        pads.append((x,y,z+.74*h,1.17))
    for i in range(120):
        y, x = rng.uniform(11, 49), rng.uniform(-30, 30)
        if abs(x) < 3:
            continue
        z = floor_height(x, y) + rng.uniform(-.5, .02)
        rocks.ellipsoid((x,y,z), (rng.uniform(1, 3), rng.uniform(.7, 2.8), rng.uniform(.4, 1.5)),
                        rng.randrange(5), rng, lobes=.31)
    for i, (x, y, z, strength) in enumerate(pads):
        style = i % 6
        for _ in range(rng.randint(8, 16)):
            u, v = rng.uniform(-1, 1), rng.uniform(-.67, .67)
            position = Vector((x+u, y+v, z-.21*(u*u+v*v)))
            size = rng.uniform(.35, 1.04)*strength
            if style < 3:
                hue = ((0,1), (2,3), (4,5))[style]
                direction = (u*.60+rng.uniform(-.39,.39), v*.52+rng.uniform(-.54,.54), rng.uniform(.64,1.0))
                branch(colonies, rng, position, direction, size, .081*size,
                       3 if style == 2 else 2, rng.choice(hue), .85, style == 2)
            elif style == 3:
                radius = rng.uniform(.13,.32)*strength
                colonies.ellipsoid(position, (radius*1.2,radius,radius*1.5), rng.choice((6,6,7)), rng)
            elif style == 4:
                radius = rng.uniform(.072,.17)
                top = position + Vector((u*.16,v*.24,size*.69))
                colonies.ring_path([position, (position+top)/2, top], [radius*.7,radius*.82,radius], 8, 9)
                colonies.ellipsoid(top, (radius*.96,radius*.96,radius*.12), 2, rng, lobes=.03, segments=9, rings=4)
            else:
                radius = rng.uniform(.21,.46)
                colonies.ellipsoid(position,(radius, radius*.88, radius*.76), rng.choice((9,9,2)),rng)
    # Fans crown the mouth of the channel and open up toward the sun.
    for x, y, z, size, hue in ((-4.9,-3.2,.51,1.63,4),(-5.3,.22,1.0,1.4,5),(5.0,-1.4,.41,1.32,4),
                               (4.74,3.0,.58,1.05,2),(-3.87,2,.54,.92,2)):
        start = Vector((x,y,z))
        for i in range(9):
            lean = (i-4)*.29
            branch(colonies, rng, start, (lean,.05,max(.51, 1-abs(lean)*.36)),
                   size*(1-.18*abs(lean)), .041, 4, hue,.68,True)
    for x, y, h, width, hue in ((-4.17,-4.63,.35,1.04,7),(3.78,-4.0,.45,1.12,6),
                    (-2.91,-3.78,.24,.59,2),(3.25,-2.63,.22,.71,0),
                    (3.35,-.8,.48,.49,9),(-3.5,-.91,.48,.64,8),
                    (4.45,1.54,.59,.78,7),(-3.26,1.1,.52,.68,6)):
        for _ in range(39):
            angle, radius = rng.uniform(0,tau), sqrt(rng.random())
            nx, ny = x+width*cos(angle)*radius, y+width*.77*sin(angle)*radius
            nz = floor_height(nx,ny)+h*(1.05-.73*radius*radius)
            bulb = rng.uniform(.082,.19)*width
            colonies.ellipsoid((nx,ny,nz), (bulb,bulb*.87,bulb*1.56), hue, rng, lobes=.16)
            for _ in range(3):
                dx, dy, dz = (rng.uniform(-.48,.48),rng.uniform(-.48,.48),rng.uniform(.48,1.18))
                colonies.ellipsoid((nx+dx*bulb, ny+dy*bulb, nz+dz*bulb),
                                   (bulb*.46,bulb*.44,bulb*.53), hue, rng, lobes=.12, segments=7, rings=5)
    for x,y,z,s,index in ((-4.2,-3.28,1.0,1.2,2),(3.86,-3.1,.70,1.12,0),(-3.44,-.64,.58,.91,7),
                          (3.92,.22,.44,.91,2),(-4.75,1.88,1.01,1.17,0),(5.18,-1.3,.8,1.34,7)):
        for i in range(12):
            theta = i*tau/12
            start = Vector((x+.41*cos(theta),y+.41*sin(theta),z-rng.uniform(0,.20)))
            direction = (cos(theta)*rng.uniform(.2,.73),sin(theta)*rng.uniform(.2,.73),rng.uniform(.53,1))
            branch(colonies,rng,start,direction,rng.uniform(.55,1.22)*s,rng.uniform(.058,.117),3,index,.84,False)
    rocks.object("Limestone terraces and rubble", rock_materials)
    colonies.object("Fan, elkhorn, sponge and staghorn colonies", coral_materials)
    clam(-2.86,-3.67,.09, 1.24, -.15)
    clam(3.0,-1.21,.06, 1.27, .61)


def clam(x, y, z, size, angle):
    colors = ((.20,.31,.20),(.13,.085,.29),(.14,.21,.67),(.27,.60,.16),(.013,.27,.41))
    materials = [reef_material("Clam shell and mantle", rgb)[0] for rgb in colors]
    vertices, faces, palette = [], [], []
    rows, cols = 17, 69
    for side in (-1,1):
        for row in range(rows):
            q = row/(rows-1)
            for col in range(cols):
                t = col/(cols-1)
                ridge = .65+.35*cos(15*pi*t)
                arch = sin(pi*t)**.73
                u = (t-.5)*1.94*(.84+.16*q)
                v = (1 if side>0 else -1)*arch*(.11+.67*q)*(.92+.08*ridge)
                w = arch*(.08+.15*q+.21*q*q*ridge)
                vertices.append((x+size*(u*cos(angle)-v*sin(angle)),y+size*(u*sin(angle)+v*cos(angle)),z+w*size))
                if row and col:
                    j = len(vertices)-1
                    faces.append((j-cols-1,j-cols,j,j-1))
                    band = 2+int(ridge>.85)
                    palette.append(0 if row == rows-1 else band if row > 10 and col % 9 < 5 else 1 if row < 9 else 4)
    mesh_object("Fluted giant clam", vertices, faces, materials, palette)


def fish_skin(name, blue):
    mat, shader = material(name+" patterned skin", (.21,.36,.51), .31, .04)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    coordinates = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    wire(coordinates.outputs["Generated"], split.inputs[0])
    x, z = split.outputs["X"], split.outputs["Z"]

    def operation(kind, a, b=0.):
        value = nodes.new("ShaderNodeMath")
        value.operation = kind
        for i, argument in enumerate((a,b)):
            if isinstance(argument,(float,int)):
                value.inputs[i].default_value = argument
            else:
                wire(argument,value.inputs[i])
        return value.outputs[0]

    def blend(weight, left, right):
        color = nodes.new("ShaderNodeMixRGB")
        for i, argument in enumerate((weight,left,right)):
            if isinstance(argument,tuple):
                color.inputs[i].default_value = (*argument,1)
            else:
                wire(argument,color.inputs[i])
        return color.outputs[0]

    def gradient(value, stops):
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "EASE"
        for point in tuple(ramp.color_ramp.elements)[1:]:
            ramp.color_ramp.elements.remove(point)
        first, *later = stops
        ramp.color_ramp.elements[0].position = first[0]
        ramp.color_ramp.elements[0].color = (*first[1],1)
        for position,rgb in later:
            ramp.color_ramp.elements.new(position).color = (*rgb,1)
        wire(value,ramp.inputs[0])
        return ramp.outputs[0]

    if blue:
        cobalt = gradient(z, ((.11,(.067,.29,.60)),(.53,(.027,.29,.70)),(.88,(.006,.039,.22))))
        bend = operation("ADD", operation("SUBTRACT", z, .55), operation("MULTIPLY",
                         operation("SINE",operation("MULTIPLY",x,5.7)), -.20))
        oval = operation("ADD", operation("POWER",operation("MULTIPLY",bend,2.35),2.),
                         operation("POWER",operation("MULTIPLY",operation("SUBTRACT",x,.46),2.31),2.))
        marking = operation("MULTIPLY",operation("GREATER_THAN",oval,.38),operation("LESS_THAN",oval,.68))
        hue = blend(marking,cobalt,(.004,.012,.039))
        tail_patch = operation("LESS_THAN", x,.19)
        hue = blend(tail_patch,hue,(.27,.55,.095))
    else:
        gold = gradient(z, ((.12,(.94,.77,.40)),(.42,(.82,.53,.062)),(.76,(.81,.42,.016)),
                            (.90,(.84,.24,.011))))
        arc = operation("ADD",x,operation("MULTIPLY",operation("POWER",operation("SUBTRACT",z,.52),2.),.40))
        angle = operation("MULTIPLY",arc,47.)
        lined = operation("POWER",operation("ADD",operation("MULTIPLY",operation("COSINE",angle),.5),.5),2.)
        weight = operation("MULTIPLY",lined,operation("MULTIPLY",operation("GREATER_THAN",x,.19),
                           operation("LESS_THAN",x,.73)))
        striped = blend(weight,gold,(.17,.093,.033))
        eye = operation("ADD",x,operation("MULTIPLY",operation("SUBTRACT",z,.57),.20))
        band = operation("MULTIPLY",operation("GREATER_THAN",eye,.797),operation("LESS_THAN",eye,.875))
        hue = blend(band,striped,(.025,.015,.012))
        line = operation("ABSOLUTE",operation("SUBTRACT",z,operation("ADD",.539,
                         operation("MULTIPLY",operation("SINE",operation("MULTIPLY",x,4.9)),.065))),0.)
        line = operation("MULTIPLY",operation("LESS_THAN",line,.016),operation("MULTIPLY",
                         operation("GREATER_THAN",x,.22),operation("LESS_THAN",x,.77)))
        hue = blend(operation("MULTIPLY",line,.26),hue,(.3,.13,.024))
    wire(hue, shader.inputs["Base Color"])
    wire(hue, shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = .10
    flecks = nodes.new("ShaderNodeTexVoronoi")
    flecks.inputs["Scale"].default_value = 43
    wire(coordinates.outputs["Generated"],flecks.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .17
    bump.inputs["Distance"].default_value = .031
    wire(flecks.outputs["Distance"],bump.inputs["Height"])
    wire(bump.outputs[0],shader.inputs["Normal"])
    return mat


def caudal_mesh(name, materials, blue):
    geometry = ReefMesh()
    width, depth = 25, 8
    for row in range(depth+1):
        u = row/depth
        for col in range(width+1):
            v = 2*col/width-1
            flare = abs(v)
            end = -.39-.16*flare**.71
            y = .014*cos(pi*v)*sin(pi*u) + .032*u*u*v
            z = v*(.077+.25*u)*(1+.046*cos(v*6*pi)) - .007*flare
            geometry.vertices.append((end*u,y,z))
            if row and col:
                i = len(geometry.vertices)-1
                geometry.faces.append((i-width-2,i-width-1,i,i-1))
                geometry.indices.append(3 if not blue and (row==depth or col in (1,width)) else 4)
    for fan in range(11):
        v = (fan-5)/5
        points = [(u*(-.38-.14*abs(v)**.71), .018*cos(pi*v)*sin(pi*u)+.032*u*u*v,
                   v*(.077+.25*u)*(1+.046*cos(v*6*pi))-.007*abs(v)) for u in (.06,.50,.94)]
        geometry.ring_path(points, (.008,.006,.003), 0 if not blue else 2, 5)
    return geometry.object(name+" caudal fin with bony rays", materials)


def fish_mesh(name, blue):
    colors = ((.010,.055,.23), (.025,.24,.60), (.033,.51,.73), (.010,.032,.052),
              (.67,.82,.15), (.04,.05,.039), (.88,.97,.80)) if blue else (
              (.83,.32,.013), (.90,.58,.034), (.92,.77,.18), (.071,.041,.011),
              (.94,.40,.016), (.029,.037,.027), (.99,.95,.74))
    materials = []
    for rgb in colors:
        mat, shader = material(name, rgb, .29, .12)
        shader.inputs["Emission Color"].default_value = (*rgb,1)
        shader.inputs["Emission Strength"].default_value = .13
        materials.append(mat)
    materials.append(fish_skin(name,blue))
    body = ReefMesh()
    profile = [(-.79,.036,.066),(-.67,.059,.119),(-.50,.11,.235),(-.24,.156,.354),
               (.06,.176,.384),(.35,.159,.31),(.56,.128,.215),(.71,.080,.105),(.77,.03,.046)]
    smooth_profile = []
    for i, (a, b) in enumerate(pairwise(profile)):
        prev = profile[max(0,i-1)]
        following = profile[min(len(profile)-1,i+2)]
        for j in range(4):
            t = j/4
            smooth_profile.append(tuple(
                (2*p+(-k+q)*t+(2*k-5*p+4*q-r)*t*t+(-k+3*p-3*q+r)*t*t*t)*.5
                for k,p,q,r in zip(prev,a,b,following,strict=True)
            ))
    profile = [*smooth_profile,profile[-1]]
    for x, width, height in profile:
        for segment in range(28):
            theta = tau*segment/28
            body.vertices.append((x, width*cos(theta), height*sin(theta)))
    for row in range(len(profile)-1):
        for col in range(28):
            a, b = row*28+col, row*28+(col+1)%28
            body.faces.append((a,b,b+28,a+28))
            body.indices.append(7)
    body.faces.extend([tuple(reversed(range(28))), tuple(range(len(body.vertices)-28,len(body.vertices)))])
    body.indices.extend((7,7))
    rng = Random(82)
    for side in (-1,1):
        body.ellipsoid((.489, side*.111, .11), (.092,.024,.089), 6, rng, lobes=0, segments=12)
        body.ellipsoid((.505, side*.126, .11), (.051,.021,.051), 5, rng, lobes=0, segments=10)
        body.ellipsoid((.52, side*.143, .13), (.015,.008,.015), 6, rng, lobes=0, segments=8)
    for sign in (-1,1):
        fin = [(-.68,0,sign*.095),(-.52,0,sign*.27),(-.33,0,sign*.411),
               (-.04,0,sign*.488),(.26,0,sign*.405),(.43,0,sign*.266),(.012,0,sign*.30)]
        offset = len(body.vertices)
        body.vertices.extend(fin)
        body.faces.append(tuple(range(offset, offset+len(fin))))
        body.indices.append(0 if blue else 4)
        for i in range(1, 5):
            x, _, z = fin[i]
            body.ring_path([(.14,0,sign*.27),(x,.002,z)], [.006,.002], 1, 5)
    tail = caudal_mesh(name,materials,blue)
    fin = mesh_object(name+" pectoral fin", [(0,0,0),(-.19,.15,.022),(-.36,.24,-.044),(-.23,.12,-.093)],
                      [(0,1,2,3)],materials,[2])
    return [body.object(name, materials), tail, fin]


def instance(template, label):
    obj = bpy.data.objects.new(label, template.data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def spawn_fish(rng):
    yellow = fish_mesh("Gold butterflyfish", False)
    blue = fish_mesh("Blue tang", True)
    shoal = []
    for i in range(34):
        specimens = blue if i%4 == 2 else yellow
        body, tail, near, far = [instance(specimens[n], specimens[n].name) for n in (0,1,2,2)]
        tail.parent = body
        tail.location.x = -.73
        near.parent = far.parent = body
        near.location = (.29,-.15,-.035)
        far.location = (.29,.15,-.035)
        near.scale.y = -1
        hero = i < 4
        size = rng.uniform(.54,.76) if hero else rng.uniform(.18,.36)
        lane = (rng.gauss(0,.86),rng.gauss(0,.58),rng.gauss(0,.36))
        shoal.append((body,tail,near,far,size,lane,rng.uniform(0,tau),i))
    for obj in (*yellow,*blue):
        bpy.data.objects.remove(obj, do_unlink=True)
    return shoal


def move_fish(shoal, t):
    for body,tail,near,far,size,(dx,dy,dz),phase,i in shoal:
        if i < 4:
            s = t - .43*i
            x = -8.2 + 3.2*s + .42*sin(s*1.22+phase)
            y = -2.2 + 1.1*i + .80*cos(s*.85+phase)
            z = 2.32 + .42*sin(s*1.20+phase) + dz
            yaw = atan2(-.68*sin(s*.85+phase), 3.2+.52*cos(s*1.22+phase))
            pitch = -.145*cos(s*1.20+phase)
        else:
            s = t + dx*.72
            turn = s*1.14 + .2
            x = 9.1 - 3.12*s + .42*cos(turn+phase)
            y = 6.2 + 1.26*sin(turn) + dy
            z = 2.5 + .31*cos(turn) + dz + .14*sin(s*2+phase)
            yaw = atan2(1.44*cos(turn), -3.12-.47*sin(turn+phase))
            pitch = -.084*sin(turn)
        beat = phase + t*(15.2+4*size)
        body.location = (x,y,z)
        body.scale = (size, size, size)
        body.rotation_euler = (.18*sin(t*2.3+phase),pitch,yaw+.073*sin(beat))
        tail.rotation_euler.z = .62*sin(beat-.8)
        near.rotation_euler.z = -.42 + .56*cos(beat*.89)
        far.rotation_euler.z = .42 - .56*cos(beat*.89+.7)


def water_surface():
    mat, _shader = material("Moving sunlit surface", (.011,.36,.60), .31, .13)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    world = nodes.new("ShaderNodeNewGeometry")
    tide = nodes.new("ShaderNodeValue")
    offset = nodes.new("ShaderNodeCombineXYZ")
    wire(tide.outputs[0], offset.inputs["Y"])
    position = nodes.new("ShaderNodeVectorMath")
    position.operation = "ADD"
    wire(world.outputs["Position"], position.inputs[0])
    wire(offset.outputs[0], position.inputs[1])
    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (1.1,2.4,1)
    wire(position.outputs[0], stretch.inputs[0])
    texture = nodes.new("ShaderNodeTexNoise")
    texture.inputs["Scale"].default_value = 2.4
    texture.inputs["Roughness"].default_value = .48
    texture.inputs["Detail"].default_value = 3.1
    wire(stretch.outputs[0], texture.inputs["Vector"])
    palette = nodes.new("ShaderNodeValToRGB")
    for pos, color in ((.24,(.005,.11,.27,1)),(.58,(.015,.44,.67,1)),(.74,(.43,.83,.89,1)),(.91,(.82,.92,.83,1))):
        palette.color_ramp.elements.new(pos).color=color
    ends = palette.color_ramp.elements
    ends[0].color, ends[-1].color = (.004,.055,.15,1), (1.,.95,.74,1)
    wire(texture.outputs["Fac"], palette.inputs["Fac"])
    coordinate = nodes.new("ShaderNodeSeparateXYZ")
    wire(world.outputs["Position"], coordinate.inputs[0])
    fade = nodes.new("ShaderNodeMapRange")
    fade.inputs["From Min"].default_value = -3
    fade.inputs["From Max"].default_value = 29.
    fade.inputs["To Min"].default_value = .23
    wire(coordinate.outputs["Y"],fade.inputs["Value"])
    depth = nodes.new("ShaderNodeMixRGB")
    depth.inputs[2].default_value = (.012,.139,.30,1)
    wire(fade.outputs[0],depth.inputs[0])
    wire(palette.outputs[0],depth.inputs[1])
    emission = nodes.new("ShaderNodeEmission")
    wire(depth.outputs[0], emission.inputs["Color"])
    emission.inputs["Strength"].default_value = .66
    wire(emission.outputs[0], nodes.get("Material Output").inputs["Surface"])
    mesh_object("Undulating surface overhead", [(-45,-20,6.1),(45,-20,6.1),(45,95,6.1),(-45,95,6.1)],
                [(3,2,1,0)], [mat])
    return tide


def shafts():
    shade = bpy.data.materials.new("Soft sunlight suspended in seawater")
    shade.use_nodes = True
    nodes, wire = shade.node_tree.nodes, shade.node_tree.links.new
    nodes.clear()
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (.48,.81,.75,1)
    emission.inputs["Strength"].default_value = .67
    mix = nodes.new("ShaderNodeMixShader")
    out = nodes.new("ShaderNodeOutputMaterial")
    alpha = nodes.new("ShaderNodeAttribute")
    alpha.attribute_name = "shaft density"
    wire(alpha.outputs["Fac"], mix.inputs[0])
    wire(transparent.outputs[0], mix.inputs[1])
    wire(emission.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], out.inputs["Surface"])
    beams = []
    for i, (top, bottom, width, fade) in enumerate(((-5,-3.8,.68,1.),(-4.5,-2.1,.79,.60),
            (-4.,-.7,1.34,.74),(-3.4,.13,.53,.68),(-3.26,2.2,1.68,.44),(-3.05,2.46,.62,.66))):
        corners, opacity, faces = [], [], []
        count = 14
        for row in range(11):
            q = row/10
            for col in range(count):
                k = 2*col/(count-1)-1
                corners.append((top+(bottom-top)*q+width*k*(.22+.8*q), .55+i*.33+q*3.1, 5.69-q*5.68))
                opacity.append(.19*fade*(1-q)**1.3*exp(-5.5*k*k))
                if row and col:
                    v = row*count+col
                    faces.append((v-count-1,v-1,v,v-count))
        beam = mesh_object(f"Sun shaft {i}",corners,faces,[shade])
        mesh = beam.data
        alpha_attr = mesh.attributes.new("shaft density","FLOAT","POINT")
        alpha_attr.data.foreach_set("value",opacity)
        beams.append(beam)
    return beams


def bubble_objects(rng):
    mat, shader = material("Air bubble membranes", (.49,.75,.74), .11, .22)
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    mix = nodes.new("ShaderNodeMixShader")
    layer = nodes.new("ShaderNodeLayerWeight")
    inversion = nodes.new("ShaderNodeMath")
    inversion.operation = "SUBTRACT"
    inversion.inputs[0].default_value = 1
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    wire(layer.outputs["Facing"], inversion.inputs[1])
    wire(inversion.outputs[0], mix.inputs[0])
    wire(shader.outputs[0], mix.inputs[1])
    wire(transparent.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], nodes.get("Material Output").inputs["Surface"])
    shader.inputs["Emission Color"].default_value = (.20,.58,.64,1)
    shader.inputs["Emission Strength"].default_value = .34
    geometry = ReefMesh()
    geometry.ellipsoid((0,0,0),(1,1,1),0,rng,lobes=0,segments=12,rings=8)
    source = geometry.object("Bubble geometry", [mat])
    bubbles = []
    for i in range(32):
        obj = instance(source,"Rising air bubble")
        bubbles.append((obj, rng.uniform(.024,.080),rng.uniform(0,4.8),rng.uniform(0,tau),i))
    bpy.data.objects.remove(source,do_unlink=True)
    return bubbles


def area(name, position, target, power, color, size):
    data = bpy.data.lights.new(name,"AREA")
    data.energy, data.color, data.size = power, color, size
    obj = bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def setup(name: str):
    """Build the reef and return a function to pose the scene at normalized time."""
    assert name == "reef"
    scene = bpy.context.scene
    rng = Random(18421)
    world = bpy.data.worlds.new("Deep water ambient")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.036,.28,.56,1)
    background.inputs["Strength"].default_value = .24
    mat, _shader = material("Haze at the far edge of the reef", (.004,.05,.12), .89)
    haze = mat.node_tree.nodes.new("ShaderNodeEmission")
    haze.inputs["Color"].default_value = (.012,.139,.30,1)
    haze.inputs["Strength"].default_value = .66
    mat.node_tree.links.new(haze.outputs[0], mat.node_tree.nodes.get("Material Output").inputs["Surface"])
    mesh_object("Blue far water", [(-66,49,-.65),(66,49,-.65),(66,49,7),(-66,49,7)],
                [(0,1,2,3)],[mat])
    sand, caustics = caustic_sand()
    floor_mesh(sand)
    build_reef(rng)
    surface = water_surface()
    sunbeams = shafts()
    bubbles = bubble_objects(rng)
    shoal = spawn_fish(rng)
    area("Filtered noon light", (-4.6,-2.5,5.46), (0,1,0), 1450, (.76,.85,.76), 5.6)
    area("Turquoise light bounced from the sand", (3,-3.8,3.8), (0,4,1), 500, (.27,.58,1), 7.2)
    area("Light down the channel",(0,14,5.45),(0,12,0),1350,(.27,.67,1),12)
    area("Warm reflections from the surface",(-3.6,-4.2,3.5),(1.1,1.1,1),320,(1.,.64,.32),4.7)
    camera_data = bpy.data.cameras.new("Underwater dolly")
    camera_data.lens = 29
    camera = bpy.data.objects.new("Underwater dolly", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera

    def sample(q):
        t = 5.8*q
        camera.location = (-.55+1.05*q,-7.75+2.0*q,1.91+.39*q)
        target = Vector((.18+.61*q, 9, 1.67+.31*q))
        camera.rotation_euler = (target-camera.location).to_track_quat("-Z","Y").to_euler()
        caustics.outputs[0].default_value = t*.23
        surface.outputs[0].default_value = t*.18
        for i, beam in enumerate(sunbeams):
            beam.location.x = .20*sin(t*.7+i*.59)
        move_fish(shoal,t)
        for obj, radius, offset, phase, i in bubbles:
            age = (t+offset)%4.8
            x = (-3.1 if i%3 else 3.87) + .37*sin(phase)+.16*sin(age*6+phase)+age*.16
            y = (-.83 if i%3 else 1.63) + .72*cos(phase)
            z = .63+1.10*age
            growth = radius*(.75+.21*age)
            obj.location = (x,y,z)
            obj.scale = (growth,growth,growth*(.77+.13*sin(age*8+phase)))

    sample(0)
    return sample
