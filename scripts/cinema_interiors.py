"""Rooms, joinery, furniture, tableware, paper and food for the film sets.

Units are metres and watts. Every piece stands on z = 0 and faces -Y. Builders return an empty that carries
the piece, or a small record that also names the moving parts. Materials are cached by name, so call them freely.

  surfaces   veneer("mahogany"), plaster(rgb), wallpaper(ground, figure), cloth("velvet", rgb), leather(rgb),
             marble("green"), brass(), steel(), porcelain(), glass(), liquid("tea"), paper(), lacquer(rgb)
  building   Build() gathers boxes, mouldings, panels, lathes and tubes with metre UVs into one mesh
  corridor   corridor(8., doors=((2.1, "18"),)) -> Corridor(root, doors, lamps, pictures)
  doors      door("18") -> Door; door.swing(angle), door.press(0..1)
  light      sconce(), ceiling_lamp(), desk_lamp(), window(), daylight(at, target, size)
  floors     checker_floor(x0, x1, y0, y1), parquet_floor(...), runner(length, width), doormat("text")
  lobby      reception_desk(width), key_rack(rows, columns), desk_bell()
  tables     table_top(radius), tablecloth(radius, drop), teak_armchair(), dining_chair(), place_setting(at)
  glassware  tumbler(fill), wine_glass(fill), flute(fill), carafe(fill)
  paper      sheet(kind), paper_stack(n), folder(rgb), book_row(width), lettering(text, size)
  cloth      curtain(width, height), Flag(width, height, painter); flag.wave(seconds)
  trophies   crown(), trophy_cup()
  scans      prop("GreenChair_01"), prop("tea_set_01", "teapot"); PROPS lists what is available
"""

import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import cache
from itertools import pairwise
from math import atan2, ceil, cos, exp, floor, hypot, pi, radians, sin, tau
from pathlib import Path
from random import Random
from typing import Any

import bpy
import numpy as np
from mathutils import Matrix, Vector

ASSETS = Path(__file__).resolve().parent.parent / "art/film-assets/summit"
RGB = tuple[float, float, float]
Point = Sequence[float]
# A 2700 K filament and a 6500 K overcast window, as linear light colours.
WARM: RGB = (1., .62, .33)
COOL: RGB = (.86, .93, 1.)

# Scan name: tile width in metres, and whether the grain runs along the picture's width.
_TILE: dict[str, tuple[float, bool]] = {
    "wood_table_001": (1.5, False), "rosewood_veneer1": (2.43, False), "oak_veneer_01": (1.83, False),
    "teak_veneer": (1., True), "walnut_veneer_02": (1., True), "wood_table_worn": (.55, True),
    "herringbone_parquet": (3.4, False), "painted_plaster_wall": (2., False), "velour_velvet": (.28, False),
    "rough_linen": (.27, False), "dirty_carpet": (.6, False), "brown_leather": (.4, False),
    "quatrefoil_jacquard_fabric": (.28, False), "rock_boulder_dry": (1.8, False),
    "worn_rock_natural_01": (2., False),
    "Marble006": (1.6, False), "Marble009": (1.6, False), "Marble014": (1.6, False),
}


def _seed(*parts: object) -> Random:
    """A generator that depends on the arguments only, so every machine builds the same set."""
    return Random(int.from_bytes(hashlib.sha256(repr(parts).encode()).digest()[:8], "big"))


# Surfaces -----------------------------------------------------------------------------------------------------


class Shader:
    """A material under construction: `add` makes a node, sockets are addressed by name or index."""

    def __init__(self, name: str) -> None:
        self.mat: Any = bpy.data.materials.new(name)
        if not self.mat.node_tree:
            self.mat.use_nodes = True
        self.tree: Any = self.mat.node_tree
        self.bsdf: Any = next(n for n in self.tree.nodes if n.type == "BSDF_PRINCIPLED")

    def add(self, kind: str, *, out: int | str = 0, use: dict[str, Any] | None = None, **inputs: Any) -> Any:
        node = self.tree.nodes.new(f"ShaderNode{kind}")
        for key, value in (use or {}).items():
            setattr(node, key, value)
        for key, value in inputs.items():
            self.set(node, int(key[1:]) if key[0] == "i" and key[1:].isdigit() else key.replace("_", " "), value)
        return node.outputs[out]

    def set(self, node: Any, key: int | str, value: Any) -> None:
        target = node.inputs[key]
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, target)
        else:
            if isinstance(value, tuple) and len(value) == 3 and target.type == "RGBA":
                value = (*value, 1.)
            target.default_value = value

    def shade(self, **inputs: Any) -> Any:
        for key, value in inputs.items():
            self.set(self.bsdf, key.replace("_", " "), value)
        return self.mat

    def mix(self, factor: Any, a: Any, b: Any, blend: str = "MIX") -> Any:
        node = self.tree.nodes.new("ShaderNodeMix")
        node.data_type, node.blend_type = "RGBA", blend
        self.set(node, 0, factor)
        self.set(node, 6, a)
        self.set(node, 7, b)
        return node.outputs[2]

    def math(self, op: str, a: Any, b: Any = 0., clamp: bool = False) -> Any:
        return self.add("Math", use={"operation": op, "use_clamp": clamp}, i0=a, i1=b)

    def span(self, value: Any, low: float, high: float, to_low: float = 0., to_high: float = 1.) -> Any:
        return self.add("MapRange", use={"interpolation_type": "SMOOTHSTEP"}, Value=value, From_Min=low,
                        From_Max=high, To_Min=to_low, To_Max=to_high)

    def noise(self, scale: float, detail: float = 4., vector: Any = None, rough: float = .55) -> Any:
        if vector is None:
            vector = self.add("TexCoord", out="Object")
        return self.add("TexNoise", Vector=vector, Scale=scale, Detail=detail, Roughness=rough)

    def picture(self, image: Any, vector: Any, data: bool = False) -> Any:
        if data:
            image.colorspace_settings.name = "Non-Color"
        return self.add("TexImage", use={"image": image}, Vector=vector)


def _image(name: str) -> Any:
    path = ASSETS / "textures" / f"{name}.jpg"
    return bpy.data.images.load(str(path), check_existing=True) if path.exists() else None


def _cached(name: str) -> Any:
    return bpy.data.materials.get(name)


def scanned(texture: str, name: str = "", *, tint: RGB = (1., 1., 1.), dye: RGB | None = None,
            rough: tuple[float, float] = (0., 1.), relief: float = 1., coat: float = 0., sheen: float = 0.,
            worn: Point | None = None, dust: float = 0., scale: float = 1., contrast: float = 1.) -> Any:
    """A photographed surface on metre UVs.

    `tint` multiplies the scan. `dye` keeps only its light and dark, weakened by `contrast`, and recolours it. `rough`
    remaps the scanned roughness, `worn` shows through on bevels, `dust` settles on upward faces.
    """
    key = name or f"{texture} {tint} {dye} {rough} {relief} {coat} {sheen} {worn} {dust} {scale} {contrast}"
    if found := _cached(key):
        return found
    s = Shader(key)
    tile, along = _TILE[texture]
    uv = s.add("UVMap", out="UV", use={"uv_map": "UVMap"})
    place = s.add("Mapping", Vector=uv, Scale=(1 / (tile * scale),) * 3, Rotation=(0., 0., pi / 2 if along else 0.))
    color = s.picture(_image(f"{texture}_color"), place)
    if dye:
        grey = s.add("RGBToBW", Color=color)
        average = float(np.mean(_pixels(_image(f"{texture}_color"))[::4, ::4, :3].astype(np.float64) ** 2.2))
        color = s.mix(1., s.add("CombineColor", Red=(v := s.math("ADD", s.math("MULTIPLY", grey, contrast / average), 1 - contrast)), Green=v, Blue=v),
                      dye, "MULTIPLY")
    elif tint != (1., 1., 1.):
        color = s.mix(1., color, tint, "MULTIPLY")
    grain = s.noise(2.3, 5.)
    if image := _image(f"{texture}_rough"):
        level = s.span(s.picture(image, place, data=True), 0., 1., *rough)
    else:
        level = s.math("ADD", rough[0], s.math("MULTIPLY", grain, rough[1] - rough[0]))
    # Handling and cleaning leave broad patches of different gloss.
    level = s.math("ADD", level, s.span(grain, .35, .7, -.035, .06), clamp=True)
    if worn:
        edge = s.math("MULTIPLY", s.add("Attribute", out="Fac", use={"attribute_name": "edge"}),
                      s.span(s.noise(11., 9., rough=.72), .53, .70, 0., .8))
        color = s.mix(edge, color, worn)
        level = s.math("ADD", level, s.math("MULTIPLY", edge, .16), clamp=True)
    if dust:
        up = s.add("SeparateXYZ", out="Z", Vector=s.add("NewGeometry", out="Normal"))
        fall = s.math("MULTIPLY", s.span(up, .6, 1.), s.math("MULTIPLY", s.span(s.noise(9., 7.), .3, .75), dust))
        color = s.mix(fall, color, (.40, .37, .33))
        level = s.math("ADD", level, s.math("MULTIPLY", fall, .5), clamp=True)
    if image := _image(f"{texture}_normal"):
        s.shade(Normal=s.add("NormalMap", Strength=relief, Color=s.picture(image, place, data=True)))
    return s.shade(Base_Color=color, Roughness=level, Coat_Weight=coat, Coat_Roughness=.09, Sheen_Weight=sheen,
                   Sheen_Roughness=.45)


def _pixels(image: Any) -> np.ndarray:
    data = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(data)
    return data.reshape(image.size[1], image.size[0], image.channels)


def veneer(kind: str = "mahogany", *, gloss: float = .5, dust: float = 0.) -> Any:
    """French-polished or oiled timber: mahogany, rosewood, oak, teak, walnut or oldwood."""
    texture, tint, pale = {
        "mahogany": ("wood_table_001", (2.3, 1.85, 1.6), (.34, .15, .065)),
        "rosewood": ("rosewood_veneer1", (.80, .74, .70), (.36, .17, .07)),
        "oak": ("oak_veneer_01", (.95, .92, .86), (.55, .38, .20)),
        "teak": ("teak_veneer", (.82, .74, .66), (.62, .47, .30)),
        "walnut": ("walnut_veneer_02", (.52, .45, .40), (.38, .24, .13)),
        "oldwood": ("wood_table_worn", (1., 1., 1.), (.34, .21, .11)),
    }[kind]
    low = .52 - .38 * gloss
    return scanned(texture, f"Timber {kind} {gloss} {dust}", tint=tint, rough=(low, low + .30), relief=.55,
                   coat=.35 * gloss, worn=pale, dust=dust)


def plaster(color: RGB = (.76, .72, .64), *, rough: float = .82) -> Any:
    """Rolled emulsion over trowelled plaster, with hand marks and faint patching."""
    return scanned("painted_plaster_wall", f"Plaster {color} {rough}", dye=color, rough=(rough - .5, rough),
                   relief=.35, contrast=.35)


def cloth(kind: str = "linen", color: RGB = (.80, .76, .68), *, sheen: float | None = None) -> Any:
    """Woven upholstery: linen, velvet, jacquard or carpet."""
    texture, relief, glow = {"linen": ("rough_linen", .8, .15), "velvet": ("velour_velvet", .6, .9),
                             "jacquard": ("quatrefoil_jacquard_fabric", .8, .3),
                             "carpet": ("dirty_carpet", 1., .25)}[kind]
    return scanned(texture, f"Cloth {kind} {color} {sheen}", dye=color, rough=(.35, 1.), relief=relief,
                   sheen=glow if sheen is None else sheen)


def leather(color: RGB = (.16, .052, .024)) -> Any:
    return scanned("brown_leather", f"Leather {color}", dye=color, rough=(.12, .72), relief=.9, coat=.12,
                   worn=tuple(min(1., 2.1 * c + .03) for c in color))


def marble(kind: str = "cream", *, polish: float = .8) -> Any:
    """Polished stone: cream, green or black. Foot traffic dulls it in patches."""
    texture = {"cream": "Marble014", "green": "Marble009", "black": "Marble006"}[kind]
    name = f"Marble {kind} {polish}"
    if found := _cached(name):
        return found
    mat = scanned(texture, name, tint=(1.6, 1.9, 1.7) if kind == "green" else (.92, .90, .86), rough=(0., .5),
                  worn=(.50, .48, .43))
    s = Shader.__new__(Shader)
    s.mat, s.tree = mat, mat.node_tree
    s.bsdf = next(n for n in s.tree.nodes if n.type == "BSDF_PRINCIPLED")
    traffic = s.span(s.noise(1.1, 6.), .36, .66, .10 + .30 * (1 - polish), .26 + .36 * (1 - polish))
    scuffs = s.span(s.noise(31., 3.), .52, .74, 0., .10)
    return s.shade(Roughness=s.math("ADD", traffic, scuffs), Specular_IOR_Level=.55)


def _metal(name: str, color: RGB, rough: float, tarnish: RGB, amount: float) -> Any:
    if found := _cached(name):
        return found
    s = Shader(name)
    patches = s.span(s.noise(17., 7., rough=.68), .44, .72, 0., amount)
    uv = s.add("TexCoord", out="Object")
    fingers = s.picture(_image("Fingerprints002_rough"), s.add("Mapping", Vector=uv, Scale=(6., 6., 6.)), data=True)
    level = s.math("ADD", s.math("ADD", rough, s.math("MULTIPLY", patches, .30)),
                   s.math("MULTIPLY", fingers, .22), clamp=True)
    fine = s.add("Bump", Strength=.035, Distance=.0004, Height=s.noise(420., 3.))
    return s.shade(Base_Color=s.mix(patches, color, tarnish), Metallic=1., Roughness=level, Normal=fine)


def brass(*, age: float = .55) -> Any:
    return _metal(f"Brass {age}", (.78, .52, .20), .17 + .12 * age, (.23, .135, .055), age)


def gold() -> Any:
    return _metal("Gilding", (.95, .62, .22), .14, (.55, .30, .09), .45)


def steel(*, age: float = .3) -> Any:
    return _metal(f"Steel {age}", (.60, .59, .57), .20 + .15 * age, (.20, .19, .18), age)


def silver() -> Any:
    return _metal("Silver plate", (.88, .85, .80), .13, (.30, .26, .20), .35)


def lacquer(color: RGB, *, rough: float = .3, name: str = "") -> Any:
    """Sprayed or brushed paint with orange peel, chips on the bevels and a little dust."""
    key = name or f"Lacquer {color} {rough}"
    if found := _cached(key):
        return found
    s = Shader(key)
    drift = s.noise(3.1, 6.)
    base = s.mix(s.span(drift, .3, .75), color, tuple(.80 * c for c in color))
    edge = s.math("MULTIPLY", s.add("Attribute", out="Fac", use={"attribute_name": "edge"}),
                  s.span(s.noise(46., 6.), .54, .66))
    base = s.mix(edge, base, tuple(min(1., .45 * c + .22) for c in color))
    peel = s.add("Bump", Strength=.05, Distance=.0006, Height=s.noise(170., 2.))
    return s.shade(Base_Color=base, Roughness=s.span(drift, .25, .8, rough, min(1., rough + .17)), Normal=peel,
                   Coat_Weight=.25 if rough < .4 else 0., Coat_Roughness=.12)


