"""Photographic look shared by every take: sky and sun, exposure, camera, lens and surfaces.

One unit is one metre. Light is scaled so a white card facing the open sky reads 1.0. Lamps and
emitters need the same scale: an area light that should match the sky on a card has to give that
card an irradiance of pi. grade() then shows the card near white, and only it may set the exposure
or the view transform. Check every still with check_cinema_tone.py.

    from cinema_look import aim, budget, camera, grade, lens, sky, surface

    day = sky("trade", azimuth=radians(140))        # sun direction, counter-clockwise from +X
    grade(exposure=.2)
    lens()
    wall.data.materials.append(surface("stucco", tint=(.72, .62, .44), grime=(0, .7, .6)))
    cam = camera(35, fstop=4)                       # Super 35 gate, 4:3
    aim(cam, (0, -6, 1.6), (0, 0, 1.2), focus=(0, .3, 1.5))   # also from pose(q)
    budget(samples=96)                              # only when a take needs its own numbers

Motion blur needs nothing from a take: cinema_render calls pose(q) again at shutter open and close.
Keep the vertex count and order fixed while the shutter is open. Objects that pose() deletes and makes
again render sharp, so move or refill existing ones.
"""

from dataclasses import dataclass
from math import atan, degrees, log2, pi, radians, sin
from pathlib import Path
from typing import NamedTuple

import bpy
from mathutils import Euler, Matrix, Vector, noise

ASSETS = Path(__file__).resolve().parent.parent / "art/film-assets/look"
RGB = tuple[float, float, float]
Point = tuple[float, float, float] | Vector


class Nodes:
    """Terse node building. Every method returns an output socket and accepts sockets or constants."""

    def __init__(self, tree: bpy.types.NodeTree) -> None:
        self.tree = tree

    def new(self, kind: str, **inputs):
        node = self.tree.nodes.new(kind)
        for name, value in inputs.items():
            self.put(node.inputs[name.replace("_", " ").strip()], value)
        return node

    def put(self, socket, value) -> None:
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif value is not None:
            if socket.type == "RGBA" and len(value) == 3:
                value = (*value, 1)
            socket.default_value = value

    def math(self, operation: str, *values, clamp: bool = False):
        node = self.tree.nodes.new("ShaderNodeMath")
        node.operation = operation
        node.use_clamp = clamp
        for socket, value in zip(node.inputs, values):
            self.put(socket, value)
        return node.outputs[0]

    def vector(self, operation: str, *values):
        node = self.tree.nodes.new("ShaderNodeVectorMath")
        node.operation = operation
        for socket, value in zip(node.inputs, values):
            self.put(socket, value)
        return node.outputs["Value" if operation in {"DOT_PRODUCT", "LENGTH", "DISTANCE"} else "Vector"]

    def scaled(self, vector, factor):
        node = self.tree.nodes.new("ShaderNodeVectorMath")
        node.operation = "SCALE"
        self.put(node.inputs[0], vector)
        self.put(node.inputs["Scale"], factor)
        return node.outputs[0]

    def mix(self, factor, a, b, blend: str = "MIX"):
        node = self.tree.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.blend_type = blend
        for index, value in ((0, factor), (6, a), (7, b)):
            self.put(node.inputs[index], value)
        return node.outputs[2]

    def lerp(self, factor, a, b):
        node = self.tree.nodes.new("ShaderNodeMix")
        for index, value in ((0, factor), (2, a), (3, b)):
            self.put(node.inputs[index], value)
        return node.outputs[0]

    def noise(self, vector, scale: float, detail: float = 3, roughness: float = .5, distortion: float = 0):
        return self.new("ShaderNodeTexNoise", Vector=vector, Scale=scale, Detail=detail,
                        Roughness=roughness, Distortion=distortion).outputs[0]

    def step(self, value, low: float, high: float):
        """Smooth 0..1 ramp between two input values; swap them to fall."""
        node = self.tree.nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        flip = low > high
        for index, entry in enumerate((value, min(low, high), max(low, high), float(flip), float(not flip))):
            self.put(node.inputs[index], entry)
        return node.outputs[0]

    def ramp(self, value, *stops: tuple[float, RGB]):
        node = self.tree.nodes.new("ShaderNodeValToRGB")
        elements = node.color_ramp.elements
        for i, (position, color) in enumerate(stops):
            element = elements[i] if i < 2 else elements.new(position)
            element.position, element.color = position, (*color, 1)
        self.put(node.inputs[0], value)
        return node.outputs[0]

    def split(self, vector):
        return self.new("ShaderNodeSeparateXYZ", Vector=vector).outputs

    def join(self, x, y, z):
        return self.new("ShaderNodeCombineXYZ", X=x, Y=y, Z=z).outputs[0]


# Sky ---------------------------------------------------------------------------------------------


class Panorama(NamedTuple):
    elevation: float  # of the sun, in degrees
    u: float          # of the sun, as a fraction of the panorama's width
    sun: RGB          # irradiance on a surface facing the sun
    clouds: float = 0.  # extra brightness of white cloud where the camera sees it


