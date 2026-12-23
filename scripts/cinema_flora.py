"""Palms, trees, shrubs, flowers, grass, rocks, terrain and ground for the film takes.

Everything is in metres with Z up. A Garden owns what it plants and moves it with the wind:

    garden = Garden(seed=7, wind=5., heading=.4)          # m/s, and the direction it blows toward
    garden.ground((40, 40), height=lambda x, y: .1 * np.sin(x), surface="meadow")
    garden.palm((2, 6, 0), height=9., lean=1.4)           # species="date", detail="far"
    garden.tree((-6, 9, 0), "almond", height=7.)          # almond, olive, rosewood, flametree
    garden.meadow((0, 0), (8, 8), clear=[(1, 0, .4)])     # grass, clover and small flowers
    garden.bush((3, 2, 0), .7, flower="hibiscus")         # plumeria, bougainvillea or None
    garden.hedge([(-4, 5), (4, 5)], height=1.3)
    garden.plant("fern", (1, 2, 0), size=.9)              # any key of PLANTS
    garden.rock("boulder", (2, 1, 0), size=1.2, sink=.15) # any key of ROCKS
    garden.driftwood((0, 1, 0), length=2.2)
    garden.scatter("fern", points, size=(.6, 1.1))        # many copies as one object; also "dune" and "seagrape"
    garden.litter((0, 0), (6, 6))                         # fallen leaves, shells and coral chips
    garden.island((300, 900, 0), radius=220, peak=70)     # distant land with palms on its shore
    garden.jungle((-200, 120), (200, 120), height=60)     # forested ridge and beach, 50 m to 1 km away

    def pose(q):
        garden.sway(q * seconds)

aerial_trees() and aerial_palms() return light meshes for your own instancing, and surface(kind) and
scanned(folder) return materials. sway() depends only on the time it is given, so frames may render in any order. Plants keep their vertex
count, which lets deformation motion blur work. Repeated plants are instances. Prefer detail="far" beyond
about 25 m for palms and trees.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from math import atan, cos, hypot, pi, sin, tau
from pathlib import Path
from typing import Any

import bpy
import numpy as np
from mathutils import Matrix, Vector
from numpy.typing import ArrayLike, NDArray

Array = NDArray[np.floating]
Height = Callable[[Array, Array], Array]
Point = tuple[float, float, float]

ASSETS = Path(__file__).resolve().parents[1] / "art/film-assets/flora"

# Name: asset folder, mesh name prefixes, natural size of the largest mesh in metres.
PLANTS: dict[str, tuple[str, tuple[str, ...], float]] = {
    "fern": ("fern_02", ("a", "b", "c", "d"), .95),
    "anthurium": ("anthurium_botany_01", ("a", "b", "c", "anthurium_botany_04"), 1.),
    "calathea": ("calathea_orbifolia_01", ("a", "b", "c"), .55),
    "periwinkle": ("periwinkle_plant", ("0",), .4),
    "nettleleaf": ("shrub_01", ("a", "b", "c", "d"), .37),
    "sprig": ("shrub_04", ("a", "b", "c", "d"), .28),
    "sorrel": ("shrub_sorrel_01", ("a", "b", "c", "d", "e", "f"), .06),
    "weed": ("weed_plant_02", ("a", "b", "c", "d"), .25),
    "dandelion": ("dandelion_01", ("a", "b", "c", "d"), .2),
    "tuft": ("grass_medium_01", ("geonodes_large", "geonodes_mid"), .3),
    "bermuda": ("grass_bermuda_01", ("medium", "seedling", "small", "tall"), .12),
    "moneytree": ("pachira_aquatica_01", ("leaves_d", "bark_d"), 1.8),
}
ROCKS: dict[str, tuple[str, str]] = {
    "boulder": ("namaqualand_boulder_03", ""), "slab": ("namaqualand_boulder_05", ""),
    "crag": ("boulder_01", ""), "beachrock": ("coast_rocks_05", ""), "stones": ("sand_rocks_small_01", ""),
    "mossy1": ("rock_moss_set_01", "rock01"), "mossy2": ("rock_moss_set_01", "rock02"),
    "mossy3": ("rock_moss_set_01", "rock03"), "mossy4": ("rock_moss_set_01", "rock04"),
    "mossy5": ("rock_moss_set_01", "rock05"), "mossy6": ("rock_moss_set_01", "rock06"),
    "cliff": ("coastal_cliff_02", ""), "grass_cliff": ("coastal_cliff_04", ""),
    "outcrop": ("namaqualand_cliff_02", ""), "trunk": ("dead_tree_trunk_02", ""),
    "branch1": ("dry_branches_medium_01", "a"), "branch2": ("dry_branches_medium_01", "b"),
    "branch3": ("dry_branches_medium_01", "c"),
}
# Tree: asset, leaf hue shift, leaf value.
# Folder, hue shift, brightness and least leaf cluster scale. The rosewood scan is a sapling with half-opened leaves.
TREES: dict[str, tuple[str, float, float, float]] = {
    "almond": ("island_tree_01", .5, .9, 0.), "olive": ("island_tree_02", .485, .8, 0.),
    "rosewood": ("tree_small_02", .5, 1., .46), "flametree": ("jacaranda_tree", .5, 1., 0.),
}


# ---------------------------------------------------------------- arrays

def _unit(v: Array) -> Array:
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def _turned(euler: Array) -> Array:
    """Rotation matrices for XYZ Euler rows."""
    (cx, cy, cz), (sx, sy, sz) = np.cos(euler.T), np.sin(euler.T)
    return np.stack((np.stack((cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz), -1),
                     np.stack((cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz), -1),
                     np.stack((-sy, sx * cy, cx * cy), -1)), -2)


def _euler(m: Array) -> Array:
    return np.stack((np.arctan2(m[:, 2, 1], m[:, 2, 2]), -np.arcsin(np.clip(m[:, 2, 0], -1, 1)),
                     np.arctan2(m[:, 1, 0], m[:, 0, 0])), -1)


def _upright(normal: Array, spin: Array) -> Array:
    """Euler rows that take +Z to each normal after a spin about it."""
    n = _unit(normal)
    side = _unit(np.cross(np.where(np.abs(n[:, 2:]) < .97, (0., 0., 1.), (1., 0., 0.)), n))
    other = np.cross(n, side)
    c, s = np.cos(spin)[:, None], np.sin(spin)[:, None]
    return _euler(np.stack((side * c + other * s, other * c - side * s, n), -1))


def noise(x: ArrayLike, y: ArrayLike, seed: int = 0) -> Array:
    """Smooth value noise, about -1..1 with a unit feature size."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    fx, fy = fx**3 * (fx * (fx * 6 - 15) + 10), fy**3 * (fy * (fy * 6 - 15) + 10)

    def corner(i: NDArray[np.int64], j: NDArray[np.int64]) -> Array:
        h = (i * 374761393 + j * 668265263 + seed * 2147483647) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFFFF) / 0x7FFFFF - 1.

    low = corner(ix, iy) * (1 - fx) + corner(ix + 1, iy) * fx
    high = corner(ix, iy + 1) * (1 - fx) + corner(ix + 1, iy + 1) * fx
    return low * (1 - fy) + high * fy


def fractal(x: ArrayLike, y: ArrayLike, octaves: int = 5, seed: int = 0, ridged: bool = False) -> Array:
    x, y = np.asarray(x, float), np.asarray(y, float)
    total, gain = np.zeros(np.broadcast(x, y).shape), .5
    for i in range(octaves):
        layer = noise(x * 2.03**i + 17.1 * i, y * 2.03**i - 9.7 * i, seed + i)
        total += gain * ((1 - 2 * np.abs(layer)) if ridged else layer)
        gain *= .5
    return total


# ---------------------------------------------------------------- materials

def _new(kind: str, tree: bpy.types.NodeTree, **values: object) -> bpy.types.Node:
    node = tree.nodes.new(kind)
    for name, value in values.items():
        setattr(node, name, value)
    return node


class _Paint:
    """A small shorthand for building one shader tree."""

    def __init__(self, name: str) -> None:
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        tree = self.material.node_tree
        assert tree is not None
        tree.nodes.clear()
        self.tree = tree

    def node(self, kind: str, inputs: dict[str | int, object] | None = None, **values: object) -> bpy.types.Node:
        node = _new(kind, self.tree, **values)
        for key, value in (inputs or {}).items():
            socket = node.inputs[key]
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, socket)
            else:
                socket.default_value = value
        return node

    def math(self, operation: str, a: object, b: object = 0., c: object = 0.) -> bpy.types.NodeSocket:
        return self.node("ShaderNodeMath", {0: a, 1: b, 2: c}, operation=operation).outputs[0]

    def mix(self, fac: object, a: object, b: object, blend: str = "MIX") -> bpy.types.NodeSocket:
        # Sockets 0, 6, 7 and output 2 are the colour variant of the Mix node.
        return self.node("ShaderNodeMix", {0: fac, 6: a, 7: b}, data_type="RGBA", blend_type=blend).outputs[2]

    def ramp(self, value: object, *stops: tuple[float, tuple[float, float, float]]) -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeValToRGB", {0: value})
        assert isinstance(node, bpy.types.ShaderNodeValToRGB)
        elements = node.color_ramp.elements
        for i, (at, color) in enumerate(stops):
            element = elements[i] if i < 2 else elements.new(at)
            element.position, element.color = at, (*color, 1)
        return node.outputs[0]

    def noise(self, scale: float, detail: float = 4., vector: object = None, output: int = 0) -> bpy.types.NodeSocket:
        inputs: dict[str | int, object] = {"Scale": scale, "Detail": detail}
        if vector is not None:
            inputs["Vector"] = vector
        return self.node("ShaderNodeTexNoise", inputs).outputs[output]

    def image(self, path: Path, vector: object = None, *, data: bool = False, box: float = 0.) -> bpy.types.Node:
        picture = bpy.data.images.load(str(path), check_existing=True)
        if data:
            picture.colorspace_settings.name = "Non-Color"
        node = self.node("ShaderNodeTexImage", {} if vector is None else {0: vector}, image=picture)
        if box:
            node.projection, node.projection_blend = "BOX", box
        return node

    def finish(self, surface: object) -> bpy.types.Material:
        self.node("ShaderNodeOutputMaterial", {"Surface": surface})
        return self.material


def _alive(block: bpy.types.ID | None) -> bool:
    try:
        return block is not None and bool(block.name)
    except ReferenceError:
        return False


_materials: dict[str, bpy.types.Material] = {}


def _cached(name: str, build: Callable[[], bpy.types.Material]) -> bpy.types.Material:
    if not _alive(_materials.get(name)):
        _materials[name] = build()
    return _materials[name]


def leaf_shader(paint: _Paint, color: object, rough: object, normal: object = None, *, through: float = .34,
                gloss: float = .42, tint: tuple[float, float, float] = (1.5, 1.75, .62)) -> bpy.types.NodeSocket:
    """A thin leaf: waxy reflection on top of diffuse light that also passes through the blade."""
    inputs: dict[str | int, object] = {"Base Color": color, "Roughness": rough, "Specular IOR Level": gloss}
    glow: dict[str | int, object] = {"Color": paint.mix(1., color, (*tint, 1), "MULTIPLY")}
    if normal is not None:
        inputs["Normal"] = glow["Normal"] = normal
    front = paint.node("ShaderNodeBsdfPrincipled", inputs).outputs[0]
    back = paint.node("ShaderNodeBsdfTranslucent", glow).outputs[0]
    return paint.node("ShaderNodeMixShader", {0: through, 1: front, 2: back}).outputs[0]


def scanned(folder: str, slot: str = "all", *, hue: float = .5, saturation: float = 1., value: float = 1.,
            vary: float = .12, detail: float = 0., bleach: float = 0.) -> bpy.types.Material:
    """Material from one asset's maps. Maps with alpha become translucent leaves. Bleach fades wood to silver."""

    def build() -> bpy.types.Material:
        paint = _Paint(f"{folder} {slot}")
        base = ASSETS / folder
        picture = paint.image(base / f"{slot}.webp")
        lucky = paint.node("ShaderNodeObjectInfo").outputs["Random"]
        shade = paint.math("MULTIPLY_ADD", lucky, 2 * vary * value, value * (1 - vary))
        swing = paint.math("MULTIPLY_ADD", lucky, .16 * vary, hue - .08 * vary)
        color = paint.node("ShaderNodeHueSaturation", {"Hue": swing, "Saturation": saturation, "Value": shade,
                                                       "Color": picture.outputs[0]}).outputs[0]
        if bleach:
            grey = paint.node("ShaderNodeRGBToBW", {0: picture.outputs[0]}).outputs[0]
            color = paint.mix(bleach, color, paint.ramp(grey, (.0, (.17, .15, .13)), (.22, (.40, .365, .32)), (.6, (.56, .53, .48))))
        rough: object = .6
        if (base / f"{slot}_r.webp").exists():
            rough = paint.image(base / f"{slot}_r.webp", data=True).outputs[0]
        normal: object = None
        if (base / f"{slot}_n.jpg").exists():
            normal = paint.node("ShaderNodeNormalMap", {
                "Color": paint.image(base / f"{slot}_n.jpg", data=True).outputs[0]}).outputs[0]
        image = bpy.data.images[picture.image.name]
        if image.depth == 32:
            surface = leaf_shader(paint, color, rough, normal)
            hole = paint.node("ShaderNodeBsdfTransparent").outputs[0]
            solid = paint.math("GREATER_THAN", picture.outputs[1], .45)
            surface = paint.node("ShaderNodeMixShader", {0: solid, 1: hole, 2: surface}).outputs[0]
        else:
            if detail:
                # Fine grain keeps scans crisp when the camera is closer than their texel size.
                place = paint.node("ShaderNodeTexCoord").outputs["Object"]
                grain = paint.noise(detail, 6., place)
                bump: dict[str | int, object] = {"Strength": .35, "Distance": .35 / detail, "Height": grain}
                if normal is not None:
                    bump["Normal"] = normal
                normal = paint.node("ShaderNodeBump", bump).outputs[0]
                color = paint.mix(.5, color, paint.ramp(grain, (.3, (.62, .60, .58)), (.7, (1.3, 1.3, 1.3))), "MULTIPLY")
            inputs: dict[str | int, object] = {"Base Color": color, "Roughness": rough, "Specular IOR Level": .35}
            if normal is not None:
                inputs["Normal"] = normal
            surface = paint.node("ShaderNodeBsdfPrincipled", inputs).outputs[0]
        return paint.finish(surface)

    return _cached(f"{folder}/{slot}/{hue}/{saturation}/{value}/{vary}/{detail}/{bleach}", build)


