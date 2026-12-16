"""Decode and resample finished cinematic shots."""

import subprocess
from collections.abc import Generator
from itertools import repeat
from math import ceil
from pathlib import Path

from cinema_shots import INSERTS, count, shots
from PIL import Image


def artwork_timeline(film: str, *, english: bool = False) -> list[tuple[float, str]]:
    return [(start, f"cinema/{name}") for start, name in shots(film, english=english)]


def frame_index(seconds: float, fps: int) -> int:
    return ceil(seconds * fps - 1e-7)


def shot_frames(
    path: Path, size: tuple[int, int], source_frames: int, output_frames: int,
) -> Generator[Image.Image, None, None]:
    width, height = size
    frame_bytes = width * height * 3
    command = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror",
        "-threads", "1", "-i", str(path), "-map", "0:v:0", "-fps_mode", "passthrough",
        "-filter_threads", "1", "-vf", f"scale={width}:{height}:flags=lanczos:in_color_matrix=bt709",
        "-c:v", "rawvideo", "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        assert decoder.stdout is not None
        current = -1
        raw = b""
        try:
            for index in range(output_frames):
                # Each cut includes the shot's first and final composition.
                wanted = round(index * (source_frames - 1) / max(1, output_frames - 1))
                while current < wanted:
                    raw = decoder.stdout.read(frame_bytes)
                    if len(raw) != frame_bytes:
                        raise ValueError(f"{path}: incomplete source frame {current + 1}")
                    current += 1
                yield Image.frombytes("RGB", size, raw)
            if decoder.stdout.read(1):
                raise ValueError(f"{path}: unexpected frames after index {current}")
            if decoder.wait():
                raise subprocess.CalledProcessError(decoder.returncode, command)
        finally:
            if decoder.poll() is None:
                decoder.kill()


def cinema_frames(
    art: Path, film: str, size: tuple[int, int], fps: int, total_frames: int, *, english: bool = False,
) -> Generator[Image.Image, None, None]:
    timeline = shots(film, english=english)
    boundaries = [frame_index(start, fps) for start, _ in timeline] + [total_frames]
    for (_, name), begin, end in zip(timeline, boundaries[:-1], boundaries[1:], strict=True):
        yield from shot_frames(art / "cinema" / f"{name}.webm", size, count(name), end - begin)


def cinema_insert_frames(
    art: Path, film: str, size: tuple[int, int], fps: int, total_frames: int,
) -> Generator[Image.Image | None, None, None]:
    insert = INSERTS.get(film)
    if insert is None:
        yield from repeat(None, total_frames)
        return
    begin, end = (frame_index(time, fps) for time in insert)
    yield from repeat(None, begin)
    yield from shot_frames(art / "cinema" / f"{film}.webm", size, count(film), end - begin)
    yield from repeat(None, total_frames - end)
