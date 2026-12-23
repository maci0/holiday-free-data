"""The island bulletin studio, where the resort score climbs to a new record."""

from math import cos, exp, pi, sin
from typing import Any

import bpy
import cinema_interiors as kit
from film_timing import duration, frame_rate
from mathutils import Matrix, Vector

# The display stands left of the desk. Its picture area is SCREEN wide and high around CENTRE.
CENTRE = Vector((-.98, 1.55, 1.62))
SCREEN = (1.86, 1.40)
SECONDS = duration("abhurry") - 1 / frame_rate("abhurry", "FILMHI")


def ease(a: float, b: float, x: float) -> float:
    t = min(1., max(0., (x - a) / (b - a)))
    return t * t * t * (t * (6 * t - 15) + 10)


def pulse(a: float, b: float, c: float, d: float, x: float) -> float:
    return ease(a, b, x) * (1 - ease(c, d, x))


def glow(name: str, color: kit.RGB, power: float) -> Any:
    """Screen ink: light only, so the room cannot tint it."""
    if found := bpy.data.materials.get(name):
        return found
    s = kit.Shader(name)
    return s.shade(Base_Color=(0., 0., 0.), Roughness=1., Specular_IOR_Level=0., Emission_Color=color, Emission_Strength=power)


def on_screen(x: float, z: float, layer: int = 1) -> Vector:
    """Screen position from fractions of its width and height, `layer` tenths of a millimetre in front."""
    return CENTRE + Vector(((x - .5) * SCREEN[0], -.0004 * layer, (z - .5) * SCREEN[1]))


def score_curve() -> list[tuple[float, float]]:
    """Six weeks of scores as graph fractions: slow gains with setbacks, then a run to the record."""
    points = []
    for i in range(121):
        u = i / 120
        demand = .035 + .42 * u + .55 * u ** 5 + (.036 * sin(u * 39) + .020 * sin(u * 79)) * sin(pi * u)
        points.append((u, demand))
    return points


