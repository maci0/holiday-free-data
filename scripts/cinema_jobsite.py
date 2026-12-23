"""Two builders and their beer, for the take `saufbier`.

The left man taps his mug on the cable drum, they clink, he empties half of it and both end up laughing.
Times in pose() are fractions of the ten seconds and match the sound cues in film_sound.py.
"""

from collections.abc import Callable, Sequence
from itertools import pairwise
from math import atan2, cos, exp, pi, radians, sin, sqrt, tan, tau
from pathlib import Path
from typing import Any

import bpy
import cinema_people as people
import numpy as np
from cinema_flora import Garden
from cinema_look import (
    aim,
    budget,
    camera,
    glass,
    grade,
    lens,
    metal,
    paint,
    plastic,
    shake,
    sky,
)
from cinema_shapes import Shape, place, surface
from cinema_shore import add_haze
from cinema_wardrobe import beard, dress, follow, hair, shoes
from mathutils import Matrix, Vector

SECONDS = 10
DRUM = Vector((.0, .10, .93))
PROPS = Path(__file__).resolve().parents[1] / "art/film-assets/people/props.blend"
RIM, BOWL = .134, .043


def prop(name: str) -> bpy.types.Collection:
    """A scanned prop as a collection that place() can repeat."""
    if name not in bpy.data.collections:
        with bpy.data.libraries.load(str(PROPS), link=False) as (_, target):
            target.collections = [name]
    return bpy.data.collections[name]


def reach(q: float, start: float, end: float) -> float:
    """Smooth 0..1 with the speed curve of a hand that starts and stops."""
    x = min(1., max(0., (q - start) / (end - start)))
    return x * x * x * (10 - 15 * x + 6 * x * x)


# The set ------------------------------------------------------------------------------------------------------------

def block_wall(x0: float, x1: float, y: float, courses: int) -> None:
    """Hollow concrete blocks, 39 by 19 cm, in running bond with an unfinished right end."""
    s = Shape(5)
    block = surface("concrete_floor_worn_001", (.40, .385, .345), size=1.1, vary=.15, dirt=.22, streaks=.16, bump=1.4)
    mortar = surface("concrete_floor_worn_001", (.33, .315, .285), size=.7, vary=.05, bump=2.)
    steel = metal("steel", rough=.5, tarnish=.9, name="Rebar")
    count = round((x1 - x0) / .40)
    for row in range(courses):
        z = .2 * row
        last = count - max(0, row - 1)
        s.box(mortar, (x0, y + .008, z - .012), (x0 + last * .40 + .195, y + .182, z + .192), bevel=.002)
        for k in range(last + 1):
            x = x0 + .40 * k + (.2 if row % 2 else 0)
            if x + .39 > x0 + last * .40 + .21:
                continue
            slip = s.rng.uniform(-.0025, .0025)
            s.box(block, (x + .005, y + slip, z), (x + .395, y + .19 + slip, z + .188), bevel=.004)
            if row == courses - 1:
                # The open cores show from standing height.
                for core in (.045, .225):
                    s.box(mortar, (x + core, y + .035, z + .1885), (x + core + .13, y + .155, z + .1893), bevel=.0004, tone=0.)
    for k in range(5, count, 6):
        x, bend = x0 + .4 * k + .1, s.rng.uniform(-.03, .03)
        s.tube(steel, [(x, y + .095, .9), (x + bend * .4, y + .095, .2 * courses + .2), (x + bend, y + .10, .2 * courses + .55)], .006, 7)
    # A mason's line runs along the next course.
    s.tube(plastic((.75, .13, .03), name="Mason's line"), [(x0, y - .004, .2 * courses + .19), (x0 + 3.2, y - .004, .2 * courses + .186)], .0011, 6)
    s.build("Block wall")


def lumber(at: Sequence[float], turn: float, length: float, layers: int, across: int, seed: int) -> None:
    s = Shape(seed)
    wood = surface("wood_table_worn", (.47, .33, .185), size=1.2, vary=.20, rough=.8, bump=1.2)
    for layer in range(layers):
        z = .10 + layer * .075
        for x in (-.38, 0, .38):
            s.box(wood, (x * length - .02, -.115 * across, z - .025), (x * length + .02, .115 * across, z), bevel=.002, grain=1)
        for k in range(across):
            y = (k - across / 2 + .5) * .225
            end, slip = s.rng.uniform(-.05, .05), s.rng.uniform(-.004, .004)
            s.box(wood, (-length / 2 + end, y - .108 + slip, z), (length / 2 + end, y + .108 + slip, z + .05), bevel=.003, grain=0)
    for x in (-.38, .38):
        s.box(wood, (x * length - .05, -.115 * across, 0), (x * length + .05, .115 * across, .075), bevel=.004, grain=1)
    obj = s.build("Lumber")
    obj.location, obj.rotation_euler.z = at, turn


