"""Render the construction, lodging and ferry sprites with the landmark camera."""

import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import umbrella
from landmark_render import (
    PIXEL,
    ROOT,
    SCALE,
    Model,
    lantern,
    material,
    planting,
    setup,
)


def roof(m: Model, cy: float, z: float, width: int, length: int, color: str) -> None:
    rise = width * 0.48
    m.box("teak", (-width, cy - length, z - 0.6), (width, cy + length, z))
    m.taper(
        color, (-width, cy - length, z), (width, cy + length, z + rise), (0.01, 0.72)
    )
    ridge = length * 0.72
    m.beam("coping", (0, cy - ridge, z + rise), (0, cy + ridge, z + rise), 0.55)
    for side in (-1, 1):
        for y in range(-length + 1, length):
            rib = "copperdark" if color == "turquoise" and y % 4 == 0 else color
            m.beam(
                rib,
                (side * width, cy + y, z),
                (0, cy + y * 0.72, z + rise),
                0.43 if rib != color else 0.24,
            )
        for end in (-1, 1):
            m.beam(
                "coping",
                (side * width, cy + end * length, z),
                (0, cy + end * ridge, z + rise),
                0.42,
            )


def windows(m: Model, wall: float, centers, z: float, turn: float) -> None:
    face = Matrix.Rotation(turn, 4, "Z")
    for y in centers:
        m.box("ivory", (wall, y - 2.8, z), (wall + 0.32, y + 2.8, z + 4.5), face)
        m.box(
            "sea",
            (wall + 0.3, y - 2.45, z + 0.36),
            (wall + 0.42, y + 2.45, z + 4.1),
            face,
        )
        m.box(
            "ivory",
            (wall + 0.4, y - 0.13, z + 0.2),
            (wall + 0.53, y + 0.13, z + 4.3),
            face,
        )
        m.box(
            "sky", (wall + 0.42, y - 2.4, z + 3.1), (wall + 0.44, y + 2.4, z + 4), face
        )
        m.box("teak", (wall, y - 3, z - 0.22), (wall + 0.96, y + 3, z + 0.1), face)


def flower_box(m: Model, x: float, y: float, z: float, face: Matrix) -> None:
    m.box("clay", (x, y - 2.1, z), (x + 1.1, y + 2.1, z + 0.78), face)
    m.box("hedge", (x - 0.1, y - 2.3, z + 0.73), (x + 1.25, y + 2.3, z + 1.18), face)
    for i in range(5):
        m.frustum(
            "pink" if i % 2 else "golden",
            (x + 0.48 + i % 2 * 0.45, y + i - 2),
            z + 1.16,
            z + 1.58,
            0.36,
            0.52,
            7,
            face,
        )


def bungalow(m: Model) -> None:
    m.box("plinth", (-13, -27, 0), (13, 27, 0.74))
    m.box("paving", (-13, -27, 0.74), (13, 27, 1))
    m.box("stucco", (-7, -19, 1), (7, 19, 7.9))
    roof(m, 0, 8.3, 10, 21, "turquoise")
    for side in (0, math.pi):
        windows(m, 7, (-15, -5, 5, 15), 2, side)
        windows(m, 19, (0,), 1, side + math.pi / 2)
        for y in (-15, 5):
            flower_box(m, 9.6, y, 1, Matrix.Rotation(side, 4, "Z"))
    for x in (-9, 9):
        for y in range(-19, 20, 9):
            m.box("ivory", (x - 0.36, y - 0.36, 1), (x + 0.36, y + 0.36, 8))
        for y in (-22, -10, 10, 22):
            planting(m, x, y, 2.3, 1)
    for end in (-1, 1):
        for i in range(7):
            m.box(
                "ivory" if i % 2 else "coral",
                (i - 3.5, end * 20.7 - 1.6, 5.7),
                (i - 2.5, end * 20.7 + 1.6, 6.2),
            )
        m.box("deck", (-3.5, 23 * end - 3.5, 1), (3.5, 23 * end + 3.5, 1.3))
        lantern(m, 4 * end, 23 * end, 1)


