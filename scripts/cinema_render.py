"""Render one camera take in Blender, including its full-resolution still."""

import argparse
import importlib
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cinema_shots import TAKES, count, rate

SETS = {
    "journey": ("horizon", "pilot", "approach", "lookout", "bank", "beach", "arrival_title", "abende"),
    "sunrise": ("sunset", "seabird", "headland", "afterglow", "solar", "eclipse", "corona",
                "starlight"),
    "eclipse": ("solar_title",),
    "street": ("abbbonly", "abluxus", "oel"),
    "summit": ("abking", "abprwund", "abchalle"),
    "passengers": ("aboeko", "abpleite", "pleite"),
    "pastures": ("abfries", "abrente", "abhurry"),
    "beach": ("ableute", "saufbier", "haitauch", "miss"),
    "pool": ("abgeld", "piranhas"),
    "corridor": ("spreng", "stink", "tuschel", "ratten"),
    "surf": ("absurfer", "surfwm"),
    "sport": ("abcamper", "tennis"),
    "bay": ("estuary", "sailing", "coastal_title", "aerial", "crossing"),
    "reef": ("reef",),
    "lagoon": ("lagoon",),
    "terrace": ("terrace",),
    "harbor": ("port", "ferry"),
    "airfield": ("grass_strip", "flyby", "airstrip_title"),
}
STILL = {"aboeko": .65, "abcamper": .17, "ableute": .55, "flyby": .41, "crossing": .45, "oel": .34, "abbbonly": .99, "abluxus": .34,
         "lookout": .68, "horizon": .78, "abende": .68, "arrival_title": .88,
         "abgeld": .625, "piranhas": .82, "abprwund": .24, "abking": .78, "abpleite": .82, "abchalle": .62,
         "spreng": .84, "stink": .89, "tuschel": .32, "ratten": .9, "abfries": .93, "abrente": .68}


def render() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take", choices=sorted(TAKES))
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="CPU", choices=("CPU", "HIP", "CUDA", "OPTIX", "METAL", "ONEAPI"))
    parser.add_argument("--gpu", default="", help="Use devices whose names contain this text")
    parser.add_argument("--samples", type=int, default=128, help="Sample ceiling for adaptive sampling")
    parser.add_argument("--frames", default="", help="Comma-separated frame numbers, or still, to render")
    parser.add_argument("--width", type=int, default=1152)
    parser.add_argument("--proof", action="store_true", help="Render the first, middle and last frames only")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.width % 8 or args.width <= 0 or args.samples <= 0:
        parser.error("Use a positive multiple of eight for width and a positive sample count")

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
    cycles = scene.cycles
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = .02
    cycles.samples = args.samples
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
    pose = importlib.import_module(f"cinema_{module}").setup(name)
    steps = count(name) - 1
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
        scene.frame_set(number + 1)
        pose(STILL.get(name, .5) if still else number / steps)
        # An interrupted write must not pass for a finished frame.
        partial = path / f"partial-{frame}.png"
        scene.render.filepath = str(partial)
        bpy.ops.render.render(write_still=True)
        partial.replace(target)


if __name__ == "__main__":
    render()
