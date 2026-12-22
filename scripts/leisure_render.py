"""Render leisure and landscape miniatures with the resort camera in Blender."""

import sys
from math import atan2, cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, water
from landmark_render import IDENTITY, MATERIALS, ROOT, Model, material, render_frame, save_sheet, sphere
from palm_render import palm


def turn(a: float) -> Matrix:
    return Matrix.Rotation(a, 4, "Z")


def orb(m: Model, mat, pos, axes, frame=IDENTITY):
    sphere(m, mat, pos, axes, frame)


def flowers(m, pos, r, color="pink"):
    frame = Matrix.Translation(pos) @ Matrix.Scale(r, 4)
    orb(m, "hedge", (0, 0, 0.32), (1, 1, 0.6), frame)
    for i in range(25):
        direction = frame @ turn(i * 2.4)
        if i < 18:
            orb(m, "blade2" if i % 2 else "blade3", (0.84, 0, 0.31), (0.41, 0.18, 0.15), direction)
        lean = Matrix.Rotation(sqrt(i / 24) * 1.38, 4, "Y")
        petal = (
            direction
            @ Matrix.Translation((0, 0, 0.31))
            @ Matrix.Diagonal((1, 1, 0.74, 1))
            @ lean
            @ Matrix.Translation((0, 0, 0.97))
        )
        orb(m, "blade1" if i % 2 else "blade2", (0.11, 0.17, -0.12), (0.23, 0.09, 0.14), petal)
        for k in range(5):
            orb(m, color, (0.145, 0, 0), (0.17, 0.11, 0.08), petal @ turn(k * tau / 5))
        orb(m, "flame", (0, 0, 0.045), (0.09, 0.09, 0.09), petal)


def terrace(m, mat="paving", r=7.9):
    m.box("fort", (-r + 0.08, -r + 0.08, -0.7), (r - 0.08, r - 0.08, -0.11))
    m.box(mat, (-r + 0.23, -r + 0.23, -0.11), (r - 0.23, r - 0.23, 0))
    for side in range(4):
        frame = turn(side * pi / 2)
        for i in range(10):
            length = (2 * r - 0.54) / 10
            y = length * i - r
            m.box("coping", (r - 0.54, y, -0.38), (r, y + length - 0.03, 0.05), frame)
            m.box("marble" if i%2 else "sandstone", (r-.5, y+.21, .051), (r-.19, y+length-.23, .078), frame)


def tile_ring(m, colors, count, inner, outer, z, frame=IDENTITY):
    for i in range(count):
        a = tau * i / count
        b = a + tau / count - 0.016
        points = [(r * cos(t), r * sin(t)) for r, t in ((inner, a), (outer, a), (outer, b), (inner, b))]
        m.prism(colors[i % len(colors)], points, z, z + 0.035, frame)


def park_surface(m: Model, radius: float) -> None:
    terrace(m, "park-lawn", radius)
    for side in range(4):
        frame = turn(side*pi/2)
        m.box("park-grout",(radius-.69,-radius+.64,-.02),(radius-.48,radius-.64,.045),frame)


def park_path(m: Model, samples: list[tuple[float,float]], width: float, lift: float=.0) -> None:
    # Crosswise joints follow the bend of the path, including at its entrances.
    edges = []
    for i,(x,y) in enumerate(samples):
        a = Vector(samples[max(0,i-1)])
        b = Vector(samples[min(i+1,len(samples)-1)])
        along = (b-a).normalized()
        side = Vector((-along.y,along.x))*width/2
        middle = Vector((x,y))
        edges.append((middle-side,middle+side))
    for i,((a,b),(c,d)) in enumerate(zip(edges,edges[1:])):
        m.prism("park-grout", (a,c,d,b), -.016,.038+lift)
        for j in range(3):
            u,v = (j+.035)/3,(j+.965)/3
            points = (a.lerp(b,u), c.lerp(d,u), c.lerp(d,v), a.lerp(b,v))
            center = sum(points,Vector((0,0)))/4
            slab = [point.lerp(center,.031) for point in points]
            mat = ("park-path", "park-sett", "coralstone")[(3*i+j*j+i*j)%3]
            m.prism(mat,slab,.037+lift,.107+lift)


def radial_path(m: Model, bearing: float, start: float, end: float, width: float, curve: float=.0) -> None:
    frame = turn(bearing)
    positions = [frame @ Vector((start+(end-start)*i/12,curve*sin(pi*i/12),0)) for i in range(13)]
    park_path(m, [(point.x,point.y) for point in positions], width)


def park_ring(m: Model, inner: float, outer: float, sides: int=64) -> None:
    tile_ring(m,("park-grout",),sides,inner-.12,outer+.12,.012)
    tile_ring(m,("park-path","park-sett","park-sett","park-path"),sides,inner,outer,.054)
    tile_ring(m,("park-curb","marble"),sides,outer-.18,outer+.09,.102)


def park_border(m: Model, x: float, y: float, length: float, width: float, angle: float,
                color: str, seed: int) -> None:
    rng = Random(seed)
    frame = Matrix.Translation((x,y,0)) @ turn(angle)
    m.taper("park-curb",(-length/2,-width/2,-.035),(length/2,width/2,.24),(.92,.91),frame)
    m.box("park-soil",(-length*.455,-width*.434,.235),(length*.455,width*.434,.265),frame)
    count = max(2,round(length/1.13))
    for i in range(count):
        point = frame @ Vector((length*((i+.5)/count-.5),rng.uniform(-.19,.19)*width,.245))
        r = rng.uniform(.61,.84)*min(1.25,width*.61)
        flowers(m,point,r,color if i%5!=0 else "ivory")


def park_seat(m: Model, x: float, y: float, angle: float) -> None:
    frame = Matrix.Translation((x,y,0)) @ turn(angle)
    for dx in (-.88,.88):
        m.taper("sandstone",(dx-.15,-.35,.09),(dx+.15,.35,.70),(.78,.88),frame)
        m.beam("bronze",(dx,.29,.44),(dx,.40,1.23),.075,frame)
    for i in range(4):
        y = -.33+i*.177
        m.box("teak",(-1.16,y,.69),(1.16,y+.144,.79),frame)
    for z in (1.,1.22):
        m.box("teak",(-1.17,.389,z),(1.17,.483,z+.13),frame)


def park_shrub(m: Model, x: float, y: float, radius: float, seed: int, *, topiary: bool=False) -> None:
    rng = Random(seed)
    height = radius*(.97 if topiary else .58)
    for i in range(15):
        a = i*2.4
        r = rng.uniform(.14,.76)
        z = .16+height*sqrt(1-r*r)*rng.uniform(.33,.84)
        orb(m,"hedge" if i%3 else "blade1",(x+radius*r*cos(a), y+radius*r*sin(a),z),
            (radius*.31,radius*.27,height*.40))
    for i in range(75):
        a = rng.uniform(0,tau)
        r = sqrt(rng.random())
        z = height*sqrt(1-r*r)*rng.uniform(.88,1.08)
        tip = Vector((x+radius*r*cos(a),y+radius*r*sin(a),.22+z))
        axis = Vector((cos(a),sin(a),rng.uniform(-.29,.39)))*radius*rng.uniform(.105,.25)
        side = Vector((-axis.y,axis.x,.017))*rng.uniform(.29,.48)
        arch = tip+.62*axis+Vector((0,0,.035))
        m.solid(("hedge","blade1","blade2")[i%3],
                (tip,tip+.40*axis+side,tip+axis,tip+.40*axis-side,arch),
                ((0,1,4),(1,2,4),(2,3,4),(3,0,4)))


