"""Street architecture for the film takes: brick guesthouses, stucco villas, roads and street furniture.

Metres, Z up. A house stands on z = 0 with its front in the plane y = 0 facing -Y, and runs from x = 0 to
its width. Houses are cached meshes, so placing one again costs almost nothing:

    guesthouse((6.4, 12, 0), turn=-pi / 2, plan="left", door=(.05, .10, .12))   # brick, 6.4 m wide, stoop
    villa((9, 0, 0), turn=-pi / 2, plan="loggia", wall="ochre")                 # stucco, 9.6 m wide
    garden_wall((5, 0, 0), (5, 9.6, 0), gate=4.8)                               # low wall, railings, gate
    road(half=3.2, start=-30, stop=90, walk=3.2)                                # camber, kerbs, slabs
    lamp_post((3.6, 4, 0))
    sign_board("B&B", (6.4, 20, 3.4))

Walls have real openings with reveals, glazed frames, curtains and a dim room behind them. Roof tiles,
kerbs and steps are modelled. Shape collects the parts of one mesh.
"""

from collections.abc import Callable, Iterable, Sequence
from itertools import pairwise
from math import atan2, cos, hypot, pi, radians, sin, tau
from random import Random

import bpy
import cinema_look as look
from cinema_flora import surface as flora_surface
from cinema_look import RGB, Nodes
from mathutils import Matrix, Vector

Triple = tuple[float, float, float]
Hole = tuple[float, float, float, float]   # x, z, width, height of an opening in a wall
MAKERS: dict[str, Callable[[], bpy.types.Material]] = {}
_MATS: dict[str, bpy.types.Material] = {}
_MESHES: dict[str, bpy.types.Mesh] = {}


def mat(name: str) -> bpy.types.Material:
    """A shared material by its MAKERS name."""
    if name not in _MATS or name not in {m.name for m in bpy.data.materials}:
        _MATS[name] = MAKERS[name]()
        _MATS[name].name = name
    return _MATS[name]


def _own_color(rough: float, coat: float = 0.) -> bpy.types.Material:
    """Brushed gloss paint in the colour set on each object."""
    made = look.paint((.5, .5, .5), rough=rough, coat=coat, dust=.35, bevel=.002)
    n = Nodes(made.node_tree)
    shader = next(node for node in n.tree.nodes if node.type == "BSDF_PRINCIPLED")
    was = shader.inputs["Base Color"].links[0].from_socket
    tint = n.new("ShaderNodeObjectInfo").outputs["Color"]
    n.put(shader.inputs["Base Color"], n.scaled(n.vector("MULTIPLY", was, tint), 2.3))
    return made


def _tiles(low: RGB, mid: RGB, high: RGB, lichen: float) -> bpy.types.Material:
    """Fired clay or slate, one tone per tile, with grey lichen in patches."""
    made = bpy.data.materials.new("Roof")
    made.use_nodes = True
    n = Nodes(made.node_tree)
    shader = next(node for node in n.tree.nodes if node.type == "BSDF_PRINCIPLED")
    spot = n.new("ShaderNodeNewGeometry").outputs["Position"]
    tone = n.tree.nodes.new("ShaderNodeAttribute")
    tone.attribute_name = "tone"
    color = n.ramp(tone.outputs["Fac"], (0, low), (.45, mid), (1, high))
    fine = n.noise(spot, 24, 6, .7)
    color = n.scaled(color, n.math("ADD", .66, n.math("MULTIPLY", fine, .68)))
    growth = n.math("MULTIPLY", n.step(n.noise(spot, 1.1, 7, .72), .52, .72), n.step(n.noise(spot, 34, 4, .7), .40, .62))
    color = n.mix(n.math("MULTIPLY", growth, lichen), color, (.26, .25, .19))
    n.put(shader.inputs["Base Color"], color)
    n.put(shader.inputs["Roughness"], n.math("ADD", .62, n.math("MULTIPLY", fine, .4), clamp=True))
    n.put(shader.inputs["Normal"], n.new("ShaderNodeBump", Height=n.noise(spot, 60, 5, .7), Distance=.004,
                                         Strength=.7).outputs[0])
    return made


STUCCO: dict[str, RGB] = {"ochre": (.68, .44, .17), "cream": (.76, .67, .50), "rose": (.62, .33, .25), "sea": (.36, .52, .46),
                          "white": (.80, .77, .70)}
MAKERS.update({
    "brick": lambda: look.surface("brick", tint=(.29, .125, .075), keep=.9, grime=(0, .8, .55), vary=.75),
    "stone": lambda: look.surface("plaster", tint=(.66, .61, .50), size=.6, bevel=.006, grime=(0, .5, .5)),
    "step": lambda: look.surface("concrete", tint=(.42, .38, .31), size=.7, bevel=.012, vary=.8),
    "sash": lambda: look.paint((.74, .72, .65), rough=.36, dust=.5, bevel=.0025, name="Sash paint"),
    "door": lambda: _own_color(.24, .5),
    "pane": lambda: look.glass(dirt=.25),
    "net": lambda: look.surface("linen", tint=(.80, .78, .72), sheer=.45, mapping="object", bump=.6),
    "drape": lambda: look.surface("linen", tint=(.40, .20, .13), sheer=.2, mapping="object"),
    "room": lambda: look.surface("plaster", tint=(.42, .36, .28), vary=.2),
    "slate": lambda: _tiles((.055, .060, .070), (.095, .098, .108), (.16, .15, .15), .7),
    "clay": lambda: _tiles((.20, .060, .026), (.38, .125, .055), (.55, .26, .135), .55),
    "iron": lambda: look.paint((.018, .021, .020), rough=.34, chips=.25, dust=.7, name="Black ironwork"),
    "brass": lambda: look.metal("brass", rough=.20, tarnish=.35),
    "eave": lambda: look.surface("planks", tint=(.17, .095, .050), size=.8, bevel=.004),
    "steel": lambda: look.metal("steel", rough=.24, smudge=.8, tarnish=.35),
    "zinc": lambda: look.paint((.30, .30, .28), rough=.5, dust=.6, name="Gutter paint"),
    "shutter": lambda: _own_color(.46),
    "asphalt": lambda: look.surface("asphalt", tint=(.135, .129, .121), mapping="world", vary=.8),
    "patch": lambda: look.surface("cracked", tint=(.090, .087, .083), mapping="world", vary=.6),
    "kerb": lambda: look.surface("concrete", tint=(.33, .31, .27), size=.6, bevel=.014, vary=.9),
    "paving": lambda: look.surface("paving", tint=(.31, .28, .235), mapping="world", keep=.8, vary=.8),
    "flags": lambda: look.surface("flagstone", tint=(.42, .37, .29), mapping="world", vary=.7),
    "line": lambda: look.road_paint(wear=.55),
    "lamp": lambda: _opal(),
    "terracotta": lambda: look.surface("concrete", tint=(.42, .17, .085), size=.35, bevel=.004),
    "lawn": lambda: flora_surface("lawn"),
    "bay": lambda: look.paint((.012, .085, .11), rough=.16, dust=0, name="Bay"),
    "soil": lambda: look.surface("grit", tint=(.055, .036, .022), size=.3),
    **{key: (lambda tone=tone: look.surface("stucco", tint=tone, grime=(0, .7, .6), vary=.7)) for key, tone in STUCCO.items()},
})


