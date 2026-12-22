"""Synchronized foley and score for the resort films."""

import wave
from array import array
from dataclasses import dataclass
from itertools import pairwise
from math import fsum, pi, sin, sqrt, tanh
from pathlib import Path
from random import Random
from typing import NamedTuple

from film_samples import RATE, note, take
from film_timing import RALLY_SECONDS, RALLY_STROKES, duration, frame_rate, rally_bounce
from interface_sounds import finish_effect


class Cue(NamedTuple):
    time: float
    sound: str
    level: float
    length: float = 0.


@dataclass(frozen=True)
class Scene:
    surf: float = 0.
    wind: float = 0.
    crowd: float = 0.
    cues: tuple[Cue, ...] = ()
    notes: tuple[int, ...] = ()
    level: float = -22.
    style: str = "ksharp"


def on_take(name: str, *cues: Cue) -> tuple[Cue, ...]:
    """Time the shared soundtrack to the final pose of the motion master."""
    last_frame = duration(name) - 1 / frame_rate(name, "FILMHI")
    return tuple(cue._replace(time=cue.time * last_frame) for cue in cues)


def rally_cues() -> tuple[Cue, ...]:
    cues: list[Cue] = []
    for start, end in pairwise(RALLY_STROKES):
        bounce = rally_bounce(start[0], end[0])
        if bounce < RALLY_SECONDS:
            cues.append(Cue(bounce / RALLY_SECONDS, "clay", .36))
        if end[0] < RALLY_SECONDS:
            contact = end[0] / RALLY_SECONDS
            cues.append(Cue(contact - .017, "cloth", .077, .22))
            cues.append(Cue(contact, "racket", .62))
    return on_take("tennis", *cues)


