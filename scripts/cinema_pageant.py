"""The winner of the island pageant and two press photographers, for the take `miss`.

She waves, blows a kiss and waves again while the flashes go off. Times in pose() are fractions of the six seconds
and match the sound cues in art/film-audio/cues.json.
"""

from collections.abc import Callable
from dataclasses import replace
from math import cos, exp, pi, radians, sin, tau
from typing import Any

import bmesh
import bpy
import cinema_people as people
import numpy as np
from cinema_flora import Garden
from cinema_look import (
    aim,
    budget,
    camera,
    glass,
    grade,
    lens,
    metal,
    plastic,
    shake,
    sky,
)
from cinema_shapes import Shape, glow, surface
from cinema_shore import TROPICAL, Sand, Sea, Surf, add_haze, distant_sea, sand_material
from cinema_staging import bounce
from cinema_wardrobe import STYLES, dress, follow, hair, hat
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

SECONDS = 6
FLASHES = ((.27, 0), (.43, 1), (.66, 0), (.81, 1))
ARMS = ("upperarm", "lowerarm", "wrist", "finger", "metacarpal", "shoulder01")


def reach(q: float, start: float, end: float) -> float:
    """Smooth 0..1 with the speed curve of a hand that starts and stops."""
    x = min(1., max(0., (q - start) / (end - start)))
    return x * x * x * (10 - 15 * x + 6 * x * x)


# What she wears -----------------------------------------------------------------------------------------------------

def wear(who: people.Person, obj: bpy.types.Object, points: np.ndarray, body: np.ndarray, weights: list[dict[str, float]]) -> None:
    """Bind a mesh modelled at rest to the skin under it."""
    tree = KDTree(len(body))
    for k, point in enumerate(body):
        tree.insert(point, k)
    tree.balance()
    share: dict[str, dict[int, float]] = {}
    for k, point in enumerate(points):
        near = tree.find_n(point, 6)
        total = sum(1 / (distance + .004) for _, _, distance in near)
        for _, index, distance in near:
            for bone, weight in weights[index].items():
                row = share.setdefault(bone, {})
                row[k] = row.get(k, 0.) + weight / (distance + .004) / total
    for bone, row in share.items():
        group = obj.vertex_groups.new(name=bone)
        for k, weight in row.items():
            group.add([k], weight, "REPLACE")
    obj.parent = who.rig
    modifier = obj.modifiers.new("Armature", "ARMATURE")
    assert isinstance(modifier, bpy.types.ArmatureModifier)
    modifier.object = who.rig


def hull(flat: np.ndarray) -> np.ndarray:
    """Convex outline of 2D points, counter-clockwise."""
    order = flat[np.lexsort((flat[:, 1], flat[:, 0]))]

    def half(rows: np.ndarray) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        for p in rows:
            while len(out) > 1:
                (ax, ay), (bx, by) = out[-1] - out[-2], p - out[-2]
                if ax * by - ay * bx > 0:
                    break
                out.pop()
            out.append(p)
        return out[:-1]
    return np.array(half(order) + half(order[::-1]))


