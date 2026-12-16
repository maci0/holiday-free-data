"""Render the germinating coconut and juvenile coconut palm."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import ROOT, Model, material, render_frame, save_webp, setup
from palm_render import RIGHT, UP, frond, map_leaf, palm_materials, shoot

CELL = 1024
VIEW_WIDTH = 8.0


def germinating_nut(model: Model, foot: Vector, rng: Random) -> None:
    axis = (RIGHT * .94 + UP * .34).normalized()
    cross = UP.cross(axis)
    assert isinstance(cross, Vector)
    cross.normalize()
    top = axis.cross(cross)
    assert isinstance(top, Vector)
    center = foot + UP * .49

    def surface(t: float, angle: float, spread: float = 1.0) -> Vector:
        width = sin(pi * t) ** .74
        width *= (.73 + .22 * t) * (1 + .071 * cos(3 * angle + .38))
        ripple = 1 + .024 * sin(16 * angle + 5 * t) + .013 * cos(31 * angle - 11 * t)
        return center + axis * (2.31 * (t - .5)) + width * spread * ripple * (
            cross * cos(angle) + top * (.84 * sin(angle))
        )

    for lower, upper, shell in ((.014, .86, "seed-coat"), (.89, .989, "seed-tip")):
        rings = []
        for row in range(29):
            u = row / 28
            band = []
            for col in range(64):
                angle = tau * col / 64
                t = lower + (upper - lower) * u
                crack = .015 * sin(5 * angle) + .009 * sin(13 * angle + .41)
                t += crack * (u**4 if shell == "seed-coat" else (1-u)**4)
                band.append(surface(t, angle))
            rings.append(band)
        model.loft(shell, rings)
    model.loft("seed-flesh", [[surface(t, j*tau/64, .82) for j in range(64)]
                              for t in (.82, .85, .88, .91)])
    for index in range(52):
        angle = tau * (index + rng.uniform(-.3, .3)) / 52
        start = rng.uniform(.045, .22)
        end = rng.uniform(.69, .86)
        fiber = [surface(start + (end-start) * i / 14, angle + .019*sin(i*.6), 1.006)
                 for i in range(15)]
        shoot(model, "seed-fiber" if index % 3 else "seed-coat", fiber, rng.uniform(.007, .018))


def seedling(model: Model, foot: Vector, rng: Random) -> None:
    germinating_nut(model, foot, rng)
    stem = foot + RIGHT * .87 + UP * 1.00
    heart = foot + RIGHT * .45 + UP * 1.79
    shoot(model, "seed-stalk", [stem, stem.lerp(heart, .35) + RIGHT*.12, heart], .25)
    for angle, reach, height, width, bow, shade in (
        (.34, 1.08, 3.56, .37, .45, 2),
        (2.78, 1.36, 2.59, .42, .68, 3),
        (4.84, 1.86, 2.08, .43, .80, 1),
    ):
        direction = Vector((cos(angle), sin(angle), 0))
        across = UP.cross(direction)
        blade = heart + direction * .22 + UP * .42
        shoot(model, "rib", [heart - UP*.23, heart, blade], .088)
        offset = direction * reach + UP * height
        map_leaf(model, f"blade{shade}", blade, offset, across, width, bow, angle)
    spear = heart + UP * 2.33 - RIGHT * .30
    shoot(model, "blade4", [heart, heart.lerp(spear, .48), spear], .115)


def juvenile(model: Model, foot: Vector, rng: Random) -> None:
    def trunk(t: float) -> Vector:
        return foot + UP * (3.21*t) + RIGHT * (.37*t*t)

    heart = trunk(1)

    track_count = 48
    trunk_rings = []
    for row in range(31):
        t = row / 30
        radius = .27 - .07*t + .075 * (1-t)**8
        ring = []
        for col in range(track_count):
            angle = tau*col/track_count
            offset = Vector((cos(angle), sin(angle), 0))
            depth = 1 + .033*sin(10*angle + t*6) + .016*sin(19*angle)
            ring.append(trunk(t) + offset*radius*depth)
        trunk_rings.append(ring)
    model.loft("seed-stalk", trunk_rings)
    for i in range(11):
        angle = i * 2.39996
        out = Vector((cos(angle), sin(angle), 0))
        base = trunk(.16 + i*.067)
        leaf_base = base + UP*.23 + out*.17
        end = leaf_base + out*rng.uniform(.19, .41) + UP*rng.uniform(.27, .48)
        map_leaf(model, "seed-tip" if i < 5 else "blade3", leaf_base, end-leaf_base,
                 UP.cross(out), .13, .16, angle)
    for i in range(8):
        angle = i*tau / 8
        out = Vector((cos(angle), sin(angle), 0))
        crest = trunk(.065) + out*.21
        root = foot + out*rng.uniform(.37, .46)
        shoot(model, "root", [crest, crest.lerp(root, .54) + UP*.047, root], .036)
    for angle, reach, lift, fall, tone in (
        (.10, 2.42, 1.10, .97, 2),
        (1.21, 2.29, .90, .68, 1),
        (2.54, 2.55, .80, 1.07, 1),
        (3.75, 2.65, .93, 1.02, 2),
        (4.67, 1.8, 1.55, .93, 2),
        (5.77, 2.10, 1.42, 1.02, 3),
    ):
        frond(model, rng, heart, angle, reach, lift, fall, tone, detailed=True, map_detail=True)
    for side in (-1, 1):
        spear = heart + UP*(2.07 + side*.13) + RIGHT*(side*.38)
        across = Vector((.707, .707, 0))
        map_leaf(model, "blade4", heart, spear-heart, across, .105, .13, side*.43)


def main() -> None:
    setup(24)
    scene = bpy.context.scene
    assert scene and scene.camera
    camera = scene.camera
    lens = camera.data
    assert isinstance(lens, bpy.types.Camera)
    lens.ortho_scale = VIEW_WIDTH * 2
    lens.shift_y = 0
    scene.render.resolution_x = CELL * 2
    scene.render.resolution_y = CELL
    palm_materials()
    material("seed-coat", "#945731", grain=17, vary=.66, rough=.89)
    material("seed-tip", "#b18149", grain=14, vary=.49, rough=.81)
    material("seed-flesh", "#d1ad77", grain=18, vary=.30, rough=.70)
    material("seed-fiber", "#c59457", grain=21, vary=.45, rough=.88)
    material("seed-stalk", "#98904b", grain=11, vary=.44, rough=.73)
    rng = Random(3117)
    model = Model()
    rotation = camera.rotation_euler.to_matrix()
    seedling(model, rotation @ Vector((-VIEW_WIDTH / 2 - .16, -2.13, 0)), rng)
    juvenile(model, rotation @ Vector((VIEW_WIDTH / 2 - .59, -2.32, 0)), rng)
    model.finish({})
    with TemporaryDirectory() as tmp:
        frame = Path(tmp) / "saplings.png"
        render_frame(frame)
        save_webp(ROOT / "art/palm-saplings.webp", str(frame))


if __name__ == "__main__":
    main()
