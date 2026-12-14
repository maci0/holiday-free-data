"""Render a grass patch in the buildings' light and orthographic projection."""

from math import cos, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import MATERIALS, Model, ROOT, material, render_frame, save_webp, setup, socket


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
    for tone, tint in enumerate(("#368838", "#62aa28", "#85c62f", "#badd44", "#ebd979")):
        material(str(tone), tint, vary=.28, grain=2, rough=.68)
        tree = MATERIALS[str(tone)].node_tree
        assert tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        socket(shader.inputs, "Sheen Weight").default_value = .18
        socket(shader.inputs, "Sheen Roughness").default_value = .52
    material("seed", "#f9d882", vary=.32, grain=8)
    for _ in range(30000):
        x, y = rng.uniform(-41, 41), rng.uniform(-41, 41)
        size = rng.uniform(.31, .87)
        wind = .45 * sin(.7*x + .48*y)
        shade = rng.choices(range(5), (18, 34, 34, 13, 1))[0]
        if rng.random() < .012:
            # Paired spikelets catch the light above the sward.
            patch.beam("2", (x, y, 0), (x+wind, y, 1.2), .018)
            for k in range(8):
                t = .88 + k*.04
                a = x + wind*t/1.2
                patch.beam("seed", (a, y, t), (a+wind*.12, y+(-1)**k*.064, t+.12), .041)
        mesh = patch.mesh(str(shade))
        for blade in range(6):
            angle = blade * tau / 6 + rng.random()
            u, v = cos(angle), sin(angle)
            h = size * rng.uniform(.6, 1.2)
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
    patch.finish({})
    with TemporaryDirectory() as tmp:
        render_frame(f"{tmp}/grass.png")
        save_webp(ROOT / "art/grass.webp", scene.render.filepath)


if __name__ == "__main__":
    main()
