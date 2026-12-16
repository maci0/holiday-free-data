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


def plinth(model: Model, half: float, surface: str) -> None:
    if surface in {"grass", "lawn", "sand"}:
        ground_texture(surface)
    model.box("recess", (.18-half, .18-half, 0), (half-.18, half-.18, TOP-.14))
    model.box(surface, (-half+.42, -half+.42, TOP-.27), (half-.42, half-.42, TOP))
    rng = random.Random(149)
    count = round(half/1.8)
    for i in range(4):
        turn = Matrix.Rotation(i*math.pi/2, 4, "Z")
        ends = [-half, *(-half+j*(2*half-.42)/count+rng.uniform(-.46, .46) for j in range(1, count)), half-.42]
        for j, (y, end) in enumerate(pairwise(ends)):
            mat = "plinth" if (j+i*3) % 6 else "foundation-dark"
            model.box(mat, (half-.42, y, 0), (half, end-.048, TOP-.31), turn, part="foundation-"+mat)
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


def meadow(model: Model, seed: int, inner: float) -> None:
    rng = random.Random(seed)
    for _ in range(390):
        x, y = rng.uniform(-22.1,22.1), rng.uniform(-22.1,22.1)
        if math.hypot(x,y) < inner or rng.random()+.29*math.sin(.47*x+.3*y) < .41:
            continue
        if rng.random() < .13:
            size = rng.uniform(.2,.68)
            sphere(model, "pavers", (x,y,TOP-.02), (size,size*.68,size*.37), IDENTITY)
            continue
        for i in range(rng.randint(4,8)):
            a = i*2.399963
            h = rng.uniform(.24,.87)
            delta = Vector((math.cos(a),math.sin(a),h))
            edge = Vector((-delta.y,delta.x,0))*rng.uniform(.055,.095)
            base = Vector((x,y,TOP-.04)) + delta*.10
            mid = base+Vector((delta.x*.16,delta.y*.16,h*.61))
            tip = mid+Vector((delta.x*.21,delta.y*.21,h*.39))
            model.solid("sprig" if i%4 else "straw", [base,mid-edge,tip,mid+edge], [(0,1,2,3)])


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


