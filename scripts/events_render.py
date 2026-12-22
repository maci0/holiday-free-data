"""Render the 14 island event venues in native kind order with Blender.

    blender -b --factory-startup --python scripts/events_render.py

Each 1024-pixel cell has a centered RGBA silhouette and transparent padding.
Native widths are 192, 128 or 96 pixels according to the footprint.
"""

import sys
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, tennis, umbrella, water
from landmark_render import (
    IDENTITY,
    PIXEL,
    ROOT,
    Model,
    material,
    render_frame,
    save_sheet,
)
from palm_render import palm, palm_materials

CELL = 1024
OUTPUT = ROOT / "art/island-events.webp"
CROWD = ("ivory", "lemon", "coral", "aqua", "violet", "navy", "lime", "ochre")


def turn(angle: float) -> Matrix:
    return Matrix.Rotation(angle, 4, "Z")


def event_paints() -> None:
    for key, color in {
        "ivory": "#fff3dd",
        "navy": "#112a50",
        "cobalt": "#2266b1",
        "aqua": "#03aeb5",
        "aqua-dark": "#087485",
        "seafoam": "#cff7e6",
        "lemon": "#ffd041",
        "ochre": "#bd7337",
        "coral": "#f54a39",
        "clay": "#c85b38",
        "rose": "#e33b8c",
        "violet": "#793d96",
        "plum": "#392658",
        "lime": "#cbe15a",
        "court": "#2b805e",
        "seat-green": "#258059",
        "raceway": "#50a7d2",
        "violet-paving": "#892384",
        "court-edge": "#428f78",
        "court-sand": "#d9aa6e",
        "copperdark": "#242f36",
        "teak": "#aa673f",
        "silver": "#a0c7d0",
        "crowd-light": "#efbb87",
        "crowd-warm": "#b07550",
        "crowd-dark": "#643d36",
    }.items():
        material(key, color, rough=.48 if key in {"aqua", "silver", "rose"} else .75,
                 grain=1.8, metal=.36 if key == "silver" else 0)
    material("stage-light", "#fff2be", rough=.23, glow=1.2)
    palm_materials()


def site(m: Model, x: float, y: float, surface: str) -> None:
    cut = 1.5
    outline = ((-x + cut, -y), (x - cut, -y), (x, -y + cut), (x, y - cut),
               (x - cut, y), (-x + cut, y), (-x, y - cut), (-x, -y + cut))
    m.prism("coping", outline, -.55, -.08)
    m.prism(surface, outline, -.08, 0)


def stand(m: Model, x: float, a: float, b: float, rows: int, color: str, density: float,
          rng: Random, frame: Matrix = IDENTITY, pitch: float = 2.35) -> None:
    """Bleachers climb away from the field, with aisle gaps and colored crowd dots."""
    for row in range(rows):
        edge, high = x + pitch * row, .65 + 1.26 * (row + 1)
        m.box("cobalt", (edge, a, .10), (edge + pitch, b, high), frame)
        m.box("paving", (edge, a+.15, high-.22), (edge + pitch, b-.15, high), frame)
        for end in (a, b):
            m.box("raceway", (edge, end-.17, high-.55),
                  (edge+pitch, end+.17, high+.15), frame)
        m.box("ivory", (edge, a, high-.16), (edge+.24, b, high+.05), frame)
        if row % 2 == 0:
            m.box("navy", (edge+.73, a+.2, high), (edge+pitch-.19, b-.2, high+.09), frame)
        seats = int((b-a-1)/1.55)
        for pos in range(seats):
            y = a + 1.25 + pos * (b-a-1.8) / seats
            if abs(y-(a+b)/2) < .85 and b-a > 19:
                continue
            m.box(color, (edge+1.05, y-.58, high), (edge+1.92, y+.58, high+.33), frame)
            if density > rng.random():
                dot = rng.choice(CROWD)
                m.frustum(dot, (edge+1.45, y), high+.28, high+1.23, .58, .39, 8, frame)
    back, z = x + pitch * rows - .11, .65 + 1.26 * rows
    for i in range(int((b-a)/3.5)+1):
        y = a + i*(b-a)/int((b-a)/3.5)
        m.beam("ivory", (back, y, z), (back, y, z+1.25), .19, frame)
    m.beam("ivory", (back, a, z+1.2), (back, b, z+1.2), .27, frame)
    for edge in (a, b):
        m.beam("silver", (x, edge, 1.57), (back, edge, z+1.42), .32, frame)


