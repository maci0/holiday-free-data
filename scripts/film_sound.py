"""Synchronized foley and score for the resort films."""

import wave
from array import array
from dataclasses import dataclass
from itertools import pairwise
from math import exp, pi, sin, tanh, tau
from pathlib import Path
from random import Random
from sys import byteorder
from typing import NamedTuple

from film_timing import RALLY_SECONDS, RALLY_STROKES, duration, frame_rate, rally_bounce
from interface_sounds import SAMPLE_RATE, finish_effect
from island_sounds import mix, surf_noise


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
    style: str = "guitar"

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
        cues=on_take("abbbonly", Cue(0., "roadster", .41, 10.7), Cue(.32, "footsteps", .16, 2.2),
                     Cue(.61, "chirp", .16), Cue(.82, "cloth", .14, .88))),
    "abcamper": Scene(
        wind=.45, surf=.21, crowd=.08, notes=(55, 59, 62, 69),
        cues=on_take("abcamper", Cue(.025, "breath", .18, 1.32), Cue(.10, "cloth", .25, 2.4),
                     Cue(.23, "chirp", .25), Cue(.48, "insect", .145, 3.8),
                     Cue(.63, "gull", .15), Cue(.88, "chirp", .18))),
    "abchalle": Scene(
        surf=.44, wind=.33, crowd=.20, notes=(57, 61, 64, 69), style="keys",
        cues=on_take("abchalle", Cue(.06, "voice", .28, 1.2), Cue(.22, "wood", .27),
                     Cue(.29, "cloth", .31, 1.22), Cue(.47, "voice", .47, 2.15),
                     Cue(.73, "wood", .16), Cue(.9, "gull", .14))),
    "abende": Scene(
        surf=.58, wind=.29, notes=(55, 59, 62, 67), style="keys",
        cues=on_take("abende", Cue(0., "propeller", .63, 16.8), Cue(.07, "rattle", .14),
                     Cue(.34, "flyby", .27, 9.6), Cue(.62, "cloth", .15, .73))),
    "abfries": Scene(
        surf=.12, wind=.43, notes=(55, 60, 62, 67),
        cues=on_take("abfries", Cue(.09, "chirp", .15), Cue(.28, "cloth", .22, 1.6),
                     Cue(.40, "clink", .17), Cue(.43, "cow", .49, 1.45), Cue(.58, "footsteps", .24, .74),
                     Cue(.72, "breath", .24, 1.), Cue(.89, "chirp", .17))),
    "abgeld": Scene(
        surf=.08, wind=.19, notes=(60, 64, 67, 72), style="keys",
        cues=on_take("abgeld", Cue(.09, "footsteps", .31, 2.65), Cue(.40, "wood", .50),
                     Cue(.535, "wood", .64), Cue(.684, "coin_splash", .85),
                     Cue(.805, "coin_splash", .34), Cue(.94, "coins", .18))),
    "abhurry": Scene(
        wind=.07, notes=(50, 57, 62, 65), style="keys",
        cues=on_take("abhurry", Cue(.06, "radio", .12, .64), Cue(.12, "voice", .37, 1.45),
                     Cue(.31, "pencil", .28, 1.8), Cue(.46, "voice", .44, 2.0),
                     Cue(.75, "pencil", .32, 1.6), Cue(.84, "bell", .26), Cue(.94, "wood", .18))),
    "ableute": Scene(
        surf=.52, wind=.29, crowd=.25, notes=(57, 60, 64, 67), style="dance", level=-20.,
        cues=on_take("ableute", Cue(.05, "cloth", .16, 1.5), Cue(.20, "gull", .17),
                     Cue(.25, "flyby", .62, 5.8), Cue(.42, "voice", .32, 1.7),
                     Cue(.85, "cloth", .19, .82))),
    "abluxus": Scene(
        surf=.08, wind=.22, crowd=.11, notes=(57, 61, 64, 71),
        cues=on_take("abluxus", Cue(0., "roadster", .66, 15.2), Cue(.22, "engine", .26, 10.9),
                     Cue(.35, "cloth", .15, 1.45), Cue(.83, "footsteps", .13, 1.6))),
    "aboeko": Scene(
        surf=.54, wind=.31, notes=(55, 59, 62, 69), style="keys",
        cues=on_take("aboeko", Cue(.025, "chirp", .24), Cue(.16, "insect", .16, 2.1),
                     Cue(.31, "cloth", .19, 1.2), Cue(.49, "voice", .24, 1.76),
                     Cue(.70, "gull", .21), Cue(.86, "chirp", .15))),
    "abpleite": Scene(
        surf=.56, wind=.37, notes=(50, 53, 57, 60), style="keys", level=-23.,
        cues=on_take("abpleite", Cue(.08, "cloth", .23, 1.25), Cue(.25, "sigh", .36, .89),
                     Cue(.42, "cloth", .15, .94), Cue(.62, "bell", .29),
                     Cue(.73, "mint", .20), Cue(.88, "mint", .09),
                     Cue(.924, "pop", .43))),
    "abprwund": Scene(
        surf=.20, wind=.46, crowd=.16, notes=(60, 64, 69, 71), style="keys",
        cues=on_take("abprwund", Cue(.04, "footsteps", .26, 2.2), Cue(.16, "voice", .40, 2.2),
                     Cue(.35, "cloth", .20, 1.32), Cue(.49, "voice", .31, 1.9),
                     Cue(.72, "gull", .15), Cue(.9, "chirp", .18))),
    "abrente": Scene(
        surf=.22, wind=.36, notes=(55, 59, 62, 67),
        cues=on_take("abrente", Cue(.08, "wood", .31), Cue(.14, "creak", .20, 10.6),
                     Cue(.26, "cloth", .22, 1.15), Cue(.48, "wood", .22),
                     Cue(.72, "cloth", .32, 1.24), Cue(.81, "clink", .19), Cue(.89, "chirp", .16))),
    "absurfer": Scene(
        surf=.52, wind=.32, notes=(55, 58, 62, 65), level=-21.,
        cues=on_take("absurfer", Cue(.02, "spray", .54, 4.8), Cue(.15, "flyby", .17, 6.3),
                     Cue(.24, "splash", .31), Cue(.43, "splash", .18),
                     Cue(.54, "breaker", .13, 3.3), Cue(.64, "spray", .17, 2.4))),
    "haitauch": Scene(
        surf=.62, wind=.26, notes=(43, 50, 53, 57), style="keys",
        cues=on_take("haitauch", Cue(.10, "footsteps", .38, 2.18), Cue(.31, "cloth", .26, .75),
                     Cue(.554, "splash", .91), Cue(.62, "bubbles", .40),
                     Cue(.65, "underwater", .28, 2.3))),
    "miss": Scene(
        surf=.43, crowd=.14, notes=(60, 64, 67, 72), style="dance", level=-20.,
        cues=on_take("miss", Cue(.12, "cloth", .22, .92), Cue(.27, "camera", .63),
                     Cue(.43, "camera", .58), Cue(.61, "kiss", .35),
                     Cue(.66, "camera", .53), Cue(.81, "camera", .48))),
    "oel": Scene(
        surf=.23, wind=.34, notes=(48, 55, 58, 62), style="keys",
        cues=on_take("oel", Cue(.05, "gull", .19), Cue(.22, "clink", .29),
                     Cue(.31, "cloth", .16, .91), Cue(.51, "footsteps", .37, 6.12),
                     Cue(.66, "rattle", .24), Cue(.85, "clink", .16))),
    "piranhas": Scene(
        surf=.23, crowd=.12, notes=(48, 51, 55, 61), style="keys",
        cues=on_take("piranhas", Cue(.12, "footsteps", .35, 1.28), Cue(.38, "rattle", .28),
                     Cue(.486, "splash", .34), Cue(.546, "underwater", .34, 1.66),
                     Cue(.56, "bubbles", .26, 1.12),
                     Cue(.815, "splash", .92), Cue(.89, "bubbles", .42))),
    "pleite": Scene(
        surf=.40, wind=.33, notes=(48, 51, 55, 62), style="keys", level=-23.,
        cues=on_take("pleite", Cue(.08, "cloth", .28, .83), Cue(.32, "voice", .25, .91),
                     Cue(.275, "key", .18),
                     Cue(.47, "cloth", .22, .75), Cue(.68, "sigh", .36, .82),
                     Cue(.82, "cloth", .26, .63))),
    "ratten": Scene(
        wind=.24, notes=(53, 56, 60, 62),
        cues=on_take("ratten", Cue(.15, "footsteps", .34, 4.86), Cue(.41, "cloth", .20, .72),
                     Cue(.17, "wood", .24), Cue(.56, "scurry", .72, 1.58),
                     Cue(.64, "squeak", .29), Cue(.73, "scurry", .74, 1.4),
                     Cue(.83, "squeak", .33), Cue(.84, "wood", .29),
                     Cue(.84, "scurry", .69, 1.8))),
    "saufbier": Scene(
        crowd=.23, wind=.27, notes=(55, 59, 62, 65),
        cues=on_take("saufbier", Cue(.13, "wood", .33), Cue(.23, "cloth", .21, .91),
                     Cue(.43, "sip", .39, .69), Cue(.565, "sip", .35, .62),
                     Cue(.68, "cloth", .24, .82), Cue(.80, "wood", .45), Cue(.87, "laugh", .41, .88))),
    "spreng": Scene(
        wind=.13, notes=(43, 46, 50, 55), style="keys", level=-20.,
        cues=on_take("spreng", Cue(.045, "footsteps", .48, 6.12), Cue(.44, "cloth", .30, 1.38),
                     Cue(.615, "case", .61), Cue(.65, "wood", .24),
                     Cue(.71, "footsteps", .34, 3.68))),
    "stink": Scene(
        wind=.27, notes=(50, 53, 57, 59),
        cues=on_take("stink", Cue(.10, "footsteps", .37, 3.56), Cue(.44, "cloth", .32, .85),
                     Cue(.45, "creak", .47, 1.68), Cue(.68, "sigh", .43, .91),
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
        wind=.16, notes=(55, 58, 62, 65), style="keys",
        cues=on_take("tuschel", Cue(.095, "cloth", .25, .76), Cue(.16, "whisper", .50, 2.18),
                     Cue(.40, "pencil", .34, 1.73), Cue(.52, "whisper", .42, .80),
                     Cue(.64, "pencil", .29, 1.96), Cue(.81, "paper", .23, .66))),
}