def sash(who: people.Person, cloth: list[bpy.types.Object]) -> None:
    """A satin sash from the left shoulder to the right hip, stretched over dress and body like a real band."""
    count = len(who.body.data.vertices)
    names = {group.index: group.name for group in who.body.vertex_groups}
    weights = [{names[g.group]: g.weight for g in v.groups if g.weight > .01} for v in who.body.data.vertices]
    body = np.asarray(who.base, float)[:count]
    torso = np.array([sum(w for bone, w in row.items() if bone.startswith(ARMS)) < .25 for row in weights])
    torso &= (body[:, 2] < who.head["neck02"].z) & (body[:, 2] > who.head["upperleg01.L"].z - .12)
    skin = body[torso]
    layers = [skin]
    for obj in cloth:
        points = np.empty(len(obj.data.vertices) * 3, np.float32)
        obj.data.vertices.foreach_get("co", points)
        points = points.reshape(-1, 3)
        layers.append(points[(points[:, 2] > skin[:, 2].min()) & (np.abs(points[:, 0]) < .24)])
    solid = np.concatenate(layers)

    shoulder = who.head["upperarm01.L"]
    top = np.array([shoulder.x * .60, 0, shoulder.z + .03])
    low = np.array([-.175, 0, who.head["upperleg01.L"].z + .075])
    along = (top - low) / np.linalg.norm(top - low)
    across = np.array([-along[2], 0, along[0]])
    rows = []
    offsets = np.linspace(-.049, .049, 11)
    for offset in offsets:
        level = (solid - low) @ across
        band = solid[np.abs(level - offset) < .016]
        flat = np.stack(((band - low) @ along, -band[:, 1]), -1)
        ring = hull(flat)
        middle = (ring.min(0) + ring.max(0)) / 2
        out = ring - middle
        ring = middle + out * (1 + .0045 / np.linalg.norm(out, axis=1, keepdims=True))
        loop = np.concatenate((ring, ring[:1]))
        length = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))))
        # Every row starts at the hip and climbs the front first, the way the lettering reads.
        start = np.argmin(ring[:, 0] - .35 * ring[:, 1])
        s = (length[start] - np.linspace(0, 1, 241) * length[-1]) % length[-1]
        path = np.stack([np.interp(s, length, loop[:, k]) for k in (0, 1)], -1)
        for _ in range(5):
            path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
        rows.append(low + path[:, :1] * along + offset * across + path[:, 1:] * np.array([0, -1., 0]))
    grid = np.array(rows)
    # Soft gathers fan out from the rosette at the hip.
    s = np.linspace(0, 1, 241)
    gather = np.exp(-s / .07) + np.exp(-(1 - s) / .07)
    normal = np.cross(np.gradient(grid, axis=1), np.gradient(grid, axis=0))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    sign = np.sign((normal[:, 60] * np.array([0, -1., 0])).sum(-1).mean()) or 1.
    normal *= sign
    v = offsets[:, None] / .049
    ripple = .0032 * gather * np.sin(v * 9) + .0010 * np.sin(v * 4 + s * 21) + .0007 * np.sin(v * 7 - s * 34)
    centre = grid.mean(0, keepdims=True)
    grid = centre + (grid - centre) * (1 - .45 * gather)[None, :, None] + normal * (ripple + .001)[..., None]

    satin = satin_material("Cerise satin", (.56, .022, .14))
    gold = metal("brass", rough=.32, name="Gold braid")
    shape = Shape(4)
    shape.sheet(satin, grid if sign > 0 else grid[::-1], thick=.0009)
    for edge in (0, -1):
        shape.tube(gold, grid[edge] + normal[edge] * .0008, .0021, 8, caps=False)
    knot = grid[5, 0]
    face = Matrix.Translation(Vector(knot)) @ Vector(normal[5, 2]).to_track_quat("Z", "Y").to_matrix().to_4x4()
    with shape.at(face):
        for ring, (radius, lift, petals) in enumerate(((.037, .004, 13), (.027, .009, 11), (.016, .013, 8))):
            for k in range(petals):
                a = tau * k / petals + ring * .4
                with shape.at(Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((radius * .55, 0, lift))):
                    u, w = np.meshgrid(np.linspace(-1, 1, 5), np.linspace(0, 1, 5))
                    shape.sheet(satin, np.stack((w * radius * .55, u * radius * .30 * (.55 + .45 * w), .006 * w * (1 - .8 * w) - .003 * u ** 2), -1),
                                thick=.0006)
        shape.lathe(gold, ((.0, .014), (.009, .014), (.009, .017), (.006, .0195), (.0, .0205)), 24)
    for side, length in ((-.022, .235), (.018, .29)):
        u, w = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(0, 1, 22))
        fall = np.stack((knot[0] + side + u * .030 * (.45 + .55 * w ** .6) + .010 * side / .02 * w, np.full_like(u, knot[1]) + .012 - .022 * w
                         + .005 * np.sin(u * 3.2 + side * 90) * w, knot[2] - .012 - w * length + .012 * u * side / .02 * w), -1)
        shape.sheet(satin, fall, thick=.0008)
    band = shape.build("Pageant sash")
    points = np.empty(len(band.data.vertices) * 3, np.float32)
    band.data.vertices.foreach_get("co", points)
    wear(who, band, points.reshape(-1, 3).astype(float), skin, [w for w, keep in zip(weights, torso, strict=True) if keep])

    letters = embroidery("MISS HOLIDAY", .058, grid, normal, offsets, along, metal("brass", rough=.28, name="Gold thread"))
    points = np.empty(len(letters.data.vertices) * 3, np.float32)
    letters.data.vertices.foreach_get("co", points)
    wear(who, letters, points.reshape(-1, 3).astype(float), skin, [w for w, keep in zip(weights, torso, strict=True) if keep])


