"""A working lighthouse on a sea cliff after sunset, seen from a boat gliding past."""

from collections.abc import Callable
from math import atan2, cos, exp, pi, radians, sin, tau
from random import Random
from typing import Any

import bpy
import numpy as np
from cinema_fauna import gull
from cinema_flora import Garden
from cinema_interiors import Build
from cinema_look import Nodes, camera, grade, lens, surface
from cinema_shore import (
    OCEAN,
    Field,
    Spray,
    add_haze,
    dusk_sky,
    grain,
    open_sea,
    smooth,
)
from cinema_shots import TAKES
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SECONDS = TAKES["headland"][1]
# The optic turns once every nine seconds with two beams, and one meets the lens as the shot ends.
TURN = 9.
TOWER = Vector((-31., 150., 0.))
# Waves that burst on the rocks: seconds into the shot, place along the cliff, metres off the rock and speed
# upward. The first answers the breaker cue.
BURSTS = np.array(((2.45, -5., .7, 13.5), (4.75, 36., .7, 10.), (.25, -47., .7, 7.), (6.0, -23., .7, 6.5)))


def glazing(name: str, color: tuple[float, float, float], rough: float) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Transmission Weight"].default_value = 1
    shader.inputs["IOR"].default_value = 1.5
    return material


def glow(name: str, color: tuple[float, float, float], strength: float) -> tuple[bpy.types.Material, Any]:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = Nodes(material.node_tree)
    nodes.tree.nodes.clear()
    light = nodes.new("ShaderNodeEmission", Color=color, Strength=strength)
    nodes.new("ShaderNodeOutputMaterial", Surface=light.outputs[0])
    return material, light.inputs["Strength"]


