"""Aircraft, boats and vehicles, with their paint, metal, wood, leather and glass.

Units are metres with Z up. Every craft points along +X with +Y to port, and hangs under one
root empty that the shot moves. Builders return a rig whose ``sample`` sets the moving parts
from absolute values, so frames may render in any order.

    plane = monoplane()                    # red open-cockpit racer, 9.7 m span, 7.2 m long
    plane.root.location = (x, y, z)        # +X is the nose; a negative Y rotation raises it
    plane.sample(turns=30 * seconds, rpm=1800, roll=.2, pitch=.1, yaw=0, throttle=.8, rolled=metres)
    height, pitch = plane.stance           # root height and pitch when parked on three wheels
    plane.seat, plane.stick, plane.throttle, plane.pedal_l, plane.pedal_r   # empties for a pilot
    glasses = field_glasses()              # binoculars with grip_l and grip_r

Hand holds follow one rule: local Y runs along the handle toward the thumb, and Z points out of the
palm into the object. The propeller carries its own exact shutter exposure at 1/50 s, so leave blur on.
Cars live in cinema_cars, sailboards and boats in cinema_boats. Materials are functions that return a new material: paint, aluminium, metal, varnished_wood, leather,
cloth, rubber, lacquer, glass, lens, printed. ``Part`` collects lofts, lathes, tubes, blocks and rivets
into one mesh, and ``Shader`` writes node trees as arithmetic.
"""

import itertools
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import atan2, cos, pi, radians, sin, tau
from typing import Any

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

Array = np.ndarray
Row = Sequence[float] | Array
Color = tuple[float, float, float]
IDENTITY = Matrix.Identity(4)

RED: Color = (.28, .009, .008)
CREAM: Color = (.72, .62, .43)
NAVY: Color = (.012, .022, .060)


# Shader expressions ---------------------------------------------------------------------------

class Val:
    """One float in a shader tree. Arithmetic adds math nodes."""

    def __init__(self, shader: "Shader", socket: Any) -> None:
        self.shader, self.socket = shader, socket

    def __add__(self, other: Any) -> "Val":
        return self.shader.math("ADD", self, other)

    __radd__ = __add__

    def __sub__(self, other: Any) -> "Val":
        return self.shader.math("SUBTRACT", self, other)

    def __rsub__(self, other: Any) -> "Val":
        return self.shader.math("SUBTRACT", other, self)

    def __mul__(self, other: Any) -> "Val":
        return self.shader.math("MULTIPLY", self, other)

    __rmul__ = __mul__

    def __truediv__(self, other: Any) -> "Val":
        return self.shader.math("DIVIDE", self, other)

    def __rtruediv__(self, other: Any) -> "Val":
        return self.shader.math("DIVIDE", other, self)

    def __pow__(self, other: Any) -> "Val":
        return self.shader.math("POWER", self, other)

    def __neg__(self) -> "Val":
        return self.shader.math("MULTIPLY", self, -1.)

    def __abs__(self) -> "Val":
        return self.shader.math("ABSOLUTE", self)

    def frac(self) -> "Val":
        return self.shader.math("FRACT", self)

    def floor(self) -> "Val":
        return self.shader.math("FLOOR", self)

    def sin(self) -> "Val":
        return self.shader.math("SINE", self)

    def sqrt(self) -> "Val":
        return self.shader.math("SQRT", self)

    def min(self, other: Any) -> "Val":
        return self.shader.math("MINIMUM", self, other)

    def max(self, other: Any) -> "Val":
        return self.shader.math("MAXIMUM", self, other)

    def clamp(self) -> "Val":
        return self.max(0.).min(1.)

    def step(self, low: float, high: float) -> "Val":
        """Smooth 0..1 rise from low to high; swap the arguments for a fall."""
        node = self.shader.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.shader.plug(self, node.inputs["Value"])
        rising = low < high
        for name, value in zip(("From Min", "From Max", "To Min", "To Max"),
                               (min(low, high), max(low, high), float(not rising), float(rising)), strict=True):
            node.inputs[name].default_value = value
        return Val(self.shader, node.outputs["Result"])


class Shader:
    """A material tree written as expressions."""

    def __init__(self, name: str) -> None:
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.tree.nodes.clear()
        self.output = self.node("ShaderNodeOutputMaterial")
        self._coords: dict[str, Any] = {}

    def node(self, kind: str, **settings: Any) -> Any:
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        return node

    def plug(self, value: Any, socket: Any) -> None:
        if isinstance(value, Val):
            self.tree.links.new(value.socket, socket)
        elif isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, (tuple, list)) and len(value) == 3 and socket.type == "RGBA":
            socket.default_value = (*value, 1.)
        else:
            socket.default_value = value

    def math(self, operation: str, *values: Any) -> Val:
        node = self.node("ShaderNodeMath", operation=operation)
        for value, socket in zip(values, node.inputs, strict=False):
            self.plug(value, socket)
        return Val(self, node.outputs[0])

    def coord(self, kind: str = "Object") -> Any:
        """Vector socket: Object, UV, Generated, or World for scene position."""
        if kind not in self._coords:
            if kind == "World":
                self._coords[kind] = self.node("ShaderNodeNewGeometry").outputs["Position"]
            else:
                self._coords[kind] = self.node("ShaderNodeTexCoord").outputs[kind]
        return self._coords[kind]

    def xyz(self, vector: Any) -> tuple[Val, Val, Val]:
        node = self.node("ShaderNodeSeparateXYZ")
        self.plug(vector, node.inputs[0])
        return Val(self, node.outputs[0]), Val(self, node.outputs[1]), Val(self, node.outputs[2])

    def vector(self, x: Any, y: Any, z: Any = 0.) -> Any:
        node = self.node("ShaderNodeCombineXYZ")
        for value, socket in zip((x, y, z), node.inputs, strict=True):
            self.plug(value, socket)
        return node.outputs[0]

    def scale(self, vector: Any, factors: Color) -> Any:
        node = self.node("ShaderNodeVectorMath", operation="MULTIPLY")
        self.plug(vector, node.inputs[0])
        node.inputs[1].default_value = factors
        return node.outputs[0]

    def noise(self, vector: Any, scale: float, detail: float = 3., rough: float = .55, warp: float = 0.) -> Val:
        node = self.node("ShaderNodeTexNoise")
        self.plug(vector, node.inputs["Vector"])
        for key, value in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", warp)):
            node.inputs[key].default_value = value
        return Val(self, node.outputs[0])

    def cells(self, vector: Any, scale: float, feature: str = "F1", random: float = 1.) -> Val:
        node = self.node("ShaderNodeTexVoronoi", feature=feature)
        self.plug(vector, node.inputs["Vector"])
        node.inputs["Scale"].default_value = scale
        node.inputs["Randomness"].default_value = random
        return Val(self, node.outputs["Distance"])

    def attribute(self, name: str) -> Any:
        return self.node("ShaderNodeAttribute", attribute_name=name).outputs

    def image(self, picture: bpy.types.Image, vector: Any, extension: str = "CLIP") -> Any:
        node = self.node("ShaderNodeTexImage", image=picture, extension=extension, interpolation="Cubic")
        self.plug(vector, node.inputs["Vector"])
        return node.outputs

    def mix(self, amount: Any, first: Any, second: Any, blend: str = "MIX") -> Any:
        """Blend two colours. ``first`` and ``second`` are colour triples or sockets."""
        node = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend, clamp_factor=True)
        for value, name in ((amount, "Factor_Float"), (first, "A_Color"), (second, "B_Color")):
            self.plug(value, next(s for s in node.inputs if s.identifier == name))
        return next(s for s in node.outputs if s.identifier == "Result_Color")

    def tint(self, color: Any, amount: Any) -> Any:
        """Multiply a colour by a float."""
        node = self.node("ShaderNodeVectorMath", operation="SCALE")
        self.plug(color, node.inputs[0])
        self.plug(amount, node.inputs["Scale"])
        return node.outputs[0]

    def ramp(self, value: Any, stops: Sequence[tuple[float, Color]], mode: str = "LINEAR") -> Any:
        node = self.node("ShaderNodeValToRGB")
        node.color_ramp.interpolation = mode
        self.plug(value, node.inputs[0])
        elements = node.color_ramp.elements
        for index, (position, color) in enumerate(stops):
            stop = elements[index] if index < 2 else elements.new(position)
            stop.position = position
            stop.color = (*color, 1.)
        return node.outputs[0]

    def bump(self, height: Any, distance: float = .001, normal: Any = None, strength: float = 1.) -> Any:
        """Perturb the normal. ``height`` counts in units of ``distance`` metres."""
        node = self.node("ShaderNodeBump")
        node.inputs["Strength"].default_value = strength
        node.inputs["Distance"].default_value = distance
        self.plug(height, node.inputs["Height"])
        if normal is not None:
            self.plug(normal, node.inputs["Normal"])
        return node.outputs[0]

    def sheen_of_sheet(self, ior: float) -> Val:
        """Fresnel reflectance of a thin sheet, equal from both sides.

        The Fresnel node inverts the index on back faces, which would turn a pane seen from behind into a mirror.
        """
        node = self.node("ShaderNodeFresnel")
        back = Val(self, self.node("ShaderNodeNewGeometry").outputs["Backfacing"])
        self.plug(ior + back * (1 / ior - ior), node.inputs["IOR"])
        return Val(self, node.outputs[0])

    def principled(self, **inputs: Any) -> Any:
        """Principled closure; ``base_color=`` sets the socket named Base Color."""
        node = self.node("ShaderNodeBsdfPrincipled")
        for key, value in inputs.items():
            self.plug(value, node.inputs[key.replace("_", " ").title().replace("Ior", "IOR")])
        return node.outputs[0]

    def finish(self, surface: Any) -> bpy.types.Material:
        self.plug(surface, self.output.inputs["Surface"])
        return self.material


# Geometry -------------------------------------------------------------------------------------

def spline(x: Array, keys: Row, values: Row) -> Array:
    """Monotone cubic interpolation (Fritsch-Carlson), so hull lines never overshoot."""
    k, v = np.asarray(keys, float), np.asarray(values, float)
    if k[0] > k[-1]:
        k, v = k[::-1], v[::-1]
    step = np.diff(k)
    slope = np.diff(v) / step
    tangent = np.empty_like(v)
    tangent[0], tangent[-1] = slope[0], slope[-1]
    w1, w2 = 2 * step[1:] + step[:-1], step[1:] + 2 * step[:-1]
    same = slope[:-1] * slope[1:] > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        inner = (w1 + w2) / (w1 / slope[:-1] + w2 / slope[1:])
    tangent[1:-1] = np.where(same, inner, 0.)
    x = np.clip(np.asarray(x, float), k[0], k[-1])
    i = np.clip(np.searchsorted(k, x) - 1, 0, len(step) - 1)
    t = (x - k[i]) / step[i]
    return ((1 + 2 * t) * (1 - t) ** 2 * v[i] + t * (1 - t) ** 2 * step[i] * tangent[i]
            + t * t * (3 - 2 * t) * v[i + 1] + t * t * (t - 1) * step[i] * tangent[i + 1])


def smooth_path(points: Sequence[Sequence[float]] | Sequence[Array] | Array, per_span: int = 8, closed: bool = False) -> Array:
    """Centripetal-free Catmull-Rom samples through the points."""
    p = np.asarray(points, float)
    if len(p) < 3:
        return p
    q = np.concatenate((p[-1:], p, p[:2])) if closed else np.concatenate((2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]))
    t = np.linspace(0, 1, per_span, endpoint=False)[:, None]
    out = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
           for a, b, c, d in zip(q, q[1:], q[2:], q[3:], strict=False)]
    return np.concatenate(out if closed else [*out, p[-1:]])


def empty(name: str, parent: bpy.types.Object | None = None, matrix: Matrix = IDENTITY) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_size = .1
    obj.parent = parent
    obj.matrix_local = matrix
    return obj


def frame(x: Sequence[float], y: Sequence[float], origin: Sequence[float] = (0, 0, 0)) -> Matrix:
    """Matrix whose local X and Y follow the given directions as closely as possible."""
    a = Vector(x).normalized()
    c = a.cross(Vector(y)).normalized()
    b = c.cross(a)
    return Matrix.Translation(origin) @ Matrix((a, b, c)).transposed().to_4x4()


