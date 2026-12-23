"""Rats and a dairy cow with fused anatomy, fur, planted feet and jointed legs."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from math import cos, floor, pi, sin
from typing import Any

import bpy
import numpy as np
from fauna_core import (
    Array,
    Bone,
    Roots,
    Shape,
    Skin,
    Strands,
    attribute,
    ball,
    blend,
    build,
    bump,
    calc,
    carry,
    comb,
    empty,
    eye,
    fur_shader,
    fuse,
    globe,
    grain,
    join,
    limb,
    node,
    pivot,
    ramp,
    reach,
    reshape,
    scatter,
    sheet,
    shifted,
    smooth,
    spline,
    stretch,
    surface,
    sweep,
    thicken,
    unit,
    vec,
    wire,
)
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

Path = Callable[[float], tuple[Vector, float]]
Ground = Callable[[float, float], float]


def level(_x: float, _y: float) -> float:
    return 0.


@dataclass(frozen=True)
class Gait:
    """Stride in metres, share of the stride on the ground, and the phase of each leg."""

    stride: float
    duty: float
    phases: dict[str, float]
    lift: float
    bounce: float
    flex: float


@dataclass(frozen=True)
class Leg:
    """Rest joints from the girdle down: root, middle, end and toe. Pole is the way the middle joint points."""

    name: str
    girdle: str
    joints: tuple[tuple[float, float, float], ...]
    radii: tuple[float, float, float]
    pole: float

    def bones(self) -> dict[str, Bone]:
        return {f"{self.name} {k}": Bone(self.joints[k], self.joints[k+1], self.radii[k]) for k in range(3)}

    def solve(self, girdle: Matrix, toe: Vector, tip: float) -> dict[str, Matrix]:
        """Reach a toe position in the animal's frame. Tip raises the heel in radians."""
        root, middle, end, rest_toe = (Vector(p) for p in self.joints)
        start = girdle @ root
        foot = Matrix.Rotation(tip, 3, "Y") @ (end-rest_toe)
        pole = girdle.to_3x3() @ Vector((self.pole, .12*np.sign(root.y), 0))
        knee, ankle = reach(start, toe+foot, (middle-root).length, (end-middle).length, pole)
        first = carry(root, middle, start, knee, girdle)
        second = carry(middle, end, knee, ankle, first)
        third = carry(end, rest_toe, ankle, ankle-foot, Matrix.Identity(4))
        return {f"{self.name} 0": first, f"{self.name} 1": second, f"{self.name} 2": third}


@dataclass
class Step:
    toe: Any
    tip: float
    planted: bool


def footfall(leg: Leg, gait: Gait, path: Path, travel: float, ground: Ground) -> Step:
    """Hold each foot still in the world while it bears weight, then swing it to the next print."""
    toe = leg.joints[3]
    phase = gait.phases[leg.name]
    count = travel/gait.stride+phase
    index = floor(count)
    part = count-index

    def print_at(step: int) -> Vector:
        at, heading = path((step-phase+gait.duty/2)*gait.stride)
        spot = at+Matrix.Rotation(heading, 3, "Z") @ Vector((toe[0], toe[1], 0))
        spot.z = ground(spot.x, spot.y)+toe[2]
        return spot

    first = print_at(index)
    if part < gait.duty:
        roll = part/gait.duty
        return Step(first, .55*smooth(.5, 1., roll)-.10*smooth(.25, 0., roll), True)
    swing = (part-gait.duty)/(1-gait.duty)
    second = print_at(index+1)
    ease = smooth(-.05, 1.05, swing)
    spot = first.lerp(second, ease)
    rise = sin(pi*min(1., swing*1.02))
    spot.z = first.z+(second.z-first.z)*smooth(0., .6, swing)+rise*(gait.lift+abs(second.z-first.z)*.35)
    return Step(spot, .55*(1-smooth(0., .35, swing))+.45*rise-.10*smooth(.6, 1., swing), False)


# Rats


TROT = Gait(.145, .44, {"left fore": 0., "right hind": .02, "right fore": .5, "left hind": .52}, .012, .0022, .05)
GALLOP = Gait(.240, .30, {"left hind": 0., "right hind": .11, "left fore": .47, "right fore": .60}, .016, .0055, .30)
COATS = {"brown": ((.150, .100, .062), (.40, .34, .27)), "grey": ((.105, .092, .082), (.40, .38, .35)),
         "sable": ((.052, .042, .036), (.19, .165, .145)), "russet": ((.205, .118, .060), (.46, .38, .28))}


def rat_legs() -> tuple[Leg, ...]:
    legs = []
    for name, side in (("left", 1), ("right", -1)):
        legs.append(Leg(f"{name} hind", "hips", ((-.064, side*.019, .055), (-.037, side*.029, .036), (-.077, side*.028, .018),
                                                (-.047, side*.029, .0045)), (.013, .0075, .0048), 1.))
        legs.append(Leg(f"{name} fore", "chest", ((.049, side*.015, .049), (.031, side*.021, .030), (.047, side*.019, .012),
                                                 (.057, side*.019, .0035)), (.0095, .0060, .0042), -1.))
    return tuple(legs)