# Measured from the original panoramas. A sun of zero is veiled and stays in the picture.
PANORAMAS = {
    "trade": Panorama(47.9, .5952, (2.900, 2.926, 2.661), 1.2),  # noon, scattered cumulus
    "cumulus": Panorama(43.0, .6004, (3.823, 2.998, 1.688), .6),  # midday, many clouds, warm sun
    "afternoon": Panorama(12.8, .6374, (4.730, 4.226, 2.733), .3),  # low sun, broken high cloud
    "evening": Panorama(7.3, .6383, (4.684, 3.964, 1.980)),     # lower, warm cloud edges
    "golden": Panorama(6.1, .6001, (5.254, 1.820, .139)),       # orange sun in haze
    "sunset": Panorama(2.2, .6048, (0., 0., 0.)),               # pink cloud, sun on the horizon
    "dusk": Panorama(20.0, .5978, (0., 0., 0.)),                # blue, no direct sun
    "overcast": Panorama(23.1, .5820, (0., 0., 0.)),            # bright cloud layer
}
# Radiance of haze near the horizon at noon, against 1 for a white card in the sun.
LOW_HAZE: RGB = (.50, .64, .86)
# Rendered irradiance of the Sky Texture by sun elevation: facing the sun, then level ground without it.
PHYSICAL: dict[float, tuple[RGB, RGB]] = {
    1: ((16.389, 3.587, 0.000), (1.741, 1.961, 2.734)),
    2: ((31.828, 9.794, 0.030), (2.225, 2.696, 3.711)),
    4: ((59.188, 26.659, 4.133), (3.055, 4.155, 5.925)),
    6: ((79.856, 43.799, 12.207), (3.732, 5.455, 8.190)),
    9: ((101.389, 65.045, 26.688), (4.531, 7.036, 11.196)),
    13: ((119.384, 85.076, 44.373), (5.324, 8.578, 14.182)),
    18: ((132.906, 101.351, 61.448), (6.053, 9.944, 16.759)),
    25: ((143.887, 115.291, 77.947), (6.810, 11.334, 19.346)),
    35: ((152.423, 126.559, 92.544), (7.615, 12.811, 22.108)),
    50: ((158.778, 135.185, 104.481), (8.489, 14.422, 25.143)),
    70: ((162.401, 140.194, 111.715), (9.208, 15.758, 27.676)),
    90: ((163.886, 141.996, 114.076), (9.452, 16.211, 28.536)),
}


@dataclass(frozen=True)
class Sky:
    sun: Vector                      # unit vector towards the sun
    lamp: bpy.types.Object | None
    background: bpy.types.Node       # its colour input carries the whole sky


