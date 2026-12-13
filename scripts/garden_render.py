"""Render the sports and garden sprites in Blender using the landmark camera."""

import math
import random
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import IDENTITY, PIXEL, ROOT, SCALE, Model, lantern, material, planting, setup, sphere


def umbrella(m: Model, x: float, y: float, fabric: str, base: float = 0) -> None:
    m.frustum("teak", (x, y), base + 0.1, base + 4, 0.14, 0.10, 8)
    m.frustum("ivory", (x, y), base + 4.05, base + 4.5, 0.25, 0.13, 10)
    for i in range(10):
        edge = [
            (x + 2.9 * math.cos(t), y + 2.9 * math.sin(t), base + 3.1)
            for t in (i * math.pi / 5, (i + 1) * math.pi / 5)
        ]
        m.solid(
            fabric if i % 2 else "ivory",
            [(x, y, base + 4.3), *edge, *((u, v, z - 0.46) for u, v, z in edge)],
            [(0, 1, 2), (1, 3, 4, 2)],
        )


def bench(m: Model, x: float, y: float, angle: float) -> None:
    turn = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(angle, 4, "Z")
    for side in (-2, 2):
        m.box("bronze", (side - 0.21, -0.75, 0.1), (side + 0.21, 0.75, 1.35), turn)
        m.box("bronze", (side - 0.16, -0.83, 1), (side + 0.16, -0.59, 2.7), turn)
    for i in range(3):
        m.box("teak", (-2.8, -0.9 + i * 0.65, 1.3), (2.8, -0.36 + i * 0.65, 1.55), turn)
    m.box("teak", (-2.8, -0.93, 1.8), (2.8, -0.67, 2.7), turn)


def pool(m: Model, x: float, y: float, w: float, h: float, lanes: int) -> None:
    m.box("paving", (x - 2, y - 2, 0), (x + w + 2, y + h + 2, 0.19))
    m.box("ivory", (x - 0.75, y - 0.75, 0.17), (x + w + 0.75, y + h + 0.75, 0.44))
    m.box("depth", (x, y, 0.42), (x + w, y + h, 0.47))
    m.box("pool", (x + 0.6, y + 0.6, 0.46), (x + w - 0.6, y + h - 0.6, 0.5))
    for row in range(1, lanes):
        for i in range(int(w) - 1):
            color = "coral" if i < 3 or i > w - 5 else ("ivory" if i % 2 else "aqua")
            m.frustum(color, (x + 0.9 + i, y + h * row / lanes), 0.5, 0.78, 0.35, 0.28, 8)
    for i in range(lanes):
        at = y + (i + 0.5) * h / lanes
        m.box("ivory", (x - 1.25, at - 0.72, 0.3), (x + 0.18, at + 0.72, 1.15))
        m.box("blue", (x - 1.25, at - 0.72, 1.15), (x + 0.18, at + 0.72, 1.32))
    for offset in (2, 3.6):
        m.beam("ivory", (x + w - offset, y + h - 1, 0.4), (x + w - offset, y + h - 0.85, 2.2), 0.24)
        m.beam("ivory", (x + w - offset, y + h - 0.85, 2.2), (x + w - offset, y + h + 0.8, 1.3), 0.24)


def tennis(m: Model, x: float, y: float, w: float, h: float, surface: str) -> None:
    m.box("path", (x - 1, y - 1, 0), (x + w + 1, y + h + 1, 0.14))
    m.box(surface, (x, y, 0.1), (x + w, y + h, 0.25))
    center = y + h / 2
    for j in (y + 1.8, y + h * 0.29, y + h * 0.71, y + h - 1.8):
        m.box("ivory", (x + 1.5, j - 0.21, 0.25), (x + w - 1.5, j + 0.21, 0.29))
    for j in (x + 1.5, x + w - 1.5):
        m.box("ivory", (j - 0.21, y + 1.6, 0.26), (j + 0.21, y + h - 1.6, 0.3))
    m.box("ivory", (x + w / 2 - 0.2, y + h * 0.29, 0.25), (x + w / 2 + 0.2, y + h * 0.71, 0.29))
    for j in (x + 0.3, x + w - 0.3):
        m.frustum("bronze", (j, center), 0.2, 2.9, 0.24, 0.2, 8)
    for i in range(1, int(w)):
        m.beam("bronze", (x + i, center, 0.38), (x + i, center, 2.4), 0.1)
    for z in (0.55, 1.2, 1.85, 2.42):
        m.beam(
            "ivory" if z > 2 else "bronze",
            (x + 0.3, center, z),
            (x + w - 0.3, center, z),
            0.32 if z > 2 else 0.12,
        )


