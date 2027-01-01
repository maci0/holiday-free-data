"""Stage business shared by the acting takes: timing curves, marks, footfalls, applause and idling.

    spot = Mark(-1.2, -.6, 0, facing(.3, 1))        # a place with axes of its own: left, ahead, up
    route = Steps(who, Mark(0, -4, 0, pi), spot, begin=.8, count=5)
    now = route.pose(t)                             # plants the feet, moves the body, returns the current mark
    clap(who, now, t, amount)
"""

from collections.abc import Callable
from math import cos, exp, pi, sin
from typing import Any

import bpy
import numpy as np
from mathutils import Matrix, Vector

Height = Callable[[float, float], float]


def ease(a: float, b: float, x: float) -> float:
    t = min(1., max(0., (x - a) / (b - a)))
    return t * t * t * (t * (6 * t - 15) + 10)


def pulse(a: float, b: float, c: float, d: float, x: float) -> float:
    """Rise between a and b, fall between c and d."""
    return ease(a, b, x) * (1 - ease(c, d, x))


def bump(middle: float, width: float, x: float) -> float:
    return exp(-((x - middle) / width) ** 2)


def between(a: float, b: float, t: float) -> float:
    """Angle from a to b by the short way."""
    return a + ((b - a + pi) % (2 * pi) - pi) * t


class Mark:
    """A ground point and a heading. Calling it turns (left, ahead, up) in metres into a world point."""

    def __init__(self, x: float, y: float, z: float = 0., heading: float = 0.) -> None:
        self.at, self.heading = Vector((x, y, z)), heading
        self.turn = Matrix.Rotation(heading, 3, "Z")

    def __call__(self, left: float, ahead: float, up: float) -> Vector:
        return self.at + self.way(left, ahead, up)

    def way(self, left: float, ahead: float, up: float) -> Vector:
        return self.turn @ Vector((left, -ahead, up))


