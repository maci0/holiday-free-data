"""Bake wind-rippled sand and weathered volcanic rock in the island camera."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils.noise import noise

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import Model, ROOT, material, render_frame, save_webp, setup


def dune(x, y):
    swell = noise((x * 0.18, y * 0.18, 5))
    crest = x * 2.48 + y * 0.72 + 2.4 * swell + sin(0.7 * x)
    return 0.28 * swell + (0.125 + 0.085 * sin(x * 0.4 + y)) * (
        sin(crest) + 0.21 * sin(2 * crest)
    )


def crag(x, y):
    ridge = 0.29 * x + 0.13 * y + noise((x * 0.3, y * 0.24, 1))
    return 0.46 * abs(sin(3 * ridge)) + sum(
        noise((x * scale, y * scale, 3)) * weight
        for scale, weight in ((0.18, 0.82), (0.54, 0.38), (1.42, 0.14), (3, 0.045))
    )


def shell(model, x, y, z, angle, size):
    # Radiating folds and a scalloped lip on a half-buried cockle shell.
    mesh = model.mesh("nacre")
    last = []
    for i in range(25):
        t = (i + 1) / 25
        row = []
        for j in range(97):
            a = j / 48 - 1
            rib = 0.5 + 0.5 * cos(12 * pi * a)
            r = t * size * (1 + 0.032 * rib)
            h = sin(2.7 * t) * (0.37 - 0.24 * a * a + 0.053 * rib)
            v = mesh.verts.new(
                (x + r * cos(angle + a), y + r * sin(angle + a), z + size * h)
            )
            if last and row:
                mesh.faces.new((last[j - 1], row[-1], v, last[j])).smooth = True
            row.append(v)
        last = row


def render(rock, path, width=4096):
    setup(20)
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.camera.data.ortho_scale = 56
    scene.camera.data.shift_y = 0
    scene.render.resolution_x, scene.render.resolution_y = width, width // 2
    getattr(scene, "cycles").max_bounces = 2
    material("strand", "#edcb8b", vary=0.23, rough=0.78, grain=11)
    material("nacre", "#fff1ce", vary=0.17, rough=0.33, grain=5)
    material("basalt", "#796d56", vary=0.46, rough=0.84, grain=2.1, bands=0.28)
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
        model.loft(
            rng.choice(stones),
            [
                [
                    (x + u * s, y + v * s, z + radius * h + tilt * u + 0.13 * v)
                    for u, v in outline
                ]
                for s, h in (
                    (0.77, -1.04),
                    (1, 0.04),
                    (0.91, 0.31),
                    (0.59, 0.49),
                    (0.3, 0.53),
                )
            ],
            smooth=False,
        )
    model.finish({})
    render_frame(path)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        sand, stone = (Path(folder) / f"{name}.png" for name in ("beach", "rock"))
        render(False, sand)
        render(True, stone)
        save_webp(ROOT / "art/coast.webp", str(sand), str(stone), "+append")