def porcelain(color: RGB = (.82, .80, .75)) -> Any:
    name = f"Porcelain {color}"
    if found := _cached(name):
        return found
    s = Shader(name)
    glaze = s.span(s.noise(24., 4.), .3, .8, .07, .15)
    return s.shade(Base_Color=color, Roughness=glaze, Subsurface_Weight=.12, Subsurface_Radius=(.004, .003, .002),
                   Coat_Weight=.4, Coat_Roughness=.05)


def glass(tint: RGB = (.985, .995, .99), *, frosted: float = 0.) -> Any:
    name = f"Glass {tint} {frosted}"
    if found := _cached(name):
        return found
    s = Shader(name)
    prints = s.picture(_image("Fingerprints002_rough"),
                       s.add("Mapping", Vector=s.add("TexCoord", out="Object"), Scale=(7., 7., 7.)), data=True)
    level = s.math("ADD", frosted, s.span(prints, .24, .62, .005, .055 + .1 * frosted))
    s.shade(Base_Color=tint, Transmission_Weight=1., IOR=1.5, Roughness=level)
    # Light passes straight through for shadow rays. Refractive caustics cannot converge in the sample budget.
    clear = s.add("BsdfTransparent", Color=tuple(c * .93 for c in tint))
    shadow = s.add("LightPath", out="Is Shadow Ray")
    blend = s.tree.nodes.new("ShaderNodeMixShader")
    output = next(n for n in s.tree.nodes if n.type == "OUTPUT_MATERIAL")
    s.set(blend, 0, shadow)
    s.set(blend, 1, s.bsdf.outputs[0])
    s.set(blend, 2, clear)
    s.set(output, "Surface", blend.outputs[0])
    return s.mat


def pane(tint: RGB = (.97, .985, .98)) -> Any:
    """Window glass as a single sheet: a mirror layer over a clear one, without refraction."""
    name = f"Pane {tint}"
    if found := _cached(name):
        return found
    s = Shader(name)
    output = next(n for n in s.tree.nodes if n.type == "OUTPUT_MATERIAL")
    smears = s.span(s.noise(3.7, 8., rough=.7), .42, .78, .006, .07)
    mirror = s.add("BsdfAnisotropic", Color=(1., 1., 1.), Roughness=smears)
    blend = s.tree.nodes.new("ShaderNodeMixShader")
    s.set(blend, 0, s.math("MULTIPLY", s.add("Fresnel", IOR=1.52), 1.6, clamp=True))
    s.set(blend, 1, s.add("BsdfTransparent", Color=tint))
    s.set(blend, 2, mirror)
    s.set(output, "Surface", blend.outputs[0])
    return s.mat


def liquid(kind: str = "tea") -> Any:
    color = {"tea": (.62, .23, .045), "whisky": (.72, .32, .06), "red": (.23, .008, .018), "white": (.93, .82, .47),
             "juice": (.93, .42, .03), "water": (.96, .99, .99), "coffee": (.055, .021, .008)}[kind]
    name = f"Liquid {kind}"
    if found := _cached(name):
        return found
    s = Shader(name)
    if kind in {"juice", "coffee"}:
        return s.shade(Base_Color=color, Roughness=.06, Subsurface_Weight=.5, Subsurface_Radius=(.01, .004, .002))
    s.shade(Base_Color=color, Transmission_Weight=1., IOR=1.34, Roughness=.01)
    return s.mat


def opal(power: float = 0., color: RGB = WARM) -> Any:
    """Blown opal glass. `power` is its emission in W/m2 when a lamp burns inside."""
    name = f"Opal glass {power} {color}"
    if found := _cached(name):
        return found
    s = Shader(name)
    facing = s.add("LayerWeight", out="Facing", Blend=.35)
    glow = s.math("MULTIPLY", s.span(facing, 0., 1., 1., .55), power)
    return s.shade(Base_Color=(.88, .85, .78), Roughness=.13, Subsurface_Weight=.3, Subsurface_Radius=(.02, .015, .01),
                   Coat_Weight=.5, Emission_Color=color, Emission_Strength=glow)


def paper(color: RGB = (.80, .775, .71), *, image: Any = None) -> Any:
    """Uncoated stock with fibres. With `image` it is printed once over the UV square."""
    name = f"Paper {color} {image.name if image else ''}"
    if found := _cached(name):
        return found
    s = Shader(name)
    base = s.mix(s.span(s.noise(60., 6.), .3, .75), color, tuple(c * .955 for c in color))
    if image:
        print_ = s.picture(image, s.add("UVMap", out="UV", use={"uv_map": "UVMap"}))
        base = s.mix(1., base, print_, "MULTIPLY")
    fibre = s.add("Bump", Strength=.12, Distance=.0003, Height=s.noise(900., 4.))
    return s.shade(Base_Color=base, Roughness=.74, Specular_IOR_Level=.3, Normal=fibre, Subsurface_Weight=.08,
                   Subsurface_Radius=(.002, .002, .002))


def wallpaper(ground: RGB = (.30, .335, .235), figure: RGB = (.385, .41, .295), *, repeat: float = .53) -> Any:
    """A half-drop damask of our own drawing: satin figure on a matt ground, with seams between drops."""
    name = f"Damask {ground} {figure} {repeat}"
    if found := _cached(name):
        return found
    s = Shader(name)
    uv = s.add("UVMap", out="UV", use={"uv_map": "UVMap"})
    motif = s.picture(_damask(), s.add("Mapping", Vector=uv, Scale=(1 / repeat, 1 / (repeat * 1.25), 1.)), data=True)
    # Age: the paper has yellowed unevenly and is rubbed at shoulder height.
    age = s.span(s.noise(.9, 7.), .32, .74)
    weave = s.noise(240., 3.)
    face = s.mix(motif, s.mix(age, ground, tuple(c * .87 for c in ground)), s.mix(age, figure, (figure[0] * .95,
                 figure[1] * .90, figure[2] * .80)))
    u = s.add("SeparateXYZ", out="X", Vector=uv)
    seam = s.math("LESS_THAN", s.math("PINGPONG", u, repeat / 2), .0006)
    relief = s.math("ADD", s.math("MULTIPLY", motif, .6), s.math("MULTIPLY", weave, .5))
    relief = s.math("SUBTRACT", relief, s.math("MULTIPLY", seam, 1.4))
    return s.shade(Base_Color=s.mix(s.math("MULTIPLY", seam, .45), face, tuple(c * .4 for c in ground)),
                   Roughness=s.math("SUBTRACT", s.span(age, 0., 1., .72, .82), s.math("MULTIPLY", motif, .27)),
                   Normal=s.add("Bump", Strength=.35, Distance=.0005, Height=relief))


@cache
def _damask_field(size: int = 768) -> np.ndarray:
    v, u = np.mgrid[0:size, 0:size] / size
    field_ = np.zeros((size, size))

    def leaf(cx: float, cy: float, angle: float, length: float, width: float) -> None:
        # A leaf bulges past its middle and tapers to a point; coordinates wrap around the repeat.
        dx, dy = (u - cx + .5) % 1 - .5, ((v - cy + .5) % 1 - .5) * 1.25
        a, b = dx * sin(angle) + dy * cos(angle), dx * cos(angle) - dy * sin(angle)
        t = np.clip(a / length, 0, 1)
        half = width * np.sin(pi * t ** .8) ** .9
        inside = np.clip((half - np.abs(b)) / .004, 0, 1) * ((a > 0) & (a < length))
        vein = np.clip((np.abs(b) - .0025) / .003, 0, 1)
        np.maximum(field_, inside * vein, out=field_)

    def ring(cx: float, cy: float, radius: float, width: float) -> None:
        dx, dy = (u - cx + .5) % 1 - .5, ((v - cy + .5) % 1 - .5) * 1.25
        np.maximum(field_, np.clip((width - np.abs(np.hypot(dx, dy) - radius)) / .004, 0, 1), out=field_)

    for cx, cy in ((.25, .25), (.75, .75)):
        for k in range(8):
            leaf(cx, cy, pi / 4 * k + pi / 8, .080, .021)
        ring(cx, cy, .019, .007)
        for k in range(-4, 5):
            leaf(cx, cy + .066, .33 * k, .255 - .031 * abs(k), .0205 - .0015 * abs(k))
            leaf(cx, cy - .066, pi + .33 * k, .205 - .025 * abs(k), .0175 - .001 * abs(k))
        for side in (-1, 1):
            leaf(cx + side * .074, cy, side * pi / 2, .105, .015)
            leaf(cx + side * .066, cy + .024, side * 1.08, .100, .013)
            leaf(cx + side * .066, cy - .024, side * 2.06, .100, .013)
    # Ogee stems with paired leaves close around each flower and meet between them.
    for middle in (.25, .75):
        for side in (-1, 1):
            x = middle + side * (.128 + .115 * np.cos(tau * (v - middle)))
            gap = np.abs((u - x + .5) % 1 - .5)
            np.maximum(field_, np.clip((.0052 - gap) / .004, 0, 1), out=field_)
            for k in range(16):
                h = (k + .5) / 16
                bend = -side * .115 * tau * sin(tau * (h - middle))
                for way in (-1, 1):
                    leaf(middle + side * (.128 + .115 * cos(tau * (h - middle))), h, atan2(bend, 1.25) + way * .70, .058, .0115)
    return field_


def _damask() -> Any:
    found = bpy.data.images.get("Damask drawing")
    if found:
        return found
    field_ = _damask_field()
    return raster("Damask drawing", np.repeat(field_[..., None], 3, axis=2))


def raster(name: str, rgb: np.ndarray, *, data: bool = True) -> Any:
    """Turn an array with its first row at the bottom into a Blender image."""
    height, width = rgb.shape[:2]
    image: Any = bpy.data.images.new(name, width, height, alpha=False, is_data=data)
    rgba = np.ones((height, width, 4), np.float32)
    rgba[..., :3] = rgb
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    return image


# Geometry -----------------------------------------------------------------------------------------------------


def empty(name: str, at: Point = (0, 0, 0), parent: Any = None, turn: float = 0.) -> Any:
    obj: Any = bpy.data.objects.new(name, None)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler.z, obj.parent = at, turn, parent
    return obj


def _runs(profile: Sequence[Point], sharp: float = .55, closed: bool = False) -> list[list[Point]]:
    """Split a polyline where it turns by more than `sharp` radians, so creases stay crisp."""
    points = [tuple(p) for p in profile]
    runs, run = [], [points[0]]
    for i in range(1, len(points)):
        run.append(points[i])
        if i + 1 < len(points):
            a = atan2(points[i][1] - points[i - 1][1], points[i][0] - points[i - 1][0])
            b = atan2(points[i + 1][1] - points[i][1], points[i + 1][0] - points[i][0])
            if abs((b - a + pi) % tau - pi) > sharp:
                runs.append(run)
                run = [points[i]]
    runs.append(run)
    return runs


