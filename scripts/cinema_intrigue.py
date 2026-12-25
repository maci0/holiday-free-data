"""Two takes with the courier: the ribboned case left at door 18, and the whispered tip in the alley."""

from collections.abc import Callable
from math import ceil, cos, log2, pi, radians, sin, tau
from typing import Any

import bpy
import cinema_interiors as rooms
import cinema_look as look
import cinema_people as people
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_gear import suitcase
from cinema_people import ease, facing
from cinema_shots import count
from mathutils import Matrix, Vector
from wardrobe_cloth import cloth

Array = np.ndarray
Pose = Callable[[float], None]


def _hump(t: float, start: float, full: float, leave: float, end: float) -> float:
    """0 before start, 1 from full to leave, 0 after end."""
    return ease(t, start, full) * (1 - ease(t, leave, end))


def _strip(name: str, path: Array, across: Array, width: float, mat: bpy.types.Material, closed: bool = False,
           curl: float = 0.) -> bpy.types.Object:
    """A ribbon along `path` whose width runs along `across`, with its weave laid out in metres."""
    path, across = np.asarray(path, float), np.broadcast_to(np.asarray(across, float), np.shape(path)).copy()
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    ahead = np.roll(path, -1, 0) - np.roll(path, 1, 0) if closed else np.gradient(path, axis=0)
    out = np.cross(ahead, across)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    side = np.linspace(-.5, .5, 7)
    points = path[:, None] + across[:, None] * (side * width)[None, :, None] + out[:, None] * (curl * (4 * side**2 - .33))[None, :, None]
    run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
    uv = np.stack(np.broadcast_arrays(run[:, None], (side * width)[None]), -1).reshape(-1, 2)
    count = len(path)
    faces = [(i * 7 + j, i * 7 + j + 1, (i + 1) % count * 7 + j + 1, (i + 1) % count * 7 + j)
             for i in range(count if closed else count - 1) for j in range(6)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.reshape(-1, 3).tolist(), [], faces)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    layer = mesh.uv_layers.new(name="weave")
    layer.data.foreach_set("uv", uv[np.array(faces).ravel()].astype(np.float32).ravel())
    edge = np.tile(width * (.5 - np.abs(side)), count).astype(np.float32)
    mesh.attributes.new("seam", "FLOAT", "POINT").data.foreach_set("value", np.abs(edge - .003))
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    _scene().collection.objects.link(obj)
    wall: Any = obj.modifiers.new("Thickness", "SOLIDIFY")
    wall.thickness, wall.offset = .0009, 1
    smooth: Any = obj.modifiers.new("Smooth", "SUBSURF")
    smooth.levels, smooth.render_levels = 0, 1
    return obj


def _scene() -> bpy.types.Scene:
    scene = bpy.context.scene
    assert scene is not None
    return scene


def _courier() -> people.Person:
    """The same man in both takes: navy trench coat, grey fedora and brown lace-up shoes."""
    man = people.person("victor", eyes="hazel")
    wardrobe.dress(man, "trench", colours={"coat": {"main": "#232c3a", "second": "#232c3a", "button": "#17120e", "metal": "#8f7f5c"},
                                           "trousers": "#33363c", "shirtfront_tie": {"main": "#d9d8d2", "second": "#5e1f24"}})
    wardrobe.shoes(man, "lace", "#4a2816")
    wardrobe.hair(man, "side_part", "dark", under=.7)
    wardrobe.beard(man, "stubble", "dark")
    wardrobe.hat(man, "fedora", "#3b3d40", "#15161a", tilt=.05, push=-.03)
    return man


# The case -------------------------------------------------------------------------------------------------------


