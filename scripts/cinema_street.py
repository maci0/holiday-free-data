"""The guesthouse arrival, the coast drive and the soap gag.

Scenes run along +Y in metres. Each builder returns pose(q); times inside are in seconds.
"""

from collections.abc import Callable
from math import cos, pi, radians, sin, tau

import bpy
import cinema_look as look
import cinema_masonry as build
import numpy as np
from cinema_flora import Garden, fractal
from cinema_look import aim, camera, shake
from film_timing import duration
from mathutils import Vector

Pose = Callable[[float], None]


def ease(t: float, start: float = 0., stop: float = 1.) -> float:
    """Smooth 0..1 with no jump in speed or acceleration."""
    t = min(1., max(0., (t - start) / (stop - start)))
    return t * t * t * (t * (6 * t - 15) + 10)


def braked(t: float, speed: float, brake: float, halt: float) -> tuple[float, float]:
    """Distance and speed of a car that cruises, then slows on a cosine to a stop."""
    if t <= brake:
        return speed * t, speed
    s = min(1., (t - brake) / (halt - brake))
    return speed * (brake + (halt - brake) * (s + sin(pi * s) / pi) / 2), speed * (1 + cos(pi * s)) / 2


def figure(at: tuple[float, float, float], height: float = 1.75) -> bpy.types.Object:
    """A plain stand-in with the bulk of a person."""
    s = build.Shape()
    build.MAKERS["stand-in"] = lambda: look.plastic((.45, .42, .38), name="stand-in")
    s.lathe([(.0, 0), (.13, .02), (.12, .45), (.17, .52), (.20, .75), (.17, .80), (.06, .84), (.10, .90), (.09, .98), (.0, 1.)], (0, 0, 0), "stand-in")
    obj = build.place(build.cached("stand-in", lambda shape: shape.__dict__.update(s.__dict__)), at)
    obj.scale = (1, 1, height)
    return obj


def car_stand_in(color: look.RGB) -> bpy.types.Object:
    """The bulk of a convertible, nose along +X, until the craft kit's car is in."""
    build.MAKERS["body"] = lambda: build._own_color(.25, 1.)
    s = build.Shape()
    build.MAKERS["tyre"] = look.rubber
    outline = [(-2.25, .45), (2.2, .42), (2.3, .62), (2.1, .82), (.75, .95), (.62, .92), (-1.0, .92), (-1.9, .95), (-2.3, .78)]
    s.frame = build.Matrix.Rotation(-pi / 2, 4, "Z")
    s.extrude([(x, z) for x, z in outline], -.82, .82, "body")
    s.frame = build.Matrix.Identity(4)
    for x in (-1.35, 1.4):
        for y in (-.72, .72):
            s.tube(((x, y - .09, .33), (x, y + .09, .33)), .33, "tyre", 28)
    return build.place(build.cached("car", lambda shape: shape.__dict__.update(s.__dict__)), color=color)


# abbbonly ------------------------------------------------------------------------------------------

DOORS = ((.020, .055, .075), (.150, .014, .014), (.016, .060, .034), (.018, .018, .020), (.240, .190, .095), (.055, .085, .110))


def window_box(garden: Garden, house: bpy.types.Object, x: float, z: float, width: float, near: bool) -> None:
    """A painted trough of flowers on a sill, in the house's own frame."""
    def trough(s: build.Shape) -> None:
        for low, high in (((0, -.27, -.20), (width, -.25, 0)), ((0, -.10, -.20), (width, -.08, 0)), ((0, -.25, -.20), (.02, -.10, 0)),
                          ((width - .02, -.25, -.20), (width, -.10, 0)), ((.02, -.25, -.20), (width - .02, -.10, -.03))):
            s.box(low, high, "soil" if high[2] < 0 else "shutter")
        for a in (.12, width - .16):
            s.box((a, -.24, -.26), (a + .035, -.02, -.20), "iron")
    build.place(build.cached(f"trough {width:.2f}", trough), (x, 0, z + .20), parent=house, color=(.035, .075, .055))
    bpy.context.view_layer.update()
    spots = [house.matrix_world @ Vector((x + width * (k + .5) / 4, -.175, z + .19)) for k in range(4)]
    for k, spot in enumerate(spots if near else spots[::2]):
        garden.bush((spot.x, spot.y, spot.z), .15 if near else .22, .19, flower="bougainvillea" if k % 2 else "hibiscus", leaf="sprig", blooms=4)


