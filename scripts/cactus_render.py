"""Render the flowering prickly pear with the resort's orthographic camera."""

from argparse import ArgumentParser
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from typing import cast

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import MATERIALS, Model, ROOT, linear, material, render_frame, save_webp, setup, socket

UP = Vector((0, 0, 1))
RIGHT = Vector((-1, 1, 0)).normalized()
FRONT = cast(Vector, RIGHT.cross(UP))
OUTPUT = ROOT / "art/cactus.webp"


def plant_point(x: float, y: float, z: float) -> Vector:
    return RIGHT * x + FRONT * y + UP * z


def skin(name: str, color: str) -> None:
    material(name, color, grain=1.55, vary=.58, rough=.41)
    tree = MATERIALS[name].node_tree
    assert tree is not None
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    coords = next(node for node in tree.nodes if node.type == "TEX_COORD")
    socket(shader.inputs, "Coat Weight").default_value = .22
    socket(shader.inputs, "Coat Roughness").default_value = .33

    # Fine pores sit over broader changes in surface relief.
    broad = next(node for node in tree.nodes if node.type == "BUMP")
    socket(broad.inputs, "Strength").default_value = .24
    socket(broad.inputs, "Distance").default_value = .075
    pores = tree.nodes.new("ShaderNodeTexNoise")
    socket(pores.inputs, "Scale").default_value = 31
    socket(pores.inputs, "Detail").default_value = 2.1
    tree.links.new(coords.outputs["Object"], pores.inputs["Vector"])
    fine = tree.nodes.new("ShaderNodeBump")
    socket(fine.inputs, "Strength").default_value = .32
    socket(fine.inputs, "Distance").default_value = .018
    tree.links.new(pores.outputs["Fac"], fine.inputs["Height"])
    tree.links.new(broad.outputs["Normal"], fine.inputs["Normal"])
    tree.links.new(fine.outputs["Normal"], shader.inputs["Normal"])
    tree.links.new(fine.outputs["Normal"], shader.inputs["Coat Normal"])


def petal_finish(name: str, base: str, middle: str, edge: str) -> None:
    material(name, middle, rough=.54, glow=.11)
    tree = MATERIALS[name].node_tree
    assert tree is not None
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    socket(shader.inputs, "Specular IOR Level").default_value = .32
    output = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL")
    coords = next(node for node in tree.nodes if node.type == "TEX_COORD")
    uv = coords.outputs["UV"]
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(uv, split.inputs["Vector"])

    gradient = next(node for node in tree.nodes if node.type == "VALTORGB")
    assert isinstance(gradient, bpy.types.ShaderNodeValToRGB) and gradient.color_ramp
    assert gradient.inputs is not None and gradient.outputs is not None
    gradient.color_ramp.elements[0].position = .10
    gradient.color_ramp.elements[0].color = linear(base)
    gradient.color_ramp.elements[1].position = .99
    gradient.color_ramp.elements[1].color = linear(edge)
    gradient.color_ramp.elements.new(.65).color = linear(middle)
    tree.links.new(split.outputs["X"], socket(gradient.inputs, "Fac"))

    stretch = tree.nodes.new("ShaderNodeVectorMath")
    assert isinstance(stretch, bpy.types.ShaderNodeVectorMath)
    stretch.operation = "MULTIPLY"
    assert stretch.inputs is not None and stretch.outputs is not None
    socket(stretch.inputs, "Vector_001").default_value = (4, 85, 1)
    tree.links.new(uv, stretch.inputs[0])
    fibers = next(node for node in tree.nodes if node.type == "TEX_NOISE")
    socket(fibers.inputs, "Scale").default_value = 1
    socket(fibers.inputs, "Detail").default_value = 2.4
    tree.links.new(stretch.outputs["Vector"], fibers.inputs["Vector"])
    relief = next(node for node in tree.nodes if node.type == "BUMP")
    socket(relief.inputs, "Strength").default_value = .27
    socket(relief.inputs, "Distance").default_value = .018

    transmitted = tree.nodes.new("ShaderNodeBsdfTranslucent")
    tree.links.new(gradient.outputs["Color"], transmitted.inputs["Color"])
    mix = tree.nodes.new("ShaderNodeMixShader")
    socket(mix.inputs, "Fac").default_value = .24
    tree.links.new(shader.outputs[0], mix.inputs[1])
    tree.links.new(transmitted.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], output.inputs["Surface"])