def hotel(m: Model) -> None:
    m.box("plinth", (-25, -25, 0), (25, 25, 0.9))
    m.box("paving", (-25, -25, 0.9), (25, 25, 1.3))
    for level in range(3):
        wall = 19 - 2 * level
        z = 1.3 + 6 * level
        m.box("stucco", (-12, -12, z), (wall, wall, z + 6))
        m.box("ivory", (-13, -13, z), (wall + 2.5, wall + 2.5, z + 0.55))
        for face in (0, math.pi / 2):
            angle = Matrix.Rotation(face, 4, "Z")
            direction = 1 if face == 0 else -1
            windows(m, wall, [direction * y for y in (-8, -1, 6, 12.5)], z + 0.9, face)
            start, end = sorted((-12 * direction, wall * direction))
            if level == 0 and face == 0:
                end = 11
            if level > 0:
                for y in (-8, 6):
                    flower_box(m, wall + 2.5, direction * y, z + 1, angle)
            for i in range(start, end + 1, 2):
                m.box(
                    "bronze",
                    (wall + 2, i - 0.12, z + 0.55),
                    (wall + 2.3, i + 0.12, z + 2.3),
                    angle,
                )
            m.box(
                "teak", (wall + 2, start, z + 2.2), (wall + 2.5, end, z + 2.55), angle
            )
            for i in (-11.5, -4.5, 2.5, 9.5):
                m.box(
                    "ivory",
                    (wall, direction * i - 0.26, z),
                    (wall + 0.64, direction * i + 0.26, z + 6),
                    angle,
                )
    m.box("ivory", (-12, -12, 19.3), (16, 16, 20))
    m.taper("clay", (-12.6, -12.6, 20), (17, 17, 22), (0.71, 0.71))
    for i in range(-12, 17):
        u = 2.2 + (i - 2.2) * 0.71
        m.beam("clay", (i, 17, 20), (u, 12.7, 22), 0.32)
        m.beam("clay", (17, i, 20), (12.7, u, 22), 0.32)
    m.box("coping", (-8.4, -8.4, 22), (12.6, 12.6, 22.5))
    m.box("ivory", (-7, -6, 22.5), (4, 10, 23.2))
    m.box("pool", (-6, -5, 23.2), (3, 9, 23.3))
    for y in (-3, 7):
        umbrella(m, 9, y, "coral", 22.5)
    for y in (0, 4):
        m.box("ivory", (6, y - 1, 22.5), (11, y + 1, 23.2))
        m.box("turquoise", (7, y - 1, 23.2), (8.4, y + 1, 23.3))
    for i in range(9):
        m.box("coral" if i % 2 else "ivory", (17, 12 + i, 7.1), (24, 13 + i, 8))
    for y in (12, 21):
        m.frustum("ivory", (23.6, y), 1, 7.4, 0.38, 0.32)
    m.box("sea", (19, 13, 1.6), (19.6, 19, 6.8))
    m.box("teak", (19.6, 15.8, 1.6), (19.8, 16.2, 6.8))
    m.box("deck", (19, 12, 1.3), (24.9, 21, 1.93))
    for x in range(-20, 17, 6):
        planting(m, x, 22, 2.2, 1.3)
        if x < 8:
            planting(m, 22, x, 2.2, 1.3)
    for x, y in ((-20, -18), (-19, 16), (22, 9)):
        lantern(m, x, y, 1.3)


def pier(m: Model) -> None:
    for x in (-7, 7):
        m.box("teak", (x - 0.65, -29, 0.9), (x + 0.65, 29, 2.3))
        for y in range(-27, 28, 9):
            m.frustum("teak", (x, y), 0, 4.4, 0.83, 0.7, 12)
            m.frustum("ivory", (x, y), 4.4, 4.9, 0.76, 0.72, 12)
            if y >= 0:
                m.beam("straw", (x, y - 9, 4), (x, y - 4.5, 3.2), 0.25)
                m.beam("straw", (x, y - 4.5, 3.2), (x, y, 4), 0.25)
    for y in range(-29, 29):
        m.box("deck" if y % 3 else "path", (-8, y, 2.3), (8, y + 0.94, 2.8))
    m.box("ivory", (-5, -21, 2.8), (5, -7, 8.3))
    for side in (0, math.pi):
        windows(m, 5, (-17, -11) if not side else (11, 17), 3.1, side)
    m.box("sea", (-2, -7, 2.8), (2, -6.7, 7.6))
    roof(m, -14, 8.6, 6, 8, "clay")
    # A narrow post disappears when the game thresholds the sprite mask.
    for x in (-6, 6):
        m.frustum("bronze", (x, 24), 2.8, 6.2, 0.55, 0.49, 10)
        lantern(m, x, 24, 2.8)
    for x in (-7, 7):
        for i in range(16):
            a, b = math.pi * i / 8, math.pi * (i + 1) / 8
            m.beam(
                "ivory" if i % 4 == 0 else "coral",
                (x, 13 + 1.5 * math.cos(a), 4 + 1.5 * math.sin(a)),
                (x, 13 + 1.5 * math.cos(b), 4 + 1.5 * math.sin(b)),
                0.74,
            )
    m.frustum("bronze", (-6, 3), 2.8, 14, 0.61, 0.5, 10)
    m.solid("coral", [(-6, 3, 14), (-5, 10, 13), (-6, 3, 10.5)], [(0, 1, 2)])


