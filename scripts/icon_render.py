"""Render the toolbar and window controls as small painted metal reliefs."""

import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import IDENTITY, MATERIALS, ROOT, Model, material, render_frame, save_sheet, setup, socket, sphere
from village_render import model_for, palette

ART = ROOT / "art"
NAMES = tuple(g.attrib["id"] for g in ElementTree.parse(ART / "menu-icons.svg").getroot().findall("{*}g"))
PAINT = {
    "ink": "#20292b",
    "pine": "#155a42",
    "mint": "#639a45",
    "field": "#86aa25",
    "paper": "#f5e4c2",
    "brass": "#d99838",
    "honey": "#ffcf63",
    "rim": "#774426",
    "tile": "#b54128",
    "scarlet": "#d93729",
    "lagoon": "#137a84",
    "ocean": "#153953",
    "sky": "#68bac3",
    "tin": "#a1b4b5",
    "steel": "#485b62",
    "white": "#f5faf2",
    "walnut": "#6d3823",
    "sand": "#d39c5c",
    "leather": "#b26932",
    "asphalt": "#38454a",
    "gunmetal": "#2e4249",
    "silver": "#c4d3cc",
    "gold-edge": "#f6c565",
    "emerald": "#2f805a",
    "cloth": "#ad3528",
    "rubber": "#263235",
    "folder-gold": "#fbb632",
    "folder-edge": "#a64a14",
    "coin-gold": "#f4b328",
    "coin-glint": "#ffe891",
    "map-green": "#67b745",
    "map-blue": "#52b5dc",
    "car-red": "#e51e29",
}


def turn(angle):
    return Matrix.Rotation(angle, 4, "Z")


class Badge(Model):
    def prism(self, mat, outline, z0, z1, m=IDENTITY, part=None):
        # Screen-space silhouettes can wind either way. Keep the painted face toward the camera.
        if sum(x * v - y * u for (x, y), (u, v) in zip(outline, outline[1:] + outline[:1])) < 0:
            outline = outline[::-1]
        super().prism(mat, outline, z0, z1, m, part)

    def plate(self, mat, x, y, w, h, z=0, depth=1, transform=IDENTITY):
        self.box(mat, (x - w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z + depth), transform)

    def disc(self, mat, r, z=0, x=0, y=0, depth=1):
        self.frustum(mat, (x, y), z, z + depth, r, r, 48)

    def ring(self, mat, outer, inner, z, depth, x=0, y=0):
        n = 72
        edge = min(depth, outer - inner) * .26
        profile = ((inner+edge, z), (outer-edge, z), (outer, z+edge), (outer, z+depth-edge),
                   (outer-edge, z+depth), (inner+edge, z+depth), (inner, z+depth-edge), (inner, z+edge))
        circle = [(math.cos(i*math.tau/n), math.sin(i*math.tau/n)) for i in range(n)]
        points = [(x+r*u, y+r*v, h) for r, h in profile for u, v in circle]
        faces = []
        for i in range(len(profile)):
            lo, hi = i*n, ((i+1) % len(profile))*n
            for j in range(n):
                k = (j+1) % n
                faces.append((lo+j, lo+k, hi+k, hi+j))
        self.solid(mat, points, faces, smooth=True, part=f"ring-{mat}")

    def rod(self, mat, x, y, u, v, width, z=1):
        self.beam(mat, (x, y, z), (u, v, z), width, depth=min(width, 1.5))

    def emboss(self, face, edge, outline, z, depth, transform=IDENTITY, inset=.82):
        self.prism(edge, outline, z, z + depth * .63, transform)
        self.prism(face, [(x * inset, y * inset) for x, y in outline],
                   z + depth * .57, z + depth, transform)

    def bar(self, face, edge, x, y, w, h, z=0, depth=2, transform=IDENTITY):
        self.taper(edge, (x-w/2, y-h/2, z), (x+w/2, y+h/2, z+depth*.72),
                   (.94, .84), transform)
        self.taper(face, (x-w*.466, y-h*.413, z+depth*.68), (x+w*.466, y+h*.413, z+depth),
                   (.95, .87), transform)

    def rivet(self, x, y, z, radius=.59):
        self.frustum("gunmetal", (x, y), z-.08, z+.13, radius, radius, 16)
        self.frustum("gold-edge", (x, y), z+.1, z+.37, radius*.77, radius*.64, 16)
        self.plate("rim", x, y, radius*.93, .13, z+.37, .055)

    def arrow(self, mat, angle=0):
        points = [(-9, -2), (0, 7), (9, -2), (5, -5.8), (0, -0.7), (-5, -5.8)]
        self.emboss(mat, "gunmetal", points, 0, 2.7, turn(angle), inset=.89)
        for side in (-1, 1):
            self.beam("silver", (side*.08, 5.3, 2.74), (side*6.8, -1.45, 2.74), .35, turn(angle))


