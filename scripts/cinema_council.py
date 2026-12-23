"""The island council under the palms, where the last flag settles the challenge."""

from math import cos, exp, pi, radians, sin, tau
from typing import Any

import bpy
import cinema_interiors as kit
import cinema_people as people
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_buildings import bungalow, hotel
from cinema_distance import AIR, VEIL, far_island
from cinema_flora import Garden, fractal
from cinema_look import aim, camera, grade, lens, sky
from cinema_shapes import place
from cinema_shore import distant_sea
from cinema_staging import (
    Mark,
    Steps,
    bounce,
    bump,
    clap,
    drift,
    ease,
    fit_hands,
    idle,
    lighten,
    pulse,
    rest_hand,
)
from film_timing import duration, frame_rate
from mathutils import Matrix, Vector

SECONDS = duration("abchalle") - 1 / frame_rate("abchalle", "FILMHI")
Field = np.ndarray
TOP, TABLE, SEAT = .75, 1.15, 1.50
SEA = -1.15
RELIEF = Vector((-.40, -.08, TOP + .001))
# Where the winning flag lands on the relief, and the four places his rivals had claimed.
CLAIM = (-.145, -.075)
RIVALS = ((-.02, .06, (.030, .115, .060)), (.125, -.02, (.045, .17, .36)), (.215, .085, (.27, .020, .035)), (-.03, -.15, (.13, .045, .24)))
# Angle of each chair round the table, then who sits there.
PLACES = ((188, "pilot"), (141, "olga"), (105, "emeka"), (67, "felix"), (23, "ines"))


# Set ----------------------------------------------------------------------------------------------------------


def land(x: Field, y: Field) -> Field:
    """A level terrace of sand behind the beach, falling to the water 15 m behind the table."""
    away = np.hypot(x, y * 1.1)
    # The shore bends away on the right, where the hotel stands.
    shore = 9.5 + 34. * np.clip((x - 7.) / 11., 0, 1) ** 1.6
    fall = np.clip((y - shore + .8 * np.sin(x * .13)) / 13., 0, 1.6)
    dune = .34 * np.exp(-((y - 8.2 - .6 * np.sin(x * .21)) / 1.9) ** 2)
    rough = .10 * fractal(x * .23, y * .23, 4, 3) + .020 * fractal(x * 1.3, y * 1.3, 4, 8)
    return -3.1 * fall ** 1.25 + dune + rough * np.clip((away - 2.1) / 3., .10, 1.) + .004 * fractal(x * 5., y * 5., 3, 4)


def relief_height(x: Any, y: Any) -> Any:
    """Height of the model island above the bottom of its tray, in metres."""
    a, r = np.arctan2(y, x), np.hypot(x, y)
    shore = .315 * (1 + .10 * np.sin(3 * a + .4) + .07 * np.cos(5 * a) + .05 * fractal(x * 11., y * 11., 3, 2))
    rise = np.clip(1 - r / shore, 0, 1)
    peaks = (.105 * np.exp(-((x - .05) ** 2 + (y - .12) ** 2) / .0068) + .070 * np.exp(-((x - .16) ** 2 + (y + .02) ** 2) / .0052)
             + .046 * np.exp(-((x + .11) ** 2 + (y - .14) ** 2) / .0050))
    ridge = 1 + .34 * fractal(x * 17., y * 17., 5, 5, ridged=True)
    slope = np.clip((shore - r) / .03, -1.2, 1)
    return .012 + .007 * slope + .034 * rise ** .7 + peaks * ridge * np.clip(rise * 3, 0, 1) + .0022 * fractal(x * 60., y * 60., 4, 7) * np.clip(slope, 0, 1)


def _model_paint() -> Any:
    """Hobby scenery: painted plaster with flock on the slopes, sand at the edge and bare stone on the peaks."""
    s = kit.Shader("Relief scenery")
    place = s.add("TexCoord", out="Object")
    z = s.add("SeparateXYZ", out="Z", Vector=place)
    steep = s.add("SeparateXYZ", out="Z", Vector=s.add("NewGeometry", out="Normal"))
    flock = s.noise(420., 3., place, .7)
    green = s.mix(s.noise(16., 5., place), (.075, .150, .036), (.185, .260, .065))
    green = s.mix(s.span(flock, .42, .62), green, s.mix(1., green, (.55, .60, .50), "MULTIPLY"))
    sand = s.mix(s.noise(150., 3., place), (.50, .39, .22), (.62, .50, .31))
    stone = s.mix(s.noise(60., 6., place), (.22, .20, .175), (.42, .38, .33))
    ragged = s.math("ADD", z, s.math("MULTIPLY", s.math("SUBTRACT", s.noise(34., 4., place), .5), .016))
    color = s.mix(s.span(ragged, .024, .028), sand, green)
    color = s.mix(s.math("MULTIPLY", s.span(ragged, .072, .096), s.span(steep, .80, .58)), color, stone)
    return s.shade(Base_Color=color, Roughness=.92, Specular_IOR_Level=.25, Normal=s.add("Bump", Strength=.7, Distance=.0014, Height=flock))


