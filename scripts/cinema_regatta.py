"""Windsurfers: a championship heat inside the reef, and three riders who leave for the horizon.

Riders sail toward +x with the wind over their starboard side, so they hang out toward the camera. How each board
rides the water is worked out once in setup() and read back by time, so frames may render in any order.
"""

from collections.abc import Callable, Generator, Iterator, Sequence
from contextlib import contextmanager
from itertools import pairwise
from math import atan2, pi, radians, sin, tau
from random import Random

import bpy
import cinema_people as people
import numpy as np
from cinema_boats import sailboard
from cinema_buildings import bungalow, pier
from cinema_craft import Array, Part, cloth, foil, lacquer
from cinema_flora import Garden
from cinema_look import aim, budget, camera, grade, lens, paint, shake, sky
from cinema_shapes import place
from cinema_shore import (
    TROPICAL,
    Sea,
    Spray,
    Surf,
    Wake,
    Water,
    add_haze,
    grain,
    open_sea,
    placed,
    smooth,
)
from cinema_wardrobe import dress, hair
from mathutils import Matrix, Vector
from wardrobe_props import harness

Course = Callable[[Array], tuple[Array, Array]]
LEAD_IN = 1.3  # Seconds of riding before the shot, so spray is already in the air.
STEP = .02
WIND = (2.6, 6.8, 0.)


def _wobble(t: Array | float, seed: float, rate: float = 1.) -> Array:
    """Slow uneven motion between about -1 and 1."""
    t = np.asarray(t, float) * rate
    return (.5 * np.sin(1.9 * t + seed * 2.1) + .3 * np.sin(3.3 * t + seed * 4.7) + .2 * np.sin(5.9 * t + seed * 1.3))


def _soften(values: Array, seconds: float) -> Array:
    """Gaussian average over time along the first axis."""
    reach = int(3 * seconds / STEP)
    weight = np.exp(-.5 * (np.arange(-reach, reach + 1) * STEP / seconds)**2)
    padded = np.pad(values, ((reach, reach), (0, 0)), mode="edge")
    return np.stack([np.convolve(column, weight / weight.sum(), "valid") for column in padded.T], -1)


