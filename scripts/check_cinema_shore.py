"""Check the geometry of the water kit without rendering.

    blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_shore.py [-- grids clear beach climb burst tint]

Each check guards against a fault that once spoiled a picture: rows of the grid lying metres apart in short seas,
faces that point down so clear water mirrors the sky, view rays that start under a wave, a step at the edge of the
swash, clear water that dims its own bottom, a gap below a rising beach, a burst of spray that loses drops when it is
kept short, a hazy bottom that the water dims but does not colour, and poses that depend on the frame before.
"""

import sys
from math import hypot, pi, radians, sqrt
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cinema_shore as shore

SHOTS = (  # Name, eye height, lens on a 36 mm sensor, tilt in degrees, wind, fetch, swell
    ("beach", 1.6, 32, -8, 5.5, 120_000, .3), ("lagoon", 3.3, 38, -7, 7.6, 5_000, .2),
    ("long lens", 3.7, 150, 0, 5.2, 120_000, 1.1),
    ("low over swell", 2.2, 150, 0, 5.2, 120_000, 1.6), ("from the air", 300., 35, -20, 7., 120_000, .8),
    ("down from a crag", 30., 25.5, -31, 6.5, 120_000, .6), ("storm", 6., 28, -4, 14., 120_000, 2.),
)
failures: list[str] = []


def check(good: bool, text: str) -> None:
    print("ok  " if good else "FAIL", text)
    if not good:
        failures.append(text)


def scene_camera(height: float, lens: float, tilt: float) -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1152, 864
    camera = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.lens = lens
    camera.location = 0, 0, height
    camera.rotation_euler = pi / 2 + radians(tilt), 0, 0
    return camera


def sight(name: str, camera: bpy.types.Object, sea: shore.Sea) -> None:
    """Look through the whole picture, and closely along the horizon, for the unseen disc and for gaps."""
    scene, view = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
    view.update()
    place, half = shore.placed(camera), camera.data.sensor_width / 2 / camera.data.lens
    eye, turn = place.translation, place.to_3x3()
    pixel = 2 * half / scene.render.resolution_x
    # Waves in front may hide the true horizon, but nothing may be missing below it.
    horizon = -sqrt(2 * (eye.z - sea.level) / shore.EARTH)
    disc = holes = rays = 0
    for across in np.linspace(-.995, .995, 40):
        level = turn @ Vector((across * half, 0, -1))
        flat = Vector((level.x, level.y, 0)).normalized()
        close = [flat + Vector((0, 0, horizon - step * pixel)) for step in (1.5, 3, 6, 12, 25)]
        for ray in [turn @ Vector((across * half, up * .75 * half, -1)) for up in np.linspace(-.995, .995, 40)] + close:
            ray.normalize()
            if ray.z / hypot(ray.x, ray.y) > horizon - pixel:
                continue
            hit, _, _, _, found, _ = scene.ray_cast(view, eye, ray)
            rays += 1
            holes += not hit
            disc += hit and found.name == sea.skirt.name
    check(rays > 150 and holes == 0, f"{name}: {holes} of {rays} view rays below the horizon miss the water")
    check(disc == 0, f"{name}: {disc} of them meet the unseen disc")


def grid(name: str, height: float, lens: float, tilt: float, wind: float, fetch: float, swell: float) -> None:
    camera = scene_camera(height, lens, tilt)
    # Few columns keep this quick. The rows and the near edge do not depend on them.
    sea = shore.open_sea(wind, 1.2, fetch=fetch, swell=swell, foam=0, columns=120)
    worst = gap = 1e9
    disc = np.array([v.co for v in sea.skirt.data.vertices])
    out = np.hypot(disc[:, 0], disc[:, 1])
    order = np.argsort(out, kind="stable")
    for frame in range(5):
        bpy.context.scene["film_frame"] = frame
        sea.pose(3.1 * frame)
        far = np.hypot(sea.points[:, 0], sea.points[:, 1])
        over = far < out.max()
        gap = min(gap, float((sea.points[over, 2] - np.interp(far[over], out[order], disc[order, 2])).min()))
        first = sea.points[:sea.fan.columns]
        around = np.arctan2(first[:, 1], first[:, 0])
        half = camera.data.sensor_width / 2 / lens
        turn = shore.placed(camera).to_3x3()
        for side in np.linspace(-1, 1, 21):
            ray = turn @ Vector((side * half, -.75 * half, -1))
            at = int(np.argmin(np.abs(around - np.arctan2(ray.y, ray.x))))
            away = hypot(first[at, 0], first[at, 1])
            worst = min(worst, height + ray.z / hypot(ray.x, ray.y) * away - first[at, 2])
    check(worst > 0, f"{name}: view rays start {worst:.2f} m above the water")
    # A trough below the disc mirrors its dark underside and shows as a dark slit.
    check(gap > .2 * sea.ocean.height, f"{name}: the deepest trough stays {gap:.2f} m above the unseen disc")
    sight(name, camera, sea)
    ranges = sea.fan.ranges
    near = max(1.2 * float(ranges[0]), 3 * height)  # A fixed place, since a bad grid moves every row outward.
    step = float(np.interp(near, ranges, np.gradient(ranges)))
    pixels = step * height / (near * near + height * height) / sea.fan.pixel
    # Rows 5 cm apart carry every wave that the shader's ripples do not, however large they look.
    check(pixels < 4 or step < .05, f"{name}: rows are {pixels:.1f} pixels or {100 * step:.0f} cm apart at {near:.0f} m")
    normals = np.empty(len(sea.object.data.polygons) * 3, np.float32)
    sea.object.data.polygons.foreach_get("normal", normals)
    check(bool((normals[2::3] > 0).mean() > .999), f"{name}: faces point up")


