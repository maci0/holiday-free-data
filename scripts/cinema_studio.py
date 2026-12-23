"""The island bulletin studio, where the resort score climbs to a new record."""

from math import cos, pi, sin
from typing import Any

import bpy
import cinema_interiors as kit
import cinema_people as people
import cinema_wardrobe as wardrobe
from cinema_look import aim, camera, grade, lens
from cinema_staging import Mark, bump, drift, ease, fit_hands, idle, pulse, rest_hand
from film_timing import duration, frame_rate
from mathutils import Matrix, Vector

# The display stands left of the desk. Its picture area is SCREEN wide and high around CENTRE.
CENTRE = Vector((-.98, 1.55, 1.62))
SCREEN = (1.86, 1.40)
SECONDS = duration("abhurry") - 1 / frame_rate("abhurry", "FILMHI")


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
            self.word(str(25 * i), .060, .078, v, ink)
        for i in range(6):
            u = self.left + (self.right - self.left) * i / 5
            self._sheet(picture, u - .0010, self.low, u + .0010, self.high, 1, pale if i else ink)
            self.word(str(i + 1), .058, u, .060, ink)
        self._sheet(picture, self.left - .0022, self.low - .0030, self.right, self.low + .0030, 2, ink)
        self._sheet(picture, self.left - .0022, self.low - .003, self.left + .0022, self.high + .02, 2, ink)
        self._sheet(picture, .036, .952 - .108, .964, .952 - .104, 2, ink)
        picture.done("Graph paper")
        self.word("WK", .046, .058, .060, ink)
        self.word("RESORT SCORE", .098, .36, .905, ink, bold=True)

        self.points = [on_screen(self.left + (self.right - self.left) * u, self.low + (self.high - self.low) * v, 4) for u, v in score_curve()]
        curve: Any = bpy.data.curves.new("Score line", "CURVE")
        curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", .0115, 2
        line = curve.splines.new("POLY")
        line.points.add(len(self.points) - 1)
        for vertex, p in zip(line.points, self.points, strict=True):
            vertex.co = (*p, 1.)
        curve.bevel_factor_mapping_end = "RESOLUTION"
        curve.materials.append(glow("Score green", (.004, .26, .20), .5))
        self.line = curve
        trace: Any = bpy.data.objects.new("Score line", curve)
        bpy.context.scene.collection.objects.link(trace)
        # Flattened against the screen, the tube reads as a drawn line.
        trace.scale.y, trace.location.y = .02, self.points[0].y * .98

        self.marker = self._disc("Score marker", .030, glow("Marker red", (.80, .014, .010), .42), 6)
        self._disc("Marker heart", .012, glow("Marker white", (.9, .88, .82), 1.), 7).parent = self.marker
        self.banner = kit.empty("High score card", on_screen(.355, .60, 8))
        self.banner.rotation_euler.y = -.10
        card = kit.Build()
        card._emit([(-.44, 0, -.115), (.44, 0, -.115), (.44, 0, .115), (-.44, 0, .115)], [(0, 1, 2, 3)], [(0, 0)] * 4,
                   glow("Banner gold", (.80, .46, .11), .95))
        card._emit([(-.428, -.0004, -.103), (.428, -.0004, -.103), (.428, -.0004, .103), (-.428, -.0004, .103)], [(0, 1, 2, 3)], [(0, 0)] * 4,
                   glow("Banner red", (.50, .006, .010), .52))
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
    back.box((0, 2.90, 2.4), (9., .10, 4.8), dark, bevel=0.)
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
    back.box((0, 2.68, 2.805), (9., .12, .50), kit.lacquer((.040, .030, .085), rough=.36), bevel=.004)
    back.box((0, 2.60, .10), (9., .30, .20), dark, bevel=.01)
    floor = kit.lacquer((.030, .028, .034), rough=.26, name="Studio floor")
    back.box((0, 0, -.02), (12., 9., .04), floor, bevel=0.)
    back.done("Studio set")
    letters = glow("Lit letters", (1., .80, .50), 2.6)
    kit.lettering("ISLAND BULLETIN", .205, letters, at=(-.62, 2.598, 2.80), depth=.018, sans=True, spacing=1.08)
    # Returns of opal acrylic behind each letter throw a halo on the fascia.
    kit.lettering("ISLAND BULLETIN", .209, kit.porcelain((.6, .5, .4)), at=(-.62, 2.608, 2.80), depth=.012, sans=True, spacing=1.068)
    tally = kit.Build()
    tally.box((1.55, 2.585, 2.80), (.66, .06, .26), kit.lacquer((.016, .015, .017), rough=.3), bevel=.006)
    tally.box((1.55, 2.553, 2.80), (.62, .004, .22), glow("Tally red", (.80, .008, .005), .36), bevel=.001)
    tally.done("Tally light")
    kit.lettering("LIVE", .125, glow("Tally white", (1., .93, .84), 1.5), at=(1.55, 2.5500, 2.80), depth=.001, bold=True, sans=True, spacing=1.15)


