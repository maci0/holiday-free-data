"""A rally on a clay court, filmed by a camera that climbs over the players.

setup("tennis") returns pose(q), which depends on q alone. Metres, the net along X, the first player at -Y.
Ball contacts and bounces come from film_timing, which the soundtrack shares.
"""

from bisect import bisect_right
from collections.abc import Callable, Sequence
from itertools import pairwise
from math import atan2, cos, pi, radians, sin, tau
from typing import Any

import cinema_look as look
import cinema_people as people
import numpy as np
from cinema_buildings import bench, tennis_court
from cinema_flora import Garden
from cinema_gear import tennis_ball, tennis_racket
from cinema_shapes import HALF, Matrix, Vector, place
from cinema_wardrobe import dress, hair, shoes
from film_timing import RALLY_SECONDS, RALLY_STROKES, duration, rally_bounce

Pose = Callable[[float], None]
Triple = tuple[float, float, float]
UP = Vector((0, 0, 1))
GRIP = .0165
# From the middle of the grip to the middle of the strings.
REACH = .425


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q)*(1-ease(c, d, q))


def ball_at(t: float, radius: float) -> Vector:
    """Flight between two contacts with one bounce three quarters of the way, as the soundtrack times it."""
    k = min(len(RALLY_STROKES)-2, bisect_right([row[0] for row in RALLY_STROKES], t)-1)
    (t0, *start), (t1, *stop) = RALLY_STROKES[k], RALLY_STROKES[k+1]
    bounce = rally_bounce(t0, t1)
    a, b = Vector(start), Vector(stop)
    impact = a.lerp(b, .75)
    impact.z = radius
    if t > bounce:
        a, t0 = impact, bounce
    else:
        b, t1 = impact, bounce
    spot = a.lerp(b, (t-t0)/(t1-t0))
    spot.z += 4.905*(t-t0)*(t1-t)
    return spot


class Keys:
    """A smooth curve through timed rows, without overshoot at rows where it turns back."""

    def __init__(self, rows: Sequence[tuple[float, Sequence[float]]]) -> None:
        rows = sorted(rows, key=lambda row: row[0])
        self.t = np.array([row[0] for row in rows])
        self.v = np.array([tuple(row[1]) for row in rows], float)
        step = np.diff(self.t)[:, None]
        rate = np.diff(self.v, axis=0)/step
        self.slope = np.zeros_like(self.v)
        a, b = rate[:-1], rate[1:]
        same = a*b > 0
        mean = np.where(same, 2*a*b/np.where(same, a+b, 1), 0)
        self.slope[1:-1] = mean

    def __call__(self, t: float) -> np.ndarray:
        t = float(np.clip(t, self.t[0], self.t[-1]))
        k = min(len(self.t)-2, max(0, int(np.searchsorted(self.t, t, "right"))-1))
        h = self.t[k+1]-self.t[k]
        u = (t-self.t[k])/h
        return ((1+2*u)*(1-u)**2*self.v[k]+u*(1-u)**2*h*self.slope[k]+u*u*(3-2*u)*self.v[k+1]+u*u*(u-1)*h*self.slope[k+1])


class Turns:
    """Timed orientations given by the way the racket points and the way the palm faces."""

    def __init__(self, rows: Sequence[tuple[float, Triple, Triple]]) -> None:
        rows = sorted(rows, key=lambda row: row[0])
        self.t = [row[0] for row in rows]
        self.q: list[Any] = []
        for _, ahead, palm in rows:
            y = Vector(ahead).normalized()
            z = Vector(palm)
            z = (z-y*z.dot(y)).normalized()
            q = Matrix((y.cross(z), y, z)).transposed().to_quaternion()
            if self.q and self.q[-1].dot(q) < 0:
                q.negate()
            self.q.append(q)

    def __call__(self, t: float) -> Matrix:
        k = min(len(self.t)-2, max(0, bisect_right(self.t, t)-1))
        u = min(1., max(0., (t-self.t[k])/(self.t[k+1]-self.t[k])))
        return self.q[k].slerp(self.q[k+1], .35*u+.65*u*u*(3-2*u)).to_matrix()


