"""Sea, shore and pool water for the film sets.

Units are metres, seconds and radians, z is up, and every surface is a function of time alone.

    sea = open_sea(wind=7, heading=pi/2, depth=lambda x, y: 4 + .05*y)
    def pose(q):
        ...place the camera first...
        sea.pose(seconds)

A Sea fits its grid to the active camera, so call `sea.pose` after the camera has its lens and transform.
`distant_sea` is the cheap form for water behind the action. `sea.surface(x, y, seconds)` returns the height
and normal under a hull or a swimmer. Headings point where waves travel, counter-clockwise from +x.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import atan2, cos, hypot, log, pi, sin, sqrt, tau
from typing import Any

import bpy
import numpy as np
from mathutils import Vector

G = 9.81
SURFACE_TENSION = 7.4e-5
# Earth radius enlarged by 7/6 for the usual bending of light near the surface.
EARTH = 6_371_000 * 7 / 6
TILE = 256
# Whole waves across a tile at the ends of a band. Twelve hide the repeat, 34 leave 7.5 samples per wave.
BAND = (12., 34.)

RGB = tuple[float, float, float]
Field = np.ndarray
Depth = float | Callable[[Field, Field], Field]
Effect = Callable[[Field, Field, float], tuple[Field | float, Field | float, Field | float]]


@dataclass(frozen=True)
class Water:
    """Optical type in linear RGB: diffuse attenuation per metre and reflectance of bottomless water."""

    fade: RGB
    deep: RGB
    floor: RGB = (.56, .48, .36)


OCEAN = Water((.34, .062, .032), (.0025, .017, .038))
TROPICAL = Water((.38, .078, .066), (.004, .027, .044), (.52, .47, .38))
COASTAL = Water((.48, .15, .17), (.009, .036, .036))
HARBOR = Water((.70, .28, .40), (.013, .030, .021), (.20, .18, .12))
POOL = Water((.30, .040, .022), (.010, .110, .150), (.55, .74, .78))


# ---------------------------------------------------------------- node helpers

class Graph:
    """Short calls for building a shader tree. Arguments may be sockets or constants."""

    def __init__(self, tree: bpy.types.NodeTree) -> None:
        self.tree = tree

    def node(self, kind: str, **settings: Any) -> bpy.types.Node:
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        return node

    def link(self, value: Any, socket: bpy.types.NodeSocket) -> None:
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, (tuple, list)) and len(value) == 3 and socket.type == "RGBA":
            socket.default_value = (*value, 1)
        else:
            socket.default_value = value

    def feed(self, node: bpy.types.Node, **values: Any) -> bpy.types.Node:
        for key, value in values.items():
            self.link(value, node.inputs[key.replace("_", " ")])
        return node

    def math(self, operation: str, *values: Any, clamp: bool = False) -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeMath", operation=operation, use_clamp=clamp)
        for value, socket in zip(values, node.inputs):
            self.link(value, socket)
        return node.outputs[0]

    def vector(self, operation: str, *values: Any) -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeVectorMath", operation=operation)
        for value, socket in zip(values, node.inputs):
            self.link(value, socket)
        return node.outputs["Value" if operation in {"DOT_PRODUCT", "LENGTH", "DISTANCE"} else "Vector"]

    def ramp(self, value: Any, low: float, high: float, start: float = 0., end: float = 1.,
             smooth: bool = True) -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        for value_, socket in zip((value, low, high, start, end), node.inputs):
            self.link(value_, socket)
        return node.outputs[0]

    def mix(self, factor: object, first: object, second: object, blend: str = "MIX") -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend, clamp_factor=True)
        sockets = [s for s in node.inputs if s.type == "RGBA"]
        self.link(factor, node.inputs[0])
        self.link(first, sockets[0])
        self.link(second, sockets[1])
        return next(s for s in node.outputs if s.type == "RGBA")

    def attribute(self, name: str, output: str = "Fac") -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeAttribute", attribute_name=name)
        return node.outputs[output]

    def noise(self, vector: object, scale: float, detail: float = 3., roughness: float = .5,
              dimensions: str = "3D", w: object = 0.) -> bpy.types.Node:
        node = self.node("ShaderNodeTexNoise", noise_dimensions=dimensions)
        self.feed(node, Vector=vector, Scale=scale, Detail=detail, Roughness=roughness)
        if dimensions == "4D":
            self.link(w, node.inputs["W"])
        return node

    def voronoi(self, vector: object, scale: float, feature: str = "F1", w: object = None) -> bpy.types.Node:
        node = self.node("ShaderNodeTexVoronoi", feature=feature)
        if w is not None:
            node.voronoi_dimensions = "4D"
            self.link(w, node.inputs["W"])
        return self.feed(node, Vector=vector, Scale=scale)

    def shader_mix(self, factor: object, first: object, second: object) -> bpy.types.NodeSocket:
        node = self.node("ShaderNodeMixShader")
        for value, socket in zip((factor, first, second), node.inputs):
            self.link(value, socket)
        return node.outputs[0]


def new_material(name: str) -> tuple[bpy.types.Material, Graph, bpy.types.Node]:
    """Return an empty material, its graph and its output node."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.node_tree.nodes.clear()
    graph = Graph(material.node_tree)
    return material, graph, graph.node("ShaderNodeOutputMaterial")


