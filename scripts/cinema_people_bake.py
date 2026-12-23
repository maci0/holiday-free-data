"""Bake the film cast from the CC0 MakeHuman data into art/film-assets/people.

    uv run --no-project --with numpy --with pillow python -I scripts/cinema_people_bake.py SOURCE [--skins]

SOURCE is a directory outside the repository with the unpacked archives listed in
art/film-assets/people/SOURCES.md: mpfb2/ (its src/mpfb/data only), makehuman_system_assets_cc0/,
faceunits01/, visemes02/, hands01_cc0/, skins01_cc0/ and skins02_cc0/. Nothing here runs their code.

base.npz holds what every body shares: hm08 topology, UVs, bone rules, skin weights, face shapes and
the teeth and tongue fits. cast.npz holds one float32 (19158, 3) rest array per person, in metres,
Z up, facing -Y, soles at z = 0.
"""

import argparse
import gzip
import json
from functools import cache
from itertools import product
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

VERTICES, BODY = 19158, 13380
OUT = Path(__file__).resolve().parents[1] / "art/film-assets/people"

# Macro values follow the source scales: age .5 is 25 years and 1 is 90, so nobody here is under 25.
# `tall` is standing height in metres and `hair` the linear brow colour.
# `tone` scales the skin image, which is lit too brightly, to what real skin reflects at the forehead: luminance .36 to .39
# for fair people, .33 to .35 for medium and .26 to .29 for tanned ones. `race` mixes the three source head families. `detail` lists small targets as folder/name: amount.
CAST: dict[str, dict] = {
    "pilot": {"sex": "m", "eyes": "grey", "hair": (.055, .038, .026), "tone": .73, "age": .72, "muscle": .68, "weight": .74, "height": .53, "tall": 1.76, "race": (0, .05, .95), "skin": "tan_man", "detail": {
        "head/head-square": .35, "nose/nose-hump-incr": .45, "nose/nose-volume-incr": .3, "nose/nose-width3-incr": .35,
        "eyes/eye-bag-incr": .35, "chin/chin-width-incr": .3, "neck/neck-double-incr": .25, "eyebrows/eyebrows-trans-down": .3,
        "ears/ear-scale-incr": .3, "mouth/mouth-scale-horiz-incr": .3, "asym/asym-nose-2-l": .25, "asym/asym-brown-1-r": .3}},
    "arlo": {"sex": "m", "eyes": "blue", "hair": (.085, .048, .024), "tone": .72, "age": .535, "muscle": .68, "weight": .48, "height": .60, "tall": 1.86, "race": (0, .1, .9), "skin": "fair_man", "detail": {
        "head/head-rectangular": .4, "chin/chin-prominent-incr": .3, "chin/chin-cleft-incr": .3, "nose/nose-width2-decr": .2,
        "cheek/cheek-bones-incr": .4, "eyes/eye-height2-decr": .3, "asym/asym-jaw-1-l": .3, "asym/asym-eye-3-l": .2}},
    "bruno": {"sex": "m", "eyes": "hazel", "hair": (.060, .034, .018), "tone": .76, "age": .63, "muscle": .55, "weight": .86, "height": .50, "tall": 1.77, "race": (0, .05, .95), "skin": "ruddy_man", "detail": {
        "head/head-round": .5, "head/head-fat-incr": .4, "neck/neck-double-incr": .6, "nose/nose-scale-horiz-incr": .4,
        "nose/nose-point-width-incr": .4, "stomach/stomach-tone-decr": .5, "eyes/eye-bag-incr": .3,
        "mouth/mouth-lowerlip-volume-incr": .3, "asym/asym-cheek-1-l": .3, "asym/asym-ear-2-r": .3}},
    "dario": {"sex": "m", "eyes": "brown", "hair": (.035, .028, .022), "tone": .71, "age": .565, "muscle": .6, "weight": .55, "height": .52, "tall": 1.77, "race": (.12, .28, .6), "skin": "olive_man", "detail": {
        "head/head-oval": .35, "nose/nose-curve-convex": .35, "nose/nose-scale-vert-incr": .25, "eyebrows/eyebrows-trans-down": .2,
        "mouth/mouth-lowerlip-volume-incr": .3, "chin/chin-triangle": .3, "asym/asym-nose-1-r": .3, "asym/asym-mouth-1-l": .2}},
    "emeka": {"sex": "m", "eyes": "dark", "hair": (.008, .006, .005), "tone": 1., "age": .60, "muscle": .7, "weight": .58, "height": .57, "tall": 1.87, "race": (.92, 0, .08), "skin": "deep_man", "detail": {
        "head/head-square": .3, "cheek/cheek-bones-incr": .3, "chin/chin-width-incr": .2, "nose/nose-width3-incr": .2,
        "mouth/mouth-scale-horiz-incr": .2, "eyes/eye-bag-incr": .2, "asym/asym-brown-2-l": .25, "asym/asym-jaw-2-r": .2}},
    "felix": {"sex": "m", "eyes": "blue", "hair": (.340, .320, .300), "tone": .69, "age": .90, "muscle": .42, "weight": .42, "height": .46, "tall": 1.71, "race": (0, .05, .95), "skin": "old_man", "detail": {
        "head/head-oval": .3, "nose/nose-hump-incr": .4, "nose/nose-point-down": .3, "ears/ear-scale-incr": .6,
        "ears/ear-lobe-incr": .6, "cheek/cheek-inner-decr": .3, "eyes/eye-bag-incr": .5, "asym/asym-eye-5-l": .3,
        "asym/asym-ear-1-l": .3}},
    "kenji": {"sex": "m", "eyes": "dark", "hair": (.010, .008, .007), "tone": .76, "age": .62, "muscle": .5, "weight": .52, "height": .55, "tall": 1.71, "race": (.02, .93, .05), "skin": "asian_man", "detail": {
        "head/head-rectangular": .2, "nose/nose-hump-incr": .2, "chin/chin-width-incr": .2, "eyes/eye-bag-incr": .3,
        "mouth/mouth-scale-horiz-incr": .15, "asym/asym-cheek-2-r": .3, "asym/asym-brown-1-l": .2}},
    "mara": {"sex": "f", "eyes": "green", "hair": (.055, .030, .016), "tone": .67, "age": .545, "muscle": .52, "weight": .49, "height": .56, "tall": 1.73, "race": (.05, .12, .83), "skin": "fair_woman", "cup": .5, "firm": .55,
                 "detail": {"head/head-oval": .45, "cheek/cheek-bones-incr": .35, "nose/nose-point-up": .2, "nose/nose-width3-decr": .25,
                         "mouth/mouth-lowerlip-volume-incr": .35, "mouth/mouth-upperlip-volume-incr": .25, "mouth/mouth-scale-horiz-incr": .25,
                         "eyes/eye-scale-incr": .12, "asym/asym-eye-3-r": .2, "asym/asym-mouth-2-r": .15}},
    "ines": {"sex": "f", "eyes": "brown", "hair": (.020, .012, .008), "tone": .69, "age": .62, "muscle": .5, "weight": .58, "height": .55, "tall": 1.64, "race": (.1, .25, .65), "skin": "olive_woman", "cup": .55, "firm": .45,
                 "detail": {"head/head-diamond": .3, "nose/nose-hump-incr": .3, "nose/nose-scale-vert-incr": .2, "eyes/eye-bag-incr": .25,
                         "mouth/mouth-scale-horiz-incr": .2, "chin/chin-prominent-incr": .2, "asym/asym-nose-3-l": .2, "asym/asym-brown-2-r": .2}},
    "nadia": {"sex": "f", "eyes": "dark", "hair": (.009, .006, .005), "tone": 1., "age": .57, "muscle": .56, "weight": .54, "height": .53, "tall": 1.71, "race": (.85, .05, .1), "skin": "deep_woman", "cup": .52, "firm": .5,
                  "detail": {"head/head-oval": .35, "cheek/cheek-bones-incr": .45, "mouth/mouth-scale-vert-incr": .1, "chin/chin-triangle": .2,
                          "nose/nose-width3-decr": .2, "asym/asym-eye-1-l": .2, "asym/asym-jaw-1-r": .2}},
    "olga": {"sex": "f", "eyes": "grey", "hair": (.110, .085, .065), "tone": .88, "age": .74, "muscle": .45, "weight": .84, "height": .52, "tall": 1.62, "race": (0, .1, .9), "skin": "mature_woman", "cup": .6, "firm": .3,
                 "detail": {"head/head-round": .45, "neck/neck-double-incr": .5, "nose/nose-volume-incr": .3, "eyes/eye-bag-incr": .35,
                         "mouth/mouth-laugh-lines-in": .3, "asym/asym-cheek-1-r": .3, "asym/asym-mouth-1-r": .2}},
    "sofia": {"sex": "f", "eyes": "hazel", "hair": (.030, .017, .010), "tone": .71, "age": .55, "muscle": .68, "weight": .45, "height": .55, "tall": 1.71, "race": (.2, .1, .7), "skin": "tan_woman", "tint": (.80, .66, .55), "cup": .45, "firm": .6,
                  "detail": {"head/head-triangular": .15, "cheek/cheek-bones-incr": .3, "chin/chin-prominent-incr": .25, "nose/nose-curve-convex": .2,
                          "mouth/mouth-scale-horiz-incr": .3, "asym/asym-nose-4-l": .2, "asym/asym-eye-2-r": .2}},
    "yuki": {"sex": "f", "eyes": "dark", "hair": (.012, .008, .007), "tone": .70, "age": .58, "muscle": .48, "weight": .47, "height": .60, "tall": 1.62, "race": (.02, .93, .05), "skin": "asian_woman", "cup": .45, "firm": .5,
                 "detail": {"head/head-oval": .3, "cheek/cheek-volume-incr": .2, "nose/nose-hump-incr": .15, "mouth/mouth-lowerlip-volume-incr": .2,
                         "asym/asym-brown-1-r": .2, "asym/asym-eye-4-l": .2}},
    "victor": {"sex": "m", "eyes": "brown", "hair": (.022, .015, .011), "tone": .71, "age": .56, "muscle": .97, "weight": .62, "height": .52, "tall": 1.81, "race": (.05, .05, .9), "skin": "olive_man", "ideal": .8,
               "detail": {"head/head-square": .45, "neck/neck-scale-horiz-incr": .4, "chin/chin-width-incr": .4, "nose/nose-width2-incr": .3,
                          "eyebrows/eyebrows-trans-down": .3, "cheek/cheek-bones-incr": .3, "asym/asym-nose-1-l": .3, "asym/asym-brown-1-l": .2}},
    "hugo": {"sex": "m", "eyes": "brown", "hair": (.100, .090, .080), "tone": .81, "age": .68, "muscle": .48, "weight": .60, "height": .52, "tall": 1.75, "race": (0, .1, .9), "skin": "mild_man", "tint": (.90, 1.20, 1.45), "detail": {
        "head/head-oval": .3, "nose/nose-scale-vert-incr": .3, "nose/nose-point-width-incr": .25, "eyes/eye-bag-incr": .4,
        "neck/neck-double-incr": .3, "mouth/mouth-scale-horiz-incr": .15, "ears/ear-wing-incr": .3, "chin/chin-prominent-decr": .25,
        "asym/asym-eye-3-l": .25, "asym/asym-mouth-1-r": .2}},
    "leon": {"sex": "m", "eyes": "green", "hair": (.160, .075, .030), "tone": .72, "age": .525, "muscle": .5, "weight": .40, "height": .56, "tall": 1.80, "race": (.05, .1, .85), "skin": "freckled_man", "detail": {
        "head/head-rectangular": .25, "nose/nose-scale-vert-incr": .3, "nose/nose-hump-incr": .25, "cheek/cheek-volume-decr": .25,
        "chin/chin-triangle": .25, "ears/ear-wing-incr": .25, "mouth/mouth-scale-horiz-incr": .2, "asym/asym-nose-2-r": .25, "asym/asym-ear-3-l": .3}},
    "carmen": {"sex": "f", "eyes": "brown", "hair": (.030, .018, .012), "tone": .74, "age": .68, "muscle": .5, "weight": .60, "height": .53, "tall": 1.66, "race": (.12, .13, .75), "skin": "mature_woman", "cup": .55, "firm": .35,
               "detail": {"head/head-square": .2, "cheek/cheek-bones-incr": .35, "nose/nose-curve-convex": .3, "nose/nose-scale-vert-incr": .15,
                          "eyes/eye-bag-incr": .3, "mouth/mouth-scale-horiz-incr": .25, "mouth/mouth-laugh-lines-in": .2, "chin/chin-width-incr": .2,
                          "asym/asym-brown-2-l": .2, "asym/asym-cheek-2-l": .25}},
    "ruth": {"sex": "f", "eyes": "hazel", "hair": (.400, .380, .360), "tone": .79, "age": .90, "muscle": .4, "weight": .5, "height": .46, "tall": 1.58, "race": (0, .05, .95), "skin": "old_woman", "cup": .5, "firm": .2,
                 "detail": {"head/head-oval": .2, "nose/nose-point-down": .3, "ears/ear-lobe-incr": .5, "eyes/eye-bag-incr": .4,
                         "cheek/cheek-inner-decr": .2, "asym/asym-eye-6-l": .3, "asym/asym-mouth-2-l": .2}},
}

