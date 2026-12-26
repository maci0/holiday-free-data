"""Build the leisure venues, from the mirror-ball disco to the lifeguard tower.

A venue stands on a square terrace 15.8 units wide. One unit is four pixels on the map.
The camera looks at the front corner, so VIEW turns a model's +X toward the viewer and
its +Y toward the right of the screen. The game draws moving lights over some venues,
and their builders take the phase of that animation.
"""

import sys
from collections.abc import Callable
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import IDENTITY, MATERIALS, Model, material, sphere
from palm_render import palm

TERRACE = 7.9
Point = tuple[float, float, float]


def turn(a: float) -> Matrix:
    return Matrix.Rotation(a, 4, "Z")


VIEW = turn(pi / 4)
# Lays a prism's outline (across, up) on an upright plane that faces +X.
UPRIGHT = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def at(x: float, y: float, z: float = 0) -> Matrix:
    return Matrix.Translation((x, y, z))


def orb(m: Model, mat: str, pos, axes, frame: Matrix = IDENTITY) -> None:
    sphere(m, mat, pos, axes, frame)


def flowers(m: Model, pos, r: float, color: str = "pink") -> None:
    frame = Matrix.Translation(pos) @ Matrix.Scale(r, 4)
    orb(m, "hedge", (0, 0, 0.32), (1, 1, 0.6), frame)
    for i in range(25):
        direction = frame @ turn(i * 2.4)
        if i < 18:
            orb(m, "blade2" if i % 2 else "blade3", (0.84, 0, 0.31), (0.41, 0.18, 0.15), direction)
        lean = Matrix.Rotation((i / 24) ** .5 * 1.38, 4, "Y")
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


def terrace(m: Model, mat: str = "paving", r: float = TERRACE) -> None:
    m.box("fort", (-r + 0.08, -r + 0.08, -0.7), (r - 0.08, r - 0.08, -0.11))
    m.box(mat, (-r + 0.23, -r + 0.23, -0.11), (r - 0.23, r - 0.23, 0))
    for side in range(4):
        frame = turn(side * pi / 2)
        for i in range(10):
            length = (2 * r - 0.54) / 10
            y = length * i - r
            m.box("coping", (r - 0.54, y, -0.38), (r, y + length - 0.03, 0.05), frame)
            m.box("marble" if i % 2 else "sandstone", (r - .5, y + .21, .051), (r - .19, y + length - .23, .078), frame)


def ring_points(inner: float, outer: float, a: float, b: float, steps: int = 1) -> list[tuple[float, float]]:
    """Outline of a ring sector between two bearings."""
    bearings = [a + (b - a) * i / steps for i in range(steps + 1)]
    return ([(inner * cos(t), inner * sin(t)) for t in reversed(bearings)]
            + [(outer * cos(t), outer * sin(t)) for t in bearings])


def tile_ring(m: Model, colors, count: int, inner: float, outer: float, z: float, frame: Matrix = IDENTITY) -> None:
    for i in range(count):
        a = tau * i / count
        m.prism(colors[i % len(colors)], ring_points(inner, outer, a, a + tau / count - 0.016), z, z + 0.035, frame)


def arc_wall(m: Model, mat: str, inner: float, outer: float, a: float, b: float, z0: float, z1: float,
             frame: Matrix = IDENTITY) -> None:
    steps = max(4, round((b - a) * outer * 1.6))
    for i in range(steps):
        m.prism(mat, ring_points(inner, outer, a + (b - a) * i / steps, a + (b - a) * (i + 1) / steps), z0, z1, frame)


def inset(outline, distance: float) -> list[tuple[float, float]]:
    """Move every edge of a convex anticlockwise outline inward. A negative distance grows it."""
    lines = []
    for (ax, ay), (bx, by) in zip(outline, (*outline[1:], outline[0]), strict=True):
        along = Vector((bx - ax, by - ay)).normalized()
        lines.append((Vector((ax - along.y * distance, ay + along.x * distance)), along))
    corners = []
    for (p, d), (q, e) in zip((lines[-1], *lines[:-1]), lines, strict=True):
        t = ((q.x - p.x) * e.y - (q.y - p.y) * e.x) / (d.x * e.y - d.y * e.x)
        corners.append((p.x + d.x * t, p.y + d.y * t))
    return corners


def tube(m: Model, mat: str, points, thick: float, frame: Matrix = IDENTITY, *, closed: bool = False) -> None:
    ends = (*points[1:], points[0]) if closed else points[1:]
    for a, b in zip(points, ends, strict=False):
        m.beam(mat, a, b, thick, frame)
    for point in points:
        orb(m, mat, point, (thick * .54,) * 3, frame)


def arch(half: float, spring: float, steps: int = 16) -> list[tuple[float, float]]:
    """Doorway outline (across, up) with a round head."""
    return [(half, 0), *((half * cos(pi * i / steps), spring + half * sin(pi * i / steps)) for i in range(steps + 1)),
            (-half, 0)]


def sign_text(text: str, style: str, size: float, position, *, facing: float = 0, bold: float = 0,
              depth: float = .008) -> None:
    label = bpy.data.curves.new(text, "FONT")
    assert isinstance(label, bpy.types.TextCurve)
    label.body = text
    label.align_x = "CENTER"
    label.align_y = "CENTER"
    label.size = size
    label.offset = bold
    label.space_character = 1 + bold * 2.2 / size
    label.extrude = depth
    label.bevel_depth = 0.012
    label.materials.append(MATERIALS[style])
    obj = bpy.data.objects.new(text, label)
    obj.location = position
    obj.rotation_euler = (turn(facing) @ UPRIGHT).to_euler()
    scene = bpy.context.scene
    assert scene
    scene.collection.objects.link(obj)


def lantern(m: Model, x: float, y: float, z: float, color: str) -> None:
    m.frustum("bronze", (x, y), 0, 0.33, 0.35, 0.25, 12)
    m.frustum("navy", (x, y), 0.25, z, 0.17, 0.12, 12)
    orb(m, color, (x, y, z + .1), (0.42, 0.42, 0.45))
    m.frustum("bronze", (x, y), z + 0.42, z + 0.57, 0.27, 0.09, 16)


def person(m: Model, x: float, y: float, z: float, shirt: str, legs: str, *, facing: float = 0, arms: str = "down",
           seated: bool = False, skin: str = "skin", hair: str = "hair", scale: float = 1, dress: bool = False) -> None:
    """A guest 1.9 units tall who looks along +X before turning."""
    frame = at(x, y, z) @ turn(facing) @ Matrix.Scale(scale, 4)
    if seated:
        frame = frame @ at(0, 0, -.42)
    elif dress:
        m.frustum(legs, (0, 0), .12, 1.0, .40, .17, 16, frame)
    else:
        stride = .13 if arms != "down" else 0
        for side in (-1, 1):
            m.beam(legs, (stride * side, side * .15, 0), (0, side * .11, .86), .22, frame)
    m.taper(shirt, (-.17, -.27, .82), (.17, .27, 1.42), (.94, 1.05), frame)
    orb(m, skin, (0, 0, 1.70), (.225, .215, .255), frame)
    orb(m, hair, (-.055, 0, 1.79), (.225, .235, .215), frame)
    for side in (-1, 1):
        shoulder = (0, side * .30, 1.35)
        hand = {"down": (.06, side * .42, .78), "up": (.10, side * .56, 2.05), "out": (.10, side * .88, 1.48),
                "left": (.1, side * .45 - .33, 1.98 if side < 0 else 1.02),
                "right": (.1, side * .45 + .33, 1.98 if side > 0 else 1.02)}[arms]
        m.beam(shirt, shoulder, Vector(shoulder).lerp(Vector(hand), .45), .16, frame)
        m.beam(skin, Vector(shoulder).lerp(Vector(hand), .42), hand, .125, frame)


class Placed(Model):
    """Adds geometry to another model through one more transform."""

    def __init__(self, model: Model, frame: Matrix) -> None:
        self.parts = model.parts
        self.frame = frame

    def _place(self, verts, m: Matrix, smooth: bool) -> None:
        super()._place(verts, self.frame @ m, smooth)


def potted_palm(m: Model, x: float, y: float, height: float, lean: float, seed: int, color: str, pot: str) -> None:
    m.frustum(pot, (x, y), 0, .62, .98, 1.12, 24)
    m.frustum("teak", (x, y), .60, .66, .98, .98, 24)
    small = height / 11
    palm(Placed(m, at(x, y, .62) @ Matrix.Scale(small, 4)), Random(seed), Vector((0, 0, 0)), 11, lean, 5.0, False, detailed=True)
    for i in range(3):
        a = .4 + i * tau / 3
        flowers(m, (x + .72 * cos(a), y + .72 * sin(a), .56), .40, color)


def cypress(m: Model, x: float, y: float, height: float, rng: Random) -> None:
    """Clipped conifer in a stone urn with flowers around its foot."""
    m.frustum("marble", (x, y), 0, .75, .52, .78, 20)
    m.frustum("sandstone", (x, y), .72, .86, .84, .84, 20)
    for i in range(6):
        a = tau * i / 6
        orb(m, "pink" if i % 2 else "cloth-white", (x + .60 * cos(a), y + .60 * sin(a), .95), (.24, .24, .20))
    tiers = round(height * 9)
    for i in range(tiers):
        t = i / tiers
        r = .74 * (1 - t) ** .72 * min(1, .55 + t * 5)
        for k in range(max(4, round(r * 15))):
            a = k * tau / max(4, round(r * 15)) + i * 1.3
            leaf = r * rng.uniform(.88, 1.10)
            orb(m, ("hedge", "blade1", "blade1", "blade2")[(k + i * 3) % 4], (x + leaf * .8 * cos(a), y + leaf * .8 * sin(a), .95 + t * (height - .95)),
                (.19, .19, .25))


