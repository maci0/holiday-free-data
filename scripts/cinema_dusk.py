"""The sun going down and the sky it leaves, first and last shots of the evening opening."""

from collections.abc import Callable
from math import cos, pi, radians, sin, tau

import bpy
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
    sky = dusk_sky(.006, pi / 2)
    # A long lens gives the real half-degree sun the size the shot needs.
    camera = _camera(200)
    sea = open_sea(5.2, -pi / 2 - .38, swell=1.1, swell_period=8.5, swell_heading=-pi / 2 + .3, water=OCEAN, seed=5,
                   sun=sky.sun, reach=2600, foam=.5, rows=1200)
    bpy.context.scene.view_settings.exposure = -.55

    def pose(q: float) -> None:
        now = q * seconds
        sky.aim(.0068 - .0056 * q)
        pan, tilt, roll = _sway(now, .035)
        _look(camera, (-1.6 + 1.7 * q, 0, 3.6), .85 - .12 * q + pan, .62 + .10 * q + tilt, roll)
        sea.pose(now)

    return pose


def _afterglow() -> Callable[[float], None]:
    seconds = TAKES["afterglow"][1]
    dusk_sky(-.012, pi / 2, warmth=.35)
    camera = _camera(44)
    sea = open_sea(4.2, -pi / 2 - .38, swell=.8, swell_heading=-pi / 2 + .3, water=OCEAN, seed=5, foam=0)

    def pose(q: float) -> None:
        now = q * seconds
        ease = q * q * (3 - 2 * q)
        _look(camera, (0, 0, 4), 4, 7 + 9 * ease, 0)
        bpy.context.scene.view_settings.exposure = -.5 + .75 * ease
        sea.pose(now)

    return pose


def setup(name: str) -> Callable[[float], None]:
    scene = bpy.context.scene
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    if name == "sunset":
        return _sunset()
    if name == "afterglow":
        return _afterglow()
    raise ValueError(name)
