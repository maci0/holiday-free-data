"""The park of stone heads: four visitors arrive, marvel and applaud, and the camera climbs to show the islet."""

from itertools import pairwise
from math import cos, pi, radians, sin, tau
from typing import Any

import cinema_interiors as kit
import cinema_people as people
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_distance import cap_textures, far_island, palm_row
from cinema_flora import Garden, fractal, surface
from cinema_look import aim, camera, grade, lens, sky
from cinema_shore import distant_sea
from cinema_staging import (
    Mark,
    Steps,
    bump,
    clap,
    drift,
    ease,
    idle,
    lighten,
    pulse,
    widen,
)
from cinema_tuff import monolith, rope
from film_timing import duration, frame_rate
from mathutils import Matrix, Vector

SECONDS = duration("abprwund") - 1 / frame_rate("abprwund", "FILMHI")
Field = np.ndarray
# Heads as x, y, height, the direction they face, and mesh detail.
HEADS = ((-2.75, 3.1, 6.5, -1.02, 2), (1.35, 3.4, 7.1, -1.74, 2), (5.10, 3.5, 5.6, -1.98, 2), (-6.6, 4.4, 5.15, -.92, 1), (8.35, 5.6, 4.6, -2.15, 1))


def _step(low: float, high: float, x: Field) -> Field:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def _reach(x: Field, y: Field) -> Field:
    """0 at the middle of the islet and 1 at its waterline."""
    return np.hypot(x / 31., (y - 3.) / 22.5) + .10 * fractal(x * .055, y * .055, 4, 3)


def land(x: Field, y: Field) -> Field:
    a = _reach(x, y)
    plateau = 1.9 * (1 - _step(.50, 1.02, a)) - 5.5 * _step(.98, 1.75, a)
    rough = .16 * fractal(x * .16, y * .16, 5, 8) * _step(6., 14., np.hypot(x, y - 1.))
    return plateau + rough + .018 * fractal(x * .9, y * .9, 4, 5) - 1.9


def beach(x: Field, y: Field) -> Field:
    a = _reach(x, y)
    return land(x, y) + .30 * (_step(.62, .90, a) - .55) + .05 * fractal(x * .6, y * .6, 4, 12)


def _path(x: Field) -> Field:
    """Middle line of the footpath: past the figures, then round to the beach on both sides."""
    return -1.35 + .25 * np.sin(x * .45) - .07 * np.clip(np.abs(x) - 6.5, 0, None) ** 2


def trodden(x: Field, y: Field) -> Field:
    """Bare earth where people walk: the path, and a skirt around each figure."""
    slope = .14 * np.clip(np.abs(x) - 6.5, 0, None)
    line = np.abs(y - _path(x)) / np.hypot(1, slope) - 1.5 + .75 * _step(4., 10., np.abs(x))
    for hx, hy, height, _, _ in HEADS:
        line = np.minimum(line, np.hypot(x - hx, y - hy) - .34 * height)
    return land(x, y) + .035 - .055 * _step(-.35, .55, line + .55 * fractal(x * .8, y * .8, 4, 21))


def _over(source: Any, name: str) -> tuple[kit.Shader, Any]:
    """A copy of a kit material to paint on, and the socket that carries its colour."""
    s = kit.Shader.__new__(kit.Shader)
    s.mat = source.copy()
    s.mat.name = name
    s.tree = s.mat.node_tree
    s.bsdf = next(n for n in s.tree.nodes if n.type == "BSDF_PRINCIPLED")
    return s, s.bsdf.inputs["Base Color"].links[0].from_socket