class Part:
    """Collect the surfaces of one rigid part and write them as a single mesh."""

    def __init__(self, name: str, parent: bpy.types.Object | None = None, matrix: Matrix = IDENTITY) -> None:
        self.name, self.parent, self.matrix = name, parent, matrix
        self.materials: list[bpy.types.Material] = []
        self.verts: list[Array] = []
        self.loops: list[Array] = []
        self.sizes: list[Array] = []
        self.slots: list[Array] = []
        self.uvs: list[Array] = []
        self.count = 0

    def add(self, mat: bpy.types.Material, verts: Any, faces: Any, uv: Any = None, matrix: Matrix | None = None) -> None:
        """Add faces of equal size, or a list of mixed faces. ``uv`` holds one pair per face corner."""
        v = np.asarray(verts, float).reshape(-1, 3)
        if matrix is not None:
            m = np.array(matrix)
            v = v @ m[:3, :3].T + m[:3, 3]
            if np.linalg.det(m[:3, :3]) < 0:
                faces = [f[::-1] for f in faces]
                uv = None if uv is None else np.asarray(uv).reshape(len(faces), -1, 2)[:, ::-1]
        if isinstance(faces, np.ndarray):
            loops, sizes = faces.reshape(-1), np.full(len(faces), faces.shape[1])
        else:
            loops = np.fromiter(itertools.chain.from_iterable(faces), int)
            sizes = np.array([len(f) for f in faces])
        if mat not in self.materials:
            self.materials.append(mat)
        self.verts.append(v)
        self.loops.append(loops + self.count)
        self.sizes.append(sizes)
        self.slots.append(np.full(len(sizes), self.materials.index(mat)))
        self.uvs.append(np.zeros((len(loops), 2)) if uv is None else np.asarray(uv, float).reshape(-1, 2))
        self.count += len(v)

    def grid(self, mat: bpy.types.Material, points: Array, *, wrap: bool = False, uv: Array | None = None,
             caps: tuple[bool, bool] = (False, False), flip: bool = False, matrix: Matrix | None = None) -> None:
        """Skin an array of rings with shape (rows, columns, 3). UVs default to metres along the surface."""
        p = np.asarray(points, float)
        rows, cols = p.shape[:2]
        span = cols if wrap else cols - 1
        if uv is None:
            closed = np.concatenate((p, p[:, :1]), 1) if wrap else p
            along = np.concatenate((np.zeros((1, closed.shape[1])),
                                    np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=2), 0)))
            across = np.concatenate((np.zeros((rows, 1)),
                                     np.cumsum(np.linalg.norm(np.diff(closed, axis=1), axis=2), 1)), 1)
            uv = np.stack((along, across), 2)
        i, j = (a.reshape(-1) for a in np.meshgrid(np.arange(rows - 1), np.arange(span), indexing="ij"))
        k = (j + 1) % cols
        faces = np.stack((i * cols + j, (i + 1) * cols + j, (i + 1) * cols + k, i * cols + k), 1)
        corner = np.stack((uv[i, j], uv[i + 1, j], uv[i + 1, j + 1], uv[i, j + 1]), 1)
        if flip:
            faces, corner = faces[:, ::-1], corner[:, ::-1]
        self.add(mat, p, faces, corner, matrix)
        for end, row in zip(caps, (0, rows - 1), strict=True):
            if end:
                ring = list(range(cols))
                self.add(mat, p[row], [ring if (row == 0) != flip else ring[::-1]], uv[row, :cols], matrix)

    def lathe(self, mat: bpy.types.Material, profile: Sequence[Sequence[float]], n: int = 48,
              matrix: Matrix | None = None, sweep: float = tau) -> None:
        """Revolve (x, radius) pairs around local X. Give points in +X order for outward faces."""
        x, r = np.asarray(profile, float).T
        whole = abs(sweep - tau) < 1e-6
        angle = np.linspace(0, sweep, n, endpoint=not whole)
        ring = np.stack((np.repeat(x[:, None], n, 1), r[:, None] * np.cos(angle), r[:, None] * np.sin(angle)), 2)
        self.grid(mat, ring, wrap=whole, flip=True, matrix=matrix)

    def tube(self, mat: bpy.types.Material, points: Any, radius: float | Row, n: int = 10, *,
             closed: bool = False, smooth: int = 0, flat: float = 1., matrix: Matrix | None = None) -> None:
        """Sweep a circle, or an ellipse squeezed by ``flat`` across the path, along the points."""
        p = np.asarray(points, float)
        r = np.broadcast_to(np.asarray(radius, float), (len(p),))
        if smooth:
            old = np.arange(len(p) + closed, dtype=float)
            p = smooth_path(p, smooth, closed)
            r = np.interp(np.linspace(0, old[-1], len(p), endpoint=not closed), old, np.append(r, r[:1]) if closed else r)
        ahead = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
        ahead /= np.maximum(np.linalg.norm(ahead, axis=1), 1e-12)[:, None]
        side = np.cross(ahead[0], (0, 0, 1) if abs(ahead[0][2]) < .9 else (1, 0, 0))
        sides = []
        for direction in ahead:  # Parallel transport keeps the section from twisting.
            side = side - direction * (side @ direction)
            side = side / np.linalg.norm(side)
            sides.append(side)
        s = np.array(sides)
        up = np.cross(s, ahead)
        a = np.arange(n) * tau / n
        ring = p[:, None] + r[:, None, None] * (s[:, None] * np.cos(a)[:, None] + flat * up[:, None] * np.sin(a)[:, None])
        if closed:
            ring = np.concatenate((ring, ring[:1]))
        self.grid(mat, ring, wrap=True, caps=(not closed, not closed), matrix=matrix)

    def block(self, mat: bpy.types.Material, size: Sequence[float], matrix: Matrix | None = None,
              bevel: float = .002, segments: int = 2) -> None:
        """Box centred on the origin with rounded edges."""
        mesh = bmesh.new()
        bmesh.ops.create_cube(mesh, size=1)
        for v in mesh.verts:
            v.co = Vector(a * b for a, b in zip(v.co, size, strict=True))
        if bevel:
            bmesh.ops.bevel(mesh, geom=mesh.edges[:], offset=min(bevel, .49 * min(size)), segments=segments,
                            profile=.5, affect="EDGES")
        mesh.verts.index_update()
        faces = [[v.index for v in f.verts] for f in mesh.faces]
        uv = []
        for f in mesh.faces:  # Box projection in metres.
            axis = max(range(3), key=lambda i: abs(f.normal[i]))
            u, w = ((1, 2), (0, 2), (0, 1))[axis]
            uv += [(v.co[u], v.co[w]) for v in f.verts]
        self.add(mat, [v.co[:] for v in mesh.verts], faces, uv, matrix)
        mesh.free()

    def ball(self, mat: bpy.types.Material, radii: Sequence[float], matrix: Matrix | None = None, n: int = 20) -> None:
        a = np.linspace(0, pi, n // 2 + 1)
        b = np.arange(n) * tau / n
        ring = np.stack((np.repeat(np.cos(a)[:, None], n, 1), np.outer(np.sin(a), np.cos(b)),
                         np.outer(np.sin(a), np.sin(b))), 2) * np.asarray(radii, float)
        self.grid(mat, ring, wrap=True, matrix=matrix)

    def studs(self, mat: bpy.types.Material, points: Any, normals: Any, radius: float, height: float,
              n: int = 8) -> None:
        """Domed rivets or screw heads standing on a surface."""
        p, z = np.asarray(points, float).reshape(-1, 3), np.asarray(normals, float).reshape(-1, 3)
        if not len(p):
            return
        z = z / np.maximum(np.linalg.norm(z, axis=1), 1e-9)[:, None]
        x = np.cross(z, np.where(np.abs(z[:, :1]) < .8, (1., 0, 0), (0, 1., 0)))
        x /= np.linalg.norm(x, axis=1)[:, None]
        y = np.cross(z, x)
        a = np.arange(n) * tau / n
        rows = [p[:, None] + r * (x[:, None] * np.cos(a)[:, None] + y[:, None] * np.sin(a)[:, None]) + z[:, None] * h
                for r, h in ((radius, -.2 * height), (radius * .92, height * .55), (radius * .5, height))]
        verts = np.concatenate(rows, 1).reshape(-1, 3)
        one = [[ring * n + k, ring * n + (k + 1) % n, (ring + 1) * n + (k + 1) % n, (ring + 1) * n + k]
               for ring in range(2) for k in range(n)]
        quads = (np.array(one)[None] + np.arange(len(p))[:, None, None] * 3 * n).reshape(-1, 4)
        top = (np.arange(2 * n, 3 * n)[None] + np.arange(len(p))[:, None] * 3 * n)
        self.add(mat, verts, [*quads.tolist(), *top.tolist()])

    def finish(self, sharp: float = 40., weld: bool = True) -> bpy.types.Object:
        """Write the mesh with smooth shading, split where faces meet above ``sharp`` degrees."""
        mesh = bpy.data.meshes.new(self.name)
        verts = np.concatenate(self.verts)
        loops, sizes = np.concatenate(self.loops), np.concatenate(self.sizes)
        mesh.vertices.add(len(verts))
        mesh.vertices.foreach_set("co", verts.astype(np.float32).reshape(-1))
        mesh.loops.add(len(loops))
        mesh.loops.foreach_set("vertex_index", loops.astype(np.int32))
        mesh.polygons.add(len(sizes))
        mesh.polygons.foreach_set("loop_start", np.concatenate(([0], np.cumsum(sizes)[:-1])).astype(np.int32))
        mesh.polygons.foreach_set("material_index", np.concatenate(self.slots).astype(np.int32))
        for mat in self.materials:
            mesh.materials.append(mat)
        layer = mesh.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.concatenate(self.uvs).astype(np.float32).reshape(-1))
        mesh.update(calc_edges=True)
        mesh.validate()
        if weld:
            work = bmesh.new()
            work.from_mesh(mesh)
            bmesh.ops.remove_doubles(work, verts=work.verts[:], dist=2e-6)
            work.to_mesh(mesh)
            work.free()
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=radians(sharp))
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = self.parent
        obj.matrix_local = self.matrix
        return obj


def around(p: Any, axis: str, angle: float) -> Array:
    """Rotate points about a coordinate axis through the origin."""
    m = np.array(Matrix.Rotation(angle, 3, axis))
    return np.asarray(p, float) @ m.T


def slab(profile: Sequence[Sequence[float]], thickness: float) -> tuple[Array, list[list[int]]]:
    """Extrude a flat XY outline by a thickness centred on Z."""
    p = np.asarray(profile, float)
    n = len(p)
    verts = np.concatenate([np.column_stack((p, np.full(n, z))) for z in (-thickness / 2, thickness / 2)])
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)]
    return verts, faces


# Materials ------------------------------------------------------------------------------------

def paint(name: str, base: Color, trim: Color = CREAM, *, mask: Callable[[Shader], Any] | None = None,
          height: Callable[[Shader], Any] | None = None, soot: Callable[[Shader], Any] | None = None,
          wear: Callable[[Shader], Any] | None = None, line: Color | None = None, gloss: float = .22,
          age: float = 1.) -> bpy.types.Material:
    """Weathered enamel or dope over metal.

    ``mask`` picks the trim colour, ``line`` colours its border, ``height`` adds relief in millimetres,
    ``soot`` and ``wear`` place exhaust grime and chipped edges. All four return 0..1 except height.
    """
    s = Shader(name)
    p = s.coord()
    broad = s.noise(p, 1.7, 5, .6)
    fine = s.noise(p, 38, 6, .62)
    color: Any = base
    if mask is not None:
        area = mask(s)
        color = s.mix(area.step(.47, .53), base, trim)
        if line is not None:
            color = s.mix(area.step(.30, .36) * area.step(.70, .64), color, line)
    # Sun fades broad patches toward a chalkier tone.
    color = s.mix((broad.step(.30, .80) * .07 * age), color, s.mix(.5, color, (.62, .55, .47)))
    grime = (fine * .55 + broad * .75).step(.66, 1.0) * .20 * age
    normal = s.node("ShaderNodeNewGeometry").outputs["Normal"]
    grime = grime + s.xyz(normal)[2].step(-.1, -.9) * .10 * age
    if soot is not None:
        streak = soot(s) * (s.noise(s.scale(p, (1.6, 22, 22)), 1.6, 4) * .9 + .35)
        grime = grime + streak * .8
    grime = grime.clamp()
    color = s.mix(grime, color, (.040, .033, .026))
    rough = gloss + fine * .10 + grime * .42
    metal: Any = 0.
    relief = s.noise(p, 210, 2, .5) * .010
    if height is not None:
        relief = relief + height(s)
    if wear is not None:
        chip = (s.noise(p, 55, 8, .72) * .6 + s.noise(p, 9, 3) * .4 + wear(s) * .34).step(.735, .755)
        primer = (s.noise(p, 55, 8, .72) * .6 + s.noise(p, 9, 3) * .4 + wear(s) * .34).step(.715, .735)
        color = s.mix(primer, color, (.17, .19, .10))
        color = s.mix(chip, color, (.50, .50, .49))
        metal = chip
        rough = rough + (primer - chip) * .25
        relief = relief - primer * .05
    return s.finish(s.principled(
        base_color=color, metallic=metal, roughness=rough, coat_weight=.55 * (1 - grime),
        coat_roughness=.07 + fine * .08, coat_ior=1.48, normal=s.bump(relief)))


def aluminium(name: str, *, polish: float = .5, tone: Color = (.62, .62, .61), brushed: float = 0.,
              oil: float = .3) -> bpy.types.Material:
    """Bare aluminium: ``polish`` 1 is a mirror, 0 is matt sheet; ``brushed`` stretches the grain along UV x."""
    s = Shader(name)
    p = s.coord()
    broad, fine = s.noise(p, 5, 5, .6), s.noise(p, 90, 5, .65)
    stain = (broad * .7 + fine * .4).step(.52, .82) * oil
    color = s.mix(stain, s.mix(broad, tone, tuple(min(1., c * 1.12) for c in tone)), (.16, .13, .10))
    rough = .46 - .36 * polish + fine * .14 + stain * .25
    relief = s.noise(p, 22, 3) * .05 * (1 - polish)
    if brushed:
        grain = s.noise(s.scale(s.coord("UV"), (6, 900, 1)), 1, 2)
        relief = relief + grain * .012 * brushed
        rough = rough + grain * .10 * brushed
    return s.finish(s.principled(base_color=color, metallic=1 - stain * .5, roughness=rough, normal=s.bump(relief)))


