"""Anatomy tools behind cinema_fauna: lofts, fused skins, bones, fur, feathers and shaders.

Units are metres and radians. Animals face local +X with +Z up and +Y to their left.
Poses move vertices directly, so they never depend on the previous frame and keep one topology
for motion blur.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import tau
from typing import Any

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

Array = np.ndarray
Point = Sequence[float] | Vector | Array


def smooth(low: Any, high: Any, value: Any) -> Any:
    """Return an eased 0 to 1 step between low and high."""
    t = np.clip((np.asarray(value, float)-low)/(high-low), 0., 1.)
    t = t*t*(3-2*t)
    return float(t) if t.ndim == 0 else t


def spline(rows: Any, count: int, at: Array | None = None) -> Array:
    """Interpolate rows without overshoot. The first column drives the others when it increases."""
    data = np.asarray(rows, float)
    if np.all(np.diff(data[:, 0]) > 0):
        knots = data[:, 0]
    else:
        steps = np.linalg.norm(np.diff(data[:, :3], axis=0), axis=1)
        knots = np.concatenate(([0.], np.cumsum(np.maximum(steps, 1e-9))))
    where = np.linspace(knots[0], knots[-1], count) if at is None else np.asarray(at, float)
    gap = np.diff(knots)[:, None]
    slope = np.diff(data, axis=0)/gap
    tangent = np.empty_like(data)
    tangent[0], tangent[-1] = slope[0], slope[-1]
    left, right = slope[:-1], slope[1:]
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = 2*left*right/(left+right)
    tangent[1:-1] = np.where(left*right > 0, mean, 0.)
    i = np.clip(np.searchsorted(knots, where, side="right")-1, 0, len(knots)-2)
    h = gap[i]
    t = ((where-knots[i])/h[:, 0])[:, None]
    return ((2*t**3-3*t**2+1)*data[i]+(t**3-2*t**2+t)*h*tangent[i]
            + (3*t**2-2*t**3)*data[i+1]+(t**3-t**2)*h*tangent[i+1])


def unit(vectors: Array) -> Array:
    return vectors/np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-12)


@dataclass
class Shape:
    points: Array
    faces: list[tuple[int, ...]]
    uv: Array
    slots: list[int] = field(default_factory=list)

    def moved(self, matrix: Matrix) -> "Shape":
        return Shape(transform(np.array(matrix), self.points), self.faces, self.uv, self.slots)


def transform(matrix: Array, points: Array) -> Array:
    return points @ matrix[:3, :3].T+matrix[:3, 3]


def join(shapes: Sequence[Shape]) -> Shape:
    points, faces, uv, slots, base = [], [], [], [], 0
    for shape in shapes:
        points.append(shape.points)
        uv.append(shape.uv)
        faces.extend(tuple(i+base for i in face) for face in shape.faces)
        slots.extend(shape.slots or [0]*len(shape.faces))
        base += len(shape.points)
    return Shape(np.concatenate(points), faces, np.concatenate(uv), slots)


def sweep(rows: Any, count: int = 24, sides: int = 24, *, up: Point = (0, 0, 1),
          power: float = 2.) -> Shape:
    """Loft ellipses along rows of (x, y, z, half width, height above, depth below)."""
    data = spline(rows, count)
    path = data[:, :3]
    ahead = unit(np.gradient(path, axis=0))
    side = unit(np.cross(np.asarray(up, float), ahead))
    lift = np.cross(ahead, side)
    angle = np.arange(sides)*tau/sides
    c, s = np.cos(angle), np.sin(angle)
    c, s = np.sign(c)*np.abs(c)**(2/power), np.sign(s)*np.abs(s)**(2/power)
    wide, high, low = data[:, 3], data[:, 4], data[:, 5]
    rings = (path[:, None]+side[:, None]*(wide[:, None]*c)[..., None]
             + lift[:, None]*(np.where(s > 0, high[:, None], low[:, None])*s)[..., None])
    points = np.concatenate((rings.reshape(-1, 3), path[:1], path[-1:]))
    faces: list[tuple[int, ...]] = []
    for i in range(count-1):
        for j in range(sides):
            a, b = i*sides+j, i*sides+(j+1) % sides
            faces.append((a, b, b+sides, a+sides))
    first, last = count*sides, count*sides+1
    for j in range(sides):
        k = (j+1) % sides
        faces.append((first, k, j))
        faces.append((last, (count-1)*sides+j, (count-1)*sides+k))
    along = np.repeat(np.linspace(0, 1, count), sides)
    uv = np.stack((along, np.tile(np.arange(sides)/sides, count)), 1)
    return Shape(points, faces, np.concatenate((uv, [(0, .5), (1, .5)])))


def limb(joints: Any, radii: Any, *, flat: float = 1., count: int = 18,
         sides: int = 14, up: Point = (1, 0, 0)) -> Shape:
    """Sweep a limb through joints. Flat scales the radius across the body."""
    return sweep([(*p, r*flat, r, r) for p, r in zip(joints, radii, strict=True)], count, sides, up=up)


def ball(center: Point, radii: Point, *, sides: int = 24, rings: int = 14, turn: Matrix | None = None) -> Shape:
    theta = np.linspace(0, np.pi, rings+1)[1:-1]
    phi = np.arange(sides)*tau/sides
    grid = np.stack((np.repeat(np.cos(theta), sides), np.outer(np.sin(theta), np.cos(phi)).ravel(),
                     np.outer(np.sin(theta), np.sin(phi)).ravel()), 1)
    points = np.concatenate((grid, [(1, 0, 0), (-1, 0, 0)]))*np.asarray(radii, float)
    if turn is not None:
        points = points @ np.array(turn.to_3x3()).T
    faces: list[tuple[int, ...]] = []
    rows = rings-1
    for i in range(rows-1):
        for j in range(sides):
            a, b = i*sides+j, i*sides+(j+1) % sides
            faces.append((a, a+sides, b+sides, b))
    for j in range(sides):
        k = (j+1) % sides
        faces.append((rows*sides, j, k))
        faces.append((rows*sides+1, (rows-1)*sides+k, (rows-1)*sides+j))
    uv = np.stack((np.repeat(theta/np.pi, sides), np.tile(phi/tau, rows)), 1)
    return Shape(points+np.asarray(center, float), faces, np.concatenate((uv, [(0, .5), (1, .5)])))


def sheet(points: Array) -> Shape:
    """Mesh a (rows, columns, 3) grid."""
    rows, columns = points.shape[:2]
    faces: list[tuple[int, ...]] = []
    for i in range(rows-1):
        for j in range(columns-1):
            k = i*columns+j
            faces.append((k, k+1, k+columns+1, k+columns))
    u, v = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, columns), indexing="ij")
    return Shape(points.reshape(-1, 3), faces, np.stack((u.ravel(), v.ravel()), 1))


def vec(point: Point) -> Vector:
    return Vector((float(point[0]), float(point[1]), float(point[2])))


def shifted(point: Point) -> Matrix:
    return Matrix.Translation(vec(point)[:])


def thicken(made: bpy.types.Object, depth: float, rounds: int = 0) -> None:
    """Give a sheet thickness, and smooth its outline when rounds is above zero."""
    wall: Any = made.modifiers.new("Thickness", "SOLIDIFY")
    wall.thickness = depth
    if rounds:
        curve: Any = made.modifiers.new("Round", "SUBSURF")
        curve.levels = curve.render_levels = rounds
        curve.use_limit_surface = False


def link(made: bpy.types.Object, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(made)
    made.parent = parent
    return made


def store(data: Any, name: str, kind: str, domain: str, field_: str, values: Array) -> None:
    """Write one named attribute on a mesh or on hair curves."""
    made = data.attributes.get(name) or data.attributes.new(name, kind, domain)
    made.data.foreach_set(field_, values.astype(np.float32).ravel())


def empty(name: str, parent: bpy.types.Object | None = None, at: Point = (0, 0, 0)) -> bpy.types.Object:
    made = link(bpy.data.objects.new(name, None), parent)
    made.location = vec(at)
    return made


def build(name: str, shape: Shape, materials: Sequence[bpy.types.Material], *,
          parent: bpy.types.Object | None = None, tint: Array | None = None,
          rest: bool = True) -> bpy.types.Object:
    """Make a smooth mesh with UVs, an optional point colour and its rest position for textures."""
    data = bpy.data.meshes.new(name)
    data.from_pydata(shape.points.tolist(), [], shape.faces)
    for mat in materials:
        data.materials.append(mat)
    if shape.slots:
        data.polygons.foreach_set("material_index", shape.slots)
    data.polygons.foreach_set("use_smooth", [True]*len(data.polygons))
    corners = np.empty(len(data.loops), dtype=np.int32)
    data.loops.foreach_get("vertex_index", corners)
    starts = np.empty(len(data.polygons), dtype=np.int32)
    data.polygons.foreach_get("loop_start", starts)
    uv = shape.uv[corners].astype(np.float32)
    # A face across the seam continues past 1 instead of running backwards through the texture.
    face = np.repeat(np.arange(len(starts)), np.diff(np.append(starts, len(corners))))
    top = np.maximum.reduceat(uv[:, 1], starts)[face]
    uv[(top-uv[:, 1]) > .55, 1] += 1
    layer = data.uv_layers.new(name="UVMap")
    assert layer is not None
    layer.data.foreach_set("uv", uv.ravel())
    if rest:
        store(data, "rest", "FLOAT_VECTOR", "POINT", "vector", shape.points)
    if tint is not None:
        rgba = np.concatenate((tint.reshape(-1, tint.shape[-1])[:, :3], np.ones((len(shape.points), 1))), 1)
        store(data, "tint", "FLOAT_COLOR", "POINT", "color", rgba)
    data.validate()
    return link(bpy.data.objects.new(name, data), parent)


def reshape(obj: bpy.types.Object, points: Array) -> None:
    data = obj.data
    assert isinstance(data, bpy.types.Mesh)
    data.vertices.foreach_set("co", points.astype(np.float32).ravel())
    data.update()


def fuse(shapes: Sequence[Shape], voxel: float, soften: int = 6) -> Shape:
    """Union closed shapes into one skin and relax the creases where they meet."""
    source = join(shapes)
    data = bpy.data.meshes.new("Unfused anatomy")
    data.from_pydata(source.points.tolist(), [], source.faces)
    made = link(bpy.data.objects.new(data.name, data))
    union: Any = made.modifiers.new("Union", "REMESH")
    union.mode, union.voxel_size = "VOXEL", voxel
    relax: Any = made.modifiers.new("Relax", "SMOOTH")
    relax.factor, relax.iterations = .5, soften
    result: Any = made.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    points = np.empty(len(result.vertices)*3, dtype=np.float32)
    result.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3).astype(float)
    faces = [tuple(p.vertices) for p in result.polygons]
    bpy.data.objects.remove(made, do_unlink=True)
    bpy.data.meshes.remove(data)
    return Shape(points, faces, np.zeros((len(points), 2)))


@dataclass
class Bone:
    head: Point
    tail: Point
    radius: float


def bone_weights(points: Array, bones: Sequence[Bone], sharpness: float = 5.) -> Array:
    """Weight points by their distance to each bone, measured in bone radii."""
    weights = np.empty((len(points), len(bones)))
    for k, bone in enumerate(bones):
        a, b = np.asarray(bone.head, float), np.asarray(bone.tail, float)
        along = b-a
        t = np.clip((points-a) @ along/max(float(along @ along), 1e-12), 0, 1)
        distance = np.linalg.norm(points-a-t[:, None]*along, axis=1)
        weights[:, k] = 1/(.35+distance/bone.radius)**sharpness
    weights[weights < weights.max(axis=1, keepdims=True)*.02] = 0
    return weights/weights.sum(axis=1, keepdims=True)


def carry(rest_a: Point, rest_b: Point, a: Point, b: Point, hint: Matrix | None = None) -> Matrix:
    """Move a rest segment onto a posed one, starting from the parent's turn to limit twist."""
    turn = hint.to_3x3() if hint is not None else Matrix.Identity(3)
    start, end = vec(rest_a), vec(rest_b)
    swing = (turn @ (end-start)).rotation_difference(vec(b)-vec(a)).to_matrix()
    return shifted(a) @ (swing @ turn).to_4x4() @ shifted(-start)


