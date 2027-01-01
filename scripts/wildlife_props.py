"""Props of the animal takes: galvanised bucket, inflatable mattress, poured water and air bubbles.

Units are metres. Meshes keep their vertex count, so motion blur works.
"""

from collections.abc import Callable
from math import cos, pi, sin
from typing import Any

import bpy
import numpy as np
from cinema_look import Nodes, metal, plastic
from fauna_core import (
    Shape,
    ball,
    build,
    empty,
    limb,
    node,
    reshape,
    sheet,
    smooth,
    surface,
    sweep,
)
from mathutils import Matrix, Vector

Array = np.ndarray
BUCKET = (.128, .185, .33)
BAIL = .165


def clear_water(name: str = "Loose water", *, air: bool = False) -> bpy.types.Material:
    """Refracting water that lets shadow rays through. Air makes the inside of a bubble seen under water."""
    mat, tree, _ = surface(name)
    glass = node(tree, "BsdfGlass", {"Roughness": 0., "IOR": 1/1.333 if air else 1.333})
    path = node(tree, "LightPath")
    through = node(tree, "BsdfTransparent", {0: (.93, .95, .95, 1)})
    mixed = node(tree, "MixShader", {0: path.outputs["Is Shadow Ray"], 1: glass.outputs[0], 2: through.outputs[0]})
    output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    tree.links.new(mixed.outputs[0], output.inputs["Surface"])
    return mat


def _galvanised() -> bpy.types.Material:
    """Zinc in soft crystals under a dull grey skin of oxide. Bare metal mirrored the pool so well that the pail looked like glass."""
    mat = metal("steel", rough=.62, smudge=.7, tarnish=.25, name="Galvanised zinc")
    tree: Any = mat.node_tree
    n = Nodes(tree)
    shader = next(x for x in tree.nodes if x.type == "BSDF_PRINCIPLED")
    crystal = n.new("ShaderNodeTexVoronoi", Vector=n.new("ShaderNodeTexCoord").outputs["Object"], Scale=74.).outputs["Color"]
    tone = n.math("ADD", .34, n.math("MULTIPLY", n.new("ShaderNodeRGBToBW", Color=crystal).outputs[0], .16))
    n.put(shader.inputs["Base Color"], n.scaled((.92, .97, 1.), tone))
    n.put(shader.inputs["Metallic"], .45)
    return mat


class Bucket:
    """A 25 litre pail. Its frame has the origin at the middle of the rim, +Z along the axis and the bail ears on Y.

    pose(frame, bail, fill) takes a world matrix, the world point the bail is held at, and the depth of water.
    """

    def __init__(self) -> None:
        low, high, tall = BUCKET
        zinc = _galvanised()
        self.root = empty("Bucket")
        wall = [(0, -tall+.012), (low-.004, -tall+.012), (high-.002, -.004), (high+.004, .004), (high+.009, -.001), (high+.006, -.010),
                (high+.001, -.012)]
        for at in (.30, .62):
            r = high+(low-high)*at
            wall += [(r+.0015, -tall*at+.010), (r+.0060, -tall*at), (r+.0010, -tall*at-.010)]
        wall += [(low+.003, -tall+.012), (low+.005, -tall), (low-.006, -tall-.002), (low-.010, -tall+.006), (0, -tall+.008)]
        turn = np.linspace(0, 2*pi, 73)
        grid = np.array([[(r*cos(a), r*sin(a), z) for a in turn] for r, z in wall])
        build("Bucket wall", sheet(grid), [zinc], parent=self.root)
        for side in (-1, 1):
            build("Bucket ear", limb([(0, side*(high+.002), -.045), (0, side*(high+.010), -.020), (0, side*(high+.012), .012)],
                                     [.017, .015, .012], count=10, sides=14, flat=.35), [zinc], parent=self.root)
        self.bail = empty("Bucket bail", self.root)
        wide = high+.014
        arc = [(0, wide*cos(a), BAIL*sin(a)**.8) for a in np.linspace(.02, pi-.02, 25)]
        build("Bail wire", limb(arc, [.0036]*25, count=60, sides=10, up=(1, 0, 0)), [metal("steel", rough=.3)], parent=self.bail)
        grip = [(0, y, BAIL-.0025-.9*y*y) for y in (-.058, -.054, -.03, 0, .03, .054, .058)]
        build("Bail grip", limb(grip, [.008, .0125, .0135, .0135, .0135, .0125, .008], count=24, sides=16, up=(1, 0, 0)),
              [plastic((.035, .033, .030), rough=.5)], parent=self.bail)
        spokes, rings = np.linspace(0, 2*pi, 65), np.linspace(0, 1, 15)
        self.angle, self.share = np.meshgrid(spokes, rings)
        self.water = build("Water in the bucket", sheet(np.zeros((15, 65, 3))), [clear_water()], parent=self.root)

    def pose(self, frame: Matrix, held: Vector, fill: float, seconds: float) -> None:
        self.root.matrix_basis = frame
        local = frame.inverted() @ held
        self.bail.rotation_euler = (0, float(np.arctan2(local.x, local.z)), 0)
        self.water.hide_render = fill < .012
        low, high, tall = BUCKET
        up = frame.to_3x3().inverted() @ Vector((0, 0, 1))
        lean = np.array((up.x, up.y))/max(.12, up.z)
        x, y = np.cos(self.angle)*self.share, np.sin(self.angle)*self.share
        radius = np.full_like(x, high)
        # The level sheet of water meets a wall that widens upward, so solve radius and height together.
        for _ in range(4):
            z = np.clip(-tall+fill-(x*lean[0]+y*lean[1])*radius, -tall+.014, -.004)
            radius = low+(high-low)*(z+tall)/tall-.003
        ripple = .0016*np.sin(31*x+9.*seconds)*np.cos(27*y-7.*seconds)+.0010*np.sin(47*(x*x+y*y)**.5-14*seconds)
        z = z+ripple*(1-self.share**6)
        reshape(self.water, np.stack((x*radius, y*radius, z), -1).reshape(-1, 3))


