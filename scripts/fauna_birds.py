"""Birds with jointed wings, overlapping flight feathers and a flexed upstroke."""

from collections.abc import Callable
from dataclasses import dataclass
from math import cos, pi, sin, tau
from typing import Any

import bpy
import numpy as np
from fauna_core import (
    Array,
    Bone,
    Skin,
    Strands,
    Vanes,
    attribute,
    blend,
    build,
    bump,
    calc,
    comb,
    empty,
    eye,
    fur_shader,
    grain,
    join,
    limb,
    node,
    pivot,
    ramp,
    reshape,
    scatter,
    sheet,
    show,
    smooth,
    spline,
    stretch,
    surface,
    sweep,
    unit,
    vec,
    wire,
)
from mathutils import Matrix, Vector

Paint = Callable[[Array, Array, Array], Array]


@dataclass(frozen=True)
class Plan:
    """Measurements of one species. Rows are (x, y, z, half width, height above, depth below)."""

    body: tuple[tuple[float, ...], ...]
    withers: tuple[float, float, float]
    skull: tuple[float, float, float]
    eye: tuple[float, float, float, float]
    iris: tuple[float, float, float]
    pupil: float
    bill: tuple[tuple[float, ...], ...]
    lower: tuple[tuple[float, ...], ...]
    shoulder: tuple[float, float, float]
    bones: tuple[float, float, float]
    thickness: float
    primaries: tuple[float, ...]
    primary_width: float
    secondaries: int
    secondary: tuple[float, float]
    tertial: tuple[float, float]
    covert: float
    tail: tuple[float, float, float, float]
    plumage: tuple[float, float, int]
    skin: Paint
    remex: Paint
    cover: Paint
    rectrix: Paint
    leg: tuple[float, float, float]
    webbed: bool
    stand: float


def rgb(color: Any, like: Array) -> Array:
    return np.broadcast_to(np.asarray(color, float), (*like.shape, 3)).copy()


def lay(base: Array, color: Any, mask: Array) -> Array:
    return base+(np.asarray(color)-base)*np.clip(mask, 0, 1)[..., None]


SNOW, PEARL, SOOT = (.74, .74, .715), (.215, .245, .285), (.020, .019, .020)


def gull_skin(x: Array, y: Array, z: Array) -> Array:
    mantle = smooth(.075, .050, x)*smooth(-.215, -.175, x)*smooth(.012, .026, z+.10*np.abs(y))
    return lay(rgb(SNOW, x), PEARL, mantle)


def gull_remex(k: Array, u: Array, v: Array) -> Array:
    """Color by feather number: 1 to 10 are primaries from the wrist out, 0 and below secondaries and tertials."""
    color = lay(rgb(PEARL, u), (.36, .39, .43), np.where(v < 0, .55, 0))
    dark_from = np.interp(k, (4.5, 5, 6, 7, 8, 9, 10), (1.2, .86, .76, .66, .54, .42, .33))
    inner = np.where(v < 0, .10*(10-np.clip(k, 5, 10))/5+.10, 0)
    color = lay(color, SOOT, smooth(dark_from+inner-.03, dark_from+inner+.03, u))
    mirror = np.where(k == 10, 1., np.where(k == 9, .8, 0.))*smooth(.74, .77, u)*smooth(.885, .86, u)
    white = smooth(np.where(k < 1, .84, .945), np.where(k < 1, .875, .965), u)
    return lay(color, SNOW, np.maximum(mirror, white))


def gull_cover(row: Array, u: Array, v: Array) -> Array:
    """Row 0 is the greater coverts, 1 onward the rows in front, -1 the underwing."""
    edge = smooth(.80, .98, u)*.22
    return np.where((row < 0)[..., None], rgb(SNOW, u), lay(rgb(PEARL, u), SNOW, edge))


