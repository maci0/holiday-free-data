"""Render the auction landmarks from procedural models; run inside Blender 4.2 or newer.

    blender -b --factory-startup --python scripts/landmark_render.py

Writes one transparent cell per landmark in auction order, three per row.
The orthographic camera uses 2:1 projection with one world unit along either
ground axis spanning one horizontal native pixel. X runs toward the lower
left, Y toward the lower right, and the sun comes from the upper left.
"""

from argparse import ArgumentParser
import math
import random
import subprocess
import sys
from functools import cache
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from art_export import staged_art  # noqa: E402
from news_media import AUCTION_LANDMARKS  # noqa: E402
from landmark_art import HEIGHT as LANDMARK_HEIGHT, ORIGIN_Y as LANDMARK_ORIGIN_Y, WIDTH as LANDMARK_WIDTH

OUTPUT = ROOT / "art/landmark-renders.webp"
SCALE = 8
WIDTH = 128
HEIGHT = 112
ORIGIN_Y = 86
COLUMNS = 3
SAMPLES = 256
LANDMARK_SAMPLES = 48
THREADS = 24
PIXEL = math.sqrt(0.5)  # camera-plane units per native pixel
TOP = 4 / math.sqrt(1.5)  # plinth top, four native pixels above the ground
SPHINX_BASE = 1.26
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
    if not mat.node_tree:
        mat.use_nodes = True
    tree = mat.node_tree
    assert tree is not None
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    base = Vector(linear(color)[:3])
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    socket(noise.inputs, "Scale").default_value = grain
    socket(noise.inputs, "Detail").default_value = 6
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    fac = noise.outputs["Fac"]
    timber = name in {"teak", "walnut", "deck", "wood"}
    if timber:
        # Stretch growth rings along the boards, keeping knots in object space.
        bands = .58
        metal = 0
        rough = .49
    glazing = name in {"glass", "sea", "sky"}
    if glazing:
        rough = .21
        metal = max(.18, metal)
    if bands:
        wave = tree.nodes.new("ShaderNodeTexWave")
        assert isinstance(wave, bpy.types.ShaderNodeTexWave)
        wave.wave_type = "BANDS"
        wave.bands_direction = "X" if name == "deck" else "Z"
        socket(wave.inputs, "Scale").default_value = 1.15 if timber else .08
        socket(wave.inputs, "Distortion").default_value = 3.8 if timber else 3
        socket(wave.inputs, "Detail").default_value = 3
        space = coord.outputs["Object"]
        if timber:
            stretch = tree.nodes.new("ShaderNodeVectorMath")
            assert isinstance(stretch, bpy.types.ShaderNodeVectorMath)
            stretch.operation = "MULTIPLY"
            socket(stretch.inputs, "Vector_001").default_value = (1, .09, .24) if name == "deck" else (.15, .15, 1)
            tree.links.new(space, socket(stretch.inputs, "Vector"))
            space = socket(stretch.outputs, "Vector")
        tree.links.new(space, socket(wave.inputs, "Vector"))
        mix = tree.nodes.new("ShaderNodeMath")
        assert isinstance(mix, bpy.types.ShaderNodeMath)
        mix.operation = "MULTIPLY_ADD"
        socket(mix.inputs, "Value_001").default_value = bands
        tree.links.new(socket(wave.outputs, "Fac"), socket(mix.inputs, "Value"))
        tree.links.new(fac, socket(mix.inputs, "Value_002"))
        fac = socket(mix.outputs, "Value")
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    assert isinstance(ramp, bpy.types.ShaderNodeValToRGB) and ramp.color_ramp
    ramp.color_ramp.elements[0].position = 0.3 + bands * 0.3
    ramp.color_ramp.elements[0].color = (*(base * (1 - vary)), 1)
    ramp.color_ramp.elements[1].position = 0.7 + bands * 0.3
    ramp.color_ramp.elements[1].color = (*(base * (1 + vary * 0.6)), 1)
    tree.links.new(fac, socket(ramp.inputs, "Fac"))
    colour = socket(ramp.outputs, "Color")
    if blocks:
        # Joints follow x + y across walls facing either ground axis.
        split = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(coord.outputs["Object"], split.inputs["Vector"])
        along = tree.nodes.new("ShaderNodeMath")
        assert isinstance(along, bpy.types.ShaderNodeMath)
        along.operation = "ADD"
        tree.links.new(split.outputs["X"], socket(along.inputs, "Value"))
        tree.links.new(split.outputs["Y"], socket(along.inputs, "Value_001"))
        plane = tree.nodes.new("ShaderNodeCombineXYZ")
        tree.links.new(socket(along.outputs, "Value"), plane.inputs["X"])
        tree.links.new(split.outputs["Z"], plane.inputs["Y"])
        brick = tree.nodes.new("ShaderNodeTexBrick")
        socket(brick.inputs, "Scale").default_value = 1 / (blocks * 2)
        socket(brick.inputs, "Mortar Size").default_value = 0.025
        socket(brick.inputs, "Color1").default_value = (1, 1, 1, 1)
        socket(brick.inputs, "Color2").default_value = (0.86, 0.86, 0.86, 1)
        socket(brick.inputs, "Mortar").default_value = (0.55, 0.55, 0.55, 1)
        mapping = coord.outputs["Object"] if name == "paving" else plane.outputs["Vector"]
        tree.links.new(mapping, brick.inputs["Vector"])
        mul = tree.nodes.new("ShaderNodeMix")
        assert isinstance(mul, bpy.types.ShaderNodeMix)
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        socket(mul.inputs, "Factor_Float").default_value = 1
        tree.links.new(colour, socket(mul.inputs, "A_Color"))
        tree.links.new(brick.outputs["Color"], socket(mul.inputs, "B_Color"))
        colour = socket(mul.outputs, "Result_Color")
    if glazing:
        # Tilt the reflected sky bands across the panes, including in orthographic views.
        slope = tree.nodes.new("ShaderNodeVectorMath")
        assert isinstance(slope, bpy.types.ShaderNodeVectorMath)
        slope.operation = "DOT_PRODUCT"
        socket(slope.inputs, "Vector_001").default_value = (.55, .55, -.32)
        tree.links.new(coord.outputs["Object"], socket(slope.inputs, "Vector"))
        band = tree.nodes.new("ShaderNodeMath")
        assert isinstance(band, bpy.types.ShaderNodeMath)
        band.operation = "SINE"
        tree.links.new(socket(slope.outputs, "Value"), socket(band.inputs, "Value"))
        sheen = tree.nodes.new("ShaderNodeMapRange")
        socket(sheen.inputs, "From Min").default_value = .55
        socket(sheen.inputs, "To Max").default_value = .23
        tree.links.new(socket(band.outputs, "Value"), sheen.inputs["Value"])
        tint = tree.nodes.new("ShaderNodeMix")
        assert isinstance(tint, bpy.types.ShaderNodeMix)
        tint.data_type = "RGBA"
        tree.links.new(sheen.outputs["Result"], socket(tint.inputs, "Factor_Float"))
        tree.links.new(colour, socket(tint.inputs, "A_Color"))
        socket(tint.inputs, "B_Color").default_value = (.32, .69, .88, 1)
        colour = socket(tint.outputs, "Result_Color")
    tree.links.new(colour, bsdf.inputs["Base Color"])
    # Keep surface relief independent of broad colour changes and baked lighting.
    finish = tree.nodes.new("ShaderNodeMapRange")
    socket(finish.inputs, "From Min").default_value = .25
    socket(finish.inputs, "From Max").default_value = .75
    socket(finish.inputs, "To Min").default_value = max(.12, rough - .16)
    socket(finish.inputs, "To Max").default_value = min(.98, rough + .12)
    tree.links.new(noise.outputs["Fac"], finish.inputs["Value"])
    tree.links.new(finish.outputs["Result"], bsdf.inputs["Roughness"])
    if name in {"glass", "sky", "sea", "pool", "lane", "aqua"}:
        socket(bsdf.inputs, "Coat Weight").default_value = .38
        socket(bsdf.inputs, "Coat Roughness").default_value = .12
    if not glazing and name not in {"flame", "shadow"}:
        grain_bump = tree.nodes.new("ShaderNodeBump")
        assert isinstance(grain_bump, bpy.types.ShaderNodeBump)
        socket(grain_bump.inputs, "Strength").default_value = .19 if metal else .36
        socket(grain_bump.inputs, "Distance").default_value = .025 if metal or timber else .13
        tree.links.new(fac, socket(grain_bump.inputs, "Height"))
        normal = socket(grain_bump.outputs, "Normal")
        # Fine stone pores sit below the broader strata and the cut mortar joints.
        if blocks or name in {"tuff", "scoria", "sarsen", "bluestone", "bedrock", "limestone",
                               "marble", "courses", "stucco", "plaza", "sand", "granite"}:
            pores = tree.nodes.new("ShaderNodeTexVoronoi")
            socket(pores.inputs, "Scale").default_value = 2.6
            tree.links.new(coord.outputs["Object"], pores.inputs["Vector"])
            relief = tree.nodes.new("ShaderNodeBump")
            socket(relief.inputs, "Strength").default_value = .32
            socket(relief.inputs, "Distance").default_value = .055
            tree.links.new(socket(pores.outputs, "Distance"), relief.inputs["Height"])
            tree.links.new(normal, relief.inputs["Normal"])
            normal = relief.outputs["Normal"]
        if metal >= .3 or timber:
            brush = tree.nodes.new("ShaderNodeVectorMath")
            assert isinstance(brush, bpy.types.ShaderNodeVectorMath)
            brush.operation = "MULTIPLY"
            socket(brush.inputs, "Vector_001").default_value = (4, .19, 4) if name == "deck" else (.35, .35, 5)
            tree.links.new(coord.outputs["Object"], socket(brush.inputs, "Vector"))
            fibres = tree.nodes.new("ShaderNodeTexNoise")
            socket(fibres.inputs, "Scale").default_value = 1.2
            socket(fibres.inputs, "Detail").default_value = 3
            tree.links.new(socket(brush.outputs, "Vector"), fibres.inputs["Vector"])
            relief = tree.nodes.new("ShaderNodeBump")
            socket(relief.inputs, "Strength").default_value = .28
            socket(relief.inputs, "Distance").default_value = .032 if timber else .012
            tree.links.new(fibres.outputs["Fac"], relief.inputs["Height"])
            tree.links.new(normal, relief.inputs["Normal"])
            normal = relief.outputs["Normal"]
        if blocks:
            joints = tree.nodes.new("ShaderNodeBump")
            assert isinstance(joints, bpy.types.ShaderNodeBump)
            joints.invert = True
            socket(joints.inputs, "Strength").default_value = .55
            socket(joints.inputs, "Distance").default_value = blocks * .08
            tree.links.new(brick.outputs["Fac"], socket(joints.inputs, "Height"))
            tree.links.new(normal, socket(joints.inputs, "Normal"))
            normal = socket(joints.outputs, "Normal")
        tree.links.new(normal, bsdf.inputs["Normal"])
    if metal >= .3:
        socket(bsdf.inputs, "Anisotropic").default_value = .38
    socket(bsdf.inputs, "Metallic").default_value = metal
    if glow:
        socket(bsdf.inputs, "Emission Color").default_value = linear(color)
        socket(bsdf.inputs, "Emission Strength").default_value = glow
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

    def _place(self, verts, m: Matrix, smooth: bool) -> None:
        for v in verts:
            v.co = m @ v.co
        for face in {f for v in verts for f in v.link_faces}:
            face.smooth = smooth

    def box(self, mat: str, lo, hi, m: Matrix = IDENTITY, part: str | None = None) -> None:
        bm = self.mesh(mat, part)
        size = Vector(hi) - Vector(lo)
        centre = (Vector(lo) + Vector(hi)) / 2
        verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        local = Matrix.Translation(centre.to_tuple()) @ Matrix.Diagonal((*size, 1))
        self._place(verts, m @ local, False)

    def frustum(self, mat: str, centre, z0: float, z1: float, r0: float, r1: float, sides: int = 24,
                m: Matrix = IDENTITY, smooth: bool = True, turn: float = 0.0, part: str | None = None) -> None:
        bm = self.mesh(mat, part)
        if smooth and sides >= 24:
            sides *= 2
        verts = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides,
                                      radius1=r0, radius2=max(r1, 1e-4), depth=z1 - z0)["verts"]
        local = Matrix.Translation((centre[0], centre[1], (z0 + z1) / 2)) @ Matrix.Rotation(turn, 4, "Z")
        self._place(verts, m @ local, smooth)

    def beam(self, mat: str, a, b, thick: float, m: Matrix = IDENTITY, depth: float | None = None,
             part: str | None = None) -> None:
        a, b = Vector(a), Vector(b)
        axis = b - a
        bm = self.mesh(mat, part)
        verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        frame = axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        local = Matrix.Translation(((a + b) / 2).to_tuple()) @ frame @ Matrix.Diagonal((thick, depth or thick, axis.length, 1))
        self._place(verts, m @ local, False)

    def solid(self, mat: str, points, faces, m: Matrix = IDENTITY, smooth: bool = False,
              part: str | None = None) -> None:
        bm = self.mesh(mat, part)
        verts = [bm.verts.new(p) for p in points]
        for face in faces:
            bm.faces.new([verts[i] for i in face])
        self._place(verts, m, smooth)

    def prism(self, mat: str, outline, z0: float, z1: float, m: Matrix = IDENTITY,
              part: str | None = None) -> None:
        n = len(outline)
        points = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.solid(mat, points, faces, m, part=part)

    def loft(self, mat: str, rings, m: Matrix = IDENTITY, smooth: bool = True,
             part: str | None = None) -> None:
        """Closed surface through rings of equal vertex count, capped at both ends."""
        count = len(rings[0])
        points = [p for ring in rings for p in ring]
        faces = [tuple(reversed(range(count))), tuple(range(len(points) - count, len(points)))]
        for r in range(len(rings) - 1):
            for i in range(count):
                j = (i + 1) % count
                faces.append((r * count + i, r * count + j, (r + 1) * count + j, (r + 1) * count + i))
        self.solid(mat, points, faces, m, smooth, part)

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
        scene = bpy.context.scene
        assert scene is not None
        for key, (bm, mat) in self.parts.items():
            mesh = bpy.data.meshes.new(key)
            bm.to_mesh(mesh)
            bm.free()
            mesh.materials.append(MATERIALS[mat])
            obj = bpy.data.objects.new(key, mesh)
            scene.collection.objects.link(obj)
            if (key in {"plinth", "capstone"} or key in bevel) and not key.startswith(("foliage-", "pantiles-", "cloth-")):
                mod = obj.modifiers.new("bevel", "BEVEL")
                assert isinstance(mod, bpy.types.BevelModifier)
                mod.width = bevel.get(key, .065)
                mod.segments = 4
                mod.limit_method = "ANGLE"
                mod.harden_normals = False
            objects[key] = obj
        return objects


def sculpted_tube(model: Model, mat: str, sections, m: Matrix = IDENTITY) -> None:
    rings = []
    for i, (centre, width, depth) in enumerate(sections):
        tangent = Vector(sections[min(i+1, len(sections)-1)][0]) - Vector(sections[max(0, i-1)][0])
        frame = tangent.to_track_quat("Z", "Y").to_matrix()
        rings.append([Vector(centre) + frame @ Vector((width*math.cos(a), depth*math.sin(a), 0))
                      for a in (j*math.tau/32 for j in range(32))])
    model.loft(mat, rings, m)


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
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)