def notebook(m: Badge, name):
    if name == "folder":
        outline = [(-10, -6.5), (-10, 5.5), (-9, 6.7), (-8.6, 8), (-2.8, 8), (-1.4, 6.7), (10, 6.7),
                   (10, -6.5), (9, -7.5), (-9, -7.5)]
        frame = turn(-.12)
        m.prism("folder-edge", outline, -2.2, -.75, frame)
        m.prism("folder-gold", outline, -.75, -.4, frame)
        for i in range(3):
            paper = Matrix.Translation((.65, 1.35, 0)) @ turn(.19 - .09 * i)
            m.plate("paper", 0, 0, 16.5, 13.7, -1 + i * .6, .48, paper)
        face = [(-10, -6.7), (-8.95, -7.65), (9, -7.65), (10, -6.6), (10, 3.3),
                (8.95, 4.15), (-9.15, 3.36), (-10, 2.5)]
        m.prism("folder-edge", face, .5, 1.62)
        m.prism("folder-gold", face, 1.62, 2.34)
        m.bar("paper", "folder-edge", -4.6, .35, 7.1, 2.85, 2.34, .52)
        m.plate("folder-edge", -5.06, .72, 4.6, .34, 2.86, .13)
        m.plate("folder-edge", -5.9, .08, 2.9, .26, 2.86, .13)
        for i in range(27):
            m.plate("gold-edge", (i-13)*.68, -6.6, .44, .14, 2.34, .1)
        m.plate("rim", 4, -4.7, 6.1, 0.52, 2.34, 0.18)
        m.bar("gold-edge", "rim", 4.85, -4.69, 6.9, 1.36, 2.34, .92)
        for x in (2.1, 7.6):
            m.rivet(x, -4.69, 3.25, .37)
        for y in (-4.5, -3.5, -2.5, -1.5, -.5, .5, 1.5, 2.5):
            m.plate("paper", -9.26, y, .25, .52, 2.34, .17)
        return
    if name == "news":
        page = turn(.14)
        for i in range(3):
            m.plate("paper", 0, .16*i, 15.8, 18.4, -.88 + .31*i, .28, turn(.12*i-.16))
        m.plate("steel", 0, 0, 16.35, 18.1, -.21, .54, page)
        m.plate("paper", 0, 0, 15.9, 17.8, .33, .56, page)
        m.plate("ocean", 0, 5.69, 13.55, 3.85, .9, .17, page)
        # Block lettering stays clear on the pressed masthead.
        for column, letter in enumerate((
            ((0, 0), (.48, 0), (.48, 1.37), (1.4, 0), (1.9, 0), (1.9, 2.2),
             (1.42, 2.2), (1.42, .82), (.5, 2.2), (0, 2.2)),
            ((0, 0), (1.8, 0), (1.8, .46), (.49, .46), (.49, .9), (1.52, .9), (1.52, 1.32),
             (.49, 1.32), (.49, 1.74), (1.8, 1.74), (1.8, 2.2), (0, 2.2)),
            ((0, 2.2), (.36, 0), (.83, 0), (1.27, 1.16), (1.71, 0), (2.17, 0), (2.53, 2.2),
             (2, 2.2), (1.85, .89), (1.49, 1.94), (1.05, 1.94), (.69, .89), (.52, 2.2)),
            ((0, 0), (1.89, 0), (1.89, 1.32), (.51, 1.32), (.51, 1.74), (1.89, 1.74),
             (1.89, 2.2), (0, 2.2), (0, .89), (1.38, .89), (1.38, .46), (0, .46)),
        )):
            x = -5.6 + column*3.05
            m.prism("white", [(x+u, 4.54+y) for u, y in letter], 1.07, 1.22, page)
        m.plate("tile", 0, 3.3, 13.55, .52, .91, .19, page)
        m.plate("sky", -3.48, -.12, 6.55, 5.15, .89, .27, page)
        m.prism("pine", [(-6.75, -2.68), (-6.75, -.5), (-4.91, 1.65), (-3.1, -.32),
                         (-2.07, .51), (-.21, -1.06), (-.21, -2.68)], 1.14, 1.3, page)
        m.frustum("honey", (-1.56, 1.4), 1.16, 1.30, .65, .65, 32, page)
        for i, width in enumerate((5.7, 6.0, 4.9, 5.5, 4.25)):
            m.plate("ink", 6.78-width/2, 2.0-i*1.05, width, .43, .91, .13, page)
        for y, width in ((-3.7, 13.5), (-4.85, 12.4), (-6, 13.5), (-7.1, 8.5)):
            m.plate("ink", (width-13.5)/2, y, width, .46, .91, .13, page)
    else:
        m.plate("walnut", 0, 0, 16, 18, -1)
        m.plate("paper", 0, 0, 15.5, 17.5)
        m.plate("pine", -6.1, 0, 3.5, 18, 1)
        for i in range(-2, 3):
            m.plate("brass", -7, i * 3, 4.9, 1.1, 2)
            m.plate("ocean", 1.4, i * 3, 9.5, 0.7, 1)
        m.plate("scarlet", 4, -5, 2.1, 9, 2)
        m.plate("gold-edge", -4.7, 0, .48, 17.45, 2, .26)
        m.plate("rim", 0, 8.05, 14.75, .37, 1.02, .19)
        m.plate("honey", 4, -5, .43, 8.6, 3, .12)


