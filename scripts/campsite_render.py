"""Render the ridge, dome and bell-tent layouts with the resort camera."""

from argparse import ArgumentParser
from itertools import pairwise
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from typing import Callable

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import MATERIALS, PIXEL, ROOT, Model, linear, material, render_frame, save_sheet, setup, socket

WIDTH, HEIGHT = 64, 32
OUTPUT = ROOT / "art/dune-campsite.webp"
Point = tuple[float, float, float]
Surface = Callable[[float, float], Point]


def finishes() -> None:
    for name, color, variation, roughness in (
        ("camp-grass", "#779447", .72, .93), ("camp-ground", "#a79a62", .63, .90),
        ("leaf-olive", "#718138", .50, .81), ("leaf-green", "#58763c", .48, .78),
        ("leaf-lime", "#adad52", .48, .77), ("heather", "#c08b91", .38, .69),
        ("wildflower", "#e5ce65", .40, .69), ("stone", "#a3997a", .43, .83),
        ("canvas-gold", "#ffdb26", .29, .77), ("canvas-ochre", "#dd641f", .38, .77),
        ("canvas-blue", "#249fe9", .33, .70), ("canvas-navy", "#174482", .40, .75),
        ("canvas-foam", "#abf5d5", .33, .67), ("canvas-teal", "#12aaa7", .32, .71),
        ("canvas-purple", "#9525d9", .29, .68), ("canvas-lilac", "#e189ff", .36, .69),
        ("webbing", "#fff1c7", .31, .78), ("dark-mesh", "#2b3731", .40, .87),
        ("metal-peg", "#9f9073", .31, .54), ("pole", "#a98454", .48, .78),
        ("coolbox", "#da4c35", .23, .57), ("coolbox-top", "#eae0c4", .23, .53),
        ("rolled-mat", "#ae6447", .39, .75), ("basket", "#bc8554", .28, .72),
    ):
        material(name, color, grain=13 if name.startswith("canvas") else 5, vary=variation, rough=roughness)
        if name.startswith("canvas"):
            fabric = MATERIALS[name].node_tree
            assert fabric is not None
            shader = next(node for node in fabric.nodes if node.type == "BSDF_PRINCIPLED")
            socket(shader.inputs, "Sheen Weight").default_value = .24
            socket(shader.inputs, "Sheen Roughness").default_value = .49
            bump = next(node for node in fabric.nodes if node.type == "BUMP")
            socket(bump.inputs, "Distance").default_value = .018
            socket(bump.inputs, "Strength").default_value = .32
    tree = MATERIALS["camp-grass"].node_tree
    assert tree is not None
    color = next(node for node in tree.nodes if node.type == "VALTORGB")
    assert isinstance(color, bpy.types.ShaderNodeValToRGB) and color.color_ramp
    color.color_ramp.elements[0].color = linear("#46552b")
    color.color_ramp.elements[0].position = .29
    color.color_ramp.elements[1].color = linear("#9db849")
    color.color_ramp.elements[1].position = .74
    color.color_ramp.elements.new(.47).color = linear("#639134")


def place(x: float, y: float, angle: float = 0) -> Matrix:
    return Matrix.Translation((x, y, .055)) @ Matrix.Rotation(angle, 4, "Z")


def surface(model: Model, name: str, shape: Surface, m: Matrix, *, steps: int = 24) -> None:
    points = [shape(i / steps, j / steps) for i in range(steps + 1) for j in range(steps + 1)]
    span = steps + 1
    faces = []
    for i in range(steps):
        for j in range(steps):
            k = i * span + j
            faces.append((k, k + span, k + span + 1, k + 1))
    model.solid(name, points, faces, m, True)


def cord(model: Model, mat: str, points: list[Point], thickness: float, m: Matrix) -> None:
    for a, b in pairwise(points):
        if a != b:
            model.beam(mat, a, b, thickness, m)


def tie(model: Model, a: Point, b: Point, m: Matrix) -> None:
    c = tuple(a[i] * .49 + b[i] * .51 for i in range(3))
    middle = (c[0], c[1], c[2] - .22)
    cord(model, "webbing", [a, middle, b], .055, m)
    x, y, z = b
    model.beam("metal-peg", (x + .11, y + .08, .02), (x, y, z + .15), .114, m)


