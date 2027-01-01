"""Fabric, leather, metal, horn and shearling shaders for garments.

Garment meshes bring their own coordinates: the `weave` UV map in metres along warp and weft, `seam` as the
distance to the nearest stitch line in metres, `run` as the position along it, and `crest` from -1 in a fold to
1 on a ridge. Patterns and stitches therefore keep their real size on every body.
"""

from dataclasses import dataclass
from functools import cache
from typing import cast

import bpy

Colour = str | tuple[float, float, float]


@dataclass(frozen=True)
class Fabric:
    """Thread pitch and relief in metres."""

    rough: float
    sheen: float
    pitch: float
    relief: float
    twill: bool = False
    mottle: float = .06
    crumple: float = .0006
    subsurface: float = 0.


FABRICS = {
    "poplin": Fabric(.72, .22, .00042, .00004, mottle=.03, crumple=.0007),
    "linen": Fabric(.80, .20, .00085, .00012, mottle=.10, crumple=.0014),
    "jersey": Fabric(.86, .35, .0010, .00010, mottle=.05, crumple=.0004),
    "twill": Fabric(.80, .25, .0010, .00010, True, .08, .0008),
    "gabardine": Fabric(.66, .28, .0008, .00007, True, .06, .0007),
    "wool": Fabric(.88, .45, .0011, .00012, True, .10, .0004),
    "tweed": Fabric(.92, .55, .0024, .00030, True, .34, .0004),
    "knit": Fabric(.92, .55, .0046, .00090, mottle=.12, crumple=.0003),
    "silk": Fabric(.34, .10, .00035, .00003, True, .02, .0009),
    "leather": Fabric(.46, .0, .0016, .00014, mottle=.30, crumple=.0009),
    "neoprene": Fabric(.58, .12, .0007, .00004, mottle=.03, crumple=.0003),
    "swim": Fabric(.50, .06, .0006, .00003, mottle=.02, crumple=.0002),
}


def rgb(colour: Colour) -> tuple[float, float, float, float]:
    """Linear colour from a hex string or a linear triple."""
    if not isinstance(colour, str):
        return (*colour, 1.)
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (((p + .055) / 1.055)**2.4 if p > .04045 else p / 12.92 for p in parts)
    return r, g, b, 1.


class Graph:
    """Short node building: numbers become defaults and sockets become links."""

    def __init__(self, name: str) -> None:
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        tree = self.mat.node_tree
        assert tree is not None
        self.tree = tree
        self.shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")

    def node(self, kind: str, **values):
        node = self.tree.nodes.new(kind)
        for key, value in values.items():
            self.put(node.inputs[key.replace("_", " ")], value)
        return node

    def put(self, socket, value) -> None:
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation: str, *values):
        node = self.tree.nodes.new("ShaderNodeMath")
        node.operation = operation
        for socket, value in zip(node.inputs, values):
            self.put(socket, value)
        return node.outputs[0]

    def value(self, name: str):
        node = self.tree.nodes.new("ShaderNodeAttribute")
        node.attribute_name = name
        return node.outputs["Fac"]

    def mix(self, share, a, b):
        node = self.tree.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        for socket, value in zip([s for s in node.inputs if s.type == "RGBA"], (a, b)):
            self.put(socket, value)
        self.put(node.inputs[0], share)
        return next(s for s in node.outputs if s.type == "RGBA")

    def scale(self, colour, factor):
        node = self.tree.nodes.new("ShaderNodeVectorMath")
        node.operation = "SCALE"
        self.put(node.inputs[0], colour[:3] if isinstance(colour, tuple) else colour)
        self.put(node.inputs["Scale"], factor)
        return node.outputs[0]

    def noise(self, vector, scale: float, detail: float = 3., rough: float = .55):
        return self.node("ShaderNodeTexNoise", Vector=vector, Scale=scale, Detail=detail, Roughness=rough).outputs[0]


def material(garment: str, slot: int, look: dict[str, object], pattern: str = "") -> bpy.types.Material:
    """Material for a slot: 0 main, 1 second cloth, 2 button, 3 metal, 4 leather, 5 fur, 6 knit."""
    pick = lambda key, other: cast(Colour, look.get(key, other))
    if slot == 2:
        return horn(pick("button", "#2a211b"))
    if slot == 3:
        return metal(pick("metal", "#a9a08a"))
    if slot == 4:
        return cloth("leather", pick("leather", "#3a2416"))
    if slot == 5:
        return shearling(pick("fur", "#cbb48d"))
    if slot == 6:
        return cloth("knit", pick("knit", "#33241b"), rib=True)
    kind = str(look["fabric"])
    if slot == 1 and garment.endswith("tie"):
        return cloth("silk", pick("second", "#6b1f22"), pattern=pattern or "stripe")
    return cloth(kind, pick("second" if slot else "main", "#888888"), pattern="" if slot == 1 else pattern,
                 wet=float(cast(float, look.get("wet", 0.))))