def tools(m: Badge, name):
    if name == "settings":
        for i in range(10):
            m.prism("steel", [(-2, 6.7), (2, 6.7), (1.37, 10.1), (-1.37, 10.1)], -.2, 2.35,
                    turn(i*math.tau/10))
            m.plate("silver", 0, 9.57, 2.57, .40, 2.20, .21, turn(i*math.tau/10))
        m.disc("steel", 8, -0.2, depth=2.3)
        m.ring("tin", 7.6, 5.05, 2, 1.2)
        m.ring("gunmetal", 7.65, 7.29, 2.11, 1.18)
        m.ring("silver", 7.33, 6.96, 2.85, .35)
        m.ring("rim", 5.3, 3.01, 2.25, 1.14)
        m.ring("brass", 4.8, 3.12, 3.02, 1.18)
        m.disc("ink", 3.17, 1.4, depth=.4)
        for i in range(6):
            m.frustum("steel", (0, 6.24), 3, 3.54, 0.6, 0.51, 6, turn(i * math.pi / 3))
            m.plate("ink", 0, 6.24, .66, .16, 3.54, .08, turn(i*math.pi/3))
        for i in range(32):
            m.plate("honey", 0, 4.31, .13, .56, 4.9, .13, turn(i*math.tau/32))
    elif name == "coins":
        for x, y, n, radius in ((-3.55, -.7, 4, 5.5), (4.2, -4.6, 2, 5.15)):
            frame = Matrix.Translation((x, y, -y * 1.55)) @ Matrix.Rotation(-.76, 4, "X")
            for i in range(n):
                d = i * 1.9
                m.frustum("rim", (0, 0), d, d + .28, radius, radius, 72, frame)
                m.frustum("coin-gold", (0, 0), d + .28, d + 1.72, radius, radius, 72, frame)
                m.frustum("coin-glint", (0, 0), d + 1.72, d + 1.9, radius, radius*.975, 72, frame)
                for k in range(48):
                    reed = frame @ turn(k * math.tau / 48)
                    m.plate("honey", radius-.025, 0, .17, .24, d + .47, 1.12, reed)
            h = n * 1.9
            m.frustum("coin-gold", (0, 0), h, h + .27, radius*.88, radius*.88, 72, frame)
            for i in range(36):
                m.frustum("coin-glint", (radius*.77, 0), h+.27, h+.41, .14, .11, 12,
                          frame @ turn(i*math.tau/36))
            crest = [(0, 3.2), (2.4, 1.1), (2, -1.55), (0, -2.9), (-2, -1.55), (-2.4, 1.1)]
            m.prism("rim", crest, h+.27, h+.48, frame)
            for angle, length in ((0, 3.85), (math.pi/2, 2.8)):
                m.plate("coin-glint", 0, 0, .82, length, h+.48, .24, frame @ turn(angle))
    elif name == "map":
        edges = [(-10, -7.65), (-3.4, -5.8), (3.3, -8.5), (9.7, -6.1),
                 (9.7, 7.6), (3.3, 5.3), (-3.4, 8), (-10, 5.85)]
        m.prism("steel", edges, -.65, .0)
        m.prism("paper", edges, 0, 1.02)
        m.prism("map-blue", [(x*.95, y*.89) for x, y in edges], 1.02, 1.32)
        m.prism("map-green", [(-9.5, -4.6), (-6, -3.1), (-5.42, .4), (-2.6, 2.6),
                              (1.4, 2.5), (3.3, 3.7), (8.25, 2.85), (9.2, .2),
                              (6.75, -2), (2.7, -2.1), (-1.6, -4.8), (-6.1, -5.8)], 1.32, 1.52)
        for x, y, y0 in ((-3.4, 7.88, -5.68), (3.3, 5.19, -8.38)):
            m.rod("paper", x, y0, x, y, .29, 1.54)
        for x, y, u, v in ((-8.2, -4.42, -5.95, -2.7), (-5.95, -2.7, -2.64, -2.96),
                           (-2.64, -2.96, 1.6, -.2), (-5.95, -2.7, -4, .65)):
            m.rod("paper", x, y, u, v, .56, 1.64)
        pin = [(-1.8, 3.6), (6.2, 3.6), (2.2, -4.4)]
        m.prism("scarlet", pin, 1.62, 4.1)
        m.frustum("tile", (2.2, 3.6), 1.62, 4.12, 4.06, 4.12, 72)
        m.ring("scarlet", 4.13, 2.07, 3.55, 1.0, 2.2, 3.6)
        m.disc("white", 2.13, 4.08, 2.2, 3.6, .32)
        m.rod("sky", -8.8, 2.4, -7.15, 2.02, .33, 1.44)
    elif name in ("raise", "lower"):
        m.prism("walnut", [(-10, -5.6), (-10, -7.4), (0, -10.1), (10, -7.4), (10, -5.6)], 0, 1.35)
        m.prism("mint", [(-10, -5.6), (0, -8.3), (10, -5.6), (0, -2.9)], 1.35, 2.18)
        sign = 1 if name == "raise" else -1
        m.emboss(
            "honey" if sign > 0 else "sky",
            "rim" if sign > 0 else "ocean",
            [
                (x, y * sign)
                for x, y in (
                    (-2.8, -6.5),
                    (2.8, -6.5),
                    (2.8, 0.1),
                    (6.7, 0.1),
                    (0, 7.2),
                    (-6.7, 0.1),
                    (-2.8, 0.1),
                )
            ],
            2.25, 1.75, Matrix.Translation((0, 3, 0)), inset=.86,
        )
        for i in range(3):
            m.rod("sand", -8.9+i*2.65, -6.72-i*.71, -7.1+i*2.65, -7.20-i*.71, .31, 1.09)
    elif name == "demolish":
        for x, y, angle in ((-5.8, -7, -.08), (-1, -8.4, .25), (-3.9, -3.9, .37)):
            m.bar("tile", "rim", 0, 0, 6.05, 2.8, 0, 1.55,
                  Matrix.Translation((x, y, 0)) @ turn(angle))
        frame = turn(-.55)
        m.taper("walnut", (-1.48, -10.3, .1), (1.48, 5.9, 2.95), (.86, .984), frame)
        m.bar("leather", "rim", 0, -7.2, 3.12, 5.45, .3, 2.85, frame)
        for y in (-9.18, -8.3, -7.43, -6.56, -5.68):
            m.plate("rim", 0, y, 2.32, .24, 3.17, .13, frame)
        head = [(-8.05, 3.6), (5.65, 3.6), (7.04, 4.6), (7.04, 8.12),
                (5.66, 9.34), (-8.04, 9.34), (-8.84, 8.6), (-8.84, 4.3)]
        m.prism("gunmetal", head, .9, 4.17, frame)
        m.bar("tin", "steel", -6.64, 6.43, 4.48, 6.17, 1.07, 3.75, frame)
        m.bar("silver", "gunmetal", 5.64, 6.44, 3.28, 5.1, 1, 3.44, frame)
        m.plate("gunmetal", 0, 6.45, 3.54, 2.1, 4.16, .34, frame)
        m.plate("gold-edge", 0, 6.4, 2.58, .78, 4.5, .12, frame)
    elif name == "dining":
        m.disc("steel", 6.19, depth=.75)
        m.disc("paper", 5.91, .58, depth=.56)
        m.ring("white", 5.9, 4.35, .76, .85)
        m.ring("lagoon", 4.59, 4.24, 1.24, .17)
        sphere(m, "tile", (0, 0, 1.67), (3.27, 3.22, .91), IDENTITY)
        sphere(m, "honey", (.24, -.1, 2.5), (2.32, 2.1, .86), IDENTITY)
        for i in range(5):
            angle = i*math.tau/5
            sphere(m, "emerald", (1.22*math.cos(angle), 1.17*math.sin(angle), 3.24),
                   (.38, .18, .11), turn(angle))
        for x in (-8, 8):
            m.bar("tin", "steel", x, -3, 1.9, 12, -.5, 1.1)
        for i in (-1, 0, 1):
            m.plate("steel", -8 + i * 1.45, 5.6, 0.86, 7)
        m.plate("steel", -8, 2, 3.75, 2, 0.91, 0.49)
        m.prism("steel", [(7, 0.3), (7, 9), (8.7, 8), (10, 0.3)], 0, 1.1)
        m.rod("silver", 7.37, 1, 7.37, 8.3, .39, 1.14)
    elif name == "sport":
        sphere(m, "field", (0, 0, 0), (9, 9, 9), IDENTITY)
        for side in (-1, 1):
            pts = []
            for i in range(25):
                a = (i - 12) * math.pi / 24
                u = 3.45 + 4.55 * math.sin(a) ** 2
                r = math.sqrt(81 - u * u)
                pts.append(turn(-0.48) @ Vector((side * u, r * math.sin(a), r * math.cos(a))))
            for p, q in zip(pts, pts[1:]):
                m.beam("pine", p*.974, q*.974, .96)
                sphere(m, "pine", p*.974, (.47, .47, .47), IDENTITY)
                m.beam("white", p*.997, q*.997, 1.02)
                sphere(m, "white", p*.997, (.51, .51, .51), IDENTITY)
    elif name == "leisure":
        m.frustum("rim", (0, 0), -.35, .72, 7.01, 6.88, 64)
        m.frustum("sand", (0, 0), .7, 1.15, 6.83, 6.55, 64)
        m.beam("walnut", (0, 0, 1), (0, 0, 12.65), .92)
        count = 8
        for panel in range(count):
            color = "scarlet" if panel % 2 else "paper"
            start = math.tau * panel / count
            angles = [start + math.tau * i / (count*10) for i in range(11)]
            radii = (.0, .3, .58, .8, 1)
            points = [(9.7*r*math.cos(a), 9.7*r*math.sin(a),
                       12.35 - 5.5*r**1.6 + .28*r*math.sin(i*math.pi/10))
                      for r in radii for i, a in enumerate(angles)]
            faces = [(p, p+11, p+12, p+1) for p in range(len(points)-11) if p%11 < 10]
            m.solid(color, points, faces, smooth=True)
            for row in range(len(radii)-1):
                m.beam("paper", points[row*11], points[(row+1)*11], .17)
            for i in range(10):
                a, b = points[-11+i], points[-10+i]
                m.beam("cloth" if color == "scarlet" else "sand", a, b, .19)
                m.solid(color, [a, b, (b[0], b[1], b[2]-.83), (a[0], a[1], a[2]-.83)],
                        [(0, 1, 2, 3)], smooth=True)
        sphere(m, "brass", (0, 0, 12.45), (.78, .78, .45), IDENTITY)
    elif name == "path":
        for w, mat, z in [(5, "sand", 0), (3.6, "asphalt", 1)]:
            m.prism(
                mat,
                [(-6 - w, -9), (-6 + w, -9), (6 + w, 1), (6 + w, 9), (6 - w, 9), (6 - w, 4), (-6 - w, -5)],
                z,
                z + 1,
            )
        for x, y in [(-6, -7), (-2, -4), (2, -0.5), (6, 3), (6, 7)]:
            m.plate(
                "paper",
                0,
                0,
                1,
                2.65,
                2,
                0.4,
                Matrix.Translation((x, y, 0)) @ turn(-0.86 if y in (-4, -0.5) else 0),
            )
        for x, y, u, v in ((-10.15, -6.5, 1.82, 3.22), (-2.57, -8.58, 9.03, .63), (9.01, .65, 9.01, 8.57)):
            m.rod("gold-edge", x, y, u, v, .31, 2.02)
    elif name == "rental":
        car(m)
    elif name == "plane":
        frame = turn(-.62)
        fuselage = ((-10, .26), (-8.8, .79), (-6.1, 1.25), (-3.4, 1.86), (5.5, 1.96),
                    (7.74, 1.8), (9.3, 1.23), (10.32, .51), (10.46, .13))
        m.loft("white", [[(r*math.cos(a*math.tau/48), y, 1.9+r*math.sin(a*math.tau/48))
                          for a in range(48)] for y, r in fuselage], frame)
        m.prism("ocean", [(-1.2, 6.07), (1.2, 6.07), (.96, 7.79),
                          (0, 8.06), (-.96, 7.79)], 3.46, 3.79, frame)
        for side in (-1, 1):
            wing = [(side*x, y) for x, y in ((0, 2.52), (10.2, -1.95), (10.31, -3.36), (0, -.88))]
            m.prism("steel", wing, -.05, .62, frame)
            m.prism("silver", wing, .6, .94, frame)
            m.prism("scarlet", [(side*x, y) for x, y in ((7.82, -.9), (10.2, -1.95),
                                                         (10.31, -3.36), (7.87, -2.77))], .92, 1.2, frame)
            tail = [(side*x, y) for x, y in ((0, -5.91), (4.55, -8.45), (4.52, -9.68), (0, -8.68))]
            m.prism("scarlet", tail, 1.05, 1.93, frame)
            x = side*4.9
            for mat, sleeve in (
                ("ocean", ((.6, .87), (1.35, .8), (1.6, .51))),
                ("tin", ((-2.74, .53), (-1.35, .75), (.8, .89), (1.18, .84))),
            ):
                m.loft(mat, [[(x+r*math.cos(a*math.tau/32), y, r*math.sin(a*math.tau/32)+.59)
                              for a in range(32)] for y, r in sleeve], frame)
            for window in range(6):
                y = 4.1-window*1.33
                sphere(m, "ocean", (side*1.34, y, 3.27), (.34, .4, .15), frame)
        m.solid("scarlet", [(0, -9.75, 2), (0, -6.13, 3.35), (0, -8.46, 5.23),
                            (.43, -8.52, 3.08), (-.43, -8.52, 3.08)],
                [(0, 2, 3), (2, 1, 3), (0, 4, 2), (2, 4, 1)], frame)
    elif name == "harbor":
        ferry(m)
    elif name == "sailboat":
        stern = [(-8.3, -5.4), (-5.75, -7), (6, -7), (8, -5.35), (10, -2), (-10, -2)]
        m.loft("ocean", [[(x * taper, -4 + (y+4)*taper, z) for x, y in stern]
                         for z, taper in ((-.4, .86), (.32, .94), (1.85, 1), (2.25, .99))], smooth=False)
        m.plate("scarlet", 0, -2.4, 19, 1.6, 2)
        m.rod("gold-edge", -8.95, -3.2, 8.95, -3.2, .38, 2.1)
        for i in range(-2, 3):
            m.ring("brass", .82, .54, 1.84, .49, i*2.7, -4.62)
            m.disc("paper", .57, 1.97, i*2.7, -4.62, .16)
        m.rod("brass", -9.8, -1.4, 9.8, -1.4, .22, 2.15)
        for i in range(-5, 6):
            m.rod("tin", i*1.86, -1.4, i*1.86, -.48, .13, 2.1)
        m.rod("tin", -9.33, -.48, 9.33, -.48, .14, 2.12)
        m.plate("walnut", 1, 4, 0.75, 12)
        for sail, tip, foot, clew in (("paper", (-.1, 10), (-.1, -.1), (-9, -.1)),
                                     ("scarlet", (2, 8.7), (2, -.1), (9, -.1))):
            centre = tuple((a+b+c)/3 for a, b, c in zip(tip, foot, clew))
            m.solid(sail, [(*tip, .8), (*clew, 1), (*foot, 1.17), (*centre, 3.12)],
                    [(0, 1, 3), (1, 2, 3), (2, 0, 3)], smooth=True)
            m.beam("gold-edge", (*tip, .82), (*clew, 1.02), .31)
            m.beam("rim", (*clew, 1.03), (*foot, 1.2), .34)
    else:
        raise KeyError(name)