def cactus_materials() -> None:
    for name, color in (
        ("old-pad", "#1e5d39"), ("jade-pad", "#286f3b"), ("green-pad", "#448931"),
        ("lime-pad", "#699a35"), ("bud", "#9b9c40"), ("pedicel", "#68843a"),
    ):
        skin(name, color)
    material("areole", "#635338", grain=12, rough=.76, vary=.32)
    material("felt", "#c4a766", grain=26, rough=.84, vary=.63)
    material("dry-felt", "#b68e58", grain=28, rough=.82, vary=.62)
    material("spine", "#dcba70", grain=3.1, rough=.53, vary=.39)
    material("spine-tip", "#fae1a4", grain=4, rough=.43, vary=.24)
    material("new-spine", "#947446", grain=6, rough=.48, vary=.25)
    material("throat", "#d97011", grain=8, rough=.53, vary=.36)
    material("filament", "#f6b728", grain=26, rough=.45, vary=.25)
    material("anther", "#ffce39", grain=32, rough=.55, vary=.37, glow=.20)
    material("pollen", "#ffe18a", grain=51, rough=.73, vary=.39, glow=.13)
    material("stigma", "#f5db85", grain=23, rough=.44, vary=.26, glow=.12)
    for name, base, middle, edge in (
        ("sepal", "#436632", "#b73318", "#f4692e"),
        ("vermilion", "#af1917", "#ed241a", "#fa492b"),
        ("scarlet", "#971219", "#ef1a20", "#fa3a2c"),
        ("red", "#891020", "#d5191e", "#ef362e"),
        ("inner", "#e58922", "#ef3a1c", "#ff6531"),
        ("bud-petal", "#758337", "#b64a20", "#d35228"),
    ):
        petal_finish(name, base, middle, edge)


def curved_tube(
    model: Model, mat: str, points: list[Vector], radii: list[float], sides: int = 6,
) -> None:
    rings = []
    for i, (point, radius) in enumerate(zip(points, radii)):
        tangent = points[min(i + 1, len(points) - 1)] - points[max(0, i - 1)]
        frame = tangent.to_track_quat("Z", "Y")
        rings.append([
            point + frame @ Vector((radius * cos(a), radius * sin(a), 0))
            for a in (j * tau / sides for j in range(sides))
        ])
    model.loft(mat, rings)


def ellipsoid(model: Model, mat: str, center: Vector, axis: Vector, radii: tuple[float, float, float],
              sides: int = 10, rows: int = 8) -> None:
    frame = axis.to_track_quat("Z", "Y")
    rx, ry, rz = radii
    model.loft(mat, [
        [
            center + frame @ Vector((rx * sin(theta) * cos(a), ry * sin(theta) * sin(a), -rz * cos(theta)))
            for a in (j * tau / sides for j in range(sides))
        ]
        for theta in ((.002 + pi * k * .998 / rows) for k in range(rows + 1))
    ])


