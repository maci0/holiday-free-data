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
                mod.segments = 12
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
    socket(tint.inputs, "Fac").default_value = .56 if sand else .52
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
    # A recessed joint behind each dressed stone keeps the base readable at 1×.
    model.box("recess", (.22-half, .22-half, 0), (half-.22, half-.22, TOP - 1.08))
    count = round(half / 2)
    for i in range(4):
        turn = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        step = (2*half-.4)/count
        for j in range(count):
            y = j*step-half
            model.box("plinth", (half-.4, y, 0), (half, y+step-.08, TOP-1.08), turn)
        # Separate coping stones leave a dark mortar line and a chamfered lip.
        for j in range(count):
            y = j*(2*half-1)/count-half
            end = (j+1)*(2*half-1)/count-half
            model.box("coping", (half-1, y, TOP-.48), (half, end-.075, TOP-.14), turn, part="capstone")
        model.box("recess", (half-.96, -half+.96, TOP-.23), (half-.78, half-.96, TOP-.08), turn)
        model.box("plinth", (half-.19, -half, TOP-1.21), (half, half-.19, TOP-.96), turn)
        # Recessed bronze band under the coping, with individual brass rosettes.
        model.box("bronze", (half-.29, -half+.21, TOP-.98), (half-.21, half-.21, TOP-.71), turn)
        for j in range(count):
            y = (j+.5)*step-half
            pin = turn @ Matrix.Translation((half-.21, y, TOP-.845)) @ Matrix.Rotation(math.pi/2, 4, "Y")
            model.frustum("gold", (0, 0), 0, .07, .127, .096, 12, pin)
    rim = half - .45
    model.box("recess", (-rim, -rim, TOP - 1.08), (rim, rim, TOP - .73))
    model.box("coping", (-half, -half, TOP - .73), (half, half, TOP - .47))
    model.box(surface, (1 - half, 1 - half, TOP - .25), (half - 1, half - 1, TOP))
    if surface == "sand":
        rng = random.Random(701)
        for _ in range(450):
            x, y = rng.uniform(-21.8, 21.8), rng.uniform(-21.8, 21.8)
            if max(abs(x), abs(y)) > 17:
                radius = rng.uniform(.06, .32)
                model.frustum(rng.choice(("bedrock", "limestone", "stele")), (x, y),
                              TOP-.04, TOP+radius*.48, radius, radius*.55, 7, smooth=False)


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
    for _ in range(280):
        x, y = rng.uniform(-21, 21), rng.uniform(-21, 21)
        if math.hypot(x, y) < inner:
            continue
        if rng.random() < .28:
            size = rng.uniform(.45, 1.3)
            sphere(model, "pavers", (x, y, TOP), (size, size * .72, size * .52), IDENTITY)
        else:
            for _ in range(6):
                dx, dy = rng.uniform(-.7, .7), rng.uniform(-.7, .7)
                model.beam("leaf" if dx > 0 else "straw", (x, y, TOP - .1),
                           (x + dx, y + dy, TOP + rng.uniform(.35, 1.25)), .13)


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
    # Ahu platform along the screen, statues facing the viewer.
    y = -19.5
    while y < 19.5:
        step = rng.uniform(2.2, 3.4)
        for z0, z1, x0 in ((TOP, TOP + 1.6, -6.6), (TOP + 1.6, TOP + 3.0, -6.4)):
            dressed_stone(model, "ahu", (x0 + rng.uniform(-.1, .1), y, z0),
                          (.4 + rng.uniform(-.15, .15), min(y + step - .08, 19.5), z1), TURN, rng)
        y += step
    model.box("ahu", (-6.2, -19, TOP + 3.0), (0.1, 19, TOP + 3.3), TURN)
    for i in range(28):
        y = -19.1 + i * 1.36
        dressed_stone(model, "pavers", (-1.32, y, TOP + 2.9),
                      (.16, y + 1.28, TOP + 3.34), TURN, rng)
    for i in range(14):
        x0 = 0.6 + rng.uniform(0, 4.5)
        y0 = -16 + i * 2.4 + rng.uniform(-0.4, 0.4)
        model.box("pavers", (x0, y0, TOP), (x0 + rng.uniform(1.2, 2), y0 + rng.uniform(1.2, 2), TOP + 0.35), TURN)
    base = TOP + 3.3
    for y, size, hat in ((-14.6, 0.9, False), (-7.3, 1.0, True), (0, 1.07, False), (7.3, 0.98, True), (14.6, 0.9, False)):
        m = TURN @ Matrix.Translation((-3.1, y, base)) @ Matrix.Scale(size, 4)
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
        model.loft("tuff", rings, m, smooth=False)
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
            sphere(model, "socket", (1.54, side * .95, 10.08), (.13, .58, .31), m)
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
    for i in range(2):
        model.box("ahu", (0, -8 + i, TOP), (2.6 - i, 8 - i, TOP + .55 * (i + 1)), TURN)
    model.finish({"tuff": 0.19, "ahu": 0.12, "pavers": 0.15, "scoria": 0.15})