def moai(model: Model) -> None:
    plinth(model, 23, "grass")
    meadow(model, 29, 17)
    rng = random.Random(29)
    # Four moai stand on separate basalt platforms in an open meadow.
    for x, y, size, yaw, hat in (
        (9.8, 9.1, 1.24, 19, False), (8.9, -10.4, 1.00, 30, False),
        (-10.9, -7.6, 1.13, 40, False), (-8.9, 9.8, 1.06, 22, True),
    ):
        footing = Matrix.Translation((x, y, TOP)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        for k in range(3):
            for j in range(4):
                left, front = -3.12 + k * 2.07, -3.84 + j * 1.92
                dressed_stone(model, "ahu", (left, front, -.10),
                              (left + 2.00, front + 1.84, .42 + rng.uniform(-.11, .065)), footing, rng)
        m = footing @ Matrix.Translation((0, 0, .41)) @ Matrix.Scale(size, 4)
        body = [(0, 1.59, 2.34), (1.7, 1.59, 2.23), (4.6, 1.48, 2.24),
                (5.48, 1.28, 2.19), (5.83, 1.2, 1.85), (6.2, 1.24, 1.29)]
        model.loft("tuff", [[(rx * u, ry * v, level) for u, v in
                             ((1, .6), (.68, 1), (-.7, 1), (-1, .7),
                              (-1, -.7), (-.7, -1), (.68, -1), (1, -.6))]
                            for level, rx, ry in body], m, smooth=False)
        rings = []
        for z, front, back, width in ((5.7, 1.8, -1.1, 1.2), (7.5, 1.62, -1.8, 1.6),
                                      (10.3, 1.47, -2, 1.87), (13.7, 1.25, -1.9, 1.76),
                                      (14.4, 1.02, -1.7, 1.34)):
            rings.append([(front, -width * .72, z), (front, width * .72, z),
                          (front - .7, width, z), (back + .6, width, z), (back, width * .62, z),
                          (back, -width * .62, z), (back + .6, -width, z), (front - .7, -width, z)])
        model.loft("tuff", rings, m)
        model.loft("tuff", [[(x, y * width, z) for x, y in
                             ((front, -.73), (front, .73), (front - .42, 1),
                              (1.23, .87), (1.23, -.87), (front - .42, -1))]
                            for z, front, width in ((10.62, 2.01, 1.64), (10.93, 2.19, 1.65),
                                                    (11.38, 1.94, 1.64), (11.7, 1.55, 1.56))],
                   m, smooth=False)
        model.solid("tuff", [(1.3, -0.65, 10.7), (1.3, 0.65, 10.7), (1.3, 0.75, 7.9), (1.3, -0.75, 7.9),
                             (1.6, -0.5, 10.7), (1.6, 0.5, 10.7), (2.55, 0.65, 7.9), (2.55, -0.65, 7.9)],
                    [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m)
        sphere(model, "tuff", (1.51, 0, 7.3), (.37, .98, .26), m)
        sphere(model, "tuff", (1.62, 0, 6.95), (.28, .92, .25), m)
        dressed_stone(model, "tuff", (1.2, -1.3, 5.7), (2.1, 1.3, 6.7), m, rng)
        for side in (-1, 1):
            dressed_stone(model, "tuff", (-.7, side*1.7-.25, 7.4), (.5, side*1.7+.25, 12.3), m, rng)
            sphere(model, "tuff", (1.51, side*.95, 10.11), (.21,.57,.24), m)
            model.beam("tuff", (1.65, side * .46, 9.92), (1.56, side * 1.38, 9.94), .11, m)
            sphere(model, "tuff", (1.56, side * 1.1, 9.48), (.26, .59, .39), m)
            for k in range(4):
                model.beam("tuff", (1.58, side * 1.29, 1.17+k*.18),
                           (1.59, side * (.4+.10*k), 1.03+k*.19), .14, m)
            model.beam("tuff", (1.53, side * .51, 1.45), (1.58, side * 1.28, 1.36), .3, m)
            model.beam("tuff", (1.6, side * .85, 4.9), (1.42, side * 1.7, 5.4), .26, m)
            model.beam("tuff", (-0.3, side * 2.25, 5.6), (1.3, side * 1.1, 1.3), 0.55, m)  # arms
        if hat:
            rings = [[(-.25+radius*math.cos(a)+rng.uniform(-.04, .04), radius*math.sin(a)+rng.uniform(-.04, .04),
                       z+rng.uniform(-.065, .065)) for a in (j*math.tau/56 for j in range(56))]
                     for z, radius in ((14.15, 1.94), (14.38, 2.03), (15.6, 1.98), (16.12, 1.82),
                                       (16.2, 1.19), (16.39, 1.12), (16.77, .96))]
            model.loft("scoria", rings, m)
    model.finish({"tuff": 0.19, "ahu": 0.12, "pavers": 0.15, "scoria": 0.15})


def stonehenge(model: Model) -> None:
    plinth(model, 23, "grass")
    meadow(model, 30, 19.6)
    rng = random.Random(30)
    erosion = random.Random(730)
    axis = math.radians(29)  # The avenue and inner horseshoe share the solstice axis.

    def stone(mat: str, angle: float, radius: float, width: float, thick: float, height: float,
              lean: float = 2.5, z: float = TOP - 0.3) -> Matrix:
        tilt = Euler((math.radians(rng.uniform(-lean, lean)), math.radians(rng.uniform(-lean, lean)),
                      angle + math.radians(rng.uniform(-4, 4)))).to_matrix().to_4x4()
        place = Matrix.Translation((radius * math.cos(angle), radius * math.sin(angle), z)) @ tilt
        rings = []
        for level, scale in ((0, 1), (.18, .98), (.42, 1), (.57, .97), (.8, .94), (.93, .91), (1, .76)):
            corners = []
            for x, y in ((1, .65), (.68, 1), (-.7, 1), (-1, .55), (-1, -.7), (-.65, -1), (.65, -1), (1, -.6)):
                size = scale * rng.uniform(.465, .555)
                corners.append(Vector((x*thick*size, y*width*size, height*level+rng.uniform(-.12, .12))))
            ring = []
            for a, b in zip(corners, corners[1:]+corners[:1], strict=True):
                middle = a.lerp(b, erosion.uniform(.35, .65))
                ridge = erosion.uniform(.88, 1.12)
                ring.extend([a, (middle.x*ridge, middle.y*ridge, middle.z+erosion.uniform(-.19, .19))])
            rings.append(ring)
        model.loft(mat, rings, place, smooth=False)
        return place

    # Low grassy banks, with a break in the earthwork at the entrance.
    for k in range(96):
        a, b = axis + k*math.tau/96, axis + (k+1)*math.tau/96
        lift0 = max(0.,min(1.,(k-2)/3,(94-k)/3))
        lift1 = max(0.,min(1.,(k-1)/3,(93-k)/3))
        profile = [(19.45, .01), (18.74, .42), (18.22, .55), (17.76, .36),
                   (17.22, .04), (16.35, .05), (15.8, .26), (15.2, .17), (14.85, .01)]
        for level, ((r0, h0), (r1, h1)) in enumerate(pairwise(profile)):
            s0 = 1+.037*math.sin(a*5)+.023*math.cos(a*13)+.01*math.sin(a*27)
            s1 = 1+.037*math.sin(b*5)+.023*math.cos(b*13)+.01*math.sin(b*27)
            points = [(r0*s0*math.cos(a), r0*s0*math.sin(a), TOP+h0*lift0+.006),
                      (r1*s0*math.cos(a), r1*s0*math.sin(a), TOP+h1*lift0+.006),
                      (r1*s1*math.cos(b), r1*s1*math.sin(b), TOP+h1*lift1+.006),
                      (r0*s1*math.cos(b), r0*s1*math.sin(b), TOP+h0*lift1+.006)]
            model.solid("ditch" if level == 4 and min(lift0, lift1) > .5 else "bank", points, [(3, 2, 1, 0)])
    ground = TOP + 0.3
    standing = {0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13, 15, 17, 19, 22, 25, 27, 29}
    lintels = {4, 5, 6, 7, 8, 9}
    approach = Matrix.Rotation(axis, 4, "Z")
    model.prism("path", [(14.1,-1.5), (22.35,-2.7), (22.35,2.65), (14.1,1.43)], TOP-.1, TOP+.099, approach)
    height = 6.18
    for i in range(30):
        angle = axis + math.radians(6 + i * 12)
        if i in standing:
            pillar = height + rng.uniform(-.3, .3)
            frame = stone("sarsen", angle, 13.2, 2.55, 1.61, pillar, z=ground)
            if i not in lintels and (i-1)%30 not in lintels and i%3 == 0:
                model.frustum("sarsen", (0, 0), pillar-.14, pillar+.29, .35, .23, 8, frame, smooth=False)
        elif rng.random() < 0.6:
            fall = angle + math.radians(rng.uniform(-30, 30))
            place = Matrix.Translation((13.6 * math.cos(angle), 13.6 * math.sin(angle), ground)) @ Matrix.Rotation(fall, 4, "Z")
            dressed_stone(model, "sarsen", (0, -1.1, 0), (5.6, 1.1, 1.2), place, rng)
        if i in lintels and i in standing and (i + 1) % 30 in standing:
            a, b = angle, angle + math.radians(12)
            lo = Vector((13.2 * math.cos(a), 13.2 * math.sin(a), ground + height))
            hi = Vector((13.2 * math.cos(b), 13.2 * math.sin(b), ground + height))
            centre, span = (lo + hi) / 2, (hi - lo).length + .14
            place = Matrix.Translation(centre.to_tuple()) @ Matrix.Rotation(math.atan2(*(hi - lo).yx), 4, "Z")
            dressed_stone(model, "sarsen", (-span/2, -.72, -.32), (span/2, .62, 1.15+.12*math.sin(i*2.4)), place, rng)
    for i in range(26):
        if rng.random() < 0.75:
            stone("bluestone", axis + math.radians(4 + i * 360 / 26), 10.4, 0.9, 0.7, rng.uniform(2.2, 3.0), 6, ground)
    for i in range(11):
        stone("bluestone", axis + math.radians(140 + i * 8), 5.2, 0.8, 0.6, rng.uniform(2.8, 3.6), 3, ground)
    for offset, tall, ruined in ((180, 11.6, True), (125, 9.4, False), (-125, 9.4, True),
                                 (70, 8.6, False), (-70, 8.6, False)):
        angle = axis + math.radians(offset)
        tangent = Vector((-math.sin(angle), math.cos(angle), 0))
        centre = Vector((8.0 * math.cos(angle), 8.0 * math.sin(angle), ground))
        turn = Matrix.Rotation(angle, 4, "Z")
        for side in (-1, 1):
            if ruined and side == 1:
                spot = centre + tangent * 2.5 + Vector((-1.5 * math.cos(angle), -1.5 * math.sin(angle), 0))
                dressed_stone(model, "sarsen", (-1.3,-.9,0), (1.3,.9,1.5),
                              Matrix.Translation(spot.to_tuple()) @ Matrix.Rotation(angle+.4,4,"Z"), erosion)
                dressed_stone(model, "sarsen", (0,-1.3,0), (tall*.68,1.3,1.6),
                              Matrix.Translation(spot.to_tuple()) @ Matrix.Rotation(angle+2.2,4,"Z"), erosion)
                continue
            lean = Matrix.Rotation(math.radians(-7), 4, "X") if ruined else IDENTITY
            place = Matrix.Translation((centre + tangent * side * 1.55).to_tuple()) @ turn @ lean
            dressed_stone(model, "sarsen", (-.85, -1.2, 0), (.85, 1.2, tall), place, rng)
        if not ruined:
            place = Matrix.Translation((centre + Vector((0, 0, tall))).to_tuple()) @ turn
            dressed_stone(model, "sarsen", (-.8, -2.9, 0), (.8, 2.9, 1.25), place, rng)
    # Altar stone, slaughter stone and heel stone.
    altar = Matrix.Translation((-2.6*math.cos(axis), -2.6*math.sin(axis), ground)) @ Matrix.Rotation(axis+1.4, 4, "Z")
    dressed_stone(model, "altar", (-.5, -2.4, 0), (.5, 2.4, .55), altar, erosion)
    slaughter = Matrix.Translation((16.6*math.cos(axis), 16.6*math.sin(axis), TOP)) @ Matrix.Rotation(axis+.3, 4, "Z")
    dressed_stone(model, "sarsen", (-1.2, -2.6, 0), (1.2, 2.6, .7), slaughter, erosion)
    heel = Matrix.Translation((19.6 * math.cos(axis + 0.12), 19.6 * math.sin(axis + 0.12), TOP - 0.3)) @ Euler(
        (math.radians(-9), math.radians(6), axis)).to_matrix().to_4x4()
    dressed_stone(model, "sarsen", (-1.08, -1.22, 0), (1.1, 1.22, 5.6), heel, erosion)
    model.finish({"sarsen": 0.22, "bluestone": 0.15, "altar": 0.14})


def eiffel(model: Model) -> None:
    material("iron-angle", "#8c644d", rough=.49, metal=.42, vary=.23)
    material("iron-upper", "#a17c61", rough=.54, metal=.39, vary=.19)
    material("iron-plate", "#775342", rough=.58, metal=.33, vary=.19)
    weather_surface("iron-angle", "#704c39", 1.18, .38, .044)
    weather_surface("iron-upper", "#896148", .91, .35, .036)
    plinth(model, 23, "lawn")
    model.box("paving", (-18,-18,TOP-.12), (18,18,TOP+.075))
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2,4,"Z")
        model.box("path", (0,-3.7,TOP), (22.54,3.7,TOP+.127), turn)
        model.box("coping", (17.92,-20.72,TOP), (18.25,20.72,TOP+.12), turn)
        for side in (-1,1):
            model.box("slate", (0,side*3.52-.14,TOP), (22.54,side*3.52+.14,TOP+.131), turn)
            pos = turn @ Vector((16.36,side*5.63,TOP+.08))
            lantern(model,*pos)
            for i in range(6):
                pos = turn @ Vector((20.32,side*(5.86+2.68*i),TOP))
                planting(model,pos.x,pos.y,1.22)
                if i in (1,4):
                    flowering_hedge(model,pos.x*.965,pos.y*.965,1.22)
    model.frustum("slate",(0,0),TOP+.127,TOP+.15,5.6,5.6,48)
    model.frustum("coping",(0,0),TOP+.15,TOP+.179,5.36,5.36,48)
    for angle in range(8):
        turn = Matrix.Rotation(angle*math.tau/8,4,"Z")
        model.prism("paving",[(0,-.19),(5.1,-.48),(5.1,.48),(0,.19)],TOP+.175,TOP+.18,turn)
    model.finish({})
    model = Model()
    # Leg centre and half-width along height, then the single shaft above the second platform.
    legs = [(0.0, 11.4, 2.9), (4.0, 9.4, 2.6), (8.0, 7.6, 2.3), (11.6, 6.1, 2.05), (16.0, 4.6, 1.75),
            (20.0, 3.5, 1.5), (23.6, 2.6, 1.32)]
    shaft = [(23.6, 3.9), (28.0, 3.4), (33.0, 2.95), (38.0, 2.6), (43.0, 2.3), (48.0, 2.05), (52.0, 1.85),
             (56.0, 1.65)]
    base = TOP + 0.9
    rail, brace = .57, .265
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        model.box("pier", (sx * 11.4 - 3.4, sy * 11.4 - 3.4, TOP), (sx * 11.4 + 3.4, sy * 11.4 + 3.4, base))
        model.box("granite", (sx*11.4-3.23, sy*11.4-3.23, base-.24), (sx*11.4+3.23, sy*11.4+3.23, base+.17))

        def corners(c: float, h: float, z: float) -> list[Vector]:
            return [Vector((sx * c + dx * h, sy * c + dy * h, base + z)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

        for (z0, c0, h0), (z1, c1, h1) in zip(legs, legs[1:]):
            lo, hi = corners(c0, h0, z0), corners(c1, h1, z1)
            for i in range(4):
                model.beam("iron", lo[i], hi[i], rail)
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
                    model.beam("iron-angle", lo[post]+outward*.26, hi[post]+outward*.26, .27)
                saddle = [(lo[i]*.79+hi[j]*.21), (lo[j]*.5+lo[i]*.5), (lo[i]*.77+hi[i]*.23)]
                model.solid("iron-plate", saddle, [(0, 1, 2)])
                model.beam("iron", lo[i], hi[j], brace)
                model.beam("iron-angle", lo[j], hi[i], brace)
                model.beam("iron", hi[i], hi[j], brace)
                a, b = (lo[i]+hi[i])/2, (lo[j]+hi[j])/2
                model.beam("iron", a, b, .155)
        if sx == sy:
            a = Vector((sx*10.25, sy*10.25, base+.8))
            b = Vector((sx*3.8, sy*3.8, base+22.75))
            for side in (-1, 1):
                shift = Vector((side*.42, -side*.42, 0))
                model.beam("iron-plate", a+shift, b+shift, .16)
            model.box("glass", (sx*6.6-.51, sy*6.6-.51, base+11.7), (sx*6.6+.51, sy*6.6+.51, base+13.07))
    for (z0, h0), (z1, h1) in zip(shaft, shaft[1:]):
        lo = [Vector((dx * h0, dy * h0, base + z0)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        hi = [Vector((dx * h1, dy * h1, base + z1)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i+1) % 4
            model.beam("iron-upper", lo[i], hi[i], rail*.85)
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
            y = 8.9*math.cos(t)
            z = 2.15+8.52*math.sin(t)**.93
            points.append(Vector((11.6-z*.43,y,base+z)))
        for k, (a, b) in enumerate(zip(points, points[1:])):
            model.beam("iron", a, b, .56, turn, depth=.68)
            chord = Vector((0, 0, .87))
            model.beam("iron-angle", a+chord, b+chord, .24, turn)
            model.beam("iron-plate", a if k%2 else b, b+chord if k%2 else a+chord, .13, turn)
            if 7 <= k <= 24:
                model.beam("iron", a, (7.4, a.y, base + 11.65), .16, turn)
    for z, half, depth in ((11.6, 7.6, 1.5), (23.6, 4.6, 1.1)):
        model.box("deck", (-half, -half, base + z), (half, half, base + z + depth))
        model.box("iron", (-half - 0.15, -half - 0.15, base + z + depth), (half + 0.15, half + 0.15, base + z + depth + 0.45))
        floor = base + z + depth + .45
        for face in range(4):
            turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
            model.box("glass", (half - .45, -half, floor - depth), (half, half, floor - .45), turn)
            model.beam("gold", (half, -half, floor), (half, half, floor), .18, turn)
            model.beam("iron", (half, -half, floor + .83), (half, half, floor + .83), .18, turn)
            divisions = round(half * 1.6)
            for i in range(divisions + 1):
                y = half * (2 * i / divisions - 1)
                model.beam("iron-angle", (half, y, floor-depth), (half, y, floor+.83), .15, turn)
                if i:
                    middle = y-half/divisions
                    model.beam("iron-plate", (half+.03, middle, floor-depth), (half+.03, middle, floor-.45), .07, turn)
            model.beam("iron-angle", (half, -half, floor+.36), (half, half, floor+.36), .125, turn)
    top = base + 56.0
    model.box("deck", (-2.3, -2.3, top), (2.3, 2.3, top + 1.0))
    model.box("glass", (-1.8, -1.8, top + 1.0), (1.8, 1.8, top + 2.4))
    for x in (-1.8, 0, 1.8):
        for y in (-1.8, 0, 1.8):
            if x or y:
                model.beam("deck", (x, y, top + 1), (x, y, top + 2.5), .24)
    model.box("deck", (-2.0, -2.0, top + 2.4), (2.0, 2.0, top + 2.8))
    model.frustum("iron", (0, 0), top + 2.8, top + 5.2, 1.3, 0.75, 4, turn=math.pi / 4, smooth=False)
    model.frustum("iron", (0, 0), top + 5.2, top + 6.2, 0.9, 0.25, 12)
    model.beam("iron", (0, 0, top + 6.0), (0, 0, top + 8.0), 0.45)
    sculpture = model.finish({"pier": .20, "deck": .06, "iron": .032, "iron-angle": .025, "iron-upper": .024})
    spread = Matrix.Diagonal((1.19, 1.19, 1, 1))
    for obj in sculpture.values():
        obj.matrix_world = spread @ obj.matrix_world


def liberty(model: Model) -> None:
    material("liberty-stone", "#ae9b80", rough=.83, vary=.15, grain=1.15, blocks=1.65)
    material("liberty-dressed", "#bfb099", rough=.78, vary=.12, grain=1.6)
    material("liberty-recess", "#4d463e", rough=.88, vary=.14, grain=1.2)
    material("liberty-copper", "#71aa91", rough=.61, metal=.24, vary=.12, grain=1.05)
    material("liberty-trim", "#5c9382", rough=.58, metal=.26, vary=.1, grain=1.23)
    material("liberty-lettering", "#467162", rough=.64, metal=.15, vary=.08)
    material("liberty-glazing", "#263e36", rough=.48, metal=.07, vary=.1)
    material("liberty-gilt", "#e9ad39", rough=.31, metal=.68, vary=.16, grain=2.8)
    weather_surface("liberty-stone", "#786c52", .65, .28, .08)
    weather_surface("liberty-copper", "#3f7364", .46, .31, .026)
    plinth(model, 23, "lawn")
    liberty_pedestal(model)
    statue(model, TOP + 27.12)
    sculpture = model.finish({"liberty-stone": .11, "liberty-dressed": .095, "granite": .075, "coping": .065})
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
    base_turn = Matrix.Rotation(math.radians(8), 4, "Z")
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
    head_pose = (m @ Matrix.Translation((-.31, -.34, 21.22)) @ Matrix.Rotation(math.radians(3), 4, "Z")
                 @ Matrix.Rotation(math.radians(-15), 4, "Y"))
    head = head_pose @ Matrix.Diagonal((1.08, 1.13, 1.12, 1)) @ Matrix.Translation((0, 0, -21.22))
    ray_pose = head_pose @ Matrix.Translation((0, 0, -21.22))
    contour = (
        (20.27, .50, .55, -.11), (20.62, .57, .58, -.07), (20.81, .70, .63, .025),
        (21.02, .82, .73, .053), (21.32, .87, .846, .038), (21.66, .905, .945, .032),
        (22.05, .879, .938, .035), (22.47, .878, .906, .014), (22.76, .854, .86, -.016),
        (23.03, .74, .74, -.19), (23.29, .47, .51, -.20), (23.38, .10, .10, -.22),
    )

    def face_relief(y: float, z: float) -> float:
        nose = .217 * math.exp(-((z - 21.81) / .384)**2 - (y / .17)**2)
        nose += .182 * math.exp(-((z - 21.60) / .153)**2 - (y / .193)**2)
        nose += .102 * math.exp(-((z - 21.55) / .107)**2 - ((abs(y) - .145) / .10)**2)
        nose -= .027 * math.exp(-((z - 21.51) / .041)**2 - ((abs(y) - .112) / .058)**2)
        eye_x = (abs(y) - .439) / .252
        eye_center = 21.988 + .031 * eye_x
        envelope = max(0., 1 - eye_x**2)
        eye = -.073 * math.exp(-((z - eye_center) / .153)**2 - eye_x**4)
        eye += .129 * envelope**.62 * math.exp(-((z - eye_center) / (.047 + .060 * envelope))**2)
        eye += .029 * envelope * math.exp(-((z - eye_center - .071 * envelope) / .028)**2)
        eye -= .022 * envelope * math.exp(-((z - eye_center - .100 * envelope) / .029)**2)
        eye += .022 * envelope * math.exp(-((z - eye_center + .065 * envelope) / .038)**2)
        eye -= .021 * math.exp(-((z - eye_center - .002) / .047)**2 - ((abs(y) - .419) / .055)**2)
        brow_height = 22.155 + .06 * math.exp(-((abs(y) - .43) / .18)**2)
        brow = .069 * math.exp(-((z - brow_height) / .116)**2 - ((abs(y) - .435) / .285)**2)
        cheek = .10 * math.exp(-((z - 21.65) / .277)**2 - ((abs(y) - .64) / .24)**2)
        lips = .098 * math.exp(-((z - 21.273) / .076)**2 - (y / .332)**4)
        lips += .092 * math.exp(-((z - 21.157) / .085)**2 - (y / .285)**4)
        lips -= .036 * math.exp(-((z - 21.218) / .033)**2 - (y / .363)**4)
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
                z_low = 22.78 - .59 * math.sin(u * math.pi / 2)**.78 + .028 * math.sin(9 * u)
                z_high = 23.20 - .32 * u**2
                z = z_low + v * (z_high - z_low)
                y = side * (.012 + .976 * u + .13 * math.sin(v * math.pi) * u**1.8)
                relief = math.sin(v * math.pi)**.68
                ribbing = .014 * math.cos(math.tau * (13 * u + .39 * math.sin(v * 4 + u * 4) + .22 * math.sin(11 * u)))
                x = .86 - .74 * u**2.6 - .24 * v + relief * (.185 + ribbing)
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
        ((.469, 1.145), (.489, 1.175), (.533, 1.186), (.578, 1.17), (.621, 1.12),
         (.718, .999), (.815, .873), (.906, .722), (.967, .528), (1.002, .31), (1.021, .065)),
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
                           (-.19, -.29, shoulder), (.135, 0, shoulder), (-.19, .29, shoulder), (-.31, 0, shoulder),
                           (-.38, .02, length)],
                    [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                     (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8)], ray)


def statue(model: Model, z: float) -> None:
    m = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.radians(27), 4, "Z") @ Matrix.Diagonal((3.33, 3.33, 2.635, 1))
    jade = "liberty-copper"
    profile = (
        (.20, 2.2, 2.45, -.17, .14), (.77, 2.31, 2.52, -.19, .04), (2.3, 2.28, 2.48, -.17, -.09),
        (4.65, 2.18, 2.36, -.12, -.24), (7.1, 2.1, 2.17, -.03, -.29), (9.4, 1.89, 2.11, .15, -.23),
        (11.6, 1.73, 1.97, .18, -.03), (13.4, 1.49, 1.85, .11, .18), (15.2, 1.4, 1.86, .01, .24),
        (17.1, 1.6, 2.06, .02, .13), (18.4, 1.42, 2.25, -.12, -.15), (19.1, 1.16, 1.93, -.28, -.28),
        (19.62, .74, .93, -.30, -.35), (20.83, .53, .6, -.31, -.32),
    )
    # The stance opens over the forward foot, with a diagonal sweep from shoulder to hip.
    rings = []
    skirt = ((-2.91, .24, .17), (-2.24, .26, .16), (-1.58, .19, .17), (-.98, .27, .14),
             (-.59, .16, .10), (-.25, .31, .14), (.30, .36, .16), (.84, .28, .14),
             (1.28, .18, .12), (1.79, .30, .19), (2.35, .21, .15), (2.77, .18, .16))
    mantle = ((8.45, .115, .36, .9), (10.7, .22, .43, .05), (12.4, .11, .26, -.7),
              (13.45, .185, .40, .01), (15.82, .23, .46, -.6), (17.22, .09, .31, .6))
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
                folds *= min(1., max(.12, (16.3 - h) / 13))
                diagonal = h - 2.88 * math.sin(t) - .6 * math.cos(2 * t)
                mantle_weight = (.38 + .62 * max(0., math.cos(t))) * min(1., max(0., (20.1 - h) / 2))
                for level, depth, width, sweep in mantle:
                    offset = diagonal - level + .66 * math.sin(2 * t + sweep) + sweep * .54 * math.sin(t)
                    gather = (.42 + .58 * math.exp(-(math.remainder(t - sweep, math.tau) / 1.34)**2))
                    folds += mantle_weight * gather * depth * (math.exp(-(offset / width)**2)
                                                              - .38 * math.exp(-((offset + width) / (width * .84))**2))
                shoulder = 18.98 + .27 * math.sin(t) - .81 * math.cos(t) + .23 * math.cos(2 * t)
                folds += .10 * math.exp(-((h - shoulder) / .19)**2) + .067 * math.exp(-((h - shoulder + .44) / .19)**2)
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
        ((.89, 3.29, 15.46), .62, .55), ((1.54, 3.26, 15.29), .49, .44),
        ((2.04, 3.2, 15.46), .381, .358), ((2.28, 3.14, 15.64), .329, .321),
    ], m, drapery=.085, part="liberty-garment")
    sphere(model, jade, (2.31, 3.15, 15.79), (.31, .398, .289), m)
    tablet = m @ Matrix.Translation((1.38, 2.23, 17.76)) @ Matrix.Rotation(-.21, 4, "Y") @ Matrix.Rotation(.31, 4, "X")
    book = tablet @ Matrix.Rotation(-math.pi/2, 4, "Y")
    model.prism(jade, [(-2.02, -1.02), (1.62, -1.02), (1.72, -.77), (2.05, -.66),
                      (2.05, .66), (1.72, .77), (1.62, 1.02), (-2.02, 1.02)],
                -.22, .22, book)
    model.box("liberty-trim", (.208, -.86, -1.87), (.244, .86, 1.55), tablet)
    for k in range(4):
        y = 2.85 + .155 * k
        reach = .16*math.sin((k+.5)*math.pi/4)
        sculpted_tube(model,jade,[((2.31,y,15.65),.1,.104),((2.48+reach,y,15.89),.092,.098),
                                  ((2.43+reach,y,16.15+reach),.072,.073)],m)
    sphere(model, jade, (2.4, 3.52, 15.95), (.19, .126, .243), m)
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
               (30.67, .23, -.095, .205), (30.96, .26, -.27, .12), (31.25, .235, -.43, .012))
    for low, high in pairwise(profile):
        for j in range(6):
            h, x, y, r = (a + (b - a) * j / 6 for a, b in zip(low, high, strict=True))
            ring = []
            for k in range(80):
                t = k * math.tau / 80
                radius = r * (1 + .13 * math.sin(5 * t + h * 1.85) + .095 * math.cos(3 * t - h * .7))
                ring.append((x + radius * math.cos(t), y + radius * math.sin(t), h))
            flame.append(ring)
    model.loft(gilt, flame, wrist)
    sculpted_tube(model, gilt, [((-.29, -.26, 28.77), .281, .252), ((-.45, -.32, 29.08), .225, .188),
                                ((-.57, -.29, 29.56), .16, .123), ((-.55, -.26, 29.93), .088, .075),
                                ((-.42, -.22, 30.17), .018, .02)], wrist)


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