def gumball_machine(m: Model, x: float, y: float) -> None:
    for z0, z1, r0, r1, mat in ((0, .35, 1.15, 1.05, "signal-red"), (.35, 1.5, .55, .55, "signal-red"),
                                (1.5, 2.35, .95, 1.05, "signal-red"), (2.3, 2.5, 1.15, 1.15, "chrome")):
        m.frustum(mat, (x, y), z0, z1, r0, r1, 28)
    rng = Random(9)
    for i in range(230):
        z = 1 - 2 * (i + .5) / 230
        a = i * 2.39996
        r = (1 - z * z) ** .5
        orb(m, rng.choice(("neon-red", "neon-yellow", "neon-cyan", "neon-green", "neon-pink", "cloth-white")),
            (x + 1.22 * r * cos(a), y + 1.22 * r * sin(a), 3.70 + 1.22 * z), (.21, .21, .21))
    m.frustum("signal-red", (x, y), 4.72, 5.12, .82, .60, 28)
    orb(m, "chrome", (x, y, 5.22), (.24, .24, .24))
    front = at(x, y) @ VIEW
    m.box("chrome", (.90, -.40, 1.65), (1.12, .40, 2.2), front)
    m.box("bezel", (1.0, -.22, .42), (1.18, .22, .85), front @ at(-.62, 0))


def venue_materials() -> None:
    for name, color, roughness, metallic, emission in (
        ("skin", "#eab487", .66, 0, 0),
        ("skin-dark", "#9b5f3b", .66, 0, 0),
        ("hair", "#4a2c1d", .8, 0, 0),
        ("blond", "#e6bb55", .8, 0, 0),
        ("cloth-white", "#fbf5e6", .8, 0, 0),
        ("cloth-red", "#e5282d", .8, 0, 0),
        ("cloth-blue", "#2378d8", .8, 0, 0),
        ("cloth-yellow", "#ffc928", .8, 0, 0),
        ("cloth-pink", "#ff5fa8", .8, 0, 0),
        ("cloth-green", "#35b45c", .8, 0, 0),
        ("asphalt", "#50555b", .93, 0, 0),
        ("concrete", "#c5c4ba", .9, 0, 0),
        ("signal-red", "#e0231f", .38, .05, 0),
        ("signal-yellow", "#ffc61f", .55, 0, 0),
        ("cockpit", "#1c5b80", .16, .2, 0),
        ("rotor", "#2c3a42", .42, .22, 0),
        ("beach-sand", "#e2c08a", .94, 0, 0),
        ("wicker", "#d9a45c", .86, 0, 0),
        ("wicker-dark", "#a86f36", .86, 0, 0),
        # Neon tubes keep their hue in daylight only at a modest strength.
        ("neon-pink", "#ff0a86", .3, 0, 0.42),
        ("neon-cyan", "#00b4f0", .3, 0, 0.38),
        ("neon-violet", "#7a22f0", .3, 0, 0.42),
        ("neon-yellow", "#ffb000", .3, 0, 0.42),
        ("neon-green", "#22d422", .3, 0, 0.34),
        ("neon-red", "#ff1c10", .3, 0, 0.36),
        ("bulb", "#ffe08a", .3, 0, 1.2),
        ("bulb-off", "#a8762c", .4, .2, 0),
        ("glow-warm", "#ff9a1f", .4, 0, .50),
        ("disco-wall", "#d0207f", .55, 0, 0),
        ("disco-wall-deep", "#6a2bb0", .35, 0, .08),
        ("disco-trim", "#6c2a96", .5, 0, 0),
        ("disco-roof", "#4c2a86", .6, 0, 0),
        ("disco-roof-light", "#7d45b4", .6, 0, 0),
        ("disco-plaza", "#57407f", .81, 0, 0),
        ("night", "#1f1d4e", .3, .1, 0),
        ("speaker", "#2e2b45", .6, 0, 0),
        ("speaker-cone", "#8f93ad", .4, .3, 0),
        ("facet-white", "#ffffff", .18, .1, .75),
        ("facet-silver", "#d5e6f2", .16, .55, .12),
        ("facet-ice", "#8fd0f5", .16, .4, .15),
        ("facet-blue", "#4b7fc4", .16, .5, 0),
        ("facet-deep", "#34487f", .2, .5, 0),
        ("facet-pink", "#ff8fd2", .18, .3, .3),
        ("facet-gold", "#ffd27a", .18, .3, .3),
        ("theatre-stone", "#f3e4c3", .7, 0, 0),
        ("theatre-shade", "#d9bd8c", .75, 0, 0),
        ("theatre-roof", "#1f8f86", .5, .1, 0),
        ("theatre-rib", "#55b8a8", .5, .1, 0),
        ("theatre-gold", "#eab03a", .34, .45, .12),
        ("curtain", "#cf1a26", .78, 0, .10),
        ("curtain-dark", "#9c0f1c", .82, 0, .05),
        ("stage-boards", "#d08a45", .6, 0, .12),
        ("sky-dusk", "#ff7a2a", .8, 0, .34),
        ("sky-rose", "#f8456e", .8, 0, .28),
        ("sky-night", "#4636a0", .8, 0, .25),
        ("set-sea", "#1489bd", .6, 0, .25),
        ("set-sun", "#ffd62e", .6, 0, .7),
        ("mask-gold", "#ffc93c", .36, .15, .16),
        ("mask-silver", "#e4ecf4", .36, .15, .12),
        ("mask-hole", "#3a1c2e", .8, 0, 0),
        ("seat-red", "#d8202c", .7, 0, 0),
        ("casino-wall", "#b7182a", .6, 0, 0),
        ("casino-dark", "#7d0f20", .6, 0, 0),
        ("casino-gold", "#f0b53a", .32, .45, .1),
        ("wheel-wood", "#8a4722", .42, .1, 0),
        ("wheel-red", "#de1f2a", .45, 0, .05),
        ("wheel-black", "#2b2733", .45, 0, 0),
        ("wheel-green", "#1ba34e", .45, 0, .05),
        ("card", "#fffaf0", .55, 0, .08),
        ("card-black", "#25222e", .5, 0, 0),
        ("dice", "#e3202b", .28, 0, .04),
        ("cabinet", "#2f6fe0", .42, 0, 0),
        ("cabinet-dark", "#234fae", .5, 0, 0),
        ("cabinet-edge", "#ffd02a", .45, 0, .12),
        ("bezel", "#26233d", .5, 0, 0),
        ("screen", "#10143c", .2, 0, .05),
        ("arcade-floor", "#4b3a80", .85, 0, 0),
        ("chrome", "#c6d6e0", .18, .85, 0),
    ):
        # Shows repaint small parts, so their grain must not depend on the frame.
        material(name, color, rough=roughness, metal=metallic, glow=emission, vary=.12, grain=2.6)


def mirror_ball(m: Model, center: Point, r: float, seed: int) -> None:
    """Square mirrors on a dark core, brightest where the sun and the lamps strike them."""
    rng = Random(seed)
    orb(m, "facet-deep", center, (r * .965,) * 3)
    sun = Vector((.80, -.10, .60)).normalized()
    rows = round(pi * r / .62)
    for row in range(rows):
        low, high = (-pi / 2 + pi * (row + k) / rows for k in (.05, .95))
        middle = (low + high) / 2
        count = max(4, round(tau * r * cos(middle) / .62))
        for i in range(count):
            a, b = (tau * (i + k + .5 * (row % 2)) / count for k in (.05, .95))
            normal = Vector((cos(middle) * cos((a + b) / 2), cos(middle) * sin((a + b) / 2), sin(middle)))
            light = normal.dot(sun) + rng.uniform(-.42, .42)
            if rng.random() < .13:
                mat = rng.choice(("facet-pink", "facet-gold", "facet-pink", "facet-white"))
            elif light > .78:
                mat = "facet-white"
            elif light > .42:
                mat = "facet-silver"
            elif light > .02:
                mat = "facet-ice"
            else:
                mat = "facet-blue" if light > -.45 else "facet-deep"
            points = [Vector(center) + r * Vector((cos(e) * cos(t), cos(e) * sin(t), sin(e)))
                      for t, e in ((a, low), (b, low), (b, high), (a, high))]
            m.solid(mat, points, ((0, 1, 2, 3),))