def stonehenge(model: Model) -> None:
    plinth(model, 23, "grass")
    meadow(model, 30, 19.6)
    rng = random.Random(30)
    erosion = random.Random(730)
    axis = math.radians(60)  # entrance and horseshoe opening face the viewer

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
        lift0, lift1 = min(1, k/3, (96-k)/3), min(1, (k+1)/3, (95-k)/3)
        profile = [(19.45, .01), (18.74, .42), (18.22, .55), (17.76, .36),
                   (17.22, .04), (16.35, .05), (15.8, .26), (15.2, .17), (14.85, .01)]
        for level, ((r0, h0), (r1, h1)) in enumerate(pairwise(profile)):
            s0, s1 = 1+.016*math.sin(a*8)+.009*math.cos(a*15), 1+.016*math.sin(b*8)+.009*math.cos(b*15)
            points = [(r0*s0*math.cos(a), r0*s0*math.sin(a), TOP+h0*lift0+.006),
                      (r1*s0*math.cos(a), r1*s0*math.sin(a), TOP+h1*lift0+.006),
                      (r1*s1*math.cos(b), r1*s1*math.sin(b), TOP+h1*lift1+.006),
                      (r0*s1*math.cos(b), r0*s1*math.sin(b), TOP+h0*lift1+.006)]
            model.solid("ditch" if level == 4 and min(lift0, lift1) > .5 else "bank", points, [(3, 2, 1, 0)])
    ground = TOP + 0.3
    standing = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 22, 23, 25, 26, 27, 28, 29}
    lintels = {29, 0, 1, 2, 3, 4, 5, 6, 7, 8, 13, 21, 22, 26}
    height = 7.05
    for i in range(30):
        angle = axis + math.radians(6 + i * 12)
        if i in standing:
            pillar = height + rng.uniform(-.3, .3)
            frame = stone("sarsen", angle, 13.2, 2.2, 1.25, pillar, z=ground)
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
    for offset, tall, ruined in ((180, 11.6, True), (125, 9.4, False), (-125, 9.4, False),
                                 (70, 8.6, False), (-70, 8.6, False)):
        angle = axis + math.radians(offset)
        tangent = Vector((-math.sin(angle), math.cos(angle), 0))
        centre = Vector((8.0 * math.cos(angle), 8.0 * math.sin(angle), ground))
        turn = Matrix.Rotation(angle, 4, "Z")
        for side in (-1, 1):
            if ruined and side == 1:
                spot = centre + tangent * 2.5 + Vector((-1.5 * math.cos(angle), -1.5 * math.sin(angle), 0))
                model.box("sarsen", (-1.3, -0.9, 0), (1.3, 0.9, 1.5),
                          Matrix.Translation(spot.to_tuple()) @ Matrix.Rotation(angle + 0.4, 4, "Z"))
                model.box("sarsen", (0, -1.3, 0), (tall * 0.9, 1.3, 1.6),
                          Matrix.Translation(spot.to_tuple()) @ Matrix.Rotation(angle + 2.2, 4, "Z"))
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
    material("iron-angle", "#a47049", rough=.49, metal=.42, vary=.23)
    material("iron-upper", "#ad7853", rough=.54, metal=.39, vary=.19)
    material("iron-plate", "#775342", rough=.58, metal=.33, vary=.19)
    weather_surface("iron-angle", "#704c39", 1.18, .38, .044)
    weather_surface("iron-upper", "#896148", .91, .35, .036)
    plinth(model, 23, "lawn")
    model.box("paving", (-17.5, -17.5, TOP - 0.1), (17.5, 17.5, TOP + 0.08))
    for face in range(4):
        turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
        model.box("coping", (0, -2.9, TOP), (22, 2.9, TOP + .14), turn)
        for side in (-1, 1):
            model.box("slate", (0, side * 2.9 - .19, TOP), (22, side * 2.9 + .19, TOP + .17), turn)
            pos = turn @ Vector((16.2, side * 6, TOP + .08))
            lantern(model, *pos)
            for i in range(5):
                pos = turn @ Vector((19.7, side * (5.3 + 3.05 * i), TOP))
                flowering_hedge(model, pos.x, pos.y, 1.55)
    model.frustum("slate", (0, 0), TOP + .12, TOP + .21, 6, 6, 32)
    model.frustum("coping", (0, 0), TOP + .21, TOP + .22, 5.35, 5.35, 32)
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
        for k in range(25):
            t = math.pi * k / 24
            y = 6.4 * math.cos(t)
            z = 1.8 + 8.4 * math.sin(t) ** 0.8
            points.append(Vector((10.2 - z * 0.34, y, base + z)))
        for k, (a, b) in enumerate(zip(points, points[1:])):
            model.beam("iron", a, b, .62, turn, depth=.85)
            chord = Vector((0, 0, .87))
            model.beam("iron-angle", a+chord, b+chord, .24, turn)
            model.beam("iron-plate", a if k%2 else b, b+chord if k%2 else a+chord, .13, turn)
            if 4 <= k <= 20:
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
    model.finish({"pier": 0.2, "deck": 0.06, "iron": .032, "iron-angle": .025, "iron-upper": .024})


