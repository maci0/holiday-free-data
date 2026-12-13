"""Render the construction, lodging, bridge and ferry sprites with the landmark camera."""

import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_render import sprite_scene, umbrella, water
from landmark_render import (
    IDENTITY,
    ROOT,
    Model,
    lantern,
    material,
    planting,
    render_frame,
    save_webp,
)


def pantiles(m: Model, mat: str, width: float, length: float, rise: float, ridge: float,
             frame: Matrix = IDENTITY) -> None:
    """Overlapping curved tiles on the four slopes of a hipped roof."""
    for face in range(4):
        end = face % 2
        depth, span = (length, width) if end else (width, length)
        run = depth - (ridge if end else 0)
        rows = max(2, round(math.hypot(run, rise)/1.35))
        turn = frame @ Matrix.Rotation(face*math.pi/2, 4, "Z")
        for row in range(rows):
            top = span - (span if end else span-ridge)*row/rows
            bottom = span - (span if end else span-ridge)*(row+1)/rows
            count = max(2, round(2*top))
            for col in range(count):
                points = []
                for j in range(9):
                    t = (col + j/8)/count*2 - 1
                    crown = .14*math.sin(math.pi*j/8)
                    points.extend(((depth-run*row/rows, t*top, rise*row/rows+.105+crown),
                                   (depth-run*(row+1)/rows, t*max(.015, bottom), rise*(row+1)/rows+.025+crown)))
                faces = [(k, k+2, k+3, k+1) for k in range(0, 16, 2)]
                # The exposed lip casts a narrow shadow onto the course below.
                points.extend((x, y, z-.12) for x, y, z in points[:18:2])
                faces.extend((k*2, k+18, k+19, k*2+2) for k in range(8))
                m.solid(mat, points, faces, turn, smooth=True, part="pantiles-"+mat)


def roof(m: Model, cy: float, z: float, width: int, length: int, color: str) -> None:
    rise = width * 0.48
    m.box("teak", (-width, cy - length, z - 0.6), (width, cy + length, z))
    m.taper(
        color, (-width, cy - length, z), (width, cy + length, z + rise), (0.01, 0.72)
    )
    ridge = length * 0.72
    pantiles(m, color, width, length, rise, ridge, Matrix.Translation((0, cy, z)))
    m.beam("coping", (0, cy - ridge, z + rise), (0, cy + ridge, z + rise), 0.55)
    for side in (-1, 1):
        if color == "turquoise":
            for y in range(-length+4, length, 4):
                m.beam("copperdark", (side*width, cy+y, z+.14), (0, cy+y*.72, z+rise+.14), .23)
        for end in (-1, 1):
            m.beam(
                "coping",
                (side * width, cy + end * length, z),
                (0, cy + end * ridge, z + rise),
                0.42,
            )


def windows(m: Model, wall: float, centers, z: float, turn: float) -> None:
    face = Matrix.Rotation(turn, 4, "Z")
    for i, y in enumerate(centers):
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
        for side in (-1, 1):
            u = y + side * 1.85
            m.box("coping" if i%2 else "aqua", (wall+.42, u-.42, z+.4), (wall+.46, u+.42, z+3.1), face)
        m.box("ivory", (wall+.44, y-2.56, z+3.02), (wall+.55, y+2.56, z+3.17), face)
        for side in (-1, 1):
            for j in range(3):
                u = y+side*(1.52+j*.27)
                m.beam("ivory", (wall+.47, u, z+.45), (wall+.47, u+side*.22, z+3.02), .065, face)
        m.box("teak", (wall, y - 3, z - 0.22), (wall + 0.96, y + 3, z + 0.1), face)