def lamp_bar() -> None:
    """A pipe with theatre lamps over the set, seen at the top of the frame."""
    build, black = kit.Build(), kit.lacquer((.017, .016, .018), rough=.5)
    build.tube([(-4.2, 2.15, 3.62), (4.2, 2.15, 3.62)], .024, kit.steel(age=.5), sides=16)
    for k, x in enumerate((-2.45, -.95, .55, 2.05)):
        lean = Matrix.Rotation(.5 + .1 * (k % 2), 3, "X") @ Matrix.Rotation(.25 * (1 - k / 1.5), 3, "Y")
        middle = Vector((x, 2.10, 3.36))
        build.box((x, 2.15, 3.585), (.045, .06, .11), black, bevel=.004)
        for side in (-1, 1):
            build.box((x + side * .118, 2.13, 3.46), (.006, .035, .24), black, bevel=.001)
        build.box((x, 2.14, 3.575), (.24, .035, .006), black, bevel=.001)
        build.lathe(middle[:], [(0, .17), (.060, .168), (.082, .150), (.085, .06), (.098, .055), (.098, -.095), (.106, -.10), (.106, -.112), (.088, -.112), (.086, -.07), (0, -.062)],
                    black, segments=32, turn=lean)
        for a, wide in ((0., .20), (pi / 2, .16), (pi, .20), (3 * pi / 2, .16)):
            flap = lean @ Matrix.Rotation(a, 3, "Z")
            build.box((middle + flap @ Vector((0, .135, -.165)))[:], (wide, .004, .13), black, bevel=.001, turn=flap @ Matrix.Rotation(.5, 3, "X"))
        lamp = kit.Build()
        lamp.lathe((middle + lean @ Vector((0, 0, -.068)))[:], [(.084, 0), (.05, -.012), (0, -.018)], glow("Lamp lens", (1., .80, .56), 2.2), turn=lean)
        lamp.done("Lamp lens")
    build.done("Lamp bar")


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


def anchor(display: Display) -> Any:
    """The presenter, the notes and the graph. Paper .6 s, latch 1.2 s, pencil 3.1 s, page 4.6 s, chime 8.4 s, knock 9.4 s."""
    who = people.person("bruno", eyes="brown", pupil=.0021)
    navy = "#1d2842"
    wardrobe.dress(who, "suit", {"jacket": navy, "trousers": navy, "shirtfront_tie": {"main": "#e4e5e2", "second": "#7c191d"}})
    wardrobe.shoes(who, "lace", "#2a1a12")
    wardrobe.hair(who, "side_part", "dark", seed=3)
    fit_hands(who)
    place = Mark(.98, 1.04, 0, people.facing(-.42, -1))
    top, rest = .985, Vector((.93, .555, .985))
    notes = kit.paper_stack(9, at=rest, turn=pi, seed=3)
    page = kit.sheet(at=rest + Vector((0, 0, .0030)), turn=pi, seed=5)

    def pose(q: float) -> None:
        t = q * SECONDS
        tip = display.show(.02 + .98 * min(1., q / .94), ease(.79, .848, q))
        chime, knock = ease(8.3, 8.75, t), pulse(9.0, 9.33, 9.6, 9.95, t)

        # The stack stands on its near edge while he knocks it straight.
        tilt = 1.32 * pulse(-.8, -.1, .88, 1.30, t)
        hop = .030 * tilt * (abs(sin(pi * (t - .62) / .30)) if .32 < t < .92 else 0.)
        near = rest + Vector((0, .1485, hop + .010 * tilt))
        for sheet_, layer in ((notes, 0.), (page, .0030)):
            lift = Matrix.Rotation(-tilt, 3, "X")
            sheet_.rotation_euler = (-tilt, 0, pi)
            sheet_.location = near + lift @ Vector((0, -.1485, layer))
        # At 4.6 s the top page slides over to his left.
        turned = ease(4.62, 5.35, t)
        if turned:
            page.location += Vector((.235 * turned, .012 * sin(pi * turned), .055 * sin(pi * turned)))
            page.rotation_euler = (-.16 * sin(pi * turned), .30 * sin(pi * turned), pi - .10 * turned)

        who.reset()
        who.stand(place.at, place.heading - .30 * ease(2.6, 3.4, t) + .16 * ease(8.9, 9.6, t), shift=.5 * drift(t, 2.))
        idle(who, t, 2., people.blinks)
        toward = pulse(2.70, 3.50, 8.92, 9.75, t) * (1 - .82 * pulse(4.35, 5.0, 5.35, 6.0, t))
        who.spine(bend=.10 * pulse(-.5, 0., 1.0, 1.7, t) + .05 * pulse(4.4, 4.8, 5.2, 5.6, t), twist=-.22 * toward)

        # Hands on the edges of the stack, then flat on the desk.
        for side, sign in (("L", 1), ("R", -1)):
            held = near + Matrix.Rotation(-tilt, 3, "X") @ Vector((sign * .108, -.165, 0))
            palm = Vector((-sign, 0, 0))
            fingers = Vector((-sign * .10, -.72, .42)).normalized()
            who.arm(side, held - fingers * .095 - palm * .026, palm=palm, fingers=fingers, elbow=place(sign * .75, -.20, 1.08), blend=1.)
            who.hand(side, "flat", .75)
            who.hand(side, "relaxed", .35)
            down = ease(.96, 1.80, t)
            beat = .035 * (bump(1.75, .13, t) + bump(2.25, .13, t)) if side == "R" else 0.
            rest_hand(who, side, Vector((.95 + sign * .23, .735, 0)), top + beat, Vector((-sign * .12, .05, -1)), Vector((-sign * .45, -1, 0)),
                      elbow=place(sign * .75, -.20, 1.08), blend=down)

        # An open hand rides up beside the line.
        shoulder = place(-.21, .02, 1.45)
        way = Vector((tip.x + .18, 1.15, tip.z + .02)) - shoulder
        # Between desk and graph the hand swings out in front of him, so the elbow does not fold.
        reach = shoulder + way.normalized() * (.50 + .03 * sin(t * 2.3)) + Vector((0, -.10, .012 * sin(t * 3.1))) + place.way(-.04, .20, 0) * 4 * (1 - toward)
        who.arm("R", reach, palm=Vector((-.25, -.75, .75)), fingers=way.normalized() + Vector((0, -.05, .10)), elbow=place(-.55, .1, .95), blend=toward)
        who.hand("R", "open", .75 * toward)

        # Left hand turns the page and later raps on the desk.
        grab = pulse(4.25, 4.62, 5.35, 5.8, t)
        corner = page.matrix_basis @ Vector((-.095, -.02, 0))
        who.arm("L", corner + Vector((.055, .125, .055)), palm=Vector((-.45, 0, -1)), fingers=Vector((-.45, -1, -.35)), elbow=place(.6, -.1, 1.1), blend=grab)
        who.hand("L", "pinch", grab)
        rap = .055 * (1 - bump(9.36, .055, t)) * (1 - bump(9.62, .05, t))
        who.arm("L", Vector((1.14, .70, top + .076 + rap)), palm=Vector((-.5, .1, -1)), fingers=Vector((-.35, -1, -.1)), elbow=place(.6, -.1, 1.15), blend=knock)
        who.hand("L", "fist", .8 * knock)

        lens_at = bpy.context.scene.camera.location if bpy.context.scene.camera else Vector((0, -4.9, 1.62))
        gaze = lens_at.lerp(tip, toward)
        gaze = gaze.lerp(rest + Vector((0, 0, .12)), max(pulse(-.8, -.2, .75, 1.1, t), pulse(4.15, 4.80, 5.05, 5.70, t)))
        who.look(gaze, head=.72)
        who.say("good evening here is the resort score", t, start=1.2, pace=26.)
        who.say("and it climbs and climbs week after week", t, start=5.4, pace=16.)
        who.say("a new record", t, start=8.75, pace=14.)
        who.face(smile=.25 + .30 * ease(1.0, 1.5, t) + .40 * chime, grin=.25 * chime, brow_up=.25 * pulse(1.6, 1.9, 2.2, 2.6, t) + .85 * pulse(8.3, 8.55, 9.2, 9.8, t),
                 wide=.35 * pulse(8.3, 8.5, 8.9, 9.3, t))
        who.update()

    return pose


