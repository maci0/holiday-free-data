"""Check that no frame of a take opens its shutter in one shot and closes it in the next.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_cuts.py -- TAKE

Such a frame is smeared across both cameras. A cut belongs halfway between two frames. One take per run, because the
kits keep their materials for the whole process.
"""

import importlib
import sys
from collections.abc import Callable
from math import cos, sin
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cinema_render import SETS
from cinema_shots import count

# The renderer keeps the shutter open for half a frame around each frame.
HALF = .25
# A camera that jumps this far, in metres or radians, has been cut and not moved.
FAR, TURNED = .25, .12

View = tuple[Vector, Vector]


def _step(a: View, b: View) -> float:
    """Difference of two views, 1 at the size of a cut."""
    return max((a[0] - b[0]).length / FAR, a[1].angle(b[1]) / TURNED)


def _search(view: Callable[[float], View], first: float, last: float, a: View, b: View) -> list[float]:
    """Halve a span for as long as its ends differ. A fast camera also differs from frame to frame, but its step
    shrinks with the span, and that of a cut does not."""
    if _step(a, b) < 1:
        return []
    middle = (first + last) / 2
    if last - first < 1 / 32:
        return [middle]
    half = view(middle)
    # A steady move passes halfway through the point between its ends, and a cut keeps the middle at least half its own
    # size away from there. Posing every frame of the move would take minutes.
    if _step(half, ((a[0] + b[0]) / 2, (a[1] + b[1]).normalized())) < .4:
        return []
    return _search(view, first, middle, a, half) + _search(view, middle, last, half, b)


def search(view: Callable[[float], View], steps: int) -> list[float]:
    """Moments of all cuts between frame 0 and frame `steps`."""
    stops = [*range(0, steps, 12), steps]
    views = [view(frame) for frame in stops]
    return [cut for k in range(len(stops) - 1) for cut in _search(view, stops[k], stops[k + 1], views[k], views[k + 1])]


def cuts(name: str) -> list[float]:
    """Moments of all camera cuts of a take, in frames."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    module = next(key for key, names in SETS.items() if name in names)
    pose = importlib.import_module(f"cinema_{module}").setup(name)
    scene, steps = bpy.context.scene, count(name) - 1
    assert scene is not None

    def view(frame: float) -> View:
        pose(min(1., max(0., frame / steps)))
        camera = scene.camera
        assert camera is not None
        turn = camera.rotation_euler.to_matrix() if camera.rotation_mode != "QUATERNION" else camera.rotation_quaternion.to_matrix()
        return camera.location.copy(), turn @ Vector((0, 0, -1))

    return search(view, steps)


def prove() -> None:
    """A camera that turns and rises 14 m in two seconds has no cut, and a cut of half a metre in that move is found."""
    def fast(frame: float) -> View:
        share = min(1., max(0., (frame - 30) / 50))
        share *= share * (3 - 2 * share)
        return Vector((4 * share, 0, 14 * share)), Vector((sin(2 * share), cos(2 * share), 0))

    def cut(frame: float) -> View:
        place, ahead = fast(frame)
        return place + Vector((.5 * (frame > 57.5), 0, 0)), ahead

    assert search(fast, 100) == [], search(fast, 100)
    found = search(cut, 100)
    assert len(found) == 1 and abs(found[0] - 57.5) < .05, found


if __name__ == "__main__":
    prove()
    take = sys.argv[sys.argv.index("--") + 1]
    found = cuts(take)
    smeared = [round(cut) for cut in found if abs(cut - round(cut)) < HALF]
    print(f"{take}: {len(found)} cuts at {[round(cut, 2) for cut in found]}, "
          + (f"shutter open across a cut in frames {smeared}" if smeared else "ok"))
    sys.exit(bool(smeared))
