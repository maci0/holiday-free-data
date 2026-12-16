"""Render the auction landmarks from procedural models; run inside Blender 4.2 or newer.

    blender -b --factory-startup --python scripts/landmark_render.py

Writes one transparent cell per landmark in auction order, three per row.
The orthographic camera uses 2:1 projection with one world unit along either
ground axis spanning one horizontal native pixel. X runs toward the lower
left, Y toward the lower right, and the sun comes from the upper left.
"""

import math
import random
import subprocess
import sys
from argparse import ArgumentParser
from functools import cache
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from art_export import staged_art
from landmark_art import HEIGHT as LANDMARK_HEIGHT
from landmark_art import ORIGIN_Y as LANDMARK_ORIGIN_Y
from landmark_art import WIDTH as LANDMARK_WIDTH
from news_media import AUCTION_LANDMARKS

OUTPUT = ROOT / "art/landmark-renders.webp"
SCALE = 8
WIDTH = 128
HEIGHT = 112
ORIGIN_Y = 86
COLUMNS = 3
SAMPLES = 256
LANDMARK_SAMPLES = 72
THREADS = 24
PIXEL = math.sqrt(0.5)  # camera-plane units per native pixel
TOP = 4 / math.sqrt(1.5)  # plinth top, four native pixels above the ground
SPHINX_BASE = .91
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


def plinth(model: Model, half: float, surface: str, *, base: float = 0., top: float = TOP) -> None:
    """Keep the map edges fixed while the cut through the site follows its surface."""
    if surface == "lawn":
        ground_texture(surface)
    earth = surface in {"lawn","sphinx-sand"}
    if earth:
        desert = surface == "sphinx-sand"
        material("cut-bank", "#a97640" if desert else "#655836", bands=.64, vary=.55, grain=1.21)
        material("verge", "#d9ab72" if desert else "#70963b", vary=.64, grain=1.6)
        weather_surface("verge", "#e4bf82" if desert else "#324d24", 1.43, .65, .088)
        model.box(surface, (.73-half,.73-half,top-.25), (half-.73,half-.73,top))
        rng = random.Random(149)
        length = round(half*8)
        for i in range(4):
            turn = Matrix.Rotation(i*math.pi/2,4,"Z")
            soil, turf, faces = [], [], []
            for j in range(length+1):
                along = j*2/length-1
                ripple = .18*math.sin(along*23)+.07*math.sin(along*77)+rng.uniform(-.076,.076)
                shoulder = .22+.26*abs(ripple)
                lip = base+(top-base)*(.4+ripple*.51)
                soil.extend(((half,along*half,base),(half,along*half,lip)))
                turf.extend(((half,along*half,lip),
                             (half-shoulder,along*(half-shoulder),top-.39+ripple*.61),
                             (half-.73,along*(half-.73),top)))
                if j:
                    faces.append((2*j-2,2*j,2*j+1,2*j-1))
            model.solid("cut-bank",soil,faces,turn)
            model.solid("verge",turf,[(j,j+3,j+4,j+1) for j in range(3*length) if j%3!=2],turn)
        return
    # The two paved plazas have a recessed toe, staggered ashlar courses and coping.
    gate = surface == "gate-pave"
    material("footing", "#50575b" if gate else "#67584b", grain=1.7, vary=.27)
    material("quoin", "#8c827b" if gate else "#ad9784", grain=1.35, vary=.38)
    material("ashlar", "#a6a198" if gate else "#bcaea0", grain=1.53, vary=.27)
    material("cap", "#ccc2a8" if gate else "#e6dac3", grain=2.5, vary=.16)
    model.box("footing",(.14-half,.14-half,base),(half-.14,half-.14,top-.34))
    model.box(surface,(.44-half,.44-half,top-.38),(half-.44,half-.44,top))
    rng = random.Random(149)
    for i in range(4):
        turn = Matrix.Rotation(i*math.pi/2,4,"Z")
        model.box("footing",(half-.39,-half,base),(half,half-.39,base+.32),turn)
        for row in range(4):
            h = top-.34 if row == 3 else .34+.85*row
            end = -half
            while end < half-.49:
                start = end
                end = min(half-.46, start+(1.6 if start==-half and row%2 else rng.uniform(2.55,3.74)))
                if end > half-1.08:
                    end = half-.46
                mat = "cap" if row==3 else rng.choice(("quoin","ashlar","ashlar"))
                model.box(mat,(half-.46,start,h), (half,end-.031,h+(.32 if row==3 else .82)),turn)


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
    """Sculpt worn earth and grass from one elevation field, then root the plants on it."""
    material("grass", "#63913b" if seed == 30 else "#789843", grain=.37, vary=.49, rough=.91)
    ground_texture("grass")
    material("meadow-blade", "#3e702d", grain=4, vary=.48, rough=.94)
    material("meadow-tip", "#a2bb4d", grain=5, vary=.38, rough=.94)
    material("hay", "#e5b661", grain=8, vary=.32, rough=.92)
    material("sod", "#6e632d", grain=1.4, vary=.65, rough=.92, bands=.53)
    tree = MATERIALS["grass"].node_tree
    assert tree is not None
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    attr = tree.nodes.new("ShaderNodeAttribute")
    assert isinstance(attr, bpy.types.ShaderNodeAttribute)
    attr.attribute_name = "Footfall"
    dirt = tree.nodes.new("ShaderNodeMixRGB")
    assert bsdf.inputs and bsdf.inputs["Base Color"].links
    src = bsdf.inputs["Base Color"].links[0].from_socket
    assert src is not None
    tree.links.new(src, dirt.inputs["Color1"])
    tree.links.new(socket(attr.outputs,"Fac"), dirt.inputs["Fac"])
    socket(dirt.inputs, "Color2").default_value = linear("#ba995c" if seed == 30 else "#b58449")
    tree.links.new(dirt.outputs["Color"], bsdf.inputs["Base Color"])

    def ground(x: float, y: float) -> tuple[float, float]:
        bank = max(abs(x),abs(y))
        r = math.hypot(x,y)
        waviness = .34*math.sin(x*.52+y*.39)+.29*math.cos(.62*y-x*.24)
        rough = .16*math.sin(x*3.32-y*2.16)*math.sin(x*1.37+y*2.27)
        if seed == 30:
            path = min(abs(r-12.7+waviness), abs(x-y*.78+1.3*waviness) if x > 4 and y > 4 else 8)
            roll = .66*math.exp(-((r-19.25+.55*waviness)/1.73)**2)
        else:
            path = min(abs(r-9.7+1.8*waviness), abs(x-.34*y-1.3*waviness) if y > 6 else 8)
            roll = .49*math.sin(y*.34+.41*x)**2+.24*math.cos(.53*x+.22*y)
        wear = max(0., 1.-abs(path+rough)/1.93)
        for u,v,rad in worn:
            wear = max(wear, min(1., 1.2 - (math.hypot(x-u,y-v)-rad+.48*waviness)*.71))
        edge = min(1.,max(0.,(bank-20.1-waviness*.57)/2.87))
        z = .09+(.2+roll+.27*waviness+.48*rough)*(1-wear)-.065*wear
        return TOP+z-(z+TOP-.85)*edge**2, max(0., min(.95, wear*.89+rough*1.32))

    grass = model.mesh("grass")
    layer = grass.verts.layers.float.new("Footfall")
    width = 208
    previous = []
    for i in range(width+1):
        line = []
        for j in range(width+1):
            x,y = 46*i/width-23,46*j/width-23
            z, wear = ground(x,y)
            v = grass.verts.new((x,y,z))
            v[layer] = wear
            line.append(v)
            if i and j:
                face = grass.faces.new((previous[j-1],line[j-1],v,previous[j]))
                face.smooth = True
        previous = line
    for side in range(4):
        turn = Matrix.Rotation(side*math.pi/2,4,"Z")
        edge_points = []
        skirts = []
        for i in range(width+1):
            y = 46*i/width-23
            p = turn @ Vector((23,y,0))
            z,_ = ground(p.x,p.y)
            edge_points.extend(((p.x,p.y,0.),(p.x,p.y,z)))
            if i:
                skirts.append((2*i-2,2*i,2*i+1,2*i-1))
        model.solid("sod",edge_points,skirts)

    rng = random.Random(seed)
    for _ in range(13500):
        x,y = rng.uniform(-22.6,22.6),rng.uniform(-22.6,22.6)
        z,wear = ground(x,y)
        height = .45+.20*math.sin(.45*x+.37*y)+.20*math.sin(.62*y-.45*x)
        if rng.random() < wear*.95 or height < .22:
            continue
        for _ in range(rng.randint(3,6)):
            a = rng.uniform(0,math.tau)
            size = height*rng.uniform(.19,1.25)
            face = Vector((math.cos(a),math.sin(a),0))
            sidevec = Vector((-face.y,face.x,0))*rng.uniform(.021,.053)
            foot = Vector((x,y,z-.044))+face*rng.uniform(.001,.12)
            crease = foot+face*size*.29+Vector((0,0,size*.59))
            tip = foot+face*size*.82+Vector((0,0,size))
            mat = "hay" if wear > .45 or rng.random() > .94 else rng.choice(("meadow-blade","meadow-tip"))
            model.solid(mat,[foot,crease-sidevec,crease+face*.023,crease+sidevec,tip],
                        [(0,1,2),(0,2,3),(1,4,2),(2,4,3)])
    for _ in range(90):
        a = rng.uniform(0,math.tau)
        r = rng.uniform(17.,21.35)
        x,y = math.cos(a)*r,math.sin(a)*r
        z,wear = ground(x,y)
        if wear > .38:
            continue
        if rng.random() < .55:
            for _ in range(rng.randrange(5,16)):
                u,v = x+rng.uniform(-1.1,1.1),y+rng.uniform(-1.1,1.1)
                p = ground(u,v)[0]+rng.uniform(.16,.46)
                radius = rng.uniform(.075,.17)
                model.frustum(rng.choice(("ivory","pollen","pollen")), (u,v),p-.08,p,.04,radius,6)
        else:
            rock = rng.uniform(.11,.49)
            dressed_stone(model,"bluestone",(-rock,-rock*.85,-rock*.61),(rock,rock*.85,rock),
                          Matrix.Translation((x,y,z)),rng)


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


def interpolate_section(rows, at):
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


def moai(model: Model) -> None:
    figures = ((12.35, 6.6, 1.58, 76, False), (8.4, -12.7, 1.27, 97, False),
               (-10.8, -6.6, 1.028, 24, False), (-10.05, 11.45, 1.14, 4, True))
    landmark_turf(model, 29, [(x, y, 5.05) for x, y, *_ in figures])
    material("tuff", "#978671", grain=.53, vary=.44, rough=.91)
    weather_surface("tuff", "#c2ab7a", .56, .59, .079)
    weather_surface("tuff", "#535b3a", 1.13, .74, .14)
    stone_pores("tuff", 5.6, .11)
    material("basalt", "#524941", grain=1.33, vary=.51, rough=.88)
    weather_surface("basalt", "#b29c68", 1.46, .42, .11)
    stone_pores("basalt", 5.1, .14)
    material("ahu", "#777265", grain=1.5, vary=.39, rough=.91)
    weather_surface("ahu", "#8a8560", 1.1, .53, .14)
    material("scoria", "#a0472a", grain=2.2, vary=.46, rough=.92)
    weather_surface("scoria", "#65331f", 1.2, .42, .16)
    stone_pores("scoria", 4.6, .127)
    rng = random.Random(29)

    profile = [
        # Height, front, back, half-width.
        (0, 1.88, -1.62, 2.54), (.4, 1.91, -1.65, 2.63),
        (1.3, 2.01, -1.71, 2.44), (3.62, 1.68, -1.72, 2.61),
        (4.79, 1.74, -1.62, 2.79), (5.45, 1.41, -1.60, 2.28),
        (6.0, 1.09, -1.57, 1.42), (6.48, 2.01, -1.61, 1.47),
        (7.05, 1.92, -1.64, 1.65), (8.08, 1.55, -1.70, 1.65),
        (9.27, 1.25, -1.86, 1.77), (10.72, 1.15, -1.92, 1.98),
        (11.62, 1.85, -1.92, 2.0), (12.77, 1.63, -1.89, 1.89),
        (13.72, 1.39, -1.81, 1.78), (14.12, 1.04, -1.56, 1.52),
        (14.23, .78, -1.31, 1.19),
    ]

    def ridge(u: float, v: float, width: float, height: float) -> float:
        return math.exp(-((u/width)**2+(v/height)**2))

    for index, (x, y, size, yaw, crown) in enumerate(figures):
        footing = Matrix.Translation((x,y,TOP)) @ Matrix.Rotation(math.radians(yaw),4,"Z")
        # A dry-laid platform follows each figure, with a recessed middle course.
        scale = size/1.24
        base = footing @ Matrix.Diagonal((scale,scale,1,1))
        dressed_stone(model, "ahu", (-3.72,-4.17,-.19), (3.72,4.17,.62), base, rng)
        for face in range(4):
            turn = base @ Matrix.Rotation(face*math.pi/2,4,"Z")
            extent, half = (3.47,3.98) if face%2 == 0 else (3.92,3.14)
            for row in range(2):
                n = (7 if face%2==0 else 6)-row
                for column in range(n):
                    y = (2*column/n-1)*half
                    z = .34*row
                    dressed_stone(model, rng.choice(("ahu","basalt","basalt")),
                                  (extent-.36,y,z-.06), (extent+.40-.16*row,y+2*half/n-.02,z+.36),
                                  turn, rng)
        for row in range(4):
            for column in range(5):
                u,v = -3.48+1.74*row, -3.93+1.57*column
                dressed_stone(model,"ahu",(u,v,.52),(u+1.73,v+1.56,.89+rng.uniform(-.04,.04)),base,rng)
        breadth = (.91,.96,1.01,.96)[index]
        depth = (1.055,1.08,1.04,1.03)[index]
        m = footing @ Matrix.Translation((0,0,.85)) @ Matrix.Diagonal(
            (size*depth, size*breadth, size, 1))
        rings = []
        heights = sorted({14.23*j/304 for j in range(305)}|{row[0] for row in profile})
        for z in heights:
            front, back, width = interpolate_section(profile, z)
            ring = []
            for i in range(236):
                a = i*math.tau/236
                c, s = math.cos(a), math.sin(a)
                xx = (front if c >= 0 else -back)*math.copysign(abs(c)**.61,c)
                yy = width*math.copysign(abs(s)**.91,s)
                u = abs(yy)
                if c > 0:
                    # Plane of the brow, recessed eyes, long nose and pursed lips.
                    brow_height = 11.11-.23*u-.077*u*u+.071*math.sin(2*yy+index)
                    brows = .79*ridge(u-.91,z-brow_height,1.06,.49)
                    hollow = -.45*ridge(u-.96,z-10.27,.71,.52)
                    hollow += .17*ridge(u-.89,z-10.22,.51,.204)
                    hollow -= .089*ridge(u-.89,z-10.10,.56,.074)
                    cheek = .28*ridge(u-1.10,z-9.49,.55,.66)
                    nose_width = (.401,.336,.40,.374)[index]
                    tip = (8.65,8.46,8.79,8.62)[index]
                    nose = (1.04*ridge(yy,z-9.62,nose_width,1.76)
                            + .81*ridge(yy,z-tip,.51,.433))
                    alae = .39*ridge(u-.428,z-8.62,.205,.22)-.18*ridge(u-.33,z-8.39,.13,.11)
                    lip_height = 7.51-(.09,.165,.051,.129)[index]*u*u+.04*math.cos(yy*3.8)
                    lips = (.36*ridge(yy,z-lip_height-.17,1.02,.155)
                            -.29*ridge(yy,z-lip_height,1.07,.074)
                            +.32*ridge(yy,z-lip_height+.17,.84,.143))
                    chin = .37*ridge(yy,z-6.78,1.25,.37)
                    shoulder = .31*ridge(u-1.69,z-4.89,.71,.67)
                    shoulder += .21*ridge(u-1.04,z-4.16+.07*u*u,.99,.42)
                    shoulder -= .089*ridge(u-.94,z-4.89-.29*u,1.11,.158)
                    arm = .51*ridge(u-2.20,z-3.39,.39,1.91)-.22*ridge(u-1.81,z-3.26,.157,1.43)
                    hand = .34*ridge(u-1.29,z-1.41,1.05,.34)
                    fingers = sum(.12*ridge(u-1.02,z-height-.096*u,.84,.053)
                                  for height in (1.11,1.24,1.37,1.50))
                    ribs = sum(.049*ridge(u-1.12,z-h-.22*u,.71,.135) for h in (3.02,3.39,3.81))
                    waist = -.112*ridge(u,z-.79,2.3,.12)
                    xx += (ribs+waist+brows+hollow+cheek+nose+alae+lips+chin+shoulder+arm+hand+fingers)*min(1,c*4)
                # Long ear ridges emerge from the stone behind the cheek plane.
                ear_envelope = ridge(xx+.12,z-9.67,.55,1.82)
                yy += math.copysign(.53*ear_envelope-.32*ridge(xx+.19,z-9.87,.19,1.36)+.29*ridge(xx+.34,z-8.12,.34,.44), s)
                dent = .013*math.sin(xx*8.1+z*2.9+index)*math.cos(yy*6.6-z*3.4)
                tool = .024*math.sin(a*7+z*1.32+index)+.008*math.sin(a*13-z*4.42)
                cap = .066*min(1,max(0,(z-12.9)))*math.sin(a*5.0+index*.63)
                erosion = .026*math.sin(a*9+z*.57+index)*math.sin(a*7-z*.81)
                score = -.058*math.exp(-42*abs(math.sin(a*2+.18*math.cos(z*1.9)+.14*z+index)))
                relief = tool+dent+erosion+score
                # The brow sweeps back into a flatter crown on the rear pair.
                slope = (.117,.065,.033,.022)[index]
                height = z*.88 if z <= 6 else 5.28+(z-6)*8.95/8.23
                height += max(0., min(1., (z-7.1)/4.4))*xx*slope
                ring.append((xx+relief*c-.012*z, yy+relief*s, height+cap))
            rings.append(ring)
        model.loft("tuff", rings, m)
        if crown:
            drum = []
            for z, radius in ((13.97,1.52),(14.17,2.03),(14.46,2.12),(15.52,2.06),
                              (16.07,1.91),(16.19,1.04),(16.53,.99),(16.61,.89)):
                drum.append([(-.30+radius*math.cos(a)+rng.uniform(-.072,.072),
                              radius*.98*math.sin(a)+rng.uniform(-.048,.048),
                              z+rng.uniform(-.063,.063)) for a in (j*math.tau/56 for j in range(56))])
            model.loft("scoria", drum, m)
    for j in range(7):
        y = 20.73-1.31*j
        path_x = .34*y + .42*math.sin(y)
        for k in (-1,1):
            frame = Matrix.Translation((path_x+.555*k,y,TOP)) @ Matrix.Rotation(-.33+.12*k,4,"Z")
            dressed_stone(model,"ahu",(-.51,-.46,-.19),(.51,.46,rng.uniform(.06,.18)),frame,rng)
    model.finish({"ahu": .082, "scoria": .071})


def weathered_sarsen(model: Model, mat: str, size: tuple[float, float, float],
                      frame: Matrix, rng: random.Random) -> None:
    width, depth, height = size
    sides = 136
    ring_angles = [math.tau*j/sides for j in range(sides)]
    angles = [(math.cos(a), math.sin(a)) for a in ring_angles]
    seed = rng.uniform(0, math.tau)
    lean_x, lean_y, crown = (rng.uniform(-.19,.19) for _ in range(3))
    shoulders = [(.974+.027*math.cos(a*8+seed), .977+.029*math.sin(a*9+seed))
                 for a in ring_angles]
    rings = []
    shoulders_z = ((0.,.92),(.023,.99),(.105,1.),(.21,.987),(.34,.97),(.48,.95),
                   (.62,.97),(.75,.96),(.86,.955),(.93,.928),(.98,.87),(1.,.72))
    levels = []
    for (z0,r0),(z1,r1) in pairwise(shoulders_z):
        for j in range(11):
            levels.append((z0+(z1-z0)*j/11, r0+(r1-r0)*j/11))
    levels.append(shoulders_z[-1])
    for z, edge in levels:
        ring = []
        for i, ((c, s), a) in enumerate(zip(angles, ring_angles, strict=True)):
            shape_x, shape_y = shoulders[i]
            # Low-frequency warping preserves broad faces and irregular natural fractures.
            ripple = .055*math.sin(a*3+z*7+seed)+.025*math.sin(a*7-z*11+seed)
            # Cracks wander across the face and widen at the ends.
            split = abs(math.sin(a*2+seed+.19*math.sin(7*z+seed)+.047*math.sin(z*38)))
            split2 = abs(z-.46-.23*math.sin(2*a+seed)-.025*math.cos(15*a))
            flake = .036*math.sin(a*9+seed+3*z)*math.sin(13*z-seed)+.008*math.sin(a*37+z*74)
            taper = edge*(1+ripple+flake-.095*math.exp(-split*29)-.065*math.exp(-split2*92))
            cx = math.copysign(abs(c)**.30,c) * shape_x
            sy = math.copysign(abs(s)**.32,s) * shape_y
            # Broad lintels fracture along their length. Keep the end faces blunt.
            if width > 1.9*height:
                x = width*.5*(cx*edge + .025*math.sin(z*5+seed)+.017*math.sin(3*a+seed))
            else:
                x = width*.5*(cx*taper + lean_x*z + .047*math.sin(z*8+seed))
            y = depth*.5*(sy*taper + lean_y*z + .036*math.cos(z*11-seed))
            top = z**4*(crown*c + .08*math.sin(a*3+seed)+.027*math.cos(a*9))
            ring.append((x,y,z*height+min(.72,height*.33)*top))
        rings.append(ring)
    model.loft(mat, rings, frame)


def stonehenge(model: Model) -> None:
    landmark_turf(model, 30, [(0,0,6.4)])
    material("sarsen", "#b8b6ac", grain=.54, vary=.54, rough=.92)
    weather_surface("sarsen", "#747039", .69, .71, .18)
    weather_surface("sarsen", "#3b4434", .33, .64, .13)
    weather_surface("sarsen", "#bdaf62", 2.54, .49, .073)
    stone_pores("sarsen", 6.3, .114)
    material("bluestone", "#758386", grain=1.13, vary=.53, rough=.91)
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

    # The incomplete outer lintels follow the arc through each supporting pair.
    outer = [(4,5.4),(25,4.47),(45,5.1),(68,3.12),(94,5.52),(114,5.54),(134,5.51),
             (169,6.42),(188,6.42),(207,6.35),(225,8.60),(249,6.52),(268,6.46),(289,6.5),
             (310,6.13),(331,6.15),(348,3.77)]
    seats = []
    for heading, h in outer:
        a = math.radians(heading)
        radius = 15.8 if heading == 225 else rng.uniform(16.42,17.16)
        x,y = radius*math.cos(a),radius*math.sin(a)
        upright(x,y,heading+90+rng.uniform(-4,4),rng.uniform(2.36,3.19),rng.uniform(1.86,2.55),h,
                rng.uniform(-3.4,3.4))
        seats.append((x,y,h))
    for i in (1,4,5,7,8,11,12,14):
        x,y,z = seats[i]
        bx,by,bz = seats[i+1]
        yaw = math.degrees(math.atan2(by-y,bx-x))
        frame = at((x+bx)/2,(y+by)/2,yaw,TOP+min(z,bz)-.25)
        weathered_sarsen(model,"sarsen",(math.hypot(bx-x,by-y)+.10, 2.02, 1.26),frame,rng)

    # Five paired uprights open towards the approach path.
    for heading,h,span in ((-38,7.3,5.36),(-86,9.08,5.31),(-135,10.25,5.91),
                           (-184,8.89,5.28),(-232,7.51,5.53)):
        angle = math.radians(heading)
        x,y = 9.83*math.cos(angle),9.83*math.sin(angle)
        for side in (-1,1):
            px = x-math.sin(angle)*side*span/2
            py = y+math.cos(angle)*side*span/2
            upright(px,py,heading+90+rng.uniform(-3,3),2.92,2.57,h+rng.uniform(-.09,.09),-side*2.1)
        weathered_sarsen(model, "sarsen", (span+2.41,2.57,1.63), at(x,y,heading+90,TOP+h-.21,-.48), rng)

    for x,y,angle,length,width,height,mat in (
        (-1.9,-1.6,42,7.73,2.62,1.12,"sarsen"),
        (2.8,-4.9,58,6.34,2.32,1.22,"sarsen"),
        (2.7,1.9,116,4.40,2.42,.85,"altar"),
        (-2.6,4.56,-21,4.07,1.95,.78,"bluestone"),
        (9.8,6.15,-45,3.7,1.84,.76,"bluestone"),
        (-14.4,3.6,58,4.72,2.27,.77,"sarsen"),
        (12.9,-7.8,86,3.62,1.54,.59,"bluestone"),
        (10.74,14.54,140,4.58,2.38,.67,"sarsen"),
    ):
        fallen(x,y,angle,length,width,height,mat)
    for x,y,angle,h in ((-5.44,1.7,54,3.2),(5.6,-.64,-11,2.8),(-5.67,4.0,33,3.1),
                        (-.18,-5.82,-32,3.14),(7.76,8.1,39,2.6),(5.0,11.1,78,2.4)):
        weathered_sarsen(model, "bluestone", (1.55,1.52,h), at(x,y,angle,lean=4), rng)
    for i in range(86):
        angle = i*math.tau/86
        radius = rng.uniform(7.8, 9.1)
        x,y = math.cos(angle)*radius, math.sin(angle)*radius
        if 0 < angle < math.pi/2 or rng.random() < .33:
            continue
        size = rng.uniform(.14,.58)
        dressed_stone(model,"bluestone",(-size,-size*.7,0),(size,size*.7,size*1.7),
                      at(x,y,rng.uniform(0,180)),rng)
    model.finish({})


