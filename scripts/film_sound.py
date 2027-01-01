"""Mix each film from its placed effects and ambience, with the score under them."""

import json
import re
import subprocess
import wave
from array import array
from dataclasses import dataclass
from math import fsum, log10, sqrt
from operator import mul
from pathlib import Path
from random import Random
from sys import byteorder
from tempfile import TemporaryDirectory
from typing import NotRequired, TypedDict

from film_intro_score import intro_audio
from film_samples import BANK, RATE, note, take
from film_timing import duration
from music import RATE as INTRO_RATE

MIX_RATE = 48_000
# Loudness in LUFS of the effects with their ambience, and of the score before it gives way to them.
SCENE_LOUDNESS, SCORE_LOUDNESS = -19., -26.
# Peak of a finished mix in dBFS.
LIMIT = -4.
# Foreground RMS in dBFS from which the score gives way.
DUCK_FROM = -30.


class Bed(TypedDict):
    file: str
    start: float
    end: float
    gain_db: float


class Event(TypedDict):
    file: str
    at: float
    gain_db: float
    pan: NotRequired[float]


class CueSheet(TypedDict):
    beds: list[Bed]
    events: list[Event]


CUES: dict[str, CueSheet] = json.loads((BANK / "cues.json").read_text())


@dataclass(frozen=True)
class Scene:
    notes: tuple[int, ...]
    style: str = "ksharp"
    level: float = -22.


# Chord tones, lead instrument and level of the score of each report and ending.
SCENES = {
    "abbbonly": Scene((60, 64, 67, 69)),
    "abcamper": Scene((55, 59, 62, 69)),
    "abchalle": Scene((57, 61, 64, 69), style="player"),
    "abende": Scene((55, 59, 62, 67), style="player"),
    "abfries": Scene((55, 60, 62, 67)),
    "abgeld": Scene((60, 64, 67, 72), style="player"),
    "abhurry": Scene((50, 57, 62, 65), style="player"),
    "ableute": Scene((57, 60, 64, 67), style="marimba", level=-20.),
    "abluxus": Scene((57, 61, 64, 71)),
    "aboeko": Scene((55, 59, 62, 69), style="player"),
    "abpleite": Scene((50, 53, 57, 60), style="player", level=-23.),
    "abprwund": Scene((60, 64, 69, 71), style="player"),
    "abrente": Scene((55, 59, 62, 67)),
    "absurfer": Scene((55, 58, 62, 65), level=-21.),
    "haitauch": Scene((43, 50, 53, 57), style="player"),
    "miss": Scene((60, 64, 67, 72), style="marimba", level=-20.),
    "oel": Scene((48, 55, 58, 62), style="player"),
    "piranhas": Scene((48, 51, 55, 61), style="player"),
    "pleite": Scene((48, 51, 55, 62), style="player", level=-23.),
    "ratten": Scene((53, 56, 60, 62)),
    "saufbier": Scene((55, 59, 62, 65)),
    "spreng": Scene((43, 46, 50, 55), style="player", level=-20.),
    "stink": Scene((50, 53, 57, 59)),
    "surfwm": Scene((57, 60, 64, 67), level=-21.),
    "tennis": Scene((57, 61, 64, 69)),
    "tuschel": Scene((55, 58, 62, 65), style="player"),
}


# Each tempo carries two bars of (beat, chord degree, strength).
SCORE_PHRASES = {
    "shore": (.74, (((0., 0, .65), (1.22, 2, .68), (2.3, 1, .49), (3.12, 3, .72)),
                   ((.25, 1, .61), (1.0, 2, .71), (2.4, 0, .60)))),
    "warm": (.58, (((0., 0, .68), (.68, 2, .59), (1.1, 1, .61), (2.38, 3, .68), (3.0, 2, .63)),
                   ((.13, 0, .70), (1.28, 1, .68), (2.12, 2, .62), (2.82, 1, .64)))),
    "formal": (.61, (((0., 0, .66), (.06, 1, .61), (.10, 2, .46), (2.0, 3, .66), (2.85, 2, .51)),
                     ((.10, 1, .67), (.91, 3, .70), (2.04, 2, .62), (3.18, 0, .48)))),
    "dance": (.47, (((.46, 1, .65), (.91, 2, .57), (1.45, 3, .76), (2.19, 2, .67), (3.43, 1, .49)),
                     ((.45, 2, .69), (1.43, 0, .60), (1.95, 1, .58), (2.6, 3, .67), (3.17, 1, .48)))),
    "worry": (.77, (((0., 0, .59), (1.28, 2, .48), (3.1, 1, .64)),
                     ((.12, 0, .62), (1.64, 2, .48), (2.20, 1, .54)))),
    "sports": (.51, (((.35, 0, .50), (1.10, 2, .53), (2.51, 1, .50), (3.4, 3, .56)),
                      ((.51, 1, .56), (1.04, 3, .52), (1.56, 2, .48), (3.0, 0, .49)))),
    "report": (.88, (((0., 0, .54), (.16, 1, .52), (2.38, 2, .49)),
                      ((.24, 1, .48), (1.92, 3, .53), (2.07, 2, .46)))),
}