def areole(model: Model, rng: Random, point: Vector, normal: Vector, size: float, vigor: float) -> None:
    across = cast(Vector, normal.cross(UP)).normalized()
    along = cast(Vector, across.cross(normal))
    ellipsoid(model, "areole", point, normal, (size * 1.23, size, size * .46), 8, 5)
    dome = point + normal * size * .28
    felt = rng.choice(("felt", "felt", "dry-felt"))
    ellipsoid(model, felt, dome, normal, (size * .78, size * .66, size * .41), 8, 5)
    spin = rng.random() * tau
    for i in range(rng.randint(3, 7)):
        angle = spin + i * 2.39996
        spread = across * cos(angle) + along * sin(angle)
        length = size * rng.uniform(1.6, 4.8) * vigor
        root = dome + spread * size * .25
        mid = root + spread * length * .48 + normal * length * .34
        tip = root + spread * length * .89 + normal * length * rng.uniform(.24, .70)
        width = size * rng.uniform(.085, .16)
        mat = rng.choice(("spine", "spine", "spine-tip", "new-spine"))
        curved_tube(model, mat, [root, mid, tip],
                    [width, width * .53, width * .045], 5)
    for i in range(7):
        angle = spin + i * tau / 7
        spread = across * cos(angle) + along * sin(angle)
        root = dome + spread * size * .53
        tip = root + size * (spread * rng.uniform(.34, .73) + normal * rng.uniform(.35, .68))
        curved_tube(model, felt, [root, tip], [size * .09, size * .015], 4)


def pad(model: Model, rng: Random, mat: str, base: Vector, tip: Vector, width: float, depth: float,
        yaw: float, bend: float, vigor: float = 1, first: float = .001) -> None:
    long = (tip - base).normalized()
    cross = RIGHT * cos(yaw) + FRONT * sin(yaw)
    normal = cast(Vector, long.cross(cross)).normalized()
    cross = cast(Vector, normal.cross(long)).normalized()
    phase = rng.random() * tau

    def surface(t: float, angle: float) -> Vector:
        along = (1 - cos(t)) / 2
        bulge = sin(t) ** .83 * (.61 + .65 * along)
        breadth = width * bulge * (1 + .034 * sin(6 * t + phase) + .039 * cos(3 * angle + 4 * t))
        thickness = depth * sin(t) ** .72 * (1 - .36 * along)
        ripple = 1 + .044 * sin(14 * t + 3 * angle + phase) + .026 * cos(11 * t - 8 * angle)
        bow = sin(t) ** 2 * (normal * bend + cross * (.09 * sin(4 * t + phase)))
        return base.lerp(tip, along) + bow + cross * (breadth * cos(angle)) + normal * (thickness * sin(angle) * ripple)

    model.loft(mat, [
        [surface(t, j * tau / 64) for j in range(64)]
        for t in (first + k * (pi - .001 - first) / 46 for k in range(47))
    ])

    rows = max(7, round((tip - base).length / .70))
    for i in range(rows):
        start = max(.43, first + .09)
        latitude = start + i * (2.78 - start) / (rows - 1)
        count = max(4, round((width * 4 + depth * 1.2) * sin(latitude) / .56))
        for j in range(count):
            t = latitude + rng.uniform(-.056, .056)
            angle = (j + .46 * (i % 2) + rng.uniform(-.17, .17)) * tau / count
            point = surface(t, angle)
            tangent = surface(t + .006, angle) - surface(t - .006, angle)
            around = surface(t, angle + .006) - surface(t, angle - .006)
            outward = cast(Vector, around.cross(tangent)).normalized()
            size = rng.uniform(.049, .092) * (1.1 - .15 * t)
            edge = abs(cos(angle)) ** 5
            areole(model, rng, point, outward, size, vigor * (1 + .70 * edge))


