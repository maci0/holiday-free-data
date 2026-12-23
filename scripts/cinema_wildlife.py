"""Takes that belong to animals: the gull at sunset, the shark scare, the piranha prank and the rats."""

from collections.abc import Callable, Sequence
from math import atan2, cos, pi, radians, sin, sqrt, tau
from typing import Any

import bpy
import cinema_people as people
import numpy as np
from cinema_buildings import pier
from cinema_fauna import gull, shark
from cinema_flora import Garden
from cinema_look import aim, budget, camera, grade, lens, shake, sky
from cinema_shapes import place
from cinema_shore import (
    OCEAN,
    TROPICAL,
    Sand,
    Spray,
    Surf,
    Wake,
    dusk_sky,
    grain,
    open_sea,
    submerge,
)
from cinema_shots import TAKES
from cinema_wardrobe import dress, hair
from mathutils import Matrix, Vector

Pose = Callable[[float], None]
Array = np.ndarray
G = 9.81


def ease(start: float, end: float, value: float) -> float:
    t = min(1., max(0., (value-start)/(end-start)))
    return t*t*(3-2*t)


def pulse(value: float, start: float, length: float, soft: float = .25) -> float:
    """Rise and fall between 0 and 1 over length, with soft as the share spent on each ramp."""
    t = (value-start)/length
    return ease(0, soft, t)*(1-ease(1-soft, 1, t))


def _dusk_camera(focal: float) -> bpy.types.Object:
    """Full-frame gate, as in the neighbouring takes of the evening opening."""
    data = bpy.data.cameras.new("Dusk camera")
    data.lens, data.clip_start = focal, .5
    camera = bpy.data.objects.new(data.name, data)
    scene = bpy.context.scene
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def seabird() -> Pose:
    """A gull passes the sinking sun, followed through a long lens from a boat that keeps pace."""
    seconds = TAKES["seabird"][1]
    sky = dusk_sky(.0012, pi/2)
    camera = _dusk_camera(150)
    view = camera.data
    view.dof.use_dof, view.dof.aperture_fstop = True, 6.3
    sea = open_sea(5.2, -pi/2-.38, swell=1.1, swell_period=8.5, swell_heading=-pi/2+.3, water=OCEAN, seed=5,
                   sun=sky.sun, reach=2600, foam=.5, rows=1200)
    bird = gull()
    bpy.context.scene.view_settings.exposure = -.35
    # A gull beats faster than a half-frame shutter at 15 pictures a second can hold.
    budget(shutter=.2)
    speed, beats, away = 5.2, 2.85, 9.0
    calls = tuple((at-5, length) for at, length in ((6.45, .42), (6.98, .42), (9.65, .55)))

    def pose(q: float) -> None:
        now = q*seconds
        sky.aim(.0010-.0042*q)
        ship = speed*now
        eye = Vector((ship, 0, 3.7+.05*sin(tau*.17*now+.6)))
        pan = radians(.55+.10*sin(tau*.23*now)+.05*sin(tau*.61*now+1))
        tilt = radians(.35+.09*sin(tau*.19*now+2)+.04*sin(tau*.53*now))
        camera.location = eye
        ahead = Vector((sin(pan)*cos(tilt), cos(pan)*cos(tilt), sin(tilt)))
        camera.rotation_euler = ahead.to_track_quat("-Z", "Y").to_euler()
        camera.rotation_euler.rotate_axis("Z", radians(.25*sin(tau*.13*now)))

        glide = pulse(now, 2.35, 1.75, .28)
        across = -.52+.86*ease(-.15, 1.1, q)+.05*sin(tau*.31*now)
        height = 3.72+.10*sin(tau*.16*now+.4)-.10*glide+.05*ease(.7, 1, q)
        call = sum(pulse(now, at, length, .3) for at, length in calls)
        # At eye level a gliding wing is a line, so the gull banks and shows its back.
        bank = .12*sin(tau*.21*now+.9)+.50*glide
        heave = bird.fly(beats*now+.18, effort=.82+.12*ease(.62, .75, q), glide=glide, bank=bank, call=call,
                         look=(-.10-.45*pulse(now, 2.5, 1.5), .04), tail=.22+.25*glide)
        bird.root.location = eye.x+across, away, height+heave
        bird.root.rotation_euler = bank, -.05-.03*sin(tau*.16*now), -.52+.24*q-.10*glide
        view.dof.focus_distance = (bird.root.location-eye).length
        sea.pose(5+now)

    return pose