def event_stand(m: Model, start: float, a: float, b: float, cloth: str, occupied: bool,
                rng: Random, frame: Matrix) -> None:
    """Give the small outdoor stands a clear stepped profile at map scale."""
    pitch = 2.30
    rise = 2.08
    rows = 5
    seats = max(2, int((b-a-1) / 2.05))
    for row in range(rows):
        front = start + pitch * row
        top = 1.18 + rise * row
        m.box("navy", (front, a, .04), (front+pitch, b, top), frame)
        m.box("cobalt", (front, a-.08, .12), (front+pitch, b+.08, top-.18), frame)
        for end in (a, b):
            m.box("raceway", (front-.04, end-.25, top-.36),
                  (front+pitch+.04, end+.25, top+.15), frame)
            m.beam("ivory", (front, end, top+.18), (front, end, top+1.14), .16, frame)
        m.box("silver", (front-.07, a-.08, top-.20), (front+.43, b+.08, top+.08), frame)
        for i in range(seats):
            y = a + .98 + i * (b-a-1.95) / (seats-1)
            if b-a > 23 and abs(y-(a+b)/2) < 1.0:
                continue
            m.box(cloth, (front+.78, y-.87, top-.01), (front+1.99, y+.87, top+.27), frame)
            m.box("ivory", (front+1.88, y-.84, top+.14), (front+2.13, y+.84, top+.62), frame)
            if not occupied or rng.random() < .13:
                continue
            jacket = rng.choice(CROWD)
            skin = rng.choice(("crowd-light", "crowd-warm", "crowd-dark"))
            m.frustum(jacket, (front+1.20, y), top+.21, top+1.21, .88, .63, 8, frame)
            m.frustum(skin, (front+1.13, y), top+1.19, top+1.98, .41, .40, 8, frame)
            if row == rows-1 and i % 4 == 1:
                x = front + 1.02
                m.beam("ivory", (x, y, top+1.1), (x, y, top+3.0), .14, frame)
                m.solid(jacket, ((x, y, top+2.95), (x, y+1.4, top+2.77),
                                 (x, y+1.19, top+2.21), (x, y, top+2.38)),
                        ((0, 1, 2, 3),), frame)
    rear = start + pitch * rows - .06
    height = 1.18 + rise * (rows-1)
    m.box("cobalt", (rear-.17, a-.10, height-.73), (rear+.12, b+.10, height+.53), frame)
    for y in range(int(a)+2, int(b)-1, 4):
        m.box("raceway", (rear+.09, y-.19, .25), (rear+.18, y+.19, height-.79), frame)
    m.beam("silver", (rear, a, height+1.05), (rear, b, height+1.05), .27, frame)
    for i in range(max(3, int((b-a)/4))):
        y = a + i * (b-a) / (max(3, int((b-a)/4))-1)
        m.beam("silver", (rear, y, height), (rear, y, height+1.05), .23, frame)


def tent(m: Model, x: float, y: float, w: float, d: float, z: float, color: str,
         frame: Matrix = IDENTITY) -> None:
    m.taper(color, (x-w, y-d, z), (x+w, y+d, z+3.5), (.20, .12), frame)
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = x+sx*(w-.35), y+sy*(d-.35)
            m.frustum("ivory", (px, py), 0, z+.07, .28, .22, 10, frame)
            m.frustum("coping", (px, py), .03, .33, .55, .45, 10, frame)
        for i in range(7):
            dx = x + ((2*i+1)/7-1)*w
            m.beam("ivory", (dx, y+sx*d, z+.03), (x+(dx-x)*.20, y+sx*d*.12, z+3.51),
                   .14, frame)