def relief() -> Any:
    """The tabletop model: a turned walnut tray, cast resin sea and a sculpted island with card hotels."""
    tray = kit.empty("Island relief", RELIEF)
    build = kit.Build()
    build.lathe((0, 0, 0), [(.405, 0), (.420, .002), (.424, .010), (.421, .024), (.413, .030), (.402, .028), (.398, .018), (.398, .004), (0, .004)],
                kit.veneer("walnut", gloss=.6, dust=.2), segments=128)
    build.done("Relief tray", tray)
    resin = kit.Shader("Model sea")
    place = resin.add("TexCoord", out="Object")
    far = resin.add("VectorMath", out="Value", use={"operation": "LENGTH"}, i0=place)
    deep = resin.mix(resin.span(far, .27, .385), (.060, .40, .42), (.012, .12, .22))
    ripple = resin.math("ADD", resin.noise(26., 3., place), resin.math("MULTIPLY", resin.noise(75., 2., place), .4))
    sea = resin.shade(Base_Color=deep, Roughness=.09, Coat_Weight=.6, Coat_Roughness=.03, Normal=resin.add("Bump", Strength=.35, Distance=.0012, Height=ripple))
    water = kit.Build()
    water.lathe((0, 0, 0), [(.398, .0150), (0, .0150)], sea, segments=128)
    water.done("Model sea", tray)
    n = 241
    x, y = np.meshgrid(np.linspace(-.38, .38, n), np.linspace(-.38, .38, n))
    z = relief_height(x, y)
    ground = kit.Build()
    ground.grid(list(zip(x.ravel().tolist(), y.ravel().tolist(), z.ravel().tolist(), strict=True)), n, _model_paint(),
                list(zip(x.ravel().tolist(), y.ravel().tolist(), strict=True)))
    ground.done("Model island", tray)
    town = kit.Build()
    white, clay = kit.lacquer((.66, .61, .52), rough=.5), kit.lacquer((.36, .085, .035), rough=.6)
    for hx, hy, wide, tall, turn in ((-.05, -.185, .044, .052, .1), (.035, -.200, .032, .030, -.2), (.215, -.115, .030, .038, .5), (-.215, .040, .034, .026, 1.2),
                                     (.115, -.150, .026, .024, .3), (-.105, -.135, .020, .016, .8), (.175, -.160, .018, .014, 0.)):
        base = float(relief_height(np.array(hx), np.array(hy))) - .003
        spin = Matrix.Rotation(turn, 3, "Z")
        town.box((hx, hy, base + tall / 2), (wide, wide * .62, tall), white, bevel=.0008, turn=spin)
        town.box((hx, hy, base + tall + .0022), (wide + .005, wide * .62 + .005, .0045), clay, bevel=.0012, turn=spin)
    town.done("Model town", tray)
    return tray


class Pin:
    """A desk flag: a brass pin on a weighted foot with a small cloth that `wave` moves."""

    def __init__(self, name: str, color: kit.RGB, size: float, *, pennant: bool = False) -> None:
        self.root, self.size = kit.empty(name), size
        self.root.rotation_mode = "QUATERNION"
        build = kit.Build()
        build.lathe((0, 0, 0), [(0, -.004), (.0011 * size, .0), (.0030 * size, .012), (.0030 * size, .285 * size), (.0055 * size, .287 * size), (.0062 * size, .294 * size),
                                (.0040 * size, .301 * size), (0, .303 * size)], kit.brass(age=.2), segments=20)
        build.done(f"{name} pin", self.root)
        self.cloth = kit.Flag(.185 * size, .118 * size, kit.cloth("linen", color, sheen=.1), at=(.0028 * size, 0, .163 * size), parent=self.root, pennant=pennant,
                              wind=.75, phase=3 * size)

    def pose(self, at: Vector, turn: Matrix, t: float) -> None:
        self.root.location, self.root.rotation_quaternion = at, turn.to_quaternion()
        self.cloth.wave(t)