def ground_texture(surface: str) -> None:
    """Use a single patch of the terrain atlas, with room for filtering at the edges."""
    sand = surface == "sand"
    sheet = "coast.webp" if sand else "grass.webp"
    image = bpy.data.images.load(str(ROOT / "art" / sheet), check_existing=True)
    assert tuple(image.size) == (8192, 2048 if sand else 4096)
    tree = MATERIALS[surface].node_tree
    assert tree is not None
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    coords = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    # The sand occupies the left half. Both atlases are rendered at 2:1.
    socket(mapping.inputs, "Scale").default_value = (.49 if sand else .98, .98, 1)
    socket(mapping.inputs, "Location").default_value = (.005 if sand else .01, .01, 0)
    tree.links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    patch = tree.nodes.new("ShaderNodeTexImage")
    assert isinstance(patch, bpy.types.ShaderNodeTexImage)
    assert patch.inputs and patch.outputs
    patch.image = image
    tree.links.new(mapping.outputs["Vector"], patch.inputs["Vector"])
    tint = tree.nodes.new("ShaderNodeMixRGB")
    socket(tint.inputs, "Fac").default_value = .47 if sand else .52
    colour = bsdf.inputs["Base Color"].links
    normal = bsdf.inputs["Normal"].links
    assert colour and colour[0].from_socket and normal and normal[0].from_socket
    tree.links.new(colour[0].from_socket, tint.inputs["Color1"])
    tree.links.new(patch.outputs["Color"], tint.inputs["Color2"])
    tree.links.new(tint.outputs["Color"], bsdf.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    socket(bump.inputs, "Strength").default_value = .38
    socket(bump.inputs, "Distance").default_value = .29
    tree.links.new(normal[0].from_socket, bump.inputs["Normal"])
    tree.links.new(patch.outputs["Color"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def plinth(model: Model, half: float, surface: str, *, base: float = 0.) -> None:
    if surface in {"grass", "lawn", "sand"}:
        ground_texture(surface)
    model.box("recess", (.18-half, .18-half, base), (half-.18, half-.18, TOP-.14))
    model.box(surface, (-half+.42, -half+.42, TOP-.27), (half-.42, half-.42, TOP))
    rng = random.Random(149)
    count = round(half/1.8)
    for i in range(4):
        turn = Matrix.Rotation(i*math.pi/2, 4, "Z")
        ends = [-half, *(-half+j*(2*half-.42)/count+rng.uniform(-.46, .46) for j in range(1, count)), half-.42]
        for j, (y, end) in enumerate(pairwise(ends)):
            mat = "plinth" if (j+i*3) % 6 else "foundation-dark"
            model.box(mat, (half-.42, y, base), (half, end-.048, TOP-.31), turn, part="foundation-"+mat)
            model.box("coping" if surface == "paving" else mat, (half-.51, y, TOP-.33),
                      (half, end-.035, TOP-.07), turn, part="capstone" if surface == "paving" else "rim-"+mat)
    if surface == "sand":
        for _ in range(285):
            x, y = rng.uniform(-22, 22), rng.uniform(-22, 22)
            if max(abs(x), abs(y)) > 17:
                radius = rng.uniform(.07, .29)
                model.frustum(rng.choice(("bedrock", "limestone", "stele")), (x, y),
                              TOP-.04, TOP+radius*.38, radius, radius*.56, 7, smooth=False)


def lantern(model: Model, x: float, y: float, z: float) -> None:
    model.frustum("bronze", (x, y), z, z + .85, .42, .26, 24)
    model.frustum("bronze", (x, y), z + .8, z + 3.3, .17, .1, 24)
    for level, radius in ((.14, .46), (.82, .29), (3.24, .22), (3.56, .55), (4.53, .68)):
        model.frustum("gold", (x, y), z+level-.05, z+level+.05, radius, radius, 24)
    model.frustum("bronze", (x, y), z + 3.3, z + 3.6, .18, .54, 6)
    model.frustum("lamp", (x, y), z + 3.6, z + 4.55, .45, .62, 6)
    for i in range(6):
        a = math.tau*i/6
        model.beam("bronze", (x+.45*math.cos(a), y+.45*math.sin(a), z+3.57),
                   (x+.63*math.cos(a), y+.63*math.sin(a), z+4.55), .067)
    model.frustum("bronze", (x, y), z + 4.55, z + 5.15, .8, .08, 6)
    model.frustum("gold", (x, y), z+5.06, z+5.38, .14, .04, 24)


def planting(model: Model, x: float, y: float, radius: float, z: float = TOP) -> None:
    """Folded leaves follow the crown, with a shaded core behind the gaps."""
    sphere(model, "hedge", (x, y, z + .4 * radius), (radius, radius, .62 * radius), IDENTITY)
    rng = random.Random(round(100*x + 7919*y))
    for i in range(210):
        az = i*2.399963 + rng.uniform(-.12, .12)
        r = math.sqrt((i+.5)/210)
        out = Vector((math.cos(az), math.sin(az), 0))
        across = Vector((-out.y, out.x, 0))
        up = Vector((0, 0, 1))
        origin = Vector((x, y, z)) + radius*(out*.78*r + up*(.76 - .59*r*r))
        mid = origin + radius*(out*.18 + up*rng.uniform(.23, .36))
        tip = mid + radius*(out*rng.uniform(.12, .25) + up*(.28-.41*r) + across*rng.uniform(-.1, .1))
        edge = radius*across*rng.uniform(.068, .132)
        mat = "leaf" if rng.random() > r*.62 else "hedge"
        model.solid(mat, [origin, mid-edge, mid+up*radius*.073, mid+edge, tip],
                    [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)], part="foliage-"+mat)


def flowering_hedge(model: Model, x: float, y: float, radius: float) -> None:
    planting(model, x, y, radius)
    rng = random.Random(round(103*x + 817*y))
    colour = rng.choice(("coral", "ivory"))
    for i in range(13):
        a = i*2.399963
        r = rng.uniform(.35, .96)
        pos = Vector((x, y, TOP)) + radius*Vector((r*math.cos(a), r*math.sin(a), 1.34-.66*r*r))
        axis = Vector((pos.x-x, pos.y-y, radius*.68))
        frame = Matrix.Translation(pos.to_tuple()) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        for petal in range(5):
            turn = frame @ Matrix.Rotation(petal*math.tau/5, 4, "Z")
            model.solid(colour, [(0, 0, -.07), (.155, -.115, .03), (.245, 0, .09), (.155, .115, .03)],
                        [(0, 1, 2), (0, 2, 3)], turn)
        model.frustum("pollen", (0, 0), -.09, .04, .08, .072, 9, frame)


def cypress(model: Model, x: float, y: float) -> None:
    rng = random.Random(round(x*67 + y))
    model.frustum("deck", (x, y), TOP, TOP + 2, .3, .24, 12)
    model.frustum("hedge", (x, y), TOP+1, TOP+5.1, .94, .79)
    model.frustum("hedge", (x, y), TOP+5.1, TOP+8.2, .79, .08)
    for i in range(420):
        z = i / 420
        a = 2.399963*i
        r = (1.22-.32*z) * min(1, (1-z)*2.55)**.72
        forward = Vector((math.cos(a), math.sin(a), 0))*r
        side = Vector((-forward.y, forward.x, 0))*.23
        start = Vector((x, y, TOP+1+6.65*z)) + forward*.62
        tip = start + forward*rng.uniform(.28, .6) + Vector((0, 0, rng.uniform(.52, .98)))
        ridge = (start+tip)/2 + forward*.21
        model.solid("sprig" if rng.random() < .62 else "hedge",
                    [start, ridge-side, ridge+forward*.12, ridge+side, tip],
                    [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)])


def dressed_stone(model: Model, mat: str, lo: tuple[float, float, float],
                  hi: tuple[float, float, float], frame: Matrix, rng: random.Random) -> None:
    x, y, z = ((a + b) / 2 for a, b in zip(lo, hi, strict=True))
    w, d, h = (b - a for a, b in zip(lo, hi, strict=True))
    edge = ((1, .72), (.72, 1), (0, 1), (-.72, 1), (-1, .72), (-1, 0),
            (-1, -.72), (-.72, -1), (0, -1), (.72, -1), (1, -.72), (1, 0))
    rings = []
    for level, scale in ((-.5, .92), (-.35, 1), (.19, 1), (.35, .99), (.5, .92)):
        rings.append([(x + u*w*.5*scale*rng.uniform(.94, 1.018), y + v*d*.5*scale*rng.uniform(.94, 1.018),
                       z + h*(level + rng.uniform(-.025, .025))) for u, v in edge])
    model.loft(mat, rings, frame, smooth=False)


def landmark_turf(model: Model, seed: int, worn: list[tuple[float, float, float]]) -> None:
    material("grass", "#709b46", grain=.72, vary=.48, rough=.94)
    material("meadow-blade", "#547c35", grain=10, vary=.36, rough=.94)
    material("meadow-tip", "#88a64d", grain=13, vary=.27, rough=.94)
    plinth(model, 23, "grass")
    rng = random.Random(seed)
    for _ in range(3700):
        x, y = rng.uniform(-22.35, 22.35), rng.uniform(-22.35, 22.35)
        density = .54 + .22*math.sin(.38*x+.48*y)+.17*math.cos(.74*y-.25*x)
        if rng.random() > density or any((x-a)**2+(y-b)**2 < r*r for a, b, r in worn):
            continue
        for _ in range(rng.randint(2, 5)):
            z = rng.uniform(.075, .36)
            a = rng.uniform(0, math.tau)
            face = Vector((math.cos(a), math.sin(a), 0))
            side = Vector((-face.y, face.x, 0))*rng.uniform(.013, .033)
            base = Vector((x, y, TOP-.006))+face*rng.uniform(.017,.19)
            crease = base+face*z*.35+Vector((0, 0, z*.69))
            tip = base+face*z*.78+Vector((0, 0, z))
            model.solid("meadow-tip" if rng.random() < .37 else "meadow-blade",
                        [base, crease-side, crease+face*.013, crease+side, tip],
                        [(0,1,2), (0,2,3), (1,4,2), (2,4,3)])


def stone_pores(name: str, scale: float, depth: float) -> None:
    tree = MATERIALS[name].node_tree
    assert tree is not None
    surface = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    coords = next(node for node in tree.nodes if node.type == "TEX_COORD")
    pores = tree.nodes.new("ShaderNodeTexVoronoi")
    socket(pores.inputs, "Scale").default_value = scale
    tree.links.new(coords.outputs["Object"], pores.inputs["Vector"])
    pits = tree.nodes.new("ShaderNodeMapRange")
    socket(pits.inputs, "From Min").default_value = .14
    socket(pits.inputs, "From Max").default_value = .38
    socket(pits.inputs, "To Min").default_value = .28
    tree.links.new(pores.outputs["Distance"], pits.inputs["Value"])
    normal_links = surface.inputs["Normal"].links
    assert normal_links
    normal = normal_links[0].from_socket
    assert normal is not None
    bump = tree.nodes.new("ShaderNodeBump")
    socket(bump.inputs, "Strength").default_value = .54
    socket(bump.inputs, "Distance").default_value = depth
    tree.links.new(normal, bump.inputs["Normal"])
    tree.links.new(pits.outputs["Result"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], surface.inputs["Normal"])
    colour_links = surface.inputs["Base Color"].links
    assert colour_links
    colour = colour_links[0].from_socket
    assert colour is not None
    shade = tree.nodes.new("ShaderNodeMixRGB")
    assert isinstance(shade, bpy.types.ShaderNodeMixRGB)
    assert shade.inputs and shade.outputs
    shade.blend_type = "MULTIPLY"
    socket(shade.inputs, "Fac").default_value = .32
    tree.links.new(colour, shade.inputs["Color1"])
    tree.links.new(pits.outputs["Result"], shade.inputs["Color2"])
    tree.links.new(shade.outputs["Color"], surface.inputs["Base Color"])


def moai(model: Model) -> None:
    figures = ((12.35, 6.0, 1.23, 96, False), (8.8, -12.7, .99, 78, False),
               (-10.8, -6.6, 1.07, 45, False), (-10.05, 10.65, 1.02, -12, True))
    landmark_turf(model, 29, [(x, y, 4.3) for x, y, *_ in figures])
    material("tuff", "#928b7b", grain=.71, vary=.29, rough=.91)
    weather_surface("tuff", "#b4ab8c", .83, .42, .047)
    stone_pores("tuff", 5.6, .11)
    material("ahu", "#777265", grain=1.5, vary=.39, rough=.91)
    weather_surface("ahu", "#8a8560", 1.1, .53, .14)
    material("scoria", "#8a6953", grain=2.2, vary=.46, rough=.92)
    weather_surface("scoria", "#66534a", 1.2, .42, .16)
    stone_pores("scoria", 4.6, .127)
    rng = random.Random(29)

    profile = [
        # Height, front, back, half-width.
        (0, 1.88, -1.62, 2.54), (.4, 1.91, -1.65, 2.63),
        (1.3, 1.93, -1.71, 2.52), (3.62, 1.56, -1.72, 2.33),
        (4.98, 1.53, -1.62, 2.33), (5.6, 1.34, -1.60, 2.01),
        (6.0, 1.30, -1.57, 1.65), (6.48, 1.88, -1.61, 1.60),
        (7.05, 1.82, -1.64, 1.65), (8.08, 1.55, -1.70, 1.65),
        (9.27, 1.38, -1.86, 1.77), (10.72, 1.29, -1.92, 1.98),
        (11.62, 1.49, -1.92, 2.0), (12.77, 1.55, -1.89, 1.89),
        (13.72, 1.39, -1.81, 1.78), (14.12, 1.04, -1.56, 1.52),
        (14.23, .78, -1.31, 1.19),
    ]

    def section(z: float) -> tuple[float, ...]:
        for lo, hi in pairwise(profile):
            if lo[0] <= z <= hi[0]:
                t = (z-lo[0])/(hi[0]-lo[0])
                return tuple((1-t)*a+t*b for a,b in zip(lo[1:],hi[1:],strict=True))
        raise ValueError(z)

    def ridge(u: float, v: float, width: float, height: float) -> float:
        return math.exp(-((u/width)**2+(v/height)**2))

    for index, (x, y, size, yaw, crown) in enumerate(figures):
        footing = Matrix.Translation((x,y,TOP)) @ Matrix.Rotation(math.radians(yaw),4,"Z")
        dressed_stone(model, "ahu", (-2.86,-3.0,-.18), (2.92,3.02,.30), footing, rng)
        for row in range(3):
            for column in range(3):
                u = -2.66 + row*1.78
                v = -2.89 + column*1.93
                dressed_stone(model, "ahu", (u,v,.20),
                              (u+1.73,v+1.87,.50+rng.uniform(-.062,.052)), footing, rng)
        breadth = (1.19, 1.13, 1.29, 1.17)[index]
        depth = (1.21, 1.09, 1.11, 1.12)[index]
        m = footing @ Matrix.Translation((0,0,.48)) @ Matrix.Diagonal(
            (size*depth, size*breadth, size, 1))
        rings = []
        heights = sorted({14.23*j/118 for j in range(119)}|{row[0] for row in profile})
        for z in heights:
            front, back, width = section(z)
            ring = []
            for i in range(84):
                a = i*math.tau/84
                c, s = math.cos(a), math.sin(a)
                xx = (front if c >= 0 else -back)*math.copysign(abs(c)**.46,c)
                yy = width*math.copysign(abs(s)**.83,s)
                u = abs(yy)
                if c > 0:
                    # Plane of the brow, recessed eyes, long nose and pursed lips.
                    brow_height = 10.87-.17*u
                    brows = .63*ridge(u-.94,z-brow_height,.81,.31)
                    hollow = -.23*ridge(u-.92,z-10.26,.57,.26)
                    cheek = .16*ridge(u-1.10,z-9.57,.45,.72)
                    nose = (.62*ridge(yy,z-9.24,.44,1.45)
                            +.62*ridge(yy,z-8.69,.50,.42))
                    alae = .19*ridge(u-.41,z-8.55,.19,.19)
                    lip_height = 7.54-.10*u*u
                    lips = (.24*ridge(yy,z-lip_height-.16,.84,.138)
                            -.17*ridge(yy,z-lip_height,.90,.074)
                            +.21*ridge(yy,z-lip_height+.15,.77,.127))
                    chin = .22*ridge(yy,z-6.88,.94,.33)
                    shoulder = .17*ridge(u-1.41,z-4.96,.56,.76)
                    arm = .24*ridge(u-1.86,z-3.37,.30,1.76)
                    hand = .15*ridge(u-.99,z-1.35,.68,.31)
                    fingers = sum(.057*ridge(u-.86,z-height-.056*u,.66,.039)
                                  for height in (1.11,1.24,1.37,1.50))
                    xx += (brows+hollow+cheek+nose+alae+lips+chin+shoulder+arm+hand+fingers)*min(1,c*4)
                # Long ear ridges emerge from the stone behind the cheek plane.
                ear_envelope = ridge(xx+.19,z-9.94,.44,1.68)
                yy += math.copysign(.27*ear_envelope+.09*ridge(xx+.34,z-8.23,.26,.34), s)
                dent = .013*math.sin(xx*8.1+z*2.9+index)*math.cos(yy*6.6-z*3.4)
                tool = .024*math.sin(a*7+z*1.32+index)+.008*math.sin(a*13-z*4.42)
                cap = .066*min(1,max(0,(z-12.9)))*math.sin(a*5.0+index*.63)
                ring.append((xx+(tool+dent)*c-.016*z, yy+(tool+dent)*s, z+cap))
            rings.append(ring)
        model.loft("tuff", rings, m)
        if crown:
            drum = []
            for z, radius in ((14.03,1.35),(14.13,1.64),(14.50,1.67),(14.76,1.51),(14.86,1.28)):
                drum.append([(-.30+radius*math.cos(a)+rng.uniform(-.072,.072),
                              radius*.98*math.sin(a)+rng.uniform(-.048,.048),
                              z+rng.uniform(-.063,.063)) for a in (j*math.tau/56 for j in range(56))])
            model.loft("scoria", drum, m)
    model.finish({"ahu": .082, "scoria": .071})


def weathered_sarsen(model: Model, mat: str, size: tuple[float, float, float],
                      frame: Matrix, rng: random.Random) -> None:
    width, depth, height = size
    sides = 40
    ring_angles = [math.tau*j/sides for j in range(sides)]
    angles = [(math.cos(a), math.sin(a)) for a in ring_angles]
    seed = rng.uniform(0, math.tau)
    lean_x, lean_y, crown = (rng.uniform(-.19,.19) for _ in range(3))
    shoulders = [(.974+.027*math.cos(a*8+seed), .977+.029*math.sin(a*9+seed))
                 for a in ring_angles]
    rings = []
    for z, edge in ((0,.92),(.028,.99),(.105,1),(.21,.987),(.34,.97),(.48,.95),(.62,.97),
                    (.75,.92),(.86,.94),(.93,.89),(.98,.83),(1,.70)):
        ring = []
        for i, ((c, s), a) in enumerate(zip(angles, ring_angles, strict=True)):
            shape_x, shape_y = shoulders[i]
            # Low-frequency warping preserves broad faces and irregular natural fractures.
            ripple = .055*math.sin(a*3+z*7+seed)+.025*math.sin(a*7-z*11+seed)
            taper = edge*(1+ripple)
            cx = math.copysign(abs(c)**.30,c) * shape_x
            sy = math.copysign(abs(s)**.32,s) * shape_y
            x = width*.5*(cx*taper + lean_x*z + .047*math.sin(z*8+seed))
            y = depth*.5*(sy*taper + lean_y*z + .036*math.cos(z*11-seed))
            top = z**4*(crown*c + .08*math.sin(a*3+seed)+.027*math.cos(a*9))
            ring.append((x,y,z*height+min(.72,height*.33)*top))
        rings.append(ring)
    model.loft(mat, rings, frame)


def stonehenge(model: Model) -> None:
    landmark_turf(model, 30, [(0,0,6.4)])
    material("sarsen", "#aaa99f", grain=.76, vary=.51, rough=.92)
    weather_surface("sarsen", "#797d63", .94, .47, .11)
    stone_pores("sarsen", 6.3, .091)
    material("bluestone", "#8b8e88", grain=1.13, vary=.53, rough=.91)
    weather_surface("bluestone", "#666c55", .87, .43, .13)
    material("altar", "#96988b", grain=.86, vary=.46, rough=.93)
    weather_surface("altar", "#666e54", .71, .53, .16)
    rng = random.Random(30)

    def at(x: float, y: float, direction: float, z: float = TOP-.04, lean: float = 0) -> Matrix:
        return Matrix.Translation((x,y,z)) @ Matrix.Rotation(math.radians(direction),4,"Z") @ Matrix.Rotation(
            math.radians(lean),4,"Y")

    def upright(x: float, y: float, angle: float, w: float, d: float, h: float, lean: float = 0) -> None:
        weathered_sarsen(model, "sarsen", (w,d,h), at(x,y,angle,lean=lean), rng)

    def fallen(x: float, y: float, angle: float, length: float, width: float, height: float, mat: str) -> None:
        weathered_sarsen(model, mat, (length,width,height), at(x,y,angle), rng)

    # Wider spacing lets the broken circle and the gaps under the lintels read at tile scale.
    for direction, radius, h, w, lean in (
        (4,16.2,5.3,3.0,-4),(29,16.8,4.7,2.6,6),(46,17.5,5.4,3.0,-5),
        (105,17.0,5.5,2.4,3),(128,17.65,6.5,2.9,-7),(168,17.6,7.5,3.35,4),
        (188,16.7,6.67,3.3,-5),(225,15.8,8.6,3.45,2),(266,16.45,7.18,3.3,-6),
        (306,16.9,5.4,2.6,7),(333,17.1,6.1,2.7,-6),(350,15.8,4.18,3.0,5),
    ):
        angle = math.radians(direction)
        x,y = radius*math.cos(angle),radius*math.sin(angle)
        upright(x,y,direction+85,w, 2.1+rng.uniform(-.31,.39), h,lean)

    for x,y,yaw,h,span in ((-9.8,-4.7,-21,8.25,5.45),(5.4,-12.4,18,7.35,5.25),
                            (-1.3,15.55,16,6.0,5.65)):
        angle = math.radians(yaw)
        for side in (-1,1):
            px = x+math.cos(angle)*side*span/2
            py = y+math.sin(angle)*side*span/2
            upright(px,py,yaw+rng.uniform(-6,6),2.39,2.39,h+rng.uniform(-.17,.16),-side*2.1)
        weathered_sarsen(model, "sarsen", (span+2.13,2.17,1.5), at(x,y,yaw,TOP+h-.11,-1.5), rng)

    for x,y,angle,length,width,height,mat in (
        (-1.9,-1.6,42,7.73,2.62,1.12,"sarsen"),
        (2.8,-4.9,58,6.34,2.32,1.22,"sarsen"),
        (2.7,1.9,116,4.40,2.42,.85,"altar"),
        (-4.7,5.27,-21,4.54,1.95,.58,"bluestone"),
        (9.8,6.15,-45,3.7,1.84,.76,"bluestone"),
        (-14.4,3.6,58,4.72,2.27,.77,"sarsen"),
        (12.9,-7.8,86,3.62,1.54,.59,"bluestone"),
        (8.27,16.48,140,4.58,2.38,.67,"sarsen"),
    ):
        fallen(x,y,angle,length,width,height,mat)
    for x,y,angle,h in ((-7.21,8.83,54,3.2),(6.8,-8.14,-11,2.8),(-10.6,4.2,33,4.1),
                        (-3.5,-7.62,-32,5.4),(8.45,8.14,39,2.6),(5.0,11.1,78,2.4)):
        weathered_sarsen(model, "bluestone", (1.55,1.52,h), at(x,y,angle,lean=4), rng)
    model.finish({})


def eiffel(model: Model) -> None:
    material("iron", "#c6a678", rough=.47, metal=.22, vary=.12, grain=2.4)
    material("iron-champagne", "#e8cda1", rough=.39, metal=.22, vary=.10, grain=2.0)
    material("iron-angle", "#b79a6c", rough=.53, metal=.27, vary=.16)
    material("iron-upper", "#c3a67d", rough=.49, metal=.26, vary=.12)
    material("iron-plate", "#a58b64", rough=.55, metal=.23, vary=.15)
    material("iron-platform", "#646859", rough=.61, metal=.16, vary=.14, grain=1.7)
    material("iron-antenna", "#cfb17e", rough=.39, metal=.46, vary=.08)
    material("date-trunk", "#977849", rough=.83, vary=.34, grain=5.5)
    material("date-frond", "#539334", rough=.68, vary=.31, grain=2.7)
    material("lawn", "#559542", rough=.89, vary=.19, grain=1.7)
    weather_surface("iron", "#a18765", 1.15, .21, .018)
    weather_surface("iron-angle", "#887451", 1.18, .19, .023)
    weather_surface("iron-upper", "#a08b63", .91, .19, .024)
    plinth(model, 23, "lawn")
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2, 4, "Z")
        model.box("path", (0, -1.15, TOP-.04), (22.46, 1.15, TOP+.05), turn)
        model.box("coping", (22.18, -22.2, TOP-.06), (22.41, 22.2, TOP+.09), turn)
    for x in (-16.0, 16.0):
        for y in (-16.0, 16.0):
            model.box("path", (x-3.60,y-3.60,TOP-.05), (x+3.60,y+3.60,TOP+.045))
    model.frustum("path", (0, 0), TOP+.053, TOP+.084, 4.15, 4.15, 48)
    model.frustum("lawn", (0, 0), TOP+.083, TOP+.123, 3.69, 3.69, 48)
    for x, y, height, angle in (
            (19.2,-18.0,4.9,.32), (19.88,5.8,5.50,2.04), (19.93,11.6,5.0,.84),
            (-18.4,19.1,5.10,1.17), (5.7,19.56,4.77,2.6), (11.5,19.70,5.24,1.24),
            (-18.96,-11.7,5.27,.59), (-11.6,-19.05,4.85,3.4)):
        date_palm(model, x, y, height, angle)
    for x, y in ((18.8,-6.4), (-6.15,18.67), (-18.7,8.1), (7.64,-18.32)):
        planting(model, x, y, .68)
    model.finish({})
    model = Model()
    # Leg centre and half-width along height, then the single shaft above the second platform.
    legs = [(0, 13.45, 2.56), (2.20, 12.36, 2.39), (4.4, 11.27, 2.25), (6.6, 10.2, 2.12),
            (8.8, 9.16, 1.99), (11.60, 7.73, 1.78), (14.4, 6.35, 1.59),
            (17.2, 5.10, 1.43), (20, 3.88, 1.29)]
    shaft = [(20.0, 5.17), (23.6, 4.74), (27.2, 4.34), (30.8, 3.95), (34.4, 3.56), (38, 3.19),
             (41.6, 2.84), (45.2, 2.50), (48.8, 2.18), (52.4, 1.89)]
    base = TOP + .90
    rail, brace = .56, .22
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        model.box("pier", (sx * 13.45 - 3.4, sy * 13.45 - 3.4, TOP), (sx * 13.45 + 3.4, sy * 13.45 + 3.4, base))
        model.box("granite", (sx*13.45-3.23, sy*13.45-3.23, base-.24), (sx*13.45+3.23, sy*13.45+3.23, base+.17))

        def corners(c: float, h: float, z: float, *, sx=sx, sy=sy) -> list[Vector]:
            return [Vector((sx * c + dx * h, sy * c + dy * h, base + z)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

        for (z0, c0, h0), (z1, c1, h1) in pairwise(legs):
            lo, hi = corners(c0, h0, z0), corners(c1, h1, z1)
            for i in range(4):
                model.beam("iron-champagne", lo[i], hi[i], rail)
                model.box("iron-plate", hi[i]-Vector((.44, .44, .38)), hi[i]+Vector((.44, .44, .38)))
                if z0 == 0:
                    model.box("iron-plate", lo[i]-Vector((.52,.52,.02)), lo[i]+Vector((.52,.52,.22)))
                for side in (-1, 1):
                    for z in (-.23, .23):
                        sphere(model, "iron", hi[i]+Vector((.44*side, 0, z)), (.125, .125, .125), IDENTITY, part="rivets")
                j = (i + 1) % 4
                outward = (hi[i]+hi[j])/2 - Vector((sx*c1, sy*c1, base+z1))
                outward.normalize()
                for post in (i, j):
                    model.beam("iron-angle", lo[post]+outward*.30, hi[post]+outward*.30, .17)
                saddle = [(lo[i]*.79+hi[j]*.21), (lo[j]*.5+lo[i]*.5), (lo[i]*.77+hi[i]*.23)]
                model.solid("iron-plate", saddle, [(0, 1, 2)])
                model.beam("iron", lo[i], hi[j], brace)
                model.beam("iron-angle", lo[j], hi[i], brace)
                model.beam("iron", hi[i], hi[j], brace)
                a, b = (lo[i]+hi[i])/2, (lo[j]+hi[j])/2
                model.beam("iron", a, b, .105)
        if sx == sy:
            a = Vector((sx*12.56, sy*12.56, base+.8))
            b = Vector((sx*4.16, sy*4.16, base+19.75))
            for side in (-1, 1):
                shift = Vector((side*.42, -side*.42, 0))
                model.beam("iron-plate", a+shift, b+shift, .16)
            model.box("glass", (sx*6.6-.51, sy*6.6-.51, base+11.7), (sx*6.6+.51, sy*6.6+.51, base+13.07))
    for (z0, h0), (z1, h1) in pairwise(shaft):
        lo = [Vector((dx * h0, dy * h0, base + z0)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        hi = [Vector((dx * h1, dy * h1, base + z1)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i+1) % 4
            model.beam("iron-champagne", lo[i], hi[i], rail*.85)
            model.beam("iron-angle", lo[i]*.84+lo[j]*.16, hi[i]*.84+hi[j]*.16, .14)
            model.beam("iron-upper", lo[i], hi[j], brace*.9)
            model.beam("iron-angle", lo[j], hi[i], brace*.9)
            model.beam("iron-upper", hi[i], hi[j], brace)
            model.box("iron-plate", hi[i]-Vector((.26,.26,.19)), hi[i]+Vector((.26,.26,.19)))
    # Decorative arches on each face beneath the first platform.
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        points = []
        for k in range(33):
            t = math.pi*k/32
            y = 11.48*math.cos(t)
            z = .32+7.81*math.sin(t)**.67
            points.append(Vector((15.14-z*.465,y,base+z)))
        for k, (a, b) in enumerate(pairwise(points)):
            model.beam("iron-champagne", a, b, .43, turn, depth=.56)
            chord = Vector((-.15, 0, .57))
            model.beam("iron-angle", a+chord, b+chord, .24, turn)
            model.beam("iron-plate", a if k%2 else b, b+chord if k%2 else a+chord, .13, turn)
            if 6 <= k <= 26 and k%2 == 0:
                model.beam("iron-angle", a+chord, (11.40, a.y, base + 8.84), .135, turn)
    for z, half, depth in ((8.8, 11.45, .83), (20.0, 6.74, .73)):
        model.box("iron-platform", (-half, -half, base+z+.18), (half, half, base+z+depth))
        model.box("iron-champagne", (-half-.15,-half-.15,base+z+depth),
                  (half+.15,half+.15,base+z+depth+.23))
        floor = base + z + depth + .23
        for face in range(4):
            turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
            model.beam("iron-champagne", (half, -half, floor-depth), (half, half, floor-depth), .19, turn)
            model.beam("iron-champagne", (half, -half, floor+.68), (half, half, floor+.68), .13, turn)
            divisions = round(half * 1.6)
            for i in range(divisions + 1):
                y = half * (2 * i / divisions - 1)
                model.beam("iron-angle", (half, y, floor-depth), (half, y, floor+.83), .15, turn)
                if i:
                    middle = y-half/divisions
                    model.beam("iron-plate", (half+.03, middle, floor-depth), (half+.03, middle, floor-.45), .07, turn)
            model.beam("iron-angle", (half, -half, floor+.36), (half, half, floor+.36), .125, turn)
    top = base + 52.4
    model.box("iron-champagne", (-2.52,-2.52,top), (2.52,2.52,top+.23))
    model.box("iron-platform", (-2.41,-2.41,top+.23), (2.41,2.41,top+.55))
    model.box("glass", (-1.40,-1.40,top+.55), (1.40,1.40,top+2.36))
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2,4,"Z")
        for y in (-1.63,-.82,0,.82,1.63):
            model.beam("iron-champagne", (1.64,y,top+.46), (1.57,y,top+2.45), .14, turn)
        model.beam("iron-champagne", (1.54,-1.65,top+1.48), (1.54,1.65,top+1.48), .11, turn)
        for y in (-2.29,-1.15,0,1.15,2.29):
            model.beam("iron-angle", (2.3,y,top+.4), (2.3,y,top+1.07), .10, turn)
        model.beam("iron-angle", (2.3,-2.31,top+1.07), (2.3,2.31,top+1.07), .11, turn)
    model.box("iron-champagne", (-1.83,-1.83,top+2.35), (1.83,1.83,top+2.55))
    model.frustum("iron-upper", (0,0), top+2.55, top+3.25, 1.48, .60, 4, turn=math.pi/4, smooth=False)
    model.frustum("iron-antenna", (0,0), top+3.23, top+6.98, .57, .475, 12)
    model.frustum("iron-antenna", (0,0), top+6.98, top+9.28, .465, .42, 12)
    model.frustum("iron-champagne", (0,0), top+9.28, top+11.76, .34, .31, 10)
    for height, radius in ((3.26,.71), (5.35,.51), (6.98,.40), (9.22,.45), (11.35,.38)):
        model.frustum("iron-champagne",(0,0),top+height,top+height+.10,radius,radius,16)
    sculpture = model.finish({"pier": .20, "iron": .025, "iron-champagne": .028,
                              "iron-angle": .02, "iron-upper": .024, "iron-platform": .045})
    spread = Matrix.Diagonal((1.19, 1.19, 1, 1))
    for obj in sculpture.values():
        obj.matrix_world = spread @ obj.matrix_world


def liberty(model: Model) -> None:
    material("liberty-stone", "#a29f94", rough=.85, vary=.16, grain=1.28, blocks=1.9)
    material("liberty-dressed", "#c4bdb0", rough=.8, vary=.14, grain=1.6)
    material("liberty-recess", "#4d463e", rough=.88, vary=.14, grain=1.2)
    material("liberty-copper", "#479e99", rough=.57, metal=.25, vary=.095, grain=1.85)
    material("liberty-trim", "#3c8480", rough=.55, metal=.26, vary=.12, grain=1.6)
    material("liberty-lettering", "#255759", rough=.61, metal=.15, vary=.08)
    material("liberty-eyes", "#457e76", rough=.65, metal=.22, vary=.12, grain=1.85)
    material("liberty-glazing", "#203839", rough=.48, metal=.07, vary=.1)
    material("liberty-gilt", "#f2b933", rough=.34, metal=.60, vary=.15, grain=2.8, glow=.09)
    weather_surface("liberty-stone", "#827d71", .68, .28, .08)
    weather_surface("liberty-copper", "#326e69", .74, .335, .017)
    plinth(model, 23, "lawn")
    liberty_pedestal(model)
    statue(model, TOP + 18.16)
    sculpture = model.finish({"liberty-stone": .11, "liberty-dressed": .095, "granite": .075, "coping": .065,
                              "liberty-tablet": .19, "liberty-tablet-face": .06})
    drapery = sculpture["liberty-garment"]
    weld = drapery.modifiers.new("Join sleeves to garment", "REMESH")
    assert isinstance(weld, bpy.types.RemeshModifier)
    weld.mode = "VOXEL"
    weld.voxel_size = .115
    weld.use_smooth_shade = True
    smooth = drapery.modifiers.new("Smooth copper joins", "SMOOTH")
    assert isinstance(smooth, bpy.types.SmoothModifier)
    smooth.factor = .83
    smooth.iterations = 5


def liberty_pedestal(model: Model) -> None:
    stone, trim, recess = "liberty-stone", "liberty-dressed", "liberty-recess"
    height_scale = .67
    base_turn = (Matrix.Translation((0, 0, TOP * (1 - height_scale)))
                 @ Matrix.Diagonal((1, 1, height_scale, 1))
                 @ Matrix.Rotation(math.radians(8), 4, "Z"))
    courses = (
        (18.15, 0, .73), (17.9, .73, 1.23), (16.9, 1.23, 1.82),
        (15.63, 1.82, 2.41), (14.34, 2.41, 3.04), (13.15, 3.04, 3.67),
        (11.97, 3.67, 4.38), (11.18, 4.38, 5.31),
    )
    for half, low, high in courses:
        mat = trim if low in (.73, 3.67, 4.38) else stone
        model.box(mat, (-half, -half, TOP + low), (half, half, TOP + high), base_turn)
    model.taper(stone, (-11.12, -11.12, TOP + 5.31), (11.12, 11.12, TOP + 17.73),
                (.73, .73), base_turn)
    for half, low, high in (
        (8.42, 17.51, 18.12), (8.71, 18.12, 18.61), (8.26, 18.61, 22.4),
        (8.55, 22.32, 22.79), (9.02, 22.79, 23.26), (9.3, 23.26, 23.99),
        (8.88, 23.99, 24.77), (8.71, 24.77, 25.19), (7.72, 25.19, 26.43),
        (8.33, 26.43, 27.14),
    ):
        mat = stone if low in (18.61, 23.99, 25.19) else trim
        model.box(mat, (-half, -half, TOP + low), (half, half, TOP + high), base_turn)
    for face in range(4):
        turn = base_turn @ Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-5.54, -2.77, 0, 2.77, 5.54):
            arch = [(y - .72, TOP + 19.02), (y + .72, TOP + 19.02)]
            arch.extend((y + .72 * math.cos(k * math.pi / 12), TOP + 21.14 + .72 * math.sin(k * math.pi / 12))
                        for k in range(13))
            window = turn @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
            model.prism(recess, arch, 8.24, 8.29, window)
            model.box(trim, (8.2, y - .91, TOP + 18.91), (8.53, y + .91, TOP + 19.07), turn)
        for y in (-7.0, -4.15, -1.39, 1.39, 4.15, 7.0):
            model.box(trim, (8.21, y - .27, TOP + 18.55), (8.59, y + .27, TOP + 22.4), turn)
            for low, high in ((18.57, 18.76), (22.08, 22.39)):
                model.box(trim, (8.2, y - .36, TOP + low), (8.69, y + .36, TOP + high), turn)
        for y in (-8.48, 8.48):
            model.beam(trim, (10.98, y, TOP + 5.45), (8.18, y * .76, TOP + 17.15),
                       1.12, turn, depth=.46)
        for y in (-6.6, 0, 6.6):
            model.box(trim, (8.82, y - 1.15, TOP + 24.01), (9.12, y + 1.15, TOP + 24.65), turn)
        for y in (-3.64, 3.64):
            model.box(trim, (11.03, y - .55, TOP + 5.22), (11.45, y + .55, TOP + 5.96), turn)
    model.box(recess, (10.55, -1.13, TOP + 5.25), (11.12, 1.13, TOP + 8.1), base_turn)
    model.box(trim, (10.36, -1.56, TOP + 8.1), (11.24, 1.56, TOP + 8.41), base_turn)
    for side in (-1, 1):
        y = side * 2.68
        model.box(trim, (10.35, y - .42, TOP + 5.23), (11.32, y + .42, TOP + 6.08), base_turn)
    for step in range(13):
        end = 21.85 - .86 * step
        height = TOP + .403 * (step + 1)
        model.box(trim, (10.6, -2.63, TOP), (end, 2.63, height), base_turn)
        for side in (-1, 1):
            y = side * 2.69
            model.box(stone, (10.6, y - .24, TOP), (end - .12, y + .24, height + .12), base_turn)
    for side in (-1, 1):
        for x in (-19.5, 18.9):
            planting(model, x, side * 19.5, 1.08)
        lantern(model, 21, side * 4.4, TOP)


def liberty_head(model: Model, m: Matrix) -> None:
    jade, trim, glass = "liberty-copper", "liberty-trim", "liberty-glazing"
    head_pose = (m @ Matrix.Translation((-.36, -.34, 21.12)) @ Matrix.Rotation(math.radians(16), 4, "Z")
                 @ Matrix.Rotation(math.radians(-22), 4, "Y"))
    head = head_pose @ Matrix.Diagonal((1.12, 1.28, 1.18, 1)) @ Matrix.Translation((0, 0, -21.22))
    ray_pose = head_pose @ Matrix.Translation((0, 0, -21.22))
    contour = (
        (20.08, .355, .39, -.15), (20.57, .481, .492, -.116), (20.81, .672, .622, -.015),
        (21.02, .84, .73, .031), (21.32, .90, .846, .040), (21.66, .915, .945, .038),
        (22.05, .879, .938, .035), (22.47, .878, .906, .014), (22.76, .854, .86, -.016),
        (23.03, .74, .74, -.19), (23.29, .47, .51, -.20), (23.38, .10, .10, -.22),
    )

    def face_relief(y: float, z: float) -> float:
        nose = .252 * math.exp(-((z - 21.846) / .421)**2 - (y / .154)**2)
        nose += .177 * math.exp(-((z - 21.60) / .166)**2 - (y / .191)**2)
        nose += .102 * math.exp(-((z - 21.55) / .107)**2 - ((abs(y) - .145) / .10)**2)
        nose -= .035 * math.exp(-((z - 21.51) / .041)**2 - ((abs(y) - .112) / .058)**2)
        eye_x = (abs(y) - .439) / .252
        eye_center = 22.008 + .047 * eye_x
        envelope = max(0., 1 - eye_x**2)
        eye = -.096 * math.exp(-((z - eye_center) / .181)**2 - eye_x**4)
        eye += .143 * envelope**.86 * math.exp(-((z - eye_center) / (.049 + .071 * envelope))**2)
        eye += .045 * envelope * math.exp(-((z - eye_center - .109 * envelope) / .034)**2)
        eye -= .033 * envelope * math.exp(-((z - eye_center - .147 * envelope) / .031)**2)
        eye += .025 * envelope * math.exp(-((z - eye_center + .083 * envelope) / .042)**2)
        iris = ((abs(y) - .426) / .073)**2 + ((z - eye_center - .014) / .078)**2
        eye -= .028 * math.exp(-((iris - .77) / .34)**2) + .053 * math.exp(-iris * 4.6)
        brow_height = 22.155 + .06 * math.exp(-((abs(y) - .43) / .18)**2)
        brow = .069 * math.exp(-((z - brow_height) / .116)**2 - ((abs(y) - .435) / .285)**2)
        cheek = .116 * math.exp(-((z - 21.69) / .245)**2 - ((abs(y) - .616) / .226)**2)
        cheek -= .041 * math.exp(-((z - 21.37) / .28)**2 - ((abs(y) - .585) / .22)**2)
        lips = .098 * math.exp(-((z - 21.273) / .076)**2 - (y / .332)**4)
        lips += .092 * math.exp(-((z - 21.157) / .085)**2 - (y / .285)**4)
        lips -= .043 * math.exp(-((z - 21.218) / .033)**2 - (y / .363)**4)
        chin = .054 * math.exp(-((z - 20.947) / .169)**2 - (y / .367)**2)
        return nose + eye + brow + cheek + lips + chin

    rings = []
    for i, (low, high) in enumerate(pairwise(contour)):
        p0 = Vector(contour[max(0, i - 1)][1:])
        p1, p2 = Vector(low[1:]), Vector(high[1:])
        p3 = Vector(contour[min(len(contour) - 1, i + 2)][1:])
        for j in range(12):
            t = j / 12
            h = low[0] + (high[0] - low[0]) * t
            rx, ry, cx = .5 * (2 * p1 + (p2 - p0) * t
                               + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
                               + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3)
            ring = []
            for k in range(176):
                angle = k * math.tau / 176
                cos = math.cos(angle)
                y = ry * math.sin(angle)
                # A flatter front carries planar cheeks into the rounded temples.
                x = cx + rx * math.copysign(abs(cos)**.77, cos) + face_relief(y, h) * max(0, cos)**.85
                ring.append((x, y, h))
            rings.append(ring)
    model.loft(jade, rings, head)
    for side in (-1, 1):
        # The incised pupils have a slightly deeper patina than the eyelids.
        pupil_y, pupil_z = .426, 22.024
        pupil_cos = math.sqrt(1 - (pupil_y / .938)**2)
        pupil_x = .035 + .883 * pupil_cos**.77 + face_relief(pupil_y, pupil_z) * pupil_cos**.85
        sphere(model, "liberty-eyes", (pupil_x + .015, side * pupil_y, pupil_z), (.018, .044, .049), head)
        sphere(model, jade, (-.02, side * .933, 21.48), (.214, .116, .288), head)
        sphere(model, trim, (.11, side * 1.006, 21.54), (.064, .039, .109), head)

        # Broad, center-parted rolls sweep across the forehead into ribbed temple locks.
        points = []
        faces = []
        segments, strands = 27, 100
        for i in range(segments + 1):
            v = i / segments
            for j in range(strands + 1):
                u = j / strands
                z_low = 22.87 - .58 * math.sin(u * math.pi / 2)**.78 + .028 * math.sin(9 * u)
                z_high = 23.20 - .32 * u**2
                z = z_low + v * (z_high - z_low)
                y = side * (.012 + .976 * u + .13 * math.sin(v * math.pi) * u**1.8)
                relief = math.sin(v * math.pi)**.68
                ribbing = .014 * math.cos(math.tau * (13 * u + .39 * math.sin(v * 4 + u * 4) + .22 * math.sin(11 * u)))
                x = .852 - .71 * u**2.6 - .23 * v + relief * (.153 + ribbing)
                points.append((x, y, z))
        stride = strands + 1
        for i in range(segments):
            for j in range(strands):
                index = i * stride + j
                quad = (index, index + 1, index + stride + 1, index + stride)
                faces.append(quad if side == 1 else quad[::-1])
        model.solid(jade, points, faces, head, True)
        for j in range(6):
            offset = j * .104
            liberty_arm(model, jade, [
                ((.37 - offset, side * .976, 22.64 + offset * .14), .111, .129),
                ((.24 - offset, side * 1.103, 22.29), .133, .143),
                ((.02 - offset, side * 1.136, 21.98 - offset * .21), .142, .132),
                ((-.12 - offset, side * 1.029, 21.65 - offset * .47), .131, .135),
                ((-.34 - offset, side * .988, 21.23 - offset * .49), .13, .135),
                ((-.44 - offset, side * 1.011, 20.88 - offset * .32), .112, .118),
                ((-.54 - offset, side * .91, 20.67 + offset * .03), .054, .074),
            ], head, drapery=.033)
    sphere(model, jade, (-.65, 0, 22.18), (.58, .856, 1.105), head)
    sphere(model, jade, (-.96, 0, 21.43), (.42, .64, .54), head)

    # The oval gallery has twenty-five recessed panes under its overhanging cornice.
    crown = head @ Matrix.Translation((-.28, 0, 23.015)) @ Matrix.Diagonal((.89, 1.04, .90, 1))
    for profile in (
        ((-.042, 1.02), (.024, 1.115), (.087, 1.148), (.128, 1.138), (.151, 1.127)),
        ((.469, 1.145), (.489, 1.175), (.533, 1.186), (.568, 1.17), (.592, 1.12),
         (.624, .999), (.66, .873), (.694, .722), (.724, .528), (.745, .31), (.752, .065)),
    ):
        rings = [[(radius * math.cos(t), radius * math.sin(t), z)
                  for t in (k * math.tau / 120 for k in range(120))] for z, radius in profile]
        model.loft(jade, rings, crown)
    model.frustum(glass, (0, 0), .15, .495, 1.081, 1.114, 72, crown)
    for k in range(25):
        mullion = crown @ Matrix.Rotation(math.tau * (k + .5) / 25, 4, "Z")
        model.beam(jade, (1.102, 0, .129), (1.167, 0, .51), .085, mullion)
    for k, length in enumerate((2.75, 3.16, 3.67, 3.86, 3.62, 3.13, 2.72)):
        angle = math.radians(-81 + 27 * k)
        ray = ray_pose @ Matrix.Translation((-.70, 0, 23.25)) @ Matrix.Rotation(angle, 4, "X")
        base, shoulder = .92, 1.39
        model.solid(jade, [(-.135, -.205, base), (.11, 0, base), (-.135, .205, base), (-.26, 0, base),
                           (-.19, -.205, shoulder), (.135, 0, shoulder), (-.19, .205, shoulder), (-.31, 0, shoulder),
                           (-.38, .02, length)],
                    [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                     (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8)], ray)


def statue(model: Model, z: float) -> None:
    m = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.radians(27), 4, "Z") @ Matrix.Diagonal((3.33, 3.33, 2.922, 1))
    jade = "liberty-copper"
    profile = (
        (.20, 2.2, 2.45, -.17, .14), (.77, 2.31, 2.52, -.19, .04), (2.3, 2.28, 2.48, -.17, -.09),
        (4.65, 2.18, 2.36, -.12, -.24), (7.1, 2.1, 2.17, -.03, -.29), (9.4, 1.89, 2.11, .15, -.23),
        (11.6, 1.73, 1.97, .18, -.03), (13.4, 1.49, 1.85, .11, .18), (15.2, 1.4, 1.86, .01, .24),
        (17.1, 1.6, 2.06, .02, .13), (18.4, 1.42, 2.25, -.12, -.15), (19.1, 1.16, 1.93, -.28, -.28),
        (19.62, .74, .93, -.30, -.35), (20.83, .603, .6, -.28, -.32),
    )
    # The stance opens over the forward foot, with a diagonal sweep from shoulder to hip.
    rings = []
    skirt = ((-2.91, .24, .17), (-2.24, .26, .16), (-1.58, .19, .17), (-.98, .27, .14),
             (-.59, .16, .10), (-.25, .31, .14), (.30, .36, .16), (.84, .28, .14),
             (1.28, .18, .12), (1.79, .30, .19), (2.35, .21, .15), (2.77, .18, .16))
    mantle = ((8.65, .095, .31, .52), (10.98, .137, .46, .26), (13.15, .155, .43, -.36),
              (15.32, .196, .42, -.55), (16.67, .082, .31, -.72))
    for low, high in pairwise(profile):
        steps = math.ceil((high[0] - low[0]) * 10)
        for j in range(steps):
            h, rx, ry, cx, cy = (a + (b - a) * j / steps for a, b in zip(low, high, strict=True))
            ring = []
            for i in range(168):
                t = i * math.tau / 168 - math.pi
                folds = 0.0
                for angle, depth, width in skirt:
                    drift = .038 * h * math.sin(angle * 1.8) - .15 * math.sin(h * .31 + angle * 1.9)
                    offset = math.remainder(t - angle - drift, math.tau)
                    folds += depth * (math.exp(-(offset / width)**2) - .49 * math.exp(-((offset - width) / (.60 * width))**2))
                folds *= min(1., max(.10, (16.3 - h) / 13))
                diagonal = h - 6.01 * math.sin(t) - .78 * math.cos(2 * t)
                margin = max(0., min(1., (20.0 - h) / 3.0))
                mantle_weight = (.38 + .62 * max(0., math.cos(t))) * margin**.86
                for level, depth, width, sweep in mantle:
                    offset = diagonal - level + .66 * math.sin(2 * t + sweep) + sweep * .54 * math.sin(t)
                    gather = (.42 + .58 * math.exp(-(math.remainder(t - sweep, math.tau) / 1.34)**2))
                    folds += mantle_weight * gather * depth * (math.exp(-(offset / width)**2)
                                                              - .38 * math.exp(-((offset + width) / (width * .84))**2))
                hemline = 5.08 + 1.26 * math.sin(t + .3) + .35 * math.cos(3 * t - .11)
                folds += .086 * math.exp(-((h - hemline) / .37)**2)
                folds += .059 * math.exp(-((h - hemline - 1.13) / 1.17)**2)
                shoulder = 18.98 + .27 * math.sin(t) - .81 * math.cos(t) + .23 * math.cos(2 * t)
                folds += .073 * math.exp(-((h - shoulder) / .24)**2)
                folds += .041 * math.exp(-((h - shoulder + .45) / .23)**2)
                hem = (.17 * math.sin(t * 5 + .35) + .105 * math.sin(t * 11) + .18 * max(0, math.cos(t - .29)))
                factor = 1 + folds - .052
                ring.append((cx + rx * factor * math.cos(t), cy + ry * factor * math.sin(t), h + hem * math.exp(-h * .56)))
            rings.append(ring)
    model.loft(jade, rings, m, part="liberty-garment")

    sphere(model, jade, (1.72, .91, .34), (1.11, .48, .36), m)
    for i in range(5):
        sphere(model, jade, (2.48+.11*math.sin(i), .6+i*.133, .35), (.28, .094, .15), m)
    for i in range(4):
        link = m @ Matrix.Translation((1.85+i*.64, -1.67+.19*math.sin(i*1.8), .15)) @ Matrix.Rotation(i*math.pi/2, 4, "X")
        for j in range(10):
            a, b = j*math.tau/10, (j+1)*math.tau/10
            model.beam("copperdark", (.36*math.cos(a), .22*math.sin(a), 0),
                       (.36*math.cos(b), .22*math.sin(b), 0), .092, link)

    liberty_head(model, m)
    liberty_arm(model, jade, [
        ((-.14, -1.45, 18.47), .93, .83), ((.03, -1.93, 18.98), .96, .82),
        ((.20, -2.35, 19.73), .81, .75), ((.43, -2.58, 20.61), .67, .62),
        ((.62, -2.76, 21.46), .553, .534), ((.76, -2.82, 21.93), .524, .51),
    ], m, drapery=.094, part="liberty-garment")
    liberty_arm(model, jade, [
        ((.61, -2.75, 21.45), .49, .485), ((.76, -2.82, 21.94), .529, .504),
        ((.81, -2.88, 22.73), .562, .513), ((.77, -2.94, 23.55), .482, .437),
        ((.68, -2.98, 24.63), .396, .35), ((.58, -2.99, 25.40), .335, .315),
        ((.58, -2.99, 25.79), .354, .335),
    ], m, part="liberty-garment")
    liberty_torch(model, m @ Matrix.Translation((.62, -2.98, 0)))

    liberty_arm(model, jade, [
        ((-.24, 1.55, 18.62), .75, .747), ((-.06, 2.23, 18.51), .84, .8),
        ((.12, 2.75, 17.82), .732, .695), ((.45, 3.11, 16.59), .633, .58),
        ((.89, 3.29, 15.46), .62, .55), ((1.41, 3.14, 15.57), .49, .44),
        ((1.68, 2.79, 15.65), .381, .358), ((1.82, 2.59, 15.77), .329, .321),
    ], m, drapery=.085, part="liberty-garment")
    tablet = (m @ Matrix.Translation((1.28, 2.94, 17.56)) @ Matrix.Rotation(-.15, 4, "Y")
              @ Matrix.Rotation(.28, 4, "Z") @ Matrix.Rotation(-.54, 4, "X"))
    sphere(model, jade, (.09, .48, -1.83), (.296, .412, .26), tablet)
    book = tablet @ Matrix.Rotation(-math.pi/2, 4, "Y")
    model.prism(jade, [(-2.03, -1.25), (1.61, -1.25), (1.69, -.91), (2.03, -.78),
                      (2.03, .78), (1.69, .91), (1.61, 1.25), (-2.03, 1.25)],
                -.22, .22, book, part="liberty-tablet")
    model.box("liberty-trim", (.208, -1.09, -1.88), (.244, 1.09, 1.53), tablet, part="liberty-tablet-face")
    for k in range(4):
        y = .226 + .165 * k
        reach = .095 * math.sin((k + .5) * math.pi / 4)
        liberty_arm(model, jade, [
            ((.17, y, -1.94), .099, .103), ((.277, y, -1.80), .095, .092),
            ((.283, y, -1.62 + reach), .080, .082), ((.252, y, -1.55 + reach), .058, .064),
        ], tablet)
    sphere(model, jade, (.249, .85, -1.78), (.115, .13, .23), tablet)
    for level, line, size in ((.63, "JULY IV", .36), (.09, "MDCCLXXVI", .274)):
        lettering = bpy.data.curves.new("tablet inscription", "FONT")
        assert isinstance(lettering, bpy.types.TextCurve)
        lettering.body = line
        lettering.align_x = "CENTER"
        lettering.size = size
        lettering.extrude = .017
        lettering.bevel_depth = .006
        lettering.materials.append(MATERIALS["liberty-lettering"])
        inscription = bpy.data.objects.new("tablet inscription", lettering)
        inscription.matrix_world = tablet @ Matrix(((0, 0, 1, .246), (1, 0, 0, 0), (0, 1, 0, level), (0, 0, 0, 1)))
        scene = bpy.context.scene
        assert scene is not None
        scene.collection.objects.link(inscription)


def liberty_arm(model: Model, mat: str, sections, m: Matrix, drapery: float = 0.,
                part: str | None = None) -> None:
    extended = [sections[0], *sections, sections[-1]]
    interpolated = []
    for i in range(1, len(extended) - 2):
        previous, low, high, following = extended[i - 1:i + 3]
        points = [Vector((*centre, width, depth)) for centre, width, depth in (previous, low, high, following)]
        p0, p1, p2, p3 = points
        for step in range(7):
            t = step / 7
            interpolated.append(.5 * ((2 * p1) + (-p0 + p2) * t
                                       + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                                       + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    centre, width, depth = sections[-1]
    interpolated.append(Vector((*centre, width, depth)))
    rings = []
    for i, (x, y, z, width, depth) in enumerate(interpolated):
        start = interpolated[max(0, i - 1)].to_3d()
        end = interpolated[min(len(interpolated) - 1, i + 1)].to_3d()
        frame = (end - start).to_track_quat("Z", "Y").to_matrix()
        ring = []
        for k in range(56):
            angle = math.tau * k / 56
            twist = angle + z * .3
            folds = drapery * (.48 * math.cos(5 * twist) + .29 * math.cos(8 * twist + .7) + .23 * math.cos(z * 7 + angle))
            ring.append(Vector((x, y, z)) + frame @ Vector(((width + folds) * math.cos(angle),
                                                          (depth + folds) * math.sin(angle), 0)))
        rings.append(ring)
    model.loft(mat, rings, m, part=part)


def liberty_torch(model: Model, wrist: Matrix) -> None:
    jade, trim, gilt = "liberty-copper", "liberty-trim", "liberty-gilt"
    sphere(model, jade, (-.018, .003, 25.94), (.381, .405, .48), wrist)
    for j in range(4):
        y = -.224 + j * .13
        liberty_arm(model, jade, [
            ((.125, y, 25.71), .093, .094), ((.295, y, 25.85), .094, .095),
            ((.326, y + .015, 26.04), .086, .087), ((.239, y + .02, 26.127), .068, .074),
        ], wrist)
    sphere(model, jade, (.215, .285, 26.065), (.155, .117, .295), wrist)
    for lo, hi, low, high, mat in (
        (25.52, 27.16, .204, .243, trim), (26.36, 26.47, .254, .269, jade),
        (27.04, 27.17, .29, .307, jade), (27.15, 27.31, .306, .335, trim),
        (27.3, 27.59, .335, .449, jade), (27.58, 28.13, .449, .735, jade),
        (28.1, 28.21, .735, .798, trim), (28.2, 28.29, .848, .851, jade),
        (28.29, 28.4, .851, .823, trim), (28.39, 28.48, .827, .801, jade),
    ):
        model.frustum(mat, (0, 0), lo, hi, low, high, 40, wrist)
    for k in range(14):
        angle = math.tau * k / 14
        rot = wrist @ Matrix.Rotation(angle, 4, "Z")
        model.beam(trim, (.403, 0, 27.47), (.716, 0, 28.13), .058, rot)
        model.beam(gilt, (.412, 0, 27.52), (.727, 0, 28.12), .033, rot)
    flame = []
    profile = ((28.44, 0, 0, .57), (28.68, .012, -.035, .647), (29.02, .026, .009, .655),
               (29.46, -.06, .11, .57), (29.86, -.08, .12, .47), (30.31, .04, .032, .33),
               (30.67, .23, -.095, .205), (30.96, .26, -.27, .142), (31.224, .235, -.43, .021))
    for i, (low, high) in enumerate(pairwise(profile)):
        p0 = Vector(profile[max(0, i - 1)])
        p1, p2 = Vector(low), Vector(high)
        p3 = Vector(profile[min(i + 2, len(profile) - 1)])
        for j in range(8):
            t = j / 8
            h, x, y, r = .5 * (2 * p1 + (p2 - p0) * t
                               + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
                               + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3)
            ring = []
            for k in range(80):
                t = k * math.tau / 80
                radius = r * (1 + .13 * math.sin(5 * t + h * 1.85) + .095 * math.cos(3 * t - h * .7))
                ring.append((x + radius * math.cos(t), y + radius * math.sin(t), h))
            flame.append(ring)
    model.loft(gilt, flame, wrist)
    liberty_arm(model, gilt, [
        ((-.29, -.26, 28.77), .281, .252), ((-.46, -.34, 29.08), .225, .188),
        ((-.56, -.42, 29.55), .172, .127), ((-.51, -.53, 29.93), .103, .077),
        ((-.32, -.61, 30.30), .018, .02),
    ], wrist)
    liberty_arm(model, gilt, [
        ((.28, .26, 28.83), .253, .239), ((.47, .43, 29.21), .224, .173),
        ((.52, .54, 29.68), .129, .091), ((.42, .53, 30.14), .087, .072),
        ((.24, .52, 30.47), .015, .018),
    ], wrist)


@cache
def sphere_geometry():
    # Constructing each primitive in the growing BMesh scans all preceding spheres.
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
    bm.verts.index_update()
    points = [v.co.copy() for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return points, faces


def sphere(model: Model, mat: str, centre, axes, m: Matrix, part: str | None = None) -> None:
    points, faces = sphere_geometry()
    model.solid(mat, points, faces, m @ Matrix.Translation(centre) @ Matrix.Diagonal((*axes, 1)), True, part)


def pisa_court(model: Model) -> None:
    material("court-joint", "#696c68", rough=.93, grain=1.42)
    shades = ("#8d8e86", "#a7a59b", "#9d9c93", "#918b82", "#a29e93", "#969994")
    for i, shade in enumerate(shades):
        material(f"court-sett-{i}", shade, rough=.79, vary=.15, grain=1.25)
    material("pot-clay", "#a75a3d", rough=.68, vary=.22, grain=1.64, bands=.43)
    material("pot-band", "#cb8461", rough=.62, grain=1.18)
    material("pot-soil", "#514437", rough=.91, grain=1.71)
    material("citrus-branch", "#5e5140", rough=.79, vary=.17)
    material("citrus-leaf", "#476f36", rough=.48, vary=.23, grain=2.11)
    material("citrus-shade", "#315536", rough=.55, vary=.15)
    material("citrus-fruit", "#f4ab2b", rough=.62, vary=.15, grain=1.5)
    material("citrus-ripe", "#d57a2f", rough=.62, vary=.16, grain=1.9)
    plinth(model,23,"paving")
    model.box("court-joint",(-22.52,-22.51,TOP-.05),(22.52,22.51,TOP+.008))
    rng = random.Random(1064)
    span = 1.38
    for j in range(32):
        y = (j-15.5)*span
        for i in range(33):
            x = (i-16+.42*(j%2))*span
            if abs(x) > 21.94 or x*x+y*y < 9.54**2:
                continue
            u,v = rng.uniform(.56,.65),rng.uniform(.56,.64)
            mat = f"court-sett-{rng.randrange(len(shades))}"
            z = TOP+rng.uniform(.03,.078)
            model.prism(mat,[(x-u+.09,y-v),(x+u-.11,y-v),(x+u,y-v+.09),
                (x+u-.04,y+v),(x-u+.11,y+v+.019),(x-u,y+v-.08)],TOP-.027,z)
    for i in range(72):
        turn = Matrix.Rotation(math.tau*i/72,4,"Z")
        model.prism("court-sett-0",[(10.65,-.43),(11.11,-.45),(11.11,.45),(10.65,.43)],TOP-.014,TOP+.102,turn)
    for x,y,size in ((16.1,-15.6,1.09),(8.8,-19.05,1.),(-12.7,16.75,1.18),(17.55,16.8,.61)):
        citrus_planter(model,x,y,size,rng)


def citrus_planter(model: Model,x: float,y: float,size: float,rng: random.Random) -> None:
    m = Matrix.Translation((x,y,TOP+.075)) @ Matrix.Diagonal((size,size,size,1))
    for z0,z1,r0,r1,mat in ((0,.13,.74,.79,"pot-band"),(.13,.36,.79,.87,"pot-clay"),
            (.36,.94,.87,1.10,"pot-clay"),(.94,1.32,1.10,1.24,"pot-clay"),
            (1.32,1.44,1.24,1.32,"pot-band"),(1.44,1.53,1.32,1.28,"pot-clay")):
        model.frustum(mat,(0,0),z0,z1,r0,r1,28,m)
    model.frustum("pot-soil",(0,0),1.53,1.548,1.11,1.11,28,m)
    # Young citrus trees have a narrow trunk and an open, rounded canopy.
    sculpted_tube(model,"citrus-branch",[((0,0,1.4),.172,.139),((.09,.02,2.3),.136,.106),
                   ((-.06,.10,3.29),.089,.085),((.11,.20,4.72),.034,.025)],m)
    tips = []
    for i in range(8):
        a = i*math.tau/8+rng.uniform(-.27,.27)
        d = Vector((math.cos(a),math.sin(a),0))
        q = Vector((0,0,2.68+.20*(i%3)))+.22*d
        c = i%3
        end = Vector((0,0,3.95+.53*c))+(.92+.12*math.cos(i*2))*d
        sculpted_tube(model,"citrus-branch",[(q,.083,.069),((end+q)/2,.052,.043),(end,.021,.018)],m)
        tips.append(end)
    for i,tip in enumerate(tips):
        for j in range(36):
            a = rng.uniform(0,math.tau)
            d = rng.uniform(.03,.84)
            point = tip+Vector((d*math.cos(a),d*math.sin(a),rng.uniform(-.23,.69)))
            out = Vector((math.cos(a)*.59,math.sin(a)*.59,rng.uniform(-.21,.21)))
            edge = Vector((-out.y*.44,out.x*.44,.025))
            model.solid("citrus-leaf" if (i+j)%4 else "citrus-shade", [point,point+.42*out+edge,
                        point+out,point+.42*out-edge,point+.56*out+Vector((0,0,.033))],
                        [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],m)
        for j in range(3):
            a = math.tau*j/3+.42*i
            centre = tip+Vector((.37*math.cos(a),.37*math.sin(a),-.12+.25*j))
            r = rng.uniform(.136,.198)
            sphere(model,"citrus-ripe" if (j+i)%3 else "citrus-fruit",centre,(r,r,r*.96),m)


def lathe_section(model: Model, mat: str, rings, transform: Matrix) -> None:
    sides = len(rings[0])
    points = [point for row in rings for point in row]
    faces = [(n*sides+i,n*sides+(i+1)%sides,(n+1)*sides+(i+1)%sides,(n+1)*sides+i)
             for n in range(len(rings)-1) for i in range(sides)]
    model.solid(mat, points, faces, transform, smooth=True)


def pisa(model: Model) -> None:
    material("pisa-vein", "#cecab9", rough=.58, vary=.19, bands=.62, grain=.82)
    material("pisa-bell", "#6b5240", rough=.38, metal=.50, vary=.20, grain=1.22)
    material("bell-lip", "#986344", rough=.34, metal=.46, vary=.10, grain=1.18)
    material("pisa-recess", "#635c50", rough=.82, vary=.16, blocks=.58)
    material("pisa-timber", "#554437", rough=.66, vary=.12, bands=.34)
    weather_surface("pisa-bell", "#496252", 1.35, .41, .029)
    weather_surface("pisa-vein", "#969382", .77, .43, .07)
    pisa_court(model)
    material("pisa-prop", "#a28a63", rough=.71, bands=.72, grain=.78, vary=.16)
    model.frustum("pisa-vein",(0,0),TOP-.1,TOP+.14,10.42,10.42,64)
    model.frustum("marble",(0,0),TOP+.14,TOP+.54,10.12,10.12,64)
    model.frustum("marble",(0,0),TOP+.54,TOP+.89,9.33,9.33,64)
    for i in range(13):
        angle = (i-6)*.036+.1
        turn = Matrix.Rotation(angle,4,"Z")
        model.box("pisa-vein", (9.4,-.184,TOP+.55), (10.43,.184,TOP+.64),turn)
    for b in range(4):
        angle = .43+.21*b
        support = Matrix.Rotation(angle,4,"Z")
        model.box("pisa-prop",(13.6,-.26,TOP+.07),(15.59,.26,TOP+.25),support)
        model.beam("pisa-prop",(14.64,0,TOP+.24),(10.35,0,TOP+2.89),.30,support)
        model.box("bronze",(10.26,-.16,TOP+2.66),(10.53,.16,TOP+2.99),support)
    radius = 7.4
    lean = Matrix.Translation((0, 0, TOP + 0.9)) @ Quaternion(Vector((1, 1, 0)).normalized(), math.radians(-23)).to_matrix().to_4x4() @ Matrix.Diagonal((1.37, 1.37, .86, 1))
    floors = [(0.0, 10.4, 15, 0.45, 2.3)] + [(10.4 + k * 6.15, 10.4 + (k + 1) * 6.15, 28, 1.19, 1.24) for k in range(6)]
    cutter = Model()
    for z0, z1, bays, depth, opening in floors:
        model.frustum("pisa-recess", (0, 0), z0 - 1.2 if z0 == 0 else z0, z1, radius - depth, radius - depth, 48, lean)
        model.frustum("marble", (0, 0), z0 - 1.2 if z0 == 0 else z0, z1 - 0.45, radius, radius, 60, lean, part="arcade")
        model.frustum("marble", (0, 0), z1 - 0.45, z1, radius + 0.35, radius + 0.35, 60, lean)
        if z0:
            model.frustum("pisa-vein", (0, 0), z0, z0 + .70, radius + .06, radius + .06, 60, lean)
            model.frustum("marble", (0, 0), z0+.69, z0+.88, radius + .12, radius + .09, 60, lean)
        for dz, r, width, mat in ((-.59,.04,.13,"pisa-recess"),(-.46,.28,.12,"pisa-vein"),
                                  (-.31,.39,.16,"marble"),(-.12,.30,.10,"pisa-vein")):
            model.frustum(mat, (0,0), z1+dz,z1+dz+width,radius+r,radius+r,60,lean)
        spring = z1 - 0.45 - 0.55 - opening / 2
        floor = z0 + (0.8 if z0 == 0 else 0.9)
        arch = [(-opening / 2, floor), (opening / 2, floor)]
        arch += [(opening / 2 * math.cos(math.pi * k / 20), spring + opening / 2 * math.sin(math.pi * k / 20))
                 for k in range(21)]
        for b in range(bays):
            turn = lean @ Matrix.Rotation(b * math.tau / bays + 0.1, 4, "Z")
            points = [(radius - depth - 0.1, u, v) for u, v in arch] + [(radius + 0.4, u, v) for u, v in arch]
            n = len(arch)
            faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
            faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
            cutter.solid("marble", points, faces, turn)
            if z0 == 0:
                model.box("glass" if b == 0 else "slate", (6.91, -.78, floor), (7, .78, floor + 3.68), turn)
                stone = turn @ Matrix.Translation((7, 0, spring - 1.16)) @ Matrix.Rotation(math.pi / 4, 4, "X")
                model.box("slate", (-.09, -.61, -.61), (.08, .61, .61), stone)
                model.box("marble", (.08, -.34, -.34), (.1, .34, .34), stone)
                if b in {0, 5, 10}:
                    model.beam("bronze", (7.05,0,floor), (7.05,0,floor+3.63), .10, turn)
                    for y in (-.49,-.24,.24,.49):
                        model.beam("pisa-timber", (7.05,y,floor), (7.05,y,floor+3.59), .06, turn)
                for course in range(5):
                    model.box("pisa-vein", (6.99, -.72, floor+.49+course*.56),
                              (7.07, .72, floor+.6+course*.56), turn)
            for side in (-1, 1):
                ay = side*(opening/2+.07)
                x = math.sqrt(radius**2-ay*ay)+.046
                model.beam("pisa-vein", (x,ay,floor+.1), (x,ay,spring), .12, turn)
                model.box("marble", (x-.11,ay-.112,floor), (x+.09,ay+.112,floor+.19), turn)
            for k in range(9):
                a, c = math.pi*(k+.035)/9, math.pi*(k+.965)/9
                points = []
                for r, angle in ((opening/2, c), (opening/2, a), (opening/2+.19, a), (opening/2+.19, c)):
                    y = r*math.cos(angle)
                    points.append((math.sqrt(radius**2-y*y)+.04, y, spring+r*math.sin(angle)))
                material_name = "pisa-vein" if k in (1, 3, 5, 7) else "marble"
                model.solid(material_name, points, [(0, 1, 2, 3)], turn, part="voussoirs-"+material_name)
                if k in {0, 4, 8}:
                    angle = (a+c)/2
                    r = opening/2+.16
                    y = r*math.cos(angle)
                    z = spring+r*math.sin(angle)
                    x = math.sqrt(radius**2-y*y)+.085
                    model.box("marble",(x-.025,y-.066,z-.082),(x+.04,y+.066,z+.087),turn)
            capital = turn @ Matrix.Rotation(math.pi / bays, 4, "Z")
            model.frustum("marble", (radius-.18, 0), floor, spring, .33, .29, 24, capital)
            model.frustum("marble", (radius-.18, 0), floor, floor+.35, .49, .34, 24, capital)
            model.frustum("marble", (radius-.18, 0), spring-.26, spring+.12, .34, .53, 24, capital)
            model.frustum("pisa-vein", (radius-.18,0), spring+.10,spring+.23,.53,.49,16,capital)
            model.frustum("pisa-vein", (radius-.18, 0), floor+.33, floor+.4, .365, .355, 16, capital)
            model.frustum("pisa-vein", (radius-.18, 0), spring-.34, spring-.25, .36, .35, 16, capital)
        model.frustum("slate", (0, 0), z1 - .58, z1 - .45, radius + .09, radius + .09, 60, lean)
        model.frustum("marbleshade", (0, 0), z1 - .3, z1 - .23, radius + .38, radius + .38, 60, lean)
        for b in range(bays):
            turn = lean @ Matrix.Rotation(b * math.tau / bays + .1, 4, "Z")
            model.box("marble", (radius-.18, -.17, spring+.42), (radius+.18, .17, spring+.84), turn)
    belfry = 10.4 + 6 * 6.15
    model.frustum("marbleshade", (0, 0), belfry-.03, belfry+.27, 3.9, 3.9, 48, lean)
    for b, radius_bell in enumerate((1.17, .94, .74, 1.03, .82, 1.12, .69)):
        turn = lean @ Matrix.Rotation((b+.18)*math.tau/7, 4, "Z")
        axis = 2.24 if b != 2 else 2.38
        bell_base = belfry+1.75+.28*(b%3)
        model.beam("pisa-timber", (axis,-1.18,belfry+4.84), (axis,1.18,belfry+4.84), .26, turn)
        for axis_y in (-.81,.81):
            model.box("bronze", (axis-.16,axis_y-.054,belfry+4.69),
                      (axis+.16,axis_y+.054,belfry+4.96), turn)
        rings = [(1.,0),(.88,.16),(.77,.41),(.59,.89),(.55,1.27),(.43,1.53),(.28,1.64),
                 (.24,1.60),(.36,1.46),(.45,1.23),(.48,.86),(.65,.37),(.81,.13),(.89,0)]
        profile = [[(axis+radius_bell*r*math.cos(a*math.tau/32),
                     radius_bell*r*math.sin(a*math.tau/32),bell_base+radius_bell*h)
                    for a in range(32)] for r,h in [*rings,rings[0]]]
        for idx in range(len(rings)):
            lathe_section(model, "bell-lip" if idx in {0,3,13} else "pisa-bell",
                          (profile[idx],profile[idx+1]),turn)
        head = bell_base+1.64*radius_bell
        model.beam("bronze", (axis,0,head-.05), (axis,0,belfry+4.84), .18, turn)
        model.beam("bronze", (axis,0,bell_base-.17), (axis,0,bell_base+radius_bell*.71), .102, turn)
        sphere(model,"bell-lip",(axis,0,bell_base-.12),(.15,.15,.23),turn)
    for b in range(32):
        turn = lean @ Matrix.Rotation(b * math.tau / 32, 4, "Z")
        model.frustum("marble", (7.12, 0), belfry, belfry + .91, .12, .09, 8, turn)
        model.beam("marble", (7.12, -.71, belfry + .91), (7.12, .71, belfry + .91), .18, turn)
    for part, rings in (
        ("belfry", ((4.6, 0), (4.6, 5.9), (3.81, 5.9), (3.81, 0))),
        ("cornice", ((4.85, 5.9), (4.85, 6.4), (3.15, 6.4), (3.81, 5.9))),
        ("parapet", ((4.4, 6.4), (3.85, 7.3), (3.08, 7.3), (3.08, 6.4))),
    ):
        points = [(r*math.cos(a*math.tau/72), r*math.sin(a*math.tau/72), belfry+h) for r, h in rings for a in range(72)]
        faces = [(level*72+a, level*72+(a+1)%72, ((level+1)%4)*72+(a+1)%72, ((level+1)%4)*72+a)
                 for level in range(4) for a in range(72)]
        model.solid("marble", points, faces, lean, smooth=True, part=part)
    arch = [(-0.7, belfry + 0.6), (0.7, belfry + 0.6)] + [(0.7 * math.cos(math.pi * k / 10), belfry + 4.4 + 0.7 * math.sin(math.pi * k / 10)) for k in range(11)]
    model.frustum("pisa-recess", (0,0), belfry+.20,belfry+.31,3.74,3.74,48,lean)
    for dz,r,mat in ((5.85,4.68,"pisa-vein"),(6.10,4.84,"marble"),(6.37,4.49,"pisa-vein"),
                     (7.10,3.96,"pisa-recess"),(7.24,3.90,"marble")):
        ring = [[(rr*math.cos(k*math.tau/72),rr*math.sin(k*math.tau/72),belfry+height)
                 for k in range(72)] for rr,height in ((r,dz),(r,dz+.091),(r-.13,dz+.091),(r-.13,dz),(r,dz))]
        lathe_section(model, mat, ring,lean)
    bells = Model()
    for b in range(12):
        turn = lean @ Matrix.Rotation(b * math.tau / 12, 4, "Z")
        points = [(3.5, u, v) for u, v in arch] + [(5.0, u, v) for u, v in arch]
        n = len(arch)
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        bells.solid("marble", points, faces, turn)
        for side in (-1, 1):
            model.frustum("marble", (4.55, side*.88), belfry+.35, belfry+4.46, .16, .124, 16, turn)
            model.frustum("pisa-vein", (4.55, side*.88), belfry+4.31, belfry+4.49, .18, .19, 16, turn)
            model.frustum("pisa-vein", (4.55, side*.88), belfry+.33, belfry+.54, .187, .161, 16, turn)
        for k in range(8):
            angle_a,angle_b = math.pi*(k+.06)/8,math.pi*(k+.94)/8
            points = [(4.584,r*math.cos(a),belfry+4.4+r*math.sin(a))
                      for r,a in ((.68,angle_a),(.68,angle_b),(.87,angle_b),(.87,angle_a))]
            model.solid("pisa-vein" if k%2 else "marble", points, [(0,1,2,3)],turn)
    objects = model.finish({"marble": .045, "coping": .04})
    for name, cut in (("arcade", cutter), ("belfry", bells)):
        tool = cut.finish({})["marble"]
        tool.hide_render = True
        mod = objects[name].modifiers.new("arches", "BOOLEAN")
        assert isinstance(mod, bpy.types.BooleanModifier)
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = tool


def date_palm(model: Model, x: float, y: float, size: float, angle: float) -> None:
    foot = Vector((x, y, TOP))
    crown = foot + Vector((.18*size, -.13*size, size))
    trunk = []
    for i in range(20):
        u = i / 19
        position = foot.lerp(crown, u) + Vector((.18*math.sin(u*math.pi), 0, 0)) * size
        width = size * (.061 - .025*u) * (1 + .095 * (i % 2))
        trunk.append([position + Vector((width*math.cos(a), width*math.sin(a), 0))
                      for a in (j*math.tau/16 for j in range(16))])
    model.loft("date-trunk", trunk)
    for tier in range(3):
        for j in range(6 - tier):
            a = angle + tier*.76 + math.tau*j/(6-tier)
            out = Vector((math.cos(a),math.sin(a),0))
            across = Vector((-out.y,out.x,0))
            up = Vector((0,0,1))
            span = size * (.79 - .16*tier)

            def rachis(t):
                return crown + span * (out*t + up*((1.04+.54*tier)*t - 1.52*t*t))

            for i in range(12):
                u = (i+.8)/13
                root = rachis(u)
                width = span*.077*math.sin(math.pi*u)
                reach = span * (.24+.04*tier) * math.sin(math.pi*u) ** .68
                stem = rachis(min(1,u+.12))
                narrow = width*.52
                for side in (-1,1):
                    tip = root + reach*(across*side + out*.37 - up*.55)
                    edge = root.lerp(tip,.56)
                    model.solid("date-frond", [root, edge-out*narrow, tip, edge+out*width],
                                [(0,1,2,3)], smooth=True)
                model.beam("date-frond",root,stem,span*.020*(1-u)+.012)
    for i in range(7):
        a = angle+i*math.tau/7
        sphere(model,"date-trunk",crown+Vector((math.cos(a),math.sin(a),-.84))*size*.071,
               (size*.062,size*.059,size*.066),IDENTITY)


def sphinx_profile(rows, at):
    """Interpolate successive cross sections with continuous tangents."""
    for i, (left, right) in enumerate(pairwise(rows)):
        if at <= right[0] or i == len(rows)-2:
            t = max(0, min(1, (at-left[0])/(right[0]-left[0])))
            before = rows[max(0,i-1)]
            after = rows[min(len(rows)-1,i+2)]
            return tuple(
                b + .5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*b-a-3*c+d)))
                for a,b,c,d in zip(before[1:],left[1:],right[1:],after[1:],strict=True)
            )
    raise ValueError("A profile needs two sections")


def sphinx_masonry(model, body, frame, rng):
    tones = ("sphinx-course-gold", "sphinx-course-warm", "sphinx-course-pale", "sphinx-course-gold")
    layers = (.40, 1.14, 1.87, 2.55, 3.38, 4.32, 5.24, 6.13, 6.98, 7.84, 8.47)
    for side in (-1, 1):
        for level, (floor, top) in enumerate(pairwise(layers)):
            x = -17.3+level*.19
            while x < 7.9:
                end = min(8.06, x+rng.uniform(1.22, 3.12))
                if end-x < .47:
                    break
                start = x+.055
                y_offset = rng.uniform(.055,.14)
                phase = rng.uniform(0,math.tau)
                vertices = []
                steps = 8
                for row, v in enumerate((0,.11,.32,.66,.9,1)):
                    for col in range(steps+1):
                        t = col/steps
                        xx = start+(end-.058-start)*t
                        w,h,center = sphinx_profile(body, xx)
                        z = floor+.031+(top-floor-.074)*v
                        z += .045*math.sin(xx*.75+level*.34)+.021*math.sin(12*t+phase)
                        a = math.asin(min(.999,max(-.885,(z-center)/h)))
                        angle = a if side == 1 else math.pi-a
                        layer = .054*math.sin(z*4.65+.19*math.cos(xx*.63))+.029*math.sin(z*7.8-xx*.49)
                        texture = .022*math.sin(xx*2.8+angle*9)+.021*math.cos(angle*16-xx)
                        y = w*math.cos(a)**.79*(1+layer+texture)
                        roll = math.sin(v*math.pi)**.62 * math.sin(t*math.pi)**.41
                        relief = .075+(.13+y_offset)*roll+.017*math.sin(t*16+phase)*roll
                        if z >= center+h:
                            relief = .015
                        vertices.append((xx,side*(y+math.cos(a)*relief),min(z,center+h)+math.sin(a)*relief))
                faces = []
                for row in range(5):
                    for col in range(steps):
                        a = row*(steps+1)+col
                        face = (a,a+1,a+steps+2,a+steps+1)
                        if abs(vertices[a][2]-vertices[a+steps+1][2]) < .018:
                            continue
                        faces.append(face if side == -1 else tuple(reversed(face)))
                if faces:
                    model.solid(rng.choice(tones), vertices, faces, frame, smooth=True)
                x = end


def sphinx_cloth(model, frame):
    crown = ((5.9,.83,2.03,2.64),(6.6,.62,2.06,3.44),(8.25,.45,2.18,3.32),(10.03,.29,2.57,2.98),
             (12.0,.11,2.79,2.93),(14.33,.03,2.92,3.05),(15.81,-.19,2.71,2.86),
             (16.9,-.33,2.34,2.36),(17.24,-.39,1.56,1.75),(17.48,-.39,.13,.15))
    lapel = ((6.1,.96,3.04,.79,.59),(6.59,1.06,3.1,.92,.72),(8.1,1.12,3.06,.93,.79),
             (10.04,1.12,2.84,1.05,.81),(12.29,.98,2.6,1.34,.76),(13.68,.95,2.49,1.55,.7),
             (14.64,.84,2.03,1.51,.54),(15.39,.66,1.87,1.28,.38))
    stripes = ("sphinx-nemes-honey", "sphinx-nemes-shadow", "sphinx-nemes-gold")

    def banded(profile, side):
        start, stop = profile[0][0], profile[-1][0]
        bands, steps = (16, 64) if not side else (15, 48)
        for band in range(bands):
            rings = []
            for v in (0,.10,.28,.52,.74,.90,1):
                base_height = start+(stop-start)*(band+v)/bands
                ridge = .165*math.sin(math.pi*v)**.58
                ring = []
                for k in range(steps):
                    a = k*math.tau/steps
                    h = base_height+.14*math.cos(a)*math.sin((base_height-start)/(stop-start)*math.pi)
                    if side:
                        x,y,depth,width = sphinx_profile(profile, h)
                        ring.append((x+(depth+ridge)*math.cos(a), side*y+(width+.68*ridge)*math.sin(a), h))
                    else:
                        x,depth,width = sphinx_profile(profile,h)
                        ring.append((x+(depth+ridge)*math.cos(a)*(1-.1*math.sin(a)),
                                     (width+ridge)*math.sin(a), h))
                rings.append(ring)
            faces = []
            for j in range(len(rings)-1):
                for k in range(steps):
                    counter = (k+1)%steps
                    if not side and rings[j][k][2] < 10.32 and math.cos(math.tau*(k+.5)/steps) > .51:
                        continue
                    faces.append((j*steps+k,j*steps+counter,(j+1)*steps+counter,(j+1)*steps+k))
            paint = stripes[1] if band%2 else stripes[(band//2)%2*2]
            if band == bands-1:
                faces.append(tuple(range((len(rings)-1)*steps,len(rings)*steps)))
            if band == 0:
                faces.append(tuple(reversed(range(steps))))
            model.solid(paint,sum(rings,[]),faces,frame,smooth=True)

    banded(crown,0)
    for side in (-1,1):
        banded(lapel,side)


def sphinx_face(model, frame):
    profile = ((7.8,1.16,.83,1.14),(9.38,1.62,1.50,1.42),(10.18,1.94,1.73,1.65),
               (10.89,1.89,1.78,1.80),(11.63,1.73,1.84,1.95),(12.42,1.63,1.89,2.11),
               (13.25,1.55,1.82,2.19),(14.34,1.58,1.92,2.16),(15.49,1.57,1.78,1.89))
    stone = "sphinx-face-stone"

    def relief(h,y):
        def shape(z,w,width,spread,depth):
            return depth*math.exp(-((h-z)/width)**2-((y-w)/spread)**2)

        cheek = sum(shape(12.64,side*1.17,.60,.54,.29) for side in (-1,1))
        brow = sum(shape(13.68,side*.89,.20,.66,.26) for side in (-1,1))
        eyes = sum(shape(13.28,side*.93,.25,.51,-.25) for side in (-1,1))
        nose = shape(13.11,0,.70,.31,.47)+shape(12.64,0,.30,.40,.56)
        nose += sum(shape(12.47,side*.34,.19,.19,.26) for side in (-1,1))
        nose += sum(shape(12.34,side*.27,.098,.124,-.20) for side in (-1,1))
        mouth_line = 11.13+.090*math.exp(-(y/.31)**2)-.047*(abs(y)/.95)**2
        lips = shape(mouth_line+.15,0,.16,.68,.19)+shape(mouth_line-.16,0,.18,.69,.24)
        lips += shape(mouth_line,0,.062,.78,-.15)
        chin = shape(10.33,0,.37,.86,.20)+shape(11.92,0,.22,.23,-.10)
        return cheek+brow+eyes+nose+lips+chin

    def point(h,t):
        x, rx, ry = sphinx_profile(profile,h)
        y = ry*math.sin(t)
        c = math.cos(t)
        grains = .025*math.cos(h*12+t*7)+.018*math.cos(h*4.47+math.sin(t*9))
        return (x+(rx+grains)*c+max(0,c)**1.55*(.23+relief(h,y)),y,h)

    def front(y,h,offset=0):
        _,_,ry = sphinx_profile(profile,h)
        x,_,_ = point(h,math.asin(y/ry))
        return x+offset,y,h

    neck = ((5.54,1.09,2.5,2.7),(6.6,1.16,2.2,2.4),(7.45,1.37,1.98,2.0),
            (8.52,1.61,1.68,1.53),(9.45,1.87,1.5,1.43),(10.22,1.80,1.48,1.54))
    model.loft(stone,[[(x+d*math.cos(a),w*math.sin(a),h)
                       for a in (k*math.tau/64 for k in range(64))]
                      for h,x,d,w in neck],frame)
    rings = [[point(7.81+(15.48-7.81)*j/88,k*math.tau/120) for k in range(120)] for j in range(89)]
    model.loft(stone,rings,frame)

    for side in (-1,1):
        sphere(model,stone,(1.62,side*2.14,12.56),(.42,.19,.73),frame)
        sphere(model,"sphinx-engraving",(1.90,side*2.234,12.62),(.112,.048,.41),frame)
        lids = []
        for sign in (-1,1):
            sections = []
            for i in range(15):
                t = i/14
                y = side*(.416+1.17*t)
                h = 13.27+.105*t+sign*(.135 if sign==1 else .094)*math.sin(math.pi*t)
                width = .035+.044*math.sin(math.pi*t)
                p = front(y,h,.028)
                sections.append((p,width,width*.68))
            sculpted_tube(model,stone,sections,frame)
            lids.append([p for p,_,_ in sections])
        outline = [*lids[0],*reversed(lids[1])]
        lower = [front(y,h,.038) for _,y,h in outline]
        model.solid("sphinx-engraving",lower,[tuple(range(len(lower)))],frame,smooth=True)
        crease = []
        for i in range(12):
            t = i/11
            y = side*(.49+1.02*t)
            h = 13.28+.092*t+.181*math.sin(math.pi*t)
            width = .028*(.31+.69*math.sin(math.pi*t))
            crease.append((front(y,h,.025),width,width*.90))
        sculpted_tube(model,"sphinx-engraving",crease,frame)
        iris = front(side*.92,13.33,.047)
        sphere(model,"sphinx-nemes-gold",iris,(.038,.105,.067),frame)
        nostril = front(side*.255,12.355,.034)
        sphere(model,"sphinx-engraving",nostril,(.038,.12,.051),frame)

    mouth = []
    for i in range(21):
        y = -.87+1.74*i/20
        h = 11.13+.09*math.exp(-(y/.31)**2)-.047*(abs(y)/.95)**2
        width = .028*(.35+.65*math.sin(math.pi*i/20))
        mouth.append((front(y,h,.022),width,width*.8))
    sculpted_tube(model,"sphinx-engraving",mouth,frame)

    rim = [(2.72+.95*math.cos(a),2.34*math.sin(a),15.11+.27*math.cos(a))
           for a in (j*math.pi/24-math.pi/2 for j in range(25))]
    for a,b in pairwise(rim):
        model.beam("sphinx-nemes-gold",a,b,.20,frame)
    # The hood flares from the brow and cups the rising body of the uraeus.
    hood = ((15.28,3.50,.08,.09),(15.61,3.67,.15,.13),(15.95,3.70,.43,.13),
            (16.25,3.63,.47,.19),(16.53,3.54,.31,.21),(16.74,3.51,.12,.17))
    model.loft("sphinx-nemes-gold", [[(x+d*math.cos(a),r*math.sin(a),h)
                 for a in (j*math.tau/36 for j in range(36))] for h,x,r,d in hood],frame)
    sculpted_tube(model,stone,[((3.64,0,15.12),.088,.065),((3.82,0,15.60),.104,.083),
                               ((3.91,0,16.08),.132,.103),((3.83,0,16.51),.137,.13),
                               ((3.67,0,16.84),.155,.14),((3.83,0,16.99),.12,.13)],frame)
    for side in (-1,1):
        sphere(model,"sphinx-engraving",(3.80,side*.124,16.89),(.058,.022,.046),frame)
        for j in range(5):
            h = 15.79+.15*j
            y = side*(.27+.08*math.sin(math.pi*j/4))
            model.beam("sphinx-nemes-shadow",(3.78,side*.16,h-.062),(3.77,y,h+.075),.088,frame)


def sphinx(model: Model) -> None:
    material("sphinx-limestone", "#caa878", rough=.82, vary=.23, grain=.81, bands=.57)
    material("sphinx-bedding", "#a48158", rough=.85, vary=.28, grain=1.08, bands=.65)
    weather_surface("sphinx-limestone", "#a47c53", .75, .51, .19)
    weather_surface("sphinx-bedding", "#80624a", 1.04, .35, .15)
    for name, color, weather, variation in (
        ("sphinx-sand", "#e3b970", "#c89758", .20),
        ("sphinx-course-gold", "#be9258", "#947044", .22),
        ("sphinx-course-warm", "#b48957", "#907048", .22),
        ("sphinx-course-pale", "#cda470", "#a47e53", .19),
        ("sphinx-nemes-gold", "#c9a36a", "#a77c4c", .19),
        ("sphinx-nemes-honey", "#d5ae72", "#b88d59", .18),
        ("sphinx-nemes-shadow", "#a67b49", "#876443", .21),
        ("sphinx-face-stone", "#cca671", "#a77d52", .15),
        ("sphinx-engraving", "#806044", "#77553c", .17),
    ):
        material(name,color,rough=.79,vary=variation,grain=1.43,bands=.26)
        weather_surface(name,weather,1.72,.38,.07)
    plinth(model, 23, "sphinx-sand", base=SPHINX_BASE)
    desert = random.Random(54)
    for i in range(120):
        x,y = desert.uniform(-21,21),desert.uniform(-21,21)
        if abs(y) < 7.7 and -17.2 < x < 19:
            continue
        r = desert.uniform(.07,.24)
        model.frustum(("sphinx-sand","sphinx-course-gold","sphinx-course-pale")[i%3],(x,y),TOP-.03,
                      TOP+r*.49,r,r*.32,6,smooth=False)
    for i in range(21):
        x = -18.8+i*1.82
        y = (6.4+.71*math.sin(i*.71))*(-1 if i%2==0 else 1)
        r = desert.uniform(.24,.52)
        dressed_stone(model,"sphinx-course-pale",(x-r,y-r,TOP-.08),(x+r,y+r,TOP+r*.57),IDENTITY,desert)
    material("date-trunk", "#856343", rough=.76, vary=.55, grain=8)
    material("date-frond", "#428a27", rough=.63, vary=.42, grain=3.92)
    for x, y, size, angle in ((-11.5,-15.7,5.08,.3),(-6.7,-17.6,4.40,1.2),(-2.3,-18.2,3.66,.92),
                              (4.1,16.5,5.2,.8),(10.4,16.2,6.04,1.4),(15.7,14.2,3.77,2.1)):
        date_palm(model, x, y, size, angle)
    rng = random.Random(108)
    chips = random.Random(804)
    # Limestone fragments lie low in the sand along the quarry at the rear.
    for i in range(17):
        y = -19.9 + i * 2.08
        x = -16.8 + .95 * math.sin(i * .49)
        height = rng.uniform(.16, .39)
        dressed_stone(model, "bedrock", (x-1.32,y,TOP-.17), (x+.48,y+rng.uniform(.9,1.97),TOP+height), IDENTITY, chips)
    turn = Matrix.Rotation(math.radians(9), 4, "Z")
    m = Matrix.Translation((1.0, .9, TOP)) @ turn @ Matrix.Diagonal((.89, 1.26, 1.11, 1))
    base = [(-18.65,-3.75), (-16.5,-5.5), (-9.3,-5.66), (-2,-5.18), (3.5,-5.3), (8.1,-4.96),
            (10,-3.7), (10,3.8), (5.31,5.14), (-2.88,5.41), (-8.78,5.58), (-16.09,5.29), (-18.4,3.76)]
    model.prism("sphinx-bedding", base, -.16, .32, m)
    model.prism("sphinx-limestone", [(x*.984, y*.93) for x,y in base], .29, .69, m)
    body = ((-18.2,.5,1.18,.78),(-17.69,2.78,2.55,2.12),(-16.63,4.17,3.76,3.28),
            (-14.41,4.82,4.26,3.66),(-11.3,4.56,4.02,3.55),(-8.55,4.03,3.45,3.21),
            (-5.77,3.85,3.41,3.2),(-2.01,3.88,3.8,3.33),(1.09,4.01,4.65,3.62),
            (3.85,3.94,5.5,3.61),(5.8,3.71,5.44,3.66),(7.1,2.85,4.67,3.29),(8.18,1.36,2.69,2.43))
    rings = []
    for index in range(151):
        x = body[0][0]+(body[-1][0]-body[0][0])*index/150
        w,h,z = sphinx_profile(body,x)
        ring = []
        for k in range(148):
            a = k*math.tau/148
            v = max(-.88,math.sin(a))
            elevation = z+v*h
            layer = .054*math.sin(elevation*4.65+.19*math.cos(x*.63))+.029*math.sin(elevation*7.8-x*.49)
            texture = .022*math.sin(x*2.8+a*9)+.021*math.cos(a*16-x)
            y = w*math.copysign(abs(math.cos(a))**.79,math.cos(a))*(1+layer+texture)
            ring.append((x,y,max(.36,elevation)))
        rings.append(ring)
    model.loft("sphinx-limestone", rings, m)
    sphinx_masonry(model, body, m, rng)
    for side in (-1, 1):
        # Lower patchwork follows the flank and the forward reach of each paw.
        for j in range(18):
            x = -17+j*1.31
            y = side*(4.31+.37*math.cos(j*.41))
            for layer in range(3):
                mat = "courses" if layer != 1 and rng.random() < .78 else "sphinx-bedding"
                dressed_stone(model, mat, (x,y-.51,layer*.46+.48),
                              (x+1.24,y+.51,(layer+1)*.46+.46), m, chips)
        y = side*3.03
        foreleg = ((3.3,2.1,.8,3.8),(5.6,2.08,.5,3.28),(8.5,1.78,.38,2.73),(11.7,1.54,.35,2.45),
                   (14.8,1.43,.35,2.16),(16.97,1.56,.31,2.08),(18.76,1.77,.27,2.06),(19.72,1.47,.26,1.37))
        model.loft("sphinx-limestone", [[(x,y+w*math.cos(a),z0+(z1-z0)*(.5+.5*math.sin(a)))
                                        for a in (j*math.tau/48 for j in range(48))]
                                       for x,w,z0,z1 in foreleg], m)
        for toe in range(4):
            offset = -.99+toe*.66
            sphere(model, "sphinx-limestone", (19.31+.17*math.sin(toe+.3), y+offset, .96), (.99, .364, .642), m)
            if toe:
                model.beam("sphinx-bedding", (20.07,y+offset-.335,.70),(19.56,y+offset-.335,1.56),.089,m)
        for j in range(12):
            x = 5.6+j*1.12
            edge = y+side*(1.58+.19*math.sin(j*.49))
            dressed_stone(model, rng.choice(("courses","sphinx-limestone","sphinx-limestone")),
                          (x,edge-.42,.43), (x+1.09,edge+.35,1.09+.18*math.sin(j*.76)),m,chips)
    head = m @ Matrix.Translation((5.04,0,1.44)) @ Matrix.Rotation(.38,4,"Z") @ Matrix.Diagonal((1.02,1.16,.89,1))
    sphinx_cloth(model,head)
    sphinx_face(model,head)
    stele_frame = m @ Matrix.Translation((1.71,0,0)) @ Matrix.Diagonal((.75,.88,.80,1))
    model.box("stele", (14.6,-1.03,0), (15.23,1.03,3.47), stele_frame)
    sphere(model, "stele", (14.92,0,3.44), (.32,1.03,.93), stele_frame)
    # An inset sun disc and bands of relief on the stela between the paws.
    sphere(model, "sphinx-bedding", (15.24, 0, 3.32), (.11, .42, .42), stele_frame)
    for j in range(6):
        for glyph in range(7):
            y = -.7+glyph*.23
            level = .65+j*.36
            model.beam("sphinx-bedding", (15.27,y,level), (15.28,y+.072,level+.19), .059, stele_frame)
            if (j+glyph) % 3 == 0:
                model.beam("sphinx-bedding", (15.27,y-.05,level+.11), (15.28,y+.13,level+.11), .054, stele_frame)
    for side in (-1, 1):
        for j in range(11):
            x = -16 + j * 2.38
            y = side * (5.80 + .16 * math.sin(j))
            dressed_stone(model, "sphinx-limestone", (x,y-.74,-.22),
                          (x+rng.uniform(1.48,2.31),y+.56,rng.uniform(.11,.35)), m, rng)
    model.finish({"courses": .1, "limestone": .25, "headdress": .2, "face": .16, "bedrock": .19,
                  "sphinx-limestone": .14, "sphinx-bedding": .09})


def pyramid(model: Model) -> None:
    stone = ("maya-limestone", "maya-cool-stone", "maya-warm-stone")
    for name, colour, mineral, relief in (
        (stone[0], "#b8b8aa", "#8f906f", .063),
        (stone[1], "#a3a69e", "#787e6b", .077),
        (stone[2], "#b9ab94", "#95836a", .084),
        ("maya-ledge", "#c6c3b1", "#929378", .061),
        ("maya-mortar", "#807d6d", "#686d54", .092),
        ("maya-roof", "#8e8f87", "#686e5c", .062),
        ("maya-plinth", "#8c8c7e", "#717469", .071),
        ("maya-step-face", "#a3a296", "#828473", .047),
        ("maya-patina", "#8c8a68", "#6c7451", .056),
    ):
        material(name, colour, rough=.87, vary=.27, grain=1.65)
        weather_surface(name, mineral, 1.42, .62, relief)
    material("maya-reed", "#778548", rough=.85, vary=.37, grain=3.1)
    lawn = TOP-.92
    ground_texture("lawn")
    model.box("maya-plinth", (-23,-23,0),(23,23,lawn-.19))
    model.box("lawn", (-22.70,-22.70,lawn-.25),(22.70,22.70,lawn))
    for face in range(4):
        turn = Matrix.Rotation(math.pi/2*face,4,"Z")
        for j in range(19):
            y = -22.71+j*2.39
            model.box("maya-ledge",(22.68,y,lawn-.32),
                      (23,min(y+2.35,22.70),lawn-.04),turn)
        model.box("maya-ledge", (22.68,22.68,lawn-.32),(23,23,lawn-.04),turn)
    rng = random.Random(125)
    ledge = "maya-ledge"
    mortar = "maya-mortar"
    roof = "maya-roof"
    half, rise, storeys = 19.35, 2.012, 9
    temple = lawn + rise * storeys

    def blocks(lo, hi, length):
        count = max(1, round((hi-lo)/length))
        increment = (hi-lo)/count
        ends = (lo, *(lo+j*increment+rng.uniform(-.29, .29)*increment
                       for j in range(1, count)), hi)
        return pairwise(ends)

    def turf(x, y, z, scale):
        for j in range(rng.randint(5, 9)):
            angle = j*2.399963 + rng.uniform(-.25, .25)
            reach = rng.uniform(.21, .56)*scale
            up = rng.uniform(.24, .74)*scale
            leaf = Vector((math.cos(angle), math.sin(angle), 0))
            side = Vector((-leaf.y, leaf.x, 0))*rng.uniform(.024, .058)*scale
            root = Vector((x,y,z-.025)) + leaf*reach*.14
            mid = root + leaf*reach*.22 + Vector((0,0,up*.66))
            tip = root + leaf*reach + Vector((0,0,up))
            mat = "maya-reed" if j % 3 else "hedge"
            model.solid(mat, [root, mid-side, mid+Vector((0,0,up*.105)),
                              mid+side, tip], [(0,1,2),(0,2,3),(1,4,2),(2,4,3)],
                        part="foliage-"+mat)

    for tier in range(storeys):
        width = half-tier*1.48
        level = lawn+rise*tier
        model.taper(mortar, (-width+.29,-width+.29,level-.048),
                    (width-.29,width-.29,level+rise), (.946, .946))
        for face in range(4):
            turn = Matrix.Rotation(math.pi/2*face, 4, "Z")
            for lo, hi in ((-width+.04,-3.05), (3.05,width-.04)):
                for course in range(3):
                    z = level+.512*course
                    for begin, end in blocks(lo, hi, 1.62 if course % 2 else 2.06):
                        edge = width-.165*course+rng.uniform(-.057,.079)
                        mat = rng.choices(stone, (11,3,2))[0]
                        if rng.random() < .03:
                            mat = "maya-patina"
                        dressed_stone(model, mat, (edge-.67,begin+.022,z-.014),
                                      (edge,end-.022,z+.504),turn,rng)
                for begin,end in blocks(lo,hi,2.63):
                    edge = width-.45+rng.uniform(-.044,.077)
                    dressed_stone(model, ledge, (edge-.61,begin+.027,level+1.49),
                                  (edge+.051,end-.024,level+1.89),turn,rng)
                model.box(mortar,(width-.84,lo,level+1.78),(width-.61,hi,level+rise),turn)
                if tier < 6:
                    for _ in range(8):
                        y = rng.uniform(lo+.08,hi-.08)
                        if rng.random() < .24:
                            x, y, z = turn @ Vector((width-.68,y,level+1.90))
                            turf(x, y, z, rng.uniform(.13,.36))

    # Broad projecting stairs and stone stringers continue to the shrine doors.
    steps = 49
    run = (21.48-6.55)/steps
    riser = (temple-lawn)/steps
    for face in range(4):
        turn = Matrix.Rotation(math.pi/2*face, 4, "Z")
        for step in range(steps):
            z = lawn+step*riser
            edge = 21.48-step*run
            joint = rng.uniform(-.62,.62)
            for lo, hi in ((-2.26,joint-.014),(joint+.014,2.26)):
                mat = rng.choices(stone,(12,2,2))[0]
                tip = edge+rng.uniform(-.018,.026)
                model.box(mat, (edge-.70,lo,z-.08),(tip,hi,z+riser+.015),turn,
                          part="maya-treads-"+mat)
                if step % 9 != 1:
                    model.box("maya-step-face", (tip-.036,lo+.018,z+.049),
                              (tip+.018,hi-.018,z+riser-.064),turn)
        for side in (-1,1):
            y = side * 2.61
            a = Vector((21.38,y,lawn+.47))
            b = Vector((6.52,y,temple+.30))
            model.beam(mortar, a, b, .77, turn, depth=1.0)
            for j in range(18):
                start = a.lerp(b,j/18)+Vector((0,0,.32))
                end = a.lerp(b,(j+1)/18)+Vector((0,0,.32))
                trim = (end-start).normalized()*.018
                model.beam(ledge,start+trim,end-trim,.45,turn,depth=.73,part="maya-stringers")
            if face == 0:
                # Kukulkan heads face down the principal stair.
                dressed_stone(model, stone[0], (20.91,y-.56,lawn-.012),(22.31,y+.56,lawn+.79),turn,rng)
                model.taper(stone[1], (21.06,y-.53,lawn+.64),(22.10,y+.53,lawn+1.32),(.71,.85),turn)
                model.box(mortar, (22.13,y-.39,lawn+.33),(22.33,y+.39,lawn+.51),turn)
                for dy in (-.50,.50):
                    sphere(model, stone[0], (21.72,y+dy,lawn+.94),(.21,.083,.123),turn)
                    sphere(model, mortar, (21.76,y+dy*1.106,lawn+.938),(.079,.039,.052),turn)
            else:
                dressed_stone(model, ledge, (21.06,y-.43,lawn),(21.89,y+.43,lawn+.69),turn,rng)
    model.box(ledge, (-7.01,-7.01,temple-.115),(7.01,7.01,temple+.27))
    model.box(roof, (-6.73,-6.73,temple+.27),(6.73,6.73,temple+.48))
    model.box("shadow", (-3.53,-3.53,temple+.48),(3.53,3.53,temple+4.24))
    temple_corner = 5.98
    for face in range(4):
        turn = Matrix.Rotation(math.pi/2*face, 4, "Z")
        model.box(mortar,(4.73,-temple_corner,temple+.46),(5.73,-1.47,temple+4.87),turn)
        model.box(mortar,(4.73,1.47,temple+.46),(5.73,temple_corner,temple+4.87),turn)
        for left,right in ((-temple_corner,-1.48),(1.48,temple_corner)):
            for course in range(7):
                z = temple+.54+.59*course
                for lo,hi in blocks(left,right,1.22+(course%2)*.46):
                    depth = 5.99 + rng.uniform(-.047,.047)
                    dressed_stone(model,rng.choices(stone,(10,2,3))[0],
                                  (depth-.39,lo+.022,z),(depth,hi-.022,z+.575),turn,rng)
        for side in (-1,1):
            y = side * 1.53
            model.box(ledge,(5.74,y-.29,temple+.49),(6.20,y+.29,temple+.82),turn)
            for j in range(6):
                z = temple+.80+j*.52
                dressed_stone(model,stone[0],(5.65,y-.19,z),(6.14,y+.19,z+.53),turn,rng)
            model.box(ledge,(5.79,y-.29,temple+3.91),(6.26,y+.29,temple+4.19),turn)
            model.box(roof,(5.72,y-.385,temple+4.73),(6.15,y+.385,temple+5.52),turn)
            for i in range(3):
                model.box(ledge, (5.95,y-.22,temple+4.84+i*.19),
                          (6.19,y+.22,temple+4.95+i*.19),turn)
        model.box(ledge,(5.68,-1.80,temple+4.14),(6.26,1.80,temple+4.52),turn)
        model.box(roof,(5.55,-1.20,temple+.49),(6.14,1.20,temple+.61),turn)
        for lo,hi in blocks(-5.72,5.72,1.34):
            model.box(stone[1], (5.86,lo+.02,temple+4.55),(6.15,hi-.02,temple+5.63),turn)
            model.box(ledge, (5.73,lo+.012,temple+5.74),(6.41,hi-.012,temple+6.06),turn)
            y = (lo+hi)/2
            model.box(stone[0],(6.13,y-.11,temple+4.88),(6.186,y+.11,temple+5.43),turn)
        model.box(ledge, (5.70,5.70,temple+5.74),(6.41,6.41,temple+6.06),turn)
        model.box(ledge,(5.76,-5.76,temple+4.53),(6.23,6.19,temple+4.73),turn)
        model.box(ledge,(5.76,-6.24,temple+5.57),(6.29,6.24,temple+5.80),turn)
    model.box(roof,(-5.99,-5.99,temple+5.55),(5.99,5.99,temple+5.91))
    for j,(a,b) in enumerate(blocks(-5.79,5.79,1.65)):
        for y, end in blocks(-5.79,5.79,1.64 + (j%2)*.420):
            patina = rng.random() < .07
            model.box(stone[1] if patina else roof,(a+.024,y+.024,temple+5.903),
                      (b-.024,end-.024,temple+5.962+rng.uniform(-.025,.025)))
    for _ in range(370):
        x,y = rng.uniform(-22.4,22.4), rng.uniform(-22.4,22.4)
        patch = .65+.32*math.sin(x*.63+y*.9)*math.sin(x*.42-y*.59)
        if max(abs(x),abs(y)) < 19.49 or min(abs(x),abs(y)) < 3.55 or rng.random() > patch:
            continue
        if rng.random() < .23:
            size = rng.uniform(.09,.34)
            model.frustum(rng.choice((mortar,stone[1],stone[2])),(x,y),lawn-.036,lawn+.32*size,
                          size,size*rng.uniform(.45,.76),7,smooth=False)
        else:
            turf(x,y,lawn,rng.uniform(.4,.91))
    model.finish({**dict.fromkeys(stone,.040), ledge:.051, mortar:.050, roof:.030,
                  **{"maya-treads-"+mat:.022 for mat in stone}, "maya-stringers":.036,
                  "maya-plinth":.036})


def gate(model: Model) -> None:
    material("gate-lawn", "#4d9b37", grain=2.3, vary=.28)
    material("gate-setts", "#8f887a", grain=2.1, vary=.17)
    material("gate-sett-gray", "#a4a49a", grain=2.2, vary=.16)
    material("gate-sett-warm", "#b5987e", grain=2.2, vary=.18)
    material("gate-sett-tan", "#aeaa99", grain=2.2, vary=.14)
    material("gate-limestone", "#e4d9bd", grain=1.6, vary=.13, blocks=.67)
    material("gate-ashlar", "#c3b498", grain=1.6, vary=.17, blocks=.78)
    material("gate-shaft", "#ede3c8", grain=2.2, vary=.09)
    material("gate-relief", "#d9cbb0", grain=1.9, vary=.16)
    material("gate-roof", "#8d9380", rough=.64, grain=1.4, vary=.18, metal=.19)
    material("gate-patina", "#84c4a4", rough=.49, grain=2.4, vary=.20, metal=.27)
    material("gate-patina-shadow", "#355e4e", rough=.56, grain=2.0, vary=.21, metal=.23)
    material("gate-bronze-edge", "#9bcfac", rough=.42, grain=1.6, vary=.19, metal=.34)
    weather_surface("gate-limestone", "#9e927b", .8, .27, .074)
    weather_surface("gate-patina", "#467a67", 1.53, .38, .042)
    stone, ashlar, shaft, relief = "gate-limestone", "gate-ashlar", "gate-shaft", "gate-relief"
    plinth(model, 23, "gate-lawn")

    # A central processional road and a narrow stone walk under the colonnade.
    model.box("gate-setts", (-22.55,-4.38,TOP-.035), (22.55,4.38,TOP+.043))
    sett_rng = random.Random(126)
    setts = ["gate-sett-gray"]*5 + ["gate-sett-tan"]*4 + ["gate-sett-warm"]*2
    for row in range(42):
        x = -22.50 + row*1.07
        y = -4.35 + (row%2)*.53
        edges = [-4.35, *(y+i*1.08 for i in range(9) if -4.34 < y+i*1.08 < 4.25), 4.35]
        for start, end in pairwise(edges):
            model.box(sett_rng.choice(setts),(x,start+.031,TOP+.035),
                      (x+1.024,end-.031,TOP+.073+sett_rng.random()*.018))
    for s in (-1, 1):
        y = s*4.44
        model.box(stone, (-22.56,y-.105,TOP-.035), (22.56,y+.105,TOP+.089))
    model.box(ashlar, (-4.91,-21.91,TOP-.04), (4.91,21.91,TOP+.13))
    for s in (-1, 1):
        x = s*4.55
        model.box(stone, (x-.35,-19.55,TOP+.10), (x+.35,19.55,TOP+.28))
        model.box(ashlar, (x-.55,-19.6,TOP+.015), (x+.55,19.6,TOP+.11))

    foot = TOP + .31
    capital = foot + 11.44
    centres = (-13.40, -8.10, -2.98, 2.98, 8.10, 13.40)

    def doric(x: float, y: float, base: float, top: float, size: float) -> None:
        # Deep concave flutes run between the plinth and the neck of each shaft.
        profile = ((0,.92),(1.0,.90),(.80*(top-base),.812),(top-base-.66,.745))
        rings = []
        for dz, radius in profile:
            ring = []
            for i in range(120):
                angle = i*math.tau/120
                r = radius*size*(1-.092*(1+math.cos(20*angle))/2)
                ring.append((x+r*math.cos(angle),y+r*math.sin(angle),base+dz))
            rings.append(ring)
        model.loft(shaft, rings)
        model.box(stone, (x-1.08*size,y-1.08*size,base-.04), (x+1.08*size,y+1.08*size,base+.20))
        for offset, height, r0, r1, mat in (
            (.18,.11,1.018,.99,relief),(.29,.18,.99,.90,shaft),
            (top-base-.76,.14,.79,.79,relief), (top-base-.62,.15,.80,.82,shaft),
            (top-base-.47,.16,.82,.89,shaft), (top-base-.31,.15,.89,1.05,shaft),
        ):
            model.frustum(mat,(x,y),base+offset,base+offset+height,r0*size,r1*size,32)
        model.box(stone, (x-1.112*size,y-1.112*size,top-.16), (x+1.112*size,y+1.112*size,top))

    for y in centres:
        model.box(ashlar, (-2.30,y-.46,foot-.12),(2.30,y+.46,capital))
        for x in (-2.82, 2.82):
            doric(x,y,foot,capital,1.0)
    for y in centres:
        for side in (-1,1):
            yy = y+side*.46
            for x in (-1.13,1.12):
                model.box(ashlar,(x-.54,yy-.04,foot+.99),(x+.54,yy+.04,capital-1.71))
                model.box(relief,(x-.64,yy-.07,capital-1.73),(x+.64,yy+.07,capital-1.54))
    for left, right in pairwise(centres):
        centre = (left+right)/2
        for x in (-2.12,-1.06,0,1.06,2.12):
            model.box(ashlar,(x-.071,centre-1.47,capital-.18),(x+.071,centre+1.47,capital+.02))

    z = capital
    for width, half, lo, hi, mat in (
        (3.91,14.98,0,.23,relief), (3.82,14.92,.23,.88,stone),
        (3.95,15.06,.88,1.09,shaft), (3.83,14.96,1.09,2.12,ashlar),
        (4.17,15.27,2.12,2.33,shaft), (4.31,15.44,2.33,2.58,stone),
    ):
        model.box(mat,(-width,-half,z+lo),(width,half,z+hi))
    for face in (0, math.pi):
        turn = Matrix.Rotation(face, 4, "Z")
        for k in range(-12,13):
            y = k*1.19
            model.box(stone,(3.81,y-.24,z+1.10),(4.00,y+.24,z+2.08),turn)
            for flute in (-.142,0,.142):
                model.box(ashlar,(3.996,y+flute-.028,z+1.19),(4.015,y+flute+.028,z+2.015),turn)
            if k < 12:
                badge = turn @ Matrix.Translation((3.817,y+.60,z+1.60)) @ Matrix.Rotation(math.pi/2,4,"Y")
                for petal in range(5):
                    angle = petal*math.tau/5
                    local = badge @ Matrix.Translation((.192*math.cos(angle),.192*math.sin(angle),0))
                    model.frustum(relief,(0,0),0,.21,.115,.072,9,local,smooth=False)
                model.frustum(shaft,(0,0),0,.23,.13,.080,10,badge,smooth=False)
        for j in range(-27,28):
            model.box(ashlar,(3.97,j*.52-.11,z+2.07),(4.19,j*.52+.11,z+2.22),turn)

    z += 2.58
    model.box(stone,(-3.33,-13.22,z),(3.33,13.22,z+1.51))
    for face in (0, math.pi):
        turn = Matrix.Rotation(face,4,"Z")
        model.box(ashlar,(3.30,-10.78,z+.20),(3.428,10.78,z+1.29),turn)
        for zz in (.185,1.29):
            model.box(shaft,(3.41,-11.04,z+zz),(3.56,11.04,z+zz+.09),turn)
        for j in range(-10, 11):
            y = j*.986
            lean = .14*math.sin(j*2.34)
            body = [(3.45,y-.23,z+.27),(3.50,y+.24,z+.26),(3.58,y+lean+.12,z+.95),
                    (3.58,y+lean-.13,z+.94)]
            model.solid(relief,body,[(0,1,2,3)],turn)
            head = turn @ Matrix.Translation((3.43,y+lean,z+1.06)) @ Matrix.Rotation(math.pi/2,4,"Y")
            model.frustum(relief,(0,0),0,.22,.135,.095,10,head)
            for side in (-1,1):
                model.beam(relief,(3.58,y+lean+side*.06,z+.82),(3.54,y+side*.34,z+.69),.124,turn)
                model.beam(shaft,(3.58,y+lean+side*.067,z+.73),(3.52,y+side*.16,z+.32),.061,turn)
    model.box(shaft,(-3.67,-13.58,z+1.51),(3.67,13.58,z+1.79))
    model.taper(stone,(-2.88,-6.91,z+1.79),(2.88,6.91,z+2.93),(.83,.69))
    model.box("gate-patina-shadow",(-2.51,-4.46,z+2.93),(2.51,4.46,z+3.22))
    model.box("gate-patina",(-2.44,-4.39,z+3.13),(2.44,4.39,z+3.23))
    quadriga(model,Matrix.Translation((.41,0,z+3.22)) @ Matrix.Scale(1.46,4))

    for side in (-1,1):
        wing0, wing1 = sorted((side*14.22,side*19.52))
        model.box(stone,(-3.46,wing0,TOP+.13),(3.28,wing1,TOP+.38))
        for y in (14.56,16.04,17.52,19.0):
            for x in (-2.88,2.82):
                doric(x,side*y,TOP+.33,TOP+4.51,.41)
        model.box(ashlar,(-3.21,wing0,TOP+4.51),(3.13,wing1,TOP+4.94))
        model.box(stone,(-3.49,wing0,TOP+4.94),(3.40,wing1,TOP+5.17))

        y0,y1 = sorted((side*19.23,side*21.59))
        house = TOP+5.55
        model.box(ashlar,(-4.25,y0,TOP+.13),(3.72,y1,house))
        model.box(stone,(-4.44,y0-.22,house),(3.93,y1+.22,house+.29))
        rise = house+.87
        mid = (y0+y1)/2
        model.solid("gate-roof",[(-4.46,y0-.21,house+.28),(3.94,y0-.21,house+.28),
                                 (3.94,y1+.21,house+.28),(-4.46,y1+.21,house+.28),
                                 (-4.05,mid,rise),(3.58,mid,rise)],
                    [(0,1,5,4),(2,3,4,5),(1,2,5),(0,4,3)])
        for i in range(21):
            x = -4.22+i*.39
            for y in (y0-.20,y1+.20):
                model.beam("gate-roof",(x,y,house+.30),(max(-4.03,min(3.57,x)),mid,rise+.035),.078)
        for x in (-2.96,-.60,1.76):
            for y in (y0,y1):
                model.box("recess",(x-.39,y-.034,TOP+1.34),(x+.39,y+.035,TOP+4.43))
                model.box(stone,(x-.51,y-.08,TOP+4.40),(x+.51,y+.079,TOP+4.61))
                model.box(relief,(x-.44,y-.093,TOP+1.28),(x+.44,y+.093,TOP+1.44))
        model.box("recess",(3.715,mid-.48,TOP+.40),(3.76,mid+.48,TOP+4.1))
        model.box(shaft,(3.70,mid-.61,TOP+4.06),(3.84,mid+.61,TOP+4.31))
    model.finish({stone:.070, ashlar:.045, relief:.032, "gate-roof":.036,
                  "gate-sett-gray":.027, "gate-sett-warm":.024, "gate-sett-tan":.026})


def quadriga(model: Model, m: Matrix) -> None:
    bronze, shadow, edge = "gate-patina", "gate-patina-shadow", "gate-bronze-edge"
    model.box(shadow,(-2.63,-2.90,0),(2.20,2.90,.23),m)
    model.beam(shadow,(-1.99,0,.82),(1.52,0,1.08),.15,m)
    for index, y in enumerate((-2.17,-.73,.73,2.17)):
        # The outside horses turn their heads out and lift opposite forelegs.
        head_x = 2.18 - .13*(index in (1,2)) + .08*(index == 3)
        head_y = y + (-.20,-.015,.055,.20)[index]
        head_z = (2.95,3.14,3.0,2.89)[index]
        sections = [
            ((-.86,y,1.66),.12,.20), ((-.59,y,1.70),.335,.449),
            ((-.22,y,1.72),.36,.478), ((.24,y,1.67),.31,.42),
            ((.74,y,1.75),.40,.485), ((1.11,y,1.80),.37,.419),
            ((1.39,y,1.93),.17,.267),
        ]
        sculpted_tube(model,bronze,sections,m)
        sculpted_tube(model,bronze,[
            ((.83,y,1.73),.30,.38),((1.09,y,2.03),.315,.392),
            ((1.28,y,2.42),.272,.365),((1.45,head_y,head_z-.26),.214,.27),
            ((1.60,head_y,head_z-.035),.176,.194),
        ],m)
        sculpted_tube(model,bronze,[
            ((1.47,head_y,head_z+.08),.136,.15),((1.62,head_y,head_z+.04),.241,.235),
            ((1.81,head_y,head_z-.017),.206,.208),((head_x-.15,head_y,head_z-.28),.147,.156),
            ((head_x,head_y,head_z-.366),.142,.137),((head_x+.10,head_y,head_z-.40),.11,.115),
        ],m)
        for side in (-1,1):
            ear_y = head_y+side*.128
            sculpted_tube(model,edge,[
                ((1.60,ear_y,head_z+.137),.091,.10),
                ((1.56,ear_y+side*.04,head_z+.338),.073,.065),
                ((1.63,ear_y+side*.067,head_z+.45),.015,.026),
            ],m)
            model.beam(shadow,(1.73,head_y+side*.184,head_z+.017),
                       (1.83,head_y+side*.167,head_z-.035),.056,m)
            model.beam(shadow,(head_x-.05,head_y+side*.14,head_z-.34),
                       (head_x+.07,head_y+side*.108,head_z-.40),.061,m)
            model.beam(shadow,(head_x-.025,head_y+side*.156,head_z-.29),
                       (1.69,head_y+side*.212,head_z+.046),.073,m)
            model.beam(edge,(1.43,y+side*.29,2.39),(.98,y+side*.377,1.75),.078,m)
            for fore in (False,True):
                base_x = 1.01 if fore else -.49
                y_leg = y+side*(.24 if fore else .25)
                raised = fore and side == (-1)**index
                knee_x = base_x + (.45 if raised else .13 if fore else -.265)
                toe_x = base_x + (.32 if raised else side*.18 if fore else .17)
                toe_z = .84 if raised else .195
                knee_z = 1.21 if raised else .92 if fore else .83
                sculpted_tube(model,bronze,[
                    ((base_x,y_leg,1.67),.196,.191),
                    ((base_x+.07,y_leg+side*.015,1.37),.169,.131),
                    ((knee_x,y_leg+side*.027,knee_z),.134,.118),
                    ((toe_x-.04,y_leg+side*.06,toe_z+.22),.092,.082),
                    ((toe_x+.09,y_leg+side*.06,toe_z),.125,.121),
                ],m)
                model.beam(shadow,(toe_x-.01,y_leg+side*.06,toe_z+.055),
                           (toe_x+.17,y_leg+side*.06,toe_z+.038),.171,m)
        sculpted_tube(model,shadow,[
            ((.93,y,2.19),.096,.17),((1.00,y,2.52),.101,.170),
            ((1.21,head_y,head_z-.09),.105,.136),((1.43,head_y,head_z+.10),.097,.129),
            ((1.65,head_y,head_z+.20),.046,.086),
        ],m)
        for rib in range(5):
            x = .99 + .079*rib
            high = 2.3 + .13*rib
            model.beam(edge,(x,y+.098,high),(x-.13,y+.082,high-.24),.046,m)
        sculpted_tube(model,bronze,[
            ((-.71,y,1.96),.146,.168),((-.95,y+.085,1.74),.139,.141),
            ((-1.07,y+.135,1.44),.108,.139),((-1.19,y+.17,1.07),.071,.094),
            ((-1.10,y+.22,.88),.031,.042),
        ],m)
        model.beam(shadow,(head_x-.04,head_y,head_z-.36),(-1.53,y*.17,2.47),.075,m)
    model.beam(shadow,(.99,-2.60,1.60),(.99,2.60,1.60),.157,m)
    model.taper(bronze,(-2.49,-1.02,.41),(-1.02,1.02,1.60),(.94,1.12),m)
    for side in (-1,1):
        wheel = m @ Matrix.Translation((-1.72,side*1.21,.95)) @ Matrix.Rotation(math.pi/2,4,"X")
        for k in range(24):
            a,b = k*math.tau/24,(k+1)*math.tau/24
            model.beam(edge,(.72*math.cos(a),.72*math.sin(a),0),
                       (.72*math.cos(b),.72*math.sin(b),0),.115,wheel)
            if k % 3 == 0:
                model.beam(bronze,(0,0,0),(.72*math.cos(a),.72*math.sin(a),0),.103,wheel)
        for j in range(7):
            y = side*(.36+j*.135)
            # Raised wing feathers create a readable gap between Victory and the team.
            model.solid(bronze,[(-1.87,side*.26,2.79),(-2.09,y,3.09+j*.11),
                               (-2.60,y+side*.19,3.41+j*.085),(-2.28,y,3.0+j*.093)],
                        [(0,1,2),(0,2,3)],m)
    sculpted_tube(model,bronze,[
        ((-1.82,0,1.33),.43,.45),((-1.82,0,1.66),.34,.38),((-1.74,0,2.02),.28,.31),
        ((-1.72,0,2.37),.26,.29),((-1.72,0,2.72),.36,.30),((-1.69,0,3.04),.25,.30),
        ((-1.67,0,3.30),.17,.16),
    ],m)
    sphere(model,bronze,(-1.64,0,3.48),(.243,.245,.31),m)
    for j in range(4):
        y = (j-1.5)*.16
        model.beam(edge,(-1.50,y,2.12),(-1.46,y*1.64,1.48),.059,m)
    sculpted_tube(model,bronze,[
        ((-1.66,.22,2.94),.14,.155),((-1.40,.46,3.18),.109,.112),
        ((-1.25,.49,3.64),.112,.101),((-1.18,.51,3.77),.098,.107),
    ],m)
    model.beam(bronze,(-1.18,.51,3.60),(-1.19,.51,4.97),.128,m)
    wreath = m @ Matrix.Translation((-1.19,.51,4.98)) @ Matrix.Rotation(math.pi/2,4,"Y")
    for k in range(18):
        a,b = k*math.tau/18,(k+1)*math.tau/18
        model.beam(edge,(.34*math.cos(a),.34*math.sin(a),0),(.34*math.cos(b),.34*math.sin(b),0),.096,wreath)
    model.beam(shadow,(-1.18,.51,4.73),(-1.18,.51,5.26),.101,m)
    model.beam(shadow,(-1.18,.29,5.06),(-1.18,.72,5.06),.094,m)
    model.beam(bronze,(-1.15,.28,5.29),(-1.15,.71,5.29),.136,m)


def clock_tracery(model: Model, clock: float, centre: float, turn: Matrix, dial: Matrix) -> None:
    # Leaded panes register as a subdued web so the numerals and hands read first.
    for ring in (1.24, 2.27):
        for k in range(32):
            a,b = k*math.tau/32,(k+1)*math.tau/32
            model.beam("lead-came", (ring*math.cos(a),ring*math.sin(a),.215),
                       (ring*math.cos(b),ring*math.sin(b),.215),.028,dial)
    for k in range(12):
        a = k*math.tau/12
        model.beam("lead-came", (.25*math.cos(a),.25*math.sin(a),.214),
                   (2.25*math.cos(a),2.25*math.sin(a),.214), .030,dial)
    for side in (-1,1):
        for upper in (-1,1):
            y,z = side*3.12,centre+upper*3.16
            for petal in range(4):
                angle = petal*math.pi/2+math.pi/4
                knots = []
                for k in range(13):
                    a = math.tau*k/12
                    r = .21+.14*math.cos(a-angle)
                    knots.append((clock+.182,y+.16*math.cos(angle)+r*math.cos(a),
                                  z+.16*math.sin(angle)+r*math.sin(a)))
                for a,b in pairwise(knots):
                    model.beam("gilt-edge",a,b,.049,turn)
            sphere(model,"gilt-shadow",(clock+.183,y,z),(.083,.135,.135),turn)
            for sweep in (-1,1):
                path=[]
                for k in range(14):
                    q=k/13
                    edge=.53*q
                    stem=.30*math.sin(q*math.pi)*sweep
                    path.append((clock+.146,y+side*edge+stem,z-upper*.65*q+stem))
                for a,b in pairwise(path):
                    model.beam("gilt-edge",a,b,.050,turn)


def big_ben(model: Model) -> None:
    material("clock-blue", "#254361", rough=.47, metal=.36, vary=.19)
    material("shield-red", "#a53029", rough=.52)
    material("tower-stone", "#d2bc97", rough=.73, vary=.25, blocks=.6)
    material("clock-black", "#101d25", rough=.37, metal=.18, vary=.06)
    material("gilt-edge", "#edbc51", rough=.34, metal=.56, vary=.12)
    material("gilt-shadow", "#a47b2d", rough=.54, metal=.40, vary=.13)
    material("sandstone-cornice", "#dfc89e", rough=.67, bands=.48, vary=.15)
    material("window-shadow", "#38444a", rough=.46, vary=.13)
    material("lead-came", "#a58d64", rough=.60, metal=.21, vary=.08)
    material("slate-dark", "#263b4c", rough=.45, metal=.18, vary=.16)
    weather_surface("tower-stone", "#987f63", .70, .28, .092)
    weather_surface("sandstone-cornice", "#ac9574", .64, .24, .054)
    plinth(model, 11, "lawn")
    model.box("plaza",(-10.35,-3.77,TOP),(10.45,3.77,TOP+.06))
    for i in range(12):
        for j in range(5):
            x,y = -10.31+i*1.725,-3.73+j*1.491
            model.box("plaza" if (i+j*3)%5 else "sandstone-cornice",
                      (x,y,TOP+.04),(x+1.675,y+1.439,TOP+.093))
    model.box("coping",(-10.35,3.76,TOP),(10.45,3.98,TOP+.12))
    model.box("coping",(-10.35,-3.98,TOP),(10.45,-3.76,TOP+.12))
    for side in (-1,1):
        lantern(model,7.64,side*7.57,TOP)
        for x in (-7.35,-4.73,-2.11):
            flowering_hedge(model,x,side*8.43,1.13)
        for x in range(-9,10,2):
            model.box("coping",(x-.63,side*9.91-.22,TOP),(x+.63,side*9.91+.22,TOP+.25))
    model.finish({})
    model = Model()
    half = 4.3
    z = TOP
    model.taper("limestone", (-5.0, -5.0, z - 0.1), (5.0, 5.0, z + 2.0), (0.92, 0.92))
    for height, width in ((.19,4.98),(.64,4.87),(1.48,4.75),(1.88,4.65)):
        model.box("sandstone-cornice", (-width,-width,z+height), (width,width,z+height+.071))
    z += 2.0
    shaft_top = TOP + 30.5
    model.box("tower-stone", (-half, -half, z), (half, half, shaft_top))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-2.0, 0, 2.0):
            model.box("window-shadow", (half - 0.05, y - 0.32, z + 2.5), (half + 0.04, y + 0.32, shaft_top - 1.2), turn)
            for side in (-1, 1):
                model.beam("sandstone-cornice", (half+.132,y+side*.31,z+2.35),
                           (half+.132,y+side*.31,shaft_top-1.1), .115,turn)
                model.beam("limestone", (half + .13, y + side * .48, z + 1.9),
                           (half + .13, y + side * .48, shaft_top), .22, turn)
            model.beam("tower-stone", (half+.14, y, z+2.4), (half+.14, y, shaft_top-1.3), .09, turn)
        for zz in [z + 2.0 + 4.2 * k for k in range(7)]:
            model.box("limestone", (half - 0.1, -half, zz), (half + 0.12, half, zz + 0.35), turn)
            for y in (-2.,0.,2.):
                model.box("sandstone-cornice", (half-.02,y-.54,zz+.24),(half+.26,y+.54,zz+.39),turn)
                for side in (-1,1):
                    model.beam("sandstone-cornice", (half+.16,y+side*.28,zz+.37),
                               (half+.16,y,zz+.94),.081,turn)
                    model.beam("sandstone-cornice", (half+.16,y+side*.46,zz-.43),
                               (half+.16,y+side*.43,zz+.11),.083,turn)
            for y in (-2.0, 0, 2.0):
                for side in (-1, 1):
                    model.beam("limestone", (half+.15, y+side*.38, zz-.53),
                               (half+.15, y, zz-.09), .11, turn)
        for side in (-1,1):
            for y in (side*3.97,side*4.21):
                model.beam("sandstone-cornice",(half+.09,y,z+.25),(half+.09,y,shaft_top-.81),.086,turn)
            for row in range(11):
                zz=z+.76+2.51*row
                model.box("tower-stone",(half+.36,side*4.29-.22,zz),
                          (half+.377,side*4.29+.22,zz+.055),turn)
        for y in (-3.48, 3.48):
            for level in range(6):
                base = z + 4.1*level + 2.45
                model.box("recess", (half-.01, y-.15, base), (half+.21, y+.15, base+2.67), turn)
                model.beam("tower-stone", (half+.23, y-.2, base+2.67), (half+.23, y, base+2.94), .13, turn)
                model.beam("tower-stone", (half+.23, y+.2, base+2.67), (half+.23, y, base+2.94), .13, turn)
    for sx in (-1, 1):
        for sy in (-1, 1):
            model.box("limestone", (sx * half - 0.55, sy * half - 0.55, z), (sx * half + 0.45, sy * half + 0.45, shaft_top + 0.6))
    for margin,dz,height,mat in ((.12,-.88,.12,"gilt-shadow"),(.24,-.67,.16,"sandstone-cornice"),
                                  (.44,-.49,.17,"limestone"),(.45,-.31,.12,"sandstone-cornice")):
        edge=half+margin
        model.box(mat,(-edge,-edge,shaft_top+dz),(edge,edge,shaft_top+dz+height))
    z = shaft_top
    clock = 4.8
    model.box("limestone", (-clock, -clock, z), (clock, clock, z + 11.0))
    model.box("limestone", (-clock - 0.2, -clock - 0.2, z), (clock + 0.2, clock + 0.2, z + 0.6))
    centre = z + 5.4
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        model.box("clock-blue", (clock - .1, -4.75, z + .8), (clock + .015, 4.75, z + 10.2), turn)
        for side in (-1, 1):
            for i in range(6):
                y = side * 4.48
                model.box("gold", (clock, y - .14, z + 1.44 + i * 1.48),
                          (clock + .23, y + .14, z + 2.2 + i * 1.48), turn)
        model.box("gold", (clock - 0.05, -4.2, z + 1.1), (clock + 0.08, 4.2, z + 9.8), turn)
        model.box("clock-blue", (clock, -4.0, z + 1.3), (clock + 0.1, 4.0, z + 9.6), turn)
        dial = turn @ Matrix.Translation((clock + 0.1, 0, centre)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        model.frustum("gilt-shadow", (0, 0), 0, .108, 3.60, 3.60, 72, dial)
        model.frustum("gilt-edge", (0, 0), .091, .144, 3.50, 3.47, 72, dial)
        model.frustum("clock-black", (0, 0), .143, .187, 3.44, 3.44, 72, dial)
        model.frustum("dial", (0, 0), .175, .208, 3.29, 3.29, 72, dial)
        model.frustum("gilt-shadow", (0, 0), .294, .361, .26, .234, 24, dial)
        model.frustum("gilt-edge", (0, 0), .363, .403, .146, .124, 16, dial)
        clock_tracery(model, clock, centre, turn, dial)
        for k in range(60):
            tick = dial @ Matrix.Rotation(k * math.tau / 60, 4, "Z")
            model.box("clock-black", (2.97 if k%5 else 2.89,-.035 if k%5 else -.063,.208),
                      (3.23,.035 if k%5 else .063,.254),tick)
        strokes = {"I": (((-.25, 0), (.25, 0)),), "V": (((.25, -.11), (-.25, 0)), ((-.25, 0), (.25, .11))),
                   "X": (((-.25, -.1), (.25, .1)), ((.25, -.1), (-.25, .1)))}
        for k, number in enumerate(("XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
            marker = dial @ Matrix.Rotation(math.pi - k*math.tau/12, 4, "Z") @ Matrix.Translation((2.68, 0, .229))
            for j, letter in enumerate(number):
                offset = (j - (len(number)-1)*.5)*.2
                for (x0, y0), (x1, y1) in strokes[letter]:
                    model.beam("clock-blue", (x0, offset-y0, 0), (x1, offset-y1, 0), .087, marker)
        for angle, length, width in ((math.radians(240),1.84,.17),(math.radians(120),2.78,.136)):
            hand = dial @ Matrix.Rotation(angle,4,"Z")
            model.prism("clock-black", [(-.37,-width*.83),(-.05,-width*1.26),
                        (.34,-width),(length-.55,-width*.73),(length-.43,-width*1.14),
                        (length,0),(length-.43,width*1.14),(length-.55,width*.73),
                        (.34,width),(-.05,width*1.26),(-.37,width*.83)], .255,.335,hand)
            model.beam("clock-blue",(.30,0,.344),(length-.55,0,.344),.033,hand)
        for i in range(6):
            y = (i - 2.5)*1.03
            shield = turn @ Matrix.Translation((clock+.125, y, z+9.43)) @ Matrix.Rotation(math.pi/2, 4, "Y")
            model.prism("dial", [(-.28, -.29), (-.28, .29), (.16, .25), (.35, 0), (.16, -.25)], 0, .06, shield)
            model.box("shield-red", (-.25, -.07, .06), (.24, .07, .083), shield)
            model.box("shield-red", (-.1, -.24, .06), (.04, .24, .083), shield)
            model.beam("gilt-edge",(-.31,-.29,.064),(-.31,.29,.064),.045,shield)
        for y in (-3.1,-1.86,-.62,.62,1.86,3.1):
            model.beam("gilt-shadow", (clock+.17,y,z+1.36),(clock+.17,y,z+1.69), .065,turn)
        model.beam("gilt-edge",(clock+.18,-4.15,z+1.47),(clock+.18,4.15,z+1.47),.056,turn)
        model.solid("gold", [(clock, -4.2, z + 9.8), (clock, 4.2, z + 9.8), (clock, 0, z + 11.6),
                             (clock + 0.1, -4.2, z + 9.8), (clock + 0.1, 4.2, z + 9.8), (clock + 0.1, 0, z + 11.6)],
                    [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], turn)
        for side in (-1, 1):
            model.beam("gold", (clock + .16, 0, z + 11.57), (clock + .16, side * 4.25, z + 9.84), .19, turn)
    z += 11.0
    model.box("limestone", (-half, -half, z), (half, half, z + 5.0))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-2.2, 0, 2.2):
            model.box("glass", (half - 0.1, y - 0.6, z + 0.9), (half + 0.05, y + 0.6, z + 4.2), turn)
            for i in range(5):
                model.box("gilt-shadow", (half,y-.65,z+1.12+i*.63),(half+.15,y+.65,z+1.25+i*.63),turn)
                model.beam("window-shadow",(half+.167,y-.60,z+1.251+i*.63),
                           (half+.167,y+.60,z+1.251+i*.63),.049,turn)
            for side in (-1, 1):
                model.beam("glass", (half, y, z + 4.88), (half, y + side * .51, z + 4.08), .27, turn)
                model.beam("tower-stone", (half+.12, y, z+4.98), (half+.12, y+side*.69, z+4.15), .15, turn)
                model.beam("tower-stone", (half+.12, y+side*.69, z+4.15), (half+.12, y+side*.69, z+.72), .15, turn)
    z += 5.0
    model.box("limestone", (-half - 0.35, -half - 0.35, z), (half + 0.35, half + 0.35, z + 1.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            model.frustum("limestone", (sx * (half - 0.1), sy * (half - 0.1)), z + 1.0, z + 5.2, 0.6, 0.02, 4,
                          turn=math.pi / 4, smooth=False)
            model.frustum("gilt-edge", (sx*(half-.1),sy*(half-.1)),z+5.0,z+5.6,.12,.02,6)
            for h,r in ((1.38,.52),(2.35,.43),(3.19,.29),(3.91,.19)):
                model.frustum("sandstone-cornice",(sx*(half-.1),sy*(half-.1)),z+h,z+h+.17,r,r*.83,4,
                              turn=math.pi/4,smooth=False)
    z += 1.0
    roof_base = z
    model.frustum("roof", (0, 0), z, z + 10.6, 3.95 * math.sqrt(2), 1.2 * math.sqrt(2), 4, turn=math.pi / 4, smooth=False)
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        model.beam("gold", (3.92, 3.92, z), (1.2, 1.2, z + 10.6), .15, turn)
        for i in range(1, 11):
            edge = 3.96 - i * 2.75 / 10.6
            next_edge = edge - 2.75 / 10.6
            cols = max(4, round(edge*4))
            for col in range(cols):
                a = -1 + 2*(col+.045)/cols
                b = -1 + 2*(col+.955)/cols
                color = (i*3+col*7+i*col)%21
                mat = "slate" if color==0 else "slate-dark" if color in (4,12,18) else "roof"
                model.solid(mat, [(edge+.046, a*edge, z+i), (edge+.046, b*edge, z+i),
                                  (next_edge+.015, b*next_edge, z+i+1), (next_edge+.015, a*next_edge, z+i+1)],
                            [(0, 1, 2, 3)], turn, part="shingles-"+mat)
        for level, inset in ((2.3, 3.2), (6.0, 2.1)):
            model.box("gilt-shadow",(inset-.4,-.45,z+level),(inset+.5,.45,z+level+1.3),turn)
            model.box("clock-black",(inset+.49,-.31,z+level+.20),(inset+.52,.31,z+level+1.11),turn)
            model.beam("gilt-edge",(inset+.53,0,z+level+.19),(inset+.53,0,z+level+1.2),.083,turn)
            model.solid("roof", [(inset - 0.4, -0.55, z + level + 1.3), (inset + 0.55, -0.55, z + level + 1.3),
                                 (inset + 0.55, 0.55, z + level + 1.3), (inset - 0.4, 0.55, z + level + 1.3),
                                 (inset - 0.4, 0, z + level + 2.1), (inset + 0.55, 0, z + level + 2.1)],
                        [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], turn)
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2,4,"Z")
        model.beam("gilt-edge",(4.041,-3.83,z+.032),(4.041,3.83,z+.032),.083,turn)
        for i in range(15):
            y = (i-7)*.51
            model.beam("sandstone-cornice",(4.018,y,z-.44),(4.018,y,z-.15),.14,turn)
        for offset in (-.68,-.345,0,.345,.68):
            model.beam("clock-blue",(4.017,3.93*offset,z+.08),
                       (1.25,1.19*offset,z+10.51),.091,turn)
        for i in range(9):
            h = z+1.05+i
            x = 4.05-(1.05+i)*2.75/10.6
            model.beam("roof",(x,-x*.975,h),(x,x*.975,h),.065,turn)
        for side in (-1,1):
            for k in range(4):
                model.frustum("tower-stone",(3.7,side*(3.5-.24*k)),z-.73,
                              z+(.94 if not k else 0),.19,.042,8,turn)
    z += 10.6
    model.box("gold", (-1.25, -1.25, z), (1.25, 1.25, z + .26))
    model.box("lamp", (-.83, -.83, z+.26), (.83, .83, z+1.23))
    model.box("gold", (-1.25, -1.25, z+1.23), (1.25, 1.25, z+1.4))
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2, 4, "Z")
        for y in (-.84, 0, .84):
            model.beam("clock-blue", (.85, y, z+.24), (.85, y, z+1.25), .15, turn)
    model.frustum("roof", (0, 0), z + 1.4, z + 4.4, 1.0 * math.sqrt(2), 0.02, 4, turn=math.pi / 4, smooth=False)
    model.beam("gold", (0, 0, z + 4.2), (0, 0, z + 5.6), 0.3)
    model.beam("gold", (0, -0.5, z + 5.2), (0, 0.5, z + 5.2), 0.22)
    tower = model.finish({"limestone": .08, "gold": .024, "roof": .04, "clock-blue": .016, "gilt-edge": .015})
    scale = Matrix.Diagonal((1.23, 1.23, 1, 1))
    for obj in tower.values():
        mesh = obj.data
        assert isinstance(mesh, bpy.types.Mesh)
        for vertex in mesh.vertices:
            vertex.co.z += .12 * max(0, vertex.co.z - roof_base)
        obj.matrix_world = scale @ obj.matrix_world


BUILDERS = {29: moai, 30: stonehenge, 60: eiffel, 35: liberty, 37: pisa, 108: sphinx, 125: pyramid, 126: gate, 110: big_ben}


def setup(samples: int = SAMPLES) -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    bpy.data.batch_remove([block for group in (bpy.data.meshes, bpy.data.metaballs, bpy.data.materials,
                                                bpy.data.lights, bpy.data.cameras) for block in group])
    MATERIALS.clear()
    scene = bpy.context.scene
    assert scene is not None
    scene.render.engine = "CYCLES"  # ty: ignore[invalid-assignment]  # Registered by Cycles.
    cycles = getattr(scene, "cycles")
    cycles.device = "CPU"
    cycles.samples = samples
    cycles.seed = 0
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = .025
    cycles.use_denoising = True
    cycles.max_bounces = 6
    scene.render.threads_mode = "FIXED"
    scene.render.threads = THREADS
    scene.render.film_transparent = True
    scene.render.resolution_x = WIDTH * SCALE
    scene.render.resolution_y = HEIGHT * SCALE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    view_settings = scene.view_settings
    assert view_settings is not None
    view_settings.view_transform = "AgX"  # ty: ignore[invalid-assignment]  # OCIO profile.
    view_settings.look = "AgX - Medium High Contrast"  # ty: ignore[invalid-assignment]  # OCIO look.
    view_settings.exposure = .28
    world = bpy.data.worlds.new("sky")
    if not world.node_tree:
        world.use_nodes = True
    assert world.node_tree is not None
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    # A warm horizon and cool zenith produce a continuous reflection on curved metal.
    sky = world.node_tree
    direction = sky.nodes.new("ShaderNodeTexCoord")
    split = sky.nodes.new("ShaderNodeSeparateXYZ")
    sky.links.new(direction.outputs["Normal"], split.inputs["Vector"])
    elevation = sky.nodes.new("ShaderNodeMapRange")
    socket(elevation.inputs, "From Min").default_value = -1
    sky.links.new(split.outputs["Z"], elevation.inputs["Value"])
    horizon = sky.nodes.new("ShaderNodeValToRGB")
    assert isinstance(horizon, bpy.types.ShaderNodeValToRGB) and horizon.color_ramp
    stops = horizon.color_ramp.elements
    stops[0].color = (.30, .58, 1.08, 1)
    stops[1].color = (.46, .41, .33, 1)
    stops.new(.36).color = (.72, .89, 1.16, 1)
    stops.new(.49).color = (1.4, 1.33, 1.17, 1)
    stops.new(.54).color = (.42, .57, .49, 1)
    sky.links.new(elevation.outputs["Result"], socket(horizon.inputs, "Fac"))
    sky.links.new(socket(horizon.outputs, "Color"), background.inputs["Color"])
    socket(background.inputs, "Strength").default_value = 0.55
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
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 3.6
    sun.angle = math.radians(4)
    light = bpy.data.objects.new("sun", sun)
    light.rotation_euler = SUN.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(light)
    for name, colour, options in (
        ("plinth", "#8e7d63", {"vary": .17, "blocks": .79}),
        ("foundation-dark", "#83715c", {"vary": .19, "blocks": .92}),
        ("coping", "#ddc89e", {"vary": .12}),
        ("bronze", "#343d3e", {"metal": .55, "rough": .43}),
        ("lamp", "#ffdc91", {"glow": 1.25}),
        ("hedge", "#295439", {"vary": .32, "grain": 3.1}),
        ("leaf", "#729741", {"vary": .42, "grain": 2.5}),
        ("straw", "#c5a757", {"vary": .26}),
        ("path", "#b9a47b", {"vary": .15, "grain": 1.8}),
        ("slate", "#5e7075", {"vary": .17, "rough": .55}),
        ("grass", "#769147", {"vary": 0.22, "grain": 1.4}),
        ("lawn", "#639046", {"vary": 0.16, "grain": 1.2}),
        ("sand", "#d3ad76", {"vary": .14, "grain": .9}),
        ("paving", "#b2a993", {"vary": .13, "blocks": 1.7}),
        ("bank", "#6f8747", {"vary": .34, "grain": 1.66}),
        ("ditch", "#637a44", {"vary": .26, "grain": 2.1}),
        ("ahu", "#7d776c", {"vary": 0.2, "grain": 1.3}),
        ("pavers", "#8a857a", {"vary": 0.2, "grain": 2.0}),
        ("tuff", "#83725d", {"vary": .32, "grain": 1.08}),
        ("scoria", "#a2503a", {"vary": 0.18, "grain": 1.5}),
        ("sarsen", "#9b9588", {"vary": .32, "grain": .89}),
        ("bluestone", "#6f757a", {"vary": 0.18}),
        ("altar", "#8b8474", {"vary": 0.15}),
        ("iron", "#a57559", {"vary": 0.12, "rough": 0.6, "metal": 0.25}),
        ("pier", "#d6ccb5", {"vary": 0.08}),
        ("deck", "#bd8955", {"vary": 0.1, "rough": 0.6, "metal": 0.2}),
        ("fort", "#b0a593", {"vary": 0.12, "blocks": 0.8}),
        ("plaza", "#cfc6b4", {"vary": 0.06}),
        ("granite", "#cdbfa8", {"vary": 0.1, "blocks": 0.9}),
        ("recess", "#8f8372", {"vary": 0.08}),
        ("copper", "#6fa592", {"vary": 0.26, "grain": 1.6, "rough": 0.5, "metal": 0.35}),
        ("copperdark", "#4f8070", {"vary": 0.2, "rough": 0.5, "metal": 0.3}),
        ("gold", "#d6a845", {"vary": 0.1, "rough": 0.35, "metal": 0.85}),
        ("flame", "#f4b842", {"vary": .14, "rough": .29, "metal": .72, "glow": .23}),
        ("marble", "#efe9dc", {"vary": 0.08, "grain": 1.0, "rough": 0.6}),
        ("marbleshade", "#958473", {"vary": 0.08}),
        ("limestone", "#d8b47b", {"vary": 0.16, "bands": 0.6, "grain": 0.8}),
        ("bedrock", "#b99464", {"vary": 0.2, "bands": 0.5, "grain": 1.0}),
        ("headdress", "#b88d61", {"vary": .18, "bands": .35}),
        ("face", "#c29e73", {"vary": .13}),
        ("shadow", "#3a2f25", {"vary": 0.05}),
        ("stele", "#c8b08a", {"vary": 0.1}),
        ("courses", "#cea66b", {"vary": .24, "grain": 1.2}),
        ("sandstone", "#e2d4b3", {"vary": 0.1, "blocks": 0.6}),
        ("column", "#ddcfac", {"vary": 0.08}),
        ("frieze", "#b9aa88", {"vary": 0.08}),
        ("glass", "#3c4a52", {"vary": 0.08, "rough": 0.4}),
        ("dial", "#f4eedb", {"vary": 0.04, "rough": 0.4, "glow": 0.15}),
        ("hands", "#1f2326", {"vary": 0.02}),
        ("roof", "#465460", {"vary": 0.12, "rough": 0.5, "metal": 0.3}),
    ):
        material(name, colour, **options)


def render_frame(path: str | Path) -> None:
    scene = bpy.context.scene
    assert scene is not None
    graph = bpy.context.evaluated_depsgraph_get()
    triangles = 0
    for obj in scene.objects:
        if obj.type == "MESH" and not obj.hide_render:
            mesh = obj.evaluated_get(graph).data
            assert isinstance(mesh, bpy.types.Mesh) and mesh.polygons, obj.name
            triangles += len(mesh.loop_triangles)
    assert triangles, path
    print(f"{Path(path).stem} uses {triangles:,} triangles", flush=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def save_webp(output: Path, *args: str) -> None:
    with staged_art(output) as staged:
        subprocess.run(["magick", *args, "-define", "webp:lossless=true", str(staged)], check=True)


def save_sheet(frames: list[str], columns: int, output: Path) -> None:
    save_webp(output, "montage", *frames, "-background", "none", "-tile", f"{columns}x", "-geometry", "+0+0")


def weather_surface(name: str, mineral: str, scale: float, coverage: float, relief: float) -> None:
    tree = MATERIALS[name].node_tree
    assert tree is not None
    surface = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    coords = next(node for node in tree.nodes if node.type == "TEX_COORD")
    patches = tree.nodes.new("ShaderNodeTexNoise")
    socket(patches.inputs, "Scale").default_value = scale
    socket(patches.inputs, "Detail").default_value = 4.5
    socket(patches.inputs, "Roughness").default_value = .72
    tree.links.new(coords.outputs["Object"], patches.inputs["Vector"])
    amount = tree.nodes.new("ShaderNodeMapRange")
    socket(amount.inputs, "From Min").default_value = .47
    socket(amount.inputs, "From Max").default_value = .73
    socket(amount.inputs, "To Max").default_value = coverage
    tree.links.new(patches.outputs["Fac"], amount.inputs["Value"])
    tint = tree.nodes.new("ShaderNodeMixRGB")
    base_color = surface.inputs["Base Color"]
    color_links = base_color.links
    assert color_links
    color = color_links[0].from_socket
    assert color is not None
    tree.links.new(color, tint.inputs["Color1"])
    tree.links.new(tint.outputs["Color"], base_color)
    socket(tint.inputs, "Color2").default_value = linear(mineral)
    tree.links.new(amount.outputs["Result"], tint.inputs["Fac"])
    roughness = tree.nodes.new("ShaderNodeMath")
    assert isinstance(roughness, bpy.types.ShaderNodeMath)
    roughness.operation = "ADD"
    roughness.use_clamp = True
    rough_links = surface.inputs["Roughness"].links
    normal_links = surface.inputs["Normal"].links
    assert rough_links and normal_links
    rough = rough_links[0].from_socket
    normal = normal_links[0].from_socket
    assert rough is not None and normal is not None
    tree.links.new(rough, socket(roughness.inputs, "Value"))
    tree.links.new(amount.outputs["Result"], socket(roughness.inputs, "Value_001"))
    tree.links.new(socket(roughness.outputs, "Value"), surface.inputs["Roughness"])
    grain = tree.nodes.new("ShaderNodeTexNoise")
    socket(grain.inputs, "Scale").default_value = scale * 5.5
    socket(grain.inputs, "Detail").default_value = 3
    tree.links.new(coords.outputs["Object"], grain.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    socket(bump.inputs, "Strength").default_value = .38
    socket(bump.inputs, "Distance").default_value = relief
    tree.links.new(grain.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(normal, bump.inputs["Normal"])
    tree.links.new(bump.outputs["Normal"], surface.inputs["Normal"])


def render(kind: int, path: Path, samples: int = LANDMARK_SAMPLES) -> None:
    setup(samples)
    sun = bpy.data.lights["sun"]
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 2.8
    sun.color = (1, .968, .898)
    sun.angle = math.radians(6.5)
    world = bpy.context.scene.world if bpy.context.scene else None
    assert world is not None and world.node_tree
    sky = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    socket(sky.inputs, "Strength").default_value = .53
    for name, mineral, scale, coverage, relief in (
        ("ahu", "#8d8e63", .8, .48, .17), ("tuff", "#a99a73", .69, .45, .21),
        ("sarsen", "#a8a26e", .88, .61, .19), ("bluestone", "#777c66", .78, .51, .14),
        ("scoria", "#674132", 1.2, .46, .19), ("iron", "#77452e", 1.4, .44, .072),
        ("copper", "#2c5f57", .97, .59, .064), ("copperdark", "#92927a", 1.12, .36, .057),
        ("marble", "#c2ba9f", .75, .25, .066), ("courses", "#9f6f42", .83, .48, .18),
        ("limestone", "#a27850", .84, .35, .13), ("bedrock", "#8c633e", .72, .53, .21),
        ("face", "#9e7046", 1.02, .22, .12), ("headdress", "#756144", .79, .33, .16),
        ("sandstone", "#a99c76", .74, .34, .115), ("roof", "#394450", 1.35, .28, .085),
        ("gold", "#8e602a", 1.5, .29, .032), ("paving", "#8b825e", .69, .36, .12),
    ):
        weather_surface(name, mineral, scale, coverage, relief)
    material("coral", "#fd5252", rough=.59)
    material("ivory", "#fff8cf", rough=.64)
    material("pollen", "#ffb826", rough=.76)
    material("sprig", "#40834a", grain=3.1, vary=.45)
    scene = bpy.context.scene
    assert scene and scene.camera
    camera = scene.camera.data
    assert isinstance(camera, bpy.types.Camera)
    camera.ortho_scale = LANDMARK_HEIGHT * PIXEL
    camera.shift_y = (LANDMARK_ORIGIN_Y - LANDMARK_HEIGHT / 2) / LANDMARK_HEIGHT
    scene.render.resolution_x = LANDMARK_WIDTH * SCALE
    scene.render.resolution_y = LANDMARK_HEIGHT * SCALE
    BUILDERS[kind](Model())
    xy, z = {
        29: (1.36, .96), 30: (1.36, 1.37), 60: (2.068, 1.968),
        35: (1.36, 1.030), 37: (1.36, 1.134), 108: (2.068, 1.94),
        125: (1.36, 1.055), 126: (1.36, 1.515), 110: (1.414, 1.22),
    }[kind]
    transform = Matrix.Diagonal((xy, xy, z, 1))
    if kind == 108:
        transform = transform @ Matrix.Translation((0, 0, -SPHINX_BASE))
    for obj in scene.objects:
        if obj.type in {"MESH", "FONT"}:
            obj.matrix_world = transform @ obj.matrix_world
    render_frame(path)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=LANDMARK_SAMPLES)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    with TemporaryDirectory(prefix="holiday-landmarks-") as directory:
        frames = []
        for kind in AUCTION_LANDMARKS:
            frame = Path(directory) / f"{kind}.png"
            render(kind, frame, args.samples)
            frames.append(str(frame))
        save_sheet(frames, COLUMNS, args.output)


if __name__ == "__main__":
    main()
