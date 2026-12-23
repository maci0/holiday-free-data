"""A blue butterfly and a red shore crab."""

from math import cos, floor, pi, sin

import bpy
import numpy as np
from fauna_core import (
    Array,
    Bone,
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
    fur_shader,
    grain,
    join,
    limb,
    node,
    ramp,
    reach,
    scatter,
    sheet,
    smooth,
    spline,
    surface,
    sweep,
    wire,
)
from fauna_mammals import Gait, Ground, Leg, Path, Step, footfall, level
from mathutils import Matrix, Vector


def outline(points: tuple[tuple[float, float], ...], count: int) -> Array:
    return spline([(x, y, 0.) for x, y in points], count)[:, :2]


class Butterfly:
    """A blue morpho with a 0.10 m span. Its feet stand on the root's origin and it faces +X."""

    # Leading edge out to the tip, then the margin back to the body, in metres from the hinge.
    FORE = (((.000, .000), (.018, .014), (.030, .030), (.036, .046), (.033, .054)),
            ((-.004, .000), (-.010, .012), (-.008, .028), (.006, .043), (.033, .054)))
    HIND = (((.000, .000), (.004, .014), (.001, .028), (-.010, .038), (-.021, .036)),
            ((-.004, .000), (-.022, .004), (-.036, .012), (-.036, .026), (-.021, .036)))
    VEINS = 8

    def __init__(self, seed: int = 0):
        self.root = empty("Blue butterfly")
        self.body = empty("Butterfly body", self.root, (0, 0, .0105))
        wing = self._scales()
        self.hinges = []
        for side in (-1, 1):
            for name, (lead, trail), at in (("fore", self.FORE, .0030), ("hind", self.HIND, -.0020)):
                hinge = empty(f"Butterfly {name} wing", self.body, (at, side*.0016, .0022 if name == "fore" else .0014))
                self._wing(name, lead, trail, side, hinge, wing)
                self.hinges.append((side, name, hinge))
        self._trunk(seed)
        self.pose(.5)

    def _wing(self, name: str, lead: tuple[tuple[float, float], ...], trail: tuple[tuple[float, float], ...], side: int,
              hinge: bpy.types.Object, mat: bpy.types.Material) -> None:
        rows, columns = 60, 60
        front, back = outline(lead, rows), outline(trail, rows)
        v = np.linspace(0, 1, columns)
        u = np.linspace(0, 1, rows)
        flat = front[:, None]*(1-v[None, :, None])+back[:, None]*v[None, :, None]
        angle = np.arctan2(flat[..., 1], flat[..., 0]+.006)
        # Rounded tips: the margin follows shallow scallops between the veins.
        fan = (angle-angle.min())/(np.ptp(angle)+1e-9)
        radius = np.hypot(flat[..., 0], flat[..., 1])
        edge = np.interp(fan.ravel(), np.linspace(0, 1, 60), [radius[np.abs(fan-f) < .03].max() for f in np.linspace(0, 1, 60)]).reshape(fan.shape)
        rim = np.clip(radius/edge, 0, 1)
        flat = flat*(1-.035*np.abs(np.sin(fan*pi*self.VEINS))*rim**4)[..., None]
        lift = .0008*np.sin(u*pi)[:, None]+.00035*np.cos(fan*pi*2*self.VEINS)*rim
        points = np.stack((flat[..., 0], side*flat[..., 1], lift), -1)
        shape = sheet(points)
        vein = smooth(.10, .02, np.abs(((fan*self.VEINS) % 1)-.5)*2*0+np.abs(np.sin(fan*pi*self.VEINS)))*smooth(.08, .25, rim)
        blue, black, chalk = np.array([.012, .130, .620]), np.array([.010, .009, .012]), np.array([.62, .64, .66])
        border = np.clip(smooth(.74 if name == "fore" else .82, .90, rim+.03*np.sin(fan*pi*self.VEINS)), 0, 1)
        if name == "fore":
            border = np.maximum(border, smooth(.10, .03, v[None, :])*np.ones((rows, 1)))
        dots = smooth(.35, .15, np.hypot((rim-.93)/.05, (((fan*self.VEINS) % 1)-.5)/.38))
        top = blue*(1-.18*vein[..., None])
        top = top+(black-top)*border[..., None]
        top = top+(chalk-top)*(dots*.85)[..., None]
        brown, cream = np.array([.115, .066, .034]), np.array([.36, .27, .16])
        bands = smooth(.35, .8, np.sin(rim*26+2*np.sin(fan*9)))
        low = brown+(cream-brown)*(bands*.45)[..., None]
        for at_fan, at_rim, size in ((.30, .66, .075), (.52, .70, .060), (.74, .64, .085)):
            ring = np.hypot((rim-at_rim), (fan-at_fan)*.9)/size
            for limit, color in ((1.25, (.42, .30, .10)), (.95, (.014, .012, .012)), (.55, (.16, .10, .05)), (.22, (.70, .70, .68))):
                low = low+(np.array(color)-low)*smooth(limit, limit-.12, ring)[..., None]
        low = low+(np.array([.055, .035, .022])-low)*(.6*vein)[..., None]
        made = build(f"Butterfly {name} wing", shape, [mat], parent=hinge, tint=top)
        under = np.concatenate((low.reshape(-1, 3), np.ones((rows*columns, 1))), 1).astype(np.float32)
        made.data.attributes.new("under", "FLOAT_COLOR", "POINT").data.foreach_set("color", under.ravel())
        made.data.attributes.new("vein", "FLOAT", "POINT").data.foreach_set("value", vein.astype(np.float32).ravel())
        # Which side of the sheet is the upper one depends on the wing.
        made.data.attributes.new("upper", "FLOAT", "POINT").data.foreach_set("value", np.full(rows*columns, float(side > 0), np.float32))

    @staticmethod
    def _scales() -> bpy.types.Material:
        mat, tree, shader = surface("Butterfly wing scales", Roughness=.42, Sheen_Weight=.3)
        behind = node(tree, "NewGeometry").outputs["Backfacing"]
        upper = attribute(tree, "upper", "Fac")
        # The grid runs from the front edge backward, so its front face is the lower one on a left wing.
        below = calc(tree, "ABSOLUTE", calc(tree, "SUBTRACT", calc(tree, "SUBTRACT", 1., behind), calc(tree, "SUBTRACT", 1., upper)))
        facing = node(tree, "LayerWeight", {"Blend": .35}).outputs["Facing"]
        top = attribute(tree, "tint")
        shimmer = blend(tree, facing, top, blend(tree, 1., top, (.55, .42, 1.25), "MULTIPLY"))
        rest = attribute(tree, "rest", "Vector")
        dust = grain(tree, rest, 5200., 2.)
        color = blend(tree, .35, blend(tree, below, shimmer, attribute(tree, "under")), dust, "OVERLAY")
        wire(tree, color, shader, "Base Color")
        blue = node(tree, "SeparateColor", {0: top}).outputs[2]
        wire(tree, calc(tree, "MULTIPLY", calc(tree, "SUBTRACT", 1., below), calc(tree, "MULTIPLY", blue, .95)), shader, "Metallic")
        bump(tree, shader, calc(tree, "ADD", attribute(tree, "vein", "Fac"), calc(tree, "MULTIPLY", dust, .3)), .00018)
        glow = node(tree, "BsdfTranslucent", {"Color": color})
        mixed = node(tree, "MixShader", {0: .16, 1: shader.outputs[0], 2: glow.outputs[0]})
        output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
        tree.links.new(mixed.outputs[0], output.inputs["Surface"])
        return mat

    def _trunk(self, seed: int) -> None:
        skin, _, _ = surface("Butterfly body", Base_Color=(.022, .017, .015), Roughness=.6, Sheen_Weight=.5)
        shell, _, _ = surface("Butterfly legs", Base_Color=(.030, .022, .018), Roughness=.4)
        gaze, tree, shader = surface("Butterfly eyes", Roughness=.18, Coat_Weight=.8)
        cells = node(tree, "TexVoronoi", {"Vector": attribute(tree, "rest", "Vector"), "Scale": 4200.}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
        wire(tree, ramp(tree, cells, ((0., (.012, .009, .008)), (.2, (.075, .045, .030)))), shader, "Base Color")
        bump(tree, shader, cells, .0002)
        belly = [(.0048-.0265*t, 0, .0004-.0030*t*t, *(.0021*(1-.72*t**2.2)*(1+.07*sin(t*48)),)*3) for t in np.linspace(.25, 1, 40)]
        trunk = join([ball((.0010, 0, .0004), (.0062, .0030, .0032)), sweep(belly, 60, 16), ball((.0082, 0, .0006), (.0020, .0019, .0019))])
        body = Skin("Butterfly body", trunk, {"body": Bone((-.02, 0, 0), (.009, 0, 0), .003)}, [skin], parent=self.body)
        roots = scatter(body, 3800, seed+3)
        length = np.interp(roots.points[:, 0], (-.022, -.004, .002, .009), (.0010, .0022, .0032, .0014))*(.7+.6*roots.chance[:, 4])
        hair = comb(roots, np.tile([-1., 0, .1], (3800, 1)), length, lift=.7, stray=.3, curl=.5, clump=.3, clumps=200, points=4)
        Strands("Butterfly down", hair, .000035, fur_shader("Butterfly down", base=.8, tip=1.5), tint=np.tile([.045, .040, .042], (3800, 1)), parent=self.body)
        for side in (-1, 1):
            build("Butterfly eye", ball((.0088, side*.0015, .0010), (.0012, .0011, .0013)), [gaze], parent=self.body)
            path = [(.0095, side*.0006, .0020), (.0150, side*.0040, .0085), (.0215, side*.0080, .0140), (.0245, side*.0096, .0156)]
            parts = [limb(path, [.00016, .00014, .00016, .00042], count=26, sides=8, up=(0, 0, 1))]
            for x, spread, ahead in ((.0045, .0062, .0065), (.0015, .0085, .0000), (-.0010, .0078, -.0060)):
                foot = (x+ahead, side*spread, -.0103)
                knee = (x+ahead*.45, side*spread*.80, -.0012)
                parts.append(limb([(x, side*.0014, -.0018), knee, (x+ahead*.85, side*spread*.95, -.0078), foot], [.00030, .00024, .00018, .00012], count=20, sides=7, up=(1, 0, 0)))
            build("Butterfly legs and antennae", join(parts), [shell], parent=self.body)
        coil = [(.0100+.0011*cos(a)*(1-a/22), 0, -.0014+.0011*sin(a)*(1-a/22)) for a in np.linspace(1.4, 15, 60)]
        build("Butterfly tongue", limb(coil, [.00012]*60, count=90, sides=6, up=(0, 1, 0)), [shell], parent=self.body)

    def pose(self, flap: float, *, sweep_: float = 0., bob: float = 0.) -> None:
        """Set the wing angle in radians above level: 1.4 closed over the back, -0.5 at the bottom of a beat."""
        for side, name, hinge in self.hinges:
            late = flap if name == "fore" else flap*.93-.02
            hinge.rotation_euler = (side*late, 0, side*(sweep_ if name == "fore" else -sweep_*.4))
        self.body.location.z = .0105+bob

    def fly(self, seconds: float, *, rate: float = 9.5) -> float:
        """Beat the wings and return the rise and fall of the body in metres."""
        beat = 2*pi*rate*seconds
        self.pose(.42+.95*sin(beat), sweep_=.10*cos(beat))
        return .006*sin(beat-1.2)

    def rest(self, seconds: float) -> None:
        """Open and close the wings slowly, as a basking butterfly does."""
        self.pose(.78+.52*sin(2*pi*.42*seconds)+.05*sin(2*pi*1.3*seconds))


SCUTTLE = Gait(.052, .56, {f"{side} {k}": ((k*.5+(.25 if side == "right" else 0)) % 1) for side in ("left", "right") for k in range(4)}, .010, 0., 0.)


class Crab:
    """A red shore crab, 0.14 m across its legs, that scuttles sideways on planted feet. It faces +X."""

    def __init__(self, seed: int = 0):
        self.root = empty("Red shore crab")
        self.body = empty("Crab body", self.root)
        rng = np.random.default_rng(seed)
        shell = self._shell()
        pale, _, _ = surface("Crab belly", Base_Color=(.55, .36, .22), Roughness=.45, Coat_Weight=.3)
        self._carapace(shell, pale, rng)
        self.legs, self.parts = [], {}
        for name, side in (("left", 1), ("right", -1)):
            for k in range(4):
                x = .0150-.0098*k
                spread, ahead = (.058, .064, .062, .052)[k], (.024, .009, -.008, -.026)[k]
                joints = ((x, side*.0215, .0135), (x+ahead*.45, side*spread*.62, .0330), (x+ahead*.85, side*spread*.92, .0125), (x+ahead, side*spread, .0))
                leg = Leg(f"{name} {k}", "body", joints, (.004, .003, .002), 0.)
                self.legs.append(leg)
                self.parts[leg.name] = self._leg(joints, shell)
        self.claws = [self._claw(side, shell, 1.12 if side > 0 else .95) for side in (-1, 1)]
        self.stand()

    @staticmethod
    def _shell() -> bpy.types.Material:
        mat, tree, shader = surface("Crab shell", Roughness=.33, Coat_Weight=.7, Coat_Roughness=.12, Subsurface_Weight=.08)
        shader.inputs["Subsurface Radius"].default_value = (.004, .001, .0005)
        rest = attribute(tree, "rest", "Vector")
        speckle = grain(tree, rest, 620., 5., .65)
        broad = grain(tree, rest, 70., 5.)
        red = ramp(tree, broad, ((.30, (.17, .018, .010)), (.52, (.42, .040, .014)), (.74, (.58, .130, .030))))
        dots = ramp(tree, speckle, ((.60, (0, 0, 0)), (.68, (1, 1, 1))))
        wire(tree, blend(tree, calc(tree, "MULTIPLY", dots, .55), blend(tree, .5, red, attribute(tree, "tint"), "MULTIPLY"), (.72, .42, .18)), shader, "Base Color")
        warts = node(tree, "TexVoronoi", {"Vector": rest, "Scale": 480.}, feature="SMOOTH_F1").outputs["Distance"]
        bump(tree, shader, calc(tree, "ADD", calc(tree, "MULTIPLY", warts, -1.), calc(tree, "MULTIPLY", speckle, .4)), .0007)
        return mat

    def _carapace(self, shell: bpy.types.Material, pale: bpy.types.Material, rng: np.random.Generator) -> None:
        u, v = np.linspace(0, 1, 34), np.linspace(0, 2*pi, 97)
        points, tint = np.empty((34, 97, 3)), np.empty((34, 97, 3))
        front = np.cos(v)
        wide = .0300+.0035*np.sin(v)**4-.0045*(front < 0)*front**2
        long = np.where(front > 0, .0205, .0215)
        teeth = 1+.035*np.clip(np.cos(v*16), 0, 1)*(front > -.1)*(np.abs(np.sin(v)) > .35)
        for i, r in enumerate(u):
            x, y = r*long*front*teeth, r*wide*np.sin(v)*teeth
            dome = .0105*np.sqrt(np.clip(1-r**2.6, 0, 1))
            groove = .0010*np.exp(-((np.abs(y)-.0085-.20*np.abs(x))/.0016)**2)+.0008*np.exp(-((x+.002)/.0018)**2)*(np.abs(y) < .009)
            points[i] = np.stack((x, y, .0170+dome-groove*(r < .92)-.0015*r**6), 1)
            tint[i] = np.clip(1.25-.5*r-(groove*380)[:, None], .3, 1.4)
        top = sheet(points)
        below = points[::-1].copy()
        below[..., 2] = .0170-.0100*np.sqrt(np.clip(1-u[::-1, None]**3, 0, 1))
        build("Crab carapace", top, [shell], parent=self.body, tint=tint)
        build("Crab underside", sheet(below), [pale], parent=self.body)
        gaze, _, _ = surface("Crab eye", Base_Color=(.012, .010, .010), Roughness=.08, Coat_Weight=1.)
        self.stalks = []
        for side in (-1, 1):
            stalk = empty("Crab eyestalk", self.body, (.0185, side*.0072, .0200))
            tone = np.ones((1, 3))
            stem = limb([(-.002, 0, -.001), (.0008, 0, .004), (.0012, 0, .0078)], [.0018, .0014, .0017], count=12, sides=12)
            build("Crab eyestalk", stem, [shell], parent=stalk, tint=np.repeat(tone, len(stem.points), 0))
            build("Crab eye", ball((.0014, 0, .0095), (.0021, .0020, .0028)), [gaze], parent=stalk)
            self.stalks.append((side, stalk))
        mouth = join([ball((.0192, side*.0028, .0125), (.0022, .0026, .0046)) for side in (-1, 1)])
        build("Crab mouthparts", mouth, [pale], parent=self.body)

    def _leg(self, joints: tuple[tuple[float, float, float], ...], shell: bpy.types.Material) -> list[bpy.types.Object]:
        made = []
        radii = ((.0030, .0044, .0032), (.0030, .0031, .0021), (.0021, .0015, .0003))
        for k, (a, b) in enumerate(zip(joints[:-1], joints[1:], strict=True)):
            start, end = Vector(a), Vector(b)
            middle = start.lerp(end, .45)+Vector((0, 0, .0012 if k < 2 else 0))
            shape = join([limb([start, middle, end], list(radii[k]), flat=.62, count=16, sides=14), ball(start, (radii[k][0]*.95,)*3, sides=12, rings=8)])
            tint = np.repeat((1.15-.35*smooth(.6, 1., np.linspace(0, 1, len(shape.points))))[:, None], 3, 1)
            made.append(build("Crab leg segment", shape, [shell], parent=self.root, tint=tint))
        return made

    def _claw(self, side: int, shell: bpy.types.Material, size: float) -> tuple[int, bpy.types.Object, bpy.types.Object, bpy.types.Object]:
        shoulder = empty("Crab arm", self.body, (.0165, side*.0165, .0140))
        arm = join([limb([(0, 0, 0), (.0070, side*.0065, .0012), (.0140, side*.0085, .0006)], [.0032, .0046, .0040], count=16, sides=14, up=(0, 0, 1)),
                    ball((.0165, side*.0075, .0006), (.0052, .0048, .0046))])
        build("Crab arm", arm, [shell], parent=shoulder, tint=np.ones((len(arm.points), 3)))
        wrist = empty("Crab wrist", shoulder, (.0185, side*.0062, .0006))
        palm = sweep([(-.0010, 0, 0, .0030, .0032, .0032), (.0050, -side*.0008, 0, .0050, .0076, .0066), (.0115, -side*.0016, .0004, .0050, .0082, .0072),
                      (.0165, -side*.0022, -.0022, .0036, .0042, .0044), (.0230, -side*.0036, -.0030, .0020, .0022, .0026), (.0272, -side*.0050, -.0012, .0004, .0005, .0005)], 34, 20)
        palm.points *= size
        fade = np.repeat((1.2-.9*smooth(.0175, .0250, palm.points[:, 0]))[:, None], 3, 1)
        build("Crab claw", palm, [shell], parent=wrist, tint=fade)
        hinge = empty("Crab pincer", wrist, (.0125*size, -side*.0018*size, .0050*size))
        finger = limb([(-.0012, 0, 0), (.0045, -side*.0006, .0022), (.0100, -side*.0020, .0008), (.0142, -side*.0034, -.0034)], [.0028, .0027, .0018, .0003], flat=.8, count=22, sides=14, up=(0, 0, 1))
        finger.points *= size
        shade = np.repeat((1.2-.9*smooth(.0060, .0120, finger.points[:, 0]))[:, None], 3, 1)
        build("Crab pincer", finger, [shell], parent=hinge, tint=shade)
        return side, shoulder, wrist, hinge

    def _place(self, steps: dict[str, Step], at: Matrix) -> None:
        self.body.matrix_basis = at
        for leg in self.legs:
            root, knee, ankle, tip = (Vector(p) for p in leg.joints)
            toe = steps[leg.name].toe
            start = at @ root
            goal = toe+(ankle-tip)
            middle, end = reach(start, goal, (knee-root).length, (ankle-knee).length, (0, np.sign(root.y)*.35, 1))
            matrix = Matrix.Identity(4)
            for part, a, b, c, d in zip(self.parts[leg.name], (root, knee, ankle), (knee, ankle, tip), (start, middle, end), (middle, end, toe), strict=True):
                matrix = carry(a, b, c, d, matrix)
                part.matrix_basis = matrix

    def _arms(self, raised: tuple[float, float], open_: tuple[float, float], seconds: float) -> None:
        for (side, shoulder, wrist, hinge), up, gap in zip(self.claws, raised, open_, strict=True):
            shoulder.rotation_euler = (0, -.15-.95*up, side*(.10+.35*up))
            wrist.rotation_euler = (side*.25, -.10-.45*up, -side*(1.05-.75*up))
            hinge.rotation_euler.y = -.08-.75*gap
        for side, stalk in self.stalks:
            twitch = 1 if floor(seconds*1.3+side*.35) % 4 else 0
            stalk.rotation_euler = (-side*.12+.10*sin(seconds*2.1+side), .10+.25*(1-twitch), 0)

    def stand(self, seconds: float = 0., *, raised: tuple[float, float] = (0., 0.), open_: tuple[float, float] = (.2, .2), bob: float = 0.) -> None:
        """Stand still. Raised lifts the right and left claws from 0 to 1, open_ parts the pincers, bob dips the body."""
        steps = {leg.name: Step(Vector(leg.joints[3]), 0., True) for leg in self.legs}
        lift = Matrix.Translation((0, 0, .0012*sin(seconds*2.4)-.004*bob)) @ Matrix.Rotation(-.10*max(raised), 4, "Y")
        self._place(steps, lift)
        self._arms(raised, open_, seconds)

    def scuttle(self, path: Path, travel: float, *, ground: Ground = level, seconds: float = 0., raised: tuple[float, float] = (0., 0.),
                open_: tuple[float, float] = (.2, .2)) -> None:
        """Walk along path(distance) -> (position, facing). Run the path sideways to the facing for a natural gait."""
        scale = self.root.scale.x
        at, heading = path(travel)
        self.root.location = (at.x, at.y, ground(at.x, at.y))
        self.root.rotation_euler = (0, 0, heading)
        home = (Matrix.Translation(self.root.location) @ Matrix.Rotation(heading, 4, "Z")).inverted()

        def small(distance: float) -> tuple[Vector, float]:
            spot, turn = path(distance*scale)
            return spot/scale, turn

        steps = {}
        for leg in self.legs:
            step = footfall(leg, SCUTTLE, small, travel/scale, lambda x, y: ground(x*scale, y*scale)/scale)
            steps[leg.name] = Step((home @ (step.toe*scale))/scale, step.tip, step.planted)
        beat = 2*pi*travel/(SCUTTLE.stride*scale)
        self._place(steps, Matrix.Translation((0, 0, .0010*sin(2*beat))) @ Matrix.Rotation(.03*sin(beat), 4, "X"))
        self._arms(raised, open_, seconds)


def butterfly(seed: int = 0) -> Butterfly:
    return Butterfly(seed)


def crab(seed: int = 0) -> Crab:
    return Crab(seed)