def embroidery(text: str, size: float, grid: np.ndarray, normal: np.ndarray, offsets: np.ndarray, along: np.ndarray,
               thread: bpy.types.Material) -> bpy.types.Object:
    """Raised letters that follow the front of the band, centred just below the breastbone, clear of her hair. `along` is the band's direction."""
    curve = bpy.data.curves.new("Sash lettering", "FONT")
    assert isinstance(curve, bpy.types.TextCurve)
    curve.body, curve.size, curve.align_x, curve.align_y = text, size, "CENTER", "CENTER"
    curve.space_character, curve.extrude, curve.bevel_depth, curve.resolution_u = 1.12, .0006, .0005, 5
    curve.offset = .0011
    source = bpy.data.objects.new("Sash lettering", curve)
    mesh = bpy.data.meshes.new_from_object(source)
    bpy.data.objects.remove(source)
    work = bmesh.new()
    work.from_mesh(mesh)
    bmesh.ops.triangulate(work, faces=work.faces)
    for _ in range(4):
        long = [edge for edge in work.edges if edge.calc_length() > .007]
        if not long:
            break
        bmesh.ops.subdivide_edges(work, edges=long, cuts=1)
        bmesh.ops.triangulate(work, faces=work.faces)
    work.to_mesh(mesh)
    work.free()
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3).astype(float)
    # Rows start at different places on the hip, so each is measured from the line across the band at the breastbone.
    front = grid.shape[1] // 2
    centre = grid[len(grid) // 2, :front]
    level = centre[np.abs(centre[:, 0] + .040).argmin()] @ along
    spots, fronts = [], []
    for line, face in zip(grid, normal, strict=True):
        run = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))))
        at = run[np.abs(line[:front] @ along - level).argmin()] + points[:, 0]
        spots.append(np.stack([np.interp(at, run, line[:, k]) for k in range(3)], -1))
        fronts.append(np.stack([np.interp(at, run, face[:, k]) for k in range(3)], -1))
    row = np.interp(points[:, 1], offsets, np.arange(len(offsets)))
    i = np.clip(row.astype(int), 0, len(offsets) - 2)
    part, each = (row - i)[:, None], np.arange(len(points))

    def blend(field: np.ndarray) -> np.ndarray:
        return field[i, each] * (1 - part) + field[i + 1, each] * part
    moved = blend(np.array(spots)) + blend(np.array(fronts)) * (points[:, 2:] + .0012)
    mesh.vertices.foreach_set("co", moved.astype(np.float32).ravel())
    mesh.materials.clear()
    mesh.materials.append(thread)
    mesh.update()
    obj = bpy.data.objects.new("Sash lettering", mesh)
    scene = bpy.context.scene
    assert scene is not None and scene.collection is not None
    scene.collection.objects.link(obj)
    return obj