def _opal() -> bpy.types.Material:
    made = bpy.data.materials.new("Opal glass")
    made.use_nodes = True
    shader = next(node for node in made.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    for name, value in (("Base Color", (.80, .79, .74, 1)), ("Roughness", .14), ("Subsurface Weight", .5), ("Subsurface Scale", .03)):
        shader.inputs[name].default_value = value
    return made


class Shape:
    """Collects boxes, extrusions, tubes and lathes into one mesh with named materials."""

    def __init__(self) -> None:
        self.verts: list[Triple] = []
        self.faces: list[tuple[int, ...]] = []
        self.slots: list[int] = []
        self.round: list[bool] = []
        self.tones: list[float] = []
        self.names: list[str] = []
        self.frame = Matrix.Identity(4)
        self.tone = .5

    def add(self, points: Iterable[Sequence[float]], faces: Iterable[Sequence[int]], name: str, smooth: bool = False) -> None:
        if name not in self.names:
            self.names.append(name)
        slot, base = self.names.index(name), len(self.verts)
        self.verts.extend(tuple(self.frame @ Vector(p)) for p in points)
        self.tones.extend([self.tone] * (len(self.verts) - base))
        for face in faces:
            self.faces.append(tuple(base + i for i in face))
            self.slots.append(slot)
            self.round.append(smooth)

    def quad(self, a: Sequence[float], b: Sequence[float], c: Sequence[float], d: Sequence[float], name: str) -> None:
        self.add((a, b, c, d), ((0, 1, 2, 3),), name)

    def box(self, low: Triple, high: Triple, name: str) -> None:
        (x0, y0, z0), (x1, y1, z1) = low, high
        self.add(((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
                 ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)), name)

    def extrude(self, outline: Sequence[tuple[float, float]], x0: float, x1: float, name: str) -> None:
        """Run a closed (y, z) outline, counter-clockwise seen from +X, along X."""
        n = len(outline)
        points = [(x, y, z) for x in (x0, x1) for y, z in outline]
        self.add(points, [*((i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)),
                          tuple(reversed(range(n))), tuple(range(n, 2 * n))], name)

    def tube(self, path: Sequence[Sequence[float]], radius: float | Sequence[float], name: str, sides: int = 10) -> None:
        spots = [Vector(p) for p in path]
        radii = [radius] * len(spots) if isinstance(radius, (int, float)) else list(radius)
        rings: list[Vector] = []
        side = Vector((0, 0, 1))
        for i, spot in enumerate(spots):
            along = (spots[min(i + 1, len(spots) - 1)] - spots[max(i - 1, 0)]).normalized()
            if abs(along.dot(side)) > .95:
                side = Vector((1, 0, 0)) if abs(along.x) < .9 else Vector((0, 1, 0))
            u = along.cross(side).normalized()
            v = along.cross(u)
            side = -v
            rings += [spot + radii[i] * (cos(k * tau / sides) * u + sin(k * tau / sides) * v) for k in range(sides)]
        faces = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k)
                 for i in range(len(spots) - 1) for k in range(sides)]
        self.add(rings, faces, name, True)
        last = (len(spots) - 1) * sides
        self.add(rings, (tuple(reversed(range(sides))), tuple(range(last, last + sides))), name)

    def lathe(self, profile: Sequence[tuple[float, float]], at: Triple, name: str, sides: int = 28) -> None:
        """Turn (radius, height) pairs about a vertical axis."""
        points = [(at[0] + r * cos(k * tau / sides), at[1] + r * sin(k * tau / sides), at[2] + z) for r, z in profile for k in range(sides)]
        self.add(points, [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k)
                          for i in range(len(profile) - 1) for k in range(sides)], name, True)

    def wall(self, x0: float, x1: float, z0: float, z1: float, holes: Sequence[Hole], name: str, *, reveal: float = .12, inner: str = "") -> None:
        """A front in the plane y = 0 with rectangular openings and the sides of each opening."""
        xs = sorted({x0, x1, *(x for h in holes for x in (h[0], h[0] + h[2]))})
        zs = sorted({z0, z1, *(z for h in holes for z in (h[1], h[1] + h[3]))})
        for a, b in pairwise(xs):
            for c, d in pairwise(zs):
                x, z = (a + b) / 2, (c + d) / 2
                if not any(h[0] < x < h[0] + h[2] and h[1] < z < h[1] + h[3] for h in holes):
                    self.quad((a, 0, c), (b, 0, c), (b, 0, d), (a, 0, d), name)
        for x, z, w, h in holes:
            side = inner or name
            self.quad((x, 0, z), (x, 0, z + h), (x, reveal, z + h), (x, reveal, z), side)
            self.quad((x + w, reveal, z), (x + w, reveal, z + h), (x + w, 0, z + h), (x + w, 0, z), side)
            self.quad((x, 0, z + h), (x + w, 0, z + h), (x + w, reveal, z + h), (x, reveal, z + h), side)
            self.quad((x, reveal, z), (x + w, reveal, z), (x + w, 0, z), (x, 0, z), side)

    def mesh(self, name: str) -> bpy.types.Mesh:
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.verts, [], self.faces)
        for key in self.names:
            data.materials.append(mat(key))
        data.polygons.foreach_set("material_index", self.slots)
        data.polygons.foreach_set("use_smooth", self.round)
        data.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", self.tones)
        data.update()
        return data