def eiffel(model: Model) -> None:
    for name, colour, rough, metal, vary, grain in (
        ("paris-iron", "#93583a", .54, .32, .17, 2.8),
        ("paris-flange", "#c48f59", .48, .39, .13, 3.8),
        ("paris-shadow", "#594335", .56, .32, .14, 3.5),
        ("paris-rivets", "#e3b26f", .44, .61, .12, 5.7),
        ("paris-arch", "#c68850", .52, .28, .12, 4.9),
        ("paris-frieze", "#8f7455", .53, .25, .16, 3.8),
        ("paris-zinc", "#4d7776", .52, .36, .21, 4.7),
        ("paris-glass", "#2b5154", .24, .23, .20, 3.1),
        ("paris-glass-light", "#739093", .28, .19, .14, 3.6),
        ("paris-curtain", "#cfaa71", .64, .09, .16, 7.3),
        ("paris-deck", "#766b59", .84, .14, .21, 3.3),
        ("paris-cobble", "#9d9682", .87, .04, .24, 5.4),
        ("paris-cream", "#c2ae93", .83, .02, .19, 4.1),
        ("paris-gravel", "#b2a58d", .93, .03, .27, 8.7),
        ("paris-basin", "#52959b", .28, .09, .22, 8.9),
        ("paris-enamel", "#b03623", .31, .21, .11, 2.4),
        ("paris-stone", "#8f8478", .77, .09, .22, 3.2),
        ("date-trunk", "#806948", .83, .03, .26, 5.5),
        ("date-frond", "#486637", .68, .02, .23, 3.8),
    ):
        material(name, colour, rough=rough, metal=metal, vary=vary, grain=grain)
    weather_surface("paris-iron", "#614735", 1.21, .29, .024)
    weather_surface("paris-flange", "#785b46", 1.63, .25, .021)
    weather_surface("paris-zinc", "#355956", 1.42, .29, .025)

    plinth(model, 23, "lawn")
    ground = TOP + .025
    model.box("paris-gravel", (-10.74, -10.74, TOP-.03), (10.74, 10.74, ground))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi/2, 4, "Z")
        model.box("paris-gravel", (10.65, -3.34, TOP-.02), (22.50, 3.34, ground), turn)
        model.box("paris-cobble", (15.77, -5.08, TOP-.02), (21.22, 5.08, ground+.017), turn)
        for side in (-1, 1):
            y = side * 3.35
            model.box("coping", (10.76, y-.13, ground), (22.57, y+.13, ground+.11), turn)
            for j in range(9):
                x = 12.43 + .99*j
                p = turn @ Vector((x, side*5.36, TOP))
                if j%2:
                    planting(model,p.x,p.y,.714)
                else:
                    flowering_hedge(model,p.x,p.y,.79)
            for j in range(6):
                p = turn @ Vector((20.86,side*(6.27+j*.97),TOP))
                planting(model,p.x,p.y,.587+.14*math.sin(.63*j))
            for j in range(5):
                p = turn @ Vector((21.31,side*(13.20+1.68*j),TOP))
                flowering_hedge(model,p.x,p.y,.764)
            for j in range(14):
                x = 10.84+.79*j
                model.box("paris-stone",(x,side*3.23-.075,ground), (x+.74,side*3.23+.075,ground+.11),turn)
            # Diagonal inlays lead from the entrance to the four iron arches.
            for j in range(7):
                x = 11.46+1.53*j
                p = turn @ Vector((x,side*2.58,ground))
                inset = Matrix.Translation(p.to_tuple()) @ turn @ Matrix.Rotation(math.pi/4,4,"Z")
                model.box("paris-stone",(-.426,-.426,.025),(.426,.426,.042),inset)
                model.box("paris-cream",(-.276,-.276,.039),(.276,.276,.057),inset)
            p = turn @ Vector((14.1, side*4.19, TOP))
            lantern(model, p.x, p.y, TOP)
            if side > 0:
                p = turn @ Vector((18.2, 7.76, TOP))
                date_palm(model, p.x, p.y, 4.42, face*math.pi/2+.6)
            else:
                p = turn @ Vector((15.91,-8.65,TOP))
                cypress(model, p.x, p.y)
                p = turn @ Vector((19.56,-9.95,TOP))
                cypress(model, p.x, p.y)
        model.box("coping", (22.19, -22.2, TOP-.045), (22.44, 22.2, TOP+.09), turn)
        for j in range(12):
            y = -2.88+j*.53
            model.box("paris-cream", (20.48, y-.233, ground+.013), (21.02, y+.235, ground+.031), turn)
    model.frustum("paris-cobble", (0, 0), ground, ground+.065, 5.28, 5.28, 48)
    model.frustum("paris-cream", (0, 0), ground+.051, ground+.32, 3.42, 3.42, 56)
    model.frustum("paris-basin", (0, 0), ground+.324, ground+.338, 3.07, 3.07, 56)
    model.frustum("paris-cream", (0, 0), ground+.36, ground+1.31, .79, .54, 22)
    model.frustum("paris-cream", (0, 0), ground+1.31, ground+1.43, .96, .77, 28)
    for j in range(24):
        a = j*math.tau/24
        t = Matrix.Rotation(a, 4, "Z")
        model.beam("paris-cream", (3.17, 0, ground+.35), (3.18*math.cos(math.tau/24),
                   3.18*math.sin(math.tau/24), ground+.35), .20, t)
    model.finish({})

    tower = Model()
    base = TOP + .9
    corners = ((-1,-1), (1,-1), (1,1), (-1,1))
    col = ((0,13.45,2.56), (1.95,12.16,2.43), (4.25,10.79,2.26), (6.58,9.69,2.11),
           (8.8,8.80,1.99), (11.55,7.49,1.78), (14.28,6.16,1.59), (17.14,4.96,1.43), (20,3.88,1.29))

    def girder(a, b, thickness, *, width=None, outside=None):
        tower.beam("paris-iron", a, b, thickness, depth=width)
        if outside is not None:
            length = (b-a).normalized()
            normal = outside - length * outside.dot(length)
            delta = normal.normalized() * thickness*.53
            tower.beam("paris-flange", a+delta, b+delta, thickness*.40, depth=thickness*.80)

    for sx, sy in corners:
        x, y = sx*13.45, sy*13.45
        tower.box("pier", (x-3.37,y-3.37,TOP), (x+3.37,y+3.37,base-.17))
        tower.box("granite", (x-3.09,y-3.09,base-.19), (x+3.09,y+3.09,base+.15))
        for (z0, c0, h0), (z1, c1, h1) in pairwise(col):
            lo = [Vector((sx*c0+dx*h0, sy*c0+dy*h0, base+z0)) for dx, dy in corners]
            hi = [Vector((sx*c1+dx*h1, sy*c1+dy*h1, base+z1)) for dx, dy in corners]
            for i, (dx, dy) in enumerate(corners):
                outward = Vector((dx, dy, 0)).normalized()
                j = (i+1) % 4
                girder(lo[i], hi[i], .62-.013*z0, outside=outward)
                plate = hi[i] + outward*.19
                tower.box("paris-shadow", plate-Vector((.38, .38, .26)), plate+Vector((.38, .38, .26)))
                for rivet_z in (-.13, .13):
                    point = plate + outward*.27 + Vector((0, 0, rivet_z))
                    sphere(tower, "paris-rivets", point, (.091, .091, .077), IDENTITY, part="paris-leg-rivets")
                girder(hi[i], hi[j], .255-.004*z0)
                a, b = lo[i].lerp(hi[i], .5), lo[j].lerp(hi[j], .5)
                middle = a.lerp(b, .5)
                tower.beam("paris-shadow", a, b, .15)
                for start, end in ((lo[i],middle), (lo[j],middle), (middle,hi[i]), (middle,hi[j])):
                    tower.beam("paris-flange", start, end, .191-.003*z0)
                for ratio in (.25, .75):
                    tower.beam("paris-iron", lo[i].lerp(lo[j], ratio), hi[i].lerp(hi[j], ratio), .121)
        direction = Vector((sx, sy, 0)).normalized()
        cross = Vector((-sy, sx, 0)).normalized()
        a = direction*(13.14*math.sqrt(2)) + Vector((0,0,base+.55))
        b = direction*(7.5*math.sqrt(2)) + Vector((0,0,base+10.3))
        c = direction*(3.87*math.sqrt(2)) + Vector((0,0,base+20.55))
        for side in (-1, 1):
            shift = side*.48*cross
            tower.beam("paris-shadow", a+shift, b+shift, .15)
            tower.beam("paris-shadow", b+shift, c+shift, .15)
        position = a.lerp(b, .65)
        spin = Matrix.Translation(position.to_tuple()) @ Matrix.Rotation(math.atan2(sy, sx), 4, "Z")
        tower.box("paris-enamel", (-.64,-.57,-.05), (.64,.57,1.28), spin)
        tower.box("paris-glass-light", (-.53,-.585,.27), (.53,.585,1.12), spin)
        tower.box("paris-flange", (-.67,-.61,1.11), (.67,.61,1.29), spin)
        tower.beam("paris-shadow", (0,-.6,.20), (0,-.6,1.13), .075, spin)
        tower.beam("paris-shadow", (0,.6,.20), (0,.6,1.13), .075, spin)

    # The exterior ribs and radial spandrels pick up the first-floor belt.
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2, 4, "Z")

        def arch(x_shift, rise):
            points = []
            for k in range(41):
                angle = math.pi*k/40
                h = .52 + 7.38*math.sin(angle)**.78
                points.append(Vector((15.04-.497*h+x_shift, 11.88*math.cos(angle), base+h+rise)))
            return points

        outer, inner = arch(.0, 0), arch(-.43, .61)
        for i, (a, b) in enumerate(pairwise(outer)):
            c, d = inner[i:i+2]
            # An open lattice between the arch flanges preserves the skyline through the spandrels.
            tower.beam("paris-iron", a, b, .237, turn, depth=.36)
            tower.beam("paris-iron", c, d, .204, turn, depth=.35)
            lip = Vector((.29,0,-.104))
            top_lip = Vector((.56,0,.107))
            tower.beam("paris-flange",a+lip,b+lip,.134,turn,depth=.22)
            tower.beam("paris-arch",c+top_lip,d+top_lip,.138,turn,depth=.23)
            tower.beam("paris-rivets",a+lip,d+top_lip,.091,turn)
            tower.beam("paris-iron",b+lip,c+top_lip,.085,turn)
            tower.beam("paris-shadow",a,c,.119,turn)
            for plate in (a+lip, c+top_lip):
                tower.beam("paris-arch",plate-Vector((.31,0,0)),plate,.13,turn)
                tower.frustum("paris-rivets",(0,0),-.02,.106,.094,.068,10,
                              turn @ Matrix.Translation(plate) @ Matrix.Rotation(math.pi/2,4,"Y"))
            if i % 3 == 0 and 5 <= i <= 35:
                head = Vector((10.91, c.y*.93, base+9.32))
                tower.beam("paris-shadow", c, head, .137, turn)
                if i < 31:
                    tower.beam("paris-flange", d, head, .113, turn)
        y = 0
        tower.box("paris-rivets", (10.85, y-.37, base+8.21), (11.46, y+.37, base+8.80), turn)
        tower.box("paris-frieze", (11.19, y-.78, base+9.05), (11.66, y+.78, base+9.58), turn)
        for j in range(12):
            a, b = j*math.tau/12, (j+1)*math.tau/12
            tower.beam("paris-rivets", (11.69,.24*math.cos(a),base+9.3+.16*math.sin(a)),
                        (11.69,.24*math.cos(b),base+9.3+.16*math.sin(b)), .076, turn)

    shaft = (
        (20.0,5.17), (22.26,4.75), (24.58,4.36), (26.90,4.02), (29.20,3.68),
        (31.52,3.39), (33.87,3.12), (36.20,2.87), (38.53,2.66), (40.83,2.47),
        (43.14,2.29), (45.48,2.14), (47.80,2.02), (50.10,1.93), (52.4,1.87),
    )
    for panel, ((z0, h0), (z1, h1)) in enumerate(pairwise(shaft)):
        lo = [Vector((dx*h0, dy*h0, base+z0)) for dx, dy in corners]
        hi = [Vector((dx*h1, dy*h1, base+z1)) for dx, dy in corners]
        weight = 1-(z0-20)/70
        for i, (dx,dy) in enumerate(corners):
            j = (i+1) % 4
            girder(lo[i], hi[i], .58*weight, outside=Vector((dx,dy,0)).normalized())
            girder(hi[i], hi[j], .30*weight)
            tower.beam("paris-shadow", lo[i].lerp(lo[j], .082), hi[i].lerp(hi[j], .082), .145*weight)
            a, b = lo[i].lerp(hi[i], .5), lo[j].lerp(hi[j], .5)
            middle = a.lerp(b, .5)
            tower.beam("paris-shadow", a, b, .135)
            for start, end in ((lo[i], middle), (lo[j],middle), (middle,hi[i]), (middle,hi[j])):
                tower.beam("paris-flange" if panel%3 != 1 else "paris-iron", start, end, .235*weight)
            # A smaller lozenge connects the centres of the four exposed braces.
            if panel < 11:
                ring = [middle.lerp(c,.44) for c in (lo[i],lo[j],hi[j],hi[i],lo[i])]
                for v, w in pairwise(ring):
                    tower.beam("paris-arch",v,w,.086*weight)
                for v in (a,b):
                    tower.box("paris-iron",v-Vector((.155,.155,.138)),v+Vector((.155,.155,.138)))
                tower.box("paris-rivets", middle-Vector((.163,.163,.155)),middle+Vector((.163,.163,.155)))
            if panel < 9:
                tower.beam("paris-iron", lo[i].lerp(lo[j], .33), hi[i].lerp(hi[j], .33), .122*weight)
                tower.beam("paris-iron", lo[i].lerp(lo[j], .67), hi[i].lerp(hi[j], .67), .122*weight)
            p = hi[i] + Vector((dx*.16,dy*.16,0))
            tower.box("paris-shadow", p-Vector((.20,.20,.15)), p+Vector((.20,.20,.15)))
    for x in (-.68,.68):
        for y in (-.57,.57):
            tower.beam("paris-shadow", (x,y,base+20.4), (x,y,base+52.8), .157)
    for z in (23.4,26.8,31.2,35.6,40.3,44.8,49.1):
        tower.beam("paris-iron", (-.72,-.60,base+z), (.72,-.60,base+z), .145)
        tower.beam("paris-iron", (-.72,.60,base+z), (.72,.60,base+z), .145)
    tower.box("paris-enamel", (-.74,-.61,base+37.1), (.74,.61,base+38.82))
    tower.box("paris-glass-light", (-.67,-.644,base+37.64), (.67,.644,base+38.63))

    def railing(half, floor, turn, posts):
        for level, gauge in ((.12,.13), (.42,.065), (.78,.12)):
            tower.beam("paris-flange", (half,-half,floor+level), (half,half,floor+level), gauge, turn)
        for i in range(posts+1):
            y = half*(2*i/posts-1)
            tower.beam("paris-shadow", (half,y,floor), (half,y,floor+.81), .109, turn)
            if i < posts:
                middle = y+half/posts
                tower.beam("paris-rivets", (half,middle,floor+.14), (half,middle,floor+.72), .047, turn)

    def pavilion(x, half, width, floor, rise, turn, pane_count):
        front, back = x + width*.5, x - width*.5
        rail = floor+rise
        tower.box("paris-shadow", (back, -half, floor), (front, half, rail), turn)
        tower.box("paris-frieze", (back-.02, -half-.05, floor+.03),
                  (front+.04, half+.05, floor+.27), turn)
        for i in range(pane_count):
            step = 2*half/pane_count
            y = -half+i*step
            angle = (i % 5)
            tower.box("paris-glass-light" if angle in (1,2) else "paris-glass",
                      (front-.006, y+.076, floor+.29), (front+.031,y+step-.064,rail-.14), turn)
            if angle in (1,4):
                tower.box("paris-curtain", (front+.04,y+.10,floor+.36),
                          (front+.052,y+step*.42,rail-.24), turn)
            if i%3==1:
                for j in range(5):
                    stripe = "paris-cream" if j%2 else "paris-enamel"
                    y0 = y+.005+j*step/5
                    tower.beam(stripe,(front+.07,y0,rail-.33),(front+.449,y0,rail-.63),
                               step/5,turn,depth=.071)
                    tower.box(stripe,(front+.411,y0-step/10,rail-.79),(front+.482,y0+step/10,rail-.628),turn)
            tower.beam("paris-rivets", (front+.06,y+.05,floor+.25), (front+.06,y+.05,rail), .083, turn)
            tower.beam("paris-flange", (front+.058,y+.05,rail-.49),
                       (front+.058,y+step-.06,rail-.49), .063, turn)
        for side in (-1,1):
            y = side*half
            for i in range(3):
                offset = back+width*(.05+.3*i)
                tower.box("paris-glass", (offset,y-.021,floor+.29),
                          (offset+width*.25,y+.021,rail-.17), turn)
        tower.box("paris-flange", (back-.21,-half-.20,rail-.09), (front+.24,half+.20,rail+.09), turn)
        roof_h = width*.32
        tower.taper("paris-zinc", (back-.27,-half-.23,rail+.08), (front+.27,half+.23,rail+roof_h), (.34,.94), turn)
        tower.beam("paris-shadow", (x,-half,rail+roof_h+.015), (x,half,rail+roof_h+.015), .14, turn)
        for j in range(pane_count*2+1):
            y = half*(2*j/(pane_count*2)-1)
            for side in (-1,1):
                tower.beam("paris-shadow", (x+side*(width*.5+.27),y,rail+.10),
                          (x+side*(width*.17+.09),y*.95,rail+roof_h), .055, turn)

    for height, half, depth, restaurant in ((8.8,11.45,1.24,True), (20.0,6.72,.91,False)):
        floor = base+height+.97
        tower.box("paris-deck", (-half,-half,floor-.37), (half,half,floor), part="paris-platforms")
        for face in range(4):
            turn = Matrix.Rotation(face*math.pi/2, 4, "Z")
            low = floor-depth
            tower.box("paris-shadow", (half-.60,-half,low), (half+.11,half,floor+.13), turn)
            tower.box("paris-frieze", (half-.20,-half,low+.11), (half+.14,half,floor-.17), turn)
            panel_count = 23 if restaurant else 17
            for i in range(panel_count):
                y0 = half*(2*i/panel_count-1)
                y1 = half*(2*(i+1)/panel_count-1)
                middle = (y0+y1)*.5
                z = (floor + low)*.5
                for a,b in (
                    ((half+.17,y0+.07,z), (half+.17,middle,low+.17)),
                    ((half+.17,middle,low+.17), (half+.17,y1-.07,z)),
                    ((half+.17,y1-.07,z), (half+.17,middle,floor-.20)),
                    ((half+.17,middle,floor-.20), (half+.17,y0+.07,z)),
                ):
                    tower.beam("paris-rivets" if restaurant else "paris-flange", a, b, .073, turn)
                tower.beam("paris-shadow", (half+.14,y0,low+.04), (half+.14,y0,floor), .085, turn)
            for z in (low+.04,floor-.14):
                tower.beam("paris-flange", (half+.19,-half,z), (half+.19,half,z), .106, turn)
            railing(half+.05,floor,turn,panel_count)
            if restaurant:
                pavilion(9.08, 6.39, 2.42, floor+.055, 2.52, turn, 14)
            else:
                pavilion(4.97, 3.90, 1.56, floor+.04, 1.81, turn, 10)
            for y in (-half+.61, half-.61):
                tower.frustum("paris-shadow", (half-.45,y), floor, floor+.23, .20, .15, 10, turn)
                tower.frustum("paris-rivets", (half-.45,y), floor+.22, floor+1.02, .09, .082, 10, turn)
                tower.frustum("lamp", (half-.45,y), floor+1, floor+1.28, .13, .16, 8, turn)
                tower.frustum("paris-shadow", (half-.45,y), floor+1.25, floor+1.43, .20, .033, 8, turn)

    top = base+52.4
    for level, half, height in ((0,2.51,.44), (2.00,2.49,.36), (4.05,1.74,.23)):
        tower.box("paris-flange", (-half,-half,top+level), (half,half,top+level+height))
    tower.box("paris-frieze", (-1.71,-1.71,top+.40), (1.71,1.71,top+3.88))
    for face in range(4):
        turn = Matrix.Rotation(face*math.pi/2, 4, "Z")
        for z, width, floors in ((.56,1.65,1.13),(2.44,1.67,1.32)):
            for j in range(5):
                y = -width*(1-2*j/5)
                tower.box("paris-glass-light" if j%3 else "paris-glass",
                          (1.68,y+.08,top+z), (1.73,y+2*width/5-.06,top+z+floors), turn)
                tower.beam("paris-flange", (1.77,y+.042,top+z-.045),
                           (1.77,y+.042,top+z+floors+.05), .075, turn)
        for z in (.42,2.35):
            railing(2.42, top+z, turn, 8)
        for y in (-1.98,1.98):
            tower.beam("paris-iron", (2.38,y,top+.11), (1.62,y*.74,top+4.08), .17, turn)
            tower.beam("paris-flange", (2.26,y,top+2.31), (1.59,y*.74,top+4.08), .105, turn)
    tower.frustum("paris-zinc", (0,0), top+4.26, top+5.02, 2.39, 1.11, 4, turn=math.pi/4, smooth=False)
    tower.frustum("paris-shadow", (0,0), top+5, top+6.15, .785, .536, 8)
    for j in range(4):
        turn = Matrix.Rotation(j*math.pi/2, 4, "Z")
        tower.beam("paris-flange", (1.04,0,top+4.76), (.34,0,top+6.92), .113, turn)
        tower.beam("paris-shadow", (1.05,0,top+4.79), (.44,0,top+5.89), .106, turn)
    tower.frustum("paris-rivets", (0,0), top+5.79, top+6.12, .54, .39, 16)
    tower.frustum("paris-iron", (0,0), top+5.95, top+8.8, .32, .235, 16)
    tower.frustum("paris-flange", (0,0), top+8.8, top+10.19, .20, .15, 16)
    tower.frustum("paris-iron", (0,0), top+10.16, top+11.76, .243, .213, 16)
    for height, radius in ((6.24,.49),(7.92,.34),(8.87,.26),(10.18,.23),(11.14,.17)):
        tower.frustum("paris-rivets", (0,0), top+height, top+height+.087, radius, radius, 16)
    for side in (-1, 1):
        tower.beam("paris-shadow", (side*.31,0,top+6.65),(side*.32,0,top+9.3), .071)
        for z in (7.62,9.02):
            tower.beam("paris-rivets", (-.45,side*.10,top+z), (.45,side*.10,top+z), .072)
    sculpture = tower.finish({"pier": .16, "paris-platforms": .06, "paris-flange": .02, "paris-iron": .021,
                              "paris-frieze": .035, "paris-shadow": .014, "paris-zinc": .028})
    spread = Matrix.Diagonal((1.19, 1.19, 1, 1))
    for obj in sculpture.values():
        obj.matrix_world = spread @ obj.matrix_world


def liberty(model: Model) -> None:
    material("liberty-stone", "#a39681", rough=.86, vary=.17, grain=1.6, blocks=1.67)
    material("liberty-dressed", "#bbb09e", rough=.80, vary=.13, grain=1.72)
    material("liberty-bed", "#6e7860", rough=.87, vary=.21, grain=3.8)
    material("liberty-recess", "#4d463e", rough=.88, vary=.14, grain=1.2)
    material("liberty-copper", "#4fa797", rough=.57, metal=.28, vary=.195, grain=1.15)
    material("liberty-trim", "#548d76", rough=.59, metal=.28, vary=.14, grain=1.65)
    material("liberty-lettering", "#255759", rough=.61, metal=.15, vary=.08)
    material("liberty-joint", "#518777", rough=.68, metal=.31, vary=.15, grain=1.2)
    material("liberty-crown-edge", "#73a98b", rough=.54, metal=.29, vary=.14, grain=1.35)
    material("liberty-glazing", "#203839", rough=.48, metal=.07, vary=.1)
    material("liberty-gilt", "#f2b933", rough=.34, metal=.60, vary=.15, grain=2.8, glow=.09)
    weather_surface("liberty-stone", "#897a64", .78, .26, .07)
    liberty_patina()
    plinth(model, 23, "lawn")
    liberty_pedestal(model)
    statue(model, TOP + 27.14 * PEDESTAL_SCALE)
    sculpture = model.finish({"liberty-stone": .11, "liberty-dressed": .095, "granite": .075, "coping": .065,
                              "liberty-tablet": .19, "liberty-tablet-face": .06})
    drapery = sculpture["liberty-garment"]
    weld = drapery.modifiers.new("Join sleeves to garment", "REMESH")
    assert isinstance(weld, bpy.types.RemeshModifier)
    weld.mode = "VOXEL"
    weld.voxel_size = .066
    weld.use_smooth_shade = True
    smooth = drapery.modifiers.new("Smooth copper joins", "SMOOTH")
    assert isinstance(smooth, bpy.types.SmoothModifier)
    smooth.factor = .83
    smooth.iterations = 4


