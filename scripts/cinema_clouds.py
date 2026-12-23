"""Cumulus clouds an aircraft can fly past or through.

    day = sky("cumulus", azimuth=radians(-38))
    bank = cloud(sun=day.sun, size=(260, 220, 160), seed=3)     # metres, base centre at the origin
    bank.location = (-130, 0, 380)
    far = again(bank, (900, 400, 420), scale=1.4)               # shares the grids

Sunlight is worked out once in numpy: the optical depth toward the sun, spread over several orders of
scattering. Cycles then only integrates emission and absorption along each ray, which stays free of noise at
64 samples. Because the light is baked, a cloud may be moved and scaled but never turned.
"""

from __future__ import annotations

import atexit
import shutil
import tempfile
from pathlib import Path

import bpy
import numpy as np
from cinema_craft import Color, Shader, Val
from mathutils import Vector

Array = np.ndarray
_STORE: list[Path] = []


def _folder() -> Path:
    if not _STORE:
        _STORE.append(Path(tempfile.mkdtemp(prefix="clouds-")))
        atexit.register(shutil.rmtree, _STORE[0], True)
    return _STORE[0]


def _resample(count: int, cells: int, offset: float) -> Array:
    """Cubic B-spline weights that read ``cells`` periodic samples at ``count`` places."""
    at = np.arange(count) / count * cells + offset
    low = np.floor(at).astype(int)
    t = at - low
    weights = np.stack(((1 - t) ** 3, 3 * t**3 - 6 * t**2 + 4, -3 * t**3 + 3 * t**2 + 3 * t + 1, t**3), 1) / 6
    matrix = np.zeros((count, cells), np.float32)
    for k in range(4):
        np.add.at(matrix, (np.arange(count), (low + k - 1) % cells), weights[:, k])
    return matrix


def _noise(shape: tuple[int, int, int], voxel: float, size: float, rng: np.random.Generator) -> Array:
    """Smooth noise with unit deviation whose features are about ``size`` metres."""
    cells = [max(4, round(n * voxel / size)) for n in shape]
    grid = rng.normal(size=cells).astype(np.float32)
    for axis, (n, c) in enumerate(zip(shape, cells, strict=True)):
        grid = np.moveaxis(np.tensordot(_resample(n, c, rng.random()), grid, (1, axis)), 0, axis)
    return grid / grid.std()


def _shift(layer: Array, dx: float, dy: float) -> Array:
    """Read a layer dx, dy cells further along, with empty air outside."""
    i, j = int(np.floor(dx)), int(np.floor(dy))
    u, v = dx - i, dy - j
    pad = max(abs(i), abs(j)) + 2
    wide = np.pad(layer, pad)

    def part(a: int, b: int) -> Array:
        return wide[pad + a:pad + a + layer.shape[0], pad + b:pad + b + layer.shape[1]]

    return ((1 - u) * (1 - v) * part(i, j) + u * (1 - v) * part(i + 1, j)
            + (1 - u) * v * part(i, j + 1) + u * v * part(i + 1, j + 1))


def _shade(density: Array, voxel: float, sun: Vector) -> tuple[Array, Array]:
    """Optical depth toward the sun, and toward the open sky averaged over five directions."""

    def toward(x: float, y: float, z: float) -> Array:
        depth = np.zeros_like(density)
        step = voxel * (x * x + y * y + z * z) ** .5 / z
        for k in range(density.shape[2] - 2, -1, -1):
            above = depth[:, :, k + 1] + .5 * step * density[:, :, k + 1]
            depth[:, :, k] = _shift(above, x / z, y / z) + .5 * step * density[:, :, k]
        return depth

    sky = np.zeros_like(density)
    for x, y in ((0, 0), (.9, 0), (-.9, 0), (0, .9), (0, -.9)):
        sky += np.exp(-.30 * toward(x, y, 1.)) / 5
    return toward(sun.x, sun.y, max(sun.z, .12)), sky


