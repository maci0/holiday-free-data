"""A holidaymaker takes a flat dive into a pool full of gold coins, and swims in it.

setup("abgeld") returns pose(q), which depends on q alone. Metres, deck level at z = 0, the diver goes along -X.
"""

from collections.abc import Callable
from math import cos, exp, pi, radians, sin, tau
from typing import Any

import cinema_look as look
import cinema_people as people
import numpy as np
from cinema_buildings import bungalow, palm_planter, pool, springboard
from cinema_flora import Garden
from cinema_gear import coin_heap, deckchair, lounger, parasol, settle, towel
from cinema_shapes import HALF, Matrix, Shape, Vector, bpy, frame, paint, place
from cinema_shore import distant_sea
from cinema_wardrobe import beard, dress, hair
from film_timing import duration

Array = np.ndarray
Pose = Callable[[float], None]
G = 9.81
WIDTH, LENGTH = 9., 10.6
LANE = .7
# The board's fulcrum, its height and its reach over the pool.
FULCRUM, BOARD, OVERHANG = 4.85, .474, 2.1
TIP = 2.95
COIN = .085
# Shares of the take: feet leave the board, the belly meets the gold, the first stroke.
LEAVE, HIT, STROKE = .538, .684, .800
# From here he settles into the coins.
LANDED = .6956


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q)*(1-ease(c, d, q))


def drifts(x: Array, y: Array) -> Array:
    return -.31+.065*np.sin(x*1.14-y*.84)*np.cos(y*.81+x*.53)+.028*np.sin(x*2.86+y*.76)


class Board:
    """The springboard as a mesh that bends under the diver."""

    def __init__(self) -> None:
        self.parts: list[tuple[Any, Array, Array]] = []
        for source in springboard().objects:
            obj = source.copy()
            obj.data = source.data.copy()
            bpy.context.scene.collection.objects.link(obj)
            obj.matrix_world = frame((FULCRUM, LANE, 0), HALF) @ source.matrix_world
            rest = np.empty(len(obj.data.vertices)*3, np.float32)
            obj.data.vertices.foreach_get("co", rest)
            rest = rest.reshape(-1, 3)
            self.parts.append((obj, rest, np.where(rest[:, 2] > .40, np.maximum(rest[:, 1]-.05, 0)/OVERHANG, 0)**2))

    def pose(self, bend: float) -> None:
        for obj, rest, share in self.parts:
            moved = rest.copy()
            moved[:, 2] -= bend*share
            obj.data.vertices.foreach_set("co", moved.ravel())
            obj.data.update()

    @staticmethod
    def level(x: float, bend: float) -> float:
        return BOARD-bend*max(0., (FULCRUM-x-.05)/OVERHANG)**2