class Build:
    """Gathers parts with metre UVs and an `edge` mask into one mesh. Set `frame` to place what follows."""

    def __init__(self) -> None:
        self.verts: list[Point] = []
        self.normals: list[Point] = []
        self.edge: list[float] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[tuple[float, float]] = []
        self.slots: list[int] = []
        self.mats: list[Any] = []
        self.frame = Matrix()

    def _slot(self, mat: Any) -> int:
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _emit(self, points: Sequence[Point], faces: Sequence[tuple[int, ...]], uvs: Sequence[Point], mat: Any,
              normals: Sequence[Point] | None = None, edge: Sequence[float] | None = None,
              place: Matrix | None = None) -> None:
        """Add vertices with one UV each. A zero normal is computed from the faces."""
        base, matrix = len(self.verts), self.frame @ (place or Matrix())
        turn = matrix.to_3x3()
        self.verts += [(matrix @ Vector(p))[:] for p in points]
        self.normals += [(turn @ Vector(n)).normalized()[:] for n in normals] if normals else [(0, 0, 0)] * len(points)
        self.edge += edge or [0.] * len(points)
        slot = self._slot(mat)
        flip = turn.determinant() < 0
        for face in faces:
            face = tuple(reversed(face)) if flip else face
            self.faces.append(tuple(base + i for i in face))
            self.uvs += [(uvs[i][0], uvs[i][1]) for i in face]
            self.slots.append(slot)

    def box(self, at: Point, size: Point, mat: Any, *, bevel: float = .003, turn: Matrix | None = None,
            grain: int | None = None) -> None:
        """A block centred on `at`. The grain follows the longest side unless an axis is given."""
        half = [s / 2 for s in size]
        b = min(bevel, .45 * min(size))
        along = max(range(3), key=lambda k: size[k]) if grain is None else grain
        shift = _seed(tuple(round(v, 4) for v in (*at, *size)), len(self.verts))
        du, dv = shift.uniform(0, 3), shift.uniform(0, 3)
        points, normals, uvs, index = [], [], [], {}
        for axis in range(3):
            others = [k for k in range(3) if k != axis]
            v_axis = along if along != axis else others[1]
            u_axis = next(k for k in others if k != v_axis)
            for sign in (-1, 1):
                for i in (-1, 1):
                    for j in (-1, 1):
                        p = [0., 0., 0.]
                        p[axis] = sign * half[axis]
                        p[others[0]], p[others[1]] = i * (half[others[0]] - b), j * (half[others[1]] - b)
                        n = [0., 0., 0.]
                        n[axis] = sign
                        index[axis, sign, i, j] = len(points)
                        points.append(p)
                        normals.append(n)
                        uvs.append((p[u_axis] + du + .37 * axis, p[v_axis] + dv + .21 * sign))
        faces = [tuple(index[a, s, *c] for c in ((-1, -1), (1, -1), (1, 1), (-1, 1))) for a in range(3) for s in (-1, 1)]
        if b > 0:
            for a in range(3):
                p, r = [k for k in range(3) if k != a]
                for sp in (-1, 1):
                    for sr in (-1, 1):
                        def pick(axis: int, sign: int, end: int, a: int = a, p: int = p, sp: int = sp, sr: int = sr) -> int:
                            other = sr if axis == p else sp
                            low = min(k for k in range(3) if k != axis)
                            return index[(axis, sign, end, other) if low == a else (axis, sign, other, end)]
                        faces.append((pick(p, sp, -1), pick(p, sp, 1), pick(r, sr, 1), pick(r, sr, -1)))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        faces.append((index[0, sx, sy, sz], index[1, sy, sx, sz], index[2, sz, sx, sy]))
        oriented = []
        for f in faces:
            a, c, d = (Vector(points[f[k]]) for k in (0, 1, 2))
            middle = sum((Vector(points[k]) for k in f), Vector())
            oriented.append(f if (c - a).cross(d - a).dot(middle) > 0 else tuple(reversed(f)))
        place = Matrix.Translation(at) @ (turn.to_4x4() if turn else Matrix())
        self._emit(points, oriented, uvs, mat, normals, None, place)
        if b > 0:
            # Chamfers get their own vertices so wear can reach them without bleeding over the flat faces.
            first = len(self.faces) - 20
            for k in range(first, len(self.faces)):
                face = self.faces[k]
                self.faces[k] = tuple(range(len(self.verts), len(self.verts) + len(face)))
                self.verts += [self.verts[i] for i in face]
                self.normals += [self.normals[i] for i in face]
                self.edge += [1.] * len(face)

    def sweep(self, path: Sequence[Point], profile: Sequence[Point], mat: Any, *, out: Point = (0, 0, 1),
              closed: bool = False, sharp: float = .55, edge: float = 0.) -> None:
        """Run a moulding along a flat path with mitred corners.

        `profile` holds (across, height) pairs: across lies in the path's plane to the left of its direction,
        height points along `out`.
        """
        up = Vector(out).normalized()
        pts = [Vector(p) for p in path]
        count = len(pts)
        sides = []
        for i, p in enumerate(pts):
            before = (p - pts[i - 1]).normalized() if i or closed else None
            after = (pts[(i + 1) % count] - p).normalized() if i + 1 < count or closed else None
            first, second = before or after, after or before
            assert first is not None and second is not None
            side = up.cross(first) + up.cross(second)
            side.normalize()
            sides.append(side / max(.25, side.dot(up.cross(first))))
        ring = [*range(count), 0] if closed else list(range(count))
        lengths = [0.]
        for a, b in pairwise(ring):
            lengths.append(lengths[-1] + (pts[b] - pts[a]).length)
        across = 0.
        for run in _runs(profile, sharp):
            points, uvs = [], []
            steps = [0.]
            for a, b in pairwise(run):
                steps.append(steps[-1] + hypot(b[0] - a[0], b[1] - a[1]))
            # Corners get their own pair of rings, so shading breaks at each mitre.
            faces = []
            for k, (a, b) in enumerate(pairwise(ring)):
                for i, end in ((a, k), (b, k + 1)):
                    for (x, z), step in zip(run, steps, strict=True):
                        points.append((pts[i] + sides[i] * x + up * z)[:])
                        uvs.append((across + step, lengths[end]))
                n = len(run)
                base = 2 * n * k
                faces += [(base + j, base + j + 1, base + n + j + 1, base + n + j) for j in range(n - 1)]
            across += steps[-1]
            self._emit(points, faces, uvs, mat, edge=[edge] * len(points))

    def lathe(self, at: Point, profile: Sequence[Point], mat: Any, *, segments: int = 48, sharp: float = .55,
              turn: Matrix | None = None, flute: Callable[[float, float], float] | None = None) -> None:
        """Turn (radius, height) pairs around z. List the outside from bottom to top."""
        place = Matrix.Translation(at) @ (turn.to_4x4() if turn else Matrix())
        v = 0.
        for run in _runs(profile, sharp):
            points, uvs, faces = [], [], []
            width = max(max(p[0] for p in run), .001) * tau
            for j, (r, z) in enumerate(run):
                if j:
                    v += hypot(r - run[j - 1][0], z - run[j - 1][1])
                for i in range(segments + 1):
                    a = tau * i / segments
                    q = r * (flute(a, z) if flute else 1.)
                    points.append((q * cos(a), q * sin(a), z))
                    uvs.append((width * i / segments, v))
            n = segments + 1
            for j in range(len(run) - 1):
                faces += [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for i in range(segments)]
            self._emit(points, faces, uvs, mat, place=place)

    def tube(self, path: Sequence[Point], radius: float | Sequence[float], mat: Any, *, sides: int = 14,
             cap: bool = True) -> None:
        pts = [Vector(p) for p in path]
        radii = [radius] * len(pts) if isinstance(radius, (int, float)) else list(radius)
        heading = (pts[1] - pts[0]).normalized()
        across = heading.orthogonal().normalized()
        points, uvs, faces, length = [], [], [], 0.
        for j, p in enumerate(pts):
            now = (pts[min(j + 1, len(pts) - 1)] - pts[max(j - 1, 0)]).normalized()
            across.rotate(heading.rotation_difference(now))
            heading, other = now, now.cross(across)
            length += (p - pts[j - 1]).length if j else 0.
            for i in range(sides + 1):
                a = tau * i / sides
                points.append((p + (across * cos(a) + other * sin(a)) * radii[j])[:])
                uvs.append((radii[j] * a, length))
        n = sides + 1
        for j in range(len(pts) - 1):
            faces += [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for i in range(sides)]
        if cap:
            faces += [tuple(reversed(range(sides))), tuple(len(points) - n + i for i in range(sides))]
        self._emit(points, faces, uvs, mat)

    def panel(self, at: Point, width: float, height: float, rings: Sequence[Point], mat: Any, *,
              turn: Matrix | None = None) -> None:
        """Nested rectangles in the XZ plane facing -Y: each ring is (inset, depth), depth positive to the back."""
        du = _seed(tuple(round(v, 4) for v in at), width).uniform(0, 4)
        points, uvs, faces, edge = [], [], [], []

        def corners(inset: float, depth: float) -> list[Point]:
            x, z = width / 2 - inset, height / 2 - inset
            return [(-x, depth, -z), (x, depth, -z), (x, depth, z), (-x, depth, z)]

        for (a, da), (b, db) in pairwise(rings):
            outer, inner = corners(a, da), corners(b, db)
            for k in range(4):
                m = (k + 1) % 4
                base = len(points)
                points += [outer[k], outer[m], inner[m], inner[k]]
                uvs += [(p[0] + du, p[2]) if k % 2 else (p[2] + du, p[0]) for p in points[base:]]
                faces.append((base, base + 1, base + 2, base + 3))
                edge += [1. if hypot(a - b, da - db) < .0045 else 0.] * 4
        base = len(points)
        points += corners(*rings[-1])
        uvs += [(p[0] + du + 1.7, p[2]) for p in points[base:]]
        faces.append((base, base + 1, base + 2, base + 3))
        edge += [0.] * 4
        self._emit(points, faces, uvs, mat, edge=edge, place=Matrix.Translation(at) @ (turn.to_4x4() if turn else Matrix()))

    def grid(self, points: Sequence[Point], columns: int, mat: Any, uvs: Sequence[Point]) -> None:
        """A smooth sheet from rows of `columns` points."""
        rows = len(points) // columns
        faces = [(j * columns + i, j * columns + i + 1, (j + 1) * columns + i + 1, (j + 1) * columns + i)
                 for j in range(rows - 1) for i in range(columns - 1)]
        self._emit(points, faces, uvs, mat)

    def done(self, name: str, parent: Any = None, at: Point = (0, 0, 0), turn: float = 0.) -> Any:
        mesh: Any = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        for mat in self.mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.slots)
        layer = mesh.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", [c for uv in self.uvs for c in uv])
        mask = mesh.attributes.new("edge", "FLOAT", "POINT")
        mask.data.foreach_set("value", self.edge)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.faces))
        mesh.update()
        if any(any(n) for n in self.normals):
            mesh.normals_split_custom_set_from_vertices([tuple(n) for n in self.normals])
        obj: Any = bpy.data.objects.new(name, mesh)
        scene: Any = bpy.context.scene
        scene.collection.objects.link(obj)
        obj.location, obj.rotation_euler.z, obj.parent = at, turn, parent
        return obj


FACE_FONTS = ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "/usr/share/fonts/TTF/DejaVuSerif.ttf")


def lettering(text: str, size: float, mat: Any, *, parent: Any = None, at: Point = (0, 0, 0), depth: float = .0008,
              upright: bool = True, bold: bool = False, sans: bool = False, spacing: float = 1.05) -> Any:
    """Cut letters centred on `at`. `size` is the cap height; upright letters face -Y."""
    curve: Any = bpy.data.curves.new(text, "FONT")
    curve.body, curve.size = text, size / .73
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.space_character = spacing
    curve.extrude = depth / 2
    curve.bevel_depth, curve.bevel_resolution = min(depth * .2, size * .012), 1
    for path in FACE_FONTS:
        family = path.replace("Serif", "Sans") if sans else path
        family = family.replace(".ttf", "-Bold.ttf") if bold else family
        if Path(family).exists():
            curve.font = bpy.data.fonts.load(family, check_existing=True)
            break
    curve.materials.append(mat)
    obj: Any = bpy.data.objects.new(text, curve)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(obj)
    obj.location, obj.parent = at, parent
    obj.rotation_euler.x = pi / 2 if upright else 0.
    return obj


# Scanned props ------------------------------------------------------------------------------------------------


def _props() -> tuple[str, ...]:
    return tuple(sorted(p.stem for p in (ASSETS / "models").glob("*.blend")))


PROPS = _props()


def prop(name: str, part: str = "", *, at: Point = (0, 0, 0), parent: Any = None, turn: float = 0.,
         size: float = 1., hide: Sequence[str] = ()) -> Any:
    """Place a scanned prop, or only the parts whose names contain `part`, on a new empty.

    One matching part is centred on the empty. A whole set keeps its own layout.
    """
    scene: Any = bpy.context.scene
    if bpy.data.collections.get(name) is None:
        path = ASSETS / "models" / f"{name}.blend"
        with bpy.data.libraries.load(str(path), link=False) as (_, wanted):
            wanted.collections = [name]
    group: Any = bpy.data.collections[name]
    parts = [o for o in group.objects if part in o.name and not any(h in o.name for h in hide)]
    if not parts:
        raise ValueError(f"{name} has no part named {part}: {[o.name for o in group.objects]}")
    root = empty(name, at, parent, turn)
    root.scale = (size,) * 3
    for source in parts:
        copy = source.copy()
        scene.collection.objects.link(copy)
        copy.parent = root
        if part and len(parts) == 1:
            copy.location = (0, 0, 0)
    return root


# Light --------------------------------------------------------------------------------------------------------


def lamp(name: str, at: Point, watts: float, *, color: RGB = WARM, radius: float = .03, parent: Any = None) -> Any:
    data: Any = bpy.data.lights.new(name, "POINT")
    data.energy, data.color, data.shadow_soft_size = watts, color, radius
    obj: Any = bpy.data.objects.new(name, data)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(obj)
    obj.location, obj.parent = at, parent
    return obj


def daylight(at: Point, target: Point, size: tuple[float, float], watts: float, *, color: RGB = COOL,
             parent: Any = None) -> Any:
    """Skylight through an opening: a rectangle that the camera does not see."""
    data: Any = bpy.data.lights.new("Skylight", "AREA")
    data.shape, data.size, data.size_y = "RECTANGLE", *size
    data.energy, data.color = watts, color
    obj: Any = bpy.data.objects.new("Skylight", data)
    scene: Any = bpy.context.scene
    scene.collection.objects.link(obj)
    obj.location, obj.parent = at, parent
    obj.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    obj.visible_camera = obj.visible_glossy = False
    return obj


