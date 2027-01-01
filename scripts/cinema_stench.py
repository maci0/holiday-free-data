"""A guest walks up to bungalow 18, opens the door and is driven back by the smell."""

from collections.abc import Callable
from math import atan2, cos, radians, remainder, sin, tau
from random import Random
from typing import Any

import bpy
import cinema_people as people
from cinema_flora import Garden
from cinema_interiors import (
    Build,
    ceiling_lamp,
    checker_floor,
    door,
    doormat,
    plaque,
    prop,
    sconce,
)
from cinema_look import Nodes, aim, budget, camera, grade, lens, sky, surface
from cinema_masonry import MAKERS, Shape, casement, place, shutter
from cinema_shots import TAKES, count
from cinema_staging import Mark, bump, ease, pulse
from cinema_wardrobe import dress, hair, hat, shoes
from mathutils import Matrix, Vector

SECONDS = TAKES["stink"][1]
# Seconds into the shot, matched to the footsteps, hinge, fumes and breath in art/film-audio/cues.json.
WALK, TOUCH, OPEN, FUMES, SMELL, COVER, FLEE = 1.0, 4.25, 4.5, 5.35, 5.85, 6.25, 7.1
# Halfway between two frames: a shutter open across the cut would smear both cameras into one frame.
CUT = 117.5 / (count("stink") - 1) * SECONDS
WINDOWS = ((-4.8, 1), (-2.27, 0), (2.27, 2), (4.8, 0), (7.33, 1), (9.86, 2))
MAKERS.update({
    "sage": lambda: surface("stucco", tint=(.50, .52, .40), size=.55, bump=.55, grime=(0, .8, .8), vary=.9, name="Sage limewash"),
    "coping": lambda: surface("concrete", tint=(.52, .47, .37), size=.6, bevel=.008, vary=.9, name="Cast coping"),
    "hall": lambda: surface("plaster", tint=(.58, .50, .36), vary=.4, name="Hall plaster"),
})


def house() -> Any:
    """The front with its door, windows, plinth and coping, and a hall behind the door."""
    s = Shape()
    wide, tall, half = 1.05, 1.25, .465
    holes = [(-half, 0., 2 * half, 2.095), *((x - wide / 2, .95, wide, tall) for x, _ in WINDOWS)]
    s.wall(-7., 12., -.1, 3.15, holes, "sage", reveal=.14)
    for x0, x1 in ((-7., -.555), (.555, 12.)):
        s.extrude(((-.045, -.1), (.01, -.1), (.01, .31), (-.030, .31), (-.045, .295)), x0, x1, "stone")
    s.extrude(((-.02, 3.10), (.3, 3.10), (.3, 3.34), (-.14, 3.34), (-.15, 3.32), (-.15, 3.26), (-.12, 3.24), (-.07, 3.19), (-.06, 3.14)),
              -7., 12., "coping")
    for x, _ in WINDOWS:
        s.box((x - wide / 2 - .07, -.075, .87), (x + wide / 2 + .07, .14, .95), "stone")
    # Hall: walls, ceiling and a skirting, closed against the daylight.
    w, near, far, high = .98, .14, 4.4, 2.7
    s.quad((-w, near, 0), (-w, far, 0), (-w, far, high), (-w, near, high), "hall")
    s.quad((w, far, 0), (w, near, 0), (w, near, high), (w, far, high), "hall")
    s.quad((-w, far, 0), (w, far, 0), (w, far, high), (-w, far, high), "hall")
    s.quad((-w, near, high), (w, near, high), (w, far, high), (-w, far, high), "hall")
    for x0, x1, z0, z1 in ((-w, -half, 0, high), (half, w, 0, high), (-half, half, 2.095, high)):
        s.quad((x1, near, z0), (x0, near, z0), (x0, near, z1), (x1, near, z1), "hall")
    s.box((-w, near, 0), (-w + .018, far, .14), "eave")
    s.box((w - .018, near, 0), (w, far, .14), "eave")
    s.box((-w, far - .018, 0), (w, far, .14), "eave")
    front = place(s.mesh("Bungalow front"))
    for x, dress_ in WINDOWS:
        place(casement(wide, tall, dress_), (x - wide / 2, 0, .95))
        for hinge, flip in ((x - wide / 2 - .05, -1), (x + wide / 2 + .05, 1)):
            leaf = place(shutter(wide / 2, tall), (hinge, -.005, .95), color=(.020, .115, .105))
            leaf.scale.x = flip
    checker_floor(-w, w, near, far, tile=.28)
    # The open door shows the right wall of the hall between half a metre and two and a half.
    prop("side_table_tall_01", at=(w - .22, 1.22, 0))
    prop("antique_ceramic_vase_01", at=(w - .22, 1.22, .76))
    prop("fancy_picture_frame_02", at=(w - .002, 1.95, 1.55), turn=radians(-90))
    prop("ornate_mirror_01", at=(w - .002, 1.22, 1.72), turn=radians(-90))
    ceiling_lamp((0, 2.5, high), watts=55)
    return front