def satin_material(name: str, colour: tuple[float, float, float]) -> bpy.types.Material:
    """Warp-faced satin: a broad highlight across the threads and a paler graze."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    assert tree is not None
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, value in {"Base Color": (*colour, 1), "Roughness": .34, "Anisotropic": .75, "Sheen Weight": .35, "Sheen Roughness": .4,
                       "Specular IOR Level": .65}.items():
        shader.inputs[key].default_value = value
    place_ = tree.nodes.new("ShaderNodeTexCoord")
    crumple = tree.nodes.new("ShaderNodeTexNoise")
    crumple.inputs["Scale"].default_value, crumple.inputs["Detail"].default_value = 38, 4
    tree.links.new(place_.outputs["Object"], crumple.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value, bump.inputs["Strength"].default_value = .0016, .5
    tree.links.new(crumple.outputs[0], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def tiara(who: people.Person, lift: float = .016) -> None:
    """Silver scrollwork with cut crystals on a band that follows the skull, `lift` metres off the skin for the hair."""
    base = np.asarray(who.base, float)[:people.BODY]
    top = base[:, 2].max()
    skull = base[(base[:, 2] > top - .085) & (np.abs(base[:, 0]) < .12)]
    centre = (skull.min(0) + skull.max(0)) / 2
    level = top - .036
    silver = metal("chrome", rough=.12, name="Tiara silver")
    stone = glass((.97, .985, 1.), solid=True, dirt=0., name="Crystal")
    next(n for n in stone.node_tree.nodes if n.type == "BSDF_PRINCIPLED" or n.type == "BSDF_GLASS").inputs["IOR"].default_value = 1.9
    slice_ = skull[np.abs(skull[:, 2] - level) < .012]
    wide = np.abs(slice_[:, 0]).max() + lift
    deep = centre[1] - slice_[:, 1].min() + lift

    def spot(a: float, up: float) -> tuple[float, float, float]:
        # The front leans a little forward with height.
        return (wide * sin(a) * (1 + up * .8), centre[1] - deep * cos(a) * (1 + up * 1.1), level + up - .020 * (1 - cos(a)))

    s = Shape(5)
    reach_ = radians(82)
    arc = np.linspace(-reach_, reach_, 90)
    for up, radius in ((.0, .0021), (.0085, .0014)):
        s.tube(silver, [spot(a, up) for a in arc], radius, 10)

    def gem(a: float, up: float, size: float) -> None:
        at = Vector(spot(a, up))
        out = Vector((sin(a), -cos(a), .15)).normalized()
        with s.at(Matrix.Translation(at + out * size * .35) @ out.to_track_quat("Z", "Y").to_matrix().to_4x4()):
            s.lathe(stone, ((.0, -size * .8), (size, -.0), (size, size * .10), (size * .58, size * .42), (.0, size * .42)), 8, sharp=1.)
            for k in range(4):
                b = tau * k / 4 + pi / 4
                s.tube(silver, [(size * .9 * cos(b), size * .9 * sin(b), -size * .3), (size * .92 * cos(b), size * .92 * sin(b), size * .28)], size * .10, 6)

    for k in range(33):
        gem(-reach_ * .97 + 2 * reach_ * .97 * k / 32, .0043, .0021)
    for k in range(-4, 5):
        a, high = k * .245, .046 * (1 - abs(k) / 6.2) ** 1.25 + .004
        turn = .115
        for side in (-1, 1):
            curl = [spot(a + side * turn * (1 - t) ** .8 * cos(t * 1.2), .0085 + high * t) for t in np.linspace(0, 1, 14)]
            s.tube(silver, curl, np.linspace(.0013, .0009, 14).tolist(), 8)
            loop = [spot(a + side * (.052 + .026 * cos(t)), .0085 + high * .33 + .0085 * sin(t)) for t in np.linspace(-.6, 4.6, 16)]
            s.tube(silver, loop, .0008, 7)
        gem(a, .0085 + high + .003, .0042 if k else .0068)
        gem(a, .0085 + high * .36, .0028)
    obj = s.build("Tiara")
    obj.data.transform(Matrix.Translation((0, centre[1], level)) @ Matrix.Rotation(radians(-9), 4, "X") @ Matrix.Translation((0, -centre[1], -level)))
    follow(obj, who.rig, "head")


# The press ----------------------------------------------------------------------------------------------------------

class PressCamera:
    """A reflex camera with a flash on top, held to the eye. The lens looks along local -Y."""

    def __init__(self, label: str) -> None:
        s = Shape(3)
        black = plastic((.018, .018, .020), rough=.5, name="Camera body")
        chrome = metal("chrome", rough=.3, name="Camera chrome")
        front = glass((.80, .86, .95), dirt=0., name="Camera glass")
        s.box(black, (-.072, -.018, -.045), (.072, .020, .032), bevel=.006)
        s.box(chrome, (-.071, -.017, .030), (.071, .019, .040), bevel=.004)
        s.box(black, (-.024, -.022, .036), (.024, .022, .060), bevel=.007)
        s.box(black, (-.014, .018, .040), (.014, .027, .056), bevel=.004)
        s.box(black, (-.070, .019, -.040), (.040, .0225, .024), bevel=.002)
        with s.at(Matrix.Translation((0, -.016, -.004)) @ Matrix.Rotation(pi / 2, 4, "X")):
            s.lathe(black, ((.031, 0), (.033, .004), (.033, .030), (.036, .034), (.036, .062), (.034, .066), (.034, .092), (.030, .093), (.029, .080)), 40)
            s.lathe(front, ((.029, .080), (.015, .085), (.0, .0865)), 40)
        for x in (-.052, .050):
            with s.at(Matrix.Translation((x, 0, .039))):
                s.lathe(chrome, ((.010, 0), (.010, .007), (.008, .009), (.0, .009)), 24)
        s.box(black, (-.016, -.016, .060), (.016, .016, .078), bevel=.003)
        s.box(black, (-.037, -.030, .078), (.037, .030, .128), bevel=.006)
        self.lamp = glow((.90, .95, 1.), 1.).copy()
        self.lamp.name = f"{label} flash window"
        s.box(self.lamp, (-.031, -.0315, .084), (.031, -.0298, .122), bevel=.001)
        self.body = s.build(f"{label} camera")
        self.body.rotation_mode = "QUATERNION"
        data = bpy.data.lights.new(f"{label} flash", "AREA")
        data.shape, data.size, data.size_y, data.color = "RECTANGLE", .062, .038, (.92, .96, 1.)
        self.light = bpy.data.objects.new(data.name, data)
        self.light.rotation_mode = "QUATERNION"
        scene = bpy.context.scene
        assert scene is not None and scene.collection is not None
        scene.collection.objects.link(self.light)

    def place(self, frame: Matrix, flash: float) -> None:
        self.body.location, self.body.rotation_quaternion = frame.translation, frame.to_quaternion()
        front = frame @ Matrix.Translation((0, -.034, .103)) @ Matrix.Rotation(-pi / 2, 4, "X")
        self.light.location, self.light.rotation_quaternion = front.translation, front.to_quaternion()
        self.light.data.energy = 46 * flash
        assert self.lamp.node_tree is not None
        for node in self.lamp.node_tree.nodes:
            for socket in node.inputs:
                if socket.name in {"Strength", "Emission Strength"}:
                    socket.default_value = .05 + 260 * flash


def photographer(name: str, label: str, shirt: str, style: str, colour: str, topped: bool) -> people.Person:
    who = people.person(name, label=label, detail=1)
    # Out of focus and cut off at the waist by the frame, so plain cloth will do.
    dress(who, ["shirt", "trousers"], colours={"shirt": shirt, "trousers": "#5b5748"}, cheap=True)
    hair(who, style, colour, strands=.4, under=.66 if topped else None)
    if topped:
        hat(who, "straw")
    return who


def shoot(who: people.Person, tool: PressCamera, ground: Vector, heading: float, target: Vector, t: float, seed: int, flash: float) -> None:
    """Crouch, keep the finder on the target and squeeze off a picture."""
    who.reset()
    who.crouch(ground, heading, depth=.50 + .015 * sin(t * .9 + seed), width=.42)
    who.look(target, head=.95)
    who.breathe(t + seed)
    who.solve()
    eye = who.point("eye.R")
    toward = (target - eye).normalized()
    side = toward.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(toward)
    frame = Matrix((-side, -toward, up)).transposed().to_4x4()
    frame.translation = eye + toward * .046 - up * .046 + Vector((0, 0, .0015 * sin(t * 2.3 + seed)))
    tool.place(frame, flash)
    right, left = frame @ Vector((-.075, .000, -.012)), frame @ Vector((.034, -.052, -.034))
    who.arm("R", right + side * .035 - toward * .075 - up * .035, palm=-side * .75 + toward * .5, fingers=toward * .55 + up * .65 - side * .2,
            elbow=right + side * .25 - up * .5)
    who.arm("L", left - side * .01 - toward * .085 - up * .045, palm=up, fingers=toward * .8 + side * .5, elbow=left - side * .15 - up * .5)
    who.hand("R", "claw", .75)
    who.hand("L", "claw", .8)
    who.face(blink_l=.9, squint=.2)
    who.update()


# The take -----------------------------------------------------------------------------------------------------------

def layers(phi: np.ndarray, height: np.ndarray, _x: np.ndarray) -> np.ndarray:
    """Hair length in metres by the root's angle from the face and height: shorter in front, longest from the crown."""
    front = np.clip((62 - phi) / 40, 0, 1)
    return .37 + .10 * np.clip((height - .6) / .35, 0, 1) - .09 * front * front * (3 - 2 * front)