def _shore_sand() -> Any:
    """Sand as it looks from the air: wind ripples, trampled hollows, a wet edge and the line of weed that the tide left."""
    s, color = _over(surface("sand"), "Islet sand")
    place = s.add("TexCoord", out="Object")
    z = s.add("SeparateXYZ", out="Z", Vector=place)
    broad, middle = s.noise(.16, 5., place), s.noise(.9, 4., place)
    color = s.mix(1., color, s.mix(s.span(broad, .34, .66), (.80, .77, .72), (1.10, 1.09, 1.06)), "MULTIPLY")
    ripples = s.add("TexWave", out="Fac", Vector=place, Scale=.62, Distortion=5., Detail=2., Detail_Scale=.5)
    calm = s.span(s.noise(.11, 3., place), .42, .60)
    color = s.mix(1., color, s.mix(s.math("MULTIPLY", ripples, calm), (.90, .89, .87), (1.05, 1.05, 1.05)), "MULTIPLY")
    pits = s.add("TexVoronoi", out="Distance", use={"feature": "SMOOTH_F1"}, Vector=place, Scale=2.1)
    trampled = s.span(middle, .50, .66)
    color = s.mix(s.math("MULTIPLY", s.span(pits, .36, .10), s.math("MULTIPLY", trampled, .30)), color, (.30, .24, .17))
    # Heights are those of the ground; the sea stands at -1.9.
    ragged = s.math("ADD", z, s.math("MULTIPLY", s.math("SUBTRACT", s.noise(.35, 4., place), .5), .22))
    wrack = s.math("MULTIPLY", s.span(ragged, -1.63, -1.58), s.span(ragged, -1.49, -1.54))
    old = s.math("MULTIPLY", s.span(ragged, -1.36, -1.33), s.span(ragged, -1.27, -1.30))
    weed = s.math("MULTIPLY", s.math("ADD", wrack, s.math("MULTIPLY", old, .55)), s.span(s.noise(3.2, 5., place, .7), .47, .60), clamp=True)
    color = s.mix(s.math("MULTIPLY", weed, .85), color, (.095, .068, .038))
    color = s.mix(s.math("MULTIPLY", s.span(ragged, -1.66, -1.80), .55), color, (.27, .215, .145))
    tall = s.math("ADD", s.math("MULTIPLY", s.math("MULTIPLY", ripples, calm), .030), s.math("MULTIPLY", s.math("MULTIPLY", pits, trampled), .16))
    under = s.bsdf.inputs["Normal"].links[0].from_socket
    return s.shade(Base_Color=color, Normal=s.add("Bump", Strength=.8, Distance=1., Height=tall, Normal=under))


def _worn_grass() -> Any:
    """Lawn with lush hollows, straw where it dries out first, and darker cushions of clover."""
    s, color = _over(surface("lawn"), "Islet grass")
    place = s.add("TexCoord", out="Object")
    color = s.mix(s.span(s.noise(.17, 5., place), .47, .64), color, s.mix(1., color, (1.42, 1.36, .92), "MULTIPLY"))
    color = s.mix(s.math("MULTIPLY", s.span(s.noise(.24, 4., s.add("VectorMath", use={"operation": "ADD"}, i0=place, i1=(31., 7., 0.))), .52, .64), .75),
                  color, s.mix(1., color, (.48, .66, .40), "MULTIPLY"))
    cushions = s.span(s.noise(1.3, 3., place), .56, .66)
    return s.shade(Base_Color=s.mix(s.math("MULTIPLY", cushions, .6), color, s.mix(1., color, (.50, .72, .42), "MULTIPLY")))


def _trail() -> None:
    """Turned chestnut posts and a manila rope between the path and the figures."""
    timber, build = kit.veneer("oldwood", gloss=.05, dust=.4), kit.Build()
    posts = [(-9.4 + 1.72 * j, .62 + .22 * sin(j * 1.1)) for j in range(12)]
    for j, (x, y) in enumerate(posts):
        z = float(land(np.array(x), np.array(y)))
        tilt = Matrix.Rotation(.03 * sin(j * 5.1), 3, "X") @ Matrix.Rotation(.03 * cos(j * 3.7), 3, "Y")
        build.lathe((x, y, z - .1), [(.052, 0), (.050, .60), (.049, .665), (.040, .680), (.042, .700), (.049, .712), (.047, .755), (.034, .780), (0, .787)],
                    timber, segments=22, turn=tilt)
    build.done("Trail posts")
    for (x0, y0), (x1, y1) in pairwise(posts):
        z0, z1 = (float(land(np.array(x), np.array(y))) + .592 for x, y in ((x0, y0), (x1, y1)))
        rope([(x0 + (x1 - x0) * i / 12, y0 + (y1 - y0) * i / 12, z0 + (z1 - z0) * i / 12 - .13 * sin(i * pi / 12)) for i in range(13)], .0105)