def arrival() -> Pose:
    look.sky("trade", azimuth=radians(213))
    look.grade(.25)
    look.lens()
    seconds = duration("abbbonly")
    width, front, kerb = build.GUESTHOUSE[0], 6.4, .125
    host_at = Vector((front - .52, 22.65, kerb + .84))
    build.road(3.2, -24, 63, walk=3.2)
    build.patch((.5, 6.2), (1.7, 14.4))
    build.patch((-2.6, 27.), (-1.2, 33.))
    rows: dict[tuple[int, int], bpy.types.Object] = {}
    for k in range(-6, 7):
        rows[1, k] = build.guesthouse((front, 23.85 + k * width, kerb), -pi / 2, "left" if k % 2 == 0 else "right", door=DOORS[k * 5 % 6], seed=k % 3)
        rows[-1, k] = build.guesthouse((-front, 17.1 + k * width, kerb), pi / 2, "right" if k % 2 else "left", door=DOORS[(k * 5 + 2) % 6], seed=(k + 1) % 3)
    # The street ends at a crossing with one more terrace behind it.
    ground = build.Shape()
    ground.quad((-90, 63, -.03), (90, 63, -.03), (90, 120, -.03), (-90, 120, -.03), "asphalt")
    build.place(ground.mesh("crossing"))
    for k in range(-4, 4):
        build.guesthouse((k * width - 1.2, 74, kerb), 0., "left" if k % 2 else "right", door=DOORS[k % 6], seed=k % 3)
    for y in (-8.5, 9., 26.5, 44.):
        build.lamp_post((3.62, y, kerb), .1)
        build.lamp_post((-3.62, y + 8, kerb), .2)
    garden = Garden(seed=11, wind=3.2, heading=.6)
    for side, k in ((1, -3), (1, -2), (1, -1), (1, 0), (1, 1), (1, 3), (-1, 0), (-1, 1), (-1, 3)):
        plain = (k % 2 == 0) if side > 0 else (k % 2 != 1)
        for x in ((2.44, 4.54) if plain else (.86, 2.96)):
            window_box(garden, rows[side, k], x, 1.46, .98, side > 0 and k > -2)
    garden.tree((-4.9, 38., kerb), "olive", 5.2)
    garden.tree((4.7, 47., kerb), "rosewood", 5.6)
    garden.tree((-14, 80., 0), "almond", 11., detail="far")
    garden.tree((11, 84., 0), "rosewood", 12., detail="far")
    build.sign_board("B&B", (front, 21.68, 4.18))
    host = figure((host_at.x, host_at.y, host_at.z), 1.68)
    walker = figure((-4.6, 24., kerb), 1.76)
    cam = camera(24, fstop=5.6)

    def pose(q: float) -> None:
        t = q * seconds
        gone, speed = braked(t, 5.2, 4.5, 8.3)
        total = braked(9., 5.2, 4.5, 8.3)[0]
        y = 20.4 + gone - total
        x = 1.62 + .55 * ease(t, 4.2, 7.9)
        turn = ease(t, 7.0, 10.4)
        eye = Vector((x + .38, y, 1.22)) + shake(q, seconds, .25 + .75 * speed / 5.2)
        ahead = Vector((x + .55, y + 12, 1.62))
        door = Vector((5.55, 22.55, 2.42))
        aim(cam, eye, ahead.lerp(door, turn), focus=ahead.lerp(host_at + Vector((0, 0, 1.4)), turn))
        cam.data.lens = 24 + 2 * turn
        walker.location.y = 27.5 - 1.25 * t
        host.rotation_euler.z = .2 * turn
        garden.sway(t)
    return pose


# oel -----------------------------------------------------------------------------------------------


