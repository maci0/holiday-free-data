"""Geometry checks for the people kit. No rendering, about ten seconds.

    blender -b --factory-startup --python-exit-code 1 -P scripts/check_cinema_people.py
"""

import sys
from itertools import pairwise
from math import pi
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_people as people
from cinema_wardrobe import hair


def solved(who: people.Person) -> np.ndarray:
    return np.array([who.matrix(bone) for bone in who.order])


def gaze(who: people.Person, target: Vector) -> float:
    """Angle between the face and a target, in radians."""
    face = who.matrix("head").to_3x3() @ Vector((0, -1, 0))
    return face.angle(target - (who.point("eye.L") + who.point("eye.R")) / 2)


def main() -> None:
    faults: list[str] = []

    def expect(good: object, fault: str) -> None:
        if not good:
            faults.append(fault)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    who = people.person("arlo", detail=0)

    # The same request gives the same pose, whatever came before.
    def wave() -> None:
        who.reset()
        who.stand((1, 2, 0), .4)
        who.arm("R", (.5, 1.6, 1.7), palm=(0, -1, 0), fingers=(0, 0, 1))
        who.look((0, -5, 1.5))
        who.update()
    wave()
    before = solved(who)
    who.reset()
    who.swim(3.2, (0, 0, 0))
    who.update()
    wave()
    expect(np.abs(solved(who) - before).max() < 1e-6, "A pose depends on the one before it")

    # A foot that carries weight stays where it is through a step.
    def path(d: float) -> tuple[float, float, float]:
        return d, 0., people.facing(1, 0)
    spots: dict[str, list[Vector]] = {"L": [], "R": []}
    for k in range(60):
        who.reset()
        who.walk(k * .04, path)
        who.update()
        for side in "LR":
            spots[side].append(who.point(f"toe1-1.{side}"))
    for side, track in spots.items():
        held = [(a - b).length for a, b in pairwise(track) if max(a.z, b.z) < min(p.z for p in track) + .004]
        expect(held and max(held) < .012, f"Foot {side} slides {max(held, default=9.):.3f} m in a frame while it is planted")

    # A gripped bar lies in the fingers.
    who.reset()
    who.stand()
    bar = Vector((-.25, -.40, 1.15))
    who.grip("R", bar, (0, 0, 1), .017)
    who.update()
    expect((who.held("R", .017).translation - bar).length < .004, "The hand misses the bar it grips")

    # What is asked of a hanging arm after the gait replaces the gait's own swing, and a load damps it.
    def ahead(load: str) -> float:
        reach = []
        for k in range(12):
            who.reset()
            who.walk(k * .12, lambda d: (0, -d, 0))
            if load == "carry":
                who.carry("R", out=.24)
            elif load == "hang":
                who.hang("R", swing=.6, bend=0.)
            who.update()
            reach.append(who.point("spine01").y - who.point("wrist.R").y)
        return max(reach) - min(reach)
    free, loaded, fixed = ahead(""), ahead("carry"), ahead("hang")
    expect(.05 < loaded < .6 * free, f"A loaded arm swings {loaded:.2f} m, a free one {free:.2f} m")
    expect(fixed < .3 * free, f"An arm told to hang still swings {fixed:.2f} m with the gait")

    # solve() places the body well enough to aim a hand at the mouth.
    who.reset()
    who.stand()
    who.look((1, -3, 1.2))
    who.shrug(.3)
    who.breathe(1.)
    who.solve()
    lips = who.mouth().translation.copy()
    who.arm("R", lips + Vector((-.03, -.05, -.15)))
    who.update()
    expect((who.mouth().translation - lips).length < .003, "The mouth moves between solve() and update()")

    # Face down on the forearms, look() still finds something close under the chin.
    who.reset()
    who.lie((0, 0, 0), up=False, prop=True)
    who.update()
    ahead = who.mouth().translation
    book = Vector((ahead.x, ahead.y + .22, .03))
    free = gaze(who, book)
    who.reset()
    who.lie((0, 0, 0), up=False, prop=True)
    who.look(book, head=1.)
    who.update()
    expect(gaze(who, book) < min(.55, free), f"The face misses the book by {gaze(who, book):.2f} rad")

    # Clenched eyes close, whatever the resting lids do.
    who.face(blink=1.)
    who.update()
    keys = who.body.data.shape_keys.key_blocks
    expect(abs(keys["eyeBlinkLeft"].value - 1) < 1e-6, "A full blink leaves the lid open")
    who.remove()

    # Teeth stay behind closed lips, and a grin brings them close enough to catch the light.
    def teeth(someone: people.Person, **face: float) -> list[float]:
        """Metres from the lips back to every tooth seen from the front."""
        someone.reset()
        someone.stand()
        someone.face(**face)
        someone.update()
        bpy.context.view_layer.update()
        graph, lips, seen = bpy.context.evaluated_depsgraph_get(), someone.mouth().translation, []
        for x in range(-24, 25, 4):
            for z in range(-10, 11, 2):
                hit, at, _, _, thing, _ = bpy.context.scene.ray_cast(graph, lips + Vector((x, -60, z)) / 1000, Vector((0, 1, 0)))
                if hit and thing.name.split(".")[0] == someone.parts["teeth"].name:
                    seen.append(at.y - lips.y)
        return seen
    for name in ("mara", "bruno"):
        someone = people.person(name, detail=0)
        for face in ({}, {"press": 1.}, {"pucker": 1.}, {"frown": 1.}, {"mouthRollUpper": 1., "mouthRollLower": 1.}):
            # Between parted lips one may see teeth, but well inside.
            expect(min(teeth(someone, **face), default=1.) > .005, f"{name}'s teeth come through closed lips with {face}")
        grin = teeth(someone, grin=1., jaw=.05)
        expect(grin and min(grin) < .0115, f"{name}'s teeth are {1000 * min(grin, default=9.):.1f} mm behind the lips of a grin")
        someone.remove()

    # A frozen figure keeps its size and is one mesh.
    far = people.person("ruth", far=True)
    hair(far, "bob", "grey", cheap=True)
    far.reset()
    far.sit((0, 0, .45), pi / 3)
    far.update()
    figure = people.freeze(far, "sitting")
    high = max(v.co.z for v in figure.data.vertices)
    expect(any("Hair" in slot.name for slot in figure.data.materials), "The frozen figure lost its hair")
    expect(1. < high < 1.35, f"The frozen sitter is {high:.2f} m tall")
    far.remove()
    expect("sitting" in bpy.data.objects, "remove() takes the frozen figure with it")
    if faults:
        raise SystemExit("\n".join(faults))
    print("People kit checks passed")


if __name__ == "__main__":
    main()