def flower_box(m: Model, x: float, y: float, z: float, face: Matrix) -> None:
    m.box("clay", (x, y - 2.1, z), (x + 1.1, y + 2.1, z + 0.78), face)
    m.box("hedge", (x - 0.1, y - 2.3, z + 0.73), (x + 1.25, y + 2.3, z + 1.18), face)
    for i in range(5):
        cx, cy = x+.48+i%2*.45, y+i-2
        for j in range(6):
            a = j*math.tau/6+i
            m.frustum("pink" if i%2 else "golden", (cx+.29*math.cos(a), cy+.29*math.sin(a)),
                      z+1.12, z+1.51+.065*math.sin(a), .11, .235, 12, face)
        m.frustum("ivory", (cx, cy), z+1.14, z+1.54, .15, .18, 12, face)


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
    for y in (-9, 9):
        m.box("ivory", (1.8, y-3, 9.8), (6, y+3, 12.7))
        m.box("sea", (6, y-2.4, 10.5), (6.12, y+2.4, 12.4))
        m.box("ivory", (6.1, y-.15, 10.5), (6.23, y+.15, 12.4))
        m.taper("copperdark", (1, y-3.7, 12.7), (6.7, y+3.7, 14.3), (.88, .08))
        m.beam("coping", (1.3, y, 14.3), (6.4, y, 14.3), .32)
    for x in (-9, 9):
        for y in range(-19, 20, 9):
            m.box("ivory", (x - 0.36, y - 0.36, 1), (x + 0.36, y + 0.36, 8))
        for y in range(-18, 17, 2):
            m.frustum("teak", (x, y), 1, 3, .14, .14, 8)
        m.box("ivory", (x-.24, -19, 2.9), (x+.24, 17, 3.24))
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
                for y in (-1, 12.5):
                    for stripe in range(7):
                        u = direction*y + (stripe-3)*.84
                        m.beam("ivory" if stripe%2 else "turquoise",
                               (wall+.3, u, z+5.35), (wall+2, u, z+4.55), .84, angle, depth=.23)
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
    for a in (0, math.pi/2):
        turn = Matrix.Rotation(a, 4, "Z")
        for i in range(-8, 13, 2):
            m.frustum("bronze", (12.35, -i if a else i), 22.5, 24.2, .13, .11, 8, turn)
        m.box("ivory", (12.2, -12.35 if a else -8.35, 24.1), (12.5, 8.35 if a else 12.35, 24.4), turn)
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
    for i in range(-4, 4):
        color = "ivory" if i%2 else "turquoise"
        m.box(color, (i, -7, 7.6), (i+1, -4.1, 8))
        m.box(color, (i, -4.35, 7), (i+1, -4.1, 7.7))
    for x in (-4, 4):
        m.frustum("teak", (x, -4.4), 2.8, 7.6, .21, .21, 8)
        m.frustum("bronze", (x, 27), 2.8, 3.9, .52, .47, 10)
        m.frustum("golden", (x, 27), 3.9, 4.25, .73, .7, 10)
    for x, y in ((3, 1), (3, 4), (-4, 18)):
        m.box("deck", (x-1.5, y-1.4, 2.8), (x+1.5, y+1.4, 5.2))
        for dx in (-.95, .95):
            m.box("teak", (x+dx-.12, y-1.44, 2.8), (x+dx+.12, y+1.44, 5.26))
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
    for layer in range(3):
        for i in range(3):
            for j in range(2):
                x, y, z = i*2-6, 8+j*1.5, .47+layer*.8
                m.box("clay", (x,y,z), (x+1.88,y+1.4,z+.74))
    for x in (-10, 10):
        m.box("coping", (x-.4, -10.3, 1.6), (x+.4, 10.3, 2.6))
        for j in range(-9, 10, 4):
            m.box("coral", (x-.43, j, 1.55), (x+.43, j+2, 2.65))
    for y in (-10, 10):
        m.box("teak", (-10, y-.18, 2.65), (-3, y+.18, 3.1))
        m.box("teak", (3, y-.18, 2.65), (10, y+.18, 3.1))
    if stage:
        for x in (-6, 6):
            for y in (-6, 6):
                m.box("bronze", (x - 0.35, y - 0.35, 1), (x + 0.35, y + 0.35, 7))
            m.box("teak", (x - 0.35, -6.4, 7), (x + 0.35, 6.4, 7.6))
        for y in (-6, 6):
            m.box("teak", (-6.4, y-.35, 7), (6.4, y+.35, 7.25))
        for x in (-6, 6):
            m.beam("deck", (x, -6, 1.4), (x, 6, 6.9), .44)
    if stage == 2:
        for y in (-6, 0, 6):
            for x in (-6, 6):
                m.beam("teak", (x, y, 7.25), (0, y, 9.9), .6)
        m.beam("clay", (0, -6, 9.9), (0, 6, 9.9), .55)
        m.box("courses", (-5.97, -5.97, 1.2), (6, -5, 6))
        m.box("courses", (-5.97, -5.97, 1.2), (-5, 6, 5.98))
        m.box("courses", (5, -6, 1.2), (6, 6, 3.2))