def metal(name: str, color: Color, rough: float, *, metallic: float = 1., dirt: float = .3) -> bpy.types.Material:
    """Plain steel, brass, or cast parts with uneven grime."""
    s = Shader(name)
    p = s.coord()
    fine = s.noise(p, 70, 5, .62)
    stain = (s.noise(p, 11, 4) * .7 + fine * .4).step(.50, .85) * dirt
    return s.finish(s.principled(
        base_color=s.mix(stain, color, (.05, .038, .028)), metallic=metallic,
        roughness=rough + fine * .15 + stain * .3, normal=s.bump(fine * .03)))


def varnished_wood(name: str, light: Color = (.42, .20, .075), dark: Color = (.115, .040, .014), *,
                   grain: Color = (2., 40., 40.), layers: float = 0., gloss: float = .10) -> bpy.types.Material:
    """Oiled hardwood under varnish. ``layers`` adds glued laminations every that many metres along local X."""
    s = Shader(name)
    p = s.coord()
    warped = s.scale(p, grain)
    fibre = s.noise(warped, 1, 6, .62, 1.2)
    pores = s.noise(s.scale(p, (grain[0] * 9, grain[1] * 9, grain[2] * 9)), 1, 3)
    color = s.mix(fibre.step(.28, .74), dark, light)
    if layers:
        x = s.xyz(p)[0] / layers
        shade = s.noise(s.vector(x.floor() * 7.31, 0, 0), 3.7, 0)
        color = s.tint(color, .55 + shade * 1.1)
        glue = abs(x.frac() - .5).step(.485, .5)
        color = s.mix(glue * .75, color, (.045, .017, .006))
    color = s.mix(pores.step(.58, .70) * .55, color, (.055, .020, .008))
    worn = s.noise(p, 26, 6, .66).step(.60, .78)
    return s.finish(s.principled(
        base_color=color, roughness=.34 + fibre * .15, coat_weight=1 - worn * .5, coat_roughness=gloss + worn * .16,
        normal=s.bump(pores * .02 + fibre * .03),
        coat_normal=s.bump(s.noise(p, 34, 3) * .03)))


def leather(name: str, color: Color = (.165, .058, .022), *, wear: float = .5, grain: float = 700.) -> bpy.types.Material:
    """Aniline-dyed hide with pebbled grain, creases and rubbed high spots."""
    s = Shader(name)
    p = s.coord()
    pebble = s.cells(p, grain, "SMOOTH_F1")
    crease = s.noise(p, 95, 5, .6, 1.2)
    broad = s.noise(p, 11, 5)
    rub = (broad * .85 + crease * .2).step(.50, .85) * wear * .55
    deep = tuple(c * .45 for c in color)
    pale = tuple(min(1., c * 2.1 + .03) for c in color)
    base = s.mix(crease.step(.62, .40) * .32, color, deep)
    base = s.mix(rub, base, pale)
    return s.finish(s.principled(
        base_color=base, roughness=.42 + pebble * .25 - rub * .10, specular_ior_level=.45,
        coat_weight=.12, coat_roughness=.35,
        normal=s.bump(pebble * -.20 + abs(crease - .5) * .45)))


def cloth(name: str, color: Color, *, thread: float = .0009, fuzz: float = .3, second: Color | None = None) -> bpy.types.Material:
    """Plain-woven canvas or webbing; ``thread`` is the yarn pitch in metres along UV."""
    s = Shader(name)
    u, v, _ = s.xyz(s.coord("UV"))
    weave = (u * (tau / thread)).sin() * (v * (tau / thread)).sin()
    broad = s.noise(s.coord(), 7, 5)
    dark = second or tuple(c * .55 for c in color)
    return s.finish(s.principled(
        base_color=s.mix(broad.step(.35, .75) * .5 + weave * .12, color, dark), roughness=.86,
        sheen_weight=fuzz, sheen_roughness=.4, normal=s.bump(weave * .12)))


def rubber(name: str, color: Color = (.022, .021, .020), dust: Color = (.42, .34, .23), amount: float = .45) -> bpy.types.Material:
    """Aged tyre rubber with dust settled in the relief."""
    s = Shader(name)
    p = s.coord()
    fine = s.noise(p, 60, 6, .65)
    film = (fine * .7 + s.noise(p, 6, 3) * .5).step(.45, .85) * amount
    return s.finish(s.principled(base_color=s.mix(film, color, dust), roughness=.62 + film * .3,
                                 normal=s.bump(fine * .12)))


def lacquer(name: str, color: Color, rough: float = .3, *, crackle: float = 0.) -> bpy.types.Material:
    """Even painted finish for fittings; ``crackle`` gives instrument-panel wrinkle paint."""
    s = Shader(name)
    p = s.coord()
    fine = s.noise(p, 120, 5, .62)
    scuff = (s.noise(p, 45, 7, .7) * .7 + fine * .3).step(.62, .70)
    relief = fine * .02
    if crackle:
        relief = relief + s.cells(p, 900, "SMOOTH_F1") * .35 * crackle
    return s.finish(s.principled(base_color=s.mix(scuff * .35, color, tuple(min(1., c * 2 + .08) for c in color)),
                                 roughness=rough + fine * .15, normal=s.bump(relief)))


def glass(name: str, tint: Color = (.93, .965, .955), *, scratches: float = 1., dust: float = .03,
          ior: float = 1.49) -> bpy.types.Material:
    """Thin window pane. Light passes straight through, so it stays free of caustic noise."""
    s = Shader(name)
    p = s.coord()
    lines: Any = 0.
    for angle, seed in ((.4, 0.), (1.9, 7.), (2.7, 13.)):
        node = s.node("ShaderNodeMapping")
        s.plug(p, node.inputs["Vector"])
        node.inputs["Rotation"].default_value = (angle, angle * .7, angle)
        node.inputs["Location"].default_value = (seed, seed, seed)
        node.inputs["Scale"].default_value = (3., 170., 170.)
        lines = s.noise(node.outputs[0], 1.6, 2).step(.735, .76) + lines
    film = s.noise(p, 9, 6, .65).step(.40, .85)
    clear = s.node("ShaderNodeBsdfTransparent")
    s.plug(tint, clear.inputs[0])
    mirror = s.node("ShaderNodeBsdfGlossy")
    mirror.inputs["Roughness"].default_value = .015
    s.plug(s.bump(s.noise(p, 14, 2) * .06), mirror.inputs["Normal"])
    pane = s.node("ShaderNodeMixShader")
    # Two faces reflect, so a pane mirrors about twice a single surface.
    s.plug((s.sheen_of_sheet(ior) * 1.8).clamp(), pane.inputs[0])
    s.plug(clear.outputs[0], pane.inputs[1])
    s.plug(mirror.outputs[0], pane.inputs[2])
    haze = s.node("ShaderNodeBsdfDiffuse")
    s.plug((.75, .74, .70), haze.inputs[0])
    veil = s.node("ShaderNodeMixShader")
    s.plug((film * dust + lines * .05 * scratches).clamp(), veil.inputs[0])
    s.plug(pane.outputs[0], veil.inputs[1])
    s.plug(haze.outputs[0], veil.inputs[2])
    return s.finish(veil.outputs[0])


def lens(name: str, coating: Color = (.20, .10, .42), ior: float = 1.6) -> bpy.types.Material:
    """Coated optical glass over a dark barrel."""
    s = Shader(name)
    return s.finish(s.principled(base_color=(.004, .005, .008), roughness=.02, ior=ior, coat_weight=1., coat_roughness=0.,
                                 coat_tint=coating, specular_tint=coating))


def picture(name: str, pixels: Any) -> bpy.types.Image:
    """Store an 8-bit RGB or RGBA picture inside the file."""
    data = np.asarray(pixels, dtype=np.float32) / 255
    if data.shape[2] == 3:
        data = np.dstack((data, np.ones(data.shape[:2], np.float32)))
    image = bpy.data.images.new(name, data.shape[1], data.shape[0], alpha=True)
    image.pixels.foreach_set(data[::-1].reshape(-1))
    image.pack()
    return image


# Wings and hulls ------------------------------------------------------------------------------

RIB = .31  # Wing rib pitch in metres.


def section(t: Array, thick: Array | float, camber: float) -> tuple[Array, Array]:
    """NACA four-digit heights above and below the chord line for chord fractions ``t``."""
    half = 5 * np.asarray(thick) * (.2969 * np.sqrt(np.maximum(t, 0)) - .1260 * t - .3516 * t**2 + .2843 * t**3 - .1036 * t**4)
    line = np.where(t < .4, camber / .16 * (.8 * t - t * t), camber / .36 * (.2 + .8 * t - t * t))
    return line + half, line - half


def foil(span: Array, lead: Array, trail: Array, thick: Array | float, *, camber: float = .02, lift: Array | float = 0.,
         start: Array | float = 0., stop: Array | float = 1., count: int = 26, sag: float = 0.) -> tuple[Array, Array]:
    """Wing skin rings as (x, span, height), and UVs of metres behind the leading edge and along the span.

    ``start`` and ``stop`` cut the chord for control surfaces. ``sag`` is how far fabric sinks between ribs.
    """
    span = np.asarray(span, float)
    n = len(span)
    lead, trail, thick, lift, start, stop = (np.broadcast_to(np.asarray(v, float), (n,))[:, None]
                                             for v in (lead, trail, thick, lift, start, stop))
    j = np.linspace(0, 1, count)[None]
    ease = 1 - np.cos(j * pi / 2)
    open_nose = start > 0
    t = np.where(open_nose, start + (stop - start) * j, stop * ease)
    top, bottom = section(t, thick, camber)
    chord = lead - trail
    hollow = sag * np.sin(pi * (span[:, None] / RIB % 1)) ** 2 * np.clip((t - .14) / .12, 0, 1) * np.clip((1 - t) / .12, 0, 1)
    # Control surfaces get a half-round nose instead of the leading edge.
    nose = .5 * (top[:, :1] - bottom[:, :1]) * chord
    turn = np.linspace(-1, 1, 7)[None, 1:-1] * pi / 2
    round_x = lead - start * chord + nose * np.cos(turn) * open_nose
    round_z = .5 * (top[:, :1] + bottom[:, :1]) * chord + nose * np.sin(turn) * open_nose
    x = np.concatenate(((lead - t * chord)[:, ::-1], round_x[:, ::-1], lead - t * chord), 1)
    z = np.concatenate(((top * chord - hollow)[:, ::-1], round_z[:, ::-1], bottom * chord + hollow), 1) + lift
    y = np.repeat(span[:, None], x.shape[1], 1)
    uv = np.stack((lead - x, y), 2)
    return np.stack((x, y, z), 2), np.concatenate((uv, uv[:, :1]), 1)


def mirror(points: Array, side: int) -> Array:
    return points * (1, side, 1)


@dataclass
class Hull:
    """Superellipse fuselage. Angles run from the top centre line, positive to port."""

    x: Sequence[float]
    half: Sequence[float]
    top: Sequence[float]
    bottom: Sequence[float]
    middle: Sequence[float]
    power: Sequence[float]
    fabric: float = -1e9  # Stringers show through the cover aft of this station.
    stringers: int = 22

    def at(self, x: Any, angle: Any, inset: float = 0.) -> Array:
        x, a = np.broadcast_arrays(np.asarray(x, float), np.asarray(angle, float))
        w, zt, zb, zc, n = (spline(x, self.x, v) for v in (self.half, self.top, self.bottom, self.middle, self.power))
        ridge = np.abs(np.sin(a * self.stringers / 2))  # Zero on each stringer.
        sink = .0055 * ridge**.8 * np.clip((self.fabric - x) / .16, 0, 1) * np.clip(w / .22, .25, 1) + inset
        s, c = np.sin(a), np.cos(a)
        y = (w - sink) * np.sign(s) * np.abs(s) ** (2 / n)
        z = zc + np.where(c > 0, zt - zc - sink, zc - zb - sink) * np.sign(c) * np.abs(c) ** (2 / n)
        return np.stack((x, y, z), -1)

    def normal(self, x: Any, angle: Any) -> Array:
        e = 1e-3
        x, a = np.asarray(x, float), np.asarray(angle, float)
        return np.cross(self.at(x, a + e) - self.at(x, a - e), self.at(x + e, a) - self.at(x - e, a)) + 1e-12

    def row(self, x: float, pitch: float, low: float = -pi, high: float = pi) -> Array:
        """Angles spaced ``pitch`` metres apart around one station."""
        a = np.linspace(low, high, 400)
        run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(self.at(x, a), axis=0), axis=1))))
        return np.interp(np.arange(pitch / 2, run[-1], pitch), run, a)

    def side_angle(self, x: float, z: float) -> float:
        """Port angle whose skin lies at height ``z``."""
        a = np.linspace(0, pi, 600)
        return float(np.interp(-z, -self.at(x, a)[:, 2], a))


# Propellers -----------------------------------------------------------------------------------

