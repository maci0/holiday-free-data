"""Takes that belong to animals: the gull at sunset, the shark scare, the piranha prank and the rats."""

from collections.abc import Callable, Sequence
from math import atan2, ceil, cos, pi, radians, sin, sqrt, tau
from typing import Any

import bpy
import cinema_people as people
import numpy as np
from cinema_boats import dinghy
from cinema_broke import air
from cinema_buildings import (
    POOL_WATER,
    bungalow,
    hotel_entrance,
    palm_planter,
    pier,
    pool,
)
from cinema_fauna import Rat, gull, piranha, shark
from cinema_flora import Garden
from cinema_gear import deckchair, lounger, parasol, towel
from cinema_look import Sky, aim, budget, camera, grade, lens, shake, sky
from cinema_shapes import place
from cinema_shore import (
    OCEAN,
    POOL,
    TROPICAL,
    Pool,
    Sand,
    Spray,
    Surf,
    Wake,
    Water,
    dusk_sky,
    grain,
    open_sea,
    sand_material,
    submerge,
)
from cinema_shots import TAKES, count
from cinema_wardrobe import Garment, beard, dress, hair, hat, shoes
from mathutils import Matrix, Vector
from wildlife_props import BAIL, BUCKET, Bubbles, Bucket, Pour, mattress, spill

Pose = Callable[[float], None]
Array = np.ndarray
Spot = Sequence[float] | Vector
G = 9.81


def _scene() -> Any:
    return bpy.context.scene


def ease(start: float, end: float, value: float) -> float:
    t = min(1., max(0., (value-start)/(end-start)))
    return t*t*(3-2*t)


def pulse(value: float, start: float, length: float, soft: float = .25) -> float:
    """Rise and fall between 0 and 1 over length, with soft as the share spent on each ramp."""
    t = (value-start)/length
    return ease(0, soft, t)*(1-ease(1-soft, 1, t))


def _dusk_camera(focal: float) -> Any:
    """Full-frame gate, as in the neighbouring takes of the evening opening."""
    data = bpy.data.cameras.new("Dusk camera")
    data.lens, data.clip_start = focal, .5
    camera = bpy.data.objects.new(data.name, data)
    scene = _scene()
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def _show(spray: Spray, shown: bool) -> None:
    """A splash takes a few hundred megabytes even while all its drops have no size."""
    spray.object.hide_render = spray.object.hide_viewport = not shown


def _cut(name: str, q: float) -> float:
    """The moment halfway between two frames just before the first frame at or after q, so no open shutter sees both shots."""
    steps = count(name)-1
    return (ceil(q*steps)-.5)/steps


def _bare_thighs(person: people.Person, shorts: Garment, above: float) -> None:
    """Show the skin up to so far above the hem. A deep crouch draws the cloth back beyond the skin that is kept for a walk."""
    group = person.body.vertex_groups["covered"]
    hem = float(shorts.rest[:, 2].min())
    group.remove(np.flatnonzero(np.asarray(person.base)[:13380, 2] < hem+above).tolist())


def _strengthen(day: Sky, gain: float) -> None:
    """Raise the sun against the light of the sky."""
    sun = day.lamp.data if day.lamp else None
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy *= gain


def seabird() -> Pose:
    """A gull passes the sinking sun, followed through a long lens from a boat that keeps pace."""
    seconds = TAKES["seabird"][1]
    # `sunset` ends on this light, and `headland`, which follows, is a little redder and softer.
    sky = dusk_sky(.0012, pi/2, photo=.44, glow=(17., 2.5, .072), tint=(1., .53, .13), disc=55.)
    camera = _dusk_camera(150)
    view = camera.data
    view.dof.use_dof, view.dof.aperture_fstop = True, 6.3
    sea = open_sea(5.2, -pi/2-.38, swell=1.1, swell_period=8.5, swell_heading=-pi/2+.3, water=OCEAN, seed=5,
                   sun=sky.sun, reach=2600, foam=.5, rows=1200, blur=.01)
    # The grid hides the gaps between waves that let so low a sun through.
    sea.object.visible_shadow = False
    sky.glitter(sea, start=(60., 200.), strength=68.)
    bird = gull()
    grade(exposure=-1.6)
    # A gull beats faster than a half-frame shutter at 15 pictures a second can hold.
    budget(samples=64, shutter=.2)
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
        # Turned further away, the far wingtip would show in front of the bill as loose streaks.
        bird.root.location = eye.x+across, away, height+heave
        bird.root.rotation_euler = bank, -.05-.03*sin(tau*.16*now), -.27+.09*q-.12*glide
        view.dof.focus_distance = (bird.root.location-eye).length
        sea.pose(5+now)

    return pose


class Plunge:
    """Water after a body goes in: a cavity that closes, ring waves and a patch of foam. An effect for Sea or Pool.

    Foam lasts longer in the sea than in a pool, so give a short life there.
    """

    def __init__(self, at: Spot, start: float, *, size: float = .5, height: float = .16, life: float = 4., foam: float = 1.) -> None:
        self.at, self.start, self.size, self.height, self.life, self.foam = at, start, size, height, life, foam

    def __call__(self, x: Array, y: Array, seconds: float) -> tuple[Array, Array, Array]:
        lift, foam, air = (np.zeros(len(x), np.float32) for _ in range(3))
        age = seconds-self.start
        if not 0 < age < max(5., 3*self.life):
            return lift, foam, air
        away = np.hypot(x-self.at[0], y-self.at[1])
        front = self.size+1.35*age
        near = np.nonzero(away < front+1.2)[0]
        r = away[near]
        hollow = np.exp(-(r/self.size)**2)*(sin(min(age/.42, 1)*tau)*_fade(-age/.35) if age < .42 else 0.)
        # The water that rushes back into the hole breaks up into lumps instead of rising as a dome.
        hollow = np.where(hollow < 0, hollow*np.clip(.16+.55*grain(x[near], y[near], .30, 7)+.30*grain(x[near], y[near], .13, 8), 0, 1.1), hollow)
        ring = np.cos(tau*(r-front)/.62)*np.exp(-((r-front+.25)/.62)**2)*_fade(-age/1.1)/np.sqrt(1+r)
        chop = grain(x[near], y[near], .8, 3)*np.exp(-(r/(self.size*1.8))**2)*_fade(-age/.9)
        lift[near] = self.height*(-1.5*hollow+ring+.18*chop)*min(1., age/.05)
        reach = self.size*(1.+1.5*sqrt(min(age, 1.6)))
        torn = r+.22*self.size*grain(x[near], y[near], .5, 1)+.10*self.size*grain(x[near], y[near], .13, 2)
        patch = np.clip((reach-torn)/(.5*reach), 0, 1)
        # Lace opens in the foam from the first moment, or the patch looks like whipped cream.
        lace = np.clip(.50+.36*grain(x[near], y[near], .34, 4)+.26*grain(x[near], y[near], .12, 6), .04, 1)
        foam[near] = np.clip(self.foam*patch*lace*(1.15*_fade(-age/min(1.3, 1.6*self.life))+.3*_fade(-age/self.life)), 0, 1)
        air[near] = np.clip(1.6*patch, 0, 1)*_fade(-age/(.6*self.life))
        return lift, foam, air