def soap_case() -> bpy.types.Object:
    """A painted tin case with raised lettering. Its origin is the middle of the handle grip; X runs along it."""
    green = (.012, .098, .036)
    build.MAKERS["case"] = lambda: look.paint(green, rough=.24, coat=.45, chips=.75, dust=.55, under=(.30, .29, .27), name="Case enamel")
    build.MAKERS["case trim"] = lambda: look.paint((.030, .17, .062), rough=.30, coat=.3, chips=1., dust=.5, under=(.32, .30, .28), name="Case trim")
    build.MAKERS["case letters"] = lambda: look.paint((.80, .72, .46), rough=.33, chips=.45, dust=.3, under=green, name="Case letters")
    build.MAKERS["hide"] = lambda: look.surface("leather", tint=(.07, .032, .016), size=.6)
    s = build.Shape()
    w, d, top, foot = .30, .105, -.095, -.525

    def slab(z0: float, z1: float, grow: float, name: str, round_: float = .034) -> None:
        ring = [(sx * (w + grow - round_) + round_ * cos(a), sy * (d + grow - round_) + round_ * sin(a))
                for sx, sy, start in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in [pi / 2 * (start + j / 6) for j in range(7)]]
        n = len(ring)
        lip = .005
        levels = ((z0, -lip), (z0 + lip, 0), (z1 - lip, 0), (z1, -lip))
        points = [(px * (1 + inset / w), py * (1 + inset / d), z) for z, inset in levels for px, py in ring]
        s.add(points, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(3) for i in range(n)], name, True)
        s.add(points, (tuple(reversed(range(n))), tuple(range(3 * n, 4 * n))), name)

    slab(foot, top - .085, 0, "case")
    slab(top - .090, top, .005, "case trim")
    slab(foot - .004, foot + .030, .004, "case trim")
    slab(top - .098, top - .084, .009, "case trim")
    for x in (-.185, .185):
        # Latches on the long side, handle posts on the lid.
        s.box((x - .018, -d - .014, top - .135), (x + .018, -d - .002, top - .055), "steel")
        s.box((x - .024, -d - .017, top - .100), (x + .024, -d - .010, top - .080), "steel")
    for x in (-.095, .095):
        s.box((x - .017, -.016, top - .002), (x + .017, .016, top + .007), "steel")
        s.tube(((x, 0, top), (x, 0, top + .042), (x * .93, 0, top + .064)), .0052, "steel", 10)
    s.tube([(-.090 + .018 * k, 0, -.034 + .031 * sin(pi * k / 10)) for k in range(11)], [.010, .0125, .014, .0145, .0145, .0145, .0145, .0145, .014, .0125, .010], "hide", 14)
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (foot + .012, top - .012):
                s.lathe(((.0, .004), (.008, .003), (.010, .0)), (x * (w - .034), y * (d - .030), z + (.008 if z > -.3 else -.016)), "steel", 10)
    case = build.place(s.mesh("soap case"))
    for side in (-1, 1):
        build.lettering("SOAP", .205, "case letters", depth=.0016, parent=case, at=(0, side * (d + .001), (foot + top - .085) / 2 + .004),
                        turn=(pi / 2, 0, 0 if side < 0 else pi), spacing=1.08)
    return case


ROAD = 3.5