def place(data: bpy.types.Mesh, at: Sequence[float] = (0, 0, 0), turn: float = 0., *, parent: bpy.types.Object | None = None,
          color: RGB = (1, 1, 1), name: str = "") -> bpy.types.Object:
    obj = bpy.data.objects.new(name or data.name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler, obj.color, obj.parent = at, (0, 0, turn), (*color, 1), parent
    return obj


def cached(name: str, draw: Callable[[Shape], None]) -> bpy.types.Mesh:
    if name not in _MESHES or name not in bpy.data.meshes:
        shape = Shape()
        draw(shape)
        _MESHES[name] = shape.mesh(name)
    return _MESHES[name]


# Windows and doors ---------------------------------------------------------------------------------


def _folds(s: Shape, x0: float, x1: float, z0: float, z1: float, y: float, name: str, rng: Random, *, pitch: float = .085,
           depth: float = .022, gather: float = 0.) -> None:
    """A hanging cloth with soft folds; gather pulls the lower part towards x0 or, when negative, x1."""
    across, down = max(8, round(abs(x1 - x0) / pitch * 7)), 14
    phase = [rng.uniform(-.8, .8) for _ in range(12)]
    points = []
    for j in range(down + 1):
        v = j / down
        for i in range(across + 1):
            u = i / across
            wander = phase[int(u * 11.99)] * .5
            pull = abs(gather) * sin(min(1., v * 1.5) * pi / 2) ** 2
            x = x0 + (x1 - x0) * (u * (1 - pull) + (pull if gather < 0 else 0))
            wave = sin((x1 - x0) * u / pitch * tau + wander + .9 * sin(v * 2.1 + phase[3]))
            points.append((x, y + depth * wave * (.45 + .55 * v), z1 - (z1 - z0) * v))
    s.add(points, [(j * (across + 1) + i, (j + 1) * (across + 1) + i, (j + 1) * (across + 1) + i + 1, j * (across + 1) + i + 1)
                   for j in range(down) for i in range(across)], name, True)


def _room(s: Shape, w: float, h: float, y: float) -> None:
    """A dim box behind an opening. Its open side meets the reveal."""
    x0, x1, z0, z1, back = -.45, w + .45, -.55, h + .28, y + 1.9
    for a, b, c, d in (((x0, y, z0), (x0, back, z0), (x0, back, z1), (x0, y, z1)), ((x1, back, z0), (x1, y, z0), (x1, y, z1), (x1, back, z1)),
                       ((x0, back, z0), (x1, back, z0), (x1, back, z1), (x0, back, z1)), ((x0, y, z1), (x1, y, z1), (x1, back, z1), (x0, back, z1)),
                       ((x0, back, z0), (x0, y, z0), (x1, y, z0), (x1, back, z0)),
                       ((x0, y, z0), (0, y, z0), (0, y, z1), (x0, y, z1)), ((w, y, z0), (x1, y, z0), (x1, y, z1), (w, y, z1)),
                       ((0, y, h), (w, y, h), (w, y, z1), (0, y, z1)), ((0, y, z0), (w, y, z0), (w, y, 0), (0, y, 0))):
        s.quad(a, b, c, d, "room")


def sash_window(w: float, h: float, dress: int = 0, reveal: float = .11) -> bpy.types.Mesh:
    """A sliding sash in its opening, whose lower left corner is the origin. dress picks the curtains."""
    def draw(s: Shape) -> None:
        rng = Random(41 * dress + round(100 * w))
        y, jamb, stile, half = reveal, .055, .046, h * .5
        for x0, x1, z0, z1 in ((0, jamb, 0, h), (w - jamb, w, 0, h), (jamb, w - jamb, h - jamb, h), (jamb, w - jamb, 0, .035)):
            s.box((x0, y - .02, z0), (x1, y + .11, z1), "sash")
        # The upper sash runs outside the lower one, which gives the meeting rail its step.
        for z0, z1, front in ((half - .018, h - jamb, y + .006), (.035, half + .018, y + .046)):
            a, b = jamb, w - jamb
            s.box((a, front, z0), (a + stile, front + .036, z1), "sash")
            s.box((b - stile, front, z0), (b, front + .036, z1), "sash")
            s.box((a + stile, front, z0), (b - stile, front + .036, z0 + (.07 if z0 < .1 else .036)), "sash")
            s.box((a + stile, front, z1 - .042), (b - stile, front + .036, z1), "sash")
            s.box((w / 2 - .010, front + .006, z0 + .03), (w / 2 + .010, front + .030, z1 - .04), "sash")
            s.quad((a + stile, front + .019, z0 + .03), (b - stile, front + .019, z0 + .03), (b - stile, front + .019, z1 - .04),
                   (a + stile, front + .019, z1 - .04), "pane")
        _room(s, w, h, y + .11)
        behind = y + .17
        if dress != 2:
            _folds(s, .03, w - .03, .02, h * (.98 if dress == 1 else .55), behind, "net", rng, pitch=.06, depth=.014)
        if dress != 1:
            _folds(s, .02, w * .36, -.1, h - .02, behind + .06, "drape", rng, gather=.35)
            _folds(s, w * .64, w - .02, -.1, h - .02, behind + .06, "drape", rng, gather=-.35)
    return cached(f"sash {w:.2f} {h:.2f} {dress}", draw)


def panel_door(w: float = .96, h: float = 2.12, fan: float = .38) -> bpy.types.Mesh:
    """A six-panel front door with a fanlight, in the opening w by h + fan. The object's colour paints it."""
    def draw(s: Shape) -> None:
        y, jamb = .16, .06
        for x0, x1, z0, z1 in ((0, jamb, 0, h + fan), (w - jamb, w, 0, h + fan), (jamb, w - jamb, h + fan - jamb, h + fan),
                               (jamb, w - jamb, h - .02, h + .05)):
            s.box((x0, y - .03, z0), (x1, y + .10, z1), "sash")
        s.quad((jamb, y + .04, h + .05), (w - jamb, y + .04, h + .05), (w - jamb, y + .04, h + fan - jamb), (jamb, y + .04, h + fan - jamb), "pane")
        a, b, front = jamb + .004, w - jamb - .004, y + .012
        s.box((a, front + .022, .012), (b, front + .045, h - .024), "door")
        rail, mid = .105, (a + b) / 2
        for x0, x1 in ((a, a + rail), (mid - rail / 2, mid + rail / 2), (b - rail, b)):
            s.box((x0, front, .012), (x1, front + .03, h - .024), "door")
        rows = (.012, .24, .86, 1.03, 1.66, 1.76, h - .024)
        for low, high in ((rows[0], rows[1]), (rows[2], rows[3]), (rows[4], rows[5]), (h - .14, h - .024)):
            for x0, x1 in ((a + rail, mid - rail / 2), (mid + rail / 2, b - rail)):
                s.box((x0, front, low), (x1, front + .03, high), "door")
        for low, high in ((rows[1], rows[2]), (rows[3], rows[4]), (rows[5], h - .14)):
            for x0, x1 in ((a + rail, mid - rail / 2), (mid + rail / 2, b - rail)):
                m, e = .022, .055
                s.add(((x0 + m, front + .024, low + m), (x1 - m, front + .024, low + m), (x1 - m, front + .024, high - m), (x0 + m, front + .024, high - m),
                       (x0 + e, front + .010, low + e), (x1 - e, front + .010, low + e), (x1 - e, front + .010, high - e), (x0 + e, front + .010, high - e)),
                      ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)), "door")
        s.lathe(((.0, .058), (.020, .056), (.031, .044), (.031, .030), (.014, .016), (.014, .0), (.034, .0), (.034, -.004)), (0, 0, 0), "brass", 20)
        # The knob was turned about Z; lay it over so it points out of the door.
        turn = Matrix.Translation((b - rail / 2, front, 1.0)) @ Matrix.Rotation(radians(90), 4, "X")
        count = 8 * 20
        s.verts[-count:] = [tuple(turn @ Vector(v)) for v in s.verts[-count:]]
        s.box((mid - .13, front - .006, .925), (mid + .13, front + .004, .985), "brass")
        s.box((a, front - .012, .012), (b, front + .002, .17), "brass")
        _room(s, w, h + fan, y + .10)
    return cached(f"door {w:.2f} {h:.2f}", draw)


# Roofs ---------------------------------------------------------------------------------------------


def _slope(s: Shape, x0: float, x1: float, eave: tuple[float, float], ridge: tuple[float, float], name: str, rng: Random, *,
           tile: tuple[float, float] = (.20, .145), thick: float = .013) -> None:
    """Flat tiles laid in courses from eave to ridge, each (y, z)."""
    rise = Vector((0, ridge[0] - eave[0], ridge[1] - eave[1]))
    length = rise.length
    up = rise / length
    out = Vector((0, -up.z, up.y)) if up.y > 0 else Vector((0, up.z, -up.y))
    wide, gauge = tile
    for row in range(round(length / gauge)):
        foot = Vector((0, *eave)) + up * (row * gauge - .04)
        x = x0 - (wide / 2 if row % 2 else 0)
        while x < x1:
            a, b = max(x + .0015, x0), min(x + wide - .0015, x1)
            if b - a > .02:
                s.tone = min(1., max(0., rng.gauss(.45, .2)))
                lift, skew, slip = out * (.020 + rng.uniform(0, .004)), up * rng.uniform(-.004, .004), up * rng.uniform(-.004, .004)
                low, high = foot + slip, foot + up * (gauge * 1.9)
                s.add((Vector((a, 0, 0)) + low + lift, Vector((b, 0, 0)) + low + lift + skew, Vector((b, 0, 0)) + high + out * .004,
                       Vector((a, 0, 0)) + high + out * .004, Vector((a, 0, 0)) + low + lift - out * thick, Vector((b, 0, 0)) + low + lift + skew - out * thick),
                      ((0, 1, 2, 3), (4, 5, 1, 0)), name)
            x += wide
    s.tone = .5