def garden_arch(m: Model, x: float, y: float, bearing: float, seed: int) -> None:
    frame=Matrix.Translation((x,y,0))@turn(bearing)
    for sign in (-1,1):
        side=sign*1.26
        m.box("marble",(-.20,side-.18,.10),(.20,side+.18,.25),frame)
        m.box("park-curb",(-.14,side-.129,.24),(.14,side+.129,1.70),frame)
    for i in range(12):
        a,b=pi*i/12,pi*(i+1)/12
        outline=[(r*cos(t),1.62+r*sin(t)) for r,t in ((1.12,a),(1.37,a),(1.37,b),(1.12,b))]
        vertical = frame @ Matrix.Rotation(pi/2,4,"Z") @ Matrix.Rotation(pi/2,4,"X")
        m.prism("sandstone" if i%3 else "marble",outline,-.135,.135,vertical)
    rng=Random(seed)
    for i in range(17):
        a = pi*i/20
        pos = (0,1.39*cos(a),1.62+1.40*sin(a))
        orb(m,"blade2" if i%3 else "hedge",pos,(.23,.24,.168),frame)
        if i%4==1:
            orb(m,"pink",(.11,pos[1]-.09,pos[2]+rng.uniform(-.02,.11)),(.107,.103,.072),frame)


def pond(m: Model, radius: float, *, sides: int, pedestal: bool) -> None:
    start = pi/sides
    m.frustum("park-curb",(0,0),.08,.30,radius-.14,radius, sides, turn=start)
    m.frustum("sandstone",(0,0),.30,.61,radius-.1,radius-.08,sides, turn=start)
    m.frustum("pool",(0,0),.616,.654,radius-.33,radius-.33,sides,turn=start)
    for mat,r0,r1,z in (("cobalt_glaze",radius-.52,radius-.18,.66),
                         ("marble",radius-.22,radius+.04,.74)):
        for k in range(sides):
            a,b = start+k*tau/sides,start+(k+.995)*tau/sides
            points = [(r*cos(t),r*sin(t)) for r,t in ((r0,a),(r1,a),(r1,b),(r0,b))]
            m.prism(mat,points,z-.08,z+.035)
    for i in range(7):
        a = .31+i*2.08
        dist = radius*(.54+.22*sin(i*5.13))
        center = (dist*cos(a),dist*sin(a))
        frame = Matrix.Translation((*center,.669)) @ turn(a)
        r = radius*(.065+.013*cos(i*6.2))
        points = [(r*cos(.37+j*tau/24),r*sin(.37+j*tau/24)) for j in range(21)]
        m.prism("jade" if i%3 else "blade3",[(0,0),*points],0,.035,frame)
        if i in (1,4,6):
            orb(m,"pink",(*center,.734),(r*.32,r*.32,.11))
    if pedestal:
        m.frustum("park-curb",(0,0),.62,.83,.83,.75,32)
        m.frustum("sandstone",(0,0),.83,1.80,.53,.36,32)
        m.frustum("marble",(0,0),1.80,2.10,.41,1.49,48)
        m.frustum("marble",(0,0),2.09,2.25,1.51,1.54,48)
        m.frustum("pool",(0,0),2.251,2.274,1.37,1.37,48)
        m.frustum("brushed_brass",(0,0),2.26,2.44,.23,.16,24)
        nozzles, top, exit_radius, travel, rise = 10,2.28,1.42,1.02,.11
    else:
        m.frustum("brushed_brass",(0,0),.64,.81,.32,.23,24)
        nozzles, top, exit_radius, travel, rise = 7,.79,.20,radius*.50,.93
    for i in range(nozzles):
        bearing=tau*i/nozzles+.23
        frame=turn(bearing)
        for j in range(15):
            a,b=j/15,(j+1)/15
            if pedestal:
                za,zb=top+rise*sin(pi*a)-1.60*a*a,top+rise*sin(pi*b)-1.60*b*b
            else:
                za,zb=top+rise*sin(pi*a)-.135*a,top+rise*sin(pi*b)-.135*b
            m.beam("foam",(exit_radius+travel*a,0,za),(exit_radius+travel*b,0,zb),.054,frame)
        orb(m,"foam",((exit_radius+travel)*cos(bearing),(exit_radius+travel)*sin(bearing),.705),
            (.14,.14,.043))


def path_lantern(m: Model, x: float, y: float) -> None:
    m.frustum("bronze", (x, y), .05, .24, .19, .14, 12)
    m.frustum("bronze", (x, y), .23, 1.07, .055, .043, 12)
    m.frustum("ivory", (x, y), 1.05, 1.34, .13, .15, 12)
    m.frustum("bronze", (x, y), 1.33, 1.47, .18, .055, 12)


def bed(m):
    park_surface(m,9.65)
    points=[(-9.07+18.14*i/16,-1.35+1.91*sin(pi*i/16)) for i in range(17)]
    park_path(m,points,2.34)
    park_path(m,[(-1.25+.8*sin(pi*i/11),-8.94+8.5*i/11) for i in range(12)],1.80,.022)
    for idx,(x,y,angle,color) in enumerate(((-4.7,4.4,.10,"pink"),(2.8,5.34,-.10,"lilac"),
                                           (4.3,-5.75,-.16,"coral"),(-5.94,-5.26,.19,"coral"))):
        park_border(m,x,y,4.75 if idx!=1 else 5.56,2.61,angle,color,251+idx)
    park_seat(m,-1.73,2.85,.11)
    park_seat(m,3.84,-2.52,pi-.11)
    for i,(x,y,r) in enumerate(((-7.6,6.9,1.22),(-6.14,7.50,1.04),(6.30,6.73,1.1),
                                (7.4,5.61,1.0),(6.91,-3.62,.84),(-7.45,-2.8,.98))):
        park_shrub(m,x,y,r,11+i,topiary=i<4)
    palm(m,Random(14),Vector((-4.94,5.19,.26)),5.3,.18,2.86,False,detailed=True)

    palm(m, Random(61), Vector((5.41, 4.93, .15)), 4.60, -.26, 2.76, False, detailed=True)
    for x, y in ((-3.11, -2.46), (2.91, 1.51), (-6.36, 1.96)):
        path_lantern(m, x, y)
    for x, y, angle in ((-7.45, -6.61, .28), (6.91, -7.62, .36)):
        park_border(m, x, y, 2.56, 1.04, angle, "lilac", 300+int(x))


def fountain(m, scale):
    for color, z, h, r0, r1 in (
        ("sandstone", 0, 0.76, 3.72, 3.72),
        ("marble", 0.76, 0.92, 3.86, 3.86),
        ("pool", 0.92, 0.94, 3.44, 3.44),
        ("marble", 0.94, 1.22, 0.9, 0.8),
        ("sandstone", 1.22, 2.57, 0.57, 0.36),
        ("marble", 2.57, 2.92, 0.5, 1.98),
        ("coping", 2.92, 3.14, 2, 2),
        ("pool", 3.14, 3.16, 1.84, 1.84),
        ("marble", 3.16, 4.19, 0.31, 0.26),
        ("sandstone", 4.19, 4.53, 0.32, 1.26),
        ("marble", 4.53, 4.7, 1.29, 1.29),
        ("pool", 4.7, 4.72, 1.16, 1.16),
    ):
        sides = 8 if r0 > 3 else 48
        m.frustum(
            color, (0, 0), z * scale, h * scale, r0 * scale, r1 * scale, sides, smooth=sides > 8, turn=pi / 8
        )
    orb(m, "gold", (0, 0, 5 * scale), (0.37 * scale,) * 3)
    for rings, z, x, drop in ((12, 3.14, 1.8, 2.21), (8, 4.7, 1.1, 1.54)):
        for i in range(rings):
            frame = turn(tau * i / rings) @ Matrix.Scale(scale, 4)
            for k in range(24):
                a, b = k / 24, (k + 1) / 24
                m.beam(
                    "foam",
                    (x + 0.95 * a, 0, z + 0.12 + 0.64 * a - a * a * (drop + 0.76)),
                    (x + 0.95 * b, 0, z + 0.12 + 0.64 * b - b * b * (drop + 0.76)),
                    0.075,
                    frame,
                )
            orb(m, "foam", (x + 0.95, 0, z - drop), (0.26, 0.25, 0.12), frame)