# Swings: seconds from contact, hand (right, ahead, up) in metres, racket direction, palm direction, free hand.
# None stands for the contact itself, which is solved from the ball.
READY = (Vector((.10, .40, 1.06)), (-.42, .32, .85), (-.62, -.50, -.10))
FOREHAND = (
    (-.56, (.40, .06, 1.32), (.20, -.10, .97), (.30, .92, .05), (.10, .40, 1.34)),
    (-.27, (.60, -.36, 1.12), (.22, -.94, .20), (.90, .12, -.42), (.34, .52, 1.36)),
    (-.11, (.60, -.05, .86), (.52, -.82, -.24), (.80, .50, -.10), (.05, .55, 1.32)),
    (0., None, (.84, .50, -.12), (-.10, 1., .10), (-.26, .34, 1.26)),
    (.11, (.22, .70, 1.44), (.22, .70, .66), (-.86, .30, -.20), (-.30, .28, 1.28)),
    (.31, (-.20, .33, 1.58), (-.56, -.74, .32), (-.30, -.10, -.80), (-.22, .30, 1.44)),
)
BACKHAND = (
    (-.54, (-.26, .20, 1.22), (-.34, -.36, .86), (.62, -.66, .06), (-.36, .10, 1.36)),
    (-.26, (-.44, -.08, 1.02), (-.26, -.94, .14), (.94, -.22, .05), (-.50, -.22, 1.06)),
    (-.11, (-.42, .12, .84), (-.66, -.70, -.24), (.66, -.70, .10), (-.48, -.20, 1.00)),
    (0., None, (-.86, .48, -.06), (-.05, -1., -.08), (-.52, -.28, 1.12)),
    (.12, (.18, .70, 1.44), (-.12, .72, .68), (-.88, -.12, .20), (-.60, -.34, 1.18)),
    (.32, (.54, .40, 1.68), (.36, .06, .92), (-.72, .62, .15), (-.52, -.22, 1.20)),
)
# Where the body stands at contact, as (left of the ball, behind it).
STAND = {"forehand": (.86, .54), "backhand": (-.60, .66)}


