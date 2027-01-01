"""Mesh builder and textured surfaces shared by the resort buildings and gear.

Units are metres and Z is up. A `Shape` collects primitives with explicit vertex normals, metre-scaled
UVs and one random `tone` per part, then `build` writes a single mesh. Surfaces read those UVs, so a
texture keeps its real size on any part. Builders return collections that stay out of the scene;
`place` adds an instance of one.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from itertools import pairwise, product
from math import cos, pi, radians, sin, tau
from pathlib import Path
from random import Random
from typing import Any

import bpy as _bpy
import mathutils
import numpy as np

# The stubs reject vectors and sockets that Blender accepts, so its objects are untyped here.
bpy: Any = _bpy
Matrix: Any = mathutils.Matrix
Quaternion: Any = mathutils.Quaternion
Vector: Any = mathutils.Vector
ASSETS = Path(__file__).resolve().parents[1] / "art/film-assets/resort"
Color = tuple[float, float, float]
Point = Any  # three numbers or a Vector

# Texture stem: metres covered by one repeat, mean linear colour, mean roughness (None without a map).
MAPS: dict[str, tuple[float, Color, float | None]] = {
    "baseball_playground": (2.2, (.255, .178, .114), .793),
    "brown_leather": (.55, (.080, .0224, .0022), .662),
    "clay_roof_tiles_02": (3., (.290, .0774, .0199), None),
    "clean_asphalt": (2.2, (.056, .058, .0586), .66),
    "concrete_floor_worn_001": (2.6, (.091, .093, .087), .541),
    "rectangular_paving": (2.4, (.217, .1515, .0909), None),
    "rough_linen": (.34, (.290, .416, .6215), .718),
    "terracotta_floor_tiles": (1.6, (.0711, .0158, .0065), .751),
    "terry_cloth": (.30, (.004, .0628, .3118), .687),
    "thatch_roof_angled": (2.4, (.0876, .0776, .0639), .892),
    "white_stucco": (2., (.688, .659, .6365), None),
    "wood_table_worn": (1.6, (.0847, .0244, .0041), .724),
}


def shade(color: Color, gain: float) -> Color:
    r, g, b = (min(.8, c*gain) for c in color)
    return r, g, b


def blend(a: Color, b: Color, t: float) -> Color:
    x, y, z = (u+(v-u)*t for u, v in zip(a, b, strict=True))
    return x, y, z


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q-a)/(b-a)))
    return t*t*(3-2*t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q)*(1-ease(c, d, q))


def frame(at: Point = (0, 0, 0), turn: float = 0., tilt: float = 0., roll: float = 0., scale: float = 1.) -> Any:
    """Position, then heading about Z, pitch about X and roll about Y, in radians."""
    return (Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
            @ Matrix.Rotation(roll, 4, "Y") @ Matrix.Scale(scale, 4))


def along(start: Point, end: Point, up: Point = (0, 0, 1)) -> tuple[Any, float]:
    """Frame at `start` whose X axis runs to `end`, and the distance."""
    a, b = Vector(start), Vector(end)
    x = (b-a).normalized()
    hint = Vector(up)
    if abs(x.dot(hint.normalized())) > .995:
        hint = Vector((0, 1, 0))
    y = hint.cross(x).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    m.translation = a
    return m, (b-a).length


def _box_template() -> tuple[np.ndarray, np.ndarray, list[np.ndarray]]:
    corners = list(product((-1, 1), repeat=3))
    signs = np.array([c for c in corners for _ in range(3)], float)
    axes = np.array([a for _ in corners for a in range(3)])
    normal = np.zeros((24, 3))
    normal[np.arange(24), axes] = signs[np.arange(24), axes]
    # Slightly inset copies orient each face; only their winding is kept.
    place = signs*.9
    place[np.arange(24), axes] = signs[np.arange(24), axes]
    index = {(c, a): i*3+a for i, c in enumerate(corners) for a in range(3)}
    faces = []
    for a in range(3):
        b, c = (a+1) % 3, (a+2) % 3
        for s in (-1, 1):
            ring = []
            for sb, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                corner = [0, 0, 0]
                corner[a], corner[b], corner[c] = s, sb, sc
                ring.append(index[tuple(corner), a])
            faces.append(ring)
        for sa, sb in product((-1, 1), repeat=2):
            ring = []
            for axis, sc in ((a, -1), (a, 1), (b, 1), (b, -1)):
                corner = [0, 0, 0]
                corner[a], corner[b], corner[c] = sa, sb, sc
                ring.append(index[tuple(corner), axis])
            faces.append(ring)
    faces.extend([index[c, 0], index[c, 1], index[c, 2]] for c in corners)
    for ring in faces:
        p = place[ring]
        if np.dot(np.cross(p[1]-p[0], p[2]-p[1]), p.mean(0)) < 0:
            ring.reverse()
    return signs, axes, [np.array([f for f in faces if len(f) == 4]), np.array([f for f in faces if len(f) == 3])]


_SIGNS, _AXES, _BOX = _box_template()
_BOX_NORMAL = np.zeros((24, 3))
_BOX_NORMAL[np.arange(24), _AXES] = _SIGNS[np.arange(24), _AXES]


def _grid_faces(rows: int, columns: int, *, wrap: bool = False) -> np.ndarray:
    i, j = np.meshgrid(np.arange(rows-1), np.arange(columns if wrap else columns-1), indexing="ij")
    k = (j+1) % columns
    return np.stack((i*columns+j, i*columns+k, (i+1)*columns+k, (i+1)*columns+j), -1).reshape(-1, 4)


class Shape:
    """Primitives for one mesh. `rng` drives UV offsets and tones, so a seed fixes the result."""

    def __init__(self, seed: int = 0) -> None:
        self.rng = Random(seed)
        self.base = Matrix.Identity(4)
        self.materials: list[Any] = []
        self._parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, list[np.ndarray], int, np.ndarray]] = []

    @contextmanager
    def at(self, matrix: Any) -> Generator[None]:
        """Draw in a child frame of the current one."""
        previous = self.base
        self.base = previous @ matrix
        try:
            yield
        finally:
            self.base = previous

    def add(self, mat: Any, points: Any, normals: Any, faces: Sequence[Any], uv: Any, tone: Any = None) -> None:
        """Add faces as arrays of equal-sided rings. `tone` is one value or one per face."""
        points, normals, uv = np.asarray(points, float), np.asarray(normals, float), np.asarray(uv, float)
        rings = [np.asarray(f, int) for f in faces if len(f)]
        total = sum(len(r) for r in rings)
        if tone is None:
            tone = self.rng.random()
        tones = np.broadcast_to(np.asarray(tone, float), (total,))
        m = np.array(self.base)
        turn = np.array(self.base.to_3x3().inverted_safe().transposed())
        points = points @ m[:3, :3].T+m[:3, 3]
        normals = normals @ turn.T
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
        if self.base.determinant() < 0:
            rings = [r[:, ::-1] for r in rings]
        if mat not in self.materials:
            self.materials.append(mat)
        self._parts.append((points, normals, uv, rings, self.materials.index(mat), tones))

    def box(self, mat: Any, lo: Point, hi: Point, *, bevel: float = .004, grain: int | None = None,
            tone: float | None = None) -> None:
        """Box between two corners with rounded-looking edges. U follows `grain`, or the longest side."""
        a, b = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float)
        size = b-a
        bevel = min(bevel, float(size.min())*.45)
        half = np.broadcast_to(size/2, (24, 3)).copy()
        inset = np.full((24, 3), bevel)
        inset[np.arange(24), _AXES] = 0.
        points = (a+b)/2+_SIGNS*(half-inset)
        axis = int(np.argmax(size)) if grain is None else grain
        uv = np.empty((24, 2))
        for face in range(3):
            pick = face == _AXES
            u, v = (axis, 3-axis-face) if face != axis else ((axis+1) % 3, (axis+2) % 3)
            uv[pick] = points[pick][:, (u, v)]
        uv += (self.rng.uniform(0, 9), self.rng.uniform(0, 9))
        self.add(mat, points, _BOX_NORMAL, _BOX, uv, tone)

    def beam(self, mat: Any, start: Point, end: Point, width: float, height: float | None = None, *,
             bevel: float = .004, up: Point = (0, 0, 1), tone: float | None = None) -> None:
        """Rectangular bar centred on the line between two points."""
        turn, length = along(start, end, up)
        height = width if height is None else height
        with self.at(turn):
            self.box(mat, (0, -width/2, -height/2), (length, width/2, height/2), bevel=bevel, grain=0, tone=tone)

    def quad(self, mat: Any, corners: Sequence[Point], *, uv: Any = None, tone: float | None = None) -> None:
        """Flat polygon, counter-clockwise from its front."""
        p = np.asarray(corners, float)
        normal = np.cross(p[1]-p[0], p[2]-p[1])
        normal /= np.linalg.norm(normal)
        if uv is None:
            u = (p[1]-p[0])/np.linalg.norm(p[1]-p[0])
            uv = np.stack(((p-p[0]) @ u, (p-p[0]) @ np.cross(normal, u)), -1)
        self.add(mat, p, np.broadcast_to(normal, p.shape), [np.arange(len(p))[None]], uv, tone)

    def wall(self, mat: Any, width: float, height: float, thick: float,
             openings: Sequence[tuple[float, float, float, float]] = (), *, inner: Any = None) -> None:
        """Wall in the XZ plane with its face at y = 0 and rectangular openings (x0, x1, z0, z1)."""
        xs = sorted({0., width, *(v for o in openings for v in o[:2])})
        zs = sorted({0., height, *(v for o in openings for v in o[2:])})
        for x0, x1 in pairwise(xs):
            for z0, z1 in pairwise(zs):
                x, z = (x0+x1)/2, (z0+z1)/2
                if any(o[0] < x < o[1] and o[2] < z < o[3] for o in openings):
                    continue
                self.quad(mat, ((x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)),
                          uv=((x0, z0), (x1, z0), (x1, z1), (x0, z1)), tone=.5)
                self.quad(inner or mat, ((x1, thick, z0), (x0, thick, z0), (x0, thick, z1), (x1, thick, z1)),
                          uv=((x1, z0), (x0, z0), (x0, z1), (x1, z1)), tone=.5)
        for x0, x1, z0, z1 in (*openings, (width, 0., height, 0.)):
            self.quad(mat, ((x0, 0, z0), (x0, thick, z0), (x0, thick, z1), (x0, 0, z1)), tone=.5)
            self.quad(mat, ((x1, 0, z1), (x1, thick, z1), (x1, thick, z0), (x1, 0, z0)), tone=.5)
            self.quad(mat, ((x0, 0, z1), (x0, thick, z1), (x1, thick, z1), (x1, 0, z1)), tone=.5)
            self.quad(mat, ((x1, 0, z0), (x1, thick, z0), (x0, thick, z0), (x0, 0, z0)), tone=.5)

    def tube(self, mat: Any, points: Any, radius: float | Sequence[float], sides: int = 12, *,
             caps: bool = True, tone: float | None = None) -> None:
        p = np.asarray(points, float)
        fresh = np.concatenate(([True], np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-6))
        radii = np.broadcast_to(np.asarray(radius, float), (len(p),))[fresh]
        p = p[fresh]
        step = np.gradient(p, axis=0)
        step /= np.maximum(np.linalg.norm(step, axis=1, keepdims=True), 1e-9)
        side = np.cross(step[0], (0, 0, 1) if abs(step[0][2]) < .9 else (1, 0, 0))
        side /= np.linalg.norm(side)
        rings, normals = [], []
        angle = np.arange(sides+1)*tau/sides
        for centre, axis, r in zip(p, step, radii, strict=True):
            side = side-axis*np.dot(side, axis)
            side /= np.linalg.norm(side)
            out = np.cos(angle)[:, None]*side+np.sin(angle)[:, None]*np.cross(axis, side)
            rings.append(centre+r*out)
            normals.append(out)
        length = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))))
        around = angle*float(radii.max())
        uv = np.stack(np.broadcast_arrays(length[:, None], around[None]), -1).reshape(-1, 2)+self.rng.uniform(0, 9)
        # Winding follows the frame: side, axis x side, axis is right-handed.
        self.add(mat, np.concatenate(rings), np.concatenate(normals), [_grid_faces(len(p), sides+1)], uv, tone)
        if caps:
            for index, sign in ((0, -1), (-1, 1)):
                ring = rings[index][:-1]
                order = np.arange(sides) if sign > 0 else np.arange(sides)[::-1]
                flat = np.stack((np.cos(angle[:-1]), np.sin(angle[:-1])), -1)*radii[index]
                self.add(mat, ring, np.broadcast_to(step[index]*sign, ring.shape), [order[None]], flat, tone)

    def lathe(self, mat: Any, profile: Sequence[tuple[float, float]], sides: int = 32, *, sharp: float = 38.,
              tone: float | None = None) -> None:
        """Turn (radius, z) points about Z. Listed upwards, the outside faces away from the axis."""
        p = np.asarray(profile, float)
        seg = np.diff(p, axis=0)
        length = np.linalg.norm(seg, axis=1)
        flat = np.stack((seg[:, 1], -seg[:, 0]), -1)/np.maximum(length[:, None], 1e-9)
        angle = np.arange(sides+1)*tau/sides
        ring = np.stack((np.cos(angle), np.sin(angle)), -1)
        run = np.concatenate(([0.], np.cumsum(length)))
        limit = cos(radians(sharp))
        for i in range(len(seg)):
            if length[i] < 1e-9:
                continue
            ends = []
            for j, near in ((i, i-1), (i+1, i+1)):
                n = flat[i]
                if 0 <= near < len(seg) and length[near] > 1e-9 and np.dot(flat[near], n) > limit:
                    n = n+flat[near]
                ends.append((p[j], n/np.linalg.norm(n), run[j]))
            points = np.concatenate([np.column_stack((ring*e[0][0], np.full(sides+1, e[0][1]))) for e in ends])
            normals = np.concatenate([np.column_stack((ring*e[1][0], np.full(sides+1, e[1][1]))) for e in ends])
            uv = np.concatenate([np.column_stack((angle*p[:, 0].max(), np.full(sides+1, e[2]))) for e in ends])
            self.add(mat, points, normals, [_grid_faces(2, sides+1)], uv, .5 if tone is None else tone)

    def sheet(self, mat: Any, grid: Any, *, uv: Any = None, thick: float = 0., back: Any = None,
              tone: float | None = None) -> None:
        """Smooth surface through a (rows, columns, 3) grid. `thick` adds an under layer and closed edges."""
        g = np.asarray(grid, float)
        rows, columns = g.shape[:2]
        normal = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0))
        normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-9)
        if uv is None:
            u = np.concatenate((np.zeros((rows, 1)), np.cumsum(np.linalg.norm(np.diff(g, axis=1), axis=2), axis=1)), 1)
            v = np.concatenate((np.zeros((1, columns)), np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2), axis=0)))
            uv = np.stack((u, v), -1)+self.rng.uniform(0, 9)
        uv = np.asarray(uv, float).reshape(-1, 2)
        tone = self.rng.random() if tone is None else tone
        faces = _grid_faces(rows, columns)
        self.add(mat, g.reshape(-1, 3), normal.reshape(-1, 3), [faces], uv, tone)
        if not thick:
            return
        low = g-normal*thick
        self.add(back or mat, low.reshape(-1, 3), -normal.reshape(-1, 3), [faces[:, ::-1]], uv, tone)
        index = np.arange(rows*columns).reshape(rows, columns)
        for edge, out in ((index[0], g[0]-g[1]), (index[:, -1], g[:, -1]-g[:, -2]),
                          (index[-1][::-1], (g[-1]-g[-2])[::-1]), (index[:, 0][::-1], (g[:, 0]-g[:, 1])[::-1])):
            n = len(edge)
            points = np.concatenate((g.reshape(-1, 3)[edge], low.reshape(-1, 3)[edge]))
            faces = np.array([(n+i, n+i+1, i+1, i) for i in range(n-1)])
            self.add(mat, points, np.concatenate((out, out)), [faces], np.concatenate((uv[edge], uv[edge])), tone)

    def scatter(self, mat: Any, points: Any, normals: Any, faces: Any, uv: Any, matrices: np.ndarray,
                tones: np.ndarray | None = None) -> None:
        """Copy one small part with many (n, 4, 4) matrices into this mesh."""
        points, normals, faces, uv = (np.asarray(v) for v in (points, normals, faces, uv))
        n, size = len(matrices), len(points)
        moved = np.einsum("nij,pj->npi", matrices[:, :3, :3], points)+matrices[:, None, :3, 3]
        turned = np.einsum("nij,pj->npi", matrices[:, :3, :3], normals)
        rng = np.random.default_rng(self.rng.randrange(1 << 30))
        shift = rng.uniform(0, 9, (n, 1, 2))
        tones = rng.random(n) if tones is None else tones
        self.add(mat, moved.reshape(-1, 3), turned.reshape(-1, 3),
                 [(faces[None]+np.arange(n)[:, None, None]*size).reshape(-1, faces.shape[1])],
                 (uv[None]+shift).reshape(-1, 2), np.repeat(tones, len(faces)))

    def build(self, name: str, collection: Any = None) -> Any:
        """Write the mesh and link its object to a collection, or to the scene."""
        counts = [len(part[0]) for part in self._parts]
        first = np.concatenate(([0], np.cumsum(counts)))[:-1]
        points = np.concatenate([p[0] for p in self._parts])
        normals = np.concatenate([p[1] for p in self._parts])
        uv = np.concatenate([p[2] for p in self._parts])
        corners, sizes, slots, tones = [], [], [], []
        for start, (_, _, _, rings, slot, tone) in zip(first, self._parts, strict=True):
            for ring in rings:
                corners.append((ring+start).ravel())
                sizes.append(np.full(len(ring), ring.shape[1]))
                slots.append(np.full(len(ring), slot))
            tones.append(tone)
        corner, size = np.concatenate(corners), np.concatenate(sizes)
        mesh = bpy.data.meshes.new(name)
        mesh.vertices.add(len(points))
        mesh.vertices.foreach_set("co", points.ravel())
        mesh.loops.add(len(corner))
        mesh.loops.foreach_set("vertex_index", corner)
        mesh.polygons.add(len(size))
        mesh.polygons.foreach_set("loop_start", np.concatenate(([0], np.cumsum(size)))[:-1])
        mesh.polygons.foreach_set("material_index", np.concatenate(slots))
        for mat in self.materials:
            mesh.materials.append(mat)
        layer = mesh.uv_layers.new(name="metres")
        layer.data.foreach_set("uv", uv[corner].ravel())
        shade = mesh.attributes.new("tone", "FLOAT", "FACE")
        shade.data.foreach_set("value", np.concatenate(tones))
        mesh.update(calc_edges=True)
        mesh.normals_split_custom_set_from_vertices(normals.tolist())
        obj = bpy.data.objects.new(name, mesh)
        (collection or bpy.context.scene.collection).objects.link(obj)
        return obj


# Collections


def asset(name: str) -> Any:
    """An empty collection that is not in the scene."""
    return bpy.data.collections.new(name)


def place(collection: Any, at: Point = (0, 0, 0), turn: float = 0., *, scale: float | Point = 1., tilt: float = 0.,
          roll: float = 0., parent: Any = None, into: Any = None) -> Any:
    """Add an instance of a collection to the scene, or to another collection with `into`."""
    obj = bpy.data.objects.new(collection.name, None)
    obj.instance_type = "COLLECTION"
    obj.instance_collection = collection
    obj.empty_display_size = .1
    obj.location = at
    obj.rotation_euler = (tilt, roll, turn)
    obj.scale = (scale,)*3 if isinstance(scale, int | float) else scale
    obj.parent = parent
    (into or bpy.context.scene.collection).objects.link(obj)
    return obj


def prop(name: str) -> Any:
    """Load one scanned or modelled prop from the CC0 library as a collection."""
    found = bpy.data.collections.get(name)
    if found:
        return found
    with bpy.data.libraries.load(str(ASSETS/"props.blend"), link=False) as (source, target):
        if name not in source.collections:
            raise ValueError(f"No prop {name}; choose from {sorted(source.collections)}")
        target.collections = [name]
    return target.collections[0]


# Surfaces


def _node(tree: Any, kind: str, **values: Any) -> Any:
    """Add a node; keyword values set attributes, and `i0`, `i1`... or `i_Name` set inputs."""
    node = tree.nodes.new(f"ShaderNode{kind}")
    for key, value in values.items():
        if key[0] == "i" and (key[1:].isdigit() or key[1] == "_"):
            slot = node.inputs[int(key[1:]) if key[1:].isdigit() else key[2:].replace("_", " ")]
            if isinstance(value, bpy.types.NodeSocket):
                tree.links.new(value, slot)
            else:
                slot.default_value = value
        else:
            setattr(node, key, value)
    return node


def math(tree: Any, operation: str, a: Any, b: Any = 0., c: Any = 0.) -> Any:
    return _node(tree, "Math", operation=operation, i0=a, i1=b, i2=c).outputs[0]


def mix(tree: Any, amount: Any, a: Any, b: Any, mode: str = "MIX") -> Any:
    node = _node(tree, "MixRGB", blend_type=mode, i0=amount)
    for slot, value in ((node.inputs[1], a), (node.inputs[2], b)):
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, slot)
        else:
            slot.default_value = (*value, 1.) if len(value) == 3 else value
    return node.outputs[0]


def noise(tree: Any, scale: float, detail: float = 3., stretch: Point = (1, 1, 1), space: str = "Object") -> Any:
    """Noise around .5 in object space, the same for every instance of a mesh."""
    where = _node(tree, "TexCoord").outputs[space]
    where = _node(tree, "Mapping", i_Vector=where, i_Scale=stretch).outputs[0]
    return _node(tree, "TexNoise", i_Vector=where, i_Scale=scale, i_Detail=detail).outputs["Fac"]


def spread(tree: Any, value: Any, lo: float, hi: float, to_lo: float = 0., to_hi: float = 1.) -> Any:
    return _node(tree, "MapRange", i0=value, i1=lo, i2=hi, i3=to_lo, i4=to_hi).outputs[0]


def new_material(label: str) -> tuple[Any, Any, Any]:
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    return mat, tree, shader


def cached(label: str, make: Callable[[str], Any]) -> Any:
    return bpy.data.materials.get(label) or make(label)


def _image(stem: str, kind: str) -> Any:
    name = f"{stem}_{kind}.webp"
    image = bpy.data.images.get(name)
    if not image:
        image = bpy.data.images.load(str(ASSETS/"textures"/name), check_existing=True)
        image.colorspace_settings.name = "sRGB" if kind == "diffuse" else "Non-Color"
    return image


def surface(stem: str, color: Color | None = None, *, size: float = 0., rough: float | None = None, detail: float = 1.,
            bump: float = 1., vary: float = .16, dirt: float = 0., streaks: float = 0., metal: float = 0.,
            coat: float = 0., sheen: float = 0., through: float = 0., turn: float = 0.) -> Any:
    """Photographed surface at real scale.

    `color` repaints the texture and keeps its variation, `detail` sets how much of that shows. `vary` spreads the
    per-part tones, `dirt` adds broad stains, `streaks` adds rain marks on upright faces and `through` lets light
    pass, for cloth.
    """
    label = f"{stem}|{color}|{size}|{rough}|{detail}|{bump}|{vary}|{dirt}|{streaks}|{metal}|{coat}|{sheen}|{through}|{turn}"

    def make(name: str) -> Any:
        repeat, mean, mean_rough = MAPS[stem]
        repeat = size or repeat
        mat, tree, shader = new_material(name)
        uv = _node(tree, "UVMap", uv_map="metres").outputs[0]
        uv = _node(tree, "Mapping", i_Vector=uv, i_Scale=(1/repeat,)*3, i_Rotation=(0, 0, turn)).outputs[0]
        base = _node(tree, "TexImage", image=_image(stem, "diffuse"), i_Vector=uv).outputs[0]
        if color:
            # Only the brightness of the photograph survives, so a blue towel can turn coral.
            level = .2126*mean[0]+.7152*mean[1]+.0722*mean[2]
            grey = _node(tree, "RGBToBW", i0=base).outputs[0]
            grey = math(tree, "MINIMUM", math(tree, "DIVIDE", grey, level), 2.6)
            base = mix(tree, detail, color, mix(tree, 1., color, grey, "MULTIPLY"))
        tone = _node(tree, "Attribute", attribute_name="tone").outputs["Fac"]
        shade = spread(tree, tone, 0, 1, 1-vary, 1+vary)
        # Broad drift hides the repeat of the photograph.
        shade = math(tree, "MULTIPLY", shade, spread(tree, noise(tree, .9, 4), .3, .7, .93, 1.07))
        if dirt:
            stain = spread(tree, noise(tree, 2.3, 7), .48, .72)
            shade = math(tree, "MULTIPLY", shade, math(tree, "SUBTRACT", 1., math(tree, "MULTIPLY", stain, dirt)))
        if streaks:
            run = spread(tree, noise(tree, 5., 5, (1, 1, .05)), .46, .78)
            shade = math(tree, "MULTIPLY", shade, math(tree, "SUBTRACT", 1., math(tree, "MULTIPLY", run, streaks)))
        tint = _node(tree, "HueSaturation", i_Value=shade, i_Color=base).outputs[0]
        tree.links.new(tint, shader.inputs["Base Color"])
        target = rough if rough is not None else mean_rough or .85
        if mean_rough:
            grey = _node(tree, "TexImage", image=_image(stem, "rough"), i_Vector=uv).outputs[0]
            tree.links.new(math(tree, "MULTIPLY", grey, target/mean_rough), shader.inputs["Roughness"])
        else:
            tree.links.new(spread(tree, noise(tree, 6., 5), .3, .7, target*.9, min(1., target*1.08)),
                           shader.inputs["Roughness"])
        relief = _node(tree, "TexImage", image=_image(stem, "nor"), i_Vector=uv).outputs[0]
        relief = _node(tree, "NormalMap", uv_map="metres", i_Strength=bump, i_Color=relief).outputs[0]
        tree.links.new(relief, shader.inputs["Normal"])
        shader.inputs["Metallic"].default_value = metal
        shader.inputs["Coat Weight"].default_value = coat
        shader.inputs["Coat Roughness"].default_value = .12
        if sheen:
            shader.inputs["Sheen Weight"].default_value = sheen
            shader.inputs["Sheen Roughness"].default_value = .4
        if through:
            glow = _node(tree, "BsdfTranslucent", i_Color=tint, i_Normal=relief).outputs[0]
            blend = _node(tree, "MixShader", i0=through, i1=shader.outputs[0], i2=glow).outputs[0]
            tree.links.new(blend, next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
        return mat

    return cached(label, make)


def paint(color: Color, rough: float = .45, *, metal: float = 0., coat: float = 0., bump: float = .0006,
          grain: float = 60., vary: float = .06, wear: float = .25) -> Any:
    """Plain finish with uneven gloss and a fine bump of `bump` metres at `grain` features per metre."""

    def make(name: str) -> Any:
        mat, tree, shader = new_material(name)
        tone = _node(tree, "Attribute", attribute_name="tone").outputs["Fac"]
        shade = math(tree, "MULTIPLY", spread(tree, tone, 0, 1, 1-vary, 1+vary),
                     spread(tree, noise(tree, 3.1, 5), .3, .7, 1-vary, 1+vary))
        tint = _node(tree, "HueSaturation", i_Value=shade, i_Color=(*color, 1)).outputs[0]
        tree.links.new(tint, shader.inputs["Base Color"])
        smear = noise(tree, 9., 6)
        tree.links.new(spread(tree, smear, .3, .72, rough*(1-wear*.5), min(1., rough*(1+wear))), shader.inputs["Roughness"])
        shader.inputs["Metallic"].default_value = metal
        shader.inputs["Coat Weight"].default_value = coat
        if bump:
            height = noise(tree, grain, 3)
            tree.links.new(_node(tree, "Bump", i_Height=height, i_Distance=bump, i_Strength=1.).outputs[0],
                           shader.inputs["Normal"])
        return mat

    return cached(f"paint|{color}|{rough}|{metal}|{coat}|{bump}|{grain}|{vary}|{wear}", make)


def metal(color: Color = (.62, .62, .60), rough: float = .28) -> Any:
    return paint(color, rough, metal=1., bump=.00015, grain=160., wear=.5)


def glazing(tint: Color = (.90, .95, .93), rough: float = 0.) -> Any:
    """Window pane: a single face that reflects by angle and lets light and shadows through unbent."""

    def make(name: str) -> Any:
        mat, tree, shader = new_material(name)
        tree.nodes.remove(shader)
        wave = _node(tree, "Bump", i_Height=noise(tree, 1.3, 1), i_Distance=.0016).outputs[0]
        # Two sides of a real pane reflect about twice as much as one interface.
        angle = _node(tree, "Fresnel", i_IOR=1.5, i_Normal=wave).outputs[0]
        amount = math(tree, "MINIMUM", math(tree, "MULTIPLY", angle, 1.8), 1.)
        clear = _node(tree, "BsdfTransparent", i_Color=(*tint, 1)).outputs[0]
        shine = _node(tree, "BsdfAnisotropic", i_Color=(.96, .98, .97, 1), i_Roughness=rough, i_Normal=wave).outputs[0]
        blend = _node(tree, "MixShader", i0=amount, i1=clear, i2=shine).outputs[0]
        tree.links.new(blend, next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
        return mat

    return cached(f"glazing|{tint}|{rough}", make)


def glow(color: Color = (1., .72, .42), strength: float = 6.) -> Any:
    """Lit lamp shade or bulb in watts per square metre and steradian."""

    def make(name: str) -> Any:
        mat, _, shader = new_material(name)
        shader.inputs["Base Color"].default_value = (.8, .78, .72, 1)
        shader.inputs["Emission Color"].default_value = (*color, 1)
        shader.inputs["Emission Strength"].default_value = strength
        return mat

    return cached(f"glow|{color}|{strength}", make)


def mosaic(color: Color = (.10, .42, .50), tile: float = .025, *, vary: float = .22) -> Any:
    """Glazed pool mosaic with pale grout, square tiles of `tile` metres laid along the UVs."""

    def make(name: str) -> Any:
        mat, tree, shader = new_material(name)
        uv = _node(tree, "UVMap", uv_map="metres").outputs[0]
        cell = _node(tree, "VectorMath", operation="SCALE", i_Vector=uv, i_Scale=1/tile).outputs[0]
        index = _node(tree, "VectorMath", operation="FLOOR", i0=cell).outputs[0]
        chance = _node(tree, "TexWhiteNoise", noise_dimensions="2D", i_Vector=index).outputs["Value"]
        parts = _node(tree, "SeparateXYZ", i0=_node(tree, "VectorMath", operation="FRACTION", i0=cell).outputs[0])
        edges = []
        for axis in (0, 1):
            away = math(tree, "ABSOLUTE", math(tree, "SUBTRACT", parts.outputs[axis], .5))
            edges.append(math(tree, "SUBTRACT", .5, away))
        inside = spread(tree, math(tree, "MINIMUM", *edges), .035, .10)
        shade = spread(tree, chance, 0, 1, 1-vary, 1+vary)
        glaze = _node(tree, "HueSaturation", i_Color=(*color, 1), i_Value=shade,
                      i_Hue=spread(tree, chance, 0, 1, .485, .515)).outputs[0]
        tree.links.new(mix(tree, inside, (.50, .52, .48), glaze), shader.inputs["Base Color"])
        tree.links.new(spread(tree, inside, 0, 1, .8, .12), shader.inputs["Roughness"])
        tree.links.new(_node(tree, "Bump", i_Height=inside, i_Distance=.0012).outputs[0], shader.inputs["Normal"])
        return mat

    return cached(f"mosaic|{color}|{tile}|{vary}", make)


def rope(shape: Shape, mat: Any, points: Sequence[Point], radius: float, *, pitch: float = 7., sides: int = 6) -> None:
    """Three-strand laid rope along a path; `pitch` is the length of one twist in radii."""
    p = np.asarray(points, float)
    run = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))))
    steps = max(4, int(run[-1]/(radius*pitch)*8))
    at = np.linspace(0, run[-1], steps+1)
    line = np.stack([np.interp(at, run, p[:, i]) for i in range(3)], -1)
    axis = np.gradient(line, axis=0)
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    side = np.cross(axis, (.1, .2, 1.) if abs(axis[0][2]) < .9 else (1., .2, .1))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(axis, side)
    for strand in range(3):
        angle = (at/(radius*pitch)*tau+strand*tau/3)[:, None]
        shape.tube(mat, line+radius*.52*(np.cos(angle)*side+np.sin(angle)*up), radius*.52, sides, tone=.5)


def lettering(text: str, size: float, mat: Any, *, depth: float = .02, collection: Any = None) -> Any:
    """Raised sans-serif lettering centred on the origin in the XZ plane, facing -Y."""
    curve = bpy.data.curves.new(text, "FONT")
    for folder in ("truetype/dejavu", "TTF"):
        path = Path("/usr/share/fonts")/folder/"DejaVuSans-Bold.ttf"
        if path.exists():
            curve.font = bpy.data.fonts.load(str(path), check_existing=True)
            break
    curve.body, curve.size, curve.space_character = text, size, 1.12
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.extrude, curve.bevel_depth, curve.bevel_resolution = depth/2, min(depth*.2, size*.012), 2
    curve.materials.append(mat)
    obj = bpy.data.objects.new(text, curve)
    obj.rotation_euler = (pi/2, 0, 0)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def sag(a: Point, b: Point, drop: float, steps: int = 16) -> list[Any]:
    """Points on a rope between two ends, hanging `drop` metres at the middle."""
    start, end = Vector(a), Vector(b)
    return [start.lerp(end, t/steps)-Vector((0, 0, drop*4*(t/steps)*(1-t/steps))) for t in range(steps+1)]


def arc(centre: Point, radius: float, start: float, stop: float, steps: int = 16, plane: str = "XZ") -> list[Any]:
    """Points on a circle arc; `plane` names the axes that carry cosine and sine."""
    axes = ["XYZ".index(a) for a in plane]
    out = []
    for i in range(steps+1):
        angle = start+(stop-start)*i/steps
        p = Vector(centre)
        p[axes[0]] += radius*cos(angle)
        p[axes[1]] += radius*sin(angle)
        out.append(p)
    return out


HALF = pi/2