def reach(root: Point, goal: Point, upper: float, lower: float, pole: Point) -> tuple[Vector, Vector]:
    """Place a middle joint between root and goal, bending toward the pole direction."""
    start = vec(root)
    line = vec(goal)-start
    span = min(max(line.length, abs(upper-lower)*1.02+1e-6), (upper+lower)*.998)
    ahead = line.normalized()
    side = vec(pole)-ahead*vec(pole).dot(ahead)
    side.normalize()
    along = (upper*upper-lower*lower+span*span)/(2*span)
    out = max(0., upper*upper-along*along)**.5
    return start+ahead*along+side*out, start+ahead*span


def pivot(at: Point, *, yaw: float = 0., pitch: float = 0., roll: float = 0., shift: Point = (0, 0, 0)) -> Matrix:
    """Turn about a rest point. Positive pitch lowers the nose, yaw turns left, roll dips the right side."""
    turn = Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "Y") @ Matrix.Rotation(roll, 4, "X")
    return shifted(vec(at)+vec(shift)) @ turn @ shifted(-vec(at))


class Skin:
    """A skinned mesh and every coat rooted on it."""

    def __init__(self, name: str, shape: Shape, bones: dict[str, Bone], materials: Sequence[bpy.types.Material], *,
                 parent: bpy.types.Object | None = None, sharpness: float = 5., tint: Array | None = None):
        self.names = list(bones)
        self.shape = shape
        self.rest = shape.points
        self.weights = bone_weights(shape.points, list(bones.values()), sharpness)
        self.object = build(name, shape, materials, parent=parent, tint=tint)
        self.coats: list[Strands] = []

    def pose(self, matrices: dict[str, Matrix]) -> Array:
        stack = np.array([np.array(matrices[name])[:3] for name in self.names]).reshape(len(self.names), 12)
        blend = (self.weights @ stack).reshape(-1, 3, 4)
        moved = np.einsum("nij,nj->ni", blend[:, :, :3], self.rest)+blend[:, :, 3]
        reshape(self.object, moved)
        for coat in self.coats:
            coat.follow(stack)
        return moved