class Racer:
    """A sailor with a board and rig on one course, and the wake and spray they make."""

    def __init__(self, name: str, colors: tuple[str, str], course: Course, *, style: tuple[str, str], suit: str,
                 seed: int, spray: float = 4500., near: bool = True) -> None:
        self.course, self.seed = course, seed
        self.board = sailboard(colors)
        self.sailor = people.person(name, label=f"Racer {name}", detail=1, far=not near)
        dress(self.sailor, "shorty", colours={"shorty": {"main": "#15181c", "second": suit}}, wet=.7, cheap=not near)
        if near:
            harness(self.sailor, trim=suit)
        # Full hair is up to 830,000 points and half a gigabyte, for heads of forty pixels.
        hair(self.sailor, *style, cheap=not near, strands=.3 if near else .45)
        self.wake = Wake(self.trail, width=.46, rise=.07, life=4.5, start=-LEAD_IN - 4, seed=seed)
        self.spray = Spray(self._drops, rate=spray, life=.95, size=(.0032, .015), wind=WIND, seed=seed,
                           name=f"Spray {name}")
        self.times = np.zeros(1)
        self.ride = np.zeros((1, 5))

    def trail(self, seconds: float) -> tuple[float, float]:
        """The place where the hull leaves the water, a little behind the centre of the board."""
        x, y = self.course(np.array([seconds - .05]))
        return float(x[0]), float(y[0])

    def state(self, t: Array) -> tuple[Array, Array, Array, Array]:
        """x, y, heading and speed."""
        x, y = self.course(t)
        ax, ay = self.course(t + .02)
        return x, y, np.arctan2(ay - y, ax - x), np.hypot(ax - x, ay - y) / .02

    def rides(self, t: Array) -> Array:
        """Board height, pitch, heel, body height and slam at any time."""
        return np.stack([np.interp(t, self.times, column) for column in self.ride.T], -1)

    def _drops(self, times: Array, dice: Array) -> tuple[Array, Array]:
        """Sheets peel off both rails where the planing hull meets the water, and the fin throws a tail."""
        x, y, heading, speed = self.state(times)
        height, pitch, _, _, slam = self.rides(times).T
        force = .50 + .22 * _wobble(times, self.seed, 1.7) + .75 * slam
        rail = dice[:, 0] < .80
        side = np.where(dice[:, 0] < .46, 1., -1.)
        along = np.where(rail, .05 - 1.15 * dice[:, 1], -1.38)
        across = np.where(rail, side * (.25 + .05 * dice[:, 2]), .30 * (dice[:, 2] - .5))
        ahead = speed * np.where(rail, .18 + .42 * dice[:, 3], .06 + .26 * dice[:, 3])
        out = np.where(rail, side * (.7 + 3.6 * dice[:, 4]**1.6) * force, 1.5 * (dice[:, 4] - .5))
        up = np.where(rail, .4 + 3.1 * dice[:, 5]**1.4 * force, .8 + 3.4 * dice[:, 5] * force)
        c, s = np.cos(heading), np.sin(heading)
        start = np.stack((x + c * along - s * across, y + s * along + c * across, height + along * np.sin(pitch) + .02), -1)
        return start, np.stack((c * ahead - s * out, s * ahead + c * out, up), -1)

    def pose(self, seconds: float) -> None:
        at = np.array([seconds])
        x, y, heading, _ = (float(v[0]) for v in self.state(at))
        height, pitch, heel, body, slam = self.rides(at)[0]
        turn = Matrix.Rotation(heading, 4, "Z")
        board = Matrix.Translation((x, y, height)) @ turn @ Matrix.Rotation(-pitch, 4, "Y") @ Matrix.Rotation(heel, 4, "X")
        # The knees take up what the hull does, so the body follows a calmer path.
        calm = Matrix.Translation((x, y, body)) @ turn
        gust = float(_wobble(seconds, self.seed + .4, .8))
        pump = float(_wobble(seconds, self.seed + 2.3, 1.3))
        self.board.root.matrix_basis = board
        self.board.pose(rake=.10 + .03 * pump, lean=.20 + .06 * gust, sheet=-.27 - .05 * gust, camber=1., flutter=.12 + .1 * slam,
                        seconds=seconds + self.seed)
        w = self.sailor
        w.reset()
        face = turn.to_3x3() @ Vector((.42, 1, 0))
        # The shoulders hang square to the hands on the boom, which puts the hips over the back half of the board.
        w.place(calm @ Vector((-.80 + .03 * pump, -.69 - .06 * gust, .85 - .04 * gust - .05 * slam)),
                heading=people.facing(face.x, face.y), lean=-.36 - .10 * gust)
        for side, strap, toes, knee in (("R", 1, (.80, .60, 0), (-.30, -.15, .75)), ("L", 3, (.80, .60, 0), (-.85, -.05, .70))):
            # The strap crosses the ball of the foot, eleven centimetres ahead of the ankle.
            sole = self.board.straps[strap].matrix_basis.translation - .11 * Vector(toes)
            point = board.to_3x3() @ Vector(toes)
            w.foot(side, board @ sole, people.facing(point.x, point.y), knee=board @ Vector(knee), up=board.col[2].to_3d())
        for side, name in (("R", "front_starboard"), ("L", "back_starboard")):
            hold = placed(self.board.grips[name])
            point = hold.translation
            w.grip(side, point, axis=hold.col[1].to_3d(), radius=.016, palm=hold.col[2].to_3d(),
                   elbow=point + turn.to_3x3() @ Vector((.05 if side == "R" else -.10, -.35, -.55)))
        w.spine(bend=.10 + .03 * pump, twist=-.12)
        w.look(board @ Vector((14, -.6 + 1.2 * pump, 1.2)), head=.8)
        w.face(squint=.45, smile=.12 + .1 * gust, blink=people.blinks(seconds, self.seed))
        w.breathe(seconds, rate=.5)
        w.update()
        self.spray.pose(seconds)


def _launch(racers: Sequence[Racer], sea: Sea, seconds: float) -> None:
    """Work out how each hull rides the waves, from the water under its bow, tail and rails."""
    coarse = np.arange(-LEAD_IN, seconds + .3, .08)
    under = np.array(((-1.15, 0), (-.45, 0), (.55, 0), (-.6, .30), (-.6, -.30)))
    others = [effect for effect in sea.effects if not isinstance(effect, Wake)]
    found = np.zeros((len(coarse), len(racers), len(under)))
    for k, t in enumerate(coarse):
        spots = []
        for racer in racers:
            x, y, heading, _ = racer.state(np.array([t]))
            c, s = np.cos(heading), np.sin(heading)
            spots.append(np.stack((x + c * under[:, 0] - s * under[:, 1], y + s * under[:, 0] + c * under[:, 1]), -1))
        flat = np.concatenate(spots)
        found[k] = sea.heights(flat[:, 0], flat[:, 1], float(t), 1.1, others).reshape(len(racers), len(under))
    times = np.arange(coarse[0], coarse[-1], STEP)
    for i, racer in enumerate(racers):
        level = np.stack([np.interp(times, coarse, found[:, i, j]) for j in range(len(under))], -1)
        hull = _soften(level, .09)
        height = hull[:, :2].mean(1) + .005
        pitch = np.arctan((hull[:, 2] - hull[:, 0]) / 1.7) * .75 + .042 + .012 * _wobble(times, racer.seed, 3.1)
        heel = np.arctan((hull[:, 3] - hull[:, 4]) / .6) * .5 + .03 * _wobble(times, racer.seed + 5, 1.4)
        body = _soften(level[:, :2].mean(1, keepdims=True), .32)[:, 0] + .005
        push = np.gradient(np.gradient(height, STEP), STEP)
        slam = _soften(np.clip(push / 9, 0, 1)[:, None], .05)[:, 0]
        racer.times, racer.ride = times, np.stack((height, pitch, heel, body, slam), -1)


