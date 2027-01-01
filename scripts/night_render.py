"""Render the catalogue buildings after dark from their unchanged daytime models.

blender -b --factory-startup --python-exit-code 1 --python scripts/night_render.py -- FOLDER [--day] [NAME ...]

NAME is a building kind, such as 74, or an animation frame, such as f504. Leave it out to
render everything. --day keeps the sun, for light shows with the framing of their night pictures.
browser/make_shop.py cuts the pictures for the asset browser from .scratch/night and .scratch/day.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import landmark_render
from landmark_render import MATERIALS, linear, socket

# Panes glow from a room behind them. Everything else keeps its own hue.
PANES = {"glass", "sea", "sky", "pane", "mall-pane", "winter-glass", "winter-glass-deep", "optical_glass", "glassblue",
         "cockpit"}
POOLS = {"pool": .5, "rooftop-water": .5, "lagoon": .38, "shallows": .16}
LAMPS = {"lamp": 34., "stage-light": 9., "beacon": 14., "bulb": 11., "glow-warm": 5., "grill-ember": 9., "dial": 2.,
         "disco-wall-deep": .5, "champagne-foam": 3.2}
GLOWS = {"canvas-gold": ("#ff9d1f", .24), "canvas-ochre": ("#ff8a1f", .4), "canvas-blue": ("#2b7fe0", .16),
         "juice-green": ("#2f9a1c", .5), "lime-pulp": ("#c9e04a", .5),
         "ruby": ("#8e0f4a", .10), "ruby-light": ("#e0207f", .17)}
PETALS = {"flower", "pollen", "pink", "purple"}  # Painted with a trace of glow for daylight.
WARM, COOL = (1, .68, .36), (.86, .93, 1)
Lamp = tuple[float, float, float, float, tuple[float, float, float]]
FLOODLIGHTS: list[Lamp] = [(x, y, 21, 26000, COOL) for x in (-33, 33) for y in (-33, 33)]
# Lamps for venues whose models carry none or only weak ones: x, y, height, watts and colour.
WORK_LIGHTS: dict[str, list[Lamp]] = {
    "camp-1": [(6.1, -3.8, 1.8, 120, WARM), (-4.4, 5.5, 1.5, 90, WARM), (5.6, 4.2, 2.6, 150, WARM)],
    "3": [(5.4, -3, 9.3, 420, WARM), (5.4, 3, 9.3, 420, WARM), (-1, 3, 9.6, 500, WARM)],
    "5": [(10.2, 0, 9.4, 420, WARM), (0, 10.2, 9.4, 420, WARM), (8.2, 8.2, 16.4, 300, COOL)],
    "6": [(x, y, 24, 9000, COOL) for x in (-15, 15) for y in (-15, 15)],
    "7": [(x, y, 20, 6000, COOL) for x in (-13, 13) for y in (-13, 13)],
    "10": [(1.4, -3.8, 6.1, 900, WARM), (6, 5.5, 9, 900, WARM)],
    "24": [(3, 3, 3.3, 130, WARM), (-1, -1, 5.5, 240, WARM)],
    "28": [(3.6, 0, 11.2, 2600, WARM), (12, -12, 15, 2600, WARM), (14, 13, 11, 1500, WARM)],
    "34": [(3.5, -1.6, 8.3, 90, WARM), (-1.6, 3.5, 8.3, 90, WARM), (4.5, 4.5, 4.2, 170, WARM)],
    "57": [(13, -4, 21, 1500, COOL), (-4, 13, 19, 700, (1, .5, .8)), (9, 9, 11, 500, WARM)],
    "58": [(x, y, 20, 5000, COOL) for x in (-13, 13) for y in (-13, 13)],
    "69": [(22, 19, 8.5, 1300, WARM), (-15, -12, 13, 3200, WARM), (20, -14, 12, 2600, WARM), (-18, 21, 13, 2600, WARM)],
    "112": FLOODLIGHTS,
    "113": [(x, 14, 22, 9000, COOL) for x in (-34, 0, 34)],
    "117": [(x, 13, 20, 6500, WARM) for x in (-34, 0, 34)],
    "121": [(-19, -9, 14.5, 4200, COOL), (-19, 9, 14.5, 4200, COOL), (4, 0, 17, 3600, (1, .62, .86)), (22, 0, 15, 2600, COOL)],
    "123": [(-19, -9, 14.5, 4200, COOL), (-19, 9, 14.5, 4200, COOL), (4, 0, 17, 3600, (.86, .7, 1)), (22, 0, 15, 2600, COOL)],
}
UNLIT = {"24": {"neon-red", "neon-cyan"}}  # A parasol and a towel, painted in the colours of the arcade's tubes.
ROOM = 5.2  # Ground units between the rooms that share one switch.


def light_rooms(tree: bpy.types.NodeTree, shader: bpy.types.Node, strength: float) -> None:
    """Give every room its own lamp colour and leave some of them dark."""
    place = tree.nodes.new("ShaderNodeNewGeometry")
    cell = tree.nodes.new("ShaderNodeVectorMath")
    assert isinstance(cell, bpy.types.ShaderNodeVectorMath)
    cell.operation = "SNAP"
    socket(cell.inputs, "Vector_001").default_value = (ROOM, ROOM, ROOM * .8)
    tree.links.new(place.outputs["Position"], socket(cell.inputs, "Vector"))
    dice = tree.nodes.new("ShaderNodeTexWhiteNoise")
    tree.links.new(socket(cell.outputs, "Vector"), dice.inputs["Vector"])
    for output, stops, target in (
        ("Value", ((0, (.02, .02, .02, 1)), (.27, (.02, .02, .02, 1)), (.31, (.5, .5, .5, 1)), (1, (1, 1, 1, 1))), "Emission Strength"),
        ("Color", ((0, linear("#ff9a3c")), (.5, linear("#ffc06a")), (1, linear("#ffe2a8"))), "Emission Color"),
    ):
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        assert isinstance(ramp, bpy.types.ShaderNodeValToRGB) and ramp.color_ramp
        colors = ramp.color_ramp.elements
        while len(colors) < len(stops):
            colors.new(.5)
        for stop, (position, color) in zip(colors, stops, strict=True):
            stop.position, stop.color = position, color
        tree.links.new(dice.outputs[output], socket(ramp.inputs, "Fac"))
        source = socket(ramp.outputs, "Color")
        if target == "Emission Strength":
            power = tree.nodes.new("ShaderNodeMath")
            assert isinstance(power, bpy.types.ShaderNodeMath)
            power.operation = "MULTIPLY"
            socket(power.inputs, "Value_001").default_value = strength
            tree.links.new(source, socket(power.inputs, "Value"))
            source = socket(power.outputs, "Value")
        tree.links.new(source, socket(shader.inputs, target))


def hang_lamps(venue: str) -> None:
    """Hang the work lights of a venue, which the camera does not see."""
    scene = bpy.context.scene
    assert scene
    for x, y, height, watts, color in WORK_LIGHTS.get(venue, ()):
        lamp = bpy.data.lights.new("work light", "POINT")
        assert isinstance(lamp, bpy.types.PointLight)
        lamp.energy, lamp.color, lamp.shadow_soft_size = watts, color, .6
        stand = bpy.data.objects.new("work light", lamp)
        stand.location, stand.visible_camera = (x, y, height), False
        scene.collection.objects.link(stand)


def nightfall(venue: str) -> None:
    """Trade the sun for the moon and switch on what the models already carry."""
    scene = bpy.context.scene
    assert scene and scene.world and scene.world.node_tree and scene.view_settings
    sky = next(node for node in scene.world.node_tree.nodes if node.type == "BACKGROUND")
    for link in list(sky.inputs["Color"].links or ()):
        scene.world.node_tree.links.remove(link)
    socket(sky.inputs, "Color").default_value = (.11, .19, .46, 1)
    socket(sky.inputs, "Strength").default_value = .42
    for lamp in bpy.data.lights:
        lamp.energy *= .17  # ty: ignore[missing-attribute]  # Every lamp type has it.
        lamp.color = (.50, .66, 1)
    scene.view_settings.view_transform = "AgX"  # ty: ignore[invalid-assignment]  # OCIO profile.
    scene.view_settings.look = "AgX - Punchy"  # ty: ignore[invalid-assignment]  # OCIO look.
    scene.view_settings.exposure = .55
    cycles = getattr(scene, "cycles")
    cycles.samples = max(cycles.samples, 96)
    cycles.adaptive_threshold = .035
    cycles.max_bounces = 5
    cycles.sample_clamp_indirect = 3

    for name, mat in MATERIALS.items():
        tree = mat.node_tree
        assert tree is not None
        shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
        power, hue = socket(shader.inputs, "Emission Strength"), socket(shader.inputs, "Emission Color")
        if name in PANES:
            light_rooms(tree, shader, 1.5 if name == "sky" else 2.6)
        elif name in POOLS and power.is_linked:  # Some walls share a name with the water.
            # Lamps under the surface, broken up by the ripples the sun drew.
            links = power.links
            assert links and links[0].from_socket
            ripples, lit = links[0].from_socket, tree.nodes.new("ShaderNodeMath")
            assert isinstance(lit, bpy.types.ShaderNodeMath)
            lit.operation = "MULTIPLY_ADD"
            socket(lit.inputs, "Value_001").default_value = 1.7
            socket(lit.inputs, "Value_002").default_value = POOLS[name]
            tree.links.new(ripples, socket(lit.inputs, "Value"))
            tree.links.new(socket(lit.outputs, "Value"), power)
            hue.default_value = (.01, .42, .62, 1)
        elif name in LAMPS:
            power.default_value = LAMPS[name]
        elif name in GLOWS:
            hue.default_value, power.default_value = linear(GLOWS[name][0]), GLOWS[name][1]
        elif name in PETALS or name in UNLIT.get(venue, ()) or name.startswith("blade"):
            power.default_value = 0
        else:
            # Neon tubes and signs. Stronger light would bleach their colour.
            power.default_value *= 4
    hang_lamps(venue)


def jobs() -> dict[str, Callable[[Path], object]]:
    """Name every picture together with the call that draws it by day."""
    import campsite_render
    import commercial_render
    import enterprises_render
    import events_render
    import garden_render
    import leisure_render
    import lodgings_render
    import ports_render
    import resort_render
    import transport_render
    import venue_render
    import village_render
    from venue_animation import FRAME_SIZES, GROUPS, SHOWS

    found: dict[str, Callable[[Path], object]] = {}

    def add(kinds: tuple[int, ...], draw: Callable[[int, Path], object]) -> None:
        found.update({str(kind): partial(draw, kind) for kind in kinds})

    add((*leisure_render.LEISURE_KINDS, *leisure_render.PARK_KINDS), leisure_render.render)
    add((3, 4, 5, 19, 20, 25, 61, 71, 21, 22, 57, 59, 63), commercial_render.render)
    add((26, 27, 28, 32, 33, 62, 66, 67, 68, 69, 70), enterprises_render.render)
    add((92, 96, 100, 104), ports_render.render)
    add((112, 113, 117, 121, 123), events_render.render)
    for kind, builder, width, turn in lodgings_render.LOTS:
        found[str(kind)] = partial(lodgings_render.frame, builder, width, turn)
    for kind, size in {6: 1, 7: 1, 9: 1, 58: 1, 8: 1, 64: 2, 65: 2, 79: 3, 80: 3}.items():
        found[str(kind)] = lambda path, kind=kind, size=size: garden_render.sports_frame(kind, size, str(path))
    found["13"] = partial(resort_render.render_resort, resort_render.bungalow, 96, 48, 27, 0)
    found["53"] = partial(resort_render.render_resort, resort_render.hotel, 128, 120, 94, 0)
    found["88"] = partial(resort_render.render_resort, resort_render.pier, 96, 48, 27, 0)
    for kind in (1, 2, 10):
        found[str(kind)] = lambda path, slot=kind: village_render.frame(slot, str(path.parent))
    found["0"] = lambda path: campsite_render.render_campsites(path.with_suffix(".webp"))
    found["109"] = lambda path: transport_render.render(6, path, 1774, 887)

    # The runways are painted, and airfield_art.py stands these buildings on them.
    for sheet, width, height, models in (("airfield-terminals", 1774, 887, (0, 1)), ("airport-terminals", 1800, 1024, (2, 3, 4, 5)),
                                         ("airfield-towers", 560, 720, (16, 17, 18))):
        for index, model in enumerate(models):
            found[f"{sheet}-{index}"] = lambda path, model=model, width=width, height=height: transport_render.render(model, path, width, height)

    # Moving lights spill over a whole venue, so each state is a picture of all of it.
    # The casino turns its wheel and its sign together.
    for first, (kind, *_) in SHOWS.items():
        states = next(group for group in GROUPS if group.start == first)
        for phase, frame in enumerate(states if first != 593 else ()):
            found[f"f{frame}"] = partial(leisure_render.render, kind, phase=phase)
    for frame, (_, height) in FRAME_SIZES.items():
        if height and frame >= 359 and f"f{frame}" not in found and frame not in range(593, 603):
            found[f"f{frame}"] = partial(venue_render.render, frame)
    return found


def main() -> None:
    folder, *names = sys.argv[sys.argv.index("--") + 1:]
    sunny = "--day" in names
    names = [name for name in names if name != "--day"]
    target = Path(folder).resolve()
    target.mkdir(parents=True, exist_ok=True)
    day = landmark_render.render_frame

    def night(path: str | Path) -> None:
        if not sunny:
            nightfall(Path(path).stem)
        day(path)

    # The render scripts take this name when they load, so it has to change first.
    landmark_render.render_frame = night  # ty: ignore[invalid-assignment]  # Same call.
    work = jobs()
    for name in names or work:
        work[name](target / f"{name}.png")


if __name__ == "__main__":
    main()
