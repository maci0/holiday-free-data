"""Bake wind-rippled sand and weathered volcanic rock in the island camera."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils.noise import noise

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import (
    MATERIALS,
    Model,
    ROOT,
    material,
    render_frame,
    save_webp,
    setup,
    socket,
)


def dune(x: float, y: float) -> float:
    swell = noise((x * 0.18, y * 0.18, 5))
    crest = x * 2.48 + y * 0.72 + 2.4 * swell + sin(0.7 * x)
    return (
        0.018 * sin(3.3 * crest + 8 * swell)
        + 0.009 * sin(5.1 * crest - 15 * swell) * (0.6 + 0.4 * sin(crest))
        + 0.28 * swell
        + (0.125 + 0.085 * sin(x * 0.4 + y)) * (sin(crest) + 0.21 * sin(2 * crest))
    )


def crag(x: float, y: float) -> float:
    ridge = 0.29 * x + 0.13 * y + noise((x * 0.3, y * 0.24, 1))
    return (
        0.19 * abs(noise((x * 3.6, y * 4, 7)))
        + 0.46 * abs(sin(3 * ridge))
        + sum(
            noise((x * scale, y * scale, 3)) * weight
            for scale, weight in ((0.18, 0.82), (0.54, 0.38), (1.42, 0.14), (3, 0.045))
        )
    )


def fissures(name: str) -> None:
    """Cut a fine network of dark cracks through the stone grain."""
    tree = MATERIALS[name].node_tree
    assert tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    coords = next(n for n in tree.nodes if n.type == "TEX_COORD")
    veins = tree.nodes.new("ShaderNodeTexVoronoi")
    assert isinstance(veins, bpy.types.ShaderNodeTexVoronoi)
    assert veins.inputs and veins.outputs
    veins.feature = "DISTANCE_TO_EDGE"
    socket(veins.inputs, "Scale").default_value = 2.1
    tree.links.new(coords.outputs["Object"], veins.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeMapRange")
    socket(ramp.inputs, "From Max").default_value = 0.047
    socket(ramp.inputs, "To Min").default_value = 0.42
    tree.links.new(veins.outputs["Distance"], ramp.inputs["Value"])
    tint = tree.nodes.new("ShaderNodeMixRGB")
    assert isinstance(tint, bpy.types.ShaderNodeMixRGB)
    assert tint.inputs and tint.outputs
    tint.blend_type = "MULTIPLY"
    socket(tint.inputs, "Fac").default_value = 1
    bump = tree.nodes.new("ShaderNodeBump")
    socket(bump.inputs, "Distance").default_value = 0.021
    socket(bump.inputs, "Strength").default_value = 0.59
    for channel, node, key in (
        ("Normal", bump, "Normal"),
        ("Base Color", tint, "Color1"),
    ):
        assert node.inputs
        source = socket(shader.inputs, channel).links[0].from_socket
        assert source
        tree.links.new(source, node.inputs[key])
    tree.links.new(ramp.outputs["Result"], tint.inputs["Color2"])
    tree.links.new(ramp.outputs["Result"], bump.inputs["Height"])
    tree.links.new(tint.outputs["Color"], shader.inputs["Base Color"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])


def shell(model: Model, x: float, y: float, z: float, angle: float, size: float) -> None:
    # Growth ridges cross the radiating ribs and roll under the rim.
    mesh = model.mesh("nacre" if angle < pi else "coral")
    last = []
    for t, lip in [((i + 1) / 32, 0) for i in range(32)] + [(1.016, -.023), (.99, -.056)]:
        row = []
        for j in range(97):
            a = j / 48 - 1
            rib = 0.5 + 0.5 * cos(12 * pi * a)
            r = t * size * (1 + 0.032 * rib + 0.016 * sin(pi * a))
            growth = sin(52 * t + .33 * cos(4 * a) + .37 * rib)
            h = sin(2.7 * t) * (0.37 - 0.24 * a * a + 0.053 * rib) + 0.014 * growth + lip
            v = mesh.verts.new(
                (x + r * cos(angle + a), y + r * sin(angle + a), z + size * h)
            )
            if last and row:
                mesh.faces.new((last[j - 1], row[-1], v, last[j])).smooth = True
            row.append(v)
        last = row


def render(rock: bool, path: Path, width: int = 4096) -> None:
    setup(20)
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.camera.data.ortho_scale = 56
    scene.camera.data.shift_y = 0
    scene.render.resolution_x, scene.render.resolution_y = width, width // 2
    getattr(scene, "cycles").max_bounces = 2
    material("strand", "#edcb8b", vary=0.23, rough=0.78, grain=11)
    material("nacre", "#fff1ce", vary=0.17, rough=0.33, grain=5)
    material("coral", "#ffb17b", vary=0.31, rough=0.31, grain=9)
    if rock:
        for stone, color in (
            ("slate", "#455d68"),
            ("sarsen", "#b7aa92"),
            ("tuff", "#917c60"),
            ("ahu", "#675446"),
            ("basalt", "#635a4d"),
        ):
            material(stone, color, vary=0.54, rough=0.68, grain=7.6, bands=0.18)
            fissures(stone)
    model = Model()
    height = crag if rock else dune
    mesh = model.mesh("basalt" if rock else "strand")
    last = []
    # Align the grid with the camera so all the displaced vertices fall near the frame.
    for i in range(801):
        row = []
        for j in range(801):
            x, y = (j - i) * 0.053, (i + j - 800) * 0.053
            v = mesh.verts.new((x, y, height(x, y)))
            if last and row:
                mesh.faces.new((last[j - 1], row[-1], v, last[j])).smooth = True
            row.append(v)
        last = row

    rng = Random(1996)
    for i in range(4600):
        a, b = rng.uniform(-20, 20), rng.uniform(-20, 20)
        x, y = a + b, a - b
        z = height(x, y)
        if not rock and i < 42:
            shell(model, x, y, z - 0.035, rng.random() * tau, rng.uniform(0.42, 0.86))
            continue
        radius = 0.08 + 1.21 * rng.random() ** 5 if rock else rng.uniform(0.018, 0.088)
        sides = rng.randint(7, 12)
        stones = (
            ("slate", "sarsen", "tuff", "ahu", "basalt")
            if rock
            else ("nacre", "sand", "tuff")
        )
        # Uneven rims and sloping crowns keep the chips from reading as cylinders.
        tilt = 0.52 * sin(i)
        outline = []
        for j in range(sides):
            angle = tau * j / sides + i
            r = radius * rng.uniform(0.78, 1.16)
            outline.append(
                (
                    r * (cos(angle) + tilt * sin(angle)),
                    (0.73 + 0.21 * cos(i)) * r * sin(angle),
                )
            )
        fracture = rock and radius > 0.32
        if fracture:
            # Chamfer the corners and keep opposing faces near a common cleavage plane.
            outline = [
                (0.85 * u + 0.15 * p, 0.85 * v + 0.15 * q)
                for k, (u, v) in enumerate(outline)
                for p, q in (outline[k - 1], outline[(k + 1) % sides])
            ]
        rings = (
            ((0.77, -1.04), (1, 0.04), (0.92, 0.32), (0.81, 0.43), (0.44, 0.49))
            if fracture
            else ((0.77, -1.04), (1, 0.04), (0.97, 0.22), (0.91, 0.31),
                  (0.79, 0.41), (0.59, 0.49), (0.3, 0.53))
        )
        model.loft(
            rng.choice(stones),
            [
                [
                    (
                        x + u * s,
                        y + v * s,
                        z
                        + radius * (h + 0.026 * sin(19 * u + 7 * v + 5 * h))
                        + tilt * u
                        + 0.13 * v
                        + (0.17 * abs(u - 0.6 * v) * (1 - s) if fracture else 0),
                    )
                    for u, v in outline
                ]
                for s, h in rings
            ],
            smooth=rock and not fracture,
        )
    model.finish({})
    render_frame(path)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        sand, stone = (Path(folder) / f"{name}.png" for name in ("beach", "rock"))
        render(False, sand)
        render(True, stone)
        save_webp(ROOT / "art/coast.webp", str(sand), str(stone), "+append")