# ---------------------------------------------------------------- race course and shore

class Bunting:
    """Pennants on lines, blown by the wind and written as one mesh."""

    def __init__(self, name: str, corners: Array, colors: Sequence[str | tuple[float, float, float]], *, cells: int = 7) -> None:
        """corners is N by 2 by 3: the upper and the lower point where each pennant is tied."""
        self.corners, self.cells = np.asarray(corners, float), cells
        count = len(self.corners)
        u, v = (a.ravel() for a in np.meshgrid(np.linspace(0, 1, cells + 1), np.linspace(0, 1, 4), indexing="ij"))
        self.u, self.v = u, v
        index = np.arange((cells + 1) * 4).reshape(cells + 1, 4)
        quads = np.stack((index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]), -1).reshape(-1, 4)
        part = Part(name)
        uv = np.stack((u, v), -1)[quads] * .5
        for k in range(count):
            part.add(_flag_cloth(colors[k % len(colors)]), self._shape(0.)[k], quads, uv)
        self.object = part.finish(180, weld=False)

    def _shape(self, seconds: float) -> Array:
        top, low = self.corners[:, None, 0], self.corners[:, None, 1]
        tall = np.linalg.norm(top - low, axis=-1)
        length = 2.3 * tall
        phase = (np.arange(len(self.corners)) * 2.4)[:, None]
        # A pennant streams down wind, sags by its weight and ripples more toward the tip.
        ripple = np.sin(tau * (1.35 * self.u - 3.1 * seconds) + phase) + .5 * np.sin(tau * (2.3 * self.u - 5.3 * seconds) + 2 * phase)
        down = np.array(WIND) / np.linalg.norm(WIND)
        across = np.array((down[1], -down[0], 0))
        taper = 1 - .97 * self.u
        middle = .5 * (top + low) + (top - low) * ((self.v - .5) * taper)[None, :, None]
        out = (self.u * length)[..., None] * down
        wave = (.075 * length * self.u * ripple)[..., None] * across
        sag = (-.16 * length * self.u**1.6 * (1 + .25 * np.sin(1.7 * seconds + phase)))[..., None] * np.array((0, 0, 1.))
        return middle + out + wave + sag

    def pose(self, seconds: float, corners: Array | None = None) -> None:
        if corners is not None:
            self.corners = np.asarray(corners, float)
        self.object.data.vertices.foreach_set("co", self._shape(seconds).astype(np.float32).ravel())
        self.object.data.update()


_FLAGS: dict[tuple[float, float, float], str] = {}
FLAG_COLORS = {"red": (.55, .030, .022), "blue": (.012, .075, .32), "gold": (.68, .36, .018), "white": (.72, .73, .70)}


def _flag_cloth(color: str | tuple[float, float, float]) -> bpy.types.Material:
    """Spinnaker nylon, which glows when the sun is behind it."""
    tone = FLAG_COLORS[color] if isinstance(color, str) else color
    known = bpy.data.materials.get(_FLAGS.get(tone, ""))
    if known:
        return known
    material = cloth("Pennant nylon", tone, thread=.0012, fuzz=.1)
    tree = material.node_tree
    output = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL")
    base = output.inputs["Surface"].links[0].from_socket
    through = tree.nodes.new("ShaderNodeBsdfTranslucent")
    through.inputs[0].default_value = (*tone, 1)
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = .42
    tree.links.new(base, mix.inputs[1])
    tree.links.new(through.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], output.inputs["Surface"])
    _FLAGS[tone] = material.name
    return material


UPRIGHT = Matrix.Rotation(-pi / 2, 4, "Y")  # Turns a lathe's axis from +x to +z.


