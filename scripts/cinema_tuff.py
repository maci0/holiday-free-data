"""Monumental heads carved from volcanic tuff, weathered by rain, salt and lichen.

    head = monolith(0, 6.5, at=(-2.7, 2.4, 0), turn=-.9)     # index 0..3 picks the carving, height in metres
    tuff()                                                   # the stone alone, for rubble and paving

The carving is the map model's own sculpt. Erosion is part of the mesh, so silhouettes break up as well.
"""

from itertools import pairwise
from math import ceil, pi
from typing import Any

import bpy
import cinema_interiors as kit
import numpy as np
from stone_profiles import sculpt_moai

Field = np.ndarray


def noise3(points: Field, scale: float, seed: int = 0) -> Field:
    """Gradient noise in -1..1 at `scale` cycles per metre."""
    p = points * scale + 37.7 * seed + 1000.
    cell = np.floor(p).astype(np.int64)
    f = p - cell
    w = f * f * f * (f * (f * 6 - 15) + 10)
    total = np.zeros(points.shape[:-1])
    for corner in range(8):
        offset = np.array([corner & 1, corner >> 1 & 1, corner >> 2 & 1])
        i = cell + offset
        h = (i[..., 0] * 374761393 + i[..., 1] * 668265263 + i[..., 2] * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
        h = (h ^ h >> 13) * 1274126177 & 0xFFFFFFFF
        h = h ^ h >> 16
        gradient = np.stack([(h >> s & 0xFF) / 127.5 - 1 for s in (0, 8, 16)], -1)
        weight = np.prod(np.where(offset, w, 1 - w), axis=-1)
        total += weight * np.sum(gradient * (f - offset), axis=-1)
    return total * 1.4


def fbm(points: Field, scale: float, octaves: int = 5, seed: int = 0, gain: float = .5) -> Field:
    total, size = np.zeros(points.shape[:-1]), 1.
    for k in range(octaves):
        total += size * noise3(points, scale * 2 ** k, seed + k)
        size *= gain
    return total


def _smooth(values: Field, times: int) -> Field:
    """Blur a field over the rings: closed around the figure, open up its height."""
    for _ in range(times):
        around = (np.roll(values, 1, 1) + np.roll(values, -1, 1) + 2 * values) / 4
        padded = np.concatenate([around[:1], around, around[-1:]])
        values = (padded[:-2] + padded[2:] + 2 * around) / 4
    return values


def _normals(grid: Field) -> Field:
    along = np.gradient(grid, axis=0)
    around = np.roll(grid, -1, 1) - np.roll(grid, 1, 1)
    normal = np.cross(around, along)
    return normal / np.maximum(1e-9, np.linalg.norm(normal, axis=-1, keepdims=True))


def tuff(name: str = "Weathered tuff") -> Any:
    """Lapilli tuff in object space: grey-brown ash with dark clasts, bedding, rain streaks and lichen."""
    if found := bpy.data.materials.get(name):
        return found
    s = kit.Shader(name)
    place = s.add("TexCoord", out="Object")

    def boxed(image: str, tile: float) -> Any:
        node = s.picture(kit._image(image), s.add("Mapping", Vector=place, Scale=(1 / tile,) * 3)).node
        node.projection, node.projection_blend = "BOX", .35
        return node.outputs[0]

    coarse, fine = boxed("rock_boulder_dry_color", 2.6), boxed("worn_rock_natural_01_color", 1.1)
    broad = s.noise(.55, 7., place, .62)
    ash = s.mix(s.span(broad, .35, .68), s.mix(1., coarse, (.62, .60, .56), "MULTIPLY"), s.mix(1., fine, (.72, .72, .70), "MULTIPLY"))
    # Clasts: dark scoria pebbles set in the ash, many of them fallen out as pits.
    clasts = s.add("TexVoronoi", out="Distance", Vector=place, Scale=13., Randomness=1.)
    pick = s.add("SeparateColor", out="Red", Color=s.add("TexVoronoi", out="Color", Vector=place, Scale=13., Randomness=1.))
    clast = s.math("MULTIPLY", s.span(clasts, .30, .17), s.math("GREATER_THAN", pick, .62))
    pit = s.math("MULTIPLY", s.span(clasts, .40, .10), s.math("LESS_THAN", pick, .22))
    ash = s.mix(s.math("MULTIPLY", clast, .55), ash, (.075, .062, .052))
    # Water runs down from every ledge and leaves dark algae.
    xyz = s.add("SeparateXYZ", Vector=place).node.outputs
    runs = s.noise(1., 6., s.add("CombineXYZ", X=s.math("MULTIPLY", xyz[0], 3.4), Y=s.math("MULTIPLY", xyz[1], 3.4), Z=s.math("MULTIPLY", xyz[2], .22)), .6)
    streak = s.math("MULTIPLY", s.span(runs, .50, .72), .62)
    ash = s.mix(streak, ash, s.mix(1., ash, (.30, .29, .27), "MULTIPLY"))
    hollow = s.add("Attribute", out="Fac", use={"attribute_name": "hollow"})
    ash = s.mix(s.span(hollow, .05, .8, 0., .72), ash, s.mix(1., ash, (.34, .30, .25), "MULTIPLY"))
    ash = s.mix(s.span(hollow, -.05, -.7, 0., .35), ash, s.mix(1., ash, (1.35, 1.32, 1.24), "MULTIPLY"))
    # Lichen likes the weather side and the tops: pale crusts and a few ochre rosettes.
    up = s.add("SeparateXYZ", out="Z", Vector=s.add("NewGeometry", out="Normal"))
    crust = s.math("ADD", s.noise(2.6, 8., place, .7), s.math("MULTIPLY", up, .10))
    ragged = s.span(crust, .585, .625)
    ash = s.mix(s.math("MULTIPLY", ragged, .78), ash, s.mix(s.noise(23., 5., place), (.33, .34, .27), (.52, .52, .44)))
    ochre = s.span(s.noise(5.2, 6., place, .68), .665, .69)
    ash = s.mix(s.math("MULTIPLY", ochre, .7), ash, (.42, .215, .035))
    # Splash and soil at the foot.
    foot = s.math("ADD", xyz[2], s.math("MULTIPLY", s.noise(2.1, 5., place), .5))
    ash = s.mix(s.span(foot, .75, .20, 0., .55), ash, (.115, .085, .055))
    grey = s.add("RGBToBW", Color=coarse)
    height = s.math("ADD", s.math("MULTIPLY", grey, .9), s.math("MULTIPLY", s.noise(19., 9., place, .66), .8))
    height = s.math("SUBTRACT", s.math("ADD", height, s.math("MULTIPLY", clast, .35)), s.math("MULTIPLY", pit, 1.1))
    height = s.math("ADD", height, s.math("MULTIPLY", ragged, .10))
    return s.shade(Base_Color=ash, Roughness=s.span(broad, .3, .7, .82, .96), Specular_IOR_Level=.3,
                   Normal=s.add("Bump", Strength=.9, Distance=.022, Height=height))


def monolith(index: int, height: float, *, at: kit.Point = (0, 0, 0), turn: float = 0., detail: int = 2, sink: float = .25) -> Any:
    """One figure, `height` metres tall above the ground. `detail` 1 is for figures beyond 40 m, 3 for close-ups."""
    rings = np.array(sculpt_moai(index % 4))
    scale = (height + sink) / 14.23
    grid = rings * scale
    if detail > 1:
        # Linear refinement is enough: erosion adds the shape between the sculpt's points.
        for _ in range(ceil(detail / 2)):
            middle = (grid + np.roll(grid, -1, 1)) / 2
            grid = np.stack([grid, middle], 2).reshape(grid.shape[0], -1, 3)
            between = (grid[:-1] + grid[1:]) / 2
            grid = np.concatenate([np.stack([grid[:-1], between], 1).reshape(-1, *grid.shape[1:]), grid[-1:]])
    else:
        grid = grid[::2, ::2]
    normal = _normals(grid)
    where = grid + index * 11.3
    reach = min(1., height / 5.)
    # Slabs have spalled off along the bedding, which dips a few degrees.
    level = where[..., 2] + .10 * where[..., 0] - .06 * where[..., 1]
    bed = noise3(np.stack([np.zeros_like(level), np.full_like(level, .5), level], -1), 2.3, 5 + index)
    bed += .5 * noise3(np.stack([np.zeros_like(level), np.full_like(level, .5), level], -1), 6.1, 9 + index)
    patch = np.clip(fbm(where, .55, 4, 20 + index) * 2.2, 0, 1)
    wear = .034 * fbm(where, .8, 5, index) + .022 * bed * (.4 + patch) - .045 * patch * np.clip(fbm(where, 2.1, 4, 31), -.2, 1)
    wear += .013 * fbm(where, 5.5, 4, 40 + index, .6)
    # Two or three long fractures.
    seam = np.abs(noise3(where * (1, 1, .55), .36, 60 + index))
    wear -= .050 * np.exp(-(seam / .010) ** 2) * np.clip(noise3(where, .5, 71) + .35, 0, 1)
    fade = np.linspace(0, 1, grid.shape[0])[:, None]
    grid = grid + normal * (wear * reach * np.clip((1 - fade) * 60, .15, 1))[..., None]
    offset = np.sum((grid - np.stack([_smooth(grid[..., k], 14) for k in range(3)], -1)) * _normals(grid), -1)
    hollow = np.clip(-offset / (.020 * reach), -1, 1)
    grid[..., 2] -= sink
    rows, columns = grid.shape[:2]
    index_ = np.arange(rows * columns).reshape(rows, columns)
    a, b = index_[:-1], index_[1:]
    faces = np.stack([a, np.roll(a, -1, 1), np.roll(b, -1, 1), b], -1).reshape(-1, 4)
    mesh: Any = bpy.data.meshes.new(f"Carved figure {index}")
    mesh.vertices.add(rows * columns + 1)
    top = np.mean(grid[-1], axis=0) + (0, 0, .035 * reach)
    mesh.vertices.foreach_set("co", np.concatenate([grid.reshape(-1, 3), top[None]]).astype(np.float32).ravel())
    lid = np.stack([index_[-1], np.roll(index_[-1], -1), np.full(columns, rows * columns)], -1)
    loops = np.concatenate([faces.ravel(), lid.ravel()])
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set("vertex_index", loops.astype(np.int32))
    mesh.polygons.add(len(faces) + len(lid))
    starts = np.concatenate([np.arange(len(faces)) * 4, len(faces) * 4 + np.arange(len(lid)) * 3])
    mesh.polygons.foreach_set("loop_start", starts.astype(np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(starts), bool))
    mask = mesh.attributes.new("hollow", "FLOAT", "POINT")
    mask.data.foreach_set("value", np.concatenate([_smooth(hollow, 1).ravel(), [0.]]).astype(np.float32))
    mesh.materials.append(tuff())
    mesh.update(calc_edges=True)
    mesh.validate()
    obj: Any = bpy.data.objects.new(mesh.name, mesh)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(obj)
    obj.location = at
    # The sculpt looks along +X.
    obj.rotation_euler.z = turn
    return obj


def rope(points: list[kit.Point], radius: float = .012, *, parent: Any = None) -> Any:
    """Three-strand manila along `points`."""
    from mathutils import Vector

    path = [Vector(p) for p in points]
    fine = []
    for a, b in pairwise(path):
        steps = max(2, ceil((b - a).length / (radius * 1.4)))
        fine += [a.lerp(b, i / steps) for i in range(steps)]
    fine.append(path[-1])
    build = kit.Build()
    fibre = kit.scanned("rough_linen", "Manila rope", dye=(.42, .30, .16), rough=(.6, 1.), relief=1., scale=.25)
    for strand in range(3):
        line, length = [], 0.
        for i, p in enumerate(fine):
            ahead = (fine[min(i + 1, len(fine) - 1)] - fine[max(0, i - 1)]).normalized()
            side = ahead.cross(Vector((0, 0, 1))).normalized()
            up = side.cross(ahead)
            length += (p - fine[i - 1]).length if i else 0.
            a = length / (radius * 6.5) * 2 * pi / 3 * 1.5 + strand * 2 * pi / 3
            line.append((p + (side * np.cos(a) + up * np.sin(a)) * radius * .52)[:])
        build.tube(line, radius * .60, fibre, sides=7)
    return build.done("Manila rope", parent)