BROWS = {"soft": "eyebrow001", "arch": "eyebrow002", "straight": "eyebrow004", "full": "eyebrow008", "bushy": "eyebrow009"}

_SYSTEM = "makehuman_system_assets_cc0/skins"
SKINS = {
    "tan_man": f"{_SYSTEM}/middleage_caucasian_male", "fair_man": f"{_SYSTEM}/young_caucasian_male",
    "ruddy_man": f"{_SYSTEM}/middleage_caucasian_male", "olive_man": "skins02_cc0/skins/onlytheghosts_old_eurasian_male",
    "mild_man": f"{_SYSTEM}/old_asian_male", "freckled_man": "skins02_cc0/skins/toigo_light_skin_male_freckles", "deep_man": f"{_SYSTEM}/middleage_african_male", "old_man": f"{_SYSTEM}/old_caucasian_male",
    "asian_man": f"{_SYSTEM}/middleage_asian_male", "fair_woman": f"{_SYSTEM}/young_caucasian_female",
    "olive_woman": "skins01_cc0/skins/onlytheghosts_middle_aged_eurasian_female", "deep_woman": f"{_SYSTEM}/young_african_female",
    "mature_woman": f"{_SYSTEM}/middleage_caucasian_female", "tan_woman": f"{_SYSTEM}/young_caucasian_female2",
    "asian_woman": f"{_SYSTEM}/middleage_asian_female", "old_woman": f"{_SYSTEM}/old_caucasian_female",
}