class Marks:
    """Inflated race marks that ride the waves on short moorings."""

    def __init__(self, places: Sequence[tuple[float, float, float]]) -> None:
        orange = lacquer("Coated mark fabric", (.72, .115, .012), .30)
        white = lacquer("Reflective band", (.70, .71, .68), .34)
        seam = lacquer("Welded seam tape", (.50, .070, .010), .42)
        staff = lacquer("Glass fibre staff", (.62, .62, .58), .3)
        self.places, self.objects = places, []
        for _, _, size in places:
            part = Part("Race mark")
            h = np.linspace(0, 1, 40)
            # Air pressure bulges each panel between its seams.
            radius = (.60 - .30 * h**1.15) * np.clip(1 - (2 * np.clip(h - .93, 0, 1) / .14)**2, .05, 1)**.5
            radius *= np.clip((h + .04) / .10, 0, 1)**.4 * (1 + .025 * np.abs(np.sin(h * pi * 4)))
            for low, high, skin in ((0, 22, orange), (21, 29, white), (28, 40, orange)):
                part.lathe(skin, np.stack((h[low:high] * 1.85 - .30, radius[low:high]), -1).tolist(), 56, UPRIGHT)
            for level in (10, 21, 28):
                a = np.linspace(0, tau, 56, endpoint=False)
                ring = np.stack((np.cos(a) * radius[level], np.sin(a) * radius[level], 0 * a + h[level] * 1.85 - .30), -1)
                part.tube(seam, ring, .012, 6, closed=True, flat=.5)
            part.tube(staff, ((0, 0, 1.45), (0, 0, 2.35)), (.014, .010), 10)
            obj = part.finish(50)
            obj.scale = (size,) * 3
            self.objects.append(obj)
        self.flags = Bunting("Mark pennants", self._ties([obj.matrix_basis for obj in self.objects]), ("gold", "red", "blue"))

    @staticmethod
    def _ties(frames: Sequence[Matrix]) -> Array:
        return np.array([[frame @ Vector((0, 0, z)) for z in (2.32, 1.98)] for frame in frames], float)

    def pose(self, sea: Sea, seconds: float) -> None:
        spots = np.array([(x + dx, y + dy) for x, y, _ in self.places for dx, dy in ((0, 0), (.7, 0), (0, .7), (-.7, 0), (0, -.7))], float)
        level = sea.heights(spots[:, 0], spots[:, 1], seconds, .9).reshape(-1, 5)
        for i, (obj, (x, y, size)) in enumerate(zip(self.objects, self.places, strict=True)):
            z = level[i]
            # The wind leans the mark, the mooring snatches at it, and waves tip it less than their slope.
            up = Vector((.6 * (z[3] - z[1]) / 1.4 + .07 + .04 * float(_wobble(seconds, i, 1.2)),
                         .6 * (z[4] - z[2]) / 1.4 + .13 + .05 * float(_wobble(seconds, i + 3, 1.1)), 1)).normalized()
            turn = Vector((0, 0, 1)).rotation_difference(up).to_matrix().to_4x4()
            obj.matrix_basis = (Matrix.Translation((x, y, float(z.mean()) - .06)) @ turn
                                @ Matrix.Rotation(i * 1.7 + .1 * float(_wobble(seconds, i, .5)), 4, "Z") @ Matrix.Scale(size, 4))
        self.flags.pose(seconds, self._ties([obj.matrix_basis for obj in self.objects]))


