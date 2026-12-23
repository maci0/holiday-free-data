"""Sea, surf, sand, pools and evening sky for the film sets.

Units are metres, seconds and radians, z is up, and everything is a function of time alone. Headings point where
waves and wind go, counter-clockwise from +x.

    def depth(x, y): return .07 * y                        # positive under water, any numpy function
    surf = Surf(depth, (-80, -20, 80, 120), height=.6, heading=-pi/2)
    sea = open_sea(wind=6, heading=-pi/2, depth=depth, water=TROPICAL, effects=[surf], sun=day.sun)
    sand = Sand(lambda x, y: -depth(x, y), surf, sea=sea)
    def pose(q):
        ...place the camera first, because the grids follow it...
        sea.pose(seconds)
        sand.pose(seconds)                                 # after the sea, whose grid it shares

Water
  open_sea, distant_sea       hero water, and a cheap form for behind the action. depth=None is open ocean
  sea.surface(x, y, t)        height and normal under a hull; sea.heights takes arrays
  clear=metres                see-through water near the camera; give every submerged material to submerge()
  Pool(bounds, depth)         a basin with sunlight focused on what lies in it
  depth_map(array, bounds)    depth from an image or array, for reefs and lagoons
Effects, for the `effects` list of a sea: callables (x, y, seconds) -> lift, foam, air
  Surf                        swell that bends, breaks and runs up any shore
  Breaker                     one peeling, overhanging wave; ride() places a surfer on its face
  Wake(path)                  foam track and waves behind a board, boat or swimmer
Around it
  Spray(source)               drops from any moving source; Breaker.drops is one
  Sand, footprints, wet_sand  beach that the surf wets and smooths
  dusk_sky(height, azimuth)   photographed evening with a sun that can sink; add_haze(material, visibility)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import atan2, cos, hypot, log, pi, sin, sqrt, tan, tau
from pathlib import Path
from typing import Any

import bpy
import numpy as np
from mathutils import Matrix, Vector

ASSETS = Path(__file__).resolve().parents[1] / "art/film-assets/shore"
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
# (x, y, seconds) -> lift, foam, air, and for waves that overhang also the sideways push as N by 2.
Effect = Callable[[Field, Field, float], tuple[Any, ...]]


@dataclass(frozen=True)
class Water:
    """Optical type in linear RGB: diffuse attenuation per metre and reflectance of bottomless water."""

    fade: RGB
    deep: RGB
    floor: RGB = (.56, .48, .36)


OCEAN = Water((.34, .062, .032), (.0025, .017, .038))
TROPICAL = Water((.38, .078, .066), (.004, .027, .044), (.42, .36, .27))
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


def _no_lamp(material: bpy.types.Material) -> None:
    """Keep a surface out of the renderer's list of lights unless it glows by itself.

    Haze and the veil of water are emissions that only the camera sees. Left alone, the renderer counts every
    triangle that has them as a lamp.
    """
    glows = any(node.type == "EMISSION" or node.type == "BSDF_PRINCIPLED" and (
        node.inputs["Emission Strength"].is_linked or node.inputs["Emission Strength"].default_value > 0)
        for node in material.node_tree.nodes)
    if not glows:
        material.cycles.emission_sampling = "NONE"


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


HAZE = "Haze"  # Name of the node that ends a material with haze, so _filtered() can look through it.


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
    hazed = graph.shader_mix(amount, shader, glow.outputs[0])
    hazed.node.name = HAZE
    return hazed


def add_haze(material: bpy.types.Material, visibility: float = 30_000., color: RGB | None = None,
             strength: float = 1.) -> None:
    """Give any material the same distance haze as the sea. Call it once the world sky exists."""
    graph = Graph(material.node_tree)
    output = next(n for n in material.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    if output.inputs["Surface"].is_linked:
        _no_lamp(material)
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

    def curvature(self, seconds: float) -> Field:
        """Second derivatives xx, yy and xy of the height, which focus sunlight on the floor."""
        now = -self.amplitude * np.exp(-1j * self.omega * seconds)
        xx, yy = self._pair(self.kx * self.kx * now, self.ky * self.ky * now)
        xy, _ = self._pair(self.kx * self.ky * now, np.zeros_like(now))
        return np.stack((xx, yy, xy), -1).reshape(-1, 3).astype(np.float32)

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

        self._build(max(tau * G / (peak * .62)**2, G * swell_period**2 / tau * 1.5 if swell else 0), shortest, seed,
                    energy)
        self.dominant = tau * G / min(peak, swell_peak if swell > .3 else peak)**2
        # Ripples below the shortest band only soften the mirror a little. Cox and Munk's total would blur it.
        # Waves shorter than the last band still roughen the mirror, by the same share per octave.
        lost = self.bands[-1].slope * log(max(1., shortest / .02)) / log(BAND[1] / BAND[0])
        self.slope = .0008 + .00009 * wind + sum(b.slope for b in self.bands) + lost

    def _build(self, longest: float, shortest: float, seed: int, energy: Callable[[Field, Field], Field]) -> None:
        ratio = BAND[1] / BAND[0]
        self.bands: list[_Band] = []
        while longest > shortest:
            low, high = tau / longest, tau / longest * ratio
            index = len(self.bands)
            self.bands.append(_Band(longest, seed * 101 + index, .41 + 1.13 * index, energy, low, high))
            longest /= ratio
        self.height = 4 * sqrt(sum(b.variance for b in self.bands))
        self._tables: dict[tuple[int, float, str], Field] = {}

    @classmethod
    def basin(cls, height: float = .02, length: float = .8, *, seed: int = 1) -> Ocean:
        """Slop in a pool or tank: waves of every direction round one length, `height` from trough to crest."""
        self = cls.__new__(cls)
        self.wind, self.heading, self.chop, self.dominant = 0., 0., .7, length
        middle = tau / length

        def energy(k: Field, _: Field) -> Field:
            return (height / 4)**2 / (tau * k * k * .62 * sqrt(tau)) * np.exp(-(np.log(k / middle) / .62)**2 / 2)

        self._build(length * 3.4, .03, seed, energy)
        self.slope = .0006 + sum(b.slope for b in self.bands)
        return self

    def _table(self, index: int, seconds: float, kind: str) -> Field:
        key = index, round(seconds, 6), kind
        if key not in self._tables:
            if len(self._tables) > 160:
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

    def caustics(self, x: Field, y: Field, seconds: float, depth: Field) -> Field:
        """Sunlight on a floor at `depth` relative to flat water, for waves short enough to focus there."""
        bend = np.zeros((len(x), 3), np.float32)
        for index, band in enumerate(self.bands):
            if .05 < band.shortest < 4:
                bend += band.sample(self._table(index, seconds, "curvature"), x, y)
        # A ray leans by a quarter of the surface slope, so the footprint of a patch scales with this Jacobian.
        bend *= (.25 * np.clip(depth, .05, 6))[:, None]
        area = np.abs((1 + bend[:, 0]) * (1 + bend[:, 1]) - bend[:, 2]**2)
        light = np.minimum(1 / (area + .16), 5)
        return light / max(.2, float(light.mean()))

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
    return np.full(len(x), float(depth)) if isinstance(depth, (int, float)) else depth(x, y)


def water_color(water: Water, depth: Field | None, count: int, floor: Field | None = None) -> Field:
    """Reflectance of the water column over its floor, N by 3."""
    deep = np.array(water.deep)
    if depth is None:
        return np.broadcast_to(deep, (count, 3)).copy()
    # Light crosses the column twice, a little longer than straight down.
    seen = np.exp(-2.15 * np.maximum(depth, 0)[:, None] * np.array(water.fade))
    return deep + ((np.array(water.floor) if floor is None else floor) - deep) * seen


def _foam_mask(graph: Graph, rest: Any, amount: Any) -> tuple[bpy.types.NodeSocket, bpy.types.NodeSocket]:
    """Cover from dense froth down to the net of bubble walls that is left as it drains. Also returns its height."""
    bend = graph.noise(rest, 2.3, 4, .6)
    shift = graph.vector("SCALE", graph.vector("SUBTRACT", bend.outputs["Color"], (.5, .5, .5)))
    shift.node.inputs["Scale"].default_value = .55
    moved = graph.vector("ADD", rest, shift)
    patch = graph.noise(rest, 1.1, 5, .62).outputs[0]
    fill = graph.math("ADD", amount, graph.math("MULTIPLY", graph.math("SUBTRACT", patch, .5), .75))
    fill = graph.math("MULTIPLY", graph.math("MAXIMUM", fill, 0), graph.ramp(amount, .01, .12))
    # Distances to the walls of three nested sets of cells. Froth fills the cells from the walls inward.
    wall = graph.voronoi(moved, 2.1, "DISTANCE_TO_EDGE").outputs["Distance"]
    for scale, weight in ((6.5, 1.25), (21, 1.7)):
        cells = graph.voronoi(moved, scale, "DISTANCE_TO_EDGE").outputs["Distance"]
        wall = graph.math("MINIMUM", wall, graph.math("MULTIPLY", cells, weight))
    reach = graph.math("MULTIPLY", graph.math("POWER", fill, 2.), .62)
    cover = graph.ramp(wall, graph.math("MULTIPLY", reach, .55), graph.math("ADD", reach, .004), 1, 0)
    cover = graph.math("MULTIPLY", cover, graph.ramp(fill, .10, .34))
    bubbles = graph.voronoi(rest, 130, "F1").outputs["Distance"]
    height = graph.math("MULTIPLY", cover, graph.math("ADD", .7, graph.math("MULTIPLY", bubbles, .5)))
    return cover, height


def _pass_light(graph: Graph, surface: bpy.types.NodeSocket, cover: Any,
                where: bpy.types.NodeSocket | None = None) -> bpy.types.NodeSocket:
    """Let shadow and bounce rays cross the surface unbent, brightened where ripples focus the sun.

    Refracting them would leave the floor in noise. The `water_light` attribute carries the focus instead. where
    limits this to the points at which it is above zero.
    """
    path = graph.node("ShaderNodeLightPath")
    focus = graph.math("MULTIPLY", graph.attribute("water_light"),
                       graph.math("SUBTRACT", 1, graph.math("MULTIPLY", cover, .7)))
    sun = graph.mix(path.outputs["Is Shadow Ray"], (.95, .95, .95), focus)
    through = graph.node("ShaderNodeBsdfTransparent")
    graph.link(sun, through.inputs["Color"])
    loose = graph.math("MAXIMUM", path.outputs["Is Shadow Ray"], path.outputs["Is Diffuse Ray"])
    if where is not None:
        loose = graph.math("MULTIPLY", loose, graph.math("GREATER_THAN", where, 0))
    return graph.shader_mix(loose, surface, through.outputs[0])


# Wavelengths in metres of the waves drawn by the shader where the grid is too coarse for them. The long ones matter
# from a hundred metres on, where they are the fine dashes that tell water from sand.
RIPPLES = (.42, .16, .06, 1.2, 3.4)


def _ripple_normal(graph: Graph, heading: float) -> bpy.types.NodeSocket:
    """Tilt the normal by moving ripples, so every render sample finds its own facet instead of a blur.

    The `water_ripple` and `water_chop` attributes hold the slope deviation for each length in RIPPLES, and a value
    node named "clock" the time in seconds.
    """
    clock = graph.node("ShaderNodeValue")
    clock.name = "clock"
    turned = graph.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    graph.feed(turned, Vector=graph.attribute("water_rest", "Vector"), Angle=-heading)
    place = graph.node("ShaderNodeSeparateXYZ")
    graph.link(turned.outputs[0], place.inputs[0])
    sizes: list[bpy.types.NodeSocket] = []
    for name in ("water_ripple", "water_chop"):
        size = graph.node("ShaderNodeSeparateXYZ")
        graph.link(graph.attribute(name, "Vector"), size.inputs[0])
        sizes += size.outputs[:3]
    along: Any = 0.
    across: Any = 0.
    for index, wave in enumerate(RIPPLES):
        ahead = graph.math("SUBTRACT", place.outputs[0], graph.math("MULTIPLY", clock.outputs[0], sqrt(G * wave / tau)))
        spot = graph.node("ShaderNodeCombineXYZ")
        # Crests run about twice as long as they are apart, and change shape within a couple of periods.
        graph.link(graph.math("MULTIPLY", ahead, 1.7 / wave), spot.inputs[0])
        graph.link(graph.math("MULTIPLY", place.outputs[1], .85 / wave), spot.inputs[1])
        graph.link(graph.math("MULTIPLY", clock.outputs[0], .45 / sqrt(wave)), spot.inputs[2])
        tilt = graph.node("ShaderNodeSeparateColor")
        graph.link(graph.noise(spot.outputs[0], 1, 1, .5).outputs["Color"], tilt.inputs[0])
        # The noise has a deviation of about .12 round one half.
        gain = graph.math("DIVIDE", sizes[index], .12)
        along = graph.math("ADD", along, graph.math("MULTIPLY", graph.math("SUBTRACT", tilt.outputs[0], .5), gain))
        across = graph.math("ADD", across, graph.math("MULTIPLY", graph.math("SUBTRACT", tilt.outputs[1], .5),
                                                      graph.math("MULTIPLY", gain, .7)))
    slope = graph.node("ShaderNodeCombineXYZ")
    graph.link(along, slope.inputs[0])
    graph.link(across, slope.inputs[1])
    back = graph.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    graph.feed(back, Vector=slope.outputs[0], Angle=heading)
    normal = graph.node("ShaderNodeNewGeometry").outputs["Normal"]
    return graph.vector("NORMALIZE", graph.vector("ADD", normal, back.outputs[0]))


def _far_caps(graph: Graph, heading: float) -> bpy.types.NodeSocket:
    """Whitecaps where the grid is coarser than they are. Each cell of space and time holds one or none."""
    clock = graph.tree.nodes["clock"].outputs[0]
    turned = graph.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    graph.feed(turned, Vector=graph.attribute("water_rest", "Vector"), Angle=-heading)
    place = graph.node("ShaderNodeSeparateXYZ")
    graph.link(turned.outputs[0], place.inputs[0])
    # Caps are wider along the crest than across it and last about two seconds.
    spot = graph.node("ShaderNodeCombineXYZ")
    for value, size, socket in ((place.outputs[0], 5., 0), (place.outputs[1], 11., 1), (clock, 3.6, 2)):
        graph.link(graph.math("DIVIDE", value, size), spot.inputs[socket])
    cell = graph.voronoi(spot.outputs[0], 1.)
    dice = graph.node("ShaderNodeSeparateColor")
    graph.link(cell.outputs["Color"], dice.inputs[0])
    ragged = graph.math("MULTIPLY", graph.math("SUBTRACT", graph.noise(spot.outputs[0], 9, 4, .65).outputs[0], .5), .5)
    away = graph.math("ADD", cell.outputs["Distance"], ragged)
    # Most caps are small. Foam breaks up into strands, so a cap is nowhere a solid white patch.
    reach = graph.math("ADD", .05, graph.math("MULTIPLY", graph.math("MULTIPLY", dice.outputs[1], dice.outputs[1]), .22))
    shape = graph.ramp(away, graph.math("MULTIPLY", reach, .2), reach, 1, 0)
    strands = graph.noise(graph.attribute("water_rest", "Vector"), 2.6, 4, .7).outputs[0]
    shape = graph.math("MULTIPLY", shape, graph.ramp(strands, .43, .60, .12, .9))
    return graph.math("MULTIPLY", shape, graph.math("LESS_THAN", dice.outputs[0], graph.attribute("water_caps")))


def sea_material(name: str, *, visibility: float | None, haze_color: RGB | None, foam: bool,
                 clear: bool = False, ripples: float | None = None) -> bpy.types.Material:
    """Opaque sea: Fresnel mirror over the light that leaves the water column, with foam and haze on top.

    With clear=True the points marked `water_clear` refract instead and let focused sunlight through. ripples is
    the heading of the wind that raises the smallest waves, in radians.
    """
    material, graph, output = new_material(name)
    cover: Any = 0.
    facet = None if ripples is None else _ripple_normal(graph, ripples)
    shader = graph.node("ShaderNodeBsdfPrincipled")
    body = graph.attribute("water_body", "Color")
    rough = graph.attribute("water_rough")
    if foam:
        rest = graph.attribute("water_rest", "Vector")
        amount = graph.attribute("water_foam")
        cover, height = _foam_mask(graph, rest, amount)
        if ripples is not None:
            cover = graph.math("MAXIMUM", cover, graph.math("MULTIPLY", _far_caps(graph, ripples), .65))
        milk = graph.math("MULTIPLY", graph.attribute("water_air"), .55)
        body = graph.mix(milk, body, (.30, .50, .50))
        body = graph.mix(cover, body, (.70, .72, .72))
        rough = graph.mix(cover, rough, (.72, .72, .72))
        bump = graph.node("ShaderNodeBump")
        graph.feed(bump, Strength=.6, Distance=.010, Height=height)
        if facet is not None:
            graph.link(facet, bump.inputs["Normal"])
        facet = bump.outputs[0]
    if facet is not None:
        graph.link(facet, shader.inputs["Normal"])
    graph.feed(shader, Base_Color=body, Roughness=rough, IOR=1.333)
    result = shader.outputs[0]
    if clear:
        glass = graph.node("ShaderNodeBsdfGlass")
        graph.feed(glass, Roughness=.02, IOR=1.333)
        if facet is not None:
            graph.link(facet, glass.inputs["Normal"])
        window = graph.shader_mix(graph.attribute("water_clear"), result,
                                  graph.shader_mix(cover, glass.outputs[0], result))
        # Where the clear part fades out, all light still enters. The share seen of the bottom then counts only once,
        # on the way to the eye, and leaves no dark band.
        result = _pass_light(graph, window, cover, graph.attribute("water_light"))
    if visibility:
        _no_lamp(material)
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


def placed(obj: bpy.types.Object) -> Matrix:
    """World matrix from the current transform, without the cost of a full scene update in every pose."""
    if obj.constraints:
        bpy.context.view_layer.update()
        return obj.matrix_world.copy()
    if obj.parent:
        return placed(obj.parent) @ obj.matrix_parent_inverse @ obj.matrix_basis
    return obj.matrix_basis.copy()


class Fan:
    """A polar grid laid over the part of a level plane that the camera sees, about a pixel to the cell."""

    def __init__(self, rows: int, columns: int) -> None:
        self.rows, self.columns = rows, columns
        self._held: tuple[int, float, tuple] | None = None

    def spread(self, camera: bpy.types.Object, seconds: float, level: float | Callable[[Vector], float],
               slack: float, reach: float, cap: float, far: float | None = None) -> tuple[Field, Field, Field, Field]:
        """Return x, y, the range and the cell size of every point, in row order.

        slack is how far waves move points and cap the coarsest row spacing within `reach`, all in metres. The
        grid ends just past the horizon unless `far` is given.
        """
        scene = bpy.context.scene
        marked = scene.get("film_frame")
        frame = scene.frame_current if marked is None else int(marked)
        # The renderer poses each frame again while the shutter is open. The grid stays put for those, so points
        # move with the water and not with the camera.
        if self._held is None or self._held[0] != frame or (marked is None and abs(seconds - self._held[1]) > .045):
            base = level if isinstance(level, (int, float)) else level(placed(camera).translation)
            self._held = frame, seconds, (base, *self._view(camera, base, slack))
        base, eye, first, last, near, pixel = self._held[2]
        above = max(.05, eye.z - base)
        ranges, gap = self._ranges(near, above, pixel, reach, cap,
                                   far or 1.08 * sqrt(2 * EARTH * (above + slack)) + 200)
        camera.data.clip_end = max(camera.data.clip_end, 1.3 * float(ranges[-1]))
        # Clockwise, so that faces point up. Refraction needs to know which side is air.
        angles = np.linspace(last, first, self.columns)
        x = eye.x + (ranges[:, None] * np.cos(angles)).ravel()
        y = eye.y + (ranges[:, None] * np.sin(angles)).ravel()
        self.eye, self.ranges, self.pixel = eye, ranges, pixel
        # Rows seen at a glancing angle lie far apart, yet the eye still finds the short waves across them.
        cells = np.repeat(np.sqrt(np.maximum(gap, .02) * ranges * (angles[0] - angles[1])), self.columns)
        return x, y, np.repeat(ranges, self.columns), cells

    def every_second(self, count: int) -> tuple[Field, Field, Field]:
        """Indices of every second row and column within the first rows, for fields that vary slowly."""
        down = np.unique(np.r_[0:count:2, count - 1])
        across = np.unique(np.r_[0:self.columns:2, self.columns - 1])
        return down, across, (down[:, None] * self.columns + across).ravel()

    def _view(self, camera: bpy.types.Object, level: float,
              slack: float) -> tuple[Vector, float, float, float, float]:
        """Camera position, first and last azimuth, nearest visible range and pixel angle."""
        render = bpy.context.scene.render
        world = placed(camera)
        eye, turn = world.translation.copy(), world.to_3x3().normalized()
        width, height = render.resolution_x, render.resolution_y
        sx = 1 / (2 * camera.data.lens / camera.data.sensor_width)
        sy = sx * height / width
        cx, cy = camera.data.shift_x * 2 * sx, camera.data.shift_y * 2 * sx
        above = max(.05, eye.z - level)
        forward = turn @ Vector((0, 0, -1))
        ahead = atan2(forward.y, forward.x)
        spread, near = [], []
        for i in range(-6, 7):
            for x, y in ((i / 6, -1), (i / 6, 1), (-1, i / 6), (1, i / 6)):
                ray = turn @ Vector((cx + x * sx, cy + y * sy, -1))
                spread.append((atan2(ray.y, ray.x) - ahead + pi) % tau - pi)
                if ray.z < -1e-4:
                    near.append(above * hypot(ray.x, ray.y) / -ray.z)
        level_hit = min(near, default=2 * above)
        # On its way to level water at range R a ray still stands above * (1 - r / R) over range r, and a crest can
        # reach it there. Long lenses need this most, because R is large.
        closest = max(.02 * above, min(.82 * level_hit - slack, .95 * level_hit * max(.15, 1 - slack / above)))
        first, last = min(spread), max(spread)
        down = (turn.inverted() @ Vector((0, 0, -1)))
        if down.z < 0 and abs(down.x / -down.z - cx) < 1.05 * sx and abs(down.y / -down.z - cy) < 1.05 * sy:
            first, last, closest = -pi, pi, .02 * above
        margin = .03 + slack / (closest + 6 * above)
        first, last = max(-pi, first - margin), min(pi, last + margin)
        return eye, ahead + first, ahead + last, closest, 2 * sx / width

    def _ranges(self, near: float, above: float, pixel: float, reach: float, cap: float,
                far: float) -> tuple[Field, Field]:
        """Row distances and their spacing: about a pixel apart, but never coarser than the waves need."""
        far = max(far, 2 * near)
        r = np.geomspace(near, far, 6000)
        limit = cap * np.maximum(1, r / reach)**2.2
        # Short waves ask for more rows out to `reach` than there are. At least half are kept for the foreground.
        limit *= max(1., 2 * float(np.trapezoid(1 / limit, r)) / self.rows)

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


class Sea:
    """A water surface whose grid follows the camera out to the true horizon."""

    def __init__(self, ocean: Ocean, *, water: Water = OCEAN, depth: Depth | None = None, level: float = 0.,
                 columns: int = 820, rows: int = 900, reach: float = 1400., foam: float = 1.,
                 visibility: float | None = 30_000., haze_color: RGB | None = None,
                 sun: Vector | Sequence[float] | None = None, effects: Sequence[Effect] = (),
                 floor: Callable[[Field, Field], Field] | None = None, clear: float = 0., blur: float = 1.,
                 streaks: bool = False, ripples: float = 1., material: bpy.types.Material | None = None, name: str = "Sea") -> None:
        """`reach` is how far away single waves still matter. Where land closes the view, give the distance to it, or
        the shore gets few of the grid's rows. floor(x, y) gives the bottom colour as N by 3 linear RGB. Water
        within `clear` metres of the camera is transparent, and then needs a real bottom whose materials went
        through `submerge`. blur is the share of the waves too small to draw that softens the mirror instead. At a
        glancing angle Cycles turns that into a dull, dark surface, so a long lens at sunset wants almost none.
        streaks breaks each whitecap into thin lines along the wind. From a boat a whole one is a flat white patch.
        ripples scales the slope of the waves that only the shader draws. Less of them leaves broader, calmer facets.
        """
        self.ocean, self.water, self.depth, self.level = ocean, water, depth, level
        self.reach, self.fan = reach, Fan(rows, columns)
        # Monahan's whitecap fraction, about 0.3 percent at 7 m/s.
        self.coverage = 3.84e-6 * ocean.wind**3.41 * foam
        self.sun = Vector(sun).normalized() if sun is not None else None
        self.effects, self.floor, self.clear, self.blur = list(effects), floor, clear, blur
        self.streaks, self.ripples = streaks, ripples
        self.foamy = foam > 0 or bool(effects)
        self.material = material or sea_material(f"{name} water", visibility=visibility, haze_color=haze_color,
                                                 foam=self.foamy, clear=clear > 0, ripples=ocean.heading)
        self.clock = self.material.node_tree.nodes.get("clock")
        self.object = grid_mesh(name, rows, columns, self.material)
        self._skirt(name)

    def _tallest(self) -> float:
        """How far waves can move the surface up or down, in metres."""
        return 1.2 * self.ocean.height + max((getattr(effect, "height", 0.) for effect in self.effects), default=0.)

    def _skirt(self, name: str) -> None:
        """Water outside the picture, seen only by reflections and bounced light."""
        base = bpy.data.meshes.new(f"{name} surroundings")
        # Below the deepest trough and bent with the earth. Water under the disc would mirror its dark underside.
        # Over a few square kilometres and half a minute the deepest reaches 1.22 wave heights. This leaves 1.5.
        z = self.level - 1.25 * self._tallest() - .25
        # Clear water keeps a hole here, or the disc would hide the bottom from refracted and bounced rays.
        radii = (max(1., 1.1 * self.clear), 1000, 2000, 3000)
        ring = [(r * cos(a * tau / 48), r * sin(a * tau / 48), z - r * r / (2 * EARTH)) for r in radii for a in range(48)]
        faces = [(k + a, k + (a + 1) % 48, k + 48 + (a + 1) % 48, k + 48 + a)
                 for k in range(0, 48 * len(radii) - 48, 48) for a in range(48)]
        base.from_pydata(ring, [], faces if self.clear else [*faces, range(48)])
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
        self.skirt.visible_transmission = False

    def surface(self, x: float, y: float, seconds: float) -> tuple[float, Vector]:
        """Height and unit normal at a world position, for hulls, boards and buoys."""
        step = .05
        px = np.array([x, x + step, x, x - step, x], float)
        py = np.array([y, y, y + step, y, y - step], float)
        z = self.heights(px, py, seconds)
        return float(z[0]), Vector((float(z[3] - z[1]), float(z[4] - z[2]), 2 * step)).normalized()

    def heights(self, x: Field, y: Field, seconds: float, smallest: float = .3,
                effects: Sequence[Effect] | None = None) -> Field:
        """Water level at world positions. Waves shorter than `smallest` are left out.

        effects replaces the sea's own list, so a hull can leave out the wake it makes.
        """
        weights = [float(b.shortest * 1.7 > smallest) for b in self.ocean.bands]
        rx, ry = x.copy(), y.copy()
        for _ in range(5):
            move = self._offsets(rx, ry, seconds, weights)
            rx, ry = x - move[:, 0], y - move[:, 1]
        z = self.level + self._offsets(rx, ry, seconds, weights)[:, 2]
        for effect in self.effects if effects is None else effects:
            z = z + effect(x, y, seconds)[0]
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

    def pose(self, seconds: float, camera: bpy.types.Object | None = None) -> None:
        """Shape the water for the time and the camera as it stands now."""
        camera = camera or bpy.context.scene.camera
        ocean = self.ocean
        tall = self._tallest()
        x, y, r, coarse = self.fan.spread(camera, seconds, self.level, tall, self.reach,
                                          max(.4, ocean.dominant / 14))
        eye = self.fan.eye

        weights, unresolved = [], np.full(len(x), self.ocean.slope, np.float32)
        ripple = np.zeros((len(x), 6), np.float32)
        for band in self.ocean.bands:
            wave = band.shortest * 1.7
            weight = 1 - smooth(wave / 4.2, wave / 1.7, coarse).astype(np.float32)
            weights.append(weight)
            unresolved -= band.slope * weight * weight
            if self.clock and .5 * band.size / sqrt(BAND[0] * BAND[1]) < max(RIPPLES):
                # Ripples wider than a pixel are drawn by the shader. Only what is smaller stays a blur.
                wave = band.size / sqrt(BAND[0] * BAND[1])
                index = int(np.argmin([abs(log(wave / length)) for length in RIPPLES]))
                seen = smooth(.7, 2., wave / (r * self.fan.pixel)) * .85 * band.slope * (1 - weight * weight)
                ripple[:, index] += seen
                unresolved -= seen
        move = self._offsets(x, y, seconds, weights)
        z = move[:, 2].copy()
        depth = _measure(self.depth, x, y)
        foam = np.zeros(len(x), np.float32)
        air = np.zeros(len(x), np.float32)
        caps = np.zeros(len(x), np.float32)
        if self.foamy:
            # Foam patches are far larger than the grid cells near the camera, so a quarter of the points will do.
            used = max(4, int(np.searchsorted(self.fan.ranges, 2.2 * self.reach)))
            down, across, pick = self.fan.every_second(used)
            patch = ocean.whitecaps(x[pick], y[pick], seconds, self.coverage).reshape(len(down), len(across))
            if self.streaks:
                c, s = cos(ocean.heading), sin(ocean.heading)
                along, aside = c * x[pick] + s * y[pick], c * y[pick] - s * x[pick]
                patch *= .62 * smooth(0, 1.3, grain(.14 * along, aside, .6, 17)).reshape(patch.shape)
            grid = foam.reshape(self.fan.rows, self.fan.columns)
            grid[:used] = _stretch(_stretch(patch, across, self.fan.columns, 1), down, used, 0)
            foam *= 1 - .8 * smooth(self.reach, 2.2 * self.reach, r)
            if self.clock:
                # Patches smaller than the rows would swell to fill whole faces, so the shader draws those.
                coarse_rows = np.repeat(smooth(.35, .9, np.gradient(self.fan.ranges)), self.fan.columns)
                foam *= 1 - coarse_rows
                crest = np.clip(1 + 6 * z / max(ocean.height, .05), 0, 4)
                caps = np.clip(coarse_rows * crest * self.coverage / .030, 0, .7)
            air = .5 * foam
        # Crests carry their water sideways, so effects are asked about the place where each point ends up.
        there = x + move[:, 0], y + move[:, 1]
        for effect in self.effects:
            lift, froth, bubbles, *push = effect(*there, seconds)
            z = z + lift
            if push:
                move[:, :2] += push[0]
            foam = np.maximum(foam, froth)
            air = np.maximum(air, bubbles)

        points = np.stack((x + move[:, 0], y + move[:, 1], self.level + z - r * r / (2 * EARTH)), -1)
        column = None if depth is None else depth + z
        body = water_color(self.water, column, len(x), self.floor(x, y) if self.floor else None)
        if self.sun is not None and self.sun.z > .02:
            # Thin crests between the camera and the sun pass light that the flat sea returns downward.
            view = points - np.array(eye)
            view /= np.linalg.norm(view, axis=1)[:, None]
            facing = np.clip(view @ np.array((self.sun.x, self.sun.y, 0)), 0, 1)**3
            lit = facing * np.clip(z / max(.3, self.ocean.height) + .1, 0, 1)
            glow = np.array(water_color(self.water, np.array([1.6]), 1)[0]) * np.array((.35, 1, .9))
            body += .32 * lit[:, None] * glow
        self.points = points
        set_points(self.object, points)
        mesh = self.object.data
        _attribute(mesh, "water_body", "FLOAT_COLOR", np.concatenate((body, np.ones((len(x), 1))), 1))
        _attribute(mesh, "water_rough", "FLOAT", np.clip(self.blur * unresolved, 2e-4 * self.blur, .2)**.25)
        if self.clock:
            self.clock.outputs[0].default_value = seconds
            ripple = self.ripples * np.sqrt(np.maximum(ripple, 0))
            _attribute(mesh, "water_ripple", "FLOAT_VECTOR", ripple[:, :3])
            _attribute(mesh, "water_chop", "FLOAT_VECTOR", ripple[:, 3:])
        if self.foamy or self.clock:
            _attribute(mesh, "water_rest", "FLOAT_VECTOR", np.stack((x, y, np.zeros(len(x))), -1))
        if self.foamy:
            _attribute(mesh, "water_foam", "FLOAT", np.clip(foam, 0, 1))
            _attribute(mesh, "water_air", "FLOAT", np.clip(air, 0, 1))
            _attribute(mesh, "water_caps", "FLOAT", caps)
        if self.clear:
            _attribute(mesh, "water_clear", "FLOAT", 1 - smooth(.6 * self.clear, self.clear, r))
            # A slanting sun reaches the edge of the visible bottom through water further out, up to the hole in the skirt.
            light = (r < 1.1 * self.clear).astype(np.float32)
            close = np.nonzero(r < self.clear)[0]
            light[close] = ocean.caustics(x[close], y[close], seconds,
                                          np.full(len(close), 2.) if column is None else column[close])
            _attribute(mesh, "water_light", "FLOAT", light)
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


# ---------------------------------------------------------------- surf and run-up

_GRAIN: dict[int, Field] = {}


def grain(x: Field, y: Field, size: float, seed: int = 0) -> Field:
    """Smooth repeatable noise with zero mean and unit deviation; `size` is its largest feature in metres."""
    if seed not in _GRAIN:
        axis = np.fft.fftfreq(TILE, 1 / TILE)
        k = np.hypot(*np.meshgrid(axis, axis))
        rng = np.random.default_rng(9000 + seed)
        spectrum = np.exp(tau * 1j * rng.random((TILE, TILE))) * np.where((k >= 6) & (k < 60), np.maximum(k, 1)**-2.1, 0)
        tile = np.fft.ifft2(spectrum).real
        _GRAIN[seed] = (tile / tile.std()).astype(np.float32).reshape(-1, 1)
    return _bilinear(_GRAIN[seed], x * TILE / (size * 6), y * TILE / (size * 6), TILE, TILE, True)[:, 0]


def _bilinear(table: Field, u: Field, v: Field, width: int, height: int, wrap: bool = False) -> Field:
    if not wrap:
        u, v = np.clip(u, 0, width - 1.001), np.clip(v, 0, height - 1.001)
    i, j = np.floor(u), np.floor(v)
    fu, fv = (u - i).astype(np.float32)[:, None], (v - j).astype(np.float32)[:, None]
    i, j = i.astype(np.int64), j.astype(np.int64)
    ii, jj = i + 1, j + 1
    if wrap:
        i, ii, j, jj = i % width, ii % width, j % height, jj % height
    out = (np.take(table, j * width + i, 0) * (1 - fu) + np.take(table, j * width + ii, 0) * fu) * (1 - fv)
    return out + (np.take(table, jj * width + i, 0) * (1 - fu) + np.take(table, jj * width + ii, 0) * fu) * fv


def depth_map(values: Field, bounds: tuple[float, float, float, float]) -> Callable[[Field, Field], Field]:
    """Read depth in metres from a 2D array whose first row lies at the low y edge of (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = bounds
    height, width = values.shape
    table = values.astype(np.float32).reshape(-1, 1)

    def read(x: Field, y: Field) -> Field:
        return _bilinear(table, (x - x0) / (x1 - x0) * (width - 1), (y - y0) / (y1 - y0) * (height - 1),
                         width, height)[:, 0]

    return read


def _sech2(value: Field) -> Field:
    return 1 / np.cosh(np.clip(value, -12, 12))**2


class Surf:
    """Swell that slows, stands up, breaks and runs up any shore given by a depth function.

    Pass it in a Sea's `effects`. depth is positive under water and negative on land, height is the offshore
    wave height, slope the steepness of the beach face, and bounds the area solved, in metres. Crest times come
    from the travel time over the depths, so waves bend round reefs and arrive parallel to the sand.
    """

    def __init__(self, depth: Callable[[Field, Field], Field], bounds: tuple[float, float, float, float], *,
                 height: float = .6, period: float = 7., heading: float = pi / 2, slope: float = .09,
                 cells: int = 320, foam: float = 1., seed: int = 1) -> None:
        self.depth, self.bounds, self.height, self.period = depth, bounds, height, period
        self.slope, self.foam, self.seed = slope, foam, seed
        x0, y0, x1, y1 = bounds
        self.cell = max(x1 - x0, y1 - y0) / cells
        self.width, self.rows = int((x1 - x0) / self.cell) + 1, int((y1 - y0) / self.cell) + 1
        x, y = np.meshgrid(x0 + np.arange(self.width) * self.cell, y0 + np.arange(self.rows) * self.cell)
        deep = depth(x.ravel(), y.ravel()).reshape(x.shape).astype(float)
        limit = min(4 * height + 1, .85 * float(deep.max()))
        offshore = G * period / tau
        speed = np.where(deep > 0, np.minimum(np.sqrt(G * np.maximum(deep, .22)), offshore), 60.)
        fixed = self._reach(deep > limit)
        start = (x * cos(heading) + y * sin(heading)) / sqrt(min(G * limit, offshore**2))
        arrival = self._travel(speed, fixed, start)
        # Follow each cell back along the ray that reached it to find the shallowest water crossed on the way.
        padded = np.pad(arrival, 1, constant_values=1e9)
        around = np.stack((padded[1:-1, :-2], padded[1:-1, 2:], padded[:-2, 1:-1], padded[2:, 1:-1]))
        step = np.array([-1, 1, -self.width, self.width])[around.argmin(0)]
        own = np.arange(arrival.size).reshape(arrival.shape)
        parent = np.where(fixed | (around.min(0) >= arrival), own, own + step).ravel()
        room = np.where(fixed, 1e3, .60 * np.maximum(deep, 0) + .05).ravel()
        for _ in range(12):
            room = np.minimum(room, room[parent])
            parent = parent[parent]
        for _ in range(3):
            p = np.pad(arrival, 1, mode="edge")
            arrival = (4 * arrival + p[1:-1, :-2] + p[1:-1, 2:] + p[:-2, 1:-1] + p[2:, 1:-1]) / 8
        self.table = np.stack((arrival.ravel(), np.minimum(room, 50)), -1).astype(np.float32)

    @staticmethod
    def _reach(deep: Field) -> Field:
        """Deep cells joined to the edge of the map, so a lagoon behind a reef does not count as open sea."""
        seen = np.zeros_like(deep)
        seen[0], seen[-1], seen[:, 0], seen[:, -1] = deep[0], deep[-1], deep[:, 0], deep[:, -1]
        for _ in range(deep.size):
            grown = seen.copy()
            grown[1:] |= seen[:-1]
            grown[:-1] |= seen[1:]
            grown[:, 1:] |= seen[:, :-1]
            grown[:, :-1] |= seen[:, 1:]
            grown &= deep
            if (grown == seen).all():
                break
            seen = grown
        return seen

    def _travel(self, speed: Field, fixed: Field, start: Field) -> Field:
        slow = self.cell / speed
        time = np.where(fixed, start, 1e6)
        for _ in range(4 * max(time.shape)):
            p = np.pad(time, 1, constant_values=1e6)
            a = np.minimum(p[1:-1, :-2], p[1:-1, 2:])
            b = np.minimum(p[:-2, 1:-1], p[2:, 1:-1])
            low, gap = np.minimum(a, b), np.abs(a - b)
            fresh = np.where(gap >= slow, low + slow, low + .5 * (gap + np.sqrt(np.maximum(2 * slow**2 - gap**2, 0))))
            fresh = np.where(fixed, start, np.minimum(time, fresh))
            if np.abs(fresh - time).max() < 1e-3:
                break
            time = fresh
        return time

    def _place(self, x: Field, y: Field) -> tuple[Field, Field, Field]:
        """Crest arrival time, room for wave height and a fade at the edges of the solved area."""
        x0, y0, x1, y1 = self.bounds
        found = _bilinear(self.table, (x - x0) / self.cell, (y - y0) / self.cell, self.width, self.rows)
        rim = .08 * min(x1 - x0, y1 - y0)
        edge = np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))
        return found[:, 0], found[:, 1], smooth(0, rim, edge)

    def _size(self, wave: Field, x: Field, y: Field) -> Field:
        """Relative height of a numbered wave: sets come and go, and crests vary along their length."""
        shift = wave * 37.7 + self.seed * 11.3
        # A long reef never breaks all along its length at once, hence the second, larger pattern.
        broad = np.clip(grain(x - shift, y + shift, 190, 4), -1.6, .6)
        return np.clip(.94 + .22 * np.sin(wave * 1.13 + self.seed) + .20 * grain(x + shift, y + shift, 34, 1) + .20 * broad,
                       .30, 1.5)

    def _runup(self, wave: Field, age: Field, x: Field, y: Field) -> tuple[Field, Field]:
        """Height reached by the sheet of water at this age, and the launch speed of the sheet."""
        launch = 1.9 * np.sqrt(G * .34 * self.height * self._size(wave, x, y))
        rise = self.slope * (launch * age - .5 * G * self.slope * age * age)
        return np.where(age > 0, rise, -9.), launch

    def __call__(self, x: Field, y: Field, seconds: float) -> tuple[Field, Field, Field]:
        lift, foam, air = (np.zeros(len(x), np.float32) for _ in range(3))
        near = np.nonzero(self._place(x, y)[2] > 0)[0]
        if not len(near):
            return lift, foam, air
        x, y = x[near], y[near]
        arrival, room, inside = self._place(x, y)
        depth = self.depth(x, y)
        beat = (seconds - arrival) / self.period
        wave = np.floor(beat)
        wet = np.maximum(depth, .02)
        shoal = np.clip((3.2 * self.height / wet)**.25, 1, 1.75)
        limit = .60 * wet + .05
        z, froth = np.zeros(len(x)), np.zeros(len(x))
        rough = grain(x, y, .5, 2)
        for ahead in (-1, 0, 1):
            since = beat - wave - ahead
            tall = np.minimum(self.height * self._size(wave + ahead, x, y) * shoal, room)
            steep = smooth(.45, 1., tall / limit)
            broken = smooth(.80, 1.02, tall / limit) * smooth(.0, .12, depth + .1)
            front = (.16 - .16 * steep) + .26 / self.period
            back = .16 + .15 * steep
            shape = _sech2(since / np.where(since < 0, front, back))
            roller = broken * np.exp(-np.abs(since) / .045)
            z += tall * (shape - (.9 * (front + back) if ahead == 0 else 0)) + .09 * tall * roller * rough
            fresh = np.where(since < 0, np.exp(-(since / front)**2 * 1.4), np.exp(-since * self.period / 2.7))
            froth = np.maximum(froth, broken * fresh * (1. + .25 * rough))

        # On the beach face each bore turns into a thin sheet that climbs, stops and drains back.
        ground = -depth
        face = np.nonzero(ground > -.35)[0]
        if len(face):
            fx, fy, high = x[face], y[face], ground[face] + .010 * grain(x[face], y[face], 2.6, 3)
            film, sheet = np.full(len(face), -.12), np.zeros(len(face))
            for back in (0, 1):
                number = wave[face] - back
                age = (beat[face] - number) * self.period
                top, launch = self._runup(number, age, fx, fy)
                over = top - high
                rising = age < launch / (G * self.slope)
                lip = .016 * smooth(0, .02, over) * np.exp(-np.maximum(over, 0) / .05) * rising
                # Past its edge the sheet dips under the sand at a gentle angle. A step there would show the grid.
                film = np.maximum(film, np.where(over > 0, .20 * over + lip, .8 * over))
                edge = np.exp(-np.maximum(over, 0) / np.where(rising, .022, .010))
                lace = .62 * np.exp(-age / 4.5) + .20 * grain(fx, fy, .9, 4)
                sheet = np.maximum(sheet, np.where(over > 0, np.maximum(edge * np.where(rising, .95, .45), lace), 0))
            sheet_top = ground[face] + film
            # The bore hands over to the sheet across the last centimetres of depth.
            hold = smooth(0, .22, depth[face])
            sea = np.where(depth[face] > 0, z[face] * hold - .06 * (1 - hold), -9.)
            blend = smooth(-.02, .06, sheet_top - sea)
            froth[face] = np.where(depth[face] > 0, np.maximum(froth[face] * (1 - .5 * blend), sheet * blend), sheet)
            z[face] = np.maximum(sea, sheet_top)
        amount = np.clip(froth, 0, 1.2) * self.foam
        lift[near] = z * inside
        foam[near] = np.clip(amount * inside, 0, 1)
        air[near] = np.clip(.8 * amount * inside, 0, 1)
        return lift, foam, air

    def wetness(self, x: Field, y: Field, seconds: float) -> tuple[Field, Field]:
        """How damp the sand is and how much of a mirror film it still holds, both 0 to 1."""
        arrival, _, _ = self._place(x, y)
        high = -self.depth(x, y) + .010 * grain(x, y, 2.6, 3)
        beat = (seconds - arrival) / self.period
        wave = np.floor(beat)
        damp, shine = smooth(.05, -.02, high), smooth(.02, -.02, high)
        for back in range(7):
            number = wave - back
            age = (beat - number) * self.period
            launch = self._runup(number, age, x, y)[1]
            left = launch**2 - 2 * G * high
            reach = np.sqrt(np.maximum(left, 0))
            leave = (launch + reach) / (G * self.slope)
            arrive = (launch - reach) / (G * self.slope)
            touched = (left > 0) & (age > arrive)
            dry = np.maximum(age - leave, 0)
            soak = smooth(0, .25, left)
            damp = np.maximum(damp, np.where(touched, (.55 + .45 * soak) * np.exp(-dry / 60), 0))
            shine = np.maximum(shine, np.where(touched, soak * np.exp(-dry / 4.), 0))
        # Sand above the last wave dries from the top down.
        reach = .30 * self.slope * 1.9 * sqrt(G * .34 * self.height) + .5 * (1.9**2 * .34 * self.height) / 2
        return np.maximum(damp, .55 * smooth(1.5 * reach, .8 * reach, high)), shine