def _copy_sky(graph: Graph, direction: bpy.types.NodeSocket) -> tuple[object, object] | None:
    """Rebuild the world's background colour inside a material, looked up along `direction`."""
    world = bpy.context.scene.world
    if world is None or world.node_tree is None:
        return None
    grounds = [n for n in world.node_tree.nodes if n.type == "BACKGROUND" and n.outputs[0].is_linked]
    if not grounds:
        return None
    # Prefer a sky with a texture behind it over a flat fill light.
    ground = max(grounds, key=lambda n: n.inputs["Color"].is_linked)
    made: dict[str, bpy.types.Node] = {}

    def clone(old: bpy.types.Node) -> bpy.types.Node:
        if old.name in made:
            return made[old.name]
        new = made[old.name] = graph.tree.nodes.new(old.bl_idname)
        for prop in old.bl_rna.properties:
            if prop.identifier in {"parent", "name", "location", "location_absolute", "select", "rna_type"}:
                continue
            if prop.type == "POINTER" and prop.identifier in {"color_ramp", "mapping", "color_mapping",
                                                               "texture_mapping", "image_user"}:
                source, target = getattr(old, prop.identifier), getattr(new, prop.identifier)
                if prop.identifier == "color_ramp":
                    target.color_mode, target.interpolation = source.color_mode, source.interpolation
                    while len(target.elements) < len(source.elements):
                        target.elements.new(1)
                    for a, b in zip(target.elements, source.elements):
                        a.position, a.color = b.position, b.color
                elif prop.identifier in {"color_mapping", "texture_mapping"}:
                    for sub in source.bl_rna.properties:
                        if not sub.is_readonly and sub.type != "POINTER":
                            setattr(target, sub.identifier, getattr(source, sub.identifier))
            elif not prop.is_readonly:
                try:
                    setattr(new, prop.identifier, getattr(old, prop.identifier))
                except (AttributeError, TypeError):
                    pass
        for index, socket in enumerate(old.inputs):
            if index >= len(new.inputs):
                break
            if socket.is_linked:
                follow(socket.links[0], new.inputs[index])
            elif socket.name == "Vector" and old.type in {"TEX_SKY", "TEX_ENVIRONMENT"}:
                graph.link(direction, new.inputs[index])
            elif hasattr(socket, "default_value"):
                new.inputs[index].default_value = socket.default_value
        return new

    def follow(link: bpy.types.NodeLink, target: bpy.types.NodeSocket) -> None:
        source = link.from_node
        if source.type in {"TEX_COORD", "NEW_GEOMETRY"}:
            graph.link(direction, target)
        else:
            index = list(source.outputs).index(link.from_socket)
            graph.link(clone(source).outputs[index], target)

    found = []
    for name in ("Color", "Strength"):
        socket = ground.inputs[name]
        if socket.is_linked:
            source = socket.links[0].from_node
            index = list(source.outputs).index(socket.links[0].from_socket)
            found.append(clone(source).outputs[index])
        else:
            found.append(tuple(socket.default_value)[:3] if name == "Color" else socket.default_value)
    return found[0], found[1]


def _veil(graph: Graph, shader: bpy.types.NodeSocket, visibility: float, color: RGB | None,
          strength: float = 1.) -> bpy.types.NodeSocket:
    """Blend a surface toward the sky just above the horizon as the camera ray gets longer."""
    geometry = graph.node("ShaderNodeNewGeometry")
    path = graph.node("ShaderNodeLightPath")
    away = graph.vector("SCALE", geometry.outputs["Incoming"])
    away.node.inputs["Scale"].default_value = -1
    split = graph.node("ShaderNodeSeparateXYZ")
    graph.link(away, split.inputs[0])
    lift = graph.node("ShaderNodeCombineXYZ")
    graph.link(split.outputs[0], lift.inputs[0])
    graph.link(split.outputs[1], lift.inputs[1])
    graph.link(graph.math("MAXIMUM", split.outputs[2], .012), lift.inputs[2])
    direction = graph.vector("NORMALIZE", lift.outputs[0])
    sky = (color, strength) if color else _copy_sky(graph, direction)
    if sky is None:
        return shader
    glow = graph.node("ShaderNodeEmission")
    graph.link(sky[0], glow.inputs["Color"])
    graph.link(sky[1], glow.inputs["Strength"])
    # Koschmieder: contrast falls to two percent at the visibility distance.
    seen = graph.math("EXPONENT", graph.math("MULTIPLY", path.outputs["Ray Length"], -3.912 / visibility))
    amount = graph.math("MULTIPLY", graph.math("SUBTRACT", 1, seen), path.outputs["Is Camera Ray"])
    return graph.shader_mix(amount, shader, glow.outputs[0])


