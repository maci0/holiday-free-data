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
        sky += np.exp(-.38 * toward(x, y, 1.)) / 5
    return toward(sun.x, sun.y, max(sun.z, .12)), sky


def _shape(size: tuple[float, float, float], voxel: float, seed: int, ragged: float, body: float = 1.,
           lean: tuple[float, float] = (0, 0), patchy: float = 0.,
           shaft: tuple[Vector, Vector, float] | None = None) -> Array:
    """Density 0..1 of a heap of rounded towers on a flat base. body widens the towers until they merge.

    lean is how far they drift sideways per metre of height. patchy 0..1 thins the inside in drifts of ten to twenty
    metres and eats into the edge, as wind does to a cloud that is dissolving. shaft is a point, a direction and a
    radius: there the cloud is loose shreds, and along that line it has holes through which sunlight falls in shafts.
    """
    rng = np.random.default_rng((seed, 41))
    shape = (int(size[0] / voxel) // 2 * 2, int(size[1] / voxel) // 2 * 2, int(size[2] / voxel) // 2 * 2)
    x, y, z = np.meshgrid(*((np.arange(n) + .5) * voxel for n in shape), indexing="ij", sparse=True)
    x, y = x - size[0] / 2, y - size[1] / 2
    half = np.array((size[0] * .36, size[1] * .36, size[2] * .72))
    puffs: list[tuple[Array, float]] = []
    count = 9
    for i in range(count):
        a, r = i * 2.39996 + rng.uniform(-.4, .4), ((i + .3) / count) ** .5
        tall = (1 - .75 * r * r) * rng.uniform(.65, 1.05)
        radius = min(half[0], half[1]) * rng.uniform(.46, .64) * (1 - .35 * r) * body
        foot = np.array((np.cos(a) * r * half[0], np.sin(a) * r * half[1], 0))
        # A tower is a column of balls that narrows with height.
        for level in np.arange(radius * .55, max(radius, tall * half[2]), radius * .75):
            offset = np.array((*(rng.normal(0, .14 * radius, 2) + np.array(lean) * (level - .3 * size[2])), level))
            puffs.append((foot + offset, radius * (1 - .36 * level / half[2]) * rng.uniform(.85, 1.1)))
    for centre, radius in puffs[:]:
        for _ in range(4):
            out = rng.normal(size=3)
            out[2] = abs(out[2]) * .8
            out /= np.linalg.norm(out)
            puffs.append((centre + out * radius * .85, radius * rng.uniform(.28, .48)))
    # Draw the heap in until every ball, with the noise that swells it, clears the walls of the grid.
    swell = min(size[:2]) * .075 + 8
    spare = min(1., *((size[k] * (1 if k == 2 else .5) - swell) / max(abs(c[k]) + r for c, r in puffs) for k in range(3)))
    puffs = [(c * spare, r * spare) for c, r in puffs]
    big = min(size[:2]) * .22
    field = np.full(shape, -1e3, np.float32)
    for centre, radius in puffs:
        reach = radius + .85 * big  # the noise below may swell a ball by this much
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
    wide = big
    while wide > 2.2 * voxel:
        field += (np.abs(_noise(shape, voxel, wide, rng)) - .62) * wide * .22
        wide /= 2.1
    drift = _noise(shape, voxel, big * 1.4, rng) * 3 + _noise(shape, voxel, 6 * voxel, rng) * 1.5
    field = np.minimum(field, (z - 7 + drift) * .9)
    edge = 3.5 + ragged * 8
    solid = np.clip(field / edge, 0, 1)
    if ragged:
        torn = np.clip(.62 + .5 * _noise(shape, voxel, 11, rng) + .35 * _noise(shape, voxel, 5, rng), 0, 1)
        solid *= torn + (1 - torn) * np.clip(field / edge - .6, 0, 1)
    if patchy:
        wisps = _noise(shape, voxel, 24, rng) + .7 * _noise(shape, voxel, 10, rng) + .45 * _noise(shape, voxel, 4.5, rng)
        drifts = np.clip(.55 + .45 * wisps, 0, 1)
        shallow = np.clip(1.5 - field / (2.2 * edge), .45, 1)     # the rim is torn right through, the core only thinned
        solid *= 1 - patchy * shallow * (1 - drifts * drifts * (3 - 2 * drifts))
    if shaft:
        (cx, cy, cz), (ax, ay, az), radius = shaft
        along = np.maximum((x - cx) * ax + (y - cy) * ay + (z - cz) * az, 0)
        apart = (x - cx - along * ax) ** 2 + (y - cy - along * ay) ** 2 + (z - cz - along * az) ** 2
        shreds = np.clip(.42 + .55 * _noise(shape, voxel, 12, rng) + .35 * _noise(shape, voxel, 5.5, rng), .04, 1)
        # Higher up, holes run straight toward the sun. Loose shreds alone would let the same faint light in everywhere.
        flat = (shape[0], shape[1], 2)
        holes = _noise(flat, voxel, 15, rng)[..., 0] + .5 * _noise(flat, voxel, 6.5, rng)[..., 0]
        slope = max(az, .12) * voxel
        lids = np.stack([_shift(holes, -(h - cz) * ax / slope, -(h - cz) * ay / slope) for h in z.ravel()], 2)
        lids = np.clip(.5 + 1.5 * lids, 0, 1)
        high = np.clip((along - 9) / 14, 0, 1)
        solid *= 1 - np.exp(-(apart / radius**2) ** 2) * (1 - shreds + high * (shreds - lids))
    for axis, line in enumerate((x, y, z)):  # What still reaches the walls thins out over the last metres.
        gap = np.minimum(line - line.min(), line.max() - line) if axis < 2 else line.max() - line
        fade = np.clip((gap - voxel) / (.07 * size[axis]), 0, 1)
        solid *= fade * fade * (3 - 2 * fade)
    return solid.astype(np.float32)


def _glow(depth: Array, open_sky: Array, ahead: float, beam: Color, sky: Color, below: Color) -> Array:
    """Light sent toward the viewer by each cell. ``ahead`` is the cosine between the view and the sun."""
    light = np.zeros_like(depth)
    gain, fade, focus = 1., 1., .62
    for _ in range(4):  # Each order of scattering is weaker, travels further and forgets its direction.
        lobe = (1 - focus**2) * (1 + focus**2 - 2 * focus * ahead) ** -1.5
        light += gain * lobe * np.exp(-fade * depth)
        gain, fade, focus = gain * .58, fade * .46, focus * .5
    rise = np.clip(.35 + .7 * np.linspace(0, 1, depth.shape[2]), 0, 1)[None, None, :, None]
    dome = np.array(below) * (1 - rise) + np.array(sky) * rise
    return (light[..., None] * np.array(beam) + open_sky[..., None] * dome).astype(np.float32)


def _material(haze: Color, bright: float) -> bpy.types.Material:
    s = Shader("Sunlit cumulus")
    density = Val(s, s.attribute("density")["Fac"])
    far = s.node("ShaderNodeObjectInfo").outputs["Alpha"]
    color = s.mix(far, haze, s.tint(s.attribute("glow")["Vector"], bright))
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
          view: tuple[float, float, float] = (0, 1, 0), thickness: float = .12, relief: float = 1., ragged: float = .5,
          body: float = 1., lean: tuple[float, float] = (0, 0), patchy: float = 0.,
          shaft: tuple[tuple[float, float, float], float] | None = None, beam: Color = (.62, .60, .54),
          sky: Color = (.12, .175, .26), below: Color = (.065, .09, .125), haze: Color = (.44, .54, .66),
          solid: bool = True) -> bpy.types.Object:
    """Bake one cumulus. thickness is extinction per metre, relief deepens its shading and ragged 0..1 tears the edge.

    view is the direction the camera looks in, which decides how much light comes toward it. beam, sky and below
    are the light of the sun, the dome and the sea as radiance on white. lean tilts its towers, in metres sideways per
    metre of height, and patchy tears them, as in _shape. shaft is a point in the cloud and a radius in metres: from there
    toward the sun it is broken up and sunlight falls in. solid clouds shade what flies through them; others are seen by the camera alone,
    which is faster.
    """
    import openvdb

    shape = _shape(size, voxel, seed, ragged, body, lean, patchy, (Vector(shaft[0]), sun.normalized(), shaft[1]) if shaft else None)
    glow = _glow(*_shade(shape * thickness * relief, voxel, sun), Vector(view).normalized().dot(sun), beam, sky, below)
    active = shape > 0
    glow *= _grow(active)[..., None]
    move = openvdb.createLinearTransform([[voxel, 0, 0, 0], [0, voxel, 0, 0], [0, 0, voxel, 0],
                                          [(voxel - size[0]) / 2, (voxel - size[1]) / 2, voxel / 2, 1]])
    fog, light = openvdb.FloatGrid(0.), openvdb.Vec3SGrid((0., 0., 0.))
    fog.copyFromArray((shape * thickness).astype(np.float32))
    light.copyFromArray(glow)
    fog.name, light.name = "density", "glow"
    fog.gridClass = openvdb.GridClass.FOG_VOLUME
    for grid in (fog, light):
        grid.transform = move
    path = _folder() / f"cumulus-{seed}-{len(bpy.data.volumes)}.vdb"
    openvdb.write(str(path), [fog, light])
    data = bpy.data.volumes.new(f"cumulus-{seed}")
    data.filepath = str(path)
    data.materials.append(_material(haze, 1.))
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(obj)
    _quiet(obj, solid)
    cycles = bpy.context.scene.cycles
    cycles.volume_biased = True
    cycles.volume_step_rate, cycles.volume_max_steps = 1.6, 300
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