class Hoard:
    """The coins in the pool. A body presses a trough into them, and thrown coins fly and come to rest."""

    def __init__(self) -> None:
        self.rest, turns = settle(drifts, (WIDTH/2-.02, LENGTH/2-.02), 2.1, COIN, seed=4)
        size = np.full(len(self.rest), COIN/.046, np.float32)
        self.heap: Any = coin_heap(self.rest, turns, "Hoard", scale=size)
        s = Shape(3)
        gx, gy = np.meshgrid(np.linspace(-WIDTH/2, WIDTH/2, 91), np.linspace(-LENGTH/2, LENGTH/2, 107))
        under = drifts(gx, gy)-.015
        s.sheet(paint((.34, .19, .045), .5, metal=.85, bump=.004, grain=40), np.stack((gx, gy, under), -1), tone=.5)
        self.floor: Any = s.build("Gold under the coins", bpy.context.scene.collection)
        self.base = np.empty(len(self.floor.data.vertices)*3, np.float32)
        self.floor.data.vertices.foreach_get("co", self.base)
        self.base = self.base.reshape(-1, 3)

        rng = np.random.default_rng(12)
        waves = [(HIT, 620, 1., 4.3, 2.0), (STROKE, 150, .45, 2.4, 1.1), (STROKE+.035, 70, .4, 2., .9), (STROKE+.075, 70, .4, 2., .9),
                 (STROKE+.115, 70, .4, 2., .9), (STROKE+.155, 60, .4, 2., .9)]
        born, start, speed = [], [], []
        for at, count, spread, up, out in waves:
            a = rng.uniform(0, tau, count)
            r = np.sqrt(rng.random(count))
            where = swimmer(at)
            x = where.x-.10+(.95 if at == HIT else .35)*r*np.cos(a)-(0 if at == HIT else .75)
            y = LANE+(.52 if at == HIT else .40)*r*np.sin(a)
            start.append(np.stack((x, y, drifts(x, y)+.035), -1))
            throw = rng.random(count)
            speed.append(np.stack((out*(.35+throw)*np.cos(a)*spread, out*(.45+throw)*np.sin(a), up*(.30+.70*rng.random(count)**1.4)), -1))
            born.append(at*duration("abgeld")+rng.uniform(0, .10 if at == HIT else .22, count))
        self.born, self.start, self.speed = np.concatenate(born), np.concatenate(start), np.concatenate(speed)
        n = len(self.born)
        flat = 2*self.speed[:, 2]/G
        end = self.start[:, :2]+self.speed[:, :2]*flat[:, None]
        outside = (np.abs(end[:, 0]) > WIDTH/2-.03) | (np.abs(end[:, 1]) > LENGTH/2-.03)
        self.end = np.where(outside, .008, drifts(end[:, 0], end[:, 1])+.050)
        self.span = (self.speed[:, 2]+np.sqrt(self.speed[:, 2]**2+2*G*np.maximum(0, self.start[:, 2]-self.end+.0)))/G
        self.lean = rng.normal(0, .22, (n, 2))
        self.spins = rng.integers(1, 6, (n, 2))*rng.choice((-1, 1), (n, 2))
        self.yaw = rng.uniform(0, tau, n)
        self.air: Any = coin_heap(self.start, np.zeros((n, 3)), "Thrown coins", scale=np.full(n, COIN/.046), near=True)

    def _press(self, x: Array, y: Array, q: float) -> Array:
        """How far the coins at x, y have moved up under and beside the body and along its track."""
        sink = ease(HIT-.002, HIT+.012, q)
        if sink == 0:
            return np.zeros(len(x), np.float32)
        lo, hi = swimmer(q).x-1.05, swimmer(HIT).x+.95
        inside = np.clip((x-lo)/.25, 0, 1)*np.clip((hi-x)/.25, 0, 1)
        away = np.abs(y-LANE)
        return sink*inside*(.085*np.exp(-((away-.50)/.17)**2)-.17*np.exp(-(away/.30)**4))

    def pose(self, q: float, seconds: float) -> None:
        for obj, rest in ((self.heap, self.rest), (self.floor, self.base)):
            moved = rest.copy()
            moved[:, 2] += self._press(rest[:, 0], rest[:, 1], q)
            obj.data.vertices.foreach_set("co", moved.astype(np.float32).ravel())
            obj.data.update()
        # The impact is held a little under real speed, as the end of the slow flight.
        age = np.clip(.80*(seconds-self.born), 0, self.span)
        spot = self.start+self.speed*age[:, None]
        spot[:, 2] -= .5*G*age**2
        done = age >= self.span
        spot[done, 2] = self.end[done]
        waiting = seconds < self.born
        spot[waiting, 2] -= .035
        share = age/self.span
        turn = np.stack((self.lean[:, 0]+tau*self.spins[:, 0]*share, self.lean[:, 1]+tau*self.spins[:, 1]*share, self.yaw), -1)
        self.air.data.vertices.foreach_set("co", spot.astype(np.float32).ravel())
        self.air.data.attributes["turn"].data.foreach_set("vector", turn.astype(np.float32).ravel())
        self.air.data.update()