def add_haze(material: bpy.types.Material, visibility: float = 30_000., color: RGB | None = None,
             strength: float = 1.) -> None:
    """Give any material the same distance haze as the sea. Call it once the world sky exists."""
    graph = Graph(material.node_tree)
    output = next(n for n in material.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    if output.inputs["Surface"].is_linked:
        shader = output.inputs["Surface"].links[0].from_socket
        graph.link(_veil(graph, shader, visibility, color, strength), output.inputs["Surface"])


# ---------------------------------------------------------------- wave spectrum

def smooth(low: float, high: float, value: Field) -> Field:
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def _quantile(fraction: float) -> float:
    """Upper-tail point of the normal distribution, Abramowitz and Stegun 26.2.23."""
    s = sqrt(-2 * log(min(.499, max(1e-9, fraction))))
    return s - (2.515517 + .802853 * s + .010328 * s * s) / (1 + 1.432788 * s + .189269 * s * s + .001308 * s**3)


class _Band:
    """One periodic tile that carries a narrow range of wavelengths."""

    def __init__(self, longest: float, seed: int, turn: float, energy: Callable[[Field, Field], Field],
                 low: float, high: float) -> None:
        self.size = longest * BAND[0]
        self.shortest = self.size / BAND[1]
        self.turn = turn
        cell = tau / self.size
        axis = np.fft.fftfreq(TILE, 1 / TILE) * cell
        u, v = np.meshgrid(axis, axis)
        self.kx = u * cos(turn) - v * sin(turn)
        self.ky = u * sin(turn) + v * cos(turn)
        k = np.hypot(self.kx, self.ky)
        inside = (k >= low) & (k < high)
        k = np.where(k > 0, k, 1)
        self.omega = np.sqrt(G * k + SURFACE_TENSION * k**3)
        rng = np.random.default_rng(seed)
        power = np.where(inside, energy(k, np.arctan2(self.ky, self.kx)), 0) * cell**2
        # Rayleigh amplitudes and uniform phases make a Gaussian sea.
        gauss = rng.standard_normal((2, TILE, TILE))
        self.amplitude = (gauss[0] + 1j * gauss[1]) * np.sqrt(power)
        self.unit = self.kx / k, self.ky / k
        self.k = k
        self.variance = float(power.sum())
        self.slope = float((power * k * k).sum())
        self.mirror = np.roll(np.arange(TILE)[::-1], 1)

    def _pair(self, first: Field, second: Field) -> tuple[Field, Field]:
        """Real parts of two spectra from a single transform."""
        both = []
        for spectrum in (first, second):
            flipped = np.conj(spectrum[np.ix_(self.mirror, self.mirror)])
            both.append(.5 * (spectrum + flipped))
        out = np.fft.ifft2((both[0] + 1j * both[1]).astype(np.complex64)) * TILE**2
        return out.real, out.imag

    def displacement(self, seconds: float) -> Field:
        """Horizontal and vertical particle offsets, TILE*TILE by 3."""
        now = self.amplitude * np.exp(-1j * self.omega * seconds)
        x, y = self._pair(1j * self.unit[0] * now, 1j * self.unit[1] * now)
        z, _ = self._pair(now, np.zeros_like(now))
        return np.stack((x, y, z), -1).reshape(-1, 3).astype(np.float32)

    def convergence(self, seconds: float) -> Field:
        """Surface squeeze, positive where crests gather water."""
        now = self.amplitude * np.exp(-1j * self.omega * seconds)
        out, _ = self._pair(self.k * now, np.zeros_like(now))
        return out.reshape(-1, 1).astype(np.float32)

    def sample(self, table: Field, x: Field, y: Field) -> Field:
        scale = TILE / self.size
        c, s = cos(self.turn) * scale, sin(self.turn) * scale
        u, v = x * c + y * s, y * c - x * s
        i, j = np.floor(u), np.floor(v)
        fu, fv = (u - i).astype(np.float32)[:, None], (v - j).astype(np.float32)[:, None]
        i, j = i.astype(np.int64) & TILE - 1, (j.astype(np.int64) & TILE - 1) * TILE
        ii, jj = i + 1 & TILE - 1, j + TILE & TILE * TILE - 1
        out = np.take(table, j + i, 0) * (1 - fu)
        out += np.take(table, j + ii, 0) * fu
        out *= 1 - fv
        far = np.take(table, jj + i, 0) * (1 - fu)
        far += np.take(table, jj + ii, 0) * fu
        out += far * fv
        return out


class Ocean:
    """A JONSWAP wind sea with directional spread plus one swell train.

    wind is in m/s at ten metres, fetch in metres, swell is a significant height in metres. chop scales the
    horizontal particle motion that sharpens crests. shortest is the smallest wave given geometry.
    """

    def __init__(self, wind: float = 7., heading: float = 0., *, fetch: float = 120_000., swell: float = .6,
                 swell_period: float = 9., swell_heading: float | None = None, chop: float = 1., seed: int = 1,
                 shortest: float = .02) -> None:
        self.wind, self.heading, self.chop = wind, heading, chop
        wind = max(wind, .5)
        peak = 22 * (G * G / (wind * fetch))**(1 / 3)
        alpha = .076 * (wind * wind / (fetch * G))**.22
        toward = heading if swell_heading is None else swell_heading
        swell_peak = tau / swell_period

        def energy(k: Field, theta: Field) -> Field:
            omega = np.sqrt(G * k + SURFACE_TENSION * k**3)
            slope = (G + 3 * SURFACE_TENSION * k * k) / (2 * omega)
            ratio = omega / peak
            width = np.where(ratio < 1, .07, .09)
            boost = 3.3**np.exp(-(ratio - 1)**2 / (2 * width**2))
            sea = alpha * G * G / omega**5 * np.exp(-1.25 * np.minimum(ratio**-4, 60)) * boost
            # Donelan and Banner spreading: narrow at the peak, broad for short waves.
            beta = np.where(ratio < .95, 2.61 * np.maximum(ratio, .56)**1.3,
                            np.where(ratio < 1.6, 2.28 * ratio**-1.3,
                                     10**(-.4 + .8393 * np.exp(-.567 * np.log(np.maximum(ratio, 1e-3)**2)))))
            off = (theta - heading + pi) % tau - pi
            spread = beta / (2 * np.tanh(beta * pi)) / np.cosh(beta * off)**2
            # JONSWAP alone leaves the short waves flatter than measured slopes, so lift the tail toward them.
            total = sea * spread * (1 + (.35 + .05 * wind) * smooth(1.5, 14., k))
            if swell > 0:
                sigma = .07 * swell_peak
                train = (swell / 4)**2 / (sigma * sqrt(tau)) * np.exp(-(omega - swell_peak)**2 / (2 * sigma**2))
                turn = (theta - toward + pi) % tau - pi
                total = total + train * 3.4 * np.exp(-(turn / .165)**2 / 2) / (.165 * sqrt(tau) * 3.4)
            return total * slope / k

        longest = max(tau * G / (peak * .62)**2, G * swell_period**2 / tau * 1.5 if swell else 0)
        ratio = BAND[1] / BAND[0]
        self.bands: list[_Band] = []
        index = 0
        while longest > shortest:
            low, high = tau / longest, tau / longest * ratio
            self.bands.append(_Band(longest, seed * 101 + index, .41 + 1.13 * index, energy, low, high))
            longest /= ratio
            index += 1
        self.height = 4 * sqrt(sum(b.variance for b in self.bands))
        self.dominant = tau * G / min(peak, swell_peak if swell > .3 else peak)**2
        # Ripples below the shortest band only soften the mirror a little. Cox and Munk's total would blur it.
        # Waves shorter than the last band still roughen the mirror, by the same share per octave.
        lost = self.bands[-1].slope * log(max(1., shortest / .02)) / log(ratio)
        self.slope = .0008 + .00009 * wind + sum(b.slope for b in self.bands) + lost
        self._tables: dict[tuple[int, float, str], Field] = {}

    def _table(self, index: int, seconds: float, kind: str) -> Field:
        key = index, round(seconds, 6), kind
        if key not in self._tables:
            if len(self._tables) > 96:
                self._tables.clear()
            self._tables[key] = getattr(self.bands[index], kind)(seconds)
        return self._tables[key]

    def offsets(self, x: Field, y: Field, seconds: float, weights: Sequence[Field | float] | None = None) -> Field:
        """Displacement of the water that rests at (x, y), N by 3."""
        total = np.zeros((len(x), 3), np.float32)
        for index, band in enumerate(self.bands):
            weight = 1. if weights is None else weights[index]
            if isinstance(weight, np.ndarray):
                used = np.nonzero(weight > .001)[0]
                if not len(used):
                    continue
                part = band.sample(self._table(index, seconds, "displacement"), x[used], y[used])
                total[used] += part * weight[used, None]
            elif weight:
                total += band.sample(self._table(index, seconds, "displacement"), x, y) * weight
        total[:, :2] *= self.chop
        return total

    def whitecaps(self, x: Field, y: Field, seconds: float, coverage: float, life: float = 3.4,
                  steps: int = 8) -> Field:
        """Foam left by crests that broke within the last few seconds, 0 to 1."""
        # Short waves crease without entraining air, very long ones never get steep enough.
        chosen = [i for i, b in enumerate(self.bands) if 1.2 < b.shortest * 1.7 < 45]
        if not chosen or coverage <= 0:
            return np.zeros(len(x), np.float32)
        sigma = sqrt(sum(self.bands[i].slope for i in chosen))
        start = _quantile(1.7 * coverage) * sigma
        foam = np.zeros(len(x), np.float32)
        for step in range(steps):
            age = step * life / steps
            total = sum(self.bands[i].sample(self._table(i, seconds - age, "convergence"), x, y)[:, 0]
                        for i in chosen)
            fresh = np.clip((total - start) / (1.15 * sigma), 0, 1)
            np.maximum(foam, fresh * (1 - age / life)**1.4, out=foam)
        return foam


# ---------------------------------------------------------------- sea surface

def _stretch(values: Field, at: Field, count: int, axis: int) -> Field:
    """Linear fill of the rows or columns between the sampled ones."""
    wanted = np.arange(count)
    high = np.clip(np.searchsorted(at, wanted), 1, len(at) - 1)
    share = ((wanted - at[high - 1]) / (at[high] - at[high - 1])).astype(np.float32)
    share = share[:, None] if axis == 0 else share[None]
    return np.take(values, high - 1, axis) * (1 - share) + np.take(values, high, axis) * share


def _measure(depth: Depth | None, x: Field, y: Field) -> Field | None:
    if depth is None:
        return None
    return depth(x, y) if callable(depth) else np.full(len(x), float(depth))


def water_color(water: Water, depth: Field | None, count: int) -> Field:
    """Reflectance of the water column over its floor, N by 3."""
    deep = np.array(water.deep)
    if depth is None:
        return np.broadcast_to(deep, (count, 3)).copy()
    # Light crosses the column twice, a little longer than straight down.
    seen = np.exp(-2.15 * np.maximum(depth, 0)[:, None] * np.array(water.fade))
    return deep + (np.array(water.floor) - deep) * seen


def _foam_mask(graph: Graph, rest: object, amount: object) -> tuple[bpy.types.NodeSocket, bpy.types.NodeSocket]:
    """Cover from dense froth down to the lace that is left as bubbles burst. Returns cover and bump height."""
    bend = graph.noise(rest, 1.7, 3)
    shift = graph.vector("SCALE", graph.vector("SUBTRACT", bend.outputs["Color"], (.5, .5, .5)))
    shift.node.inputs["Scale"].default_value = .62
    moved = graph.vector("ADD", rest, shift)
    large = graph.voronoi(moved, 1.55, "DISTANCE_TO_EDGE").outputs["Distance"]
    small = graph.voronoi(moved, 6.1, "DISTANCE_TO_EDGE").outputs["Distance"]
    fine = graph.voronoi(rest, 31, "F1").outputs["Distance"]
    web = graph.math("MINIMUM", graph.math("MULTIPLY", large, 1.5), graph.math("MULTIPLY", small, 1.15))
    grain = graph.noise(rest, 9, 5, .62).outputs[0]
    # Walls of the cells survive longest, so the threshold climbs from the walls inward.
    level = graph.math("ADD", graph.math("SUBTRACT", 1, graph.math("MULTIPLY", web, 1.7)),
                       graph.math("MULTIPLY", graph.math("SUBTRACT", grain, .5), .95))
    level = graph.math("SUBTRACT", level, graph.math("MULTIPLY", fine, .16))
    start = graph.math("SUBTRACT", 1.16, graph.math("MULTIPLY", amount, 1.12))
    cover = graph.ramp(level, start, graph.math("ADD", start, .42))
    cover = graph.math("MULTIPLY", cover, graph.ramp(amount, .012, .10))
    height = graph.math("MULTIPLY", cover, graph.math("ADD", .6, graph.math("MULTIPLY", fine, .8)))
    return cover, height


def sea_material(name: str, *, visibility: float | None, haze_color: RGB | None, foam: bool) -> bpy.types.Material:
    """Opaque sea: Fresnel mirror over the light that leaves the water column, with foam and haze on top."""
    material, graph, output = new_material(name)
    shader = graph.node("ShaderNodeBsdfPrincipled")
    body = graph.attribute("water_body", "Color")
    rough = graph.attribute("water_rough")
    if foam:
        rest = graph.attribute("water_rest", "Vector")
        amount = graph.attribute("water_foam")
        cover, height = _foam_mask(graph, rest, amount)
        milk = graph.math("MULTIPLY", graph.attribute("water_air"), .55)
        body = graph.mix(milk, body, (.30, .50, .50))
        body = graph.mix(cover, body, (.80, .82, .82))
        rough = graph.mix(cover, rough, (.72, .72, .72))
        bump = graph.node("ShaderNodeBump")
        graph.feed(bump, Strength=.7, Distance=.03, Height=height)
        graph.link(bump.outputs[0], shader.inputs["Normal"])
    graph.feed(shader, Base_Color=body, Roughness=rough, IOR=1.333)
    result = shader.outputs[0]
    if visibility:
        result = _veil(graph, result, visibility, haze_color)
    graph.link(result, output.inputs["Surface"])
    return material


def _attribute(mesh: bpy.types.Mesh, name: str, kind: str, values: Field) -> None:
    layer = mesh.attributes.get(name) or mesh.attributes.new(name, kind, "POINT")
    field = {"FLOAT": "value", "FLOAT_VECTOR": "vector", "FLOAT_COLOR": "color"}[kind]
    layer.data.foreach_set(field, np.ascontiguousarray(values, np.float32).ravel())


def grid_mesh(name: str, rows: int, columns: int, material: bpy.types.Material | None,
              wrap: bool = False) -> bpy.types.Object:
    """A smooth quad grid whose points are set later, in row order."""
    mesh = bpy.data.meshes.new(name)
    index = np.arange(rows * columns, dtype=np.int32).reshape(rows, columns)
    if wrap:
        index = np.concatenate((index, index[:, :1]), 1)
    faces = np.stack((index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]), -1).reshape(-1, 4)
    mesh.vertices.add(rows * columns)
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    mesh.update(calc_edges=True)
    if material:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def set_points(obj: bpy.types.Object, points: Field) -> None:
    obj.data.vertices.foreach_set("co", np.ascontiguousarray(points, np.float32).ravel())
    obj.data.update()