def tower() -> tuple[Any, Any, Any]:
    """Rendered masonry shaft, iron gallery and lantern, 24 metres to the ball. Returns root, optic and lamp level."""
    white = surface("stucco", tint=(.66, .63, .57), grime=(0, 9, .7), soil=(.25, .20, .14), vary=.8, name="Limewashed render")
    granite = surface("concrete", tint=(.25, .235, .215), vary=.8, name="Granite dressings")
    iron = surface("painted_metal", tint=(.045, .055, .05), rough=.12, name="Lantern ironwork")
    copper = surface("rust", tint=(.13, .19, .16), rough=.2, name="Weathered copper dome")
    dark = surface("varnish", tint=(.02, .02, .02), name="Dark openings")
    pane = glazing("Lantern panes", (.97, .99, .98), .015)
    b = Build()
    b.lathe((0, 0, 0), [(3.75, -2.5), (3.75, .35), (3.6, .55), (3.45, .62)], granite, segments=72)
    shaft = [(3.15 - .95 * (z / 16.4) ** .85, .62 + z) for z in (0, 1.5, 3.5, 6, 9, 12, 14.5, 16.4)]
    b.lathe((0, 0, 0), shaft, white, segments=72, sharp=9)
    for z in (6.4, 11.6):
        r = 3.15 - .95 * ((z - .62) / 16.4) ** .85
        b.lathe((0, 0, 0), [(r - .02, z - .16), (r + .10, z - .12), (r + .10, z + .12), (r - .02, z + .17)], granite, segments=72)
    # Corbelled gallery.
    b.lathe((0, 0, 0), [(2.18, 16.7), (2.30, 16.8), (2.36, 17.0), (2.75, 17.35), (3.12, 17.5), (3.18, 17.55), (3.18, 17.78),
                        (3.10, 17.84), (1.6, 17.88)], granite, segments=72)
    for i in range(20):
        a = tau * i / 20
        b.box((2.62 * cos(a), 2.62 * sin(a), 17.22), (.72, .20, .46), granite, bevel=.03, turn=Matrix.Rotation(a, 3, "Z"))
    for i in range(24):
        a = tau * i / 24
        x, y = 3.02 * cos(a), 3.02 * sin(a)
        b.tube([(x, y, 17.8), (x, y, 18.92)], .022, iron, sides=8)
    for z, r in ((18.14, .012), (18.42, .012), (18.68, .012), (18.92, .028)):
        b.tube([(3.02 * cos(tau * i / 72), 3.02 * sin(tau * i / 72), z) for i in range(73)], r, iron, sides=8, cap=False)
    # Lantern: iron murette, two tiers of slanting astragals, dome with ventilator and rod.
    b.lathe((0, 0, 0), [(1.72, 17.86), (1.72, 18.72), (1.80, 18.78), (1.80, 18.86), (1.66, 18.90)], iron, segments=48)
    b.lathe((0, 0, 0), [(1.64, 18.88), (1.64, 21.32)], pane, segments=48)
    for i in range(16):
        for tier in (0, 1):
            for lean in (-1, 1):
                a, c = tau * i / 16, tau * (i + .5 * lean) / 16
                z = 18.88 + 1.22 * tier
                b.tube([(1.67 * cos(a if tier == 0 else c), 1.67 * sin(a if tier == 0 else c), z),
                        (1.67 * cos(c if tier == 0 else a), 1.67 * sin(c if tier == 0 else a), z + 1.22)], .022, iron, sides=6)
    for z in (18.9, 20.10, 21.32):
        b.tube([(1.67 * cos(tau * i / 48), 1.67 * sin(tau * i / 48), z) for i in range(49)], .035, iron, sides=8, cap=False)
    b.lathe((0, 0, 0), [(1.60, 21.30), (1.98, 21.34), (2.02, 21.46), (1.82, 21.58), (1.55, 21.95), (1.08, 22.36), (.55, 22.62),
                        (.30, 22.70), (.28, 22.86), (.40, 22.98), (.44, 23.14), (.36, 23.32), (.16, 23.44), (.03, 23.50), (.018, 25.2), (.001, 25.22)],
            copper, segments=48, sharp=.7)
    # Door and stair windows face the boat.
    for z, tall, wide in ((1.75, 2.3, 1.05), (5.0, 1.05, .62), (9.3, 1.05, .62), (13.9, 1.0, .58)):
        r = 3.15 - .95 * (max(z - .62, 0) / 16.4) ** .85
        a = -pi / 2 + {1.75: .55, 5.0: .15, 9.3: -.22, 13.9: .12}[z]
        turn = Matrix.Rotation(a + pi / 2, 3, "Z")
        for offset, size, mat in (((0, -.02, 0), (wide, .16, tall), dark), ((0, -.10, tall / 2 + .10), (wide + .44, .30, .22), granite),
                                  ((0, -.12, -tall / 2 - .07), (wide + .40, .34, .15), granite),
                                  ((-wide / 2 - .09, -.08, 0), (.18, .26, tall), granite), ((wide / 2 + .09, -.08, 0), (.18, .26, tall), granite)):
            place = Vector((r * cos(a), r * sin(a), z)) + turn @ Vector(offset)
            b.box(place, size, mat, bevel=.025, turn=turn)
        if z > 3:
            for bar in (0, 1):
                place = Vector((r * cos(a), r * sin(a), z)) + turn @ Vector((0, -.12, 0))
                b.box(place, (.05, .04, tall) if bar else (wide, .04, .05), white, bevel=.005, turn=turn)
    root = b.done("Lighthouse")

    # A turning optic of stepped prisms with two bull's eyes.
    prism = glazing("Prism glass", (.90, .98, .93), .02)
    optic = Build()
    steps = [(.62 + .055 * (k % 2) - .16 * abs(k - 13) / 13, 19.05 + 1.95 * k / 26) for k in range(27)]
    optic.lathe((0, 0, 0), steps, prism, segments=32, sharp=.2)
    for side in (0, pi):
        for ring in range(5):
            r = .10 + .085 * ring
            optic.tube([(.70 * cos(side) - r * cos(t) * sin(side), .70 * sin(side) + r * cos(t) * cos(side), 20.02 + r * sin(t))
                        for t in (tau * i / 32 for i in range(33))], .024, prism, sides=8, cap=False)
    turning = optic.done("Fresnel optic", root)
    burner, level = glow("Lamp", (1, .72, .36), 60)
    lamp = Build()
    lamp.lathe((0, 0, 0), [(.001, 19.82), (.09, 19.88), (.11, 20.02), (.08, 20.20), (.001, 20.24)], burner, segments=16)
    lamp.done("Burner", root)
    return root, turning, level


