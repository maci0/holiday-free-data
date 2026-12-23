"""Resort hotels, bungalows, piers, streets, pools and tennis courts for the films.

Units are metres, Z is up and fronts face -Y. Each builder returns a collection outside the scene; call
`cinema_shapes.place(collection, at, turn)` once per copy, so repeats share one mesh.

    hotel(bays, floors)        front centred on the origin at ground level, building runs to +Y
    bungalow(roof="tile")      door centred on the origin at the veranda edge, `roof` is "tile" or "thatch"
    pier(length, width)        deck top at z = 0, from the shore at y = 0 out to y = length
    street(length)             centred, runs along X, carriageway at z = 0, pavements at z = .12
    pool(width, length)        centred, coping top at z = 0; put the water surface at z = POOL_WATER
    tennis_court()             centred, baselines at y = +-11.885, surface at z = 0
    hotel_entrance(sign)       old front with an arch, sliding doors and flagstones; also returns its door function
    aerial(kind)               six light buildings with terraces and pools for shots from the air
    street_lamp, bench, palm_planter, springboard

`near=False` drops furniture and fine parts for copies more than about 60 m from the camera.
Tents, beach furniture, luggage and money are in `cinema_gear`.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from math import atan2, cos, hypot, pi, sin, tau
from random import Random
from typing import Any

import numpy as np
from cinema_shapes import (
    HALF,
    Color,
    Matrix,
    Shape,
    Vector,
    _node,
    along,
    arc,
    asset,
    blend,
    cached,
    frame,
    glazing,
    glow,
    lettering,
    math,
    metal,
    mix,
    mosaic,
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

BAY, STOREY, BALCONY, ROOM = 3.9, 3.05, 1.75, 4.8
LOBBY = 4.3
POOL_WATER = -.11
WHITE: Color = (.74, .72, .66)
SAND: Color = (.66, .53, .37)
CORAL: Color = (.60, .20, .12)
TEAL: Color = (.05, .27, .29)
OAK: Color = (.36, .19, .085)
WEATHERED: Color = (.27, .225, .18)


def stucco(color: Color = WHITE) -> Any:
    return surface("white_stucco", color, streaks=.16, dirt=.08, vary=.02, rough=.88)


def timber(color: Color = OAK, rough: float = .6, *, vary: float = .22, size: float = 0.) -> Any:
    return surface("wood_table_worn", color, rough=rough, vary=vary, detail=.8, size=size)


def concrete(color: Color = (.40, .38, .34)) -> Any:
    return surface("concrete_floor_worn_001", color, rough=.8, dirt=.2, vary=.10)


# Shared parts


def curtain(s: Shape, mat: Any, x0: float, x1: float, y: float, z0: float, z1: float, pleat: float = .11) -> None:
    """Hanging cloth with uneven pleats, open to -Y."""
    columns = max(6, int((x1-x0)/pleat*8))
    x = np.linspace(0, 1, columns+1)
    phase = x*(x1-x0)/pleat*tau+1.1*np.sin(x*7+s.rng.uniform(0, 6))
    z = np.linspace(0, 1, 7)[:, None]
    depth = (.038+.018*z*np.sin(x*5+1))*np.sin(phase)
    grid = np.stack(np.broadcast_arrays(x0+(x1-x0)*x[None]+.02*(1-z)*np.sin(phase*.5), y+depth, z0+(z1-z0)*z), -1)
    s.sheet(mat, grid)


def window(s: Shape, frame_mat: Any, x0: float, x1: float, z0: float, z1: float, y: float, *,
           bars: tuple[int, int] = (1, 1), rail: float = .05, depth: float = .05) -> None:
    """Framed pane with `bars` columns and rows of lights, centred on depth `y`."""
    a, b = y-depth/2, y+depth/2
    for x in (x0, x1-rail):
        s.box(frame_mat, (x, a, z0), (x+rail, b, z1))
    for z in (z0, z1-rail):
        s.box(frame_mat, (x0+rail, a, z), (x1-rail, b, z+rail))
    slim = rail*.5
    for i in range(1, bars[0]):
        x = x0+(x1-x0)*i/bars[0]
        s.box(frame_mat, (x-slim/2, a+.008, z0+rail), (x+slim/2, b-.008, z1-rail))
    for i in range(1, bars[1]):
        z = z0+(z1-z0)*i/bars[1]
        s.box(frame_mat, (x0+rail, a+.008, z-slim/2), (x1-rail, b-.008, z+slim/2))
    s.quad(glazing(), ((x0+rail, y, z0+rail), (x1-rail, y, z0+rail), (x1-rail, y, z1-rail), (x0+rail, y, z1-rail)))


def drape(s: Shape, mat: Any, x0: float, x1: float, y: float, z: float, front: float, back: float) -> None:
    """Towel hung over a rail at (y, z), with `front` and `back` hanging lengths."""
    r = .032
    path = [(y-r-.01*i/6, z-front+front*i/6) for i in range(7)]
    path += [(y-r*cos(a), z+r*sin(a)) for a in (pi*i/6 for i in range(1, 6))]
    path += [(y+r, z-back*i/6) for i in range(7)]
    x = np.linspace(0, 1, 15)
    lean = s.rng.uniform(-.03, .03)
    grid = []
    for i, (py, pz) in enumerate(path):
        loose = min(1., abs(z-pz)*2.2)
        ripple = .016*np.sin(x*13+i*.12+s.rng.uniform(-.1, .1))*loose
        grid.append(np.stack((x0+(x1-x0)*x+lean*loose, py+ripple*(1 if i > 9 else -1), np.full_like(x, pz)), -1))
    s.sheet(mat, np.array(grid), thick=.006)


def _bed(s: Shape, x: float, accent: Any) -> None:
    linen = paint((.74, .72, .68), .9, bump=.002, grain=9)
    s.box(timber((.22, .11, .05)), (x-.9, 4.64, .0), (x+.9, 4.72, 1.15), bevel=.02)
    s.box(linen, (x-.82, 2.65, .22), (x+.82, 4.64, .58), bevel=.07)
    s.box(accent, (x-.84, 2.70, .50), (x+.84, 3.45, .60), bevel=.03)
    for side in (-1, 1):
        s.box(linen, (x+side*.42-.33, 4.18, .58), (x+side*.42+.33, 4.58, .78), bevel=.09)


def _hotel_bay(seed: int, rail: str, wall: Color, accent: Color, near: bool) -> Any:
    """One room with its balcony. Origin at the left end of the glass line on the floor."""
    out = asset(f"Hotel bay {seed}")
    s = Shape(seed)
    rng = s.rng
    white, inside = stucco(wall), paint((.62, .57, .48), .9)
    steel, alloy = metal((.66, .66, .64), .22), paint((.70, .70, .67), .35, coat=.2, vary=.02)
    cloth = surface("rough_linen", accent, sheen=.2, vary=.1)
    top = STOREY-.24
    s.box(white, (0, -BALCONY, -.24), (BAY, .2, -.02), bevel=.012)
    s.box(surface("rectangular_paving", (.42, .32, .22), rough=.55), (0, -BALCONY+.015, -.02), (BAY, 0, 0), bevel=.003)
    left = rng.uniform(.35, .55)
    right = left+2.85
    with s.at(frame((0, 0, 0))):
        s.wall(white, BAY, top, .2, [(left, right, 0, 2.36)], inner=inside)
    s.box(white, (-.07, -BALCONY+.12, 0), (.07, 0, top), bevel=.01)
    # The room is a shell with its sunlit front third furnished.
    s.quad(surface("wood_table_worn", (.26, .15, .08), rough=.5, size=3.),
           ((0, .2, .002), (BAY, .2, .002), (BAY, ROOM, .002), (0, ROOM, .002)))
    s.quad(inside, ((0, ROOM, top), (BAY, ROOM, top), (BAY, .2, top), (0, .2, top)))
    s.quad(paint(blend((.5, .5, .5), accent, .5), .9), ((0, ROOM, 0), (BAY, ROOM, 0), (BAY, ROOM, top), (0, ROOM, top)))
    s.quad(inside, ((0, .2, 0), (0, ROOM, 0), (0, ROOM, top), (0, .2, top)))
    s.quad(inside, ((BAY, ROOM, 0), (BAY, .2, 0), (BAY, .2, top), (BAY, ROOM, top)))
    _bed(s, BAY*.45, cloth)
    lit = rng.random() < .55
    for x in (BAY*.45-1.25, BAY*.45+1.25):
        s.box(timber((.22, .11, .05)), (x-.22, 4.3, 0), (x+.22, 4.7, .52), bevel=.01)
        with s.at(frame((x, 4.5, .52))):
            s.lathe(metal((.55, .42, .22)), [(0, 0), (.08, 0), (.08, .015), (.015, .03), (.012, .24)], 16)
            s.lathe(glow(strength=9.) if lit else paint((.66, .60, .48), .9), [(.17, .22), (.12, .44)], 20)
    # Sliding doors on two tracks; one leaf may stand open.
    leaf = (right-left)/3
    slide = rng.choice((0., .55, .92)) if near else 0.
    for i in range(3):
        shift = -leaf*slide if i == 2 else 0.
        window(s, alloy, left+i*leaf+shift, left+(i+1)*leaf+shift+.04*(i < 2), .03, 2.33, .09+.055*(i == 2))
    s.box(alloy, (left, .04, 0), (right, .19, .03))
    sheer = surface("rough_linen", (.78, .76, .70), through=.55, vary=.03, bump=.4)
    drawn = rng.choice((.25, .45, .9))
    curtain(s, sheer, left, left+(right-left)*drawn, .34, .03, 2.45)
    for x0, x1 in ((left-.18, left+rng.uniform(.25, .6)), (right-rng.uniform(.25, .7), right+.18)):
        curtain(s, cloth, x0, x1, .43, .03, 2.45, .15)
    s.tube(steel, [(left-.25, .40, 2.49), (right+.25, .40, 2.49)], .014, 8)
    front = -BALCONY+.06
    if rail == "solid":
        s.box(white, (0, front-.05, 0), (BAY, front+.07, .82), bevel=.012)
        s.tube(steel, [(0, front, 1.04), (BAY, front, 1.04)], .021, 12, caps=False)
        for x in (.5, BAY/2, BAY-.5):
            s.tube(steel, [(x, front, .82), (x, front, 1.04)], .010, 8, caps=False)
    elif rail == "bars":
        iron = paint((.10, .115, .11), .42, metal=.0, coat=.3)
        s.box(iron, (0, front-.022, 1.03), (BAY, front+.022, 1.055), bevel=.004)
        s.box(iron, (0, front-.015, .09), (BAY, front+.015, .11), bevel=.003)
        for i in range(int(BAY/.11) if near else 12):
            x = (i+.5)*BAY/(int(BAY/.11) if near else 12)
            s.tube(iron, [(x, front, .10), (x, front, 1.035)], .007, 8, caps=False)
    else:
        s.tube(steel, [(0, front, 1.06), (BAY, front, 1.06)], .021, 12, caps=False)
        for i in range(4):
            x = .05+(BAY-.1)*i/3
            s.box(steel, (x-.006, front-.025, -.16), (x+.006, front+.025, 1.05), bevel=.002)
            if i < 3:
                x1 = .05+(BAY-.1)*(i+1)/3
                s.quad(glazing((.84, .93, .90)), ((x+.03, front, .05), (x1-.03, front, .05), (x1-.03, front, 1.0), (x+.03, front, 1.0)))
                s.box(paint((.12, .30, .26), .2), (x+.03, front-.005, .995), (x1-.03, front+.005, 1.003), bevel=.001)
    with s.at(frame((BAY/2, -BALCONY*.5, top))):
        s.lathe(paint((.7, .7, .68), .5), [(0, -.07), (.09, -.07), (.13, -.03), (.13, 0)], 20)
    s.build("Hotel bay", out)
    if near:
        towels = Shape(seed+90)
        for color in rng.sample([(.70, .68, .62), CORAL, (.04, .25, .36), (.72, .50, .11)], rng.choice((0, 1, 1, 2))):
            x = rng.uniform(.3, BAY-1.1)
            drape(towels, surface("terry_cloth", color, sheen=.5, vary=.02), x, x+.72, front, 1.085, rng.uniform(.45, .7), rng.uniform(.4, .6))
        if towels.materials:
            towels.build("Balcony towels", out)
        if rng.random() < .75:
            place(prop("outdoor_table_chair_set_01"), (rng.uniform(1.4, 2.3), -BALCONY*.52, 0), rng.uniform(-.3, .3), scale=.88, into=out)
        if rng.random() < .5:
            place(prop("potted_plant_02"), (rng.choice((.42, BAY-.42)), -BALCONY+.55, 0), rng.uniform(0, 6), into=out)
        if rng.random() < .35:
            place(prop("exterior_aircon_unit"), (BAY-.02, -.30, 1.9), into=out)
    return out


def _breeze_panel(columns: int, rows: int, mat: Any, block: float = .30) -> Any:
    """Screen of pierced concrete blocks, a circle in a square, in the XZ plane."""
    out = asset("Breeze block screen")
    s = Shape(5)
    wall, depth = .028, .12
    for i, j in np.ndindex(columns, rows):
        x, z = i*block, j*block
        s.box(mat, (x, -depth, z), (x+wall, 0, z+block), bevel=.004)
        s.box(mat, (x+wall, -depth, z), (x+block, 0, z+wall), bevel=.004)
        with s.at(frame((x+(block+wall)/2, 0, z+(block+wall)/2), tilt=HALF)):
            r = (block-wall)/2
            s.lathe(mat, [(r-.026, .004), (r, .004), (r, depth-.004), (r-.026, depth-.004), (r-.026, .004)], 20)
    s.build("Breeze block screen", out)
    return out


def hotel(bays: int = 8, floors: int = 5, *, seed: int = 1, rail: str = "glass", wall: Color = WHITE,
          accent: Color = TEAL, sign: str = "", near: bool = True) -> Any:
    """Slab hotel with room balconies, a glazed lobby, an entrance canopy and a stair tower on the right.

    `rail` is "glass", "bars" or "solid". The front of the balconies is at y = -1.75.
    """
    out = asset("Hotel")
    rng = Random(seed)
    s = Shape(seed)
    white, tint = stucco(wall), stucco(blend(wall, accent, .7))
    inside, steel = paint((.62, .57, .48), .9), metal((.66, .66, .64), .22)
    alloy = paint((.13, .13, .12), .4, coat=.2)
    width, deep = bays*BAY, 12.
    x0, x1 = -width/2, width/2
    top = LOBBY+floors*STOREY
    rooms = [_hotel_bay(seed*31+i, rail, wall, accent, near) for i in range(6 if near else 3)]
    for level in range(floors):
        for i in range(bays):
            flip = rng.random() < .5
            place(rng.choice(rooms), (x0+(i+flip)*BAY, 0, LOBBY+level*STOREY), scale=(-1 if flip else 1, 1, 1), into=out)
    # End walls, rear and roof.
    for x in (x0-.28, x1):
        s.box(white, (x, -BALCONY-.12, 0), (x+.28, deep, top+.9), bevel=.015)
    s.quad(white, ((x1, deep, 0), (x0, deep, 0), (x0, deep, top+.9), (x1, deep, top+.9)))
    s.box(white, (x0, -BALCONY-.12, top-.24), (x1, deep, top), bevel=.02)
    s.box(white, (x0, -BALCONY-.12, top), (x1, -BALCONY+.06, top+.55), bevel=.02)
    s.box(concrete(), (x0-.32, -BALCONY-.16, top+.55), (x1+.32, -BALCONY+.10, top+.61), bevel=.01)
    s.box(white, (x0+2, 3., top), (x0+7, 7., top+2.5), bevel=.02)
    for i in range(bays//2):
        with s.at(frame((x0+9+i*2.6, 5.+.3*(i % 2), top))):
            s.box(paint((.55, .56, .55), .5), (0, 0, .15), (1.3, .8, 1.25), bevel=.02)
            for k in range(9):
                s.box(paint((.30, .31, .31), .5), (.08, -.012, .25+k*.1), (1.22, .01, .31+k*.1), bevel=.004)
    # Stair tower with a pierced screen.
    tower, high = 4.5, top+3.
    a, b = x1+.28, x1+.28+tower
    s.box(tint, (a, .6, 0), (b, deep*.7, high), bevel=.02)
    s.box(tint, (a, -.9, 0), (a+.35, .6, high), bevel=.02)
    s.box(tint, (b-.35, -.9, 0), (b, .6, high), bevel=.02)
    s.box(tint, (a, -.9, high-.8), (b, .62, high), bevel=.02)
    s.box(concrete(), (a-.06, -.96, high), (b+.06, deep*.7+.06, high+.08), bevel=.01)
    s.quad(paint((.10, .10, .09), .9), ((a+.35, .59, LOBBY), (b-.35, .59, LOBBY), (b-.35, .59, high-.8), (a+.35, .59, high-.8)))
    panel = _breeze_panel(12, 10, concrete((.62, .58, .50)), (tower-.7)/12)
    side = (tower-.7)/12*10
    for i in range(int((high-.8-LOBBY)/side)+1):
        if LOBBY+i*side < high-.8:
            place(panel, (a+.35, -.35, LOBBY+i*side), into=out)
    _lobby(s, out, x0, x1, bays, white, inside, steel, alloy, tint, near)
    if sign:
        lettering(sign, .62, metal((.75, .73, .68), .3), depth=.09, collection=out).location = (0, -BALCONY-3.86, 3.70)
    s.build("Hotel structure", out)
    return out


def _lobby(s: Shape, out: Any, x0: float, x1: float, bays: int, white: Any, inside: Any, steel: Any, alloy: Any,
           tint: Any, near: bool) -> None:
    """Colonnade, glazed entrance hall and canopy."""
    ceiling, back = LOBBY-.3, 8.
    s.box(white, (x0, -BALCONY-.02, ceiling), (x1, back, LOBBY-.24), bevel=.01)
    s.box(surface("rectangular_paving", (.50, .44, .36), rough=.6), (x0-2, -BALCONY-6.5, -.16), (x1+7, .6, 0), bevel=.01)
    s.quad(paint((.52, .47, .40), .16, coat=.5, bump=0.), ((x0, .6, .001), (x1, .6, .001), (x1, back, .001), (x0, back, .001)))
    s.quad(inside, ((x0, .6, 0), (x0, back, 0), (x0, back, ceiling), (x0, .6, ceiling)))
    s.quad(inside, ((x1, back, 0), (x1, .6, 0), (x1, .6, ceiling), (x1, back, ceiling)))
    slats, dark = timber(OAK, .45), paint((.045, .035, .028), .9)
    s.quad(dark, ((x0, back, 0), (x1, back, 0), (x1, back, ceiling), (x0, back, ceiling)))
    pitch = .16 if near else .6
    for i in range(int((x1-x0)/pitch)):
        s.box(slats, (x0+i*pitch, back-.05, 0), (x0+i*pitch+pitch*.62, back-.005, ceiling), bevel=.003, grain=2)
    for i in range(bays+1):
        x = x0+i*BAY
        if abs(x) > .1:
            with s.at(frame((x, -BALCONY+.35, 0))):
                s.lathe(white, [(.27, 0), (.27, .12), (.21, .15), (.20, ceiling)], 28)
        for k in range(3 if i < bays else 1):
            m = x+k*BAY/3
            s.box(alloy, (m-.03, .55, 0), (m+.03, .67, ceiling), bevel=.004)
            if i < bays and not (abs(m+BAY/6) < BAY*.34):
                s.quad(glazing(), ((m+.03, .6, .08), (m+BAY/3-.03, .6, .08), (m+BAY/3-.03, .6, ceiling), (m+.03, .6, ceiling)))
    s.box(alloy, (x0, .55, 2.6), (x1, .67, 2.66), bevel=.004)
    s.box(alloy, (x0, .55, 0), (-BAY*.34, .67, .08), bevel=.004)
    s.box(alloy, (BAY*.34, .55, 0), (x1, .67, .08), bevel=.004)
    # Reception desk and warm downlights, visible through the glass.
    s.box(timber((.20, .10, .05), .4), (-2.4, 5.6, 0), (2.4, 6.3, 1.05), bevel=.02)
    s.box(paint((.70, .66, .58), .15, coat=.6), (-2.5, 5.5, 1.05), (2.5, 6.4, 1.10), bevel=.01)
    for i in range(bays*2):
        for y in (1.8, 4.2, 6.2):
            with s.at(frame((x0+(i+.5)*BAY/2, y, ceiling-.004))):
                s.quad(glow((1., .78, .52), 22.), [(.07*cos(t), -.07*sin(t), 0) for t in (tau*k/12 for k in range(12))])
    seat = surface("rough_linen", (.30, .33, .30), vary=.05)
    for i in range(max(1, bays//3)):
        for side in (-1, 1):
            x = side*(4.6+i*4.4)
            if abs(x) < x1-1.5:
                s.box(seat, (x-1., 2.4, .12), (x+1., 3.25, .44), bevel=.06)
                s.box(seat, (x-1., 3.1, .3), (x+1., 3.35, .82), bevel=.07)
                if near:
                    place(prop("potted_plant_02"), (x+1.5, 2.6, 0), i*2., scale=1.9, into=out)
    reach = -BALCONY-4.
    s.box(white, (-3.3, reach, 3.05), (3.3, -BALCONY+.2, 3.24), bevel=.015)
    s.box(tint, (-3.34, reach-.03, 3.22), (3.34, reach+.05, 3.44), bevel=.01)
    for x in (-2.9, 2.9):
        s.tube(steel, [(x, reach+.45, 0), (x, reach+.45, 3.05)], .055, 20, caps=False)
        for y in (reach+.9, reach+2.5):
            with s.at(frame((x*.6, y, 3.046))):
                s.quad(glow((1., .78, .52), 22.), [(.06*cos(t), -.06*sin(t), 0) for t in (tau*k/12 for k in range(12))])
    for x in (-3.9, 3.9):
        place(palm_planter(1.3), (x, reach+.6, 0), x, into=out)


def palm_planter(height: float = 1.2) -> Any:
    """Square concrete planter with a broad-leaved plant; `height` includes the leaves."""
    out = asset("Planter")
    s = Shape(3)
    grey = concrete((.46, .43, .38))
    s.box(grey, (-.32, -.32, .03), (.32, .32, .52), bevel=.015)
    s.box(paint((.035, .024, .016), .95, bump=.012, grain=40), (-.28, -.28, .47), (.28, .28, .525), bevel=.004)
    s.box(paint((.03, .03, .03), .8), (-.27, -.27, 0), (.27, .27, .04))
    s.build("Planter", out)
    leaves = asset("Planter leaves")
    for obj in prop("potted_plant_02").objects:
        if "leaves" in obj.name:
            leaves.objects.link(obj)
    place(leaves, (0, 0, .30), scale=height, into=out)
    return out


# Bungalows


def _siding(s: Shape, mat: Any, inner: Any, width: float, height: float,
            openings: Sequence[tuple[float, float, float, float]], row: float = .16) -> None:
    """Lapped boards in the XZ plane. Opening heights should be multiples of `row`."""
    lap = .017
    for j in range(round(height/row)):
        z0, z1 = j*row, (j+1)*row
        gaps = sorted((o[0], o[1]) for o in openings if o[2] < z1-.01 and o[3] > z0+.01)
        edges = [0., *(v for gap in gaps for v in gap), width]
        for x0, x1 in zip(edges[::2], edges[1::2], strict=True):
            tone, u = s.rng.random(), s.rng.uniform(0, 9)
            s.add(mat, ((x0, -lap, z0), (x1, -lap, z0), (x1, -.003, z1), (x0, -.003, z1)), ((0, -1, .09),)*4,
                  [np.array([[0, 1, 2, 3]])], ((x0+u, u), (x1+u, u), (x1+u, u+row), (x0+u, u+row)), tone)
            s.quad(mat, ((x0, -lap, z0), (x0, 0, z0), (x1, 0, z0), (x1, -lap, z0)), tone=tone)
    with s.at(frame((0, .004, 0))):
        s.wall(inner, width, height, .09, openings)


def _shutter(s: Shape, mat: Any, width: float, height: float) -> None:
    """Louvred leaf with its lower left corner at the origin, facing -Y."""
    rail, depth = .055, .032
    s.box(mat, (0, -depth, 0), (rail, 0, height))
    s.box(mat, (width-rail, -depth, 0), (width, 0, height))
    for z in (0, height*.5-rail/2, height-rail):
        s.box(mat, (rail, -depth, z), (width-rail, 0, z+rail))
    count = int((height-2*rail)/.042)
    for i in range(count):
        z = rail+(i+.5)*(height-2*rail)/count
        if abs(z-height/2) > rail*.8:
            with s.at(frame((width/2, -depth/2, z), tilt=-.85)):
                s.box(mat, (-width/2+rail-.004, -.021, -.0035), (width/2-rail+.004, .021, .0035), bevel=.0015)


def _barrel_tile() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Tapered half-round tile, 0.42 m up the slope along Y, crown on +Z, with a visible lower lip."""
    angle = np.linspace(0, pi, 8)
    ring = np.stack((-np.cos(angle), np.zeros(8), np.sin(angle)), -1)
    low, high = ring*.088, ring*.076+(0, .42, 0)
    inner = ring*.074
    points = np.concatenate((low, high, low, inner))
    normals = np.concatenate((ring, ring, np.broadcast_to((0., -1., 0.), (16, 3))))
    faces = [(i, i+1, i+9, i+8) for i in range(7)]+[(i+24, i+25, i+17, i+16) for i in range(7)]
    uv = np.concatenate([np.stack((angle*.085, np.full(8, v)), -1) for v in (0, .42, 0, .014)])
    return points, normals, np.array(faces), uv