class Player:
    """One side of the rally: where the body is, where each foot lands and how the racket moves."""

    def __init__(self, who: people.Person, side: int, plan: Sequence[tuple[int, str]], racket: Any) -> None:
        """side is 1 at -Y looking to +Y. plan pairs stroke numbers with a kind of swing."""
        self.who, self.side, self.racket = who, side, racket
        self.base = people.facing(0, side)
        self.right, self.ahead = Vector((side, 0, 0)), Vector((0, side, 0))
        self.scale = who.height/1.80
        times = [row[0] for row in RALLY_STROKES]
        self.hits = [(times[k], kind) for k, kind in plan]
        home = Vector((.15*side, -10.35*side, 0))
        place_, drop, turn, twist = [], [], [], []
        hand, free, wrist = [], [], []
        ready = READY[0]*self.scale
        for k, kind in plan:
            t, contact = times[k], Vector(RALLY_STROKES[k][1:])
            left, behind = STAND[kind]
            stand = contact-self.right*left*self.scale-self.ahead*behind*self.scale
            stand.z = 0
            sign = 1 if kind == "forehand" else -1
            place_ += [(t-.34, stand-self.ahead*.24-self.right*.05*sign), (t+.05, stand+self.ahead*.03), (t+.30, stand+self.ahead*.12)]
            rest = home+(stand-home)*.18
            place_ += [(t+1.42, rest), (t+1.72, rest+self.right*.02)]
            drop += [(t-.70, .09), (t-.24, .17), (t+.02, .075), (t+.30, .06), (t+.9, .08), (t+1.36, .06), (t+1.56, .15), (t+1.74, .10)]
            turn += [(t-.80, 0.), (t-.34, -1.12*sign), (t-.12, -.85*sign), (t+.02, -.30*sign-(.40 if sign < 0 else 0)*sign),
                     (t+.30, .12*sign-(.55 if sign < 0 else 0)*sign), (t+.80, 0.)]
            twist += [(t-.80, 0.), (t-.28, -.42*sign), (t-.10, -.25*sign), (t+.02, .06*sign), (t+.28, .40*sign), (t+.85, 0.)]
            hand.append((t-.95, ready))
            free.append((t-.95, ready+Vector((-.10, .06, .14))))
            wrist.append((t-.95, *READY[1:]))
            for at, spot, way, palm, other in FOREHAND if sign > 0 else BACKHAND:
                if spot is None:
                    mid = contact-stand
                    local = Vector((mid.dot(self.right), mid.dot(self.ahead), contact.z))-Vector(way).normalized()*REACH
                    spot = local-Vector((0, .02, 0))
                    hand.append((t+at, spot))
                else:
                    hand.append((t+at, Vector(spot)*self.scale))
                free.append((t+at, Vector(other)*self.scale))
                wrist.append((t+at, way, palm))
            hand.append((t+.95, ready))
            free.append((t+.95, ready+Vector((-.10, .06, .14))))
            wrist.append((t+.95, *READY[1:]))
        self.place, self.drop, self.turn, self.twist = Keys(place_), Keys([(t, (v,)) for t, v in drop]), Keys([(t, (v,)) for t, v in turn]), Keys([(t, (v,)) for t, v in twist])
        self.hand, self.free, self.wrist = Keys(hand), Keys(free), Turns(wrist)
        self.steps = self._footwork(-1.4, RALLY_SECONDS+.6)

    def speed(self, t: float) -> Vector:
        return Vector(self.place(t+.05)-self.place(t-.05))/.1

    def heading(self, t: float) -> float:
        """Hips turn into the stroke, and partly toward the way of a run."""
        run = self.speed(t)
        across = max(-1., min(1., run.dot(self.right)/3.4))
        return self.base+float(self.turn(t)[0])-.62*across*(1-min(1., abs(float(self.turn(t)[0]))))

    def _under(self, side: str, t: float) -> tuple[Vector, float]:
        heading = self.heading(t)
        sign = 1 if side == "L" else -1
        half = (.19-.09*min(1., self.speed(t).length/3))*self.scale
        return Vector(self.place(t))+Vector((cos(heading), sin(heading), 0))*sign*half, heading+sign*.18

    def _footwork(self, start: float, stop: float) -> dict[str, list[tuple[float, float, Vector, float]]]:
        """Alternate steps that keep each foot planted until the body has moved on. Rows are off, on, place, heading."""
        rows: dict[str, list[tuple[float, float, Vector, float]]] = {}
        for side in "LR":
            spot, heading = self._under(side, start)
            rows[side] = [(start-1, start-.9, spot, heading)]
        t, side = start, "L"
        while t < stop:
            pace = self.speed(t+.15).length
            swing = .27-.035*min(3., pace)
            spot, heading = self._under(side, t+swing*1.45)
            old = rows[side][-1]
            if (spot-old[2]).length < .09 and abs(heading-old[3]) < .28:
                t += .05
            else:
                rows[side].append((t, t+swing, spot, heading))
                t += swing*(1.10 if pace < 1.5 else .94)
            side = "R" if side == "L" else "L"
        return rows

    def foot(self, side: str, t: float) -> tuple[Vector, float, float]:
        rows = self.steps[side]
        k = bisect_right([row[0] for row in rows], t)-1
        off, on, spot, heading = rows[k]
        if t >= on or k == 0:
            after = rows[k+1][0] if k+1 < len(rows) else 1e9
            return spot, heading, .10+.55*ease(after-.13, after, t)
        last, before = rows[k-1][2], rows[k-1][3]
        u = (t-off)/(on-off)
        away = (spot-last).length
        lift = (.05+.10*min(1.4, away))*sin(pi*min(1., u*1.04))**1.3 if u < .96 else 0.
        return last.lerp(spot, .2*u+.8*u*u*(3-2*u))+UP*lift, before+(heading-before)*u, .65*(1-ease(0, .7, u))+.10

    def pose(self, t: float, ball: Vector) -> None:
        who = self.who
        ground, run = Vector(self.place(t)), self.speed(t)
        heading, drop = self.heading(t), float(self.drop(t)[0])
        beat = min(1., run.length/2.5)
        bounce = .022*beat*sin(tau*t/.24)
        ahead = Vector((sin(heading), -cos(heading), 0))
        left = Vector((cos(heading), sin(heading), 0))
        who.reset()
        lean = .20+.05*max(-1., min(2., run.dot(ahead)))
        hip = ground+UP*(who.stature+who.sole-drop*self.scale+bounce)-ahead*.05
        who.place(hip, heading, lean=.55*lean, roll=.045*max(-2., min(2., run.dot(left))))
        for side, sign in (("L", 1), ("R", -1)):
            spot, way, pitch = self.foot(side, t)
            who.foot(side, spot, way, pitch, knee=hip+ahead*2+left*sign*.5)
        who.spine(bend=.75*lean, twist=float(self.twist(t)[0]))
        frame = Matrix((self.right, self.ahead, UP)).transposed()
        grip = ground+frame @ Vector(self.hand(t))
        # self.wrist gives thumb direction along local Y and the palm along local Z.
        way = frame @ self.wrist(t)
        along, palm = way.col[1], way.col[2]
        elbow = grip-self.ahead*.12+frame @ Vector((.42, -.30, -.38))
        who.grip("R", grip, along, GRIP, palm=palm, elbow=elbow)
        rest = 1-max(pulse(at-.62, at-.30, at+.55, at+.92, t) for at, _ in self.hits)
        throat = grip+along*.20
        hold = ground+frame @ Vector(self.free(t))
        spot = hold.lerp(throat-self.right*.05, rest)
        who.arm("L", spot, palm=self.right.lerp(-UP, .4), fingers=self.ahead+self.right*.4, elbow=spot+frame @ Vector((-.35, -.25, -.40)))
        who.hand("L", "open", .35)
        who.look(ball, head=.75)
        effort = max(pulse(at-.12, at-.02, at+.06, at+.25, t) for at, _ in self.hits)
        who.face(squint=.35, press=.5*effort, sneer=.3*effort, jaw=.10*(1-effort), blink=people.blinks(t, self.side))
        who.breathe(t, .6, 1.2)
        who.update()
        self.racket.matrix_world = who.held("R", GRIP) @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))