# Surface: texture set, tile in metres, saturation, value, relief.
SURFACES = {
    "sandy_soil": ("forrest_sand_01", 2.6, 1.25, 1.2, 1.), "meadow": ("sparse_grass", 2.2, .85, 1.5, 1.),
    "soil": ("farm_soil", 2.2, .9, 1.3, 1.), "gravel": ("rocky_trail", 2.4, .85, 1.05, 1.),
    "lawn": ("leafy_grass", 2.4, .95, .9, 1.), "upland": ("aerial_rocks_02", 60., .9, .8, 1.),
}


def _sand(value: float, saturation: float) -> bpy.types.Material:
    """Dry coral sand: pale grains with a few dark ones, soft dimples and drifts."""
    paint = _Paint("dry sand")
    place = paint.node("ShaderNodeTexCoord").outputs["Object"]
    grain = paint.node("ShaderNodeTexWhiteNoise", {"Vector": paint.node("ShaderNodeVectorMath", {
        0: paint.node("ShaderNodeVectorMath", {0: place, 1: (900.,) * 3}, operation="MULTIPLY").outputs[0]}, operation="FLOOR").outputs[0]},
        noise_dimensions="3D").outputs[0]
    drift = paint.noise(.55, 5., place)
    color = paint.ramp(drift, (.32, (.50, .405, .275)), (.68, (.63, .535, .39)))
    speck = paint.ramp(grain, (.0, (.35, .30, .25)), (.05, (.80, .78, .75)), (.55, (1., 1., 1.)), (1., (1.28, 1.26, 1.22)))
    color = paint.mix(1., color, speck, "MULTIPLY")
    fine = paint.noise(75., 8., place)
    dimple = paint.node("ShaderNodeTexVoronoi", {"Vector": place, "Scale": 13., "Smoothness": 1.}, feature="SMOOTH_F1").outputs[0]
    height = paint.math("ADD", paint.math("MULTIPLY", dimple, .012), paint.math("ADD", paint.math("MULTIPLY", fine, .0035), paint.math("MULTIPLY", paint.noise(4., 4., place), .02)))
    normal = paint.node("ShaderNodeBump", {"Strength": .9, "Distance": 1., "Height": height}).outputs[0]
    color = paint.node("ShaderNodeHueSaturation", {"Saturation": saturation, "Value": value, "Color": color}).outputs[0]
    return paint.finish(paint.node("ShaderNodeBsdfPrincipled", {
        "Base Color": color, "Roughness": .92, "Diffuse Roughness": .7, "Specular IOR Level": .18, "Normal": normal}).outputs[0])


def surface(kind: str, *, tile: float = 0., value: float = 1., saturation: float = 1.) -> bpy.types.Material:
    """Ground material in object space: a SURFACES key or sand. Two turned copies of the scan hide its repeat."""
    if kind == "sand":
        return _cached(f"sand/{value}/{saturation}", lambda: _sand(value, saturation))

    def build() -> bpy.types.Material:
        folder, size, sat, val, relief = SURFACES[kind]
        size = tile or size
        paint = _Paint(f"ground {kind}")
        place = paint.node("ShaderNodeTexCoord").outputs["Object"]
        choice = paint.ramp(paint.noise(1.7 / size, 3., place), (.47, (0, 0, 0)), (.53, (1, 1, 1)))
        layers = []
        for turn, scale, shift in ((0., 1., 0.), (2.13, .83, .37)):
            at = paint.node("ShaderNodeMapping", {"Vector": place, "Rotation": (0, 0, turn), "Location": (shift, shift, 0),
                                                  "Scale": (scale / size,) * 3}).outputs[0]
            normal = paint.node("ShaderNodeNormalMap", {
                "Color": paint.image(ASSETS / folder / "all_n.jpg", at, data=True).outputs[0],
                "Strength": relief}).outputs[0]
            layers.append((paint.image(ASSETS / folder / "all.webp", at).outputs[0],
                           paint.image(ASSETS / folder / "all_r.webp", at, data=True).outputs[0], normal))
        color, rough, normal = (paint.mix(choice, a, b) for a, b in zip(*layers, strict=True))
        broad = paint.ramp(paint.noise(.21, 5., place), (.3, (.74, .74, .72)), (.72, (1.18, 1.16, 1.1)))
        color = paint.mix(1., color, broad, "MULTIPLY")
        color = paint.node("ShaderNodeHueSaturation", {"Saturation": sat * saturation, "Value": val * value,
                                                       "Color": color}).outputs[0]
        return paint.finish(paint.node("ShaderNodeBsdfPrincipled", {
            "Base Color": color, "Roughness": rough, "Normal": normal, "Specular IOR Level": .3}).outputs[0])

    return _cached(f"surface {kind}/{tile}/{value}/{saturation}", build)


def textured(folder: str, tile: float, *, hue: float = .5, saturation: float = 1., value: float = 1., relief: float = 1.,
             grime: float = .35) -> bpy.types.Material:
    """A surface scan laid along metre UVs, with broad stains. Use it on built parts such as walls and boards."""

    def build() -> bpy.types.Material:
        paint = _Paint(f"{folder} tiled")
        at = paint.node("ShaderNodeMapping", {"Vector": paint.node("ShaderNodeTexCoord").outputs["UV"], "Scale": (1 / tile,) * 3}).outputs[0]
        color = paint.node("ShaderNodeHueSaturation", {"Hue": hue, "Saturation": saturation, "Value": value,
                                                       "Color": paint.image(ASSETS / folder / "all.webp", at).outputs[0]}).outputs[0]
        place = paint.node("ShaderNodeTexCoord").outputs["Object"]
        low, high = 1 - grime, 1 + .3 * grime
        color = paint.mix(1., color, paint.ramp(paint.noise(.8, 6., place), (.3, (low, low, low * .97)), (.68, (high, high, high))), "MULTIPLY")
        normal = paint.node("ShaderNodeNormalMap", {
            "Color": paint.image(ASSETS / folder / "all_n.jpg", at, data=True).outputs[0], "Strength": relief}).outputs[0]
        rough = paint.image(ASSETS / folder / "all_r.webp", at, data=True).outputs[0]
        return paint.finish(paint.node("ShaderNodeBsdfPrincipled", {
            "Base Color": color, "Roughness": rough, "Normal": normal, "Specular IOR Level": .35}).outputs[0])

    return _cached(f"textured {folder}/{tile}/{hue}/{saturation}/{value}/{relief}/{grime}", build)


def scan(folder: str, at: Sequence[float] = (0, 0, 0), *, turn: float = 0., size: float = 1., only: tuple[str, ...] = (),
         parent: bpy.types.Object | None = None, **look: float) -> bpy.types.Object:
    """A whole scanned prop on an empty at its own origin, for example a potted plant or the rocking chair."""
    root = bpy.data.objects.new(folder, None)
    root.location, root.rotation_euler, root.scale, root.parent = at, (0, 0, turn), (size,) * 3, parent
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(root)
    for name, mesh in stock(folder, **({"vary": 0.} | look)).items():
        if not only or name.startswith(only):
            _link(f"{folder} {name}", mesh).parent = root
    return root


def _tone(paint: _Paint) -> tuple[bpy.types.NodeSocket, ...]:
    """Per-vertex age, place along the blade, chance, and place across the blade."""
    node = paint.node("ShaderNodeAttribute", attribute_name="tone")
    split = paint.node("ShaderNodeSeparateColor", {0: node.outputs["Color"]})
    return split.outputs[0], split.outputs[1], split.outputs[2], node.outputs["Alpha"]


def _blade(name: str, green: Sequence[tuple[float, float, float]], *, dry: tuple[float, float, float] = (.32, .22, .095),
           rough: float = .42, rib: float = .5, through: float = .36, tips: float = .9, feather: bool = False) -> bpy.types.Material:
    """Leaf blades modelled as geometry: green varies by chance, dries with age and toward the tip.

    Feather gives side veins that leave the midrib at an angle, as broad leaves have, instead of the parallel veins of grasses.
    """

    def build() -> bpy.types.Material:
        paint = _Paint(name)
        age, along, chance, across = _tone(paint)
        lucky = paint.node("ShaderNodeObjectInfo").outputs["Random"]
        chance = paint.math("ADD", paint.math("MULTIPLY", chance, .7), paint.math("MULTIPLY", lucky, .3))
        fresh = paint.ramp(chance, *((i / max(1, len(green) - 1), c) for i, c in enumerate(green)))
        yellow = paint.mix(paint.ramp(age, (.35, (0, 0, 0)), (.65, (1, 1, 1))), fresh, (.30, .27, .045, 1))
        place = paint.node("ShaderNodeTexCoord").outputs["Object"]
        blotch = paint.math("MULTIPLY_ADD", paint.noise(9., 4., place), .5, -.25)
        wither = paint.math("ADD", paint.math("ADD", age, blotch), paint.math("MULTIPLY", paint.math("POWER", along, 9.), .55))
        color = paint.mix(paint.ramp(wither, (tips * .62, (0, 0, 0)), (tips, (1, 1, 1))), yellow, (*dry, 1))
        # The midrib is a pale line, and parallel veins catch the light beside it.
        center = paint.math("ABSOLUTE", paint.math("SUBTRACT", across, .5))
        line = paint.ramp(center, (.0, (1, 1, 1)), (.10, (0, 0, 0)))
        color = paint.mix(paint.math("MULTIPLY", line, rib), color, (.42, .43, .14, 1))
        if feather:
            veins = paint.math("SINE", paint.math("SUBTRACT", paint.math("MULTIPLY", along, 52.), paint.math("MULTIPLY", center, 30.)))
        else:
            veins = paint.math("SINE", paint.math("MULTIPLY", across, 60.))
        normal = paint.node("ShaderNodeBump", {"Strength": .12 if feather else .22, "Distance": .002, "Height": veins}).outputs[0]
        shine = paint.math("MULTIPLY_ADD", age, .35, rough)
        return paint.finish(leaf_shader(paint, color, shine, normal, through=through))

    return _cached(name, build)


def _plain(name: str, low: tuple[float, float, float], high: tuple[float, float, float], *, scale: float = 14.,
           rough: float = .6, relief: float = .004, stretch: tuple[float, float, float] = (1, 1, 1),
           by_age: tuple[float, float, float] | None = None) -> bpy.types.Material:
    def build() -> bpy.types.Material:
        paint = _Paint(name)
        place = paint.node("ShaderNodeMapping", {
            "Vector": paint.node("ShaderNodeTexCoord").outputs["Object"], "Scale": stretch}).outputs[0]
        grain = paint.noise(scale, 6., place)
        color = paint.ramp(grain, (.32, low), (.68, high))
        if by_age is not None:
            color = paint.mix(_tone(paint)[0], color, (*by_age, 1))
        normal = paint.node("ShaderNodeBump", {"Strength": .6, "Distance": relief, "Height": grain}).outputs[0]
        return paint.finish(paint.node("ShaderNodeBsdfPrincipled", {
            "Base Color": color, "Roughness": rough, "Normal": normal}).outputs[0])

    return _cached(name, build)


def _petal(name: str, throat: tuple[float, float, float], body: tuple[float, float, float],
           edge: tuple[float, float, float], reach: float = .3) -> bpy.types.Material:
    def build() -> bpy.types.Material:
        paint = _Paint(name)
        _, along, chance, across = _tone(paint)
        color = paint.ramp(along, (0., throat), (reach, body), (1., edge))
        color = paint.mix(1., color, paint.ramp(chance, (0., (.82, .80, .82)), (1., (1.1, 1.08, 1.1))), "MULTIPLY")
        veins = paint.math("SINE", paint.math("MULTIPLY", across, 46.))
        normal = paint.node("ShaderNodeBump", {"Strength": .3, "Distance": .001, "Height": veins}).outputs[0]
        return paint.finish(leaf_shader(paint, color, .5, normal, through=.4, gloss=.25, tint=(1.1, 1.05, 1.05)))

    return _cached(name, build)


def _bark() -> bpy.types.Material:
    def build() -> bpy.types.Material:
        paint = _Paint("coconut trunk")
        folder = ASSETS / "palm_tree_bark"
        place = paint.node("ShaderNodeTexCoord").outputs["Object"]
        color = paint.image(folder / "all.webp").outputs[0]
        broad = paint.ramp(paint.noise(1.3, 5., place), (.32, (.60, .56, .50)), (.68, (1.06, 1.03, .98)))
        color = paint.mix(1., color, broad, "MULTIPLY")
        moss = paint.ramp(paint.noise(2.3, 6., place), (.58, (0, 0, 0)), (.74, (.45, .45, .45)))
        color = paint.mix(moss, color, (.13, .15, .07, 1))
        normal = paint.node("ShaderNodeNormalMap", {
            "Color": paint.image(folder / "all_n.jpg", data=True).outputs[0], "Strength": 1.4}).outputs[0]
        rough = paint.image(folder / "all_r.webp", data=True).outputs[0]
        return paint.finish(paint.node("ShaderNodeBsdfPrincipled", {
            "Base Color": color, "Roughness": rough, "Normal": normal, "Specular IOR Level": .25}).outputs[0])

    return _cached("coconut trunk", build)


