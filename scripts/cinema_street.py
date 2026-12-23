"""The guesthouse arrival, the coast drive and the soap gag.

Scenes run along +Y in metres. Each builder returns pose(q); times inside are in seconds.
"""

from collections.abc import Callable, Sequence
from math import atan2, cos, exp, hypot, pi, radians, sin, tau
from typing import Any

import bpy
import cinema_look as look
import cinema_masonry as build
import cinema_people as people
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_cars import Car, convertible, saloon
from cinema_flora import Garden, fractal
from cinema_look import aim, camera, shake
from film_timing import duration
from mathutils import Matrix, Vector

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


def person(name: str, outfit: str | Sequence[str], hair: tuple[str, str], colours: dict[str, str] | None = None, *,
           shoes: tuple[str, str] = ("lace", "#4a2f1d"), cheap: bool = False, face: bool = False, brows: tuple[float, float, float] | None = None,
           **looks: Any) -> people.Person:
    """One of the cast, dressed, shod and with hair. cheap suits anyone under about 150 pixels tall; face keeps the skin
    and the expression of such a person.

    hair is the style and colour on the head, brows a linear colour where the person's own would not match it.
    """
    who = people.person(name, detail=1 if cheap else 2, far=cheap and not face, hair=brows, **looks)
    wardrobe.shoes(who, *shoes)
    wardrobe.dress(who, outfit, colours=dict(colours or {}), cheap=cheap)
    wardrobe.hair(who, *hair, cheap=cheap)
    return who


def local(at: Vector, heading: float) -> Callable[[float, float, float], Vector]:
    """Points relative to a person: own left, forward and up in metres from the ground point."""
    turn = Matrix.Rotation(heading, 3, "Z")
    return lambda left, ahead, up: at + turn @ Vector((left, -ahead, up))


def placed(obj: bpy.types.Object) -> Matrix:
    """World matrix from the parents' settings, which is quicker than evaluating the whole scene."""
    own = obj.matrix_parent_inverse @ obj.matrix_basis
    return placed(obj.parent) @ own if obj.parent else own


def ride(who: people.Person, car: Car, seat: str, t: float, heading: float) -> None:
    """Sit a person in a car. The caller adds arms and gaze, then calls update()."""
    who.reset()
    hip = placed(car.points[seat]).translation
    who.sit(hip, heading, floor=hip.z - .30, reach=.80, width=.22, recline=.16, slump=.10)
    who.breathe(t, depth=.6)


def steer(who: people.Person, car: Car) -> None:
    """Both hands on the wheel rim, elbows down."""
    for side, name, out in (("L", "wheel_l", .30), ("R", "wheel_r", -.30)):
        hold = placed(car.points[name])
        elbow = hold.translation + placed(car.root).to_3x3() @ Vector((-.25, out, -.40))
        who.grip(side, hold.translation, hold.col[1].to_3d(), .012, palm=hold.col[2].to_3d(), elbow=elbow)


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
    look.grade(.4)
    look.lens()
    seconds = duration("abbbonly")
    width, front, kerb = build.GUESTHOUSE[0], 6.4, .125
    host_at = Vector((front - .52, 22.65, kerb + .84))
    build.road(3.2, -24, 63, walk=3.2)
    build.patch((.5, 6.2), (1.7, 14.4), 3.2)
    build.patch((-2.6, 27.), (-1.2, 33.), 3.2)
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
    build.sign_board("B&B", (front, 21.68, 4.08))
    car = convertible((.60, .53, .40), (.10, .030, .022))
    host = person("bruno", ("shirt", "trousers"), ("side_part", "grey"), {"shirt": "#8ea6bb", "trousers": "#4d4a45"}, eyes="blue", brow="soft", brows=(.17, .155, .14))
    wardrobe.beard(host, "moustache", "grey")
    wardrobe.glasses(host, "round")
    walker = person("yuki", ("shirt", "trousers"), ("bob", "dark"), {"shirt": "#c98f7a", "trousers": "#3d4654"}, shoes=("flats", "#3a2418"), cheap=True)
    cam = camera(24, fstop=5.6)
    halt, facing = 18.0, people.facing(2.56 - host_at.x, 18.0 - host_at.y)
    near = local(host_at, facing)
    total = braked(9., 5.2, 4.5, 8.3)[0]

    def pose(q: float) -> None:
        t = q * seconds
        gone, speed = braked(t, 5.2, 4.5, 8.3)
        x, y = 1.65 + .55 * ease(t, 4.2, 7.9), halt + gone - total + .455
        slowing = sin(pi * min(1., max(0., (t - 4.5) / 3.8)))
        level = build.camber(x, 3.2) - .006
        car.root.location = (x, y, level)
        car.root.rotation_euler = (0, 0, pi / 2)
        car.drive(gone, steer=-.05 * sin(tau * ease(t, 4.2, 7.9)), pitch=.012 * slowing - .004 * sin(9 * max(0., t - 8.3)) * exp(-3 * max(0., t - 8.3)),
                  heave=.002 * sin(t * 7.3) * speed / 5.2)
        turn = ease(t, 7.0, 10.4)
        seat = Vector((x + .36, y - .455, 1.195 + level))
        eye = seat + shake(q, seconds, .25 + .75 * speed / 5.2)
        ahead, door = Vector((seat.x + .17, seat.y + 12, 1.62)), Vector((5.4, 22.0, 2.45))
        aim(cam, eye, ahead.lerp(door, turn), focus=ahead.lerp(host_at + Vector((0, 0, 1.4)), turn))

        walker.reset()
        walker.walk(1.25 * t, lambda d: (-4.6, 21.5 - d, kerb, people.facing(0, -1)))
        walker.breathe(t)
        walker.update()

        host.reset()
        idle = people.sway(t, seed=4)
        host.stand(host_at, facing, width=.22, shift=.35 * idle[0])
        raised, wave = ease(t, 9.5, 10.3), sin(tau * 1.35 * (t - 10.1)) * ease(t, 9.9, 10.5)
        host.arm("R", near(-.46 + .11 * wave, .20, 1.60), palm=near(0, 1, 0) - host_at, fingers=near(.22 * wave, .05, 1) - host_at,
                 elbow=near(-.55, .05, .9), blend=raised)
        host.hand("R", "open", raised, spread=.3)
        host.spine(side=-.03 * raised, twist=.03 * idle[1])
        host.look(eye, head=.7)
        host.face(smile=.35 + .45 * ease(t, 8.4, 9.6), brow_up=.25 * ease(t, 8.6, 9.3) * (1 - .6 * ease(t, 9.6, 10.6)), blink=people.blinks(t, seed=3))
        host.breathe(t)
        host.update()
        garden.sway(t)
    return pose


