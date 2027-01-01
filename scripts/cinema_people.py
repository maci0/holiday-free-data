"""Photoreal adults for the film takes: bodies, skin, eyes, faces, hands and movement.

    import cinema_people as people
    mara = people.person("mara", eyes="green", brow="soft")       # once, in setup(); see people.cast()

    def pose(q):                                                   # any frame order gives the same result
        t = q * SECONDS
        mara.reset()                                               # clears every earlier request
        mara.stand((0, 0, 0), heading=people.facing(1, -.3))       # or sit(), walk(), run(), place()
        mara.spine(bend=.05, twist=.1)                             # radians over the whole spine
        mara.arm("R", wrist=(-.4, -.3, 1.6), palm=(0, -1, 0), fingers=(0, 0, 1), elbow=(-.4, -.3, 1.6))
        mara.hand("R", "open", .8)                                 # or grip("L", point, axis, radius)
        mara.look(camera.location, head=.6)
        mara.face(smile=.7, blink=people.blinks(t, seed=3), squint=.2)
        mara.breathe(t)
        mara.update()                                              # solves, writes bones and shapes, runs hooks

Space and rest pose: metres, Z up, soles at z = 0, facing -Y, arms in the hm08 A-pose. `heading` is a turn about Z
in radians from there, so facing(1, 0) turns a person toward +X. L and R are the person's own sides. +X is their left.
All points and directions passed to a person are world space.

Requests are only recorded until update(), which resolves them from the hips outward, so call order does not matter.

Whole body
  place(hip, heading, lean, roll)      hip is the midpoint between the hip joints
  stand(ground, heading, width)        planted feet, soft knees, arms hanging
  sit(hip, heading, floor)             thighs level, feet planted at z = floor; override feet with foot()
  walk(distance, path, ...)            path(d) -> (x, y, heading) or (x, y, z, heading); feet never slide
  run(distance, path, ...)             the same with a flight phase and bent arms
  steps(t, plan, stance)               timed footfalls: start, stop, turn, back and side steps; plans come from
                                       march(path, start, distance), pivot(ground, start, before, after) or Step rows
  crouch(ground, heading, depth)       feet planted, 0..1
  lie(at, heading, up, prop)           on the back, or face down, with the chest up on the forearms if asked
  dive(k, ground, entry, height)       a flat racing dive from standing, k 0..1
  running_dive(age, takeoff, heading, speed, distance, drop, flight)    run() up to age 0, then flight, entry and glide
  mix(k, first, second)                cross-fades two poses given as callables, for changes no helper covers
  swim(t, hip, heading, style)         "crawl", "breast" or "tread"
Limbs
  spine(bend, side, twist)             + is forward, own left, own left
  neck(bend, side, twist)              added to any look()
  arm(side, wrist, palm, fingers, elbow, blend)       palm is the way the palm faces, fingers the way they point
  hang(side, swing, out, bend)         relaxed arm; swing is radians forward
  leg(side, flex, out, twist, knee, ankle)            joint angles, for figures off the ground
  foot(side, at, heading, pitch, knee, up)            at is the ground point under the ankle; pitch > 0 lifts the heel;
                                                      up is the surface normal for boards and ramps
  turn(bone, rotation)                                a last turn of any bone, in rest rig axes; bone names are stable
  hand(side, name, amount, spread)     "relaxed", "open", "flat", "fist", "point", "pinch", "claw"
  grip(side, point, axis, radius, palm, elbow)        closes the hand round a bar; axis runs toward the thumb side
  carry(side, radius, swing, out)                     a loaded, nearly straight arm, after the gait; move the load with held()
  shrug(amount, side)
Head and face, all 0..1 and additive
  look(target, head, eyes)             head and eyes share the turn; past what an eye can do the head takes the rest
  face(blink, squint, wide, smile, grin, frown, brow_up, brow_down, worry, jaw, pucker, puff, sneer, press, ...)
      with _l or _r for one side, or any source shape name from people.shapes(), for example viseme_aa=.6
  say(text, t, start, pace)            lip movement for a line of text
  breathe(t, rate, depth), blinks(t, seed), sway(t, seed)
After update(), or after solve() when a hand has to find the body, as in who.solve(); who.arm("R", who.mouth().translation)
  mouth()                               frame between the lips, for glasses, food and whistles
  point(bone, offset), matrix(bone)     world positions for props
  palm(side)                            frame on the palm: X toward the fingers, Y out of the palm
  held(side, radius)                    frame of a bar in the closed hand: Y along it toward the thumb, Z out of the palm
Background people
  person(name, far=True)                moves and dresses like the others, for figures under about 150 pixels tall
  freeze(who, label)                    a still mesh of a dressed person, to repeat through a crowd; who.remove() afterwards
Fields for clothes and props
  name sex height base (19158, 3) body rig parts hooks sole collection
  base is hm08 vertex order in rig space, helpers included. body holds hm08 vertices 0..13379, a UV map, groups named
  after the bones, one linear Armature modifier and a Subdivision modifier that stays last. Callables in hooks run at
  the end of update(). Set `sole` to the shoe sole thickness; feet are then planted that much higher.
"""

import json
from collections.abc import Callable, Sequence
from functools import cache
from math import asin, atan2, copysign, cos, exp, floor, hypot, log, pi, sin, sqrt, tau
from pathlib import Path
from typing import Any, NamedTuple

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ASSETS = Path(__file__).resolve().parents[1] / "art/film-assets/people"
BODY = 13380
FRONT = Vector((0, -1, 0))
DOWN = Vector((0, 0, -1))
UP = Vector((0, 0, 1))
LEFT = Vector((1, 0, 0))
SPINE = ("spine05", "spine04", "spine03", "spine02", "spine01")
SPINE_SHARE = (.14, .24, .26, .21, .15)
NECK = ("neck01", "neck02", "neck03", "head")
NECK_SHARE = (.16, .2, .22, .42)
# How far an eye turns in its socket at most, in radians: 35 degrees to a side, 25 up or down. People seldom hold
# more than about two thirds of it; the head comes round instead.
EYE_SIDE, EYE_TALL = .61, .436
EYE_EASE_SIDE, EYE_EASE_TALL = .42, .33
Triple = Sequence[float] | Vector

# Shared expressions as source shapes. A trailing L or R is expanded for both sides.
FACE: dict[str, dict[str, float]] = {
    "blink": {"eyeBlink*": 1.}, "squint": {"eyeSquint*": .9, "cheekSquint*": .55}, "wide": {"eyeWide*": 1.},
    "smile": {"mouthSmile*": .75, "cheekSquint*": .45, "eyeSquint*": .22, "mouthDimple*": .15, "mouthStretch*": .1},
    "grin": {"mouthSmile*": .85, "mouthUpperUp*": .38, "mouthLowerDown*": .16, "cheekSquint*": .6, "eyeSquint*": .32,
             "jawOpen": .06, "mouthDimple*": .15},
    "frown": {"mouthFrown*": .8, "browDown*": .25, "mouthShrugLower": .25}, "brow_up": {"browInnerUp": .8, "browOuterUp*": .8},
    "brow_down": {"browDown*": 1.}, "worry": {"browInnerUp": 1., "browDown*": .15}, "jaw": {"jawOpen": 1.},
    "pucker": {"mouthPucker": 1.}, "funnel": {"mouthFunnel": 1.}, "puff": {"cheekPuff": 1.}, "sneer": {"noseSneer*": 1.},
    "press": {"mouthPress*": 1., "mouthRollLower": .2}, "stretch": {"mouthStretch*": 1.}, "tongue": {"tongueOut": 1.},
}
# Finger angles in degrees: knuckle, middle and end joint for the four fingers from index to little, then the thumb's
# opposition, base flex, middle and end joint.
HANDS: dict[str, tuple[tuple[tuple[float, float, float], ...], tuple[float, float, float, float]]] = {
    "relaxed": (((16, 22, 10), (22, 27, 13), (26, 30, 15), (28, 31, 16)), (12, 6, 8, 12)),
    "open": (((-4, 6, 3), (-2, 6, 3), (-2, 8, 4), (-3, 9, 4)), (-8, -10, 0, 2)),
    "flat": (((2, 3, 2), (2, 3, 2), (2, 4, 2), (2, 5, 2)), (0, 2, 2, 3)),
    "fist": (((78, 98, 62), (82, 100, 62), (84, 98, 60), (84, 94, 58)), (46, 24, 34, 48)),
    "point": (((2, 5, 3), (72, 96, 58), (80, 97, 58), (82, 93, 56)), (42, 22, 32, 40)),
    "pinch": (((46, 48, 24), (40, 42, 20), (32, 34, 18), (26, 30, 16)), (44, 14, 14, 18)),
    "claw": (((20, 52, 34), (22, 54, 34), (24, 54, 34), (26, 52, 32)), (30, 12, 18, 26)),
}


@cache
def _base() -> dict[str, np.ndarray]:
    with np.load(ASSETS / "base.npz") as data:
        return {key: data[key] for key in data.files}


@cache
def _bodies() -> dict[str, np.ndarray]:
    with np.load(ASSETS / "cast.npz") as data:
        return {key: data[key] for key in data.files}


def cast() -> dict[str, dict]:
    """The people on file with their sex, skin image and height."""
    return json.loads((ASSETS / "cast.json").read_text())


@cache
def _shape_table() -> dict[str, np.ndarray]:
    base = _base()
    out = {}
    for i, name in enumerate(base["shape_names"]):
        a, b = base["shape_starts"][i:i + 2]
        delta = np.zeros((len(_bodies()["mara"]), 3), np.float32)
        delta[base["shape_index"][a:b]] = base["shape_delta"][a:b] * 1e-4
        out[str(name)] = delta
    return out


def shapes() -> tuple[str, ...]:
    """Names of the source face shapes."""
    return tuple(_shape_table())


# Small deterministic motion ---------------------------------------------------------------------------------------

def ease(x: float, start: float = 0., end: float = 1.) -> float:
    """Smooth 0..1 ramp between start and end."""
    x = max(0., min(1., (x - start) / (end - start)))
    return x * x * x * (x * (6 * x - 15) + 10)


def held_back(angle: float, limit: float) -> float:
    """The angle itself while it is small, then a smooth approach to the limit."""
    knee = .7 * limit
    over = abs(angle) - knee
    return angle if over <= 0 else copysign(knee + (limit - knee) * (1 - exp(-over / (limit - knee))), angle)


def bearing(aim: Vector) -> tuple[float, float]:
    """Yaw and pitch toward a direction in the frame of a face. Right behind, above or below the head no side is the nearer one,
    so the yaw dies away there. A target that passes behind is lost over one shoulder and found again over the other."""
    yaw = atan2(aim.x, -aim.y)
    return yaw * (1 - ease(abs(yaw), 2.5, pi)) * ease(hypot(aim.x, aim.y), 0., .25), asin(max(-1., min(1., aim.z)))


def facing(dx: float, dy: float) -> float:
    """Heading that turns a person toward a world direction."""
    return atan2(dx, -dy)


def _chance(seed: float, n: int) -> float:
    x = sin(seed * 91.17 + n * 47.853) * 43758.5453
    return x - floor(x)


def blinks(t: float, seed: float = 0, every: float = 3.4) -> float:
    """Lid closure 0..1 at time t: a fast close and a slower opening, unevenly spaced."""
    n = floor(t / every)
    best = 0.
    for k in (n - 1, n):
        start = (k + .15 + .6 * _chance(seed, k)) * every
        x = t - start
        if 0 <= x < .27:
            best = max(best, ease(x, 0, .07) * (1 - ease(x, .1, .27)))
    return best


def sway(t: float, seed: float = 0, rate: float = .31) -> tuple[float, float, float]:
    """Three slow drifting values in about -1..1 for idle balance and hand movement."""
    a, b, c = (tau * _chance(seed, k) for k in range(3))
    w = tau * rate
    return (.6 * sin(w * t + a) + .4 * sin(1.71 * w * t + b), .6 * sin(.83 * w * t + b) + .4 * sin(2.13 * w * t + c),
            .6 * sin(1.13 * w * t + c) + .4 * sin(1.57 * w * t + a))


# Mesh building ------------------------------------------------------------------------------------------------------

