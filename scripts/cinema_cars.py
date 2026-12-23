"""Road vehicles for the film takes: an open 1950s tourer, a saloon and a delivery van.

    car = convertible((.02, .19, .20), (.72, .66, .52))   # body and accent colours, linear RGB
    car.root.location = (x, y, ground)                     # +X is the nose, +Y the driver's side
    car.drive(metres, steer=.1, pitch=0, roll=0)           # rolls and steers the wheels, tips the body
    car.driver, car.passenger                              # hip points
    car.eye_driver, car.eye_passenger                      # eye points
    car.wheel_l, car.wheel_r, car.pedals                   # steering-wheel grips and pedals

Grips follow the hand rule of cinema_craft: Y runs along the rim toward the thumb, Z leaves the palm.
Left-hand drive, closed doors, no badges. ``steer`` is the road-wheel angle in radians, positive left.
"""

import itertools
from dataclasses import dataclass, field
from math import cos, pi, radians, sin, tau
from typing import Any

import bpy
import numpy as np
from cinema_craft import (
    Array,
    Color,
    Part,
    Shader,
    Val,
    cloth,
    dial,
    empty,
    glass,
    lacquer,
    leather,
    lens,
    metal,
    picture,
    printed,
    rubber,
    smooth_path,
)
from mathutils import Matrix, Vector

ROLL = .335  # Rolling radius of the tyre in metres.
AXLE = 1.36
TRACK = .715


def basis(count: int, t: Array) -> Array:
    """Clamped uniform cubic B-spline weights for ``count`` control points at 0..1."""
    inner = np.linspace(0, 1, count - 2)
    knots = np.concatenate((np.zeros(3), inner, np.ones(3)))
    t = np.clip(np.asarray(t, float), 0, 1 - 1e-9)
    weight = ((t[:, None] >= knots[None, :-1]) & (t[:, None] < knots[None, 1:])).astype(float)
    for degree in range(1, 4):
        left, right = knots[:-degree - 1], knots[degree + 1:]
        with np.errstate(divide="ignore", invalid="ignore"):
            a = (t[:, None] - left[None, :]) / (knots[degree:-1] - left)[None]
            b = (right[None, :] - t[:, None]) / (right - knots[1:len(knots) - degree])[None]
        a, b = np.nan_to_num(a, nan=0, posinf=0, neginf=0), np.nan_to_num(b, nan=0, posinf=0, neginf=0)
        weight = a * weight[:, :-1] + b * weight[:, 1:]
    return weight


@dataclass
class Shell:
    """Symmetric car body as a cubic B-spline surface over a control net of half sections."""

    net: Array  # (stations, 2 * half - 1, 3), starboard sill over the centre line to the port sill.

    @classmethod
    def from_half(cls, stations: list[tuple[float, list[tuple[float, float]]]], bow: float, stern: float) -> "Shell":
        rows = []
        for x, half in stations:
            # The ends curve back toward the corners in plan view.
            ends = bow * np.clip((x - 1.7) / .45, 0, 1), stern * np.clip((-1.9 - x) / .4, 0, 1)
            points = [(x - ends[0] * (y / .85) ** 2.2 + ends[1] * (y / .85) ** 2.2, y, z) for y, z in half]
            rows.append([(a, -b, c) for a, b, c in points] + points[-2::-1])
        return cls(np.array(rows, float))

    def at(self, u: Any, v: Any) -> Array:
        """Points at paired parameters: u runs nose to tail, v from starboard sill to port sill."""
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        a, b = basis(self.net.shape[0], u.reshape(-1)), basis(self.net.shape[1], v.reshape(-1))
        return np.einsum("ki,kj,ijc->kc", a, b, self.net).reshape(*u.shape, 3)

    def grid(self, u: Array, v: Array) -> Array:
        return np.einsum("ai,bj,ijc->abc", basis(self.net.shape[0], u), basis(self.net.shape[1], v), self.net)

    def normal(self, u: Any, v: Any) -> Array:
        e = 2e-4
        n = np.cross(self.at(u, np.add(v, e)) - self.at(u, np.subtract(v, e)), self.at(np.add(u, e), v) - self.at(np.subtract(u, e), v))
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)

    def u_of(self, x: float, v: float) -> float:
        """Station parameter at a given x, for the long run of the body behind the nose."""
        u = np.linspace(.12, .90, 900)
        return float(np.interp(-x, -self.at(u, np.full_like(u, v))[:, 0], u))