class Steps:
    """Footfalls from one mark to another. A foot is still while it bears weight, and the last step closes the stance."""

    def __init__(self, who: Any, start: Mark, end: Mark, begin: float = 0., count: int = 5, pace: float = .52, first: str = "L",
                 width: float = .17, ground: Height | None = None) -> None:
        self.who, self.start, self.end, self.begin, self.pace, self.width = who, start, end, begin, pace, width
        self.ground = ground or (lambda x, y: start.at.z + (end.at.z - start.at.z) * self._along(x, y))
        self.count, self.finish = count, begin + count * pace
        order = first + ("R" if first == "L" else "L")
        # Each foot as (time it lifts, time it lands, progress it lands at).
        self.falls: dict[str, list[tuple[float, float, float]]] = {"L": [], "R": []}
        for k in range(count):
            lift = begin + k * pace
            self.falls[order[k % 2]].append((lift, lift + pace * .84, min(1., (k + 1) / max(1, count - 1))))
        marks = [0.] + [min(1., k / max(1, count - 1)) for k in range(1, count + 1)]
        self.body = [(begin - .12, 0.)] + [(begin + (k - .08) * pace, (marks[k - 1] + marks[k]) / 2) for k in range(1, count + 1)]
        self.body.append((self.finish + .30, 1.))

    def _along(self, x: float, y: float) -> float:
        span = self.end.at - self.start.at
        return min(1., max(0., (Vector((x, y, 0)) - self.start.at).dot(span) / max(1e-6, span.length_squared)))

    def _progress(self, t: float) -> float:
        """Monotone cubic through the body's places at each landing."""
        rows = self.body
        if t <= rows[0][0]:
            return 0.
        if t >= rows[-1][0]:
            return 1.
        slopes = [0.] + [(rows[k + 1][1] - rows[k - 1][1]) / (rows[k + 1][0] - rows[k - 1][0]) for k in range(1, len(rows) - 1)] + [0.]
        k = next(k for k in range(len(rows) - 1) if rows[k][0] <= t < rows[k + 1][0])
        (t0, a), (t1, b) = rows[k], rows[k + 1]
        h = t1 - t0
        u = (t - t0) / h
        return (a * (1 + 2 * u) * (1 - u) ** 2 + slopes[k] * h * u * (1 - u) ** 2 + b * u * u * (3 - 2 * u) + slopes[k + 1] * h * u * u * (u - 1))

    def _spot(self, progress: float) -> tuple[Vector, float]:
        at = self.start.at.lerp(self.end.at, progress)
        at.z = self.ground(at.x, at.y)
        return at, between(self.start.heading, self.end.heading, progress)

    def where(self, t: float) -> Mark:
        """Where the person stands at time t, for the gaze of someone who is posed first."""
        at, heading = self._spot(self._progress(t))
        return Mark(at.x, at.y, at.z, heading)

    def pose(self, t: float, shift: float = 0., arms: float = 1.) -> Mark:
        """Stand or step at time t. `shift` moves the weight to the own left once both feet are down."""
        p = self._progress(t)
        at, heading = self._spot(p)
        busy = ease(self.begin - .2, self.begin + .2, t) * (1 - ease(self.finish - .1, self.finish + .35, t))
        beat = (t - self.begin) / self.pace
        first = 1 if self.falls["L"] and (not self.falls["R"] or self.falls["L"][0][0] < self.falls["R"][0][0]) else -1
        over = -first * cos(pi * (beat - .42)) if busy else 0.
        self.who.stand(at, heading, self.width, shift=shift * (1 - busy) + .55 * over * busy,
                       soft=.012 + busy * .012 * (1 - cos(2 * pi * (beat - .92))))
        ahead: dict[str, float] = {}
        for side, sign in (("L", 1), ("R", -1)):
            here, lift, pitch = 0., 0., 0.
            for off, down, there in self.falls[side]:
                pitch += .62 * pulse(off - .34 * self.pace, off + .06, off + .10, off + .32 * self.pace + .10, t)
                pitch -= .24 * pulse(off + .55 * self.pace, down - .01, down, down + .13, t)
                if t >= down:
                    here = there
                elif t > off:
                    u = (t - off) / (down - off)
                    lift = .045 * sin(pi * u) ** 1.4
                    here += (there - here) * (u * u * (3 - 2 * u))
                    break
            spot, turn = self._spot(here)
            side_way = Matrix.Rotation(turn, 3, "Z") @ Vector((sign * self.width / 2, 0, 0))
            spot += side_way
            spot.z = self.ground(spot.x, spot.y) + lift
            self.who.foot(side, spot, turn + sign * .12, pitch)
            ahead[side] = here
        length = (self.end.at - self.start.at).length
        apart = (ahead["R"] - ahead["L"]) * length
        self.who.spine(bend=.05 * busy, twist=.10 * apart * busy)
        for side, sign in (("L", 1), ("R", -1)):
            swing = sign * apart * .52 * arms * busy
            self.who.hang(side, swing=.03 + swing, out=.09, bend=.24 + .22 * max(0., swing))
        return Mark(at.x, at.y, at.z, heading)


def idle(who: Any, t: float, seed: float, blinks: Callable[..., float], *, breath: float = 1.) -> float:
    """Breathing, blinks and a slow drift of the head. Returns a weight shift for Steps.pose()."""
    who.breathe(t + seed * 1.7, rate=.24 + .02 * sin(seed), depth=breath)
    who.face(blink=blinks(t, seed=seed))
    who.neck(bend=.018 * sin(t * .9 + seed * 2.1), side=.022 * sin(t * .53 + seed * 3.7), twist=.03 * sin(t * .41 + seed))
    return drift(t, seed)


def drift(t: float, seed: float) -> float:
    return .55 * sin(t * .47 + seed * 1.9) + .22 * sin(t * 1.13 + seed * 4.1)


# How far each person's lowest fingertip hangs under the wrist of a resting hand, measured by `fit_hands`.
_DROP: dict[tuple[str, str], float] = {}
SKIN = .003


def _lay(who: Any, side: str, wrist: Vector, palm: Vector, fingers: Vector, elbow: Vector | None, blend: float) -> None:
    way = Vector((fingers.x, fingers.y, 0)).normalized()
    who.arm(side, wrist, palm=palm, fingers=way + Vector((0, 0, -.10)), elbow=elbow, blend=blend)
    who.hand(side, "flat", blend)
    who.hand(side, "relaxed", .18 * blend)


