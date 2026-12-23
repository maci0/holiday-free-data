"""Clothes, hair and headgear for the cast of `cinema_people`.

    from cinema_wardrobe import beard, dress, hair

    clothes = dress(person, "trench")            # an outfit, or a list of garment names
    dress(person, ["camp", "shorts"], colours={"camp": "#c8d8c0"}, fabrics={"camp": "linen"})
    dress(person, "office", tuck=True)           # shirt inside the waistband
    dress(person, "shorty", wet=.8)              # one garment by name; dark, shining wet cloth
    hair(person, "side_part", "dark")            # styles in wardrobe_hair.STYLES, colours in COLOURS
    hair(person, "side_part", "grey", under=.72) # only the hair that shows below a hat
    beard(person, "stubble", "dark")             # beard, goatee, moustache, stubble
    shoes(person, "lace", "#5a3018")             # lace, derby, boots, flats; sets person.sole
    hat(person, "fedora")                        # fedora, homburg, boater, straw, sunhat, cap, sport, captain, sweatband
    place = doff(hat(person, "captain"))         # a cap to take off: its origin moves to the band
    glasses(person, "wire")                      # round, wire, horn, and dark: sun, aviator
    headgear(person, "helmet_goggles")           # leather flying helmet, also "helmet"
    goggles(person)                              # for swimming; push=.05 wears them on the forehead
    gloves(person)                               # thin leather
    harness(person)                              # windsurfing seat harness, over "shorty" or shorts
    silk = scarf(person); silk.blow(seconds, wind=.8, direction=(-1, 0, 0))   # after person.update()

`person` needs `body`, `rig`, `base` and `hooks` as agreed with the people kit. Everything is modelled in the
rest pose, fitted to the body when the take is set up, and skinned to the rig, so call `dress` once in `setup`.

Folds: every garment carries shapes baked from cloth simulation for arms hanging, bent, forward, raised and
sideways, and for striding, sitting and squatting. `person.hooks` blends them from the joint angles of the
current pose, so a frame never depends on another frame. Call `person.update()` (or run the hooks) after posing.

Layers: name everything a person wears in one `dress` call, from the inside out. A top is lifted off the belt
and a shirt is held inside the garment over it, in every pose. Under a waistcoat goes "shirt" or "rolled", under
a jacket or coat "shirtfront" or "shirtfront_tie", which have no sleeves; a jacket adds the shirt cuffs itself.

Skin under cloth is hidden with a Mask modifier on the body. Cheap copies for people under about 150 pixels
tall: `dress(..., cheap=True)` and `hair(..., cheap=True)`.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from math import atan2, sin
from typing import cast

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from wardrobe_cloth import Colour, material
from wardrobe_hair import ART, COLOURS, STYLES, beard, follow, hair
from wardrobe_props import (
    HATS,
    doff,
    glasses,
    gloves,
    goggles,
    harness,
    hat,
    headgear,
    hide,
    scarf,
    shoes,
)

__all__ = ["COLOURS", "FABRICS", "HATS", "OUTFITS", "STYLES", "Garment", "beard", "doff", "dress", "follow", "garment",
           "glasses", "gloves", "goggles", "hair", "harness", "hat", "headgear", "scarf", "shoes"]
Array = np.ndarray

# Fabric, main colour, second colour, button, metal, leather and knit colours of each garment.
FABRICS: dict[str, dict[str, object]] = {
    "shirt": {"fabric": "poplin", "main": "#dfe3e6", "second": "#dfe3e6", "button": "#e9e4d6"},
    "ladyshirt": {"fabric": "poplin", "main": "#e8e4dc", "second": "#e8e4dc", "button": "#efe9da"},
    "shirt_tie": {"fabric": "poplin", "main": "#dfe3e6", "second": "#6b1f22", "button": "#e9e4d6"},
    "rolled": {"fabric": "linen", "main": "#d9d2c0", "second": "#d9d2c0", "button": "#8a7a5c"},
    "polo": {"fabric": "jersey", "main": "#eeece5", "second": "#eeece5", "button": "#e9e4d6"},
    "tunic": {"fabric": "twill", "main": "#eae7df", "second": "#15161a", "metal": "#c9a24a"},
    "camp": {"fabric": "linen", "main": "#7fa7a1", "second": "#7fa7a1", "button": "#d9cdb4"},
    "tee": {"fabric": "jersey", "main": "#c9c4b6", "second": "#bdb8aa"},
    "blouse": {"fabric": "linen", "main": "#d8d2c2", "second": "#d8d2c2"},
    "jacket": {"fabric": "wool", "main": "#3f4650", "second": "#3f4650", "button": "#221c18"},
    "waistcoat": {"fabric": "knit", "main": "#4a5b3c", "second": "#414f35", "button": "#4a3524"},
    "coat": {"fabric": "gabardine", "main": "#a58c66", "second": "#a58c66", "button": "#3b2a1c", "metal": "#7d6b4c"},
    "overcoat": {"fabric": "wool", "main": "#2f3136", "second": "#2f3136", "button": "#17140f"},
    "flying": {"fabric": "leather", "main": "#4a2b1a", "second": "#2a2320", "metal": "#a9a49a", "fur": "#cbb48d",
               "knit": "#33241b"},
    "trousers": {"fabric": "wool", "main": "#3f4650", "second": "#3f4650", "button": "#221c18", "metal": "#b5a77f",
                 "leather": "#2a1a12"},
    "chinos": {"fabric": "twill", "main": "#a08d68", "second": "#a08d68", "button": "#5a452c", "metal": "#a9a08a",
               "leather": "#4a2c1a"},
    "slacks": {"fabric": "wool", "main": "#4a4a52", "second": "#4a4a52", "button": "#2a2a2a"},
    "shorts": {"fabric": "twill", "main": "#8f8a72", "second": "#8f8a72", "button": "#5a452c"},
    "swimshorts": {"fabric": "swim", "main": "#1f6f78", "second": "#e4ddcb"},
    "onepiece": {"fabric": "swim", "main": "#23395b", "second": "#1b2c47"},
    "rashvest": {"fabric": "swim", "main": "#d8dcd8", "second": "#2b5876"},
    "shorty": {"fabric": "neoprene", "main": "#1b1e23", "second": "#2f5f8a"},
    "skirt": {"fabric": "wool", "main": "#54606b", "second": "#54606b"},
    "dress": {"fabric": "linen", "main": "#c46a4e", "second": "#c46a4e"},
    "shirtfront": {"fabric": "poplin", "main": "#dfe3e6", "second": "#dfe3e6", "button": "#e9e4d6"},
    "shirtfront_tie": {"fabric": "poplin", "main": "#dfe3e6", "second": "#6b1f22", "button": "#e9e4d6"},
    "cuffs": {"fabric": "poplin", "main": "#dfe3e6", "second": "#dfe3e6"},
}
OUTFITS: dict[str, tuple[str, ...]] = {
    "suit": ("shirtfront_tie", "trousers", "jacket"),
    "open_collar_suit": ("shirtfront", "trousers", "jacket"),
    "trench": ("shirtfront_tie", "trousers", "coat"),
    "overcoat": ("shirtfront_tie", "trousers", "overcoat"),
    "aviator": ("shirtfront", "chinos", "flying"),
    "office": ("shirt", "trousers"),
    "holiday": ("camp", "shorts"),
    "casual": ("tee", "chinos"),
    "sundress": ("dress",),
    "blouse_skirt": ("blouse", "skirt"),
    "blouse_slacks": ("ladyshirt", "slacks"),
    "office_tie": ("shirt_tie", "trousers"),
    "worker": ("rolled", "trousers"),
    "tennis": ("polo", "shorts"),
    "captain": ("tunic", "trousers"),
    "swim": ("swimshorts",),
    "sailor": ("rashvest", "swimshorts"),
}
_TUCKED = ("shirt", "shirt_tie", "rolled", "ladyshirt", "blouse", "tee", "polo", "camp")
_BOTTOMS = ("trousers", "chinos", "slacks", "shorts", "swimshorts", "skirt")
# Where each simulated arm pose sits: upper arm direction on the torso (x outward) and elbow bend in radians.
_ARMS = {"hang": ((.16, -.02, -1.), .25), "elbow": ((.20, -.22, -1.), 1.85), "face": ((.14, -.62, -.78), 2.2),
         "front": ((.12, -1., -.12), .35), "high": ((.25, -.55, .8), .6), "side": ((1., -.12, -.12), .3),
         "fold": ((.93, -.30, .02), 2.1)}
_LEGS = {"stand": (0., .04), "fwd": (.48, .12), "back": (-.32, .42), "sit": (1.45, 1.45), "squat": (1.9, 2.1)}


def _smooth(x: Array, low: float, high: float) -> Array:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


@dataclass
class Garment:
    name: str
    obj: bpy.types.Object
    keys: dict[str, bpy.types.ShapeKey] = field(default_factory=dict)
    shell: int = 0  # Triangles of the cloth itself; trims follow.
    sleeve: Array = field(default_factory=lambda: np.zeros(0, bool))  # Points that move with an arm.
    rest: Array = field(default_factory=lambda: np.zeros((0, 3)))
    folds: dict[str, Array] = field(default_factory=dict)  # Offsets from `rest` in metres, one per simulated pose.

    def shape(self, pose: str) -> Array:
        return self.rest + self.folds[pose] if pose in self.folds else self.rest


class _Fit:
    """Carries points from the body a garment was cut on to another body of the same topology."""

    def __init__(self, reference: Array, target: Array) -> None:
        self.reference, self.shift = reference, target - reference
        self.tree = KDTree(len(reference) // 3 + 1)
        for i in range(0, len(reference), 3):
            self.tree.insert(Vector(reference[i]), i)
        self.tree.balance()

    def __call__(self, points: Array) -> Array:
        found = [self.tree.find_n(Vector(p), 14) for p in points]
        index = np.array([[f[1] for f in row] for row in found])
        near = 1 / (np.array([[f[2] for f in row] for row in found]) + .02) ** 2
        near /= near.sum(1, keepdims=True)
        return points + np.einsum("nk,nkd->nd", near, self.shift[index])


def _faces() -> tuple[Array, Array]:
    data = np.load(ART / "people/base.npz")
    hands = np.array([str(name).startswith(("finger", "metacarpal", "toe")) for name in data["bones"]])
    loose = np.zeros(13380)
    keep = data["weight_vertex"] < 13380
    np.add.at(loose, data["weight_vertex"][keep], data["weight_value"][keep] * hands[data["weight_bone"][keep]])
    return data["faces"][data["face_group"] == 0], loose < .5


def _cast(name: str) -> Array:
    return np.load(ART / "people/cast.npz")[name].astype(float)[:13380]


def garment(person, name: str, colours: dict[str, Colour] | None = None, *, fabric: str = "", cheap: bool = False,
            pattern: str = "", wet: float = 0., waist: float | None = None, under: Iterable[Garment] = ()) -> Garment:
    """Fit one garment to a person and skin it to the rig.

    `waist` is the height where a tucked top ends, `under` lists the clothes it is worn over.
    """
    data = dict(np.load(ART / f"wardrobe/{name}.npz"))
    look: dict[str, object] = {**FABRICS[name], **(colours or {}), "wet": wet}
    if fabric:
        look["fabric"] = fabric
    base = np.asarray(person.base, float)[:13380]
    _, solid = _faces()
    rest = _Fit(_cast(str(data["ref"]))[solid], base[solid])(data["co"].astype(float) * 2.5e-5)
    if waist is not None:
        rest, data = _tuck(base, rest, data, waist)
    folds = {str(pose): fold * 2.5e-5 for pose, fold in zip(data["poses"], data["fold"].astype(float), strict=True)}
    tri = data["tri"].astype(np.int64)
    sleeve = _sleeve(data)
    count, shell_faces = (int(n) for n in data["shell"])
    for below in under:
        if below.name in _BOTTOMS:
            rest, folds = _lift(rest, folds, tri[:shell_faces], count, sleeve, below)
        elif not cheap:
            _press(below, rest, folds, tri[:shell_faces], sleeve)
    mesh = bpy.data.meshes.new(f"{person.body.name} {name}")
    mesh.vertices.add(len(rest))
    mesh.vertices.foreach_set("co", rest.astype(np.float32).ravel())
    mesh.loops.add(tri.size)
    mesh.loops.foreach_set("vertex_index", tri.astype(np.int32).ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set("loop_start", np.arange(0, tri.size, 3, dtype=np.int32))
    mesh.polygons.foreach_set("material_index", data["mat"].astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(tri), bool))
    mesh.uv_layers.new(name="weave").data.foreach_set("uv", (data["uv"].astype(np.float32) / 1e4).ravel())
    for label, scale in (("seam", 1e6), ("run", 1e4), ("crest", 127.)):
        mesh.attributes.new(label, "FLOAT", "POINT").data.foreach_set("value", (data[label] / scale).astype(np.float32))
    mesh.update(calc_edges=True)
    mesh.validate()
    for slot in range(int(data["mat"].max()) + 1):
        mesh.materials.append(material(name, slot, look, pattern))
    obj = bpy.data.objects.new(mesh.name, mesh)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    obj.parent = person.rig
    _skin(obj, data)
    made = Garment(name, obj, _folds(obj, rest, folds), shell_faces, sleeve, rest, folds)
    rig = cast(bpy.types.ArmatureModifier, obj.modifiers.new("Rig", "ARMATURE"))
    rig.object = person.rig
    if not cheap:
        smooth = cast(bpy.types.SubsurfModifier, obj.modifiers.new("Smooth", "SUBSURF"))
        smooth.levels, smooth.render_levels = 0, 1
        # In a triangle mesh every point is irregular; the limit surface would refine each one and take 2 GB per garment.
        smooth.use_limit_surface = False
        shell = cast(bpy.types.SolidifyModifier, obj.modifiers.new("Thickness", "SOLIDIFY"))
        shell.thickness = {"leather": .0022, "gabardine": .0014, "wool": .0014, "knit": .0022}.get(str(look["fabric"]), .0008)
        shell.offset = -1
        # The edge shows the thickness; a second inner surface would only double the mesh.
        shell.use_rim_only = True
    person.hooks.append(lambda: _fold(person, made))
    _fold(person, made)
    return made


def _sleeve(data: dict[str, Array]) -> Array:
    names = np.load(ART / "people/base.npz")["bones"].astype(str)
    limb = np.array([n.startswith(("upperarm", "lowerarm", "wrist", "finger", "metacarpal")) for n in names])
    return (data["weight"] * limb[data["bone"]]).sum(1) > 90


def _carry(rest: Array, shift: Array, count: int) -> Array:
    """Buttons and plackets, which follow the first `count` points, move with the cloth under them."""
    tree = KDTree(count)
    for i in range(count):
        tree.insert(Vector(rest[i]), i)
    tree.balance()
    for i in range(count, len(rest)):
        shift[i] = shift[tree.find(Vector(rest[i]))[1]]
    return shift


def _normals(points: Array, tri: Array) -> Array:
    cross = np.cross(points[tri[:, 1]] - points[tri[:, 0]], points[tri[:, 2]] - points[tri[:, 0]])
    normal = np.zeros((len(points), 3))
    for k in range(3):
        np.add.at(normal, tri[:, k], cross)
    return normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)


def _lift(rest: Array, folds: dict[str, Array], tri: Array, count: int, sleeve: Array,
          below: Garment) -> tuple[Array, dict[str, Array]]:
    """Raise a top off the belt and waistband under it, in every pose, with 2 mm between them."""
    # A sitting body pushes the belt up to 40 mm out through a top that was cut standing.
    reach, gap = .045, .002
    mine = np.flatnonzero(~sleeve[:count])
    free = ~sleeve[:count]
    faces = tri.tolist()
    lower = np.array([p.vertices[:] for p in below.obj.data.polygons])
    edge = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]]))
    degree = np.maximum(np.bincount(edge.ravel(), minlength=count), 1)

    def spread(points: Array, normal: Array, lift: Array) -> Array:
        # The next points rise as well, or a face would cut the corner of the buckle. Beyond them the cloth slopes down.
        wide = lift.copy()
        np.maximum.at(wide, edge[:, 0], lift[edge[:, 1]])
        np.maximum.at(wide, edge[:, 1], lift[edge[:, 0]])
        for _ in range(5):
            around = np.bincount(edge[:, 0], wide[edge[:, 1]], count) + np.bincount(edge[:, 1], wide[edge[:, 0]], count)
            wide = np.maximum(wide, .92 * around / degree)
        points = points.copy()
        points[:count] += normal * wide[:, None]
        return points

    def raised(points: Array, under: Array) -> Array:
        start = points
        normal = _normals(points[:count], tri)
        tree = BVHTree.FromPolygons(under.tolist(), lower.tolist())
        lift = np.zeros(count)
        for i in mine:
            # Looking in from outside, the first cloth met is the outermost layer.
            hit = tree.ray_cast(Vector(points[i] + normal[i] * reach), Vector(-normal[i]), reach + gap)[3]
            if hit is not None:
                lift[i] = reach + gap - hit
        points = spread(points, normal, lift)
        near = under[under[:, 2] > points[:count, 2].min() - .02]
        for _ in range(3):
            # What passed between the rays, such as the bars of the buckle, pushes the face above it.
            tree = BVHTree.FromPolygons(points[:count].tolist(), faces)
            lift = np.zeros(count)
            for spot in near:
                foot, up, face, distance = tree.find_nearest(Vector(spot), reach)
                if foot is None:
                    continue
                out = (Vector(spot) - foot).dot(up)
                if out > -.0005 and distance**2 - out**2 < .004**2:
                    corners = tri[face]
                    lift[corners] = np.maximum(lift[corners], (out + gap) * free[corners])
            if not lift.any():
                break
            points = spread(points, normal, lift)
        return start + _carry(start, points - start, count)

    flat = np.zeros_like(rest)
    clear = raised(rest, below.rest)
    # A pose known to either layer needs its own clearance.
    return clear, {pose: raised(rest + folds.get(pose, flat), below.shape(pose)) - clear for pose in {**folds, **below.folds}}


def _press(below: Garment, rest: Array, folds: dict[str, Array], tri: Array, sleeve: Array) -> None:
    """Hold a shirt 1.5 mm inside the waistcoat, jacket or coat worn over it, in every pose."""
    parts = [(np.flatnonzero(below.sleeve == part), tri[sleeve[tri].all(1) == part]) for part in (False, True)]

    def inside(points: Array, over: Array) -> Array:
        points = points.copy()
        for mine, faces in parts:
            if not len(faces):
                continue
            tree = BVHTree.FromPolygons(over.tolist(), faces.tolist())
            for i in mine:
                spot, normal, _, distance = tree.find_nearest(Vector(points[i]), .03)
                if spot is None:
                    continue
                out = (Vector(points[i]) - spot).dot(normal)
                # Beyond the edge of the outer cloth the foot of the perpendicular misses it and the shirt is free.
                if out > -.0015 and distance**2 - out**2 < .004**2:
                    points[i] -= np.array(normal) * (out + .0015)
        return points

    flat = np.zeros_like(rest)
    poses = {**below.folds, **folds}
    held = inside(below.rest, rest)
    below.folds = {pose: inside(below.shape(pose), rest + folds.get(pose, flat)) - held for pose in poses}
    below.rest = held
    obj = below.obj
    obj.shape_key_clear()
    obj.data.vertices.foreach_set("co", held.astype(np.float32).ravel())
    below.keys = _folds(obj, held, below.folds)


def _tuck(base: Array, rest: Array, data: dict[str, Array], waist: float) -> tuple[Array, dict[str, Array]]:
    """Gather a top onto the waist and drop what the waistband hides."""
    sleeve = _sleeve(data)
    share = np.where(sleeve, 0, 1 - _smooth(rest[:, 2], waist - .005, waist + .10))
    skin = BVHTree.FromPolygons(base.tolist(), _faces()[0].tolist())
    count = int(data["shell"][0])
    shift = np.zeros_like(rest)
    for i in np.flatnonzero(share[:count] > 0):
        spot, normal, _, _ = skin.find_nearest(Vector(rest[i]))
        angle = atan2(rest[i, 0], -rest[i, 1])
        # The gathered cloth stands in small pleats of about 2 cm above the band.
        pleat = .0011 * (sin(angle * 23) + sin(angle * 37 + 1.3))
        shift[i] = share[i] * (np.array(spot + normal * (.0045 + pleat)) - rest[i])
    moved = rest + _carry(rest, shift, count)
    tri = data["tri"].astype(np.int64)
    keep = (sleeve[tri] | (rest[tri][:, :, 2] > waist - .030)).any(1)
    used, index = np.unique(tri[keep], return_inverse=True)
    data = {**data, "tri": index.reshape(-1, 3), "uv": data["uv"][keep], "mat": data["mat"][keep],
            "fold": data["fold"][:, used] * (1 - share[used])[None, :, None],
            "shell": np.array([(used < count).sum(), keep[:int(data["shell"][1])].sum()]),
            **{key: data[key][used] for key in ("seam", "run", "crest", "bone", "weight")}}
    return moved[used], data


def _skin(obj: bpy.types.Object, data) -> None:
    names = np.load(ART / "people/base.npz")["bones"].astype(str)
    bone, weight = data["bone"], data["weight"]
    for index in np.unique(bone):
        group = obj.vertex_groups.new(name=str(names[index]))
        vertex, slot = np.nonzero((bone == index) & (weight > 0))
        level = weight[vertex, slot]
        for value in np.unique(level):
            group.add(vertex[level == value].tolist(), int(value) / 255, "REPLACE")


def _folds(obj: bpy.types.Object, rest: Array, folds: dict[str, Array]) -> dict[str, bpy.types.ShapeKey]:
    """One shape per simulated pose and body side, so the two arms and legs fold on their own."""
    if not folds:
        return {}
    obj.shape_key_add(name="Basis")
    left = _smooth(rest[:, 0], -.05, .05)[:, None]
    keys = {}
    for pose, fold in folds.items():
        for side, share in (("L", left), ("R", 1 - left)):
            stride = {"strideL": ("fwd", "back"), "strideR": ("back", "fwd")}.get(pose)
            label = f"{stride[side == 'R'] if stride else pose}.{side}"
            key = obj.shape_key_add(name=label)
            key.slider_min, key.slider_max = -1, 2
            key.data.foreach_set("co", (rest + fold * share).astype(np.float32).ravel())
            keys[label] = key
    return keys


def _angles(person, side: str) -> tuple[Vector, float, float, float]:
    """Upper arm direction on the torso, elbow bend, hip bend and knee bend, in radians.

    `person.matrix` is current as soon as `update` ran. The evaluated rig still holds the previous frame then.
    """
    rest = person.rig.data.bones
    spot = lambda name: rest[f"{name}.{side}"].head_local
    turn = lambda name: person.matrix(name).to_3x3()
    chest, pelvis = turn("spine01"), turn("root")
    upper = turn(f"upperarm02.{side}") @ (spot("lowerarm01") - spot("upperarm01"))
    lower = turn(f"lowerarm01.{side}") @ (spot("wrist") - spot("lowerarm01"))
    before = spot("lowerleg01") - spot("upperleg01")
    knee = turn(f"upperleg02.{side}") @ before
    thigh = pelvis.inverted() @ knee
    shin = turn(f"lowerleg01.{side}") @ (spot("foot") - spot("lowerleg01"))
    bend = knee.angle(shin) - before.angle(spot("foot") - spot("lowerleg01"))
    arm = (chest.inverted() @ upper).normalized()
    if side == "R":
        arm.x = -arm.x
    return arm, upper.angle(lower), atan2(-thigh.y, -thigh.z) - atan2(-before.y, -before.z), max(0., bend)


def _shares(near: dict[str, float]) -> dict[str, float]:
    raw = {key: 1 / (distance**2 + .012) ** 1.5 for key, distance in near.items()}
    total = sum(raw.values())
    return {key: value / total for key, value in raw.items()}


def _fold(person, made: Garment) -> None:
    """Blend the baked folds for the pose the rig is in now."""
    if not made.keys:
        return
    for side in "LR":
        arm, elbow, hip, knee = _angles(person, side)
        # A pose without its own shape counts too: near it the garment is smooth, not folded for some other pose.
        value = _shares({key: (arm.angle(Vector(aim))**2 + (.6 * (elbow - bend))**2)**.5 for key, (aim, bend) in _ARMS.items()})
        value |= _shares({key: ((hip - at[0])**2 + (.7 * (knee - at[1]))**2) ** .5 for key, at in _LEGS.items()})
        for key, share in value.items():
            shape = made.keys.get(f"{key}.{side}")
            if shape:
                shape.value = share


def dress(person, outfit: str | Iterable[str], colours: dict[str, dict[str, Colour] | Colour] | None = None, *,
          fabrics: dict[str, str] | None = None, patterns: dict[str, str] | None = None,
          cheap: bool = False, wet: float = 0., tuck: bool = False) -> dict[str, Garment]:
    """Put an outfit on a person and hide the skin it covers. Colours are per garment.

    `tuck` puts shirts inside the waistband. `wet` from 0 to 1 darkens the cloth and makes it shine.
    """
    names = OUTFITS.get(outfit, (outfit,)) if isinstance(outfit, str) else tuple(outfit)
    colours, fabrics, patterns = dict(colours or {}), dict(fabrics or {}), dict(patterns or {})
    front = next((name for name in names if name.startswith("shirtfront")), "")
    if front and "jacket" in names and not cheap:
        names = ("cuffs", *names)
        for table in (colours, fabrics, patterns):
            if front in table:
                table["cuffs"] = table[front]
    made: dict[str, Garment] = {}
    # Bottoms come first, so a tucked top knows how high the waistband sits.
    for name in sorted(names, key=lambda n: n not in _BOTTOMS):
        tint = colours.get(name) or {}
        look = tint if isinstance(tint, dict) else {"main": tint, "second": tint}
        made[name] = garment(person, name, look, fabric=fabrics.get(name, ""), cheap=cheap,
                             pattern=patterns.get(name, ""), wet=wet,
                             waist=_waist(made) if tuck and name in _TUCKED else None,
                             under=[m for key, m in made.items() if not (tuck and name in _TUCKED and key in _BOTTOMS)])
    _cover(person, list(made.values()))
    return made


def _waist(made: dict[str, Garment]) -> float | None:
    """Lowest point of the upper edge of the waistband, in rig space at rest."""
    for name in _BOTTOMS:
        if name in made:
            co = np.array([v.co for v in made[name].obj.data.vertices])
            ring = np.round(np.arctan2(co[:, 0], -co[:, 1]) * 6).astype(int)
            return min(float(co[ring == k, 2].max()) for k in np.unique(ring))
    return None


def _cover(person, clothes: list[Garment]) -> None:
    """Hide body vertices whose outward ray meets cloth well inside a garment's edge."""
    base = np.asarray(person.base, float)[:13380]
    faces, _ = _faces()
    cross = np.cross(base[faces[:, 2]] - base[faces[:, 0]], base[faces[:, 3]] - base[faces[:, 1]])
    normal = np.zeros_like(base)
    for k in range(4):
        np.add.at(normal, faces[:, k], cross)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    hidden = np.zeros(len(base), bool)
    # Skin stays visible 17 cm up a sleeve and 25 cm up a trouser leg, because raised arms and bent knees pull them back.
    joints = person.rig.data.bones
    margin = np.full(len(base), .035)
    margin[np.abs(base[:, 0]) > abs(joints["lowerarm01.L"].head_local.x) * .9] = .17
    margin[base[:, 2] < joints["lowerleg01.L"].head_local.z] = .25
    # A collar stands in front of the jaw and neck but never covers them.
    margin[base[:, 2] > joints["neck01"].head_local.z] = np.inf
    for made in clothes:
        obj, size = made.obj, made.shell
        co = np.empty(len(obj.data.vertices) * 3, np.float32)
        obj.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        tri = np.array([p.vertices[:] for p in obj.data.polygons[:size]])
        edges = np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]])), 1)
        pairs, times = np.unique(edges, axis=0, return_counts=True)
        rim = np.unique(pairs[times == 1])
        border = KDTree(len(rim))
        for i in rim:
            border.insert(co[i], int(i))
        border.balance()
        tree = BVHTree.FromPolygons(co.tolist(), tri.tolist())
        reach = .30 if made.name in {"coat", "overcoat", "dress", "skirt"} else .12
        for i in np.flatnonzero(~hidden):
            hit = tree.ray_cast(Vector(base[i] - normal[i] * .004), Vector(normal[i]), reach)[0]
            if hit is not None and border.find(hit)[2] > margin[i]:
                hidden[i] = True
    hide(person, np.flatnonzero(hidden))