class Dust:
    """Puffs of fine sand in sunlight. Pose each one with its place, radius in metres and extinction per metre."""

    def __init__(self, count: int, lit: Color = (.50, .41, .30), shaded: Color = (.17, .135, .10)) -> None:
        s = Shader("Sand dust")
        place = s.coord("Object")
        x, y, z = s.xyz(place)
        info = s.node("ShaderNodeObjectInfo")
        apart = s.vector(Val(s, info.outputs["Random"]) * 40, 0, 0)
        shifted = s.node("ShaderNodeVectorMath", operation="ADD")
        s.plug(place, shifted.inputs[0])
        s.plug(apart, shifted.inputs[1])
        lumps = s.noise(shifted.outputs[0], 1.9, detail=4., rough=.62)
        edge = 1 - (x * x + y * y + z * z).sqrt() - (lumps - .30) * .95
        density = edge.step(0, .45) * Val(s, info.outputs["Alpha"])
        gas, dark = s.node("ShaderNodeEmission"), s.node("ShaderNodeVolumeAbsorption")
        s.plug(s.mix((z + (lumps - .5) * 1.4).step(-.55, .60), shaded, lit), gas.inputs["Color"])     # the top shades the underside
        s.plug(density, gas.inputs["Strength"])
        s.plug((0, 0, 0, 1), dark.inputs["Color"])
        s.plug(density, dark.inputs["Density"])
        both = s.node("ShaderNodeAddShader")
        s.plug(gas.outputs[0], both.inputs[0])
        s.plug(dark.outputs[0], both.inputs[1])
        s.plug(both.outputs[0], s.output.inputs["Volume"])
        box = bpy.data.meshes.new("Dust")
        corners = [(a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
        box.from_pydata(corners, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        box.materials.append(s.material)
        self.puffs = [bpy.data.objects.new(f"Dust {k}", box) for k in range(count)]
        for puff in self.puffs:
            bpy.context.scene.collection.objects.link(puff)
            _quiet(puff, True)
        cycles = bpy.context.scene.cycles
        cycles.volume_biased = True
        cycles.volume_step_rate, cycles.volume_max_steps = 1.6, 300

    def pose(self, index: int, at: Vector, radius: float, thickness: float) -> None:
        puff = self.puffs[index]
        shown = thickness > .01
        puff.hide_render = puff.hide_viewport = not shown
        puff.location, puff.scale = at, (max(radius, .01),) * 3
        puff.color = (1, 1, 1, thickness)
