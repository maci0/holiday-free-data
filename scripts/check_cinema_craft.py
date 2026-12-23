"""Check the aircraft, boats, clouds and the arrival film without rendering.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_craft.py              # the kit
    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_craft.py -- beach     # one take

A take is built once and posed out of order: every moment must look the same whatever was posed before it.
"""

import sys
from itertools import pairwise
from pathlib import Path
from typing import Any

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_boats as boats
import cinema_clouds as clouds
import cinema_craft as craft
import cinema_journey as journey
from mathutils import Vector
from mathutils.bvhtree import BVHTree

Array = np.ndarray


def points(obj: bpy.types.Object, mesh: bpy.types.Mesh | None = None) -> Array:
    mesh = mesh or obj.data
    values = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", values)
    return values.reshape(-1, 3)


def cloud_walls() -> None:
    """A cloud must end in the open air of its grid. Balls cut off by a box leave many hard steps in one plane."""
    for seed, body in ((3, 1.), (4, 1.15), (5, 1.45), (8, 1.)):
        solid = clouds._shape((240., 200., 150.), 2.5, seed, .6, body)
        sides = max(solid[0].max(), solid[-1].max(), solid[:, 0].max(), solid[:, -1].max(), solid[:, :, -1].max())
        assert sides == 0, f"cloud {seed} touches its walls"
        assert .04 < (solid > .3).mean() < .5, f"cloud {seed} fills {(solid > .3).mean():.2f} of its grid"
        for axis in (0, 1):
            hard = (np.abs(np.diff(solid, axis=axis)) > .45).sum((1 - axis, 2)).max()
            assert hard < 60, f"cloud {seed} has a straight cut of {hard} cells across axis {axis}"


def hulls() -> None:
    for build in (boats.dinghy, boats.launch, boats.ferry):
        boat = build()
        body = np.concatenate([points(part) for part in boat.root.children])
        assert body[:, 2].min() < -.6 * boat.draught and body[:, 2].max() > 0, f"{build.__name__} is not on its waterline"
        assert abs(np.ptp(body[:, 1]) - boat.beam) < .25 * boat.beam, f"{build.__name__} beam {np.ptp(body[:, 1]):.2f}"
        boat.ride(3, 4, .5, .2, pitch=.1, roll=.1)
        bow = boat.root.matrix_basis @ Vector((1, 0, 0)) - boat.root.matrix_basis.translation
        starboard = boat.root.matrix_basis @ Vector((0, -1, 0)) - boat.root.matrix_basis.translation
        assert bow.z > .05 and starboard.z < -.05, f"{build.__name__} pitches or rolls the wrong way"
        other = boat.twin()
        assert {a.data for a in other.root.children} == {a.data for a in boat.root.children}


def crewed() -> None:
    """The aircraft is built from valid numbers, and the pilot's sleeves reach the gloves whatever the arms do."""
    with np.errstate(divide="raise", invalid="raise"):      # Blender turns broken points into zeros, so look while they arise
        plane = craft.monoplane()
    crew = journey.Aviator(plane, glasses=True)
    jacket = next(obj for obj in bpy.data.objects if obj.name.endswith(" flying"))
    for modifier in jacket.modifiers:
        if modifier.type in {"SUBSURF", "SOLIDIFY"}:
            modifier.show_viewport = False
    across = points(jacket)[:, 0]
    poses: dict[str, dict[str, Any]] = {"drive": {}, "wave": {"wave": 1.}, "raised": {"raised": 1.}}
    for name, pose in poses.items():
        journey.put(plane, Vector((0, 0, 0)))
        crew.sit(1.3, **pose)
        bpy.context.view_layer.update()
        sleeve = jacket.evaluated_get(bpy.context.evaluated_depsgraph_get())
        worn = points(jacket, sleeve.to_mesh())
        for side, sign in (("L", 1), ("R", -1)):
            end = worn[across * sign > np.quantile(across * sign, .985)].mean(0)
            gap = (sleeve.matrix_world @ Vector(end.tolist()) - crew.body.point(f"wrist.{side}")).length
            assert gap < .09, f"{name}: the {side} cuff is {gap:.2f} m from the wrist"