@dataclass
class Propeller:
    """Blades for slow turning, and an exact shutter exposure of them for flight."""

    hub: bpy.types.Object
    blades: bpy.types.Object
    smear: bpy.types.Object
    radii: Array
    angles: Array
    half_width: Array
    count: int

    def sample(self, turns: float, rpm: float, shutter: float = .02) -> None:
        """Show the propeller at an absolute angle in turns while it runs at ``rpm``.

        Slow blades turn and take the renderer's motion blur. Above about 550 rpm the hub stands still and the
        exposure carries the phase, because transform blur cannot follow most of a turn within one shutter.
        """
        sweep = abs(rpm) / 60 * tau * shutter
        fast = sweep > radians(66)
        phase = turns % 1 * tau
        self.hub.rotation_euler.x = 0. if fast else phase
        self.blades.hide_render = self.blades.hide_viewport = fast
        self.smear.hide_render = self.smear.hide_viewport = not fast
        if not fast:
            return
        # Fraction of the exposure during which some blade covers each point of the disc.
        w, a = self.half_width[:, None], (self.angles[None] - phase) % tau
        cover = np.zeros((len(self.radii), len(self.angles)))
        for k in range(-int(sweep / tau * self.count) - 2, self.count * 2 + int(sweep / tau * self.count) + 3):
            offset = a - k * tau / self.count
            cover += np.clip(np.minimum(offset + w, sweep / 2) - np.maximum(offset - w, -sweep / 2), 0, None)
        cover = np.clip(cover / sweep, 0, 1)
        data = self.smear.data
        data.attributes["cover"].data.foreach_set("value", cover.astype(np.float32).reshape(-1))
        data.update_tag()


def propeller(parent: bpy.types.Object, center: Sequence[float], radius: float, *, count: int = 2, chord: float = .155,
              wood: bpy.types.Material | None = None, tip: bpy.types.Material | None = None,
              sheath: bpy.types.Material | None = None, smear_color: Color = (.16, .062, .022),
              tip_color: Color = (.62, .42, .05), root: float = .10) -> Propeller:
    """Fixed-pitch propeller turning clockwise as the pilot sees it."""
    wood = wood or varnished_wood("Laminated propeller birch", (.50, .26, .10), (.20, .080, .026), grain=(30., 30., 2.2),
                                  layers=.0145)
    tip = tip or paint("Propeller tip enamel", (.62, .40, .035), gloss=.3)
    sheath = sheath or metal("Propeller tip brass", (.60, .40, .15), .25)
    hub = empty("Propeller shaft", parent, Matrix.Translation(center))
    part = Part("Propeller blades", hub)
    r = np.concatenate((np.linspace(root * .3, radius * .9, 40), radius * (1 - .1 * (1 - np.sin(np.linspace(0, pi / 2, 14)[1:])))))
    u = r / radius
    width = chord * np.interp(u, (0, .10, .25, .45, .7, .9, 1), (.60, .60, .86, 1., .90, .66, .52))
    width *= np.sqrt(np.clip(1 - ((u - .93) / .0702).clip(0) ** 2, .003, 1))
    depth = np.interp(u, (0, .10, .22, .45, .7, 1), (.075, .070, .042, .021, .013, .006))
    twist = np.arctan2(radius * 1.55, tau * np.maximum(r, .16 * radius)) * np.interp(u, (0, .1, .2), (.4, .7, 1))
    k = np.linspace(0, tau, 28, endpoint=False)
    c = -np.cos(k) * .5  # Chord fraction from leading (-.5) to trailing edge.
    full = np.sin(k)
    camber = np.where(full > 0, full * .78, full * .22)
    for blade in range(count):
        x = depth[:, None] * camber - width[:, None] * c * np.sin(twist)[:, None]
        y = width[:, None] * c * np.cos(twist)[:, None] + depth[:, None] * camber * np.sin(twist)[:, None]
        ring = np.stack((x, y, np.repeat(r[:, None], len(k), 1)), 2)
        turn = Matrix.Rotation(tau * blade / count, 4, "X")
        band = u > .90
        inner = np.flatnonzero(~band)[-1] + 1
        part.grid(wood, ring[:inner + 1], wrap=True, matrix=turn, flip=True)
        part.grid(tip, ring[inner:], wrap=True, matrix=turn, flip=True, caps=(False, True))
        # Brass sheathing wraps the outer leading edge and is held by small rivets.
        edge = (u > .55) & (u < .985)
        wrap = np.flatnonzero(np.abs((k + pi) % tau - pi) < .8)
        wrap = wrap[np.argsort((k[wrap] + pi) % tau - pi)]
        shell = ring[edge][:, wrap]
        middle = ring[edge].mean(1, keepdims=True)
        out = shell + (shell - middle) / np.linalg.norm(shell - middle, axis=2, keepdims=True) * .0012
        part.grid(sheath, out, matrix=turn, flip=True)
    blades = part.finish(50)
    rows = np.linspace(root * 1.2, radius, 30)
    angles = np.linspace(0, tau, 192, endpoint=False)
    disc = np.stack((np.zeros((len(rows), len(angles))), -np.outer(rows, np.sin(angles)), np.outer(rows, np.cos(angles))), 2)
    s = Shader("Turning propeller exposure")
    cover = Val(s, s.attribute("cover")["Fac"])
    x, y, z = s.xyz(s.coord())
    reach = (y * y + z * z).sqrt() / radius
    color = s.mix(reach.step(.895, .905), smear_color, tip_color)
    back = Val(s, s.node("ShaderNodeNewGeometry").outputs["Backfacing"])
    solid = s.principled(base_color=color, roughness=.42 + back * .2, coat_weight=.4, coat_roughness=.3)
    clear = s.node("ShaderNodeBsdfTransparent")
    mix = s.node("ShaderNodeMixShader")
    s.plug(cover, mix.inputs[0])
    s.plug(clear.outputs[0], mix.inputs[1])
    s.plug(solid, mix.inputs[2])
    veil = Part("Turning propeller exposure", hub)
    veil.grid(s.finish(mix.outputs[0]), disc, wrap=True)
    smear = veil.finish(weld=False)
    smear.data.attributes.new("cover", "FLOAT", "POINT")
    half = .5 * np.interp(rows, r, width * np.cos(twist)) / rows
    return Propeller(hub, blades, smear, rows, angles, half, count)


# The red sport monoplane ----------------------------------------------------------------------

MONO = Hull(
    x=(1.40, .80, .30, -.40, -1.0, -1.8, -2.8, -3.7, -4.335),
    half=(.455, .440, .422, .405, .378, .312, .212, .115, .026),
    top=(.440, .445, .425, .395, .395, .365, .305, .250, .205),
    bottom=(-.480, -.520, -.540, -.545, -.520, -.430, -.290, -.125, -.020),
    middle=(-.020, -.040, -.050, -.050, -.045, -.020, .020, .070, .110),
    power=(2.0, 2.25, 2.45, 2.5, 2.45, 2.35, 2.2, 2.1, 2.0), fabric=-1.14)
MOUTH = (-.47, .55, .772)  # Cockpit opening: centre station, half length, half angle.
WHEEL = (.74, 1.30, -1.17, .29)  # Main wheel centre and radius.
TAILWHEEL = (-4.02, -.50, .10)
WING_BASE = -.455


def mouth(x: Any) -> Array:
    """Half angle of the cockpit opening at each station."""
    u = np.abs((np.asarray(x, float) - MOUTH[0]) / MOUTH[1])
    return MOUTH[2] * np.clip(1 - u**2.5, 0, None) ** (1 / 2.1)


def planform(y: Any) -> tuple[Array, Array, Array, Array]:
    """Leading edge, trailing edge, thickness ratio and height of the wing at each span station."""
    y = np.abs(np.asarray(y, float))
    full = np.interp(y, (0, 3.75, 4.85), (1.74, 1.24, 1.10))
    quarter = np.interp(y, (0, 4.85), (.44, .34))
    round_off = np.sqrt(np.clip(1 - (np.clip(y - 3.75, 0, None) / 1.102) ** 2.3, 0, 1))
    chord = np.maximum(full * round_off, .012)
    middle = quarter - .20 * full
    lead, trail = middle + .45 * chord, middle - .55 * chord
    return lead, trail, np.interp(y, (0, 4.85), (.145, .095)) * (.55 + .45 * round_off), WING_BASE + y * .092


def wing_height(x: float, y: float, upper: bool = True) -> float:
    lead, trail, thick, lift = (float(v) for v in planform(y))
    t = np.clip((lead - x) / (lead - trail), 0, 1)
    top, bottom = section(np.asarray(t), thick, .02)
    return float((top if upper else bottom) * (lead - trail) + lift)


def _fuselage_trim(s: Shader) -> Val:
    x, _, z = s.xyz(s.coord())
    middle = .075 + (x + 1.4) * .012
    half = (x * .021 + .086).max(0.) + (x - .7).max(0.) * .05
    return .5 + (half - abs(z - middle)) / .05


def _wing_trim(s: Shader) -> Val:
    u, v, _ = s.xyz(s.coord("UV"))
    phase = (v / (RIB * 2)).frac() * 2 - 1
    depth = .07 + .25 * (1 - phase * phase).max(0.).sqrt()
    return .5 + (depth - u) / .05


def _wing_relief(s: Shader) -> Val:
    u, v, _ = s.xyz(s.coord("UV"))
    pinked = abs((u / .005).frac() - .5) * .005
    near = (.5 - abs((v / RIB).frac() - .5)) * RIB
    tape = (near + pinked).step(.022, .020) * .40
    knot = abs((u / .055).frac() - .5).step(.09, .02) * near.step(.007, .003) * u.step(.24, .25)
    nose = (u + pinked).step(.052, .050) * .40
    return tape.max(nose) + knot * .9


def _wing_wear(s: Shader) -> Val:
    u, _, _ = s.xyz(s.coord("UV"))
    return u.step(.020, .002) * .36


def _side_soot(s: Shader) -> Val:
    x, _, z = s.xyz(s.coord())
    aft = (.95 - x).max(0.)
    spread = .035 + aft * .055
    off = (z + .53 - aft * .060) / spread
    return (1 / (1 + off * off * off * off)) * x.step(.98, .80) * x.step(-2.2, .3)