def ridge(model: Model, m: Matrix, length: float, width: float, height: float, body: str, wall: str) -> None:
    """A shallow-walled ridge tent with sagging fly and open end flap."""
    for side in (-1, 1):
        def fly(u: float, v: float) -> Point:
            lengthwise = (2 * u - 1) * length
            hem = .52 + .07 * cos(5 * tau * u)
            sag = sin(pi * v) * (.16 + .28 * sin(pi * u))
            return (lengthwise, side * width * v,
                    hem + (height - hem) * (1 - v) - sag - .17 * sin(pi * u) * (1 - v))

        surface(model, body, fly, m)
        for u in (0, .30, .70, 1):
            cord(model, "webbing", [fly(u, j / 20) for j in range(21)], .077, m)
        cord(model, wall, [fly(j / 24, 1) for j in range(25)], .19, m)
        cord(model, "webbing", [fly(j / 24, .91) for j in range(25)], .092, m)
        for u in (.30, .70):
            x, y, z = fly(u, .99)
            model.beam(wall, (x, y, z-.24), (x, y, z+.18), .19, m)
        for u in (0, 1):
            x, y, z = fly(u, .98)
            tie(model, (x, y, z), (x + (u * 2 - 1) * .84, y + side * .78, .13), m)

    nose = length - .17
    tail = -length + .17
    model.solid(wall, [(tail, -width, .12), (tail, width, .12), (tail, 0, height)], [(0, 1, 2)], m)
    low = height * .08
    door_width = width * .47
    apex = height * .84
    model.solid("dark-mesh", [(nose-.055, -door_width, low), (nose-.055, door_width, low),
                             (nose-.055, 0, apex)], [(0, 1, 2)], m)
    for side in (-1, 1):
        model.solid(wall, [(nose, -side*.02, apex), (nose, side*width, .12),
                           (nose, side*door_width, low), (nose, side*width*.14, height*.57)],
                    [(0, 1, 2, 3)], m)
        cord(model, "webbing", [(nose, side*door_width, low), (nose, 0, apex)], .112, m)
        # Roll the doorway fabric back from the dark interior.
        model.beam(body, (nose+.02, side*width*.58, .24),
                   (nose+.08, side*width*.18, height*.55), .30, m)
    for y in (-door_width*.67, door_width*.67):
        model.beam("webbing", (nose+.07, y, .33), (nose+.07, y, .67), .076, m)
    model.beam("pole", (nose+.11, 0, .04), (nose+.11, 0, height+.33), .133, m)
    model.beam("pole", (tail-.11, 0, .04), (tail-.11, 0, height+.24), .133, m)
    tie(model, (nose+.14, 0, height+.19), (nose+1.56, -.09, .13), m)


def dome(model: Model, m: Matrix, radius: float, height: float) -> None:
    """Double-wall dome with contrasting sleeves, screened door and vestibule."""
    def shell(t: float, a: float) -> Point:
        rib = 1 + .031 * cos(4*a)
        return (radius * 1.09 * sin(t) * cos(a) * rib, radius * sin(t) * sin(a) * rib,
                .16 + height * cos(t) ** .86)

    for i in range(8):
        start = (i + .5) * tau / 8
        def panel(u: float, v: float) -> Point:
            return shell(.008 + (pi / 2 - .008) * u, start + v * tau / 8)
        mat = "canvas-teal" if i % 4 in (0, 3) else "canvas-foam"
        surface(model, mat, panel, m)
        cord(model, "webbing", [panel(j / 24, 0) for j in range(25)], .123, m)
        cord(model, "canvas-navy", [panel(.985, j / 16) for j in range(17)], .18, m)
    for a in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4):
        x, y, _ = shell(pi / 2, a)
        tie(model, (x*.92, y*.92, height*.44), (x*1.26, y*1.26, .15), m)

    frame: list[Point] = []
    for j in range(33):
        angle = pi * j / 32
        frame.append((radius*1.153, radius*.53*cos(angle), .16 + height*.69*sin(angle)))
    center: Point = (radius*1.154, 0, .17)
    model.solid("dark-mesh", [center, *frame], [(0, i, i+1) for i in range(1, len(frame))], m, True)
    cord(model, "webbing", frame, .18, m)
    model.beam("canvas-teal", frame[0], frame[-1], .21, m)
    model.beam("webbing", (radius*1.16, 0, .27), (radius*1.16, 0, height*.66), .096, m)
    model.beam("coolbox-top", (radius*1.17, 0, height*.39), (radius*1.17, .15, height*.34), .10, m)

    # The shallow vestibule projects in front of the separate screened inner door.
    def awning(u: float, v: float) -> Point:
        angle = pi * v
        return (radius * (.71 + .50*u), radius * (.66 - .025*u)*cos(angle),
                .32 + height*(.81 - u*.16)*sin(angle) - .25*sin(pi*u)*sin(angle))
    surface(model, "canvas-foam", awning, m)
    cord(model, "canvas-teal", [awning(1, j/24) for j in range(25)], .18, m)