def flash(optic: Any) -> None:
    """The lens face filling with light for a viewer inside the beam, and its glare in the sea haze.

    Both stand outside the lantern panes: light seen through them counts as indirect and is clamped.
    """
    # Name, metres from the axis, height over the lamp and radius. The halo hangs lower to line up for a boat far below.
    for name, out, up, wide in (("Lens flash", 1.74, 0., .62), ("Lens halo", 4., -.48, 8.)):
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        n = Nodes(material.node_tree)
        n.tree.nodes.clear()
        geometry = n.new("ShaderNodeNewGeometry")
        toward, normal = n.split(geometry.outputs["Incoming"]), n.split(geometry.outputs["Normal"])
        # The angle off the beam as seen from above, since the boat lies far below it.
        across = n.math("ADD", n.math("MULTIPLY", toward[0], normal[0]), n.math("MULTIPLY", toward[1], normal[1]))
        flat = n.math("SQRT", n.math("ADD", n.math("POWER", toward[0], 2), n.math("POWER", toward[1], 2)))
        aimed = n.math("MAXIMUM", n.math("DIVIDE", across, flat), 0)
        # A power of 140 leaves a third of the light 7 degrees off the axis.
        level = n.math("MULTIPLY", n.math("POWER", aimed, 140), n.math("SUBTRACT", 1, geometry.outputs["Backfacing"]))
        at = n.split(n.new("ShaderNodeTexCoord").outputs["Object"])
        away = n.math("SQRT", n.math("ADD", n.math("POWER", at[1], 2), n.math("POWER", at[2], 2)))
        rim = n.math("MAXIMUM", n.math("SUBTRACT", 1, n.math("DIVIDE", away, wide)), 0)
        if name == "Lens flash":
            spread = n.math("MULTIPLY", n.math("POWER", rim, 1.5), 160)
        else:
            spread = n.math("MULTIPLY", n.math("MULTIPLY", n.math("EXPONENT", n.math("DIVIDE", away, -1.1)), rim), 3.2)
        light = n.new("ShaderNodeEmission", Color=(1, .84, .58), Strength=n.math("MULTIPLY", level, spread))
        both = n.new("ShaderNodeAddShader")
        n.put(both.inputs[0], light.outputs[0])
        n.put(both.inputs[1], n.new("ShaderNodeBsdfTransparent").outputs[0])
        n.new("ShaderNodeOutputMaterial", Surface=both.outputs[0])
        mesh = bpy.data.meshes.new(name)
        corners = [(side * out, side * wide * cos(tau * i / 40), wide * sin(tau * i / 40)) for side in (1, -1) for i in range(40)]
        mesh.from_pydata(corners, [], [tuple(range(40)), tuple(range(40, 80))])
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent, obj.location.z = optic, 20.02 + up
        obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False