def _notice() -> None:
    """The park's reading desk: an enamelled plate on two oak legs."""
    x, y = -4.55, -.42
    root = kit.empty("Park notice", (x, y, float(land(np.array(x), np.array(y)))), turn=.22)
    timber, build = kit.veneer("oldwood", gloss=.05, dust=.4), kit.Build()
    tip = Matrix.Rotation(.62, 3, "X")
    for side in (-1, 1):
        build.box((side * .33, 0, .42), (.075, .075, 1.0), timber, bevel=.006)
    build.box((0, 0, .925), (.90, .56, .030), timber, bevel=.005, turn=tip, grain=0)
    build.box((tip @ Vector((0, 0, .0185)) + Vector((0, 0, .925)))[:], (.84, .50, .004), kit.lacquer((.035, .085, .155), rough=.16), bevel=.0015, turn=tip)
    build.done("Notice desk", root)
    plate = kit.empty("Plate", (tip @ Vector((0, 0, .0215)) + Vector((0, 0, .925)))[:], root)
    plate.rotation_euler.x = .62
    white = kit.lacquer((.70, .68, .60), rough=.2)
    kit.lettering("LE PARC DES MOAÏ", .040, white, parent=plate, at=(0, .175, 0), upright=False, bold=True, depth=.0006)
    for k in range(7):
        kit.lettering(("Figures de tuf volcanique, taillées", "dans la carrière du cratère nord.", "Elles regardent la baie depuis", "que le premier canot y toucha terre.",
                       "", "Merci de rester derrière", "la corde.")[k] or " ", .0125, white, parent=plate, at=(0, .105 - .036 * k, 0), upright=False, depth=.0003, sans=True)


def _rubble(garden: Garden) -> None:
    """Fallen blocks and packing stones round each foot, half buried."""
    rng = np.random.default_rng(11)
    for hx, hy, height, turn, _ in HEADS:
        for k in range(15):
            a = tau * k / 15 + rng.uniform(-.15, .15)
            r = height * (.215 + .02 * rng.random()) * (1 + .12 * cos(2 * (a - turn)))
            size = height * rng.uniform(.045, .115)
            x, y = hx + r * cos(a), hy + r * sin(a)
            garden.rock(("boulder", "slab", "beachrock")[k % 3], (x, y, float(land(np.array(x), np.array(y)))), size=size, sink=.38, value=.9,
                        tilt=(float(rng.uniform(-.3, .3)), float(rng.uniform(-.3, .3))))


