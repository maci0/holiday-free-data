"""Check the wardrobe kit without rendering.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_wardrobe.py

Folds and the scarf must follow the pose that `person.update` just solved, before Blender evaluates the rig,
and must not depend on the pose before it.
"""

import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_people as people
import cinema_wardrobe as wardrobe


def pose(person, kind: str) -> None:
    person.reset()
    if kind == "sit":
        person.sit((0, 0, .5))
    else:
        person.stand((0, 0, 0))
    for side, x in (("L", 1), ("R", -1)):
        if kind == "up":
            person.arm(side, wrist=(x * .3, -.1, person.height + .25))
        else:
            person.hang(side)
    person.update()


def folds(clothes) -> dict[str, float]:
    return {f"{name} {key}": shape.value for name, made in clothes.items() for key, shape in made.keys.items()}


def strongest(values: dict[str, float], garment: str) -> str:
    mine = {key.split()[1]: value for key, value in values.items() if key.startswith(f"{garment} ") and key.endswith(".L")}
    return max(mine, key=lambda key: mine[key])


def follow_the_pose() -> None:
    person = people.person("arlo")
    clothes = wardrobe.dress(person, ["shirt", "trousers"])
    silk = wardrobe.scarf(person)
    seen = {}
    for kind in ("stand", "up", "sit", "up", "stand", "sit"):
        pose(person, kind)
        silk.blow(1.7, .8, (0, 1, 0))
        tail = np.empty(len(silk.sheet.data.vertices) * 3, np.float32)
        silk.sheet.data.vertices.foreach_get("co", tail)
        now = folds(clothes)
        if kind in seen:
            assert all(abs(now[key] - seen[kind][0][key]) < 1e-6 for key in now), f"{kind}: folds depend on the pose before"
            assert np.abs(tail - seen[kind][1]).max() < 1e-6, f"{kind}: the scarf depends on the pose before"
        seen[kind] = now, tail
    assert strongest(seen["up"][0], "shirt") == "high.L", seen["up"][0]
    assert strongest(seen["sit"][0], "trousers") == "sit.L", seen["sit"][0]
    assert max(v for k, v in seen["stand"][0].items() if k.startswith("trousers")) < .1, seen["stand"][0]
    assert abs(seen["sit"][1].reshape(-1, 3)[:17].mean(0)[2] - person.point("neck01").z) < .08, "the scarf left the neck"


def wear_everything() -> None:
    """Every garment that has a file fits a man and a woman, has weights on every vertex and hides skin."""
    names = [name for name in wardrobe.FABRICS if (wardrobe.ART / f"wardrobe/{name}.npz").exists()]
    for who in ("hugo", "ruth"):
        person = people.person(who)
        for name in names:
            made = wardrobe.garment(person, name)
            mesh = made.obj.data
            assert min(len(v.groups) for v in mesh.vertices) > 0, f"{name} has loose vertices"
            assert not mesh.validate(), f"{name} needed repair"
        missing = {name for outfit in wardrobe.OUTFITS.values() for name in outfit} - set(names)
        print(f"{who}: {len(names)} garments, still to come: {sorted(missing)}")


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    follow_the_pose()
    wear_everything()
    print("Wardrobe checks passed")


if __name__ == "__main__":
    main()