def captains_cap() -> Any:
    """White cotton top over a navy band, gold cord and a lacquered peak. The origin is the middle of the band, the peak points to -Y."""
    root = kit.empty("Captain's cap")
    root.rotation_mode = "QUATERNION"
    cotton, navy = kit.cloth("linen", (.72, .70, .64), sheen=.05), kit.cloth("velvet", (.012, .018, .045), sheen=.2)
    rows, columns = 30, 96
    # Section of the top from the band outward, over the wire rim and in to the middle.
    section = [(.0985, .020), (.1000, .034), (.1040, .044), (.1130, .058), (.1240, .069), (.1300, .0745), (.1322, .0785), (.1312, .0825), (.1270, .0850)]
    section += [(.1270 * (1 - i / 21) + .0004, .0850 + .0045 * sin(pi * min(1., i / 21 * 1.3)) - .004 * (i / 21) ** 2) for i in range(1, 22)]
    points, uvs = [], []
    for j, (r, z) in enumerate(section):
        for i in range(columns + 1):
            a = tau * i / columns
            slack = .0022 * sin(7 * a + 1.3) * sin(pi * min(1., j / 5)) * (j < 6) + .0016 * sin(3 * a + j * .4) * (j > 8)
            front = .010 * max(0., -sin(a)) * min(1., j / 6)
            points.append((r * cos(a) * .93, r * sin(a) * 1.10, z + slack + front * (1 if j < 9 else r / .127)))
            uvs.append((a * r, j * .012))
    build = kit.Build()
    build.grid(points, columns + 1, cotton, uvs)
    assert len(section) == rows
    build.done("Cap top", root)
    band = kit.Build()

    def ring(profile: list[tuple[float, float]], mat: Any, a0: float = 0., a1: float = tau) -> None:
        cells = [(r * cos(a) * .93, r * sin(a) * 1.10, z) for r, z in profile for a in (a0 + (a1 - a0) * i / 96 for i in range(97))]
        band.grid(cells, 97, mat, [(p[0] + p[1], p[2]) for p in cells])

    ring([(.0965, -.016), (.0990, -.0165), (.1002, -.014), (.1004, .018), (.0992, .0215), (.0975, .022)], navy)
    ring([(.0965, -.016), (.0958, .0), (.0955, .020)], kit.leather((.10, .045, .02)))
    patent = kit.lacquer((.008, .008, .010), rough=.10, name="Patent peak")
    peak = [((.0995 + .056 * u * max(0., cos((a + pi / 2) * 1.32)) ** .8) * cos(a) * .93, (.0995 + .056 * u * max(0., cos((a + pi / 2) * 1.32)) ** .8) * sin(a) * 1.10,
             -.013 - .030 * u * max(0., cos((a + pi / 2) * 1.32)) ** .8 + .004 * sin(pi * u) - drop) for drop in (0., .0022)
            for u in (i / 10 for i in range(11)) for a in (-pi / 2 + 1.18 * (k / 24 - 1) for k in range(49))]
    for k, flip in ((0, False), (1, True)):
        sheet = peak[k * 11 * 49:(k + 1) * 11 * 49]
        if flip:
            sheet = [p for r in range(11) for p in reversed(sheet[r * 49:(r + 1) * 49])]
        band.grid(sheet, 49, patent, [(p[0], p[1]) for p in sheet])
    gilt = kit.gold()
    cord = [(.1018 * cos(a) * .93, .1018 * sin(a) * 1.10, -.0085 + .0018 * sin(a * 30)) for a in (-pi / 2 + 1.22 * (k / 40 - 1) for k in range(81))]
    band.tube(cord, .0024, gilt, sides=10)
    for a in (-pi / 2 - 1.24, -pi / 2 + 1.24):
        turn = Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation(pi / 2, 3, "Y")
        band.lathe((.1008 * cos(a) * .93, .1008 * sin(a) * 1.10, -.008), [(0, .0045), (.004, .0038), (.0058, .001), (.0058, 0)][::-1], gilt, segments=24, turn=turn)
    # Badge: an anchor on a wreathed oval.
    face = Matrix.Rotation(pi / 2, 3, "X")
    band.lathe((0, -.1102, .009), [(.0135, 0), (.0140, .0012), (.0125, .0022), (.0115, .0014), (0, .0014)], gilt, segments=40, turn=face)
    for size, z in ((.0010, 0.),):
        band.box((0, -.1128, .009 + z), (.0020, .0014, .0165), gilt, bevel=.0003)
        band.box((0, -.1128, .0145), (.0085, .0014, .0018), gilt, bevel=.0003)
        band.tube([(.0068 * cos(a), -.1128, .0075 + .0068 * sin(a)) for a in (pi + pi * i / 14 for i in range(15))], size, gilt, sides=8)
    band.done("Cap band", root)
    return root