class Display:
    """A large studio monitor with an animated graph behind its glass."""

    def __init__(self) -> None:
        body, trim = kit.Build(), kit.lacquer((.022, .021, .024), rough=.28)
        x, y, z = CENTRE
        w, h = SCREEN
        body.box((x, y + .055, z), (w + .10, .10, h + .10), trim, bevel=.006)
        frame = [(x - w / 2, y + .002, z - h / 2), (x - w / 2, y + .002, z + h / 2), (x + w / 2, y + .002, z + h / 2),
                 (x + w / 2, y + .002, z - h / 2)]
        body.sweep(frame, ((0, 0), (0, .012), (.004, .018), (.040, .020), (.047, .014), (.049, 0)), trim, out=(0, -1, 0), closed=True)
        steel = kit.steel(age=.25)
        for side in (-1, 1):
            body.tube([(x + side * .55, y + .10, z - h / 2 + .1), (x + side * .55, y + .10, .03)], .024, steel, sides=24)
            body.box((x + side * .55, y + .10, .015), (.09, .62, .03), steel, bevel=.004)
        body.box((x, y + .10, .52), (1.10, .035, .035), steel, bevel=.004)
        body.done("Studio monitor")

        # The picture is lit from behind and falls off a little towards its corners.
        s = kit.Shader("Monitor picture")
        uv = s.add("TexCoord", out="Generated")
        sep = s.add("SeparateXYZ", out="Z", Vector=uv)
        wash = s.mix(sep, (.50, .56, .58), (.70, .71, .66))
        far = s.add("VectorMath", out="Value", use={"operation": "DISTANCE"}, i0=uv, i1=(.5, .5, .5))
        face = s.shade(Base_Color=(.01, .01, .012), Roughness=.6, Emission_Color=wash, Emission_Strength=s.span(far, .15, .85, .80, .52))
        picture = kit.Build()
        self._sheet(picture, 0, 0, 1, 1, 0, face)
        pale, ink = glow("Screen rule", (.36, .43, .47), .75), glow("Screen ink", (.012, .020, .045), .7)
        self.left, self.right, self.low, self.high = .125, .945, .125, .735
        for i in range(5):
            v = self.low + (self.high - self.low) * i / 4
            self._sheet(picture, self.left, v - .0014, self.right, v + .0014, 1, pale if i else ink)
            self.word(str(25 * i), .040, .085, v, ink)
        for i in range(6):
            u = self.left + (self.right - self.left) * i / 5
            self._sheet(picture, u - .0010, self.low, u + .0010, self.high, 1, pale if i else ink)
            self.word(str(i + 1), .038, u, .068, ink)
        self._sheet(picture, self.left - .0022, self.low - .0030, self.right, self.low + .0030, 2, ink)
        self._sheet(picture, self.left - .0022, self.low - .003, self.left + .0022, self.high + .02, 2, ink)
        self._sheet(picture, .036, .952 - .108, .964, .952 - .104, 2, ink)
        picture.done("Graph paper")
        self.word("WK", .032, .072, .068, ink)
        self.word("RESORT SCORE", .062, .325, .905, ink, bold=True)

        self.points = [on_screen(self.left + (self.right - self.left) * u, self.low + (self.high - self.low) * v, 4) for u, v in score_curve()]
        curve: Any = bpy.data.curves.new("Score line", "CURVE")
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", .0115, 2
        line = curve.splines.new("POLY")
        line.points.add(len(self.points) - 1)
        for vertex, p in zip(line.points, self.points, strict=True):
            vertex.co = (*p, 1.)
        curve.bevel_factor_mapping_end = "RESOLUTION"
        curve.materials.append(glow("Score green", (.004, .26, .20), .85))
        self.line = curve
        trace: Any = bpy.data.objects.new("Score line", curve)
        bpy.context.scene.collection.objects.link(trace)
        # Flattened against the screen, the tube reads as a drawn line.
        trace.scale.y, trace.location.y = .02, self.points[0].y * .98

        self.marker = self._disc("Score marker", .030, glow("Marker red", (.80, .035, .028), 1.), 6)
        self._disc("Marker heart", .012, glow("Marker white", (.9, .88, .82), 1.), 7).parent = self.marker
        self.banner = kit.empty("High score card", on_screen(.355, .60, 8))
        self.banner.rotation_euler.y = -.10
        card = kit.Build()
        card._emit([(-.44, 0, -.115), (.44, 0, -.115), (.44, 0, .115), (-.44, 0, .115)], [(0, 1, 2, 3)], [(0, 0)] * 4,
                   glow("Banner gold", (.80, .46, .11), .95))
        card._emit([(-.428, -.0004, -.103), (.428, -.0004, -.103), (.428, -.0004, .103), (-.428, -.0004, .103)], [(0, 1, 2, 3)], [(0, 0)] * 4,
                   glow("Banner red", (.50, .010, .018), 1.))
        card.done("High score banner", self.banner)
        kit.lettering("HIGH SCORE", .092, glow("Banner cream", (.92, .87, .74), 1.1), parent=self.banner, at=(0, -.0010, 0), depth=.0002, bold=True,
                      sans=True)
        glass = kit.Build()
        self._sheet(glass, 0, 0, 1, 1, 24, kit.pane((.97, .97, .97)))
        glass.done("Monitor glass")

    @staticmethod
    def _sheet(build: kit.Build, x0: float, z0: float, x1: float, z1: float, layer: int, mat: Any) -> None:
        corners = [on_screen(x, z, layer)[:] for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
        build._emit(corners, [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], mat)

    @staticmethod
    def word(text: str, size: float, x: float, z: float, mat: Any, bold: bool = False) -> None:
        kit.lettering(text, size, mat, at=on_screen(x, z, 3), depth=.0002, bold=bold, sans=True)

    @staticmethod
    def _disc(name: str, radius: float, mat: Any, layer: int) -> Any:
        build = kit.Build()
        build._emit([(radius * cos(a), -.0004 * layer, radius * sin(a)) for a in (2 * pi * i / 40 for i in range(40))], [tuple(range(40))], [(0, 0)] * 40,
                    mat)
        return build.done(name)

    def show(self, progress: float, reveal: float) -> Vector:
        """Draw the line up to `progress` and open the banner. Returns the tip of the line."""
        end = len(self.points) - 1
        self.line.bevel_factor_end = progress
        k = min(end - 1, int(progress * end))
        tip = self.points[k].lerp(self.points[k + 1], progress * end - k)
        self.marker.location = (tip.x, CENTRE.y, tip.z)
        size = max(.0001, reveal + .10 * sin(pi * reveal) * reveal)
        self.banner.scale = (size, 1., size)
        return tip


def spotlight(name: str, at: kit.Point, target: kit.Point, watts: float, size: float, color: kit.RGB, *, seen: bool = False) -> Any:
    data: Any = bpy.data.lights.new(name, "AREA")
    data.shape, data.size, data.energy, data.color = "DISK", size, watts, color
    obj: Any = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = at
    obj.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    obj.visible_camera = seen
    return obj


def studio() -> None:
    """Fabric panels, walnut slats, a lit fascia with the programme name, and a dark rubber floor."""
    back, dark = kit.Build(), kit.lacquer((.020, .016, .030), rough=.5)
    back.box((0, 2.90, 1.9), (9., .10, 3.8), dark, bevel=0.)
    violet, walnut = kit.cloth("linen", (.085, .040, .165), sheen=.3), kit.veneer("walnut", gloss=.35)
    for k in range(9):
        x = -4.0 + k * 1.0
        if k % 2:
            # Acoustic slats with a shadow gap.
            for i in range(9):
                back.box((x - .44 + .11 * i, 2.76, 1.30), (.052, .06, 2.36), walnut, bevel=.003, grain=2)
        else:
            for z, tall in ((.63, 1.04), (1.83, 1.28)):
                back.box((x, 2.79, z), (.962, .07, tall), violet, bevel=.014)
    brass = kit.brass(age=.25)
    for z in (2.545, 3.065):
        back.box((0, 2.62, z), (9., .040, .016), brass, bevel=.002)
    back.box((0, 2.68, 2.805), (9., .12, .50), kit.lacquer((.040, .030, .085), rough=.24), bevel=.004)
    back.box((0, 2.60, .10), (9., .30, .20), dark, bevel=.01)
    floor = kit.lacquer((.030, .028, .034), rough=.26, name="Studio floor")
    back.box((0, 0, -.02), (12., 9., .04), floor, bevel=0.)
    back.done("Studio set")
    letters = glow("Lit letters", (1., .80, .50), 2.6)
    kit.lettering("ISLAND BULLETIN", .205, letters, at=(-.62, 2.598, 2.80), depth=.018, sans=True, spacing=1.08)
    # Returns of opal acrylic behind each letter throw a halo on the fascia.
    kit.lettering("ISLAND BULLETIN", .209, kit.porcelain((.6, .5, .4)), at=(-.62, 2.608, 2.80), depth=.012, sans=True, spacing=1.068)
    tally = kit.Build()
    tally.box((1.72, 2.585, 2.80), (.66, .06, .26), kit.lacquer((.016, .015, .017), rough=.3), bevel=.006)
    tally.box((1.72, 2.553, 2.80), (.62, .004, .22), glow("Tally red", (.80, .018, .012), 1.3), bevel=.001)
    tally.done("Tally light")
    kit.lettering("LIVE", .125, glow("Tally white", (1., .93, .84), 2.4), at=(1.72, 2.5500, 2.80), depth=.001, bold=True, sans=True, spacing=1.15)


def news_desk() -> None:
    """A curved presenter's desk, 0.98 m high: walnut fins under a dark stone top, with a lit reveal."""
    build, walnut, stone = kit.Build(), kit.veneer("walnut", gloss=.45), kit.marble("black", polish=.7)
    middle, radius = Vector((1.02, 3.05, 0)), 2.95
    arc = [(-.44 + .92 * i / 36) for i in range(37)]

    def at(a: float, r: float) -> tuple[float, float]:
        return middle.x + r * sin(a), middle.y - r * cos(a)

    for inner, outer, z0, z1, mat in ((radius - .62, radius + .06, .945, .985, stone), (radius - .50, radius - .07, 0., .09, None)):
        points, uvs, n = [], [], 5
        for a in arc:
            for r, z in ((inner, z1), (outer - .006, z1), (outer, z1 - .006), (outer, z0), (inner, z0)):
                points.append((*at(a, r), z))
                uvs.append((r * a * (1 if z == z1 else 1.02), r + z))
        faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(36) for i in range(n)]
        faces = [tuple(reversed(f)) for f in faces]
        flat = [(points[f[k]], uvs[f[k]]) for f in faces for k in range(4)]
        build._emit([p for p, _ in flat], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(faces))], [u for _, u in flat],
                    mat or kit.lacquer((.016, .014, .018), rough=.35))
        for end in (0, 36):
            ring = points[end * n:end * n + n]
            build._emit(ring, [tuple(range(n)) if end else tuple(reversed(range(n)))], [(p[1], p[2]) for p in ring], stone)
    count = 46
    for k in range(count):
        a = arc[0] + (arc[-1] - arc[0]) * (k + .5) / count
        x, y = at(a, radius - .035)
        build.box((x, y, .50), (.043, .050, .80), walnut, bevel=.004, turn=Matrix.Rotation(a, 3, "Z"), grain=2)
    back = [(*at(a, radius - .070), z) for z in (.09, .945) for a in arc]
    build.grid(back, 37, kit.lacquer((.020, .016, .024), rough=.6), [(p[0], p[2]) for p in back])
    build.done("Presenter's desk")
    strip = kit.Build()
    line = [(*at(a, radius + .006), .936) for a in arc]
    strip.tube(line, .0035, glow("Desk light line", (1., .66, .36), 6.), sides=8)
    strip.done("Desk light line")