def ambience(signal: list[float], scene: Scene, rng: Random) -> None:
    wash_start, gust_start = (rng.uniform(0., tau) for _ in range(2))
    air = low = mid = 0.
    for index in range(len(signal)):
        t = index / SAMPLE_RATE
        noise = rng.uniform(-1., 1.)
        air += .006 * (noise - air)
        low += .023 * (noise - low)
        mid += .073 * (noise - mid)
        swell = .18 + .82 * (.5 + .5 * sin(tau * (.32 * t + .16 * sin(tau * .11 * t)) + wash_start)) ** 2
        gust = .55 + .32 * sin(tau * .19 * t + gust_start) + .13 * sin(tau * 1.02 * t)
        water = .72 * low + .25 * (mid - low)
        signal[index] = scene.surf * swell * water + scene.wind * gust * .97 * air
    if scene.crowd:
        crowd_bed(signal, scene.crowd, rng)


def conversation(signal: list[float], cue: Cue, rng: Random) -> None:
    """Irregular breath phrases with soft, partly voiced vowels."""
    onset = cue.time
    end = cue.time + cue.length
    pitch = rng.uniform(110., 165.)
    phrase = rng.randrange(2, 6)
    while onset < end:
        span = min(end - onset, rng.uniform(.085, .27))
        vowel = rng.uniform(365., 740.)
        formant = rng.uniform(1050., 1740.)
        gain = cue.level * rng.uniform(.55, .90)
        inflection = rng.uniform(-.08, .09)
        phase = rng.uniform(0., tau)
        voiced = 0. if cue.sound in {"sigh", "whisper", "breath"} else rng.uniform(.018, .057)
        fast = slow = mouth = throat = 0.
        vowel_drive = 2. * sin(pi * vowel / SAMPLE_RATE)
        formant_drive = 2. * sin(pi * formant / SAMPLE_RATE)

        def breath(t: float) -> float:
            nonlocal fast, slow, mouth, throat, phase
            fast += formant_drive * (rng.uniform(-1., 1.) - fast - mouth)
            mouth += formant_drive * fast
            slow += vowel_drive * (fast - 1.55 * slow - throat)
            throat += vowel_drive * slow
            phase += tau * pitch * (1 + inflection * t / span) / SAMPLE_RATE
            body = .60 * sin(phase) + .24 * sin(phase * 2.002) + .14 * sin(phase * 3.004)
            edge = min(1., t / .065, (span - t) / .078)
            return gain * edge * (.32 * slow + .105 * fast + voiced * body)

        mix(signal, onset, span, breath)
        phrase -= 1
        onset += span + rng.uniform(.014, .078)
        if not phrase:
            onset += rng.uniform(.13, .39)
            phrase = rng.randrange(2, 6)