def forecourt(garden: Garden) -> None:
    """Stone path with kerbs, lawns on both sides, a bed under the windows and two planted pots."""
    rng, b = Random(18), Build()
    stone, kerb = surface("flagstone", tint=(.43, .37, .28), mapping="world", vary=.9, name="Path flags"), surface("concrete", tint=(.45, .40, .31), name="Path kerb")
    soil = surface("grit", tint=(.060, .040, .025), name="Joint soil")
    b.box((0, -5., -.055), (3.3, 10., .05), soil, bevel=0)
    y = -.004
    while y > -9.5:
        deep, x = rng.choice((.42, .55, .68)), -1.5
        while x < 1.49:
            broad = min(rng.choice((.45, .60, .75, .90)), 1.5 - x)
            if 1.5 - x - broad < .3:
                broad = 1.5 - x
            tilt = Matrix.Rotation(rng.gauss(0, .003), 3, "X") @ Matrix.Rotation(rng.gauss(0, .003), 3, "Y")
            b.box((x + broad / 2, y - deep / 2, -.030 + rng.uniform(-.002, .001)), (broad - .012, deep - .012, .06), stone, bevel=.005, turn=tilt)
            x += broad
        y -= deep
    for side in (-1, 1):
        for k in range(10):
            b.box((side * 1.565, -.55 - k, -.02 + rng.uniform(-.003, .003)), (.10, .985, .13), kerb, bevel=.012)
    b.done("Garden path")
    for side, far in ((-1, -7.), (1, 13.)):
        middle, size = (side * 1.62 + far) / 2, abs(far) - 1.62
        lawn = Shape()
        lawn.quad(*(((side * 1.62, -12, -.02), (far, -12, -.02), (far, 0, -.02), (side * 1.62, 0, -.02))[::side]), "lawn")
        place(lawn.mesh("Lawn"))
        garden.meadow((middle, -3.6), (size, 5.6), height=.045, style="lawn", flowers=.12)
        garden.meadow((middle, -8.6), (size, 4.4), height=.05, style="lawn", flowers=0, coarse=True)
    for x, tall, bloom in ((-6.0, .55, "hibiscus"), (-4.9, .42, None), (-3.7, .50, "hibiscus"), (2.9, .40, None), (3.8, .55, "hibiscus"), (5.0, .45, None),
                           (6.1, .60, "hibiscus"), (7.6, .5, None), (8.8, .62, "hibiscus"), (10.4, .7, None)):
        garden.bush((x, -.42, -.02), .36, tall, flower=bloom, blooms=7 if bloom else 0, leaf="hibiscus" if bloom else "ficus")
    clay, earth = surface("concrete", tint=(.42, .17, .085), size=.35, bevel=.004, name="Terracotta pot"), soil
    for side in (-1, 1):
        x, y = side * 1.17, -.42
        pot = Build()
        pot.lathe((x, y, 0), [(.135, 0), (.140, .012), (.185, .30), (.190, .315), (.212, .318), (.216, .330), (.214, .375), (.206, .382), (.188, .380), (.183, .34)],
                  clay, segments=64)
        pot.lathe((x, y, 0), [(.186, .345), (.10, .358), (.0, .362)], earth, segments=40)
        pot.done("Terracotta pot")
        garden.bush((x, y, .33), .25, .40, flower="hibiscus", blooms=9)
    garden.palm((6.5, 7.5, 0), 7.2, lean=.12)
    garden.palm((9.8, 5.0, 0), 5.6, lean=.05)
    garden.hedge(((13.2, -9.), (13.2, 1.5)), 2.4, .9)


