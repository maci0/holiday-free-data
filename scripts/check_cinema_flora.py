"""Check that every scanned plant, tree, rock and prop loads as a sound mesh. Cycles crashes on faces that point past the last vertex.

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


main()