def flight(q: float) -> float:
    """Seconds of real flight behind the diver. The take slows down in the middle of the arc."""
    u = min(1., max(0., (q-LEAVE)/(HIT-LEAVE)))
    return 1.05*(u+.55*sin(tau*u)/tau)


def swimmer(q: float) -> Vector:
    """The diver's hip centre from the moment the feet leave the board."""
    s = flight(q)
    z = 1.44+3.68*s-.5*G*s*s
    x = 2.60-2.33*s
    if q > HIT:
        after = (q-HIT)*16
        z -= .10*(1-exp(-9*after))
        z += .055*ease(.752, .80, q)+.012*sin(tau*.95*after)*ease(STROKE, STROKE+.03, q)
        x -= .10*(1-exp(-5*after))+.55*16*max(0., q-STROKE-.004)*ease(STROKE, STROKE+.05, q)
    return Vector((x, LANE, z))


def abgeld() -> Pose:
    seconds = duration("abgeld")
    look.sky("trade", azimuth=radians(248))
    cam: Any = look.camera(24, 5.6)
    place(pool(WIDTH, LENGTH, 1.6, seed=5, deck=5., steps=False))
    board, hoard = Board(), Hoard()
    block = Shape(8)
    teak = paint((.30, .17, .08), .6, bump=.0006, grain=60)
    for k in range(4):
        block.box(teak, (6.14+.118*k, LANE-.32, .200), (6.248+.118*k, LANE+.32, .240), bevel=.004)
    for y in (LANE-.28, LANE+.24):
        block.box(teak, (6.17, y, 0), (6.58, y+.04, .200), bevel=.003)
    block.build("Step", bpy.context.scene.collection)

    garden = Garden(seed=6, wind=4., heading=radians(200))
    garden.ground((150, 110), lambda x, y: np.where((np.abs(x) < 8.9) & (np.abs(y) < 9.6), -3., -.03-.035*np.maximum(0, y-24)), "lawn", cells=300)
    garden.meadow((0, 13.4), (32, 6), style="lawn", height=.05, coarse=True, clear=[(x, 14.4, 4.) for x in (-14.8, -7.4, 0., 7.4, 14.8)])
    for k, x in enumerate((-14.8, -7.4, 0., 7.4, 14.8)):
        place(bungalow(seed=k+2, wall=((.62, .66, .54), (.70, .52, .28), (.58, .66, .68), (.72, .60, .46), (.60, .66, .56))[k]), (x, 15.2+.3*(k % 2), 0), .02*(k-2))
    for x, y, tall, lean in ((-9.9, 11.2, 8.4, 1.2), (-3.7, 11.9, 7.4, 1.0), (3.6, 11.5, 8.9, 1.5), (10.4, 11.6, 7.8, .9)):
        garden.palm((x, y, -.03), tall, lean=lean, detail="near")
    for x in (-11.4, -5.6, 1.8, 5.8, 12.):
        garden.bush((x, 11.4, -.03), .75, blooms=30)
    garden.hedge([(-11., -11.6), (11., -11.6)], height=1.2, width=.8)
    for x, y in ((-5.9, 6.6), (5.6, 6.9), (-8.6, -5.6), (8.7, -7.6)):
        place(palm_planter(), (x, y, 0), x)
    red, ivory = (.56, .035, .025), (.74, .70, .61)
    for x, y, turn, tilt in ((-6.6, 3.0, HALF+.1, .55), (-6.7, .9, HALF-.08, .35), (-1.6, 8.2, pi+.05, .5), (.5, 8.3, pi-.06, .6), (3.9, 8.2, pi, .4)):
        place(lounger(tilt, pad=ivory, roll=(.05, .24, .34)), (x, y, 0), turn)
    for x, y in ((-7.3, 1.95), (-.55, 8.9), (4.9, 8.7)):
        place(parasol((red, ivory)), (x, y, 0), x)
    place(deckchair((red, ivory)), (6.9, 4.4, 0), -.5)
    place(towel((red, ivory), seed=2), (-6.9, -2.6, .004), HALF+.1)
    sea = distant_sea(6., -HALF+.4, seed=3, level=-1.6)

    diver = people.person("felix", eyes="blue", brow="bushy", pupil=.0014)
    dress(diver, "swim", colours={"swimshorts": {"main": "#0f7f86", "second": "#e4ddcb"}})
    hair(diver, "swept", "grey", cheap=True, strands=3.)
    beard(diver, "beard", "grey")
    heading = people.facing(-1, 0)
    begin = people.stance((8.15, LANE, 0), heading)
    walk = [people.Step(side, off, on, (x, LANE+(-.05 if side == "L" else .05)*wide, z), heading+(.10 if side == "L" else -.10))
            for side, off, on, x, z, wide in (
                ("R", 1.35, 1.80, 7.52, 0., 1.), ("L", 1.99, 2.42, 6.94, 0., 1.), ("R", 2.61, 3.07, 6.36, .24, 1.), ("L", 3.27, 3.75, 5.70, BOARD, 1.),
                ("R", 3.98, 4.40, 5.10, BOARD, 1.), ("L", 4.64, 5.02, 4.40, BOARD, 1.), ("R", 5.20, 5.56, 3.70, BOARD, 1.), ("L", 5.70, 6.05, TIP, BOARD, 1.6),
                ("R", 6.11, 6.40, TIP, BOARD, 1.6))]

    def bend(q: float) -> float:
        """Metres the tip is pressed down: footfalls, the crouch, then free swinging."""
        now = q*seconds
        if q > LEAVE:
            s = flight(q)+max(0., q-HIT)*seconds
            return .16*exp(-2.4*s)*cos(tau*2.9*s+2.2)
        out = .045*ease(4.7, 6.2, now)
        for row in walk[5:]:
            age = now-row.on
            if age > 0:
                out += .030*exp(-3.2*age)*sin(tau*2.6*age)
        load = ease(.468, .512, q)
        return out+.115*load*ease(.505, .525, q)+.03*load-.06*ease(.527, LEAVE, q)

    def on_board(q: float, gone: Vector) -> None:
        """The walk, the crouch and the push. After takeoff the last pose travels on by `gone` while the flight takes over."""
        now = q*seconds
        dip = bend(q)
        ahead, across = Vector((-1, 0, 0)), Vector((0, -1, 0))
        if now < 6.62:
            plan = [row._replace(at=(row.at[0], row.at[1], Board.level(row.at[0], dip) if row.at[2] == BOARD else row.at[2])) for row in walk]
            diver.steps(now, plan, begin, lift=.075, lean=.03)
        else:
            deep = pulse(.462, .512, .516, LEAVE, q)
            spot = Vector((TIP, LANE, Board.level(TIP, dip)))
            diver.crouch(spot, heading, depth=.70*deep, width=.17, toes=.10)
            push = ease(.516, LEAVE, q)
            if push > 0:
                # Rise onto the toes and tip forward over the edge.
                hip = diver.placed().lerp(swimmer(LEAVE), push)+gone
                diver.place(hip, heading, lean=.41*(1-push)+.50*push)
                for side, sign in (("L", 1), ("R", -1)):
                    diver.foot(side, spot+across*sign*.085, heading+sign*.10, pitch=.95*push,
                               knee=spot+across*sign*(.085+.35*(1-push))+ahead*2+Vector((0, 0, .6)))
        proud = pulse(.412, .446, .462, .492, q)
        back, drive = pulse(.478, .510, .515, .530, q), ease(.514, LEAVE, q)
        top = Vector((TIP, LANE, Board.level(TIP, dip)+1.50))
        for side, sign in (("L", 1), ("R", -1)):
            diver.arm(side, top+across*sign*.30+Vector((-.10, 0, .56)), palm=ahead, fingers=(-.05, 0, 1), elbow=top+across*sign*.8, blend=proud)
            diver.arm(side, top+across*sign*.32+Vector((.56, 0, -.62)), palm=across*-sign, fingers=(.6, 0, -.8), elbow=top+across*sign*.6+Vector((.7, 0, .2)), blend=back)
            diver.arm(side, Vector((2.05, LANE, 2.45))+gone+across*sign*.34, palm=(0, 0, -1), fingers=(-.8, 0, .6), elbow=top+across*sign*.9, blend=drive)
            diver.hand(side, "flat", max(proud, back, drive))
        diver.spine(bend=-.10*proud-.12*drive)
        diver.shrug(.25*pulse(.02, .05, .07, .10, q)+.4*proud)
        gold = Vector((.5, LANE, -.3))
        gaze = gold.lerp(Vector((-6, LANE-1, 1.6)), pulse(.07, .10, .19, .24, q)*.6+pulse(.41, .44, .46, .485, q))
        diver.look(gaze, head=.7)
        diver.face(smile=.45+.3*proud, grin=.35*pulse(.03, .07, .40, .5, q)+.3*proud, press=.6*back, squint=.25, blink=people.blinks(now, 9))
        diver.breathe(now, .27, 1+1.6*pulse(.41, .44, .45, .48, q))

    def act(q: float) -> None:
        diver.reset()
        if q <= LEAVE:
            on_board(q, Vector())
        elif q < LANDED:
            diver.mix(ease(LEAVE, LEAVE+.02, q), lambda: on_board(LEAVE, swimmer(q)-swimmer(LEAVE)), lambda: _fly(diver, q, heading))
        else:
            diver.mix(ease(LANDED, LANDED+.02, q), lambda: _fly(diver, q, heading), lambda: _wade(diver, q, q*seconds, heading))
        diver.update()

    def pose(q: float) -> None:
        now = q*seconds
        body = swimmer(max(q, LEAVE)) if q > LEAVE else Vector((2.6, LANE, 1.30))
        widen, track, crane = ease(.045, .42, q), ease(.415, .56, q), ease(.745, .985, q)
        # Level with the chest and 5 m away: from closer and higher up the diver has a large head and short legs.
        eye = Vector((7.95, -4.25, 1.18)).lerp(Vector((5.9, -6.9, 3.15)), widen)
        target = Vector((6.85, .75, .98)).lerp(Vector((2.7, 1.0, .72)), widen)
        eye = eye.lerp(Vector((body.x+.95, -4.35, 1.05+.35*max(0., body.z))), track)
        target = target.lerp(Vector((body.x-.22, LANE, .62*body.z+.38)), track)
        eye = eye.lerp(Vector((.95, -4.9, 14.6)), crane)
        target = target.lerp(Vector((-.55, .35, 0)), crane)
        drift = look.shake(q, seconds, 1.2)
        look.aim(cam, eye+drift, target-drift*.4, focus=Vector((body.x, LANE, body.z)) if q > .40 else Vector((8.15-5.2*ease(.08, .40, q), LANE, 1.2)),
                 focal=30-3*widen-1.*crane)
        # The coins swallow light that the pale deck gives back.
        look.grade(-.28+.15*widen+.25*track-.25*crane)
        board.pose(bend(q))
        act(q)
        hoard.pose(q, now)
        garden.sway(now)
        sea.pose(now)

    return pose