def pavilion(m: Model) -> None:
    m.box("paving", (-12, -12, 0), (12, 12, 0.48))
    for x in (-9, 0, 9):
        for y in (-9, 9):
            m.box("ivory", (x - 0.5, y - 0.5, 0.46), (x + 0.5, y + 0.5, 6.5))
            m.box("teak", (x - 0.8, y - 0.8, 0.43), (x + 0.8, y + 0.8, 1.6))
    m.box("teak", (-11, -11, 6.2), (11, 11, 6.9))
    m.taper("tile", (-11.6, -11.6, 6.9), (11.6, 11.6, 10.6), (0.45, 0.45))
    m.box("ivory", (-4.5, -4.5, 10.6), (4.5, 4.5, 12.3))
    m.taper("blue", (-5.5, -5.5, 12.3), (5.5, 5.5, 15.2), (0.06, 0.06))
    m.frustum("gold", (0, 0), 15.1, 16.7, 0.36, 0.1, 8)
    for side in (-1, 1):
        m.beam("coping", (side * 11.6, 11.6, 7), (side * 5.2, 5.2, 10.7), 0.52)
        m.beam("coping", (11.6, side * 11.6, 7), (5.2, side * 5.2, 10.7), 0.52)
        bench(m, side * 5, 5, math.pi)


def sports(m: Model, kind: int) -> None:
    if kind == 9:
        pavilion(m)
    elif kind == 64:
        pool(m, -25, -25, 20, 43, 4)
        pool(m, 8, 6, 15, 17, 2)
        for y in (-22, -11, 0):
            umbrella(m, 13, y, "coral")
            for dy in (-2.1, 2.1):
                m.box("ivory", (16, y + dy - 1, 0.2), (24, y + dy + 1, 1))
                m.box("aqua", (19, y + dy - 1, 1), (21, y + dy + 1, 1.12))
        for y in range(-23, 25, 8):
            planting(m, 1, y, 1.9, 0)
    elif kind == 65:
        tennis(m, -24, -27, 17, 54, "blue")
        tennis(m, 7, -27, 17, 54, "clay")
        for y in (-21, -8, 8, 21):
            bench(m, 0, y, math.pi / 2)
        for x in (-27, 27):
            for y in (-24, 24):
                lantern(m, x, y, 0)
    elif kind == 7:
        pool(m, -10, -11, 16, 22, 3)
        umbrella(m, 10, -6, "coral")
        bench(m, 11, 5, math.pi / 2)
    else:
        tennis(m, -10, -13, 20, 26, "clay" if kind == 6 else "sand")
        bench(m, 13, 0, math.pi / 2)
        if kind == 58:
            umbrella(m, -12, -7, "blue")
    rim = 29 if kind >= 64 else 13
    for x in (-rim, rim):
        for y in range(-rim, rim + 1, 4 if rim == 13 else 6):
            if abs(y) >= rim - 4:
                planting(m, x, y, 1.75, 0)


def cluster(m: Model, mat: str, center, axes, part: str) -> None:
    bm = m.mesh(mat, part)
    verts = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)["verts"]
    m._place(bm, verts, Matrix.Translation(center) @ Matrix.Diagonal((*axes, 1)), True)