def cottage() -> Any:
    """Keeper's house: limewashed walls, pantiles, two chimneys and two lit windows."""
    white = surface("plaster", tint=(.60, .56, .49), grime=(0, 1.4, .8), soil=(.22, .17, .11), name="Cottage walls")
    tiles = surface("roof", tint=(.21, .070, .035), name="Old pantiles")
    stone = surface("concrete", tint=(.22, .20, .18), name="Cottage stone")
    frame = surface("painted_planks", tint=(.10, .17, .19), name="Cottage joinery")
    lit, _ = glow("Lamplit room", (1, .50, .17), 2.6)
    b = Build()
    long, deep, eaves, ridge = 11.4, 5.4, 2.9, 5.0
    b.box((0, 0, eaves / 2 - .6), (long, deep, eaves + 1.2), white, bevel=.04)
    for side in (-1, 1):
        # Gable ends as thin courses under the rake.
        for k in range(14):
            z = eaves + (ridge - eaves) * (k + .5) / 14
            b.box((side * (long / 2 - .2), 0, z), (.4, deep * (1 - (k + .5) / 14), (ridge - eaves) / 14 + .01), white, bevel=0)
        b.box((side * (long / 2 - .7), 0, ridge + .45), (.95, .62, 1.7), white, bevel=.03)
        b.box((side * (long / 2 - .7), 0, ridge + 1.33), (1.12, .78, .14), stone, bevel=.03)
        for pot in (-.2, .2):
            b.lathe((side * (long / 2 - .7) + pot, 0, ridge + 1.4), [(.13, 0), (.12, .4), (.15, .44), (.10, .46)], tiles, segments=14)
        slope = atan2(ridge - eaves, deep / 2)
        length = (deep / 2 + .35) / cos(slope)
        b.box((0, side * (deep / 4 + .06), (eaves + ridge) / 2 + .03), (long + .5, length, .12), tiles, bevel=.02,
              turn=Matrix.Rotation(-side * slope, 3, "X"))
    b.tube([(-long / 2 - .25, 0, ridge + .13), (long / 2 + .25, 0, ridge + .13)], .13, tiles, sides=10)
    front = -deep / 2
    for x, bright in ((-3.9, True), (-1.6, False), (2.0, True), (4.2, False)):
        b.box((x, front + .02, 1.62), (.92, .10, 1.2), lit if bright else frame, bevel=0)
        for dx, dz, w, h in ((0, 0, .05, 1.2), (0, 0, .92, .05), (-.48, 0, .09, 1.32), (.48, 0, .09, 1.32), (0, .63, 1.05, .09), (0, -.65, 1.16, .10)):
            b.box((x + dx, front - .05, 1.62 + dz), (w, .08, h), frame, bevel=.008)
    b.box((.2, front - .01, 1.05), (.95, .10, 2.1), frame, bevel=.01)
    return b.done("Keeper's cottage")


def beam(root: Any) -> Any:
    """Light in the sea haze: two long cones whose brightness fades with distance and toward the edge."""
    material = bpy.data.materials.new("Beam in sea haze")
    material.use_nodes = True
    nodes = Nodes(material.node_tree)
    nodes.tree.nodes.clear()
    at = nodes.split(nodes.new("ShaderNodeTexCoord").outputs["Object"])
    away = nodes.math("ABSOLUTE", at[0])
    fade = nodes.math("DIVIDE", 1, nodes.math("ADD", 1, nodes.math("POWER", nodes.math("DIVIDE", away, 26), 1.5)))
    facing = nodes.new("ShaderNodeLayerWeight", Blend=.5).outputs["Facing"]
    core = nodes.math("POWER", nodes.math("SUBTRACT", 1, facing), 2.2)
    level = nodes.math("MULTIPLY", nodes.math("MULTIPLY", fade, core), .20)
    light = nodes.new("ShaderNodeEmission", Color=(1, .80, .52), Strength=level)
    both = nodes.new("ShaderNodeAddShader")
    nodes.put(both.inputs[0], light.outputs[0])
    nodes.put(both.inputs[1], nodes.new("ShaderNodeBsdfTransparent").outputs[0])
    nodes.new("ShaderNodeOutputMaterial", Surface=both.outputs[0])
    b = Build()
    for side in (-1, 1):
        b.tube([(side * (1.75 + 190 * k / 24), 0, 0) for k in range(25)], [.42 + 5.2 * k / 24 for k in range(25)], material, sides=40, cap=False)
    obj = b.done("Beam", root, (0, 0, 20.02))
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    return obj