# oel -----------------------------------------------------------------------------------------------


def soap_case() -> bpy.types.Object:
    """A painted tin case with raised lettering. Its origin is the middle of the handle grip; X runs along it."""
    green = (.012, .098, .036)
    build.MAKERS["case"] = lambda: look.paint(green, rough=.24, coat=.45, chips=.40, dust=.55, under=(.30, .29, .27), name="Case enamel")
    build.MAKERS["case trim"] = lambda: look.paint((.030, .17, .062), rough=.30, coat=.3, chips=.62, dust=.5, under=(.32, .30, .28), name="Case trim")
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


def knock(t: float) -> float:
    """A load that keeps swinging for a second after a jolt at t = 0."""
    return exp(-2.6 * t) * sin(7.5 * t) if t > 0 else 0.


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


def footprints(rng: np.random.Generator) -> list[tuple[float, float, float]]:
    """Old steps in the sand beside the road: x, y and the way each one points. The last trail is the man's own."""
    trails = [((4.6, -6), (4.9, 22)), ((5.4, 22), (4.4, -6)), ((6.2, -6), (5.7, 22)), ((4.0, 1.5), (9.5, 21)), ((10.5, 3), (4.2, 13)), ((12, 14.6), (5.55, 8.35))]
    out = []
    for (x0, y0), (x1, y1) in trails:
        span, way = hypot(x1 - x0, y1 - y0), atan2(y1 - y0, x1 - x0)
        for i in range(int(span / .68) + 1):
            k, side = i * .68 / span, .10 if i % 2 else -.10
            drift = .22 * sin(k * 7 + x0) + rng.normal(0, .025)
            out.append((x0 + (x1 - x0) * k - (side + drift) * sin(way), y0 + (y1 - y0) * k + (side + drift) * cos(way), way + rng.normal(side, .12)))
    # His feet rest on the undisturbed height, so nothing is pressed in where he stands and sets off.
    return [(x, y, a) for x, y, a in out if x > 5.45 or abs(y - 8.15) > .42]


NEAR = (2.6, 11.6, -5., 21.)


