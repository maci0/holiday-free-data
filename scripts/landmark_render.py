"""Render the auction landmarks from procedural models; run inside Blender 4.2 or newer.

    blender -b --factory-startup --python scripts/landmark_render.py

Writes art/landmark-renders.webp: one 1024x896 RGBA cell per landmark in
AUCTION_LANDMARKS order, three per row. The orthographic camera reproduces the
pack's 2:1 projection: one ground unit along X or Y spans one native pixel
horizontally, the footprint centre lands on native pixel (64, 86), and a vertical
unit spans sqrt(1.5) native pixels. X runs toward the lower left of the screen,
Y toward the lower right, and the sun comes from the left and slightly in front.
"""

import math
import random
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from news_media import AUCTION_LANDMARKS  # noqa: E402

OUTPUT = ROOT / "art/landmark-renders.webp"
SCALE = 8
WIDTH = 128
HEIGHT = 112
ORIGIN_Y = 86
COLUMNS = 3
SAMPLES = 256
THREADS = 24
PIXEL = math.sqrt(0.5)  # camera-plane units per native pixel
TOP = 4 / math.sqrt(1.5)  # plinth top, four native pixels above the ground
SUN = Vector((1.4, -0.6, 1.5)).normalized()
IDENTITY = Matrix.Identity(4)
TURN = Matrix.Rotation(math.radians(45), 4, "Z")

MATERIALS: dict[str, bpy.types.Material] = {}


