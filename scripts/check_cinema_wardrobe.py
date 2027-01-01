"""Check the wardrobe kit without rendering.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_wardrobe.py

Folds and the scarf must follow the pose that `person.update` just solved, before Blender evaluates the rig,
and must not depend on the pose before it.
"""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_people as people
import cinema_wardrobe as wardrobe
import wardrobe_hair as hairs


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
    clothes = wardrobe.dress(person, ["jacket", "trousers"])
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
    assert strongest(seen["up"][0], "jacket") == "high.L", seen["up"][0]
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
        assert not missing, f"no file for {sorted(missing)}"
        print(f"{who}: {len(names)} garments fit")


def tuck_and_hem() -> None:
    """A tucked shirt ends inside the waistband, and the shin stays visible under a hem that rides up."""
    person = people.person("kenji")
    clothes = wardrobe.dress(person, "office", tuck=True)
    shirt = np.array([v.co for v in clothes["shirt"].obj.data.vertices])
    band = np.array([v.co for v in clothes["trousers"].obj.data.vertices])
    torso = shirt[np.abs(shirt[:, 0]) < .20]
    assert band[:, 2].max() - .10 < torso[:, 2].min(), "the shirt hangs over the trousers"
    waist = torso[torso[:, 2] < torso[:, 2].min() + .02]
    ring = band[band[:, 2] > band[:, 2].max() - .03]
    assert np.abs(waist[:, 0]).max() < np.abs(ring[:, 0]).max() + .002, "the shirt stands outside the waistband"
    group = person.body.vertex_groups["covered"].index
    shin = [v for v in person.body.data.vertices[:13380] if .12 < v.co.z < .22]
    assert not any(g.group == group and g.weight > .5 for v in shin for g in v.groups), "the shin is masked near the hem"


def face_hair() -> None:
    """The UV coordinate that carries a root lies on the skin where the root is, also beside the seam along the lips."""
    person = people.person("bruno")
    mesh = person.body.data
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    flat = [Vector((u, v, 0)) for u, v in uv.reshape(-1, 2)]
    mesh.calc_loop_triangles()
    corners = [tuple(t.loops) for t in mesh.loop_triangles]
    tree = BVHTree.FromPolygons(flat, corners)
    for kind in ("moustache", "beard", "stubble"):
        strands = wardrobe.beard(person, kind).data
        away = 0.
        for curve, spot in zip(strands.curves, strands.attributes["surface_uv_coordinate"].data, strict=True):
            place, _, face, _ = tree.find_nearest((*spot.vector, 0))
            skin = barycentric_transform(place, *(flat[k] for k in corners[face]),
                                         *(mesh.vertices[mesh.loops[k].vertex_index].co for k in corners[face]))
            away = max(away, (skin - strands.points[curve.first_point_index].position).length)
        assert away < .004, f"a {kind} hair is tied to skin {away * 1000:.0f} mm away"


def thick_beards() -> None:
    """Hair hides most of the skin it grows on. Only this tells: a preview draws even a hair too thin to see a pixel wide."""
    person = people.person("bruno")
    base = np.asarray(person.base, float)[:13380]
    phi, zn, tri, _ = hairs._layout()
    sides = base[tri]
    area = np.linalg.norm(np.cross(sides[:, 1] - sides[:, 0], sides[:, 2] - sides[:, 0]), axis=1) / 2
    for kind, cheap, least in (("beard", False, .70), ("goatee", False, .70), ("moustache", False, .70), ("beard", True, .45)):
        data = wardrobe.beard(person, kind, cheap=cheap).data
        points, width = np.empty(len(data.points) * 3, np.float32), np.empty(len(data.points), np.float32)
        data.attributes["position"].data.foreach_get("vector", points)
        data.attributes["radius"].data.foreach_get("value", width)
        points, width = points.reshape(len(data.curves), -1, 3), width.reshape(len(data.curves), -1) * 2
        hair = (np.linalg.norm(np.diff(points, axis=1), axis=2) * (width[:, 1:] + width[:, :-1]) / 2).sum()
        skin = (area * hairs._face(kind)(phi[tri].mean(1), zn[tri].mean(1), sides[..., 0].mean(1))).sum()
        # Strands fall across each other at random.
        cover = 1 - np.exp(-hair / skin)
        print(f"{kind}{' cheap' if cheap else ''}: {hair * 1e4:.0f} cm2 of hair on {skin * 1e4:.0f} cm2 of skin hides {cover:.0%}")
        assert cover > least, f"a {kind} hides only {cover:.0%} of the skin below it"