def pisa(model: Model) -> None:
    material("pisa-vein", "#cecab9", rough=.58, vary=.19, bands=.62, grain=.82)
    material("pisa-bell", "#685949", rough=.42, metal=.58, vary=.24)
    weather_surface("pisa-vein", "#969382", .77, .43, .07)
    plinth(model, 23, "paving")
    for i in range(64):
        angle = math.tau*i/64
        turn = Matrix.Rotation(angle,4,"Z")
        model.prism("slate", [(10.69,-.532),(11.21,-.559),(11.21,.559),(10.69,.532)],
                    TOP-.1,TOP+.092,turn)
        model.prism("coping" if i%7 else "pisa-vein", [(11.25,-.549),(13.37,-.647),(13.37,.647),(11.25,.549)],
                    TOP,TOP+.153,turn)
    approach = [(13.03,-2.7),(17.2,-3.36),(22.65,-4.17),(22.65,3.23),(17.2,2.88),(13.03,2.55)]
    model.prism("path",approach,TOP-.062,TOP+.11)
    for x,y in ((-16,-16),(-11,-17),(-6,-18),(-14,16),(-8,17),(15,17),(18,15)):
        cypress(model,x,y)
    for y in (-18.7,18.7):
        for x in (-17,-13,-9,-5,9,13,17):
            flowering_hedge(model,x,y,1.03)
    model.frustum("pisa-vein",(0,0),TOP-.1,TOP+.14,10.42,10.42,64)
    model.frustum("marble",(0,0),TOP+.14,TOP+.54,10.12,10.12,64)
    model.frustum("marble",(0,0),TOP+.54,TOP+.89,9.33,9.33,64)
    for i in range(13):
        angle = (i-6)*.036+.1
        turn = Matrix.Rotation(angle,4,"Z")
        model.box("pisa-vein", (9.4,-.184,TOP+.55), (10.43,.184,TOP+.64),turn)
    radius = 7.4
    lean = Matrix.Translation((0, 0, TOP + 0.9)) @ Quaternion(Vector((1, 1, 0)).normalized(), math.radians(-23)).to_matrix().to_4x4() @ Matrix.Diagonal((1.37, 1.37, .86, 1))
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
                for course in range(5):
                    model.box("pisa-vein", (6.99, -.72, floor+.49+course*.56),
                              (7.07, .72, floor+.6+course*.56), turn)
            for k in range(9):
                a, c = math.pi*(k+.035)/9, math.pi*(k+.965)/9
                points = []
                for r, angle in ((opening/2, c), (opening/2, a), (opening/2+.19, a), (opening/2+.19, c)):
                    y = r*math.cos(angle)
                    points.append((math.sqrt(radius**2-y*y)+.04, y, spring+r*math.sin(angle)))
                material_name = "pisa-vein" if k in (1, 3, 5, 7) else "marble"
                model.solid(material_name, points, [(0, 1, 2, 3)], turn, part="voussoirs-"+material_name)
            capital = turn @ Matrix.Rotation(math.pi / bays, 4, "Z")
            model.frustum("marble", (radius-.18, 0), floor, spring, .33, .29, 24, capital)
            model.frustum("marble", (radius-.18, 0), floor, floor+.35, .49, .34, 24, capital)
            model.frustum("marble", (radius-.18, 0), spring-.26, spring+.12, .34, .56, 24, capital)
            model.frustum("pisa-vein", (radius-.18, 0), floor+.33, floor+.4, .365, .355, 16, capital)
            model.frustum("pisa-vein", (radius-.18, 0), spring-.34, spring-.25, .36, .35, 16, capital)
        model.frustum("slate", (0, 0), z1 - .58, z1 - .45, radius + .09, radius + .09, 60, lean)
        model.frustum("marbleshade", (0, 0), z1 - .3, z1 - .23, radius + .38, radius + .38, 60, lean)
        for b in range(bays):
            turn = lean @ Matrix.Rotation(b * math.tau / bays + .1, 4, "Z")
            model.box("marble", (radius-.18, -.17, spring+.42), (radius+.18, .17, spring+.84), turn)
    belfry = 10.4 + 6 * 6.15
    model.frustum("marbleshade", (0, 0), belfry-.03, belfry+.27, 3.9, 3.9, 48, lean)
    for b, radius_bell in enumerate((1.16, 1.01, .92, .81, .72, .62, .61)):
        turn = lean @ Matrix.Rotation(b*math.tau/7, 4, "Z")
        model.beam("bronze", (2.33, -1.2, belfry+4.78), (2.33, 1.2, belfry+4.78), .17, turn)
        for z0, z1, r0, r1 in ((2.02,2.25,1,.88), (2.25,2.63,.88,.68), (2.63,3.59,.68,.48), (3.59,3.95,.48,.22)):
            model.frustum("pisa-bell", (2.33, 0), belfry+z0, belfry+z1, radius_bell*r0, radius_bell*r1, 16, turn)
        model.beam("bronze", (2.33, 0, belfry+3.95), (2.33, 0, belfry+4.8), .18, turn)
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


