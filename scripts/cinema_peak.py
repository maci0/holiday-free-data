"""The magnate on his lava crag, who lifts the crown over the village and the bay while the camera circles down to him."""

from math import cos, pi, radians, sin, tau
from typing import Any

import bpy
import cinema_interiors as kit
import cinema_people as people
import cinema_wardrobe as wardrobe
import numpy as np
from cinema_buildings import bungalow, hotel, pier
from cinema_distance import AIR, VEIL, cap_textures, far_island, plain_subdivision
from cinema_flora import Garden, aerial_trees, fractal
from cinema_look import aim, camera, grade, lens, sky
from cinema_shapes import place
from cinema_shore import TROPICAL, open_sea
from cinema_staging import Mark, bump, drift, ease, idle, lighten, pulse
from cinema_tuff import _normals, _smooth, facets, fbm, noise3, tuff
from film_timing import duration, frame_rate
from mathutils import Matrix, Vector

SECONDS = duration("abking") - 1 / frame_rate("abking", "FILMHI")
Field = np.ndarray
# Heights are measured from the summit. The village lies 18 m below it, the sea 22 m.
VILLAGE, SEA = -18., -22.
FACING = people.facing(-.12, -1)


def _step(low: float, high: float, x: Field) -> Field:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def summit(x: Any, y: Any) -> Any:
    """Height of the small standing place on top of the crag."""
    return .030 * fractal(x * 1.9 + 3, y * 1.9, 4, 14) + .010 * fractal(x * 9., y * 9., 3, 6)


def coast(x: Field, y: Field) -> Field:
    """Distance to the water as a fraction: 0 inland, 1 at the waterline."""
    bay = .34 * np.exp(-(((x + 26) / 20) ** 2 + ((y - 62) / 24) ** 2))
    return np.hypot((x - 8) / 66., (y - 26) / 54.) + .13 * fractal(x * .028, y * .028, 4, 9) + bay


def land(x: Field, y: Field) -> Field:
    a = coast(x, y)
    shelf = (VILLAGE - SEA) * (1 - _step(.62, 1.01, a)) - 7. * _step(.99, 1.5, a)
    knoll = 3.2 * np.exp(-(x * x + y * y) / 130.)
    return SEA + shelf + knoll * (1 - _step(.8, 1., a)) + .30 * fractal(x * .10, y * .10, 5, 3) * (1 - _step(.75, 1., a)) + .04 * fractal(x * .7, y * .7, 4, 4)


def beach(x: Field, y: Field) -> Field:
    return land(x, y) + .5 * (_step(.60, .84, coast(x, y) + .02 * fractal(x * .2, y * .2, 4, 17)) - .5)


LANES = (((6., 9.), (12., 22.), (22., 34.), (40., 42.)), ((12., 22.), (-4., 30.), (-20., 33.)), ((22., 34.), (17., 48.), (8., 60.)))


def lanes(x: Field, y: Field) -> Field:
    """Sandy tracks between the houses, worn a little below the grass."""
    near = np.full_like(x, 99.)
    for line in LANES:
        for (x0, y0), (x1, y1) in zip(line[:-1], line[1:], strict=True):  # noqa: RUF007  # three points at most
            t = np.clip(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
            near = np.minimum(near, np.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0)))
    return land(x, y) + .06 - .12 * _step(.9, 1.5, near + .6 * fractal(x * .5, y * .5, 4, 12))


