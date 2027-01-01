"""Three quiet endings: a nap under a palm, clover for a cow, and an afternoon on the porch.

setup(name) builds aboeko, abfries or abrente and returns pose(q), which depends on q alone.
"""

from collections.abc import Callable, Sequence
from itertools import pairwise
from math import atan2, cos, pi, sin
from typing import Any

import bpy
import cinema_flora as flora
import cinema_interiors as interiors
import cinema_look as look
import cinema_people as people
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_fauna import Cow, butterfly, crab
from cinema_shore import (
    TROPICAL,
    Sand,
    Surf,
    add_haze,
    distant_sea,
    footprints,
    sand_material,
)
from film_timing import duration
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

Pose = Callable[[float], None]
RGB = tuple[float, float, float]


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q - a) / (b - a)))
    return t * t * (3 - 2 * t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q) * (1 - ease(c, d, q))


class View:
    """The film camera with a trace of the operator's hands."""

    def __init__(self, focal: float, fstop: float, unrest: float = .35) -> None:
        self.body: Any = look.camera(focal, fstop, name="Film camera")
        self.unrest = unrest

    def aim(self, eye: Sequence[float], target: Sequence[float], focus: Sequence[float], q: float, seconds: float) -> None:
        drift = look.shake(q, seconds, self.unrest)
        look.aim(self.body, Vector(eye) + drift * .5, Vector(target) - drift * .5, focus=Vector(focus))


# ---------------------------------------------------------------- hands and what they hold

def lies(point: Vector, along: Vector, up: Vector) -> Matrix:
    """World matrix with local Z along a direction and local Y as near `up` as that allows."""
    z = along.normalized()
    x = up.cross(z).normalized()
    return Matrix.Translation(point) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def between(a: Matrix, b: Matrix, t: float) -> Matrix:
    """Blend two placements without shear."""
    return Matrix.LocRotScale(a.translation.lerp(b.translation, t), a.to_quaternion().slerp(b.to_quaternion(), t), None)