GULL = Plan(
    body=((-.262, 0, .012, .005, .004, .004), (-.235, 0, .012, .020, .012, .012), (-.195, 0, .009, .032, .022, .022),
          (-.14, 0, .004, .045, .036, .037), (-.075, 0, .000, .055, .048, .050), (-.01, 0, .002, .058, .051, .055),
          (.045, 0, .007, .052, .047, .051), (.090, 0, .015, .042, .040, .042), (.125, 0, .022, .035, .035, .035),
          (.160, 0, .029, .0325, .034, .031), (.185, 0, .031, .029, .031, .026), (.205, 0, .029, .021, .023, .019),
          (.222, 0, .025, .011, .012, .011), (.229, 0, .024, .004, .004, .004)),
    withers=(.075, 0, .012), skull=(.145, 0, .024),
    eye=(.187, .0232, .0385, .0070), iris=(.55, .47, .17), pupil=.50,
    bill=((.208, 0, .027, .0085, .0100, .0010), (.228, 0, .027, .0070, .0085, .0010), (.250, 0, .026, .0052, .0075, .0010),
          (.265, 0, .0245, .0042, .0068, .0015), (.274, 0, .0215, .0028, .0050, .0030), (.278, 0, .0165, .0008, .0012, .0022)),
    lower=((.206, 0, .0255, .0080, .0005, .0085), (.228, 0, .0250, .0062, .0005, .0075), (.248, 0, .0245, .0046, .0005, .0080),
           (.257, 0, .0240, .0036, .0005, .0078), (.267, 0, .0235, .0022, .0004, .0040), (.272, 0, .0230, .0006, .0003, .0010)),
    shoulder=(.050, .040, .030), bones=(.118, .150, .108), thickness=.017,
    primaries=(.160, .170, .186, .209, .226, .245, .264, .282, .296, .300), primary_width=.031,
    secondaries=18, secondary=(.142, .040), tertial=(.150, .050), covert=.066, tail=(-.215, .012, .172, .042),
    plumage=(.006, .016, 42000), skin=gull_skin, remex=gull_remex, cover=gull_cover,
    rectrix=lambda k, u, v: rgb(SNOW, u), leg=(.62, .33, .29), webbed=True, stand=.165)


OLIVE, STRAW, SMOKE = (.105, .118, .040), (.66, .50, .070), (.045, .043, .036)


def finch_skin(x: Array, y: Array, z: Array) -> Array:
    back = smooth(.0, .006, z-.0015+.12*np.abs(y))
    crown = smooth(.040, .046, x)*smooth(.0165, .0195, z)
    return lay(lay(rgb(STRAW, x), OLIVE, back), SMOKE, crown)


def finch_remex(k: Array, u: Array, v: Array) -> Array:
    return lay(rgb(SMOKE, u), (.24, .22, .08), smooth(.55, .85, v)*smooth(1., .8, u))


def finch_cover(row: Array, u: Array, v: Array) -> Array:
    bars = lay(rgb(OLIVE, u), (.40, .38, .20), smooth(.80, .94, u)*np.isin(row, (0, 1))*.6)
    return np.where((row < 0)[..., None], rgb((.55, .50, .30), u), bars)


FINCH = Plan(
    body=((-.050, 0, .000, .001, .001, .001), (-.044, 0, .000, .0055, .004, .004), (-.030, 0, -.001, .0115, .009, .010),
          (-.010, 0, -.002, .0165, .0145, .0165), (.010, 0, .000, .0165, .0150, .0175), (.025, 0, .005, .0140, .0130, .0150),
          (.036, 0, .010, .0122, .0125, .0125), (.046, 0, .0125, .0112, .0115, .0105), (.055, 0, .0115, .0075, .0075, .0070),
          (.060, 0, .0105, .0030, .0030, .0030)),
    withers=(.020, 0, .004), skull=(.034, 0, .010),
    eye=(.0475, .0088, .0145, .0026), iris=(.045, .022, .010), pupil=.5,
    bill=((.054, 0, .0115, .0036, .0034, .0004), (.061, 0, .0113, .0024, .0026, .0004), (.0675, 0, .0104, .0004, .0005, .0003)),
    lower=((.054, 0, .0110, .0033, .0003, .0028), (.061, 0, .0108, .0020, .0003, .0020), (.0665, 0, .0102, .0004, .0002, .0003)),
    shoulder=(.013, .0105, .007), bones=(.017, .021, .016), thickness=.0035,
    primaries=(.039, .040, .0415, .043, .0445, .046, .047, .0475, .046, .043), primary_width=.0085,
    secondaries=9, secondary=(.036, .011), tertial=(.030, .012), covert=.017, tail=(-.041, .0005, .052, .011),
    plumage=(.0040, .0085, 16000), skin=finch_skin, remex=finch_remex, cover=finch_cover,
    rectrix=lambda k, u, v: finch_remex(k, u, v), leg=(.085, .060, .052), webbed=False, stand=.034)