def court(m):
    park_surface(m,13.64)
    fountain(m,1.29)
    park_ring(m,4.95,7.21,sides=24)
    for side in range(4):
        radial_path(m,side*pi/2,7.14,13.08,2.8)
        for sign in (-1,1):
            frame=turn(side*pi/2)
            position=frame@Vector((9.53,3.18*sign,.0))
            park_border(m,position.x,position.y,2.68,1.89,side*pi/2+.18*sign,
                        "coral" if side%2 else "lilac",31+side*5+sign)
        centre=turn(side*pi/2)@Vector((8.12,5.06,0))
        park_seat(m,centre.x,centre.y,side*pi/2+pi/2)
    rng=Random(182)
    for i,(x,y) in enumerate(((-9.54,8.77),(9.52,9.38),(-8.75,-9.64),(9.45,-9.71))):
        if i in (0,2):
            palm(m,rng,Vector((x,y,.09)),5.6,.19,2.76,False,detailed=True)
        for j,direction in enumerate((-1,1)):
            park_shrub(m,x+direction*1.75,y+direction*.69,1.48,160+i*3+j,topiary=j==0)
    for i,(x,y,orientation) in enumerate(((10.94,0,0),(0,10.94,pi/2),(-10.94,0,pi))):
        garden_arch(m,x,y,orientation,913+i)
    tile_ring(m,("cobalt_glaze","marble","sea_glaze","marble"),56,4.83,5.08,.107)

    for x, y in ((9.52, 9.38), (9.45, -9.71)):
        palm(m, rng, Vector((x, y, .10)), 6.2, -.17, 3.4, False, detailed=True)
    for side in range(4):
        frame = turn(side*pi/2)
        for offset in (-2.36, 2.36):
            point = frame @ Vector((7.35, offset, 0))
            path_lantern(m, point.x, point.y)


def grove(m):
    park_surface(m,13.57)
    park_ring(m,6.06,8.27)
    pond(m,5.71,sides=48,pedestal=True)
    rng=Random(255)
    for side in range(4):
        radial_path(m,side*pi/2,8.05,13.07,2.93,.5)
        for sign in (-1,1):
            frame=turn(side*pi/2)
            p=frame @ Vector((10.1,4.55*sign,0))
            park_border(m,p.x,p.y,3.13,2.06,side*pi/2+.18*sign,
                        "coral" if (side+sign)%2==0 else "pink",196+side*4+sign)
    for i,(x,y,h,lean) in enumerate(((-8.9,8.7,7.95,.15),(-8.65,-9.37,5.65,-.26),
                                      (8.96,8.30,5.5,.26),(9.3,-8.72,5.95,-.19))):
        palm(m,rng,Vector((x,y,.19)),h,lean,h*.41,False,detailed=True)
        park_shrub(m,x*.79,y*.81,1.28,149+i,topiary=i%2==0)
        angle=pi/2 if i%2 else 0.
        park_seat(m,x*.70,y*.70,angle+(pi if i<2 else 0))
        for j in range(3):
            dx,dy=rng.uniform(-.82,.82),rng.uniform(-.97,.97)
            orb(m,"bedrock",(x+dx,y+dy,.21),(.73,.59,.29))
    for i in range(10):
        a=tau*i/10
        r=5.98
        m.frustum("cobalt_glaze",(r*cos(a),r*sin(a)),.11,.19,.139,.139,12)

    for side in range(4):
        frame = turn(side*pi/2)
        for index in range(6):
            a = .25 + .208*index
            point = frame @ Vector((11.8*cos(a), 11.8*sin(a), 0))
            park_shrub(m, point.x, point.y, .67, 533+6*side+index)


def lookout(m):
    park_surface(m,9.60)
    pond(m,3.78,sides=8,pedestal=False)
    park_ring(m,4.39,5.74,sides=48)
    for side in range(4):
        radial_path(m,side*pi/2,5.59,9.03,2.02,.38*(-1)**side)
    for i,(x,y,a,c) in enumerate(((-5.81,5.34,pi*.55,"lilac"),(5.90,5.40,-.42,"coral"),
                                  (-5.97,-5.01,.37,"pink"),(5.73,-5.71,-.28,"coral"))):
        park_border(m,x,y,3.94,2.71,a,c,67+6*i)
        for j in (-1,1):
            park_shrub(m,x+.84*j,y-.78*j,1.1,227+i*3+j,topiary=j==1)
    park_seat(m,-4.77,3.13,pi/2)
    park_seat(m,5.14,-3.07,-pi/2)
    rng=Random(522)
    palm(m,rng,Vector((-5.20,6.14,.20)),6.04,.16,3.18,False,detailed=True)
    palm(m,rng,Vector((5.87,4.87,.20)),4.06,-.25,2.21,False,detailed=True)

    palm(m, rng, Vector((5.58, -5.78, .23)), 4.95, .14, 2.84, False, detailed=True)
    for x, y in ((3.84, 4.54), (-4.72, -3.65), (4.39, -3.51)):
        path_lantern(m, x, y)



def sign_text(
    text: str,
    style: str,
    size: float,
    position: tuple[float, float, float],
    *,
    facing: float = 0,
) -> None:
    label = bpy.data.curves.new(text, "FONT")
    assert isinstance(label, bpy.types.TextCurve)
    label.body = text
    label.align_x = "CENTER"
    label.align_y = "CENTER"
    label.size = size
    label.extrude = 0.008
    label.bevel_depth = 0.012
    label.materials.append(MATERIALS[style])
    obj = bpy.data.objects.new(text, label)
    obj.location = position
    obj.rotation_euler = (
        turn(facing) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    ).to_euler()
    scene = bpy.context.scene
    assert scene
    scene.collection.objects.link(obj)


def globe_light(m: Model, x: float, y: float, z: float, color: str) -> None:
    m.frustum("bronze", (x, y), 0, 0.33, 0.35, 0.25, 12)
    m.frustum("navy", (x, y), 0.25, z, 0.17, 0.12, 12)
    orb(m, color, (x, y, z), (0.35, 0.35, 0.38))
    m.frustum("bronze", (x, y), z + 0.28, z + 0.43, 0.24, 0.09, 16)


def facade_lights(
    m: Model,
    start: float,
    end: float,
    at: float,
    z: float,
    color: str,
    frame: Matrix = IDENTITY,
) -> None:
    count = round((end - start) * 3) + 1
    for i in range(count):
        y = start + (end - start) * i / (count - 1)
        orb(m, color, (at, y, z), (0.09, 0.10, 0.105), frame)


