"""Render one camera take in Blender, including its full-resolution still."""

import argparse
import importlib
import resource
import sys
import time
from collections.abc import Callable
from pathlib import Path
from zlib import crc32

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cinema_look import grade, graded
from cinema_shots import TAKES, count, rate

SETS = {
    "journey": ("horizon", "pilot", "approach", "lookout", "bank", "beach", "arrival_title", "abende"),
    "dusk": ("sunset", "afterglow"),
    "lighthouse": ("headland",),
    "wildlife": ("seabird", "haitauch", "piranhas", "ratten"),
    "eclipse": ("solar", "eclipse", "corona", "starlight", "solar_title"),
    "street": ("abbbonly", "abluxus", "oel"),
    "summit": ("abking", "abprwund", "abchalle", "abhurry"),
    "idyll": ("aboeko", "abfries", "abrente"),
    "broke": ("abpleite", "pleite"),
    "strongman": ("ableute",),
    "jobsite": ("saufbier",),
    "pageant": ("miss",),
    "fortune": ("abgeld",),
    "intrigue": ("spreng", "tuschel"),
    "stench": ("stink",),
    "regatta": ("absurfer", "surfwm"),
    "camp": ("abcamper",),
    "court": ("tennis",),
    "bay": ("estuary", "sailing", "coastal_title", "aerial", "crossing"),
    "reef": ("reef",),
    "lagoon": ("lagoon",),
    "terrace": ("terrace",),
    "harbor": ("port", "ferry"),
    "airfield": ("grass_strip", "flyby", "airstrip_title"),
}
STILL = {"aboeko": .65, "abcamper": .17, "ableute": .55, "flyby": .41, "crossing": .45, "oel": .34, "abbbonly": .99, "abluxus": .34,
         "lookout": .68, "horizon": .78, "abende": .68, "arrival_title": .88,
         "abgeld": .625, "piranhas": .79, "abprwund": .24, "abking": .78, "abpleite": .82, "abchalle": .62,
         "spreng": .84, "stink": .89, "tuschel": .32, "ratten": .9, "abfries": .93, "abrente": .68, "abhurry": .9, "miss": .68}


class Shutter:
    """Pose the take whenever Blender changes the frame, including both ends of the open shutter.

    Cycles steps the scene through the shutter while it exports a frame. Posing from the frame handler
    makes every kind of motion available to it, needs no keys, and leaves nothing behind for the next
    frame, so frames can render in any order.

    Two kinds of motion stay sharp: an object that the pose deletes and creates again, and a mesh whose number of
    vertices changes while the shutter is open. Keep the object and swap its data, and give a mesh that changes
    size a "velocity" point attribute in metres per second.
    """

    def __init__(self, scene: bpy.types.Scene, pose: Callable[[float], object], steps: int) -> None:
        self.scene, self.pose, self.steps = scene, pose, steps
        self.seen: dict[str, tuple[int, int]] = {}
        bpy.app.handlers.frame_change_pre.append(self.follow)

    def follow(self, scene: bpy.types.Scene, *_: object) -> None:
        self.pose(min(1., max(0., (scene.frame_current_final - 1) / self.steps)))

    def expose(self, number: int) -> None:
        """Bring the scene to a frame, and let Cycles know which meshes the pose reshapes."""
        # At shutter open Blender counts the previous frame, so a pose that keeps state reads this instead.
        self.scene["film_frame"] = number
        self.scene.frame_set(number + 1)
        if not self.scene.render.use_motion_blur:
            return
        half = self.scene.render.motion_blur_shutter / 2
        self.seen.clear()
        for offset in (-half, half):
            self.pose(min(1., max(0., (number + offset) / self.steps)))
            self.mark()
        self.scene.frame_set(number + 1)

    def mark(self) -> None:
        """Cycles only blurs a mesh that has a deforming modifier, not one whose vertices were rewritten."""
        for obj in self.scene.objects:
            if obj.type != "MESH" or obj.hide_render or "Shutter" in obj.modifiers or obj.data.shape_keys:
                continue
            count = len(obj.data.vertices)
            points = np.empty(count * 3, np.float32)
            obj.data.vertices.foreach_get("co", points)
            shape = count, crc32(points)
            before = self.seen.setdefault(obj.name, shape)
            if before[0] == count and before != shape:
                still = obj.modifiers.new("Shutter", "SIMPLE_DEFORM")
                still.deform_method, still.angle = "TWIST", 0