def _shape(size: tuple[float, float, float], voxel: float, seed: int, ragged: float) -> Array:
    """Density 0..1 of a heap of rounded towers on a flat base."""
    rng = np.random.default_rng((seed, 41))
    shape = tuple(int(s / voxel) // 2 * 2 for s in size)
    x, y, z = np.meshgrid(*((np.arange(n) + .5) * voxel for n in shape), indexing="ij", sparse=True)
    x, y = x - size[0] / 2, y - size[1] / 2
    half = np.array((size[0] * .36, size[1] * .36, size[2] * .72))
    puffs: list[tuple[Array, float]] = []
    count = 9
    for i in range(count):
        a, r = i * 2.39996 + rng.uniform(-.4, .4), ((i + .3) / count) ** .5
        tall = (1 - .75 * r * r) * rng.uniform(.65, 1.05)
        radius = min(half[0], half[1]) * rng.uniform(.38, .58) * (1 - .35 * r)
        foot = np.array((np.cos(a) * r * half[0], np.sin(a) * r * half[1], 0))
        # A tower is a column of balls that narrows with height.
        for level in np.arange(radius * .55, max(radius, tall * half[2]), radius * .75):
            lean = np.array((*rng.normal(0, .14 * radius, 2), level))
            puffs.append((foot + lean, radius * (1 - .42 * level / half[2]) * rng.uniform(.85, 1.1)))
    for centre, radius in puffs[:]:
        for _ in range(4):
            out = rng.normal(size=3)
            out[2] = abs(out[2]) * .8
            out /= np.linalg.norm(out)
            puffs.append((centre + out * radius * .85, radius * rng.uniform(.28, .48)))
    field = np.full(shape, -1e3, np.float32)
    for centre, radius in puffs:
        reach = radius + 14
        cut = []
        for axis, n in zip((x, y, z), shape, strict=True):
            line = axis.ravel()
            c = centre[len(cut)]
            cut.append(slice(int(np.searchsorted(line, c - reach)), min(n, int(np.searchsorted(line, c + reach)))))
        a, b, c = cut
        far = np.sqrt((x[a] - centre[0]) ** 2 + (y[:, b] - centre[1]) ** 2 + (z[:, :, c] - centre[2]) ** 2)
        near = field[a, b, c]
        value = radius - far.astype(np.float32)
        # Smooth union over about four metres, so balls do not meet in creases.
        blend = np.clip(.5 + (value - near) / 8, 0, 1)
        field[a, b, c] = near + (value - near) * blend + 4 * blend * (1 - blend)
    # Folded noise pushes round heads outward and leaves sharp creases between them.
    big = min(size[:2]) * .22
    wide = big
    while wide > 2.2 * voxel:
        field += (np.abs(_noise(shape, voxel, wide, rng)) - .75) * wide * .25
        wide /= 2.1
    drift = _noise(shape, voxel, big * 1.4, rng) * 3 + _noise(shape, voxel, 6 * voxel, rng) * 1.5
    field = np.minimum(field, (z - 7 + drift) * .9)
    edge = 5. + ragged * 9
    solid = np.clip(field / edge, 0, 1)
    if ragged:
        torn = np.clip(.62 + .5 * _noise(shape, voxel, 11, rng) + .35 * _noise(shape, voxel, 5, rng), 0, 1)
        solid *= torn + (1 - torn) * np.clip(field / edge - .6, 0, 1)
    for axis in range(3):  # No density may touch the walls of the grid.
        ramp = np.minimum(np.arange(shape[axis]), np.arange(shape[axis])[::-1])
        solid *= np.clip((ramp - 1) / 5, 0, 1).reshape([-1 if k == axis else 1 for k in range(3)])
    return solid.astype(np.float32)


def _material(sun: Vector, beam: Color, sky: Color, below: Color, haze: Color, tall: float) -> bpy.types.Material:
    s = Shader("Sunlit cumulus")
    density = Val(s, s.attribute("density")["Fac"])
    depth, open_sky = Val(s, s.attribute("sun")["Fac"]), Val(s, s.attribute("sky")["Fac"])
    look = s.node("ShaderNodeNewGeometry").outputs["Incoming"]
    dot = s.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    s.plug(look, dot.inputs[0])
    dot.inputs[1].default_value = tuple(sun)
    # Incoming points back at the camera, so looking into the sun gives -1.
    ahead = Val(s, dot.outputs["Value"]) * -1.
    light: Val | float = 0.
    gain, fade, focus = 1., 1., .62
    for _ in range(4):  # Each order of scattering is weaker, travels further and forgets its direction.
        lobe = (1 - focus**2) * (1 + focus**2 - 2 * focus * ahead) ** -1.5
        light = s.math("EXPONENT", depth * -fade) * lobe * gain + light
        gain, fade, focus = gain * .62, fade * .34, focus * .5
    shine = s.tint(beam, light)
    dome = s.mix((s.xyz(s.coord())[2] * (.7 / tall) + .35).clamp(), below, sky)
    glow = s.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    s.plug(dome, glow.inputs[0])
    s.plug(s.vector(open_sky, open_sky, open_sky), glow.inputs[1])
    s.plug(shine, glow.inputs[2])
    far = s.node("ShaderNodeObjectInfo").outputs["Alpha"]
    color = s.mix(far, haze, glow.outputs[0])
    gas, dark = s.node("ShaderNodeEmission"), s.node("ShaderNodeVolumeAbsorption")
    s.plug(color, gas.inputs["Color"])
    s.plug(density, gas.inputs["Strength"])
    s.plug((0, 0, 0), dark.inputs["Color"])
    s.plug(density, dark.inputs["Density"])
    both = s.node("ShaderNodeAddShader")
    s.plug(gas.outputs[0], both.inputs[0])
    s.plug(dark.outputs[0], both.inputs[1])
    s.plug(both.outputs[0], s.output.inputs["Volume"])
    return s.material


def cloud(sun: Vector, size: tuple[float, float, float] = (240., 200., 150.), *, seed: int = 1, voxel: float = 2.2,
          thickness: float = .085, ragged: float = .5, beam: Color = (1.15, .98, .74), sky: Color = (.30, .40, .55),
          below: Color = (.15, .20, .26), haze: Color = (.55, .66, .78), solid: bool = True) -> bpy.types.Object:
    """Bake one cumulus. thickness is extinction per metre and ragged 0..1 tears the edge.

    beam, sky and below are the light of the sun, the dome and the sea as radiance on white. solid clouds
    shade what flies through them; others are seen by the camera alone, which is faster.
    """
    import openvdb

    shape = _shape(size, voxel, seed, ragged)
    depth, dome = _shade(shape * thickness, voxel, sun)
    name = f"cumulus-{seed}"
    grids = []
    for label, values, floor in (("density", shape * thickness, 0.), ("sun", depth, None), ("sky", dome, None)):
        grid = openvdb.FloatGrid(0.)
        active = shape > 0
        grid.copyFromArray(np.where(active if floor is not None else _grow(active), values, 0.).astype(np.float32))
        grid.transform = openvdb.createLinearTransform([[voxel, 0, 0, 0], [0, voxel, 0, 0], [0, 0, voxel, 0],
                                                        [-size[0] / 2 + voxel / 2, -size[1] / 2 + voxel / 2, voxel / 2, 1]])
        grid.name = label
        if floor is not None:
            grid.gridClass = openvdb.GridClass.FOG_VOLUME
        grids.append(grid)
    path = _folder() / f"{name}-{len(bpy.data.volumes)}.vdb"
    openvdb.write(str(path), grids)
    data = bpy.data.volumes.new(name)
    data.filepath = str(path)
    data.materials.append(_material(sun, beam, sky, below, haze, size[2]))
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    _quiet(obj, solid)
    cycles = bpy.context.scene.cycles
    cycles.volume_biased = True
    cycles.volume_step_rate, cycles.volume_max_steps = 1.4, 400
    return obj


def _grow(active: Array) -> Array:
    """Light has to exist one cell past the density, or interpolation darkens the rim."""
    wide = active.copy()
    for axis in range(3):
        for step in (-2, -1, 1, 2):
            wide |= np.roll(active, step, axis)
    return wide


def _quiet(obj: bpy.types.Object, solid: bool) -> None:
    obj.visible_shadow = solid
    obj.visible_diffuse = obj.visible_glossy = obj.visible_transmission = False


def again(source: bpy.types.Object, at: tuple[float, float, float], scale: float = 1., *, veil: float = 0.,
          solid: bool = False) -> bpy.types.Object:
    """Place another copy. veil 0..1 fades it into the horizon haze."""
    obj = bpy.data.objects.new(source.name, source.data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.scale = at, (scale,) * 3
    obj.color = (1, 1, 1, 1 - veil)
    _quiet(obj, solid)
    return obj