def visitors() -> Any:
    """The guide and three visitors. Footsteps .92 s, delight 3.7 s, applause 11.3 to 15.1 s."""

    def floor(x: float, y: float) -> float:
        return float(max(trodden(np.array(x), np.array(y)), land(np.array(x), np.array(y))))

    def mark(x: float, y: float, dx: float, dy: float) -> Mark:
        return Mark(x, y, floor(x, y), people.facing(dx, dy))

    guide = people.person("dario", detail=1, eyes="brown")
    tall = people.person("arlo", detail=1, eyes="blue")
    green = people.person("nadia", detail=1)
    coral = people.person("yuki", detail=1)
    # Top, its colour, bottom, its colour, shoe leather, and whether the top goes inside the waistband.
    clothes = ((guide, "rolled", "#d9cba6", "chinos", "#b9a67e", "#6b4a2c", True), (tall, "camp", "#4d6f9c", "chinos", "#a8956c", "#4a2c1a", False),
               (green, "ladyshirt", "#3f7a58", "slacks", "#d6cdb9", "#8a5a34", False), (coral, "blouse", "#c8643f", "slacks", "#3d4c63", "#5a3018", True))
    for who, top, shade, bottom, cloth, leather, tuck in clothes:
        lighten(wardrobe.dress(who, (top, bottom), {top: shade, bottom: cloth}, fabrics={top: "linen", bottom: "linen"}, tuck=tuck))
        wardrobe.shoes(who, "derby" if who in (guide, tall) else "flats", leather)
    widen(wardrobe.hair(guide, "side_part", "grey", under=.72, strands=.4), 1 / .4)
    wardrobe.hat(guide, "straw", push=.10)
    widen(wardrobe.hair(tall, "messy", "sandy", seed=2, strands=.4), 1 / .4)
    widen(wardrobe.hair(green, "curly", "black", seed=4, strands=.35), 1 / .35)
    widen(wardrobe.hair(coral, "bob", "black", seed=6, strands=.35), 1 / .35)
    middle, left, right = (Vector((x - .55 * sin(turn), y - .5, h * .80)) for x, y, h, turn, _ in (HEADS[1], HEADS[0], HEADS[2]))
    walks = {
        "guide": Steps(guide, mark(-2.05, -.62, .62, -.80), mark(-1.95, -.50, .30, .95), begin=3.35, count=3, pace=.50, first="R", ground=floor),
        "tall": Steps(tall, mark(-1.35, -3.65, .16, 1), mark(-.72, -.72, .22, 1), begin=.62, count=6, pace=.50, ground=floor),
        "green": Steps(green, mark(.05, -4.05, .08, 1), mark(.38, -.98, .02, 1), begin=.40, count=6, pace=.54, first="R", ground=floor),
        "coral": Steps(coral, mark(1.10, -3.55, .10, 1), mark(1.52, -.70, -.16, 1), begin=.80, count=6, pace=.49, ground=floor),
    }

    def act(who: Any, name: str, t: float, seed: float) -> Mark:
        who.reset()
        return walks[name].pose(t, shift=drift(t, seed))

    def pose(q: float) -> None:
        t = q * SECONDS
        applause = pulse(11.05, 11.55, 14.6, 15.3, t)

        # The guide greets them, turns and presents the row, then opens both hands to the applause.
        now = act(guide, "guide", t, 1.)
        idle(guide, t, 1., people.blinks)
        welcome, present = pulse(-.6, .1, 2.9, 3.6, t), pulse(3.5, 4.5, 8.2, 9.3, t)
        guide.arm("R", now(-.30, .34, 1.10 + .03 * sin(t * 4.2)), palm=now.way(.35, .25, .9), fingers=now.way(-.35, 1, .15), blend=welcome)
        sweep = ease(4.6, 7.4, t)
        guide.arm("R", now(-.62 + .30 * sweep, .30 + .10 * sweep, 1.50 + .10 * sin(t * 1.3)), palm=now.way(.5, .3, .8), fingers=now.way(-.75 + .5 * sweep, .7, .45),
                  elbow=now(-.6, -.1, .9), blend=present)
        guide.hand("R", "open", max(welcome, present) * .8)
        guide.arm("L", now(.20, .24, .98), palm=now.way(-.8, -.3, .4), fingers=now.way(-.6, .8, .2), blend=present * .7)
        bow = pulse(11.2, 12.2, 13.6, 15.0, t)
        guide.arm("L", now(.44, .30, 1.02), palm=now.way(.1, .4, .9), fingers=now.way(.7, .7, .1), blend=bow)
        guide.arm("R", now(-.44, .30, 1.02), palm=now.way(-.1, .4, .9), fingers=now.way(-.7, .7, .1), blend=bow)
        guide.hand("L", "open", bow)
        guide.spine(bend=.16 * pulse(12.0, 12.7, 13.0, 13.9, t), twist=-.30 * bow)
        crowd = walks["green"].where(t)(0, .03, 1.60).lerp(middle, pulse(3.0, 3.8, 9.6, 10.4, t))
        guide.look(crowd, head=.75)
        guide.face(smile=.55 + .3 * bow, brow_up=.35 * present)
        guide.say("voila, le parc des moai", t, start=3.9, pace=9.)
        guide.update()

        # The tall one tips his head back, points at the middle figure and turns to share it.
        now = act(tall, "tall", t, 2.)
        idle(tall, t, 2., people.blinks)
        point, share = pulse(3.9, 4.8, 7.9, 8.9, t), pulse(5.7, 6.2, 7.2, 7.8, t)
        jab = .05 * bump(5.1, .16, t) + .04 * bump(5.5, .16, t)
        tall.arm("R", now(-.40, .46 + jab, 1.78 + jab), palm=now.way(.75, .1, -.6), fingers=now.way(-.10, .80, .62), elbow=now(-.62, .1, 1.1), blend=point)
        tall.hand("R", "point", point)
        shade = pulse(8.9, 9.6, 10.4, 11.1, t)
        tall.arm("R", now(-.10, .19, 1.76), palm=now.way(0, .25, -1), fingers=now.way(1, .25, 0), elbow=now(-.6, .25, 1.45), blend=shade)
        tall.hand("R", "flat", shade)
        clap(tall, now, t, applause, rate=3.15, phase=.2, up=.72)
        tall.look(middle.lerp(walks["green"].where(t)(0, .03, 1.60), share), head=.72)
        tall.spine(bend=-.10 * (1 - applause) * ease(2.6, 4., t), twist=-.12 * point - .2 * share)
        tall.face(smile=.45 + .4 * share, jaw=.16 * pulse(3.1, 3.6, 4.6, 5.2, t), brow_up=.6 * pulse(3., 3.5, 5.4, 6.2, t))
        tall.update()

        # In green: both hands fly to the mouth, then open wide.
        now = act(green, "green", t, 3.)
        idle(green, t, 3., people.blinks)
        gasp, wide = pulse(3.3, 3.85, 5.0, 5.7, t), pulse(5.1, 5.9, 7.5, 8.5, t)
        bounce = .03 * wide * abs(sin(t * 8.))
        for side, sign in (("L", 1), ("R", -1)):
            green.arm(side, now(sign * .085, .15, 1.40), palm=now.way(-sign * .45, -1, .1), fingers=now.way(-sign * .35, -.15, 1), elbow=now(sign * .36, .22, 1.05),
                      blend=gasp)
            green.arm(side, now(sign * .50, .22, 1.62 + bounce), palm=now.way(-sign * .4, .8, .2), fingers=now.way(sign * .35, .25, 1), elbow=now(sign * .6, .05, 1.1),
                      blend=wide)
            green.hand(side, "open", max(gasp * .5, wide), spread=.4 * wide)
        clap(green, now, t, applause, rate=3.7, phase=.55, up=.73, ahead=.26)
        green.look(middle.lerp(tall.point("head"), pulse(6.0, 6.5, 7.6, 8.3, t)).lerp(left, pulse(8.6, 9.4, 10.6, 11.2, t)), head=.75)
        green.spine(bend=-.08 * ease(2.8, 4., t) * (1 - applause))
        green.face(smile=.6 * ease(4.8, 5.6, t), wide=.5 * gasp, jaw=.35 * pulse(3.1, 3.6, 5.2, 6., t), brow_up=.8 * pulse(3., 3.5, 6., 7., t))
        green.update()

        # In coral: both arms go up.
        now = act(coral, "coral", t, 4.)
        idle(coral, t, 4., people.blinks)
        up = pulse(4.0, 4.6, 6.8, 7.7, t)
        pump = .05 * abs(sin((t - 4.0) * 6.3)) * up
        for side, sign in (("L", 1), ("R", -1)):
            coral.arm(side, now(sign * .30, .10, 1.86 + pump), palm=now.way(-sign * .2, 1, .1), fingers=now.way(sign * .12, .1, 1), elbow=now(sign * .7, .05, 1.4), blend=up)
            coral.hand(side, "fist" if side == "R" else "open", up * .9)
        clap(coral, now, t, applause, rate=3.95, phase=.1, up=.74, ahead=.25, wide=.15)
        coral.look(middle.lerp(right, pulse(2.4, 3.2, 8.6, 9.6, t)), head=.75)
        coral.spine(bend=-.08 * ease(2.8, 4., t) * (1 - applause))
        coral.shrug(.5 * up)
        coral.face(grin=.8 * up, smile=.45)
        coral.update()

    return pose