def feather_shader(name: str) -> bpy.types.Material:
    """Vane with barbs, a pale shaft and light passing through it."""
    mat, tree, shader = surface(name, Roughness=.62, Sheen_Weight=.25, Sheen_Roughness=.5, Specular_IOR_Level=.35)
    uv = node(tree, "TexCoord").outputs["UV"]
    parts = node(tree, "SeparateXYZ", {0: uv})
    across = calc(tree, "ABSOLUTE", parts.outputs[1])
    slant = calc(tree, "SUBTRACT", parts.outputs[0], calc(tree, "MULTIPLY", across, 1.3))
    barbs = grain(tree, node(tree, "CombineXYZ", {0: calc(tree, "MULTIPLY", slant, 900.), 1: calc(tree, "MULTIPLY", parts.outputs[1], 70.)}), 1., 2.)
    shaft = ramp(tree, calc(tree, "MULTIPLY", across, 1000.), ((.35, (1, 1, 1)), (.85, (0, 0, 0))))
    tint = attribute(tree, "tint")
    tone = blend(tree, .28, tint, barbs, "OVERLAY")
    # The lower side of a flight feather is paler and glossier than the upper.
    behind = node(tree, "NewGeometry").outputs["Backfacing"]
    pale = blend(tree, .32, tone, (.62, .63, .62))
    tone = blend(tree, behind, tone, pale)
    tone = blend(tree, calc(tree, "MULTIPLY", shaft, .35), tone, (.42, .38, .32))
    wire(tree, tone, shader, "Base Color")
    bump(tree, shader, calc(tree, "ADD", barbs, calc(tree, "MULTIPLY", shaft, 1.5)), .0004, .7)
    through = node(tree, "BsdfTranslucent", {"Color": tone})
    mixed = node(tree, "MixShader", {0: .22, 1: shader.outputs[0], 2: through.outputs[0]})
    output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    tree.links.new(mixed.outputs[0], output.inputs["Surface"])
    return mat


def horn(name: str, color: tuple[float, float, float], spot: tuple[float, float, float] | None = None,
         at: tuple[float, float] = (0, 1)) -> bpy.types.Material:
    mat, tree, shader = surface(name, Roughness=.34, Coat_Weight=.25, Coat_Roughness=.2, Subsurface_Weight=.12)
    shader.inputs["Subsurface Radius"].default_value = (.004, .002, .001)
    rest = attribute(tree, "rest", "Vector")
    veins = grain(tree, stretch(tree, rest, (60, 500, 500)), 1., 5.)
    tone = blend(tree, .35, color, veins, "OVERLAY")
    if spot is not None:
        x = node(tree, "SeparateXYZ", {0: rest}).outputs[0]
        middle, half = (at[0]+at[1])/2, (at[1]-at[0])/2
        near = calc(tree, "DIVIDE", calc(tree, "ABSOLUTE", calc(tree, "SUBTRACT", x, middle)), half)
        tone = blend(tree, ramp(tree, near, ((.55, (1, 1, 1)), (1., (0, 0, 0)))), tone, spot)
    wire(tree, tone, shader, "Base Color")
    bump(tree, shader, veins, .0003, .5)
    return mat


KNOTS = (0., .30, .65, 1.)


