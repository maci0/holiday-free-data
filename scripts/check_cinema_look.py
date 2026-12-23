"""Check that the lens effects leave a plain grey picture almost even from the centre to the corners.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_look.py [-- workbench]

Cycles is the default because the render workers have no display driver. Workbench needs one, but no path tracing.
"""

import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_look as look

GREY = .18
CORNER = .15     # Most light a corner may lose against the centre.
UNEVEN = .01     # Most the four corners may differ from each other.


def card(width: int, height: int, engine: str) -> np.ndarray:
    """Render a grey field through the default lens and return its linear brightness, bottom row first."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = engine
    scene.render.resolution_x, scene.render.resolution_y = width, height
    eye = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
    scene.collection.objects.link(eye)
    scene.camera = eye
    if engine == "CYCLES":
        scene.cycles.samples = 1
        scene.cycles.use_denoising = False
        scene.world = bpy.data.worlds.new("Grey")
        scene.world.use_nodes = True
        node = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
        node.inputs["Color"].default_value = (GREY, GREY, GREY, 1)
    else:
        sheet = bpy.data.meshes.new("Card")
        sheet.from_pydata([(-9, -9, -2), (9, -9, -2), (9, 9, -2), (-9, 9, -2)], [], [(0, 1, 2, 3)])
        scene.collection.objects.link(bpy.data.objects.new("Card", sheet))
        shading = scene.display.shading
        shading.light, shading.color_type, shading.single_color = "FLAT", "SINGLE", (GREY, GREY, GREY)
    look.lens()
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    with tempfile.TemporaryDirectory() as folder:
        scene.render.filepath = f"{folder}/card.exr"
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(scene.render.filepath)
        pixels = np.empty(width * height * 4, np.float32)
        image.pixels.foreach_get(pixels)
    return pixels.reshape(height, width, 4)[..., 1]


def main() -> None:
    engine = "BLENDER_WORKBENCH" if "workbench" in sys.argv else "CYCLES"
    faults = []
    for width, height in ((576, 432), (1152, 864)):
        picture = card(width, height, engine)
        patch = width // 48
        middle = picture[height // 2 - patch:height // 2 + patch, width // 2 - patch:width // 2 + patch].mean()
        corners = [picture[rows, columns].mean() / middle for rows in (slice(patch), slice(-patch, None)) for columns in (slice(patch), slice(-patch, None))]
        darkest = picture.min() / middle
        print(f"{width} x {height}: centre {middle:.3f}, corners {', '.join(f'{c:.3f}' for c in corners)}, darkest pixel {darkest:.3f}")
        if min(*corners, darkest) < 1 - CORNER or max(corners) > 1.001 or max(corners) - min(corners) > UNEVEN:
            faults.append(f"{width} x {height}")
    if faults:
        raise SystemExit(f"The lens darkens the picture unevenly or too much at {' and '.join(faults)}")
    print("Lens falloff is even")


main()
