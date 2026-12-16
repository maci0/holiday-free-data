"""Synchronized foley and score for the resort films."""

import wave
from array import array
from dataclasses import dataclass
from math import exp, pi, sin, tanh, tau
from pathlib import Path
from random import Random
from sys import byteorder
from typing import NamedTuple

from film_timing import duration
from interface_sounds import SAMPLE_RATE, finish_effect
from island_sounds import island_sound, mix, surf_noise
from transport_sounds import transport_sound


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

SCENES = {
    "abbbonly": Scene(
        surf=.42, crowd=.38, notes=(60, 64, 67, 69),
        cues=(Cue(2.1, "wood", .36), Cue(2.17, "clink", .22), Cue(4., "pour", .54, 2.0),
              Cue(8.4, "clink", .42), Cue(10., "wood", .19))),
    "abcamper": Scene(
        wind=.38, surf=.19, crowd=.21, notes=(55, 59, 62, 69),
        cues=(Cue(.7, "chirp", .11), Cue(2.4, "tick", .32), Cue(2.46, "fire", .38, 10.9),
              Cue(5.3, "cloth", .25, .8), Cue(8., "footsteps", .21, 2.), Cue(9., "engine", .12, 3.5))),
    "abchalle": Scene(
        surf=.50, wind=.51, notes=(57, 61, 64, 69), style="keys",
        cues=(Cue(.02, "flyby", .80, 4.65), Cue(3.25, "cloth", .31, .8),
              Cue(4.2, "engine", .28, 5.4), Cue(7.6, "chirp", .12), Cue(10.6, "splash", .18))),
    "abende": Scene(
        surf=.68, wind=.23, notes=(55, 59, 62, 67), style="keys",
        cues=(Cue(1.3, "chirp", .14), Cue(3.65, "splash", .27), Cue(4.98, "engine", .50, 6.7),
              Cue(6.2, "nebel48b", .94), Cue(7.53, "splash", .27), Cue(10.37, "splash", .31),
              Cue(13.1, "chirp", .12), Cue(14.5, "splash", .19))),
    "abfries": Scene(
        surf=.85, wind=.57, notes=(55, 60, 62, 67),
        cues=(Cue(1., "splash", .33), Cue(3.3, "engine", .45, 5.8), Cue(4.12, "splash", .44),
              Cue(6.65, "splash", .34), Cue(8.44, "splash", .24), Cue(10.4, "gull", .38),
              Cue(12.3, "splash", .29))),
    "abgeld": Scene(
        surf=.18, crowd=.19, notes=(60, 64, 67, 72), style="keys",
        cues=(Cue(2.2, "drawer", .51, .46), Cue(4.8, "coins", .49), Cue(5.2, "coins", .30),
              Cue(9.2, "paper", .41, .75), Cue(12., "paper", .31, .5), Cue(12.19, "payedit2", .44),
              Cue(13.4, "wood", .18))),
    "abhurry": Scene(
        wind=.23, notes=(50, 57, 62, 65), style="keys",
        cues=tuple(Cue(.34 + beat, "tick", .29 if beat % 2 else .40) for beat in range(10))
        + (Cue(2., "paper", .22, 1.9), Cue(5.5, "paper", .47, .52), Cue(6.5, "bell", .71),
           Cue(7.5, "cloth", .32, .75))),
    "ableute": Scene(
        surf=.19, crowd=.62, notes=(57, 60, 64, 67), style="dance", level=-20.,
        cues=(Cue(2.0, "cloth", .22, 2.5), Cue(5.1, "footsteps", .19, 1.2), Cue(7.8, "clink", .22),
              Cue(9.1, "clap", .53, 2.), Cue(9.16, "cheer", .49, 1.8),
              Cue(11.6, "clap", .68, 2.75), Cue(11.63, "cheer", .65, 2.6))),
    "abluxus": Scene(
        surf=.34, crowd=.19, notes=(57, 61, 64, 71),
        cues=(Cue(3.03, "cloth", .15, 1.7), Cue(6.1, "clink", .53), Cue(6.19, "clink", .24),
              Cue(8.4, "sip", .28, .65), Cue(12.4, "clink", .40), Cue(14.1, "wood", .16))),
    "aboeko": Scene(
        surf=.43, wind=.33, notes=(55, 59, 62, 69), style="keys",
        cues=(Cue(1.3, "chirp", .22), Cue(2., "insect", .34, 2.), Cue(4.44, "chirp", .23),
              Cue(6.3, "splash", .51), Cue(8.2, "insect", .21, .65), Cue(9.1, "chirp", .27),
              Cue(10.52, "gull", .24), Cue(11.2, "chirp", .17))),
    "abpleite": Scene(
        surf=.17, wind=.46, notes=(50, 53, 57, 60), style="keys", level=-23.,
        cues=(Cue(.05, "rain", .55, 13.8), Cue(3.2, "paper", .44, .82),
              Cue(5.1, "paper", .35, 1.6), Cue(6.57, "splash", .19), Cue(8.2, "thunder", .61, 2.9),
              Cue(10.1, "cloth", .28, 1.3), Cue(12.5, "splash", .16))),
    "abprwund": Scene(
        surf=.22, crowd=.27, notes=(60, 64, 69, 71), style="keys",
        cues=(Cue(1.7, "paper", .18, .43), Cue(2., "voice", .56, 4.), Cue(6.8, "clink", .23),
              Cue(8., "voice", .51, 4.), Cue(12., "flyby", .34, 3.), Cue(15., "voice", .46, 3.),
              Cue(19.15, "radio", .24, 1.1), Cue(20.05, "tick", .23))),
    "abrente": Scene(
        surf=.56, wind=.34, notes=(55, 59, 62, 67),
        cues=(Cue(2., "engine", .23, 4.7), Cue(2.6, "gull", .31), Cue(5.5, "chirp", .25),
              Cue(7.3, "cloth", .18, 1.2), Cue(9.3, "splash", .21), Cue(11.4, "cloth", .16, 1.1),
              Cue(13.1, "clink", .27), Cue(14.4, "sip", .23, .73), Cue(15.1, "wood", .22))),
    "absurfer": Scene(
        surf=1.12, wind=.57, notes=(55, 58, 62, 65), level=-19.,
        cues=(Cue(.9, "splash", .24), Cue(2.65, "breaker", .56, 1.55), Cue(3.6, "splash", .94),
              Cue(4.25, "splash", .43), Cue(6.45, "breaker", .62, 1.6), Cue(7.4, "splash", 1.0),
              Cue(8.12, "splash", .38))),
    "haitauch": Scene(
        surf=.19, notes=(43, 50, 53, 57), style="keys",
        cues=(Cue(.05, "underwater", .61, 7.92), Cue(.47, "bubbles", .38), Cue(1.85, "bubbles", .29),
              Cue(3.5, "splash", .45), Cue(3.56, "bubbles", .86), Cue(4.6, "splash", .58),
              Cue(5.2, "bubbles", .45), Cue(6.26, "bubbles", .30), Cue(7.35, "splash", .44),
              Cue(7.41, "bubbles", .63))),
    "miss": Scene(
        surf=.11, crowd=.64, notes=(60, 64, 67, 72), style="dance", level=-20.,
        cues=(Cue(.5, "footsteps", .24, .9), Cue(2.05, "clap", .32, .74), Cue(3.10, "camera", .55),
              Cue(3.42, "camera", .41), Cue(3.9, "camera", .57), Cue(4.45, "clap", .75, 1.45),
              Cue(4.49, "cheer", .59, 1.4))),
    "oel": Scene(
        surf=.83, wind=.33, notes=(48, 55, 58, 62), style="keys",
        cues=(Cue(.46, "engine", .48, 7.5), Cue(2.3, "gull", .23), Cue(4.35, "nebel48b", .39),
              Cue(5., "drawer", .38, .64), Cue(5.56, "splash", .43), Cue(6., "pump", .55, 9.63),
              Cue(6.76, "bubbles", .43), Cue(9.08, "splash", .52), Cue(11.7, "bubbles", .45),
              Cue(12.3, "splash", .41), Cue(15.05, "drawer", .34, .83), Cue(16.2, "splash", .26))),
    "piranhas": Scene(
        surf=.43, crowd=.19, notes=(48, 51, 55, 61), style="keys",
        cues=(Cue(1.6, "cloth", .22, .7), Cue(2.1, "splash", .81), Cue(2.21, "rattle", .37),
              Cue(4.8, "splash", .86), Cue(4.89, "rattle", .39), Cue(5.1, "bubbles", .48),
              Cue(7.25, "splash", .97), Cue(7.42, "rattle", .49), Cue(8.59, "splash", .26))),
    "pleite": Scene(
        wind=.40, notes=(48, 51, 55, 62), style="keys", level=-23.,
        cues=(Cue(.6, "tick", .35), Cue(.77, "tick", .31), Cue(1.02, "paper", .34, .57),
              Cue(2.15, "shutter", .65, .86), Cue(3.25, "paper", .37, .74),
              Cue(4.45, "cloth", .23, .58), Cue(4.52, "sigh", .34, .78))),
    "ratten": Scene(
        wind=.32, notes=(53, 56, 60, 62),
        cues=(Cue(1., "scurry", .63, 1.4), Cue(3.5, "squeak", .29), Cue(3.76, "squeak", .21),
              Cue(5.1, "scurry", .73, 1.3), Cue(5.17, "wood", .55), Cue(6.9, "scurry", .67, .63),
              Cue(8.95, "scurry", .84, 1.45), Cue(9.24, "squeak", .35), Cue(9.35, "scurry", .76, 1.33),
              Cue(10.2, "rattle", .28))),
    "saufbier": Scene(
        crowd=.55, wind=.19, notes=(55, 59, 62, 65),
        cues=(Cue(1.25, "wood", .41), Cue(3.25, "clink", .68), Cue(3.45, "pour", .41, 1.0),
              Cue(4.6, "sip", .38, .9), Cue(6.7, "wood", .50), Cue(6.71, "clink", .28),
              Cue(8.15, "laugh", .56, 1.2))),
    "spreng": Scene(
        wind=.31, notes=(43, 46, 50, 55), style="keys", level=-20.,
        cues=(Cue(2.3, "tick", .26), Cue(4.1, "footsteps", .32, 1.5),
              Cue(5.34, "wire", .23, .68), Cue(6.2, "exploku2", 1.2), Cue(6.23, "thunder", .88, 3.4),
              Cue(6.65, "debris", .78, 1.55), Cue(8.25, "debris", .32, 1.4),
              Cue(10.3, "debris", .55, 1.45), Cue(11., "thunder", .24, 1.87))),
    "stink": Scene(
        wind=.47, crowd=.23, notes=(50, 53, 57, 59),
        cues=(Cue(1.5, "sigh", .42, .67), Cue(3.5, "cloth", .32, .58), Cue(4.4, "cloth", .40, .45),
              Cue(5.2, "cloth", .36, .52), Cue(6.65, "footsteps", .31, .62),
              Cue(8.5, "cloth", .43, .82), Cue(9.05, "chirp", .16))),
    "surfwm": Scene(
        surf=1.02, wind=.48, crowd=.33, notes=(57, 60, 64, 67), level=-20.,
        cues=(Cue(1.9, "breaker", .55, 1.6), Cue(2.9, "splash", .89), Cue(3.44, "clap", .32, .98),
              Cue(4.6, "breaker", .62, 1.6), Cue(5.6, "splash", 1.), Cue(6.22, "clap", .62, 1.7),
              Cue(6.3, "cheer", .57, 1.6))),
    "tennis": Scene(
        crowd=.30, wind=.25, notes=(57, 61, 64, 69),
        cues=tuple(Cue(time, "racket", level) for time, level in (
            (1.30, .66), (2.52, .61), (3.72, .68), (4.62, .67), (5.78, .72),
            (6.96, .64), (8.26, .82)))
        + tuple(Cue(time, "bounce", .44) for time in (1.98, 3.15, 4.22, 5.24, 6.4, 7.58, 9.1))
        + (Cue(6.5, "footsteps", .27, .45), Cue(9.4, "clap", .72, 2.4),
           Cue(9.53, "cheer", .51, 2.28))),
    "tuschel": Scene(
        crowd=.63, wind=.21, notes=(55, 58, 62, 65), style="keys",
        cues=(Cue(2., "camera", .45), Cue(3.05, "camera", .39), Cue(4.2, "cloth", .35, .65),
              Cue(5., "voice", .62, 3.5), Cue(10.05, "camera", .54), Cue(10.4, "camera", .38),
              Cue(11.25, "voice", .54, 3.1), Cue(15.5, "cloth", .29, .85),
              Cue(16.6, "camera", .47))),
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
        voiced = rng.uniform(.018, .057) if cue.sound != "sigh" else 0.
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


def applause(signal: list[float], cue: Cue, rng: Random) -> None:
    for _ in range(7):
        onset = cue.time + rng.uniform(0., .20)
        pace = rng.uniform(.13, .21)
        for _ in range(max(2, round((cue.length or .83) / pace + rng.uniform(-1.8, .2)))):
            level = cue.level * rng.uniform(.06, .16)
            tone = rng.uniform(380., 820.)
            decay = rng.uniform(.012, .029)
            hand = 0.

            def clap(t: float) -> float:
                nonlocal hand
                noise = rng.uniform(-1., 1.)
                hand += .32 * (noise - hand)
                contact = (noise - .58 * hand) * exp(-t / .0037)
                body = .66 * hand + .30 * sin(tau * tone * t)
                return level * min(1., t / .0011) * (contact + body * exp(-t / decay))

            mix(signal, onset, .105, clap)
            onset += pace + rng.uniform(-.037, .048)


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
    if cue.sound in {"voice", "sigh"}:
        for guest in range(3 if cue.sound == "voice" else 1):
            delay = guest * rng.uniform(.12, .27)
            conversation(signal, Cue(cue.time + delay, cue.sound, cue.level * (.23 if not guest else .098),
                                     cue.length - delay), rng)
        return
    until = cue.time + cue.length
    onset = cue.time
    while onset < until:
        pitch = rng.uniform(173., 294.)
        span = min(until - onset, rng.uniform(.10, .38))
        drift = rng.uniform(-77., 20.)
        level = cue.level * rng.uniform(.11, .24)
        vowel = rng.choice(((450., 810.), (695., 1320.), (370., 1480.), (560., 1660.)))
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
    if cue.sound == "cheer" and cue.level > .18:
        spoken_texture(signal, Cue(cue.time + .13, "cheer", cue.level * .45, cue.length * .83), rng)


# Smoothing coefficients separate low pressure, body and surface noise.
# Attack and release are seconds. The tone supplies a motor, whine or resonance.
NOISE_LAYERS = {
    "breaker": (.90, .57, .38, .42, .20, 0.),
    "cloth": (.11, .54, .27, .10, .14, 0.),
    "debris": (.80, .54, .39, .025, .32, 43.),
    "drawer": (.43, .54, .37, .025, .075, 103.),
    "engine": (.66, .24, .12, .69, 1.17, 43.),
    "flyby": (.95, .36, .18, 1.24, 1.65, 99.),
    "footsteps": (.65, .47, .32, .04, .18, 49.),
    "insect": (.02, .21, .15, .19, .24, 114.),
    "paper": (.11, .52, .57, .035, .18, 0.),
    "pour": (.13, .56, .47, .11, .24, 0.),
    "pump": (.67, .37, .21, .47, .58, 55.),
    "radio": (.14, .32, .70, .052, .23, 131.),
    "rain": (.25, .56, .62, .26, .62, 0.),
    "scurry": (.21, .54, .62, .055, .18, 0.),
    "shutter": (.68, .59, .38, .05, .13, 64.),
    "sip": (.24, .48, .33, .13, .18, 0.),
    "thunder": (2.1, .31, .09, .072, 1.3, 35.),
    "underwater": (1.5, .23, .08, .37, .55, 29.),
    "wire": (.05, .41, .43, .05, .12, 155.),
}


def moving_noise(signal: list[float], cue: Cue, rng: Random) -> None:
    bass, body, grit, attack, release, tone = NOISE_LAYERS[cue.sound]
    phase = rng.uniform(0., tau)
    slow = mid = fast = 0.
    articulations = {
        "breaker": (1.42, .30), "cloth": (1.1, .13), "debris": (7.25, .74), "drawer": (11.2, .50),
        "engine": (22., .29), "flyby": (25., .34), "footsteps": (2.8, .87),
        "insect": (28., .36), "paper": (1.9, .22), "pour": (2.4, .12), "pump": (15., .55),
        "radio": (9.7, .78), "rain": (.49, .035), "scurry": (14., .88), "shutter": (19.2, .73),
        "sip": (3.7, .25), "thunder": (2.1, .47), "underwater": (1.18, .46), "wire": (24., .54),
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
        rate_shift = 1.16 - .44 * t / cue.length if cue.sound == "flyby" else .92 + .12 * pulse
        phase += tau * tone * rate_shift / SAMPLE_RATE
        resonance = (.22 * sin(phase) + .085 * sin(phase * 2.01) + .037 * sin(phase * 3.1)) if tone else 0.
        return cue.level * edge * (1 - depth + depth * pulse) * (
            bass * slow + body * (mid - slow) + grit * (fast - mid) + resonance
        )

    mix(signal, cue.time, cue.length, motion)


def campfire(signal: list[float], cue: Cue, rng: Random) -> None:
    slow = mid = 0.

    def ember(t: float) -> float:
        nonlocal slow, mid
        noise = rng.uniform(-1., 1.)
        slow += .019 * (noise - slow)
        mid += .125 * (noise - mid)
        edge = min(1., t / .4, (cue.length - t) / 1.2)
        return cue.level * edge * (.21 * slow + .096 * (mid - slow))

    mix(signal, cue.time, cue.length, ember)
    onset = cue.time + .13
    while onset < cue.time + cue.length - .20:
        split = rng.random() < .14
        sparks = rng.randrange(1, 5)
        for _ in range(sparks):
            amplitude = cue.level * rng.uniform(.07, .19) * (2.1 if split else 1.)
            decay = rng.uniform(.003, .019)
            pitch = rng.uniform(390., 840.) if split else rng.uniform(1250., 3900.)
            wood = 0.

            def crack(t: float) -> float:
                nonlocal wood
                noise = rng.uniform(-1., 1.)
                wood += .23 * (noise - wood)
                snap = (noise - .65 * wood) * exp(-t / (decay * .37))
                return amplitude * min(1., t / .0016) * (
                    .73 * snap + exp(-t / decay) * (.49 * wood + .12 * sin(tau * pitch * t))
                )

            mix(signal, onset, decay * 5, crack)
            onset += rng.uniform(.012, .052)
        onset += rng.expovariate(2.6 if split else 4.6)


def foley(signal: list[float], cue: Cue, rng: Random) -> None:
    if cue.sound == "fire":
        campfire(signal, cue, rng)
        return
    if cue.sound in NOISE_LAYERS:
        moving_noise(signal, cue, rng)
        return
    if cue.sound in {"cheer", "laugh", "sigh", "voice"}:
        spoken_texture(signal, cue, rng)
        return
    if cue.sound == "splash":
        splash(signal, cue, rng)
        return
    if cue.sound == "bubbles":
        bubbles(signal, cue, rng)
        return
    if cue.sound == "clap":
        applause(signal, cue, rng)
        return
    if cue.sound in {"payedit2", "disco", "exploku2", "nebel48b", "fliegst2"}:
        synthesize = transport_sound if cue.sound in {"nebel48b", "fliegst2"} else island_sound
        samples = array("h")
        samples.frombytes(synthesize(cue.sound, rng.getrandbits(64)))
        if byteorder == "big":
            samples.byteswap()
        start = round(cue.time * SAMPLE_RATE)
        for index, sample in enumerate(samples[:len(signal) - start]):
            signal[start + index] += cue.level * sample / 32768
        return

    # Group impacts to build a cluster rather than a single repeated click.
    hits, decay, pitch, resonance = {
        "bell": (1, .194, 1318., .85),
        "camera": (2, .012, 1060., .20),
        "clink": (2, .063, 1820., .67),
        "coins": (7, .044, 2930., .72),
        "gull": (2, .095, 940., .83),
        "racket": (1, .021, 257., .51),
        "bounce": (1, .014, 168., .68),
        "rattle": (7, .015, 630., .24),
        "tick": (1, .014, 870., .47),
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
            if cue.sound == "racket":
                string = .40 * sin(tau * 747. * t) * exp(-t / .020)
                snap = .86 * noise * exp(-t / .0039)
                grain = .28 * grain + string + snap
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


def score(signal: list[float], name: str, scene: Scene, seconds: int, rng: Random) -> None:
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
    signal = [0.] * (seconds * SAMPLE_RATE)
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
