"""Render the ten island visitor groups in 1024-pixel square cells.

Run with blender -b --factory-startup --python scripts/visitors_render.py.
"""

import math
import random
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import (
    PIXEL,
    ROOT,
    Model,
    material,
    render_frame,
    save_sheet,
    setup,
    sphere,
)

Point = tuple[float, float, float]
CELL = 1024
COLUMNS = 5
SCALE = 64
ANGLES = tuple(i * math.tau / 24 for i in range(24))

# Skin, hair, shirt, garment, floral print, and hat.
WARDROBE = (
    ("peach", "copper", "aqua", "sand", "ivory", "panama"),
    ("umber", "espresso", "mustard", "denim", "", ""),
    ("honey", "espresso", "coral", "ivory", "rose", "visor"),
    ("peach", "silver", "indigo", "denim", "mint", "cap"),
    ("rosewood", "black", "mint", "russet", "", "bucket"),
    ("honey", "copper", "orchid", "denim", "ivory", ""),
    ("umber", "black", "ivory", "olive", "", "panama"),
    ("peach", "auburn", "coral", "indigo", "ivory", ""),
    ("rosewood", "espresso", "aqua", "ivory", "mint", "bucket"),
    ("honey", "black", "mustard", "olive", "", "cap"),
    ("umber", "silver", "orchid", "ivory", "rose", ""),
    ("peach", "auburn", "mint", "russet", "", "visor"),
)

# Ground position in projected axes, heading, wardrobe, action, and height.
GROUPS = (
    ((-5, 1, 37, 0, "camera", 1.07), (4, 0, 65, 1, "tote", .97), (0, -3, 51, 2, "wave", .94)),
    ((-6, 0, 18, 3, "towel", 1.02), (1, -2, 55, 4, "cooler", .99), (6, 2, 65, 5, "tote", 1.04)),
    ((-5, -1, 80, 6, "map", 1.08), (2, 1, 18, 7, "point", .97), (8, -2, 58, 8, "pack", .93)),
    ((-9, 1, 58, 9, "umbrella", 1.03), (-2, -3, 94, 10, "tote", .98),
     (2, 3, 27, 11, "wave", .94), (8, -1, 47, 6, "camera", 1.00)),
    ((-5, -1, 52, 5, "map", .99), (4, 2, 12, 0, "point", 1.09), (6, -3, 62, 3, "pack", .96)),
    ((-6, -2, 58, 7, "towel", .96), (-1, 2, 22, 8, "umbrella", 1.02), (6, 0, 46, 9, "cooler", 1.06)),
    ((-7, 2, 46, 4, "point", 1.06), (0, -3, 52, 11, "camera", .94), (6, 1, 80, 10, "pack", 1.00)),
    ((-9, 0, 45, 1, "wave", 1.02), (-3, -2, 67, 2, "tote", .95),
     (3, 3, 39, 3, "camera", 1.08), (9, -1, 55, 7, "towel", .94)),
    ((-4, -2, 49, 8, "cooler", 1.03), (4, 2, 67, 10, "umbrella", .97)),
    ((-7, 0, 72, 11, "tote", .95), (0, -2, 57, 6, "wave", 1.08), (7, 1, 24, 5, "point", 1.00)),
)


def palette() -> None:
    for name, color in (
        ("peach", "#eab187"), ("honey", "#b77d52"), ("rosewood", "#a26548"), ("umber", "#75442d"),
        ("espresso", "#31221e"), ("black", "#20202a"), ("auburn", "#743526"), ("silver", "#acaaa0"),
        ("copper", "#a4512a"), ("aqua", "#168d9b"), ("coral", "#d84136"), ("mustard", "#e5a526"),
        ("orchid", "#745c9f"), ("indigo", "#294a74"), ("mint", "#65b58d"), ("ivory", "#f3e6c5"),
        ("rose", "#f1979e"), ("russet", "#985738"), ("denim", "#355165"), ("olive", "#5f6840"),
        ("sand", "#bd9d70"), ("straw", "#d6ad60"), ("leather", "#71442d"), ("lip", "#964e42"),
        ("lens", "#233549"),
    ):
        material(name, color, rough=.57 if name != "lens" else .23, vary=.06, grain=12)


def limb(model: Model, mat: str, start: Point, end: Point, r0: float, r1: float, frame: Matrix) -> None:
    axis = Vector(end) - Vector(start)
    transform = frame @ Matrix.Translation(start) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    model.frustum(mat, (0, 0), 0, axis.length, r0, r1, 16, transform)
    sphere(model, mat, end, (r1, r1, r1), frame)