def crowd_bed(signal: list[float], gain: float, rng: Random) -> None:
    for guest in range(6):
        onset = rng.uniform(.0, .58) + guest * .063
        conversation(signal, Cue(onset, "crowd", gain * rng.uniform(.050, .087),
                                 len(signal) / SAMPLE_RATE - onset - .18), rng)


def bubbles(signal: list[float], cue: Cue, rng: Random) -> None:
    onset = cue.time
    for _ in range(10):
        pitch = rng.uniform(190., 570.)
        lift = rng.uniform(800., 2200.)
        duration = rng.uniform(.045, .095)
        level = cue.level * rng.uniform(.18, .32)
        onset += rng.uniform(.022, .075)

        def bubble(t: float) -> float:
            phase = tau * (pitch * t + lift * t**2)
            attack = min(1., t / .009)
            return level * attack * exp(-t / (duration * .21)) * (
                sin(phase) + .19 * sin(phase * 2.21)
            )

        mix(signal, onset, duration, bubble)


def splash(signal: list[float], cue: Cue, rng: Random) -> None:
    duration = rng.uniform(.62, .89)
    impact = rng.uniform(.045, .083)
    backwash = rng.uniform(.23, .36)
    droplets = tuple(
        (rng.uniform(.070, duration * .71), rng.uniform(.011, .037), rng.uniform(.09, .28))
        for _ in range(11)
    )
    samples = []
    for index, (swell, wash, foam) in enumerate(surf_noise(rng, round(duration * SAMPLE_RATE))):
        t = index / SAMPLE_RATE
        thump = exp(-((t - impact) / .045) ** 2) + .40 * exp(-((t - impact * 2.6) / .090) ** 2)
        spray = exp(-((t - impact * 1.7) / .096) ** 2) + .53 * exp(-((t - backwash) / .151) ** 2)
        scatter = sum(level * exp(-((t - center) / width) ** 2) for center, width, level in droplets)
        edge = min(1., t / .030, (duration - t) / .115)
        water = 2.05 * thump * swell + .89 * spray * (wash - swell)
        water += (.36 * spray + scatter) * (foam - wash)
        samples.append(edge * water)

    render = array("h")
    render.frombytes(finish_effect(samples, -25., -10.))
    if byteorder == "big":
        render.byteswap()
    start = round(cue.time * SAMPLE_RATE)
    for index, sample in enumerate(render[:len(signal) - start]):
        signal[start + index] += cue.level * sample / 32768