def arms_stay() -> None:
    """A wide skirt or coat beside a hanging arm does not hide the arm."""
    for who, outfit in (("mara", "sundress"), ("ruth", "blouse_skirt"), ("arlo", "trench")):
        person = people.person(who)
        wardrobe.dress(person, outfit)
        group = person.body.vertex_groups["covered"].index
        wrist = abs(person.rig.data.bones["wrist.L"].head_local.x)
        hand = [v for v in person.body.data.vertices[:13380] if abs(v.co.x) > wrist]
        # At the waist of a sitting man the coat lies up to 8 cm further in than the trousers would.
        lost = sum(any(g.group == group and g.weight > .5 for g in v.groups) for v in hand)
        assert not lost, f"{outfit} hides {lost} points of the hands"


def _open(point, start: float, trees) -> bool:
    """Whether nothing lies within 30 cm in front of a point of a surface."""
    return all(tree.ray_cast(point.co + start * point.normal, point.normal, .30)[0] is None for tree in trees)


def coat_covers() -> None:
    """In a coat, sitting or crouching, no leg skin shows and no gap opens where trousers were left out."""
    person = people.person("victor")
    clothes = wardrobe.dress(person, "trench")
    coat, trousers = clothes["coat"], clothes["trousers"]

    def covered(obj) -> np.ndarray:
        group = obj.vertex_groups["covered"].index
        return np.array([any(g.group == group and g.weight > .5 for g in v.groups) for v in obj.data.vertices])

    gone, bare = covered(trousers.obj), ~covered(person.body)[:13380]
    base = np.array([v.co for v in person.body.data.vertices[:13380]])
    legs = np.flatnonzero(bare & (base[:, 2] > .25) & (base[:, 2] < 1.) & (np.abs(base[:, 0]) < .3))
    for obj in (coat.obj, trousers.obj, person.body):
        for modifier in obj.modifiers:
            modifier.show_viewport = modifier.type == "ARMATURE"
    left = trousers.tri[:trousers.shell]
    left = left[~gone[left].any(1)]
    for kind in ("sit", "crouch"):
        pose(person, "sit" if kind == "sit" else "stand")
        if kind == "crouch":
            person.crouch((0, 0, 0), 0., .84)
            person.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        shell, legwear, skin = (obj.evaluated_get(depsgraph).data.vertices for obj in (coat.obj, trousers.obj, person.body))
        over = BVHTree.FromPolygons([v.co[:] for v in shell], coat.tri[:coat.shell].tolist())
        under = BVHTree.FromPolygons([v.co[:] for v in legwear], left.tolist())
        # On the inside of the thighs the other leg is what covers.
        trees = (over, under)
        shown = sum(_open(skin[i], .0005, trees) for i in legs)
        assert shown < 5, f"{kind}: {shown} points of the legs show through"
        # In the crease of the hip the cloth faces every way, so a coat right beside it counts as well.
        lost = sum(_open(legwear[i], -.05, trees) and over.find_nearest(legwear[i].co)[3] > .03 for i in np.flatnonzero(gone))
        assert lost < .005 * gone.sum(), f"{kind}: a gap of {lost} points where the trousers were left out"


def headwear() -> None:
    """Hats stay close to the skull, and a cap taken off comes back to the same place."""
    person = people.person("olga")
    top = np.asarray(person.base, float)[:13380, 2].max()
    for kind in (*wardrobe.HATS, "cap", "sport", "captain", "sweatband"):
        worn = wardrobe.hat(person, kind)
        z = np.array([v.co.z for v in worn.data.vertices])
        assert top - .16 < z.min() and z.max() < top + .13, f"{kind} sits at {z.min():.3f} to {z.max():.3f} m, the head ends at {top:.3f} m"
    pose(person, "stand")
    worn = wardrobe.hat(person, "captain")
    before = np.array([v.co for v in worn.data.vertices])
    place = wardrobe.doff(worn)
    after = np.array([place @ v.co for v in worn.data.vertices])
    assert np.abs(before - after).max() < 1e-5, "the cap moved when it was taken off"
    assert np.linalg.norm(np.mean([v.co for v in worn.data.vertices], 0)) < .06, "the origin is not at the band"
    eye = person.rig.data.bones["eye.L"].head_local
    spots = np.array([v.co for v in wardrobe.goggles(person).data.vertices])
    assert np.linalg.norm(spots - np.array(eye), axis=1).min() < .035, "the goggles miss the eyes"
    seat = wardrobe.harness(person)
    hip = person.rig.data.bones["upperleg01.L"].head_local
    assert (Vector(seat["hook"]) - Vector((0, hip.y, hip.z))).length < .25, "the harness hook is not in front of the hips"
    assert min(len(v.groups) for v in seat.data.vertices) > 0, "the harness has loose vertices"