def speaker_stack(m: Model, frame: Matrix, width: float, height: float, rim: str) -> None:
    """Two woofers and a horn in a cabinet that faces +X."""
    half = width / 2
    m.box("speaker", (-.95, -half, 0), (0, half, height), frame)
    tube(m, rim, [(.02, -half + .08, .08), (.02, half - .08, .08), (.02, half - .08, height - .08),
                  (.02, -half + .08, height - .08)], .13, frame, closed=True)
    r = min(half * .74, height * .19)
    for z in (height * .24, height * .64):
        face = frame @ at(0, 0, z) @ Matrix.Rotation(pi / 2, 4, "Y")
        m.frustum("speaker-cone", (0, 0), 0, .10, r, r, 24, face)
        m.frustum("night", (0, 0), .06, .13, r * .80, r * .80, 24, face)
        m.frustum("speaker-cone", (0, 0), .10, .18, r * .52, r * .30, 24, face)
        orb(m, rim, (.15, 0, z), (.13, r * .27, r * .27), frame)
    m.box("speaker-cone", (0, -half * .6, height * .87), (.09, half * .6, height * .945), frame)


def disco(m: Model, phase: int | None = None) -> None:
    """Neon club under a giant mirror ball, with dancers on a lit floor."""
    flash = 0 if phase is None else phase + 1
    primary, second = (("neon-pink", "neon-cyan"), ("neon-cyan", "neon-yellow"), ("neon-yellow", "neon-pink"))[flash]
    terrace(m, "disco-plaza")
    shell = [(-7.0, -7.0), (3.9, -7.0), (3.9, -3.5), (-3.5, 3.9), (-7.0, 3.9)]
    m.prism("night", inset(shell, -.10), 0, .45)
    m.prism("disco-wall", shell, .4, 4.9)
    m.prism("disco-trim", inset(shell, -.22), 4.35, 5.25)
    m.prism("disco-roof", inset(shell, .10), 5.25, 5.42)
    m.prism("disco-roof-light", inset(shell, 1.0), 5.42, 5.60)
    m.prism("disco-roof", inset(shell, 1.75), 5.60, 5.78)
    for z, mat in ((.62, second), (4.28, second), (5.26, primary)):
        edge = inset(shell, -.27 if z > 5 else -.09)
        tube(m, mat, [(x, y, z) for x, y in (edge[1], edge[2], edge[3], edge[4])], .20)
    # Windows glow between slim fins on both side walls.
    for facing, mirror in ((0, 1), (pi / 2, -1)):
        wall = turn(facing)
        for i in range(3):
            y = -mirror * (4.15 + i * 1.12)
            m.box("night", (3.86, y - .43, 1.0), (3.95, y + .43, 3.95), wall)
            for k in range(4):
                lit = (i + k + flash) % 3 != 0
                m.box((primary, second, "neon-violet")[(i + k) % 3] if lit else "disco-trim",
                      (3.94, y - .33, 1.12 + k * .70), (4.0, y + .33, 1.66 + k * .70), wall)
    front = VIEW @ at(.29, 0, 0)
    face = front @ UPRIGHT
    # The doorway glows inside three neon arches.
    m.prism("night", arch(1.62, 2.35), 0, .10, face)
    m.prism("neon-violet", arch(1.05, 1.75), .08, .14, face)
    m.box("night", (.12, -.05, 0), (.20, .05, 2.7), front)
    for half, spring, mat in ((1.95, 2.45, primary), (1.55, 2.25, second), (1.18, 2.0, primary)):
        outline = arch(half, spring)
        tube(m, mat, [(.18, y, z) for y, z in outline], .19, front)
    for side in (-1, 1):
        speaker_stack(m, front @ at(.98, side * 3.55), 2.35, 4.75, second if side < 0 else primary)
    # The sign stands on the roof edge.
    board = VIEW @ at(.05, 0, 5.15)
    outline = [(-5.0, 0), (5.0, 0), (5.35, 1.3), (5.0, 2.6), (-5.0, 2.6), (-5.35, 1.3)]
    m.prism("night", outline, -.18, .20, board @ UPRIGHT)
    tube(m, second, [(.24, y, z) for y, z in inset(outline, .06)], .17, board, closed=True)
    for i in range(16):
        y = -4.7 + i * 9.4 / 15
        for k, z in enumerate((.32, 2.28)):
            orb(m, "bulb" if (i + k + flash) % 2 else "bulb-off", (.25, y, z), (.12, .14, .14), board)
    sign_text("DISCO", primary, 2.55, board @ Vector((.26, 0, 1.27)), facing=pi / 4, bold=.10, depth=.10)
    # A stepped, lit plinth carries the ball.
    hub = VIEW @ at(-4.35, 0)
    for z, r, mat in ((5.7, 2.5, "disco-trim"), (6.0, 2.0, "disco-wall"), (6.3, 1.4, "chrome")):
        m.frustum(mat, (0, 0), z, z + .32, r, r * .94, 32, hub)
        if mat != "chrome":
            tile_ring(m, (primary, second), 24, r * .80, r * .93, z + .30, hub)
    center = hub @ Vector((0, 0, 8.85))
    mirror_ball(m, (center.x, center.y, center.z), 2.72, 11)
    # The floor changes colour with every flash.
    size, cells, start = 1.06, 5, .42
    m.box("chrome", (start - .22, start - .22, 0), (start + size * cells + .22, start + size * cells + .22, .17))
    colors = ("neon-pink", "neon-cyan", "neon-yellow", "neon-violet")
    for i in range(cells):
        for j in range(cells):
            x, y = start + i * size, start + j * size
            lit = (i + j + (flash == 1)) % 2 == 0
            m.box(colors[(i + 2 * j + i * j % 3 + flash) % 4] if lit else "disco-wall-deep",
                  (x + .05, y + .05, .16), (x + size - .05, y + size - .05, .25))
    moves = ("up", "left", "out", "right", "up")
    for i, (x, y, shirt, legs, skin, hair, dress) in enumerate((
        (1.55, 1.75, "cloth-white", "cloth-white", "skin-dark", "hair", False),
        (3.30, 1.30, "cloth-red", "cloth-red", "skin", "blond", True),
        (1.35, 3.70, "cloth-yellow", "cloth-blue", "skin", "hair", False),
        (3.70, 3.45, "cloth-blue", "night", "skin-dark", "hair", False),
        (4.85, 2.60, "cloth-white", "cloth-pink", "skin", "hair", True),
        (2.80, 4.95, "cloth-green", "cloth-white", "skin", "blond", False),
    )):
        person(m, x, y, .25, shirt, legs, facing=pi / 4 + .5 * sin(i * 2.1 + flash * 2), arms=moves[(i + 2 * flash) % 5],
               skin=skin, hair=hair, dress=dress)
    for side, seed in ((-1, 5), (1, 8)):
        spot = VIEW @ Vector((.1, side * 8.85, 0))
        potted_palm(m, spot.x, spot.y, 5.2, side * -.10, seed, "pink", "disco-trim")
        spot = VIEW @ Vector((3.9, side * 6.0, 0))
        lantern(m, spot.x, spot.y, 1.75, "neon-cyan" if side < 0 else "neon-pink")


def curtain(m: Model, frame: Matrix, edge: float, side: int, height: float) -> None:
    """Gathered drape that is wide at the rail and tied back low at the frame."""
    folds = 7
    rows = 9
    points = []
    for row in range(rows + 1):
        t = row / rows
        waist = 1 - .60 * sin(min(1, t / .72) * pi / 2) ** 2 + (.30 * (t - .72) / .28 if t > .72 else 0)
        for i in range(folds * 4 + 1):
            u = i / (folds * 4)
            y = edge - 2.75 * waist * u
            points.append((.24 * cos(u * folds * tau) + .30, side * y, height * (1 - t)))
    width = folds * 4 + 1
    for i in range(folds * 4):
        faces = [(row * width + i, row * width + i + 1, (row + 1) * width + i + 1, (row + 1) * width + i)
                 for row in range(rows)]
        used = sorted({v for face in faces for v in face})
        m.solid("curtain" if i % 4 in (0, 3) else "curtain-dark", [points[v] for v in used],
                [tuple(used.index(v) for v in face) for face in faces], frame, True)
    tie = height * .28
    m.beam("theatre-gold", (.66, side * edge, tie + .12), (.66, side * (edge - 1.18), tie - .05), .20, frame)
    orb(m, "theatre-gold", (.70, side * (edge - .25), tie), (.17, .2, .3), frame)


def drama_mask(m: Model, frame: Matrix, mat: str, smile: bool) -> None:
    """Comedy or tragedy, two units tall and facing +X."""
    outline = [(-1.0, .62), (-.92, -.10), (-.62, -.82), (0, -1.22), (.62, -.82), (.92, -.10), (1.0, .62), (.55, .86),
               (0, .92), (-.55, .86)]
    rings = [[(x, y * s, z * s) for y, z in outline] for x, s in ((0, .97), (.16, 1), (.32, .86), (.40, .50))]
    m.loft(mat, rings, frame)
    for side in (-1, 1):
        eye = [(side * (.45 + .30 * cos(a)), .26 + (.20 if sin(a) > 0 else .07) * sin(a)
                + (-.12 if smile else .16) * side * (side * .45 + side * .30 * cos(a) - side * .45))
               for a in (tau * i / 14 for i in range(14))]
        m.prism("mask-hole", eye if side > 0 else list(reversed(eye)), .18, .46, frame @ UPRIGHT)
    mouth = [(.56 * cos(pi * i / 10), (-.30 if smile else -.72) + (-.50 if smile else .46) * sin(pi * i / 10))
             for i in range(11)]
    mouth += [(-.56 * cos(pi * i / 10), (-.30 if smile else -.72) + (-.14 if smile else .10) * sin(pi * i / 10))
              for i in range(1, 10)]
    m.prism("mask-hole", mouth, .18, .46, frame @ UPRIGHT)