class _Case:
    """Oxblood case with its handle up, tied with a pink ribbon. The bow is on the side that faces -Y."""

    def __init__(self) -> None:
        self.root = rooms.empty("Ribboned case")
        parts = suitcase((.12, .013, .011), sticker=False)
        corners = []
        for obj in list(parts.objects):
            _scene().collection.objects.link(obj)
            obj.parent = self.root
            corners += [obj.matrix_basis @ Vector(c) for c in obj.bound_box]
        self.low = np.min(corners, 0)
        self.high = np.max(corners, 0)
        self.shell = self._shell([o for o in parts.objects if o.type == "MESH"])
        self._tie()

    def _shell(self, objects: list[bpy.types.Object]) -> tuple[float, float, float, float]:
        """Front, back, bottom and top of the body beside the handle, from the vertices where the ribbon runs."""
        near = []
        for obj in objects:
            points = np.empty(len(obj.data.vertices) * 3, np.float32)
            obj.data.vertices.foreach_get("co", points)
            m = np.array(obj.matrix_basis)
            near.append(points.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
        points = np.concatenate(near)
        middle = (self.low[0] + self.high[0]) / 2
        belt = points[np.abs(points[:, 0] - middle - .115) < .035]
        return float(belt[:, 1].min()), float(belt[:, 1].max()), float(belt[:, 2].min()), float(belt[:, 2].max())

    def _tie(self) -> None:
        pink = cloth("silk", "#cf6f8c")
        front, back, bottom, top = self.shell
        middle = float(self.low[0] + self.high[0]) / 2
        gap, wide = .0022, .038
        # The ribbon passes beside the handle, so the hand never holds it.
        x = middle + .115
        turn = np.linspace(0, tau, 96, endpoint=False)
        half_y, half_z = (back - front) / 2 + gap, (top - bottom) / 2 + gap
        ring = lambda a, b: np.stack((np.sign(np.cos(turn)) * np.abs(np.cos(turn))**.16 * a,
                                      np.sign(np.sin(turn)) * np.abs(np.sin(turn))**.16 * b), 1)
        loop = ring(half_y, half_z)
        around = np.stack((np.full(96, x), (front + back) / 2 + loop[:, 0], (bottom + top) / 2 + loop[:, 1]), 1)
        height = bottom + (top - bottom) * .56
        loop = ring(float(self.high[0] - self.low[0]) / 2 + gap, half_y)
        belt = np.stack((middle + loop[:, 0], (front + back) / 2 + loop[:, 1], np.full(96, height)), 1)
        parts = [_strip("Ribbon up", around, (1, 0, 0), wide, pink, True), _strip("Ribbon round", belt, (0, 0, 1), wide, pink, True)]
        knot = np.array((x, front - .008, height))
        s = np.linspace(0, 1, 40)
        for side in (1., -1.):
            # A loop leaves the knot high, bulges out and comes back low.
            bulge = np.sin(s * pi)**.75
            path = knot + np.stack((side * .088 * bulge * (1 - .10 * np.cos(s * tau)), -.012 * np.sin(s * pi) - .004,
                                    .030 * np.sin(s * tau) + .012 * bulge), 1)
            lean = np.stack((np.full(40, .25 * side), -np.ones(40), .55 * np.cos(s * pi)), 1)
            parts.append(_strip("Bow loop", path, lean, wide * .92, pink, curl=.0016))
            fall = np.linspace(0, 1, 26)
            tail = knot + np.stack((side * (.012 + .060 * fall**.8 + .006 * np.sin(fall * 7)), -.009 - .007 * np.sin(fall * 5 + side),
                                    -.150 * fall - .004), 1)
            twist = np.stack((np.cos(.5 * np.sin(fall * 4)), -.35 * np.sin(fall * 5 + side), np.full(26, .35 * side)), 1)
            parts.append(_strip("Bow tail", tail, twist, wide * .9, pink, curl=.0022))
        turn = np.linspace(0, tau, 24, endpoint=False)
        band = knot + np.stack((.013 * np.cos(turn), -.004 + .011 * np.sin(turn), 0 * turn), 1)
        parts.append(_strip("Bow knot", band, (0, 0, 1), .030, pink, True, curl=-.0025))
        for part in parts:
            part.parent = self.root

    @property
    def grip(self) -> Vector:
        """Middle of the handle's bar."""
        return Vector((float(self.low[0] + self.high[0]) / 2, (self.shell[0] + self.shell[1]) / 2, float(self.high[2]) - .013))

    def put(self, at: Vector, turn: float, sway: float = 0.) -> None:
        """Place the case with its handle at a world point, turned about Z and swinging about its handle."""
        self.root.matrix_basis = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(sway, 4, "Y") @ Matrix.Translation(-self.grip)


# Takes ----------------------------------------------------------------------------------------------------------


def _lift_top(exposure: float, stops: float) -> None:
    """Raise what is brighter than skin by up to `stops`: shirts, paper, wet highlights. Call it after grade().

    Works on the points of the curve that grade() lays out. The rise starts at a scene value of .35 and is full at .7.
    """
    scene = bpy.context.scene
    assert scene is not None
    mapping = scene.view_settings.curve_mapping
    before = 2**(exposure + look.GAIN)
    for point in mapping.curves[3].points:
        share = min(max(log2(max(point.location.x * before, 1e-6) / .35), 0.), 1.)
        point.location.y *= 2**(stops * share * share * (3 - 2 * share))
    # The table behind the curve covers this range.
    mapping.clip_max_y *= 2**stops
    mapping.update()


def _cut(name: str, q: float) -> float:
    """The moment halfway between two frames just before the first frame at or after q, so no open shutter sees both shots."""
    steps = count(name) - 1
    return (ceil(q * steps) - .5) / steps


def corridor() -> Pose:
    """14 s: a wary walk down the hotel corridor, the case set down at door 18, and the case alone."""
    seconds = 14.
    near, wide = _cut("spreng", .20), _cut("spreng", .68)
    door, stop, spot = 8., Vector((8.12, -.62, 0)), Vector((7.96, -1.14, 0))
    hall = rooms.corridor(13.2, doors=((3.9, ""), (door, ""), (11.4, "")), lamps=(1.7, 5.9, 9.8, 12.4), pictures=(2.55, 6.7, 10.2))
    # The first shot looks straight into this one.
    hall.lamps[0].dim(.4)
    # Plates large enough to read the number across the corridor.
    for x, number in ((3.9, "16"), (door, "18"), (11.4, "20")):
        plate = rooms.plaque("", size=.085, at=(x, -.001, 1.66))
        rooms.lettering(number, .085, rooms.lacquer((.80, .76, .64), rough=.25), parent=plate, at=(0, -.0050, 0), depth=.0014)
    rooms.daylight((7.2, -5.2, 2.7), (7.6, -.6, .9), (5.0, 1.6), 150., color=(1., .86, .70))
    look.grade(exposure=1.5, kelvin=4700)
    look.lens()
    cam = look.camera(50, fstop=2.8)
    man, case = _courier(), _Case()

    arrive = 6.62
    length = 8.35
    walk = people.march(lambda d: (stop.x - length + d, -.80 + .18 * ease(d, length - 1.2, length), facing(1, 0)), -1.55, length,
                        seconds=arrive + 1.55, width=.09)
    start = people.stance((stop.x - length, -.80, 0), facing(1, 0))
    turn = people.pivot(stop, arrive + .05, facing(1, 0), facing(-.12, -1))
    arrivals = [*walk, *turn]
    planted = people.settled(arrivals, start)
    # A heel rises .24 s before its first step, so this starts that long after he stands again.
    away = people.march(lambda d: (stop.x + d, -.62 - .16 * ease(d, 0, 1.6), facing(1, 0)), 10.14, 4.35, seconds=3.7, width=.09, first="L")

    down, rest, touch = 7.35, 8.61, 9.10
    handle = spot + Vector((0, 0, case.grip.z))

    def body(t: float) -> None:
        if t < 7.42:
            man.steps(t, arrivals, start, arms=.8)
        elif t > 9.9:
            man.steps(t, away, planted, arms=.9)
        else:
            depth = .84 * _hump(t, 7.42, 8.55, 9.18, 9.9)
            man.crouch(stop, facing(-.12, -1), depth)
            for side in "LR":
                at, heading = planted[side]
                man.foot(side, at, heading, pitch=.34 * ease(depth, .55, .84) if side == "R" else 0.)

    def pose(q: float) -> None:
        t = q * seconds
        man.reset()
        body(t)
        carrying = t < rest
        lower = ease(t, down, rest)
        if t < 7.42:
            man.carry("R", radius=.012, swing=.06 * sin(tau * t / 1.0), out=.29)
        if 6.5 < t < 9.75:
            # While he turns the hand takes the case out in front of the coat, then sets it down, lets go, and pats the lid twice.
            lift = .055 * ease(t, rest, rest + .22) + .035 * (abs(sin(pi * (t - touch + .02) / .24)) if touch - .02 < t < touch + .46 else 0.)
            lift += .30 * ease(t, 9.55, 9.85)
            hang = stop + Vector((-.25, -.37, .94))
            hand = hang.lerp(handle + Vector((0, 0, .075)), lower) + Vector((0, 0, lift))
            man.arm("R", wrist=hand + Vector((0, .055, .02)), palm=(0, .25 * (1 - lower), -1), fingers=(.05, -1, -.35),
                    elbow=stop + Vector((-.55, .02, .62)), blend=ease(t, 6.5, 7.1) * (1 - ease(t, 9.45, 9.75)))
            closed = 1 - ease(t, rest + .02, rest + .20)
            man.hand("R", "fist", .82 * closed)
        if 7.3 < t < 9.9:
            man.arm("L", wrist=stop + Vector((.20, -.30, .56)), palm=(0, .2, -1), fingers=(-.2, -1, -.2), blend=.9 * _hump(t, 7.7, 8.4, 9.2, 9.7))
        # He checks over the shoulder while walking, both ways when he turns, and the case before he leaves.
        ahead = man.height * .93
        x = man._place.translation.x
        front = Vector((x + 4, -.8, ahead))
        shifty = _hump(t, .75, 1.05, 1.75, 2.05)
        side_eye = _hump(t, 2.95, 3.3, 4.3, 4.7)
        aim = front.lerp(Vector((x + 1.2, -3.2, ahead)), shifty).lerp(Vector((x + 1.0, 1.4, ahead)), .7 * side_eye)
        if t > 6.7:
            left_right = Vector((stop.x + 3.2 * sin(tau * (t - 6.9) / 1.9), -2.2, 1.45))
            aim = aim.lerp(left_right, ease(t, 6.7, 7.05)).lerp(spot + Vector((0, 0, .35)), _hump(t, 7.75, 8.1, 8.85, 9.05))
            aim = aim.lerp(Vector((stop.x + 6, -1.0, 1.5)), ease(t, 9.35, 9.9))
        # The neck takes the wide turns: past about 20 degrees an eye shows little but white.
        man.look(aim, head=.80)
        man.face(squint=.25, press=.25, brow_down=.18, blink=people.blinks(t, seed=5), smile_l=.35 * _hump(t, 8.9, 9.2, 9.7, 10.))
        man.breathe(t, depth=.7)
        man.update()

        held = man.held("R", .012)
        bar = held.to_3x3() @ Vector((0, 1, 0))
        # He turns to the camera but keeps the bow in front, so the case no longer follows the hand from here.
        yaw = np.arctan2(bar.y, bar.x) * (1 - ease(t, 6.6, 7.2))
        sway = .05 * sin(tau * t / 1.0 + .7) * (1 - ease(t, arrive - .4, arrive + .5))
        at = held.translation.lerp(handle, ease(t, rest - .16, rest)) if carrying else handle
        case.put(at, float(yaw), sway)

        here = man.point("head")
        # The first shot looks into the wall lamp, the last one down at dark leather.
        look.grade(exposure=.95 if q < near else 1.5 if q < wide else 1.9, kelvin=4700)
        if q < near:
            drift = look.shake(q, seconds, .5, seed=3)
            look.aim(cam, Vector((here.x + 1.22, -2.02, 1.66)) + drift, (here.x + .03, here.y, here.z + .035), focus=here + Vector((.09, -.07, .05)), focal=62)
        elif q < wide:
            k = ease(q, .20, .60)
            x = here.x * .72 + stop.x * .28 if t < arrive else here.x * (.72 + .28 * ease(t, arrive, 9.)) + stop.x * (.28 - .28 * ease(t, arrive, 9.))
            low = _hump(t, 7.4, 8.6, 9.4, 9.9)
            look.aim(cam, (x - 1.15 + .95 * k, -3.95 + .45 * k, 1.42 - .36 * low), (x - .02 * k, -.72, 1.13 - .30 * low),
                     focus=here + Vector((0, -.1, -.2)), focal=30 + 2 * k)
        else:
            k = (q - .68) / .32
            k = k * k * (3 - 2 * k)
            look.aim(cam, (spot.x + .92 - .50 * k, spot.y - 1.55 + .42 * k, .72 - .26 * k), (spot.x + .02, spot.y, .27 - .01 * k),
                     focus=(spot.x + .05, spot.y - .09, .28), focal=46 + 8 * k)

    return pose


def _pad() -> tuple[Any, Any]:
    """A spiral reporter's pad, 100 by 160 mm, and a flip page. Origin in the middle of the back, writing side +Z, spiral at +Y."""
    root = rooms.empty("Reporter's pad")
    build = rooms.Build()
    build.box((0, 0, .0012), (.100, .160, .0024), rooms.lacquer((.05, .012, .012), rough=.6), bevel=.001)
    build.done("Pad cover", root)
    rng = np.random.default_rng(4)
    height, width = 1024, 640
    page = np.ones((height, width, 3), np.float32) * (.78, .755, .68)
    for row in range(16):
        base = 80 + row * 56
        page[base:base + 2] = (.42, .52, .62)
        if row < 3:
            continue
        # Shorthand: joined hooks and loops on every line, never letters.
        x, y = 40., 0.
        while x < width - 60 - 200 * (row % 5 == 0):
            size, bend = rng.uniform(9, 24), rng.uniform(-1.2, 1.2)
            for k in np.linspace(0, 1, 60):
                px, py = int(x + size * 1.4 * k), int(base + 14 + y + size * .7 * sin(k * pi * (1 + abs(bend))) * np.sign(bend))
                page[max(0, py - 1):py + 1, max(0, px - 1):px + 1] = (.10, .10, .12)
            x += size * 1.4 + (rng.uniform(12, 26) if rng.random() < .4 else 0)
    image = rooms.raster("Shorthand", page, data=False)
    paper = rooms.Shader("Pad page")
    paper.shade(Base_Color=paper.picture(image, paper.add("TexCoord", out="UV")), Roughness=.75)
    paper.mat.node_tree.nodes.active = None

    def sheet(name: str, z: float) -> Any:
        across, along = 9, 25
        u, v = np.meshgrid(np.linspace(0, 1, across), np.linspace(0, 1, along))
        points = np.stack(((u - .5) * .096, (v - .5) * .152 - .001, np.full(u.shape, z)), -1).reshape(-1, 3)
        faces = [(i * across + j, i * across + j + 1, (i + 1) * across + j + 1, (i + 1) * across + j) for i in range(along - 1) for j in range(across - 1)]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points.tolist(), [], faces)
        mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        mesh.uv_layers.new().data.foreach_set("uv", np.stack((u, v), -1).reshape(-1, 2)[np.array(faces).ravel()].astype(np.float32).ravel())
        mesh.materials.append(paper.mat)
        obj = bpy.data.objects.new(name, mesh)
        _scene().collection.objects.link(obj)
        obj.parent = root
        return obj

    block = rooms.Build()
    block.box((0, -.001, .0055), (.096, .152, .0062), rooms.paper((.76, .74, .67)), bevel=.0004)
    for i in range(15):
        x = (i - 7) * .0062
        block.tube([(x, .076 + .0052 * cos(a), .0050 + .0062 * sin(a)) for a in np.linspace(-.6, 5.4, 15)], .0007, rooms.steel(), sides=6)
    block.done("Pad block", root)
    sheet("Pad page", .0088)
    return root, sheet("Flip page", .0091)