def mattress(color: tuple[float, float, float] = (.80, .50, .015)) -> bpy.types.Object:
    """Inflated vinyl mattress, 1.95 by 0.82 m. The head end is +Y and its waterline is z = 0."""
    root = empty("Inflatable mattress")
    vinyl = plastic(color, rough=.20, name="Yellow vinyl")
    tree: Any = vinyl.node_tree
    shader = next(x for x in tree.nodes if x.type == "BSDF_PRINCIPLED")
    shader.inputs["Coat Weight"].default_value, shader.inputs["Coat Roughness"].default_value = .6, .12
    shader.inputs["Subsurface Weight"].default_value = .22
    shader.inputs["Subsurface Radius"].default_value = (.03, .018, .004)
    long, wide, tubes = .80, .41, 5
    u, v = np.meshgrid(np.linspace(-1, 1, 141), np.linspace(-1, 1, 181))
    # Tubes meet in welded valleys, and the weld at each end pulls the vinyl into small folds.
    wave = np.abs(np.cos((u+1)/2*tubes*pi+pi/2))**.62
    ends = np.clip(1-np.abs(v)**14, 0, 1)**.5
    folds = .0035*np.sin(u*tubes*pi*7+1.3)*np.exp(-(1-np.abs(v))/.055)
    height = (.012+.062*wave)*ends+folds*wave*ends
    x = u*wide*(1-.035*np.abs(v)**10)
    y = v*long-.16+.010*(1-wave)*np.sign(v)*np.abs(v)**8
    for side in (1, -1):
        grid = np.stack((x, y, side*height*(1. if side > 0 else .85)), -1)
        build("Mattress skin", sheet(grid if side > 0 else grid[:, ::-1]), [vinyl], parent=root)
    pillow = [(-.40, .80, .012, .006, .02, .012), (-.385, .80, .012, .06, .10, .055), (-.30, .80, .014, .07, .135, .075), (0, .80, .014, .07, .138, .078),
              (.30, .80, .014, .07, .135, .075), (.385, .80, .012, .06, .10, .055), (.40, .80, .012, .006, .02, .012)]
    build("Mattress pillow", sweep(pillow, 60, 36, up=(0, 0, 1)), [vinyl], parent=root)
    # The pillow starts 2 cm past the tubes. A welded web of vinyl joins them.
    u, v = np.meshgrid(np.linspace(-1, 1, 121), np.linspace(0, 1, 13))
    web = np.stack((u*.385, .615+.125*v, .010+.012*v+.0025*np.sin(u*tubes*pi*3+.7)*np.sin(v*pi)), -1)
    build("Mattress web", sheet(web), [vinyl], parent=root)
    rim = [(sx*(wide+.004), -.16+sy*long, 0) for sx, sy in ((-1, -1), (-1, 1), (1, 1), (1, -1), (-1, -1))]
    build("Mattress weld", limb(rim, [.004]*5, count=80, sides=6, flat=.3), [vinyl], parent=root)
    build("Mattress valve", ball((.30, -.90, .03), (.013, .013, .016)), [plastic((.75, .74, .70))], parent=root)
    return root


