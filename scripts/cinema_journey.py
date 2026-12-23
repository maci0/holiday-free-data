"""Direct the island arrival film and the evening departure.

The seven arrival shots share one sky, one sun and one exposure, and the aircraft cruises at one speed,
so cuts between them match. The aircraft flies along +X with the island to its left, in metres.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from math import atan2, cos, exp, pi, radians, sin, tan, tau
from typing import Any

import cinema_buildings as buildings
import cinema_craft as craft
import cinema_flora as flora
import cinema_people as people
import cinema_shore as shore
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_clouds import again, cloud
from cinema_island import Island
from cinema_look import Sky, aim, camera, grade, lens, shake, sky
from cinema_orbit import lettering
from cinema_shapes import place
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


def mixed(a: Matrix, b: Matrix, k: float) -> Matrix:
    turn = a.to_quaternion().slerp(b.to_quaternion(), k).to_matrix().to_4x4()
    return Matrix.Translation(a.translation.lerp(b.translation, k)) @ turn


def put(plane: craft.Monoplane, at: Vector, heading: float = 0., climb: float = 0., bank: float = 0.) -> Matrix:
    """Place the aircraft. climb raises the nose and bank lowers the right wing, in radians."""
    turn = Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(-climb, 4, "Y") @ Matrix.Rotation(bank, 4, "X")
    where = Matrix.Translation(at) @ turn
    plane.root.matrix_basis = where
    return where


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


# Pilot -------------------------------------------------------------------------------------------


class Aviator:
    """The pilot at the controls. ``near`` keeps the cloth detail that close shots need."""

    def __init__(self, plane: craft.Monoplane, *, near: bool = True, glasses: bool = False) -> None:
        self.plane = plane
        self.body = people.person("pilot", eyes="hazel", brow="bushy", detail=2 if near else 1)
        khaki = {"main": "#a08d68", "second": "#a08d68", "metal": "#a9a08a", "leather": "#4a2c1a"}
        wardrobe.dress(self.body, ("shirtfront", "trousers", "flying"), {"trousers": khaki}, fabrics={"trousers": "twill"},
                       cheap=not near)
        wardrobe.hair(self.body, "side_part", "grey", under=.72, cheap=not near)
        wardrobe.beard(self.body, "moustache", "grey")
        wardrobe.headgear(self.body, "helmet_goggles")
        wardrobe.shoes(self.body, "boots", "#3a2114")
        wardrobe.gloves(self.body)
        self.silk = wardrobe.scarf(self.body, "#1d6f70", tail=.75)
        self.glasses = craft.field_glasses() if glasses else None

    def sit(self, t: float, *, look: tuple[float, float] = (0., 0.), raised: float = 0., wave: float = 0., hello: float = 0.,
            at: Vector | None = None, bow: float = 0., **face: float) -> None:
        """Fly the aircraft where it is now.

        look is where he turns, as bearing to the left of the nose and height, in radians. at overrides it with
        a point that ``hello`` 0..1 brings his eyes to. raised lifts the field glasses and wave the right hand.
        """
        who = self.body
        seat = shore.placed(self.plane.seat)
        # The rig faces -Y at rest, and place() takes the Euler angles of the same product.
        turn = (seat.to_3x3() @ Matrix.Rotation(pi / 2, 3, "Z") @ Matrix.Rotation(-.10, 3, "X")).to_euler("XYZ")
        ahead, left, up = (seat.to_3x3().col[k] for k in range(3))
        who.reset()
        who.place(seat.translation, heading=turn.z, lean=turn.x, roll=turn.y)
        who.spine(bend=.14 + .03 * wander(t, 1.) + bow, twist=.16 * look[0] * (1 - hello), side=.03 * wander(t, 5., .8))
        for side, sign in (("L", 1), ("R", -1)):
            who.leg(side, flex=1.62, out=.10, twist=0., knee=.62, ankle=.12)
            hold = shore.placed(self.plane.throttle if sign > 0 else self.plane.stick)
            elbow = seat.translation + left * sign * .42 + up * .16 - ahead * .10
            who.grip(side, hold.translation, hold.to_3x3().col[1], .014 if sign > 0 else .017, palm=hold.to_3x3().col[2], elbow=elbow)
        eye = seat.translation + up * .70 + ahead * .10
        away = ahead * cos(look[0]) * cos(look[1]) + left * sin(look[0]) * cos(look[1]) + up * sin(look[1])
        target = eye + away * 60
        if at is not None and hello:
            target = eye + away.lerp((at - eye).normalized(), hello).normalized() * ((at - eye).length * hello + 60 * (1 - hello))
        who.look(target, head=.72)
        blink = people.blinks(t, seed=5)
        who.face(**{"blink": blink, "squint": .30, "press": .10, **face})
        who.breathe(t)
        if wave:
            shoulder = seat.translation + up * .50 - left * .21 + ahead * .02
            swing = sin(tau * 1.55 * t) * .5
            wrist = shoulder - left * (.20 + .10 * swing) + ahead * .16 + up * .36
            facing = ((at if at is not None else target) - wrist).normalized()
            fingers = (up + left * -.55 * swing).normalized()
            who.arm("R", wrist=wrist, palm=facing, fingers=fingers, elbow=shoulder - left * .5 + ahead * .1 - up * .3, blend=wave)
            who.hand("R", "open", wave)
        who.update()
        if self.glasses is not None:
            self._look_through(t, raised, elbow=seat.translation + left * .40 + up * .30 + ahead * .20)
        self.silk.blow(t, wind=.92, direction=tuple(-ahead + up * .10 + left * .12))

    def _look_through(self, t: float, raised: float, elbow: Vector) -> None:
        """Carry the field glasses from the chest to the eyes in the left hand, then solve the arm again."""
        who, glasses = self.body, self.glasses
        assert glasses is not None
        head = who.matrix("head").to_3x3()
        front, left, up = head @ Vector((0, -1, 0)), head @ Vector((1, 0, 0)), head @ Vector((0, 0, 1))
        eyes = (who.point("eye.L") + who.point("eye.R")) / 2
        seen = craft.frame(front, left, eyes + front * .038 - up * .002)
        chest = who.matrix("spine01").to_3x3()
        breast = who.point("spine01") + chest @ Vector((0, -.215, -.02))
        rest = craft.frame(chest @ Vector((0, -.35, -1)), chest @ Vector((1, 0, 0)), breast)
        lift = ease(raised)
        where = mixed(rest, seen, lift)
        where.translation += front * .09 * sin(pi * lift)
        glasses.root.matrix_basis = where
        if raised > 0:
            hold = where @ glasses.grip_l.matrix_basis
            who.grip("L", hold.translation, hold.to_3x3().col[1], glasses.radius, palm=hold.to_3x3().col[2], elbow=elbow,
                     blend=ease(raised, 0, .35))
            who.update()


# Open sea ------------------------------------------------------------------------------------------


def horizon(seconds: float) -> Pose:
    """The aircraft grows from a speck to a close pass."""
    day = daylight()
    sea = cruise_sea(day)
    plane = craft.monoplane()
    crew = Aviator(plane, near=False)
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
        crew.sit(t, look=(.1 * wander(t, 6., .7), 0))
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
    crew = Aviator(plane, near=False)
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
        crew.sit(t, look=(-.35 + .5 * ease(q, .5, .8), -.05))
        eye = at + Vector((19 - 5.5 * ease(q), -13 + 5 * ease(q), 2.6 - 1.6 * ease(q))) + shake(q, seconds, 6., 2)
        aim(cam, eye, at + Vector((-.9 + .6 * q, 0, .25)), focus=at + Vector((.6, -.4, .2)), roll=-.03 + .02 * wander(t, 8., .5))
        sea.pose(t)

    return pose


def cockpit(plane: craft.Monoplane, cam: Any, t: float, base: Vector, offset: Vector, target: Vector, focal: float) -> Matrix:
    """Hold the aircraft in calm air and look at the pilot from a camera fixed to the airframe."""
    at = base + Vector((CRUISE * t, 0, .22 * wander(t, 1., .8)))
    where = put(plane, at, .010 * wander(t, 4., .5), .030 + .007 * wander(t, 2.), .045 * wander(t, 3., .6))
    spin(plane, t, 1950, roll=-.10 * wander(t + .25, 3., .6), pitch=.06 * wander(t, 2.), throttle=.78)
    # The mount shakes with the engine by a fraction of a millimetre and drifts with the air.
    hum = Vector((0, .0004 * sin(tau * 31.7 * t), .0006 * sin(tau * 27.1 * t + 1))) + shake(t, 1., .55, 3)
    eye = plane.seat.matrix_basis.translation + Vector((.10, 0, .70))
    aim(cam, where @ (eye + offset + hum), where @ (eye + target), focus=where @ (eye + Vector((.05, -.05, 0))),
        roll=.6 * where.to_euler().x, focal=focal)
    return where


def pilot(seconds: float) -> Pose:
    """Close on the pilot from ahead of his right shoulder, with the port wing and the sea behind him."""
    day = daylight()
    sea = cruise_sea(day)
    plane = craft.monoplane()
    crew = Aviator(plane)
    drift = cloud(day.sun, (260, 210, 150), seed=3, solid=False)
    drift.location = (-420, 1300, LEVEL - 90)
    again(drift, (300, 2100, LEVEL - 60), 1.6, veil=.16)
    again(drift, (-1300, 2600, LEVEL - 110), 1.9, veil=.2)
    cam = camera(50, 2.8)

    def pose(q: float) -> None:
        t = q * seconds
        offset = Vector((1.02 - .28 * ease(q), -1.62 + .10 * q, .10 + .07 * sin(pi * q)))
        cockpit(plane, cam, t, Vector((0, 0, LEVEL)), offset, Vector((-.05, .02, -.17)), 50 + 5 * ease(q))
        # A glance at the panel, a look out to port, then ahead with the start of a smile.
        side = .95 * (ease(q, .30, .42) - ease(q, .62, .74)) - .16 * ease(q, .74, .9)
        down = -.42 * (ease(q, .06, .13) - ease(q, .24, .31)) - .10 * (ease(q, .34, .46) - ease(q, .6, .7))
        crew.sit(t, look=(side + .03 * wander(t, 8.), down), smile=.15 + .4 * ease(q, .70, .88), brow_up=.25 * ease(q, .3, .4) * (1 - ease(q, .5, .6)))
        sea.pose(t)

    return pose


# Over the island -----------------------------------------------------------------------------------


def eyepieces(cam: Any) -> Any:
    """Dark barrels round two overlapping fields, held just in front of the lens."""
    s = craft.Shader("Eyepiece barrels")
    x, y, _ = s.xyz(s.coord())
    edge = ((abs(x) - .335) * (abs(x) - .335) + y * y).sqrt()
    dark = edge.step(.480, .575)
    clear, black = s.node("ShaderNodeBsdfTransparent"), s.node("ShaderNodeEmission")
    black.inputs["Color"].default_value = (.0035, .0030, .0028, 1)
    join = s.node("ShaderNodeMixShader")
    for value, socket in zip((dark, clear.outputs[0], black.outputs[0]), join.inputs, strict=True):
        s.plug(value, socket)
    part = craft.Part("Eyepiece barrels", cam)
    part.add(s.finish(join.outputs[0]), [(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [[0, 1, 2, 3]])
    obj = part.finish()
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    return obj


def lookout(seconds: float) -> Pose:
    """He lifts the field glasses, then we look through them at the island."""
    day = daylight()
    isle = Island(day, visibility=HAZE, trees=.75)
    plane = craft.monoplane()
    crew = Aviator(plane, glasses=True)
    cap = cloud(day.sun, (300, 230, 130), seed=21, solid=False)
    cap.location = (-260, 420, 395)
    again(cap, (900, 1500, 420), 1.7, veil=.2)
    again(cap, (-1900, 1900, 440), 2.1, veil=.24)
    cam = camera(50, 2.8)
    barrels = eyepieces(cam)
    cut = .44

    def pose(q: float) -> None:
        t = q * seconds
        if q < cut:
            barrels.hide_render = True
            cam.data.dof.use_dof = True
            offset = Vector((.72 - .22 * ease(q, 0, cut), -1.80 + .06 * q, .12))
            cockpit(plane, cam, t, Vector((150, -3050, LEVEL)), offset, Vector((.06, .02, -.13)), 47 + 6 * q)
            raised = ease(q, .10, .30)
            crew.sit(t, look=(.42 * ease(q, .03, .12) - .16 * ease(q, .16, .3) + .02 * wander(t, 8.), -.05), raised=raised,
                     brow_up=.4 * (ease(q, .02, .1) - ease(q, .2, .3)), smile=.25 * ease(q, .3, .44))
        else:
            p = (q - cut) / (1 - cut)
            put(plane, Vector((0, -3600, -900)))
            crew.body.reset()
            crew.body.place((0, -3600, -900))
            crew.body.update()
            crew.silk.blow(0., 0.)
            assert crew.glasses is not None
            crew.glasses.root.matrix_basis = Matrix.Translation((0, -3600, -900))
            barrels.hide_render = False
            cam.data.dof.use_dof = False
            focal = 47 + 27 * ease(p, .08, 1.)
            # Hands never hold 7 x glasses still.
            tremble = Vector((9 * wander(t, 2., 1.5) + 2.2 * wander(t, 5., 6.), 0, 6 * wander(t, 9., 1.4) + 1.8 * wander(t, 3., 6.5)))
            target = Vector((-190, 0, 110)).lerp(Vector((90, -480, 45)), ease(p, .1, .95)) + tremble
            aim(cam, (150 + CRUISE * t, -3050, LEVEL), target, focal=focal, roll=.016 * wander(t, 4., .8))
            scale = .19 * cam.data.sensor_width / focal / 2
            barrels.location, barrels.scale = (0, 0, -.19), (scale, scale, scale)
        isle.pose(t)

    return pose


def bank(seconds: float) -> Pose:
    """Low over the hotels, then a steep turn to the right across the lagoon and out to sea."""
    day = daylight()
    isle = Island(day, visibility=HAZE)
    plane = craft.monoplane()
    crew = Aviator(plane, near=False)
    cap = cloud(day.sun, (300, 230, 130), seed=21, solid=False)
    cap.location = (-260, 460, 380)
    again(cap, (1900, -1500, 480), 1.8, veil=.16)
    again(cap, (900, -3200, 470), 2.0, veil=.22)
    cam = camera(30, 11)
    # Heading follows from the bank angle: a level turn at speed v turns at g tan(bank) / v.
    steps = 400
    time = np.linspace(-1.2, seconds + .1, steps)
    roll = np.array([.06 + .96 * ease(u, .55, 1.9) - .22 * ease(u, 3.2, 4.6) for u in time])
    speed = 52.
    heading = np.concatenate(([0], np.cumsum(-9.81 * np.tan((roll[1:] + roll[:-1]) / 2) / speed * np.diff(time))))
    heading += .20 - np.interp(0, time, heading)
    track = np.stack((np.cos(heading), np.sin(heading)), 1) * speed
    where = np.concatenate((np.zeros((1, 2)), np.cumsum((track[1:] + track[:-1]) / 2 * np.diff(time)[:, None], 0)))
    where += np.array((-215., -560.)) - np.array([np.interp(0, time, where[:, k]) for k in (0, 1)])

    def path(t: float) -> tuple[Vector, float, float]:
        x, y, h, r = (float(np.interp(t, time, v)) for v in (where[:, 0], where[:, 1], heading, roll))
        return Vector((x, y, 128 + 5 * ease(t, 1.5, seconds) + .3 * wander(t, 3.))), h, r

    def pose(q: float) -> None:
        t = q * seconds
        at, h, r = path(t)
        put(plane, at, h, .03 + .10 * ease(r, .1, 1.) + .008 * wander(t, 2.), r + .03 * wander(t, 5.))
        change = (path(t + .05)[2] - path(t - .05)[2]) / .1
        spin(plane, t, 2100, roll=min(1, .85 * change), pitch=.35 * ease(r, .1, 1.), yaw=.25 * change, throttle=.9)
        crew.sit(t, look=(-.55 * ease(q, .15, .45), -.12))
        # The camera ship flies the same turn a little late, higher and on the outside.
        behind, late, _ = path(t - .42)
        out = Vector((-sin(late), cos(late), 0))
        eye = behind - Vector((cos(late), sin(late), 0)) * 3.5 + out * (2.5 + 4.5 * q) + Vector((0, 0, 8.5 + 2. * q)) + shake(q, seconds, 8., 5)
        ahead = Vector((cos(h), sin(h), 0))
        aim(cam, eye, at + ahead * 7 + Vector((0, 0, -3.2)), focus=at, roll=-.28 * ease(r, .1, 1.), focal=30 - 2 * q)
        isle.pose(t)

    return pose


SCENES: dict[str, Callable[[float], Pose]] = {
    "horizon": horizon, "pilot": pilot, "approach": approach, "lookout": lookout, "bank": bank,
}


def setup(name: str) -> Pose:
    seconds = TAKES[name][1]
    pose = SCENES[name](seconds)
    pose(0)
    return pose