def _pencil() -> Any:
    """Tip at the origin, pointing down; the shaft runs up +Z."""
    root = rooms.empty("Pencil")
    build = rooms.Build()
    build.lathe((0, 0, 0), [(.0002, 0), (.0008, .003)], rooms.lacquer((.03, .03, .035), rough=.5), segments=12)
    build.lathe((0, 0, 0), [(.0008, .003), (.0036, .019)], rooms.lacquer((.55, .36, .19), rough=.7, name="Cedar"), segments=12)
    build.lathe((0, 0, 0), [(.0036, .019), (.0037, .140)], rooms.lacquer((.62, .33, .03), rough=.28), segments=6)
    build.lathe((0, 0, 0), [(.0039, .140), (.0039, .150), (.0034, .151), (.0034, .158), (0, .159)], rooms.brass(), segments=16)
    build.done("Pencil shaft", root)
    return root


def _alley() -> None:
    """A brick passage behind a hotel: old door, wall lamp, down pipe, a stack of crates and worn paving."""
    brick = look.surface("brick", tint=(.195, .115, .089), keep=.68, grime=(0., .55, .7), soil=(.30, .25, .20))
    stone = look.surface("sandstone", bevel=.006, grime=(0., .3, .6))
    build = rooms.Build()
    build.box((-1.6, .62, 1.75), (4.86, .24, 3.5), brick, bevel=0.)
    build.box((3.70, .62, 1.75), (3.60, .24, 3.5), brick, bevel=0.)
    build.box((1.365, .62, 2.86), (1.08, .24, 1.28), brick, bevel=0.)
    build.box((0, .60, 3.56), (12., .36, .10), stone, bevel=.012)
    build.box((-1.68, .485, .17), (4.72, .05, .34), stone, bevel=.008)
    build.box((3.72, .485, .17), (3.52, .05, .34), stone, bevel=.008)
    build.box((1.365, .56, 2.27), (1.30, .34, .16), stone, bevel=.010)
    build.box((1.365, .44, .035), (1.24, .46, .11), stone, bevel=.012)
    build.box((-5.4, -2.0, 1.75), (.24, 6., 3.5), brick, bevel=0.)
    build.box((5.6, -2.0, 1.75), (.24, 6., 3.5), look.surface("stucco", tint=(.62, .55, .42), grime=(0., .5, .6)), bevel=0.)
    build.box((0, -3., -.05), (11.5, 7.4, .10), look.surface("flagstone", grime=(0., .3, .4)), bevel=0.)
    iron = look.paint((.055, .065, .060), rough=.5, chips=.4)
    build.tube([(-1.62, .42, 3.5), (-1.62, .42, .30), (-1.62, .38, .17), (-1.62, .27, .11)], .042, iron, sides=18)
    for z in (.62, 1.72, 2.82):
        build.tube([(-1.62, .42, z - .022), (-1.62, .42, z + .022)], .050, iron, sides=18)
    build.done("Alley")
    planks = look.surface("painted_planks", tint=(.10, .16, .15), grime=(0., .4, .5))
    door = rooms.Build()
    for i in range(6):
        door.box((.955 + .1645 * i, .60, 1.12), (.160, .045, 2.12), planks, bevel=.004)
    for z in (.45, 1.75):
        door.box((1.365, .570, z), (.96, .022, .050), rooms.steel(age=.8), bevel=.003)
    door.tube([(1.02, .57, 1.02), (1.02, .520, 1.03), (1.02, .515, 1.10), (1.02, .520, 1.17), (1.02, .57, 1.18)], .008, rooms.steel(age=.7), sides=10)
    door.done("Alley door")
    rooms.sconce((.42, .50, 2.02), watts=5.)
    wood = look.surface("planks", tint=(.33, .24, .15), bevel=.003)
    crates = rooms.Build()
    for at, size, turn in (((-2.42, .16, 0), (.62, .42, .34), .06), ((-2.48, .18, .345), (.58, .40, .30), -.09), ((-3.18, .10, 0), (.56, .44, .32), .22)):
        spin = Matrix.Rotation(turn, 3, "Z")
        for z in np.linspace(.045, size[2] - .045, 3):
            for sign in (-1, 1):
                for centre, plank in (((0, sign * size[1] / 2, z), (size[0], .012, .078)), ((sign * size[0] / 2, 0, z), (.012, size[1], .078))):
                    crates.box(Vector(at) + spin @ Vector(centre), plank, wood, bevel=.002, turn=spin)
        for sx in (-1, 1):
            for sy in (-1, 1):
                crates.box(Vector(at) + spin @ Vector((sx * (size[0] / 2 - .02), sy * (size[1] / 2 - .02), size[2] / 2)), (.03, .03, size[2]), wood, bevel=.002, turn=spin)
        crates.box(Vector(at) + spin @ Vector((0, 0, .03)), (size[0] - .02, size[1] - .02, .012), wood, bevel=.001, turn=spin)
    crates.done("Crates")