@cache
def target(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Vertex indices and offsets in the source's decimetres, Y up."""
    text = gzip.decompress(path.read_bytes()).decode() if path.suffix == ".gz" else path.read_text()
    rows = [line.split() for line in text.splitlines() if line.strip() and not line.startswith(("#", '"'))]
    index = np.array([int(row[0]) for row in rows], np.int32)
    delta = np.array([[float(v) for v in row[1:4]] for row in rows], np.float64).reshape(-1, 3)
    keep = index < VERTICES
    return index[keep], delta[keep]


def upright(v: np.ndarray) -> np.ndarray:
    """Source decimetres, Y up and facing +Z, to metres, Z up and facing -Y."""
    return np.stack((v[..., 0], -v[..., 2], v[..., 1]), -1) * .1


def read_base(data: Path) -> dict:
    points, uv, faces, corners, face_group, names = [], [], [], [], [], []
    for line in (data / "3dobjs/base.obj").read_text().splitlines():
        key, _, rest = line.partition(" ")
        if key == "v":
            points.append([float(v) for v in rest.split()[:3]])
        elif key == "vt":
            uv.append([float(v) for v in rest.split()[:2]])
        elif key == "g":
            names.append(rest.strip())
        elif key == "f":
            pairs = [part.split("/") for part in rest.split()]
            pairs += [pairs[-1]] * (4 - len(pairs))
            faces.append([int(p[0]) - 1 for p in pairs])
            corners.append([int(p[1]) - 1 for p in pairs])
            face_group.append(len(names) - 1)
    assert len(points) == VERTICES
    return {"points": np.array(points), "uv": np.array(uv, np.float32), "faces": np.array(faces, np.uint16),
                "corners": np.array(corners, np.uint16), "face_group": np.array(face_group, np.uint8), "names": np.array(names)}


def split(value: float, low: str, mid: str, high: str) -> dict[str, float]:
    if value < .5:
        return {low: 1 - 2 * value, mid: 2 * value}
    return {mid: 2 - 2 * value, high: 2 * value - 1}


def shape(data: Path, base: np.ndarray, who: dict) -> np.ndarray:
    sex = "female" if who["sex"] == "f" else "male"
    assert who["age"] >= .5, "The cast is adult"
    age = {"young": 2 - 2 * who["age"], "old": 2 * who["age"] - 1}
    muscle = split(who["muscle"], "minmuscle", "averagemuscle", "maxmuscle")
    weight = split(who["weight"], "minweight", "averageweight", "maxweight")
    height = split(who["height"], "minheight", "", "maxheight")
    cup = split(who.get("cup", .5), "mincup", "averagecup", "maxcup")
    firm = split(who.get("firm", .5), "minfirmness", "averagefirmness", "maxfirmness")
    out = base.copy()

    def add(name: str, amount: float, required: bool = True) -> None:
        path = data / "targets" / f"{name}.target.gz"
        if amount < 1e-4:
            return
        if not path.exists():
            assert not required, name
            return
        index, delta = target(path)
        np.add.at(out, index, amount * delta)

    for (race, r), (a, x) in product(zip(("african", "asian", "caucasian"), who["race"], strict=True), age.items()):
        add(f"macrodetails/{race}-{sex}-{a}", r * x)
    for (a, x), (m, y), (w, z) in product(age.items(), muscle.items(), weight.items()):
        add(f"macrodetails/universal-{sex}-{a}-{m}-{w}", x * y * z)
        for h, v in height.items():
            if h:
                add(f"macrodetails/height/{sex}-{a}-{m}-{w}-{h}", x * y * z * v)
        add(f"macrodetails/proportions/{sex}-{a}-{m}-{w}-idealproportions", x * y * z * who.get("ideal", .35))
        if sex == "female":
            for (c, p), (f, q) in product(cup.items(), firm.items()):
                add(f"breast/{sex}-{a}-{m}-{w}-{c}-{f}", x * y * z * p * q, required=False)
    for name, amount in who["detail"].items():
        folder, _, leaf = name.partition("/")
        if (data / "targets" / f"{name}.target.gz").exists():
            add(name, amount)
        else:
            add(f"{folder}/l-{leaf}", amount)
            add(f"{folder}/r-{leaf}", amount)
    out = upright(out)
    out[:, 2] -= out[:BODY, 2].min()
    out *= who["tall"] / out[:BODY, 2].max()
    return out.astype(np.float32)


def skeleton(data: Path) -> dict:
    bones = json.loads((data / "rigs/standard/rig.default.json").read_text())
    groups = json.loads((data / "mesh_metadata/basemesh_vertex_groups.json").read_text())
    order: list[str] = []

    def visit(parent: str) -> None:
        for name in sorted(n for n, b in bones.items() if (b["parent"] or "") == parent):
            order.append(name)
            visit(name)
    visit("")

    def vertices(end: dict) -> list[int]:
        """Every joint is the mean of a few mesh vertices, so it moves with the body shape."""
        if end["strategy"] == "CUBE":
            return [i for a, b in groups[end["cube_name"]] for i in range(a, b + 1)]
        return [end["vertex_index"]] if end["strategy"] == "VERTEX" else list(end["vertex_indices"])

    joints = np.full((len(order), 2, 8), -1, np.int32)
    for row, name in enumerate(order):
        for side, end in enumerate(("head", "tail")):
            index = vertices(bones[name][end])
            joints[row, side, :len(index)] = index
    weights = json.loads((data / "rigs/standard/weights.default.json").read_text())["weights"]
    table = np.zeros((VERTICES, len(order)), np.float32)
    for name, rows in weights.items():
        for index, value in rows:
            table[index, order.index(name)] = value
    # The lids follow the gaze through their own shapes, so the eyeball bones must not drag them.
    for side in "LR":
        eye = order.index(f"eye.{side}")
        table[:BODY, order.index("head")] += table[:BODY, eye]
        table[:BODY, eye] = 0
    table /= np.maximum(table.sum(1, keepdims=True), 1e-6)
    vertex, bone = np.nonzero(table > 1e-3)
    return {"bones": np.array(order), "parents": np.array([order.index(bones[n]["parent"]) if bones[n]["parent"] else -1
                                                         for n in order], np.int16),
                "rolls": np.array([bones[n]["roll"] for n in order], np.float32), "joints": joints.astype(np.int16),
                "weight_vertex": vertex.astype(np.uint16), "weight_bone": bone.astype(np.uint8),
                "weight_value": table[vertex, bone].astype(np.float16)}


def fit(path: Path) -> dict:
    """A part fitted to three base vertices per point, with offsets scaled by reference distances."""
    text = path.read_text().splitlines()
    scale = {line[0]: line.split()[1:] for line in text if line[1:7] == "_scale"}
    start = text.index("verts 0") + 1
    index, weight, offset = [], [], []
    for line in text[start:]:
        row = line.split()
        if len(row) == 9:
            index.append([int(v) for v in row[:3]])
            weight.append([float(v) for v in row[3:6]])
            offset.append([float(v) for v in row[6:]])
        elif len(row) == 1 and row[0].isdigit():
            index.append([int(row[0])] * 3)
            weight.append([1, 0, 0])
            offset.append([0, 0, 0])
        else:
            break
    obj = next(line.split()[1] for line in text if line.startswith("obj_file"))
    uv, faces, corners = [], [], []
    for line in (path.parent / obj).read_text().splitlines():
        key, _, rest = line.partition(" ")
        if key == "vt":
            uv.append([float(v) for v in rest.split()[:2]])
        elif key == "f":
            pairs = [part.split("/") for part in rest.split()]
            pairs += [pairs[-1]] * (4 - len(pairs))
            faces.append([int(p[0]) - 1 for p in pairs])
            corners.append([int(p[1]) - 1 for p in pairs])
    refs = [[int(scale[axis][0]), int(scale[axis][1])] for axis in "xyz"]
    return {"index": np.array(index, np.uint16), "weight": np.array(weight, np.float32), "offset": np.array(offset, np.float32),
                "refs": np.array(refs, np.uint16), "dims": np.array([float(scale[a][2]) for a in "xyz"], np.float32),
                "uv": np.array(uv, np.float32), "faces": np.array(faces, np.uint16), "corners": np.array(corners, np.uint16)}


def grid(faces: np.ndarray) -> np.ndarray:
    """Vertex indices of a rectangular patch of quads as rows and columns, longest side last."""
    quads = [tuple(int(i) for i in face) for face in faces]
    uses: dict[int, int] = {}
    for quad in quads:
        for i in quad:
            uses[i] = uses.get(i, 0) + 1
    first = next(q for q in quads if any(uses[i] == 1 for i in q))
    turn = next(k for k in range(4) if uses[first[k]] == 1)

    def across(edge: tuple[int, int], cell: tuple[int, ...]) -> tuple[int, ...] | None:
        """The next cell over an edge, listed from that edge: (near a, near b, far b, far a)."""
        for quad in quads:
            if set(quad) != set(cell) and set(edge) <= set(quad):
                k = quad.index(edge[0])
                if quad[(k + 1) % 4] == edge[1]:
                    return edge[0], edge[1], quad[(k + 2) % 4], quad[(k + 3) % 4]
                return edge[0], edge[1], quad[(k + 2) % 4], quad[(k + 1) % 4]
        return None

    rows = []
    down: tuple[int, ...] | None = tuple(first[(turn + k) % 4] for k in (0, 1, 2, 3))
    while down:
        a, b, c, d = down
        line: tuple[int, ...] | None = down
        top, low = [a, b], [d, c]
        while (line := across((line[1], line[2]), line)) is not None:
            # Reorder so that positions 1 and 2 hold the far edge again.
            line = line[0], line[3], line[2], line[1]
            top.append(line[1])
            low.append(line[2])
        rows = [*(rows or [top]), low]
        down = across((d, c), down)
    out = np.array(rows)
    return out if out.shape[0] < out.shape[1] else out.T


def lashes(base: dict) -> dict:
    """The four lash strips, with rows running from inside the lid to the tips."""
    points, names = upright(base["points"]), list(base["names"])
    out = {}
    for side in "lr":
        centre = points[14598 if side == "l" else 14670:][:72].mean(0)
        for part, number in (("upper", 2), ("lower", 1)):
            label = f"helper-{side}-eyelashes-{number}"
            patch = grid(base["faces"][[names[g] == label for g in base["face_group"]]])
            reach = np.linalg.norm(points[patch] - centre, axis=2).mean(1)
            patch = patch if reach[0] < reach[-1] else patch[::-1]
            patch = patch if abs(points[patch[0, 0], 0]) < abs(points[patch[0, -1], 0]) else patch[:, ::-1]
            out[f"lash_{part}_{side}"] = patch.astype(np.uint16)
    return out


def box(image: np.ndarray, radius: int) -> np.ndarray:
    """Mean over a square window."""
    for axis in (0, 1):
        total = np.cumsum(np.pad(image, [(radius + 1, radius) if a == axis else (0, 0) for a in (0, 1)], mode="edge"), axis)
        image = (np.roll(total, -2 * radius - 1, axis) - total).take(range(image.shape[axis]), axis) / (2 * radius + 1)
    return image


def brows(folder: Path) -> dict:
    """Hair roots drawn from the painted strips' coverage, with the stroke direction at each root."""
    out = {}
    for style, name in BROWS.items():
        part = fit(folder / name / f"{name}.mhclo")
        alpha = np.asarray(Image.open(folder / name / f"{name}.png").convert("RGBA"), np.float32)[..., 3] / 255
        smooth = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)), np.float32)
        gy, gx = np.gradient(smooth)
        tensor = [box(t, 5) for t in (gx * gx, gy * gy, gx * gy)]
        size = alpha.shape[0]
        rng = np.random.default_rng(len(name) + int(name[-3:]))
        corner, near, far = [], [], []
        flat = np.cumsum(np.where(alpha > .15, alpha ** 1.3, 0).ravel())
        for pick in np.searchsorted(flat, rng.random(2600) * flat[-1]):
            y, x = divmod(int(pick), size)
            u, v = (x + .5) / size, 1 - (y + .5) / size
            xx, yy, xy = (float(t[y, x]) for t in tensor)
            # Strokes run across the strongest gradient.
            angle = .5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2
            step = np.array([np.cos(angle), -np.sin(angle)]) * 6 / size
            for face, corners in zip(part["faces"], part["corners"], strict=True):
                q = part["uv"][corners]
                if not (q.min(0) <= (u, v)).all() or not (q.max(0) >= (u, v)).all():
                    continue
                # Bilinear weights from a linear fit of the corner weights over the texture cell.
                basis = np.linalg.pinv(np.c_[q, np.ones(4)])
                corner.append(face)
                near.append(np.array([u, v, 1]) @ basis)
                far.append(np.array([u + step[0], v + step[1], 1]) @ basis)
                break
        out |= {f"brow_{style}_index": part["index"], f"brow_{style}_weight": part["weight"], f"brow_{style}_offset": part["offset"],
                f"brow_{style}_refs": part["refs"], f"brow_{style}_dims": part["dims"],
                f"brow_{style}_corner": np.array(corner, np.uint8), f"brow_{style}_near": np.array(near, np.float32),
                f"brow_{style}_far": np.array(far, np.float32)}
    return out