# ---------------------------------------------------------------- wakes and spray

class Wake:
    """Trough, foam track and diverging waves behind anything that follows path(seconds) -> (x, y).

    Pass it in a Sea's `effects`. width is the wetted width in metres. A planing board leaves a narrow bright
    track; spread, the half-angle of the diverging waves in radians, is about .19 for it and .34 for a slow boat.
    ragged, 0 to 1, frays the edges of the track into tongues and gaps, more so the older the foam is.
    """

    def __init__(self, path: Callable[[float], tuple[float, float]], *, width: float = .45, rise: float = .05,
                 spread: float = .19, foam: float = 1., life: float = 5., start: float = -1e9, ragged: float = 0.,
                 seed: int = 1) -> None:
        self.ragged = ragged
        self.path, self.width, self.rise, self.spread = path, width, rise, spread
        self.foam, self.life, self.start, self.seed = foam, life, start, seed

    def __call__(self, x: Field, y: Field, seconds: float) -> tuple[Field, Field, Field]:
        lift, foam, air = (np.zeros(len(x), np.float32) for _ in range(3))
        ages = np.arange(0, self.life + .001, .07)
        ages = ages[seconds - ages >= self.start]
        if len(ages) < 2:
            return lift, foam, air
        track = np.array([self.path(seconds - float(a)) for a in ages], float)
        reach = 3 * self.width + np.concatenate(([0], np.cumsum(np.hypot(*np.diff(track, axis=0).T)))) * tan(self.spread)
        low, high = (track - reach[:, None]).min(0), (track + reach[:, None]).max(0)
        near = np.nonzero((x > low[0]) & (x < high[0]) & (y > low[1]) & (y < high[1]))[0]
        if not len(near):
            return lift, foam, air
        px, py = x[near], y[near]
        best, side, age = np.full(len(near), 1e9), np.zeros(len(near)), np.zeros(len(near))
        for k in range(len(ages) - 1):
            (ax, ay), (bx, by) = track[k], track[k + 1]
            dx, dy = bx - ax, by - ay
            length = max(1e-9, dx * dx + dy * dy)
            share = np.clip(((px - ax) * dx + (py - ay) * dy) / length, 0, 1)
            off = np.hypot(px - ax - share * dx, py - ay - share * dy)
            closer = off < best
            best = np.where(closer, off, best)
            side = np.where(closer, np.sign((px - ax) * dy - (py - ay) * dx) * off, side)
            age = np.where(closer, ages[k] + share * (ages[k + 1] - ages[k]), age)
        behind = np.interp(age, ages, (reach - 3 * self.width) / tan(self.spread))
        width = self.width
        noise = grain(px, py, .8, self.seed % 5)
        fine = grain(px, py, .16, 2)
        inside = np.exp(-(best / (.55 * width))**4)
        fade = np.exp(-age / (.45 * self.life))
        trough = -1.1 * inside * np.exp(-behind / (3.2 * width)) + .9 * np.exp(-(best / (.5 * width))**2) * np.exp(
            -((behind - 3.4 * width) / (1.6 * width))**2)
        arm = .55 * width + behind * tan(self.spread)
        crest = np.zeros(len(near))
        for order in range(3):
            line = arm * (1 - .16 * order) - .45 * width * order
            crest += (1 - .3 * order) * (np.exp(-((best - line) / (.35 * width + .05 * behind**.6))**2)
                                         - .5 * np.exp(-((best - line + .5 * width) / (.4 * width + .05 * behind**.6))**2))
        grow = smooth(0, 2 * width, behind)
        lift[near] = self.rise * (trough + .55 * crest * grow * fade + .08 * inside * fade * fine)
        band = width * (.62 + .10 * np.sqrt(behind / width))
        edge = .16 * width * noise
        if self.ragged:
            tongues = grain(px, py, 2.4, 3 + self.seed % 5)
            edge += self.ragged * band * smooth(-.2, 1.6, age) * (.34 * tongues + .20 * grain(px, py, .7, 9))
        track_foam = smooth(1.25 * band, .55 * band, best + edge)
        froth = track_foam * (.85 * np.exp(-age / .55) + .50 * np.exp(-age / (.42 * self.life))) * (1 + .30 * fine + .22 * noise)
        shoulder = .55 * grow * np.exp(-age / .7) * np.exp(-((best - arm) / (.45 * width))**2)
        if self.ragged:
            shoulder *= 1 - self.ragged * smooth(-.5, .7, tongues)
        froth = np.maximum(froth, shoulder)
        # The hull itself hides the start of the track.
        foam[near] = np.clip(froth * self.foam, 0, 1) * smooth(self.life, .7 * self.life, age)
        air[near] = np.clip(.9 * track_foam * np.exp(-age / 2.4), 0, 1)
        return lift, foam, air