def fumes() -> tuple[Any, Any, Any]:
    """Thin yellow-green haze rolling out of the door. Returns its box, the age in seconds and the drift phase."""
    material = bpy.data.materials.new("Stale vapour")
    material.use_nodes = True
    n = Nodes(material.node_tree)
    n.tree.nodes.clear()
    age = n.tree.nodes.new("ShaderNodeValue").outputs[0]
    phase = n.tree.nodes.new("ShaderNodeValue").outputs[0]
    where = n.new("ShaderNodeNewGeometry").outputs["Position"]
    drift = n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", phase, .10), Y=n.math("MULTIPLY", phase, .46), Z=n.math("MULTIPLY", phase, -.20)).outputs[0]
    carried = n.vector("ADD", where, drift)

    def swirl(vector: Any, scale: float, detail: float, speed: float) -> Any:
        node = n.tree.nodes.new("ShaderNodeTexNoise")
        node.noise_dimensions = "4D"
        for name, value in (("Vector", vector), ("W", n.math("MULTIPLY", phase, speed)), ("Scale", scale), ("Detail", detail), ("Roughness", .58)):
            n.put(node.inputs[name], value)
        return node

    bend = n.scaled(n.vector("SUBTRACT", swirl(carried, 1.3, 2., .22).outputs["Color"], (.5, .5, .5)), .75)
    curls = swirl(n.vector("ADD", carried, bend), 2.1, 5., .30).outputs["Fac"]
    at = n.split(n.vector("ADD", where, n.scaled(bend, .45)))
    # The front leaves the hall quickly, then slows as it mixes with the open air.
    grown = n.math("SUBTRACT", 1, n.math("EXPONENT", n.math("MULTIPLY", age, -.62)))
    front = n.math("SUBTRACT", 1.5, n.math("MULTIPLY", grown, 4.3))
    reach = n.step(n.math("SUBTRACT", at[1], front), 0, .9)
    outside = n.step(n.math("MULTIPLY", at[1], -1), -.1, 1.6)
    half = n.math("ADD", .40, n.math("MULTIPLY", outside, .75))
    side = n.math("SUBTRACT", 1, n.step(n.math("DIVIDE", n.math("ABSOLUTE", n.math("ADD", at[0], n.math("MULTIPLY", outside, .20))), half), .45, 1.15))
    top = n.math("ADD", .75, n.math("MULTIPLY", grown, 1.25))
    roof = n.math("SUBTRACT", 1, n.step(n.math("DIVIDE", at[2], top), .45, 1.1))
    wisps = n.step(curls, .45, .64)
    thin = n.math("DIVIDE", 1, n.math("ADD", 1, n.math("MULTIPLY", outside, .7)))
    density = n.math("MULTIPLY", n.math("MULTIPLY", n.math("MULTIPLY", reach, side), n.math("MULTIPLY", roof, wisps)), n.math("MULTIPLY", thin, 3.4))
    cloud = n.new("ShaderNodeVolumePrincipled", Color=(.80, .86, .34), Density=density, Anisotropy=.25)
    n.new("ShaderNodeOutputMaterial", Volume=cloud.outputs[0])
    b = Build()
    b.box((-.15, -.35, 1.28), (3.1, 5.9, 2.54), material, bevel=0)
    return b.done("Vapour"), age.node, phase.node