def sky(kind: str = "trade", azimuth: float = 0., *, elevation: float | None = None, strength: float = 1.,
        ground: RGB = (.19, .17, .14), haze: float = 1., disc: bool = True, low_haze: float = 0.) -> Sky:
    """Light the scene. kind is a PANORAMAS key, or "clear" with a free sun elevation in radians.

    azimuth points at the sun, counter-clockwise from +X. ground is the reflectance below the horizon,
    which lights everything from beneath. haze is the aerosol density of the clear sky. low_haze is the share of a
    panorama's lowest 9 degrees that bright haze hides at the horizon, for example the grey bank of "trade" over water.
    """
    scene = bpy.context.scene
    world = bpy.data.worlds.new(f"Sky {kind}")
    scene.world = world
    world.use_nodes = True
    world.cycles.sampling_method = "MANUAL"
    world.cycles.sample_map_resolution = 1024
    n = Nodes(world.node_tree)
    background = next(node for node in n.tree.nodes if node.type == "BACKGROUND")
    direction = n.new("ShaderNodeTexCoord").outputs["Generated"]

    if kind == "clear":
        height = radians(35) if elevation is None else elevation
        beam, ambient = _physical(degrees(height))
        # The card rule of the panoramas: sun and sky together read 1 on white.
        level = pi / (_luma(ambient) + _luma(beam) * max(sin(height), .6))
        beam = (beam[0] * level, beam[1] * level, beam[2] * level)
        node = n.new("ShaderNodeTexSky")
        node.sky_type = "MULTIPLE_SCATTERING"
        node.sun_disc = False
        node.sun_elevation = height
        # The node measures its sun clockwise from +Y.
        node.sun_rotation = pi / 2 - azimuth
        node.altitude = 0
        node.aerosol_density = haze
        color = n.scaled(node.outputs[0], level)
    else:
        if elevation is not None:
            raise ValueError("Panoramas have a fixed sun elevation; use kind='clear'")
        found = PANORAMAS[kind]
        height, beam = radians(found.elevation), found.sun
        mapping = n.new("ShaderNodeMapping", Vector=direction,
                        Rotation=(0, 0, -(found.u - .5) * 2 * pi - azimuth))
        image = n.new("ShaderNodeTexEnvironment", Vector=mapping.outputs[0])
        image.image = _image(f"sky-{kind}.exr", "Linear Rec.709")
        image.interpolation = "Cubic"
        color = image.outputs[0]
        if found.clouds:
            # Sunlit cloud tops hold less than half of a white card in the sun and would stay grey. Only what is seen
            # directly or through glass is lifted, so the light on the scene does not change.
            path = n.new("ShaderNodeLightPath").outputs
            seen = n.math("MAXIMUM", path["Is Camera Ray"], path["Is Transmission Ray"])
            white = n.step(n.vector("DOT_PRODUCT", color, (.2126, .7152, .0722)), .17, .42)
            gain = n.math("ADD", 1, n.math("MULTIPLY", n.math("MULTIPLY", white, seen), found.clouds))
            color = n.mix(1, color, n.join(gain, gain, gain), "MULTIPLY")
        if low_haze:
            # Like the lift of the clouds, only where it is seen, so that exposures stay as they were.
            path = n.new("ShaderNodeLightPath").outputs
            seen = n.math("MAXIMUM", path["Is Camera Ray"], path["Is Transmission Ray"])
            low = n.step(n.split(direction)[2], sin(radians(9)), 0)
            color = n.mix(n.math("MULTIPLY", n.math("MULTIPLY", low, seen), low_haze), color, LOW_HAZE)

    towards = Vector((1, 0, 0))
    towards.rotate(Euler((0, -height, azimuth)))
    lamp = None
    if max(beam) > 0:
        data = bpy.data.lights.new("Sun", "SUN")
        data.energy = max(beam) * strength
        data.color = tuple(channel / max(beam) for channel in beam)
        data.angle = radians(.53)
        lamp = bpy.data.objects.new("Sun", data)
        scene.collection.objects.link(lamp)
        lamp.rotation_euler = towards.to_track_quat("Z", "Y").to_euler()
        if disc:
            # The lamp is invisible to the camera. Its disc is far brighter than any display white.
            glare = n.step(n.vector("DOT_PRODUCT", direction, tuple(towards)), .999975, .999992)
            glare = n.math("MULTIPLY", glare, n.new("ShaderNodeLightPath").outputs["Is Camera Ray"])
            color = n.mix(glare, color, tuple(400 * channel / max(beam) for channel in beam))
    below = n.step(n.split(direction)[2], .002, -.03)
    color = n.mix(below, color, ground)
    n.put(background.inputs[0], color)
    background.inputs[1].default_value = strength
    return Sky(towards, lamp, background)


def _luma(color: RGB) -> float:
    return .2126 * color[0] + .7152 * color[1] + .0722 * color[2]


def _physical(height: float) -> tuple[RGB, RGB]:
    keys = sorted(PHYSICAL)
    height = min(max(height, keys[0]), keys[-1])
    low = max(key for key in keys if key <= height)
    high = min(key for key in keys if key >= height)
    t = 0. if high == low else (height - low) / (high - low)
    beam, ambient = (Vector(PHYSICAL[low][i]).lerp(PHYSICAL[high][i], t) for i in (0, 1))
    return (beam.x, beam.y, beam.z), (ambient.x, ambient.y, ambient.z)


# Exposure, camera and lens -------------------------------------------------------------------------


# Stops added to every take, and how many more a sunlit white gets than a mid tone. At exposure 0 white cloth in full
# sun (.8) reads 240 of 255, an 18 percent grey 151 and a deep shadow (.01) 11. Only values above 2 reach 255.
GAIN, LIFT = .65, .8
# Scene values, after exposure, between which the lift fades in. Skin in the sun lies below the upper end.
LIFT_FROM, LIFT_TO = .3, 1.
# grade() places one curve point per step. cinema_intrigue._lift_top() moves those points, so check it after a change here.
LIFT_STEPS = (0., *(LIFT_FROM * (LIFT_TO / LIFT_FROM)**(i / 16) for i in range(17)), LIFT_TO * 1.25)


def _lifted(value: float) -> float:
    """Scene brightness after the highlight lift."""
    t = min(max(log2(max(value, 1e-6) / LIFT_FROM) / log2(LIFT_TO / LIFT_FROM), 0.), 1.)
    return value * 2**(LIFT * t * t * (3 - 2 * t))