SCENES = {
    "abbbonly": Scene(
        wind=.20, crowd=.17, notes=(60, 64, 67, 69),
        cues=on_take("abbbonly", Cue(0., "traffic", .28, 8.3), Cue(.32, "footsteps", .16, 2.2),
                     Cue(.61, "birds", .16), Cue(.82, "cloth", .14, .88))),
    "abcamper": Scene(
        wind=.45, surf=.21, crowd=.08, notes=(55, 59, 62, 69),
        cues=on_take("abcamper", Cue(.03, "cloth", .14, .9), Cue(.10, "birds", .22),
                     Cue(.12, "cloth", .13, 1.4), Cue(.28, "crickets", .145, 3.8),
                     Cue(.45, "cloth", .17, 2.), Cue(.63, "gull", .17), Cue(.86, "gull", .12))),
    "abchalle": Scene(
        surf=.44, wind=.33, crowd=.20, notes=(57, 61, 64, 69), style="player",
        cues=on_take("abchalle", Cue(.02, "chatter", .28, 1.2), Cue(.14, "cloth", .27, 1.22),
                     Cue(.35, "knock", .27), Cue(.452, "knock", .07), Cue(.497, "knock", .06),
                     Cue(.48, "claps", .35, 5.7), Cue(.51, "cheer", .27, 4.7), Cue(.725, "cloth", .20, .6),
                     Cue(.92, "gull", .12))),
    "abende": Scene(
        surf=.58, wind=.29, notes=(55, 59, 62, 67), style="player",
        cues=on_take("abende", Cue(0., "plane", .63, 16.8), Cue(.07, "rattle", .14),
                     Cue(.62, "flyby", .48, 6.4), Cue(.62, "cloth", .15, .73))),
    "abfries": Scene(
        surf=.12, wind=.43, notes=(55, 60, 62, 67),
        cues=on_take("abfries", Cue(.02, "birds", .15), Cue(.065, "moo", .43, 2.),
                     Cue(.18, "cloth", .22, 1.6), Cue(.33, "clink", .17), Cue(.43, "paper", .15, .62),
                     Cue(.49, "cloth", .16, 1.2), Cue(.60, "footsteps", .24, .74),
                     Cue(.66, "exhale", .18, 1.), Cue(.85, "clink", .13), Cue(.90, "birds", .17))),
    "abgeld": Scene(
        surf=.08, wind=.19, notes=(60, 64, 67, 72), style="player",
        cues=on_take("abgeld", Cue(.09, "footsteps", .31, 2.65), Cue(.40, "knock", .50),
                     Cue(.535, "knock", .64), Cue(.684, "coin_splash", .85),
                     Cue(.805, "coin_splash", .34), Cue(.94, "coins", .18))),
    "abhurry": Scene(
        wind=.07, notes=(50, 57, 62, 65), style="player",
        cues=on_take("abhurry", Cue(.06, "paper", .18, .64), Cue(.12, "latch", .18),
                     Cue(.31, "pencil", .28, 1.8), Cue(.46, "paper", .14, .89),
                     Cue(.75, "pencil", .32, 1.6), Cue(.84, "chime", .26), Cue(.94, "knock", .18))),
    "ableute": Scene(
        surf=.52, wind=.29, crowd=.25, notes=(57, 60, 64, 67), style="marimba", level=-20.,
        cues=on_take("ableute", Cue(.04, "cloth", .13, 1.2), Cue(.14, "gull", .17),
                     Cue(.36, "flyby", .62, 5.8), Cue(.43, "cloth", .19, 1.4),
                     Cue(.78, "gull", .12), Cue(.90, "cloth", .13, .82))),
    "abluxus": Scene(
        surf=.08, wind=.22, crowd=.11, notes=(57, 61, 64, 71),
        cues=on_take("abluxus", Cue(0., "drive", .66, 15.2), Cue(.22, "traffic", .22, 8.6),
                     Cue(.35, "cloth", .15, 1.45), Cue(.83, "footsteps", .13, 1.6))),
    "aboeko": Scene(
        surf=.54, wind=.31, notes=(55, 59, 62, 69), style="player",
        cues=on_take("aboeko", Cue(.025, "birds", .17), Cue(.17, "cloth", .17, 1.),
                     Cue(.20, "birds", .27), Cue(.29, "scurry", .18, 1.76),
                     Cue(.47, "chime", .11), Cue(.66, "gull", .16), Cue(.84, "birds", .19))),
    "abpleite": Scene(
        surf=.56, wind=.37, notes=(50, 53, 57, 60), style="player", level=-23.,
        cues=on_take("abpleite", Cue(.08, "cloth", .23, 1.25), Cue(.25, "sigh", .36, .89),
                     Cue(.42, "cloth", .15, .94), Cue(.62, "chime", .29),
                     Cue(.73, "coin", .20), Cue(.88, "coin", .09),
                     Cue(.924, "pop", .43))),
    "abprwund": Scene(
        surf=.20, wind=.46, crowd=.16, notes=(60, 64, 69, 71), style="player",
        cues=on_take("abprwund", Cue(.04, "footsteps", .26, 2.2), Cue(.16, "cheer", .32, 4.3),
                     Cue(.35, "cloth", .20, 1.32), Cue(.49, "claps", .23, 3.8),
                     Cue(.72, "gull", .15), Cue(.9, "birds", .18))),
    "abrente": Scene(
        surf=.22, wind=.36, notes=(55, 59, 62, 67),
        cues=on_take("abrente", *(Cue(at, "creak", .13, 1.3) for at in (.05, .22, .39, .56, .73)),
                     Cue(.295, "paper", .31, .92), Cue(.45, "birds", .15), Cue(.555, "cloth", .20, 1.15),
                     Cue(.622, "knock", .20), Cue(.655, "cloth", .30, 1.24), Cue(.69, "clink", .15),
                     Cue(.86, "birds", .16))),
    "absurfer": Scene(
        surf=.52, wind=.32, notes=(55, 58, 62, 65), level=-21.,
        cues=on_take("absurfer", Cue(.02, "spray", .54, 4.8), Cue(.15, "breaker", .23, 6.3),
                     Cue(.24, "splash", .31), Cue(.43, "splash", .18),
                     Cue(.54, "breaker", .13, 3.3), Cue(.64, "spray", .17, 2.4))),
    "haitauch": Scene(
        surf=.62, wind=.26, notes=(43, 50, 53, 57), style="player",
        cues=on_take("haitauch", Cue(.10, "footsteps", .38, 2.18), Cue(.31, "cloth", .26, .75),
                     Cue(.554, "splash", .71), Cue(.62, "bubbles", .24),
                     Cue(.58, "deep", .38, 3.3), Cue(.71, "spray", .23, 1.85))),
    "miss": Scene(
        surf=.43, crowd=.14, notes=(60, 64, 67, 72), style="marimba", level=-20.,
        cues=on_take("miss", Cue(.12, "cheer", .28, 4.96), Cue(.14, "cloth", .16, .92), Cue(.27, "camera", .63),
                     Cue(.43, "camera", .58), Cue(.61, "kiss", .35),
                     Cue(.66, "camera", .53), Cue(.81, "camera", .48))),
    "oel": Scene(
        surf=.23, wind=.34, notes=(48, 55, 58, 62), style="player",
        cues=on_take("oel", Cue(.05, "gull", .19), Cue(.22, "clink", .29),
                     Cue(.31, "cloth", .16, .91), Cue(.51, "footsteps", .37, 6.12),
                     Cue(.66, "rattle", .24), Cue(.85, "clink", .16))),
    "piranhas": Scene(
        surf=.23, crowd=.12, notes=(48, 51, 55, 61), style="player",
        cues=on_take("piranhas", Cue(.12, "footsteps", .35, 1.28), Cue(.38, "rattle", .28),
                     Cue(.486, "splash", .34), Cue(.546, "deep", .34, 1.66),
                     Cue(.56, "bubbles", .26, 1.12),
                     Cue(.815, "splash", .73), Cue(.89, "bubbles", .42))),
    "pleite": Scene(
        surf=.40, wind=.33, notes=(48, 51, 55, 62), style="player", level=-23.,
        cues=on_take("pleite", Cue(.08, "cloth", .28, .83), Cue(.275, "keys", .24, 1.04),
                     Cue(.47, "cloth", .22, .75), Cue(.68, "sigh", .36, .82),
                     Cue(.82, "cloth", .26, .63))),
    "ratten": Scene(
        wind=.24, notes=(53, 56, 60, 62),
        cues=on_take("ratten", Cue(.15, "footsteps", .34, 4.86), Cue(.41, "cloth", .20, .72),
                     Cue(.17, "knock", .24), Cue(.56, "scurry", .72, 1.58),
                     Cue(.64, "mouse", .29), Cue(.73, "scurry", .74, 1.4),
                     Cue(.83, "mouse", .33), Cue(.84, "knock", .29),
                     Cue(.84, "scurry", .69, 1.8))),
    "saufbier": Scene(
        crowd=.075, wind=.27, notes=(55, 59, 62, 65),
        cues=on_take("saufbier", Cue(.05, "knock", .088), Cue(.078, "knock", .079),
                     Cue(.13, "tumbler", .27), Cue(.23, "cloth", .21, .91),
                     Cue(.43, "gulp", .51, 1.23), Cue(.565, "drink", .42, 1.53),
                     Cue(.68, "cloth", .24, .82), Cue(.80, "tumbler", .42), Cue(.856, "laugh", .51, 1.4))),
    "spreng": Scene(
        wind=.13, notes=(43, 46, 50, 55), style="player", level=-20.,
        cues=on_take("spreng", Cue(.045, "footsteps", .48, 6.12), Cue(.44, "cloth", .30, 1.38),
                     Cue(.615, "case", .61), Cue(.65, "knock", .24),
                     Cue(.71, "footsteps", .34, 3.68))),
    "stink": Scene(
        wind=.27, notes=(50, 53, 57, 59),
        cues=on_take("stink", Cue(.10, "footsteps", .37, 3.56), Cue(.44, "cloth", .32, .85),
                     Cue(.45, "creak", .47, 1.68), Cue(.55, "fumes", .19, 2.4), Cue(.68, "exhale", .48, 1.14),
                     Cue(.7, "cloth", .32, .73), Cue(.71, "footsteps", .33, 1.65))),
    "surfwm": Scene(
        surf=.47, wind=.35, notes=(57, 60, 64, 67), level=-21.,
        cues=on_take("surfwm", Cue(.05, "breaker", .14, 2.7), Cue(.27, "spray", .42, 5.6),
                     Cue(.39, "splash", .19), Cue(.61, "splash", .32),
                     Cue(.70, "breaker", .14, 2.1), Cue(.85, "splash", .25))),
    "tennis": Scene(
        crowd=.13, wind=.34, notes=(57, 61, 64, 69),
        cues=rally_cues()),
    "tuschel": Scene(
        wind=.16, notes=(55, 58, 62, 65), style="player",
        cues=on_take("tuschel", Cue(.095, "cloth", .25, .76), Cue(.16, "whisper", .42, 2.13), Cue(.287, "murmur", .14, 1.8),
                     Cue(.40, "pencil", .34, 1.73), Cue(.52, "paper", .19, .80),
                     Cue(.64, "pencil", .29, 1.96), Cue(.81, "paper", .23, .66))),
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


def foley(name: str, scene: Scene, frames: int, rng: Random) -> list[float]:
    track = [0.] * frames
    counts: dict[str, int] = {}
    for cue in scene.cues:
        kind, length = cue.sound, cue.length
        index = counts.get(kind, 0)
        counts[kind] = index + 1

        def play(sound: str, level: float = 1., delay: float = 0., *, offset: float = 0.,
                 speed: float = 1., span: float = length, attack: float = .004,
                 release: float = .1) -> None:
            clip = take(sound, span, offset=offset, speed=speed, attack=attack, release=release)
            add(track, clip, cue.time + delay, cue.level * level)

        if kind in {"clay", "racket"}:
            # Source transients measured from the start of each edited rally take.
            if kind == "clay":
                play("bounce", .75, offset=(.026, .706, 1.208)[index % 3],
                     span=.27, speed=rng.uniform(.95, 1.05))
            else:
                side = index % 2
                offset = (.026, .031, .796, 1.266, 1.566, 2.332)[index]
                play("slice" if side else "serve", .80 if side else 1., offset=offset, span=.44)
                play("swing", .16, -.21, speed=rng.uniform(1.1, 1.28), span=.36)
                play("sand", .15, .085, offset=rng.uniform(0., 5.), span=.41)
        elif kind == "camera":
            play("reflex" if index % 2 else "shutter", .77, offset=.038, speed=rng.uniform(.93, 1.05))
            play("latch", .21, .072, speed=1.39, span=.29)
        elif kind == "coin_splash":
            play("spill", .59, offset=.17, speed=.89)
            play("coins", .44, .04, speed=1.1)
            for _ in range(6):
                play("coin", .25, rng.uniform(.1, 1.12), speed=rng.uniform(.84, 1.32))
        elif kind == "case":
            play("knock", .88, offset=.043, speed=.69)
            play("latch", .62, .029, offset=.067)
            play("cloth", .37, -.23, span=.54)
        elif kind == "pop":
            play("tumbler", .83, speed=1.49)
            play("kiss", .41, .012, speed=.91)
        elif kind == "rattle":
            play("keys", .75, span=.81, speed=.83)
            play("latch", .77, .04)
        elif kind == "footsteps":
            beach = name in {"abfries", "abprwund", "haitauch"}
            play("sand" if beach else "steps", .84, offset=.03 if beach else rng.uniform(.1, 1.9),
                 speed=rng.uniform(.81, 1.01), attack=.04)
        elif kind == "scurry":
            for _ in range(3):
                play("sand", .32, rng.uniform(0., .19), offset=rng.uniform(0., 2.),
                     speed=rng.uniform(1.65, 2.5), attack=.06, release=.23)
        elif kind == "splash":
            if cue.level > .6:
                play("dive", .83, offset=.033, speed=.94 if name == "haitauch" else 1.14)
            else:
                play("plunge", .86, offset=.144, speed=rng.uniform(.92, 1.17))
            play("wash", .37, .04, offset=1.31, span=1.31, attack=.07, release=.43)
        elif kind in {"spray", "breaker"}:
            play("wash", .66, offset=rng.uniform(0., 9.), speed=rng.uniform(.82, 1.21),
                 attack=.16, release=.54)
        elif kind == "flyby":
            play("pass", .76, offset=6.04 - length * .52, attack=.47, release=.61)
        elif kind == "fumes":
            play("exhale", .84, speed=.58, attack=.3, release=.38)
        elif kind == "creak":
            play("hinge" if name == "stink" else "creak", speed=.77, offset=index % 2 * 1.1)
        elif kind in {"plane", "drive", "traffic", "deep", "cheer", "claps", "crickets", "chatter"}:
            play(kind, .48 if kind in {"plane", "drive"} else .73, attack=.18, release=.49)
        elif kind == "birds":
            play(kind, .39, offset=rng.uniform(.1, 9.), span=2.43, attack=.26, release=.48)
        elif kind == "gull":
            play(kind, 1.25, span=1.76, speed=rng.uniform(.84, 1.05), release=.32)
        elif kind in {"cloth", "pencil", "paper"}:
            play(kind, .84, offset=rng.uniform(0., 1.9), speed=rng.uniform(.85, 1.13), attack=.045)
        else:
            lead = {"knock": .044, "clink": .032, "laugh": .13, "chime": .021, "latch": .068}
            play(kind, offset=lead.get(kind, 0.), speed=rng.uniform(.93, 1.07))
    return track


def soundtrack(name: str, seed: int, path: Path) -> None:
    scene = SCENES[name]
    frames = round(duration(name) * RATE)
    rng = Random(seed)
    bed = [0.] * frames
    for source, gain, room in (("shore", scene.surf * .24, 6.), ("breeze", scene.wind * .25, 2.),
                               ("park", scene.crowd * .26, 1.8)):
        if gain:
            add(bed, take(source, duration(name), offset=rng.uniform(0., room)), 0., gain)
    if name in {"abcamper", "abfries", "abrente", "tennis", "oel", "aboeko"}:
        add(bed, take("birds", 11., offset=1., attack=.6, release=1.), .23, .023)
    if name in {"haitauch", "piranhas"}:
        # The surface recedes on entry and returns with the wake.
        start, end = (.554, .77) if name == "haitauch" else (.486, .74)
        for i in range(int(start * frames), int(end * frames)):
            bed[i] *= 1 - .85 * min(1., (i / frames - start) * 31, (end - i / frames) * 18)
    effects = foley(name, scene, frames, rng)
    music = score(name, scene, frames, rng)
    # Short early reflections on nearby sounds. The shoreline already contains its own space.
    indoors = name in {"abhurry", "spreng", "stink"}
    for seconds, gain in ((.032, .19), (.073, .12), (.121, .07)):
        delay = round(seconds * RATE * (1 if indoors else 1.65))
        for i in range(delay, frames):
            bed[i] += gain * (music[i - delay] + effects[i - delay] * (1 if indoors else .47))
    signal = []
    envelope = 0.
    for i, fx in enumerate(effects):
        # Let each foreground action briefly take precedence over the accompaniment.
        envelope = max(abs(fx), envelope * .99976)
        duck = min(.53, envelope * 2.3)
        edge = min(1., i / (.12 * RATE), (frames - 1 - i) / (.40 * RATE))
        value = fx + bed[i] + music[i] * (1 - duck)
        signal.append(value * sin(pi * .5 * edge) ** 2)
    # Tame isolated transients before peak normalization, relative to the level of this take.
    knee = 6.4 * sqrt(fsum(x * x for x in signal) / frames)
    signal = [knee * tanh(x / knee) for x in signal]
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        output.writeframes(finish_effect(signal, scene.level, -6.))