@dataclass
class Roots:
    """Points scattered over a skin with their normals, bone weights and random numbers."""
    points: Array
    normals: Array
    weights: Array
    chance: Array


def scatter(skin: Skin, count: int, seed: int, density: Callable[[Array], Array] | None = None) -> Roots:
    rng = np.random.default_rng(seed)
    corners = []
    for face in skin.shape.faces:
        corners.append(face[:3])
        if len(face) == 4:
            corners.append((face[0], face[2], face[3]))
    triangle = np.array(corners)
    a, b, c = (skin.rest[triangle[:, k]] for k in range(3))
    cross = np.cross(b-a, c-a)
    area = np.linalg.norm(cross, axis=1)
    if density is not None:
        area = area*np.clip(density((a+b+c)/3), 0, None)
    total = np.cumsum(area)
    pick = np.minimum(np.searchsorted(total, rng.random(count)*total[-1]), len(total)-1)
    r, s = np.sqrt(rng.random(count)), rng.random(count)
    mix = np.stack((1-r, r*(1-s), r*s), 1)
    chosen = triangle[pick]
    normals = vertex_normals(skin.shape)
    return Roots(np.einsum("nk,nkj->nj", mix, skin.rest[chosen]),
                 unit(np.einsum("nk,nkj->nj", mix, normals[chosen])),
                 np.einsum("nk,nkj->nj", mix, skin.weights[chosen]), rng.random((count, 6)))