def sphinx(model: Model) -> None:
    material("sphinx-limestone", "#caa878", rough=.82, vary=.23, grain=.81, bands=.57)
    material("sphinx-bedding", "#a48158", rough=.85, vary=.28, grain=1.08, bands=.65)
    weather_surface("sphinx-limestone", "#a47c53", .75, .51, .19)
    weather_surface("sphinx-bedding", "#80624a", 1.04, .35, .15)
    plinth(model, 23, "sand")
    material("date-trunk", "#856343", rough=.76, vary=.55, grain=8)
    material("date-frond", "#659035", rough=.65, vary=.48, grain=2.7)
    for x, y, size, angle in ((-12.6, -16, 5.6, .3), (-5.9, -17.6, 4.7, 1.2),
                              (5.6, 16.1, 5.3, .8), (12.2, 15.5, 4.8, 1.4)):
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
    for left, right in pairwise(body):
        for j in range(6):
            x, w, h, z = (a+(b-a)*j/6 for a,b in zip(left,right,strict=True))
            ring = []
            for k in range(80):
                a = k*math.tau/80
                v = max(-.88, math.sin(a))
                elevation = z+v*h
                layer = .054*math.sin(elevation*4.65+.19*math.cos(x*.63)) + .029*math.sin(elevation*7.8-x*.49)
                texture = .022*math.sin(x*2.8+a*9)+.021*math.cos(a*16-x)
                y = w*math.copysign(abs(math.cos(a))**.79, math.cos(a))*(1+layer+texture)
                ring.append((x,y,max(.36,elevation)))
            rings.append(ring)
    model.loft("sphinx-limestone", rings, m)
    for side in (-1, 1):
        # Lower patchwork follows the flank and the forward reach of each paw.
        for j in range(18):
            x = -17+j*1.31
            y = side*(4.31+.37*math.cos(j*.41))
            for layer in range(3):
                mat = "courses" if layer != 1 and rng.random() < .78 else "sphinx-bedding"
                dressed_stone(model, mat, (x,y-.51,layer*.46+.48),
                              (x+1.24,y+.51,(layer+1)*.46+.46), m, chips)
        y = side*2.8
        foreleg = ((3.3,2.1,.8,3.8),(5.6,2.08,.5,3.28),(8.5,1.78,.38,2.73),(11.7,1.54,.35,2.45),
                   (14.8,1.43,.35,2.16),(16.97,1.56,.31,2.08),(18.76,1.77,.27,1.89),(19.59,1.41,.26,1.3))
        model.loft("sphinx-limestone", [[(x,y+w*math.cos(a),z0+(z1-z0)*(.5+.5*math.sin(a)))
                                        for a in (j*math.tau/48 for j in range(48))]
                                       for x,w,z0,z1 in foreleg], m)
        for toe in range(4):
            offset = -.99+toe*.66
            sphere(model, "sphinx-limestone", (19.24+.17*math.sin(toe+.3), y+offset, .93), (.96, .381, .657), m)
            if toe:
                model.beam("sphinx-bedding", (19.53, y+offset-.35, .63), (19.17, y+offset-.35, 1.36), .08, m)
        for j in range(12):
            x = 5.6+j*1.12
            edge = y+side*(1.58+.19*math.sin(j*.49))
            dressed_stone(model, rng.choice(("courses","sphinx-limestone","sphinx-limestone")),
                          (x,edge-.42,.43), (x+1.09,edge+.35,1.09+.18*math.sin(j*.76)),m,chips)
    # The nemes covers the back of the skull and fans onto the shoulders.
    head = m @ Matrix.Translation((5.04, 0, 1.44)) @ Matrix.Rotation(-.34, 4, "Z") @ Matrix.Diagonal((1.02, 1.16, .89, 1))
    headcloth = ((5.9,.83,2.03,2.64),(6.6,.62,2.06,3.44),(8.25,.45,2.18,3.32),(10.03,.29,2.57,2.98),
                 (12.0,.11,2.79,2.93),(14.33,.03,2.92,3.05),(15.81,-.19,2.71,2.86),
                 (16.9,-.33,2.34,2.36),(17.24,-.39,1.56,1.75),(17.43,-.39,.86,1.0))
    model.loft("headdress", [[(cx+rx*math.cos(a)*(1-.1*math.sin(a)), ry*math.sin(a),
                               h+.07*math.sin(9*a+h)) for a in (j*math.tau/64 for j in range(64))]
                             for h,cx,rx,ry in headcloth], head)
    for side in (-1,1):
        lapel = ((6.1,.96,3.04,.79,.59),(6.59,1.06,3.1,.92,.72),(8.1,1.12,3.06,.93,.79),
                 (10.04,1.12,2.84,1.05,.81),(12.29,.98,2.6,1.34,.76),(13.68,.95,2.49,1.55,.7),
                 (14.64,.84,2.03,1.51,.54),(15.2,.66,1.87,1.28,.38))
        pleats = []
        for lo,hi in pairwise(lapel):
            for j in range(9):
                h,x,y,depth,width = (a+(b-a)*j/9 for a,b in zip(lo,hi,strict=True))
                ring = []
                for k in range(48):
                    angle = k*math.tau/48
                    along = side*y+width*math.sin(angle)
                    ridge = .12*math.sin(h*8.6+along*.56)+.041*math.sin(h*17.2)
                    ring.append((x+(depth+ridge)*math.cos(angle),along,h))
                pleats.append(ring)
        model.loft("headdress",pleats,head)
    rings = []
    face = ((8.0,1.75,1.05,1.09),(9.42,1.95,1.5,1.51),(10.12,2.18,1.68,1.84),
            (11.26,2.08,1.68,2.08),(12.27,1.88,1.94,2.36),(13.3,1.69,1.98,2.36),
            (14.58,1.73,1.84,2.24),(15.3,1.7,1.53,1.89))
    for lo, hi in pairwise(face):
        for j in range(8):
            h,x,rx,ry = (a+(b-a)*j/8 for a,b in zip(lo,hi,strict=True))
            ring = []
            for k in range(112):
                t = k*math.tau/112-math.pi
                y = ry*math.sin(t)
                front = max(0, math.cos(t))**2
                mouth = -.19*math.exp(-((h-11.09)/.11)**2-(y/.98)**4)
                lips = .13*math.exp(-((h-10.94)/.19)**2-(y/1.09)**4)
                nose = .27*math.exp(-((h-12.8)/.65)**2-(y/.55)**4)-.16*math.exp(-((h-12.43)/.29)**2-(y/.49)**2)
                socket_depth = -.19*math.exp(-((h-13.42)/.19)**2-((abs(y)-1.03)/.65)**4)
                texture = .036*math.cos(h*12+t*7)+.069*math.cos(h*4.47+math.sin(t*9))
                ring.append((x+(rx+texture)*math.cos(t)+front*(mouth+lips+nose+socket_depth),y,h))
            rings.append(ring)
    model.loft("face", rings, head)
    for side in (-1,1):
        sphere(model, "face", (1.54,side*2.25,12.29), (.51,.37,.84), head)
        sculpted_tube(model, "face", [((3.71,side*.36,13.63),.132,.16),((3.57,side*.85,13.74),.129,.158),
                                     ((3.38,side*1.39,13.76),.14,.153),((3.14,side*1.77,13.67),.101,.108)], head)
        sculpted_tube(model, "face", [((3.39,side*.38,13.37),.105,.09),((3.47,side*.86,13.33),.099,.095),
                                     ((3.21,side*1.45,13.31),.088,.083)], head)
        model.beam("sphinx-bedding", (3.74,side*.15,12.72), (3.63,side*.45,12.22), .105, head)
        sphere(model, "sphinx-bedding", (3.45,side*.92,13.43), (.118,.359,.064),head)
    band = [(2.84+.87*math.cos(a), 2.4*math.sin(a), 15.12+.22*math.cos(a))
            for a in (j*math.pi/30-math.pi/2 for j in range(31))]
    for a,b in pairwise(band):
        model.beam("face", a, b, .18, head)
    model.box("stele", (14.6,-1.03,0), (15.23,1.03,3.47), m)
    sphere(model, "stele", (14.92,0,3.44), (.32,1.03,.93), m)
    # An inset sun disc and bands of relief on the stela between the paws.
    sphere(model, "sphinx-bedding", (15.24, 0, 3.32), (.11, .42, .42), m)
    for j in range(6):
        for glyph in range(7):
            y = -.7+glyph*.23
            level = .65+j*.36
            model.beam("sphinx-bedding", (15.27,y,level), (15.28,y+.072,level+.19), .059, m)
            if (j+glyph) % 3 == 0:
                model.beam("sphinx-bedding", (15.27,y-.05,level+.11), (15.28,y+.13,level+.11), .054, m)
    for side in (-1, 1):
        for j in range(11):
            x = -16 + j * 2.38
            y = side * (5.80 + .16 * math.sin(j))
            dressed_stone(model, "sphinx-limestone", (x,y-.74,-.22),
                          (x+rng.uniform(1.48,2.31),y+.56,rng.uniform(.11,.35)), m, rng)
    model.finish({"courses": .1, "limestone": .25, "headdress": .2, "face": .16, "bedrock": .19,
                  "sphinx-limestone": .14, "sphinx-bedding": .09})