def linear(code: str) -> tuple[float, float, float, float]:
    def channel(value: float) -> float:
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(int(code[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return red, green, blue, 1.0


def socket(sockets, identifier: str):
    return next(s for s in sockets if s.identifier == identifier)


def material(name: str, color: str, *, rough: float = 0.85, vary: float = 0.16, grain: float = 0.7,
             metal: float = 0.0, glow: float = 0.0, bands: float = 0.0, blocks: float = 0.0) -> None:
    """Principled material whose colour drifts with object-space noise.

    bands darkens horizontal strata, blocks adds ashlar joints of that course height.
    """
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    base = Vector(linear(color)[:3])
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = grain
    noise.inputs["Detail"].default_value = 6
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    fac = noise.outputs["Fac"]
    if bands:
        wave = tree.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Z"
        wave.inputs["Scale"].default_value = 0.08
        wave.inputs["Distortion"].default_value = 3
        wave.inputs["Detail"].default_value = 3
        tree.links.new(coord.outputs["Object"], wave.inputs["Vector"])
        mix = tree.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY_ADD"
        mix.inputs[1].default_value = bands
        tree.links.new(wave.outputs["Fac"], mix.inputs[0])
        tree.links.new(fac, mix.inputs[2])
        fac = mix.outputs["Value"]
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3 + bands * 0.3
    ramp.color_ramp.elements[0].color = (*(base * (1 - vary)), 1)
    ramp.color_ramp.elements[1].position = 0.7 + bands * 0.3
    ramp.color_ramp.elements[1].color = (*(base * (1 + vary * 0.6)), 1)
    tree.links.new(fac, ramp.inputs["Fac"])
    colour = ramp.outputs["Color"]
    if blocks:
        # Joints follow x + y across walls facing either ground axis.
        split = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(coord.outputs["Object"], split.inputs["Vector"])
        along = tree.nodes.new("ShaderNodeMath")
        along.operation = "ADD"
        tree.links.new(split.outputs["X"], along.inputs[0])
        tree.links.new(split.outputs["Y"], along.inputs[1])
        plane = tree.nodes.new("ShaderNodeCombineXYZ")
        tree.links.new(along.outputs["Value"], plane.inputs["X"])
        tree.links.new(split.outputs["Z"], plane.inputs["Y"])
        brick = tree.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1 / (blocks * 2)
        brick.inputs["Mortar Size"].default_value = 0.025
        brick.inputs["Color1"].default_value = (1, 1, 1, 1)
        brick.inputs["Color2"].default_value = (0.86, 0.86, 0.86, 1)
        brick.inputs["Mortar"].default_value = (0.55, 0.55, 0.55, 1)
        tree.links.new(plane.outputs["Vector"], brick.inputs["Vector"])
        mul = tree.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        socket(mul.inputs, "Factor_Float").default_value = 1
        tree.links.new(colour, socket(mul.inputs, "A_Color"))
        tree.links.new(brick.outputs["Color"], socket(mul.inputs, "B_Color"))
        colour = socket(mul.outputs, "Result_Color")
    tree.links.new(colour, bsdf.inputs["Base Color"])
    # Keep surface relief independent of broad colour changes and baked lighting.
    finish = tree.nodes.new("ShaderNodeMapRange")
    finish.inputs["From Min"].default_value = .25
    finish.inputs["From Max"].default_value = .75
    finish.inputs["To Min"].default_value = max(.12, rough - .16)
    finish.inputs["To Max"].default_value = min(.98, rough + .12)
    tree.links.new(noise.outputs["Fac"], finish.inputs["Value"])
    tree.links.new(finish.outputs["Result"], bsdf.inputs["Roughness"])
    if name not in {"glass", "flame", "shadow"}:
        grain_bump = tree.nodes.new("ShaderNodeBump")
        grain_bump.inputs["Strength"].default_value = .19 if metal else .36
        grain_bump.inputs["Distance"].default_value = .025 if metal else .13
        tree.links.new(fac, grain_bump.inputs["Height"])
        normal = grain_bump.outputs["Normal"]
        if blocks:
            joints = tree.nodes.new("ShaderNodeBump")
            joints.invert = True
            joints.inputs["Strength"].default_value = .55
            joints.inputs["Distance"].default_value = blocks * .08
            tree.links.new(brick.outputs["Fac"], joints.inputs["Height"])
            tree.links.new(normal, joints.inputs["Normal"])
            normal = joints.outputs["Normal"]
        tree.links.new(normal, bsdf.inputs["Normal"])
    bsdf.inputs["Metallic"].default_value = metal
    if glow:
        bsdf.inputs["Emission Color"].default_value = linear(color)
        bsdf.inputs["Emission Strength"].default_value = glow
    tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    MATERIALS[name] = mat


class Model:
    """Collects geometry into one mesh per part, each part with one material."""

    def __init__(self) -> None:
        self.parts: dict[str, tuple[bmesh.types.BMesh, str]] = {}

    def mesh(self, mat: str, part: str | None = None) -> bmesh.types.BMesh:
        key = part or mat
        if key not in self.parts:
            self.parts[key] = (bmesh.new(), mat)
        return self.parts[key][0]

    def _place(self, bm, verts, m: Matrix, smooth: bool) -> None:
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        for face in {f for v in verts for f in v.link_faces}:
            face.smooth = smooth

    def box(self, mat: str, lo, hi, m: Matrix = IDENTITY, part: str | None = None) -> None:
        bm = self.mesh(mat, part)
        size = Vector(hi) - Vector(lo)
        centre = (Vector(lo) + Vector(hi)) / 2
        verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        local = Matrix.Translation(centre) @ Matrix.Diagonal((*size, 1))
        self._place(bm, verts, m @ local, False)

    def frustum(self, mat: str, centre, z0: float, z1: float, r0: float, r1: float, sides: int = 24,
                m: Matrix = IDENTITY, smooth: bool = True, turn: float = 0.0, part: str | None = None) -> None:
        bm = self.mesh(mat, part)
        verts = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides,
                                      radius1=r0, radius2=max(r1, 1e-4), depth=z1 - z0)["verts"]
        local = Matrix.Translation((centre[0], centre[1], (z0 + z1) / 2)) @ Matrix.Rotation(turn, 4, "Z")
        self._place(bm, verts, m @ local, smooth)

    def beam(self, mat: str, a, b, thick: float, m: Matrix = IDENTITY, depth: float | None = None,
             part: str | None = None) -> None:
        a, b = Vector(a), Vector(b)
        axis = b - a
        bm = self.mesh(mat, part)
        verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        frame = axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        local = Matrix.Translation((a + b) / 2) @ frame @ Matrix.Diagonal((thick, depth or thick, axis.length, 1))
        self._place(bm, verts, m @ local, False)

    def solid(self, mat: str, points, faces, m: Matrix = IDENTITY, smooth: bool = False,
              part: str | None = None) -> None:
        bm = self.mesh(mat, part)
        verts = [bm.verts.new(p) for p in points]
        for face in faces:
            bm.faces.new([verts[i] for i in face])
        self._place(bm, verts, m, smooth)

    def prism(self, mat: str, outline, z0: float, z1: float, m: Matrix = IDENTITY,
              part: str | None = None) -> None:
        n = len(outline)
        points = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.solid(mat, points, faces, m, part=part)

    def loft(self, mat: str, rings, m: Matrix = IDENTITY, smooth: bool = True) -> None:
        """Closed surface through rings of equal vertex count, capped at both ends."""
        count = len(rings[0])
        points = [p for ring in rings for p in ring]
        faces = [tuple(reversed(range(count))), tuple(range(len(points) - count, len(points)))]
        for r in range(len(rings) - 1):
            for i in range(count):
                j = (i + 1) % count
                faces.append((r * count + i, r * count + j, (r + 1) * count + j, (r + 1) * count + i))
        self.solid(mat, points, faces, m, smooth)

    def taper(self, mat: str, lo, hi, top_scale: tuple[float, float], m: Matrix = IDENTITY) -> None:
        """Box whose top face shrinks about its centre."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hx, hy = (x1 - x0) / 2 * top_scale[0], (y1 - y0) / 2 * top_scale[1]
        points = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                  (cx - hx, cy - hy, z1), (cx + hx, cy - hy, z1), (cx + hx, cy + hy, z1), (cx - hx, cy + hy, z1)]
        faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self.solid(mat, points, faces, m)

    def finish(self, bevel: dict[str, float]) -> dict[str, bpy.types.Object]:
        objects = {}
        for key, (bm, mat) in self.parts.items():
            mesh = bpy.data.meshes.new(key)
            bm.to_mesh(mesh)
            bm.free()
            mesh.materials.append(MATERIALS[mat])
            obj = bpy.data.objects.new(key, mesh)
            bpy.context.scene.collection.objects.link(obj)
            if key in bevel:
                mod = obj.modifiers.new("bevel", "BEVEL")
                mod.width = bevel[key]
                mod.segments = 2
                mod.limit_method = "ANGLE"
                mod.harden_normals = False
            objects[key] = obj
        return objects


def blob(name: str, mat: str, elements, m: Matrix = IDENTITY, resolution: float = 0.12) -> None:
    """Metaball figure; each element is (centre, semi-axes, rotation quaternion or None).

    A lone element of stiffness 2 at threshold 0.6 has a surface at 0.575 of its radius.
    """
    data = bpy.data.metaballs.new(name)
    data.render_resolution = resolution
    data.resolution = resolution
    data.threshold = 0.6
    data.materials.append(MATERIALS[mat])
    for centre, axes, rotation in elements:
        element = data.elements.new(type="ELLIPSOID")
        element.co = centre
        element.radius = 1 / 0.575
        element.size_x, element.size_y, element.size_z = axes
        element.stiffness = 2.0
        if rotation is not None:
            element.rotation = rotation
    obj = bpy.data.objects.new(name, data)
    obj.matrix_world = m
    bpy.context.scene.collection.objects.link(obj)


def plinth(model: Model, half: float, surface: str) -> None:
    model.box("plinth", (-half, -half, 0), (half, half, 3 / math.sqrt(1.5)))
    model.box(surface, (3 - half, 3 - half, 0), (half - 3, half - 3, TOP))


def moai(model: Model) -> None:
    plinth(model, 23, "grass")
    rng = random.Random(29)
    # Ahu platform along the screen, statues facing the viewer.
    y = -19.5
    while y < 19.5:
        step = rng.uniform(2.2, 3.4)
        for z0, z1, x0 in ((TOP, TOP + 1.6, -6.6), (TOP + 1.6, TOP + 3.0, -6.4)):
            model.box("ahu", (x0 + rng.uniform(-0.1, 0.1), y, z0),
                      (0.4 + rng.uniform(-0.15, 0.15), min(y + step - 0.08, 19.5), z1), TURN)
        y += step
    model.box("ahu", (-6.2, -19, TOP + 3.0), (0.1, 19, TOP + 3.3), TURN)
    for i in range(14):
        x0 = 0.6 + rng.uniform(0, 4.5)
        y0 = -16 + i * 2.4 + rng.uniform(-0.4, 0.4)
        model.box("pavers", (x0, y0, TOP), (x0 + rng.uniform(1.2, 2), y0 + rng.uniform(1.2, 2), TOP + 0.35), TURN)
    base = TOP + 3.3
    for y, size, hat in ((-14.6, 0.9, False), (-7.3, 1.0, True), (0, 1.07, False), (7.3, 0.98, True), (14.6, 0.9, False)):
        m = TURN @ Matrix.Translation((-3.1, y, base)) @ Matrix.Scale(size, 4)
        model.taper("tuff", (-1.6, -2.4, 0), (1.6, 2.4, 6.2), (0.85, 0.82), m)
        model.taper("tuff", (-1.9, -1.7, 6.0), (1.5, 1.7, 14.4), (0.92, 0.9), m)
        model.box("tuff", (1.3, -1.65, 10.6), (2.2, 1.65, 11.7), m)  # brow
        model.solid("tuff", [(1.3, -0.65, 10.7), (1.3, 0.65, 10.7), (1.3, 0.75, 7.9), (1.3, -0.75, 7.9),
                             (1.6, -0.5, 10.7), (1.6, 0.5, 10.7), (2.55, 0.65, 7.9), (2.55, -0.65, 7.9)],
                    [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m)
        model.box("tuff", (1.3, -1.0, 6.9), (1.85, 1.0, 7.5), m)  # pursed lips
        model.box("tuff", (1.2, -1.3, 5.7), (2.1, 1.3, 6.7), m)  # jaw
        for side in (-1, 1):
            model.box("tuff", (-0.7, side * 1.7 - 0.25, 7.4), (0.5, side * 1.7 + 0.25, 12.3), m)  # ears
            model.box("socket", (1.26, side * 0.95 - 0.5, 9.6), (1.32, side * 0.95 + 0.5, 10.6), m)
            model.beam("tuff", (-0.3, side * 2.25, 5.6), (1.3, side * 1.1, 1.3), 0.55, m)  # arms
        if hat:
            model.frustum("scoria", (-0.25, 0), 14.2, 16.0, 1.85, 1.6, 20, m)
    model.finish({"tuff": 0.22, "ahu": 0.12, "pavers": 0.15, "scoria": 0.15})


def stonehenge(model: Model) -> None:
    plinth(model, 23, "grass")
    rng = random.Random(30)
    axis = math.radians(60)  # entrance and horseshoe opening face the viewer

    def stone(mat: str, angle: float, radius: float, width: float, thick: float, height: float,
              lean: float = 2.5, z: float = TOP - 0.3) -> Matrix:
        tilt = Euler((math.radians(rng.uniform(-lean, lean)), math.radians(rng.uniform(-lean, lean)),
                      angle + math.radians(rng.uniform(-4, 4)))).to_matrix().to_4x4()
        place = Matrix.Translation((radius * math.cos(angle), radius * math.sin(angle), z)) @ tilt
        model.taper(mat, (-thick / 2, -width / 2, 0), (thick / 2, width / 2, height), (0.85, 0.9), place)
        return place

    # Henge bank and ditch.
    ring = [(19.2 * math.cos(t), 19.2 * math.sin(t)) for t in (i * math.tau / 48 for i in range(48))]
    inner = [(17.6 * math.cos(t), 17.6 * math.sin(t)) for t in (i * math.tau / 48 for i in range(48))]
    model.prism("bank", ring, TOP - 0.2, TOP + 0.5)
    model.prism("grass", inner, TOP - 0.2, TOP + 0.55)
    model.prism("ditch", [(x * 0.99, y * 0.99) for x, y in inner], TOP + 0.55, TOP + 0.57)
    model.prism("grass", [(15.8 * math.cos(t), 15.8 * math.sin(t)) for t in (i * math.tau / 48 for i in range(48))],
                TOP + 0.57, TOP + 0.6)
    ground = TOP + 0.3
    standing = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 22, 23, 25, 26, 27, 28, 29}
    lintels = {29, 0, 1, 2, 3, 4, 5, 6, 7, 8, 13, 21, 22, 26}
    height = 6.2
    for i in range(30):
        angle = axis + math.radians(6 + i * 12)
        if i in standing:
            stone("sarsen", angle, 13.2, 2.2, 1.25, height + rng.uniform(-0.3, 0.3), z=ground)
        elif rng.random() < 0.6:
            fall = angle + math.radians(rng.uniform(-30, 30))
            place = Matrix.Translation((13.6 * math.cos(angle), 13.6 * math.sin(angle), ground)) @ Matrix.Rotation(fall, 4, "Z")
            model.box("sarsen", (0, -1.1, 0), (5.6, 1.1, 1.2), place)
        if i in lintels and i in standing and (i + 1) % 30 in standing:
            a, b = angle, angle + math.radians(12)
            lo = Vector((13.2 * math.cos(a), 13.2 * math.sin(a), ground + height))
            hi = Vector((13.2 * math.cos(b), 13.2 * math.sin(b), ground + height))
            centre, span = (lo + hi) / 2, (hi - lo).length + 1.1
            place = Matrix.Translation(centre) @ Matrix.Rotation(math.atan2(*(hi - lo).yx), 4, "Z")
            model.box("sarsen", (-span / 2, -0.62, 0.1), (span / 2, 0.62, 1.15), place)
    for i in range(26):
        if rng.random() < 0.75:
            stone("bluestone", axis + math.radians(4 + i * 360 / 26), 10.4, 0.9, 0.7, rng.uniform(2.2, 3.0), 6, ground)
    for i in range(11):
        stone("bluestone", axis + math.radians(140 + i * 8), 5.2, 0.8, 0.6, rng.uniform(2.8, 3.6), 3, ground)
    for k, (offset, tall, ruined) in enumerate(((180, 11.6, True), (125, 9.4, False), (-125, 9.4, False),
                                               (70, 8.6, False), (-70, 8.6, False))):
        angle = axis + math.radians(offset)
        tangent = Vector((-math.sin(angle), math.cos(angle), 0))
        centre = Vector((8.0 * math.cos(angle), 8.0 * math.sin(angle), ground))
        turn = Matrix.Rotation(angle, 4, "Z")
        for side in (-1, 1):
            if ruined and side == 1:
                spot = centre + tangent * 2.5 + Vector((-1.5 * math.cos(angle), -1.5 * math.sin(angle), 0))
                model.box("sarsen", (-1.3, -0.9, 0), (1.3, 0.9, 1.5),
                          Matrix.Translation(spot) @ Matrix.Rotation(angle + 0.4, 4, "Z"))
                model.box("sarsen", (0, -1.3, 0), (tall * 0.9, 1.3, 1.6),
                          Matrix.Translation(spot) @ Matrix.Rotation(angle + 2.2, 4, "Z"))
                continue
            lean = Matrix.Rotation(math.radians(-7 if ruined else rng.uniform(-1.5, 1.5)), 4, "X") if ruined else IDENTITY
            place = Matrix.Translation(centre + tangent * side * 1.55) @ turn @ lean
            model.taper("sarsen", (-0.85, -1.2, 0), (0.85, 1.2, tall), (0.85, 0.85), place)
        if not ruined:
            place = Matrix.Translation(centre + Vector((0, 0, tall))) @ turn
            model.box("sarsen", (-0.8, -2.9, 0), (0.8, 2.9, 1.25), place)
        del k
    # Altar stone, slaughter stone and heel stone.
    model.box("altar", (-0.5, -2.4, 0), (0.5, 2.4, 0.55),
              Matrix.Translation((-2.6 * math.cos(axis), -2.6 * math.sin(axis), ground)) @ Matrix.Rotation(axis + 1.4, 4, "Z"))
    model.box("sarsen", (-1.2, -2.6, 0), (1.2, 2.6, 0.7),
              Matrix.Translation((16.6 * math.cos(axis), 16.6 * math.sin(axis), TOP)) @ Matrix.Rotation(axis + 0.3, 4, "Z"))
    heel = Matrix.Translation((19.6 * math.cos(axis + 0.12), 19.6 * math.sin(axis + 0.12), TOP - 0.3)) @ Euler(
        (math.radians(-9), math.radians(6), axis)).to_matrix().to_4x4()
    model.taper("sarsen", (-1.1, -1.3, 0), (1.1, 1.3, 5.6), (0.6, 0.7), heel)
    model.finish({"sarsen": 0.32, "bluestone": 0.2, "altar": 0.2})


def eiffel(model: Model) -> None:
    plinth(model, 23, "lawn")
    model.box("paving", (-17.5, -17.5, TOP - 0.1), (17.5, 17.5, TOP + 0.08))
    # Leg centre and half-width along height, then the single shaft above the second platform.
    legs = [(0.0, 11.4, 2.9), (4.0, 9.4, 2.6), (8.0, 7.6, 2.3), (11.6, 6.1, 2.05), (16.0, 4.6, 1.75),
            (20.0, 3.5, 1.5), (23.6, 2.6, 1.32)]
    shaft = [(23.6, 3.9), (28.0, 3.4), (33.0, 2.95), (38.0, 2.6), (43.0, 2.3), (48.0, 2.05), (52.0, 1.85),
             (56.0, 1.65)]
    base = TOP + 0.9
    rail, brace = 0.62, 0.3
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        model.box("pier", (sx * 11.4 - 3.4, sy * 11.4 - 3.4, TOP), (sx * 11.4 + 3.4, sy * 11.4 + 3.4, base))

        def corners(c: float, h: float, z: float) -> list[Vector]:
            return [Vector((sx * c + dx * h, sy * c + dy * h, base + z)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

        for (z0, c0, h0), (z1, c1, h1) in zip(legs, legs[1:]):
            lo, hi = corners(c0, h0, z0), corners(c1, h1, z1)
            for i in range(4):
                model.beam("iron", lo[i], hi[i], rail)
                model.beam("iron", lo[i], hi[(i + 1) % 4], brace)
                model.beam("iron", lo[(i + 1) % 4], hi[i], brace)
                model.beam("iron", hi[i], hi[(i + 1) % 4], brace)
    for (z0, h0), (z1, h1) in zip(shaft, shaft[1:]):
        lo = [Vector((dx * h0, dy * h0, base + z0)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        hi = [Vector((dx * h1, dy * h1, base + z1)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            model.beam("iron", lo[i], hi[i], rail * 0.85)
            model.beam("iron", lo[i], hi[(i + 1) % 4], brace * 0.9)
            model.beam("iron", lo[(i + 1) % 4], hi[i], brace * 0.9)
            model.beam("iron", hi[i], hi[(i + 1) % 4], brace)
    # Decorative arches on each face beneath the first platform.
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        points = []
        for k in range(25):
            t = math.pi * k / 24
            y = 6.4 * math.cos(t)
            z = 1.8 + 8.4 * math.sin(t) ** 0.8
            points.append(Vector((10.2 - z * 0.34, y, base + z)))
        for a, b in zip(points, points[1:]):
            model.beam("iron", turn @ a, turn @ b, 0.7, depth=0.9)
    for z, half, depth in ((11.6, 7.6, 1.5), (23.6, 4.6, 1.1)):
        model.box("deck", (-half, -half, base + z), (half, half, base + z + depth))
        model.box("iron", (-half - 0.15, -half - 0.15, base + z + depth), (half + 0.15, half + 0.15, base + z + depth + 0.45))
    top = base + 56.0
    model.box("deck", (-2.3, -2.3, top), (2.3, 2.3, top + 1.0))
    model.box("ironcore", (-1.8, -1.8, top + 1.0), (1.8, 1.8, top + 2.4))
    model.box("deck", (-2.0, -2.0, top + 2.4), (2.0, 2.0, top + 2.8))
    model.frustum("iron", (0, 0), top + 2.8, top + 5.2, 1.3, 0.75, 4, turn=math.pi / 4, smooth=False)
    model.frustum("iron", (0, 0), top + 5.2, top + 6.2, 0.9, 0.25, 12)
    model.beam("iron", (0, 0, top + 6.0), (0, 0, top + 8.0), 0.45)
    model.finish({"pier": 0.2, "deck": 0.1})


def liberty(model: Model) -> None:
    plinth(model, 23, "lawn")
    star = []
    for i in range(22):
        radius = 19.6 if i % 2 == 0 else 13.6
        angle = math.radians(45) + i * math.tau / 22
        star.append((radius * math.cos(angle), radius * math.sin(angle)))
    model.prism("fort", star, TOP - 0.1, TOP + 3.2)
    model.prism("plaza", [(x * 0.95, y * 0.95) for x, y in star], TOP + 3.2, TOP + 3.45)
    z = TOP + 3.45
    for half, rise in ((8.2, 1.6), (7.0, 5.6)):
        model.box("granite", (-half, -half, z), (half, half, z + rise))
        z += rise
    model.box("granite", (-5.8, -5.8, z), (5.8, 5.8, z + 10.0))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        model.box("recess", (5.55, -3.6, z + 5.0), (5.85, 3.6, z + 8.6), turn)
        for y in (-3.3, -1.1, 1.1, 3.3):
            model.frustum("granite", (5.9, y), z + 5.0, z + 8.6, 0.38, 0.34, 12, turn)
        model.box("granite", (5.8, -4.2, z + 8.6), (6.15, 4.2, z + 9.1), turn)
        model.box("granite", (5.8, -4.0, z + 4.5), (6.2, 4.0, z + 5.0), turn)
        model.box("recess", (5.82, -0.8, z + 1.2), (5.9, 0.8, z + 3.6), turn)
    z += 10.0
    model.box("granite", (-6.3, -6.3, z), (6.3, 6.3, z + 1.1))
    model.box("granite", (-5.1, -5.1, z + 1.1), (5.1, 5.1, z + 3.0))
    model.box("granite", (-5.5, -5.5, z + 3.0), (5.5, 5.5, z + 3.5))
    z += 3.5
    statue(model, z)
    model.finish({"granite": 0.12, "fort": 0.2})


def statue(model: Model, z: float) -> None:
    s = 1.1
    m = Matrix.Translation((0, 0, z)) @ TURN @ Matrix.Scale(s, 4)
    model.box("copper", (-2.4, -2.4, 0), (2.4, 2.4, 0.8), m)
    rng = random.Random(35)
    phases = [rng.uniform(0, math.tau) for _ in range(3)]
    rings = []
    profile = ((0.8, 2.7, 3.1), (3.0, 2.55, 2.95), (6.0, 2.35, 2.75), (9.0, 2.05, 2.45), (11.5, 1.75, 2.2),
               (13.5, 1.55, 2.05), (15.5, 1.6, 2.15), (17.5, 1.55, 2.35), (18.8, 1.35, 2.55), (19.5, 0.95, 1.8),
               (20.0, 0.62, 0.62), (20.4, 0.6, 0.6))
    for height, rx, ry in profile:
        fold = max(0.0, 1 - height / 19)
        ring = []
        for i in range(40):
            t = i * math.tau / 40
            wobble = 1 + fold * (0.08 * math.sin(9 * t + phases[0] + height * 0.25) +
                                 0.04 * math.sin(17 * t + phases[1]) + 0.03 * math.sin(5 * t + phases[2]))
            ring.append((rx * wobble * math.cos(t), ry * wobble * math.sin(t), height))
        rings.append(ring)
    model.loft("copper", rings, m)
    # Robe hem over the left shoulder, crossing the chest.
    model.beam("copper", (0.9, 2.2, 18.6), (1.4, -1.6, 13.2), 0.55, m, depth=1.1)
    model.frustum("copper", (0, 0), 20.2, 22.6, 1.05, 1.15, 20, m)
    sphere(model, "copper", (0.05, 0, 21.9), (1.25, 1.12, 1.4), m)
    sphere(model, "copper", (-0.75, 0, 21.6), (0.8, 0.9, 0.9), m)
    model.beam("copper", (1.15, 0, 22.2), (1.45, 0, 21.3), 0.32, m, depth=0.42)  # nose
    model.frustum("copper", (0, 0), 22.5, 23.2, 1.42, 1.38, 24, m)
    for k in range(7):
        phi = math.radians(-78 + k * 26)
        direction = Vector((math.cos(phi) * 0.9, math.sin(phi) * 0.9, 0.42)).normalized()
        start = Vector((0, 0, 22.95)) + Vector((math.cos(phi), math.sin(phi), 0)) * 1.3
        model.beam("copper", start, start + direction * 2.6, 0.32, m)
    # Raised right arm with the torch, then the left arm holding the tablet.
    shoulder, elbow, hand = Vector((0.1, -2.3, 18.8)), Vector((0.35, -2.75, 22.6)), Vector((0.45, -2.85, 26.0))
    model.beam("copper", shoulder, elbow, 1.1, m)
    model.beam("copper", elbow, hand, 0.9, m)
    sphere(model, "copper", tuple(shoulder + Vector((0, -0.1, 0.2))), (1.0, 1.0, 1.2), m)
    sphere(model, "copper", tuple(hand), (0.6, 0.6, 0.6), m)
    model.frustum("copper", (hand.x, hand.y), 26.0, 27.6, 0.35, 0.45, 12, m)
    model.frustum("copper", (hand.x, hand.y), 27.6, 28.5, 0.55, 1.05, 16, m)
    model.frustum("gold", (hand.x, hand.y), 28.5, 28.75, 1.25, 1.25, 20, m)
    model.frustum("flame", (hand.x, hand.y), 28.75, 30.6, 0.8, 0.05, 16, m)
    sphere(model, "copper", (0.3, 2.4, 18.4), (0.9, 0.9, 1.1), m)
    model.beam("copper", (0.3, 2.5, 18.3), (0.7, 2.75, 15.4), 0.85, m)
    model.beam("copper", (0.7, 2.75, 15.4), (1.6, 2.0, 16.6), 0.75, m)
    tablet = m @ Matrix.Translation((1.25, 2.85, 17.6)) @ Matrix.Rotation(math.radians(-22), 4, "Y")
    model.box("copper", (-0.32, -0.95, -2.0), (0.32, 0.95, 2.0), tablet)
    model.box("copperdark", (0.3, -0.8, -1.8), (0.34, 0.8, 1.6), tablet)


def sphere(model: Model, mat: str, centre, axes, m: Matrix) -> None:
    bm = model.mesh(mat)
    verts = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)["verts"]
    model._place(bm, verts, m @ Matrix.Translation(centre) @ Matrix.Diagonal((*axes, 1)), True)


def pisa(model: Model) -> None:
    plinth(model, 23, "lawn")
    model.frustum("marble", (0, 0), TOP - 0.1, TOP + 0.5, 10.4, 10.4, 48)
    model.frustum("marble", (0, 0), TOP + 0.5, TOP + 0.9, 9.4, 9.4, 48)
    radius = 7.4
    lean = Matrix.Translation((0, 0, TOP + 0.9)) @ Quaternion(Vector((1, 1, 0)).normalized(), math.radians(-5.5)).to_matrix().to_4x4()
    floors = [(0.0, 10.4, 15, 0.45, 2.3)] + [(10.4 + k * 6.15, 10.4 + (k + 1) * 6.15, 30, 1.05, 1.12) for k in range(6)]
    cutter = Model()
    for z0, z1, bays, depth, opening in floors:
        model.frustum("marbleshade", (0, 0), z0 - 1.2 if z0 == 0 else z0, z1, radius - depth, radius - depth, 48, lean)
        model.frustum("marble", (0, 0), z0 - 1.2 if z0 == 0 else z0, z1 - 0.45, radius, radius, 60, lean, part="arcade")
        model.frustum("marble", (0, 0), z1 - 0.45, z1, radius + 0.35, radius + 0.35, 60, lean)
        if z0:
            model.frustum("marble", (0, 0), z0, z0 + 0.9, radius + 0.05, radius + 0.05, 60, lean)  # balustrade
        spring = z1 - 0.45 - 0.55 - opening / 2
        floor = z0 + (0.8 if z0 == 0 else 0.9)
        arch = [(-opening / 2, floor), (opening / 2, floor)]
        arch += [(opening / 2 * math.cos(math.pi * k / 10), spring + opening / 2 * math.sin(math.pi * k / 10))
                 for k in range(11)]
        for b in range(bays):
            turn = lean @ Matrix.Rotation(b * math.tau / bays + 0.1, 4, "Z")
            points = [(radius - depth - 0.1, u, v) for u, v in arch] + [(radius + 0.4, u, v) for u, v in arch]
            n = len(arch)
            faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
            faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
            cutter.solid("marble", points, faces, turn)
    belfry = 10.4 + 6 * 6.15
    model.frustum("marbleshade", (0, 0), belfry, belfry + 6.4, 3.6, 3.6, 36, lean)
    model.frustum("marble", (0, 0), belfry, belfry + 5.9, 4.6, 4.6, 48, lean, part="belfry")
    model.frustum("marble", (0, 0), belfry + 5.9, belfry + 6.4, 4.85, 4.85, 48, lean)
    model.frustum("marble", (0, 0), belfry + 6.4, belfry + 7.3, 4.4, 2.2, 36, lean)
    arch = [(-0.7, belfry + 0.6), (0.7, belfry + 0.6)] + [(0.7 * math.cos(math.pi * k / 10), belfry + 4.4 + 0.7 * math.sin(math.pi * k / 10)) for k in range(11)]
    bells = Model()
    for b in range(12):
        turn = lean @ Matrix.Rotation(b * math.tau / 12, 4, "Z")
        points = [(3.7, u, v) for u, v in arch] + [(5.0, u, v) for u, v in arch]
        n = len(arch)
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        bells.solid("marble", points, faces, turn)
    objects = model.finish({})
    for name, cut in (("arcade", cutter), ("belfry", bells)):
        tool = cut.finish({})["marble"]
        tool.hide_render = True
        mod = objects[name].modifiers.new("arches", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = tool


def sphinx(model: Model) -> None:
    plinth(model, 23, "sand")
    rng = random.Random(108)
    # Quarried bedrock walls behind the monument.
    for i in range(16):
        y = -20 + i * 2.5
        h = rng.uniform(2.4, 3.6)
        model.box("bedrock", (-20, y, TOP - 0.1), (-17.2 + rng.uniform(-0.6, 0.4), y + 2.6, TOP + h))
        x = -20 + i * 2.5
        h = rng.uniform(2.2, 3.4)
        model.box("bedrock", (x, -20, TOP - 0.1), (x + 2.6, -17.2 + rng.uniform(-0.6, 0.4), TOP + h))
    turn = Matrix.Rotation(math.radians(90), 4, "Z")  # local +X (the face) points down-right
    m = Matrix.Translation((2.5, -1.5, TOP)) @ turn
    model.box("limestone", (-17.5, -4.9, -0.1), (9.0, 4.9, 1.0), m)
    blob("sphinxbody", "limestone", [
        ((-5.0, 0, 4.0), (11.5, 4.3, 3.5), None),
        ((-12.8, 0, 4.0), (5.0, 4.7, 3.7), None),
        ((-12.0, 4.3, 2.0), (5.0, 1.4, 2.0), None),
        ((-12.0, -4.3, 2.0), (5.0, 1.4, 2.0), None),
        ((4.2, 0, 5.4), (3.6, 3.8, 4.6), None),
        ((9.5, 2.5, 1.35), (4.2, 1.45, 1.35), None),
        ((9.5, -2.5, 1.35), (4.2, 1.45, 1.35), None),
        ((15.6, 2.5, 1.15), (3.4, 1.35, 1.15), None),
        ((15.6, -2.5, 1.15), (3.4, 1.35, 1.15), None),
        ((-6.0, -4.8, 0.9), (6.0, 0.6, 0.6), None),
    ], m)
    head = m @ Matrix.Translation((6.6, 0, 0))
    model.taper("limestone", (-1.6, -2.3, 6.4), (2.0, 2.3, 10.6), (0.9, 1.0), head)  # neck and lappets
    model.taper("headdress", (-1.2, -2.35, 10.4), (2.4, 2.35, 13.3), (0.82, 0.78), head)
    model.box("face", (1.9, -1.45, 8.6), (3.15, 1.45, 11.8), head)
    model.box("face", (3.1, -0.4, 9.6), (3.45, 0.4, 10.6), head)  # worn nose
    model.box("face", (1.9, -1.9, 11.4), (3.25, 1.9, 12.0), head)  # headband
    for side in (-1, 1):
        model.taper("headdress", (1.6, side * 2.6 - 0.7, 6.2), (2.6, side * 2.6 + 0.7, 11.4), (0.7, 0.55), head)
        model.box("shadow", (3.16, side * 0.72 - 0.38, 10.75), (3.2, side * 0.72 + 0.38, 11.15), head)
    model.box("limestone", (-2.2, -0.9, 8.0), (-1.0, 0.9, 11.2), head)  # queue
    model.box("stele", (18.6, -1.0, 0), (19.0, 1.0, 2.6), m)
    model.finish({"limestone": 0.25, "headdress": 0.2, "face": 0.18, "bedrock": 0.4})


def pyramid(model: Model) -> None:
    plinth(model, 23, "sand")
    courses, half = 22, 18.6
    height = half * math.tan(math.radians(51.84))
    step = height / courses
    for k in range(courses - 1):
        size = half * (1 - (k + 0.6) / courses) + 0.3
        model.box("courses", (-size, -size, TOP + k * step), (size, size, TOP + (k + 1) * step))
    entrance = half * (1 - 6.6 / courses) + 0.3
    model.box("shadow", (entrance - 0.4, -2.4, TOP + 6 * step), (entrance + 0.03, -0.9, TOP + 7.6 * step))
    rng = random.Random(125)
    for _ in range(18):
        x, y = rng.uniform(-21, 21), rng.choice((-1, 1)) * rng.uniform(19.4, 21)
        if rng.random() < 0.5:
            x, y = y, x
        model.box("courses", (x, y, TOP - 0.2), (x + rng.uniform(0.8, 1.6), y + rng.uniform(0.8, 1.6), TOP + rng.uniform(0.4, 0.9)))
    model.finish({"courses": 0.12})


def gate(model: Model) -> None:
    plinth(model, 23, "paving")
    lift = 1.25
    model.box("sandstone", (-4.6, -18.6, TOP - 0.1), (4.6, 18.6, TOP + 0.6))
    model.box("sandstone", (-4.2, -18.2, TOP + 0.6), (4.2, 18.2, TOP + 1.1))
    foot = TOP + 1.1
    capital = foot + 8.1 * lift
    for y in (-13.4, -8.15, -2.95, 2.95, 8.15, 13.4):
        model.box("sandstone", (-2.3, y - 0.5, foot), (2.3, y + 0.5, capital))  # passage walls
        for x in (-2.75, 2.75):
            fluted = [(x + (0.82 if i % 2 else 0.76) * math.cos(i * math.tau / 40),
                       y + (0.82 if i % 2 else 0.76) * math.sin(i * math.tau / 40)) for i in range(40)]
            model.prism("column", fluted, foot, capital - 0.55)
            model.frustum("sandstone", (x, y), capital - 0.55, capital - 0.25, 0.8, 1.05, 24)
            model.box("sandstone", (x - 1.1, y - 1.1, capital - 0.25), (x + 1.1, y + 1.1, capital))
    z = capital
    model.box("sandstone", (-3.9, -15.0, z), (3.9, 15.0, z + 1.2))
    model.box("frieze", (-3.8, -14.9, z + 1.2), (3.8, 14.9, z + 2.4))
    for k in range(-14, 15):
        model.box("sandstone", (3.75, k - 0.22, z + 1.25), (3.95, k + 0.22, z + 2.35))
    model.box("sandstone", (-4.3, -15.4, z + 2.4), (4.3, 15.4, z + 3.0))
    z += 3.0
    model.box("sandstone", (-3.4, -13.0, z), (3.4, 13.0, z + 1.7))
    model.box("frieze", (3.38, -10.5, z + 0.35), (3.5, 10.5, z + 1.35))
    model.box("sandstone", (-3.7, -13.3, z + 1.7), (3.7, 13.3, z + 2.05))
    model.taper("sandstone", (-2.9, -7.0, z + 2.05), (2.9, 7.0, z + 3.2), (0.82, 0.62))
    quadriga(model, Matrix.Translation((0.3, 0, z + 3.2)))
    # Guardhouses at both ends, porticoes facing the square.
    for side in (-1, 1):
        y0, y1 = sorted((side * 18.6, side * 21.6))
        model.box("sandstone", (-6.0, y0, TOP), (5.0, y1, TOP + 6.6))
        model.box("sandstone", (-6.3, y0 - 0.3, TOP + 6.6), (5.3, y1 + 0.3, TOP + 7.2))
        model.solid("sandstone", [(-6.3, y0 - 0.3, TOP + 7.2), (5.3, y0 - 0.3, TOP + 7.2), (5.3, y1 + 0.3, TOP + 7.2),
                                  (-6.3, y1 + 0.3, TOP + 7.2), (-6.3, (y0 + y1) / 2, TOP + 8.6), (5.3, (y0 + y1) / 2, TOP + 8.6)],
                    [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)])
        model.box("frieze", (5.0, y0 + 0.5, TOP + 0.4), (5.05, y1 - 0.5, TOP + 6.0))
        for y in (y0 + 0.6, (y0 + y1) / 2, y1 - 0.6):
            model.frustum("column", (5.6, y), TOP, TOP + 6.6, 0.45, 0.4, 16)
        model.box("sandstone", (5.0, y0 - 0.2, TOP + 6.3), (6.2, y1 + 0.2, TOP + 6.8))
    model.finish({"sandstone": 0.08, "frieze": 0.05})


def quadriga(model: Model, m: Matrix) -> None:
    model.box("copper", (-2.6, -2.9, 0), (1.6, 2.9, 0.35), m)
    horses = []
    for y in (-2.1, -0.7, 0.7, 2.1):
        horses += [((0.5, y, 1.55), (1.15, 0.36, 0.52), None),
                   ((1.55, y, 2.35), (0.42, 0.3, 0.75), Quaternion((0, 1, 0), math.radians(-35))),
                   ((2.0, y, 2.85), (0.48, 0.22, 0.25), None)]
        for dx in (-0.6, 0.9):
            for dy in (-0.15, 0.15):
                model.beam("copper", (dx, y + dy, 0.3), (dx + (0.5 if dx > 0 else 0), y + dy, 1.3), 0.2, m)
    blob("horses", "copper", horses, m, 0.06)
    model.box("copper", (-2.4, -0.9, 0.35), (-1.0, 0.9, 1.6), m)
    model.frustum("copper", (-1.8, 0), 0.35, 3.2, 0.55, 0.3, 12, m)
    sphere(model, "copper", (-1.8, 0, 3.45), (0.3, 0.3, 0.33), m)
    model.beam("copper", (-1.6, 0.5, 2.6), (-1.2, 0.6, 5.0), 0.16, m)
    model.frustum("copper", (-1.2, 0.6), 5.0, 5.15, 0.45, 0.45, 14, m)
    model.box("copper", (-1.3, 0.25, 5.15), (-1.1, 0.95, 5.55), m)
    for side in (-1, 1):
        model.beam("copper", (-1.9, side * 0.2, 3.0), (-2.6, side * 1.3, 3.8), 0.14, m, depth=0.6)


def big_ben(model: Model) -> None:
    plinth(model, 11, "paving")
    half = 4.3
    z = TOP
    model.taper("limestone", (-5.0, -5.0, z - 0.1), (5.0, 5.0, z + 2.0), (0.92, 0.92))
    z += 2.0
    shaft_top = TOP + 30.5
    model.box("limestone", (-half, -half, z), (half, half, shaft_top))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-2.0, 0, 2.0):
            model.box("glass", (half - 0.05, y - 0.32, z + 2.5), (half + 0.04, y + 0.32, shaft_top - 1.2), turn)
        for zz in [z + 2.0 + 4.2 * k for k in range(8)]:
            model.box("limestone", (half - 0.1, -half, zz), (half + 0.12, half, zz + 0.35), turn)
    for sx in (-1, 1):
        for sy in (-1, 1):
            model.box("limestone", (sx * half - 0.55, sy * half - 0.55, z), (sx * half + 0.45, sy * half + 0.45, shaft_top + 0.6))
    z = shaft_top
    clock = 4.8
    model.box("limestone", (-clock, -clock, z), (clock, clock, z + 11.0))
    model.box("limestone", (-clock - 0.2, -clock - 0.2, z), (clock + 0.2, clock + 0.2, z + 0.6))
    centre = z + 5.4
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        model.box("gold", (clock - 0.05, -4.2, z + 1.1), (clock + 0.08, 4.2, z + 9.8), turn)
        model.box("limestone", (clock, -4.0, z + 1.3), (clock + 0.1, 4.0, z + 9.6), turn)
        dial = turn @ Matrix.Translation((clock + 0.1, 0, centre)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        model.frustum("gold", (0, 0), 0, 0.12, 3.6, 3.6, 40, dial)
        model.frustum("dial", (0, 0), 0.12, 0.2, 3.2, 3.2, 40, dial)
        for k in range(12):
            t = k * math.tau / 12
            model.box("hands", (-0.22, -0.08, 0.2), (0.22, 0.08, 0.24),
                      dial @ Matrix.Rotation(t, 4, "Z") @ Matrix.Translation((2.7, 0, 0)))
        for angle, length in ((math.radians(-30), 1.7), (math.radians(60), 2.6)):
            model.box("hands", (0, -0.13, 0.24), (length, 0.13, 0.3), dial @ Matrix.Rotation(angle, 4, "Z"))
        model.solid("gold", [(clock, -4.2, z + 9.8), (clock, 4.2, z + 9.8), (clock, 0, z + 11.6),
                             (clock + 0.1, -4.2, z + 9.8), (clock + 0.1, 4.2, z + 9.8), (clock + 0.1, 0, z + 11.6)],
                    [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], turn)
    z += 11.0
    model.box("limestone", (-half, -half, z), (half, half, z + 5.0))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-2.2, 0, 2.2):
            model.box("glass", (half - 0.1, y - 0.6, z + 0.9), (half + 0.05, y + 0.6, z + 4.2), turn)
            model.frustum("glass", (half, y), z + 4.2, z + 4.25, 0.6, 0.6, 12, turn)
    z += 5.0
    model.box("limestone", (-half - 0.35, -half - 0.35, z), (half + 0.35, half + 0.35, z + 1.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            model.frustum("limestone", (sx * (half - 0.1), sy * (half - 0.1)), z + 1.0, z + 5.2, 0.6, 0.02, 4,
                          turn=math.pi / 4, smooth=False)
            model.frustum("gold", (sx * (half - 0.1), sy * (half - 0.1)), z + 5.0, z + 5.6, 0.12, 0.02, 6)
    z += 1.0
    model.frustum("roof", (0, 0), z, z + 10.6, 3.95 * math.sqrt(2), 1.2 * math.sqrt(2), 4, turn=math.pi / 4, smooth=False)
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for level, inset in ((2.3, 3.2), (6.0, 2.1)):
            model.box("gold", (inset - 0.4, -0.45, z + level), (inset + 0.5, 0.45, z + level + 1.3), turn)
            model.solid("roof", [(inset - 0.4, -0.55, z + level + 1.3), (inset + 0.55, -0.55, z + level + 1.3),
                                 (inset + 0.55, 0.55, z + level + 1.3), (inset - 0.4, 0.55, z + level + 1.3),
                                 (inset - 0.4, 0, z + level + 2.1), (inset + 0.55, 0, z + level + 2.1)],
                        [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], turn)
    z += 10.6
    model.box("gold", (-1.25, -1.25, z), (1.25, 1.25, z + 1.4))
    model.frustum("roof", (0, 0), z + 1.4, z + 4.4, 1.0 * math.sqrt(2), 0.02, 4, turn=math.pi / 4, smooth=False)
    model.beam("gold", (0, 0, z + 4.2), (0, 0, z + 5.6), 0.3)
    model.beam("gold", (0, -0.5, z + 5.2), (0, 0.5, z + 5.2), 0.22)
    model.finish({"limestone": 0.08})


BUILDERS = {29: moai, 30: stonehenge, 60: eiffel, 35: liberty, 37: pisa, 108: sphinx, 125: pyramid, 126: gate, 110: big_ben}


def setup() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    for collection in (bpy.data.meshes, bpy.data.metaballs, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for block in list(collection):
            collection.remove(block)
    MATERIALS.clear()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.seed = 0
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .025
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.threads_mode = "FIXED"
    scene.render.threads = THREADS
    scene.render.film_transparent = True
    scene.render.resolution_x = WIDTH * SCALE
    scene.render.resolution_y = HEIGHT * SCALE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.0
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (0.62, 0.72, 0.9, 1)
    background.inputs["Strength"].default_value = 0.55
    scene.world = world
    camera = bpy.data.cameras.new("camera")
    camera.type = "ORTHO"
    camera.ortho_scale = WIDTH * PIXEL
    camera.shift_y = (ORIGIN_Y - HEIGHT / 2) / WIDTH
    camera.clip_end = 600
    view = bpy.data.objects.new("camera", camera)
    rotation = Euler((math.radians(60), 0, math.radians(135)))
    view.rotation_euler = rotation
    view.location = rotation.to_matrix() @ Vector((0, 0, 300))
    scene.collection.objects.link(view)
    scene.camera = view
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.6
    sun.angle = math.radians(4)
    light = bpy.data.objects.new("sun", sun)
    light.rotation_euler = SUN.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(light)
    for name, colour, options in (
        ("plinth", "#bdac8a", {"vary": 0.06, "blocks": 1.2}),
        ("grass", "#7f9a4e", {"vary": 0.22, "grain": 1.4}),
        ("lawn", "#86a457", {"vary": 0.16, "grain": 1.2}),
        ("sand", "#dcc18b", {"vary": 0.12, "grain": 0.9}),
        ("paving", "#c9c1ad", {"vary": 0.08, "blocks": 0.7}),
        ("bank", "#6f8a45", {"vary": 0.2, "grain": 1.2}),
        ("ditch", "#5d7439", {"vary": 0.15}),
        ("ahu", "#7d776c", {"vary": 0.2, "grain": 1.3}),
        ("pavers", "#8a857a", {"vary": 0.2, "grain": 2.0}),
        ("tuff", "#77695a", {"vary": 0.24, "grain": 1.1}),
        ("socket", "#3f372f", {"vary": 0.1}),
        ("scoria", "#a2503a", {"vary": 0.18, "grain": 1.5}),
        ("sarsen", "#a29e91", {"vary": 0.26, "grain": 0.9}),
        ("bluestone", "#6f757a", {"vary": 0.18}),
        ("altar", "#8b8474", {"vary": 0.15}),
        ("iron", "#7a523c", {"vary": 0.12, "rough": 0.6, "metal": 0.25}),
        ("ironcore", "#3b2a22", {"vary": 0.1, "rough": 0.8}),
        ("pier", "#d6ccb5", {"vary": 0.08}),
        ("deck", "#8c6248", {"vary": 0.1, "rough": 0.6, "metal": 0.2}),
        ("fort", "#b0a593", {"vary": 0.12, "blocks": 0.8}),
        ("plaza", "#cfc6b4", {"vary": 0.06}),
        ("granite", "#cdbfa8", {"vary": 0.1, "blocks": 0.9}),
        ("recess", "#8f8372", {"vary": 0.08}),
        ("copper", "#6fa592", {"vary": 0.26, "grain": 1.6, "rough": 0.5, "metal": 0.35}),
        ("copperdark", "#4f8070", {"vary": 0.2, "rough": 0.5, "metal": 0.3}),
        ("gold", "#d6a845", {"vary": 0.1, "rough": 0.35, "metal": 0.85}),
        ("flame", "#ffcf5a", {"vary": 0.05, "rough": 0.3, "metal": 0.6, "glow": 0.8}),
        ("marble", "#efe9dc", {"vary": 0.08, "grain": 1.0, "rough": 0.6}),
        ("marbleshade", "#c7bba6", {"vary": 0.08}),
        ("limestone", "#d8b47b", {"vary": 0.16, "bands": 0.6, "grain": 0.8}),
        ("bedrock", "#b99464", {"vary": 0.2, "bands": 0.5, "grain": 1.0}),
        ("headdress", "#dcbc86", {"vary": 0.14, "bands": 0.35}),
        ("face", "#d2ad76", {"vary": 0.14}),
        ("shadow", "#3a2f25", {"vary": 0.05}),
        ("stele", "#c8b08a", {"vary": 0.1}),
        ("courses", "#d8bb88", {"vary": 0.2, "grain": 1.2, "blocks": 0.55}),
        ("sandstone", "#e2d4b3", {"vary": 0.1, "blocks": 0.6}),
        ("column", "#ddcfac", {"vary": 0.08}),
        ("frieze", "#b9aa88", {"vary": 0.08}),
        ("glass", "#3c4a52", {"vary": 0.08, "rough": 0.4}),
        ("dial", "#f4eedb", {"vary": 0.04, "rough": 0.4, "glow": 0.15}),
        ("hands", "#1f2326", {"vary": 0.02}),
        ("roof", "#465460", {"vary": 0.12, "rough": 0.5, "metal": 0.3}),
    ):
        material(name, colour, **options)


def render(kind: int, path: Path, samples: int = SAMPLES) -> None:
    setup()
    bpy.context.scene.cycles.samples = samples
    BUILDERS[kind](Model())
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    with TemporaryDirectory(prefix="holiday-landmarks-") as directory:
        frames = []
        for kind in AUCTION_LANDMARKS:
            frame = Path(directory) / f"{kind}.png"
            render(kind, frame)
            frames.append(str(frame))
        subprocess.run(
            ["magick", "montage", *frames, "-background", "none", "-tile", f"{COLUMNS}x",
             "-geometry", "+0+0", "-define", "webp:lossless=true", str(OUTPUT)],
            check=True,
        )


if __name__ == "__main__":
    main()