def profile(
    model: Model, mat: str, rings: tuple[tuple[float, float, float, float], ...], frame: Matrix,
) -> None:
    model.loft(mat, [[(cx + rx * math.cos(a), ry * math.sin(a), z) for a in ANGLES]
                     for z, cx, rx, ry in rings], frame)


def head(model: Model, wardrobe: int, frame: Matrix, hat: str) -> None:
    skin, hair, shirt, _, print_color, _ = WARDROBE[wardrobe]
    sphere(model, skin, (.13, 0, 6.53), (.38, .38, .53), frame)
    profile(model, skin, (
        (6.75, .18, .43, .40), (6.91, .17, .57, .53), (7.18, .11, .65, .65),
        (7.49, .02, .70, .65), (7.85, -.02, .59, .59), (8.10, -.02, .31, .33),
    ), frame)
    sphere(model, hair, (-.23, 0, 7.77), (.65, .66, .52), frame)
    for side in (-1, 1):
        sphere(model, skin, (.03, .64 * side, 7.26), (.19, .112, .24), frame)
        sphere(model, "ivory", (.624, .27 * side, 7.42), (.068, .148, .08), frame)
        sphere(model, "black", (.679, .27 * side, 7.42), (.028, .058, .056), frame)
        limb(model, hair, (.618, .17 * side, 7.55), (.567, .39 * side, 7.55), .036, .025, frame)
    sphere(model, skin, (.711, 0, 7.28), (.167, .137, .15), frame)
    sphere(model, "lip", (.67, 0, 7.045), (.061, .212, .075), frame)
    sphere(model, "ivory", (.721, 0, 7.066), (.023, .158, .034), frame)

    if hat == "panama":
        profile(model, "straw", ((7.76, .11, 1.37, 1.22), (7.87, .11, 1.40, 1.25),
                                 (7.97, .10, .84, .83)), frame)
        profile(model, "leather", ((7.93, -.03, .84, .78), (8.11, -.03, .81, .75)), frame)
        profile(model, "straw", ((8.09, -.04, .82, .75), (8.48, -.08, .67, .62),
                                 (8.56, -.09, .50, .52)), frame)
    elif hat == "bucket":
        profile(model, "ivory", ((7.65, .03, 1.02, 1.00), (7.76, .01, 1.03, 1.02),
                                 (8.36, -.04, .69, .66), (8.40, -.04, .59, .58)), frame)
        profile(model, shirt, ((7.91, 0, .957, .927), (8.02, 0, .905, .883)), frame)
    elif hat == "cap" or hat == "visor":
        cap = "denim" if hat == "cap" else print_color or "ivory"
        sphere(model, cap, (.76, 0, 7.76), (.89, .67, .11), frame)
        if hat == "cap":
            sphere(model, cap, (-.05, 0, 7.92), (.81, .72, .46), frame)
            sphere(model, "ivory", (.679, 0, 8.02), (.067, .18, .154), frame)
        else:
            profile(model, cap, ((7.74, .025, .77, .70), (7.93, .015, .75, .71)), frame)
    elif wardrobe in (1, 10):
        for i in range(17):
            azimuth = i * 2.4
            radius = .46 if i < 12 else .22
            sphere(model, hair, (-.19 + radius * math.cos(azimuth), radius * math.sin(azimuth),
                                 7.86 + (.1 if i < 12 else .28)), (.28, .25, .25), frame)
    else:
        for side in (-1, 1):
            sphere(model, hair, (-.29, side * .44, 7.37), (.49, .28, .73), frame)
        sphere(model, hair, (-.68, -.42, 7.05), (.33, .26, .59), frame)

    if wardrobe in (0, 2, 4, 6, 8, 11):
        for side in (-1, 1):
            sphere(model, "lens", (.665, .311 * side, 7.44), (.105, .25, .145), frame)
            model.beam("black", (.635, .39 * side, 7.49), (.03, .69 * side, 7.42), .065, frame)
        model.beam("black", (.713, -.15, 7.48), (.713, .15, 7.48), .07, frame)