def waves(obj: bpy.types.Object, who: people.Person) -> None:
    """Comb large waves into hanging hair. Neighbouring strands swing together, so that the waves show from a distance."""
    curves = obj.data
    assert isinstance(curves, bpy.types.Curves)
    count = len(curves.curves)
    flat = np.empty(len(curves.points) * 3, np.float32)
    curves.attributes["position"].data.foreach_get("vector", flat)
    path = flat.reshape(count, -1, 3).astype(float)
    axis = who.head["head"]
    along = np.concatenate((np.zeros((count, 1)), np.linalg.norm(np.diff(path, axis=1), axis=2).cumsum(1)), 1)
    tip = path[:, -1, :2] - np.array((axis.x, axis.y))
    angle = np.arctan2(tip[:, 0], -tip[:, 1])[:, None]
    luck = np.random.default_rng(12).normal(0, .28, (count, 1))
    away = tip / np.maximum(np.linalg.norm(tip, axis=1, keepdims=True), 1e-6)
    beside = np.stack((-away[:, 1], away[:, 0]), -1)
    # The roots stay flat under the tiara. Locks about 25 mm wide part from one another toward the tips.
    grown = np.clip((along - .09) / .16, 0, 1) ** 1.3
    turn = along / .105 * tau + 1.5 * np.sin(angle * 2.3 + .8) + 1.1 * np.sin(angle * 5.1) + luck
    lock = np.cos(angle * 19 + 1.2 * np.sin(angle * 4) + along * 5)
    path[..., :2] += (grown * (.0075 * (1 + np.sin(turn)) + .0045 * lock))[..., None] * away[:, None]
    path[..., :2] += (grown * .0085 * np.cos(turn))[..., None] * beside[:, None]
    curves.attributes["position"].data.foreach_set("vector", path.astype(np.float32).ravel())
    curves.update_tag()