def dial(kind: str) -> Any:
    """Draw one instrument face as a square RGB picture."""
    from PIL import Image, ImageDraw, ImageFont

    size, c = 768, 384
    image = Image.new("RGB", (size, size), (14, 14, 15))
    draw = ImageDraw.Draw(image)
    cream = (233, 224, 198)

    def text(x: float, y: float, words: str, height: int, bold: bool = True) -> None:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", height)
        draw.text((x, y), words, font=font, anchor="mm", fill=cream)

    faces = {
        "airspeed": (("60", "80", "100", "120", "140", "160", "180"), "KNOTS", "AIR SPEED", 5, .57),
        "altimeter": (tuple("0123456789"), "FEET x 100", "ALTITUDE", 5, .22),
        "tachometer": (("0", "5", "10", "15", "20", "25", "30"), "R.P.M. x 100", "ENGINE", 5, .72),
        "oil": (("0", "40", "80", "120"), "OIL P.S.I.", "", 4, .62),
        "heat": (("0", "50", "100", "150"), "OIL \u00b0C", "", 5, .55),
        "fuel": (("E", "1/4", "1/2", "3/4", "F"), "FUEL", "", 2, .81),
        "clock": (("12", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11"), "", "", 5, .30),
    }
    if kind == "slip":
        draw.arc((90, 250, 678, 838), 235, 305, fill=cream, width=74)
        draw.ellipse((c - 34, 238, c + 34, 306), fill=(20, 20, 22))
        draw.line((c, 610, c, 330), fill=cream, width=16)
        for x in (180, c, 588):
            draw.rectangle((x - 22, 130, x + 22, 176), fill=cream)
        text(180, 100, "L", 46)
        text(588, 100, "R", 46)
        text(c, 690, "TURN", 40)
    elif kind == "compass":
        for k in range(36):
            x = 20 + k * 21
            draw.line((x, 250, x, 330 if k % 3 else 390), fill=cream, width=6)
        for k, word in enumerate(("33", "N", "3", "6")):
            text(150 + k * 160, 470, word, 100)
    else:
        words, unit, title, minor, value = faces[kind]
        whole = kind in {"altimeter", "clock"}
        begin, sweep = (-90., 360.) if whole else (135., 270.)
        parts = len(words) * minor if whole else (len(words) - 1) * minor
        for k in range(parts + (not whole)):
            a = radians(begin + sweep * k / parts)
            inner = 285 if k % minor == 0 else 318
            draw.line([(c + r * cos(a), c + r * sin(a)) for r in (inner, 350)], fill=cream, width=11 if k % minor == 0 else 5)
        for k, word in enumerate(words):
            a = radians(begin + sweep * k * minor / parts)
            text(c + 232 * cos(a), c + 232 * sin(a), word, 62)
        text(c, 515, unit, 34)
        text(c, 262, title, 30, False)
        if kind == "airspeed":
            draw.arc((26, 26, 742, 742), 205, 330, fill=(72, 140, 66), width=16)
            draw.arc((26, 26, 742, 742), 330, 370, fill=(205, 160, 40), width=16)
        hands = [(value, 300, 15)] if not whole else [(value, 185, 24), (value * 10 % 1, 300, 14)]
        for turn, length, width in hands:
            a = radians(begin + sweep * turn)
            n = (-sin(a), cos(a))
            back = 55
            draw.polygon([(c - back * cos(a) + n[0] * width, c - back * sin(a) + n[1] * width),
                          (c + length * cos(a), c + length * sin(a)),
                          (c - back * cos(a) - n[0] * width, c - back * sin(a) - n[1] * width)], fill=cream)
        draw.ellipse((c - 30, c - 30, c + 30, c + 30), fill=(40, 40, 42))
    return image.resize((256, 256), Image.Resampling.LANCZOS)


def printed(name: str, image: bpy.types.Image, *, rough: float = .6, alpha: bool = False) -> bpy.types.Material:
    """Matt printed face mapped by UV, or a decal when ``alpha`` cuts it out."""
    s = Shader(name)
    out = s.image(image, s.coord("UV"))
    solid = s.principled(base_color=out["Color"], roughness=rough, coat_weight=.4 if alpha else 0., coat_roughness=.12)
    if not alpha:
        return s.finish(solid)
    clear = s.node("ShaderNodeBsdfTransparent")
    mix = s.node("ShaderNodeMixShader")
    worn = s.noise(s.coord(), 45, 8, .7).step(.74, .70)
    s.plug(Val(s, out["Alpha"]) * worn, mix.inputs[0])
    s.plug(clear.outputs[0], mix.inputs[1])
    s.plug(solid, mix.inputs[2])
    return s.finish(mix.outputs[0])


def race_number(number: str = "7") -> bpy.types.Image:
    """Cream disc with a navy ring and number."""
    from PIL import Image, ImageDraw, ImageFont

    big = Image.new("RGBA", (1024, 1024), (196, 178, 140, 0))
    draw = ImageDraw.Draw(big)
    draw.ellipse((24, 24, 1000, 1000), fill=(22, 30, 56, 255))
    draw.ellipse((62, 62, 962, 962), fill=(221, 207, 172, 255))
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 740)
    draw.text((512, 520), number, font=font, anchor="mm", fill=(22, 30, 56, 255))
    return picture("Race number", np.asarray(big.resize((512, 512), Image.Resampling.LANCZOS)))


def airframe_materials() -> dict[str, bpy.types.Material]:
    return {
        "hull": paint("Fuselage dope", RED, mask=_fuselage_trim, line=NAVY, soot=_side_soot),
        "wing": paint("Wing dope", RED, mask=_wing_trim, line=NAVY, height=_wing_relief, wear=_wing_wear, gloss=.26),
        "red": paint("Signal red enamel", RED, gloss=.2),
        "cream": paint("Cream enamel", CREAM, gloss=.24),
        "aluminium": aluminium("Polished sheet aluminium", polish=.72, brushed=.6),
        "dull": aluminium("Dull cast aluminium", polish=.12, oil=.7),
        "steel": metal("Oiled steel", (.30, .30, .31), .30),
        "black iron": metal("Heat-black iron", (.055, .05, .047), .45, dirt=.5),
        "exhaust": metal("Burnt exhaust steel", (.25, .155, .095), .42, dirt=.6),
        "brass": metal("Worn brass", (.62, .42, .16), .24),
        "chrome": metal("Plated trim", (.66, .65, .62), .10, dirt=.12),
        "interior": paint("Cockpit enamel", (.115, .150, .105), gloss=.42),
        "panel": varnished_wood("Walnut instrument board", (.30, .125, .042), (.060, .020, .008), grain=(30., 3.0, 26.)),
        "leather": leather("Oxblood coaming leather", (.120, .030, .014)),
        "tan": leather("Saddle seat leather", (.165, .062, .022), wear=.6),
        "thread": cloth("Waxed linen thread", (.55, .43, .26), thread=.0006),
        "webbing": cloth("Cotton webbing", (.42, .36, .23), thread=.0016),
        "rubber": rubber("Tyre rubber"),
        "bakelite": lacquer("Black bakelite", (.012, .011, .010), .16),
        "crackle": lacquer("Black wrinkle paint", (.018, .018, .018), .42, crackle=1.),
        "knob": lacquer("Red knob", (.40, .016, .010), .18),
        "yellow": lacquer("Yellow knob", (.62, .36, .02), .2),
        "glass": glass("Windscreen perspex"),
        "dial": glass("Instrument glass", (.97, .98, .97), scratches=.3, dust=.02),
        "walk": lacquer("Wing walk grit", (.030, .030, .031), .8, crackle=1.),
        "port": lacquer("Port lamp", (.45, .01, .008), .05),
        "starboard": lacquer("Starboard lamp", (.008, .26, .10), .05),
        "canvas": cloth("Canvas liner", (.30, .25, .155), thread=.0014),
    }


@dataclass
class Monoplane:
    """Moving parts and hand holds of the sport monoplane.

    ``seat`` is the pilot's hip point facing forward. ``stick``, ``throttle`` and the pedals follow
    the controls; on each, local Y runs along the handle toward the thumb and Z points out of the palm.
    ``stance`` is the root's height above ground and its pitch (rotation about Y) resting on three wheels.
    """

    root: bpy.types.Object
    prop: Propeller
    seat: bpy.types.Object
    stick: bpy.types.Object
    throttle: bpy.types.Object
    pedal_l: bpy.types.Object
    pedal_r: bpy.types.Object
    materials: dict[str, bpy.types.Material]
    surfaces: dict[str, tuple[bpy.types.Object, Matrix]] = field(default_factory=dict)
    wheels: list[tuple[bpy.types.Object, float]] = field(default_factory=list)
    column: bpy.types.Object | None = None
    lever: bpy.types.Object | None = None

    @property
    def stance(self) -> tuple[float, float]:
        run = WHEEL[0] - TAILWHEEL[0]
        low_main, low_tail = WHEEL[2] - WHEEL[3], TAILWHEEL[1] - TAILWHEEL[2]
        pitch = -atan2(low_tail - low_main, run)
        # Height of the root when the main tyre touches the ground at this pitch.
        return WHEEL[3] + WHEEL[0] * sin(pitch) - WHEEL[2] * cos(pitch), pitch

    def height(self, pitch: float) -> float:
        """Root height that keeps the main wheels on the ground at any pitch."""
        return WHEEL[3] + WHEEL[0] * sin(pitch) - WHEEL[2] * cos(pitch)

    def sample(self, *, turns: float = 0., rpm: float = 0., roll: float = 0., pitch: float = 0., yaw: float = 0.,
               throttle: float = .7, rolled: float = 0., shutter: float = .02) -> None:
        """Set the propeller and controls.

        ``roll``, ``pitch`` and ``yaw`` are stick and pedal positions from -1 to 1: right, back and right.
        ``turns`` is the propeller's absolute angle in turns, ``rolled`` the ground distance in metres.
        """
        self.prop.sample(turns, rpm, shutter)
        for name, angle in (("aileron_l", roll * .30), ("aileron_r", -roll * .30), ("elevator_l", -pitch * .38),
                            ("elevator_r", -pitch * .38), ("rudder", yaw * .40)):
            obj, rest = self.surfaces[name]
            obj.matrix_local = rest @ Matrix.Rotation(angle, 4, "Y")
        if self.column is not None:
            self.column.rotation_euler = (roll * .22, -pitch * .20, 0)
        if self.lever is not None:
            self.lever.rotation_euler = (0, -.45 + .95 * throttle, 0)
        self.pedal_l.location.x = .12 + yaw * .05
        self.pedal_r.location.x = .12 - yaw * .05
        for wheel, radius in self.wheels:
            wheel.rotation_euler.y = rolled / radius


def _skin(part: Part, mats: dict[str, bpy.types.Material]) -> None:
    """Fuselage cover with the cockpit cut out along a clean edge."""
    lo, hi = MOUTH[0] - MOUTH[1], MOUTH[0] + MOUTH[1]
    ends = MOUTH[1] * (1 - np.cos(np.linspace(0, pi / 2, 30)))
    x = np.concatenate((np.linspace(1.40, hi, 34)[:-1], hi - ends[:-1], (lo + ends)[::-1],
                        np.linspace(lo, -1.32, 10)[1:], np.linspace(-1.32, -4.335, 76)[1:]))
    a = mouth(x)[:, None]
    t = np.linspace(0, 1, 177)[None]
    part.grid(mats["hull"], MONO.at(x[:, None], a + (tau - 2 * a) * t), flip=True, caps=(False, True))
    edge = np.concatenate((lo + ends, hi - ends[::-1][1:]))
    rim = np.concatenate((MONO.at(edge, mouth(edge)), MONO.at(edge[::-1][1:-1], -mouth(edge[::-1][1:-1]))))
    part.tube(mats["leather"], rim + (0, 0, .004), .0165, 14, closed=True)
    # Waxed lacing pulls the leather over the edge.
    run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(rim, axis=0), axis=1))))
    for d in np.arange(.012, run[-1], .026):
        at = np.array([np.interp(d, run, rim[:, k]) for k in range(3)])
        ahead = np.array([np.interp(d + .004, run, rim[:, k]) for k in range(3)]) - at
        ahead /= np.linalg.norm(ahead) + 1e-9
        out = np.cross(ahead, (0, 0, 1))
        turn = np.linspace(-2.2, 1.0, 9)[:, None]
        part.tube(mats["thread"], at + (0, 0, .004) + .0172 * (out * np.sin(turn) + np.array((0, 0, 1)) * np.cos(turn))
                  + ahead * turn * .003, .0013, 5)
    # Lapped cover strips, rivets and quarter-turn fasteners on the metal forward skin.
    for station in (1.16, .66, .26, -1.12):
        angles = np.linspace(-pi, pi, 121)
        part.grid(mats["hull"], np.stack([MONO.at(station + dx, angles, -h) for dx, h in
                                          ((-.0155, -.001), (-.015, .0012), (.015, .0012), (.0155, -.001))]))
        for dx in (-.009, .009):
            ring = MONO.row(station + dx, .026)
            part.studs(mats["red"], MONO.at(station + dx, ring, -.0010), MONO.normal(station + dx, ring), .0030, .0011)
    for angle in (.95, 1.62, 2.35):
        for side in (-1, 1):
            rail = np.linspace(1.36, -1.10, 60)
            part.grid(mats["hull"], np.stack([MONO.at(rail, side * angle + da, -h) for da, h in
                                              ((-.032, -.001), (-.031, .0011), (.031, .0011), (.032, -.001))], 1))
            rail = np.arange(1.34, -1.08, -.030)
            for da in (-.016, .016):
                part.studs(mats["red"], MONO.at(rail, side * angle + da, -.0010),
                           MONO.normal(rail, np.full_like(rail, side * angle + da)), .0028, .0010)
    for side in (-1, 1):  # Engine access door with fasteners, and a louvred panel.
        for x0, a0 in itertools.product(np.linspace(.70, 1.12, 6), (1.05, 1.52)):
            part.studs(mats["steel"], MONO.at(x0, side * a0), MONO.normal(x0, side * a0), .0075, .0018, 12)
        for x0 in np.arange(.74, 1.11, .052):
            base = MONO.at(x0, side * np.linspace(1.72, 2.02, 9))
            out = MONO.normal(np.full(9, x0), side * np.linspace(1.72, 2.02, 9))
            out /= np.linalg.norm(out, axis=1)[:, None]
            rise = np.sin(np.linspace(0, pi, 9))[:, None] ** .5 * .011
            lip = base + out * rise
            part.grid(mats["red"], np.stack((base + (.034, 0, 0), lip * .55 + (base + (.034, 0, 0)) * .45 + out * rise * .35,
                                             lip, base + out * rise * .1)), flip=side < 0)


def _headrest(part: Part, mats: dict[str, bpy.types.Material]) -> None:
    x = np.linspace(-1.045, -3.30, 48)
    u = (x[0] - x) / (x[0] - x[-1])
    a = np.linspace(0, pi, 33)
    half = .125 * (1 - u) ** .62 + .006
    rise = .285 * (1 - u) ** 1.35 + .004
    base = spline(x, MONO.x, MONO.top) - .035
    ring = np.stack((np.repeat(x[:, None], 33, 1), half[:, None] * np.cos(a) * (1 + .22 * (1 - np.sin(a))),
                     (base + .035)[:, None] - .035 * (1 - np.sin(a)) + rise[:, None] * np.sin(a) ** .85), 2)
    part.grid(mats["red"], ring, flip=True)
    sill = np.linspace(ring[0, -1], ring[0, 0], 18)[1:-1]
    front = np.concatenate((ring[0], sill))
    center = front.mean(0) + (0, 0, .02)
    rows = [front] + [center + (front - center) * k + (d, 0, 0) for k, d in ((.985, .012), (.90, .030), (.6, .040), (.25, .043), (.01, .044))]
    part.grid(mats["tan"], np.array(rows), wrap=True)
    seam = center + (front - center) * .93 + (.0255, 0, 0)
    part.tube(mats["leather"], seam, .0045, 8)


