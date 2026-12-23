"""Hats, helmets, shoes, glasses, gloves and scarves for the cast, fitted to each head, foot and hand."""

from functools import cache
from math import cos, pi, radians, sin, tau
from typing import cast

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
from wardrobe_cloth import Colour, Graph, cloth, horn, metal, rgb, shearling
from wardrobe_hair import ART, follow, step
from wardrobe_hair import _layout as head_layout

Array = np.ndarray


def _link(obj: bpy.types.Object) -> bpy.types.Object:
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    return obj


def _mesh(name: str, points: Array, faces: Array, mats: list[bpy.types.Material], slots: Array | None = None,
          uv: Array | None = None) -> bpy.types.Object:
    data = bpy.data.meshes.new(name)
    data.from_pydata(points.tolist(), [], faces.tolist())
    data.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    if slots is not None:
        data.polygons.foreach_set("material_index", slots.astype(np.int32))
    layer = data.uv_layers.new(name="weave")
    corner = np.asarray(faces).ravel()
    layer.data.foreach_set("uv", (points[:, [0, 2]] if uv is None else uv)[corner].astype(np.float32).ravel())
    data.attributes.new("seam", "FLOAT", "POINT").data.foreach_set("value", np.full(len(points), .05, np.float32))
    for mat in mats:
        data.materials.append(mat)
    return _link(bpy.data.objects.new(name, data))


def _grid(across: int, along: int, closed: bool = True) -> Array:
    index = np.arange(across * along).reshape(along, across)
    right = np.roll(index, -1, 1) if closed else index[:, 1:]
    here = index if closed else index[:, :-1]
    return np.stack((here[:-1], right[:-1], right[1:], here[1:]), -1).reshape(-1, 4)


def _solid(obj: bpy.types.Object, thickness: float, smooth: int = 1, offset: float = 1.) -> None:
    if smooth:
        sub = cast(bpy.types.SubsurfModifier, obj.modifiers.new("Smooth", "SUBSURF"))
        sub.levels, sub.render_levels = 0, smooth
    if thickness:
        wall = cast(bpy.types.SolidifyModifier, obj.modifiers.new("Thickness", "SOLIDIFY"))
        wall.thickness, wall.offset = thickness, offset


# Crown height, taper, dent depth, pinch; brim width, droop at the front, curl at the sides; band height.
HATS: dict[str, dict[str, float | str]] = {
    "fedora": {"crown": .112, "taper": .16, "dent": .034, "pinch": .015, "brim": .060, "front": -.012, "side": .013,
               "band": .038, "stuff": "felt", "colour": "#3a332c", "ribbon": "#1c1a1a"},
    "homburg": {"crown": .115, "taper": .12, "dent": .030, "pinch": .004, "brim": .054, "front": .006, "side": .024,
                "band": .040, "stuff": "felt", "colour": "#1f1d1c", "ribbon": "#0f0f10", "bound": 1.},
    "boater": {"crown": .082, "taper": .02, "dent": 0., "pinch": 0., "brim": .072, "front": 0., "side": 0.,
               "band": .046, "stuff": "straw", "colour": "#cfae6c", "ribbon": "#121316"},
    "straw": {"crown": .100, "taper": .13, "dent": .012, "pinch": .006, "brim": .092, "front": -.022, "side": -.004,
              "band": .026, "stuff": "straw", "colour": "#b9995a", "ribbon": "#5b4630", "worn": 1.},
    "sunhat": {"crown": .096, "taper": .08, "dent": 0., "pinch": 0., "brim": .125, "front": -.030, "side": -.018,
               "band": .034, "stuff": "straw", "colour": "#d8c08a", "ribbon": "#2d4a63"},
}