def _sheet(name: str, columns: int, rows: int, mats: Sequence[Any], uv: Callable[[float, float], tuple[float, float]]) -> Any:
    """A grid whose vertices are rewritten each frame, rows running along its second side."""
    data: Any = bpy.data.meshes.new(name)
    faces = [(j * columns + i, j * columns + i + 1, (j + 1) * columns + i + 1, (j + 1) * columns + i) for j in range(rows - 1) for i in range(columns - 1)]
    data.from_pydata([(i * .01, j * .01, 0) for j in range(rows) for i in range(columns)], [], faces)
    layer = data.uv_layers.new(name="UVMap")
    for loop, corner in zip(data.loops, layer.uv, strict=True):
        corner.vector = uv(loop.vertex_index % columns / (columns - 1), loop.vertex_index // columns / (rows - 1))
    for mat in mats:
        data.materials.append(mat)
    data.shade_smooth()
    obj: Any = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _move(obj: Any, points: np.ndarray) -> None:
    obj.data.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    obj.data.update()


class Cord:
    """A round strap through moving points."""

    def __init__(self, name: str, count: int, radius: float, mat: Any, flat: float = 1.) -> None:
        self.count, self.radius, self.flat = count, radius, flat
        self.obj = _sheet(name, 9, count, [mat], lambda u, v: (u * .03, v * .8))

    def through(self, knots: Sequence[Vector]) -> None:
        """Lay the strap along a smooth curve through the knots."""
        line = np.array([k[:] for k in knots])
        step = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))))
        t = np.linspace(0, step[-1], self.count)
        slope = np.gradient(line, step, axis=0)
        k = np.clip(np.searchsorted(step, t, "right") - 1, 0, len(step) - 2)
        h = (step[k + 1] - step[k])[:, None]
        u = ((t - step[k]) / h[:, 0])[:, None]
        path = ((1 + 2 * u) * (1 - u)**2 * line[k] + u * (1 - u)**2 * h * slope[k] + u * u * (3 - 2 * u) * line[k + 1] + u * u * (u - 1) * h * slope[k + 1])
        ahead = np.gradient(path, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
        side = np.cross(ahead, (1., 0., 0.))
        side /= np.maximum(1e-6, np.linalg.norm(side, axis=1, keepdims=True))
        other = np.cross(ahead, side)
        a = np.linspace(0, 2 * pi, 9)
        _move(self.obj, path[:, None] + self.radius * (np.cos(a)[None, :, None] * side[:, None] * self.flat + np.sin(a)[None, :, None] * other[:, None]))


def _novel(seed: int) -> Any:
    """Paper printed with a page of justified prose."""
    rng = np.random.default_rng(seed)
    high, wide = 1024, 664
    page = np.ones((high, wide, 3))
    x = np.arange(wide)
    top, count = (.80 if seed == 1 else .915), 34
    for k in range(count):
        base = int((top - k * .0245) * high)
        if base < .075 * high:
            break
        start, stop = .13 + (.05 if k % 9 == 0 else 0.), .88 if k % 9 != 8 else rng.uniform(.35, .75)
        gaps = np.cumsum(rng.uniform(16, 58, 40)) + start * wide
        space = (np.abs(x[:, None] - gaps[None]) < 3.2).any(1) | (x < start * wide) | (x > stop * wide)
        # Letters are upright strokes with bowls and the odd ascender, which is what the eye keeps at arm's length.
        for row in range(-3, 12):
            chance = .52 if 0 <= row < 8 else .10
            edge = .30 if row in (0, 7) else 0.
            letters = np.repeat(rng.random(wide // 3 + 1), 3)[:wide]
            ink = (letters < chance + edge) & (x % 3 > 0) & ~space
            page[base + row, ink] = (.13, .12, .11)
    page[int(.045 * high):int(.045 * high) + 8, int(.49 * wide):int(.52 * wide)] = (.25, .24, .22)
    return interiors.paper((.76, .70, .57), image=interiors.raster(f"Novel page {seed}", page, data=False))


def _tuck(person: Any, shirt: Any = None) -> None:
    """Hide the skin around elbows and knees, which would show through sharply bent cloth.

    A shirt given here also narrows by a seventh at its lower end, which keeps it inside a waistband that folds over the lap.
    """
    bones = person.rig.data.bones
    elbow, wrist = (abs(bones[name].head_local.x) for name in ("lowerarm01.L", "wrist.L"))
    knee = bones["lowerleg01.L"].head_local.z
    band = [i for i, (x, _, z) in enumerate(person.base[:13380])
            if .78 * elbow < abs(x) < elbow + (wrist - elbow) / 3 or abs(z - knee) < .14]
    person.body.vertex_groups["covered"].add(band, 1, "REPLACE")
    if shirt is None:
        return
    keys = shirt.data.shape_keys
    rest = np.empty(len(shirt.data.vertices) * 3, np.float32)
    (keys.key_blocks[0].data if keys else shirt.data.vertices).foreach_get("co", rest)
    points = rest.reshape(-1, 3)
    share = np.clip((points[:, 2].min() + .07 - points[:, 2]) / .05, 0, 1)
    middle = points[share > 0].mean(0)
    inward = np.zeros_like(points)
    inward[:, :2] = (middle[:2] - points[:, :2]) * (share * .14)[:, None]
    for layer in ([key.data for key in keys.key_blocks] if keys else [shirt.data.vertices]):
        shape = np.empty_like(rest)
        layer.foreach_get("co", shape)
        layer.foreach_set("co", shape + inward.ravel())


class Book:
    """An open cloth-bound novel. Local X crosses the pages, +Y is their top, +Z faces the reader and the spine is at the origin."""

    WIDE, TALL, THICK = .138, .212, .016

    def __init__(self) -> None:
        self.root = interiors.empty("Open book")
        build = interiors.Build()
        skin = interiors.scanned("rough_linen", "Oxblood book cloth", dye=(.115, .018, .016), rough=(.25, .95), relief=.4, worn=(.24, .08, .07))
        stock = interiors.paper((.74, .68, .55))
        wide, tall = self.WIDE + .005, self.TALL + .008
        for side in (-1, 1):
            build.box((side * (.007 + wide / 2), 0, -.0016), (wide, tall, .0028), skin, bevel=.0009)
        build.box((0, 0, -.0020), (.020, tall, .0020), skin, bevel=.0008)
        across = [i / 14 for i in range(15)]
        for side in (-1, 1):
            order = across if side > 0 else across[::-1]
            top = [(side * u * self.WIDE, v * self.TALL, self.rise(u)) for v in (-.5, .5) for u in order]
            print_ = _novel(0 if side > 0 else 1)
            build.grid(top, 15, print_, [((u if side > 0 else 1 - u), v) for v in (0, 1) for u in order])
            for v in (-.5, .5):
                rim = [(side * u * self.WIDE, v * self.TALL, self.rise(u)) for u in order]
                foot = [(x, y, .0002) for x, y, _ in rim]
                rows = [*foot, *rim] if (v < 0) else [*rim, *foot]
                build.grid(rows, 15, stock, [(u * .14, w * .016) for w in (0, 1) for u in order])
            edge = [(side * self.WIDE, v * self.TALL, z) for z in (.0002, self.rise(1.)) for v in ((-.5, .5) if side > 0 else (.5, -.5))]
            build.grid(edge, 2, stock, [(0, 0), (.2, 0), (0, .016), (.2, .016)])
        # The front board is stamped in gold and faces -Z, so its letters run toward -X.
        gilt, middle = look.paint((.80, .58, .24), rough=.42, chips=.12, dust=.1, name="Gilt stamping"), -(.007 + wide / 2)
        for y in (-.5 * tall + .012, .5 * tall - .012):
            build.box((middle, y, -.0031), (wide - .022, .0009, .0003), gilt)
        for x in (-.5 * wide + .011, .5 * wide - .011):
            build.box((middle + x, 0, -.0031), (.0009, tall - .024, .0003), gilt)
        build.done("Novel", self.root)
        for words, size, y in (("BIRDS", .0185, .066), ("OF THE", .0080, .043), ("LAGOON", .0185, .020), ("A FIELD GUIDE", .0065, -.074)):
            interiors.lettering(words, size, gilt, parent=self.root, at=(middle, y, -.0030), depth=.0003, upright=False, bold=size > .01, spacing=1.15).rotation_euler.y = pi
        self.page = _sheet("Turning page", 19, 7, [_novel(2)], lambda u, v: (u, v))
        self.page.parent = self.root

    def rise(self, u: float) -> float:
        """Height of the open pages over the cover at a share u of their width: a dip at the gutter, then a gentle fall."""
        return .0015 + self.THICK * (1 - (1 - min(1., u * 3.4))**2) * (1 - .22 * u)

    def leaf(self, turned: float) -> tuple[Vector, Vector]:
        """Lay the loose page between the right side at 0 and the left side at 1. Returns its free lower corner and edge direction."""
        u, v = np.linspace(0, 1, 19), np.linspace(-.5, .5, 7)
        lag = .95 * sin(pi * turned)
        # The lower corner leads because the hand lifts it, and the sheet bows behind.
        angle = pi * turned - lag * (u[None, :] - .35) + .30 * sin(pi * turned) * (.5 - v[:, None]) * u[None, :]
        step = self.WIDE / 18
        x = np.concatenate((np.zeros((7, 1)), np.cumsum(np.cos((angle[:, 1:] + angle[:, :-1]) / 2) * step, 1)), 1)
        z = np.concatenate((np.zeros((7, 1)), np.cumsum(np.sin((angle[:, 1:] + angle[:, :-1]) / 2) * step, 1)), 1)
        rest = np.array([self.rise(k) for k in u])
        floor = np.interp(np.abs(x) / self.WIDE, u, rest) + .0006
        z = np.maximum(z + .004, floor)
        points = np.stack((x, np.broadcast_to(v[:, None] * self.TALL, x.shape), z), -1)
        _move(self.page, points)
        return Vector(points[1, -1].tolist()), Vector((points[1, -1] - points[1, -4]).tolist())


# ---------------------------------------------------------------- the porch

def _shutter(build: interiors.Build, x0: float, width: float, height: float, face: float, mat: Any, *, swing: float = 0., strip: bool = False, slats: int = 34) -> None:
    """One louvred leaf hinged at x0, with its face toward -Y. `strip` adds the batten that covers the joint with the other leaf."""
    hand = 1 if width > 0 else -1
    wide = abs(width)
    build.frame = Matrix.Translation((x0, face, 0)) @ Matrix.Rotation(-hand * swing, 4, "Z") @ Matrix.Diagonal((hand, 1, 1, 1))
    for x in (.045, wide - .045):
        build.box((x, 0, height / 2), (.09, .042, height), mat, bevel=.004)
    for z, tall in ((.09, .18), (height * .46, .11), (height - .06, .12)):
        build.box((wide / 2, 0, z), (wide - .18, .038, tall), mat, bevel=.004)
    if strip:
        build.box((wide - .002, -.029, height / 2), (.056, .016, height - .03), mat, bevel=.004)
    spans = ((.18, height * .46 - .055), (height * .46 + .055, height - .12))
    total = sum(b - a for a, b in spans)
    for a, b in spans:
        count = max(2, round(slats * (b - a) / total))
        pitch = (b - a) / count
        for i in range(count):
            build.box((wide / 2, .004, a + (i + .5) * pitch), (wide - .176, .009, pitch * 1.18), mat, bevel=.002, turn=Matrix.Rotation(-.62, 3, "X"))
    build.frame = Matrix()


def _porch(garden: flora.Garden) -> None:
    coral = flora.textured("red_plaster_weathered", 2.4, saturation=1.1, value=1.02, relief=1.6, grime=.45)
    stone = look.surface("flagstone", tint=(.65, .56, .435), keep=.35, mapping="world", rough=.05, grime=None)
    paint = look.paint((.138, .246, .234), rough=.52, chips=.32, dust=.5, under=(.30, .25, .18), bevel=.002, name="Faded shutter paint")
    boards = flora.textured("weathered_planks", 1.6, saturation=.9, value=2.3, relief=1.3)
    lime = interiors.plaster((.70, .64, .53), rough=.86)
    dark = interiors.plaster((.065, .056, .047))
    house = interiors.Build()
    left, corner, wall, tall = -8., 2.35, 3.3, 3.05
    door, high = (-.98, 1.52), 2.34
    for x0, x1, z0, z1 in ((left, door[0], 0, tall), (door[1], corner, 0, tall), (*door, high, tall)):
        house.box(((x0 + x1) / 2, wall + .15, (z0 + z1) / 2), (x1 - x0, .30, z1 - z0), coral, bevel=.012, grain=2)
    house.box((corner - .15, wall + 3.4, tall / 2), (.30, 6.2, tall), coral, bevel=.012, grain=2)
    # A limewashed plinth and casing, with the dark room behind the shutters.
    for x0, x1 in ((left, door[0] - .11), (door[1] + .11, corner + .012)):
        house.box(((x0 + x1) / 2, wall - .010, .17), (x1 - x0, .032, .34), lime, bevel=.006)
    for x in (door[0] - .055, door[1] + .055):
        house.box((x, wall - .012, high / 2 + .05), (.11, .05, high + .10), lime, bevel=.005)
    house.box(((door[0] + door[1]) / 2, wall - .012, high + .10), (door[1] - door[0] + .30, .06, .16), lime, bevel=.006)
    house.box(((door[0] + door[1]) / 2, wall + 1.5, 1.9), (3.4, .1, 4.0), dark)
    middle = (door[0] + door[1]) / 2
    _shutter(house, door[0] + .008, middle - door[0] - .012, high - .02, wall + .045, paint)
    _shutter(house, door[1] - .008, -(door[1] - middle - .012), high - .02, wall + .045, paint, swing=.012, strip=True)
    house.box((-2.2, .45, -.10), (12.6, 5.9, .20), stone, bevel=.02, grain=0)
    house.box((3.2, 6.5, -.10), (1.7, 6.3, .20), stone, bevel=.02, grain=0)
    # Roof boards rest on joists and a plate carried by turned posts.
    house.box((-2., .6, 2.86), (13.2, 6.1, .035), boards, bevel=0, grain=0)
    house.box((3.2, 6.6, 2.86), (2.4, 6.2, .035), boards, bevel=0, grain=0)
    for i in range(19):
        house.box((-7.6 + i * .62, .55, 2.775), (.075, 5.8, .13), boards, bevel=.006)
    house.box((-2., -2.12, 2.65), (13., .15, .19), boards, bevel=.008)
    house.box((3.92, 3.6, 2.65), (.15, 11.6, .19), boards, bevel=.008)
    for x, y in ((-6.4, -2.12), (-3.35, -2.12), (3.92, -2.12), (3.92, 3.15), (3.92, 7.3)):
        house.box((x, y, .11), (.24, .24, .22), lime, bevel=.012)
        house.box((x, y, 1.36), (.135, .135, 2.50), boards, bevel=.012)
        house.box((x, y, 2.50), (.20, .20, .06), boards, bevel=.008)
    house.done("Guest house porch")
    flora.scan("potted_plant_01", (1.98, 2.86, 0), turn=.8, size=.86)
    pot = interiors.prop("potted_plant_02", at=(-1.62, 2.72, 0), turn=2.1, size=1.15)
    pot.name = "Philodendron in a clay pot"
    for i, (x, y, r) in enumerate(((-1.12, 2.92, 1.25), (1.52, 2.98, .95), (3.55, 2.65, 1.3))):
        flora.scan("planter_pot_clay", (x, y, 0), turn=i * 2.2, size=r)
        garden.plant(("anthurium", "periwinkle", "fern")[i], (x, y, .20 * r), size=(.5, .42, .75)[i], which=i)


def _porch_garden(garden: flora.Garden) -> None:
    """Lawn, shrubs and palms beyond the corner of the house, falling away to the sea."""
    def height(x: Any, y: Any) -> Any:
        away = np.maximum(0, np.hypot(x - 2, y - 3) - 9)
        return -.34 - .0042 * away**1.55 + .05 * np.sin(x * .7) * np.sin(y * .6)

    garden.ground((150, 150), height, "meadow", center=(18, 22), cells=200)
    clear = [(-2., 0., 9.)]
    garden.meadow((9.5, 9.5), (11, 14), height=.055, style="lawn", clear=clear, flowers=.25)
    garden.meadow((22, 26), (34, 34), height=.10, style="lawn", clear=[(9.5, 9.5, 7.)], coarse=True)
    garden.bush((5.3, 5.3, -.34), .75, flower="hibiscus", value=1.3)
    garden.bush((6.4, 8.8, -.34), 1.0, 1.7, flower="bougainvillea", value=1.3)
    garden.bush((9.4, 8.4, -.4), 1.1, flower=None, leaf="seagrape", value=1.3)
    garden.palm((7.9, 12.5, -.4), 3.1, species="areca")
    garden.palm((13.5, 19., -.8), 9.5, lean=1.6, turn=2.6)
    garden.palm((20., 24., -1.6), 11., lean=1.2, turn=.6, detail="far")
    garden.tree((24., 33., -2.4), "almond", 8., detail="far")


def _teacup(at: Sequence[float]) -> None:
    interiors.prop("tea_set_01", "saucer_circular_04", at=(at[0], at[1], at[2] + .001))
    interiors.prop("tea_set_01", "cup_small_01", at=(at[0], at[1], at[2] + .007), turn=.7)


def _net(sun: Vector, at: Sequence[float], clear: float, passes: float) -> None:
    """A crew's net on a stand outside the picture. Around `at` it lets the share `passes` of the sun through; the shade
    fades out at `clear` metres. Only its shadow is rendered."""
    mat: Any = bpy.data.materials.new("Net")
    mat.use_nodes = True
    n = look.Nodes(mat.node_tree)
    n.tree.nodes.clear()
    x, y, _ = n.split(n.new("ShaderNodeTexCoord").outputs["Object"])
    away = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", x, x), n.math("MULTIPLY", y, y)), 0.)
    through = n.math("ADD", passes, n.math("MULTIPLY", 1 - passes, n.step(away, clear * .4, clear)))
    n.new("ShaderNodeOutputMaterial", Surface=n.new("ShaderNodeBsdfTransparent", Color=n.join(through, through, through)).outputs[0])
    data = bpy.data.meshes.new("Net")
    data.from_pydata([(-clear, -clear, 0), (clear, -clear, 0), (clear, clear, 0), (-clear, clear, 0)], [], [(0, 1, 2, 3)])
    data.materials.append(mat)
    net: Any = bpy.data.objects.new("Net", data)
    bpy.context.scene.collection.objects.link(net)
    net.location = Vector(at) + sun * 5.
    net.rotation_euler = sun.to_track_quat("Z", "Y").to_euler()
    net.visible_camera = net.visible_diffuse = net.visible_glossy = net.visible_transmission = False


def binocular_mask(view: View) -> Callable[[float], None]:
    """Two soft-edged circles in front of the lens. The returned function sets their radius, or hides them at 0."""
    mat: Any = bpy.data.materials.new("Binocular field stop")
    mat.use_nodes = True
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    nodes.clear()
    uv, radius = nodes.new("ShaderNodeTexCoord").outputs["UV"], nodes.new("ShaderNodeValue")

    def math(kind: str, a: Any, b: Any) -> Any:
        node = nodes.new("ShaderNodeMath")
        node.operation = kind
        for i, value in enumerate((a, b)):
            if isinstance(value, (int, float)):
                node.inputs[i].default_value = value
            else:
                wire(value, node.inputs[i])
        return node.outputs[0]

    split = nodes.new("ShaderNodeSeparateXYZ")
    wire(uv, split.inputs[0])
    away = []
    for side in (-1, 1):
        dx = math("MULTIPLY", math("SUBTRACT", split.outputs[0], .5 + side * .148), 4 / 3)
        dy = math("SUBTRACT", split.outputs[1], .5)
        away.append(math("SQRT", math("ADD", math("MULTIPLY", dx, dx), math("MULTIPLY", dy, dy)), 0.))
    near = math("MINIMUM", *away)
    edge = nodes.new("ShaderNodeMapRange")
    edge.interpolation_type = "SMOOTHERSTEP"
    wire(math("SUBTRACT", near, radius.outputs[0]), edge.inputs[0])
    edge.inputs[1].default_value, edge.inputs[2].default_value = -.030, .006
    clear, black, mix = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeMixShader")
    black.inputs[0].default_value = (.0008, .0008, .0009, 1)
    wire(edge.outputs[0], mix.inputs[0])
    wire(clear.outputs[0], mix.inputs[1])
    wire(black.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    # Three times the picture's size: this close to the lens, depth of field blurs the rim of a tighter plate into view.
    d = .08
    w = d * view.body.data.sensor_width / view.body.data.lens * 1.5
    h = .75 * w
    data = bpy.data.meshes.new("Field stop")
    data.from_pydata([(-w, -h, -d), (w, -h, -d), (w, h, -d), (-w, h, -d)], [], [(0, 1, 2, 3)])
    layer = data.uv_layers.new()
    for corner, place in zip(layer.uv, ((-1, -1), (2, -1), (2, 2), (-1, 2)), strict=True):
        corner.vector = place
    data.materials.append(mat)
    stop: Any = bpy.data.objects.new("Field stop", data)
    bpy.context.scene.collection.objects.link(stop)
    stop.parent = view.body
    stop.visible_shadow = stop.visible_diffuse = stop.visible_glossy = False

    def set_radius(value: float) -> None:
        stop.hide_render = value <= 0
        radius.outputs[0].default_value = value

    return set_radius


# Rolling radius of the rocking chair's runners, and the height of its lowest point in the scan.
RUNNER, RUNNER_LOW, RUNNER_AT = .90, .102, -.165


def rolled(base: Sequence[float], heading: float, angle: float) -> Matrix:
    """World matrix of a chair that has rolled back by angle on its curved runners without slipping."""
    pivot = Vector((0, RUNNER_AT, RUNNER_LOW + RUNNER))
    return (Matrix.Translation(Vector(base)) @ Matrix.Rotation(heading, 4, "Z") @ Matrix.Translation((0, RUNNER * angle, -RUNNER_LOW))
            @ Matrix.Translation(pivot) @ Matrix.Rotation(-angle, 4, "X") @ Matrix.Translation(-pivot))


def porch() -> Pose:
    """An old man reads in his rocking chair, puts the book down and lifts his binoculars."""
    seconds = duration("abrente")
    day = look.sky("afternoon", azimuth=atan2(-.80, -.50))
    assert day.lamp is not None
    sun: Any = day.lamp.data
    sun.energy *= .58  # evening haze: at full strength a face in the sun turns white before the roof shows its boards
    look.grade(exposure=.64)
    # The sunlit garden behind the camera, which the set leaves out, lights the shade under the roof to about a third of
    # a white card. The light stands low, or it only skims the boards overhead.
    glow = bpy.data.lights.new("Garden light", "AREA")
    glow.shape, glow.size, glow.size_y, glow.energy, glow.color = "RECTANGLE", 9., 2.2, 570., (1., .95, .82)
    garden_light = bpy.data.objects.new("Garden light", glow)
    bpy.context.scene.collection.objects.link(garden_light)
    garden_light.location = (-2.5, -6.5, 1.1)
    garden_light.rotation_euler = (Vector((0, 2.4, 2.1)) - garden_light.location).to_track_quat("-Z", "Y").to_euler()
    garden_light.visible_glossy = False
    look.lens()
    garden = flora.Garden(seed=21, wind=3.2, heading=.5)
    _porch(garden)
    _porch_garden(garden)
    # These stand behind the camera and only throw moving shade across the wall.
    garden.palm((-7.6, -11.5, -.3), 7.2, lean=1.1, turn=.5)
    garden.palm((-4.2, -10.2, -.3), 5.4, lean=.6, turn=2.2)
    chair = flora.scan("Rockingchair_01", value=1.15)
    interiors.prop("side_table_tall_01", at=(-.72, 1.42, 0), size=.80)
    _teacup((-.66, 1.36, .609))
    base = (.08, 1.50, 0.)
    # His face is turned into the low sun, where it would lose its features without a tan and a little shade.
    _net(day.sun, (.07, 1.40, 1.23), .46, .45)
    reader = people.person("felix", label="Reader", eyes="blue", brow="bushy", hair=(.45, .43, .40), tone=.44, tint=(1., .97, .92))
    wardrobe.dress(reader, ["shirt", "trousers", "waistcoat"], fabrics={"trousers": "twill"}, tuck=True,
                   colours={"shirt": {"main": "#ab9e7c", "second": "#8d9a86"}, "trousers": "#5d4a36", "waistcoat": {"main": "#47545f", "second": "#3e4a54"}})
    _tuck(reader)
    wardrobe.shoes(reader, "lace", "#4a2a17", socks="#4c5560")
    wardrobe.hair(reader, "side_part", "white", under=.74)
    wardrobe.beard(reader, "beard", "white", length=.030)
    wardrobe.hat(reader, "cap", "#5f5a4c", tilt=.05)
    book = Book()
    glasses = flora.scan("vintage_binocular", value=1.1)
    strap = Cord("Binocular strap", 90, .0042, interiors.leather((.055, .028, .016)), flat=.45)
    view = View(26.3, 2.8)
    mask = binocular_mask(view)
    hip = Vector((0, -.055, .620))
    hanging = Matrix.Rotation(pi / 2 - .12, 4, "X")
    # The strap crosses the collar and shoulders this far off the skin, which leaves room for a shirt and waistcoat.
    skin = BVHTree.FromPolygons([v.co[:] for v in reader.body.data.vertices], [tuple(f.vertices) for f in reader.body.data.polygons])
    collar = []
    for x, y, z in ((0, .082, 1.450), (.045, .070, 1.452), (.078, .030, 1.456), (.094, -.030, 1.430), (.096, -.085, 1.375), (.094, -.12, 1.310)):
        near, normal, _, _ = skin.find_nearest(Vector((x, y, z)))
        collar.append(near + normal * .020)

    def pose(q: float) -> None:
        t = seconds * q
        lift = ease(.655, .765, q)
        garden.sway(t)
        angle = (.062 - .034 * lift) * sin(t * 2.05) + .02
        seat = rolled(base, 0., angle)
        chair.matrix_world = seat
        lower, flip = ease(.545, .635, q), ease(.285, .350, q)
        glance = pulse(.43, .49, 1.2, 1.3, q)
        free, fetch, scan_ = ease(.624, .646, q), ease(.656, .697, q), ease(.80, .86, q) * sin((t - 14.6) * 1.25)

        reader.reset()
        reader.place(seat @ hip, 0., lean=-.17 - angle)
        reader.spine(bend=.13 - .05 * glance)
        for side, x in (("L", 1), ("R", -1)):
            reader.foot(side, (base[0] + x * .115, base[1] - .47, .0), x * .12, knee=(base[0] + x * .17, base[1] - 2., .9))
        reader.breathe(t)
        # The book tips flat as it sinks from reading height to the lap.
        slope = .92 - .74 * lower + .02 * sin(t * 1.4) * (1 - lower)
        place = Vector((0, -.375 + .055 * lower, .985 - .225 * lower))
        held = seat @ Matrix.Translation(place) @ Matrix.Rotation(pi, 4, "Z") @ Matrix.Rotation(slope, 4, "X")
        book.root.matrix_world = held
        corner, _ = book.leaf(flip)
        turn = held.to_3x3()
        line = sin(t * 2.3) * .055 - .02 * sin(t * .7)
        text = held @ Vector((line, .03 - .06 * ((t * .11) % 1), .01))
        far = Vector((-1.9 + 1.2 * scan_, -9., 1.9))
        reader.look(text.lerp(far, glance), head=.50 + .20 * glance)
        reader.neck(bend=.06 * (1 - glance))
        reader.face(blink=max(pulse(a, a + .0055, a + .0075, a + .015, q) for a in (.06, .17, .27, .40, .505, .60)),
                    smile=.20 + .50 * glance, squint=.12 + .25 * glance, brow_up=.35 * pulse(.43, .47, .53, .60, q))
        for side, x in (("L", -1), ("R", 1)):
            # Fingers support the cover from below and the thumb lies over the margin. They turn forward along its edges, between book and chair arms, before they rise.
            wrist = held @ Vector((x * (.194 + .038 * free), -.082, -.040 - .012 * lower + .120 * ease(.637, .662, q)))
            reader.arm(side, wrist, palm=turn @ Vector((-x * (.22 + .78 * free), 0, 1 - .75 * free)),
                       fingers=turn @ Vector((-x * .80 * (1 - .9 * free), .62 + .3 * free, -.04 - .05 * lower)), elbow=seat @ Vector((-x * .42, .10, .60)))
            reader.hand(side, "flat", .75)
        turning = pulse(.245, .285, .345, .385, q)
        nip = held @ (corner + Vector((.012, -.020, .012)))
        reader.arm("R", nip + turn @ Vector((.075, -.115, .055)), palm=turn @ Vector((-.75, .1, -.65)), fingers=turn @ Vector((-.45, .80, -.35)), blend=turning)
        reader.hand("R", "pinch", turning)
        reader.update()

        chest = reader.matrix("spine01") @ Matrix.Translation((0, -.200, 1.205)) @ hanging
        eyes = (reader.head["eye.L"] + reader.head["eye.R"]) / 2
        raised = reader.matrix("head") @ Matrix.Translation(eyes + Vector((0, -.124, -.004)))
        where = between(chest, raised, lift)
        glasses.matrix_world = where
        if fetch:
            frame = where.to_3x3()
            for side, x in (("L", 1), ("R", -1)):
                reader.grip(side, where @ Vector((x * .066, -.052, -.004)), frame @ Vector((0, 1, -.12)), .031, palm=frame @ Vector((-x, 0, .35)),
                            elbow=seat @ Vector((x * .50, -.20, .30)), blend=fetch, close=fetch)
            reader.update()
        upper, lower_chest = reader.matrix("neck01"), reader.matrix("spine01")
        sides = []
        for x in (1, -1):
            lug = where @ Vector((x * .080, .020, .008))
            worn = [(upper if i < 3 else lower_chest) @ Vector((x * p.x, p.y, p.z)) for i, p in enumerate(collar[1:])]
            middle = worn[-1].lerp(lug, .5) + Vector((0, -.030 * lift, -.075 * lift))
            sides.append([lug, middle, *reversed(worn)])
        strap.through([*sides[0], upper @ collar[0], *reversed(sides[1])])
        push = ease(.02, .70, q)
        eye = (-1.92 + 1.12 * push, -3.15 + 2.42 * push, 1.58 - .10 * push)
        view.aim(eye, (.10 + .03 * push, 1.50, 1.0 + .13 * push), (.08, 1.35, 1.1), q, seconds)
        mask(0. if q < .925 else .80 - .50 * ease(.925, .992, q))

    return pose


# ---------------------------------------------------------------- the meadow

def _fence(line: Sequence[tuple[float, float]], height: flora.Height) -> None:
    """Split rails on leaning posts, each piece cut from its own stretch of weathered board."""
    wood = flora.textured("weathered_planks", 1.3, saturation=.55, value=2.2, relief=1.6)
    rng = np.random.default_rng(77)
    build = interiors.Build()
    tops = []
    for x, y in line:
        z = float(height(np.array(x), np.array(y)))
        lean = Vector((*rng.normal(0, .035, 2), 1.)).normalized()
        path = [Vector((x, y, z - .15)) + lean * s for s in (0., .35, .75, 1.16, 1.20)]
        build.tube(path, [.066, .062, .060, .055, .035], wood, sides=9)
        tops.append(Vector((x, y, z)))
    for a, b in pairwise(tops):
        for level in (.42, .84):
            offset = Vector((0, -.06, level + float(rng.normal(0, .02))))
            sag = float(rng.uniform(.0, .035))
            path = [a.lerp(b, s / 5) + offset + Vector((float(rng.normal(0, .012)), float(rng.normal(0, .010)), -sag * sin(pi * s / 5))) for s in range(6)]
            path[0] -= (b - a).normalized() * .12
            path[-1] += (b - a).normalized() * .12
            build.tube(path, [.030, .042, .045, .046, .042, .030], wood, sides=8)
    build.done("Split-rail fence")


BAY = -10.


def meadow_height(x: Any, y: Any) -> Any:
    """Gentle pasture that rolls down past the fence toward the sea."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    near = .035 * np.sin(x * .9 + y * .4) + .03 * np.sin(y * .8 + 1.)
    far = np.clip((y - 6) / 60, 0, 1)
    calm = np.clip(np.hypot(x - .2, y - .4) / 3 - .4, 0, 1)
    return near * calm + .22 * np.sin(x * .16 + 1) * np.clip(y / 14, 0, 1) - 13. * far**1.5 - .35 * np.clip((y - 2) / 8, 0, 1)


def meadow() -> Pose:
    """An old man feeds clover to his cow and strokes her brow."""
    seconds = duration("abfries")
    day = look.sky("cumulus", azimuth=atan2(-.50, -.62))
    look.grade(exposure=.50)
    look.lens()
    garden = flora.Garden(seed=33, wind=3.6, heading=.35)
    garden.ground((420, 420), meadow_height, "meadow", center=(0, 90), cells=280, focus=2.4)
    worn = [(-.35, .75, .24), (1.02, .2, .30)]
    garden.meadow((0, .6), (8.4, 7.6), height=.085, clear=worn, flowers=1.5)
    garden.meadow((0, 15.5), (42, 23), height=.13, coarse=True)
    garden.meadow((0, 40), (90, 28), height=.22, coarse=True, density=.35)
    _fence([(-10.4 + 2.3 * i, 5.3 + .25 * sin(i * 1.3)) for i in range(11)], meadow_height)
    for x, y, h, lean in ((-9.5, 17, 8.8, 1.2), (-5.2, 23, 10.5, 1.7), (6.4, 20, 9.4, 1.4), (11.5, 27, 11.2, .9)):
        garden.palm((x, y, float(meadow_height(x, y))), h, lean=lean, turn=x, detail="near" if y < 21 else "far")
    garden.tree((-15., 30., float(meadow_height(-15., 30.))), "almond", 8.5)
    garden.tree((17., 24., float(meadow_height(17., 24.))), "flametree", 9.)
    garden.scatter("nettleleaf", garden.spread((0, 5.1), (20, .7), 90, patchy=.6), size=(.8, 1.5))
    for i, (x, y) in enumerate(((-4.1, 5.9), (5.6, 6.3))):
        garden.bush((x, y, float(meadow_height(x, y))), .65, flower=("hibiscus", "plumeria")[i])
    garden.island((-260, 1250, -10), 230, 95, seed=3, palms=0, veil=0)
    garden.island((520, 2100, -10), 420, 190, seed=6, palms=0, veil=0)
    for mat in list(bpy.data.materials):
        if mat.name.startswith("distant land"):
            add_haze(mat, 14000., (.270, .315, .305))  # the mean of this sky low over the bay

    def bay(x: Any, y: Any) -> Any:
        """Depth of the water, which meets the pasture about 55 m away."""
        return BAY - meadow_height(x, y) + .02 * np.clip(np.asarray(y, float) - 66, 0, 400)

    sea = distant_sea(4.5, .3, swell=.10, water=TROPICAL, depth=bay, level=BAY, sun=day.sun)
    cow = Cow()
    cow.root.scale = (.90,) * 3
    seat = Vector((1.02, .20, float(meadow_height(1.02, .20))))
    front = Vector((-.31, -.95, 0)).normalized()
    heading = people.facing(front.x, front.y)
    left = Vector((-front.y, front.x, 0))
    flora.scan("painted_wooden_chair_02", seat, turn=heading, size=.78)
    farmer = people.person("felix", label="Farmer", eyes="brown", brow="bushy", hair=(.36, .34, .31))
    wardrobe.dress(farmer, ["shirt", "trousers"], colours={"shirt": {"main": "#8fa3b4", "second": "#8fa3b4"}, "trousers": "#54503f"},
                   fabrics={"shirt": "linen", "trousers": "twill"}, tuck=True)
    _tuck(farmer)
    wardrobe.shoes(farmer, "boots", "#5b3a22")
    wardrobe.hair(farmer, "side_part", "white", under=.74)
    for seed in (3, 5, 8, 13):  # one growth is too thin to show at this distance
        wardrobe.beard(farmer, "moustache", "white", length=.027, seed=seed)
    wardrobe.hat(farmer, "straw", push=.10)
    bunch = flora.clover(26)
    view = View(31.8, 4.)
    settled = float(meadow_height(-.47, .90))

    def pose(q: float) -> None:
        t = seconds * q
        garden.sway(t)
        call, offer, sniff = pulse(.045, .085, .13, .19, q), ease(.17, .31, q), ease(.28, .385, q)
        taken, settle, pet = ease(.415, .45, q), ease(.45, .56, q), ease(.485, .60, q)
        stroke = pet * sin((t - 8.2) * 2.7)
        turn, chew, eaten = pulse(.80, .88, 1.2, 1.3, q), ease(.45, .49, q), ease(.47, .70, q)
        cycle = t * 7.4
        cow.root.location = (-.47 + .03 * pet - .075 * (1 - sniff) + .012 * sin(t * .8), .90 + .065 * (1 - sniff), settled)
        cow.root.rotation_euler.z = -.80
        # The jaw travels in a sideways loop while the clover disappears.
        cow.pose(neck=(.10 * sin(t * .55) * (1 - sniff) + .20 * turn, .02 - .20 * call + .30 * sniff - .05 * settle + .012 * sin(t * 1.7)),
                 head=(.16 - .05 * sniff + .05 * stroke - .68 * turn, .16 - .33 * call + .06 * sniff - .10 * settle + .03 * sin(cycle) * chew),
                 jaw=.20 * call + .15 * pulse(.375, .41, .43, .455, q) + chew * (.045 + .045 * sin(cycle)), grind=chew * .085 * cos(cycle),
                 blink=max(pulse(.24, .248, .253, .262, q), pulse(.60, .66, .74, .79, q) * .62, pulse(.856, .863, .867, .876, q)),
                 ears=(.8 * pulse(.33, .345, .36, .38, q) + .35 * pet, .5 * pulse(.21, .225, .24, .27, q) + .9 * pulse(.845, .857, .866, .89, q) + .35 * pet),
                 tail=(.30 * sin(t * 1.6) + .35 * pulse(.52, .56, .60, .66, q) * sin(t * 5), .42 * sin(t * 1.6 - 1.)), breath=sin(t * 1.9),
                 bell=.24 * sin(t * 6.) * (pulse(.29, .33, .38, .47, q) + pulse(.80, .84, .89, .99, q) + .10), lift={"right fore": pulse(.565, .59, .59, .625, q)})
        lips, brow = cow.lips(), cow.brow()
        skull = (cow.root.matrix_basis @ cow.head.matrix_basis).to_3x3().normalized()

        farmer.reset()
        hip = seat + front * .02 + Vector((0, 0, .545))
        farmer.place(hip, heading, lean=-.06 + .10 * offer * (1 - .4 * pet))
        farmer.spine(bend=.10 + .06 * offer, twist=-.16 * offer)
        for side, x in (("L", 1), ("R", -1)):
            spot = hip + front * (.43 + .05 * (x < 0)) + left * x * .13
            spot.z = float(meadow_height(spot.x, spot.y))
            farmer.foot(side, spot, heading + x * .16, knee=hip + front * 2 + left * x * .30 + Vector((0, 0, .5)))
        farmer.breathe(t)
        lens = view.body.location
        gaze = (brow * .7 + lips * .3).lerp(Vector(lens), .92 * pulse(.86, .92, 1.2, 1.3, q))
        farmer.look(gaze + Vector((0, 0, .02 * sin(t * .9))), head=.62)
        farmer.neck(bend=.045 * pet * sin(t * 3.1), side=.05 * pet)
        farmer.face(blink=max(pulse(a, a + .007, a + .010, a + .019, q) for a in (.11, .30, .52, .71, .90)),
                    smile=.35 + .35 * pet + .15 * call, squint=.25 + .15 * pet, brow_up=.45 * pulse(.05, .09, .16, .24, q) + .25 * pulse(.36, .41, .47, .53, q))
        rest = hip + front * .33 + left * -.13 + Vector((0, 0, .115))
        # The clover is offered upright under the muzzle, its stems in the closed hand.
        lean = (lips - hip)
        lean.z = 0
        stem = (lean.normalized() * .42 + Vector((0, 0, .90))).normalized()
        before = (front * .55 + Vector((0, 0, .85))).normalized()
        axis = before.lerp(stem, offer).normalized()
        fist = (rest + Vector((0, 0, .055))).lerp(lips - stem * .165 + Vector((0, 0, -.010)), offer) + Vector((0, 0, .05 * sin(pi * offer)))
        farmer.grip("R", fist, axis, .007, palm=left * .9 + front * .3)
        out = skull @ Vector((.62, 0, .78))
        reach = skull @ Vector((-.30, -.90, .28))
        crown = brow + skull @ Vector((-.045 * stroke, .012, .036 * stroke)) + out * .016
        farmer.arm("R", crown - reach.normalized() * .082 + out * .022, palm=-out, fingers=reach, blend=pet)
        farmer.hand("R", "flat", ease(.445, .50, q))
        farmer.arm("L", hip + front * .29 + left * .15 + Vector((0, 0, .110)), palm=(0, 0, -1), fingers=front * .9 - left * .35)
        farmer.hand("L", "relaxed", .8)
        farmer.update()

        palm = lies(fist, axis, left)
        inward = skull @ Vector((-.80, .10, .58)).normalized()
        bite = lies(lips + inward * (.035 + .20 * eaten) - inward * .20, inward, Vector((0, 0, 1)))
        bunch.matrix_world = between(palm, bite, taken) @ Matrix.Diagonal((1 - .62 * eaten, 1 - .62 * eaten, 1, 1))
        bunch.hide_render = eaten > .985
        push = ease(0, .92, q)
        view.aim((-.42 + .52 * push, -4.75 + 1.20 * push, 1.62 - .14 * push), (.24 + .07 * push, .15, .93 + .08 * push), (.45, .1, 1.1), q, seconds)
        sea.pose(t)

    return pose


# ---------------------------------------------------------------- the lagoon

LAGOON = -.20      # still water level


def beach_height(x: Any, y: Any) -> Any:
    """Dry sand that slopes under the water near y = 8.4, a wide sandy shelf about 1 m deep, then the drop past the reef."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.maximum(0, y - 4.2 - .5 * np.sin(x * .13 + .6))
    shore = .16 - .085 * np.minimum(out, 13.) - .010 * np.clip(out - 13, 0, 85) - .12 * np.clip(out - 98, 0, 60)
    lumps = .035 * flora.fractal(x * .8, y * .8, 4, 3) + .016 * flora.noise(x * 3.1, y * 3.1, 8)
    bars = .16 * flora.fractal(x * .035, y * .11, 3, 5) * np.clip((out - 9) / 8, 0, 1)
    return shore + bars + lumps * np.clip((7.5 - y) / 3, 0, 1)


def _trodden() -> Callable[[Any, Any], Any]:
    """The beach round the palm: a trail to the man's seat, another from the water and what is left of older ones. Level where he sits."""
    rng = np.random.default_rng(4)
    trails = [footprints([(2.0, -.92), (1.05, -.46), (.50, -.28)], stride=.50, press=.034, seed=3),
              footprints([(-.45, 2.5), (-.36, 1.3), (-.52, .3), (-.92, -.9)], stride=.60, press=.030, seed=8)]
    for i in range(16):
        x, y, way = rng.uniform(-2.3, 2.3), rng.uniform(-1.9, 1.2), rng.uniform(0, 2 * pi)
        trails.append(footprints([(x, y), (x + 1.3 * cos(way), y + 1.3 * sin(way))], stride=.55, foot=.30, press=.013, seed=20 + i))

    def height(x: Any, y: Any) -> Any:
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        away = np.min([np.hypot(x - a, y - b) for a, b in ((0., .05), (.15, -.62), (-.17, -.42))], 0)
        loose = np.clip((away - .20) / .25, 0, 1) * np.clip((4.5 - y) / 2, 0, 1)
        hollows = .007 * flora.noise(x * 4.3, y * 4.3, 21) + .006 * flora.noise(x * 10.7, y * 10.7, 22) + .003 * flora.noise(x * 23., y * 23., 23)
        return beach_height(x, y) + loose * (hollows + sum(trail(x.ravel(), y.ravel()) for trail in trails).reshape(x.shape))

    return height


def lagoon() -> Pose:
    """A man wakes under a palm to birdsong and lends a butterfly his finger."""
    seconds = duration("aboeko")
    day = look.sky("trade", azimuth=atan2(-.42, -.68))
    look.grade(exposure=.38)
    look.lens()
    garden = flora.Garden(seed=12, wind=3.4, heading=2.6)
    # The scanned dry sand dips under the shore's own sand, which takes over where the wash can reach.
    trodden = _trodden()
    garden.ground((160, 160), lambda x, y: trodden(x, y) - .05 * np.clip((y - 6.2) / 1.2, 0, 1) - 3. * (y > 9.),
                  flora.surface("sand", value=.48, saturation=1.1), cells=200, focus=2., core=2.4)
    seat = Vector((0, .0, float(beach_height(0., 0.))))
    trunk = (-.03, .43, float(beach_height(-.03, .43)) - .04)
    garden.palm(trunk, 8.5, lean=1.9, turn=1.25, seed=5)
    garden.palm((1.75, 2.1, .05), 9.2, lean=1.4, turn=.2, seed=8)
    garden.palm((-4.4, 5.4, 0.), 7.6, lean=1.9, turn=2.4, seed=11)
    garden.palms(garden.spread((9, 8), (8, 5), 5), (7., 10.))
    garden.bush((1.55, 1.25, .12), .55, flower="hibiscus", value=1.25)
    garden.bush((-1.35, 1.6, .12), .62, .7, leaf="seagrape", flower=None, value=1.25)
    garden.bush((3.1, 2.6, .10), .9, 1.2, leaf="seagrape", flower=None, value=1.25)
    garden.scatter("fern", [(.75, .85), (-.62, .95), (2.2, 1.0)], size=(.6, .8))
    garden.plant("anthurium", (.95, .55, float(beach_height(.95, .55))), .62, which=1)
    garden.scatter("dune", garden.spread((0, 4.2), (14, 2.6), 46, patchy=.7, clear=[(-1.5, 4., 1.2)]), size=(.6, 1.1))
    garden.litter((0, .2), (6, 5), leaves=3., shells=1.8, stones=9., clear=[(0, -.5, .55)])
    garden.driftwood((-2.3, 2.7, .08), 1.7, turn=.4)
    garden.island((-210, 620, 0), 120, 42, seed=2, palms=60, veil=0)
    garden.island((330, 1350, 0), 300, 120, seed=5, palms=0, veil=0)
    for mat in list(bpy.data.materials):
        if mat.name.startswith("distant land"):
            add_haze(mat, 9000., (.175, .183, .230))  # the mean of this sky low over the water
    def depth(x: Any, y: Any) -> Any:
        return LAGOON - beach_height(x, y)

    def shore_sand(x: Any, y: Any) -> Any:
        return beach_height(x, y) - LAGOON - .05 * np.clip((7.2 - y) / 1.2, 0, 1)

    surf = Surf(depth, (-70, 4, 70, 60), height=.11, period=4.2, heading=-pi / 2 + .12, slope=.085)
    sea = distant_sea(3.4, -1.3, swell=.05, water=TROPICAL, depth=depth, level=LAGOON, effects=[surf], sun=day.sun, columns=560, rows=520)
    shore = Sand(shore_sand, surf, sea=sea, level=LAGOON, material=sand_material(dry=(.225, .185, .132), wet=(.158, .128, .088)))
    napper = people.person("arlo", label="Napper", eyes="green", hair=(.05, .028, .015))
    worn = wardrobe.dress(napper, ["shirt", "trousers"], colours={"shirt": {"main": "#6fa39d", "second": "#6fa39d"}, "trousers": "#cdbf9f"},
                   fabrics={"shirt": "linen", "trousers": "linen"}, tuck=True)
    _tuck(napper, worn["shirt"].obj)
    wardrobe.hair(napper, "messy", "dark", under=.74)
    wardrobe.hat(napper, "boater", push=.06)
    insect = butterfly(3)
    insect.root.scale = (1.7,) * 3  # .17 m across, a large blue morpho
    first, second = crab(1), crab(2)
    view = View(41.5, 3.5)

    def sand(x: float, y: float) -> float:
        return float(trodden(x, y))

    def act(q: float, offer: float) -> None:
        """The man's own part. `offer` raises the hand that the butterfly lands on."""
        t = seconds * q
        wake, listen = ease(.10, .165, q), pulse(.175, .245, .365, .425, q)
        delight = ease(.47, .54, q)
        tap = pulse(.55, .60, .92, .99, q) * max(0., sin(t * 2 * pi / 1.48))
        napper.reset()
        hip = Vector((0, .075, sand(0., .075) + .088))
        napper.place(hip, 0., lean=-.50 + .05 * wake)
        napper.spine(bend=.14 - .04 * wake + .008 * sin(t * 1.7), side=-.03 * listen)
        napper.foot("L", (.15, -.695, sand(.15, -.695) + .004), .22, pitch=-1.02 + .07 * tap, knee=(.24, -.3, 1.4))
        napper.foot("R", (-.17, -.40, sand(-.17, -.40)), -.16, pitch=-.24 * tap, knee=(-.26, -.35, 1.6))
        napper.breathe(t, rate=.22 + .04 * wake)
        glance = .9 * pulse(.145, .175, .20, .235, q) - .8 * pulse(.215, .25, .36, .40, q)
        ahead = Vector((1.6 * glance, -2.6, .95 - 1.15 * (1 - wake) + .25 * listen))
        napper.look(ahead.lerp(insect.root.location, ease(.30, .40, q)), head=.70)
        napper.neck(bend=.22 * (1 - wake), side=.10 * listen - .05 * delight * sin(t * 2.1) * (1 - ease(.80, .86, q)))
        napper.face(blink=max(1 - wake, *(pulse(a, a + .007, a + .010, a + .019, q) for a in (.20, .31, .50, .63, .77, .91))),
                    smile=.12 + .20 * wake + .45 * delight, squint=.10 + .2 * delight, brow_up=.5 * pulse(.18, .24, .33, .42, q) + .35 * pulse(.42, .47, .52, .60, q),
                    jaw=.12 * (1 - wake) + .08 * pulse(.44, .48, .50, .56, q))
        # The right hand hangs over the raised knee until it cups the ear.
        napper.arm("R", (-.165, -.155, hip.z + .435), palm=(.15, .35, -1), fingers=(.25, -.75, -.60), elbow=(-.55, .05, .35))
        napper.hand("R", "relaxed")
        napper.arm("L", (.215, -.145, hip.z + .115), palm=(-.1, .1, -1), fingers=(-.35, -1, -.15), elbow=(.60, .30, .30))
        napper.hand("L", "relaxed")
        napper.update()
        if listen or offer:
            if listen:
                skull = napper.matrix("head")
                ear = skull @ Vector((-.098, .034, 1.70))
                turn = skull.to_3x3()
                # The hand comes in from outside with the fingertips at the ear. A wrist right under the ear would sit behind the shoulder.
                napper.arm("R", ear + turn @ Vector((-.180, -.085, -.045)), palm=turn @ Vector((.55, -.80, -.15)), fingers=turn @ Vector((.72, .38, .58)),
                           elbow=napper.matrix("spine01") @ Vector((-.60, -.50, 1.10)), blend=listen)
                napper.hand("R", "flat", listen * .8)
            if offer:
                napper.arm("L", (.235, -.205, hip.z + .47 + .006 * sin(t * 1.7)), palm=(.10, .35, -1), fingers=(-.80, -.62, .16), elbow=(.62, .10, .28), blend=offer)
                napper.hand("L", "point", offer)
            napper.update()

    def fingertip() -> Vector:
        """The top of the pointing finger, a little behind the nail."""
        bone = "finger2-3.L"
        return napper.matrix(bone) @ napper.head[bone].lerp(napper.tail[bone], .35) + Vector((0, 0, .0085))

    act(.60, 1.)
    landing = fingertip()

    def pose(q: float) -> None:
        t = seconds * q
        garden.sway(t)
        arrive, leave = ease(.17, .47, q), ease(.80, 1.02, q)
        aloft = max(1 - arrive, leave)
        push = ease(.02, .62, q)
        spot = seat + Vector((-.35 + .15 * push, -(3.75 - .45 * push), 0))
        eye = Vector((spot.x, spot.y, seat.z + 1.32 - .22 * push))
        # It wanders in past the camera, settles on the finger, then leaves on the other side.
        stray = Vector((.22 * sin(q * 41), .15 * sin(q * 53), .12 * sin(q * 29 + 1))) * min(1., 6 * aloft) * aloft
        path = landing + Vector((.95, -1., .45)) * (1 - arrive) + Vector((-.95, -.75, .45)) * leave + stray
        rise = insect.fly(t) if aloft > .012 else 0.
        insect.root.location = path + Vector((0, 0, rise))
        offer = pulse(.355, .455, .835, .93, q)
        act(q, offer)
        if aloft <= .012:
            insect.rest(t)
            insect.root.location = fingertip()
        # Banked toward the camera, which else sees the brown wings edge-on and takes them for a bird.
        yaw = -2.05 - 1.7 * (1 - arrive) - .4 * leave + .5 * aloft * sin(q * 31)
        above = (Vector((0, 0, 1)) + (eye - insect.root.location).normalized() * (.4 + .8 * aloft)).normalized()
        wide = above.cross(Vector((cos(yaw), sin(yaw), 0))).normalized()
        insect.root.rotation_euler = Matrix((wide.cross(above), wide, above)).transposed().to_euler()
        # The crabs trade places at his feet, then raise their claws to the tune.
        off = ease(.90, 1.04, q)
        sway = .045 * sin(t * 2.1) * ease(.46, .50, q)
        cheer = pulse(.47, .53, .88, .93, q)
        for i, (creature, side) in enumerate(((first, -1), (second, 1))):
            start = 1.12 if side > 0 else 1.18
            come = .10 * pulse(.12, .16, 2., 3., q) + (.62 + .02 * i) * ease(.275 + .012 * i, .435 + .010 * i, q)

            def track(distance: float, side: int = side, start: float = start) -> tuple[Vector, float]:
                return Vector((side * (start - distance), -.56 + .06 * side + .04 * sin(distance * 5), 0)), -pi / 2 + side * .25
            beat = max(0., sin(t * 2 * pi / 1.48 + i * pi))
            creature.scuttle(track, come - .55 * off + sway, ground=sand, seconds=t + i * .7,
                             raised=(cheer * (.35 + .65 * beat), cheer * (1. - .65 * beat)), open_=(.2 + .6 * cheer * beat, .2 + .6 * cheer * (1 - beat)))
        view.aim(eye, (seat.x + .06, seat.y - .1, seat.z + .43 + .02 * push), seat + Vector((0, -.05, .6)), q, seconds)
        sea.pose(t)
        shore.pose(t)

    return pose


def setup(name: str) -> Pose:
    pose = {"aboeko": lagoon, "abfries": meadow, "abrente": porch}[name]()
    pose(0.)
    return pose