def wave_over_rim() -> None:
    """The right arm rises over the padded edge of the cockpit and never through the wall below it."""
    plane = craft.monoplane()
    crew = journey.Aviator(plane, near=False)
    journey.put(plane, Vector((0, 0, 0)))
    bpy.context.view_layer.update()
    hull = next(obj for obj in bpy.data.objects if obj.name.startswith("Fuselage"))
    padded = [k for k, slot in enumerate(hull.material_slots) if "coaming" in slot.material.name.lower()]
    faces = [face.vertices[:] for face in hull.data.polygons if face.material_index in padded]
    used = np.unique(np.concatenate(faces))
    rim = points(hull)[used] @ np.array(hull.matrix_world.to_3x3()).T + np.array(hull.matrix_world.translation)
    rim = rim[rim[:, 1] < 0]
    sleeve = .055       # radius of the clothed arm in metres
    for wave in np.linspace(0, 1, 21):
        crew.sit(1.3, wave=float(wave), hello=min(1., 2 * float(wave)), at=Vector((9, -9, 2)))
        joints = [crew.body.point(f"{name}.R") for name in ("upperarm02", "lowerarm01", "wrist")]
        for start, end in pairwise(joints):
            for k in np.linspace(0, 1, 9):
                spot = start.lerp(end, float(k))
                near = rim[np.abs(rim[:, 0] - spot.x) < .03]
                if len(near) and spot.y < near[:, 1].min() - sleeve:
                    assert spot.z > near[:, 2].max() + sleeve, f"the arm cuts the cockpit wall at wave {wave:.2f}"


def snapshot() -> dict[str, Array]:
    """Where everything is: transforms, rewritten vertices, shape key values and bones."""
    seen = {}
    for obj in bpy.context.scene.objects:
        seen[obj.name] = np.array(obj.matrix_basis).ravel()
        if obj.type == "MESH" and len(obj.data.vertices) < 900_000:
            seen[f"{obj.name} points"] = points(obj)[::97].ravel()
            if obj.data.shape_keys:
                seen[f"{obj.name} keys"] = np.array([key.value for key in obj.data.shape_keys.key_blocks])
        if obj.type == "ARMATURE":
            seen[f"{obj.name} bones"] = np.array([bone.matrix_basis for bone in obj.pose.bones]).ravel()
    return seen


def order(name: str) -> None:
    pose = journey.setup(name)
    first: dict[float, dict[str, Array]] = {}
    for q in (.2, .9, .55, .9, .2, .55):
        # Grids that follow the camera hold still within one frame, so name the frame as the renderer does.
        bpy.context.scene["film_frame"] = round(q * 1000)
        pose(q)
        now = snapshot()
        if q not in first:
            first[q] = now
            continue
        for key, value in now.items():
            before = first[q].get(key)
            assert before is not None and before.shape == value.shape, f"{name} {q}: {key} changed its size"
            assert np.allclose(before, value, atol=2e-5, equal_nan=True), f"{name} {q}: {key} depends on the pose before"
            assert np.isfinite(value).all(), f"{name} {q}: {key} holds values that are not numbers"
    print(f"{name}: poses are independent of their order")


def scarf_over_headrest() -> None:
    """The slipstream carries the scarf over the headrest, never through it."""
    plane = craft.monoplane()
    crew = journey.Aviator(plane, near=False)
    journey.put(plane, Vector((0, 0, 0)))
    crew.sit(0.)
    bpy.context.view_layer.update()
    hull = next(obj for obj in bpy.data.objects if obj.name.startswith("Fuselage"))
    shape = hull.matrix_world
    tree = BVHTree.FromPolygons([tuple(shape @ v.co) for v in hull.data.vertices], [face.vertices[:] for face in hull.data.polygons])
    for t in np.linspace(0, 5.5, 23):
        crew.sit(float(t))
        rows = points(crew.silk.sheet).reshape(crew.silk.along, crew.silk.across, 3)
        for line in (*rows[::3], *rows[:, ::4].transpose(1, 0, 2)):
            for start, end in pairwise(line[::2]):
                step = Vector((end - start).tolist())
                assert tree.ray_cast(Vector(start.tolist()), step.normalized(), step.length)[0] is None, f"the scarf cuts the aircraft at {t:.2f} s"


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if names:
        order(names[0])
        return
    cloud_walls()
    hulls()
    crewed()
    wave_over_rim()
    scarf_over_headrest()
    print("Aircraft checks passed")


if __name__ == "__main__":
    main()
