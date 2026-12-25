"""Three holidaymakers show off on the beach until a plane with a banner steals the scene.

setup("ableute") returns pose(q), which depends on q alone. Metres, the sea along +Y, sea level at z = 0.
"""

from collections.abc import Callable
from math import atan2, cos, pi, radians, sin
from typing import Any

import cinema_look as look
import cinema_people as people
from cinema_broke import Shoreline, air, ease, pulse
from cinema_craft import monoplane
from cinema_flora import Garden
from cinema_gear import banner, deckchair, dumbbell, parasol, towel
from cinema_interiors import tumbler
from cinema_shapes import HALF, Matrix, Shape, Vector, bpy, paint, place
from cinema_wardrobe import beard, dress, glasses, hair, hat, headgear
from film_timing import duration

Pose = Callable[[float], None]
UP = Vector((0, 0, 1))
RED, IVORY = (.56, .035, .025), (.74, .70, .61)


def _tow(plane: Any, span: float) -> None:
    """Steel cable from the tail to the banner's bar."""
    s = Shape(2)
    steel = paint((.10, .10, .11), .5, metal=.6)
    s.tube(steel, [(0, 0, 0), (-span*.5, 0, -.10), (-span, 0, 0)], .012, 6)
    for z in (-.9, .9):
        s.tube(steel, [(-span+.7, 0, 0), (-span, 0, z)], .009, 6)
    s.tube(paint(IVORY, .5), [(-span, 0, -.97), (-span, 0, .97)], .028, 8)
    cable = s.build("Tow cable", bpy.context.scene.collection)
    cable.parent = plane.root
    cable.location = (-4.3, 0, .05)


class Lifter:
    """Alternating curls, a rest to watch the plane, and a double biceps for it."""

    def __init__(self, spot: Vector) -> None:
        who = self.who = people.person("victor", eyes="brown", pupil=.0014)
        dress(who, "swim", colours={"swimshorts": {"main": "#1f5b93", "second": "#e4ddcb"}})
        hair(who, "crew", "dark", cheap=True, strands=2.5)
        self.spot = spot
        self.irons = {side: place(dumbbell(.085), tuple(spot)) for side in "LR"}
        self.size = who.height/1.81

    def pose(self, q: float, now: float, passes: float, lens: Vector) -> None:
        who, spot, k = self.who, self.spot, self.size
        flex, rest = pulse(.40, .455, .615, .675, q), pulse(.25, .31, .72, .78, q)
        watch = pulse(.215, .30, .70, .79, q)
        beat = pi*now/1.55
        curl = {side: (1-rest)*(.5-.5*cos(beat+shift))**1.2 for side, shift in (("R", 0.), ("L", pi))}
        drift = people.sway(now, 7)
        heading = .16+.03*drift[0]-.10*flex
        turn = Matrix.Rotation(heading, 3, "Z")
        who.reset()
        who.stand(tuple(spot), heading, width=.30, toes=.24, shift=.12*(curl["L"]-curl["R"]), soft=.012+.010*(curl["L"]+curl["R"]))
        who.spine(bend=-.03-.05*flex-.02*rest, side=.05*(curl["R"]-curl["L"]), twist=.04*(curl["L"]-curl["R"]))
        squeeze = flex*(.5+.5*sin(now*5.2))
        for side, sign in (("L", 1), ("R", -1)):
            a = .16+2.12*curl[side]
            elbow = spot+turn @ Vector((sign*(.285+.015*curl[side]), -.015-.055*curl[side], 1.115+.02*curl[side]))*k
            along = turn @ Vector((sign*.10*(1-curl[side]), -sin(a), -cos(a)))
            palm = turn @ Vector((0, -cos(a), sin(a)))
            bar = turn @ Vector((sign, -.12, 0))
            who.grip(side, elbow+along*.365*k, bar, .0165, palm=palm, elbow=elbow)
            joint = spot+turn @ Vector((sign*(.505-.012*squeeze), .015, 1.515+.012*squeeze))*k
            fist = spot+turn @ Vector((sign*(.415-.035*squeeze), -.045, 1.865))*k
            who.grip(side, fist, turn @ Vector((-sign*.15, .98, .10)), .0165, palm=turn @ Vector((-sign, -.10, -.35)), elbow=joint, blend=flex)
        # He admires whichever arm is higher.
        arm = spot+turn @ Vector((.30*max(-1., min(1., 2.2*(curl["L"]-curl["R"]))), -.45, 1.35))
        who.look(arm.lerp(lens, .5+.5*drift[1]*(1-watch)).lerp(over_shoulder(who, spot, passes), watch), head=.75)
        work = max(curl.values())*(1-rest)
        who.face(press=.35*work+.2*flex, squint=.25+.2*work, brow_down=.3*work, smile=.25*watch+.35*flex, grin=.75*flex, brow_up=.45*pulse(.22, .26, .32, .40, q),
                 puff=.25*pulse(.72, .74, .76, .78, q), blink=people.blinks(now, 11))
        who.breathe(now, .45, 1.3)
        who.update()
        for side, iron in self.irons.items():
            iron.matrix_world = who.held(side, .0165) @ Matrix.Rotation(HALF, 4, "Z")


