"""Three quiet endings: a nap under a palm, clover for a cow, and an afternoon on the porch.

setup(name) builds aboeko, abfries or abrente and returns pose(q), which depends on q alone.
"""

from collections.abc import Callable, Sequence
from itertools import pairwise
from math import asin, atan2, pi, sin
from typing import Any

import bpy
import cinema_flora as flora
import cinema_interiors as interiors
import numpy as np
from cinema_shore import add_haze, distant_sea
from film_timing import duration
from mathutils import Matrix, Vector

Pose = Callable[[float], None]
RGB = tuple[float, float, float]


def ease(a: float, b: float, q: float) -> float:
    t = min(1., max(0., (q - a) / (b - a)))
    return t * t * (3 - 2 * t)


def pulse(a: float, b: float, c: float, d: float, q: float) -> float:
    return ease(a, b, q) * (1 - ease(c, d, q))


# ---------------------------------------------------------------- light and lens

def daylight(toward: Sequence[float], power: float, color: RGB, *, sky: float = .1, exposure: float = 0., angle: float = .0095,
             air: float = 1., dust: float = 1.5) -> bpy.types.Object:
    """A physical sky with a matching sun lamp. Toward points from the scene to the sun."""
    scene: Any = bpy.context.scene
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = exposure
    aim = Vector(toward).normalized()
    world: Any = bpy.data.worlds.new("Island sky")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    dome = nodes.new("ShaderNodeTexSky")
    dome.sky_type = "MULTIPLE_SCATTERING"
    dome.sun_disc = False
    dome.sun_elevation, dome.sun_rotation = asin(aim.z), atan2(aim.x, aim.y)
    dome.air_density, dome.aerosol_density = air, dust
    ground = next(n for n in nodes if n.type == "BACKGROUND")
    ground.inputs[1].default_value = sky
    links.new(dome.outputs[0], ground.inputs[0])
    lamp: Any = bpy.data.lights.new("Sun", "SUN")
    lamp.energy, lamp.color, lamp.angle = power, color, angle
    sun = bpy.data.objects.new("Sun", lamp)
    sun.rotation_euler = aim.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    return sun


class Lens:
    """A camera on a tripod head: aim it, focus it, and add the small drift of an operator's hands."""

    def __init__(self, focal: float, fstop: float, unrest: float = .0016) -> None:
        scene: Any = bpy.context.scene
        self.data: Any = bpy.data.cameras.new("Film camera")
        self.data.lens, self.data.clip_start, self.data.clip_end = focal, .05, 40_000
        self.data.dof.use_dof = True
        self.data.dof.aperture_fstop = fstop
        self.data.dof.aperture_blades = 7
        self.body = bpy.data.objects.new("Film camera", self.data)
        scene.collection.objects.link(self.body)
        scene.camera = self.body
        self.unrest = unrest

    def aim(self, eye: Sequence[float], target: Sequence[float], focus: Sequence[float], seconds: float) -> None:
        eye, target = Vector(eye), Vector(target)
        reach = (target - eye).length
        drift = Vector((sin(seconds * .83) + .5 * sin(seconds * 1.91 + 1), 0, .7 * sin(seconds * .67 + 2) + .4 * sin(seconds * 2.3)))
        self.body.location = eye
        self.body.rotation_euler = (target + drift * self.unrest * reach - eye).to_track_quat("-Z", "Y").to_euler()
        self.data.dof.focus_distance = max(.3, (Vector(focus) - eye).length)


# ---------------------------------------------------------------- the porch