def _papers() -> None:
    """Agenda sheets, pens, tumblers and a carafe, one place for each rival."""
    for k, (angle, _) in enumerate(PLACES[1:]):
        a = radians(angle)
        out, across = Vector((cos(a), sin(a), 0)), Vector((-sin(a), cos(a), 0))
        spot = out * .84 + across * .02
        kit.sheet(at=(spot + Vector((0, 0, TOP)))[:], turn=a - pi / 2 + (-.10, .16, -.05, .12)[k], seed=k)
        if k < 3:
            glass = out * .72 + across * -.24
            kit.tumbler((.45, .7, .3)[k], "water", ice=2, at=(glass.x, glass.y, TOP))
        pen = out * .84 + across * .16
        kit.prop("stationery_supplies", ("pen_blue", "pen_fancy", "pen_blue", "pen_fancy")[k], at=(pen.x, pen.y, TOP + .004), turn=a + .4 * k)
    kit.carafe(.6, "water", at=(.30, .46, TOP))
    kit.folder((.16, .10, .055), at=(-.62, -.66, TOP), turn=-.5)


# Acting -------------------------------------------------------------------------------------------------------


def _fingertips(who: Any, side: str) -> Vector:
    """The point where thumb and forefinger meet."""
    thumb, first = f"finger1-3.{side}", f"finger2-3.{side}"
    return (who.matrix(thumb) @ who.tail[thumb] + who.matrix(first) @ who.tail[first]) / 2


def _cap_seat(who: Any) -> Matrix:
    """Rest-pose transform that sets the cap on a head, a finger above the brows and tipped back a little."""
    brow = (who.head["eye.L"] + who.head["eye.R"]) / 2
    skull = who.base[:people.BODY]
    level = skull[np.abs(skull[:, 2] - (brow.z + .062)) < .008]
    level = level[np.abs(level[:, 0]) < .12]
    middle = (level[:, 1].min() + level[:, 1].max()) / 2
    return Matrix.Translation((0, float(middle) - .002, brow.z + .070)) @ Matrix.Rotation(-.11, 4, "X")