def microphone(at: kit.Point) -> None:
    build, black, metal = kit.Build(), kit.lacquer((.014, .013, .014), rough=.42), kit.steel(age=.2)
    x, y, z = at
    build.lathe(at, [(.050, 0), (.052, .004), (.049, .016), (.034, .022), (.012, .026), (.009, .034)], black)
    neck = [(x, y, z + .03), (x, y + .004, z + .14), (x - .02, y + .02, z + .24), (x - .07, y + .055, z + .31)]
    build.tube([Vector(neck[0]).lerp(Vector(neck[-1]), t).lerp(Vector(neck[1 if t < .5 else 2]), .85 * sin(pi * t))[:] for t in (i / 20 for i in range(21))],
               .0042, metal, sides=12)
    aim = Matrix.Rotation(-.9, 3, "Y") @ Matrix.Rotation(-.5, 3, "X")
    build.lathe(neck[-1], [(.007, -.02), (.0085, -.018), (.0085, .004), (.0145, .010), (.0165, .022), (.0150, .040), (.009, .050), (0, .053)], black, turn=aim,
                segments=28)
    build.done("Desk microphone")


def abhurry() -> Any:
    scene: Any = bpy.context.scene
    world = bpy.data.worlds.new("Dark studio")
    if not world.node_tree:
        world.use_nodes = True
    fill: Any = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    fill.inputs[0].default_value, fill.inputs[1].default_value = (.30, .34, .50, 1), .035
    scene.world = world
    view = scene.view_settings
    view.view_transform, view.look, view.exposure = "AgX", "AgX - Medium High Contrast", .25
    studio()
    news_desk()
    display = Display()
    microphone((1.62, .36, .985))
    kit.tumbler(.6, "water", at=(1.40, .34, .985))
    notes = kit.paper_stack(9, at=(.98, .33, .985), seed=3)
    kit.prop("stationery_supplies", "pen_fancy", at=(1.19, .30, .989), turn=.5)

    # Key from camera left through a large frame, a weaker cool fill, a hard rim, and coloured wash on the panels.
    spotlight("Key softbox", (-1.5, -2.3, 3.0), (1.0, .95, 1.35), 150., 1.1, (1., .87, .74))
    spotlight("Fill softbox", (2.9, -2.6, 2.4), (.9, .95, 1.2), 42., 1.6, (.78, .86, 1.))
    spotlight("Hair light", (2.1, 2.45, 3.1), (1.0, .95, 1.6), 70., .28, (.86, .90, 1.))
    for x in (-3., -1., 1., 3.):
        spotlight("Panel wash", (x, 2.52, .22), (x, 2.82, 1.7), 9., .20, (.55, .32, 1.))
    spotlight("Fascia wash", (0., 1.6, 3.7), (0., 2.7, 2.8), 26., .9, (.80, .78, 1.))

    camera_data: Any = bpy.data.cameras.new("News camera")
    camera: Any = bpy.data.objects.new("News camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.lens, camera_data.clip_start = 50, .1
    camera_data.dof.use_dof, camera_data.dof.aperture_fstop = True, 4.

    def pose(q: float) -> None:
        t = q * SECONDS
        display.show(.02 + .98 * min(1., q / .94), ease(.79, .848, q))
        notes.rotation_euler.z = .10 * exp(-((t - .8) / .35) ** 2)
        push = ease(-.1, 1.1, q)
        at, target = Vector((-.12 + .22 * push, -4.95 + .38 * push, 1.62)), Vector((.02 - .02 * push, 1.3, 1.66))
        camera.location = at
        camera.rotation_euler = (target - at).to_track_quat("-Z", "Y").to_euler()
        camera_data.dof.focus_distance = (Vector((.9, .95, 1.6)) - at).length

    return pose


def setup(name: str) -> Any:
    return {"abhurry": abhurry}[name]()