def theatre(m: Model) -> None:
    """Open-air playhouse with a lit stage, drawn curtains and rows of red seats."""
    terrace(m, "paving")
    house = [(-7.0, -7.0), (2.55, -7.0), (2.55, -4.55), (-4.55, 2.55), (-7.0, 2.55)]
    m.prism("theatre-shade", inset(house, -.16), 0, .75)
    m.prism("theatre-stone", house, .7, 7.2)
    m.prism("theatre-gold", inset(house, -.12), 6.15, 6.38)
    m.prism("theatre-stone", inset(house, -.26), 6.95, 7.35)
    m.prism("theatre-gold", inset(house, -.32), 7.33, 7.52)
    # The hipped roof rises to a small triangular deck, where each short side slope ends in a point.
    low = [Vector((x, y, 7.5)) for x, y in inset(house, -.05)]
    deck = [Vector((x, y, 9.0)) for x, y in ((-4.7, -4.7), (-.55, -4.7), (-4.7, -.55))]
    m.solid("theatre-roof", [*low, *deck], ((5, 6, 7), (0, 1, 6, 5), (1, 2, 6), (2, 3, 7, 6), (3, 4, 7), (4, 0, 5, 7)))
    lift = Vector((0, 0, .05))
    for i, (left, right) in enumerate(((0, 1), (1, 1), (1, 2), (2, 2), (2, 0))):
        a, b, c, d = low[i] + lift, low[(i + 1) % 5] + lift, deck[left] + lift, deck[right] + lift
        ribs = max(2, round((b - a).length / .95)) if left != right else 1
        for k in range(ribs + 1):
            m.beam("theatre-rib", a.lerp(b, k / ribs), c.lerp(d, k / ribs), .13)
    tube(m, "theatre-gold", [corner + lift for corner in deck], .18, closed=True)
    # Arched windows and pilasters on the side walls.
    for facing, mirror in ((0, 1), (pi / 2, -1)):
        wall = turn(facing) @ at(2.55, -mirror * 5.78)
        m.prism("theatre-gold", arch(.72, 3.75), 0, .07, wall @ at(0, 0, 1.2) @ UPRIGHT)
        m.prism("glow-warm", arch(.52, 3.75), .06, .12, wall @ at(0, 0, 1.35) @ UPRIGHT)
        m.box("theatre-gold", (.10, -.05, 1.35), (.18, .05, 5.55), wall)
        for z in (2.4, 3.6, 4.8):
            m.box("theatre-gold", (.10, -.52, z - .05), (.18, .52, z + .05), wall)
        for y in (-1.08, 1.08):
            m.box("marble", (0, y - .17, .7), (.16, y + .17, 6.15), wall)
    front = VIEW @ at(-1.414, 0)
    # The stage opening is a lit box set against the front wall.
    half, sill, head = 3.85, 1.15, 5.55
    m.box("sky-night", (0, -half, sill), (.10, half, head), front)
    m.box("sky-rose", (.09, -half, sill + .4), (.13, half, head - 1.35), front)
    m.box("sky-dusk", (.12, -half, sill + .4), (.16, half, head - 2.35), front)
    sun = front @ at(.15, -.25, sill + 1.55) @ Matrix.Rotation(pi / 2, 4, "Y")
    m.frustum("set-sun", (0, 0), 0, .06, .98, .98, 32, sun)
    m.box("set-sea", (.15, -half, sill), (.27, half, sill + 1.05), front)
    for i in range(5):
        m.box("cloth-white", (.26, -2.2 + i * .95, sill + .72 - .2 * (i % 2)), (.29, -1.75 + i * .95, sill + .79 - .2 * (i % 2)), front)
    # A painted island with one palm.
    isle = [(.9 + 1.0 * cos(pi * i / 10), .55 + .48 * sin(pi * i / 10)) for i in range(11)]
    m.prism("cloth-green", isle, .28, .36, front @ at(0, 0, sill) @ UPRIGHT)
    tube(m, "teak", [(.40, 1.0, sill + .9), (.40, 1.15, sill + 1.7), (.40, 1.42, sill + 2.35)], .15, front)
    for a in (.1, .75, 1.6, 2.5, 3.1):
        tip = (.42, 1.42 + .95 * cos(a), sill + 2.35 + .52 * sin(a) - .12)
        m.beam("cloth-green", (.42, 1.42, sill + 2.35), tip, .19, front)
    apron = [(-.2, -half - .55), (.95, -half - .55), (1.95, -2.4), (2.2, 0), (1.95, 2.4), (.95, half + .55), (-.2, half + .55)]
    m.prism("theatre-shade", apron, 0, .92, front)
    m.prism("theatre-gold", inset(apron, -.07), .90, 1.02, front)
    m.prism("stage-boards", inset(apron, .05), 1.0, sill, front)
    for i in range(9):
        y = -3.5 + i * .875
        x = 2.08 - .06 * y * y
        orb(m, "bulb", (x, y, sill + .10), (.13, .15, .14), front)
    for side in (-1, 1):
        curtain(m, front @ at(.12, 0, sill), half, side, head - sill)
        # Paired columns carry the arch.
        for y in (half + .42, half + 1.06):
            base = front @ at(.38, side * y)
            m.frustum("theatre-shade", (0, 0), .75, 1.35, .34, .34, 20, base)
            m.frustum("marble", (0, 0), 1.3, 5.35, .27, .23, 20, base)
            m.frustum("theatre-gold", (0, 0), 5.3, 5.72, .24, .36, 20, base)
    m.box("theatre-stone", (-.1, -half - 1.45, 5.68), (.72, half + 1.45, 6.95), front)
    m.box("theatre-gold", (-.1, -half - 1.55, 5.60), (.80, half + 1.55, 5.82), front)
    m.box("theatre-gold", (-.1, -half - 1.55, 6.85), (.84, half + 1.55, 7.08), front)
    for i in range(9):
        # The pelmet hangs in scallops below the beam.
        y = -half + (i + .5) * 2 * half / 9
        swag = [(y + .43 * cos(a), head + .1 + .62 * sin(a)) for a in (pi + pi * k / 8 for k in range(9))]
        m.prism("curtain" if i % 2 else "curtain-dark", swag, .52, .68, front @ UPRIGHT)
        tube(m, "theatre-gold", [(.69, p, q) for p, q in swag[1:-1]], .09, front)
    sign_text("THEATRE", "casino-wall", 1.30, front @ Vector((.74, 0, 6.34)), facing=pi / 4, bold=.045, depth=.05)
    # The masks crown a gilded crest.
    crest = [(3.6 * cos(pi * i / 16), 1.25 * sin(pi * i / 16)) for i in range(17)]
    m.prism("theatre-stone", crest, .10, .62, front @ at(0, 0, 7.05) @ UPRIGHT)
    tube(m, "theatre-gold", [(.64, y, 7.05 + z) for y, z in crest], .20, front)
    for side, mat in ((-1, "mask-gold"), (1, "mask-silver")):
        drama_mask(m, front @ at(.62, side * 1.22, 8.55) @ Matrix.Rotation(-side * .20, 4, "X") @ Matrix.Scale(1.30, 4), mat, side < 0)
    for side in (-1, 1):
        for z, mat in ((7.0, "curtain"),):
            pole = front @ Vector((.3, side * (half + 1.0), 0))
            m.beam("theatre-gold", (pole.x, pole.y, z), (pole.x, pole.y, z + 2.3), .12)
            tail = front @ Vector((.3, side * (half + 1.0) + 1.35, z + 1.75))
            m.solid(mat, [(pole.x, pole.y, z + 2.25), (tail.x, tail.y, tail.z), (pole.x, pole.y, z + 1.25)], ((0, 1, 2),))
    # Three curved rows face the stage across a centre aisle.
    center = front @ at(-.3, 0)
    span = .84
    m.prism("velvet", ring_points(2.6, 9.9, -.075, .075), 0, .10, center)
    rng = Random(21)
    shirts = ("cloth-white", "cloth-blue", "cloth-yellow", "cloth-green", "cloth-pink", "cloth-white")
    for row, r in enumerate((4.3, 5.85, 7.4)):
        rise = .10 + row * .16
        for side in (-1, 1):
            a, b = sorted((side * .13, side * span))
            arc_wall(m, "sandstone", r - .72, r + .78, a - .02, b + .02, 0, rise, center)
            seats = round((b - a) * r / .82)
            for i in range(seats):
                bearing = a + (b - a) * (i + .5) / seats
                chair = center @ turn(bearing) @ at(r, 0, rise)
                m.box("seat-red", (-.36, -.34, .16), (.18, .34, .44), chair)
                m.box("seat-red", (.16, -.36, .16), (.34, .36, 1.08), chair)
                if rng.random() < .66:
                    spot = chair @ Vector((0, 0, .38))
                    person(m, spot.x, spot.y, spot.z, rng.choice(shirts), "navy", facing=pi / 4 + bearing + pi, seated=True,
                           skin=rng.choice(("skin", "skin", "skin-dark")), hair=rng.choice(("hair", "hair", "blond")))
    for side in (-1, 1):
        a, b = sorted((side * .16, side * (span + .02)))
        arc_wall(m, "theatre-stone", 8.35, 8.72, a, b, 0, .95, center)
        arc_wall(m, "theatre-gold", 8.30, 8.77, a, b, .93, 1.05, center)
        for bearing in (side * .16, side * (span + .02)):
            post = center @ turn(bearing) @ Vector((8.53, 0, 0))
            m.box("marble", (post.x - .30, post.y - .30, 0), (post.x + .30, post.y + .30, 1.35))
            orb(m, "bulb", (post.x, post.y, 1.62), (.30, .30, .30))
        spot = VIEW @ Vector((-.1, side * 9.05, 0))
        for u, v, height in ((0, 0, 4.7), (1.95, -side * .55, 2.9), (-1.7, side * .15 - side * .7, 3.4)):
            foot = VIEW @ Vector((-.1 + u, side * 9.05 + v, 0))
            cypress(m, foot.x, foot.y, height, rng)
    # Performers in front of the painted sunset.
    for y, x, shirt, legs, arms, hair, dress in ((-1.35, 1.15, "cloth-white", "cloth-white", "out", "blond", True),
                                               (.25, 1.35, "night", "cloth-red", "left", "hair", False)):
        spot = front @ Vector((x, y, sill))
        person(m, spot.x, spot.y, spot.z, shirt, legs, facing=pi / 4, arms=arms, hair=hair, dress=dress, scale=1.12)