class Breaker:
    """A wave that peels along its crest and throws a lip, with an open face ahead of the curl to ride.

    Pass it in a Sea's `effects`. The lip starts to fall at `place` (x, y) at second 0 while the wave runs toward
    `heading`; peel is 1 when the break then runs to the left of that direction and -1 to the right. height is
    from trough to crest in metres. `ride` gives a surfer's place, and `drops` is a source for Spray.

    Untested: no take uses it, and it has only been seen in previews, never in a Cycles render.
    """

    def __init__(self, place: tuple[float, float], heading: float, *, height: float = 1.8, peel: int = 1,
                 speed: float | None = None, foam: float = 1., seed: int = 1) -> None:
        self.place, self.height, self.foam, self.seed = place, height, foam, seed
        # A wave breaks where the water is about as deep as 1.28 times its height.
        self.speed = speed or sqrt(G * 2.28 * height)
        self.run = .95 * self.speed
        self.ahead = np.array((cos(heading), sin(heading)))
        self.side = np.array((-sin(heading), cos(heading))) * peel
        self.fall = self.run * sqrt(2 * height / G)

    def _shape(self, a: Field, s: Field, seconds: float) -> tuple[Field, Field, Field, Field]:
        """Push along the heading, height, foam and air at `a` metres before the crest and `s` along it."""
        high = self.height * (.50 + .50 * smooth(38 * self.height, 3 * self.height, s - self.run * seconds))
        stage = (self.run * seconds - s) / self.fall
        ready = smooth(-3.5, 0, stage)
        front = high * (2.1 - 1.25 * ready)
        top = _sech2(a / np.where(a > 0, front, 2.5 * high))
        hole = .20 * high * ready * np.exp(-((a - 1.9 * front) / (1.3 * front))**2)
        curl = smooth(-.7, .95, stage) * (1 - smooth(1.05, 1.9, stage))
        tip = smooth(.55, 1, top)
        under = smooth(0, .4, a / high)
        push = high * curl * (1.30 * tip**1.6 * (1 - .10 * under) - .34 * under * smooth(.06, .4, top) * smooth(.95, .5, top))
        z = high * top - hole - high * curl**2 * (.78 * smooth(.80, 1, top)**1.5 + .06 * under * tip)

        # Behind the lip's landing the wave is a tumbling heap of foam.
        burst = smooth(.95, 1.7, stage)
        rough = np.tanh(.7 * grain(s + 1.7 * seconds, a, 1.8 * self.height, self.seed % 7)) + .12 * grain(a, s, .5 * self.height, 3)
        heap = high * (.62 * _sech2(a / (1.25 * high)) * (1 + .22 * rough) * np.exp(-np.maximum(stage - 2, 0) / 14))
        z = z * (1 - burst) + heap * burst
        fresh = burst * smooth(.10, .35, _sech2(a / (1.7 * high)))
        trail = burst * np.where(a < 0, np.exp(np.minimum(a, 0) / (7 * high)), 0) * (.75 + .18 * rough)
        lip = .85 * curl * smooth(.93, 1, top) * smooth(.25, .8, stage)
        splash = smooth(.75, 1, stage) * (1 - burst) * np.exp(-((a - 1.35 * high) / (.55 * high))**2)
        froth = np.clip(np.maximum.reduce((fresh, trail, lip, splash)), 0, 1) * self.foam
        return push, z, froth, np.clip(.9 * np.maximum(fresh, trail) + .3 * lip, 0, 1)

    def __call__(self, x: Field, y: Field, seconds: float) -> tuple[Field, Field, Field, Field]:
        lift, foam, air = (np.zeros(len(x), np.float32) for _ in range(3))
        slide = np.zeros((len(x), 2), np.float32)
        dx, dy = x - self.place[0], y - self.place[1]
        a = dx * self.ahead[0] + dy * self.ahead[1] - self.speed * seconds
        near = np.nonzero((a > -45 * self.height) & (a < 9 * self.height))[0]
        if len(near):
            s = dx[near] * self.side[0] + dy[near] * self.side[1]
            push, lift[near], foam[near], air[near] = self._shape(a[near], s, seconds)
            slide[near] = push[:, None] * self.ahead
        return lift, foam, air, slide

    def ride(self, seconds: float, lead: float = 1.6, high: float = .45) -> tuple[Vector, Vector, Vector]:
        """Place, normal and direction of travel on the face, `lead` wave heights ahead of the curl.

        high is the share of the wave's height, from 0 in the trough to 1 at the crest.
        """
        along = self.run * seconds + lead * self.height

        def point(a: Field, s: float) -> Field:
            push, z, _, _ = self._shape(a, np.full(len(a), s), seconds)
            flat = np.array(self.place) + np.outer(a + push + self.speed * seconds, self.ahead) + s * self.side
            return np.column_stack((flat, z))

        a = np.linspace(0, 4 * self.height, 400)
        line = point(a, along)
        at = int(np.argmin(np.abs(line[:, 2] - (line[:, 2].min() + high * np.ptp(line[:, 2])))))
        up_face = Vector(line[max(at - 3, 0)] - line[min(at + 3, 399)])
        beside = Vector(point(a[at:at + 1], along + .1)[0] - point(a[at:at + 1], along - .1)[0])
        normal = up_face.cross(beside).normalized()
        normal = normal if normal.z > 0 else -normal
        travel = Vector((*(self.ahead * self.speed + self.side * self.run), 0))
        return Vector(line[at]), normal, (travel - normal * travel.dot(normal)).normalized()

    def drops(self, times: Field, dice: Field) -> tuple[Field, Field]:
        """Spray torn off the falling lip and thrown up where it lands."""
        landed = dice[:, 0] > .45
        s = self.run * times - self.fall * np.where(landed, 1. + .9 * dice[:, 1], 1.1 * dice[:, 1])
        a = self.height * np.where(landed, .7 + .9 * dice[:, 2], .2 + 1.1 * dice[:, 1])
        flat = np.array(self.place) + np.outer(a + self.speed * times, self.ahead) + np.outer(s, self.side)
        z = self.height * np.where(landed, .15 + .3 * dice[:, 2], 1. - .3 * dice[:, 1])
        out = self.speed * np.where(landed, .55 + .6 * dice[:, 3], .55 + .3 * dice[:, 3])
        up = np.where(landed, 1. + 4.2 * dice[:, 4]**1.5, .2 + 1.6 * dice[:, 4]) * sqrt(self.height / 1.8)
        across = 1.8 * (dice[:, 5] - .5)
        return (np.column_stack((flat, z)),
                np.column_stack((np.outer(out, self.ahead) + np.outer(across, self.side), up)))