def ferry(m: Badge) -> None:
    outline = [(-10.5, -2.5), (-9, -4), (5.5, -4), (8.5, -2.66), (11.4, 0),
               (8.5, 2.66), (5.5, 4), (-9, 4), (-10.5, 2.5)]
    m.loft("ocean", [[(x*taper, y*taper, z) for x, y in outline]
                     for z, taper in ((-1.4, .86), (.05, .94), (2.38, 1))], smooth=False)
    m.loft("scarlet", [[(x*taper, y*taper, z) for x, y in outline]
                       for z, taper in ((-.2, .93), (.69, .973))], smooth=False)
    m.prism("paper", outline, 2.37, 2.96)
    m.taper("white", (-8.73, -3.19, 2.91), (5.71, 3.19, 5.64), (.94, .92))
    m.taper("white", (-7.21, -2.8, 5.6), (4.02, 2.8, 7.85), (.92, .9))
    m.bar("sky", "ocean", -1.53, 0, 10.66, 5.02, 7.84, .48)
    m.frustum("scarlet", (-4.72, 0), 8.27, 10.59, 1.24, .95, 40)
    m.frustum("ink", (-4.72, 0), 10.16, 10.68, .99, .96, 40)
    for side in (-1, 1):
        m.beam("gold-edge", (-9.2, 3.96*side, 3.1), (5.48, 3.96*side, 3.1), .19)
        m.beam("tin", (5.48, 3.96*side, 3.1), (11.35, 0, 3.1), .23)
        for i in range(6):
            x = -7.53 + 2.19*i
            m.box("ocean", (x, 2.86*side-.34, 4.06), (x+1.52, 2.86*side+.34, 5.07))
        for i in range(5):
            x = -6.53 + 1.91*i
            m.box("ocean", (x, 2.61*side-.26, 6.56), (x+1.18, 2.61*side+.26, 7.2))
        sphere(m, "scarlet", (-3, 3.34*side, 5.44), (1.93, .58, .46), IDENTITY)
        m.beam("paper", (-4.11, 3.51*side, 5.76), (-1.89, 3.51*side, 5.76), .23)