def grade(exposure: float = 0., *, look: str = "AgX - High Contrast", kelvin: float = 6500, tint: float = 10) -> None:
    """Set how scene light becomes picture. Every take calls this in place of setting the view transform itself.

    exposure is in stops, 0 for a normal day, and may be called again from pose() where it changes during a take. kelvin
    is the light the film stock calls white. check_cinema_tone.py tells whether the result is bright enough.
    """
    view = bpy.context.scene.view_settings
    view.view_transform = "AgX"
    view.look = look
    view.exposure = exposure
    view.use_white_balance = kelvin != 6500 or tint != 10
    view.white_balance_temperature = kelvin
    view.white_balance_tint = tint
    # The view curve acts before the exposure, so it is laid out for this exposure and undoes it in its result.
    view.use_curve_mapping = True
    mapping = view.curve_mapping
    mapping.use_clip = False
    mapping.extend = "EXTRAPOLATED"
    before, after = 2**(exposure + GAIN), 2**exposure
    # Even without clipping, this range decides what the 256 steps of the curve's table cover.
    mapping.clip_max_x, mapping.clip_max_y = LIFT_STEPS[-1] / before, _lifted(LIFT_STEPS[-1]) / after
    points = mapping.curves[3].points
    while len(points) < len(LIFT_STEPS):
        points.new(1., 1.)
    while len(points) > len(LIFT_STEPS):
        points.remove(points[1])
    for point, step in zip(points, LIFT_STEPS, strict=True):
        point.location = (step / before, _lifted(step) / after)
        point.handle_type = "VECTOR"
    mapping.update()


def graded(scene: bpy.types.Scene) -> bool:
    """Whether grade() decides how this scene becomes picture."""
    view = scene.view_settings
    return view.view_transform == "AgX" and view.use_curve_mapping and len(view.curve_mapping.curves[3].points) == len(LIFT_STEPS)


# Width in millimetres of the 4:3 picture on each gate.
GATES = {"super35": 24.89, "full": 32., "super16": 9.88, "phone": 6.4}


def camera(focal: float = 35., fstop: float = 4., *, gate: str = "super35",
           name: str = "Camera") -> bpy.types.Object:
    """Add the scene camera. A 35 mm lens on the default gate sees 39 degrees across."""
    data = bpy.data.cameras.new(name)
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = GATES[gate]
    data.lens = focal
    data.clip_start, data.clip_end = .02, 20000
    data.dof.use_dof = fstop < 32
    data.dof.aperture_fstop = fstop
    data.dof.aperture_blades = 9
    data.dof.aperture_rotation = .3
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    return obj


def aim(cam: bpy.types.Object, position: Point, target: Point, *, focus: Point | float | None = None,
        roll: float = 0., focal: float | None = None) -> None:
    """Point the camera. focus is a distance or a point, and defaults to the target."""
    position, target = Vector(position), Vector(target)
    turn = (target - position).to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(roll, 3, "Z")
    cam.location = position
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = turn.to_quaternion()
    if focus is None or not isinstance(focus, (int, float)):
        point = target if focus is None else Vector(focus)
        focus = (point - position).dot(turn @ Vector((0, 0, -1)))
    cam.data.dof.focus_distance = max(.05, focus)
    if focal is not None:
        cam.data.lens = focal


def shake(q: float, seconds: float, amount: float = 1., seed: int = 0) -> Vector:
    """Small smooth offset in metres for a hand-held or car-mounted camera."""
    t = q * seconds
    slow = noise.noise_vector(Vector((t * .7, seed * 7.3, 0)))
    fast = noise.noise_vector(Vector((t * 2.9, seed * 7.3, 9)))
    return (slow * .010 + fast * .0022) * amount