def pennants(m: Model, a: tuple[float, float], b: tuple[float, float], z: float,
             colors: tuple[str, ...], frame: Matrix = IDENTITY) -> None:
    for x, y in (a, b):
        m.frustum("silver", (x, y), .08, z+1, .28, .17, 10, frame)
        m.frustum("gold", (x, y), z+.88, z+1.3, .27, .17, 10, frame)
    count = max(3, round((Vector(b) - Vector(a)).length / 3.9))

    def cable(t: float) -> tuple[float, float, float]:
        return (a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t, z - 7*t*(1-t))

    for i in range(count):
        left, right = cable(i/count), cable((i+1)/count)
        m.beam("silver", left, right, .15, frame)
        tip = cable((i+.67)/count)
        m.solid(colors[i % len(colors)], (cable((i+.1)/count), cable((i+.81)/count),
                                        (tip[0]+.22, tip[1]+.29, tip[2]-1.80)), ((0, 1, 2),), frame)


def spotlights(m: Model, x: float, y: float, z: float, frame: Matrix = IDENTITY) -> None:
    m.frustum("silver", (x, y), .03, z, .58, .32, 12, frame)
    m.box("navy", (x-.52, y-2.64, z-.55), (x+.52, y+2.64, z+1.40), frame)
    for col in range(4):
        w = y + col*1.21 - 2.24
        for high in (z-.30, z+.54):
            for face in (-1, 1):
                m.beam("stage-light", (x+face*.50, w+.42, high+.30),
                       (x+face*.75, w+.42, high+.36), .67, frame, depth=.57)


def large_flag(m: Model, x: float, y: float, height: float, color: str, frame: Matrix = IDENTITY) -> None:
    m.frustum("silver", (x, y), .08, height+.4, .3, .16, 10, frame)
    for stripe, ink in enumerate((color, "ivory", color)):
        points = [(x+.2*sin(i*.9)+stripe*.045, y+i*.77, height-stripe*1.03-z
                   - .65*sin(i*pi/15)) for i in range(9) for z in (0, 1.03)]
        faces = [(i, i+2, i+3, i+1) for i in range(0, 16, 2)]
        m.solid(ink, points, faces, frame, smooth=True)