def over_shoulder(who: Any, spot: Vector, passes: float) -> Vector:
    """Where to look for a plane that flies past behind the back: over the right shoulder, and from `passes` seconds on over the left."""
    side = 2.*ease(-.5, .5, passes)-1
    return spot+Vector((sin(2.*side), -cos(2.*side), .35))*10+Vector((0, 0, .92*who.height))


class Drinker:
    """A round gentleman in a straw hat with a cold drink, a toast for the pilot and a sip before and after."""

    def __init__(self, spot: Vector) -> None:
        who = self.who = people.person("bruno", eyes="blue", brow="bushy", hair=(.35, .24, .12), pupil=.0014)
        dress(who, "swim", colours={"swimshorts": {"main": "#c9702a", "second": "#e8dfc4"}})
        hair(who, "fringe", "sandy", cheap=True, strands=2.5)
        beard(who, "goatee", "dark", length=.018)
        hat(who, "straw", tilt=.05)
        self.spot = spot
        self.glass = tumbler(.62, "tea", ice=3)
        self.glass.scale = (1.12,)*3
        s = Shape(5)
        s.tube(paint((.75, .08, .06), .4), [(.012, .0, .012), (-.024, .006, .152), (-.052, .012, .172)], .0032, 10)
        s.build("Drinking straw", bpy.context.scene.collection).parent = self.glass

    def pose(self, q: float, now: float, passes: float, lens: Vector) -> None:
        who, spot = self.who, self.spot
        k = who.height/1.77
        watch = pulse(.215, .30, .70, .79, q)
        sip = pulse(.045, .085, .145, .185, q)+pulse(.80, .845, .915, .955, q)
        toast = pulse(.45, .51, .62, .68, q)
        drift = people.sway(now, 13, rate=.24)
        heading = -.22+.04*drift[0]+.10*watch
        turn = Matrix.Rotation(heading, 3, "Z")
        who.reset()
        who.stand(tuple(spot), heading, width=.24, toes=.26, shift=.30*drift[1]-.3*toast, soft=.010)
        who.spine(bend=-.07-.05*watch-.05*sip, twist=.05*drift[2], side=.03*toast)
        # The left hand rests on the hip, fingers forward.
        hip = spot+turn @ Vector((.205, .010, 1.015))*k
        who.arm("L", hip, palm=turn @ Vector((-1, -.15, -.1)), fingers=turn @ Vector((-.35, -.75, -.55)), elbow=spot+turn @ Vector((.62, .22, 1.12))*k)
        who.hand("L", "relaxed", .7)
        waiting = spot+turn @ Vector((-.215, -.335, 1.165+.006*drift[2]))*k
        lips = spot+turn @ Vector((-.035, -.235, 1.535))*k
        high = spot+turn @ Vector((-.40, -.30, 1.86+.02*sin(now*6)*toast))*k
        cup = waiting.lerp(lips, sip).lerp(high, toast)
        tilt = Vector((0, .42*sip, 1)).lerp(Vector((.08*sin(now*6), -.10, 1)), toast)
        who.grip("R", cup, turn @ tilt, .039, palm=turn @ Vector((.75, .10-.35*sip, 0)), elbow=spot+turn @ Vector((-.62, -.05, 1.0+.5*toast+.18*sip))*k)
        idle = lens.lerp(spot+Vector((-1.4, -.3, 1.5)), .5+.5*drift[0])
        who.look(idle.lerp(cup, .6*sip).lerp(over_shoulder(who, spot, passes), watch), head=.72)
        who.face(smile=.45+.2*toast, grin=.45*toast, brow_up=.55*pulse(.22, .27, .35, .45, q)+.25*toast, pucker=.75*sip, squint=.15+.3*watch,
                 blink=max(people.blinks(now, 21), .75*sip))
        who.breathe(now, .27)
        who.update()
        held = who.held("R", .039)
        spin: Any = held.to_quaternion().to_matrix()
        axis = spin.col[1]
        # The glass is gripped a little above its middle.
        side = turn @ Vector((1, 0, 0))
        x = (side-axis*side.dot(axis)).normalized()
        frame = Matrix((x, axis.cross(x), axis)).transposed().to_4x4()
        frame.translation = held.translation-axis*.055
        self.glass.matrix_world = frame @ Matrix.Diagonal((1.12, 1.12, 1.12, 1))


