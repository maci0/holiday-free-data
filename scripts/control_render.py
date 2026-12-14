"""Bake controls, frames, title bars and walnut trim in Blender."""

import sys
from math import asin, cos, pi, sin
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import (
    MATERIALS,
    ROOT,
    Model,
    material,
    render_frame,
    save_sheet,
    save_webp,
    setup,
    socket,
)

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


def screw(m, x, y, z, radius, angle):
    m.frustum("gasket", (x, y), z - .09, z + .025, radius, radius * .96, 48)
    m.frustum("trim", (x, y), z, z + .09, radius * .91, radius * .79, 48)
    head = radius * .75
    m.frustum("gasket", (x, y), z + .08, z + .11, head, head, 48)
    # The two circular segments leave the drive slot open to its recessed floor.
    lip = asin(.19)
    frame = Matrix.Translation((x, y, z)) @ Matrix.Rotation(angle, 4, "Z")
    for side in (-1, 1):
        outline = [
            (side * head * cos(a), side * head * sin(a))
            for a in (lip + i * (pi - 2 * lip) / 48 for i in range(49))
        ]
        m.prism("fastener", outline, .104, .17, frame)


def extrusion(m, name, ends, section):
    m.loft(name, [[(x, y, z) for y, z in section] for x in ends])


def walnut(tint, vary, scale):
    material("walnut", tint, vary=vary, grain=.38)
    tree = MATERIALS["walnut"].node_tree
    assert tree
    wave = next(node for node in tree.nodes if node.type == "TEX_WAVE")
    assert isinstance(wave, bpy.types.ShaderNodeTexWave)
    wave.bands_direction = "Y"
    socket(wave.inputs, "Scale").default_value = scale
    socket(wave.inputs, "Distortion").default_value = 1.85
    socket(wave.inputs, "Detail Scale").default_value = .52
    mapping = socket(wave.inputs, "Vector").links[0].from_node
    assert isinstance(mapping, bpy.types.ShaderNodeVectorMath)
    socket(mapping.inputs, "Vector_001").default_value = (.022, .32, .15)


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
    brushed("fastener", "#d5d1c6", 0.59, 0.31)