def bell_tent(model: Model, m: Matrix, radius: float, height: float, phase: float) -> None:
    """Radial canvas panels tie into a scalloped hem and a visible laced entry."""
    panels = 8
    seam_angles = [phase + i * tau / panels for i in range(panels)]
    hem = .31
    def skin(t: float, angle: float) -> Point:
        flare = (.012 + .988 * t**.86)
        r = radius * flare * (1 + .073*cos((angle-phase)*panels)*sin(pi*t))
        return (r*cos(angle), r*sin(angle), height*(1-t) + hem - .24*sin(pi*t)**2)

    for index, start in enumerate(seam_angles):
        def panel(u: float, v: float) -> Point:
            return skin(u, start + v * tau / panels)
        cloth = "canvas-lilac" if index in (0, 1, 4, 6) else "canvas-purple"
        surface(model, cloth, panel, m)
        cord(model, "webbing", [panel(j/24, 0) for j in range(25)], .101, m)
        cord(model, "canvas-purple", [panel(1, j/12) for j in range(13)], .19, m)
        cord(model, "webbing", [panel(.88, j/12) for j in range(13)], .12, m)
        for v in (.14, .86):
            cord(model, "canvas-lilac", [panel(u, v) for u in (.89, .92, .95, .98)], .087, m)
        x, y, _ = skin(1, start)
        tie(model, skin(.91, start), (x*1.14, y*1.14, .14), m)
    for i in range(3):
        a = i*tau/3+.31
        model.beam("pole", (-.14*cos(a), -.14*sin(a), height-.7),
                   (.23*cos(a), .23*sin(a), height+.82), .137, m)
    cord(model, "webbing", [(.17*cos(a), .17*sin(a), height+.18)
                            for a in (j*tau/18 for j in range(19))], .086, m)
    def entry(u: float, v: float) -> Point:
        angle = (2*v-1)*.40*u**.65
        x, y, z = skin(.55 + .44*u, angle)
        return x+.11, y, z+.01

    surface(model, "dark-mesh", entry, m, steps=16)
    for side in (0, 1):
        cord(model, "webbing", [entry(j/16, side) for j in range(17)], .106, m)
    cord(model, "canvas-purple", [entry(1, j/16) for j in range(17)], .133, m)


def grassland(model: Model, rng: Random, paths: tuple[tuple[float,float,float,float], ...]) -> None:
    edge = 15.33
    ground = [(-edge, -edge, 0), (edge, -edge, 0), (edge, edge, 0), (-edge, edge, 0)]
    model.solid("camp-grass", ground, [(0, 1, 2, 3)])
    for x, y, rx, ry in paths:
        points = [(x, y, .021)]
        for i in range(48):
            a = i*tau/48
            r = 1 + .095*sin(5*a) + .05*cos(9*a)
            points.append((x+rx*cos(a)*r, y+ry*sin(a)*r, .021))
        model.solid("camp-ground", points, [(0, i + 1, (i + 1)%48 + 1) for i in range(48)])

    for i in range(390):
        x, y = rng.uniform(-15.16, 15.16), rng.uniform(-15.16, 15.16)
        if any(((x-px)/rx)**2 + ((y-py)/ry)**2 < .94 for px, py, rx, ry in paths):
            continue
        mat = rng.choice(("leaf-lime", "leaf-green", "leaf-green", "leaf-olive"))
        length = rng.uniform(.16, .55)
        for j in range(6):
            a = rng.random()*tau
            dx, dy = cos(a), sin(a)
            h = length*rng.uniform(.41, 1.34)
            width = h*rng.uniform(.10, .17)
            model.solid(mat, [(x-width*dy, y+width*dx, .023), (x+width*dy, y-width*dx, .026),
                              (x+h*.37*dx, y+h*.37*dy, h*.71), (x+h*.72*dx, y+h*.72*dy, h)],
                        [(0,1,2), (1,3,2)], smooth=True)
        if i % 8 == 0:
            mat = "wildflower" if i % 3 else "heather"
            for j in range(3):
                xx, yy = x+.16*cos(j*tau/3), y+.16*sin(j*tau/3)
                model.frustum(mat, (xx, yy), length*.69, length*.79, .14, .071, 7)
    for i in range(18):
        x,y = rng.uniform(-14.7,14.7), rng.uniform(-14.7,14.7)
        radius = rng.uniform(.12,.53)
        model.frustum("stone", (x,y), .005, radius*.34, radius, radius*.54, 7)