def abhurry() -> Any:
    scene: Any = bpy.context.scene
    world = bpy.data.worlds.new("Dark studio")
    if not world.node_tree:
        world.use_nodes = True
    fill: Any = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    fill.inputs[0].default_value, fill.inputs[1].default_value = (.30, .34, .50, 1), .035
    scene.world = world
    grade(exposure=.25)
    lens(vignette=.18, bloom=.05)
    studio()
    lamp_bar()
    news_desk()
    display = Display()
    microphone((1.37, .36, .985))
    kit.tumbler(.6, "water", at=(.40, .47, .985))
    presenter = anchor(display)

    # Key from camera left through a large frame, a weaker cool fill, a hard rim, and coloured wash on the panels.
    # The key stands so far left that neither the monitor glass nor the fascia mirrors it to the camera.
    spotlight("Key softbox", (-4.7, -1.8, 3.3), (1.0, .95, 1.35), 420., 1.3, (1., .87, .74))
    spotlight("Fill softbox", (2.9, -2.6, 2.4), (.9, .95, 1.2), 42., 1.6, (.78, .86, 1.))
    spotlight("Hair light", (2.1, 2.45, 3.1), (1.0, .95, 1.6), 70., .28, (.86, .90, 1.))
    for x in (-2., 0., 2., 4.):
        spotlight("Panel wash", (x, 2.48, .22), (x, 2.82, 1.5), 20., .20, (.55, .32, 1.))
    spotlight("Fascia wash", (0., 1.6, 3.7), (0., 2.7, 2.8), 26., .9, (.80, .78, 1.))

    cam = camera(38.2, fstop=3.6)

    def pose(q: float) -> None:
        push = ease(-.1, 1.1, q)
        at, target = Vector((-.12 + .22 * push, -4.95 + .38 * push, 1.62)), Vector((-.17 + .02 * push, 1.3, 1.56))
        aim(cam, at, target, focus=Vector((.95, 1.0, 1.6)))
        presenter(q)

    return pose