def title_render(path, size=8192):
    """Convex enamel nameplate with a sunrise and two rows of wave filigree."""
    studio(size, size // 16, 256)
    brushed("violet", "#69188c", 0.32, 0.37)
    material("rays", "#ffe099", metal=0.48, rough=0.24, glow=0.14)
    material("sun", "#ffab37", metal=0.28, rough=0.29, glow=0.28)
    material("surf", "#dfa3ff", metal=0.38, rough=0.3)
    m = Model()
    ends = (-129, 129)
    extrusion(m, "violet", ends, [(8.05 * cos(i*pi/128), 2 * sin(i*pi/128)) for i in range(256)])
    for side in (-1, 1):
        extrusion(m, "gasket", ends, [(side*y, z) for y, z in (
            (7.22, .46), (7.29, .84), (7.45, 1.0), (7.84, .91), (8.06, .54), (8.06, -.2),
        )][::-side])
        extrusion(m, "trim", ends, [(side*y, z) for y, z in (
            (7.44, .82), (7.49, 1.04), (7.62, 1.11), (7.79, .96), (7.85, .73),
        )][::-side])
    for side in (-1,1):
        x = side * 92
        for i in range(13):
            a = (i + .5) * pi / 13
            length = 7.1 if i % 2 == 0 else 5.8
            m.beam("rays", (x + 4.1*cos(a), 4.1*sin(a)-1, 2.05),
                   (x + length*cos(a), length*sin(a)-1, 2.05), .64)
        for mat, z, top, r, end in (
            ("gasket", 1.7, 2.02, 3.9, 3.83),
            ("trim", 2.02, 2.26, 3.79, 3.63),
            ("rays", 2.26, 2.35, 3.59, 3.50),
            ("sun", 2.30, 2.52, 3.39, 3.06),
            ("sun", 2.52, 2.63, 3.06, 2.3),
        ):
            m.frustum(mat, (x, -1), z, top, r, end, 96)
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
            for y in (-5.72, 5.72):
                screw(m, x + direction * 30, y, 1.42, .61, direction * .68)
    m.finish({"trim":.1,"rays":.08})
    render_frame(path)


def render(name, path, size=2048):
    studio(size, size, 25)
    brushed("silver", "#cfd0cb", 0.36, 0.43)
    m = Model()
    m.box("gasket", (-13, -13, -1), (13, 13, 0))
    if name == "walnut":
        walnut("#875a34", .28, .42)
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
        profile(m, "gasket", [(.31, .01), (.38, .16), (.5, .2), (.61, .13)])
        profile(m, "silver", [(.45, .13), (.54, .36), (.67, .46), (.84, .51), (.97, .52),
                              (1.06, .48), (1.14, .37), (1.22, .24)])
        profile(m, "gasket", [(1.13, .24), (1.22, .24), (1.43, .17), (1.67, .17)])
        profile(m, "trim", [(1.21, .15), (1.28, .32), (1.37, .35), (1.45, .31), (1.52, .20)])
        if down:
            rim = [(1.49, .06), (1.55, .18), (1.68, .26), (1.81, .27), (1.92, .23), (2.22, .13)]
        else:
            rim = [(1.48, .24), (1.51, .46), (1.62, .64), (1.78, .71), (1.99, .97),
                   (2.19, 1.08), (2.36, 1.11)]
        inset, z = rim[-1]
        rise = -0.064 if down else 0.0 if panel else 0.105
        for j in range(1, 41):
            u = j / 41
            rim.append((inset + (12.45 - inset) * u, z + rise * (2 * u - u * u)))
        profile(m, name, rim)
        if panel:
            for x in (-9, 9):
                for y in (-9, 9):
                    screw(m, x, y, 1.11, .99, .64 if x * y > 0 else -.48)
    m.finish({})
    render_frame(path)


def rail_render(path, size=8192):
    studio(size, size // 256 * 10, 409.6)
    brushed("track", "#585661", 0.36, 0.52)
    brushed("steel", "#ccced3", 0.57, 0.29)
    brushed("channel", "#424149", 0.31, 0.54)
    m = Model()
    m.box("track", (-206, -9, -1), (206, 9, 0))
    ends = (-206, 206)
    for side in (-1, 1):
        for name, section in (
            ("channel", ((3.48, -.1), (3.48, .08), (4.2, .17), (5.55, .17), (5.7, -.1))),
            ("gasket", ((4.58, 0), (4.65, .29), (5.16, .85), (6.55, 1.02), (7.55, .8), (8.22, 0))),
            ("steel", ((5.47, .44), (5.62, 1.14), (5.95, 1.43), (6.32, 1.61), (6.95, 1.63),
                       (7.50, 1.42), (7.83, 1.07), (8.03, .64))),
            ("trim", ((4.47, .16), (4.56, .4), (4.82, .48), (4.96, .41), (5.03, .18))),
        ):
            extrusion(m, name, ends, [(side * y, z) for y, z in section[::-side]])
        for x in range(-198, 199, 36):
            screw(m, x, side * 3.98, .17, .53, side * .55)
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
    walnut("#784121", .32, .34)
    material("edge-veneer", "#60351f", vary=.13, grain=.75, rough=.43)
    m = Model()
    m.box("walnut", (-101, -13, -1), (49.8, 13, 0))
    for sign in (-1, 1):
        for mat, section in (
            ("edge-veneer", ((10.03, 0), (10.23, .11), (12.75, .29), (13, .24), (13, -.2))),
            ("trim", ((10.48, .1), (10.56, .21), (10.75, .22), (10.89, .12))),
            ("trim", ((11.83, .21), (11.97, .36), (12.29, .36), (12.43, .24))),
        ):
            extrusion(m, mat, (-101, 49.8), [(sign * y, z) for y, z in section[::-sign]])
        for x in range(-94, 49, 12):
            y = sign * 11.37
            m.prism("brass", [(x - 1, y), (x, y - .27), (x + 1, y), (x, y + .27)], .18, .24)
    for x in (62.5, 87.5):
        for mat, z, top, r, end in (
            ("gasket", 0, .34, 11.74, 11.68), ("trim", .34, .49, 11.66, 11.62),
            ("brass", .49, .72, 11.52, 11.41), ("gasket", .72, .81, 11.31, 11.29),
            ("trim", .81, 1.16, 11.28, 10.92), ("blued", 1.15, 1.25, 10.54, 10.46),
            ("trim", 1.22, 1.41, 8.85, 8.74), ("brass", 1.41, 1.58, 8.66, 8.53),
            ("blued", 1.58, 1.62, 8.16, 8.03),
        ):
            m.frustum(mat, (x, 0), z, top, r, end, 96)
        for i in range(60):
            frame = Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(i*pi/30, 4, "Z")
            m.prism("pearl" if i%5 == 0 else "trim",
                    [(8.94, 0), (9.33, -.15), (10.22 if i%5 == 0 else 9.73, 0), (9.33, .15)],
                    1.25, 1.44, frame)
    for i in range(8):
        frame = Matrix.Translation((62.5, 0, 0)) @ Matrix.Rotation(i*pi/4, 4, "Z")
        tip = 7.9 if i%2 == 0 else 5.65
        m.solid("cherry" if i == 2 else "pearl",
                [(0, 0, 3), (2.36, -1.12, 1.63), (tip, 0, 1.68)], [(0, 1, 2)], frame)
        m.solid("brass", [(0, 0, 3), (tip, 0, 1.68), (2.36, 1.12, 1.63)], [(0, 1, 2)], frame)
    m.frustum("trim", (62.5, 0), 2.52, 3.11, 1.4, 1.06, 64)
    m.frustum("pearl", (62.5, 0), 3.10, 3.24, .93, .71, 64)
    for i in range(24):
        frame = Matrix.Translation((87.5, 0, 0)) @ Matrix.Rotation(i*pi/12, 4, "Z")
        m.solid("brass", [(2, 0, 2), (7.86, -.96, 1.64), (7.67, 0, 2.69), (7.86, .96, 1.64)],
                [(0, 1, 2), (0, 2, 3)], frame)
    m.frustum("gasket", (87.5, 0), 2.25, 2.61, 4.59, 4.12, 96)
    m.frustum("brass", (87.5, 0), 2.52, 2.92, 4.16, 3.65, 96)
    m.frustum("trim", (87.5, 0), 2.92, 3.12, 3.65, 3.41, 96)
    m.frustum("pearl", (87.5, 0), 3.07, 3.43, 3.15, 2.41, 96)
    m.finish({"trim": .11, "brass": .04})
    render_frame(path)


def hardware_render(path, size=8192):
    studio(size, size // 4, 64)
    brushed("grip", "#c7cad1", 0.48, 0.34)
    brushed("slate", "#494354", 0.31, 0.44)
    m = Model()
    m.box("gasket", (16, -8, -1), (32, 8, 0))
    m.box("grip", (16.38, -7.62, 0), (31.62, 7.62, 1.36))
    m.box("gasket", (17.72, -6.24, 1.34), (30.28, 6.24, 1.66), part="thumb-seat")
    m.box("slate", (17.96, -5.97, 1.6), (30.04, 5.97, 1.76))
    for x in (18.7, 29.3):
        for y in (-5, 5):
            screw(m, x, y, 1.76, .51, -.58 if (x - 24) * y < 0 else .65)
    for x in (21, 24, 27):
        m.box("gasket", (x - .96, -4.88, 1.75), (x + .96, 4.88, 2.01), part="rib-seats")
        m.box("trim", (x - .82, -4.73, 1.87), (x + .82, 4.73, 2.64), part="ribs")
        for y in (-3.1, -1.55, 0, 1.55, 3.1):
            m.box("fastener", (x - .46, y - .13, 2.58), (x + .46, y + .13, 2.73), part="rib-treads")

    material("indigo", "#2445ad", rough=.55, grain=2.8)
    material("ruby", "#ed2746", rough=.53, grain=2.8)
    edges = {"grip": .60, "slate": .1, "ribs": .35, "rib-treads": .055, "indigo": .065, "ruby": .065}
    for x, name, color, field in (
        (-24, "first", "#ffbc19", "#994509"),
        (-8, "second", "#d8eaff", "#415878"),
        (8, "third", "#eb8443", "#752915"),
    ):
        brushed(name, color, 0.53, 0.25)
        brushed(field, field, 0.28, 0.51)
        for side, ribbon in ((-1, "indigo"), (1, "ruby")):
            z = .15 if side == 1 else 0
            for mat, offset, width, base, top in (
                (ribbon, 0, 1.92, z, z + .13),
                (name, -1.25, .16, z + .13, z + .18),
                (name, 1.25, .16, z + .13, z + .18),
                (ribbon, -1.74, .085, z + .12, z + .15),
                (ribbon, 1.74, .085, z + .12, z + .15),
            ):
                a = x + side * 3.68 + offset
                b = a - side * 3.1
                outline = [(b - width, 1), (b + width, 1), (a + width, 7.68), (a - width, 7.68)]
                m.prism(mat, outline, base, top)
        y = -1.91
        m.box("gasket", (x - 1.68, 3.32, .18), (x + 1.68, 4.38, .56), part="bail-seats")
        m.box(name, (x - 1.47, 3.44, .48), (x + 1.47, 4.23, .77), part=f"{name}-bail")
        edges[f"{name}-bail"] = .13
        for mat, z, end, r, top in (
            ("gasket", .30, .45, 5.86, 5.83),
            (name, .44, .58, 5.73, 5.71),
            (field, .58, .65, 5.64, 5.62),
            (name, .65, .86, 5.63, 5.45),
            (name, .86, 1.01, 5.42, 5.39),
            (name, 1.01, 1.17, 4.49, 4.24),
            (name, 1.17, 1.25, 4.19, 4.13),
            (field, 1.24, 1.30, 4.03, 3.96),
        ):
            m.frustum(mat, (x, y), z, end, r, top, 96)
        for i in range(48):
            a = i * pi / 24
            frame = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z")
            m.taper(name, (4.68, -.133, .99), (5.16, .133, 1.15), (.69, .48), m=frame)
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