def _shutter(build: interiors.Build, x0: float, width: float, height: float, face: float, mat: Any, *, swing: float = 0., slats: int = 34) -> None:
    """One louvred leaf hinged at x0, with its face toward -Y."""
    hand = 1 if width > 0 else -1
    wide = abs(width)
    build.frame = Matrix.Translation((x0, face, 0)) @ Matrix.Rotation(-hand * swing, 4, "Z") @ Matrix.Diagonal((hand, 1, 1, 1))
    for x in (.045, wide - .045):
        build.box((x, 0, height / 2), (.09, .042, height), mat, bevel=.004)
    for z, tall in ((.09, .18), (height * .46, .11), (height - .06, .12)):
        build.box((wide / 2, 0, z), (wide - .18, .038, tall), mat, bevel=.004)
    spans = ((.18, height * .46 - .055), (height * .46 + .055, height - .12))
    total = sum(b - a for a, b in spans)
    for a, b in spans:
        count = max(2, round(slats * (b - a) / total))
        pitch = (b - a) / count
        for i in range(count):
            build.box((wide / 2, .004, a + (i + .5) * pitch), (wide - .176, .009, pitch * 1.18), mat, bevel=.002, turn=Matrix.Rotation(-.62, 3, "X"))
    build.frame = Matrix()


def _porch(garden: flora.Garden) -> None:
    coral = flora.textured("red_plaster_weathered", 2.4, saturation=1.1, value=1.02, relief=1.6, grime=.45)
    stone = flora.textured("stone_tiles", 2.3, saturation=.55, value=1.75, relief=1.5, grime=.4)
    paint = flora.textured("wood_peeling_paint_weathered", 1.1, saturation=.85, value=1.55, relief=1.2, grime=.3)
    boards = flora.textured("weathered_planks", 1.6, saturation=.9, value=1.5, relief=1.3)
    lime = interiors.plaster((.70, .64, .53), rough=.86)
    dark = interiors.plaster((.030, .026, .022))
    house = interiors.Build()
    left, corner, wall, tall = -8., 2.35, 3.3, 3.05
    door, high = (-.98, 1.52), 2.34
    for x0, x1, z0, z1 in ((left, door[0], 0, tall), (door[1], corner, 0, tall), (*door, high, tall)):
        house.box(((x0 + x1) / 2, wall + .15, (z0 + z1) / 2), (x1 - x0, .30, z1 - z0), coral, bevel=.012, grain=2)
    house.box((corner - .15, wall + 3.4, tall / 2), (.30, 6.2, tall), coral, bevel=.012, grain=2)
    # A limewashed plinth and casing, with the dark room behind the shutters.
    for x0, x1 in ((left, door[0] - .11), (door[1] + .11, corner + .012)):
        house.box(((x0 + x1) / 2, wall - .010, .17), (x1 - x0, .032, .34), lime, bevel=.006)
    for x in (door[0] - .055, door[1] + .055):
        house.box((x, wall - .012, high / 2 + .05), (.11, .05, high + .10), lime, bevel=.005)
    house.box(((door[0] + door[1]) / 2, wall - .012, high + .10), (door[1] - door[0] + .30, .06, .16), lime, bevel=.006)
    house.box(((door[0] + door[1]) / 2, wall + 1.5, 1.2), (3.4, .1, 2.6), dark)
    middle = (door[0] + door[1]) / 2
    _shutter(house, door[0] + .008, middle - door[0] - .012, high - .02, wall + .045, paint)
    _shutter(house, door[1] - .008, -(door[1] - middle - .012), high - .02, wall + .045, paint, swing=.16)
    house.box((-2.2, .45, -.10), (12.6, 5.9, .20), stone, bevel=.02, grain=0)
    house.box((3.2, 6.5, -.10), (1.7, 6.3, .20), stone, bevel=.02, grain=0)
    # Roof boards rest on joists and a plate carried by turned posts.
    house.box((-2., .6, 2.86), (13.2, 6.1, .035), boards, bevel=0, grain=0)
    house.box((3.2, 6.6, 2.86), (2.4, 6.2, .035), boards, bevel=0, grain=0)
    for i in range(19):
        house.box((-7.6 + i * .62, .55, 2.775), (.075, 5.8, .13), boards, bevel=.006)
    house.box((-2., -2.12, 2.65), (13., .15, .19), boards, bevel=.008)
    house.box((3.92, 3.6, 2.65), (.15, 11.6, .19), boards, bevel=.008)
    for x, y in ((-6.4, -2.12), (-3.35, -2.12), (3.92, -2.12), (3.92, 3.15), (3.92, 7.3)):
        house.box((x, y, .11), (.24, .24, .22), lime, bevel=.012)
        house.box((x, y, 1.36), (.135, .135, 2.50), boards, bevel=.012)
        house.box((x, y, 2.50), (.20, .20, .06), boards, bevel=.008)
    house.done("Guest house porch")
    flora.scan("potted_plant_01", (1.98, 2.86, 0), turn=.8, size=.86)
    pot = interiors.prop("potted_plant_02", at=(-1.62, 2.72, 0), turn=2.1, size=1.15)
    pot.name = "Philodendron in a clay pot"
    for i, (x, y, r) in enumerate(((-1.12, 2.92, 1.25), (1.52, 2.98, .95), (3.55, 2.65, 1.3))):
        flora.scan("planter_pot_clay", (x, y, 0), turn=i * 2.2, size=r)
        garden.plant(("anthurium", "periwinkle", "fern")[i], (x, y, .20 * r), size=(.5, .42, .75)[i], which=i)