def lens(*, vignette: float = .12, bloom: float = .035, dispersion: float = .0025,
         distortion: float = 0.) -> None:
    """Add what the glass does after the shutter: corner falloff, veiling glare, colour fringes."""
    scene = bpy.context.scene
    tree = bpy.data.node_groups.new("Lens", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = tree
    n = Nodes(tree)
    picture = n.tree.nodes.new("CompositorNodeRLayers").outputs["Image"]
    place = n.new("CompositorNodeImageCoordinates", Image=picture).outputs["Uniform"]
    if bloom:
        glare = n.new("CompositorNodeGlare", Image=picture, Type="Bloom", Quality="High", Threshold=1.6,
                      Smoothness=.5, Clamp=True, Maximum=60., Strength=bloom, Size=.55)
        picture = glare.outputs["Image"]
    if dispersion or distortion:
        picture = n.new("CompositorNodeLensdist", Image=picture, Distortion=distortion,
                        Dispersion=dispersion, Fit=True).outputs[0]
    if vignette:
        # Uniform coordinates are zero in the middle and run from -1 to 1 along the wider side.
        axes = n.split(place)
        square = n.math("ADD", n.math("MULTIPLY", axes[0], axes[0]), n.math("MULTIPLY", axes[1], axes[1]))
        # The corners of a 4:3 picture are 1 + .75 ** 2 from the middle, squared.
        fall = n.math("SUBTRACT", 1, n.math("MULTIPLY", square, vignette / 1.5625))
        picture = n.mix(1, picture, n.join(fall, fall, fall), "MULTIPLY")
    n.put(tree.nodes.new("NodeGroupOutput").inputs[0], picture)


def budget(*, samples: int | None = None, threshold: float | None = None, bounces: int | None = None,
           shutter: float | None = None) -> None:
    """Override the renderer's numbers for one take. Call it from setup(). shutter 0 turns blur off."""
    scene = bpy.context.scene
    if samples is not None:
        scene.cycles.samples = samples
    if threshold is not None:
        scene.cycles.adaptive_threshold = threshold
    if bounces is not None:
        scene.cycles.max_bounces = bounces
    if shutter is not None:
        scene.render.use_motion_blur = shutter > 0
        scene.render.motion_blur_shutter = max(shutter, .01)


def field(cam: bpy.types.Object) -> float:
    """Horizontal angle of view in radians."""
    return 2 * atan(cam.data.sensor_width / (2 * cam.data.lens))


# Surfaces ------------------------------------------------------------------------------------------


class Scan(NamedTuple):
    size: float       # width of one repeat in metres
    mean: RGB         # average linear colour
    depth: float      # relief in metres between the lowest and highest point
    rough: float      # average roughness
    loose: bool = False   # no regular pattern, so two offset copies can hide the repeat
    plain: bool = False   # cloth without a colour map; needs a tint


SCANS = {
    "asphalt": Scan(2.08, (.100, .080, .062), .005, .77, True),
    "cracked": Scan(3., (.105, .103, .091), .014, .77),
    "concrete": Scan(3., (.093, .095, .089), .0025, .54, True),
    "stucco": Scan(1.8, (.424, .419, .401), .005, .89, True),
    "plaster": Scan(2., (.407, .366, .350), .003, .92, True),
    "brick": Scan(1.4, (.276, .137, .085), .009, .92),
    "paving": Scan(1.8, (.214, .176, .135), .005, .86),
    "flagstone": Scan(3., (.239, .218, .179), .015, .82),
    "terracotta": Scan(2.15, (.443, .222, .094), .004, .64),
    "roof": Scan(2.5, (.309, .085, .026), .05, .92),
    "sandstone": Scan(3., (.445, .345, .244), .035, .83),
    "planks": Scan(2., (.081, .058, .044), .008, .74),
    "varnish": Scan(1.5, (.049, .010, .003), .0003, .23),
    "deck": Scan(1.8, (.163, .036, .005), .004, .44),
    "painted_planks": Scan(1., (.100, .142, .147), .009, .53),
    "leather": Scan(.4, (.083, .027, .005), .0006, .66, True),
    "linen": Scan(.271, (.5, .5, .5), .0005, .66, plain=True),
    "terry": Scan(.367, (.5, .5, .5), .0025, .69, plain=True),
    "painted_metal": Scan(1., (.050, .074, .034), .0004, .50),
    "rust": Scan(1., (.412, .288, .136), .0006, .42, True),
    "tile": Scan(1.27, (.619, .577, .484), .0025, .24),
    "floor_tile": Scan(1.5, (.248, .183, .129), .004, .51),
    "sand": Scan(2.48, (.288, .159, .073), .010, .79, True),
    "grit": Scan(3., (.215, .186, .132), .025, .92, True),
}


def _image(name: str, space: str = "sRGB") -> bpy.types.Image:
    image = bpy.data.images.load(str(ASSETS / name), check_existing=True)
    image.colorspace_settings.name = space
    return image


def _material(name: str) -> tuple[bpy.types.Material, Nodes, bpy.types.Node]:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n = Nodes(mat.node_tree)
    return mat, n, next(node for node in n.tree.nodes if node.type == "BSDF_PRINCIPLED")


def _place(n: Nodes, mapping: str):
    if mapping == "world":
        return n.new("ShaderNodeNewGeometry").outputs["Position"]
    return n.new("ShaderNodeTexCoord").outputs["UV" if mapping == "uv" else "Object"]


def _tone(n: Nodes, color, mean: RGB, tint: RGB | None, keep: float):
    """Move the scan's average colour to tint and keep part of its own hue changes."""
    if tint is None:
        return color
    relative = n.vector("DIVIDE", color, mean)
    value = n.new("ShaderNodeHueSaturation", Saturation=keep, Color=relative).outputs[0]
    return n.vector("MULTIPLY", value, tint)


def _grime(n: Nodes, color, rough, grime: tuple[float, float, float] | None, soil: RGB):
    """Splashed dirt that fades out above the ground and runs down in streaks."""
    if grime is None:
        return color, rough
    base, height, amount = grime
    spot = n.new("ShaderNodeNewGeometry").outputs["Position"]
    x, y, z = n.split(spot)[:3]
    ragged = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(spot, 1.7, 5, .6), .5), height * 1.6)
    rise = n.step(n.math("ADD", n.math("SUBTRACT", z, base), ragged), height, -.1 * height)
    runs = n.noise(n.join(n.math("MULTIPLY", x, 7), n.math("MULTIPLY", y, 7), n.math("MULTIPLY", z, .35)), 1, 4, .6)
    mask = n.math("ADD", n.math("MULTIPLY", rise, .8), n.math("MULTIPLY", n.step(runs, .56, .8), .3))
    mask = n.math("MULTIPLY", mask, amount, clamp=True)
    return n.mix(mask, color, n.mix(1, n.mix(.55, (1, 1, 1), color), soil, "MULTIPLY")), n.lerp(mask, rough, .95)