class Bather:
    """She lies on her towel in sunglasses, waves at the plane and lowers one knee when it has gone."""

    def __init__(self, bed: Vector) -> None:
        who = self.who = people.person("ines", eyes="brown", hair=(.02, .012, .008))
        dress(who, ["onepiece"], colours={"onepiece": {"main": "#a3143a", "second": "#7d0f2c"}})
        hair(who, "long", "dark", cheap=True, strands=2.)
        glasses(who, "sun")
        self.bed = bed

    def pose(self, q: float, now: float, plane: Vector) -> None:
        who, bed = self.who, self.bed
        watch = pulse(.215, .30, .70, .79, q)
        wave, lower = pulse(.33, .40, .60, .67, q), ease(.68, .80, q)
        drift = people.sway(now, 17, rate=.2)
        who.reset()
        # Head toward -X, so her left side is the far one.
        who.lie(tuple(bed), people.facing(-1, 0), up=True)
        knee = bed+Vector((.36+.02*drift[0], .10, .45-.19*lower))
        foot = bed+Vector((.40+.24*lower, .10, .012))
        who.foot("L", tuple(foot), people.facing(1, 0)+.05, pitch=0., knee=tuple(knee+UP*2))
        rest = bed+Vector((-.02, -.30, .05))
        who.arm("R", rest, palm=(0, .1, -1), fingers=(1, -.12, -.05), elbow=bed+Vector((-.28, -.62, .15)))
        swing = .13*sin(now*7.5)*wave
        belly = bed+Vector((-.16, .02, .235))
        aloft = bed+Vector((-.42+.5*swing, .16+swing, .80))
        who.arm("L", belly.lerp(aloft, wave), palm=Vector((0, 0, -1)).lerp(Vector((.35, .45, .1)), wave), fingers=Vector((.35, -.8, -.1)).lerp(Vector((-.1+swing, .3*swing, 1)), wave),
                elbow=bed+Vector((-.35, .55, .25)))
        who.hand("L", "open", .8*wave, .4)
        sky = bed+Vector((.9, .2, 3))
        who.look(sky.lerp(plane, watch), head=.85)
        who.neck(bend=.10+.16*watch)
        who.face(smile=.30+.35*watch, grin=.45*wave, blink=people.blinks(now, 5))
        who.breathe(now, .24, 1.2)
        who.update()