def _porch_garden(garden: flora.Garden) -> None:
    """Lawn, shrubs and palms beyond the corner of the house, falling away to the sea."""
    def height(x: Any, y: Any) -> Any:
        away = np.maximum(0, np.hypot(x - 2, y - 3) - 9)
        return -.34 - .0042 * away**1.55 + .05 * np.sin(x * .7) * np.sin(y * .6)

    garden.ground((150, 150), height, "meadow", center=(18, 22), cells=200)
    clear = [(-2., 0., 9.)]
    garden.meadow((9.5, 9.5), (11, 14), height=.055, style="lawn", clear=clear, flowers=.25)
    garden.meadow((22, 26), (34, 34), height=.10, style="lawn", clear=[(9.5, 9.5, 7.)], coarse=True)
    garden.bush((5.3, 5.3, -.34), .75, flower="hibiscus")
    garden.bush((6.4, 8.8, -.34), 1.0, 1.7, flower="bougainvillea")
    garden.bush((9.4, 8.4, -.4), 1.1, flower=None, leaf="seagrape")
    garden.palm((7.9, 12.5, -.4), 3.1, species="areca")
    garden.palm((13.5, 19., -.8), 9.5, lean=1.6, turn=2.6)
    garden.palm((20., 24., -1.6), 11., lean=1.2, turn=.6, detail="far")
    garden.tree((24., 33., -2.4), "almond", 8., detail="far")


def _teacup(at: Sequence[float]) -> None:
    interiors.prop("tea_set_01", "saucer_circular_04", at=(at[0], at[1], at[2] + .001))
    interiors.prop("tea_set_01", "cup_small_01", at=(at[0], at[1], at[2] + .007), turn=.7)