def _barrel(s: Shape, x0: float, x1: float, eave: tuple[float, float], ridge: tuple[float, float], name: str, rng: Random,
            hips: bool = False) -> None:
    """Half-round clay tiles in columns: troughs below, caps above. Hips cut both ends at 45 degrees in plan."""
    rise = Vector((0, ridge[0] - eave[0], ridge[1] - eave[1]))
    length = rise.length
    up = rise / length
    out = Vector((0, -up.z, up.y)) if up.y > 0 else Vector((0, up.z, -up.y))
    pitch, gauge, sides = .235, .36, 7
    columns = max(1, round((x1 - x0) / pitch))
    pitch = (x1 - x0) / columns
    for column in range(2 * columns + 1):
        cap = column % 2 == 0
        x = x0 + column * pitch / 2
        reach = min(1., (min(x - x0, x1 - x) + .06) / abs(rise.y)) if hips else 1.
        for row in range(round(length * reach / gauge)):
            s.tone = min(1., max(0., rng.gauss(.5 if cap else .35, .22)))
            foot = Vector((x + rng.uniform(-.006, .006), *eave)) + up * (row * gauge - .06 + rng.uniform(-.012, .012))
            points = []
            for end, radius, lift in ((0., .092, .030), (gauge + .06, .074, .004)):
                for k in range(sides):
                    a = pi * k / (sides - 1)
                    height = sin(a) if cap else -.75 * sin(a)
                    points.append(foot + up * end + Vector((radius * cos(a), 0, 0)) + out * (radius * height + lift + (.018 if cap else .055)))
            s.add(points, [(k, k + 1, sides + k + 1, sides + k) for k in range(sides - 1)], name, True)
            if cap:
                rim = [p - (p - foot).normalized() * .013 for p in points[:sides]]
                s.add([*points[:sides], *rim], [(k + 1, k, sides + k, sides + k + 1) for k in range(sides - 1)], name)
    s.tone = .5


def _gutter(s: Shape, x0: float, x1: float, y: float, z: float, name: str = "zinc") -> None:
    ring = [(-.058 * cos(pi * k / 8), -.058 * sin(pi * k / 8)) for k in range(9)]
    inner = [(.86 * a, .86 * b) for a, b in reversed(ring)]
    s.extrude([(y + a, z + b) for a, b in reversed([*ring, *inner])], x0, x1, name)


# Houses --------------------------------------------------------------------------------------------

GUESTHOUSE = (6.4, 6.05, 8.2)   # width, eave height, depth


def _guesthouse(s: Shape, plan: str, rng: Random) -> tuple[list[tuple[Hole, int]], Hole]:
    width, eave, depth = GUESTHOUSE
    door: Hole = (.72, .84, .96, 2.50)
    lower = [(2.42, 1.46, 1.04, 1.72), (4.52, 1.46, 1.04, 1.72)]
    upper = [(.68, 4.02, 1.04, 1.52), (2.42, 4.02, 1.04, 1.52), (4.52, 4.02, 1.04, 1.52)]
    if plan == "right":
        def flip(h: Hole) -> Hole:
            return width - h[0] - h[2], h[1], h[2], h[3]
        door, lower, upper = flip(door), [flip(h) for h in lower], [flip(h) for h in upper]
    holes = [door, *lower, *upper]
    s.wall(0, width, .62, eave, holes, "brick")
    # Rendered plinth, a hand's width proud of the brick, with a cellar light.
    s.box((0, -.05, 0), (width, .1, .60), "stone")
    s.extrude(((-.05, .60), (.02, .60), (.02, .66), (-.02, .66)), 0, width, "stone")
    # String course between the floors and a moulded cornice under the eave.
    s.extrude(((-.055, 3.60), (.02, 3.60), (.02, 3.74), (-.030, 3.74), (-.055, 3.70)), 0, width, "stone")
    s.extrude(((-.04, eave - .30), (.02, eave - .30), (.02, eave), (-.17, eave), (-.17, eave - .06), (-.12, eave - .10), (-.10, eave - .17), (-.05, eave - .21)),
              0, width, "stone")
    for x, z, w, h in holes:
        if (x, z, w, h) == door:
            continue
        s.extrude(((-.085, z - .10), (.10, z - .10), (.10, z), (-.03, z + .004), (-.085, z - .025)), x - .07, x + w + .07, "stone")
        head = z + h
        s.add([(x + dx, y, head + dz) for y in (-.022, .06) for dx, dz in ((-.13, 0), (w + .13, 0), (w + .19, .23), (-.19, .23))],
              ((0, 1, 2, 3), (1, 5, 6, 2), (3, 2, 6, 7), (0, 4, 5, 1), (4, 0, 3, 7)), "stone")
        mid = x + w / 2
        s.add([(mid + dx, y, head + dz) for y in (-.045, .06) for dx, dz in ((-.065, -.012), (.065, -.012), (.09, .27), (-.09, .27))],
              ((0, 1, 2, 3), (1, 5, 6, 2), (3, 2, 6, 7), (4, 0, 3, 7), (0, 4, 5, 1)), "stone")
    # Doorcase: pilasters on blocks, a frieze and a flat hood on brackets.
    x, z, w, h = door
    for a in (x - .20, x + w + .02):
        s.box((a, -.055, z), (a + .18, .03, z + h + .06), "stone")
        s.box((a - .02, -.075, z), (a + .20, .03, z + .20), "stone")
        s.extrude(((-.34, z + h + .19), (-.30, z + h + .10), (-.14, z + h + .02), (-.075, z + h - .16), (-.055, z + h - .24), (-.055, z + h + .26), (-.34, z + h + .26)),
                  a + .045, a + .135, "stone")
    s.box((x - .20, -.07, z + h + .06), (x + w + .20, .03, z + h + .26), "stone")
    s.extrude(((-.42, z + h + .26), (.02, z + h + .26), (.02, z + h + .40), (-.44, z + h + .35), (-.46, z + h + .32), (-.44, z + h + .29)),
              x - .32, x + w + .32, "stone")
    # Steps with rounded nosings, and rails to hold on the way down.
    top, going, riser = z, .30, z / 5
    for i in range(5):
        front = -.95 - going * i
        rise = top - riser * i
        s.box((x - .32, front, 0), (x + w + .32, .0 if i == 0 else front + going, rise - .03), "step")
        s.extrude(((front - .022, rise - .034), (front - .010, rise - .045), (.0 if i == 0 else front + going, rise - .045), (.0 if i == 0 else front + going, rise),
                   (front - .012, rise), (front - .024, rise - .012)), x - .34, x + w + .34, "step")
    for a in (x - .27, x + w + .27):
        foot = -.95 - going * 4 + .10
        s.tube(((a, -.06, top + .92), (a, -.85, top + .92), (a, foot, .92 + riser), (a, foot - .05, .86 + riser), (a, foot - .05, .80 + riser)), .017, "iron")
        for k in range(12):
            y = -.10 - (abs(foot) - .10) * k / 11
            ground = top if y > -.95 else top - riser * (1 + int((-.95 - y) / going))
            rail = top + .92 if y > -.85 else top + .92 - (top - riser) * (-.85 - y) / (-.85 - foot)
            s.tube(((a, y, ground), (a, y, rail)), .0085, "iron", 6)
        s.lathe(((.0, .10), (.022, .085), (.026, .06), (.014, .03), (.022, .0)), (a, foot, .92 + riser), "iron", 14)
    # Party wall edge, gable sides and roof.
    slope = (depth / 2, eave + 2.55)
    for xx, order in ((0., 1), (width, -1)):
        ring = [(xx, 0, 0), (xx, depth, 0), (xx, depth, eave), (xx, *slope), (xx, 0, eave)][::-order]
        s.add(ring, (tuple(range(5)),), "brick")
    s.quad((width, depth, 0), (0, depth, 0), (0, depth, eave), (width, depth, eave), "brick")
    s.quad((0, -.10, eave), (width, -.10, eave), (width, slope[0], slope[1]), (0, slope[0], slope[1]), "slate")
    s.quad((width, depth + .1, eave), (0, depth + .1, eave), (0, *slope), (width, *slope), "slate")
    _slope(s, 0, width, (-.20, eave - .02), (slope[0], slope[1] + .02), "slate", rng)
    _gutter(s, 0, width, -.26, eave + .03)
    s.tube(((.10, -.26, eave), (.10, -.20, eave - .22), (.10, -.075, eave - .40), (.10, -.075, .55), (.10, -.13, .48)), .036, "zinc", 12)
    for level in (1.6, 3.2, 4.8):
        s.tube(((.10, -.075, level), (.10, -.075, level + .06)), .044, "zinc", 12)
    s.tube([(k * width / 24, slope[0], slope[1] + .015 + .012 * (k % 2)) for k in range(25)], .085, "terracotta", 10)
    # A chimney on the party wall with four pots.
    cx, cy, base = width - .32, slope[0] + .1, slope[1] - .5
    s.box((cx - .32, cy - .75, base), (cx + .32, cy + .75, base + 1.55), "brick")
    s.box((cx - .37, cy - .80, base + 1.30), (cx + .37, cy + .80, base + 1.38), "brick")
    s.box((cx - .40, cy - .83, base + 1.55), (cx + .40, cy + .83, base + 1.63), "stone")
    for k in range(4):
        s.lathe(((.125, 0), (.105, .05), (.095, .34), (.115, .36), (.115, .40), (.08, .40), (.075, .1)), (cx, cy - .54 + .36 * k, base + 1.62), "terracotta", 18)
    return [(h, rng.randrange(3)) for h in (*lower, *upper)], door