class Jetty:
    """The resort's pier with flags on it and a few people who cheer the boards past."""

    def __init__(self, x: float, start: float, end: float) -> None:
        deck, long = 1.45, start - end
        timber = pier(long, 2.7, below=4.6, ladder=False)
        _thin(timber, .35)
        place(timber, (x, start, deck), pi)
        white, rope = lacquer("Painted pole", (.66, .66, .62), .35), cloth("Flag line", (.55, .50, .38), thread=.012)
        poles, ties = Part("Flag poles"), []
        for side in (-1, 1):
            tops = [Vector((x + side * 1.36, y, deck + 3.4)) for y in np.arange(end + .3, start, 6.)]
            for top in tops:
                poles.tube(white, (top - Vector((0, 0, 3.9)), top + Vector((0, 0, .1))), (.028, .020), 10)
            for a, b in pairwise(tops):
                steps = 17
                hang = [a.lerp(b, k / steps) - Vector((0, 0, .42 * (1 - (2 * k / steps - 1)**2))) for k in range(steps + 1)]
                poles.tube(rope, hang, .006, 5)
                ties += [(hang[k], hang[k] - Vector((0, 0, .26))) for k in range(1, steps)]
        poles.finish(40)
        self.flags = Bunting("Jetty bunting", np.array(ties, float), ("red", "white", "blue", "gold"), cells=5)
        self.crowd = []
        for i, (name, dx, y, colours, style) in enumerate((
                ("nadia", -.55, end + .8, {"dress": "#c9583f"}, ("long", "brown")),
                ("dario", .15, end + .7, {"camp": "#d8cfae", "shorts": "#3f5570"}, ("curly", "dark")),
                ("sofia", .75, end + 1.3, {"dress": "#e0b64a"}, ("tied", "chestnut")),
                ("emeka", -.2, end + 2.5, {"camp": "#7fb0a6", "shorts": "#8f8a72"}, ("buzz", "black")),
                ("arlo", -.85, end + 4.2, {"camp": "#a83f45", "shorts": "#cfc7b2"}, ("swept", "sandy")))):
            fan = people.person(name, label=f"Fan {i} {name}", far=True)
            dress(fan, list(colours), colours={**colours}, cheap=True)
            hair(fan, *style, cheap=True, strands=.2)
            for part in fan.rig.children_recursive:
                part.cycles.use_motion_blur = False
            self.crowd.append((fan, Vector((x + dx, y, deck)), i))

    def pose(self, seconds: float, watch: Vector) -> None:
        self.flags.pose(seconds)
        for fan, spot, i in self.crowd:
            fan.reset()
            ahead = watch - spot
            heading = people.facing(ahead.x, ahead.y)
            hop = max(0., sin(tau * 1.15 * seconds + i * 1.9)) * (.07 if i % 2 == 0 else 0)
            fan.stand(spot + Vector((0, 0, hop)), heading, width=.24, shift=.4 * float(_wobble(seconds, i, .6)))
            fan.spine(bend=.08, side=.05 * float(_wobble(seconds, i + 4, 1.2)))
            turn = Matrix.Rotation(heading, 3, "Z")
            for side, sign in (("L", 1), ("R", -1)):
                if (i + (side == "R")) % 3 == 2:
                    continue
                swing = sin(tau * (1.5 + .1 * i) * seconds + i + sign * .6)
                fan.arm(side, spot + turn @ Vector((sign * (.34 + .16 * swing), -.14, 1.98 + .06 * swing + hop)),
                        elbow=spot + turn @ Vector((sign * .6, -.1, 1.55)))
                fan.hand(side, "open")
            fan.look(watch, head=.8)
            fan.face(grin=.8, jaw=.25 + .15 * swing if i % 2 else .1)
            fan.update()


def _thin(kit: bpy.types.Collection, share: float) -> None:
    """Keep this share of the triangles of a building that is only seen from afar."""
    scene = bpy.context.scene.collection
    for part in kit.all_objects:
        if part.type == "MESH":
            part.modifiers.new("Thin", "DECIMATE").ratio = share
            scene.objects.link(part)  # only objects in the scene have their modifiers worked out
            view = bpy.context.evaluated_depsgraph_get()
            full = part.data
            part.data = bpy.data.meshes.new_from_object(part.evaluated_get(view), preserve_all_data_layers=True, depsgraph=view)
            part.modifiers.clear()
            scene.objects.unlink(part)
            if not full.users:
                bpy.data.meshes.remove(full)


def _images(tree: bpy.types.NodeTree | None) -> Iterator[bpy.types.Image]:
    for node in tree.nodes if tree else ():
        if node.type == "TEX_IMAGE" and node.image:
            yield node.image
        elif node.type == "GROUP":
            yield from _images(node.node_tree)


def _shrink_textures(near: bpy.types.Object, side: int = 512) -> None:
    """Scale down the 2K textures that `near` does not use. They take 16 MB each, for huts and people of forty pixels."""
    kept = {image for slot in near.material_slots if slot.material for image in _images(slot.material.node_tree)}
    for image in bpy.data.images:
        if image.source == "FILE" and not image.is_float and image not in kept and min(image.size) >= 2048:
            image.scale(side, side)


def _bungalows(garden: Garden, places: Sequence[tuple[float, float, float]], ground: float) -> None:
    """Beach houses under palms along the top of the beach."""
    kinds = [bungalow(seed=k, roof=roof, wall=wall, near=False) for k, (roof, wall) in enumerate(
        (("thatch", (.62, .66, .54)), ("tile", (.66, .47, .33)), ("thatch", (.42, .57, .60))))]
    for kind in kinds:
        _thin(kind, .4)
    rng = Random(9)
    palms = []
    for i, (x, y, turn) in enumerate(places):
        place(kinds[i % 3], (x, y, ground), turn)
        for _ in range(3):
            palms.append((x + rng.uniform(-9, 9), y + rng.uniform(3, 11), ground - .2))
    garden.palms(palms, (8., 12.5), variants=4)