def stadium(m: Model, championship: bool) -> None:
    rng = Random(111)
    site(m, 48, 48, "paving")
    m.box("court-edge", (-25, -33, 0), (25, 33, .13))
    tennis(m, -21, -31, 42, 62, "court")
    for x in (-39, 39):
        for y in (-39, 39):
            m.box("seat-green", (x-7, y-6, .01), (x+7, y+6, .09))
            for dx in (-5.6, 5.6):
                m.beam("ivory", (x+dx, y-4.45, .1), (x+dx, y+4.45, .1), .18)
            for dy in (-4.45, 0, 4.45):
                m.beam("ivory", (x-5.6, y+dy, .1), (x+5.6, y+dy, .1), .18)
            for dx in (-6.7, 6.7):
                for dy in (-5.6, 5.6):
                    m.frustum("silver", (x+dx, y+dy), .10, 1.13, .14, .13, 8)
    for x in (-23, 23):
        for y in (-29, 29):
            m.box("ivory", (x-.38, y-.38, .13), (x+.38, y+.38, .24))
    for side in range(4):
        frame = turn(side*pi/2)
        front = side in (0, 1)
        baseline = side % 2
        x = 35 if baseline else 27.4
        ranges = ((-31, -5), (5, 31)) if front and not baseline else ((-31, 31),)
        for a, b in ranges:
            stand(m, x, a, b, (2 if baseline else 3) if front else (3 if baseline else 6),
                  "aqua" if championship else "seat-green",
                  .77 if championship else 0.0, rng, frame)
        if not front:
            roof_x = 42 if baseline else 40
            for y in (-18, 18):
                tent(m, roof_x, y, 4.65 if baseline else 7.8, 10.4, 11.0 if baseline else 14.2,
                     "ivory" if baseline else ("coral" if championship else "aqua"), frame)
            if championship:
                large_flag(m, 44, -29, 24.5, "coral" if baseline else "aqua", frame)
                large_flag(m, 44, 25, 24.5, "lemon", frame)
        if championship:
            for y in (-23, -15, -7, 7, 15, 23):
                m.box("navy", (x-1.4, y-2.9, .15), (x-1.1, y+2.9, 1.39), frame)
                m.box("lemon", (x-1.45, y-1.95, .74), (x-1.39, y+1.95, .94), frame)
    for x, y in ((-37, -37), (-37, 38), (37, -38), (37, 38)):
        spotlights(m, x, y, 18.5)
    for x, y in ((-42, -40), (41, 41), (-42, 42), (42, -42)):
        umbrella(m, x, y, "coral" if championship else "aqua")
        m.frustum("teak", (x, y), .05, 1.48, 1.44, 1.72, 16)
    for y in (-32, 32):
        for x in (-45.5, 45.5):
            m.box("hedge", (x-1.2, y-3.35, 0), (x+1.2, y+3.35, 1.16))
    for y in (-40, 40):
        m.box("navy", (-9.8, y-.35, 0), (9.8, y+.35, 5.65))
        m.box("gold" if championship else "silver", (-10, y-.43, 5.32), (10, y+.43, 5.82))
        for x in (-5.2, -.8, 3.7):
            for dy in (-.36, .36):
                m.box("lemon" if championship else "ivory", (x, y+dy-.12, 2.56),
                      (x+2.23, y+dy+.12, 4.05))


def stair(m: Model, x: float, y: float, width: float, z: float, frame: Matrix = IDENTITY) -> None:
    for i in range(3):
        m.box("coping", (x+i*.85, y-width, .04), (x+(i+1)*.85, y+width, z*(3-i)/3), frame)


def surfboard(m: Model, x: float, y: float, angle: float, color: str, sail: bool = False) -> None:
    frame = Matrix.Translation((x, y, .12)) @ turn(angle)
    outline = [(-3.6, 0), (-2.83, -.72), (-.3, -1.0), (2.58, -.66), (3.72, -.24),
               (3.97, 0), (3.72, .24), (2.58, .66), (-.3, 1.0), (-2.83, .72)]
    m.prism("ivory", outline, 0, .36, frame)
    m.prism(color, [(u*.94, v*.83) for u, v in outline], .34, .39, frame)
    m.box("ivory", (-2.74, -.14, .39), (3.34, .14, .43), frame)
    if sail:
        triangles = (
            (((-.57, 0, 1.0), (-4.2, 0, 1.38), (-2.8, 0, 3.4), (-.76, 0, 3.7)), color),
            (((-.76, 0, 3.7), (-2.8, 0, 3.4), (-2.0, 0, 4.73), (-.86, 0, 5.05)), "ivory"),
            (((-.86, 0, 5.05), (-2.0, 0, 4.73), (-1.32, 0, 6.9), (-1.08, 0, 7.42)), color),
            (((-.76, 0, 3.7), (-.86, 0, 5.05), (-1.08, 0, 7.42), (-1.04, -.31, 4.7)), "seafoam"),
        )
        for point, ink in triangles:
            m.solid(ink, point, ((0, 1, 2, 3),), frame)
        m.beam("silver", (-.53, 0, .35), (-1.08, 0, 7.50), .19, frame)
        m.beam("navy", (-.82, -.02, 3.48), (-3.75, -.02, 1.95), .19, frame)