def guesthouse(at: Sequence[float], turn: float = 0., plan: str = "left", *, door: RGB = (.03, .07, .10), seed: int = 0) -> bpy.types.Object:
    """A two-storey brick guesthouse in a terrace, with the steps of a raised ground floor."""
    key = f"guesthouse {plan} {seed % 3}"
    rng = Random(f"{plan}{seed % 3}")
    if key not in _MESHES or key not in bpy.data.meshes:
        shape = Shape()
        bpy.app.driver_namespace[key] = _guesthouse(shape, plan, rng)
        _MESHES[key] = shape.mesh(key)
    windows, entry = bpy.app.driver_namespace[key]
    root = place(_MESHES[key], at, turn)
    for (x, z, w, h), dress in windows:
        place(sash_window(w, h, (dress + seed) % 3), (x, 0, z), parent=root)
    place(panel_door(), (entry[0], 0, entry[1]), parent=root, color=door)
    return root


VILLA = (9.6, 6.3, 7.6)   # width, eave height, depth


def _arch(s: Shape, x: float, z: float, w: float, h: float, name: str, reveal: float, y: float = 0.) -> None:
    """Fill the corners above a round arch inside a square opening, and line its soffit."""
    r, top, n = w / 2, z + h, 12
    curve = [(x + r - r * cos(pi * k / n), top - r + r * sin(pi * k / n)) for k in range(n + 1)]
    for (a, c), (b, d) in pairwise(curve):
        s.quad((a, y, c), (b, y, d), (b, y, top), (a, y, top), name)
        s.quad((a, y + reveal, c), (b, y + reveal, d), (b, y, d), (a, y, c), name)


def _surround(s: Shape, x: float, z: float, w: float, h: float, name: str, *, band: float = .15, out: float = .03) -> None:
    """A flat moulded band round an opening, with a sill."""
    for low, high in (((x - band, -out, z), (x, .02, z + h)), ((x + w, -out, z), (x + w + band, .02, z + h)), ((x - band - .03, -out - .015, z + h), (x + w + band + .03, .02, z + h + band + .02))):
        s.box(low, high, name)
    s.box((x - band - .04, -out - .06, z - .09), (x + w + band + .04, .10, z), name)


def casement(w: float, h: float, dress: int = 0, reveal: float = .16) -> bpy.types.Mesh:
    """A pair of glazed doors or casements that meet in the middle, with curtains and a room."""
    def draw(s: Shape) -> None:
        rng = Random(17 * dress + round(100 * h))
        y, jamb, stile = reveal, .05, .060
        for x0, x1, z0, z1 in ((0, jamb, 0, h), (w - jamb, w, 0, h), (jamb, w - jamb, h - jamb, h), (jamb, w - jamb, 0, .03)):
            s.box((x0, y - .015, z0), (x1, y + .08, z1), "sash")
        mid = w / 2
        for a, b in ((jamb, mid - .003), (mid + .003, w - jamb)):
            for x0, x1, z0, z1 in ((a, a + stile, .03, h - jamb), (b - stile, b, .03, h - jamb), (a + stile, b - stile, .03, .03 + (.22 if h > 2 else .08)),
                                   (a + stile, b - stile, h - jamb - .065, h - jamb)):
                s.box((x0, y, z0), (x1, y + .042, z1), "sash")
            low, high = .03 + (.22 if h > 2 else .08), h - jamb - .065
            count = 4 if h > 2 else 3
            for k in range(1, count):
                z = low + (high - low) * k / count
                s.box((a + stile, y + .008, z - .011), (b - stile, y + .034, z + .011), "sash")
            s.quad((a + stile, y + .021, low), (b - stile, y + .021, low), (b - stile, y + .021, high), (a + stile, y + .021, high), "pane")
        s.box((mid - .02, y - .012, .03), (mid + .02, y + .002, h - jamb), "sash")
        _room(s, w, h, y + .08)
        if dress != 1:
            _folds(s, .03, w - .03, .02, h - .03, y + .15, "net", rng, pitch=.08, depth=.02)
        _folds(s, .0, w * .30, -.02, h - .02, y + .22, "drape", rng, gather=.3)
        _folds(s, w * .70, w, -.02, h - .02, y + .22, "drape", rng, gather=-.3)
    return cached(f"casement {w:.2f} {h:.2f} {dress}", draw)


def shutter(w: float, h: float) -> bpy.types.Mesh:
    """One louvred leaf, hinged at the origin and lying open along +X against the wall. Painted by the object's colour."""
    def draw(s: Shape) -> None:
        y0, y1, stile = -.058, -.022, .055
        s.box((0, y0, 0), (stile, y1, h), "shutter")
        s.box((w - stile, y0, 0), (w, y1, h), "shutter")
        rails = (0, h * .46, h - .075)
        for z in rails:
            s.box((stile, y0, z), (w - stile, y1, z + .075), "shutter")
        for low, high in ((rails[0] + .075, rails[1]), (rails[1] + .075, rails[2])):
            count = round((high - low) / .042)
            for k in range(count):
                z = low + (high - low) * k / count
                s.extrude(((y0 + .002, z), (y0 + .008, z - .004), (y1 - .002, z + .034), (y1 - .008, z + .038)), stile, w - stile, "shutter")
        for z in (h * .16, h * .84):
            s.box((-.02, y1 - .004, z), (.10, y1 + .022, z + .03), "iron")
    return cached(f"shutter {w:.2f} {h:.2f}", draw)


