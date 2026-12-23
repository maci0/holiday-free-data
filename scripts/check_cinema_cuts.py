"""Check that no frame of a take opens its shutter in one shot and closes it in the next.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_cuts.py -- TAKE

Such a frame is smeared across both cameras. A cut belongs halfway between two frames. One take per run, because the
kits keep their materials for the whole process.
"""

import importlib
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cinema_render import SETS
from cinema_shots import count

# The renderer keeps the shutter open for half a frame around each frame.
HALF = .25


def straddled(name: str) -> tuple[int, list[int]]:
    """Number of cuts in a take, and the frames whose shutter is open across one."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    module = next(key for key, names in SETS.items() if name in names)
    pose = importlib.import_module(f"cinema_{module}").setup(name)
    scene, steps = bpy.context.scene, count(name) - 1
    assert scene is not None

    def view(frame: float) -> tuple[Vector, Vector]:
        pose(min(1., max(0., frame / steps)))
        camera = scene.camera
        assert camera is not None
        turn = camera.rotation_euler.to_matrix() if camera.rotation_mode != "QUATERNION" else camera.rotation_quaternion.to_matrix()
        return camera.location.copy(), turn @ Vector((0, 0, -1))

    def jump(a: tuple[Vector, Vector], b: tuple[Vector, Vector]) -> bool:
        return (a[0] - b[0]).length > .25 or a[1].angle(b[1]) > .12

    def search(first: int, last: int, a: tuple[Vector, Vector], b: tuple[Vector, Vector]) -> list[int]:
        """Frames after which the view jumps. Halves a span only while its two ends differ, as posing every frame is slow."""
        if not jump(a, b):
            return []
        if last - first == 1:
            return [first]
        middle = (first + last) // 2
        half = view(middle)
        return search(first, middle, a, half) + search(middle, last, half, b)

    stops = [*range(0, steps, 12), steps]
    views = [view(frame) for frame in stops]
    cuts = [cut for k in range(len(stops) - 1) for cut in search(stops[k], stops[k + 1], views[k], views[k + 1])]
    near = sorted({frame for cut in cuts for frame in (cut, cut + 1)})
    return len(cuts), [frame for frame in near if jump(view(frame - HALF), view(frame + HALF))]


if __name__ == "__main__":
    take = sys.argv[sys.argv.index("--") + 1]
    number, frames = straddled(take)
    print(f"{take}: {number} cuts, " + (f"shutter open across a cut in frames {frames}" if frames else "ok"))
    sys.exit(bool(frames))