def east_light(power: float) -> bpy.types.Object:
    """The sky opposite the sunset, still bright blue, on the side of the land that faces the boat.

    The photographed dusk holds little light there, and without it rock and trees turn into a black cut-out.
    """
    lamp = bpy.data.lights.new("Eastern sky", "SUN")
    lamp.energy, lamp.angle, lamp.color = power, radians(70), (.74, .82, 1.)
    obj = bpy.data.objects.new(lamp.name, lamp)
    bpy.context.scene.collection.objects.link(obj)
    # From behind the boat and to the right, so that it rakes the rock and shows its relief.
    obj.rotation_euler = Vector((.68, -.60, .42)).to_track_quat("Z", "Y").to_euler()
    return obj


def headland(garden: Garden) -> BVHTree:
    """Scanned cliffs along the water, a grassed rise behind them and broken rock at the foot."""
    parts = [garden.rock("grass_cliff", (-34, 138, -.6), 132, turn=0, sink=.06, value=1.2),
             garden.rock("cliff", (-80, 137, -.8), 46, turn=-.9, sink=.18, value=1.15),
             garden.rock("cliff", (27, 143, -.8), 40, turn=.10, sink=.34, value=1.15),
             garden.rock("crag", (33, 147, -.5), 21, turn=.6, sink=.12, value=1.05),
             garden.rock("crag", (43, 144, -.5), 13, turn=2.1, sink=.16, value=1.)]
    # Broken rock runs out to the right and drops into the sea, so the horizon stays open there.
    for i, (x, y, size) in enumerate(((-66, 128, 9), (-60, 121, 5), (-47, 123, 7), (-38, 120, 4.5), (-22, 121, 6), (-5, 119, 8), (9, 121, 5),
                                      (24, 124, 9), (37, 131, 11), (47, 136, 8), (55, 134, 5), (61, 139, 3.4), (-74, 131, 5), (-53, 117, 3))):
        parts.append(garden.rock("crag" if i % 3 or i == 6 else "boulder", (x, y, -.4), size, sink=.30, value=.95))
    bpy.context.view_layer.update()
    points: list[Vector] = []
    faces: list[tuple[int, ...]] = []
    for part in parts:
        base = len(points)
        points += [part.matrix_world @ v.co for v in part.data.vertices]
        faces += [tuple(base + i for i in face.vertices) for face in part.data.polygons]
    return BVHTree.FromPolygons(points, faces)


