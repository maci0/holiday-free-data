"""Render the growth stages of grass tufts on one repeating ground tile."""

from math import sin, sqrt, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grass_render import grass_blade, turf_materials
from landmark_render import MATERIALS, ROOT, render_frame, save_sheet, setup

TILE = 8.9  # ground units along one tile edge, at the blade scale of art/grass.webp
TUFTS = 760
STAGES = 16


def tuft_mesh(name: str, rng: Random, tones: tuple[int, ...]) -> bpy.types.Mesh:
    shape = bmesh.new()
    for blade in range(9):
        before = len(shape.faces)
        grass_blade(shape, rng.gauss(0, .07), rng.gauss(0, .07), rng.uniform(.55, 1.15),
                    blade * tau / 9 + rng.random(), rng.uniform(-.12, .3))
        shape.faces.ensure_lookup_table()
        slot = rng.randrange(len(tones))
        for face in shape.faces[before:]:
            face.material_index = slot
    mesh = bpy.data.meshes.new(name)
    shape.to_mesh(mesh)
    shape.free()
    for tone in tones:
        mesh.materials.append(MATERIALS[str(tone)])
    return mesh


def patchiness(u: float, v: float) -> float:
    a, b = tau * u, tau * v
    return (.40*sin(a - 2*b + .7) + .34*sin(3*a + b + 2.1) + .30*sin(2*a + 3*b - 1.2)
            + .26*sin(4*a - 3*b + .4) + .22*sin(a + 5*b + 2.9))


def main() -> None:
    setup(64)
    scene = bpy.context.scene
    assert scene and scene.camera and isinstance(scene.camera.data, bpy.types.Camera)
    scene.camera.data.ortho_scale = TILE * sqrt(2)
    scene.camera.data.shift_y = 0
    scene.render.resolution_x, scene.render.resolution_y = 512, 256
    turf_materials()
    rng = Random(1996)
    # Dry blades lead onto the sand and lush ones close the turf behind them.
    lush = [tuft_mesh(f"lush{i}", rng, (0, 1, 1, 2, 2)) for i in range(12)]
    dry = [tuft_mesh(f"dry{i}", rng, (1, 2, 3, 3, 4)) for i in range(12)]

    cell = bpy.data.collections.new("tufts")
    tufts = []
    for _ in range(TUFTS):
        u, v = rng.random(), rng.random()
        # The tuft count grows with the square of the stage, so the outer edge stays sparse.
        rank = max(.02, min(.93, sqrt(rng.random()) * (1 + .30 * patchiness(u, v))))
        mesh = rng.choice(dry if rng.random() < .62 - .75 * rank else lush)
        tuft = bpy.data.objects.new("tuft", mesh)
        tuft.location = ((u - .5) * TILE, (v - .5) * TILE, 0)
        tuft.rotation_euler = Euler((0, 0, rng.uniform(-.8, .8)))
        cell.objects.link(tuft)
        tufts.append((tuft, rank, rng.uniform(.42, .82)))
    for i in range(-2, 3):
        for j in range(-2, 3):
            copy = bpy.data.objects.new("cell", None)
            copy.instance_type = "COLLECTION"
            copy.instance_collection = cell
            copy.location = (i * TILE, j * TILE, 0)
            scene.collection.objects.link(copy)

    bpy.ops.mesh.primitive_plane_add(size=8 * TILE)
    ground = bpy.context.object
    assert ground
    ground.is_shadow_catcher = True

    with TemporaryDirectory() as folder:
        frames = []
        for stage in range(1, STAGES + 1):
            growth = stage / STAGES
            for tuft, rank, size in tufts:
                age = growth - rank
                tuft.hide_render = age <= 0
                tuft.scale = (size * min(1., .38 + 3.4 * max(0., age)),) * 3
            frames.append(f"{folder}/{stage:02}.png")
            render_frame(frames[-1])
        save_sheet(frames, 4, ROOT / "art/grass-fringe.webp")


if __name__ == "__main__":
    main()