def petal(model: Model, rng: Random, mat: str, base: Vector, axis: Vector, radial: Vector,
          length: float, width: float, height: float, pull: float) -> None:
    mesh = model.mesh(mat)
    uv = mesh.loops.layers.uv.verify()
    across = cast(Vector, axis.cross(radial))
    sway = rng.uniform(-.22, .22)
    phase = rng.random() * tau
    rows, cols = 22, 14
    previous = []
    for i in range(rows + 1):
        t = i / rows
        shape = max(.012, sin(pi * t**1.48) ** .76)
        silhouette = width * shape
        row = []
        for j in range(cols + 1):
            v = 2 * j / cols - 1
            waved = sin(17 * t + v * 10 + phase) * .07 + cos(7 * t - v * 12) * .045
            ruffle = abs(v) ** 2 * silhouette * (.30 + waved * 2.3)
            twist = silhouette * v * (.21 * sin(t * 3 + phase) + sway)
            rib = silhouette * (.025 * cos(v * 23) + .018 * cos(v * 41 + t * 4))
            advance = length * t + silhouette * (waved * v**2 - .14 * v**2)
            rise = height * sin(t * 1.45) + pull * t**4 + ruffle + twist + rib
            point = base + radial * advance + across * (silhouette * v + sway * t**2) + axis * rise
            row.append(mesh.verts.new(point.to_tuple()))
        if previous:
            for j in range(cols):
                face = mesh.faces.new((previous[j], row[j], row[j + 1], previous[j + 1]))
                face.smooth = True
                uvs = (((i - 1) / rows, j / cols), (t, j / cols),
                       (t, (j + 1) / cols), ((i - 1) / rows, (j + 1) / cols))
                for loop, texcoord in zip(face.loops, uvs):
                    loop[uv].uv = texcoord
        previous = row


def bloom(model: Model, rng: Random, root: Vector, axis: Vector, size: float) -> None:
    axis = axis.normalized()
    side = cast(Vector, axis.cross(UP)).normalized()
    up = cast(Vector, axis.cross(side))

    def radial(angle: float) -> Vector:
        return side * cos(angle) + up * sin(angle)

    # The fleshy receptacle links the flower to a pad and carries tapered sepals.
    bell = root + axis * size * .34
    ellipsoid(model, "pedicel", root + axis * size * .10, axis, (size * .22, size * .22, size * .34), 28)
    ellipsoid(model, "throat", bell, axis, (size * .30, size * .30, size * .13), 28)
    for i in range(10):
        direction = radial(i * tau / 10)
        petal(model, rng, "sepal", root + axis * size * .13 + direction * size * .10,
              axis, direction, size * rng.uniform(.45, .59), size * .142, size * .19, size * -.18)
        spot = root + axis * size * .20 + direction * size * .23
        areole(model, rng, spot, direction, size * .033, .82)

    phase = rng.random() * tau
    for count, span, width, height, curl in (
        (12, 1.00, .255, .28, -.22), (12, .83, .243, .37, -.20), (10, .61, .192, .38, -.15),
    ):
        phase += .29
        for j in range(count):
            direction = radial(phase + (j + rng.uniform(-.13, .13)) * tau / count)
            mat = rng.choice(("scarlet", "vermilion", "red", "scarlet")) if span > .7 else "inner"
            petal(model, rng, mat, bell + direction * size * (.12 + .09 * span), axis, direction,
                  size * span * rng.uniform(.89, 1.11), size * width * rng.uniform(.78, 1.09),
                  size * height * rng.uniform(.8, 1.24), size * curl * rng.uniform(.68, 1.33))

    for i in range(120):
        t = (i / 120) ** .55
        direction = radial(i * 2.39996)
        start = bell + direction * size * (.06 + .20 * t)
        end = bell + size * (direction * (.08 + .365 * t) + axis * rng.uniform(.21, .36))
        middle = start.lerp(end, .48) + axis * size * .029
        thick = size * rng.uniform(.008, .014)
        curved_tube(model, "filament", [start, middle, end], [thick, thick * .86, thick * .64])
        grain = size * rng.uniform(.020, .027)
        ellipsoid(model, "anther" if i % 4 else "pollen", end, end - middle,
                  (grain, grain * .75, grain * 1.75), 8, 6)

    head = bell + axis * size * .45
    curved_tube(model, "stigma", [bell, bell.lerp(head, .54), head], [size * .036, size * .028, size * .044], 12)
    for i in range(7):
        direction = radial(i * tau / 7)
        tip = head + size * (direction * .091 + axis * .032)
        ellipsoid(model, "stigma", head.lerp(tip, .60), tip - head,
                  (size * .024, size * .021, size * .059), 10, 8)