def inside(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Metres in from the rim of the finely divided sand; negative outside it."""
    return np.minimum(np.minimum(x - NEAR[0], NEAR[1] - x), np.minimum(y - NEAR[2], NEAR[3] - y))


def trampled(prints: Sequence[tuple[float, float, float]]) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    """The verge with footprints. Dry sand slumps, so each is a shallow bowl with a low rim."""
    def height(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        x, y = np.asarray(x, float), np.asarray(y, float)
        press = np.zeros(x.shape)
        for px, py, way in prints:
            near = (np.abs(x - px) < .34) & (np.abs(y - py) < .34)
            dx, dy = x[near] - px, y[near] - py
            r = np.hypot((dx * cos(way) + dy * sin(way)) / .155, (dy * cos(way) - dx * sin(way)) / .070)
            press[near] += .008 * np.exp(-((r - 1.4) / .35)**2) - .026 * np.exp(-r**3)
        return verge(x, y) + np.clip(press, -.035, .012) - .08 * (1 - np.clip(inside(x, y) / .6, 0, 1))
    return height


def soap() -> Pose:
    from cinema_shore import TROPICAL, distant_sea

    look.sky("trade", azimuth=radians(238), low_haze=.8)
    look.grade(.15)
    look.lens()
    seconds = duration("oel")
    build.road(ROAD, -30, 210, walk=.2, kerb=-.25, marks="centre edges")
    garden = Garden(seed=23, wind=4.6, heading=.35)
    # Cells tighten toward the man. A finer patch with footprints covers the sand the camera comes close to.
    garden.ground((190, 500), lambda x, y: verge(x, y) - .06 * np.clip((inside(x, y) - .3) / .6, 0, 1), "sand", center=(0, 10), cells=520, focus=2.3)
    garden.ground((NEAR[1] - NEAR[0], NEAR[3] - NEAR[2]), trampled(footprints(np.random.default_rng(17))), "sand",
                  center=((NEAR[0] + NEAR[1]) / 2, (NEAR[2] + NEAR[3]) / 2), cells=420, focus=1.2)
    garden.ground_at = verge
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
    # Land lies to the left of each line: one ridge closes the end of the road, the other backs the palms.
    garden.jungle((-70, 246), (100, 205), depth=120, height=44, beach=0, seed=1)
    garden.jungle((74, 250), (92, -45), depth=120, height=46, beach=0)
    sea = distant_sea(wind=4.5, heading=.4, water=TROPICAL, depth=lambda x, y: np.clip(-1.0 - verge(x, y), 0, 30), level=-1.0)
    man = person("arlo", ("camp", "trousers"), ("side_part", "brown"), {"camp": "#a7b3ab", "trousers": "#b8a884"}, eyes="blue")
    case = soap_case()
    # Stopped down as in full sun, so his face holds behind the case in the close view.
    cam = camera(25, fstop=9)
    leave, arrive = 9.15, 14.75

    def path(d: float) -> tuple[float, float, float, float]:
        x = 5.05 - d
        y = 8.1 + .5 * sin(pi * d / 9.9)
        ground = max(float(verge(x, y)), build.camber(x, ROAD) if abs(x) < ROAD else -1.)
        return x, y, ground, people.facing(-1, .5 * pi / 9.9 * cos(pi * d / 9.9))

    start = people.stance(path(0.)[:3], path(0.)[3])
    plan = people.march(path, leave, 9.9, seconds=arrive - leave, first="R")

    def pose(q: float) -> None:
        t = q * seconds
        d = 9.9 * min(1., max(0., (t - leave) / (arrive - leave)))
        x, y = path(d)[:2]
        man.reset()
        man.steps(t, plan, start)
        # He hefts the case as the camera closes in, and it swings on when he stops. Both knock the latches.
        heft = ease(t, 3.55, 3.9) - ease(t, 3.9, 4.25)
        # The case is 21 cm deep, so he holds it well out and leans away from its weight.
        man.carry("L", radius=.0145, out=.33, bend=.06 + .30 * heft)
        man.spine(side=-.07)
        man.shrug(.35 * heft, "L")
        man.look(Vector((-20, 9, 1.4)).lerp(Vector((1.2, -9, 1.5)), ease(t, .8, 2.) - ease(t, 8.2, 9.2) + ease(t, 16.0, 17.0)), head=.6)
        man.face(smile=.35, blink=people.blinks(t, seed=6), squint=.2)
        man.breathe(t)
        man.update()
        hold = man.held("L", .0145)
        grip, along = hold.translation, hold.col[1]
        stride = .045 * sin(tau * t / .98) * (ease(t, leave, leave + .6) - ease(t, arrive - .5, arrive))
        case.location = grip
        # It hangs plumb from the fist and only turns with the handle.
        case.rotation_euler = (.02 * sin(t * 1.3), stride + .05 * knock(t - 3.9) + .09 * knock(t - arrive), atan2(-along.y, -along.x))
        near = ease(t, 1.3, 5.6) * (1 - ease(t, 7.9, 12.0))
        # The first view is mostly dark road; the lens closes as white sand fills the frame.
        look.grade(.25 - .10 * ease(t, 1.3, 5.6))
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
    look.grade(.25)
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
        if i % 2:  # Fewer on the sunny side, so the car runs through more light than shade.
            garden.palm((LANE + 1.2, y + 3.6 + rng.uniform(-.5, .5), kerb), rng.uniform(7.2, 9.6), detail="far")
        if near and i % 3 == 1:
            garden.tree((front - 9.5 + rng.uniform(-1, 1), y, 0), ("almond", "rosewood", "flametree")[i % 3], rng.uniform(9, 12), detail="far")
    garden.jungle((-95, -90), (-95, 300), depth=130, height=52, beach=0)
    car, escort = convertible((.29, .50, .52), (.76, .70, .57), (.27, .085, .030)), saloon()
    driver = person("dario", ("camp", "trousers"), ("side_part", "dark"), {"camp": "#e4ddca", "trousers": "#8d7a5a"}, cheap=True, face=True)
    strollers = [person("emeka", ("shirt", "trousers"), ("crew", "black"), {"shirt": "#a3afb8", "trousers": "#b9ad92"}, cheap=True), person("ines", ("shirt", "trousers"), ("bun", "brown"), {"shirt": "#e6ded0", "trousers": "#6f8093"}, shoes=("flats", "#7a5a3c"), cheap=True)]
    wardrobe.glasses(driver, "aviator")
    guest = person("sofia", ("shirt", "trousers"), ("tied", "dark"), {"shirt": "#ad4c39", "trousers": "#e3dac6"}, shoes=("flats", "#d8cbb0"), cheap=True, face=True, eyes="brown")
    wardrobe.glasses(guest, "sun")
    silk = wardrobe.scarf(guest, "#d9c48f", tail=.55)
    cam = camera(28, fstop=4)

    def pose(q: float) -> None:
        t = q * seconds
        y, x = -4 + 6.4 * t, -1.9
        level = build.camber(x, LANE) - .006
        behind = y - 9.6 - 1.2 * ease(q)
        for made, spot, seed in ((car, Vector((x, y, level)), 0.), (escort, Vector((x + .1, behind, level)), 5.)):
            made.root.location, made.root.rotation_euler = spot, (0, 0, pi / 2)
            made.drive(spot.y, pitch=.0025 * sin(t * 2.1 + seed), roll=.003 * sin(t * 1.4 + seed), heave=.003 * sin(t * 7.9 + seed))
        north, idle = people.facing(0, 1), people.sway(t, seed=2)
        ride(driver, car, "driver", t, north)
        steer(driver, car)
        driver.look((x + 1.5 * idle[0], y + 40, 1.3), head=.7)
        driver.face(smile=.30, blink=people.blinks(t, seed=1), squint=.25)
        driver.update()
        ride(guest, car, "passenger", t, north)
        chat = ease(t, 2.2, 3.4) - ease(t, 6.4, 7.4) + ease(t, 11.2, 12.2) - ease(t, 14.4, 15.4)
        guest.look(Vector((x + 14, y + 30, 1.6)).lerp(driver.point("head"), chat), head=.65)
        guest.face(smile=.45 + .3 * chat, blink=people.blinks(t, seed=8), squint=.2)
        greet = ease(t, 5.4, 6.2) - ease(t, 7.5, 8.4)
        hip = placed(car.points["passenger"]).translation
        beside = local(hip, north)
        guest.arm("R", beside(-.62 + .09 * sin(tau * 1.5 * t), .26, .84), palm=(1, .4, 0), fingers=(.15, .1, 1), elbow=beside(-.7, .1, .2), blend=greet)
        guest.hand("R", "open", greet, spread=.3)
        guest.update()
        silk.blow(t, .55, (0, -1, .12))
        for who, side, start, pace in zip(strollers, (0., .75), (72.0, 71.6), (1.28, 1.28), strict=True):
            who.reset()
            who.walk(pace * t, lambda d, side=side, start=start: (-6.1 - side, start + d, kerb, north), start=side)
            who.update()
        around = radians(33 + 104 * (.6 * ease(q) + .4 * q))
        reach = 8.3 - 1.8 * sin(pi * q)
        eye = Vector((x + reach * sin(around), y + reach * cos(around), 1.18 + .62 * ease(q))) + shake(q, seconds, .6)
        aim(cam, eye, (x + .15, y + .15 * cos(around), .86), focus=(x, y - .2, 1.1))
        garden.sway(t)
    return pose


def setup(name: str) -> Pose:
    """Create the street take and return a normalized-time pose function."""
    return {"abbbonly": arrival, "oel": soap, "abluxus": drive}[name]()