def verge(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Sand that laps over the edge of the asphalt, rises to low dunes and falls to the sea on the left."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.abs(x) - ROAD
    ragged = .16 * fractal(x * .9, y * .9, 4, 4) + .07 * fractal(x * 5, y * 5, 3, 5)
    lap = np.clip((out + ragged) / .55, -1, 1)
    height = -.10 * (lap < 0) * -lap + .055 * np.clip(lap, 0, 1)
    height = height + np.clip(out / 4, 0, 1) * (.10 + .13 * fractal(x * .22, y * .22, 4, 6)) + .012 * fractal(x * 2.6, y * 2.6, 3, 7) * np.clip(out * 3, 0, 1)
    dune = np.clip((x - 7) / 14, 0, 1)
    height = height + dune * dune * (1.3 + .9 * fractal(x * .07, y * .07, 3, 8))
    shore = np.clip((-x - 9.5) / 16, 0, 1.6)
    return height - 1.55 * shore


def soap() -> Pose:
    from cinema_shore import TROPICAL, distant_sea

    look.sky("trade", azimuth=radians(238))
    look.grade(.1)
    look.lens()
    seconds = duration("oel")
    build.road(ROAD, -30, 210, walk=.2, kerb=-.25, marks="centre edges")
    garden = Garden(seed=23, wind=4.6, heading=.35)
    garden.ground((190, 330), verge, "sand", center=(0, 95), cells=520, focus=2.3)
    rng = np.random.default_rng(5)
    for i, (side, y) in enumerate((s, y) for y in (-1.5, 5.6, 12.2, 18.6, 25.2) for s in (-1, 1)):
        x = side * (ROAD + rng.uniform(1.9, 3.3))
        y = y + rng.uniform(-1.2, 1.2) + (3.1 if side < 0 else 0)
        garden.palm((x, y, float(verge(x, y)) - .05), rng.uniform(6.8, 9.6), detail="near" if i < 6 else "far")
    far = [(side * (ROAD + rng.uniform(1.7, 4.4)), y + rng.uniform(-2, 2)) for y in np.arange(32, 190, 6.8) for side in (-1, 1)]
    inland = [(rng.uniform(15, 80), rng.uniform(25, 190)) for _ in range(70)]
    spots = np.array(far + inland)
    garden.palms(np.column_stack((spots, verge(spots[:, 0], spots[:, 1]) - .05)), (6.5, 10.))
    grass = garden.spread((ROAD + 7.5, 40), (13, 110), 420, patchy=.75)
    left = garden.spread((-ROAD - 3.6, 40), (5.4, 110), 210, patchy=.7)
    garden.scatter("dune", np.concatenate((grass, left)), size=(.55, 1.15))
    for x, y, r in ((7.2, 10.4, .55), (8.6, 14.2, .8), (6.6, 20.5, .6), (-6.9, 13.5, .6), (-6.4, 24., .7), (9.8, 6.8, .7), (-8., 32., .9), (7.4, 33., .9)):
        garden.bush((x, y, float(verge(x, y)) - .05), r, r * 1.05, flower=None, leaf="seagrape")
    garden.litter((ROAD + 2.4, 9), (4.2, 22))
    garden.jungle((190, 90), (60, 330), depth=120, height=46, beach=0)
    sea = distant_sea(wind=4.5, heading=.4, water=TROPICAL, depth=lambda x, y: np.clip(-1.0 - verge(x, y), 0, 30), level=-1.0)
    walker = figure((5.0, 8.1, .06), 1.78)
    case = soap_case()
    cam = camera(25, fstop=4)
    stand, leave, arrive = Vector((5.05, 8.1, 0)), 9.15, 15.3

    def pose(q: float) -> None:
        t = q * seconds
        stroll = ease(t, leave, arrive) * .35 + .65 * min(1., max(0., (t - leave) / (arrive - leave)))
        x = stand.x - 9.9 * stroll
        y = stand.y + .5 * sin(pi * stroll)
        ground = max(float(verge(x, y)), .075 - .06 * (x / ROAD) ** 2 if abs(x) < ROAD else -1.)
        walker.location = (x, y, ground)
        grip = Vector((x + .02, y - .33, ground + .76))
        case.location = grip
        case.rotation_euler = (.03 * sin(t * 1.3), .05 * sin(tau * t * .95) * min(1., stroll * 8) * (stroll < 1), pi)
        near = ease(t, 1.3, 5.6) * (1 - ease(t, 7.9, 12.0))
        track = ease(t, 9.6, 17.6)
        wide = Vector((-.39 + .85 * track, -7.4 + 3.2 * track, 1.55 + .15 * track))
        close = grip + Vector((-.62, -1.62, .10))
        middle = Vector((2.3 - 3.9 * track, 9.4 - .85 * track, 1.35))
        label = grip + Vector((-.03, 0, -.25))
        focus = Vector((x, y, 1.2)).lerp(label, near)
        aim(cam, wide.lerp(close, near) + shake(q, seconds, .35), middle.lerp(label, near), focus=focus)
        cam.data.lens = 25 + 7 * near
        garden.sway(t)
        sea.pose(t)
    return pose


# abluxus -------------------------------------------------------------------------------------------

LANE = 4.6


def drive() -> Pose:
    look.sky("cumulus", azimuth=radians(-42))
    look.grade(.15)
    look.lens()
    seconds = duration("abluxus")
    build.road(LANE, -40, 190, walk=3.4, paving="flags", marks="centre edges")
    lot, front, kerb = 13.4, -13.6, .125
    plans, walls = ("balcony", "loggia", "terrace"), ("ochre", "white", "rose", "cream", "sea")
    paints = ((.045, .13, .10), (.09, .16, .24), (.16, .055, .035), (.10, .085, .06), (.62, .59, .50))
    garden = Garden(seed=41, wind=3.6, heading=2.6)
    lawn = build.Shape()
    lawn.quad((-60, -60, .10), (-LANE - 3.4, -60, .10), (-LANE - 3.4, 230, .10), (-60, 230, .10), "lawn")
    lawn.quad((LANE + 3.4, -60, .10), (LANE + 12, -60, .10), (LANE + 12, 230, .10), (LANE + 3.4, 230, .10), "lawn")
    lawn.quad((LANE + 12, -60, -.6), (400, -60, -.6), (400, 260, -.6), (LANE + 12, 260, -.6), "bay")
    build.place(lawn.mesh("gardens"))
    rng = np.random.default_rng(8)
    for k in range(-3, 13):
        y = k * lot
        build.villa((front, y, kerb), pi / 2, plans[k % 3], wall=walls[(k * 2) % 5], shutters=paints[(k * 3) % 5], seed=k % 3)
        build.garden_wall((-LANE - 3.55, y - 1.6, kerb), (-LANE - 3.55, y + lot - 2.0, kerb), walls[(k * 2) % 5], gate=1.6 + 4.8)
        path = build.Shape()
        path.quad((0, -.8, 0), (5.3, -.8, 0), (5.3, .8, 0), (0, .8, 0), "flags")
        build.place(build.cached("path", lambda shape, made=path: shape.__dict__.update(made.__dict__)), (front + .1, y + 4.8, kerb + .02))
        close = -1 <= k <= 9
        for dy, dx, r, flower in ((1.1, 1.0, .55, "bougainvillea"), (8.3, 1.1, .6, "hibiscus"), (2.4, 4.4, .5, "plumeria"), (7.4, 4.3, .55, "bougainvillea")):
            if close:
                garden.bush((front + dx, y + dy + rng.uniform(-.3, .3), .1), r, r * 1.5, flower=flower)
        garden.hedge([(front + 5.0, y + 9.8), (front + .3, y + 10.4)], height=1.7, width=.6, dense=.6 if close else .3)
    for i, y in enumerate(np.arange(-32, 165, 7.6)):
        near = -6 < y < 118
        garden.palm((-LANE - 1.0, y + rng.uniform(-.5, .5), kerb), rng.uniform(7.6, 10.2), detail="far")
        garden.palm((LANE + 1.2, y + 3.6 + rng.uniform(-.5, .5), kerb), rng.uniform(7.2, 9.6), detail="far")
        if near and i % 3 == 1:
            garden.tree((front - 9.5 + rng.uniform(-1, 1), y, 0), ("almond", "rosewood", "flametree")[i % 3], rng.uniform(9, 12), detail="far")
    garden.jungle((-95, -90), (-95, 300), depth=130, height=52, beach=0)
    car, escort = car_stand_in((.60, .53, .40)), car_stand_in((.030, .050, .060))
    cam = camera(28, fstop=4)

    def pose(q: float) -> None:
        t = q * seconds
        y, x = -4 + 6.4 * t, -1.9
        car.location, car.rotation_euler = (x, y, .06), (0, 0, pi / 2)
        escort.location, escort.rotation_euler = (x + .1, y - 12.4 + 3.6 * ease(q), .06), (0, 0, pi / 2)
        around = radians(47 + 92 * (.55 * ease(q) + .45 * q))
        reach = 7.9 - 1.5 * sin(pi * q)
        eye = Vector((x + reach * sin(around), y + reach * cos(around), 1.18 + .62 * ease(q))) + shake(q, seconds, .6)
        aim(cam, eye, (x + .15, y + .15 * cos(around), .86), focus=(x, y - .2, 1.1))
        garden.sway(t)
    return pose


def setup(name: str) -> Pose:
    """Create the street take and return a normalized-time pose function."""
    return {"abbbonly": arrival, "oel": soap, "abluxus": drive}[name]()