def vertex_normals(shape: Shape) -> Array:
    normals = np.zeros_like(shape.points)
    for size in (3, 4):
        faces = np.array([f for f in shape.faces if len(f) == size])
        if len(faces):
            p = shape.points[faces]
            cross = np.cross(p[:, 2]-p[:, 0], p[:, -1]-p[:, 1] if size == 4 else p[:, 1]-p[:, 0])
            cross = cross if size == 4 else -cross
            for k in range(size):
                np.add.at(normals, faces[:, k], cross)
    return unit(normals)


def comb(roots: Roots, flow: Array, length: Array, *, lift: float = .3, stray: float = .15, curl: float = .5,
         clump: float = .3, clumps: int = 0, points: int = 5) -> Array:
    """Grow strands along flow. Lift raises the base, curl lays the tip down, clump gathers neighbours."""
    normal = roots.normals
    along = unit(flow-normal*np.sum(flow*normal, axis=1, keepdims=True))
    side = np.cross(normal, along)
    noise = roots.chance[:, :3]*2-1
    along = unit(along+side*(noise[:, :1]*stray*2))
    rise = np.clip(lift*(1+noise[:, 1:2]*stray*3), .02, 2.)
    t = np.linspace(0, 1, points)[None, :, None]
    direction = unit(along+normal*rise)[:, None]
    drop = normal[:, None]*(rise[:, None]*curl)
    strands = roots.points[:, None]+length[:, None, None]*(direction*t-drop*t*t*.6)
    if clumps and clump:
        tree = KDTree(clumps)
        step = max(1, len(length)//clumps)
        leaders = np.arange(clumps)*step % len(length)
        for i, leader in enumerate(leaders):
            tree.insert(roots.points[leader], i)
        tree.balance()
        nearest = leaders[np.array([tree.find(p)[1] for p in roots.points], dtype=int)]
        offset = strands[nearest]-roots.points[nearest][:, None]
        gathered = roots.points[nearest][:, None]+offset
        strands = strands+(gathered-strands)*(clump*roots.chance[:, 3:4, None]*t*t)
    return strands


class Strands:
    """Hair curves. Fur follows a skin when given the root weights."""

    def __init__(self, name: str, points: Array, radius: Array | float, material: bpy.types.Material, *,
                 weights: Array | None = None, tint: Array | None = None, taper: float = .15,
                 parent: bpy.types.Object | None = None):
        self.points, self.weights = points, weights
        count, steps = points.shape[:2]
        data = bpy.data.hair_curves.new(name)
        data.add_curves([steps]*count)
        data.materials.append(material)
        width = np.broadcast_to(np.asarray(radius, float).reshape(-1, 1), (count, 1))
        fall = 1-(1-taper)*np.linspace(0, 1, steps)**1.5
        store(data, "radius", "FLOAT", "POINT", "value", width*fall)
        if tint is not None:
            rgba = np.concatenate((tint[:, :3], np.ones((count, 1))), 1)
            store(data, "tint", "FLOAT_COLOR", "CURVE", "color", rgba)
        self.object = link(bpy.data.objects.new(name, data), parent)
        self.move(points)

    def move(self, points: Array) -> None:
        data = self.object.data
        assert isinstance(data, bpy.types.Curves)
        data.position_data.foreach_set("vector", points.astype(np.float32).ravel())
        data.update_tag()

    def follow(self, stack: Array) -> None:
        assert self.weights is not None
        blend = (self.weights @ stack).reshape(-1, 3, 4)
        self.move(np.einsum("nij,nkj->nki", blend[:, :, :3], self.points)+blend[:, None, :, 3])


class Vanes:
    """Many feathers in one mesh, each placed by a root, a direction and the way its face looks."""

    ROWS, COLUMNS = 11, 7

    def __init__(self, name: str, length: Array, width: Array, material: bpy.types.Material, *,
                 tint: Callable[[Array, Array], Array], tip: Array | float = .7, lead: Array | float = .5,
                 hand: int = 1, parent: bpy.types.Object | None = None, seed: int = 1):
        """Tip is where the vane starts to round off, lead the share of the width in the leading vane.

        Hand is 1 for a left wing and -1 for a right wing, so the upper side always faces outward.

        Tint maps (feathers, rows, columns) distances along and across to linear RGB.
        """
        count = len(length)
        self.hand = hand
        rng = np.random.default_rng(seed)
        self.length, self.width = np.asarray(length, float), np.asarray(width, float)
        u = np.linspace(0, 1, self.ROWS)**.85
        v = np.linspace(-1, 1, self.COLUMNS)
        self.u = np.broadcast_to(u[None, :, None], (count, self.ROWS, self.COLUMNS))
        tip = np.broadcast_to(np.asarray(tip, float), (count,))[:, None]
        lead = np.broadcast_to(np.asarray(lead, float), (count,))[:, None, None]
        rounding = np.sqrt(np.clip(1-(np.clip((u[None]-tip)/(1-tip), 0, 1))**2.2, 0, 1))
        profile = (1-np.exp(-(u[None]+.012)*16))*rounding+.02
        v3 = np.broadcast_to(v[None, None], self.u.shape)
        ragged = 1+rng.normal(0, .035, self.u.shape)*(np.abs(v3) > .9)
        share = np.where(v3 > 0, lead, 1-lead)
        self.across = v3*profile[:, :, None]*share*self.width[:, None, None]*ragged
        self.v = v3
        rows, columns = self.ROWS, self.COLUMNS
        cells = np.array([(i*columns+j, i*columns+j+1, (i+1)*columns+j+1, (i+1)*columns+j)
                          for i in range(rows-1) for j in range(columns-1)])[:, ::hand]
        faces = (cells[None]+(np.arange(count)*rows*columns)[:, None, None]).reshape(-1, 4)
        uv = np.stack((self.u*self.length[:, None, None], self.across), -1).reshape(-1, 2)
        shape = Shape(np.zeros((count*rows*columns, 3)), [tuple(f) for f in faces.tolist()], uv)
        shape.points[:, 0], shape.points[:, 1] = uv[:, 0], uv[:, 1]
        tone = 1+rng.normal(0, .03, (count, 1, 1, 1))
        self.object = build(name, shape, [material], parent=parent, tint=tint(self.u, v3)*tone, rest=False)

    def place(self, root: Array, along: Array, face: Array, *, bend: Array | float = 0., camber: float = .16,
              roll: Array | float = 0.) -> None:
        """Bend lifts the tip toward the face by a share of the length. Roll raises the leading vane."""
        along = unit(along)
        lead = unit(np.cross(along, face))*self.hand
        face = np.cross(lead, along)*self.hand
        turn = np.broadcast_to(np.asarray(roll, float), (len(root),))[:, None]
        lead, face = lead*np.cos(turn)+face*np.sin(turn), face*np.cos(turn)-lead*np.sin(turn)
        lift = np.broadcast_to(np.asarray(bend, float), (len(root),))[:, None, None]
        u = self.u*self.length[:, None, None]
        normal = lift*self.u**2*self.length[:, None, None]-camber*self.v**2*np.abs(self.across)
        points = (root[:, None, None]+along[:, None, None]*u[..., None]
                  + lead[:, None, None]*self.across[..., None]+face[:, None, None]*normal[..., None])
        reshape(self.object, points.reshape(-1, 3))


# Shaders


def node(tree: bpy.types.NodeTree, kind: str, inputs: dict[Any, Any] | None = None, **settings: Any) -> Any:
    """Add a shader node. Input values may be constants, sockets or nodes."""
    made: Any = tree.nodes.new(f"ShaderNode{kind}")
    for key, value in settings.items():
        setattr(made, key, value)
    for slot, value in (inputs or {}).items():
        socket = made.inputs[slot]
        if isinstance(value, bpy.types.Node):
            value = value.outputs[0]
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, socket)
        elif socket.type == "RGBA" and len(value) == 3:
            socket.default_value = (*value, 1)
        else:
            socket.default_value = value
    return made