def _fly(diver: Any, q: float, heading: float) -> None:
    """A swan dive that turns into a belly flop. The diver sees it coming too late."""
    u = (q-LEAVE)/(HIT-LEAVE)
    hip = swimmer(q)
    lean = .50+1.16*ease(0, .50, u)-.09*ease(.72, 1., u)
    diver.place(hip, heading, lean=lean)
    body = Matrix.Rotation(heading, 3, "Z") @ Matrix.Rotation(lean, 3, "X")
    alarm = ease(.80, .95, u)
    spread, flat = ease(.02, .38, u), ease(1., 1.03, u)
    for side, sign in (("L", 1), ("R", -1)):
        chest = hip+body @ Vector((sign*.19, 0, .50))
        reach = Vector((sign*.34, -.10, .52)).lerp(Vector((sign*.62, .02, .10)), spread)
        beat = .16*sin(tau*4.6*(u-.8)*1.2+(0 if sign > 0 else pi))*alarm
        reach = reach.lerp(Vector((sign*.36, -.30+beat, .40-beat)), alarm).lerp(Vector((sign*.42, -.02, .34)), flat)
        diver.arm(side, chest+body @ reach, palm=body @ Vector((0, -1, 0)), fingers=body @ Vector((sign*.7*(1-alarm), -.2*alarm, .45+.5*alarm)),
                 elbow=chest+body @ Vector((sign*.6, .25, 0)))
        diver.hand(side, "flat", 1-alarm)
        diver.hand(side, "open", alarm, .6*alarm)
        kick = .22*sin(tau*3.4*u+(0 if sign > 0 else pi))*alarm*(1-flat)
        diver.leg(side, flex=-.10*spread+kick, out=.03+.05*alarm, knee=.06+.45*alarm+.3*flat, ankle=-.95+.3*alarm)
    diver.spine(bend=-.16*spread*(1-flat))
    diver.neck(bend=-.42*spread+.20*flat)
    diver.look(hip+Vector((-3, 0, .9-2.2*alarm)), head=.6)
    bliss = pulse(.14, .30, .66, .78, u)
    diver.face(smile=.6*(1-alarm), grin=.5*bliss, blink=max(.92*bliss, flat), wide=alarm, brow_up=.9*alarm, jaw=.55*alarm*(1-flat), press=.8*flat, squint=.3*bliss+flat*.6)


