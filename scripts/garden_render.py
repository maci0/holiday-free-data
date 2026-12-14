"""Render the sports and garden sprites in Blender using the landmark camera."""

import math
import random
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import IDENTITY, MATERIALS, PIXEL, ROOT, SCALE, Model, lantern, material, planting, render_frame, save_webp, setup, socket, sphere


def sprite_scene(width: int, height: int, origin: int) -> bpy.types.Scene:
    setup()
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.render.resolution_x = width * SCALE
    scene.render.resolution_y = height * SCALE
    scene.camera.data.ortho_scale = width * PIXEL
    scene.camera.data.shift_y = (origin - height / 2) / width
    return scene


def water(name: str, color: str, shimmer: float) -> None:
    """Broken sunlight on the pool floor, independent of the surface ripples."""
    material(name, color, vary=.47, grain=.5, rough=.23)
    tree = MATERIALS[name].node_tree
    assert tree is not None
    noise = next(node for node in tree.nodes if node.type == "TEX_NOISE")
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    cells = tree.nodes.new("ShaderNodeTexVoronoi")
    assert isinstance(cells, bpy.types.ShaderNodeTexVoronoi)
    cells.feature = "DISTANCE_TO_EDGE"
    cells.voronoi_dimensions = "2D"
    socket(cells.inputs, "Scale").default_value = .4
    tree.links.new(noise.outputs["Color"], socket(cells.inputs, "Vector"))
    light = tree.nodes.new("ShaderNodeMapRange")
    socket(light.inputs, "From Max").default_value = .055
    socket(light.inputs, "To Min").default_value = shimmer
    socket(light.inputs, "To Max").default_value = 0
    tree.links.new(socket(cells.outputs, "Distance"), light.inputs["Value"])
    socket(shader.inputs, "Emission Color").default_value = (.38, 1, .92, 1)
    tree.links.new(light.outputs["Result"], shader.inputs["Emission Strength"])


def umbrella(m: Model, x: float, y: float, fabric: str, base: float = 0) -> None:
    m.frustum("teak", (x, y), base + 0.1, base + 4, 0.14, 0.10, 8)
    m.frustum("ivory", (x, y), base + 4.05, base + 4.5, 0.25, 0.13, 10)
    for i in range(10):
        points = []
        faces = []
        for row in range(10):
            r = min(row, 8)/8
            for j in range(11):
                a = (i + j/10)*math.pi/5
                scallop = math.sin(j*math.pi/10)
                drop = .22+.34*scallop if row == 9 else 0
                z = base+4.31-.56*r-.65*r*r-.13*r*scallop-drop
                reach = (.055+2.845*r)*(1-.043*scallop)
                points.append((x+reach*math.cos(a), y+reach*math.sin(a), z))
                if j and row:
                    n = len(points)-1
                    faces.append((n-12, n-1, n, n-11))
        mat = fabric if i%2 else "ivory"
        m.solid(mat, points, faces, smooth=True, part="cloth-"+mat)
        for k in range(0, 88, 11):
            m.beam("ivory", points[k], points[k+11], .066)
        m.beam("teak", (x, y, base+2.65), points[55], .07)


def bench(m: Model, x: float, y: float, angle: float) -> None:
    turn = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(angle, 4, "Z")
    for side in (-2, 2):
        for y in (-.73, .73):
            m.beam("bronze", (side, y, .1), (side, y*.79, 1.46), .32, turn)
            m.box("bronze", (side-.24, y-.21, .07), (side+.24, y+.21, .22), turn)
        m.beam("bronze", (side, -.62, 1.25), (side, -.99, 2.75), .32, turn)
        m.beam("bronze", (side, -.93, 2.19), (side, .52, 2.19), .26, turn)
    for i in range(3):
        m.box("teak", (-2.8, -0.9 + i * 0.65, 1.3), (2.8, -0.36 + i * 0.65, 1.55), turn)
    for z in (1.82, 2.18, 2.54):
        y = -.7 - (z-1.8)*.27
        m.box("teak", (-2.8, y-.17, z), (2.8, y+.06, z+.27), turn)