def spoken_texture(signal: list[float], cue: Cue, rng: Random) -> None:
    """Suggest syllables, laughs or cheers with breath and formant envelopes."""
    if cue.sound in {"voice", "sigh", "whisper", "breath"}:
        for guest in range(3 if cue.sound == "voice" else 1):
            delay = guest * rng.uniform(.12, .27)
            conversation(signal, Cue(cue.time + delay, cue.sound, cue.level * (.23 if not guest else .098),
                                     cue.length - delay), rng)
        return
    until = cue.time + cue.length
    onset = cue.time
    while onset < until:
        cow = cue.sound == "cow"
        pitch = rng.uniform(67., 80.) if cow else rng.uniform(173., 294.)
        span = min(until - onset, rng.uniform(.76, 1.04) if cow else rng.uniform(.10, .38))
        drift = -16. if cow else rng.uniform(-77., 20.)
        level = cue.level * rng.uniform(.11, .24)
        vowel = (295., 684.) if cow else rng.choice(((450., 810.), (695., 1320.), (370., 1480.), (560., 1660.)))
        harmonics = tuple(
            (h, (.16 + .72 * exp(-((pitch * h - vowel[0]) / 175) ** 2)
                 + .34 * exp(-((pitch * h - vowel[1]) / 320) ** 2)) / h ** .6)
            for h in range(1, 12)
        )
        smooth = 0.

        def syllable(t: float) -> float:
            nonlocal smooth
            smooth += .09 * (rng.uniform(-1., 1.) - smooth)
            phase = tau * (pitch * t + drift * t**2 + sin(39. * t) * .10)
            edge = sin(pi * t / span) ** 1.35
            voiced = sum(weight * sin(h * phase) for h, weight in harmonics)
            return level * edge * (.78 * voiced + .26 * smooth)

        mix(signal, onset, span, syllable)
        pause = rng.uniform(.02, .15)
        onset += span + pause