def pyramid(model: Model) -> None:
    material("maya-limestone", "#c6bea7", rough=.79, vary=.25, grain=1.23, blocks=.48)
    material("maya-mortar", "#9d936f", rough=.88, vary=.24, grain=1.64)
    weather_surface("maya-limestone", "#9b906a", .77, .45, .091)
    weather_surface("maya-mortar", "#7f7658", .94, .42, .071)
    plinth(model, 23, "lawn")
    rng = random.Random(125)
    half, rise, storeys = 19.05, 2.08, 9
    for tier in range(storeys):
        width = half - tier * 1.53
        level = TOP + rise * tier
        model.taper("maya-mortar", (-width+.29, -width+.29, level-.06),
                    (width-.29, width-.29, level+rise), (.97, .97))
        for face in range(4):
            turn = Matrix.Rotation(math.pi / 2 * face, 4, "Z")
            for u,v in ((-width, -3.2), (3.2, width)):
                model.beam("maya-limestone", (width-.15,u,level+rise-.33),
                           (width-.15,v,level+rise-.33), .30, turn, depth=.52)
                count = max(2, round((v-u)/1.3))
                for course in range(3):
                    z = level + .53 * course
                    for j in range(count):
                        y = u + (v-u) / count * j
                        end = u + (v-u) / count * (j+1) - .024
                        edge = width - course*.14 + rng.uniform(-.071, .079)
                        dressed_stone(model, "maya-limestone" if j%7 else "maya-mortar",
                                      (edge-.52,y,z), (edge,end,z+.51), turn, rng)
    temple = TOP + rise * storeys
    # Four staircases meet the summit shrine. The north pair ends in serpent heads.
    for face in range(4):
        turn = Matrix.Rotation(math.pi / 2 * face, 4, "Z")
        for step in range(51):
            z = TOP + step * (temple-TOP)/51
            edge = 21.21 - step*.312
            model.box("maya-limestone", (edge-.74,-2.08,z-.13),
                      (edge,2.08,z+(temple-TOP)/51+.017), turn)
        for side in (-1,1):
            model.beam("maya-mortar", (21.1,side*2.64,TOP+.31),
                       (5.08,side*2.64,temple+.05), .87, turn, depth=1.31)
            model.beam("maya-limestone", (21.0,side*2.64,TOP+.79),
                       (5.08,side*2.64,temple+.82), .51, turn, depth=1.03)
            if face == 0:
                y = side*2.64
                dressed_stone(model, "maya-limestone", (20.98,y-.63,TOP-.01), (22.35,y+.64,TOP+.91), turn, rng)
                model.taper("maya-limestone", (21.07,y-.54,TOP+.61), (22.02,y+.55,TOP+1.45), (.78, .79), turn)
                for dy in (-.55, .55):
                    sphere(model, "maya-mortar", (21.69,y+dy,TOP+1.01), (.19,.09,.13), turn)
    model.box("maya-limestone", (-5.44,-5.44,temple-.10), (5.44,5.44,temple+.37))
    model.box("shadow", (-3.39,-3.39,temple+.39), (3.39,3.39,temple+3.89))
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2,4,"Z")
        for lo,hi in ((-4.96,-1.48),(1.48,4.96)):
            dressed_stone(model, "maya-limestone", (3.76,lo,temple+.36), (5.01,hi,temple+4.07), turn, rng)
        for side in (-1,1):
            y = side*1.51
            model.frustum("maya-limestone", (4.72,y), temple+.31, temple+3.93, .25, .22, 12, turn)
            model.box("maya-mortar",(4.85,y-.36,temple+4.28),(5.18,y+.36,temple+4.87),turn)
        model.beam("maya-limestone", (4.98,-5.04,temple+3.99), (4.98,5.04,temple+3.99), .40, turn, depth=.47)
    for h, span in ((4.0,5.28),(4.47,5.47),(5.06,5.31),(5.41,4.97)):
        model.box("maya-limestone", (-span,-span,temple+h), (span,span,temple+h+.34))
    for i in range(65):
        x,y = rng.uniform(-22,22), rng.uniform(-22,22)
        if max(abs(x),abs(y)) > 19.62 and min(abs(x),abs(y)) > 3.6:
            model.frustum("maya-mortar",(x,y),TOP-.04,TOP+.21,rng.uniform(.11,.28),.07,7,smooth=False)
    model.finish({"maya-limestone": .076, "maya-mortar": .069})