def _fade(value: float) -> float:
    return float(np.exp(value))


def _burst(at: Spot, ahead: Spot, start: float, length: float, *, rate: float, up: float, out: float,
           ring: float, seed: int, water: Any, size: tuple[float, float] = (.0028, .030)) -> Spray:
    """Crown of drops thrown for length seconds. up and out are speeds, ring the radius it leaves from."""

    def source(times: Array, dice: Array) -> tuple[Array, Array]:
        share = (times-start)/length
        born = (share >= 0) & (share < 1)
        angle = tau*dice[:, 0]
        away = np.stack((np.cos(angle), np.sin(angle), np.zeros(len(angle))), -1)
        # A crown is ragged: a few tall fingers of unequal height and gaps where hardly any water rises.
        finger = np.clip(.56+.30*np.cos(7*angle+seed)*np.cos(2*angle+1.3*seed)+.20*np.cos(13*angle+2.1*seed)+.18*np.cos(3*angle-seed), .12, 1)
        # Most drops fly side by side in a thin curtain, the others are torn off it.
        sheet = dice[:, 5] < .6
        rise = up*finger*(1-.6*share)*np.where(sheet, .95+.10*dice[:, 1], .45+.75*dice[:, 1])
        push = out*np.where(sheet, .80+.08*dice[:, 2], .35+dice[:, 2])*finger
        speed = away*push[:, None]+np.array((ahead[0], ahead[1], 0.))*(.9*dice[:, 3])[:, None]
        speed[:, 2] = rise
        begin = np.array((at[0], at[1], 0.))+away*(ring*np.where(sheet, .97+.06*dice[:, 4], .7+.5*dice[:, 4]))[:, None]
        begin[:, 2] = np.where(born, water+.02, -99)
        return begin, speed

    return Spray(source, rate=rate, life=1.15, size=size, floor=-.12, seed=seed, name="Splash", span=(start, start+length))


def haitauch() -> Pose:
    """A holidaymaker sprints down the pier and dives in. Then a fin comes by."""
    seconds = TAKES["haitauch"][1]
    day = sky("trade", azimuth=radians(212))
    # Blue over the grey bank of cloud that rings this sky. The camera sees only its lowest six degrees, where a brighter
    # haze would be blank white. At this turn the sea mirrors blue sky and stays turquoise.
    air(day, (.20, .37, .68), radians(9), .65, lit=(1.4, 1.4, 1.33), turn=radians(80))
    _strengthen(day, 1.12)
    grade(exposure=.2)
    # The camera pans with the runner, and a longer shutter smears the whole pier.
    budget(samples=64, bounces=6, shutter=.22)
    # The sea lets shadow and diffuse rays pass straight through and carries its light pattern itself, so traced caustics
    # would only add noise. One bend into the water, one out of a drop and a spare are all the refraction there is.
    cycles = _scene().cycles
    cycles.caustics_reflective = cycles.caustics_refractive = False
    cycles.transmission_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = 4, 2, 2
    cam = camera(48, fstop=5.6)

    def shoreline(x: Array) -> Array:
        return .055*np.clip(-2-x, 0, None)**2+.35*np.sin(.35*x+.6)

    def beach(x: Array, y: Array) -> Array:
        inland = shoreline(x)-y
        up = 1.7*np.tanh(.125*inland/1.7)
        # Deep enough at the end of the pier for a dive, and for the clear water there to be turquoise.
        down = -4.2*(1-np.exp(-.42*np.maximum(-inland, 0)/4.2))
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
    diver = people.person("dario", eyes="brown", detail=1)
    dress(diver, ["swimshorts"], colours={"swimshorts": "#b8402c"})
    hair(diver, "crew", "dark", strands=.5)

    fish = shark()
    fish.root.scale = (1.3,)*3
    enter, leave = .60*seconds, 1.02*seconds

    def cruise(now: float) -> tuple[float, float]:
        s = (now-enter)/(leave-enter)
        return 4.6-5.7*s, 4.3-1.05*s-.6*s*s

    wake = Wake(cruise, width=.13, spread=.34, rise=.035, foam=.42, life=3., start=enter+.35)
    surf = Surf(depth, (-26, -9, 26, 30), height=.15, period=5.2, heading=-pi/2+.1, slope=.125)
    plunge = Plunge(into, entry)
    sea = open_sea(4.6, -pi/2+.5, swell=.16, swell_period=5., swell_heading=-pi/2+.1, seed=11, water=TROPICAL, depth=depth,
                   sun=day.sun, effects=[surf, wake, plunge], clear=26)
    # Under water the sand has to be the floor that the colour of the bay assumes. submerge() can only dim a material that
    # has haze on it, not colour it, and over this beach the air is clear anyway.
    sand = Sand(beach, surf, material=sand_material(wet=TROPICAL.floor, visibility=None))
    # A pixel is 2 cm here. Larger drops look like beads, finer ones are lost.
    crown = _burst(into, along*1.6, entry-.02, .16, rate=320000, up=7., out=2.1, ring=.26, seed=5, water=0., size=(.005, .016))
    jet = _burst(into+along*.35, along*.6, entry+.17, .20, rate=170000, up=7.2, out=.7, ring=.12, seed=8, water=0., size=(.005, .016))

    garden = Garden(seed=5, wind=4.6, heading=-pi/2+.5)
    garden.island((190, 760, 0), radius=130, peak=62, seed=3)
    garden.jungle((-420, 120), (-70, 230), height=24, seed=2)
    garden.litter((2, -2.5), (9, 4), leaves=.3)
    moored, berth = dinghy(), (-9., 40.)
    # submerge() tints only the way from the bottom to the eye. The bay also counts the way of the sun down to it, and
    # with 1.93 times the fade both have the same colour from .6 to 4 m of depth.
    shallows = Water((1.93*TROPICAL.fade[0], 1.93*TROPICAL.fade[1], 1.93*TROPICAL.fade[2]), TROPICAL.deep, TROPICAL.floor)
    for material in bpy.data.materials:
        if not material.name.startswith(("Sea", "Splash")) and material.users and material.use_nodes:
            submerge(material, shallows, visibility=1e5)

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
            # The arms come up past the front. Straight from hanging to overhead a hand could turn over either way.
            diver.arm(side, hip+turn @ Vector((sign*.20, -.52, .60)), palm=turn @ Vector((-sign, 0, 0)),
                      fingers=turn @ Vector((0, -1, 0)), elbow=hip+turn @ Vector((sign*.5, 0, .25)), blend=ease(-.05, .26, part))
            diver.arm(side, hip+turn @ Vector((sign*.05, -.10-.25*spread, 1.08-.12*spread)), palm=turn @ Vector((-sign, 0, 0)),
                      fingers=turn @ Vector((0, 0, 1)), elbow=hip+turn @ Vector((sign*.6, -.1, .8)), blend=ease(.10, .46, part))
            diver.hand(side, "flat")
            drive = spread if side == "R" else 0.
            diver.leg(side, flex=-.12+1.0*drive, knee=.06+1.2*drive+.25*(spread if side == "L" else 0.), ankle=-.8*(1-spread))
        diver.spine(bend=-.10+.22*sin(pi*min(1., part)))
        diver.neck(bend=-.25*spread-.1)

    def pose(q: float) -> None:
        now = q*seconds
        diver.reset()
        # The last stride carries on into the leap.
        diver.mix(ease(leap, leap+.16, now), lambda: diver.run(run(now), path, step=1.15, start=.30), lambda: dive(now))
        diver.look(end+along*(6+flight)+Vector((0, 0, .3)))
        diver.breathe(now, rate=.6)
        diver.update()

        x, y = cruise(now)
        near, far = cruise(now-.05), cruise(now+.05)
        course = atan2(far[1]-near[1], far[0]-near[0])
        up = ease(enter+.1, enter+1.0, now)*(1-.8*ease(leave-.75, leave, now))
        fish.swim(1.05*now, power=.75, turn=.05*sin(now*1.3))
        # The swell carries the shark as it carries the water round it.
        level = float(sea.heights(np.linspace(x-.8, x+.8, 5), np.full(5, y), now, 1.2, [surf]).mean())
        fish.root.location = x, y, level-1.05+.84*up+.012*sin(now*2.1)
        fish.root.rotation_euler = .05*sin(now*1.7), -.10*(1-up)*(1 if now < leave-1 else -1), course

        follow, found = ease(.05, .56, q), ease(.56, .74, q)
        runner = end+along*(max(run(now), -6.5) if now < leap else min(4.05*(now-leap), 2.9))
        target = Vector((runner.x*.86-.35, runner.y, 1.18-.35*ease(.45, .56, q)))
        prey = Vector((.62*x+.15, y, .10))
        eye = Vector((3.1-.6*follow, -6.0+.7*follow, 2.62-.55*found))+shake(q, seconds, 2.2, 4)
        aim(cam, eye, target.lerp(prey, found), focus=runner.lerp(Vector((x, y, 0)), found), focal=52+26*found)
        for spray in (crown, jet):
            _show(spray, entry-.05 < now < entry+1.55)
            spray.pose(now)
        garden.sway(now)
        rise, bow, beam = sea.heights(np.array([berth[0], berth[0]-1.2, berth[0]]), np.array([berth[1], berth[1], berth[1]+.6]), now, 1.2)
        moored.ride(*berth, pi-.35+.10*sin(now*.4), float(rise), .6*float(bow-rise)/1.2, .5*float(beam-rise)/.6)
        sand.pose(now)
        sea.pose(now)

    return pose