# ---------------------------------------------------------------- meshes

@dataclass
class _Sheaf:
    """Collects grids of quads, their tone and wind binding, and writes one mesh."""

    points: list[Array] = field(default_factory=list)
    quads: list[NDArray[np.int64]] = field(default_factory=list)
    slots: list[NDArray[np.int64]] = field(default_factory=list)
    tones: list[Array] = field(default_factory=list)
    binds: list[Array] = field(default_factory=list)
    uvs: list[Array] = field(default_factory=list)
    materials: list[bpy.types.Material] = field(default_factory=list)
    size: int = 0

    def grid(self, points: Array, material: bpy.types.Material, *, wrap: bool = False, tone: Sequence[object] = (0., 0., 0., .5),
             bind: Sequence[object] = (0., 0., 0., 0.), uv: Sequence[object] = (0., 0.)) -> None:
        """Add a batch of grids shaped (count, rows, columns, 3). Tone and bind entries broadcast to it."""
        if points.ndim == 3:
            points = points[None]
        count, rows, cols = points.shape[:3]
        index = np.arange(count * rows * cols).reshape(count, rows, cols) + self.size
        right = np.roll(index, -1, 2) if wrap else index[:, :, 1:]
        left = index if wrap else index[:, :, :-1]
        quads = np.stack((left[:, :-1], right[:, :-1], right[:, 1:], left[:, 1:]), -1).reshape(-1, 4)
        if material not in self.materials:
            self.materials.append(material)
        self.points.append(points.reshape(-1, 3))
        self.quads.append(quads)
        self.slots.append(np.full(len(quads), self.materials.index(material)))
        shape = (count, rows, cols)
        for store, values in ((self.tones, tone), (self.binds, bind), (self.uvs, uv)):
            store.append(np.stack([np.broadcast_to(np.asarray(v, float), shape) for v in values], -1).reshape(-1, len(values)))
        self.size += count * rows * cols

    def tube(self, path: Array, radius: ArrayLike, material: bpy.types.Material, sides: int = 6, **extra: Any) -> None:
        """Sweep a circle along one path shaped (rows, 3)."""
        ahead = _unit(np.gradient(path, axis=0))
        side = np.cross(ahead, (0., 0., 1.) if abs(ahead[:, 2]).max() < .9 else (1., 0., 0.))
        side = _unit(side)
        other = np.cross(ahead, side)
        a = np.linspace(0, tau, sides, endpoint=False)
        r = np.broadcast_to(np.asarray(radius, float), len(path))[:, None, None]
        ring = path[:, None] + r * (np.cos(a)[None, :, None] * side[:, None] + np.sin(a)[None, :, None] * other[:, None])
        self.grid(ring, material, wrap=True, **extra)

    def mesh(self, name: str) -> bpy.types.Mesh:
        mesh = bpy.data.meshes.new(name)
        points, quads = np.concatenate(self.points), np.concatenate(self.quads)
        _fill(mesh, points, quads.ravel(), np.full(len(quads), 4), np.concatenate(self.slots))
        tone = mesh.attributes.new("tone", "FLOAT_COLOR", "POINT")
        tone.data.foreach_set("color", np.concatenate(self.tones).astype(np.float32).ravel())
        uv = mesh.uv_layers.new(name="UVMap")
        uv.uv.foreach_set("vector", np.concatenate(self.uvs)[quads.ravel()].astype(np.float32).ravel())
        for material in self.materials:
            mesh.materials.append(material)
        return mesh


def _fill(mesh: bpy.types.Mesh, points: Array, loops: NDArray, sizes: NDArray, slots: NDArray | None = None) -> None:
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set("vertex_index", loops.astype(np.int32))
    mesh.polygons.add(len(sizes))
    mesh.polygons.foreach_set("loop_start", (np.cumsum(sizes) - sizes).astype(np.int32))
    if slots is not None:
        mesh.polygons.foreach_set("material_index", slots.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(sizes), bool))
    mesh.update(calc_edges=True)


_stock: dict[str, dict[str, bpy.types.Mesh]] = {}


def stock(folder: str, **look: float) -> dict[str, bpy.types.Mesh]:
    """Meshes of one asset folder by short name, with their materials."""
    key = f"{folder}{sorted(look.items())}"
    cached = _stock.get(key)
    if cached and all(_alive(m) for m in cached.values()):
        return cached
    out: dict[str, bpy.types.Mesh] = {}
    with np.load(ASSETS / folder / "mesh.npz", allow_pickle=False) as data:
        for name in sorted(k[:-3] for k in data.files if k.endswith("/co")):
            low, span = data[f"{name}/box"]
            points = data[f"{name}/co"] / 65535. * span + low
            loops, sizes = np.cumsum(data[f"{name}/loop"]), data[f"{name}/size"].astype(np.int32)
            # Rows repeat a vertex once per seam side. Sharing it again keeps smooth shading. The stored numbers skip
            # vertices without faces, so they are renumbered.
            _, first, weld = np.unique(np.cumsum(data[f"{name}/weld"]), return_index=True, return_inverse=True)
            mesh = bpy.data.meshes.new(f"{folder} {name}")
            _fill(mesh, points[first], weld[loops], sizes, data[f"{name}/mat"])
            low, span = data[f"{name}/uvbox"]
            layer = mesh.uv_layers.new(name="UVMap")
            layer.uv.foreach_set("vector", (data[f"{name}/uv"] / 65535. * span + low)[loops].astype(np.float32).ravel())
            for slot in str(data[f"{name}/slots"]).split("|"):
                mesh.materials.append(scanned(folder, slot, **look))
            out[name] = mesh
    _stock[key] = out
    return out


def _link(name: str, data: bpy.types.Mesh, at: Sequence[float] = (0, 0, 0), turn: float = 0., scale: float = 1.) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, data)
    obj.location, obj.rotation_euler, obj.scale = at, (0, 0, turn), (scale,) * 3
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    return obj


def _span(mesh: bpy.types.Mesh) -> tuple[Array, Array]:
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    return points.min(0).astype(float), points.max(0).astype(float)


# ---------------------------------------------------------------- instances