def bridge(m: Model, frame: int) -> None:
    sea = frame >= 2
    start, end = ((0, 0), (0, 0), (0, 9), (9, 0), (0, 0))[frame]
    # Across projects to (-.45, .90). The span joins tile centres 32×16 pixels apart.
    dz = math.sqrt(1.5)
    deck = Matrix(((1.125, 0, 0, 0), (.675, 1, 0, 0),
                   (0, (start-end)/(32*dz), 1, -(start+end)/(2*dz)), (0, 0, 0, 1)))
    w = 3.8 if sea else 3.5
    structure = "slate" if sea else "teak"
    if sea:
        for y in (-8, 8):
            m.box("pier", (-2, y-1.1, -5.35), (2, y+1.1, -1.4), deck)
            m.box("granite", (-3, y-1.5, -2.6), (3, y+1.5, -1.5), deck)
        m.box("slate", (-w, -16, -1.7), (w, 16, 0), deck)
        for y in range(-14, 16, 4):
            m.box("ivory", (-.18, y-1, 0), (.18, y+1, .05), deck)
    else:
        for i in range(-16, 16):
            m.box("deck" if frame else "path", (-w, i, -.59), (w, i+.95, 0), deck)
            for x in (-2.65, 2.65):
                m.frustum("bronze", (x, i+.5), 0, .06, .105, .105, 12, deck)
    for x in (-w, w):
        m.box(structure, (x-.27, -16, -2.2), (x+.27, 16, .26), deck)
        m.box("coping", (x-.39, -16, 1.74), (x+.39, 16, 2.12), deck)
        for y in range(-15, 16, 5):
            m.box(structure, (x-.25, y-.22, 0), (x+.25, y+.22, 2.26), deck)
            m.box("golden", (x-.33, y-.3, 2.26), (x+.33, y+.3, 2.49), deck)
            if y < 15:
                for z in (.32, 1.76):
                    m.beam(structure, (x, y, z), (x, y+5, 2.08-z), .17, deck)


def main() -> None:
    with TemporaryDirectory(prefix="island-resort-") as tmp:
        strips = []
        for kind, width, height, origin, turns in (
            (bridge, 64, 48, 23, range(5)),
            (site, 64, 32, 16, (0, 1, 2)),
            (bungalow, 96, 48, 27, (0, 1)),
            (hotel, 128, 64, 38, (0,)),
            (pier, 96, 48, 27, (0, 1)),
            (pier, 96, 48, 27, (2, -1)),
        ):
            frames = []
            for turn in turns:
                sprite_scene(width, height, origin)
                material("teak", "#78482b", grain=1.8)
                material("stucco", "#f5cd8c", grain=2)
                material("ivory", "#fff3d9")
                material("turquoise", "#21878c", rough=0.48)
                material("aqua", "#419eac", rough=.62)
                material("sky", "#68b2ba", rough=0.3)
                material("sea", "#165268", rough=0.2, metal=0.28)
                water("pool", "#14b6cd", .42)
                material("clay", "#d45c30")
                material("coral", "#ef3626")
                material("pink", "#f72675")
                material("golden", "#ffb426")
                m = Model()
                if kind in (site, bridge):
                    kind(m, turn)
                else:
                    kind(m)
                objects = m.finish(
                    {"deck": 0.04, "teak": 0.06, "ivory": 0.04, "stucco": 0.18,
                     "bronze": .04, "turquoise": .035, "coral": .035, "clay": .04, "courses": .08,
                     "slate": .045, "pier": .13, "path": .035, "coping": .07, "golden": .034}
                )
                if kind not in (site, bridge):
                    for obj in objects.values():
                        obj.rotation_euler.z = turn * math.pi / 2
                frame = f"{tmp}/{kind.__name__}{turn}.png"
                render_frame(frame)
                frames.append(frame)
            strip = f"{tmp}/{len(strips)}.png"
            subprocess.run(["magick", *frames, "+append", strip], check=True)
            strips.append(strip)
        save_webp(ROOT / "art/bridges.webp", strips.pop(0))
        save_webp(ROOT / "art/resort-renders.webp", *strips, "-background", "none", "-gravity", "center", "-append")


if __name__ == "__main__":
    main()