def dyed_sheen(g: Graph, base: tuple[float, ...], weight: float) -> None:
    """Fuzz in the colour of the cloth: a white sheen draws a pale rim on every fold of dark wool."""
    light = max(base[:3])
    g.shader.inputs["Sheen Weight"].default_value = weight * min(1., .15 + 1.1 * light**.5)
    g.shader.inputs["Sheen Tint"].default_value = (*(.35 + .65 * c / max(light, 1e-3) for c in base[:3]), 1.)


@cache
def cloth(kind: str, colour: Colour, pattern: str = "", rib: bool = False, wet: float = 0.) -> bpy.types.Material:
    """Cloth in one colour. `wet` from 0 to 1 darkens it and lays a water film over the threads."""
    fabric = FABRICS[kind]
    g = Graph(f"{kind} {colour} {pattern} {wet}")
    weave = g.tree.nodes.new("ShaderNodeUVMap")
    weave.uv_map = "weave"
    uv = weave.outputs[0]
    part = g.node("ShaderNodeSeparateXYZ", Vector=uv)
    u, v = part.outputs[0], part.outputs[1]
    turn = 6.28318 / fabric.pitch
    warp = g.math("SINE", g.math("MULTIPLY", g.math("ADD", u, v) if fabric.twill else u, turn))
    weft = g.math("SINE", g.math("MULTIPLY", v, turn * (.35 if rib else 1.)))
    thread = g.math("MULTIPLY", warp, 1. if rib else weft) if not fabric.twill else warp
    seam, run, crest = g.value("seam"), g.value("run"), g.value("crest")
    base = rgb(colour)
    broad = g.noise(uv, 9., 4.)
    fine = g.noise(uv, 420. if kind != "tweed" else 190., 2.)
    shade = g.math("ADD", 1 - fabric.mottle, g.math("MULTIPLY", g.math("ADD", broad, fine), fabric.mottle))
    tone = base
    if pattern:
        tone = _pattern(g, pattern, base, u, v)
    if kind == "tweed":
        fleck = g.math("GREATER_THAN", g.noise(uv, 900., 1.), .62)
        tone = g.mix(g.math("MULTIPLY", fleck, .5), tone, (.42, .34, .24, 1))
    # Cloth fades on ridges and holds dirt and shade in the folds; leather rubs through at the crest.
    worn = .16 if kind == "leather" else .05
    shade = g.math("ADD", shade, g.math("MULTIPLY", crest, worn))
    groove = g.math("EXPONENT", g.math("MULTIPLY", g.math("POWER", g.math("DIVIDE", seam, .0011), 2.), -1.))
    shade = g.math("MULTIPLY", shade, g.math("SUBTRACT", 1., g.math("MULTIPLY", groove, .34)))
    colour_out = g.scale(tone, shade)
    if kind == "leather":
        rub = g.math("MULTIPLY", g.math("SMOOTH_MAX", crest, 0., .2), g.math("SUBTRACT", g.noise(uv, 38., 5.), .30))
        light = tuple(min(1., c * 2.6 + .03) for c in base[:3])
        colour_out = g.mix(g.math("MULTIPLY", rub, 1.1), colour_out, (*light, 1))
    s = g.shader.inputs
    rough = g.math("ADD", fabric.rough - .06, g.math("MULTIPLY", g.noise(uv, 55., 3.), .12))
    if wet:
        # Water fills the fibres, so more light is absorbed; the film breaks up where the cloth stands proud.
        film = g.math("MULTIPLY", wet, g.math("SUBTRACT", 1.15, g.math("MULTIPLY", g.noise(uv, 21., 4.), .7)))
        colour_out = g.scale(colour_out, g.math("SUBTRACT", 1., g.math("MULTIPLY", film, .5)))
        rough = g.math("MULTIPLY", rough, g.math("SUBTRACT", 1., g.math("MULTIPLY", film, .35)))
        g.put(s["Coat Weight"], g.math("MULTIPLY", film, .55))
        s["Coat Roughness"].default_value = .16
        s["Coat IOR"].default_value = 1.33
    g.put(s["Base Color"], colour_out)
    g.put(s["Roughness"], rough)
    dyed_sheen(g, base, fabric.sheen * (1 - wet))
    s["Sheen Roughness"].default_value = .45
    s["Specular IOR Level"].default_value = .5 if kind == "leather" else .22
    # Relief in metres: threads, crumpling, the seam groove with its pucker, and separate stitches.
    tall = g.math("MULTIPLY", thread, fabric.relief)
    crumple = g.math("MULTIPLY", g.noise(uv, 34. if kind != "leather" else 90., 4., .5), fabric.crumple * 2)
    tall = g.math("ADD", tall, crumple)
    if kind == "leather":
        grain = g.node("ShaderNodeTexVoronoi", Vector=uv, Scale=620.).outputs[0]
        tall = g.math("ADD", tall, g.math("MULTIPLY", grain, .00022))
    pucker = g.math("MULTIPLY", g.math("EXPONENT", g.math("MULTIPLY", seam, -160.)), g.math("SINE", g.math("ADD", g.math("MULTIPLY", run, 900.), g.math("MULTIPLY", broad, 14.))))
    tall = g.math("ADD", tall, g.math("MULTIPLY", pucker, .00016))
    tall = g.math("SUBTRACT", tall, g.math("MULTIPLY", groove, .0007))
    dash = g.math("GREATER_THAN", g.math("SINE", g.math("MULTIPLY", run, 6.28318 / .0032)), -.35)
    line = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", seam, .0014)), .00035)
    tall = g.math("ADD", tall, g.math("MULTIPLY", g.math("MULTIPLY", dash, line), .00035))
    bump = g.node("ShaderNodeBump", Height=tall, Strength=1., Distance=1.)
    g.put(s["Normal"], bump.outputs[0])
    return g.mat