def layers() -> None:
    """A shirt worn loose covers the belt all round, and a waistcoat covers the shirt, in every baked pose."""
    person = people.person("bruno")
    clothes = wardrobe.dress(person, ["shirt", "trousers", "waistcoat"])
    # At a sitting lap the hem of the shirt meets the trousers, so a few more points touch there.
    for inner, outer, most in (("trousers", "shirt", .02), ("shirt", "waistcoat", .01)):
        over, below = clothes[outer], clothes[inner]
        tri = [p.vertices[:] for p in over.obj.data.polygons[:over.shell]]
        seen = np.array([not v.groups or all(below.obj.vertex_groups[g.group].name != "covered" for g in v.groups)
                         for v in below.obj.data.vertices])
        assert seen.mean() < .95, f"nothing of the {inner} is left out under the {outer}"
        for pose in ("rest", *below.folds):
            tree = BVHTree.FromPolygons(over.shape(pose).tolist(), tri)
            points = below.shape(pose)[seen]
            out = 0
            for point in points:
                spot, normal, _, distance = tree.find_nearest(Vector(point))
                height = (Vector(point) - spot).dot(normal)
                out += .001 < height < .012 and distance**2 - height**2 < .003**2
            assert out < most * len(points), f"{pose}: {out} of {len(points)} points of the {inner} show through the {outer}"


def _posed(obj) -> np.ndarray:
    """Points in world space after folds and bones, before any point is masked or added."""
    shown = [m.show_viewport for m in obj.modifiers]
    for modifier in obj.modifiers:
        modifier.show_viewport = modifier.type == "ARMATURE"
    solved = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = solved.to_mesh()
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    solved.to_mesh_clear()
    for modifier, state in zip(obj.modifiers, shown, strict=True):
        modifier.show_viewport = state
    turn = np.array(obj.matrix_world)
    return points.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3]


def _covered(obj) -> np.ndarray:
    group = obj.vertex_groups["covered"].index
    return np.array([any(g.group == group for g in v.groups) for v in obj.data.vertices])


def coats_in_stride() -> None:
    """Trousers stay behind a jacket and a long coat while the wearer walks.

    The slit of a coat opens over the trailing leg, which may then cross the flap of the other side.
    """
    for who, outfit, outer in (("olga", ["shirtfront", "slacks", "jacket"], "jacket"), ("victor", "trench", "coat"),
                               ("victor", ["shirtfront_tie", "trousers", "overcoat"], "overcoat")):
        person = people.person(who)
        clothes = wardrobe.dress(person, outfit)
        coat, legs = clothes[outer], clothes.get("slacks") or clothes["trousers"]
        seen = ~_covered(legs.obj)
        trunk = coat.tri[:coat.shell]
        trunk = trunk[~coat.sleeve[trunk].any(1)]
        side = np.sign(coat.rest[trunk].mean(1)[:, 0])
        if outer != "jacket":
            hem, slit = coat.rest[coat.tri[:coat.shell], 2].min(), wardrobe._slit(coat)
            seen &= np.array([spot[2] > hem + .01 and slit.find(spot)[2] > .12 for spot in legs.rest])
        for phase in (0., .15, .3, .6, .8):
            person.reset()
            person.walk(phase, lambda d: (0, -d, 0.))
            person.update()
            tree = BVHTree.FromPolygons(_posed(coat.obj).tolist(), trunk.tolist())
            points, out = _posed(legs.obj), 0
            for i in np.flatnonzero(seen):
                spot, normal, face, distance = tree.find_nearest(Vector(points[i]))
                height = (Vector(points[i]) - spot).dot(normal)
                out += .0005 < height < .045 and distance**2 - height**2 < .003**2 and side[face] * legs.rest[i, 0] > 0
            print(f"{outer}: {out} of {seen.sum()} points of the trousers in front of it at {phase} of the stride")
            assert out < 10, f"{out} points of the trousers show through the {outer} at {phase} of the stride"