SCORE_THEMES = {
    "abbbonly": "warm", "abcamper": "warm", "abchalle": "shore", "abende": "shore",
    "abfries": "shore", "abgeld": "formal", "abhurry": "worry", "ableute": "dance",
    "abluxus": "formal", "aboeko": "shore", "abpleite": "worry", "abprwund": "formal",
    "abrente": "warm", "absurfer": "sports", "haitauch": "worry", "miss": "dance",
    "oel": "report", "piranhas": "worry", "pleite": "report", "ratten": "worry",
    "saufbier": "warm", "spreng": "report", "stink": "report", "surfwm": "sports",
    "tennis": "sports", "tuschel": "report",
}


def add(track: list[float], clip: array, at: float, gain: float) -> None:
    start = round(at * RATE)
    for i in range(max(0, -start), min(len(clip), len(track) - start)):
        track[start + i] += clip[i] * gain


def score(name: str, scene: Scene, frames: int, rng: Random) -> list[float]:
    track = [0.] * frames
    theme = SCORE_THEMES[name]
    beat, bars = SCORE_PHRASES[theme]
    root, third, fifth, color = scene.notes
    chords = ((root, third, fifth, color), (third, fifth, color, root + 12),
              (fifth, color, root + 10, third + 12), (root, third, fifth, color))
    lead = "marimba" if name in {"aboeko", "ratten", "stink", "tennis"} else scene.style
    dancing = theme in {"sports", "dance", "warm"}
    gain = {"dance": .24, "warm": .22, "formal": .21, "shore": .20,
            "sports": .19, "worry": .206, "report": .188}[theme]
    cadence = frames / RATE - 1.86
    bar = 0
    start = .24 + rng.uniform(0., .17)
    while start < cadence - beat:
        chord = chords[bar % len(chords)]
        bass = chord[0] - 12
        add(track, note("pizzt", bass, beat * 1.5), start, gain * .92)
        if start + 2.6 * beat < cadence:
            add(track, note("pizzt", bass + 7, beat), start + beat * 2.52, gain * .53)
        for i, pitch in enumerate(chord[1:]):
            add(track, note("player", pitch, beat * 2.2), start + .037 * i, gain * .24)
        for position, index, accent in bars[bar % len(bars)]:
            at = start + position * beat + rng.uniform(-.015, .018)
            if at > cadence - .24:
                break
            pitch = chord[index] - (12 if bar % 3 == 1 and index == 3 else 0)
            add(track, note(lead, pitch, beat * 1.18), at, gain * accent * rng.uniform(.87, 1.09))
        if theme in {"report", "worry"}:
            add(track, note("vlnens", chord[2], 2.9 * beat), start + .09, gain * .32)
        if dancing:
            for step in range(8):
                at = start + step * beat / 2 + rng.uniform(-.013, .014)
                if at > cadence - .28:
                    break
                add(track, take("shake" if step % 2 else "rattle"), at, gain * (.15 if step % 2 else .075))
                if step in (0, 3, 6):
                    add(track, take("tap" if step == 3 else "conga"), at, gain * (.32 if step else .44))
                if step == 5 and theme == "dance":
                    add(track, take("clave"), at, gain * .18)
        start += 4 * beat
        bar += 1
    add(track, note("pizzt", root - 12, 1.2), cadence, gain)
    for delay, pitch in ((.07, fifth), (.19, third), (.33, root)):
        add(track, note(lead, pitch, 1.1), cadence + delay, gain * .53)
    if dancing or name.startswith("ab"):
        add(track, note("ksharp", root + 12, .95), cadence + .64, gain * .48)
    return track


def pcm(signal: list[float], rms_db: float, peak_db: float) -> bytes:
    """Apply a single gain for the requested RMS and peak in dBFS, then encode 16-bit PCM."""
    peak = max(map(abs, signal), default=0.)
    if not peak:
        return bytes(2 * len(signal))
    rms = sqrt(fsum(value * value for value in signal) / len(signal))
    ceiling = int(32767 * 10 ** (min(0., peak_db) / 20))
    gain = min(32767 * 10 ** (rms_db / 20) / rms, ceiling / peak)
    samples = array("h", (round(value * gain) for value in signal))
    if byteorder == "big":
        samples.byteswap()
    return samples.tobytes()


def measure(path: Path) -> tuple[float, float]:
    """Integrated loudness in LUFS and sample peak in dBFS."""
    report = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=sample", "-f", "null", "-"],
                            capture_output=True, check=True, text=True).stderr
    summary = report[report.rindex("Summary:"):]
    average, peak = (float(re.findall(rf"{label}:\s+(-?[\d.]+) ", summary)[0]) for label in ("I", "Peak"))
    return average, peak


