"""Bony fish and a shark that swim with a wave travelling down the body."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import pi, sin, tau
from typing import Any

import bpy
import numpy as np
from fauna_core import (
    Array,
    Shape,
    attribute,
    ball,
    blend,
    build,
    bump,
    calc,
    empty,
    eye,
    grain,
    join,
    limb,
    node,
    ramp,
    reshape,
    sheet,
    shifted,
    smooth,
    spline,
    store,
    stretch,
    surface,
    sweep,
    unit,
    wire,
)
from mathutils import Matrix

Row = tuple[float, ...]


def foil(lead: Sequence[Row], trail: Sequence[Row], thickness: Sequence[float], *, spans: int = 22, chords: int = 11) -> Shape:
    """Loft a closed fin between leading and trailing edges. Thickness is a share of the chord from root to tip."""
    s = np.linspace(0, 1, spans)
    front = spline(np.column_stack((np.linspace(0, 1, len(lead)), lead)), 0, at=s)[:, 1:]
    back = spline(np.column_stack((np.linspace(0, 1, len(trail)), trail)), 0, at=s)[:, 1:]
    chord = back-front
    normal = unit(np.cross(np.gradient((front+back)/2, axis=0), chord))
    size = np.interp(s, np.linspace(0, 1, len(thickness)), thickness)*np.linalg.norm(chord, axis=1)
    c = (1-np.cos(np.linspace(0, pi, chords)))/2
    half = 2.6*(.2969*np.sqrt(c)-.1260*c-.3516*c**2+.2843*c**3-.1036*c**4)
    around = np.concatenate((c, c[-2:0:-1]))
    depth = np.concatenate((half, -half[-2:0:-1]))
    rings = front[:, None]+chord[:, None]*around[None, :, None]+normal[:, None]*(size[:, None]*depth[None])[..., None]
    many = len(around)
    points = np.concatenate((rings.reshape(-1, 3), [(front[0]+back[0])/2, (front[-1]+back[-1])/2]))
    faces: list[tuple[int, ...]] = []
    for i in range(spans-1):
        for j in range(many):
            k = (j+1) % many
            faces.append((i*many+j, i*many+k, (i+1)*many+k, (i+1)*many+j))
    for j in range(many):
        k = (j+1) % many
        faces += [(spans*many, k, j), (spans*many+1, (spans-1)*many+j, (spans-1)*many+k)]
    uv = np.stack((np.repeat(s, many), np.tile(around, spans)), 1)
    return Shape(points, faces, np.concatenate((uv, [(0, .5), (1, .5)])))


def rayed(base: Sequence[Row], tips: Sequence[Row], rays: int, *, bow: Row = (0, 0, 0), ripple: float = .00028) -> Shape:
    """Spread a thin membrane over fin rays running from the base line to the tip line."""
    across = rays*4+1
    v = np.linspace(0, 1, across)
    low = spline(np.column_stack((np.linspace(0, 1, len(base)), base)), 0, at=v)[:, 1:]
    high = spline(np.column_stack((np.linspace(0, 1, len(tips)), tips)), 0, at=v)[:, 1:]
    # Rays shorten at both ends of the fin and the membrane sags a little between their tips.
    notch = (1-.022*(.5-.5*np.cos(v*rays*tau)))*(.55+.45*smooth(-.02, .13, v)*smooth(1.02, .90, v))
    high = low+(high-low)*notch[:, None]
    u = np.linspace(0, 1, 12)[:, None, None]
    points = low[None]*(1-u)+high[None]*u+np.asarray(bow, float)*np.sin(u*pi)
    points[..., 1] += ripple*np.cos(v*rays*tau)[None]*np.sin(np.clip(u[..., 0]*2, 0, 1)*pi/2)
    return sheet(points)


def scale_image() -> bpy.types.Image:
    """Tile of overlapping scales: red is height, green the free edge, blue a tone for each scale."""
    found = bpy.data.images.get("Fish scales")
    if found is not None:
        return found
    size, cells = 512, 8
    x, y = np.meshgrid((np.arange(size)+.5)/size*cells, (np.arange(size)+.5)/size*cells)
    rng = np.random.default_rng(5)
    tone = rng.random((cells*2, cells))
    best = np.full((size, size), -1.)
    edge, shade = np.zeros((size, size)), np.zeros((size, size))
    # Each scale is a disc rooted ahead of it; the one furthest forward lies on top.
    for row in range(-2, cells*2+2):
        center_y = row*.5
        for shift in (-1, 0, 1, 2):
            column = np.floor(x)+shift
            cx = column+(row % 2)*.5
            distance = np.sqrt(((x-cx)/.62)**2+((y-center_y)/.52)**2)
            inside = distance < 1
            height = 1.2-.55*(cx-x+.62)-.10*distance**2
            top = inside & (height > best)
            best = np.where(top, height, best)
            edge = np.where(top, smooth(.80, .98, distance)*(x < cx+.2), edge)
            shade = np.where(top, tone[row % (cells*2), (column % cells).astype(int)], shade)
    low, high = best.min(), best.max()
    pixels = np.stack(((best-low)/(high-low), edge, shade, np.ones_like(best)), -1).astype(np.float32)
    image: Any = bpy.data.images.new("Fish scales", size, size, float_buffer=True, is_data=True)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def scaly(name: str, size: float, *, metal: float, rough: float, relief: float = 1., speckle: float = 0.) -> bpy.types.Material:
    """Overlapping reflective scales of the given length in metres over the tint attribute."""
    mat, tree, shader = surface(name, Roughness=rough, Coat_Weight=.7, Coat_Roughness=.08, Coat_IOR=1.36)
    rest = attribute(tree, "rest", "Vector")
    flat = node(tree, "SeparateXYZ", {0: rest})
    # The pattern follows the flank, so measure height along the curve of the body.
    vector = node(tree, "CombineXYZ", {0: calc(tree, "MULTIPLY", flat.outputs[0], 1/(8*size)), 1: calc(tree, "MULTIPLY", flat.outputs[2], 1/(8*size))})
    image = node(tree, "TexImage", {0: vector}, image=scale_image())
    parts = node(tree, "SeparateColor", {0: image.outputs[0]})
    face = attribute(tree, "bare", "Fac")
    covered = calc(tree, "SUBTRACT", 1., face)
    tone = calc(tree, "ADD", .80, calc(tree, "MULTIPLY", parts.outputs[2], .42))
    color = node(tree, "VectorMath", {0: attribute(tree, "tint"), "Scale": tone}, operation="SCALE").outputs[0]
    color = blend(tree, calc(tree, "MULTIPLY", calc(tree, "MULTIPLY", parts.outputs[1], covered), .55), color, (.05, .055, .055))
    blotch = grain(tree, rest, .9/size**.5, 5.)
    color = blend(tree, .30, color, blotch, "OVERLAY")
    # Dark scales gather in loose spots on the upper flank.
    dark = ramp(tree, grain(tree, rest, .38/size, 1.5), ((.54, (0, 0, 0)), (.64, (1, 1, 1))))
    upper = smoothing(tree, flat.outputs[2], -.012, .014)
    color = blend(tree, calc(tree, "MULTIPLY", calc(tree, "MULTIPLY", dark, upper), speckle), color, (.030, .036, .040))
    wire(tree, color, shader, "Base Color")
    wire(tree, calc(tree, "MULTIPLY", calc(tree, "ADD", .55, calc(tree, "MULTIPLY", parts.outputs[2], .6)), metal), shader, "Metallic")
    wire(tree, calc(tree, "ADD", rough-.06, calc(tree, "MULTIPLY", parts.outputs[2], .16)), shader, "Roughness")
    height = calc(tree, "ADD", calc(tree, "MULTIPLY", parts.outputs[0], covered), calc(tree, "MULTIPLY", blotch, .25))
    bump(tree, shader, height, size*.20*relief, 1.)
    return mat


def membrane(name: str, rays: float, rough: float = .38) -> bpy.types.Material:
    """Thin fin skin between darker rays, with light passing through and a ragged clear edge."""
    mat, tree, shader = surface(name, Roughness=rough, Coat_Weight=.5, Coat_Roughness=.1)
    parts = node(tree, "SeparateXYZ", {0: node(tree, "TexCoord").outputs["UV"]})
    wave = calc(tree, "ABSOLUTE", calc(tree, "SINE", calc(tree, "MULTIPLY", parts.outputs[1], rays*pi)))
    ridge = ramp(tree, wave, ((.0, (1, 1, 1)), (.42, (0, 0, 0))))
    tint = attribute(tree, "tint")
    color = blend(tree, calc(tree, "MULTIPLY", ridge, .55), tint, blend(tree, 1., tint, (.32, .30, .28), "MULTIPLY"))
    wire(tree, color, shader, "Base Color")
    bump(tree, shader, ridge, .0004)
    glow = node(tree, "BsdfTranslucent", {"Color": color})
    body = node(tree, "MixShader", {0: .42, 1: shader.outputs[0], 2: glow.outputs[0]})
    clear = node(tree, "BsdfTransparent")
    thin = calc(tree, "MULTIPLY", calc(tree, "MULTIPLY", smoothing(tree, parts.outputs[0], .25, 1.), .40), calc(tree, "SUBTRACT", 1., ridge))
    mixed = node(tree, "MixShader", {0: thin, 1: body.outputs[0], 2: clear.outputs[0]})
    output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    tree.links.new(mixed.outputs[0], output.inputs["Surface"])
    return mat


def smoothing(tree: bpy.types.NodeTree, value: object, low: float, high: float) -> object:
    return node(tree, "MapRange", {"Value": value, "From Min": low, "From Max": high}, interpolation_type="SMOOTHSTEP").outputs[0]


class Swimmer:
    """Bends body, fins and eyes with one wave. Subclasses build the parts in a straight rest pose."""

    def __init__(self, name: str, nose: float, length: float):
        self.root = empty(name)
        self.nose, self.length = nose, length
        self.soft: list[tuple[bpy.types.Object, Array, Callable[[Array], Array] | None]] = []
        self.rigid: list[tuple[bpy.types.Object, Matrix]] = []
        self.flap, self.gape, self.breath = 0., 0., 0.

    def add(self, obj: bpy.types.Object, points: Array, move: Callable[[Array], Array] | None = None) -> None:
        self.soft.append((obj, points, move))

    def fix(self, obj: bpy.types.Object) -> None:
        """Carry a small part, such as an eye, without bending it."""
        self.rigid.append((obj, obj.matrix_basis.copy()))

    def center(self, x: Array, phase: float, power: float, turn: float) -> Array:
        """Sideways offset of the spine. The head stays steady and the tail swings widest."""
        s = (self.nose-x)/self.length
        grow = .018-.055*s+.165*s**2
        wave = power*self.length*grow*np.sin(tau*(phase-s*1.02))
        return wave+turn*self.length*.55*(s-.35)**2*np.where(s > .35, 1, .5)

    def bend(self, points: Array, phase: float, power: float, turn: float) -> Array:
        x = points[:, 0]
        step = self.length*.004
        middle = self.center(x, phase, power, turn)
        slope = (self.center(x+step, phase, power, turn)-self.center(x-step, phase, power, turn))/(2*step)
        size = np.sqrt(1+slope**2)
        moved = points.copy()
        moved[:, 0] = x-points[:, 1]*slope/size
        moved[:, 1] = middle+points[:, 1]/size
        return moved

    def swim(self, phase: float, *, power: float = 1., turn: float = 0., flap: float = 0., gape: float = 0., breath: float = 0.) -> None:
        """Phase counts tail beats, turn curls the body, flap raises the paired fins, gape opens the mouth from 0 to 1."""
        self.flap, self.gape, self.breath = flap, gape, breath
        for obj, points, move in self.soft:
            reshape(obj, self.bend(move(points) if move else points, phase, power, turn))
        for obj, rest in self.rigid:
            at = np.array([rest.translation])
            tip = at+np.array([[self.length*.01, 0, 0]])
            a, b = self.bend(np.concatenate((at, tip)), phase, power, turn)
            obj.matrix_basis = shifted(a) @ Matrix.Rotation(np.arctan2(b[1]-a[1], b[0]-a[0]), 4, "Z") @ rest.to_3x3().to_4x4()


@dataclass(frozen=True)
class FishPlan:
    """A side profile in metres. Rows are (x, y, z, half width, height above, depth below)."""

    name: str
    body: tuple[Row, ...]
    length: float
    eye: tuple[float, float, float, float]
    iris: tuple[float, float, float]
    gill: tuple[float, float]
    scale: float
    metal: float
    paint: Callable[[Array, Array, Array], Array]
    fin_paint: Callable[[str, Array], Array]
    dorsal: tuple[tuple[Row, ...], tuple[Row, ...], int]
    anal: tuple[tuple[Row, ...], tuple[Row, ...], int]
    caudal: tuple[tuple[Row, ...], tuple[Row, ...], int]
    pectoral: tuple[float, float, float, float]
    pelvic: tuple[float, float, float, float]
    teeth: bool = False


def tone(color: tuple[float, float, float], like: Array) -> Array:
    return np.broadcast_to(np.asarray(color, float), (*like.shape, 3)).copy()


def over(base: Array, color: tuple[float, float, float], mask: Array) -> Array:
    return base+(np.asarray(color)-base)*np.clip(mask, 0, 1)[..., None]


def piranha_paint(x: Array, y: Array, z: Array) -> Array:
    color = over(tone((.30, .33, .33), x), (.055, .070, .078), smooth(.004, .040, z))
    red = smooth(.004, -.020, z+.10*(x-.03)+.004*np.sin(x*140))*smooth(-.062, -.020, x)
    color = over(color, (.56, .070, .016), red)
    color = over(color, (.055, .055, .055), smooth(.078, .096, x)*smooth(-.012, .012, z)*.8)
    return over(color, (.045, .048, .050), smooth(-.074, -.090, x)*.7)


def piranha_fins(fin: str, u: Array) -> Array:
    if fin in {"anal", "pelvic", "pectoral"}:
        return over(tone((.52, .075, .020), u), (.16, .040, .025), smooth(.55, 1., u))
    if fin == "caudal":
        return over(tone((.115, .115, .115), u), (.022, .022, .022), smooth(.45, .75, u))
    return over(tone((.085, .090, .092), u), (.030, .030, .032), smooth(.5, 1., u))


PIRANHA = FishPlan(
    "Red-bellied piranha",
    ((.0985, 0, .000, .0030, .0040, .0050), (.0955, 0, .001, .0085, .0100, .0130), (.088, 0, .0025, .0125, .0185, .0215), (.076, 0, .004, .0158, .0270, .0290),
     (.058, 0, .005, .0185, .0365, .0385), (.034, 0, .005, .0205, .0450, .0465), (.004, 0, .004, .0200, .0485, .0495),
     (-.026, 0, .003, .0170, .0440, .0440), (-.050, 0, .003, .0122, .0320, .0310), (-.069, 0, .003, .0080, .0195, .0185),
     (-.083, 0, .003, .0055, .0130, .0130), (-.092, 0, .003, .0030, .0135, .0135)),
    .235, (.0735, .0150, .0090, .0068), (.46, .10, .030), (.046, .040), .0021, .55, piranha_paint, piranha_fins,
    (((.014, 0, .050), (-.012, 0, .049), (-.036, 0, .040)), ((-.006, 0, .086), (-.034, 0, .074), (-.056, 0, .052)), 15),
    (((-.022, 0, -.041), (-.050, 0, -.027), (-.078, 0, -.012)), ((-.034, 0, -.068), (-.066, 0, -.049), (-.093, 0, -.026)), 24),
    (((-.086, 0, .0150), (-.090, 0, .003), (-.086, 0, -.0090)), ((-.136, 0, .046), (-.114, 0, .003), (-.136, 0, -.040)), 20),
    (.044, .0190, -.020, .037), (.010, .0060, -.044, .022), True)


def tang_paint(x: Array, y: Array, z: Array) -> Array:
    ring = np.hypot((x+.012)/.062, (z-.016)/.026)
    palette = np.maximum(smooth(1.02, .94, ring)*smooth(.50, .58, ring), smooth(1.05, .95, np.hypot((x-.040)/.036, (z-.024)/.010)))
    color = over(tone((.012, .062, .42), x), (.006, .008, .024), palette)
    return over(color, (.72, .50, .015), smooth(-.076, -.088, x))


def tang_fins(fin: str, u: Array) -> Array:
    base = (.72, .50, .015) if fin in {"caudal", "pectoral"} else (.012, .060, .40)
    return over(tone(base, u), (.008, .010, .030), smooth(.80, 1., u))


TANG = FishPlan(
    "Blue surgeonfish",
    ((.0980, 0, -.004, .0020, .0030, .0030), (.092, 0, -.003, .0055, .0085, .0080), (.080, 0, .000, .0095, .0200, .0175), (.062, 0, .003, .0125, .0330, .0300),
     (.036, 0, .004, .0145, .0425, .0415), (.004, 0, .004, .0145, .0455, .0450), (-.028, 0, .003, .0120, .0400, .0390),
     (-.054, 0, .002, .0085, .0275, .0265), (-.073, 0, .002, .0055, .0145, .0140), (-.086, 0, .002, .0040, .0085, .0085), (-.094, 0, .002, .0022, .0095, .0095)),
    .235, (.070, .0112, .0140, .0056), (.10, .055, .022), (.050, .032), .0011, .12, tang_paint, tang_fins,
    (((.058, 0, .032), (.005, 0, .048), (-.070, 0, .016)), ((.044, 0, .046), (-.006, 0, .070), (-.086, 0, .036)), 34),
    (((.012, 0, -.040), (-.030, 0, -.035), (-.070, 0, -.012)), ((.000, 0, -.056), (-.044, 0, -.056), (-.086, 0, -.030)), 26),
    (((-.088, 0, .0105), (-.092, 0, .002), (-.088, 0, -.0065)), ((-.132, 0, .042), (-.114, 0, .002), (-.132, 0, -.038)), 18),
    (.044, .0135, -.004, .034), (.030, .0050, -.039, .020))


def coral_paint(x: Array, y: Array, z: Array) -> Array:
    color = over(tone((.70, .70, .60), x), (.76, .47, .020), smooth(.004, .022, z+.18*x))
    for at in (.070, .020, -.040):
        color = over(color, (.016, .015, .015), smooth(.0070, .0045, np.abs(x-at-.10*(z-.01))))
    return over(color, (.70, .42, .02), smooth(-.078, -.088, x))


def coral_fins(fin: str, u: Array) -> Array:
    if fin == "pectoral":
        return tone((.55, .52, .42), u)
    return over(tone((.72, .43, .020), u), (.030, .025, .020), smooth(.70, .80, u)*smooth(.93, .86, u))


BUTTERFLYFISH = FishPlan(
    "Banded butterflyfish",
    ((.1080, 0, -.007, .0018, .0022, .0022), (.100, 0, -.006, .0038, .0050, .0048), (.088, 0, -.004, .0070, .0130, .0110), (.070, 0, .000, .0105, .0290, .0250),
     (.044, 0, .004, .0130, .0440, .0420), (.010, 0, .005, .0130, .0500, .0490), (-.026, 0, .004, .0108, .0450, .0440),
     (-.054, 0, .002, .0075, .0300, .0290), (-.072, 0, .001, .0050, .0150, .0145), (-.084, 0, .001, .0038, .0095, .0095), (-.090, 0, .001, .0020, .0105, .0105)),
    .220, (.074, .0098, .0085, .0060), (.20, .12, .035), (.052, .030), .0024, .15, coral_paint, coral_fins,
    (((.044, 0, .045), (-.012, 0, .050), (-.066, 0, .018)), ((.030, 0, .066), (-.036, 0, .078), (-.082, 0, .036)), 26),
    (((.000, 0, -.044), (-.034, 0, -.038), (-.066, 0, -.016)), ((-.016, 0, -.066), (-.052, 0, -.066), (-.082, 0, -.034)), 20),
    (((-.085, 0, .0105), (-.088, 0, .001), (-.085, 0, -.0085)), ((-.114, 0, .021), (-.112, 0, .001), (-.114, 0, -.019)), 16),
    (.044, .0125, -.006, .032), (.030, .0045, -.042, .024))


class Fish(Swimmer):
    """A deep-bodied fish about 0.24 m long, with rayed fins, gill covers and a working jaw."""

    def __init__(self, plan: FishPlan, seed: int = 0):
        super().__init__(plan.name, plan.body[0][0], plan.length)
        self.plan = plan
        rng = np.random.default_rng(seed)
        body = sweep(plan.body, 150, 76, power=1.85)
        points = body.points
        x, y, z = points.T
        gill_x, gill_r = plan.gill
        curve = np.sqrt((x-gill_x-gill_r*.55)**2+((z-.002)*.80)**2)
        cover = smooth(gill_r*1.06, gill_r*.93, curve)*smooth(gill_x+gill_r*1.3, gill_x+gill_r*.6, x)
        points[:, 1] *= 1+.055*cover*np.abs(np.sin(np.arctan2(y, z)))
        self.cover = smooth(gill_r*.50, gill_r*.98, curve)*cover
        paint = plan.paint(x, y, z)
        rim = smooth(.0022, .0006, np.abs(curve-gill_r))*(x < gill_x+gill_r*.4)*(np.abs(z) < gill_r*.95)
        paint = over(paint, (.03, .022, .02), rim*.85)*(1+rng.normal(0, .06))
        skin = bpy.data.materials.get(f"{plan.name} scales") or scaly(f"{plan.name} scales", plan.scale, metal=plan.metal, rough=.30, speckle=.65 if plan.teeth else 0.)
        bare = smooth(gill_x+gill_r*.10, gill_x+gill_r*.30, x)
        flank = build(plan.name, body, [skin], parent=self.root, tint=paint)
        store(flank.data, "bare", "FLOAT", "POINT", "value", bare)
        self.add(flank, points, self._breathe)
        for fin, (base, tips, rays) in (("dorsal", plan.dorsal), ("anal", plan.anal), ("caudal", plan.caudal)):
            self._fin(fin, rayed(base, tips, rays), rays)
        if plan.teeth:
            self._fin("adipose", rayed(((-.052, 0, .031), (-.066, 0, .022)), ((-.063, 0, .041), (-.074, 0, .031)), 5, ripple=.0003), 5)
        for fin, (ax, ay, az, size) in (("pectoral", plan.pectoral), ("pelvic", plan.pelvic)):
            for side in (-1, 1):
                shape = rayed(((ax, side*ay, az+size*.16), (ax+size*.02, side*ay, az), (ax-size*.02, side*ay, az-size*.12)),
                              ((ax-size*.90, side*(ay+size*.10), az-size*.02), (ax-size*.80, side*(ay+size*.14), az-size*.42),
                               (ax-size*.28, side*(ay+size*.10), az-size*.46)), 11, ripple=.0003)
                self._fin(fin, shape, 11, self._paddle(np.array([ax, side*ay, az]), side, 1. if fin == "pectoral" else .4))
        ex, ey, ez, er = plan.eye
        for side in (-1, 1):
            made = eye(f"{plan.name} eye", (ex, side*(ey-er*.52), ez), er, side, iris=plan.iris, pupil=.46, tilt=(.16, .02), parent=self.root)
            self.fix(made)
        self._mouth()
        self.swim(0)

    def _fin(self, name: str, shape: Shape, rays: int, move: Callable[[Array], Array] | None = None) -> None:
        plan = self.plan
        label = f"{plan.name} {name} fin"
        mat = bpy.data.materials.get(label) or membrane(label, rays)
        self.add(build(label, shape, [mat], parent=self.root, tint=plan.fin_paint(name, shape.uv[:, 0])), shape.points, move)

    def _breathe(self, points: Array) -> Array:
        if not self.breath:
            return points
        moved = points.copy()
        moved[:, 1] *= 1+.10*self.breath*self.cover
        return moved

    def _paddle(self, base: Array, side: int, share: float) -> Callable[[Array], Array]:
        def move(points: Array) -> Array:
            swing = Matrix.Rotation(-side*(.30+.55*self.flap)*share, 3, "Z") @ Matrix.Rotation(side*.45*self.flap*share, 3, "X")
            return (points-base) @ np.array(swing).T+base
        return move

    def _mouth(self) -> None:
        plan = self.plan
        nose, _, z, *_ = plan.body[0]
        dark, _, _ = surface(f"{plan.name} mouth", Base_Color=(.10, .018, .014), Roughness=.35, Coat_Weight=.5)
        lip = bpy.data.materials.get(f"{plan.name} lip")
        if lip is None:
            lip, tree, shader = surface(f"{plan.name} lip", Roughness=.42, Metallic=.3, Coat_Weight=.45, Coat_Roughness=.16)
            rest = attribute(tree, "rest", "Vector")
            pores = grain(tree, rest, 900., 3.)
            wire(tree, blend(tree, .5, attribute(tree, "tint"), grain(tree, rest, 150., 4.), "OVERLAY"), shader, "Base Color")
            bump(tree, shader, pores, .0005)
        if not plan.teeth:
            small = join([ball((nose-.001, 0, z+.0012), (.0030, .0024, .0013)), ball((nose-.002, 0, z-.0014), (.0030, .0022, .0012))])
            tint = plan.paint(small.points[:, 0]*0+nose-.004, small.points[:, 1], small.points[:, 2])*.7
            self.add(build("Fish lips", small, [lip], parent=self.root, tint=tint), small.points)
            return
        ivory, _, _ = surface("Fish teeth", Base_Color=(.74, .70, .58), Roughness=.22, Coat_Weight=.6, Subsurface_Weight=.1)
        hinge = np.array([.0700, 0, -.0065])

        def drop(points: Array) -> Array:
            turn = np.array(Matrix.Rotation(.50*self.gape, 3, "Y"))
            return (points-hinge) @ turn.T+hinge

        def arch(front: float, back: float, wide: float, level: float, count: int) -> Array:
            a = np.linspace(-1.35, 1.35, count)
            return np.stack((back+(front-back)*np.cos(a), wide*np.sin(a)/sin(1.35), np.full(count, level)), 1)

        # The heavy lower jaw juts past the upper one.
        jaw = sweep([(.0520, 0, -.0170, .0060, .0030, .0130), (.0640, 0, -.0150, .0128, .0062, .0158), (.0745, 0, -.0125, .0150, .0072, .0152),
                     (.0850, 0, -.0095, .0128, .0064, .0130), (.0935, 0, -.0070, .0094, .0048, .0104), (.0985, 0, -.0056, .0052, .0032, .0068),
                     (.1003, 0, -.0054, .0020, .0016, .0030)], 60, 40)
        x, y, z = jaw.points.T
        # Grey skin on the lip and the point of the chin, the red of the throat behind.
        gum = np.maximum(smooth(.078, .098, x)*.9, smooth(-.0105, -.0065, z)*.8)
        tint = over(plan.paint(x-.012, y, z), (.050, .054, .056), gum)
        self.add(build("Piranha jaw", jaw, [lip], parent=self.root, tint=tint), jaw.points, drop)
        inside = ball((.0820, 0, -.0060), (.0125, .0090, .0065))
        self.add(build("Piranha gape", inside, [dark], parent=self.root), inside.points)
        for below, line in ((False, arch(.0955, .0790, .0092, -.0020, 13)), (True, arch(.0982, .0790, .0098, -.0036, 13))):
            fangs = []
            for k, at in enumerate(line):
                size = .0036*(1-.35*abs(k-6)/6)
                way = 1 if below else -1
                along = unit((line[min(k+1, 12)]-line[max(k-1, 0)])[None])[0]
                out = np.cross(along, [0, 0, 1.])
                u = np.linspace(0, 1, 6)
                rows = [np.stack([at+along*(.00085*c*(1-t)**.8)+out*(.00035*s*(1-t))+np.array([0, 0, way*(size*t-.0008)]) for c, s in
                                  ((1, 0), (.7, .7), (0, 1), (-.7, .7), (-1, 0), (-.7, -.7), (0, -1), (.7, -.7), (1, 0))]) for t in u]
                fangs.append(sheet(np.array(rows)))
            shape = join(fangs)
            self.add(build("Piranha teeth", shape, [ivory], parent=self.root), shape.points, drop if below else None)


def piranha(seed: int = 0) -> Fish:
    """Red-bellied piranha. Scale the root for other sizes."""
    return Fish(PIRANHA, seed)


def reef_fish(kind: str = "tang", seed: int = 0) -> Fish:
    """Kind is "tang" for a blue surgeonfish or "butterfly" for a banded butterflyfish."""
    return Fish({"tang": TANG, "butterfly": BUTTERFLYFISH}[kind], seed)


class Shark(Swimmer):
    """Blacktip shark, 2.4 m long. Its back is 0.17 m and its dorsal tip 0.43 m above the origin."""

    BODY = ((1.150, 0, .016, .012, .009, .008), (1.125, 0, .016, .058, .030, .022), (1.060, 0, .014, .104, .058, .044), (.950, 0, .010, .138, .088, .080),
            (.800, 0, .004, .164, .120, .122), (.600, 0, .000, .183, .148, .156), (.400, 0, .000, .192, .166, .172), (.150, 0, .000, .186, .170, .168),
            (-.100, 0, .004, .164, .150, .144), (-.350, 0, .012, .126, .118, .110), (-.600, 0, .022, .082, .080, .073), (-.780, 0, .030, .051, .053, .046),
            (-.880, 0, .036, .040, .042, .035), (-.960, 0, .046, .024, .038, .032), (-1.030, 0, .066, .008, .024, .022))

    def __init__(self) -> None:
        super().__init__("Blacktip shark", 1.15, 2.45)
        hide = self._hide()
        body = sweep(self.BODY, 130, 72, power=2.05)
        self._skin("Shark body", body, hide)
        fins = {
            "dorsal": foil(((.430, 0, .150), (.330, 0, .262), (.215, 0, .360), (.120, 0, .418), (.092, 0, .428)),
                           ((.130, 0, .155), (.128, 0, .215), (.105, 0, .300), (.082, 0, .385), (.080, 0, .424)), (.12, .10, .08, .06)),
            "dorsal tip": foil(((.170, 0, .158), (.120, 0, .186), (.052, 0, .196)), ((.110, 0, .160), (.080, 0, .176), (.044, 0, .190)), (.10, .06, .04), spans=10),
            "second dorsal": foil(((-.560, 0, .088), (-.610, 0, .125), (-.655, 0, .150)), ((-.660, 0, .078), (-.675, 0, .108), (-.700, 0, .138)), (.10, .06, .04), spans=12),
            "anal": foil(((-.570, 0, -.045), (-.625, 0, -.090), (-.680, 0, -.128)), ((-.680, 0, -.022), (-.692, 0, -.064), (-.725, 0, -.112)), (.10, .06, .04), spans=12),
            "upper tail": foil(((-.900, 0, .062), (-1.010, 0, .150), (-1.140, 0, .290), (-1.255, 0, .420), (-1.300, 0, .462)),
                               ((-.985, 0, .020), (-1.090, 0, .095), (-1.205, 0, .255), (-1.300, 0, .405), (-1.312, 0, .455)), (.16, .09, .06, .04)),
            "lower tail": foil(((-.890, 0, .020), (-.960, 0, -.080), (-1.035, 0, -.170), (-1.062, 0, -.196)),
                               ((-1.030, 0, .070), (-1.050, 0, -.020), (-1.066, 0, -.120), (-1.072, 0, -.190)), (.14, .09, .06, .04)),
        }
        for name, shape in fins.items():
            self._skin(f"Shark {name}", shape, hide)
        for side in (-1, 1):
            pectoral = foil(((.620, side*.130, -.070), (.500, side*.300, -.118), (.350, side*.480, -.168), (.225, side*.585, -.198), (.190, side*.605, -.204)),
                            ((.350, side*.130, -.090), (.315, side*.240, -.115), (.240, side*.400, -.155), (.178, side*.555, -.194), (.172, side*.602, -.204)),
                            (.10, .09, .07, .05))
            base = np.array([.48, side*.13, -.075])

            def lift(points: Array, base: Array = base, side: int = side) -> Array:
                return (points-base) @ np.array(Matrix.Rotation(side*(.10*self.flap), 3, "X")).T+base

            self._skin("Shark pectoral", pectoral, hide, lift)
            pelvic = foil(((-.260, side*.060, -.100), (-.330, side*.120, -.140), (-.385, side*.150, -.160)),
                          ((-.390, side*.040, -.082), (-.400, side*.090, -.116), (-.410, side*.140, -.156)), (.09, .06, .04), spans=12)
            self._skin("Shark pelvic", pelvic, hide)
            self.fix(eye("Shark eye", (.982, side*.112, .030), .0165, side, iris=(.33, .31, .21), pupil=.55, slit=.55, tilt=(.12, .02), parent=self.root))
        self._maw()
        self.swim(0)

    @staticmethod
    def _tint(name: str, points: Array, uv: Array) -> Array:
        x, _, z = points.T
        back, belly = (.090, .098, .100), (.60, .60, .56)
        line = -.018+.018*np.sin(x*7.5+.5)+.008*np.sin(x*21)-.05*smooth(.8, 1.1, x)*0
        color = over(tone(belly, x), back, smooth(line-.030, line+.030, z))
        if name != "Shark body":
            index = np.arange(len(x))
            partner = np.where(index < len(x)-2, index//20*20+(20-index % 20) % 20, index)
            under = z < z[partner]-1e-5
            top = 1. if "pectoral" in name or "pelvic" in name else .0
            color = over(tone((.115, .122, .122), x), belly, top*under*.9)
            limit = .74 if "pelvic" in name or "anal" in name else .80
            color = over(color, (.012, .012, .013), smooth(limit-.05, limit+.03, uv[:, 0])*("dorsal tip" not in name))
        return color

    def _skin(self, name: str, shape: Shape, mat: bpy.types.Material, move: Callable[[Array], Array] | None = None) -> None:
        self.add(build(name, shape, [mat], parent=self.root, tint=self._tint(name, shape.points, shape.uv)), shape.points, move)

    @staticmethod
    def _hide() -> bpy.types.Material:
        """Satin skin roughened by denticles, with five gill slits ahead of the pectorals."""
        mat, tree, shader = surface("Shark skin", Roughness=.36, Coat_Weight=.55, Coat_Roughness=.14, Coat_IOR=1.36, Subsurface_Weight=.05)
        rest = attribute(tree, "rest", "Vector")
        parts = node(tree, "SeparateXYZ", {0: rest})
        x, z = parts.outputs[0], parts.outputs[2]
        bow = calc(tree, "MULTIPLY", calc(tree, "POWER", calc(tree, "ADD", z, .010), 2.), 2.2)
        along = calc(tree, "DIVIDE", calc(tree, "SUBTRACT", calc(tree, "ADD", x, bow), .625), .034)
        part = calc(tree, "ABSOLUTE", calc(tree, "SUBTRACT", calc(tree, "FRACT", along), .5))
        slit = calc(tree, "SUBTRACT", 1., smoothing(tree, part, .03, .11))
        for value, low, high in ((along, .0, .02), (along, 5., 4.98), (z, -.105, -.080), (z, .062, .040)):
            slit = calc(tree, "MULTIPLY", slit, smoothing(tree, value, low, high))
        rough = grain(tree, rest, 5., 7., .62)
        fine = grain(tree, stretch(tree, rest, (190, 420, 420)), 1., 3.)
        color = blend(tree, .45, attribute(tree, "tint"), rough, "OVERLAY")
        scars = ramp(tree, grain(tree, stretch(tree, rest, (3, 14, 26)), 1., 6., .7), ((.66, (0, 0, 0)), (.72, (1, 1, 1))))
        color = blend(tree, calc(tree, "MULTIPLY", scars, .16), color, (.42, .42, .39))
        color = blend(tree, slit, color, (.016, .012, .012))
        wire(tree, color, shader, "Base Color")
        bump(tree, shader, calc(tree, "SUBTRACT", calc(tree, "MULTIPLY", fine, .10), slit), .009, .8)
        return mat

    def _maw(self) -> None:
        dark, _, _ = surface("Shark mouth", Base_Color=(.05, .012, .010), Roughness=.4)
        ivory, _, _ = surface("Shark teeth", Base_Color=(.76, .74, .66), Roughness=.25, Coat_Weight=.4)
        a = np.linspace(-1.25, 1.25, 29)
        x, y = .845+.150*np.cos(a), .098*np.sin(a)/sin(1.25)
        rows = spline(self.BODY[::-1], 0, at=x)
        line = np.stack((x, y, rows[:, 2]-rows[:, 5]*np.sqrt(1-np.clip(y/rows[:, 3], -1, 1)**2)+.002), 1)
        lips = limb([tuple(p) for p in line], [.0065]*29, count=70, sides=8, up=(0, 0, 1))
        self.add(build("Shark mouth", lips, [dark], parent=self.root), lips.points)
        teeth = join([limb([p+np.array([0, 0, .002]), p+np.array([.003, 0, -.016])], [.0058, .0004], count=5, sides=6) for p in line[2:-2]])
        self.add(build("Shark teeth", teeth, [ivory], parent=self.root), teeth.points)
        nostril = [limb([(1.075, side*.058, -.022), (1.062, side*.074, -.020)], [.005, .004], count=6, sides=8) for side in (-1, 1)]
        shape = join(nostril)
        self.add(build("Shark nostrils", shape, [dark], parent=self.root), shape.points)


def shark() -> Shark:
    return Shark()


