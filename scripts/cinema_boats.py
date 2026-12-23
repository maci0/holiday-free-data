"""Water craft for the film takes.

    rider = sailboard(("coral", "sky"))            # or two linear RGB colours
    rider.root.location = (x, y, waterline)        # origin at the board's centre, bow along +X
    rider.pose(rake=.12, lean=-.35, sheet=.25, camber=1., flutter=0., seconds=t)
    rider.grips["front_port"], rider.straps[0]     # empties for hands and feet, world matrices

``rake`` tips the rig aft and ``lean`` tips it to starboard, in radians about the mast foot. ``sheet`` turns
the boom off the board's centre line; positive swings the clew to starboard. ``camber`` from -1 to 1 fills
the sail to starboard or port, and ``flutter`` from 0 to 1 shakes the leech.

Grips follow the hand rule of cinema_craft: Y runs along the boom toward the thumb, Z leaves the palm.

    boat = launch()                                # 6.8 m; also dinghy() 3.6 m and ferry() 34 m
    boat.ride(x, y, heading, height, pitch, roll)  # root on the waterline, bow along +X
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from math import cos, pi, sin, tau

import bpy
import numpy as np
from cinema_craft import (
    Array,
    Color,
    Part,
    Shader,
    aluminium,
    cloth,
    empty,
    glass,
    lacquer,
    rubber,
    section,
    smooth_path,
    spline,
    varnished_wood,
)
from mathutils import Matrix, Vector

COLORS: dict[str, Color] = {
    "coral": (.68, .055, .030), "sky": (.020, .200, .520), "sun": (.78, .42, .020), "leaf": (.055, .330, .070),
    "violet": (.150, .040, .330), "white": (.74, .75, .74), "teal": (.010, .260, .270), "pink": (.70, .060, .220),
}
BOARD = 2.80
MAST = 4.60
FOOT = (.08, 0., .115)  # Mast foot on the deck.
BOOM = 1.36  # Boom height above the foot along the mast.
SAIL = (4.45, 1.98)  # Luff length and boom-height chord in metres.


def film(name: str, color: Color, *, clear: float = 0., weave: float = 1.) -> bpy.types.Material:
    """Translucent sail laminate. ``clear`` 1 is window film, 0 is dyed cloth that glows when backlit."""
    s = Shader(name)
    u, v, _ = s.xyz(s.coord("UV"))
    grid = abs((u / .0060).frac() - .5).step(.44, .49).max(abs((v / .0060).frac() - .5).step(.44, .49))
    crinkle = s.noise(s.coord("UV"), 7, 5, .6, .6)
    fine = s.noise(s.coord("UV"), 60, 4)
    normal = s.bump(crinkle * 2.4 + fine * .10 + grid * .03 * weave)
    gloss = s.node("ShaderNodeBsdfGlossy")
    gloss.inputs["Roughness"].default_value = .10 if clear else .20
    s.plug(normal, gloss.inputs["Normal"])
    through = s.node("ShaderNodeBsdfTransparent" if clear else "ShaderNodeBsdfTranslucent")
    solid = s.node("ShaderNodeBsdfDiffuse")
    tone = s.mix(grid * .35, color, (color[0] * .7, color[1] * .7, color[2] * .7))
    tone = s.mix(crinkle.step(.40, .75) * .10, tone, (.55, .55, .53))
    s.plug(tone, solid.inputs[0])
    s.plug((.90, .94, .95) if clear else tone, through.inputs[0])
    body = s.node("ShaderNodeMixShader")
    s.plug((1 - grid * .30 - crinkle.step(.45, .8) * .12) if clear else .52, body.inputs[0])
    s.plug(solid.outputs[0], body.inputs[1])
    s.plug(through.outputs[0], body.inputs[2])
    top = s.node("ShaderNodeMixShader")
    s.plug((s.sheen_of_sheet(1.5) * (1.6 if clear else 1.)).clamp(), top.inputs[0])
    s.plug(body.outputs[0], top.inputs[1])
    s.plug(gloss.outputs[0], top.inputs[2])
    return s.finish(top.outputs[0])


def deck_paint(name: str, base: Color, second: Color) -> bpy.types.Material:
    """Sailboard deck: sprayed graphics under a gritty, sun-bleached lacquer."""
    s = Shader(name)
    p = s.coord()
    x, y, z = s.xyz(p)
    sweep = x * .55 + abs(y) * 1.1
    band = (sweep - .22).step(0., .003) * (sweep - .52).step(.003, 0.)
    thin = (sweep - .57).step(0., .003) * (sweep - .60).step(.003, 0.)
    color = s.mix(band.max(thin), base, second)
    color = s.mix(z.step(.062, .058), color, (.62, .62, .60))
    grit = s.noise(p, 900, 2, .7)
    tread = x.step(-1.30, -1.24) * x.step(.52, .46) * z.step(.09, .10)
    fine = s.noise(p, 30, 6, .65)
    color = s.mix(tread * .16, color, (.55, .55, .52))
    scuff = (fine * .75 + s.noise(p, 6, 3) * .35).step(.62, .74)
    color = s.mix(scuff * .30, color, (.45, .44, .41))
    wet = s.noise(p, 5, 4).step(.42, .60)
    return s.finish(s.principled(base_color=color, roughness=.16 + tread * .34 - wet * .10 + scuff * .15,
                                 coat_weight=.6, coat_roughness=.05 + tread * .25, normal=s.bump(grit * tread * .35 + fine * .02)))


@dataclass
class Sailboard:
    """One board and rig. ``mast_foot`` carries the rig; ``grips`` and ``straps`` are empties to solve limbs to."""

    root: bpy.types.Object
    mast_foot: bpy.types.Object
    sail: bpy.types.Object
    grips: dict[str, bpy.types.Object] = field(default_factory=dict)
    straps: list[bpy.types.Object] = field(default_factory=list)
    pieces: list[tuple[bpy.types.Object, Array, Array]] = field(default_factory=list)
    lines: list[tuple[bpy.types.Object, Array, Array]] = field(default_factory=list)

    def pose(self, *, rake: float = .10, lean: float = 0., sheet: float = .2, camber: float = 1., flutter: float = 0.,
             seconds: float = 0.) -> None:
        # Sheeting turns the rig about the mast before it tips, as the universal joint does.
        self.mast_foot.matrix_local = (Matrix.Translation(FOOT) @ Matrix.Rotation(lean, 4, "X") @ Matrix.Rotation(-rake, 4, "Y")
                                       @ Matrix.Rotation(sheet, 4, "Z"))
        for obj, flat, coords in self.pieces:
            h, c = coords[:, 0], coords[:, 1]
            belly = np.sin(pi * np.clip(c, 0, 1) ** .62) ** 1.1 * (.42 + .58 * np.sin(pi * np.clip(h * .92 + .04, 0, 1)))
            twist = np.clip(h - .32, 0, 1) ** 1.5 * c * .30
            wave = np.sin(seconds * 31 - c * 9 + h * 14) * np.clip(c - .55, 0, 1) * .10 * flutter
            wave += np.sin(seconds * 19 - c * 6 - h * 9) * c * .05 * flutter
            co = flat.copy()
            co[:, 1] += camber * (belly * .215 + twist) + wave
            obj.data.vertices.foreach_set("co", co.astype(np.float32).reshape(-1))
            obj.data.update()
        for obj, flat, weight in self.lines:  # Slack lines hang and swing.
            co = flat.copy()
            co[:, 1] += weight * (.05 * sin(seconds * 3.1) + .10 * camber)
            obj.data.vertices.foreach_set("co", co.astype(np.float32).reshape(-1))
            obj.data.update()


def _hull(part: Part, paint_: bpy.types.Material) -> None:
    """Planing hull: rounded nose with scoop, flat run aft, hard rails at the tail."""
    s = np.concatenate((1 - np.cos(np.linspace(0, pi / 2, 30)), np.linspace(1, 9, 60)[1:-1])) / 9
    s = np.concatenate((s, 1 - .02 * (1 - np.sin(np.linspace(0, pi / 2, 9)[1:]))))
    s = np.unique(np.clip(s, 0, 1))
    x = BOARD / 2 - s * BOARD
    half = spline(s, (0, .03, .10, .22, .42, .60, .80, .94, .985, 1.), (.004, .085, .175, .250, .298, .295, .245, .180, .140, .075))
    thick = spline(s, (0, .05, .20, .45, .75, 1.), (.018, .048, .088, .112, .088, .034))
    scoop = .215 * np.clip(1 - s / .52, 0, 1) ** 2.4 + .010 * np.clip((s - .8) / .2, 0, 1) ** 2
    a = np.linspace(0, tau, 64, endpoint=False)
    c, q = np.cos(a), np.sin(a)
    y = half[:, None] * np.sign(c) * np.abs(c) ** .62
    crown = thick[:, None] * (.50 + .50 * np.clip(q, 0, 1) ** .42 * (1 - .12 * np.abs(c) ** 3))
    under = thick[:, None] * (.50 - .50 * np.clip(-q, 0, 1) ** .34)
    z = scoop[:, None] + np.where(q >= 0, crown, under) - .008
    part.grid(paint_, np.stack((np.repeat(x[:, None], 64, 1), y, z), 2), wrap=True, caps=(True, True))


def deck_height(x: float, y: float = 0.) -> float:
    s = np.array([(BOARD / 2 - x) / BOARD])
    thick = float(spline(s, (0, .05, .20, .45, .75, 1.), (.018, .048, .088, .112, .088, .034))[0])
    half = float(spline(s, (0, .03, .10, .22, .42, .60, .80, .94, .985, 1.), (.004, .085, .175, .250, .298, .295, .245, .180, .140, .075))[0])
    scoop = .215 * max(0., 1 - float(s[0]) / .52) ** 2.4 + .010 * max(0., (float(s[0]) - .8) / .2) ** 2
    c = min(1., abs(y) / half) ** (1 / .62)
    return scoop - .008 + thick * (.5 + .5 * max(0., 1 - c * c) ** .21 * (1 - .12 * c**3))


def _outline(h: Array) -> tuple[Array, Array]:
    """Luff offset and leech position behind the mast base for sail heights 0..1."""
    luff = -.012 - .30 * h**2.1
    leech = luff - spline(h, (0, .04, .155, .30, .50, .72, .88, .97, 1.), (.62, .90, 1.52, 1.98, 1.72, 1.24, .82, .44, .20)) * SAIL[1] / 1.98
    return luff, leech


def sailboard(colors: tuple[str | Color, str | Color] = ("coral", "sky")) -> Sailboard:
    """Planing board about 2.8 x 0.6 m with a 5.5 square metre fully battened sail on a 4.6 m mast."""
    first, second = (COLORS[c] if isinstance(c, str) else c for c in colors)
    white = COLORS["white"]
    root = empty("Sailboard")
    board = Part("Board", root)
    _hull(board, deck_paint("Board lacquer", white, first))
    black, foam = lacquer("Moulded black nylon", (.018, .018, .019), .38), rubber("Neoprene", (.020, .020, .022), amount=.12)
    alloy = aluminium("Anodised boom tube", polish=.45, tone=(.30, .31, .33), oil=.05)
    line = cloth("Braided line", (.62, .60, .52), thread=.0016)
    webbing = cloth("Strap webbing", second, thread=.0014)
    rig_root = empty("Mast foot", root, Matrix.Translation(FOOT))
    rider = Sailboard(root, rig_root, rig_root)
    # Mast track, fin and four footstraps.
    board.block(black, (.34, .030, .010), Matrix.Translation((FOOT[0], 0, deck_height(FOOT[0]) + .001)), .004)
    fin_z = np.linspace(0, 1, 24)
    chord = .105 * np.sqrt(np.clip(1 - fin_z**3, .02, 1))
    k = np.linspace(0, 1, 16)
    up, down = section(k, .09, 0.)
    outline = np.concatenate((np.column_stack((k, up)), np.column_stack((k, down))[::-1][1:-1]))
    fin = np.array([[(-1.13 - .085 * h**1.7 - c * q[0], q[1] * c, .012 - .29 * h) for q in outline] for h, c in zip(fin_z, chord, strict=True)])
    board.grid(lacquer("Fin laminate", (.030, .034, .040), .18), fin, wrap=True, caps=(True, True))
    for x, y0, turn in ((-.30, .150, .50), (-.30, -.150, -.50), (-.86, .105, .35), (-.86, -.105, -.35)):
        z = deck_height(x, y0)
        across = Vector((sin(turn), cos(turn), 0))
        arch = smooth_path([Vector((x, y0, z)) + across * a + Vector((0, 0, b)) for a, b in
                            ((-.082, -.004), (-.076, .030), (-.045, .062), (0, .072), (.045, .062), (.076, .030), (.082, -.004))], 6)
        ahead = np.array((cos(turn), -sin(turn), 0)) * .026
        rows = np.array([arch + ahead * t + (0, 0, h) for t, h in ((-1, 0), (-.96, .005), (.96, .005), (1, 0), (.96, -.004), (-.96, -.004), (-1, 0))])
        board.grid(foam, rows)
        board.grid(webbing, np.array([arch + ahead * t + (0, 0, .0062) for t in (-.55, .55)]))
        for end in (0, -1):
            board.studs(alloy, arch[end] + ahead[None] * np.array((-.4, .4))[:, None] + (0, 0, .004), np.tile((0, 0, 1.), (2, 1)), .006, .003, 12)
        # Local Y points across the board toward the rail, Z up through the strap.
        rider.straps.append(empty("Footstrap", root, Matrix.Translation((x, y0, z)) @ Matrix.Rotation(-turn, 4, "Z")))
    board.finish(50)

    # Rig: local Z runs up the mast, the clew lies along -X.
    rig = Part("Spars", rig_root)
    rig.lathe(black, ((-.055, .018), (-.040, .026), (-.012, .021), (.0, .028), (.05, .029), (.09, .025), (.10, .0)), 24, Matrix.Rotation(-pi / 2, 4, "Y"))
    rig.block(black, (.10, .075, .020), Matrix.Translation((0, 0, -.045)), .006)
    h = np.linspace(0, 1, 60)
    bend = _outline(h * MAST / SAIL[0] / 1.02)[0] + .012
    spar = np.column_stack((bend, np.zeros(60), .08 + h * (MAST - .08)))
    rig.tube(lacquer("Carbon mast", (.020, .021, .023), .22), spar, .0235 - .0095 * h, 18)
    clew_h = (BOOM + .10) / SAIL[0]
    clew = np.array((float(_outline(np.array([clew_h]))[1][0]) - .035, 0, BOOM + .10))
    head = np.array((float(np.interp(BOOM, spar[:, 2], bend)) + .045, 0, BOOM))
    arms = {}
    for side in (-1, 1):
        points = [head + (0, side * .030, 0), head + (-.10, side * .150, .004), head + (-.42, side * .262, .020), head + (-.86, side * .275, .040),
                  head + (-1.36, side * .190, .064), clew + (.05, side * .055, 0), clew]
        path = smooth_path(points, 12)
        run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
        cut = int(np.searchsorted(run, 1.35))
        rig.tube(foam, path[:cut + 1], .0158, 16)
        rig.tube(alloy, path[cut:], .0135, 16)
        arms[side] = (path, run)
        for d in np.arange(.06, 1.32, .034):  # Diamond grip rings.
            spot = np.array([np.interp(d, run, path[:, j]) for j in range(3)])
            ahead = np.array([np.interp(d + .01, run, path[:, j]) for j in range(3)]) - spot
            rig.lathe(foam, ((-.004, .0158), (0, .0168), (.004, .0158)), 16, Matrix.Translation(spot) @ Vector(ahead).to_track_quat("X", "Z").to_matrix().to_4x4())
        name = "port" if side > 0 else "starboard"
        for label, d in (("front", .56), ("back", 1.10)):
            spot = np.array([np.interp(d, run, path[:, j]) for j in range(3)])
            ahead = Vector([np.interp(d + .02, run, path[:, j]) - spot[j] for j in range(3)]).normalized()
            y_axis = -ahead  # Thumbs point forward along the boom.
            z_axis = Vector((0, -side, 0))
            z_axis = (z_axis - y_axis * z_axis.dot(y_axis)).normalized()
            rider.grips[f"{label}_{name}"] = empty(f"Boom grip {label} {name}", rig_root,
                                                   Matrix.Translation(spot) @ Matrix((y_axis.cross(z_axis), y_axis, z_axis)).transposed().to_4x4())
        # Harness line: a loop hung between two boom cuffs.
        a, b = (np.array([np.interp(d, run, path[:, j]) for j in range(3)]) for d in (.68, .98))
        t = np.linspace(0, 1, 25)[:, None]
        loop = a + (b - a) * t - np.array((0, 0, 1.)) * (4 * t * (1 - t)) ** .8 * .22 + np.array((0, side * 1., 0)) * (4 * t * (1 - t)) * .03
        hang = Part("Harness line", rig_root)
        hang.tube(line, loop, .0036, 8)
        obj = hang.finish(weld=False)
        flat = np.empty(len(obj.data.vertices) * 3)
        obj.data.vertices.foreach_get("co", flat)
        flat = flat.reshape(-1, 3)
        rider.lines.append((obj, flat, np.clip((BOOM + .05 - flat[:, 2]) / .22, 0, 1)))
        for cuff in (a, b):
            rig.lathe(webbing, ((-.014, .0175), (.014, .0175)), 16, Matrix.Translation(cuff))
    rig.block(black, (.115, .070, .075), Matrix.Translation(head - np.array((.035, 0, 0))), .020, 4)
    rig.tube(line, [clew, clew + (.045, .008, .008), clew + (.050, -.008, .0), clew], .003, 6, smooth=4)
    # Uphaul rope hangs from the boom head to the foot along the luff.
    rope = smooth_path([head + (.02, .01, -.04), (.055, .02, 1.0), (.050, .016, .55), (.035, .012, .12)], 10)
    rig.tube(line, rope, .0085 + .0012 * np.sin(np.arange(len(rope)) * 1.5), 10)
    rig.finish(45)

    # Sail: panels over height and chord, displaced by ``pose``.
    window, dyed, pale = film("Sail window", (.80, .85, .86), clear=1.), film("Sail panel one", first), film("Sail panel two", second)
    plain, sleeve = film("Sail panel white", (.72, .73, .72)), cloth("Mast sleeve", second, thread=.0012, fuzz=.1)
    batten, tape = lacquer("Batten pocket", white, .4), cloth("Seam tape", (.10, .10, .11), thread=.0012, fuzz=0.)
    rows = np.unique(np.concatenate((np.linspace(0, 1, 105), (.155, .30, .47, .62, .76, .88))))
    cols = np.linspace(0, 1, 49)
    luff, leech = _outline(rows)
    flat = np.stack((luff[:, None] + (leech - luff)[:, None] * cols, np.zeros((len(rows), len(cols))),
                     .10 + rows[:, None] * SAIL[0] - (1 - rows[:, None]) ** 12 * cols * -.16), 2)
    coords = np.stack(np.meshgrid(rows, cols, indexing="ij"), 2)
    metres = np.stack((flat[..., 2], -flat[..., 0]), 2)
    bands = (0, .155, .30, .47, .62, .76, .88, 1.)
    skins = (plain, window, window, dyed, pale, plain, dyed)

    def cloth_piece(name: str, mat: bpy.types.Material, points: Array, at: Array, uv: Array | None = None) -> None:
        piece = Part(name, rig_root)
        piece.grid(mat, points, uv=uv)
        obj = piece.finish(180, weld=False)
        thickness = obj.modifiers.new("Laminate", "SOLIDIFY") if name == "Batten" else None
        if thickness is not None:
            thickness.thickness, thickness.offset = .006, 0
        rider.pieces.append((obj, points.reshape(-1, 3), at.reshape(-1, 2)))
        if name == "Sail" and rider.sail is rig_root:
            rider.sail = obj

    for (lo, hi), skin in zip(itertools.pairwise(bands), skins, strict=True):
        pick = (rows >= lo - 1e-9) & (rows <= hi + 1e-9)
        edge = 4 if skin is window else 0  # Window film stops short of the reinforced leech.
        stop = len(cols) - edge
        cloth_piece("Sail", skin, flat[pick][:, 2:stop], coords[pick][:, 2:stop], metres[pick][:, 2:stop])
        if edge:
            cloth_piece("Leech tape", dyed, flat[pick][:, stop - 1:], coords[pick][:, stop - 1:], metres[pick][:, stop - 1:])
    for level in bands[1:-1]:  # Battens lie in raised pockets and taped seams.
        y0 = np.full(49, level)
        a, b = _outline(y0)
        spine = np.column_stack((a + (b - a) * cols * 1.012, np.zeros(49), .10 + level * SAIL[0] - (1 - y0) ** 12 * cols * -.16))
        for name, mat, half in (("Seam", tape, .017), ("Batten", batten, .0085)):
            strip = np.stack((spine - (0, 0, half), spine + (0, 0, half)))
            where = np.stack(np.meshgrid((level, level), cols, indexing="ij"), 2)
            for lift in (-.0016, .0016) if name == "Seam" else (0.,):
                cloth_piece(name, mat, strip + (0, lift, 0), where)
    luff_x = _outline(rows)[0]
    a = np.linspace(-2.6, 2.6, 15)
    pocket = np.stack((luff_x[:, None] + .010 + .031 * np.cos(a) - .055 * np.clip(np.abs(a) - 1.6, 0, 1), .031 * np.sin(a) * (1 - .8 * np.clip(np.abs(a) - 1.6, 0, 1)) * np.ones((len(rows), 1)),
                       .10 + np.repeat(rows[:, None], 15, 1) * SAIL[0]), 2)
    gap = np.abs(pocket[:, 0, 2] - BOOM) > .13  # The sleeve is cut away for the boom clamp.
    first_gap, last_gap = np.flatnonzero(~gap)[[0, -1]]
    sew = Part("Mast sleeve", rig_root)
    sew.grid(sleeve, pocket[:first_gap + 1])
    sew.grid(sleeve, pocket[last_gap:])
    sew.ball(sleeve, (.030, .030, .045), Matrix.Translation((float(luff_x[-1]) + .010, 0, .10 + SAIL[0])))
    sew.finish(60)
    rider.pose()
    return rider


# Hulls ----------------------------------------------------------------------------------------


@dataclass
class Boat:
    """A hull on its waterline, bow along +X. ``draught`` is the depth of the keel below the root."""

    root: bpy.types.Object
    length: float
    beam: float
    draught: float

    def ride(self, x: float, y: float, heading: float, height: float = 0., pitch: float = 0., roll: float = 0.) -> None:
        """Place the boat. A positive pitch lifts the bow and a positive roll dips the starboard side."""
        self.root.matrix_basis = (Matrix.Translation((x, y, height)) @ Matrix.Rotation(heading, 4, "Z")
                                  @ Matrix.Rotation(-pitch, 4, "Y") @ Matrix.Rotation(roll, 4, "X"))

    def twin(self) -> Boat:
        """Another boat of the same build that shares the meshes."""
        root = empty(self.root.name)
        for part in self.root.children:
            copy = part.copy()
            copy.parent = root
            bpy.context.scene.collection.objects.link(copy)
        return Boat(root, self.length, self.beam, self.draught)


def _lines(length: float, beam: float, draught: float, freeboard: float, bow: float, *, full: float = 1.6,
           transom: float = .80, stations: int = 44, ribs: int = 25) -> tuple[Array, Array]:
    """Rows of hull points from the transom to the stem, and the sheer line of the port side.

    freeboard is the height of the side amidships, bow the height of the stem head, full rounds the bilge.
    """
    t = 1 - (1 - np.linspace(0, 1, stations)) ** 1.35
    half = beam / 2 * spline(t, (0, .25, .5, .72, .88, .97, 1), (transom, .97, 1., .84, .50, .16, .012))
    sheer = freeboard * (1.06 - .10 * np.sin(pi * np.clip(t * 1.25, 0, 1))) + (bow - freeboard) * np.clip((t - .45) / .55, 0, 1) ** 2.1
    keel = -draught * spline(t, (0, .3, .75, .92, 1), (.72, 1., .92, .45, -.55))
    x = (t - .5) * length
    u = np.linspace(-1, 1, ribs * 2 - 1)
    a = np.abs(u)
    sharp = full - .75 * np.clip((t - .55) / .45, 0, 1)     # sections turn from round to vee toward the stem
    y = half[:, None] * np.sign(u) * (1 - (1 - a[None]) ** sharp[:, None])
    z = keel[:, None] + (sheer - keel)[:, None] * a[None] ** 1.55
    rake = .16 * freeboard / .5 * np.clip((t - .8) / .2, 0, 1) ** 2
    rows = np.stack((x[:, None] + rake[:, None] * (z - keel[:, None]) / max(.01, bow), y, z), 2)
    return rows, rows[:, -1]


def hull_paint(name: str, side: Color, bottom: Color = (.16, .035, .025), line: Color | None = None, water: float = .06) -> bpy.types.Material:
    """Gloss sides over antifouling, with a boot line, rust weeps and scum at the waterline."""
    s = Shader(name)
    p = s.coord()
    z = s.xyz(p)[2]
    broad, fine = s.noise(p, .9, 5, .6), s.noise(p, 9, 6, .65)
    streak = s.noise(s.scale(p, (3.2, 3.2, .35)), 1.4, 6, .7)
    color = s.mix((fine * .5 + broad * .5).step(.4, .75) * .22, side, tuple(c * .62 for c in side))
    color = s.mix(streak.step(.62, .80) * .30, color, (.30, .19, .10))
    if line is not None:
        color = s.mix(z.step(water + .10, water + .10 + .004) * z.step(water + .24, water + .236), color, line)
    slime = (z + (fine - .5) * .16).step(water + .12, water - .04)
    color = s.mix(slime * .55, color, (.085, .10, .045))
    color = s.mix(z.step(water + .003, water), color, bottom)
    return s.finish(s.principled(base_color=color, roughness=.24 + fine * .22, coat_weight=.35, coat_roughness=.10))


def dinghy(color: Color = (.70, .69, .62), *, inside: Color = (.42, .52, .46)) -> Boat:
    """Clinker rowing boat, 3.6 m, with thwarts, oars and a coil of rope."""
    root = empty("Dinghy")
    rows, rail = _lines(3.6, 1.42, .16, .34, .56, full=1.9, stations=36)
    part = Part("Dinghy", root)
    shell = hull_paint("Dinghy sides", color, (.10, .14, .13), None, .0)
    # Lapped strakes: each plank stands proud of the next one below it.
    lap = np.abs(np.linspace(-1, 1, rows.shape[1])) * 7 % 1
    out = rows * (1, 1, 1) + np.stack((0 * rows[..., 0], np.sign(rows[..., 1]) * .011 * (1 - lap), 0 * rows[..., 0]), 2)
    part.grid(shell, out, flip=True, caps=(True, False))
    trim = lacquer("Dinghy inside paint", inside, .5)
    part.grid(trim, rows * (.985, .965, 1) + (0, 0, .018))
    wood = varnished_wood("Dinghy spruce", (.44, .25, .10), (.17, .07, .025), grain=(1.6, 22., 22.), gloss=.25)
    for sign in (-1, 1):
        part.tube(wood, rail * (1, sign, 1) + (0, 0, .006), .022, 8, flat=.7)
    for x, z in ((-1.35, .20), (-.35, .19), (.62, .23)):
        k = int(np.argmin(np.abs(rail[:, 0] - x)))
        part.block(wood, (.24, rail[k, 1] * 1.80, .022), Matrix.Translation((x, 0, z)), .005)
    for sign in (-1, 1):
        blade = Matrix.Translation((-.42, sign * .24, .245)) @ Matrix.Rotation(sign * .05, 4, "Z")
        part.tube(wood, [blade @ Vector((x, 0, 0)) for x in (-1.15, 1.0)], .021, 8)
        part.block(wood, (.52, .125, .012), blade @ Matrix.Translation((1.22, 0, 0)), .005)
    turns = np.linspace(0, 9 * tau, 220)
    part.tube(cloth("Mooring rope", (.50, .42, .29), thread=.006),
              np.stack((1.02 + (.05 + .004 * turns) * np.cos(turns), (.05 + .004 * turns) * np.sin(turns), .10 + .0008 * turns), 1), .008, 6)
    part.finish(35)
    return Boat(root, 3.6, 1.42, .16)


def launch(color: Color = (.72, .72, .68), stripe: Color = (.02, .12, .22)) -> Boat:
    """Open motor launch, 6.8 m, with a varnished foredeck, windscreen and outboard engine."""
    root = empty("Motor launch")
    rows, rail = _lines(6.8, 2.30, .34, .62, .98, full=1.45, transom=.90)
    part = Part("Motor launch", root)
    part.grid(hull_paint("Launch gelcoat", color, (.03, .05, .09), stripe, .02), rows, flip=True, caps=(True, False))
    white = lacquer("Launch moulding", (.70, .69, .64), .3)
    part.grid(white, rows * (.985, .93, .96) + (0, 0, .05))
    deck = varnished_wood("Launch mahogany", (.40, .15, .05), (.13, .035, .012), grain=(1.2, 26., 26.), gloss=.08)
    front = rail[:, 0] > .85
    bow = rail[front]
    camber = np.linspace(-1, 1, 15)
    part.grid(deck, np.stack([np.stack((np.full(15, p[0]), p[1] * camber, p[2] + .015 + .07 * (1 - camber**2) * p[1]), 1) for p in bow]))
    floor = rail[rail[:, 0] < 1.0]
    part.grid(deck, np.stack([np.stack((np.full(9, p[0]), p[1] * .78 * np.linspace(-1, 1, 9), np.full(9, .16)), 1) for p in floor]))
    rubbing = rubber("Launch fender rail", (.05, .05, .055))
    for sign in (-1, 1):
        part.tube(rubbing, rail * (1, sign, 1), .032, 8)
    vinyl = lacquer("Launch seat vinyl", (.62, .57, .46), .5)
    for x, y, w in ((.15, .48, .52), (.15, -.48, .52), (-2.35, 0, 1.55)):
        part.block(vinyl, (.50, w, .13), Matrix.Translation((x, y, .50)), .035, 4)
        part.block(vinyl, (.11, w, .46), Matrix.Translation((x - .26, y, .72)) @ Matrix.Rotation(-.14, 4, "Y"), .035, 4)
        part.block(white, (.42, w * .9, .30), Matrix.Translation((x, y, .30)), .02)
    part.block(white, (.34, 1.62, .42), Matrix.Translation((.98, 0, .66)), .06, 4)
    pane = glass("Launch windscreen", (.70, .80, .82), dust=.05)
    steel = aluminium("Launch bright work", polish=.9)
    arc = np.array([(1.02 + .30 * cos(a), .80 * sin(a), .90) for a in np.linspace(-1.35, 1.35, 21)])
    top = arc * (1, .93, 1) + (-.17, 0, .34)
    part.grid(pane, np.stack((arc, top)))
    part.tube(steel, top, .010, 8)
    part.tube(steel, [(.72, .48 + .17 * cos(a), .84 + .17 * sin(a)) for a in np.linspace(0, tau, 25)], .012, 8)
    for sign in (-1, 1):
        part.tube(steel, [(2.9, sign * .34, 1.0), (2.65, sign * .52, 1.24), (1.7, sign * .84, 1.12), (1.5, sign * .90, .86)], .013, 8, smooth=5)
        part.block(steel, (.16, .03, .03), Matrix.Translation((-3.1, sign * .92, .70)), .008)
    cowl = lacquer("Outboard cowl", (.035, .038, .042), .22)
    part.block(cowl, (.42, .32, .44), Matrix.Translation((-3.62, 0, .92)), .09, 5)
    part.block(cowl, (.20, .16, .90), Matrix.Translation((-3.60, 0, .28)), .05, 4)
    part.finish(35)
    return Boat(root, 6.8, 2.30, .34)


def ferry(color: Color = (.70, .70, .66), band: Color = (.02, .10, .20)) -> Boat:
    """Island ferry, 34 m: raked hull, saloon with windows, open upper deck, wheelhouse and funnel."""
    root = empty("Island ferry")
    rows, rail = _lines(34., 7.6, 1.5, 2.1, 3.5, full=1.9, transom=.92, stations=60, ribs=31)
    hull = Part("Ferry hull", root)
    hull.grid(hull_paint("Ferry hull paint", band, (.22, .045, .030), (.66, .66, .62), .15), rows, flip=True, caps=(True, False))
    white = hull_paint("Ferry upper works", color, color, None, -9.)
    green = lacquer("Ferry deck paint", (.085, .16, .12), .7)
    dark = lacquer("Ferry window glass", (.020, .030, .036), .07)
    steel, buff = lacquer("Ferry rails", (.72, .71, .66), .35), lacquer("Ferry funnel", (.55, .17, .06), .35)
    hull.grid(green, np.stack([np.stack((np.full(11, p[0]), p[1] * np.linspace(-1, 1, 11), np.full(11, p[2] - .55)), 1) for p in rail]))
    for sign in (-1, 1):
        hull.tube(white, rail * (1, sign, 1), .07, 8)
    hull.finish(35)
    part = Part("Ferry upper works", root)
    level = 1.55
    blocks = ((-13.2, 7.4, 3.02, level, 2.45), (-3.6, 7.8, 2.70, level + 2.55, .10), (2.6, 7.0, 2.10, level + 2.6, 2.25))
    for x0, x1, half, z, tall in blocks:
        part.block(white, (x1 - x0, 2 * half, tall), Matrix.Translation(((x0 + x1) / 2, 0, z + tall / 2)), .09 if tall > 1 else .03, 3)
    part.block(white, (21.4, 6.5, .12), Matrix.Translation((-2.8, 0, level + 2.50)), .04)
    part.block(green, (20.9, 6.2, .02), Matrix.Translation((-2.8, 0, level + 2.575)), .005)
    for sign in (-1, 1):
        for x in np.arange(-12.2, 6.8, 1.52):
            part.block(dark, (1.08, .04, .86), Matrix.Translation((x, sign * 3.02, level + 1.42)), .015)
            part.block(steel, (1.18, .03, .96), Matrix.Translation((x, sign * 3.008, level + 1.42)), .02)
        for x in (3.5, 4.9, 6.2):
            part.block(dark, (1.05, .04, .80), Matrix.Translation((x, sign * 2.10, level + 4.10)), .015)
        for height in (.42, .76, 1.08):
            part.tube(steel, [(-13.3, sign * 3.12, level + 2.58 + height), (2.4, sign * 3.12, level + 2.58 + height)], .022, 6)
        for x in np.arange(-13.3, 2.6, 1.3):
            part.tube(steel, [(x, sign * 3.12, level + 2.58), (x, sign * 3.12, level + 3.68)], .024, 6)
    for y in (-1.35, 0, 1.35):
        part.block(dark, (.04, 1.15, .85), Matrix.Translation((7.01, y, level + 4.12)), .015)
    part.block(white, (5.2, 4.9, .10), Matrix.Translation((4.9, 0, level + 4.92)), .04)
    # Awning over the benches of the open deck.
    canvas = cloth("Ferry awning", (.62, .58, .47), thread=.004)
    wave = np.linspace(-1, 1, 15)
    part.grid(canvas, np.stack([np.stack((np.full(15, x), 2.95 * wave, level + 4.95 - .22 * wave**2 - .06 * abs(sin(x * 1.21))), 1)
                                for x in np.linspace(-12.6, 1.4, 45)]))
    for x in np.arange(-12.4, 1.5, 2.6):
        for sign in (-1, 1):
            part.tube(steel, [(x, sign * 2.85, level + 2.58), (x, sign * 2.85, level + 4.74)], .035, 8)
    slats = lacquer("Ferry bench", (.30, .15, .06), .5)
    for x, y in itertools.product(np.arange(-11.4, .6, 1.5), (-1.5, 1.5)):
        part.block(slats, (.45, 2.1, .06), Matrix.Translation((x, y, level + 3.02)), .01)
    part.lathe(buff, ((0, .62), (1.9, .56), (1.92, .50)), 32, Matrix.Translation((3.2, 0, level + 4.9)) @ Matrix.Rotation(-pi / 2 - .12, 4, "Y"))
    part.tube(steel, [(5.9, 0, level + 4.9), (5.6, 0, level + 8.2)], (.07, .035), 10)
    part.tube(steel, [(5.72, -.9, level + 7.0), (5.72, .9, level + 7.0)], .025, 6)
    ring = lacquer("Lifebuoy", (.62, .10, .035), .5)
    for x, sign in itertools.product((-9.5, -4., .8), (-1, 1)):
        part.tube(ring, [(x + .36 * cos(a), sign * 3.17, level + 3.15 + .36 * sin(a)) for a in np.linspace(0, tau, 24, endpoint=False)], .055, 8, closed=True)
    part.finish(35)
    return Boat(root, 34., 7.6, 1.5)