class Sea:
    """A water surface whose grid follows the camera out to the true horizon."""

    def __init__(self, ocean: Ocean, *, water: Water = OCEAN, depth: Depth | None = None, level: float = 0.,
                 columns: int = 820, rows: int = 900, reach: float = 1400., foam: float = 1.,
                 visibility: float | None = 30_000., haze_color: RGB | None = None,
                 sun: Vector | Sequence[float] | None = None, effects: Sequence[Effect] = (),
                 material: bpy.types.Material | None = None, name: str = "Sea") -> None:
        self.ocean, self.water, self.depth, self.level = ocean, water, depth, level
        self.rows, self.columns, self.reach = rows, columns, reach
        # Monahan's whitecap fraction, about 0.3 percent at 7 m/s.
        self.coverage = 3.84e-6 * ocean.wind**3.41 * foam
        self.sun = Vector(sun).normalized() if sun is not None else None
        self.effects = list(effects)
        self.foamy = foam > 0
        self.material = material or sea_material(f"{name} water", visibility=visibility, haze_color=haze_color,
                                                 foam=self.foamy)
        self.object = grid_mesh(name, rows, columns, self.material)
        self._fit: tuple[int, float, tuple] | None = None
        self._skirt(name)

    def _skirt(self, name: str) -> None:
        """Water outside the picture, seen only by reflections and bounced light."""
        base = bpy.data.meshes.new(f"{name} surroundings")
        z = self.level - .6 * self.ocean.height - .25
        ring = [(r * cos(a * tau / 48), r * sin(a * tau / 48), z) for r in (3000,) for a in range(48)]
        base.from_pydata(ring, [], [range(48)])
        body, graph, output = new_material(f"{name} surroundings")
        shader = graph.node("ShaderNodeBsdfPrincipled")
        tint = water_color(self.water, None if self.depth is None else np.array([6.]), 1)[0]
        graph.feed(shader, Base_Color=tuple(float(c) for c in tint), Roughness=.42, IOR=1.333)
        graph.link(shader.outputs[0], output.inputs["Surface"])
        base.materials.append(body)
        self.skirt = bpy.data.objects.new(base.name, base)
        bpy.context.scene.collection.objects.link(self.skirt)
        self.skirt.visible_camera = False
        self.skirt.visible_shadow = False

    def surface(self, x: float, y: float, seconds: float) -> tuple[float, Vector]:
        """Height and unit normal at a world position, for hulls, boards and buoys."""
        step = .05
        px = np.array([x, x + step, x, x - step, x], float)
        py = np.array([y, y, y + step, y, y - step], float)
        z = self.heights(px, py, seconds)
        return float(z[0]), Vector((float(z[3] - z[1]), float(z[4] - z[2]), 2 * step)).normalized()

    def heights(self, x: Field, y: Field, seconds: float, smallest: float = .3) -> Field:
        """Water level at world positions. Waves shorter than `smallest` are left out."""
        weights = [float(b.shortest * 1.7 > smallest) for b in self.ocean.bands]
        rx, ry = x.copy(), y.copy()
        for _ in range(5):
            move = self._offsets(rx, ry, seconds, weights)
            rx, ry = x - move[:, 0], y - move[:, 1]
        z = self.level + self._offsets(rx, ry, seconds, weights)[:, 2]
        for effect in self.effects:
            z = z + effect(rx, ry, seconds)[0]
        return z

    def _offsets(self, x: Field, y: Field, seconds: float, weights: Sequence[Field | float]) -> Field:
        depth = _measure(self.depth, x, y)
        if depth is not None:
            # Waves cannot stand much higher than half the depth, so shoals flatten the long ones first.
            limited = []
            for band, weight in zip(self.ocean.bands, weights):
                height = max(4 * sqrt(band.variance), .015)
                limited.append(np.clip(.5 * depth / height, 0, 1).astype(np.float32) * weight)
            weights = limited
        return self.ocean.offsets(x, y, seconds, weights)

    def _view(self, camera: bpy.types.Object) -> tuple[Vector, float, float, float, float]:
        """Camera position, first and last azimuth, nearest visible range and pixel angle."""
        render = bpy.context.scene.render
        eye = camera.matrix_world.translation.copy()
        turn = camera.matrix_world.to_3x3()
        width, height = render.resolution_x, render.resolution_y
        sx = 1 / (2 * camera.data.lens / camera.data.sensor_width)
        sy = sx * height / width
        cx, cy = camera.data.shift_x * 2 * sx, camera.data.shift_y * 2 * sx
        above = max(.05, eye.z - self.level)
        forward = turn @ Vector((0, 0, -1))
        ahead = atan2(forward.y, forward.x)
        spread, near = [], []
        for i in range(-6, 7):
            for x, y in ((i / 6, -1), (i / 6, 1), (-1, i / 6), (1, i / 6)):
                ray = turn @ Vector((cx + x * sx, cy + y * sy, -1))
                spread.append((atan2(ray.y, ray.x) - ahead + pi) % tau - pi)
                if ray.z < -1e-4:
                    near.append(above * hypot(ray.x, ray.y) / -ray.z)
        slack = 1.2 * self.ocean.height
        closest = max(.02 * above, min(near, default=2 * above) * .82 - slack)
        first, last = min(spread), max(spread)
        down = (turn.inverted() @ Vector((0, 0, -1)))
        if down.z < 0 and abs(down.x / -down.z - cx) < 1.05 * sx and abs(down.y / -down.z - cy) < 1.05 * sy:
            first, last, closest = -pi, pi, .02 * above
        margin = .03 + slack / (closest + 6 * above)
        first, last = max(-pi, first - margin), min(pi, last + margin)
        return eye, ahead + first, ahead + last, closest, 2 * sx / width

    def _ranges(self, near: float, above: float, pixel: float) -> tuple[Field, Field]:
        """Row distances and their spacing: about a pixel apart, but never coarser than the waves need."""
        far = 1.08 * sqrt(2 * EARTH * (above + self.ocean.height)) + 200
        r = np.geomspace(near, far, 6000)
        cap = max(.4, self.ocean.dominant / 14)
        limit = cap * np.maximum(1, r / self.reach)**2.2

        def spacing(pixels: float) -> Field:
            return np.minimum(pixels * pixel * (r * r + above * above) / above, limit)

        low, high = .2, 400.
        for _ in range(40):
            middle = sqrt(low * high)
            count = np.trapezoid(1 / spacing(middle), r)
            low, high = (middle, high) if count > self.rows else (low, middle)
        density = 1 / spacing(high)
        total = np.concatenate(([0], np.cumsum(.5 * (density[1:] + density[:-1]) * np.diff(r))))
        rows = np.interp(np.linspace(0, total[-1], self.rows), total, r)
        return rows, np.gradient(rows)

    def pose(self, seconds: float, camera: bpy.types.Object | None = None) -> None:
        """Shape the water for the time and the camera as it stands now."""
        camera = camera or bpy.context.scene.camera
        frame = bpy.context.scene.frame_current
        # Poses inside one open shutter keep the grid where it was, so its points move with the water alone.
        if self._fit is None or self._fit[0] != frame or abs(seconds - self._fit[1]) > .045:
            bpy.context.view_layer.update()
            self._fit = frame, seconds, self._view(camera)
        eye, first, last, near, pixel = self._fit[2]
        above = max(.05, eye.z - self.level)
        ranges, gap = self._ranges(near, above, pixel)
        camera.data.clip_end = max(camera.data.clip_end, 1.3 * float(ranges[-1]))
        angles = np.linspace(first, last, self.columns)
        r = np.repeat(ranges, self.columns)
        x = eye.x + (ranges[:, None] * np.cos(angles)).ravel()
        y = eye.y + (ranges[:, None] * np.sin(angles)).ravel()
        coarse = np.repeat(np.maximum(gap, ranges * (angles[1] - angles[0])), self.columns)

        weights, unresolved = [], np.full(len(x), self.ocean.slope, np.float32)
        for band in self.ocean.bands:
            wave = band.shortest * 1.7
            weight = 1 - smooth(wave / 4.2, wave / 1.7, coarse).astype(np.float32)
            weights.append(weight)
            unresolved -= band.slope * weight * weight
        move = self._offsets(x, y, seconds, weights)
        z = move[:, 2].copy()
        depth = _measure(self.depth, x, y)
        foam = np.zeros(len(x), np.float32)
        air = np.zeros(len(x), np.float32)
        if self.foamy:
            # Foam patches are far larger than the grid cells near the camera, so a quarter of the points will do.
            used = max(4, int(np.searchsorted(ranges, 2.2 * self.reach)))
            down, across = np.unique(np.r_[0:used:2, used - 1]), np.unique(np.r_[0:self.columns:2, self.columns - 1])
            pick = (down[:, None] * self.columns + across).ravel()
            patch = self.ocean.whitecaps(x[pick], y[pick], seconds, self.coverage).reshape(len(down), len(across))
            grid = foam.reshape(self.rows, self.columns)
            grid[:used] = _stretch(_stretch(patch, across, self.columns, 1), down, used, 0)
            foam *= 1 - .8 * smooth(self.reach, 2.2 * self.reach, r)
            air = .5 * foam
        for effect in self.effects:
            lift, froth, bubbles = effect(x, y, seconds)
            z = z + lift
            foam = np.maximum(foam, froth)
            air = np.maximum(air, bubbles)

        points = np.stack((x + move[:, 0], y + move[:, 1], self.level + z - r * r / (2 * EARTH)), -1)
        body = water_color(self.water, depth, len(x))
        if self.sun is not None and self.sun.z > .02:
            # Thin crests between the camera and the sun pass light that the flat sea returns downward.
            view = points - np.array(eye)
            view /= np.linalg.norm(view, axis=1)[:, None]
            facing = np.clip(view @ np.array((self.sun.x, self.sun.y, 0)), 0, 1)**3
            lit = facing * np.clip(z / max(.3, self.ocean.height) + .1, 0, 1)
            glow = np.array(water_color(self.water, np.array([1.6]), 1)[0]) * np.array((.35, 1, .9))
            body += .32 * lit[:, None] * glow
        set_points(self.object, points)
        mesh = self.object.data
        _attribute(mesh, "water_body", "FLOAT_COLOR", np.concatenate((body, np.ones((len(x), 1))), 1))
        _attribute(mesh, "water_rough", "FLOAT", np.clip(unresolved, 2e-4, .2)**.25)
        if self.foamy:
            _attribute(mesh, "water_rest", "FLOAT_VECTOR", np.stack((x, y, np.zeros(len(x))), -1))
            _attribute(mesh, "water_foam", "FLOAT", np.clip(foam, 0, 1))
            _attribute(mesh, "water_air", "FLOAT", np.clip(air, 0, 1))
        self.skirt.location = eye.x, eye.y, 0


def open_sea(wind: float = 7., heading: float = 0., *, swell: float = .6, swell_period: float = 9.,
             swell_heading: float | None = None, seed: int = 1, chop: float = 1., fetch: float = 120_000.,
             **surface: Any) -> Sea:
    """Hero water. Costs about 3 s of setup per frame, 0.75 million points and 700 MB while rendering."""
    ocean = Ocean(wind, heading, swell=swell, swell_period=swell_period, swell_heading=swell_heading, seed=seed,
                  chop=chop, fetch=fetch)
    return Sea(ocean, **surface)


def distant_sea(wind: float = 6., heading: float = 0., *, swell: float = .5, seed: int = 1,
                foam: float = 0., **surface: Any) -> Sea:
    """Background water behind the action: about 90,000 points, no foam history, well under a second a frame."""
    ocean = Ocean(wind, heading, swell=swell, seed=seed, shortest=.16)
    settings: dict = {"columns": 300, "rows": 300, "reach": 700., "foam": foam, "name": "Distant sea"} | surface
    return Sea(ocean, **settings)