def garden(m: Model, flowers: bool) -> None:
    rng = random.Random(79 if flowers else 80)
    for side in (-1, 1):
        c = 41 * side
        m.box("paving", (-43, c - 2, 0), (43, c + 2, 0.15))
        m.box("paving", (c - 2, -43, 0), (c + 2, 43, 0.17))
        for i in (-30, -14, 16, 30):
            bench(m, c, i, side * math.pi / 2)
        for i in (-32, 0, 32):
            lantern(m, i, c, 0.15)
        for i in range(-42, 43, 6):
            if abs(i) > 4:
                for x, y in ((45 * side, i), (i, 45 * side)):
                    planting(m, x, y, rng.uniform(1.4, 2.3), 0)
    if flowers:
        m.box("paving", (-48, -3, 0), (48, 3, 0.22))
        m.box("paving", (-3, -48, 0), (3, 48, 0.24))
        for x, y, bloom in (
            (-21, -21, "pink"),
            (-21, 21, "goldpetal"),
            (21, -21, "goldpetal"),
            (21, 21, "pink"),
        ):
            for z, r, mat in ((0.22, 16, "coping"), (1.55, 15.3, "hedge"), (1.65, 13.7, "leaf")):
                m.box(mat, (x - r, y - r, 0), (x + r, y + r, z))
            for k in range(8):
                t = math.tau * k / 8
                for n in range(15):
                    a = t + rng.uniform(-0.28, 0.28)
                    r = rng.uniform(3, 12) * (1.14 if k % 2 else 1.0)
                    point = (x + r * math.cos(a), y + r * math.sin(a), rng.uniform(1.6, 2.2))
                    color = "ivory" if n % 7 == 0 else bloom
                    for petal in range(4):
                        angle = a + petal * math.pi / 2
                        pos = (point[0] + .52*math.cos(angle), point[1] + .52*math.sin(angle), point[2] + .3)
                        cluster(m, color, pos, (.57, .57, .54), f"{x}-{y}-{k}-{color}")
                    cluster(m, "pollen", (*point[:2], point[2] + .65), (.38, .38, .35), f"heart-{x}-{y}")
            planting(m, x, y, 3.4, 1.65)
            for i in (-13, 13):
                for j in (-13, 13):
                    m.frustum("hedge", (x + i, y + j), 1.1, 7.6, 1.7, 0.16, 12)
        m.frustum("paving", (0, 0), 0, 0.33, 14, 14, 40)
        m.frustum("ivory", (0, 0), 0.3, 1.7, 10, 10.4, 40)
        m.frustum("pool", (0, 0), 1.65, 1.77, 9.25, 9.25, 40)
        m.frustum("ivory", (0, 0), 1.7, 10, 2, 0.7, 24)
        for z, r in ((5, 5.7), (9, 3.2)):
            m.frustum("coping", (0, 0), z - 1.5, z, r * 0.34, r, 24)
            m.frustum("aqua", (0, 0), z, z + 0.2, r, r, 24)
            for k in range(12):
                t = math.tau * k / 12
                m.beam(
                    "foam",
                    (r * math.cos(t), r * math.sin(t), z),
                    ((r + 1.5) * math.cos(t), (r + 1.5) * math.sin(t), z - 3.4),
                    0.26,
                )
        m.frustum("gold", (0, 0), 9, 12, 1, 0.16, 10)
    else:
        for mat, z, rx, ry in (("path", 0.22, 32, 36), ("depth", 0.25, 30, 34), ("lagoon", 0.29, 28, 32)):
            ring = []
            for i in range(96):
                t = math.tau * i / 96
                r = 1 + 0.085 * math.sin(3 * t) + 0.055 * math.sin(5 * t)
                ring.append((rx * r * math.cos(t), ry * r * math.sin(t)))
            m.prism(mat, ring, 0, z)
        for i in range(94):
            x, y = rng.uniform(-24, 24), rng.uniform(-30, 30)
            if x * x + y * y < 24**2:
                m.beam("aqua", (x, y, 0.32), (x + 1, y + 1, 0.32), 0.18)
        for i in range(23):
            t = math.tau * i / 23
            if 0 < t < 0.7:
                continue
            x, y = 31 * math.cos(t), 34 * math.sin(t)
            planting(m, x, y, rng.uniform(1.8, 3.6), 0.15)
            sphere(m, "pavers", (x * 0.9, y * 0.9, 0.15), (2.3, 1.8, 1.1), IDENTITY)
            if i % 3 == 0:
                m.frustum("teak", (x, y), 0.1, 6, 0.7, 0.5, 8)
                for j in range(13):
                    t = j * 2.4
                    r = 3.1 * (1 - j / 13)
                    z = 5.5 + j * .56 + rng.uniform(-.7, .7)
                    center = (x + r * math.cos(t), y + r * math.sin(t), z)
                    color = ("hedge", "canopy", "leaf")[min(2, j // 5)]
                    cluster(m, color, center, (2.4, 2.4, 3.2), f"{i}-{color}")
        m.box("teak", (16, 5, 0.6), (40, 13, 1.1))
        for i in range(16, 40, 2):
            m.box("deck", (i, 5, 1.1), (i + 1.9, 13, 1.34))
            if i % 4 == 0:
                for y in (5, 13):
                    m.frustum("teak", (i, y), 0.2, 2.1, 0.55, 0.55, 10)
        for i in range(15):
            x, y = rng.uniform(-14, 0), rng.uniform(-19, -9)
            z = 0.42 + i * .012
            m.frustum("leaf", (x, y), z - .08, z, 1.32, 1.38, 14, smooth=False)
            if i % 3 == 0:
                sphere(m, "pink", (x, y, z + 0.24), (0.75, 0.75, 0.6), IDENTITY)


def main() -> None:
    with TemporaryDirectory(prefix="island-gardens-") as tmp:
        strips = []
        for size, kinds in enumerate(((6, 7, 9, 58), (64, 65), (79, 80)), 1):
            frames = []
            for kind in kinds:
                setup()
                for name, color in (
                    ("ivory", "#fff2d7"),
                    ("blue", "#216499"),
                    ("clay", "#b74b2a"),
                    ("teak", "#86442a"),
                    ("tile", "#ce5629"),
                    ("coral", "#ef422e"),
                    ("goldpetal", "#ffab18"),
                    ("pink", "#f51c64"),
                    ("canopy", "#4c7835"),
                    ("pollen", "#ffce49"),
                    ("aqua", "#74c9cf"),
                    ("depth", "#135472"),
                    ("foam", "#dcfafa"),
                ):
                    material(name, color)
                material("pool", "#179eb8", vary=0.54, grain=0.65, rough=0.22)
                material("lagoon", "#277f92", vary=0.35, grain=0.28, rough=0.3)
                scene = bpy.context.scene
                scene.render.resolution_x = 64 * size * SCALE
                scene.render.resolution_y = (32 * size + 16) * SCALE
                scene.camera.data.ortho_scale = 64 * size * PIXEL
                scene.camera.data.shift_y = 8 / (64 * size)
                m = Model()
                r = 16 * size
                m.box("sand" if kind == 58 else "grass", (-r, -r, -0.1), (r, r, 0))
                if size == 3:
                    garden(m, kind == 79)
                else:
                    sports(m, kind)
                m.finish({"paving": 0.06, "teak": 0.08, "hedge": 0.16, "ivory": 0.06})
                frame = f"{tmp}/{kind}.png"
                scene.render.filepath = frame
                bpy.ops.render.render(write_still=True)
                frames.append(frame)
            strip = f"{tmp}/strip-{size}.png"
            subprocess.run(["magick", *frames, "+append", strip], check=True)
            strips.append(strip)
        subprocess.run(
            [
                "magick",
                *strips,
                "-background",
                "none",
                "-gravity",
                "center",
                "-append",
                "-define",
                "webp:lossless=true",
                str(ROOT / "art/sports-facilities.webp"),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