# Smoothing coefficients separate low pressure, body and surface noise.
# Attack and release are seconds. The tone supplies a motor, whine or resonance.
NOISE_LAYERS = {
    "breaker": (.90, .57, .38, .42, .20, 0.),
    "cloth": (.11, .54, .27, .10, .14, 0.),
    "creak": (.20, .51, .41, .08, .13, 133.),
    "engine": (.66, .24, .12, .69, 1.17, 43.),
    "flyby": (.95, .36, .18, 1.24, 1.65, 99.),
    "footsteps": (.65, .47, .32, .04, .18, 49.),
    "insect": (.02, .21, .15, .19, .24, 114.),
    "paper": (.11, .52, .57, .035, .18, 0.),
    "pencil": (.025, .29, .57, .05, .15, 0.),
    "propeller": (.86, .37, .15, .47, 1.8, 85.),
    "radio": (.14, .32, .70, .052, .23, 131.),
    "roadster": (.87, .36, .15, .30, 1.7, 52.),
    "scurry": (.21, .54, .62, .055, .18, 0.),
    "sip": (.24, .48, .33, .13, .18, 0.),
    "underwater": (1.5, .23, .08, .37, .55, 29.),
}


def moving_noise(signal: list[float], cue: Cue, rng: Random) -> None:
    bass, body, grit, attack, release, tone = NOISE_LAYERS[cue.sound]
    phase = rng.uniform(0., tau)
    slow = mid = fast = 0.
    articulations = {
        "breaker": (1.42, .30), "cloth": (1.1, .13), "creak": (3.7, .72),
        "engine": (22., .29), "flyby": (25., .34), "footsteps": (2.8, .87),
        "insect": (28., .36), "paper": (1.9, .22), "pencil": (7.25, .73),
        "propeller": (36.5, .44), "radio": (9.7, .78), "roadster": (25.7, .36),
        "scurry": (14., .88), "sip": (3.7, .25), "underwater": (1.18, .46),
    }
    rate, depth = articulations[cue.sound]
    flutter = rng.uniform(.68, 1.31)
    offset = rng.uniform(0., tau)

    def motion(t: float) -> float:
        nonlocal slow, mid, fast, phase
        noise = rng.uniform(-1., 1.)
        slow += .007 * (noise - slow)
        mid += .050 * (noise - mid)
        fast += .237 * (noise - fast)
        pulse = (.5 + .5 * sin(tau * rate * t + offset + 1.6 * sin(tau * flutter * t))) ** 2
        edge = sin(pi / 2 * min(1., t / attack, (cue.length - t) / release)) ** 2
        progress = t / cue.length
        if cue.sound == "flyby":
            rate_shift = 1.16 - .44 * progress
        elif cue.sound == "propeller":
            rate_shift = .83 + .53 * sin(pi * .81 * progress) ** 2
        elif cue.sound == "roadster":
            rate_shift = .86 + .26 * sin(pi * progress) + .10 * sin(tau * .38 * t)
        else:
            rate_shift = .92 + .12 * pulse
        phase += tau * tone * rate_shift / SAMPLE_RATE
        resonance = (.22 * sin(phase) + .085 * sin(phase * 2.01) + .037 * sin(phase * 3.1)) if tone else 0.
        return cue.level * edge * (1 - depth + depth * pulse) * (
            bass * slow + body * (mid - slow) + grit * (fast - mid) + resonance
        )

    mix(signal, cue.time, cue.length, motion)