def surface(kind: str, *, tint: RGB | None = None, size: float = 1., mapping: str = "object",
            bump: float = 1., rough: float = 0., vary: float = .5, keep: float = .55, bevel: float = 0.,
            grime: tuple[float, float, float] | None = None, soil: RGB = (.42, .35, .27), wet: float = 0.,
            sheer: float = 0., seed: int = 0, name: str = "") -> bpy.types.Material:
    """Return a scanned surface at its real size. Works on any mesh; no UVs needed.

    tint      average linear colour to repaint the scan with; keep is how much of its own hue stays
    size      stretches the pattern; 1 is life size
    mapping   "object" for things that move, "world" for unrotated statics that share one pattern,
              "uv" for UVs measured in metres. Object scale must be applied.
    rough     added to the scanned roughness
    vary      large soft changes in tone, so repeats and flat walls do not show
    bevel     radius in metres that rounds hard edges in the shading only
    grime     (ground z, height, amount) of splashed dirt and streaks, in world space
    wet       0..1 darkens and smooths, for damp ground
    sheer     0..1 light let through, for thin cloth
    """
    scan = SCANS[kind]
    mat, n, shader = _material(name or f"{kind} {seed}")
    spot = _place(n, mapping)
    shifted = n.vector("ADD", spot, (seed * 3.71, seed * 1.93, seed * 2.57)) if seed else spot
    where = n.scaled(shifted, 1 / (scan.size * size))
    copies = [where]
    if scan.loose:
        copies.append(n.vector("ADD", n.scaled(where, .83), (.37, .61, .23)))
        blend = n.step(n.noise(shifted, 2.1 / (scan.size * size), 3, .6), .44, .56)

    def read(part: str, space: str, extension: str = "jpg"):
        picks = []
        for vector in copies:
            node = n.new("ShaderNodeTexImage", Vector=vector)
            node.image = _image(f"{kind}-{part}.{extension}", space)
            if mapping != "uv":
                node.projection = "BOX"
                node.projection_blend = .12
            if part == "height":
                node.interpolation = "Cubic"
            picks.append(node.outputs[0])
        return picks[0] if len(picks) == 1 else n.mix(blend, *picks)

    if scan.plain:
        color = n.mix(1, tint or (.6, .57, .5), n.ramp(read("height", "Non-Color", "exr"),
                                                      (0, (.62, .62, .62)), (.8, (1.06, 1.06, 1.06))), "MULTIPLY")
    else:
        color = _tone(n, read("color", "sRGB"), scan.mean, tint, keep)
    gloss = n.math("ADD", read("rough", "Non-Color"), rough)
    broad = n.noise(spot, .55, 5, .62)
    if vary:
        shade = n.math("ADD", 1, n.math("MULTIPLY", n.math("SUBTRACT", broad, .5), 1.1 * vary))
        color = n.scaled(color, shade)
        gloss = n.math("ADD", gloss, n.math("MULTIPLY", n.math("SUBTRACT", broad, .5), -.35 * vary))
    color, gloss = _grime(n, color, gloss, grime, soil)
    if wet:
        color = n.scaled(color, 1 - .45 * wet)
        gloss = n.lerp(wet, gloss, .12)
    normal = n.new("ShaderNodeBevel", Radius=bevel).outputs[0] if bevel else None
    if bump:
        normal = n.new("ShaderNodeBump", Height=read("height", "Non-Color", "exr"), Normal=normal,
                       Distance=scan.depth * size, Strength=min(1., bump)).outputs[0]
    n.put(shader.inputs["Base Color"], color)
    n.put(shader.inputs["Roughness"], n.math("MINIMUM", n.math("MAXIMUM", gloss, .06), 1))
    n.put(shader.inputs["Normal"], normal)
    if kind in {"linen", "terry"}:
        shader.inputs["Sheen Weight"].default_value = .25
        shader.inputs["Sheen Roughness"].default_value = .45
        shader.inputs["Specular IOR Level"].default_value = .25
    if sheer:
        through = n.new("ShaderNodeBsdfTranslucent", Color=color, Normal=normal).outputs[0]
        joined = n.new("ShaderNodeMixShader", Fac=sheer)
        n.put(joined.inputs[1], shader.outputs[0])
        n.put(joined.inputs[2], through)
        n.put(next(node for node in n.tree.nodes if node.type == "OUTPUT_MATERIAL").inputs[0], joined.outputs[0])
    return mat


# Normal reflectance of clean metals, linear.
METALS: dict[str, RGB] = {
    "chrome": (.55, .556, .554), "steel": (.53, .51, .49), "aluminium": (.91, .92, .92),
    "brass": (.89, .62, .29), "copper": (.95, .64, .54), "gold": (1., .71, .29), "iron": (.30, .28, .26),
}