def sleeves_on_arms() -> None:
    """Folds baked for one pose must not end up in another: whatever the arms do, a sleeve stays round its arm."""
    for name in ("shirt", "shirt_tie", "rolled", "jacket"):
        person = people.person("arlo")
        worn = wardrobe.dress(person, [name, "trousers"])[name]
        for kind, wrist in {"ear": (-.20, .02, 1.66), "side": (-.72, -.05, 1.42), "ahead": (-.16, -.55, 1.34), "up": (-.32, -.12, 2.05)}.items():
            person.reset()
            person.stand((0, 0, 0))
            person.hang("L")
            person.arm("R", wrist=wrist)
            person.update()
            skin = BVHTree.FromPolygons(_posed(person.body)[:13380].tolist(), wardrobe._faces()[0].tolist())
            away = max(skin.find_nearest(Vector(point))[3] for point in _posed(worn.obj)[:len(worn.sleeve)][worn.sleeve])
            assert away < .08, f"the sleeve of a {name} hangs {away * 100:.0f} cm off the arm ({kind})"


def collar_with_arms_up() -> None:
    """Under a jacket or coat the shirt collar keeps its edge and stays inside the outer collar while both arms move."""
    for name in ("jacket", "coat"):
        person = people.person("hugo")
        clothes = wardrobe.dress(person, ["shirtfront_tie", "trousers", name])
        shirt, coat = clothes["shirtfront_tie"], clothes[name]
        tri, seen = shirt.tri[shirt.shell:], ~_covered(shirt.obj)
        edge = np.unique(np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]])), 1), axis=0)
        edge = edge[(shirt.rest[edge, 2] > shirt.rest[:, 2].max() - .09).all(1) & seen[edge].all(1)]
        length = np.linalg.norm(shirt.rest[edge[:, 0]] - shirt.rest[edge[:, 1]], axis=1)
        collar = np.unique(edge)
        for kind, (x, y, z) in {"up": (.32, -.12, .28), "ahead": (.16, -.6, -.4), "out": (.75, -.05, -.1)}.items():
            person.reset()
            person.stand((0, 0, 0))
            person.arm("L", wrist=(x, y, person.height + z))
            person.arm("R", wrist=(-x, y, person.height + z))
            person.update()
            points = _posed(shirt.obj)
            grown = np.linalg.norm(points[edge[:, 0]] - points[edge[:, 1]], axis=1) - length
            assert (grown > .004).sum() < 40, f"{(grown > .004).sum()} edges of the shirt collar are torn apart under a {name}, arms {kind}"
            over = BVHTree.FromPolygons(_posed(coat.obj).tolist(), coat.tri.tolist())
            under = BVHTree.FromPolygons(points.tolist(), shirt.tri[seen[shirt.tri].all(1)].tolist())
            neck, flecks = person.point("neck01"), 0
            for point in points[collar]:
                out = Vector((point[0] - neck.x, point[1] - neck.y, 0)).normalized()
                # From the front the shirt shows between the lapels.
                if out.y < -.6:
                    continue
                start, way = Vector(point) + out * .15 + Vector((0, 0, .05)), -(out * .15 + Vector((0, 0, .05))).normalized()
                shirt_at, side = under.ray_cast(start, way)[3], out.cross(Vector((0, 0, 1))) * .012
                around = (side, -side, Vector((0, 0, .012)), Vector((0, 0, -.012)))
                if shirt_at is not None and shirt_at < (over.ray_cast(start, way)[3] or 9) - .0003:
                    # Coat on all four sides, and this side of the neck.
                    coats = [over.ray_cast(start + step, way)[3] or 9 for step in around]
                    flecks += max(coats) < shirt_at + .03 and all(
                        at < (under.ray_cast(start + step, way)[3] or 9) for at, step in zip(coats, around, strict=True))
            assert flecks < 3, f"{flecks} points of the shirt collar show through the collar of a {name}, arms {kind}"