def setup(name: str) -> Callable[[float], None]:
    if name != "stink":
        raise ValueError(name)
    # Low sun from the left front rakes the wall and lights the face when the guest turns round.
    sky("afternoon", azimuth=radians(222))
    grade(exposure=-.4)
    lens()
    # A full-size frame with the haze in it has to stay under three minutes on a worker. Scaled from smaller frames, one
    # takes about 8 s and another 6 s per sample.
    budget(samples=24)
    garden = Garden(seed=18, wind=2.5, heading=.4)
    house()
    forecourt(garden)
    entry = door("", hand=1, wood="walnut")
    plaque("18", at=(0, -.002, 2.46), size=.125)
    for side in (-1, 1):
        sconce((side * .80, 0, 1.93), watts=9).dim(.10)
    doormat(width=.95, depth=.52, at=(0, -.36, .001))
    vapour, age, phase = fumes()
    eye = camera(40, 4, gate="full")

    guest = people.person("bruno", detail=2)
    dress(guest, ["shirtfront_tie", "trousers", "overcoat"], colours={"trousers": "#25262a"})
    shoes(guest, "derby", "#1a1310")
    hat(guest, "homburg", "#1f1d1c")
    hair(guest, "side_part", "salt", under=.7)
    nose = min((v.co for v in guest.body.data.vertices if v.co.z > .86 * guest.height), key=lambda co: co.y).copy()
    away, home = people.facing(0, 1), people.facing(0, 1) + radians(146)
    start, mat, back, clear = Vector((.16, -3.62)), Vector((-.02, -.50)), Vector((.05, -.93)), Vector((-.78, -2.12))

    def line(a: Vector, b: Vector, heading: float) -> Callable[[float], tuple[float, float, float]]:
        """A straight path whose heading may differ from the way it runs."""
        return lambda d: (*a.lerp(b, d / (b - a).length), heading)

    stance = people.stance((*start, 0), away)
    # Short steps: the recorded footfalls come every .4 s, and a long stride would push the thigh through the coat.
    plan = [*people.march(line(start, mat, away), WALK, (mat - start).length, step=.52, seconds=3.5),
            *people.march(line(mat, back, away), 6.12, (back - mat).length, count=2, beat=.36),
            *people.pivot((*back, 0), FLEE, away, home, count=4, beat=.2),
            *people.march(line(back, clear, home), FLEE + .84, (clear - back).length, count=3, beat=.36)]

    def ajar(t: float) -> float:
        """The door's angle: pushed, then swinging on by itself until it knocks against its stop."""
        return 1.62 * ease(OPEN, 6.25, t) ** 1.15 + .03 * bump(6.35, .12, t)

    def handle(angle: float) -> Vector:
        """Middle of the outside lever. Door.grip() needs a scene update, which a frame handler must not run."""
        return Vector((-entry.width / 2, .034, 1.02)) + Matrix.Rotation(angle, 3, "Z") @ Vector((entry.width - .124, -.052, 0))

    def pose(q: float) -> None:
        t = q * SECONDS
        garden.sway(t)
        entry.swing(ajar(t))
        entry.press(pulse(TOUCH + .02, TOUCH + .2, OPEN + .25, OPEN + .45, t))
        # An empty volume still costs render time.
        vapour.hide_render = t < FUMES
        age.outputs[0].default_value = max(0., t - FUMES)
        phase.outputs[0].default_value = t
        act(t)
        if t < CUT:
            aim(eye, (-2.33 + .65 * q, -6.45 + 3.05 * q, 2.10 - .69 * q), (0, -.70 + 1.1 * q, 1.20), focus=(0, -.6, 1.4) if t > 4 else guest.point("head"))
        else:
            u, gone = (t - CUT) / (SECONDS - CUT), ease(FLEE - .1, 8.9, t)
            aim(eye, (-2.40 - .55 * u, -3.29 - .80 * gone, 1.66 - .10 * u), (-.03 - .30 * gone, -.19 - 1.25 * gone, 1.10 + .16 * gone),
                focus=guest.point("head"))

    def act(t: float) -> None:
        guest.reset()
        guest.steps(t, plan, stance)
        hip = guest.point("root")
        spot = Mark(hip.x, hip.y, 0, away + (home - away) * ease(FLEE, FLEE + .8, t))
        reel, hold = ease(SMELL, SMELL + .22, t) * (1 - .6 * ease(FLEE, FLEE + .5, t)), ease(COVER, COVER + .38, t)
        reach = pulse(TOUCH - .55, TOUCH - .02, OPEN + .35, OPEN + .95, t)
        guest.spine(bend=.16 * reach - .16 * reel)
        guest.neck(bend=-.26 * reel + .10 * hold)
        guest.shrug(.5 * reel)
        if t < SMELL:
            guest.look(Vector((0, 1.4, 1.5)).lerp(handle(0), pulse(WALK + 1.7, WALK + 2.3, OPEN + .1, OPEN + .65, t)), head=.45)
        elif t > 9.0:
            # Swing the gaze round to the door. A target set behind him at once would make the neck jump to its limit.
            from_, door_way = guest.point("head"), Vector((0, 0, 1.3)) - guest.point("head")
            ahead = spot.way(0, 1, 0)
            turn = remainder(atan2(door_way.y, door_way.x) - atan2(ahead.y, ahead.x), tau) * ease(9., 9.75, t)
            guest.look(from_ + Matrix.Rotation(turn, 3, "Z") @ ahead * 2 + Vector((0, 0, -.3 * ease(9., 9.75, t))), head=.75 * ease(9., 9.4, t))
        if reach > 0:
            angle = ajar(t)
            guest.grip("R", handle(angle), (-cos(angle), -sin(angle), 0), .012, palm=(0, .3, -1), elbow=spot(-.55, .1, .95), blend=reach)
        guest.face(blink=max(people.blinks(t, seed=4), .55 * reel), sneer=.9 * reel, squint=.8 * reel, press=.6 * hold, puff=.45 * hold * (1 - ease(6.8, 7.6, t)),
                   brow_down=.7 * reel, frown=.5 * reel)
        guest.breathe(t, rate=.3)
        if t > FLEE:
            guest.spine(bend=.10 * pulse(FLEE, FLEE + .4, 8.7, 9.1, t), side=.02 * sin(tau * t))
        if hold > 0:
            guest.solve()
            tip = guest.matrix("head") @ nose
            guest.hand("R", "pinch", hold)
            guest.arm("R", wrist=tip + spot.way(-.045, .085, -.115), palm=spot.way(.25, -1, .1), fingers=spot.way(.30, -.25, 1),
                      elbow=spot(-.33, .42, .85), blend=hold)
        guest.update()

    return pose