class Plunge:
    """Water after a body goes in: a cavity that closes, ring waves and a patch of foam. An effect for Sea or Pool."""

    def __init__(self, at: Sequence[float], start: float, *, size: float = .5, height: float = .16, life: float = 4.) -> None:
        self.at, self.start, self.size, self.height, self.life = at, start, size, height, life

    def __call__(self, x: Array, y: Array, seconds: float) -> tuple[Array, Array, Array]:
        lift, foam, air = (np.zeros(len(x), np.float32) for _ in range(3))
        age = seconds-self.start
        if not 0 < age < 3*self.life:
            return lift, foam, air
        away = np.hypot(x-self.at[0], y-self.at[1])
        front = self.size+1.35*age
        near = np.nonzero(away < front+1.2)[0]
        r = away[near]
        hollow = np.exp(-(r/self.size)**2)*(sin(min(age/.42, 1)*tau)*_fade(-age/.35) if age < .42 else 0.)
        ring = np.cos(tau*(r-front)/.62)*np.exp(-((r-front+.25)/.62)**2)*_fade(-age/1.1)/np.sqrt(1+r)
        chop = grain(x[near], y[near], .8, 3)*np.exp(-(r/(self.size*1.8))**2)*_fade(-age/.9)
        lift[near] = self.height*(-1.5*hollow+ring+.18*chop)*min(1., age/.05)
        reach = self.size*(1.+1.5*sqrt(min(age, 1.6)))
        torn = r+.22*self.size*grain(x[near], y[near], .5, 1)+.10*self.size*grain(x[near], y[near], .13, 2)
        patch = np.clip((reach-torn)/(.5*reach), 0, 1)
        foam[near] = np.clip(patch*(1.25*_fade(-age/1.5)+.3*_fade(-age/self.life)), 0, 1)
        air[near] = np.clip(1.6*patch, 0, 1)*_fade(-age/(.6*self.life))
        return lift, foam, air


def _fade(value: float) -> float:
    return float(np.exp(value))


def _burst(at: Sequence[float], ahead: Sequence[float], start: float, length: float, *, rate: float, up: float, out: float,
           ring: float, seed: int, water: Any, size: tuple[float, float] = (.0028, .030)) -> Spray:
    """Crown of drops thrown for length seconds. up and out are speeds, ring the radius it leaves from."""

    def source(times: Array, dice: Array) -> tuple[Array, Array]:
        share = (times-start)/length
        born = (share >= 0) & (share < 1)
        angle = tau*dice[:, 0]
        away = np.stack((np.cos(angle), np.sin(angle), np.zeros(len(angle))), -1)
        # Sheets break into fingers, so drops cluster at a few angles.
        finger = .55+.45*np.cos(angle*9+seed)*np.cos(angle*4+2)
        rise = up*finger*(1-.6*share)*(.45+.75*dice[:, 1])
        push = out*(.35+dice[:, 2])*finger
        speed = away*push[:, None]+np.array((ahead[0], ahead[1], 0.))*(.9*dice[:, 3])[:, None]
        speed[:, 2] = rise
        begin = np.array((at[0], at[1], 0.))+away*(ring*(.7+.5*dice[:, 4]))[:, None]
        begin[:, 2] = np.where(born, water+.02, -99)
        return begin, speed

    return Spray(source, rate=rate, life=1.15, size=size, floor=-.12, seed=seed, name="Splash")