@contextmanager
def _hazed(visibility: float, air: tuple[float, float, float]) -> Generator[None]:
    """Put all that is built inside in haze, whose colour `air` is the mean of the sky low above the coast.

    Trees and houses need it as much as the ground. Without it their shade is black in front of a forest that is not.
    """
    known = {material.name for material in bpy.data.materials}
    yield
    for material in bpy.data.materials:
        if material.name not in known:
            add_haze(material, visibility, air)


# ---------------------------------------------------------------- takes

def _line(offset: float, lane: float, speed: float, drift: float, seed: float, middle: float) -> Course:
    """A fast reach that wanders, surges and drifts a little to leeward; x is `offset` at `middle` seconds."""

    def course(t: Array) -> tuple[Array, Array]:
        gone = t - middle
        return (offset + speed * gone + .55 * np.sin(.9 * t + seed) - .55 * np.sin(.9 * middle + seed),
                lane + drift * gone + .42 * np.sin(.8 * t + 1.7 * seed) + .16 * np.sin(2.1 * t + seed))

    return course


def _championship() -> Callable[[float], None]:
    seconds, shore = 8., 66.
    day = sky("trade", azimuth=radians(-38))
    grade(exposure=.52)
    cam = camera(24, fstop=8)

    def seaward(x: Array, y: Array) -> Array:
        return shore - y + 5 * np.sin(x * .021) + 2 * np.sin(x * .06 + 1)

    def depth(x: Array, y: Array) -> Array:
        out = seaward(x, y)
        shelf = np.where(out > 0, 3.4 * (1 - np.exp(-np.maximum(out, 0) * .030)), .09 * out)
        return shelf + .30 * grain(x, y, 26, 6) * np.clip(out / 20, 0, 1)

    def floor(x: Array, y: Array) -> Array:
        # Rows far from the camera are too coarse for the small patches, which would flicker there.
        eye = cam.location
        fine = smooth(60, 22, np.hypot(x - eye.x, y - eye.y))
        tufts = fine * grain(x, y, 1.6, 11)
        bed = grain(x, y, 15, 3) + .35 * grain(x, y, 4, 7) + .22 * tufts
        # Seagrass thins out over a few metres, and sand shows between the plants even in the middle of a bed.
        cover = smooth(-.15, 1.5, bed) * (.80 + .14 * np.clip(tufts, -1.5, 1.2)) * smooth(5, 16, seaward(x, y))
        sand = 1 + .07 * grain(x, y, 7, 5) + .06 * fine * grain(x, y, 2.2, 13)
        grass = 1 + .30 * fine * grain(x, y, .9, 14) + .16 * grain(x, y, 6, 15)
        cover, sand, grass = (v[:, None] for v in (cover, sand, np.clip(grass, .4, 1.8)))
        return (1 - cover) * sand * np.array(TROPICAL.floor) + cover * grass * np.array((.085, .095, .060))

    surf = Surf(depth, (-150, 5, 190, 96), height=.45, period=5.5, heading=pi / 2 - .1)
    racers = [
        Racer("arlo", ("coral", "sun"), _line(1, 0, 9.4, -.30, 0, 4), style=("messy", "sandy"), suit="#1d7f93", seed=1, spray=16000),
        Racer("sofia", ("sun", "white"), _line(-3.6, 4.2, 9.2, -.32, 1.3, 4), style=("tied", "dark"), suit="#b5342a", seed=2, near=False),
        Racer("emeka", ("sky", "white"), _line(-9.2, 9.4, 9.7, -.35, 2.6, 4), style=("buzz", "black"), suit="#d49a2a", seed=3, near=False),
        Racer("mara", ("pink", "violet"), _line(-15., 6.4, 9.5, -.34, 4.1, 4), style=("tied", "auburn"), suit="#2f8a5a", seed=4, near=False),
    ]
    for racer in racers:
        racer.wake.ragged = .8
    sea = open_sea(7.6, atan2(WIND[1], WIND[0]), fetch=5000, swell=.22, swell_period=4.5, swell_heading=pi / 2 - .1, seed=8, water=TROPICAL,
                   depth=depth, floor=floor, sun=day.sun, reach=130, foam=.03, columns=540, rows=520, effects=[surf, *(racer.wake for racer in racers)])
    # Waves move four pixels at most while the shutter is open, and their blur costs 200 MB.
    sea.object.cycles.use_motion_blur = False
    _launch(racers, sea, seconds)
    marks = Marks(((-26, 3.4, 1.), (-9.5, 15.5, 1.05), (8, 3.6, 1.), (21, 14.5, 1.1), (13, -4.6, .95), (47, 8, 1.)))
    jetty = Jetty(27, shore + 6, 27)
    garden = Garden(seed=21, wind=7.5, heading=atan2(WIND[1], WIND[0]))
    with _hazed(9000, (.21, .23, .28)):
        garden.jungle((-330, shore), (360, shore), depth=190, height=40, beach=17, palms=80)
        _bungalows(garden, [(x, shore + 24 + 3 * sin(x), .05 * sin(x * 1.7)) for x in (-92, -71, -49, -30, -8, 13, 41, 62, 84)], 2.3)
    _shrink_textures(racers[0].sailor.body)

    def pose(q: float) -> None:
        now = q * seconds
        close = float(smooth(0, .55, np.array(q)))
        for racer in racers:
            racer.pose(now)
        x, y, _, _ = (float(v[0]) for v in racers[0].state(np.array([now])))
        eye = Vector((x + 10.3 - 8.4 * close + 2.3 * q, y - 23 + 12.6 * close, 12.4 - 9.2 * close)) + shake(q, seconds, 4, 3)
        look = Vector((x - 4.2 + 2.3 * close, y + 4.2 - 2.2 * close, 1.5 + .35 * close))
        aim(cam, eye, look, focus=Vector((x, y, 1.4)), roll=.012 - .045 * close, focal=23.5 + 2.7 * close)
        marks.pose(sea, now)
        jetty.pose(now, Vector((x, y, 1.4)))
        garden.sway(now)
        sea.pose(now)

    return pose


