"""Render the sixteen village lots and four island services at the map camera angle."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import pavilion, pool, sprite_scene, tennis, umbrella, water
from landmark_render import IDENTITY, ROOT, Model, lantern, material, planting, render_frame, save_sheet, sphere
from palm_render import palm
from resort_render import awning, flower_box, hotel, roof, site, windows


def palette() -> None:
    for name, color in (
        ("teak", "#804027"),
        ("stucco", "#f4c579"),
        ("peach-limewash", "#e1a365"),
        ("canvas-shadow", "#846d5c"),
        ("towel-blue", "#2e9cbb"),
        ("terrace-tile", "#df8a51"),
        ("ivory", "#fff2d7"),
        ("turquoise", "#008d8b"),
        ("aqua", "#58c4ca"),
        ("sky", "#70c7d2"),
        ("clay", "#df5527"),
        ("tile", "#d64621"),
        ("coral", "#ef3029"),
        ("pink", "#f72675"),
        ("golden", "#ffb426"),
        ("blue", "#215299"),
        ("depth", "#135472"),
        ("lane", "#167a98"),
        ("bark", "#a66136"),
        ("scar", "#dea457"),
        ("rib", "#dabf45"),
        ("coconut", "#fa8722"),
        ("husk", "#932a14"),
        ("flower", "#ff4528"),
    ):
        material(name, color)
    for i, color in enumerate(("#094e40", "#137744", "#43a130", "#88c82e", "#cadd42")):
        material(f"blade{i}", color, grain=2, vary=0.28, rough=0.38, glow=0.045)
    material("weatherboard", "#93bdb4", rough=.63, grain=3.3, vary=.17)
    material("blue-shingle", "#315989", rough=.68, grain=2.1, vary=.23)
    material("roof-clay", "#b6391c", rough=.69, grain=3.8, vary=.2)
    material("grill-ember", "#ff660c", rough=.51, glow=.47)
    material("sea", "#114d67", rough=0.2, metal=0.28)
    material("painted-iron", "#31474c", rough=.43, metal=.32, grain=1.65)
    material("glazed-ceramic", "#edf2db", rough=.24, grain=3.2, vary=.09)
    material("plaster-trim", "#efd4a0", rough=.67, grain=2.8, vary=.11)
    material("vein", "#a7b952", rough=.46)
    material("pollen", "#ffce2c", glow=.34)
    water("pool", "#0caac8", 0.46)


def forecourt(m: Model, surface: str = "paving") -> None:
    m.box("bedrock", (-14, -14, -0.7), (14, 14, -0.22))
    m.box(surface, (-14, -14, -0.22), (14, 14, 0))
    for i in range(-6, 7):
        y = 2*i
        m.box("coping" if i % 3 else "deck", (12.8, y-.91, -.12), (13.88, y+.91, .09))
    for side in (-1, 1):
        planting(m, 11, 11 * side, 2.5, 0)
        flower_box(m, 12, 6 * side, 0.05, IDENTITY)
    lantern(m, -9, 12, 0)


def cabin(m: Model, style: int) -> None:
    forecourt(m, "lawn" if style != 15 else "paving")
    color = "clay" if style == 1 else "turquoise"
    m.box("plinth", (-8, -10, 0), (8, 10, 0.75))
    m.box("stucco" if style == 1 else "ivory", (-8, -10, 0.75), (8, 10, 9))
    roof(m, 0, 9.4, 10, 12, color)
    windows(m, 8, (-5.8, 5.8), 2.4, 0)
    windows(m, 10, (-4, 4), 2.4, pi / 2)
    for y in (-5.8, 5.8):
        flower_box(m, 8.35, y, 1.1, IDENTITY)
    for j in range(-5, 6):
        m.box("deck", (7.95, j * 0.85 - 0.4, 0.4), (11.6, j * 0.85 + 0.4, 0.95))
    m.box("teak", (8, -2.3, 0.9), (8.2, 2.3, 7.1))
    m.box("sea", (8.18, -1.9, 1), (8.26, 1.9, 6.65))
    m.box("gold", (8.26, 1.23, 2.9), (8.57, 1.55, 4))
    for j in range(3):
        m.box("glazed-ceramic", (8.26, -1.92, 2.03+j*1.41), (8.33, 1.92, 2.21+j*1.41))
    for y in (-2.82, 2.82):
        m.box("painted-iron", (8.17, y-.23, 5.14), (8.51, y+.23, 5.83))
        m.frustum("lamp", (8.59, y), 5.1, 5.72, .24, .19, 16)
        m.frustum("bronze", (8.59, y), 5.71, 5.98, .29, .12, 16)
    side = Matrix.Rotation(pi/2, 4, "Z")
    for y in (-7.25, -.8, .8, 7.25):
        m.box(color, (10.04, y-.56, 2.51), (10.65, y+.56, 6.85), side)
        for i in range(7):
            z = 2.85+i*.52
            m.beam("plaster-trim", (10.7, y-.41, z), (10.7, y+.41, z+.09), .11, side)
    m.box("plaster-trim", (-7.9, 10, 1.12), (7.9, 10.42, 1.62))
    m.box("coping", (-7.86, 10.41, 1.59), (7.86, 10.6, 1.79))
    for step in range(3):
        m.box("coping", (11.5, -3, 0), (13.9 - 0.8 * step, 3, 0.3 * (step + 1)))
    for y in (-4.2, 4.2):
        m.frustum("ivory", (11, y), 0.95, 7.5, 0.32, 0.26, 24)
        m.frustum("teak", (11, y), 0.95, 2, 0.49, 0.42, 24)
    awning(m, 8, 0, 8.15, 4, 1.1, "coral" if style == 15 else color, stripes=9)
    for y in (-4.55, 4.55):
        m.box("teak", (8.19, y-.26, 1.02), (8.61, y+.26, 1.44))
        m.frustum("clay", (9.05, y), .95, 1.63, .43, .65, 16)
        planting(m, 9.05, y, .65, 1.58)
    # Louvered dormer and a folded zinc cap above the porch.
    m.box("ivory", (1, -3.5, 10.3), (7.8, 3.5, 13.3))
    m.box("sea", (7.8, -3, 10.6), (7.95, 3, 13.1))
    for j in range(4):
        m.box("coping", (7.95, -3, 10.9 + j * 0.58), (8.26, 3, 11.08 + j * 0.58))
    m.taper(color, (0.4, -4, 13.3), (8.4, 4, 15.4), (0.94, 0.02))
    for side in (-1, 1):
        m.beam("ivory", (8.38, side * 4, 13.27), (8.18, 0, 15.4), 0.36)
        for i in range(3):
            x = side * (1 + 2 * i)
            m.beam(color, (x, 12.02, 9.43), (x * 0.05, 8.68, 14.18), 0.28)
    m.beam("coping", (.4, 0, 15.39), (8.4, 0, 15.39), .3)
    if style == 1:
        m.box("plaster-trim", (-7.88, -9.92, 8.48), (8.24, 10.22, 8.87))
        for y in (-10.13, 10.13):
            m.box("teak", (7.76, y-.18, 1.3), (8.36, y+.18, 8.75))
        for j in range(5):
            y = -3.4 + 1.7*j
            m.beam("teak", (8.42, y, 7.51), (11.71, y, 7.01), .28)
        m.beam("teak", (11.25, -4.42, 6.91), (11.25, 4.42, 6.91), .35)
        for side in (-1, 1):
            m.beam("teak", (11, side*4.2, 6.02), (11.25, side*2.82, 7.03), .28)
        for i in range(5):
            z = 11.3 + .82*i
            m.box("roof-clay", (-3.91, 3.29, z), (-3.74, 5.39, z+.42))
        m.box("courses", (-6.2, 3.2, 11), (-3.85, 5.48, 15.85))
        m.box("coping", (-6.5, 2.9, 15.6), (-3.55, 5.75, 16.13))
        m.box("shadow", (-6.12, 3.31, 16.12), (-3.96, 5.35, 16.18))
        m.box("deck", (9.14, 6.17, .43), (10.74, 8.75, .62))
        for y in (6.72, 8.22):
            m.frustum("clay", (9.85, y), .62, 1.63, .41, .6, 16)
            planting(m, 9.85, y, .58, 1.55)
    else:
        m.box("teak", (9.8, 7.15, .15), (10.18, 10.14, 3.35))
        m.box("sea", (10.18, 7.32, .88), (10.27, 9.97, 3.17))
        for j in range(3):
            m.beam("glazed-ceramic", (10.28, 7.62, 2.61-j*.59),
                   (10.28, 9.65-j*.31, 2.61-j*.59), .18)
    if style == 15:
        # A compass rose over the tour office entrance.
        dial = Matrix.Translation((8.25, 0, 12.1)) @ Matrix.Rotation(pi / 2, 4, "Y")
        m.frustum("gold", (0, 0), 0, 0.5, 1.8, 1.8, 48, dial)
        m.frustum("sea", (0, 0), 0.5, 0.6, 1.56, 1.56, 48, dial)
        for a in range(8):
            m.solid(
                "ivory",
                [(0, -0.32, 0.61), (1.42, 0, 0.61), (0, 0.32, 0.61)],
                [(0, 1, 2)],
                dial @ Matrix.Rotation(a * pi / 4, 4, "Z"),
            )
    else:
        palm(m, Random(style), Vector((-10, 10 if style == 1 else -10, 0)), 14, 0.27, 7, False)


    for y in (-5.8, 5.8):
        for offset in (-2.37, 2.37):
            m.box(color, (8.37, y+offset-.39, 2.51), (8.62, y+offset+.39, 6.84))
            for j in range(6):
                z = 2.85+j*.62
                m.beam("plaster-trim", (8.65, y+offset-.29, z),
                       (8.65, y+offset+.29, z+.06), .083)
    for y in (-8.6, -6.9, 6.9, 8.6):
        m.beam("coping", (12.8, y, .085), (13.85, y, .085), .12)

def coastal_house(m: Model) -> None:
    forecourt(m, "lawn")
    m.box("sandstone", (-8.3, -9.8, 0), (8.3, 9.8, 1.18))
    m.box("weatherboard", (-8, -9.5, 1.18), (8, 9.5, 9.45))
    for z in range(2, 10):
        m.box("weatherboard", (7.98, -9.5, z-.41), (8.17, 9.5, z-.28))
        m.box("weatherboard", (-8, 9.48, z-.41), (8, 9.68, z-.28))
    for y in (-9.5, 9.5):
        m.box("ivory", (7.91, y-.32, 1.15), (8.32, y+.32, 9.49))
    for x in (-8, 8):
        m.box("ivory", (x-.32, 9.43, 1.15), (x+.32, 9.85, 9.49))
    m.taper("weatherboard", (-8, -9.5, 9.41), (8, 9.5, 15.8), (1, .001))
    for side in (-1, 1):
        m.beam("blue-shingle", (0, 0, 16.15), (0, side*10.72, 9.09), 19.7, depth=.35)
        m.beam("ivory", (9.86, 0, 16.15), (9.86, side*10.81, 9.12), .5)
        for row in range(1, 9):
            y = side*row*1.13
            z = 16.39-abs(y)*.659
            m.beam("blue", (-9.78, y, z), (9.78, y, z), .18)
            for col in range(-8, 9, 2):
                x = col + .78*(row % 2)
                m.beam("blue", (x, y, z), (x, y+side*.97, z-.64), .10)
    m.beam("coping", (-9.95, 0, 16.24), (9.95, 0, 16.24), .37)
    dial = Matrix.Translation((8.17, 0, 12.7)) @ Matrix.Rotation(pi / 2, 4, "Y")
    m.frustum("ivory", (0, 0), 0, .23, 1.71, 1.71, 36, dial)
    m.frustum("sea", (0, 0), .23, .29, 1.25, 1.25, 36, dial)
    m.beam("ivory", (-1.21, 0, .3), (1.21, 0, .3), .21, dial)
    m.beam("ivory", (0, -1.21, .3), (0, 1.21, .3), .21, dial)
    windows(m, 8.2, (-5.8, 5.8), 2.95, 0)
    windows(m, 9.7, (-4, 4), 2.95, pi / 2)
    m.box("ivory", (8, -2.04, 1.15), (8.32, 2.04, 7.13))
    m.box("blue", (8.31, -1.65, 1.18), (8.47, 1.65, 6.76))
    m.box("sky", (8.46, -1.21, 4.22), (8.53, 1.21, 6.28))
    m.box("gold", (8.47, .98, 3.27), (8.62, 1.31, 3.62))
    for j in range(-9, 10):
        m.box("deck", (7.85, j-.47, .82), (12.6, j+.47, 1.18))
    for z, reach in ((.35, 13.89), (.72, 13.41)):
        m.box("sandstone", (12.28, -2.62, 0), (reach, 2.62, z))
    m.beam("blue", (10.41, 0, 7.29), (8, 0, 8.62), 20.16, depth=.37)
    m.beam("ivory", (10.6, -10.1, 7.21), (10.6, 10.1, 7.21), .48)
    for y in (-9.35, -3.1, 3.1, 9.35):
        m.box("ivory", (10.19, y-.28, 1.18), (10.75, y+.28, 7.27))
    for side in (-1, 1):
        for i in range(6):
            y = side*(3.54 + i*1.1)
            m.box("ivory", (11.64, y-.1, 1.18), (11.86, y+.1, 2.8))
        m.beam("ivory", (11.75, side*3.1, 2.8), (11.75, side*9.35, 2.8), .32)
        flower_box(m, 10.9, side*7.25, 1.18, IDENTITY)
    palm(m, Random(2), Vector((-10, -10, 0)), 14, .27, 7, False)

    for j in range(9):
        x = -7.3+j*1.8
        m.beam("teak", (x, 9.77, 8.76), (x, 10.42, 8.38), .2)
    for y in (-8, 8):
        m.frustum("blue", (10.48, y), 5.51, 6.16, .36, .39, 20)
        m.frustum("lamp", (10.48, y), 5.25, 5.65, .28, .32, 20)
    m.box("teak", (11.94, -1.47, 1.17), (12.58, 1.47, 1.27))
    for j in range(5):
        y = -1.22+j*.61
        m.beam("plaster-trim", (12, y, 1.28), (12.48, y, 1.28), .08)

def terrace_hotel(m: Model) -> None:
    hotel(m)
    for x in (4.7, 10.8):
        for y in (-8.5, -5.75):
            m.frustum("glazed-ceramic", (x, y), 22.49, 25.65, .26, .23, 16)
            m.frustum("coping", (x, y), 22.49, 22.79, .39, .36, 16)
        m.beam("teak", (x, -8.77, 25.68), (x, -5.46, 25.68), .35)
    for i in range(6):
        x = 4.65+i*1.24
        m.beam("ivory", (x, -8.9, 25.92), (x, -5.35, 25.92), .23)
    for x in (6.1, 9.4):
        m.beam("turquoise", (x, -8.84, 25.98), (x, -5.41, 25.98), 1.05, depth=.13)
    for y in (2.9, 10.3):
        m.frustum("clay", (-7.8, y), 22.51, 23.45, .43, .71, 16)
        planting(m, -7.8, y, .8, 23.32)
    for pos in (-11.4, 5.4, 13.4):
        m.box("plaster-trim", (23.25, pos-1.08, 1.3), (24.45, pos+1.08, 1.46))
        for u in (-.72, -.24, .24, .72):
            m.beam("coping", (23.45, pos+u, 1.48), (24.26, pos+u, 1.48), .078)


    for y in (-11.4, 5.4, 13.4):
        x = 25.2
        for side in (-1, 1):
            m.box("hotel-jade", (x-.45, y+side*.78-.14, 1.44),
                  (x+.45, y+side*.78+.14, 2.22))
        for j in range(4):
            pos = x-.62+j*.38
            m.beam("deck", (pos, y-1.01, 2.24), (pos, y+1.01, 2.24), .27)
        m.beam("deck", (x-.68, y-1.01, 3.02), (x-.68, y+1.01, 3.02), .35)
        m.frustum("terrace-tile", (26.9, y+1.1), 1.44, 2.27, .55, .78, 20)
        planting(m, 26.9, y+1.1, .83, 2.24)

def park_palm(m: Model) -> None:
    palm(m, Random(1996), Vector((0, 0, 0)), 18, -0.32, 9, True, detailed=True)
    for i in range(7):
        a = i*tau/7+.2
        dx, dy = cos(a), sin(a)
        m.beam("bark", (dx*.56, dy*.56, .89), (dx*1.76, dy*1.76, .04), .18)
        m.beam("scar", (dx*1.04, dy*1.04, .61), (dx*1.62, dy*1.62, .14), .085)
    for x, y in ((1.55, -.7), (-1.12, 1.32)):
        planting(m, x, y, .9, .06)


    for x, y, height in ((.63, 1.22, .29), (-.93, -.66, .24), (-1.73, .11, .3)):
        sphere(m, "sandstone", (x, y, .15), (.38, .31, height), IDENTITY)

def stalls(m: Model, style: int) -> None:
    forecourt(m)
    canopy = {3: "pink", 4: "golden", 5: "clay"}[style]
    m.box("ivory" if style == 3 else "peach-limewash", (-9, -10, 0), (6, 10, 3.7))
    m.box("teak", (-10, -12, 3.7), (9.5, 12, 4.2))
    for j in range(-9, 10, 2):
        m.box(canopy, (6, j - 0.65, 0.2), (6.23, j + 0.65, 3.65))
    for j in range(-8, 7, 2):
        m.box(canopy, (j - 0.65, 10, 0.2), (j + 0.65, 10.23, 3.65))
    for x in (-6, -3, 0, 3, 6):
        m.frustum("gold", (x, 11), 4.2, 5.5, 0.4, 0.4, 16)
        m.frustum("ivory", (x, 11), 5.5, 5.73, 0.42, 0.4, 16)
    m.box("teak", (-6, 12, 0.3), (-1, 12.4, 6.2))
    m.box("shadow", (-5.7, 12.4, 0.8), (-1.3, 12.55, 5.85))
    for j in range(6):
        w = 2.6 if j % 3 else 3.6
        m.box("ivory" if j < 5 else "golden", (-5.35, 12.56, 1.5 + j * 0.7), (-5.35 + w, 12.6, 1.63 + j * 0.7))
    m.box("ivory", (-9, -10, 4.2), (-8, 10, 9))
    for x in (-8, 5):
        for y in (-9, 0, 9):
            m.frustum("teak", (x, y), 4.2, 9.2, 0.43, 0.33)
    roof(m, 0, 9.25, 8, 11, canopy)
    awning(m, 5, 0, 8.9, 3.55, 1.8, canopy, stripes=11)
    for y in range(-8, 9, 2):
        m.frustum("sea", (8, y), 4.2, 5.1, 0.62, 0.82)
        sphere(m, "golden" if y % 4 else "coral", (8, y, 5.12), (0.77, 0.77, 0.44), IDENTITY)
    m.box("teak", (6.25, -10.2, 2.96), (6.61, 10.2, 3.34))
    m.box("deck", (6.23, -10.25, 1.14), (6.42, 10.25, 1.32))
    for y in (-8.1, -3.1, 3.7, 8.1):
        m.frustum("teak", (10.35, y), 0, 1.85, .28, .22, 12)
        m.frustum("glazed-ceramic", (10.35, y), 1.8, 2.06, .71, .8, 24)
        m.frustum(canopy, (10.35, y), 2.03, 2.21, .79, .73, 24)
    for x in (-7.6, -1.2, 5):
        m.box("teak", (x-.22, 12.06, 4.2), (x+.22, 12.5, 8.9))
        m.box("glazed-ceramic", (x-.31, 12.13, 8.6), (x+.31, 12.67, 8.98))
    m.beam("teak", (-8.25, 12.41, 8.93), (7.2, 12.41, 8.93), .34)
    if style == 3:
        m.frustum("golden", (0, 0), 12.95, 17.5, 0.3, 2.3, 32)
        sphere(m, "pink", (0, 0, 18.4), (2.44, 2.44, 2.51), IDENTITY)
        for i in range(16):
            a = i*tau/16
            b = a + .35
            m.beam("teak", (.67*cos(a), .67*sin(a), 13.75), (2.23*cos(b), 2.23*sin(b), 17.44), .12)
        for y in (-4.8, 3.2):
            m.box("turquoise", (7.4, y-.76, 4.2), (9.25, y+.82, 5.36))
            m.box("ivory", (7.6, y-.55, 5.35), (9.1, y+.65, 5.5))
            for j in range(3):
                sphere(m, ("coral", "pink", "golden")[j], (8.33, y-.35+.34*j, 5.48), (.33, .25, .23), IDENTITY)
        m.box("glazed-ceramic", (6.6, -7.75, 4.21), (9.18, -5.55, 5.87))
        m.box("sea", (6.82, -7.55, 5.89), (8.96, -5.75, 5.99))
        for j in range(4):
            m.beam("aqua", (6.96, -7.37+j*.47, 6), (8.82, -7.37+j*.47, 6), .11)
        for y in (.3, 1.22, 2.17):
            m.frustum("golden", (8.36, y), 4.22, 5.42, .12, .29, 12)
            sphere(m, "ivory", (8.36, y, 5.45), (.32, .32, .34), IDENTITY)
    elif style == 4:
        m.box("courses", (-6, -7, 6), (-2, -3, 15.5))
        m.box("teak", (-6.4, -7.4, 15.5), (-1.6, -2.6, 16.4))
        m.box("slate", (6.7, 2.2, 4.18), (9.15, 6.94, 4.52))
        for y in range(3, 7):
            m.beam("bronze", (6.85, y, 4.6), (9, y, 4.6), .15)
        for y in (3.6, 5.25):
            m.beam("coral", (7.1, y, 4.76), (8.4, y+.32, 4.76), .24)
        for y in (-7.45, -5.3):
            m.frustum("bronze", (8.05, y), 4.22, 4.53, .83, .8, 24)
            m.frustum("glazed-ceramic", (8.05, y), 4.52, 4.65, .68, .68, 24)
            for j in range(4):
                a = j*tau/4+.4
                m.beam("golden", (8.05+.32*cos(a), y+.32*sin(a), 4.71),
                       (8.05+.55*cos(a), y+.55*sin(a), 4.71), .22)
        m.beam("painted-iron", (-7, -5, 15.88), (-1.1, -5, 15.88), .24)
    else:
        for y in (-5, 5):
            umbrella(m, 10.5, y, "coral", 0.9)
            m.frustum("teak", (10.6, y), .65, 1.95, .19, .19, 12)
            m.frustum("deck", (10.6, y), 1.95, 2.23, 1.43, 1.43, 24)
            m.frustum("ivory", (11.2, y+.36), 2.23, 2.49, .35, .35, 16)
            for side in (-1, 1):
                v = y+side*1.9
                m.box("coping", (10.06, v-.32, .75), (11.14, v+.32, .91))
                for x in (10.18, 11.02):
                    m.beam("teak", (x, v-.22, 0), (x, v-.22, .9), .18)
                    m.beam("teak", (x, v+.22, 0), (x, v+.22, .9), .18)
        for y in (-.67, .54):
            m.frustum("clay", (8.35, y), 4.21, 4.63, .61, .56, 24)
            m.frustum("glazed-ceramic", (8.35, y), 4.63, 4.74, .48, .45, 24)


    for y in (-8.7, -5.8, 5.8, 8.7):
        m.beam("painted-iron", (5.05, y, 8.93), (7.18, y, 7.48), .22)
        m.frustum("bronze", (7.18, y), 7.03, 7.4, .5, .31, 16)
        m.frustum("lamp", (7.18, y), 6.84, 7.04, .29, .37, 16)
    if style == 3:
        for y in (-.64, .0, .64):
            m.frustum("ivory", (8.82, y), 5.7, 6.19, .22, .31, 16)
            m.frustum("pink", (8.82, y), 6.16, 6.25, .31, .31, 16)
        m.box("turquoise", (7.91, -1.06, 4.2), (9.45, 1.06, 5.7))
        m.box("glazed-ceramic", (7.8, -1.21, 5.68), (9.54, 1.21, 5.81))
    elif style == 4:
        for x in (7.22, 7.9, 8.58):
            m.frustum("grill-ember", (x, 4.7), 4.53, 4.65, .21, .25, 12)
        for z in (13.55, 14.52):
            m.box("roof-clay", (-5.97, -2.98, z), (-2.07, -2.75, z+.32))
        m.box("painted-iron", (-5.76, -6.75, 16.41), (-2.24, -3.25, 16.5))
    else:
        for y in (-6.22, 5.91):
            m.frustum("towel-blue", (10.68, y), 2.24, 2.55, .27, .33, 16)
        for j in range(6):
            y = -8.5+j*3.4
            m.beam("ivory", (6.24, y-.8, 1.6), (6.24, y, 2.38), .14)
            m.beam("ivory", (6.24, y, 2.38), (6.24, y+.8, 1.6), .14)

def camp(m: Model) -> None:
    forecourt(m, "sand")
    palm(m, Random(82), Vector((-9, 9, 0)), 13, 0.32, 8, True)
    for i, y in enumerate((-6, 4)):
        x = -3 + i * 5
        for side in (-1, 1):
            m.beam("golden" if i else "turquoise", (x, y, 8), (x, y + side * 5, 0.1), 13, depth=0.26)
            m.beam("ivory", (x + 6, y, 8.4), (x + 6, y + side * 5, 0.1), 0.34)
            m.solid("straw", [(x + 6, y, 8), (x + 6, y + side * 5, 0), (x + 6, y + side * 2.5, 0)], [(0, 1, 2)])
        m.solid("shadow", [(x + 5.98, y, 8), (x + 5.98, y + 3, 0), (x + 5.98, y - 3, 0)], [(0, 1, 2)])
        m.beam("teak", (x - 6.4, y, 8), (x + 6.4, y, 8), 0.36)
        for sign in (-1, 1):
            px = x + sign * 6
            m.beam("ivory", (px, y, 8), (px, y + 5, 0.1), 0.22)
            m.beam("straw", (px, y + 2.5, 4), (px + sign * 1.3, y + 6.3, 0.1), 0.13)
            m.box("teak", (px + sign * 1.3 - 0.18, y + 6.1, 0), (px + sign * 1.3 + 0.18, y + 6.42, 0.84))
        for j in range(4):
            m.beam("deck", (x - 6.4, y + 1 + j, 6.44 - 1.58 * j), (x + 6.4, y + 1 + j, 6.44 - 1.58 * j), 0.15)
        for px in (x-6.19, x+6.19):
            m.beam("ivory", (px, y, 8.19), (px, y-4.97, .22), .27)
            m.beam("ivory", (px, y, 8.19), (px, y+4.97, .22), .27)
        m.beam("teak", (x+6.43, y, .13), (x+6.43, y, 8.27), .23)
        m.box("deck", (x+5.6, y-1.74, .02), (x+8.12, y+1.74, .22))
        for j in range(5):
            yy = y-1.53+j*.65
            m.box("straw", (x+5.69, yy-.06, .21), (x+8.03, yy+.06, .29))
    for j in range(-4, 5, 2):
        m.box("deck", (j, 10, 1.8), (j + 1.92, 13, 2.1))
    for j in (-3, 5):
        m.box("teak", (j, 10.3, 0), (j + 0.6, 12.7, 1.8))
    m.frustum("turquoise", (2, 11), 2.1, 3.4, 0.44, 0.4)
    for i in range(9):
        a = i*tau/9
        sphere(m, "sandstone", (-6.55+1.43*cos(a), 3.93+1.43*sin(a), .25), (.53, .45, .35), IDENTITY)
    m.frustum("shadow", (-6.55, 3.93), 0, .17, .93, .93, 24)
    for a in (-.43, .64, 1.97):
        m.beam("teak", (-6.55-.83*cos(a), 3.93-.83*sin(a), .24),
               (-6.55+.83*cos(a), 3.93+.83*sin(a), .27), .25)
    for y in (6.45, 7.34):
        m.frustum("coral", (10.1, y), .23, .91, .45, .36, 16)
    lantern(m, 4, -1, 0)


    for x, y, paint in ((3.85, -6, "clay"), (9.12, 4.1, "turquoise")):
        m.box(paint, (x-.55, y-.69, .28), (x+.55, y+.69, .64))
        m.frustum(paint, (x+.47, y), .37, .62, .71, .71, 24)
        m.beam("ivory", (x+.6, y-.68, .62), (x+.6, y+.68, .62), .08)
    for side in (-1, 1):
        m.beam("canvas-shadow", (8.44, 4, 7.9), (8.44, 4+side*2.4, 3.7), .11)
        m.beam("straw", (8.49, 4+side*2.4, 3.7), (8.55, 4+side*3, .32), .14)

def grill_pavilion(m: Model) -> None:
    forecourt(m, "lawn")
    pavilion(m)
    m.box("courses", (9.1, -7.5, .45), (12.34, -2.1, 3.12))
    m.box("coping", (8.9, -7.76, 2.99), (12.78, -1.9, 3.46))
    m.box("painted-iron", (9.05, -7.63, 3.42), (12.66, -2.06, 3.88))
    m.box("grill-ember", (9.37, -7.28, 3.82), (12.34, -2.41, 3.94))
    for j in range(8):
        y = -7.25 + j*.67
        m.beam("iron", (9.28, y, 4.04), (12.47, y, 4.04), .24)
    for y in (-6.63, -4.94, -3.14):
        m.beam("clay", (10.43, y, 4.21), (12.02, y+.24, 4.21), .43)
        m.beam("golden", (10.48, y+.2, 4.16), (12.33, y+.5, 4.16), .19)
    m.box("courses", (-7, -7, 2.07), (-3, -3, 16.11))
    for z in range(9, 17):
        m.box("roof-clay", (-3.02, -6.94, z-.5), (-2.91, -3.06, z-.02))
    m.box("coping", (-7.5, -7.5, 16.04), (-2.5, -2.5, 16.7))
    m.box("painted-iron", (-7, -7, 16.7), (-3, -3, 16.8))
    m.beam("bronze", (11.84, -7.55, 1.11), (11.84, -2.35, 1.11), .22)
    for j in (-6, 1, 8):
        m.frustum("teak", (j, 11.9), .19, 1.72, .4, .31, 16)
        m.frustum("deck", (j, 11.9), 1.7, 2, 1.75, 1.75, 28)
        m.frustum("ivory", (j+.56, 11.75), 2, 2.22, .53, .59, 20)
        m.frustum("coral", (j-.47, 12.15), 2, 2.57, .21, .16, 16)
    lantern(m, 11.5, 6.5, .16)

    for n in range(6):
        y = -7.30+n*.84
        m.frustum("painted-iron", (12.28, y), 2.88, 3.05, .13, .13, 12)
    for x in (8.13, 8.64):
        m.beam("bronze", (x, -1.83, .35), (x, -1.83, 2.17), .15)
    m.beam("teak", (8.04, -1.83, 2.17), (8.75, -1.83, 2.17), .24)

def rental_bike(m: Model, x: float, y: float, angle: float, paint: str) -> None:
    turn = Matrix.Translation((x, y, .18)) @ Matrix.Rotation(angle, 4, "Z")
    rear, front = (-3.05, 0, 2.16), (3.05, 0, 2.16)
    for cx, _, cz in (rear, front):
        for radius, thickness, material in ((2.08, .43, "bike-rubber"), (1.80, .21, "bike-alloy")):
            points = [(cx + radius*cos(i*tau/24), 0, cz + radius*sin(i*tau/24)) for i in range(24)]
            for a, b in zip(points, points[1:] + points[:1], strict=True):
                m.beam(material, a, b, thickness, turn)
        for i in range(8):
            a = i*tau/8 + .17
            m.beam("bike-spoke", (cx, 0, cz), (cx+1.75*cos(a), 0, cz+1.75*sin(a)), .13, turn)
        m.box("bike-alloy", (cx-.23, -.35, cz-.23), (cx+.23, .35, cz+.23), turn)
    crank, seat, head = (-.46, 0, 2.32), (-1.51, 0, 4.91), (1.64, 0, 4.85)
    for a, b in ((rear, seat), (rear, crank), (seat, crank), (head, crank), (seat, head)):
        m.beam(paint, a, b, .51, turn)
    for side in (-1, 1):
        m.beam("bike-alloy", (1.82, 0, 4.54), (3.05, .25*side, 2.22), .26, turn)
        m.beam("painted-iron", (2.12, 0, 5.59), (2.27, .86*side, 5.72), .23, turn)
        m.box("bike-rubber", (2.13, side*.85-.23, 5.61), (2.55, side*.85+.23, 5.83), turn)
    m.beam("bike-alloy", seat, (-1.64, 0, 5.35), .22, turn)
    m.box("bike-rubber", (-2.2, -.31, 5.30), (-1.06, .31, 5.61), turn)
    m.beam("bike-alloy", head, (2.12, 0, 5.59), .24, turn)
    m.beam("bike-alloy", (-.46, -.36, 2.32), (.02, -.54, 1.91), .20, turn)
    m.box("bike-rubber", (-.22, -.89, 1.8), (.44, -.49, 2.0), turn)
    m.box("golden", (3.00, -.27, 3.82), (3.43, .27, 4.17), turn)
    m.box("coral", (-3.46, -.25, 3.84), (-3.10, .25, 4.11), turn)


def bicycle_hire(m: Model) -> None:
    for name, color in (
        ("bike-rubber", "#21262a"), ("bike-spoke", "#a0b0b2"), ("bike-alloy", "#e1e7df"),
        ("bike-red", "#f24738"), ("bike-turquoise", "#2cc6b0"), ("bike-yellow", "#ffba33"),
    ):
        material(name, color, rough=.48)
    m.prism("plinth", [(-13,-12), (12,-12), (13,-10), (13,12), (11,13), (-13,13)], -.27, 0)
    m.box("paving", (-12,-11,0), (12,12,.13))
    for x in range(-11, 13, 3):
        m.box("coping", (x,-11,.13), (x+.07,12,.145))
    for y in range(-10, 12, 3):
        m.box("coping", (-12,y,.13), (12,y+.07,.145))
    m.box("teak", (-11.5,-10.5,.13), (-.8,3.0,7.3))
    m.box("weatherboard", (-11.4,-10.4,.6), (-.74,3.1,7.13))
    for i in range(7):
        z = 1.05+.86*i
        m.box("aqua", (-.72,-10.37,z), (-.54,3.07,z+.11))
        m.box("weatherboard", (-11.44,3.10,z), (-.60,3.25,z+.11))
    m.box("painted-iron", (-.59,-8.35,2.62), (-.39,.08,5.3))
    m.box("sea", (-.35,-7.96,2.91), (-.24,-.29,4.97))
    m.box("teak", (-.44,-8.56,2.61), (.6,.29,2.91))
    for i in range(4):
        y = -7.63 + 1.90*i
        m.beam("ivory", (-.22,y,3.05), (-.22,y,4.96), .17)
    m.box("blue-shingle", (-12.15,-11.22,7.24), (-.26,3.78,7.69))
    for y in range(-11, 5, 2):
        m.beam("blue", (-12.04,y,7.73), (-.29,y,7.73), .15)
    awning(m, -.26, -3.76, 7.25, 3.42, 1.7, "turquoise", stripes=7)
    for y in (-9.70, 2.23):
        m.beam("painted-iron", (2.9,y,.15), (2.9,y,6.44), .29)
    m.box("blue", (-7.2,3.17,4.43), (-2.11,3.48,6.99))
    # An enamel bicycle pictogram signs the counter's approach.
    for x in (-6.26, -3.11):
        points = [(x+.71*cos(i*tau/16), 3.53, 5.29+.71*sin(i*tau/16)) for i in range(16)]
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            m.beam("ivory", a, b, .14)
    for a, b in (((-6.26,5.29),(-5.50,6.29)),((-4.57,5.37),(-5.50,6.29)),
                 ((-4.57,5.37),(-3.69,6.35)),((-5.50,6.29),(-3.69,6.35)),
                 ((-3.69,6.35),(-3.11,5.29))):
        m.beam("ivory", (a[0],3.53,a[1]), (b[0],3.53,b[1]), .16)
    for x in (2.5, 6.3, 10.4):
        for y in (3.6, 7.6):
            m.beam("painted-iron", (x,y,.16), (x,y,1.67), .29)
        m.beam("painted-iron", (x,3.6,1.67), (x,7.6,1.67), .31)
    m.beam("painted-iron", (2.5,3.6,.35), (10.4,3.6,.35), .26)
    rental_bike(m, 2.5, 6.7, -.66, "bike-turquoise")
    rental_bike(m, 6.5, 8.8, -.66, "bike-red")
    rental_bike(m, 8.8, .35, -.66, "bike-yellow")
    m.box("teak", (-9.0,7.9,.15), (-5.0,9.8,.48))
    m.box("lawn", (-8.75,8.15,.48), (-5.18,9.61,.78))
    for x in (-8.3, -7.1, -5.9):
        planting(m, x, 8.83, .8, .73)


    m.box("painted-iron", (-.26, -9.82, 3.16), (.15, -8.85, 4.06))
    for y in (-9.63, -9.40, -9.17):
        m.beam("golden", (.17, y, 3.39), (.17, y, 3.82), .09)
    for x in (-8.7, -7.1):
        m.frustum("bike-alloy", (x, 6.58), .16, 1.54, .16, .16, 16)
        m.frustum("coral", (x, 6.58), 1.5, 1.93, .28, .28, 16)
        m.beam("bike-rubber", (x, 6.29, 1.95), (x, 6.87, 1.95), .14)

def conservatory(m: Model) -> None:
    forecourt(m)
    m.box("coping", (-9, -11, 0), (9, 11, 1))
    m.box("aqua", (-8, -10, 1), (8, 10, 6))
    for a in range(18):
        angle = a * pi / 18
        p, q = (8 * cos(angle), 6 + 8 * sin(angle)), (8 * cos(angle + pi / 18), 6 + 8 * sin(angle + pi / 18))
        m.solid(
            "sky" if a % 3 else "turquoise",
            [(p[0], -10, p[1]), (p[0], 10, p[1]), (q[0], 10, q[1]), (q[0], -10, q[1])],
            [(0, 1, 2, 3)],
        )
        for y in range(-10, 11, 4):
            m.beam("ivory", (p[0], y, p[1]), (q[0], y, q[1]), 0.32)
        if a % 3 == 0:
            m.beam("ivory", (p[0], -10, p[1]), (p[0], 10, p[1]), 0.27)
        if a in (1, 4, 7, 10, 14):
            px, pz = p[0]*1.002, p[1]+.036
            qx, qz = q[0]*1.002, q[1]+.036
            m.solid("aqua", [(px, -5.5, pz), (px, -2.2, pz),
                            (qx, -1.05, qz), (qx, -4.1, qz)], [(0, 1, 2, 3)])
        m.solid("sea", [(0, 10, 6), (p[0], 10, p[1]), (q[0], 10, q[1])], [(0, 1, 2)])
        if a % 2 == 0:
            m.beam("ivory", (0, 10, 6), (p[0], 10, p[1]), 0.25)
    for j in range(-10, 11, 4):
        m.beam("ivory", (8, j, 1), (8, j, 6.25), 0.38)
        flower_box(m, 8, j, 0.8, IDENTITY)
    windows(m, 10, (-4, 4), 1.1, pi / 2)
    m.box("painted-iron", (-1.92, 10.08, 1), (1.92, 10.46, 5.7))
    m.box("sky", (-1.6, 10.44, 1.31), (1.6, 10.55, 5.33))
    m.box("glazed-ceramic", (-.13, 10.54, 1.27), (.13, 10.66, 5.53))
    for x in (-2.36, 2.36):
        m.frustum("clay", (x, 11.7), .05, .98, .43, .71, 16)
        planting(m, x, 11.7, .86, .96)
    for x in (-5.2, 5.2):
        m.beam("bronze", (x, 10.12, 8.1), (x, 10.65, 6.08), .2)
    m.box("coping", (-7.94, 10.07, 6), (7.94, 10.64, 6.28))
    m.box("coping", (7.99, -10.1, 6), (8.56, 10.08, 6.33))
    m.beam("bronze", (8.5, 8.85, 6.18), (8.5, 8.85, .73), .22)


    for y in (-7.75, -3.75, .25, 4.25, 8.25):
        m.box("painted-iron", (8.01, y-.95, 2.15), (8.21, y+.95, 5.29))
        for j in range(3):
            pos = y-.63+j*.63
            m.box("sky", (8.18, pos-.26, 2.38), (8.25, pos+.26, 5.03))
            m.beam("aqua", (8.27, pos-.18, 3.26), (8.27, pos+.18, 3.78), .09)
    m.beam("ivory", (8.26, -9.99, 3.23), (8.26, 10, 3.23), .11)
    for x in (-5.75, 5.75):
        m.box("painted-iron", (x-.53, 10.01, 7.82), (x+.53, 10.17, 9.6))
        for j in range(4):
            m.beam("ivory", (x-.42, 10.22, 8.04+j*.43),
                   (x+.42, 10.22, 8.04+j*.43), .10)

def terminal(m: Model) -> None:
    forecourt(m)
    m.box("ivory", (-8, -11, 0), (7, 11, 7))
    windows(m, 7, (-7, 0, 7), 0.9, 0)
    windows(m, 11, (-3, 3), 0.9, pi / 2)
    roof(m, 0, 7.5, 9, 13, "blue")
    m.box("coping", (-8, -10, 7), (-2, -4, 14))
    m.taper("sea", (-9, -11, 14), (-1, -3, 17), (1.12, 1.12))
    m.box("ivory", (-10, -12, 17), (0, -2, 17.6))
    for j in range(5):
        y = 0.5 + 2 * j
        m.beam("ivory", (-1, y - 12, 14), (-0.56, y - 12, 17), 0.23)
        m.beam("ivory", (y - 10, -3, 14), (y - 10, -2.56, 17), 0.23)
    m.frustum("golden", (-5, -7), 17.6, 18.5, 0.78, 0.42)
    m.frustum("lamp", (-5, -7), 18.5, 19.4, 0.42, 0.42)
    m.box("turquoise", (7, -10, 5.8), (11, 10, 6.3))
    for y in range(-9, 10, 6):
        m.frustum("ivory", (10.7, y), 0, 6.2, 0.19, 0.21)
        m.frustum("painted-iron", (10.7, y), 0, .79, .3, .29, 12)
    for y in (-7.4, -2.8, 3.2, 7.8):
        m.box("glazed-ceramic", (10.32, y-.61, 5.52), (10.75, y+.61, 5.81))
    m.box("painted-iron", (7.16, -2.22, .06), (7.38, 2.22, 4.8))
    m.box("sky", (7.37, -1.94, .31), (7.45, 1.94, 4.48))
    m.beam("ivory", (7.48, 0, .22), (7.48, 0, 4.55), .23)
    m.box("painted-iron", (7.08, -3., 4.76), (7.52, 3., 5.71))
    for j in range(3):
        m.box("glazed-ceramic", (7.51, -2.32+1.47*j, 5.05), (7.55, -1.27+1.47*j, 5.2))
    for y in (-6.55, -5.18):
        m.box("golden", (8.27, y-.34, .17), (10.1, y+.34, .45))
        m.beam("painted-iron", (8.45, y, .43), (8.45, y, 1.69), .12)
        m.beam("painted-iron", (8.47, y, 1.68), (9.35, y, 1.55), .12)
    m.frustum("painted-iron", (-2.02, -9.89), 17.55, 19.74, .21, .12, 16)
    m.beam("painted-iron", (-3.22, -9.89, 19.44), (-.82, -9.89, 19.44), .17)
    m.frustum("coral", (-2.02, -9.89), 19.74, 20.07, .19, .16, 16)


    for y in (3.87, 5.43, 6.99):
        m.box("turquoise", (8.7, y-.69, .03), (9.02, y+.69, .12))
    for y in (4.62, 8.42):
        m.box("painted-iron", (8.41, y-.15, .08), (8.71, y+.15, 1.03))
    m.beam("bronze", (8.56, 4.62, 1.03), (8.56, 8.42, 1.03), .17)
    for x in (-6.52, -4.98, 4.62):
        m.beam("blue", (x, 11.03, 6.74), (x, 11.03, 7.67), .37)

def lighthouse(m: Model) -> None:
    forecourt(m, "sandstone")
    for i, color in enumerate(("limestone", "coral", "ivory", "coral", "ivory")):
        m.frustum(color, (0, 0), i * 3.8, (i + 1) * 3.8, 6 - i * 0.52, 6 - (i + 1) * 0.52, 80)
        m.frustum("coping", (0, 0), i * 3.8, i * 3.8 + 0.21, 6.16 - i * 0.52, 6.16 - i * 0.52, 80)
        m.box("glass", (5.35 - i * 0.52, -0.62, i * 3.8 + 1), (5.96 - i * 0.52, 0.62, i * 3.8 + 2.5))
    m.frustum("teak", (0, 0), 19, 20, 4.2, 5.45, 80)
    m.frustum("lamp", (0, 0), 20, 23, 3, 3, 64)
    for z, depth in ((20.35, .18), (20.92, .11), (21.17, .11), (21.42, .11), (21.67, .11), (22.76, .18)):
        m.frustum("bronze" if depth > .15 else "glazed-ceramic", (0, 0), z, z+depth, 3.04, 3.04, 56)
    for z in (19.34, 19.78):
        radius = 4.2+1.25*(z-19)
        m.frustum("plaster-trim", (0, 0), z, z+.12, radius+.09, radius+.22, 64)
    for i in range(24):
        a, b = tau * i / 24, tau * (i + 1) / 24
        m.frustum("bronze", (5 * cos(a), 5 * sin(a)), 20, 21.6, 0.1, 0.1, 12)
        m.beam("bronze", (5 * cos(a), 5 * sin(a), 21.6), (5 * cos(b), 5 * sin(b), 21.6), 0.24)
        if i % 2 == 0:
            m.frustum("bronze", (3 * cos(a), 3 * sin(a)), 20, 23, 0.17, 0.17, 12)
    m.frustum("coral", (0, 0), 23, 26, 4.1, 0.23, 56)
    m.frustum("gold", (0, 0), 26, 27, 0.32, 0.22)
    for i in range(10):
        a = i * pi / 5
        m.beam("teak", (4.02 * cos(a), 4.02 * sin(a), 23.13), (0, 0, 26.2), 0.16)
        m.beam("teak", (3.8 * cos(a), 3.8 * sin(a), 16.4), (5.23 * cos(a), 5.23 * sin(a), 19.94), 0.34)
    for i in range(4):
        m.box("fort", (5.7, -2.6, 0), (10.7 - i, 2.6, 0.24 * (i + 1)))
    m.box("teak", (4.5, -1.9, 0), (6.1, 1.9, 5))
    m.box("sea", (5.9, -1.4, 0), (6.2, 1.4, 4.5))
    m.box("plaster-trim", (5.84, -2.01, 4.56), (6.44, 2.01, 5.11))
    m.box("painted-iron", (6.23, -.95, .94), (6.37, .95, 1.72))
    m.beam("gold", (6.31, .76, 2.14), (6.31, 1.03, 2.14), .17)
    for y in (-2.56, 2.56):
        for x, z in ((6.44, .95), (8, .69), (10.29, .28)):
            m.beam("painted-iron", (x, y, z), (x, y, z+1.36), .16)
        m.beam("bronze", (6.44, y, 2.32), (10.29, y, 1.63), .24)
    for x in (-5.3, -2.1, 1.1):
        m.box("coping", (x-.54, 6.38, .04), (x+.54, 8, .25))


    for angle in (-.81, .81):
        for i in range(1, 5):
            z = 2.5+i*3.8
            r = 6-.52*z/3.8
            jamb = Matrix.Rotation(angle, 4, "Z")
            m.box("plaster-trim", (r-.15, -.45, z-.82), (r+.13, .45, z+.32), jamb)
            m.box("sea", (r+.12, -.26, z-.66), (r+.19, .26, z+.13), jamb)
            m.beam("bronze", (r+.21, -.26, z-.33), (r+.21, .26, z-.33), .09, jamb)

def waterworks(m: Model) -> None:
    forecourt(m)
    m.box("ivory", (-10, -11, 0), (-2, 5, 8))
    windows(m, -2, (-6, 1), 1.8, 0)
    m.box("coping", (-11, -12, 8), (-1, 6, 8.8))
    for x in (1, 9):
        for y in (-10, -2):
            m.frustum("slate", (x, y), 0, 10.2, 0.44, 0.38)
            m.beam("slate", (x, y, 0.8), (10 - x, y, 10.2), 0.36)
            m.beam("slate", (x, y, 0.8), (x, -12 - y, 10.2), 0.36)
    m.frustum("bronze", (5, -6), 9.9, 10.5, 5.5, 6.2, 64)
    m.frustum("blue", (5, -6), 10.5, 18.5, 6, 6, 64)
    for z in (10.5, 13, 16, 18.5):
        m.frustum("ivory", (5, -6), z, z + 0.3, 6.14, 6.14, 64)
    m.frustum("sky", (5, -6), 18.8, 21, 6.1, 1.1, 64)
    for i in range(16):
        a = i * tau / 16
        m.beam("copper", (5 + 6 * cos(a), -6 + 6 * sin(a), 18.86), (5, -6, 21.46), 0.15)
    for i in (1, 4, 7):
        m.box("copper", (-11, i - 12, 8.8), (-4, i - 10, 9.4))
        for j in range(6):
            m.box("slate", (-10.6 + j, i - 11.9, 9.4), (-10 + j, i - 10.1, 9.54))
    m.frustum("bronze", (5, -6), 21, 21.55, 1.1, 1.1)
    m.beam("copper", (-2, -6, 3), (4.2, -6, 3), .65)
    m.beam("copper", (4.2, -6, 3), (4.2, -6, 10.2), .55)
    for z in (3, 6.2, 9.3):
        m.frustum("bronze", (4.2, -6), z-.13, z+.13, .47, .47, 20)
    for i in range(16):
        a = i*tau/16
        x, y = 5 + 6.01*cos(a), -6 + 6.01*sin(a)
        for z in (10.85, 18.35):
            sphere(m, "gold", (x, y, z), (.15, .15, .15), IDENTITY)
    for x in (4, 6):
        m.frustum("golden", (x, 0.15), 1, 19.4, 0.14, 0.14, 12)
    for j in range(2, 20):
        m.beam("golden", (4, 0.15, j), (6, 0.15, j), 0.15)
    for mat, radius, h in (("fort", 6, 2.6), ("coping", 6.1, 2.95), ("pool", 5.4, 3)):
        m.frustum(mat, (2, 7), h - 0.43 if h > 2.6 else 0, h, radius, radius, 64)
    m.beam("painted-iron", (-2, -.29, 5), (1.37, -.29, 5), .57)
    m.beam("painted-iron", (1.37, -.29, 5), (1.37, 3.55, 5), .57)
    m.beam("painted-iron", (1.37, 3.55, 5), (1.37, 3.55, 3.16), .57)
    for x, y in ((-.63, -.29), (1.37, 2.42)):
        m.frustum("bronze", (x, y), 4.69, 5.32, .39, .39, 20)
    m.frustum("bronze", (1.37, 3.55), 4.68, 5.32, .38, .38, 24)
    m.beam("coral", (1.04, 3.55, 5.52), (1.7, 3.55, 5.52), .19)
    for i in range(14):
        a = i*tau/14
        x, y = 2+5.82*cos(a), 7+5.82*sin(a)
        m.frustum("painted-iron", (x, y), 2.95, 3.77, .115, .115, 12)
        b = (i+1)*tau/14
        m.beam("bronze", (x, y, 3.77), (2+5.82*cos(b), 7+5.82*sin(b), 3.77), .15)
    for x in (-9.12, -5.5):
        m.frustum("coping", (x, 6.35), 0, .38, .91, .91, 16)
        m.frustum("blue", (x, 6.35), .37, 1.22, .61, .64, 16)
        m.frustum("painted-iron", (x, 6.35), 1.18, 1.37, .73, .67, 16)


    for z in (11.83, 14.51, 17.23):
        m.frustum("painted-iron", (5, -6), z, z+.11, 6.04, 6.05, 64)
    for z in (11.28, 17.8):
        m.beam("plaster-trim", (4.1, .055, z), (6, .055, z), .2)
    for y in (5.22, 6.3, 7.38, 8.46):
        m.beam("painted-iron", (8.2, y, 0), (8.2, y, .85), .15)
    m.beam("bronze", (8.2, 5.22, .85), (8.2, 8.46, .85), .19)

def powerhouse(m: Model) -> None:
    forecourt(m)
    m.box("limestone", (-8, -11, 0), (8, 11, 8.5))
    roof(m, 0, 9, 10, 12, "turquoise")
    windows(m, 8, (-7, 0, 7), 2.2, 0)
    windows(m, 11, (-4, 4), 2.2, pi / 2)
    for y in (-7, 4):
        m.frustum("courses", (-5, y), 6, 21, 2.05, 1.48, 48)
        for z in (15, 18, 21):
            r = 1.69 + 0.037 * (21 - z)
            m.frustum("clay", (-5, y), z, z + 0.7, r, r, 48)
        m.frustum("shadow", (-5, y), 21.7, 21.75, 1.24, 1.24, 48)
        for z in (20.64, 21.63):
            m.frustum("bronze", (-5, y), z, z+.19, 1.77, 1.72, 48)
        for a in range(6):
            angle = a*tau/6+.3
            x = -5 + 1.64*cos(angle)
            v = y + 1.64*sin(angle)
            m.beam("painted-iron", (x, v, 18.3), (x, v, 20.65), .17)
    for j in range(-8, 9, 2):
        m.beam("ivory", (9.4, j, 0.2), (9.4, j, 1.8), 0.36)
    m.beam("teak", (9.4, -8, 1.8), (9.4, 8, 1.8), 0.43)
    m.box("plaster-trim", (4.16, 10.9, .04), (7.86, 12.75, .41))
    m.box("painted-iron", (4.36, 11.09, .41), (7.7, 12.56, 2.74))
    m.box("coping", (4.19, 10.93, 2.71), (7.81, 12.73, 3.02))
    for x in (4.84, 5.99, 7.14):
        for z in (1.05, 1.42, 1.79, 2.16):
            m.beam("ivory", (x-.35, 12.61, z), (x+.35, 12.61, z), .12)
        m.frustum("glazed-ceramic", (x, 11.8), 3.02, 3.86, .15, .14, 16)
        for z in (3.16, 3.43, 3.72):
            m.frustum("glazed-ceramic", (x, 11.8), z, z+.11, .24, .21, 16)
    for x in (-4.7, -.9):
        m.frustum("painted-iron", (x, 11.65), 0, 2.43, .26, .23, 20)
        m.frustum("bronze", (x, 11.65), 1.55, 1.91, .36, .35, 20)
        m.beam("copper", (x, 11.63, 2.44), (x, 10.91, 2.44), .43)
    m.beam("painted-iron", (-5.16, 11.66, 1.15), (-.48, 11.66, 1.15), .38)


    m.box("painted-iron", (8.01, -1.64, .05), (8.23, 1.64, 4.69))
    m.box("blue", (8.22, -1.39, .18), (8.37, 1.39, 4.4))
    m.beam("ivory", (8.41, 0, .27), (8.41, 0, 4.43), .13)
    for j in range(4):
        z = 3.21+j*.25
        m.beam("painted-iron", (8.41, -.91, z), (8.41, -.23, z), .11)
        m.beam("painted-iron", (8.41, .23, z), (8.41, .91, z), .11)

def building_site(m: Model) -> None:
    site(m, 2)
    m.box("plaster-trim", (-4.74, -4.8, 1.21), (1.18, -1.7, 1.47))
    for x in (-4.16, -3.02, -1.84, -.63, .55):
        m.beam("painted-iron", (x, -4.63, 1.48), (x, -1.89, 1.48), .12)
        m.beam("painted-iron", (x, -1.89, 1.48), (x, -1.89, 1.92), .12)
    for y in (-4.18, -3.22, -2.25):
        m.beam("painted-iron", (-4.5, y, 1.54), (.93, y, 1.54), .095)
    for i in range(8):
        z = .5+i*.68
        y = 8.98-i*.27
        m.beam("teak", (5.0, y, z), (7, y, z), .22)
    for x in (5.0, 7.0):
        m.beam("teak", (x, 9.15, .46), (x, 6.89, 6.15), .28)
    for x, y in ((3.9, 11.45), (4.92, 11.85), (6.24, 11.64)):
        m.taper("plaster-trim", (x-.61, y-.37, .47), (x+.61, y+.37, .98), (.74, .72))
        m.beam("coral", (x-.31, y, .98), (x+.31, y, .98), .13)


    m.box("deck", (-9.91, 9.6, 1.68), (-6.1, 9.86, 3.71))
    m.box("shadow", (-9.73, 9.86, 1.88), (-6.32, 9.95, 3.49))
    for x in (-9.0, -8.2, -7.4):
        m.beam("golden", (x-.23, 9.96, 2.05), (x+.37, 9.96, 3.23), .17)

def model_for(m: Model, slot: int) -> None:
    if slot == 0:
        camp(m)
    elif slot in (1, 15):
        cabin(m, slot)
    elif slot == 2:
        coastal_house(m)
    elif slot in (3, 4, 5):
        stalls(m, slot)
    elif slot == 6:
        forecourt(m, "lawn")
        tennis(m, -9, -12, 17, 24, "clay")
        umbrella(m, -11, -8, "turquoise")
        m.box("deck", (10.02, -8.6, .89), (11.34, -2.52, 1.13))
        for y in (-8.24, -2.88):
            m.box("painted-iron", (10.2, y-.21, 0), (11.16, y+.21, .94))
        for y in (-7.3, -6.59, -5.9):
            sphere(m, "golden", (10.62, y, 1.28), (.21, .21, .21), IDENTITY)
        m.beam("teak", (11.28, -8.65, 1.83), (11.28, -2.48, 1.83), .33)
    elif slot == 7:
        forecourt(m)
        pool(m, -10, -11, 16, 22, 3)
        for y in (-7, 5):
            umbrella(m, 8.7, y, "coral")
        for y in (-3.8, -.1, 3.6):
            for x in (9.75, 12.54):
                m.beam("painted-iron", (x, y-.48, .24), (x, y+.48, .24), .2)
                for dy in (-.39, .39):
                    m.beam("painted-iron", (x, y+dy, .24), (x, y+dy, .84), .14)
            m.beam("ivory", (9.35, y, 1.09), (12.83, y, .81), 1.28, depth=.17)
            m.beam("towel-blue", (9.76, y, 1.14), (10.94, y, 1.06), 1.16, depth=.12)
    elif slot == 8:
        grill_pavilion(m)
    elif slot == 9:
        pavilion(m)
        for y in (-7, 7):
            flower_box(m, 11, y, 0, IDENTITY)
            lantern(m, 11, y * 0.54, 0)
        for x in (-6.65, 6.65):
            m.frustum("bronze", (x, 6.1), .47, 1.71, .58, .25, 16)
            m.frustum("deck", (x, 6.1), 1.66, 1.95, 1.45, 1.45, 32)
            m.frustum("glazed-ceramic", (x+.3, 5.88), 1.95, 2.23, .41, .45, 16)
            m.frustum("aqua", (x-.42, 6.45), 1.95, 2.53, .27, .28, 16)
        for turn in (0, pi/2):
            face = Matrix.Rotation(turn, 4, "Z")
            for y in (-6, 0, 6):
                m.frustum("bronze", (9.96, y), 5.1, 5.99, .09, .09, 12, face)
                m.frustum("lamp", (9.96, y), 4.66, 5.14, .25, .33, 16, face)
                m.frustum("bronze", (9.96, y), 5.05, 5.29, .4, .09, 16, face)
    elif slot == 10:
        bicycle_hire(m)
    elif slot == 11:
        conservatory(m)
    elif slot == 12:
        terrace_hotel(m)
    elif slot == 13:
        terminal(m)
    elif slot == 14:
        lighthouse(m)
    elif slot == 16:
        park_palm(m)
    elif slot == 17:
        building_site(m)
    elif slot == 18:
        waterworks(m)
    else:
        powerhouse(m)


def frame(slot: int, directory: str) -> str:
    scale = 2 if slot == 12 else 1
    scene = sprite_scene(80 * scale, 64 * scale, 94 if slot == 12 else 40)
    getattr(scene, "cycles").samples = 64
    scene.render.threads = 4 if slot == 10 else 8
    scene.render.resolution_percentage = 100 // scale
    palette()
    m = Model()
    model_for(m, slot)
    m.finish({part: 0.06 for part in m.parts if part not in ("leaf", "hedge") and not part.startswith("blade")})
    path = f"{directory}/{slot}.png"
    render_frame(path)
    return path


def main() -> None:
    with TemporaryDirectory(prefix="village-") as tmp:
        for name, start, cols in (("resort-buildings", 0, 4), ("island-services", 16, 2)):
            frames = [frame(i, tmp) for i in range(start, start + cols**2)]
            save_sheet(frames, cols, ROOT / f"art/{name}.webp")


if __name__ == "__main__":
    main()