def zones(points: np.ndarray, bones: dict) -> np.ndarray:
    """Per vertex, 0..255: oil (forehead, nose, chin), blood (nose, cheeks, knuckles, elbows, knees) and beard."""
    body = points[:BODY]
    names = [str(name) for name in bones["bones"]]

    def joint(name: str, end: int = 0) -> np.ndarray:
        index = bones["joints"][names.index(name)][end]
        return points[index[index >= 0]].mean(0)

    def ball(centre: np.ndarray, radius: float) -> np.ndarray:
        return np.exp(-(((body - centre) / radius) ** 2).sum(1))

    def step(value: np.ndarray, low: float, high: float) -> np.ndarray:
        t = np.clip((value - low) / (high - low), 0, 1)
        return t * t * (3 - 2 * t)

    eye, lips, chin = joint("eye.L"), joint("oris05", 1), joint("jaw", 1)
    x, y, z = np.abs(body[:, 0]), body[:, 1], body[:, 2]
    middle = np.flatnonzero((x < .012) & (z > lips[2] + .01) & (z < eye[2]))
    nose = body[middle[body[middle, 1].argmin()]]
    unit = (eye[2] - lips[2]) / .0705      # face size against the young man these numbers were read from
    head = step(-y, .045, .070) * step(z, chin[2] - .06, chin[2] - .03)

    brow = eye[2] + .020 * unit
    forehead = np.exp(-(x / (.042 * unit)) ** 2) * step(z, brow - .004, brow + .022) * step(-z, -(brow + .078 * unit), -(brow + .035 * unit)) * head
    bridge = np.array([0, nose[1] + .012, (nose[2] + eye[2]) / 2])
    oil = np.maximum.reduce([.85 * forehead, ball(nose, .020 * unit), .8 * ball(bridge, .014 * unit), .6 * ball(chin + [0, -.02, .012], .020 * unit)])

    blood = [.95 * ball(nose, .0165 * unit), .30 * ball(chin + [0, -.02, .010], .018 * unit)]
    for side in (1, -1):
        blood.append(.75 * ball(np.array([side * .046 * unit, nose[1] + .042, nose[2] + .010]), .024 * unit))
    for side in "LR":
        for finger in range(1, 6):
            blood += [.75 * ball(joint(f"finger{finger}-{k}.{side}"), .0105) for k in (1, 2, 3)]
        blood += [.5 * ball(joint(f"lowerarm01.{side}"), .050), .5 * ball(joint(f"lowerleg01.{side}"), .065)]

    top = np.interp(x / unit, (0, .017, .027, .040, .055, .066, .074), np.array((-.013, -.013, -.031, -.035, -.017, .013, .043)) * unit + nose[2])
    cheek = step(top - z, -.007, .017) * step(-y, .056, .086)
    neck = step(z, chin[2] - .045, chin[2] - .020) * head
    beard = cheek * np.where(z > chin[2] + .01, 1, neck) * (x < .085)
    return (np.stack((oil, np.maximum.reduce(blood), beard), 1).clip(0, 1) * 255).round().astype(np.uint8)