def place(name: str, seconds: float, scene: Path, events: Path) -> None:
    """Lay the cue sheet of a film: everything into `scene`, the foreground events alone into `events`."""
    inputs: list[str] = []
    graph: list[str] = []
    for index, bed in enumerate(CUES[name]["beds"]):
        inputs += ["-i", str(BANK / bed["file"])]
        length = bed["end"] - bed["start"]
        # A bed that opens or closes the film fades with it. Between beds the picture cuts, so the sound does too.
        rise, fall = (.02 if bed["start"] else .12), (.02 if bed["end"] < seconds else .40)
        graph.append(f"[{index}]atrim=0:{length},afade=in:d={rise},afade=out:st={length - fall:.3f}:d={fall},"
                     f"volume={bed['gain_db']}dB,adelay={bed['start']}s:all=1[p{index}]")
    beds = len(graph)
    for index, event in enumerate(CUES[name]["events"], beds):
        inputs += ["-i", str(BANK / event["file"])]
        pan = event.get("pan", 0.)
        graph.append(f"[{index}]pan=stereo|c0={min(1., 1 - pan)}*c0|c1={min(1., 1 + pan)}*c1,"
                     f"volume={event['gain_db']}dB,adelay={event['at']}s:all=1[p{index}]")
    count = len(graph)
    frame = f"apad=whole_dur={seconds},atrim=0:{seconds}"
    graph.append("".join(f"[p{i}]" for i in range(beds, count))
                 + f"amix={count - beds}:duration=longest:normalize=0,{frame},asplit[key][top]")
    graph.append("".join(f"[p{i}]" for i in range(beds)) + f"[top]amix={beds + 1}:duration=longest:normalize=0,{frame}[all]")
    output = ("-c:a", "pcm_f32le", "-ar", str(MIX_RATE))
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(graph),
                    "-map", "[all]", *output, str(scene), "-map", "[key]", *output, str(events)], check=True)


def duck(music: Path, events: Path, lift: float) -> None:
    """Lower the score in place by 3 dB for every 4 dB that the lifted events exceed DUCK_FROM."""
    # FFmpeg's sidechaincompress wrote different files from the same input and sometimes never finished.
    key = array("f", subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(events), "-f", "f32le", "-"]))
    with wave.open(str(music), "rb") as source:
        layout = source.getparams()
        samples = array("h", source.readframes(layout.nframes))
    if byteorder == "big":
        key.byteswap()
        samples.byteswap()
    step = 2 * MIX_RATE // 100
    drop, last = 0., 1.
    for index in range(len(key) // step):
        block = key[index * step:(index + 1) * step]
        level = 10 * log10(max(sum(map(mul, block, block)) / step, 1e-12)) + lift
        wanted = max(0., .75 * (level - DUCK_FROM))
        # Per 10 ms: down within 15 ms, back within 450 ms.
        drop += (wanted - drop) * (.49 if wanted > drop else .022)
        gain = 10 ** (-drop / 20)
        start, end = (round(edge * layout.framerate / 100) for edge in (index, index + 1))
        for frame in range(start, min(end, layout.nframes)):
            now = last + (gain - last) * (frame - start) / (end - start)
            for at in range(frame * layout.nchannels, (frame + 1) * layout.nchannels):
                samples[at] = round(samples[at] * now)
        last = gain
    if byteorder == "big":
        samples.byteswap()
    with wave.open(str(music), "wb") as output:
        output.setparams(layout)
        output.writeframes(samples.tobytes())


def soundtrack(name: str, seed: int, path: Path, *, english: bool = False) -> None:
    """Write the stereo soundtrack of a film as 48 kHz, 16-bit PCM."""
    seconds = duration(name, english=english)
    intro = name not in SCENES
    with TemporaryDirectory() as folder:
        music, scene, events = (Path(folder) / f"{part}.wav" for part in ("music", "scene", "events"))
        with wave.open(str(music), "wb") as output:
            if intro:
                output.setparams((2, 2, INTRO_RATE, 0, "NONE", "not compressed"))
                output.writeframes(intro_audio(name, english=english))
            else:
                output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                output.writeframes(pcm(score(name, SCENES[name], round(seconds * RATE), Random(seed)), -20., -2.))
        place(f"{name}-en" if english else name, seconds, scene, events)
        # The openings carry their film with the score, so there it stays level with the scene.
        level = SCENE_LOUDNESS - 1 if intro else SCORE_LOUDNESS + SCENES[name].level + 22
        average, peak = measure(scene)
        # The limiter may take 4 dB off the loudest moment. A film with one big event stays quieter around it.
        lift = min(SCENE_LOUDNESS - average, LIMIT + 4 - peak)
        gain = level - measure(music)[0]
        duck(music, events, lift)
        graph = (f"[0]aresample={MIX_RATE},aformat=channel_layouts=stereo,volume={gain:.1f}dB[score];"
                 f"[1]volume={lift:.1f}dB[scene];[score][scene]amix=2:duration=longest:normalize=0,"
                 f"alimiter=limit={10 ** (LIMIT / 20):.3f}:attack=2:release=80:level=0,"
                 f"apad=whole_dur={seconds},atrim=0:{seconds},afade=in:d=0.12,afade=out:st={seconds - .4:.3f}:d=0.4[mix]")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(music), "-i", str(scene),
                        "-filter_complex", graph, "-map", "[mix]", "-ar", str(MIX_RATE), "-c:a", "pcm_s16le", str(path)], check=True)