@dataclass
class Lamp:
    """A practical. `dim(level)` scales its bulb and its glowing glass together."""

    root: Any
    light: Any
    watts: float
    shade: Any = None
    glow: float = 0.

    def dim(self, level: float) -> None:
        self.light.data.energy = self.watts * level
        if self.shade:
            bsdf = next(n for n in self.shade.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            links = bsdf.inputs["Emission Strength"].links
            if links:
                links[0].from_node.inputs[1].default_value = self.glow * level


def sconce(at: Point = (0, 0, 0), *, watts: float = 9., parent: Any = None, turn: float = 0.) -> Lamp:
    """A brass wall bracket with a tulip of opal glass. Its back plate touches the wall at y = 0."""
    root = empty("Wall sconce", at, parent, turn)
    metal, build = brass(age=.45), Build()
    lay = Matrix.Rotation(pi / 2, 3, "X")
    build.lathe((0, 0, 0), [(.052, 0), (.052, .004), (.047, .009), (.040, .010), (.036, .015), (.022, .018),
                            (.013, .026), (0, .028)], metal, turn=lay, segments=40)
    arm = [(0, -.02 - .115 * sin(t * pi / 2) ** .9, -.055 * sin(t * pi) + .035 * t ** 2) for t in (i / 16 for i in range(17))]
    build.tube(arm, [.0065 - .001 * sin(pi * i / 16) for i in range(17)], metal)
    end = Vector(arm[-1])
    curl = [(0, -.05 - .022 * cos(a) * (1 - a / 9), -.058 - .022 * sin(a) * (1 - a / 9)) for a in (i * .35 for i in range(18))]
    build.tube(curl, [.0042 * (1 - i / 30) for i in range(18)], metal, sides=10)
    x, y, z = end
    build.lathe((x, y, z - .012), [(0, 0), (.010, .001), (.013, .008), (.007, .016), (.020, .021), (.031, .027),
                                   (.033, .033), (.026, .036)], metal, segments=36)
    build.done("Sconce bracket", root)
    glow = 5.5 * watts / 9
    white = opal(glow)
    bowl = Build()
    rim = [(.024, .016), (.030, .020), (.046, .038), (.058, .062), (.064, .090), (.072, .112), (.083, .126), (.084, .1285),
           (.081, .1285), (.069, .113), (.061, .091), (.055, .064), (.043, .041), (.026, .023)]
    bowl.lathe((x, y, z + .008), rim, white, segments=56, flute=lambda a, h: 1 + .035 * max(0., (h - .06) / .07) * cos(8 * a))
    shade = bowl.done("Opal tulip shade", root)
    shade.visible_shadow = False
    light = lamp("Sconce bulb", (x, y, z + .085), watts, radius=.028, parent=root)
    return Lamp(root, light, watts, white, glow)


def ceiling_lamp(at: Point = (0, 0, 2.7), *, watts: float = 26., drop: float = .16, parent: Any = None) -> Lamp:
    """A schoolhouse globe on a short brass stem, hung from `at`."""
    root = empty("Ceiling globe", at, parent)
    metal, build = brass(age=.5), Build()
    build.lathe((0, 0, 0), [(.022, -.034), (.046, -.026), (.062, -.012), (.064, -.002), (.064, 0)], metal)
    build.lathe((0, 0, -drop), [(.0075, 0), (.0075, drop - .03)], metal, segments=16)
    build.lathe((0, 0, -drop), [(.052, -.030), (.056, -.026), (.054, -.004), (.030, .008), (.012, .016), (.008, .024)], metal)
    build.done("Globe fitting", root)
    glow = 5. * watts / 26
    white, ball = opal(glow), Build()
    ball.lathe((0, 0, -drop - .155), [(.001, -.095), (.040, -.090), (.080, -.070), (.108, -.035), (.118, .005),
                                      (.110, .050), (.086, .090), (.058, .115), (.049, .125), (.049, .135)], white, segments=56)
    globe = ball.done("Opal globe", root)
    globe.visible_shadow = False
    light = lamp("Globe bulb", (0, 0, -drop - .15), watts, radius=.06, parent=root)
    return Lamp(root, light, watts, white, glow)


def desk_lamp(at: Point = (0, 0, 0), *, watts: float = 7., parent: Any = None, turn: float = 0.) -> Lamp:
    """A banker's lamp: brass stem, green cased-glass trough."""
    root = empty("Banker's lamp", at, parent, turn)
    metal, build = brass(age=.4), Build()
    build.lathe((0, 0, 0), [(.088, 0), (.090, .006), (.086, .012), (.060, .018), (.040, .026), (.018, .032), (.011, .045),
                            (.0085, .10), (.012, .108), (.0085, .116), (.0085, .30), (.013, .31), (.009, .325), (0, .334)], metal)
    build.tube([(-.115, 0, .325), (0, 0, .333), (.115, 0, .325)], .0045, metal)
    build.done("Lamp stem", root)
    case, arc = Build(), [(-.074 * cos(a), .078 * sin(a)) for a in (pi * i / 14 for i in range(15))]
    green = lacquer((.012, .105, .040), rough=.06, name="Cased green glass")
    lining = opal(4.)
    for mat, inset in ((green, 0.), (lining, .0025)):
        points, uvs = [], []
        for i in range(17):
            t = -1 + i / 8
            taper = 1 - .10 * abs(t) ** 6
            for j, (y, z) in enumerate(arc):
                points.append((.135 * t * (1 - inset * 4), (y * (1 - inset * 13)) * taper, .315 + (z - inset) * taper))
                uvs.append((t, j / 14))
        case.grid(points, 15, mat, uvs)
    case.done("Glass trough", root).visible_shadow = True
    light = lamp("Desk lamp bulb", (0, 0, .335), watts, radius=.02, parent=root)
    return Lamp(root, light, watts, lining, 4.)


# Floors -------------------------------------------------------------------------------------------------------


def checker_floor(x0: float, x1: float, y0: float, y1: float, *, tile: float = .30, dark: str = "green",
                  pale: str = "cream", polish: float = .8, z: float = 0., parent: Any = None) -> Any:
    """Marble squares laid by hand: narrow joints, slight lippage and a different piece of stone in each tile."""
    build = Build()
    grout = scanned("painted_plaster_wall", "Floor grout", dye=(.20, .18, .15), rough=(.6, 1.))
    build.box(((x0 + x1) / 2, (y0 + y1) / 2, z - .026), (x1 - x0, y1 - y0, .048), grout, bevel=0.)
    stones = (marble(pale, polish=polish), marble(dark, polish=polish))
    for row in range(ceil((y1 - y0) / tile)):
        for column in range(ceil((x1 - x0) / tile)):
            left, near = x0 + column * tile, y0 + row * tile
            wide, deep = min(tile, x1 - left), min(tile, y1 - near)
            if min(wide, deep) < .02:
                continue
            chance = _seed(row, column, tile)
            tilt = Matrix.Rotation(chance.gauss(0, .0011), 3, "X") @ Matrix.Rotation(chance.gauss(0, .0011), 3, "Y")
            build.box((left + wide / 2, near + deep / 2, z - .009 + chance.uniform(-.0004, .0002)),
                      (wide - .0022, deep - .0022, .018), stones[(row + column) % 2], bevel=.0011, turn=tilt)
    return build.done("Marble floor", parent)


def parquet_floor(x0: float, x1: float, y0: float, y1: float, *, z: float = 0., parent: Any = None) -> Any:
    build = Build()
    build.box(((x0 + x1) / 2, (y0 + y1) / 2, z - .01), (x1 - x0, y1 - y0, .02),
              scanned("herringbone_parquet", "Waxed herringbone", tint=(.72, .62, .52), rough=(.12, .75), relief=.7,
                      coat=.2), bevel=0., grain=0)
    return build.done("Herringbone parquet", parent)


def _runner_pattern(field_: RGB, border: RGB, accent: RGB) -> Any:
    name = f"Runner {field_} {border} {accent}"
    if found := bpy.data.images.get(name):
        return found
    size = 512
    v, u = np.mgrid[0:size, 0:size] / size
    out = np.empty((size, size, 3))
    out[:] = field_
    # Lozenges and rosettes in the field, two guard lines and a running wave in the border.
    a, b = np.abs((u * 4) % 1 - .5), np.abs((v * 4) % 1 - .5)
    lozenge = np.abs(a + b - .5) < .035
    rosette = np.hypot(a, b) < .12 + .035 * np.cos(6 * np.arctan2((v * 4) % 1 - .5, (u * 4) % 1 - .5))
    out[lozenge] = accent
    out[rosette] = border
    edge = np.minimum(u, 1 - u)
    out[edge < .155] = border
    wave = np.abs(edge - .078 - .022 * np.sin(tau * 6 * v)) < .010
    out[wave | (np.abs(edge - .148) < .006) | (np.abs(edge - .020) < .005)] = accent
    out[edge < .012] = tuple(c * .5 for c in border)
    return raster(name, out ** (1 / 2.2), data=False)


def runner(length: float, width: float = 1.1, *, field_: RGB = (.21, .018, .022), border: RGB = (.045, .030, .050),
           accent: RGB = (.50, .32, .12), at: Point = (0, 0, 0), parent: Any = None, turn: float = 0.) -> Any:
    """A woven stair-carpet runner along X. It lies 9 mm thick, a little wavy, with a bound edge."""
    name = f"Woven runner {field_} {border} {accent}"
    mat = _cached(name)
    if mat is None:
        s = Shader(name)
        uv = s.add("UVMap", out="UV", use={"uv_map": "UVMap"})
        design = s.picture(_runner_pattern(field_, border, accent), s.add("Mapping", Vector=uv, Scale=(1 / 1.1, 1 / 1.1, 1.)))
        loops = s.add("TexVoronoi", Vector=s.add("Mapping", Vector=uv, Scale=(260., 260., 1.)), Scale=1.)
        trodden = s.span(s.noise(2.2, 6.), .35, .7, .72, 1.06)
        color = s.mix(1., design, s.add("CombineColor", Red=trodden, Green=trodden, Blue=trodden), "MULTIPLY")
        color = s.mix(s.span(loops, .2, .75, 0., .55), color, (.02, .016, .014))
        mat = s.shade(Base_Color=color, Roughness=.95, Sheen_Weight=.35, Sheen_Roughness=.5,
                      Normal=s.add("Bump", Strength=.8, Distance=.0025, Height=s.math("SUBTRACT", 1., loops)))
    build, columns, rows = Build(), 25, max(4, ceil(length / .05))
    points, uvs = [], []
    for j in range(rows + 1):
        x = length * j / rows - length / 2
        for i in range(columns):
            u = i / (columns - 1)
            y = (u - .5) * width
            lift = .0012 * sin(3.1 * x + 1.3 * sin(2.1 * y)) + .001 * sin(7.7 * x + 5 * y)
            side = min(u, 1 - u) * width
            points.append((x, y, .009 + lift if side > .001 else 0.))
            uvs.append((u * 1.1, x))
    build.grid(points, columns, mat, uvs)
    obj = build.done("Carpet runner", parent, at, turn)
    return obj


def doormat(text: str = "", *, width: float = .75, depth: float = .45, at: Point = (0, 0, 0), parent: Any = None,
            turn: float = 0.) -> Any:
    """Coir pile in a rubber tray; the pile is real tufts so it breaks the light at its edge."""
    root = empty("Coir doormat", at, parent, turn)
    build = Build()
    build.box((0, 0, .004), (width, depth, .008), lacquer((.018, .017, .016), rough=.7), bevel=.002)
    coir = scanned("rough_linen", "Coir fibre", dye=(.30, .175, .075), rough=(.7, 1.))
    rng = _seed("coir", width, depth)
    for _ in range(round(width * depth * 17000)):
        x, y = rng.uniform(-.485, .485) * width, rng.uniform(-.475, .475) * depth
        lean, a, tall, w = rng.gauss(0, .0035), rng.uniform(0, tau), rng.uniform(.010, .016), .0010
        tip = (x + lean * cos(a), y + lean * sin(a), .006 + tall)
        dx, dy = w * cos(a + 1.57), w * sin(a + 1.57)
        build._emit([(x - dx, y - dy, .007), (x + dx, y + dy, .007), (tip[0] + dx * .5, tip[1] + dy * .5, tip[2]),
                     (tip[0] - dx * .5, tip[1] - dy * .5, tip[2])], [(0, 1, 2, 3)],
                    [(x, y), (x, y + .002), (x + .002, y), (x, y)], coir)
    build.done("Coir pile", root)
    if text:
        lettering(text, depth * .26, lacquer((.022, .018, .016), rough=.95), parent=root, at=(0, 0, .0205), depth=.003,
                  upright=False, bold=True)
    return root


# Joinery and rooms --------------------------------------------------------------------------------------------

_ARCHITRAVE = ((0, 0), (0, .012), (.005, .016), (.017, .016), (.021, .012), (.050, .014), (.056, .021), (.066, .026),
               (.086, .026), (.091, .021), (.092, 0))
_SKIRTING = ((0, 0), (0, .021), (.128, .021), (.133, .017), (.142, .019), (.152, .015), (.161, .008), (.170, .006), (.172, 0))
_DADO_CAP = ((-.030, 0), (-.030, .020), (-.020, .024), (-.008, .025), (-.002, .034), (.006, .044), (.018, .046), (.024, .040),
             (.026, .022), (.030, .010), (.031, 0))
_CORNICE = ((0, .118), (.012, .118), (.016, .108), (.022, .106), (.034, .076), (.054, .046), (.080, .026), (.098, .020),
            (.102, .012), (.116, .012), (.120, 0))
_RAISED = ((0, 0), (.004, .001), (.011, .010), (.014, .013), (.020, .013), (.046, .0045), (.0485, .0025), (.052, .002))


@dataclass
class Door:
    """A hung door. Angles are radians; positive swings away from the side that faces -Y."""

    root: Any
    leaf: Any
    levers: tuple[Any, ...]
    hand: int
    width: float

    def swing(self, angle: float) -> None:
        self.leaf.rotation_euler.z = self.hand * angle

    def press(self, amount: float) -> None:
        for lever in self.levers:
            lever.rotation_euler.y = self.hand * .62 * amount

    def grip(self) -> Vector:
        """World position of the outside lever's middle, for a hand to reach. Safe inside pose()."""
        # matrix_world is stale until the scene updates, and updating it from a frame handler can crash.
        spot, part = Vector((-self.hand * .062, -.052, 0)), self.levers[0]
        while part:
            spot, part = part.matrix_parent_inverse @ part.matrix_basis @ spot, part.parent
        return spot


def _lever(parent: Any, x: float, y: float, z: float, hand: int, back: bool) -> Any:
    """A back plate with a keyhole on the leaf, and the lever on its own spindle."""
    metal = brass(age=.6)
    side = 1 if back else -1
    plate = Build()
    plate.box((x, y + side * .0025, z - .035), (.042, .005, .205), metal, bevel=.0018)
    lay = Matrix.Rotation(-side * pi / 2, 3, "X")
    plate.lathe((x, y + side * .005, z), [(.0155, 0), (.0155, .004), (.012, .008), (.0095, .012)], metal, turn=lay, segments=28)
    dark = lacquer((.012, .010, .009), rough=.6)
    plate.lathe((x, y + side * .0045, z - .078), [(.0042, .0012), (0, .0012)], dark, turn=lay, segments=16)
    plate.box((x, y + side * .0048, z - .086), (.0036, .0012, .013), dark, bevel=0.)
    plate.done("Lever plate", parent)
    spindle = empty("Lever spindle", (x, y, z), parent)
    arm = Build()
    path = [(0, side * .008, 0), (0, side * .030, 0), (0, side * .043, 0), (-hand * .006, side * .051, 0),
            (-hand * .018, side * .054, .0005), (-hand * .045, side * .054, .003), (-hand * .080, side * .052, .001),
            (-hand * .104, side * .049, -.005), (-hand * .114, side * .046, -.010)]
    arm.tube(path, [.0085, .0080, .0082, .0085, .0085, .0076, .0080, .0088, .0066], metal, sides=18)
    arm.done("Door lever", spindle)
    return spindle


def door(number: str = "", *, at: Point = (0, 0, 0), turn: float = 0., width: float = .86, height: float = 2.06,
         wood: str = "mahogany", hand: int = 1, wall: float = .14, peephole: bool = True, parent: Any = None) -> Door:
    """A panelled hotel door in its frame. `at` is the floor under the middle of the opening on the wall face.

    `hand` is 1 with the hinges on the left as seen from -Y. The wall needs a hole of width + .07 by height + .035.
    """
    root = empty(f"Door {number}", at, parent, turn)
    timber, metal = veneer(wood, gloss=.55), brass(age=.6)
    frame = Build()
    half = width / 2
    for side in (-1, 1):
        frame.box((side * (half + .0175), wall / 2, height / 2), (.035, wall, height), timber, bevel=.002)
        frame.box((side * (half - .006), .092, height / 2), (.013, .034, height), timber, bevel=.0015)
        frame.box((side * (half + .061), -.0165, .105), (.104, .033, .21), timber, bevel=.003, grain=2)
    frame.box((0, wall / 2, height + .0175), (width + .07, wall, .035), timber, bevel=.002)
    frame.box((0, .092, height - .006), (width - .024, .034, .013), timber, bevel=.0015)
    for depth, out in ((0., -1.), (wall, 1.)):
        rise = [(-half - .012, depth, .205 if out < 0 else 0.), (-half - .012, depth, height + .012),
                (half + .012, depth, height + .012), (half + .012, depth, .205 if out < 0 else 0.)]
        frame.sweep(rise if out < 0 else rise[::-1], _ARCHITRAVE, timber, out=(0, out, 0))
    frame.box((0, wall / 2, .004), (width, wall + .02, .010), metal, bevel=.003)
    frame.done("Door frame", root)

    leaf = empty("Door leaf", (-hand * half, .034, 0), root)
    w, h, thick, gap = width - .006, height - .009, .041, .006
    panel = Build()
    panel.frame = Matrix.Translation((hand * width / 2, thick / 2, 0))
    stile, top, lock, bottom, mullion = .108, .112, .165, .215, .092
    middle = .93
    panel.box((-w / 2 + stile / 2, 0, gap + h / 2), (stile, thick, h - gap), timber, bevel=.0018)
    panel.box((w / 2 - stile / 2, 0, gap + h / 2), (stile, thick, h - gap), timber, bevel=.0018)
    inner = w - 2 * stile
    for z, tall in ((gap + bottom / 2, bottom), (middle, lock), (h - top / 2 + gap / 2, top)):
        panel.box((0, 0, z), (inner + .001, thick - .0004, tall), timber, bevel=.0012, grain=0)
    lower, upper = (gap + bottom, middle - lock / 2), (middle + lock / 2, h - top + gap / 2)
    for z0, z1 in (lower, upper):
        panel.box((0, 0, (z0 + z1) / 2), (mullion, thick - .0004, z1 - z0 + .001), timber, bevel=.0012)
        for side in (-1, 1):
            x = side * (mullion / 2 + (inner - mullion) / 4)
            size = ((inner - mullion) / 2, z1 - z0)
            panel.panel((x, -thick / 2, (z0 + z1) / 2), *size, _RAISED, timber)
            panel.panel((x, thick / 2, (z0 + z1) / 2), *size, _RAISED, timber, turn=Matrix.Rotation(pi, 3, "Z"))
    panel.frame = Matrix()
    for z in (.25, 1.02, 1.80):
        panel.lathe((0, .002, z - .045), [(0, -.004), (.004, -.002), (.0062, 0), (.0062, .090), (.004, .092), (0, .094)], metal,
                    segments=14)
        panel.box((hand * .016, -.0003, z), (.030, .003, .088), metal, bevel=.001)
    if peephole:
        panel.lathe((hand * width / 2, -.001, 1.50), [(.009, 0), (.009, .003), (.006, .004), (.0045, .002), (0, .0015)], metal,
                    turn=Matrix.Rotation(pi / 2, 3, "X"), segments=24)
    panel.done("Panelled leaf", leaf)
    x = hand * (width - .062)
    levers = (_lever(leaf, x, 0., 1.02, hand, False), _lever(leaf, x, thick, 1.02, hand, True))
    if number:
        plaque(number, at=(hand * width / 2, -.001, 1.66), parent=leaf)
    return Door(root, leaf, levers, hand, width)


def plaque(text: str, *, at: Point = (0, 0, 0), size: float = .030, parent: Any = None, color: RGB = (.015, .022, .040)) -> Any:
    """An oval enamel number plate in a brass rim, held by two screws."""
    root = empty(f"Number plate {text}", at, parent)
    build, metal = Build(), brass(age=.35)
    lay = Matrix.Rotation(pi / 2, 3, "X")
    wide = 1.15 + .28 * max(0, len(text) - 2)
    build.frame = Matrix.Diagonal((wide, 1, 1, 1))
    build.lathe((0, 0, 0), [(size * 1.28, 0), (size * 1.28, .003), (size * 1.22, .0052), (size * 1.13, .0048), (size * 1.11, .003)],
                metal, turn=lay, segments=64)
    build.lathe((0, 0, 0), [(size * 1.12, .003), (size * .7, .0042), (0, .0046)], lacquer(color, rough=.10), turn=lay, segments=64)
    build.frame = Matrix()
    for side in (-1, 1):
        build.lathe((side * size * wide * .93, 0, 0), [(.0022, .003), (.0020, .0046), (0, .0052)], metal, turn=lay, segments=12)
    build.done("Number plate", root)
    lettering(text, size, brass(age=.2), parent=root, at=(0, -.0050, 0), depth=.0012)
    return root


def panelled_wall(length: float, height: float = 2.75, *, openings: Sequence[Point] = (), dado: float = .96,
                  cover: Any = None, wood: str = "mahogany", cornice: bool = True, at: Point = (0, 0, 0), turn: float = 0.,
                  parent: Any = None, thickness: float = .14) -> Any:
    """A wall from x = 0 to `length` that faces -Y, with raised-panel dado, skirting, cap and cornice.

    `openings` holds (centre, width, height) or (centre, width, height, sill). `dado=0` leaves plain wall.
    """
    root = empty("Panelled wall", at, parent, turn)
    cover = cover or wallpaper()
    timber, white = veneer(wood, gloss=.5, dust=.5), plaster((.80, .77, .70))
    build = Build()

    def face(x0: float, x1: float, z0: float, z1: float, mat: Any) -> None:
        if x1 - x0 > 1e-4 and z1 - z0 > 1e-4:
            build._emit([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], [(0, 1, 2, 3)],
                        [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], mat)

    cuts = sorted((o[0] - o[1] / 2, o[0] + o[1] / 2, o[2], o[3] if len(o) > 3 else 0.) for o in openings)
    edges = [0., *(v for cut in cuts for v in cut[:2]), length]
    for x0, x1 in zip(edges[::2], edges[1::2], strict=True):
        face(x0, x1, 0., height, cover)
    for x0, x1, top, sill in cuts:
        face(x0, x1, top, height, cover)
        face(x0, x1, 0., sill, cover)
    # The back closes the wall against light from behind.
    build.box((length / 2, thickness + .02, height / 2), (length, .02, height), white, bevel=0.) if not cuts else None
    spans = [(x0, x1) for x0, x1 in zip(edges[::2], edges[1::2], strict=True)]
    spans = [(x0 + (.082 if x0 > 0 else 0.), x1 - (.082 if x1 < length else 0.)) for x0, x1 in spans]
    out = (0, -1, 0)
    if dado:
        for x0, x1 in spans:
            if x1 - x0 < .05:
                continue
            for z, profile in ((0., _SKIRTING), (dado - .030, _DADO_CAP)):
                build.sweep([(x0, 0, z), (x1, 0, z)], profile, timber, out=out)
            low, high, deep = .165, dado - .058, .018
            count = max(1, round((x1 - x0) / .58))
            stile = .086 if x1 - x0 > .3 else .02
            pitch = (x1 - x0 - stile) / count
            for z, tall in ((low + .035, .080), (high - .025, .070)):
                build.box(((x0 + x1) / 2, -deep / 2, z), (x1 - x0, deep, tall), timber, bevel=.0012, grain=0)
            for k in range(count + 1):
                build.box((x0 + stile / 2 + k * pitch, -deep / 2 - .0002, (low + high) / 2), (stile, deep, high - low), timber,
                          bevel=.0012)
            for k in range(count):
                middle, tall = x0 + stile / 2 + (k + .5) * pitch, high - .060 - (low + .075)
                build.panel((middle, -deep, low + .075 + tall / 2), pitch - stile, tall, _RAISED, timber)
    else:
        for x0, x1 in spans:
            build.sweep([(x0, 0, 0), (x1, 0, 0)], _SKIRTING, lacquer((.72, .69, .61), rough=.35), out=out)
    if cornice:
        build.sweep([(length, 0, height), (0, 0, height)], _CORNICE, white, out=out)
        build.sweep([(0, 0, height - .42), (length, 0, height - .42)],
                    ((-.018, 0), (-.018, .008), (-.008, .012), (.004, .020), (.014, .021), (.018, .014), (.018, 0)), timber, out=out)
    build.done("Wall", root)
    return root


@dataclass
class Corridor:
    """The parts of a corridor set. Doors and lamps are in order along X."""

    root: Any
    doors: list[Door] = field(default_factory=list)
    lamps: list[Lamp] = field(default_factory=list)
    pictures: list[Any] = field(default_factory=list)


def corridor(length: float = 9., *, width: float = 1.9, height: float = 2.75,
             doors: Sequence[tuple[float, str]] = ((2.6, "18"), (5.4, "20"), (8.0, "22")),
             lamps: Sequence[float] | None = None, pictures: Sequence[float] = (), cover: Any = None, wood: str = "mahogany",
             near_wall: bool = False, far_window: bool = True, carpet: bool = False, dark: str = "green",
             parent: Any = None) -> Corridor:
    """A hotel corridor along +X. The door wall stands on y = 0 and the camera side is y = -width.

    `doors` holds (x, number). `lamps` defaults to a sconce midway between doors, except where a picture hangs.
    Leave `near_wall` off to look in from the camera side: a warm bounce card replaces it. The far end carries a curtained window.
    """
    cover = cover or wallpaper()
    result = Corridor(empty("Corridor", parent=parent))
    root = result.root
    holes = [(x, .93, 2.095) for x, _ in doors]
    panelled_wall(length, height, openings=holes, cover=cover, wood=wood, parent=root)
    result.doors = [door(number, at=(x, 0, 0), wood=wood, parent=root) for x, number in doors]
    # A dark room behind each door keeps a crack from showing the sky.
    shell = Build()
    shade = plaster((.16, .14, .11))
    for x, _ in doors:
        for at, size in (((x, 1.5, -.02), (2.4, 2.7, .02)), ((x, 1.5, 2.4), (2.4, 2.7, .02)), ((x, 2.85, 1.2), (2.4, .02, 2.4)),
                         ((x - 1.2, 1.5, 1.2), (.02, 2.7, 2.4)), ((x + 1.2, 1.5, 1.2), (.02, 2.7, 2.4))):
            shell.box(at, size, shade, bevel=0.)
        for side in (-1, 1):
            shell.box((x + side * .84, .15, 1.2), (.74, .02, 2.4), shade, bevel=0.)
        shell.box((x, .15, 2.24), (.94, .02, .28), shade, bevel=0.)
    white = plaster((.80, .77, .70))
    shell.box((length / 2, -width / 2, height + .02), (length + .3, width + .3, .04), white, bevel=0.)
    shell.done("Ceiling and rooms", root)
    panelled_wall(width, height, cover=cover, wood=wood, at=(0, -width, 0), turn=pi / 2, parent=root)
    opening = ((width / 2, 1.06, 2.32, .92),) if far_window else ()
    panelled_wall(width, height, openings=opening, cover=cover, wood=wood, at=(length, 0, 0), turn=-pi / 2, parent=root)
    if far_window:
        window(1.0, 1.4, at=(length, -width / 2, .92), turn=-pi / 2, parent=root, watts=55.)
        for side in (-1, 1):
            curtain(.42, 2.0, at=(length - .10, -width / 2 + side * .60, .33), turn=-pi / 2, parent=root, rod=False)
    if near_wall:
        panelled_wall(length, height, cover=cover, wood=wood, at=(length, -width, 0), turn=pi, parent=root)
    checker_floor(0, length, -width, 0, dark=dark, parent=root)
    if carpet:
        runner(length - .6, min(1.1, width - .5), at=(length / 2, -width / 2, 0), parent=root)
    if lamps is None:
        xs = [x for x, _ in doors]
        lamps = [(a + b) / 2 for a, b in pairwise(xs)] or [length / 2]
        lamps = [max(.5, xs[0] - 1.35), *lamps] if xs else lamps
        lamps = [x for x in lamps if all(abs(x - spot) > .7 for spot in pictures)]
    result.lamps = [sconce((x, 0, 1.78), parent=root) for x in lamps]
    for i, x in enumerate(pictures):
        name = ("fancy_picture_frame_01", "hanging_picture_frame_03", "fancy_picture_frame_02")[i % 3]
        result.pictures.append(prop(name, at=(x, -.012, 1.86), parent=root, size=(1.1, 1.25, .95)[i % 3]))
    return result


def window(width: float = 1., height: float = 1.4, *, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None,
           watts: float = 60., bars: tuple[int, int] = (2, 3), view: RGB = (.80, .90, 1.), wall: float = .16) -> Any:
    """A painted timber sash set in a wall that faces -Y. `at` is the middle of the sill. Outside is overcast."""
    root = empty("Sash window", at, parent, turn)
    white, build = lacquer((.74, .71, .63), rough=.32), Build()
    half = width / 2
    for side in (-1, 1):
        build.box((side * (half + .015), wall / 2, height / 2), (.03, wall, height + .06), white)
        build.box((side * (half - .025), .085, height / 2), (.05, .040, height), white)
    for z in (0., height):
        build.box((0, wall / 2, z), (width + .06, wall, .03), white)
        build.box((0, .085, z + (.032 if z == 0 else -.032)), (width - .1, .040, .05), white)
    columns, rows = bars
    for i in range(1, columns):
        build.box((-half + .05 + (width - .1) * i / columns, .085, height / 2), (.020, .032, height - .1), white, bevel=.005)
    for j in range(1, rows):
        thick = .042 if j == rows // 2 + rows % 2 - 1 else .020
        build.box((0, .085, .05 + (height - .1) * j / rows), (width - .1, .034, thick), white, bevel=.005)
    build.box((0, -.03, -.018), (width + .22, .12, .030), white, bevel=.008)
    rise = [(-half - .008, 0, 0), (-half - .008, 0, height + .008), (half + .008, 0, height + .008), (half + .008, 0, 0)]
    build.sweep(rise, _ARCHITRAVE, white, out=(0, -1, 0))
    build._emit([(-half, .086, 0), (half, .086, 0), (half, .086, height), (-half, .086, height)], [(0, 1, 2, 3)],
                [(0, 0), (1, 0), (1, 1), (0, 1)], pane())
    build.done("Sash", root)
    # The outdoors is a soft gradient card: bright sky over darker planting.
    name = f"Overcast {view} {watts}"
    outside = _cached(name)
    if outside is None:
        s = Shader(name)
        up = s.add("SeparateXYZ", out="Z", Vector=s.add("TexCoord", out="Generated"))
        leaves = s.span(s.math("ADD", up, s.math("MULTIPLY", s.noise(5., 6.), .5)), .50, .64)
        glow = s.mix(leaves, (.10, .16, .06), view)
        outside = s.shade(Base_Color=(0., 0., 0.), Roughness=1., Emission_Color=glow, Emission_Strength=watts / 16)
    card = Build()
    card._emit([(-width * 1.6, .9, -height * .5), (width * 1.6, .9, -height * .5), (width * 1.6, .9, height * 1.5),
                (-width * 1.6, .9, height * 1.5)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], outside)
    card.done("Outdoors", root).visible_diffuse = False
    daylight((0, .075, height / 2), (0, -1, height / 2 - .25), (width * .9, height * .9), watts, parent=root)
    return root


def curtain(width: float, height: float, *, color: RGB = (.23, .024, .030), kind: str = "velvet", pleat: float = .085,
            depth: float = .040, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None, rod: bool = True,
            seed: int = 1) -> Any:
    """A lined curtain hanging from pinch pleats. `at` is the middle of its lower hem."""
    root = empty("Curtain", at, parent, turn)
    rng = _seed("curtain", width, height, seed)
    count = max(2, round(width / pleat))
    columns, rows = count * 14 + 1, 40
    offsets = [rng.uniform(-.22, .22) for _ in range(count + 1)]
    deeps = [rng.uniform(.75, 1.25) for _ in range(count + 1)]
    points, uvs = [], []
    for j in range(rows + 1):
        v = j / rows
        z = height * v
        gather = max(0., (v - .955) / .045)
        spread = 1 + .05 * (1 - v) ** 2
        for i in range(columns):
            u = i / (columns - 1)
            k = u * count
            a = min(int(k), count - 1)
            f = k - a
            # Each fold keeps its own phase and depth, and drifts a little on the way down.
            phase = k + (offsets[a] * (1 - f) + offsets[a + 1] * f) * (1 - v)
            deep = depth * (deeps[a] * (1 - f) + deeps[a + 1] * f) * (1 - .55 * gather) * (.72 + .28 * (1 - v))
            y = -deep * (.5 + .5 * cos(tau * phase)) - .10 * deep * cos(2 * tau * phase + 1.3 * v)
            y += .006 * sin(3 * k + 5 * v) * (1 - v)
            x = (u - .5) * width * spread + .012 * sin(2 * tau * phase) * (1 - gather)
            points.append((x, y, z + .004 * sin(tau * k) * (v == 0)))
            uvs.append((k * pleat * 2.1, z))
    build = Build()
    build.grid(points, columns, cloth(kind, color), uvs)
    if rod:
        metal, top = brass(age=.5), height + .035
        build.tube([(-width / 2 - .10, -depth * .4, top), (width / 2 + .10, -depth * .4, top)], .013, metal, sides=20)
        for side in (-1, 1):
            build.lathe((side * (width / 2 + .10), -depth * .4, top), [(.013, 0), (.019, .006), (.014, .014), (.024, .030),
                        (.026, .042), (.018, .056), (0, .062)], metal, turn=Matrix.Rotation(side * pi / 2, 3, "Y"), segments=28)
        for k in range(count + 1):
            x = (k / count - .5) * width * .99
            build.tube([(x, -depth * .4 + .020 * cos(a), top + .020 * sin(a) - .004) for a in (tau * i / 20 for i in range(21))],
                       .0018, metal, sides=8, cap=False)
    build.done("Curtain cloth", root)
    return root


def reception_desk(width: float = 2.6, *, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None, wood: str = "mahogany",
                   stone: str = "green") -> Any:
    """A lobby counter, 1.10 m high, with a panelled front, marble top, plinth and brass foot rail."""
    root = empty("Reception desk", at, parent, turn)
    timber, metal, build = veneer(wood, gloss=.6, dust=.3), brass(age=.5), Build()
    deep, high = .62, 1.06
    build.box((0, deep / 2, high / 2 + .04), (width - .02, deep, high - .08), timber, bevel=.002, grain=2)
    build.box((0, deep / 2 + .015, .045), (width - .06, deep - .06, .09), lacquer((.020, .016, .013), rough=.4), bevel=.004)
    count = max(2, round(width / .52))
    pitch, front = (width - .10) / count, -.020
    for z, tall in ((.150, .12), (high - .065, .13)):
        build.box((0, -.010, z), (width, .022, tall), timber, bevel=.0015, grain=0)
    for k in range(count + 1):
        build.box((-width / 2 + .05 + k * pitch, -.0105, high / 2 + .04), (.10, .023, high - .10), timber, bevel=.0015)
    for k in range(count):
        build.panel((-width / 2 + .05 + (k + .5) * pitch, front, .21 + (high - .34) / 2), pitch - .10, high - .34, _RAISED, timber)
    trim = [(-width / 2 - .004, deep, high - .012), (-width / 2 - .004, -.022, high - .012), (width / 2 + .004, -.022, high - .012),
            (width / 2 + .004, deep, high - .012)]
    build.sweep([(x, y, z) for x, y, z in reversed(trim)], ((0, -.05), (.006, -.05), (.012, -.03), (.030, -.012), (.034, 0), (0, .001)), timber)
    build.box((0, deep / 2 - .02, high + .008), (width + .09, deep + .12, .032), marble(stone), bevel=.005)
    for side in range(3):
        x = (side - 1) * (width / 2 - .25)
        build.tube([(x, -.02, .15), (x, -.10, .15), (x, -.125, .165)], .008, metal)
    build.tube([(-width / 2 + .05, -.13, .175), (width / 2 - .05, -.13, .175)], .019, metal, sides=22)
    build.done("Lobby counter", root)
    return root


def key_rack(rows: int = 4, columns: int = 6, *, first: int = 11, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None,
             wood: str = "mahogany", missing: Sequence[int] = (3, 9, 14)) -> Any:
    """Pigeonholes for a lobby wall with numbered hooks, keys on brass fobs and some post. `at` is the lower middle."""
    root = empty("Key rack", at, parent, turn)
    timber, metal, build = veneer(wood, gloss=.5, dust=.4), brass(age=.6), Build()
    cw, ch, deep, board = .135, .150, .17, .012
    wide, tall = columns * cw + board, rows * ch + board
    build.box((0, .004, tall / 2), (wide, .008, tall), timber, bevel=0.)
    for i in range(columns + 1):
        build.box((-wide / 2 + board / 2 + i * cw, -deep / 2, tall / 2), (board, deep, tall), timber, bevel=.0014)
    for j in range(rows + 1):
        build.box((0, -deep / 2 + .001, board / 2 + j * ch), (wide + .004, deep, board), timber, bevel=.0014, grain=0)
    build.sweep([(wide / 2 + .002, 0, tall), (wide / 2 + .002, -deep, tall), (-wide / 2 - .002, -deep, tall), (-wide / 2 - .002, 0, tall)],
                ((0, -.02), (-.006, -.018), (-.012, -.004), (-.026, .008), (-.030, .020), (0, .022)), timber)
    rng, post = _seed("rack", rows, columns), paper()
    for j in range(rows):
        for i in range(columns):
            n = j * columns + i
            x, z = -wide / 2 + board / 2 + (i + .5) * cw, board + (rows - 1 - j) * ch
            build.lathe((x, -deep + .012, z + ch - board), [(.0022, -.016), (.0022, -.004), (.006, 0)], metal, segments=10)
            if n not in missing:
                swing = rng.gauss(0, .10)
                build.frame = Matrix.Translation((x, -deep + .010, z + ch - board - .016)) @ Matrix.Rotation(swing, 4, "Y") @ Matrix.Rotation(
                    rng.uniform(-.7, .7), 4, "Z")
                build.tube([(.010 * sin(a), 0, -.010 - .010 * cos(a)) for a in (tau * k / 14 for k in range(15))], .0014, metal, sides=6)
                build.tube([(-.004, 0, -.020), (-.007, 0, -.068)], .0026, metal, sides=8)
                build.box((-.0125, 0, -.061), (.011, .0022, .011), metal, bevel=.0005)
                build.lathe((.007, -.006, -.100), [(0, 0), (.011, .001), (.0145, .014), (.0115, .048), (.005, .072), (0, .080)], metal, segments=20)
                build.frame = Matrix()
            if rng.random() < .38:
                lean = Matrix.Rotation(rng.uniform(-.24, -.10), 3, "X") @ Matrix.Rotation(rng.uniform(-.12, .12), 3, "Y")
                for k in range(rng.randint(1, 3)):
                    build.box((x + rng.uniform(-.008, .008), -.045 - .012 * k, z + .056), (.105, .0012, .098), post, bevel=0., turn=lean)
    build.done("Pigeonholes", root)
    label = brass(age=.25)
    for j in range(rows):
        for i in range(columns):
            lettering(str(first + j * columns + i), .010, label, parent=root,
                      at=(-wide / 2 + board / 2 + (i + .5) * cw, -deep - .0002, board / 2 + (rows - 1 - j) * ch), depth=.0008)
    return root


def desk_bell(at: Point = (0, 0, 0), parent: Any = None) -> Any:
    build = Build()
    build.lathe((0, 0, 0), [(.040, 0), (.042, .004), (.039, .009), (.030, .012)], lacquer((.020, .018, .016), rough=.25))
    build.lathe((0, 0, .013), [(.037, 0), (.0375, .003), (.034, .014), (.025, .024), (.012, .030), (.006, .031)], silver())
    build.lathe((0, 0, .044), [(.003, 0), (.003, .008), (.007, .010), (.0075, .013), (0, .015)], silver(), segments=20)
    return build.done("Desk bell", parent, at)


# Furniture ----------------------------------------------------------------------------------------------------


def teak_armchair(*, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None, cushion: RGB | None = (.72, .67, .56)) -> Any:
    """An outdoor armchair with curved back slats, faces -Y. Seat height .45 m with its cushion."""
    root = empty("Teak armchair", at, parent, turn)
    wood, build = veneer("teak", gloss=.12, dust=.5), Build()
    for side in (-1, 1):
        x = side * .265
        build.box((x, -.225, .315), (.042, .042, .63), wood, bevel=.005)
        lean = [(x, .215, 0), (x, .215, .40), (x, .235, .62), (x, .285, .92)]
        for a, b in pairwise(lean):
            middle, span = (Vector(a) + Vector(b)) / 2, Vector(b) - Vector(a)
            build.box(middle[:], (.042, .042, span.length + .014), wood, bevel=.005, turn=span.to_track_quat("Z", "Y").to_matrix())
        build.box((x, -.005, .385), (.026, .42, .062), wood, bevel=.004)
        build.box((x, .0, .20), (.022, .42, .036), wood, bevel=.004)
        # The arm is wider at the front and dips to its rear joint.
        build.box((x + side * .006, -.02, .645), (.064, .545, .024), wood, bevel=.008, turn=Matrix.Rotation(-.018, 3, "X"))
    for y in (-.225, .215):
        build.box((0, y, .385), (.49, .026, .062), wood, bevel=.004)
    for k in range(7):
        dip = .008 * (1 - ((k - 3) / 3) ** 2)
        build.box((0, -.215 + .068 * k, .418 - dip), (.50, .055, .016), wood, bevel=.004)
    for z, y in ((.47, .222), (.885, .281)):
        build.box((0, y, z), (.49, .026, .070), wood, bevel=.005, turn=Matrix.Rotation(-.12, 3, "X"))
    for k in range(9):
        x = -.208 + .052 * k
        path = [(x, .222 + .068 * t ** 1.4 - .010 * sin(pi * t), .50 + .35 * t) for t in (i / 5 for i in range(6))]
        for a, b in pairwise(path):
            middle, span = (Vector(a) + Vector(b)) / 2, Vector(b) - Vector(a)
            build.box(middle[:], (.034, .011, span.length + .003), wood, bevel=.002, turn=span.to_track_quat("Z", "Y").to_matrix())
    build.done("Teak frame", root)
    if cushion:
        cushion_pad(.47, .46, .055, color=cushion, at=(0, -.012, .427), parent=root)
    return root


def cushion_pad(width: float, depth: float, thick: float, *, color: RGB = (.72, .67, .56), at: Point = (0, 0, 0), parent: Any = None,
                turn: float = 0., kind: str = "linen") -> Any:
    """A boxed seat pad with piped seams, a tufted middle and slack corners."""
    build, fabric, n = Build(), cloth(kind, color), 28
    for top in (True, False):
        points, uvs = [], []
        for j in range(n + 1):
            for i in range(n + 1):
                u, v = 2 * i / n - 1, 2 * j / n - 1
                edge = max(abs(u), abs(v))
                puff = (1 - abs(u) ** 5) * (1 - abs(v) ** 5)
                dent = exp(-((abs(u) - .36) ** 2 + (abs(v) - .36) ** 2) / .012) * .35
                crease = .0022 * sin(9 * u + 4 * v) * sin(7 * v - 2 * u) * (edge ** 2)
                pinch = 1 - .035 * (abs(u) * abs(v)) ** 6
                z = thick * (.30 + .30 * puff - dent * .4) + crease
                points.append((u * width / 2 * pinch, v * depth / 2 * pinch, thick / 2 + (z if top else -z * .72)))
                uvs.append((u * width / 2, v * depth / 2))
        build.grid(points, n + 1, fabric, uvs)
    r = .0042
    for z in (.80, .284):
        path = []
        for k in range(48):
            a = tau * k / 48
            c, s = cos(a), sin(a)
            path.append((width / 2 * abs(c) ** .16 * (1 if c > 0 else -1) * .985, depth / 2 * abs(s) ** .16 * (1 if s > 0 else -1) * .985, thick * z))
        build.tube([*path, path[0]], r, fabric, sides=10, cap=False)
    band, uvs = [], []
    for z in (.284, .80):
        for k in range(49):
            a = tau * (k % 48) / 48
            c, s = cos(a), sin(a)
            band.append((width / 2 * abs(c) ** .16 * (1 if c > 0 else -1) * .985, depth / 2 * abs(s) ** .16 * (1 if s > 0 else -1) * .985, thick * z))
            uvs.append((k * .04, thick * z))
    build.grid(band, 49, fabric, uvs)
    return build.done("Seat pad", parent, at, turn)


def table_top(radius: float = .75, height: float = .75, *, wood: str = "teak", at: Point = (0, 0, 0), parent: Any = None,
              boards: int = 11, thick: float = .038, legs: bool = True) -> Any:
    """A round plank table with an apron and four square legs."""
    root = empty("Round table", at, parent)
    timber, build = veneer(wood, gloss=.30, dust=.35), Build()
    pitch = 2 * radius / boards
    for k in range(boards):
        x0, x1 = -radius + k * pitch + .0018, -radius + (k + 1) * pitch - .0018
        shift = _seed("board", k).uniform(0, 3)
        rim = [x0 + (x1 - x0) * i / 8 for i in range(9)]
        reach = [max(.0, (radius ** 2 - x * x)) ** .5 for x in rim]
        outline = [(x, y) for x, y in zip(rim, reach, strict=True)] + [(x, -y) for x, y in zip(rim[::-1], reach[::-1], strict=True)]
        b, count = .0025, len(outline)
        middle = Vector(((x0 + x1) / 2, 0))
        levels = [(height - thick, 1.), (height - b, 1.), (height, None)]
        points, uvs, edge = [], [], []
        for z, full in levels:
            for x, y in outline:
                if full is None:
                    x += b if x < middle.x else -b
                    y -= b * (1 if y > 0 else -1)
                points.append((x, y, z))
                uvs.append((x + shift, y + shift))
                edge.append(1. if full is None else 0.)
        faces = [(j * count + i, j * count + (i + 1) % count, (j + 1) * count + (i + 1) % count, (j + 1) * count + i)
                 for j in range(2) for i in range(count)]
        faces = [tuple(reversed(f)) for f in faces]
        build._emit(points, faces, uvs, timber, edge=edge)
        build._emit(points[2 * count:], [tuple(reversed(range(count)))], uvs[2 * count:], timber)
        build._emit(points[:count], [tuple(range(count))], uvs[:count], timber)
    if legs:
        hoop = radius * .80
        build.sweep([(hoop * cos(tau * i / 64), hoop * sin(tau * i / 64), height - thick - .085) for i in range(64)],
                    ((-.012, 0), (-.012, .085), (.012, .085), (.012, 0), (-.012, 0)), timber, closed=True)
        for k in range(4):
            a = pi / 4 + k * pi / 2
            x, y, spin = hoop * .95 * cos(a), hoop * .95 * sin(a), Matrix.Rotation(a, 3, "Z")
            build.box((x, y, (height - thick) / 2), (.075, .075, height - thick - .002), timber, bevel=.006, turn=spin)
        for a in (pi / 4, 3 * pi / 4):
            build.box((0, 0, .22 if a < 1 else .262), (1.9 * hoop * .95, .055, .040), timber, bevel=.004, turn=Matrix.Rotation(a, 3, "Z"))
    build.done("Plank table", root)
    return root


def tablecloth(radius: float, drop: float = .28, *, height: float = .75, color: RGB = (.80, .775, .72), at: Point = (0, 0, 0),
               parent: Any = None, folds: int = 13) -> Any:
    """A round linen cloth. It lies flat on the table, breaks over the edge and falls in uneven cones."""
    rng = _seed("cloth", radius, drop, folds)
    phases = [(k, rng.uniform(0, tau), rng.uniform(.3, 1.) / (1 + abs(k - folds) * .35)) for k in range(folds - 3, folds + 5)]
    size = sum(p[2] for p in phases) ** .5
    points, uvs, columns = [], [], 361
    steps = [i / 14 * radius for i in range(15)] + [radius + drop * (i / 26) for i in range(1, 27)]
    for s in steps:
        for i in range(columns):
            a = tau * i / (columns - 1)
            wave = sum(w * cos(k * a + p) for k, p, w in phases) / size
            over = max(0., s - radius)
            t = over / drop
            bend = min(1., over / .030)
            out = radius + .006 * bend + over * (.10 + .16 * wave * min(1., t * 1.5)) if over else s
            down = over * (1 - .035 * (1 + wave)) - .008 * (1 - bend) * bend
            crease = .0011 * (exp(-(s * cos(a) / .004) ** 2) + exp(-(s * sin(a) / .004) ** 2)) * (s < radius * .97)
            points.append((out * cos(a), out * sin(a), height + .0022 - down + crease))
            uvs.append((s * cos(a), s * sin(a)))
    build = Build()
    build.grid(points, columns, cloth("linen", color), uvs)
    obj = build.done("Linen tablecloth", parent, at)
    fold: Any = obj.modifiers.new("Cloth weight", "SOLIDIFY")
    fold.thickness, fold.offset = .0012, 1.
    return obj


# Tableware ----------------------------------------------------------------------------------------------------


def _vessel(name: str, wall: Sequence[Point], at: Point, parent: Any, fill: float, drink: str, bowl: tuple[int, int]) -> Any:
    """A glass turned from a closed section. `bowl` marks the run of inside points that holds the drink."""
    build = Build()
    build.lathe((0, 0, 0), wall, glass(), segments=64, sharp=1.1)
    root = build.done(name, parent, at)
    if fill > 0:
        inside = sorted(wall[bowl[0]:bowl[1]], key=lambda p: p[1])
        level = inside[0][1] + (inside[-1][1] - inside[0][1]) * fill
        # The drink overlaps the wall by .15 mm, which avoids a false air gap.
        section = [(0., inside[0][1] - .0001)] + [(r + .00015, z) for r, z in inside if z < level]
        for (r0, z0), (r1, z1) in pairwise(inside):
            if z0 <= level <= z1 and z1 > z0:
                r = r0 + (r1 - r0) * (level - z0) / (z1 - z0)
                section += [(r + .00015, level), (r - .0008, level - .0006), (0., level - .0007)]
                break
        body = Build()
        body.lathe((0, 0, 0), section, liquid(drink), segments=64, sharp=1.1)
        body.done("Drink", root)
    return root


def tumbler(fill: float = .6, drink: str = "tea", *, ice: int = 0, at: Point = (0, 0, 0), parent: Any = None) -> Any:
    """A heavy-based highball glass, 11.5 cm tall."""
    wall = [(0, .0012), (.024, .0006), (.0275, .0025), (.029, .010), (.0325, .110), (.0325, .1142), (.0318, .1150), (.0309, .1142),
            (.0268, .022), (.0250, .0165), (.018, .0145), (0, .014)]
    root = _vessel("Tumbler", wall, at, parent, fill, drink, (7, 12))
    if ice and fill:
        rng, blocks = _seed("ice", *at), Build()
        for k in range(ice):
            spin = Matrix.Rotation(rng.uniform(0, tau), 3, "Z") @ Matrix.Rotation(rng.uniform(-.5, .5), 3, "X")
            a = tau * k / ice
            blocks.box((.010 * cos(a), .010 * sin(a), .014 + .100 * fill - .006 + .004 * k), (.019, .020, .018),
                       glass((.97, .985, .99), frosted=.06), bevel=.0035, turn=spin)
        blocks.done("Ice", root)
    return root


def wine_glass(fill: float = .35, drink: str = "white", *, at: Point = (0, 0, 0), parent: Any = None) -> Any:
    wall = [(0, .0008), (.032, .0004), (.0345, .0012), (.0335, .0024), (.014, .0050), (.0060, .0085), (.0040, .020), (.0038, .070),
            (.0048, .084), (.011, .089), (.0245, .098), (.0350, .114), (.0390, .133), (.0378, .155), (.0325, .188), (.0319, .1888),
            (.0314, .188), (.0366, .155), (.0378, .133), (.0338, .1146), (.0236, .0995), (.010, .0915), (0, .0905)]
    return _vessel("Wine glass", wall, at, parent, fill, drink, (16, 23))


def flute(fill: float = .75, *, at: Point = (0, 0, 0), parent: Any = None) -> Any:
    wall = [(0, .0008), (.030, .0004), (.0325, .0012), (.0315, .0024), (.012, .0050), (.0050, .009), (.0036, .022), (.0036, .080),
            (.0060, .092), (.0140, .108), (.0215, .135), (.0245, .165), (.0238, .212), (.0233, .2128), (.0228, .212), (.0235, .165),
            (.0205, .1355), (.0130, .1095), (.004, .098), (0, .0965)]
    return _vessel("Flute", wall, at, parent, fill, "white", (14, 20))


def carafe(fill: float = .7, drink: str = "water", *, at: Point = (0, 0, 0), parent: Any = None) -> Any:
    wall = [(0, .0015), (.040, .0006), (.047, .004), (.052, .020), (.056, .070), (.050, .118), (.032, .160), (.0235, .185), (.0225, .205),
            (.0285, .232), (.0340, .240), (.0336, .2412), (.0325, .2408), (.0265, .232), (.0205, .205), (.0215, .185), (.030, .160),
            (.0478, .118), (.0538, .070), (.0498, .020), (.044, .0075), (0, .0060)]
    return _vessel("Carafe", wall, at, parent, fill * .7, drink, (12, 22))


def plate(radius: float = .135, *, at: Point = (0, 0, 0), parent: Any = None, band: RGB | None = (.030, .055, .12)) -> Any:
    """A rimmed plate with one painted line."""
    r, build, clay = radius, Build(), porcelain()
    build.lathe((0, 0, 0), [(r * .52, .0022), (r * .54, 0), (r * .58, .0006), (r * .60, .0030), (r * .70, .0095), (r * .97, .0195), (r, .0215),
                            (r * .995, .0232), (r * .96, .0226), (r * .70, .0140), (r * .62, .0080), (r * .56, .0058), (0, .0052)], clay,
                segments=96, sharp=1.3)
    if band:
        build.lathe((0, 0, .0001), [(r * .962, .02282), (r * .940, .02212)], lacquer(band, rough=.10), segments=96)
    return build.done("Plate", parent, at)


def cutlery(kind: str = "fork", *, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None) -> Any:
    """A silver-plated fork, knife or spoon lying on the table, handle towards -Y."""
    metal, build = silver(), Build()

    def bar(sections: Sequence[tuple[float, float, float, float]]) -> None:
        """Each section is (y, half width, height of its middle, thickness)."""
        points, uvs, n = [], [], 17
        for y, w, z, t in sections:
            for i in range(n):
                a = tau * i / (n - 1)
                points.append((w * cos(a), y, z + t / 2 * sin(a) * abs(sin(a)) ** -.3 if abs(sin(a)) > 1e-6 else z))
                uvs.append((i / n, y))
        build.grid(points, n, metal, uvs)

    handle = [(-.100, .0005, .0035, .001), (-.099, .0060, .0035, .0022), (-.093, .0100, .0034, .0026), (-.080, .0098, .0036, .0026),
              (-.050, .0062, .0050, .0028), (-.015, .0038, .0072, .0034), (.010, .0034, .0070, .0034), (.026, .0044, .0050, .0030)]
    if kind == "knife":
        bar([(-.110, .0005, .004, .001), (-.109, .0070, .004, .0045), (-.100, .0094, .004, .0062), (-.050, .0084, .004, .0062),
             (.0, .0064, .004, .0058), (.004, .0076, .004, .0060), (.007, .0060, .004, .0036), (.012, .0086, .004, .0020),
             (.060, .0098, .004, .0018), (.100, .0082, .004, .0015), (.112, .0040, .004, .0012), (.115, .0005, .004, .0006)])
    elif kind == "spoon":
        bar([*handle, (.032, .0090, .0040, .0020), (.044, .0170, .0024, .0016), (.060, .0205, .0014, .0016), (.078, .0165, .0022, .0016),
             (.088, .0085, .0036, .0014), (.0915, .0005, .0044, .0010)])
    else:
        bar([*handle, (.034, .0100, .0034, .0022), (.044, .0122, .0026, .0020), (.056, .0124, .0026, .0019), (.0565, .0005, .0026, .0012)])
        for k in range(4):
            x = (k - 1.5) * .0067
            build.tube([(x, .053, .0026), (x, .070, .0032), (x, .086, .0062), (x * .97, .098, .0104)], [.0019, .0017, .0014, .0006], metal, sides=8)
    return build.done(kind.capitalize(), parent, at, turn)


def napkin(*, color: RGB = (.80, .77, .70), at: Point = (0, 0, 0), turn: float = 0., parent: Any = None) -> Any:
    """A linen napkin folded in four, with soft uneven layers."""
    build, fabric, n = Build(), cloth("linen", color), 22
    for layer in range(4):
        points, uvs, w, d = [], [], .105 - .001 * layer, .200 - .0016 * layer
        for j in range(n + 1):
            for i in range(9):
                u, v = i / 8 * 2 - 1, j / n * 2 - 1
                edge = max(abs(u), abs(v)) ** 14
                z = .0022 * (layer + 1) - .0017 * edge + .0006 * sin(5 * v + layer) * (1 - edge) + .0004 * sin(9 * u + 3 * v)
                points.append((u * w / 2 + .0012 * sin(layer * 2.3), v * d / 2 + .001 * cos(layer * 3.1), z))
                uvs.append((u * w / 2, v * d / 2 + layer * .3))
        build.grid(points, 9, fabric, uvs)
    return build.done("Folded napkin", parent, at, turn)


def place_setting(at: Point = (0, 0, 0), turn: float = 0., *, parent: Any = None, glassful: str = "white") -> Any:
    """One cover: plate, napkin, fork, knife, spoon and wine glass. The diner sits at -Y."""
    root = empty("Place setting", at, parent, turn)
    plate(at=(0, 0, 0), parent=root)
    napkin(at=(-.215, -.005, 0), parent=root)
    cutlery("fork", at=(-.215, -.005, .0085), parent=root)
    cutlery("knife", at=(.170, -.010, 0), parent=root)
    cutlery("spoon", at=(.200, -.014, 0), parent=root)
    wine_glass(.4, glassful, at=(.165, .165, 0), parent=root)
    return root


# Paper and books ----------------------------------------------------------------------------------------------


@cache
def _print(kind: str, seed: int = 0) -> np.ndarray:
    """Ink coverage for an A4 page, first row at the bottom: letter, ledger, chart or ballot."""
    height, width = 1024, 724
    page, rng = np.ones((height, width, 3)), _seed("print", kind, seed)

    def block(x0: float, y0: float, x1: float, y1: float, ink: RGB) -> None:
        page[floor(y0 * height):ceil(y1 * height), floor(x0 * width):ceil(x1 * width)] = ink

    def words(x0: float, x1: float, y: float, size: float = .0065, ink: RGB = (.16, .16, .18)) -> None:
        x = x0
        while x < x1 - .02:
            stop = min(x1, x + rng.uniform(.018, .085))
            while x < stop:
                # Strokes rather than bars: letters read as texture when the page is out of focus.
                w = rng.choice((.0022, .0030, .0052))
                tall = size * rng.choice((1., 1., 1., 1.5))
                block(x, y, x + .0018, y + tall, ink)
                block(x, y + size * rng.choice((0., .45, .9)), x + w + .001, y + size * .16 + size * rng.choice((0., .45, .9)), ink)
                x += w + .0032
            x += .011

    if kind == "letter":
        words(.12, .46, .925, .012, (.10, .13, .30))
        block(.12, .905, .88, .907, (.10, .13, .30))
        for k in range(24):
            if k not in (4, 11, 18):
                words(.12, .88 if k not in (3, 10, 17, 23) else .52, .85 - k * .026)
        t = np.linspace(0, 1, 900)
        x, y = .58 + .24 * t, .155 + .025 * np.sin(22 * t) * (1 - .6 * t) + .012 * np.sin(51 * t + 1)
        for dx in range(3):
            page[np.clip((y * height).astype(int) + dx, 0, height - 1), np.clip((x * width).astype(int), 0, width - 1)] = (.05, .08, .33)
    elif kind == "ledger":
        for k in range(33):
            block(.08, .06 + k * .026, .92, .0612 + k * .026, (.62, .72, .78))
            if 1 < k < 31:
                words(.10, rng.uniform(.30, .46), .066 + k * .026, ink=(.09, .11, .30))
                for c in range(3):
                    words(.55 + .13 * c, .55 + .13 * c + rng.uniform(.04, .09), .066 + k * .026, ink=(.09, .11, .30))
        for x in (.08, .50, .635, .765, .92):
            block(x, .06, x + .002, .893, (.78, .42, .40))
        words(.10, .55, .925, .013)
    elif kind == "ballot":
        words(.18, .82, .90, .016)
        block(.10, .872, .90, .875, (.2, .2, .2))
        for k in range(5):
            y = .74 - .13 * k
            words(.14, rng.uniform(.45, .62), y, .012)
            for a, b, c, d in ((.74, y - .012, .81, y - .009), (.74, y + .038, .81, y + .041), (.74, y - .012, .744, y + .041), (.806, y - .012, .81, y + .041)):
                block(a, b, c, d, (.2, .2, .2))
    else:
        for k in range(6):
            block(.12, .30 + .10 * k, .88, .3015 + .10 * k, (.75, .75, .75))
        for k in range(8):
            tall = .06 + .055 * k * rng.uniform(.8, 1.15)
            block(.15 + .09 * k, .30, .205 + .09 * k, .30 + tall, (.20, .42, .58) if k % 2 else (.80, .47, .20))
        words(.12, .60, .90, .016)
        for k in range(6):
            words(.12, .88, .24 - k * .026)
    return page


def printed(kind: str = "letter", seed: int = 0) -> Any:
    name = f"Printed {kind} {seed}"
    image = bpy.data.images.get(name) or raster(name, _print(kind, seed), data=False)
    return paper(image=image)


def sheet(kind: str = "letter", *, size: tuple[float, float] = (.210, .297), curl: float = .006, at: Point = (0, 0, 0), turn: float = 0.,
          parent: Any = None, seed: int = 0) -> Any:
    """One printed page lying face up. Two corners lift by `curl` metres. The top of the page is +Y."""
    points, uvs = _sheet_points(size, curl, seed)
    build = Build()
    build.grid(points, 9, printed(kind, seed % 3) if kind else paper(), uvs)
    return build.done("Paper sheet", parent, at, turn)


def _sheet_points(size: tuple[float, float], curl: float, seed: int, z: float = .0004) -> tuple[list[Point], list[Point]]:
    rng, points, uvs = _seed("sheet", seed), [], []
    a, b, bow = rng.uniform(.4, 1.), rng.uniform(.2, .8), rng.uniform(-.15, .35)
    for j in range(13):
        for i in range(9):
            u, v = i / 8, j / 12
            lift = curl * (a * (u * v) ** 5 + b * ((1 - u) * (1 - v)) ** 5 + max(0., bow) * (2 * u - 1) ** 2)
            points.append(((u - .5) * size[0], (v - .5) * size[1], z + lift))
            uvs.append((u, v))
    return points, uvs


def paper_stack(count: int = 24, *, kind: str = "letter", at: Point = (0, 0, 0), turn: float = 0., parent: Any = None, untidy: float = 1.,
                seed: int = 0) -> Any:
    """A pile of pages with ragged edges; only the top ones are printed. Each sheet adds .25 mm."""
    build, rng, blank = Build(), _seed("stack", count, seed), paper()
    for k in range(count):
        build.frame = Matrix.Translation((rng.gauss(0, .0016) * untidy, rng.gauss(0, .0018) * untidy, .00025 * k)) @ Matrix.Rotation(
            rng.gauss(0, .011) * untidy, 4, "Z")
        last = k > count - 3
        points, uvs = _sheet_points((.210, .297), .004 * untidy if last else .0003, seed + k)
        build.grid(points, 9, printed(kind, seed % 3) if last and kind else blank, uvs)
    build.frame = Matrix()
    return build.done("Paper stack", parent, at, turn)


def folder(color: RGB = (.52, .34, .15), *, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None, tab: bool = True) -> Any:
    """A closed card folder with a few pages showing."""
    root = empty("Card folder", at, parent, turn)
    build, card = Build(), paper(color)
    build.box((0, 0, .0006), (.235, .315, .0007), card, bevel=0.)
    build.box((.002, -.004, .0052), (.233, .306, .0007), card, bevel=0., turn=Matrix.Rotation(.010, 3, "Y"))
    if tab:
        build.box((-.05, .163, .0008), (.075, .018, .0007), card, bevel=0.)
    build.done("Folder card", root)
    paper_stack(12, at=(.006, .002, .0012), parent=root, seed=5)
    return root


def book(size: Point = (.15, .035, .22), color: RGB = (.10, .025, .022), *, build: Build | None = None, at: Point = (0, 0, 0), lean: float = 0.) -> Build:
    """A cloth-bound book standing on its lower edge with its rounded spine to -Y. `size` is depth, thickness, height."""
    deep, thick, tall = size
    build = build or Build()
    keep = build.frame
    build.frame = keep @ Matrix.Translation(at) @ Matrix.Rotation(lean, 4, "Y")
    skin = scanned("rough_linen", f"Book cloth {color}", dye=color, rough=(.25, .95), relief=.4, worn=tuple(min(1., c * 1.8 + .06) for c in color))
    page = lacquer((.66, .60, .47), rough=.85, name="Page edges")
    board, square = .0026, .003
    for side in (-1, 1):
        build.box((side * (thick / 2 - board / 2), deep / 2 + .003, tall / 2), (board, deep - .006, tall), skin, bevel=.0009)
    build.box((0, deep / 2 + .002, tall / 2), (thick - 2 * board, deep - 2 * square, tall - 2 * square), page, bevel=.0004)
    points, uvs = [], []
    for z in (0., tall):
        for i in range(13):
            a = pi * i / 12
            points.append((-thick / 2 * cos(a), .004 - .0065 * sin(a), z))
            uvs.append((thick * i / 12, z))
    build.grid(points, 13, skin, uvs)
    gilt = gold()
    for z in (.12, .15, .70, .86, .89):
        for half in ((-.92, .92),):
            bar = [(half[0] * thick / 2 + (half[1] - half[0]) * thick / 2 * i / 10) for i in range(11)]
            row = [(x, .004 - .0067 * sin(math_acos(-x / (thick / 2))), 0) for x in bar]
            build.grid([(x, y, tall * z + dz) for dz in (0, .0011) for x, y, _ in row], 11, gilt, [(i, dz) for dz in (0, 1) for i in range(11)])
    build.frame = keep
    return build


def math_acos(x: float) -> float:
    return atan2((max(0., 1 - x * x)) ** .5, x)


def book_row(width: float, *, at: Point = (0, 0, 0), turn: float = 0., parent: Any = None, seed: int = 0) -> Any:
    """Mixed bound volumes filling `width` along X from the left, the last one leaning."""
    rng, build, x = _seed("books", width, seed), Build(), -width / 2
    dyes = ((.13, .020, .018), (.018, .045, .085), (.025, .075, .040), (.20, .125, .045), (.055, .030, .018), (.26, .22, .15), (.04, .04, .045))
    while x < width / 2 - .05:
        thick, tall = rng.uniform(.018, .048), rng.uniform(.185, .255)
        last = x + thick > width / 2 - .075
        book((rng.uniform(.125, .165), thick, tall), rng.choice(dyes), build=build, at=(x + thick / 2, rng.uniform(0, .012), 0),
             lean=-.13 if last else 0.)
        x += thick + .0008
    return build.done("Row of books", parent, at, turn)


# Flags and trophies -------------------------------------------------------------------------------------------


class Flag:
    """Cloth on a hoist along Z at x = 0 that flies towards +X. Call `wave(seconds)` from pose."""

    def __init__(self, width: float = .30, height: float = .20, mat: Any = None, *, at: Point = (0, 0, 0), parent: Any = None,
                 pennant: bool = False, wind: float = 1., phase: float = 0.) -> None:
        self.width, self.height, self.pennant, self.wind, self.phase = width, height, pennant, wind, phase
        self.columns, self.rows = 40, 21
        uvs = [(i / (self.columns - 1) * width, j / (self.rows - 1) * height) for j in range(self.rows) for i in range(self.columns)]
        build = Build()
        build.grid(self._points(0.), self.columns, mat or cloth("jacquard", (.60, .30, .02)), uvs)
        self.obj = build.done("Flag cloth", parent, at)
        thick: Any = self.obj.modifiers.new("Cloth weight", "SOLIDIFY")
        thick.thickness = .0006

    def _points(self, t: float) -> list[Point]:
        points = []
        speed = 5.2 + 2.2 * self.wind
        for j in range(self.rows):
            v = j / (self.rows - 1) - .5
            for i in range(self.columns):
                u = i / (self.columns - 1)
                taper = 1 - (.98 if self.pennant else 0.) * u
                a = 7.4 * u - speed * t + .9 * v + self.phase
                sway = u ** .85 * (sin(a) + .34 * sin(1.9 * a + 2.1 * v + .7) + .12 * sin(4.3 * a - 3 * v))
                y = .105 * self.width * self.wind * sway
                # Folds shorten the fly and slack cloth sags away from the hoist.
                x = self.width * (u - .045 * self.wind * u * (1 + .5 * cos(2 * a)))
                sag = .16 * self.width * u ** 1.6 * max(0., 1.25 - self.wind) + .012 * self.width * u * sin(a * .7)
                points.append((x, y, (v * taper + .5) * self.height - sag))
        return points

    def wave(self, t: float) -> None:
        mesh = self.obj.data
        mesh.vertices.foreach_set("co", [c for p in self._points(t) for c in p])
        mesh.update()


def gem(color: RGB) -> Any:
    """A polished stone: saturated body colour under a hard bright surface."""
    name = f"Gem {color}"
    if found := _cached(name):
        return found
    s = Shader(name)
    depth = s.span(s.add("LayerWeight", out="Facing", Blend=.4), 0., .9)
    return s.shade(Base_Color=s.mix(depth, color, tuple(c * .18 for c in color)), Roughness=.03, IOR=1.76, Transmission_Weight=.35,
                   Coat_Weight=1., Coat_Roughness=.01)


_FLEURON = ((0, -.004), (.0125, -.004), (.0125, .004), (.0075, .011), (.0060, .019), (.0090, .021), (.0165, .0165), (.0235, .0185), (.0275, .0255),
            (.0265, .0335), (.0205, .0385), (.0140, .0365), (.0125, .0310), (.0165, .0285), (.0150, .0255), (.0100, .0280), (.0085, .0350),
            (.0115, .0430), (.0110, .0510), (.0065, .0590), (0, .0660))


def crown(*, radius: float = .098, at: Point = (0, 0, 0), parent: Any = None, points: int = 8, cap: bool = True) -> Any:
    """An open gold crown to wear: jewelled band, eight fleurons with pearls, velvet cap. The origin is the rim's centre."""
    root = empty("Crown", at, parent)
    metal, build = gold(), Build()
    r = radius
    build.lathe((0, 0, 0), [(r - .003, .0005), (r - .0005, 0), (r + .0035, .0008), (r + .0046, .0032), (r + .0035, .0056), (r + .0012, .0068),
                            (r + .0008, .0100), (r + .0010, .0330), (r + .0014, .0362), (r + .0036, .0374), (r + .0047, .0398), (r + .0036, .0422),
                            (r + .0004, .0434), (r - .0020, .0430), (r - .0024, .0380), (r - .0024, .0040), (r - .003, .0005)], metal, segments=160, sharp=1.0)
    beads = 96
    for z in (.0092, .0338):
        for k in range(beads):
            a = tau * k / beads
            build.lathe((cos(a) * (r + .0016), sin(a) * (r + .0016), z - .0016), [(0, 0), (.0013, .0005), (.0018, .0016), (.0013, .0027), (0, .0032)], metal,
                        segments=8, sharp=4.)
    stones = (gem((.42, .006, .018)), gem((.010, .20, .070)), gem((.012, .045, .36)))
    pearl = porcelain((.84, .79, .70))
    for k in range(points):
        a = tau * k / points
        for shift, half, mat in ((0., .0085, stones[k % 3]), (.5, .0052, pearl)):
            b = a + tau * shift / points
            facing = Matrix.Rotation(b, 4, "Z") @ Matrix.Translation((r + .0008, 0, .0215)) @ Matrix.Rotation(pi / 2, 4, "Y")
            build.frame = facing @ Matrix.Diagonal((1. if shift else .82, 1., 1., 1.))
            build.lathe((0, 0, 0), [(half * 1.28, 0), (half * 1.26, .0014), (half * 1.10, .0024), (half * 1.02, .0018)], metal, segments=36)
            dome = [(half * 1.03 * cos(t), half * (.95 if shift else .60) * sin(t) + .0012) for t in (pi / 2 * i / 9 for i in range(10))]
            build.lathe((0, 0, 0), dome, mat, segments=36, sharp=4.)
            for c in range(4):
                g = tau * (c + .5) / 4
                build.lathe((half * 1.04 * cos(g), half * 1.04 * sin(g), .0016), [(.0013, 0), (.0011, .0018), (0, .0026)], metal, segments=8)
    build.frame = Matrix()
    build.done("Jewelled band", root)
    big = _fleuron(1., r)
    small = _fleuron(.62, r)
    for k in range(points * 2):
        a = tau * k / (points * 2)
        data = small if k % 2 else big
        obj: Any = bpy.data.objects.new("Crown fleuron", data)
        scene: Any = bpy.context.scene
        scene.collection.objects.link(obj)
        obj.parent, obj.rotation_euler.z = root, a
        tall = .0415 + .066 * (.62 if k % 2 else 1.)
        tip = Build()
        lean = .22 * (tall - .042) ** 1.3
        tip.lathe(((r + lean) * cos(a), (r + lean) * sin(a), tall - .001), [(0, 0), (.0030, .0010), (.0044, .0044), (.0030, .0078), (0, .0088)],
                  metal if k % 2 else pearl, segments=20, sharp=4.)
        tip.done("Crown pearl", root)
    if cap:
        velvet, sag = Build(), []
        uvs = []
        for j in range(15):
            t = j / 14
            for i in range(97):
                a = tau * i / 96
                fold = 1 + .035 * cos(points * a) * sin(pi * t) + .012 * cos(3 * a + 1) * t
                sag.append(((r - .0035) * (1 - t ** 2.6) * fold * cos(a), (r - .0035) * (1 - t ** 2.6) * fold * sin(a),
                            .016 + .052 * sin(pi / 2 * t) ** .8 * (1 + .06 * cos(points * a) * (1 - t)) - .010 * t ** 5))
                uvs.append((a * .1, t * .15))
        velvet.grid(sag, 97, cloth("velvet", (.23, .008, .024)), uvs)
        velvet.done("Velvet cap", root)
    return root


def _fleuron(scale: float, radius: float) -> Any:
    """One gold leaf of the crown, cut from sheet with rounded edges, bent to the band and leaning out."""
    name = f"Fleuron {scale} {radius}"
    if found := bpy.data.meshes.get(name):
        return found
    curve: Any = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.fill_mode, curve.resolution_u = "2D", "BOTH", 5
    curve.extrude, curve.bevel_depth, curve.bevel_resolution, curve.offset = .0007, .0011, 3, -.0011
    outline = [*_FLEURON, *((-x, z) for x, z in _FLEURON[-2:0:-1])]
    line = curve.splines.new("BEZIER")
    line.bezier_points.add(len(outline) - 1)
    for point, (x, z) in zip(line.bezier_points, outline, strict=True):
        point.co = (x * scale, z * scale, 0)
        point.handle_left_type = point.handle_right_type = "AUTO"
    line.use_cyclic_u = True
    holder: Any = bpy.data.objects.new(name, curve)
    mesh = bpy.data.meshes.new_from_object(holder)
    bpy.data.objects.remove(holder)
    bpy.data.curves.remove(curve)
    for vertex in mesh.vertices:
        across, z, out = vertex.co
        # A central rib and dished lobes catch light that a flat plate would not.
        relief = .0016 * exp(-(across / (.0030 * scale)) ** 2) + .0010 * sin(min(1., abs(across) / (.026 * scale)) * pi)
        r = radius + .0010 + out + (relief if out > 0 else 0.) + .22 * max(0., z) ** 1.3
        a = across / radius
        vertex.co = (r * cos(a), r * sin(a), .0415 + z)
    mesh.materials.clear()
    mesh.materials.append(gold())
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=radians(50))
    mesh.name = name
    return mesh