def _hash(ids: Field, count: int) -> Field:
    """Uniform numbers in 0..1 that depend only on the drop, `count` per id."""
    value = ids.astype(np.uint64)[:, None] * np.uint64(0x9E3779B97F4A7C15) + (
        np.arange(1, count + 1, dtype=np.uint64) * np.uint64(0xD1B54A32D192ED03))
    value ^= value >> np.uint64(30)
    value *= np.uint64(0xBF58476D1CE4E5B9)
    value ^= value >> np.uint64(27)
    value *= np.uint64(0x94D049BB133111EB)
    return (value ^ (value >> np.uint64(31))).astype(np.float64) / 2.**64


class Spray:
    """Drops thrown from a moving source, exact at any time without stepping a simulation.

    source(times, dice) returns start positions and velocities, each N by 3, for drops born at `times`; dice holds
    six uniform random numbers per drop. rate is drops per second and size the range of radii, both in metres.

    The mesh holds the rate * life drops that can be in the air at once. For a burst shorter than a drop's life give
    span, its start and stop in seconds: the mesh then holds only the drops born in between.
    """

    SHAPE = np.array(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)), np.float32)
    FACES = np.array(((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)))

    def __init__(self, source: Callable[[Field, Field], tuple[Field, Field]], *, rate: float = 9000.,
                 life: float = .9, size: tuple[float, float] = (.0025, .012), wind: Sequence[float] = (0, 0, 0),
                 floor: float = -.3, seed: int = 1, name: str = "Spray",
                 span: tuple[float, float] | None = None) -> None:
        self.source, self.rate, self.life, self.size = source, rate, life, size
        self.wind, self.floor, self.seed = np.array(wind, float), floor, seed
        self.burst: Field | None = None
        if span:
            self.burst = np.arange(int(np.ceil(span[0] * rate)), int(np.ceil(span[1] * rate)))
            if not len(self.burst):
                raise ValueError(f"No drop is born within the span {span}")
        self.count = int(rate * life) if self.burst is None else len(self.burst)
        mesh = bpy.data.meshes.new(name)
        mesh.vertices.add(self.count * 6)
        faces = (np.arange(self.count)[:, None, None] * 6 + self.FACES[None]).reshape(-1, 3)
        mesh.loops.add(faces.size)
        mesh.loops.foreach_set("vertex_index", faces.ravel().astype(np.int32))
        mesh.polygons.add(len(faces))
        mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 3, dtype=np.int32))
        mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        mesh.update(calc_edges=True)
        material, graph, output = new_material(name)
        shader = graph.node("ShaderNodeBsdfPrincipled")
        graph.feed(shader, Base_Color=(.90, .93, .95), Roughness=.18, IOR=1.333, Transmission_Weight=.30)
        graph.link(shader.outputs[0], output.inputs["Surface"])
        mesh.materials.append(material)
        self.object = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(self.object)
        self._held: tuple[int, float] | None = None

    def pose(self, seconds: float) -> None:
        scene = bpy.context.scene
        marked = scene.get("film_frame")
        frame = scene.frame_current if marked is None else int(marked)
        if self._held is None or self._held[0] != frame or (marked is None and abs(seconds - self._held[1]) > .045):
            self._held = frame, seconds
        # Drops keep their place in the mesh, and the set of living drops holds while the shutter is open.
        if self.burst is None:
            newest = int(np.floor(self._held[1] * self.rate))
            ids = np.arange(newest - self.count + 1, newest + 1)
            ids = ids[np.argsort(ids % self.count)]
        else:
            ids = self.burst
        born = ids / self.rate
        # Drops of a burst wait unseen where they start and end. Beyond that the formula below would fling them away.
        age = np.clip(seconds - born, 0, self.life)[:, None] if self.burst is not None else (seconds - born)[:, None]
        dice = _hash(ids + 2**40 + self.seed * 7919, 8)
        start, speed = self.source(born, dice[:, :6])
        # Most drops are fine and stop quickly in the air; a few heavy ones fly on.
        size = self.size[0] + (self.size[1] - self.size[0]) * dice[:, 6]**3.5
        drag = np.clip(.011 / size, .8, 7.)[:, None]
        fall = self.wind + np.array((0, 0, -G)) / drag
        place = start + (speed - fall) * (1 - np.exp(-drag * age)) / drag + fall * age
        left = np.clip(1 - age[:, 0] / self.life, 0, 1)
        radius = size * np.minimum(1, 4 * left) * (place[:, 2] > self.floor) * (self._held[1] > born)
        points = place[:, None] + self.SHAPE[None] * radius[:, None, None]
        set_points(self.object, points.reshape(-1, 3))