# Faces before subdivision from which a mesh counts as fine. Skin has 13,378.
FINE = 5000


def spare_memory(scene: bpy.types.Scene) -> None:
    """Subdivide triangle meshes and fine ones such as skin without their limit surface.

    One pair of shoes took 5.3 GB with it and .1 GB without, three people at detail 1 .43 GB more. Half of the skin moves less
    than .13 mm at detail 1 and .03 mm at detail 2. Coarse meshes keep it: they cost little and would change shape.
    """
    for obj in scene.objects:
        for modifier in obj.modifiers:
            if modifier.type == "SUBSURF" and modifier.use_limit_surface:
                faces = obj.data.polygons
                modifier.use_limit_surface = len(faces) < FINE and all(len(face.vertices) != 3 for face in faces)


def render() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take", choices=sorted(TAKES))
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="CPU", choices=("CPU", "HIP", "CUDA", "OPTIX", "METAL", "ONEAPI"))
    parser.add_argument("--gpu", default="", help="Use devices whose names contain this text")
    parser.add_argument("--samples", type=int, default=0, help="Override the take's sample ceiling")
    parser.add_argument("--frames", default="", help="Comma-separated frame numbers, or still, to render")
    parser.add_argument("--width", type=int, default=1152)
    parser.add_argument("--proof", action="store_true", help="Render the first, middle and last frames only")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.width % 8 or args.width <= 0 or args.samples < 0:
        parser.error("Use a positive multiple of eight for width and no negative sample count")

    name = args.take
    path = args.output.resolve()
    path.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.fps = rate(name)
    scene.frame_start, scene.frame_end = 1, count(name)
    scene.render.resolution_percentage = 100
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.width * 3 // 4
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 0
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = .5
    cycles = scene.cycles
    # One noise pattern for every frame keeps still parts of the picture still after denoising.
    cycles.seed = 0
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = .02
    cycles.samples = 128
    cycles.max_bounces = 10
    cycles.diffuse_bounces = 4
    cycles.glossy_bounces = 4
    cycles.transmission_bounces = 8
    cycles.transparent_max_bounces = 16
    cycles.sample_clamp_indirect = 8
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cycles.denoising_prefilter = "ACCURATE"
    if args.device != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = args.device
        prefs.refresh_devices()
        for device in prefs.devices:
            device.use = device.type == args.device and args.gpu.lower() in device.name.lower()
        if not any(device.use for device in prefs.devices):
            parser.error(f"No matching {args.device} device")
        cycles.device = "GPU"
        cycles.denoising_use_gpu = args.device in {"CUDA", "OPTIX"}

    module = next(key for key, names in SETS.items() if name in names)
    steps = count(name) - 1
    # setup() may change any of the settings above for its own take.
    shutter = Shutter(scene, importlib.import_module(f"cinema_{module}").setup(name), steps)
    if not graded(scene):
        view = scene.view_settings
        print(f"cinema_{module} sets its own view transform; replaced by grade({view.exposure:.2f})", flush=True)
        grade(view.exposure, kelvin=view.white_balance_temperature if view.use_white_balance else 6500,
              tint=view.white_balance_tint if view.use_white_balance else 10)
    spare_memory(scene)
    if args.samples:
        cycles.samples = args.samples
    if args.frames:
        frames = args.frames.split(",")
    elif args.proof:
        frames = [f"{i:04}" for i in (0, steps // 2, steps)]
    else:
        frames = [*(f"{i:04}" for i in range(steps + 1)), "still"]
    for frame in frames:
        target = path / f"{frame}.png"
        if target.exists():
            continue
        still = frame == "still"
        number = round(STILL.get(name, .5) * steps) if still else int(frame)
        if not 0 <= number <= steps:
            parser.error(f"Frame {number} is outside the take")
        scene.render.resolution_percentage = 200 if still else 100
        started = time.monotonic()
        shutter.expose(number)
        posed = time.monotonic()
        # An interrupted write must not pass for a finished frame.
        partial = path / f"partial-{frame}.png"
        scene.render.filepath = str(partial)
        bpy.ops.render.render(write_still=True)
        partial.replace(target)
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        print(f"Frame {frame}: pose {posed - started:.1f} s, render {time.monotonic() - posed:.1f} s, "
              f"peak {peak:.0f} MB", flush=True)


if __name__ == "__main__":
    render()