def _cowl(part: Part, mats: dict[str, bpy.types.Material], center: float) -> None:
    """Helmeted cowling over nine cylinders, with the engine inside."""
    outer = ((1.235, .555), (1.30, .572), (1.42, .586), (1.60, .594), (1.78, .592), (1.94, .578), (2.06, .553), (2.15, .520),
             (2.205, .484), (2.226, .452), (2.222, .428), (2.19, .410), (2.12, .402), (2.0, .405))
    key = np.array(outer)
    path = smooth_path(np.column_stack((key, np.zeros(len(key)))), 5)[:, :2]
    a = np.linspace(0, tau, 271)[:-1]
    x, r = path[:, :1], path[:, 1:]
    outside = np.arange(len(path))[:, None] < len(path) * .58
    lobe = (np.abs((a / tau * 9 + .5) % 1 - .5) / 9 * tau)[None]
    along = np.clip((x - 1.36) / .62, 0, 1)
    blister = .030 * np.exp(-np.abs(lobe / .105) ** 2.6 * (1 + 1.2 * (1 - along))) * np.sin(pi * along**1.35) ** 1.2 * outside
    ring = np.stack((np.repeat(x, len(a), 1), (r + blister) * -np.sin(a), center + (r + blister) * np.cos(a)), 2)

    def nose(s: Shader) -> Val:
        px, py, pz = s.xyz(s.coord())
        angle = s.math("ARCTAN2", py, pz - center)
        wave = abs((angle * 4.5).sin())
        return .5 + (px - 2.075 + wave * .10) / .05

    def wear(s: Shader) -> Val:
        return s.xyz(s.coord())[0].step(2.14, 2.23) * .38

    def oil(s: Shader) -> Val:
        px, _, pz = s.xyz(s.coord())
        return px.step(1.75, 1.25) * .22 + pz.step(-.25, -.60) * .35

    part.grid(paint("Cowl enamel", RED, mask=nose, line=NAVY, wear=wear, soot=oil, gloss=.18), ring, wrap=True)
    # Dzus fasteners and a hinge line split the cowl into panels.
    for angle in (pi / 9, pi / 9 + tau / 3, pi / 9 + 2 * tau / 3):
        xs = np.linspace(1.27, 2.05, 40)
        rs = np.interp(xs, path[: len(path) // 2, 0], path[: len(path) // 2, 1])
        for da in (-.012, .012):
            strip = np.stack((xs, -rs * sin(angle + da), center + rs * cos(angle + da)), 1)
            part.tube(mats["red"], strip, .0016, 6)
        pick = slice(2, None, 5)
        at = np.stack((xs, -rs * sin(angle + .03), center + rs * cos(angle + .03)), 1)[pick]
        part.studs(mats["steel"], at, np.tile((0, -sin(angle), cos(angle)), (len(at), 1)), .0075, .0018, 12)
    axis = Matrix.Translation((0, 0, center))
    dull, steel, iron = mats["dull"], mats["steel"], mats["black iron"]
    part.lathe(iron, ((1.42, .0), (1.42, .565), (1.44, .565), (1.44, .0)), 48, axis)
    part.lathe(dull, ((1.52, .0), (1.52, .20), (1.62, .215), (1.98, .215), (2.02, .19), (2.10, .165), (2.18, .11), (2.24, .085),
                      (2.30, .078), (2.30, 0)), 48, axis)
    part.lathe(steel, ((2.02, .178), (2.022, .205), (2.034, .205), (2.036, .17)), 48, axis)
    part.studs(steel, [(2.036, -.192 * sin(k * tau / 18), center + .192 * cos(k * tau / 18)) for k in range(18)],
               np.tile((1., 0, 0), (18, 1)), .0085, .008, 6)
    ring_a = np.arange(48) * tau / 48
    part.tube(mats["brass"], np.stack((np.full(48, 2.055), -.245 * np.sin(ring_a), center + .245 * np.cos(ring_a)), 1), .012, 10, closed=True)
    for k in range(9):
        turn = axis @ Matrix.Rotation(tau * k / 9, 4, "X")
        up = turn @ Matrix.Translation((1.80, 0, .20)) @ Matrix.Rotation(-pi / 2, 4, "Y")
        fins: list[tuple[float, float]] = [(0., .072), (.014, .072)]
        for j in range(17):
            z = .018 + j * .0098
            fins += [(z, .066), (z + .001, .096 + .008 * (j > 9)), (z + .0032, .096 + .008 * (j > 9)), (z + .0042, .066)]
        part.lathe(iron, [*fins, (.188, .07), (.196, .104), (.222, .098), (.246, .070), (.252, 0)], 28, up)
        for side in (-1, 1):
            box = turn @ Matrix.Translation((1.83 if side > 0 else 1.75, side * .045, .455))
            part.block(dull, (.105, .046, .042), box @ Matrix.Rotation(side * .3, 4, "X"), .010)
            part.tube(mats["chrome"], [turn @ Vector(p) for p in ((2.00, side * .060, .205), (1.93, side * .052, .33), (1.865, side * .047, .445))], .0085, 10)
            part.tube(mats["bakelite"], [turn @ Vector(p) for p in
                                         ((2.055, side * .02, .245), (2.02, side * .05, .30), (1.93, side * .082, .37), (1.86, side * .078, .425))],
                      .0042, 6, smooth=5)
    for side in (-1, 1):
        # Collector pipe leaves the cowl gap low on each side.
        pipe = [(1.34, side * .30, center - .42), (1.24, side * .36, center - .47), (1.12, side * .40, center - .515), (1.00, side * .425, center - .545)]
        part.tube(mats["exhaust"], pipe, (.036, .038, .038, .037), 20, smooth=6)
        mouth_end = frame((-.12, side * .025, -.030), (0, 1, 0), pipe[-1])
        part.lathe(mats["black iron"], ((.0005, .037), (.0008, .0335), (-.05, .033), (-.06, 0)), 20, mouth_end)


def _wing(root: bpy.types.Object, mats: dict[str, bpy.types.Material], rig: Monoplane) -> None:
    part = Part("Wing", root)
    bay = (2.17, 4.185)
    hinge = .765
    ribs = np.arange(0, 3.72, RIB / 6)
    span = np.unique(np.concatenate(((.352,), ribs[ribs > .36], 3.72 + 1.13 * np.sin(np.linspace(0, pi / 2, 34)), np.array(bay), np.array(bay) + (.002, -.002))))
    lead, trail, thick, lift = planform(span)
    inside = (span > bay[0] + .001) & (span < bay[1] - .001)
    skin, uv = foil(span, lead, trail, thick, lift=lift, stop=np.where(inside, hinge, 1.), sag=.0050)
    move = span[(span >= bay[0] + .012) & (span <= bay[1] - .012)]
    al, at, ath, alift = planform(move)
    flap, flap_uv = foil(move, al, at, ath, lift=alift, start=hinge + .012, sag=.0025)
    for side, name in ((1, "aileron_l"), (-1, "aileron_r")):
        part.grid(mats["wing"], mirror(skin, side), wrap=True, uv=uv, caps=(False, True), flip=side > 0)
        ends = []
        for y in (move[0], move[-1]):
            l, t, _, z = (float(v) for v in planform(y))
            ends.append(Vector((l - (hinge + .02) * (l - t), side * y, z)))
        rest = Matrix.Translation(ends[0]) @ Matrix((((ends[1] - ends[0]).normalized() * side).cross(Vector((0, 0, 1))).normalized(),
                                                     (ends[1] - ends[0]).normalized() * side,
                                                     Vector((0, 0, 1)))).transposed().to_4x4()
        rest = Matrix.Translation(rest.translation) @ rest.to_3x3().to_quaternion().to_matrix().to_4x4()
        surface = Part(name, root, rest)
        surface.grid(mats["wing"], mirror(flap, side), wrap=True, uv=flap_uv, caps=(True, True), flip=side > 0, matrix=rest.inverted())
        rig.surfaces[name] = (surface.finish(), rest)
        for y in (2.45, 3.18, 3.9):  # Hinge brackets.
            l, t, _, _ = (float(v) for v in planform(y))
            x = l - hinge * (l - t)
            part.block(mats["steel"], (.055, .008, .014), Matrix.Translation((x, side * y, wing_height(x, y, False) - .002)), .003)
        _fillet(part, mats, side)
        # Non-slip walkway beside the cockpit.
        xs, ys = np.linspace(.36, -.82, 40), np.linspace(.62, .86, 8)
        if side > 0:
            top = np.array([[(x, y, wing_height(x, y) + .0012) for y in ys] for x in xs])
            part.grid(mats["walk"], top, flip=False)
        for low, high, radius in (((.40, 2.62), (.31, .37), .0032), ((-.28, 2.56), (-.12, .37), .0032)):
            z = wing_height(low[0], low[1]) - .004
            top_angle = MONO.side_angle(high[0], .20)
            hook = MONO.at(high[0], side * top_angle)
            foot = np.array((low[0], side * low[1], z))
            part.tube(mats["steel"], [foot, hook], radius, 8, flat=.4)
            for end, other in ((foot, hook), (hook, foot)):
                toward = (other - end) / np.linalg.norm(other - end)
                part.tube(mats["steel"], [end + toward * .01, end + toward * .115], (.0062, .0045), 10)
                part.block(mats["steel"], (.034, .008, .018), Matrix.Translation(end + toward * .012), .003)
        l, t, _, z = (float(v) for v in planform(4.62))
        lamp = Matrix.Translation(((l + t) / 2 + .10, side * 4.66, z + .032))
        part.ball(mats["port" if side > 0 else "starboard"], (.042, .020, .018), lamp, 16)
        part.lathe(mats["chrome"], ((-.052, .001), (-.05, .016), (.035, .024), (.050, .012), (.052, .001)), 16,
                   lamp @ Matrix.Translation((0, 0, -.012)))
        _gear(part, mats, rig, side)
    low = planform(3.35)
    x0, z0 = float(low[0]), wing_height(float(low[0]) - .15, 3.35, False)
    part.tube(mats["chrome"], [(x0 - .2, 3.35, z0 + .01), (x0 - .19, 3.35, z0 - .07), (x0 - .1, 3.35, z0 - .085), (x0 + .20, 3.35, z0 - .085)], .0075, 10, smooth=6)
    # Race number on the upper port and lower starboard panels.
    decal = printed("Wing number", race_number(), alpha=True)
    size = .50
    for side, upper, y0 in ((1, True, 1.62), (-1, False, 1.75)):
        u = np.linspace(-1, 1, 21)
        x0 = float(np.mean(planform(y0)[:2])) - .10
        grid = np.array([[(x0 + a * size, side * (y0 + b * size), wing_height(x0 + a * size, y0 + b * size, upper) + (.0022 if upper else -.0022))
                          for b in u] for a in u])
        across = np.stack(np.meshgrid(.5 + .5 * u, .5 - .5 * u, indexing="ij"), 2)[..., ::-1]
        part.grid(decal, grid, uv=across, flip=not upper)
    part.finish(50)


def _fillet(part: Part, mats: dict[str, bpy.types.Material], side: int) -> None:
    """Sweep the wing root into the fuselage with a radius that grows aft."""
    lead, trail, _, _ = (float(v) for v in planform(.45))
    rows = []
    for x in np.linspace(lead - .01, trail - .62, 46):
        past = np.clip((trail - x) / .62, 0, 1)
        r = float(np.interp(x, (trail - .1, .2, lead), (.21, .11, .025))) * (1 - past**1.6) + .001
        floor = max(x, trail + .004)
        z = wing_height(floor, .42 + r)
        wall = float(MONO.at(x, MONO.side_angle(x, z))[1])
        a = np.array((x, wall + r, wing_height(floor, wall + r) + .0012))
        b = np.array((x, wall - .004, wing_height(floor, wall)))
        up = MONO.at(x, MONO.side_angle(x, z + r))
        c = up + (0, .0010, 0)
        t = np.linspace(0, 1, 12)[:, None]
        rows.append((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c)
    part.grid(mats["red"], mirror(np.array(rows), side), flip=side > 0)


def tyre(part: Part, mats: dict[str, bpy.types.Material], radius: float, width: float, *, spokes: bool = False,
         matrix: Matrix | None = None) -> None:
    """Balloon tyre, rim and hub turning about local Y."""
    axis = (matrix or IDENTITY) @ Matrix.Rotation(pi / 2, 4, "Z")
    a = np.linspace(-2.45, 2.45, 27)
    bead = radius - width * .98
    x = np.sin(a) * width * .5
    r = bead + (radius - bead) * (.52 + .48 * np.cos(a))
    n = 96
    ang = np.arange(n) * tau / n
    # Ribbed tread with cross sipes.
    tread = np.clip(1 - np.abs(a) / .95, 0, 1)[:, None]
    groove = .0035 * (np.abs(((x[:, None] + width) / (width * .16)) % 1 - .5) < .14) * (tread > 0)
    sipe = .0030 * ((np.arange(n) % 4 == 0)[None] & (np.abs(a)[:, None] > .35)) * (tread > 0)
    rr = r[:, None] - groove - sipe
    part.grid(mats["rubber"], np.stack((np.repeat(x[:, None], n, 1), rr * np.cos(ang), rr * np.sin(ang)), 2), wrap=True, flip=True, matrix=axis)
    rim = bead + .012
    disc = ((-.40, rim), (-.385, rim - .018), (-.30, rim - .035), (-.26, rim * .55), (-.33, rim * .40), (-.42, rim * .26), (-.42, .001))
    part.lathe(mats["dull" if spokes else "cream"], [(-w * width, q) for w, q in disc][::-1], 48, axis)
    part.lathe(mats["dull" if spokes else "cream"], [(w * width, q) for w, q in disc], 48, axis)


def _gear(part: Part, mats: dict[str, bpy.types.Material], rig: Monoplane, side: int) -> None:
    cx, cy, cz, radius = WHEEL
    z = np.array((-.345, -.52, -.80, -.94, -1.04, -1.14, -1.24, -1.31, -1.345))
    fine = np.linspace(0, 1, 40)
    levels = np.interp(fine, np.linspace(0, 1, len(z)), z)
    front = spline(levels, z, (.86, .92, .97, 1.02, 1.08, 1.115, 1.10, 1.05, .985))
    back = spline(levels, z, (.18, .22, .27, .25, .20, .155, .165, .21, .27))
    half = spline(levels, z, (.070, .070, .072, .088, .108, .118, .116, .104, .088))
    k = np.linspace(0, tau, 49)[:-1]
    t = .5 - .5 * np.cos(k)
    shape = section(t, 1., 0.)[0] / .5
    rows = np.stack((front[:, None] - (front - back)[:, None] * t, side * cy + half[:, None] * shape * np.sign(np.sin(k)) * 1.0,
                     np.repeat(levels[:, None], len(k), 1)), 2)
    part.grid(mats["red"], rows, wrap=True)
    part.grid(mats["interior"], (rows[-10:] - (.62, side * cy, 0)) * (.985, .95, 1) + (.62, side * cy, .006), wrap=True, flip=True)
    seam = rows[17]
    outward = np.where(seam[::3, 1] < side * cy, -1., 1.)      # the rivets at the leading and trailing edge lie on the centre
    part.studs(mats["steel"], seam[::3], np.stack((np.zeros(16), outward, np.zeros(16)), 1), .005, .0015)
    wheel = Part("Main wheel", rig.root, Matrix.Translation((cx, side * cy, cz)))
    tyre(wheel, mats, radius, .165)
    rig.wheels.append((wheel.finish(), radius))


def _tail(root: bpy.types.Object, mats: dict[str, bpy.types.Material], rig: Monoplane) -> None:
    part = Part("Tail", root)
    size, z0, middle = 1.46, .155, -3.88
    y = np.concatenate((np.linspace(.0, .95, 20), .95 + (size - .95) * np.sin(np.linspace(0, pi / 2, 18)[1:])))
    swell = np.sqrt(np.clip(1 - (y / (size * 1.001)) ** 2.6, 0, 1))
    lead, trail = middle + .50 * swell, middle - .52 * swell - .02
    skin, uv = foil(y, lead, trail, .075, camber=0., lift=z0, stop=.52, count=18)
    tip_mask = paint("Tail tip dope", RED, gloss=.25, mask=lambda s: .5 + (abs(s.xyz(s.coord("UV"))[1]) - 1.16) / .05,
                     line=NAVY, height=_wing_relief, wear=_wing_wear)
    for side, name in ((1, "elevator_l"), (-1, "elevator_r")):
        part.grid(tip_mask, mirror(skin, side), wrap=True, uv=uv, caps=(False, True), flip=side > 0)
        keep = (y > .13) & (y < size * .985)
        flap, flap_uv = foil(y[keep], lead[keep], trail[keep], .075, camber=0., lift=z0, start=.535, count=14)
        rest = Matrix.Translation((middle - .03, 0, z0))
        surface = Part(name, root, rest)
        surface.grid(tip_mask, mirror(flap, side), wrap=True, uv=flap_uv, caps=(True, True), flip=side > 0, matrix=rest.inverted())
        rig.surfaces[name] = (surface.finish(), rest)
        for x, h in ((-3.62, .82), (-3.90, .82)):
            part.tube(mats["steel"], [(x, side * .92, z0), (x - .02, 0, h)], .0024, 6)
            part.tube(mats["steel"], [(x, side * .92, z0), (x, side * .10, -.10)], .0024, 6)
    # Fin and rudder use the span axis for height.
    top = 1.17
    h = np.concatenate((np.linspace(.12, .78, 16), .78 + (top - .78) * np.sin(np.linspace(0, pi / 2, 18)[1:])))
    swell = np.sqrt(np.clip(1 - (np.clip(h - .30, 0, None) / (top - .298)) ** 2.4, 0, 1))
    hinge = -4.36
    lead = hinge + .02 + .62 * swell * np.interp(h, (.12, .5, top), (1.35, 1.05, .85))
    trail = hinge - .44 * swell * np.interp(h, (.12, .45, top), (.80, 1., 1.)) - .015
    cut = (lead - hinge) / (lead - trail)
    low = np.concatenate((np.linspace(-.03, .11, 6), h))
    low_lead, low_trail = (np.concatenate((np.full(6, v[0]), v)) for v in (lead, trail))
    low_trail[:6] += np.linspace(.11, .0, 6) ** 1.4 * 1.6
    low_cut = (low_lead - hinge) / (low_lead - low_trail)
    skin, uv = foil(h, lead, trail, .080, camber=0., stop=np.clip(cut, .05, 1) - .012, count=18)
    flap, flap_uv = foil(low, low_lead, low_trail, .080, camber=0., start=np.clip(low_cut, .05, 1) + .012, count=16)
    stand = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    fin_mask = paint("Fin dope", RED, gloss=.25, mask=lambda s: .5 + (s.xyz(s.coord("UV"))[1] - .93) / .05, line=NAVY,
                     height=_wing_relief, wear=_wing_wear)
    part.grid(fin_mask, skin, wrap=True, uv=uv, caps=(True, True), matrix=stand, flip=True)
    rest = Matrix.Translation((hinge, 0, 0)) @ stand
    surface = Part("rudder", root, rest)
    surface.grid(fin_mask, flap, wrap=True, uv=flap_uv, caps=(True, True), matrix=rest.inverted() @ stand, flip=True)
    rig.surfaces["rudder"] = (surface.finish(), rest)
    # Leaf-spring tail wheel.
    tx, tz, tr = TAILWHEEL
    part.tube(mats["steel"], [(-3.55, 0, -.16), (-3.75, 0, -.25), (-3.92, 0, -.34), (-3.99, 0, -.385)], (.020, .019, .017, .015), 10, smooth=5, flat=.4)
    for side in (-1, 1):
        part.block(mats["dull"], (.030, .006, .15), Matrix.Translation((tx, side * .034, tz + .065)), .003)
    part.block(mats["dull"], (.05, .075, .012), Matrix.Translation((tx, 0, tz + .135)), .003)
    small = Part("Tail wheel", root, Matrix.Translation((tx, 0, tz)))
    tyre(small, mats, tr, .058, spokes=True)
    rig.wheels.append((small.finish(), tr))
    decal = printed("Tail number", race_number(), alpha=True)
    u = np.linspace(-1, 1, 19)
    for side in (-1, 1):
        x0, z1, size = -2.02, .005, .215
        grid = np.array([[MONO.at(x0 + a * size, side * MONO.side_angle(x0 + a * size, z1 + b * size), -.0022) for b in u] for a in u])
        across = np.stack(np.meshgrid(.5 - side * .5 * u, .5 + .5 * u, indexing="ij"), 2)
        part.grid(decal, grid, uv=across, flip=side < 0)
    part.finish(50)


def _windscreen(part: Part, mats: dict[str, bpy.types.Material]) -> None:
    """Three flat panes in a riveted frame."""
    def on_hull(x: float, y: float) -> Vector:
        a = np.linspace(0, pi / 2, 300)
        points = MONO.at(x, a)
        return Vector((x, y, float(np.interp(abs(y), points[:, 1], points[:, 2])) + .004))

    base = [on_hull(-.045, .318), on_hull(.275, .150), on_hull(.275, -.150), on_hull(-.045, -.318)]
    top = [Vector((-.150, .275, .585)), Vector((.105, .135, .690)), Vector((.105, -.135, .690)), Vector((-.150, -.275, .585))]
    for k in range(3):
        a, b, c, d = base[k], base[k + 1], top[k + 1], top[k]
        rows = np.array([[tuple(a.lerp(b, u).lerp(d.lerp(c, u), v)) for u in np.linspace(0, 1, 7)] for v in np.linspace(0, 1, 7)])
        for i, u in enumerate(np.linspace(0, 1, 7)):  # The sill follows the curved deck.
            rows[0, i] = tuple(on_hull(rows[0, i, 0], rows[0, i, 1]))
        part.grid(mats["glass"], rows)
        sill = [tuple(p) for p in rows[0]]
        part.tube(mats["aluminium"], sill, .0075, 8, flat=.55)
        part.tube(mats["rubber"], np.array(sill) - (0, 0, .004), .0095, 8, flat=.5)
        part.tube(mats["aluminium"], [d, c], .0062, 8)
    for k in range(4):
        part.tube(mats["aluminium"], [base[k], top[k]], .0068, 8, flat=.7)
        direction = (top[k] - base[k]).normalized()
        out = Vector((1, .9 * np.sign(top[k].y), .3)).normalized()
        out = (out - direction * out.dot(direction)).normalized()
        at = np.array([base[k].lerp(top[k], t) + out * .0055 for t in np.linspace(.06, .94, 8)])
        part.studs(mats["steel"], at, np.tile(out, (len(at), 1)), .0026, .0014)


def _cockpit(root: bpy.types.Object, mats: dict[str, bpy.types.Material], rig: Monoplane) -> None:
    part = Part("Cockpit", root)
    x = np.linspace(.36, -1.10, 40)
    a = np.linspace(.30, tau - .30, 73)[None]
    lining = MONO.at(x[:, None], np.maximum(mouth(x)[:, None] - .02, .0) * (1 - a / pi) + a, .024)
    part.grid(mats["interior"], lining)
    for station in (.36, -1.10):
        ring = MONO.at(station, np.linspace(0, tau, 60, endpoint=False), .022)
        part.add(mats["interior"], ring, [list(range(60)) if station > 0 else list(range(60))[::-1]])
    frame_paint = mats["interior"]
    for side in (-1, 1):
        for z, radius in ((.215, .0115), (-.30, .0115)):
            rail = [MONO.at(s, side * MONO.side_angle(s, z), .040) for s in np.linspace(.33, -1.06, 12)]
            part.tube(frame_paint, rail, radius, 10)
        for s0, s1 in ((.30, .02), (.02, -.36), (-.36, -.72), (-.72, -1.04)):
            low, high = (MONO.at(s, side * MONO.side_angle(s, z), .040) for s, z in ((s0, -.30), (s1, .215)))
            part.tube(frame_paint, [low, high], .0085, 8)
            part.tube(frame_paint, [MONO.at(s1, side * MONO.side_angle(s1, -.30), .040), high], .0095, 8)
        # Rudder and trim cables run along the wall.
        cable = [MONO.at(s, side * MONO.side_angle(s, -.12), .058) for s in np.linspace(.2, -1.05, 8)]
        part.tube(mats["steel"], cable, .0016, 5)
    part.block(varnished_wood("Cockpit floor ply", grain=(2.5, 30., 30.)), (1.36, .74, .012), Matrix.Translation((-.36, 0, -.292)), .002)
    # Bucket seat, pleated cushions and lap strap.
    y = np.linspace(-1, 1, 41)
    path = smooth_path([(-.965, 0, .30), (-.950, 0, .16), (-.915, 0, -.02), (-.86, 0, -.125), (-.72, 0, -.155), (-.48, 0, -.145), (-.36, 0, -.115)], 8)
    shell = np.array([[(p[0] + .07 * abs(v) ** 3 * (p[2] > -.1), .235 * v,
                        p[2] + .075 * abs(v) ** 4 * min(1., max(0., (.12 - p[2]) * 6)) - .09 * abs(v) ** 5 * max(0., p[2] / .30))
                       for v in y] for p in path])
    part.grid(mats["aluminium"], shell - (.012, 0, .014))
    along = np.linspace(0, 1, len(path))
    normal = np.gradient(path, axis=0)
    normal = np.stack((-normal[:, 2], np.zeros(len(path)), normal[:, 0]), 1)
    normal *= -np.sign(normal[:, :1] + 1e-9) * np.sign(normal[:, :1] + 1e-9) / np.linalg.norm(normal, axis=1)[:, None]
    pleat = .018 + .017 * np.abs(np.cos(y * pi * 3.5)) ** .55
    ends = np.clip(np.minimum(along, 1 - along) / .035, 0, 1) ** .5 * np.clip(np.abs(along - .47) / .05, .35, 1) ** .5
    puff = pleat[None] * ends[:, None] * np.sqrt(np.clip(1 - np.abs(y) ** 9, 0, 1))
    part.grid(mats["tan"], shell - normal[:, None] * puff[..., None])
    for side in (-1, 1):
        strap = [(-.93, side * .235, -.03), (-.80, side * .23, .01), (-.68, side * .20, .045), (-.60, side * .13, .05), (-.555, side * .10, .00), (-.52, side * .09, -.07)]
        p = smooth_path(strap, 6)
        width = np.array((.020, 0, .008))
        part.grid(mats["webbing"], np.stack((p - width, p + width), 1))
        part.grid(mats["webbing"], np.stack((p - width, p + width), 1) + (0, 0, -.002), flip=True)
        part.block(mats["chrome"], (.045, .05, .004), Matrix.Translation(p[-9]) @ Matrix.Rotation(.4, 4, "Y"), .0015)
    _panel(part, mats)
    # Stick, throttle and pedals hang on their own pivots.
    column = empty("Control column pivot", root, Matrix.Translation((-.20, 0, -.275)))
    stick = Part("Control column", column)
    stick.lathe(mats["black iron"], ((-.02, .0), (-.02, .040), (.02, .034), (.045, .017), (.05, .0)), 24, Matrix.Rotation(-pi / 2, 4, "Y"))
    stick.tube(mats["steel"], [(0, 0, 0), (.004, 0, .13), (-.012, 0, .25), (-.030, 0, .31)], .0115, 14, smooth=5)
    grip_axis = Vector((-.24, 0, 1)).normalized()
    grip = Matrix.Translation((-.030, 0, .31)) @ grip_axis.to_track_quat("X", "Y").to_matrix().to_4x4()
    stick.lathe(mats["bakelite"], ((-.012, .012), (-.010, .0185), (.0, .0175), (.015, .0160), (.030, .0172), (.045, .0158), (.060, .0172), (.075, .0160),
                                   (.092, .0178), (.112, .0190), (.124, .0165), (.130, .0085), (.131, .0)), 24, grip)
    stick.lathe(mats["knob"], ((.128, .0065), (.135, .0062), (.137, .004), (.1375, 0)), 16, grip)
    stick.finish()
    hold = Matrix.Translation(Vector((-.030, 0, .31)) + grip_axis * .058) @ Matrix((Vector((0, 1, 0)).cross(Vector((0, 0, 1))), grip_axis, Vector((0, 1, 0)))).transposed().to_4x4()
    rig.column, rig.stick = column, empty("Stick grip", column, hold)
    quadrant = Matrix.Translation((-.13, .315, .085))
    part.block(mats["crackle"], (.15, .030, .085), quadrant, .010)
    for k, (key, angle) in enumerate((("yellow", .15), ("knob", .30))):
        base = quadrant @ Matrix.Translation((-.03 + .0 * k, -.020 - .014 * (k + 1), 0)) @ Matrix.Rotation(angle, 4, "Y")
        part.block(mats["steel"], (.007, .003, .12), base @ Matrix.Translation((0, 0, .05)), .001)
        part.ball(mats[key], (.012, .012, .012), base @ Matrix.Translation((0, 0, .113)), 16)
    lever = empty("Throttle pivot", root, quadrant @ Matrix.Translation((0, -.024, 0)))
    arm = Part("Throttle lever", lever)
    arm.block(mats["steel"], (.010, .004, .13), Matrix.Translation((0, 0, .062)), .0015)
    arm.lathe(mats["bakelite"], ((-.030, .0), (-.029, .010), (-.020, .0145), (.012, .0145), (.022, .010), (.024, .0)), 20,
              Matrix.Translation((0, -.022, .128)) @ Matrix.Rotation(pi / 2, 4, "Z"))
    arm.finish()
    rig.lever = lever
    rig.throttle = empty("Throttle grip", lever, Matrix.Translation((0, -.022, .128)) @ Matrix(((0, 0, 1), (0, -1, 0), (1, 0, 0))).to_4x4())
    for side, name in ((1, "pedal_l"), (-1, "pedal_r")):
        pedal = getattr(rig, name)
        bar = Part("Rudder pedal", pedal)
        bar.tube(mats["steel"], [(.015, -.055, -.015), (.015, .055, -.015)], .009, 10)
        bar.block(mats["dull"], (.008, .095, .10), Matrix.Translation((.018, 0, .03)), .003)
        bar.tube(mats["steel"], [(.02, 0, -.02), (.05, 0, -.13)], .008, 8)
        bar.finish()
    # Folded chart in a canvas pocket on the starboard wall.
    pocket = MONO.at(-.42, -MONO.side_angle(-.42, .02), .050)
    wall = Matrix.Translation(pocket) @ Matrix.Rotation(.06, 4, "X")
    part.block(mats["canvas"], (.26, .012, .17), wall, .005)
    part.block(printed("Folded chart", chart()), (.20, .006, .19), wall @ Matrix.Translation((.01, .002, .055)) @ Matrix.Rotation(.05, 4, "Y"), .001)
    part.finish()


def chart() -> bpy.types.Image:
    """Invented sea chart of the island."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (512, 512), (214, 205, 176))
    draw = ImageDraw.Draw(image)
    rng = np.random.default_rng(8)
    for k in range(7, 0, -1):
        a = np.linspace(0, tau, 80, endpoint=False)
        r = 22 * k + 12 * np.sin(3 * a + 1) + 9 * np.sin(5 * a) + rng.normal(0, 1.2, 80)
        points = [(256 + 1.4 * q * cos(t), 260 + q * sin(t)) for q, t in zip(r, a, strict=True)]
        draw.polygon(points, fill=(196, 178, 118) if k < 4 else (170, 196, 194), outline=(92, 100, 96))
    for k in range(0, 512, 64):
        draw.line((k, 0, k, 512), fill=(150, 146, 130))
        draw.line((0, k, 512, k), fill=(150, 146, 130))
    draw.line((40, 470, 250, 300), fill=(150, 30, 24), width=5)
    return picture("Island chart", np.asarray(image))


def _panel(part: Part, mats: dict[str, bpy.types.Material]) -> None:
    """Walnut board with working-looking dials facing the pilot."""
    x = .115
    angles = np.linspace(-1.42, 1.42, 61)
    rim = MONO.at(x, angles, .030)
    low = np.array([(x, y, -.035 - .03 * cos(y * 4)) for y in np.linspace(rim[-1, 1], rim[0, 1], 16)])
    outline = np.concatenate((rim, low))
    back = len(outline)
    # A slight rake lets the light reach the dials.
    lean = np.array((.10, 0, 0)) * (outline[:, 2:3] - .15)
    part.add(mats["panel"], outline + lean, [list(range(back))], [(p[1], p[2]) for p in outline])
    part.tube(mats["leather"], (rim + lean[:61]) * (1, 1, 1) - (.004, 0, 0), .010, 10)
    face = Matrix.Rotation(atan2(.10, 1), 4, "Y")
    row = (("airspeed", .118, .235, .050), ("altimeter", -.118, .235, .050), ("tachometer", .0, .150, .050),
           ("slip", .0, .272, .040), ("oil", .232, .150, .031), ("heat", -.232, .150, .031), ("fuel", .225, .065, .031), ("clock", -.225, .065, .031))
    for kind, y, z, radius in row:
        at = Matrix.Translation((x + .10 * (z - .15), y, z)) @ face @ Matrix.Rotation(pi, 4, "Z")
        part.lathe(mats["bakelite"], ((-.004, radius * 1.16), (.004, radius * 1.16), (.009, radius * 1.10), (.010, radius * 1.02), (.003, radius)), 40, at)
        dial_uv = [(.5 - .5 * cos(k * tau / 40), .5 + .5 * sin(k * tau / 40)) for k in range(40)]
        disc = [(.0012, radius * cos(k * tau / 40), radius * sin(k * tau / 40)) for k in range(40)]
        part.add(printed(f"Dial {kind}", picture(f"Dial {kind}", np.asarray(dial(kind)))), disc, [list(range(40))],
                 [(1 - u, v) for u, v in dial_uv], at)
        part.add(mats["dial"], [(.0065, p[1], p[2]) for p in disc], [list(range(40))], None, at)
        part.studs(mats["steel"], [at @ Vector((.001, radius * 1.28 * cos(q), radius * 1.28 * sin(q))) for q in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4)],
                   np.tile(at.to_3x3() @ Vector((1, 0, 0)), (4, 1)), .0042, .0022, 10)
    for k in range(5):
        base = Matrix.Translation((x - .004, -.11 + k * .055, .055)) @ face
        part.lathe(mats["chrome"], ((-.004, .0), (-.004, .0075), (.001, .0085), (.002, .0)), 16, base)
        part.tube(mats["chrome"], [base @ Vector((-.002, 0, 0)), base @ Vector((-.022, 0, .010 if k % 2 else -.010))], (.0026, .0042), 8)
    # Liquid compass on the coaming ahead of the pilot.
    bowl = Matrix.Translation((.115, 0, .463))
    part.lathe(mats["crackle"], ((-.036, .0), (-.036, .036), (.020, .040), (.030, .034), (.031, 0)), 28, bowl)
    face_image = printed("Compass card", picture("Compass card", np.asarray(dial("compass"))))
    part.add(face_image, [(-.0365, y * .028, z * .026) for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [[0, 3, 2, 1]],
             [(1, 0), (1, 1), (0, 1), (0, 0)], bowl)
    part.block(mats["crackle"], (.05, .036, .045), Matrix.Translation((.118, 0, .425)), .004)


def monoplane() -> Monoplane:
    """Single-seat, open-cockpit racer: 9.7 m span, 7.3 m long, nine-cylinder radial."""
    mats = airframe_materials()
    root = empty("Red sport monoplane")
    pedals = [empty(f"Pedal {k}", root, Matrix.Translation((.12, y, -.165))) for k, y in (("left", .135), ("right", -.135))]
    seat = empty("Pilot hip point", root, Matrix.Translation((-.74, 0, -.035)))
    nose = propeller(root, (2.40, 0, -.02), 1.05)
    rig = Monoplane(root, nose, seat, seat, seat, pedals[0], pedals[1], mats)
    body = Part("Fuselage", root)
    _skin(body, mats)
    _headrest(body, mats)
    _cowl(body, mats, -.02)
    _windscreen(body, mats)
    # Fuel filler and venturi.
    cap = Matrix.Translation(MONO.at(.52, .0)) @ Matrix.Rotation(-pi / 2, 4, "Y")
    body.lathe(mats["brass"], ((-.004, .0), (-.002, .046), (.008, .046), (.012, .040), (.013, .0)), 32, cap)
    body.block(mats["brass"], (.008, .064, .010), cap @ Matrix.Translation((.016, 0, 0)), .003)
    horn = MONO.at(.44, MONO.side_angle(.44, .16)) + (0, .045, 0)
    body.lathe(mats["chrome"], ((-.085, .026), (-.02, .012), (.02, .011), (.065, .022), (.066, .019), (.02, .009), (-.02, .010), (-.084, .024)), 20,
               Matrix.Translation(horn))
    body.block(mats["chrome"], (.03, .05, .006), Matrix.Translation(horn - np.array((0, .03, 0))), .002)
    body.finish(45)
    spin = Part("Spinner", nose.hub)
    dome = [(-.045, .0), (-.045, .165), (-.03, .170)] + [(.27 * sin(k * pi / 24) - .01, .170 * cos(k * pi / 24) ** .8) for k in range(1, 12)] + [(.262, 0)]
    spin.lathe(mats["cream"], dome, 56)
    spin.studs(mats["steel"], [(.012, .1685 * cos(k * tau / 12), .1685 * sin(k * tau / 12)) for k in range(12)],
               [(.1, cos(k * tau / 12), sin(k * tau / 12)) for k in range(12)], .0055, .0018, 10)
    spin.finish(35)
    _wing(root, mats, rig)
    _tail(root, mats, rig)
    _cockpit(root, mats, rig)
    rig.sample()
    return rig


# Field glasses --------------------------------------------------------------------------------

@dataclass
class FieldGlasses:
    """Prism binoculars. ``root`` sits between the eyepieces looking along +X; grips follow the hand convention."""

    root: bpy.types.Object
    grip_l: bpy.types.Object
    grip_r: bpy.types.Object
    radius: float = .034


def field_glasses(parent: bpy.types.Object | None = None) -> FieldGlasses:
    """7 x 50 marine glasses, 18 cm long, with black leatherette and worn brass edges."""
    root = empty("Field glasses", parent)
    part = Part("Field glasses", root)
    black = paint("Worn black enamel", (.010, .010, .011), gloss=.24, age=.4,
                  wear=lambda s: s.noise(s.coord(), 14, 3).step(.45, .8) * .55)
    hide = leather("Black leatherette", (.016, .015, .015), wear=.15, grain=520.)
    brass = metal("Field glass brass", (.55, .37, .15), .3)
    cup = lacquer("Eyecup", (.012, .011, .011), .45)
    coated = lens("Objective lens")
    for side in (-1, 1):
        eye = Matrix.Translation((0, side * .032, 0))
        part.lathe(cup, ((.000, .010), (-.003, .0165), (.004, .0195), (.013, .0185), (.016, .0150)), 32, eye)
        part.lathe(coated, ((.004, .0), (.006, .0115)), 32, eye)
        part.lathe(black, ((.014, .0150), (.030, .0150), (.031, .0185), (.038, .0190), (.040, .0)), 32, eye)
        body = Matrix.Translation((.066, side * .043, 0))
        part.block(hide, (.050, .062, .046), body, .014, 4)
        part.block(black, (.007, .066, .050), body @ Matrix.Translation((-.026, 0, 0)), .003, 3)
        part.block(black, (.007, .066, .050), body @ Matrix.Translation((.026, 0, 0)), .003, 3)
        tube = Matrix.Translation((.092, side * .054, 0))
        part.lathe(hide, ((.0, .0215), (.028, .0225), (.052, .0270)), 40, tube)
        part.lathe(black, ((.050, .0272), (.053, .0290), (.082, .0300), (.084, .0290), (.084, .0262), (.074, .0258)), 40, tube)
        part.lathe(brass, ((.0835, .0292), (.0850, .0286), (.0850, .0268), (.0835, .0262)), 40, tube)
        arc = np.linspace(0, .0262, 7)
        part.lathe(coated, [(.073 + .003 * (1 - (r / .0262) ** 2), r) for r in arc][::-1], 40, tube)
        ring = Matrix.Translation((.045, side * .078, .006))
        part.lathe(brass, ((-.002, .004), (.002, .004)), 12, ring)
    part.lathe(black, ((.030, 0), (.030, .0085), (.120, .0085), (.121, 0)), 20)
    part.lathe(brass, ((.040, .0088), (.041, .0125), (.056, .0125), (.057, .0088)), 40)
    part.block(black, (.010, .070, .012), Matrix.Translation((.036, 0, .0)), .003)
    part.block(black, (.010, .070, .012), Matrix.Translation((.100, 0, .0)), .003)
    part.finish(40)
    grips = []
    for side in (1, -1):
        # The palm closes on the outer barrel; the thumb lies underneath, toward the face.
        z = Vector((0, -side, 0))
        y = Vector((-1, 0, -.15)).normalized()
        x = y.cross(z)
        grips.append(empty("Glasses grip", root, Matrix.Translation((.075, side * .068, -.004)) @ Matrix((x, y, z)).transposed().to_4x4()))
    return FieldGlasses(root, grips[0], grips[1])