def face_shapes(source: Path) -> dict:
    """Shapes in tenths of a millimetre, the resolution of the source, for body and mouth helpers."""
    names, starts, index, delta = [], [0], [], []
    for folder in ("faceunits01/targets/faceunits", "visemes02/targets/visemes"):
        for path in sorted((source / folder).glob("*.target")):
            rows, moves = target(path)
            keep = np.abs(moves).max(1) > 5e-4
            names.append(path.stem)
            index.append(rows[keep])
            delta.append(np.rint(upright(moves[keep]) * 1e4).astype(np.int16))
            starts.append(starts[-1] + int(keep.sum()))
    return {"shape_names": np.array(names), "shape_starts": np.array(starts, np.int32),
                "shape_index": np.concatenate(index).astype(np.uint16), "shape_delta": np.concatenate(delta)}


def plain(image: Image.Image, base: dict, woman: bool) -> Image.Image:
    """Continue the surrounding skin over areas that clothes always cover, so an undressed figure stays neutral."""
    points = upright(base["points"])
    body = base["faces"][:, 0] < BODY
    centres = points[base["faces"]].mean(1)
    crotch = points[[i for a, b in ((13846, 13854), (14286, 14294)) for i in range(a, b)]].mean(0) + (0, -.09, -.05)
    spots = [(crotch, .15)] + ([(points[8451], .042), (points[1779], .042)] if woman else [])
    mask = Image.new("L", image.size)
    draw = ImageDraw.Draw(mask)
    for spot, radius in spots:
        for k in np.nonzero(body & (np.linalg.norm(centres - spot, axis=1) < radius))[0]:
            uv = base["uv"][base["corners"][k]]
            draw.polygon([(float(u) * image.width, (1 - float(v)) * image.height) for u, v in uv], fill=255)
    solid = np.asarray(mask.filter(ImageFilter.MaxFilter(9)), np.float32)[..., None] / 255
    pixels = np.asarray(image, np.float32)
    fill = pixels[solid[..., 0] == 0].mean(0) * np.ones_like(pixels)
    for radius in (160, 90, 45, 20, 9):
        near = np.stack([box(box(pixels[..., c] * (1 - solid[..., 0]), radius), radius) for c in range(3)], -1)
        share = box(box(1 - solid[..., 0], radius), radius)[..., None]
        blend = np.clip(share * (30 if radius == 160 else 3), 0, 1)
        fill = fill * (1 - blend) + near / np.maximum(share, 1e-4) * blend
    # Keep some of the neighbourhood's grain so the patch does not read as airbrushed.
    grain = pixels - np.asarray(image.filter(ImageFilter.GaussianBlur(6)), np.float32)
    fill += np.roll(grain * (1 - solid), 190, 0) * .8
    soft = np.asarray(mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(9)), np.float32)[..., None] / 255
    return Image.fromarray(np.clip(pixels * (1 - soft) + fill * soft, 0, 255).astype(np.uint8))