def site(m: Model, stage: int) -> None:
    m.box("bedrock", (-14, -14, 0), (14, 14, 0.35))
    m.box("sand", (-13, -13, 0.35), (13, 13, 0.46))
    m.box("granite", (-7, -7, 0.46), (7, 7, 1.2))
    for x in (-10, 10):
        for y in (-10, 10):
            m.frustum("teak", (x, y), 0.4, 3.4, 0.36, 0.36, 8)
            m.frustum("coral", (x, y), 3.4, 3.9, 0.4, 0.4, 8)
    for i in range(4):
        m.box("deck", (8 + i, -9, 0.5), (8.9 + i, 3, 1.5))
    for i in range(3):
        for j in range(2):
            m.box(
                "clay", (i * 2 - 6, 8 + j * 1.5, 0.46), (i * 2 - 4.1, 9.4 + j * 1.5, 2)
            )
    if stage:
        for x in (-6, 6):
            for y in (-6, 6):
                m.box("bronze", (x - 0.35, y - 0.35, 1), (x + 0.35, y + 0.35, 7))
            m.box("teak", (x - 0.35, -6.4, 7), (x + 0.35, 6.4, 7.6))
    if stage == 2:
        m.box("courses", (-5.97, -5.97, 1.2), (6, -5, 6))
        m.box("courses", (-5.97, -5.97, 1.2), (-5, 6, 5.98))
        m.box("courses", (5, -6, 1.2), (6, 6, 3.2))


def main() -> None:
    with TemporaryDirectory(prefix="island-resort-") as tmp:
        strips = []
        for kind, width, height, origin, turns in (
            (site, 64, 32, 16, (0, 1, 2)),
            (bungalow, 96, 48, 27, (0, 1)),
            (hotel, 128, 64, 38, (0,)),
            (pier, 96, 48, 27, (0, 1)),
            (pier, 96, 48, 27, (2, -1)),
        ):
            frames = []
            for turn in turns:
                setup()
                material("teak", "#78482b", grain=1.8)
                material("stucco", "#f5cd8c", grain=2)
                material("ivory", "#fff3d9")
                material("turquoise", "#21878c", rough=0.48)
                material("sky", "#68b2ba", rough=0.3)
                material("sea", "#165268", rough=0.2, metal=0.28)
                material("pool", "#14b6cd", vary=0.56, rough=0.22)
                material("clay", "#d45c30")
                material("coral", "#ef3626")
                material("pink", "#f72675")
                material("golden", "#ffb426")
                scene = bpy.context.scene
                scene.render.resolution_x = width * SCALE
                scene.render.resolution_y = height * SCALE
                scene.camera.data.ortho_scale = width * PIXEL
                scene.camera.data.shift_y = (origin - height / 2) / width
                m = Model()
                if kind == site:
                    site(m, turn)
                else:
                    kind(m)
                objects = m.finish(
                    {"deck": 0.04, "teak": 0.06, "ivory": 0.04, "stucco": 0.18}
                )
                if kind != site:
                    for obj in objects.values():
                        obj.rotation_euler.z = turn * math.pi / 2
                frame = f"{tmp}/{kind.__name__}{turn}.png"
                scene.render.filepath = frame
                bpy.ops.render.render(write_still=True)
                frames.append(frame)
            strip = f"{tmp}/{len(strips)}.png"
            subprocess.run(["magick", *frames, "+append", strip], check=True)
            strips.append(strip)
        subprocess.run(
            [
                "magick",
                *strips,
                "-gravity",
                "center",
                "-background",
                "none",
                "-append",
                "-define",
                "webp:lossless=true",
                str(ROOT / "art/resort-renders.webp"),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