def clothing(model: Model, wardrobe: int, stride: float, frame: Matrix, rng: random.Random) -> None:
    skin, _, shirt, pants, print_color, _ = WARDROBE[wardrobe]
    long_legs = wardrobe in (1, 4, 6, 9)
    for side in (-1, 1):
        x = stride * side
        hip = (-.10, side * .48, 4.24)
        knee = (.18 + x * .54, side * .48, 2.34)
        cuff = (x, side * .52, .61)
        limb(model, pants, hip, knee, .60, .435, frame)
        limb(model, pants if long_legs else skin, knee, cuff, .41 if long_legs else .33, .25, frame)
        sphere(model, "black", (x+.24, cuff[1], .27), (.65, .39, .23), frame)
        sphere(model, "ivory" if wardrobe % 3 else "leather", (x+.26, cuff[1], .405), (.62, .36, .24), frame)
        if long_legs:
            limb(model, pants, (x+.017, cuff[1], .78), cuff, .31, .28, frame)
        else:
            limb(model, pants, (knee[0]-.045, knee[1], 2.53), knee, .458, .44, frame)
        model.beam("leather" if wardrobe % 3 == 0 else "denim",
                   (x+.58, cuff[1]-.23, .541), (x+.51, cuff[1]+.25, .56), .12, frame)

    dress = wardrobe in (2, 5, 7, 10)
    cut = ((2.87, -.06, .93, 1.31), (3.12, -.05, .91, 1.25), (4.14, -.04, .80, 1.03)) if dress else ()
    profile(model, shirt, (*cut, (4.25, -.04, .74, .96), (4.71, -.08, .70, .90),
                           (5.56, .00, .78, 1.00), (6.19, .01, .70, 1.07),
                           (6.56, .05, .51, .69), (6.63, .06, .42, .49)), frame)
    for side in (-1, 1):
        if dress:
            model.beam("ivory", (.52, side * .31, 6.60), (.69, side * .53, 6.34), .105, frame)
        else:
            model.beam("ivory", (.46, side * .31, 6.62), (.665, side * .59, 6.13), .132, frame)
            model.beam(shirt, (.46, side * .24, 6.60), (.72, side * .235, 6.20), .211, frame)
    if not dress:
        for i in range(4):
            sphere(model, "ivory", (.71 + .067 * math.sin(i), .01, 4.65 + i * .41), (.055, .058, .061), frame)
        model.beam(shirt, (.692, -.58, 5.41), (.702, -.34, 5.41), .12, frame)

    if print_color:
        for band in range(6 if dress else 4):
            for petal_col in range(8):
                z = (3.21 if dress else 4.50) + band * .48 + rng.uniform(-.10, .10)
                angle = (petal_col + .5 * (band % 2)) * math.tau / 8
                radius_x = .74 + (.16 * max(4.2 - z, 0) if dress else 0)
                radius_y = 1.01 + (.24 * max(4.1 - z, 0) if dress else 0)
                centre = (radius_x * math.cos(angle), radius_y * math.sin(angle), z)
                flower = frame @ Matrix.Translation(centre) @ Matrix.Rotation(angle, 4, "Z")
                for petal in range(5):
                    a = petal * math.tau / 5
                    orientation = flower @ Matrix.Rotation(a, 4, "X")
                    sphere(model, print_color, (0, .085, 0), (.035, .104, .055), orientation)
                sphere(model, "mustard", (0, 0, 0), (.042, .049, .049), flower)


def accessory(model: Model, action: str, hand: Point, other: Point, frame: Matrix) -> None:
    x, y, z = hand
    if action == "tote" or action == "cooler":
        bag = "aqua" if action == "cooler" else "straw"
        lid = "ivory" if action == "cooler" else "leather"
        model.taper(bag, (x-.59, y-.45, z-1.38), (x+.61, y+.45, z-.41), (1.10, 1.10), frame)
        model.taper(lid, (x-.66, y-.51, z-.47), (x+.66, y+.51, z-.31), (.96, .92), frame)
        for side in (-1, 1):
            limb(model, lid, (x, y+side*.39, z-.59), hand, .066, .087, frame)
    elif action == "camera":
        y = (y + other[1]) / 2
        model.box("black", (x-.12, y-.46, z-.25), (x+.38, y+.46, z+.27), frame)
        lens = frame @ Matrix.Translation((x+.36, y, z+.014)) @ Matrix.Rotation(math.pi/2, 4, "Y")
        model.frustum("denim", (0, 0), 0, .24, .237, .224, 24, lens)
        model.frustum("lens", (0, 0), .24, .258, .154, .149, 24, lens)
        model.box("ivory", (x+.31, y-.36, z+.12), (x+.389, y-.21, z+.22), frame)
    elif action == "map":
        fold = frame @ Matrix.Translation((x+.07, 0, z+.1)) @ Matrix.Rotation(.32, 4, "Y")
        model.box("ivory", (-.43, -.75, -.04), (.43, .75, .04), fold)
        for s in (-1, 1):
            model.taper("mint", (-.34, s*.35-.14, .042), (.33, s*.35+.14, .051), (.98, .92), fold)
            model.beam("coral", (-.12, s*.62, .058), (.19, s*.08, .058), .074, fold)
    elif action == "umbrella" or action == "towel":
        roll = frame @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(-.48, 4, "Y")
        if action == "umbrella":
            model.frustum("coral", (0, 0), -.91, 2.33, .48, .10, 12, roll)
            model.frustum("ivory", (0, 0), -.23, .15, .406, .36, 12, roll)
            model.frustum("leather", (0, 0), -1.54, -.87, .095, .10, 16, roll)
        else:
            roll @= Matrix.Rotation(math.pi / 2, 4, "X")
            model.frustum("orchid", (0, 0), -.72, .72, .41, .40, 24, roll)
            for side in (-1, 1):
                model.frustum("ivory", (0, 0), side*.51-.059, side*.51+.059, .421, .421, 24, roll)
                model.frustum("rose", (0, 0), side*.73-.013, side*.73+.013, .31, .31, 24, roll)
    elif action == "pack":
        sphere(model, "russet", (-.89, 0, 5.34), (.49, .77, 1.0), frame)
        sphere(model, "straw", (-1.19, 0, 5.04), (.29, .64, .56), frame)
        for side in (-1, 1):
            model.beam("leather", (.68, side*.68, 6.18), (.69, side*.69, 4.91), .13, frame)