def liberty_patina() -> None:
    name = "liberty-copper"
    weather_surface(name, "#528466", .53, .29, .015)
    tree = MATERIALS[name].node_tree
    assert tree is not None
    coords = next(node for node in tree.nodes if node.type == "TEX_COORD")
    surface = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    links = surface.inputs["Base Color"].links
    assert links
    color = links[0].from_socket
    assert color is not None
    stretch = tree.nodes.new("ShaderNodeVectorMath")
    assert isinstance(stretch, bpy.types.ShaderNodeVectorMath)
    stretch.operation = "MULTIPLY"
    tree.links.new(coords.outputs["Object"], socket(stretch.inputs, "Vector"))
    socket(stretch.inputs, "Vector_001").default_value = (1.2, 1.2, .048)
    oxidation = tree.nodes.new("ShaderNodeTexNoise")
    socket(oxidation.inputs, "Scale").default_value = 2.8
    socket(oxidation.inputs, "Detail").default_value = 4
    tree.links.new(socket(stretch.outputs, "Vector"), oxidation.inputs["Vector"])
    amount = tree.nodes.new("ShaderNodeMapRange")
    socket(amount.inputs, "From Min").default_value = .49
    socket(amount.inputs, "From Max").default_value = .74
    socket(amount.inputs, "To Max").default_value = .44
    tree.links.new(oxidation.outputs["Fac"], amount.inputs["Value"])
    tint = tree.nodes.new("ShaderNodeMixRGB")
    socket(tint.inputs, "Color2").default_value = linear("#2d625b")
    tree.links.new(color, tint.inputs["Color1"])
    tree.links.new(amount.outputs["Result"], tint.inputs["Fac"])
    tree.links.new(tint.outputs["Color"], surface.inputs["Base Color"])


PEDESTAL_SCALE = .954


def liberty_pedestal(model: Model) -> None:
    stone, trim, recess = "liberty-stone", "liberty-dressed", "liberty-recess"
    height_scale = PEDESTAL_SCALE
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
        window = turn @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        for y in (-5.54, -2.77, 0, 2.77, 5.54):
            arch = [(y - .72, TOP + 19.02), (y + .72, TOP + 19.02)]
            arch.extend((y + .72 * math.cos(k * math.pi / 12), TOP + 21.14 + .72 * math.sin(k * math.pi / 12))
                        for k in range(13))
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
        for y in range(-7, 8):
            model.box(trim, (8.50, y-.12, TOP+22.78), (8.97,y+.12,TOP+23.26), turn)
        for y in (-5.54, -2.77, 0, 2.77, 5.54):
            model.prism(trim, [(y-.16,TOP+21.74),(y+.16,TOP+21.74),(y+.21,TOP+22.09),
                               (y-.21,TOP+22.09)], 8.235,8.49, window)
        for y in (-3.64, 3.64):
            model.box(trim, (11.03, y - .55, TOP + 5.22), (11.45, y + .55, TOP + 5.96), turn)
        # Projecting rusticated voussoirs and an inset observation deck.
        for y in (-5.54, -2.77, 0, 2.77, 5.54):
            for k in range(9):
                a, b = k*math.pi/9+.017, (k+1)*math.pi/9-.017
                rim = [(y+r*math.cos(t), TOP+21.14+r*math.sin(t))
                       for t,r in ((a,.72),(a,.93),(b,.93),(b,.72))]
                model.prism(trim, rim, 8.23, 8.45, window)
            model.beam("liberty-trim", (8.32,y,TOP+19.08), (8.32,y,TOP+21.88), .063, turn)
            for level in (20.02, 21.13):
                model.beam("liberty-trim", (8.32,y-.72,TOP+level), (8.32,y+.72,TOP+level), .065, turn)
        for k in range(37):
            y = (k-18)*.501
            model.frustum("liberty-recess", (9.04,y), TOP+23.97, TOP+25.37, .046, .042, 10, turn)
        for high in (24.41,25.37):
            model.beam("liberty-trim",(9.04,-9.08,TOP+high),(9.04,9.08,TOP+high),.108,turn)
        for y in (-6.14, 6.14):
            model.beam(stone, (10.89,y,TOP+5.45),(8.32,y*.79,TOP+17.57),1.62,turn,depth=.81)
            model.box(trim,(8.05,y*.79-.99,TOP+16.98),(9.05,y*.79+.99,TOP+17.61),turn)
        for y in (-2.76,0,2.76):
            model.box(recess,(8.68,y-.57,TOP+14.36),(9.03,y+.57,TOP+16.53),turn)
            model.box(trim,(8.74,y-.79,TOP+14.19),(9.16,y+.79,TOP+14.47),turn)
    model.box(recess,(10.31,-1.28,TOP+5.26),(11.16,1.28,TOP+10.01),base_turn)
    for side in (-1,1):
        model.box(trim,(10.1,side*1.53-.22,TOP+5.20),(11.32,side*1.53+.22,TOP+10.28),base_turn)
        model.box("liberty-trim",(11.16,side*.612-.575,TOP+5.34),(11.19,side*.612+.575,TOP+9.86),base_turn)
        for z in (6.04,8.29):
            model.box("liberty-joint",(11.18,side*.612-.44,TOP+z),(11.22,side*.612+.44,TOP+z+1.17),base_turn)
        model.beam(trim,(11.32,side*2.1,TOP+10.45),(11.32,0,TOP+11.32),.34,base_turn,depth=1.05)
    model.box(trim,(9.78,-2.10,TOP+10.02),(11.64,2.10,TOP+10.45),base_turn)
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
        for y in (13.4, 14.85, 16.30):
            flowering_hedge(model, 19.99,side*y,.861)
        for x in (-19.5, 18.9):
            flowering_hedge(model, x, side * 19.5, 1.26)
        for center in (-17.8, 12.1):
            model.box("liberty-bed", (center-3.7,side*20.1-1.03,TOP-.015),
                      (center+3.7,side*20.1+1.03,TOP+.052))
            for offset in (-2.8,-1.4,0,1.4,2.8):
                planting(model,center+offset,side*20.1,.78+.11*math.cos(offset))
        for y in (6.5,8.0,9.5,11.0):
            planting(model,19.46,side*y,.83)
        lantern(model, 21, side * 4.4, TOP)


def liberty_head(model: Model, m: Matrix) -> None:
    jade, trim, glass = "liberty-copper", "liberty-trim", "liberty-glazing"
    head_pose = (m @ Matrix.Translation((-.33, -.34, 21.07)) @ Matrix.Rotation(math.radians(6), 4, "Z")
                 @ Matrix.Rotation(math.radians(-14), 4, "Y"))
    head = head_pose @ Matrix.Diagonal((1.14, 1.075, 1.24, 1)) @ Matrix.Translation((0, 0, -21.22))
    contour = (
        (19.46, .365, .42, -.20), (20.08, .44, .49, -.164), (20.49, .535, .55, -.105),
        (20.79, .65, .61, .008), (21.04, .766, .689, .029), (21.33, .806, .783, .035),
        (21.69, .855, .885, .023), (21.99, .845, .871, .027), (22.28, .853, .846, .031),
        (22.58, .844, .833, .016), (22.84, .813, .79, -.029), (23.08, .705, .728, -.18),
        (23.29, .44, .49, -.20), (23.40, .09, .095, -.21),
    )

    def face_relief(y: float, z: float) -> float:
        side = abs(y)
        # The long bridge, alae and recessed nostrils meet across the planar midface.
        nose = .233 * math.exp(-((z - 21.904) / .515)**2 - (y / .143)**2)
        nose += .181 * math.exp(-((z - 21.535) / .129)**2 - (y / .167)**2)
        nose += .110 * math.exp(-((z - 21.492) / .101)**2 - ((side - .14) / .081)**2)
        nose -= .054 * math.exp(-((z - 21.477) / .041)**2 - ((side - .112) / .057)**2)
        eye_x = (side - .388) / .235
        eye_height = 22.045 + .018 * eye_x
        eye_fold = max(0., 1 - eye_x**2)
        brow_height = 22.264 + .049 * math.exp(-((side - .422) / .184)**2)
        brow = .108 * math.exp(-((z - brow_height) / .093)**2 - ((side - .405) / .275)**2)
        socket_depth = -.111 * math.exp(-((z - eye_height) / .171)**2 - eye_x**4)
        lids = .147 * eye_fold**1.06 * math.exp(-((z - eye_height) / (.048 + .062 * eye_fold))**2)
        lids += .063 * eye_fold * math.exp(-((z - eye_height - .096 * eye_fold) / .024)**2)
        lids -= .052 * eye_fold * math.exp(-((z - eye_height - .132 * eye_fold) / .030)**2)
        lids += .036 * eye_fold * math.exp(-((z - eye_height + .079 * eye_fold) / .030)**2)
        iris = ((side - .388) / .077)**2 + ((z - eye_height - .023) / .074)**2
        lids -= .033 * math.exp(-((iris - .76) / .35)**2) + .056 * math.exp(-iris * 3.7)
        cheek = .109 * math.exp(-((z - 21.723 + .12 * (side - .56)) / .235)**2 - ((side - .590) / .192)**2)
        cheek -= .022 * math.exp(-((z - 21.364) / .220)**2 - ((side - .574) / .190)**2)
        lips = .103 * math.exp(-((z - 21.237 + .016 * math.cos(y * 19)) / .063)**2 - (y / .281)**4)
        lips += .098 * math.exp(-((z - 21.107) / .071)**2 - (y / .257)**4)
        lips -= .056 * math.exp(-((z - 21.166 + .036 * (side / .31)**2) / .027)**2 - (y / .332)**6)
        chin = .088 * math.exp(-((z - 20.905) / .143)**2 - (y / .319)**2)
        glabella = .074 * math.exp(-((z - 22.25) / .17)**2 - (y / .158)**2)
        return nose + brow + socket_depth + lids + cheek + lips + chin + glabella

    rings = []
    for i, (low, high) in enumerate(pairwise(contour)):
        p0 = Vector(contour[max(0, i - 1)][1:])
        p1, p2 = Vector(low[1:]), Vector(high[1:])
        p3 = Vector(contour[min(len(contour) - 1, i + 2)][1:])
        for j in range(20):
            t = j / 20
            h = low[0] + (high[0] - low[0]) * t
            rx, ry, cx = .5 * (2 * p1 + (p2 - p0) * t
                               + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
                               + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3)
            ring = []
            for k in range(312):
                angle = k * math.tau / 312
                cos = math.cos(angle)
                y = ry * math.sin(angle)
                # A flatter front carries planar cheeks into the rounded temples.
                x = cx + rx * math.copysign(abs(cos)**.77, cos) + face_relief(y, h) * max(0, cos)**.85
                ring.append((x, y, h))
            rings.append(ring)
    model.loft(jade, rings, head)
    for side in (-1, 1):
        # Cut pupils and a dark folded lid give the face a level gaze.
        eye = head @ Matrix.Translation((.747, side*.388, 22.042)) @ Matrix.Rotation(side*.49, 4, "Z")
        sphere(model, trim, (.003, 0, .019), (.043, .082, .085), eye)
        sphere(model, "liberty-glazing", (.038, -.009, .018), (.025, .046, .058), eye)
        lid = []
        for i in range(19):
            t = i/18
            v = math.sin(math.pi*t)
            lid.append(((-.012+.025*v, side*(t-.5)*.435, .015+.068*v+.025*(t-.5)), .008+.008*v,.014))
        sculpted_tube(model, "liberty-lettering", lid, eye)
        sphere(model, jade, (-.07, side * .870, 21.55), (.158, .081, .228), head)
        sphere(model, trim, (.022, side * .916, 21.57), (.058, .023, .095), head)

        # Broad carved waves continue from the part over the temples.
        points = []
        faces = []
        segments, strands = 27, 100
        for i in range(segments + 1):
            v = i / segments
            for j in range(strands + 1):
                u = j / strands
                z_low = 22.87 - .43 * math.sin(u * math.pi / 2)**.85 + .044 * math.sin(9 * u)
                z_high = 23.23 - .26 * u**2
                z = z_low + v * (z_high - z_low)
                y = side * (.010 + .849 * u + .10 * math.sin(v * math.pi) * u**1.8)
                relief = math.sin(v * math.pi)**.68
                ribbing = .018 * math.cos(math.tau * (9 * u + .44 * math.sin(v * 5 + u * 3) + .26 * math.sin(12 * u)))
                x = .822 - .62 * u**2.6 - .22 * v + relief * (.101 + ribbing)
                points.append((x, y, z))
        stride = strands + 1
        for i in range(segments):
            for j in range(strands):
                index = i * stride + j
                quad = (index, index + 1, index + stride + 1, index + stride)
                faces.append(quad if side == 1 else quad[::-1])
        model.solid(jade, points, faces, head, True)
        for j in range(6):
            offset = j * .083
            swept_sculpture(model, jade, [
                ((.37 - offset, side * .828, 22.64 + offset * .14), .111, .129),
                ((.24 - offset, side * .934, 22.29), .133, .143),
                ((.02 - offset, side * .958, 21.98 - offset * .21), .142, .132),
                ((-.12 - offset, side * .882, 21.65 - offset * .47), .131, .135),
                ((-.34 - offset, side * .844, 21.23 - offset * .49), .13, .135),
                ((-.44 - offset, side * .865, 20.88 - offset * .32), .112, .118),
                ((-.54 - offset, side * .775, 20.67 + offset * .03), .054, .074),
            ], head, drapery=.033)
    sphere(model, jade, (-.65, 0, 22.18), (.58, .856, 1.105), head)
    sphere(model, jade, (-.96, 0, 21.43), (.42, .64, .54), head)

    # The oval gallery has twenty-five recessed panes under its overhanging cornice.
    crown = head @ Matrix.Translation((-.096, 0, 22.838)) @ Matrix.Diagonal((.961, .983, .88, 1))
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
        model.beam("liberty-crown-edge", (1.102, 0, .129), (1.167, 0, .51), .072, mullion)
    for level, radius in ((.018, 1.117), (.128,1.145), (.478,1.17), (.553,1.19)):
        for i in range(88):
            a,b = i*math.tau/88,(i+1)*math.tau/88
            model.beam("liberty-crown-edge", (radius*math.cos(a),radius*math.sin(a),level),
                       (radius*math.cos(b),radius*math.sin(b),level),.031,crown)
    for k, length in enumerate((2.64, 3.11, 3.49, 3.82, 3.49, 3.11, 2.64)):
        angle = math.radians(-81 + 27 * k)
        ray = crown @ Matrix.Translation((-.22, 0, .228)) @ Matrix.Rotation(angle, 4, "X")
        base, shoulder = .387, 1.22
        model.solid(jade, [(-.135, -.205, base), (.11, 0, base), (-.135, .205, base), (-.26, 0, base),
                           (-.19, -.205, shoulder), (.135, 0, shoulder), (-.19, .205, shoulder), (-.31, 0, shoulder),
                           (-.38, .02, length)],
                    [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
                     (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8)], ray)


def statue(model: Model, z: float) -> None:
    m = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.radians(27), 4, "Z") @ Matrix.Diagonal((3.03, 3.03, 2.665, 1))
    jade = "liberty-copper"
    profile = (
        (.12, 2.15, 2.34, -.19, .085), (.67, 2.24, 2.42, -.20, .02), (2.5, 2.23, 2.30, -.18, -.09),
        (4.65, 2.09, 2.19, -.07, -.14), (7.15, 1.94, 2.10, .07, -.22), (9.5, 1.80, 2.08, .18, -.20),
        (11.6, 1.70, 1.97, .20, -.07), (13.4, 1.51, 1.81, .13, .14), (15.2, 1.40, 1.75, -.033, .19),
        (16.7, 1.55, 1.82, .015, .10), (18.2, 1.39, 2.18, -.15, -.12), (19.12, 1.18, 1.88, -.26, -.23),
        (19.63, .78, .99, -.311, -.312), (20.04, .566, .65, -.301, -.341), (20.77, .464, .523, -.308, -.318),
    )
    channels = ((-2.95,.27,.19), (-2.22,.263,.159), (-1.65,.12,.16), (-1.23,.20,.18), (-.92,.23,.15),
                (-.481,.116,.16), (-.14,.288,.163), (.34,.264,.161), (.76,.203,.177), (1.31,.28,.162),
                (1.83,.28,.20), (2.33,.21,.172), (2.78,.19,.14))
    # Individual broad folds fan from the shoulder, with a wrapped edge over the leading leg.
    mantle = ((10.34, 5.29, -.77, .117, .61, -.49), (11.84, 4.28, .52, .163, .64, .16),
              (13.03, 4.91, 1.07, .143, .69, .41), (15.04, 3.79, -.69, .134, .71, -.17),
              (16.78, 2.96, -.91, .098, .56, -.33), (17.64, 1.91, .30, .061, .31, .35))
    rings = []
    seam_levels = (4.16, 11.43, 17.1)
    seams: list[list[tuple[float, float, float]]] = [[], [], []]
    for index, (low, high) in enumerate(pairwise(profile)):
        steps = math.ceil((high[0] - low[0]) * 17)
        p0 = Vector(profile[max(0, index - 1)][1:])
        p1, p2 = Vector(low[1:]), Vector(high[1:])
        p3 = Vector(profile[min(len(profile) - 1, index + 2)][1:])
        for j in range(steps):
            u = j / steps
            h = low[0] + (high[0] - low[0]) * u
            rx, ry, cx, cy = .5 * (2 * p1 + (p2-p0)*u + (2*p0-5*p1+4*p2-p3)*u*u
                                   + (-p0+3*p1-3*p2+p3)*u*u*u)
            ring = []
            for i in range(232):
                t = i * math.tau / 232 - math.pi
                front = max(0., math.cos(t))
                vertical = 0.
                for angle, depth, width in channels:
                    drift = .033*h*math.sin(angle*1.82) - .157*math.sin(h*.30+angle*1.63)
                    offset = math.remainder(t-angle-drift, math.tau)
                    vertical += depth*(math.exp(-(offset/width)**2) - .45*math.exp(-((offset-width)/(width*.61))**2))
                    # The bronze skirt pleats split into two narrow returns at the hem.
                    twist = .011*h*math.sin(2*angle)-.018*math.cos(h*.81+angle*3.55)
                    narrow = (offset+width*.62+twist)/(.34*width)
                    vertical += .32*depth*(math.exp(-(narrow-1.45)**2)-math.exp(-narrow*narrow))
                fade = min(1., max(.035, (18.1-h)/12.7))
                folds = vertical*fade*(1-.25*front*math.exp(-((h-11)/5.3)**2))
                for level, slope, bend, depth, width, anchor in mantle:
                    axis = level + slope*math.sin(t) + bend*math.sin(2*t + .3) - .49*math.cos(3*t)
                    distance = (h-axis)/width
                    falloff = math.exp(-(math.remainder(t-anchor,math.tau)/1.31)**4)
                    folds += depth*falloff*(math.exp(-distance*distance)-.29*math.exp(-((distance+.88)/.93)**2))
                # The edge of the mantle winds over the forward knee and gathers at the hip.
                hemline = 7.37 + 3.12*math.sin(t+.43) + .85*math.sin(2*t+.06) - .50*math.cos(3*t)
                for lift, depth, span in ((-.32,-.062,.302),(.04,.112,.362),(.59,.063,.323),
                                          (1.41,.061,.46),(2.32,.069,.48)):
                    run = lift+.079*math.sin(4*t+lift)
                    folds += depth*math.exp(-((h-hemline-run)/span)**2)*(.66+.33*front)
                for k in range(5):
                    angle = -.89+.32*k
                    line = angle-.045*(h-16.6)+.04*math.sin(h*.68+k*.7)
                    pleat = math.remainder(t-line,math.tau)/.059
                    gathers = math.exp(-((h-15.3+.61*k)/2.4)**4)
                    folds += .076*gathers*(math.exp(-pleat*pleat)-.5*math.exp(-((pleat-.97)/.86)**2))
                if front:
                    # The turned neckline and the gathered cloth leave the neck and collarbones open.
                    throat = math.sqrt(t*t + .028**2)
                    neckline = 18.04 + 1.68*min(.99, throat) + .147*math.sin(t)
                    line = (h-neckline)/.245
                    collar = math.exp(-(t/.969)**8)
                    folds += collar*(.107*math.exp(-line*line)-.072*math.exp(-((line-.94)/.70)**2))
                    folds += collar*.043*math.exp(-((h-neckline+.30)/.211)**2)
                    for side in (-1,1):
                        chest = t*side
                        for i in range(3):
                            ridge = .73 + .193*i + (.18+.04*i)*(h-18.8) + .052*math.sin(h*1.83+i)
                            width = .085+.017*i
                            along = math.exp(-((h-18.55+.23*i)/(1.19+.23*i))**4)
                            space = (chest-ridge)/width
                            strength = (.143-.020*i)*along*(1+.075*side)
                            folds += strength*(math.exp(-space*space)-.53*math.exp(-((space-.92)/.76)**2))
                    # Sweeping folds join the mantle to the draped left shoulder.
                    for j in range(4):
                        sash = 13.84 + 1.15*j + (3.56-.47*j)*math.sin(t-.08) + .72*t*t
                        sash += .25*math.cos(3*t+1.3*j)
                        gap = (h-sash) / (.286+.042*j)
                        folds += (.089-.011*j) * math.exp(-((t-.29)/.90)**4) * (
                            math.exp(-gap**2) - .64*math.exp(-((gap+.99)/.81)**2))
                    bust = .106*math.exp(-((h-17.10)/.93)**2-((abs(t)-.46)/.32)**2)
                    folds += bust + .042*math.exp(-((h-19.43)/.32)**2-((abs(t)-.44)/.23)**2)
                # The high sleeve clears the rib cage at the underarm.
                folds -= .076*math.exp(-((h-18.28)/.54)**2-((t+1.29)/.26)**2)
                knee = .16*math.exp(-((h-9.2)/2.5)**2-((t-.43)/.44)**2)
                hem = (.077*math.sin(t*7+.81)+.063*math.sin(t*11)+.40*math.exp(-((t-.54)/.55)**2))
                radius = .971 + folds + knee
                point = (cx+rx*radius*math.cos(t), cy+ry*radius*math.sin(t), h+hem*math.exp(-h*.48))
                ring.append(point)
            rings.append(ring)
            for seam, level in zip(seams,seam_levels,strict=True):
                if h <= level:
                    seam[:] = ring
    model.loft(jade, rings, m, part="liberty-garment")
    for ring in seams:
        # Thin lap joins appear only in short runs where the hammered sheets overlap.
        for start, stop in ((20, 46),(142, 161),(201,222)):
            for p0,p1 in pairwise(ring[start:stop]):
                a0,b0 = Vector(p0),Vector(p1)
                relief = Vector((.008*math.copysign(1,a0.x),.008*math.copysign(1,a0.y),.015))
                model.beam("liberty-joint",a0+relief,b0+relief,.016,m)

    sphere(model, jade, (1.92, .91, .36), (1.073, .472, .32), m)
    sphere(model, jade, (1.26, -.99, .31), (1.05, .47, .27), m)
    for i in range(5):
        length = .295 - .030*i
        sphere(model, jade, (2.87+.10*math.sin(i*.77), .62+i*.145, .33), (length, .082, .133), m)
    for i in range(4):
        sphere(model, jade, (2.09+.077*math.sin(i), -1.25+i*.131, .26), (.206,.079,.117), m)
    # Rolled soles and sandal straps follow the instep under the raised hem.
    for x, y, reach in ((1.93,.91,1.344), (1.32,-1.01,1.117)):
        sandal = m @ Matrix.Translation((x,y,0))
        model.loft("liberty-trim", [[(reach*r*math.cos(t),.535*r*math.sin(t)*(1+.045*math.cos(t)), z)
                                    for t in (j*math.tau/56 for j in range(56))]
                                   for z,r in ((.00,.94),(.057,1.),(.14,1.),(.188,.96))], sandal)
    for j in range(2):
        strap = []
        for i in range(27):
            a = i*math.pi/26
            strap.append(((2.39+.25*math.cos(a)*(-1)**j, .91-.485*math.cos(a),
                           .246+.42*math.sin(a)+.044*j),.07,.062))
        sculpted_tube(model,"liberty-crown-edge",strap,m)
    for i in range(4):
        link = m @ Matrix.Translation((1.85+i*.64, -1.67+.19*math.sin(i*1.8), .15)) @ Matrix.Rotation(i*math.pi/2, 4, "X")
        for j in range(10):
            a, b = j*math.tau/10, (j+1)*math.tau/10
            model.beam("copperdark", (.36*math.cos(a), .22*math.sin(a), 0),
                       (.36*math.cos(b), .22*math.sin(b), 0), .092, link)

    liberty_head(model, m)
    swept_sculpture(model, jade, [
        ((-.23,-1.58,18.35), .76,.83), ((-.13,-1.93,19.02), .814,.795),
        ((.021,-2.15,19.68), .735,.756), ((.15,-2.30,20.23), .638,.672),
        ((.31,-2.49,20.88), .544,.558), ((.456,-2.68,21.58), .476,.489),
        ((.53,-2.79,21.95), .464,.466), ((.57,-2.90,22.37), .465,.464),
        ((.64,-3.09,22.92), .501,.459), ((.654,-3.26,23.69), .441,.398),
        ((.66,-3.46,24.54), .377,.346), ((.607,-3.552,25.39), .324,.289),
        ((.60,-3.58,25.88), .352,.32),
    ], m, drapery=.141, cloth_end=21.37, part="liberty-garment")
    liberty_torch(model, m @ Matrix.Translation((.62, -3.58, 0)))

    swept_sculpture(model, jade, [
        ((-.27, 1.51, 18.52), .70, .73), ((-.09, 2.17, 18.35), .76, .728),
        ((.11, 2.72, 17.73), .675, .646), ((.45, 3.11, 16.57), .568, .534),
        ((.89, 3.29, 15.46), .557, .519), ((1.41, 3.14, 15.57), .49, .44),
        ((1.68, 2.79, 15.65), .381, .358), ((1.82, 2.59, 15.77), .329, .321),
    ], m, drapery=.085, part="liberty-garment")
    tablet = (m @ Matrix.Translation((1.28, 2.94, 17.56)) @ Matrix.Rotation(-.39, 4, "Y")
              @ Matrix.Rotation(.07, 4, "Z") @ Matrix.Rotation(-.31, 4, "X"))
    sphere(model, jade, (.09, .48, -1.83), (.296, .412, .26), tablet)
    book = tablet @ Matrix.Rotation(-math.pi/2, 4, "Y")
    model.prism(jade, [(-2.03, -1.25), (1.61, -1.25), (1.69, -.91), (2.03, -.78),
                      (2.03, .78), (1.69, .91), (1.61, 1.25), (-2.03, 1.25)],
                -.22, .22, book, part="liberty-tablet")
    model.box("liberty-trim", (.208, -1.09, -1.88), (.244, 1.09, 1.53), tablet, part="liberty-tablet-face")
    for k in range(4):
        y = .226 + .165 * k
        reach = .095 * math.sin((k + .5) * math.pi / 4)
        swept_sculpture(model, jade, [
            ((.17, y, -1.94), .099, .103), ((.277, y, -1.80), .095, .092),
            ((.283, y, -1.62 + reach), .080, .082), ((.252, y, -1.55 + reach), .058, .064),
        ], tablet)
    sphere(model, jade, (.249, .85, -1.78), (.115, .13, .23), tablet)
    for level, line, size in ((.63, "JULY IV", .487), (-.01, "MDCCLXXVI", .304)):
        lettering = bpy.data.curves.new("tablet inscription", "FONT")
        assert isinstance(lettering, bpy.types.TextCurve)
        lettering.body = line
        lettering.align_x = "CENTER"
        lettering.size = size
        lettering.extrude = .015
        lettering.bevel_depth = .003
        lettering.materials.append(MATERIALS["liberty-lettering"])
        inscription = bpy.data.objects.new("tablet inscription", lettering)
        scene = bpy.context.scene
        assert scene is not None
        scene.collection.objects.link(inscription)
        # Bake the lettering in tablet space so nonuniform sprite scaling preserves its plane.
        graph = bpy.context.evaluated_depsgraph_get()
        letters = bpy.data.meshes.new_from_object(inscription.evaluated_get(graph))
        assert letters is not None and letters.polygons
        letters.transform(tablet @ Matrix(((0, 0, 1, .263), (1, 0, 0, 0), (0, 1, 0, level), (0, 0, 0, 1))))
        bpy.data.objects.remove(inscription, do_unlink=True)
        scene.collection.objects.link(bpy.data.objects.new(line, letters))


