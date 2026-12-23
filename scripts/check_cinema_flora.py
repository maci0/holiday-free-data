"""Check that every scanned plant, tree, rock and prop loads as a sound mesh, and that palms move at a believable speed.

Cycles crashes on faces that point past the last vertex. Fronds that swing too fast read as jitter at 25 frames a second.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_flora.py
"""

import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_flora as flora


def faults(mesh: bpy.types.Mesh) -> list[str]:
    """Name what is wrong with a mesh, reading its arrays without changing it."""
    corners = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    slots = np.empty(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("material_index", slots)
    if not len(corners):
        return ["has no faces"]
    found = []
    if corners.min() < 0 or corners.max() >= len(mesh.vertices):
        found.append(f"face corner {corners.max()} of {len(mesh.vertices)} vertices")
    if len(np.unique(corners)) != len(mesh.vertices):
        found.append("vertices without a face")
    if not np.isfinite(points).all():
        found.append("points that are not finite")
    if slots.max() >= len(mesh.materials) or None in list(mesh.materials):
        found.append("faces without a material")
    return found


def speeds(wind: float, detail: str) -> tuple[float, float]:
    """The 95th percentile and the fastest point of a 10 m palm over four seconds, in metres a second."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    garden = flora.Garden(seed=21, wind=wind, heading=1.2)
    garden.palm((0, 0, 0), 10., detail=detail)
    mesh = max((obj.data for obj in bpy.data.objects if obj.type == "MESH"), key=lambda data: len(data.vertices))

    def at(seconds: float) -> np.ndarray:
        garden.sway(seconds)
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        return points.reshape(-1, 3)

    moved = [np.linalg.norm(at(t + .02) - at(t), axis=1) / .02 for t in np.arange(0, 4, .37)]
    return max(float(np.percentile(v, 95)) for v in moved), max(float(v.max()) for v in moved)


def bare(line: list[tuple[float, float]], height: float, width: float) -> list[str]:
    """Name the free ends of a hedge that have a patch without leaves, where its dark core would show."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    flora.Garden(seed=5).hedge(line, height, width)
    leaves = np.concatenate([np.array([v.co for v in obj.data.vertices]) for obj in bpy.data.objects
                             if obj.type == "MESH" and any(m.name == "Instances" for m in obj.modifiers)])
    found = []
    for name, tip, inner in (("first", line[0], line[1]), ("last", line[-1], line[-2])):
        away = np.subtract(tip, inner) / np.linalg.norm(np.subtract(tip, inner))
        flat = leaves[:, :2] - tip
        near = abs(flat @ away) < .13
        across, up = (flat @ (-away[1], away[0]))[near] / width + .5, leaves[near, 2] / height
        cells = np.histogram2d(across, up, bins=(3, 6), range=((0, 1), (0, 1)))[0]
        # The middle column is what the sides cannot cover. A cell needs a leaf about every 9 cm.
        need = width * height / 18 * 120
        if cells[1].min() < need:
            found.append(f"{name} end of a {height} m hedge has {cells[1].min():.0f} leaves in a patch that needs {need:.0f}")
    return found


def main() -> None:
    bad, count = [], 0
    for path in sorted(flora.ASSETS.glob("*/mesh.npz")):
        for name, mesh in flora.stock(path.parent.name).items():
            count += 1
            bad += [f"{path.parent.name} {name}: {fault}" for fault in faults(mesh)]
    print(*bad, sep="\n")
    if bad or not count:
        raise SystemExit(f"{len(bad)} faults in {count} scanned meshes")
    print(f"{count} scanned meshes are sound")
    # The limits are judgements: about 2 m/s for frond tips in a fresh breeze, with room for the odd leaflet.
    fast = []
    for wind, most, tip in ((3.5, 1.2, 2.2), (8., 2., 3.6)):
        for detail in ("near", "far"):
            usual, worst = speeds(wind, detail)
            print(f"palm at {wind} m/s, {detail}: 95 percent below {usual:.2f} m/s, fastest {worst:.2f} m/s")
            if usual > most or worst > tip or worst < .3:
                fast.append(f"{detail} palm at {wind} m/s")
    gaps = bare([(0., 0.), (3., 0.), (3., 4.)], 1.5, .8) + bare([(-2., 1.), (2., -1.)], 2.3, .9)
    if gaps:
        raise SystemExit("; ".join(gaps))
    print("hedge ends are covered")
    if fast:
        raise SystemExit("Palms move at the wrong speed: " + ", ".join(fast))


main()