class Wing:
    """One wing: humerus, ulna and hand, with every feather placed from their angles."""

    def __init__(self, plan: Plan, side: int, parent: bpy.types.Object, vane: bpy.types.Material, down: bpy.types.Material):
        self.plan, self.side = plan, side
        count = plan.secondaries
        fingers = np.arange(1, 11)
        numbers = np.concatenate((fingers, -np.arange(count), np.full(4, -99)))
        self.span = np.concatenate((.65+.35*(fingers-.5)/10, .65-.35*(np.arange(count)+.5)/count, .30-.05*np.arange(1, 5)))
        grow = np.linspace(1., 1.03, count)
        length = np.concatenate((plan.primaries, plan.secondary[0]*grow, plan.tertial[0]*np.linspace(1, .95, 4)))
        width = np.concatenate((np.full(10, plan.primary_width)*np.linspace(1.12, .92, 10), np.full(count, plan.secondary[1]),
                                np.full(4, plan.tertial[1])))
        tip = np.concatenate((np.linspace(.62, .30, 10), np.full(count, .80), np.full(4, .66)))
        lead = np.concatenate((np.linspace(.40, .27, 10), np.full(count, .40), np.full(4, .5)))
        self.remiges = Vanes("Flight feathers", length, width, vane, tip=tip, lead=lead, hand=side, parent=parent, seed=3,
                             tint=lambda u, v: plan.remex(np.broadcast_to(numbers[:, None, None], u.shape), u, v))
        self.outer = np.clip((self.span-.65)/.35, 0, 1)

        spans, fronts, sizes, rows, below = [], [], [], [], []
        size = plan.covert
        # Shares of the way from the bones to the leading edge, feather length and count of each row.
        table = [(0, .02, 1., 30), (1, .20, .72, 34), (2, .36, .50, 36), (3, .50, .42, 40), (4, .63, .36, 42),
                 (5, .75, .31, 44), (6, .86, .26, 46), (7, .95, .20, 48)]
        for under in (False, True):
            for row, front, share, many in table[::2] if under else table:
                spans.append(np.linspace(.04, .985, many)+.004*(row % 2))
                fronts.append(np.full(many, front))
                sizes.append(np.full(many, size*share*(1.08 if under else 1.)))
                rows.append(np.full(many, -1 if under else row))
                below.append(np.full(many, under))
        self.cover_span, self.front = np.concatenate(spans), np.concatenate(fronts)
        self.cover_length, self.below = np.concatenate(sizes), np.concatenate(below)
        row = np.concatenate(rows)
        # Coverts over the hand follow the narrower primaries.
        slim = 1-.35*np.clip((self.cover_span-.65)/.35, 0, 1)
        breadth = np.maximum(self.cover_length*.52, plan.covert*.24)*slim
        tone = np.broadcast_to(row[:, None, None], (len(row), Vanes.ROWS, Vanes.COLUMNS))
        self.coverts = Vanes("Wing coverts", self.cover_length, breadth, vane, tip=.55, hand=side, parent=parent, seed=9,
                             tint=lambda u, v: plan.cover(tone, u, v))
        self.stations, self.ring = np.linspace(0, 1, 26), 16
        angle = np.arange(self.ring)*tau/self.ring
        self.chord = .36+.66*np.cos(angle)
        self.lift = np.where(np.sin(angle) > 0, 1., .45)*np.sin(angle)
        base = sheet(np.zeros((len(self.stations), self.ring+1, 3)))
        base.faces = [tuple(i-self.ring if i % (self.ring+1) == self.ring else i for i in f) for f in base.faces]
        tint = np.where(np.broadcast_to(np.append(self.lift, 0)[None, :, None] > 0, (26, self.ring+1, 3)),
                        plan.cover(np.full((26, self.ring+1), 2), np.zeros((26, self.ring+1)), np.zeros((26, self.ring+1))),
                        plan.cover(np.full((26, self.ring+1), -1), np.zeros((26, self.ring+1)), np.zeros((26, self.ring+1))))
        self.arm = build("Wing arm", base, [down], parent=parent, tint=tint, rest=False)

    def pose(self, *, flap: float, tip_flap: float, spread: float, twist: float = 0., tip_twist: float = 0.,
             load: float = 0., sweep: float = 0.) -> None:
        """Angles in radians. Spread is 1 for a full wing and 0 for a folded one; load bends the tips up."""
        plan = self.plan
        inner = np.radians(np.interp(spread, (0, 1), (-80, -20)))+sweep*.3
        fore = np.radians(np.interp(spread, (0, 1), (74, 13)))+sweep*.3
        hand = np.radians(np.interp(spread, (0, .55, 1), (-93, -52, -16)))+sweep
        phi_knots = (flap, flap, flap+(tip_flap-flap)*.55, tip_flap)

        def frame(s: Array) -> tuple[Array, Array, Array]:
            phi = np.interp(s, (0, .30, .68, .92), phi_knots)
            theta = np.interp(s, (0, .55, 1), (twist, twist*.6+tip_twist*.4, tip_twist))
            zero = np.zeros_like(phi)
            out = np.stack((zero, np.cos(phi), np.sin(phi)), 1)
            up = np.stack((zero, -np.sin(phi), np.cos(phi)), 1)
            ahead = np.broadcast_to(np.array([1., 0, 0]), out.shape)
            c, k = np.cos(theta)[:, None], np.sin(theta)[:, None]
            return out, ahead*c+up*k, up*c-ahead*k

        middles = np.array([.15, .48, .85])
        out, ahead, _ = frame(middles)
        joints = [np.asarray(plan.shoulder, float)]
        for k, angle in enumerate((inner, fore, hand)):
            joints.append(joints[-1]+plan.bones[k]*(out[k]*np.cos(angle)+ahead[k]*np.sin(angle)))
        chain = np.array(joints)
        scale = plan.bones[1]

        def bone(s: Array) -> Array:
            # Muscle and skin round off the elbow and wrist.
            near = [np.stack([np.interp(np.clip(s+d, 0, 1), KNOTS, chain[:, k]) for k in range(3)], 1) for d in (-.09, -.045, 0, .045, .09)]
            blunt = np.interp(s, (0, .1, .75, 1), (0, 1, 1, 0))[:, None]
            return near[2]+(np.mean(near, 0)-near[2])*blunt

        def edge(s: Array) -> Array:
            """Leading edge: the skin fold from shoulder to wrist, then the hand."""
            front = np.array([chain[0]+np.array([.24, -.05, 0])*scale, chain[2]+ahead[2]*.055*scale, chain[3]+ahead[2]*.025*scale])
            line = np.stack([np.interp(s, (0, .65, 1), front[:, k]) for k in range(3)], 1)
            hollow = np.sin(np.clip(s/.65, 0, 1)*pi)[:, None]*.05*scale
            return line-hollow*np.array([1., 0, 0])

        folded = 1-smooth(0., .75, spread)
        rear = np.radians(-91)
        angles = np.array([np.radians(-101), np.radians(-93), np.radians(-85), np.radians(-81), hand-.05])
        angles[:4] += (rear-angles[:4])*folded+sweep*np.array([0, 0, .3, .5])*(1-folded)

        def heading(s: Array) -> Array:
            return np.interp(s, (0, .30, .63, .68, .98), angles)

        def thick(s: Array) -> Array:
            return plan.thickness*np.interp(s, (0, .30, .65, .8, 1), (1.1, .95, .55, .32, .16))

        def mirror(vectors: Array) -> Array:
            return vectors*np.array([1, self.side, 1])

        def rise(front: Array) -> Array:
            return np.sqrt(np.clip(1-((front-.36)/.68)**2, 0, 1))

        s = self.span
        out, ahead, up = frame(s)
        turn = heading(s)[:, None]
        along = out*np.cos(turn)+ahead*np.sin(turn)
        # Tips lag behind the hand and part slightly while the wing is lightly loaded.
        supple = .35+.65*self.outer**1.5
        self.remiges.place(mirror(bone(s)-along*.010*scale), mirror(along-up*.035), mirror(up),
                           bend=load*supple*.16-.02, roll=.085+.30*max(0., -load)*self.outer, camber=.10)

        s = self.cover_span
        out, ahead, up = frame(s)
        turn = heading(s)[:, None]
        along = out*np.cos(turn)+ahead*np.sin(turn)
        roots = bone(s)
        roots = roots+(edge(s)-roots)*self.front[:, None]
        height = thick(s)*rise(self.front)
        sign = np.where(self.below, -1., 1.)
        level = np.where(self.below, -.45*height-.0006, height+.0006)
        # Each covert starts on the arm and ends lying on the feathers behind it.
        rest_level = np.where(self.below, -.0012, .0014)*plan.thickness/.017
        reach = .30+.70*self.front
        fall = (level-rest_level*(1+2*self.front))*(1-reach*.75)/self.cover_length
        roots = roots+up*level[:, None]
        self.coverts.place(mirror(roots), mirror(along-up*fall[:, None]), mirror(up*sign[:, None]),
                           bend=-.02, roll=.05*sign, camber=.12)

        s = self.stations
        out, ahead, up = frame(s)
        roots, front = bone(s), edge(s)
        chord = front-roots
        rings = (roots[:, None]+chord[:, None]*self.chord[None, :, None]
                 + up[:, None]*(thick(s)[:, None]*self.lift[None])[..., None])
        rings = np.concatenate((rings, rings[:, :1]), 1)
        reshape(self.arm, mirror(rings.reshape(-1, 3)))