def _balcony(s: Shape, x0: float, x1: float, z: float, out: float = .95) -> None:
    """A stone slab on scrolled brackets behind a railing of bellied bars."""
    s.extrude(((-out, z - .14), (.0, z - .14), (.0, z), (-out - .05, z), (-out - .06, z - .05), (-out - .02, z - .08)), x0, x1, "stone")
    for x in (x0 + .25, (x0 + x1) / 2 - .06, x1 - .37):
        s.extrude(((-out + .12, z - .14), (-out + .14, z - .24), (-out + .34, z - .33), (-.22, z - .42), (-.10, z - .60), (.0, z - .64), (.0, z - .14)), x, x + .13, "stone")
    top, y = z + 1.0, -out + .05
    corners = ((x0 + .05, .0), (x0 + .05, y), (x1 - .05, y), (x1 - .05, .0))
    for level, radius in ((top, .019), (z + .08, .011), (top - .11, .009)):
        s.tube([(a, b, level) for a, b in corners], radius, "iron", 8)
    for (ax, ay), (bx, by) in pairwise(corners):
        length = hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / length, (by - ay) / length
        for k in range(1, round(length / .125)):
            px, py = ax + ux * k * .125, ay + uy * k * .125
            belly = [(0, .08), (.035, .16), (.085, .30), (.085, .40), (.03, .58), (0, .72), (0, .90)]
            s.tube([(px + uy * o, py - ux * o, z + d) for o, d in belly], .0068, "iron", 6)


def _villa(s: Shape, plan: str, wall: str, rng: Random) -> list[tuple[str, Hole, int]]:
    width, eave, depth = VILLA
    third = width / 3
    fits: list[tuple[str, Hole, int]] = []
    upper: list[Hole] = [(third * k + third / 2 - .55, 3.62, 1.10, 2.26 if (plan == "balcony" and k == 1) else 1.55) for k in range(3)]
    if plan != "balcony":
        upper = [(x, z + .30, w, h) for x, z, w, h in upper]
    else:
        upper = [(x, z + (0 if h > 2 else .60), w, h) for x, z, w, h in upper]
    if plan == "loggia":
        arches: list[Hole] = [(third * k + .42, .32, third - .84, 2.62) for k in range(3)]
        s.wall(0, width, .3, eave, [*arches, *upper], wall, reveal=.16, inner="stone")
        for x, z, w, h in arches:
            _arch(s, x, z, w, h, wall, .42)
            for a, b in ((x, .16), (x + w, .16)):
                s.quad((a, .42, z), (a, .16, z), (a, .16, z + h), (a, .42, z + h), wall)
            s.box((x - .10, -.05, z + h - w / 2 - .10), (x + .02, .44, z + h - w / 2), "stone")
            s.box((x + w - .02, -.05, z + h - w / 2 - .10), (x + w + .10, .44, z + h - w / 2), "stone")
        back, lower = 2.3, [(third * k + third / 2 - .6, .32, 1.2, 2.3) for k in range(3)]
        frame, s.frame = s.frame, s.frame @ Matrix.Translation((0, back, 0))
        s.wall(0, width, .3, 3.3, lower, wall, reveal=.16)
        s.frame = frame
        s.quad((0, .42, 3.2), (width, .42, 3.2), (width, back, 3.2), (0, back, 3.2), "stone")
        s.quad((0, .42, .32), (0, back, .32), (width, back, .32), (width, .42, .32), "terracotta")
        # Clear of the outer wall: faces in one plane shade each other black in Cycles.
        for x in (.02, width - .02):
            s.quad((x, .42, .3), (x, back, .3), (x, back, 3.2), (x, .42, 3.2), wall)
        fits += [("inner", h, k % 3) for k, h in enumerate(lower)]
    else:
        sides = [(third / 2 - .6, 1.02, 1.2, 1.75), (width - third / 2 - .6, 1.02, 1.2, 1.75)]
        entry: Hole = (width / 2 - .75, .34, 1.5, 2.78)
        s.wall(0, width, .3, eave, [*sides, entry, *upper], wall, reveal=.16, inner="stone")
        x, z, w, h = entry
        _arch(s, x, z, w, h, wall, .16)
        for k in range(15):
            a, b = pi * k / 15 + .012, pi * (k + 1) / 15 - .012
            cx, cz, r0, r1 = x + w / 2, z + h - w / 2, w / 2 - .005, w / 2 + .22
            ring = [(cx - r * cos(t), cz + r * sin(t)) for r, t in ((r0, a), (r1, a), (r1, b), (r0, b))]
            s.add([(px, yy, pz) for yy in (-.045, .02) for px, pz in ring], ((0, 1, 2, 3), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0), (0, 3, 7, 4)), "stone")
        for a in (x - .22, x + w - .005):
            s.box((a, -.045, .0), (a + .225, .02, z + h - w / 2), "stone")
        for k in range(2):
            s.box((x - .35 - .15 * k, -.42 - .32 * k, 0), (x + w + .35 + .15 * k, .16, .32 - .16 * k), "step")
        # Boarded double doors with a glazed half round above.
        spring = z + h - w / 2
        for a, b in ((x, x + w / 2 - .003), (x + w / 2 + .003, x + w)):
            for k in range(5):
                c = a + (b - a) * k / 5
                s.box((c + .002, .10 + .003 * (k % 2), z + .01), (c + (b - a) / 5 - .002, .15, spring - .02), "door")
            for low in (z + .22, z + 1.05, spring - .30):
                s.box((a + .04, .085, low), (b - .04, .102, low + .11), "door")
        s.box((x, .06, spring - .03), (x + w, .16, spring + .04), "stone")
        s.quad((x, .12, spring), (x + w, .12, spring), (x + w, .12, z + h), (x, .12, z + h), "pane")
        for k in range(1, 5):
            t = pi * k / 5
            s.tube(((x + w / 2, .115, spring), (x + w / 2 - .74 * cos(t), .115, spring + .74 * sin(t))), .012, "iron", 6)
        frame, s.frame = s.frame, s.frame @ Matrix.Translation((x, 0, z))
        _room(s, w, h, .16)
        s.frame = frame
        fits += [("window", h, k) for k, h in enumerate(sides)]
        for x, z, w, h in sides:
            _surround(s, x, z, w, h, "stone")
    for k, (x, z, w, h) in enumerate(upper):
        _surround(s, x, z, w, h, "stone")
        fits.append(("window", (x, z, w, h), (k + 1) % 3))
    if plan == "balcony":
        _balcony(s, width / 2 - 1.55, width / 2 + 1.55, 3.58)
    elif plan == "terrace":
        _balcony(s, .5, width - .5, 3.58)
    # Plinth, string course, quoins and the wooden eave.
    if plan != "loggia":
        for a, b in ((0, width / 2 - .97), (width / 2 + .97, width)):
            s.box((a, -.06, 0), (b, .1, .55), "stone")
    else:
        s.box((-.02, -.06, 0), (width + .02, .42, .315), "stone")
    s.extrude(((-.05, 3.30), (.02, 3.30), (.02, 3.44), (-.03, 3.44), (-.05, 3.41)), 0, width, "stone")
    for k in range(12):
        long = .52 if k % 2 else .34
        z = .58 + k * .47
        if z + .45 < eave - .1:
            s.box((-.025, -.03, z), (long, .02, z + .45), "stone")
            s.box((width - long, -.03, z), (width + .025, .02, z + .45), "stone")
    for a, b in (((0, 0), (0, depth)), ((width, depth), (width, 0)), ((width, depth), (0, depth))):
        s.quad((b[0], b[1], 0), (a[0], a[1], 0), (a[0], a[1], eave), (b[0], b[1], eave), wall)
    over, pitch = .55, .42
    x0, x1, y0, y1 = -over, width + over, -over, depth + over
    run = (y1 - y0) / 2
    base, peak = eave + .02, eave + .02 + run * pitch
    s.quad((x0, y0, base), (x0, y1, base), (x1, y1, base), (x1, y0, base), "eave")
    a, b, c, d = (x0, y0, base + .06), (x1, y0, base + .06), (x1, y1, base + .06), (x0, y1, base + .06)
    e, f = (x0 + run, y0 + run, peak), (x1 - run, y0 + run, peak)
    s.add((a, b, c, d, e, f), ((0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)), "clay")
    for k in range(round((x1 - x0) / .62)):
        x = x0 + .2 + k * .62
        s.extrude(((y0 + .05, base - .13), (.02, base - .13), (.02, base), (y0 + .02, base), (y0 + .02, base - .09)), x, x + .09, "eave")
    _barrel(s, x0, x1, (y0 - .04, base + .07), (y0 + run, peak + .02), "clay", rng, hips=True)
    for origin, angle in (((x1, y0, 0), pi / 2), ((x0, y1, 0), -pi / 2)):
        frame, s.frame = s.frame, s.frame @ Matrix.Translation(origin) @ Matrix.Rotation(angle, 4, "Z")
        _barrel(s, 0, y1 - y0, (-.04, base + .07), (run, peak + .02), "clay", rng, hips=True)
        s.frame = frame
    for start, stop in ((a, e), (b, f), (e, f)):
        count = max(2, round(span(start, stop) / .36))
        for k in range(count):
            s.tone = rng.uniform(.2, .8)
            p, q = Vector(start).lerp(stop, k / count), Vector(start).lerp(stop, (k + 1.12) / count)
            s.tube((p + Vector((0, 0, .055)), q + Vector((0, 0, .040))), (.105, .085), "clay", 10)
    s.tone = .5
    return fits