def _wade(diver: Any, q: float, now: float, heading: float) -> None:
    """Flat on the gold, then a slow crawl through it."""
    hip = swimmer(q)
    lying = 1-ease(.748, .795, q)
    swim = ease(STROKE-.012, STROKE+.03, q)
    beat = tau*.52*(now-STROKE*16)
    lean = HALF-.02-.13*(1-lying)
    roll = .30*sin(beat)*swim
    diver.place(hip, heading, lean=lean, roll=roll)
    turn = Matrix.Rotation(heading, 3, "Z")
    settle_ = exp(-5*max(0., (q-HIT)*16-.2))
    for side, sign, phase in (("L", 1, 0.), ("R", -1, pi)):
        a = beat+phase+.6
        rest = hip+turn @ Vector((sign*.56, -.66, -.02+.03*settle_))
        lift = max(0., sin(a))
        stroke = hip+turn @ Vector((sign*(.24+.14*lift), -.60-.58*cos(a), .02+.34*lift-.10*max(0., -sin(a))))
        diver.arm(side, rest.lerp(stroke, swim), palm=(0, 0, -1), fingers=turn @ Vector((sign*.5*(1-swim), -1, -.35*swim)),
                 elbow=hip+turn @ Vector((sign*.75, -.35, .10+.8*lift*swim)))
        diver.hand(side, "open", .7*(1-swim))
        diver.hand(side, "flat", swim)
        diver.leg(side, flex=.02+.16*sin(3*a)*swim, out=.07, knee=.10+.35*settle_+.16*(1+cos(3*a))*swim, ankle=-.95)
    up = ease(.722, .752, q)
    diver.neck(bend=.20-.70*up, twist=.45*max(0., sin(beat-.4))*swim)
    diver.spine(bend=-.12*up)
    dazed = pulse(.722, .738, .752, .766, q)
    diver.look(hip+Vector((-3, -.6-2.2*dazed, -.1+1.2*dazed)), head=.5)
    joy = ease(.755, .785, q)
    diver.face(blink=max(1-up, people.blinks(now, 2)), press=.7*(1-up), brow_up=.6*dazed, wide=.4*dazed, grin=.9*joy, smile=.5*joy, worry=.5*dazed)
    diver.breathe(now, .5, 1.5)


def setup(name: str) -> Pose:
    look.lens()
    return {"abgeld": abgeld}[name]()
