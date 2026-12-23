"""Distant land in soft grey-green, and savings on whatever the camera keeps far away.

    far_island(garden, (520, 1500, -1.2), radius=360, peak=170, seed=8)
    garden.jungle(start, end, haze=AIR, veil=VEIL)
    cap_textures(1024, keep=("sky", "skin_"))        # once, at the end of the set
"""

from collections.abc import Sequence
from typing import Any

import bpy
import cinema_interiors as kit
import numpy as np
from cinema_flora import Garden

# Light that the air adds, as radiance where a white card in the sun reads 1, and the metres that hide 63 percent of the land.
# The exposure of a day scene is two and a half times this, so a brighter haze turns hills into snow.
AIR, VEIL = (.150, .195, .205), 6500.


def _forest() -> Any:
    """Closed forest from a kilometre away: crowns blur into soft patches, and only the steepest ground shows rock."""
    s = kit.Shader("Far forest")
    place = s.add("TexCoord", out="Object")
    height = s.add("SeparateXYZ", out="Z", Vector=place)
    steep = s.add("SeparateXYZ", out="Z", Vector=s.add("NewGeometry", out="Normal"))
    # Crowns are about 12 m wide, stands of trees about 90 m.
    crowns, stands = s.noise(.085, 3., place), s.noise(.011, 4., place)
    green = s.mix(s.span(stands, .36, .64), (.030, .050, .021), (.062, .080, .036))
    green = s.mix(s.math("MULTIPLY", s.span(crowns, .34, .68), .55), green, (.084, .100, .050))
    green = s.mix(s.math("MULTIPLY", s.span(steep, .66, .46), .6), green, (.115, .108, .088))
    shore = s.math("ADD", height, s.math("MULTIPLY", stands, 2.))
    color = s.mix(s.span(shore, 3.4, 2.2), green, (.300, .262, .195))
    bump = s.add("Bump", Strength=.7, Distance=5., Height=crowns)
    material = s.shade(Base_Color=color, Roughness=.95, Specular_IOR_Level=.05, Normal=bump)
    # The haze is added in front of the finished surface.
    tree = material.node_tree
    output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    body = output.inputs[0].links[0].from_socket
    far = tree.nodes.new("ShaderNodeCameraData").outputs["View Distance"]
    clear = tree.nodes.new("ShaderNodeMath")
    clear.operation = "EXPONENT"
    share = tree.nodes.new("ShaderNodeMath")
    share.operation = "DIVIDE"
    share.inputs[1].default_value = -VEIL
    tree.links.new(far, share.inputs[0])
    tree.links.new(share.outputs[0], clear.inputs[0])
    air = tree.nodes.new("ShaderNodeEmission")
    air.inputs[0].default_value = (*AIR, 1)
    mix = tree.nodes.new("ShaderNodeMixShader")
    for a, b in ((clear.outputs[0], mix.inputs[0]), (air.outputs[0], mix.inputs[1]), (body, mix.inputs[2]), (mix.outputs[0], output.inputs[0])):
        tree.links.new(a, b)
    # Without this every triangle counts as a lamp.
    material.cycles.emission_sampling = "NONE"
    return material


def far_island(garden: Garden, at: Sequence[float], *, radius: float, peak: float, seed: int, turn: float = 0., cells: int = 260) -> Any:
    """The kit's island for a kilometre and more: its relief is smoothed to what a lens resolves there, and it stands alone.

    Single palms are left out. At that distance they are dark specks.
    """
    obj: Any = garden.island(tuple(at), radius=radius, peak=peak, turn=turn, seed=seed, palms=0, cells=cells)
    mesh = obj.data
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(cells + 1, cells + 1, 3)
    z = points[..., 2].copy()
    for _ in range(3):
        wide = np.pad(z, 1, mode="edge")
        z = (4 * z + wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]) / 8
    points[..., 2] = z
    mesh.vertices.foreach_set("co", points.ravel())
    mesh.materials.clear()
    mesh.materials.append(bpy.data.materials.get("Far forest") or _forest())
    mesh.update()
    return obj


def cap_textures(side: int, *, keep: tuple[str, ...] = ()) -> None:
    """Shrink every loaded picture to at most this many pixels a side, except names that start with one of keep."""
    for image in bpy.data.images:
        if image.source != "FILE" or image.name.startswith(keep):
            continue
        width, height = image.size
        if max(width, height) > side:
            image.scale(max(1, width * side // max(width, height)), max(1, height * side // max(width, height)))