def playing_card(m: Model, frame: Matrix, suit: str) -> None:
    """Card 3.3 units wide and 4.9 tall that faces +X from its bottom edge."""
    w, h, r = 1.65, 4.9, .38
    outline = [(sy * (w - r) + r * cos(a), (h - r if up else r) + r * sin(a))
               for sy, up, base in ((1, False, -pi / 2), (1, True, 0), (-1, True, pi / 2), (-1, False, pi))
               for a in (base + pi / 2 * k / 5 for k in range(6))]
    m.prism("casino-gold", inset(outline, -.10), -.10, .02, frame @ UPRIGHT)
    m.prism("card", outline, -.06, .10, frame @ UPRIGHT)
    mat = "card-black" if suit in ("spade", "club") else "wheel-red"
    pip(m, frame @ at(.10, 0, 2.75), mat, suit, 1.18)
    pip(m, frame @ at(.10, -1.18, 4.28), mat, suit, .36)
    pip(m, frame @ at(.10, 1.18, .62), mat, suit, .36)


def pip(m: Model, frame: Matrix, mat: str, suit: str, size: float) -> None:
    face = frame @ UPRIGHT @ Matrix.Scale(size, 4)
    if suit == "diamond":
        m.prism(mat, [(.74, 0), (0, 1.05), (-.74, 0), (0, -1.05)], 0, .06, face)
        return
    sign = 1 if suit == "heart" else -1
    if suit == "club":
        for y, z in ((0, .42), (-.46, -.22), (.46, -.22)):
            m.prism(mat, [(y + .45 * cos(tau * i / 20), z + .45 * sin(tau * i / 20)) for i in range(20)], 0, .06, face)
    else:
        lobes = [(16 * sin(t) ** 3 / 17, (13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t)) / 17)
                 for t in (tau * i / 36 for i in range(36))]
        m.prism(mat, [(y, z * sign + (.02 if sign > 0 else .12)) for y, z in (lobes if sign < 0 else reversed(lobes))], 0, .06, face)
    if suit != "heart":
        m.prism(mat, [(.34, -1.05), (.07, -.1), (-.07, -.1), (-.34, -1.05)], 0, .06, face)


def die(m: Model, frame: Matrix, size: float, faces: tuple[int, int, int]) -> None:
    """Red cube with pips on its top, +X and +Y faces."""
    h = size / 2
    m.box("dice", (-h, -h, 0), (h, h, size), frame, part="dice")
    spots = {1: ((0, 0),), 2: ((-1, -1), (1, 1)), 3: ((-1, -1), (0, 0), (1, 1)), 4: ((-1, -1), (-1, 1), (1, -1), (1, 1)),
             5: ((-1, -1), (-1, 1), (0, 0), (1, -1), (1, 1)), 6: ((-1, -1), (-1, 0), (-1, 1), (1, -1), (1, 0), (1, 1))}
    turns = (at(0, 0, size), at(h, 0, h) @ Matrix.Rotation(pi / 2, 4, "Y"), at(0, h, h) @ Matrix.Rotation(-pi / 2, 4, "X"))
    for count, side in zip(faces, turns, strict=True):
        for a, b in spots[count]:
            orb(m, "card", (a * h * .54, b * h * .54, 0), (h * .21, h * .21, .05), frame @ side)