def calc(tree: bpy.types.NodeTree, operation: str, *values: Any) -> Any:
    return node(tree, "Math", dict(enumerate(values)), operation=operation).outputs[0]


def ramp(tree: bpy.types.NodeTree, source: Any, stops: Sequence[tuple[float, Point]], mode: str = "EASE") -> Any:
    made = node(tree, "ValToRGB", {0: source})
    made.color_ramp.interpolation = mode
    points = made.color_ramp.elements
    points[0].position, points[1].position = stops[0][0], stops[-1][0]
    points[0].color, points[1].color = (*stops[0][1], 1), (*stops[-1][1], 1)
    for position, color in stops[1:-1]:
        points.new(position).color = (*color, 1)
    return made.outputs[0]


def blend(tree: bpy.types.NodeTree, amount: Any, first: Any, second: Any, mode: str = "MIX") -> Any:
    return node(tree, "MixRGB", {0: amount, 1: first, 2: second}, blend_type=mode).outputs[0]


def attribute(tree: bpy.types.NodeTree, name: str, output: str = "Color") -> Any:
    return node(tree, "Attribute", attribute_name=name).outputs[output]


def grain(tree: bpy.types.NodeTree, position: Any, scale: float, detail: float = 4., rough: float = .55) -> Any:
    return node(tree, "TexNoise", {"Vector": position, "Scale": scale, "Detail": detail, "Roughness": rough}).outputs[0]