def liberty(model: Model) -> None:
    material("granite-dressed", "#c9bfac", rough=.76, vary=.19, grain=1.4)
    material("liberty-copper", "#79a796", rough=.44, metal=.38, vary=.26, grain=1.38)
    weather_surface("liberty-copper", "#467870", 1.08, .59, .13)
    plinth(model, 23, "lawn")
    star = []
    for i in range(22):
        radius = 19.6 if i % 2 == 0 else 13.6
        angle = math.radians(45) + i * math.tau / 22
        star.append((radius * math.cos(angle), radius * math.sin(angle)))
    model.prism("fort", star, TOP - 0.1, TOP + 3.2)
    model.prism("plaza", [(x * 0.95, y * 0.95) for x, y in star], TOP + 3.2, TOP + 3.45)
    for a, b in zip(star, star[1:] + star[:1], strict=True):
        model.beam("coping", (*a, TOP + 3.55), (*b, TOP + 3.55), .54)
    for side in (-1, 1):
        for i in range(4):
            flowering_hedge(model, side * 18, side * (10 + 2.6 * i), 1.65)
            flowering_hedge(model, side * 18, -side * (11 + 2.6 * i), 1.45)
    for i in range(8):
        model.box("granite", (13, -2.6, TOP), (21.7 - .84 * i, 2.6, TOP + .42 * (i + 1)))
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
    for i in range(4):
        turn = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        model.box("recess", (6.95, -1.7, z - 5.55), (7.12, 1.7, z - 1.5), turn)
        model.box("bronze", (7.1, -1.25, z - 5.55), (7.17, 1.25, z - 1.85), turn)
        for course in range(5):
            level = z-5.6+course*1.08
            for y in (-5.35, -2.76, 2.76, 5.35):
                centre = y + math.copysign(.19*(course % 2), y)
                model.taper("granite-dressed", (6.97, centre-1.19, level+.04),
                            (7.14, centre+1.19, level+1.04), (.92, .96), turn)
        model.box("granite-dressed", (6.99, -1.65, z-1.8), (7.24, 1.65, z-1.45), turn)
        for side in (-1, 1):
            y = side*1.46
            model.box("granite-dressed", (7.02, y-.13, z-5.51), (7.24, y+.13, z-1.76), turn)
            model.box("copperdark", (7.16, side*.63-.49, z-5.14), (7.2, side*.63+.49, z-2.41), turn)
        for side in (-1, 1):
            y = side * 4.45
            model.box("granite", (5.7, y - .32, z), (6.12, y + .32, z + 9.45), turn)
            for course in range(8):
                model.box("granite-dressed", (5.78, y-.37, z+course*1.16+.05),
                          (6.09, y+.37, z+course*1.16+1.11), turn)
    z += 10.0
    model.box("granite", (-6.3, -6.3, z), (6.3, 6.3, z + 1.1))
    model.box("granite", (-5.1, -5.1, z + 1.1), (5.1, 5.1, z + 3.0))
    model.box("granite", (-5.5, -5.5, z + 3.0), (5.5, 5.5, z + 3.5))
    for i in range(4):
        turn = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        for j in range(-6, 7):
            model.box("granite", (5.75, j-.24, z-.54), (6.19, j+.24, z+.04), turn)
            model.frustum("bronze", (6.06, j), z+1.1, z+2.15, .091, .072, 12, turn)
        model.beam("bronze", (6.06, -6.1, z+2.15), (6.06, 6.1, z+2.15), .21, turn)
    z += 3.5
    statue(model, z)
    model.finish({"granite": 0.12, "fort": 0.2, "coping": .06, "copper": .032, "granite-dressed": .05})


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
    for left, right in zip(profile, profile[1:]):
        steps = math.ceil((right[0] - left[0]) * 7)
        for j in range(steps):
            height, rx, ry = (a + (b - a) * j / steps for a, b in zip(left, right))
            fold = max(0., 1 - height / 19)
            ring = []
            for i in range(88):
                t = i * math.tau / 88
                wobble = 1 + fold * (.12 * math.sin(9*t + phases[0] + height * .25) +
                                     .05 * math.sin(17*t + phases[1]) + .06 * math.sin(5*t + phases[2]))
                # Gather the mantle in curved pleats over the tablet shoulder.
                bias = height - 3.1 * math.sin(t) - 1.1 * math.sin(t)**2
                pleat = math.exp(-((bias - 13.4) / 3.0)**4) * max(0., math.cos(t))**.5
                wobble += pleat * (.11 + .12 * math.sin(4.4 * bias))
                wobble += .038 * fold * math.sin(27*t - height*.8) * math.sin(10*t + height*.38)**2
                ring.append((rx * wobble * math.cos(t), ry * wobble * math.sin(t), height))
            rings.append(ring)
    model.loft("liberty-copper", rings, m)
    model.frustum("copper", (0, 0), 20.2, 22.6, 1.05, 1.15, 20, m)
    sphere(model, "copper", (0.05, 0, 21.9), (1.25, 1.12, 1.4), m)
    sphere(model, "copper", (-0.75, 0, 21.6), (0.8, 0.9, 0.9), m)
    model.beam("copper", (1.15, 0, 22.2), (1.45, 0, 21.3), 0.32, m, depth=0.42)  # nose
    model.frustum("copper", (0, 0), 22.5, 23.2, 1.42, 1.38, 24, m)
    for k in range(15):
        arc = m @ Matrix.Rotation(math.tau * k / 15, 4, "Z")
        model.box("bronze", (1.37, -.14, 22.67), (1.43, .14, 23.04), arc)
    for side in (-1, 1):
        sphere(model, "copperdark", (1.19, .49 * side, 22.02), (.09, .23, .095), m)
        model.beam("copper", (1.23, side*.23, 22.15), (1.14, side*.71, 22.19), .13, m)
        sphere(model, "copper", (.08, side*1.07, 21.46), (.3, .22, .45), m)
        for k in range(4):
            start = (-.91+.22*k, side*(.68+.095*k), 22.72)
            end = (-.89+.16*k, side*(.81+.063*k), 21.18+.09*k)
            model.beam("copperdark", start, end, .09, m)
    sphere(model, "copperdark", (1.18, 0, 21.13), (.084, .43, .065), m)
    sphere(model, "copper", (1.18, 0, 21.02), (.09, .36, .1), m)
    for k in range(7):
        angle = math.radians(-81 + k * 27)
        ray = m @ Matrix.Translation((0, 0, 22.92)) @ Matrix.Rotation(angle, 4, "X")
        model.taper("copper", (-.45, -.27, .35), (.05, .27, 3.9), (.04, .04), ray)
    # Raised right arm with the torch, then the left arm holding the tablet.
    shoulder, elbow, hand = Vector((0.1, -2.3, 18.8)), Vector((0.95, -3.35, 22.2)), Vector((1.5, -3.8, 26.0))
    model.beam("copper", shoulder, elbow, 1.1, m)
    sphere(model, "copper", (elbow).to_tuple(), (.61, .61, .64), m)
    model.beam("copper", elbow, hand, 0.9, m)
    sphere(model, "copper", (shoulder + Vector((0, -0.1, 0.2))).to_tuple(), (1.0, 1.0, 1.2), m)
    sphere(model, "copper", (hand).to_tuple(), (0.6, 0.6, 0.6), m)
    for j in range(4):
        sphere(model, "copper", (hand.x+.34, hand.y-.23+j*.15, hand.z+.19), (.27, .09, .37), m)
    model.frustum("copper", (hand.x, hand.y), 26.0, 27.6, 0.35, 0.45, 12, m)
    model.frustum("copper", (hand.x, hand.y), 27.6, 28.5, 0.55, 1.05, 16, m)
    model.frustum("gold", (hand.x, hand.y), 28.5, 28.75, 1.25, 1.25, 20, m)
    for k in range(8):
        angle = math.tau * k / 8
        model.beam("gold", (hand.x + .51 * math.cos(angle), hand.y + .51 * math.sin(angle), 27.6),
                   (hand.x + math.cos(angle), hand.y + math.sin(angle), 28.5), .13, m)
    rings = []
    for level, drift, radius in ((28.75, 0, .7), (29, -.08, .94), (29.45, 0, 1.13), (29.9, -.12, .99),
                                 (30.3, -.21, .82), (30.75, -.42, .6), (31.15, -.36, .36), (31.85, .02, .02)):
        rings.append([(hand.x + radius*math.cos(t)*(1+.11*math.sin(5*t+level)),
                       hand.y + drift + radius*math.sin(t)*(1+.08*math.cos(5*t+level)), level)
                      for t in (i * math.tau / 40 for i in range(40))])
    model.loft("flame", rings, m)
    sphere(model, "copper", (0.3, 2.4, 18.4), (0.9, 0.9, 1.1), m)
    model.beam("copper", (0.3, 2.5, 18.3), (0.7, 2.75, 15.4), 0.85, m)
    model.beam("copper", (0.7, 2.75, 15.4), (1.6, 2.0, 16.6), 0.75, m)
    tablet = m @ Matrix.Translation((1.25, 2.85, 17.6)) @ Matrix.Rotation(math.radians(-22), 4, "Y") @ Matrix.Rotation(.28, 4, "X")
    model.box("copper", (-0.32, -0.95, -2.0), (0.32, 0.95, 2.0), tablet)
    model.box("copperdark", (0.3, -0.8, -1.8), (0.34, 0.8, 1.6), tablet)
    for side in (-1, 1):
        model.beam("copper", (.345, side*.8, -1.79), (.345, side*.8, 1.59), .055, tablet)
    for level, line, size in ((.58, "JULY IV", .27), (.14, "MDCCLXXVI", .205)):
        lettering = bpy.data.curves.new("tablet inscription", "FONT")
        assert isinstance(lettering, bpy.types.TextCurve)
        lettering.body = line
        lettering.align_x = "CENTER"
        lettering.size = size
        lettering.extrude = .011
        lettering.materials.append(MATERIALS["liberty-copper"])
        inscription = bpy.data.objects.new("tablet inscription", lettering)
        inscription.matrix_world = tablet @ Matrix(((0, 0, 1, .352), (1, 0, 0, 0), (0, 1, 0, level), (0, 0, 0, 1)))
        scene = bpy.context.scene
        assert scene is not None
        scene.collection.objects.link(inscription)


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
    plinth(model, 23, "lawn")
    for i in range(36):
        angle = math.tau * i / 36
        turn = Matrix.Rotation(angle, 4, "Z")
        model.prism("coping" if i % 3 else "path", [(9, -.77), (13, -1.12), (13, 1.12), (9, .77)],
                    TOP, TOP + .16, turn)
    model.box("path", (12.8, -1.96, TOP), (22, 1.96, TOP + .14))
    for y in (-16, 16):
        for x in (-16, -11, -6, 6, 11, 16):
            cypress(model, x, y)
        for x in range(-18, 19, 3):
            if abs(x) > 4:
                flowering_hedge(model, x, y, 1.45)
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