def _slope_tiles(s: Shape, mat: Any, origin: Any, u: Any, v: Any, length: float, run: float,
                 left: float, right: float) -> None:
    """Cover and pan tiles over a trapezoid; `left` and `right` are the inset per metre up the slope."""
    points, normals, faces, uv = _barrel_tile()
    pitch, row = .215, .34
    axis = np.array(Matrix((u, v, u.cross(v))).transposed().to_4x4())
    covers, pans, rng = [], [], s.rng
    for j in range(int(run/row)+1):
        y = j*row-.05
        for i in range(int(length/pitch)+2):
            for kind, x in ((covers, i*pitch), (pans, (i+.5)*pitch)):
                if not max(0., y)*left-.03 <= x <= length-max(0., y)*right+.03:
                    continue
                m = frame((x+rng.uniform(-.005, .005), y+rng.uniform(-.012, .012), .062 if kind is covers else .052),
                          turn=rng.uniform(-.022, .022), tilt=-.055+rng.uniform(-.008, .008), roll=0. if kind is covers else pi)
                kind.append(np.array(m))
    place_all = Matrix.Translation(origin)
    for group in (covers, pans):
        if group:
            s.scatter(mat, points, normals, faces, uv, np.array(place_all) @ axis @ np.array(group))


def _hip_planes(x0: float, x1: float, y0: float, y1: float, z: float, rise: float) -> tuple[list[tuple[Any, Any, Any]], Any, Any]:
    """Corners of the four slopes, as eave start, eave end and ridge end, plus the ridge."""
    inset = (y1-y0)/2 if y1-y0 < x1-x0 else (x1-x0)/2
    a, b, c, d = (Vector((x, y, z)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
    if y1-y0 < x1-x0:
        r0, r1 = Vector((x0+inset, (y0+y1)/2, z+rise)), Vector((x1-inset, (y0+y1)/2, z+rise))
        return [(a, b, r0), (c, d, r1), (b, c, r1), (d, a, r0)], r0, r1
    r0, r1 = Vector(((x0+x1)/2, y0+inset, z+rise)), Vector(((x0+x1)/2, y1-inset, z+rise))
    return [(a, b, r0), (c, d, r1), (b, c, r0), (d, a, r1)], r0, r1


def hip_roof(s: Shape, x0: float, x1: float, y0: float, y1: float, z: float, rise: float, kind: str) -> None:
    """Hipped roof over a rectangle at eave height `z`, in barrel tiles or thatch."""
    planes, r0, r1 = _hip_planes(x0, x1, y0, y1, z, rise)
    inset = min(x1-x0, y1-y0)/2
    clay = surface("concrete_floor_worn_001", (.46, .165, .075), rough=.85, vary=.42, dirt=.35, size=1.1)
    straw = surface("thatch_roof_angled", (.36, .25, .125), rough=.95, vary=.35, dirt=.25)
    for a, b, _ in planes:
        u = (b-a).normalized()
        inward = Vector((-u.y, u.x, 0))
        v = (inward*inset+Vector((0, 0, rise))).normalized()
        length, run = (b-a).length, hypot(inset, rise)
        ends = 1/hypot(1, rise/inset)
        flat = u.cross(v)
        top = max(0., length-2*inset)
        corners = [a, b, b-u*inset+v*run, *([a+u*inset+v*run] if top > .01 else [])]
        s.quad(timber((.16, .10, .06), .8), [p+flat*.01 for p in corners])
        s.quad(timber((.42, .36, .28), .8, size=1.1), [p-flat*.03 for p in reversed(corners)])
        if kind == "tile":
            _slope_tiles(s, clay, a, u, v, length, run, ends, ends)
        else:
            _thatch(s, straw, a, u, v, flat, length, run, ends)
    corners = [Vector((x, y, z)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    lines = [(r0, r1)]+[(p, min((r0, r1), key=lambda r, p=p: (r-p).length)) for p in corners]
    for a, b in lines:
        if (b-a).length < .1:
            continue
        turn, length = along(a+Vector((0, 0, .075)), b+Vector((0, 0, .085)))
        if kind == "tile":
            points, normals, faces, uv = _barrel_tile()
            step = [np.array(turn @ frame((k*.33, 0, 0), -HALF, tilt=-.05+s.rng.uniform(-.012, .012), scale=1.25)) for k in range(int(length/.33)+1)]
            s.scatter(clay, points, normals, faces, uv, np.array(step))
        else:
            s.tube(straw, [turn @ Vector((length*t/12, 0, .03*sin(t*2))) for t in range(13)], .13, 14)


def _thatch(s: Shape, mat: Any, a: Any, u: Any, v: Any, flat: Any, length: float, run: float, ends: float) -> None:
    """Overlapping courses of palm straw with loose ends at every lower edge."""
    rng = np.random.default_rng(s.rng.randrange(1 << 30))
    courses = 5
    axis = Matrix((u, v, flat)).transposed()
    for j in range(courses):
        y0, y1 = run*j/courses-(.12 if not j else .1), min(run, run*(j+1.25)/courses)
        t = np.linspace(0, 1, 9)
        x = np.linspace(0, 1, 60)
        grid = []
        for ty in t:
            y = y0+(y1-y0)*ty
            lo, hi = max(0., y)*ends, length-max(0., y)*ends
            px = lo+(hi-lo)*x
            pz = .14*(1-ty)+.03+.014*np.sin(px*9+j*3)+.010*np.sin(px*23+ty*5+j)
            grid.append([a+axis @ Vector((float(p), y, float(q))) for p, q in zip(px, pz, strict=True)])
        s.sheet(mat, np.array(grid), tone=.5)
        n = int(length*(110 if j == 0 else 60))
        xs = rng.uniform(max(0., y0)*ends, length-max(0., y0)*ends, n)
        blade = np.array(((-.006, 0, 0), (.006, 0, 0), (.004, -.17, -.02), (-.004, -.17, -.02), (.001, -.34, -.07), (-.001, -.34, -.07)))
        faces = np.array(((3, 2, 1, 0), (5, 4, 2, 3)))
        uv = np.array(((0, .3), (.012, .3), (.012, .15), (0, .15), (.007, 0), (.005, 0)))
        matrices = np.array([np.array(Matrix.Translation(a) @ axis.to_4x4() @ frame(
            (float(p), y0+float(rng.uniform(-.02, .14)), .14-float(rng.uniform(0, .13 if j == 0 else .04))),
            turn=float(rng.normal(0, .16)), tilt=float(rng.normal(-.02, .10)), scale=float(rng.uniform(.6, 1.15)))) for p in xs])
        s.scatter(mat, blade, np.broadcast_to((0., 0., 1.), blade.shape), faces, uv, matrices)


def bungalow(*, seed: int = 1, roof: str = "tile", wall: Color = (.62, .66, .54), trim: Color = (.78, .76, .70),
             shutters: Color = TEAL, near: bool = True) -> Any:
    """Raised timber bungalow, 6.4 by 5.2 m plus a 2 m veranda, with a lit interior."""
    out = asset("Bungalow")
    s = Shape(seed)
    boards = surface("wood_table_worn", wall, rough=.6, detail=.18, vary=.07, dirt=.10)
    white = surface("wood_table_worn", trim, rough=.45, detail=.12, vary=.05, dirt=.06)
    leaf = surface("wood_table_worn", shutters, rough=.5, detail=.16, vary=.08)
    deck, inside = timber(WEATHERED, .75), paint((.60, .54, .42), .9)
    floor, eave, half, back, front = .5, 2.72, 3.2, 5.2, -2.
    stone = concrete((.44, .40, .34))
    for x in np.linspace(-half+.2, half-.2, 4):
        for y in (front+.2, .1, back/2, back-.2):
            s.box(stone, (x-.2, y-.2, -.3), (x+.2, y+.2, floor-.18), bevel=.02)
    s.box(deck, (-half, front, floor-.18), (half, front+.05, floor-.03), bevel=.004)
    for x in (-half, half-.05):
        s.box(white, (x, front, floor-.2), (x+.05, back, floor-.03), bevel=.004)
    s.quad(timber((.30, .18, .09), .45, size=2.), ((-half, 0, floor), (half, 0, floor), (half, back, floor), (-half, back, floor)))
    y = front-.03
    while y < -.02:
        s.box(deck, (-half-.03, y, floor-.032), (half+.03, y+.135, floor), bevel=.004)
        y += .142
    for i in range(3):
        s.box(deck, (-.85, front-.31*(3-i), i*.165-.02), (.85, front-.31*(2-i)+.03, .03+i*.165), bevel=.006)
        for x in (-.86, .80):
            s.box(white, (x, front-.31*(3-i)+.02, -.1), (x+.06, front, .01+i*.165), bevel=.004)
    door = (half-.48, half+.48, 0., 2.24)
    low, high = .64, 2.24
    holes = [door, (.55, 2.0, low, high), (4.4, 5.85, low, high)]
    with s.at(frame((-half, 0, floor))):
        _siding(s, boards, inside, half*2, eave, holes)
        for x0, x1, z0, z1 in holes:
            for x in (x0-.09, x1):
                s.box(white, (x, -.035, z0-.09*(z0 > 0)), (x+.09, .02, z1+.09))
            s.box(white, (x0-.12, -.045, z1), (x1+.12, .02, z1+.12))
            if z0:
                s.box(white, (x0-.12, -.075, z0-.10), (x1+.12, .02, z0-.05))
                window(s, white, x0, x1, z0, z1, .045, bars=(4, 3), rail=.055)
                for side, x in ((-1, x0-.10-.46), (1, x1+.10)):
                    with s.at(frame((x, -.05, z0), turn=side*.05)):
                        _shutter(s, leaf, .46, z1-z0)
        # The door stands ajar and shows the room.
        with s.at(frame((door[1], .05, 0), turn=pi-1.25)):
            _shutter(s, leaf, .94, 2.22)
    with s.at(frame((half, 0, floor), turn=HALF)):
        _siding(s, boards, inside, back, eave, [(1.6, 3.2, low, high)])
        window(s, white, 1.6, 3.2, low, high, .045, bars=(4, 3), rail=.055)
    with s.at(frame((half, back, floor), turn=pi)):
        _siding(s, boards, inside, half*2, eave, [])
    with s.at(frame((-half, back, floor), turn=-HALF)):
        _siding(s, boards, inside, back, eave, [(2.0, 3.6, low, high)])
        window(s, white, 2.0, 3.6, low, high, .045, bars=(4, 3), rail=.055)
    for x, y in ((-half, 0), (half, 0), (half, back), (-half, back)):
        s.box(white, (x-.055, y-.055, floor-.02), (x+.055, y+.055, floor+eave), bevel=.005, grain=2)
    s.quad(paint((.56, .50, .40), .9), ((-half, back, floor+eave), (half, back, floor+eave), (half, 0, floor+eave), (-half, 0, floor+eave)))
    # Interior: bed, lamp and curtains behind the front windows.
    with s.at(frame((-1.6, .2, floor))):
        _bed(s, 0, surface("rough_linen", shutters, vary=.1))
    for x in (-half+.55, half-2.0):
        for a, b in ((x-.02, x+.3), (x+1.15, x+1.47)):
            curtain(s, surface("rough_linen", (.74, .70, .60), through=.4, vary=.03, bump=.5), a, b, .2, floor+.55, floor+2.35)
    with s.at(frame((1.9, 3.2, floor))):
        s.box(timber(), (-.35, -.35, .0), (.35, .35, .55), bevel=.02)
        s.lathe(metal((.5, .38, .2)), [(0, .55), (.09, .55), (.09, .57), (.014, .6), (.012, .84)], 16)
        s.lathe(glow(strength=30.), [(.19, .80), (.12, 1.06)], 24)
    # Veranda.
    posts = (-half+.06, -1.02, 1.02, half-.06)
    plate = floor+eave-.18
    for x in posts:
        s.box(white, (x-.055, front+.06, floor), (x+.055, front+.17, plate), bevel=.008, grain=2)
        s.box(white, (x-.075, front+.04, floor), (x+.075, front+.19, floor+.14), bevel=.008)
        for side in (-1, 1):
            if -half+.1 < x+side*.4 < half-.1:
                bend = arc((x+side*.52, 0, plate-.52), .47, HALF, pi if side > 0 else 0., 10)
                s.tube(white, [(p.x, front+.115, p.z) for p in bend], .02, 8)
    s.box(white, (-half, front+.06, plate), (half, front+.17, floor+eave), bevel=.006)
    for a, b in ((posts[0], posts[1]), (posts[2], posts[3])):
        for z0, z1, t in ((.10, .15, .028), (.86, .91, .042)):
            s.box(white, (a+.05, front+.115-t, floor+z0), (b-.05, front+.115+t, floor+z1), bevel=.005)
        count = int((b-a-.1)/(.115 if near else .3))
        for i in range(count):
            x = a+.05+(i+.5)*(b-a-.1)/count
            s.box(white, (x-.016, front+.099, floor+.15), (x+.016, front+.131, floor+.86), bevel=.003, grain=2)
    over = .5
    hip_roof(s, -half-over, half+over, front-over+.1, back+over, floor+eave-.10, 2.05, roof)
    for a, b in (((-half-over, front-over+.1), (half+over, front-over+.1)), ((half+over, front-over+.1), (half+over, back+over)),
                 ((half+over, back+over), (-half-over, back+over)), ((-half-over, back+over), (-half-over, front-over+.1))):
        s.beam(white, (*a, floor+eave-.17), (*b, floor+eave-.17), .03, .15)
    with s.at(frame((0, front+1.1, floor+eave-.42))):
        s.tube(paint((.05, .05, .05), .5), [(0, 0, .16), (0, 0, .5)], .005, 6)
        s.lathe(paint((.05, .05, .05), .5), [(0, .17), (.03, .16), (.10, .10), (.10, .085), (0, .085)], 16)
        s.lathe(glow(strength=14.), [(0, -.07), (.045, -.055), (.062, 0), (.045, .06), (.03, .085)], 16)
    if near:
        towel = surface("terry_cloth", (.66, .17, .09), sheen=.5, vary=.02)
        drape(s, towel, 1.7, 2.4, front+.115, floor+.93, .5, .45)
    s.build("Bungalow", out)
    if near:
        place(prop("outdoor_table_chair_set_01"), (-2.05, -.95, floor), .2, scale=.9, into=out)
        place(prop("potted_plant_02"), (2.75, -.45, floor), 1., into=out)
        place(prop("planter_pot_clay"), (1.25, front-.35, 0), scale=1.6, into=out)
        place(prop("potted_plant_02"), (-1.3, front-.4, 0), 2.6, into=out)
    return out


# Waterfront and street


def pier(length: float = 12., width: float = 2., *, seed: int = 1, below: float = 3., ropes: bool = True,
         ladder: bool = True) -> Any:
    """Timber jetty with loose-laid boards, driven piles, rope rails and a boarding ladder at the sea end.

    `below` is how far the piles reach under the deck. They are stained dark below z = -0.75.
    """
    out = asset("Pier")
    s = Shape(seed)
    rng = s.rng
    board = timber((.33, .27, .21), .78, vary=.34)
    old, wet = timber((.21, .165, .12), .85, vary=.2), timber((.045, .042, .03), .35, vary=.2)
    iron, hemp = paint((.11, .065, .04), .75, metal=.4), paint((.42, .32, .19), .95, bump=.0015, grain=140)
    y = 0.
    while y < length:
        w = rng.uniform(.135, .150)
        a, b = -width/2+rng.uniform(-.02, .02), width/2+rng.uniform(-.02, .02)
        with s.at(frame((0, y+w/2, rng.uniform(-.003, .003)), turn=rng.gauss(0, .004), roll=rng.gauss(0, .0025))):
            s.box(board, (a, -w/2, -.038), (b, w/2, 0), bevel=.005)
            for x in (-width*.42, 0., width*.42):
                for k in (-.035, .035):
                    s.tube(iron, [(x+rng.uniform(-.01, .01), k, -.002), (x, k, .0012)], .0048, 8)
        y += w+rng.uniform(.006, .013)
    for x in (-width*.42, 0., width*.42):
        s.box(old, (x-.05, 0, -.24), (x+.05, length, -.038), bevel=.006)
    bents = max(2, round(length/2.4)+1)
    crowns = []
    for i in range(bents):
        y = .12+(length-.24)*i/(bents-1)
        s.box(old, (-width/2-.22, y-.08, -.46), (width/2+.22, y+.08, -.24), bevel=.008)
        for side in (-1, 1):
            x = side*(width/2+.11)
            lean = rng.uniform(-.02, .02)
            up = rng.uniform(.80, .95) if ropes else .02
            with s.at(frame((x, y, 0), roll=lean, turn=rng.uniform(0, 6))):
                s.lathe(wet, [(.135, -below), (.128, -.75)], 20, tone=rng.random())
                s.lathe(old, [(.128, -.75), (.118, 0), (.112, up-.03), (.085, up), (0, up+.012)], 20, tone=rng.random())
                for _ in range(70):
                    t, h = rng.uniform(0, tau), -rng.uniform(.8, 1.5)
                    with s.at(frame((.13*cos(t), .13*sin(t), h), turn=t, roll=HALF)):
                        s.lathe(paint((.36, .34, .29), .9), [(rng.uniform(.006, .015), 0), (.004, .009)], 6)
            crowns.append((side, Vector((x, y, up*.86))))
            if ropes:
                for k in range(3):
                    s.tube(hemp, arc((x, y, up*.86-.02+k*.021), .125, 0, tau, 20, "XY"), .0105, 8, caps=False)
    if ropes:
        for side in (-1, 1):
            line = [p for which, p in crowns if which == side]
            for a, b in pairwise(line):
                rope(s, hemp, sag(a+Vector((side*.02, .12, 0)), b+Vector((side*.02, -.12, 0)), rng.uniform(.14, .2), 24), .0125)
    if ladder:
        steel = metal((.55, .56, .55), .35)
        for x in (-.24, .24):
            s.tube(steel, [(x, length-.35, .0), (x, length-.35, .55), *arc((x, length-.17, .55), .18, pi, 0, 10, "YZ"), (x, length+.01, -1.9)], .019, 12)
        for k in range(6):
            s.box(timber((.25, .2, .15)), (-.24, length-.03, -.35-k*.29), (.24, length+.06, -.32-k*.29), bevel=.004)
    s.build("Pier", out)
    return out


def _worn_paint(color: Color = (.72, .71, .66), loss: float = .5) -> Any:
    """Road paint that has chipped away in patches. Lay it 2 mm above the surface."""

    def make(name: str) -> Any:
        mat, tree, shader = new_material(name)
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Roughness"].default_value = .7
        chips = spread(tree, noise(tree, 38., 8), loss*.35+.36, loss*.35+.42)
        broad = spread(tree, noise(tree, 2.5, 3), .3, .75)
        keep = math(tree, "MAXIMUM", chips, math(tree, "GREATER_THAN", broad, loss*1.2))
        tree.links.new(keep, shader.inputs["Alpha"])
        return mat

    return cached(f"worn paint|{color}|{loss}", make)


def street(length: float = 40., *, seed: int = 1, lane: float = 3.2, pavement: float = 2.6,
           crossing: float | None = 0., lamps: bool = True) -> Any:
    """Two-lane street along X with kerb stones, gutters, slab pavements, markings, drains and lamps."""
    out = asset("Street")
    s = Shape(seed)
    rng = s.rng
    tar = surface("clean_asphalt", (.075, .073, .070), rough=.86, dirt=.30, vary=.08)
    slab = surface("rectangular_paving", (.36, .32, .27), rough=.82, dirt=.22, vary=.04)
    kerb, gutter, mark = concrete((.42, .40, .36)), concrete((.24, .23, .21)), _worn_paint()
    x = np.linspace(-length/2, length/2, max(2, int(length/.5)))
    y = np.linspace(-lane, lane, 15)
    px, py = np.meshgrid(x, y)
    crown = .055*(1-(py/lane)**2)+.004*np.sin(px*1.7+py)+.004*np.sin(px*.6-py*2)
    s.sheet(tar, np.stack((px, py, crown), -1), uv=np.stack((px, py), -1), tone=.5)

    def level(v: float) -> float:
        return .055*(1-(v/lane)**2)

    for _ in range(int(length/9)):
        a, b = rng.uniform(-length/2, length/2-2.5), rng.uniform(-lane+.3, lane-1.8)
        w, h = rng.uniform(.8, 2.4), rng.uniform(.6, 1.3)
        s.box(surface("clean_asphalt", (.045, .044, .043), rough=.9), (a, b, level(b)-.03), (a+w, b+h, max(level(b), level(b+h))+.005), bevel=.004, tone=.4)
    count = int(length/5)
    for i in range(count):
        a = -length/2+(i+.3)*length/count
        if crossing is None or abs(a+1-crossing) > 4.5:
            s.quad(mark, ((a, -.06, level(0)+.004), (a+2.2, -.06, level(0)+.004), (a+2.2, .06, level(0)+.004), (a, .06, level(0)+.004)))
    if crossing is not None:
        for i in range(int(2*lane/.95)):
            v = -lane+.35+i*.95
            s.quad(mark, ((crossing-1.8, v, level(v)+.004), (crossing+1.8, v, level(v)+.004), (crossing+1.8, v+.48, level(v+.48)+.004), (crossing-1.8, v+.48, level(v+.48)+.004)))
    for side in (-1, 1):
        def strip(mat: Any, near_y: float, far_y: float, z0: float, z1: float, step: float, bevel: float, side: int = side) -> None:
            for i in range(round(length/step)):
                a = -length/2+i*step
                jog = rng.uniform(-.003, .003)
                s.box(mat, (a+.003, side*near_y+jog, z0), (a+step-.003, side*far_y+jog, z1+rng.uniform(-.002, .002)), bevel=bevel)
        strip(gutter, lane, lane+.28, -.1, .002, 1., .004)
        strip(kerb, lane+.28, lane+.42, -.1, .12, .9, .018)
        inner, outer = lane+.42, lane+.42+pavement
        s.box(slab, (-length/2, side*inner, -.1), (length/2, side*outer, .118), bevel=.002, grain=0, tone=.5)
        for i in range(int(length/14)):
            a = -length/2+7+i*14.
            for k in range(9):
                s.box(paint((.10, .09, .08), .6, metal=.6), (a+k*.045, side*(lane+.03), -.004), (a+k*.045+.022, side*(lane+.25), .006), bevel=.002)
    s.build("Street", out)
    if lamps:
        lamp = street_lamp()
        n = max(2, int(length/16))
        for i in range(n):
            for side in (-1, 1):
                place(lamp, (-length/2+(i+.5+.25*side)*length/n, side*(lane+.85), .12), HALF*(1+side), into=out)
    return out


def street_lamp(kind: str = "lantern") -> Any:
    """`lantern` is a cast-iron post 3.9 m high; `mast` is a tapered 7 m column with a LED head to -Y."""
    if kind == "lantern":
        return prop("street_lamp_01")
    out = asset("Lamp mast")
    s = Shape(2)
    grey = paint((.24, .25, .25), .45, metal=.5)
    s.lathe(grey, [(.14, 0), (.14, .02), (.085, .03), (.08, 1.2), (.075, 1.22), (.045, 6.8)], 24)
    s.tube(grey, [(0, 0, 6.7), *arc((0, -.5, 6.7), .5, 0, HALF, 10, "YZ"), (0, -1.3, 7.22)], .038, 14)
    s.box(grey, (-.13, -1.85, 7.18), (.13, -1.2, 7.26), bevel=.02)
    s.quad(glow((1., .86, .66), 3.), ((-.1, -1.25, 7.178), (.1, -1.25, 7.178), (.1, -1.8, 7.178), (-.1, -1.8, 7.178)))
    s.build("Lamp mast", out)
    return out


def bench(length: float = 1.7, *, wood: Color = OAK, iron: Color = (.05, .06, .055)) -> Any:
    """Slatted seat facing -Y with cast side frames."""
    out = asset("Bench")
    s = Shape(8)
    slat, cast = timber(wood, .55), paint(iron, .5, coat=.2, bump=.001)
    for i in range(5):
        s.box(slat, (-length/2, -.44+i*.092, .425), (length/2, -.44+i*.092+.075, .45), bevel=.006)
    for i in range(3):
        z = .56+i*.115
        s.beam(slat, (-length/2, .045+i*.034, z), (length/2, .045+i*.034, z), .024, .088, bevel=.006, up=(0, -.28, 1))
    for x in (-length/2+.12, length/2-.12):
        for path in (((x, -.42, 0), (x, -.38, .2), (x, -.40, .41)), ((x, .12, 0), (x, .02, .22), (x, .015, .42), (x, .06, .62), (x, .13, .86)),
                     ((x, -.42, .41), (x, -.15, .405), (x, .02, .42)), ((x, -.40, .42), (x, -.42, .64), (x, -.2, .66), (x, .06, .64))):
            s.tube(cast, path, .017, 10)
    s.build("Bench", out)
    return out


# Swimming pool


def pool(width: float = 8., length: float = 12., depth: float = 1.6, *, seed: int = 1, deck: float = 5.,
         tile: Color = (.10, .42, .50), paving: Color = (.60, .53, .43), ladders: bool = True, steps: bool = True) -> Any:
    """Mosaic pool with stone coping, laid deck slabs, waterline band, ladders, lights and corner steps.

    The deck surrounds the pool for `deck` metres; `depth` is measured at the deep +Y end.
    """
    out = asset("Pool")
    s = Shape(seed)
    rng = s.rng
    x1, y1, shallow = width/2, length/2, min(1.1, depth)
    glass, band = mosaic(tile), mosaic(shade(tile, .35), .05)

    def floor(y: float) -> float:
        t = min(1., max(0., (y+y1*.25)/(y1*.9)))
        return -shallow-(depth-shallow)*t*t*(3-2*t)

    gx, gy = np.meshgrid(np.linspace(-x1, x1, 3), np.linspace(-y1, y1, 41))
    s.sheet(glass, np.stack((gx, gy, np.vectorize(floor)(gy)), -1), uv=np.stack((gx, gy), -1), tone=.5)
    for turn, half, far in ((0., x1, y1), (pi, x1, y1), (HALF, y1, x1), (-HALF, y1, x1)):
        with s.at(frame(turn=turn)):
            for a, b in pairwise(np.linspace(-half, half, 13)):
                end = [floor({0.: far, pi: -far, HALF: v, -HALF: -v}[turn]) for v in (a, b)]
                s.quad(glass, ((a, far, end[0]), (b, far, end[1]), (b, far, -.26), (a, far, -.26)),
                       uv=((a, end[0]), (b, end[1]), (b, -.26), (a, -.26)), tone=.5)
            s.quad(band, ((-half, far, -.26), (half, far, -.26), (half, far, -.045), (-half, far, -.045)),
                   uv=((-half, 0), (half, 0), (half, .2), (-half, .2)), tone=.5)
            for a in np.arange(-half*.6, half*.61, half*.6):
                bed = max(-1., floor({0.: far, pi: -far, HALF: a, -HALF: -a}[turn])+.35)
                with s.at(frame((a, far, bed), tilt=HALF)):
                    s.lathe(metal(), [(0, .022), (.09, .022), (.125, .012), (.125, 0)], 24)
                    s.lathe(paint((.62, .72, .70), .1, coat=1.), [(0, .03), (.05, .029), (.085, .0225)], 24)
    stone = surface("rectangular_paving", paving, rough=.75, detail=.55, vary=.10, dirt=.12, size=3.6)
    edge = concrete(shade(paving, 1.1))
    for turn, half, far in ((0., x1+.33, y1), (pi, x1+.33, y1), (HALF, y1, x1), (-HALF, y1, x1)):
        n = max(1, round(2*half/.5))
        with s.at(frame(turn=turn)):
            for i in range(n):
                a = -half+i*2*half/n
                s.box(edge, (a+.002, far-.035, -.045), (a+2*half/n-.002, far+.328, rng.uniform(-.001, .001)), bevel=.014, grain=0)
    long, wide = .60, .40
    template = Shape(0)
    template.box(stone, (-long/2+.002, -wide/2+.002, -.05), (long/2-.002, wide/2-.002, 0), bevel=.004)
    points, normals, uv, faces, _, _ = template._parts[0]
    spots = []
    for j in range(-int((y1+.33+deck)/wide), int((y1+.33+deck)/wide)+1):
        for i in range(-int((x1+.33+deck)/long)-1, int((x1+.33+deck)/long)+2):
            x, y = (i+.5*(j % 2))*long, j*wide
            if abs(x) > x1+.33-long/2+.03 or abs(y) > y1+.33-wide/2+.03:
                spots.append(np.array(frame((x, y, -.006+rng.uniform(-.0012, .0012)), tilt=rng.gauss(0, .0012), roll=rng.gauss(0, .0012))))
    tones = np.array([rng.random() for _ in spots])
    for ring in faces:
        s.scatter(stone, points, normals, ring, uv, np.array(spots), tones)
    outer = (x1+.33+deck, y1+.33+deck)
    grout = paint((.24, .21, .17), .95)
    for lo, hi in (((-outer[0], -outer[1]), (outer[0], -y1-.3)), ((-outer[0], y1+.3), (outer[0], outer[1])),
                   ((-outer[0], -y1-.3), (-x1-.3, y1+.3)), ((x1+.3, -y1-.3), (outer[0], y1+.3))):
        s.quad(grout, ((lo[0], lo[1], -.011), (hi[0], lo[1], -.011), (hi[0], hi[1], -.011), (lo[0], hi[1], -.011)))
    if steps:
        for i in range(4):
            r = 1.7-i*.32
            z = -.26-i*.24
            fan = [(-x1, -y1), *((-x1+r*cos(a), -y1+r*sin(a)) for a in np.linspace(0, HALF, 15))]
            s.quad(glass, [(x, y, z) for x, y in fan], uv=fan)
            for a, b in pairwise(fan[1:]):
                s.quad(glass, ((*a, z-.24), (*b, z-.24), (*b, z), (*a, z)))
    s.build("Pool", out)
    if ladders:
        steel = pool_ladder()
        place(steel, (x1, y1-1.3, 0), HALF, into=out)
        place(steel, (-x1, y1-1.3, 0), -HALF, into=out)
    return out


def pool_ladder() -> Any:
    """Stainless ladder; the pool wall is the plane y = 0 with water on +Y."""
    out = asset("Pool ladder")
    s = Shape(4)
    steel = metal((.70, .71, .70), .14)
    for x in (-.25, .25):
        top = [(x, -.42, 0), (x, -.42, .45), *arc((x, -.17, .45), .25, pi, 0, 14, "YZ"), (x, .08, -.4), (x, .08, -1.15)]
        s.tube(steel, top, .0215, 16)
        with s.at(frame((x, -.42, 0))):
            s.lathe(steel, [(.055, 0), (.055, .006), (.028, .02), (.022, .03)], 24)
    for k in range(3):
        s.box(steel, (-.25, .045, -.42-k*.28), (.25, .125, -.395-k*.28), bevel=.008)
    s.build("Pool ladder", out)
    return out


def springboard(length: float = 3.2, bend: float = 0.) -> Any:
    """Low diving board over the +Y edge. The tip is `bend` metres below rest. Origin under the fulcrum."""
    out = asset("Springboard")
    s = Shape(6)
    top, trim = paint((.52, .66, .70), .85, bump=.0008, grain=500), paint((.74, .74, .71), .3, coat=.4)
    steel = metal()
    y = np.linspace(-1.1, length-1.1, 30)
    z = .47-bend*np.maximum(0., y/(length-1.1))**2
    for mat, half, lift, thick in ((trim, .25, 0., .045), (top, .215, .0035, .001)):
        x = np.linspace(-half, half, 5)
        grid = np.stack(np.broadcast_arrays(x[None], y[:, None], (z+lift)[:, None]), -1)
        s.sheet(mat, grid, thick=thick, tone=.5)
    for y0 in (-1., 0.):
        for x in (-.2, .2):
            s.tube(steel, [(x, y0, 0), (x, y0, .42)], .024, 14)
        s.tube(steel, [(-.27, y0, .425), (.27, y0, .425)], .024, 14)
        s.box(steel, (-.3, y0-.08, 0), (.3, y0+.08, .012), bevel=.003)
    s.build("Springboard", out)
    return out


# Tennis court


def _clay(color: Color) -> Any:
    """Crushed brick: fine grit, broom lines along the court, worn pale patches behind each baseline."""

    def make(name: str) -> Any:
        base = surface("baseball_playground", color, rough=.95, bump=.55, vary=.02, dirt=.10)
        mat = base.copy()
        mat.name = name
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        tint = shader.inputs["Base Color"].links[0].from_socket
        spot = _node(tree, "SeparateXYZ", i0=_node(tree, "TexCoord").outputs["Object"])
        x, y = spot.outputs[0], spot.outputs[1]
        # Players scuff an area about three metres wide just behind the baselines.
        away = math(tree, "SUBTRACT", math(tree, "ABSOLUTE", y), 12.1)
        worn = math(tree, "ADD", math(tree, "MULTIPLY", math(tree, "MULTIPLY", away, away), .55),
                    math(tree, "MULTIPLY", math(tree, "MULTIPLY", x, x), .06))
        worn = math(tree, "EXPONENT", math(tree, "MULTIPLY", worn, -1.))
        broom = noise(tree, 9., 5, (1., .035, 1.))
        blot = noise(tree, 1.6, 6)
        value = math(tree, "ADD", spread(tree, broom, .3, .7, .90, 1.09), math(tree, "MULTIPLY", worn, spread(tree, blot, .35, .7, .05, .30)))
        value = math(tree, "MULTIPLY", value, spread(tree, noise(tree, .35, 3), .3, .7, .90, 1.10))
        tree.links.new(_node(tree, "HueSaturation", i_Value=value, i_Color=tint, i_Saturation=.96).outputs[0], shader.inputs["Base Color"])
        return mat

    return cached(f"clay|{color}", make)


def _net_height(x: float) -> float:
    return .914+(1.07-.914)*min(1., abs(x)/6.4)


def _mesh_fence(pitch: float, wire: float, color: Color, *, diagonal: bool) -> Any:
    """Netting drawn on a flat panel by transparency, for fences and distant nets."""

    def make(name: str) -> Any:
        mat, tree, shader = new_material(name)
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Roughness"].default_value = .5
        uv = _node(tree, "UVMap", uv_map="metres").outputs[0]
        uv = _node(tree, "Mapping", i_Vector=uv, i_Scale=(1/pitch,)*3, i_Rotation=(0, 0, pi/4 if diagonal else 0)).outputs[0]
        cell = _node(tree, "SeparateXYZ", i0=_node(tree, "VectorMath", operation="FRACTION", i0=uv).outputs[0])
        lines = [math(tree, "LESS_THAN", cell.outputs[i], wire/pitch) for i in (0, 1)]
        tree.links.new(math(tree, "MAXIMUM", *lines), shader.inputs["Alpha"])
        return mat

    return cached(f"netting|{pitch}|{wire}|{color}|{diagonal}", make)


def tennis_court(*, seed: int = 1, color: Color = (.21, .064, .018), fence: bool = True, furniture: bool = True) -> Any:
    """Full-size clay court with run-off, lines, a sagging net, benches, an umpire chair and a wire fence."""
    out = asset("Tennis court")
    s = Shape(seed)
    rng = s.rng
    half_x, half_y = 5.485+3.8, 11.885+6.4
    gx, gy = np.meshgrid(np.linspace(-half_x, half_x, 40), np.linspace(-half_y, half_y, 78))
    s.sheet(_clay(color), np.stack((gx, gy, .003*np.sin(gx*.8+gy*.3)), -1), uv=np.stack((gx, gy), -1), tone=.5)

    # Nailed tape lines, dusted with clay.
    def dusted(name: str) -> Any:
        mat, tree, shader = new_material(name)
        dust = spread(tree, noise(tree, 21., 9), .46, .70, 0, .85)
        patch = math(tree, "MULTIPLY", dust, spread(tree, noise(tree, .8, 3), .35, .65, .35, 1.))
        tree.links.new(mix(tree, patch, (.74, .72, .66), shade(color, 1.1)), shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = .75
        return mat

    tape = cached(f"court tape|{color}", dusted)
    lines = [((sx*x, -11.885), (sx*x, 11.885), .05) for x in (4.115, 5.485) for sx in (-1, 1)]
    lines += [((-5.485, sy*11.885), (5.485, sy*11.885), .10) for sy in (-1, 1)]
    lines += [((-4.115, sy*6.40), (4.115, sy*6.40), .05) for sy in (-1, 1)]
    lines += [((0, -6.40), (0, 6.40), .05)]
    lines += [((0, min(sy*11.83, sy*11.70)), (0, max(sy*11.83, sy*11.70)), .05) for sy in (-1, 1)]
    for (ax, ay), (bx, by), w in lines:
        if ax == bx:
            s.box(tape, (ax-w/2, ay, 0), (ax+w/2, by, .007), bevel=.0015)
        else:
            s.box(tape, (ax-.025, ay-w/2, 0), (bx+.025, ay+w/2, .007), bevel=.0015)
    _net(s)
    kerb = surface("concrete_floor_worn_001", (.42, .41, .38), vary=.06)
    for sx in (-1, 1):
        s.box(kerb, (min(sx*half_x, sx*(half_x+.12)), -half_y-.12, -.3), (max(sx*half_x, sx*(half_x+.12)), half_y+.12, .025), bevel=.012)
        s.box(kerb, (-half_x, min(sx*half_y, sx*(half_y+.12)), -.3), (half_x, max(sx*half_y, sx*(half_y+.12)), .025), bevel=.012)
    s.build("Tennis court", out)
    if furniture:
        side = half_x-.9
        seat = bench(1.8, wood=(.10, .20, .13))
        for y in (-3.4, 3.4):
            place(seat, (side, y, 0), -HALF, into=out)
        place(_umpire_chair(), (7.4, 0, 0), -HALF, into=out)
        gear = Shape(seed+5)
        for y in (-3.1, 3.6):
            with gear.at(frame((side+.05, y, .86), HALF)):
                drape(gear, surface("terry_cloth", rng.choice(((.70, .68, .63), (.05, .20, .34))), sheen=.5), -.3, .25, 0, 0, .5, .35)
        gear.build("Court towels", out)
    if fence:
        f = Shape(seed+7)
        green, wire = paint((.035, .10, .065), .45, coat=.2), _mesh_fence(.05, .0045, (.08, .13, .10), diagonal=True)
        screen = surface("rough_linen", (.025, .095, .055), through=.25, vary=.02, size=.6)
        for turn, w, d in ((0., half_x, half_y), (pi, half_x, half_y), (HALF, half_y, half_x), (-HALF, half_y, half_x)):
            with f.at(frame(turn=turn)):
                n = round(2*w/3)
                for i in range(n+1):
                    x = -w+2*w*i/n
                    f.tube(green, [(x, d, -.2), (x, d, 3.1)], .03, 14)
                for z in (.08, 3.05):
                    f.tube(green, [(-w, d, z), (w, d, z)], .019, 10, caps=False)
                f.quad(wire, ((-w, d, .05), (w, d, .05), (w, d, 3.05), (-w, d, 3.05)))
                if abs(turn) in (0., pi):
                    span = np.linspace(-w+.05, w-.05, 90)
                    grid = [np.stack((span, d-.035-.02*np.abs(np.sin(span*pi*n/(2*w))), np.full_like(span, z)), -1) for z in (.1, 1.2, 2.2)]
                    f.sheet(screen, np.array(grid), tone=.5)
        f.build("Court fence", out)
    return out


def _net(s: Shape) -> None:
    """Knotted net on posts 0.914 m outside the doubles lines, pulled down by the centre strap."""
    cord, white = paint((.018, .02, .02), .85), surface("rough_linen", (.72, .71, .67), vary=.02, bump=.6)
    post, mesh = paint((.03, .085, .055), .4, coat=.4), .045
    end = 5.485+.914
    columns = int(2*end/mesh)
    for i in range(columns+1):
        x = -end+2*end*i/columns
        s.quad(cord, ((x-.0014, 0, .02), (x+.0014, 0, .02), (x+.0014, 0, _net_height(x)-.05), (x-.0014, 0, _net_height(x)-.05)), tone=.5)
    for j in range(20):
        t = j/19.5
        for a, b in ((-end, 0.), (0., end)):
            za, zb = (.03+t*(_net_height(v)-.08) for v in (a, b))
            s.quad(cord, ((a, .0005, za-.0014), (b, .0005, zb-.0014), (b, .0005, zb+.0014), (a, .0005, za+.0014)), tone=.5)
    for a, b in ((-end, 0.), (0., end)):
        s.beam(white, (a, 0, _net_height(a)-.03), (b, 0, _net_height(b)-.03), .012, .058, bevel=.004, tone=.5)
    s.box(white, (-.025, -.009, 0), (.025, .009, _net_height(0)+.004), bevel=.003, tone=.5)
    for x in (-end, end):
        with s.at(frame((x, 0, 0))):
            s.lathe(post, [(.045, -.05), (.045, 1.08), (.04, 1.10), (0, 1.105)], 20)
    s.tube(metal(), [(end+.05, 0, .72), (end+.13, 0, .72), (end+.13, 0, .60)], .008, 8)


def _umpire_chair() -> Any:
    """High timber chair facing -Y."""
    out = asset("Umpire chair")
    s = Shape(9)
    wood, green = timber(OAK, .55), paint((.03, .12, .075), .5)
    for x in (-.36, .36):
        s.beam(wood, (x*1.25, -.62, 0), (x*.82, -.18, 1.9), .055, .055)
        s.beam(wood, (x*1.25, .45, 0), (x*.82, .24, 2.62), .055, .055)
        s.beam(wood, (x*1.12, -.45, .62), (x*1.12, .36, .62), .04)
        s.beam(wood, (x*.9, -.42, 2.02), (x*.86, .28, 2.02), .06, .03)
    for i in range(5):
        z = .3+i*.32
        w = .36*1.25-(.36*.43)*z/1.9
        s.beam(wood, (-w, -.62+.44*z/1.9, z), (w, -.62+.44*z/1.9, z), .09, .03)
    s.box(wood, (-.32, -.24, 1.74), (.32, .27, 1.78), bevel=.006)
    s.box(green, (-.28, -.21, 1.78), (.28, .23, 1.83), bevel=.02)
    for i in range(3):
        s.beam(wood, (-.32, .235, 2.05+i*.17), (.32, .235, 2.05+i*.17), .02, .1)
    s.build("Umpire chair", out)
    return out


def heading(a: Sequence[float], b: Sequence[float]) -> float:
    """Turn about Z that points a front (-Y) from `a` towards `b`."""
    return atan2(b[1]-a[1], b[0]-a[0])+HALF


# Hotel entrance


def hotel_entrance(sign: str = "HOTEL BELVEDERE", *, seed: int = 1, wall: Color = (.68, .50, .31), stone: Color = (.58, .48, .35)) -> tuple[Any, Any]:
    """Old hotel front, 11 m wide and 7.4 m high, for shots from 2 to 15 m.

    The facade is at y = 0 with its sill at z = .32, two steps lead down to flagstones that reach y = -7. Returns
    the collection and `slide(amount)`, which opens the glass doors in the arch from 0 (shut) to 1.
    """
    out = asset("Hotel entrance")
    s = Shape(seed)
    rng = s.rng
    white, ashlar = stucco(wall), surface("white_stucco", stone, rough=.85, dirt=.22, vary=.12, bump=1.4)
    half, high, sill, radius, spring, deep = 5.5, 7.4, .32, 1.62, 2.45, 1.05
    arch = [(radius*cos(a), spring+radius*sin(a)) for a in np.linspace(pi, 0, 33)]
    with s.at(frame((0, 0, sill))):
        ring = [(-2.4, 0), (-radius, 0), *arch, (radius, 0), (2.4, 0), (2.4, high-sill), (-2.4, high-sill)]
        s.quad(white, [(x, 0, z) for x, z in ring], uv=ring, tone=.5)
        path = [(-radius, 0), *arch, (radius, 0)]
        s.sheet(ashlar, np.array([[(x, y, z) for x, z in path] for y in (0., deep)]), tone=.5)
        # Dressed stones around the arch and a keystone.
        for i in range(15):
            a, b = pi-pi*i/15+.006, pi-pi*(i+1)/15-.006
            r1, front = radius+(.40 if i != 7 else .56), -.05-(.05 if i == 7 else 0)
            block = [(r*cos(t), spring+r*sin(t)) for r, t in ((radius, a), (r1, a), (r1, (a+b)/2), (r1, b), (radius, b), (radius, (a+b)/2))]
            tone = rng.random()
            s.quad(ashlar, [(x, front, z) for x, z in block[::-1]], tone=tone)
            for (xa, za), (xb, zb) in pairwise([*block, block[0]]):
                s.quad(ashlar, ((xa, front, za), (xa, .01, za), (xb, .01, zb), (xb, front, zb)), tone=tone)
        for side in (-1, 1):
            for j in range(6):
                w = .40 if j % 2 else .52
                x = side*radius
                s.box(ashlar, (x, -.05, j*spring/6+.003), (x+side*w, .02, (j+1)*spring/6-.003), bevel=.010)
        for side, start in ((-1, -half), (1, 2.4)):
            with s.at(frame((start, 0, 0))):
                gap = ((half-2.4)/2-.6, (half-2.4)/2+.6)
                holes = [(*gap, .75, 2.75), (*gap, 4.92, 6.42)]
                s.wall(white, half-2.4, high-sill, .32, holes)
                for x0, x1, z0, z1 in holes:
                    _casement(s, x0, x1, z0, z1, ashlar, rng.random() < .6)
        # Moulded tablet for the sign.
        for lo, hi in (((-2.45, 5.0), (2.45, 5.06)), ((-2.45, 5.94), (2.45, 6.0)), ((-2.45, 5.06), (-2.39, 5.94)), ((2.39, 5.06), (2.45, 5.94))):
            s.box(ashlar, (lo[0], -.035, lo[1]), (hi[0], .01, hi[1]), bevel=.012)
        s.box(ashlar, (-half, -.09, 4.62), (half, .02, 4.76), bevel=.02)
        for x in (-half, half-.42):
            for j in range(13):
                w = .42 if j % 2 else .30
                a = x if x < 0 else half-w
                s.box(ashlar, (a, -.035, j*.35+.003), (a+w, .02, (j+1)*.35-.003), bevel=.010)
        s.box(ashlar, (-half-.1, -.34, high-sill), (half+.1, .3, high-sill+.12), bevel=.02)
        s.box(ashlar, (-half-.04, -.22, high-sill-.14), (half+.04, .3, high-sill), bevel=.03)
        _foyer(s, out, radius, spring, deep)
    for i, reach in enumerate((.95, .55)):
        s.box(ashlar, (-2.3-(1-i)*.28, -reach, -.1), (2.3+(1-i)*.28, .3, .16*(i+1)), bevel=.018)
    s.box(ashlar, (-half, -.12, -.1), (half, .05, .34), bevel=.012)
    # Flagstones in uneven courses.
    y = -.02
    while y > -7.:
        course, x = rng.uniform(.42, .66), -7.5+rng.uniform(-.4, 0)
        while x < 7.5:
            w = rng.uniform(.45, 1.05)
            with s.at(frame((x+w/2, y-course/2, rng.uniform(-.004, .003)), tilt=rng.gauss(0, .003), roll=rng.gauss(0, .003))):
                s.box(ashlar, (-w/2+.007, -course/2+.007, -.08), (w/2-.007, course/2-.007, 0), bevel=.012)
            x += w
        y -= course
    s.quad(paint((.12, .10, .075), .95, bump=.004, grain=60), ((-7.5, -7.4, -.012), (7.5, -7.4, -.012), (7.5, 0, -.012), (-7.5, 0, -.012)))
    s.box(paint((.09, .055, .03), .95, bump=.006, grain=220), (-.85, -.52, .32), (.85, .30, .338), bevel=.004)
    s.build("Hotel front", out)
    letters = lettering(sign, .40, paint((.60, .42, .16), .3, metal=1., bump=.0002), depth=.05, collection=out)
    letters.location = (0, -.03, sill+5.5)
    for side in (-1, 1):
        place(_wall_lantern(), (side*2.32, -.02, 2.72), into=out)
        place(palm_planter(1.35), (side*2.95, -.62, 0), side*1., into=out)
    leaves = []
    for side in (-1, 1):
        leaf, d = asset("Glass door leaf"), Shape(seed+3)
        alloy = paint((.16, .12, .075), .35, metal=.8, coat=.3)
        window(d, alloy, -.78, .78, .02, 2.31, 0., rail=.06, depth=.045)
        d.tube(metal(), [(-side*.64, -.05, .85), (-side*.64, -.05, 1.5)], .013, 12)
        obj = d.build("Glass door leaf", leaf)
        leaf.objects.unlink(obj)
        out.objects.link(obj)
        leaves.append((side, obj))

    def slide(amount: float) -> None:
        for side, obj in leaves:
            obj.location = (side*(.785+.75*amount), deep+(.02 if side > 0 else -.03), sill)

    slide(0.)
    return out, slide


def _casement(s: Shape, x0: float, x1: float, z0: float, z1: float, stone: Any, lit: bool) -> None:
    """Recessed window with a stone surround, curtains, a shallow room and louvred shutters."""
    white, leaf = surface("wood_table_worn", (.70, .67, .58), rough=.5, detail=.15), surface("wood_table_worn", (.045, .14, .095), rough=.55, detail=.2)
    for a, b, c, d in ((x0-.13, x0, z0, z1), (x1, x1+.13, z0, z1), (x0-.13, x1+.13, z1, z1+.16)):
        s.box(stone, (a, -.035, c), (b, .02, d), bevel=.008)
    s.box(stone, (x0-.18, -.10, z0-.10), (x1+.18, .12, z0), bevel=.012)
    window(s, white, x0, x1, z0, z1, .14, bars=(2, 3), rail=.055)
    room = paint((.30, .24, .17), .9)
    s.quad(room, ((x0-.6, 2.2, z0-.4), (x1+.6, 2.2, z0-.4), (x1+.6, 2.2, z1+.4), (x0-.6, 2.2, z1+.4)))
    s.quad(room, ((x0-.6, .33, z0-.4), (x1+.6, .33, z0-.4), (x1+.6, 2.2, z0-.4), (x0-.6, 2.2, z0-.4)))
    s.quad(room, ((x0-.6, 2.2, z1+.4), (x1+.6, 2.2, z1+.4), (x1+.6, .33, z1+.4), (x0-.6, .33, z1+.4)))
    s.quad(room, ((x0-.6, .33, z0-.4), (x0-.6, 2.2, z0-.4), (x0-.6, 2.2, z1+.4), (x0-.6, .33, z1+.4)))
    s.quad(room, ((x1+.6, 2.2, z0-.4), (x1+.6, .33, z0-.4), (x1+.6, .33, z1+.4), (x1+.6, 2.2, z1+.4)))
    lace = surface("rough_linen", (.70, .66, .56), through=.5, vary=.03, bump=.5)
    for a, b in ((x0-.02, x0+.30), (x1-.30, x1+.02)):
        curtain(s, lace, a, b, .30, z0, z1)
    if lit:
        with s.at(frame(((x0+x1)/2+.2, 1.5, z0+.5))):
            s.lathe(glow(strength=26.), [(.17, 0), (.10, .24)], 20)
    for x, turn in ((x0-.13-(x1-x0)/2, -.05), (x1+.13, .05)):
        with s.at(frame((x, -.045, z0), turn=turn)):
            _shutter(s, leaf, (x1-x0)/2, z1-z0)


def _foyer(s: Shape, out: Any, radius: float, spring: float, deep: float) -> None:
    """Glazed screen in the arch and the hall behind it. Local floor is z = 0."""
    alloy, dark = paint((.16, .12, .075), .35, metal=.8, coat=.3), timber((.13, .065, .035), .4)
    head = 2.32
    s.box(alloy, (-radius, deep-.06, head), (radius, deep+.06, head+.09), bevel=.006)
    fan = [(radius*cos(a), spring+radius*sin(a)) for a in np.linspace(0, pi, 25)]
    glass = [(-radius, deep, head+.09), (radius, deep, head+.09), *((x, deep, z) for x, z in fan)]
    s.quad(glazing(), glass)
    for a in np.linspace(pi/6, 5*pi/6, 5):
        s.beam(alloy, (0, deep, head+.09), (radius*cos(a), deep, spring+radius*sin(a)), .045, .03)
    s.tube(alloy, [(x*.985, deep, spring+(z-spring)*.985) for x, z in fan], .03, 8)
    w, back, top = 3.4, 6.4, 3.9
    floor = paint((.42, .36, .28), .14, coat=.6, bump=0.)
    warm = paint((.50, .36, .21), .85)
    s.quad(floor, ((-w, 0, .001), (w, 0, .001), (w, back, .001), (-w, back, .001)))
    s.quad(warm, ((-w, back, 0), (w, back, 0), (w, back, top), (-w, back, top)))
    s.quad(warm, ((-w, .33, 0), (-w, back, 0), (-w, back, top), (-w, .33, top)))
    s.quad(warm, ((w, back, 0), (w, .33, 0), (w, .33, top), (w, back, top)))
    s.quad(paint((.62, .56, .46), .9), ((-w, back, top), (w, back, top), (w, .33, top), (-w, .33, top)))
    s.box(paint((.30, .035, .03), .95, bump=.003, grain=300), (-.8, deep+.1, 0), (.8, 4.4, .012), bevel=.004)
    s.box(dark, (-1.9, 4.6, 0), (1.9, 5.2, 1.08), bevel=.02)
    s.box(paint((.20, .12, .07), .15, coat=.8), (-2., 4.5, 1.08), (2., 5.3, 1.13), bevel=.012)
    brass = metal((.6, .42, .18), .3)
    for i, j in np.ndindex(10, 4):
        x, z = -1.2+i*.26, 1.5+j*.28
        s.box(dark, (x, back-.12, z), (x+.24, back-.004, z+.26), bevel=.004)
        if s.rng.random() < .7:
            s.box(brass, (x+.10, back-.135, z+.06), (x+.14, back-.12, z+.16), bevel=.003)
    for x in (-1.5, 1.5):
        with s.at(frame((x, 4.9, 1.13))):
            s.lathe(brass, [(0, 0), (.09, 0), (.09, .02), (.015, .05), (.012, .30)], 16)
            s.lathe(glow(strength=26.), [(.17, .27), (.10, .50)], 20)
    for y in (1.9, 3.6):
        with s.at(frame((0, y, top))):
            s.lathe(glow((1., .78, .5), 18.), [(0, -.16), (.16, -.13), (.22, -.05), (.20, 0)], 24)
    place(prop("potted_plant_02"), (-2.5, 2.2, .32), .5, scale=1.7, into=out)
    place(prop("potted_plant_02"), (2.5, 2.6, .32), 2.5, scale=1.5, into=out)


def _wall_lantern() -> Any:
    """Iron and glass lantern on a bracket; the wall is y = 0 and the lamp centre is 0.27 m in front."""
    out = asset("Wall lantern")
    s = Shape(31)
    iron = paint((.035, .035, .035), .5, coat=.2, bump=.0008)
    s.box(iron, (-.04, -.012, -.12), (.04, 0, .16), bevel=.004)
    s.tube(iron, [(0, 0, .10), (0, -.10, .16), (0, -.22, .22), (0, -.27, .20)], .009, 10)
    with s.at(frame((0, -.27, 0))):
        s.lathe(iron, [(0, .20), (.012, .19), (.02, .165), (.085, .10), (.09, .092), (0, .09)][::-1], 4, sharp=10)
        s.lathe(iron, [(0, -.185), (.012, -.17), (.05, -.15), (.055, -.14), (0, -.138)], 4, sharp=10)
        for i in range(4):
            a, b = i*HALF, (i+1)*HALF
            top, low = [(.080*cos(t), .080*sin(t), .092) for t in (a, b)], [(.052*cos(t), .052*sin(t), -.14) for t in (a, b)]
            s.quad(glazing((.95, .90, .78)), (low[0], low[1], top[1], top[0]))
            s.tube(iron, [low[0], top[0]], .004, 6)
        s.lathe(glow((1., .72, .42), 30.), [(0, -.07), (.022, -.05), (.026, -.01), (.012, .03), (0, .035)], 14)
    s.build("Wall lantern", out)
    return out


# Light buildings for aerial shots


def _crate(s: Shape, mat: Any, lo: Sequence[float], hi: Sequence[float], *, top: Any = None, tone: float | None = None) -> None:
    """Plain block without bevels or a floor, ten triangles."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    tone = s.rng.random() if tone is None else tone
    for ring in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        (ax, ay), (bx, by) = ring
        s.quad(mat, ((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)), tone=tone)
    s.quad(top or mat, ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), tone=tone)


def _facade(s: Shape, start: Any, turn: float, bays: int, floors: int, base: float, mats: dict[str, Any], *,
            width: float = 3.9, storey: float = 3.05, reach: float = 1.5) -> None:
    """Rows of recessed windows with balconies along +X from `start`, facing -Y in the turned frame."""
    with s.at(frame((*start[:2], base), turn)):
        for j, i in np.ndindex(floors, bays):
            x, z = i*width, j*storey
            s.quad(mats["glass"], ((x+.5, -.02, z), (x+width-.5, -.02, z), (x+width-.5, -.02, z+2.35), (x+.5, -.02, z+2.35)))
            if reach:
                s.quad(mats["rail"], ((x, -reach, z), (x+width, -reach, z), (x+width, -reach, z+1.), (x, -reach, z+1.)), tone=s.rng.random())
                _crate(s, mats["wall"], (x-.08, -reach, z), (x+.08, 0, z+storey-.22), tone=.5)
        if reach:
            for j in range(floors+1):
                z = j*storey
                _crate(s, mats["wall"], (-.1, -reach-.04, z-.22), (bays*width+.1, 0, z), top=mats["deck"], tone=.5)
                s.quad(mats["wall"], ((-.1, 0, z-.22), (bays*width+.1, 0, z-.22), (bays*width+.1, -reach-.04, z-.22), (-.1, -reach-.04, z-.22)), tone=.4)


def _lagoon_pool(s: Shape, at: tuple[float, float], size: tuple[float, float], mats: dict[str, Any], lobes: float = .12, loungers: int = 12) -> None:
    """Freeform pool with a pale rim, sunbeds and parasols on the terrace around it."""
    a = np.arange(48)*tau/48
    r = 1+lobes*np.cos(2*a+.6)+lobes*.6*np.sin(3*a)
    x, y = at[0]+size[0]*r*np.cos(a), at[1]+size[1]*r*np.sin(a)
    s.quad(mats["water"], [(float(p), float(q), .055) for p, q in zip(x, y, strict=True)])
    rim = np.array([[(at[0]+size[0]*k*p, at[1]+size[1]*k*q, .075) for p, q in zip(np.append(r*np.cos(a), r[0]), np.append(r*np.sin(a), 0), strict=True)] for k in (1.10, 1.)])
    rim[:, -1] = rim[:, 0]
    s.sheet(mats["rim"], rim, tone=.5)
    for i in range(loungers):
        b = i*tau/loungers+s.rng.uniform(-.08, .08)
        k = 1.32+lobes
        with s.at(frame((at[0]+size[0]*k*cos(b), at[1]+size[1]*k*sin(b), .04), turn=b+HALF+s.rng.uniform(-.2, .2))):
            for dx in (-.55, .55):
                _crate(s, mats["linen"], (dx-.32, -.95, .16), (dx+.32, .55, .34))
                s.quad(mats["linen"], ((dx-.32, .55, .34), (dx+.32, .55, .34), (dx+.32, 1.0, .72), (dx-.32, 1.0, .72)))
            if i % 2 == 0:
                s.tube(mats["pole"], [(0, .5, 0), (0, .5, 2.3)], .025, 5, caps=False)
                with s.at(frame((0, .5, 0))):
                    s.lathe(mats["shade"], [(1.35, 1.98), (.7, 2.26), (0, 2.42)], 10, sharp=10)


def _tiled_hip(s: Shape, mats: dict[str, Any], x0: float, x1: float, y0: float, y1: float, z: float, rise: float, mat: str = "tile") -> None:
    for a, b, _ in _hip_planes(x0, x1, y0, y1, z, rise)[0]:
        u = (b-a).normalized()
        inset = min(x1-x0, y1-y0)/2
        v = Vector((-u.y, u.x, 0))*inset+Vector((0, 0, rise))
        length = (b-a).length
        corners = [a, b, b-u*inset+v, *([a+u*inset+v] if length-2*inset > .01 else [])]
        s.quad(mats[mat], corners, uv=[((p-a).dot(u), (p-a).dot(v.normalized())) for p in corners], tone=.5)


AERIAL = ("slab", "tower", "terraces", "courtyard", "villa", "cabanas")


def aerial(kind: str = "slab", *, seed: int = 1, wall: Color = WHITE, accent: Color = TEAL) -> Any:
    """Light building for shots from about 80 m up, front to -Y, origin at ground level and at most 20,000 triangles.

    `kind` is one of AERIAL: "slab" (45 x 35 m plot), "tower" (40 x 40), "terraces" (45 x 40), "courtyard" (50 x 45),
    "villa" (20 x 20) or "cabanas" (40 x 30). Every kind has a terrace with a pool.
    """
    if kind not in AERIAL:
        raise ValueError(f"No aerial building {kind}; choose from {AERIAL}")
    out = asset(f"Aerial {kind}")
    s = Shape(seed)
    rng = s.rng
    mats = {
        "wall": stucco(wall), "rail": paint(blend((.55, .62, .60), accent, .35), .25, vary=.3), "rim": concrete((.62, .57, .47)),
        "glass": paint((.035, .048, .055), .10, vary=.7, bump=0.), "deck": surface("terracotta_floor_tiles", (.40, .22, .13), rough=.7),
        "roof": concrete((.48, .46, .41)), "tile": surface("clay_roof_tiles_02", None, vary=.1, dirt=.25), "water": _pool_blue(),
        "paving": surface("rectangular_paving", (.56, .47, .35), rough=.8, dirt=.2), "linen": paint((.70, .69, .64), .9),
        "shade": paint(blend((.70, .66, .56), accent, .25), .9), "pole": paint((.35, .22, .12), .7),
        "straw": surface("thatch_roof_angled", (.33, .23, .12), rough=.95, dirt=.25), "wood": timber(WEATHERED, .8),
    }

    def rooftop(x0: float, x1: float, y0: float, y1: float, z: float) -> None:
        for lo, hi in (((x0, y0), (x1, y0+.25)), ((x0, y1-.25), (x1, y1)), ((x0, y0), (x0+.25, y1)), ((x1-.25, y0), (x1, y1))):
            _crate(s, mats["wall"], (*lo, z), (*hi, z+.8), tone=.5)
        _crate(s, mats["wall"], (x0+2, y0+2, z), (x0+7, min(y1-1.5, y0+6), z+2.6), top=mats["roof"], tone=.5)
        for _ in range(int((x1-x0)/5)):
            x, y = rng.uniform(x0+8, x1-2.5), rng.uniform(y0+1.5, y1-2.5)
            _crate(s, mats["linen"], (x, y, z), (x+1.4, y+.9, z+1.2))

    def patio(x0: float, x1: float, y0: float, y1: float) -> None:
        _crate(s, mats["paving"], (x0, y0, -.6), (x1, y1, .04), tone=.5)

    if kind == "slab":
        w, d, floors, base = 10*3.9, 12., 6, 4.2
        patio(-22.5, 22.5, -20, 8)
        top = base+floors*3.05
        _crate(s, mats["wall"], (-w/2, 0, 0), (w/2, d, top), top=mats["roof"], tone=.5)
        for x in np.arange(-w/2, w/2+.1, 3.9):
            _crate(s, mats["wall"], (x-.2, -1.5, 0), (x+.2, -1.1, base-.2), tone=.5)
        s.quad(mats["glass"], ((-w/2+.3, -.03, 0), (w/2-.3, -.03, 0), (w/2-.3, -.03, base-.4), (-w/2+.3, -.03, base-.4)), tone=.4)
        _facade(s, (-w/2, 0), 0., 10, floors, base, mats)
        _facade(s, (w/2, d), pi, 10, floors, base, mats, reach=0.)
        _crate(s, stucco(accent), (w/2, 1, 0), (w/2+4.5, 9, top+3), top=mats["roof"], tone=.5)
        _crate(s, mats["wall"], (-4, -5.5, 3.1), (4, -1.5, 3.4), tone=.5)
        rooftop(-w/2, w/2, 0, d, top)
        _lagoon_pool(s, (0, -12.5), (9., 4.6), mats, .10, 16)
    elif kind == "tower":
        n, m, floors, base = 6, 4, 13, 5.
        w, d = n*3.9, m*3.9
        patio(-20, 20, -22, 18)
        _crate(s, mats["wall"], (-w/2-5, -d/2-3, 0), (w/2+5, d/2+4, base-.2), top=mats["paving"], tone=.5)
        s.quad(mats["glass"], ((-w/2-4, -d/2-3.03, .2), (w/2+4, -d/2-3.03, .2), (w/2+4, -d/2-3.03, base-1), (-w/2-4, -d/2-3.03, base-1)), tone=.4)
        top = base+floors*3.05
        _crate(s, mats["wall"], (-w/2, -d/2, base-.2), (w/2, d/2, top), top=mats["roof"], tone=.5)
        for start, turn, count in (((-w/2, -d/2), 0., n), ((w/2, -d/2), HALF, m), ((w/2, d/2), pi, n), ((-w/2, d/2), -HALF, m)):
            _facade(s, start, turn, count, floors, base, mats)
        rooftop(-w/2, w/2, -d/2, d/2, top)
        _lagoon_pool(s, (0, -16.5), (8., 3.6), mats, .08, 12)
    elif kind == "terraces":
        patio(-22, 22, -20, 14)
        for j in range(6):
            bays = 10-j
            w, y = bays*3.9, j*2.6-4
            _crate(s, mats["wall"], (-w/2, y, j*3.1), (w/2, 13, (j+1)*3.1), top=mats["deck"], tone=.5)
            _facade(s, (-w/2, y), 0., bays, 1, j*3.1, mats, reach=0.)
            _crate(s, mats["wall"], (-w/2, y, (j+1)*3.1), (w/2, y+.3, (j+1)*3.1+.75), top=paint((.05, .10, .025), .9), tone=.5)
            for x in (-w/2, w/2-.3):
                _crate(s, mats["wall"], (x, y, (j+1)*3.1), (x+.3, 13, (j+1)*3.1+.9), tone=.5)
        _lagoon_pool(s, (0, -12.5), (8.5, 4.), mats, .13, 14)
    elif kind == "courtyard":
        patio(-24, 24, -21, 20)
        for start, turn, bays, box in (((-19.5, 8), 0., 10, (-22, 22, 8, 18)), ((-13, -12), HALF, 5, (-23, -13, -12, 8)), ((13, 7.5), -HALF, 5, (13, 23, -12, 8))):
            x0, x1, y0, y1 = box
            _crate(s, mats["wall"], (x0, y0, 0), (x1, y1, 9.6), top=mats["roof"], tone=.5)
            _facade(s, start, turn, bays, 3, .3, mats, reach=1.3)
            _tiled_hip(s, mats, x0-.7, x1+.7, y0-.7, y1+.7, 9.4, 2.6)
        for x in (-23, 23):
            turn = -HALF if x < 0 else HALF
            _facade(s, (x, 7.5 if x < 0 else -12), turn, 5, 3, .3, mats, reach=0.)
        _lagoon_pool(s, (0, -4), (7., 5.), mats, .15, 14)
    elif kind == "villa":
        patio(-9.5, 9.5, -10, 8)
        _crate(s, mats["wall"], (-6, 0, 0), (4.5, 7, 6.2), tone=.5)
        _crate(s, mats["wall"], (4.5, 1.5, 0), (9, 7, 3.2), tone=.5)
        _facade(s, (-5.6, 0), 0., 3, 2, .1, mats, width=3.3, reach=1.4)
        _facade(s, (4.6, 1.5), 0., 1, 1, .1, mats, width=4.2, reach=0.)
        for start, turn in (((4.52, .3), HALF), ((4.2, 7.02), pi)):
            _facade(s, start, turn, 2, 2, .1, mats, width=3.2, reach=0.)
        _tiled_hip(s, mats, -6.6, 5.1, -.6, 7.6, 6.1, 2.2)
        _tiled_hip(s, mats, 4.4, 9.5, .9, 7.5, 3.1, 1.4)
        _lagoon_pool(s, (0, -5.6), (4.2, 2.1), mats, .05, 5)
    else:
        patio(-9, 9, -12, 3)
        _lagoon_pool(s, (0, -4.5), (5., 3.), mats, .15, 9)
        for i in range(7):
            a = pi*(-.12+1.24*i/6)
            with s.at(frame((15.5*cos(a), -4+14*sin(a), 0), turn=a+HALF+rng.uniform(-.2, .2)+pi)):
                _crate(s, mats["wood"], (-3.3, -5.2, .2), (3.3, 2.8, .55), tone=rng.random())
                _crate(s, stucco(blend(wall, (.62, .40, .20), .5)), (-3, -2.6, .5), (3, 2.6, 3.1), tone=.5)
                s.quad(mats["glass"], ((-2.2, -2.63, .6), (2.2, -2.63, .6), (2.2, -2.63, 2.7), (-2.2, -2.63, 2.7)))
                for x in (-3, 0, 3):
                    s.tube(mats["wood"], [(x, -5., .5), (x, -5., 3.1)], .07, 6, caps=False)
                _tiled_hip(s, mats, -4, 4, -5.7, 3.6, 2.95, 2.9, "straw")
                _tiled_hip(s, mats, -4.1, 4.1, -5.8, 3.7, 2.75, 2.9, "straw")
    s.build(f"Aerial {kind}", out)
    return out



def _pool_blue() -> Any:
    """Opaque stand-in for shallow pool water seen from the air."""

    def make(name: str) -> Any:
        mat, tree, shader = new_material(name)
        lines = noise(tree, 2.2, 4)
        tree.links.new(mix(tree, spread(tree, lines, .35, .7), (.03, .30, .38), (.10, .46, .52)), shader.inputs["Base Color"])
        shader.inputs["Roughness"].default_value = .06
        tree.links.new(_node(tree, "Bump", i_Height=noise(tree, 3.4, 3), i_Distance=.02).outputs[0], shader.inputs["Normal"])
        return mat

    return cached("pool from the air", make)
