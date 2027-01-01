"""Tents, camp kit, beach furniture, luggage and invented money for the films.

Units are metres and Z is up. Builders return collections outside the scene, standing on z = 0; put copies in
with `cinema_shapes.place(collection, at, turn)`.

    parasol(colors), lounger(back), deckchair(colors), towel(colors)      heads and backs point to +Y
    tent(kind, color)     "ridge" (open front), "canvas" (closed), "bell" or "dome"; the opening faces -Y
    air_bed(), rucksack(), lantern(), camp_kitchen(), comic_book()
    suitcase(color), room_key(number), dumbbell(), banner(length)
    coin(), banknote(), coin_heap(points)                                 ten and fifty palms

A coin lies flat with the number up. `coin_heap` spreads any number of coins as cheap instances.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from math import cos, exp, pi, sin, tau
from typing import Any

import numpy as np
from cinema_shapes import (
    ASSETS,
    HALF,
    Color,
    Shape,
    Vector,
    _node,
    arc,
    asset,
    bpy,
    cached,
    frame,
    lettering,
    math,
    metal,
    mix,
    new_material,
    noise,
    paint,
    place,
    prop,
    rope,
    sag,
    shade,
    spread,
    surface,
)

IVORY: Color = (.72, .67, .55)
RED: Color = (.52, .045, .03)
BEECH: Color = (.42, .25, .12)


def cloth(color: Color, *, through: float = .3, size: float = 0., bump: float = 1.) -> Any:
    return surface("rough_linen", color, through=through, vary=.03, size=size, bump=bump, sheen=.1, rough=.9)


def wood(color: Color = BEECH, rough: float = .5) -> Any:
    return surface("wood_table_worn", color, rough=rough, vary=.14, detail=.7)


def cushion(s: Shape, mat: Any, half: Sequence[float], *, power: float = 3.2, wrinkle: float = .008,
            cells: int = 18, tone: float | None = None) -> None:
    """Closed stuffed shape around the frame origin: a superellipsoid with small creases and seams at its edges."""
    tone = s.rng.random() if tone is None else tone
    size = np.asarray(half, float)
    # Seven plane waves in random directions, 5 to 16 cm long, read as slack cloth and match across the seams.
    waves = [(np.array([s.rng.gauss(0, 1) for _ in range(3)]), tau/s.rng.uniform(.05, .16), s.rng.uniform(0, tau)) for _ in range(7)]
    for axis in range(3):
        b, c = (axis+1) % 3, (axis+2) % 3
        counts = [max(6, round(cells*min(1.6, size[k]/size.max()*1.6))) for k in (b, c)]
        for sign in (-1, 1):
            u, v = np.meshgrid(np.sin(np.linspace(-HALF, HALF, counts[0]+1)), np.sin(np.linspace(-HALF, HALF, counts[1]+1)))
            p = np.empty((*u.shape, 3))
            p[..., axis], p[..., b], p[..., c] = sign, u*sign, v
            p /= (np.abs(p)**power).sum(-1, keepdims=True)**(1/power)
            fold = sum(np.sin((p*size) @ (way/np.linalg.norm(way))*pitch+phase) for way, pitch, phase in waves)/2.2
            rim = 1-np.maximum(np.abs(u), np.abs(v))**6*.8
            s.sheet(mat, p*(size+(wrinkle*fold*rim)[..., None]), tone=tone)


# Beach


def parasol(colors: Sequence[Color] = (RED, IVORY), radius: float = 1.25, height: float = 2.35, tilt: float = .16) -> Any:
    """Eight-rib sunshade with a scalloped valance, leaning to -Y on a two-part beech pole."""
    out = asset("Parasol")
    s = Shape(11)
    cloths = [cloth(c, through=.42) for c in colors]
    pole, steel = wood(), metal((.6, .6, .58), .3)
    joint = height-.62
    s.lathe(pole, [(.019, 0), (.019, joint)], 20)
    s.lathe(steel, [(.024, joint-.10), (.024, joint+.03)], 20)
    with s.at(frame((0, 0, joint), tilt=tilt)):
        s.lathe(pole, [(.016, 0), (.016, .74), (.0, .76)], 20)
        peak, drop, panels = .72, .40, 8
        t = np.linspace(.02, 1, 14)[:, None]
        for i in range(panels):
            a = (i+np.linspace(0, 1, 13))*tau/panels
            slack = np.sin(np.linspace(0, pi, 13))
            r = radius*t*(1-.045*slack*t)
            z = peak-drop*t**1.75-.045*slack*t**1.5
            grid = np.stack((r*np.cos(a), r*np.sin(a), np.broadcast_to(z, r.shape)), -1)
            mat = cloths[i % len(cloths)]
            s.sheet(mat, grid[::-1], tone=.5)
            # The valance hangs from the hem and ends in one scallop per half panel.
            w = np.linspace(0, 1, 5)[:, None]
            fall = .10+.055*np.abs(np.sin(np.linspace(0, tau, 13)))
            hem = grid[-1]
            skirt = np.stack((hem[None, :, 0]*(1+.012*w*np.sin(a*9)), hem[None, :, 1]*(1+.012*w*np.cos(a*7)), hem[None, :, 2]-w*fall), -1)
            s.sheet(mat, skirt[::-1], tone=.5)
            rib = [(radius*u*cos(i*tau/panels), radius*u*sin(i*tau/panels), peak-drop*u**1.75-.012) for u in np.linspace(.02, 1.01, 12)]
            s.tube(steel, rib, .0032, 6)
            s.tube(steel, [(.02*cos(i*tau/panels), .02*sin(i*tau/panels), .28), rib[6]], .0026, 6)
        s.lathe(steel, [(.028, .25), (.028, .30)], 16)
        s.lathe(pole, [(.012, .74), (.026, .765), (.018, .80), (0, .82)], 16)
    s.build("Parasol", out)
    return out


def lounger(back: float = .55, *, pad: Color | None = IVORY, roll: Color | None = (.05, .24, .34)) -> Any:
    """Slatted teak sunbed, 1.95 m long, head at +Y; `back` is the backrest angle in radians."""
    out = asset("Lounger")
    s = Shape(12)
    teak = wood((.36, .20, .095), .55)
    wide, seat, hinge, length = .62, .31, .22, .80
    for x in (-wide/2, wide/2-.035):
        s.box(teak, (x, -.98, seat-.075), (x+.035, .98, seat), bevel=.006)
        for y in (-.80, .74):
            s.box(teak, (x-.002, y, 0), (x+.038, y+.055, seat-.02), bevel=.006, grain=2)
    for y in np.arange(-.96, hinge-.03, .076):
        s.box(teak, (-wide/2, y, seat), (wide/2, y+.058, seat+.018), bevel=.005)
    with s.at(frame((0, hinge, seat+.004), tilt=back)):
        for x in (-wide/2+.04, wide/2-.075):
            s.box(teak, (x, 0, -.03), (x+.035, length, 0), bevel=.005)
        for y in np.arange(.02, length-.03, .076):
            s.box(teak, (-wide/2, y, 0), (wide/2, y+.058, .018), bevel=.005)
    for x in (-wide/2+.1, wide/2-.13):
        s.beam(teak, (x, hinge+.55*cos(back)*.95, seat+.5*sin(back)), (x, hinge+.62, seat-.05), .028, bevel=.005)
    if pad:
        fabric = cloth(pad, through=0.)
        with s.at(frame((0, (-.96+hinge)/2, seat+.055))):
            cushion(s, fabric, (.295, (hinge+.96)/2, .037), power=7., wrinkle=.0035, tone=.5)
        with s.at(frame((0, hinge, seat+.02), tilt=back) @ frame((0, length/2, .037))):
            cushion(s, fabric, (.295, length/2, .036), power=7., wrinkle=.0035, tone=.5)
    if roll:
        terry = surface("terry_cloth", roll, sheen=.5, vary=.02)
        turns = np.linspace(0, 3.2*tau, 90)
        r = .012+.075*turns/turns[-1]
        x = np.linspace(-.24, .24, 9)
        grid = np.stack(np.broadcast_arrays(x[None], (r*np.cos(turns))[:, None], (r*np.sin(turns))[:, None]), -1)
        with s.at(frame((0, -.66, seat+.17 if pad else seat+.10))):
            s.sheet(terry, grid, thick=.006)
    s.build("Lounger", out)
    return out


def _stripes(name: str, colors: Sequence[Color], width: float, through: float = .2) -> Any:
    """Woven cloth with stripes of `width` metres across U."""
    base = cloth(colors[0], through=through)

    def make(label: str) -> Any:
        mat = base.copy()
        mat.name = label
        tree = mat.node_tree
        uv = _node(tree, "SeparateXYZ", i0=_node(tree, "UVMap", uv_map="metres").outputs[0]).outputs[0]
        step = math(tree, "FLOORED_MODULO", math(tree, "DIVIDE", uv, width), len(colors))
        ramp = _node(tree, "ValToRGB", i0=math(tree, "DIVIDE", step, len(colors)))
        ramp.color_ramp.interpolation = "CONSTANT"
        for i, color in enumerate(colors):
            stop = ramp.color_ramp.elements[0] if not i else ramp.color_ramp.elements.new(i/len(colors))
            stop.position, stop.color = i/len(colors), (*color, 1)
        ramp.color_ramp.elements.remove(ramp.color_ramp.elements[-1])
        # The stripe replaces the flat dye wherever the weave multiplied it in.
        for node in [n for n in tree.nodes if n.type == "MIX_RGB"]:
            for slot in node.inputs[1:3]:
                if not slot.is_linked and np.allclose(tuple(slot.default_value)[:3], colors[0], atol=1e-4):
                    tree.links.new(ramp.outputs[0], slot)
        return mat

    return cached(f"stripes {name}|{tuple(colors)}|{width}|{through}", make)


def deckchair(colors: Sequence[Color] = (RED, IVORY)) -> Any:
    """Folding beech deckchair with a sagging striped sling. The sitter faces -Y."""
    out = asset("Deckchair")
    s = Shape(13)
    beech, steel = wood(BEECH, .45), metal((.6, .6, .58), .3)
    top, foot, low = Vector((0, .62, .98)), Vector((0, -.42, .02)), Vector((0, -.52, .36))
    for x in (-.27, .27):
        s.beam(beech, (x, foot.y, foot.z), (x, top.y, top.z), .028, .042, bevel=.007)
        side = x*.86
        s.beam(beech, (side, .52, .02), (side, low.y, low.z), .026, .042, bevel=.007)
        s.beam(beech, (x*1.09, .12, .02+.28), (x*1.09, .66, .34), .022, .035, bevel=.006)
        s.tube(steel, [(x*1.12, .05, .445), (x*.8, .05, .445)], .005, 8)
    for p in (top, foot, low, Vector((0, .52, .02))):
        s.tube(beech, [(-.29, p.y, p.z), (.29, p.y, p.z)], .014, 14)
    t = np.linspace(0, 1, 32)
    path = np.array([top.lerp(low, float(v)) for v in t])
    path[:, 2] -= .27*np.sin(pi*t**.82)
    path[:, 1] += .05*np.sin(pi*t)
    x = np.linspace(-.225, .225, 19)
    dip = .022*(1-(x/.225)**2)
    grid = np.stack((np.broadcast_to(x, (32, 19)), np.broadcast_to(path[:, 1:2], (32, 19)), path[:, 2:]-dip*np.sin(pi*t)[:, None]), -1)
    run = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
    uv = np.stack(np.broadcast_arrays(x[None]+.225, run[:, None]), -1)
    s.sheet(_stripes("sling", colors, .05), grid[::-1], uv=uv[::-1], thick=.0015, tone=.5)
    s.build("Deckchair", out)
    return out


def towel(colors: Sequence[Color] = (RED, IVORY), length: float = 1.75, width: float = .85, *, seed: int = 1,
          height: Any = None) -> Any:
    """Bath sheet spread on sand with a turned corner. `height(x, y)` is the ground under it."""
    out = asset("Beach towel")
    s = Shape(seed)
    base = surface("terry_cloth", colors[0], sheen=.5, vary=0.)
    if len(colors) > 1:
        striped = _stripes("terry", colors, .105, 0.)
        base = striped
    x, y = np.meshgrid(np.linspace(-width/2, width/2, 46), np.linspace(-length/2, length/2, 90))
    k = seed*1.7
    z = .010+.006*np.sin(x*9+y*2.3+k)*np.sin(y*3.1+k)+.004*np.sin(x*21-y*13+k)+.004*np.abs(np.sin(y*6+x*3+k))**4
    if height:
        z = z+np.vectorize(height)(x, y)
    curl = np.clip((x/width+y/length)-.86, 0, 1)
    z = z+curl*.42
    grid = np.stack((x-curl*.55+.010*np.sin(y*7+k), y-curl*.6+.012*np.sin(x*8+k), z), -1)
    s.sheet(base, grid, uv=np.stack((y+length/2, x), -1), thick=.006, tone=.5)
    for end in (0, -1):
        for a in grid[end][::1]:
            for j in range(2):
                dx = s.rng.uniform(-.008, .008)
                sign = -1 if end == 0 else 1
                s.tube(cloth(IVORY, through=0.), [(a[0]+dx+j*.008, a[1], a[2]-.002), (a[0]+dx*2+j*.008, a[1]+sign*.022, a[2]-.006)], .0012, 5, caps=False)
    s.build("Beach towel", out)
    return out


# Camp


def _pull(points: Any, anchors: Sequence[Any], normal: Any, strength: float = .010) -> Any:
    """Creases that fan out from the places where a sheet is tied down."""
    p = np.asarray(points, float)
    total = np.zeros(p.shape[:-1])
    for i, anchor in enumerate(anchors):
        d = p-np.asarray(anchor, float)
        reach = np.linalg.norm(d, axis=-1)
        a = np.arctan2(d[..., 2]*1.3, d[..., 1]+.7*d[..., 0])
        total += np.sin(a*17+i*2.1)*np.exp(-reach/.42)*np.minimum(1., reach/.10)
    return p+(strength*total)[..., None]*np.asarray(normal, float)


def _guy(s: Shape, cord: Any, steel: Any, start: Any, peg: Any, laid: bool) -> None:
    a, b = Vector(start), Vector(peg)
    if laid:
        rope(s, cord, sag(a, b+Vector((0, 0, .06)), .025, 14), .0028, sides=5)
    else:
        s.tube(cord, sag(a, b+Vector((0, 0, .06)), .025, 8), .0028, 5)
    out = (b-a).normalized()
    s.tube(steel, [b+Vector((0, 0, .085)), b-Vector((out.x*.06, out.y*.06, .12))], .004, 8)
    s.tube(steel, [b+Vector((0, 0, .085)), b+Vector((-out.x*.02, -out.y*.02, .098)), b+Vector((-out.x*.035, -out.y*.035, .075))], .0035, 8)
    slide = a.lerp(b, .68)-Vector((0, 0, .022))
    s.box(wood(), slide-Vector((.007, .022, .005)), slide+Vector((.007, .022, .005)), bevel=.002)


def tent(kind: str = "ridge", color: Color = (.30, .33, .13), trim: Color = (.55, .47, .30), *, seed: int = 1, near: bool = True, laid: bool = True) -> Any:
    """Canvas or nylon tent with poles, creases, hems, guy ropes and pegs. The ridge tent is 2.2 x 2.6 m, 1.5 m high.

    Ropes `laid` from three strands make up nine tenths of the mesh. Beyond 4 m they are a pixel wide, so turn them off there.
    """
    out = asset(f"Tent {kind}")
    s = Shape(seed)
    if kind in {"ridge", "canvas"}:
        _ridge_tent(s, color, trim, kind == "ridge", near, laid)
    elif kind == "bell":
        _bell_tent(s, color, trim, near, laid)
    elif kind == "dome":
        _dome_tent(s, color, trim, laid)
    else:
        raise ValueError(f"No tent {kind}")
    s.build(f"Tent {kind}", out)
    return out


def _ridge_tent(s: Shape, color: Color, trim: Color, is_open: bool, near: bool, laid: bool) -> None:
    canvas, hem = cloth(color, through=.34), cloth(trim, through=0.)
    cord, steel, ash = paint((.60, .56, .46), .9), metal((.48, .48, .46), .4), wood((.40, .25, .12), .6)
    front, back, half, ridge, wall = -1.30, 1.30, 1.10, 1.50, .16
    u, v = np.meshgrid(np.linspace(0, 1, 50 if near else 12), np.linspace(0, 1, 40 if near else 10))
    for side in (-1, 1):
        y = front+(back-front)*u
        dip = .035*np.sin(pi*u)
        x = side*half*v
        z = ridge-dip*(1-v)-(ridge-wall)*v
        belly = .050*np.sin(pi*v)*(1+.45*np.sin(pi*u))
        normal = np.array((side*(ridge-wall), 0, half))/np.hypot(ridge-wall, half)
        grid = np.stack((x, y, z), -1)-belly[..., None]*normal
        ties = [(side*half, front, wall), (side*half, 0, wall), (side*half, back, wall), (0, front, ridge), (0, back, ridge)]
        grid = _pull(grid, ties, normal)
        uv = np.stack((y, v*1.75), -1)
        flip = slice(None, None, side)
        s.sheet(canvas, grid[:, flip], uv=uv[:, flip], tone=.5)
        # Low side wall, loose at the ground.
        w = np.linspace(0, 1, 6)[:, None]
        foot = grid[-1]
        skirt = np.stack((foot[None, :, 0]+side*(.03*w+.012*w*np.sin(foot[None, :, 1]*14)), np.broadcast_to(foot[None, :, 1], (6, foot.shape[0])), foot[None, :, 2]*(1-w)+.004), -1)
        s.sheet(canvas, skirt[:, flip], tone=.5)
        s.tube(hem, foot+(0, 0, .002), .006, 6)
        for edge in (0, -1):
            s.tube(hem, grid[:, edge], .007, 6)
        for seam in (.34, .67):
            line = grid[:, int(seam*(grid.shape[1]-1))]+normal*.0015
            s.tube(hem, line, .0022, 5)
        for t in (0., .5, 1.):
            at = Vector((side*half, front+(back-front)*t, wall))
            _guy(s, cord, steel, at, (side*(half+.62), at.y+(t-.5)*.35, 0), laid)
        if is_open:
            # Flap gathered to the side and tied half way down.
            t = np.linspace(0, 1, 30)
            c = np.linspace(0, 1, 26)
            rows = []
            for r in t:
                edge = np.array((side*half*r, front-.004, ridge-(ridge-wall)*r))
                full = (.05+.30*r)*(1-.72*exp(-((r-.56)/.13)**2))
                fold = .034*(.4+r)*np.sin(c*tau*2.6+1.3*np.sin(c*5+side)+r*2)*(1-.6*exp(-((r-.56)/.1)**2))
                rows.append(np.stack((edge[0]-side*full*c, edge[1]-.02-np.abs(fold)-.03*c, np.full_like(c, edge[2])-.10*c*r), -1))
            s.sheet(canvas, np.array(rows)[:, ::-side], tone=.5)
            r = .56
            s.tube(hem, arc((side*(half*r-.06), front-.03, ridge-(ridge-wall)*r), .062, 0, tau, 14, "XZ"), .006, 6)
        else:
            rows = []
            for r in np.linspace(0, 1, 24):
                c = np.linspace(0, 1, 16)
                rows.append(np.stack((side*half*r*c, front-.012*np.sin(c*9+r*5)*r-.01*(side > 0), np.full_like(c, ridge-(ridge-.01)*r)), -1))
            s.sheet(canvas, np.array(rows)[:, ::side], tone=.5)
        rows = []
        for r in np.linspace(0, 1, 20):
            c = np.linspace(0, 1, 14)
            rows.append(np.stack((side*half*r*c, back+.02*np.sin(pi*r)*np.sin(pi*c), np.full_like(c, ridge-(ridge-.01)*r)), -1))
        s.sheet(canvas, np.array(rows)[:, ::-side], tone=.5)
    for y, away in ((front, -1), (back, 1)):
        if is_open:
            # Crossed poles leave the doorway clear.
            for x in (-1, 1):
                s.tube(ash, [(x*(half-.04), y+away*(-.02+.018*x), 0), (-x*.07, y+away*(-.02+.018*x), ridge+.13)], .015, 14)
        else:
            s.tube(ash, [(0, y+away*-.02, 0), (0, y+away*-.02, ridge+.07)], .016, 14)
        s.tube(steel, [(0, y-away*.02, ridge+.06), (0, y-away*.02, ridge+.12)], .004, 8)
        # Wide enough apart to keep the doorway free of rope.
        for x in (-1.35, 1.35):
            _guy(s, cord, steel, (0, y, ridge+.08), (x, y+away*1.20, 0), laid)
    s.tube(hem, [(0, front+(back-front)*t, ridge-.035*sin(pi*t)+.003) for t in np.linspace(0, 1, 16)], .010, 8)
    sheet = paint((.07, .10, .11), .55, bump=.004, grain=11)
    x, y = np.meshgrid(np.linspace(-half+.04, half-.04, 30), np.linspace(front+.02, back-.02, 34))
    s.sheet(sheet, np.stack((x, y, .012+.006*np.sin(x*11+y*5)*np.sin(y*7)+.05*np.clip(np.abs(x)-half+.12, 0, 1)), -1))


def _bell_tent(s: Shape, color: Color, trim: Color, near: bool, laid: bool) -> None:
    canvas, hem = cloth(color, through=.30), cloth(trim, through=0.)
    cord, steel = paint((.60, .56, .46), .9), metal((.48, .48, .46), .4)
    radius, eave, peak, panels = 2.25, .75, 2.75, 14
    a = np.linspace(0, tau, panels*(10 if near else 4)+1)-HALF
    slack = np.abs(np.sin((a+HALF)*panels/2))
    t = np.linspace(0, 1, 22)[:, None]
    r = .035+(radius-.035)*t*(1-.030*slack*np.sin(pi*t))
    z = peak-(peak-eave)*t**.93-.075*slack*t**2
    uv = np.stack(np.broadcast_arrays(a[None]*1.6, t*3.), -1)
    s.sheet(canvas, np.stack((r*np.cos(a), r*np.sin(a), z), -1)[::-1], uv=uv[::-1], tone=.5)
    # The wall hangs from the eave; two panels at the front are tied back as a doorway.
    door = np.abs((a+HALF+pi) % tau-pi) < tau/panels*.62
    w = np.linspace(0, 1, 8)[:, None]
    eaves = np.stack((r[-1]*np.cos(a), r[-1]*np.sin(a), z[-1]), -1)
    wall = np.stack((eaves[None, :, 0]*(1+.012*np.sin(a*60)*w), eaves[None, :, 1]*(1+.012*np.sin(a*60)*w), eaves[None, :, 2]*(1-w)+.004), -1)
    keep = np.flatnonzero(~door)
    s.sheet(canvas, wall[::-1, keep], tone=.5)
    s.tube(hem, list(eaves), .008, 6, caps=False)
    for i in range(panels):
        b = -HALF+(i+.5)*tau/panels*1.
        s.tube(hem, [(float(q)*cos(b), float(q)*sin(b), float(h)+.004) for q, h in zip(.035+(radius-.035)*t[:, 0], peak-(peak-eave)*t[:, 0]**.93, strict=True)], .0045, 5)
        c = -HALF+i*tau/panels
        _guy(s, cord, steel, (radius*cos(c), radius*sin(c), eave), ((radius+1.15)*cos(c), (radius+1.15)*sin(c), 0), laid)
    s.lathe(wood(), [(.03, 0), (.03, peak+.05), (.045, peak+.06), (0, peak+.16)], 16)
    s.lathe(cloth((.38, .28, .17), through=0.), [(0, .012), (radius-.05, .012)], 40)


def _dome_tent(s: Shape, color: Color, trim: Color, laid: bool) -> None:
    fly = paint(color, .42, bump=.0012, grain=26, vary=.03)
    second = paint(trim, .42, bump=.0012, grain=26, vary=.03)
    pole, cord, steel = paint((.10, .11, .12), .3, coat=.5), paint((.60, .56, .46), .9), metal((.48, .48, .46), .4)
    half, height = 1.12, 1.18
    a = np.linspace(0, tau, 97)
    t = np.linspace(0, HALF, 24)[:, None]
    slack = np.sin(2*(a-pi/4))**2
    # Square plan at the ground, held out by two crossing poles on the diagonals.
    plan = half*1.30/(np.abs(np.cos(a))**3.4+np.abs(np.sin(a))**3.4)**(1/3.4)
    r = plan*np.sin(t)**.92*(1-.075*slack*np.sin(2*t))
    z = height*np.cos(t)**.90*(1-.06*slack*np.sin(2*t))
    grid = np.stack((r*np.cos(a), r*np.sin(a), np.broadcast_to(z, r.shape)), -1)
    split = 13
    s.sheet(second, grid[:split][::-1], tone=.5)
    s.sheet(fly, grid[split-1:][::-1], tone=.5)
    for b in (pi/4, 3*pi/4):
        line = []
        for q in np.linspace(-HALF, HALF, 40):
            size = half*1.30/(abs(cos(b))**3.4+abs(sin(b))**3.4)**(1/3.4)
            line.append((size*sin(abs(q))**.92*(1 if q > 0 else -1)*cos(b), size*sin(abs(q))**.92*(1 if q > 0 else -1)*sin(b), height*max(0., cos(q))**.90+.012))
        s.tube(pole, line, .0065, 8)
    door = paint(shade(color, .35), .6, bump=.001, grain=30)
    rows = []
    for v in np.linspace(.05, .92, 12):
        width = .46*(1-((v-.05)/.87)**2.4)**.5+.02
        tilt = HALF-v*1.12
        y = -(half*1.30*sin(tilt)**.92)*(1-.075*sin(2*tilt))-.012
        rows.append([(width*c, y+.12*abs(c)**2*width, height*cos(tilt)**.90*(1-.06*sin(2*tilt))) for c in np.linspace(-1, 1, 14)])
    s.sheet(door, np.array(rows), tone=.5)
    for x, y in ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)):
        _guy(s, cord, steel, (x*.62, y*.62, .72), (x*1.5, y*1.5, 0), laid)


def air_bed(colors: Sequence[Color] = (RED, IVORY), width: float = .78, length: float = 1.9, *, pillow: bool = True) -> Any:
    """Ribbed cotton-covered air bed, with an optional pillow at its -Y end; the top of the ribs is at z = .15."""
    out = asset("Air bed")
    s = Shape(14)
    ribs = 7
    pitch = width/ribs
    for i in range(ribs):
        with s.at(frame((-width/2+(i+.5)*pitch, 0, .078))):
            cushion(s, surface("rough_linen", colors[i % len(colors)], rough=.6, vary=.02, size=.2),
                    (pitch*.55, length/2, .073), power=2.7, wrinkle=.0022, cells=26, tone=.5)
    if pillow:
        with s.at(frame((0, -length/2+.18, .17))):
            cushion(s, surface("rough_linen", colors[0], rough=.6, vary=.02, size=.2), (width/2-.02, .17, .055), power=2.8, wrinkle=.004, tone=.5)
    s.build("Air bed", out)
    return out


def rucksack(color: Color = (.33, .105, .018)) -> Any:
    """Canvas rucksack standing with its front to -Y, 0.62 m high with a rolled mat on top."""
    out = asset("Rucksack")
    s = Shape(15)
    canvas, hide = cloth(color, through=0.), surface("brown_leather", (.13, .055, .022), rough=.5)
    brass, mat = metal((.55, .42, .2), .35), cloth((.10, .15, .20), through=0.)
    with s.at(frame((0, 0, .235), tilt=-.10)):
        cushion(s, canvas, (.185, .12, .235), power=3.6, wrinkle=.010, cells=30, tone=.5)
        with s.at(frame((0, -.125, -.06))):
            cushion(s, canvas, (.115, .05, .105), power=3.6, wrinkle=.006, tone=.4)
        for x in (-.215, .215):
            with s.at(frame((x, -.01, -.08))):
                cushion(s, canvas, (.05, .075, .11), power=3.2, wrinkle=.006, tone=.45)
        u, v = np.meshgrid(np.linspace(-1, 1, 24), np.linspace(0, 1, 16))
        flap = np.stack((.180*u, .10-.245*np.sin(v*1.75)*(1-.05*u*u), .245-.17*v**2.4-.03*u*u+.004*np.sin(u*9+v*6)), -1)
        s.sheet(canvas, flap[::-1], thick=.004, tone=.6)
        for x in (-.075, .075):
            s.beam(hide, (x, -.150, .10), (x, -.185, -.03), .024, .004, bevel=.001, up=(0, -1, 0))
            s.tube(brass, [(x-.017, -.178, .015), (x+.017, -.178, .015), (x+.017, -.184, -.012), (x-.017, -.184, -.012), (x-.017, -.178, .015)], .0022, 6)
            s.tube(hide, [(x*1.1, .11, .20), (x*1.5, .19, .10), (x*1.7, .17, -.08), (x*2, .10, -.19)], .010, 8)
        s.tube(hide, arc((0, .10, .235), .045, 0, pi, 10), .007, 8)
    with s.at(frame((-.27, .02, .53), roll=HALF)):
        turns = np.linspace(0, 4.4*tau, 130)
        r = .010+.066*turns/turns[-1]
        x = np.linspace(0, .54, 7)
        s.sheet(mat, np.stack(np.broadcast_arrays((r*np.cos(turns))[:, None], (r*np.sin(turns))[:, None], x[None]), -1), thick=.008, tone=.5)
        for h in (.12, .42):
            s.lathe(hide, [(.0775, h), (.0800, h), (.0800, h+.022), (.0775, h+.022)], 30)
    s.build("Rucksack", out)
    return out


def lantern() -> Any:
    """Storm lantern, about 0.3 m high."""
    return prop("Lantern_01")


def camp_kitchen() -> Any:
    """Gas bottle with a burner and pot, folding stool, thermos and picnic table."""
    out = asset("Camp kitchen")
    place(prop("wooden_picnic_table"), (0, 0, 0), .1, into=out)
    place(prop("small_lpg_tank"), (1.55, -.3, 0), .7, into=out)
    place(prop("pot_enamel_01"), (.22, .3, .746), .8, into=out)
    place(prop("modified_thermos"), (-.35, -.2, .746), 2., into=out)
    place(prop("folding_wooden_stool"), (1.5, .7, 0), .4, into=out)
    return out


def _printed(name: str, rough: float = .55, *, clip: bool = False) -> Any:
    """Paper that carries one of the drawn prints, mapped 0..1."""

    def make(label: str) -> Any:
        mat, tree, shader = new_material(label)
        uv = _node(tree, "UVMap", uv_map="metres").outputs[0]
        image = bpy.data.images.load(str(ASSETS/"prints"/f"{name}.webp"), check_existing=True)
        art = _node(tree, "TexImage", image=image, i_Vector=uv)
        worn = spread(tree, noise(tree, 40., 6), .3, .75, .86, 1.04)
        tree.links.new(_node(tree, "HueSaturation", i_Value=worn, i_Color=art.outputs[0]).outputs[0], shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = rough
        if clip:
            tree.links.new(art.outputs[1], shader.inputs["Alpha"])
        return mat

    return cached(f"print {name}", make)


def comic_book(width: float = .36, height: float = .25) -> Any:
    """Open comic lying on z = 0, its reader at -Y looking to +Y; both pages arch from the fold."""
    out = asset("Comic")
    s = Shape(16)
    u, v = np.meshgrid(np.linspace(-1, 1, 41), np.linspace(-1, 1, 13))
    for k, (gap, mat) in enumerate(((0., _printed("comic")), (.0025, paint((.66, .62, .52), .8)), (.005, paint((.5, .09, .05), .5, coat=.3)))):
        z = .020*np.sin(np.minimum(1., np.abs(u)*1.4)*pi)*(1-.3*np.abs(u))+.008*np.abs(u)*(v+1)*.5+.007-gap
        s.sheet(mat, np.stack((u*width/2*(1+.004*k), v*height/2*(1+.003*k), z), -1), uv=np.stack(((u+1)/2, (v+1)/2), -1), tone=.5, thick=.0004)
    s.build("Comic", out)
    return out


# Luggage


def suitcase(color: Color = (.18, .062, .030), *, sticker: bool = True) -> Any:
    """Worn travel case, 0.58 m long and 0.46 m high, standing with its handle up and a round sticker on -Y."""
    out = asset("Suitcase")

    def dyed(source: Any) -> Any:
        def make(label: str) -> Any:
            mat = source.copy()
            mat.name = label
            tree = mat.node_tree
            shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
            old = shader.inputs["Base Color"].links[0].from_socket
            grey = _node(tree, "RGBToBW", i0=old).outputs[0]
            gain = math(tree, "MINIMUM", math(tree, "DIVIDE", grey, .035), 2.4)
            tree.links.new(mix(tree, .72, old, mix(tree, 1., color, gain, "MULTIPLY")), shader.inputs["Base Color"])
            return mat
        return cached(f"suitcase|{source.name}|{color}", make)

    for source in prop("vintage_suitcase").objects:
        obj = source.copy()
        obj.data = source.data.copy()
        for i, mat in enumerate(obj.data.materials):
            obj.data.materials[i] = dyed(mat)
        # The source is a 0.44 m case with its origin at the handle.
        obj.matrix_world = frame((0, 0, .343*1.32), scale=1.32) @ source.matrix_world
        out.objects.link(obj)
    if sticker:
        corners = [o.matrix_world @ Vector(c) for o in out.objects for c in o.bound_box]
        front, low, high = min(c.y for c in corners), min(c.z for c in corners), max(c.z for c in corners)
        s = Shape(17)
        r = .085
        ring = [(.10+r*cos(a), front-.0012, (low+high)*.47+r*sin(a)) for a in (tau*i/40 for i in range(40))]
        s.quad(_printed("label", .4, clip=True), ring, uv=[(.5+.5*cos(a), .5+.5*sin(a)) for a in (tau*i/40 for i in range(40))])
        s.build("Luggage label", out)
    return out


def room_key(number: str = "12") -> Any:
    """Brass hotel key on a split ring with a heavy numbered fob. The ring centre is the origin; it hangs to -Z."""
    out = asset("Room key")
    s = Shape(18)
    brass, steel = paint((.62, .42, .15), .28, metal=1., bump=.00012, grain=300, wear=.7), metal((.6, .6, .58), .25)
    s.tube(steel, arc((0, 0, 0), .017, 0, tau*1.6, 40), .0011, 8)
    # Key and fob hang apart, so neither hides the other.
    with s.at(frame((.006, .001, -.016), roll=-.34)):
        s.tube(brass, [(.013*cos(a)*1.15, 0, -.014+.013*sin(a)) for a in np.linspace(HALF-.0, HALF+tau, 28)], .0030, 10, caps=False)
        s.tube(brass, [(0, 0, -.026), (0, 0, -.076)], .0032, 12)
        for z in (-.030, -.034):
            s.tube(brass, arc((0, 0, z), .0042, 0, tau, 14, "XY"), .0014, 8, caps=False)
        for z0, z1, reach in ((-.056, -.062, .013), (-.0645, -.074, .016)):
            s.box(brass, (.002, -.0013, z1), (reach, .0013, z0), bevel=.0003)
    with s.at(frame((-.008, -.002, -.018), roll=.26) @ frame((0, 0, -.040))):
        a = np.linspace(0, tau, 49)
        rows = [np.stack((k*.019*np.cos(a), np.full_like(a, y), k*.036*np.sin(a)), -1) for k, y in ((.02, -.0042), (.86, -.0042), (.95, -.0036), (1., -.0022), (1., .0022), (.95, .0036), (.86, .0042), (.02, .0042))]
        s.sheet(brass, np.array(rows)[::-1], tone=.5)
        s.tube(brass, arc((0, 0, .036), .0045, 0, tau, 14), .0013, 8, caps=False)
    s.build("Room key", out)
    label = lettering(number, .021, paint((.05, .03, .015), .6), depth=.0006, collection=out)
    label.location = (-.0183, -.0064, -.0567)
    label.rotation_euler = (HALF, .26, 0)
    return out


def dumbbell(load: float = .085) -> Any:
    """Cast-iron dumbbell, bar along X with its centre at the origin; `load` is the plate radius."""
    out = asset("Dumbbell")
    s = Shape(19)
    iron, chrome = paint((.045, .047, .05), .5, bump=.0009, grain=110, wear=.6), metal((.72, .73, .73), .12)
    with s.at(frame(roll=HALF)):
        s.lathe(chrome, [(0, -.18), (.0125, -.178), (.0125, .178), (0, .18)], 24)
        s.lathe(chrome, [(.0125, -.062), (.0155, -.055), (.0165, 0), (.0155, .055), (.0125, .062)], 24)
        for sign in (-1, 1):
            z = [sign*v for v in (.070, .074, .096, .100)]
            plate = [(.0126, z[0]), (load-.006, z[0]), (load, z[1]), (load, z[2]), (load-.006, z[3]), (.0126, z[3])]
            s.lathe(iron, plate if sign > 0 else plate[::-1], 48)
            z = [sign*v for v in (.101, .104, .120, .123)]
            plate = [(.0126, z[0]), (load*.8-.005, z[0]), (load*.8, z[1]), (load*.8, z[2]), (load*.8-.005, z[3]), (.0126, z[3])]
            s.lathe(iron, plate if sign > 0 else plate[::-1], 48)
            z = [sign*v for v in (.125, .127, .140, .142)]
            plate = [(.0126, z[0]), (.024, z[0]), (.027, z[1]), (.027, z[2]), (.024, z[3]), (.0126, z[3])]
            s.lathe(chrome, plate if sign > 0 else plate[::-1], 12, sharp=20)
    s.build("Dumbbell", out)
    return out


def tennis_racket(color: Color = (.05, .16, .34)) -> Any:
    """Strung racket, 0.685 m long. The middle of the grip is the origin, the head points to +Z, the strings face +-Y."""
    out = asset("Tennis racket")
    s = Shape(23)
    carbon, tape = paint(color, .25, coat=.7), paint((.74, .73, .69), .85, bump=.0004, grain=160)
    dark, gut = paint((.02, .021, .024), .4, coat=.4), paint((.82, .78, .62), .45)
    middle, wide, tall = .425, .128, .165
    s.tube(tape, [(0, 0, -.092), (0, 0, .085)], .0158, 12)
    for i in range(9):
        s.tube(tape, arc((0, 0, -.080+.018*i), .0160, 0, tau, 14, "XY"), .0011, 6, caps=False)
    s.tube(dark, [(0, 0, -.098), (0, 0, -.090)], .0182, 14)
    s.tube(dark, [(0, 0, .084), (0, 0, .092)], .0166, 14)
    for sign in (-1, 1):
        s.tube(carbon, [(sign*.006, 0, .085), (sign*.011, 0, .15), (sign*.040, 0, .225), (sign*.082, 0, .292)], .0098, 10)
    ring = [(wide*sin(a), 0, middle-tall*cos(a)) for a in np.linspace(0, tau, 65)]
    s.tube(carbon, ring, .0098, 10, caps=False)
    for i in range(-8, 9):
        u = i/8.6
        half = (1-u*u)**.5
        s.beam(gut, (u*wide, 0, middle-half*tall), (u*wide, 0, middle+half*tall), .0014, .0014, bevel=0)
        s.beam(gut, (-half*wide, .0008, middle+u*tall), (half*wide, .0008, middle+u*tall), .0014, .0014, bevel=0)
    s.build("Tennis racket", out)
    return out


def tennis_ball() -> Any:
    """Optic yellow felt ball of 1 m radius, to be scaled; dyed felt glows a little in sunlight."""
    out = asset("Tennis ball")

    def make(label: str) -> Any:
        mat, tree, shader = new_material(label)
        where = _node(tree, "TexCoord").outputs["Object"]
        part = _node(tree, "SeparateXYZ", i0=where).outputs
        turn = math(tree, "ARCTAN2", part[1], part[0])
        seam = math(tree, "ABSOLUTE", math(tree, "SUBTRACT", part[2], math(tree, "MULTIPLY", .55, math(tree, "COSINE", math(tree, "MULTIPLY", turn, 2.)))))
        line = spread(tree, seam, .045, .075, 1., 0.)
        tone = mix(tree, spread(tree, noise(tree, 9., 5), .35, .65), (.56, .70, .035), (.70, .80, .075))
        tree.links.new(mix(tree, line, tone, (.80, .82, .70)), shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = .95
        shader.inputs["Sheen Weight"].default_value = .6
        shader.inputs["Emission Color"].default_value = (.60, .80, .05, 1)
        shader.inputs["Emission Strength"].default_value = .16
        return mat

    s = Shape(24)
    s.lathe(cached("tennis felt", make), [(sin(a), -cos(a)) for a in np.linspace(0, pi, 25)], 40)
    s.build("Tennis ball", out)
    return out


# Money


def _gold(face: str | None, color: Color = (.92, .54, .105), relief: float = 1.) -> Any:
    """Struck gold alloy with darker recesses and fine scratches. Relief scales the strike with the coin."""

    def make(label: str) -> Any:
        mat, tree, shader = new_material(label)
        tone = _node(tree, "ObjectInfo").outputs["Random"]
        smear = noise(tree, 260., 4)
        tint = _node(tree, "HueSaturation", i_Hue=spread(tree, tone, 0, 1, .488, .506), i_Saturation=spread(tree, tone, 0, 1, .82, 1.06),
                     i_Value=spread(tree, tone, 0, 1, .80, 1.12), i_Color=(*color, 1)).outputs[0]
        shader.inputs["Metallic"].default_value = 1.
        rough = spread(tree, smear, .3, .7, .20, .34)
        if face:
            uv = _node(tree, "UVMap", uv_map="metres").outputs[0]
            image = bpy.data.images.load(str(ASSETS/"prints"/f"coin_{face}.webp"), check_existing=True)
            image.colorspace_settings.name = "Non-Color"
            height = _node(tree, "TexImage", image=image, i_Vector=uv, extension="EXTEND").outputs[0]
            worn = spread(tree, height, .02, .5, .62, 1.)
            tint = mix(tree, 1., tint, worn, "MULTIPLY")
            struck = _node(tree, "Bump", i_Height=height, i_Distance=.0011*relief, i_Strength=.9)
            fine = _node(tree, "Bump", i_Height=smear, i_Distance=.00003, i_Normal=struck.outputs[0])
            tree.links.new(fine.outputs[0], shader.inputs["Normal"])
            rough = math(tree, "ADD", rough, spread(tree, height, .02, .6, .10, 0.))
        tree.links.new(tint, shader.inputs["Base Color"])
        tree.links.new(rough, shader.inputs["Roughness"])
        return mat

    return cached(f"gold {face}|{color}|{relief:.2f}", make)


def coin(diameter: float = .046, *, near: bool = True) -> Any:
    """Ten palms piece with a reeded edge, lying on z = 0. Turn it over to see the palm tree."""
    out = asset("Ten palms")
    s = Shape(20)
    r, thick, sides = diameter/2, diameter*.075, 96 if near else 20
    a = np.arange(sides)*tau/sides
    edge = _gold(None)
    lip = diameter*.012
    for z, sign, name in ((thick, 1, "value"), (0., -1, "palm")):
        points = np.stack(((r-lip)*np.cos(a), (r-lip)*np.sin(a), np.full(sides, z)), -1)
        uv = np.stack((.5+.5*np.cos(a)*sign, .5+.5*np.sin(a)), -1)
        s.quad(_gold(name, relief=diameter/.046), list(points[::sign]), uv=uv[::sign], tone=.5)
    if near:
        b = np.arange(sides*4+1)*tau/(sides*4)
        tooth = 1-.010*(np.arange(sides*4+1) % 4 >= 2)
        rows = [np.stack((k*np.cos(b), k*np.sin(b), np.full_like(b, z)), -1) for k, z in
                ((r-lip, 0.), (r-lip*.3, lip*.35), (r*tooth, lip), (r*tooth, thick-lip), (r-lip*.3, thick-lip*.35), (r-lip, thick))]
        s.sheet(edge, np.array(rows)[::1], tone=.5)
    else:
        s.lathe(edge, [(r-lip, 0), (r, lip), (r, thick-lip), (r-lip, thick)], sides, sharp=80, tone=.5)
    s.build("Ten palms", out)
    return out


def banknote(*, curl: float = .010, back: bool = False) -> Any:
    """Fifty palms note, 150 x 70 mm, lying on z = 0 with a handled curl."""
    out = asset("Fifty palms")
    s = Shape(21)
    u, v = np.meshgrid(np.linspace(-1, 1, 41), np.linspace(-1, 1, 15))
    z = .0015+curl*(np.abs(u)**2.2*.7+.25*np.sin(u*4+v*1.5)**2)+.0012*np.exp(-(u/.03)**2)
    uv = np.stack(((u+1)/2, (v+1)/2), -1)
    faces = ("back", "front") if back else ("front", "back")
    s.sheet(_printed(f"note_{faces[0]}", .7), np.stack((u*.075, v*.035, z), -1), uv=uv, tone=.5)
    under = np.stack((u*.075, v*.035, z-.00012), -1)
    s.sheet(_printed(f"note_{faces[1]}", .7), under[:, ::-1], uv=np.stack(((u+1)/2, (v+1)/2), -1), tone=.5)
    s.build("Fifty palms", out)
    return out


def coin_heap(points: Any, turns: Any, name: str = "Coins", *, scale: Any = None, near: bool = False) -> Any:
    """Instance coins at (n, 3) positions with (n, 3) Euler angles; one object, linked to the scene.

    Move coins later by writing the mesh positions and the `turn` and `size` point attributes.
    """
    points = np.asarray(points, np.float32)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.ravel())
    mesh.attributes.new("turn", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(turns, np.float32).ravel())
    sizes = np.ones(len(points), np.float32) if scale is None else np.asarray(scale, np.float32)
    mesh.attributes.new("size", "FLOAT", "POINT").data.foreach_set("value", sizes)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    tree = bpy.data.node_groups.new(f"{name} instances", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    start, end = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    spots = tree.nodes.new("GeometryNodeMeshToPoints")
    copies = tree.nodes.new("GeometryNodeInstanceOnPoints")
    source = tree.nodes.new("GeometryNodeObjectInfo")
    source.inputs["Object"].default_value = coin(near=near).objects[0]
    turn, size = (tree.nodes.new("GeometryNodeInputNamedAttribute") for _ in range(2))
    turn.data_type, size.data_type = "FLOAT_VECTOR", "FLOAT"
    turn.inputs["Name"].default_value, size.inputs["Name"].default_value = "turn", "size"
    rotate = tree.nodes.new("FunctionNodeEulerToRotation")
    link = tree.links.new
    link(start.outputs[0], spots.inputs["Mesh"])
    link(spots.outputs[0], copies.inputs["Points"])
    link(source.outputs["Geometry"], copies.inputs["Instance"])
    link(next(o for o in turn.outputs if o.enabled), rotate.inputs[0])
    link(rotate.outputs[0], copies.inputs["Rotation"])
    link(next(o for o in size.outputs if o.enabled), copies.inputs["Scale"])
    link(copies.outputs[0], end.inputs[0])
    obj.modifiers.new("Coins", "NODES").node_group = tree
    return obj


def settle(bed: Any, half: tuple[float, float], layers: float = 2.4, diameter: float = .046, *, seed: int = 1,
           clear: Any = None) -> tuple[np.ndarray, np.ndarray]:
    """Drop coins one by one on `bed(x, y)` over a rectangle and return positions and Euler angles.

    Each coin rests on the highest points under it and leans with the coins it touches. `clear(x, y)` skips spots.
    """
    rng = np.random.default_rng(seed)
    cell = diameter/7
    nx, ny = (int(2*h/cell)+9 for h in half)
    gx, gy = np.meshgrid((np.arange(nx)-nx/2)*cell, (np.arange(ny)-ny/2)*cell, indexing="ij")
    floor = np.asarray(bed(gx, gy), float).copy()
    k = np.arange(-4, 5)
    kx, ky = np.meshgrid(k*cell, k*cell, indexing="ij")
    disc = kx**2+ky**2 <= (diameter/2)**2
    ox, oy = kx[disc], ky[disc]
    fit = np.linalg.pinv(np.stack((ox, oy, np.ones_like(ox)), -1))
    count = int(4*half[0]*half[1]/(pi*diameter**2/4)*layers)
    xs, ys = rng.uniform(-half[0], half[0], count), rng.uniform(-half[1], half[1], count)
    lean = rng.normal(0, .16, (count, 2))
    thick = diameter*.075
    places, turns = [], []
    for x, y, (jx, jy) in zip(xs.tolist(), ys.tolist(), lean.tolist(), strict=True):
        if clear is not None and clear(x, y):
            continue
        i, j = round(x/cell+nx/2), round(y/cell+ny/2)
        if not (4 <= i < nx-5 and 4 <= j < ny-5):
            continue
        patch = floor[i-4:i+5, j-4:j+5]
        under = patch[disc]
        a, b, _ = fit @ under
        a, b = min(.75, max(-.75, a+jx)), min(.75, max(-.75, b+jy))
        c = float((under-a*ox-b*oy).max())
        patch[disc] = np.maximum(under, a*ox+b*oy+c+thick)
        places.append((gx[i, j], gy[i, j], c))
        n = Vector((-a, -b, 1)).normalized()
        spin = rng.uniform(0, tau)
        turn = n.to_track_quat("Z", "Y").to_matrix() @ frame(turn=spin, roll=pi if rng.random() < .5 else 0.).to_3x3()
        if turn.col[2].dot(n) < 0:
            places[-1] = (gx[i, j]+n.x*thick, gy[i, j]+n.y*thick, c+n.z*thick)
        turns.append(tuple(turn.to_euler()))
    return np.array(places, np.float32), np.array(turns, np.float32)


# Banner


def banner(length: float = 9., height: float = 1.5, text: str = "HOLIDAY ISLAND", *, columns: int = 120) -> tuple[Any, Any]:
    """Aerial towing banner linked to the scene, trailing to -X from its bar at the origin.

    Returns the object and `ripple(seconds)`, which moves the cloth without changing the vertex count.
    """
    out = asset("Banner")
    s = Shape(22)
    x, z = np.meshgrid(np.linspace(0, -length, columns+1), np.linspace(-height/2, height/2, 13))
    grid = np.stack((x, np.zeros_like(x), z), -1)
    s.sheet(_banner_print(text, length, height), grid[:, ::-1], uv=np.stack((1+x/length, .5+z/height), -1)[:, ::-1], tone=.5)
    obj = s.build("Towed banner", out)
    out.objects.unlink(obj)
    bpy.context.scene.collection.objects.link(obj)
    base = grid[:, ::-1].reshape(-1, 3)
    mesh = obj.data
    # Static custom normals would keep the cloth flat-looking while it waves.
    for name in ("custom_normal",):
        if name in mesh.attributes:
            mesh.attributes.remove(mesh.attributes[name])

    def ripple(seconds: float) -> None:
        run = -base[:, 0]
        grow = np.minimum(1., run/length*1.3)
        moved = base.copy()
        moved[:, 1] = grow*(.16*np.sin(run*1.9-seconds*9.)+.07*np.sin(run*4.3-seconds*15.+base[:, 2]*1.4))
        moved[:, 2] += grow*.05*np.sin(run*1.1-seconds*5.)
        moved[:, 0] += .04*grow*np.cos(run*1.9-seconds*9.)
        mesh.vertices.foreach_set("co", moved.ravel())
        mesh.update()

    ripple(0.)
    return obj, ripple


def _banner_print(text: str, length: float, height: float) -> Any:
    from PIL import Image, ImageDraw, ImageFont  # ty: ignore[import-not-found]

    def make(label: str) -> Any:
        w, h = 2048, max(64, round(2048*height/length))
        art = Image.new("RGB", (w, h), (238, 230, 208))
        draw = ImageDraw.Draw(art)
        for y in (0, h-round(h*.09)):
            draw.rectangle((0, y, w, y+round(h*.09)), fill=(186, 38, 28))
        for folder in ("truetype/dejavu", "TTF"):
            path = f"/usr/share/fonts/{folder}/DejaVuSans-Bold.ttf"
            try:
                size = h*.62
                face = ImageFont.truetype(path, round(size))
                size *= min(1., w*.92/face.getlength(text))
                draw.text((w/2, h*.5), text, (180, 34, 26), font=ImageFont.truetype(path, round(size)), anchor="mm")
                break
            except OSError:
                continue
        image = bpy.data.images.new(label, w, h)
        pixels = np.ones((h, w, 4), np.float32)
        pixels[..., :3] = np.asarray(art, np.float32)[::-1]/255
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        mat, tree, shader = new_material(label)
        uv = _node(tree, "UVMap", uv_map="metres").outputs[0]
        color = _node(tree, "TexImage", image=image, i_Vector=uv).outputs[0]
        tree.links.new(color, shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = .7
        glow = _node(tree, "BsdfTranslucent", i_Color=color).outputs[0]
        blend = _node(tree, "MixShader", i0=.35, i1=shader.outputs[0], i2=glow).outputs[0]
        tree.links.new(blend, next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
        return mat

    return cached(f"banner {text}|{length}|{height}", make)


def rope_line(points: Sequence[Any], radius: float = .006, color: Color = (.55, .47, .33)) -> Any:
    """Loose laid rope through world points, for washing lines, moorings and barriers."""
    out = asset("Rope")
    s = Shape(23)
    hemp = paint(color, .95, bump=.0008, grain=200)
    for a, b in pairwise(points):
        rope(s, hemp, sag(a, b, .03*(Vector(b)-Vector(a)).length, 20), radius)
    s.build("Rope", out)
    return out