# ---------------------------------------------------------------- sand

def sand_material(name: str = "Beach sand", *, dry: RGB = (.60, .50, .37), wet: RGB = (.33, .265, .185),
                  visibility: float | None = 30_000., ripples: float = 1.) -> bpy.types.Material:
    """Sand that darkens and shines where `wet_sand` marked it. Pattern sizes are metres in world space."""
    material, graph, output = new_material(name)
    place = graph.node("ShaderNodeNewGeometry").outputs["Position"]
    damp, shine = graph.attribute("sand_wet"), graph.attribute("sand_shine")
    broad = graph.noise(place, .7, 4).outputs[0]
    patch = graph.noise(place, 5.5, 5, .6).outputs[0]
    speck = graph.noise(place, 420, 2, .6).outputs[0]
    fleck = graph.voronoi(place, 55).outputs["Distance"]
    chips = graph.math("MULTIPLY", graph.ramp(fleck, .05, .11, 1, 0), graph.ramp(patch, .52, .64))
    tone = graph.math("ADD", graph.math("MULTIPLY", graph.math("SUBTRACT", broad, .5), .35),
                      graph.math("ADD", graph.math("MULTIPLY", graph.math("SUBTRACT", patch, .5), .35),
                                 graph.math("MULTIPLY", graph.math("SUBTRACT", speck, .5), .75)))
    pale = graph.mix(graph.ramp(tone, -.35, .35, smooth=False), tuple(c * .72 for c in dry),
                     tuple(min(1, c * 1.22) for c in dry))
    pale = graph.mix(graph.math("MULTIPLY", chips, .7), pale, (.78, .72, .62))
    dark = graph.mix(graph.ramp(tone, -.35, .35, smooth=False), tuple(c * .80 for c in wet),
                     tuple(c * 1.20 for c in wet))
    # Damp creeps unevenly, so the boundary follows the same mottling as the grain.
    edge = graph.math("ADD", damp, graph.math("MULTIPLY", graph.math("SUBTRACT", patch, .5), .35))
    soaked = graph.ramp(edge, .18, .62)
    color = graph.mix(soaked, pale, dark)

    waves = graph.node("ShaderNodeTexWave", bands_direction="DIAGONAL")
    graph.feed(waves, Vector=place, Scale=3.1, Distortion=7., Detail=2., Detail_Scale=.55)
    lumps = graph.math("ADD", graph.math("MULTIPLY", patch, .9),
                       graph.math("MULTIPLY", waves.outputs["Fac"], .22 * ripples))
    smoothing = graph.math("SUBTRACT", 1, graph.math("MULTIPLY", soaked, .88))
    relief = graph.node("ShaderNodeBump")
    graph.feed(relief, Strength=1., Distance=.030, Height=graph.math("MULTIPLY", lumps, smoothing))
    grit = graph.node("ShaderNodeBump")
    graph.feed(grit, Strength=graph.math("SUBTRACT", .55, graph.math("MULTIPLY", shine, .5)), Distance=.0012,
               Height=speck, Normal=relief.outputs[0])
    shader = graph.node("ShaderNodeBsdfPrincipled")
    rough = graph.mix(soaked, (.93, .93, .93), (.48, .48, .48))
    film = graph.ramp(graph.math("ADD", shine, graph.math("MULTIPLY", graph.math("SUBTRACT", patch, .5), .5)), .15, .75)
    graph.feed(shader, Base_Color=color, Roughness=rough, IOR=1.45, Normal=grit.outputs[0], Coat_Weight=film,
               Coat_Roughness=.045, Coat_IOR=1.333, Coat_Normal=relief.outputs[0])
    result = shader.outputs[0]
    if visibility:
        _no_lamp(material)
        result = _veil(graph, result, visibility, None)
    graph.link(result, output.inputs["Surface"])
    return material