def sphinx(model: Model) -> None:
    material("sphinx-limestone", "#d5af78", rough=.86, vary=.29, grain=.81, bands=.92)
    material("sphinx-bedding", "#ae895f", rough=.84, vary=.27, grain=1.08, bands=.75)
    weather_surface("sphinx-limestone", "#a47c53", .75, .51, .19)
    weather_surface("sphinx-bedding", "#80624a", 1.04, .35, .15)
    plinth(model, 23, "sand")
    rng = random.Random(108)
    chips = random.Random(804)
    # Quarried bedrock walls behind the monument.
    for i in range(16):
        y = -20 + i * 2.5
        h = rng.uniform(2.4, 3.6)
        dressed_stone(model, "bedrock", (-20, y, TOP-.1),
                      (-17.2+rng.uniform(-.6,.4), y+2.6, TOP+h), IDENTITY, chips)
        x = -20 + i * 2.5
        h = rng.uniform(2.2, 3.4)
        dressed_stone(model, "bedrock", (x, -20, TOP-.1),
                      (x+2.6, -17.2+rng.uniform(-.6,.4), TOP+h), IDENTITY, chips)
    turn = Matrix.Rotation(math.radians(90), 4, "Z")  # local +X (the face) points down-right
    m = Matrix.Translation((2.5, -1.5, TOP)) @ turn
    for i in range(4):
        model.box("bedrock", (-18 + i * .22, -5.7 + i * .2, i * .34),
                  (10 - i * .3, 5.7 - i * .2, (i + 1) * .34), m)
    for side in (-1, 1):
        for x0, x1, width, height in ((5, 10, 2.3, 3.8), (10, 15, 2, 3.15), (15, 17.8, 2.15, 2.62)):
            y = side * 2.75
            for k, (z0, z1, scale) in enumerate(((-.2,.7,1), (.7,1.48,.97), (1.48,height,.92))):
                mat = "sphinx-bedding" if k == 1 else "sphinx-limestone"
                dressed_stone(model, mat, (x0-.12, y-width*scale, z0),
                              (x1+.28, y+width*scale, z1+.04), m, chips)
        for toe in range(4):
            y0 = y-1.47+toe*.98
            length = 1.71 + .096*math.sin(toe*1.15)
            sphere(model, "sphinx-limestone", (17.9, y0, 1.02), (length, .58, 1.07), m)
            sphere(model, "sphinx-bedding", (19.02, y0, 1.77), (.39, .44, .16), m)
        for j in range(7):
            x = -15 + j * 3.5
            model.box("courses", (x, side * 5.1 - .44, .1), (x + 3.45, side * 5.1 + .44, 1.45), m)
    for x in range(-15, 19, 3):
        for y in (-11, 11):
            model.box("bedrock", (x, y, -.1), (x + 2.92, y + 1.8, rng.uniform(.38, .92)), m)
    blob("sphinxbody", "sphinx-limestone", [
        ((-5.0, 0, 4.0), (11.5, 4.3, 3.5), None),
        ((-12.8, 0, 4.0), (5.0, 4.7, 3.7), None),
        ((-12.0, 4.3, 2.0), (5.0, 1.4, 2.0), None),
        ((-12.0, -4.3, 2.0), (5.0, 1.4, 2.0), None),
        ((4.2, 0, 5.4), (3.6, 3.8, 4.6), None),
        ((5.3, 2.55, 4.45), (4.5, 2.6, 3.5), None),
        ((5.3, -2.55, 4.45), (4.5, 2.6, 3.5), None),
        ((-6.0, -4.8, 0.9), (6.0, 0.6, 0.6), None),
    ], m)
    for side in (-1, 1):
        for j in range(12):
            x = -16.2+j*1.66
            y = side*(4.69+.38*math.sin(j*.31))
            dressed_stone(model, "sphinx-bedding" if j % 4 == 0 else "courses",
                          (x, y-.32, 1.21), (x+1.59, y+.32, 2.01+.21*math.sin(j)), m, chips)
    head = m @ Matrix.Translation((5.65, 0, 0)) @ Matrix.Scale(1.32, 4)
    model.taper("limestone", (-2.3, -2.9, 4), (2.26, 2.9, 9.3), (.85, .83), head)
    dressed_stone(model, "headdress", (-2.5, -3.2, 9.3), (2.7, 3.2, 13.39), head, chips)
    model.frustum("headdress", (.14, 0), 13.28, 13.76, 2.36, 2.06, 16, head)
    rings = []
    for z, x, rx, ry in ((7.4, 2, .86, .88), (8, 2.35, 1.19, 1.26), (9.7, 2.3, 1.48, 1.9),
                         (11.3, 2.1, 1.56, 1.84), (12.2, 1.94, 1.47, 1.76)):
        rings.append([(x + rx * math.cos(t), ry * math.sin(t), z) for t in (i * math.tau / 20 for i in range(20))])
    model.loft("face", rings, head)
    model.box("headdress", (2.15, -2.03, 11.51), (3.8, 2.03, 12.12), head)
    model.solid("sphinx-bedding", [(3.49,-.46,9.51), (3.49,.49,9.6), (3.48,.38,10.97), (3.48,-.37,10.99),
                                  (3.84,-.32,9.51), (3.71,.37,9.74), (3.87,.27,10.66), (3.81,-.29,10.73)],
                [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)], head)
    sphere(model, "bedrock", (3.59, 0, 8.77), (.21, .89, .12), head)
    sphere(model, "face", (3.54, 0, 8.55), (.27, .77, .16), head)
    for side in (-1, 1):
        model.beam("headdress", (1.65, side * 2.35, 11.6), (1.8, side * 3.48, 5.6), 1.77, head, depth=2.35)
        for i in range(6):
            y = side * (2.46 + i * .19)
            points = [(2.54+.24*math.sin(math.pi*k/12), y-.88+1.76*k/12, 11.04-i-.11*k/12) for k in range(13)]
            for a, b in zip(points, points[1:]):
                model.beam("sphinx-bedding", a, b, .18, head)
        sphere(model, "shadow", (3.55, side * .81, 10.64), (.18, .62, .21), head)
        model.beam("face", (3.81, side * .22, 11.1), (3.39, side * 1.54, 11.18), .32, head)
        sphere(model, "face", (2.27, side * 2.06, 9.8), (.48, .4, 1.02), head)
    model.box("stele", (14.6, -1.03, 0), (15.23, 1.03, 3.47), m)
    sphere(model, "stele", (14.92, 0, 3.44), (.32, 1.03, .93), m)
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
        for j in range(12):
            x = -16 + j*2.6
            y = side*6
            dressed_stone(model, "courses", (x, y-.84, -.14), (x+2.53, y+.84, rng.uniform(.28, .78)), m, rng)
    model.finish({"courses": .1, "limestone": .25, "headdress": .2, "face": .16, "bedrock": .19,
                  "sphinx-limestone": .14, "sphinx-bedding": .09})