def helicopter_rides(m: Model) -> None:
    terrace(m, "paving")
    m.box("runway-charcoal", (-6.9, -6.9, 0.08), (6.9, 6.9, 0.16))
    tile_ring(m, ("landing-gold",), 48, 5.2, 5.6, 0.16)
    for x in (-2.2, 2.2):
        m.box("ivory", (x - 0.36, -2.64, 0.17), (x + 0.36, 2.64, 0.21))
    m.box("ivory", (-2.2, -0.37, 0.17), (2.2, 0.37, 0.21))
    for side in range(4):
        frame = turn(side * pi / 2)
        for y in (-4.8, 4.8):
            m.box("landing-gold", (6.14, y - 0.65, 0.17), (6.75, y + 0.65, 0.23), frame)
        m.frustum("navy", (6.95, 6.95), 0.06, 0.34, 0.22, 0.18, 12, frame)
        orb(m, "lamp-amber", (6.95, 6.95, 0.37), (0.16, 0.16, 0.13), frame)
    for side in range(4):
        frame = turn(side*pi/2)
        m.box("aqua", (6.97, -5.58, .04), (7.39, 5.57, .12), frame)
        for index in range(11):
            y = -5.2 + index*1.04
            m.box("bronze", (7.12, y-.15, .118), (7.30, y+.15, .151), frame)
            m.box("ivory", (6.30, y-.15, .161), (6.49, y+.15, .193), frame)
        for y in (-5.82, 5.82):
            orb(m, "flight-red", (6.83, y, .28), (.16, .16, .14), frame)
    flag = Matrix.Translation((-6.18, 5.85, 0))
    m.beam("bronze", (0, 0, 0), (0, 0, 3.4), 0.16, flag)
    for i in range(6):
        x = i * 0.38
        m.solid(
            "flight-red" if i % 2 == 0 else "ivory",
            (
                (x, 0, 3.45 - 0.105 * i),
                (x + 0.38, 0, 3.34 - 0.105 * i),
                (x + 0.38, 0.1, 2.93 - 0.045 * i),
                (x, 0.1, 2.98 - 0.045 * i),
            ),
            ((0, 1, 2, 3),),
            flag,
        )
    aircraft = Matrix.Translation((0.1, 0.1, 0)) @ turn(0.32)
    for side in (-1, 1):
        m.beam(
            "bronze",
            (-2.62, side * 1.44, 0.42),
            (2.58, side * 1.44, 0.42),
            0.25,
            aircraft,
        )
        m.beam(
            "bronze",
            (2.58, side * 1.44, 0.42),
            (3.01, side * 1.44, 0.65),
            0.24,
            aircraft,
        )
        for x in (-1.35, 1.6):
            m.beam(
                "brushed_brass",
                (x, side * 1.44, 0.44),
                (x, side * 0.76, 1.33),
                0.23,
                aircraft,
            )
    orb(m, "flight-red", (0.20, 0, 2.13), (3.0, 1.42, 1.26), aircraft)
    orb(m, "ivory", (0.35, 0, 1.62), (2.73, 1.36, 0.61), aircraft)
    orb(m, "cockpit", (1.52, 0, 2.54), (1.55, 1.29, 0.87), aircraft)
    for y in (-1.34, 1.34):
        orb(m, "cockpit", (-0.50, y, 2.55), (1.05, 0.085, 0.42), aircraft)
        m.beam("ivory", (1.23, y, 2.05), (0.69, y, 3.17), 0.11, aircraft)
        orb(m, "lamp-amber", (2.72, y * 0.49, 1.52), (0.25, 0.19, 0.13), aircraft)
    m.beam("flight-red", (-1.9, 0, 2.33), (-6.14, 0, 3.06), 0.56, aircraft, depth=0.64)
    m.solid(
        "flight-red",
        ((-6.19, 0, 2.64), (-6.19, 0, 4.15), (-5.71, 0, 4.19), (-4.98, 0, 2.86)),
        ((0, 1, 2, 3),),
        aircraft,
    )
    for blade in range(3):
        frame = (
            aircraft
            @ Matrix.Translation((-6.09, 0.21, 3.38))
            @ Matrix.Rotation(blade * tau / 3, 4, "Y")
        )
        m.beam("navy", (0, 0, 0), (0, 0, 1.06), 0.16, frame)
        m.beam("ivory", (0, 0, 0.81), (0, 0, 1.06), 0.18, frame)
    m.beam("bronze", (-0.31, 0, 3.25), (-0.31, 0, 4.22), 0.29, aircraft)
    for side in (-1, 1):
        for index in range(4):
            x = -.12 - index*.28
            m.beam("rotor", (x, side*1.08, 2.97), (x-.15, side*1.19, 2.89), .075, aircraft)
        m.beam("ivory", (-1.88, side*.24, 2.56), (-4.68, side*.25, 2.98), .105, aircraft)
    m.frustum("chrome", (-.31, 0), 4.10, 4.43, .32, .25, 16, aircraft)
    rotor = aircraft @ Matrix.Translation((-0.31, 0, 4.22)) @ turn(0.38)
    for blade in range(4):
        frame = rotor @ turn(blade * pi / 2)
        m.prism(
            "rotor",
            ((0.35, -0.19), (6.2, -0.06), (6.26, 0.26), (0.35, 0.3)),
            0,
            0.11,
            frame,
        )
        m.prism(
            "ivory",
            ((5.61, -0.07), (6.2, -0.06), (6.26, 0.26), (5.61, 0.26)),
            0.11,
            0.14,
            frame,
        )


def beach_chair(m: Model, x: float, y: float, angle: float, dye: str) -> None:
    frame = Matrix.Translation((x, y, 0.10)) @ turn(angle)
    m.taper("teak", (-1.78, -1.32, 0), (1.78, 1.32, 0.65), (0.97, 0.96), frame)
    for side in (-1, 1):
        y = side * 1.26
        m.taper(
            "wicker", (-1.62, y - 0.17, 0.59), (0.94, y + 0.17, 2.39), (0.93, 1), frame
        )
        for z in (0.72, 0.92, 1.12, 1.32, 1.52):
            m.beam("straw-trim", (-1.58, y, z), (0.86, y, z), 0.075, frame)
    m.box("wicker", (-1.75, -1.34, 0.58), (-1.53, 1.34, 2.89), frame)
    m.box(dye, (-1.47, -1.20, 0.64), (1.08, 1.20, 0.84), frame)
    m.box("ivory", (0.99, -0.70, 0.84), (1.32, 0.71, 1.00), frame)
    # The striped fabric rolls into the hood above the wicker seat.
    for i in range(7):
        left = (i - 3.5) * 0.394
        right = left + 0.393
        profile = (
            (-1.77, 2.21),
            (-1.61, 3.23),
            (-0.94, 3.92),
            (-0.18, 3.97),
            (0.62, 3.42),
            (1.04, 2.91),
        )
        points = [(xx, yy, z) for xx, z in profile for yy in (left, right)]
        m.solid(
            dye if i % 3 != 1 else "ivory",
            points,
            [(2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1) for j in range(len(profile) - 1)],
            frame,
            True,
        )
        m.box(
            dye if i % 3 != 1 else "ivory",
            (0.86, left, 2.70),
            (1.03, right, 2.95),
            frame,
        )
    for side in (-1, 1):
        y = side * 1.385
        m.beam("ivory", (-1.75, y, 2.31), (-1.58, y, 3.24), 0.11, frame)
        m.beam("ivory", (-1.58, y, 3.24), (-0.93, y, 3.93), 0.11, frame)
        m.beam("ivory", (-0.93, y, 3.93), (-0.17, y, 3.97), 0.10, frame)
        m.beam("ivory", (-0.17, y, 3.97), (0.61, y, 3.42), 0.10, frame)
        m.beam("ivory", (0.61, y, 3.42), (1.03, y, 2.88), 0.11, frame)