def swept_sculpture(model: Model, mat: str, sections, m: Matrix, drapery: float = 0.,
                part: str | None = None, cloth_end: float | None = None) -> None:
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
        cloth = drapery if cloth_end is None else drapery * min(1., max(0., (cloth_end-z)/.64))
        for k in range(56):
            angle = math.tau * k / 56
            twist = angle + z * .3
            folds = cloth * (.48 * math.cos(5 * twist) + .29 * math.cos(8 * twist + .7) + .23 * math.cos(z * 7 + angle))
            radial = frame @ Vector((math.cos(angle),math.sin(angle),0))
            drape = 0.
            if cloth_end is not None:
                cuff = z-cloth_end + .23*math.sin(angle) + .07*math.sin(2*angle)
                folds += .073*math.exp(-(cuff/.126)**2) - .025*math.exp(-((cuff-.15)/.091)**2)
                lower_edge = max(0.,-radial.z)
                sag = max(0.,1-((z-cloth_end+1.57)/1.26)**2)**1.25
                drape = .24*sag*lower_edge**1.72
                for lift in (.59, 1.28):
                    pleat = cuff + lift + .294*math.cos(angle+lift)
                    folds += (.086*math.exp(-(pleat/.151)**2) - .051*math.exp(-((pleat-.18)/.111)**2))
            section = frame @ Vector(((width + folds) * math.cos(angle), (depth + folds) * math.sin(angle), 0))
            ring.append(Vector((x,y,z-drape)) + section)
        rings.append(ring)
    model.loft(mat, rings, m, part=part)


