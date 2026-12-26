"""Render a grass patch in the buildings' light and orthographic projection."""

from math import cos, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import MATERIALS, Model, ROOT, material, render_frame, save_webp, setup, socket


def seed_head(model: Model, x: float, y: float, wind: float) -> None:
    model.beam("2", (x, y, 0), (x + wind, y, 1.24), .018)
    for k in range(8):
        z = .86 + k * .045
        side = (-1) ** k
        centre = x + wind * z / 1.24
        model.loft("seed", [
            [(centre + wind * rise / 1.24 + radius * cos(j * tau / 6),
              y + side * spread + radius * sin(j * tau / 6), z + rise)
             for j in range(6)]
            for rise, spread, radius in ((0, 0, .008), (.053, .047, .028), (.102, .079, .011))
        ])
        model.beam("awn", (centre + wind * .08, y + side * .075, z + .096),
                   (centre + wind * .13, y + side * .113, z + .178), .006)


def clover(model: Model, x: float, y: float, z: float, angle: float, size: float) -> None:
    model.beam("2", (x, y, 0), (x, y, z), .012)
    for i in range(3):
        turn = angle + i * tau / 3
        u, v = cos(turn), sin(turn)
        points = [(x + size * (u * along - v * across),
                   y + size * (v * along + u * across), z + size * rise)
                  for along, across, rise in (
                      (.65, 0, .11), (0, 0, 0), (.37, -.36, .02), (.82, -.40, .05),
                      (1, -.18, .12), (.89, 0, .17), (1, .18, .12), (.82, .40, .05),
                      (.37, .36, .02),
                  )]
        model.solid("clover", points, [(0, j, 1 + j % 8) for j in range(1, 9)], smooth=True)
        model.beam("leaf", (x, y, z + .009),
                   (x + .72 * size * u, y + .72 * size * v, z + .12 * size + .01), .009)


def turf_materials() -> None:
    for tone, tint in enumerate(("#368838", "#62aa28", "#85c62f", "#badd44", "#ebd979")):
        material(str(tone), tint, vary=.28, grain=2, rough=.68)
        tree = MATERIALS[str(tone)].node_tree
        assert tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        socket(shader.inputs, "Sheen Weight").default_value = .18
        socket(shader.inputs, "Sheen Roughness").default_value = .52


def grass_blade(mesh: bmesh.types.BMesh, x: float, y: float, h: float, angle: float, wind: float) -> None:
    u, v = cos(angle), sin(angle)
    dx, dy = h * (.55*u + wind), h * .55*v
    # A folded cross-section opens at the root and twists into the wind.
    previous = []
    for t in (0, .14, .28, .42, .56, .70, .83, .94):
        bend = t*(.35+.65*t)
        cx, cy = x+bend*dx, y+bend*dy
        z = h*t*(1.38-.38*t)
        w = .079*(1-t*t)*(.9+.1*sin(2*tau*t))
        angle_t = angle+(wind+.3*sin(angle*4))*t
        a, b = -w*sin(angle_t), w*cos(angle_t)
        row = [mesh.verts.new(point) for point in (
            (cx-a, cy-b, z), (cx+w*.38*cos(angle_t), cy+w*.38*sin(angle_t), z), (cx+a, cy+b, z))]
        if previous:
            for j in (0, 1):
                mesh.faces.new((previous[j], previous[j+1], row[j+1], row[j])).smooth = True
        previous = row
    tip = mesh.verts.new((x+dx, y+dy, h))
    for j in (0, 1):
        mesh.faces.new((previous[j], previous[j+1], tip)).smooth = True


def main() -> None:
    setup()
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    cycles = getattr(scene, "cycles")
    scene.camera.data.ortho_scale = 56
    scene.camera.data.shift_y = 0
    scene.render.resolution_x = 8192
    scene.render.resolution_y = 4096
    scene.render.image_settings.color_mode = "RGB"
    cycles.samples = 12
    cycles.max_bounces = 2
    rng = Random(1996)
    patch = Model()
    material("sod", "#529535", grain=3, vary=.45)
    patch.box("sod", (-43, -43, -1), (43, 43, 0))
    turf_materials()
    material("seed", "#f9d882", vary=.32, grain=8)
    material("awn", "#c9ab4f", vary=.23, grain=5)
    material("clover", "#4e9c47", vary=.18, grain=4, rough=.69)
    for _ in range(30000):
        x, y = rng.uniform(-41, 41), rng.uniform(-41, 41)
        size = rng.uniform(.31, .87)
        wind = .45 * sin(.7*x + .48*y)
        shade = rng.choices(range(5), (18, 34, 34, 13, 1))[0]
        if rng.random() < .012:
            seed_head(patch, x, y, wind)
        mesh = patch.mesh(str(shade))
        for blade in range(6):
            angle = blade * tau / 6 + rng.random()
            grass_blade(mesh, x, y, size * rng.uniform(.6, 1.2), angle, wind)
    for _ in range(88):
        x, y = rng.uniform(-39, 39), rng.uniform(-39, 39)
        for _ in range(rng.randint(2, 5)):
            clover(patch, x + rng.uniform(-.56, .56), y + rng.uniform(-.56, .56),
                   rng.uniform(.54, .83), rng.uniform(0, tau), rng.uniform(.18, .29))
    patch.finish({})
    with TemporaryDirectory() as tmp:
        render_frame(f"{tmp}/grass.png")
        save_webp(ROOT / "art/grass.webp", scene.render.filepath)


if __name__ == "__main__":
    main()
