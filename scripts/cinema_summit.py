"""The summit pool's takes: the crown, the statue park, the island council and the bulletin."""

from collections.abc import Callable
from importlib import import_module

BUILDERS = {"abking": ("cinema_peak", "abking"), "abprwund": ("cinema_park", "abprwund"), "abchalle": ("cinema_council", "council"),
            "abhurry": ("cinema_studio", "abhurry")}


def setup(name: str) -> Callable[[float], None]:
    module, builder = BUILDERS[name]
    return getattr(import_module(module), builder)()