class Wash:
    """White water that climbs the foot of the rocks as each swell arrives, for the sea's `effects`.

    From a boat, foam lying on the water at this distance is thinner than a pixel. What shows is the water that
    stands up against the rock, so the wash follows the scanned rock line and not a depth curve.
    """

    height = .8

    def __init__(self, land: BVHTree) -> None:
        self.along = np.arange(-96, 96, .5)
        hits = [land.ray_cast(Vector((x, 60, .5)), Vector((0, 1, 0)), 100)[0] for x in self.along]
        self.rock = np.array([hit.y if hit else 400. for hit in hits])

    def front(self, x: float) -> float:
        """Where the rock meets the water, in metres from the boat's track."""
        return float(np.interp(x, self.along, self.rock))

    def __call__(self, x: Field, y: Field, seconds: float) -> tuple[Field, Field, Field]:
        lift, foam = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
        gap = np.interp(x, self.along, self.rock) - y
        near = np.nonzero((np.abs(x) < 95) & (gap > -4) & (gap < 16))[0]
        if not len(near):
            return lift, foam, foam
        x, y, gap = x[near], y[near], np.maximum(gap[near], 0)
        ragged = grain(x, y, 4.5, 2)
        rise, froth = np.zeros(len(near)), np.zeros(len(near))
        # Two swells of different period reach each stretch of rock at their own time.
        for period, share, seed in ((8.5, 1., 5), (5.3, .7, 6)):
            beat = seconds / period + .22 * grain(x, 0 * x, 60, seed)
            for wave in (np.floor(beat), np.floor(beat) - 1):
                age = (beat - wave) * period
                size = share * np.clip(.55 + .5 * grain(x + 41 * wave, 23 * wave, 17, seed), .15, 1.2)
                rise = np.maximum(rise, size * smooth(0, .55, age) * np.exp(-np.maximum(age - .55, 0) / 1.2))
                froth = np.maximum(froth, size * smooth(0, .3, age) * np.exp(-age / 3.2) * smooth(3 + 1.6 * age, .5 + .7 * age, gap))
        for when, at, _, up in BURSTS:
            late, wide = seconds - when, np.abs(x - at)
            if late > -.6:
                rise = np.maximum(rise, up / 11 * np.exp(-(wide / 5.5)**2) * smooth(-.6, .1, late) * exp(-max(late, 0) / .9))
                # What was thrown up falls back and spreads along the rock.
                froth = np.maximum(froth, smooth(6 + 2.2 * max(late, 0), 3, wide) * smooth(-.4, .2, late) * exp(-max(late, 0) / 3.6) * smooth(9, 2, gap))
        # Rounded off at the top: heaped water sags, and only drops fly higher.
        lift[near] = self.height * np.tanh(1.3 * rise) * np.exp(-(gap / 3.2)**2) * np.clip(1 + .16 * ragged, .6, 1.4)
        foam[near] = np.clip(1.25 * froth * np.clip(.8 + .35 * ragged, .1, 1.3), 0, 1)
        return lift, foam, .7 * foam


def spray(wash: Wash) -> Spray:
    """Single waves that burst on the rock. Each drop stands for a clot of foam, down to a tenth of a pixel."""
    def source(times: Field, dice: Field) -> tuple[Field, Field]:
        start, speed = np.tile((0., 125., -9.), (len(times), 1)), np.zeros((len(times), 3))
        for when, x, out, up in BURSTS:
            late = times - when
            now = (late > 0) & (late < .6)
            wide = 4.6 * (2 * dice[:, 0] - 1)
            # The face of the rock splits the water into jets of different height, and the wave hits one end first.
            jets = np.clip(.52 + .30 * np.sin(1.7 * wide + 7 * when) + .24 * np.sin(4.1 * wide + 3 * when), .12, 1.05)
            height = up * jets * (1 - .4 * (wide / 4.6 + .25)**2) * (1 - 1.2 * late) * (.10 + .90 * dice[:, 1]**.8)
            here = np.stack((x + wide + 3 * late * np.sign(wide), wash.front(x) - out + .8 * (dice[:, 2] - .5), np.full(len(times), .5)), -1)
            throw = np.stack((.9 * wide + 3.0 * (dice[:, 3] - .5), -2.4 * dice[:, 4], height), -1)
            start, speed = np.where(now[:, None], here, start), np.where(now[:, None], throw, speed)
        return start, speed

    return Spray(source, rate=72_000, life=2., size=(.010, .072), wind=(1.8, .6, 0), floor=-.2, seed=4, name="Breaker")