def metal(kind: str = "steel", *, rough: float = .22, brushed: float = 0., axis: str = "X", smudge: float = .5,
          bevel: float = 0., tarnish: float = 0., name: str = "") -> bpy.types.Material:
    """Bare metal. brushed 0..1 draws fine lines along the object's axis; tarnish dulls it in patches."""
    mat, n, shader = _material(name or f"{kind} metal")
    spot = n.new("ShaderNodeTexCoord").outputs["Object"]
    blotch = n.noise(spot, 9, 5, .65)
    gloss = n.math("ADD", rough, n.math("MULTIPLY", n.math("SUBTRACT", blotch, .5), .32 * smudge))
    color = METALS[kind]
    if tarnish:
        patch = n.step(n.noise(spot, 3.3, 6, .68), .62 - .3 * tarnish, .75)
        color = n.mix(patch, color, tuple(.22 * channel for channel in color))
        gloss = n.lerp(patch, gloss, .62)
    normal = n.new("ShaderNodeBevel", Radius=bevel).outputs[0] if bevel else None
    if brushed:
        fine = [600., 600., 600.]
        fine["XYZ".index(axis)] = 9.
        lines = n.noise(n.vector("MULTIPLY", spot, tuple(fine)), 1, 2)
        normal = n.new("ShaderNodeBump", Height=lines, Normal=normal, Distance=.00004, Strength=brushed).outputs[0]
        gloss = n.math("ADD", gloss, .12 * brushed)
        shader.inputs["Anisotropic"].default_value = .55 * brushed
    n.put(shader.inputs["Base Color"], color)
    n.put(shader.inputs["Metallic"], 1.)
    n.put(shader.inputs["Roughness"], n.math("MAXIMUM", gloss, .03))
    n.put(shader.inputs["Normal"], normal)
    return mat


def paint(color: RGB, *, rough: float = .32, coat: float = 0., metallic: float = 0., chips: float = 0., dust: float = .3,
          under: RGB = (.16, .10, .07), bevel: float = 0., name: str = "") -> bpy.types.Material:
    """Paint on metal or wood. coat 1 is car lacquer; chips 0..1 lets the under colour show."""
    mat, n, shader = _material(name or "Paint")
    spot = n.new("ShaderNodeTexCoord").outputs["Object"]
    broad = n.noise(spot, 2.3, 4, .6)
    shade = n.mix(n.math("MULTIPLY", broad, .35), color, tuple(channel * .78 for channel in color))
    gloss = n.math("ADD", rough, n.math("MULTIPLY", n.math("SUBTRACT", broad, .5), .16))
    normal = n.new("ShaderNodeBevel", Radius=bevel).outputs[0] if bevel else None
    # Orange peel: millimetre waves a few microns high.
    normal = n.new("ShaderNodeBump", Height=n.noise(spot, 95, 2), Normal=normal, Distance=.00006, Strength=.6).outputs[0]
    base = n.math("ADD", metallic, 0)
    if chips:
        flake = n.step(n.noise(spot, 26, 7, .72), .70 - .13 * chips, .72 - .13 * chips)
        shade = n.mix(flake, shade, under)
        gloss = n.lerp(flake, gloss, .85)
        base = n.lerp(flake, base, 0)
    if dust:
        facing = n.split(n.new("ShaderNodeNewGeometry").outputs["Normal"])[2]
        film = n.math("MULTIPLY", n.step(facing, .1, 1), n.step(n.noise(spot, 6, 6, .7), .3, .8))
        film = n.math("MULTIPLY", film, .30 * dust)
        shade = n.mix(film, shade, (.42, .37, .30))
        gloss = n.lerp(film, gloss, .9)
        if coat:
            n.put(shader.inputs["Coat Weight"], n.math("SUBTRACT", coat, n.math("MULTIPLY", film, 1.6), clamp=True))
    elif coat:
        shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Coat Roughness"].default_value = .035
    n.put(shader.inputs["Base Color"], shade)
    n.put(shader.inputs["Metallic"], base)
    n.put(shader.inputs["Roughness"], gloss)
    n.put(shader.inputs["Normal"], normal)
    return mat


def plastic(color: RGB, *, rough: float = .42, bevel: float = 0., name: str = "") -> bpy.types.Material:
    """Moulded plastic with a faint grain."""
    mat, n, shader = _material(name or "Plastic")
    spot = n.new("ShaderNodeTexCoord").outputs["Object"]
    n.put(shader.inputs["Base Color"], n.scaled(color, n.math("ADD", .9, n.math("MULTIPLY", n.noise(spot, 3, 3), .2))))
    n.put(shader.inputs["Roughness"], n.math("ADD", rough - .06, n.math("MULTIPLY", n.noise(spot, 14, 4), .12)))
    shader.inputs["IOR"].default_value = 1.47
    normal = n.new("ShaderNodeBevel", Radius=bevel).outputs[0] if bevel else None
    n.put(shader.inputs["Normal"], n.new("ShaderNodeBump", Height=n.noise(spot, 700, 2), Normal=normal,
                                         Distance=.00003, Strength=.5).outputs[0])
    return mat