class Trail:
    """Smooth route through ground points, read by distance. It runs on straight past both ends."""

    def __init__(self, points: Sequence[tuple[float, float]]) -> None:
        rows = np.array([(2*points[0][0]-points[1][0], 2*points[0][1]-points[1][1]), *points,
                         (2*points[-1][0]-points[-2][0], 2*points[-1][1]-points[-2][1])])
        dense = []
        for k in range(1, len(rows)-2):
            a, b, c, d = rows[k-1:k+3]
            for u in np.linspace(0, 1, 40, endpoint=False):
                dense.append(.5*(2*b+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(3*b-a-3*c+d)*u**3))
        self.line = np.array([*dense, rows[-2]])
        self.far = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(self.line, axis=0).T))))
        self.length = float(self.far[-1])

    def at(self, distance: float) -> Array:
        inside = min(max(distance, 0.), self.length)
        spot = np.array([np.interp(inside, self.far, self.line[:, k]) for k in (0, 1)])
        if distance < 0:
            return spot+distance*_unit(self.line[1]-self.line[0])
        return spot+(distance-inside)*_unit(self.line[-1]-self.line[-2])

    def __call__(self, distance: float) -> tuple[Vector, float]:
        spot, way = self.at(distance), self.at(distance+.03)-self.at(distance-.03)
        return Vector((float(spot[0]), float(spot[1]), 0.)), atan2(way[1], way[0])


def _unit(way: Array) -> Array:
    return way/max(1e-9, float(np.hypot(*way)))


def _brake(now: float, start: float, speed: float, length: float, over: float = .30) -> tuple[float, float]:
    """Distance run at a steady speed that eases to a stop at length, and the time of the stop."""
    slow = speed*over/2
    arrive = start+(length-slow)/speed
    if now < arrive:
        return speed*(now-start), arrive+over
    k = min(1., (now-arrive)/over)
    return length-slow+slow*(2*k-k*k), arrive+over