def alley() -> Pose:
    """18 s: the courier whispers behind his hand, the reporter writes it down, and both notice the camera."""
    seconds = 18.
    cut = _cut("tuschel", .56)
    _alley()
    look.sky("overcast", azimuth=radians(-120), strength=.38)
    # Open shade: a wide key from the side shapes both faces, a weak cool one opposite holds the wall and the left man near its level.
    rooms.daylight((3.9, -1.2, 3.7), (0, 0, 1.4), (4.5, 3.2), 215., color=(1., .94, .86))
    rooms.daylight((-2.8, -2.4, 2.2), (0, 0, 1.4), (3.0, 2.5), 72., color=(.90, .95, 1.))
    look.grade(exposure=1.)
    _lift_top(1., .5)
    look.lens()
    cam = look.camera(50, fstop=3.2)
    man = _courier()
    reporter = people.person("leon", eyes="brown", tone=.50)
    wardrobe.dress(reporter, ["shirtfront_tie", "trousers", "jacket"],
                   colours={"shirtfront_tie": {"main": "#f0ece0", "second": "#4a5a3a"}, "trousers": "#6d6250",
                            "jacket": {"main": "#7a6a50", "second": "#7a6a50", "button": "#3a2616"}}, fabrics={"jacket": "tweed"})
    wardrobe.shoes(reporter, "derby", "#2c1a10")
    wardrobe.hair(reporter, "messy", "sandy", seed=8)
    wardrobe.glasses(reporter, "horn")
    pad, flip = _pad()
    pencil = _pencil()
    page = np.array([v.co[:] for v in flip.data.vertices], float)

    left, right = Vector((-.36, .02, 0)), Vector((.40, .06, 0))
    writing = ((7.20, 8.93), (11.52, 13.48))

    def pose(q: float) -> None:
        # Both look into the lens at the end, so its place comes before their poses.
        k = ease(q / .56) if q < cut else (q - .56) / .44
        lens_at = Vector((.10 - .38 * k, -3.15 + .62 * k, 1.56 - .02 * k) if q < cut else (-.98 + .42 * k, -2.45 - .30 * k, 1.50 + .05 * k))
        t = q * seconds
        lean = _hump(t, 1.7, 2.7, 9.2, 10.4) + .55 * _hump(t, 10.6, 11.2, 12.4, 13.2)
        shield = _hump(t, 1.75, 2.6, 8.6, 9.7) + .9 * _hump(t, 10.5, 11.1, 12.3, 13.0)
        check = _hump(t, .25, .55, 1.15, 1.6)
        caught = ease(t, 13.7, 14.35)
        jot = sum(_hump(t, a - .5, a, b, b + .5) for a, b in writing)
        turn_page = ease(t, 9.36, 10.0)

        man.reset()
        man.stand(left, facing(1, -.28), width=.20, shift=.4 * sin(t * .5) - .3 * lean)
        man.spine(bend=.05 + .14 * lean, side=-.04 * lean, twist=.05 * lean)
        ear = Vector((right.x - .10, right.y - .06, 1.63))
        mouth = man.head["head"].z
        # The hand on the camera's side cups the words, a palm's width from the mouth.
        cup = Vector((left.x + .23 + .05 * lean, left.y - .135, mouth + .02))
        man.arm("R", wrist=cup + Vector((-.055, -.035, -.255)), palm=(.35, 1, .1), fingers=(.42, .10, 1), elbow=left + Vector((.10, -.46, 1.02)), blend=shield)
        man.hand("R", "flat", .8 * shield, spread=-.35)
        man.hang("L", swing=.05, out=.12, bend=.35)
        over = Vector((left.x - 2.4 * cos(t * 2.2), -2.6, 1.6))
        aim = ear.lerp(over, check).lerp(lens_at, caught)
        aim = aim.lerp(ear + Vector((0, -1.0, .1)), .5 * _hump(t, 5.6, 5.85, 6.3, 6.6))
        man.look(aim, head=.80)
        words = (2.9, "der koffer steht vor zimmer achtzehn"), (5.35, "niemand hat etwas gesehen"), (10.95, "und sag keinem ein wort")
        for start, text in words:
            man.say(text, t, start, pace=15.5, amount=.65)
        man.face(squint=.22 + .1 * lean, brow_down=.12, blink=people.blinks(t, seed=11), brow_up=.45 * _hump(t, 13.9, 14.3, 15.4, 16.2), press=.4 * caught,
                 wide=.35 * _hump(t, 13.8, 14.1, 15., 15.8))
        man.breathe(t)
        man.update()

        reporter.reset()
        reporter.stand(right, facing(-1, -.34), width=.21, shift=-.35 + .1 * sin(t * .43 + 1))
        listen = _hump(t, 2.0, 2.9, 6.6, 7.2) + .6 * _hump(t, 10.4, 11.0, 11.4, 11.7)
        reporter.spine(bend=.06 + .05 * jot + .04 * listen, side=.07 * listen)
        away = ease(t, 14.45, 15.1)
        # The pad rests in the left hand, turned to the writer and a little to the camera.
        base = right + Vector((-.25, -.17, reporter.height * .672 + .03 * jot - .07 * away))
        reporter.arm("L", wrist=base + Vector((.085, -.045, -.045)), palm=(-.18, .10, 1), fingers=(-1, .35, .10), elbow=right + Vector((.06, -.36, .98)))
        reporter.hand("L", "relaxed", 1.)
        for start, stop in writing:
            if start - .6 < t < stop + .6:
                line = (t - start) / (stop - start)
                break
        else:
            line = 0.
        stroke = Vector((.0022 * sin(t * 41), .0035 * sin(t * 33 + 1.), 0)) * jot
        # The pen runs along a row and swings back to the next one in the last fifth of its time.
        row, along = divmod(max(0., min(.9999, line)) * 3, 1)
        back = ease(along, .8, 1.)
        reach = Vector((.030 - .055 * along / .8 if along < .8 else -.025 + .055 * back, .020 - .018 * min(2., row + back), 0))
        reporter.update()
        palm = reporter.palm("L")
        flat = _level(palm.translation + Vector((-.012, .010, .014)), Vector((.80, .60, 0)), Vector((-.24, .10, 1)))
        pad.matrix_basis = flat
        tip = flat @ (reach + stroke + Vector((0, 0, .0095)))
        rested = tip + Vector((.055, .045, .055))
        wide = tip.lerp(rested, 1 - jot) + Vector((-.02, .02, .05)) * _hump(t, 9.2, 9.5, 9.95, 10.2)
        shaft = Vector((.42, .30, .86)).normalized()
        pinch = wide + shaft * .034
        reporter.arm("R", wrist=pinch + Vector((.085, .075, .010)), palm=(-.45, -.35, -.75), fingers=(-.80, -.42, -.32),
                     elbow=right + Vector((.16, .40, 1.02)))
        reporter.hand("R", "pinch", .95)
        reporter.look((Vector(man.point("head")) + Vector((.05, -.05, .04))).lerp(Vector(tip).lerp(flat @ Vector((0, 0, .01)), .6), min(1., jot + .7 * _hump(t, 9.1, 9.4, 10.1, 10.4))).lerp(lens_at, ease(t, 14.55, 15.05)),
                      head=.75)
        reporter.face(brow_up=.30 * listen + .5 * _hump(t, 14.6, 14.9, 16.2, 17.), blink=people.blinks(t, seed=23), smile=.22 * _hump(t, 6.2, 6.7, 9.2, 10.),
                      jaw=.10 * _hump(t, 4.8, 5.1, 5.6, 6.), wide=.4 * _hump(t, 14.6, 14.9, 15.8, 16.6))
        reporter.breathe(t + 1.3)
        reporter.update()
        hold = reporter.palm("R")
        fingers = hold.to_3x3()
        nib = hold.translation + fingers @ Vector((.082, .030, .012)) - shaft * .034
        nib = nib.lerp(wide, jot)
        pencil.matrix_basis = Matrix.Translation(nib) @ shaft.to_track_quat("Z", "Y").to_matrix().to_4x4()
        _turn_page(flip, page, turn_page)

        if q < cut:
            look.aim(cam, lens_at, (.02 - .02 * k, 0, 1.36 + .04 * k), focus=man.point("head") + Vector((.05, -.08, .05)), focal=50 + 4 * k)
        else:
            look.aim(cam, lens_at, (.08 - .04 * k, 0, 1.36), focus=man.point("head").lerp(reporter.point("head"), .35 * (1 - caught)) + Vector((0, -.08, .05)),
                     focal=50)

    return pose


def _level(origin: Vector, up: Vector, normal: Vector) -> Matrix:
    """A frame at `origin` with Z along `normal` and Y as near `up` as that allows."""
    z = normal.normalized()
    y = (up - z * up.dot(z)).normalized()
    frame = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    frame.translation = origin
    return frame


def _turn_page(obj: Any, rest: Array, k: float) -> None:
    """Lift the top sheet over the spiral. k runs from 0, flat, to 1, folded to the back."""
    along = .076 - rest[:, 1]
    bend = k * pi * .985
    # The free end trails, so the sheet curls while it moves.
    angle = bend - 1.1 * sin(pi * k) * (along / .152)**1.5
    lift = rest[:, 2] + .001
    moved = np.stack((rest[:, 0], .076 - along * np.cos(angle) + .004 * np.sin(bend), lift + along * np.sin(angle) - .012 * k), 1)
    obj.data.vertices.foreach_set("co", moved.astype(np.float32).ravel())
    obj.data.update()


def setup(name: str) -> Pose:
    return {"spreng": corridor, "tuschel": alley}[name]()
