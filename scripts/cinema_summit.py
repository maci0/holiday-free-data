"""The summit pool's takes: the crown, the statue park, the island council and the bulletin."""

from collections.abc import Callable
from importlib import import_module

import bpy

BUILDERS = {"abking": ("cinema_peak", "abking"), "abprwund": ("cinema_park", "abprwund"), "abchalle": ("cinema_council", "council"),
            "abhurry": ("cinema_studio", "abhurry")}


def setup(name: str) -> Callable[[float], None]:
    module, builder = BUILDERS[name]
    pose = getattr(import_module(module), builder)()
    # On the clothes' triangle meshes the exact limit surface costs over a gigabyte per garment and changes nothing visible.
    for obj in bpy.data.objects:
        for modifier in obj.modifiers:
            if isinstance(modifier, bpy.types.SubsurfModifier):
                modifier.use_limit_surface = False
    return pose