def villa(at: Sequence[float], turn: float = 0., plan: str = "balcony", *, wall: str = "ochre", shutters: RGB = (.05, .13, .10),
          door: RGB = (.11, .050, .022), seed: int = 0) -> bpy.types.Object:
    """A two-storey stucco villa under clay tiles. plan is balcony, terrace or loggia; wall is a STUCCO key."""
    key = f"villa {plan} {wall}"
    if key not in _MESHES or key not in bpy.data.meshes:
        shape = Shape()
        bpy.app.driver_namespace[key] = _villa(shape, plan, wall, Random(key))
        _MESHES[key] = shape.mesh(key)
    root = place(_MESHES[key], at, turn, color=door)
    for kind, (x, z, w, h), dress in bpy.app.driver_namespace[key]:
        y = 2.3 if kind == "inner" else 0.
        place(casement(w, h, (dress + seed) % 3), (x, y, z), parent=root)
        if kind == "window":
            for hinge, flip in ((x - .16, -1), (x + w + .16, 1)):
                leaf = place(shutter(w / 2, h), (hinge, -.005, z), parent=root, color=shutters)
                leaf.scale.x = flip
    return root


def garden_wall(start: Sequence[float], stop: Sequence[float], wall: str = "white", *, height: float = .75, rail: float = .85,
                gate: float | None = None) -> bpy.types.Object:
    """A low stucco wall with coping, piers and iron railings, from start to stop. gate is a gap centred that far along."""
    s = Shape()
    length = span(start, stop)
    parts = [(0., length)] if gate is None else [(0., gate - .75), (gate + .75, length)]
    for a, b in parts:
        s.box((a, -.11, 0), (b, .11, height), wall)
        s.extrude(((-.16, height), (.16, height), (.16, height + .05), (.0, height + .09), (-.16, height + .05)), a, b, "stone")
        for x in (a, b):
            tall = height + rail + .12
            s.box((x - .19, -.19, 0), (x + .19, .19, tall), wall)
            s.box((x - .24, -.24, tall), (x + .24, .24, tall + .08), "stone")
            s.lathe(((.10, 0), (.07, .04), (.06, .07), (.13, .13), (.155, .21), (.13, .29), (.07, .34), (.0, .36)), (x, 0, tall + .08), "stone", 20)
        for level, radius in ((height + rail, .015), (height + .17, .011)):
            s.tube(((a + .19, 0, level), (b - .19, 0, level)), radius, "iron", 6)
        for k in range(1, int((b - a - .38) / .13) + 1):
            x = a + .19 + .13 * k
            s.tube(((x, 0, height + .06), (x, 0, height + rail + .06)), .0075, "iron", 5)
            s.lathe(((.0, .09), (.017, .035), (.007, .0)), (x, 0, height + rail + .06), "iron", 6)
    if gate is not None:
        a, b, top = gate - .54, gate + .54, height + rail
        for level in (.12, .80, top):
            s.tube(((a, 0, level), (b, 0, level)), .014, "iron", 6)
        for k in range(10):
            s.tube(((a + .12 * k, 0, .10), (a + .12 * k, 0, top + .10 * sin(pi * k / 9))), .0085, "iron", 5)
    return place(s.mesh("garden wall"), start, bearing(start, stop))


# Streets -------------------------------------------------------------------------------------------


def camber(x: float, half: float) -> float:
    """Height of a carriageway above its gutters, 75 mm at the crown. half is half its width in metres."""
    return .075 * (1 - min(1., abs(x) / (half - .28)) ** 2)


def road(half: float, start: float, stop: float, *, walk: float = 3., kerb: float = .125, paving: str = "paving", marks: str = "",
         seed: int = 3) -> bpy.types.Object:
    """A cambered carriageway along Y with gutters, kerbstones and pavements. marks is "centre", "edges" or both."""
    rng = Random(seed)
    s = Shape()
    channel = half - .28
    across = [(-half, -.012), *((x, camber(x, half)) for x in (channel * k / 8 for k in range(-8, 9))), (half, -.012)]
    rows = max(2, round((stop - start) / 2))
    points = [(x, start + (stop - start) * j / rows, z) for j in range(rows + 1) for x, z in across]
    n = len(across)
    s.add(points, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(rows) for i in range(n - 1)], "asphalt", True)

    for side in (-1, 1):
        y = start
        while y < stop:
            length = rng.uniform(.86, .94)
            inner, low, tip = side * half, -.2, kerb + rng.uniform(-.004, .004)
            skew = rng.uniform(-.004, .004)
            a, b = sorted((inner + skew, inner + side * .15 + skew))
            s.box((a, y + .003, low), (b, y + length - .003, tip), "kerb")
            y += length
        a, b = sorted((side * (half + .152), side * (half + walk)))
        s.quad((a, start, kerb - .004), (b, start, kerb - .004), (b, stop, kerb - .004), (a, stop, kerb - .004), paving)
    if "centre" in marks:
        y = start
        while y < stop:
            s.add([(x, yy, camber(x, half) + .004) for yy in (y, y + .75, y + 1.5) for x in (-.06, .06)], ((0, 1, 3, 2), (2, 3, 5, 4)), "line")
            y += 4.2
    if "edges" in marks:
        for side in (-1, 1):
            x = side * (half - .30)
            s.quad((x - .05, start, .010), (x + .05, start, .010), (x + .05, stop, .010), (x - .05, stop, .010), "line")
    # Iron gullies every 18 metres and a few covers in the carriageway.
    y = start + 7
    while y < stop:
        for side in (-1, 1):
            a, b = sorted((side * (half - .36), side * (half - .03)))
            for k in range(9):
                s.box((a, y + .05 * k, -.02), (b, y + .05 * k + .026, .012), "iron")
            s.box((a - .03, y - .04, -.03), (b + .02, y - .004, .014), "iron")
            s.box((a - .03, y + .43, -.03), (b + .02, y + .466, .014), "iron")
        y += 18
    return place(s.mesh("road"))