def beach_chairs(m: Model) -> None:
    m.taper("beach-sand", (-7.66, -7.66, -0.29), (7.66, 7.66, 0.09), (0.985, 0.985))
    for x, y, angle, color in (
        (-3.6, -3.45, 0.04, "flight-red"),
        (-3.7, 0.8, 0.10, "cobalt_glaze"),
        (-3.42, 4.66, -0.10, "violet"),
        (1.38, -3.35, 0.19, "canvas-orange"),
        (1.29, 0.74, 0.21, "aqua"),
        (1.44, 4.45, 0.16, "royal-yellow"),
    ):
        beach_chair(m, x, y, angle, color)
    for x, y, z in ((4.3, -2.3, 0.12), (4.15, 1.45, 0.12), (4.41, 5.19, 0.12)):
        m.box("teak", (x - 0.37, y - 0.52, z), (x + 0.37, y + 0.52, z + 0.48))
        m.box("ivory", (x - 0.4, y - 0.55, z + 0.48), (x + 0.40, y + 0.55, z + 0.57))
        orb(m, "aqua", (x, y, z + 0.72), (0.16, 0.16, 0.2))
    for i in range(7):
        x = 5.2 + 0.24 * (i % 2)
        y = -5.9 + i * 0.65
        m.box("sandstone", (x - 0.14, y - 0.2, 0.10), (x + 0.14, y + 0.2, 0.127))

    rng = Random(814)
    for index in range(42):
        x, y = rng.uniform(-7.15, 7.15), rng.uniform(-7.1, 7.1)
        radius = rng.uniform(.035, .124)
        orb(m, ("ivory", "coralstone", "straw-trim")[index%3], (x, y, .09),
            (radius*1.3, radius*.68, radius*.32))
    for x, y in ((4.26, -2.3), (4.10, 1.45), (4.35, 5.19)):
        m.frustum("canvas-orange", (x+.21, y-.29), .69, .98, .095, .10, 12)
        m.beam("ivory", (x+.21, y-.29, .96), (x+.25, y-.27, 1.09), .022)


def lifeguard_tower(m: Model) -> None:
    m.taper("beach-sand", (-7.7, -7.7, -0.28), (7.7, 7.7, 0.06), (0.98, 0.98))
    for x in (-2.3, 2.3):
        for y in (-2.3, 2.3):
            m.beam("ivory", (x * 1.33, y * 1.33, 0.12), (x, y, 6.66), 0.36)
    for y in (-2.3, 2.3):
        m.beam("ivory", (-3.00, y * 1.3, 0.53), (2.36, y, 5.83), 0.24)
        m.beam("ivory", (3.00, y * 1.3, 0.53), (-2.36, y, 5.83), 0.24)
    for x in (-2.3, 2.3):
        m.beam("ivory", (x * 1.3, -3.00, 0.53), (x, 2.36, 5.83), 0.24)
    for i in range(14):
        x = -3 + i * 0.48
        m.box("teak", (x, -3.3, 6.18), (x + 0.45, 3.3, 6.41))
    for side in range(4):
        frame = turn(side * pi / 2)
        m.box("ivory", (3.18, -3.23, 6.42), (3.31, 3.23, 6.65), frame)
        m.box("ivory", (3.17, -3.23, 7.58), (3.32, 3.23, 7.78), frame)
        for y in (-3.2, -2.1, -1.05, 0, 1.05, 2.1, 3.2):
            m.box("ivory", (3.19, y - 0.11, 6.44), (3.31, y + 0.11, 7.7), frame)
    m.box("ivory", (-2.48, -2.18, 6.40), (2.30, 2.18, 9.45))
    for side in range(4):
        frame = turn(side * pi / 2)
        for y in (-1.59, -0.52, 0.52, 1.59):
            m.box("cockpit", (2.29, y - 0.47, 7.73), (2.51, y + 0.47, 9.03), frame)
            m.beam(
                "sea_glaze",
                (2.52, y - 0.37, 7.98),
                (2.52, y + 0.36, 8.68),
                0.081,
                frame,
            )
        m.box("flight-red", (2.44, -2.30, 7.22), (2.52, 2.30, 7.49), frame)
    m.taper("ivory", (-3.44, -3.22, 9.37), (3.44, 3.22, 11.42), (0.177, 0.177))
    m.box("flight-red", (-3.46, -3.24, 9.36), (3.46, 3.24, 9.59))
    m.beam("bronze", (-2.41, -2.28, 9.55), (-2.41, -2.28, 12.13), 0.13)
    m.solid(
        "flight-red",
        ((-2.43, -2.24, 12.12), (-0.55, -2.22, 11.79), (-2.43, -2.24, 11.19)),
        ((0, 1, 2),),
    )
    frame = turn(-pi / 2)
    for i in range(12):
        x = 6.71 - i * 0.29
        z = 0.38 + i * 0.524
        m.box("teak", (x - 0.21, -0.71, z), (x + 0.21, 0.71, z + 0.16), frame)
    for y in (-0.78, 0.78):
        m.beam("ivory", (7.0, y, 0.06), (3.44, y, 6.31), 0.23, frame)
        m.beam("ivory", (7.0, y, 1.3), (3.44, y, 7.5), 0.15, frame)
        for i in range(4):
            x = 6.85 - i * 1.1
            z = 0.64 + i * 1.65
            m.beam("ivory", (x, y, z), (x, y, z + 0.97), 0.13, frame)
    board = Matrix.Translation((4.9, 4.7, 0)) @ turn(0.22)
    orb(m, "flight-red", (0, 0, 0.29), (2.14, 0.44, 0.22), board)
    orb(m, "royal-yellow", (0, 0, 0.46), (1.71, 0.075, 0.035), board)

    for side in range(4):
        frame = turn(side*pi/2)
        for i in range(11):
            y = -2.20 + .44*i
            m.box("coralstone", (2.488, y-.17, 6.65), (2.54, y+.17, 6.70), frame)
        for y in (-2.26, 2.26):
            m.beam("chrome", (3.03, y, 8.98), (3.32, y, 9.53), .078, frame)
    for x, y in ((4.74, -4.26), (-4.34, 3.73)):
        m.frustum("flight-red", (x, y), .06, .15, .25, .21, 16)
        m.beam("ivory", (x, y, .13), (x, y, 1.08), .11)
        orb(m, "lamp-amber", (x, y, 1.12), (.13, .13, .13))


def arcade_machine(m: Model, x: float, y: float, facing: float, hue: str) -> None:
    frame = Matrix.Translation((x, y, 0.15)) @ turn(facing)
    m.box("navy", (-0.54, -0.54, 0), (0.55, 0.54, 2.62), frame)
    m.solid(
        hue,
        (
            (-0.60, -0.61, 0),
            (0.61, -0.61, 0),
            (0.68, -0.61, 1.23),
            (0.44, -0.61, 1.65),
            (0.36, -0.61, 2.44),
            (0.62, -0.61, 2.58),
            (0.54, -0.61, 2.76),
            (-0.60, -0.61, 2.76),
        ),
        ((0, 1, 2, 3, 4, 5, 6, 7),),
        frame,
    )
    m.box(hue, (0.48, -0.59, 2.50), (0.66, 0.59, 2.73), frame)
    m.box("monitor-glow", (0.55, -0.45, 1.66), (0.61, 0.45, 2.31), frame)
    m.box("ivory", (0.61, -0.135, 1.87), (0.625, 0.13, 2.09), frame)
    m.box("violet", (0.46, -0.59, 1.27), (0.84, 0.59, 1.49), frame)
    m.beam("bronze", (0.68, -0.23, 1.48), (0.68, -0.23, 1.68), 0.09, frame)
    orb(m, "flight-red", (0.68, -0.23, 1.70), (0.10, 0.10, 0.09), frame)
    for y in (0.15, 0.32):
        orb(m, "lamp-amber", (0.68, y, 1.51), (0.10, 0.07, 0.033), frame)