def visitor(
    model: Model, ground_x: float, depth: float, heading: float, wardrobe: int,
    action: str, stature: float, rng: random.Random,
) -> None:
    x = (depth - ground_x) * PIXEL
    y = (depth + ground_x) * PIXEL
    frame = (Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(heading), 4, "Z")
             @ Matrix.Scale(stature, 4))
    skin, _, shirt, _, _, hat = WARDROBE[wardrobe]
    clothing(model, wardrobe, rng.uniform(-.43, .56), frame, rng)
    head(model, wardrobe, frame, hat)
    elbow: Point = (.06, -1.35, 4.90)
    hand: Point = (.28, -1.43, 4.01)
    other: Point = (.04, 1.42, 4.07)
    far_elbow: Point = (-.02, 1.35, 5.02)
    if action == "wave":
        elbow, hand = (.24, -1.92, 6.33), (.46, -2.02, 7.47)
    elif action == "point":
        elbow, hand = (.77, -1.42, 5.75), (1.96, -1.79, 6.22)
    elif action in ("camera", "map"):
        z = 6.73 if action == "camera" else 4.87
        elbow, hand = (.67, -1.21, 5.39), (1.19, -.52, z)
        far_elbow, other = (.70, 1.29, 5.27), (1.14, .51, z)
    elif action in ("towel", "umbrella"):
        elbow, hand = (.21, -1.34, 5.12), (.92, -1.43, 5.02)
    for side, joint, palm in ((-1, elbow, hand), (1, far_elbow, other)):
        shoulder: Point = (.01, side*.86, 6.11)
        cuff = (.55 * joint[0], side*.86 + .55 * (joint[1] - side*.86), 6.11 + .55 * (joint[2] - 6.11))
        limb(model, shirt, shoulder, cuff, .43, .335, frame)
        limb(model, skin, cuff, joint, .267, .226, frame)
        limb(model, skin, joint, palm, .225, .157, frame)
        palm_axes = (.252, .175, .283) if action == "wave" and side == -1 else (.249, .207, .196)
        sphere(model, skin, palm, palm_axes, frame)
        if side == -1 and action == "wave":
            for finger in range(4):
                end = (palm[0] + finger*.097-.11, palm[1]-.01, palm[2]+.33+.065*math.sin(finger))
                limb(model, skin, palm, end, .075, .042, frame)
        if side == -1 and action == "point":
            limb(model, skin, palm, (palm[0]+.39, palm[1]-.06, palm[2]+.07), .115, .054, frame)
    accessory(model, action, hand, other, frame)


def render(index: int, directory: str) -> str:
    setup(24)
    palette()
    scene = bpy.context.scene
    assert scene and scene.camera
    camera = scene.camera.data
    assert isinstance(camera, bpy.types.Camera)
    camera.ortho_scale = SCALE * PIXEL
    camera.shift_y = .082
    scene.render.threads = 4
    scene.render.resolution_x = scene.render.resolution_y = CELL
    model = Model()
    rng = random.Random(index)
    for person in GROUPS[index]:
        visitor(model, *person, rng)
    model.finish({})
    path = str(Path(directory) / f"visitors-{index:02}.png")
    render_frame(path)
    return path


def main() -> None:
    assert len(GROUPS) == 2 * COLUMNS
    with TemporaryDirectory(prefix="holiday-visitors-") as directory:
        frames = [render(index, directory) for index in range(len(GROUPS))]
        save_sheet(frames, COLUMNS, ROOT / "art/island-visitors.webp")


if __name__ == "__main__":
    main()