def ableute() -> Pose:
    seconds = duration("ableute")
    sky = look.sky("trade", azimuth=radians(226))
    air(sky, (.50, .64, .86), radians(9), .8, lit=(1.4, 1.4, 1.33), turn=radians(120))
    look.grade(-.50)
    cam: Any = look.camera(32, 6.3)
    # Four people, open water and a plane need 4.2 GB at the renderer's own settings.
    scene: Any = bpy.context.scene
    scene.render.use_persistent_data = False
    scene.cycles.debug_use_compact_bvh = True
    shore = Shoreline(sky.sun, 3.6, wind=5., seed=9, swell=.18, track=[(4.4, -2.6), (2.8, -1.2), (1.5, -.4), (.95, -.1)], foot=.27, fine=.76)
    garden = Garden(seed=15, wind=4.5, heading=radians(200))
    garden.ground_at = shore.height
    garden.palm(shore.at(3.75, 1.7), 7.1, lean=1.2, turn=radians(140))
    garden.scatter("tuft", garden.spread((4.2, 1.5), (2.2, 1.8), 34, patchy=.5, clear=[(3.55, 1.5, .25)]), size=(.5, 1.1))
    garden.bush(shore.at(4.9, 1.2), .6, blooms=26)
    garden.island((330, 760, 0), radius=140, peak=58, seed=4, veil=8000)
    garden.island((-560, 1100, 0), radius=170, peak=48, seed=7, veil=8000)
    garden.litter((.2, -.6), (9, 5), leaves=.4, shells=.7, stones=.8, clear=[(-.62, -.25, .5), (.95, -.1, .5), (-1.2, -1.45, 1.1)])

    sun_shade, chair = shore.at(-2.75, .75), shore.at(-2.35, .35)
    place(parasol((RED, IVORY)), tuple(sun_shade), .3)
    place(deckchair((RED, IVORY)), tuple(chair), .25)
    bed = shore.at(-1.25, -1.45)
    place(towel((RED, IVORY), 1.95, .92, seed=6), (bed.x-.12, bed.y, bed.z+.010), HALF, tilt=0)

    sink = Vector((0, 0, .008))
    lifter = Lifter(shore.at(-.62, -.25)-sink)
    drinker = Drinker(shore.at(.95, -.10)-sink)
    bather = Bather(bed+UP*.024)

    plane = monoplane()
    pilot = people.person("pilot", detail=0)
    dress(pilot, ["flying"], cheap=True)
    headgear(pilot, "helmet_goggles")
    _tow(plane, 6.5)
    cloth, ripple = banner(13., 1.9, "HOLIDAY ISLAND")
    away, speed, centre = 50., 12.2, .535*seconds

    def course(now: float) -> Vector:
        x = speed*(now-centre)
        return Vector((x, away+.02*x, 11.4+.018*x+.22*sin(now*1.3)))

    def pose(q: float) -> None:
        now = q*seconds
        at = course(now)
        rock = .20*pulse(.44, .49, .56, .62, q)*sin((now-7)*3.6)
        plane.root.location = at
        plane.root.rotation_euler = rock+.03*sin(now*.9), -.04, .02
        plane.sample(turns=30*now, rpm=1700, roll=rock*2, pitch=.1)
        body = Matrix.Translation(at) @ plane.root.rotation_euler.to_matrix().to_4x4()
        seat = body @ plane.seat.matrix_basis.translation
        pilot.reset()
        pilot.sit(tuple(seat), people.facing(1, 0), floor=seat.z-.30, reach=.62)
        pilot.arm("R", seat+Vector((.10, -.55, .62)).lerp(Vector((.15+.1*sin(now*8), -.62, .95)), pulse(.44, .49, .60, .66, q)), palm=(0, -1, 0), fingers=(0, 0, 1),
                  blend=pulse(.42, .47, .60, .66, q))
        pilot.look((0, 0, 1.5), head=.8)
        pilot.update()
        tail = body @ Vector((-4.3-6.5, 0, .05))
        cloth.location = tail
        cloth.rotation_euler = 0, 0, .02+atan2(.02, 1)
        ripple(now)

        pan, push = pulse(.34, .60, .72, .90, q), ease(0, .30, q)
        eye = Vector((.15+.10*pan, -6.75+.40*push, 1.42-.06*push))+Vector((0, 0, bed.z))
        target = Vector((-.12+1.05*pan, .1, 1.18+.34*pulse(.16, .34, .70, .86, q)))+Vector((0, 0, bed.z))
        drift = look.shake(q, seconds, .6)
        look.aim(cam, eye+drift*.5, target-drift*.5, focus=Vector((0, -.35, 1.2)))
        spot = at+Vector((.5, 0, .3))
        for man in (lifter, drinker):
            man.pose(q, now, (at.x-man.spot.x)/speed, eye)
        bather.pose(q, now, spot)
        garden.sway(now)
        shore.pose(now)

    return pose


def setup(name: str) -> Pose:
    look.lens()
    return {"ableute": ableute}[name]()