def picnic(model: Model, x: float, y: float, angle: float) -> None:
    m = place(x, y, angle)
    model.box("coolbox", (-1.14,-.76,0), (1.14,.76,1.29), m)
    model.box("coolbox-top", (-1.23,-.84,1.28), (1.23,.84,1.55), m)
    model.beam("dark-mesh", (-.52,-.80,.98), (.52,-.80,.98), .158, m)
    for x in (-.83, .83):
        model.box("metal-peg", (x-.13, -.86, 1.10), (x+.13, -.73, 1.43), m)
    for x in (-.82, -.41, 0, .41, .82):
        model.beam("coolbox", (x, -.766, .17), (x, -.784, .69), .075, m)
    roll = m @ Matrix.Translation((-.12, -1.80, .33)) @ Matrix.Rotation(pi/2,4,"Y")
    model.frustum("rolled-mat", (0,0), -1.14, 1.14, .31, .31, 18, roll)
    for z in (-.70,.70):
        model.frustum("webbing", (0,0), z-.08, z+.08, .327, .327, 16, roll)


def campsite(model: Model, index: int) -> None:
    paths = (
        ((6.5,-4.5,6.0,5.0), (-4.3,5.5,5.6,4.8), (8.7,5.5,4.3,2.6)),
        ((-.7,.18,6.7,7.0), (7.4,5.1,5.5,3.5)),
        ((5.3,-6.4,5.4,4.6), (-3.7,4.4,6.3,5.7), (5.1,5.7,4.3,2.8)),
    )
    grassland(model, Random(877+index), paths[index])
    if index == 0:
        ridge(model, place(6.1,-3.8,.16), 5.15, 4.15, 6.0, "canvas-gold", "canvas-ochre")
        ridge(model, place(-4.4,5.5,.28), 3.8, 3.65, 4.05, "canvas-blue", "canvas-navy")
        picnic(model, 7.1,5.5,.17)
    elif index == 1:
        dome(model, place(-.7,.1,.54), 6.0, 7.15)
        picnic(model, 5.5,7.0,-.23)
    else:
        bell_tent(model, place(5.6,-6.0,.5), 4.3, 7.7, -.38)
        bell_tent(model, place(-3.8,4.5,.5), 5.45, 11.3, -.32)
        picnic(model, 7.2,4.8,.46)


def render_campsites(output: Path = OUTPUT, *, scale: int = 24, samples: int = 64) -> None:
    with TemporaryDirectory(prefix="holiday-campsite-") as tmp:
        frames = []
        for index in range(3):
            setup(samples)
            scene = bpy.context.scene
            assert scene and scene.camera
            camera = scene.camera.data
            assert isinstance(camera, bpy.types.Camera)
            camera.ortho_scale = WIDTH*PIXEL
            camera.shift_y = 0
            scene.render.resolution_x = WIDTH * scale
            scene.render.resolution_y = HEIGHT * scale
            finishes()
            model = Model()
            campsite(model, index)
            model.finish({"coolbox": .12, "coolbox-top": .093})
            frame = Path(tmp) / f"camp-{index + 1}.png"
            render_frame(frame)
            frames.append(str(frame))
        save_sheet(frames, 3, output)



def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=int, default=24)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    render_campsites(args.output, scale=args.scale, samples=args.samples)


if __name__ == "__main__":
    main()
