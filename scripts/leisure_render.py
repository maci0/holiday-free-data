"""Render leisure and landscape miniatures with the resort camera in Blender."""

import sys
from collections.abc import Callable
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, water
from landmark_render import ROOT, Model, material, render_frame, save_sheet
from leisure_models import TERRACE, VENUES, flowers, orb, terrace, tile_ring, turn, venue_materials
from palm_render import palm
from venue_animation import SHOWS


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


def paint(kind: int) -> None:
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
    if kind in PARK_KINDS:
        for name,color,vary,grain in (
            ("park-lawn","#548e40",.22,3.8),("park-path","#c4ad87",.14,1.4),
            ("park-sett","#a6967a",.24,2.1),("park-curb","#bca381",.18,1.2),
            ("park-grout","#625c4f",.21,2.5),("park-soil","#64533b",.27,3.8),
        ):
            material(name,color,rough=.86,vary=vary,grain=grain)
    else:
        venue_materials()
    water("pool", "#03aab8", 0.44)


def draw(scene: bpy.types.Scene, model: Model, output: Path, samples: int) -> None:
    scene.render.threads = 4
    # Cycles registers its settings at runtime.
    cycles = getattr(scene, "cycles")
    cycles.samples = samples
    if samples < 64:
        cycles.adaptive_threshold = .05
    cycles.max_bounces = 4
    model.finish(dict.fromkeys(BEVELED, .058))
    render_frame(output)


def render(kind: int, output: Path, phase: int | None = None) -> None:
    park = kind in PARK_KINDS
    scene = sprite_scene(61, 61, 42, filmic=True) if park else sprite_scene(36, 36, 24, filmic=True)
    scene.render.resolution_x = scene.render.resolution_y = 768 if park else 1024
    paint(kind)
    model = Model()
    BUILDERS[kind](model, *(() if phase is None else (phase,)))
    draw(scene, model, output, 64 if kind == 76 else 32)


def render_show(first: int, phase: int, size: tuple[int, int], scale: int, output: Path) -> None:
    """Render one animation frame as a window onto its venue.

    The game places the frame by its offset from the front tile of the venue. The terrace
    spans 126 map pixels and its lowest corner touches the front edge of that tile.
    """
    kind, left, top = SHOWS[first]
    width, height = size
    unit = 126 / (2*TERRACE*sqrt(2))  # map pixels per camera unit
    foot = sqrt(2)*(TERRACE - .08)/2 + .7*sqrt(3)/2
    scene = sprite_scene(36, 36, 24, filmic=True)
    assert scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.resolution_x, scene.render.resolution_y = width*scale, height*scale
    span = max(width, height)/unit
    scene.camera.data.ortho_scale = span
    scene.camera.data.shift_x = (left + 32 + width/2 - 63)/unit/span
    scene.camera.data.shift_y = ((64 - (top + 23 + height/2))/unit - foot)/span
    paint(kind)
    model = Model()
    VENUES[kind](model, phase)
    draw(scene, model, output, 32)


def main() -> None:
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


BUILDERS: dict[int, Callable[..., None]] = {**VENUES, 76: bed, 77: court, 78: grove, 87: lookout}
BEVELED = ("sandstone", "fort", "coping", "teak", "blue", "deck", "marble", "gold", "bronze", "navy", "paving", "orange",
           "aqua", "dice", "cabinet")
LEISURE_KINDS = (23, 24, 34, 72, 73, 74, 75)
PARK_KINDS = (76, 77, 78, 87)
SHEETS = (
    ("leisure-facilities.webp", 4, LEISURE_KINDS),
    ("landscape-features.webp", 2, PARK_KINDS),
)

if __name__ == "__main__":
    main()
