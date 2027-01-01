"""Check that no figure's head, hand or foot jumps between two frames of a take.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_jumps.py -- TAKE

The take is posed at every frame. A jump is a step far larger than the steps before and after it: a gaze or a grip that
switches on at once instead of easing in. Fast but smooth business passes. Figures may take new places at a camera cut.
"""

import importlib
import sys
from itertools import pairwise
from math import degrees, log
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_people as people
from cinema_render import SETS
from cinema_shots import count, rate

# Smallest step per frame at 25 fps that can count as a jump, and how far it must exceed its neighbours.
TURN, SHIFT, FACTOR = 9., .06, 3.5
# A camera step per frame at 25 fps that makes a cut: metres, degrees and the share by which the lens changes.
CUT = .25, 6., .04
BONES = "head", "wrist.L", "wrist.R", "foot.L", "foot.R"


def view(scene: bpy.types.Scene) -> tuple[Vector, Quaternion, float]:
    camera = scene.camera
    assert camera is not None
    scene.view_layers[0].update()
    return camera.matrix_world.translation.copy(), camera.matrix_world.to_quaternion(), camera.data.lens


def turned(a: Quaternion, b: Quaternion) -> float:
    """Degrees between two attitudes. A quaternion and its negative are the same one."""
    angle = degrees(a.rotation_difference(b).angle)
    return min(angle, 360 - angle)


def main() -> None:
    name = sys.argv[-1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.fps, scene.frame_end = rate(name), count(name)
    scene.render.resolution_x, scene.render.resolution_y = 1152, 864
    seen: dict[int, dict[str, tuple]] = {}
    update = people.Person.update

    def record(who: people.Person) -> None:
        update(who)
        seen[id(who)] = {bone: (who.matrix(bone).to_quaternion(), who.point(bone)) for bone in BONES}

    people.Person.update = record
    module = next(key for key, names in SETS.items() if name in names)
    pose = importlib.import_module(f"cinema_{module}").setup(name)
    steps, track, views = count(name) - 1, [], []
    for frame in range(steps + 1):
        scene["film_frame"] = frame
        seen.clear()
        pose(frame / steps)
        track.append(dict(seen))
        views.append(view(scene))
    scale, faults = 25 / rate(name), []
    travel = [((a[0] - b[0]).length, turned(a[1], b[1]), abs(log(b[2] / a[2]))) for a, b in pairwise(views)]
    cuts = {i for i, step in enumerate(travel) for value, least, kind in zip(step, CUT, range(3), strict=True)
            if value * scale > least and value > FACTOR * max((near[kind] for near in travel[max(0, i - 1):i] + travel[i + 1:i + 2]), default=0.)}
    order = {key: i for i, key in enumerate(track[0])}
    for key, number in order.items():
        for bone in BONES:
            turns, shifts = [], []
            for i, (a, b) in enumerate(pairwise(track)):
                if key not in a or key not in b:
                    turns.append(0.)
                    shifts.append(0.)
                    continue
                turns.append(turned(a[key][bone][0], b[key][bone][0]))
                shifts.append((a[key][bone][1] - b[key][bone][1]).length)
            for kind, values, least, unit in (("turns", turns, TURN, "degrees"), ("moves", shifts, SHIFT, "m")):
                if bone != "head" and kind == "turns":
                    least *= 2
                for i, value in enumerate(values):
                    if i in cuts:
                        continue
                    # A step across a cut counts only where the figure moves on through it instead of taking a new place.
                    near = max((values[k] for k in (i - 1, i + 1) if 0 <= k < steps and (k not in cuts or values[k] <= FACTOR * value)), default=0.)
                    if value > least / scale and value > FACTOR * near:
                        faults.append(f"{name}: figure {number} {bone} {kind} {value:.2f} {unit} from frame {i} to {i + 1}, beside {near:.2f}")
    print("\n".join(faults) or f"{name}: {len(order)} figures move without a jump over {steps + 1} frames and {len(cuts)} cuts", flush=True)
    if faults:
        sys.exit(1)


main()