def councillors() -> Any:
    """Cloth 2.0 s, flag planted 4.9 s, rivals topple 6.0 to 7.0 s, applause 6.7 to 12.4 s, cap thrown 10.3 s and caught 10.9 s."""
    seats = []
    for angle, _ in PLACES:
        a = radians(angle)
        seats.append(Mark(SEAT * cos(a), SEAT * sin(a), 0, people.facing(-cos(a), -sin(a))))
    chairs = [kit.teak_armchair(at=seat(0, .07, 0)[:], turn=seat.heading) for seat in seats]
    cast = [people.person(name, detail=1, eyes=("blue", "green", "brown", "grey", "brown")[k] if k != 3 else "blue") for k, (_, name) in enumerate(PLACES)]
    # Washed cotton, not paper white: anything paler loses its folds in this sun.
    lighten(wardrobe.dress(cast[0], "captain", {"tunic": "#cbc8bd", "trousers": "#c6c3b7"}))
    wardrobe.shoes(cast[0], "lace", "#15120f")
    # Jacket, trousers, tie and shoes of the others in seating order.
    clothes = (("#6d8068", "#b9ab8b", "#d8cfba", "#5a3a22"), ("#8db3a8", "#b8a884", "#24475a", "#4a2c1a"),
               ("#4c6d8f", "#a99c83", "#6b1f22", "#3a2114"), ("#7c2f3c", "#33384a", "#c9b27a", "#2a1a12"))
    for who, (jacket, slacks, tie, leather) in zip(cast[1:], clothes, strict=True):
        suit = wardrobe.dress(who, "suit", {"jacket": jacket, "trousers": slacks, "shirtfront_tie": {"main": "#ece9df", "second": tie}},
                       fabrics={"jacket": "linen", "trousers": "linen"})
        lighten(suit)
        wardrobe.shoes(who, "lace", leather)
    for who, style, colour in zip(cast, ("crew", "bob", "crew", "fringe", "tied"), ("dark", "auburn", "black", "grey", "dark"), strict=True):
        wardrobe.hair(who, style, colour, strands=.5 if who is cast[0] else .3)
    # Single hairs are far below a pixel here and would thin to stubble, so each one stands for a few.
    beard = wardrobe.beard(cast[0], "beard", "dark", length=.015)
    thick = np.empty(len(beard.data.points), np.float32)
    beard.data.attributes["radius"].data.foreach_get("value", thick)
    beard.data.attributes["radius"].data.foreach_set("value", thick * 2.6)
    wardrobe.beard(cast[3], "moustache", "grey")
    for who in cast:
        fit_hands(who)
    captain, olga, emeka, felix, ines = cast
    home = seats[0]
    stand = Mark(*home(0, .17, 0).xy, 0, home.heading)
    front = Mark(-1.28, -1.02, 0, people.facing(.42, -1))
    bounce(captain, front(0, 1.55, .30), front(0, 0, 1.62), 16.)
    turn_out = Steps(captain, stand, front, begin=6.05, count=4, pace=.40, first="R", ground=lambda x, y: 0.)

    gold = Pin("Winning flag", (.90, .50, .022), 1.55, pennant=True)
    rivals = [Pin("Rival flag", color, .66) for _, _, color in RIVALS]
    planted = RELIEF + Vector((*CLAIM, float(relief_height(np.array(CLAIM[0]), np.array(CLAIM[1]))) - .003))
    feet = [RELIEF + Vector((x, y, float(relief_height(np.array(x), np.array(y))) - .002)) for x, y, _ in RIVALS]
    cap, seat_cap = captains_cap(), _cap_seat(captain)
    glass = kit.tumbler(.55, "tea", ice=3)
    glass.rotation_mode = "QUATERNION"
    throw, catch = .735 * 14, .781 * 14
    upright = Matrix()

    def lead(t: float) -> None:
        """The captain rises, plants the flag, turns to the camera and throws his cap."""
        captain.reset()
        rise, press = ease(1.95, 3.3, t), pulse(1.6, 2.2, 2.7, 3.3, t)
        reach = pulse(3.75, 4.75, 5.2, 5.85, t)
        if t < 5.85:
            now = stand
            hip = home(0, 0, .535).lerp(stand(0, 0, captain.stature - .012 + captain.sole), rise)
            hip += home.way(0, .07 * sin(pi * rise), 0) - home.way(0, .13 * reach, .035 * reach)
            captain.place(hip, home.heading, lean=(-.10 + .10 * rise + .55 * press + .34 * reach))
            for side, sign in (("L", 1), ("R", -1)):
                captain.foot(side, stand(sign * (.105 - .02 * rise), 0, 0), home.heading + sign * .13, pitch=.16 * press * (1 - rise))
            captain.spine(bend=.13 * (1 - rise) + .20 * press + .30 * reach)
            for side in "LR":
                captain.hang(side, swing=.03, out=.09, bend=.24)
        else:
            now = turn_out.pose(t, shift=.6 * drift(t, 1.) * ease(6.2, 7.6, t))
        spring = pulse(7.4, 7.8, 13.2, 14.6, t)
        idle(captain, t, 1., people.blinks)
        victory = pulse(6.95, 7.95, 15., 16., t)
        beat = sin(t * 8.8)
        captain.spine(bend=-.10 * victory + .02 * beat * spring, side=.03 * sin(t * 4.4) * spring)
        captain.shrug(.45 * victory)
        # The arms rise in a wide arc, clear of the shoulders.
        wide = 4 * (1 - victory)

        # The flag stays in his right hand until it stands on the relief.
        rest, high = home(-.27, .47, TOP + .002), home(-.20, .60, TOP + .42)
        foot = rest.lerp(high, ease(2.4, 3.7, t)).lerp(planted, ease(4.06, 4.90, t) ** 1.15)
        foot += Vector((0, 0, .012 * abs(sin(t * 3.2)) * pulse(.0, .3, 1.2, 1.7, t)))
        ring = .16 * exp(-max(0., t - 4.92) * 2.4) * sin((t - 4.92) * 17) * (t > 4.92)
        tilt = Matrix.Rotation(home.heading + pi / 2 + .35, 3, "Z") @ Matrix.Rotation(.10 * sin(t * 2.) * pulse(-1, 0, 3.4, 4.0, t) + ring * .5, 3, "X")
        tilt = tilt @ Matrix.Rotation(-.14 * pulse(2.4, 3., 4.1, 4.8, t), 3, "Y")
        gold.pose(foot, tilt, t)
        held = 1 - ease(5.32, 6.1, t)
        pole = tilt @ Vector((0, 0, 1))
        captain.grip("R", foot + pole * .105, axis=pole, radius=.006, palm=home.way(.95, .25, 0), elbow=home(-.6, .05, .85), blend=1.)
        captain.hand("R", "pinch", .55)
        captain.arm("R", now(-.24, .10, .93), palm=now.way(1, 0, 0), fingers=now.way(0, .15, -1), blend=1 - held)
        captain.hand("R", "relaxed", 1 - held)
        captain.arm("R", now(-.40, .02 + .03 * beat, 2.02 + .035 * beat) + now.way(-.18, .16, 0) * wide, palm=now.way(.5, 1, 0), fingers=now.way(.10, .10, 1), elbow=now(-.75, 0, 1.5), blend=victory)
        captain.hand("R", "open", victory, spread=.3)

        # The left hand steadies him on the table edge.
        support = pulse(1.75, 2.15, 5.2, 5.75, t)
        # On its way off the table the hand clears the edge first.
        rest_hand(captain, "L", home(.25, .43 - .10 * ease(5.1, 5.6, t), 0), TOP + .20 * ease(4.95, 5.35, t), home.way(-.1, 0, -1), home.way(-.6, 1, 0),
                  elbow=home(.6, -.1, 1.1), blend=max(support, 1 - rise))
        captain.arm("L", now(.40, .02 - .03 * beat, 2.02 - .035 * beat) + now.way(.18, .16, 0) * wide, palm=now.way(-.5, 1, 0), fingers=now.way(-.10, .10, 1), elbow=now(.75, 0, 1.5), blend=victory)
        captain.hand("L", "open", victory, spread=.3)
        down = pulse(1.6, 2.3, 5.6, 6.3, t)
        lens_at = bpy.context.scene.camera.location if bpy.context.scene.camera else Vector((-.3, -4.4, 1.6))
        gaze = home(0, 2.6, 1.15).lerp(planted + Vector((0, 0, .05)), down).lerp(lens_at, ease(6.3, 7.1, t))
        captain.face(smile=.30 + .25 * victory, grin=.75 * victory, jaw=.22 * pulse(7.2, 7.7, 9.0, 9.6, t) + .15 * pulse(11.1, 11.3, 12.2, 13., t), brow_up=.4 * victory,
                     press=.5 * reach * (1 - victory))

        # Cap: lifted by the brim, thrown, caught, then waved.
        captain.update()
        worn = captain.matrix("head") @ seat_cap
        brim = worn @ Vector((-.100, -.035, -.012))
        lift = pulse(8.95, 9.55, 9.72, 10.15, t)
        cap_eye = pulse(9.95, 10.42, 10.95, 11.6, t)
        captain.arm("R", brim + now.way(-.075, -.035, -.045), palm=now.way(.55, .2, -.55), fingers=now.way(.75, .35, .55), elbow=now(-.72, .12, 1.45), blend=lift)
        dip = -.18 * pulse(9.90, 10.16, 10.18, 10.33, t) + .10 * bump(10.37, .11, t) - .09 * bump(11.02, .10, t)
        wag = .10 * sin((t - 11.3) * 5.6) * ease(11.3, 11.7, t)
        carry = ease(9.62, 10.12, t)
        captain.arm("R", now(-.37 + wag, .10, 2.00 + dip + .02 * beat * (t > 11.4)), palm=now.way(.5, .5, .6), fingers=now.way(.18 + wag, .30, 1), elbow=now(-.75, 0, 1.5), blend=carry)
        captain.hand("R", "pinch", max(lift, carry * (1 - .8 * pulse(10.27, 10.33, 10.82, 10.93, t))))
        flying = 0. if t < throw else min(1., (t - throw) / (catch - throw))
        arc = now(-.22, .16, 2.24 + dip * (not 0 < flying < 1)) + Vector((0, 0, 9.81 / 2 * (catch - throw) ** 2 * flying * (1 - flying)))
        captain.look(gaze.lerp(arc, cap_eye), head=.75)
        captain.update()
        if t < 9.60:
            cap.location, cap.rotation_quaternion = (captain.matrix("head") @ seat_cap).decompose()[:2]
            return
        tips = _fingertips(captain, "R")
        level = (Matrix.Rotation(now.heading + .3, 4, "Z") @ Matrix.Rotation(.16 + 2.2 * wag, 4, "Y") @ Matrix.Rotation(-.28, 4, "X"))
        carried = Matrix.Translation(tips) @ level @ Matrix.Translation((.098, .030, .008))
        spot, spin = carried.decompose()[:2]
        if 0 < flying < 1:
            # Free fall between the two hand positions, one turn over the peak on the way.
            spot += Vector((0, 0, 9.81 / 2 * (catch - throw) ** 2 * flying * (1 - flying)))
            spin = spin @ Matrix.Rotation(-tau * flying, 4, "X").to_quaternion()
        blend = ease(9.60, 9.86, t)
        off, base = worn.decompose()[:2]
        cap.location = off.lerp(spot, blend) + Vector((0, 0, .05 * sin(pi * blend)))
        cap.rotation_quaternion = base.slerp(spin, blend)

    def pose(q: float) -> None:
        t = q * SECONDS
        lead(t)
        pushed = ease(2.0, 3.0, t)
        chairs[0].location = home(-.03 * pushed, .07 - .36 * pushed, 0)
        chairs[0].rotation_euler.z = home.heading + .16 * pushed
        for k, (pin, foot) in enumerate(zip(rivals, feet, strict=True)):
            fall = 6.05 + .31 * k
            s = min(1., max(0., t - fall) / .34) ** 2
            after = max(0., t - fall - .34)
            angle = 1.40 * s - .16 * abs(sin(after * 13)) * exp(-after * 6.5)
            way = (.9, 2.3, -.6, 3.7)[k]
            pin.pose(foot, Matrix.Rotation(way, 3, "Z") @ Matrix.Rotation(angle, 3, "Y") @ upright.to_3x3(), t * (1 - .9 * s) + k)

        head = captain.point("head", (0, -.05, .08))
        for k, who in enumerate((olga, emeka, felix, ines), 1):
            seat = seats[k]
            who.reset()
            forward = .10 * pulse(3.6, 4.6, 5.6, 6.6, t)
            who.sit(seat(0, 0, .535), seat.heading, reach=.38, slump=.10 + forward)
            idle(who, t, k + 1.3, people.blinks)
            who.spine(side=.03 * drift(t, k), twist=.05 * drift(t * .8, k + 2))
            for side, sign in (("L", 1), ("R", -1)):
                rest_hand(who, side, seat(sign * (.17 + .02 * k), (.435, .48, .47, .43)[k - 1], 0), TOP, seat.way(-sign * .12, .05, -1), seat.way(-sign * .75, 1, 0),
                          elbow=seat(sign * .55, .05, .60))
            watch = planted + Vector((0, 0, .12))
            gaze = head.lerp(watch, pulse(3.6, 4.4, 6.6, 7.1, t))
            joy = ease(6.7, 7.4, t)
            if who is olga:
                # Before the vote she murmurs something to her neighbour.
                aside = pulse(-1., -.2, 1.3, 1.9, t)
                gaze = gaze.lerp(seats[2](0, .10, 1.24), aside)
                who.say("he has no chance at all", t, start=.25, pace=17.)
                who.spine(side=-.16 * aside)
                clap(who, seat, t, ease(6.45, 7.0, t), rate=3.6, phase=.3, tall=1.10, ahead=.30)
                who.face(smile=.25 * aside + .8 * joy, jaw=.12 * joy, wide=.4 * pulse(4.9, 5.1, 6.0, 6.6, t))
            elif who is emeka:
                gaze = gaze.lerp(olga.point("head", (0, -.05, .05)), pulse(-1., -.1, 1.2, 1.8, t))
                clap(who, seat, t, ease(6.8, 7.4, t), rate=3.1, phase=.7, tall=1.15, ahead=.32)
                who.face(smile=.35 + .4 * joy, brow_up=.7 * pulse(4.9, 5.2, 6.2, 6.9, t))
            elif who is felix:
                # A bad loser hides his face before he joins in.
                sorrow, join = pulse(6.6, 7.3, 10.0, 10.9, t), ease(10.6, 11.4, t)
                who.spine(bend=.26 * sorrow)
                who.neck(bend=.34 * sorrow, twist=.05 * sin(t * 4.6) * sorrow)
                gaze = gaze.lerp(seat(0, .7, .75), sorrow)
                who.face(worry=.8 * sorrow, frown=.7 * sorrow, smile=.35 * join, brow_down=.35 * pulse(4.9, 5.3, 6.4, 7., t))
                who.look(gaze, head=.7 * (1 - .8 * sorrow))
                who.update()
                brow = who.matrix("head") @ ((who.head["eye.L"] + who.head["eye.R"]) / 2 + Vector((0, -.046, .030)))
                turn = who.matrix("head").to_3x3()
                who.arm("R", brow + turn @ Vector((-.092, -.012, -.050)), palm=turn @ Vector((.12, 1, .10)), fingers=turn @ Vector((.85, -.05, .50)), elbow=seat(-.30, .42, .80),
                        blend=sorrow)
                who.hand("R", "relaxed", .6 * sorrow)
                clap(who, seat, t, join * .95, rate=2.3, phase=.1, tall=1.06, ahead=.30, wide=.10)
            else:
                # The last one lifts her glass to him.
                toast = pulse(6.9, 7.9, 15., 16., t)
                sip = .03 * sin(t * 3.4) * toast
                low, up = seat(-.22, .50, TOP), seat(-.20, .42, 1.30 + sip)
                cup = low.lerp(up, toast)
                lean = Matrix.Rotation(seat.heading, 3, "Z") @ Matrix.Rotation(-.12 * toast + .05 * sin(t * 3.4) * toast, 3, "X")
                glass.location, glass.rotation_quaternion = cup, lean.to_quaternion()
                who.grip("R", cup + lean @ Vector((0, 0, .058)), axis=lean @ Vector((0, 0, 1)), radius=.032, palm=seat.way(.9, .5, 0), elbow=seat(-.55, .05, .75))
                who.face(smile=.3 + .5 * joy, brow_up=.5 * pulse(4.9, 5.2, 6.4, 7., t))
                who.spine(twist=.10 * toast)
            who.look(gaze, head=.7 if who is not felix else .7 * (1 - .8 * pulse(6.6, 7.3, 10.0, 10.9, t)))
            who.update()

    return pose