def pyramid(model: Model) -> None:
    material("tura-casing", "#dfcda3", rough=.73, vary=.18, grain=1.14, bands=.24)
    material("pyramid-buff", "#bd9566", rough=.83, vary=.22, bands=.32, grain=.96)
    weather_surface("tura-casing", "#bba074", .89, .33, .093)
    weather_surface("pyramid-buff", "#906743", .85, .47, .139)
    plinth(model, 23, "sand")
    courses, half = 22, 18.6
    height = half * math.tan(math.radians(51.84))
    step = height / courses
    rng = random.Random(125)
    entrance = half * (1 - 6.6 / courses) + .3
    for k in range(courses - 1):
        size = half * (1 - (k + 0.6) / courses) + 0.3
        z = TOP + k * step
        bound = size-.13
        if k in (6, 7):
            model.box("bedrock", (-bound, -bound, z), (entrance-1.12, bound, z+step))
            for a, b in ((-bound, -2.4), (-.9, bound)):
                model.box("bedrock", (entrance-1.12, a, z), (bound, b, z+step))
        else:
            model.box("bedrock", (-bound, -bound, z), (bound, bound, z+step))
        count = max(2, round(size * 1.27))
        for face in range(4):
            turn = Matrix.Rotation(face * math.pi / 2, 4, "Z")
            width = (2*size-.44)/count
            shift = (k%2)*.5 + rng.uniform(-.12,.12)
            joints = [-size] + [-size+(i+shift+rng.uniform(-.14,.14))*width for i in range(1,count)]
            joints.append(size-.44)
            for i, (y, end) in enumerate(pairwise(joints)):
                mat = rng.choice(("courses", "courses", "courses", "pyramid-buff", "limestone", "stele"))
                inset = rng.uniform(-.1, .12)
                spans = [(y, end)]
                if face == 0 and k in (6, 7) and end > -2.4 and y < -.9:
                    spans = [(y, min(end,-2.4)), (max(y,-.9), end)]
                for a, b in spans:
                    if b-a > .08:
                        dressed_stone(model, mat, (size-.58, a, z), (size+inset, b-.026, z+step-.042), turn, rng)
                if k == 0 and (i+3*face) % 13 in (3, 4, 5):
                    model.solid("tura-casing", [(size+.13,y+.04,z), (size+.13,end-.03,z),
                                (size-.79,end-.04,z+step), (size-.79,y+.04,z+step),
                                (size-.89,y+.04,z), (size-.89,end-.03,z)],
                                [(0,1,2,3),(4,5,1,0),(4,0,3),(1,5,2),(5,4,3,2)], turn)
    model.box("shadow", (entrance-1.14, -2.39, TOP+6*step), (entrance-1.08, -.91, TOP+7.91*step))
    model.box("pyramid-buff", (entrance-1.09, -2.38, TOP+6*step), (entrance+.16, -.92, TOP+6.12*step))
    for side in (-1, 1):
        model.beam("tura-casing", (entrance + .23, -1.65, TOP + 8.3 * step),
                   (entrance + .23, -1.65 + side * 1.8, TOP + 7.21 * step), .43)
        model.beam("limestone", (entrance-.08, -1.65, TOP+8.89*step),
                   (entrance+.35, -1.65+side*2.21, TOP+7.68*step), .5)
        model.box("bedrock", (entrance-.21, -1.65+side*.91-.15, TOP+6*step),
                  (entrance+.34, -1.65+side*.91+.15, TOP+7.25*step))
    for _ in range(38):
        x, y = rng.uniform(-21, 21), rng.choice((-1, 1)) * rng.uniform(19.4, 21)
        if rng.random() < 0.5:
            x, y = y, x
        dressed_stone(model, "courses", (x, y, TOP-.2),
                      (x + rng.uniform(.8, 1.6), y + rng.uniform(.8, 1.6), TOP+rng.uniform(.4, .9)), IDENTITY, rng)
    model.finish({"courses": .085, "limestone": .075, "stele": .07, "tura-casing": .063, "pyramid-buff": .077})