class Pour:
    """A sheet of water that leaves a moving lip and falls.

    lip(t) -> (point, speed) in world space, flow(t) from 0 to 1. Each ring of the mesh keeps its age, so the
    stream is exact at any time.
    """

    def __init__(self, lip: Callable[[float], tuple[Vector, Vector]], flow: Callable[[float], float], fall: float,
                 width: float = .10) -> None:
        self.lip, self.flow, self.width = lip, flow, width
        self.ages, self.turn = np.linspace(0, fall, 40), np.linspace(0, 2*pi, 25)
        self.object = build("Poured water", sheet(np.zeros((40, 25, 3))), [clear_water("Poured water")], rest=False)

    def pose(self, seconds: float) -> None:
        grid = np.empty((40, 25, 3))
        for i, age in enumerate(self.ages):
            born = seconds-float(age)
            at, speed = self.lip(born)
            amount = self.flow(born)
            middle = at+speed*float(age)+Vector((0, 0, -4.905*float(age)**2))
            # Falling water speeds up and thins, then tears.
            thin = 1/(1+1.9*float(age)/.4)
            torn = 1+(.30*np.sin(born*61+self.turn*2)+.22*np.sin(born*97-self.turn*3))*min(1., float(age)/.15)
            across = self.width*amount**.5*(1-.45*float(age)/self.ages[-1])*np.cos(self.turn)*torn
            along = .030*amount*thin*np.sin(self.turn)*torn
            grid[i] = np.stack((middle.x+along, middle.y+across+.012*np.sin(born*43)*float(age)/.4, np.full(25, middle.z)), -1)
        reshape(self.object, grid.reshape(-1, 3))


class Bubbles:
    """Air bubbles that rise from source(birth, dice) points and end at the surface."""

    def __init__(self, source: Callable[[Array, Array], Array], count: int, level: float, *, life: float = 1.6, seed: int = 1) -> None:
        self.source, self.count, self.level, self.life = source, count, level, life
        rng = np.random.default_rng(seed)
        self.dice = rng.random((count, 6))
        self.shape = ball((0, 0, 0), (1, 1, 1), sides=12, rings=8)
        faces = [tuple(i+k*len(self.shape.points) for i in f) for k in range(count) for f in self.shape.faces]
        self.object = build("Air bubbles", Shape(np.zeros((count*len(self.shape.points), 3)), faces, np.zeros((count*len(self.shape.points), 2))),
                            [clear_water("Air in water", air=True)], rest=False)

    def pose(self, seconds: float) -> None:
        phase = self.dice[:, 0]*self.life
        age = (seconds+phase) % self.life
        # Keep each bubble in its slot while the shutter is open.
        start = self.source(seconds-age, self.dice)
        size = .0014+.0062*self.dice[:, 1]**4
        rise = .12+.16*smooth(.0014, .005, size)
        sway = .012*np.sin(age[:, None]*(9+5*self.dice[:, 2:3])+self.dice[:, 3:5]*6.3)
        at = start+np.concatenate((sway, (rise*age)[:, None]), 1)
        shown = size*smooth(0, .12, age)*smooth(self.life, self.life-.12, age)*(at[:, 2] < self.level-.01)
        points = at[:, None]+self.shape.points[None]*np.stack((shown, shown, shown*.72), 1)[:, None]
        reshape(self.object, points.reshape(-1, 3))


def spill(frame: Matrix, fill: float) -> float:
    """How far the water stands above the lowest point of the rim, in metres. Positive water runs out."""
    up = frame.to_3x3().inverted() @ Vector((0, 0, 1))
    side = max(1e-6, (up.x**2+up.y**2)**.5)
    return fill-BUCKET[2]+BUCKET[1]*side/max(.12, up.z)