def coin_splash(signal: list[float], cue: Cue, rng: Random) -> None:
    splash(signal, Cue(cue.time, "splash", cue.level * .39), rng)
    for hit in range(22):
        onset = cue.time + .018 + (hit / 21) ** 1.5 * rng.uniform(.39, .53)
        pitch = rng.uniform(970., 3460.)
        level = cue.level * rng.uniform(.06, .15) * exp(-hit / 17)
        decay = rng.uniform(.026, .085)
        for delay, echo in ((0., 1.), (.081, .29), (.174, .13), (.298, .059)):
            mix(signal, onset + delay, decay * 4, lambda t: (
                level * echo * min(1., t / .0015) * exp(-t / decay)
                * (.67 * sin(tau * pitch * t) + .24 * sin(tau * pitch * 1.69 * t))
            ))


def board_spray(signal: list[float], cue: Cue, rng: Random) -> None:
    """Water hissing along the rail with individual drops striking the deck."""
    offset = round(cue.time * SAMPLE_RATE)
    count = min(round(cue.length * SAMPLE_RATE), len(signal) - offset)
    for i, (swell, wash, foam) in enumerate(surf_noise(rng, count)):
        t = i / SAMPLE_RATE
        envelope = sin(pi * i / count) ** .67
        chop = .57 + .21 * sin(8.7 * t + 1.2 * sin(3 * t)) + .17 * sin(13.1 * t)
        spray = .34 * (foam - wash) + .24 * (wash - swell)
        signal[offset + i] += cue.level * envelope * chop * spray
    for _ in range(round(58 * cue.length)):
        at = rng.random()
        pitch = rng.uniform(690., 3700.)
        gain = cue.level * rng.uniform(.012, .054) * sin(pi * at)
        decay = rng.uniform(.002, .009)
        mix(signal, cue.time + at * cue.length, .037,
            lambda t, pitch=pitch, gain=gain, decay=decay:
                gain * exp(-t / decay) * sin(tau * pitch * t * (1. + t * 8.)))


def tennis_impact(signal: list[float], cue: Cue, rng: Random) -> None:
    racket = cue.sound == "racket"
    pitch = rng.uniform(.89, 1.09)
    body = (178 if racket else 114) * pitch
    string = rng.uniform(468, 601)
    force = cue.level * rng.uniform(.83, 1.19)
    filtered = 0.

    def impact(t: float) -> float:
        nonlocal filtered
        noise = rng.uniform(-1., 1.)
        filtered += .39 * (noise - filtered)
        # The ball rebounds with a short fall in pitch.
        phase = tau * body * (t + .004 * (1 - exp(-130 * t)))
        thump = sin(phase) * exp(-t * 67)
        if racket:
            ring = sin(tau * string * t) + .31 * sin(tau * string * 1.49 * t)
            snap = (filtered + .18 * noise) * exp(-129 * t)
            return force * (.63 * thump + .21 * ring * exp(-45 * t) + 1.32 * snap)
        grit = (noise - filtered) * exp(-t * 54)
        return force * (.69 * thump + .22 * grit + filtered * exp(-109 * t))

    # Mix the same strike back from the fence and the club wall.
    dry = [0.] * round(.16 * SAMPLE_RATE)
    mix(dry, 0., .16, impact)
    for delay, gain in ((0., 1.), (.037, .16), (.063, .10), (.092, .051)):
        start = round((cue.time + delay) * SAMPLE_RATE)
        if start >= len(signal):
            break
        for i, sample in enumerate(dry[:len(signal) - start]):
            signal[start + i] += sample * gain


def brass_rattle(signal: list[float], cue: Cue, rng: Random) -> None:
    # Each contact excites the same objects with a shorter, quieter rebound.
    if cue.sound == "key":
        pitches = (1040., 1924.)
        strikes = ((0., 1.), (.058, .72), (.153, .52), (.188, .28))
    else:
        pitches = (1627., 2319., 2752.)
        strikes = ((0., 1.), (.036, .48), (.089, .74), (.162, .61), (.193, .36), (.217, .18))
    for i, (delay, strength) in enumerate(strikes):
        level = cue.level * strength
        fundamental = pitches[i % len(pitches)]
        damping = rng.uniform(13., 22.)

        def contact(t: float, level=level, fundamental=fundamental, damping=damping) -> float:
            phase = tau * fundamental * t
            ring = (.49 * sin(phase) + .27 * sin(phase * 1.022)) * exp(-damping * t)
            edge = (.32 * sin(phase * 2.56) + .22 * sin(phase * 3.24)) * exp(-61. * t)
            tap = (rng.uniform(-1., 1.) + .38 * sin(tau * 426. * t)) * exp(-172. * t)
            return level * min(1., t * 3600.) * (ring + edge + tap)

        mix(signal, cue.time + delay, .33, contact)