def wet_sand(obj: bpy.types.Object, surf: Surf, seconds: float) -> None:
    """Mark damp and shining sand on any mesh that uses `sand_material`."""
    points = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3) @ np.array(obj.matrix_world.to_3x3()).T + np.array(obj.matrix_world.translation)
    damp, shine = surf.wetness(points[:, 0], points[:, 1], seconds)
    _attribute(obj.data, "sand_wet", "FLOAT", damp)
    _attribute(obj.data, "sand_shine", "FLOAT", shine)
    obj.data.update()


def footprints(track: Sequence[tuple[float, float]], *, left: bool = True, stride: float = .68, width: float = .16,
               foot: float = .26, press: float = .028, seed: int = 1) -> Callable[[Field, Field], Field]:
    """Barefoot prints along a walked line, as a height to add to the sand in metres."""
    rng = np.random.default_rng(seed)
    points = np.array(track, float)
    lengths = np.hypot(*np.diff(points, axis=0).T)
    along = np.concatenate(([0], np.cumsum(lengths)))
    prints = []
    side = 1 if left else -1
    for at in np.arange(.3, along[-1], stride):
        at += rng.normal(0, .03)
        px, py = np.interp(at, along, points[:, 0]), np.interp(at, along, points[:, 1])
        qx, qy = np.interp(at + .1, along, points[:, 0]), np.interp(at + .1, along, points[:, 1])
        way = atan2(qy - py, qx - px)
        prints.append((px - sin(way) * side * width / 2, py + cos(way) * side * width / 2,
                       way + side * .11 + rng.normal(0, .05), side, press * rng.uniform(.8, 1.2)))
        side = -side

    def height(x: Field, y: Field) -> Field:
        z = np.zeros(len(x))
        for px, py, way, hand, depth in prints:
            close = np.nonzero((np.abs(x - px) < .3) & (np.abs(y - py) < .3))[0]
            if not len(close):
                continue
            dx, dy = x[close] - px, y[close] - py
            u = (dx * cos(way) + dy * sin(way)) / foot
            v = (-dx * sin(way) + dy * cos(way)) / foot * hand
            # Heel, outer edge, ball and toes press in; the displaced sand rims the print.
            heel = np.exp(-((u + .36) / .15)**2 - (v / .125)**2)
            ball = np.exp(-((u - .19) / .15)**2 - ((v + .01) / .185)**2)
            blade = .6 * np.exp(-((u + .08) / .24)**2 - ((v - .07) / .085)**2)
            toes = sum(.7 * np.exp(-((u - .43 + .10 * k * k * .16) / .055)**2 - ((v + .135 - .068 * k) / .040)**2)
                       for k in range(5))
            dent = np.maximum(np.maximum(heel, ball), np.maximum(blade, toes))
            rim = np.exp(-((np.hypot(u / .62, v / .30) - 1) / .20)**2)
            z[close] += depth * (.30 * rim - np.minimum(dent * 1.25, 1))
        return z

    return height