def rubber(*, dust: float = .5, name: str = "") -> bpy.types.Material:
    """Tyre rubber, never quite black, with road dust in the grain."""
    mat, n, shader = _material(name or "Rubber")
    spot = n.new("ShaderNodeTexCoord").outputs["Object"]
    film = n.math("MULTIPLY", n.step(n.noise(spot, 11, 6, .7), .35, .75), .55 * dust)
    n.put(shader.inputs["Base Color"], n.mix(film, (.021, .020, .020), (.17, .145, .115)))
    n.put(shader.inputs["Roughness"], n.lerp(film, .62, .95))
    n.put(shader.inputs["Normal"], n.new("ShaderNodeBump", Height=n.noise(spot, 240, 3), Distance=.0002,
                                         Strength=.6).outputs[0])
    return mat


def glass(tint: RGB = (.93, .97, .95), *, solid: bool = False, rough: float = 0., dirt: float = .15,
          name: str = "") -> bpy.types.Material:
    """Window glass on a single sheet, or solid glass for closed shapes such as bottles.

    Neither blocks lamp light, so rooms and drinks stay lit without caustics. dirt is a dusty film.
    """
    mat = bpy.data.materials.new(name or ("Solid glass" if solid else "Window glass"))
    mat.use_nodes = True
    n = Nodes(mat.node_tree)
    n.tree.nodes.clear()
    clear = n.new("ShaderNodeBsdfTransparent", Color=tint).outputs[0]
    if solid:
        bend = n.new("ShaderNodeBsdfGlass", Color=tint, Roughness=rough, IOR=1.5).outputs[0]
        mixed = n.new("ShaderNodeMixShader", Fac=n.new("ShaderNodeLightPath").outputs["Is Shadow Ray"])
        n.put(mixed.inputs[1], bend)
        n.put(mixed.inputs[2], clear)
    else:
        # Schlick for both faces of the pane. Facing is 1 - |cos| and is the same from either side.
        facing = n.new("ShaderNodeLayerWeight", Blend=.5).outputs["Facing"]
        front = n.math("ADD", .04, n.math("MULTIPLY", .96, n.math("POWER", facing, 5)))
        both = n.math("DIVIDE", n.math("MULTIPLY", 2, front), n.math("ADD", 1, front))
        # Old panes are not flat; the waves are what makes a reflection read as glass.
        wave = n.new("ShaderNodeBump", Height=n.noise(n.new("ShaderNodeTexCoord").outputs["Object"], 1.6, 1),
                     Distance=.004, Strength=.35).outputs[0]
        mirror = n.new("ShaderNodeBsdfGlossy", Color=(1, 1, 1), Roughness=rough, Normal=wave).outputs[0]
        mixed = n.new("ShaderNodeMixShader", Fac=both)
        n.put(mixed.inputs[1], clear)
        n.put(mixed.inputs[2], mirror)
    result = mixed.outputs[0]
    if dirt:
        spot = n.new("ShaderNodeTexCoord").outputs["Object"]
        film = n.math("MULTIPLY", n.step(n.noise(spot, 2.7, 6, .7), .35, .8), .14 * dirt)
        dusty = n.new("ShaderNodeMixShader", Fac=film)
        n.put(dusty.inputs[1], result)
        n.put(dusty.inputs[2], n.new("ShaderNodeBsdfDiffuse", Color=(.55, .52, .46)).outputs[0])
        result = dusty.outputs[0]
    n.put(n.new("ShaderNodeOutputMaterial").inputs[0], result)
    return mat


def road_paint(color: RGB = (.70, .68, .61), *, wear: float = .5, name: str = "") -> bpy.types.Material:
    """Road marking for a sheet lying a millimetre or two above asphalt; worn spots are holes."""
    mat, n, shader = _material(name or "Road paint")
    spot = n.new("ShaderNodeNewGeometry").outputs["Position"]
    grain = n.new("ShaderNodeTexImage", Vector=n.scaled(spot, 1 / SCANS["asphalt"].size))
    grain.image = _image("asphalt-height.exr", "Non-Color")
    grain.projection, grain.projection_blend = "BOX", .1
    lost = n.math("ADD", n.math("MULTIPLY", grain.outputs[0], .45), n.math("MULTIPLY", n.noise(spot, 3.1, 6, .72), .9))
    n.put(shader.inputs["Alpha"], n.step(lost, .98 - .28 * wear, .86 - .28 * wear))
    n.put(shader.inputs["Base Color"], n.mix(n.math("MULTIPLY", n.noise(spot, 1.2, 5, .7), .6), color,
                                             tuple(channel * .55 for channel in color)))
    shader.inputs["Roughness"].default_value = .62
    n.put(shader.inputs["Normal"], n.new("ShaderNodeBump", Height=grain.outputs[0], Distance=.004,
                                         Strength=.7).outputs[0])
    return mat
