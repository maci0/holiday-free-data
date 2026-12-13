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
from landmark_render import IDENTITY, ROOT, Model, material, render_frame, save_sheet, setup, sphere
from village_render import model_for, palette

ART = ROOT / "art"
NAMES = tuple(g.attrib["id"] for g in ElementTree.parse(ART / "menu-icons.svg").getroot().findall("{*}g"))
PAINT = {
    "ink": "#282c2e",
    "pine": "#176840",
    "mint": "#65aa43",
    "field": "#86bc3b",
    "paper": "#fff1d3",
    "brass": "#eca231",
    "honey": "#ffcf52",
    "rim": "#825227",
    "tile": "#c64521",
    "scarlet": "#df2e1e",
    "lagoon": "#127d91",
    "ocean": "#134d72",
    "sky": "#60becb",
    "tin": "#a5b5b5",
    "steel": "#4d6066",
    "white": "#fafff6",
    "walnut": "#6d3823",
    "sand": "#d39c5c",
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
        self.frustum(mat, (x, y), z, z + depth, r, r, 96)

    def rod(self, mat, x, y, u, v, width, z=1):
        self.beam(mat, (x, y, z), (u, v, z), width, depth=min(width, 1.5))

    def arrow(self, mat, angle=0):
        self.prism(mat, [(-9, -2), (0, 7), (9, -2), (5, -5.8), (0, -0.7), (-5, -5.8)], 0, 2.7, turn(angle))
        for side in (-1, 1):
            self.beam("tin", (side*.1, 5.9, 2.7), (side*7.8, -1.8, 2.7), .24, turn(angle))


def notebook(m: Badge, name):
    if name == "folder":
        m.plate("brass", 0, 0, 20, 13, -2)
        m.plate("brass", -6, 7, 8, 2.8, -2)
        for i in range(3):
            m.plate("paper", 0, 0, 17.5, 13, -1 + i * 0.6, 0.48, turn(0.14 - 0.09 * i))
        m.plate("brass", 0, -1.9, 20, 10.7, 0.6, 1.4, Matrix.Rotation(0.12, 4, "X"))
        m.plate("rim", 0, 3.3, 20, 0.6, 2.32)
        m.plate("paper", -4.9, 0.8, 6.6, 2.45, 2.16, 0.4)
        m.plate("rim", -5.4, 1.08, 4.3, .26, 2.56, .06)
        m.plate("rim", -6.2, .51, 2.7, .16, 2.56, .06)
        for i in range(27):
            m.plate("honey", (i-13)*.68, -6.39, .44, .1, 1.46, .1)
        for x in (-8.7, 8.7):
            m.disc("rim", 0.38, 1.31, x, -5.45, 0.2)
        m.plate("rim", 4, -4.7, 6.1, 0.52, 1.56, 0.18)
        return
    m.plate("walnut" if name == "ledger" else "steel", 0, 0, 16, 18, -1)
    m.plate("paper", 0, 0, 15.5, 17.5)
    if name == "news":
        m.plate("tile", 0, 6.05, 13.4, 3, 1)
        m.plate("ocean", -3.6, 0.85, 6, 5.2, 1)
        m.prism("mint", [(-6.5, -1.6), (-4, 2.4), (-2.4, 0.4), (-0.7, 1), (-0.7, -1.6)], 2, 2.3)
        m.disc("honey", 0.85, 2, -1.8, 2)
        for i in range(7):
            w = 5.9 if i < 4 else 13
            m.plate("ink", 6.55 - w / 2, 3 - i * 1.57, w, 0.77, 1, 0.35)
        m.frustum(
            "tin",
            (0, 0),
            -6,
            7,
            1,
            1,
            36,
            Matrix.Translation((8, -1, -0.2)) @ Matrix.Rotation(-math.pi / 2, 4, "X"),
        )
    else:
        m.plate("pine", -6.1, 0, 3.5, 18, 1)
        for i in range(-2, 3):
            m.plate("brass", -7, i * 3, 4.9, 1.1, 2)
            m.plate("ocean", 1.4, i * 3, 9.5, 0.7, 1)
        m.plate("scarlet", 4, -5, 2.1, 9, 2)


def tools(m: Badge, name):
    if name == "settings":
        for i in range(10):
            m.plate("steel", 0, 8.1, 3.2, 3.8, -0.1, 2, turn(i * math.tau / 10))
        m.disc("steel", 8, -0.2, depth=2.3)
        m.disc("tin", 7.6, 2)
        m.disc("rim", 5.2, 3)
        m.disc("brass", 4.8, 3.9)
        m.disc("ink", 3.15, 4.8)
        for i in range(6):
            m.frustum("steel", (0, 6.24), 3, 3.54, 0.6, 0.51, 6, turn(i * math.pi / 3))
            m.plate("ink", 0, 6.24, .66, .16, 3.54, .08, turn(i*math.pi/3))
        for i in range(32):
            m.plate("honey", 0, 4.31, .13, .56, 4.9, .13, turn(i*math.tau/32))
    elif name == "coins":
        for x, y, n in [(-3, -1.6, 4), (3.8, -5, 2)]:
            frame = Matrix.Translation((x, y, -y * 1.25)) @ Matrix.Rotation(-1.02, 4, "X")
            for i in range(n):
                d = i * 1.92
                m.frustum("rim", (0, 0), d, d + 0.42, 6, 6, 72, frame)
                m.frustum("brass", (0, 0), d + 0.42, d + 1.92, 6, 6, 72, frame)
                for k in range(40):
                    m.plate("honey", 5.99, 0, 0.19, 0.21, d + 0.63, 1, frame @ turn(k * math.tau / 40))
            h = n * 1.92
            m.frustum("honey", (0, 0), h, h + 0.28, 5.35, 5.25, 72, frame)
            m.frustum("brass", (0, 0), h + 0.28, h + 0.53, 4.72, 4.72, 72, frame)
            m.plate("honey", 0, 0, 3.9, 3.9, h + 0.53, 0.27, frame @ turn(0.78))
            for i in range(32):
                m.frustum("honey", (3.93, 0), h+.52, h+.68, .18, .13, 12, frame @ turn(i*math.tau/32))
    elif name == "map":
        for j in (-1, 0, 1):
            m.plate(
                "sky",
                6 * j,
                0,
                6,
                15,
                0,
                1.2,
                Matrix.Translation((0, 0, 0.75 if j == 0 else -0.1)) @ Matrix.Rotation(0.06 * j, 4, "Y"),
            )
        m.prism("pine", [(-8, -2), (-4, 3), (1, 1), (6, 5), (8, 1), (2, -4), (-7, -5)], 2, 2.55)
        for x, y, u, v in ((-6, -3, -3, -1), (-3, -1, -4, 1), (-3, -1, 4, 0)):
            m.rod("sand", x, y, u, v, .46, 2.54)
        m.prism("scarlet", [(-2, 4), (6, 4), (2, -4)], 2.55, 3.7)
        m.disc("scarlet", 4, 2.55, 2, 4, 1.3)
        m.disc("paper", 1.8, 3.8, 2, 4)
    elif name in ("raise", "lower"):
        m.prism("walnut", [(-10, -5.6), (-10, -7.4), (0, -10.1), (10, -7.4), (10, -5.6)], 0, 1.35)
        m.prism("mint", [(-10, -5.6), (0, -8.3), (10, -5.6), (0, -2.9)], 1.35, 2.18)
        sign = 1 if name == "raise" else -1
        m.prism(
            "brass" if sign > 0 else "lagoon",
            [
                (x, 3 + y * sign)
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
            2.25,
            4,
        )
    elif name == "demolish":
        for i in range(3):
            m.plate("tile", -6 + i * 3.3, -7 + i % 2 * 2.9, 6.1, 2.75, 0, 2)
        m.rod("walnut", -3, 5, 7, -7, 3.1, 2)
        m.rod("steel", -8, 1, 2, 9, 5, 3)
        m.rod("tin", -8, 1, -6.5, 2.2, 5.8, 3.4)
        m.rod("rim", 3.9, -3.28, 6.75, -6.7, 3.32, 2.22)
        m.disc("brass", 0.7, 3.72, -2, 5, 0.25)
    elif name == "dining":
        for r, z, mat in [(6, 0, "steel"), (5.7, 1, "white"), (4.3, 2, "paper"), (3.7, 2.3, "tile")]:
            m.disc(mat, r, z)
        m.disc("honey", 2.5, 3)
        for x in (-8, 8):
            m.plate("steel", x, -3, 1.9, 12, -0.5, 1.1)
        for i in (-1, 0, 1):
            m.plate("steel", -8 + i * 1.45, 5.6, 0.86, 7)
        m.plate("steel", -8, 2, 3.75, 2, 0.91, 0.49)
        m.prism("steel", [(7, 0.3), (7, 9), (8.7, 8), (10, 0.3)], 0, 1.1)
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
                m.beam("white", p * 0.976, q * 0.976, 0.91)
                sphere(m, "white", p * 0.976, (0.45, 0.45, 0.45), IDENTITY)
    elif name == "leisure":
        m.rod("walnut", -3, -8, 2, 5, 1.4)
        sphere(m, "sand", (-2, -7, -1), (7.5, 2.17, 0.55), IDENTITY)
        m.rod("brass", -7, -7.5, 4, -7.5, 0.4, -0.6)
        for i in range(8):
            a = i * math.pi / 8
            b = a + math.pi / 8
            m.prism(
                "scarlet" if i % 2 else "paper",
                [(0, 1), (10 * math.cos(a), 1 + 7 * math.sin(a)), (10 * math.cos(b), 1 + 7 * math.sin(b))],
                1,
                2.2,
                turn(-0.23),
            )
        m.disc("brass", 0.8, 2, 1.8, 8)
    elif name == "path":
        for w, mat, z in [(5, "sand", 0), (3.6, "steel", 1)]:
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
    elif name == "rental":
        for x, mat in ((-3.5, "scarlet"), (3.5, "lagoon")):
            frame = turn(-0.52) @ Matrix.Translation((x, 0, 0))
            sphere(m, mat, (0, 0, 0), (3, 10, 1.75), frame)
            m.plate("paper", 0, 0, 4.4, 2.4, 1.22, 0.72, frame)
            m.plate("brass", 0, 0, 0.96, 17, 1.64, 0.4, frame)
    elif name == "plane":
        t = turn(-0.68)
        sphere(m, "paper", (0, 0, 1), (2, 10, 2.1), t)
        for i in (-1, 1):
            m.prism("tin", [(0, 3), (10 * i, -1), (10 * i, -3.2), (0, -1)], 0, 1.2, t)
            m.prism("scarlet", [(0, -5), (4 * i, -8), (4 * i, -9.6), (0, -8.6)], 1, 2.5, t)
            sphere(m, "ocean", (5 * i, 1, 0.35), (0.86, 2.3, 1), t)
            m.beam("steel", (i*2, -.29, 1.2), (i*8.1, -2.32, 1.2), .135, t)
            m.beam("paper", (i*5, 1.46, 1.24), (i*5, -.52, 1.31), .24, t)
        m.plate("ocean", 0, 6.1, 3.2, 1.7, 2.2, 0.6, t)
        for i in (-1, 1):
            m.plate("tile", 9 * i, -1.9, 1.65, 2.2, 1.21, 0.3, t)
            for j in range(5):
                m.frustum("ocean", (i * 1.34, 3 - j * 1.37), 2.32, 2.7, 0.28, 0.28, 12, t)
    elif name in ("harbor", "sailboat"):
        m.prism("ocean", [(-10, -2), (10, -2), (6, -7), (-7, -7)], 0, 2)
        m.plate("scarlet", 0, -2.4, 19, 1.6, 2)
        for i in range(-2, 3):
            m.disc("brass", .72, 2, i*2.7, -4.62, .18)
            m.disc("paper", 0.51, 2.1, i * 2.7, -4.62, 0.25)
        m.rod("brass", -9.8, -1.4, 9.8, -1.4, .22, 2.15)
        for i in range(-5, 6):
            m.rod("tin", i*1.86, -1.4, i*1.86, -.48, .13, 2.1)
        m.rod("tin", -9.33, -.48, 9.33, -.48, .14, 2.12)
        if name == "harbor":
            m.plate("paper", -1, 1.1, 14, 5.4, 0, 2)
            for i in range(4):
                m.plate("ocean", i * 3.3 - 6, 1.2, 2.4, 2.4, 2)
            for i in (-5, 0):
                m.plate("tile", i, 5.9, 3, 4)
                m.plate("ink", i, 7.7, 3.2, 1.4, 1)
        else:
            m.plate("walnut", 1, 4, 0.75, 12)
            m.prism("paper", [(-9, 0), (0, 10), (0, 0)], 1, 2)
            m.prism("scarlet", [(2, 0), (2, 9), (8, 0)], 1, 2)
    else:
        raise KeyError(name)


def controls(m: Badge, name):
    if name in ("up", "left", "down", "right"):
        m.arrow("steel", ("up", "left", "down", "right").index(name) * math.pi / 2)
    elif name in ("close", "plus", "minus", "minimize", "grip"):
        if name == "grip":
            for y in (-5, 0, 5):
                m.plate("steel", 0, y, 18, 2.8, 0, 1.6)
        elif name == "minimize":
            m.plate("steel", 0, 0, 19, 8, 0, 1.4)
            m.plate("paper", 0, -1.5, 14, 2.4, 1.4, .6)
        elif name == "close":
            for a in (-0.785, 0.785):
                m.plate("white", 0, 0, 21, 5, 0, 2 + 0.05 * a, turn(a))
        else:
            mat = "pine" if name == "plus" else "steel"
            m.plate(mat, 0, 0, 19, 5, 0, 2)
            if name == "plus":
                m.plate(mat, 0, 0, 5, 19, 0, 2.05)
    elif name in ("checked", "unchecked", "radio", "radio-on"):
        for r, z, mat in [(10, 0, "steel"), (8.7, 1, "paper")]:
            if name.startswith("radio"):
                m.disc(mat, r, z)
            else:
                m.plate(mat, 0, 0, 2 * r, 2 * r, z)
        if name == "radio-on":
            m.disc("pine", 6, 2, depth=2)
        if name == "checked":
            checkmark(m, 0.74, 2)
    elif name in ("pause", "info", "compass", "locate"):
        m.disc("rim", 10)
        m.disc("brass", 9.6, 1)
        m.disc("ocean" if name != "pause" else "pine", 8.45, 2)
        for i in range(48):
            m.plate("rim" if i%4 else "honey", 0, 9.02, .15 if i%4 else .4, .57, 2, .11, turn(i*math.tau/48))
        if name == "pause":
            for x in (-3.4, 3.4):
                m.plate("paper", x, 0, 4.1, 11.4, 3, 1.5)
        elif name == "info":
            m.disc("paper", 1.94, 3, 0, 4.65)
            m.plate("paper", 0, -2, 3.8, 7.6, 3)
            m.plate("paper", 0, -5.3, 8, 1.7, 3.08)
            m.plate("paper", -1, 1, 5.5, 1.8, 3.08)
        else:
            for i in range(12):
                m.plate("paper", 0, 7, 1, 1.9, 3, 0.5, turn(i * math.pi / 6))
            if name == "compass":
                for i, mat in enumerate(("scarlet", "paper")):
                    m.prism(mat, [(-2.5, 0), (0, 8.5), (2.5, 0)], 3.6, 4.4, turn(i * math.pi - 0.54))
            else:
                m.disc("paper", 5, 3)
                m.disc("scarlet", 3.4, 4)
                for i in range(4):
                    m.plate("ink", 0, 7, 1.65, 8.4, 4, 1, turn(i * math.pi / 2))
            m.disc("brass", 1.14, 4.5)
    elif name == "condition":
        checkmark(m, 1, 0)
    elif name == "warning":
        for r, z, mat in ((1, 0, "tile"), (0.72, 1, "honey")):
            m.prism(mat, [(-10 * r, -8 * r), (10 * r, -8 * r), (0, 10 * r)], z, z + 1.6)
        m.plate("ink", 0, 0.66, 2.3, 6.2, 2.6)
        m.disc("ink", 1.2, 2.6, 0, -4.2)
    elif name == "power":
        m.prism("rim", [(-1, 10), (7, 10), (1, 2), (8, 2), (-5, -11), (-2, -1), (-8, -1)], 0, 2.6)
        m.prism(
            "honey",
            [(-0.5, 9.5), (5.7, 9.5), (-0.5, 1.3), (6.4, 1.3), (-3.9, -9), (-1, -0.5), (-7, -0.5)],
            2.6,
            3.1,
        )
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
        m.solid("scarlet", cloth, faces, smooth=True, part="cloth-flag")
        for y in (-1.6, 7.55):
            m.plate("brass", -6.7, y, 2.56, .63, .7, .64)
        m.plate("steel", -6, -9, 7, 1.5, 1, 0.55)
    elif name in ("classes", "bars", "growth"):
        if name == "classes":
            for i, mat in enumerate(("tile", "brass", "pine", "ocean")):
                m.plate(mat, (i % 2 - 0.5) * 10, (0.5 - i // 2) * 10, 8.8, 8.8, 0, 2)
        elif name == "bars":
            for i, mat in enumerate(("lagoon", "tile", "brass")):
                m.plate(mat, (i - 1) * 6.5, -6 + i * 3, 5.6, 6 + i * 6, 0, 2.6)
            m.plate("ink", 0, -9, 20, 1.6)
        else:
            m.plate("paper", 0, 0, 19, 16)
            for y in (-5, 0, 5):
                m.plate("tin", 0, y, 18, 0.55, 1)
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
    elif name == "guests":
        for x, y, z, coat in ((-4, 1, 0, "tile"), (4, -1, 5, "ocean")):
            sphere(m, coat, (x, y - 5, z), (6, 4, 3), IDENTITY)
            sphere(m, "walnut", (x, y + 3, z), (4.7, 5, 2.8), IDENTITY)
            sphere(m, "sand", (x, y + 2.6, z + 1.3), (3.85, 4.15, 3), IDENTITY)
            m.prism("paper", [(x - 2, y - 2 + 1), (x, y - 6), (x + 2, y - 1)], z + 2, z + 3)
    elif name == "camera":
        m.plate("ink", 0, 0, 20, 13, 0, 2)
        m.plate("tin", 0, 4, 20, 4, 2)
        m.plate("steel", 1, 7.4, 8, 3)
        m.plate("tile", -7, 7.25, 3.6, 2)
        for z, mat in enumerate(("tin", "steel", "ocean", "lagoon")):
            m.disc(mat, 6 - z, 2 + z, 1, 0)
        m.plate("ink", -6, 4.2, 4.4, 2.21, 3)
        m.plate("sky", -6, 4.2, 3.78, 1.54, 4)
        for i in range(36):
            m.plate("tin", 0, 4.54, .12, .55, 4, .13, Matrix.Translation((1,0,0)) @ turn(i*math.tau/36))
        m.disc("white", 1.15, 6, -0.1, 1.45)
    elif name in ("contour", "slope"):
        if name == "contour":
            for i, mat in enumerate(("ocean", "sky", "sand", "mint", "pine")):
                sphere(m, mat, (0, 0, i), (11 - 1.8 * i, 7 - i, 0.75), turn(0.6))
        else:
            for x, y, r in ((-3, 0, 7), (4, -2, 6)):
                m.prism("pine", [(x - r, -7), (x, 8 + y), (x + r, -7)], -y, 2 - y)
                m.prism("paper", [(x - 2.6, 2 + y), (x, 8 + y), (x + 2.6, 2 + y), (x, 3 + y)], 2 - y, 2.5 - y)
    elif name == "rotate":
        arc = [
            (r * math.cos(t * 0.102), r * math.sin(t * 0.102))
            for r, steps in ((10, range(8, 60)), (5, range(59, 7, -1)))
            for t in steps
        ]
        m.prism("brass", arc, 0, 2)
        m.prism("brass", [(0, 3), (10, 11), (10, 2)], 0, 2.1)
    elif name == "install":
        m.plate("brass", 0, -6, 20, 5, 0, 2)
        m.plate("ink", 4, -6, 9, 1.5, 2)
        m.prism("paper", [(-3, 10), (3, 10), (3, 4), (7, 4), (0, -3), (-7, 4), (-3, 4)], 0, 2)
    else:
        raise KeyError(name)


def checkmark(m, scale, z):
    m.prism(
        "pine",
        [(x * scale, y * scale) for x, y in ((-10, -1), (-6, 3), (-2, -1), (7, 9), (10, 6), (-2, -8))],
        z,
        z + 2.6,
    )


def render(name: str, path: Path) -> None:
    setup(32)
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.resolution_x = scene.render.resolution_y = 880
    scene.render.threads = 16
    scene.camera.data.shift_y = 0
    models = {"cabin": 1, "hotel": 12, "park": 16}
    if name not in models:
        scene.camera.rotation_euler = (
            Euler((0.21, -0.16, 0)) if name not in NAMES[32:50] else Euler((0.08, 0, 0))
        )
        scene.camera.location = scene.camera.rotation_euler.to_matrix() @ Vector((0, 0, 100))
        sun = scene.objects["sun"]
        sun.rotation_euler = Vector((-0.8, 1.2, 1.55)).to_track_quat("Z", "Y").to_euler()
    m = Badge()
    if name == "shop":
        palette()
        scene.camera.data.ortho_scale = 27
        scene.camera.data.shift_y = 0.03
        m.plate("teak", 0, -7.2, 19, 1.4)
        m.plate("ivory", 0, -1.25, 16, 13)
        m.plate("sea", -0.6, -2, 13.8, 10.5, 1)
        for x in (-6.8, 1, 6.8):
            m.plate("teak", x, -2, 0.79, 11, 2)
        m.plate("clay", -2.9, -5.5, 8.45, 2.9, 2)
        for i in range(7):
            x = (i - 3) * 2.76
            mat = "ivory" if i % 2 else "coral"
            m.beam(mat, (x, 8, 0), (x, 3, 4), 2.74, depth=0.8)
            m.plate(mat, x, 2.6, 2.74, 1.25, 3.6, 0.8)
            m.frustum(mat, (x, 2.1), 3.6, 4.32, 1.37, 1.37, 32)
        for x in (-5.4, -3, -0.6):
            m.plate("golden", x, -3.3, 1.8, 2.3, 2.55, 1)
        m.finish({k: 0.09 for k in m.parts})
    elif name in models:
        palette()
        model_for(m, models[name])
        scene.camera.data.ortho_scale, scene.camera.data.shift_y = {
            "cabin": (44, 0.13),
            "hotel": (80, 0.09),
            "park": (34, 0.29),
        }[name]
        m.finish({k: 0.06 for k in m.parts if not k.startswith("blade")})
    else:
        for mat, rgb in PAINT.items():
            metal = mat in ("brass", "tin", "steel", "rim")
            material(
                mat, rgb, metal=0.32 if metal else 0.03, rough=0.36 if metal else 0.56, vary=0.13, grain=2.4
            )
        scene.camera.data.ortho_scale = 32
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