def arcade(m: Model) -> None:
    terrace(m, "runway-charcoal")
    for x in (-6.8, 6.8):
        for y in (-6.7, 6.7):
            globe_light(m, x, y, 3.98, "lamp-coral")
    m.box("aqua", (-5.63, -5.16, 0.12), (4.12, -4.69, 1.32))
    m.box("navy", (-5.63, -5.15, 0.1), (-5.24, 5.20, 7.15))
    m.box("navy", (-5.61, 4.64, 0.06), (0.88, 5.16, 1.31))
    m.box("royal-yellow", (-5.48, -4.51, 0.09), (3.92, 4.53, 0.15))
    for i in range(7):
        y = -3.74 + i * 1.21
        arcade_machine(m, -3.58, y, 0, ("violet", "flight-red", "aqua")[i % 3])
    for x, y, hue in (
        (1.41, -2.72, "violet"),
        (1.41, -1.14, "aqua"),
        (1.33, 2.62, "flight-red"),
        (3.69, 2.57, "royal-yellow"),
    ):
        arcade_machine(m, x, y, 0, hue)
    for y in (-4.60, 4.60):
        m.box("brick", (4.13, y - 0.31, 0.12), (4.67, y + 0.31, 6.95))
    for side in (-1, 1):
        for x in (-3.8, -1.15, 1.49):
            m.box("brick", (x-.15, side*4.90-.17, 1.26), (x+.15, side*4.90+.17, 7.06))
            m.box("lamp-violet", (x-.19, side*4.90-.20, 6.12), (x+.19, side*4.90+.20, 6.25))
        for index in range(12):
            x = -4.8 + index*.82
            m.box("cobalt_glaze", (x, side*5.11-.07, 1.29), (x+.76, side*5.11+.07, 1.43))
    for ix in range(12):
        for iy in range(10):
            if (ix+iy)%2 == 1:
                x, y = -5.29+ix*.78, -4.32+iy*.87
                m.box("coralstone", (x, y, .151), (x+.75, y+.84, .173))
    for x in (-5.89, -3.6, -1.45, 0.67, 2.77):
        m.box("aqua", (x, -5.59, 7.05), (x + 2.16, 5.58, 7.35))
        m.box("navy", (x, -5.37, 7.35), (x + 1.96, 5.37, 7.42))
    m.box("navy", (4.65, -5.69, 6.06), (4.92, 5.70, 7.54))
    m.box("lamp-green", (4.90, -5.65, 6.11), (4.99, 5.66, 6.24))
    m.box("lamp-cyan", (4.90, -5.65, 7.32), (4.99, 5.66, 7.46))
    sign_text("ARCADE", "lamp-green", 1.98, (5.01, 0, 6.82))
    for y in (-3.87, 0, 3.87):
        m.box("lamp-violet", (5.11, y - 0.58, 0.16), (5.37, y + 0.57, 0.23))
    for y in (-7.07, 7.07):
        m.box("sandstone", (1.31, y - 0.15, 0), (5.61, y + 0.15, 0.54))
    for y in (-1.9, -0.9, 0.1, 1.1, 2.1):
        m.box("ivory", (6.59, y, 0.09), (7.67, y + 0.48, 0.155))


def casino(m: Model) -> None:
    terrace(m, "paving")
    for y in (-5.62, 5.62):
        m.taper("marble", (4.86, y - 1.32, 0.02), (7.24, y + 1.32, 0.58), (0.97, 0.92))
        flowers(m, (6.10, y, 0.47), 0.95, "coral")
    m.box("velvet", (4.40, -1.64, 0.05), (7.85, 1.64, 0.13))
    for z, low, high, mat in (
        (0.05, 5.52, 5.78, "sandstone"),
        (0.34, 5.32, 5.32, "marble"),
        (4.92, 5.30, 5.78, "marble"),
        (5.27, 5.78, 5.78, "marble"),
        (5.66, 5.80, 5.58, "gold"),
    ):
        m.frustum(mat, (0, 0), z, z + (0.29 if z < 4.9 else 0.39), low, high, 48)
    m.frustum("casino-glass", (0, 0), 0.63, 4.92, 4.85, 5.14, 48)
    for i in range(20):
        angle = i * tau / 20
        frame = turn(angle) @ Matrix.Translation((5.12, 0, 0))
        m.frustum("ivory", (0, 0), 0.66, 4.73, 0.29, 0.23, 20, frame)
        m.frustum("marble", (0, 0), 4.68, 4.92, 0.32, 0.32, 24, frame)
        if i % 2 == 1:
            m.box("lamp-amber", (-0.27, -0.33, 3.6), (-0.12, 0.33, 4.33), frame)
    m.box("casino-glass", (4.34, -1.31, 0.49), (5.24, 1.30, 3.66))
    for y in (-1.38, 0, 1.38):
        m.box("gold", (5.19, y - 0.05, 0.51), (5.32, y + 0.05, 3.61))
    m.taper("marble", (4.99, -2.36, 3.58), (6.30, 2.36, 4.39), (0.83, 0.91))
    m.box("velvet", (5.65, -2.29, 3.61), (6.40, 2.29, 3.96))
    facade_lights(m, -2.18, 2.18, 6.42, 3.64, "lamp-amber")
    sign_text("CASINO", "lamp-cyan", 0.91, (6.43, 0, 3.84))
    m.frustum("roul-wood", (0, 0), 5.96, 6.18, 5.63, 5.38, 64)
    m.frustum("roul-wood", (0, 0), 6.18, 6.24, 4.74, 4.57, 64)
    tile_ring(m, ("gold",), 72, 4.90, 5.53, 6.23)
    tile_ring(m, ("ivory", "roul-wood"), 36, 4.53, 4.93, 6.235)
    tile_ring(m, ("flight-red", "roulette-black"), 36, 2.31, 4.57, 6.239)
    tile_ring(m, ("gold",), 72, 2.24, 2.40, 6.272)
    m.frustum("roul-wood", (0, 0), 6.27, 6.36, 2.06, 2.06, 48)
    m.frustum("gold", (0, 0), 6.35, 7.58, 1.14, 0.31, 32)
    orb(m, "gold", (0, 0, 7.81), (0.34, 0.34, 0.38))
    for i in range(4):
        frame = turn(i * pi / 2 + 0.25)
        m.beam("gold", (0.27, 0, 7.52), (1.51, 0, 7.52), 0.13, frame)
        orb(m, "gold", (1.56, 0, 7.52), (0.22, 0.22, 0.22), frame)
    orb(m, "ivory", (2.99, 2.72, 6.49), (0.18, 0.18, 0.19))

    for index in range(36):
        frame = turn(index*tau/36)
        m.beam("brushed_brass", (2.37, 0, 6.29), (4.57, 0, 6.29), .046, frame)
        m.box("ivory", (4.70, -.038, 6.273), (4.83, .038, 6.31), frame)
        orb(m, "lamp-amber", (5.35, 0, 5.98), (.084, .084, .061), frame)
    for x, y in ((-5.56, 5.38), (5.82, -5.44)):
        palm(m, Random(42+int(x)), Vector((x, y, .1)), 3.42, .18, 1.71, False, detailed=True)