def ratten() -> Pose:
    """A guest leaves the Hotel Belvedere in good order. Five rats leave after him in none."""
    seconds = TAKES["ratten"][1]
    day = sky("afternoon", azimuth=radians(214))
    # A dim picture whose sunlit wall still comes near white.
    _strengthen(day, 1.4)
    grade(exposure=-1.)
    # Half a frame of blur smears the fur of a rat that only turns its head.
    budget(samples=64, shutter=.3)
    cam = camera(30, fstop=5.6)
    front, slide = hotel_entrance()
    place(front)

    def ground(x: float, y: float) -> float:
        if y > -.55:
            return .338 if abs(x) < .85 and -.52 < y < .30 else .32
        return .16 if y > -.95 else 0.

    garden = Garden(seed=9, wind=2.2, heading=.4)
    garden.ground((60, 50), lambda x, y: -.03-.02*np.clip(np.hypot(x/9, (y+3)/9)-1, 0, 4), "sand", center=(0, 0))
    for side in (-1, 1):
        garden.hedge([(side*5.75, .5), (side*13., 1.6)], height=2.3, width=.9)
        garden.palm((side*7.6, 3.2, 0), height=8.4+.7*side, lean=.8*side)
        garden.palm((side*10.4, 5.8, 0), height=7.2, lean=-.6*side)
        garden.bush((side*4.5, -.62, 0), .55, .75, flower="hibiscus")
        garden.tree((side*13., 9., 0), "almond", height=8.)

    guest = people.person("bruno", eyes="brown")
    dress(guest, "trench")
    shoes(guest, "lace", "#2a1a12")
    hair(guest, "side_part", "salt", under=.72)
    hat(guest, "fedora")
    # Footfalls are timed so that one lands on each step.
    pace, first, last = .67, 4.0, -1.36

    def leave(distance: float) -> tuple[float, float, float, float]:
        y = first-distance
        x = .02+.66*ease(0, 1, (first-y)/(first-last))
        return x, y, ground(x, y), 0.

    walk = people.march(leave, 1.35, first-last, count=round((first-last)/pace)+1, seconds=5.2)
    stop = people.stance((*leave(0.)[:3],), 0.)
    spot = leave(first-last)
    aside = [people.Step("L", 8.02, 8.26, (spot[0]+.62, last-.04, 0.), .10), people.Step("R", 8.16, 8.44, (spot[0]+.40, last-.02, 0.), -.25),
             people.Step("L", 8.92, 9.18, (spot[0]+1.02, last-.10, 0.), -.35), people.Step("R", 9.10, 9.40, (spot[0]+.82, last-.16, 0.), -.65)]

    class Runner:
        def __init__(self, coat: str, size: float, door: float, speed: float, gallop: float, route: Sequence[tuple[float, float]]) -> None:
            seed = len(rats)+1
            self.rat, self.speed, self.gallop = Rat(coat, seed, 38000), speed, gallop
            self.rat.root.scale = (size,)*3
            self.trail = Trail([(-1.7, 2.9), (-.75, 2.0), *route])
            inside = np.nonzero(self.trail.line[:, 1] < 1.05)[0][0]
            self.start = door-float(self.trail.far[inside])/speed

        def pose(self, now: float) -> float:
            """Run the route, settle, and return the seconds since the stop."""
            travel, stopped = _brake(now, self.start, self.speed, self.trail.length)
            self.rat.run(self.trail, max(travel, -.4), gallop=self.gallop, ground=ground, clock=now, look=(.12*sin(now*5.1), 0.))
            return now-stopped

    rats: list[Runner] = []
    for kind in (("brown", 1.22, 6.95, 1.35, 1., [(-.30, 1.0), (-.42, .1), (-.50, -.75), (-.70, -1.2), (-.60, -1.52)]),
                 ("grey", 1.30, 7.50, 1.02, 0., [(-.05, 1.0), (.06, .1), (.02, -.9), (-.20, -1.65), (-.42, -2.18)]),
                 ("russet", 1.12, 8.00, 1.42, 1., [(.22, 1.0), (.36, .1), (.42, -.8), (.20, -1.6), (.55, -2.3), (1.5, -2.9), (2.4, -3.1)]),
                 ("sable", 1.18, 8.55, 1.10, 0., [(-.22, 1.0), (-.10, .1), (.26, -.75), (.34, -1.32), (.20, -1.62)]),
                 ("brown", 1.10, 9.32, 1.05, 0., [(.02, 1.0), (.16, .3), (.44, -.32)])):
        rats.append(Runner(*kind))
    lead, hero, _, third, tail = rats
    to_guest, to_rats = _cut("ratten", .44), _cut("ratten", .61)

    def pose(q: float) -> None:
        now = q*seconds
        slide(ease(.06, .18, q)*(1-ease(.73, .84, q)))

        guest.reset()
        if now < 7.6:
            guest.steps(now, walk, stop)
        else:
            guest.steps(now, aside, people.settled(walk, stop), lift=.13, arms=.5)
        up = pulse(now, 4.55, 1.3, .35)
        body = guest_at(now)
        # He settles his collar on the way down.
        guest.arm("R", body+Vector((-.07, -.23, 1.31)), palm=(.35, .9, .1), fingers=(.55, .15, .8), elbow=body+Vector((-.45, -.05, .9)), blend=up)
        guest.hand("R", "pinch", up)
        startled = ease(7.75, 8.0, now)
        guest.look(Vector((.1, -1.2, .1)).lerp(Vector((-.4, -8, 1.5)), 1-startled), head=.7)
        guest.spine(bend=.22*startled, twist=-.1*startled)
        guest.arm("L", body+Vector((.42, -.30, 1.12)), palm=(0, -.3, -1), elbow=body+Vector((.9, .2, 1.2)), blend=.8*startled)
        guest.hand("L", "open", startled)
        guest.face(brow_up=.8*startled, wide=.6*startled, jaw=.35*startled, smile=.3*(1-startled), blink=people.blinks(now, seed=3))
        guest.breathe(now)
        guest.update()

        for index, runner in enumerate(rats):
            rest = runner.pose(now)
            if rest <= 0 or runner is rats[2]:
                continue
            settle = min(1., rest/.4)
            if runner is hero:
                up = ease(.35, .85, rest)
                runner.rat.stand(settle=settle, rear=up, sniff=.4+.6*up, clock=now, look=(.10*sin(now*1.9), -.10*up), ears=(.2, .1))
            elif runner is lead:
                up = ease(.3, .7, rest)
                runner.rat.stand(settle=settle, rear=.85*up, wash=ease(.7, 1., rest), clock=now, look=(.1, .1))
            elif runner is third:
                runner.rat.stand(settle=settle, sniff=1., crouch=.3, clock=now, look=(.5*sin(now*2.3), .15))
            elif runner is tail:
                runner.rat.stand(settle=settle, sniff=.8, rear=.35*ease(.5, .9, rest), clock=now, look=(-.35+.2*sin(now*2.9), -.1))
            assert index < 5

        if q < to_guest:
            s = ease(0, 1, q/.44)
            aim(cam, Vector((-1.5-1.2*s, -11.4+4.7*s, 3.3-1.0*s))+shake(q, seconds, .8, 2), (0, 0, 3.45-1.65*s), focus=(0, -.2, 1.4), focal=23.5+6*s)
        elif q < to_rats:
            s = (q-.44)/.17
            aim(cam, Vector((-2.62+.55*s, -5.5+.35*s, 1.75-.25*s))+shake(q, seconds, 1.2, 3), (.42+.10*s, -.9-.25*s, 1.16), focus=body+Vector((0, 0, 1.4)), focal=35)
        else:
            s = (q-.61)/.39
            near = hero.rat.root.location+Vector((0, -.03, .10))
            eye = Vector((-.62+.03*s, -3.02+.10*s, .20+.36*(1-ease(.12, .55, s))))+shake(q, seconds, .5, 6)
            aim(cam, eye, Vector((.34-.30*ease(.45, .95, s), 0, .34-.02*s)), focus=near.lerp(Vector((0, -.4, .3)), 1-ease(.35, .7, s)), focal=26)
        garden.sway(now)

    def guest_at(now: float) -> Vector:
        done = min(1., max(0., (now-1.35)/5.1))
        x, y, z, _ = leave((first-last)*done)
        return Vector((x+.88*ease(8.0, 9.4, now), y, z))

    return pose