def gate(model: Model) -> None:
    plinth(model, 23, "paving")
    for side in (-1,1):
        for i in range(5):
            flowering_hedge(model,9.7+2.64*i,side*20.13,1.13)
        for x in (10.1,19):
            lantern(model,x,side*16.2,TOP)
        model.box("pavers",(-22,side*16.25-.87,TOP),(22,side*16.25+.87,TOP+.07))
        model.box("slate",(-22,side*15.35-.09,TOP),(22,side*15.35+.09,TOP+.095))
    for x in (-16,-8,7,14,21):
        model.box("plaza",(x-.11,-16.3,TOP),(x+.11,16.3,TOP+.072))
    for i,y in enumerate((-13.4,-8.15,-2.95,2.95,8.15,13.4)):
        for j in range(19):
            x = -18.5+j*2.11
            model.box("pavers" if (i+j*4)%13 else "slate",(x,y-.165,TOP),(x+1.96,y+.165,TOP+.066))
    lift = 1.25
    model.box("sandstone", (-4.6, -18.6, TOP - 0.1), (4.6, 18.6, TOP + 0.6))
    model.box("sandstone", (-4.2, -18.2, TOP + 0.6), (4.2, 18.2, TOP + 1.1))
    foot = TOP + 1.1
    capital = foot + 8.1 * lift
    for y in (-13.4, -8.15, -2.95, 2.95, 8.15, 13.4):
        model.box("sandstone",(-2.23,y-.36,foot),(2.23,y+.36,capital))
        for x in (-2.75,2.75):
            rings = []
            for height,radius in ((foot,.87),(foot+3.1,.865),(foot+6.2,.799),(capital-.55,.73)):
                ring = []
                for i in range(80):
                    angle = i*math.tau/80
                    flute = radius*(1-.091*math.cos(angle*20))
                    ring.append((x+flute*math.cos(angle),y+flute*math.sin(angle),height))
                rings.append(ring)
            model.loft("column",rings)
            model.frustum("sandstone", (x, y), foot, foot + .48, 1.12, .9, 24)
            model.frustum("frieze", (x, y), capital - .8, capital - .55, .85, .85, 24)
            model.frustum("sandstone", (x, y), capital - 0.55, capital - 0.25, 0.8, 1.05, 24)
            model.box("sandstone", (x - 1.1, y - 1.1, capital - 0.25), (x + 1.1, y + 1.1, capital))
    z = capital
    model.box("sandstone", (-3.9, -15.0, z), (3.9, 15.0, z + 1.2))
    model.box("frieze", (-3.8, -14.9, z + 1.2), (3.8, 14.9, z + 2.4))
    for face in (0, math.pi):
        turn = Matrix.Rotation(face, 4, "Z")
        for k in range(-12, 13):
            y = k*1.19
            model.box("sandstone", (3.78, y-.22, z+1.24), (3.96, y+.22, z+2.42), turn)
            for flute in (-.13, 0, .13):
                model.box("column", (3.94, y+flute-.022, z+1.28), (4.02, y+flute+.022, z+2.35), turn)
            if k < 12:
                boss = turn @ Matrix.Translation((3.79, y+.595, z+1.79)) @ Matrix.Rotation(math.pi/2, 4, "Y")
                model.frustum("column", (0, 0), 0, .14, .24, .17, 10, boss)
    model.box("sandstone", (-4.3, -15.4, z + 2.4), (4.3, 15.4, z + 3.0))
    for k in range(-29, 30):
        model.box("frieze", (3.82, k*.5-.135, z+2.16), (4.16, k*.5+.135, z+2.45))
        model.box("column", (4.19, k*.5-.1, z+2.56), (4.36, k*.5+.1, z+2.75))
    z += 3.0
    model.box("sandstone", (-3.4, -13.0, z), (3.4, 13.0, z + 1.7))
    for face in (0, math.pi):
        turn = Matrix.Rotation(face, 4, "Z")
        model.box("frieze", (3.38, -10.5, z+.28), (3.5, 10.5, z+1.44), turn)
        for j in range(-10, 11):
            lean = .18*math.sin(j*2.4)
            model.solid("column", [(3.59, j-.26, z+.33), (3.59, j+.15, z+.37),
                                   (3.63, j+lean+.17, z+1.05), (3.63, j+lean-.13, z+1.06)],
                        [(0, 1, 2, 3)], turn)
            head = turn @ Matrix.Translation((3.49, j+lean, z+1.17)) @ Matrix.Rotation(math.pi/2, 4, "Y")
            model.frustum("column", (0, 0), 0, .16, .14, .11, 10, head)
            model.beam("column", (3.59, j+lean, z+.96), (3.57, j+.35, z+.77), .12, turn)
            model.beam("column", (3.59, j+lean-.07, z+.91), (3.57, j-.32, z+.67), .11, turn)
            model.beam("sandstone", (3.63, j+.08, z+.94), (3.63, j-.13, z+.36), .06, turn)
    model.box("sandstone", (-3.7, -13.3, z + 1.7), (3.7, 13.3, z + 2.05))
    model.taper("sandstone", (-2.9, -7.0, z + 2.05), (2.9, 7.0, z + 3.2), (0.82, 0.62))
    model.box("copperdark", (-2.4, -4.4, z + 3.2), (2.4, 4.4, z + 3.52))
    quadriga(model, Matrix.Translation((.41, 0, z+3.52)) @ Matrix.Scale(1.46,4))
    # Low colonnades link the gate to both guardhouses.
    for side in (-1,1):
        wing0,wing1 = sorted((side*13.86,side*20.22))
        model.box("sandstone",(-4.09,wing0,TOP),(2.01,wing1,TOP+.47))
        model.box("frieze",(-3.7,wing0,TOP+4.54),(2.03,wing1,TOP+5.09))
        model.box("sandstone",(-3.93,wing0,TOP+5.09),(2.22,wing1,TOP+5.34))
        for y in (14.27,15.97,17.67,19.37):
            for x in (-3.37,1.72):
                model.frustum("column",(x,side*y),TOP+.43,TOP+4.53,.38,.31,24)
                model.box("frieze",(x-.45,side*y-.45,TOP+4.39),(x+.45,side*y+.45,TOP+4.57))

        y0, y1 = sorted((side * 18.6, side * 21.6))
        model.box("sandstone", (-6.0, y0, TOP), (5.0, y1, TOP + 6.6))
        model.box("sandstone", (-6.3, y0 - 0.3, TOP + 6.6), (5.3, y1 + 0.3, TOP + 7.2))
        model.solid("copperdark", [(-6.3, y0 - 0.3, TOP + 7.2), (5.3, y0 - 0.3, TOP + 7.2), (5.3, y1 + 0.3, TOP + 7.2),
                                  (-6.3, y1 + 0.3, TOP + 7.2), (-6.3, (y0 + y1) / 2, TOP + 8.6), (5.3, (y0 + y1) / 2, TOP + 8.6)],
                    [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)])
        for j in range(19):
            x = -6.16+j*.62
            for y in (y0-.29, y1+.29):
                model.beam("copper", (x, y, TOP+7.24), (x, (y0+y1)/2, TOP+8.63), .072)
        for x in (-4.7, -2.6, -.5, 1.6, 3.7):
            model.box("recess", (x - .64, y0 - .05, TOP + 1.1), (x + .64, y1 + .05, TOP + 5.7))
            model.box("column", (x - .78, y0 - .14, TOP + 5.7), (x + .78, y1 + .14, TOP + 6))
        model.box("frieze", (5.0, y0 + 0.5, TOP + 0.4), (5.05, y1 - 0.5, TOP + 6.0))
        for y in (y0 + 0.6, (y0 + y1) / 2, y1 - 0.6):
            model.frustum("column", (5.6, y), TOP, TOP + 6.6, 0.45, 0.4, 16)
        model.box("sandstone", (5.0, y0 - 0.2, TOP + 6.3), (6.2, y1 + 0.2, TOP + 6.8))
    model.finish({"sandstone": 0.08, "frieze": 0.05, "column": .032, "copper": .05})