class Rat:
    """A brown rat, 0.24 m from nose to rump at scale 1, that runs with planted feet or sits up to sniff."""

    TRUNK = ((-.121, 0, .047, .004, .004, .004), (-.112, 0, .050, .016, .014, .015), (-.090, 0, .054, .028, .026, .028),
             (-.058, 0, .058, .0335, .034, .034), (-.020, 0, .061, .0325, .034, .033), (.018, 0, .060, .0285, .029, .030),
             (.050, 0, .060, .0245, .0245, .026), (.074, 0, .064, .0205, .0205, .021), (.092, 0, .067, .0190, .0195, .0185),
             (.108, 0, .0665, .0180, .0180, .0165), (.122, 0, .062, .0140, .0145, .0135), (.134, 0, .057, .0098, .0105, .0100),
             (.142, 0, .0545, .0066, .0070, .0065), (.1465, 0, .053, .0030, .0030, .0030))
    HIPS, WAIST, WITHERS, POLL = (-.064, 0, .055), (-.022, 0, .062), (.062, 0, .063), (.090, 0, .067)

    def __init__(self, coat: str = "brown", seed: int = 1, hairs: int = 42000):
        self.root = empty("Rat")
        self.legs = rat_legs()
        rng = np.random.default_rng(seed)
        self.seed = seed
        back, belly = (np.asarray(c)*rng.uniform(.88, 1.12) for c in COATS[coat])
        parts = [sweep(self.TRUNK, 44, 28)]
        for leg in self.legs:
            root, middle, end, toe = leg.joints
            side = np.sign(root[1])
            if leg.girdle == "hips":
                parts += [ball((-.051, side*.0185, .044), (.029, .0145, .025), turn=Matrix.Rotation(-.35, 4, "Y")),
                          limb([root, middle, end], [.0150, .0115, .0050]), limb([end, toe], [.0050, .0040], flat=1.1, count=8)]
            else:
                parts += [ball((.044, side*.0135, .046), (.017, .0105, .020)),
                          limb([root, middle, end], [.0100, .0076, .0042]), limb([end, toe], [.0042, .0036], flat=1.15, count=8)]
        shape = fuse(parts, .0016, 5)
        bones = {"hips": Bone((-.110, 0, .050), (-.050, 0, .060), .031), "waist": Bone((-.050, 0, .060), (.005, 0, .062), .031),
                 "chest": Bone((.005, 0, .062), self.WITHERS, .027), "neck": Bone(self.WITHERS, self.POLL, .020),
                 "head": Bone(self.POLL, (.146, 0, .053), .017)}
        for leg in self.legs:
            bones |= leg.bones()
        under, tree, shader = surface("Rat skin under the coat", Roughness=.75)
        wire(tree, attribute(tree, "tint"), shader, "Base Color")
        self.skin = Skin("Rat body", shape, bones, [under], parent=self.root, tint=self._coat(shape.points, back, belly)*.80)
        self._fur(hairs, back, belly, rng)
        self.head = empty("Rat head", self.root)
        self._face(rng)
        self._paws()
        self.tail_rest = np.linspace(0, 1, 34)
        self.tail = build("Rat tail", self._tail_shape(np.stack((self.tail_rest, 0*self.tail_rest, 0*self.tail_rest), 1)),
                          [self._scaly()], parent=self.root)
        self.stand()

    @staticmethod
    def _coat(points: Array, back: Array, belly: Array) -> Array:
        x, y, z = points.T
        ground = np.interp(x, (-.12, -.05, .03, .09, .145), (.034, .036, .038, .056, .051))
        mix = smooth(-.008, .010, z-ground)
        saddle = 1-.30*smooth(.012, .0, np.abs(y))*smooth(.075, .090, z)
        return belly+(back*saddle[:, None]-belly)*mix[:, None]

    def _fur(self, hairs: int, back: Array, belly: Array, rng: np.random.Generator) -> None:
        material = bpy.data.materials.get("Rat fur") or fur_shader("Rat fur", base=.42, tip=1.45, rough=.42)

        def bare(points: Array) -> Array:
            """Leave the feet and the tip of the nose almost naked."""
            return (.06+smooth(.007, .020, points[:, 2]))*(.15+smooth(.1465, .1410, points[:, 0]))*(1+3.2*smooth(.080, .125, points[:, 0]))

        roots = scatter(self.skin, hairs, self.seed+40, bare)
        x, y, z = roots.points.T
        legs = roots.weights[:, 5:].sum(1)
        length = np.interp(x, (-.12, -.06, .03, .075, .10, .125, .142), (.013, .0145, .012, .0095, .0068, .0040, .0018))
        length = (length*(1-legs)+.0050*legs)*(.72+.5*roots.chance[:, 4])
        # Longer guard hairs stand out along the back.
        guard = (roots.chance[:, 5] > .90)*(z > .06)*(x < .08)
        length = length*(1+.55*guard)
        for side in (-1, 1):
            clear = np.linalg.norm(roots.points-np.array([.1175, side*.0125, .0725]), axis=1)
            length *= .10+.90*smooth(.0040, .0085, clear)
        flow = np.stack((-np.ones(hairs), .10*np.sign(y), np.where(x > .09, .10, -.38)), 1)
        flow = flow*(1-legs)[:, None]+np.array([-.45, 0, -1.])*legs[:, None]
        strands = comb(roots, flow, length, lift=.42, stray=.20, curl=.75, clump=.55, clumps=hairs//16)
        tint = self._coat(roots.points, back, belly)*rng.normal(1, .16, (hairs, 1)).clip(.55, 1.5)
        tint = np.where(guard[:, None], tint*.45, tint)
        coat = Strands("Rat coat", strands, np.where(guard, .000085, .000115), material, weights=roots.weights, tint=tint, taper=.12, parent=self.root)
        self.skin.coats.append(coat)

    @staticmethod
    def _flesh(name: str, color: tuple[float, float, float], thin: float = 0.) -> bpy.types.Material:
        found = bpy.data.materials.get(name)
        if found is not None:
            return found
        mat, tree, shader = surface(name, Roughness=.48, Subsurface_Weight=.35, Coat_Weight=.08)
        shader.inputs["Subsurface Radius"].default_value = (.0024, .0009, .0006)
        rest = attribute(tree, "rest", "Vector")
        mottled = grain(tree, rest, 260., 5.)
        tone = blend(tree, .5, color, mottled, "OVERLAY")
        wire(tree, tone, shader, "Base Color")
        bump(tree, shader, grain(tree, rest, 1500., 3.), .0002, .6)
        if thin:
            glow = node(tree, "BsdfTranslucent", {"Color": (.62, .20, .13)})
            mixed = node(tree, "MixShader", {0: thin, 1: shader.outputs[0], 2: glow.outputs[0]})
            output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
            tree.links.new(mixed.outputs[0], output.inputs["Surface"])
        return mat

    @staticmethod
    def _scaly() -> bpy.types.Material:
        found = bpy.data.materials.get("Ringed rat tail")
        if found is not None:
            return found
        mat, tree, shader = surface("Ringed rat tail", Roughness=.55, Subsurface_Weight=.2)
        shader.inputs["Subsurface Radius"].default_value = (.002, .0009, .0006)
        parts = node(tree, "SeparateXYZ", {0: node(tree, "TexCoord").outputs["UV"]})
        rings = calc(tree, "ABSOLUTE", calc(tree, "SINE", calc(tree, "MULTIPLY", parts.outputs[0], 480.)))
        lines = ramp(tree, rings, ((.0, (.42, .42, .42)), (.45, (1, 1, 1))))
        shade = ramp(tree, parts.outputs[0], ((0., (.30, .20, .165)), (1., (.44, .27, .22))))
        wire(tree, blend(tree, .75, shade, lines, "MULTIPLY"), shader, "Base Color")
        bump(tree, shader, rings, .00035)
        return mat

    def _face(self, rng: np.random.Generator) -> None:
        ear_skin = self._flesh("Rat ear skin", (.40, .235, .195), .30)
        pink = self._flesh("Rat nose skin", (.50, .23, .19))
        self.ears, self.pads = [], []
        for side in (-1, 1):
            eye("Rat eye", (.1175, side*.0118, .0725), .0038, side, iris=(.012, .006, .005), pupil=.8, tilt=(.45, .25), parent=self.head)
            hinge = empty("Rat ear", self.head, (.0965, side*.0120, .0790))
            grid = np.empty((13, 11, 3))
            for i, u in enumerate(np.linspace(0, 1, 13)):
                wide = .0098*(sin(pi*min(1., .16+.80*u))**.60)
                for j, v in enumerate(np.linspace(-1, 1, 11)):
                    cup = .0048*(1-v*v)*(1-.35*u)
                    grid[i, j] = (-cup+.0012-.004*u, side*(.0085*u+.0008), .0185*u-.0025*v*v*u)
                    grid[i, j] += np.array([.55*side, .75*side*side, 0])*np.array([wide*v*side, wide*v*side*.9, 0])
            ear = build("Rat ear", sheet(grid), [ear_skin], parent=hinge)
            thicken(ear, .0005, 1)
            self.ears.append((side, hinge))
        nose = ball((.1462, 0, .0535), (.0027, .0036, .0027))
        build("Rat nose", nose, [pink], parent=self.head)
        dark, _, _ = surface("Rat nostril", Base_Color=(.02, .008, .006), Roughness=.6)
        teeth, _, _ = surface("Rat incisors", Base_Color=(.62, .40, .13), Roughness=.3, Coat_Weight=.3)
        for side in (-1, 1):
            build("Nostril", ball((.1478, side*.0018, .0532), (.0009, .0007, .0010)), [dark], parent=self.head)
            build("Incisor", limb([(.1400, side*.0009, .0490), (.1408, side*.0009, .0455)], [.0009, .0007], count=6, sides=8), [teeth], parent=self.head)
            pad = empty("Whisker pad", self.head, (.1360, side*.0072, .0540))
            count = 22
            row, column = np.arange(count) % 5, np.arange(count)//5
            start = np.stack((-.0022*column+rng.normal(0, .0003, count), side*(.0010+.0010*column), .0042-.0021*row), 1)
            reach_ = rng.uniform(.8, 1.1, count)*(.020+.0075*column)
            aim = unit(np.stack((.15-.28*column+rng.normal(0, .08, count), side*np.ones(count), .42-.24*row+rng.normal(0, .07, count)), 1))
            u = np.linspace(0, 1, 8)[None, :, None]
            curve = start[:, None]+aim[:, None]*(reach_[:, None, None]*u)+np.array([-.35, 0, -.30])*(reach_[:, None, None]*u*u)
            whisker = bpy.data.materials.get("Rat whiskers") or fur_shader("Rat whiskers", base=.9, tip=1., rough=.25)
            tone = np.where(rng.random((count, 1)) < .45, np.array([[.04, .035, .03]]), np.array([[.72, .68, .60]]))
            Strands("Rat whiskers", curve, .00016, whisker, tint=tone, taper=.10, parent=pad)
            self.pads.append((side, pad))

    def _paws(self) -> None:
        pink = self._flesh("Rat paw skin", (.52, .29, .235))
        claw, _, _ = surface("Rat claws", Base_Color=(.36, .27, .20), Roughness=.35)
        self.paws = {}
        for leg in self.legs:
            hind = leg.girdle == "hips"
            size, toes = (1., (-.42, -.20, 0., .20, .48)) if hind else (.72, (-.50, -.16, .16, .50))
            parts = [ball((-.002*size, 0, -.0005), (.0065*size, .0048*size, .0032*size), sides=14, rings=8)]
            claws = []
            for k, angle in enumerate(toes):
                long = size*(.0125 if 0 < k < len(toes)-1 else .0090)
                ray = Vector((cos(angle), sin(angle), 0))
                base, knuckle = ray*.0035*size, ray*long*.62+Vector((0, 0, .0016*size))
                tip = ray*long+Vector((0, 0, -.0016*size))
                parts.append(limb([base, knuckle, tip], [.0017*size, .0014*size, .0011*size], count=9, sides=9, up=(0, 0, 1)))
                claws.append(limb([tip, tip+ray*.0016*size+Vector((0, 0, .0002)), tip+ray*.0034*size-Vector((0, 0, .0010*size))],
                                  [.00075*size, .00055*size, .0001*size], count=7, sides=7, up=(0, 0, 1)))
            holder = empty("Rat paw", self.root)
            build("Rat paw", join(parts), [pink], parent=holder)
            build("Rat claws", join(claws), [claw], parent=holder)
            self.paws[leg.name] = holder

    @staticmethod
    def _tail_shape(path: Array) -> Shape:
        share = np.linspace(0, 1, len(path))
        width = .0052*(1-share)**.75+.0008
        return sweep(np.column_stack((path, width, width, width)), len(path), 12)

    def _apply(self, matrices: dict[str, Matrix], steps: dict[str, Step], tail: Array, whisk: float, ears: tuple[float, float]) -> None:
        for leg in self.legs:
            step = steps[leg.name]
            matrices |= leg.solve(matrices[leg.girdle], step.toe, step.tip)
            end = matrices[f"{leg.name} 2"] @ Vector(leg.joints[3])
            flat = -.15 if step.planted else min(1.1, step.tip*1.1+.25)
            self.paws[leg.name].matrix_basis = shifted(end) @ Matrix.Rotation(flat, 4, "Y")
        self.skin.pose(matrices)
        self.head.matrix_basis = matrices["head"]
        reshape(self.tail, self._tail_shape(tail).points)
        for side, pad in self.pads:
            pad.rotation_euler.z = side*(.12+.34*whisk)
        for (side, ear), turn in zip(self.ears, ears, strict=True):
            ear.rotation_euler = (0, -.12-.25*turn, side*.55*turn)

    def _tail_line(self, hips: Matrix, sway: Callable[[Array], Array], raise_: float, floor_: float = .006) -> Array:
        """Hang the tail from the rump, trail it just above the ground and swing it sideways."""
        u = self.tail_rest
        base = np.array(hips @ Vector((-.108, 0, .051)))
        ahead = np.array(hips.to_3x3() @ Vector((-1, 0, -.12)))
        length = .205
        line = base+ahead*(length*u)[:, None]*np.array([1., 1., 0.])
        fall = base[2]+ahead[2]*length*u*(1-u)
        line[:, 2] = floor_+.004+(fall-floor_-.004)*np.exp(-5.2*u)+raise_*u**1.6
        line[:, 1] += sway(u)
        return line

    def run(self, path: Path, travel: float, *, gallop: float = 0., ground: Ground = level, look: tuple[float, float] = (0., 0.),
            clock: float = 0.) -> None:
        """Run along path(distance) -> (position, heading). The feet stay put while they bear weight.

        Gallop above one half switches from a diagonal trot to a bounding gallop. Clock in seconds drives the whiskers.
        """
        scale = self.root.scale.x
        style = GALLOP if gallop > .5 else TROT

        def small(distance: float) -> tuple[Vector, float]:
            at, heading = path(distance*scale)
            return at/scale, heading

        def floor_at(x: float, y: float) -> float:
            return ground(x*scale, y*scale)/scale

        distance = travel/scale
        at, heading = small(distance)
        ahead = Vector((cos(heading), sin(heading), 0))
        # The body averages the ground under each girdle, so steps tilt it before the feet arrive.
        spots = np.linspace(-.05, .05, 7)
        front = float(np.mean([floor_at(*(at+ahead*(.05+d)).xy) for d in spots]))
        rear = float(np.mean([floor_at(*(at+ahead*(-.06+d)).xy) for d in spots]))
        base = Vector((at.x, at.y, (front+rear)/2))
        self.root.location = base*scale
        self.root.rotation_euler = (0, 0, heading)
        home = shifted(base) @ Matrix.Rotation(heading, 4, "Z")
        back = home.inverted()
        steps = {}
        for leg in self.legs:
            step = footfall(leg, style, small, distance, floor_at)
            steps[leg.name] = Step(back @ step.toe, step.tip, step.planted)
        beat = 2*pi*distance/style.stride
        slope = np.arctan2(rear-front, .11)
        if gallop > .5:
            # Hind feet land under the chest with the back arched, then the spine extends through the leap.
            arch = cos(beat-.35)
            heave = style.bounce*sin(beat-2.6)
            pitch = .10*sin(beat-.3)
        else:
            arch, pitch = .15*cos(2*beat), .02*sin(2*beat)
            heave = style.bounce*sin(2*beat+.8)
        turn = float(np.clip(small(distance+.08)[1]-heading, -.6, .6))
        whole = pivot((0, 0, .05), pitch=pitch+slope, roll=.03*sin(beat), shift=(0, 0, heave-.002))
        hips = whole @ pivot(self.WAIST, pitch=-style.flex*.65*arch, yaw=.09*sin(beat)-turn*.35)
        chest = whole @ pivot(self.WAIST, pitch=style.flex*.45*arch, yaw=-.05*sin(beat)+turn*.35)
        waist = whole @ pivot(self.WAIST, shift=(0, 0, .010*arch*style.flex/.3))
        steady = -(pitch+slope)*.75-style.flex*.30*arch
        neck = chest @ pivot(self.WITHERS, pitch=steady*.4+look[1]*.4-.05, yaw=look[0]*.4+turn*.4)
        head = neck @ pivot(self.POLL, pitch=steady*.6+look[1]*.6+.06, yaw=look[0]*.6+turn*.3)
        tail = self._tail_line(hips, lambda u: (.016*np.sin(beat-5.*u)+turn*.05)*u**1.2, .022+.006*sin(beat))
        whisk = sin(2*pi*7.3*clock+self.seed)
        matrices = {"hips": hips, "waist": waist, "chest": chest, "neck": neck, "head": head}
        self.ran = dict(matrices), dict(steps), tail
        self._apply(matrices, steps, tail, .3+.5*whisk, (.35, .35))

    def stand(self, *, rear: float = 0., look: tuple[float, float] = (0., 0.), sniff: float = 0., clock: float = 0., crouch: float = 0.,
              ears: tuple[float, float] = (0., 0.), wash: float = 0., settle: float = 1.) -> None:
        """Stand on all fours, or rear up on the haunches with the forepaws hanging. Wash brings the paws to the face.

        Settle below 1 blends from the last run() of the same pose() call, so call that first. The feet hop into
        place one after another.
        """
        breath = .0008*sin(2*pi*1.8*clock+self.seed)
        nod = sniff*(.07*sin(2*pi*3.1*clock)+.04*sin(2*pi*5.3*clock+1))
        shift = (-.012*rear, 0, -.010*rear-.008*crouch+breath)
        hips = pivot(self.HIPS, pitch=-.80*rear, shift=shift)
        waist = hips @ pivot(self.WAIST, pitch=-.12*rear)
        chest = hips @ pivot(self.WAIST, pitch=-.26*rear, shift=(0, 0, breath))
        neck = chest @ pivot(self.WITHERS, pitch=.52*rear+.4*look[1]+.3*nod, yaw=.45*look[0])
        head = neck @ pivot(self.POLL, pitch=.50*rear+.6*look[1]+nod+.05, yaw=.55*look[0])
        steps = {}
        for leg in self.legs:
            toe = Vector(leg.joints[3])
            side = np.sign(toe.y)
            if leg.girdle == "hips":
                steps[leg.name] = Step(toe+Vector((-.010*rear, side*.004*rear, 0)), -.18*rear, True)
                continue
            scrub = wash*.004*sin(2*pi*4.2*clock+side*.6)
            held = chest @ Vector((.080, side*.012, .034+scrub))
            muzzle = head @ Vector((.140+scrub*.6, side*.009, .047+scrub))
            free = held.lerp(muzzle, wash)
            lifted = smooth(.05, .45, rear)
            steps[leg.name] = Step(toe.lerp(free, lifted), .9*lifted*(1-wash)-.4*wash*lifted, lifted < .02)
        slow = 2*pi*.55*clock+self.seed
        tail = self._tail_line(hips, lambda u: (.030*np.sin(slow-2.2*u)+.035*np.sin(self.seed*1.7+1.2))*u**1.3, .004)
        matrices = {"hips": hips, "waist": waist, "chest": chest, "neck": neck, "head": head}
        if settle < 1:
            before, feet, line = self.ran
            matrices = {name: before[name].lerp(matrix, smooth(0, 1, settle)) for name, matrix in matrices.items()}
            tail = line+(tail-line)*smooth(0, 1, settle)
            for k, leg in enumerate(self.legs):
                old, new = feet[leg.name], steps[leg.name]
                part = smooth(.18*k, .18*k+.46, settle)
                toe = old.toe.lerp(new.toe, part)+Vector((0, 0, .006*sin(pi*part)))
                steps[leg.name] = Step(toe, old.tip+(new.tip-old.tip)*part, new.planted)
        self._apply(matrices, steps, tail, .35+.65*sniff*sin(2*pi*7.3*clock), ears)


# Cow


WALK = Gait(1.45, .64, {"left hind": 0., "left fore": .22, "right hind": .5, "right fore": .72}, .10, .018, .0)


def cow_legs() -> tuple[Leg, ...]:
    legs = []
    for name, side in (("left", 1), ("right", -1)):
        legs.append(Leg(f"{name} fore", "body", ((.500, side*.185, .815), (.520, side*.180, .455), (.500, side*.180, .155),
                                                (.545, side*.180, .075)), (.080, .046, .050), 1.))
        legs.append(Leg(f"{name} hind", "body", ((-.780, side*.175, 1.080), (-.640, side*.215, .800), (-.945, side*.205, .510),
                                                (-.900, side*.205, .110)), (.150, .078, .046), 1.))
    return tuple(legs)


PATCHES = ((-.63, .30, 1.30, .33), (-.70, -.32, 1.02, .28), (.04, .34, 1.02, .29), (-.09, -.30, 1.28, .37), (.52, .20, 1.36, .30),
           (.70, -.24, 1.10, .24), (-.94, .10, 1.10, .15), (.36, -.30, .72, .15), (-.48, .25, .62, .11))


def patch_mask(points: Array, soft: float = .012) -> Array:
    """Black areas of the coat, with irregular borders that fade over twice soft metres."""
    x, y, z = points.T
    wobble = (.045*np.sin(9*x+4*z+1.2)*np.cos(7*y-6*z)+.028*np.sin(21*z-13*x+2*y)+.016*np.sin(37*x+29*z)+.008*np.sin(83*x-71*z+61*y))
    mask = np.zeros(len(points))
    for px, py, pz, size in PATCHES:
        distance = np.sqrt((x-px)**2+((y-py)*.55)**2+((z-pz)*.85)**2)
        mask = np.maximum(mask, smooth(soft, -soft, distance-size-wobble))
    head = smooth(1.12, 1.16, x+.10*(z-1.4))
    blaze = smooth(.044, .044+soft, np.abs(y+.008*np.sin(23*z+1))+.016*np.sin(17*z)+.006*np.sin(61*z+40*y)+.05*smooth(1.42, 1.30, z))
    muzzle = smooth(1.52, 1.47, x-.4*(1.35-z))
    return mask*(1-head)+head*blaze*muzzle


def _tufts(points: Array, size: float, seed: int) -> Array:
    """Three random numbers from 0 to 1 per point, shared by all points in a cell about size wide and twice as long."""
    lean = points @ np.array([[.88, .10, .46], [-.13, .99, .04], [-.45, -.09, .89]])
    warp = .35*np.sin(lean[:, [1, 2, 0]]*(2.1/size)+seed)
    cell = np.floor(lean/size*np.array([.5, 1., 1.])+warp).astype(np.int64)
    mixed = (cell*np.array([73856093, 19349663, 83492791])).sum(1)+seed*2654435761
    return np.stack([np.modf(np.abs(np.sin((mixed % 1000003)*k))*43758.5453)[0] for k in (12.9898, 78.233, 37.719)], 1)


class Cow:
    """A Holstein cow, 1.45 m at the withers, posed through its neck, head, jaw, ears, tail and feet."""

    TRUNK = ((-1.165, 0, 1.200, .05, .08, .10), (-1.110, 0, 1.185, .14, .175, .20), (-1.000, 0, 1.145, .215, .235, .28),
             (-.800, 0, 1.105, .265, .285, .345), (-.550, 0, 1.065, .320, .320, .430), (-.200, 0, 1.040, .375, .345, .480),
             (.150, 0, 1.045, .360, .345, .465), (.430, 0, 1.070, .290, .345, .430), (.640, 0, 1.090, .225, .300, .370),
             (.820, 0, 1.080, .150, .230, .300), (.930, 0, 1.060, .060, .110, .150))
    NECK = ((.560, 0, 1.120, .200, .285, .360), (.760, 0, 1.225, .150, .235, .360), (.940, 0, 1.350, .122, .190, .300),
            (1.080, 0, 1.470, .108, .150, .215), (1.170, 0, 1.545, .092, .095, .130))
    # The upper jaw only from the corner of the mouth on; the chin is a part of its own. The profile stays deep to the end.
    SKULL = ((1.135, 0, 1.590, .060, .045, .070), (1.180, 0, 1.570, .100, .066, .110), (1.245, 0, 1.520, .117, .070, .155),
             (1.310, 0, 1.465, .115, .062, .186), (1.385, 0, 1.405, .099, .057, .182), (1.460, 0, 1.342, .090, .056, .160),
             (1.505, 0, 1.305, .094, .058, .118), (1.540, 0, 1.276, .088, .048, .074), (1.560, 0, 1.260, .060, .030, .044))
    # Loose skin from the throat to the brisket: x and z on the underside of the neck and how far the fold hangs from there.
    DEWLAP = ((1.235, 1.330, .012), (1.180, 1.225, .036), (1.110, 1.110, .050), (1.035, 1.005, .066), (.960, .915, .074), (.880, .840, .062), (.790, .785, .024))
    # Middle of the collar inside the neck, the way the neck runs there and the way up across it.
    STRAP = np.array([.925, 0, 1.345]), unit(np.array([.79, 0, .61])), unit(np.array([-.61, 0, .79]))
    WITHERS, POLL = (.700, 0, 1.230), (1.150, 0, 1.560)
    WHITE = np.array([.70, .655, .57])
    LIPS, BROW = (1.545, 0, 1.180), (1.300, 0, 1.530)
    EYE = .030
    # Angle in radians of the upper lid's rim over the middle of the eye, open and shut.
    OPEN = .84, -.44

    def __init__(self, hairs: int = 110000):
        self.root = empty("Holstein cow")
        long_legs = cow_legs()
        self.legs = tuple(replace(leg, joints=tuple((self._snug(p[0]), p[1], p[2]) for p in leg.joints)) for leg in long_legs)
        parts = [sweep(self.TRUNK, 56, 40, power=2.25), sweep(self.NECK, 24, 28), sweep(self.SKULL, 38, 32, power=2.7), self._dewlap(),
                 limb([(-1.05, 0, 1.33), (-.6, 0, 1.375), (0, 0, 1.375), (.45, 0, 1.40), (.72, 0, 1.40)], [.035, .040, .038, .046, .035], up=(0, 0, 1))]
        for leg in long_legs:
            root, middle, end, toe = leg.joints
            side = np.sign(root[1])
            if "hind" in leg.name:
                parts += [ball((-.70, side*.200, 1.310), (.120, .070, .060)), ball((-1.075, side*.095, 1.270), (.075, .050, .050)),
                          ball((-.850, side*.175, 1.000), (.235, .110, .330), turn=Matrix.Rotation(.12, 4, "Y")),
                          limb([root, middle, (-.80, side*.21, .655), end], [.150, .125, .084, .054], flat=.72),
                          limb([(end[0]-.012, end[1], end[2]+.055), end, (-.925, side*.205, .32), (toe[0]-.010, toe[1], .165), toe],
                               [.026, .052, .036, .046, .040], flat=.85, count=24)]
            else:
                parts += [ball((.500, side*.190, 1.090), (.175, .088, .300), turn=Matrix.Rotation(-.22, 4, "Y")),
                          limb([(.545, side*.185, .980), root, (.505, side*.182, .64), middle], [.152, .122, .084, .061], flat=.80),
                          limb([middle, (.505, side*.180, .36), (.498, side*.180, .20), end, toe], [.061, .041, .043, .048, .041], flat=.88, count=26)]
        parts += [ball((-.610, 0, .665), (.210, .165, .135)), ball((.690, 0, .880), (.150, .120, .160))]
        for side in (-1, 1):
            parts += [ball((1.235, side*.103, 1.549), (.054, .030, .036), turn=Matrix.Rotation(.75, 4, "Y")),
                      ball((1.300, side*.078, 1.385), (.090, .036, .092))]
        shape = fuse(parts, .0125, 9)
        shape.points[:] = self._creased(shape.points)
        shape.points[:, 0] = self._snug(shape.points[:, 0])
        bones = {"body": Bone((-.87, 0, 1.06), (.60, 0, 1.08), .36), "neck": Bone(self.WITHERS, (1.09, 0, 1.51), .150),
                 "head": Bone(self.POLL, (1.55, 0, 1.262), .095)}
        for leg in self.legs:
            bones |= leg.bones()
        hide, tree, shader = surface("Cow hide", Roughness=.75, Specular_IOR_Level=.12)
        wire(tree, attribute(tree, "tint"), shader, "Base Color")
        rest = attribute(tree, "rest", "Vector")
        bump(tree, shader, grain(tree, stretch(tree, rest, (60, 200, 200)), 1., 4.), .0015, .5)
        self.bones = bones
        self.skin = Skin("Cow body", shape, bones, [hide], parent=self.root, tint=self._coat(shape.points)*.85, sharpness=6)
        # Everything ahead of a plane from the poll to the throat is skull. Left to the distance alone, the skin around the
        # eyes follows the neck by half and a turn of the head pushes the eyes out of it.
        x, _, z = shape.points.T
        stiff = smooth(-.06, .03, (x-1.15)*.946+(z-1.60)*.325)[:, None]
        self.skin.weights = self.skin.weights*(1-stiff)+stiff*(np.array(self.skin.names) == "head")
        self._fur(hairs)
        self.head = empty("Cow head", self.root)
        self.hide_tree = BVHTree.FromPolygons([tuple(p) for p in shape.points.tolist()], [tuple(f) for f in shape.faces])
        self._face()
        self._feet()
        self._tail()
        self.pose()

    @classmethod
    def _fold(cls) -> tuple[Array, Array]:
        """The dewlap's rows and the way it hangs from each."""
        line = spline(np.array([(x, 0, z, hang) for x, z, hang in cls.DEWLAP]), 60)
        return line, np.cross(unit(np.gradient(line[:, :3], axis=0)), np.array([0, 1., 0]))

    @classmethod
    def _dewlap(cls) -> Shape:
        """A thin fold rooted inside the neck."""
        line, out = cls._fold()
        rows = np.column_stack((line[:, :3]+out*(line[:, 3:]-.075)/2, np.full(60, .020), *[(line[:, 3]+.075)/2]*2))
        return sweep(rows, 60, 20)

    @classmethod
    def _creased(cls, points: Array) -> Array:
        """Sway the free edge of the dewlap from side to side, so that it falls in soft creases."""
        line, out = cls._fold()
        near = np.linalg.norm(points[:, None, [0, 2]]-line[None, :, [0, 2]], axis=2).argmin(1)
        hang = np.sum((points-line[near, :3])*out[near], axis=1)
        x = points[:, 0]
        share = smooth(-.055, .045, hang)*smooth(.090, .050, np.abs(points[:, 1]))*smooth(.78, .88, x)*smooth(1.12, 1.04, x)
        moved = points.copy()
        moved[:, 1] += .013*np.sin(44*x+9*points[:, 2])*share
        return moved

    @staticmethod
    def _snug(x: Any) -> Any:
        """Shorten the hindquarters to the 1.15 length to height ratio of a dairy cow."""
        return np.where(np.asarray(x) < 0, np.asarray(x)*.87, x)+0.

    @staticmethod
    def _spectacle(points: Array) -> Array:
        """Share of the thin, brownish hair around each eye, which sets the dark eye off from a black face."""
        apart = (points*[1, 0, 1]+[0, 1, 0]*np.abs(points)-[1.248, .128, 1.522])/[1.25, 1., 1.]
        return smooth(.060, .040, np.linalg.norm(apart, axis=1))

    @staticmethod
    def _coat(points: Array, dark: Array | None = None) -> Array:
        x, y, z = points.T
        dark = (patch_mask(points, .022) if dark is None else dark)[:, None]
        white, black, pink = Cow.WHITE, np.array([.0125, .0115, .0115]), np.array([.50, .30, .235])
        color = white+(black-white)*dark
        color = color+(np.array([.072, .057, .047])-color)*dark*Cow._spectacle(points)[:, None]
        # Lower legs carry dust, and the udder is bare skin.
        dusty = smooth(.42, .05, z)[:, None]*.35
        color = color+(np.array([.30, .22, .14])-color)*dusty
        udder = (smooth(.24, .16, np.sqrt((x+.53)**2+y**2+((z-.62)*1.25)**2))*smooth(.68, .62, z))[:, None]
        return color+(pink-color)*udder

    def _fur(self, hairs: int) -> None:
        def cover(points: Array) -> Array:
            x, _, z = points.T
            nose = smooth(1.572, 1.556, x-.45*(1.27-z))
            return (.04+nose)*(1+2.2*smooth(.95, 1.15, x))*(1-.5*self._spectacle(points))

        rng = np.random.default_rng(6)
        roots = scatter(self.skin, hairs, 5, cover)
        x, y, z = roots.points.T
        head = smooth(1.05, 1.2, x)
        legs = roots.weights[:, 3:].sum(1)
        length = (.023*(1-head)+.011*head)*(1-.35*legs)*(.7+.6*roots.chance[:, 4])
        poll = smooth(.085, .03, np.sqrt((x-1.165)**2+y**2+(z-1.625)**2))
        length = length*(1+2.6*poll)
        for side in (-1, 1):
            clear = np.linalg.norm(roots.points-np.array([1.248, side*.128, 1.522]), axis=1)
            length *= .15+.85*smooth(.024, .044, clear)
        # The strap presses the hair flat.
        middle, ahead, _ = self.STRAP
        length *= 1-.6*smooth(.048, .032, np.abs((roots.points-middle) @ ahead))*smooth(.62, .70, x)
        # The coat turns in slow whorls over the shoulder, ribs and flank.
        flow = np.stack((-np.ones(hairs), .05*np.sign(y), -.60+.75*np.sin(4.6*x+2.1*z+.6)*np.cos(3.7*z-1.2*x)), 1)
        flow = flow*(1-legs)[:, None]+np.array([-.15, 0, -1.])*legs[:, None]
        face = np.array([.62, 0, -.50])+np.stack((0*x, .5*np.sign(y)*(np.abs(y) > .04), 0*x), 1)
        flow = flow*(1-head)[:, None]+face*head[:, None]
        strands = comb(roots, flow, length, lift=.20, stray=.14, curl=.85, clump=.50, clumps=hairs//16, points=4)
        # Hairs take their colour from a place beside their root, in tufts and singly, so black and white grow into each other.
        tuft, lone = _tufts(roots.points, .024, 3), rng.normal(size=(hairs, 2))
        away = unit(flow)*(.013*(2*tuft[:, :1]-1)+.0065*lone[:, :1])+np.array([.3, 0, 1.])*(.007*(2*tuft[:, 1:2]-1)+.004*lone[:, 1:])
        dark = patch_mask(roots.points+away*(1-.5*head[:, None]), .004)
        tint = self._coat(roots.points, dark)*(1+.24*(roots.chance[:, 5:6]-.5))
        # Tufts catch the light differently, which shows the lie of the hair from afar. Black hair varies most.
        tint = tint*(1+(.10+.55*dark[:, None])*(2*_tufts(roots.points, .034, 8)[:, :1]-1))
        self.skin.coats.append(Strands("Cow coat", strands, .00062, fur_shader("Cow hair", base=.80, tip=1.10, rough=.36, ior=1.36),
                                       weights=roots.weights, tint=tint, taper=.25, parent=self.root))

    def _face(self) -> None:
        wet, tree, shader = surface("Wet cow muzzle", Roughness=.33, Coat_Weight=.6, Coat_Roughness=.12, Subsurface_Weight=.2)
        shader.inputs["Subsurface Radius"].default_value = (.010, .004, .003)
        rest = attribute(tree, "rest", "Vector")
        cells = node(tree, "TexVoronoi", {"Vector": rest, "Scale": 210.}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
        spots = grain(tree, rest, 24., 4.)
        wire(tree, ramp(tree, spots, ((.40, (.40, .215, .185)), (.56, (.12, .072, .068)), (.70, (.055, .038, .038)))), shader, "Base Color")
        bump(tree, shader, ramp(tree, cells, ((0., (0, 0, 0)), (.16, (1, 1, 1)))), .0009)
        dark, _, _ = surface("Cow nostril", Base_Color=(.018, .009, .008), Roughness=.45)
        horn, horn_tree, horn_shader = surface("Cow horn", Roughness=.40, Subsurface_Weight=.1)
        run = node(horn_tree, "SeparateXYZ", {0: node(horn_tree, "TexCoord").outputs["UV"]}).outputs[0]
        wire(horn_tree, ramp(horn_tree, run, ((0., (.40, .33, .235)), (.55, (.50, .42, .30)), (.86, (.055, .042, .034)))), horn_shader, "Base Color")
        bump(horn_tree, horn_shader, calc(horn_tree, "SINE", calc(horn_tree, "MULTIPLY", run, 90.)), .0008, .5)
        # Bare lid edges are paler than the coat, the lower one moist.
        lids = []
        for edge in ((.27, .205, .185), (.13, .098, .088)):
            lid, lid_tree, lid_shader = surface("Cow eyelid", Specular_IOR_Level=.4)
            across = node(lid_tree, "SeparateXYZ", {0: node(lid_tree, "TexCoord").outputs["UV"]}).outputs[0]
            wire(lid_tree, ramp(lid_tree, across, ((.12, edge), (.38, (.0135, .012, .0115)))), lid_shader, "Base Color")
            wire(lid_tree, ramp(lid_tree, across, ((.10, (.28,)*3), (.38, (.75,)*3))), lid_shader, "Roughness")
            lids.append(lid)

        along, below = Vector((.775, 0, -.632)), Vector((-.632, 0, -.775))
        tip = Vector((1.548, 0, 1.270))
        lean = Matrix.Rotation(.68, 4, "Y")
        plate = [(*(tip+along*a+below*b)[:], w, h, d) for a, b, w, h, d in
                 ((-.045, .010, .084, .038, .050), (-.010, .014, .091, .046, .060), (.022, .020, .089, .046, .060), (.042, .026, .074, .036, .048), (.050, .028, .040, .018, .024))]
        pad = [sweep(plate, 24, 40, power=2.6)]
        for side in (-1, 1):
            pad.append(ball(tip+along*.016+below*.002+Vector((0, side*.064, 0)), (.033, .030, .032), turn=lean))
        build("Cow muzzle", fuse(pad, .0045, 14), [wet], parent=self.head)
        self.jaw = empty("Cow jaw", self.head)
        chin = [(*(tip+along*a+below*b)[:], w, h, d) for a, b, w, h, d in
                ((-.20, .118, .040, .030, .030), (-.12, .112, .062, .034, .044), (-.05, .104, .072, .034, .050), (.006, .098, .070, .030, .044), (.036, .094, .044, .016, .022))]
        body: Any = self.skin.object.data
        rows = sweep(chin, 24, 24)
        furred = Skin("Cow chin", rows, {"chin": Bone((1.4, 0, 1.3), (1.5, 0, 1.2), .05)}, [body.materials[0]], parent=self.jaw,
                      tint=np.tile(self.WHITE*.85, (len(rows.points), 1)))
        build("Cow lower lip", ball(tip+along*.026+below*.089, (.034, .068, .026), turn=lean), [wet], parent=self.jaw)
        roots = scatter(furred, 5000, 31)
        down = comb(roots, np.tile([-.3, 0, -1.], (5000, 1)), .013*(.7+.6*roots.chance[:, 4]), lift=.25, stray=.2, curl=.8, clump=.4, clumps=400, points=4)
        Strands("Cow chin hair", down, .0005, bpy.data.materials["Cow hair"], tint=self.WHITE*(1+.24*(roots.chance[:, 5:6]-.5)), taper=.25, parent=self.jaw)
        self.lids, self.ears = [], []
        rng = np.random.default_rng(8)
        lash = fur_shader("Cow lashes", base=1., tip=1., rough=.35)
        for side in (-1, 1):
            build("Cow nostril", ball(tip+along*.035-below*.003+Vector((0, side*.070, 0)), (.0105, .0245, .0120),
                                      turn=Matrix.Rotation(side*.75, 4, "Z") @ Matrix.Rotation(.35, 4, "Y") @ Matrix.Rotation(side*.45, 4, "X")), [dark], parent=self.head)
            # The ball sits in the skull and shows only its cap, 10 mm proud of the skin.
            skin, _, _, _ = self.hide_tree.ray_cast((1.248, side*.4, 1.522), (0, -side, 0))
            assert skin is not None
            _, normal, _, _ = self.hide_tree.find_nearest(skin)
            assert normal is not None
            out = (normal*.7+Vector((0, side*.3, 0))).normalized()
            fore = (Vector((1, 0, 0))-out*out.x).normalized()
            high = fore.cross(out)
            assert isinstance(high, Vector)
            spot = skin-out*(self.EYE-.010)
            orb = eye("Cow eye", spot, self.EYE, side, iris=(.085, .045, .027), pupil=.55, slit=1.45, tilt=(.30, .15), parent=self.head,
                      domed=True, gleam=(.2, 1.7))
            sight = orb.rotation_euler.to_matrix() @ Vector((0, 1, 0))
            socket = spot, fore, out, high*side, sight
            hinge = empty("Cow eyelid", self.head, spot)
            hinge.rotation_mode = "AXIS_ANGLE"
            lower = build("Cow eyelid", sheet(self._lid(socket, -.46, -1)), [lids[0]], parent=self.head)
            # Stages of a blink, close enough for the lid to slide over the ball between them.
            stages = np.stack([self._lid(socket, gap, 1) for gap in np.linspace(*self.OPEN, 7)])
            wide = stages[0]
            upper = build("Cow eyelid", sheet(wide), [lids[1]], parent=self.head)
            for flap in (lower, upper):
                thicken(flap, .0016)
            self.lids.append((hinge, side*fore, upper, stages.reshape(7, -1, 3)))
            # Lashes stand along the inner nine tenths of the rim.
            rim = wide[0]-np.array(spot)
            at = np.linspace(2, 26, 40)+rng.normal(0, .25, 40)
            start = np.stack([np.interp(at, np.arange(29), rim[:, k]) for k in range(3)], 1)
            away = unit(start*.6+np.array(out)*.030-np.array(socket[3])*.006)
            u = np.linspace(0, 1, 6)[None, :, None]
            # They sweep upward, clear of the way from the sun to its reflection.
            Strands("Cow lashes", start[:, None]+away[:, None]*.014*u+np.array([0, 0, .012])*u*u, .00022, lash,
                    tint=np.full((40, 3), .02), parent=hinge)
            path = [(1.150, side*.066, 1.632), (1.145, side*.118, 1.668), (1.172, side*.172, 1.722), (1.222, side*.183, 1.790)]
            build("Cow horn", limb(path, [.026, .022, .015, .003], count=26, sides=18, up=(1, 0, 0)), [horn], parent=self.head)
            self._ear(side, rng)
        self._collar()

    def _lid(self, socket: tuple[Vector, Vector, Vector, Vector, Vector], gap: float, up: int) -> Array:
        """Lid from its rim on the ball to the skin around the socket, above the eye for up = 1 and below it for -1.

        Socket holds the middle of the ball, its axes ahead, outward and upward and the line of sight; gap is the angle of
        the rim over the pupil.
        """
        spot, fore, out, high, sight = socket

        def reach(way: Vector) -> float:
            """How far from the middle of the ball a lid lies on it."""
            return self.EYE*float(globe(np.array(way.dot(sight))))+.0014

        grid = np.empty((13, 29, 3))
        for j, t in enumerate(np.linspace(-1, 1, 29)):
            b, a = .84*t, .02+gap*max(0., cos(t*pi/2))**(.5 if up > 0 else .75)
            way = fore*sin(b)+out*cos(b)*cos(a)+high*cos(b)*sin(a)
            rim = spot+way*reach(way)
            edge = spot+out*(self.EYE-.010)+fore*.047*sin(t*pi/2)+high*up*.037*cos(t*pi/2)
            for i, k in enumerate(np.linspace(0, 1, 13)):
                point = rim.lerp(edge, k)
                ground, normal, _, _ = self.hide_tree.find_nearest(point)
                assert ground is not None and normal is not None
                # Full at the rim, with two soft folds, and running out into the skin.
                height = (1-smooth(.1, 1., k))*max(0., vec(point-ground).dot(normal))+.0034*sin(pi*k)*(1-k)+.0007*sin(k*19)*sin(pi*k)-.0045*k**3
                point = vec(ground)+vec(normal)*(height if k else vec(point-ground).dot(normal))
                away = point-spot
                least = reach(away.normalized())
                if away.length < least:
                    point = spot+away.normalized()*least
                grid[i, j] = point[:]
        return grid

    def _ear(self, side: int, rng: np.random.Generator) -> None:
        hinge = empty("Cow ear", self.head, (1.118, side*.096, 1.574))
        grid = np.empty((17, 13, 3))
        for i, u in enumerate(np.linspace(0, 1, 17)):
            wide = .056*sin(pi*(.14+.86*u)**.85)**.75
            for j, v in enumerate(np.linspace(-1, 1, 13)):
                roll = 1.45*(1-u*.65)
                grid[i, j] = (.042-.042*cos(v*roll)*(1-.35*u)-.012*u, side*(.205*u), wide*sin(v*roll)/max(sin(roll), .4)-.060*u*u)
        shape = sheet(grid)
        inside, tree, shader = surface("Cow ear skin", Roughness=.7, Specular_IOR_Level=.2, Subsurface_Weight=.3)
        shader.inputs["Subsurface Radius"].default_value = (.006, .0035, .003)
        # Pinkish grey skin in the hollow, black behind.
        facing = node(tree, "SeparateXYZ", {0: node(tree, "TexCoord").outputs["Normal"]}).outputs[0]
        wire(tree, ramp(tree, facing, ((0., (.0125, .0115, .0115)), (.08, (.52, .39, .37)))), shader, "Base Color")
        glow = node(tree, "BsdfTranslucent", {"Color": (.50, .34, .31)})
        mixed = node(tree, "MixShader", {0: .2, 1: shader.outputs[0], 2: glow.outputs[0]})
        output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
        tree.links.new(mixed.outputs[0], output.inputs["Surface"])
        skin = Skin("Cow ear", shape, {"ear": Bone((0, 0, 0), (0, side*.2, 0), .05)}, [inside], parent=hinge)
        thicken(skin.object, .003)
        roots = scatter(skin, 9000, 60+side)
        outer = np.where(roots.normals[:, :1]*1. > 0, -1, 1)
        roots = Roots(roots.points, roots.normals*outer, roots.weights, roots.chance)
        fringe = roots.chance[:, 5] > .80
        roots = Roots(roots.points, np.where(fringe[:, None], -roots.normals, roots.normals), roots.weights, roots.chance)
        # Long hair stands out over the rim, and the hollow is lined with pale hair that leaves its skin in sight.
        edge = np.concatenate((grid[:, 0], grid[:, -1], grid[-1]))
        rim = smooth(.016, .004, np.linalg.norm(roots.points[:, None]-edge[None], axis=2).min(1))[:, None]
        spine = grid[np.clip((np.abs(roots.points[:, 1])/.205*16).round().astype(int), 0, 16), 6]
        flow = np.array([[0., side*1., -.15]])*(1-.6*rim)+unit(roots.points-spine)*rim*1.6
        length = np.where(fringe, .026, .015)*(.7+.6*roots.chance[:, 4])*(1+1.1*rim[:, 0])
        strands = comb(roots, flow, length, lift=.35, stray=.25, curl=.7, clump=.45, clumps=420, points=4)
        dark, pale = np.array([[.0125, .0115, .0115]]), np.array([[.68, .575, .54]])
        tone = np.where(fringe[:, None], pale*(1-.55*(roots.chance[:, :1] < .35)), dark)*(1+.4*(roots.chance[:, 3:4]-.5))
        Strands("Cow ear hair", strands, .0004, bpy.data.materials["Cow hair"], tint=tone, taper=.2, parent=hinge)
        self.ears.append((side, hinge))

    def _collar(self) -> None:
        leather, tree, shader = surface("Worn russet collar", Roughness=.52, Coat_Weight=.1)
        rest = attribute(tree, "rest", "Vector")
        wire(tree, blend(tree, .6, (.20, .062, .026), grain(tree, rest, 55., 6.), "OVERLAY"), shader, "Base Color")
        bump(tree, shader, grain(tree, rest, 420., 4.), .0010)
        brass, brass_tree, brass_shader = surface("Dull bronze cowbell", Base_Color=(.52, .34, .13), Metallic=1.)
        wear = grain(brass_tree, attribute(brass_tree, "rest", "Vector"), 38., 6.)
        wire(brass_tree, ramp(brass_tree, wear, ((.3, (.24, .24, .24)), (.75, (.60, .60, .60)))), brass_shader, "Roughness")
        wire(brass_tree, ramp(brass_tree, wear, ((.35, (.58, .39, .16)), (.70, (.27, .17, .075)))), brass_shader, "Base Color")
        # A taut strap: the convex outline of neck and dewlap in its plane, a hair's height outside. It follows the hide's bones.
        middle, ahead, lift = self.STRAP
        around, normals = (np.stack((np.cos(a), np.sin(a)), 1) for a in (np.linspace(0, 2*pi, 240, endpoint=False), np.linspace(0, 2*pi, 720)))
        strap = np.empty((5, 161, 3))
        for i, w in enumerate(np.linspace(-.024, .024, 5)):
            reached = []
            for c, d in around:
                way = Vector((np.array([0, c, 0])+lift*d)[:])
                gone = self.hide_tree.ray_cast(Vector((middle+ahead*w)[:])+way*.6, -way)[3]
                assert gone is not None
                reached.append(.6-gone)
            outline = around*np.array(reached)[:, None]
            taut = outline[(outline @ normals.T).argmax(0)]+normals*.008
            run = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(taut, axis=0), axis=1))))
            even = np.stack([np.interp(np.linspace(0, run[-1], 161), run, taut[:, k]) for k in (0, 1)], 1)
            strap[i] = middle+ahead*w+np.array([0, 1., 0])*even[:, :1]+lift*even[:, 1:]
        self.lowest = int((strap[2] @ lift).argmin())
        self.strap = Skin("Cow collar", sheet(strap), self.bones, [leather], parent=self.root, sharpness=6)
        thicken(self.strap.object, .006)
        wall: Any = self.strap.object.modifiers["Thickness"]
        wall.offset = 1  # outward
        self.bell = empty("Cow bell", self.root)
        profile = ((.016, -.012), (.046, -.022), (.057, -.060), (.068, -.115), (.076, -.142), (.072, -.143), (.060, -.112), (.048, -.055), (.010, -.030))
        turns = np.arange(40)*2*pi/40
        points = np.array([(r*cos(a)*.72, r*sin(a), z) for r, z in profile for a in turns])
        faces: list[tuple[int, ...]] = [(i*40+j, i*40+(j+1) % 40, (i+1)*40+(j+1) % 40, (i+1)*40+j) for i in range(len(profile)-1) for j in range(40)]
        faces.append(tuple(range(40)))
        build("Cow bell", Shape(points, faces, np.zeros((len(points), 2))), [brass], parent=self.bell)
        build("Bell clapper", limb([(0, 0, -.040), (0, 0, -.135), (0, 0, -.152)], [.004, .008, .012], count=12), [brass], parent=self.bell)
        build("Bell staple", limb([(0, .018, -.014), (0, .014, .012), (0, -.014, .012), (0, -.018, -.014)], [.004]*4, count=16, sides=8), [brass], parent=self.bell)

    def _feet(self) -> None:
        hoof, tree, shader = surface("Cow hoof", Roughness=.46)
        parts = node(tree, "SeparateXYZ", {0: attribute(tree, "rest", "Vector")})
        rings = grain(tree, node(tree, "CombineXYZ", {2: calc(tree, "MULTIPLY", parts.outputs[2], 220.)}), 1., 2.)
        wire(tree, blend(tree, .6, (.115, .080, .055), rings, "OVERLAY"), shader, "Base Color")
        bump(tree, shader, rings, .0014)
        self.hooves = {}
        for leg in self.legs:
            toe = Vector(leg.joints[3])
            holder = empty("Cow hoof", self.root)
            claws = []
            for side in (-1, 1):
                claws.append(sweep([(.052, side*.030, -toe.z+.004, .025, .055, .001), (.030, side*.030, -toe.z+.030, .030, .060, .046),
                                    (.004, side*.028, -toe.z+.066, .029, .046, .040), (-.010, side*.024, -toe.z+.100, .024, .030, .030)],
                                   14, 20, up=(1, 0, 0), power=2.4))
            build("Cloven hoof", join(claws), [hoof], parent=holder)
            self.hooves[leg.name] = holder

    def _tail(self) -> None:
        rng = np.random.default_rng(4)
        count = 2600
        self.tail_at = np.linspace(0, 1, 26)
        body: Any = self.skin.object.data
        hide = body.materials[0]
        rest = sweep([(-1.15, 0, 1.30-.85*u, .03, .03, .03) for u in self.tail_at], 26, 14, up=(1, 0, 0))
        tone = np.tile(np.array([.55, .50, .42]), (len(rest.points), 1))
        self.tail = build("Cow tail", rest, [hide], parent=self.root, tint=tone)
        self.switch_at = rng.uniform(.70, 1., count)
        self.switch_turn, self.switch_long = rng.uniform(0, 2*pi, count), rng.uniform(.16, .34, count)
        self.switch = Strands("Cow tail switch", np.zeros((count, 7, 3)), .00075, bpy.data.materials["Cow hair"],
                              tint=np.clip(rng.normal(.030, .01, (count, 1)), .01, .1)*np.array([[1, .85, .75]]), taper=.3, parent=self.root)

    def _pose_tail(self, body: Matrix, swing: float, whip: float) -> None:
        u = self.tail_at
        base = np.array(body @ Vector((-.985, 0, 1.335)))
        out = .085*np.sin(np.clip(u*2.2, 0, 1)*pi/2)
        side = swing*u*.80+whip*.34*u**2.2
        line = base+np.stack((-out+.02*u, side, -.86*u-.02+.30*side**2), 1)
        width = np.interp(u, (0, .12, .5, 1), (.040, .024, .014, .009))
        shape = sweep(np.column_stack((line, width, width, width)), len(u), 14, up=(1, 0, 0))
        reshape(self.tail, shape.points)
        steps = np.linspace(0, 1, 7)
        roots = spline(np.column_stack((u, line)), 0, at=self.switch_at)[:, 1:]
        aim = unit(line[-1]-line[-4])
        ring = np.stack((np.cos(self.switch_turn), np.sin(self.switch_turn), 0*self.switch_turn), 1)
        fall = (aim[None]*.9+np.array([[0, whip*.25, -.25]]))*self.switch_long[:, None]
        points = (roots[:, None]+ring[:, None]*(.010+.040*np.sin(steps*pi*.80))[None, :, None]+fall[:, None]*steps[None, :, None])
        self.switch.move(points)

    def pose(self, *, neck: tuple[float, float] = (0., 0.), head: tuple[float, float] = (0., 0.), jaw: float = 0., grind: float = 0.,
             blink: float = 0., ears: tuple[float, float] = (0., 0.), tail: tuple[float, float] = (0., 0.), breath: float = 0.,
             bell: float = 0., lift: dict[str, float] | None = None, steps: dict[str, Step] | None = None, sway: float = 0.) -> None:
        """Yaw and pitch pairs in radians. Positive yaw turns left and positive pitch lowers the nose.

        Lift maps a leg such as "left fore" to a 0 to 1 step in place.
        """
        body = pivot((0, 0, .9), roll=.02*sway, shift=(0, .012*sway, .003*breath))
        nape = body @ pivot(self.WITHERS, yaw=neck[0], pitch=neck[1])
        skull = nape @ pivot(self.POLL, yaw=head[0], pitch=head[1])
        matrices = {"body": body, "neck": nape, "head": skull}
        for leg in self.legs:
            raised = (lift or {}).get(leg.name, 0.)
            step = (steps or {}).get(leg.name) or Step(Vector(leg.joints[3])+Vector((.10*raised, 0, .10*raised)), .55*raised, raised < .01)
            matrices |= leg.solve(body, step.toe, step.tip)
            toe = matrices[f"{leg.name} 2"] @ Vector(leg.joints[3])
            self.hooves[leg.name].matrix_basis = shifted(toe) @ Matrix.Rotation(0. if step.planted else step.tip*.9, 4, "Y")
        self.skin.pose(matrices)
        self.head.matrix_basis = skull
        self.jaw.matrix_basis = pivot((1.27, 0, 1.44), pitch=jaw*.8) @ shifted((0, grind*.22, 0))
        for lashes, axis, upper, stages in self.lids:
            lashes.rotation_axis_angle = ((self.OPEN[1]-self.OPEN[0])*blink, *axis)
            at = min(1., max(0., blink))*(len(stages)-1)
            stage = min(int(at), len(stages)-2)
            reshape(upper, stages[stage]+(stages[stage+1]-stages[stage])*(at-stage))
        for (side, ear), flick in zip(self.ears, ears, strict=True):
            ear.rotation_euler = (side*(-.28+.45*flick), .10, side*(-.18+.40*flick))
        # The bell hangs plumb from the lowest point of the strap, whatever the neck does.
        strap = self.strap.pose(matrices).reshape(5, 161, 3)
        self.bell.matrix_basis = shifted(strap[2, self.lowest]+np.array([.006, 0, -.006])) @ Matrix.Rotation(bell, 4, "X")
        self._pose_tail(body, tail[0], tail[1])

    def lips(self) -> Vector:
        """World position between the lips after the last pose, for a hand that feeds the cow."""
        return self._world(self.LIPS)

    def brow(self) -> Vector:
        """World position of the forehead between the eyes after the last pose, for a hand that strokes it."""
        return self._world(self.BROW)

    def _world(self, rest: tuple[float, float, float]) -> Vector:
        return self.root.matrix_basis @ self.head.matrix_basis @ Vector(rest)

    def walk(self, path: Path, travel: float, *, ground: Ground = level, **pose: Any) -> None:
        """Walk along path(distance) -> (position, heading) with planted hooves."""
        scale = self.root.scale.x
        at, heading = path(travel)
        self.root.location = (at.x, at.y, ground(at.x, at.y))
        self.root.rotation_euler = (0, 0, heading)
        home = (shifted(self.root.location) @ Matrix.Rotation(heading, 4, "Z") @ Matrix.Scale(scale, 4)).inverted()

        def small(distance: float) -> tuple[Vector, float]:
            spot, turn = path(distance*scale)
            return spot/scale, turn

        steps = {}
        for leg in self.legs:
            step = footfall(leg, WALK, small, travel/scale, lambda x, y: ground(x*scale, y*scale)/scale)
            steps[leg.name] = Step(home @ (step.toe*scale), step.tip, step.planted)
        beat = 2*pi*travel/(WALK.stride*scale)
        neck = (0., .045*cos(2*beat))
        moves: dict[str, Any] = {"neck": neck, "steps": steps, "sway": sin(beat)}
        self.pose(**(moves | pose))