def setup(name: str) -> Callable[[float], None]:
    if name != "headland":
        raise ValueError(name)
    # In the film this shot falls between sunset and afterglow, so its light lies between theirs.
    grade(exposure=-1.42)
    lens()
    # The sun has just gone, a little left of the picture.
    sky = dusk_sky(-.005, pi / 2 + radians(27), warmth=.7, photo=.7, glow=(3.2, 1.5, .09))
    east_light(4.4)
    garden = Garden(seed=31, wind=6., heading=.3)
    land = headland(garden)

    def top(x: float, y: float) -> float:
        hit = land.ray_cast(Vector((x, y, 200)), Vector((0, 0, -1)))[0]
        return hit.z if hit else 0.

    root, optic, lamp = tower()
    root.location = TOWER.x, TOWER.y, top(TOWER.x, TOWER.y) - .3
    rays = beam(root)
    flash(optic)
    house = cottage()
    house.location = TOWER.x + 13, TOWER.y + 1, top(TOWER.x + 13, TOWER.y + 1)
    house.rotation_euler.z = .12
    for x, y, tall in ((-6, 149, 8.5), (-2.5, 151, 10), (2, 148, 7.5), (15, 150, 9), (19, 151, 7), (-52, 151, 9)):
        garden.palm((x, y, top(x, y) - .2), tall, detail="far")
    # Wind-cut scrub in low overlapping clumps, with rock showing between them, breaks the line of the cliff top.
    chance = Random(18)
    for _ in range(64):
        x = chance.uniform(-86, 35)
        edge = next((y for y in range(124, 153) if top(x, y) > 10.5), 0)
        if not edge or abs(x - TOWER.x) < 4.5:
            continue
        y = edge + chance.uniform(.6, 4.5)
        if chance.random() < .22:
            garden.rock("crag", (x, y, top(x, y) - .1), chance.uniform(1.4, 4.2), sink=.42, value=1.05)
            continue
        wide = chance.uniform(.5, 1.5)
        garden.bush((x, y, top(x, y) - .35), wide, wide * chance.uniform(.45, .95), flower=None, leaf=chance.choice(("seagrape", "ficus", "ficus")))
    garden.jungle((-150, 172), (22, 176), depth=120, height=27, beach=2, palms=9, seed=4)
    garden.island((420, 2600, -1), 300, 120, palms=0, veil=0)
    eye = camera(42, 5.6, gate="full")
    wash = Wash(land)
    burst = spray(wash)
    birds = [gull() for _ in range(3)]
    sea = open_sea(5.2, -pi / 2 - .38, swell=1.1, swell_period=8.5, swell_heading=-pi / 2 + .3, water=OCEAN, seed=9, sun=sky.sun, foam=.6, effects=[wash])
    for material in {slot.material for obj in bpy.context.scene.objects for slot in obj.material_slots}:
        if material and "water" not in material.name.lower() and material.name not in {"Lamp", "Beam in sea haze", "Lens flash", "Lens halo"}:
            add_haze(material, 9000)

    def pose(q: float) -> None:
        now = q * SECONDS
        at = Vector((-9 + 5.5 * q, 0, 3.1 + .10 * sin(tau * .16 * now + .5)))
        eye.location = at
        ahead = Vector((-7.5 + 4.2 * q, 139, 15.5 + .8 * q)) - at
        eye.rotation_euler = ahead.to_track_quat("-Z", "Y").to_euler()
        eye.rotation_euler.rotate_axis("Z", radians(.45 * sin(tau * .13 * now + 1.1)))
        eye.data.dof.focus_distance = 139
        toward = atan2(at.y - TOWER.y, at.x - TOWER.x)
        turn = toward + tau * (now - SECONDS + .03) / TURN
        optic.rotation_euler.z = rays.rotation_euler.z = turn
        off = (turn - toward + pi / 2) % pi - pi / 2
        lamp.default_value = 60 + 5200 * exp(-(off / radians(4)) ** 2)
        for k, bird in enumerate(birds):
            # Circling on the lift along the cliff, mostly gliding.
            a = 2.1 * k + (.33 - .04 * k) * now
            beat = max(0., sin(.9 * now + 2.4 * k)) ** 2
            rise = bird.fly((2.6 + .1 * k) * now + .3 * k, effort=beat, glide=1 - beat)
            bird.root.location = (4 + 9 * k + (9 + 3 * k) * cos(a), 96 - 6 * k + 7 * sin(a), 21 + 3.4 * k + .8 * sin(.7 * now + k) + rise)
            bird.root.rotation_euler = (-.42, 0, a + pi / 2)
        garden.sway(now)
        burst.pose(now)
        sea.pose(now)

    return pose