class Sand:
    """Beach ground on a grid that follows the camera, damp where the surf has reached.

    height(x, y) gives metres above the still water level and must match the depth given to the sea. detail(x, y)
    adds footprints, lumps and castles, which the surf smooths away within its reach. Pass the sea so both share
    the same grid points: only then is the edge of a thin sheet of water clean. Pose the sea first.
    """

    def __init__(self, height: Callable[[Field, Field], Field], surf: Surf | None = None, *, sea: Sea | None = None,
                 detail: Callable[[Field, Field], Field] | None = None, level: float = 0., columns: int = 700,
                 rows: int = 640, far: float = 400., material: bpy.types.Material | None = None,
                 name: str = "Sand") -> None:
        self.height, self.detail, self.surf, self.sea = height, detail, surf, sea
        self.level, self.far = level, far
        if sea:
            rows, columns, level = sea.fan.rows, sea.fan.columns, sea.level
        self.object = grid_mesh(name, rows, columns, material or sand_material())
        self.fan = Fan(rows, columns)

    def _climb(self, camera: bpy.types.Object) -> float:
        """How far the ground has risen where the bottom of the frame meets it.

        A rising beach comes into view nearer than level ground.
        """
        world, data, render = placed(camera), camera.data, bpy.context.scene.render
        half = data.sensor_width / (2 * data.lens)
        down = data.shift_y * 2 * half - half * render.resolution_y / render.resolution_x
        eye, ray = world.translation, world.to_3x3().normalized() @ Vector((data.shift_x * 2 * half, down, -1))
        steps = np.r_[0, np.geomspace(.2, self.far, 400)]
        ground = self.level + self.height(eye.x + ray.x * steps, eye.y + ray.y * steps)
        met = np.nonzero(eye.z + ray.z * steps <= ground)[0]
        return max(0., float(ground[met[0]] - ground[0])) if len(met) else 0.

    def pose(self, seconds: float, camera: bpy.types.Object | None = None) -> None:
        def ground(eye: Vector) -> float:
            return self.level + float(self.height(np.array([eye.x]), np.array([eye.y]))[0])

        if self.sea:
            x, y = self.sea.points[:, 0], self.sea.points[:, 1]
        else:
            camera = camera or bpy.context.scene.camera
            x, y, _, _ = self.fan.spread(camera, seconds, ground, .5 + self._climb(camera), self.far, .6, self.far)
        z = self.height(x, y)
        if self.detail:
            kept = smooth(.45 * self.surf.height, .8 * self.surf.height, z) if self.surf else 1.
            z = z + kept * self.detail(x, y)
        set_points(self.object, np.stack((x, y, self.level + z), -1))
        if self.surf:
            damp, shine = self.surf.wetness(x, y, seconds)
            _attribute(self.object.data, "sand_wet", "FLOAT", damp)
            _attribute(self.object.data, "sand_shine", "FLOAT", shine)


# ---------------------------------------------------------------- pool water

class Pool:
    """Clear water in a rectangular basin, with sunlight focused on whatever lies under it.

    bounds is (x0, y0, x1, y1), sun the direction to the sun, height the slop from trough to crest. Tiles, fish and
    swimmers need `submerge(material, POOL)`, with below=True for a camera under the surface. Effects add local
    waves: callables of x, y and seconds returning lift, foam and air, all in metres and world space.
    """

    def __init__(self, bounds: tuple[float, float, float, float], depth: float = 1.4, *, level: float = 0.,
                 sun: Vector | Sequence[float] = (0, 0, 1), height: float = .025, length: float = .9,
                 cell: float = .02, effects: Sequence[Effect] = (), seed: int = 1, name: str = "Pool") -> None:
        x0, y0, x1, y1 = bounds
        self.depth, self.level, self.effects = depth, level, list(effects)
        self.ocean = Ocean.basin(height, length, seed=seed)
        self.sun = Vector(sun).normalized()
        self.columns, self.rows = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
        x, y = np.meshgrid(np.linspace(x0, x1, self.columns), np.linspace(y0, y1, self.rows))
        self.x, self.y = x.ravel(), y.ravel()
        self.cell = (x1 - x0) / (self.columns - 1), (y1 - y0) / (self.rows - 1)
        material, graph, output = new_material(f"{name} water")
        cover, _ = _foam_mask(graph, graph.node("ShaderNodeNewGeometry").outputs["Position"],
                                    graph.attribute("water_foam"))
        glass = graph.node("ShaderNodeBsdfGlass")
        graph.feed(glass, Roughness=0., IOR=1.333)
        froth = graph.node("ShaderNodeBsdfPrincipled")
        graph.feed(froth, Base_Color=(.80, .83, .84), Roughness=.6)
        surface = graph.shader_mix(cover, glass.outputs[0], froth.outputs[0])
        graph.link(_pass_light(graph, surface, cover), output.inputs["Surface"])
        self.object = grid_mesh(name, self.rows, self.columns, material)

    def heights(self, x: Field, y: Field, seconds: float) -> Field:
        """Surface level at world positions."""
        z = self.ocean.offsets(x, y, seconds)[:, 2].astype(float)
        for effect in self.effects:
            z = z + effect(x, y, seconds)[0]
        return self.level + z

    def pose(self, seconds: float) -> None:
        z = self.heights(self.x, self.y, seconds)
        set_points(self.object, np.stack((self.x, self.y, z), -1))
        _attribute(self.object.data, "water_light", "FLOAT", self._focus(z))
        foam = np.zeros(len(z), np.float32)
        for effect in self.effects:
            foam = np.maximum(foam, effect(self.x, self.y, seconds)[1])
        _attribute(self.object.data, "water_foam", "FLOAT", foam)

    def _focus(self, z: Field) -> Field:
        """Follow one ray per point to the floor and count where they land, as seen back along the sun."""
        dy, dx = np.gradient(z.reshape(self.rows, self.columns), self.cell[1], self.cell[0])
        normal = np.stack((-dx.ravel(), -dy.ravel(), np.ones(len(z))), -1)
        normal /= np.linalg.norm(normal, axis=1)[:, None]
        sun = np.array(self.sun)
        entry = np.clip(normal @ sun, .02, 1)
        inner = np.sqrt(1 - (1 - entry**2) / 1.333**2)
        ray = -sun / 1.333 + (entry / 1.333 - inner)[:, None] * normal
        fall = (self.depth + z - self.level) / np.maximum(-ray[:, 2], .1)
        shift = ray[:, :2] * fall[:, None] + sun[:2] * self.depth / max(.05, sun[2])
        u = np.arange(len(z)) % self.columns + shift[:, 0] / self.cell[0]
        v = np.arange(len(z)) // self.columns + shift[:, 1] / self.cell[1]
        i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fu, fv = u - i, v - j
        light = np.zeros(len(z))
        for a, b, share in ((0, 0, (1 - fu) * (1 - fv)), (1, 0, fu * (1 - fv)), (0, 1, (1 - fu) * fv), (1, 1, fu * fv)):
            light += np.bincount((j + b) % self.rows * self.columns + (i + a) % self.columns, share, len(z))
        # The sun is half a degree wide, which blurs the pattern by about a cell.
        light = light.reshape(self.rows, self.columns)
        for axis in (0, 1):
            light = .5 * light + .25 * (np.roll(light, 1, axis) + np.roll(light, -1, axis))
        return light.ravel()


# ---------------------------------------------------------------- things under water