def _pattern(g: Graph, pattern: str, base, u, v):
    """Printed or woven patterns in real sizes."""
    pale = tuple(min(.85, c * 2.2 + .10) for c in base[:3]) + (1.,)
    deep = tuple(c * .35 for c in base[:3]) + (1.,)
    wave = lambda x, period, width: g.math("LESS_THAN", g.math("PINGPONG", x, period / 2), width / 2)
    if pattern == "stripe":
        return g.mix(g.math("MULTIPLY", wave(g.math("ADD", g.math("MULTIPLY", u, .8), v), .026, .008), .8), base, pale)
    if pattern == "pinstripe":
        return g.mix(g.math("MULTIPLY", wave(u, .016, .0011), .45), base, pale)
    if pattern == "check":
        both = g.math("ADD", wave(u, .030, .010), wave(v, .030, .010))
        return g.mix(g.math("MULTIPLY", both, .42), base, deep)
    if pattern == "gingham":
        both = g.math("ADD", wave(u, .012, .006), wave(v, .012, .006))
        return g.mix(g.math("MULTIPLY", both, .5), pale, base)
    if pattern == "dots":
        spot = g.node("ShaderNodeTexVoronoi", Vector=g.node("ShaderNodeCombineXYZ", X=u, Y=v).outputs[0], Scale=62., Randomness=0.)
        return g.mix(g.math("LESS_THAN", spot.outputs[0], .24), base, pale)
    if pattern == "leaves":
        where = g.node("ShaderNodeCombineXYZ", X=u, Y=g.math("MULTIPLY", v, .45)).outputs[0]
        bend = g.node("ShaderNodeVectorMath", Vector=where)
        bend.operation = "ADD"
        g.put(bend.inputs[1], g.scale(g.node("ShaderNodeTexNoise", Vector=where, Scale=16.).outputs[1], .05))
        cell = g.node("ShaderNodeTexVoronoi", Vector=bend.outputs[0], Scale=15.)
        first = g.mix(g.math("LESS_THAN", cell.outputs[0], .36), base, pale)
        return g.mix(g.math("LESS_THAN", cell.outputs[0], .16), first, deep)
    raise ValueError(f"Unknown pattern {pattern}")


@cache
def horn(colour: Colour) -> bpy.types.Material:
    g = Graph(f"horn {colour}")
    spot = g.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    base = rgb(colour)
    light = tuple(min(.9, c * 1.9 + .02) for c in base[:3]) + (1.,)
    g.put(g.shader.inputs["Base Color"], g.mix(g.math("MULTIPLY", g.noise(spot, 160., 4.), .6), base, light))
    g.shader.inputs["Roughness"].default_value = .28
    g.shader.inputs["Coat Weight"].default_value = .25
    return g.mat


@cache
def metal(colour: Colour, rough: float = .30) -> bpy.types.Material:
    g = Graph(f"metal {colour}")
    spot = g.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    wear = g.noise(spot, 210., 5., .7)
    base = rgb(colour)
    g.put(g.shader.inputs["Base Color"], g.mix(g.math("MULTIPLY", wear, .7), base, tuple(c * .45 for c in base[:3]) + (1.,)))
    g.shader.inputs["Metallic"].default_value = 1.
    g.put(g.shader.inputs["Roughness"], g.math("ADD", rough - .08, g.math("MULTIPLY", wear, .3)))
    return g.mat


@cache
def shearling(colour: Colour) -> bpy.types.Material:
    """Clipped fleece under the short fibres that `fleece` adds."""
    g = Graph(f"shearling {colour}")
    spot = g.tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    curl = g.noise(spot, 260., 5., .7)
    base = rgb(colour)
    g.put(g.shader.inputs["Base Color"], g.mix(curl, tuple(c * .45 for c in base[:3]) + (1.,), base))
    g.shader.inputs["Roughness"].default_value = .95
    g.shader.inputs["Sheen Weight"].default_value = .8
    bump = g.node("ShaderNodeBump", Height=g.math("MULTIPLY", curl, .007), Strength=1., Distance=1.)
    g.put(g.shader.inputs["Normal"], bump.outputs[0])
    return g.mat
