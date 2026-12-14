"""Bake controls, frames, title bars and walnut trim in Blender."""

from math import cos, pi, sin
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import MATERIALS, ROOT, Model, material, render_frame, save_sheet, save_webp, setup, socket

FACES = ("silver", "amber", "red", "dark-red", "steel", "gold", "panel", "walnut")


def profile(model, name, rings):
    # A constant centre of curvature keeps the corner highlights concentric.
    def ring(inset, z):
        radius = max(0.07, 2.64 - inset)
        center = 12.5 - inset - radius
        points = []
        for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(65):
                a = (i + j / 64) * pi / 2
                points.append((x * center + radius * cos(a), y * center + radius * sin(a), z))
        return points

    loops = [ring(inset, z) for inset, z in rings]
    # Open trims leave the recessed button face visible.
    n = len(loops[0])
    if rings[-1][0] > 10:
        model.loft(name, loops)
    else:
        faces = [
            (k + i, k + (i + 1) % n, k + (i + 1) % n + n, k + i + n)
            for k in range(0, n * (len(loops) - 1), n)
            for i in range(n)
        ]
        model.solid(name, [p for loop in loops for p in loop], faces, smooth=True)


def brushed(name, tint, metallic, rough):
    material(name, tint, vary=0.028, rough=rough, metal=metallic, grain=0.68)
    tree = MATERIALS[name].node_tree
    assert tree
    finish = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    for node in tree.nodes:
        if node.type == "MAP_RANGE":
            socket(node.inputs, "To Min").default_value = rough - 0.045
            socket(node.inputs, "To Max").default_value = rough + 0.045
    coords = next(n for n in tree.nodes if n.type == "TEX_COORD")
    stretch = tree.nodes.new("ShaderNodeVectorMath")
    assert isinstance(stretch, bpy.types.ShaderNodeVectorMath)
    stretch.operation = "MULTIPLY"
    socket(stretch.inputs, "Vector_001").default_value = (0.32, 21, 1)
    tree.links.new(coords.outputs["Object"], socket(stretch.inputs, "Vector"))
    scratches = tree.nodes.new("ShaderNodeTexNoise")
    socket(scratches.inputs, "Scale").default_value = 1.25
    socket(scratches.inputs, "Detail").default_value = 4
    tree.links.new(socket(stretch.outputs, "Vector"), scratches.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    socket(bump.inputs, "Distance").default_value = 0.009
    socket(bump.inputs, "Strength").default_value = 0.22
    tree.links.new(scratches.outputs["Fac"], bump.inputs["Height"])
    links = finish.inputs["Normal"].links
    assert links and links[0].from_socket
    tree.links.new(links[0].from_socket, bump.inputs["Normal"])
    tree.links.new(bump.outputs["Normal"], finish.inputs["Normal"])


def screw(m, x, y):
    for name, z, top, r, end in (
        ("gasket", 1.1, 1.19, 0.93, 0.91),
        ("trim", 1.19, 1.31, 0.81, 0.69),
        ("silver", 1.31, 1.34, 0.69, 0.68),
    ):
        m.frustum(name, (x, y), z, top, r, end, 96)
    slot = Matrix.Translation((x, y, 1.34)) @ Matrix.Rotation(0.64 if x * y > 0 else -0.48, 4, "Z")
    m.box("gasket", (-0.62, -0.098, 0), (0.62, 0.098, 0.02), slot)


def studio(width, height, span):
    setup(24)
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.camera.rotation_euler = (0, 0, 0)
    scene.camera.location = (0, 0, 100)
    scene.camera.data.ortho_scale = span
    scene.camera.data.shift_y = 0
    sun = next(obj for obj in scene.objects if obj.type == "LIGHT")
    sun.rotation_euler = Vector((-1, 1.52, 1.42)).to_track_quat("Z", "Y").to_euler()
    assert isinstance(sun.data, bpy.types.SunLight)
    sun.data.angle = 0.35
    material("gasket", "#393739", metal=0.15, rough=0.63)
    material("trim", "#dbbe87", metal=0.71, rough=0.27)


def title_render(path, size=8192):
    """Convex enamel nameplate with a sunrise and two rows of wave filigree."""
    studio(size, size // 16, 256)
    brushed("violet", "#69188c", 0.32, 0.37)
    material("rays", "#ffe099", metal=0.48, rough=0.24, glow=0.14)
    material("sun", "#ffab37", metal=0.28, rough=0.29, glow=0.28)
    material("surf", "#dfa3ff", metal=0.38, rough=0.3)
    m = Model()
    # Sweep the rounded cross section across the entire title.
    rings = [[(x, 8.05 * cos(i*pi/128), 2 * sin(i*pi/128)) for i in range(256)] for x in (-129,129)]
    m.loft("violet", rings)
    for y in (-7.55,7.55):
        m.box("trim", (-129,y-.16,.4), (129,y+.16,1.06))
    for side in (-1,1):
        x = side * 92
        for i in range(13):
            a = (i + .5) * pi / 13
            length = 7.1 if i % 2 == 0 else 5.8
            m.beam("rays", (x + 4.1*cos(a), 4.1*sin(a)-1, 2.05),
                   (x + length*cos(a), length*sin(a)-1, 2.05), .64)
        m.frustum("trim", (x,-1), 1.8,2.28,3.62,3.45,96)
        m.frustum("sun", (x,-1), 2.29,2.47,3.37,3.19,96)
        for tier in range(2):
            waves = []
            for i in range(513):
                u = i / 512
                t = 2*pi*u
                y = -2.35 - tier * 2.15 + .85*sin(3*t + tier*.86)
                r = .025 + (.6 - tier*.13) * sin(t/2)
                waves.append([(x + (u-.5)*(35-9*tier), y+r*cos(j*pi/16), 2.6+r*sin(j*pi/16)) for j in range(32)])
            m.loft("surf" if tier else "rays", waves)
        for direction in (-1,1):
            for i, length in enumerate((11,16,9)):
                start = x + direction*8.5
                m.beam("trim", (start, i*1.45, 2.1), (start + direction*length, i*1.45, 2.1), .8)
            m.frustum("rays", (x + direction*26.5,1.45), 1.95,2.44,1.37,1,4,turn=0)
    m.finish({"trim":.1,"rays":.08})
    render_frame(path)


def render(name, path, size=2048):
    studio(size, size, 25)
    brushed("silver", "#cfd0cb", 0.36, 0.43)
    m = Model()
    m.box("gasket", (-13, -13, -1), (13, 13, 0))
    if name == "walnut":
        material("walnut", "#875a34", vary=0.31, grain=0.42, rough=0.44)
        tree = MATERIALS["walnut"].node_tree
        assert tree
        wave = next(node for node in tree.nodes if node.type == "TEX_WAVE")
        assert isinstance(wave, bpy.types.ShaderNodeTexWave)
        wave.bands_direction = "Y"
        socket(wave.inputs, "Scale").default_value = 0.57
        m.box("walnut", (-13, -13, 0), (13, 13, 1))
    else:
        down = name in ("amber", "dark-red", "steel")
        panel = name == "panel"
        if name != "silver":
            tint = {
                "amber": "#e6aa55",
                "steel": "#aeaead",
                "gold": "#ffce70",
                "red": "#dd4226",
                "dark-red": "#ac2e17",
                "panel": "#c6c6c6",
            }[name]
            brushed(name, tint, 0.22 if "red" in name else 0.35, 0.53 if panel else 0.36)
        profile(m, "silver", [(0.38, 0.01), (0.41, 0.12), (0.57, 0.37), (0.86, 0.5), (1, 0.51), (1.23, 0.29)])
        profile(m, "gasket", [(1.02, 0.27), (1.13, 0.47), (1.39, 0.32), (1.66, 0.25)])
        profile(m, "trim", [(1.19, 0.08), (1.31, 0.37), (1.41, 0.41), (1.52, 0.31)])
        if down:
            rim = [(1.36, 0.03), (1.38, 0.08), (1.54, 0.25), (1.66, 0.29), (1.76, 0.26), (2.16, 0.13)]
        else:
            rim = [(1.36, 0.23), (1.4, 0.46), (1.47, 0.59), (1.99, 0.98), (2.16, 1.07), (2.35, 1.11)]
        inset, z = rim[-1]
        rise = -0.064 if down else 0.0 if panel else 0.105
        for j in range(1, 41):
            u = j / 41
            rim.append((inset + (12.45 - inset) * u, z + rise * (2 * u - u * u)))
        profile(m, name, rim)
        if panel:
            for x in (-9, 9):
                for y in (-9, 9):
                    screw(m, x, y)
    m.finish({})
    render_frame(path)


def rail_render(path, size=8192):
    studio(size, size // 256 * 10, 409.6)
    brushed("track", "#585661", 0.36, 0.52)
    brushed("steel", "#ccced3", 0.57, 0.29)
    m = Model()
    m.box("track", (-206, -9, -1), (206, 9, 0))
    for side in (-1, 1):
        for name, y, z, r in (("gasket", 6, 0, 1.75), ("steel", 6.85, 0.43, 1.19), ("trim", 4.85, 0.22, 0.35)):
            m.loft(
                name,
                [
                    [(x, side * y + r * cos(i * pi / 128), z + r * sin(i * pi / 128)) for i in range(256)]
                    for x in (-206, 206)
                ],
            )
    for x in range(-204, 205, 6):
        if x % 30:
            m.box("steel", (x - 0.42, -1, 0), (x + 0.42, 1, 0.14))
        else:
            m.prism("trim", [(x - 1.4, 0), (x, -2.9), (x + 1.4, 0), (x, 2.9)], 0, 0.22)
    m.finish({"steel": 0.06, "trim": 0.09})
    render_frame(path)


def marquetry_render(path, size=8192):
    """Six cells of walnut, one compass rose and one fluted pin."""
    studio(size, size // 8, 200)
    brushed("brass", "#ffcb61", .69, .26)
    brushed("blued", "#195366", .36, .29)
    material("pearl", "#fff2bc", rough=.23, metal=.27)
    material("cherry", "#ca3821", rough=.25)
    material("walnut", "#784121", vary=.37, grain=.44)
    tree = MATERIALS["walnut"].node_tree
    assert tree
    wave = next(n for n in tree.nodes if n.type == "TEX_WAVE")
    assert isinstance(wave, bpy.types.ShaderNodeTexWave)
    wave.bands_direction = "Y"
    socket(wave.inputs, "Scale").default_value = .27
    m = Model()
    m.box("walnut", (-101, -13, -1), (49.8, 13, 0))
    for sign in (-1, 1):
        y = sign*11.42
        m.box("gasket", (-101, y-.76, 0), (49.8, y+.76, .06))
        m.box("trim", (-101, y-.41, .05), (49.8, y+.41, .36))
    for x in (62.5, 87.5):
        for mat, z, top, r, end in (
            ("gasket", 0, .48, 11.74, 11.68), ("brass", .47, .95, 11.46, 11.31),
            ("trim", .95, 1.16, 11.31, 10.96), ("blued", 1.16, 1.25, 10.46, 10.38),
            ("brass", 1.25, 1.58, 8.72, 8.58), ("blued", 1.58, 1.62, 8.11, 8.06),
        ):
            m.frustum(mat, (x, 0), z, top, r, end, 192)
        for i in range(60):
            frame = Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(i*pi/30, 4, "Z")
            m.box("pearl" if i%5 == 0 else "trim", (8.98, -.11, 1.24),
                  (10.15 if i%5 == 0 else 9.61, .11, 1.46), frame)
    for i in range(8):
        frame = Matrix.Translation((62.5, 0, 0)) @ Matrix.Rotation(i*pi/4, 4, "Z")
        tip = 7.9 if i%2 == 0 else 5.65
        m.solid("cherry" if i == 2 else "pearl",
                [(0, 0, 3), (2.36, -1.12, 1.63), (tip, 0, 1.68)], [(0, 1, 2)], frame)
        m.solid("brass", [(0, 0, 3), (tip, 0, 1.68), (2.36, 1.12, 1.63)], [(0, 1, 2)], frame)
    m.frustum("brass", (62.5, 0), 2.52, 3.22, 1.4, .93, 64)
    for i in range(24):
        frame = Matrix.Translation((87.5, 0, 0)) @ Matrix.Rotation(i*pi/12, 4, "Z")
        m.solid("brass", [(2, 0, 2), (7.86, -.96, 1.64), (7.67, 0, 2.69), (7.86, .96, 1.64)],
                [(0, 1, 2), (0, 2, 3)], frame)
    m.frustum("brass", (87.5, 0), 1.62, 2.86, 4.55, 3.61, 96)
    m.frustum("pearl", (87.5, 0), 2.86, 3.42, 2.95, 2.41, 96)
    m.finish({"trim": .11, "brass": .04})
    render_frame(path)


def hardware_render(path, size=8192):
    studio(size, size // 4, 64)
    brushed("grip", "#c7cad1", 0.48, 0.34)
    brushed("slate", "#494354", 0.31, 0.44)
    m = Model()
    m.box("gasket", (16, -8, -1), (32, 8, 0))
    m.box("grip", (16.48, -7.52, 0), (31.52, 7.52, 1.36))
    m.box("slate", (18, -6, 1.35), (30, 6, 1.65))
    for x in (21, 24, 27):
        m.box("trim", (x - 0.84, -4.75, 1.62), (x + 0.84, 4.75, 2.66))

    material("indigo", "#2445ad", rough=0.55)
    material("ruby", "#ed2746", rough=0.53)
    edges = {"grip": 0.66, "slate": 0.15, "trim": 0.48, "indigo": 0.08, "ruby": 0.08}
    for x, name, color, field in (
        (-24, "first", "#ffbc19", "#994509"),
        (-8, "second", "#d8eaff", "#415878"),
        (8, "third", "#eb8443", "#752915"),
    ):
        brushed(name, color, 0.53, 0.25)
        brushed(field, field, 0.28, 0.51)
        edges[name] = 0.08
        for side, ribbon in ((-1, "indigo"), (1, "ruby")):

            def band(offset, width):
                a = x + side * 3.68 + offset
                b = a - side * 3.1
                return [(b - width, 1), (b + width, 1), (a + width, 7.68), (a - width, 7.68)]

            z = 0.15 if side == 1 else 0
            m.prism(ribbon, band(0, 1.92), z, z + 0.13)
            for margin in (-1.25, 1.25):
                m.prism(name, band(margin, 0.16), z + 0.13, z + 0.18)
        y = -1.91
        for mat, z, end, r, top in (
            ("gasket", 0.3, 0.47, 5.86, 5.86),
            (name, 0.47, 0.93, 5.71, 5.48),
            (name, 0.93, 1.17, 4.48, 4.21),
            (field, 1.17, 1.26, 4.04, 3.95),
        ):
            m.frustum(mat, (x, y), z, end, r, top, 256)
        for i in range(48):
            a = i * pi / 24
            m.frustum(name, (x + 4.95 * cos(a), y + 4.95 * sin(a)), 0.92, 1.12, 0.235, 0.15, 32)
        star = [(x - r * sin(i * pi / 5), y + r * cos(i * pi / 5)) for i, r in enumerate((3.78, 1.75) * 5)]
        m.prism(name, star, 1.25, 1.61)
        m.solid(name, [(u, v, 1.61) for u, v in star] + [(x, y, 2.46)], [(i, (i + 1) % 10, 10) for i in range(10)])
    m.finish(edges)
    render_frame(path)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="holiday-controls-") as directory:
        frames = []
        for name in FACES:
            path = Path(directory) / f"{name}.png"
            render(name, path)
            frames.append(str(path))
        save_sheet(frames, 4, ROOT / "art/control-materials.webp")
        title = Path(directory) / "title.png"
        title_render(title)
        save_webp(ROOT / "art/title-enamel.webp", str(title))
        for stem, draw in (("scroll-rail", rail_render), ("medals", hardware_render), ("marquetry", marquetry_render)):
            path = Path(directory) / f"{stem}.png"
            draw(path)
            save_webp(ROOT / f"art/{stem}.webp", str(path))