def _mesh(name: str, points: np.ndarray, faces: np.ndarray, materials: Sequence[bpy.types.Material],
          collection: bpy.types.Collection, index: np.ndarray | None = None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    sides = faces.shape[1]
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, sides, dtype=np.int32))
    if index is not None:
        mesh.polygons.foreach_set("material_index", index.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    for material in materials:
        mesh.materials.append(material)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def _uv(obj: bpy.types.Object, coordinates: np.ndarray) -> None:
    layer = obj.data.uv_layers.new(name="UVMap")
    layer.uv.foreach_set("vector", coordinates.astype(np.float32).ravel())


def _shape_keys(obj: bpy.types.Object, points: np.ndarray, moved: dict[str, np.ndarray]) -> None:
    obj.shape_key_add(name="Basis", from_mix=False)
    for name, position in moved.items():
        if np.abs(position - points).max() < 2e-5:
            continue
        key = obj.shape_key_add(name=name, from_mix=False)
        key.data.foreach_set("co", np.asarray(position, np.float32).ravel())
        key.value = 0


def _fit(base: np.ndarray, part: str) -> np.ndarray:
    """Place a fitted part on a body; offsets scale with the body's own reference distances."""
    data = _base()
    index = data[f"{part}_index"]
    source = np.stack((base[:, 0], base[:, 2], -base[:, 1]), 1) * 10
    refs = data[f"{part}_refs"].astype(int)
    scale = [abs(source[a, k] - source[b, k]) / data[f"{part}_dims"][k] for k, (a, b) in enumerate(refs)]
    points = np.einsum("nk,nkd->nd", data[f"{part}_weight"], source[index]) + data[f"{part}_offset"] * scale
    return np.stack((points[:, 0], -points[:, 2], points[:, 1]), 1) * .1


def _fibres(lines: np.ndarray, radius: np.ndarray) -> np.ndarray:
    """Triangular tubes round polylines (n, k, 3) with per-point radii (n, k), as points in ring order."""
    tangent = np.gradient(lines, axis=1)
    tangent /= np.linalg.norm(tangent, axis=2, keepdims=True) + 1e-12
    side = np.cross(tangent, np.array([.31, .52, .79]))
    side /= np.linalg.norm(side, axis=2, keepdims=True) + 1e-12
    other = np.cross(tangent, side)
    rings = [lines + radius[..., None] * (cos(a) * side + sin(a) * other) for a in (0, tau / 3, 2 * tau / 3)]
    return np.stack(rings, 2).reshape(-1, 3)


def _fibre_faces(count: int, length: int) -> np.ndarray:
    ring = np.arange(count * length * 3).reshape(count, length, 3)
    a, b = ring[:, :-1], ring[:, 1:]
    quads = [np.stack((a[..., k], a[..., (k + 1) % 3], b[..., (k + 1) % 3], b[..., k]), -1) for k in range(3)]
    return np.concatenate([q.reshape(-1, 4) for q in quads])


# Materials ----------------------------------------------------------------------------------------------------------

class _Nodes:
    """Short helpers for building one node tree."""

    def __init__(self, name: str) -> None:
        self.material = bpy.data.materials.new(name)
        tree = self.material.node_tree
        assert tree is not None
        self.tree = tree
        self.out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
        self.bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")

    def add(self, kind: str, inputs: dict | None = None, **settings: object) -> bpy.types.Node:
        node = self.tree.nodes.new(f"ShaderNode{kind}")
        for key, value in settings.items():
            setattr(node, key, value)
        for key, value in (inputs or {}).items():
            self.set(node.inputs[key], value)
        return node

    def set(self, socket: bpy.types.NodeSocket, value: object) -> None:
        if isinstance(value, bpy.types.Node):
            value = next(s for s in value.outputs if s.enabled)
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value  # type: ignore[attr-defined]

    def math(self, operation: str, *values: object) -> bpy.types.NodeSocket:
        node = self.add("Math", operation=operation)
        for socket, value in zip(node.inputs, values, strict=False):
            self.set(socket, value)
        return node.outputs[0]

    def ramp(self, value: object, low: float, high: float, a: float = 0., b: float = 1.) -> bpy.types.NodeSocket:
        node = self.add("MapRange", interpolation_type="SMOOTHSTEP",
                        inputs={"Value": value, "From Min": low, "From Max": high, "To Min": a, "To Max": b})
        return node.outputs[0]

    def mix(self, factor: object, a: object, b: object, blend: str = "MIX") -> bpy.types.NodeSocket:
        node = self.add("Mix", data_type="RGBA", blend_type=blend, clamp_factor=True)
        self.set(node.inputs[0], factor)
        self.set(node.inputs[6], a)
        self.set(node.inputs[7], b)
        return node.outputs[2]

    def noise(self, vector: object, scale: float, detail: float = 3, rough: float = .55) -> bpy.types.NodeSocket:
        node = self.add("TexNoise", inputs={"Vector": vector, "Scale": scale, "Detail": detail, "Roughness": rough})
        return node.outputs[0]

    def principled(self, **inputs: object) -> None:
        for key, value in inputs.items():
            self.set(self.bsdf.inputs[key.replace("_", " ")], value)


def _image(path: Path, colour: bool) -> bpy.types.Image:
    image = bpy.data.images.load(str(path), check_existing=True)
    if not colour:
        image.colorspace_settings.name = "Non-Color"
    return image


def _rgb(colour: Sequence[float]) -> tuple[float, float, float, float]:
    return colour[0], colour[1], colour[2], 1.


def skin_material(name: str, image: str, *, age: float = .5, tint: Sequence[float] = (1, 1, 1), tone: float = 1.,
                  sheen: float = .5, flush: float = .5, freckles: float = 0., wet: float = 0., shadow: float = 0.) -> bpy.types.Material:
    """Layered skin. `tint` multiplies the image, `flush` is blood colour, `sheen` oil, `wet` water and `shadow` the
    shaved beard, all 0..1."""
    n = _Nodes(name)
    rest = n.add("Attribute", attribute_name="rest_position").outputs["Vector"]
    colour = n.add("TexImage", image=_image(ASSETS / f"skin_{image}.jpg", True)).outputs["Color"]
    relief = n.add("TexImage", image=_image(ASSETS / f"relief_{image}.jpg", False)).outputs["Color"]
    region = n.add("SeparateColor", {"Color": n.add("TexImage", image=_image(ASSETS / "masks.jpg", False)).outputs["Color"]})
    lips, nails, ears = (region.outputs[k] for k in range(3))
    zone = n.add("SeparateXYZ", {"Vector": n.add("Attribute", attribute_name="zones").outputs["Vector"]})
    oil, blood, beard = (zone.outputs[k] for k in range(3))

    # Blood and melanin drift over centimetres; the images alone look evenly printed.
    broad = n.noise(rest, 21, 4)
    patch = n.noise(rest, 95, 3)
    fine = n.noise(rest, 780, 2)
    base = n.mix(1., colour, _rgb([c * tone for c in tint]), "MULTIPLY")
    red = n.mix(1., base, (1.10, .86, .82, 1), "MULTIPLY")
    base = n.mix(n.math("MULTIPLY", n.ramp(broad, .42, .68), .75 * flush), base, red)
    base = n.mix(n.math("MULTIPLY", n.ramp(patch, .5, .72), .22), base, n.mix(1., base, (.84, .80, .76, 1), "MULTIPLY"))
    base = n.mix(n.math("MULTIPLY", n.ramp(fine, .45, .75), .16), base, n.mix(1., base, (.80, .72, .66, 1), "MULTIPLY"))
    blotch = n.noise(rest, 270, 4, .65)
    base = n.mix(n.math("MULTIPLY", n.ramp(blotch, .46, .66), .24), base, n.mix(1., base, (.98, .84, .79, 1), "MULTIPLY"))
    blood = n.math("MULTIPLY", blood, n.math("ADD", .55, n.math("MULTIPLY", blotch, .9)))
    base = n.mix(n.math("MULTIPLY", blood, .34 + .56 * flush), base, n.mix(1., base, (1.05, .70, .64, 1), "MULTIPLY"))
    if shadow:
        # Cut hairs show as blue-grey points under the skin, denser on the lip and chin.
        cut = n.add("TexVoronoi", {"Vector": rest, "Scale": 1250.}, feature="F1").outputs["Distance"]
        cover = n.math("ADD", n.ramp(cut, .16, .46, .55, 0.), n.ramp(patch, .3, .7, .32, .52))
        cover = n.math("MULTIPLY", n.math("MULTIPLY", cover, beard), n.math("SUBTRACT", 1., lips))
        base = n.mix(n.math("MULTIPLY", cover, shadow), base, n.mix(1., base, (.46, .47, .53, 1), "MULTIPLY"))
    if freckles:
        spots = n.add("TexVoronoi", {"Vector": rest, "Scale": 330.}, feature="F1")
        size = n.math("MULTIPLY", n.noise(rest, 60, 2), .42)
        dots = n.math("MULTIPLY", n.math("LESS_THAN", spots.outputs["Distance"], size), .55 * freckles)
        base = n.mix(dots, base, n.mix(1., base, (.60, .40, .28, 1), "MULTIPLY"))
    base = n.mix(n.math("MULTIPLY", nails, .55), base, n.mix(1., base, (1.12, .98, .97, 1), "MULTIPLY"))
    base = n.mix(n.math("MULTIPLY", ears, .25 + .5 * flush), base, n.mix(1., base, (1.05, .74, .68, 1), "MULTIPLY"))
    n.principled(Base_Color=base)

    # Pores: small pits crossed by fine creases, on top of the photographed relief.
    pits = n.add("TexVoronoi", {"Vector": rest, "Scale": 1150., "Randomness": 1.}, feature="SMOOTH_F1")
    crease = n.add("TexVoronoi", {"Vector": rest, "Scale": 620.}, feature="DISTANCE_TO_EDGE")
    height = n.math("ADD", n.math("MULTIPLY", n.ramp(pits.outputs["Distance"], 0, .55), .55),
                    n.math("MULTIPLY", n.ramp(crease.outputs["Distance"], 0, .16), .35))
    height = n.math("MULTIPLY", height, n.math("SUBTRACT", 1., nails))
    # Lips carry upright creases instead of pores.
    fold = n.add("Mapping", {"Vector": rest, "Scale": (1., .35, .16)}).outputs[0]
    pleat = n.ramp(n.noise(fold, 620, 3, .6), .36, .62)
    height = n.mix(lips, height, n.math("MULTIPLY", pleat, 1.7))
    open_ = n.math("ADD", .42, n.math("MULTIPLY", n.math("MAXIMUM", oil, blood), .4))
    small = n.add("Bump", {"Strength": open_, "Distance": .00028, "Height": height})
    # Flesh is never quite even: shallow swells a few millimetres across break the highlights.
    swell = n.add("Bump", {"Strength": .6, "Distance": .0011, "Height": n.noise(rest, 175, 3), "Normal": small.outputs[0]})
    large = n.add("Bump", {"Strength": .72 + .28 * age, "Distance": .0017 + .0008 * age, "Height": relief, "Normal": swell.outputs[0]})
    n.principled(Normal=large.outputs[0])

    # Oil sits on the forehead and nose and unevenly elsewhere; lips are moist, nails smooth.
    rough = n.ramp(patch, .3, .75, .64 - .17 * sheen, .74 - .17 * sheen)
    rough = n.math("ADD", rough, n.math("MULTIPLY", n.math("SUBTRACT", blotch, .5), .30))
    rough = n.math("SUBTRACT", rough, n.math("MULTIPLY", oil, .10 + .16 * sheen))
    rough = n.math("SUBTRACT", rough, n.math("MULTIPLY", lips, .10))
    rough = n.math("MAXIMUM", n.math("SUBTRACT", rough, n.math("MULTIPLY", nails, .25)), .18)
    n.principled(Roughness=rough, IOR=1.42, Subsurface_Weight=1., Subsurface_Radius=(.0036, .00135, .00068),
                 Subsurface_Scale=.48, Specular_IOR_Level=.45)
    n.bsdf.subsurface_method = "RANDOM_WALK_SKIN"
    moist = n.math("MULTIPLY", lips, n.ramp(n.noise(rest, 420, 3), .35, .65, .10, .42))
    n.principled(Coat_Weight=moist, Coat_Roughness=.20, Coat_IOR=1.38)
    if wet:
        beads = n.ramp(n.noise(rest, 260, 4), .45, .62)
        n.principled(Coat_Weight=n.math("MAXIMUM", moist, n.math("MULTIPLY", n.math("ADD", n.math("MULTIPLY", beads, .5), .5), wet)),
                     Coat_Roughness=.08, Coat_IOR=1.33)
    return n.material


IRIS = {"brown": ((.095, .038, .013), (.026, .011, .005)), "hazel": ((.130, .070, .022), (.036, .034, .017)),
        "green": ((.105, .088, .035), (.042, .066, .040)), "blue": ((.105, .122, .118), (.036, .070, .110)),
        "grey": ((.110, .112, .100), (.058, .074, .086)), "dark": ((.040, .018, .009), (.014, .007, .004))}


def _eye_material(name: str, iris: str, age: float) -> bpy.types.Material:
    """Sclera, limbus, iris and pupil in one shader, from eye-space coordinates in iris radii."""
    n = _Nodes(name)
    where = n.add("Attribute", attribute_name="eye_space").outputs["Vector"]
    split = n.add("SeparateXYZ", {"Vector": where})
    x, y = split.outputs[0], split.outputs[1]
    radius = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", x, x), n.math("MULTIPLY", y, y)))
    unit = n.math("MAXIMUM", radius, .001)
    spoke = n.add("CombineXYZ", {"X": n.math("DIVIDE", x, unit), "Y": n.math("DIVIDE", y, unit), "Z": n.math("MULTIPLY", radius, .16)}).outputs[0]
    # Sampling noise on the unit circle stretches it into radial fibres.
    fibres = n.noise(spoke, 17, 4, .62)
    coarse = n.noise(spoke, 5, 2)
    inner, outer = IRIS[iris]
    warp = n.math("ADD", radius, n.math("MULTIPLY", n.math("SUBTRACT", coarse, .5), .32))
    tone = n.mix(n.ramp(warp, .42, .70), _rgb(inner), _rgb(outer))
    tone = n.mix(n.ramp(fibres, .40, .66), n.mix(1., tone, (.42, .42, .42, 1), "MULTIPLY"), n.mix(1., tone, (1.75, 1.7, 1.6, 1), "MULTIPLY"))
    tone = n.mix(n.ramp(radius, .78, 1.), tone, n.mix(1., tone, (.22, .22, .25, 1), "MULTIPLY"))
    veins = n.noise(where, 1.9, 5, .62)
    thread = n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", veins, .5)), 0, .030, 1, 0)
    corner = n.ramp(n.math("ABSOLUTE", x), 1.05, 2.3)
    # Measured whites reflect about half the light. Brighter ones glare out of a shaded face.
    white = n.mix(n.math("MULTIPLY", corner, .55), (.56, .525, .48 - .04 * age, 1), (.50, .34, .28, 1))
    white = n.mix(n.math("MULTIPLY", n.math("MULTIPLY", thread, corner), .55), white, (.45, .11, .08, 1))
    limbus = n.ramp(radius, .93, 1.13)
    colour = n.mix(limbus, tone, white)
    n.principled(Base_Color=colour, Roughness=n.ramp(limbus, 0, 1, .55, .30), Subsurface_Weight=n.math("MULTIPLY", limbus, .7),
                 Subsurface_Radius=(.0022, .0011, .0008), Subsurface_Scale=1., Coat_Weight=limbus, Coat_Roughness=.02, Coat_IOR=1.34)
    wobble = n.add("Bump", {"Strength": .08, "Distance": .0002, "Height": n.noise(where, 7, 3)})
    n.principled(Coat_Normal=wobble.outputs[0])
    return n.material


def _clear_material(name: str, ior: float) -> bpy.types.Material:
    """Clear refracting shell that lets light through to what lies behind it."""
    n = _Nodes(name)
    # A hair of roughness lets lamps be sampled, so the sun leaves its small highlight.
    glass = n.add("BsdfGlass", {"IOR": ior, "Roughness": .045})
    clear = n.add("BsdfTransparent")
    path = n.add("LightPath")
    mixed = n.add("MixShader")
    n.set(mixed.inputs[0], n.math("MAXIMUM", path.outputs["Is Shadow Ray"], path.outputs["Is Diffuse Ray"]))
    n.set(mixed.inputs[1], glass.outputs[0])
    n.set(mixed.inputs[2], clear.outputs[0])
    n.set(n.out.inputs["Surface"], mixed.outputs[0])
    return n.material


def _mouth_material(name: str, kind: str, age: float) -> bpy.types.Material:
    n = _Nodes(name)
    rest = n.add("TexCoord").outputs["Object"]
    drift = n.noise(rest, 260, 3)
    if kind == "teeth":
        image = n.add("Attribute", attribute_name="gum").outputs["Fac"]
        tooth = n.mix(drift, (.72, .66, .54 - .10 * age, 1), (.83, .78, .68 - .10 * age, 1))
        gum = n.mix(drift, (.42, .13, .12, 1), (.52, .20, .18, 1))
        n.principled(Base_Color=n.mix(image, tooth, gum), Roughness=n.ramp(image, 0, 1, .20, .32), Subsurface_Weight=.6,
                     Subsurface_Radius=(.0018, .0011, .0007), Subsurface_Scale=1., Coat_Weight=.6, Coat_Roughness=.06)
    else:
        n.principled(Base_Color=n.mix(drift, (.36, .11, .10, 1), (.50, .19, .17, 1)), Roughness=.38, Subsurface_Weight=.8,
                     Subsurface_Radius=(.003, .001, .0007), Subsurface_Scale=1., Coat_Weight=.5, Coat_Roughness=.12)
        n.principled(Normal=n.add("Bump", {"Strength": .4, "Distance": .0006, "Height": n.noise(rest, 900, 2)}).outputs[0])
    return n.material


def _hair_material(name: str, colour: Sequence[float]) -> bpy.types.Material:
    """Hair of one colour whose strands differ in lightness, as single hairs do."""
    n = _Nodes(name)
    strand = n.add("NewGeometry").outputs["Random Per Island"]
    n.principled(Base_Color=n.mix(strand, _rgb([c * .6 for c in colour]), _rgb([c * 1.7 for c in colour])), Roughness=.42, IOR=1.55, Specular_IOR_Level=.5)
    return n.material


# Eyeball ------------------------------------------------------------------------------------------------------------

def _ball(radius: float, iris: float, pupil: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Profile rings (across, forward) of the eyeball and then of the cornea, with the ring where the cornea starts."""
    edge = asin(iris / radius)
    plane = radius * cos(edge) - .0004
    inner = [(0., plane - .0020), (pupil * .7, plane - .0020), (pupil * .97, plane - .0012), (pupil, plane - .00025)]
    disc = [(pupil + (iris * .985 - pupil) * k, plane - .00025 * (1 - k) + .0002 * sin(pi * k)) for k in (.08, .25, .45, .65, .85, 1)]
    wall = [(radius * sin(a), radius * cos(a)) for a in np.linspace(edge + .012, pi * .62, 26)]
    lens = iris * 1.075
    rim = asin(lens / radius)
    sag = radius * (1 - cos(rim)) + .00085
    curve = (lens * lens + sag * sag) / (2 * sag)
    top = radius * cos(rim) + sag
    dome = [(curve * sin(a), top - curve * (1 - cos(a))) for a in np.linspace(0, asin(lens / curve), 14)]
    # A short skirt tucks the shell under the white so no edge catches light.
    skirt = [(radius * sin(rim + .03) * .999, radius * cos(rim + .03) - .00004)]
    ball = np.array([*inner, *disc, *wall])
    return ball, np.array([*dome, *skirt]), np.array([lens]), len(ball)


def _revolve(profile: np.ndarray, sides: int) -> tuple[np.ndarray, np.ndarray]:
    """Points and quads of a profile turned about -Y, with the first ring collapsed to a point."""
    angle = np.arange(sides) * tau / sides
    points = np.stack((profile[:, :1] * np.cos(angle), np.repeat(-profile[:, 1:], sides, 1), profile[:, :1] * np.sin(angle)), -1)
    ring = np.arange(len(profile) * sides).reshape(-1, sides)
    a, b = ring[:-1], ring[1:]
    faces = np.stack((a, b, np.roll(b, -1, 1), np.roll(a, -1, 1)), -1).reshape(-1, 4)
    return points.reshape(-1, 3), faces


# Rotation helpers ---------------------------------------------------------------------------------------------------

def _v(value: Triple) -> Vector:
    return Vector(tuple(value)[:3])


def _frame(first: Vector, second: Vector) -> Matrix:
    """Orthonormal frame whose X is `first` and whose Y is `second` made square to it."""
    x = first.normalized()
    y = second - x * second.dot(x)
    if y.length < 1e-6:
        y = x.orthogonal()
    y.normalize()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


def _about(axis: Vector, angle: float, pivot: Vector) -> Matrix:
    return Matrix.Translation(pivot) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-pivot)


def _twist_split(rotation: Matrix, axis: Vector) -> tuple[Matrix, float]:
    """Split a rotation into a swing after a twist about `axis`; returns the swing and the twist angle."""
    quaternion = rotation.to_quaternion()
    along = Vector((quaternion.x, quaternion.y, quaternion.z)).dot(axis)
    angle = 2 * atan2(along, quaternion.w)
    angle = (angle + pi) % tau - pi
    return rotation @ Matrix.Rotation(-angle, 3, axis), angle


class Step(NamedTuple):
    """One footfall: the side, when the foot leaves and lands in seconds, where the ankle lands, and its heading."""

    side: str
    off: float
    on: float
    at: tuple[float, ...]
    heading: float


def stance(ground: Triple = (0, 0, 0), heading: float = 0., width: float = .17, toes: float = .12) -> dict[str, tuple]:
    """Both feet side by side as stand() leaves them, as a start for steps()."""
    turn = Matrix.Rotation(heading, 3, "Z")
    return {side: (tuple(_v(ground) + turn @ Vector((sign * width / 2, 0, 0))), heading + sign * toes) for side, sign in (("L", 1), ("R", -1))}


def march(path: Callable[[float], Sequence[float]], start: float, distance: float, *, count: int | None = None, beat: float = .54,
          first: str = "R", width: float = .10, step: float = .70, seconds: float | None = None) -> list[Step]:
    """Steps along a path from stand() to stand(). path(d) -> (x, y, heading); the heading may differ from the
    direction of travel, which gives backward and side steps. `beat` is seconds a step, or give `seconds` for the
    whole walk. `count` includes the last step, which closes the feet."""
    count = max(1, count - 1 if count else round(distance / step))
    beat = seconds / (count + .78) if seconds else beat
    out = []
    for i in range(count + 1):
        side = first if i % 2 == 0 else ("L" if first == "R" else "R")
        x, y, *z, heading = path(min(distance, (i + 1) * distance / count))
        sign = 1 if side == "L" else -1
        wide = (width if i < count - 1 else .17) / 2 * sign
        off = start + i * beat
        out.append(Step(side, off, off + beat * .78, (x + cos(heading) * wide, y + sin(heading) * wide, *z), heading + .12 * sign))
    return out


def pivot(ground: Triple, start: float, before: float, after: float, *, count: int = 3, beat: float = .27, width: float = .17) -> list[Step]:
    """Quick steps that turn on the spot from one heading to another, the inside foot opening first."""
    turn = (after - before + pi) % tau - pi
    side = "L" if turn > 0 else "R"
    out = []
    for i in range(count):
        heading, sign = before + turn * min(1., (i + 1) / (count - 1) if count > 1 else 1.), 1 if side == "L" else -1
        spot = _v(ground) + Matrix.Rotation(heading, 3, "Z") @ Vector((width / 2 * sign, 0, 0))
        out.append(Step(side, start + i * beat, start + (i + .8) * beat, tuple(spot), heading + .12 * sign))
        side = "R" if side == "L" else "L"
    return out


def settled(plan: Sequence[Step], start: dict[str, tuple]) -> dict[str, tuple]:
    """Where the feet are after a plan, to chain another one."""
    out = dict(start)
    for row in sorted(plan, key=lambda s: s.on):
        out[row.side] = row.at, row.heading
    return out


def _hip_track(plan: Sequence[Step], start: dict[str, tuple], t: float) -> tuple[Vector, float]:
    """Ground point and heading of the hips: between the feet, moving evenly through steps, at rest in pauses."""
    feet = {side: (_v((*spot[0], 0.)[:3]), spot[1]) for side, spot in start.items()}
    angle = feet["L"][1] + ((feet["R"][1] - feet["L"][1] + pi) % tau - pi) / 2
    keys: list[tuple[float, Vector, float, bool]] = []

    def add(time: float, still: bool) -> None:
        nonlocal angle
        mean = feet["L"][1] + ((feet["R"][1] - feet["L"][1] + pi) % tau - pi) / 2
        angle += (mean - angle + pi) % tau - pi
        keys.append((time, (feet["L"][0] + feet["R"][0]) / 2, angle, still))

    if not plan:
        add(0., True)
        return keys[0][1], keys[0][2]
    add(plan[0].off - .16, True)
    for i, row in enumerate(plan):
        feet[row.side] = _v((*row.at, 0.)[:3]), row.heading
        following = plan[i + 1].off if i + 1 < len(plan) else None
        if following is not None and following - row.on < .45:
            add((row.on + max(following, row.on)) / 2, False)
        else:
            add(row.on + .22, True)
            if following is not None:
                add(following - .12, True)
    if t <= keys[0][0]:
        return keys[0][1], keys[0][2]
    for i in range(len(keys) - 1):
        (a, p, h, still_a), (b, q, g, still_b) = keys[i], keys[i + 1]
        if t < b:
            def slope(j: int) -> tuple[Vector, float]:
                before, after = keys[j - 1], keys[j + 1]
                span = after[0] - before[0]
                return (after[1] - before[1]) / span, (after[2] - before[2]) / span
            (m, c) = (Vector(), 0.) if still_a else slope(i)
            (n, d) = (Vector(), 0.) if still_b else slope(i + 1)
            u, w = (t - a) / (b - a), b - a
            h0, h1, h2, h3 = 2 * u ** 3 - 3 * u * u + 1, u ** 3 - 2 * u * u + u, 3 * u * u - 2 * u ** 3, u ** 3 - u * u
            return p * h0 + m * w * h1 + q * h2 + n * w * h3, h * h0 + c * w * h1 + g * h2 + d * w * h3
    return keys[-1][1], keys[-1][2]


class Person:
    """One figure. Build it with person(); see the module docstring for the calls."""

    def __init__(self, name: str, base: np.ndarray, sex: str, collection: bpy.types.Collection, label: str) -> None:
        self.name, self.sex, self.base, self.collection = name, sex, base, collection
        self.label = label
        self.height = float(base[:BODY, 2].max())
        self.hooks: list[Callable[[], None]] = []
        self.parts: dict[str, bpy.types.Object] = {}
        self.sole = 0.
        self.ball, self.lids = .0165, 0.  # radius of the eyeball, and how far the upper lid is raised at rest
        # Nobody's resting face is even: lids hang over the top of the iris and one corner of the mouth sits higher.
        dice = np.random.default_rng(sum(map(ord, name)) * 7).random(8)
        self.neutral = {"eyeBlinkLeft": .04 + .06 * dice[0], "eyeBlinkRight": .04 + .06 * dice[1], "browInnerUp": .24 + .12 * dice[2],
                        "browOuterUpLeft": .14 + .16 * dice[3], "browOuterUpRight": .14 + .16 * dice[4], "mouthSmileLeft": .06 + .10 * dice[5],
                        "mouthSmileRight": .06 + .10 * dice[6], "jawOpen": .010 + .014 * dice[7], "mouthShrugLower": .05}
        data = _base()
        self.order = [str(n) for n in data["bones"]]
        self.parent = {n: (self.order[p] if p >= 0 else None) for n, p in zip(self.order, data["parents"], strict=True)}
        ends = {}
        for bone, (head, tail) in zip(self.order, data["joints"], strict=True):
            ends[bone] = [Vector(base[idx[idx >= 0]].mean(0).tolist()) for idx in (head, tail)]
        self.head = {bone: end[0] for bone, end in ends.items()}
        self.tail = {bone: end[1] for bone, end in ends.items()}
        self.hip = (self.head["upperleg01.L"] + self.head["upperleg01.R"]) / 2
        self.rig = self._build_rig(data["rolls"])
        self.body: bpy.types.Object
        self._measure()
        self._cache: dict[tuple, tuple] = {}
        self.local: dict[str, Matrix] = {}
        self.posed: dict[str, Matrix] = {}
        self.world = Matrix()
        self.reset()

    # Construction ---------------------------------------------------------------------------------------------------

    def _build_rig(self, rolls: np.ndarray) -> bpy.types.Object:
        armature = bpy.data.armatures.new(f"{self.label} rig")
        rig = bpy.data.objects.new(f"{self.label} rig", armature)
        self.collection.objects.link(rig)
        layer = bpy.context.view_layer
        assert layer is not None
        layer.objects.active = rig
        rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        for bone, roll in zip(self.order, rolls, strict=True):
            edit = armature.edit_bones.new(bone)
            edit.head = self.head[bone]
            tail = self.tail[bone]
            edit.tail = tail if (tail - edit.head).length > 1e-4 else edit.head + Vector((0, 0, .01))
            edit.roll = float(roll)
            parent = self.parent[bone]
            if parent:
                edit.parent = armature.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        rig.select_set(False)
        rig.hide_render = True
        self.rest = {bone.name: bone.matrix_local.copy() for bone in armature.bones}
        self.rest_inverse = {name: matrix.inverted() for name, matrix in self.rest.items()}
        assert rig.pose is not None
        for bone in rig.pose.bones:
            bone.rotation_mode = "QUATERNION"
        return rig

    def _attach(self, obj: bpy.types.Object, groups: dict[str, Sequence[int]] | None = None) -> None:
        for bone, index in (groups or {}).items():
            obj.vertex_groups.new(name=bone).add(list(index), 1., "REPLACE")
        obj.parent = self.rig
        modifier = obj.modifiers.new("Armature", "ARMATURE")
        modifier.object = self.rig
        modifier.use_deform_preserve_volume = False

    def _measure(self) -> None:
        """Rest lengths and frames of the limbs and hands."""
        self.limb: dict[str, tuple] = {}
        self.hand_rest: dict[str, dict] = {}
        for side in "LR":
            for key, a, b, c in (("arm", "upperarm01", "lowerarm01", "wrist"), ("leg", "upperleg01", "lowerleg01", "foot")):
                p, q, r = (self.head[f"{bone}.{side}"] for bone in (a, b, c))
                upper, lower = q - p, r - q
                hinge = upper.cross(lower) if key == "arm" else LEFT
                self.limb[key + side] = (p, q, r, _frame(upper, hinge), _frame(lower, hinge), upper.length, lower.length)
            wrist = self.head[f"wrist.{side}"]
            knuckle = [self.head[f"finger{k}-1.{side}"] for k in range(2, 6)]
            fingers = (sum(knuckle, Vector()) / 4 - wrist).normalized()
            across = knuckle[0] - knuckle[3]
            normal = fingers.cross(across) * (1 if side == "L" else -1)
            normal = (normal - fingers * normal.dot(fingers)).normalized()
            thumb = self.head[f"finger1-2.{side}"]
            self.hand_rest[side] = {
                "frame": _frame(fingers, normal), "fingers": fingers, "normal": normal, "across": across.normalized(),
                "centre": wrist * .30 + sum(knuckle, Vector()) * .175 + normal * .012,
                "thumb_axis": (thumb - self.head[f"finger1-1.{side}"]).cross(normal - across.normalized() * .55).normalized(),
            }
        self.stature = self.hip.z

    def remove(self) -> None:
        """Delete the person and everything worn, after freeze() has kept what the take needs."""
        for obj in (*self.rig.children_recursive, self.rig):
            bpy.data.objects.remove(obj)

    # Requests -------------------------------------------------------------------------------------------------------

    def reset(self) -> None:
        """Forget every request. Call it first in pose()."""
        self._face: dict[str, float] = {}
        self._mix: tuple[float, Callable[[], None], Callable[[], None]] | None = None
        self._clear()

    def mix(self, k: float, first: Callable[[], None], second: Callable[[], None]) -> None:
        """Cross-fade two body poses, k 0..1. Each callable makes the body requests of one pose. Face, gaze and breath may stay outside.
        Planted feet hold still only where both poses plant them in the same place."""
        self._mix = max(0., min(1., k)), first, second

    def _clear(self) -> None:
        self._place = Matrix.Translation(self.hip)
        self._spine = Vector((0, 0, 0))
        self._neck = Vector((0, 0, 0))
        self._look: tuple[Vector, float, float] | None = None
        self._arms: dict[str, list[dict]] = {"L": [], "R": []}
        self._legs: dict[str, dict | None] = {"L": None, "R": None}
        self._hands: dict[str, list[tuple]] = {"L": [("relaxed", 1., None)], "R": [("relaxed", 1., None)]}
        self._shrug = {"L": 0., "R": 0.}
        self._breath = 0.
        self._settle: float | None = None
        self._prop: float | None = None
        self._extra: list[tuple[str, Matrix]] = []

    def turn(self, bone: str, rotation: Triple | Matrix) -> None:
        """Turn one bone on top of the solved pose, in rest rig axes: radians about X, Y and Z, or a matrix."""
        if not isinstance(rotation, Matrix):
            x, y, z = tuple(rotation)[:3]
            rotation = Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(x, 3, "X")
        self._extra.append((bone, rotation.to_3x3()))

    def place(self, hip: Triple, heading: float = 0., lean: float = 0., roll: float = 0., turn: float = 0.) -> None:
        """Put the hip centre at a point. `lean` tips the whole body forward, `roll` toward its own left."""
        self._place = (Matrix.Translation(_v(hip)) @ Matrix.Rotation(heading + turn, 4, "Z")
                       @ Matrix.Rotation(roll, 4, "Y") @ Matrix.Rotation(lean, 4, "X"))
        self._settle = None

    def placed(self) -> Vector:
        """The hip centre as the latest request put it."""
        return self._place.translation.copy()

    def stand(self, ground: Triple = (0, 0, 0), heading: float = 0., width: float = .17, shift: float = 0., soft: float = .004,
              toes: float = .12) -> None:
        """Stand on a ground point. `width` separates the ankles, `shift` moves weight to the own left (-1..1)."""
        at = _v(ground)
        turn = Matrix.Rotation(heading, 3, "Z")
        hip = at + turn @ Vector((shift * width * .33, 0, 0)) + UP * (self.stature - soft + self.sole)
        self.place(hip, heading, roll=-shift * .05)
        for side, sign in (("L", 1), ("R", -1)):
            self.foot(side, at + turn @ Vector((sign * width / 2, sign * shift * .02, 0)), heading + sign * toes)
        self._settle = self.stature - soft

    def sit(self, hip: Triple, heading: float = 0., floor: float = 0., reach: float = .40, width: float = .24, recline: float = 0.,
            slump: float = .12) -> None:
        """Sit with the hip centre at a point and both feet planted `reach` metres ahead of it."""
        at = _v(hip)
        self.place(at, heading, lean=-.10 - recline)
        self.spine(bend=slump)
        turn = Matrix.Rotation(heading, 3, "Z")
        for side, sign in (("L", 1), ("R", -1)):
            spot = at + turn @ Vector((sign * width / 2, -reach, 0))
            spot.z = floor
            knee = at + turn @ Vector((sign * width * .75, -2, .55))
            self.foot(side, spot, heading + sign * .12, knee=knee)

    def spine(self, bend: float = 0., side: float = 0., twist: float = 0.) -> None:
        self._spine += Vector((bend, side, twist))

    def neck(self, bend: float = 0., side: float = 0., twist: float = 0.) -> None:
        self._neck += Vector((bend, side, twist))

    def look(self, target: Triple, head: float = .6, eyes: float = 1.) -> None:
        """Turn toward a world point. `head` is the share the neck takes, the eyes do what is left.

        An eye turns 35 degrees to a side and 25 up or down at most, so the neck also takes what would strain it. With
        head=0 the neck only helps near those limits."""
        self._look = (_v(target), head, eyes)

    def arm(self, side: str, wrist: Triple, palm: Triple | None = None, fingers: Triple | None = None, elbow: Triple | None = None,
            blend: float = 1.) -> None:
        """Bring the wrist joint to a point. `elbow` is a point the elbow swings toward. `blend` mixes from hanging."""
        self._arms[side].append({"wrist": _v(wrist), "palm": palm and _v(palm), "fingers": fingers and _v(fingers),
                                 "elbow": elbow and _v(elbow), "blend": blend})

    def hang(self, side: str, swing: float = 0., out: float = .10, bend: float = .22) -> None:
        """Let the arm hang from the shoulder, `swing` radians forward. The latest call counts, so call it after a gait."""
        self._arms[side].insert(0, {"hang": (swing, out, bend)})

    def leg(self, side: str, flex: float = 0., out: float = 0., twist: float = 0., knee: float = 0., ankle: float = 0.) -> None:
        self._legs[side] = {"free": (flex, out, twist, knee, ankle)}

    def foot(self, side: str, at: Triple, heading: float | None = None, pitch: float = 0., knee: Triple | None = None,
             toe: float | None = None, up: Triple = (0, 0, 1)) -> None:
        """Plant a foot. pitch > 0 rolls up over the ball, pitch < 0 back over the heel. `up` is the normal of the
        surface under the sole, for boards, ramps and pedals."""
        self._legs[side] = {"at": _v(at), "heading": heading, "pitch": pitch, "knee": knee and _v(knee), "toe": toe, "up": _v(up)}

    def hand(self, side: str, name: str = "relaxed", amount: float = 1., spread: float = 0.) -> None:
        """Blend the fingers toward a named pose; later calls blend over earlier ones."""
        self._hands[side].append((name, amount, spread))

    def grip(self, side: str, point: Triple, axis: Triple, radius: float, palm: Triple | None = None, elbow: Triple | None = None,
             blend: float = 1., close: float = 1.) -> None:
        """Hold a bar of `radius` metres at a point. `axis` runs along it toward the thumb side and `palm` is the
        way the palm faces, by default from the shoulder toward the point."""
        rest = self.hand_rest[side]
        along = _v(axis).normalized()
        toward = _v(palm) if palm is not None else _v(point) - self._place @ (self.head[f"upperarm01.{side}"] - self.hip)
        # Solve the wrist frame whose knuckle line follows the bar and whose palm faces it.
        source = _frame(rest["across"], rest["normal"])
        goal = _frame(along, toward)
        turn = goal @ source.transposed()
        wrist = _v(point) - turn @ (rest["centre"] + rest["normal"] * radius - self.head[f"wrist.{side}"])
        self._arms[side].append({"wrist": wrist, "turn": turn, "elbow": elbow and _v(elbow), "blend": blend})
        self._hands[side].append((radius, close, None))

    def carry(self, side: str, radius: float = .013, swing: float = 0., out: float = .17, bend: float = .06) -> None:
        """Hang the arm nearly straight with the hand closed round a handle. The load follows held() after update().

        Called after walk(), run() or steps(), it keeps a third of their arm swing, as a heavy hand does."""
        gait = next((plan["hang"][0] for plan in self._arms[side] if "hang" in plan), 0.)
        self.hang(side, swing=swing + .33 * gait, out=out, bend=bend)
        self._hands[side].append((radius, 1., None))

    def shrug(self, amount: float, side: str = "LR") -> None:
        for s in side:
            self._shrug[s] += amount

    def face(self, **values: float) -> None:
        """Add expression amounts; see the module docstring for names."""
        for name, value in values.items():
            stem, sides = name, ("Left", "Right")
            if name.endswith(("_l", "_r")) and name[:-2] in FACE:
                stem, sides = name[:-2], ("Left",) if name.endswith("_l") else ("Right",)
            for shape, amount in FACE.get(stem, {name: 1.}).items():
                for target in ([shape[:-1] + s for s in sides] if shape.endswith("*") else [shape]):
                    if target not in _shape_table():
                        raise KeyError(f"No face shape {target}")
                    self._face[target] = self._face.get(target, 0.) + amount * value

    def say(self, text: str, t: float, start: float = 0., pace: float = 13., amount: float = .8) -> float:
        """Move the lips for a line of text from `start` at `pace` letters a second. Returns the end time."""
        sounds = _sounds(text)
        for i, (shape, length) in enumerate(sounds):
            begin = start + sum(n for _, n in sounds[:i]) / pace
            middle, half = begin + length / pace / 2, max(.075, length / pace * .8)
            weight = ease(1 - abs(t - middle) / half)
            if shape and weight > 0:
                self.face(**{shape: amount * weight})
                if shape in {"viseme_aa", "viseme_E", "viseme_O"}:
                    self.face(jawOpen=.12 * amount * weight)
        return start + sum(n for _, n in sounds) / pace

    def breathe(self, t: float, rate: float = .27, depth: float = 1.) -> None:
        """Quiet breathing: a shorter rise, a longer fall and a pause."""
        x = (t * rate) % 1
        self._breath += depth * (ease(x, 0, .38) - ease(x, .42, .9))

    # Gaits ----------------------------------------------------------------------------------------------------------

    def walk(self, distance: float, path: Callable[[float], Sequence[float]], *, step: float | None = None, width: float = .10,
             arms: float = 1., bounce: float = 1., lean: float = .03, start: float = 0.) -> None:
        """Walk so that the body has covered `distance` metres of a path. Each foot stays put while it bears weight.
        `step` is one step's length, `start` shifts the gait phase in cycles. Ease `distance` to start or stop."""
        self._gait(distance, path, step or .40 * self.height, width, arms, bounce, lean, start, False)

    def run(self, distance: float, path: Callable[[float], Sequence[float]], *, step: float | None = None, width: float = .07,
            arms: float = 1., bounce: float = 1., lean: float = .16, start: float = 0.) -> None:
        """Run along a path; the same arguments as walk()."""
        self._gait(distance, path, step or .66 * self.height, width, arms, bounce, lean, start, True)

    def _gait(self, distance: float, path: Callable[[float], Sequence[float]], step: float, width: float, arms: float,
              bounce: float, lean: float, start: float, running: bool) -> None:
        def spot(d: float) -> tuple[Vector, float]:
            row = tuple(path(d))
            return Vector((row[0], row[1], row[2] if len(row) > 3 else 0.)), row[-1]

        stance = .36 if running else .62
        lift = .20 if running else .035
        toe_off, strike = (.95, -.10) if running else (.80, -.32)
        cycle = distance / (2 * step) + start
        at, heading = spot(distance)
        swings = {}
        for side, offset, sign in (("L", 0., 1), ("R", .5, -1)):
            n = floor(cycle + offset)
            u = cycle + offset - n
            planted = (n - offset - start) * 2 * step + stance * step
            if u < stance:
                k, where, height = u / stance, planted, 0.
                if running:
                    pitch = strike * (1 - ease(k, 0, .22)) + toe_off * ease(k, .42, 1.)
                else:
                    pitch = strike * (1 - ease(k, 0, .16)) + toe_off * ease(k, .55, 1.) ** 1.25
            else:
                k = (u - stance) / (1 - stance)
                # The toe leaves from rest and clears the ground at once; the heel stops as it lands.
                where = planted + 2 * step * k * k * (3 - 2 * k)
                height = lift * sin(pi * k) ** (1 + .5 * k)
                pitch = toe_off * (1 - ease(k, 0, .62)) + strike * ease(k, .5, 1.) + (.55 * sin(pi * k) if running else 0.)
            ground, turn = spot(where)
            across = Vector((cos(turn), sin(turn), 0)) * sign * width / 2
            spread = ground + across + UP * height
            self.foot(side, spread, turn + sign * .10, pitch, knee=at + Vector((sin(heading), -cos(heading), .5)) * 3 + across * 1.6)
            swings[side] = cos(tau * (cycle + offset) - .55)
        beat = tau * cycle
        rise = self.stature + self.sole - (.045 if running else .030)
        rise += (.045 * bounce * cos(2 * beat - 2.6) if running else .016 * bounce * cos(2 * beat - 3.7))
        shift = .018 * sin(beat - .35)
        hip = at + Vector((cos(heading), sin(heading), 0)) * shift + UP * rise
        turn = .085 * cos(beat - .5) * (1.4 if running else 1.)
        self.place(hip, heading, lean=lean * .45, roll=.035 * sin(beat - .5), turn=-turn)
        self._settle = None if running else self.stature - .02
        self.spine(bend=lean * .55 + (.05 if running else 0.), twist=turn * 2.1, side=-.05 * sin(beat - .5))
        self.neck(twist=-turn * 1.1, bend=-lean * .8)
        for side in "LR":
            reach = -swings[side] * arms
            if running:
                self.hang(side, swing=.10 + .78 * reach, out=.16, bend=1.55 + .22 * reach)
                self.hand(side, "fist", .55)
            else:
                self.hang(side, swing=-.02 + .36 * reach, out=.09, bend=.24 + .22 * max(0., reach))

    def steps(self, t: float, plan: Sequence["Step"], stance: dict[str, tuple], *, arms: float = 1., lean: float = .02,
              lift: float = .035) -> None:
        """Follow timed footfalls: starts, stops, turns, side and backward steps. `stance` is where both feet are at
        first, from stance(). Hips, sway and arm swing follow from the feet. march() and pivot() write plans."""
        plan = sorted(plan, key=lambda s: s.off)
        feet: dict[str, tuple[Vector, float, float]] = {}
        push = Vector()
        for side in "LR":
            at, heading = _v(stance[side][0]), stance[side][1]
            pitch = 0.
            for row in (r for r in plan if r.side == side):
                goal = _v((*row.at, 0.)[:3])
                stride = (goal - at).dot(Vector((sin(row.heading), -cos(row.heading), 0)))
                a = max(-.5, min(1., stride / (.75 * self.height / 1.75)))
                end = heading + (row.heading - heading + pi) % tau - pi
                leave, arrive = (.74 * a, -.30 * a) if a > 0 else (.25 * a, -.95 * a)
                if t < row.off:
                    pitch += leave * ease(t, row.off - .24, row.off)
                    break
                if t < row.on:
                    k = (t - row.off) / (row.on - row.off)
                    glide = k * k * (3 - 2 * k)
                    away = (goal - at).length + .25 * abs(end - heading)
                    at = at.lerp(goal, glide) + UP * lift * min(1.6, .5 + 1.2 * away) * sin(pi * min(1., k * 1.05)) ** 1.4 * (k < .952)
                    heading += (end - heading) * glide
                    pitch = leave * (1 - ease(k, 0, .65)) + arrive * ease(k, .5, 1.)
                    other = "R" if side == "L" else "L"
                    push = Vector((1 if other == "L" else -1, 0, 0)) * sin(pi * k) * min(1., (row.on - row.off) / .45)
                    break
                at, heading = goal, end
                pitch = arrive * (1 - ease(t, row.on, row.on + .13))
            feet[side] = at, heading, pitch
        hip, facing_now = _hip_track(plan, stance, t)
        pace = (_hip_track(plan, stance, t + .04)[0] - _hip_track(plan, stance, t - .04)[0]).length / .08
        moving = ease(pace, .05, 1.1)
        lean *= moving
        body = Matrix.Rotation(facing_now, 3, "Z")
        ahead = body @ FRONT
        gap = (feet["L"][0] - feet["R"][0]).dot(ahead) / (.44 * self.height)
        gap = max(-1.2, min(1.2, gap))
        yaw = .085 * gap
        rise = self.stature - .004 - .016 * moving
        self.place(hip + body @ push * .026 + UP * (rise + self.sole), facing_now, lean=lean * .4, roll=-.03 * push.x, turn=-yaw)
        self._settle = rise
        self.spine(bend=lean * .6, twist=yaw * 2.1, side=.045 * push.x)
        self.neck(twist=-yaw * 1.1, bend=-lean * .8)
        for side, sign in (("L", 1), ("R", -1)):
            at, heading, pitch = feet[side]
            self.foot(side, at, heading, pitch)
            reach = -sign * gap * arms
            self.hang(side, swing=-.02 * moving + .36 * reach, bend=.22 + .22 * max(0., reach))

    def crouch(self, ground: Triple = (0, 0, 0), heading: float = 0., depth: float = 1., width: float = .22, toes: float = .22) -> None:
        """Bend the knees with both feet planted; depth 1 is a full squat on the balls of the feet."""
        at, turn = _v(ground), Matrix.Rotation(heading, 3, "Z")
        high = self.stature - .012
        drop = depth * .66 * self.stature
        back = .26 * sin(min(1., depth * 1.1) * pi * .72)
        self.place(at + turn @ Vector((0, back, high - drop + self.sole)), heading, lean=.42 * sin(pi * min(1., depth) * .62))
        self.spine(bend=.45 * depth)
        self.neck(bend=-.55 * depth)
        for side, sign in (("L", 1), ("R", -1)):
            spot = at + turn @ Vector((sign * width / 2, 0, 0))
            self.foot(side, spot, heading + sign * toes, pitch=.55 * ease(depth, .7, 1.), knee=spot + turn @ Vector((sign * .35, -2, .6)))

    def lie(self, at: Triple, heading: float = 0., up: bool = True, prop: bool = False) -> None:
        """Lie on a level surface with the hips over a point and the head toward `heading`: on the back, or face down
        with up=False. `prop` raises the chest on both forearms. Legs rest straight; override them with leg() or foot()."""
        skin = self.base[:BODY]
        sign = 1 if up else -1

        def depth(z: float, reach: float, wide: float) -> float:
            near = skin[(abs(skin[:, 2] - z) < reach) & (abs(skin[:, 0]) < wide)]
            return float((sign * (near[:, 1] - self.hip.y)).max())

        seat = depth(self.hip.z, .07, .16)
        chest_z = self.head["spine01"].z
        chest = depth(chest_z, .08, .16)
        tip = atan2(chest - seat, chest_z - self.hip.z)
        self.place(_v(at) + UP * seat, heading + (pi if up else 0.), lean=(-pi / 2 + tip) if up else (pi / 2 - tip))
        # The heel rests on the back; face down the pointed foot lies on its instep, about level with the shin.
        foot = depth(.05, .05, .3) if up else depth(self.hip.z * .30, .05, .3) + .02
        slope = atan2(seat - foot, self.hip.z)
        for side in "LR":
            self.leg(side, flex=tip - slope if up else slope - tip, out=.05, knee=.03, ankle=-.35 if up else -1.15)
        frame = Matrix.Rotation(heading, 3, "Z")
        if prop:
            self._prop = _v(at).z
            return
        for side, k in (("L", -1 if up else 1), ("R", 1 if up else -1)):
            spot = _v(at) + frame @ Vector((k * .30, -.02, .035))
            self.arm(side, spot, palm=(0, 0, -1), fingers=frame @ Vector((k * .12, 1, 0)), elbow=spot + frame @ Vector((k * .5, -.4, .1)))
        if not up:
            self.neck(bend=-.10, twist=1.15)

    def dive(self, k: float, ground: Triple, entry: Triple, height: float = .16) -> None:
        """A flat racing dive from a standing edge to an entry point: k 0 crouched, .3 leaving, 1 hands in the water."""
        start, end = _v(ground), _v(entry)
        course = Vector((end.x - start.x, end.y - start.y, 0))
        heading = facing(course.x, course.y)
        turn = Matrix.Rotation(heading, 3, "Z")
        wind, drive = ease(k, 0, .16), ease(k, .14, .32)
        leave = start + turn @ Vector((0, -.62, .72 * self.stature / .95))
        reach = .92 * self.height / 1.75
        finish = end - turn @ Vector((0, -reach, -.10))
        if k < .3:
            low = start + turn @ Vector((0, .05 - .22 * drive, .74 * self.stature - .12 * wind * (1 - drive)))
            hip = low.lerp(leave, drive)
            lean = .75 + .10 * wind + .45 * drive
            self.place(hip, heading, lean=lean)
            for side, sign in (("L", 1), ("R", -1)):
                spot = start + turn @ Vector((sign * .09, 0, 0))
                self.foot(side, spot, heading, pitch=.25 * wind + .75 * drive, knee=spot + turn @ Vector((sign * .1, -2, .5)))
        else:
            u = (k - .3) / .7
            hip = leave.lerp(finish, u) + UP * 4 * height * u * (1 - u)
            slope = atan2(finish.z - leave.z + 4 * height * (1 - 2 * u), (finish - leave).to_2d().length)
            lean = 1.30 + (pi / 2 - slope - 1.30) * ease(u, 0, .4)
            self.place(hip, heading, lean=lean)
            for side in "LR":
                self.leg(side, flex=.06 * (1 - u), knee=.05, ankle=-.95)
        self.spine(bend=.30 * (1 - drive) + .05)
        self.neck(bend=-.45 * (1 - drive) + .18 * ease(k, .4, .7))
        # Arms load behind the hips, then lead the flight over the head.
        axis = Matrix.Rotation(heading, 3, "Z") @ Matrix.Rotation(lean, 3, "X")
        sweep = -.6 - .5 * wind + 3.55 * ease(k, .16, .42)
        for side, sign in (("L", 1), ("R", -1)):
            top = hip + axis @ Vector((sign * (.17 - .10 * ease(k, .3, .45)), 0, .50 * self.height / 1.75))
            direction = axis @ Vector((0, -sin(sweep), -cos(sweep)))
            self.arm(side, top + direction * .55 * self.height / 1.75, palm=axis @ Vector((0, 1 if k > .3 else 0, 0)) + turn @ Vector((-sign * .4, 0, 0)),
                     fingers=direction, elbow=top + axis @ Vector((sign * .5, .3, .1)))
            self.hand(side, "flat", ease(k, .25, .4))

    def running_dive(self, age: float, takeoff: Triple, heading: float, *, speed: float = 4., distance: float = 2.8, drop: float = .8,
                     flight: float = .63, slope: float = .65) -> None:
        """Sprint to an edge, push off the left foot at age 0 and enter the water hands first `flight` seconds later,
        `distance` ahead of and `drop` below the edge, `slope` radians nose down, then glide on under water."""
        edge, ahead = _v(takeoff), Vector((sin(heading), -cos(heading), 0))
        stride = .66 * self.height
        # At the end of its stance the pushing foot stands .36 of a step behind the hips, toes on the edge.
        origin = edge + ahead * (.36 * stride - .16)

        def sprint() -> None:
            self.run(speed * min(age, .03), lambda d: (*(origin + ahead * d), heading), start=.36)

        def fly() -> None:
            u = max(0., min(1., age / flight))
            high = self.stature - .02
            begin = origin + UP * high
            axis = Vector((ahead.x * cos(slope), ahead.y * cos(slope), -sin(slope)))
            finish = edge + ahead * distance - UP * drop - axis * .97 * self.height / 1.75
            hip = begin.lerp(finish, u) + UP * .5 * 9.81 * flight * flight * u * (1 - u)
            lean = .30 + (pi / 2 + slope - .30) * (.25 * u + .75 * ease(u, .05, 1.))
            if age > flight:
                late = age - flight
                travelled = speed * .55 * (1 - 2.718281828 ** (-late * 1.1)) / 1.1
                level = ease(late, 0, .9)
                hip = finish + axis.lerp(ahead, .75 * level) * travelled
                lean = pi / 2 + slope * (1 - level)
            self.place(hip, heading, lean=lean)
            self.spine(bend=.22 * sin(pi * min(1., u * 1.1)) - .05)
            self.neck(bend=-.40 * (1 - ease(u, .3, .8)) + .16)
            trail, tuck = 1 - ease(u, .25, .80), 1 - ease(u, .12, .72)
            self.leg("L", flex=-.42 * trail + .10 * sin(pi * u), knee=.55 * sin(pi * min(1., u * 1.6)) * trail + .04, ankle=-.95)
            self.leg("R", flex=1.05 * tuck, knee=1.45 * tuck + .04, ankle=-.95 + .5 * tuck)
            frame = Matrix.Rotation(heading, 3, "Z") @ Matrix.Rotation(lean, 3, "X")
            raised = ease(u, .02, .62)
            for side, sign in (("L", 1), ("R", -1)):
                top = hip + frame @ Vector((sign * .17 * (1 - .75 * raised), 0, .50 * self.height / 1.75))
                angle = .55 + 2.62 * raised
                way = frame @ Vector((sign * .10 * (1 - raised), -sin(angle), -cos(angle)))
                self.arm(side, top + way * (.42 + .13 * raised) * self.height / 1.75, fingers=way, palm=frame @ Vector((-sign * (1 - raised), raised, 0)),
                         elbow=top + frame @ Vector((sign * .5, -.1, -.1 + .3 * raised)))
                self.hand(side, "flat", raised)

        self.mix(ease(age, -.02, .12), sprint, fly)

    def swim(self, t: float, hip: Triple, heading: float = 0., style: str = "crawl", rate: float = .8) -> None:
        """Swim at the surface; the hip is a point just under it. `rate` is strokes a second."""
        at, beat = _v(hip), tau * rate * t
        body = Matrix.Rotation(heading, 3, "Z")

        def near(side: str, forward: float, out: float, up: float) -> Vector:
            sign = 1 if side == "L" else -1
            return at + body @ Vector((sign * out, -forward, up)) * self.height / 1.75

        if style == "crawl":
            roll = .55 * sin(beat)
            self.place(at, heading, lean=pi / 2 - .06, roll=roll)
            for side, offset in (("L", 0.), ("R", pi)):
                a = beat + offset
                wrist = near(side, .62 + .62 * cos(a), .17 + .10 * max(0., sin(a)), -.10 + (.34 if sin(a) > 0 else .46) * sin(a))
                self.arm(side, wrist, palm=(0, 0, -1), fingers=body @ Vector((0, -1, -.4 + .8 * cos(a))),
                         elbow=near(side, .5, .55, .9 if sin(a) > 0 else .2))
                self.leg(side, flex=.05 + .15 * sin(3 * a), knee=.14 + .12 * cos(3 * a), ankle=-.75)
                self.hand(side, "flat")
            self.neck(bend=-.35, twist=.75 * max(0., sin(beat - .4)))
            return
        x = (rate * .6 * t) % 1
        if style == "breast":
            pull, tuck = ease(x, 0, .35) - ease(x, .45, .72), ease(x, .22, .5) - ease(x, .55, .78)
            self.place(at, heading, lean=pi / 2 - .22 - .38 * pull)
            for side in "LR":
                self.arm(side, near(side, .95 - .55 * pull, .09 + .42 * sin(pi * ease(x, 0, .45)), .02 - .16 * pull), palm=(0, 0, -1),
                         fingers=body @ Vector((0, -1, -.2)), elbow=near(side, .3, .8, .1))
                self.leg(side, flex=1.15 * tuck, out=.62 * tuck, twist=.3 * tuck, knee=2.0 * tuck, ankle=-.7 + 1.1 * tuck)
                self.hand(side, "flat")
            self.neck(bend=-.95 - .25 * pull)
            return
        self.place(at, heading, lean=.10 + .03 * sin(beat))
        for side, offset in (("L", 0.), ("R", pi)):
            a = .8 * beat + offset
            self.arm(side, near(side, .34 + .07 * sin(a), .46 + .15 * cos(.8 * beat), .26 + .04 * sin(2 * a)), palm=body @ Vector((0, -.4, -1)),
                     fingers=body @ Vector((.5 if side == "L" else -.5, -1, 0)), elbow=near(side, -.2, .8, .1))
            self.leg(side, flex=.75 + .35 * sin(a), out=.24, knee=1.0 + .55 * cos(a), ankle=-.35)
            self.hand(side, "flat", .8)

    # Solving --------------------------------------------------------------------------------------------------------

    def update(self) -> None:
        """Solve the recorded requests, write bones and face shapes, then run the hooks."""
        if self._mix:
            k, first, second = self._mix
            poses, faces = [], []
            shown, look, breath = dict(self._face), self._look, self._breath
            for request in (first, second):
                self._clear()
                self._face, self._look, self._breath = dict(shown), look, breath
                request()
                self._solve()
                poses.append((self.world, self.local))
                faces.append(self._face)
            self._blend(k, *poses)
            self._face = {key: faces[0].get(key, 0.) * (1 - k) + faces[1].get(key, 0.) * k for key in {*faces[0], *faces[1]}}
        else:
            self._solve()
        self._write()
        for hook in self.hooks:
            hook()

    def _blend(self, k: float, first: tuple[Matrix, dict[str, Matrix]], second: tuple[Matrix, dict[str, Matrix]]) -> None:
        def between(a: Matrix, b: Matrix, pivot: Vector) -> Matrix:
            turn = a.to_quaternion().slerp(b.to_quaternion(), k).to_matrix().to_4x4()
            return Matrix.Translation((a @ pivot).lerp(b @ pivot, k)) @ turn @ Matrix.Translation(-pivot)

        self.world = between(first[0], second[0], self.hip)
        same = Matrix()
        self.local = {bone: between(first[1].get(bone, same), second[1].get(bone, same), self.head[bone]) for bone in {*first[1], *second[1]}}

    def _solve(self) -> None:
        self.local = {}
        self.world = self._place @ Matrix.Translation(-self.hip)
        self._solve_torso()
        if self._settle is not None:
            self._settle_hips()
        inverse = self.world.inverted()
        for side in "LR":
            self._solve_leg(side, inverse)
            self._solve_arm(side, inverse)
            self._solve_hand(side)
        for bone, rotation in self._extra:
            self._turn(bone, rotation)
        self._solve_eyes(inverse)

    def _get(self, bone: str) -> Matrix:
        """Transform of a bone from rest rig space to posed rig space."""
        parent = self.parent[bone]
        above = self._get(parent) if parent else Matrix()
        return above @ self.local[bone] if bone in self.local else above

    def _turn(self, bone: str, rotation: Matrix, pivot: Vector | None = None) -> None:
        """Rotate a bone in rest rig axes, on top of earlier turns, about its head or another rest point."""
        pivot = pivot or self.head[bone]
        move = Matrix.Translation(pivot) @ rotation.to_4x4() @ Matrix.Translation(-pivot)
        self.local[bone] = move @ self.local[bone] if bone in self.local else move

    def _solve_torso(self) -> None:
        breath = self._breath
        for bone, share in zip(SPINE, SPINE_SHARE, strict=True):
            bend, side, twist = self._spine * share
            chest = -.016 * breath if bone in {"spine02", "spine01"} else 0.
            self._turn(bone, (Matrix.Rotation(twist, 3, "Z") @ Matrix.Rotation(side, 3, "Y") @ Matrix.Rotation(bend + chest, 3, "X")))
        if self._prop is not None:
            self._raise_chest(self._prop)
        neck = self._neck.copy()
        neck.x += .022 * breath - (.35 if self._prop is not None and not self._look else 0.)
        if self._look:
            target, amount, eyes = self._look
            eye = (self.head["eye.L"] + self.head["eye.R"]) / 2
            chest = self.world @ self._get("spine01")
            aim = (chest.inverted() @ target - eye).normalized()
            yaw, pitch = bearing(aim)
            strain = max(0., 1 - 2 * amount)
            side, tall = yaw * (1 - amount), pitch * (1 - amount)
            yaw = yaw * amount + eyes * (side - held_back(side, EYE_EASE_SIDE + (EYE_SIDE - EYE_EASE_SIDE) * strain))
            nod = pitch * amount + eyes * (tall - held_back(tall, EYE_EASE_TALL + (EYE_TALL - EYE_EASE_TALL) * strain))
            most = max(1.05, abs(pitch * amount))
            neck += Vector((-max(-most, min(most, nod)), 0, max(-1.25, min(1.25, yaw))))
        for bone, share in zip(NECK, NECK_SHARE, strict=True):
            bend, side, twist = neck * share
            self._turn(bone, Matrix.Rotation(twist, 3, "Z") @ Matrix.Rotation(side, 3, "Y") @ Matrix.Rotation(bend, 3, "X"))

    def _raise_chest(self, floor_z: float) -> None:
        """Arch the back until the shoulders stand one upper arm above the elbows."""
        goal = floor_z + .045 + self.limb["armL"][5] * .985
        low, high = 0., 1.7
        for _ in range(12):
            middle = (low + high) / 2
            for bone, share in zip(SPINE, (.30, .28, .22, .12, .08), strict=True):
                self.local[bone] = _about(LEFT, -middle * share, self.head[bone])
            height = (self.world @ self._get("spine01") @ self.head["upperarm01.L"]).z
            low, high = (middle, high) if height < goal else (low, middle)

    def _ankle(self, side: str) -> tuple[Vector, Matrix]:
        """World ankle point and foot rotation for a planted foot."""
        plan = self._legs[side]
        assert plan is not None
        ankle, heading, pitch = self.head[f"foot.{side}"], plan["heading"], plan["pitch"]
        if heading is None:
            heading = atan2(self._place[1][0], self._place[0][0])
        turn = UP.rotation_difference(plan["up"]).to_matrix() @ Matrix.Rotation(heading, 3, "Z")
        ball, heel = self.head[f"toe1-1.{side}"], self._heel(side)
        pivot = Vector((ankle.x, ball.y, 0)) if pitch > 0 else Vector((ankle.x, heel.y, 0))
        tilt = Matrix.Rotation(pitch, 3, "X")
        local = pivot + tilt @ (ankle - pivot) - Vector((ankle.x, ankle.y, 0))
        return plan["at"] + turn @ (UP * self.sole + local), turn @ tilt

    @cache  # noqa: B019  # people live as long as the render
    def _heel(self, side: str) -> Vector:
        near = self.base[:BODY]
        near = near[(near[:, 2] < .03) & ((near[:, 0] > 0) == (side == "L"))]
        return Vector(near[near[:, 1].argmax()].tolist())

    def _settle_hips(self) -> None:
        """Lower the hips just enough that both planted legs can reach, with a soft minimum so nothing snaps."""
        assert self._settle is not None
        limits = []
        for side in "LR":
            if not self._legs[side] or "at" not in (self._legs[side] or {}):
                continue
            ankle, _ = self._ankle(side)
            p, _, _, _, _, upper, lower = self.limb["leg" + side]
            joint = self.world @ p
            flat = hypot(joint.x - ankle.x, joint.y - ankle.y)
            limits.append(ankle.z + sqrt(max(.01, ((upper + lower) * .9975) ** 2 - flat * flat)) - joint.z)
        drop = -.012 * np.log(sum(np.exp(-limit / .012) for limit in [*limits, 0.])) if limits else 0.
        self.world = Matrix.Translation((0, 0, min(0., float(drop) + .0083 * (len(limits) > 1)))) @ self.world

    def _limb(self, key: str, joint: Vector, target: Vector, hint: Vector) -> tuple[Matrix, Matrix, Vector]:
        """Two-bone solve in rig space: rotations of the upper and lower segment, and where the end lands."""
        _, _, _, rest_upper, rest_lower, upper, lower = self.limb[key]
        span = target - joint
        reach = max(abs(upper - lower) + .02, min(span.length, (upper + lower) * .9985))
        along = span.normalized() if span.length > 1e-6 else DOWN.copy()
        side = hint - joint
        side -= along * side.dot(along)
        side = side.normalized() if side.length > 1e-5 else along.orthogonal().normalized()
        a = (upper * upper + reach * reach - lower * lower) / (2 * upper * reach)
        a = max(-1., min(1., a))
        middle = joint + along * upper * a + side * upper * sqrt(1 - a * a)
        end = joint + along * reach
        hinge = side.cross(along)
        first = _frame(middle - joint, hinge) @ rest_upper.transposed()
        second = _frame(end - middle, hinge) @ rest_lower.transposed()
        return first, second, end

    def _solve_leg(self, side: str, inverse: Matrix) -> None:
        plan = self._legs[side]
        sign = 1 if side == "L" else -1
        thigh, thigh2, shin, shin2, foot = (f"{b}.{side}" for b in ("upperleg01", "upperleg02", "lowerleg01", "lowerleg02", "foot"))
        p, q, _, _, _, _, _ = self.limb["leg" + side]
        axis = (q - p).normalized()
        if plan is None or "free" in plan:
            flex, out, twist, knee, ankle = plan["free"] if plan else (0., 0., 0., .05, 0.)
            self._turn(thigh, Matrix.Rotation(-sign * out, 3, "Y") @ Matrix.Rotation(-flex, 3, "X") @ Matrix.Rotation(sign * twist, 3, axis))
            self._turn(shin, Matrix.Rotation(knee, 3, "X"))
            self._turn(foot, Matrix.Rotation(-ankle, 3, "X"))
            return
        ankle, turn = self._ankle(side)
        above = self._get(self.parent[thigh] or "root")
        joint = above @ p
        target = inverse @ ankle
        rig = inverse.to_3x3()
        toward = rig @ turn @ Vector((sign * .10, -1, 0))
        hint = inverse @ plan["knee"] if plan["knee"] else joint + (target - joint) * .5 + toward * 2
        first, second, _ = self._limb("leg" + side, joint, target, hint)
        local = above.to_3x3().transposed() @ first
        swing, angle = _twist_split(local, axis)
        self._turn(thigh, swing @ Matrix.Rotation(angle * .55, 3, axis))
        self._turn(thigh2, Matrix.Rotation(angle * .45, 3, axis), p)
        self._turn(shin, first.transposed() @ second)
        local = second.transposed() @ (rig @ turn)
        along = (self.head[foot] - self.head[shin]).normalized()
        swing, angle = _twist_split(local, along)
        # `swing` acts after the twist, so the shank can take part of it without moving the ankle.
        self._turn(shin2, Matrix.Rotation(angle * .5, 3, along), self.head[shin])
        self._turn(foot, Matrix.Rotation(-angle * .5, 3, along) @ local)
        curl = plan["toe"] if plan["toe"] is not None else max(0., plan["pitch"]) * .92
        for k in range(1, 6):
            self._turn(f"toe{k}-1.{side}", Matrix.Rotation(-curl, 3, "X"))

    def _solve_arm(self, side: str, inverse: Matrix) -> None:
        sign = 1 if side == "L" else -1
        clavicle, shoulder, upper, upper2, fore, fore2, wrist = (
            f"{b}.{side}" for b in ("clavicle", "shoulder01", "upperarm01", "upperarm02", "lowerarm01", "lowerarm02", "wrist"))
        rest = self.hand_rest[side]
        p, q, r, _, _, length_upper, length_lower = self.limb["arm" + side]
        plans = [plan for plan in self._arms[side] if "wrist" in plan]
        if self._prop is not None and not plans:
            top = self.world @ self._get("spine01") @ self.head[f"upperarm01.{side}"]
            ahead = Vector((self.world[0][2], self.world[1][2], 0)).normalized()
            elbow = Vector((top.x, top.y, self._prop + .045)) + ahead * .03
            across = Vector((-ahead.y, ahead.x, 0)) * sign
            plans = [{"wrist": elbow + ahead * self.limb["arm" + side][6] * .97 - across * .10 - UP * .008, "elbow": elbow, "palm": DOWN.copy(),
                      "fingers": ahead - across * .25, "blend": 1.}]
        swing, out, bend = next((plan["hang"] for plan in self._arms[side] if "hang" in plan), (0., .10, .22))
        rig = inverse.to_3x3()

        # The hanging arm lives in the chest frame, so it follows the body.
        chest = self._get("spine01")
        joint = chest @ p
        frame = chest.to_3x3()
        gravity = frame.transposed() @ (rig @ DOWN)
        gravity = DOWN.lerp(gravity, .55 * ease(gravity.dot(DOWN), .45, .9)).normalized()
        turn_out = Matrix.Rotation(swing, 3, "X").inverted() @ Matrix.Rotation(-sign * out, 3, "Y")
        down = turn_out @ gravity
        front = turn_out @ FRONT
        elbow = down * length_upper
        lower_dir = (down * cos(bend) + front * sin(bend) - LEFT * sign * .10).normalized()
        goal = joint + frame @ (elbow + lower_dir * length_lower)
        hint = joint + frame @ (elbow - front * .30 + LEFT * sign * .10)
        fingers = (lower_dir + front * .05).normalized()
        turn = frame @ _frame(fingers, (-LEFT * sign + front * -.28)) @ rest["frame"].transposed()
        for plan in plans:
            k = plan["blend"]
            target = inverse @ plan["wrist"]
            aim = plan["elbow"]
            swivel = inverse @ aim if aim else joint + frame @ Vector((sign * .30, .16, -.42))
            line = (target - joint).normalized()
            if "turn" in plan:
                new = rig @ plan["turn"]
            elif plan["fingers"] or plan["palm"]:
                to = rig @ plan["fingers"] if plan["fingers"] else line
                face = rig @ plan["palm"] if plan["palm"] else frame @ (-LEFT * sign)
                if plan["fingers"]:
                    new = _frame(to, face) @ rest["frame"].transposed()
                else:
                    y = face.normalized()
                    x = (to - y * to.dot(y)).normalized()
                    new = _frame(x, y) @ rest["frame"].transposed()
            else:
                new = None
            if new is None:
                # Without a request the hand continues the forearm.
                _, second, _ = self._limb("arm" + side, joint, target, swivel)
                new = second
            goal = goal.lerp(target, k)
            hint = hint.lerp(swivel, k)
            turn = turn.to_quaternion().slerp(new.to_quaternion(), k).to_matrix()

        # The collar bone carries part of any raise above chest level and of a long reach.
        need = chest.inverted() @ goal - p
        raised = max(0., need.normalized().z + .15) if need.length > .05 else 0.
        far = max(0., need.length / (length_upper + length_lower) - .92) * 2.2
        lift = .34 * raised + self._shrug[side] * .30 + .02 * self._breath
        push = min(.30, far) * max(0., -need.normalized().y)
        self._turn(clavicle, Matrix.Rotation(-sign * lift * .6, 3, "Y") @ Matrix.Rotation(-sign * push * .6, 3, "Z"))
        self._turn(shoulder, Matrix.Rotation(-sign * lift * .4, 3, "Y") @ Matrix.Rotation(-sign * push * .4, 3, "Z"))
        above = self._get(shoulder)
        joint = above @ p
        first, second, _ = self._limb("arm" + side, joint, goal, hint)
        axis = (q - p).normalized()
        local = above.to_3x3().transposed() @ first
        swing_part, angle = _twist_split(local, axis)
        self._turn(upper, swing_part @ Matrix.Rotation(angle * .45, 3, axis))
        self._turn(upper2, Matrix.Rotation(angle * .55, 3, axis), p)
        self._turn(fore, first.transposed() @ second)
        axis = (r - q).normalized()
        local = second.transposed() @ turn
        _, angle = _twist_split(local, axis)
        # The forearm bones turn over each other, so the wrist itself takes little of the twist.
        self._turn(fore, Matrix.Rotation(0., 3, axis))
        self.local[fore] = self.local[fore] @ _about(axis, angle * .30, q)
        self._turn(fore2, Matrix.Rotation(angle * .42, 3, axis), q)
        self._turn(wrist, Matrix.Rotation(-angle * .72, 3, axis) @ local)

    def _wrap(self, side: str, radius: float) -> tuple[tuple[tuple[float, float, float], ...], tuple[float, float, float, float]]:
        """Joint angles in degrees that lay the fingers round a bar held against the palm."""
        rest = self.hand_rest[side]
        along, normal = rest["fingers"], rest["normal"]
        middle = rest["centre"] + normal * radius
        flesh = .0085
        fingers = []
        for k in range(2, 6):
            joints = [self.head[f"finger{k}-{j}.{side}"] for j in (1, 2, 3)] + [self.tail[f"finger{k}-3.{side}"]]
            here = Vector((0., 0.))
            centre = Vector(((middle - joints[0]).dot(along), (middle - joints[0]).dot(normal)))
            heading, angles = 0., []
            for j, limit in enumerate((95, 110, 75)):
                gap = centre - here
                distance = max(gap.length, radius + flesh + 1e-4)
                tangent = atan2(gap.y, gap.x) - asin((radius + flesh) / distance)
                bend = max(0., min(limit * pi / 180, tangent - heading))
                heading += bend
                angles.append(bend * 180 / pi)
                here += Vector((cos(heading), sin(heading))) * (joints[j + 1] - joints[j]).length
            fingers.append((angles[0], angles[1], angles[2]))
        # The thumb closes over the fingers on a thin bar and opens on a thick one.
        open_up = max(0., min(1., (radius - .010) / .035))
        thumb = (52 - 6 * open_up, 26 - 26 * open_up, 34 - 20 * open_up, 46 - 22 * open_up)
        # A thin bar lies in the closed fist, where the fingertips meet the palm before they meet the bar.
        thin = .8 * max(0., min(1., (.026 - radius) / .018))
        full = HANDS["fist"][0]
        fingers = [tuple(a + (b - a) * thin for a, b in zip(row, goal, strict=True)) for row, goal in zip(fingers, full, strict=True)]
        return tuple(fingers), thumb  # type: ignore[return-value]

    def _solve_hand(self, side: str) -> None:
        rest = self.hand_rest[side]
        fingers, thumb = HANDS["relaxed"]
        angles = np.array([v for row in fingers for v in row] + list(thumb), float)
        spread = 0.
        for name, amount, fan in self._hands[side]:
            if isinstance(name, str):
                goal = HANDS[name]
            else:
                key = (side, round(name, 5))
                goal = self._cache.setdefault(key, self._wrap(side, name))
            flat = np.array([v for row in goal[0] for v in row] + list(goal[1]), float)
            angles += (flat - angles) * amount
            spread += ((fan if fan is not None else (.6 if name == "open" else 0.)) - spread) * amount
        turn = np.radians(angles)
        normal, along = rest["normal"], rest["fingers"]
        for k in range(2, 6):
            for j in range(3):
                bone = f"finger{k}-{j + 1}.{side}"
                direction = (self.tail[bone] - self.head[bone]).normalized()
                axis = direction.cross(normal).normalized()
                rotation = Matrix.Rotation(float(turn[(k - 2) * 3 + j]), 3, axis)
                if not j and spread:
                    fan = (3.4 - k) * .16 * spread * (1 if side == "L" else -1)
                    rotation = Matrix.Rotation(fan, 3, normal) @ rotation
                self._turn(bone, rotation)
        oppose, base, middle, end = (float(v) for v in turn[12:])
        sign = 1 if side == "L" else -1
        axis = rest["thumb_axis"]
        self._turn(f"finger1-1.{side}", Matrix.Rotation(sign * oppose, 3, along) @ Matrix.Rotation(base, 3, axis))
        self._turn(f"finger1-2.{side}", Matrix.Rotation(middle, 3, axis))
        self._turn(f"finger1-3.{side}", Matrix.Rotation(end, 3, axis))

    def _solve_eyes(self, inverse: Matrix) -> None:
        for key in [key for key in self._face if key.startswith(("eyeLook", "lid"))]:
            del self._face[key]
        head = self._get("head")
        # The lids are made for a ball about a third larger than an eye. Turning it by the full angle would push the iris
        # into the corner, so it turns until the iris has moved as far as on an eye of 12 mm radius.
        share = .012 / self.ball
        for side, name in (("L", "Left"), ("R", "Right")):
            bone, yaw, pitch = f"eye.{side}", 0., 0.
            if self._look and self._look[2]:
                target, _, amount = self._look
                aim = (head.inverted() @ (inverse @ target) - self.head[bone]).normalized()
                yaw, pitch = (angle * amount for angle in bearing(aim))
                reach = max(1., hypot(yaw / EYE_SIDE, pitch / EYE_TALL))
                yaw, pitch = yaw / reach, pitch / reach
            # At rest the iris touches the lower lid, 1.2 mm below the middle of the ball.
            drop = .0012 / self.ball
            self._turn(bone, Matrix.Rotation(asin(share * sin(yaw)), 3, "Z") @ Matrix.Rotation(drop - asin(share * sin(pitch)), 3, "X"))
            inward = yaw < 0 if side == "L" else yaw > 0
            self._face[f"eyeLook{'In' if inward else 'Out'}{name}"] = abs(yaw) / EYE_SIDE * .8
            up = max(0., pitch) / EYE_TALL
            self._face[f"eyeLookUp{name}"], self._face[f"eyeLookDown{name}"] = .5 * up, max(0., -pitch) / EYE_TALL * .8
            # The upper lid rises with the eye, unless it is closing. One already lowered has less way to close.
            blink = min(1., self._face.get(f"eyeBlink{name}", 0.))
            self._face[f"lidWide{name}"] = (self.lids + .72 * up) * (1 - blink)
            self._face[f"lidBlink{name}"] = .5 * min(0., pitch) * blink

    def _write(self) -> None:
        self.rig.matrix_world = self.world
        assert self.rig.pose is not None
        for bone in self.rig.pose.bones:
            name = bone.name
            if name in self.local:
                basis = self.rest_inverse[name] @ self.local[name] @ self.rest[name]
                turn = basis.to_quaternion()
                bone.rotation_quaternion = turn if turn.w >= 0 else -turn
                bone.location = basis.translation
            else:
                bone.rotation_quaternion = Quaternion()
                bone.location = (0, 0, 0)
        for obj in (self.body, *self.parts.values()):
            keys = obj.data.shape_keys
            if keys:
                for key in keys.key_blocks[1:]:
                    lid = self._face.get(key.name.replace("eye", "lid", 1), 0.) if key.name.startswith("eye") else 0.
                    key.value = max(0., min(1., self._face.get(key.name, 0.) + self.neutral.get(key.name, 0.) + lid))

    # Reading back ---------------------------------------------------------------------------------------------------

    def solve(self) -> None:
        """Place the body for the requests made so far, so a hand can be aimed at mouth() or point(). update() still follows.

        Ask for all that moves the body first, breathe() and shrug() included: after solve() they shift the head by a centimetre.
        """
        self._solve()

    def mouth(self) -> Matrix:
        """World frame between the lips: X to the own left, -Y out of the mouth, Z up the face."""
        frame = self.matrix("head")
        lips = (self.tail["oris05"] + self.tail["oris01"]) / 2
        return Matrix.Translation(frame @ lips) @ frame.to_3x3().to_4x4()

    def matrix(self, bone: str) -> Matrix:
        """World transform carrying rest rig points of a bone to where they are now."""
        return self.world @ self._get(bone)

    def point(self, bone: str, offset: Triple = (0, 0, 0)) -> Vector:
        """World position of a bone's head, moved by an offset in rest rig axes."""
        return self.matrix(bone) @ (self.head[bone] + _v(offset))

    def palm(self, side: str) -> Matrix:
        """World frame in the palm: X toward the fingers, Y out of the palm, Z across it, origin on the skin."""
        rest = self.hand_rest[side]
        turn = self.matrix(f"wrist.{side}")
        frame = (turn.to_3x3() @ rest["frame"]).to_4x4()
        frame.translation = turn @ rest["centre"]
        return frame

    def held(self, side: str, radius: float) -> Matrix:
        """World frame at the middle of a bar in the closed hand: Y along the bar toward the thumb, Z out of the palm."""
        rest = self.hand_rest[side]
        turn = self.matrix(f"wrist.{side}")
        across, normal = turn.to_3x3() @ rest["across"], turn.to_3x3() @ rest["normal"]
        frame = Matrix((across.cross(normal), across, normal)).transposed().to_4x4()
        frame.translation = turn @ (rest["centre"] + rest["normal"] * radius)
        return frame


_LETTERS = {"a": ("viseme_aa", 1.3), "e": ("viseme_E", 1.), "i": ("viseme_I", 1.), "o": ("viseme_O", 1.2), "u": ("viseme_U", 1.1),
            "p": ("viseme_PP", .8), "b": ("viseme_PP", .8), "m": ("viseme_PP", 1.), "f": ("viseme_FF", 1.), "v": ("viseme_FF", .8),
            "w": ("viseme_U", .8), "s": ("viseme_SS", 1.), "z": ("viseme_SS", 1.), "c": ("viseme_kk", .6), "k": ("viseme_kk", .7),
            "g": ("viseme_kk", .7), "q": ("viseme_kk", .7), "t": ("viseme_DD", .6), "d": ("viseme_DD", .6), "l": ("viseme_nn", .8),
            "n": ("viseme_nn", .8), "r": ("viseme_RR", .8), "j": ("viseme_CH", .9), "x": ("viseme_SS", .8), "y": ("viseme_I", .8),
            "h": ("", .4), " ": ("", .5), ",": ("", 2.5), ".": ("", 3.5)}


@cache
def _sounds(text: str) -> tuple[tuple[str, float], ...]:
    text = text.lower().replace("ch", "j").replace("sh", "j").replace("th", "d").replace("ä", "e").replace("ö", "o").replace("ü", "u")
    return tuple(_LETTERS[c] for c in text if c in _LETTERS)


def _lash_lines(base: np.ndarray, side: str, part: str, lengths: np.ndarray, seeds: np.ndarray) -> np.ndarray:
    strip = base[_base()[f"lash_{part}_{side}"]]
    count = len(seeds)
    column = np.linspace(.4, strip.shape[1] - 1.35, count) + (seeds[:, 0] - .5) * .12
    low = np.clip(column.astype(int), 0, strip.shape[1] - 2)
    t = (column - low)[:, None]
    root = strip[2, low] * (1 - t) + strip[2, low + 1] * t
    tip = strip[4, low] * (1 - t) + strip[4, low + 1] * t
    along = strip[2, low + 1] - strip[2, low]
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    out = tip - root
    out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9
    # Lashes fan toward the corners and curl away from the eye.
    fan = (column / (strip.shape[1] - 1) - .5)[:, None] * .9
    out = out + along * fan + along * (seeds[:, 1:2] - .5) * .25
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    front = np.array([0, -1., 0])
    curl = np.array([0, 0, 1. if part == "upper" else -1.])
    s = np.linspace(0, 1, 6)[None, :, None]
    size = (lengths * (.75 + .5 * seeds[:, 2]))[:, None, None]
    lead = (out * .55 + front * .75)[:, None]
    return root[:, None] + size * (lead * s + curl * (.55 if part == "upper" else .35) * s ** 2)


def _brow_lines(base: np.ndarray, style: str, count: int, length: float, seeds: np.ndarray) -> np.ndarray:
    data = _base()
    strip = _fit(base, f"brow_{style}")
    corner = data[f"brow_{style}_corner"][:count]
    root = np.einsum("nk,nkd->nd", data[f"brow_{style}_near"][:count], strip[corner])
    far = np.einsum("nk,nkd->nd", data[f"brow_{style}_far"][:count], strip[corner])
    direction = far - root
    direction /= np.linalg.norm(direction, axis=1, keepdims=True) + 1e-9
    # Hairs grow outward from the nose and slightly up near it.
    outward = np.sign(root[:, :1])
    direction *= np.sign(direction[:, :1] * outward + 1e-6)
    direction[:, 2] += .12 * (seeds[:, 0] - .35)
    front = np.array([0, -1., 0])
    s = np.linspace(0, 1, 5)[None, :, None]
    size = (length * (.6 + .6 * seeds[:, 1]))[:, None, None]
    lift = front * (.30 * s - .22 * s ** 2)
    return root[:, None] + front * -.0004 + size * (direction[:, None] * s + lift)


def person(name: str, *, label: str | None = None, collection: bpy.types.Collection | None = None, detail: int = 2, eyes: str | None = None,
           brow: str | None = None, hair: Sequence[float] | None = None, pupil: float = .0017, skin: str | None = None,
           far: bool = False, **surface: Any) -> Person:
    """Build one of the cast. `detail` is the render subdivision: 2 for close shots, 1 for full figures, 0 for far ones.

    `far` is for people under about 150 pixels tall. They move and dress like the others but have flat skin shading and no
    expressions, lashes or mouth.

    `eyes` is a key of IRIS, `brow` a style (soft, arch, straight, full, bushy), `hair` the linear brow colour and
    `pupil` its radius in metres (.0013 in hard sun, .0025 indoors). Other keywords go to skin_material(). Eyes, brows,
    hair, age, tint and tone (how light the skin is) have a default for each person, and men a light beard shadow.
    """
    info = cast()[name]
    base = _bodies()[name]
    data = _base()
    scene = bpy.context.scene
    assert scene is not None and scene.collection is not None
    collection = collection or scene.collection
    label = label or name
    who = Person(name, base, info["sex"], collection, label)
    # The male faces are modelled with the upper lid down at the pupil.
    who.lids = .30 if info["sex"] == "m" else .05
    age = float(surface.pop("age", info["age"]))
    surface.setdefault("tint", info["tint"])
    surface.setdefault("tone", info["tone"])
    surface.setdefault("shadow", .5 if info["sex"] == "m" else 0.)
    eyes, hair = eyes or info["eyes"], hair or info["hair"]
    table = {} if far else _shape_table()
    detail = 0 if far else detail

    body_faces = data["face_group"] == list(data["names"]).index("body")
    faces = data["faces"][body_faces]
    paint = _far_skin(skin or info["skin"], [c * surface["tone"] for c in surface["tint"]]) if far else skin_material(f"{label} skin", skin or info["skin"], age=age, **surface)
    body = _mesh(f"{label} body", base[:BODY], faces, [paint], collection)
    _uv(body, data["uv"][data["corners"][body_faces]])
    for bone in who.order:
        body.vertex_groups.new(name=bone)
    keep = data["weight_vertex"] < BODY
    for vertex, bone, value in zip(data["weight_vertex"][keep].tolist(), data["weight_bone"][keep].tolist(),
                                   data["weight_value"][keep].tolist(), strict=True):
        body.vertex_groups[bone].add((vertex,), value, "REPLACE")
    _shape_keys(body, base[:BODY], {key: base[:BODY] + delta[:BODY] for key, delta in table.items()})
    body.add_rest_position_attribute = True
    body.data.attributes.new("zones", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", (data["zones"] / np.float32(255)).ravel())
    who.body = body
    who._attach(body)
    if detail:
        smooth = body.modifiers.new("Subdivision", "SUBSURF")
        smooth.render_levels, smooth.levels = detail, min(1, detail)
        smooth.boundary_smooth = "PRESERVE_CORNERS"

    # Eyes: the ball radius comes from the lids' own helper sphere, the iris keeps its real size.
    ball_mat, clear = _eye_material(f"{label} eye", eyes, age), _clear_material(f"{label} cornea", 1.36)
    points, quads, index, space, groups, count = [], [], [], [], {}, 0
    for side, first in (("L", 14598), ("R", 14670)):
        cloud = base[first:first + 72].astype(float)
        solved = np.linalg.lstsq(np.c_[2 * cloud, np.ones(72)], (cloud ** 2).sum(1), rcond=None)[0]
        centre, radius = solved[:3], sqrt(solved[3] + (solved[:3] ** 2).sum())
        iris = .0061
        who.ball = radius
        ball, dome, _, _ = _ball(radius * .996, iris, pupil)
        begin = count
        for k, profile in enumerate((ball, dome)):
            p, f = _revolve(profile, 12 if far else 48)
            points.append(p + centre)
            quads.append(f + count)
            index.append(np.full(len(f), k))
            space.append(np.stack((p[:, 0], p[:, 2], p[:, 1]), 1) / iris)
            count += len(p)
        groups[f"eye.{side}"] = range(begin, count)
    eye = _mesh(f"{label} eyes", np.concatenate(points), np.concatenate(quads), [ball_mat, clear], collection, np.concatenate(index))
    layer = eye.data.attributes.new("eye_space", "FLOAT_VECTOR", "POINT")
    layer.data.foreach_set("vector", np.concatenate(space).astype(np.float32).ravel())
    who._attach(eye, groups)
    who.parts["eyes"] = eye
    if far:
        who.update()
        return who

    for part in ("teeth", "tongue"):
        spots = _fit(base, part)
        if part == "teeth":
            spots[:, 1] -= .0025  # the source model sets them too deep
        obj = _mesh(f"{label} {part}", spots, data[f"{part}_faces"], [_mouth_material(f"{label} {part}", part, age)], collection)
        _uv(obj, data[f"{part}_uv"][data[f"{part}_corners"]])
        weight, near = data[f"{part}_weight"], data[f"{part}_index"]
        moved = {key: spots + np.einsum("nk,nkd->nd", weight, delta[near]) for key, delta in table.items()}
        if part == "teeth":
            # A smile draws the lips back against the front teeth. The face shapes leave the lips where they are, so
            # the teeth come forward instead, or they would stay in the shade of the upper lip.
            near_middle = np.clip((.015 - np.abs(spots[:, 0])) / .008, 0, 1)
            front = near_middle * near_middle * (3 - 2 * near_middle)
            for key, amount in (("mouthSmile", .0006), ("mouthUpperUp", .0007)):
                for side in ("Left", "Right"):
                    moved[key + side][:, 1] -= amount * front
        _shape_keys(obj, spots, moved)
        who._attach(obj, {"head": range(len(spots))})
        who.parts[part] = obj

    rng = np.random.default_rng(sum(map(ord, name)))
    woman = info["sex"] == "f"
    fur = _hair_material(f"{label} brow hair", hair)
    lash_mat = _hair_material(f"{label} lash hair", [min(.05, c * .5) for c in hair])
    sets: list[tuple[Callable[[np.ndarray], np.ndarray], float]] = []
    for side in "lr":
        for part, number, length in (("upper", 105, .0092 if woman else .0078), ("lower", 62, .0052 if woman else .0046)):
            seeds = rng.random((number, 3))
            size = np.full(number, length)
            sets.append((lambda b, s=side, p=part, z=size, r=seeds: _lash_lines(b, s, p, z, r), .000055 if woman else .000045))
    lash = _strands(f"{label} lashes", sets, base, table, lash_mat, collection)
    style = brow or ("bushy" if info["age"] > .8 and not woman else "soft")
    number = min(len(data[f"brow_{style}_near"]), 1050 if woman else 1700)
    seeds = rng.random((number, 2))
    hairs = _strands(f"{label} brows", [(lambda b: _brow_lines(b, style, number, .0070 if woman else .0088, seeds), .000043 if woman else .000050)],
                     base, table, fur, collection)
    for key, obj in (("lashes", lash), ("brows", hairs)):
        who._attach(obj, {"head": range(len(obj.data.vertices))})
        who.parts[key] = obj
    who.update()
    return who


def _far_skin(image: str, tint: Sequence[float]) -> bpy.types.Material:
    name = f"far {image} {tuple(round(c, 3) for c in tint)}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    n = _Nodes(name)
    colour = n.add("TexImage", image=_image(ASSETS / f"skin_{image}.jpg", True)).outputs["Color"]
    # Without scattering the shaded side turns grey, so a little red goes back in.
    n.principled(Base_Color=n.mix(1., colour, _rgb([tint[0] * 1.04, tint[1] * .95, tint[2] * .92]), "MULTIPLY"), Roughness=.55, IOR=1.42)
    return n.material


def freeze(who: Person, label: str) -> bpy.types.Object:
    """One still mesh of the person and all they wear, as posed by the last update(). For setup() only.

    Pose at the world origin: that point becomes the figure's own. More objects made from its `.data` cost almost nothing, so
    a few people in a dozen poses fill a beach. Call who.remove() after the last one.
    """
    scene, layer = bpy.context.scene, bpy.context.view_layer
    assert scene is not None and scene.collection is not None and layer is not None
    layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    parts = []
    for obj in who.rig.children_recursive:
        if obj.type not in {"MESH", "CURVE", "CURVES"} or obj.hide_render:
            continue
        solved = obj.evaluated_get(graph)
        if isinstance(solved.data, bpy.types.Curves):
            mesh = _ribbons(solved.data, label)
        else:
            mesh = bpy.data.meshes.new_from_object(solved, preserve_all_data_layers=True, depsgraph=graph)
        mesh.transform(solved.matrix_world)
        parts.append(bpy.data.objects.new(label, mesh))
        scene.collection.objects.link(parts[-1])
    with bpy.context.temp_override(active_object=parts[0], selected_editable_objects=parts):
        bpy.ops.object.join()
    figure = parts[0]
    scene.collection.objects.unlink(figure)
    who.collection.objects.link(figure)
    return figure


def _ribbons(curves: bpy.types.Curves, label: str, most: int = 4000) -> bpy.types.Mesh:
    """Hair as flat strips that face away from the head. Past `most` hairs only every second, third and so on stays,
    widened to cover the same area."""
    starts = np.empty(len(curves.curves) + 1, np.int32)
    curves.curve_offset_data.foreach_get("value", starts)
    points, radius = np.empty(starts[-1] * 3, np.float32), np.empty(starts[-1], np.float32)
    curves.attributes["position"].data.foreach_get("vector", points)
    curves.attributes["radius"].data.foreach_get("value", radius)
    every = max(1, -(-len(curves.curves) // most))
    hair = np.repeat(np.arange(len(starts) - 1), np.diff(starts))
    keep = hair % every == 0
    points, radius, hair = points.reshape(-1, 3)[keep], radius[keep] * every, hair[keep]
    joined = hair[1:] == hair[:-1]
    step = np.diff(points, axis=0) * joined[:, None]
    tangent = np.zeros_like(points)
    tangent[:-1] += step
    tangent[1:] += step
    side = np.cross(tangent, points - points.mean(0))
    side *= radius[:, None] / (np.linalg.norm(side, axis=1, keepdims=True) + 1e-12)
    first = np.flatnonzero(joined) * 2
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(np.stack((points - side, points + side), 1).reshape(-1, 3).tolist(), [],
                     np.stack((first, first + 1, first + 3, first + 2), 1).tolist())
    for material in curves.materials:
        mesh.materials.append(_far_hair(material))
    return mesh


def _far_hair(source: bpy.types.Material) -> bpy.types.Material:
    """A plain surface in the colour of a hair material: the fibre shader needs curves, and strips are not."""
    fibre = next((n for n in source.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfHairPrincipled"), None)
    if fibre is None:
        return source
    name = f"far {source.name}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    # The wardrobe kit drives the pigment from a range whose low end is the colour of a hair that is not white.
    pigment = fibre.inputs["Melanin"]
    if pigment.is_linked and pigment.links[0].from_node.type == "MAP_RANGE":
        pigment = pigment.links[0].from_node.inputs["To Min"]
    redness, white = fibre.inputs["Melanin Redness"].default_value, float(source.get("white", 0.))
    amount = -log(max(1e-4, 1 - pigment.default_value))
    colour = []
    for dark, red in ((.506, .343), (.841, .733), (1.653, 1.924)):
        # Pigment to the colour a head of hair shows, as in the fibre shader (radial roughness .34).
        shown = exp(-5.84 * sqrt(amount * (dark * (1 - redness) + red * redness)))
        colour.append(shown * (1 - white) + .55 * white)
    n = _Nodes(name)
    n.principled(Base_Color=_rgb(colour), Roughness=.5, IOR=1.55)
    return n.material


def _strands(name: str, sets: list[tuple[Callable[[np.ndarray], np.ndarray], float]], base: np.ndarray, table: dict[str, np.ndarray],
             material: bpy.types.Material, collection: bpy.types.Collection) -> bpy.types.Object:
    """Hairs as thin tapered tubes that follow the face shapes."""
    def build(body: np.ndarray) -> np.ndarray:
        out = []
        for lines, radius in sets:
            line = lines(body)
            taper = 1 - .88 * np.linspace(0, 1, line.shape[1]) ** 1.4
            out.append(_fibres(line, np.broadcast_to(radius * taper, line.shape[:2])))
        return np.concatenate(out)

    faces, start = [], 0
    for lines, _ in sets:
        count, length = lines(base).shape[:2]
        faces.append(_fibre_faces(count, length) + start)
        start += count * length * 3
    points = build(base)
    obj = _mesh(name, points, np.concatenate(faces), [material], collection)
    strips = np.unique(np.concatenate([v.ravel() for k, v in _base().items() if k.startswith("lash_")]
                                      + [_base()[k].ravel() for k in _base() if k.startswith("brow_") and k.endswith("_index")]))
    _shape_keys(obj, points, {key: build(base + delta) for key, delta in table.items() if np.abs(delta[strips]).max() > 1e-5})
    return obj


__all__ = ["FACE", "HANDS", "IRIS", "Person", "Step", "blinks", "cast", "ease", "facing", "freeze", "march", "person", "pivot",
           "settled", "shapes", "skin_material", "stance", "sway"]