def bud(model: Model, rng: Random, root: Vector, axis: Vector, size: float) -> None:
    axis = axis.normalized()
    frame = axis.to_track_quat("Z", "Y")
    center = root + axis * size * .53
    ellipsoid(model, "bud", center, axis, (size * .31, size * .32, size * .63), 28)
    for i in range(11):
        angle = i * 2.39996
        direction = frame @ Vector((cos(angle), sin(angle), 0))
        t = (i / 10)
        base = root + axis * size * (.42 + t * .52) + direction * size * (.28 - t * .16)
        petal(model, rng, "bud-petal", base, axis, direction, size * .095, size * .13,
              size * (.41 - t * .19), -size * .01)


def prickly_pear(model: Model, rng: Random) -> None:
    pad(model, rng, "old-pad", plant_point(.08, 0, -.53), plant_point(-.80, -.22, 8.35),
        2.06, .84, -.16, .19, .90, first=.53)
    for mat, start, end, width, depth, yaw, bend, vigor in (
        ("jade-pad", (-.56, -.22, 5.52), (-4.99, -.64, 13.96), 2.00, .73, .14, -.22, 1.1),
        ("green-pad", (-.39, -.50, 6.08), (3.21, -1.10, 13.67), 2.11, .70, -.34, .27, 1),
        ("lime-pad", (2.97, -1.09, 12.19), (4.70, -1.69, 19.77), 1.69, .58, -.25, -.18, .86),
        ("jade-pad", (-1.35, -.03, 3.03), (-5.16, .67, 6.70), 1.43, .58, .28, .12, .87),
        ("green-pad", (.35, .37, 3.32), (4.42, 1.12, 7.44), 1.43, .49, .46, .15, 1.08),
        ("lime-pad", (-.42, .83, 6.28), (-.29, 1.81, 11.15), 1.14, .47, -.18, -.10, .82),
        ("green-pad", (-3.37, -.45, 9.87), (-6.45, -.29, 11.12), .94, .41, -.36, -.13, .76),
        ("lime-pad", (2.79, -1.15, 12.48), (.63, -1.62, 16.68), .75, .33, -.48, .11, .75),
    ):
        pad(model, rng, mat, plant_point(*start), plant_point(*end), width, depth, yaw, bend, vigor)

    bloom(model, rng, plant_point(-4.92, -.54, 13.51), plant_point(-.44, .82, .59), 2.07)
    bloom(model, rng, plant_point(4.62, -1.58, 19.27), plant_point(.30, .53, 1.0), 2.23)
    bloom(model, rng, plant_point(-.36, 1.86, 10.84), plant_point(.04, .99, .39), 1.86)
    bud(model, rng, plant_point(4.13, 1.09, 7.20), plant_point(.58, .30, .84), 1.40)
    bud(model, rng, plant_point(-6.20, -.28, 11.03), plant_point(-.49, .17, .94), 1.14)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=4096)
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    setup(args.samples)
    scene = bpy.context.scene
    assert scene and scene.camera
    camera = scene.camera
    data = camera.data
    assert isinstance(data, bpy.types.Camera)
    screen_up = camera.rotation_euler.to_matrix() @ Vector((0, 1, 0))
    camera.location += screen_up * 9.76
    data.ortho_scale = 22.4
    data.shift_y = 0
    scene.render.resolution_x = scene.render.resolution_y = args.size

    cactus_materials()
    model = Model()
    prickly_pear(model, Random(1996))
    model.finish({})
    with TemporaryDirectory() as tmp:
        frame = Path(tmp) / "cactus.png"
        render_frame(frame)
        if args.output.suffix.lower() == ".png":
            args.output.write_bytes(frame.read_bytes())
        else:
            save_webp(args.output, str(frame))


if __name__ == "__main__":
    main()