def cable_drum(at: Vector, radius: float = .45) -> None:
    """A wooden cable drum on its side: every site's table. `at` is the middle of the top."""
    s = Shape(8)
    wood = surface("wood_table_worn", (.36, .245, .135), size=1.05, vary=.22, dirt=.35, rough=.82, bump=1.5)
    steel = metal("steel", rough=.45, tarnish=.7, name="Drum bolts")
    height = at.z
    for low in (0., height - .045):
        for k in range(6):
            y0, y1 = -radius + k * radius / 3 + .002, -radius + (k + 1) * radius / 3 - .002
            edge = np.linspace(y0, y1, 9)
            half = np.sqrt(np.maximum(radius ** 2 - edge ** 2, 1e-5))
            outline = np.concatenate((np.stack((half, edge), -1), np.stack((-half, edge), -1)[::-1]))
            tone, lift = s.rng.random(), s.rng.uniform(-.0015, .0015)
            for z, order in ((low + .045 + lift, 1), (low, -1)):
                ring = np.column_stack((outline, np.full(len(outline), z)))[::order]
                s.quad(wood, ring.tolist(), uv=ring[:, :2] + k * .37, tone=tone)
            side = np.concatenate((outline, outline[:1]))
            for (xa, ya), (xb, yb) in pairwise(side):
                s.quad(wood, ((xa, ya, low), (xb, yb, low), (xb, yb, low + .045 + lift), (xa, ya, low + .045 + lift)), tone=tone)
    for k in range(18):
        a = tau * k / 18
        with s.at(Matrix.Rotation(a, 4, "Z")):
            s.box(wood, (.18, -.031, .045), (.202, .031, height - .045), bevel=.003, grain=2)
    for k in range(4):
        a = tau * k / 4 + .5
        with s.at(Matrix.Translation((.30 * cos(a), .30 * sin(a), height))):
            s.lathe(steel, ((.0, -.001), (.021, -.001), (.021, .0022), (.0, .0022)), 20)
            s.lathe(steel, ((.0, .002), (.0095, .002), (.0095, .009), (.0, .0095)), 6)
    obj = s.build("Cable drum")
    obj.location = (at.x, at.y, 0)


