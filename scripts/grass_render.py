"""Render a grass patch in the buildings' light and orthographic projection."""

from math import cos, sin, tau
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landmark_render import Model, ROOT, material, setup


def main() -> None:
    setup()
    scene = bpy.context.scene
    scene.camera.data.ortho_scale = 56
    scene.camera.data.shift_y = 0
    scene.render.resolution_x = 2048
    scene.render.resolution_y = 1024
    scene.render.image_settings.color_mode = "RGB"
    scene.cycles.samples = 48
    scene.cycles.max_bounces = 2
    rng = Random(1996)
    patch = Model()
    material("sod", "#529535", grain=3, vary=.45)
    patch.box("sod", (-43, -43, -1), (43, 43, 0))
    for tone, tint in enumerate(("#368838", "#62aa28", "#85c62f", "#badd44", "#ebd979")):
        material(str(tone), tint, vary=.28, grain=2, rough=.68)
    for _ in range(23000):
        x, y = rng.uniform(-41, 41), rng.uniform(-41, 41)
        size = rng.uniform(.32, .9)
        wind = .45 * sin(.7*x + .48*y)
        shade = rng.choices(range(5), (18, 34, 34, 13, 1))[0]
        mesh = patch.mesh(str(shade))
        for blade in range(6):
            angle = blade * tau / 6 + rng.random()
            u, v = cos(angle), sin(angle)
            h = size * rng.uniform(.6, 1.2)
            dx, dy = h * (.55*u + wind), h * .55*v
            a, b = -.08*v, .08*u
            verts = [mesh.verts.new(point) for point in (
                (x-a, y-b, 0), (x+a, y+b, 0),
                (x+.4*dx+a, y+.4*dy+b, .62*h), (x+.4*dx-a, y+.4*dy-b, .62*h),
                (x+dx, y+dy, h),
            )]
            mesh.faces.new(verts[:4]).smooth = True
            mesh.faces.new((verts[3], verts[2], verts[4])).smooth = True
    patch.finish({})
    with TemporaryDirectory() as tmp:
        scene.render.filepath = f"{tmp}/grass.png"
        bpy.ops.render.render(write_still=True)
        subprocess.run(["magick", scene.render.filepath, "-define", "webp:lossless=true",
                        str(ROOT / "art/grass.webp")], check=True)


if __name__ == "__main__":
    main()