def stretch(tree: bpy.types.NodeTree, position: Any, scale: Point) -> Any:
    return node(tree, "VectorMath", {0: position, 1: vec(scale)[:]}, operation="MULTIPLY").outputs[0]


def surface(name: str, **inputs: Any) -> tuple[bpy.types.Material, bpy.types.NodeTree, Any]:
    """Return a material, its tree and its principled shader. Underscores in names stand for spaces."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    assert tree is not None
    shader: Any = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, value in inputs.items():
        socket = shader.inputs[key.replace("_", " ")]
        if isinstance(value, tuple) and socket.type == "RGBA":
            value = (*value, 1)
        socket.default_value = value
    return mat, tree, shader


def bump(tree: bpy.types.NodeTree, shader: Any, height: Any, distance: float, strength: float = 1.) -> None:
    made = node(tree, "Bump", {"Height": height, "Distance": distance, "Strength": strength})
    tree.links.new(made.outputs[0], shader.inputs["Normal"])


def wire(tree: bpy.types.NodeTree, source: Any, shader: Any, slot: str) -> None:
    tree.links.new(source, shader.inputs[slot])


def fur_shader(name: str, *, base: float = .45, tip: float = 1.25, rough: float = .38, sheen: float = .3,
               ior: float = 1.55) -> bpy.types.Material:
    """Shade strands by their tint attribute, darker at the root and paler toward the tip. A low ior keeps black hair black in the sun."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    assert tree is not None
    tree.nodes.clear()
    along = node(tree, "HairInfo").outputs["Intercept"]
    tone = calc(tree, "ADD", base, calc(tree, "MULTIPLY", along, tip-base))
    color = node(tree, "VectorMath", {0: attribute(tree, "tint"), "Scale": tone}, operation="SCALE").outputs[0]
    hair = node(tree, "BsdfHairPrincipled", {"Color": color, "Roughness": rough, "Radial Roughness": rough+.2,
                                             "Random Roughness": sheen, "IOR": ior},
                parametrization="COLOR")
    node(tree, "OutputMaterial", {"Surface": hair.outputs[0]})
    return mat