def submerge(material: bpy.types.Material, water: Water = TROPICAL, *, visibility: float = 12., level: float = 0.,
             light: float = 1., below: bool = False) -> None:
    """Tint a material by the water in front of it.

    By default this acts only on what is seen through a refractive surface, so a fin above the water keeps its own
    colour. Use below=True when the camera itself is under water. light is the brightness of the open water, near
    1 in full sun.

    This counts the way to the eye only, water_color() also the way down. For a bottom that meets opaque water, seen
    at a low angle, pass a Water with 1.93 times the fade and a visibility of a kilometre.

    Only a material that ends in a Principled shader, with or without haze, is coloured. Any other is dimmed by the
    grey value of the tint, and so is the second of two calls on one material.
    """
    graph = Graph(material.node_tree)
    output = next(n for n in material.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
    if not output.inputs["Surface"].is_linked:
        return
    _no_lamp(material)
    shader = output.inputs["Surface"].links[0].from_socket
    path = graph.node("ShaderNodeLightPath")
    geometry = graph.node("ShaderNodeNewGeometry")
    split = graph.node("ShaderNodeSeparateXYZ")
    graph.link(geometry.outputs["Position"], split.inputs[0])
    seen = path.outputs["Is Camera Ray"] if below else path.outputs["Is Transmission Ray"]
    wet = graph.math("MULTIPLY", seen, graph.math("LESS_THAN", split.outputs[2], level + .001))
    length = graph.math("MULTIPLY", path.outputs["Ray Length"], wet)
    clarity = graph.node("ShaderNodeCombineColor")
    keep = graph.node("ShaderNodeCombineColor")
    for index, fade in enumerate(water.fade):
        # A black target vanishes at 3.9 optical depths. Colour fades on top of that.
        rate = 2.6 / visibility + fade * .75
        left = graph.math("EXPONENT", graph.math("MULTIPLY", length, -rate))
        graph.link(left, clarity.inputs[index])
        graph.link(graph.math("SUBTRACT", 1, left), keep.inputs[index])
    # Attenuate by mixing toward black per channel, then add the light scattered into the path.
    veil = graph.node("ShaderNodeEmission")
    up = graph.node("ShaderNodeSeparateXYZ")
    graph.link(geometry.outputs["Incoming"], up.inputs[0])
    brighter = graph.math("SUBTRACT", 1, graph.math("MULTIPLY", up.outputs[2], .55))
    scatter = graph.mix(1, tuple(min(1., c) for c in water.deep), keep.outputs[0], "MULTIPLY")
    graph.feed(veil, Color=scatter, Strength=graph.math("MULTIPLY", brighter, 1.5 * light))
    filtered = _filtered(graph, shader, clarity.outputs[0])
    both = graph.node("ShaderNodeAddShader")
    graph.link(filtered, both.inputs[0])
    graph.link(veil.outputs[0], both.inputs[1])
    graph.link(both.outputs[0], output.inputs["Surface"])


def _filtered(graph: Graph, shader: bpy.types.NodeSocket, tint: bpy.types.NodeSocket) -> bpy.types.NodeSocket:
    """Multiply a finished shader by a colour: split it into three masked copies by channel weight."""
    node = shader.node
    if node.name.startswith(HAZE):
        graph.link(_filtered(graph, node.inputs[1].links[0].from_socket, tint), node.inputs[1])
        return shader
    if node.type == "BSDF_PRINCIPLED":
        base = node.inputs["Base Color"]
        first = base.links[0].from_socket if base.is_linked else tuple(base.default_value)[:3]
        graph.link(graph.mix(1, first, tint, "MULTIPLY"), base)
        gray = graph.node("ShaderNodeRGBToBW")
        graph.link(tint, gray.inputs[0])
        level = node.inputs["Specular IOR Level"]
        if not level.is_linked:
            graph.link(graph.math("MULTIPLY", gray.outputs[0], level.default_value), level)
        return shader
    gray = graph.node("ShaderNodeRGBToBW")
    graph.link(tint, gray.inputs[0])
    dark = graph.node("ShaderNodeEmission")
    graph.feed(dark, Strength=0.)
    return graph.shader_mix(gray.outputs[0], dark.outputs[0], shader)


# ---------------------------------------------------------------- dusk sky

class DuskSky:
    """A photographed dusk with a sun that can still sink through its haze.

    `sun` is the direction to the disc. Set the disc height with `aim(height)` in radians, measured at the
    centre of the sun; the horizon lies near -0.001 for an eye three metres up. photo dims the photograph against
    the glow, which is given as the brightness of its core, that of its skirt, and the skirt's width in radians.
    tint colours the glow and the light it lays on the water, and disc is the brightness of the sun itself. fire gives
    the colour of the disc at the horizon and a degree above it. mirror brightens and warms the sky from ten degrees up
    where only the water shows it, for near waves whose steep faces would mirror a sky as good as black.
    """

    RADIUS = .00465

    def __init__(self, height: float, azimuth: float, *, strength: float = .45, power: float = 4.5,
                 warmth: float = 1., drift: float = 0., photo: float = 1.,
                 glow: tuple[float, float, float] = (2.6, 1.1, .10), tint: RGB = (1., .44, .115),
                 disc: float = 30., fire: tuple[RGB, RGB] = ((1., .34, .07), (1., .60, .20)),
                 mirror: float = 1.) -> None:
        self.azimuth, self.tint = azimuth, tint
        world = bpy.data.worlds.new("Dusk")
        bpy.context.scene.world = world
        world.use_nodes = True
        graph = Graph(world.node_tree)
        graph.tree.nodes.clear()
        ray = graph.node("ShaderNodeTexCoord").outputs["Generated"]
        turned = graph.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        # The photograph keeps its glow in the middle column, which an environment texture puts at +x.
        graph.feed(turned, Vector=ray, Angle=drift - azimuth)
        facing = turned.outputs[0]
        split = graph.node("ShaderNodeSeparateXYZ")
        graph.link(facing, split.inputs[0])
        across = graph.math("ARCTAN2", graph.math("MULTIPLY", split.outputs[1], -1), split.outputs[0])
        up = graph.math("ARCSINE", split.outputs[2])
        wide = graph.node("ShaderNodeTexEnvironment", image=self._image("dusk_sky.exr"))
        graph.link(facing, wide.inputs["Vector"])
        color = wide.outputs["Color"]
        for name, side, top, soft in (("dusk_wide.exr", 45., 60., 6.), ("dusk_near.exr", 15., 16., 2.)):
            side, top, soft = side * pi / 180, top * pi / 180, soft * pi / 180
            place = graph.node("ShaderNodeCombineXYZ")
            graph.link(graph.ramp(across, -side, side, smooth=False), place.inputs[0])
            graph.link(graph.ramp(up, 0, top, smooth=False), place.inputs[1])
            patch = graph.node("ShaderNodeTexImage", image=self._image(name), extension="EXTEND",
                               interpolation="Cubic")
            graph.link(place.outputs[0], patch.inputs["Vector"])
            inside = graph.math("MULTIPLY", graph.ramp(graph.math("ABSOLUTE", across), side - soft, side, 1, 0),
                                graph.ramp(up, top - soft, top, 1, 0))
            color = graph.mix(inside, color, patch.outputs["Color"])

        # Dust near the horizon takes the blue out while the sun is up.
        low = graph.ramp(up, 0, .5, warmth, .25 * warmth)
        color = graph.mix(low, color, graph.mix(1, color, (1.22, .80, .46), "MULTIPLY"))

        if photo != 1:
            color = graph.mix(1, color, (photo, .88 * photo, .85 * photo), "MULTIPLY")

        if mirror != 1:
            seen = graph.math("MULTIPLY", graph.node("ShaderNodeLightPath").outputs["Is Glossy Ray"], graph.ramp(up, .17, .70))
            color = graph.mix(seen, color, graph.mix(1, color, (mirror, .80 * mirror, .62 * mirror), "MULTIPLY"))

        # Scattered light round the disc fades as the disc goes down.
        self._low = graph.node("ShaderNodeValue")
        self._low.outputs[0].default_value = height
        rise = graph.math("SUBTRACT", up, self._low.outputs[0])
        away = graph.math("SQRT", graph.math("ADD", graph.math("MULTIPLY", rise, rise),
                                             graph.math("MULTIPLY", across, across)))
        near = graph.math("EXPONENT", graph.math("DIVIDE", away, -.016))
        broad = graph.math("EXPONENT", graph.math("DIVIDE", away, -glow[2]))
        self._glow = graph.node("ShaderNodeValue")
        halo = graph.math("MULTIPLY", self._glow.outputs[0],
                          graph.math("ADD", graph.math("MULTIPLY", near, glow[0]), graph.math("MULTIPLY", broad, glow[1])))
        light = graph.node("ShaderNodeCombineColor")
        for value, socket in zip(tint, light.inputs):
            graph.link(graph.math("MULTIPLY", halo, value), socket)
        color = graph.mix(1, color, light.outputs[0], "ADD")
        sky = graph.node("ShaderNodeBackground")
        graph.feed(sky, Color=color, Strength=strength)

        # Refraction flattens the low disc, and layers of warm air notch its rim.
        layers = graph.node("ShaderNodeTexNoise", noise_dimensions="1D")
        graph.feed(layers, W=graph.math("MULTIPLY", up, 1500), Detail=2.)
        warp = graph.math("ADD", 1, graph.math("MULTIPLY", graph.math("SUBTRACT", layers.outputs[0], .5), .16))
        flat = graph.math("DIVIDE", rise, .88)
        round_ = graph.math("MULTIPLY", across, warp)
        edge = graph.math("DIVIDE", graph.math("SQRT", graph.math(
            "ADD", graph.math("MULTIPLY", flat, flat), graph.math("MULTIPLY", round_, round_))), self.RADIUS)
        shape = graph.ramp(edge, .955, 1.03, 1, 0)
        limb = graph.math("SUBTRACT", 1, graph.math("MULTIPLY", .45, graph.math("POWER", edge, 4)))
        clear = graph.ramp(up, -.002, .02, .22, 1.)
        path = graph.node("ShaderNodeLightPath").outputs["Is Camera Ray"]
        burning = graph.node("ShaderNodeEmission")
        graph.feed(burning, Color=graph.mix(graph.ramp(up, -.002, .018), *fire),
                   Strength=graph.math("MULTIPLY", graph.math("MULTIPLY", shape, limb),
                                       graph.math("MULTIPLY", clear, graph.math("MULTIPLY", path, disc))))
        both = graph.node("ShaderNodeAddShader")
        graph.link(sky.outputs[0], both.inputs[0])
        graph.link(burning.outputs[0], both.inputs[1])
        graph.link(both.outputs[0], graph.node("ShaderNodeOutputWorld").inputs[0])
        lamp = bpy.data.lights.new("Low sun", "SUN")
        lamp.angle, lamp.color = 2 * self.RADIUS, (1, .40, .11)
        self.lamp = bpy.data.objects.new(lamp.name, lamp)
        bpy.context.scene.collection.objects.link(self.lamp)
        self.power = power
        self._glints: list[tuple[bpy.types.Node, bpy.types.Node, float]] = []
        self.aim(height)

    def glitter(self, sea: Sea, *, start: tuple[float, float] = (90., 320.), strength: float = 45.) -> None:
        """Add the bright column under the disc where the sea is too far away for its waves to be in the grid.

        The faces seen out there lean away from a sun this low, so the renderer leaves them unlit, although
        facets smaller than a face still mirror it. start gives the distances in metres over which the column
        takes over from the waves of the grid. Call it once, after the sea is made.
        """
        graph = Graph(sea.material.node_tree)
        output = next(node for node in graph.tree.nodes if node.type == "OUTPUT_MATERIAL")
        water = output.inputs["Surface"].links[0].from_socket
        incoming = graph.node("ShaderNodeNewGeometry").outputs["Incoming"]
        path = graph.node("ShaderNodeLightPath")
        lift, level = graph.node("ShaderNodeValue"), graph.node("ShaderNodeValue")
        ahead = cos(self.azimuth), sin(self.azimuth), 0.
        across = graph.vector("DOT_PRODUCT", incoming, (-ahead[1], ahead[0], 0.))
        faces_sun = graph.math("LESS_THAN", graph.vector("DOT_PRODUCT", incoming, ahead), 0)
        # A facet mirrors the sun when it stands halfway between both directions. Its slope is the sideways part
        # of their sum over the upright part, and slopes are spread normally. The sun's width blurs the result.
        rise = graph.vector("DOT_PRODUCT", incoming, (0., 0., 1.))
        upright = graph.math("MAXIMUM", graph.math("ADD", rise, lift.outputs[0]), 1e-4)
        waves = graph.math("MULTIPLY", upright, sqrt(.5 * sea.ocean.slope))
        width = graph.math("SQRT", graph.math("ADD", graph.math("MULTIPLY", waves, waves), (.5 * self.RADIUS)**2))
        off = graph.math("DIVIDE", across, width)
        bell = graph.math("EXPONENT", graph.math("MULTIPLY", graph.math("MULTIPLY", off, off), -.5))
        column = graph.math("MULTIPLY", bell, graph.math("DIVIDE", waves, width))
        turned = graph.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
        graph.feed(turned, Vector=graph.attribute("water_rest", "Vector"), Angle=-sea.ocean.heading)
        place = graph.node("ShaderNodeSeparateXYZ")
        graph.link(turned.outputs[0], place.inputs[0])
        spot = graph.node("ShaderNodeCombineXYZ")
        clock = graph.tree.nodes["clock"].outputs[0]
        for value, size, socket in ((place.outputs[0], 9., 0), (place.outputs[1], 2.4, 1), (clock, .8, 2)):
            graph.link(graph.math("DIVIDE", value, size), spot.inputs[socket])
        spark = graph.ramp(graph.noise(spot.outputs[0], 1, 3, .6).outputs[0], .46, .66)
        # Near by, such a patch is seen to consist of single glints. Far off these average out to one.
        glints = graph.ramp(graph.noise(spot.outputs[0], 9, 3, .7).outputs[0], .47, .60, 0., 2.6)
        spark = graph.math("MULTIPLY", spark, glints)
        amount: Any = graph.math("MULTIPLY", level.outputs[0], path.outputs["Is Camera Ray"])
        for factor in (faces_sun, column, spark, graph.ramp(path.outputs["Ray Length"], *start)):
            amount = graph.math("MULTIPLY", amount, factor)
        light = graph.node("ShaderNodeEmission")
        graph.feed(light, Color=self.tint, Strength=amount)
        both = graph.node("ShaderNodeAddShader")
        graph.link(water, both.inputs[0])
        graph.link(light.outputs[0], both.inputs[1])
        graph.link(both.outputs[0], output.inputs["Surface"])
        self._glints.append((lift, level, strength))
        self._shine()

    def _shine(self) -> None:
        for lift, level, strength in self._glints:
            lift.outputs[0].default_value = self.sun.z
            level.outputs[0].default_value = strength * self.lamp.data.energy / self.power

    @staticmethod
    def _image(name: str) -> bpy.types.Image:
        image = bpy.data.images.load(str(ASSETS / name), check_existing=True)
        image.colorspace_settings.name = "Linear Rec.709"
        return image

    def aim(self, height: float) -> None:
        """Move the disc and dim its lamp as the sea takes it."""
        self._low.outputs[0].default_value = height
        shown = min(1., max(0., (height + .001 + self.RADIUS) / (2 * self.RADIUS)))
        self._glow.outputs[0].default_value = .35 + .65 * shown
        lift = max(height, .0012)
        self.sun = Vector((cos(self.azimuth) * cos(lift), sin(self.azimuth) * cos(lift), sin(lift)))
        self.lamp.rotation_euler = (-self.sun).to_track_quat("-Z", "Y").to_euler()
        self.lamp.data.energy = self.power * shown * (.35 + .65 * min(1., max(0., height / .02)))
        self._shine()


def dusk_sky(height: float = .02, azimuth: float = pi / 2, **settings: Any) -> DuskSky:
    """World, sun disc and sun lamp for the four shots of the evening opening. Angles are radians."""
    return DuskSky(height, azimuth, **settings)