class Airliner:
    """A small twin turboprop on approach, about forty pixels long."""

    def __init__(self) -> None:
        white, blue = paint((.70, .71, .70), coat=.6, name="Airliner white"), paint((.02, .11, .28), coat=.6, name="Airliner blue")
        dark, grey = lacquer("Cabin glass", (.01, .012, .015), .1), lacquer("Deicing boot", (.05, .05, .055), .5)
        part = Part("Commuter aircraft")
        body = ((-7.6, .03), (-7., .20), (-5.2, .58), (-3., .88), (-1.5, .95), (4.2, .95), (5.3, .84), (6.2, .56), (6.75, .25), (6.9, .01))
        part.lathe(white, body, 32, None)
        for k in range(9):
            for side in (-1, 1):
                part.ball(dark, (.17, .02, .21), Matrix.Translation((-2.6 + .78 * k, side * .925, .22)) @ Matrix.Rotation(-side * .23, 4, "X"), 12)
        part.block(dark, (.55, 1.05, .30), Matrix.Translation((5.65, 0, .42)) @ Matrix.Rotation(.5, 4, "Y"), .08)
        span = np.linspace(-8.7, 8.7, 41)
        taper = 1 - .45 * np.clip((np.abs(span) - 2.6) / 6.1, 0, 1)
        wing, _ = foil(span, 1.35 - .25 * (1 - taper), 1.35 - 1.95 * taper, .15, lift=1.08 + .04 * np.abs(span))
        part.grid(white, wing, caps=(True, True))
        for side in (-1, 1):
            part.lathe(blue, ((-1.6, .05), (-.9, .30), (.4, .42), (2.1, .40), (2.6, .25), (2.95, .02)), 20, Matrix.Translation((0, side * 2.9, .98)))
            part.tube(grey, ((.2, side * 2.9, .7), (.1, side * 2.9, -1.35)), .07, 8)
            part.lathe(grey, ((-.12, .05), (-.1, .36), (.1, .36), (.12, .05)), 20, Matrix.Translation((.1, side * 2.9, -1.35)) @ Matrix.Rotation(pi / 2, 4, "Z"))
        up = np.linspace(0, 1, 16)
        fin, _ = foil(up * 2.9, -5.1 - 1.3 * up, -7.3 - .8 * up, .11, camber=0.)
        part.grid(blue, fin[:, :, (0, 2, 1)] + (0, 0, .55), caps=(True, True))
        tail, _ = foil(np.linspace(-2.8, 2.8, 21), -6.4 - .25 * np.abs(np.linspace(-1, 1, 21)), np.full(21, -7.75), .10, camber=0.)
        part.grid(white, tail + (0, 0, 3.4), caps=(True, True))
        self.object = part.finish(45)
        # At this size a turning propeller is a faint disc.
        blur = lacquer("Propeller blur", (.09, .09, .09), .6)
        node = next(n for n in blur.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        solid = node.inputs["Surface"].links[0].from_socket
        clear, mix = blur.node_tree.nodes.new("ShaderNodeBsdfTransparent"), blur.node_tree.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = .86
        blur.node_tree.links.new(solid, mix.inputs[1])
        blur.node_tree.links.new(clear.outputs[0], mix.inputs[2])
        blur.node_tree.links.new(mix.outputs[0], node.inputs["Surface"])
        discs = Part("Propeller discs", self.object)
        for side in (-1, 1):
            discs.lathe(blur, ((2.78, .1), (2.8, 1.65)), 40, Matrix.Translation((0, side * 2.9, .98)))
        discs.finish(40)

    def pose(self, seconds: float) -> None:
        """Down the approach at 54 m/s on a three degree slope, with small corrections in the gusts."""
        place = Vector((-150 + 53.5 * seconds, 318 + 5 * seconds, 74 - 2.9 * seconds + .5 * float(_wobble(seconds, 3, .8))))
        self.object.matrix_basis = (Matrix.Translation(place) @ Matrix.Rotation(.09, 4, "Z") @ Matrix.Rotation(-.045, 4, "Y")
                                    @ Matrix.Rotation(.05 * float(_wobble(seconds, 8, .9)), 4, "X"))


def _offshore() -> Callable[[float], None]:
    seconds = 10.
    # The camera turns from 118 to 10 degrees. From here the sun is behind it or beside it all the way.
    # Half of the haze still lets faint clouds show in the grey bank at the horizon.
    day = sky("trade", azimuth=radians(-95), low_haze=.5)
    grade(exposure=.6)
    cam = camera(23, fstop=8)
    racers = [
        Racer("dario", ("sky", "white"), _line(0, 0, 9.3, .10, 0, 0), style=("curly", "dark"), suit="#b8452c", seed=5, spray=24000),
        Racer("nadia", ("coral", "sun"), _line(-4.6, 4.4, 9.4, .12, 1.7, 0), style=("tied", "brown"), suit="#1c6f86", seed=6),
        Racer("emeka", ("leaf", "sun"), _line(-9.4, 8.6, 9.55, .10, 3.3, 0), style=("buzz", "black"), suit="#d8d2c0", seed=7, near=False),
    ]
    sea = open_sea(8.6, atan2(WIND[1], WIND[0]), fetch=45_000, swell=.8, swell_period=7.5, swell_heading=pi / 2 - .35, seed=4,
                   water=Water(TROPICAL.fade, (.005, .042, .088)), sun=day.sun, foam=.6, streaks=True, columns=640, rows=760,
                   effects=[racer.wake for racer in racers])
    _launch(racers, sea, seconds)
    garden = Garden(seed=33, wind=8., heading=atan2(WIND[1], WIND[0]))
    with _hazed(18000, (.18, .19, .24)):
        garden.jungle((-420, 330), (230, 390), depth=260, height=105, beach=18, palms=70)

    plane = Airliner()

    def pose(q: float) -> None:
        now = q * seconds
        plane.pose(now)
        for racer in racers:
            racer.pose(now)
        x, y, _, _ = (float(v[0]) for v in racers[0].state(np.array([now])))
        # The chase boat keeps up for three seconds and then lets the riders go.
        release = max(0., (q - .32) / .68)
        lag = 62 * release * release * (1.5 - .5 * release)
        lift = float(sea.heights(np.array([x - lag]), np.array([y - 7]), now, 6., ())[0])
        eye = Vector((x + 2.6 - 1.6 * q - lag, y - 6.4 - 4.5 * release, 1.55 + .9 * release + .6 * lift)) + shake(q, seconds, 9, 5)
        look = Vector((x - 1.6 + 1.4 * q, y + 1. + 1.5 * release, 1.75 - .2 * release))
        aim(cam, eye, look, roll=-.05 + .07 * q + .012 * float(_wobble(now, 2, .7)), focal=23 - 1.5 * release)
        garden.sway(now)
        sea.pose(now)

    return pose


def setup(name: str) -> Callable[[float], None]:
    lens()
    # Bright sun closes the shutter early. At half a frame the water and the forest smear behind the riders.
    budget(shutter=.3)
    scene = bpy.context.scene
    scene.cycles.debug_use_compact_bvh = True  # 80 MB less at the same speed
    # Nearly everything moves, so data kept from the last frame is of little use, and it grew by 140 MB in three frames.
    scene.render.use_persistent_data = False
    # Both sample counts keep a frame 1152 pixels wide under three minutes on four cores.
    if name == "surfwm":
        budget(samples=28)
        return _championship()
    if name == "absurfer":
        budget(samples=36)
        return _offshore()
    raise ValueError(name)