def haitauch() -> Pose:
    """A holidaymaker sprints down the pier and dives in. Then a fin comes by."""
    seconds = TAKES["haitauch"][1]
    day = sky("trade", azimuth=radians(212))
    grade(exposure=.05)
    cam = camera(48, fstop=5.6)

    def shoreline(x: Array) -> Array:
        return .055*np.clip(-2-x, 0, None)**2+.35*np.sin(.35*x+.6)

    def beach(x: Array, y: Array) -> Array:
        inland = shoreline(x)-y
        up = 1.7*np.tanh(.125*inland/1.7)
        down = -4.2*(1-np.exp(-.24*np.maximum(-inland, 0)/4.2))
        dry = np.clip(inland/2-.6, 0, 1)
        return np.where(inland > 0, up, down)+dry*(.016*grain(x, y, 1.3, 5)+.010*grain(x, y, .33, 4))

    def depth(x: Array, y: Array) -> Array:
        return -beach(x, y)

    end, along = Vector((-2.2, 5.5, .80)), Vector((cos(radians(40)), sin(radians(40)), 0))
    heading, length = people.facing(along.x, along.y), 13.5
    start = end-along*length
    place(pier(length, 1.6, seed=3, below=3.2, ropes=False), start, radians(40)-pi/2)

    leap, entry, flight = .475*seconds, .554*seconds, 2.7
    into = end+along*flight
    into.z = 0.
    diver = people.person("dario", eyes="brown")
    dress(diver, ["shorts"], colours={"shorts": "#b8402c"})
    hair(diver, "crew", "dark")

    fish = shark()
    fish.root.scale = (1.3,)*3
    enter, leave = .60*seconds, 1.02*seconds

    def cruise(now: float) -> tuple[float, float]:
        s = (now-enter)/(leave-enter)
        return 4.6-5.7*s, 4.3-1.05*s-.6*s*s

    wake = Wake(cruise, width=.13, spread=.34, rise=.035, foam=.8, life=3., start=enter+.35)
    surf = Surf(depth, (-26, -9, 26, 30), height=.15, period=5.2, heading=-pi/2+.1, slope=.125)
    plunge = Plunge(into, entry)
    sea = open_sea(4.6, -pi/2+.5, swell=.16, swell_period=5., swell_heading=-pi/2+.1, seed=11, water=TROPICAL, depth=depth,
                   sun=day.sun, effects=[surf, wake, plunge], clear=26)
    sand = Sand(beach, surf)
    crown = _burst(into, along*1.6, entry-.02, .16, rate=52000, up=3.9, out=1.5, ring=.26, seed=5, water=0.)
    jet = _burst(into+along*.35, along*.6, entry+.17, .20, rate=30000, up=5.2, out=.55, ring=.10, seed=8, water=0.)

    garden = Garden(seed=5, wind=4.6, heading=-pi/2+.5)
    garden.island((190, 760, 0), radius=130, peak=62, seed=3)
    garden.jungle((-420, 120), (-70, 230), height=24, seed=2)
    garden.litter((2, -2.5), (9, 4), leaves=.3)
    for material in bpy.data.materials:
        if not material.name.startswith(("Sea", "Splash")) and material.users and material.use_nodes:
            submerge(material, TROPICAL, visibility=11)

    def run(now: float) -> float:
        """Metres short of the end of the pier, speeding up all the way."""
        left = leap-now
        return -(4.3*left-.5*.42*left*left)

    def path(distance: float) -> tuple[float, float, float, float]:
        spot = end+along*distance
        return spot.x, spot.y, end.z, heading

    def dive(now: float) -> None:
        age = now-leap
        part = age/(entry-leap)
        lean = .35+1.95*ease(-.1, 1.15, part)
        fall = max(0., age-(entry-leap))
        rise = 1.42*min(age, .72)-.5*G*min(age, .72)**2
        hip = end+along*(4.05*min(age, .63)+2.6*(1-_fade(-fall*1.3))+.12)
        hip.z = end.z+.98+rise-(1.35*(1-_fade(-fall*2.2)) if fall else 0.)
        lean -= .75*ease(0, .8, fall)
        turn = Matrix.Rotation(heading, 3, "Z") @ Matrix.Rotation(lean, 3, "X")
        diver.place(hip, heading, lean=lean)
        spread = 1-ease(.05, .6, part)
        for side, sign in (("L", 1), ("R", -1)):
            diver.arm(side, hip+turn @ Vector((sign*.05, -.10-.25*spread, 1.08-.12*spread)), palm=turn @ Vector((-sign, 0, 0)),
                      fingers=turn @ Vector((0, 0, 1)), elbow=hip+turn @ Vector((sign*.6, -.1, .8)), blend=ease(-.05, .42, part))
            diver.hand(side, "flat")
            drive = spread if side == "R" else 0.
            diver.leg(side, flex=-.12+1.0*drive, knee=.06+1.2*drive+.25*(spread if side == "L" else 0.), ankle=-.8*(1-spread))
        diver.spine(bend=-.10+.22*sin(pi*min(1., part)))
        diver.neck(bend=-.25*spread-.1)

    def pose(q: float) -> None:
        now = q*seconds
        diver.reset()
        if now < leap:
            diver.run(run(now), path, step=1.15, start=.30)
        else:
            dive(now)
        diver.look(end+along*(6+flight)+Vector((0, 0, .3)))
        diver.breathe(now, rate=.6)
        diver.update()

        x, y = cruise(now)
        near, far = cruise(now-.05), cruise(now+.05)
        course = atan2(far[1]-near[1], far[0]-near[0])
        up = ease(enter+.1, enter+1.0, now)*(1-.8*ease(leave-.75, leave, now))
        fish.swim(1.05*now, power=.75, turn=.05*sin(now*1.3))
        # The swell carries the shark as it carries the water round it.
        level = float(sea.heights(np.linspace(x-.8, x+.8, 5), np.full(5, y), now, 1.2).mean())
        fish.root.location = x, y, level-1.05+.84*up+.012*sin(now*2.1)
        fish.root.rotation_euler = .05*sin(now*1.7), -.10*(1-up)*(1 if now < leave-1 else -1), course

        follow, found = ease(.05, .56, q), ease(.56, .74, q)
        runner = end+along*(max(run(now), -6.5) if now < leap else min(4.05*(now-leap), 2.9))
        target = Vector((runner.x*.86-.35, runner.y, 1.18-.35*ease(.45, .56, q)))
        prey = Vector((.62*x+.15, y, .10))
        eye = Vector((3.1-.6*follow, -6.0+.7*follow, 2.62-.55*found))+shake(q, seconds, 2.2, 4)
        aim(cam, eye, target.lerp(prey, found), focus=runner.lerp(Vector((x, y, 0)), found), focal=52+26*found)
        crown.pose(now)
        jet.pose(now)
        garden.sway(now)
        sand.pose(now)
        sea.pose(now)

    return pose


def setup(name: str) -> Pose:
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    lens()
    return {"seabird": seabird, "haitauch": haitauch}[name]()