def _instancer(protos: Sequence[bpy.types.Mesh], name: str) -> bpy.types.NodeTree:
    """Node group that puts the numbered prototypes on the points of a mesh."""
    shelf = bpy.data.collections.new(f"{name} prototypes")
    for i, mesh in enumerate(protos):
        # Collection children sort by name, and the index picks in that order.
        shelf.objects.link(bpy.data.objects.new(f"{i:03} {name}", mesh))
    tree = bpy.data.node_groups.new(f"{name} instancer", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    start, end = _new("NodeGroupInput", tree), _new("NodeGroupOutput", tree)
    source = _new("GeometryNodeCollectionInfo", tree, transform_space="ORIGINAL")
    source.inputs[0].default_value = shelf
    source.inputs[1].default_value = source.inputs[2].default_value = True
    place = _new("GeometryNodeInstanceOnPoints", tree)
    place.inputs["Pick Instance"].default_value = True

    def read(name: str, kind: str) -> bpy.types.NodeSocket:
        node = _new("GeometryNodeInputNamedAttribute", tree, data_type=kind)
        node.inputs[0].default_value = name
        return next(s for s in node.outputs if s.enabled)

    turn = _new("FunctionNodeEulerToRotation", tree)
    lean = _new("FunctionNodeEulerToRotation", tree)
    both = _new("FunctionNodeRotateRotation", tree, rotation_space="GLOBAL")
    for a, b in ((start.outputs[0], place.inputs["Points"]), (source.outputs[0], place.inputs["Instance"]),
                 (read("kind", "INT"), place.inputs["Instance Index"]), (read("turn", "FLOAT_VECTOR"), turn.inputs[0]),
                 (read("lean", "FLOAT_VECTOR"), lean.inputs[0]), (turn.outputs[0], both.inputs[0]),
                 (lean.outputs[0], both.inputs[1]), (both.outputs[0], place.inputs["Rotation"]),
                 (read("size", "FLOAT_VECTOR"), place.inputs["Scale"]), (place.outputs[0], end.inputs[0])):
        tree.links.new(a, b)
    return tree


def _set(mesh: bpy.types.Mesh, name: str, values: Array, kind: str = "FLOAT_VECTOR") -> None:
    layer = mesh.attributes.get(name) or mesh.attributes.new(name, kind, "POINT")
    if kind == "INT":
        layer.data.foreach_set("value", values.astype(np.int32))
    else:
        layer.data.foreach_set("vector", values.astype(np.float32).ravel())


@dataclass
class _Scatter:
    """Instances whose tilt follows the wind. Speeds are per copy so neighbours fall out of step."""

    mesh: bpy.types.Mesh
    points: Array
    phase: Array
    lean: float
    flutter: float
    world: Matrix
    carry: Callable[[Array, float], Array] | None = None

    def sway(self, t: float, garden: Garden) -> None:
        ground = self.points @ np.array(self.world.to_3x3()).T + np.array(self.world.translation)
        local = np.array(self.world.to_quaternion().inverted() @ Vector((*garden.toward, 0)))
        push = garden.gust(ground[:, 0], ground[:, 1], t, .12)
        axis = np.array((-local[1], local[0], 0.))
        beat = np.sin(tau * (1.1 + .9 * self.phase) * t + 40 * self.phase)
        cross = np.sin(tau * (.8 + .7 * self.phase) * t + 71 * self.phase)
        amount = garden.force * (self.lean * push + self.flutter * push * beat)
        lean = amount[:, None] * axis + (garden.force * self.flutter * .6 * push * cross)[:, None] * local
        _set(self.mesh, "lean", lean)
        if self.carry is not None:
            self.mesh.vertices.foreach_set("co", (self.points + self.carry(self.points, t)).astype(np.float32).ravel())
        self.mesh.update()


@dataclass
class _Limbs:
    """A modelled palm. Bind columns: limb index, reach along the limb, flap along the leaflet, phase."""

    mesh: bpy.types.Mesh
    rest: Array
    bind: Array
    tall: Array
    height: float
    chance: Array
    at: Array
    local: Matrix

    def sway(self, t: float, garden: Garden) -> None:
        limb = self.bind[:, 0].astype(int)
        reach, flap, phase = self.bind[:, 1], self.bind[:, 2], self.bind[:, 3]
        wind = np.array(self.local @ Vector((*garden.toward, 0)))
        across = np.array((-wind[1], wind[0], 0.))
        r = self.chance
        gust = garden.gust(self.at[0] + 3 * r, self.at[1] - 2 * r, t, .5)
        # Fronds fold away from strong wind, so the bend grows more slowly than the wind speed.
        force = garden.force**.7
        push = force * gust * (.075 + .012 * np.sin(tau * (.34 + .14 * r) * t + 30 * r))
        lift = force * (.013 * gust * np.sin(tau * (.45 + .18 * r) * t + 55 * r) + .012 * np.sin(tau * .27 * t + 9 * r))
        side = force * .012 * gust * np.sin(tau * (.33 + .16 * r) * t + 77 * r)
        flutter = force * np.sin(tau * (1.1 + .8 * phase) * t + 44 * phase + 2.5 * reach) * (.5 + .5 * gust[limb])
        bend = (reach**1.7)[:, None]
        move = bend * (push[limb][:, None] * wind + side[limb][:, None] * across + lift[limb][:, None] * np.array((0, 0, 1.)))
        curl = np.maximum(flap, 0)**1.4
        move += (curl * flutter)[:, None] * np.array((0, 0, .055)) + (curl * force * .17)[:, None] * wind
        main = force * (.009 + .006 * np.sin(tau * .21 * t + 6 * r[0]) + .002 * np.sin(tau * .63 * t))
        move += (main * self.height * (np.clip(self.tall, 0, None) / self.height)**2)[:, None] * wind
        self.mesh.vertices.foreach_set("co", (self.rest + move).astype(np.float32).ravel())
        self.mesh.update()


# ---------------------------------------------------------------- palms

@dataclass(frozen=True)
class _Species:
    fronds: int
    length: float          # metres for a 10 m palm
    leaflets: int          # per side
    leaflet: float         # share of the frond length
    width: float
    raise_: float          # how far leaflets rise out of the frond plane, radians
    stiff: float
    trunk: float
    greens: tuple[tuple[float, float, float], ...]


_COCONUT = _Species(27, 4.9, 92, .185, .042, .16, .55, .135,
                    ((.045, .095, .012), (.075, .135, .018), (.105, .165, .026), (.135, .17, .030)))
_DATE = _Species(64, 3.6, 74, .125, .026, .55, .93, .235, ((.070, .115, .030), (.100, .150, .038), (.135, .165, .042)))
_ARECA = _Species(16, 1.7, 38, .24, .030, .30, .75, .02, ((.085, .165, .018), (.13, .21, .026), (.20, .24, .035)))
DETAIL = {"aerial": 0, "far": 1, "near": 2}
SPECIES = {"coconut": _COCONUT, "date": _DATE, "areca": _ARECA}


def _fronds(sheaf: _Sheaf, rng: np.random.Generator, kind: _Species, heart: Array, length: float, level: int) -> Array:
    """Add the crown and return one chance value per limb."""
    fine = level == 2
    count = max(10, int(kind.fronds * (.78, .82, 1.)[level]))
    per_side = max((13, 20, 14)[level], int(kind.leaflets * (.40, .5, 1.)[level]))
    rows, steps = ((7, 2), (11, 4), (25, 6))[level]
    blade = _blade(f"{'coconut' if kind is _COCONUT else 'date' if kind is _DATE else 'areca'} leaflets", kind.greens)
    rib = _plain("palm rachis", (.20, .21, .05), (.33, .30, .09), scale=30, rough=.45, stretch=(1, 1, 1), by_age=(.24, .15, .07))
    limbs = [.5]
    for i in range(count):
        order = i / max(1, count - 1)                     # 0 is the youngest spear, 1 the oldest frond
        chance = rng.random()
        limbs.append(chance)
        azimuth = i * 2.39996 + rng.normal(0, .12)
        age = float(np.clip((order - .86) / .14, 0, 1)) * rng.uniform(.35, 1.)
        if kind is _DATE:
            start, fall = 1.45 - 2.1 * order, .35 + .35 * order
        elif kind is _ARECA:
            start, fall = 1.42 - .75 * order + rng.normal(0, .08), 1.0 + .35 * order
        else:
            start, fall = 1.45 - 1.95 * order**1.1 + rng.normal(0, .07), .75 + .75 * sin(pi * min(1, order * 1.1))
        if age > .75 and kind is _COCONUT:
            start, fall = -.95 + rng.normal(0, .1), .45
        size = length * (.62 + .38 * min(1, order * 5)) * rng.uniform(.9, 1.06) * (1 - .12 * age)
        u = np.linspace(0, 1, rows)
        pitch = start - fall * u**1.5
        outward = np.array((cos(azimuth), sin(azimuth), 0.))
        ahead = np.cos(pitch)[:, None] * outward + np.sin(pitch)[:, None] * np.array((0, 0, 1.))
        bow = rng.normal(0, .10)
        side0 = np.array((-sin(azimuth), cos(azimuth), 0.))
        ahead = _unit(ahead + (bow * u**1.5)[:, None] * side0)
        step = np.zeros((rows, 3))
        step[1:] = (ahead[1:] + ahead[:-1]) / 2 * size / (rows - 1)
        foot = heart + outward * (.09 if kind is not _ARECA else .05) + np.array((0, 0, -.30 * order if kind is not _ARECA else 0.))
        spine = foot + np.cumsum(step, 0)
        roll = rng.normal(0, .25) + rng.choice((-1, 1)) * rng.uniform(.25, 1.0) * u**1.4 * (1.3 if kind is _COCONUT else .4)
        flat = _unit(np.cross((0., 0., 1.), ahead) + 1e-6 * side0)
        above = np.cross(ahead, flat)
        across = np.cos(roll)[:, None] * flat + np.sin(roll)[:, None] * above
        up = np.cross(ahead, across)
        # The petiole is a wide channel at the trunk and thins to a wire.
        wide = (.050 * (1 - u)**1.6 + .0045 + .045 * np.exp(-u * 26)) * length / 4.9 * (1 if kind is not _ARECA else .8)
        thick = wide * np.clip(.35 + .5 * u * 3, .35, .8)
        ring = np.array(((1, .15), (.55, .55), (0, .25), (-.55, .55), (-1, .15), (-.6, -.7), (0, -1), (.6, -.7))
                        if fine else ((1, .3), (-1, .3), (0, -1)))
        tube = spine[:, None] + (ring[:, 0] * wide[:, None])[..., None] * across[:, None] + (ring[:, 1] * thick[:, None])[..., None] * up[:, None]
        limb = float(i + 1)
        sheaf.grid(tube, rib, wrap=True, tone=(age, u[None, :, None], chance, .5), bind=(limb, u[None, :, None] * size, 0., chance))
        # Leaflets on both sides, jittered so the two ranks never line up.
        bare = .16 if kind is _COCONUT else .10
        for hand in (-1, 1):
            at = np.sort(np.clip(np.linspace(bare, .995, per_side) + rng.normal(0, .35 / per_side, per_side), bare, 1.))
            base = np.stack([np.interp(at, u, spine[:, k]) for k in range(3)], -1)
            fwd, out, top = (_unit(np.stack([np.interp(at, u, v[:, k]) for k in range(3)], -1)) for v in (ahead, across, up))
            rise = np.interp(at, (bare, .45, 1.), (.62, 1., .42)) if kind is not _DATE else np.interp(at, (bare, .3, 1.), (.7, 1., .45))
            long = kind.leaflet * size * rise * rng.normal(1, .05, per_side)
            torn = rng.random(per_side) < (.05 + .25 * age)
            long = np.where(torn, long * rng.uniform(.35, .8, per_side), long)
            open_ = np.interp(at, (bare, .5, 1.), (1.25, 1.0, .38)) + rng.normal(0, .05, per_side)
            tilt = kind.raise_ + rng.normal(0, .10, per_side) - .5 * age
            way = np.cos(open_)[:, None] * fwd + np.sin(open_)[:, None] * (np.cos(tilt)[:, None] * out * hand + np.sin(tilt)[:, None] * top)
            v = np.linspace(0, 1, steps)
            weight = (1 - kind.stiff) * (1.5 + 1.0 * rng.random(per_side)) * (long / (kind.leaflet * length)) + .9 * age
            drop = weight[:, None] * v[None]**1.3
            heading = _unit(way[:, None] - drop[..., None] * np.array((0, 0, 1.)))
            stride = np.zeros((per_side, steps, 3))
            stride[:, 1:] = (heading[:, 1:] + heading[:, :-1]) / 2 * (long / (steps - 1))[:, None, None]
            line = base[:, None] + np.cumsum(stride, 1)
            face = _unit(np.cross(heading, fwd[:, None] * hand + 1e-6))
            wing = _unit(np.cross(face, heading))
            taper = np.interp(v, (0, .12, .45, .8, 1.), (.45, .85, 1., .62, .04)) if level else np.array((.95, .30))
            breadth = kind.width * (length / 4.9 if kind is _COCONUT else length / 3.6 if kind is _DATE else 1.) * (2.2, 1.7, 1.)[level]
            half = (breadth / 2 * taper)[None, :, None] * (.75 + .25 * rise)[:, None, None]
            fold = .55 + .3 * age
            cols = np.stack((line + half * (wing * cos(fold) + face * sin(fold)), line,
                             line + half * (-wing * cos(fold) + face * sin(fold))), 2) if fine else np.stack((line + half * wing, line - half * wing), 2)
            luck = rng.random(per_side)
            sheaf.grid(cols, blade, tone=(age, v[None, :, None], (.6 * luck + .4 * chance)[:, None, None],
                                          np.linspace(0, 1, cols.shape[2])[None, None]),
                       bind=(limb, (at * size)[:, None, None], (v[None] * long[:, None])[..., None], luck[:, None, None]))
    return np.array(limbs)


def _nuts(sheaf: _Sheaf, rng: np.random.Generator, heart: Array, count: int) -> None:
    husk = _plain("coconut husk", (.11, .15, .025), (.23, .24, .045), scale=9, rough=.5, relief=.003, by_age=(.24, .13, .05))
    stalk = _plain("coconut stalk", (.24, .17, .06), (.36, .26, .10), scale=25)
    for cluster in range(max(1, count // 4)):
        a = cluster * 2.1 + rng.uniform(0, 1)
        level = np.array((cos(a), sin(a), 0.))
        end = heart + level * rng.uniform(.30, .42) + np.array((0, 0, rng.uniform(-.55, -.32)))
        mid = heart + level * .22 + np.array((0, 0, .02))
        t = np.linspace(0, 1, 9)[:, None]
        sheaf.tube((1 - t)**2 * heart + 2 * t * (1 - t) * mid + t * t * end, np.linspace(.022, .010, 9), stalk, 6)
        ripe = rng.random()
        for _ in range(int(rng.integers(3, 7))):
            center = end + rng.normal(0, (.11, .11, .09))
            radius = rng.uniform(.085, .115)
            polar, around = np.linspace(.02, pi - .02, 13)[:, None], np.linspace(0, tau, 20, endpoint=False)[None]
            bulge = 1 + .055 * np.cos(3 * around) * np.sin(polar)
            shape = np.stack((np.sin(polar) * np.cos(around) * bulge, np.sin(polar) * np.sin(around) * bulge,
                              1.22 * np.broadcast_to(np.cos(polar), (13, 20))), -1) * radius
            shape = shape @ _turned(rng.uniform(-.6, .6, (1, 3)))[0].T
            sheaf.grid(shape + center, husk, wrap=True, tone=(np.clip(ripe * 1.4 - .4, 0, 1), 0., 0., .5))


def _palm(name: str, species: str, height: float, lean: float, seed: int, level: int) -> tuple[bpy.types.Mesh, Array, Array, Array, Array]:
    rng, fine = np.random.default_rng(seed), level == 2
    kind, sheaf = SPECIES[species], _Sheaf()
    grown = float(np.clip(.62 + .042 * height, .62, 1.12))
    if species == "areca":
        length = kind.length * height / 2.
        limbs = _fronds(sheaf, rng, kind, np.array((0, 0, .02)), length, level)
        mesh = sheaf.mesh(name)
        points, bind = np.concatenate(sheaf.points), np.concatenate(sheaf.binds)
        return mesh, points, bind, np.zeros(len(points)), limbs
    rows, sides = (max(30, int(height / .075)), 28) if fine else ((8, 6), (14, 9))[level]
    t = np.linspace(0, 1, rows)
    away = rng.uniform(0, tau)
    curve = lean * (1.25 * t - .25 * t**2.4) if species == "coconut" else lean * t
    wobble = .05 * height / 9 * np.sin(t * 5 + away)
    path = np.stack((curve, wobble - wobble[0], height * t), -1)
    z = height * t
    girth = kind.trunk * grown * (1.08 - .30 * t + .75 * np.exp(-z / .28) + .10 * np.exp(-((t - 1) / .04)**2))
    a = np.linspace(0, tau, sides + 1)
    ring_height = .095
    scar = (np.mod(z[:, None] / ring_height + .04 * np.sin(a)[None], 1.)**4) * .035
    flare = np.exp(-z / .22)[:, None] * (.10 * np.sin(a * 7 + 1)[None] + .07 * np.sin(a * 13 + 4 + z[:, None] * 3))
    radius = girth[:, None] * (1 + scar + flare + .025 * np.sin(2 * a + 3 * t[:, None]))
    trunk = path[:, None] + np.stack((radius * np.cos(a), radius * np.sin(a), np.broadcast_to(0., radius.shape)), -1)
    heart = path[-1] + np.array((0, 0, .12))
    around = 2 * pi * kind.trunk * grown
    if species == "coconut":
        sheaf.grid(trunk, _bark(), uv=(a[None, None] / tau, (z / (2 * around) * 1.25)[None, :, None]))
    else:
        husk = _plain("date trunk", (.10, .062, .035), (.24, .165, .10), scale=18, rough=.85, relief=.012, stretch=(1, 1, .35))
        sheaf.grid(trunk, husk)
        if fine:
            # Old leaf bases spiral up the trunk as overlapping wedges.
            n = int(height * 62)
            k = np.arange(n)
            up = k / n * height
            turn = k * 2.39996
            r = np.interp(up, z, girth) * .93
            foot = np.stack((np.interp(up, z, path[:, 0]) + r * np.cos(turn), np.interp(up, z, path[:, 1]) + r * np.sin(turn), up), -1)
            out = np.stack((np.cos(turn), np.sin(turn), np.zeros(n)), -1)
            side = np.stack((-np.sin(turn), np.cos(turn), np.zeros(n)), -1)
            s = rng.uniform(.8, 1.2, n)[:, None]
            rows4 = []
            for w, o, h in ((.085, 0., -.05), (.080, .045, .03), (.055, .085, .09), (.03, .06, .125), (.01, .0, .11)):
                center = foot + out * o * s + np.array((0, 0, h)) * s
                rows4.append(np.stack((center - side * w * s, center + out * .018 * s, center + side * w * s), 1))
            sheaf.grid(np.stack(rows4, 1), husk, bind=(0., 0., 0., 0.))
    if fine:
        # Woven leaf sheaths wrap the top of the trunk.
        cloth = _plain("palm fibre", (.10, .060, .028), (.25, .165, .085), scale=60, rough=.9, relief=.006, stretch=(1, 1, .3))
        ts = np.linspace(-.55, .35, 12)
        loose = girth[-1] * (1.05 + .45 * np.exp(-((ts - .02) / .28)**2))
        b = np.linspace(0, tau, 30, endpoint=False)
        ragged = 1 + .10 * np.sin(b * 5 + 2)[None] + .06 * np.sin(b * 11 + ts[:, None] * 14)
        body = heart + np.stack((loose[:, None] * ragged * np.cos(b), loose[:, None] * ragged * np.sin(b),
                                 np.broadcast_to(ts[:, None], (12, 30))), -1)
        body[-1] = heart + np.array((0, 0, .33))
        sheaf.grid(body, cloth, wrap=True)
        if species == "coconut":
            _nuts(sheaf, rng, heart, int(rng.integers(9, 18)))
    limbs = _fronds(sheaf, rng, kind, heart, kind.length * grown, level)
    mesh = sheaf.mesh(name)
    points, bind = np.concatenate(sheaf.points), np.concatenate(sheaf.binds)
    tall = np.where(bind[:, 0] > 0, height, points[:, 2])
    return mesh, points, bind, tall, limbs


# ---------------------------------------------------------------- grass and flowers

def _turf(name: str, rng: np.random.Generator, radius: float, blades: int, height: float, *, width: float = .0034,
          dry: float = .12, material: bpy.types.Material) -> bpy.types.Mesh:
    """One patch of modelled grass blades. Clumps lean together, and some blades are dead."""
    sheaf = _Sheaf()
    clumps = max(3, blades // 26)
    r, a = radius * np.sqrt(rng.random(clumps)), rng.uniform(0, tau, clumps)
    home = np.stack((r * np.cos(a), r * np.sin(a)), -1)
    which = rng.integers(0, clumps, blades)
    foot = home[which] + rng.normal(0, radius * .055, (blades, 2))
    way = rng.uniform(0, tau, clumps)[which] + rng.normal(0, 1.1, blades)
    tall = height * np.clip(rng.lognormal(0, .32, blades) * rng.uniform(.75, 1.2, clumps)[which], .3, 2.2)
    bend = rng.uniform(.25, 1.25, blades)
    dead = (rng.random(blades) < dry) * rng.uniform(.7, 1., blades)
    v = np.linspace(0, 1, 5)
    pitch = pi / 2 - .12 * rng.random(blades)[:, None] - bend[:, None] * v[None]**1.4 - dead[:, None] * .5
    level = np.stack((np.cos(way), np.sin(way), np.zeros(blades)), -1)
    ahead = np.cos(pitch)[..., None] * level[:, None] + np.sin(pitch)[..., None] * np.array((0, 0, 1.))
    line = np.zeros((blades, 5, 3))
    line[:, 1:] = np.cumsum((ahead[:, 1:] + ahead[:, :-1]) / 2 * (tall / 4)[:, None, None], 1)
    line[..., :2] += foot[:, None]
    line[..., 2] -= .008
    twist = way + pi / 2 + rng.normal(0, .5, blades)
    side = np.stack((np.cos(twist), np.sin(twist), np.zeros(blades)), -1)[:, None]
    half = (width * rng.uniform(.7, 1.4, blades))[:, None] * np.array((.8, 1., .9, .6, .03)) / 2
    cols = np.stack((line - half[..., None] * side, line + half[..., None] * side), 2)
    chance = np.clip(rng.uniform(0, 1, clumps)[which] * .6 + rng.random(blades) * .4, 0, 1)
    sheaf.grid(cols, material, tone=(dead[:, None, None], v[None, :, None] * .93, chance[:, None, None], np.array((.2, .8))[None, None]))
    return sheaf.mesh(name)


GREENS = {
    "meadow": ((.055, .105, .014), (.085, .150, .020), (.120, .185, .028), (.150, .190, .040)),
    "lawn": ((.050, .115, .014), (.080, .160, .020), (.105, .185, .026)),
    "dry": ((.16, .16, .045), (.24, .20, .07), (.32, .25, .11)),
    "dune": ((.105, .145, .045), (.155, .185, .060), (.23, .22, .085)),
}


def _grass_paint(style: str) -> bpy.types.Material:
    return _blade(f"{style} grass", GREENS[style], dry=(.36, .27, .13), rough=.48, rib=0., through=.42, tips=1.02)


def _flower(name: str, rng: np.random.Generator, kind: str) -> bpy.types.Mesh:
    """One blossom facing +Z, about its real size in metres."""
    sheaf = _Sheaf()
    looks = {
        "hibiscus": (5, .062, .92, .55, ((.14, .004, .012), (.62, .012, .022), (.70, .035, .03))),
        "hibiscus_yellow": (5, .060, .92, .55, ((.30, .012, .012), (.80, .42, .02), (.85, .50, .05))),
        "plumeria": (5, .036, .62, .35, ((.80, .42, .02), (.86, .80, .62), (.88, .86, .82))),
        "bougainvillea": (3, .024, .95, 1.0, ((.45, .02, .16), (.55, .015, .22), (.62, .03, .28))),
    }
    count, long, wide, cup, colors = looks[kind]
    paint = _petal(f"{kind} petals", *colors)
    u, w = np.linspace(0, 1, 9), np.linspace(-1, 1, 7)
    for i in range(count):
        a = i * tau / count + rng.normal(0, .05)
        size = long * rng.uniform(.94, 1.06)
        half = size * wide * (.12 + np.sin(np.clip(u, 0, .97)**.85 * pi * .86) ** .8) * .5
        if kind == "bougainvillea":
            half = size * .42 * np.sin(np.clip(u * .97 + .03, 0, 1) * pi)**.7
        rise = cup * (1 - .9 * u) + .10 * np.sin(5 * u + rng.uniform(0, 6))
        radial = np.concatenate(([0], np.cumsum(np.cos((rise[1:] + rise[:-1]) / 2) * size / 8)))
        lift = np.concatenate(([0], np.cumsum(np.sin((rise[1:] + rise[:-1]) / 2) * size / 8)))
        ruffle = (.07 if kind.startswith("hib") else .015) * size * (u[:, None]**2) * np.sin(w[None] * 7 + 4 * u[:, None] + rng.uniform(0, 6))
        lap = .12 * size * w[None] * np.sin(pi * u)[:, None]     # each petal tucks under the next
        x, y, z = np.broadcast_arrays(radial[:, None], half[:, None] * w[None], lift[:, None] + ruffle + lap + .02 * size * w[None]**2)
        body = np.stack((x * cos(a) - y * sin(a), x * sin(a) + y * cos(a), z), -1)
        sheaf.grid(body, paint, tone=(0., u[None, :, None], rng.random(), (w * .5 + .5)[None, None]))
    if kind.startswith("hib"):
        gold = _plain("hibiscus stamen", (.62, .30, .05), (.80, .52, .10), scale=200, rough=.6)
        red = _plain("hibiscus column", (.45, .02, .03), (.6, .05, .05), scale=80, rough=.5)
        t = np.linspace(0, 1, 9)[:, None]
        path = np.array((.012, 0, .058)) * t + np.array((.012, 0, 0)) * t * t
        sheaf.tube(path, np.linspace(.0026, .0014, 9), red, 7)
        for _ in range(34):
            at = path[-1] * rng.uniform(.45, 1.)
            b, r = rng.uniform(0, tau), rng.uniform(.004, .008)
            tip = at + np.array((r * cos(b), r * sin(b), rng.uniform(0, .004)))
            sheaf.tube(np.stack((at, tip)), .0004, red, 3)
            sheaf.tube(np.stack((tip, tip + np.array((0, 0, .0022)))), .0012, gold, 5)
    elif kind == "bougainvillea":
        cream = _plain("bougainvillea tube", (.62, .56, .36), (.78, .72, .5), scale=100)
        sheaf.tube(np.stack((np.zeros(3), np.array((.001, .001, .016)))), .0016, cream, 5)
    return sheaf.mesh(name)


# Spray: leaves, leaf length, width share, twig length, droop, greens, share of turning leaves.
_SPRAYS = {
    "hibiscus": (9, .085, .72, .24, .55, ((.055, .120, .018), (.080, .165, .024), (.120, .205, .034)), .010),
    "seagrape": (8, .17, 1.05, .34, .35, ((.095, .150, .030), (.135, .200, .040), (.19, .225, .055)), .025),
    "ficus": (13, .07, .48, .26, .5, ((.035, .085, .014), (.058, .125, .020), (.095, .175, .030)), .006),
    "frangipani": (11, .24, .27, .16, .45, ((.065, .125, .024), (.095, .175, .030), (.135, .205, .040)), .015),
}


def _spray(name: str, rng: np.random.Generator, value: float = 1.) -> bpy.types.Mesh:
    """A twig of modelled broad leaves growing up +Z from its foot."""
    count, long, wide, twig, droop, greens, turning = _SPRAYS[name]
    greens = [(r * value, g * value, b * value) for r, g, b in greens]
    sheaf = _Sheaf()
    blade = _blade(f"{name} leaves" + (f" {value}" if value != 1 else ""), greens, dry=(.34, .13, .035), rough=.36, rib=.38, through=.38, tips=1.15, feather=True)
    bark = _plain("twig bark", (.10, .075, .045), (.21, .165, .10), scale=60, rough=.8)
    t = np.linspace(0, 1, 7)
    sweep = rng.normal(0, .10, 2)
    stem = np.stack((sweep[0] * t**2 * twig * 3, sweep[1] * t**2 * twig * 3, t * twig), -1)
    sheaf.tube(stem, np.linspace(.0045, .0015, 7), bark, 5)
    at = np.linspace(.12, 1., count) if name != "frangipani" else np.linspace(.8, 1., count)
    a = np.arange(count) * 2.39996 + rng.normal(0, .25, count)
    foot = np.stack([np.interp(at, t, stem[:, k]) for k in range(3)], -1)
    level = np.stack((np.cos(a), np.sin(a), np.zeros(count)), -1)
    side = np.stack((-np.sin(a), np.cos(a), np.zeros(count)), -1)
    pitch = np.interp(at, (0, 1), (.25, 1.05)) + rng.normal(0, .18, count)
    v = np.linspace(0, 1, 8)
    stalk = .16
    bend = pitch[:, None] - droop * (.6 + .8 * rng.random(count))[:, None] * v[None]**1.4 * 1.6
    ahead = np.cos(bend)[..., None] * level[:, None] + np.sin(bend)[..., None] * np.array((0, 0, 1.))
    size = long * rng.uniform(.72, 1.12, count) * np.interp(at, (0, .7, 1), (1, 1, .72))
    line = foot[:, None] + np.concatenate((np.zeros((count, 1, 3)), np.cumsum(ahead[:, 1:] * (size * (1 + stalk) / 7)[:, None, None], 1)), 1)
    inner = np.clip((v * (1 + stalk) - stalk), 0, 1)
    round_ = np.sin(pi * inner**(.72 if name != "seagrape" else .9))**(.62 if name == "seagrape" else .85)
    half = (size * wide / 2)[:, None] * np.maximum(round_, .015)[None]
    w = np.linspace(-1, 1, 5)
    over = np.cross(ahead, side[:, None])
    roll = rng.normal(0, .3, count)
    out = np.cos(roll)[:, None, None] * side[:, None] + np.sin(roll)[:, None, None] * over
    up = np.cross(out, ahead)
    cup = rng.uniform(.10, .38, count)[:, None, None] * w[None, None]**2 + .05 * np.sin(9 * v[None, :, None] + 5 * rng.random((count, 1, 1))) * w
    cols = line[:, :, None] + half[..., None, None] * (w[None, None, :, None] * out[:, :, None] + cup[..., None] * up[:, :, None])
    old = (rng.random(count) < turning) * rng.uniform(.6, 1., count)
    sheaf.grid(cols, blade, tone=(old[:, None, None], (inner * .9)[None, :, None], rng.random(count)[:, None, None], (w * .5 + .5)[None, None]))
    return sheaf.mesh(f"{name} spray")


def clover(stems: int = 15, length: float = .22, seed: int = 4) -> bpy.types.Object:
    """A hand-picked bunch of red clover. Stems start at the origin, where a hand holds them, and grow along +Z."""
    rng = np.random.default_rng(seed)
    sheaf = _Sheaf()
    leaf = _blade("clover leaves", ((.085, .185, .030), (.120, .235, .038), (.160, .275, .055)), rough=.5, rib=.7, through=.4, tips=1.2)
    stalk = _plain("clover stalk", (.19, .30, .06), (.28, .36, .10), scale=40, rough=.55)
    bloom = _petal("clover bloom", (.78, .60, .62), (.62, .16, .30), (.72, .24, .42))
    t = np.linspace(0, 1, 9)
    v, w = np.linspace(0, 1, 6), np.linspace(-1, 1, 5)
    for i in range(stems):
        a, wide = i * 2.39996, .055 * ((i + .5) / stems)**.5
        tall = length * rng.uniform(.74, 1.02)
        low = rng.uniform(.03, .06)
        path = np.stack((cos(a) * wide * t**1.7 + rng.normal(0, .004) * np.sin(pi * t), sin(a) * wide * t**1.7 + rng.normal(0, .004) * np.sin(pi * t),
                         -low + (tall + low) * t), -1)
        path[:, :2] += .004 * np.array((cos(a), sin(a))) * (1 - t)[:, None]
        sheaf.tube(path, np.linspace(.0017, .0011, 9), stalk, 5)
        tip, up = path[-1], _unit(path[-1] - path[-2])
        side = _unit(np.cross(up, (sin(a), -cos(a), .2)))
        other = np.cross(up, side)
        if i % 4 == 1:
            # A globe of narrow florets, the lowest already drooping.
            count = 70
            z = 1 - 1.75 * (np.arange(count) + .5) / count
            b = np.arange(count) * 2.39996
            flat = np.sqrt(1 - z * z)
            out = (flat * np.cos(b))[:, None] * side + (flat * np.sin(b))[:, None] * other + z[:, None] * up
            root = tip + up * .009 + out * .0025
            spread = _unit(np.cross(out, up + 1e-3))
            size = rng.uniform(.0085, .0115, count)
            r = np.linspace(0, 1, 4)
            blade = (root[:, None, None] + (r[None, :, None, None] * size[:, None, None, None]) * out[:, None, None]
                     + (np.array((-1., 0., 1.))[None, None, :, None] * .0015 * np.array((.5, .8, 1., .25))[None, :, None, None]) * spread[:, None, None]
                     + (r[None, :, None, None]**2 * .0022) * up)
            sheaf.grid(blade, bloom, tone=(0., r[None, :, None], rng.random(count)[:, None, None], np.array((0., .5, 1.))[None, None]))
            continue
        for k in range(3):
            b = k * tau / 3 + rng.normal(0, .15)
            ahead = _unit(cos(b) * side + sin(b) * other + up * rng.uniform(.05, .5))
            across = _unit(np.cross(up, ahead))
            size = rng.uniform(.026, .038)
            half = size * .42 * np.sin(pi * np.clip(v * .90 + .02, 0, 1)**.8)**.7
            body = (tip + (v * size)[:, None, None] * ahead + (half[:, None] * w[None])[..., None] * across
                    + (.16 * half[:, None] * w[None]**2 - .10 * size * v[:, None]**2)[..., None] * up)
            sheaf.grid(body, leaf, tone=(0., (v * .85)[None, :, None], rng.random(), (w * .5 + .5)[None, None]))
    return _link("Clover bunch", sheaf.mesh("Clover bunch"))


def aerial_trees(count: int = 7, seed: int = 1, leafage: int = 2050) -> list[bpy.types.Mesh]:
    """Broadleaf trees 8 to 18 m tall for views from the air, each under 5000 triangles.

    The trunk base is at the origin. Leaves are modelled quads gathered in clumps on a branching crown. More leafage
    gives smaller leaves over the same crown, for trees seen from 50 to 200 m.
    """
    looks = (("dome", 12.), ("umbrella", 10.), ("tall", 18.), ("lobed", 15.), ("dome", 8.), ("tall", 14.), ("lobed", 11.), ("umbrella", 16.))
    greens = (((.030, .066, .012), (.060, .112, .018), (.110, .165, .028)), ((.045, .080, .014), (.090, .140, .024), (.150, .190, .038)),
              ((.024, .056, .014), (.046, .094, .020), (.085, .135, .028)))
    bark = _plain("forest bark", (.075, .058, .042), (.19, .155, .115), scale=5, rough=.9, relief=.02)
    trees = []
    for i in range(count):
        rng = np.random.default_rng((seed, i))
        form, height = looks[i % len(looks)]
        sheaf, blade = _Sheaf(), _blade(f"forest leaves {i % 3}", greens[i % 3], rough=.58, rib=0., through=.34, tips=1.2)
        wide = height * {"dome": .52, "umbrella": .68, "tall": .30, "lobed": .46}[form]
        deep = height * {"dome": .30, "umbrella": .13, "tall": .40, "lobed": .28}[form]
        middle = np.array((*rng.normal(0, .03 * height, 2), height - deep))
        t = np.linspace(0, 1, 6)[:, None]
        sheaf.tube(np.concatenate((t[:, :1] * middle[0], t * middle[1], t * middle[2]), 1), np.linspace(.030, .012, 6) * height, bark, 7)
        clumps = 34
        a = np.arange(clumps) * 2.39996 + rng.normal(0, .3, clumps)
        c = np.clip(np.linspace(.98, -.35, clumps) + rng.normal(0, .08, clumps), -.5, 1)
        out = np.stack((np.cos(a) * np.sqrt(1 - c * c), np.sin(a) * np.sqrt(1 - c * c), c), -1)
        lump = 1 + (.34 if form == "lobed" else .18) * np.sin(a * 2 + rng.uniform(0, 6)) * np.sqrt(1 - c * c) + rng.normal(0, .09, clumps)
        heart = middle + out * np.array((wide, wide, deep)) * lump[:, None] * .82
        for k in range(0, clumps, 3):
            sheaf.tube(np.stack((middle * np.array((1, 1, .72)), (middle * .9 + heart[k]) / 2, heart[k])), np.array((.009, .006, .002)) * height, bark, 4)
        leaves = leafage // clumps
        n = clumps * leaves
        which = np.repeat(np.arange(clumps), leaves)
        puff = _unit(rng.normal(0, 1, (n, 3)) + out[which] * .8 + np.array((0, 0, .35)))
        reach = np.array((.30, .30, .20)) * wide * rng.uniform(.75, 1.25, clumps)[which][:, None]
        at = heart[which] + puff * reach * rng.uniform(.55, 1.05, n)[:, None]
        face = _unit(puff + rng.normal(0, .45, (n, 3)) + np.array((0, 0, .5)))
        basis = _turned(_upright(face, rng.uniform(0, tau, n)))
        size = (.022 + .0012 * height) * height * .62 * rng.uniform(.6, 1.25, n) * (2050 / leafage)**.5
        corner = np.array((((-.5, -.42, 0), (.5, -.42, 0)), ((-.42, .5, .12), (.42, .5, .12))))
        quads = at[:, None, None] + np.einsum("nij,rcj->nrci", basis, corner) * size[:, None, None, None]
        shade = np.clip(.25 * rng.random(n) + .75 * rng.random(clumps)[which], 0, 1)
        sheaf.grid(quads, blade, tone=(0., .3, shade[:, None, None], .2))
        trees.append(sheaf.mesh(f"aerial tree {i}"))
    return trees


def aerial_palms(count: int = 3, seed: int = 1) -> list[bpy.types.Mesh]:
    """Coconut palms 8 to 14 m tall for views from the air, each under 5000 triangles, base at the origin."""
    rng = np.random.default_rng((seed, 5))
    talls = np.linspace(8, 14, max(1, count))
    return [_palm(f"aerial palm {i}", "coconut", float(h), float(h * rng.uniform(.05, .16)), seed * 31 + i, 0)[0] for i, h in enumerate(talls)]


def _shell(name: str, rng: np.random.Generator, spiral: bool) -> bpy.types.Mesh:
    """A sea shell about 4 cm across, lying on the ground."""
    sheaf = _Sheaf()
    paint = _plain(f"shell {name}", *(((.62, .47, .36), (.86, .78, .68)) if spiral else ((.70, .58, .50), (.90, .86, .80))),
                   scale=160, rough=.35, relief=.0006)
    if spiral:
        s, b = np.linspace(0, 1, 60), np.linspace(0, tau, 12, endpoint=False)
        turn, r = s * tau * 4.2, .0125 * (1 - s)**1.25 + .0004
        path = np.stack((r * np.cos(turn), r * np.sin(turn), .034 * s**.85), -1)
        out = np.stack((np.cos(turn), np.sin(turn), np.zeros(60)), -1)
        ring = path[:, None] + (r * .85)[:, None, None] * (np.cos(b)[None, :, None] * out[:, None] + np.sin(b)[None, :, None] * np.array((0, 0, 1.)))
        ring = ring @ _turned(np.array(((1.35, 0., rng.uniform(0, tau)),)))[0].T
        ring[..., 2] -= ring[..., 2].min() + .002
        sheaf.grid(ring, paint, wrap=True)
    else:
        v, w = np.linspace(0, 1, 9), np.linspace(-1.15, 1.15, 33)
        r = .021 * v[:, None] * (1 + .10 * np.cos(w * 2)[None] + .025 * np.cos(w * 13 * 2)[None] * v[:, None])
        dome = .0105 * np.sin(v[:, None] * pi * .93) * (1 - .45 * (w[None] / 1.15)**2) + .0006 * np.cos(w * 26)[None] * v[:, None]
        sheaf.grid(np.stack((r * np.sin(w)[None], r * np.cos(w)[None] - .01, dome + .001), -1), paint)
    return sheaf.mesh(f"{name} shell")


def _litter_leaf(rng: np.random.Generator) -> bpy.types.Mesh:
    """A fallen leaf, dry and curled."""
    sheaf = _Sheaf()
    v, w = np.linspace(0, 1, 11), np.linspace(-1, 1, 7)
    long, wide, curl = rng.uniform(.10, .17), rng.uniform(.42, .66), rng.uniform(.2, .8)
    half = long * wide / 2 * np.sin(pi * np.clip(v * .96 + .02, 0, 1)**.8)
    arch = np.sin(pi * v) * long * rng.uniform(.02, .09)
    x, y = half[:, None] * np.cos(curl * w[None] * .5) * w[None], (v - .5)[:, None] * long
    z = arch[:, None] + half[:, None] * curl * .42 * w[None]**2 + .004 * np.sin(5 * w[None] + 9 * v[:, None] + rng.uniform(0, 6))
    x, y, z = np.broadcast_arrays(x, y, z)
    dead = _blade("fallen leaves", ((.24, .13, .055), (.33, .20, .09), (.17, .095, .05)), dry=(.30, .19, .10), rough=.65, rib=.35, through=.15, tips=1.4)
    sheaf.grid(np.stack((x, y, z - z.min() + .001), -1), dead, tone=(0., v[None, :, None] * .6, rng.random(), (w * .5 + .5)[None, None]))
    return sheaf.mesh("fallen leaf")


# ---------------------------------------------------------------- garden

@dataclass
class Garden:
    seed: int = 1
    wind: float = 4.
    heading: float = 0.
    ground_at: Height | None = None
    _moving: list[_Scatter | _Limbs | _Bough] = field(default_factory=list)
    _patches: dict[str, list[bpy.types.Mesh]] = field(default_factory=dict)
    _groves: dict[str, list[bpy.types.Mesh]] = field(default_factory=dict)
    _count: int = 0

    @property
    def force(self) -> float:
        return self.wind / 5.

    @property
    def toward(self) -> tuple[float, float]:
        return cos(self.heading), sin(self.heading)

    def _rng(self) -> np.random.Generator:
        self._count += 1
        return np.random.default_rng((self.seed, self._count))

    def gust(self, x: ArrayLike, y: ArrayLike, t: float, lag: float = 0.) -> Array:
        """Wind strength around 1 as gusts travel downwind across the ground.

        `lag` is the seconds a plant takes to answer: heavy limbs follow the long swells and smooth out the ripples.
        """
        x, y = np.asarray(x, float), np.asarray(y, float)
        c, s = self.toward
        along, across = x * c + y * s, y * c - x * s
        speed = max(1.5, self.wind)
        travel = along - speed * t

        def ripple(size: float, wave: float, phase: Array) -> Array:
            slow = wave * speed * lag
            return size / hypot(1, slow) * np.sin(travel * wave + phase + atan(slow))

        return 1. + ripple(.32, .37, .5 * np.sin(across * .23)) + ripple(.19, .91, across * .31 + 1.7) + ripple(.14, 2.3, .7 - across * 1.1)

    def sway(self, seconds: float) -> None:
        """Pose every plant for a time in seconds."""
        for item in self._moving:
            item.sway(seconds, self)

    def _z(self, x: ArrayLike, y: ArrayLike) -> Array:
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        return np.zeros(x.shape) if self.ground_at is None else np.asarray(self.ground_at(x, y), float)

    def _stand(self, points: ArrayLike) -> Array:
        """Rows of x, y stand on the ground. Rows of x, y, z stay where they are."""
        points = np.atleast_2d(np.asarray(points, float))
        return points if points.shape[1] == 3 else np.column_stack((points, self._z(points[:, 0], points[:, 1])))

    def normal(self, x: ArrayLike, y: ArrayLike) -> Array:
        x, y, e = np.asarray(x, float), np.asarray(y, float), .05
        dx, dy = (self._z(x + e, y) - self._z(x - e, y)) / (2 * e), (self._z(x, y + e) - self._z(x, y - e)) / (2 * e)
        return _unit(np.stack((-dx, -dy, np.ones(np.shape(dx))), -1))

    # -- ground

    def ground(self, size: tuple[float, float], height: Height | None = None, surface: str | bpy.types.Material = "meadow", *,
               center: tuple[float, float] = (0., 0.), cells: int = 240, focus: float = 1.8, core: float = 0.) -> bpy.types.Object:
        """Ground whose cells tighten toward the centre. Later plants stand on its height.

        core is the half width in metres of a middle with even 16 mm cells, fine enough for footprints. cells then
        counts only those around it.
        """
        self.ground_at = height
        axes = []
        for middle, across in zip(center, size, strict=True):
            s = np.linspace(-1, 1, cells + 1)
            s = np.sign(s) * np.abs(s)**focus * (across / 2 - core)
            if core:
                s = np.concatenate((s[s < 0] - core, np.linspace(-core, core, round(core / .008) + 1), s[s > 0] + core))
            axes.append(middle + s)
        x, y = np.meshgrid(*axes)
        points = np.stack((x, y, self._z(x, y)), -1)
        index = np.arange(points.size // 3).reshape(x.shape)
        quads = np.stack((index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]), -1).reshape(-1, 4)
        mesh = bpy.data.meshes.new("ground")
        _fill(mesh, points.reshape(-1, 3), quads.ravel(), np.full(len(quads), 4))
        flat = mesh.uv_layers.new(name="UVMap")
        flat.uv.foreach_set("vector", points.reshape(-1, 3)[quads.ravel(), :2].astype(np.float32).ravel())
        mesh.materials.append(globals()["surface"](surface) if isinstance(surface, str) else surface)
        return _link("ground", mesh)

    # -- palms and trees

    def palm(self, at: Point, height: float = 9., *, species: str = "coconut", lean: float | None = None, turn: float | None = None,
             detail: str = "near", seed: int | None = None) -> bpy.types.Object:
        """A coconut or date palm, or an areca clump. Lean is the crown's offset in metres toward turn."""
        rng = self._rng()
        lean = rng.uniform(.05, .17) * height if lean is None else lean
        turn = rng.uniform(0, tau) if turn is None else turn
        mesh, rest, bind, tall, limbs = _palm(f"{species} palm", species, height, lean if species != "areca" else 0.,
                                              int(rng.integers(1 << 30)) if seed is None else seed, DETAIL[detail])
        obj = _link(f"{species} palm", mesh, at, turn)
        self._moving.append(_Limbs(mesh, rest, bind, tall, height, limbs, np.array(at, float), Matrix.Rotation(-turn, 3, "Z")))
        return obj

    def palms(self, points: ArrayLike, height: tuple[float, float] = (7., 11.), *, species: str = "coconut",
              detail: str = "far", variants: int = 4) -> bpy.types.Object:
        """A grove that shares a few moving palms between all points."""
        points, rng = self._stand(points), self._rng()
        key = f"{species} {detail} {variants} {height}"
        if key not in self._groves:
            made = []
            for _ in range(variants):
                tall = rng.uniform(*height)
                mesh, rest, bind, up, limbs = _palm(f"{key} grove", species, tall, rng.uniform(.04, .16) * tall,
                                                    int(rng.integers(1 << 30)), DETAIL[detail])
                self._moving.append(_Limbs(mesh, rest, bind, up, tall, limbs, points.mean(0) + rng.uniform(-9, 9, 3), Matrix.Identity(3)))
                made.append(mesh)
            self._groves[key] = made
        return self._place(f"{species} grove", self._groves[key], points, size=(.88, 1.12), rng=rng, lean=0., flutter=0.)

    def tree(self, at: Point, kind: str = "almond", height: float = 7., *, turn: float | None = None, detail: str = "near",
             value: float = 1.) -> bpy.types.Object:
        """A scanned broadleaf tree. Leaf clusters are instances that ride on the swaying wood."""
        folder, hue, shade, least = TREES[kind]
        rng = self._rng()
        turn = rng.uniform(0, tau) if turn is None else turn
        meshes = stock(folder, hue=hue, value=shade * value, vary=.2)
        wood = meshes["wood"].copy()
        clusters: list[Array] = []
        protos: list[bpy.types.Mesh] = []
        with np.load(ASSETS / folder / "mesh.npz", allow_pickle=False) as data:
            for key in sorted(k for k in data.files if k.startswith("inst:")):
                clusters.append(data[key].astype(float))
                protos.append(meshes[key[5:]])
        top = max(float(_span(wood)[1][2]), max(float(c[:, 2, 3].max()) for c in clusters))
        scale = height / top
        obj = _link(f"{kind} tree", wood, at, turn, scale)
        matrices = np.concatenate(clusters)
        kinds = np.concatenate([np.full(len(c), i) for i, c in enumerate(clusters)])
        if detail == "far":
            keep = rng.random(len(kinds)) < .42
            matrices, kinds = matrices[keep], kinds[keep]
            matrices[:, :3, :3] *= 1.55
        size = np.linalg.norm(matrices[:, :3, :3], axis=1)
        turned = matrices[:, :3, :3] / size[:, None]
        size = least + (1 - least) * size
        flipped = np.linalg.det(turned) < 0
        size[flipped, 0] *= -1
        turned[flipped, :, 0] *= -1
        chance = rng.random(4)

        def carry(points: Array, t: float) -> Array:
            """Limbs move more the farther they reach from the trunk."""
            reach = np.clip(points[:, 2] / top, 0, None)**1.6 * (.4 + np.hypot(points[:, 0], points[:, 1]) / (.5 * top))
            local = np.array(Matrix.Rotation(-turn, 3, "Z") @ Vector((*self.toward, 0)))
            slow = 1 + .5 * np.sin(tau * (.23 + .08 * chance[0]) * t + points[:, 0] * 1.3 / top + 9 * chance[1])
            bob = np.sin(tau * (.41 + .1 * chance[2]) * t + points[:, 1] * 5 / top + 9 * chance[3])
            return top * self.force * reach[:, None] * (.009 * slow[:, None] * local + .004 * bob[:, None] * np.array((0, 0, 1.)))

        rest = np.empty(len(wood.vertices) * 3, np.float32)
        wood.vertices.foreach_get("co", rest)
        self._moving.append(_Bough(wood, rest.reshape(-1, 3).astype(float), carry))
        leaves = self._place(f"{kind} leaves", protos, matrices[:, :3, 3], turns=_euler(turned), sizes=size, kinds=kinds, rng=rng,
                             lean=.10, flutter=.09, parent=obj, carry=carry)
        leaves.name = f"{kind} leaves"
        return obj

    # -- scattering

    def _place(self, name: str, protos: Sequence[bpy.types.Mesh], points: Array, *, rng: np.random.Generator, turns: Array | None = None,
               sizes: Array | None = None, size: tuple[float, float] = (.8, 1.2), kinds: Array | None = None, lean: float = .08,
               flutter: float = .06, parent: bpy.types.Object | None = None,
               carry: Callable[[Array, float], Array] | None = None) -> bpy.types.Object:
        n = len(points)
        mesh = bpy.data.meshes.new(name)
        mesh.vertices.add(n)
        mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
        if turns is None:
            turns = np.stack((np.zeros(n), np.zeros(n), rng.uniform(0, tau, n)), -1)
        if sizes is None:
            sizes = np.repeat(rng.uniform(*size, n)[:, None], 3, 1)
        _set(mesh, "turn", turns)
        _set(mesh, "size", sizes)
        _set(mesh, "lean", np.zeros((n, 3)))
        _set(mesh, "kind", rng.integers(0, len(protos), n) if kinds is None else kinds, "INT")
        obj = _link(name, mesh)
        modifier = obj.modifiers.new("Instances", "NODES")
        modifier.node_group = _instancer(protos, name)
        world = Matrix.Identity(4)
        if parent is not None:
            obj.parent = parent
            world = Matrix.LocRotScale(parent.location, parent.rotation_euler, parent.scale)
        if lean or flutter or carry:
            self._moving.append(_Scatter(mesh, points, rng.random(n), lean, flutter, world, carry))
        return obj

    def scatter(self, kind: str | Sequence[bpy.types.Mesh], points: ArrayLike, *, size: tuple[float, float] = (.8, 1.2),
                follow: float = .6, lean: float = .07, flutter: float = .05, value: float = 1.) -> bpy.types.Object:
        """Copies of a PLANTS or ROCKS entry, or of your own meshes, at rows of x, y or x, y, z.

        Follow is how far they tilt with the slope: 0 stays vertical, 1 stands on the surface normal.
        """
        points, rng = self._stand(points), self._rng()
        name = kind if isinstance(kind, str) else "scatter"
        if not isinstance(kind, str):
            protos = list(kind)
        elif kind not in ROCKS:
            protos = _pick(kind, value)
        else:
            protos, lean, flutter = [_rock(kind)], 0., 0.
        up = _unit(self.normal(points[:, 0], points[:, 1]) * follow + np.array((0, 0, 1 - follow)))
        return self._place(name, protos, points, turns=_upright(up, rng.uniform(0, tau, len(points))), size=size, rng=rng,
                           lean=lean, flutter=flutter)

    def spread(self, center: tuple[float, float], size: tuple[float, float], count: int, *, clear: Iterable[Point] = (),
               patchy: float = 0., gap: float = 0.) -> Array:
        """Random x, y rows in a box, outside the clear circles. Patchy 0..1 gathers them in drifts."""
        rng = self._rng()
        points = np.empty((0, 2))
        for _ in range(40):
            more = np.array(center) + (rng.random((count * 2, 2)) - .5) * np.array(size)
            for x, y, r in clear:
                more = more[np.hypot(more[:, 0] - x, more[:, 1] - y) > r]
            if patchy:
                field_ = .5 + .5 * fractal(more[:, 0] * .9, more[:, 1] * .9, 3, self.seed + 5) / .6
                more = more[rng.random(len(more)) < 1 - patchy + patchy * np.clip(field_ * 2 - .6, 0, 1)]
            points = np.concatenate((points, more))
            if gap:
                kept = np.empty((0, 2))
                for p in points[:count * 2]:
                    if not len(kept) or np.min(np.hypot(*(kept - p).T)) > gap:
                        kept = np.vstack((kept, p))
                points = kept
            if len(points) >= count:
                break
        return points[:count]

    # -- low plants

    def meadow(self, center: tuple[float, float], size: tuple[float, float], *, height: float = .09, style: str = "meadow",
               density: float = 1., clear: Iterable[Point] = (), flowers: float = 1., coarse: bool = False) -> None:
        """Modelled grass over a box. Coarse patches are larger and thinner, for ground beyond about 9 m."""
        rng, clear = self._rng(), list(clear)
        radius, blades, width = (.55, 620, .0085) if coarse else (.26, 520, .0036)
        key = f"{style} {height} {coarse}"
        if key not in self._patches:
            paint = _grass_paint(style)
            self._patches[key] = [_turf(f"{style} turf", rng, radius, blades, height, width=width, material=paint) for _ in range(8)]
        step = radius * 1.05 / density**.5
        nx, ny = max(1, int(size[0] / step)), max(1, int(size[1] / step))
        gx, gy = np.meshgrid((np.arange(nx) + .5) / nx - .5, (np.arange(ny) + .5) / ny - .5)
        spots = np.stack((gx.ravel() * size[0], gy.ravel() * size[1]), -1) + rng.normal(0, step * .3, (nx * ny, 2)) + center
        for x, y, r in clear:
            spots = spots[np.hypot(spots[:, 0] - x, spots[:, 1] - y) > r]
        rough = 1 + .35 * fractal(spots[:, 0] * .5, spots[:, 1] * .5, 3, self.seed)
        at = np.column_stack((spots, self._z(spots[:, 0], spots[:, 1])))
        turns = _upright(self.normal(spots[:, 0], spots[:, 1]), rng.uniform(0, tau, len(spots)))
        tall = np.stack((np.ones(len(spots)), np.ones(len(spots)), np.clip(rough, .55, 1.6)), -1) * rng.uniform(.9, 1.15, (len(spots), 1))
        self._place(f"{style} grass", self._patches[key], at, turns=turns, sizes=tall, rng=rng, lean=.10, flutter=.05)
        area = size[0] * size[1]
        if flowers and not coarse:
            for kind, each, scale in (("sorrel", 9., (.9, 1.7)), ("dandelion", .5, (.6, 1.)), ("tuft", 1.6, (.5, 1.)), ("weed", .5, (.5, .9))):
                count = int(area * each * flowers)
                if count:
                    self.scatter(kind, self.spread(center, size, count, clear=clear, patchy=.75), size=scale)

    def plant(self, kind: str, at: Point, size: float = 0., *, turn: float | None = None, which: int = 0, value: float = 1.) -> bpy.types.Object:
        """One plant from PLANTS. Size is its largest dimension in metres."""
        protos = _pick(kind, value)
        rng = self._rng()
        if kind == "moneytree":
            meshes = protos
        else:
            meshes = [protos[which % len(protos)]]
        low, high = _span(meshes[0])
        scale = size / float((high - low).max()) if size else 1.
        spin = rng.uniform(0, tau) if turn is None else turn
        n = len(meshes)
        return self._place(kind, meshes, np.repeat(np.array(at, float)[None], n, 0), turns=np.tile((0., 0., spin), (n, 1)),
                           sizes=np.full((n, 3), scale), kinds=np.arange(n), rng=rng, lean=.05, flutter=.03)

    def bush(self, at: Point, radius: float, height: float = 0., *, flower: str | None = "hibiscus", leaf: str = "hibiscus",
             blooms: int = 0, value: float = 1.) -> bpy.types.Object:
        """A rounded shrub with optional flowers. Leaf is hibiscus, seagrape, ficus, frangipani or a PLANTS key."""
        height, rng = height or radius * 1.5, self._rng()
        n = int(170 * max(.25, radius)**1.6 / .57)
        a, c = rng.uniform(0, tau, n), rng.uniform(-.05, 1, n)
        out = np.stack((np.cos(a) * np.sqrt(1 - c * c), np.sin(a) * np.sqrt(1 - c * c), c), -1)
        lumps = 1 + .22 * fractal(a * 1.6, c * 2.4, 3, int(rng.integers(999)))
        depth = rng.uniform(.62, 1., n) * lumps
        shell = out * np.array((radius, radius, height))
        points = np.array(at, float) + shell * depth[:, None]
        points[:, 2] = np.maximum(points[:, 2], at[2] + .02)
        aim = _unit(out * np.array((1., 1., .7)) + np.array((0, 0, .75)) + rng.normal(0, .22, (n, 3)))
        obj = self._place("bush", _pick(leaf, value), points, turns=_upright(aim, rng.uniform(0, tau, n)), size=(1.0, 1.6), rng=rng,
                          lean=.09, flutter=.08)
        if flower:
            m = blooms or int(9 + 26 * radius**2)
            protos = [_flower(f"{flower} blossom", rng, flower) for _ in range(3)]
            pick = rng.permutation(n)[:m]
            if flower == "bougainvillea":
                pick = rng.integers(0, n, m * 14)
            face = _unit(out[pick] + np.array((0, 0, .35)) + rng.normal(0, .3, (len(pick), 3)))
            spots = np.array(at, float) + shell[pick] * lumps[pick][:, None] * rng.uniform(1.0, 1.12, (len(pick), 1)) + rng.normal(0, .02, (len(pick), 3))
            spots[:, 2] = np.maximum(spots[:, 2], at[2] + .05)
            self._place(f"{flower} blossoms", protos, spots, turns=_upright(face, rng.uniform(0, tau, len(pick))), size=(.85, 1.15), rng=rng,
                        lean=.10, flutter=.08)
        return obj

    def hedge(self, line: Sequence[tuple[float, float]], height: float = 1.2, width: float = .6, *, leaf: str = "ficus", dense: float = 1.) -> None:
        """A clipped hedge along a line of points."""
        rng = self._rng()
        core = _plain("hedge shade", (.010, .016, .005), (.022, .032, .010), scale=7, rough=.9)
        pieces = list(pairwise(line))
        for piece, ((x0, y0), (x1, y1)) in enumerate(pieces):
            start, end = np.array((x0, y0)), np.array((x1, y1))
            long = float(np.linalg.norm(end - start))
            ahead = (end - start) / long
            side = np.array((-ahead[1], ahead[0]))
            face = 2 * height + width
            n = int(long * face * 250 * dense)
            s, p = rng.uniform(0, long, n), rng.uniform(0, face, n)
            left, top = p < height, (p >= height) & (p < height + width)
            across = np.where(left, -width / 2, np.where(top, p - height - width / 2, width / 2))
            up = np.where(left, p, np.where(top, height, face - p))
            wave = .05 * fractal(s * 1.7, p * 1.7, 3, self.seed + 3)
            out = np.stack((np.where(top, 0, np.sign(across)), np.where(top, 1., 0.)), -1)
            inset = np.where(top, rng.uniform(-.16, -.01, n), rng.uniform(-.09, .0, n)) + wave
            across, up = across + out[:, 0] * inset, up + out[:, 1] * inset
            flat = start + ahead * s[:, None] + side * across[:, None]
            points = np.column_stack((flat, self._z(flat[:, 0], flat[:, 1]) + np.maximum(up, .02)))
            normal = np.column_stack((side[0] * out[:, 0], side[1] * out[:, 0], out[:, 1] + .55)) + rng.normal(0, .3, (n, 3))
            self._place("hedge", _pick(leaf, 1. if leaf in _SPRAYS else .85), points, turns=_upright(normal, rng.uniform(0, tau, n)), size=(.45, .75), rng=rng,
                        lean=.03, flutter=.04)
            for tip, away, free in ((start, -ahead, piece == 0), (end, ahead, piece == len(pieces) - 1)):
                if not free:
                    continue
                # Its own random numbers, so that covering the ends moves no other plant.
                luck = np.random.default_rng((self.seed, self._count, piece, int(away @ ahead > 0)))
                n = int(height * width * 350 * dense)  # denser than the sides, because an end is seen straight on
                across, up = luck.uniform(-width / 2, width / 2, n), luck.uniform(0, height, n)
                deep = luck.uniform(-.09, 0, n) + .05 * fractal(across * 1.7, up * 1.7, 3, self.seed + 5)
                flat = tip + away * deep[:, None] + side * across[:, None]
                points = np.column_stack((flat, self._z(flat[:, 0], flat[:, 1]) + np.maximum(up, .02)))
                normal = np.concatenate((np.tile(away, (n, 1)), np.full((n, 1), .55)), 1) + luck.normal(0, .3, (n, 3))
                self._place("hedge end", _pick(leaf, 1. if leaf in _SPRAYS else .85), points, turns=_upright(normal, luck.uniform(0, tau, n)), size=(.45, .75), rng=luck,
                            lean=.03, flutter=.04)
            box = _Sheaf()
            rows = max(2, int(long / .5))
            along = np.linspace(.11 if piece == 0 else .04, long - (.11 if piece == len(pieces) - 1 else .04), rows)
            w, h = width / 2 - .11, height - .07
            profile = np.array(((-w, 0.), (-w, h), (w, h), (w, 0.)))
            xy = start + ahead * along[:, None, None] + side * profile[None, :, 0, None]
            base = self._z(xy[..., 0], xy[..., 1])
            shell = np.concatenate((xy, (base + profile[None, :, 1])[..., None]), -1)
            box.grid(shell, core)
            for row in (shell[0], shell[-1]):
                box.grid(np.stack((row[[0, 1]], row[[3, 2]])), core)
            _link("hedge core", box.mesh("hedge core"))

    def litter(self, center: tuple[float, float], size: tuple[float, float], *, leaves: float = 1.2, shells: float = .8, stones: float = 1.5,
               clear: Iterable[Point] = ()) -> None:
        """Fallen leaves, shells and coral chips on sand or soil. Densities are pieces per square metre."""
        rng, clear, area = self._rng(), list(clear), size[0] * size[1]
        chips = [_rock("slab", 1.25), _rock("crag", 1.5)]
        for protos, each, scale in (([_litter_leaf(rng) for _ in range(6)], leaves, (.6, 1.15)),
                                    ([_shell("fan", rng, False), _shell("spire", rng, True)], shells, (.45, 1.1)), (chips, stones, (.008, .028))):
            count = int(area * each)
            if count:
                self.scatter(protos, self.spread(center, size, count, clear=clear, patchy=.45), size=scale, follow=1., lean=0., flutter=0.)

    # -- rock and wood

    def rock(self, kind: str, at: Point, size: float = 0., *, turn: float | None = None, sink: float = .08, tilt: tuple[float, float] = (0., 0.),
             value: float = 1.) -> bpy.types.Object:
        """One scan from ROCKS, its largest side size metres long and sunk by a share of its height."""
        mesh = _rock(kind, value)
        low, high = _span(mesh)
        scale = size / float((high - low).max()) if size else 1.
        spin = self._rng().uniform(0, tau) if turn is None else turn
        middle = (low + high) / 2 * scale
        c, s = cos(spin), sin(spin)
        shift = (middle[0] * c - middle[1] * s, middle[0] * s + middle[1] * c)
        z = at[2] - low[2] * scale - sink * float(high[2] - low[2]) * scale
        obj = _link(kind, mesh, (at[0] - shift[0], at[1] - shift[1], z), spin, scale)
        obj.rotation_euler = (*tilt, spin)
        return obj

    def driftwood(self, at: Point, length: float = 2., *, turn: float | None = None, kind: str = "trunk") -> bpy.types.Object:
        """A sun-bleached trunk or branch lying on the ground."""
        folder, part = ROCKS[kind]
        meshes = stock(folder, saturation=.7, value=1.2, vary=.05, bleach=.82)
        mesh = meshes[part] if part else max(meshes.values(), key=lambda m: len(m.vertices))
        low, high = _span(mesh)
        scale = length / float((high - low).max())
        spin = self._rng().uniform(0, tau) if turn is None else turn
        return _link("driftwood", mesh, (at[0], at[1], at[2] - low[2] * scale - .12 * float(high[2] - low[2]) * scale), spin, scale)

    # -- distance

    def island(self, at: Point, radius: float = 200., peak: float = 60., *, stretch: float = 1.6, turn: float = 0., seed: int = 0,
               palms: int = 60, haze: tuple[float, float, float] = (.42, .56, .72), veil: float = 2600., cells: int = 260) -> bpy.types.Object:
        """Distant land in metres with cliffs, a beach line, forest relief and palms along the shore.

        Veil is the distance at which haze hides about 63 percent of the land. Zero leaves it clear, for scenes
        that add haze themselves.
        """
        rng = np.random.default_rng((self.seed, seed, 77))
        s = np.linspace(-1.25, 1.25, cells + 1)
        x, y = np.meshgrid(s, s)
        away = np.hypot(x, y) * (1 + .20 * fractal(x * 1.7 + seed, y * 1.7, 4, seed) + .05 * fractal(x * 7, y * 7, 3, seed + 9))
        dome = np.clip(1 - away, 0, 1)
        ridge = .5 + .5 * fractal(x * 2.1 + 3 * seed, y * 2.1, 6, seed + 3, ridged=True)
        shape = dome**.8 * (.25 + .95 * ridge * dome**.35)
        cliffs = .10 * np.clip((dome - .03) / .05, 0, 1) * np.clip(1.5 * noise(x * 2.5, y * 2.5, seed + 21), 0, 1)
        lift = np.where(away < 1, shape + cliffs, (1 - away) * .35)
        canopy = np.clip((lift - .035) / .03, 0, 1)
        grain = radius / 5.
        crowns = np.abs(noise(x * grain, y * grain, seed + 30)) + .5 * np.abs(noise(x * grain * 2.1, y * grain * 2.1, seed + 31))
        z = lift * peak + canopy * 5. * crowns
        points = np.stack((x * radius * stretch, y * radius, z), -1)
        index = np.arange((cells + 1)**2).reshape(cells + 1, cells + 1)
        keep = (lift[:-1, :-1] > -.02) | (lift[1:, 1:] > -.02)
        quads = np.stack((index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]), -1)[keep]
        mesh = bpy.data.meshes.new("island")
        _fill(mesh, points.reshape(-1, 3), quads.ravel(), np.full(len(quads), 4))
        mesh.materials.append(_land(haze, veil))
        obj = _link("island", mesh, at, turn)
        if palms:
            shore = np.argwhere((lift > .012) & (lift < .06))
            if len(shore):
                pick = shore[rng.integers(0, len(shore), palms)]
                spots = points[pick[:, 0], pick[:, 1]] @ np.array(Matrix.Rotation(turn, 3, "Z")).T + np.array(at) - np.array((0, 0, .3))
                self.palms(spots, (8., 14.), detail="far", variants=3)
        return obj


    def jungle(self, start: tuple[float, float], end: tuple[float, float], *, depth: float = 180., height: float = 60., beach: float = 14.,
               density: float = 1., palms: int = 40, seed: int = 0, veil: float = 0., haze: tuple[float, float, float] = (.42, .56, .72)) -> bpy.types.Object:
        """A forested ridge behind a beach, for views from about 50 m to 1 km.

        The waterline runs from start to end with the land on its left, and the sea is at Z 0. Veil works as in island().
        """
        rng = np.random.default_rng((self.seed, seed, 91))
        a, b = np.array(start, float), np.array(end, float)
        long = float(np.linalg.norm(b - a))
        ahead = (b - a) / long
        inland = np.array((-ahead[1], ahead[0]))

        def rise(s: Array, d: Array) -> Array:
            d = d - 7 * fractal(s / 70, s * 0 + seed, 3, seed + 1)
            shore = np.interp(d, (-40, 0, beach, beach + 8), (-5., 0., 1.9, 2.6))
            u = np.clip((d - beach) / (depth * .75), 0, 1)
            crest = .55 + .8 * fractal(s / 150, s * 0 + 4.1, 4, seed + 2) + .5 * fractal(s / 60, d / 60, 5, seed + 3, ridged=True) * u
            ends = np.clip(np.minimum(s, long - s) / (.18 * long), .12, 1)**.7
            return shore + height * u * u * (3 - 2 * u) * np.clip(crest, .15, 1.6) * ends

        n, m = max(24, int(long / 3)), max(24, int((depth + 40) / 3))
        s, d = np.meshgrid(np.linspace(0, long, n), np.linspace(-40, depth, m))
        flat = a + ahead * s[..., None] + inland * d[..., None]
        points = np.concatenate((flat, rise(s, d)[..., None]), -1)
        index = np.arange(n * m).reshape(m, n)
        quads = np.stack((index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]), -1).reshape(-1, 4)
        mesh = bpy.data.meshes.new("jungle ridge")
        _fill(mesh, points.reshape(-1, 3), quads.ravel(), np.full(len(quads), 4))
        mesh.materials.append(_land(haze, veil))
        obj = _link("jungle ridge", mesh)

        def spots(count: int, near: float, far: float, lean: float = 1.) -> Array:
            s = rng.uniform(0, long, count)
            d = near + (far - near) * rng.random(count)**lean
            return np.concatenate((a + ahead * s[:, None] + inland * d[:, None], (rise(s, d) - .3)[:, None]), 1)

        # Trees crowd toward the front, where the camera sees between them.
        trees = spots(int(long * (depth - beach) / 26 * density), beach + 6, depth, 1.25)
        self._place("jungle trees", aerial_trees(8, seed + 1, 9000), trees, size=(.55, 1.15), rng=rng, lean=.012, flutter=.008)
        thicket = spots(int(long * 1.1 * density), beach + 1, beach + 9)
        self._place("jungle edge", aerial_trees(4, seed + 2, 5000), thicket, size=(.16, .36), rng=rng, lean=.03, flutter=.02)
        if palms:
            self.palms(spots(palms, beach * .8, beach + 12), (7., 13.), detail="far", variants=5)
        return obj


@dataclass
class _Bough:
    """Wood that carries leaf clusters."""

    mesh: bpy.types.Mesh
    rest: Array
    carry: Callable[[Array, float], Array]

    def sway(self, t: float, garden: Garden) -> None:
        del garden
        self.mesh.vertices.foreach_set("co", (self.rest + self.carry(self.rest, t)).astype(np.float32).ravel())
        self.mesh.update()


def _land(haze: tuple[float, float, float], veil: float) -> bpy.types.Material:
    """Forest, rock and sand by height and slope, seen through air."""

    def build() -> bpy.types.Material:
        paint = _Paint("distant land")
        geometry = paint.node("ShaderNodeNewGeometry")
        place = paint.node("ShaderNodeTexCoord").outputs["Object"]
        height = paint.node("ShaderNodeSeparateXYZ", {0: place}).outputs[2]
        slope = paint.node("ShaderNodeSeparateXYZ", {0: geometry.outputs["True Normal"]}).outputs[2]
        forest = paint.ramp(paint.noise(.16, 6., place), (.30, (.012, .030, .008)), (.50, (.030, .062, .014)), (.72, (.075, .105, .026)))
        scrub = paint.ramp(paint.noise(.035, 4., place), (.42, (0, 0, 0)), (.62, (.7, .7, .7)))
        forest = paint.mix(scrub, forest, (.105, .115, .040, 1))
        rock = paint.ramp(paint.noise(.4, 8., place), (.3, (.085, .070, .055)), (.7, (.26, .22, .17)))
        color = paint.mix(paint.ramp(slope, (.42, (1, 1, 1)), (.62, (0, 0, 0))), forest, rock)
        edge = paint.math("ADD", height, paint.math("MULTIPLY", paint.noise(.09, 4., place), 2.2))
        color = paint.mix(paint.ramp(paint.math("MULTIPLY", edge, .1), (.24, (1, 1, 1)), (.34, (0, 0, 0))), color, (.50, .41, .27, 1))
        bump = paint.node("ShaderNodeBump", {"Strength": 1., "Distance": 2.4, "Height": paint.noise(.45, 6., place)}).outputs[0]
        body = paint.node("ShaderNodeBsdfPrincipled", {"Base Color": color, "Roughness": .85, "Normal": bump, "Specular IOR Level": .15}).outputs[0]
        if not veil:
            return paint.finish(body)
        far = paint.node("ShaderNodeCameraData").outputs["View Distance"]
        clear = paint.math("EXPONENT", paint.math("DIVIDE", far, -veil))
        air = paint.node("ShaderNodeEmission", {0: (*haze, 1), 1: 1.}).outputs[0]
        land = paint.finish(paint.node("ShaderNodeMixShader", {0: clear, 1: air, 2: body}).outputs[0])
        # The haze glows for the camera only. Without this the renderer treats every triangle as a lamp.
        land.cycles.emission_sampling = "NONE"
        return land

    return _cached(f"distant land {haze} {veil}", build)


_sprays: dict[str, list[bpy.types.Mesh]] = {}


def _pick(kind: str, value: float = 1.) -> list[bpy.types.Mesh]:
    if kind in _SPRAYS or kind == "dune":
        key = f"{kind} {value}"
        made = _sprays.get(key)
        if not made or not all(_alive(m) for m in made):
            rng = np.random.default_rng(len(kind) * 101 + 7)
            made = ([_turf("dune grass", rng, .16, 150, .52, width=.0062, dry=.26, material=_grass_paint("dune")) for _ in range(5)]
                    if kind == "dune" else [_spray(kind, rng, value) for _ in range(5)])
            _sprays[key] = made
        return made
    folder, prefixes, _ = PLANTS[kind]
    meshes = stock(folder, value=value, vary=.16)
    return [m for name, m in meshes.items() if name.startswith(prefixes)]


def _rock(kind: str, value: float = 1.) -> bpy.types.Mesh:
    folder, part = ROCKS[kind]
    meshes = stock(folder, value=value, vary=.08, detail=0. if kind in ("cliff", "grass_cliff", "outcrop") else 55.)
    return meshes[part] if part else max(meshes.values(), key=lambda m: len(m.vertices))
