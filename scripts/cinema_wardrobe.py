"""Clothes, hair and headgear for the cast of `cinema_people`.

    from cinema_wardrobe import beard, dress, hair

    clothes = dress(person, "trench")            # an outfit, or a list of garment names
    dress(person, ["camp", "shorts"], colours={"camp": "#c8d8c0"}, fabrics={"camp": "linen"})
    hair(person, "side_part", "dark")            # styles in wardrobe_hair.STYLES, colours in COLOURS
    hair(person, "side_part", "grey", under=.72) # only the hair that shows below a hat
    beard(person, "stubble", "dark")             # beard, goatee, moustache, stubble
    shoes(person, "lace", "#5a3018")             # lace, derby, boots, flats; sets person.sole
    hat(person, "fedora")                        # fedora, homburg, boater, straw, sunhat, cap
    glasses(person, "wire")                      # round, wire, horn, and dark: sun, aviator
    headgear(person, "helmet_goggles")           # leather flying helmet, also "helmet"
    gloves(person)                               # thin leather
    silk = scarf(person); silk.blow(seconds, wind=.8, direction=(-1, 0, 0))   # after person.update()

`person` needs `body`, `rig`, `base` and `hooks` as agreed with the people kit. Everything is modelled in the
rest pose, fitted to the body when the take is set up, and skinned to the rig, so call `dress` once in `setup`.

Folds: every garment carries shapes baked from cloth simulation for arms hanging, bent, forward, raised and
sideways, and for striding, sitting and squatting. `person.hooks` blends them from the joint angles of the
current pose, so a frame never depends on another frame. Call `person.update()` (or run the hooks) after posing.

Skin under cloth is hidden with a Mask modifier on the body. Cheap copies for people under about 150 pixels
tall: `dress(..., cheap=True)` and `hair(..., cheap=True)`.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from math import atan2
from typing import cast

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from wardrobe_cloth import Colour, material
from wardrobe_hair import ART, COLOURS, STYLES, beard, follow, hair
from wardrobe_props import HATS, glasses, gloves, hat, headgear, hide, scarf, shoes

__all__ = ["COLOURS", "FABRICS", "HATS", "OUTFITS", "STYLES", "Garment", "beard", "dress", "follow", "garment",
           "glasses", "gloves", "hair", "hat", "headgear", "scarf", "shoes"]
Array = np.ndarray

# Fabric, main colour, second colour, button, metal, leather and knit colours of each garment.
FABRICS: dict[str, dict[str, object]] = {
    "shirt": {"fabric": "poplin", "main": "#dfe3e6", "second": "#dfe3e6", "button": "#e9e4d6"},
    "ladyshirt": {"fabric": "poplin", "main": "#e8e4dc", "second": "#e8e4dc", "button": "#efe9da"},
    "camp": {"fabric": "linen", "main": "#7fa7a1", "second": "#7fa7a1", "button": "#d9cdb4"},
    "tee": {"fabric": "jersey", "main": "#c9c4b6", "second": "#bdb8aa"},
    "blouse": {"fabric": "linen", "main": "#d8d2c2", "second": "#d8d2c2"},
    "jacket": {"fabric": "wool", "main": "#3f4650", "second": "#3f4650", "button": "#221c18"},
    "waistcoat": {"fabric": "knit", "main": "#4a5b3c", "second": "#414f35", "button": "#4a3524"},
    "coat": {"fabric": "gabardine", "main": "#a58c66", "second": "#a58c66", "button": "#3b2a1c", "metal": "#7d6b4c"},
    "flying": {"fabric": "leather", "main": "#4a2b1a", "second": "#2a2320", "metal": "#a9a49a", "fur": "#cbb48d",
               "knit": "#33241b"},
    "trousers": {"fabric": "wool", "main": "#3f4650", "second": "#3f4650", "button": "#221c18", "metal": "#b5a77f",
                 "leather": "#2a1a12"},
    "chinos": {"fabric": "twill", "main": "#a08d68", "second": "#a08d68", "button": "#5a452c", "metal": "#a9a08a",
               "leather": "#4a2c1a"},
    "slacks": {"fabric": "wool", "main": "#4a4a52", "second": "#4a4a52", "button": "#2a2a2a"},
    "shorts": {"fabric": "twill", "main": "#8f8a72", "second": "#8f8a72", "button": "#5a452c"},
    "skirt": {"fabric": "wool", "main": "#54606b", "second": "#54606b"},
    "dress": {"fabric": "linen", "main": "#c46a4e", "second": "#c46a4e"},
    "shirtfront": {"fabric": "poplin", "main": "#dfe3e6", "second": "#dfe3e6", "button": "#e9e4d6"},
    "shirtfront_tie": {"fabric": "poplin", "main": "#dfe3e6", "second": "#6b1f22", "button": "#e9e4d6"},
}
OUTFITS: dict[str, tuple[str, ...]] = {
    "suit": ("shirtfront_tie", "trousers", "jacket"),
    "open_collar_suit": ("shirtfront", "trousers", "jacket"),
    "trench": ("shirtfront_tie", "trousers", "coat"),
    "aviator": ("shirtfront", "chinos", "flying"),
    "office": ("shirt", "trousers"),
    "holiday": ("camp", "shorts"),
    "casual": ("tee", "chinos"),
    "sundress": ("dress",),
    "blouse_skirt": ("blouse", "skirt"),
    "blouse_slacks": ("ladyshirt", "slacks"),
}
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
            pattern: str = "") -> Garment:
    """Fit one garment to a person and skin it to the rig."""
    data = np.load(ART / f"wardrobe/{name}.npz")
    look = {**FABRICS[name], **(colours or {})}
    if fabric:
        look["fabric"] = fabric
    base = np.asarray(person.base, float)[:13380]
    _, solid = _faces()
    rest = _Fit(_cast(str(data["ref"]))[solid], base[solid])(data["co"].astype(float) * 2.5e-5)
    tri = data["tri"].astype(np.int64)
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
    made = Garment(name, obj, _folds(obj, rest, data))
    rig = cast(bpy.types.ArmatureModifier, obj.modifiers.new("Rig", "ARMATURE"))
    rig.object = person.rig
    if not cheap:
        smooth = cast(bpy.types.SubsurfModifier, obj.modifiers.new("Smooth", "SUBSURF"))
        smooth.levels, smooth.render_levels = 0, 1
        shell = cast(bpy.types.SolidifyModifier, obj.modifiers.new("Thickness", "SOLIDIFY"))
        shell.thickness = {"leather": .0022, "gabardine": .0014, "wool": .0014, "knit": .0022}.get(str(look["fabric"]), .0008)
        shell.offset = -1
    person.hooks.append(lambda: _fold(person, made))
    _fold(person, made)
    return made


def _skin(obj: bpy.types.Object, data) -> None:
    names = np.load(ART / "people/base.npz")["bones"].astype(str)
    bone, weight = data["bone"], data["weight"]
    for index in np.unique(bone):
        group = obj.vertex_groups.new(name=str(names[index]))
        vertex, slot = np.nonzero((bone == index) & (weight > 0))
        level = weight[vertex, slot]
        for value in np.unique(level):
            group.add(vertex[level == value].tolist(), int(value) / 255, "REPLACE")


def _folds(obj: bpy.types.Object, rest: Array, data) -> dict[str, bpy.types.ShapeKey]:
    """One shape per simulated pose and body side, so the two arms and legs fold on their own."""
    poses = [str(p) for p in data["poses"]]
    if not poses:
        return {}
    obj.shape_key_add(name="Basis")
    left = _smooth(rest[:, 0], -.05, .05)[:, None]
    keys = {}
    for pose, fold in zip(poses, data["fold"].astype(float) * 2.5e-5):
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
        arms = {key: at for key, at in _ARMS.items() if key == "hang" or f"{key}.{side}" in made.keys}
        value = _shares({key: (arm.angle(Vector(aim))**2 + (.6 * (elbow - bend))**2)**.5 for key, (aim, bend) in arms.items()})
        legs = {key: at for key, at in _LEGS.items() if key == "stand" or f"{key}.{side}" in made.keys}
        value |= _shares({key: ((hip - at[0])**2 + (.7 * (knee - at[1]))**2) ** .5 for key, at in legs.items()})
        for key, share in value.items():
            shape = made.keys.get(f"{key}.{side}")
            if shape:
                shape.value = share


def dress(person, outfit: str | Iterable[str], colours: dict[str, dict[str, Colour] | Colour] | None = None, *,
          fabrics: dict[str, str] | None = None, patterns: dict[str, str] | None = None,
          cheap: bool = False) -> dict[str, Garment]:
    """Put an outfit on a person and hide the skin it covers. Colours are per garment."""
    names = OUTFITS[outfit] if isinstance(outfit, str) else tuple(outfit)
    made = {}
    for name in names:
        tint = (colours or {}).get(name) or {}
        look = tint if isinstance(tint, dict) else {"main": tint, "second": tint}
        made[name] = garment(person, name, look, fabric=(fabrics or {}).get(name, ""), cheap=cheap,
                             pattern=(patterns or {}).get(name, ""))
    _cover(person, [m.obj for m in made.values()], names)
    return made


def _cover(person, objects: list[bpy.types.Object], names: Iterable[str]) -> None:
    """Hide body vertices whose outward ray meets cloth well inside a garment's edge."""
    base = np.asarray(person.base, float)[:13380]
    faces, _ = _faces()
    cross = np.cross(base[faces[:, 2]] - base[faces[:, 0]], base[faces[:, 3]] - base[faces[:, 1]])
    normal = np.zeros_like(base)
    for k in range(4):
        np.add.at(normal, faces[:, k], cross)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    hidden = np.zeros(len(base), bool)
    # Skin stays visible 17 cm up a sleeve, because raised arms let it slide down.
    joints = person.rig.data.bones
    sleeved = np.abs(base[:, 0]) > abs(joints["lowerarm01.L"].head_local.x) * .9
    for obj, name in zip(objects, names):
        size = int(np.load(ART / f"wardrobe/{name}.npz")["shell"][1])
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
        reach = .30 if name in {"coat", "dress", "skirt"} else .12
        for i in np.flatnonzero(~hidden):
            hit = tree.ray_cast(Vector(base[i] - normal[i] * .004), Vector(normal[i]), reach)[0]
            if hit is not None and border.find(hit)[2] > (.17 if sleeved[i] else .035):
                hidden[i] = True
    hide(person, np.flatnonzero(hidden))