def shore(m: Model) -> None:
    water("lagoon", "#079ea9", .23)
    water("shallows", "#65cdb7", .15)
    xs = [i*94/66-47 for i in range(67)]
    edges = [6.3 + .71*sin(x*.16) + .54*sin(x*.49) for x in xs]
    for index, (mat, spread, height) in enumerate((
        ("lagoon", 0, .06), ("shallows", 2.7, .09), ("seafoam", .75, .11),
    )):
        inner = [(x, y + spread) for x, y in zip(xs, edges)]
        outer = [(x, y + (.06*sin(x*.59) if index == 2 else 0)) for x, y in zip(xs, edges)] if index else [
            (47, 15.65), (-47, 15.65)
        ]
        if index:
            outer.reverse()
        m.prism(mat, [*inner, *outer], .01, height)
    for i in range(18):
        x = i*5.13-44
        y = 12.35+1.18*sin(x*.36)
        m.beam("seafoam", (x, y, .083), (x+1.8+.7*sin(x), y+.11, .086), .17)


def beach(m: Model, surfing: bool) -> None:
    rng = Random(117 if surfing else 113)
    site(m, 48, 16, "sand")
    facing = turn(-pi/2)
    if surfing:
        shore(m)
        for n, x in enumerate((-35, -23, -11, 1, 13)):
            surfboard(m, x, (10.2, 12.3, 10.9)[n%3], pi*.15*(-1)**n,
                      ("coral", "lemon", "violet", "coral", "cobalt")[n], True)
        for n, x in enumerate((-20, -13, -6, 1, 8, 15, 22)):
            surfboard(m, x, 2, pi/2 + (n-3)*.06, ("violet", "aqua", "coral", "lemon")[n%4])
        tent(m, 38, 2.7, 5.0, 4.8, 8.2, "coral")
        m.box("deck", (30.5, -3.35, .02), (44, 8, .58))
        for i in range(12):
            x = 31.0+i*1.13
            m.beam("teak", (x, -3.29, .58), (x, 7.94, .58), .1)
        for step, x in zip((1, 2.1, 1.36), (33, 36.1, 39.2)):
            m.box("aqua", (x-1.5, -3, .58), (x+1.5, .58, .62+step))
            m.box("ivory", (x-1.44, -2.92, .62+step), (x+1.44, .50, .80+step))
        for x in (-44.8, 44.8):
            large_flag(m, x, -11, 12, "lemon" if x < 0 else "aqua")
        palm(m, rng, Vector((-43, 1.5, 0)), 10.15, .10, 5.55, False, detailed=True)
    else:
        # The volleyball court uses the same net mesh, rotated into the long sand pad.
        site_parts = set(m.parts)
        tennis(m, -7.8, -30, 15.6, 60, "sand")
        court_turn = Matrix.Translation((0, 1.65, 0)) @ turn(pi/2)
        for key in m.parts.keys() - site_parts:
            bm, _ = m.parts[key]
            for vertex in bm.verts:
                vertex.co = court_turn @ vertex.co
        # The sand pad and painted lines are distinct materials in the tennis helper.
        for x in (-39, 39):
            tent(m, x, 5.75, 5.6, 4.0, 6.7, "aqua" if x < 0 else "coral")
            umbrella(m, x+1.1, .5, "lemon" if x < 0 else "coral")
        for x in (-32, 32):
            large_flag(m, -13.1, x, 11.6, "coral" if x < 0 else "aqua", facing)
    for a, b in ((-42, -15.3), (-13.1, 13.1), (15.3, 42)):
        event_stand(m, 3.50, a, b, "aqua" if surfing else "seat-green", surfing, rng, facing)
    for aisle in (-14.2, 14.2):
        for row in range(5):
            x = 3.50 + row*2.30
            m.box("raceway", (x, aisle-1.07, .06),
                  (x+2.30, aisle+1.07, 1.08+row*2.08), facing)
            m.beam("ivory", (x+.04, aisle-.99, 1.09+row*2.08),
                   (x+.04, aisle+.99, 1.09+row*2.08), .13, facing)
    pennants(m, (-43, -15.3), (43, -15.3), 11.6, ("coral", "lemon", "aqua", "ivory"))
    for x in (-44, 44):
        m.frustum("teak", (x, -13), .05, 1.5, .95, .73, 12)


