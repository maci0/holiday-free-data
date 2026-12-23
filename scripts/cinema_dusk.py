"""The sun going down and the sky it leaves, first and last shots of the evening opening."""

from collections.abc import Callable
from math import cos, exp, pi, radians, sin, tau
from random import Random
from typing import Any

import bpy
import numpy as np
from cinema_flora import Garden
from cinema_look import budget, grade, lens
from cinema_orbit import Lettering, lettering
from cinema_shore import OCEAN, dusk_sky, open_sea
from cinema_shots import TAKES
from mathutils import Vector


def _camera(lens: float) -> bpy.types.Object:
    data = bpy.data.cameras.new("Dusk camera")
    data.lens, data.clip_start = lens, .5
    camera = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(camera)
    bpy.context.scene.camera = camera
    return camera


def _look(camera: bpy.types.Object, place: tuple[float, float, float], pan: float, tilt: float, roll: float) -> None:
    """Aim by degrees from +y and from the horizon."""
    camera.location = place
    ahead = Vector((sin(radians(pan)) * cos(radians(tilt)), cos(radians(pan)) * cos(radians(tilt)), sin(radians(tilt))))
    camera.rotation_euler = ahead.to_track_quat("-Z", "Y").to_euler()
    camera.rotation_euler.rotate_axis("Z", radians(roll))


def _sway(seconds: float, scale: float) -> tuple[float, float, float]:
    """Slow drift of a tripod head on a deck, in degrees."""
    return (scale * (.6 * sin(tau * .21 * seconds + .4) + .4 * sin(tau * .37 * seconds)),
            scale * (.6 * sin(tau * .26 * seconds + 1.9) + .4 * sin(tau * .43 * seconds + .7)),
            scale * .8 * sin(tau * .17 * seconds + 2.6))


def _sunset() -> Callable[[float], None]:
    seconds = TAKES["sunset"][1]
    # The disc is dim enough to keep its yellow. Any brighter and it clips to the white of its halo.
    sky = dusk_sky(.006, pi / 2, photo=.42, glow=(7., 2.5, .07), tint=(1., .54, .13), disc=20., fire=((1., .50, .02), (1., .72, .04)),
                   mirror=2.8)
    # A long lens gives the real half-degree sun the size the shot needs.
    camera = _camera(200)
    sea = open_sea(4.2, -pi / 2 - .38, swell=1.1, swell_period=8.5, swell_heading=-pi / 2 + .3, water=OCEAN, seed=5,
                   sun=sky.sun, reach=2600, foam=.5, rows=1200, blur=.01, ripples=.45)
    # A sun this low would light only the tips of the crests, because the grid hides the gaps that let it through.
    sea.object.visible_shadow = False
    sky.glitter(sea, start=(60., 200.), strength=68.)

    def pose(q: float) -> None:
        now = q * seconds
        sky.aim(.0068 - .0056 * q)
        # The camera opens a little as the sun goes.
        grade(-2.05 + .15 * q)
        pan, tilt, roll = _sway(now, .035)
        _look(camera, (-1.6 + 1.7 * q, 0, 3.6), .85 - .12 * q + pan, .62 + .10 * q + tilt, roll)
        sea.pose(now)

    return pose


def _afterglow() -> Callable[[float], None]:
    """The camera climbs from the last light on the sea to the title sign on the dune as its lamps warm up."""
    seconds = TAKES["afterglow"][1]
    dusk_sky(-.012, pi / 2, warmth=.35)
    camera = _camera(44)
    sea = open_sea(4.2, -pi / 2 - .38, swell=.7, swell_heading=-pi / 2 + .3, water=OCEAN, seed=5, foam=0)
    sign = lettering(9.2, "shore", mount=True, clearance=.32)
    sign.root.location = 0, 17, 3.2
    lamps = _sign_lamps(sign)
    garden = Garden(seed=12, wind=3.5, heading=.6)
    garden.ground((60, 26), _dune, "sand", center=(0, 21), focus=1.)
    rng = Random(4)
    blades = [(x, y, float(_dune(x, y))) for x, y in ((rng.uniform(-14, 14), rng.uniform(13, 26)) for _ in range(150))]
    garden.scatter("dune", blades, size=(.6, 1.3))

    def pose(q: float) -> None:
        now = q * seconds
        # The letters have to stand complete 1.8 s in, where the poster frame is taken.
        climb = min(1., now / 1.65)
        climb = climb * climb * climb * (climb * (6 * climb - 15) + 10)
        pan, tilt, roll = _sway(now, .05)
        _look(camera, (.9 - .5 * climb - .35 * q, -.6 + 1.1 * q, 4.2), -1.2 + 1.2 * climb + pan,
              3.2 + 9.4 * climb + .5 * q + tilt, roll)
        for index, lamp in enumerate(lamps):
            lamp.data.energy = lamp["watts"] * _strike(now - .55 - .11 * index)
        # The camera stops down as the lamps come up.
        grade(-2.33 - 1.02 * climb - .1 * q)
        garden.sway(now)
        sea.pose(now)

    return pose


def _dune(x: Any, y: Any) -> Any:
    """Low sand ridge under the sign that falls away toward the water."""
    crest = 1.7 + .35 * np.sin(x * .23 + .8) + .22 * np.sin(x * .61 + y * .3)
    return crest * np.exp(-((y - 18.5) / 5.5)**2) - .9 * np.clip((y - 24) / 10, 0, 1) - .4


def _strike(age: float) -> float:
    """A filament comes up in a third of a second, with one dip as the supply sags."""
    if age <= 0:
        return 0.
    return (1 - exp(-age / .13)) * (1 - .35 * exp(-((age - .24) / .05)**2))


def _sign_lamps(sign: Lettering) -> list[bpy.types.Object]:
    """Three hooded floodlights on the ground in front of the sign."""
    lamps = []
    for x in (-3.1, 0, 3.1):
        data = bpy.data.lights.new("Sign floodlight", "SPOT")
        data.shadow_soft_size, data.spot_size, data.spot_blend = .11, 1.9, .6
        data.color = 1, .66, .34
        lamp = bpy.data.objects.new(data.name, data)
        bpy.context.scene.collection.objects.link(lamp)
        lamp.location = sign.root.location + Vector((x, -4.6, .1))
        aim = sign.root.location + Vector((x * .92, 0, 5.4))
        lamp.rotation_euler = (aim - lamp.location).to_track_quat("-Z", "Y").to_euler()
        lamp["watts"] = 14_000.
        lamps.append(lamp)
    return lamps


def setup(name: str) -> Callable[[float], None]:
    lens()
    # Both sample counts keep a frame 1152 pixels wide under three minutes on four cores.
    if name == "sunset":
        budget(samples=64)
        return _sunset()
    if name == "afterglow":
        budget(samples=96)
        return _afterglow()
    raise ValueError(name)