class Bird:
    """A bird posed in flight with fly or standing with perch. Move and turn its root to place it."""

    def __init__(self, plan: Plan, name: str):
        self.plan = plan
        self.root = empty(name)
        vane = feather_shader(f"{name} vanes")
        down_mat, tree, shader = surface(f"{name} down", Roughness=.85, Sheen_Weight=.4)
        wire(tree, attribute(tree, "tint"), shader, "Base Color")
        trunk = sweep(plan.body, 60, 40)
        size = abs(plan.body[0][0])/.262
        x, y, z = trunk.points.T
        bones = {"body": Bone(plan.body[2][:3], plan.withers, .050*size), "neck": Bone(plan.withers, plan.skull, .034*size),
                 "head": Bone(plan.skull, plan.bill[0][:3], .030*size)}
        self.skin = Skin("Bird body", trunk, bones, [down_mat], parent=self.root, tint=plan.skin(x, y, z), sharpness=6)
        self.head = empty("Bird head", self.root)

        short, long, many = plan.plumage
        roots = scatter(self.skin, many, 17)
        px, py, pz = roots.points.T
        near = smooth(plan.withers[0], plan.eye[0], px)
        length = (long+(short-long)*near)*(.75+.5*roots.chance[:, 5])
        bill = plan.bill[0][0]
        length *= .25+.75*smooth(bill+.012*size, bill-.030*size, px)
        # Keep the plumage clear of the eyes.
        ex, ey, ez, er = plan.eye
        clear = np.sqrt((px-ex)**2+(np.abs(py)-ey)**2+(pz-ez)**2)
        length *= .12+.88*smooth(er*1.1, er*2.6, clear)
        flow = np.tile([-1., 0., 0.], (many, 1))
        strands = comb(roots, flow, length, lift=.10, stray=.10, curl=.9, clump=.18, clumps=many//10, points=4)
        coat = Strands("Body plumage", strands, .00042*size*(1.2 if size < .5 else 1), fur_shader(f"{name} barbs", base=.80, tip=1.08, rough=.55),
                       weights=roots.weights, tint=plan.skin(px, py, pz)*(1+.10*(roots.chance[:, 4:5]-.5)), taper=.35, parent=self.root)
        self.skin.coats.append(coat)

        self._mantle(vane)
        self.wings = [Wing(plan, side, self.root, vane, down_mat) for side in (-1, 1)]
        self._tail(vane)
        self._face(name)
        self._legs(name)
        self.fly(0.)

    def _mantle(self, vane: bpy.types.Material) -> None:
        """Scapulars cover the joint between the wings and the back."""
        plan = self.plan
        size = abs(plan.body[0][0])/.262
        rng = np.random.default_rng(12)
        spots = [(x, a) for i, x in enumerate(np.linspace(.062, -.150, 17)) for a in np.radians(np.linspace(-80, 80, 15)+(i % 2)*6)]
        x, angle = np.array(spots).T
        x, angle = x+rng.normal(0, .0045, len(x)), angle+rng.normal(0, .045, len(x))
        x = x*size
        rows = spline(plan.body, len(x), at=x)
        face = unit(np.stack((np.full(len(x), .10), np.sin(angle)/rows[:, 3], np.cos(angle)/rows[:, 4]), 1)*size)
        roots = np.stack((x, rows[:, 3]*np.sin(angle), rows[:, 2]+rows[:, 4]*np.cos(angle)), 1)+face*.0012*size
        length = np.interp(np.arange(len(x)), (0, len(x)), (.026, .064))*size*rng.uniform(.9, 1.12, len(x))
        along = np.stack((np.full(len(x), -1.), .10*np.sin(angle), np.full(len(x), -.02)), 1)
        along = along-face*np.sum(along*face, 1, keepdims=True)+face*.05
        tone = np.broadcast_to(plan.cover(np.full(1, 2), np.zeros(1), np.zeros(1)), (len(x), 3))
        # The hindmost scapulars form a white crescent on the gull and match the back on other birds.
        rear = plan.skin(np.full(1, -.24*size), np.zeros(1), np.full(1, .05*size))
        tone = tone+(rear-tone)*smooth(-.128, -.150, x/size)[:, None]

        def paint(u: Array, v: Array) -> Array:
            base = np.broadcast_to(tone[:, None, None], (*u.shape, 3)).copy()
            return lay(base, tuple(np.minimum(tone.mean(0)*1.6, .8)), smooth(.86, .99, u)*.16)

        Vanes("Scapulars", length, length*.60, vane, tip=.5, tint=paint, parent=self.root, seed=21).place(roots, along, face, bend=-.05, camber=.10)

    def _tail(self, vane: bpy.types.Material) -> None:
        plan = self.plan
        x, z, length, width = plan.tail
        self.fan = np.linspace(-1, 1, 12)
        k = np.arange(12)
        self.tail = Vanes("Tail feathers", length*(1-.05*np.abs(self.fan)), np.full(12, width), vane, tip=.80, parent=self.root, seed=5,
                          tint=lambda u, v: plan.rectrix(np.broadcast_to(k[:, None, None], u.shape), u, v))
        rows = np.repeat((0., 1.), 9)
        self.cover_fan, self.cover_side = np.tile(np.linspace(-1, 1, 9), 2), np.where(rows > 0, 1., -1.)
        tone = plan.skin(np.full(1, x+.01), np.zeros(1), np.full(1, z))[0]
        pale = plan.skin(np.full(1, x+.01), np.zeros(1), np.full(1, z-.03))[0]
        self.tail_cover = Vanes("Tail coverts", np.full(18, length*.48), np.full(18, width*.95), vane, tip=.5, parent=self.root, seed=6,
                                tint=lambda u, v: np.where((rows > 0)[:, None, None, None], tone, pale)*np.ones((*u.shape, 1)))

    def steer(self, fan: float, pitch: float = 0., twist: float = 0.) -> None:
        """Fan the tail from 0 closed to 1 spread. Positive pitch raises it."""
        x, z, length, width = self.plan.tail
        turn = Matrix.Rotation(twist, 3, "X") @ Matrix.Rotation(-pitch, 3, "Y")
        basis = np.array(turn).T
        for vanes, across, side, back in ((self.tail, self.fan, np.ones(12), 0.), (self.tail_cover, self.cover_fan, self.cover_side, .10)):
            angle = across*(.05+.36*fan)
            along = np.stack((-np.cos(angle), np.sin(angle), np.zeros_like(angle)), 1)
            layer = width*(.05-.045*np.abs(across))+np.where(back > 0, side*width*.09, 0)
            local = np.stack((np.full_like(angle, back*length), across*width*.32, layer), 1)
            face = np.stack((np.zeros_like(angle), across*.22, side), 1)
            vanes.place(local @ basis+np.array([x, 0, z]), (along-np.stack((0*angle, 0*angle, side*.05*(back > 0)), 1)) @ basis,
                        face @ basis, bend=0., camber=.12)

    def _face(self, name: str) -> None:
        plan = self.plan
        size = abs(plan.body[0][0])/.262
        ex, ey, ez, er = plan.eye
        gull = plan.webbed
        beak = horn(f"{name} bill", (.66, .40, .045) if gull else (.075, .062, .055))
        under = horn(f"{name} lower bill", (.66, .40, .045) if gull else (.13, .10, .08), (.62, .045, .020) if gull else None, (.247, .259))
        self.beak = empty("Jaw", self.head)
        hinge = plan.lower[0]
        build("Upper bill", sweep(plan.bill, 26, 20), [beak], parent=self.head)
        build("Lower bill", sweep(plan.lower, 22, 18), [under], parent=self.beak)
        self.hinge = hinge[:3]
        dark, _, _ = surface(f"{name} mouth", Base_Color=(.30, .055, .035), Roughness=.35)
        build("Tongue", sweep([(hinge[0], 0, hinge[2]+.0004, .004*size, .0006*size, .001*size), (plan.lower[-2][0], 0, plan.lower[-2][2], .0012*size, .0005*size, .0006*size)], 8, 10),
              [dark], parent=self.beak)
        slot, _, _ = surface(f"{name} nostril", Base_Color=(.03, .02, .012), Roughness=.6)
        lid = horn(f"{name} eye ring", (.62, .24, .035) if gull else (.35, .33, .22))
        for side in (-1, 1):
            eye(f"{name} eye", (ex, side*(ey-er*.18), ez), er, side, iris=plan.iris, pupil=plan.pupil, tilt=(.28, .08), parent=self.head)
            nose = (plan.bill[1][0]+plan.bill[2][0])/2
            w = plan.bill[1][3]*.80
            build("Nostril", limb([(nose+.004*size, side*w*.94, plan.bill[1][2]+.0030*size), (nose-.004*size, side*w*1.02, plan.bill[1][2]+.0036*size)],
                                  [.0009*size, .0013*size], count=6, sides=8), [slot], parent=self.head)
            loop = [(ex+er*1.02*cos(a), side*(ey+er*.42-abs(cos(a))*er*.10), ez+er*.90*sin(a)) for a in np.linspace(0, tau, 33)]
            build("Eye ring", limb(loop, [er*.13]*33, count=64, sides=8, up=(0, side, 0)), [lid], parent=self.head)

    def _legs(self, name: str) -> None:
        plan = self.plan
        size = abs(plan.body[0][0])/.262
        mat, tree, shader = surface(f"{name} legs", Roughness=.52, Subsurface_Weight=.15, Coat_Weight=.1)
        rest = attribute(tree, "rest", "Vector")
        scutes = node(tree, "TexVoronoi", {"Vector": stretch(tree, rest, (90, 130, 260)), "Scale": 1/size**.5}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
        lines = ramp(tree, scutes, ((0., (.45, .45, .45)), (.10, (1, 1, 1))))
        wire(tree, blend(tree, 1., plan.leg, lines, "MULTIPLY"), shader, "Base Color")
        bump(tree, shader, lines, .0006*size)
        self.standing, self.tucked = empty("Standing legs", self.root), empty("Tucked legs", self.root)
        shank, toe = (.0036, .0026) if plan.webbed else (.0030, .0023)
        # Hip, ankle and foot in units of the standing height.
        for stand, group in ((True, self.standing), (False, self.tucked)):
            for side in (-1, 1):
                if stand:
                    hip, ankle, foot = (-.030, side*.026, -.040), (-.052, side*.027, -.088), (-.018, side*.030, -(plan.stand/size)+.005)
                    ahead, down = Vector((1, side*.10, 0)), Vector((0, 0, -1))
                else:
                    hip, ankle, foot = (-.080, side*.020, -.030), (-.115, side*.017, -.033), (-.185, side*.014, -.018)
                    ahead, down = Vector((-1, 0, .10)).normalized(), Vector((.15, 0, -1)).normalized()
                joints = [Vector(p)*size for p in (hip, ankle, foot)]
                parts = [limb([joints[0], joints[1]], [.012*size, .0052*size], count=10), limb([joints[1], joints[2]], [.0046*size, shank*size], count=16)]
                aside: Any = ahead.cross(down)*side
                tips = []
                reach = .052*size
                for angle, share in ((-.42, .92), (0., 1.05), (.44, .84)):
                    ray = vec(ahead*cos(angle)+aside*sin(angle)).normalized()
                    if not stand:
                        ray = vec(ahead*cos(angle*.35)+aside*sin(angle*.35)).normalized()
                    knuckle = joints[2]+ray*reach*share*.5+(-down)*.0025*size
                    end = joints[2]+ray*reach*share
                    parts.append(limb([joints[2], knuckle, end], [shank*size, toe*size, toe*.75*size], count=12, sides=10, up=(0, 0, 1)))
                    parts.append(limb([end, end+ray*.0045*size, end+ray*.0075*size+down*.0022*size], [toe*.55*size, toe*.38*size, .0002*size], count=8, sides=8, up=(0, 0, 1)))
                    tips.append(end)
                back = joints[2]-ahead*(.014 if plan.webbed else .034)*size
                parts.append(limb([joints[2]-down*.004*size, back], [toe*size, toe*.6*size], count=8, sides=8, up=(0, 0, 1)))
                if plan.webbed:
                    for first, second in ((0, 1), (1, 2)):
                        grid = np.empty((7, 7, 3))
                        for i, a in enumerate(np.linspace(.05, 1, 7)):
                            for j, b in enumerate(np.linspace(0, 1, 7)):
                                pull = 1-.16*sin(pi*b)*a
                                grid[i, j] = vec(joints[2]+((tips[first]-joints[2])*(1-b)+(tips[second]-joints[2])*b)*a*pull)[:]
                        parts.append(sheet(grid))
                build("Leg and foot", join(parts), [mat], parent=group)

    def _pose_head(self, look: tuple[float, float], call: float, tilt: float = 0., stretch_neck: float = 0.) -> None:
        plan = self.plan
        neck = pivot(plan.withers, yaw=look[0]*.35, pitch=-.55*stretch_neck+look[1]*.25)
        head = neck @ pivot(plan.skull, yaw=look[0]*.65, pitch=.55*stretch_neck+look[1]*.75, roll=tilt)
        self.skin.pose({"body": Matrix.Identity(4), "neck": neck, "head": head})
        self.head.matrix_basis = head
        self.beak.matrix_basis = pivot(self.hinge, pitch=.42*call)

    def fly(self, phase: float, *, effort: float = 1., glide: float = 0., look: tuple[float, float] = (0., 0.), tail: float = .25,
            bank: float = 0., call: float = 0.) -> float:
        """Beat the wings. Phase counts wingbeats and starts at the top of the downstroke.

        The wing flexes through the upstroke, the wrist lags the shoulder, and glide holds the wing out.
        Returns the height in metres that the body gains over the beat, for the caller to add to its path.
        """
        show(self.standing, False)
        show(self.tucked, True)
        cycle = phase % 1.
        # The downstroke takes 55 percent of the beat.
        warped = cycle/.55*.5 if cycle < .55 else .5+(cycle-.55)/.45*.5
        angle, lag = tau*warped, tau*warped-.85
        beat = effort*(1-glide)
        rising = smooth(.50, .66, warped)*smooth(1.02, .86, warped)
        falling = sin(pi*min(1., warped*2))**.8 if warped < .5 else 0.
        for wing in self.wings:
            tilt = bank*wing.side
            wing.pose(flap=.16+.02*glide+.50*beat*cos(angle)+tilt*.10, tip_flap=-.10+.10*beat+.74*beat*cos(lag)+tilt*.16,
                      spread=1-.46*rising*beat-.05*glide-.10*abs(bank)*(tilt < 0),
                      twist=.05+.07*rising*beat, tip_twist=.02-.24*falling*beat+.42*rising*beat,
                      load=beat*(1.05*falling-.75*rising)+.30*glide, sweep=.16*sin(angle)*beat)
        heave = -cos(angle+.5)*beat
        self._pose_head((look[0], look[1]-.05*heave), call)
        self.steer(tail+.12*rising*beat, .03+.05*heave, bank*.35)
        return .022*heave*abs(self.plan.body[0][0])/.262

    def perch(self, *, look: tuple[float, float] = (0., 0.), tilt: float = 0., call: float = 0., alert: float = .5,
              wings: float = 0., tail: float = 0.) -> None:
        """Stand with folded wings. The root sits plan.stand above the ground. Wings lifts them for a stretch."""
        show(self.standing, True)
        show(self.tucked, False)
        for wing in self.wings:
            wing.pose(flap=-.95+1.6*wings, tip_flap=-1.12+1.9*wings, spread=.02+.9*wings, twist=.03, tip_twist=.0, load=.05*wings)
        self._pose_head(look, call, tilt, stretch_neck=alert)
        self.steer(.02+.5*wings, .06*tail)


def gull() -> Bird:
    """Adult herring gull, 0.62 m long with a 1.35 m span."""
    return Bird(GULL, "Herring gull")


def songbird() -> Bird:
    """Olive and yellow songbird, 0.13 m long."""
    return Bird(FINCH, "Songbird")