def crown(m: Model, x: float, z: float) -> None:
    m.box("gold", (x-.24, -4.15, z), (x+.24, 4.15, z+.75))
    for i in range(5):
        y = i*1.72-3.44
        height = 3.60-abs(i-2)*.52
        for k in (-1, 1):
            m.beam("gold", (x, y+k*.89, z+.45), (x, y, z+height), .42)
        m.frustum("lemon", (x, y), z+height-.08, z+height+.48, .42, .17, 12)


def runway(m: Model, pageant: bool) -> None:
    rng = Random(123 if pageant else 121)
    site(m, 32, 16, "paving")
    m.box("violet-paving", (10.5, -14.6, .01), (30.7, 14.6, .15))
    trim, carpet, backdrop = ("gold", "violet", "plum") if pageant else ("silver", "rose", "navy")
    m.box("navy", (-29, -11.3, .04), (-16, 11.3, 2.4))
    m.box("navy", (-16, -3.95, .04), (19, 3.95, 2.4))
    m.frustum("navy", (22.4, 0), .04, 2.40, 6.62, 6.62, 32)
    m.box(carpet, (-28.9, -11.15, 2.39), (-16, 11.15, 2.55))
    m.box(carpet, (-16, -3.7, 2.39), (19, 3.7, 2.55))
    m.frustum(trim, (22.4, 0), 2.38, 2.53, 6.54, 6.54, 32)
    m.frustum("raceway", (22.4, 0), 2.52, 2.58, 6.17, 6.17, 32)
    m.frustum("silver", (22.4, 0), 2.58, 2.62, 5.60, 5.60, 32)
    m.frustum("raceway", (22.4, 0), 2.62, 2.65, 5.42, 5.42, 32)
    for i in range(16):
        angle = tau*i/16
        x, y = 22.4+5.86*cos(angle), 5.86*sin(angle)
        m.frustum("stage-light", (x, y), 2.58, 2.73, .15, .14, 8)
    for x, y in ((16.5, -11.6), (26.9, 11.6), (27.8, -10.1)):
        m.frustum("gold", (x, y), .14, 6.9, .27, .16, 10)
        m.frustum("navy", (x, y), 6.8, 7.36, .52, .45, 10)
        m.frustum("stage-light", (x, y), 7.13, 7.57, .36, .34, 10)
    for y in (-3.97, 3.97):
        m.beam(trim, (-15.9, y, 2.41), (19, y, 2.41), .38)
        for i in range(11):
            x = i*3.28-14.3
            m.box("stage-light", (x-.19, y-.22, 2.48), (x+.19, y+.22, 2.61))
    stair(m, 28.15, 0, 2.40, 2.4)
    m.box(backdrop, (-28.5, -11.6, 2.5), (-26.75, 11.6, 12.3 if pageant else 10.7))
    for i in range(13):
        y = i*1.7-10.2
        m.beam(trim if i in (0, 12) else carpet, (-26.66, y, 2.62), (-26.66, y, 9.4),
               .42 if i in (0, 12) else .23)
    m.box(trim, (-28.85, -11.87, 9.75), (-26.54, 11.87, 10.2))
    for y in (-10.7, 10.7):
        spotlights(m, -21.5, y, 13.6)
        m.box("navy", (-19.8, y-1.0, 2.53), (-17.8, y+1.0, 5.3))
        m.box("silver", (-17.79, y-.7, 2.82), (-17.65, y+.7, 4.94))
    if pageant:
        crown(m, -26.37, 10.3)
        for x, y in ((-10, -12), (-10, 12), (24, -11.6), (24, 11.6)):
            m.frustum("marble", (x, y), .04, .94, 1.15, 1.33, 14)
            for j in range(7):
                t = j*tau/7
                m.frustum("rose" if j%2 else "ivory", (x+.85*cos(t), y+.85*sin(t)), .94,
                          1.52+.26*sin(t), .39, .25, 8)
        for i, x in enumerate((-24.3, -21.5, -18.7)):
            z = (3.88, 4.49, 3.33)[i]
            m.box("gold", (x-1.15, -1.8, 2.54), (x+1.15, 1.8, z))
            m.box("ivory", (x-1.11, -1.76, z), (x+1.11, 1.76, z+.23))
    else:
        # Angled portal panels leave a dark opening onto the polished runway.
        for y in (-5.6, 5.6):
            sign = y/5.6
            m.solid("violet", ((-26, y-sign*1.8, 2.52), (-24, y+sign*2.5, 2.52),
                               (-24, y+sign*.8, 10.8), (-26, y-sign*2.3, 8.9)), ((0, 1, 2, 3),))
            m.beam("stage-light", (-24, y+sign*2.5, 2.52), (-24, y+sign*.8, 10.8), .30)
    for angle in (pi/2, -pi/2):
        frame = turn(angle)
        event_stand(m, 4.18, -19.9, 12.5, "violet" if pageant else "seat-green", pageant, rng, frame)
        u = frame @ Vector((12.88, 19.3, 0))
        umbrella(m, u.x, u.y, "violet" if pageant else "rose")