def patch(low: tuple[float, float], high: tuple[float, float], half: float) -> bpy.types.Object:
    """A darker trench repair 4 mm proud of a road's camber. half is the road's half width."""
    s = Shape()
    xs = [low[0] + (high[0] - low[0]) * k / 6 for k in range(7)]
    rows = max(1, round((high[1] - low[1]) / 2))
    ys = [low[1] + (high[1] - low[1]) * k / rows for k in range(rows + 1)]
    points = [(x, y, camber(x, half) + .004) for y in ys for x in xs]
    s.add(points, [(j * 7 + i, j * 7 + i + 1, (j + 1) * 7 + i + 1, (j + 1) * 7 + i) for j in range(rows) for i in range(6)], "patch", True)
    return place(s.mesh("patch"))


def lamp_post(at: Sequence[float], turn: float = 0.) -> bpy.types.Object:
    """A cast-iron street lamp 4.1 m tall with a glazed lantern."""
    def draw(s: Shape) -> None:
        s.lathe(((.17, 0), (.17, .10), (.14, .13), (.13, .55), (.15, .58), (.15, .64), (.085, .70), (.062, .82), (.058, 1.0), (.045, 2.9), (.060, 2.93),
                 (.060, 2.98), (.040, 3.02), (.036, 3.25), (.075, 3.31), (.075, 3.34)), (0, 0, 0), "iron", 24)
        s.tube(((-.30, 0, 2.98), (.30, 0, 2.98)), (.014, .014), "iron")
        for x in (-.31, .31):
            s.lathe(((0, .028), (.024, .012), (.024, -.012), (0, -.028)), (x, 0, 2.98), "iron", 12)
        low, high = .115, .185
        for k in range(4):
            a = pi / 4 + k * pi / 2
            b = a + pi / 2
            r = 2 ** .5
            p = [(low * r * cos(a), low * r * sin(a), 3.34), (low * r * cos(b), low * r * sin(b), 3.34),
                 (high * r * cos(b), high * r * sin(b), 3.78), (high * r * cos(a), high * r * sin(a), 3.78)]
            s.quad(*p, "pane")
            s.tube((p[0], p[3]), .010, "iron", 6)
            s.tube((p[3], p[2]), .012, "iron", 6)
        s.lathe(((.0, 4.06), (.018, 4.03), (.020, 3.99), (.012, 3.96), (.060, 3.94), (.075, 3.90), (.20, 3.80), (.285, 3.775), (.285, 3.765), (.05, 3.765)), (0, 0, 0), "iron", 4)
        s.lathe(((.0, 3.66), (.050, 3.63), (.066, 3.57), (.050, 3.50), (.03, 3.46), (.03, 3.36)), (0, 0, 0), "lamp", 20)
    return place(cached("lamp post", draw), at, turn)


def lettering(text: str, size: float, name: str, *, depth: float = .004, parent: bpy.types.Object | None = None, at: Sequence[float] = (0, 0, 0),
              turn: Sequence[float] = (pi / 2, 0, 0), spacing: float = 1.05) -> bpy.types.Object:
    """Raised letters in Blender's built-in face."""
    data = bpy.data.curves.new(text, "FONT")
    data.body, data.size, data.extrude, data.bevel_depth, data.space_character = text, size, depth, depth * .35, spacing
    data.align_x, data.align_y = "CENTER", "CENTER"
    data.materials.append(mat(name))
    obj = bpy.data.objects.new(text, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler, obj.parent = at, turn, parent
    return obj


def sign_board(text: str, at: Sequence[float], turn: float = 0., *, width: float = 1.15, height: float = .66,
               color: RGB = (.008, .055, .060)) -> tuple[bpy.types.Object, bpy.types.Object]:
    """A hanging enamel sign on a wrought bracket. Returns the bracket and the board, which swings about its X axis.

    at is the wall end of the bracket. The board hangs along the bracket's -X side and reads from -Y and +Y.
    """
    MAKERS["sign"] = lambda: look.paint(color, rough=.16, coat=.8, chips=.3, dust=.4, under=(.12, .06, .035), name="Sign enamel")
    MAKERS["gilt"] = lambda: look.metal("gold", rough=.28, smudge=.8, name="Gilt")
    MAKERS["cream"] = lambda: look.paint((.76, .66, .45), rough=.30, dust=.3, name="Cream enamel")
    reach = width + .34

    def bracket(s: Shape) -> None:
        s.tube(((0, 0, 0), (-reach, 0, 0)), .016, "iron", 12)
        s.box((-.012, -.035, -.62), (.012, .035, .10), "iron")
        curl = [(-.30 - .26 * cos(t) * (1 - t / 9), 0, -.26 + .24 * sin(t) * (1 - t / 9)) for t in [k * .28 for k in range(24)]]
        s.tube(curl, .008, "iron", 8)
        s.tube(((-.01, 0, -.56), (-.12, 0, -.42), (-.26, 0, -.16), (-.44, 0, -.015)), .010, "iron", 8)
        s.lathe(((0, .05), (.024, .034), (.030, .010), (.016, -.016), (0, -.03)), (-reach, 0, 0), "gilt", 16)
        for x in (-.22, -.22 - .8 * width):
            s.tube([(x + .020 * cos(k * tau / 12), 0, -.022 + .026 * sin(k * tau / 12)) for k in range(13)], .0045, "iron", 6)

    def board(s: Shape) -> None:
        x0, x1, z0, z1 = -.17 - width, -.17, -.075 - height, -.075
        s.box((x0, -.018, z0), (x1, .018, z1), "sign")
        for a, b, c, d in ((x0 - .012, x1 + .012, z1 - .022, z1 + .012), (x0 - .012, x1 + .012, z0 - .012, z0 + .022), (x0 - .012, x0 + .022, z0, z1), (x1 - .022, x1 + .012, z0, z1)):
            s.box((a, -.030, c), (b, .030, d), "iron")
        for y in (-.0195, .0195):
            for a, b, c, d in ((x0 + .045, x1 - .045, z1 - .053, z1 - .047), (x0 + .045, x1 - .045, z0 + .047, z0 + .053), (x0 + .045, x0 + .051, z0 + .053, z1 - .053),
                               (x1 - .051, x1 - .045, z0 + .053, z1 - .053)):
                s.box((a, y - .001, c), (b, y + .001, d), "gilt")

    arm = place(cached(f"bracket {width}", bracket), at, turn)
    panel = place(cached(f"board {width}", board), (0, 0, 0), parent=arm)
    for side in (-1, 1):
        lettering(text, height * .66, "cream", parent=panel, at=(-.17 - width / 2, side * .019, -.075 - height / 2), turn=(pi / 2, 0, 0 if side < 0 else pi))
    return arm, panel


def bearing(start: Sequence[float], stop: Sequence[float]) -> float:
    return atan2(stop[1] - start[1], stop[0] - start[0])


def span(start: Sequence[float], stop: Sequence[float]) -> float:
    return hypot(stop[0] - start[0], stop[1] - start[1])