def bake_skins(source: Path, data: Path, base: dict, only: str) -> None:
    masks = [Image.open(data / f"textures/mpfb_{name}.jpg").convert("L").resize((1024, 1024), Image.Resampling.LANCZOS)
             for name in ("lips", "fingernails", "toenails")]
    nails = Image.fromarray(np.maximum(np.asarray(masks[1]), np.asarray(masks[2])))
    ears = Image.open(data / "textures/mpfb_ears.jpg").convert("L").resize((1024, 1024), Image.Resampling.LANCZOS)
    Image.merge("RGB", (masks[0], nails, ears)).save(OUT / "masks.jpg", quality=88)
    done: set[str] = set()
    for folder in SKINS.values():
        if folder in done or only not in folder:
            continue
        done.add(folder)
        path = max((p for p in (source / folder).glob("*.png") if not p.stem.endswith(("NRM", "SPEC"))),
                   key=lambda p: p.stat().st_size)
        image = Image.open(path).convert("RGB")
        assert image.size == (2048, 2048), path
        image = plain(image, base, "female" in folder)
        image.save(OUT / f"skin_{Path(folder).name}.jpg", quality=90, subsampling=0)
        # Fine tone changes in the photographs mark pores and creases; the shader reads them as relief.
        grey = np.asarray(image.convert("L"), np.float32)
        broad = np.asarray(image.convert("L").filter(ImageFilter.GaussianBlur(9)), np.float32)
        relief = np.clip(128 + (grey - broad) * 96 / np.maximum(24, broad) * 2.4, 0, 255).astype(np.uint8)
        Image.fromarray(relief).save(OUT / f"relief_{Path(folder).name}.jpg", quality=84)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--skins", nargs="?", const="", help="Also convert the skin images, or those whose path contains this text")
    args = parser.parse_args()
    data = args.source / "mpfb2/src/mpfb/data"
    OUT.mkdir(parents=True, exist_ok=True)
    base = read_base(data)
    extra = lashes(base) | brows(args.source / "makehuman_system_assets_cc0/eyebrows")
    points = base.pop("points")
    parts = {f"{part}_{key}": value for part, path in (
        ("teeth", "teeth/teeth_base/teeth_base.mhclo"), ("tongue", "tongue/tongue01/tongue01.mhclo"))
        for key, value in fit(args.source / "makehuman_system_assets_cc0" / path).items()}
    for relative in ("mindfront_hand_thenar_eminence", "mindfront_hand_hypothenar"):
        index, delta = target(args.source / f"hands01_cc0/targets/hands/{relative}.target")
        np.add.at(points, index, .5 * delta)
    cast = {name: shape(data, points, who) for name, who in CAST.items()}
    np.savez_compressed(OUT / "cast.npz", allow_pickle=False, **cast)
    bones = skeleton(data)
    np.savez_compressed(OUT / "base.npz", allow_pickle=False, **base, **bones, **face_shapes(args.source), **parts, **extra,
                        zones=zones(cast["arlo"].astype(float), bones))
    info = {name: {"sex": who["sex"], "skin": Path(SKINS[who["skin"]]).name, "tint": who.get("tint", (1, 1, 1)), "tone": who["tone"], "eyes": who["eyes"], "hair": who["hair"],
                   "age": round(float(np.clip((who["age"] - .5) / .42, .1, .95)), 2),
                   "height": round(float(cast[name][:BODY, 2].max()), 3)} for name, who in CAST.items()}
    (OUT / "cast.json").write_text(json.dumps(info, indent=1) + "\n")

    print(json.dumps(info))
    if args.skins is not None:
        bake_skins(args.source, data, read_base(data), args.skins)


if __name__ == "__main__":
    main()