def trophy_cup(height: float = .28, *, at: Point = (0, 0, 0), parent: Any = None, metal: Any = None) -> Any:
    """A two-handled prize cup on a black plinth."""
    root = empty("Trophy cup", at, parent)
    build, metal, h = Build(), metal or silver(), height
    base = [(.0, 0), (.19, 0), (.19, .012), (.175, .020), (.170, .13), (.180, .14), (.180, .155), (0, .155)]
    build.lathe((0, 0, 0), [(r * h, z * h) for r, z in base], lacquer((.014, .012, .011), rough=.16), segments=64)
    cup = [(.150, .155), (.150, .170), (.115, .190), (.055, .215), (.034, .245), (.030, .290), (.046, .310), (.046, .325), (.034, .340), (.070, .365), (.150, .420),
           (.205, .510), (.225, .620), (.222, .760), (.235, .870), (.262, .955), (.268, .985), (.262, .990), (.254, .985), (.226, .870), (.213, .760), (.215, .620),
           (.195, .512), (.140, .430), (0, .390)]
    build.lathe((0, 0, 0), [(r * h, z * h) for r, z in cup], metal, segments=96, sharp=1.)
    for side in (-1, 1):
        path = [(side * h * x, 0, h * z) for x, z in ((.215, .840), (.270, .900), (.340, .895), (.385, .820), (.375, .710), (.310, .610), (.235, .540), (.200, .500))]
        build.tube(path, [h * w for w in (.014, .016, .018, .018, .018, .017, .015, .012)], metal, sides=16)
    build.done("Prize cup", root)
    return root