def lighten(clothes: dict[str, Any]) -> None:
    """Skip the last subdivision of what `dress` returned. Its meshes already have 8 mm faces, enough from 4 m away."""
    for garment in clothes.values():
        for modifier in garment.obj.modifiers:
            if modifier.type == "SUBSURF":
                modifier.show_render = False


def widen(hair: Any, factor: float) -> None:
    """Thicken every strand. A head grown with a share of its strands needs one over that share, or the scalp shows through.

    Strands are .12 mm wide, so even five times that stays below a pixel from 4 m away.
    """
    radius = hair.data.attributes["radius"].data
    values = np.empty(len(radius), np.float32)
    radius.foreach_get("value", values)
    radius.foreach_set("value", values * factor)


def bounce(who: Any, at: Vector, aim: Vector, power: float, size: tuple[float, float] = (1.6, .9)) -> Any:
    """Light thrown back by pale ground, for skin, eyes and teeth only, so that a face stays readable under a peak. Power in watts."""
    data: Any = bpy.data.lights.new("Sand bounce", "AREA")
    data.shape, data.energy, data.color = "RECTANGLE", power, (1., .92, .80)
    data.size, data.size_y = size
    lamp: Any = bpy.data.objects.new("Sand bounce", data)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(lamp)
    lamp.location, lamp.rotation_euler = at, (at - aim).to_track_quat("Z", "Y").to_euler()
    lamp.visible_camera = lamp.visible_glossy = False
    lit = bpy.data.collections.new(f"{who.label} skin")
    bare = *(f"{who.label} {kind}" for kind in ("body", "eyes", "teeth", "tongue")), "Face hair"
    for part in who.rig.children_recursive:
        if part.name.startswith(bare) and "weave" not in getattr(part.data, "uv_layers", {}):
            lit.objects.link(part)
    lamp.light_linking.receiver_collection = lit
    return lamp


def fit_hands(who: Any) -> None:
    """Measure the resting hands of a person. Call it in setup, before `rest_hand` is used in pose()."""
    spot = Mark(0, 0)
    who.reset()
    who.stand()
    for side, sign in (("L", 1), ("R", -1)):
        _lay(who, side, spot(sign * .2, .35, 1.05), Vector((0, 0, -1)), spot.way(-sign * .4, 1, 0), spot(sign * .6, 0, .9), 1.)
    who.update()
    for side in "LR":
        tips = (who.matrix(f"finger{k}-3.{side}") @ who.tail[f"finger{k}-3.{side}"] for k in range(1, 6))
        _DROP[who.name, side] = who.point(f"wrist.{side}").z - min(tip.z for tip in tips)


def rest_hand(who: Any, side: str, spot: Vector, top: float, palm: Vector, fingers: Vector, *, elbow: Vector | None = None, blend: float = 1.) -> None:
    """Lay a hand on a level surface at height `top` with the fingertips touching it."""
    _lay(who, side, Vector((spot.x, spot.y, top + _DROP[who.name, side] + SKIN)), palm, fingers, elbow, blend)


def clap(who: Any, spot: Mark, t: float, amount: float, *, rate: float = 3.4, phase: float = 0., up: float = .70, ahead: float = .30,
         wide: float = .17, tall: float | None = None) -> None:
    """Applause. The palms meet when t * rate + phase is whole; `up` is the height of the hands as a share of stature."""
    if amount <= 0:
        return
    beat = (t * rate + phase) % 1
    # Hands part quickly, hang for a moment and close faster than they opened.
    gap = wide * (.8 + .2 * sin(t * 1.7 + phase * 9)) * sin(pi * beat ** 1.25)
    height = (tall if tall is not None else who.height * up) + .012 * sin(t * 2.1 + phase * 5)
    for side, sign, share in (("L", 1, .38), ("R", -1, .62)):
        fingers = spot.way(-sign * .16, .56 if side == "L" else .44, .80).normalized()
        palm = spot.way(-sign, .10, -.06 * sign).normalized()
        contact = spot(-.015, ahead, height)
        wrist = contact - fingers * .082 - palm * (.012 + gap * share) - spot.way(0, 0, 1) * gap * .22 * share
        who.arm(side, wrist, palm=palm, fingers=fingers, elbow=spot(sign * .46, .06, height - .34), blend=amount)
        who.hand(side, "flat", amount * .85)
    who.neck(bend=.012 * amount * sin(2 * pi * beat))