# Middle and radius of the cornea in shares of the eyeball's radius. It stands .16 proud, and because it is steeper than
# the ball, sun and sky mirror in it well inside the lids.
CORNEA = .48, .68


def globe(cosine: Array) -> Array:
    """Radius of an eyeball with a cornea, in shares of the ball's, by the cosine of the angle to the line of sight."""
    middle, small = CORNEA
    cap = middle*cosine+np.sqrt(small**2-middle**2*(1-cosine**2))
    return (1+cap**40)**(1/40)


def eye(name: str, center: Point, radius: float, side: int, *, iris: Point, pupil: float = .45, slit: float = 1.,
        tilt: Point = (0., 0.), parent: bpy.types.Object | None = None, domed: bool = False,
        gleam: tuple[float, float] = (.015, 1.38)) -> bpy.types.Object:
    """Make a wet eyeball looking sideways. Pupil is its share of the iris; tilt turns it ahead and up; domed adds a cornea.

    Gleam is the roughness and refraction of the wet film. Where the eye is under ten pixels wide the sun mirrored in a
    smooth film is far smaller than a pixel and the samples miss it; a roughness of .2 spreads the same light over a tenth of one.
    """
    mat, tree, shader = surface(f"{name} surface", Roughness=.09, Coat_Weight=1., Coat_Roughness=gleam[0], Coat_IOR=gleam[1],
                                Subsurface_Weight=.08)
    shader.inputs["Subsurface Radius"].default_value = (radius*.3, radius*.2, radius*.1)
    position = node(tree, "TexCoord").outputs["Object"]
    parts = node(tree, "SeparateXYZ", {0: stretch(tree, position, (1/radius,)*3)})
    off = calc(tree, "SQRT", calc(tree, "ADD", calc(tree, "POWER", calc(tree, "DIVIDE", parts.outputs[0], slit), 2.),
                                  calc(tree, "POWER", parts.outputs[2], 2.)))
    fibre = grain(tree, stretch(tree, position, (9/radius, 2/radius, 9/radius)), 1.)
    dark = tuple(c*.35 for c in iris)
    color = ramp(tree, off, ((pupil*.72, (.004, .004, .005)), (pupil*.78, dark), (pupil*.98, iris), (.80, iris), (.86, dark)))
    wire(tree, blend(tree, .5, color, fibre, "OVERLAY"), shader, "Base Color")
    fine = 2 if domed else 1
    shape = ball((0, 0, 0), (radius, radius, radius), sides=32*fine, rings=20*fine)
    if domed:
        shape = Shape(shape.points*globe(shape.points[:, 1:2]/radius), shape.faces, shape.uv)
    made = build(name, shape, [mat], parent=parent, rest=False)
    made.location = vec(center)
    made.rotation_euler = (tilt[1], 0, -side*tilt[0]+(0 if side > 0 else np.pi))
    return made


def show(root: bpy.types.Object, visible: bool) -> None:
    root.hide_render = not visible
    for child in root.children_recursive:
        child.hide_render = not visible