def liberty_torch(model: Model, wrist: Matrix) -> None:
    jade, trim, gilt = "liberty-copper", "liberty-trim", "liberty-gilt"
    sphere(model, jade, (-.018, .003, 25.94), (.393, .425, .48), wrist)
    for j in range(4):
        y = -.285 + j * .176
        swept_sculpture(model, jade, [
            ((.125, y, 25.68), .106, .119), ((.295, y, 25.79), .109, .119),
            ((.395, y, 25.98), .105, .101), ((.392, y+.013, 26.145), .104, .102),
            ((.315, y+.021, 26.261), .095, .092), ((.218, y+.025, 26.309), .083, .084),
        ], wrist)
    swept_sculpture(model, jade, [
        ((-.061,.318,25.77),.201,.188), ((.093,.333,26.082),.181,.163),
        ((.188,.294,26.307),.155,.151), ((.319,.151,26.367),.125,.136),
        ((.351,.035,26.306),.109,.098),
    ], wrist)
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
    # A perforated guard surrounds the gilt flame.
    for k in range(24):
        a = k*math.tau/24
        radial = wrist @ Matrix.Rotation(a, 4, "Z")
        model.frustum(trim, (.811,0), 28.32, 28.81, .031,.025,10,radial)
        for h in (28.52,28.788):
            model.beam(jade,(.811,-.109,h),(.811,.109,h),.046,radial)
        if not k%2:
            sphere(model, "liberty-crown-edge", (.811,0,28.81),(.051,.051,.064),radial)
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
    swept_sculpture(model, gilt, [
        ((-.29, -.26, 28.77), .281, .252), ((-.46, -.34, 29.08), .225, .188),
        ((-.56, -.42, 29.55), .172, .127), ((-.51, -.53, 29.93), .103, .077),
        ((-.32, -.61, 30.30), .018, .02),
    ], wrist)
    swept_sculpture(model, gilt, [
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
    material("court-joint", "#817a67", rough=.93, grain=2)
    for i, shade in enumerate(("#a8a28f","#b8ad96","#a29d90","#c2b9a2","#998b76")):
        aged_masonry(f"court-sett-{i}",shade,"#777364",grain=1.5)
    for name,color in (("pot-clay","#ab603f"),("pot-band","#c88a68"),("pot-soil","#524636"),
                       ("citrus-branch","#5e5140"),("citrus-leaf","#517c3b"),("citrus-shade","#314f32"),
                       ("citrus-fruit","#f4aa27"),("citrus-ripe","#d67924")):
        material(name,color,rough=.72 if name.startswith("pot") else .59,vary=.24,grain=1.8)
    plinth(model,23,"paving")
    model.box("court-joint",(-22.52,-22.52,TOP-.06),(22.52,22.52,TOP+.006))
    rng = random.Random(1064)
    pitch = 1.18
    for j in range(38):
        y = (j-18.5)*pitch
        for i in range(39):
            x = (i-19+.42*(j%2))*pitch
            if abs(x)>21.95 or x*x+y*y < 10.37**2:
                continue
            u,v = rng.uniform(.52,.565),rng.uniform(.52,.566)
            mat = f"court-sett-{rng.choices((0,1,2,3,4),(4,2,5,2,1))[0]}"
            model.prism(mat,[(x-u,y-v+.08),(x+u-.085,y-v),(x+u,y-v+.05),
                             (x+u-.02,y+v),(x-u+.06,y+v),(x-u,y+v-.07)],
                        TOP-.02,TOP+rng.uniform(.018,.060))
    def sector(r0: float, r1: float, start: float, end: float):
        return [(r*math.cos(q),r*math.sin(q)) for r,q in ((r0,start),(r1,start),(r1,end),(r0,end))]

    for k in range(96):
        a,b = k*math.tau/96,(k+.984)*math.tau/96
        model.prism("pisa-trim",sector(10.05,10.51,a,b),TOP+.020,TOP+.103)
        model.prism("pisa-green",sector(10.51,10.77,a,b),TOP+.026,TOP+.074)
    # Cosmatesque pavement. Cut the lozenges and borders separately to keep
    # the contrasting stone joints visible when the tower casts a shadow.
    aged_masonry("porphyry","#984c3a","#553632",grain=2.6,veins=.9)
    aged_masonry("serpentine","#395e55","#203834",grain=3.1,veins=.78)
    for k in range(64):
        a,b = k*math.tau/64,(k+.985)*math.tau/64
        for low,high,mat in ((16.47,16.72,"serpentine"),(16.74,17.06,"pisa-trim"),
                             (17.08,18.49,"serpentine"),(18.51,18.84,"pisa-trim"),
                             (18.86,19.08,"porphyry")):
            model.prism(mat,sector(low,high,a,b),TOP+.046,TOP+.102)
        turn = Matrix.Rotation((a+b)*.5,4,"Z") @ Matrix.Translation((17.78,0,TOP))
        for r,h,mat in ((.703,.125,"pisa-trim"),(.48,.145,"porphyry" if k%2 else "serpentine")):
            model.prism(mat,[(-r,0),(0,-r*1.20),(r,0),(0,r*1.20)],.09,h,turn)
    for i in range(4):
        frame = Matrix.Rotation(i*math.pi/2,4,"Z")
        for j in range(32):
            y = -21.65+j*1.353
            model.box("serpentine",(21.54,y,TOP+.03),(21.93,y+1.31,TOP+.109),frame)
            model.box("pisa-trim",(21.95,y,TOP+.03),(22.36,y+1.31,TOP+.12),frame)
        x,y,_ = frame @ Vector((17.61,17.61,0))
        citrus_planter(model,x,y,1.19-.10*(i==0),rng)
        for t in range(9):
            angle = math.pi*.5*t/8
            x,y,_ = frame @ Vector((17.6+2.52*math.cos(angle),17.6+2.52*math.sin(angle),0))
            flowering_hedge(model,x,y,.77+.11*math.sin(3*t))
        x,y,_ = frame @ Vector((20.45,12.51,0))
        lantern(model,x,y,TOP+.08)
    for x,y,angle in ((20.14,-9.56,1.57),(-20.14,9.56,1.57),(9.56,20.14,0.),(-9.56,-20.14,0.)):
        frame = Matrix.Translation((x,y,TOP)) @ Matrix.Rotation(angle,4,"Z")
        for end in (-1,1):
            model.box("pisa-stone", (end*.91-.17,-.28,.05),(end*.91+.17,.28,.51),frame)
        model.box("pisa-trim",(-1.27,-.34,.50),(1.27,.34,.64),frame)
        for j in range(3):
            model.beam("pisa-green",(-1.07,-.27+.22*j,.647),(1.07,-.27+.22*j,.647),.022,frame)


def aged_masonry(name: str, color: str, shadow: str, *, grain: float, blocks: float = 0,
                 veins: float = 0, rough: float = .72) -> None:
    material(name, color, rough=rough, grain=grain, vary=.28, blocks=blocks)
    weather_surface(name, shadow, grain*.70, .45, .115 if blocks else .058)
    if not veins:
        return
    tree = MATERIALS[name].node_tree
    assert tree
    nodes, link = tree.nodes, tree.links.new
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    assert shader.inputs and shader.inputs["Base Color"].links
    original = shader.inputs["Base Color"].links[0].from_socket
    assert original is not None
    coordinates = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    assert isinstance(wave, bpy.types.ShaderNodeTexWave) and wave.inputs and wave.outputs
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    socket(wave.inputs, "Scale").default_value = veins
    socket(wave.inputs, "Distortion").default_value = 8.8
    socket(wave.inputs, "Detail").default_value = 4.1
    socket(wave.inputs, "Detail Scale").default_value = 1.24
    link(coordinates.outputs["Object"], wave.inputs["Vector"])
    cutoff = nodes.new("ShaderNodeMapRange")
    socket(cutoff.inputs, "From Min").default_value = .929
    socket(cutoff.inputs, "From Max").default_value = .999
    socket(cutoff.inputs, "To Max").default_value = .41
    link(socket(wave.outputs, "Fac"), cutoff.inputs["Value"])
    tint = nodes.new("ShaderNodeMixRGB")
    socket(tint.inputs, "Color2").default_value = linear(shadow)
    link(cutoff.outputs[0], tint.inputs[0])
    link(original, tint.inputs[1])
    link(tint.outputs[0], shader.inputs["Base Color"])


def citrus_planter(model: Model,x: float,y: float,size: float,rng: random.Random) -> None:
    frame = Matrix.Translation((x,y,TOP+.055)) @ Matrix.Diagonal((size,size,size,1))
    for lo,hi,r0,r1,mat in ((0,.14,.74,.82,"pot-band"),(.14,.31,.82,.86,"pot-clay"),
                            (.31,.88,.86,1.14,"pot-clay"),(.88,1.27,1.14,1.28,"pot-clay"),
                            (1.27,1.45,1.28,1.34,"pot-band"),(1.45,1.52,1.34,1.29,"pot-clay")):
        model.frustum(mat,(0,0),lo,hi,r0,r1,32,frame)
    for z,r in ((.42,.922),(1.17,1.26)):
        model.frustum("pot-band",(0,0),z,z+.073,r,r+.014,48,frame)
    for i in range(24):
        radial = frame @ Matrix.Rotation(i*math.tau/24,4,"Z")
        model.beam("pot-band",(.92,0,.49),(1.20,0,1.105),.074,radial)
    model.frustum("pot-soil",(0,0),1.49,1.527,1.19,1.19,32,frame)
    sculpted_tube(model,"citrus-branch",[((0,0,1.4),.163,.146),((.09,.02,2.3),.133,.106),
                   ((-.06,.10,3.28),.088,.072),((.11,.20,4.72),.033,.022)],frame)
    for i in range(10):
        a = i*2.4+rng.uniform(-.2,.2)
        d = Vector((math.cos(a),math.sin(a),0))
        origin = Vector((0,0,2.71+.19*(i%3)))+.15*d
        end = Vector((0,0,3.99+.52*(i%3)))+(.89+.13*math.cos(i*2))*d
        sculpted_tube(model,"citrus-branch",[(origin,.082,.066),((end+origin)/2,.048,.037),(end,.019,.014)],frame)
        for j in range(39):
            q = rng.uniform(0,math.tau)
            r = rng.uniform(.03,.80)
            point = end+Vector((r*math.cos(q),r*math.sin(q),rng.uniform(-.25,.66)))
            out = Vector((math.cos(q)*.55,math.sin(q)*.55,rng.uniform(-.22,.20)))
            edge = Vector((-out.y*.38,out.x*.38,.020))
            model.solid("citrus-leaf" if (i+j)%3 else "citrus-shade",
                        [point,point+.42*out+edge,point+out,point+.42*out-edge,point+.56*out+Vector((0,0,.038))],
                        [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],frame)
        for j in range(3):
            q = math.tau*j/3+.42*i
            centre = end+Vector((.43*math.cos(q),.43*math.sin(q),-.14+.25*j))
            r = rng.uniform(.134,.221)
            sphere(model,"citrus-ripe" if (j+i)%3 else "citrus-fruit",centre,(r,r,r*.96),frame)


def lathe_section(model: Model, mat: str, rings, transform: Matrix) -> None:
    sides = len(rings[0])
    points = [point for row in rings for point in row]
    faces = [(n*sides+i,n*sides+(i+1)%sides,(n+1)*sides+(i+1)%sides,(n+1)*sides+i)
             for n in range(len(rings)-1) for i in range(sides)]
    model.solid(mat, points, faces, transform, smooth=True)


def pisa_profile(model: Model, mat: str, profile, transform: Matrix, sides: int = 96) -> None:
    rings = [[(r*math.cos(i*math.tau/sides),r*math.sin(i*math.tau/sides),z)
              for i in range(sides)] for r,z in profile]
    lathe_section(model,mat,rings,transform)


def pisa_radial_stone(model: Model, mat: str, outline, front: float, depth: float, transform: Matrix) -> None:
    points = [(math.sqrt(rad*rad-(u*rad/front)**2),u*rad/front,z)
              for rad in (front,front-depth) for u,z in outline]
    n = len(outline)
    faces = [tuple(range(n)),tuple(reversed(range(n,n*2)))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    model.solid(mat,points,faces,transform)


def pisa_column(model: Model, radius: float, lower: float, spring: float, frame: Matrix, thick: float) -> None:
    model.frustum("pisa-trim",(radius,0),lower,lower+.11,thick*1.58,thick*1.58,18,frame)
    model.frustum("pisa-stone",(radius,0),lower+.1,lower+.29,thick*1.54,thick*.99,20,frame)
    model.frustum("pisa-vein",(radius,0),lower+.27,spring-.29,thick,thick*.81,24,frame)
    model.frustum("pisa-green",(radius,0),spring-.33,spring-.28,thick,thick,16,frame)
    model.frustum("pisa-trim",(radius,0),spring-.29,spring+.015,thick*.88,thick*1.55,16,frame)
    model.box("pisa-stone",(radius-thick*1.46,-thick*1.54,spring-.03),
                          (radius+thick*1.45,thick*1.54,spring+.107),frame)
    for y in (-.89,.89):
        sphere(model,"pisa-trim",(radius+thick*.53,y*thick,spring-.083),
               (thick*.63,thick*.61,thick*.58),frame)


def pisa_arcade(model: Model, frame: Matrix, floor: float, top: float, r: float, bays: int, level: int) -> None:
    spring = top-(1.29 if level else 1.88)
    edge = r*math.sin(math.pi/bays)+.018
    opening = edge*(.756 if level else .69)
    outer = edge*.94
    for b in range(bays):
        turn = frame @ Matrix.Rotation((b+.20)*math.tau/bays,4,"Z")
        # A solid curved spandrel above, with separate full-depth wedge stones below it.
        samples = [-edge,*(-outer*math.cos(math.pi*k/14) for k in range(15)),edge]
        for k,(u,v) in enumerate(pairwise(samples)):
            bottom_a = spring+1.26*math.sqrt(max(0,outer*outer-u*u))
            bottom_b = spring+1.26*math.sqrt(max(0,outer*outer-v*v))
            pisa_radial_stone(model,"pisa-stone" if (b+level+k)%6 else "pisa-vein",
                             [(u,bottom_a),(v,bottom_b),(v,top),(u,top)],r,.49,turn)
        for k in range(13):
            a,c = math.pi*(k+.023)/13,math.pi*(k+.977)/13
            outline=[(rr*math.cos(t),spring+1.26*rr*math.sin(t)) for rr,t in
                      ((opening,a),(outer,a),(outer,c),(opening,c))]
            mat="pisa-green" if not level and k in (2,7,10) else "pisa-trim" if k%5 else "pisa-vein"
            pisa_radial_stone(model,mat,outline,r+.068,.62,turn)
        column = turn @ Matrix.Rotation(math.pi/bays,4,"Z")
        pisa_column(model,r-.158,floor,spring,column,.200 if level else .285)
        if level == 0:
            for j in range(4):
                mat = "pisa-green" if j in (1,3) else "pisa-stone"
                model.box(mat,(r-.47,-opening*.83,floor+.39+1.01*j),
                          (r-.36,opening*.83,floor+.60+1.01*j),turn)
            if b%4 == 1:
                ornate = turn @ Matrix.Translation((r-.311,0,spring-.93)) @ Matrix.Rotation(math.pi/4,4,"X")
                model.box("pisa-green",(-.035,-.43,-.43),(.026,.43,.43),ornate)
                model.box("pisa-trim",(.026,-.28,-.28),(.044,.28,.28),ornate)
            if b == 2:
                model.box("pisa-timber",(r-.33,-.67,floor+.08),(r-.16,.67,floor+3.81),turn)
                for j in range(7):
                    y = .18*(j-3)
                    model.beam("bell-lip",(r-.126,y,floor+.14),(r-.126,y,floor+3.72),.027,turn)
        elif (b+level)%7 == 0:
            model.box("pisa-recess",(r-1.54,-.16,floor+.91),(r-1.43,.16,floor+3.00),turn)


def pisa(model: Model) -> None:
    for name,color,shadow,veins,blocks in (
        ("pisa-stone","#d5cbb5","#877d72",.29,0),
        ("pisa-trim","#e3d8bc","#9b8d7b",.36,0),
        ("pisa-vein","#c4baa5","#786d65",.45,0),
        ("pisa-green","#606b63","#444e45",.24,0),
        ("pisa-recess","#8d806c","#5c5449",0,.71),
        ("pisa-gallery","#9b8974","#605747",0,.58),
    ):
        aged_masonry(name,color,shadow,grain=1.55,veins=veins,blocks=blocks,rough=.71)
    material("pisa-bell","#6e4e39",rough=.35,metal=.53,vary=.24,grain=2.4)
    material("bell-lip","#d59249",rough=.35,metal=.54,vary=.18)
    material("pisa-timber","#635044",rough=.75,bands=.52,vary=.24,grain=1.7)
    weather_surface("pisa-bell","#486355",1.83,.46,.039)
    pisa_court(model)
    for a,b,r0,r1,mat in ((-.11,.12,10.60,10.60,"pisa-vein"),(.12,.32,10.41,10.37,"pisa-trim"),
                          (.32,.47,10.17,10.10,"pisa-green"),(.47,.77,10.04,9.92,"pisa-stone"),
                          (.77,1.04,9.74,9.45,"pisa-trim")):
        model.frustum(mat,(0,0),TOP+a,TOP+b,r0,r1,96)
    tilt = Quaternion(Vector((1,1,0)).normalized(),math.radians(-13)).to_matrix().to_4x4()
    tower = Matrix.Translation((0,0,TOP+.9)) @ tilt @ Matrix.Diagonal((1.32,1.32,.823,1))
    # The four props meet actual column shafts and leave the door clear.
    material("pisa-oak","#956c43",rough=.69,bands=.52,grain=1.1,vary=.31)
    for i in range(4):
        angle = (i+.70)*math.tau/16
        column = tower @ Matrix.Rotation(angle,4,"Z")
        model.box("pisa-oak",(7.23,-.26,3.71),(7.58,.26,4.84),column)
        anchor = column @ Vector((7.49,0,4.29))
        frame = Matrix.Rotation(math.atan2(anchor.y,anchor.x),4,"Z")
        head = frame.inverted() @ anchor
        model.box("pisa-oak",(13.56,-.30,TOP+.02),(15.6,.30,TOP+.28),frame)
        toe = Vector((14.94,0,TOP+.27))
        model.beam("pisa-oak",toe,head,.34,frame)
        for begin in (.04,.87):
            model.beam("bronze",toe.lerp(head,begin),toe.lerp(head,begin+.05),.388,frame)
        model.beam("pisa-oak",(13.82,0,TOP+.26),toe.lerp(head,.22),.18,frame)
    bands = (0.,10.15,16.57,22.95,29.23,35.39,41.44,47.36)
    for j,(a,b) in enumerate(pairwise(bands)):
        r = 7.27-.047*j
        core = r-(.58 if j==0 else 1.73)
        model.frustum("pisa-gallery" if j else "pisa-stone",(0,0),a-.56,b,
                      core,core-.018,90,tower)
        floor = a+(.74 if j==0 else .38)
        arch_top = b-.50
        pisa_arcade(model,tower,floor,arch_top,r,16 if j==0 else (27 if j<4 else 26),j)
        model.frustum("pisa-stone",(0,0),a+.096,floor,r+.13,r+.13,96,tower)
        for lo,hi,dr,mat in ((-.51,-.38,.080,"pisa-vein"),(-.38,-.24,.216,"pisa-trim"),
                             (-.25,-.16,.235,"pisa-green"),(-.16,-.07,.278,"pisa-trim"),
                             (-.08,.028,.248,"pisa-stone"),(.031,.119,.143,"pisa-vein")):
            model.frustum(mat,(0,0),b+lo,b+hi,r+dr,r+dr,96,tower)
    z = bands[-1]
    model.frustum("pisa-gallery",(0,0),z-.1,z+.31,6.70,6.68,96,tower)
    for i in range(38):
        frame = tower @ Matrix.Rotation(i*math.tau/38,4,"Z")
        model.frustum("pisa-trim",(6.64,0),z+.31,z+1.03,.103,.078,12,frame)
        model.beam("pisa-vein",(6.64,-.57,z+1.04),(6.64,.57,z+1.04),.101,frame)
    pisa_arcade(model,tower,z+.43,z+5.68,4.60,10,5)
    for lo,hi,r0,r1,mat in ((.21,.46,4.71,4.71,"pisa-trim"),(5.65,5.82,4.60,4.78,"pisa-stone"),
                            (5.81,6.01,4.78,4.84,"pisa-trim"),(6.01,6.11,4.82,4.79,"pisa-green"),
                            (6.12,6.49,4.70,4.40,"pisa-trim"),(6.49,7.21,4.31,4.04,"pisa-stone"),
                            (7.20,7.35,4.05,4.04,"pisa-trim")):
        pisa_profile(model,mat,((r0,z+lo),(r1,z+hi),(r1-.48,z+hi),(r0-.48,z+lo),(r0,z+lo)),tower)
    for i,r in enumerate((1.03,.88,.72,.98,.82,1.11,.60)):
        anchor=.25+i*math.tau/7
        frame=tower @ Matrix.Rotation(anchor,4,"Z")
        x=2.58
        start=z+1.41+.23*(i%3)
        cross=z+4.56
        model.beam("pisa-timber",(x,-1.47,cross),(x,1.47,cross),.207,frame)
        model.beam("bronze",(x,0,start-.10),(x,0,cross),.116,frame)
        profile=((1,0),(.89,.19),(.75,.40),(.59,.85),(.54,1.2),(.40,1.47),(.25,1.56),
                 (.22,1.54),(.38,1.36),(.45,1.11),(.48,.83),(.67,.34),(.83,.10),(.87,0),(1,0))
        rings = [[(x+scale*r*math.cos(k*math.tau/36),scale*r*math.sin(k*math.tau/36),start+h*r)
                  for k in range(36)] for scale,h in profile]
        for j,(first,last) in enumerate(pairwise(rings)):
            lathe_section(model,"bell-lip" if j in (0,4,13) else "pisa-bell",(first,last),frame)
        sphere(model,"pisa-bell",(x,0,start-.085),(.122,.122,.185),frame)
    model.finish({"pisa-stone":.027,"pisa-trim":.024,"pisa-vein":.021})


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

            def rachis(t, span=span, out=out, up=up, tier=tier):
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


def sphinx_masonry(model, body, frame, rng):
    tones = ("sphinx-course-gold", "sphinx-course-warm", "sphinx-course-pale", "sphinx-course-gold")
    layers = (.36,.92,1.62,2.23,2.88,3.52,4.21,4.86,5.54)
    for side in (-1, 1):
        for level, (floor, top) in enumerate(pairwise(layers)):
            x = -17.6+level*.22
            while x < 6.2:
                end = min(6.54, x+rng.uniform(1.48,3.52))
                if end-x < .45:
                    break
                offset = rng.uniform(.04,.16)
                phase = rng.uniform(0,math.tau)
                vertices = []
                for v in (0,.13,.35,.65,.88,1):
                    for col in range(9):
                        t = col/8
                        xx = x+.055+(end-x-.114)*t
                        width,height,center = interpolate_section(body,xx)
                        z = floor+.035+(top-floor-.079)*v
                        z += .07*math.sin(xx*.53+level*.63)+.034*math.sin(9*t+phase)
                        angle = math.asin(min(.955,max(-.875,(z-center)/height)))
                        theta = angle if side == 1 else math.pi-angle
                        y = width*math.cos(angle)**.79*sphinx_body_ripple(xx,theta,z)
                        roundover = math.sin(v*math.pi)**.54 * math.sin(t*math.pi)**.32
                        relief = -.018+(.18+offset)*roundover+.029*math.cos(t*9+phase)
                        vertices.append((xx,side*(y+relief),min(z,center+height*.955)))
                faces = []
                for row in range(5):
                    for col in range(8):
                        i = row*9+col
                        face = (i,i+1,i+10,i+9)
                        if vertices[i+9][2]-vertices[i][2] < .022:
                            continue
                        faces.append(face if side == -1 else tuple(reversed(face)))
                if faces:
                    model.solid(rng.choice(tones),vertices,faces,frame,smooth=True)
                x = end


def sphinx_body_ripple(x,theta,z):
    sediment = .071*math.sin(z*4.5+.23*math.cos(x*.68))+.039*math.sin(z*6.8-x*.29)
    chips = .013*math.sin(x*3.13+theta*9)+.018*math.cos(theta*14-x*1.21)
    return 1+sediment+chips


def sphinx_surface(name, *, sand=False, intensity=.55):
    tree = MATERIALS[name].node_tree
    assert tree is not None
    nodes = tree.nodes
    surface = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    coords = next(node for node in nodes if node.type == "TEX_COORD")
    wave = nodes.new("ShaderNodeTexWave")
    assert isinstance(wave, bpy.types.ShaderNodeTexWave) and wave.inputs and wave.outputs
    wave.wave_type = "BANDS"
    wave.bands_direction = "X" if sand else "Z"
    socket(wave.inputs, "Scale").default_value = .74 if sand else 1.05
    socket(wave.inputs, "Distortion").default_value = 13.7 if sand else 4.90
    socket(wave.inputs, "Detail").default_value = 3.2 if sand else 4.1
    socket(wave.inputs, "Detail Scale").default_value = .48 if sand else .86
    stretch = nodes.new("ShaderNodeVectorMath")
    assert isinstance(stretch, bpy.types.ShaderNodeVectorMath) and stretch.inputs and stretch.outputs
    stretch.operation = "MULTIPLY"
    socket(stretch.inputs, "Vector_001").default_value = (1.13,.22,.18) if sand else (.30,.27,1)
    tree.links.new(coords.outputs["Object"],stretch.inputs[0])
    tree.links.new(stretch.outputs[0],wave.inputs["Vector"])
    colors = nodes.new("ShaderNodeValToRGB")
    assert isinstance(colors, bpy.types.ShaderNodeValToRGB) and colors.color_ramp and colors.inputs and colors.outputs
    ramp = colors.color_ramp
    ramp.elements[0].position = .06
    ramp.elements[0].color = (.59,.44,.30,1) if not sand else (.76,.63,.43,1)
    ramp.elements[1].position = .73
    ramp.elements[1].color = (1.0,.93,.79,1)
    ramp.elements.new(.34).color = (.89,.76,.60,1)
    tree.links.new(socket(wave.outputs, "Fac"),colors.inputs[0])
    layer = nodes.new("ShaderNodeMixRGB")
    assert isinstance(layer, bpy.types.ShaderNodeMixRGB) and layer.inputs and layer.outputs
    layer.blend_type = "MULTIPLY"
    dry = nodes.new("ShaderNodeTexNoise")
    socket(dry.inputs, "Scale").default_value = .44 if sand else .67
    socket(dry.inputs, "Detail").default_value = 4.0
    tree.links.new(coords.outputs["Object"],dry.inputs["Vector"])
    discontinuity = nodes.new("ShaderNodeMapRange")
    socket(discontinuity.inputs, "From Min").default_value = .24
    socket(discontinuity.inputs, "From Max").default_value = .69
    socket(discontinuity.inputs, "To Min").default_value = intensity*.18
    socket(discontinuity.inputs, "To Max").default_value = intensity
    tree.links.new(dry.outputs["Fac"],discontinuity.inputs["Value"])
    tree.links.new(discontinuity.outputs[0],layer.inputs[0])
    assert surface.inputs and surface.inputs["Base Color"].links and surface.inputs["Normal"].links
    base = surface.inputs["Base Color"].links[0].from_socket
    normal = surface.inputs["Normal"].links[0].from_socket
    assert base is not None and normal is not None
    tree.links.new(base, layer.inputs[1])
    tree.links.new(colors.outputs["Color"],layer.inputs[2])
    tree.links.new(layer.outputs[0],surface.inputs["Base Color"])
    grooves = nodes.new("ShaderNodeBump")
    socket(grooves.inputs, "Strength").default_value = .22 if sand else .33*intensity
    socket(grooves.inputs, "Distance").default_value = .077 if sand else .093*intensity
    tree.links.new(normal, grooves.inputs["Normal"])
    tree.links.new(socket(wave.outputs, "Fac"),grooves.inputs["Height"])
    tree.links.new(grooves.outputs[0],surface.inputs["Normal"])


def sphinx_cloth(model: Model, frame: Matrix) -> None:
    # The nemes flares behind the ears. Its two ends fold forward onto the chest.
    shell = (
        (4.9, -.17, 1.74, 2.80), (6.6, -.26, 2.22, 3.38),
        (9.0, -.59, 2.69, 4.01), (10.8, -.82, 3.03, 4.56),
        (12.1, -.85, 3.16, 4.30), (14.0, -.38, 3.11, 3.41),
        (15.0, .15, 3.26, 2.87), (15.5, .44, 3.30, 2.60),
        (16.14, .42, 3.03, 2.36), (16.81, .24, 2.53, 1.94),
        (17.32, .21, 1.78, 1.37), (17.61, .19, .98, .795), (17.69, .19, .061, .06),
    )
    # Height, inside and outside edges, centreline and depth of each pleat.
    falls = (
        (5.14, 1.23, 3.58, 2.18, .49), (5.63, 1.09, 3.68, 2.39, .52),
        (6.86, 1.17, 3.81, 2.49, .59), (8.98, 1.51, 4.18, 2.38, .74),
        (10.84, 1.88, 4.57, 2.17, .79), (12.24, 2.15, 4.18, 2.03, .73),
        (13.56, 2.16, 3.56, 2.05, .66), (14.89, 1.96, 2.86, 2.32, .64),
        (15.55, 1.51, 2.36, 2.41, .48), (16.38, 1.44, 1.63, 1.95, .17),
    )
    gold, honey, blue = "sphinx-nemes-gold", "sphinx-nemes-honey", "sphinx-nemes-shadow"

    def signed(v: float, power: float) -> float:
        return math.copysign(abs(v)**power, v)

    def hood(h: float, c: float, d: float, ridge: float):
        x, depth, width = interpolate_section(shell, h)
        return (x + (depth+ridge)*signed(c,.79), (width+ridge)*signed(d,.88), h)

    def fold(h: float, c: float, d: float, ridge: float, side: int):
        inner, outer, x, depth = interpolate_section(falls, h)
        u = .5 + .5*signed(d*side,.44)
        y = inner + (outer-inner)*u
        roll = .21*math.sin(math.pi*u) + .053*math.sin(3*math.pi*u+h*.32)
        taper = max(0., min(1., (h-7)/3.6))
        x -= (.45+1.39*taper)*u**1.81
        x += (depth+ridge+roll)*signed(c,.46)
        return (x, side*y, h-.24*math.sin(u*math.pi)+u*(.42+.28*taper))

    for side in (0, -1, 1):
        profile = falls if side else shell
        first, last = profile[0][0], profile[-1][0]
        count = 21 if side else 24
        segments = 104 if side else 144
        for band in range(count):
            points, faces = [], []
            for t in (0., .09, .22, .37, .50, .63, .78, .91, 1.):
                height = first + (last-first)*(band+t)/count
                ridge = .038*math.sin(math.pi*t)**.65
                for k in range(segments):
                    a = k*math.tau/segments
                    c, d = math.cos(a), math.sin(a)
                    points.append(fold(height, c, d, ridge, side) if side else hood(height, c, d, ridge))
            for i in range(len(points)-segments):
                j = i+1 if (i+1)%segments else i-segments+1
                faces.append((i,j,j+segments,i+segments))
            if band == 0:
                faces.append(tuple(reversed(range(segments))))
            if band == count-1:
                faces.append(tuple(range(len(points)-segments,len(points))))
            colour = blue if band%2 else (honey if band%4 else gold)
            model.solid(colour, points, faces, frame, smooth=True)
        if side:
            for d in (0.90, -0.90):
                border = []
                for j in range(72):
                    h = first+(last-first)*j/71
                    border.append((fold(h,.436,d,.049,side),.061,.069))
                sculpted_tube(model,gold,border,frame)


def sphinx_face(model, frame):
    profile = ((8.0,1.51,.86,1.14),(9.42,1.66,1.18,1.37),(10.03,1.98,1.60,1.59),
               (10.54,2.13,1.78,1.78),(11.23,2.04,1.88,1.93),(11.94,1.90,1.97,2.08),
               (12.63,1.77,2.02,2.20),(13.36,1.70,1.95,2.24),(14.02,1.72,1.98,2.19),
               (14.82,1.67,1.96,2.09),(15.44,1.54,1.78,1.85))
    stone = "sphinx-face-stone"

    def hmouth(y):
        return 11.235-.027*math.cos(y*6.6)+.012*(abs(y)/1.13)**1.74

    def relief(h,y):
        def arch(z,w,height,width,depth):
            return depth*math.exp(-((h-z)/height)**2-((y-w)/width)**2)

        cheekbones = arch(12.74,1.23,.48,.50,.33)+arch(12.69,-1.20,.55,.54,.30)
        temples = arch(13.57,1.62,.45,.29,-.16)+arch(13.59,-1.63,.42,.32,-.16)
        brows = arch(13.97,.88,.26,.69,.22)+arch(13.96,-.91,.28,.68,.22)
        sockets = arch(13.38,.88,.41,.49,-.24)+arch(13.39,-.90,.39,.50,-.237)
        bridge = arch(13.48,0,.69,.28,.41)+arch(12.96,0,.60,.31,.38)
        tip = arch(12.52,.024,.31,.43,.55)
        nose_wings = arch(12.35,.35,.18,.19,.25)+arch(12.34,-.35,.20,.19,.24)
        nostrils = arch(12.23,.275,.079,.113,-.24)+arch(12.23,-.269,.075,.114,-.25)
        cheek_cut = arch(11.83,1.13,.53,.23,-.105)+arch(11.81,-1.17,.56,.27,-.099)
        lip_h = hmouth(y)
        mouth = arch(lip_h+.115,0,.152,.83,.269)+arch(lip_h-.150,0,.21,.79,.286)
        mouth += arch(lip_h,0,.068,.94,-.21)
        chin = arch(10.52,0,.30,.82,.25)+arch(11.75,0,.35,.24,-.087)
        return cheekbones+temples+brows+sockets+bridge+tip+nose_wings+nostrils+cheek_cut+mouth+chin

    def point(h,t):
        x, depth, width = interpolate_section(profile,h)
        y = width*math.sin(t)
        c = math.cos(t)
        erosion = .017*math.cos(h*8+t*7)+.014*math.cos(h*5.62+math.sin(t*9))
        return (x+(depth+erosion)*c+max(0,c)**1.44*(.28+relief(h,y)),y,h)

    def front(y,h,offset=0):
        _,_,width = interpolate_section(profile,h)
        x,_,_ = point(h,math.asin(y/width))
        return x+offset,y,h

    neck = ((5.55,.78,2.31,2.43),(6.61,.94,2.12,2.24),(7.57,1.21,1.81,1.81),
            (8.63,1.58,1.50,1.42),(9.55,1.84,1.54,1.40),(10.25,1.84,1.51,1.50))
    model.loft(stone,[[(x+d*math.cos(a),w*math.sin(a),h)
                      for a in (k*math.tau/72 for k in range(72))] for h,x,d,w in neck],frame)
    rings = [[point(8.0+7.437*j/168,k*math.tau/224) for k in range(224)] for j in range(169)]
    model.loft(stone,rings,frame)

    for side in (-1,1):
        sphere(model,stone,(1.72,side*2.17,12.66),(.36,.22,.72),frame)
        sphere(model,"sphinx-engraving",(1.98,side*2.29,12.68),(.105,.048,.41),frame)
        bulge,faces = [],[]
        for row in range(7):
            v = row/6
            for col in range(25):
                t = col/24
                y = side*(.31+1.29*t)
                mid = 13.40+.075*t
                size = math.sin(math.pi*t)**.78
                h = mid + (-.216+.559*v)*size
                bulge.append(front(y,h,.029+.105*size*math.sin(math.pi*v)))
                if row and col:
                    i = row*25+col
                    f = (i-26,i-25,i,i-1)
                    faces.append(f if side==1 else tuple(reversed(f)))
        model.solid("sphinx-eye-stone",bulge,faces,frame,smooth=True)
        for sign in (-1,1):
            sections = []
            shade = []
            for i in range(21):
                t = i/20
                y = side*(.28+1.39*t)
                mid = 13.40+.076*t
                h = mid + (.344 if sign==1 else -.222)*math.sin(math.pi*t)**.90
                width = .032+.055*math.sin(math.pi*t)
                sections.append((front(y,h,.053),width,width*.73))
                shade.append((front(y,h+(-.069 if sign==1 else .041),.060),width*.51,width*.51))
            sculpted_tube(model,stone,sections,frame)
            sculpted_tube(model,"sphinx-engraving",shade,frame)
        brow = []
        for k in range(32):
            t = k/31
            y = side*(.29 + 1.46*t)
            z = 13.988 + .172*math.sin(t*math.pi) - .102*t
            size = .031 + .038*math.sin(t*math.pi)
            brow.append((front(y,z,.033),size,.95*size))
        sculpted_tube(model, "sphinx-engraving", brow, frame)
        iris = front(side*.928,13.458,.15)
        sphere(model,"sphinx-iris",iris,(.054,.165,.175),frame)
        sphere(model,"sphinx-engraving",(iris[0]+.056,iris[1]-.010,iris[2]-.008),(.036,.093,.103),frame)
        nostril = front(side*.276,12.232,.041)
        sphere(model,"sphinx-engraving",nostril,(.045,.117,.061),frame)

    mouth = []
    for i in range(31):
        t = i/30
        y = -.971+1.942*t
        width = .029+.021*math.sin(t*math.pi)**1.33
        mouth.append((front(y,hmouth(y),.022),width,width*.78))
    sculpted_tube(model,"sphinx-engraving",mouth,frame)

    # A ribbed ceremonial beard sits under the chin, wider at its free end.
    for j in range(12):
        rings = []
        for t in (0., .15, .43, .85, 1.):
            f = (j+t)/12
            z = 6.78 + 3.64*f
            w = .454 + .065*f + .118*math.exp(-((f-.061)/.16)**2)
            dx = .282 + .053*math.sin(math.pi*t) + .18*f**4
            x = 3.98 - .392*f + .106*math.cos(f*3.7)
            rings.append([(x+dx*math.cos(a), w*math.sin(a),z+.090*math.sin(a*2))
                          for a in (i*math.tau/48 for i in range(48))])
        model.loft("sphinx-nemes-shadow" if j%3 else "sphinx-nemes-gold",rings,frame)
    rim = [(2.84+1.14*math.cos(a),2.35*math.sin(a),15.09+.25*math.cos(a))
           for a in (j*math.pi/24-math.pi/2 for j in range(25))]
    for a,b in pairwise(rim):
        model.beam("sphinx-nemes-shadow",a,b,.21,frame)
    # The hood flares from the brow and cups the rising body of the uraeus.
    hood = ((15.26,3.68,.082,.13),(15.57,3.87,.24,.14),(15.96,4.0,.51,.15),
            (16.27,3.94,.57,.17),(16.61,3.83,.405,.22),(16.88,3.71,.225,.19),(17.03,3.71,.11,.15))
    model.loft("sphinx-nemes-gold", [[(x+d*math.cos(a),r*math.sin(a),h)
                 for a in (j*math.tau/36 for j in range(36))] for h,x,r,d in hood],frame)
    sculpted_tube(model,stone,[((3.79,0,15.18),.094,.070),((4.02,0,15.61),.119,.096),
                               ((4.22,0,16.08),.143,.107),((4.17,0,16.59),.155,.131),
                               ((4.06,0,16.90),.170,.15),((4.16,0,17.08),.142,.14),
                               ((4.32,0,17.12),.091,.106)],frame)
    for side in (-1,1):
        sphere(model,"sphinx-engraving",(4.17,side*.134,17.093),(.055,.035,.049),frame)
        for j in range(5):
            h = 15.82+.163*j
            y = side*(.35+.10*math.sin(math.pi*j/4))
            model.beam("sphinx-nemes-shadow",(4.12,side*.181,h-.072),(4.08,y,h+.053),.093,frame)


def sphinx_enclosure(model):
    rng = random.Random(327)
    # Collapsed enclosure walls enclose three sides of the old excavation.
    for x,y,length,yaw,courses in (
        (-16.6,-8.9,17.8,math.pi/2,4),(-15.9,7.6,8.7,math.pi/2,3),(-17.2,15.3,5.7,math.pi/2,2),
        (-9.2,-12.25,14.25,0,3),(6.65,-12.18,13.2,0,3),(11.2,12.1,8.1,0,2),
        (-12.6,12.1,10.4,0,3),(-1.5,11.7,8.4,0,2),
    ):
        frame = Matrix.Translation((x,y,TOP)) @ Matrix.Rotation(yaw,4,"Z")
        for course in range(courses):
            start = -length/2+.31*course+rng.uniform(0,.47)
            while start < length/2-.66:
                end = min(start+rng.uniform(1.03,2.48),length/2-.18*course)
                if end-start < .56:
                    break
                if rng.random() > .19+.13*course:
                    width = 1.22-.16*course+rng.uniform(-.16,.18)
                    height = .56+rng.uniform(-.12,.12)
                    lo = (start,-width/2+rng.uniform(-.085,.05),course*.48-.074)
                    hi = (end,width/2+rng.uniform(-.07,.052),course*.48+height)
                    dressed_stone(model,rng.choice(("sphinx-ruin","sphinx-course-warm","sphinx-course-pale")),lo,hi,frame,rng)
                start = end+rng.uniform(.052,.15)
    for x,y,direction in ((-13.7,-11.0,-.37),(-15.5,11.3,.58),(8.0,11.25,-.18),(9.3,-13.0,-.41),(14.1,10.7,.59)):
        frame = Matrix.Translation((x,y,TOP)) @ Matrix.Rotation(direction,4,"Z")
        for _ in range(17):
            px,py = rng.uniform(-2.10,2.10),rng.uniform(-1.65,1.65)
            w,d = rng.uniform(.28,.86),rng.uniform(.24,.60)
            height = rng.uniform(.09,.28)
            dressed_stone(model,rng.choice(("sphinx-ruin","sphinx-course-gold","sphinx-course-pale")),
                          (px-w,py-d,-.07),(px+w,py+d,height),frame,rng)
    # Remains of the enclosure's processional entrance and fallen lintel.
    for x,y,width,height,yaw in ((10.65,-11.54,1.03,2.92,.018),(10.90,-7.95,1.02,1.68,-.06),
                                   (-13.65,-12.63,.94,2.43,.09),(-11.17,11.58,1.18,1.95,.06)):
        frame = Matrix.Translation((x,y,TOP)) @ Matrix.Rotation(yaw,4,"Z")
        dressed_stone(model,"sphinx-ruin",(-width,-width,-.06),(width,width,.37),frame,rng)
        for i in range(round(height/.48)):
            z = i*.445+.32
            w = width*(.77-.031*i)
            dressed_stone(model,("sphinx-ruin","sphinx-course-warm","sphinx-course-pale")[i%3],
                          (-w,-w,z),(w,w,z+.45+rng.uniform(-.07,.08)),frame,rng)
        if height > 2.7:
            dressed_stone(model,"sphinx-course-pale",(-.83,-.88,2.89),(.81,.87,3.12),frame,rng)
            for level in range(3):
                z = 1.91+level*.27
                for band in range(4):
                    yy = -.50+band*.28
                    model.beam("sphinx-engraving",(.70,yy,z),(.71,yy+.059,z+.14),.047,frame)
    for i in range(5):
        y = -11.05+i*.49
        dressed_stone(model,"sphinx-course-pale",(11.44,y,TOP-.085),(13.91,y+.43,TOP+.09),IDENTITY,rng)
    lintel = Matrix.Translation((15.30,-11.38,TOP+.19)) @ Matrix.Rotation(.54,4,"Z") @ Matrix.Rotation(.21,4,"Y")
    dressed_stone(model,"sphinx-ruin",(-1.42,-.58,-.26),(1.46,.59,.36),lintel,rng)
    for i in range(7):
        x = -1.1+i*.31
        model.beam("sphinx-engraving",(x,.59,-.055),(x+.044,.603,.17),.055,lintel)
    # Windblown drifts collect at wall gaps and feather out onto the yard.
    for cx,cy,rx,ry,h in ((-14,-10.4,6.1,2.8,.51),(-15,11.9,5.8,3.2,.68),
                            (10,-12.45,5.6,2.68,.39),(11.8,11.85,4.4,3.0,.40),(1.9,15.0,5.1,2.6,.45)):
        rings = []
        for j in range(12):
            t = j/11
            ring = []
            for i in range(40):
                a = math.tau*i/40
                wobble = 1+.11*math.sin(a*3+cy)+.045*math.cos(a*5)
                r = (1-t*.984)*wobble
                point = (cx+rx*r*math.cos(a),cy+ry*r*math.sin(a),TOP-.03+h*math.sin(t*math.pi/2))
                ring.append(point)
            rings.append(ring)
        model.loft("sphinx-sand",rings)


def sphinx(model: Model) -> None:
    for name,color,weather,variation,stripes in (
        ("sphinx-limestone","#c89658","#9e572f",.28,.59),
        ("sphinx-bedding","#a06b3f","#754029",.33,.52),
        ("sphinx-sand","#dfb675","#be8b4b",.29,.48),
        ("sphinx-course-gold","#be8a4b","#96582f",.29,.65),
        ("sphinx-course-warm","#a77243","#845330",.27,.73),
        ("sphinx-course-pale","#cba16a","#a46838",.27,.62),
        ("sphinx-nemes-gold","#d4a051","#a36a48",.22,.32),
        ("sphinx-nemes-honey","#d8ac68","#ad7448",.20,.24),
        ("sphinx-nemes-shadow","#626769","#876544",.26,.34),
        ("sphinx-face-stone","#d4a46a","#9c5840",.17,.16),
        ("sphinx-engraving","#71513a","#74462c",.15,.32),
        ("sphinx-eye-stone","#d6b385","#b27852",.12,.12),
        ("sphinx-iris","#795332","#603c28",.12,.19),
        ("sphinx-ruin","#ad855b","#805739",.33,.63),
    ):
        material(name,color,rough=.79,vary=variation,grain=1.64,bands=.24)
        weather_surface(name,weather,.91,.62,.13 if stripes>.40 else .046)
        sphinx_surface(name,sand=name=="sphinx-sand",intensity=stripes)
    plinth(model, 23, "sphinx-sand", base=SPHINX_BASE)
    sphinx_enclosure(model)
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
        w,h,z = interpolate_section(body,x)
        ring = []
        for k in range(148):
            a = k*math.tau/148
            v = max(-.88,math.sin(a))
            elevation = z+v*h
            y = w*math.copysign(abs(math.cos(a))**.79,math.cos(a))*sphinx_body_ripple(x,a,elevation)
            ring.append((x,y,max(.36,elevation)))
        rings.append(ring)
    model.loft("sphinx-limestone", rings, m)
    sphinx_masonry(model,body,m,rng)
    for side in (-1,1):
        tail = [((-16.64,side*2.04,1.28),.30,.31),((-16.18,side*3.33,.97),.29,.29),
                ((-15.17,side*4.23,.69),.26,.28),((-13.43,side*4.68,.63),.22,.22),
                ((-11.77,side*4.70,.62),.19,.19),((-10.62,side*4.52,.68),.18,.16)]
        if side == 1:
            sculpted_tube(model,"sphinx-limestone",tail,m)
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
    head = (m @ Matrix.Translation((5.04,0,1.44)) @ Matrix.Rotation(.29,4,"Z")
            @ Matrix.Diagonal((1.12,1.15,.89,1)) @ Matrix.Translation((0,0,12))
            @ Matrix.Rotation(-.211,4,"Y") @ Matrix.Translation((0,0,-12)))
    sphinx_cloth(model,head)
    sphinx_face(model,head)
    stele_frame = m @ Matrix.Translation((1.71,0,0)) @ Matrix.Diagonal((.75,.88,.80,1))
    model.box("stele", (14.6,-1.03,0), (15.23,1.03,3.47), stele_frame)
    sphere(model, "stele", (14.92,0,3.44), (.32,1.03,.93), stele_frame)
    # Short vertical columns of carved signs follow the rounded shoulder of the stela.
    sphere(model, "sphinx-bedding", (15.24, 0, 3.32), (.11, .42, .42), stele_frame)
    for side in (-1,1):
        for row in range(4):
            model.beam("sphinx-engraving",(15.26,side*.23,3.12+row*.143),
                       (15.26,side*(.93-row*.089),3.30+row*.124),.052,stele_frame)
    for j in range(6):
        for glyph in range(5):
            y = (glyph-2)*.362
            level = .51+j*.412
            style = (j*7+glyph*13+glyph*j)%6
            strokes = (
                ((-.117,.167),(.11,.16),(.00,.16),(.00,.0)),
                ((-.055,.0),(-.098,.199),(.02,.20),(.098,.069)),
                ((-.121,.09),(-.015,.178),(.108,.09),(-.02,.01),(-.121,.09)),
                ((-.107,.006),(.109,.006),(.109,.10),(.00,.21),(-.106,.114)),
                ((.10,.17),(-.078,.166),(.025,.06),(.002,.0)),
                ((-.097,.014),(-.092,.17),(.011,.17),(.088,.224)),
            )[style]
            for u,v in pairwise(strokes):
                model.beam("sphinx-engraving", (15.26,y+u[0],level+u[1]),
                           (15.26,y+v[0],level+v[1]),.038,stele_frame)
    for side in (-1, 1):
        for j in range(11):
            x = -16 + j * 2.38
            y = side * (5.80 + .16 * math.sin(j))
            dressed_stone(model, "sphinx-limestone", (x,y-.74,-.22),
                          (x+rng.uniform(1.48,2.31),y+.56,rng.uniform(.11,.35)), m, rng)
    model.finish({"courses": .10, "bedrock": .19, "sphinx-limestone": .13,
                  "sphinx-bedding": .09, "sphinx-ruin": .10})


def pyramid(model: Model) -> None:
    stone = ("maya-limestone", "maya-cool-stone", "maya-warm-stone")
    for name, colour, mineral, relief in (
        (stone[0], "#b5a78b", "#6d6850", .112),
        (stone[1], "#918f75", "#4c5941", .102),
        (stone[2], "#c1a47b", "#8a5e45", .099),
        ("maya-ledge", "#cabb99", "#747350", .099),
        ("maya-mortar", "#756752", "#505740", .091),
        ("maya-roof", "#a39474", "#586343", .108),
        ("maya-step-face", "#ab9b80", "#706950", .083),
        ("maya-patina", "#848658", "#40523a", .092),
        ("maya-jade", "#3c9597", "#767044", .069),
        ("maya-cinnabar", "#ba593b", "#784839", .085),
        ("maya-ochre", "#cf9a49", "#7e6747", .082),
        ("maya-silt", "#908063", "#6b6745", .15),
        ("maya-moss", "#536339", "#404732", .065),
        ("maya-lichen", "#95975e", "#5e7042", .067),
    ):
        material(name, colour, rough=.87, vary=.32, grain=2.45)
        weather_surface(name, mineral, .81, .69, relief)
    for name, colour in (
        ("maya-reed", "#879548"), ("maya-wood", "#6a5134"),
        ("maya-frond", "#537630"), ("maya-flush", "#849345"),
        ("maya-underleaf", "#3c5e36"), ("maya-bromeliad", "#974f45"),
    ):
        material(name, colour, rough=.79, vary=.32, grain=3.8)
    lawn = TOP-.92
    plinth(model,23,"lawn",top=lawn)
    model.box("maya-silt", (-19.92,-19.92,lawn-.091),(19.92,19.92,lawn+.031))
    for face in range(4):
        turn = Matrix.Rotation(math.pi*face/2, 4, "Z")
        model.prism("maya-silt", [(19.65,-3.48),(21.91,-3.36),(22.68,-3.66),
                    (22.68,3.59),(21.87,3.12),(19.65,3.47)], lawn-.02,lawn+.048,turn)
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

    def spalls(turn, x, y, z, length, height, *, horizontal):
        """Break up the joints with angular flakes and low moss mats."""
        for j in range(2):
            center = y+length*(j-.5)*.39
            reach = length*rng.uniform(.15,.38)
            mat = "maya-moss" if rng.random()<.64 else "maya-lichen"
            shape = [(-.19,-.8), (.11,-1), (.49,-.16), (.25,.84), (-.27,1), (-.46,.14)]
            if horizontal:
                points = [(x+h*height, center+t*reach, z+.013+rng.uniform(0,.025)) for h,t in shape]
            else:
                points = [(x+.008+rng.uniform(0,.019), center+t*reach, z+h*height) for h,t in shape]
            model.solid(mat, points, ((0,1,2,3,4,5),), turn)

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
                        wear = rng.random()
                        if wear < (.13 if tier < 4 else .09):
                            mat = "maya-patina"
                        elif wear > .93:
                            mat = stone[2]
                        dressed_stone(model, mat, (edge-.67,begin+.022,z-.014),
                                      (edge,end-.022,z+.504),turn,rng)
                        if rng.random() < (.27 if tier < 6 else .14):
                            spalls(turn,edge-.015,(begin+end)*.5,z+.076,end-begin,.36,horizontal=False)
                for begin,end in blocks(lo,hi,2.63):
                    edge = width-.45+rng.uniform(-.044,.077)
                    dressed_stone(model, ledge, (edge-.61,begin+.027,level+1.49),
                                  (edge+.051,end-.024,level+1.89),turn,rng)
                    if rng.random() < (.46 if tier < 6 else .31):
                        spalls(turn,edge-.15,(begin+end)*.5,level+1.90,end-begin,.44,horizontal=True)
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
        # Raked cheek walls close the wedge between the treads and the terraces.
        model.loft(mortar,[
            [(x,y,z) for x,y in ((3,-2.75),(tip,-2.75),(tip,2.75),(3,2.75))]
            for z,tip in ((lawn-.04,21.37),(temple,6.44))],turn)
        for side in (-1,1):
            y=side*2.943
            for row in range(33):
                z=lawn+row*(temple-lawn)/33
                outer=21.43-row*14.93/33
                for j in range(4):
                    x=outer-.92*j
                    shift=(row*3+j*5+face)%11
                    mat=stone[1] if shift==2 else stone[2] if shift==7 else stone[0]
                    model.loft(mat,[
                        [(v,w,h) for v,w in ((u-.896,y-.21),(u,y-.21),(u,y+.21),(u-.896,y+.21))]
                        for h,u in ((z,x),(z+.517,x-.425))],turn)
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
            if face in (0,1):
                # Weathered serpent heads carry a snout, incised mouth, fangs and feather relief.
                dressed_stone(model, ledge, (20.14,y-.85,lawn+.003),(22.47,y+.85,lawn+.44),turn,rng)
                jaw = ((20.18,.46,.69,.39),(20.68,.72,.68,.45),(21.32,.71,.66,.41),
                       (22.19,.64,.61,.28),(22.48,.44,.56,.19))
                model.loft(stone[2], [
                    [(x, y+w*math.cos(i*math.tau/10), lawn+h+d*math.sin(i*math.tau/10))
                     for i in range(10)] for x,w,h,d in jaw], turn, smooth=True)
                head = ((20.22,.48,1.66,.63),(20.63,.88,1.67,.81),(21.31,.86,1.63,.68),
                        (21.90,.75,1.38,.47),(22.39,.64,1.23,.34),(22.52,.47,1.21,.21))
                model.loft(stone[0], [
                    [(x, y+w*math.cos(i*math.tau/12), lawn+h+d*math.sin(i*math.tau/12))
                     for i in range(12)] for x,w,h,d in head], turn, smooth=True)
                model.box("shadow",(21.33,y-.51,lawn+.788),(22.34,y+.51,lawn+1.01),turn)
                for ridge in range(4):
                    x=20.25+.289*ridge
                    sphere(model,ledge,(x,y,lawn+2.27-.12*ridge),(.23,.80-.051*ridge,.16),turn)
                for nostril in (-1,1):
                    u=y+nostril*.31
                    sphere(model,stone[2],(22.16,u,lawn+1.528),(.259,.217,.172),turn)
                    sphere(model,mortar,(22.26,u,lawn+1.648),(.13,.118,.069),turn)
                for flank in (-1,1):
                    yy=y+flank*.855
                    sphere(model,"maya-cinnabar",(21.11,yy,lawn+1.68),(.35,.126,.27),turn)
                    sphere(model,mortar,(21.16,yy+flank*.091,lawn+1.68),(.161,.052,.130),turn)
                    sphere(model,ledge,(21.19,yy+flank*.130,lawn+1.69),(.064,.037,.065),turn)
                    model.beam(ledge,(20.76,yy-flank*.05,lawn+1.94),(21.40,yy-flank*.07,lawn+1.87),.22,turn)
                    model.beam("maya-jade",(20.56,yy-flank*.097,lawn+1.35),
                               (21.17,yy-flank*.039,lawn+1.33),.17,turn)
                    sphere(model,mortar,(22.452,y+flank*.223,lawn+1.374),(.077,.089,.058),turn)
                    for j in range(3):
                        x=21.65+.304*j
                        model.frustum(ledge,(x,y+flank*.50),lawn+.714,lawn+1.18,.027,.118,14,turn)
                        model.beam("maya-jade" if j!=1 else "maya-ochre",
                                   (20.67-.18*j,y+flank*(.69-.10*j),lawn+1.44-.08*j),
                                   (19.93-.24*j,y+flank*(.94-.10*j),lawn+.58+.03*j),.18,turn)
                for k in range(12):
                    x=20.43-k*1.06
                    z=lawn+.49+(21.38-x)*(temple-lawn)/14.86
                    mat=("maya-jade","maya-patina","maya-cinnabar","maya-ochre")[k%4]
                    for flank in (-1,1):
                        model.beam(mat,(x+.20,y,z+.21),(x-.113,y+flank*.196,z+.578),.09,turn)
                    sphere(model,stone[2],(x+.255,y,z+.154),(.109,.106,.097),turn)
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

        # Raised step-frets and faded red and blue pigments follow the shrine frieze.
        model.box("maya-cinnabar",(6.115,-5.79,temple+4.74),(6.194,5.79,temple+5.53),turn)
        for i in range(13):
            y=-5.36+.893*i
            mat=("maya-jade","maya-ochre",ledge,"maya-jade")[i%4]
            square = ((-.36,-.19),(-.36,.18),(-.15,.18),(-.15,.35),(.31,.35),
                      (.31,-.20),(.05,-.20),(.05,.08),(.16,.08),(.16,.21),(-.02,.21))
            points=[(6.226,y+x,temple+5.05+z) for x,z in square]
            for a,b in pairwise(points):
                model.beam(mat,a,b,.082,turn)
        for sign in (-1,1):
            y=sign*3.45
            dressed_stone(model, ledge,(5.89,y-1.03,temple+1.17),(6.15,y+1.03,temple+3.77),turn,rng)
            model.box("maya-cinnabar",(6.136,y-.78,temple+1.46),(6.193,y+.78,temple+3.47),turn)
            for j in range(3):
                off=(j-1)*.505
                model.beam("maya-ochre", (6.27,y+off,temple+1.54),
                           (6.29,y+off*.64,temple+2.24),.139,turn)
                model.beam("maya-jade", (6.27,y+off*.68,temple+2.71),
                           (6.29,y+off,temple+3.32),.141,turn)
            for i in range(8):
                a=i*math.tau/8
                b=(i+1)*math.tau/8
                model.beam(ledge,(6.265,y+.56*math.cos(a),temple+2.47+.42*math.sin(a)),
                           (6.265,y+.56*math.cos(b),temple+2.47+.42*math.sin(b)),.124,turn)
            sphere(model,"maya-jade",(6.27,y,temple+2.47),(.103,.291,.236),turn)
    model.box(roof,(-5.99,-5.99,temple+5.55),(5.99,5.99,temple+5.91))
    for j,(a,b) in enumerate(blocks(-5.79,5.79,1.65)):
        for y, end in blocks(-5.79,5.79,1.64 + (j%2)*.420):
            patina = rng.random() < .07
            model.box(stone[1] if patina else roof,(a+.024,y+.024,temple+5.903),
                      (b-.024,end-.024,temple+5.962+rng.uniform(-.025,.025)))
    # Carry the stepped pigment motif onto the coping, clear of the worn roof.
    for face in range(4):
        border=Matrix.Rotation(face*math.pi/2,4,"Z") @ Matrix.Translation((0,0,temple+5.96))
        for line,width,mat in ((5.51,.15,ledge),(5.24,.098,"maya-jade"),(4.49,.13,stone[2])):
            model.box(mat,(line-width,-line-width,-.11),(line+width,line-width,.032),border)
        model.box(ledge,(4.46,4.46,-.13),(5.15,5.15,.063),border)
        model.frustum("maya-cinnabar",(4.804,4.804),.052,.095,.276,.249,4,border)
        for j in range(8):
            y = -4.44+1.11*j
            model.box(mortar,(4.61,y,-.082),(5.14,y+1.08,.031),border)
            for i in range(3):
                x=4.63+.16*i
                model.box("maya-ochre" if j%3 else "maya-cinnabar",
                          (x,y+.065,-.061),(x+.153,y+.99-i*.24,.068),border)
    for _ in range(640):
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
    def fern(x, y, scale, z=lawn):
        origin=Vector((x,y,z))
        phase=rng.uniform(0,math.tau)
        for j in range(10):
            a=phase+j*math.tau/10+rng.uniform(-.18,.18)
            outward=Vector((math.cos(a),math.sin(a),0))
            transverse=Vector((-outward.y,outward.x,0))
            reach=scale*rng.uniform(.58,1.09)
            lift=scale*rng.uniform(.54,.90)

            def root(t, *, outward=outward,reach=reach,lift=lift):
                return origin+outward*reach*t+Vector((0,0,lift*(1.88*t-1.57*t*t)))

            for k in range(1,9):
                q=k/9
                a=root(q-.11)
                mid=root(q)
                end=root(min(1,q+.145))
                width=reach*.27*math.sin(math.pi*q)**.66
                for side in (-1,1):
                    tip=end+transverse*width*side+Vector((0,0,-width*.28))
                    mat="maya-flush" if (j+k)%5 == 0 else "maya-frond"
                    model.solid(mat,(a,mid,tip,(mid+tip)*.5+Vector((0,0,.038*scale))),
                                ((0,1,3),(1,2,3)),part="foliage-"+mat)

    def broadleaf(x, y, scale, shade, z=lawn):
        crown=Vector((x,y,z+scale*.63))
        model.beam("maya-wood",(x,y,z),crown,.12*scale)
        for j in range(11):
            a=j*2.399963+rng.uniform(-.2,.2)
            out=Vector((math.cos(a),math.sin(a),0))
            across=Vector((-out.y,out.x,0))
            span=scale*rng.uniform(.48,.82)
            lift=scale*rng.uniform(.3,.68)
            root=crown+Vector((0,0,scale*.14*(j%3)))
            tip=root+out*span+Vector((0,0,lift*.74))
            mid=root.lerp(tip,.54)+Vector((0,0,lift*.28))
            edge=across*span*rng.uniform(.21,.30)
            mat=shade if j%4 else "maya-flush"
            model.solid(mat,(root,mid-edge,mid+Vector((0,0,span*.07)),mid+edge,tip),
                        ((0,1,2),(0,2,3),(1,4,2),(2,4,3)),part="foliage-"+mat)

    def forest_palm(x, y, height, reach, inward):
        base=Vector((x,y,lawn))
        lean=Vector((-.48*inward[0],-.51*inward[1],0))
        sections=[]
        for j in range(10):
            q=j/9
            core=base+lean*q*q+Vector((0,0,height*q))
            r=(.17-.071*q)*(1+.11*(j%2))
            sections.append([core+Vector((r*math.cos(i*math.tau/10),r*math.sin(i*math.tau/10),0))
                             for i in range(10)])
        model.loft("maya-wood",sections)
        for j in range(11):
            a=j*math.tau/11
            out=Vector((math.cos(a),math.sin(a),0))
            side=Vector((-out.y,out.x,0))
            extent=reach*rng.uniform(.68,1.00)
            last=core
            for k in range(1,12):
                q=k/11
                point=core+out*(q*extent)+Vector((0,0,extent*(1.11*q-1.39*q*q)))
                span=extent*.25*math.sin(math.pi*q)**.69
                model.beam("maya-flush",last,point,.025)
                for sign in (-1,1):
                    tip=point+side*sign*span+out*.12*extent+Vector((0,0,-span*.62))
                    model.solid("maya-frond" if j%3 else "maya-flush",(last,point,tip),
                                ((0,1,2),),part="foliage-maya-frond" if j%3 else "foliage-maya-flush")
                last=point

    for x,y,h,r in ((-19.8,19.45,6.12,2.24),(19.58,-20.24,5.71,2.25),(-20.3,-20.4,5.48,2.22),
                    (20.1,20.25,3.42,1.72)):
        forest_palm(x,y,h,r,(math.copysign(1,x),math.copysign(1,y)))
        broadleaf(x+.49,y-.5,1.13,"maya-underleaf")
    for face in range(4):
        turn=Matrix.Rotation(face*math.pi/2,4,"Z")
        for j,y in enumerate((-18.3,-15.9,-12.5,-8.7,-5.7,5.0,7.6,10.5,14.4,17.3)):
            x,y,_=turn @ Vector((20.62+.76*math.sin(j*2.1+face),y+.31*math.cos(j*2.6),0))
            if j%3 == 1:
                broadleaf(x,y,rng.uniform(.72,1.40),"maya-bromeliad" if j%2 else "maya-underleaf")
            else:
                fern(x,y,rng.uniform(.94,1.61))

    for face in range(4):
        turn=Matrix.Rotation(face*math.pi/2,4,"Z")
        for i in range(2):
            x,y,_=turn @ Vector((20.45+.51*i,-13.63+20.09*i+1.18*face,0))
            forest_palm(x,y,3.31+1.29*i,1.49+.46*i,(.24,-.58))
        for j in range(38):
            x,y,_=turn @ Vector((20.19+1.25*rng.random(),(-1)**j*(4.43+14.79*rng.random()),0))
            if j%3==0:
                broadleaf(x,y,rng.uniform(.70,1.39),"maya-underleaf" if j%4 else "maya-bromeliad")
            else:
                fern(x,y,rng.uniform(.57,1.05))
    for x, y, size in ((-21.07,-17.0,1.92),(-17.17,-21.05,1.71),(-19.04,19.86,1.87),
                       (18.5,-21.09,1.86),(21.2,-18.01,1.65),(20.7,19.7,1.66),
                       (14.15,21.25,1.6),(21.13,11.24,1.46),(-13.67,21.05,1.68)):
        fern(x-.34,y+.28,size)
        broadleaf(x+.41,y+.41,size*.73,"maya-underleaf")
    for face, tier, y, size in ((0,0,-15.1,.81),(0,1,7.0,.84),(0,4,7.75,.56),
                                (1,0,11.1,.95),(1,2,-8.0,.72),(1,4,-5.94,.48),
                                (2,2,10.0,.73),(3,1,-13.0,.81)):
        turn=Matrix.Rotation(face*math.pi/2,4,"Z")
        x,y,z=turn @ Vector((half-tier*1.48-.67,y,lawn+rise*tier+1.91))
        fern(x,y,size,z)
        for i in range(4):
            model.frustum("maya-moss",(x-.18+i*.089,y+.34-.19*i),
                          z-.034,z+.07,.14,.10,6,smooth=False)
    for face in range(4):
        turn=Matrix.Rotation(face*math.pi/2,4,"Z")
        for i in range(14):
            y=rng.choice((-1,1))*rng.uniform(4.1,19.5)
            x=rng.uniform(19.82,22.02)
            size=rng.uniform(.12,.29)
            a=rng.uniform(-.40,.40)
            frame=turn @ Matrix.Translation((x,y,lawn+.018)) @ Matrix.Rotation(a,4,"Z")
            dressed_stone(model,rng.choice(stone),
                          (-size,-size*.68,-.015),(size,size*.65,size*.52),frame,rng)
    model.finish({**dict.fromkeys(stone,.040), ledge:.051, mortar:.050, roof:.030,
                  **{"maya-treads-"+mat:.022 for mat in stone}, "maya-stringers":.036,
                  "maya-ledge":.036})


def gate(model: Model) -> None:
    stone, ashlar, shaft, relief = "gate-limestone", "gate-ashlar", "gate-shaft", "gate-relief"
    pale, dark = "gate-moulding", "gate-recess"
    for name, color, grain, vary, rough, metal in (
        (stone,"#c1a580",.65,.28,.87,0), (ashlar,"#ae9272",.84,.30,.89,0),
        (shaft,"#c6ad89",1.08,.23,.87,0), (relief,"#d3b996",1.24,.27,.85,0),
        (pale,"#d4bd9e",1.04,.21,.84,0), (dark,"#75624d",1.35,.20,.91,0),
        ("gate-roof","#777975",1.33,.22,.68,.16),
        ("gate-patina","#78bfae",1.4,.27,.48,.22),
        ("gate-gilt","#f6bb65",1.74,.16,.32,.40),
        ("gate-porphyry","#9c523e",2.13,.32,.83,0),
        ("gate-basalt","#404f55",2.43,.34,.87,0),
        ("gate-patina-shadow","#3e5551",1.67,.31,.55,.44),
        ("gate-bronze-edge","#aac9aa",1.91,.27,.40,.49),
        ("gate-pave","#a49a85",1.13,.25,.89,0), ("gate-dust","#8b816e",1.79,.25,.91,0),
        ("gate-sett-gray","#a5a198",2.72,.23,.86,0),
        ("gate-sett-warm","#b5a18a",2.45,.26,.86,0),
        ("gate-sett-tan","#b8ad97",2.35,.20,.88,0),
        ("gate-sett-charcoal","#6d6c66",2.86,.22,.88,0),
        ("gate-cut-stone","#8e8374",1.28,.25,.86,0),
        ("gate-boxwood","#3d542f",3.8,.36,.89,0),
        ("gate-leaf","#687e3a",5.11,.35,.89,0),
        ("gate-meadow","#6c7249",2.85,.35,.91,0),
        ("gate-salvia","#974577",6.40,.32,.87,0),
        ("gate-rose","#c96d4e",6.20,.31,.89,0),
        ("gate-cushion","#77908a",4.3,.31,.92,0),
        ("gate-iron","#414747",2.27,.15,.63,.52),
        ("gate-lamp","#f3d59a",1.01,.12,.43,.10),
    ):
        material(name, color, grain=grain, vary=vary, rough=rough, metal=metal)
    for name, mineral, scale, amount, relief_depth in (
        (stone,"#8d7556",.47,.36,.081), (ashlar,"#8f795d",.61,.31,.079),
        (shaft,"#8f8266",.68,.28,.064), (relief,"#a38b6c",.76,.30,.065),
        ("gate-pave","#766855",.83,.38,.119),
        ("gate-patina","#4a8275",1.4,.39,.027),
        ("gate-bronze-edge","#aa8756",1.98,.42,.045),
    ):
        weather_surface(name,mineral,scale,amount,relief_depth)

    plinth(model,23,"gate-pave")
    rng = random.Random(126)
    walkstones = ("gate-sett-gray","gate-sett-gray","gate-sett-warm","gate-sett-tan","gate-sett-tan")

    # Large worn paving slabs across the forecourt, laid in staggered courses.
    for i in range(34):
        x = -22.54+i*1.326
        start = -22.54+(i%2)*.60
        edges = [-22.54,*(start+j*1.23 for j in range(38) if -22.47<start+j*1.23<22.49),22.54]
        for a,b in pairwise(edges):
            model.box(rng.choice(walkstones),(x,a+.023,TOP-.02),
                      (x+1.287,b-.023,TOP+.041+rng.uniform(-.011,.017)))
    for side in (-1,1):
        u=side*22.29
        for j in range(23):
            v=-22.51+j*1.958
            model.box("gate-cut-stone",(u-.30,v,TOP-.005),(u+.30,v+1.911,TOP+.087))
            model.box("gate-cut-stone",(max(-21.96,v),u-.30,TOP-.005),
                      (min(21.96,v+1.911),u+.30,TOP+.087))

    turn = Matrix.Rotation(math.radians(18),4,"Z")
    # A darker granite border distinguishes the five-bay processional apron.
    for front in (-1,1):
        for row in range(34):
            y = -17.52 + row*1.03
            x = front*5.72
            model.box("gate-sett-charcoal",(x-.105,y,TOP+.035),(x+.105,y+1.00,TOP+.083),turn)
            x = front*6.02
            model.box("gate-sett-tan",(x-.12,y,TOP+.035),(x+.12,y+1.00,TOP+.085),turn)
    for row in range(9):
        for j in range(31):
            x=-5.18+row*1.18
            y=-17.53+j*1.131
            model.box("gate-dust" if (row+2*j)%9==0 else "gate-sett-gray",
                      (x,y,TOP+.044),(x+1.13,y+1.085,TOP+.102),turn)

    # Porphyry, black basalt and a two-tone compass rose on each approach.
    for face in (0,1):
        road = turn @ Matrix.Rotation(face*math.pi,4,"Z")
        for i in range(18):
            x=4.69+i*.95
            for j in range(5):
                y=(j-2)*.728
                model.box("gate-porphyry",(x,y-.346,TOP+.049),(x+.92,y+.346,TOP+.14),road)
            for side in (-1,1):
                for line,width,mat in ((1.96,.121,"gate-moulding"),(2.27,.172,"gate-basalt"),
                                       (2.57,.11,"gate-cut-stone")):
                    y=side*line
                    model.box(mat,(x,y-width,TOP+.048),(x+.92,y+width,TOP+.143),road)
        model.frustum("gate-basalt",(13.22,0),TOP+.07,TOP+.15,3.71,3.71,96,road)
        model.frustum("gate-moulding",(13.22,0),TOP+.15,TOP+.202,.53,.47,24,road)
    for front in (-1,1):
        for ring, mat in ((3.06,"gate-moulding"),(3.25,"gate-porphyry"),(3.55,"gate-moulding")):
            for i in range(50):
                angles=(i*math.tau/50+.009,(i+1)*math.tau/50-.009)
                points=[(front*13.22+r*math.cos(a),r*math.sin(a))
                         for r,a in ((ring,angles[0]),(ring+.162,angles[0]),
                                     (ring+.162,angles[1]),(ring,angles[1]))]
                model.prism(mat,points,TOP+.143,TOP+.19,turn)
        for i in range(8):
            a=i*math.tau/8
            r=2.69 if i%2==0 else 1.95
            for side in (-1,1):
                points=[(front*13.22+u*math.cos(v),u*math.sin(v)) for u,v in
                        ((.34,a),(.76,a+side*.386),(r,a))]
                model.prism("gate-moulding" if side==1 else "gate-sett-warm",points,
                            TOP+.141,TOP+.182,turn)

    def leaves(mat: str, position: Vector, radius: tuple[float,float,float]) -> None:
        rings=[]
        for i in range(7):
            angle=math.pi*i/6
            rings.append([(position.x+radius[0]*max(.001,math.sin(angle))*math.cos(a),
                           position.y+radius[1]*max(.001,math.sin(angle))*math.sin(a),
                           position.z-radius[2]*math.cos(angle))
                          for j in range(12) for a in (j*math.tau/12,)])
        model.loft(mat,rings)

    def planter(x: float,y: float,sx: float,sy: float) -> None:
        outline = [(x+u*sx,y+v*sy) for u,v in (
            (-1,-.76),(-.83,-1),(.83,-1),(1,-.76),(1,.76),(.83,1),(-.83,1),(-1,.76))]
        model.prism("gate-cut-stone",outline,TOP+.045,TOP+.40)
        inner = [(x+(a-x)*.91,y+(b-y)*.86) for a,b in outline]
        model.prism("gate-meadow",inner,TOP+.399,TOP+.465)
        for a,b in pairwise([*outline, outline[0]]):
            va,vb = Vector((*a,TOP+.42)),Vector((*b,TOP+.42))
            model.beam(pale,va,vb,.115)
        for j in range(25):
            phi=j*2.4
            r=math.sqrt((j+.3)/25)*.82
            xx=x+sx*r*math.cos(phi)
            yy=y+sy*r*math.sin(phi)
            spread=rng.uniform(.22,.54)
            leaves("gate-boxwood",Vector((xx,yy,TOP+.51)),(spread,spread*.82,spread*.39))
            for k in range(3):
                angle=phi+k*2.3
                leaf = Vector((xx,yy,TOP+.64))+Vector((math.cos(angle),math.sin(angle),.3))*spread*.7
                leaves("gate-leaf",leaf,(spread*.39,spread*.29,spread*.20))
            if j % 2:
                tint = "gate-salvia" if j%3 else "gate-rose"
                for k in range(3):
                    a=phi+k*math.tau/3
                    tip=Vector((xx+.115*math.cos(a),yy+.115*math.sin(a),TOP+.72+spread*.37))
                    leaves(tint,tip,(.115,.108,.119))
    for x,y,sx,sy in ((14.75,-15.35,3.37,2.36), (14.90,14.2,3.37,2.36),
                      (-14.58,-15.55,3.40,2.34), (-14.75,14.50,3.38,2.36)):
        planter(x,y,sx,sy)
        cypress(model,x,y)
        for k in range(10):
            a=k*math.tau/10
            flowering_hedge(model,x+sx*.68*math.cos(a),y+sy*.64*math.sin(a),.84)

    def street_lamp(x: float,y: float) -> None:
        model.frustum("gate-cut-stone",(x,y),TOP,TOP+.28,.51,.44,12)
        for z,h,r0,r1 in ((.27,.41,.35,.25),(.68,2.39,.22,.088),(3.05,.16,.17,.14)):
            model.frustum("gate-iron",(x,y),TOP+z,TOP+z+h,r0,r1,20)
        for side in (-1,1):
            base=Vector((x,y,TOP+2.83))
            points=[base+Vector((0,side*t,.23*math.sin(t*2.7))) for t in (0,.22,.47,.65)]
            sculpted_tube(model,"gate-iron",[(p,.069,.069) for p in points])
            cy=y+side*.65
            model.frustum("gate-lamp",(x,cy),TOP+2.91,TOP+3.62,.193,.249,8)
            for i in range(6):
                a=i*math.tau/6
                model.beam("gate-iron",(x+.19*math.cos(a),cy+.19*math.sin(a),TOP+2.91),
                           (x+.26*math.cos(a),cy+.26*math.sin(a),TOP+3.61),.043)
            model.frustum("gate-iron",(x,cy),TOP+3.58,TOP+3.92,.30,.044,8)
    for x,y in ((14.8,-11.4),(14.8,10.4),(-15.15,-11.2),(-15.15,10.73)):
        street_lamp(x,y)
    for x,y in ((18.45,-14.7),(18.45,14.63),(-18.25,-15.09),(-18.25,14.66)):
        for u in (-.75,.75):
            model.box("gate-iron",(x-.35,y+u-.09,TOP+.09),(x+.32,y+u+.09,TOP+.75))
        for i in range(4):
            u=x-.43+i*.21
            model.box("deck",(u,y-1.043,TOP+.69),(u+.178,y+1.043,TOP+.83))
        model.box("deck",(x+.24,y-1.043,TOP+1.11),(x+.38,y+1.043,TOP+1.36))
        for side in (-1,1):
            yy=y+side*.53
            model.box("gate-cushion",(x-.39,yy-.48,TOP+.818),(x+.20,yy+.48,TOP+.899))
        model.box("gate-cushion",(x+.209,y-.964,TOP+1.13),(x+.283,y+.964,TOP+1.33))
    bevels={"gate-sett-gray":.027,"gate-sett-warm":.028,"gate-sett-tan":.027,
            "gate-sett-charcoal":.024,"gate-cut-stone":.050,"gate-iron":.022,"gate-cushion":.081}
    model.finish(bevels)

    building = Model()
    # Open colonnades, with a wider central processional bay.
    foot=TOP+.31
    capital=foot+11.44
    centres=(-13.40,-8.10,-2.95,2.95,8.10,13.40)

    def steps(depth: float, width: float, z: float) -> None:
        for j in range(3):
            building.box(ashlar if j==0 else stone,(-depth+.17*j,-width+.10*j,z+.073*j),
                         (depth-.17*j,width-.10*j,z+.073*(j+1)))
    steps(4.67,15.06,TOP+.075)

    for i in range(10):
        x = -4.12+i*.824
        for j in range(5):
            y = (j-2)*.69
            building.box("gate-porphyry",(x,y-.33,foot-.03),(x+.80,y+.33,foot+.026))
        for side in (-1,1):
            y=side*1.78
            building.box("gate-basalt",(x,y-.07,foot-.026),(x+.80,y+.07,foot+.026))

    def doric(x: float,y: float,base: float,top: float,size: float) -> None:
        height=top-base
        building.box(ashlar,(x-1.12*size,y-1.12*size,base-.05),(x+1.12*size,y+1.12*size,base+.164))
        building.box(stone,(x-1.04*size,y-1.04*size,base+.155),(x+1.04*size,y+1.04*size,base+.224))
        for offset, upper, r0, r1, mat in (
            (.22,.27,1.036,1.036,pale),(.27,.36,1.036,.998,stone),
            (.36,.45,1,.938,shaft),(.445,.48,.944,.913,pale),
            (height-.99,height-.935,.779,.781,dark),
            (height-.936,height-.883,.795,.795,relief),
            (height-.884,height-.80,.788,.803,shaft),
            (height-.80,height-.756,.811,.811,pale),
            (height-.756,height-.66,.794,.802,shaft),
            (height-.66,height-.547,.822,.85,relief),
            (height-.547,height-.444,.846,.893,pale),
            (height-.444,height-.318,.889,1.026,shaft),
            (height-.318,height-.267,1.030,1.052,pale),
        ):
            building.frustum(mat,(x,y),base+offset,base+upper,r0*size,r1*size,64)
        rings = []
        for z,r in ((.458,.922),(.72,.923),(height*.25,.921),(height*.52,.887),
                    (height*.76,.845),(height-.98,.784)):
            rings.append([(x+rr*math.cos(a),y+rr*math.sin(a),base+z)
                          for i in range(160) for a in (i*math.tau/160,)
                          for rr in (r*size*(1-.084*(1+math.cos(20*a))*.5),)])
        building.loft(shaft,rings)
        for j in range(20):
            a=j*math.tau/20
            building.frustum(relief,(x+.84*size*math.cos(a),y+.84*size*math.sin(a)),
                             top-.654,top-.570,.048*size,.029*size,10)
        for r,z,h,mat in ((1.091,top-.27,.086,stone),(1.143,top-.184,.083,pale),
                           (1.138,top-.101,.101,stone)):
            building.box(mat,(x-r*size,y-r*size,z),(x+r*size,y+r*size,z+h))

    for i,y in enumerate(centres):
        # Narrow centre piers leave the full width of each passage legible.
        thickness=.40 if i not in (0,5) else .58
        for course in range(11):
            low=foot+course*1.04
            high=min(capital,low+1.011)
            if high>low:
                building.box(ashlar if course%3 else stone,(-.82,y-thickness,low),(1.01,y+thickness,high))
        for x in (-2.80,2.80):
            doric(x,y,foot,capital,1.0)
        for side in (-1,1):
            yy=y+side*(thickness+.02)
            building.box(stone,(-.71,yy-.065,foot+.11),(.91,yy+.065,foot+.44))
            building.box(dark,(-.52,yy-.031,foot+4.39),(.62,yy+.031,foot+7.14))
            building.box(relief,(-.58,yy-.060,foot+7.10),(.68,yy+.060,foot+7.32))
            for d in range(5):
                x=-.38+.185*d
                building.beam(relief,(x,yy,foot+4.72),(x,yy,foot+6.70),.08)
    for left,right in pairwise(centres):
        # Coffers and crossing beams remain visible between the open roofs and capitals.
        centre=(left+right)/2
        for x in (-2.27,-1.13,0,1.13,2.27):
            building.box(ashlar,(x-.09,left+.60,capital-.14),(x+.09,right-.60,capital+.03))
        for j in range(3):
            y=centre+(j-1)*1.27
            building.box(relief,(-3.02,y-.064,capital-.125),(3.02,y+.064,capital-.023))

    z=capital
    for depth,width,lo,hi,mat in (
        (3.85,14.99,0,.19,ashlar),(3.93,15.04,.19,.29,pale),
        (3.83,14.96,.29,.88,stone),(3.96,15.07,.88,.99,relief),
        (3.92,15.02,.99,1.16,ashlar),(3.81,14.95,1.16,2.11,dark),
        (4.02,15.13,2.11,2.20,pale),(4.10,15.26,2.20,2.31,stone),
        (4.20,15.34,2.31,2.43,relief),(4.31,15.44,2.43,2.58,pale),
    ):
        building.box(mat,(-depth,-width,z+lo),(depth,width,z+hi))
    for side in (0,math.pi):
        face=Matrix.Rotation(side,4,"Z")
        for j in range(16):
            y=-14.80+j*1.85
            building.box(ashlar,(3.81,y+.035,z+.316),(3.85,y+1.79,z+.867),face)
        for k in range(-11,12):
            y=k*1.31
            building.box(stone,(3.80,y-.25,z+1.13),(4.02,y+.25,z+2.11),face)
            for u in (-.166,0,.166):
                building.beam(pale,(4.035,y+u,z+1.21),(4.035,y+u,z+2.025),.065,face)
            if k<11:
                u=y+.652
                badge = face @ Matrix.Translation((3.78,u,z+1.65)) @ Matrix.Rotation(math.pi/2,4,"Y")
                building.frustum(ashlar,(0,0),0,.083,.273,.256,18,badge)
                for leaf in range(8):
                    a=leaf*math.tau/8
                    petal=badge @ Matrix.Translation((.212*math.cos(a),.212*math.sin(a),.079))
                    building.frustum(relief,(0,0),0,.122,.093,.066,9,petal)
                building.frustum(pale,(0,0),.015,.226,.11,.06,14,badge)
        for j in range(-28,29):
            y=j*.52
            building.box(ashlar,(3.97,y-.13,z+2.09),(4.22,y+.13,z+2.24),face)
    z+=2.58
    building.box(ashlar,(-3.36,-13.24,z),(3.36,13.24,z+1.51))
    for angle in (0,math.pi):
        face=Matrix.Rotation(angle,4,"Z")
        building.box(dark,(3.337,-11.16,z+.20),(3.42,11.16,z+1.25),face)
        for zz,mat in ((.14,stone),(.24,pale),(1.29,pale),(1.382,stone)):
            building.box(mat,(3.32,-11.48,z+zz),(3.62,11.48,z+zz+.09),face)
        for j in range(-10,11):
            y=j*.993
            lean=.12*math.sin(j*1.82+angle)
            sculpted_tube(building,relief,[
                ((3.43,y,z+.31),.125,.23),((3.49,y,z+.51),.154,.22),
                ((3.52,y+lean*.5,z+.73),.133,.154),((3.49,y+lean,z+.92),.092,.109),
            ],face)
            sphere(building,pale,(3.51,y+lean,z+1.01),(.105,.107,.135),face)
            for s in (-1,1):
                bend = .11*s*math.sin(j*.74+angle)
                sculpted_tube(building,relief,[
                    ((3.49,y+lean+s*.104,z+.816),.071,.065),
                    ((3.554,y+s*.235,z+.669+bend),.043,.060),
                    ((3.54,y+s*.37,z+.812+bend),.052,.046),
                ],face)
                building.beam(stone,(3.57,y+s*.043,z+.345),(3.59,y+s*.088+lean*.45,z+.698),.039,face)
            if j in (-9,-5,0,5,9):
                badge=face @ Matrix.Translation((3.46,y-.37,z+.29)) @ Matrix.Rotation(math.pi/2,4,"Y")
                building.frustum(pale,(0,0),0,.185,.182,.149,16,badge)
        for side in (-1,1):
            u=side*12.24
            for k in range(3):
                building.box(stone,(3.35,u-.60,z+.13+.45*k),(3.435,u+.59,z+.53+.45*k),face)
    building.box(pale,(-3.67,-13.58,z+1.51),(3.67,13.58,z+1.70))
    building.box(stone,(-3.57,-13.52,z+1.70),(3.57,13.52,z+1.79))
    building.box("gate-roof",(-3.35,-13.19,z+1.775),(3.35,13.19,z+1.82))
    for i in range(41):
        y=-12.99+i*.65
        building.box("gate-cut-stone",(-3.39,y-.027,z+1.808),(3.39,y+.027,z+1.853))
    for lo,hi,r in ((1.79,2.01,1),(2.01,2.18,.96),(2.18,2.37,.89),(2.37,2.58,.82),(2.58,2.93,.75)):
        building.taper(stone,(-2.92*r,-6.94*r,z+lo),(2.92*r,6.94*r,z+hi),(.92,.96))
    building.box("gate-patina-shadow",(-2.75,-5.01,z+2.93),(2.75,5.01,z+3.13))
    building.box("gate-patina",(-2.69,-4.98,z+3.13),(2.69,4.98,z+3.23))
    quadriga(building,Matrix.Translation((.41,0,z+3.22)) @ Matrix.Diagonal((1.69,1.69,1.428,1)))

    for sign in (-1,1):
        p0,p1=sorted((sign*14.33,sign*19.52))
        building.box(stone,(-3.46,p0,TOP+.13),(3.28,p1,TOP+.38))
        for y in (14.72,16.08,17.48,18.96):
            for x in (-2.85,2.82):
                doric(x,sign*y,TOP+.35,TOP+4.60,.42)
        for depth,lo,hi,mat in ((3.18,4.60,4.86,ashlar),(3.34,4.86,5.02,relief),(3.48,5.02,5.20,pale)):
            building.box(mat,(-depth,p0,TOP+lo),(depth,p1,TOP+hi))
        y0,y1=sorted((sign*19.27,sign*21.52))
        mid=(y0+y1)/2
        for brick in range(8):
            z=TOP+.33+brick*.66
            for i in range(5):
                x=-4.18+i*1.60
                building.box(stone if (i+brick)%3 else ashlar,(x,y0,z),(x+1.56,y1,z+.638))
        # Recess the wall core so each ashlar course has a single visible face.
        building.box(ashlar,(-4.11,y0+.060,TOP+.18),(3.70,y1-.060,TOP+5.60))
        for edge in (y0,y1):
            for x in (-3.70,-.97,1.92):
                building.box(dark,(x-.47,edge-.047,TOP+1.31),(x+.47,edge+.047,TOP+4.33))
                building.box(pale,(x-.59,edge-.086,TOP+4.27),(x+.59,edge+.086,TOP+4.52))
                building.box(relief,(x-.54,edge-.108,TOP+1.22),(x+.54,edge+.108,TOP+1.42))
        block=TOP+5.61
        building.box(pale,(-4.43,y0-.19,block),(3.95,y1+.19,block+.27))
        rise=block+.91
        building.solid("gate-roof",[(-4.46,y0-.21,block+.27),(3.97,y0-.21,block+.27),
                                      (3.97,y1+.21,block+.27),(-4.46,y1+.21,block+.27),
                                      (-4.10,mid,rise),(3.65,mid,rise)],
                       [(0,1,5,4),(2,3,4,5),(1,2,5),(0,4,3)])
        for i in range(22):
            x=-4.34+i*.39
            for y in (y0-.20,y1+.20):
                building.beam("gate-roof",(x,y,block+.30),(max(-4.10,min(3.65,x)),mid,rise+.045),.090)
        building.box(dark,(3.78,mid-.49,TOP+.34),(3.87,mid+.49,TOP+4.16))
        building.box(pale,(3.78,mid-.65,TOP+4.13),(3.98,mid+.65,TOP+4.42))
    details=building.finish({stone:.065,ashlar:.048,relief:.037,pale:.046,
                            dark:.027,"gate-roof":.029})
    for obj in details.values():
        obj.matrix_world=turn @ obj.matrix_world


def quadriga(model: Model, m: Matrix) -> None:
    bronze, shadow, edge = "gate-patina", "gate-patina-shadow", "gate-bronze-edge"
    gilt="gate-gilt"
    model.taper(shadow,(-2.63,-2.90,0),(2.20,2.90,.23),(.98,.99),m)
    model.box(bronze,(-2.61,-2.88,.22),(2.19,2.88,.255),m)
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
        swept_sculpture(model,bronze,sections,m)
        swept_sculpture(model,bronze,[
            ((.83,y,1.73),.30,.38),((1.09,y,2.03),.315,.392),
            ((1.28,y,2.42),.272,.365),((1.45,head_y,head_z-.26),.214,.27),
            ((1.60,head_y,head_z-.035),.176,.194),
        ],m)
        swept_sculpture(model,bronze,[
            ((1.47,head_y,head_z+.08),.136,.15),((1.62,head_y,head_z+.04),.241,.235),
            ((1.81,head_y,head_z-.017),.206,.208),((head_x-.15,head_y,head_z-.28),.147,.156),
            ((head_x,head_y,head_z-.366),.142,.137),((head_x+.10,head_y,head_z-.40),.11,.115),
        ],m)
        for side in (-1,1):
            ear_y = head_y+side*.128
            swept_sculpture(model,edge,[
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
            sphere(model,shadow,(1.79,head_y+side*.193,head_z+.021),(.056,.038,.054),m)
            sphere(model,gilt,(1.54,head_y+side*.221,head_z+.08),(.081,.037,.08),m)
            swept_sculpture(model,gilt,[
                ((1.39,y+side*.276,2.44),.051,.058),
                ((1.43,y+side*.356,2.12),.064,.052),
                ((1.30,y+side*.369,1.92),.055,.058),
                ((1.16,y+side*.35,1.67),.043,.052),
            ],m)
            for rib in range(9):
                t = rib/8
                x = 1.01 + .47*t
                v = y+(head_y-y)*t
                h = 2.31+t*(head_z-2.18)
                sculpted_tube(model,edge if rib%2 else bronze,[
                    ((x,v,h),.067,.078),((x-.03,v+side*.14,h-.093),.071,.066),
                    ((x-.146,v+side*.218,h-.23),.019,.014)],m)
            for fore in (False,True):
                base_x = 1.01 if fore else -.49
                y_leg = y+side*(.24 if fore else .25)
                raised = fore and side == (-1)**index
                knee_x = base_x + (.45 if raised else .13 if fore else -.265)
                toe_x = base_x + (.32 if raised else side*.18 if fore else .17)
                toe_z = .84 if raised else .195
                knee_z = 1.21 if raised else .92 if fore else .83
                swept_sculpture(model,bronze,[
                    ((base_x,y_leg,1.67),.196,.191),
                    ((base_x+.07,y_leg+side*.015,1.37),.169,.131),
                    ((knee_x,y_leg+side*.027,knee_z),.134,.118),
                    ((toe_x-.04,y_leg+side*.06,toe_z+.22),.092,.082),
                    ((toe_x+.09,y_leg+side*.06,toe_z),.125,.121),
                ],m)
                model.beam(shadow,(toe_x-.01,y_leg+side*.06,toe_z+.055),
                           (toe_x+.17,y_leg+side*.06,toe_z+.038),.171,m)
        swept_sculpture(model,shadow,[
            ((.93,y,2.19),.096,.17),((1.00,y,2.52),.101,.170),
            ((1.21,head_y,head_z-.09),.105,.136),((1.43,head_y,head_z+.10),.097,.129),
            ((1.65,head_y,head_z+.20),.046,.086),
        ],m)
        swept_sculpture(model,bronze,[
            ((-.71,y,1.96),.146,.168),((-.95,y+.085,1.74),.139,.141),
            ((-1.07,y+.135,1.44),.108,.139),((-1.19,y+.17,1.07),.071,.094),
            ((-1.10,y+.22,.88),.031,.042),
        ],m)
        swept_sculpture(model,shadow,[
            ((head_x-.04,head_y,head_z-.36),.034,.034),
            ((.88,head_y*.84,head_z-.28),.035,.035),
            ((-.34,y*.58,2.29),.034,.034),((-1.05,-.47+y*.026,2.60),.033,.034),
        ],m)
        for side in (-1,1):
            for j in range(5):
                a=j*math.pi/4
                model.beam(edge,(1.01+math.cos(a)*.18,y+side*(.31+math.sin(a)*.11),1.78),
                           (.935+math.cos(a)*.15,y+side*(.28+math.sin(a)*.10),1.70),.046,m)
            sphere(model,shadow,(head_x+.04,head_y+side*.103,head_z-.365),(.043,.030,.039),m)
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
        # Overlapping primaries fan from the shoulders, with shorter coverts above.
        for layer in range(2):
            for j in range(12):
                t=j/11
                x=-1.84+.14*layer+.13*math.sin(t*math.pi)
                spread = (1.18+.76*t+.09*math.cos(j*2.81))*(1-.26*layer)
                rise = -.26+1.48*t+.18*t*t-.21*layer
                swept_sculpture(model,edge if layer and j%3==0 else bronze,[
                    ((x,side*.16,2.80),.066,.096),
                    ((x-.23,side*.54,2.94+.38*t),.095,.171),
                    ((x-.36,side*(.44+.43*spread),2.94+rise*.62),.068,.145),
                    ((x-.53+.21*t,side*spread,2.94+rise),.012,.014),
                ],m)
        for j in range(7):
            y=side*(.07+j*.14)
            model.beam(gilt,(-.996,y,.64),(-1.045,y,1.47),.043,m)
        sphere(model,gilt,(-1.72,side*1.24,.95),(.167,.102,.159),m)
    swept_sculpture(model,bronze,[
        ((-1.82,0,1.33),.52,.54),((-1.82,0,1.66),.49,.46),((-1.74,0,2.02),.36,.38),
        ((-1.72,0,2.37),.30,.33),((-1.72,0,2.72),.39,.36),((-1.69,0,3.04),.32,.34),
        ((-1.67,0,3.30),.17,.16),
    ],m,drapery=.063)
    sphere(model,bronze,(-1.64,0,3.48),(.27,.28,.334),m)
    sphere(model,shadow,(-1.80,0,3.584),(.234,.294,.28),m)
    sphere(model,edge,(-1.387,0,3.465),(.084,.057,.083),m)
    for i in range(15):
        a=i*math.tau/15
        sphere(model,gilt,(-1.66+.265*math.cos(a),.264*math.sin(a),3.638),(.068,.066,.073),m)
    model.frustum(gilt,(-1.72,0),2.32,2.43,.364,.367,32,m)
    swept_sculpture(model,bronze,[
        ((-1.66,.22,2.94),.19,.185),((-1.40,.46,3.18),.139,.137),
        ((-1.25,.49,3.64),.118,.109),((-1.18,.51,3.77),.114,.127),
    ],m)
    swept_sculpture(model,bronze,[
        ((-1.66,-.22,2.94),.19,.185),((-1.51,-.48,2.63),.158,.139),
        ((-1.43,-.54,2.47),.133,.132),((-1.05,-.47,2.60),.119,.14),
    ],m)
    sphere(model,edge,(-1.05,-.47,2.60),(.136,.135,.124),m)
    model.beam(bronze,(-1.18,.51,3.60),(-1.19,.51,4.97),.128,m)
    wreath = m @ Matrix.Translation((-1.19,.51,4.98)) @ Matrix.Rotation(math.pi/2,4,"Y")
    for k in range(18):
        a,b = k*math.tau/18,(k+1)*math.tau/18
        model.beam(gilt,(.34*math.cos(a),.34*math.sin(a),0),(.34*math.cos(b),.34*math.sin(b),0),.096,wreath)
        leaf = wreath @ Matrix.Rotation(a,4,"Z")
        sphere(model,edge,(.37,0,.011),(.069,.095,.05),leaf)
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


def gothic_lancet(model: Model, frame: Matrix, depth: float, y: float, z: float,
                   width: float, height: float, panel: str, molding: float) -> None:
    half = width/2
    spring = height-width*.62
    def curve(w: float,z0: float,h: float) -> list[tuple[float,float]]:
        return [(y+s*w*(1-q*q),z0+h*q) for s,steps in
                ((-1,range(11)),(1,range(9,-1,-1))) for i in steps for q in (i/10,)]
    opening=[(y-half,z),(y+half,z),*reversed(curve(half,z+spring,height-spring))]
    turn=frame @ Matrix.Rotation(math.pi/2,4,"Z") @ Matrix.Rotation(math.pi/2,4,"X")
    model.prism(panel,opening,depth-.063,depth+.015,turn)
    inner = [(y-half,z),*curve(half,z+spring,height-spring),(y+half,z)]
    outer = [(y-half-molding,z),*curve(half+molding,z+spring-.016,height-spring+molding),
             (y+half+molding,z)]
    for j,((a,b),(c,d)) in enumerate(zip(pairwise(inner),pairwise(outer),strict=True)):
        model.prism("gothic-cut" if j%5 else "gothic-mid",(a,b,d,c),depth-.07,depth+.115,turn)
        model.beam("gothic-cut",(depth+.133,a[0],a[1]),(depth+.133,b[0],b[1]),.064,frame)


def big_ben(model: Model) -> None:
    material("clock-blue", "#163052", rough=.42, metal=.43, vary=.25)
    material("shield-red", "#a53029", rough=.52)
    aged_masonry("tower-stone","#b69a74","#6b5543",grain=1.63,blocks=.81)
    aged_masonry("gothic-cut","#dbc8a1","#8b735b",grain=2.25,blocks=.80)
    aged_masonry("gothic-mid","#bb9e77","#78624d",grain=1.75,blocks=1.05)
    aged_masonry("gothic-shadow","#83705a","#54493c",grain=1.9,blocks=.71)
    material("westminster-oak","#79432c",rough=.68,grain=2.23,bands=.37)
    material("westminster-iron","#203336",rough=.41,metal=.53,grain=1.71)
    material("old-bronze","#5b4c40",rough=.58,metal=.43,grain=2.1,vary=.26)
    material("gothic-glass","#273942",rough=.31,metal=.20,vary=.28,grain=2.9)
    material("tracery-gold","#e5b353",rough=.42,metal=.49,glow=.029,vary=.22)
    weather_surface("tracery-gold","#825635",1.7,.30,.025)
    material("clock-black", "#101d25", rough=.37, metal=.18, vary=.06)
    material("gilt-edge", "#efbe5e", rough=.31, metal=.48, vary=.15)
    material("gilt-shadow", "#a57536", rough=.52, metal=.48, vary=.24)
    material("sandstone-cornice", "#dfc89e", rough=.67, bands=.48, vary=.15)
    material("window-shadow", "#38444a", rough=.46, vary=.13)
    material("lead-came", "#a58d64", rough=.60, metal=.21, vary=.08)
    material("slate-dark", "#263b4c", rough=.45, metal=.18, vary=.16)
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
        rail = Matrix.Rotation(0 if side==1 else math.pi,4,"Z") @ Matrix.Translation((0,9.81,TOP))
        for k in range(10):
            x = k*1.96-9.8
            model.box("gothic-mid",(x,-.27,0),(x+1.93,.27,.29),rail)
            model.box("gothic-cut",(x,-.31,.28),(x+1.93,.31,.38),rail)
        for k in range(51):
            x=k*.392-9.8
            major=k%5==0
            h,r=(1.84,.119) if major else (1.49,.052)
            model.frustum("westminster-iron",(x,0),.36,h,r,r*.87,12,rail)
            if major:
                model.frustum("gilt-shadow",(x,0),h-.16,h-.06,.16,.16,16,rail)
                sphere(model,"gilt-edge",(x,0,h+.025),(.139,.139,.178),rail)
            else:
                model.frustum("westminster-iron",(x,0),h-.07,h+.18,.10,.007,8,rail)
        for h in (.59,1.26):
            model.beam("westminster-iron",(-9.8,0,h),(9.8,0,h),.094,rail)
        for i in range(6):
            flowering_hedge(model,-.36+1.09*i,side*8.35,.77)
        for y in (6.24*side,8.2*side):
            model.box("gothic-mid",(-7.84,y-.49,TOP),(-5.17,y+.49,TOP+.43))
            for dx in (-7.35,-6.58,-5.77):
                flowering_hedge(model,dx,y,.39)
    model.finish({})
    model = Model()
    half = 4.3
    z = TOP
    model.taper("limestone", (-5.0, -5.0, z - 0.1), (5.0, 5.0, z + 2.0), (0.92, 0.92))
    for height, width in ((.19,4.98),(.64,4.87),(1.48,4.75),(1.88,4.65)):
        model.box("sandstone-cornice", (-width,-width,z+height), (width,width,z+height+.071))
    z += 2.0
    # The door sits above the plinth. Scale the stairs with the stonework.
    for face in (0,2):
        entry=Matrix.Rotation(face*math.pi/2,4,"Z")
        for i in range(14):
            height=TOP+4.216-i*.294
            x=5.22+i*.227
            model.box("gothic-mid",(4.21 if not i else x-.27,-1.34,TOP),(x,1.34,height-.062),entry)
            model.box("gothic-cut",(4.21 if not i else x-.23,-1.38,height-.072),(x+.032,1.38,height),entry)
            for side in (-1,1):
                y=side*1.14
                model.frustum("westminster-iron",(x-.09,y),height,height+1.10,.054,.042,12,entry)
                if i in (0,13):
                    model.frustum("westminster-iron",(x-.09,y),height,height+1.29,.102,.093,12,entry)
                    sphere(model,"gilt-edge",(x-.09,y,height+1.34),(.114,.114,.115),entry)
        for side in (-1,1):
            y=side*1.14
            model.beam("old-bronze",(5.13,y,TOP+5.29),(8.081,y,TOP+1.468),.115,entry)
            model.beam("gilt-edge",(5.13,y,TOP+5.34),(8.081,y,TOP+1.518),.071,entry)
    shaft_top = TOP + 30.5
    model.box("tower-stone",(-3.80,-3.80,z),(3.80,3.80,shaft_top))
    for face in range(4):
        face_frame=Matrix.Rotation(face*math.pi/2,4,"Z")
        for i in range(5):
            lower=z+2.11+i*5.10
            for k,y in enumerate((-2.01,0.,2.01)):
                if i==0 and k==1 and face%2==0:
                    gothic_lancet(model,face_frame,4.19,y,lower,1.37,3.78,"westminster-oak",.22)
                    for j in range(10):
                        v=(j-4.5)*.133
                        model.beam("old-bronze",(4.22,v,lower+.14),(4.22,v,lower+2.87),.024,face_frame)
                    for side in (-1,1):
                        for dh in (.47,2.37,2.95):
                            model.beam("westminster-iron",(4.24,side*.64,lower+dh),
                                       (4.24,side*.12,lower+dh),.107,face_frame)
                        sphere(model,"gilt-edge",(4.26,side*.17,lower+1.42),(.092,.084,.091),face_frame)
                    sphere(model,"tracery-gold",(4.22,0,lower+3.28),(.052,.172,.17),face_frame)
                    continue
                else:
                    gothic_lancet(model,face_frame,4.04,y,lower,.77,3.67,"gothic-glass",.132)
                    model.beam("gothic-cut",(4.16,y,lower+.19),(4.16,y,lower+2.96),.076,face_frame)
                    model.beam("old-bronze",(4.13,y-.26,lower+.87),(4.13,y+.26,lower+.87),.055,face_frame)
                model.box("gothic-mid",(3.80,y-.59,lower-.19),(4.51,y+.59,lower+.011),face_frame)
                model.box("gothic-cut",(3.93,y-.62,lower+.019),(4.47,y+.62,lower+.106),face_frame)
                for side in (-1,1):
                    spot=y+side*.57
                    model.beam("gothic-mid",(4.19,spot,lower+.01),(4.19,spot,lower+3.58),.137,face_frame)
            for h,w,mat in ((-.57,4.31,"gothic-shadow"),(-.44,4.62,"gothic-mid"),(-.31,4.60,"gothic-cut")):
                model.box(mat,(3.66,-4.76,lower+h),(w,4.76,lower+h+.107),face_frame)
        for y in (-3.38,-1.03,1.03,3.38):
            for j in range(4):
                low=z+1.16+j*6.55
                depth=4.63-.09*j
                model.taper("gothic-mid",(3.71,y-.273,low),(depth,y+.273,low+6.58),(.81,.72),face_frame)
                model.beam("gothic-cut",(depth-.048,y,low+.20),(depth-.143,y,low+6.15),.129,face_frame)
                model.box("gothic-shadow",(3.91,y-.305,low+.067),(depth+.07,y+.305,low+.236),face_frame)
                model.box("gothic-cut",(4.00,y-.29,low+.218),(depth+.09,y+.29,low+.304),face_frame)
                for k in range(6):
                    zz=low+.51+.97*k
                    x=depth-.105*k/6
                    model.beam("gothic-shadow",(x-.019,y-.216,zz),(x-.019,y+.216,zz),.025,face_frame)
            gothic_lancet(model,face_frame,4.10,y,shaft_top-1.90,.42,1.50,"gothic-shadow",.084)
        for side in (-1,1):
            y=side*4.05
            model.box("gothic-mid",(3.82,y-.24,z),(4.69,y+.25,shaft_top+.2),face_frame)
            model.beam("gothic-cut",(4.71,y,z+.2),(4.71,y,shaft_top+.1),.17,face_frame)
            for j in range(27):
                zz=z+.61+.99*j
                edge=4.67+.085*(j%2)
                model.box("gothic-shadow",(edge,y-.232,zz),(edge+.024,y+.232,zz+.048),face_frame)
    for sx in (-1,1):
        for sy in (-1,1):
            model.box("gothic-cut",(sx*4.25-.24,sy*4.25-.24,z),(sx*4.25+.24,sy*4.25+.24,shaft_top+.24))
    for margin,dz,height,mat in ((.12,-.88,.12,"gilt-shadow"),(.24,-.67,.16,"sandstone-cornice"),
                                  (.44,-.49,.17,"limestone"),(.45,-.31,.12,"sandstone-cornice")):
        edge=half+margin
        model.box(mat,(-edge,-edge,shaft_top+dz),(edge,edge,shaft_top+dz+height))
    z = shaft_top
    clock = 4.8
    model.box("gothic-mid",(-clock,-clock,z),(clock,clock,z+11.0))
    model.box("limestone", (-clock - 0.2, -clock - 0.2, z), (clock + 0.2, clock + 0.2, z + 0.6))
    centre = z + 5.4
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for edge in (-4.61,4.61):
            gothic_lancet(model,turn,clock+.23,edge,z+1.24,.43,7.75,"gilt-shadow",.073)
            model.frustum("gilt-edge",(clock+.31,edge),z+8.98,z+10.20,.146,.012,8,turn)
        model.box("clock-blue", (clock - .1, -4.75, z + .8), (clock + .015, 4.75, z + 10.2), turn)
        for side in (-1, 1):
            for i in range(6):
                y = side * 4.48
                model.box("gold", (clock, y - .14, z + 1.44 + i * 1.48),
                          (clock + .23, y + .14, z + 2.2 + i * 1.48), turn)
        model.box("gold", (clock - 0.05, -4.2, z + 1.1), (clock + 0.08, 4.2, z + 9.8), turn)
        model.box("clock-blue", (clock, -4.0, z + 1.3), (clock + 0.1, 4.0, z + 9.6), turn)
        dial = turn @ Matrix.Translation((clock + 0.1, 0, centre)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        model.frustum("gilt-shadow",(0,0),0,.108,3.73,3.73,96,dial)
        model.frustum("gothic-shadow",(0,0),.107,.126,3.64,3.64,96,dial)
        for k in range(60):
            angle=k*math.tau/60
            radial=dial @ Matrix.Rotation(angle,4,"Z")
            model.prism("tracery-gold",[(3.51,-.062),(3.69,0),(3.51,.062),(3.54,0)],.128,.177,radial)
            if k%5==0:
                sphere(model,"gilt-edge",(3.66,0,.184),(.094,.084,.047),radial)
        model.frustum("gilt-edge", (0, 0), .091, .144, 3.50, 3.47, 72, dial)
        model.frustum("clock-black", (0, 0), .143, .187, 3.44, 3.44, 72, dial)
        model.frustum("clock-black", (0, 0), .184, .194, 3.28, 3.28, 72, dial)
        model.frustum("dial",(0,0),.194,.209,3.20,3.20,96,dial)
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
        for angle, length, width in ((math.radians(235),1.84,.17),(math.radians(120),2.78,.136)):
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
        model.solid("clock-blue", [(clock, -4.2, z + 9.8), (clock, 4.2, z + 9.8), (clock, 0, z + 11.6),
                             (clock + 0.1, -4.2, z + 9.8), (clock + 0.1, 4.2, z + 9.8), (clock + 0.1, 0, z + 11.6)],
                    [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], turn)
        for k in range(-6,7):
            y=k*.52
            point=z+11.32-.39*abs(y)
            model.beam("tracery-gold",(clock+.15,y,z+9.89),(clock+.15,y,point),.053,turn)
            model.beam("tracery-gold",(clock+.16,y-.105,point-.17),(clock+.16,y+.105,point-.17),.055,turn)
        for side in (-1, 1):
            model.beam("gold", (clock + .16, 0, z + 11.57), (clock + .16, side * 4.25, z + 9.84), .19, turn)
    z += 11.0
    model.box("gothic-shadow",(-3.87,-3.87,z),(3.87,3.87,z+5.0))
    for h,width,mat in ((.08,4.64,"gothic-cut"),(.27,4.54,"gothic-mid"),(4.89,4.53,"gothic-mid")):
        model.box(mat,(-width,-width,z+h),(width,width,z+h+.143))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        for y in (-2.2, 0, 2.2):
            gothic_lancet(model,turn,half+.16,y,z+.61,1.32,3.81,"gothic-glass",.169)
            model.beam("gothic-cut",(half+.28,y,z+.79),(half+.28,y,z+3.41),.092,turn)
            for i in range(6):
                h=z+1.17+i*.377
                model.box("old-bronze",(half+.15,y-.54,h),(half+.19,y+.54,h+.080),turn)
            for side in (-1,1):
                yy=y+side*.81
                model.frustum("gothic-mid",(half+.04,yy),z+.52,z+3.81,.15,.10,12,turn)
                model.frustum("tracery-gold",(half+.04,yy),z+3.51,z+4.04,.10,.023,12,turn)
        for y in (-3.68,3.68):
            model.taper("gothic-mid",(3.78,y-.31,z+.39),(4.88,y+.31,z+4.78),(.62,.81),turn)
            for h in (1.06,2.15,3.28,4.39):
                model.box("gothic-cut",(4.13,y-.31,z+h),(4.79,y+.31,z+h+.100),turn)
    z += 5.0
    for h,edge,mat in ((0,4.59,"gothic-mid"),(.22,4.76,"gothic-cut"),(.47,4.65,"gothic-shadow"),
                       (.62,4.72,"gothic-mid"),(.81,4.57,"gothic-cut")):
        model.box(mat,(-edge,-edge,z+h),(edge,edge,z+h+.228))
    for face in range(4):
        frame=Matrix.Rotation(face*math.pi/2,4,"Z")
        for k in range(-8,9):
            y=.502*k
            model.box("gothic-mid",(4.44,y-.112,z+.03),(4.65,y+.112,z+.67),frame)
            model.frustum("gilt-shadow",(4.55,y),z+.83,z+1.18,.110,.013,6,frame)
        for side in (-1,1):
            for h in (2.0,2.8,3.55,4.25):
                offs=.12+(4.6-h)*.145
                y=side*(4.11+offs)
                model.beam("gothic-cut",(4.18,y,z+h-.09),(4.48-offs,y,z+h+.23),.123,frame)
    for sx in (-1, 1):
        for sy in (-1, 1):
            model.frustum("gothic-cut", (sx * (half - 0.1), sy * (half - 0.1)), z + 1.0, z + 5.2, 0.6, 0.02, 4,
                          turn=math.pi / 4, smooth=False)
            model.frustum("gilt-edge", (sx*(half-.1),sy*(half-.1)),z+5.0,z+5.6,.12,.02,6)
            for h,r in ((1.38,.52),(2.35,.43),(3.19,.29),(3.91,.19)):
                model.frustum("sandstone-cornice",(sx*(half-.1),sy*(half-.1)),z+h,z+h+.17,r,r*.83,4,
                              turn=math.pi/4,smooth=False)
    for sx in (-1,1):
        for sy in (-1,1):
            for swap in (False,True):
                path=[]
                for i in range(10):
                    u=i/9
                    x=4.18-1.14*u
                    y=4.15-.73*u
                    h=z+2.52+1.04*u+.49*math.sin(math.pi*u)
                    path.append((sx*(y if swap else x),sy*(x if swap else y),h))
                for i,(a,b) in enumerate(pairwise(path)):
                    model.beam("gothic-cut",a,b,.156-.071*i/9)
                    model.beam("gilt-shadow",(a[0],a[1],a[2]+.078),(b[0],b[1],b[2]+.078),.039)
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
    tower = model.finish({"limestone":.041,"gold":.024,"roof":.030,"clock-blue":.016,"gilt-edge":.015,
                          "gothic-cut":.024,"gothic-mid":.031,"gothic-shadow":.019,"tracery-gold":.012})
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
    cycles = getattr(scene, "cycles", None)
    assert cycles is not None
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


def relief_shadows(scene: bpy.types.Scene) -> None:
    """Preserve contact shadows in mortar and under cornices at sprite size."""
    seen = set()
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        mat = obj.active_material
        if mat is None or mat.name in seen or mat.node_tree is None:
            continue
        seen.add(mat.name)
        tree = mat.node_tree
        shader = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if shader is None:
            continue
        colour = shader.inputs["Base Color"]
        source = colour.links[0].from_socket if colour.links else None
        if source is None:
            continue
        pocket = tree.nodes.new("ShaderNodeAmbientOcclusion")
        assert isinstance(pocket, bpy.types.ShaderNodeAmbientOcclusion)
        assert pocket.outputs
        pocket.samples = 4
        socket(pocket.inputs, "Distance").default_value = 2.55
        shade = tree.nodes.new("ShaderNodeMixRGB")
        assert isinstance(shade, bpy.types.ShaderNodeMixRGB)
        assert shade.inputs and shade.outputs
        shade.blend_type = "MULTIPLY"
        socket(shade.inputs, "Fac").default_value = .69
        tree.links.new(source, shade.inputs["Color1"])
        tree.links.new(pocket.outputs["AO"], shade.inputs["Color2"])
        tree.links.new(shade.outputs["Color"], colour)


def gallery_light(scene: bpy.types.Scene, kind: int) -> None:
    sun = bpy.data.lights["sun"]
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 4.35
    sun.color = (1, .886, .696)
    sun.angle = math.radians(4)
    bpy.data.objects["sun"].rotation_euler = Vector((1.35, -.49, 1.17)).to_track_quat("Z", "Y").to_euler()
    world = scene.world
    assert world and world.node_tree
    sky = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    socket(sky.inputs, "Strength").default_value = .335
    # A broad, cool reflection along the opposite edge separates overlapping forms.
    rim = bpy.data.lights.new("Skylight", "SUN")
    assert isinstance(rim, bpy.types.SunLight)
    rim.energy = 1.22
    rim.color = (.58, .81, 1.)
    rim.angle = math.radians(22)
    fill = bpy.data.objects.new("Skylight", rim)
    fill.rotation_euler = Vector((-1.47, .65, .80)).to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(fill)
    if kind in (60, 110):
        # Bounce from the paving separates the shaded ironwork and clock tracery.
        lamp = bpy.data.lights.new("Paving bounce", "SUN")
        assert isinstance(lamp, bpy.types.SunLight)
        lamp.energy = .88
        lamp.color = (1., .897, .788)
        lamp.angle = math.radians(46)
        bounce = bpy.data.objects.new("Paving bounce", lamp)
        bounce.rotation_euler = Vector((.32, 1.75, .36)).to_track_quat("Z", "Y").to_euler()
        scene.collection.objects.link(bounce)
    scene.view_settings.look = "AgX - High Contrast"  # ty: ignore[invalid-assignment]  # OCIO look.
    scene.view_settings.exposure = .18
    cycles = getattr(scene, "cycles", None)
    assert cycles is not None
    cycles.adaptive_threshold = .016
    cycles.denoising_prefilter = "ACCURATE"


def render(kind: int, path: Path, samples: int = LANDMARK_SAMPLES) -> None:
    setup(samples)
    scene = bpy.context.scene
    assert scene and scene.camera
    gallery_light(scene, kind)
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
    relief_shadows(scene)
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