def quadriga(model: Model, m: Matrix) -> None:
    model.box("copper", (-2.6, -2.9, 0), (1.6, 2.9, 0.35), m)
    horses = []
    for y in (-2.1, -0.7, 0.7, 2.1):
        horses += [((0.5, y, 1.55), (1.15, 0.36, 0.52), None),
                   ((1.55, y, 2.35), (0.42, 0.3, 0.75), Quaternion((0, 1, 0), math.radians(-35))),
                   ((2.0, y, 2.85), (0.48, 0.22, 0.25), None)]
        for side in (-1,1):
            for front in (-1,1):
                reach = (.43 if front > 0 else -.37)*side
                start_x = .48+front*.79
                start_y = y+side*.147
                sculpted_tube(model,"copper", [((start_x,start_y,1.47),.184,.151),
                                             ((start_x+reach*.39,start_y+side*.12,.89),.111,.113),
                                             ((start_x+reach,start_y+side*.14,.43),.079,.078),
                                             ((start_x+reach+.09,start_y+side*.15,.29),.105,.124)],m)
        model.beam("copperdark", (1.92, y, 2.9), (-1.5, y * .2, 2.3), .065, m)
        model.beam("copper", (-.5, y, 1.7), (-1.12, y, .48), .19, m)
        for side in (-1, 1):
            model.frustum("copper", (1.79, y + side * .13), 2.98, 3.36, .096, .01, 6, m)
            model.beam("copperdark", (2.28, y+side*.16, 2.79), (1.79, y+side*.22, 2.93), .095, m)
            model.beam("copperdark", (1.67, y+side*.27, 2.69), (.63, y+side*.32, 1.64), .095, m)
        model.beam("copperdark", (1.4, y, 2.79), (.96, y, 2.08), .24, m)
    model.beam("copperdark", (-1.9, 0, .61), (1.6, 0, .81), .16, m)
    model.beam("copperdark", (1.23, -2.55, 1.71), (1.23, 2.55, 1.71), .12, m)
    blob("horses", "copper", horses, m, 0.06)
    for side in (-1, 1):
        wheel = m @ Matrix.Translation((-1.69, side * 1.08, 1.16)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        for i in range(16):
            local = wheel @ Matrix.Rotation(math.tau * i / 16, 4, "Z")
            model.beam("copperdark", (.76, -.16, 0), (.76, .16, 0), .11, local)
            if i % 2 == 0:
                model.beam("copper", (0, 0, 0), (.76, 0, 0), .08, local)
    model.box("copper", (-2.4, -0.9, 0.35), (-1.0, 0.9, 1.6), m)
    model.frustum("copper", (-1.8, 0), 0.35, 3.2, 0.55, 0.3, 12, m)
    sphere(model, "copper", (-1.8, 0, 3.45), (0.3, 0.3, 0.33), m)
    model.beam("copper", (-1.6, 0.5, 2.6), (-1.2, 0.6, 5.0), 0.16, m)
    wreath = m @ Matrix.Translation((-1.2, .6, 5.12)) @ Matrix.Rotation(math.pi/2, 4, "Y")
    for k in range(16):
        a, b = k*math.tau/16, (k+1)*math.tau/16
        model.beam("copper", (.4*math.cos(a), .4*math.sin(a), 0), (.4*math.cos(b), .4*math.sin(b), 0), .09, wreath)
    model.beam("copperdark", (-1.2, .6, 4.82), (-1.2, .6, 5.39), .1, m)
    model.beam("copperdark", (-1.2, .39, 5.08), (-1.2, .81, 5.08), .1, m)
    for side in (-1, 1):
        for j in range(7):
            y = side*(.57+j*.117)
            model.solid("copper", [(-1.87, side*.29, 2.81), (-2.14, y, 3.17+j*.089),
                                   (-2.61, y+side*.14, 3.42+j*.082), (-2.38, y, 3.04+j*.088)],
                        [(0, 1, 2), (0, 2, 3)], m)


def big_ben(model: Model) -> None:
    material("clock-blue", "#254361", rough=.47, metal=.36, vary=.19)
    material("shield-red", "#a53029", rough=.52)
    material("tower-stone", "#d2bc97", rough=.73, vary=.25, blocks=.6)
    weather_surface("tower-stone", "#9b8362", .57, .32, .11)
    plinth(model, 11, "lawn")
    model.box("plaza",(-10.35,-3.77,TOP),(10.45,3.77,TOP+.06))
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
    z += 2.0
    shaft_top = TOP + 30.5
    model.box("tower-stone", (-half, -half, z), (half, half, shaft_top))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-2.0, 0, 2.0):
            model.box("glass", (half - 0.05, y - 0.32, z + 2.5), (half + 0.04, y + 0.32, shaft_top - 1.2), turn)
            for side in (-1, 1):
                model.beam("limestone", (half + .13, y + side * .48, z + 1.9),
                           (half + .13, y + side * .48, shaft_top), .22, turn)
            model.beam("tower-stone", (half+.14, y, z+2.4), (half+.14, y, shaft_top-1.3), .09, turn)
        for zz in [z + 2.0 + 4.2 * k for k in range(7)]:
            model.box("limestone", (half - 0.1, -half, zz), (half + 0.12, half, zz + 0.35), turn)
            for y in (-2.0, 0, 2.0):
                for side in (-1, 1):
                    model.beam("limestone", (half+.15, y+side*.38, zz-.53),
                               (half+.15, y, zz-.09), .11, turn)
        for y in (-3.48, 3.48):
            for level in range(6):
                base = z + 4.1*level + 2.45
                model.box("recess", (half-.01, y-.15, base), (half+.21, y+.15, base+2.67), turn)
                model.beam("tower-stone", (half+.23, y-.2, base+2.67), (half+.23, y, base+2.94), .13, turn)
                model.beam("tower-stone", (half+.23, y+.2, base+2.67), (half+.23, y, base+2.94), .13, turn)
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
        model.box("clock-blue", (clock - .1, -4.75, z + .8), (clock + .015, 4.75, z + 10.2), turn)
        for side in (-1, 1):
            for i in range(6):
                y = side * 4.48
                model.box("gold", (clock, y - .14, z + 1.44 + i * 1.48),
                          (clock + .23, y + .14, z + 2.2 + i * 1.48), turn)
        model.box("gold", (clock - 0.05, -4.2, z + 1.1), (clock + 0.08, 4.2, z + 9.8), turn)
        model.box("clock-blue", (clock, -4.0, z + 1.3), (clock + 0.1, 4.0, z + 9.6), turn)
        dial = turn @ Matrix.Translation((clock + 0.1, 0, centre)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        model.frustum("gold", (0, 0), 0, 0.12, 3.6, 3.6, 40, dial)
        model.frustum("dial", (0, 0), 0.12, 0.2, 3.2, 3.2, 40, dial)
        model.frustum("gold", (0, 0), .3, .39, .26, .26, 16, dial)
        for u in (-3.19, 3.19):
            for v in (-3.19, 3.19):
                for k in range(4):
                    a = k * math.pi / 2
                    sphere(model, "gold", (u+.32*math.cos(a), v+.32*math.sin(a), .11),
                           (.22, .22, .1), dial)
        for k in range(60):
            tick = dial @ Matrix.Rotation(k * math.tau / 60, 4, "Z")
            model.box("hands", (2.99, -.043, .2), (3.16, .043, .24), tick)
        strokes = {"I": (((-.25, 0), (.25, 0)),), "V": (((.25, -.11), (-.25, 0)), ((-.25, 0), (.25, .11))),
                   "X": (((-.25, -.1), (.25, .1)), ((.25, -.1), (-.25, .1)))}
        for k, number in enumerate(("XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
            marker = dial @ Matrix.Rotation(math.pi - k*math.tau/12, 4, "Z") @ Matrix.Translation((2.68, 0, .229))
            for j, letter in enumerate(number):
                offset = (j - (len(number)-1)*.5)*.2
                for (x0, y0), (x1, y1) in strokes[letter]:
                    model.beam("clock-blue", (x0, offset-y0, 0), (x1, offset-y1, 0), .071, marker)
            petal = dial @ Matrix.Rotation(k*math.tau/12, 4, "Z")
            model.solid("gold", [(.26, 0, .217), (1.0, -.15, .217), (1.52, 0, .217), (1.0, .15, .217)],
                        [(0, 1, 2, 3)], petal)
        for angle, length in ((math.radians(240), 1.9), (math.radians(120), 2.67)):
            hand = dial @ Matrix.Rotation(angle, 4, "Z")
            model.prism("clock-blue", [(-.31, -.12), (length-.59, -.102), (length-.44, -.19),
                        (length, 0), (length-.44, .19), (length-.59, .102), (-.31, .12)], .249, .32, hand)
        for i in range(6):
            y = (i - 2.5)*1.03
            shield = turn @ Matrix.Translation((clock+.125, y, z+9.43)) @ Matrix.Rotation(math.pi/2, 4, "Y")
            model.prism("dial", [(-.28, -.29), (-.28, .29), (.16, .25), (.35, 0), (.16, -.25)], 0, .06, shield)
            model.box("shield-red", (-.25, -.07, .06), (.24, .07, .083), shield)
            model.box("shield-red", (-.1, -.24, .06), (.04, .24, .083), shield)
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
                model.box("gold", (half, y - .65, z + 1.12 + i * .63), (half + .16, y + .65, z + 1.25 + i * .63), turn)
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
            model.frustum("gold", (sx * (half - 0.1), sy * (half - 0.1)), z + 5.0, z + 5.6, 0.12, 0.02, 6)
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
                mat = "slate" if (i*3 + col*7) % 17 == 0 else "roof"
                model.solid(mat, [(edge+.046, a*edge, z+i), (edge+.046, b*edge, z+i),
                                  (next_edge+.015, b*next_edge, z+i+1), (next_edge+.015, a*next_edge, z+i+1)],
                            [(0, 1, 2, 3)], turn, part="shingles-"+mat)
        for level, inset in ((2.3, 3.2), (6.0, 2.1)):
            model.box("gold", (inset - 0.4, -0.45, z + level), (inset + 0.5, 0.45, z + level + 1.3), turn)
            model.solid("roof", [(inset - 0.4, -0.55, z + level + 1.3), (inset + 0.55, -0.55, z + level + 1.3),
                                 (inset + 0.55, 0.55, z + level + 1.3), (inset - 0.4, 0.55, z + level + 1.3),
                                 (inset - 0.4, 0, z + level + 2.1), (inset + 0.55, 0, z + level + 2.1)],
                        [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], turn)
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2,4,"Z")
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
    tower = model.finish({"limestone": .08, "gold": .024, "roof": .04, "clock-blue": .016})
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
        29: (1.36, .99), 30: (1.36, 1.37), 60: (2.05, 1.95),
        35: (1.36, 1.023), 37: (1.36, 1.12), 108: (2.05, 1.94),
        125: (1.36, 1.03), 126: (1.36, 1.49), 110: (1.414, 1.207),
    }[kind]
    transform = Matrix.Diagonal((xy, xy, z, 1))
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
