"""Grow scalp and face hair as render curves from the rest head of a cast member.

Roots and lengths are laid out in two head coordinates stored for the shared base mesh: `phi`, the
azimuth from the nose in degrees (0 front, 180 nape, both sides alike), and `zn`, the height as a share
of chin to crown. The same style therefore fits every head. Growth uses a fixed seed and no simulation.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cache
from math import pi, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ART = Path(__file__).resolve().parents[1] / "art/film-assets"
Array = np.ndarray


@dataclass(frozen=True)
class Style:
    """Lengths in metres. `comb` maps (phi, zn, side, x) of a root to a direction: right, back, up."""

    length: Callable[[Array, Array, Array], Array]
    comb: Callable[[Array, Array, Array], Array]
    lift: float = .3
    volume: float = .006
    fall: float = .5
    clump: float = .35
    frizz: float = .002
    wave: tuple[float, float] = (0., .05)
    part: float | None = None
    strands: int = 52000
    points: int = 9
    gather: tuple[float, float, float] | None = None
    tail: float = 0.
    female: bool = False
    bald: bool = False
    lean: float = .10  # How far neighbouring locks turn from the comb direction, in radians.


def step(x: Array, low: float, high: float) -> Array:
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v: Array) -> Array:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _stack(right: Array | float, back: Array | float, up: Array | float, like: Array) -> Array:
    return np.stack([np.broadcast_to(np.asarray(part, float), like.shape) for part in (right, back, up)], -1)


def _sides(phi: Array, zn: Array, top: float, side: float, nape: float) -> Array:
    """Taper from the crown through the sides to short sideburns and the nape."""
    length = side + (top - side) * step(zn, .60, .90)
    length = length * (.22 + .78 * step(zn, .28, .64))
    return length + (nape - length) * step(phi, 125, 160) * step(-zn, -.48, -.14)


def _parted(phi: Array, zn: Array, x: Array) -> Array:
    over = step(zn, .70, .88)
    front = step(-phi, -80, -40)
    # A narrow parting: beside it everything falls to its own side. At the front the hair rises before it falls.
    away = np.clip((x - .034) / .004, -1, 1) * step(-phi, -150, -105)
    return _stack(away * (.20 + .9 * over), .85 - .1 * over + .5 * over * (1 - np.abs(away)),
                  -.62 + .50 * over + .35 * over * front, phi)


def _back(phi: Array, zn: Array, x: Array) -> Array:
    over = step(zn, .68, .88)
    return _stack(np.sign(x) * .12, .75 + .25 * over, -.75 * (1 - over), phi)


def _down(phi: Array, zn: Array, x: Array) -> Array:
    beside = np.clip((x - .02) / .010, -1, 1)
    # The front edge by the parting is combed to the side as well, or it would fall over the forehead.
    edge = step(-np.abs(x - .02), -.055, -.02) * step(-phi, -60, -35)
    over = np.maximum(step(zn, .8, .97), edge)
    # Behind the crown there is no parting: the hair hangs straight down.
    away = beside * step(-phi, -140, -95)
    # Strands on the parting run back along it and close it.
    back = .25 * step(-phi, -60, -10) + .8 * over * (1 - np.abs(beside))
    return _stack(away * (.15 + .85 * over), back, -1 + .5 * over, phi)


def _crown(phi: Array, zn: Array, x: Array) -> Array:
    # Always a little to one side: where strands part both ways the scalp shows.
    return _stack(.20 + .17 * np.sin(phi * .11 - x * 60 + .6), -.55 + .30 * np.cos(x * 45), -.45 * (1 - step(zn, .7, .95)), phi)


STYLES: dict[str, Style] = {
    "side_part": Style(lambda p, z, x: _sides(p, z, .072, .024, .011), _parted, .50, .017, .35, .45, .0018, part=.034),
    "swept": Style(lambda p, z, x: _sides(p, z, .085, .034, .018), _back, .46, .017, .25, .5, .0018),
    "crew": Style(lambda p, z, x: _sides(p, z, .017, .006, .004), _back, 1.3, .010, .05, .15, .0008, points=5),
    "buzz": Style(lambda p, z, x: _sides(p, z, .005, .003, .002), _back, 1.6, .004, .0, .0, .0003, points=3),
    "messy": Style(lambda p, z, x: _sides(p, z, .062, .030, .020), _crown, .55, .018, .3, .85, .002, (.004, .045),
                   lean=.45),
    "curly": Style(lambda p, z, x: _sides(p, z, .055, .022, .012), _crown, .9, .024, .1, .75, .003, (.0065, .017),
                   points=16),
    "fringe": Style(lambda p, z, x: _sides(p, z, .040, .020, .012), _down, .25, .006, .5, .35, .0018, bald=True),
    "bob": Style(lambda p, z, x: .23 + .05 * step(z, .6, .95) - .10 * step(p, 130, 165), _down, .30, .012, .95, .5,
                 .0025, (.002, .11), .02, points=16, female=True),
    "long": Style(lambda p, z, x: .36 + .10 * step(z, .6, .95), _down, .30, .014, 1., .6, .003, (.007, .10), .02,
                  points=22, female=True),
    "tied": Style(lambda p, z, x: np.full_like(p, .16), _back, .12, .004, .1, .4, .0014, points=12,
                  gather=(0., .098, .60), tail=.24, female=True),
    "bun": Style(lambda p, z, x: np.full_like(p, .16), _back, .12, .004, .1, .4, .0014, points=12,
                 gather=(0., .098, .66), female=True),
}
# Melanin, redness and share of white strands. Greying hair keeps no red: sunlight turns it orange.
COLOURS: dict[str, tuple[float, float, float]] = {
    "black": (.96, .25, 0.), "dark": (.86, .38, 0.), "brown": (.70, .50, 0.), "chestnut": (.62, .72, 0.),
    "auburn": (.52, .95, 0.), "sandy": (.54, .06, .03), "blond": (.24, .45, 0.), "salt": (.94, .0, .36),
    "grey": (.88, .0, .64), "white": (.10, .0, .88),
}
# Share of its colour that a shade gives up. A thin strand of light melanin lets three times as much red as green
# through, so light hair glows orange against the light.
MUTED = {"sandy": .4}
# Absorption of brown and red melanin, and how a mass of hair looks for a given absorption, as the hair shader has them.
_BROWN, _RED, _RADIAL = np.array((.506, .841, 1.653)), np.array((.343, .733, 1.924)), .34


@cache
def _layout() -> tuple[Array, Array, Array, Array]:
    """Head coordinates and head triangles of the shared base mesh."""
    data = np.load(ART / "wardrobe/head.npz")
    return data["phi"].astype(float) / 100, data["zn"].astype(float) / 1e4, data["tri"].astype(int), data["skull"]


def _bust(base: Array) -> Array:
    """Body quads from the crown to the chest, for hair long enough to touch the shoulders."""
    data = np.load(ART / "people/base.npz")
    faces = data["faces"][data["face_group"] == 0]
    return faces[(base[faces][:, :, 2] > base[:, 2].max() - .55).all(1)]


def hairline(phi: Array, female: bool) -> Array:
    line = np.interp(phi, [0, 18, 32, 46, 58, 66, 71, 74, 86, 90, 99, 112, 118, 126, 145, 165, 180],
                     [.815, .82, .81, .775, .73, .66, .55, .34, .34, .60, .625, .60, .45, .27, .17, .12, .115])
    if female:
        line = line + np.interp(phi, [0, 30, 50, 64, 72, 78, 88, 92], [-.012, -.012, .01, .03, .09, .22, .2, 0])
    return line


def _scalp(phi: Array, zn: Array, style: Style) -> Array:
    line = hairline(phi, style.female)
    keep = step(zn - line, -.006, .035)
    keep[(phi > 84) & (phi < 122) & (zn > .26) & (zn < .635)] = 0
    if style.bald:
        keep *= 1 - .985 * step(zn, .72, .80) * step(-phi, -168, -140)
    return keep


def _face(kind: str) -> Callable[[Array, Array, Array], Array]:
    def moustache(phi: Array, zn: Array, x: Array) -> Array:
        w = np.abs(x)
        low = np.interp(w, [0, .012, .024, .032], [.232, .232, .205, .185])
        high = np.interp(w, [0, .010, .020, .032], [.272, .283, .262, .225])
        return step(zn - low, 0, .012) * step(high - zn, 0, .014) * step(.034 - w, 0, .005) * (phi < 60)

    def beard(phi: Array, zn: Array, x: Array) -> Array:
        w = np.abs(x)
        top = np.interp(phi, [0, 16, 30, 42, 56, 70, 76, 86], [.150, .160, .235, .255, .285, .40, .46, .40])
        low = np.interp(phi, [0, 40, 70, 90], [-.10, -.09, .0, .10])
        lip = np.hypot(w / .029, (zn - .196) / .050)
        soul = step(.008 - w, 0, .004) * step(zn, .13, .15) * step(-zn, -.165, -.15)
        area = step(top - zn, 0, .035) * step(zn - low, 0, .05) * step(lip, 1., 1.15) * step(88 - phi, 0, 6)
        return np.maximum(area, soul * .8)

    if kind == "moustache":
        return moustache
    if kind in {"beard", "stubble", "goatee"}:
        def both(phi: Array, zn: Array, x: Array) -> Array:
            area = np.maximum(moustache(phi, zn, x), beard(phi, zn, x))
            return area * step(46 - phi, 0, 10) if kind == "goatee" else area
        return both
    raise ValueError(f"Unknown face hair {kind}")


def _roots(base: Array, density: Callable[[Array, Array, Array], Array], number: int,
           rng: np.random.Generator) -> dict[str, Array]:
    phi, zn, tri, _ = _layout()
    a, b, c = (base[tri[:, k]] for k in range(3))
    cross = np.cross(b - a, c - a)
    area = np.linalg.norm(cross, axis=1)
    centre = density(phi[tri].mean(1), zn[tri].mean(1), base[tri][..., 0].mean(1))
    corner = np.max([density(phi[tri[:, k]], zn[tri[:, k]], base[tri[:, k], 0]) for k in range(3)], 0)
    weight = area * np.maximum(centre, corner)
    pick = rng.choice(len(tri), number * 2, p=weight / weight.sum())
    u, v = rng.random((2, len(pick)))
    flip = u + v > 1
    u, v = np.where(flip, 1 - u, u), np.where(flip, 1 - v, v)
    bary = np.stack((1 - u - v, u, v), 1)
    corners = tri[pick]
    at = np.einsum("nk,nkd->nd", bary, base[corners])
    p, z = (phi[corners] * bary).sum(1), (zn[corners] * bary).sum(1)
    keep = np.flatnonzero(rng.random(len(p)) < density(p, z, at[:, 0]))[:number]
    normal = np.zeros_like(base)
    for k in range(3):
        np.add.at(normal, tri[:, k], cross)
    nor = unit(np.einsum("nk,nkd->nd", bary, unit(normal)[corners]))
    return {"at": at[keep], "phi": p[keep], "zn": z[keep], "normal": nor[keep], "corners": corners[keep],
            "bary": bary[keep]}


def _guides(roots: dict[str, Array], base: Array, style: Style, tree: BVHTree, rng: np.random.Generator,
            layer: float = 1.) -> Array:
    """Trace guide strands over the skull, pushing each point outside the skin and the hair below it.

    `layer` is 1 for the outside of the hair and near 0 for the strands that lie on the scalp.
    """
    at, normal, phi, zn = roots["at"], roots["normal"], roots["phi"], roots["zn"]
    number, points = len(at), style.points
    comb = style.comb(phi, zn, at[:, 0])
    length = style.length(phi, zn, at[:, 0]) * rng.uniform(.86, 1.08, number)
    if number > 20:
        # Locks of about 15 mm each lean their own way. One smooth direction for all strands looks like fur.
        heads = KDTree(number // 5)
        for k, i in enumerate(rng.choice(number, number // 5, replace=False)):
            heads.insert(Vector(at[i]), k)
        heads.balance()
        lock = np.array([heads.find(Vector(point))[1] for point in at])
        turn = rng.normal(0, style.lean, number // 5)[lock][:, None]
        flat = unit(comb - normal * (comb * normal).sum(1, keepdims=True))
        comb = flat * np.cos(turn) + np.cross(normal, flat) * np.sin(turn)
        length = length * (1 + rng.uniform(-1.4, .8, number // 5)[lock] * style.lean)
    chin = base[_layout()[3] > 0, 2]
    low, high = float(chin.min()), float(base[:, 2].max())
    path = np.empty((number, points, 3))
    path[:, 0] = at - normal * .001
    middle = np.array([0., float(np.median(at[:, 1])), low + .72 * (high - low)])
    goal = None
    if style.gather:
        goal = np.array([style.gather[0], middle[1] + style.gather[1], low + style.gather[2] * (high - low)])
        length = np.linalg.norm(goal - at, axis=1) * 1.12
    heading = unit(normal * style.lift + unit(comb - normal * (comb * normal).sum(1, keepdims=True)))
    down = np.array([0, 0, -1.])
    # The hair is thin at its edge and reaches its full height a few centimetres inside.
    volume = style.volume * layer * (.18 + .82 * step(zn - hairline(phi, style.female), 0, .16))
    for k in range(1, points):
        share = k / (points - 1)
        here = path[:, k - 1]
        reach = np.empty((number, 3))
        outward = np.empty((number, 3))
        for i, point in enumerate(here):
            spot, face, _, _ = tree.find_nearest(Vector(point))
            reach[i], outward[i] = spot, face
        off = (here - reach)
        gap = np.linalg.norm(off, axis=1)
        drop = style.fall * float(step(np.array(share), .08, .34))
        aim = comb * (1 - drop) + down * drop * 1.4 if goal is None else goal - here
        flat = aim - outward * (aim * outward).sum(1, keepdims=True)
        near = step(-gap, -.05, -.008)[:, None]
        want = unit(unit(flat) * near + unit(aim) * (1 - near)) + down * style.fall * share * 1.2
        heading = unit(heading * (1.1 - .6 * share) + unit(want) * .9)
        new = here + heading * (length / (points - 1))[:, None]
        # Below the jaw the strands also clear a collar.
        clear = volume * min(1., share * 2.5) + .0008 + .018 * step(low - new[:, 2], .02, .09)
        for i, point in enumerate(new):
            spot, face, _, _ = tree.find_nearest(Vector(point))
            depth = (Vector(point) - spot).dot(face)
            if depth < clear[i] and (Vector(point) - spot).length < .06:
                new[i] = spot + face * clear[i]
        if goal is not None:
            new += (goal - new) * step(np.array(share), .6, 1.)
        elif style.female:
            # Long hair falls beside the face, not across it.
            height = (new[:, 2] - low) / (high - low)
            low_down = step(-height, -.88, -.68)
            clear_x = .070 * step(middle[1] - .030 - new[:, 1], 0, .03) * low_down
            side = np.where(at[:, 0] > (style.part or 0.), 1., -1.)
            # The two halves separate at the parting and pass the face on either side of its middle.
            centre = (style.part or 0.) * (1 - low_down)
            new[:, 0] = centre + side * np.maximum(side * (new[:, 0] - centre), clear_x)
        path[:, k] = new
        moved = new - here
        heading = unit(moved)
    return path


def _children(roots: dict[str, Array], guide_roots: dict[str, Array], outer: Array, inner: Array, style: Style,
              rng: np.random.Generator) -> Array:
    """Strands between their three nearest guides, spread through the depth between the outer and inner layer."""
    number, points = len(roots["at"]), style.points
    guides = outer
    parts: list[tuple[Array, Array]] = [(np.arange(number), np.arange(len(guides)))]
    if style.part is not None:
        behind, back = roots["phi"] > 125, guide_roots["phi"] > 110
        parts = [(np.flatnonzero(~behind & ((roots["at"][:, 0] > style.part) == side)),
                  np.flatnonzero((guide_roots["at"][:, 0] > style.part) == side)) for side in (False, True)]
        parts.append((np.flatnonzero(behind), np.flatnonzero(back)))
    index = np.zeros((number, 3), int)
    weight = np.zeros((number, 3))
    for mine, theirs in parts:
        tree = KDTree(len(theirs))
        for k, g in enumerate(theirs):
            tree.insert(Vector(guide_roots["at"][g]), k)
        tree.balance()
        for i in mine:
            for slot, (_, k, distance) in enumerate(tree.find_n(Vector(roots["at"][i]), 3)):
                index[i, slot], weight[i, slot] = theirs[k], 1 / (distance + .002)
    weight /= weight.sum(1, keepdims=True)
    share = np.linspace(0, 1, points)
    shape = np.einsum("nk,nkpd->npd", weight, guides[index] - guides[index][:, :, :1])
    near = guides[index[:, 0]] - guides[index[:, 0]][:, :1]
    depth = np.sqrt(rng.random(number))[:, None, None]
    under = np.einsum("nk,nkpd->npd", weight, inner[index] - inner[index][:, :, :1])
    shape = shape * depth + under * (1 - depth)
    near = near * depth + (inner[index[:, 0]] - inner[index[:, 0]][:, :1]) * (1 - depth)
    path = roots["at"][:, None] + shape
    # Locks: strands lean towards their nearest guide, more at the tips.
    lock = guides[index[:, 0]][:, :1] + near
    pull = style.clump * share * rng.uniform(.45, 1.2, number)[:, None]
    path += (lock - path) * np.clip(pull, 0, .93)[..., None]
    # Uneven ends, or the hair stops at one line like a bowl.
    cut = rng.uniform(.80 if style.female else .55, 1.05, number)[:, None, None]
    path = path[:, :1] + (path - path[:, :1]) * cut
    size, pitch = style.wave
    along = np.linalg.norm(np.diff(path, axis=1), axis=2).cumsum(1)
    along = np.concatenate((np.zeros((number, 1)), along), 1)
    if size:
        phase = (index[:, 0] * 2.399) % tau + rng.normal(0, .35, number)
        turn = along / pitch * tau + phase[:, None]
        a = unit(np.cross(unit(path[:, -1] - path[:, 0]), [.3, .2, 1.]))
        b = np.cross(unit(path[:, -1] - path[:, 0]), a)
        grow = np.minimum(1, share * 3)[None]
        path += size * grow[..., None] * (np.cos(turn)[..., None] * a[:, None] + np.sin(turn)[..., None] * b[:, None])
    # About one strand in seventy strays from its lock.
    stray = (rng.random(number) < .014)[:, None] * min(.0035, .10 * float(along[:, -1].mean()))
    drift = rng.normal(0, 1, (number, 3)) * (style.frizz + stray)
    bend = rng.normal(0, style.frizz * .5, (number, 3))
    path += drift[:, None] * share[None, :, None]**1.5 + bend[:, None] * np.sin(share * pi)[None, :, None]
    path[:, 0] = roots["at"] - roots["normal"] * .001
    return path


def _mute(melanin: float, redness: float, share: float) -> tuple[float, tuple[float, float, float, float]]:
    """Melanin and tint for the same brightness with less colour. The tint takes away what the melanin lets through."""
    r = _RADIAL
    scale = ((((.245 * r + 5.574) * r - 10.73) * r + 2.532) * r - .215) * r + 5.969
    unit = _BROWN * (1 - redness) + _RED * redness
    mass = np.exp(-np.sqrt(-np.log(1 - melanin) * unit) * scale)
    grey = float(mass @ (.2126, .7152, .0722))
    wanted = (np.log(mass + share * (grey - mass)) / scale)**2
    amount = float((wanted / unit).min())
    tint = np.exp(-np.sqrt(np.maximum(wanted - amount * unit, 0)) * scale)
    return 1 - float(np.exp(-amount)), (float(tint[0]), float(tint[1]), float(tint[2]), 1.)


def material(name: str, colour: str | tuple[float, float, float], rough: float = .28) -> bpy.types.Material:
    """Principled hair with natural pigment; a per-strand `white` value bleaches single hairs."""
    melanin, redness, white = COLOURS[colour] if isinstance(colour, str) else colour
    melanin, tint = _mute(melanin, redness, MUTED.get(colour, 0.) if isinstance(colour, str) else 0.)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    assert tree is not None
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    fibre = tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    fibre.parametrization = "MELANIN"
    grey = tree.nodes.new("ShaderNodeAttribute")
    grey.attribute_name = "white"
    pigment = tree.nodes.new("ShaderNodeMapRange")
    pigment.inputs["To Min"].default_value = melanin
    pigment.inputs["To Max"].default_value = min(melanin, .055)
    # Hair is darkest where it is youngest and least bleached, and dark roots separate the locks.
    strand = tree.nodes.new("ShaderNodeHairInfo")
    roots = tree.nodes.new("ShaderNodeMapRange")
    roots.inputs["From Max"].default_value = .55
    roots.inputs["To Min"].default_value = 1 - (1 - melanin)**1.9
    roots.inputs["To Max"].default_value = melanin
    tree.links.new(strand.outputs["Intercept"], roots.inputs["Value"])
    tree.links.new(roots.outputs["Result"], pigment.inputs["To Min"])
    tree.links.new(grey.outputs["Fac"], pigment.inputs["Value"])
    tree.links.new(pigment.outputs["Result"], fibre.inputs["Melanin"])
    for key, value in {"Melanin Redness": redness, "Roughness": rough, "Radial Roughness": _RADIAL, "Coat": .02,
                       "Random Color": .22, "Random Roughness": .25}.items():
        fibre.inputs[key].default_value = value
    fibre.inputs["Tint"].default_value = tint
    tree.links.new(fibre.outputs[0], out.inputs["Surface"])
    mat["white"] = white
    return mat


def _object(name: str, path: Array, radius: Array, mat: bpy.types.Material, rng: np.random.Generator) -> bpy.types.Object:
    data = bpy.data.hair_curves.new(name)
    number, points = path.shape[:2]
    data.add_curves([points] * number)
    data.attributes["position"].data.foreach_set("vector", path.astype(np.float32).ravel())
    thick = data.attributes.get("radius") or data.attributes.new("radius", "FLOAT", "POINT")
    thick.data.foreach_set("value", radius.astype(np.float32).ravel())
    white = data.attributes.new("white", "FLOAT", "CURVE")
    white.data.foreach_set("value", (rng.random(number) < mat["white"]).astype(np.float32))
    data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    scene.cycles_curves.shape = "RIBBONS"
    return obj


def follow(obj: bpy.types.Object, rig: bpy.types.Object, bone: str) -> None:
    """Carry an object that was modelled in rig space at rest on one bone."""
    rest = rig.data.bones[bone]
    obj.parent, obj.parent_type, obj.parent_bone = rig, "BONE", bone
    obj.matrix_parent_inverse = (rest.matrix_local @ Matrix.Translation((0, rest.length, 0))).inverted()


def hair(person, style: str = "side_part", colour: str | tuple[float, float, float] = "brown", *, seed: int = 1,
         strands: float = 1., cheap: bool = False, length: float = 1., under: float | None = None) -> bpy.types.Object:
    """Scalp hair on the head bone. `cheap` is for people under about 120 pixels tall.

    `under` drops the hair above that head height (0 chin, 1 crown), for heads in hats and helmets.
    """
    look = STYLES[style]
    if cheap:
        look = replace(look, strands=look.strands // 7, points=max(4, look.points // 2))
    rng = np.random.default_rng(seed)
    base = np.asarray(person.base, float)[:13380]
    if length != 1:
        original = look.length
        look = replace(look, length=lambda p, z, x: original(p, z, x) * length)

    def density(phi: Array, zn: Array, x: Array) -> Array:
        keep = _scalp(phi, zn, look)
        return keep if under is None else keep * step(under - zn, 0, .02)

    _, _, tri, _ = _layout()
    tree = BVHTree.FromPolygons(base.tolist(), _bust(base).tolist() if look.female else tri.tolist())
    guide_roots = _roots(base, density, 340 if cheap else 1300, rng)
    seed_now = int(rng.integers(1 << 30))
    outer, inner = (_guides(guide_roots, base, look, tree, np.random.default_rng(seed_now), layer) for layer in (1., .08))
    roots = _roots(base, density, int(look.strands * strands * (1 if under is None else .5)), rng)
    path = _children(roots, guide_roots, outer, inner, look, rng)
    if look.tail or style == "bun":
        path = _gathered(path, base, look, style == "bun", rng)
    taper = np.linspace(0, 1, path.shape[1])
    radius = (1 - .75 * taper**2.5) * rng.uniform(.75, 1.2, len(path))[:, None] * (.00012 if cheap else .000060)
    # Fine hairs at the edge let the hair fade into the skin.
    edge = step(roots["zn"] - hairline(roots["phi"], look.female), -.01, .06)
    radius[:len(edge)] *= (.5 + .5 * edge)[:, None]
    obj = _object(f"Hair {style}", path, radius, material(f"Hair {style} {colour}", colour), rng)
    follow(obj, person.rig, "head")
    return obj


def _gathered(path: Array, base: Array, look: Style, bun: bool, rng: np.random.Generator) -> Array:
    """Add the tail or the coil behind the point where tied hair meets."""
    knot = np.median(path[:, -1], 0)
    number = len(path) // 3
    points = path.shape[1]
    share = np.linspace(0, 1, points)
    angle, spread = rng.uniform(0, tau, number), np.sqrt(rng.random(number))
    if bun:
        turn = angle[:, None] + share * tau * 1.1
        tilt = rng.uniform(-1, 1, number) * pi * .5
        ring = .021 + .011 * np.cos(tilt)[:, None] + rng.normal(0, .0012, (number, 1))
        extra = np.stack((ring * np.cos(turn), .016 + .014 * np.sin(tilt)[:, None] + .003 * np.sin(turn * 3),
                          ring * np.sin(turn)), -1) + knot
        return np.concatenate((path, extra))
    drop = look.tail * rng.uniform(.8, 1.05, number)
    width = .009 + .016 * np.sin(share * pi * .8)
    offset = np.stack((np.cos(angle), np.sin(angle) * .7), -1) * spread[:, None]
    extra = np.empty((number, points, 3))
    extra[..., 0] = knot[0] + offset[:, :1] * width + .006 * np.sin(share * 7 + 1)
    extra[..., 1] = knot[1] + .036 * np.sin(share * pi * .55) + offset[:, 1:] * width
    extra[..., 2] = knot[2] + .012 * np.sin(np.minimum(1, share * 4) * pi) - drop[:, None] * share**1.15
    return np.concatenate((path, extra + rng.normal(0, .0016, extra.shape) * share[None, :, None]))


def beard(person, kind: str = "beard", colour: str | tuple[float, float, float] = "brown", *, length: float | None = None,
          seed: int = 3, cheap: bool = False) -> bpy.types.Object:
    """Face hair that follows jaw and lips. Kinds: beard, goatee, moustache, stubble."""
    rng = np.random.default_rng(seed)
    base = np.asarray(person.base, float)[:13380]
    # Strands, their length, points and width at the root. With thinner or fewer strands so much skin stays bare that a
    # beard vanishes in a full figure. EEVEE hides that: it draws every strand at least a pixel wide.
    number, size, points, width = {"beard": (30000, .017, 6, .000200), "goatee": (16000, .015, 6, .000200),
                                   "moustache": (3600, .016, 6, .000116), "stubble": (13000, .0016, 2, .000116)}[kind]
    size = length or size
    number, width = (number // 5, width * 3) if cheap else (number, width)
    roots = _roots(base, _face(kind), number, rng)
    at, normal, zn = roots["at"], roots["normal"], roots["zn"]
    side = np.sign(at[:, 0]) * step(np.abs(at[:, 0]), 0, .006)
    lip = (zn > .19) & (np.abs(at[:, 0]) < .036) & (roots["phi"] < 60)
    aim = np.where(lip[:, None], np.stack((side * 1.05, np.full(len(at), .12), np.full(len(at), -.62)), 1),
                   np.stack((side * .06, np.full(len(at), .10), np.full(len(at), -1.)), 1))
    flat = unit(aim - normal * (aim * normal).sum(1, keepdims=True))
    grow = size * rng.uniform(.55, 1.1, len(at)) * np.where(lip, .92, .55 + .45 * step(.2 - zn, 0, .15))
    share = np.linspace(0, 1, points)[None, :, None]
    lift = .55 if kind != "stubble" else 1.4
    path = (at[:, None] - normal[:, None] * .0006 + flat[:, None] * share * grow[:, None, None]
            + normal[:, None] * (lift * share * (1 - .62 * share)) * grow[:, None, None])
    path += rng.normal(0, size * .09, (len(at), 1, 3)) * share + rng.normal(0, size * .02, path.shape) * share
    radius = np.repeat(np.linspace(1, .35, points)[None], len(at), 0) * rng.uniform(.8, 1.25, len(at))[:, None] * width / 2
    obj = _object(f"Face hair {kind}", path, radius, material(f"Face hair {colour}", colour, .34), rng)
    _attach(obj, person, roots)
    return obj


def _attach(obj: bpy.types.Object, person, roots: dict[str, Array]) -> None:
    """Bind roots to the skin through its UV map, so shape keys and the jaw carry the strands."""
    body = person.body
    data = obj.data
    layer = body.data.uv_layers.active.name
    uv = np.empty(len(body.data.loops) * 2, np.float32)
    body.data.uv_layers.active.data.foreach_get("uv", uv)
    loop = np.empty(len(body.data.loops), np.int32)
    body.data.loops.foreach_get("vertex_index", loop)
    # The skin has a UV seam along the lips, so all three corners of a root's triangle must come from one face.
    pick = np.array([(0, 1, 2), (1, 2, 3), (2, 3, 0), (3, 0, 1)])
    vertex, index = loop.reshape(-1, 4)[:, pick].reshape(-1, 3), np.arange(len(loop)).reshape(-1, 4)[:, pick].reshape(-1, 3)
    order = np.argsort(vertex, 1)
    vertex, index = np.take_along_axis(vertex, order, 1).astype(np.int64), np.take_along_axis(index, order, 1)
    size = int(loop.max()) + 1
    key = lambda t: (t[:, 0] * size + t[:, 1]) * size + t[:, 2]
    known = key(vertex)
    rank = np.argsort(known)
    turn = np.argsort(roots["corners"], 1)
    wanted = key(np.take_along_axis(roots["corners"], turn, 1).astype(np.int64))
    at = np.searchsorted(known[rank], wanted)
    assert (known[rank][at] == wanted).all(), "a hair root lies on a triangle the skin does not have"
    corner = np.empty_like(turn)
    np.put_along_axis(corner, turn, index[rank][at], 1)
    spot = np.einsum("nk,nkd->nd", roots["bary"], uv.reshape(-1, 2)[corner])
    surface = data.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
    surface.data.foreach_set("vector", spot.astype(np.float32).ravel())
    data.surface, data.surface_uv_map = body, layer
    body.add_rest_position_attribute = True
    group = bpy.data.node_groups.get("Follow skin") or _follow_skin()
    obj.modifiers.new("Follow skin", "NODES").node_group = group
    obj.parent = body
    obj.matrix_parent_inverse = Matrix.Identity(4)


def _follow_skin() -> bpy.types.NodeTree:
    group = bpy.data.node_groups.new("Follow skin", "GeometryNodeTree")
    group.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    entry, leave = group.nodes.new("NodeGroupInput"), group.nodes.new("NodeGroupOutput")
    deform = group.nodes.new("GeometryNodeDeformCurvesOnSurface")
    group.links.new(entry.outputs[0], deform.inputs[0])
    group.links.new(deform.outputs[0], leave.inputs[0])
    return group