def suit_front() -> None:
    """The shirt stays under a jacket's shoulder when an arm rises, and the tie knot fills the gap between the collar points."""
    person = people.person("hugo")
    clothes = wardrobe.dress(person, "suit")
    shirt, jacket = clothes["shirtfront_tie"], clothes["jacket"]
    # Within 20 mm of the jacket's edge the collar rises out of it.
    edge = wardrobe._border(jacket.rest, jacket.tri[:jacket.shell])
    seen = ~_covered(shirt.obj) & np.array([point[2] > 1.2 and edge.find(Vector(point))[2] > .02 for point in shirt.rest])
    for raised in (False, True):
        person.reset()
        person.stand((0, 0, 0))
        person.hang("L")
        person.hang("R")
        if raised:
            person.arm("R", wrist=(-.12, -.42, 1.47))
        person.update()
        tree = BVHTree.FromPolygons(_posed(jacket.obj).tolist(), jacket.tri[:jacket.shell].tolist())
        points = _posed(shirt.obj)
        out = 0
        for point in points[seen]:
            spot, normal, _, distance = tree.find_nearest(Vector(point))
            height = (Vector(point) - spot).dot(normal)
            out += .0005 < height < .012 and distance**2 - height**2 < .003**2
        assert not out, f"{out} points of the shirt show through the jacket, arm {'raised' if raised else 'down'}"
        cloth = BVHTree.FromPolygons(points.tolist(), shirt.tri.tolist())
        skin = BVHTree.FromObject(person.body, bpy.context.evaluated_depsgraph_get())
        # The front of the collar, 3 to 15 mm below its upper edge.
        front = points[(np.abs(points[:, 0]) < .02) & (points[:, 1] < person.point("neck01").y)]
        for down in (.003, .009, .015):
            start = Vector((0, front[:, 1].min() - .3, front[:, 2].max() - down))
            way = Vector((0, 1, 0))
            near, bare = cloth.ray_cast(start, way)[3], skin.ray_cast(start, way)[3]
            assert near is not None and (bare is None or near < bare), f"the throat shows between the collar points, {down * 1000:.0f} mm down"


def cheap_layers() -> None:
    """Shorts stay under the shirt of a background figure as well."""
    person = people.person("bruno", far=True)
    clothes = wardrobe.dress(person, ["camp", "shorts"], cheap=True)
    shirt, shorts = clothes["camp"], clothes["shorts"]
    pose(person, "stand")
    tree = BVHTree.FromPolygons(_posed(shirt.obj).tolist(), shirt.tri[:shirt.shell].tolist())
    out = 0
    for point in _posed(shorts.obj)[~_covered(shorts.obj)]:
        spot, normal, _, distance = tree.find_nearest(Vector(point))
        height = (Vector(point) - spot).dot(normal)
        out += .0005 < height < .03 and distance**2 - height**2 < .003**2
    assert out < 20, f"{out} points of the shorts show through a cheap shirt"


def skirt_seated() -> None:
    """Between the knees of someone who sits in a skirt one sees a dark slip, not into the blouse."""
    person = people.person("ruth")
    clothes = wardrobe.dress(person, "blouse_skirt")
    pose(person, "sit")
    body, skirt, blouse = person.body, clothes["skirt"], clothes["blouse"]
    trees = []
    # Skin of the legs more than 8 cm above the hem that the slip leaves bare.
    base = np.asarray(person.base, float)
    slip = len(body.data.materials) - 1
    hidden = _covered(body)
    bare = [f.material_index != slip and base[list(f.vertices), 2].mean() > skirt.rest[:, 2].min() + .08
            for f in body.data.polygons if not hidden[list(f.vertices)].any()]
    for obj in (body, skirt.obj, blouse.obj):
        gone = _covered(obj) if "covered" in obj.vertex_groups else np.zeros(len(obj.data.vertices), bool)
        faces = [f.vertices[:] for f in obj.data.polygons if not gone[list(f.vertices)].any()]
        trees.append(BVHTree.FromPolygons(_posed(obj).tolist(), faces))
    knee = (person.point("lowerleg01.L") + person.point("lowerleg01.R")) / 2
    met = skin = 0
    for height in (-.3, 0, .1):
        for x in np.linspace(-.06, .06, 13):
            for z in np.linspace(-.05, .15, 21):
                eye = knee + Vector((x * 2, -2, height))
                sight = (knee + Vector((x, 0, z)) - eye).normalized()
                hits = [tree.ray_cast(eye, sight) for tree in trees]
                far = [np.inf if hit[3] is None else hit[3] for hit in hits]
                # Over the lap one sees the front of the blouse, which is right; under it, its inside.
                met += far[2] < min(far[:2]) and hits[2][1].dot(sight) > 0
                skin += far[0] < min(far[1:]) and bare[hits[0][2]]
    assert not met, f"{met} of 819 lines of sight past the knees end inside the blouse"
    assert not skin, f"{skin} of 819 lines of sight past the knees end on bare skin above the slip"


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    follow_the_pose()
    tuck_and_hem()
    layers()
    coats_in_stride()
    sleeves_on_arms()
    suit_front()
    collar_with_arms_up()
    cheap_layers()
    skirt_seated()
    coat_covers()
    arms_stay()
    face_hair()
    thick_beards()
    headwear()
    wear_everything()
    print("Wardrobe checks passed")


if __name__ == "__main__":
    main()