def beach() -> None:
    """Follow the water across the waterline: sand and water must meet without a step."""
    camera = scene_camera(1., 40, -10)
    camera.location.y = -4.2

    def depth(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.where(y > 0, np.minimum(.075 * y, 6), .09 * y)

    surf = shore.Surf(depth, (-80, -25, 80, 120), height=.65, heading=-pi / 2)
    y = np.linspace(-4, 2, 6001)
    worst = 0.
    for seconds in np.arange(0, 7, .5):
        lift, foam, air = surf(0 * y + .7, y, float(seconds))
        shown = np.maximum(lift, -depth(0 * y, y))
        worst = max(worst, float(np.abs(np.diff(shown)).max()))
        check(not np.isnan(np.stack((lift, foam, air))).any(), f"swash at {seconds} s has no undefined values")
    check(worst < .006, f"swash: largest step within a millimetre is {1000 * worst:.1f} mm")

    sea = shore.open_sea(4, -pi / 2, swell=.2, depth=depth, effects=[surf], columns=120)
    spray = shore.Spray(lambda times, dice: (np.zeros((len(times), 3)), dice[:, :3] * 3), rate=500)

    def shape(frame: int, shift: float) -> np.ndarray:
        bpy.context.scene["film_frame"] = frame
        sea.pose((frame + shift) / 25)
        spray.pose((frame + shift) / 25)
        drops = np.empty(len(spray.object.data.vertices) * 3, np.float32)
        spray.object.data.vertices.foreach_get("co", drops)
        return np.concatenate((sea.points.ravel(), drops))

    first = shape(40, 0)
    shape(90, 0)
    check(np.array_equal(first, shape(40, 0)), "a frame does not depend on the one before")
    early, late = shape(40, -.25), shape(40, .25)
    check(len(early) == len(late), "vertex count holds while the shutter is open")
    check(float(np.abs(early - late).max()) < .5, "nothing jumps while the shutter is open")


def passed(socket: bpy.types.NodeSocket, ray: str, points: dict[str, float]) -> float:
    """Share of light a surface lets through unbent for one kind of ray, read from its nodes.

    points gives the attributes there. Glass counts as closed, since it bends the light.
    """
    def value(entry: bpy.types.NodeSocket) -> float:
        if not entry.is_linked:
            return float(entry.default_value)
        source = entry.links[0].from_socket
        node = source.node
        if node.type == "LIGHT_PATH":
            return float(source.name == ray)
        if node.type == "ATTRIBUTE":
            return points[node.attribute_name]
        if node.type == "MATH":
            a, b = value(node.inputs[0]), value(node.inputs[1])
            return {"MULTIPLY": a * b, "SUBTRACT": a - b, "MAXIMUM": max(a, b), "GREATER_THAN": float(a > b)}[node.operation]
        raise ValueError(f"no rule for {node.type}")

    node = socket.links[0].from_node if socket.is_linked else None
    if node is None or node.type != "MIX_SHADER":
        return float(node is not None and node.type == "BSDF_TRANSPARENT")
    share = value(node.inputs[0])
    return (1 - share) * passed(node.inputs[1], ray, points) + share * passed(node.inputs[2], ray, points)


def clear_water() -> None:
    camera = scene_camera(3., 35, -20)
    clear = 12.
    sea = shore.open_sea(4, 0., swell=.2, depth=2., foam=0, columns=120, clear=clear)
    sea.pose(1.)
    mesh = sea.object.data
    away = np.hypot(sea.points[:, 0] - camera.location.x, sea.points[:, 1] - camera.location.y)
    marks = {}
    for name in ("water_clear", "water_light"):
        marks[name] = np.empty(len(away), np.float32)
        mesh.attributes[name].data.foreach_get("value", marks[name])
    output = next(n for n in mesh.materials[0].node_tree.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
    for ray in ("Is Shadow Ray", "Is Diffuse Ray"):
        # The outermost ring lets light in for a bottom that is seen a little further in, under a slanting sun.
        for near, far, wanted in ((0., .5, 1.), (.7, .9, 1.), (1.02, 1.08, 1.), (1.15, 3., 0.)):
            ring = np.nonzero((away > near * clear) & (away < far * clear))[0][::97]
            shares = [passed(output, ray, {k: float(v[i]) for k, v in marks.items()}) for i in ring]
            check(len(shares) > 0 and np.allclose(shares, wanted),
                  f"clear water, {ray[3:].lower()} at {near} to {far} of its radius: {min(shares):.2f} to {max(shares):.2f} passes, {wanted:.0f} wanted")
    seen = marks["water_clear"]
    # Waves carry points a few centimetres sideways.
    check(float(seen[away > 1.02 * clear].max()) == 0, "nothing is seen through the surface beyond the clear radius")


def climb() -> None:
    """Sand fills the frame down to its lower edge when the camera looks up a rising beach, near or far."""
    for lens, tilt, start in ((35, 14, 0), (150, 4.35, 62)):
        camera = scene_camera(1.7, lens, tilt)
        sand = shore.Sand(lambda x, y, start=start: .095 * np.clip(y - start, 0, 15) + 0 * x, columns=200, rows=300)
        bpy.context.view_layer.update()
        sand.pose(0.)
        mesh = sand.object.data
        tree = BVHTree.FromPolygons([tuple(v.co) for v in mesh.vertices], [face.vertices[:] for face in mesh.polygons])
        half = 18 / lens
        turn = camera.matrix_world.to_3x3()
        edge = [turn @ Vector((side * half, -.75 * half * .995, -1)) for side in np.linspace(-1, 1, 9)]
        check(all(tree.ray_cast(camera.location, ray.normalized())[0] is not None for ray in edge),
              f"a beach rising {start} m away reaches the lower edge of the frame")


def burst() -> None:
    """A burst with a span shows the same drops as one without, from a mesh that holds only those it throws."""
    scene_camera(1.7, 35, 0)
    start, stop, rate, life = 1.2337, 1.4371, 5000., .9

    def source(times: np.ndarray, dice: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        thrown = (times >= start) & (times < stop)
        return np.stack((dice[:, 0], dice[:, 1], np.where(thrown, .1, -99)), -1), dice[:, 2:5] * 4

    whole = shore.Spray(source, rate=rate, life=life)
    short = shore.Spray(source, rate=rate, life=life, span=(start, stop))

    def points(spray: shore.Spray) -> np.ndarray:
        found = np.empty(len(spray.object.data.vertices) * 3, np.float32)
        spray.object.data.vertices.foreach_get("co", found)
        return found.reshape(-1, 6, 3)

    def drops(spray: shore.Spray) -> np.ndarray:
        found = points(spray)
        shown = found[np.abs(found[:, 0] - found[:, 1]).max(1) > 0]
        return shown[np.lexsort(shown[:, 0].T)]

    same, most, farthest = True, 0, 0.
    for frame, seconds in enumerate((9., 0., 1.23, 1.24, 1.3, 1.4371, 1.6, 2.1, 2.3, 2.4, 9.)):
        bpy.context.scene["film_frame"] = frame
        whole.pose(seconds)
        short.pose(seconds)
        a, b = drops(whole), drops(short)
        same &= a.shape == b.shape and np.allclose(a, b, atol=1e-6)
        most = max(most, len(b))
        farthest = max(farthest, float(np.abs(points(short)).max()))
    check(same and most > 900, f"a burst with a span shows the same drops as without, up to {most}")
    check(len(points(short)) == 1017, f"its mesh holds the {len(points(short))} drops it throws, not {len(points(whole))}")
    check(farthest < 100, f"its hidden drops stay within {farthest:.0f} m")


def tint() -> None:
    scene_camera(2., 35, 0)
    # Haze takes its colour from the sky. Without one there is none.
    world = bpy.context.scene.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    for text, visibility in (("without haze", None), ("with haze", 30_000.)):
        material = shore.sand_material(text, visibility=visibility)
        surface = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        own = surface.inputs["Base Color"].links[0].from_socket
        follows = [link.to_node for link in surface.outputs[0].links]
        shore.submerge(material)
        last = surface.inputs["Base Color"].links[0].from_node
        sources = [link.from_socket for socket in last.inputs for link in socket.links]
        check(last.type == "MIX" and last.blend_type == "MULTIPLY" and own in sources
              and any(source.node.type == "COMBINE_COLOR" for source in sources if source != own),
              f"water colours a bottom {text} channel by channel")
        if visibility:
            check([node.type for node in follows] == ["MIX_SHADER"]
                  and follows == [link.to_node for link in surface.outputs[0].links], "and the haze stays in front of it")


def grids() -> None:
    for shot in SHOTS:
        grid(*shot)


PARTS = {"grids": grids, "clear": clear_water, "beach": beach, "climb": climb, "burst": burst, "tint": tint}
for part in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else PARTS:
    PARTS[part]()
if failures:
    sys.exit(f"{len(failures)} checks failed")