def car(m: Badge) -> None:
    body = [(-9.75, -2.9), (-8.8, -4), (7.85, -4), (9.2, -3.1),
            (9.2, 3.1), (7.85, 4), (-8.8, 4), (-9.75, 2.9)]
    m.loft("car-red", [[(x*w, y*w, z) for x, y in body] for z, w in
                       ((-.8, .91), (.05, 1), (2.74, 1), (3.48, .94))], smooth=False)
    base = [(-5.25, -3.72, 3.44), (6.77, -3.64, 3.44), (6.77, 3.64, 3.44), (-5.25, 3.72, 3.44)]
    roof = [(-2.3, -2.66, 7.23), (4.34, -2.66, 7.23), (4.34, 2.66, 7.23), (-2.3, 2.66, 7.23)]
    m.loft("ocean", (base, roof), smooth=False)
    m.loft("car-red", (roof, [(1+(x-1)*.9, y*.9, z+.58) for x, y, z in roof]), smooth=False)
    for i in range(4):
        j = (i+1) % 4
        m.beam("silver", base[i], base[j], .32)
        m.beam("car-red", base[i], roof[i], .42)
    for side in (-1, 1):
        y = 4*side
        m.beam("car-red", (.9, 3.71*side, 3.49), (.94, 2.66*side, 7.22), .46)
        m.beam("sky", (-4.3, 3.34*side, 4.76), (.51, 3.34*side, 4.76), .32)
        m.beam("sky", (1.25, 3.41*side, 4.4), (5.51, 3.41*side, 4.4), .21)
        m.beam("silver", (.05, y, 2.86), (1.6, y, 2.86), .24)
        m.beam("tile", (-3.8, y, 1.26), (3.4, y, 1.26), .19)
        sphere(m, "car-red", (-4.26, side*4.01, 3.94), (.67, .64, .34), IDENTITY)
        for x in (-5.98, 5.74):
            wheel = Matrix.Translation((x, side*3.64, -.54)) @ Matrix.Rotation(-side*math.pi/2, 4, "X")
            m.loft("rubber", [[(r*math.cos(i*math.tau/64), r*math.sin(i*math.tau/64), z)
                              for i in range(64)] for r, z in
                             ((1.96, -.63), (2.3, -.26), (2.31, .57), (2.02, .91))], wheel)
            m.frustum("steel", (0, 0), .9, 1.02, 1.51, 1.42, 48, wheel)
            m.frustum("silver", (0, 0), 1.02, 1.12, 1.28, 1.20, 48, wheel)
            for i in range(6):
                m.frustum("steel", (.83, 0), 1.1, 1.14, .22, .19, 16, wheel @ turn(i*math.tau/6))
            m.frustum("tin", (0, 0), 1.12, 1.18, .43, .39, 32, wheel)
        sphere(m, "white", (-9.77, side*2.55, 2.14), (.27, 1.02, .62), IDENTITY)
        sphere(m, "tile", (9.19, side*2.59, 2.14), (.24, .86, .47), IDENTITY)
    m.beam("silver", (-9.77, -3.16, .7), (-9.77, 3.16, .7), .48)
    m.beam("steel", (-9.79, -1.38, 1.55), (-9.79, 1.38, 1.55), .62)
    for i in range(-4, 5):
        m.beam("tin", (-10.1, i*.29, 1.24), (-10.1, i*.29, 1.86), .095)
    m.beam("sky", (-4.65, -2.92, 4.27), (-4.65, 2.92, 4.27), .24)