def abprwund() -> Any:
    day = sky("trade", azimuth=radians(-128))
    lens()
    garden = Garden(seed=23, wind=4.5, heading=.5)
    # Three sheets at almost one height: whichever is highest shows, so their edges wander like real wear.
    garden.ground((150, 120), height=beach, surface=_shore_sand(), center=(0, 3), cells=230)
    garden.ground((60, 46), height=trodden, surface="sandy_soil", center=(0, 3), cells=230)
    garden.ground((150, 120), height=land, surface=_worn_grass(), center=(0, 3), cells=260)
    for index, (x, y, height, turn, detail) in enumerate(HEADS):
        monolith(index, height, at=(x, y, float(land(np.array(x), np.array(y)))), turn=turn, detail=detail)
    _rubble(garden)
    _trail()
    _notice()

    walk = [(float(x), float(_path(x)), 1.6 - .75 * float(_step(4., 10., np.abs(x)))) for x in np.linspace(-17, 17, 49)]
    clear = [(x, y, .30 * h) for x, y, h, _, _ in HEADS] + walk
    garden.meadow((-1., 1.0), (17, 9), height=.10, clear=clear)
    # Grass runs to a ragged line short of the sand, and thins out where feet cross it.
    gx, gy = (g.ravel() for g in np.meshgrid(np.arange(-33, 33.1, 1.5), np.arange(-22, 27.1, 1.5)))
    past = _reach(gx, gy) + .05 * fractal(gx * .35, gy * .35, 3, 31) > .70
    shore = [(float(x), float(y), 1.25) for x, y in zip(gx[past], gy[past], strict=True)]
    bed = [(-1. + dx, 1. + dy, 1.) for dx in np.arange(-7.8, 7.9, 1.3) for dy in np.arange(-3.8, 3.9, 1.3)]
    garden.meadow((0., 2.5), (62, 46), height=.15, clear=[*clear, *shore, *bed], coarse=True)
    low = garden.spread((0, 2.5), (54, 38), 210, clear=[*clear, *shore, *bed], patchy=.8, gap=.7)
    garden.scatter("seagrape", low[::2], size=(.5, 1.3))
    garden.scatter("fern", low[1::2], size=(.6, 1.2))
    palms = ((-12.5, 6.5, 9.2, 1.9, 2.6), (-14.8, 9.4, 10.4, 1.2, 2.2), (12.9, 8.2, 9.8, 1.7, .5), (15.2, 4.2, 8.6, 2.1, -.2), (3.6, 13.8, 10.8, .9, 1.2),
             (-4.6, 15.2, 9.7, 1.4, 1.9), (-1.6, 16.6, 11.2, .6, .4), (-17.5, -2.5, 8.2, 2.3, 3.3), (18.5, -3.8, 8.9, 2.2, -.5), (9.8, 15.4, 10.1, 1.1, 1.))
    for front in (True, False):
        palm_row(garden, [(x, y, float(land(np.array(x), np.array(y))), h, lean, toward) for x, y, h, lean, toward in palms if (y < 12) == front], shapes=2, detail="near" if front else "far")
    for x, y, h, kind in ((-9.6, 12.4, 6.2, "almond"), (7.2, 13.2, 6.8, "almond"), (-19.5, 5.4, 5.4, "olive")):
        garden.tree((x, y, float(land(np.array(x), np.array(y)))), kind, height=h, detail="far")
    for x, y, r in ((-8.8, 8.2, 1.1), (11.2, 9.6, 1.3), (-11.4, 2.6, .8), (12.6, 1.4, .9), (1.6, 11.8, 1.2), (-2.4, 12.6, 1.)):
        garden.bush((x, y, float(land(np.array(x), np.array(y)))), r, flower="hibiscus" if x > 0 else "plumeria")
    fringe = garden.spread((0, 3), (58, 44), 1500, patchy=.6)
    keep = np.array([(x, y) for x, y in fringe[:, :2] if .70 < float(_reach(np.array(x), np.array(y))) < .88])
    garden.scatter("dune", keep, size=(.5, 1.1))
    garden.litter((0, -1.5), (16, 6))
    far_island(garden, (-330, 760, -1.9), radius=230, peak=88, seed=2)
    far_island(garden, (420, 1250, -1.9), radius=330, peak=130, seed=5)

    def depth(x: Field, y: Field) -> Field:
        return np.maximum(.02, -1.9 - land(x, y)) + 9. * _step(1.6, 3.6, _reach(x, y))

    sea = distant_sea(wind=5.5, heading=.5, depth=depth, level=-1.9, sun=day.sun)

    acting = visitors()
    cap_textures(1024, keep=("sky",))
    cam = camera(24, fstop=5.6)

    def pose(q: float) -> None:
        t = q * SECONDS
        lift, drift = ease(.29, .985, q), ease(0., .60, q)
        # The iris closes as pale sand fills the picture.
        grade(exposure=.47 + .16 * ease(.32, .54, q) - .56 * ease(.54, .90, q))
        start = Vector((-2.75 + .75 * drift, -6.7 + .25 * drift, 1.62))
        # A crane that first rises, then swings out over the water.
        out = Vector((17.5 * lift ** 1.35, -27. * lift ** 1.25, 34. * lift ** 1.1))
        target = Vector((-.35, 2.4, 3.35)).lerp(Vector((.4, 1.6, -1.2)), ease(.27, .88, q))
        aim(cam, start + out, target, focus=Vector((0, 1.2, 2.)))
        garden.sway(t)
        sea.pose(t)
        acting(q)

    return pose