def _ring(base: Array, front: float, back: float, hair: float, count: int) -> tuple[Array, Array, Array]:
    """Radius of the head round a tilted plane, its centre, and the height of the plane per direction."""
    phi, zn, _, skull = head_layout()
    chin, crown = base[skull > 0, 2].min(), base[:, 2].max()
    want = np.interp(phi, [0, 180], [front, back])
    near = np.flatnonzero((np.abs(zn - want) < .055) & (skull > 0) & ~((phi > 80) & (phi < 125) & (zn < .64)))
    spots = base[near]
    centre = np.array([0., (spots[:, 1].min() + spots[:, 1].max()) / 2, 0.])
    angle = np.linspace(0, tau, count, endpoint=False)
    aim = np.stack((np.sin(angle), -np.cos(angle)), 1)
    # The support function gives a hull that never cuts into the skull.
    reach = ((spots[:, :2] - centre[:2]) @ aim.T).max(0)
    radius = np.min(np.stack([np.roll(reach, k) / cos(k * tau / count) for k in range(-count // 8, count // 8 + 1)]), 0)
    away = np.abs((np.degrees(angle) + 180) % 360 - 180)
    height = chin + (crown - chin) * np.interp(away, [0, 180], [front, back])
    return radius + hair, centre, height


def hat(person, kind: str = "fedora", colour: Colour | None = None, ribbon: Colour | None = None, *, tilt: float = 0.,
        push: float = 0., hair: float = .006) -> bpy.types.Object:
    """Fedora, homburg, boater, straw, sunhat or cap on the head bone.

    `tilt` leans it to the person's left and `push` back, in radians. `hair` is the thickness of hair under it.
    """
    if kind == "cap":
        return _cap(person, colour or "#6b6250", tilt, push, hair)
    look = HATS[kind]
    base = np.asarray(person.base, float)[:13380]
    count = 96
    radius, centre, level = _ring(base, .80, .66, hair, count)
    angle = np.linspace(0, tau, count, endpoint=False)
    aim = np.stack((np.sin(angle), -np.cos(angle), np.zeros(count)), 1)
    number = lambda key: float(look.get(key, 0.))
    away = np.abs((np.degrees(angle) + 180) % 360 - 180)
    rows, uv = [], []
    rng = np.random.default_rng(7)
    wobble = sum(rng.normal(0, .0011, 1) * np.cos(k * angle + rng.uniform(0, tau)) for k in (2, 3, 5)) * (
        1 + 2.4 * number("worn"))
    # Brim from the edge in, then up the crown and over the top.
    for t in np.linspace(1, 0, 9):
        rise = number("front") * np.cos(np.radians(away))**2 * (away < 90) + number("side") * np.sin(np.radians(away))**4
        rise = rise + number("side") * .5 * np.cos(np.radians(away))**2 * (away > 90)
        lift = rise * t**1.7 + wobble * t * 1.6
        curl = number("bound") * .008 * t**6
        r = radius + .001 + (number("brim") * (1 - .10 * np.sin(np.radians(away))**2)) * t - curl * .3
        rows.append(centre + aim * r[:, None] + np.stack((0 * angle, 0 * angle, level + lift + curl), 1))
        uv.append(np.stack((angle * .1, np.full(count, .3 + t * number("brim"))), 1))
    tall, flat = number("crown"), kind == "boater"
    for s in np.linspace(.04, 1, 12):
        squeeze = number("pinch") * step(np.array(s), .45, 1.) * np.exp(-((away - 34) / 17)**2)
        round_off = 0. if flat else .010 * step(np.array(s), .82, 1.)
        r = radius * (1 - number("taper") * s**1.6) - squeeze - round_off + wobble
        rows.append(centre + aim * r[:, None] + np.stack((0 * angle, 0 * angle, level + tall * s), 1))
        uv.append(np.stack((angle * .1, np.full(count, s * tall)), 1))
    edge = rows[-1]
    middle = edge.mean(0)
    for s in np.linspace(.9, 0, 9):
        spot = middle + (edge - middle) * max(s, .004)
        across, along = spot[:, 0], spot[:, 1] - centre[1]
        dent = number("dent") * np.exp(-(across / .026)**2) * step(-np.abs(along + .01), -.088, -.04)
        dome = (0. if flat else .008 * (1 - s**2)) - dent * (1 - s**6)
        spot = spot + np.stack((0 * across, 0 * across, dome), 1)
        rows.append(spot)
        uv.append(np.stack((angle * .1, np.full(count, tall + (1 - s) * .09)), 1))
    points = np.concatenate(rows)
    stuff = felt(colour or cast(str, look["colour"])) if look["stuff"] == "felt" else straw(colour or cast(str, look["colour"]))
    obj = _mesh(f"Hat {kind}", points, _grid(count, len(rows)), [stuff], uv=np.concatenate(uv))
    _solid(obj, .0021)
    band = _band(radius, centre, level, aim, angle, number("band"), number("taper"), tall, wobble,
                 cloth("silk", ribbon or cast(str, look["ribbon"])))
    pivot = Vector((0, centre[1], float(level.mean())))
    for part in (obj, band):
        _lean(part, pivot, tilt, push)
        follow(part, person.rig, "head")
    band.parent, band.parent_type = obj, "OBJECT"
    band.matrix_parent_inverse.identity()
    return obj


def _lean(obj: bpy.types.Object, pivot: Vector, tilt: float, push: float) -> None:
    from mathutils import Matrix
    turn = Matrix.Translation(pivot) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Rotation(-push, 4, "X") @ Matrix.Translation(-pivot)
    obj.data.transform(turn)


def _band(radius: Array, centre: Array, level: Array, aim: Array, angle: Array, wide: float, taper: float, tall: float,
          wobble: Array, mat: bpy.types.Material) -> bpy.types.Object:
    """Grosgrain ribbon with a flat bow on the left side."""
    count = len(angle)
    rows, uv = [], []
    for s, out in ((.03, -.0005), (.05, .0014), (.35, .0017), (.65, .0017), (.95, .0014), (.98, -.0005)):
        high = .003 + s * wide
        r = radius * (1 - taper * (high / tall)**1.6) + out + wobble + .0022
        rows.append(centre + aim * r[:, None] + np.stack((0 * angle, 0 * angle, level + high), 1))
        uv.append(np.stack((angle * .1, np.full(count, high)), 1))
    faces = _grid(count, len(rows))
    points = np.concatenate(rows)
    texture = np.concatenate(uv)
    # The bow is a pillow over the band at the person's left, tied down in the middle.
    spot = count // 4
    u, v = np.meshgrid(np.linspace(-1, 1, 15), np.linspace(-1, 1, 7))
    where = angle[spot] + u.ravel() * .30
    ring = np.interp(where, angle, radius) + .0045 + .0040 * np.abs(np.sin(u.ravel() * pi))**.8 * (1 - v.ravel()**4)
    bow = centre + np.stack((np.sin(where) * ring, -np.cos(where) * ring,
                             np.interp(where, angle, level) + .003 + wide * (.5 + .46 * v.ravel() * (.72 + .28 * np.abs(u.ravel())))), 1)
    faces = np.concatenate((faces, _grid(15, 7, False) + len(points)))
    obj = _mesh("Hat ribbon", np.concatenate((points, bow)), faces, [mat],
                uv=np.concatenate((texture, np.stack((u.ravel() * .03, v.ravel() * wide / 2), 1))))
    _solid(obj, .0007)
    return obj


def _cap(person, colour: Colour, tilt: float, push: float, hair: float) -> bpy.types.Object:
    """Flat tweed cap: a low crown pulled forward over a short stiff peak."""
    base = np.asarray(person.base, float)[:13380]
    count = 80
    radius, centre, level = _ring(base, .80, .60, hair, count)
    angle = np.linspace(0, tau, count, endpoint=False)
    aim = np.stack((np.sin(angle), -np.cos(angle), 0 * angle), 1)
    front = np.clip(np.cos(angle), 0, 1)
    top = base[:, 2].max()
    rows = []
    for s in np.linspace(0, 1, 15):
        swell = .016 * sin(min(1., s * 2.4) * pi * .62) * (1 + .7 * front)
        r = (radius + swell) * (1 if s < .35 else cos((s - .35) / .65 * pi / 2)**.72)
        rise = np.interp(s, [0, .35, 1], [0, .034, 1])
        high = level + .030 * min(1, s / .35) + (top + .016 - level - .030) * (sin(max(0., s - .35) / .65 * pi / 2))
        high = high - front * .012 * step(np.array(s), .2, .7) + 0 * rise
        rows.append(centre + aim * np.maximum(r, .0008)[:, None] + np.stack((0 * angle, 0 * angle, high), 1))
    points = np.concatenate(rows)
    points[:, 2] += .0016 * np.sin(points[:, 0] * 90 + points[:, 1] * 70)
    tweed = cloth("tweed", colour, "check")
    obj = _mesh("Flat cap", points, _grid(count, len(rows)), [tweed], uv=points[:, :2] * 1.0)
    _solid(obj, .0022)
    u, v = np.meshgrid(np.linspace(-1, 1, 25), np.linspace(0, 1, 9))
    where = u.ravel() * radians(58)
    out = v.ravel() * .056 * (1 - np.abs(u.ravel())**2.4)**.6
    ring = np.interp(where % tau, angle, radius, period=tau) + .002 + out
    peak = centre + np.stack((np.sin(where) * ring, -np.cos(where) * ring,
                              np.interp(where % tau, angle, level, period=tau) + .003 - out * .42 - .006 * (1 - np.cos(where)) * 3), 1)
    brim = _mesh("Cap peak", peak, _grid(25, 9, False), [tweed], uv=peak[:, :2])
    _solid(brim, .0042)
    pivot = Vector((0, centre[1], float(level.mean())))
    for part in (obj, brim):
        _lean(part, pivot, tilt, push)
        follow(part, person.rig, "head")
    brim.parent, brim.parent_type = obj, "OBJECT"
    brim.matrix_parent_inverse.identity()
    return obj


@cache
def felt(colour: Colour) -> bpy.types.Material:
    g = Graph(f"felt {colour}")
    spot = g.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    base = rgb(colour)
    broad, fine = g.noise(spot, 14., 4.), g.noise(spot, 900., 3.)
    dust = tuple(min(1., c * 1.7 + .015) for c in base[:3]) + (1.,)
    g.put(g.shader.inputs["Base Color"], g.mix(g.math("MULTIPLY", g.math("MULTIPLY", broad, fine), 1.2), base, dust))
    g.shader.inputs["Roughness"].default_value = .94
    g.shader.inputs["Specular IOR Level"].default_value = .15
    g.shader.inputs["Sheen Weight"].default_value = .5
    bump = g.node("ShaderNodeBump", Height=g.math("ADD", g.math("MULTIPLY", fine, .00025), g.math("MULTIPLY", broad, .0012)),
                  Strength=1., Distance=1.)
    g.put(g.shader.inputs["Normal"], bump.outputs[0])
    return g.mat


@cache
def straw(colour: Colour) -> bpy.types.Material:
    """Plaited braid sewn in a spiral: rows about 6 mm wide with a slanted weave."""
    g = Graph(f"straw {colour}")
    layer = g.tree.nodes.new("ShaderNodeUVMap")
    layer.uv_map = "weave"
    part = g.node("ShaderNodeSeparateXYZ", Vector=layer.outputs[0])
    u, v = part.outputs[0], part.outputs[1]
    row = g.math("PINGPONG", v, .0031)
    slant = g.math("SINE", g.math("ADD", g.math("MULTIPLY", u, 1900.), g.math("MULTIPLY", row, 1500.)))
    base = rgb(colour)
    streak = g.noise(g.node("ShaderNodeCombineXYZ", X=g.math("MULTIPLY", u, 300.), Y=g.math("MULTIPLY", v, 330.)).outputs[0], 1., 3.)
    deep = tuple(c * .42 for c in base[:3]) + (1.,)
    lip = g.math("EXPONENT", g.math("MULTIPLY", row, -2200.))
    tone = g.mix(g.math("MULTIPLY", streak, .75), base, deep)
    tone = g.mix(g.math("MULTIPLY", lip, .7), tone, deep)
    g.put(g.shader.inputs["Base Color"], tone)
    g.shader.inputs["Roughness"].default_value = .52
    g.shader.inputs["Specular IOR Level"].default_value = .4
    tall = g.math("ADD", g.math("MULTIPLY", slant, .00022), g.math("MULTIPLY", g.math("SINE", g.math("MULTIPLY", row, 507.)), .0008))
    g.put(g.shader.inputs["Normal"], g.node("ShaderNodeBump", Height=tall, Strength=1., Distance=1.).outputs[0])
    return g.mat


@cache
def lens(tint: Colour, density: float) -> bpy.types.Material:
    """Real glass for the camera, a plain tint for shadow rays."""
    g = Graph(f"lens {tint} {density}")
    scratch = g.noise(g.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"], 1400., 6., .8)
    base = tuple(1 - density * (1 - c) for c in rgb(tint)[:3]) + (1.,)
    g.put(g.shader.inputs["Base Color"], base)
    g.shader.inputs["Transmission Weight"].default_value = 1.
    g.shader.inputs["IOR"].default_value = 1.5
    g.put(g.shader.inputs["Roughness"], g.math("MULTIPLY", g.math("GREATER_THAN", scratch, .66), .16))
    clear = g.node("ShaderNodeBsdfTransparent", Color=base)
    path = g.tree.nodes.new("ShaderNodeLightPath")
    pick = g.tree.nodes.new("ShaderNodeMixShader")
    out = next(n for n in g.tree.nodes if n.type == "OUTPUT_MATERIAL")
    g.tree.links.new(path.outputs["Is Shadow Ray"], pick.inputs[0])
    g.tree.links.new(g.shader.outputs[0], pick.inputs[1])
    g.tree.links.new(clear.outputs[0], pick.inputs[2])
    g.tree.links.new(pick.outputs[0], out.inputs["Surface"])
    return g.mat


@cache
def _shoe_leather(kind: str, colour: Colour) -> bpy.types.Material:
    g = Graph(f"shoe {kind} {colour}")
    layer = g.tree.nodes.new("ShaderNodeUVMap")
    layer.uv_map = "weave"
    base = rgb(colour)
    photo = {"lace": "lace", "derby": "derby"}.get(kind)
    spot = g.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    crease = g.noise(spot, 160., 5., .6)
    if photo:
        image = g.tree.nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(str(ART / f"wardrobe/{photo}_colour.jpg"), check_existing=True)
        g.put(image.inputs[0], layer.outputs[0])
        grey = g.node("ShaderNodeRGBToBW", Color=image.outputs[0]).outputs[0]
        # The photograph keeps its stitching and scuffs; its own colour gives way to the requested one.
        gain = g.math("ADD", g.math("MULTIPLY", grey, 4.6), .15) if photo == "lace" else g.math("ADD", g.math("MULTIPLY", grey, 9.), .75)
        tone = g.scale(base, gain)
    else:
        tone = g.scale(base, g.math("ADD", .7, g.math("MULTIPLY", crease, .6)))
    g.put(g.shader.inputs["Base Color"], tone)
    g.put(g.shader.inputs["Roughness"], g.math("ADD", .26, g.math("MULTIPLY", crease, .3)))
    g.shader.inputs["Coat Weight"].default_value = .18
    g.shader.inputs["Coat Roughness"].default_value = .22
    bump = g.node("ShaderNodeBump", Height=g.math("MULTIPLY", crease, .0005), Strength=1., Distance=1.)
    if photo == "lace":
        relief = g.tree.nodes.new("ShaderNodeTexImage")
        relief.image = bpy.data.images.load(str(ART / "wardrobe/lace_normal.jpg"), check_existing=True)
        relief.image.colorspace_settings.name = "Non-Color"
        g.put(relief.inputs[0], layer.outputs[0])
        turn = g.node("ShaderNodeNormalMap", Color=relief.outputs[0], Strength=.9)
        turn.uv_map = "weave"
        g.put(bump.inputs["Normal"], turn.outputs[0])
    g.put(g.shader.inputs["Normal"], bump.outputs[0])
    return g.mat


def _refit(person, data) -> Array:
    """Points of a fitted asset moved with the nearest body vertices from its own reference body."""
    reference = np.load(ART / "people/cast.npz")[str(data["ref"])].astype(float)[:13380]
    base = np.asarray(person.base, float)[:13380]
    points = data["co"].astype(float) * 2.5e-5
    low, high = points.min(0) - .06, points.max(0) + .06
    near = np.flatnonzero(((reference > low) & (reference < high)).all(1))
    tree = KDTree(len(near))
    for i in near:
        tree.insert(Vector(reference[i]), int(i))
    tree.balance()
    shift = base - reference
    moved = np.empty_like(points)
    for k, point in enumerate(points):
        found = tree.find_n(Vector(point), 16)
        weight = np.array([1 / (f[2] + .012)**2 for f in found])
        moved[k] = point + weight @ shift[[f[1] for f in found]] / weight.sum()
    return moved


def shoes(person, kind: str = "lace", colour: Colour = "#5a3018", socks: Colour = "#23252b") -> bpy.types.Object:
    """lace, derby, boots or flats. Sets `person.sole` so that planted feet stand on the soles."""
    data = np.load(ART / f"wardrobe/{kind}.npz")
    points = _refit(person, data)
    faces = data["tri"].astype(int)
    mats = [_shoe_leather(kind, colour), cloth("jersey", socks)]
    obj = _mesh(f"Shoes {kind}", points, faces, mats, data["mat"])
    layer = obj.data.uv_layers["weave"]
    layer.data.foreach_set("uv", (data["uv"].astype(np.float32) / 2e4).ravel())
    names = np.load(ART / "people/base.npz")["bones"].astype(str)
    for index in np.unique(data["bone"]):
        vertex, slot = np.nonzero((data["bone"] == index) & (data["weight"] > 2))
        if len(vertex):
            group = obj.vertex_groups.new(name=str(names[index]))
            for v, s in zip(vertex.tolist(), slot.tolist()):
                group.add([v], int(data["weight"][v, s]) / 255, "REPLACE")
    obj.parent = person.rig
    rig = cast(bpy.types.ArmatureModifier, obj.modifiers.new("Rig", "ARMATURE"))
    rig.object = person.rig
    _solid(obj, 0, 1)
    person.sole = max(0., -float(points[:, 2].min()))
    hide(person, _feet(.112 if kind == "boots" else .050 if kind == "flats" else .072, person))
    return obj


def _feet(top: float, person) -> Array:
    base = np.asarray(person.base, float)[:13380]
    return np.flatnonzero(base[:, 2] < top)


def hide(person, vertices: Array) -> None:
    """Mask body skin that something opaque covers."""
    body = person.body
    group = body.vertex_groups.get("covered") or body.vertex_groups.new(name="covered")
    group.add([int(v) for v in vertices], 1, "REPLACE")
    if "Covered" not in body.modifiers:
        mask = cast(bpy.types.MaskModifier, body.modifiers.new("Covered", "MASK"))
        mask.vertex_group, mask.invert_vertex_group = group.name, True
        rig = next(i for i, m in enumerate(body.modifiers) if m.type == "ARMATURE")
        body.modifiers.move(len(body.modifiers) - 1, rig + 1)


# Half width and half height of a lens, squareness, rim radius, rim depth, dark tint, frame.
GLASSES: dict[str, tuple[float, float, float, float, float, float, str]] = {
    "round": (.0222, .0218, 1., .0010, .0010, .04, "#8c8577"),
    "wire": (.0252, .0190, .86, .0009, .0009, .04, "#8c8577"),
    "horn": (.0262, .0205, .70, .0023, .0017, .04, "horn"),
    "sun": (.0285, .0238, .72, .0027, .0019, .92, "horn"),
    "aviator": (.0290, .0255, .80, .0009, .0009, .90, "#b59a5c"),
}


def _tube(path: Array, wide: float, deep: float, closed: bool, face: Array, sides: int = 10) -> tuple[Array, Array]:
    """A rod along `path` with an oval section; `face` is the direction of its deep axis."""
    ahead = np.roll(path, -1, 0) - np.roll(path, 1, 0) if closed else np.gradient(path, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    out = np.cross(ahead, face)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    turn = np.arange(sides) * tau / sides
    points = (path[:, None] + out[:, None] * (wide * np.cos(turn))[None, :, None]
              + np.cross(out, ahead)[:, None] * (deep * np.sin(turn))[None, :, None]).reshape(-1, 3)
    faces = []
    for i in range(len(path) if closed else len(path) - 1):
        k = (i + 1) % len(path)
        faces += [(i * sides + j, i * sides + (j + 1) % sides, k * sides + (j + 1) % sides, k * sides + j) for j in range(sides)]
    return points, np.array(faces)


def glasses(person, kind: str = "wire", frame: Colour | None = None, tint: Colour = "#20251f",
            dark: float | None = None) -> bpy.types.Object:
    """round, wire or horn spectacles, sun or aviator sunglasses. `tint` and `dark` (0..1) colour the lenses."""
    half, tall, square, wide, deep, shade, colour = GLASSES[kind]
    base = np.asarray(person.base, float)[:13380]
    model = np.load(ART / "people/cast.npz")["arlo"].astype(float)[:13380]
    root = np.array((.0785, -.0480, 1.7535))
    near = np.argsort(np.linalg.norm(model - root, axis=1))[:12]
    # The same spot above the ear on this head; vertex 132 is the middle of the nose bridge.
    ear = root + (base - model)[near].mean(0)
    eye = np.array(person.rig.data.bones["eye.L"].head_local)
    nose = base[132]
    middle = np.array((max(eye[0] + .001, half + .0085), min(eye[1] - .0335, nose[1] - .0065), eye[2] - .0035))
    turn = np.linspace(0, tau, 64, endpoint=False)
    drop = .16 * (kind == "aviator")
    parts: list[tuple[Array, Array, int]] = []

    def outline(share: Array, angle: Array, side: float) -> Array:
        across = np.sign(np.cos(angle)) * np.abs(np.cos(angle))**square * half
        up = np.sign(np.sin(angle)) * np.abs(np.sin(angle))**square * tall
        across = across * (1 + .10 * up / tall * (square < .8)) + drop * across * -up / tall * .5
        x, z = across * share, up * share
        # Lenses wrap a little round the face and lean in at the bottom.
        return middle * (side, 1, 1) + np.stack((x * side, .10 * x - .13 * z + (x**2 + z**2) * 4.2, z), -1)

    for side in (1., -1.):
        rim = outline(np.ones(64), turn, side)
        parts.append((*_tube(rim, wide, deep, True, np.array((0, 1., 0))), 0))
        rings = np.linspace(.02, 1., 7)
        for push in (-.0009, .0009):
            spots = np.concatenate([outline(np.full(64, r), turn, side) for r in rings]) + (0, push, 0)
            parts.append((spots, _grid(64, 7), 1))
        edge = np.concatenate([outline(np.ones(64), turn, side) + (0, push, 0) for push in (-.0009, .0009)])
        parts.append((edge, _grid(64, 2), 1))
        hinge = outline(np.ones(1), np.array([.32]), side)[0]
        hook = ear * (side, 1, 1)
        s = np.linspace(0, 1, 22)[:, None]
        # The arm bows out past the temples, rests on the ear and turns down behind it.
        arm = hinge + (hook - hinge) * s + np.array((side * .0045, 0, .001)) * np.sin(s * pi)
        arm[0] += (0, -.0005, 0)
        bend = np.linspace(.12, 1.15, 10)[:, None]
        tail = hook + np.concatenate((side * -.004 * bend, .020 * np.sin(bend), -.026 * (1 - np.cos(bend)) * 1.5), 1)
        thick = (.0011, .0011) if wide < .002 else (.0024, .0013)
        parts.append((*_tube(np.concatenate((arm, tail)), *thick, False, np.array((side * 1., .1, 0))), 0))
        if wide < .002:
            pad = middle * (0, 1, 1) + (side * .0085, .0065, -.0070)
            u, v = np.meshgrid(turn[::4], np.linspace(0, pi, 7))
            ball = np.stack((np.sin(v) * np.cos(u) * .0014, np.sin(v) * np.sin(u) * .0032, np.cos(v) * .0056), -1).reshape(-1, 3)
            parts.append((pad + ball, _grid(16, 7), 1))
            hold = outline(np.ones(1), np.array([pi * .97]), side)[0]
            wire = hold + (pad - hold) * np.linspace(0, 1, 6)[:, None]
            parts.append((*_tube(wire, .0005, .0005, False, np.array((0, 0, 1.))), 0))
    start = outline(np.ones(1), np.array([pi * .86]), 1.)[0]
    s = np.linspace(1, -1, 13)
    arch = np.stack((start[0] * s, start[1] - .0015 * (1 - s**2), start[2] + .0030 * (1 - s**2)), 1)
    parts.append((*_tube(arch, max(.0011, wide * .9), deep, False, np.array((0, 1., 0))), 0))
    if kind == "aviator":
        parts.append((*_tube(arch + (0, 0, .0075), .0009, .0009, False, np.array((0, 1., 0))), 0))
    offset = np.cumsum([0] + [len(p) for p, _, _ in parts])
    points = np.concatenate([p for p, _, _ in parts])
    faces = np.concatenate([f + o for (_, f, _), o in zip(parts, offset)])
    slots = np.concatenate([np.full(len(f), m) for _, f, m in parts])
    dye = frame or colour
    rims = horn("#2b170d") if dye == "horn" else metal(dye, .22)
    level = shade if dark is None else dark
    obj = _mesh(f"Glasses {kind}", points, faces, [rims, lens(tint if level > .2 else "#dfe8e2", level)], slots)
    data = cast(bpy.types.Mesh, obj.data)
    work = bmesh.new()
    work.from_mesh(data)
    bmesh.ops.recalc_face_normals(work, faces=list(work.faces))
    work.to_mesh(data)
    work.free()
    follow(obj, person.rig, "head")
    return obj


def headgear(person, name: str = "helmet_goggles", colour: Colour = "#5b3a22", fur: Colour = "#c8b18a") -> bpy.types.Object:
    """Leather flying helmet, with or without goggles pushed up: "helmet_goggles" or "helmet"."""
    data = np.load(ART / f"wardrobe/{name}.npz")
    points = _refit(person, data)
    leather = cloth("leather", colour)
    mats = [leather, leather, leather, metal("#8f8c84", .34), cloth("leather", "#3b2416"), shearling(fur), cloth("knit", "#2b2a2a", rib=True),
            lens("#e9f0ea", .10)]
    obj = _mesh(f"Flying {name}", points, data["tri"].astype(int), mats[:int(data["mat"].max()) + 1], data["mat"])
    obj.data.uv_layers["weave"].data.foreach_set("uv", (data["uv"].astype(np.float32) / 1e4).ravel())
    for label, scale in (("seam", 1e6), ("run", 1e4), ("crest", 127.)):
        layer = obj.data.attributes.get(label) or obj.data.attributes.new(label, "FLOAT", "POINT")
        layer.data.foreach_set("value", (data[label] / scale).astype(np.float32))
    follow(obj, person.rig, "head")
    return obj


def gloves(person, colour: Colour = "#4a2d1a") -> bpy.types.Object:
    """Thin leather gloves: the hand skin pushed out by 1.3 mm, to 5 cm above the wrist, moving with the fingers."""
    body, base = person.body, np.asarray(person.base, float)[:13380]
    names = np.load(ART / "people/base.npz")
    ours = np.array([str(name).startswith(("finger", "metacarpal", "wrist")) for name in names["bones"]])
    share = np.zeros(13380)
    keep = names["weight_vertex"] < 13380
    np.add.at(share, names["weight_vertex"][keep], (names["weight_value"] * ours[names["weight_bone"]])[keep])
    limb = np.zeros(13380, bool)
    for side in "LR":
        bone = person.rig.data.bones
        wrist, elbow = bone[f"wrist.{side}"].head_local, bone[f"lowerarm01.{side}"].head_local
        along = (base - np.array(wrist)) @ np.array((wrist - elbow).normalized())
        limb |= (along > -.05) & (np.sign(base[:, 0]) == np.sign(wrist.x)) & (np.linalg.norm(base - np.array(wrist), axis=1) < .27)
    limb |= share > .5
    obj = body.copy()
    obj.data = body.data.copy()
    obj.name = f"{body.name} gloves"
    _link(obj)
    if obj.data.shape_keys:
        obj.shape_key_clear()
    for mod in [m for m in obj.modifiers if m.type != "ARMATURE" and m.type != "SUBSURF"]:
        obj.modifiers.remove(mod)
    group = obj.vertex_groups.new(name="glove")
    group.add(np.flatnonzero(limb).tolist(), 1, "REPLACE")
    mask = cast(bpy.types.MaskModifier, obj.modifiers.new("Glove", "MASK"))
    mask.vertex_group = "glove"
    obj.modifiers.move(len(obj.modifiers) - 1, 1)
    wall = cast(bpy.types.SolidifyModifier, obj.modifiers.new("Leather", "SOLIDIFY"))
    wall.thickness, wall.offset = .0013, 1
    obj.data.materials.clear()
    obj.data.materials.append(cloth("leather", colour))
    layer = obj.data.uv_layers.active
    scaled = np.empty(len(obj.data.loops) * 2, np.float32)
    layer.data.foreach_get("uv", scaled)
    layer.name = "weave"
    layer.data.foreach_set("uv", scaled * 1.6)
    obj.data.attributes.new("seam", "FLOAT", "POINT").data.foreach_set("value", np.full(13380, .05, np.float32))
    inner = limb.copy()
    for side in "LR":
        bone = person.rig.data.bones
        wrist, elbow = bone[f"wrist.{side}"].head_local, bone[f"lowerarm01.{side}"].head_local
        along = (base - np.array(wrist)) @ np.array((wrist - elbow).normalized())
        inner &= ~((np.sign(base[:, 0]) == np.sign(wrist.x)) & (along < -.03))
    hide(person, np.flatnonzero(inner))
    return obj


class Scarf:
    """A silk scarf wound at the neck with one free tail. `blow` is a pure function of its arguments."""

    def __init__(self, person, colour: Colour = "#1d6f70", tail: float = .60, width: float = .16) -> None:
        self.person, self.tail, self.width = person, tail, width
        base = np.asarray(person.base, float)[:13380]
        bone = person.rig.data.bones
        neck = np.array(bone["neck01"].head_local)
        spots = base[(np.abs(base[:, 2] - neck[2] - .012) < .016) & (np.abs(base[:, 0]) < .11)]
        centre = np.array([0, (spots[:, 1].min() + spots[:, 1].max()) / 2, neck[2] - .002])
        count = 90
        angle = np.linspace(0, tau, count, endpoint=False)
        aim = np.stack((np.sin(angle), -np.cos(angle), 0 * angle), 1)
        reach = ((spots - centre)[:, :2] @ aim[:, :2].T).max(0) + .006
        rows = []
        rng = np.random.default_rng(11)
        phase = rng.uniform(0, tau, 8)
        for s in np.linspace(0, 1, 23):
            swell = .017 * sin(pi * s)**.6
            ply = .0036 * np.sin(s * 21 + .5 * np.sin(angle * 2 + phase[0]) + phase[1]) + .0022 * np.sin(s * 37 + angle * 3 + phase[2])
            high = (s - .42) * .062 - .020 * np.cos(angle) * (1 - .5 * s) + .003 * np.sin(angle * 5 + phase[3])
            lean = .010 * (1 - s)
            rows.append(centre + aim * (reach + swell + ply + lean)[:, None] + np.stack((0 * angle, 0 * angle, high), 1))
        points = np.concatenate(rows)
        self.mat = cloth("silk", colour)
        uv = np.stack((np.tile(angle * .08, 23), np.repeat(np.linspace(0, width, 23), count)), 1)
        self.wrap = _mesh("Scarf wrap", points, _grid(count, 23), [self.mat], uv=uv)
        _solid(self.wrap, .0006)
        follow(self.wrap, person.rig, "neck01")
        self.across, self.along = 17, 61
        flat = np.zeros((self.across * self.along, 3))
        u, v = np.meshgrid(np.linspace(0, width, self.across), np.linspace(0, tail, self.along))
        self.sheet = _mesh("Scarf tail", flat, _grid(self.across, self.along, False), [self.mat], uv=np.stack((u.ravel(), v.ravel()), 1))
        _solid(self.sheet, .0006)
        self.root = Vector((float(centre[0]) + .045, float(centre[1]) + float(reach[count // 2]) * .75, float(centre[2]) + .004))

    def blow(self, seconds: float, wind: float = 1., direction: tuple[float, float, float] | Vector = (0, 1, 0)) -> None:
        """Shape the tail. `wind` is 0 at rest, 1 in a strong slipstream; `direction` is where the air goes, in world space."""
        rig = self.person.rig
        bone = rig.pose.bones["neck01"]
        root = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted() @ self.root
        air = Vector(direction).normalized() * min(1.4, wind) + Vector((0, 0, -1)) * max(.10, 1 - wind)
        air.normalize()
        side = air.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > .1 else Vector((1, 0, 0))
        up = side.cross(air).normalized()
        s = np.linspace(0, 1, self.along)
        q = np.linspace(-.5, .5, self.across)
        speed = 3.0 + 5.5 * wind
        grow = step(s, 0, .35) * (.35 + .65 * s)
        # Travelling waves run down the cloth; a slower sway carries the whole tail.
        wave = .052 * np.sin(tau * (1.55 * s - speed * .36 * seconds)) + .024 * np.sin(tau * (2.9 * s - speed * .61 * seconds) + 1.3)
        sway = .06 * np.sin(1.7 * seconds + .4) + .035 * np.sin(2.9 * seconds + 2.)
        lift = (wave * min(1.2, wind + .12)) * grow + sway * s**1.6 * min(1., wind + .1)
        drift = (.034 * np.sin(tau * (1.1 * s - speed * .29 * seconds) + .7) + .5 * sway * s) * grow * min(1., wind + .1)
        reach = np.concatenate(([0], np.cumsum(np.sqrt(np.maximum(.08, 1 - np.minimum(.92, (np.gradient(lift, s * self.tail)**2)))) [1:]))) / (len(s) - 1)
        gather = .16 + .84 * step(s, 0, .30)
        pleat = .010 * np.sin(q[None] * 24 + 1.) * (1 - step(s, .05, .6))[:, None]
        twist = (.55 * np.sin(tau * (.75 * s - speed * .23 * seconds)) * grow)[:, None]
        wide = q[None] * self.width * gather[:, None]
        flutter = .012 * np.sin(tau * (3.6 * s[:, None] - speed * .8 * seconds + q[None] * .9)) * grow[:, None] * min(1., wind) * (2 * np.abs(q[None]))
        a, b, c = np.array(air), np.array(side), np.array(up)
        point = (np.array(root) + (reach * self.tail)[:, None, None] * a + (drift[:, None] + wide * np.cos(twist))[..., None] * b
                 + (lift[:, None] + wide * np.sin(twist) + pleat + flutter)[..., None] * c)
        self.sheet.data.vertices.foreach_set("co", point.astype(np.float32).ravel())
        self.sheet.data.update()


def scarf(person, colour: Colour = "#1d6f70", tail: float = .60) -> Scarf:
    made = Scarf(person, colour, tail)
    made.blow(0., 0.)
    return made