def binocular_mask(view: Lens) -> Callable[[float], None]:
    """Two soft-edged circles in front of the lens. The returned function sets their radius, or hides them at 0."""
    mat: Any = bpy.data.materials.new("Binocular field stop")
    mat.use_nodes = True
    nodes, wire = mat.node_tree.nodes, mat.node_tree.links.new
    nodes.clear()
    uv, radius = nodes.new("ShaderNodeTexCoord").outputs["UV"], nodes.new("ShaderNodeValue")

    def math(kind: str, a: Any, b: Any) -> Any:
        node = nodes.new("ShaderNodeMath")
        node.operation = kind
        for i, value in enumerate((a, b)):
            if isinstance(value, (int, float)):
                node.inputs[i].default_value = value
            else:
                wire(value, node.inputs[i])
        return node.outputs[0]

    split = nodes.new("ShaderNodeSeparateXYZ")
    wire(uv, split.inputs[0])
    away = []
    for side in (-1, 1):
        dx = math("MULTIPLY", math("SUBTRACT", split.outputs[0], .5 + side * .148), 4 / 3)
        dy = math("SUBTRACT", split.outputs[1], .5)
        away.append(math("SQRT", math("ADD", math("MULTIPLY", dx, dx), math("MULTIPLY", dy, dy)), 0.))
    near = math("MINIMUM", *away)
    edge = nodes.new("ShaderNodeMapRange")
    edge.interpolation_type = "SMOOTHERSTEP"
    wire(math("SUBTRACT", near, radius.outputs[0]), edge.inputs[0])
    edge.inputs[1].default_value, edge.inputs[2].default_value = -.030, .006
    clear, black, mix = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeMixShader")
    black.inputs[0].default_value = (.0008, .0008, .0009, 1)
    wire(edge.outputs[0], mix.inputs[0])
    wire(clear.outputs[0], mix.inputs[1])
    wire(black.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    d = .08
    w = d * view.data.sensor_width / view.data.lens * .52
    h = .75 * w
    data = bpy.data.meshes.new("Field stop")
    data.from_pydata([(-w, -h, -d), (w, -h, -d), (w, h, -d), (-w, h, -d)], [], [(0, 1, 2, 3)])
    layer = data.uv_layers.new()
    for corner, place in zip(layer.uv, ((0, 0), (1, 0), (1, 1), (0, 1)), strict=True):
        corner.vector = place
    data.materials.append(mat)
    stop: Any = bpy.data.objects.new("Field stop", data)
    bpy.context.scene.collection.objects.link(stop)  # ty: ignore[possibly-missing-attribute]
    stop.parent = view.body
    stop.visible_shadow = stop.visible_diffuse = stop.visible_glossy = False

    def set_radius(value: float) -> None:
        stop.hide_render = value <= 0
        radius.outputs[0].default_value = value  # ty: ignore[invalid-assignment]

    return set_radius


# Rolling radius of the rocking chair's runners, and the height of its lowest point in the scan.
RUNNER, RUNNER_LOW, RUNNER_AT = .90, .102, -.165


def rolled(base: Sequence[float], heading: float, angle: float) -> Matrix:
    """World matrix of a chair that has rolled back by angle on its curved runners without slipping."""
    pivot = Vector((0, RUNNER_AT, RUNNER_LOW + RUNNER))
    return (Matrix.Translation(Vector(base)) @ Matrix.Rotation(heading, 4, "Z") @ Matrix.Translation((0, RUNNER * angle, -RUNNER_LOW))
            @ Matrix.Translation(pivot) @ Matrix.Rotation(-angle, 4, "X") @ Matrix.Translation(-pivot))


def porch() -> Pose:
    """An old man reads in his rocking chair, puts the book down and lifts his binoculars."""
    seconds = duration("abrente")
    daylight((-.50, -.80, .40), 5.2, (1., .80, .58), sky=.10, exposure=.15, angle=.012)
    garden = flora.Garden(seed=21, wind=3.2, heading=.5)
    _porch(garden)
    _porch_garden(garden)
    # These stand behind the camera and only throw moving shade across the wall.
    garden.palm((-7.6, -11.5, -.3), 7.2, lean=1.1, turn=.5)
    garden.palm((-4.2, -10.2, -.3), 5.4, lean=.6, turn=2.2)
    chair = flora.scan("Rockingchair_01", value=1.15)
    interiors.prop("side_table_tall_01", at=(-.72, 1.42, 0), size=.80)
    _teacup((-.66, 1.36, .609))
    base = (.08, 1.50, 0.)
    view = Lens(38, 3.2)
    mask = binocular_mask(view)

    def pose(q: float) -> None:
        t = seconds * q
        lift = ease(.655, .765, q)
        garden.sway(t)
        chair.matrix_world = rolled(base, 0., (.062 - .034 * lift) * sin(t * 2.05) + .02)
        push = ease(.02, .70, q)
        eye = (-1.92 + 1.12 * push, -3.15 + 2.42 * push, 1.58 - .10 * push)
        view.aim(eye, (.10 + .03 * push, 1.50, 1.0 + .13 * push), (.08, 1.35, 1.1), t)
        mask(0. if q < .925 else .80 - .50 * ease(.925, .992, q))

    return pose


# ---------------------------------------------------------------- the meadow

def _fence(line: Sequence[tuple[float, float]], height: flora.Height) -> None:
    """Split rails on leaning posts, each piece cut from its own stretch of weathered board."""
    wood = flora.textured("weathered_planks", 1.3, saturation=.55, value=2.2, relief=1.6)
    rng = np.random.default_rng(77)
    build = interiors.Build()
    tops = []
    for x, y in line:
        z = float(height(np.array(x), np.array(y)))
        lean = Vector((*rng.normal(0, .035, 2), 1.)).normalized()
        path = [Vector((x, y, z - .15)) + lean * s for s in (0., .35, .75, 1.16, 1.20)]
        build.tube(path, [.066, .062, .060, .055, .035], wood, sides=9)
        tops.append(Vector((x, y, z)))
    for a, b in pairwise(tops):
        for level in (.42, .84):
            offset = Vector((0, -.06, level + float(rng.normal(0, .02))))
            sag = float(rng.uniform(.0, .035))
            path = [a.lerp(b, s / 5) + offset + Vector((float(rng.normal(0, .012)), float(rng.normal(0, .010)), -sag * sin(pi * s / 5))) for s in range(6)]
            path[0] -= (b - a).normalized() * .12
            path[-1] += (b - a).normalized() * .12
            build.tube(path, [.030, .042, .045, .046, .042, .030], wood, sides=8)
    build.done("Split-rail fence")


def meadow_height(x: Any, y: Any) -> Any:
    """Gentle pasture that rolls down past the fence toward the sea."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    near = .035 * np.sin(x * .9 + y * .4) + .03 * np.sin(y * .8 + 1.)
    far = np.clip((y - 6) / 60, 0, 1)
    calm = np.clip(np.hypot(x - .2, y - .4) / 3 - .4, 0, 1)
    return near * calm + .22 * np.sin(x * .16 + 1) * np.clip(y / 14, 0, 1) - 9.5 * far**1.5 - .35 * np.clip((y - 2) / 8, 0, 1)


def meadow() -> Pose:
    """An old man feeds clover to his cow and strokes her brow."""
    seconds = duration("abfries")
    daylight((-.62, -.50, .62), 4.6, (1., .93, .82), sky=.10, exposure=.05)
    garden = flora.Garden(seed=33, wind=3.6, heading=.35)
    garden.ground((420, 420), meadow_height, "meadow", center=(0, 90), cells=280, focus=2.4)
    worn = [(-.35, .75, .24), (1.02, .2, .30)]
    garden.meadow((0, .6), (8.4, 7.6), height=.085, clear=worn, flowers=1.5)
    garden.meadow((0, 15.5), (42, 23), height=.13, coarse=True)
    garden.meadow((0, 45), (90, 38), height=.22, coarse=True, density=.35)
    _fence([(-10.4 + 2.3 * i, 5.3 + .25 * sin(i * 1.3)) for i in range(11)], meadow_height)
    for x, y, h, lean in ((-9.5, 17, 8.8, 1.2), (-5.2, 23, 10.5, 1.7), (6.4, 20, 9.4, 1.4), (11.5, 27, 11.2, .9)):
        garden.palm((x, y, float(meadow_height(x, y))), h, lean=lean, turn=x, detail="near" if y < 21 else "far")
    garden.tree((-15., 30., float(meadow_height(-15., 30.))), "almond", 8.5)
    garden.tree((17., 24., float(meadow_height(17., 24.))), "flametree", 9.)
    garden.scatter("nettleleaf", garden.spread((0, 5.1), (20, .7), 90, patchy=.6), size=(.8, 1.5))
    for i, (x, y) in enumerate(((-4.1, 5.9), (5.6, 6.3))):
        garden.bush((x, y, float(meadow_height(x, y))), .65, flower=("hibiscus", "plumeria")[i])
    garden.island((-260, 1250, -10), 230, 95, seed=3, palms=0, veil=0)
    garden.island((520, 2100, -10), 420, 190, seed=6, palms=0, veil=0)
    for mat in list(bpy.data.materials):
        if mat.name.startswith("distant land"):
            add_haze(mat, 9000.)
    sea = distant_sea(6., .3)
    sea.object.location.z = -10.
    view = Lens(46, 4.)

    def pose(q: float) -> None:
        t = seconds * q
        garden.sway(t)
        push = ease(0, .92, q)
        view.aim((-.42 + .52 * push, -4.75 + 1.20 * push, 1.62 - .14 * push), (.24 + .07 * push, .15, .93 + .08 * push), (.45, .1, 1.1), t)
        sea.pose(t)

    return pose


# ---------------------------------------------------------------- the lagoon

def beach_height(x: Any, y: Any) -> Any:
    """Dry sand on a low bank with the waterline past y = 9, scooped slightly where someone sits."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    bank = .16 - .19 * np.clip((y - 2.8) / 5, 0, 1)**1.4 - .75 * np.clip((y - 7.5) / 9, 0, 1)
    lumps = .035 * flora.fractal(x * .8, y * .8, 4, 3) + .016 * flora.noise(x * 3.1, y * 3.1, 8)
    return bank + lumps * np.clip((10 - y) / 4, .15, 1)


def lagoon() -> Pose:
    """A man wakes under a palm to birdsong and lends a butterfly his finger."""
    seconds = duration("aboeko")
    daylight((-.68, -.42, .72), 4.8, (1., .92, .80), sky=.10, exposure=.05)
    garden = flora.Garden(seed=12, wind=3.4, heading=2.6)
    garden.ground((160, 160), beach_height, "sand", cells=300, focus=2.6)
    seat = Vector((0, .0, float(beach_height(0., 0.))))
    trunk = (.05, .52, float(beach_height(.05, .52)) - .04)
    garden.palm(trunk, 8.5, lean=2.1, turn=1.0, seed=5)
    garden.palm((1.75, 2.1, .05), 9.2, lean=1.4, turn=.2, seed=8)
    garden.palm((-4.4, 5.4, 0.), 7.6, lean=1.9, turn=2.4, seed=11)
    garden.palms(garden.spread((9, 8), (8, 5), 5), (7., 10.))
    garden.bush((1.55, 1.25, .12), .55, flower="hibiscus")
    garden.bush((-1.35, 1.6, .12), .62, .7, leaf="seagrape", flower=None)
    garden.bush((3.1, 2.6, .10), .9, 1.2, leaf="seagrape", flower=None)
    garden.scatter("fern", [(.75, .85), (-.62, .95), (2.2, 1.0)], size=(.6, .8))
    garden.plant("anthurium", (.95, .55, float(beach_height(.95, .55))), .62, which=1)
    garden.scatter("dune", garden.spread((0, 4.2), (14, 2.6), 46, patchy=.7, clear=[(-1.5, 4., 1.2)]), size=(.6, 1.1))
    garden.litter((0, .2), (6, 5), leaves=3., shells=1.1, stones=5., clear=[(0, -.5, .55)])
    garden.driftwood((-2.3, 2.7, .08), 1.7, turn=.4)
    garden.island((-210, 620, 0), 120, 42, seed=2, palms=60, veil=0)
    garden.island((330, 1350, 0), 300, 120, seed=5, palms=0, veil=0)
    for mat in list(bpy.data.materials):
        if mat.name.startswith("distant land"):
            add_haze(mat, 9000.)
    sea = distant_sea(3.2, -1.3, swell=.1)
    sea.object.location.z = -.38
    view = Lens(60, 3.5)

    def pose(q: float) -> None:
        t = seconds * q
        garden.sway(t)
        push = ease(.02, .62, q)
        spot = seat + Vector((-.35 + .15 * push, -(3.75 - .45 * push), 0))
        view.aim((spot.x, spot.y, seat.z + 1.32 - .22 * push), (seat.x + .06, seat.y - .1, seat.z + .50 + .02 * push), seat + Vector((0, -.05, .6)), t)
        sea.pose(t)

    return pose


def setup(name: str) -> Pose:
    pose = {"aboeko": lagoon, "abfries": meadow, "abrente": porch}[name]()
    pose(0.)
    return pose

