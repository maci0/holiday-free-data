"""The resort island from the air: relief, forest, beaches, hotels, lagoon and reef.

    island = Island(day)                            # day = cinema_look.sky(...)
    island.pose(seconds)                            # after placing the camera
    z = island.height(x, y)                         # metres above the sea for arrays or numbers

North is +Y and the island is centred on the origin, about 2.7 by 1.5 km with a 428 m ridge. The resort
beach runs along the south coast from x = -800 to 600 near y = -600. shore(x) gives its waterline.
The relief comes from scripts/bake_island.py. Detail holds from about 90 m above the ground upward.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from itertools import pairwise
from math import cos, pi, radians, sin
from pathlib import Path
from typing import Any

import bpy
import cinema_boats as boats
import cinema_buildings as buildings
import cinema_flora as flora
import cinema_shore as sea
import numpy as np
from cinema_craft import Shader, Val
from cinema_look import Sky
from cinema_shapes import Shape, asset, place
from mathutils import Vector

Array = np.ndarray
HEIGHTS = Path(__file__).resolve().parents[1] / "art/film-assets/aircraft/island_height.png"
SPAN = 4200.
# The part of the map with roads and plots, as x0, y0, x1, y1.
PLAN = (-1000., -760., 900., -60.)
PLAN_CELL = .8
# Kind, x, metres from the waterline to the front, turn in degrees, wall and accent colours.
PLOTS: tuple[tuple[str, float, float, float, tuple[float, float, float], tuple[float, float, float]], ...] = (
    ("tower", 60, 74, 2, (.74, .72, .66), (.05, .27, .29)),
    ("slab", 146, 88, -4, (.76, .73, .66), (.60, .20, .12)),
    ("terraces", -34, 92, 6, (.72, .62, .48), (.05, .27, .29)),
    ("courtyard", 246, 82, 3, (.75, .70, .58), (.60, .20, .12)),
    ("slab", -138, 104, 8, (.70, .72, .70), (.10, .22, .40)),
    ("tower", 344, 108, -6, (.74, .70, .62), (.55, .33, .10)),
    ("terraces", 196, 168, -8, (.76, .74, .69), (.10, .22, .40)),
    ("courtyard", 84, 176, 5, (.70, .56, .40), (.05, .27, .29)),
    ("cabanas", 8, 36, 0, (.74, .72, .66), (.60, .20, .12)),
    ("cabanas", 196, 36, 0, (.74, .72, .66), (.05, .27, .29)),
    ("cabanas", 300, 38, 2, (.74, .72, .66), (.55, .33, .10)),
)
FOOT = {"slab": (45, 35), "tower": (40, 40), "terraces": (45, 40), "courtyard": (50, 45), "villa": (20, 20),
        "cabanas": (40, 30), "bungalow": (9, 12)}


def _soft(values: Array, low: float, high: float) -> Array:
    t = np.clip((values - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def _box(values: Array, cells: int) -> Array:
    """Mean over a square window."""
    for axis in (0, 1):
        pad = [(cells + 1, cells) if k == axis else (0, 0) for k in (0, 1)]
        total = np.cumsum(np.pad(values, pad, mode="edge"), axis, dtype=float)
        n = total.shape[axis]
        upper, lower = np.arange(2 * cells + 1, n), np.arange(0, n - 2 * cells - 1)
        values = ((np.take(total, upper, axis) - np.take(total, lower, axis)) / (2 * cells + 1)).astype(np.float32)
    return values


def _read(table: Array, x: Array, y: Array, box: tuple[float, float, float, float]) -> Array:
    """Bilinear lookup in a table whose first row lies at the low y edge."""
    rows, columns = table.shape
    u = np.clip((x - box[0]) / (box[2] - box[0]) * columns - .5, 0, columns - 1.001)
    v = np.clip((y - box[1]) / (box[3] - box[1]) * rows - .5, 0, rows - 1.001)
    i, j = u.astype(int), v.astype(int)
    a, b = u - i, v - j
    return ((table[j, i] * (1 - a) + table[j, i + 1] * a) * (1 - b)
            + (table[j + 1, i] * (1 - a) + table[j + 1, i + 1] * a) * b)


def _segment(x: Array, y: Array, line: Array) -> Array:
    """Distance from points to a polyline."""
    found = np.full(np.broadcast(x, y).shape, 1e9)
    for a, b in pairwise(line):
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / max(1e-9, d @ d), 0, 1)
        found = np.minimum(found, np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]))
    return found


def _jetty(length: float, width: float) -> Any:
    """Timber jetty for views from the air: boards, piles and a rail. The deck top is at z = 0, from y = 0 out to y = length."""
    out, s = asset("Jetty"), Shape(3)
    board, pile = buildings.timber((.33, .27, .21), .78, vary=.34), buildings.timber((.12, .10, .075), .8, vary=.2)
    for y in np.arange(0, length, .5):
        s.box(board, (-width / 2, float(y), -.05), (width / 2, float(y) + .47, 0))
    for side in (-1, 1):
        x = side * (width / 2 + .1)
        for y in np.arange(.2, length, 2.4):
            s.box(pile, (x - .11, float(y) - .11, -3), (x + .11, float(y) + .11, .9))
        s.box(pile, (x - .04, 0, .78), (x + .04, length, .84))
    s.build("Jetty", out)
    return out


def distant_textures(near: Iterable[bpy.types.Object] = (), side: int = 512) -> None:
    """Scale down every picture that no object in ``near`` uses. At 2K they take 16 MB each for houses of a hundred pixels."""

    def pictures(tree: bpy.types.NodeTree | None) -> Iterator[bpy.types.Image]:
        for node in tree.nodes if tree else ():
            if node.type == "TEX_IMAGE" and node.image:
                yield node.image
            elif node.type == "GROUP":
                yield from pictures(node.node_tree)

    kept = {image for obj in near for slot in obj.material_slots if slot.material for image in pictures(slot.material.node_tree)}
    for image in bpy.data.images:
        if image.source == "FILE" and not image.is_float and image not in kept and min(image.size) > side:
            image.scale(side * image.size[0] // min(image.size), side * image.size[1] // min(image.size))


class Island:
    """Land, plants, buildings and water. ``trees`` thins or thickens the forest, and grid is the water's columns and rows."""

    def __init__(self, day: Sky, *, visibility: float = 34_000., trees: float = 1., wind: float = 6.,
                 grid: tuple[int, int] = (720, 760)) -> None:
        from PIL import Image

        bpy.context.scene.cycles.debug_use_compact_bvh = True       # land and sea hold over two million triangles
        self.box = (-SPAN / 2, -SPAN / 2, SPAN / 2, SPAN / 2)
        raw = np.asarray(Image.open(HEIGHTS), np.float32)[::-1] / 100 - 100
        self.cell = SPAN / raw.shape[0]
        self.table = raw.copy()
        self.rng = np.random.default_rng(17)
        self.visibility = visibility
        columns = (np.arange(raw.shape[1]) + .5) * self.cell - SPAN / 2
        rows = (np.arange(raw.shape[0]) + .5) * self.cell - SPAN / 2
        first = np.argmax(raw > .1, axis=0)
        edge = np.where((raw > .1).any(0), rows[first], np.nan)
        inside = (columns > -900) & (columns < 700)
        self._shore = columns[inside], np.convolve(np.pad(edge[inside], 4, "edge"), np.ones(9) / 9, "valid")
        self.plots = self._plots()
        self._level()
        self.plan = self._draw()
        self._land()
        self._buildings()
        self._forest(trees)
        depth = sea.depth_map(-self.table, self.box)
        south = (-1250., -1500., 950., -420.)
        waves = sea.Surf(depth, south, height=.65, period=8.5, heading=radians(97), cells=520, slope=.09)
        self.water = sea.open_sea(wind=wind, heading=radians(125), swell=.8, sun=day.sun, visibility=visibility, reach=2200, columns=grid[0], rows=grid[1],
                                  depth=depth, water=sea.TROPICAL, floor=self._floor(), effects=[waves])
        self._moor()
        # Every material shares the sea's haze, so land and water fade alike.
        for mat in {slot.material for obj in bpy.data.objects for slot in obj.material_slots if slot.material}:
            if mat.name in self._clear or mat == self.water.material or mat.get("hazed"):
                continue
            mat["hazed"] = True
            sea.add_haze(mat, visibility)

    # Site ------------------------------------------------------------------------------------------

    def shore(self, x: float) -> float:
        return float(np.interp(x, *self._shore))

    def height(self, x: Any, y: Any) -> Any:
        return _read(self.table, np.asarray(x, float), np.asarray(y, float), self.box)

    def _plots(self) -> list[tuple[str, float, float, float, Any, Any]]:
        self._clear = {mat.name for mat in bpy.data.materials}
        plots: list[tuple[str, float, float, float, Any, Any]] = []
        for kind, x, back, turn, wall, accent in PLOTS:
            plots.append((kind, x, self.shore(x) + back + FOOT[kind][1] / 2, radians(turn), wall, accent))
        colours = ((.74, .70, .60), (.70, .52, .34), (.72, .72, .68))
        for k in range(14):  # Villas step up the slope behind the hotels.
            x = -260 + k * 47 + float(self.rng.uniform(-9, 9))
            y = self.shore(x) + 252 + 34 * (k % 2) + float(self.rng.uniform(-8, 8))
            plots.append(("villa", x, y, float(self.rng.uniform(-.3, .3)), colours[k % 3], (.05, .27, .29)))
        for k in range(15):  # Thatched huts under the palms west of the hotels.
            x = -640 + k * 29 + float(self.rng.uniform(-5, 5))
            y = self.shore(x) + 46 + 17 * (k % 2) + float(self.rng.uniform(-3, 3))
            plots.append(("bungalow", x, y, float(self.rng.uniform(-.25, .25)), None, None))
        return plots

    def _level(self) -> None:
        """Cut terraces for the buildings, so no wall floats or drowns."""
        n = self.table.shape[0]
        for kind, x, y, _, _, _ in self.plots:
            reach = max(FOOT[kind]) * .62
            i, j = (int((c + SPAN / 2) / self.cell) for c in (x, y))
            r = int(reach * 2 / self.cell) + 2
            a, b = slice(max(0, j - r), min(n, j + r + 1)), slice(max(0, i - r), min(n, i + r + 1))
            yy, xx = np.meshgrid((np.arange(a.start, a.stop) + .5) * self.cell - SPAN / 2,
                                 (np.arange(b.start, b.stop) + .5) * self.cell - SPAN / 2, indexing="ij")
            keep = 1 - _soft(np.hypot(xx - x, yy - y), reach, reach * 1.7)
            level = max(2.2, float(self.height(x, y)))
            part = self.table[a, b]
            self.table[a, b] = np.where(part > .5, part + (level - part) * keep, part)

    def _draw(self) -> Array:
        """Plan of the resort: roads, lawns and trodden sand, each 0..1 on a fine grid."""
        x0, y0, x1, y1 = PLAN
        x, y = np.meshgrid(np.arange(x0, x1, PLAN_CELL) + PLAN_CELL / 2, np.arange(y0, y1, PLAN_CELL) + PLAN_CELL / 2)
        wave = 2.2 * np.sin(x / 31) + 1.4 * np.sin(y / 17 + 1)
        coast = np.array([(s, self.shore(s) + 134 + 7 * np.sin(s / 90)) for s in np.linspace(-820, 560, 47)])
        upper = np.array([(s, self.shore(s) + 232 + 12 * np.sin(s / 70 + 1)) for s in np.linspace(-300, 420, 25)])
        lines = [(coast, 3.1), (upper, 2.6)]
        for s in (-250, -90, 112, 292, 410):
            lines.append((np.array([(s + 5 * np.sin(k), self.shore(s) + d) for k, d in enumerate(np.linspace(134, 246, 7))]), 2.6))
        for s in (-560, -430, -90, 34, 112, 222, 380):
            lines.append((np.array([(s + 3 * np.sin(2 * k), self.shore(s) + d) for k, d in enumerate(np.linspace(26, 134, 7))]), 1.4))
        road = np.zeros(x.shape, np.float32)
        for line, half in lines:
            road = np.maximum(road, 1 - _soft(_segment(x, y, line), half - .4, half + .6))
        lawn = np.zeros(x.shape, np.float32)
        for kind, px, py, _, _, _ in self.plots:
            reach = max(FOOT[kind]) * (.66 if kind != "bungalow" else .75)
            lawn = np.maximum(lawn, 1 - _soft(np.hypot(x - px, y - py) + wave * .8, reach, reach + 7))
        inland = y - np.interp(x, *self._shore)
        trodden = (1 - _soft(inland + wave, 30, 48)) * (x > -860) * (x < 640)
        return np.stack((road, lawn, trodden.astype(np.float32)), 2)

    # Land ------------------------------------------------------------------------------------------

    def _merged(self, z: Array, cover: Array) -> tuple[Array, Array]:
        """Join two by two cells under the forest, away from the resort. Clears them in cover and returns heights and blocks.

        The full grid is 1.3 million triangles, and trees hide most of it.
        """
        half = cover.shape[0] // 2
        x = (2 * np.arange(half) + 1.5) * self.cell - SPAN / 2
        inland = x[:, None] - np.interp(x, *self._shore)
        resort = (x > -950) & (x < 750) & (inland < 440)
        wide = cover[:2 * half, :2 * half].reshape(half, 2, half, 2).all((1, 3)) & ~resort
        cover[:2 * half, :2 * half] &= ~wide.repeat(2, 0).repeat(2, 1)
        # A fine cell next to a joined pair has a corner halfway along its edge. Put on that edge, it leaves no crack.
        ground = z.copy()
        j, i = 2 * np.array(np.nonzero(wide))
        for a, b in (((0, 0), (0, 2)), ((2, 0), (2, 2)), ((0, 0), (2, 0)), ((0, 2), (2, 2))):
            ground[j + (a[0] + b[0]) // 2, i + (a[1] + b[1]) // 2] = (z[j + a[0], i + a[1]] + z[j + b[0], i + b[1]]) / 2
        return ground, wide

    def _land(self) -> None:
        z = self.table
        n = z.shape[0]
        gy, gx = np.gradient(z, self.cell)
        self.slope = np.hypot(gx, gy)
        cover = np.maximum.reduce((z[:-1, :-1], z[1:, :-1], z[:-1, 1:], z[1:, 1:])) > -1.4
        ground, wide = self._merged(z, cover)
        j, i = np.nonzero(cover)
        fine = np.stack((j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i), 1)
        j, i = 2 * np.array(np.nonzero(wide))
        used, corner = np.unique(np.concatenate((fine, np.stack((j * n + i, j * n + i + 2, (j + 2) * n + i + 2, (j + 2) * n + i), 1))),
                                 return_inverse=True)
        count = corner.size // 4
        row, column = used // n, used % n
        points = np.stack(((column + .5) * self.cell - SPAN / 2, (row + .5) * self.cell - SPAN / 2, ground[row, column]), 1)
        mesh = bpy.data.meshes.new("Island")
        mesh.vertices.add(len(points))
        mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
        mesh.loops.add(corner.size)
        mesh.loops.foreach_set("vertex_index", corner.astype(np.int32).ravel())
        mesh.polygons.add(count)
        mesh.polygons.foreach_set("loop_start", np.arange(0, corner.size, 4, dtype=np.int32))
        mesh.polygons.foreach_set("use_smooth", np.ones(count, bool))
        mesh.update(calc_edges=True)
        mesh.attributes.new("steep", "FLOAT", "POINT").data.foreach_set("value", self.slope[row, column].astype(np.float32))
        # Hollows hold soil and water, crests are dry and open.
        hollow = (_box(z, 9) - z)[row, column] / 8
        mesh.attributes.new("hollow", "FLOAT", "POINT").data.foreach_set("value", np.clip(hollow, -1, 1).astype(np.float32))
        mesh.materials.append(self._ground())
        self.land = bpy.data.objects.new("Island", mesh)
        bpy.context.scene.collection.objects.link(self.land)

    def _ground(self) -> bpy.types.Material:
        s = Shader("Island ground")
        spot = s.coord("World")
        z = s.xyz(spot)[2]
        steep, hollow = Val(s, s.attribute("steep")["Fac"]), Val(s, s.attribute("hollow")["Fac"])
        broad, fine = s.noise(spot, .011, 5, .6), s.noise(spot, .16, 5, .62)
        grit = s.noise(spot, .9, 4, .6)
        growth = s.mix(fine.step(.3, .7), (.020, .036, .010), (.052, .078, .020))
        dry = s.mix(fine.step(.35, .7), (.066, .086, .026), (.115, .125, .046))
        color = s.mix((broad * 1.4 - .4 - hollow * .8 + (z - 150) * .0012).step(.25, .62), growth, dry)
        streak = s.noise(s.scale(spot, (.12, .12, .018)), 1., 6, .66)
        # Greener than a rock in the hand, because blue haze turns a warm brown mauve from the air.
        rock = s.ramp(streak + (grit - .5) * .25, ((.28, (.030, .031, .019)), (.52, (.077, .077, .045)), (.75, (.138, .138, .084))))
        bare = (steep + (fine - .5) * .7 + (broad - .5) * .5).step(1.30, 1.75)
        color = s.mix(bare, color, rock)
        plan = bpy.data.images.new("Resort plan", self.plan.shape[1], self.plan.shape[0], float_buffer=True, is_data=True)
        buffer = np.ones((*self.plan.shape[:2], 4), np.float32)
        buffer[:, :, :3] = self.plan
        plan.pixels.foreach_set(buffer.ravel())
        plan.pack()
        x, y, _ = s.xyz(spot)
        u, v = (x - PLAN[0]) / (PLAN[2] - PLAN[0]), (y - PLAN[1]) / (PLAN[3] - PLAN[1])
        node = s.node("ShaderNodeTexImage", image=plan, extension="CLIP", interpolation="Linear")
        s.plug(s.vector(u, v), node.inputs["Vector"])
        road, lawn, trodden = s.xyz(node.outputs["Color"])
        color = s.mix(lawn * .85, color, s.mix(fine.step(.3, .7), (.052, .088, .020), (.092, .130, .036)))
        sand = s.mix(grit * .6 + broad * .4, (.56, .47, .34), (.70, .61, .47))
        # Wet sand darkens within half a metre of the sea's level.
        sand = s.mix(z.step(.75, .12), sand, (.36, .29, .20))
        beach = ((z + (fine - .5) * 1.6).step(3.1, 2.1) * steep.step(.5, .25)).max(trodden)
        color = s.mix(beach, color, sand)
        color = s.mix(road, color, s.mix(grit, (.34, .30, .24), (.50, .45, .37)))
        lumps = s.noise(spot, .32, 6, .65) * 1.6 + fine * 1.4
        normal = s.bump(lumps * (1. - beach * .9) * (1. - road), 1.0)
        return s.finish(s.principled(base_color=color, roughness=.92, normal=normal, specular_ior_level=.25))

    def _floor(self) -> Any:
        """Colour of the lagoon bed: white sand, dark coral heads, weed on the flats."""
        depth = -self.table
        rise = _box(depth, 5) - depth
        coral = _soft(rise + .25 * (depth < 1.6) * (depth > .2), .30, .95) * (depth > .3)
        x, y = np.meshgrid(np.linspace(0, 1, depth.shape[1]), np.linspace(0, 1, depth.shape[0]))
        weed = _soft(flora.fractal(x * 60, y * 60, 4, 6), .08, .40) * _soft(depth, .7, 1.6) * (1 - _soft(depth, 4, 7))
        patch = flora.fractal(x * 160, y * 160, 3, 9)
        crest = _soft(depth, 3.2, 1.0) * _soft(_box(depth, 12), 1.2, 3.5)
        dark = np.clip(np.maximum(coral, crest * .7) * (.75 + .5 * patch), 0, 1)
        sand, head, grass = (np.array(c) for c in ((.55, .49, .37), (.105, .092, .048), (.105, .130, .062)))
        tint = sand * (1 + .10 * patch)[..., None]
        tint = tint + (grass - tint) * (.65 * weed)[..., None]
        tint = (tint + (head - tint) * dark[..., None]).astype(np.float32)

        def read(px: Array, py: Array) -> Array:
            return np.stack([_read(tint[..., k], px, py, self.box) for k in range(3)], 1)

        return read

    # Plants and houses --------------------------------------------------------------------------------

    def _planned(self, x: Array, y: Array) -> Array:
        inside = (x > PLAN[0]) & (x < PLAN[2]) & (y > PLAN[1]) & (y < PLAN[3])
        i = np.clip(((x - PLAN[0]) / PLAN_CELL).astype(int), 0, self.plan.shape[1] - 1)
        j = np.clip(((y - PLAN[1]) / PLAN_CELL).astype(int), 0, self.plan.shape[0] - 1)
        return self.plan[j, i] * inside[:, None]

    def _spots(self, count: int, box: tuple[float, float, float, float]) -> tuple[Array, Array, Array, Array]:
        x, y = self.rng.uniform(box[0], box[2], count), self.rng.uniform(box[1], box[3], count)
        return x, y, self.height(x, y), _read(self.slope, x, y, self.box)

    def _forest(self, amount: float) -> None:
        garden = flora.Garden(seed=5, wind=5., heading=radians(125))
        garden.ground_at = self.height
        area = (-1450., -800., 1700., 950.)
        x, y, z, slope = self._spots(int(105_000 * amount), area)
        plan = self._planned(x, y)
        inland = y - np.interp(x, *self._shore)
        plain = _soft(inland, 330, 210) * ((x > -900) & (x < 700))
        open_ground = flora.fractal(x / 140, y / 140, 4, 3)
        chance = (1 - _soft(slope, 1.3, 1.85)) * _soft(z, 2.4, 3.6) * (1 - .55 * plain) * (1 - .75 * _soft(open_ground + (z - 230) / 400, .38, .8))
        chance *= (plan[:, 0] < .05) * (plan[:, 1] < .15) * (plan[:, 2] < .4)
        keep = self.rng.random(len(x)) < chance
        size = np.where(z > 200, .62, .82)[keep] * self.rng.uniform(.75, 1.2, keep.sum())
        self._plant("forest", flora.aerial_trees(8), x[keep], y[keep], z[keep] - .4, size)
        # Undergrowth hides the ground between the crowns.
        x, y, z, slope = self._spots(int(60_000 * amount), area)
        plan = self._planned(x, y)
        keep = (z > 2.6) & (slope < 1.7) & (plan[:, 0] < .02) & (plan[:, 1] < .3) & (plan[:, 2] < .6)
        self._plant("undergrowth", flora.aerial_trees(4, 3), x[keep], y[keep], z[keep] - 1.6, self.rng.uniform(.22, .42, keep.sum()))
        x, y, z, slope = self._spots(26_000, (-900, -700, 700, -260))
        plan = self._planned(x, y)
        inland = y - np.interp(x, *self._shore)
        clump = flora.fractal(x / 26, y / 26, 3, 8)
        chance = _soft(inland, 21, 34) * (1 - .75 * _soft(inland, 60, 200)) * np.clip(.40 + 1.1 * clump, .03, 1)
        chance *= (plan[:, 0] < .1) * np.where(plan[:, 1] > .5, .30, 1)
        for _, px, py, _, _, _ in self.plots:
            chance *= np.hypot(x - px, y - py) > 14
        keep = (self.rng.random(len(x)) < chance) & (z > 1.6)
        self._plant("palms", flora.aerial_palms(4), x[keep], y[keep], z[keep] - .3, self.rng.uniform(.8, 1.2, keep.sum()))

    def _plant(self, name: str, meshes: Iterable[bpy.types.Mesh], x: Array, y: Array, z: Array, size: Array) -> None:
        """Instances turned at random about the vertical. The flora kit's node group reads the attributes."""
        meshes = list(meshes)
        count = len(x)
        mesh = bpy.data.meshes.new(name)
        mesh.vertices.add(count)
        mesh.vertices.foreach_set("co", np.stack((x, y, z), 1).astype(np.float32).ravel())
        turn = np.zeros((count, 3))
        turn[:, 2] = self.rng.uniform(0, 2 * pi, count)
        lean = self.rng.normal(0, .035, (count, 3)) * (1, 1, 0)
        flora._set(mesh, "kind", self.rng.integers(0, len(meshes), count).astype(float), "INT")
        flora._set(mesh, "turn", turn)
        flora._set(mesh, "lean", lean)
        flora._set(mesh, "size", size[:, None] * self.rng.uniform(.88, 1.12, (count, 3)))
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        copies = obj.modifiers.new("Copies", "NODES")
        copies.node_group = flora._instancer(meshes, name)
        print(f"{name}: {count}")

    def _buildings(self) -> None:
        made: dict[tuple, Any] = {}
        for index, (kind, x, y, turn, wall, accent) in enumerate(self.plots):
            key = (kind, wall, accent)
            if key not in made:
                made[key] = (buildings.bungalow(seed=index, roof="thatch", near=False) if kind == "bungalow"
                             else buildings.aerial(kind, seed=index + 1, wall=wall, accent=accent))
            place(made[key], (x, y - (0 if kind != "bungalow" else 1), float(self.height(x, y)) + .05), turn)
        jetty = _jetty(46, 2.6)
        x = -96.
        place(jetty, (x, self.shore(x) + 5, 1.35), pi)

    def _moor(self) -> None:
        """Boats at anchor in the lagoon, two dinghies drawn up on the sand, and the ferry off the pier."""
        self.fleet = [(boats.ferry(), 26., -842., radians(172))]
        launches = [boats.launch(), boats.launch((.60, .16, .07), (.70, .68, .60)), boats.launch((.10, .24, .30), (.68, .66, .58))]
        small = [boats.dinghy(), boats.dinghy((.12, .32, .36)), boats.dinghy((.66, .40, .10))]
        for k, (x, off) in enumerate(((-128, 58), (-62, 74), (-186, 88), (148, 69), (262, 96), (-318, 82), (334, 61), (58, 104), (-470, 74))):
            made = launches[k % 3]
            self.fleet.append((made if k < 3 else made.twin(), x, self.shore(x) - off, radians(112) + float(self.rng.normal(0, .16))))
        for k, (x, off) in enumerate(((-110, 41), (-74, 45), (176, 48), (-212, 52), (-345, 47), (302, 44))):
            made = small[k % 3]
            self.fleet.append((made if k < 3 else made.twin(), x, self.shore(x) - off, radians(118) + float(self.rng.normal(0, .3))))
        for x, turn in ((-122., 1.2), (-126.5, 1.45), (204., 1.9)):
            y = self.shore(x) + 7.5
            rise = float(self.height(x, y + 1.5) - self.height(x, y - 1.5)) / 3
            small[int(-x) % 3].twin().ride(x, y, turn, float(self.height(x, y)) + .15, rise, .13)

    def pose(self, seconds: float) -> None:
        self.water.pose(seconds)
        for k, (boat, x, y, heading) in enumerate(self.fleet):
            # A hull averages the waves along its length and yaws slowly on its anchor.
            calm = min(1., 5 / boat.length)
            height, normal = self.water.surface(x, y, seconds)
            ahead, side = Vector((cos(heading), sin(heading), 0)), Vector((-sin(heading), cos(heading), 0))
            swing = .03 * sin(.21 * seconds + 2.1 * k)
            boat.ride(x, y, heading + swing, calm * height, -calm * normal.dot(ahead), calm * normal.dot(side))