def disco(m: Model) -> None:
    terrace(m, "disco-plaza")
    for x in range(12):
        for y in range(11):
            if (3 * x + y) % 5 == 0:
                px, py = x * 0.99 - 5.64, y * 1.25 - 6.26
                dye = ("lamp-violet", "aqua", "navy")[(x + y) % 3]
                m.box(dye, (px, py, 0.075), (px + 0.68, py + 0.69, 0.10))
    m.box("navy", (-5.47, -5.43, 0.14), (4.78, 5.43, 7.49))
    m.box("night-glass", (-5.73, -5.73, 0.65), (4.72, 5.73, 6.12))
    for facing, wall, lower, upper in (
        (0, 4.95, -5.57, 5.57),
        (pi / 2, 5.79, -5.85, 4.91),
    ):
        frame = turn(facing)
        for index in range(8):
            offset = lower + 0.16 + (upper - lower - 0.32) * index / 7
            m.box(
                "lamp-violet",
                (wall, offset - 0.066, 0.45),
                (wall + 0.06, offset + 0.066, 6.4),
                frame,
            )
        for z in (0.53, 5.84, 6.12, 7.45):
            m.box(
                "lamp-cyan",
                (wall - 0.05, lower, z),
                (wall + 0.06, upper, z + 0.13),
                frame,
            )
    for side in range(4):
        frame = turn(side*pi/2)
        for i in range(14):
            y = -5.13 + i*.77
            for k in range(3):
                z = 6.63 + k*.19
                height = (i*3)%5
                if k < height:
                    m.box(("lamp-violet", "lamp-green", "lamp-cyan")[k],
                          (5.95, y, z), (6.01, y+.39, z+.10), frame)
        m.box("teal-roof", (4.70, -5.86, 6.33), (5.96, 5.86, 7.45), frame)
    m.box("navy", (-6.21, -5.92, 7.5), (5.25, 5.92, 7.76))
    m.box("disco-plaza", (-5.95, -5.72, 7.76), (4.98, 5.71, 7.82))
    for x in (-4.73, -2.11, 0.51, 3.13):
        for y in (-4.49, -2.31, -0.13, 2.05, 4.23):
            m.box("night-glass", (x, y, 7.82), (x + 1.9, y + 1.68, 7.88))
    m.box("velvet", (4.91, -2.06, 0.15), (6.80, 2.06, 0.205))
    m.box("night-glass", (4.91, -1.61, 0.20), (5.00, 1.61, 3.52))
    m.box("lamp-cyan", (5.00, -0.065, 0.45), (5.050, 0.065, 3.41))
    m.box("navy", (4.92, -2.70, 4.37), (5.58, 2.70, 5.96))
    facade_lights(m, -2.58, 2.58, 5.61, 4.48, "lamp-violet")
    sign_text("DISCO", "lamp-violet", 1.38, (5.62, 0, 5.22))
    for y in (-5.12, 5.13):
        m.taper("brick", (5.03, y - 0.91, 0.09), (6.49, y + 0.91, 4.64), (0.91, 0.95))
        for z, r in ((1.19, 0.56), (2.53, 0.55), (3.81, 0.39)):
            m.frustum(
                "night-glass",
                (0, 0),
                0,
                0.19,
                r,
                r,
                20,
                Matrix.Translation((6.47, y, z)) @ Matrix.Rotation(pi / 2, 4, "Y"),
            )
    for side in (-1, 1):
        y = side*5.12
        for i in range(11):
            z = .52+i*.34
            m.box("brushed_brass", (6.50, y-.58, z), (6.56, y-.47, z+.041))
            m.box("brushed_brass", (6.50, y+.47, z), (6.56, y+.58, z+.041))
        for i in range(3):
            z = 1.19+i*1.31
            orb(m, "chrome", (6.67, y, z), (.07, .14, .14))
    for i in range(7):
        m.box(("lamp-green", "lamp-cyan", "lamp-violet")[i%3],
              (6.97, -4.77+i*1.48, .09), (7.38, -4.31+i*1.48, .135))
    for x in (-4.32, 3.49):
        for y in (-4.19, 4.19):
            m.frustum("navy", (x, y), 7.84, 8.69, 0.42, 0.33, 12)
            orb(m, "lamp-violet", (x, y, 8.63), (0.27, 0.27, 0.28))
    m.frustum("chrome", (-0.38, 0.92), 7.84, 8.49, 0.14, 0.14, 12)
    orb(m, "chrome", (-0.38, 0.92, 9.01), (0.77, 0.77, 0.77))
    for grade in range(1, 8):
        angle = grade * pi / 8
        for index in range(12):
            azimuth = index * tau / 12
            radius = 0.76 * sin(angle)
            point = (
                -0.38 + radius * cos(azimuth),
                0.92 + radius * sin(azimuth),
                9.01 + 0.76 * cos(angle),
            )
            hue = ("lamp-cyan", "chrome", "lamp-violet", "chrome")[(grade + index) % 4]
            orb(m, hue, point, (0.095, 0.095, 0.095))


def theatre_mask(
    m: Model,
    center: tuple[float, float],
    z: float,
    dye: str,
    smile: bool,
    *,
    rotation: float,
) -> None:
    frame = Matrix.Translation((*center, z)) @ turn(rotation) @ Matrix.Scale(1.39, 4)
    m.taper(dye, (-0.87, -0.99, 0), (0.91, 0.99, 0.23), (0.95, 0.93), frame)
    for x in (-0.42, 0.42):
        orb(m, "night-glass", (x, 0.32, 0.24), (0.18, 0.25, 0.057), frame)
    for i in range(7):
        a = -1 + i / 3
        yy = -0.33 + (0.23 * a * a if smile else -0.18 * a * a)
        orb(m, "night-glass", (a * 0.52, yy, 0.243), (0.13, 0.095, 0.052), frame)


def theatre(m: Model) -> None:
    terrace(m,"paving")
    for x,y in ((-5.92,6.15),(6.12,-6.1)):
        m.taper("marble",(x-.81,y-.81,.04),(x+.81,y+.81,.60),(.97,.97))
        flowers(m,(x,y,.51),.73,"pink")
    outline=[(5.36*cos(i*tau/48),4.85*sin(i*tau/48)) for i in range(48)]
    m.prism("theatre-stone",outline,.11,5.42)
    m.prism("teal-roof",[(x*1.04,y*1.05) for x,y in outline],5.42,5.69)
    for i in range(16):
        angle=i*tau/16
        normal = Vector((cos(angle)/5.36, sin(angle)/4.85)).normalized()
        bearing = atan2(normal.y, normal.x)
        frame = Matrix.Translation((5.36*cos(angle),4.85*sin(angle),0)) @ turn(bearing)
        m.box("marble",(-.25,-.13,.50),(.17,.13,5.18),frame)
        window = frame @ Matrix.Rotation(pi/2,4,"Y")
        for offset in (-.47,.47):
            m.frustum("marble",(-2.64,offset),-.15,.11,.37,.37,24,window)
            m.frustum("optical_glass",(-2.64,offset),.10,.148,.27,.27,24,window)
    # A raked fly loft gives the theatre a taller silhouette over the lobby.
    loft=[(-4.67,-3.8),(1.71,-3.8),(3.35,-2.32),(3.35,2.32),(1.71,3.8),(-4.67,3.8)]
    m.prism("theatre-stone",loft,4.37,7.88)
    m.prism("teal-roof",[(x*1.05,y*1.07) for x,y in loft],7.88,8.17)
    m.prism("sea_glaze",[(x*1.028,y*1.028) for x,y in loft],7.22,7.51)
    m.prism("cobalt_glaze",[(x*1.033,y*1.033) for x,y in loft],5.88,6.11)
    for side in (-1,1):
        for i in range(7):
            x = -4.25+i*.86
            m.box("optical_glass",(x,side*3.81-.038,6.13),(x+.57,side*3.81+.038,7.18))
            m.box("marble",(x-.045,side*3.84-.071,7.15),(x+.62,side*3.84+.071,7.23))
            m.box("sea_glaze",(x-.058,side*3.85-.071,6.13),(x+.62,side*3.85+.071,6.21))
    for i in range(12):
        y=(i-5.5)*.61
        m.beam("sea_glaze",(-4.72,y,8.18),(2.62,y*.91,8.19),.065)
    theatre_mask(m,(-1.46,-1.18),8.20,"violet",True,rotation=.35)
    theatre_mask(m,(.49,.72),8.20,"royal-yellow",False,rotation=-.37)
    m.box("night-glass",(3.97,-2.04,.17),(5.31,2.04,3.30))
    for y in (-2.02,-1.04,0,1.04,2.02):
        m.box("gold",(5.32,y-.041,.24),(5.42,y+.04,3.29))
    m.box("marble",(4.62,-2.68,3.23),(6.50,2.68,4.46))
    m.box("velvet",(5.31,-2.65,3.44),(6.54,2.65,4.06))
    facade_lights(m,-2.56,2.56,6.56,3.46,"lamp-amber")
    sign_text("THEATRE","ivory",.86,(6.57,0,3.77))
    m.box("velvet",(5.39,-1.55,.13),(7.82,1.55,.21))
    for y in (-3.69,3.63):
        m.box("teak",(5.08,y-.47,.13),(5.45,y+.47,2.72))
        m.box("lamp-amber",(5.46,y-.42,1.12),(5.49,y+.42,2.61))
        m.box("violet",(5.49,y-.34,1.24),(5.52,y+.34,2.48))

    for x, y in ((-5.62, -4.96), (-5.37, 4.79)):
        palm(m, Random(73+int(y)), Vector((x, y, .1)), 4.69, .13, 2.20, False, detailed=True)
    for side in (-1, 1):
        for index in range(6):
            x = -4.61+index*1.63
            y = side*6.67
            orb(m, "jade", (x, y, .27), (.55, .61, .29))
            for offset in (-.28, 0, .30):
                orb(m, "lilac", (x+offset, y+.04, .49), (.15, .16, .12))


