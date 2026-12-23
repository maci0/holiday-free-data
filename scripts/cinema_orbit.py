"""Title lettering and the view from orbit for the opening films.

Lettering
    sign = lettering(width=2.4, finish="orbit")     # or finish="shore", mount=True
    sign.root.location = (0, 6, 0)

    The block reads HOLIDAY ISLAND below a half sun. It faces -Y, X runs along the words and Z is up.
    The root sits at the bottom centre: at the ISLAND baseline, or on the ground with mount=True.
    Dimensions are metres. sign.glyphs holds one object per letter or emblem part, sign.size the
    width and height, and sign.faces and sign.trims the two materials.

Orbital sky
    sky, strength = orbital_sky(Altitude=300., Sun=heading_vector(230, 9))
    sky.set("Sun", heading_vector(230, 8))          # inputs of shaders/orbital_sky.osl, also from pose(q)

    A world shader traced per sample: surface map, relief and shadows of clouds, single scattering with
    ozone, airglow, stars and the sun's disc. World Z is the local vertical and +Y the heading. The
    camera may move by metres; the planet stays at orbital distance. A white surface facing the sun has
    a radiance of one, so a sun lamp of strength pi matches it.

Needs art/film-assets/orbit. Shaders run through Open Shading Language, so Cycles must use the CPU.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from math import atan2, cos, hypot, pi, radians, sin
from pathlib import Path
from random import Random
from typing import Any

import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

ASSETS = Path(__file__).resolve().parents[1] / "art/film-assets/orbit"
SHADERS = Path(__file__).resolve().parent / "shaders"

Point = tuple[float, float]
Loop = list[Point]


class Nodes:
    """Build a node tree from calls instead of separate link statements."""

    def __init__(self, tree: Any):
        self.tree = tree

    def add(self, kind: str, *, settings: dict[str, Any] | None = None, **inputs: Any) -> Any:
        node = self.tree.nodes.new(kind)
        for key, value in (settings or {}).items():
            setattr(node, key, value)
        for key, value in inputs.items():
            self.feed(node.inputs[int(key[1:]) if key[1:].isdigit() else key.replace("_", " ")], value)
        return node

    def feed(self, target: Any, value: Any) -> None:
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, target)
        elif target.type == "RGBA" and len(value) == 3:
            target.default_value = (*value, 1)
        else:
            target.default_value = value

    def math(self, operation: str, *values: Any) -> Any:
        return self.add("ShaderNodeMath", settings={"operation": operation},
                        **{f"_{i}": value for i, value in enumerate(values)}).outputs[0]

    def noise(self, vector: Any, scale: float, detail: float = 4., rough: float = .5) -> Any:
        return self.add("ShaderNodeTexNoise", Vector=vector, Scale=scale, Detail=detail,
                        Roughness=rough).outputs[0]

    def stretch(self, vector: Any, factor: Sequence[float]) -> Any:
        return self.add("ShaderNodeVectorMath", settings={"operation": "MULTIPLY"},
                        _0=vector, _1=factor).outputs[0]

    def between(self, value: Any, low: float, high: float, out: Point = (0., 1.)) -> Any:
        return self.add("ShaderNodeMapRange", settings={"interpolation_type": "SMOOTHSTEP"}, Value=value,
                        _1=low, _2=high, _3=out[0], _4=out[1]).outputs[0]

    def mix(self, factor: Any, first: Any, second: Any) -> Any:
        node = self.add("ShaderNodeMix", settings={"data_type": "RGBA"})
        self.feed(node.inputs[0], factor)
        self.feed(node.inputs[6], first)
        self.feed(node.inputs[7], second)
        return node.outputs[2]


def surface(name: str) -> tuple[Any, Nodes, Any]:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = Nodes(material.node_tree)
    return material, nodes, next(n for n in nodes.tree.nodes if n.type == "BSDF_PRINCIPLED")


def link(obj: Any, parent: Any = None) -> Any:
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


# Lettering

def enamel(wear: float) -> Any:
    """Fired ivory enamel: a clear gloss over pigment, thinner and dirtier with wear."""
    material, n, shader = surface("Ivory enamel")
    at = n.add("ShaderNodeNewGeometry").outputs["Position"]
    cloud = n.noise(at, 7., 6., .62)
    speck = n.noise(at, 150., 3., .7)
    grime = n.between(n.math("ADD", cloud, n.math("MULTIPLY", speck, .35)), .92 - .42 * wear, 1.12 - .30 * wear)
    tint = n.mix(n.math("MULTIPLY", grime, .22 + .5 * wear), (.80, .735, .60), (.36, .27, .17))
    n.feed(shader.inputs["Base Color"], tint)
    n.feed(shader.inputs["Roughness"], n.math("ADD", .30, n.math("MULTIPLY", grime, .35)))
    n.feed(shader.inputs["Coat Weight"], 1. - .7 * wear)
    n.feed(shader.inputs["Coat Roughness"], n.math("ADD", .05 + .15 * wear, n.math("MULTIPLY", cloud, .07)))
    ripple = n.math("ADD", n.noise(at, 24., 2.), n.math("MULTIPLY", speck, .05 + .3 * wear))
    bump = n.add("ShaderNodeBump", Strength=.16, Distance=.004, Height=ripple).outputs[0]
    n.feed(shader.inputs["Normal"], bump)
    n.feed(shader.inputs["Coat Normal"], bump)
    return material


def brass(wear: float) -> Any:
    """Brushed brass: grain across the strokes, fingerprints, and brown or green tarnish with wear."""
    material, n, shader = surface("Brushed brass")
    at = n.add("ShaderNodeTexCoord").outputs["Object"]
    grain = n.noise(n.stretch(at, (9., 9., 420.)), 3., 4., .6)
    smudge = n.noise(at, 11., 5., .6)
    tarnish = n.between(smudge, .70 - .38 * wear, .92 - .30 * wear)
    clean = n.mix(grain, (.72, .43, .13), (.90, .61, .25))
    n.feed(shader.inputs["Base Color"], n.mix(n.math("MULTIPLY", tarnish, .35 + .6 * wear), clean,
                                              (.16, .12, .055) if wear < .5 else (.13, .15, .09)))
    n.feed(shader.inputs["Metallic"], n.math("SUBTRACT", 1., n.math("MULTIPLY", tarnish, .8 * wear)))
    rough = n.math("ADD", .17 + .16 * wear, n.math("MULTIPLY", grain, .16))
    n.feed(shader.inputs["Roughness"], n.math("ADD", rough, n.math("MULTIPLY", tarnish, .22)))
    n.feed(shader.inputs["Normal"], n.add("ShaderNodeBump", Strength=.12, Distance=.002, Height=grain).outputs[0])
    return material


def distinct(loop: Loop, gap: float) -> Loop:
    """Drop points closer than gap to their predecessor."""
    points: Loop = []
    for point in loop:
        if not points or hypot(point[0] - points[-1][0], point[1] - points[-1][1]) > gap:
            points.append(point)
    while hypot(points[0][0] - points[-1][0], points[0][1] - points[-1][1]) <= gap:
        points.pop()
    return points


def outlines(text: str, size: float, tracking: float = 1.) -> list[Loop]:
    """Flat closed outlines of a line of text, centred on x with the baseline at zero."""
    data = bpy.data.curves.new(text, "FONT")
    data.font = bpy.data.fonts.load(str(ASSETS / "Seshat.otf"), check_existing=True)
    data.body, data.size, data.space_character = text, size, tracking
    data.align_x, data.fill_mode, data.resolution_u = "CENTER", "NONE", 9
    obj = link(bpy.data.objects.new(text, data))
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ahead: dict[int, list[int]] = defaultdict(list)
    for edge in mesh.edges:
        a, b = edge.vertices
        ahead[a].append(b)
        ahead[b].append(a)
    loops, seen = [], set()
    for start in ahead:
        if start in seen:
            continue
        chain, at = [start], ahead[start][0]
        while at != start:
            chain.append(at)
            at = next(v for v in ahead[at] if v != chain[-2])
        seen.update(chain)
        loops.append(distinct([(mesh.vertices[i].co.x, mesh.vertices[i].co.y) for i in chain], size * 1e-4))
    bpy.data.meshes.remove(mesh)
    bpy.data.objects.remove(obj)
    bpy.data.curves.remove(data)
    return loops


def area(loop: Loop) -> float:
    return .5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, (*loop[1:], loop[0]), strict=True))


def holds(loop: Loop, point: Point) -> bool:
    x, y = point
    inside = False
    for (ax, ay), (bx, by) in zip(loop, (*loop[1:], loop[0]), strict=True):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def glyphs(loops: list[Loop]) -> list[list[Loop]]:
    """Pair each outer contour with its holes. Solid lies to the left of every returned loop."""
    outer, holes = [], []
    for loop in loops:
        depth = sum(holds(other, loop[0]) for other in loops if other is not loop)
        solid = depth % 2 == 0
        (outer if solid else holes).append(loop if (area(loop) > 0) == solid else loop[::-1])
    return [[shape, *(hole for hole in holes if holds(shape, hole[0]))] for shape in outer]


def inset(loop: Loop, distance: float) -> Loop:
    """Move a loop into its solid with mitred corners; folded edges collapse to a point."""
    n = len(loop)
    moved: Loop = []
    for i, (x, y) in enumerate(loop):
        (ax, ay), (bx, by) = loop[i - 1], loop[(i + 1) % n]
        p, q = hypot(x - ax, y - ay), hypot(bx - x, by - y)
        nx, ny, mx, my = -(y - ay) / p, (x - ax) / p, -(by - y) / q, (bx - x) / q
        scale = distance / max(.35, 1 + nx * mx + ny * my)
        moved.append((x + (nx + mx) * scale, y + (ny + my) * scale))
    for _ in range(4):
        for i in range(n):
            j = (i + 1) % n
            across = ((loop[j][0] - loop[i][0]) * (moved[j][0] - moved[i][0])
                      + (loop[j][1] - loop[i][1]) * (moved[j][1] - moved[i][1]))
            if across < 0:
                moved[i] = moved[j] = ((moved[i][0] + moved[j][0]) / 2, (moved[i][1] + moved[j][1]) / 2)
    return moved


def bolder(loop: Loop, distance: float) -> Loop:
    return distinct(inset(loop, -distance), 1e-4)


def channel(name: str, shape: list[Loop], depth: float, lip: float, trim: Any, face: Any) -> Any:
    """Fabricate one letter: returned metal sides, a rounded lip and an enamel face set below it."""
    recess = 1.7 * lip
    profile = [(.25 * lip, 0.), (0., .25 * lip), (0., depth - .5 * lip)]
    profile += [(.5 * lip * (1 - cos(pi * i / 6)), depth - .5 * lip + .5 * lip * sin(pi * i / 6)) for i in range(1, 7)]
    profile.append((lip, depth - recess))
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    slots: list[int] = []

    def cap(distance: float, z: float, slot: int, front: bool) -> None:
        rings = [inset(loop, distance) for loop in shape]
        start = len(vertices)
        vertices.extend((x, -z, y) for ring in rings for x, y in ring)
        flat = [point for ring in rings for point in ring]
        for a, b, c in tessellate_polygon([[Vector((x, y, 0)) for x, y in ring] for ring in rings]):
            (ax, ay), (bx, by), (cx, cy) = flat[a], flat[b], flat[c]
            turn = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if abs(turn) < 1e-14:
                continue
            order = (a, b, c) if (turn > 0) == front else (a, c, b)
            faces.append(tuple(start + k for k in order))
            slots.append(slot)

    for loop in shape:
        n, base = len(loop), len(vertices)
        for distance, z in profile:
            vertices.extend((x, -z, y) for x, y in inset(loop, distance))
        for row in range(len(profile) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((base + row * n + i, base + row * n + j,
                              base + (row + 1) * n + j, base + (row + 1) * n + i))
                slots.append(0)
    cap(profile[0][0], 0., 0, False)
    cap(lip, depth - recess, 1, True)
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.materials.append(trim)
    data.materials.append(face)
    data.polygons.foreach_set("material_index", slots)
    data.polygons.foreach_set("use_smooth", [True] * len(faces))
    data.set_sharp_from_angle(angle=radians(32))
    data.update()
    return link(bpy.data.objects.new(name, data))


def capsule(a: Point, b: Point, width: float) -> Loop:
    turn = atan2(b[1] - a[1], b[0] - a[0])
    return [(x + .5 * width * cos(turn + side + pi * i / 10), y + .5 * width * sin(turn + side + pi * i / 10))
            for (x, y), side in ((b, -pi / 2), (a, pi / 2)) for i in range(11)]


def tube(name: str, a: Vector, b: Vector, size: float, material: Any, parent: Any) -> Any:
    """Square steel section between two points with rounded corners."""
    half = .5 * size
    corner = [(x * (half - .14 * size) + .14 * size * cos(turn + pi * i / 8),
               y * (half - .14 * size) + .14 * size * sin(turn + pi * i / 8))
              for x, y, turn in ((1, 1, 0.), (-1, 1, pi / 2), (-1, -1, pi), (1, -1, 1.5 * pi)) for i in range(5)]
    n, length = len(corner), (b - a).length
    data = bpy.data.meshes.new(name)
    data.from_pydata([(x, y, z) for z in (0., length) for x, y in corner], [],
                     [*((i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)),
                      tuple(reversed(range(n))), tuple(range(n, 2 * n))])
    data.materials.append(material)
    data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    data.set_sharp_from_angle(angle=radians(32))
    obj = link(bpy.data.objects.new(name, data), parent)
    obj.location = a
    obj.rotation_euler = (b - a).to_track_quat("Z", "X").to_euler()
    return obj


def galvanised() -> Any:
    material, n, shader = surface("Weathered galvanised steel")
    at = n.add("ShaderNodeTexCoord").outputs["Object"]
    rust = n.between(n.noise(at, 6., 7., .65), .56, .70)
    n.feed(shader.inputs["Base Color"], n.mix(rust, (.33, .34, .34), (.16, .062, .024)))
    n.feed(shader.inputs["Metallic"], n.math("SUBTRACT", .85, n.math("MULTIPLY", rust, .85)))
    n.feed(shader.inputs["Roughness"], n.math("ADD", .42, n.math("MULTIPLY", rust, .42)))
    return material


@dataclass
class Lettering:
    root: Any
    size: Point
    faces: Any
    trims: Any
    glyphs: list[Any] = field(default_factory=list)


def lettering(width: float = 2.4, finish: str = "orbit", *, mount: bool = False, clearance: float = .55,
              emblem: bool = True, seed: int = 7) -> Lettering:
    """Build the film title as fabricated channel letters.

    finish "orbit" is clean brass and enamel, "shore" the same letters after years of salt air.
    mount adds the steel frame of a roadside sign; clearance is then the height of the ISLAND
    baseline above the ground as a fraction of the width, and the feet reach 0.15 widths below it.
    """
    wear = {"orbit": .08, "shore": .72}[finish]
    # Design units: the HOLIDAY line has a size of one and is about 2.8 wide.
    unit = width / 2.84
    rng = Random(seed)
    face, trim = enamel(wear), brass(wear)
    root = link(bpy.data.objects.new("Holiday Island title", None))
    base = clearance * width / unit if mount else 0.
    sign = Lettering(root, (width, (1.68 if emblem else 1.22) * unit + base * unit), face, trim)
    # The strokes are emboldened so the words still read in a 432-pixel picture.
    parts = [("Holiday", [bolder([(x, y + .56) for x, y in loop], .009) for loop in shape], .150, .0115)
             for shape in glyphs(outlines("Holiday", 1.))]
    parts += [("Island", [bolder(loop, .010) for loop in shape], .100, .0085)
              for shape in glyphs(outlines("ISLAND", .50, 1.55))]
    if emblem:
        cx, cy, r = 0., 1.315, .165
        disc = [(cx + r * cos(pi * i / 48), cy + r * sin(pi * i / 48)) for i in range(49)]
        parts.append(("Half sun", [disc], .10, .0095))
        for i in range(9):
            turn = pi * (i + .5) / 9
            near, far = 1.32 * r, (2.10 if i % 2 == 0 else 1.78) * r
            ray = capsule((cx + near * cos(turn), cy + near * sin(turn)), (cx + far * cos(turn), cy + far * sin(turn)),
                          .034)
            parts.append(("Sun ray", [ray], .06, .007))
        for side in (-1, 1):
            parts.append(("Horizon bar", [capsule((side * .36, cy + .012), (side * 1.06, cy + .012), .030)], .06, .007))
    for name, shape, depth, lip in parts:
        obj = channel(name, [[(x * unit, (y + base) * unit) for x, y in loop] for loop in shape],
                      depth * unit, lip * unit, trim, face)
        obj.parent = root
        # Hand-set letters never share one exact plane.
        obj.location.y = rng.uniform(-.004, .004) * unit
        obj.rotation_euler = (rng.gauss(0, .0025), 0, rng.gauss(0, .003))
        sign.glyphs.append(obj)
    if mount:
        steel, section = galvanised(), .045 * unit
        back = .5 * section
        for height, reach in ((.09, 1.24), (.25, 1.24), (.66, 1.42), (.91, 1.42), *(((1.322, 1.10),) if emblem else ())):
            z = (height + base) * unit
            tube("Sign rail", Vector((-reach * unit, back, z)), Vector((reach * unit, back, z)), section, steel, root)
        for x in (-.86, .86):
            top = Vector((x * unit, back + section, (1.39 if emblem else 1.01) * unit + base * unit))
            foot = Vector((x * unit, back + section, -.15 * width))
            tube("Sign post", foot, top, 1.5 * section, steel, root)
            tube("Raking strut", Vector((x * unit, .62 * unit, -.15 * width)),
                 Vector((x * unit, back + 1.6 * section, (.76 + base) * unit)), section, steel, root)
    return sign


def heading_vector(azimuth: float, elevation: float) -> tuple[float, float, float]:
    """Unit vector for degrees clockwise from +Y and above the horizontal."""
    a, e = radians(azimuth), radians(elevation)
    return sin(a) * cos(e), cos(a) * cos(e), sin(e)


# Orbital sky

@dataclass
class Shader:
    """An Open Shading Language node with named inputs."""
    node: Any

    def set(self, name: str, value: Any) -> None:
        self.node.inputs[name].default_value = value


def script(tree: Any, name: str, inputs: dict[str, Any]) -> Shader:
    """Load scripts/shaders/<name>.osl into a node and switch this scene to Open Shading Language."""
    scene = bpy.context.scene
    if scene.cycles.device != "CPU":
        raise RuntimeError(f"{name}.osl needs Cycles on the CPU; render this take without --device")
    scene.render.engine = "CYCLES"
    scene.cycles.shading_system = True
    text = bpy.data.texts.new(f"{name}.osl")
    text.write((SHADERS / f"{name}.osl").read_text())
    node = tree.nodes.new("ShaderNodeScript")
    node.mode, node.script = "INTERNAL", text
    if missing := inputs.keys() - {socket.name for socket in node.inputs}:
        raise RuntimeError(f"{name}.osl did not compile, or lacks the inputs {sorted(missing)}")
    shader = Shader(node)
    for key, value in inputs.items():
        shader.set(key, value)
    return shader


def orbital_sky(**inputs: Any) -> tuple[Shader, Any]:
    """Make the orbital sky the scene's world; returns its shader and the background's strength socket."""
    world = bpy.context.scene.world = bpy.data.worlds.new("Orbital sky")
    world.use_nodes = True
    nodes = Nodes(world.node_tree)
    shader = script(world.node_tree, "orbital_sky", {"Map": str(ASSETS / "caribbean.jpg"), **inputs})
    nodes.feed(shader.node.inputs["Direction"], nodes.add("ShaderNodeTexCoord").outputs["Generated"])
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    nodes.feed(background.inputs["Color"], shader.node.outputs[0])
    world.cycles.sampling_method, world.cycles.sample_map_resolution = "MANUAL", 512
    return shader, background.inputs["Strength"]


# Eclipse

def eclipsed_sun(distance: float = 100., reach: float = 12., **inputs: Any) -> Shader:
    """Stand the sun's image on a plane at y=distance, one unit per solar radius, centred on the Y axis."""
    bpy.context.scene.world = world = bpy.data.worlds.new("Space")
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs["Strength"].default_value = 0
    material = bpy.data.materials.new("Telescope image of the sun")
    material.use_nodes = True
    nodes = Nodes(material.node_tree)
    nodes.tree.nodes.clear()
    shader = script(nodes.tree, "eclipse", {"Corona": str(ASSETS / "corona.png"), **inputs})
    nodes.feed(shader.node.inputs["At"], nodes.add("ShaderNodeTexCoord").outputs["Object"])
    glow = nodes.add("ShaderNodeEmission", Color=shader.node.outputs[0], Strength=1.)
    nodes.add("ShaderNodeOutputMaterial", Surface=glow.outputs[0])
    data = bpy.data.meshes.new("Sky plane")
    data.from_pydata([(-reach, 0, -reach), (reach, 0, -reach), (reach, 0, reach), (-reach, 0, reach)], [], [(0, 1, 2, 3)])
    data.materials.append(material)
    link(bpy.data.objects.new("Sky plane", data)).location.y = distance
    return shader


def bloom(threshold: float = 1.2, strength: float = .5, size: float = .6, kind: str = "Fog Glow") -> Any:
    """Scatter highlights as a lens does; returns the glare node so pose(q) may change its inputs."""
    scene = bpy.context.scene
    tree = scene.compositing_node_group = bpy.data.node_groups.new("Lens scatter", "CompositorNodeTree")
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    nodes = Nodes(tree)
    layers = nodes.add("CompositorNodeRLayers")
    glare = nodes.add("CompositorNodeGlare", Image=layers.outputs["Image"], Type=kind, Quality="High",
                      Threshold=threshold, Strength=strength, Size=size)
    nodes.feed(nodes.add("NodeGroupOutput").inputs[0], glare.outputs["Image"])
    scene.render.use_compositing = True
    return glare
