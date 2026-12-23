"""Direct the island arrival film and the evening departure.

The seven arrival shots share one sky, one sun and one exposure, and the aircraft cruises at one speed,
so cuts between them match. The aircraft flies along +X with the island to its left, in metres.
"""

from __future__ import annotations

from collections.abc import Callable
from math import cos, pi, radians, sin, sqrt, tau

import bpy
import cinema_craft as craft
import cinema_shore as shore
from cinema_clouds import again, cloud
from cinema_look import Sky, aim, budget, camera, grade, lens, shake, sky
from cinema_shots import TAKES
from mathutils import Matrix, Vector

Pose = Callable[[float], None]
SUN = radians(-38)      # azimuth of the arrival film's sun, behind the camera's right shoulder looking north
CRUISE = 55.            # m/s
LEVEL = 430.            # cruise height above the sea
HAZE = 34_000.          # visibility in metres


def ease(value: float, low: float = 0., high: float = 1.) -> float:
    t = min(1., max(0., (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def wander(t: float, seed: float, rate: float = 1.) -> float:
    """Smooth unrest between about -1 and 1 for turbulence and hands."""
    t = t * rate
    return .5 * sin(1.7 * t + seed) + .3 * sin(3.1 * t + 2.3 * seed) + .2 * sin(5.3 * t + 3.9 * seed)


def put(plane: craft.Monoplane, at: Vector, heading: float = 0., climb: float = 0., bank: float = 0.) -> Matrix:
    """Place the aircraft. climb raises the nose and bank lowers the right wing, in radians."""
    turn = Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(-climb, 4, "Y") @ Matrix.Rotation(bank, 4, "X")
    plane.root.matrix_world = Matrix.Translation(at) @ turn
    return plane.root.matrix_world


def spin(plane: craft.Monoplane, t: float, rpm: float, **controls: float) -> None:
    plane.sample(turns=rpm / 60 * t, rpm=rpm, **controls)


def daylight(kind: str = "cumulus", azimuth: float = SUN) -> Sky:
    """The arrival film's light. Every shot calls it with the same numbers."""
    day = sky(kind, azimuth=azimuth)
    grade(exposure=.1)
    lens()
    return day


def cruise_sea(day: Sky) -> shore.Sea:
    """Trade-wind sea from cruise height."""
    return shore.open_sea(wind=7.5, heading=radians(152), swell=.9, sun=day.sun, visibility=HAZE, reach=1800)


# Open sea ------------------------------------------------------------------------------------------


def horizon(seconds: float) -> Pose:
    """The aircraft grows from a speck to a close pass."""
    day = daylight()
    sea = cruise_sea(day)
    plane = craft.monoplane()
    near = cloud(day.sun, (250, 210, 150), seed=3, solid=False)
    far = cloud(day.sun, (300, 240, 190), seed=8, voxel=2.8, solid=False)
    near.location = (-360, 150, LEVEL - 35)
    again(near, (-1500, -640, LEVEL + 40), 1.3, veil=.10)
    again(near, (-2700, 560, LEVEL - 20), 1.9, veil=.18)
    again(far, (-2300, -1500, LEVEL - 30), 1.7, veil=.17)
    again(far, (-4200, -420, LEVEL + 10), 2.3, veil=.30)
    far.location = (-900, -330, LEVEL - 70)
    cam = camera(42, 11)

    def pose(q: float) -> None:
        t = q * seconds
        eye = Vector((-50 * t, 0, LEVEL)) + shake(q, seconds, 4.)
        # They close at 105 m/s and would meet a seventh of a second after the cut.
        ahead = 15 + 105 * (seconds - t)
        side = -3.4 - .012 * ahead
        at = eye + Vector((-ahead, side, 2.6 + .018 * ahead + .5 * wander(t, 1.)))
        put(plane, at, .012 * wander(t, 4., .6), .035 + .008 * wander(t, 2.), .03 + .05 * wander(t, 3., .7))
        spin(plane, t, 1950, roll=-.08 * wander(t + .3, 3., .7), pitch=.05 * wander(t, 2.), throttle=.8)
        follow = ease(ahead, 160, 20)
        look = Vector((-600, -4 - 2 * follow, -26)).lerp(at - eye + Vector((0, .6, -.5)), .30 + .58 * follow)
        aim(cam, eye, eye + look, focus=max(12., ahead), roll=.012 * wander(t, 7., .5))
        sea.pose(t)

    return pose


def approach(seconds: float) -> Pose:
    """The aircraft breaks out of a cloud with the camera flying ahead of it."""
    day = daylight()
    sea = cruise_sea(day)
    plane = craft.monoplane()
    wall = cloud(day.sun, (270, 250, 170), seed=5, thickness=.07, ragged=.8)
    wall.location = (-118, 14, LEVEL - 78)
    side = cloud(day.sun, (240, 200, 150), seed=11, solid=False)
    side.location = (-260, 340, LEVEL - 90)
    again(side, (120, 520, LEVEL - 120), 1.2, veil=.05)
    again(side, (-1500, 900, LEVEL - 60), 1.8, veil=.14)
    again(wall, (-1100, -260, LEVEL - 160), 1.5, veil=.10)
    again(wall, (-2600, 300, LEVEL - 110), 2.1, veil=.22)
    cam = camera(35, 8)

    def pose(q: float) -> None:
        t = q * seconds
        drop = 7 * ease(q, .30, 1.15)
        at = Vector((-52 + CRUISE * t, 3 * sin(.6 * t), LEVEL - drop + .25 * wander(t, 5.)))
        bank = .10 * ease(q, .22, .5) - .16 * ease(q, .55, 1.) + .035 * wander(t, 6.)
        put(plane, at, .02 * sin(.6 * t), .03 - .05 * ease(q, .3, .7) + .008 * wander(t, 2.), bank)
        spin(plane, t, 2000, roll=.25 * (bank - .05), pitch=.06 * wander(t, 2.), throttle=.8)
        eye = at + Vector((19 - 5.5 * ease(q), -13 + 5 * ease(q), 2.6 - 1.6 * ease(q))) + shake(q, seconds, 6., 2)
        aim(cam, eye, at + Vector((-.9 + .6 * q, 0, .25)), focus=at + Vector((.6, -.4, .2)), roll=-.03 + .02 * wander(t, 8., .5))
        sea.pose(t)

    return pose


SCENES: dict[str, Callable[[float], Pose]] = {"horizon": horizon, "approach": approach}


def setup(name: str) -> Pose:
    seconds = TAKES[name][1]
    pose = SCENES[name](seconds)
    pose(0)
    return pose