def casino(m: Model, phase: int | None = None) -> None:
    """Red and gold gaming hall under a roulette wheel, with cards fanned behind it."""
    spin = 0 if phase is None else phase
    terrace(m, "paving")
    m.prism("velvet", [(3.0, -1.35), (9.55, -1.35), (10.75, -.15), (10.75, .15), (9.55, 1.35), (3.0, 1.35)], 0, .09, VIEW)
    for side in (-1, 1):
        for i in range(4):
            post = VIEW @ Vector((6.35 + i * 1.02, side * 1.62, 0))
            m.frustum("casino-gold", (post.x, post.y), 0, 1.0, .12, .09, 12)
            orb(m, "casino-gold", (post.x, post.y, 1.06), (.17, .17, .17))
            if i:
                a = VIEW @ Vector((5.33 + i * 1.02, side * 1.62, .86))
                b = VIEW @ Vector((6.35 + i * 1.02, side * 1.62, .86))
                low = (a + b) / 2 - Vector((0, 0, .24))
                tube(m, "curtain", [a, low, b], .13)
    for z0, z1, r0, r1, mat in ((0, .32, 5.95, 5.95, "sandstone"), (.32, .62, 5.6, 5.6, "marble"),
                                (.6, 4.7, 4.75, 4.75, "casino-wall"), (4.5, 4.86, 5.3, 5.45, "casino-gold"),
                                (4.86, 5.5, 5.3, 5.3, "casino-wall"), (5.5, 5.78, 5.4, 5.55, "casino-gold")):
        m.frustum(mat, (0, 0), z0, z1, r0, r1, 48)
    for i in range(18):
        frame = VIEW @ turn((i + .5) * tau / 18)
        m.frustum("marble", (0, 0), .62, .95, .36, .36, 16, frame @ at(5.05, 0))
        m.frustum("cloth-white", (0, 0), .9, 4.2, .27, .23, 16, frame @ at(5.05, 0))
        m.frustum("casino-gold", (0, 0), 4.12, 4.55, .23, .38, 16, frame @ at(5.05, 0))
        window = VIEW @ turn(i * tau / 18) @ at(4.68, 0, .95)
        m.prism("casino-gold", arch(.46, 2.05), 0, .10, window @ UPRIGHT)
        m.prism("glow-warm", arch(.32, 1.95), .08, .14, window @ UPRIGHT)
        m.box("casino-gold", (.12, -.045, 0), (.17, .045, 2.25), window)
        orb(m, "bulb" if (i + spin) % 2 else "casino-gold", (5.36, 0, 5.18), (.13, .19, .19), VIEW @ turn(i * tau / 18))
        orb(m, "bulb" if (i + spin + 1) % 2 else "casino-gold", (5.36, 0, 5.18), (.13, .19, .19), frame)
    # The wheel turns one pocket pair over the ten frames of its show.
    top = VIEW @ at(0, 0, 5.78)
    m.frustum("wheel-wood", (0, 0), 0, .42, 5.35, 5.15, 64, top)
    tile_ring(m, ("casino-gold",), 72, 4.72, 5.12, .40, top)
    wheel = top @ turn(spin * tau / 12 / 10)
    pockets = 24
    for i in range(pockets):
        a = tau * i / pockets
        mat = "wheel-green" if i % 12 == 0 else ("wheel-red" if i % 2 else "wheel-black")
        m.prism(mat, ring_points(2.35, 4.62, a, a + tau / pockets, 3), .36, .46, wheel)
        m.beam("casino-gold", (2.35, 0, .48), (4.66, 0, .48), .085, wheel @ turn(a))
        orb(m, "card", (4.12, 0, .47), (.24, .15, .04), wheel @ turn(a + pi / pockets))
    m.frustum("wheel-wood", (0, 0), .40, .72, 2.38, 1.75, 48, top)
    tile_ring(m, ("casino-gold",), 48, 2.22, 2.42, .47, top)
    m.frustum("casino-gold", (0, 0), .70, 1.62, .95, .30, 32, top)
    orb(m, "casino-gold", (0, 0, 1.85), (.42, .42, .42), top)
    for i in range(4):
        arm = wheel @ turn(i * pi / 2 + .3)
        m.beam("casino-gold", (0, 0, 1.42), (1.62, 0, 1.28), .22, arm)
        orb(m, "casino-gold", (1.68, 0, 1.28), (.27, .27, .27), arm)
    ball = top @ turn(.45 - spin * tau / 10)
    orb(m, "card", (4.38, 0, .72), (.33, .33, .33), ball)
    # The marquee hangs on the front of the drum.
    board = VIEW @ at(5.62, 0, 5.02)
    outline = [(-2.34, -.92), (2.34, -.92), (2.34, .92), (-2.34, .92)]
    m.prism("casino-gold", inset(outline, -.12), -.35, .02, board @ UPRIGHT)
    m.prism("night", outline, 0, .07, board @ UPRIGHT)
    for i in range(10):
        y = -2.12 + i * 4.24 / 9
        for side in (-1, 1):
            # The lower row moves a bulb ahead after six frames, so all ten frames differ.
            lit = phase is None or (i * side + spin + (spin // 6 if side < 0 else 0)) % 3 == 0
            orb(m, "bulb" if lit else "bulb-off", (.05, y, side * .99), (.11, .13, .13), board)
    word = "neon-yellow" if spin % 10 < 7 or spin % 2 else "neon-pink"
    sign_text("CASINO", word, 1.36, board @ Vector((.12, 0, 0)), facing=pi / 4, bold=.055, depth=.05)
    m.box("night", (4.75, -1.15, .62), (5.0, 1.15, 3.2), VIEW)
    for y in (-.56, .56):
        m.box("glow-warm", (4.99, y - .45, .75), (5.05, y + .45, 3.0), VIEW)
        m.box("casino-gold", (5.04, y - .06 - (.28 if y > 0 else -.28), 1.5), (5.12, y + .06 - (.28 if y > 0 else -.28), 2.2), VIEW)
    m.box("casino-gold", (4.75, -1.4, 3.15), (5.5, 1.4, 3.45), VIEW)
    # The cards stand on the rear edge of the roof.
    for lean, y, x, suit in ((-.34, -2.55, -5.05, "diamond"), (.34, 2.55, -5.05, "club"), (0, 0, -4.85, "heart")):
        playing_card(m, VIEW @ at(x, y, 5.15) @ Matrix.Rotation(-lean, 4, "X"), suit)
    for side, faces, spin_angle in ((-1, (5, 3, 6), .16), (1, (6, 4, 5), -.22)):
        spot = VIEW @ at(3.72, side * 5.75)
        die(m, at(spot.translation.x, spot.translation.y) @ turn(spin_angle), 1.95, faces)
        spot = VIEW @ Vector((-.35, side * 9.2, 0))
        potted_palm(m, spot.x, spot.y, 4.9, side * -.10, 47 + side, "coral", "marble")


ALIENS = (
    ("00100100", "00011000", "01111110", "11011011", "11111111", "10111101", "10100101", "00100100"),
    ("00011000", "00111100", "01111110", "11011011", "11111111", "01011010", "10000001", "01000010"),
    ("01000010", "00111100", "01111110", "11011011", "11111111", "11111111", "10101010", "01010101"),
)


def pixels(m: Model, mat: str, rows, left: float, top: float, cell: float, frame: Matrix) -> None:
    for j, row in enumerate(rows):
        for i, bit in enumerate(row):
            if bit == "1":
                x, y = left + i * cell, top - (j + 1) * cell
                m.box(mat, (0, x, y), (.05, x + cell * 1.01, y + cell * 1.01), frame)


def arcade(m: Model, phase: int | None = None) -> None:
    """Building shaped like an arcade cabinet, with its doors under the control deck."""
    step = 0 if phase is None else phase
    terrace(m, "arcade-floor")
    for i in range(14):
        for j in range(14):
            if (i * 5 + j * 3) % 7 == 0:
                x, y = -7.1 + i * 1.03, -7.1 + j * 1.03
                m.box(("neon-pink", "neon-cyan", "neon-yellow")[(i + j) % 3], (x, y, 0), (x + .42, y + .42, .035))
    half = 4.35
    # The outline (depth, height) runs from the rear foot over the deck, screen and marquee.
    profile = [(-6.2, 0), (2.0, 0), (2.25, 2.85), (4.55, 3.05), (4.45, 3.75), (1.95, 4.55), (.35, 8.05), (2.15, 8.45),
               (1.95, 10.1), (-4.6, 10.1), (-6.2, 8.2)]
    # Rows of the matrix place the outline in the YZ plane and its thickness along X.
    side = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    m.prism("bezel", profile, -half + .3, half - .3, side)
    for x0, x1 in ((-half, -half + .55), (half - .55, half)):
        m.prism("cabinet", profile, x0, x1, side)
        tube(m, "cabinet-edge", [((x0 + x1) / 2 + (.1 if x1 > 0 else -.1), y, z) for y, z in profile[1:]], .42)
    for i, mat in enumerate(("neon-red", "signal-yellow", "cloth-white", "neon-cyan")):
        m.box(mat, (-half + .6, -3.9 + i * .62, 10.1), (half - .6, -3.38 + i * .62, 10.16))
    # Side art: parallel stripes sweep from the foot to the dark band, under a burst with an alien.
    def sweep(d: float) -> list[tuple[float, float]]:
        """Foot, knee and end (depth, height) of a line that runs `d` below the top edge of the first stripe."""
        return [(1.3 - 1.119 * d, .35), (-.45 - .729 * d, 3.85 - .779 * d), (-5.2, 5.83 - 1.084 * d)]

    art = at(half + .01, 0) @ UPRIGHT
    for i, mat in enumerate(("neon-red", "signal-yellow", "cloth-white", "neon-cyan")):
        foot, knee, end = sweep(i * .62 + .55)
        m.prism(mat, [foot, *sweep(i * .62), end, knee], 0, .05, art)
    burst = [((1.95 if i % 2 else 1.42) * cos(tau * i / 24), (1.95 if i % 2 else 1.42) * sin(tau * i / 24)) for i in range(24)]
    m.prism("signal-yellow", burst, 0, .06, at(half + .01, -2.1, 7.45) @ UPRIGHT)
    pixels(m, "neon-red", ALIENS[0], -2.1 - 1.12, 7.45 + 1.12, .28, at(half + .07, 0))
    m.box("cabinet-dark", (half - .02, -5.9, .1), (half + .06, -5.2, 7.9))
    # Screen plane: local Y runs right along the glass and local Z runs up it.
    low, high = Vector((0, 1.95, 4.55)), Vector((0, .35, 8.05))
    up = (high - low).normalized()
    right = Vector((-1, 0, 0))
    out = right.cross(up)
    glass = Matrix((
        (out.x, right.x, up.x, low.x), (out.y, right.y, up.y, low.y), (out.z, right.z, up.z, low.z), (0, 0, 0, 1),
    )) @ at(.02, 0, 0)
    width, tall = 3.35, (high - low).length
    m.box("screen", (0, -width, .22), (.09, width, tall - .18), glass)
    tube(m, "neon-violet", [(.10, -width, .24), (.10, width, .24), (.10, width, tall - .2), (.10, -width, tall - .2)], .14, glass, closed=True)
    screen = glass @ at(.09, 0, 0)
    for i, mat in enumerate(("neon-green", "neon-pink", "neon-yellow")):
        pixels(m, mat, ALIENS[i], -2.88 + i * 2.06, tall - .45, .2, screen)
    for i, y in enumerate((-2.5, .1, 2.2)):
        m.box("neon-cyan", (0, y - .42, 1.12), (.05, y + .42, 1.32), screen)
        m.box("neon-red", (0, y + .35 - .05 * i, 1.55 + .1 * i), (.05, y + .47 - .05 * i, 1.85 + .1 * i), screen)
    pixels(m, "cloth-white", ("0001000", "0011100", "1111111", "1111111"), -.85, .92, .19, screen)
    # The marquee leans out over the screen.
    a, b = Vector((0, 2.15, 8.45)), Vector((0, 1.95, 10.1))
    up = (b - a).normalized()
    out = right.cross(up)
    sign = Matrix((
        (out.x, right.x, up.x, a.x), (out.y, right.y, up.y, a.y), (out.z, right.z, up.z, a.z), (0, 0, 0, 1),
    ))
    m.box("night", (0, -half + .55, .08), (.09, half - .55, 1.58), sign)
    for i in range(13):
        for z in (.18, 1.48):
            orb(m, "bulb", (.13, -3.6 + i * .6, z), (.09, .11, .11), sign)
    label = sign @ Vector((.12, 0, .82))
    sign_text("ARCADE", "neon-yellow", 1.46, label, facing=pi / 2, bold=.07, depth=.05)
    # Deck: a joystick and lit buttons on a sloping panel.
    deck_low, deck_high = Vector((0, 4.45, 3.75)), Vector((0, 1.95, 4.55))
    lift = right.cross((deck_high - deck_low).normalized())
    m.prism("cabinet-dark", [(4.42, 3.79), (2.02, 4.55), (2.02, 4.60), (4.42, 3.84)], -half + .5, half - .5, side)
    stick = Vector((1.75, 3.1, 4.23))
    m.beam("bezel", stick, stick + lift * .22, 1.25)
    m.beam("chrome", stick, stick + lift * 1.25, .24)
    orb(m, "signal-red", stick + lift * 1.55, (.68, .68, .68))
    for i in range(6):
        column, row = i % 3, i // 3
        spot = Vector((.35 - column * 1.35, 3.72 - row * 1.02, 4.04 + row * .325))
        colors = ("neon-yellow", "neon-green", "neon-pink", "neon-cyan", "neon-red", "neon-yellow")
        lit = phase is None or i != step
        m.beam("cloth-white", spot, spot + lift * .10, .92)
        orb(m, colors[i] if lit else "bezel", spot + lift * .10, (.40, .40, .27))
    for i in range(12):
        x = 3.75 - i * .68
        orb(m, "bulb" if (i - step) % 4 < 2 else "neon-red", (x, 4.53, 3.38), (.17, .12, .17))
    # Glass doors, two glowing coin slots and a chasing path of lights.
    m.box("night", (-1.55, 1.95, 0), (1.55, 2.24, 2.75))
    for x in (-.74, .74):
        m.box("neon-cyan", (x - .62, 2.2, .1), (x + .62, 2.32, 2.5))
        m.box("cloth-white", (x - .5 * (1 if x > 0 else -1) - .05, 2.3, .9), (x - .5 * (1 if x > 0 else -1) + .05, 2.40, 1.6))
    for x in (-2.75, 2.75):
        m.box("bezel", (x - .62, 2.1, .55), (x + .62, 2.34, 2.35))
        m.box("neon-red" if (step // 2) % 2 == (x > 0) or phase is None else "neon-yellow", (x - .42, 2.32, 1.15), (x + .42, 2.42, 2.12))
        m.box("bezel", (x - .06, 2.41, 1.35), (x + .06, 2.45, 1.95))
    for i in range(4):
        for x in (-1.15, 1.15):
            # One side of the walk moves a tile ahead halfway through, so all eight frames differ.
            lit = (i + step + (step // 4 if x < 0 else 0)) % 4 < 2
            m.box("neon-yellow" if lit else "neon-pink", (x - .26, 2.85 + i * 1.15, 0), (x + .26, 3.6 + i * 1.15, .08))
    m.box("velvet", (-.78, 2.4, 0), (.78, 7.3, .06))
    # Guests, a stack of tokens and palms.
    for x, y, shirt, legs, arms, hair, facing in ((-.15, 5.1, "cloth-yellow", "cloth-blue", "up", "hair", -pi / 2),
                                                (-3.2, 4.6, "cloth-green", "navy", "down", "blond", -pi / 2 - .3),
                                                (-3.9, 5.5, "cloth-pink", "cloth-white", "down", "hair", -pi / 2 + .2)):
        person(m, x, y, 0, shirt, legs, facing=facing, arms=arms, hair=hair)
    for x, y, count in ((6.15, 3.7, 5), (5.75, 5.7, 3), (4.0, 6.35, 2)):
        for i in range(count):
            m.frustum("casino-gold", (x + .07 * sin(i * 2.2), y + .07 * cos(i * 1.7)), i * .34, i * .34 + .30, .88, .88, 28)
            m.frustum("cabinet-edge", (x + .07 * sin(i * 2.2), y + .07 * cos(i * 1.7)), i * .34 + .29, i * .34 + .34, .60, .60, 28)
    gumball_machine(m, 6.05, -5.2)
    potted_palm(m, -6.15, 5.9, 5.0, -.10, 64, "pink", "disco-trim")


def helicopter_rides(m: Model) -> None:
    """Sightseeing helicopter side-on over a marked pad."""
    terrace(m, "concrete")
    pad = [(7.05 * cos(tau * (i + .5) / 8), 7.05 * sin(tau * (i + .5) / 8)) for i in range(8)]
    m.prism("asphalt", pad, 0, .10)
    tile_ring(m, ("signal-yellow",), 48, 5.55, 6.15, .09)
    for y in (-1.75, 1.75):
        m.box("cloth-white", (-2.9, y - .48, .10), (2.9, y + .48, .14), VIEW)
    m.box("cloth-white", (-.48, -1.4, .10), (.48, 1.4, .14), VIEW)
    for x, y in ((6.7, 6.7), (6.7, -6.7), (-6.7, 6.7), (-6.7, -6.7)):
        m.frustum("signal-red", (x, y), 0, .45, .42, .34, 16)
        orb(m, "bulb", (x, y, .58), (.32, .32, .30))
    # The nose points to the lower left so the whole cabin side is in the sun.
    craft = at(-.35, .35, .1) @ turn(-pi / 4 - .30) @ Matrix.Scale(1.22, 4)
    for side in (-1, 1):
        tube(m, "bronze", [(-2.5, side * 1.35, .30), (2.4, side * 1.35, .30), (2.95, side * 1.35, .62)], .26, craft)
        for x in (-1.3, 1.4):
            m.beam("chrome", (x, side * 1.35, .32), (x, side * .75, 1.3), .22, craft)
    orb(m, "signal-red", (.15, 0, 2.15), (2.75, 1.45, 1.35), craft)
    orb(m, "cloth-white", (.20, 0, 1.68), (2.60, 1.42, .82), craft)
    orb(m, "cockpit", (1.42, 0, 2.52), (1.62, 1.30, 1.0), craft)
    m.beam("signal-red", (1.0, 0, 3.50), (3.03, 0, 2.35), .16, craft)
    for side in (-1, 1):
        orb(m, "cockpit", (-.55, side * 1.22, 2.60), (.85, .24, .52), craft)
        m.beam("signal-yellow", (-2.3, side * .98, 2.05), (1.0, side * 1.47, 2.02), .19, craft)
    m.loft("signal-red", [[(x, w * cos(a), z + h * sin(a)) for a in (tau * i / 16 for i in range(16))]
                          for x, z, w, h in ((-1.7, 2.45, .85, .80), (-3.2, 2.72, .46, .46), (-6.4, 3.12, .24, .26))], craft)
    m.beam("cloth-white", (-3.6, 0, 2.77), (-4.6, 0, 2.90), .70, craft)
    m.prism("signal-red", [(-6.75, 4.95), (-6.05, 4.95), (-5.2, 3.05), (-6.35, 2.55)], -.12, .12,
            craft @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    m.box("signal-yellow", (-5.75, -1.05, 2.95), (-5.0, 1.05, 3.08), craft)
    tail = craft @ at(-6.4, -.32, 3.65)
    for i in range(4):
        m.beam("cloth-white", (0, 0, 0), (0, 0, .95), .19, tail @ Matrix.Rotation(i * pi / 2 + .4, 4, "Y"))
    m.box("cloth-white", (-1.25, -.50, 3.25), (.55, .50, 3.72), craft)
    m.beam("bronze", (-.3, 0, 3.5), (-.3, 0, 4.35), .30, craft)
    orb(m, "chrome", (-.3, 0, 4.40), (.42, .42, .20), craft)
    for i in range(4):
        blade = craft @ at(-.3, 0, 4.36) @ turn(i * pi / 2 + pi / 4 + .30)
        m.prism("rotor", [(.3, -.17), (5.2, -.21), (5.2, .21), (.3, .17)], 0, .10, blade)
        m.prism("signal-yellow", [(4.45, -.21), (5.22, -.21), (5.22, .21), (4.45, .21)], .02, .13, blade)
    # Windsock at the rear corner.
    m.beam("cloth-white", (-6.4, -2.6, 0), (-6.4, -2.6, 4.4), .20)
    sock = VIEW @ Vector((0, 1, 0))
    for i in range(5):
        a, b = (Vector((-6.4, -2.6, 4.2)) + sock * (i + k) * .52 - Vector((0, 0, .13 * (i + k))) for k in (0, 1))
        m.beam("signal-red" if i % 2 == 0 else "cloth-white", a, b, .66 - i * .075)


def beach_chair(m: Model, x: float, y: float, angle: float, dye: str) -> None:
    """Hooded wicker seat for two that faces +X."""
    frame = at(x, y) @ turn(angle) @ Matrix.Scale(1.28, 4)
    m.taper("teak", (-1.35, -1.42, .05), (1.30, 1.42, .42), (.97, .98), frame)
    for side in (-1, 1):
        y0 = side * 1.30
        panel = [(-1.32, .4), (1.05, .4), (1.05, 1.62), (.25, 1.75), (.62, 3.05), (.05, 3.72), (-.92, 3.72), (-1.42, 3.0)]
        m.prism("wicker", panel, -.10, .10, frame @ at(0, y0) @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
        tube(m, "cloth-white", [(px, y0, pz) for px, pz in panel[2:]], .15, frame)
        for z in (.72, 1.05, 1.38):
            m.beam("wicker-dark", (-1.25, y0 + side * .11, z), (1.0, y0 + side * .11, z), .08, frame)
    m.box("wicker", (-1.40, -1.28, .4), (-1.15, 1.28, 3.0), frame)
    stripes = 7
    for i in range(stripes):
        left, right = (-1.2 + 2.4 * (i + k) / stripes for k in (0, 1))
        mat = dye if i % 2 == 0 else "cloth-white"
        m.box(mat, (-1.12, left, .82), (.95, right, 1.12), frame)
        m.solid(mat, [(px, py, pz) for px, pz in ((-.98, 1.1), (-1.14, 3.0)) for py in (left, right)], ((0, 1, 3, 2),), frame)
        hood = ((.72, 2.92), (.62, 3.12), (.08, 3.82), (-.94, 3.82), (-1.50, 3.02))
        m.solid(mat, [(px, py, pz) for px, pz in hood for py in (left * 1.17, right * 1.17)],
                [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(4)], frame)
        m.solid(mat, [(.72, left * 1.17, 2.95), (.72, right * 1.17, 2.95), (.78, (left + right) * .585, 2.52)], ((0, 1, 2),), frame)


def beach_chairs(m: Model) -> None:
    """Hooded chairs in the sand with a parasol, towels and a ball."""
    m.taper("beach-sand", (-7.75, -7.75, -.42), (7.75, 7.75, .05), (.985, .985))
    for x, y, angle, dye in ((-4.1, 3.9, .62, "cloth-blue"), (-3.9, -3.9, pi / 4, "cloth-red"),
                                    (3.9, -4.1, .95, "signal-yellow")):
        orb(m, "beach-sand", (x, y, 0), (2.7, 2.7, .30))
        beach_chair(m, x, y, angle, dye)
    # The parasol shades two towels in front.
    pole = Vector((3.0, 3.0, 0))
    m.beam("cloth-white", pole, pole + Vector((0, 0, 4.7)), .20)
    for i in range(10):
        a, b = tau * i / 10, tau * (i + 1) / 10
        rim = [pole + Vector((2.75 * cos(t), 2.75 * sin(t), 3.55 - .10 * (k == 1))) for k, t in enumerate((a, (a + b) / 2, b))]
        middle = [pole + Vector((1.6 * cos(t), 1.6 * sin(t), 4.45)) for t in (a, b)]
        m.solid("neon-red" if i % 2 else "cloth-white", [pole + Vector((0, 0, 4.85)), *middle, *rim],
                ((0, 1, 2), (1, 3, 4), (1, 4, 2), (2, 4, 5)))
    orb(m, "signal-yellow", pole + Vector((0, 0, 4.95)), (.22, .22, .26))
    for x, y, angle, mat in ((5.35, .75, .10, "neon-cyan"), (.75, 5.35, 1.45, "cloth-pink")):
        frame = at(x, y) @ turn(angle)
        for i in range(5):
            m.box(mat if i % 2 == 0 else "cloth-white", (-1.75 + i * .70, -.72, .05), (-1.05 + i * .70, .72, .13), frame)
    bather = at(5.35, .75, .13) @ turn(.10)
    m.box("cloth-red", (-.35, -.27, 0), (.35, .27, .27), bather)
    m.box("skin", (-.95, -.25, 0), (-.35, .25, .27), bather)
    orb(m, "skin", (-1.22, 0, .2), (.25, .22, .22), bather)
    orb(m, "blond", (-1.33, 0, .22), (.22, .25, .23), bather)
    for side in (-1, 1):
        m.beam("skin", (.3, side * .14, .13), (1.5, side * .22, .12), .20, bather)
    for i in range(6):
        wedge = [(0, 0, 1)] + [(cos(t) * sin(e), sin(t) * sin(e), cos(e)) for e in (.8, pi / 2, 2.3)
                               for t in (tau * i / 6, tau * (i + .5) / 6, tau * (i + 1) / 6)] + [(0, 0, -1)]
        faces: list[tuple[int, ...]] = [(0, 1, 2), (0, 2, 3)]
        for row in range(2):
            faces += [(1 + 3 * row + k, 4 + 3 * row + k, 5 + 3 * row + k, 2 + 3 * row + k) for k in (0, 1)]
        faces += [(7, 10, 8), (8, 10, 9)]
        m.solid(("cloth-red", "cloth-white", "cloth-blue", "cloth-white", "signal-yellow", "cloth-white")[i], wedge, faces,
                at(5.4, 5.6, .72) @ Matrix.Rotation(.5, 4, "X") @ Matrix.Scale(.75, 4), True)
    rng = Random(814)
    for i in range(34):
        x, y = rng.uniform(-7.2, 7.2), rng.uniform(-7.2, 7.2)
        r = rng.uniform(.05, .13)
        orb(m, ("ivory", "coralstone", "wicker")[i % 3], (x, y, .05), (r * 1.3, r * .8, r * .4))


def lifeguard_tower(m: Model) -> None:
    """Red and white lookout on stilts with a ramp, a lifebuoy and flags."""
    m.taper("beach-sand", (-7.75, -7.75, -.42), (7.75, 7.75, .05), (.985, .985))
    floor = 5.0
    for x in (-3.0, 3.0):
        for y in (-3.0, 3.0):
            orb(m, "beach-sand", (x * 1.13, y * 1.13, 0), (.9, .9, .22))
            m.beam("cloth-white", (x * 1.13, y * 1.13, 0), (x, y, floor), .50)
    for side in range(4):
        frame = turn(side * pi / 2)
        m.beam("cloth-white", (3.36, -3.3, .6), (3.02, 3.0, floor - .4), .30, frame)
        m.beam("cloth-white", (3.36, 3.3, .6), (3.02, -3.0, floor - .4), .30, frame)
    for i in range(12):
        m.box("teak", (-4.2 + i * .70, -4.2, floor), (-3.56 + i * .70, 4.2, floor + .25))
    m.box("signal-red", (-4.25, 4.15, floor - .12), (4.25, 4.35, floor + .32))
    m.box("signal-red", (4.15, -4.25, floor - .12), (4.35, 4.25, floor + .32))
    for side in range(4):
        frame = turn(side * pi / 2)
        for i in range(7):
            m.box("cloth-white", (3.98, -4.1 + i * 1.33 - .12, floor + .2), (4.2, -4.1 + i * 1.33 + .12, floor + 1.45), frame)
        m.box("cloth-white", (3.94, -4.2, floor + 1.35), (4.24, 4.2, floor + 1.62), frame)
    cabin = floor + .25
    boards = 7
    for i in range(boards):
        z = cabin + i * .50
        m.box("signal-red" if i in (0, 1) else "cloth-white", (-2.75, -2.75, z), (2.75, 2.75, z + .49))
    for side in range(2):
        frame = turn(side * pi / 2)
        m.box("signal-red", (2.70, -2.05, cabin + 1.25), (2.86, 2.05, cabin + 3.15), frame)
        m.box("cockpit", (2.82, -1.85, cabin + 1.45), (2.92, 1.85, cabin + 2.95), frame)
        m.box("cloth-white", (2.88, -.09, cabin + 1.4), (2.98, .09, cabin + 3.0), frame)
        m.solid("facet-ice", [(2.94, -1.5, cabin + 1.55), (2.94, -1.05, cabin + 1.55), (2.94, -.35, cabin + 2.85), (2.94, -.8, cabin + 2.85)],
                ((0, 1, 2, 3),), frame)
    roof = cabin + 3.45
    m.box("signal-red", (-3.75, -3.75, roof), (3.75, 3.75, roof + .30))
    m.taper("signal-red", (-3.75, -3.75, roof + .28), (3.75, 3.75, roof + 1.95), (.16, .16))
    for side in range(2):
        # White stripes follow the two roof slopes that the camera sees.
        frame = turn(side * pi / 2)
        for y in (-2.25, 0, 2.25):
            m.solid("cloth-white", [(3.77, y - .55, roof + .30), (3.77, y + .55, roof + .30), (.66, y * .16 + .09, roof + 1.99),
                                    (.66, y * .16 - .09, roof + 1.99)], ((0, 1, 2, 3),), frame)
    for side in range(2):
        buoy = turn(side * pi / 2) @ at(4.36, -.4 if side == 0 else 1.2, floor + .72)
        for i in range(16):
            a, b = tau * i / 16, tau * (i + 1) / 16
            m.beam("signal-red" if i // 2 % 2 else "cloth-white", (0, .80 * cos(a), .80 * sin(a)), (0, .80 * cos(b), .80 * sin(b)), .36, buoy)
    m.beam("cloth-white", (0, 0, roof + 1.8), (0, 0, roof + 4.3), .16)
    flag = VIEW @ Vector((0, 1, 0))
    for mat, z0, z1 in (("signal-red", 3.55, 4.25), ("signal-yellow", 2.85, 3.55)):
        base = Vector((0, 0, roof))
        tip = base + flag * 1.95
        m.solid(mat, [base + Vector((0, 0, z0)), tip + Vector((0, 0, z0 - .18)), tip + Vector((0, 0, z1 - .18)), base + Vector((0, 0, z1))],
                ((0, 1, 2, 3),))
    # The stairs climb the sunny side.
    for i in range(10):
        t = i / 9
        m.box("teak", (7.0 - 2.75 * t - .22, -3.95, .15 + (floor - .1) * t), (7.0 - 2.75 * t + .30, -2.25, .33 + (floor - .1) * t))
    for y in (-4.0, -2.2):
        m.beam("cloth-white", (7.25, y, .1), (4.3, y, floor + .15), .26)
        m.beam("signal-red", (7.25, y, 1.35), (4.3, y, floor + 1.5), .20)
        m.beam("cloth-white", (7.25, y, .1), (7.25, y, 1.4), .22)
    person(m, 3.35, 2.6, floor + .25, "signal-yellow", "signal-red", facing=pi / 4, arms="right", hair="hair", scale=1.35)
    board = at(5.6, 5.0, .15) @ turn(-pi / 4)
    orb(m, "signal-yellow", (0, 0, .15), (2.35, .62, .17), board)
    orb(m, "signal-red", (0, 0, .28), (2.0, .16, .08), board)
    for x, y in ((6.3, .4), (.6, 6.6)):
        m.frustum("signal-red", (x, y), 0, 1.0, .42, .08, 16)
        m.frustum("cloth-white", (x, y), .35, .62, .32, .22, 16)


VENUES: dict[int, Callable[..., None]] = {
    23: helicopter_rides,
    24: beach_chairs,
    34: lifeguard_tower,
    72: arcade,
    73: casino,
    74: disco,
    75: theatre,
}