def render(kind: int, path: Path, *, resolution: int = CELL, samples: int = 80) -> None:
    scene = sprite_scene(128, 128, 64, filmic=True)
    camera = scene.camera
    assert camera and isinstance(camera.data, bpy.types.Camera)
    scene.render.resolution_x = scene.render.resolution_y = resolution
    scene.render.threads = 6
    cycles = getattr(scene, "cycles")  # noqa: B009  # Cycles settings register at runtime.
    cycles.samples = samples
    cycles.adaptive_threshold = .047
    cycles.max_bounces = 4
    event_paints()

    model = Model()
    if kind <= 112:
        stadium(model, kind == 112)
        rotation, width = 0, 192
    elif kind <= 120:
        beach(model, kind >= 117)
        rotation, width = (kind-113)*pi/2, 128
    else:
        runway(model, kind >= 123)
        rotation, width = (kind-121)%2*pi/2, 96
    objects = model.finish({color: .045 for color in ("paving", "ivory", "silver", "navy", "gold", "coping")})
    matrix = turn(rotation)
    for obj in objects.values():
        obj.matrix_world = matrix

    graph = bpy.context.evaluated_depsgraph_get()
    view = camera.matrix_world.inverted() @ matrix
    points = []
    for obj in objects.values():
        mesh = obj.evaluated_get(graph).data
        assert isinstance(mesh, bpy.types.Mesh)
        points.extend(view @ vertex.co for vertex in mesh.vertices)
    left, right = min(p.x for p in points), max(p.x for p in points)
    bottom, top = min(p.y for p in points), max(p.y for p in points)
    assert abs((right-left)/PIXEL - width) < 4 and top-bottom < width*PIXEL, kind
    span = max(right-left, top-bottom) / .88
    camera.data.ortho_scale = span
    camera.data.shift_x = (left+right) / (2*span)
    camera.data.shift_y = (bottom+top) / (2*span)
    render_frame(path)


def main() -> None:
    with TemporaryDirectory(prefix="holiday-events-") as tmp:
        frames = []
        for kind in range(111, 125):
            path = Path(tmp) / f"{kind}.png"
            render(kind, path)
            frames.append(str(path))
        save_sheet(frames, 4, OUTPUT)


if __name__ == "__main__":
    main()