def foley(signal: list[float], cue: Cue, rng: Random) -> None:
    if cue.sound in {"key", "mint"}:
        brass_rattle(signal, cue, rng)
        return
    if cue.sound == "spray":
        board_spray(signal, cue, rng)
        return
    if cue.sound in {"racket", "clay"}:
        tennis_impact(signal, cue, rng)
        return
    if cue.sound == "coin_splash":
        coin_splash(signal, cue, rng)
        return
    if cue.sound in NOISE_LAYERS:
        moving_noise(signal, cue, rng)
        return
    if cue.sound in {"laugh", "sigh", "voice", "whisper", "breath", "cow"}:
        spoken_texture(signal, cue, rng)
        return
    if cue.sound == "splash":
        splash(signal, cue, rng)
        return
    if cue.sound == "pop":
        def pop(t: float) -> float:
            phase = tau * (375. * t + 4250. * t**2)
            return cue.level * min(1., 850. * t) * exp(-57. * t) * (
                sin(phase) + .27 * sin(phase * 2.) + .16 * rng.uniform(-1., 1.))
        mix(signal, cue.time, .14, pop)
        return
    if cue.sound == "bubbles":
        bubbles(signal, cue, rng)
        return
    # Group impacts to build a cluster rather than a single repeated click.
    hits, decay, pitch, resonance = {
        "bell": (1, .194, 1318., .85),
        "camera": (2, .012, 1060., .20),
        "case": (1, .062, 92., .48),
        "clink": (2, .063, 1820., .67),
        "coins": (7, .044, 2930., .72),
        "gull": (2, .095, 940., .83),
        "kiss": (1, .021, 574., .20),
        "rattle": (7, .015, 630., .24),
        "chirp": (3, .035, 1240., .87),
        "squeak": (2, .015, 2180., .53),
        "wood": (1, .029, 139., .49),
    }[cue.sound]
    for hit in range(hits):
        onset = cue.time + hit * .036 + rng.uniform(0., .008)
        tone = pitch * rng.uniform(.81, 1.22)
        gain = cue.level * rng.uniform(.53, 1.) * (.53 if hits > 5 else 1.)
        smooth = 0.

        def voice(t: float) -> float:
            nonlocal smooth
            noise = rng.uniform(-1., 1.)
            smooth += .13 * (noise - smooth)
            grain = .71 * smooth + .29 * noise
            body = sin(tau * tone * t) + .28 * sin(tau * tone * 2.42 * t)
            if cue.sound == "chirp":
                body = sin(tau * (tone * t + 6500 * t * t))
            if cue.sound == "gull":
                phase = tau * (tone * t + 165. * t**2 - 2440. * t**3)
                body = sin(phase) * (1. + .18 * sin(tau * t * 22.)) + .28 * sin(2. * phase)
            if cue.sound == "squeak":
                phase = tau * (tone * t - 14800. * t**2)
                body = sin(phase) * (.61 + .39 * sin(tau * 154. * t))
                grain += .44 * (noise - smooth)
            attack = min(1., t / (.010 if cue.sound == "chirp" else .0012))
            return gain * attack * exp(-t / decay) * (grain * (1. - resonance) + body * resonance)

        mix(signal, onset, decay * 5, voice)



# Frequency ratio, gain and decay for each instrument's sustained modes.
INSTRUMENTS = {
    "guitar": (.012, ((1., .85, .49), (2., .39, .34), (3.001, .19, .23), (4.006, .10, .17),
                     (5.014, .043, .095), (6.022, .063, .078))),
    "keys": (.015, ((1., .83, .72), (1.0019, .22, .58), (2.002, .21, .50), (3.009, .105, .32),
                    (4.021, .094, .13), (5.035, .049, .075))),
    "dance": (.010, ((1., .76, .30), (2.001, .31, .21), (3.002, .24, .11), (4.19, .18, .042),
                     (6.51, .09, .021))),
    "mallets": (.008, ((1., .84, .57), (3.998, .37, .089), (9.07, .10, .027), (14.5, .061, .018))),
}


