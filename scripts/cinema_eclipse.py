"""Total eclipse seen through a solar telescope, orbital sunset and the title in space."""

from collections.abc import Callable
from math import acos, cos, degrees, pi, radians, sin

import bpy
from cinema_look import budget, camera, grade, lens
from cinema_orbit import eclipsed_sun, heading_vector, lettering, orbital_sky
from cinema_shots import TAKES
from film_timing import ENGLISH_SUNFLOW_SHOTS as START
from mathutils import Vector

LENGTH = {name: TAKES[name][1] for name in START}


def sunlight(direction: tuple[float, float, float], strength: float) -> bpy.types.Object:
    data = bpy.data.lights.new("Sun", "SUN")
    data.energy, data.angle = strength, radians(.53)
    lamp = bpy.data.objects.new("Sun", data)
    bpy.context.scene.collection.objects.link(lamp)
    lamp.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    return lamp


def image_of_light(samples: int) -> bpy.types.Node:
    """Settings for pictures made only of shaders: no noise to remove, and fine detail to keep.

    Returns the lens glare node so a pose can change its strength.
    """
    grade()
    lens(vignette=.12, bloom=.10, dispersion=.0015)
    budget(samples=samples, shutter=0)
    cycles = bpy.context.scene.cycles
    cycles.use_adaptive_sampling = cycles.use_denoising = False
    return next(n for n in bpy.context.scene.compositing_node_group.nodes if n.bl_idname == "CompositorNodeGlare")


def smoothstep(x: float) -> float:
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def telescope(name: str) -> Callable[[float], None]:
    """The sun in hydrogen light, the moon's advance across it, and totality in white light.

    The moon travels right to left. One unit is a solar radius; the plane stands 100 units away.
    """
    eye = camera(1000, 64)
    sun = eclipsed_sun(100.)
    glare = image_of_light(28)

    def frame(width: float, x: float, z: float) -> None:
        """Show this many solar radii across the picture, centred on a point of the sky."""
        eye.data.lens = eye.data.sensor_width * 100 / width
        eye.location = (x, 0, z)
        eye.rotation_euler = (pi / 2, 0, 0)

    def pose(q: float) -> None:
        seconds = START[name] + q * LENGTH[name]
        sun.set("Age", seconds)
        sun.set("Spin", 5 - .55 * seconds)
        if name == "solar":
            # Pull back from the limb prominences to the whole disc.
            p = smoothstep(q)
            frame(1.62 * (2.95 / 1.62) ** p, .34 * (1 - p), .74 * (1 - p) ** 1.2)
        elif name == "eclipse":
            frame(2.95 + .10 * q, 0, 0)
            sun.set("Moon", (2.12 - 2.035 * q, 0, .34 - .335 * q))
            # Open the exposure as the crescent thins, or the last seconds before totality look dull.
            sun.set("Disc_Gain", 1 + .55 * smoothstep((q - .7) / .3))
        else:
            totality(q)

    def totality(q: float) -> None:
        # Second contact on the left limb, then third contact on the right from the flare cue.
        sun.set("Alpha", 0.)
        sun.set("Moon_Size", 1.028)
        # The moon covers the sun while x stays within .028, which is from q .02 to .80, when the flare cue sounds.
        x = .0295 - .0719 * q + .0040 * (1 - smoothstep(q / .06))
        sun.set("Moon", (x, 0, .004 - .008 * q))
        sun.set("Flare", 1.)
        settled = smoothstep(q / .22)
        burst = smoothstep((q - .80) / .20)
        sun.set("Disc_Gain", 30.)
        sun.set("Corona_Gain", .55 + .45 * settled)
        # Earthlight, and early on the light the air scatters across the moon.
        sun.set("Earthshine", .008 + .020 * settled * (1 - burst))
        glare.inputs["Strength"].default_value = .30
        frame(4.9 + .7 * q, 0, 0)

    glare.inputs["Strength"].default_value = .10
    return pose