def controls(m: Badge, name):
    if name in ("up", "left", "down", "right"):
        m.arrow("steel", ("up", "left", "down", "right").index(name) * math.pi / 2)
    elif name in ("close", "plus", "minus", "minimize", "grip"):
        if name == "grip":
            for y in (-5, 0, 5):
                m.bar("tin", "gunmetal", 0, y, 18, 2.8, 0, 1.6)
        elif name == "minimize":
            m.bar("steel", "gunmetal", 0, 0, 19, 8, 0, 1.4)
            m.bar("silver", "ink", 0, -1.5, 14, 2.4, 1.4, .8)
        elif name == "close":
            cross = [(-2.7, -10.5), (2.7, -10.5), (2.7, -2.7), (10.5, -2.7), (10.5, 2.7),
                     (2.7, 2.7), (2.7, 10.5), (-2.7, 10.5), (-2.7, 2.7), (-10.5, 2.7),
                     (-10.5, -2.7), (-2.7, -2.7)]
            m.emboss("white", "tin", cross, 0, 2.35, turn(math.pi/4), inset=.9)
        else:
            if name == "plus":
                cross = [(-2.55, -9.5), (2.55, -9.5), (2.55, -2.55), (9.5, -2.55), (9.5, 2.55),
                         (2.55, 2.55), (2.55, 9.5), (-2.55, 9.5), (-2.55, 2.55), (-9.5, 2.55),
                         (-9.5, -2.55), (-2.55, -2.55)]
                m.emboss("emerald", "pine", cross, 0, 2.6, inset=.88)
            else:
                m.bar("tin", "gunmetal", 0, 0, 19, 5)
    elif name in ("checked", "unchecked", "radio", "radio-on"):
        for r, z, mat in [(10, 0, "steel"), (8.7, 1, "paper")]:
            if name.startswith("radio"):
                m.disc(mat, r, z)
            else:
                m.plate(mat, 0, 0, 2 * r, 2 * r, z)
        if name.startswith("radio"):
            m.ring("gunmetal", 9.2, 8.41, 1.2, .82)
            m.ring("gold-edge", 8.5, 8.13, 1.87, .22)
        else:
            for a in range(4):
                m.plate("gunmetal", 0, 8.7, 18.1, .7, 1.75, .34, turn(a*math.pi/2))
                m.plate("gold-edge", 0, 8.14, 16.62, .28, 2, .11, turn(a*math.pi/2))
        if name == "radio-on":
            m.disc("pine", 6, 2, depth=1.38)
            sphere(m, "emerald", (0, 0, 3.07), (5.54, 5.54, 1.22), IDENTITY)
        if name == "checked":
            checkmark(m, 0.74, 2)
    elif name in ("pause", "info", "compass", "locate"):
        m.disc("rim", 10, depth=1.36)
        m.disc("ocean" if name != "pause" else "pine", 8.62, 1.18, depth=1.26)
        m.ring("brass", 9.94, 8.25, 1.02, 1.58)
        m.ring("rim", 8.55, 8.15, 2.33, .34)
        for i in range(48):
            m.plate("rim" if i%4 else "honey", 0, 9.02, .15 if i%4 else .4, .57, 2, .11, turn(i*math.tau/48))
        if name == "pause":
            for x in (-3.4, 3.4):
                m.bar("paper", "gold-edge", x, 0, 4.1, 11.4, 3, 1.75)
        elif name == "info":
            m.disc("gold-edge", 1.94, 3, 0, 4.65)
            sphere(m, "white", (0, 4.65, 3.91), (1.83, 1.83, .53), IDENTITY)
            m.bar("paper", "gold-edge", 0, -2, 3.8, 7.6, 3)
            m.bar("paper", "gold-edge", 0, -5.3, 8, 1.7, 3.08)
            m.bar("paper", "gold-edge", -1, 1, 5.5, 1.8, 3.08)
        else:
            for i in range(12):
                m.plate("paper", 0, 7, 1, 1.9, 3, 0.5, turn(i * math.pi / 6))
            if name == "compass":
                for i, mat in enumerate(("scarlet", "paper")):
                    frame = turn(i*math.pi-.54)
                    m.prism(mat, [(-2.5, 0), (0, 8.5), (2.5, 0)], 3.6, 4.4, frame)
                    m.solid("tile" if i == 0 else "tin", [(0, 8.5, 4.4), (2.5, 0, 4.4), (0, 0, 5.12)],
                            [(0, 1, 2)], frame)
            else:
                m.disc("paper", 5, 3)
                m.disc("scarlet", 3.4, 4)
                for i in range(4):
                    m.bar("tin", "ink", 0, 7, 1.65, 8.4, 4, 1, turn(i * math.pi / 2))
            m.rivet(0, 0, 4.89, 1.23)
    elif name == "condition":
        checkmark(m, 1, 0)
    elif name == "warning":
        for r, z, mat in ((1, 0, "rim"), (.94, .58, "scarlet"), (.72, 1, "honey")):
            m.prism(mat, [(-10 * r, -8 * r), (10 * r, -8 * r), (0, 10 * r)], z, z + 1.6)
        m.bar("ink", "rim", 0, .66, 2.3, 6.2, 2.6, 1.32)
        sphere(m, "ink", (0, -4.2, 3.2), (1.2, 1.2, .71), IDENTITY)
    elif name == "power":
        m.taper("gunmetal", (-7.92, -10.4, -.35), (7.92, 10.4, 1.2), (.95, .94))
        m.bar("ocean", "steel", 0, 0, 14.54, 18.8, 1.14, 1.18)
        for x in (-6.18, 6.18):
            for y in (-8.22, 8.22):
                m.rivet(x, y, 2.35, .59)
        bolt = [(-1.7, 8), (4.85, 8), (1.15, 1.3), (5.87, 1.3), (-4.45, -8.12),
                (-1.77, -.86), (-5.6, -.86)]
        m.prism("rim", bolt, 2.32, 3.13)
        m.prism("honey", [(x*.92, y*.95) for x, y in bolt], 3.09, 3.77)
        m.rod("paper", -1.2, 7.15, 3.44, 7.15, .45, 3.8)
    elif name == "appeal":
        star = []
        for i in range(10):
            a = math.pi / 2 + i * math.pi / 5
            r = 10 if i % 2 == 0 else 4.8
            star.append((r * math.cos(a), r * math.sin(a)))
        m.prism("rim", star, 0, 1)
        for i in range(10):
            m.solid(
                "brass" if i % 2 else "honey", [(*star[i], 1), (*star[(i + 1) % 10], 1), (0, 0, 5)], [(0, 1, 2)]
            )
            x, y = star[i]
            u, v = star[(i+1) % 10]
            m.beam("gold-edge", (x*.92, y*.92, 1.42), (u*.92, v*.92, 1.42), .25)
    elif name == "flag":
        m.plate("steel", -7, 0, 1.9, 20)
        m.disc("brass", 1.55, 1, -7, 9)
        cloth = []
        faces = []
        for i in range(65):
            u = i/64
            for j in range(13):
                v = j/12
                wave = u*math.tau + v*.55
                cloth.append((-6.15+u*(15+v), -2+10*v+math.sin(wave), .55+u*1.8*math.cos(wave)))
                if i and j:
                    n = len(cloth)-1
                    faces.append((n-14, n-1, n, n-13))
        edge = [face for i, face in enumerate(faces) if i%12 in (0, 11) or i//12 >= 61]
        m.solid("scarlet", cloth, faces, smooth=True, part="cloth-flag")
        m.solid("cloth", [(x, y, z+.035) for x, y, z in cloth], edge, smooth=True, part="cloth-hem")
        for y in (-1.6, 7.55):
            m.plate("brass", -6.7, y, 2.56, .63, .7, .64)
        m.plate("steel", -6, -9, 7, 1.5, 1, 0.55)
    elif name in ("classes", "bars", "growth"):
        if name == "classes":
            m.bar("paper", "gunmetal", 0, 0, 21.35, 21.35, -.7, 1.38)
            for i, mat in enumerate(("tile", "brass", "pine", "ocean")):
                x, y = (i%2-.5)*9.4, (.5-i//2)*9.4
                m.bar(mat, "gunmetal", x, y, 8.79, 8.79, .6, 1.74)
                for row in range(i+1):
                    m.plate("paper", x, y+(row-i*.5)*1.2, 3.66, .51, 2.34, .17)
        elif name == "bars":
            m.bar("ocean", "gunmetal", 0, 0, 21.7, 20.8, -1, 1.6)
            for y in (-4.7, .26, 5.31):
                m.plate("steel", 0, y, 18.39, .29, .6, .08)
            for i, (mat, highlight) in enumerate((("lagoon", "sky"), ("tile", "scarlet"), ("brass", "honey"))):
                x, h = (i-1)*5.75, 5.7+i*5.15
                m.bar(mat, "gunmetal", x, -7.75+h/2, 4.9, h, .63, 2.4)
                m.plate(highlight, x, -7.75+h*.9, 3.05, .54, 3.06, .16)
            m.bar("paper", "steel", 0, -7.85, 18.5, 1.18, .62, 1)
        else:
            m.plate("paper", 0, 0, 19, 16)
            for y in (-5, 0, 5):
                m.plate("tin", 0, y, 18, 0.55, 1)
            for x in (-6, 0, 6):
                m.plate("sand", x, 0, .24, 14.55, 1, .14)
            m.prism(
                "pine",
                [
                    (-9, -3),
                    (-3, 3.8),
                    (1, 1),
                    (5, 5),
                    (2, 7),
                    (9, 8),
                    (8, 0),
                    (6.7, 2.9),
                    (1, -3),
                    (-3, 0.1),
                    (-7, -5),
                ],
                1.15,
                2.9,
            )
            for x, y in ((-6.9, -3.03), (-2.97, 1.99), (.99, -.9)):
                m.disc("gold-edge", .56, 2.91, x, y, .29)
    elif name == "guests":
        for x, y, z, coat in ((-4, 1, 0, "tile"), (4, -1, 5, "ocean")):
            sphere(m, coat, (x, y - 5, z), (6, 4, 3), IDENTITY)
            sphere(m, "walnut", (x, y + 3, z), (4.7, 5, 2.8), IDENTITY)
            sphere(m, "sand", (x, y + 2.6, z + 1.3), (3.85, 4.15, 3), IDENTITY)
            sphere(m, "sand", (x, y+2.52, z+4), (.56, .81, .52), IDENTITY)
            for side in (-1, 1):
                sphere(m, "walnut", (x+side*1.38, y+3.12, z+4.08), (.39, .28, .24), IDENTITY)
                m.rod("paper", x+side*.25, y-5.64, x+side*2.7, y-2.9, .46, z+3.1)
            m.prism("paper", [(x - 2, y - 2 + 1), (x, y - 6), (x + 2, y - 1)], z + 2, z + 3)
    elif name == "camera":
        m.plate("ink", 0, 0, 20, 13, 0, 2)
        m.plate("tin", 0, 4, 20, 4, 2)
        m.plate("steel", 1, 7.4, 8, 3)
        m.plate("tile", -7, 7.25, 3.6, 2)
        m.disc("ink", 6.02, 1.9, 1, depth=2.1)
        m.ring("tin", 6.16, 5.16, 2.48, 1.19, 1)
        m.ring("steel", 5.54, 4.02, 3.29, 1.6, 1)
        m.ring("ocean", 4.18, 3.41, 4.34, .85, 1)
        sphere(m, "lagoon", (1, 0, 4.65), (3.47, 3.47, 1.15), IDENTITY)
        m.plate("ink", -6, 4.2, 4.4, 2.21, 3)
        m.plate("sky", -6, 4.2, 3.78, 1.54, 4)
        m.bar("rubber", "gunmetal", 7.7, -.8, 3.24, 8.42, 2.03, .74)
        for i in range(6):
            m.plate("steel", 7.7, 2.3-i*1.14, 2.21, .29, 2.72, .15)
        m.ring("gold-edge", 4.05, 3.84, 4.81, .22, 1)
        for i in range(36):
            m.plate("tin", 0, 4.54, .12, .55, 4, .13, Matrix.Translation((1,0,0)) @ turn(i*math.tau/36))
        m.disc("white", 1.15, 6, -0.1, 1.45)
    elif name in ("contour", "slope"):
        if name == "contour":
            for i, mat in enumerate(("ocean", "sky", "sand", "mint", "pine")):
                sphere(m, mat, (0, 0, i), (11 - 1.8 * i, 7 - i, 0.75), turn(0.6))
                if i:
                    points = [(math.cos(a*math.tau/48)*(10.76-1.8*i),
                               math.sin(a*math.tau/48)*(6.83-i)) for a in range(48)]
                    m.prism("ocean" if i < 3 else "pine", points, i-.24, i-.08, turn(.6))
        else:
            for x, y, r in ((-3, 0, 7), (4, -2, 6)):
                m.prism("pine", [(x - r, -7), (x, 8 + y), (x + r, -7)], -y, 2 - y)
                m.prism("paper", [(x - 2.6, 2 + y), (x, 8 + y), (x + 2.6, 2 + y), (x, 3 + y)], 2 - y, 2.5 - y)
                m.solid("emerald", [(x-r*.96, -7, 2-y), (x, 7+y, 2-y), (x+.95, -7, 3.4-y)], [(0, 1, 2)])
    elif name == "rotate":
        arc = [
            (r * math.cos(t * 0.102), r * math.sin(t * 0.102))
            for r, steps in ((10, range(8, 60)), (5, range(59, 7, -1)))
            for t in steps
        ]
        m.prism("brass", arc, 0, 2)
        rim = [(r*math.cos(t*.102), r*math.sin(t*.102))
               for r, steps in ((9.66, range(8, 60)), (8.76, range(59, 7, -1))) for t in steps]
        m.prism("gold-edge", rim, 1.92, 2.38)
        m.prism("rim", [(0, 3), (10, 11), (10, 2)], 0, 2.1)
        m.prism("honey", [(1.54, 3.37), (9.57, 10.02), (9.57, 2.58)], 2.02, 2.46)
    elif name == "install":
        m.bar("brass", "rim", 0, -6, 20, 5)
        m.bar("ink", "gunmetal", 3, -6, 10.2, 1.93, 2, .64)
        m.plate("emerald", 6.35, -6, 1.85, .47, 2.64, .24)
        m.rivet(-6.4, -6, 2.02, .69)
        arrow = [(-3, 10), (3, 10), (3, 4), (7, 4), (0, -3), (-7, 4), (-3, 4)]
        m.emboss("paper", "silver", arrow, 0, 2, inset=.9)
    else:
        raise KeyError(name)


def checkmark(m, scale, z):
    m.emboss(
        "emerald",
        "pine",
        [(x * scale, y * scale) for x, y in ((-10, -1), (-6, 3), (-2, -1), (7, 9), (10, 6), (-2, -8))],
        z,
        2.6,
    )


def enamel_materials():
    metals = {"coin-gold": .55, "coin-glint": .48, "brass": .68, "tin": .63, "steel": .52, "rim": .36, "gunmetal": .59,
              "silver": .77, "gold-edge": .72}
    enamel = {"car-red", "folder-gold", "pine", "mint", "tile", "scarlet", "lagoon", "ocean", "honey", "white", "emerald"}
    soft = {"leather", "paper", "field", "asphalt", "cloth", "rubber"}
    for name, rgb in PAINT.items():
        metal = metals.get(name, 0)
        rough = .29 if metal or name == "car-red" else .83 if name in soft else .39
        material(name, rgb, metal=metal, rough=rough, vary=.16 if name in soft else .082,
                 grain=4.8 if name in soft else 2.15)
        if name in enamel:
            tree = MATERIALS[name].node_tree
            assert tree is not None
            shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
            socket(shader.inputs, "Coat Weight").default_value = .65 if name == "car-red" else .32
            socket(shader.inputs, "Coat Roughness").default_value = .24
            bump = next(node for node in tree.nodes if node.type == "BUMP")
            socket(bump.inputs, "Distance").default_value = .012 if name == "car-red" else .034


def badge_lighting(scene: bpy.types.Scene) -> None:
    key = scene.objects["sun"]
    key.rotation_euler = Vector((-0.85, 1.1, 1.6)).to_track_quat("Z", "Y").to_euler()
    sun = key.data
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 2.8
    sun.angle = math.radians(9)
    for name, position, color, energy, size in (
        ("cool fill", (11, -9, 19), (.68, .85, 1), 345, 15),
        ("warm rim", (5, 14, 14), (1, .78, .55), 520, 8),
    ):
        data = bpy.data.lights.new(name, "AREA")
        assert isinstance(data, bpy.types.AreaLight)
        data.energy, data.color, data.size = energy, color, size
        light = bpy.data.objects.new(name, data)
        light.location = position
        light.rotation_euler = (-Vector(position)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)


def render(name: str, path: Path) -> None:
    setup(24)
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.resolution_x = scene.render.resolution_y = 880
    scene.render.threads = 4
    getattr(scene, "cycles").adaptive_threshold = .04
    scene.camera.data.shift_y = 0
    models = {"cabin": 1, "hotel": 12, "park": 16}
    if name not in models:
        scene.camera.rotation_euler = (
            Euler((0.21, -0.16, 0)) if name not in NAMES[32:50] else Euler((0.08, 0, 0))
        )
        scene.camera.location = scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 100))
        badge_lighting(scene)
    m = Badge()
    if name == "shop":
        palette()
        scene.camera.data.ortho_scale = 27
        scene.camera.data.shift_y = 0.03
        m.bar("teak", "coping", 0, -7.27, 19, 1.35, .6, 1.48)
        m.plate("ivory", 0, -1.25, 16.7, 12.2, -.35, 1.3)
        m.plate("turquoise", -.1, -1.78, 14.6, 10.55, .96, .53)
        m.plate("sea", -3.08, -1, 7.04, 8.91, 1.52, .4)
        m.plate("sea", 3.94, -1.75, 5.07, 10.09, 1.53, .39)
        for x in (-6.8, 1, 6.8):
            m.plate("teak", x, -2, 0.79, 11, 2)
        m.bar("clay", "teak", -2.9, -5.29, 7.19, 2.92, 1.96, 1)
        m.plate("coping", -2.89, -6.84, 7.24, .28, 2.25, .22)
        for i in range(7):
            x = (i - 3) * 2.76
            mat = "ivory" if i % 2 else "coral"
            m.beam(mat, (x, 8, 0), (x, 3, 4), 2.74, depth=0.8)
            m.plate(mat, x, 2.6, 2.74, 1.25, 3.6, 0.8)
            m.frustum(mat, (x, 2.1), 3.6, 4.32, 1.37, 1.37, 32)
        for x in (-5.4, -3, -0.6):
            m.bar("golden", "teak", x, -3.3, 1.8, 2.3, 2.55, 1)
            m.plate("ivory", x, -3.04, 1.19, .22, 3.57, .11)
        for x in (-7.2, .95, 6.46):
            m.plate("golden", x, -1.82, .32, 6.8, 2.2, .24)
        m.plate("ivory", 4.15, -3.29, 1.42, .53, 2.17, .42)
        for i in range(7):
            m.plate("ivory" if i%2 else "golden", (i-3)*2.76, 2.77, 2.28, .31, 4.42, .17)
        m.finish({k: 0.09 for k in m.parts})
    elif name in models:
        palette()
        model_for(m, models[name])
        if name == "park":
            scene.camera.data.ortho_scale, scene.camera.data.shift_y = 34, .29
        else:
            scene.camera.rotation_euler = Euler((1.25, 0, 1.97 if name == "cabin" else 1.86))
            centre = Vector((0, 0, 7 if name == "cabin" else 16))
            scene.camera.location = centre + scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 300))
            scene.camera.data.ortho_scale = 46 if name == "cabin" else 65
            scene.camera.data.shift_x = .06 if name == "cabin" else 0
            scene.view_settings.exposure = .28
        objects = m.finish({k: 0.06 for k in m.parts if not k.startswith("blade")})
        if name == "hotel":
            for obj in objects.values():
                obj.scale.z = 1.3
    else:
        enamel_materials()
        scene.camera.data.ortho_scale = 32
        if name in {"harbor", "leisure"}:
            scene.camera.rotation_euler = Euler((1.24 if name == "leisure" else 1.18, 0, -.25))
            centre = Vector((0, 0, 5.5))
            scene.camera.location = centre + scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 100))
            scene.objects["sun"].rotation_euler = Vector((-3, -4, 7)).to_track_quat("Z", "Y").to_euler()
        if name == "rental":
            scene.camera.rotation_euler = Euler((1.12, 0, -.48))
            scene.camera.location = Vector((0, 0, 2.8)) + scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 100))
            scene.objects["sun"].rotation_euler = Vector((-3, -4, 6)).to_track_quat("Z", "Y").to_euler()
        if name in ("news", "ledger", "folder"):
            notebook(m, name)
        elif name in ("sailboat", "settings", *NAMES[4:20]):
            tools(m, name)
        else:
            controls(m, name)
        m.finish({k: 0.32 for k in m.parts})
    render_frame(path)
    subprocess.run(
        [
            "magick",
            str(path),
            "-trim",
            "+repage",
            "-resize",
            "736x736",
            "-background",
            "none",
            "-gravity",
            "center",
            "-extent",
            "768x768",
            str(path),
        ],
        check=True,
    )


def main():
    with TemporaryDirectory(prefix="island-icons-") as tmp:
        frames = []
        for name in NAMES:
            path = Path(tmp) / f"{name}.png"
            render(name, path)
            frames.append(str(path))
        save_sheet(frames, 8, ART / "menu-renders.webp")


if __name__ == "__main__":
    main()