def shore() -> tuple[Garden, Sea, Sand]:
    day = sky("clear", azimuth=-.98, elevation=radians(37), ground=(.34, .30, .22))

    def beach(x: Any, y: Any) -> Any:
        """Level where people stand, then one steady slope that meets the water about 16 m out."""
        out = np.clip(np.asarray(y, float) - 3, 0, 90)
        lumps = .022 * np.sin(np.asarray(x) * 1.7 + 1) * np.cos(np.asarray(y) * 1.4) + .010 * np.sin(np.asarray(x) * 5 + np.asarray(y) * 4)
        return .95 - .086 * (out - 1.5 * (1 - np.exp(-out / 1.5))) + lumps * np.clip(1 - out / 6, 0, 1)

    def height(x: Any, y: Any) -> Any:
        # The scanned dry sand dips under the shore's own sand, which takes over where the waves can reach.
        far = np.asarray(y, float)
        return beach(x, y) - .05 * np.clip((far - 9.8) / 1.2, 0, 1) - 3. * (far > 13)

    garden = Garden(seed=59, wind=3.6, heading=.35)
    garden.ground((60, 44), height, "sand", center=(0, 4), cells=240, focus=2.4)
    stage = Shape(9)
    boards = surface("wood_table_worn", (.50, .37, .235), size=1.3, vary=.16, rough=.7, bump=1.2)
    for k in range(17):
        y = -1.15 + k * .142
        stage.box(boards, (-1.9 + stage.rng.uniform(-.03, .03), y, .955), (1.9 + stage.rng.uniform(-.03, .03), y + .135, .995), bevel=.003, grain=0)
    for y in (-1.0, 0., 1.1):
        stage.box(boards, (-1.8, y - .05, .80), (1.8, y + .05, .955), bevel=.004, grain=0)
    stage.build("Stage")
    for x, y, r, flower in ((-1.55, 1.75, .46, "hibiscus"), (1.62, 1.62, .52, "hibiscus"), (2.35, 2.2, .60, "bougainvillea"),
                            (-2.5, 2.3, .62, "plumeria"), (-3.6, 2.9, .8, "bougainvillea"), (3.7, 3.0, .85, "hibiscus")):
        garden.bush((x, y, float(height(x, y))), r, flower=flower)
    garden.palm((3.9, 3.4, float(height(3.9, 3.4))), 6.2, lean=1.5, turn=2.6)
    garden.palm((-5.4, 4.6, float(height(-5.4, 4.6))), 7.0, lean=1.2, turn=.5)
    # A forested headland on the right and an island far out on the left, both in the same haze as the sea.
    garden.jungle((46, 400), (330, 330), depth=130, height=46, beach=9, density=.6, palms=16, seed=2)
    garden.island((-420, 1500, 0), radius=240, peak=80, seed=3, palms=0, veil=0)
    for mat in list(bpy.data.materials):
        if mat.name.startswith(("distant land", "forest")):
            add_haze(mat, 5000.)
    surf = Surf(lambda x, y: -beach(x, y), (-50, 11, 50, 70), height=.16, period=4.6, heading=-pi / 2 + .14, slope=.086)
    sea = distant_sea(5.2, -1.9, swell=.10, water=TROPICAL, depth=lambda x, y: -beach(x, y), level=0., effects=[surf], sun=day.sun,
                      columns=420, rows=400)
    sand = Sand(lambda x, y: beach(x, y) - .05 * np.clip((11 - np.asarray(y, float)) / 1.2, 0, 1), surf, sea=sea,
                material=sand_material(dry=(.62, .55, .44), wet=(.36, .30, .22)))
    return garden, sea, sand