# An evening in early May over the Caribbean, seen by an orbiter that flies east and looks back west.
SITE, SUN_AT, WESTWARD = 13.5, (3.0, 16.0), 284.


def overhead(star: tuple[float, float], sidereal: float) -> tuple[float, float, float]:
    """Direction of a right ascension in hours and declination in degrees, in the sky's own axes."""
    turn, dec, lat, head = radians((sidereal - star[0]) * 15), radians(star[1]), radians(SITE), radians(WESTWARD)
    north = cos(lat) * sin(dec) - sin(lat) * cos(dec) * cos(turn)
    east = -cos(dec) * sin(turn)
    up = sin(lat) * sin(dec) + cos(lat) * cos(dec) * cos(turn)
    return east * cos(head) - north * sin(head), north * cos(head) + east * sin(head), up


def sidereal_at(elevation: float) -> float:
    """Sidereal time in hours at which the evening sun stands at this elevation in degrees."""
    lat, dec = radians(SITE), radians(SUN_AT[1])
    return SUN_AT[0] + degrees(acos((sin(radians(elevation)) - sin(lat) * sin(dec)) / (cos(lat) * cos(dec)))) / 15


def nightfall() -> Callable[[float], None]:
    """The sun's last glint on the Earth's limb, then the twilight arc slides right over moonlit cloud as Orion sets."""
    eye = camera(25, 64, gate="full")
    sky, strength = orbital_sky(Altitude=400., Latitude=SITE, Heading=WESTWARD, Towns=.050,
                                Airglow=.00055, Stars=.16, Star_Core=.00080)
    glare = image_of_light(40)

    def pose(q: float) -> None:
        # The sun is gone 1.4 seconds in; the lens then opens for the stars.
        elevation = -19.25 - 1.1 * smoothstep(q / .17) - 7.2 * smoothstep((q - .08) / .92)
        sidereal = sidereal_at(elevation)
        sky.set("Sidereal", sidereal)
        sky.set("Longitude", -66 + (sidereal - sidereal_at(-19)) * 15)
        sky.set("Sun", overhead(SUN_AT, sidereal))
        opening = 8 ** smoothstep((q - .10) / .50)
        strength.default_value = 10 * opening
        # The moon sinks as the lens opens, or the Earth would end up as bright as by day.
        sky.set("Moonlight", .028 * opening ** -.62)
        glare.inputs["Strength"].default_value = .35 - .28 * smoothstep(q / .25)
        pan = radians(28 - 42 * smoothstep(.04 + .92 * q))
        eye.rotation_euler = (pi / 2 + radians(-13 + 2 * q), radians(-3 + 5 * q), -pan)

    return pose


def title() -> Callable[[float], None]:
    """The title hangs in low orbit over the Bahamas while the evening terminator crosses below."""
    sign = lettering(2.4, "orbit")
    eye = camera(44.5, 5.6, gate="full")
    grade()
    lens(vignette=.12, bloom=.05)
    sun = heading_vector(228, 17)
    sunlight(sun, pi)
    sky, _ = orbital_sky(Altitude=300., Latitude=13.5, Longitude=-75.5, Sun=sun, Disc=0.)
    # The horizon lies 17.3 degrees below the horizontal from this height. ISLAND stands just clear of its bright line,
    # which would swallow the feet of the letters in a small picture.
    tilt = radians(-9.9)
    ahead = Vector((0, cos(tilt), sin(tilt)))

    def pose(q: float) -> None:
        distance = 5.35 - .45 * q
        sign.root.location = ahead * distance + Vector((0, 0, -.44))
        sign.root.rotation_euler = (tilt, 0, radians(-9 + 7 * q))
        eye.location = (-.16 + .16 * q, 0, 0)
        eye.rotation_euler = (pi / 2 + tilt, 0, 0)
        eye.data.dof.focus_distance = distance
        sky.set("Longitude", -75.9 + .5 * q)

    return pose


def setup(name: str) -> Callable[[float], None]:
    if name == "starlight":
        return nightfall()
    return title() if name == "solar_title" else telescope(name)