def pool(m: Model, x: float, y: float, w: float, h: float, lanes: int) -> None:
    if "steel" not in MATERIALS:
        material("steel", "#a8c7c5", metal=.75, rough=.28)
    m.box("paving", (x - 2, y - 2, 0), (x + w + 2, y + h + 2, 0.19))
    m.box("ivory", (x - 0.75, y - 0.75, 0.17), (x + w + 0.75, y + h + 0.75, 0.44))
    m.box("depth", (x, y, 0.42), (x + w, y + h, 0.47))
    m.box("pool", (x + 0.6, y + 0.6, 0.46), (x + w - 0.6, y + h - 0.6, 0.5))
    # Stone coping sits above a blue mosaic band at the waterline.
    for ox, oy, length, angle in ((x, y, w, 0), (x+w, y+h, w, math.pi),
                                 (x+w, y, h, math.pi/2), (x, y+h, h, -math.pi/2)):
        wall = Matrix.Translation((ox, oy, 0)) @ Matrix.Rotation(angle, 4, "Z")
        for i in range(0, round(length), 2):
            m.box("coping", (i+.045, -.82, .40), (min(i+2, length)-.045, .01, .62), wall)
            for j in range(i*3, min(i+2, round(length))*3):
                start = j/3
                mat = ("aqua", "blue", "ivory")[(j*j + j//3) % 3]
                m.box(mat, (start+.025, .025, .49), (start+.308, .56, .53), wall)
    for row in range(1, lanes):
        for i in range(int(w) - 1):
            color = "coral" if i < 3 or i > w - 5 else ("ivory" if i % 2 else "aqua")
            m.frustum(color, (x + 0.9 + i, y + h * row / lanes), 0.5, 0.78, 0.35, 0.28, 16)
    for i in range(lanes):
        at = y + (i + 0.5) * h / lanes
        m.box("ivory", (x - 1.25, at - 0.72, 0.3), (x + 0.18, at + 0.72, 1.15))
        m.box("blue", (x - 1.25, at - 0.72, 1.15), (x + 0.18, at + 0.72, 1.32))
        m.box("lane", (x + 2, at - .17, .5), (x + w - 2, at + .17, .52))
        for end in (x + 2, x + w - 2):
            m.box("lane", (end - .18, at - 1.15, .5), (end + .18, at + 1.15, .53))
    for entry in (x + w - 3.6, x + 4):
        for at in (entry, entry + 1.65):
            rail = [(at, y+h-1.0, .5), (at, y+h-.95, 1.82),
                    (at, y+h-.78, 2.36), (at, y+h-.32, 2.61),
                    (at, y+h+.25, 2.58), (at, y+h+.74, 2.26), (at, y+h+.81, .59)]
            for lo, hi in zip(rail, rail[1:]):
                m.beam("steel", lo, hi, .23)
            m.frustum("steel", (at, y+h+.81), .58, .71, .32, .30, 16)
        for z in (.7, 1.03, 1.36):
            m.beam("steel", (entry, y+h-.99, z), (entry+1.65, y+h-.99, z), .19)


def tennis(m: Model, x: float, y: float, w: float, h: float, surface: str) -> None:
    m.box("path", (x - 1, y - 1, 0), (x + w + 1, y + h + 1, 0.14))
    m.box("court-sand" if surface == "sand" and "court-sand" in MATERIALS else surface, (x, y, 0.1), (x+w, y+h, .25))
    center = y + h / 2
    for j in (y + 1.8, y + h - 1.8):
        m.box("ivory", (x + 1.5, j - 0.21, 0.25), (x + w - 1.5, j + 0.21, 0.29))
    for j in (x + 1.5, x + w - 1.5):
        m.box("ivory", (j - 0.21, y + 1.6, 0.26), (j + 0.21, y + h - 1.6, 0.3))
    if surface != "sand":
        for j in (y + h * .26, y + h * .74):
            m.box("ivory", (x + 3, j - .18, .25), (x + w - 3, j + .18, .29))
        for j in (x + 3, x + w - 3):
            m.box("ivory", (j - .18, y + 1.8, .25), (j + .18, y + h - 1.8, .29))
        m.box("ivory", (x+w/2-.18, y+h*.26, .25), (x+w/2+.18, y+h*.74, .29))
        # Backstop nets are open at both sidelines.
        for end in (y-.7, y+h+.7):
            for j in range(1, int(w)):
                m.beam("copperdark", (x+j, end, .18), (x+j, end, 4), .046)
            for j in range(5):
                m.frustum("bronze", (x+w*j/4, end), 0, 4.2, .16, .13, 8)
            for z in (1, 2, 3, 4):
                m.beam("copperdark", (x, end, z), (x+w, end, z), .13 if z < 4 else .27)
    for j in (x + 0.3, x + w - 0.3):
        m.frustum("bronze", (j, center), 0.2, 2.9, 0.24, 0.2, 8)
    for i in range(1, int(w)):
        m.beam("bronze", (x + i, center, 0.38), (x + i, center, 2.4), 0.1)
    for i in range(1, int(w), 2):
        m.beam("copperdark", (x+i-.5, center, .46), (x+i+.5, center, 2.38), .057)
        m.beam("copperdark", (x+i+.5, center, .46), (x+i-.5, center, 2.38), .057)
    for z in (0.55, 1.2, 1.85, 2.42):
        m.beam(
            "ivory" if z > 2 else "bronze",
            (x + 0.3, center, z),
            (x + w - 0.3, center, z),
            0.32 if z > 2 else 0.12,
        )


def pavilion(m: Model) -> None:
    from resort_render import pantiles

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
    pantiles(m, "tile", 11.6, 11.6, 3.7, 0, Matrix.Translation((0, 0, 6.9)), terrace=5.22)
    pantiles(m, "blue", 5.5, 5.5, 2.9, 0, Matrix.Translation((0, 0, 12.3)), terrace=.33)
    for turn in range(4):
        face = Matrix.Rotation(turn * math.pi/2, 4, "Z")
        m.box("glass", (4.5, -3.7, 10.8), (4.6, 3.7, 12.1), face)
        for i in range(-3, 4):
            m.box("ivory", (4.55, i-.12, 10.8), (4.68, i+.12, 12.1), face)
        for i in range(-10, 11, 2):
            m.box("ivory" if i%4 else "coral", (11.3, i-1, 5.9), (11.6, i+1, 6.88), face)
        for i in (-9, 9):
            m.beam("teak", (9, i, 4), (9, i*.72, 6.3), .5, face)
            m.box("coping", (8.36, i-.62, 5.76), (9.64, i+.62, 6.14), face)
        for end in (-1, 1):
            for i in range(3, 10, 2):
                y = end*i
                m.box("teak", (10.08, y-.12, .48), (10.32, y+.12, 2.58), face)
            lo, hi = sorted((end*3, end*9))
            m.box("teak", (9.97, lo, 2.51), (10.43, hi, 2.78), face)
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
        m.box("deck", (7, -26, 0), (26, 4, .18))
        for y in range(-25, 4):
            m.box("teak", (7, y, .18), (26, y+.07, .2))
        for y in (-22, -11, 0):
            umbrella(m, 13, y, "coral")
            for dy in (-2.1, 2.1):
                at = y + dy
                for edge in (at-.9, at+.9):
                    m.beam("teak", (16, edge, .66), (21.9, edge, .66), .24)
                    m.beam("teak", (21.9, edge, .66), (24, edge, 1.98), .24)
                    for x in (16.4, 21.9):
                        m.beam("teak", (x, edge, .18), (x, edge, .68), .25)
                for i in range(18):
                    x = 16+i*.45
                    z = .70 + max(x-21.9, 0)*.63
                    m.box("ivory" if i % 4 < 2 else "aqua", (x, at-.82, z),
                          (x+.42, at+.82, z+.16))
        for y in range(-23, 25, 8):
            planting(m, 1, y, 1.9, 0)
    elif kind == 65:
        tennis(m, -24, -27, 17, 54, "blue")
        tennis(m, 7, -27, 17, 54, "clay")
        m.box("paving", (-3, -30, 0), (3, 30, .1))
        for y in (-21, -8, 8, 21):
            bench(m, 0, y, math.copysign(math.pi / 2, y))
            umbrella(m, -2 if y > 0 else 2, y, "coral" if y > 0 else "blue")
        for x in (-15, 15):
            for i in (-4, 0, 4):
                m.frustum("bronze", (x+i, -30), 0, 8, .25, .2, 8)
                m.box("slate", (x+i-1.6, -30.4, 7.6), (x+i+1.6, -29.7, 9.3))
                for j in (-1, 0, 1):
                    m.box("lamp", (x+i+j-.36, -29.7, 8), (x+i+j+.36, -29.5, 8.9))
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
    sphere(m, mat, center, axes, IDENTITY, part)


def blossom(m: Model, mat: str, x: float, y: float, z: float, angle: float, radius: float) -> None:
    for petal in range(5):
        t = angle + petal*math.tau/5
        dx, dy = math.cos(t)*radius, math.sin(t)*radius
        points = [(x, y, z), (x+.45*dx-.32*dy, y+.45*dy+.32*dx, z+.12),
                  (x+.64*dx, y+.64*dy, z+.19), (x+.45*dx+.32*dy, y+.45*dy-.32*dx, z+.12),
                  (x+.92*dx-.28*dy, y+.92*dy+.28*dx, z+.34),
                  (x+1.08*dx, y+1.08*dy, z+.52),
                  (x+.92*dx+.28*dy, y+.92*dy-.28*dx, z+.34)]
        m.solid(mat, points, [(0, 2, 1), (0, 3, 2), (1, 2, 4), (2, 3, 6),
                             (2, 5, 4), (2, 6, 5)], smooth=True)
    m.frustum("pollen", (x, y), z+.02, z+.24, radius*.27, radius*.21, 12)


def footbridge(m: Model) -> None:
    # The deck rises from both paths so the red handrails read against the water.
    for x in range(-39, 39):
        z = .35 + 5 * math.cos((x+.5) * math.pi/78)
        m.box("deck", (x, -22, z-.43), (x+.94, -16, z))
    for y in (-21.8, -16.2):
        for x in range(-39, 40, 6):
            z = .35 + 5 * math.cos(x * math.pi/78)
            m.frustum("teak", (x, y), 0, z+.1, .56, .46, 8)
            m.frustum("vermilion", (x, y), z, z+3.2, .36, .33, 8)
            m.frustum("gold", (x, y), z+3.2, z+3.75, .48, .18, 8)
            if x < 39:
                end = .35 + 5 * math.cos((x+6) * math.pi/78)
                for dz, width in ((-.45, .95), (1.3, .23), (2.8, .58)):
                    m.beam("vermilion", (x, y, z+dz), (x+6, y, end+dz), width)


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
            m.box("leaf", (x-14, y-14, 0), (x+14, y+14, 1.28))
            for side in range(4):
                edge = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(side*math.pi/2, 4, "Z")
                for i in range(-16, 16, 2):
                    m.box("coping", (i+.04, 14, 0), (i+1.96, 16, .45), edge)
                    u, v, _ = edge @ Vector((i+.8, 14.5, 0))
                    planting(m, u, v, .92, .36)
            for k in range(8):
                t = math.tau * k / 8
                for n in range(15):
                    a = t + rng.uniform(-0.28, 0.28)
                    r = rng.uniform(3, 12) * (1.14 if k % 2 else 1.0)
                    u, v = x+r*math.cos(a), y+r*math.sin(a)
                    blossom(m, "ivory" if n%7 == 0 else bloom, u, v,
                            rng.uniform(1.36, 1.9), a, rng.uniform(.86, 1.37))
            planting(m, x, y, 3.4, 1.65)
            for i in (-13, 13):
                for j in (-13, 13):
                    u, v = x+i, y+j
                    m.frustum("terracotta", (u, v), .45, 1.78, .94, 1.18, 16)
                    m.frustum("coping", (u, v), 1.69, 1.91, 1.26, 1.26, 16)
                    for z, radius in ((1.55, 1.8), (2.77, 1.44), (3.81, 1.05), (4.65, .72)):
                        planting(m, u, v, radius, z)
        m.frustum("paving", (0, 0), 0, 0.33, 14, 14, 40)
        m.frustum("ivory", (0, 0), 0.3, 1.67, 10, 10.4, 48)
        m.frustum("pool", (0, 0), 1.65, 1.77, 9.72, 9.72, 48)
        for i in range(48):
            f0, f1 = i*math.tau/48+.009, (i+1)*math.tau/48-.009
            lip = [(r*math.cos(t), r*math.sin(t)) for r, t in
                   ((9.65, f0), (10.6, f0), (10.6, f1), (9.65, f1))]
            m.prism("coping", lip, 1.63, 1.98)
            t = (f0+f1)/2
            m.frustum("ivory", (9.95*math.cos(t), 9.95*math.sin(t)), .45, 1.71, .30, .41, 12)
        m.frustum("ivory", (0, 0), 1.7, 10, 2, 0.7, 24)
        for k in range(8):
            t = math.tau*k/8
            jet = [((8.7-.53*i)*math.cos(t), (8.7-.53*i)*math.sin(t), 1.8+1.72*i-.135*i*i)
                   for i in (j/4 for j in range(41))]
            for start, end in zip(jet, jet[1:]):
                m.beam("foam", start, end, .23)
        for z, r in ((5, 5.7), (9, 3.2)):
            m.frustum("gold", (0, 0), z-.28, z-.12, r-.18, r+.06, 64)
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
        footbridge(m)
        for i in range(27):
            x, y = rng.uniform(-22, 22), rng.uniform(-25, 25)
            if x*x+y*y < 22**2:
                radius = rng.uniform(1.35, 3.4)
                direction = rng.uniform(0, math.tau)
                for j in range(10):
                    a, b = direction+j*.10, direction+(j+1)*.10
                    m.beam("ripple", (x+radius*math.cos(a), y+radius*math.sin(a), .312),
                           (x+radius*math.cos(b), y+radius*math.sin(b), .312), .084)
        for i in range(23):
            t = math.tau * i / 23
            if 0 < t < 0.7:
                continue
            x, y = 31 * math.cos(t), 34 * math.sin(t)
            if abs(y + 19) < 7:
                continue
            planting(m, x, y, rng.uniform(1.8, 3.6), 0.15)
            for j in range(9):
                u, v = x*.83 + rng.uniform(-1.9, 1.9), y*.83 + rng.uniform(-1.9, 1.9)
                m.beam("leaf", (u, v, .23), (u+rng.uniform(-1,1), v+.35, rng.uniform(1.4, 3.4)), .22)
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
                    planting(m, center[0], center[1], 2.54, z+.6)
        m.box("teak", (16, 5, 0.6), (40, 13, 1.1))
        for i in range(16, 40, 2):
            m.box("deck", (i, 5, 1.1), (i + 1.9, 13, 1.34))
            if i % 4 == 0:
                for y in (5, 13):
                    m.frustum("teak", (i, y), 0.2, 2.1, 0.55, 0.55, 10)
        for i in range(35):
            a = i * 2.4
            r = 1.85 * math.sqrt(i % 18)
            x = (-13 if i < 18 else 7) + r*math.cos(a)
            y = (6 if i < 18 else 20) + r*math.sin(a)
            z = 0.42 + i * .012
            direction = i*2.4
            outline = [(x+1.43*math.cos(t), y+1.43*math.sin(t))
                       for t in (direction+j*.225 for j in range(26))]
            m.prism("lilypad", [(x, y), *outline], z-.07, z)
            for u, v in outline[2::4]:
                m.beam("leaf", (x, y, z+.012), (u, v, z+.012), .052)
            if i%3 == 0:
                blossom(m, "pink" if i < 18 else "ivory", x, y, z+.08, direction, .92)


def main() -> None:
    with TemporaryDirectory(prefix="island-gardens-") as tmp:
        strips = []
        for size, kinds in enumerate(((6, 7, 9, 58), (64, 65), (79, 80)), 1):
            frames = []
            for kind in kinds:
                sprite_scene(64*size, 32*size+16, 16*size+16)
                for name, color in (
                    ("ivory", "#fff2d7"),
                    ("blue", "#216499"),
                    ("teak", "#86442a"),
                    ("tile", "#ce5629"),
                    ("coral", "#ef422e"),
                    ("vermilion", "#da301f"),
                    ("goldpetal", "#ffab18"),
                    ("pink", "#f51c64"),
                    ("canopy", "#4c7835"),
                    ("pollen", "#ffce49"),
                    ("aqua", "#74c9cf"),
                    ("depth", "#135472"),
                    ("foam", "#dcfafa"),
                ):
                    material(name, color)
                material("terracotta", "#a34c39", vary=.26, grain=2)
                material("lilypad", "#347b4b", vary=.29, grain=1.6, rough=.4)
                material("ripple", "#68beba", vary=.08, grain=.42, rough=.3)
                material("clay", "#b65533", vary=.27, grain=2.1, rough=.93)
                material("court-sand", "#e2c894", vary=.22, grain=2.35, rough=.94, bands=.12)
                material("lane", "#197b99", rough=.3)
                water("pool", "#0caac8", .46)
                water("lagoon", "#148583", .17)
                m = Model()
                r = 16 * size
                m.box("sand" if kind == 58 else "grass", (-r, -r, -0.1), (r, r, 0))
                if size == 3:
                    garden(m, kind == 79)
                else:
                    sports(m, kind)
                m.finish({"paving": 0.06, "teak": 0.08, "hedge": 0.16, "ivory": 0.06, "deck": .04,
                          "vermilion": .045, "bronze": .03, "gold": .035, "slate": .04, "steel": .055})
                frame = f"{tmp}/{kind}.png"
                render_frame(frame)
                frames.append(frame)
            strip = f"{tmp}/strip-{size}.png"
            subprocess.run(["magick", *frames, "+append", strip], check=True)
            strips.append(strip)
        save_webp(ROOT / "art/sports-facilities.webp", *strips, "-background", "none", "-gravity", "center", "-append")


if __name__ == "__main__":
    main()