def score_note(signal: list[float], onset: float, note: int, gain: float, style: str, hold: float) -> None:
    pitch = 440. * 2 ** ((note - 69) / 12)
    attack, modes = INSTRUMENTS[style]
    high_note = max(0., (note - 55) / 45)
    partials = tuple((tau * pitch * ratio, weight * exp(-high_note * index * .20), fade)
                     for index, (ratio, weight, fade) in enumerate(modes) if pitch * ratio < 12_000.)
    soundboard = 0.

    def pluck(t: float) -> float:
        nonlocal soundboard
        tail = exp(-max(0., t - hold) / .21)
        body = sum(weight * exp(-t / decay) * sin(phase * t) for phase, weight, decay in partials)
        air = .035 * exp(-t / .046) * (sin(tau * 176 * t) + .54 * sin(tau * 263 * t))
        soundboard += .061 * (body - soundboard)
        return gain * min(1., t / attack) * (tail * (.83 * body + .17 * soundboard) + air)

    mix(signal, onset, hold + .70, pluck)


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


def score(signal: list[float], name: str, scene: Scene, seconds: float, rng: Random) -> None:
    root, third, fifth, color = scene.notes
    theme = SCORE_THEMES[name]
    beat, bars = SCORE_PHRASES[theme]
    chords = (
        (root - 12, (root, third, fifth, color)),
        (third - 12, (third, fifth, color, root + 12)),
        (fifth - 12, (fifth, color, root + 10, third + 12)),
        (root - 12, (root, third, fifth, color)),
    )
    style = "mallets" if name in {"aboeko", "ratten", "stink", "tennis"} else scene.style
    gain = {"dance": .094, "warm": .083, "formal": .079, "shore": .070,
            "sports": .062, "worry": .063, "report": .056}[theme]
    cadence = seconds - 1.88
    onset = .21 + rng.uniform(0., .24)
    bar = 0
    while onset < cadence - beat:
        bass, melody = chords[bar % len(chords)]
        score_note(signal, onset, bass, gain * .57, style, beat * 1.6)
        for position, index, accent in bars[bar % len(bars)]:
            time = onset + position * beat + rng.uniform(-.020, .023)
            if time > cadence - .24:
                break
            note = melody[index] - (12 if bar % 3 == 1 and index == 3 else 0)
            score_note(signal, time, note, gain * accent * rng.uniform(.84, 1.12), style, beat * 1.18)
        if theme == "dance":
            for step in range(4):
                time = onset + step * beat
                if time > cadence - .42:
                    break
                kick = .088 if step % 2 == 0 else .059
                mix(signal, time, .23, lambda t: kick * exp(-t / .049)
                    * sin(tau * (46 * t + .68 * (1 - exp(-t / .018)))))
                mix(signal, time + beat * rng.uniform(.43, .55), .083,
                    lambda t: .029 * exp(-t / .020) * rng.uniform(-1., 1.))
        onset += 4. * beat + rng.uniform(-.08, .10)
        bar += 1
    ending = ((0., root - 12, .60), (.09, fifth, .57), (.31, root, .69))
    if name.startswith("ab") or theme in {"sports", "dance"}:
        ending += ((.49, third, .51), (.72, root + 12, .55))
    for delay, note, strength in ending:
        score_note(signal, cadence + delay, note, gain * strength, style, 1.05)


def soundtrack(name: str, seed: int, path: Path) -> None:
    scene = SCENES[name]
    seconds = duration(name)
    signal = [0.] * round(seconds * SAMPLE_RATE)
    rng = Random(seed)
    ambience(signal, scene, rng)
    for cue in scene.cues:
        foley(signal, cue, Random(rng.getrandbits(64)))
    score(signal, name, scene, seconds, rng)
    for index, value in enumerate(signal):
        edge = min(1., index / (.12 * SAMPLE_RATE), (len(signal) - 1 - index) / (.40 * SAMPLE_RATE))
        signal[index] = .43 * tanh(value / .43) * sin(pi * .5 * edge) ** 2
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(finish_effect(signal, scene.level, -4.5))