def tennis() -> Pose:
    seconds = duration("tennis")
    look.sky("trade", azimuth=radians(238))
    look.grade(.65)
    cam: Any = look.camera(38, 8)
    # A sports camera's fast shutter: at .4 the ball smears to three times its width and fades out.
    look.budget(shutter=.15)
    place(tennis_court(seed=3))
    garden = Garden(seed=12, wind=3.5, heading=radians(20))
    # The lawn lies below the clay and meets the top of the kerb.
    garden.ground((120, 120), lambda x, y: np.where((np.abs(x) < 9.9) & (np.abs(y) < 18.9), -.12, .0), "meadow", cells=240, focus=1.)
    court = [(0, y, 9.6) for y in (-9, 0, 9)]
    for x, y, w, d in ((-15.5, 0, 11, 44), (16.5, 0, 13, 44), (0, 24.5, 20, 11)):
        garden.meadow((x, y), (w, d), style="lawn", coarse=True, clear=court)
    for x in (-10.3, 10.3):
        garden.hedge([(x, -17.5), (x, 17.5)], height=1.5, width=.9)
    garden.hedge([(-9.6, 19.3), (9.6, 19.3)], height=1.6, width=.9)
    rng = np.random.default_rng(8)
    for x, start in ((12.6, -13.), (-14.2, -15.)):
        # The camera ends above the near left corner, so no crown stands there.
        for k in range(6) if x > 0 else range(3, 6):
            at = (x+rng.uniform(-.5, .9)*np.sign(x), start+5.4*k+rng.uniform(-.9, .9), 0)
            garden.palm(at, rng.uniform(4.2, 7.2), detail="near" if k < 3 or x < 0 else "far")
    for at, kind, height in (((17.5, 4, 0), "almond", 6.5), ((18.5, -7, 0), "olive", 5.), ((-17, 9, 0), "almond", 6.), ((6, 24, 0), "olive", 5.5), ((-7, 25, 0), "almond", 7.)):
        garden.tree(at, kind, height, detail="far")
    for k in range(9):
        side = 1 if k % 2 else -1
        garden.bush((side*(11.7+rng.uniform(0, .6)), -15+3.6*k, 0), rng.uniform(.5, .85), blooms=26, flower="hibiscus")
    place(bench(1.8), (-8.4, -3.2, 0), HALF)
    place(bench(1.8), (-8.4, 3.6, 0), HALF)

    emeka = people.person("emeka", detail=1, eyes="brown")
    sofia = people.person("sofia", detail=1, eyes="brown", brow="soft")
    dress(emeka, ["tee", "shorts"], colours={"tee": "#ecebe4", "shorts": "#22304e"})
    dress(sofia, ["tee", "shorts"], colours={"tee": "#e8e6de", "shorts": "#e4e1d8"})
    hair(emeka, "buzz", "black", cheap=True, strands=2.)
    hair(sofia, "tied", "dark", cheap=True, strands=2.)
    for who in (emeka, sofia):
        shoes(who, "lace", "#d9d6cc", socks="#e2e0da")
    near = Player(emeka, 1, ((0, "forehand"), (2, "forehand"), (4, "backhand"), (6, "backhand")), place(tennis_racket((.42, .05, .03))))
    far = Player(sofia, -1, ((1, "backhand"), (3, "forehand"), (5, "backhand"), (7, "forehand")), place(tennis_racket()))
    ball = place(tennis_ball())
    bounces = [rally_bounce(a[0], b[0]) for a, b in pairwise(RALLY_STROKES)]

    def pose(q: float) -> None:
        t = RALLY_SECONDS*q
        rise = .9*ease(0, .60, q)+.1*ease(.2, 1.1, q)
        # A real ball is 33 mm in radius. It grows as the camera leaves, to stay two pixels wide in the small film.
        radius = .042+.022*rise
        spot = ball_at(t, radius)
        press = max(max(0., 1-abs(t-b)*45) for b in bounces)
        way = ball_at(min(RALLY_SECONDS, t+.01), radius)-spot
        spin = Matrix.Rotation(atan2(way.y, way.x), 3, "Z") @ Matrix.Rotation(23*t, 3, "Y") @ Matrix.Rotation(.7, 3, "X")
        ball.matrix_world = (Matrix.Translation(spot-UP*radius*.18*press) @ Matrix.Diagonal((radius*(1+.10*press),)*2+(radius*(1-.18*press), 1))
                             @ spin.to_4x4())
        near.pose(t, spot)
        far.pose(t, spot)
        # Fitted to the rally: both players stay inside the frame with room around them.
        eye = Vector((-3.9, -18.3, 6.3)).lerp(Vector((-12.7, -23.5, 17.3)), rise)
        target = Vector((.2, -5.4, .8)).lerp(Vector((.8, -.4, 0)), rise)
        look.aim(cam, eye+look.shake(q, seconds, 1.6), target, focus=14+12*rise, focal=30+rise)
        garden.sway(q*seconds)

    return pose


def setup(name: str) -> Pose:
    look.lens()
    return {"tennis": tennis}[name]()