# Take ---------------------------------------------------------------------------------------------------------


def council() -> Any:
    day = sky("trade", azimuth=radians(-158))
    lens()
    garden = Garden(seed=41, wind=3.6, heading=.6)
    garden.ground((36, 30), height=land, surface="sand", center=(0, 6), cells=360)
    garden.ground((120, 90), height=lambda x, y: land(x, y) - .05, surface="sand", center=(14, 30), cells=260)

    def z(x: float, y: float) -> float:
        return float(land(np.array(x), np.array(y)))

    kit.table_top(TABLE, TOP, boards=15)
    relief()
    _papers()
    for x, y, h, lean, toward, near in ((-2.6, 8.6, 5.2, 1.0, 2.6, True), (2.6, 7.8, 4.7, .8, .4, True), (5.4, 5.6, 5.6, 1.1, 1.0, True), (-3.4, 4.7, 8.2, 1.5, 2.0, True), (-1.3, 6.4, 9.4, 1.1, 1.9, True), (1.1, 5.4, 8.6, 1.3, .9, True), (3.6, 4.9, 9.1, 1.6, .6, True),
                                        (-6.4, 3.4, 9.8, 1.8, 2.7, True), (6.4, 6.9, 10.2, 1.4, .3, False), (-8.6, 8.4, 10.4, 1.6, 2.4, False), (9.7, 4.2, 9.2, 2.0, .2, False),
                                        (-4.9, -2.6, 9.6, 1.2, .5, True), (-11.8, 5.2, 9.2, 1.9, 2.8, False)):
        garden.palm((x, y, z(x, y)), height=h, lean=lean, turn=toward, detail="near" if near else "far")
    for x, y, r, flower in ((-5.2, 5.6, .75, "hibiscus"), (-7.6, 5.2, .95, "plumeria"), (5.2, 6.4, .8, "hibiscus"), (8.1, 6.2, 1.0, "bougainvillea")):
        garden.bush((x, y, z(x, y)), r, flower=flower)
    clear = [(0, 0, 2.8), (-1.3, -1., 1.6), (0, -4.6, 1.8)]
    tufts = garden.spread((0, 7.2), (24, 5.5), 420, patchy=.7, clear=clear)
    garden.scatter("dune", tufts, size=(.45, .95))
    garden.scatter("seagrape", garden.spread((-9, 7.5), (9, 4), 26, clear=clear), size=(.7, 1.3))
    garden.litter((0, 1.), (15, 9))
    garden.driftwood((-4.6, 7.9, z(-4.6, 7.9)), length=2.4, turn=.5)
    for x, y, size in ((-6.9, 7.0, .9), (-6.1, 7.5, .5), (7.4, 8.4, .8)):
        garden.rock("beachrock", (x, y, z(x, y)), size=size, sink=.25)
    place(hotel(6, 4, seed=5, wall=(.70, .67, .60), near=False), (24.5, 47., z(24.5, 47.) - .1), -.42)
    place(bungalow(seed=2), (-15.5, 13.2, z(-15.5, 13.2) - .1), .62)
    for x, y, h, lean, toward in ((12.4, 20.5, 8.8, 1.2, 2.6), (16.5, 29., 10.2, 1.0, 2.2), (11.2, 33., 9.4, 1.5, 2.9), (30., 31., 10.8, .9, 1.4), (20.5, 24., 7.4, 1.3, -.6)):
        garden.palm((x, y, z(x, y)), height=h, lean=lean, turn=toward, detail="far")
    garden.hedge([(12., 38.), (33., 28.)], height=1.4)
    garden.jungle((-620, 330), (-60, 640), depth=260, height=92, beach=10, haze=AIR, veil=VEIL, seed=3)
    far_island(garden, (520, 1500, SEA), radius=360, peak=170, seed=8)

    def depth(x: Field, y: Field) -> Field:
        return np.maximum(.02, SEA - land(x, y)) + np.clip((y - 24) * .06, 0, 9.)

    sea = distant_sea(wind=4.5, heading=-1.9, depth=depth, level=SEA, sun=day.sun)
    acting = councillors()
    cam = camera(25.2, fstop=4.)

    def pose(q: float) -> None:
        t = q * SECONDS
        travel, up = ease(-.05, 1.05, q), ease(.44, .62, q)
        # The iris opens as the bright sand leaves the picture.
        grade(exposure=.36 + .34 * up)
        aim(cam, (-.05 - .62 * travel, -4.65 + .42 * travel, 1.66 - .06 * travel), (-.18 - .42 * travel, .25, 1.02 + .70 * up),
            focus=Vector((-.8, -.35 - .5 * up, 1.2)))
        garden.sway(t)
        sea.pose(t)
        acting(q)

    return pose