def _fish_frame(spot: Vector, way: Vector, roll: float = 0.) -> Matrix:
    """World frame of an animal at a point with its nose along a direction."""
    turn = Matrix.Rotation(atan2(way.y, way.x), 4, "Z") @ Matrix.Rotation(-atan2(way.z, max(1e-6, way.xy.length)), 4, "Y")
    return Matrix.Translation(spot[:]) @ turn @ Matrix.Rotation(roll, 4, "X")


def piranhas() -> Pose:
    """A prankster empties a bucket of piranhas into the pool, and a guest leaves his mattress in a hurry."""
    seconds = TAKES["piranhas"][1]
    level, wide, long = POOL_WATER, 4.5, 5.5
    to_bucket, to_school, to_guest = (_cut("piranhas", q) for q in (.22, .546, .715))
    day = sky("trade", azimuth=radians(205))
    # The pale basin throws light into every shadow. A stronger sun at a lower exposure brings the contrast back.
    _strengthen(day, 1.2)
    grade(exposure=-.4)
    # Half a frame of blur would wipe the guest's face off while he flails.
    budget(samples=64, shutter=.26)
    cam = camera(24, fstop=5.6)
    place(pool(2*wide, 2*long, 1.3, seed=4))

    # Surroundings. The high view looks across the far left corner, the pouring shot looks along +Y.
    for at, turn in (((-8.4, 15.2, 0), .05), ((-.6, 15.8, 0), 0.), ((7.4, 15.5, 0), -.04)):
        place(bungalow(seed=3 if at[0] < 0 else 5), at, turn)
    shade_red = parasol(tilt=.12)
    sling = deckchair()
    for at, turn in (((-7.4, 4.7, 0), .9), ((-6.2, 7.9, 0), .35), ((7.4, 4.6, 0), -1.1), ((7.9, -4.3, 0), -1.9)):
        place(sling, at, turn)
    place(shade_red, (-7.5, 6.5, 0), .6)
    place(shade_red, (8.3, 6.3, 0), -.8)
    place(lounger(pad=(.70, .67, .58)), (-2.4, 8.3, 0), .12)
    place(lounger(.75, pad=(.70, .67, .58)), (1.2, 8.5, 0), -.1)
    place(towel(length=1.6), (-6.6, 1.2, .004), 1.35)
    pot = palm_planter()
    for at in ((-5.9, 6.6, 0), (5.7, 7.1, 0), (-6.3, -2.9, 0)):
        place(pot, at, at[0])
    garden = Garden(seed=4, wind=2.6, heading=.5)

    def lawn(x: Array, y: Array) -> Array:
        under = np.clip(np.minimum(9.6-np.abs(x), 10.6-np.abs(y))/.15, 0, 1)
        return -.035-2.2*under

    garden.ground((90, 90), lawn, "meadow", center=(0, 4))
    garden.meadow((-13.4, 4), (7., 15.), height=.05, style="lawn", coarse=True)
    garden.meadow((-3, 12.4), (26, 3.0), height=.05, style="lawn", coarse=True)
    garden.hedge([(-16, 12.2), (-12.6, 12.0)], height=1.5, width=.8)
    garden.hedge([(-22, 23), (22, 23)], height=3.2, width=1.4)
    for x, y, high in ((-11.4, 11.7, 8.2), (-4.6, 12.2, 9.4), (3.4, 12.0, 8.6), (10.9, 11.6, 9.0), (-13.8, 5.2, 7.8), (-2.2, 21.5, 11.)):
        garden.palm((x, y, 0), height=high, detail="far")
    for x, flower in ((-9.6, "hibiscus"), (1.4, "bougainvillea"), (6.0, "hibiscus")):
        garden.bush((x, 12.0, 0), .75, 1.0, flower=flower)
    greens = [thing for thing in bpy.data.objects if "Instances" in thing.modifiers]

    # The prankster walks in along y = .95 and stops with his toes at the coping.
    prank = people.person("victor", eyes="blue", brow="bushy", detail=1, skin="middleage_caucasian_male", age=.7, shadow=1.,
                          hair=(.05, .03, .018))
    _bare_thighs(prank, dress(prank, ["swimshorts"], colours={"swimshorts": "#2f6f8f"})["swimshorts"], .24)
    # Melanin, redness and share of white strands.
    hair(prank, "swept", (.76, .45, .10), strands=.5)
    beard(prank, "beard", (.80, .45, .14), length=.018)
    west = people.facing(-1, 0)

    def arrive(distance: float) -> tuple[float, float, float]:
        return 9.55-distance, .95, west

    walk = people.march(arrive, -.35, 4.68, count=7, seconds=4.0)
    begin = people.stance((9.55, .95, 0), west)
    spot = Vector((9.55-4.68, .95, 0))
    pail, full, thick = Bucket(), .245, .0135
    grip_at = Vector((4.33, .93, 1.13))

    def tilt(now: float) -> float:
        return radians(105)*ease(4.10, 5.02, now)

    def bail(now: float) -> tuple[Vector, Vector]:
        """Where the hand holds the bail, from the middle of the rim, and the way the wire runs there.

        The bail is shorter than the rim is wide. Beyond a right angle the wall would rise into the hand and forearm, so
        the bail swings forward over the mouth and the hand slides down it to the near side.
        """
        slide, swing = radians(90-58*ease(4.10, 4.75, now)), .48*tilt(now)
        side, high = -(BUCKET[1]+.014)*cos(slide), BAIL*sin(slide)**.8
        rise = .8*BAIL*cos(slide)
        return Vector((-high*sin(swing), side, high*cos(swing))), Vector((-rise*sin(swing), .199*sin(slide), rise*cos(swing)))

    def tipped(now: float, held: Vector, turn: float) -> Matrix:
        """Frame of the bucket under the hand on its bail."""
        return Matrix.Translation((held-Matrix.Rotation(turn, 3, "Z") @ bail(now)[0])[:]) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(-tilt(now), 4, "Y")

    def gripped(now: float) -> Vector:
        return grip_at+Vector((.05*ease(4.10, 5.02, now), 0, -BAIL+.02*ease(4.10, 5.02, now)))+bail(now)[0]

    def poured(now: float) -> Matrix:
        return tipped(now, gripped(now), 0.)

    def lip(now: float) -> tuple[Vector, Vector]:
        frame = poured(now)
        return frame @ Vector((-BUCKET[1]+.004, 0, .002)), Vector((-.75, 0, -.1))

    def flow(now: float) -> float:
        return pulse(now, 4.40, .66, .25)

    stream = Pour(lip, flow, .46, .115)
    entry = Vector((3.86, .93, level))

    def drops(times: Array, dice: Array) -> tuple[Array, Array]:
        table = np.linspace(4.40, 5.10, 30)
        lips = np.array([lip(float(t))[0][:] for t in table])
        begin_at = np.stack([np.interp(times, table, lips[:, k]) for k in range(3)], -1)
        born = (times > 4.42) & (times < 5.08)
        begin_at += np.stack((.03*(dice[:, 0]-.5), .24*(dice[:, 1]-.5), np.where(born, 0., -99.)), -1)
        return begin_at, np.stack((-.45-.75*dice[:, 2], .7*(dice[:, 3]-.5), .55*(dice[:, 4]-.35)), -1)

    loose = Spray(drops, rate=9000, life=.6, size=(.0015, .009), floor=level-.05, seed=6, name="Splash")

    # The guest dozes on a mattress with his head to the far left. Its own +X is his left, away from the lens.
    guest = people.person("bruno", eyes="brown", label="Guest", detail=1)
    _bare_thighs(guest, dress(guest, ["swimshorts"], colours={"swimshorts": "#b23a2a"})["swimshorts"], .24)
    hair(guest, "fringe", "dark", strands=.5)
    raft = mattress()
    crown_way = Vector((-.93, .36, 0)).normalized()
    raft_turn = atan2(crown_way.y, crown_way.x)-pi/2
    side = Vector((-crown_way.y, crown_way.x, 0))*-1
    head_to, feet_to = people.facing(crown_way.x, crown_way.y), people.facing(-crown_way.x, -crown_way.y)
    toward_raft = people.facing(-side.x, -side.y)
    tip_from = 7.80
    fall_at = 8.15

    def raft_frame(now: float) -> Matrix:
        s = now/seconds
        middle = Vector((-1.62-.42*s, .22+.22*s, level))
        rock = .018*sin(now*1.9)+.012*sin(now*3.1+1)
        rock += .10*sin(now*9.)*pulse(now, 7.25, .75, .4)
        flip = ease(tip_from, fall_at, now)*(1-ease(8.32, 8.86, now))
        after = max(0., now-8.78)
        rock += 1.75*flip-.24*sin(after*7.)*_fade(-after*1.7)
        middle += side*(.10*flip)-side*.16*ease(8.2, 9.2, now)
        middle.z += .27*sin(min(rock, pi/2)) if rock > .1 else 0.
        middle.z += .012*sin(now*2.3)-.010*(1-flip)
        return (Matrix.Translation(middle[:]) @ Matrix.Rotation(raft_turn, 4, "Z") @ Matrix.Rotation(rock, 4, "Y")
                @ Matrix.Rotation(.014*sin(now*1.5+.7), 4, "X"))

    left_from = raft_frame(fall_at).translation
    went_in = Vector((left_from.x, left_from.y, 0))+side*.72
    ripples = [Plunge((x, y), at, size=.10, height=.022, life=.7, foam=0.) for x, y, at in
               ((-1.2, -.75, 7.25), (-2.5, -.55, 7.55), (-.75, .3, 7.72), (-2.9, .1, 9.05), (-1.0, -.7, 9.3), (-2.2, -.85, 9.62))]
    water = Pool((-wide, -long, wide, long), 1.2, level=level, sun=day.sun, height=.022, seed=3,
                 effects=[Plunge(entry, 4.83, size=.19, height=.045, life=.5, foam=.6), Plunge(entry+Vector((.24, .03, 0)), 5.05, size=.17, height=.03, life=.5, foam=.5),
                          Plunge(went_in, fall_at, size=.52, height=.15, life=.7, foam=.7), *ripples])
    foot = _burst(entry, (-.5, 0), 4.82, .40, rate=16000, up=1.5, out=.9, ring=.12, seed=3, water=level, size=(.0015, .011))
    # A pixel is 5 mm here, and drops wider than a few pixels look like beads.
    crown = _burst(went_in, side*.4, fall_at-.03, .20, rate=300000, up=3.3, out=1.5, ring=.30, seed=9, water=level, size=(.0018, .010))

    # Nine fish: in the bucket, down with the water, then as a school under the mattress.
    size, order = .82, np.random.default_rng(12)
    school = [piranha(seed=k) for k in range(9)]
    luck = order.random((9, 6))
    slots = np.stack((np.linspace(.50, -.62, 9), (luck[:, 0]-.5)*.62, (luck[:, 1]-.5)*.40), -1)
    for one in school:
        one.root.scale = (size,)*3
        one.root.rotation_mode = "QUATERNION"

    def lead(now: float) -> Vector:
        """Middle of the school in the underwater shot, at 2 m/s."""
        s = now-5.46
        return Vector((1.75-2.02*s, .72-.13*s+.05*sin(s*3), -.60+.05*s))

    def in_bucket(k: int, now: float, frame: Matrix, fill: float) -> Matrix:
        upper = k < 4
        spin = (1 if upper else -1)*(1.5+.4*luck[k, 2])*now+tau*(k % 4)/4+.4*luck[k, 3]
        reach = 0. if k == 8 else (.090 if upper else .080)
        deep = .050+.012*sin(now*2.6+k) if upper else (.125 if k < 8 else .20)
        here = Vector((reach*cos(spin), reach*sin(spin), -BUCKET[2]+fill-deep))
        # As the pail tips, everything slides to the lip.
        slide = ease(.45, 1.05, tilt(now))
        here = here.lerp(Vector((-BUCKET[1]+.07, .11*(luck[k, 4]-.5), -.05-.02*(k % 3))), slide*.85)
        ahead = Vector((-sin(spin), cos(spin), 0))*(1 if upper else -1)
        ahead = ahead.lerp(Vector((-1, .5*(luck[k, 5]-.5), .1)), slide)
        return frame @ _fish_frame(here, ahead, .25*sin(now*3+k)+(.5 if upper else 0.))

    def falling_fish(k: int, now: float) -> Matrix:
        gone = 4.52+.052*k
        at, speed = lip(gone)
        age = now-gone
        speed = speed+Vector((-.45*luck[k, 0], .5*(luck[k, 1]-.5), .35*luck[k, 2]))
        here = at+speed*age+Vector((0, .13*(luck[k, 4]-.5), -.5*G*age*age))
        way = speed+Vector((0, 0, -G*age))
        if here.z < level-.05:
            here.z = level-.05-.25*min(1., (level-.05-here.z)*1.2)
            way = Vector((-1, luck[k, 1]-.5, -.3))
        return _fish_frame(here, way, 2.4*(luck[k, 3]-.5)*(1+age*5))

    def swimming(k: int, now: float) -> Matrix:
        def track(t: float) -> Vector:
            if now < to_guest*seconds:
                x, y, z = slots[k]
                drift = Vector((.07*sin(t*2.1+k*1.7), .06*sin(t*2.7+k*2.9), .035*sin(t*3.3+k*4.1)))
                return lead(t)+Vector((x, y, z))+drift
            # Circling the mattress, tighter as the scare builds.
            angle = tau*k/9+.5*luck[k, 0]-1.15*(t-7.15)
            reach = 1.05+.40*luck[k, 1]+.10*sin(t*2+k)
            middle = raft_frame(7.).translation
            return Vector((middle.x+1.25*reach*cos(angle), middle.y+.92*reach*sin(angle), level-.16-.20*luck[k, 2]))
        here = track(now)
        # From above a level fish is a sliver, so they roll and flash a red flank.
        return _fish_frame(here, track(now+.03)-here, (.15 if now < to_guest*seconds else .65)*sin(now*3.1+k*1.9))

    def breath(born: Array, dice: Array) -> Array:
        """Bubbles under the poured water, behind the fish and where the guest went in."""
        out = np.full((len(born), 3), 9.)
        kind = dice[:, 5]
        plume = (kind < .45) & (born > 4.85) & (born < 5.9)
        out[plume] = np.array((3.4, .85, level-.10))+(dice[plume, :3]-.5)*(1.5, .8, .9)-(0, 0, .30)
        chase = (kind >= .45) & (kind < .75) & (born > 5.1) & (born < 7.15)
        middle = np.array([lead(float(t))[:] for t in born[chase]]).reshape(-1, 3)
        out[chase] = middle+slots[(dice[chase, 0]*9).astype(int)]+(dice[chase, 1:4]-.5)*.06-(.10, 0, 0)
        dunk = ((kind >= .55) & (born > fall_at)) & (born < 9.7)
        out[dunk] = np.array((went_in.x, went_in.y, level-.45))+(dice[dunk, :3]-.5)*(1.1, .9, .5)
        return out

    bubbles = Bubbles(breath, 900, level, life=1.1, seed=2)

    for material in bpy.data.materials:
        if material.users and material.use_nodes and not material.name.startswith(("Pool water", "Splash", "Air in", "Loose", "Poured")):
            submerge(material, POOL, visibility=15, level=level)
            submerge(material, POOL, visibility=15, level=level, below=True)

    def move_prank(now: float) -> Matrix:
        raised, gone = ease(3.50, 4.08, now), ease(4.95, 5.35, now)

        def carrying() -> None:
            prank.steps(now, walk, begin)
            # Any closer and the knee swings through the bucket.
            prank.carry("L", thick, out=.44)
            prank.spine(side=-.07)

        def pouring() -> None:
            prank.crouch(spot, west, depth=.16, width=.17, toes=.12)
            prank.spine(bend=.34-.1*gone, twist=-.06)
            wire, over = bail(now)[1], Vector((-.35, 0, -.9)).lerp(Vector((-.35, .75, -.55)), ease(4.10, 4.75, now))
            prank.grip("L", gripped(now), wire+Vector((0, 0, .008)), thick, palm=over, elbow=spot+Vector((-.1, -.8, 1.15)))
            chime = poured(now)
            under = chime @ Vector((.105, .075, -BUCKET[2]-.036))
            prank.grip("R", under, chime.to_3x3() @ Vector((.35, 1, 0)), .022, palm=chime.to_3x3() @ Vector((-.25, 0, 1)),
                       elbow=spot+Vector((.35, .7, .9)), close=.2)

        prank.reset()
        prank.mix(raised, carrying, pouring)
        prank.look(Vector((0, .6, .2)).lerp(Vector((3.7, .9, level)), ease(3.05, 3.50, now)).lerp(Vector((-1.7, .3, .3)), ease(5.0, 5.4, now)), head=.7)
        prank.face(smile=.5+.3*raised, grin=.5*raised, brow_down=.25*raised, squint=.2, blink=people.blinks(now, seed=8))
        prank.breathe(now)
        prank.update()
        if raised == 1:
            return poured(now)
        bar = prank.held("L", thick)
        along = bar.to_3x3() @ Vector((0, 1, 0))
        return tipped(now, bar.translation, atan2(-along.x, along.y)+.04*sin(now*6)*(1-raised))

    def move_guest(now: float) -> None:
        frame = raft_frame(now)
        flat = frame.to_3x3()

        def on(x: float, y: float, z: float) -> Vector:
            return frame @ Vector((x, y, z))

        def dozing() -> None:
            guest.lie(on(0, .02, .058), head_to)
            guest.neck(bend=.30)
            guest.arm("R", on(-.50, .22, -.30+.02*sin(now*1.3)), palm=side, fingers=(.1, 0, -1), elbow=on(-.55, .42, .06))
            guest.arm("L", on(.13, .30, .27), palm=(0, 0, -1), fingers=flat @ Vector((-1, .1, 0)), elbow=on(.52, .30, .15))

        def sitting() -> None:
            guest.place(on(.02, -.02, .165), feet_to, lean=-.30, roll=.6*max(0., sin(atan2(-(flat @ Vector((1, 0, 0))).z, (flat @ Vector((0, 0, 1))).z))))
            guest.spine(bend=.38, twist=.10*sin(now*11))
            for hand, sign in (("L", 1), ("R", -1)):
                # He draws his feet up onto the vinyl and treads in turn.
                guest.foot(hand, on(sign*.15, -.50, .072+.07*max(0., sin(now*13+sign*pi/2))), feet_to, knee=on(sign*.24, -.45, 1.), up=flat @ Vector((0, 0, 1)))
                guest.arm(hand, on(sign*.36, .20, .085), palm=(0, 0, -1), fingers=flat @ Vector((sign*.6, .5, 0)), elbow=on(sign*.75, .45, .30))

        s = max(0., now-tip_from)
        sink = level-.78*ease(.18, .50, s)+.36*ease(.62, 1.15, s)

        def going() -> None:
            hip = on(.02, -.02, .165).lerp(went_in+Vector((0, 0, sink)), ease(.10, .36, s))
            hip.z += .10*pulse(s, 0., .36, .5)
            lean, roll = -.65, 1.05*ease(0., .36, s)
            guest.place(hip, feet_to, lean=lean, roll=roll)
            # In the tumble he stares past his feet; no head could stay on a fish.
            guest.look(hip+Matrix.Rotation(feet_to, 3, "Z") @ Matrix.Rotation(roll, 3, "Y") @ Matrix.Rotation(lean, 3, "X") @ Vector((0, -4, .9)), head=.5)
            guest.spine(bend=.25)
            for hand, sign in (("L", 1), ("R", -1)):
                guest.leg(hand, flex=1.0+.35*sin(s*15+sign), out=.25, knee=.9+.4*sin(s*15+1+sign), ankle=-.3)
                reach = hip+side*(sign*.42)+crown_way*(.45+.1*sin(s*17+sign))+Vector((0, 0, .72))
                guest.arm(hand, reach, palm=-crown_way, fingers=(0, 0, 1), elbow=hip+side*(sign*.7)+crown_way*.3)
                guest.hand(hand, "open")

        def clinging() -> None:
            hip = frame.translation+side*.74+crown_way*.12
            hip.z = level-.34+.03*sin(now*6)
            guest.place(hip, toward_raft, lean=.30)
            guest.spine(bend=.12, twist=.16*sin(now*5.2))
            for hand, sign in (("L", 1), ("R", -1)):
                # Facing the lens, his left hand lies toward the feet end.
                guest.leg(hand, flex=.75+.5*sin(now*9+sign*1.6), out=.1, knee=1.1+.5*sin(now*9+sign*1.6+.8), ankle=-.4)
                guest.arm(hand, on(-.10, .12-sign*.27, .095), palm=(0, 0, -1), fingers=flat @ Vector((-1, sign*.35, 0)),
                          elbow=on(.18, .12-sign*.52, .12))

        guest.reset()
        if now < tip_from:
            guest.mix(ease(7.10, 7.58, now), dozing, sitting)
        elif s < .5:
            guest.mix(ease(0., .16, s), sitting, going)
        else:
            guest.mix(ease(.62, 1.05, s), going, clinging)
        fright = ease(7.06, 7.3, now)
        # His eyes follow one fish after another and swing across to the next.
        turn, part = divmod(now*1.6, 1)
        nearest = swimming(int(turn) % 9, now).translation.lerp(swimming(int(turn+1) % 9, now).translation, ease(.4, 1., part))
        up_for_air = frame.translation-side*2.6+crown_way*(1.5*sin(now*5.2))+Vector((0, 0, .95))
        guest.look(on(0, .9, 2.).lerp(nearest, ease(7.06, 7.5, now)).lerp(up_for_air, ease(8.6, 9.0, now)), head=.75*fright)
        guest.face(wide=.9*fright, brow_up=.9*fright, jaw=.15+(.45+.15*sin(now*8))*fright, worry=.7*fright, smile=.35*(1-fright),
                   blink=1-fright)
        guest.breathe(now, rate=.25+.5*fright)
        guest.update()

    def pose(q: float) -> None:
        now = q*seconds
        frame = move_prank(min(now, 6.))
        fill = full-max(0., spill(frame, full)-.010)
        pail.pose(frame, frame.translation+bail(now)[0], fill, now)
        raft.matrix_basis = raft_frame(now)
        move_guest(now)
        for k, one in enumerate(school):
            if now < min(to_school*seconds, 4.52+.052*k):
                at, beat, power = in_bucket(k, now, frame, max(.05, fill)), 2.6, .8
            elif now < to_school*seconds:
                at, beat, power = falling_fish(k, now), 7., 1.5
            else:
                at, beat, power = swimming(k, now), 5.2, .9
            one.root.location, one.root.rotation_quaternion, _ = at.decompose()
            one.swim(beat*now+luck[k, 3], power=power, turn=(.9 if k < 4 else -.9) if now < 4.4 else .3*sin(now*2+k),
                     flap=.4*sin(now*5+k), gape=.35+.35*sin(now*(4+3*luck[k, 5])+k), breath=.5+.5*sin(now*9+k))

        if q < to_bucket:
            s = q/.22
            aim(cam, Vector((7.6-.25*s, -8.25+.1*s, 7.15-.12*s))+shake(q, seconds, .6, 2), (.9+.12*s, .42, 0), focal=23)
        elif q < to_school:
            s, turn = (q-.22)/.326, ease(.38, .468, q)
            rim = frame.translation if now < 4.1 else grip_at-Vector((0, 0, BAIL))
            near = rim+Vector((.42-.75*s, -1.05-.15*s, 1.12-.12*s))
            eye = near.lerp(Vector((4.55, -2.35, 1.28)), turn)
            target = (rim+Vector((0, .03, -.10))).lerp(Vector((4.30, .93, .80)), turn)
            aim(cam, eye+shake(q, seconds, 1., 3), target, focus=rim+Vector((0, -.1, -.03)), focal=27-1.5*turn)
        elif q < to_guest:
            s = (q-.546)/.169
            middle = lead(now)
            eye = middle+Vector((.30-.55*s, -1.42-.25*s, -.12-.10*s))
            aim(cam, eye+shake(q, seconds, 1.4, 5), middle+Vector((-.10-.42*s*s, 0, .05+.20*s)), focus=middle, focal=21)
        else:
            s = ease(-.25, 1.1, (q-.715)/.285)
            aim(cam, Vector((5.15-4.15*s, -8.25-1.21*s, 6.52-1.57*s))+shake(q, seconds, .8, 7),
                Vector((-1.62-.40*s, .46+.10*s, .10)), focal=64+12*s)
        # Straight down there is nothing but sunlit stone in the picture.
        grade(exposure=-.4-.6*(1-ease(.38, .468, q)) if to_bucket <= q < to_school else -.4)
        # Grass and leaves are out of sight from above the bucket, under water and over the mattress, and they cost memory.
        for thing in greens:
            thing.hide_render = to_bucket <= q < .38 or q >= to_school
        stream.pose(now)
        for spray, begin, end in ((loose, 4.40, 5.72), (foot, 4.80, 6.40), (crown, fall_at-.05, fall_at+1.35)):
            _show(spray, begin < now < end)
            spray.pose(now)
        bubbles.pose(now)
        garden.sway(now)
        water.pose(now)

    return pose


def setup(name: str) -> Pose:
    grade()
    lens()
    return {"seabird": seabird, "haitauch": haitauch, "piranhas": piranhas, "ratten": ratten}[name]()