def render(kind: int, output: Path):
    park = kind in PARK_KINDS
    scene = sprite_scene(61, 61, 42, filmic=True) if park else sprite_scene(36, 36, 24, filmic=True)
    scene.render.resolution_x = scene.render.resolution_y = 1024 if kind in LEISURE_KINDS else 768
    scene.render.threads = 4
    # Cycles registers its settings at runtime.
    cycles = getattr(scene, "cycles")
    cycles.samples = 64 if kind == 76 else 32
    if kind != 76:
        cycles.adaptive_threshold = .05
    cycles.max_bounces = 4
    for name, color in {
        "bark": "#a66136",
        "scar": "#dea457",
        "rib": "#dabf45",
        "vein": "#bada55",
        "coconut": "#fa8722",
        "husk": "#932a14",
        "blade0": "#094e40",
        "blade1": "#137744",
        "blade2": "#43a130",
        "blade3": "#88c82e",
        "blade4": "#cadd42",
        "pink": "#f81a76",
        "coral": "#ee3e24",
        "lilac": "#ff8fb6",
        "teak": "#884125",
        "blue": "#18629c",
        "navy": "#153568",
        "aqua": "#009899",
        "foam": "#c9ffff",
        "velvet": "#b40825",
        "violet": "#81399b",
        "plum": "#633479",
        "sun": "#ffb415",
        "orange": "#fc5e0c",
        "glassblue": "#1d5479",
    }.items():
        material(name, color, rough=.23 if name == "glassblue" else .85)
    for name, color, rough, metal in (
        ("cobalt_glaze", "#234a81", .34, .05),
        ("sea_glaze", "#57b59c", .34, .05),
        ("jade", "#2c805f", .53, 0),
        ("terracotta", "#c47f52", .74, 0),
        ("ivory", "#fff4cf", .57, 0),
        ("coralstone", "#d3b58c", .82, 0),
        ("brushed_brass", "#be912f", .4, .52),
        ("optical_glass", "#286a82", .24, .24),
        ("cerise", "#9a2547", .47, .04),
    ):
        material(name, color, rough=rough, metal=metal)
    if park:
        for name,color,vary,grain in (
            ("park-lawn","#548e40",.22,3.8),("park-path","#c4ad87",.14,1.4),
            ("park-sett","#a6967a",.24,2.1),("park-curb","#bca381",.18,1.2),
            ("park-grout","#625c4f",.21,2.5),("park-soil","#64533b",.27,3.8),
        ):
            material(name,color,rough=.86,vary=vary,grain=grain)
    if kind in LEISURE_KINDS:
        venue_materials()
    water("pool", "#03aab8", 0.44)
    m = Model()
    BUILDERS[kind](m)
    m.finish(
        {
            mat: 0.058
            for mat in (
                "sandstone",
                "fort",
                "coping",
                "teak",
                "blue",
                "deck",
                "marble",
                "gold",
                "bronze",
                "navy",
                "paving",
                "orange",
                "aqua",
            )
        }
    )
    render_frame(output)


def venue_materials() -> None:
    for name, color, roughness, metallic, emission in (
        ("runway-charcoal", "#3c4043", .93, 0, 0),
        ("flight-red", "#d91e29", .43, .13, 0),
        ("landing-gold", "#f2bd32", .81, 0, 0),
        ("cockpit", "#15405a", .26, .14, 0),
        ("rotor", "#1e2b32", .42, .22, 0),
        ("beach-sand", "#d9b581", .94, 0, 0),
        ("wicker", "#c0884a", .86, 0, 0),
        ("straw-trim", "#e2b97e", .85, 0, 0),
        ("canvas-orange", "#df792c", .94, 0, 0),
        ("royal-yellow", "#f3c224", .76, 0, 0),
        ("brick", "#a55e43", .89, 0, 0),
        ("disco-plaza", "#3e2c61", .81, 0, 0),
        ("monitor-glow", "#32e8c1", .36, 0, 1.1),
        ("lamp-coral", "#fa603a", .36, 0, 1.08),
        ("lamp-amber", "#ffc34d", .34, 0, 1.3),
        ("lamp-cyan", "#1cc4ff", .31, 0, .88),
        ("lamp-violet", "#ec53fd", .32, 0, 1.2),
        ("lamp-green", "#83f52c", .37, 0, .98),
        ("casino-glass", "#237783", .24, .17, .12),
        ("roul-wood", "#6f3a1f", .42, .15, 0),
        ("roulette-black", "#1e1a28", .51, .10, 0),
        ("night-glass", "#232a62", .26, .13, 0),
        ("theatre-stone", "#e2decc", .70, 0, 0),
        ("teal-roof", "#19788a", .39, .18, 0),
        ("chrome", "#a0c5dd", .20, .84, 0),
    ):
        material(name, color, rough=roughness, metal=metallic, glow=emission, vary=.15, grain=2.6)


def main():
    with TemporaryDirectory(prefix="island-leisure-") as tmp:
        for filename, columns, kinds in SHEETS:
            if "--leisure-only" in sys.argv and kinds != LEISURE_KINDS:
                continue
            frames = []
            for kind in kinds:
                path = Path(tmp) / f"{kind}.png"
                render(kind, path)
                frames.append(str(path))
            save_sheet(frames, columns, ROOT / "art" / filename)


BUILDERS = {
    23: helicopter_rides,
    24: beach_chairs,
    34: lifeguard_tower,
    72: arcade,
    73: casino,
    74: disco,
    75: theatre,
    76: bed,
    77: court,
    78: grove,
    87: lookout,
}
LEISURE_KINDS = (23, 24, 34, 72, 73, 74, 75)
PARK_KINDS = (76, 77, 78, 87)
SHEETS = (
    ("leisure-facilities.webp", 4, LEISURE_KINDS),
    ("landscape-features.webp", 2, PARK_KINDS),
)

if __name__ == "__main__":
    main()