def gate(model: Model) -> None:
    plinth(model, 23, "paving")
    for side in (-1, 1):
        for i in range(5):
            flowering_hedge(model, 9.2 + 2.7 * i, side * 19.3, 1.42)
        for x in (8, 18):
            lantern(model, x, side * 15, TOP)
        model.box("slate", (-22, side * 4.9 - .35, TOP), (22, side * 4.9 + .35, TOP + .08))
        model.box("slate", (-22, side * 12.4 - .35, TOP), (22, side * 12.4 + .35, TOP + .08))
    for x in (-14, 14):
        model.frustum("slate", (x, 0), TOP, TOP + .1, 3.6, 3.6, 32)
        model.frustum("coping", (x, 0), TOP + .1, TOP + .13, 3.07, 3.07, 32)
        for i in range(8):
            turn = Matrix.Translation((x, 0, TOP + .13)) @ Matrix.Rotation(i * math.tau / 8, 4, "Z")
            model.prism("slate", [(.16, -.5), (2.83, 0), (.16, .5)], 0, .03, turn)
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
    quadriga(model, Matrix.Translation((.22, 0, z + 3.52)) @ Matrix.Scale(1.27, 4))
    # Guardhouses at both ends, porticoes facing the square.
    for side in (-1, 1):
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
        for dx in (-0.6, 0.9):
            for dy in (-0.15, 0.15):
                model.beam("copper", (dx, y + dy, 0.3), (dx + (0.5 if dx > 0 else 0), y + dy, 1.3), 0.2, m)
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
    material("tower-stone", "#d2bb91", rough=.77, vary=.17, blocks=.72)
    weather_surface("tower-stone", "#9b8362", .57, .32, .11)
    plinth(model, 11, "paving")
    for side in (-1, 1):
        lantern(model, 7.6, side * 7.6, TOP)
        for x in (-8, -5, -2):
            flowering_hedge(model, x, side * 8, 1.42)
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
    model.finish({"limestone": 0.08, "gold": .024, "roof": .04, "clock-blue": .016})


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
    scene.view_settings.view_transform = "Standard"  # ty: ignore[invalid-assignment]  # OCIO profile.
    scene.view_settings.exposure = 0.0
    world = bpy.data.worlds.new("sky")
    if not world.node_tree:
        world.use_nodes = True
    assert world.node_tree is not None
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    # A warm horizon and cool zenith produce a continuous reflection on curved metal.
    sky = world.node_tree
    direction = sky.nodes.new("ShaderNodeTexCoord")
    split = sky.nodes.new("ShaderNodeSeparateXYZ")
    sky.links.new(direction.outputs["Generated"], split.inputs["Vector"])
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
        ("plinth", "#927d62", {"vary": .15, "blocks": .85}),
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
        ("sand", "#dcc18b", {"vary": 0.12, "grain": 0.9}),
        ("paving", "#b2a993", {"vary": .13, "blocks": 1.7}),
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
        ("iron", "#996243", {"vary": 0.12, "rough": 0.6, "metal": 0.25}),
        ("pier", "#d6ccb5", {"vary": 0.08}),
        ("deck", "#bd8955", {"vary": 0.1, "rough": 0.6, "metal": 0.2}),
        ("fort", "#b0a593", {"vary": 0.12, "blocks": 0.8}),
        ("plaza", "#cfc6b4", {"vary": 0.06}),
        ("granite", "#cdbfa8", {"vary": 0.1, "blocks": 0.9}),
        ("recess", "#8f8372", {"vary": 0.08}),
        ("copper", "#6fa592", {"vary": 0.26, "grain": 1.6, "rough": 0.5, "metal": 0.35}),
        ("copperdark", "#4f8070", {"vary": 0.2, "rough": 0.5, "metal": 0.3}),
        ("gold", "#d6a845", {"vary": 0.1, "rough": 0.35, "metal": 0.85}),
        ("flame", "#ffcf5a", {"vary": 0.05, "rough": 0.3, "metal": 0.6, "glow": 0.8}),
        ("marble", "#efe9dc", {"vary": 0.08, "grain": 1.0, "rough": 0.6}),
        ("marbleshade", "#958473", {"vary": 0.08}),
        ("limestone", "#d8b47b", {"vary": 0.16, "bands": 0.6, "grain": 0.8}),
        ("bedrock", "#b99464", {"vary": 0.2, "bands": 0.5, "grain": 1.0}),
        ("headdress", "#ae7949", {"vary": 0.14, "bands": 0.35}),
        ("face", "#d29f63", {"vary": 0.14}),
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


def render(kind: int, path: Path, samples: int = SAMPLES) -> None:
    setup(samples)
    sun = bpy.data.lights["sun"]
    assert isinstance(sun, bpy.types.SunLight)
    sun.energy = 3.35
    sun.color = (1, .95, .86)
    sun.angle = math.radians(6.5)
    world = bpy.context.scene.world if bpy.context.scene else None
    assert world is not None and world.node_tree
    sky = next(node for node in world.node_tree.nodes if node.type == "BACKGROUND")
    socket(sky.inputs, "Strength").default_value = .67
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
    BUILDERS[kind](Model())
    render_frame(path)


def main() -> None:
    with TemporaryDirectory(prefix="holiday-landmarks-") as directory:
        frames = []
        for kind in AUCTION_LANDMARKS:
            frame = Path(directory) / f"{kind}.png"
            render(kind, frame)
            frames.append(str(frame))
        save_sheet(frames, COLUMNS, OUTPUT)


if __name__ == "__main__":
    main()