def crane(at: Sequence[float], turn: float, height: float = 15., jib: float = 21.) -> None:
    """A small self-erecting crane with real member sizes."""
    s = Shape(3)
    yellow = paint((.74, .33, .018), rough=.42, chips=.25, dust=.5, name="Crane paint")
    steel = metal("steel", rough=.4, tarnish=.6, name="Crane cable")
    weight = surface("concrete_floor_worn_001", (.42, .41, .38), size=2.2, dirt=.4, streaks=.4)
    half = .55
    legs = [(sx * half, sy * half) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for x, y in legs:
        s.beam(yellow, (x, y, .8), (x, y, height), .09)
    step = 1.1
    for k in range(int((height - .8) / step)):
        z = .8 + k * step
        for (xa, ya), (xb, yb) in zip(legs, legs[1:] + legs[:1], strict=True):
            s.beam(yellow, (xa, ya, z), (xb, yb, z), .045)
            a, b = ((xa, ya), (xb, yb)) if k % 2 else ((xb, yb), (xa, ya))
            s.beam(yellow, (*a, z), (*b, z + step), .045)
    s.box(weight, (-1.6, -1.3, .1), (1.6, 1.3, .8), bevel=.03)
    for k in range(4):
        s.box(weight, (-2.7, -.9, 1.0 + k * .52), (-1.1, .9, 1.5 + k * .52), bevel=.02)
    # A triangular jib with one top chord.
    count = int((jib + 2) / 1.2)
    for k in range(count):
        a, b = -2 + 1.2 * k, -2 + 1.2 * (k + 1)
        for y in (-.42, .42):
            s.beam(yellow, (a, y, height), (b, y, height), .07)
            s.beam(yellow, (a, y, height), ((a + b) / 2, 0, height + .85), .04)
            s.beam(yellow, ((a + b) / 2, 0, height + .85), (b, y, height), .04)
        s.beam(yellow, (a, -.42, height), (a, .42, height), .045)
        if k:
            s.beam(yellow, ((a + b) / 2 - 1.2, 0, height + .85), ((a + b) / 2, 0, height + .85), .07)
    s.tube(steel, [(0, 0, height + 3.4), (jib * .72, 0, height + .9)], .018, 6)
    s.tube(steel, [(0, 0, height + 3.4), (-2.4, 0, .9)], .018, 6)
    s.beam(yellow, (0, 0, height), (0, 0, height + 3.4), .16)
    hook = jib * .55
    s.box(yellow, (hook - .4, -.45, height - .28), (hook + .4, .45, height - .08), bevel=.02)
    for y in (-.14, .14):
        s.tube(steel, [(hook, y, height - .2), (hook, y, height - 5.3)], .011, 5)
    s.box(yellow, (hook - .16, -.2, height - 5.8), (hook + .16, .2, height - 5.3), bevel=.03)
    s.tube(steel, [(hook, 0, height - 5.8), (hook, 0, height - 6.0), (hook + .11, 0, height - 6.12), (hook + .02, 0, height - 6.24),
                   (hook - .09, 0, height - 6.14)], .025, 8)
    obj = s.build("Crane")
    obj.location, obj.rotation_euler.z = at, turn


def shell_building(at: Sequence[float], turn: float) -> None:
    """The concrete frame of a two-storey guesthouse, still propped, with the first block infill."""
    s = Shape(12)
    cast = surface("concrete_floor_worn_001", (.46, .45, .42), size=2.4, vary=.06, dirt=.25, streaks=.35)
    block = surface("concrete_floor_worn_001", (.40, .385, .35), size=1.1, vary=.16, dirt=.2)
    wood = surface("wood_table_worn", (.45, .31, .17), size=1.6, vary=.2)
    steel = metal("steel", rough=.5, tarnish=.9, name="Props")
    wide, deep, storey = 12., 8., 3.
    for level in range(3):
        z = level * storey
        s.box(cast, (-.4, -.4, z - .22), (wide + .4, deep + .4, z), bevel=.012)
        if level == 2:
            break
        for i in range(4):
            for j in range(3):
                x, y = wide * i / 3, deep * j / 2
                s.box(cast, (x - .15, y - .15, z), (x + .15, y + .15, z + storey - .22), bevel=.01, tone=.5)
        for i in range(12):
            for j in (0, 1):
                x, y = .8 + i * .94, 1.2 + 4 * j
                s.tube(steel, [(x, y, z), (x, y, z + storey - .3)], .027, 8)
                s.box(wood, (x - .5, y - .05, z + storey - .32), (x + .5, y + .05, z + storey - .22), bevel=.004)
    for row in range(9):
        for k in range(9 if row < 6 else 6):
            x = .16 + k * .40 + (.2 if row % 2 else 0)
            if x < 3.5:
                s.box(block, (x, -.1, row * .2), (x + .39, .1, row * .2 + .19), bevel=.004)
    for i in range(4):
        for j in range(3):
            for a, b in ((-.1, -.1), (.1, -.1), (.1, .1), (-.1, .1)):
                x, y = wide * i / 3 + a, deep * j / 2 + b
                s.tube(steel, [(x, y, storey * 2 - .1), (x + s.rng.uniform(-.05, .05), y, storey * 2 + .95)], .008, 5)
    for x0 in np.arange(-.3, wide, 2.5):
        s.tube(steel, [(x0, -.3, storey), (x0, -.3, storey + 1.1)], .024, 6)
    for z in (.55, 1.05):
        s.box(wood, (-.4, -.33, storey + z), (wide + .4, -.30, storey + z + .12), bevel=.003)
    obj = s.build("Concrete frame")
    obj.location, obj.rotation_euler.z = at, turn


def yard() -> Garden:
    def height(x: Any, y: Any) -> Any:
        level = .018 * np.sin(x * 1.3 + .7) * np.cos(y * 1.1) + .008 * np.sin(x * 4.1 + y * 3.) - .02
        # Heaps of dug soil behind the wall. Loose soil rests at about 35 degrees.
        for a, b, wide, high in ((-.7, 12.6, 2.5, 1.65), (3.7, 18.5, 3.3, 2.0), (-9.5, 21., 4.2, 2.5), (-1.5, 27., 4.6, 2.4)):
            away = np.hypot(x - a, (y - b) * 1.15) / wide + .10 * np.sin(x * 1.9 + a) * np.cos(y * 1.6 + b)
            level = level + high * np.clip(1 - away, 0, 1) ** 1.15 * (1 + .06 * np.sin(x * 5.3) * np.cos(y * 4.7))
        return level

    garden = Garden(seed=48, wind=3.4, heading=.3)
    garden.ground((420, 420), height, "sandy_soil", center=(0, 3), cells=300, focus=3.2)
    block_wall(-6.2, 5.4, 3.7, 6)
    lumber((2.75, 1.55, 0), .06, 2.4, 7, 3, 4)
    lumber((-2.6, 2.15, 0), -.12, 1.9, 4, 3, 6)
    cable_drum(DRUM)
    crane((-5.5, 58, 0), .12)
    shell_building((9.5, 24, .25), .28)
    sacks = (((-3.1, 1.15, .02), .3), ((-3.05, 1.18, .19), 1.75), ((-3.12, 1.12, .36), .2))
    for at, turn in sacks:
        place(prop("cement_bag"), at, turn)
    place(prop("metal_toolbox"), (.94, 1.15, 0), .5)
    place(prop("barrel_03"), (-1.55, 2.75, 0), .4)
    place(prop("wooden_ladder_02"), (4.4, 2.9, 0), .2)
    for k, (x, turn) in enumerate(((-.75, 1.2), (1.35, 2.4))):
        place(prop("trowel_01"), (x, 3.79, 1.215), turn + k)
    rubble = garden.spread((0, 1.2), (11, 5.4), 210, clear=[(-.8, 0, .6), (.8, 0, .6), (0, .1, .6)], patchy=.5)
    garden.scatter("stones", rubble, size=(.05, .30))
    garden.palm((-6.1, 9.5, 0), 7.4, lean=1.1, turn=2.7)
    garden.palm((-3.6, 14.5, 0), 6.6, lean=.8, turn=.4)
    garden.palm((6.4, 13., 0), 8.6, lean=1.4, turn=.6)
    garden.palms([(-19, 34), (-12, 41), (-25, 48), (3, 52), (24, 45), (31, 60), (14, 66)], (7, 11))
    for x, y, r in ((-8.5, 7.5, .9), (-5.1, 6.4, .6), (4.9, 7.8, .7), (8.1, 9.4, 1.1), (1.9, 10.5, .8)):
        garden.bush((x, y, 0), r, flower=None, leaf="seagrape")
    garden.jungle((-190, 188), (190, 200), depth=50, height=6, beach=1, density=.6, palms=22, seed=6)
    for mat in list(bpy.data.materials):
        if mat.name.startswith(("distant land", "forest")):
            add_haze(mat, 1800.)
    garden.scatter("weed", garden.spread((0, 3.2), (12, 1.0), 26, patchy=.6), size=(.7, 1.3))
    return garden


# Hats and glasses ---------------------------------------------------------------------------------------------------

def hard_hat(who: people.Person, colour: tuple[float, float, float], tilt: float = .10) -> bpy.types.Object:
    """A six-point safety helmet with ribs, a gutter and a short peak, sized from the skull."""
    base = np.asarray(who.base, float)[:people.BODY]
    top = base[:, 2].max()
    skull = base[(base[:, 2] > top - .10) & (np.abs(base[:, 0]) < .12)]
    low, high = skull.min(0), skull.max(0)
    centre = (low + high) / 2
    wide, deep = (high[0] - low[0]) / 2 + .021, (high[1] - low[1]) / 2 + .024
    level, tall = top - .092, .123
    around = np.linspace(-pi, pi, 145) - pi / 2 + pi
    rise = np.linspace(0, 1, 34)
    a, t = np.meshgrid(around, rise)
    angle = t * pi / 2
    ring, up = np.cos(angle).clip(0) ** .72, np.sin(angle) ** .92
    x, y = wide * ring * np.cos(a), deep * ring * np.sin(a)
    z = tall * up
    ridge = np.exp(-(x / .016) ** 4) * .0055 + np.exp(-((np.abs(x) - .042) / .007) ** 4) * .0035
    fade = np.clip((t - .12) / .12, 0, 1) * np.clip((deep * .92 - np.abs(y)) / .03, 0, 1)
    z = z + ridge * fade
    # The rim turns out into a gutter and, over the brow, a peak.
    front = np.clip(-np.sin(a[:1]), 0, 1) ** 3.
    out = np.array([.002, .006, .0085, .0085])[::-1, None] + np.array([1., .92, .4, .05])[:, None] * .042 * front
    drop = np.array([-.0035, -.0005, .0002, .0008])[:, None] - np.array([1., .8, .3, .0])[:, None] * .013 * front
    rim = np.stack(((wide + out) * np.cos(a[:1]), (deep + out) * np.sin(a[:1]), drop), -1)
    grid = np.concatenate((rim, np.stack((x, y, z), -1)))
    s = Shape(2)
    s.sheet(plastic(colour, rough=.33, name=f"Helmet {colour}"), grid, thick=.0026)
    band = plastic((.05, .05, .055), rough=.6, name="Helmet band")
    inner = np.stack([np.stack((wide * .87 * np.cos(around), deep * .89 * np.sin(around), np.full_like(around, h)), -1) for h in (-.012, .022)])
    s.sheet(band, inner, thick=.0015)
    obj = s.build(f"{who.label} hard hat")
    obj.data.transform(Matrix.Translation((centre[0], centre[1], level)) @ Matrix.Rotation(-tilt, 4, "X"))
    follow(obj, who.rig, "head")
    return obj


def beer() -> bpy.types.Material:
    mat = bpy.data.materials.get("Lager")
    if mat is None:
        mat = bpy.data.materials.new("Lager")
        mat.use_nodes = True
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        # A little haze catches the sun; without it the drink only shows the dark things behind it.
        for key, value in {"Base Color": (.97, .66, .16, 1), "Transmission Weight": .84, "IOR": 1.34, "Roughness": .0}.items():
            shader.inputs[key].default_value = value
        # Four fifths of the sunlight pass through, as no caustics are traced.
        path, pass_ = tree.nodes.new("ShaderNodeLightPath"), tree.nodes.new("ShaderNodeMath")
        pass_.operation = "MULTIPLY_ADD"
        pass_.inputs[1].default_value, pass_.inputs[2].default_value = -.8, 1.
        tree.links.new(path.outputs["Is Shadow Ray"], pass_.inputs[0])
        tree.links.new(pass_.outputs[0], shader.inputs["Alpha"])
    return mat


def froth() -> bpy.types.Material:
    mat = bpy.data.materials.get("Froth")
    if mat is None:
        mat = bpy.data.materials.new("Froth")
        mat.use_nodes = True
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        for key, value in {"Base Color": (.90, .84, .70, 1), "Subsurface Weight": .8, "Subsurface Radius": (.004, .003, .002),
                           "Subsurface Scale": 1., "Roughness": .45}.items():
            shader.inputs[key].default_value = value
        bubbles = tree.nodes.new("ShaderNodeTexVoronoi")
        bubbles.inputs["Scale"].default_value = 520
        place_ = tree.nodes.new("ShaderNodeTexCoord")
        tree.links.new(place_.outputs["Object"], bubbles.inputs["Vector"])
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = .0006
        tree.links.new(bubbles.outputs["Distance"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


class Mug:
    """A dimpled half-litre mug. The handle points along local +X and the beer stays level however it is held."""

    COLUMNS = 72
    HANDLE = (.0965, .068)     # distance from the axis and height of the bar that the hand holds
    BAR = .0085

    def __init__(self, name: str, level: float) -> None:
        self.root = bpy.data.objects.new(name, None)
        self.root.rotation_mode = "QUATERNION"
        scene = bpy.context.scene
        assert scene is not None and scene.collection is not None
        scene.collection.objects.link(self.root)
        clear = glass((.965, .985, .975), solid=True, dirt=.05, name="Pressed glass")
        a = np.linspace(0, tau, 145)
        outer = [(.0, .001), (.036, .0), (.0425, .002), (.0455, .008), *[(.0475 + .0025 * k / 24, .012 + .092 * k / 24) for k in range(25)],
                 (.0492, .110), (.0478, .118), (.0472, .128), (.0466, .1332), (.0455, RIM)]
        inner = [(.0442, .1332), (BOWL, .128), (BOWL, .115), (.0425, .06), (.041, .024), (.036, .0165), (.0, .0155)]
        rows = []
        for r, z in outer + inner:
            ring = np.full_like(a, r)
            if .010 < z < .108 and r > .0465:
                # Ten columns of oval thumbprints in two rows.
                column = np.mod(a * 10 / tau + .5, 1) - .5
                for middle in (.036, .081):
                    gap = 1 - (column / .43) ** 2 - ((z - middle) / .0205) ** 2
                    ring -= .0036 * np.sqrt(np.clip(gap, 0, 1))
            rows.append(np.stack((ring * np.cos(a), ring * np.sin(a), np.full_like(a, z)), -1))
        s = Shape(1)
        s.sheet(clear, np.array(rows), tone=.5)
        loop = [(.046, .110), (.060, .1155), (.076, .1145), (.0885, .106), (.0955, .092), (.0970, .074), (.0945, .056), (.087, .041), (.075, .0315),
                (.060, .0275), (.0465, .0275)]
        curve = np.array(loop)
        t = np.linspace(0, len(loop) - 1, 60)
        path = np.stack((np.interp(t, range(len(loop)), curve[:, 0]), np.zeros(60), np.interp(t, range(len(loop)), curve[:, 1])), -1)
        for _ in range(6):
            path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
        s.tube(clear, path, self.BAR, 20)
        obj = s.build(f"{name} glass")
        obj.parent = self.root
        self.full = level
        self.angle = np.arange(self.COLUMNS) * tau / self.COLUMNS
        self.drink = self._fill(f"{name} beer", beer(), 9)
        self.foam = self._fill(f"{name} froth", froth(), 5)
        self.show(Matrix(), 0., 0., level, .017)

    def _fill(self, name: str, material: bpy.types.Material, rings: int) -> bpy.types.Object:
        """A closed skin: wall rings from the bottom up, then shrinking rings across the surface."""
        n, layers = self.COLUMNS, rings + 6
        index = np.arange(layers * n).reshape(layers, n)
        a, b = index[:-1], index[1:]
        faces = np.stack((a, np.roll(a, -1, 1), np.roll(b, -1, 1), b), -1).reshape(-1, 4)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(0, 0, 0)] * (layers * n), [], [*faces.tolist(), index[0][::-1].tolist(), index[-1].tolist()])
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        scene = bpy.context.scene
        assert scene is not None and scene.collection is not None
        scene.collection.objects.link(obj)
        obj.parent = self.root
        return obj

    def _shape(self, obj: bpy.types.Object, low: np.ndarray, high: np.ndarray, rings: int, bumps: float) -> None:
        # .15 mm into the wall, so no false air gap shows between the drink and the glass.
        radius = lambda z: np.interp(z, (.0155, .0165, .024, .06, .115, RIM), (.030, .036, .041, .0425, BOWL, BOWL)) + .00015
        rows = []
        for k in np.linspace(0, 1, rings):
            z = low + (high - low) * k
            r = radius(z)
            rows.append(np.stack((r * np.cos(self.angle), r * np.sin(self.angle), z), -1))
        middle = high.mean()
        for k in (.96, .85, .66, .42, .2, .05):
            z = middle + (high - middle) * k + bumps * (1 - k ** 6) * (1 + .25 * np.sin(self.angle * 5 + k * 9))
            r = radius(high) * k
            rows.append(np.stack((r * np.cos(self.angle), r * np.sin(self.angle), z), -1))
        obj.data.vertices.foreach_set("co", np.concatenate(rows).astype(np.float32).ravel())
        obj.data.update()

    def show(self, frame: Matrix, tilt: float, toward: float, level: float, head: float) -> None:
        """Place the mug. It leans by `tilt` toward the local angle `toward`; `level` is the beer height on the axis."""
        turn = frame.to_quaternion()
        self.root.location = frame.translation
        self.root.rotation_quaternion = turn if turn.w >= 0 else -turn
        slope = tan(tilt) * np.cos(self.angle - toward) * BOWL
        surface_ = np.clip(level + slope, .018, RIM - .0015)
        self._shape(self.drink, np.full(self.COLUMNS, .0157), surface_, 9, 0.)
        crown = np.clip(surface_ + head, .019, RIM - .0002 + head * .45)
        self._shape(self.foam, surface_ - .0004, crown, 5, head * .16)


def bottles() -> None:
    s = Shape(6)
    # The tint counts at each of the four surfaces a ray crosses.
    brown = glass((.82, .63, .40), solid=True, dirt=.2, name="Beer bottle")
    profile = ((.0, .003), (.026, .0), (.0300, .004), (.0305, .012), (.0305, .118), (.0290, .134), (.0205, .158), (.0150, .178), (.0132, .206),
               (.0138, .210), (.0138, .220), (.0125, .2225), (.0095, .2225), (.0100, .206), (.0120, .178), (.0265, .132), (.0280, .118),
               (.0280, .012), (.0, .009))
    paper, red = plastic((.80, .73, .56), rough=.8, name="Label paper"), plastic((.52, .045, .03), rough=.6, name="Label red")
    gold = metal("brass", rough=.35, name="Label gold")
    for x, y, turn in ((.07, .33, -.25), (.17, .27, .4)):
        with s.at(Matrix.Translation((DRUM.x + x, DRUM.y + y - .12, DRUM.z + .0025))):
            s.lathe(brown, profile, 48)
            for ink, low, high, reach_, lift in ((paper, .032, .104, 1.25, .0003), (red, .060, .080, 1.25, .0005), (gold, .0565, .0585, 1.25, .0005),
                                                   (gold, .0815, .0835, 1.25, .0005), (paper, .062, .078, .34, .0007)):
                # The glued paper faces the camera and stands a hair off the glass.
                angle, rise = np.meshgrid(np.linspace(-reach_, reach_, 25) + turn, np.linspace(low, high, 3))
                s.sheet(ink, np.stack(((.0305 + lift) * np.sin(angle), -(.0305 + lift) * np.cos(angle), rise), -1))
    s.build("Beer bottles")


# The men ------------------------------------------------------------------------------------------------------------

def builder(name: str, label: str, shirt: str, trousers: str, helmet: tuple[float, float, float], colour: str, *, detail: int,
            **looks: Any) -> people.Person:
    who = people.person(name, label=label, detail=detail, pupil=.0013, **looks)
    dress(who, "worker", colours={"rolled": shirt, "trousers": trousers}, fabrics={"rolled": "twill", "trousers": "twill"})
    shoes(who, "boots", "#6b4a2c")
    hair(who, "crew", colour, under=.70)
    beard(who, "stubble", colour)
    hard_hat(who, helmet)
    return who


def saufbier() -> Callable[[float], None]:
    day = sky("cumulus", azimuth=-.88, ground=(.26, .20, .14))
    # The bright cloud around the sun widens it, which softens the edge of the helmets' shade on the brow.
    if day.lamp:
        day.lamp.data.angle = radians(2.4)
    grade()
    lens()
    budget(samples=96)
    cam = camera(36, 4.)
    garden = yard()
    bottles()
    west = builder("bruno", "west", "#4a7291", "#3c5166", (.90, .88, .82), "brown", detail=2, eyes="blue", flush=.8, sheen=.65, shadow=1.3)
    east = builder("emeka", "east", "#9b8a63", "#474d55", (.86, .47, .03), "black", detail=1, eyes="dark", sheen=.6, shadow=.8)
    first, second = Mug("West mug", .100), Mug("East mug", .098)
    clink = Vector((.0, -.12, 1.22))
    left_home, right_home = Vector((-.62, .02, 0)), Vector((.68, -.06, 0))
    left_face, right_face = people.facing(.86, -.50), people.facing(-.80, -.60)

    def heading(angle: float) -> Vector:
        return Vector((cos(angle), sin(angle), 0))

    def mug_frame(at: Vector, handle: float, tilt: float, lean: float) -> Matrix:
        """Base of the mug at a point, handle toward a world angle, leaning toward another world angle."""
        axis = Vector((0, 0, 1)).cross(heading(lean))
        return Matrix.Translation(at) @ Matrix.Rotation(tilt, 4, axis) @ Matrix.Rotation(handle, 4, "Z")

    def between(a: Matrix, b: Matrix, k: float, lift: float = 0.) -> Matrix:
        spot = a.translation.lerp(b.translation, k) + Vector((0, 0, lift * 4 * k * (1 - k)))
        return Matrix.Translation(spot) @ a.to_quaternion().slerp(b.to_quaternion(), k).to_matrix().to_4x4()

    def hold(who: people.Person, frame: Matrix, elbow: Vector) -> None:
        reach_, height = Mug.HANDLE
        spot = frame @ Vector((reach_, 0, height))
        turn = frame.to_3x3()
        who.grip("R", spot, turn @ Vector((0, 0, 1)), Mug.BAR, palm=turn @ Vector((-1, 0, 0)), elbow=elbow)

    def drinking(q: float) -> float:
        """Lean of the mug at the lips: it has to grow as the beer goes down."""
        return .62 + .36 * reach(q, .425, .64)

    def pose(q: float) -> None:
        t = q * SECONDS
        garden.sway(t)
        tap = max(1 - abs(q - at) / .013 for at in (.05, .078))
        laugh = reach(q, .835, .872)
        shaking = laugh * (sin(t * 2 * pi * 4.1) * .5 + .5) * (1 - .45 * reach(q, .92, 1))
        lifted = reach(q, .175, .405)
        lowered = reach(q, .655, .797)
        up = lifted * (1 - lowered)
        gulps = sum(exp(-((q - at) / .010) ** 2) for at in (.445, .490, .537, .583, .628))

        # West: the drinker. He stoops a little whenever the mug is at the table.
        toast = reach(q, .088, .128)
        west.reset()
        west.stand(left_home, left_face, width=.27, shift=.35 + .25 * sin(t * .5))
        lean_back = .16 * reach(q, .42, .62) * (1 - lowered)
        west.spine(bend=.05 + .11 * max(1 - toast, lowered) - .05 * up - lean_back * .5 - .05 * laugh + .02 * shaking, side=.02 * sin(t * .6), twist=-.05)
        west.neck(bend=-lean_back * 1.5 - .10 * laugh + .035 * shaking)
        friend = Vector((.66, -.22, 1.66))
        gaze = friend.lerp(Vector((.30, -.62, 1.52)), up)
        west.look(gaze if q < .665 or q > .74 else gaze.lerp(friend, reach(q, .665, .74)), head=.62)
        west.shrug(.25 * shaking + .05 * gulps)
        west.breathe(t, rate=.3)
        west.solve()
        lips = west.mouth()
        out = -(lips.to_3x3() @ Vector((0, 1, 0)))
        ahead = atan2(out.y, out.x)
        tilt = drinking(q)
        grip_angle = ahead - 1.02
        at_lips = mug_frame(Vector(), grip_angle, tilt, ahead + pi)
        contact = at_lips.to_3x3() @ Vector((BOWL * cos(pi + 1.02), BOWL * sin(pi + 1.02), RIM))
        at_lips.translation = lips.translation + out * .003 - contact
        table = mug_frame(DRUM + Vector((-.295, -.250, .0015 + .052 * (1 - max(0., tap)))), -2.55, 0, 0)
        touch = mug_frame(clink + Vector((-.055, 0, 0)), -2.35, .13, 0)
        rebound = reach(q, .131, .175)
        chest = mug_frame(Vector((-.33, -.26, 1.16)), -2.2, 0, 0)
        frame = between(table, touch, toast, .03)
        frame = between(frame, chest, rebound)
        frame = between(frame, at_lips, lifted, .02)
        rest = mug_frame(DRUM + Vector((-.290, -.262, .0015)), -2.5, 0, 0)
        frame = between(frame, rest, lowered, .05)
        lean = (frame.to_3x3() @ Vector((0, 0, 1)))
        slope = atan2(sqrt(lean.x ** 2 + lean.y ** 2), lean.z)
        local = frame.to_3x3().inverted() @ Vector((lean.x, lean.y, 0))
        # While he drinks the surface stands at the rim by his lips, so the lean decides what is left.
        left = min(first.full, RIM - .004 - BOWL * tan(drinking(min(q, .65)))) if q > .42 else first.full
        slosh = .004 * sin(t * 13) * (exp(-((q - .135) / .012) ** 2) + exp(-((q - .80) / .012) ** 2))
        first.show(frame, slope + slosh * 9, atan2(local.y, local.x), left, .017 - .009 * reach(q, .42, .64))
        hold(west, frame, west.point("upperarm01.R") + Vector((-.10, -.20, -.42)))
        west.arm("L", (-.30, .28, .995), palm=(0, 0, -1), fingers=(.75, .25, -.1), elbow=(-.75, .50, 1.0))
        west.hand("L", "flat", .55)
        west.face(funnel=.34 * up * reach(q, .37, .41), jaw=.10 * reach(q, .37, .41) * up + .10 * gulps * up + laugh * (.22 + .30 * shaking),
                  grin=.85 * laugh, smile=.45 * reach(q, .09, .15) * (1 - up) * (1 - laugh) + .3 * lowered * (1 - laugh),
                  squint=.35 * up + .45 * laugh, brow_up=.25 * up, cheekPuff=.0 + .22 * gulps * up,
                  blink=max(people.blinks(t, seed=4), .55 * reach(q, .47, .54) * (1 - reach(q, .64, .67))))
        west.update()

        # East: he keeps him company, then laughs first.
        chuckle = reach(q, .80, .85)
        shiver = chuckle * (sin(t * 2 * pi * 3.7 + 1) * .5 + .5) * (1 - .4 * reach(q, .93, 1))
        sip = reach(q, .40, .47) * (1 - reach(q, .56, .64))
        east.reset()
        east.stand(right_home, right_face, width=.28, shift=-.3 + .2 * sin(t * .43 + 1))
        east.spine(bend=.04 - .04 * chuckle + .025 * shiver, side=-.02, twist=.06)
        east.neck(bend=-.08 * chuckle + .04 * shiver - .16 * sip)
        east.look(Vector((-.56, -.30, 1.62)).lerp(Vector((-.25, -.70, 1.45)), sip), head=.66)
        east.shrug(.28 * shiver)
        east.breathe(t + 1.3)
        east.solve()
        lips = east.mouth()
        out = -(lips.to_3x3() @ Vector((0, 1, 0)))
        ahead = atan2(out.y, out.x)
        drink = mug_frame(Vector(), ahead - 1.02, .53, ahead + pi)
        contact = drink.to_3x3() @ Vector((BOWL * cos(pi + 1.02), BOWL * sin(pi + 1.02), RIM))
        drink.translation = lips.translation + out * .003 - contact
        ready = mug_frame(Vector((.30, -.10, 1.05)), .75, 0, 0)
        touch = mug_frame(clink + Vector((.055, 0, 0)), .55, .13, pi)
        frame = between(ready, touch, reach(q, .085, .128), .02)
        frame = between(frame, ready, reach(q, .131, .19))
        frame = between(frame, drink, sip)
        lean = (frame.to_3x3() @ Vector((0, 0, 1)))
        slope = atan2(sqrt(lean.x ** 2 + lean.y ** 2), lean.z)
        local = frame.to_3x3().inverted() @ Vector((lean.x, lean.y, 0))
        second.show(frame, slope, atan2(local.y, local.x), second.full - .010 * reach(q, .45, .56), .016)
        hold(east, frame, east.point("upperarm01.R") + Vector((.05, .30, -.32)))
        hip = east.point("upperleg01.L")
        east.arm("L", hip + Vector((-.02, -.13, .10)), palm=(.2, .95, 0), fingers=(-.55, .1, -.6), elbow=hip + Vector((.25, -.42, .32)))
        east.hand("L", "relaxed")
        east.face(smile=.35 + .2 * reach(q, .1, .15) * (1 - chuckle), grin=.9 * chuckle, jaw=chuckle * (.18 + .3 * shiver) + .1 * sip,
                  funnel=.3 * sip, squint=.4 * chuckle, brow_up=.3 * reach(q, .62, .7) * (1 - chuckle), blink=people.blinks(t, seed=9, every=2.9))
        east.update()

        close = reach(q, .12, .41) * (1 - reach(q, .645, .87))
        # The sunlit wall and the sky fill the close view, so the iris closes while the camera moves in.
        grade(exposure=.205 - .42 * close)
        spot = Vector((.24 + .5 * q - 1.42 * close, -4.75 + .25 * q + 2.72 * close, 1.70 - .13 * close)) + shake(q, SECONDS, .8)
        aim(cam, spot, (.02 - .53 * close, .05, 1.12 + .42 * close),
            focus=west.point("eye.R").lerp(Vector((.0, -.1, 1.4)), 1 - close))
        cam.data.dof.aperture_fstop = 5.6 - 2.2 * close

    return pose


def setup(name: str) -> Callable[[float], None]:
    return {"saufbier": saufbier}[name]()