def trimmed(points: Array, uv: Array, inside: Any, snap: Any, zone: Array) -> tuple[Array, Array, Array, Array]:
    """Cut a hole in a dense grid: drop cells inside it and pull the edge cells onto its outline.

    ``inside`` tests an array of points, ``snap`` moves them onto the outline and ``zone`` limits the
    vertices considered. Returns vertices, quads, corner UVs and the indices of the outline.
    """
    rows, cols = points.shape[:2]
    p = points.reshape(-1, 3).copy()
    hole = inside(p) & zone.reshape(-1)
    i, j = (a.reshape(-1) for a in np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij"))
    quads = np.stack((i * cols + j, (i + 1) * cols + j, (i + 1) * cols + j + 1, i * cols + j + 1), 1)
    keep = ~hole[quads].all(1)
    quads = quads[keep]
    used = np.unique(quads)
    edge = used[hole[used]]
    p[edge] = snap(p[edge])
    return p, quads, uv.reshape(-1, 2)[quads], edge


def _box_line(s: Shader, u: Val, v: Val, center: tuple[float, float], half: tuple[float, float], round_: float) -> Val:
    """Distance from the outline of a rounded rectangle."""
    a = abs(u - center[0]) - (half[0] - round_)
    b = abs(v - center[1]) - (half[1] - round_)
    outer = (a.max(0.) * a.max(0.) + b.max(0.) * b.max(0.)).sqrt()
    return abs(outer + a.max(b).min(0.) - round_)


def body_paint(name: str, base: Color, accent: Color, *, two_tone: Any = None, lines: Any = None) -> bpy.types.Material:
    """Deep cellulose enamel under clear lacquer, with shut lines and road dust."""
    s = Shader(name)
    p = s.coord()
    x, y, z = s.xyz(p)
    color: Any = base
    if two_tone is not None:
        color = s.mix(two_tone(s, x, abs(y), z).step(.49, .51), base, accent)
    broad, fine = s.noise(p, 2.2, 4), s.noise(p, 45, 6, .65)
    dust = (z.step(.62, .20) * .5 + .06) * (fine * .8 + broad * .5).step(.35, .95)
    color = s.mix(dust, color, (.30, .25, .18))
    relief: Any = s.noise(p, 150, 2) * .010
    gap: Any = 0.
    if lines is not None:
        near = lines(s, x, abs(y), z)
        gap = near.step(.0026, .0018)
        relief = relief - near.step(.0052, .0012) * 1.6
        color = s.mix(gap, color, (.006, .006, .006))
    # Fine wash marks catch the sun around its reflection.
    swirl = s.noise(s.scale(p, (1., 1., 1.)), 520, 2, .8)
    return s.finish(s.principled(
        base_color=color, roughness=.34 + dust * .4 + gap * .5, specular_ior_level=.4,
        coat_weight=(1 - dust * .8) * (1 - gap), coat_roughness=.018 + swirl * .035 + dust * .25, coat_ior=1.52,
        normal=s.bump(relief), coat_normal=s.bump(relief + swirl * .004)))


def number_plate(words: str) -> bpy.types.Image:
    """Black pressed characters on an ivory plate."""
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (512, 172), (222, 214, 188))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 503, 163), 18, outline=(24, 24, 26), width=6)
    # The render machines lack the condensed cut of this face, so the plain one is squeezed to its width.
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 104)
    left, top, right, bottom = font.getbbox(words)
    text = Image.new("L", (int(right - left), int(bottom - top)))
    ImageDraw.Draw(text).text((-left, -top), words, font=font, fill=255)
    text = text.resize((round(text.width * .9), text.height))
    image.paste((24, 24, 26), (256 - text.width // 2, 86 - text.height // 2), text)
    return picture(f"Number plate {words}", np.asarray(image))


def car_materials(body: Color, accent: Color, trim: Color) -> dict[str, bpy.types.Material]:
    pale = (.62, .57, .46)
    return {
        "chrome": metal("Bright chromium", (.66, .67, .68), .035, dirt=.10),
        "steel": metal("Satin steel", (.42, .42, .42), .30),
        "black": lacquer("Black underseal", (.010, .010, .010), .75),
        "rubber": rubber("Road tyre", amount=.35),
        "wall": rubber("Whitewall", (.60, .57, .50), (.36, .29, .20), .30),
        "seal": lacquer("Black rubber seal", (.012, .012, .012), .5),
        "glass": glass("Laminated windscreen", (.90, .955, .925), scratches=.35, dust=.035, ior=1.52),
        "lamp": lens("Lamp lens", (.6, .6, .6)),
        "clear": glass("Headlamp glass", (.93, .95, .95), scratches=.2, dust=.03, ior=1.52),
        "red lamp": lacquer("Ruby lamp glass", (.33, .006, .004), .06),
        "amber": lacquer("Amber lamp glass", (.55, .16, .005), .06),
        "hide": leather("Seat hide", trim, wear=.35),
        "pale hide": leather("Seat piping hide", pale, wear=.25),
        "pad": leather("Dashboard vinyl", (trim[0] * .5, trim[1] * .5, trim[2] * .5), wear=.2, grain=950.),
        "dash": body_paint("Dashboard enamel", body, accent),
        "carpet": cloth("Loop carpet", (trim[0] * .6 + .01, trim[1] * .6 + .01, trim[2] * .6 + .01), thread=.004, fuzz=.8),
        "ivory": lacquer("Ivory plastic", (.66, .58, .42), .16),
        "body": body_paint("Accent enamel", accent, accent),
        "mirror": metal("Mirror glass", (.92, .93, .93), .004, dirt=.04),
        "plate": printed("Number plate", number_plate("HI 57\u00b7204"), alpha=False),
        "hood": cloth("Folded hood canvas", (.40, .35, .25), thread=.0018),
    }


@dataclass
class Car:
    """Rolling parts, seat points and hand holds."""

    root: bpy.types.Object
    body: bpy.types.Object
    materials: dict[str, bpy.types.Material]
    knuckles: list[tuple[bpy.types.Object, bool]] = field(default_factory=list)
    rollers: list[bpy.types.Object] = field(default_factory=list)
    points: dict[str, bpy.types.Object] = field(default_factory=dict)
    rim: bpy.types.Object | None = None

    def __getattr__(self, name: str) -> bpy.types.Object:
        points = self.__dict__.get("points", {})
        if name in points:
            return points[name]
        raise AttributeError(name)

    def drive(self, metres: float, *, steer: float = 0., pitch: float = 0., roll: float = 0., heave: float = 0.) -> None:
        """Set the distance rolled, the road-wheel angle and the lean of the sprung body in radians."""
        for knuckle, front in self.knuckles:
            knuckle.rotation_euler.z = steer if front else 0.
        for roller in self.rollers:
            roller.rotation_euler.y = metres / ROLL
        self.body.rotation_euler = (roll, pitch, 0)
        self.body.location.z = heave
        if self.rim is not None:
            self.rim.rotation_euler.x = -steer * 13.


def road_wheel(car: Car, x: float, y: float, *, front: bool, cap: str = "body", wall: bool = True) -> None:
    """Crossply tyre on a pressed-steel wheel with a chromed cap."""
    mats = car.materials
    side = 1 if y > 0 else -1
    knuckle = empty("Wheel hub", car.root, Matrix.Translation((x, y, ROLL)))
    part = Part("Road wheel", knuckle)
    out = Matrix.Rotation(side * pi / 2, 4, "Z")  # Local X points away from the car.
    n = 180
    ang = np.arange(n) * tau / n
    outline = np.array([(-.064, .200), (-.078, .222), (-.086, .262), (-.080, .298), (-.066, .321), (-.052, .3325), (0, .3365), (.052, .3325),
                        (.066, .321), (.080, .298), (.086, .262), (.078, .222), (.064, .200)])
    path = smooth_path(np.column_stack((outline, np.zeros(len(outline)))), 5)[:, :2]
    zig = .003 * np.sin(ang * 90)
    rib = np.abs((path[:, 0][:, None] + zig + .2) / .0235 % 1 - .5)
    tread = np.abs(path[:, 0]) < .056
    rr = path[:, 1][:, None] - .0065 * (rib < .13) * tread[:, None] - .004 * ((np.arange(n) % 3 == 0) & (np.abs(np.abs(path[:, 0]) - .060) < .009)[:, None])
    ring = np.stack((np.repeat(path[:, :1], n, 1), rr * np.cos(ang), rr * np.sin(ang)), 2)
    band = np.flatnonzero((path[:, 0] > 0) & (path[:, 1] > .216) & (path[:, 1] < .284) & (np.arange(len(path)) > len(path) // 2))
    lo, hi = band[0], band[-1]
    for mat, piece in ((mats["rubber"], ring[:lo + 1]), (mats["wall"] if wall else mats["rubber"], ring[lo:hi + 1]), (mats["rubber"], ring[hi:])):
        part.grid(mat, piece, wrap=True, flip=True, matrix=out)
    rim = ((.030, .001), (.030, .13), (.044, .150), (.040, .168), (.052, .186), (.066, .194), (.072, .203), (.066, .207), (.058, .2045))
    part.lathe(mats[cap] if cap in mats else mats["steel"], rim[1:][::-1], 72, out)
    part.lathe(mats["chrome"], ((.054, .192), (.071, .2035), (.075, .199), (.070, .1925), (.056, .184))[::-1], 72, out)
    part.lathe(mats["chrome"], [(.040, .137), (.058, .132), (.068, .120), (.070, .100), (.066, .082), (.072, .066), (.084, .040), (.088, .020), (.089, .0)][::-1], 72, out)
    part.lathe(mats["black"], ((-.05, .0), (-.05, .20), (.02, .19)), 48, out)
    for k in range(10):
        spot = out @ Matrix.Translation((.0415, .160 * cos(k * tau / 10), .160 * sin(k * tau / 10)))
        part.lathe(mats["black"], ((.0, .0095), (.0015, .0095), (.0016, 0)), 12, spot)
    roller = part.finish(38)
    car.knuckles.append((knuckle, front))
    car.rollers.append(roller)


def _sections() -> list[tuple[float, list[tuple[float, float]]]]:
    """Half sections from the inner sill over the wing to the centre line."""
    mouth = [(.34, .435), (.45, .435), (.565, .46), (.605, .535), (.590, .605), (.545, .650), (.46, .668), (.36, .672), (.25, .676), (.13, .680), (0, .682)]
    return [
        (2.060, [(y * .97, .555 + (z - .555) * .94) for y, z in mouth]),
        (2.215, [(y * .97, .555 + (z - .555) * .94) for y, z in mouth]),
        (2.262, mouth),
        (2.285, [(.50, .36), (.60, .36), (.71, .40), (.755, .53), (.750, .66), (.725, .755), (.640, .800), (.47, .775), (.33, .780), (.17, .790), (0, .793)]),
        (2.185, [(.62, .31), (.72, .31), (.815, .39), (.855, .54), (.852, .70), (.825, .810), (.725, .872), (.56, .830), (.40, .846), (.20, .862), (0, .868)]),
        (1.88, [(.68, .27), (.78, .27), (.850, .38), (.885, .55), (.880, .72), (.850, .850), (.745, .912), (.58, .872), (.41, .893), (.20, .915), (0, .922)]),
        (1.36, [(.70, .24), (.80, .24), (.870, .37), (.900, .56), (.892, .73), (.860, .865), (.760, .930), (.60, .900), (.42, .930), (.20, .955), (0, .963)]),
        (.90, [(.70, .23), (.80, .23), (.875, .36), (.902, .56), (.892, .74), (.858, .875), (.765, .928), (.62, .918), (.43, .952), (.20, .975), (0, .982)]),
        (.52, [(.70, .225), (.80, .225), (.876, .36), (.902, .56), (.890, .74), (.852, .880), (.775, .925), (.64, .930), (.44, .970), (.20, .990), (0, .996)]),
        (-.05, [(.70, .225), (.80, .225), (.876, .36), (.902, .56), (.888, .74), (.848, .872), (.780, .905), (.66, .905), (.44, .930), (.20, .940), (0, .945)]),
        (-.62, [(.70, .225), (.80, .225), (.876, .36), (.902, .56), (.888, .74), (.852, .866), (.788, .905), (.67, .905), (.44, .930), (.20, .940), (0, .945)]),
        (-1.15, [(.70, .235), (.80, .235), (.878, .37), (.906, .56), (.896, .74), (.866, .880), (.802, .935), (.68, .925), (.45, .950), (.20, .968), (0, .972)]),
        (-1.66, [(.70, .25), (.80, .25), (.872, .38), (.902, .56), (.896, .74), (.872, .895), (.812, .968), (.68, .925), (.45, .930), (.20, .944), (0, .948)]),
        (-2.12, [(.68, .28), (.77, .28), (.838, .39), (.872, .56), (.870, .74), (.852, .892), (.800, .985), (.67, .885), (.45, .862), (.20, .872), (0, .875)]),
        (-2.40, [(.64, .32), (.72, .32), (.786, .41), (.822, .56), (.824, .73), (.814, .875), (.775, .972), (.64, .812), (.43, .765), (.20, .770), (0, .772)]),
        (-2.52, [(.52, .38), (.60, .38), (.668, .43), (.704, .54), (.710, .66), (.706, .765), (.682, .820), (.55, .700), (.38, .668), (.19, .668), (0, .668)]),
        (-2.53, [(.24, .46), (.28, .46), (.31, .48), (.32, .53), (.32, .58), (.31, .61), (.29, .62), (.24, .60), (.17, .59), (.09, .59), (0, .59)]),
        (-2.53, [(.0, .53)] * 11),
    ]


OPENING = (-.405, .955, .700)  # Cockpit cut: centre station, half length, half width.


def _shell(car: Car, shell: Shell, skin: bpy.types.Material, *, chrome_edge: bool = True) -> None:
    mats = car.materials
    part = Part("Coachwork", car.body)
    u, v = np.linspace(0, 1, 460), np.linspace(0, 1, 341)
    p = shell.grid(u, v)
    uv = np.stack(np.meshgrid(u, v, indexing="ij"), 2)
    arch = .392
    side = np.abs(p[..., 1]) > .58
    flat = p.copy()
    cx, half, wide = OPENING

    def oval(q: Array) -> Array:
        return np.abs((q[:, 0] - cx) / half) ** 5 + np.abs(q[:, 1] / wide) ** 5

    def to_oval(q: Array) -> Array:
        k = np.maximum(oval(q), 1e-6) ** -.2
        return np.column_stack((cx + (q[:, 0] - cx) * k, q[:, 1] * k, q[:, 2]))

    deck = p[..., 2] > .80
    verts, quads, corner, rim = trimmed(flat, uv, lambda q: oval(q) < 1, to_oval, deck)
    # Wheel arches, cut on the already trimmed mesh.
    lips = []
    for sx in (AXLE, -AXLE):
        for sy in (-1, 1):
            d = np.hypot(verts[:, 0] - sx, verts[:, 2] - ROLL - .01)
            hole = (d < arch) & side.reshape(-1) & (np.sign(verts[:, 1]) == sy) & (verts[:, 2] < .80)
            keep = ~hole[quads].all(1)
            quads, corner = quads[keep], corner[keep]
            used = np.unique(quads)
            edge = used[hole[used]]
            k = arch / np.maximum(d[edge], 1e-6)
            verts[edge, 0] = sx + (verts[edge, 0] - sx) * k
            verts[edge, 2] = ROLL + .01 + (verts[edge, 2] - ROLL - .01) * k
            lips.append((sx, sy, verts[edge]))
    part.add(skin, verts, quads[:, ::-1], corner[:, ::-1])
    for sx, sy, edge in lips:
        angle = (np.arctan2(edge[:, 2] - ROLL - .01, edge[:, 0] - sx) + pi / 2) % tau - pi / 2  # The gap in the arc faces down.
        order = np.argsort(angle)
        a, y = angle[order], edge[order, 1]
        t = np.linspace(a[0], a[-1], 90)
        # Smooth the lip so it does not repeat the grid's facets.
        y = np.polyval(np.polyfit(a, y, 6), t)
        rings = []
        for inset, r in ((-.0015, arch + .001), (.004, arch - .007), (.016, arch - .009), (.05, arch - .004), (.30, arch + .02)):
            low = -.0015 if inset < .05 else .275  # The liner stops above the sill.
            rings.append(np.column_stack((sx + r * np.cos(t), y - sy * inset, np.maximum(ROLL + .01 + r * np.sin(t), low))))
        part.grid(skin, np.array(rings[:3]), flip=sy > 0)
        part.grid(mats["black"], np.array(rings[2:]), flip=sy > 0)
        part.add(mats["black"], np.concatenate((rings[-1], [(sx, sy * .5, .275)])), [[*range(90), 90]])
    # Rolled edge and seal around the cockpit.
    edge = verts[rim]
    a = np.arctan2(edge[:, 1] / wide, (edge[:, 0] - cx) / half)
    order = np.argsort(a)
    t = np.linspace(-pi, pi, 220, endpoint=False)
    z = np.interp(t, np.concatenate((a[order] - tau, a[order], a[order] + tau)), np.tile(edge[order, 2], 3))
    z = np.convolve(np.concatenate((z[-6:], z, z[:6])), np.ones(13) / 13, "valid")
    c, s = np.cos(t), np.sin(t)
    k = (np.abs(c) ** 5 + np.abs(s) ** 5) ** -.2
    line = np.column_stack((cx + half * c * k, wide * s * k, z))
    inward = np.column_stack((-(line[:, 0] - cx) / half, -line[:, 1] / wide, np.zeros(len(line))))
    inward /= np.linalg.norm(inward, axis=1)[:, None]
    part.grid(skin, np.array([line + (0, 0, .0005), line + inward * .012 + (0, 0, .002), line + inward * .020 - (0, 0, .010), line + inward * .021 - (0, 0, .05)]), wrap=True)
    if chrome_edge:
        part.tube(mats["chrome"], line + inward * .013 + (0, 0, .004), .0065, 8, closed=True, flat=.7)
    part.finish(48)


def _trim(car: Car, shell: Shell) -> None:
    """Bright work: spears, bumpers, grille, lamps, handles, mirrors, wipers and ornament."""
    mats = car.materials
    part = Part("Bright work", car.body)
    chrome = mats["chrome"]

    def on(x: float, v: float, lift: float = 0.) -> Vector:
        u = shell.u_of(x, v)
        return Vector(shell.at(u, v) + shell.normal(u, v) * lift)

    out = 1 if shell.normal(.5, .8)[1] > 0 else -1
    for side in (-1, 1):
        def v_at(z: float, x: float, *, side: int = side) -> float:
            """Section parameter whose skin lies at height z on this flank."""
            u = shell.u_of(x, .5 + side * .3)
            v = np.linspace(.5 + side * .22, .5 + side * .47, 160)
            q = shell.at(np.full_like(v, u), v)[:, 2]
            return float(np.interp(-z, -q, v))

        def height(x: float) -> float:
            return .705 + .012 * x - .10 * np.exp(-((x + .95) / .34) ** 2)

        xs = np.linspace(1.92, -2.28, 90)
        for shift, radius in ((0., .0090),):
            strip = [on(x, v_at(height(x) + shift, x), out * .004) for x in xs]
            part.tube(chrome, strip, radius * np.clip(np.minimum((1.98 - xs) / .20, (xs + 2.34) / .25), .25, 1), 10)
        sill = [on(x, v_at(.30, x), out * .003) for x in np.linspace(.94, -.94, 40)]
        part.tube(chrome, sill, .010, 8)
        # Door handle with push button, and a mirror on a stalk.
        grip = on(-.44, v_at(.80, -.44), 0)
        part.tube(chrome, [grip + Vector((.075, side * .004, 0)), grip + Vector((.060, side * .030, .002)), grip + Vector((-.05, side * .034, .002)), grip + Vector((-.075, side * .026, 0))],
                  (.008, .0095, .0085, .006), 12, smooth=5)
        part.lathe(chrome, ((-.01, .018), (.004, .018), (.008, .012), (.0085, 0)), 20, Matrix.Translation(grip + Vector((.075, 0, 0))) @ Matrix.Rotation(side * pi / 2, 4, "Z"))
        stand = Vector((.40, side * .815, .905))
        head = stand + Vector((-.015, side * .040, .165))
        part.tube(chrome, [stand, stand + Vector((-.004, side * .015, .08)), head], (.011, .008, .007), 12, smooth=5)
        glassy = Matrix.Translation(head) @ Matrix.Rotation(side * -.22, 4, "Z")
        part.lathe(chrome, ((-.012, .058), (-.006, .061), (.008, .050), (.022, .030), (.030, .010), (.031, 0)), 32, glassy)
        part.lathe(mats["mirror"], ((-.0105, .0), (-.0105, .056)), 32, glassy)
        # Headlamp under a body-colour brow.
        lamp = Matrix.Translation((2.205, side * .668, .690)) @ Matrix.Rotation(side * -.03, 4, "Z")
        part.lathe(mats["dash"], ((-.24, .02), (-.22, .080), (-.08, .112), (.030, .117), (.052, .113), (.055, .100)), 56, lamp)
        part.lathe(chrome, ((.040, .1125), (.058, .112), (.066, .105), (.064, .094), (.050, .090)), 56, lamp)
        part.lathe(chrome, ((-.03, .0), (-.01, .035), (.020, .070), (.048, .091)), 40, lamp)
        part.lathe(mats["lamp"], ((-.012, .0), (.012, .008), (.018, .0)), 16, lamp)
        dome = [(.050 + .034 * cos(k * pi / 20), .094 * sin(k * pi / 20)) for k in range(11)]
        part.lathe(mats["clear"], dome[::-1], 48, lamp)
        for k in range(-6, 7):  # Fluted lens ribs.
            y = k * .0135
            tall = (.092**2 - y * y) ** .5
            rib = [(.0505 + .034 * max(0., 1 - (y * y + z * z) / .094**2) ** .5, y, z) for z in np.linspace(-tall, tall, 13)]
            part.tube(mats["clear"], rib, .0016, 5, matrix=lamp)
        side_lamp = Matrix.Translation((2.225, side * .635, .505))
        part.lathe(chrome, ((-.03, .050), (.012, .050), (.018, .044), (.014, .039)), 32, side_lamp)
        part.lathe(mats["amber"], ((.012, .040), (.026, .032), (.033, .018), (.035, 0)), 32, side_lamp)
        # Tall tail lamp let into the end of the wing.
        tail = Matrix.Translation((-2.375, side * .742, .800)) @ Matrix.Rotation(pi, 4, "Z") @ Matrix.Rotation(-.10, 4, "Y") @ Matrix.Diagonal((1, .62, 1.55, 1))
        part.lathe(chrome, ((-.12, .056), (.020, .060), (.034, .056), (.030, .048)), 40, tail)
        part.lathe(mats["red lamp"], ((.024, .050), (.050, .040), (.064, .022), (.068, 0)), 40, tail)
        part.lathe(chrome, ((.030, .012), (.072, .010), (.076, 0)), 20, tail)
        # Wiper arm and blade parked on the glass.
        foot = Vector((.655, side * .20 + .13, .985))
        part.lathe(chrome, ((-.012, .013), (.008, .012), (.014, .006), (.0145, 0)), 16, Matrix.Translation(foot) @ Matrix.Rotation(-pi / 2, 4, "Y"))
        tip = Vector((.585, side * .20 + .43, 1.040))
        part.tube(chrome, [foot + Vector((0, 0, .010)), foot.lerp(tip, .4) + Vector((.012, 0, .012)), tip], (.0045, .0035, .0028), 8, smooth=4)
        blade = (tip - foot).normalized()
        part.tube(mats["seal"], [tip - blade * .17 + Vector((-.012, 0, -.004)), tip + blade * .15 + Vector((-.012, 0, .008))], .0035, 6)
        part.tube(chrome, [tip - blade * .16 + Vector((-.006, 0, 0)), tip + Vector((.002, 0, .004)), tip + blade * .14 + Vector((-.006, 0, .010))], .0028, 6, smooth=4)
    # Wrap-round bumpers with overriders. The section is a shallow channel.
    for end, xc, z, reach in ((1, 2.36, .405, .30), (-1, -2.575, .425, .36)):
        path = [(xc - end * (reach + .28), .905), (xc - end * reach, .900), (xc - end * .125, .840), (xc - end * .030, .640), (xc, .32), (xc + end * .004, 0)]
        full = [(x, -y) for x, y in path] + path[-2::-1]
        line = smooth_path([(x, y, z) for x, y in full], 9)
        ahead = np.gradient(line, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1)[:, None]
        outward = np.cross(ahead, (0, 0, 1.)) * end
        profile = [(-.022, -.070), (.004, -.074), (.016, -.060), (.026, -.032), (.030, 0), (.026, .032), (.016, .060), (.004, .074), (-.022, .070)]
        taper = np.clip(np.minimum(np.arange(len(line)), np.arange(len(line))[::-1]) / 7, .55, 1)[:, None]
        rows = np.stack([line + outward * d + np.array((0, 0, 1.)) * h * taper for d, h in profile], 1)
        part.grid(chrome, rows, flip=end < 0)
        part.grid(mats["black"], rows - outward[:, None] * .003, flip=end > 0)
        for y in (-.36, .36):
            stand = Matrix.Translation((xc + end * .006, y, z + .012))
            if end < 0:
                stand = stand @ Matrix.Rotation(pi, 4, "Z")
            part.ball(chrome, (.058, .036, .125), stand, 32)
    # Grille: bright bars across the mouth over a dark mesh.
    part.add(mats["black"], [(2.085, y, z) for y, z in ((-.62, .40), (.62, .40), (.62, .70), (-.62, .70))], [[0, 1, 2, 3]])
    for k in range(7):
        z = .452 + k * .0335
        reach = .575 * (1 - abs((z - .555) / .150) ** 3.2) ** .5
        bar = [(2.205 - .105 * (y / .6) ** 2, y, z) for y in np.linspace(-reach, reach, 25)]
        part.tube(chrome, bar, .0078, 10, flat=.75)
    for y in (-.40, -.20, 0, .20, .40):
        part.block(mats["steel"], (.012, .010, .235), Matrix.Translation((2.180 - .105 * (y / .6) ** 2, y, .553)), .003)
    t = np.linspace(0, tau, 120, endpoint=False)
    ring_y, ring_z = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .62 * .602, .555 + np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .72 * .127
    part.tube(chrome, np.column_stack((2.248 - .118 * np.abs(ring_y / .6) ** 2.2, ring_y, ring_z)), .0125, 12, closed=True)
    # Bonnet spear.
    crest = [(x, 0, float(shell.at(shell.u_of(x, .5), .5)[2]) + .004) for x in (2.02, 1.75, 1.4, 1.0, .74)]
    part.tube(chrome, crest, (.005, .007, .006, .005, .004), 10, smooth=8)
    jet = Vector(crest[0]) + Vector((-.02, 0, .030))
    part.lathe(chrome, ((-.20, .002), (-.10, .014), (.0, .020), (.08, .016), (.14, .004), (.142, 0)), 24, Matrix.Translation(jet) @ Matrix.Rotation(.02, 4, "Y") @ Matrix.Diagonal((1, .8, 1, 1)))
    for side in (-1, 1):
        verts = [jet + Vector(q) for q in ((.02, 0, .002), (-.16, side * .075, .010), (-.19, side * .075, .010), (-.10, 0, .002), (.02, 0, -.003), (-.16, side * .075, .007), (-.19, side * .075, .007), (-.10, 0, -.003))]
        part.add(chrome, verts, [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3]])
    # Number plates without a number, and the boot handle.
    for x, end in ((-2.605, -1), (2.402, 1)):
        plate = Matrix.Translation((x, 0, .53 if end < 0 else .40))
        part.block(mats["ivory"], (.004, .33, .115), plate, .001)
        face = [(end * .0024, y * .160, z * .054) for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        part.add(mats["plate"], face, [[0, 1, 2, 3][::end]], [(.5 + end * .5 * a, .5 + .5 * b) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::end], plate)
    lid = Vector((-2.36, 0, float(shell.at(shell.u_of(-2.36, .5), .5)[2])))
    part.block(chrome, (.026, .20, .020), Matrix.Translation(lid + Vector((-.055, 0, -.030))) @ Matrix.Rotation(-.7, 4, "Y"), .006)
    part.finish(42)


def _screen(car: Car) -> None:
    """Curved windscreen in a chromed frame, with quarter vents and a mirror."""
    mats = car.materials
    part = Part("Windscreen", car.body)
    y = np.linspace(-1, 1, 45)
    sweep = np.abs(y) ** 3.0
    low = np.column_stack((.640 - .215 * sweep, y * .700, .982 - .055 * np.abs(y) ** 2.5))
    high = np.column_stack((.365 - .185 * sweep, y * .625, 1.352 - .018 * np.abs(y) ** 2))
    rows = np.array([low + (high - low) * t + np.array((.020 * sin(pi * t), 0, .006 * sin(pi * t))) for t in np.linspace(0, 1, 13)])
    part.grid(mats["glass"], rows)
    part.tube(mats["seal"], low, .012, 10)
    part.tube(mats["chrome"], low + (.004, 0, -.002), .0095, 10, flat=.6)
    part.tube(mats["chrome"], high, .0135, 12, flat=.75)
    for side in (0, -1):
        post = rows[:, side]
        part.tube(mats["chrome"], post, np.linspace(.0165, .0125, len(post)), 12, flat=.75)
        s = 1 if side else -1
        # Fixed quarter light ahead of the wound-down door glass.
        a, b = Vector(rows[1, side]), Vector(rows[-3, side])
        rear = Vector((.115, s * .715, .915))
        top = Vector((.110, s * .655, 1.215))
        part.add(mats["glass"], [a, rear, top, b], [[0, 1, 2, 3]])
        part.tube(mats["chrome"], [rear, top], .0075, 10)
        part.tube(mats["chrome"], [top, b], .0065, 10)
    stem = Vector((.375, 0, 1.335))
    glassy = Matrix.Translation(stem + Vector((-.050, 0, -.055))) @ Matrix.Rotation(-.12, 4, "Y") @ Matrix.Rotation(.10, 4, "Z")
    part.tube(mats["chrome"], [stem, stem + Vector((-.012, 0, -.03)), stem + Vector((-.042, 0, -.052))], (.008, .006, .006), 10, smooth=4)
    part.block(mats["chrome"], (.022, .215, .062), glassy, .010, 4)
    part.block(mats["mirror"], (.002, .200, .050), glassy @ Matrix.Translation((-.0108, 0, 0)), .0005)
    part.finish(40)


def _bench(part: Part, mats: dict[str, bpy.types.Material], hip: float, *, width: float = .665) -> None:
    """Pleated bench seat whose hip point is ``hip`` along X."""
    y = np.linspace(-1, 1, 97)
    path = smooth_path([(hip + .455, 0, .395), (hip + .470, 0, .455), (hip + .42, 0, .492), (hip + .22, 0, .484), (hip + .02, 0, .462), (hip - .115, 0, .470),
                        (hip - .185, 0, .56), (hip - .235, 0, .74), (hip - .275, 0, .90), (hip - .300, 0, .955), (hip - .345, 0, .962), (hip - .385, 0, .92), (hip - .395, 0, .60), (hip - .37, 0, .30)], 9)
    ahead = np.gradient(path, axis=0)
    normal = np.stack((-ahead[:, 2], np.zeros(len(path)), ahead[:, 0]), 1)
    normal /= -np.linalg.norm(normal, axis=1)[:, None]
    run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
    face = np.clip(np.minimum((run - .10) / .05, (1.02 - run) / .05), 0, 1)
    crease = 1 - .75 * np.exp(-((run - .62) / .035) ** 2)
    inner = np.clip((.86 - np.abs(y)) / .02, 0, 1)
    pleat = np.abs(np.sin(y * width / .052 * pi)) ** .5
    puff = (.014 + .012 * (pleat[None] * inner[None] * face[:, None] + 1 - inner[None] * face[:, None])) * crease[:, None]
    round_off = np.sqrt(np.clip(1 - np.abs(y) ** 14, 0, 1))
    rows = np.array([[(p[0], q * width, p[2]) for q in y] for p in path]) + normal[:, None] * (puff * round_off - .02 * (1 - round_off))[..., None]
    split = [int(np.searchsorted(y, s)) for s in (-.86, .86)]
    for mat, lo, hi in ((mats["pale hide"], 0, split[0]), (mats["hide"], split[0], split[1]), (mats["pale hide"], split[1], 96)):
        part.grid(mat, rows[:, lo:hi + 1], flip=True)
    for edge, order in ((0, 1), (-1, -1)):  # Upholstered ends close the squab.
        part.add(mats["pale hide"], rows[:, edge], [list(range(len(path)))[::order]])
    for s in split:
        part.tube(mats["pale hide"], rows[8:80, s] + normal[8:80] * .003, .0042, 8)


def _cabin(car: Car, *, folded: bool = True) -> None:
    """Dashboard, wheel, benches, door cards and the folded hood."""
    mats = car.materials
    part = Part("Cabin", car.body)
    part.block(mats["carpet"], (2.0, 1.40, .03), Matrix.Translation((-.36, 0, .265)), .005)
    part.block(mats["carpet"], (.03, 1.40, .52), Matrix.Translation((.60, 0, .52)) @ Matrix.Rotation(-.35, 4, "Y"), .005)
    part.block(mats["carpet"], (1.05, .30, .15), Matrix.Translation((.10, 0, .31)), .06, 5)
    for side in (-1, 1):
        # Door card, armrest, winder and pull.
        x = np.linspace(.54, -1.34, 60)
        z = np.linspace(.27, .885, 28)
        wall = np.array([[(a, side * (.690 - .012 * np.sin(np.clip((b - .33) / .5, 0, 1) * pi) + .012 * (b > .87)), b) for b in z] for a in x])
        part.grid(mats["hide"], wall, flip=side < 0)
        part.grid(mats["pale hide"], np.array([[(a, side * (.672 - .004 * np.sin((b - .60) / .12 * pi)), b) for b in np.linspace(.60, .72, 7)] for a in x[2:36]]), flip=side < 0)
        part.tube(mats["chrome"], [(a, side * .670, .725) for a in x[2:36:4]], .0045, 8)
        part.tube(mats["chrome"], [(a, side * .670, .597) for a in x[2:36:4]], .0045, 8)
        part.block(mats["hide"], (.34, .075, .055), Matrix.Translation((-.32, side * .640, .645)), .024, 5)
        crank = Vector((-.02, side * .672, .555))
        part.lathe(mats["chrome"], ((-.004, .021), (.008, .019), (.012, 0)), 20, Matrix.Translation(crank) @ Matrix.Rotation(-side * pi / 2, 4, "Z"))
        part.tube(mats["chrome"], [crank - Vector((0, side * .012, 0)), crank + Vector((-.09, -side * .020, -.03))], (.007, .005), 10)
        part.ball(mats["ivory"], (.012, .016, .012), Matrix.Translation(crank + Vector((-.09, -side * .036, -.03))), 16)
        part.tube(mats["chrome"], [(.18, side * .672, .665), (.12, side * .640, .667), (.06, side * .640, .667)], .007, 10, smooth=5)
        part.block(mats["pale hide"], (1.86, .055, .028), Matrix.Translation((-.40, side * .684, .892)), .012, 4)
    part.block(mats["hide"], (.06, 1.38, .60), Matrix.Translation((-1.335, 0, .58)), .02)
    _bench(part, mats, -.40)
    _bench(part, mats, -1.02, width=.62)
    # Dashboard: padded roll over an enamelled face with a bright instrument band.
    y = np.linspace(-1, 1, 65)
    hump = .022 * np.exp(-np.abs((y * .68 - .36) / .17) ** 4)
    profile = [(.625, .962), (.50, .972), (.375, .962), (.318, .944), (.292, .915), (.300, .886), (.330, .868), (.345, .850)]
    path = smooth_path([(a, 0, b) for a, b in profile], 7)
    pad = np.array([[(p[0], v * .685, p[2] + h * np.clip((.62 - p[0]) / .12, 0, 1) * (p[2] > .86) - .035 * abs(v) ** 5 * (p[0] > .45)) for v, h in zip(y, hump, strict=True)] for p in path])
    part.grid(mats["pad"], pad)
    for x in (.40, .345):
        k = int(np.argmin(np.abs(path[:len(path) // 2, 0] - x)))
        row = pad[k] + (0, 0, .0008)
        for a, b in itertools.pairwise(row):
            for t in (0., .5):
                part.tube(mats["ivory"], [a + (b - a) * (t + .08), a + (b - a) * (t + .36)], .0009, 4)
    face = np.array([[(.342 + .055 * t - .018 * np.sin(pi * t), v * .685, .856 - .245 * t) for v in y] for t in np.linspace(0, 1, 14)])
    part.grid(mats["dash"], face)
    lip = [(.396, v * .685, .608) for v in y[::4]]
    part.tube(mats["chrome"], lip, .008, 8)
    band = np.array([[(.338 + .055 * t - .018 * np.sin(pi * t), v * .665, .856 - .245 * t) for v in y] for t in np.linspace(.30, .62, 8)])
    part.grid(mats["steel"], band)
    for edge in (0, -1):
        part.tube(mats["chrome"], band[edge], .0035, 8)
    lean = Matrix.Rotation(pi, 4, "Z") @ Matrix.Rotation(-.10, 4, "Y")
    for kind, dy, dz, r in (("airspeed", .36, .762, .066), ("fuel", .245, .750, .032), ("heat", .475, .750, .032), ("clock", -.33, .750, .040)):
        at = Matrix.Translation((.318, dy, dz)) @ lean
        part.lathe(mats["chrome"], ((-.03, r * 1.10), (.012, r * 1.12), (.018, r * 1.05), (.012, r)), 48, at)
        ring = [(.004, r * cos(k * tau / 40), r * sin(k * tau / 40)) for k in range(40)]
        part.add(printed(f"Car dial {kind}", picture(f"Car dial {kind}", np.asarray(dial(kind)))), ring, [list(range(40))],
                 [(.5 + .5 * cos(k * tau / 40), .5 + .5 * sin(k * tau / 40)) for k in range(40)], at)
        part.add(mats["clear"], [(.011, p[1], p[2]) for p in ring], [list(range(40))], None, at)
    for k in range(12):  # Radio grille.
        part.block(mats["chrome"], (.006, .004, .062), Matrix.Translation((.318, -.055 + k * .010, .753)) @ Matrix.Rotation(-.1, 4, "Y"), .001)
    for y0, z0 in ((-.10, .69), (.10, .69), (.20, .69), (.52, .69), (-.09, .753), (.092, .753)):
        part.lathe(mats["ivory"], ((-.02, .006), (.012, .006), (.014, .013), (.026, .013), (.030, .009), (.031, 0)), 20, Matrix.Translation((.348 if z0 < .72 else .33, y0, z0)) @ lean)
    part.block(mats["chrome"], (.012, .055, .014), Matrix.Translation((.345, -.33, .685)), .004)
    # Folded hood under its cover behind the rear bench.
    a = np.linspace(-1, 1, 49 if folded else 2)
    bag = []
    for t in np.linspace(0, 1, 15):
        angle = pi * t
        row = [(-1.415 + .125 * cos(angle) + .10 * abs(b) ** 3, b * .735, .935 + (.085 - .030 * abs(b) ** 4) * sin(angle) + .006 * sin(b * 31) * sin(angle) + .004 * sin(b * 53 + t * 5)) for b in a]
        bag.append(row)
    if folded:
        part.grid(mats["hood"], np.array(bag))
    for b in np.linspace(-.92, .92, 13) if folded else ():
        part.lathe(mats["chrome"], ((-.003, .009), (.003, .008), (.004, 0)), 14, Matrix.Translation((-1.535 + .10 * abs(b) ** 3, b * .735, .948)) @ Matrix.Rotation(-pi / 2 - .5, 4, "Y"))
    # Pedals and column shift.
    for y0, tall in ((.46, .07), (.36, .07), (.26, .11)):
        part.block(mats["seal"], (.012, .055, tall), Matrix.Translation((.475, y0, .385)) @ Matrix.Rotation(-.55, 4, "Y"), .004)
    part.finish(42)

    column = Matrix.Translation((-.035, .36, .800)) @ Matrix.Rotation(radians(28), 4, "Y") @ Matrix.Rotation(pi, 4, "Z")
    # Local X of the column frame points at the driver.
    fixed = Part("Steering column", car.body, column)
    fixed.lathe(mats["dash"], ((-.46, .024), (-.05, .030), (-.028, .038), (-.026, .0)), 28)
    fixed.tube(mats["chrome"], [(-.075, -.03, .0), (-.070, -.13, .03), (-.060, -.215, .055)], (.0065, .0055, .005), 10, smooth=5)
    fixed.ball(mats["ivory"], (.013, .016, .013), Matrix.Translation((-.059, -.228, .058)), 18)
    fixed.finish()
    spin = empty("Steering wheel", car.body, column)
    wheel = Part("Steering wheel rim", spin)
    t = np.linspace(0, tau, 144, endpoint=False)
    rim = np.column_stack((np.zeros(144), .205 * np.sin(t), .205 * np.cos(t)))
    wheel.tube(mats["ivory"], rim, .0118 + .0012 * np.cos(t * 28) * (np.abs(np.cos(t)) < .75), 16, closed=True)
    t = np.linspace(.62 * pi, 1.38 * pi, 40)
    wheel.tube(mats["chrome"], np.column_stack((np.full(40, -.004), .135 * np.sin(t), .135 * np.cos(t))), .0042, 8)
    for a0 in (.5 * pi, 1.5 * pi, pi):
        wheel.tube(mats["ivory"], [(-.022, .03 * sin(a0), .03 * cos(a0)), (-.018, .11 * sin(a0), .11 * cos(a0)), (-.002, .200 * sin(a0), .200 * cos(a0))], (.013, .010, .009), 12, smooth=5, flat=.7)
    wheel.lathe(mats["ivory"], ((-.034, .040), (-.012, .046), (.002, .038), (.003, .030)), 32)
    wheel.lathe(mats["chrome"], ((.002, .031), (.008, .028), (.012, .016), (.0125, 0)), 32)
    wheel.finish()
    car.rim = spin
    for name, angle in (("wheel_l", 1.30), ("wheel_r", -1.30)):
        # Column frame: Y is starboard, so the driver's left hand sits at negative Y.
        s = -1 if name == "wheel_l" else 1
        spot = Vector((0, s * .205 * sin(abs(angle)), .205 * cos(abs(angle))))
        along = Vector((0, -s * cos(abs(angle)), sin(abs(angle))))
        palm = Vector((-1, 0, 0))
        car.points[name] = empty(f"Grip {name}", spin, Matrix.Translation(spot) @ Matrix((along.cross(palm), along, palm)).transposed().to_4x4())
    for name, at in (("driver", (-.40, .36, .555)), ("passenger", (-.40, -.36, .555)), ("eye_driver", (-.455, .36, 1.195)), ("eye_passenger", (-.455, -.36, 1.195)), ("pedals", (.44, .31, .36))):
        car.points[name] = empty(f"Point {name}", car.body, Matrix.Translation(at))


def convertible(body: Color = (.020, .200, .205), accent: Color = (.72, .66, .52), trim: Color = (.30, .030, .018)) -> Car:
    """Open two-tone tourer, 4.9 m long, with its hood folded."""
    root = empty("Open tourer")
    sprung = empty("Sprung body", root)
    car = Car(root, sprung, car_materials(body, accent, trim))
    shell = Shell.from_half(_sections(), .17, .13)

    def lines(s: Shader, x: Val, y: Val, z: Val) -> Val:
        door = _box_line(s, x, z, (-.02, .77), (.54, .47), .07) + (.70 - y).max(0.) * 3 + (z - .93).max(0.) * 9
        bonnet = _box_line(s, x, y, (1.40, 0.), (.735, .60), .09) + (.79 - z).max(0.) * 3
        boot = _box_line(s, x, y, (-1.99, 0.), (.40, .575), .10) + (.70 - z).max(0.) * 3
        return door.min(bonnet).min(boot)

    def split(s: Shader, x: Val, y: Val, z: Val) -> Val:
        dip = (x + .95) / .34
        belt = .705 + x * .012 - .10 / (1 + dip * dip + dip * dip * dip * dip * .5)
        # A flash of the accent colour opens from a point on the door toward the tail lamp.
        roof = (belt + (-.02 - x) * .34).min(.893)
        return (z - belt).step(-.001, .001) * (roof - z).step(0., .002) * (y - .60).step(0., .001) * x.step(-2.30, -2.26)

    _shell(car, shell, body_paint("Two-tone enamel", body, accent, two_tone=split, lines=lines))
    _trim(car, shell)
    _screen(car)
    _cabin(car)
    under = Part("Chassis", sprung)
    under.block(car.materials["black"], (3.9, 1.36, .10), Matrix.Translation((-.05, 0, .27)), .03)
    under.tube(car.materials["steel"], [(-1.2, -.38, .22), (-2.2, -.42, .25), (-2.52, -.43, .27)], .022, 14, smooth=4)
    under.finish()
    for x, front in ((AXLE, True), (-AXLE, False)):
        for y in (-TRACK, TRACK):
            road_wheel(car, x, y, front=front)
    car.drive(0.)
    return car




@dataclass
class Glasshouse:
    """Pillars, windows and roof over a rounded-rectangle belt line."""

    center: float
    half: float
    wide: float
    belt: float
    eaves: float
    crown: float
    front: float  # How far the windscreen leans back at the eaves.
    rear: float
    tumble: float
    power: float = 6.

    def at(self, angle: Any, t: Any, lift: float = 0.) -> Array:
        """Wall point: ``angle`` runs from the nose toward port, ``t`` from belt 0 to eaves 1."""
        a, t = np.broadcast_arrays(np.asarray(angle, float), np.asarray(t, float))
        c, s = np.cos(a), np.sin(a)
        k = (np.abs(c) ** self.power + np.abs(s) ** self.power) ** (-1 / self.power)
        ox, oy = c * k, s * k
        bow = lift + .028 * np.sin(np.clip(t, 0, 1) * pi)
        lean = np.where(ox > 0, self.front, self.rear) * np.abs(ox) ** 1.5
        x = self.center + ox * (self.half + bow - lean * t)
        y = oy * (self.wide + bow - self.tumble * t)
        return np.stack((x, y, self.belt + (self.eaves - self.belt) * t - .012 * ox**2 * (1 - t)), -1)

    def angle(self, x: float | None = None, y: float | None = None, rear: bool = False) -> float:
        """Port-side angle where the belt line passes a station or an offset."""
        a = np.linspace(0, pi, 2000)
        p = self.at(a, np.zeros_like(a))
        if x is not None:
            return float(np.interp(-x, -p[:, 0], a))
        part = a > pi / 2 if rear else a < pi / 2
        q, b = p[part, 1], a[part]
        return float(np.interp(y or 0., q if not rear else q[::-1], b if not rear else b[::-1]))

    def build(self, part: Part, mats: dict[str, bpy.types.Material], skin: bpy.types.Material, windows: list[tuple[float, float]],
              low: float = .06, high: float = .93) -> None:
        """Skin the walls, leaving glazed panels between pairs of angles given for the port half."""
        spans = sorted([w for a, b in windows for w in ((a, b), (-b, -a))])
        # A pane that starts at zero crosses the centre line, so its two halves join.
        joined: list[tuple[float, float]] = []
        for a, b in spans:
            if joined and abs(joined[-1][1] - a) < 1e-6:
                joined[-1] = (joined[-1][0], b)
            else:
                joined.append((a, b))
        if len(joined) > 1 and abs(joined[0][0] + pi) < 1e-6 and abs(joined[-1][1] - pi) < 1e-6:
            first = joined.pop(0)
            joined[-1] = (joined[-1][0], first[1] + tau)
        around = np.linspace(0, tau, 241)
        for t0, t1 in ((-.02, low), (high, 1.)):
            rows = np.linspace(t0, t1, 4)
            part.grid(skin, self.at(around[None], rows[:, None]))
        tall = np.linspace(low, high, 14)
        for k, (a, b) in enumerate(joined):
            following = joined[(k + 1) % len(joined)][0] + (tau if k == len(joined) - 1 else 0)
            pillar = np.linspace(b, following, max(4, int((following - b) / .03)))
            part.grid(skin, self.at(pillar[None], tall[:, None]))
            span = np.linspace(a, b, max(6, int((b - a) / .03)))
            part.grid(mats["glass"], self.at(span[None], tall[:, None], -.012))
            ring = np.concatenate((self.at(span, np.full_like(span, low)), self.at(np.full(14, b), tall), self.at(span[::-1], np.full_like(span, high)),
                                   self.at(np.full(14, a), tall[::-1])))
            part.tube(mats["seal"], ring, .011, 8, closed=True)
            part.tube(mats["chrome"], ring * (1, 1.004, 1), .0065, 8, closed=True)
        # The roof closes over the eaves with a drip rail.
        eaves = self.at(around[:-1], np.ones(240))
        middle = np.array((self.center - (self.front - self.rear) * .5, 0, self.crown))
        rows = []
        for t in np.sin(np.linspace(0, pi / 2, 16)):
            k = np.cos(np.arcsin(t))
            rows.append(middle * (1, 1, 0) + (eaves - middle) * (k, k, 0) + np.array((0, 0, 1.)) * (self.eaves + (self.crown - self.eaves) * t**1.0))
        part.grid(skin, np.array(rows), wrap=True)
        part.tube(mats["chrome"], self.at(around[:-1], np.full(240, .985), .004), .006, 8, closed=True)


def saloon(body: Color = (.055, .060, .068), accent: Color = (.42, .43, .42), trim: Color = (.16, .13, .10)) -> Car:
    """Four-door luxury saloon on the tourer's running gear."""
    root = empty("Saloon")
    sprung = empty("Sprung body", root)
    car = Car(root, sprung, car_materials(body, accent, trim))
    shell = Shell.from_half(_sections(), .17, .13)

    def lines(s: Shader, x: Val, y: Val, z: Val) -> Val:
        flank = (.70 - y).max(0.) * 3 + (z - .93).max(0.) * 9
        front = _box_line(s, x, z, (.01, .77), (.46, .47), .07) + flank
        back = _box_line(s, x, z, (-.86, .77), (.40, .47), .07) + flank
        bonnet = _box_line(s, x, y, (1.40, 0.), (.735, .60), .09) + (.79 - z).max(0.) * 3
        boot = _box_line(s, x, y, (-1.99, 0.), (.40, .575), .10) + (.70 - z).max(0.) * 3
        return front.min(back).min(bonnet).min(boot)

    enamel = body_paint("Saloon enamel", body, accent, two_tone=lambda s, x, y, z: z.step(1.375, 1.377), lines=lines)
    _shell(car, shell, enamel, chrome_edge=False)
    _trim(car, shell)
    _cabin(car, folded=False)
    house = Glasshouse(OPENING[0], OPENING[1] + .03, OPENING[2] + .022, .915, 1.395, 1.500, .40, .36, .115)
    top = Part("Roof", sprung)
    a = house.angle
    house.build(top, car.materials, enamel, [(0., a(y=.60)), (a(x=.36), a(x=-.38)), (a(x=-.46), a(x=-1.16)), (a(y=.58, rear=True), pi)])
    top.finish(45)
    under = Part("Chassis", sprung)
    under.block(car.materials["black"], (3.9, 1.36, .10), Matrix.Translation((-.05, 0, .27)), .03)
    under.finish()
    for x, front in ((AXLE, True), (-AXLE, False)):
        for y in (-TRACK, TRACK):
            road_wheel(car, x, y, front=front)
    car.drive(0.)
    return car


def van(body: Color = (.030, .115, .060), accent: Color = (.70, .65, .52)) -> Car:
    """Forward-control delivery van, 4.3 m long and 1.95 m high."""
    root = empty("Delivery van")
    sprung = empty("Sprung body", root)
    car = Car(root, sprung, car_materials(body, accent, (.10, .09, .08)))
    mats = car.materials

    def lines(s: Shader, x: Val, y: Val, z: Val) -> Val:
        flank = (.70 - y).max(0.) * 3
        cab = _box_line(s, x, z, (1.30, 1.02), (.44, .74), .10) + flank
        slide = _box_line(s, x, z, (.10, 1.02), (.55, .74), .08) + flank
        rear = _box_line(s, y, z, (0., 1.10), (.62, .62), .10) + (x + 1.95).max(0.) * 3
        return cab.min(slide).min(rear)

    enamel = body_paint("Van enamel", body, accent, two_tone=lambda s, x, y, z: z.step(1.115, 1.117), lines=lines)
    part = Part("Van body", sprung)
    house = Glasshouse(-.02, 2.12, .845, 1.12, 1.66, 1.93, .34, .07, .075, 7.)
    # Lower body: a tub that tucks under at the sill, with the wheel openings cut out.
    angle = np.linspace(0, tau, 1401)
    t = np.linspace(0, 1, 121)
    c, s_ = np.cos(angle), np.sin(angle)
    k = (np.abs(c) ** 7 + np.abs(s_) ** 7) ** (-1 / 7)
    z = .26 + (1.12 - .26) * t
    tuck = -.10 * np.clip(1 - t / .22, 0, 1) ** 2 + .018 * np.sin(np.clip((t - .1) / .9, 0, 1) * pi)
    nose = .05 * np.sin(np.clip(t, 0, 1) * pi)
    p = np.stack((house.center + (c * k)[None] * (house.half + tuck[:, None] + nose[:, None] * (c > 0)), (s_ * k)[None] * (house.wide + tuck[:, None]),
                  np.repeat(z[:, None], len(angle), 1)), 2)
    uv = np.stack(np.meshgrid(t, angle, indexing="ij"), 2)
    axles, arch = (1.18, -1.22), .385

    def nearest(q: Array) -> Array:
        return np.where(np.abs(q[:, 0] - axles[0]) < np.abs(q[:, 0] - axles[1]), axles[0], axles[1])

    def inside(q: Array) -> Array:
        return np.hypot(q[:, 0] - nearest(q), q[:, 2] - ROLL) < arch

    def snap(q: Array) -> Array:
        x0 = nearest(q)
        r = arch / np.maximum(np.hypot(q[:, 0] - x0, q[:, 2] - ROLL), 1e-6)
        return np.column_stack((x0 + (q[:, 0] - x0) * r, q[:, 1], ROLL + (q[:, 2] - ROLL) * r))

    verts, quads, corner, _ = trimmed(p, uv, inside, snap, np.abs(p[..., 1]) > .70)
    part.add(enamel, verts, quads[:, ::-1], corner[:, ::-1])
    for x0 in axles:
        for side in (-1, 1):
            q = np.linspace(-.15, pi + .15, 60)
            part.grid(mats["black"], np.array([np.column_stack((x0 + arch * np.cos(q), np.full(60, side * y), np.maximum(ROLL + arch * np.sin(q), .27))) for y in (.835, .45)]), flip=side > 0)
            part.add(mats["black"], np.column_stack((x0 + arch * np.cos(q), np.full(60, side * .45), np.maximum(ROLL + arch * np.sin(q), .27))), [list(range(60))[::side]])
    a = house.angle
    house.build(part, mats, enamel, [(.035, a(y=.70)), (a(x=1.62), a(x=.92)), (a(y=.42, rear=True), pi)], .10, .86)
    around = np.linspace(0, tau, 300, endpoint=False)
    part.tube(mats["chrome"], house.at(around, np.zeros(300), .010), .0075, 8, closed=True)
    for end, z0 in ((1, .40), (-1, .42)):
        sweep = np.linspace(-.78, .78, 60) if end > 0 else np.linspace(pi - .78, pi + .78, 60)
        line = house.at(sweep, np.zeros(60), .085) * (1, 1, 0) + (0, 0, z0)
        part.tube(mats["ivory"], line, .062, 14, flat=.35)
    for side in (-1, 1):
        lamp = Matrix.Translation((2.128, side * .585, .800))
        part.lathe(mats["body"], ((-.10, .02), (-.08, .100), (.012, .112), (.030, .106)), 48, lamp)
        part.lathe(mats["chrome"], ((.018, .108), (.040, .106), (.046, .098), (.036, .090)), 48, lamp)
        part.lathe(mats["chrome"], ((-.05, .0), (-.01, .055), (.030, .088)), 40, lamp)
        part.lathe(mats["clear"], [(.032 + .032 * cos(j * pi / 16), .090 * sin(j * pi / 16)) for j in range(9)][::-1], 40, lamp)
        part.lathe(mats["amber"], ((-.02, .034), (.012, .030), (.022, .015), (.024, 0)), 24, Matrix.Translation((2.115, side * .60, .585)))
        part.lathe(mats["red lamp"], ((-.02, .045), (.012, .040), (.026, .020), (.028, 0)), 28, Matrix.Translation((-2.125, side * .70, .70)) @ Matrix.Rotation(pi, 4, "Z"))
        arm = Vector((1.60, side * .85, 1.18))
        part.tube(mats["chrome"], [arm, arm + Vector((.06, side * .12, .06)), arm + Vector((.06, side * .16, .20))], .006, 8, smooth=5)
        part.lathe(mats["chrome"], ((-.008, .066), (.004, .066), (.018, .040), (.022, 0)), 28, Matrix.Translation(arm + Vector((.06, side * .16, .22))))
        part.tube(mats["chrome"], [(.93, side * .872, 1.02), (.93, side * .90, 1.02), (.80, side * .90, 1.02), (.80, side * .872, 1.02)], .008, 8, smooth=3)
    part.block(mats["carpet"], (3.9, 1.5, .04), Matrix.Translation((-.02, 0, .30)), .01)
    part.block(mats["black"], (.04, 1.50, 1.30), Matrix.Translation((.62, 0, .98)), .01)
    part.block(mats["dash"], (.22, 1.50, .16), Matrix.Translation((1.72, 0, 1.03)), .04, 4)
    for y in (-.38, .38):
        part.block(mats["hide"], (.48, .60, .14), Matrix.Translation((.98, y, .78)), .05, 4)
        part.block(mats["hide"], (.12, .60, .62), Matrix.Translation((.73, y, 1.08)) @ Matrix.Rotation(-.15, 4, "Y"), .05, 4)
    part.block(mats["ivory"], (.006, .40, .12), Matrix.Translation((2.24, 0, .43)), .001)
    part.finish(45)
    for x, front in ((axles[0], True), (axles[1], False)):
        for y in (-.70, .70):
            road_wheel(car, x, y, front=front, cap="ivory", wall=False)
    for name, at in (("driver", (.98, .38, .87)), ("passenger", (.98, -.38, .87)), ("eye_driver", (.93, .38, 1.51)), ("eye_passenger", (.93, -.38, 1.51))):
        car.points[name] = empty(f"Point {name}", sprung, Matrix.Translation(at))
    car.drive(0.)
    return car