def crag() -> Any:
    """A spire of old lava: buttresses, dipping flow layers, joints and a trodden top a stride and a half wide."""
    around, down = 900, 620
    a = np.linspace(0, tau, around, endpoint=False)[None, :]
    s = np.linspace(0, 1, down)[:, None]
    cap = np.clip(s / .11, 0, 1)
    fall = np.clip((s - .11) / .89, 0, 1)
    depth = 19.5 * fall ** 1.3
    circle = np.stack([np.cos(a) * np.ones_like(s), np.sin(a) * np.ones_like(s), np.zeros_like(s * a)], -1)
    buttress = 1 + .30 * noise3(circle * 1. + np.array([0, 0, 1.]) * depth[..., None] * .05, 1.1, 3) + .10 * noise3(circle * 1. + np.array([0, 0, .4]) * depth[..., None] * .1, 3.1, 8)
    rim = 1.02 * (1 + .16 * noise3(circle, 1.3, 21))
    radius = np.where(fall > 0, rim + (.42 * depth ** .85 + .34 * np.sqrt(depth)) * buttress, rim * cap)
    lean = .10 * depth
    grid = np.stack([radius * np.cos(a) + lean * .5, radius * np.sin(a) + lean, np.broadcast_to(-depth, radius.shape)], -1)
    x, y = grid[..., 0], grid[..., 1]
    top = np.asarray(summit(x, y))
    ease_off = _step(.0, .16, fall)
    grid[..., 2] += top * (1 - ease_off) - .05 * _step(.78, 1., cap) * (1 - ease_off)
    # Rings run downward here, so the outward side is the negative one.
    normal = -_normals(grid)
    bed = grid[..., 2] + .16 * x - .10 * y
    layer = np.zeros_like(bed)
    for size, weight, seed in ((.9, .14, 4), (2.6, .055, 7)):
        line = np.stack([bed * size, np.full_like(bed, .37), np.full_like(bed, .61)], -1)
        layer += weight * np.tanh(3.2 * noise3(line, 1., seed))
    rough = .30 * fbm(grid, .42, 4, 2, .5) + layer * (1 + .8 * noise3(grid, .6, 12))
    # Joints split the flow into tall blocks, and those into smaller ones.
    warped = grid + .10 * np.stack([noise3(grid, 1.7, 80 + k) for k in range(3)], -1)
    rough += .85 * facets(warped * (1, 1, .55), .62, 1, .55) + .75 * facets(warped * (1, 1, .8), 1.7, 2, .6) + .55 * facets(warped, 5.2, 3, .6)
    rough += .020 * fbm(grid, 5.5, 4, 40, .58)
    grid = grid + normal * (rough * ease_off * np.clip(.45 + depth * .4, 0, 1))[..., None]
    broad = np.stack([_smooth(grid[..., k], 12) for k in range(3)], -1)
    hollow = np.clip(np.sum((grid - broad) * _normals(grid), -1) / .030, -1, 1)
    rows = np.arange(down * around).reshape(down, around)
    p, q = rows[:-1], rows[1:]
    faces = np.stack([p, q, np.roll(q, -1, 1), np.roll(p, -1, 1)], -1).reshape(-1, 4)
    mesh: Any = bpy.data.meshes.new("Lava crag")
    mesh.vertices.add(grid.shape[0] * grid.shape[1])
    mesh.vertices.foreach_set("co", grid.astype(np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", (np.arange(len(faces)) * 4).astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    mask = mesh.attributes.new("hollow", "FLOAT", "POINT")
    mask.data.foreach_set("value", _smooth(hollow, 1).astype(np.float32).ravel())
    mesh.materials.append(tuff("Crag lava", (.60, .55, .52), soil=False, lichen=.4))
    mesh.update(calc_edges=True)
    obj: Any = bpy.data.objects.new("Lava crag", mesh)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(obj)
    return grid


def _along(q: float) -> float:
    """Place on the orbit. It opens with the low sun at the side of the crag, sets off slowly and is at full speed from .6 on."""
    u = min(1., q / .6)
    slow = .36 * (2 * u ** 3 - 3 * u ** 2 + 1) + .6 * (.30 * (u ** 3 - 2 * u * u + u) + 3 * u * u - 2 * u ** 3 + u ** 3 - u * u)
    return slow if q < .6 else q


def magnate() -> Any:
    """He weighs the crown at his chest, lifts it from 3.6 to 9.4 s, and holds it up to the island."""
    who = people.person("kenji", detail=1, eyes="brown", pupil=.0014)
    lighten(wardrobe.dress(who, "office_tie", {"shirt_tie": {"main": "#e6d9b8", "second": "#7a2320"}, "trousers": "#2c4542"}, tuck=True))
    wardrobe.shoes(who, "lace", "#3a2114")
    wardrobe.hair(who, "swept", "black", seed=5, strands=.45)
    crown = kit.crown(radius=.126)
    crown.rotation_mode = "QUATERNION"
    spot = Mark(0, 0, 0, FACING)
    half = .126 + .0047

    def pose(q: float) -> None:
        t = q * SECONDS
        lift, settle = ease(3.64, 9.0, t), ease(9.2, 11.2, t)
        ready = pulse(2.9, 3.9, 4.2, 5.4, t)
        cheer = ease(9.0, 9.8, t)
        now = Mark(0, 0, 0, FACING + .10 * sin(t * .21))
        who.reset()
        who.stand((0, 0, float(summit(0., 0.))), spot.heading, width=.30, shift=.35 * drift(t, 5.) * (1 - .6 * lift), soft=.014 + .055 * ready + .010 * bump(9.5, .35, t))
        for side, sign in (("L", 1), ("R", -1)):
            foot = spot(sign * .155, sign * .045 + .02, 0)
            foot.z = float(summit(foot.x, foot.y))
            who.foot(side, foot, spot.heading + sign * .26)
        idle(who, t, 5., people.blinks, breath=1.2)
        who.spine(bend=.10 * (1 - lift) + .10 * ready - .15 * lift + .04 * settle, side=.03 * sin(t * .7) * lift)
        who.shrug(.5 * lift)

        # The crown leads and the palms press it from both sides. Two small thrusts mark the triumph.
        thrust = .022 * (bump(9.75, .22, t) + bump(10.55, .22, t)) + .008 * sin(t * 2.4)
        low, high = now(0, .30, 1.20 - .05 * ready), now(0, .12, 1.945 + thrust - .010 * settle)
        middle = low.lerp(high, lift) + now.way(0, .17 * sin(pi * lift), 0)
        turn = Matrix.Rotation(now.heading + .05 * sin(t * 1.1), 3, "Z") @ Matrix.Rotation(.42 * (1 - lift) + .12 * lift + .03 * sin(t * 1.7), 3, "X")
        crown.location, crown.rotation_quaternion = middle, turn.to_quaternion()
        for side, sign in (("L", 1), ("R", -1)):
            contact = middle + turn @ Vector((sign * half, .004, .012))
            palm = turn @ Vector((-sign, 0, 0))
            fingers = (now.way(-sign * .05, .80, .60).lerp(now.way(-sign * .10, -.06, 1), lift)).normalized()
            fingers = (fingers - palm * fingers.dot(palm)).normalized()
            who.arm(side, contact - fingers * .080 - palm * .013, palm=palm, fingers=fingers, elbow=now(sign * (.55 + .1 * lift), .10 + .1 * lift, .95 + .55 * lift))
            who.hand(side, "flat", 1.)
            who.hand(side, "relaxed", .35)
        view = bpy.context.scene.camera.location if bpy.context.scene.camera else Vector((1.8, -4.9, 1.3))
        gaze = middle.lerp(now(.3, 6., 2.2), settle).lerp(view, ease(11.0, 12.0, t))
        who.look(gaze, head=.62)
        who.face(smile=.25 + .35 * lift, grin=.65 * cheer, jaw=.22 * pulse(9.1, 9.6, 10.6, 11.2, t), brow_up=.45 * pulse(4., 7., 10.5, 11.5, t), squint=.22)
        who.update()

    return pose


def _village(garden: Garden, z: Any) -> None:
    clear = []
    for k, (x, y, turn) in enumerate(((13.5, 10.5, 2.5), (-3.2, 23.2, .15), (-13.8, 26.2, -.10), (25.8, 25.4, 1.15), (6.2, 38.5, .3), (30.5, 43.5, .25), (23.2, 51., -.35),
                                      (-17.0, 12.5, 1.9))):
        house = bungalow(seed=k % 3 + 1, wall=((.62, .66, .54), (.70, .60, .42), (.52, .62, .66))[k % 3], near=k < 2)
        place(house, (x, y, z(x, y) - .12), turn)
        clear.append((x, y, 5.2))
    place(hotel(7, 5, seed=4, wall=(.72, .69, .62), near=False), (-46., 40., z(-46., 40.) - .1), .95)
    clear += [(-46., 46., 17.), (-38, 50, 12.), (0, 0, 12.)]
    place(pier(26., 2.2, seed=3, below=5.), (18.5, 78.2, SEA + 1.1), 0.)
    keep = garden.spread((8, 26), (128, 104), 420, clear=clear, gap=3.4)
    a = coast(keep[:, 0], keep[:, 1])
    path = np.abs(lanes(keep[:, 0], keep[:, 1]) - land(keep[:, 0], keep[:, 1]) - .06) < .05
    inland = keep[(a < .70) & ~path & (np.hypot(keep[:, 0], keep[:, 1]) > 16)]
    far_off = np.hypot(inland[:, 0], inland[:, 1]) > 46
    shore = keep[(a >= .66) & (a < .93)]
    shore = shore[np.hypot(shore[:, 0], shore[:, 1]) > 16]
    near = np.hypot(shore[:, 0], shore[:, 1]) < 34
    garden.palms(shore[near], (7., 11.), detail="far", variants=4)
    garden.palms(shore[~near], (7., 11.), detail="far", variants=3)
    garden.scatter(aerial_trees(8, seed=6), inland[far_off][::2], size=(.45, .7), follow=.1)
    garden.palms(inland[~far_off][::3], (6.5, 9.5), detail="far", variants=3)
    for x, y, h, kind in ((-12.5, 17.5, 6., "almond"), (19.5, 15., 6.5, "almond"), (3.5, 29.5, 6., "flametree"), (-24., 22., 7., "rosewood")):
        garden.tree((x, y, z(x, y)), kind, height=h, detail="far")
    garden.meadow((0, 3), (38, 36), height=.16, coarse=True, clear=[(.8, 2., 8.2), *clear[:3]])
    garden.scatter("seagrape", garden.spread((8, 26), (120, 96), 300, clear=clear, patchy=.5), size=(1.1, 2.4))
    for x, y, r, flower in ((8.6, 12.4, 1.3, "bougainvillea"), (-6.6, 20.4, 1.2, "hibiscus"), (1.0, 19.6, 1.0, "plumeria"), (19., 22.6, 1.4, "bougainvillea"),
                            (-10.4, 9.2, 1.5, "hibiscus"), (9.8, -6.4, 1.4, "plumeria"), (-8.6, -8.2, 1.6, "hibiscus"), (2.4, -11.6, 1.3, "bougainvillea")):
        garden.bush((x, y, z(x, y)), r, flower=flower)


def abking() -> Any:
    day = sky("afternoon", azimuth=radians(-142))
    lens(bloom=.045)
    garden = Garden(seed=61, wind=6.5, heading=.7)
    garden.ground((240, 210), height=beach, surface="sand", center=(8, 28), cells=340)
    garden.ground((190, 160), height=lambda x, y: lanes(x, y) - 9. * _step(.72, .80, coast(x, y)), surface="sandy_soil", center=(8, 28), cells=420)
    garden.ground((190, 160), height=land, surface="lawn", center=(8, 28), cells=380)

    def z(x: float, y: float) -> float:
        return float(land(np.array(x), np.array(y)))

    surface = crag()
    rng = np.random.default_rng(9)
    for k in range(34):
        a, r = rng.uniform(0, tau), rng.uniform(8.2, 13.5)
        x, y = r * cos(a) + .7, r * sin(a) + 1.4
        garden.rock(("crag", "boulder", "slab")[k % 3], (x, y, z(x, y)), size=float(rng.uniform(.7, 2.9)), sink=.3, value=.62, tilt=(float(rng.uniform(-.3, .3)), .1))
    # Tufts and small succulents hold on where dust collects: ledges that face up.
    normal = _normals(surface)
    ledge = np.argwhere(np.abs(normal[60:, :, 2]) > .72) + (60, 0)
    picks = ledge[rng.choice(len(ledge), min(len(ledge), 330), replace=False)]
    spots = np.array([surface[i, j] for i, j in picks]) - (0, 0, .02)
    garden.scatter("tuft", spots[:210], size=(.6, 1.4), follow=0.)
    garden.scatter("weed", spots[210:290], size=(.7, 1.5), follow=0.)
    garden.scatter("fern", spots[290:], size=(.25, .5), follow=0.)
    _village(garden, z)
    garden.jungle((-420, 420), (330, 660), depth=300, height=120, beach=12, haze=AIR, veil=VEIL, seed=2)
    far_island(garden, (-900, 1500, SEA), radius=420, peak=230, seed=6)
    far_island(garden, (760, 2100, SEA), radius=560, peak=310, seed=9)
    far_island(garden, (-1500, -900, SEA), radius=380, peak=160, seed=4)
    for obj in bpy.context.scene.objects:
        if obj.name.startswith("jungle"):
            obj.location.z += SEA

    def depth(x: Field, y: Field) -> Field:
        return np.maximum(.02, SEA - land(x, y)) + 22. * _step(1.45, 3.2, coast(x, y))

    sea = open_sea(wind=6.5, heading=.7, water=TROPICAL, depth=depth, level=SEA, sun=day.sun, columns=560, rows=620, foam=.3)
    # The kit's disc under the water is for reflections only. The deepest troughs here reach below it and would mirror its dark underside.
    for vertex in sea.skirt.data.vertices:
        vertex.co.z -= 1.5
    acting = magnate()
    cap_textures(1024, keep=("sky",))
    plain_subdivision()
    cam = camera(25.5, fstop=5.6)

    def pose(q: float) -> None:
        t = q * SECONDS
        glide, along = ease(-.02, 1.02, q), _along(q)
        angle = -5.21 + 4.00 * (.6 * along + .4 * ease(-.02, 1.02, along))
        far = 12.4 - 7.3 * ease(-.02, 1.02, q ** .75)
        # A light drone drifts and corrects a little.
        wander = Vector((.05 * sin(t * .9), .05 * sin(t * .7 + 1), .035 * sin(t * 1.1 + 2)))
        at = Vector((far * cos(angle), far * sin(angle), 8.1 - 6.75 * glide)) + wander
        aim(cam, at, (0, 0, .62 + .78 * glide), focus=Vector((0, 0, 1.45)), focal=25.5 + 5.5 * glide, roll=.012 * sin(t * .8))
        # The iris closes as the lit side of the crag turns to the lens, and again once the sky is in the picture.
        grade(exposure=1.45 - .30 * ease(.12, .45, q) - .43 * ease(.52, .78, q) + .10 * ease(.80, .97, q))
        garden.sway(t)
        sea.pose(t)
        acting(q)

    return pose
