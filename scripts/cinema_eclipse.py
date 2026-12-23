"""Total eclipse seen through a solar telescope, orbital sunset and the title in space."""

from collections.abc import Callable
from math import radians

import bpy
from cinema_orbit import heading_vector, lettering
from mathutils import Vector


def sunlight(direction: tuple[float, float, float], strength: float) -> bpy.types.Object:
    data = bpy.data.lights.new("Sun", "SUN")
    data.energy, data.angle = strength, radians(.53)
    lamp = bpy.data.objects.new("Sun", data)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    return lamp


def title() -> Callable[[float], None]:
    scene = bpy.context.scene
    sign = lettering(2.4, "orbit")
    data = bpy.data.cameras.new("Camera")
    camera = scene.camera = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(camera)
    data.lens = 50
    sunlight(heading_vector(222, 24), 4)
    world = scene.world = bpy.data.worlds.new("Space")
    world.use_nodes = True

    def pose(q: float) -> None:
        sign.root.location = (0, 6, -.6)
        camera.location = (-.5 + .3 * q, .6, 0)
        camera.rotation_euler = (Vector((0, 6, .1)) - camera.location).to_track_quat("-Z", "Y").to_euler()

    return pose


def setup(name: str) -> Callable[[float], None]:
    return {"solar_title": title}[name]()