def miss() -> Callable[[float], None]:
    garden, sea, sand = shore()
    grade(exposure=-.65)
    lens()
    budget(samples=96)
    cam = camera(48, 3.5)
    winner = people.person("mara", label="winner", eyes="green", hair=(.060, .028, .013), sheen=.55, flush=.55, tint=(1.0, .90, .80))
    worn = dress(winner, "sundress", colours={"dress": "#1f7f7a"}, fabrics={"dress": "linen"})
    # Her feet are never in the picture. Her head is at most 120 pixels high, so half the hairs cover it.
    STYLES["pageant"] = replace(STYLES["long"], length=layers, volume=.015, lift=.42, wave=(.002, .08), clump=.6, frizz=.003, fall=.95, part=.026)
    waves(hair(winner, "pageant", "chestnut", strands=.6), winner)
    sash(winner, [garment.obj for garment in worn.values()])
    tiara(winner)
    # A reflector between the photographers, or the upper lip would shade the smile.
    bounce(winner, Vector((-.1, -1.9, 1.1)), Vector((0, .05, 2.5)), 38., (.7, .7))
    press = (photographer("leon", "left press", "#e6e1d4", "side_part", "sandy", False),
             photographer("kenji", "right press", "#6f7f8d", "crew", "black", True))
    tools = PressCamera("Left"), PressCamera("Right")
    ground = Vector((.0, .05, .995))

    def pose(q: float) -> None:
        t = q * SECONDS
        garden.sway(t)
        flashes = [sum(exp(-((q - at) / .0075) ** 2) for at, who in FLASHES if who == k) for k in (0, 1)]
        up = reach(q, .10, .27)
        down = reach(q, .87, .985)
        kiss = reach(q, .515, .585) * (1 - reach(q, .70, .78))
        blow = reach(q, .600, .665)
        weight = .75 - 1.35 * reach(q, .38, .56) + 1.2 * reach(q, .80, .97)

        spot = Vector((-.62 + .84 * q, -4.42 + .32 * q, 2.26 + .06 * q)) + shake(q, SECONDS, .8)
        winner.reset()
        winner.stand(ground, .10 + .10 * sin(q * tau), width=.13, shift=weight, toes=.20)
        winner.spine(bend=-.03 + .05 * blow * (1 - reach(q, .70, .8)), side=-.05 * weight, twist=.10 * sin(q * tau + .6))
        winner.neck(side=.07 * sin(q * tau * .8 + .4) + .05 * kiss, bend=.02 * kiss)
        eyes = Vector((-.9, -2.2, 1.85)).lerp(Vector((.75, -2.1, 1.85)), reach(q, .30, .46))
        eyes = eyes.lerp(spot, reach(q, .52, .60)).lerp(Vector((-.7, -2.6, 1.95)), reach(q, .72, .86))
        winner.look(eyes, head=.62)
        winner.breathe(t, rate=.28)
        winner.solve()
        chest = winner.point("spine01")
        # Left hand on the hip, fingers forward.
        hip = winner.point("upperleg01.L")
        winner.arm("L", hip + Vector((.115, .03, .115)), palm=(-.95, .15, -.1), fingers=(-.25, -.80, -.45), elbow=hip + Vector((.55, .22, .35)))
        winner.hand("L", "flat", .7)
        # At rest the arm hangs clear of the skirt.
        fall = hip + Vector((-2 * hip.x + ground.x * 2 - .235, -.055, -.04))
        slack = fall + Vector((-.10, .25, .4))
        winner.arm("R", fall, palm=(.95, .2, 0), fingers=(.05, -.18, -1), elbow=slack)
        # The wave turns the open palm from side to side; the forearm hardly moves.
        beat = sin(t * tau * 1.45) * min(1., up * 1.2)
        wave = chest + Vector((-.335 - .018 * beat, -.225, .235))
        palm = Vector((.62 * beat, -1, .04))
        winner.arm("R", wave, palm=palm, fingers=(-.10 - .10 * beat, -.08, 1), elbow=chest + Vector((-.42, -.12, -.25)), blend=up)
        lips = winner.mouth()
        out = -(lips.to_3x3() @ Vector((0, 1, 0)))
        aloft = Vector((0, 0, 1))
        side = out.cross(aloft)
        # The fingers rise to the lower lip from below and in front, or the hand would hide the mouth from this low camera.
        to_lips = lips.translation + out * .103 - aloft * .143 + side * .046
        winner.arm("R", to_lips, palm=-out * .92 - side * .2 - aloft * .3, fingers=aloft * .90 - side * .28 - out * .34, elbow=to_lips + side * .22 - aloft * .4, blend=kiss)
        # It leaves to the side, so that neither her laughing face nor the sash is covered.
        away = lips.translation + out * .24 - aloft * .125 + side * .19
        winner.arm("R", away, palm=aloft - out * .25, fingers=out * .92 + aloft * .22, elbow=away + side * .2 - aloft * .4 - out * .2, blend=blow * kiss)
        if down:
            winner.arm("R", fall, palm=(.95, .2, 0), fingers=(.05, -.18, -1), elbow=slack, blend=down)
        winner.hand("R", "relaxed", 1.)
        winner.hand("R", "open", .75 * max(up, kiss) * (1 - down), spread=.12)
        winner.hand("R", "flat", kiss * (1 - .3 * blow))
        pucker = reach(q, .540, .585) * (1 - reach(q, .615, .655))
        smile = 1 - .85 * pucker
        joy = (.35 * up + .65 * blow) * (1 - down) * smile
        winner.face(grin=(.62 + .30 * joy) * smile, smile=.25 * smile, pucker=.95 * pucker, squint=.12 * smile + .08 * joy,
                    jaw=.09 * joy, stretch=.22 * joy, mouthUpperUpLeft=.42 * joy, mouthUpperUpRight=.42 * joy,
                    brow_up=.34 + .20 * reach(q, .60, .67) * (1 - reach(q, .74, .8)), cheekPuff=.10 * pucker,
                    blink=max(people.blinks(t + .4, seed=5, every=2.6), .85 * reach(q, .555, .585) * (1 - reach(q, .600, .625))))
        winner.update()

        focus = winner.point("eye.L")
        spots = Vector((-.80, -1.98, .93)), Vector((.62, -1.86, .93))
        for k in (0, 1):
            toward = focus - spots[k]
            shoot(press[k], tools[k], spots[k], people.facing(toward.x, toward.y) + (.12 if k else -.12), focus, t, k * 3, flashes[k])

        aim(cam, spot, Vector((-.02 - .06 * up, .08, 2.165 + .05 * up)), focus=focus)
        sea.pose(t)
        sand.pose(t)

    return pose


def setup(name: str) -> Callable[[float], None]:
    return {"miss": miss}[name]()
