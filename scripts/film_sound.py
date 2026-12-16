"""Sound design for the three-second ending and news clips."""
from array import array
from dataclasses import dataclass
from math import exp, pi, sin, tau
from pathlib import Path
from random import Random
from sys import byteorder
from typing import NamedTuple
import wave

from interface_sounds import SAMPLE_RATE, finish_effect
from island_sounds import island_sound, mix, surf_noise
from transport_sounds import transport_sound

FILM_SECONDS = 3


class Cue(NamedTuple):
    time: float
    sound: str
    level: float


@dataclass(frozen=True)
class Scene:
    surf: float = 0.
    wind: float = 0.
    crowd: float = 0.
    cues: tuple[Cue, ...] = ()
    notes: tuple[int, ...] = ()
    level: float = -22.


SCENES = {
    "abende": Scene(surf=.54, wind=.12, cues=(Cue(.31, "nebel48b", 1.14),), notes=(55, 62, 67)),
    "abgeld": Scene(surf=.12, crowd=.28, cues=(Cue(.44, "payedit2", .57), Cue(1.42, "clink", .25)),
                    notes=(60, 64, 67, 72)),
    "ableute": Scene(surf=.17, crowd=.51, cues=(Cue(.19, "disco", .23), Cue(1.84, "clink", .18)), level=-21.),
    "abluxus": Scene(surf=.15, crowd=.12, cues=(Cue(.51, "clink", .41), Cue(1.75, "clink", .19)),
                     notes=(57, 64, 71, 72)),
    "aboeko": Scene(surf=.30, wind=.29, cues=(Cue(.55, "chirp", .34), Cue(1.60, "chirp", .23),
                                           Cue(1.89, "splash", .13)), notes=(55, 62, 69)),
    "abpleite": Scene(surf=.20, wind=.48, cues=(Cue(.94, "rattle", .17),), notes=(50, 57, 60), level=-24.),
    "abrente": Scene(surf=.39, wind=.24, cues=(Cue(.77, "chirp", .19),), notes=(55, 59, 62, 67)),
    "absurfer": Scene(surf=1., wind=.42, cues=(Cue(.34, "splash", .36), Cue(1.51, "splash", .55)), level=-19.),
    "abbbonly": Scene(surf=.24, crowd=.28, cues=(Cue(.44, "clink", .35), Cue(1.15, "clink", .20)),
                      notes=(60, 67, 69, 72)),
    "abcamper": Scene(wind=.35, crowd=.25, cues=(Cue(.50, "rattle", .18), Cue(.87, "chirp", .21),
                                              Cue(1.69, "rattle", .12)), notes=(55, 59, 62)),
    "abchalle": Scene(surf=.42, wind=.35, cues=(Cue(.26, "fliegst2", .53),), notes=(57, 64, 69)),
    "abfries": Scene(surf=.74, wind=.46, cues=(Cue(1.25, "splash", .19),), notes=(55, 60, 62), level=-21.),
    "abhurry": Scene(surf=.16, wind=.17, cues=(Cue(.43, "tick", .32), Cue(.93, "tick", .28),
                                               Cue(1.43, "tick", .33), Cue(1.93, "tick", .28)),
                     notes=(50, 57, 62)),
    "abprwund": Scene(surf=.18, crowd=.30, cues=(Cue(.40, "clink", .24), Cue(1.45, "clink", .17)),
                      notes=(60, 64, 69, 76)),
    "haitauch": Scene(surf=.48, cues=(Cue(.27, "splash", .28), Cue(.44, "bubbles", .81),
                                      Cue(1.14, "bubbles", .64), Cue(1.95, "bubbles", .48))),
    "miss": Scene(surf=.13, crowd=.59, cues=(Cue(.25, "disco", .37), Cue(.75, "clap", .56),
                                          Cue(1.63, "clap", .49), Cue(2.13, "clap", .29)), level=-20.),
    "oel": Scene(surf=.67, wind=.29, cues=(Cue(.42, "nebel48b", .25), Cue(.98, "splash", .29),
                                         Cue(1.91, "splash", .19))),
    "piranhas": Scene(surf=.31, crowd=.16, cues=(Cue(.41, "splash", .58), Cue(.75, "splash", .36),
                                                 Cue(1.61, "rattle", .23))),
    "pleite": Scene(surf=.19, wind=.37, cues=(Cue(.39, "rattle", .18), Cue(1.36, "clink", .16)),
                    notes=(48, 55, 63), level=-24.),
    "ratten": Scene(wind=.08, cues=(Cue(.28, "rattle", .26), Cue(.61, "squeak", .22),
                                  Cue(1.15, "rattle", .45), Cue(1.71, "squeak", .18),
                                  Cue(2.12, "rattle", .19))),
    "saufbier": Scene(crowd=.43, wind=.13, cues=(Cue(.41, "clink", .46), Cue(.80, "clink", .32),
                                                Cue(1.65, "clink", .33)), notes=(55, 62, 65)),
    "spreng": Scene(wind=.32, cues=(Cue(.81, "exploku2", .54), Cue(1.28, "rattle", .23),
                                   Cue(1.91, "rattle", .18)), level=-21.),
    "stink": Scene(wind=.67, crowd=.26, cues=(Cue(.44, "rattle", .18), Cue(1.35, "chirp", .13))),
    "surfwm": Scene(surf=.94, wind=.37, crowd=.25, cues=(Cue(.39, "splash", .36), Cue(.98, "clap", .26),
                                                       Cue(1.48, "splash", .55)), level=-20.),
    "tennis": Scene(crowd=.27, wind=.10, cues=(Cue(.31, "racket", .67), Cue(.66, "bounce", .40),
                                              Cue(1.02, "racket", .57), Cue(1.36, "bounce", .32),
                                              Cue(1.76, "racket", .73), Cue(2.09, "clap", .25))),
    "tuschel": Scene(crowd=.60, wind=.11, cues=(Cue(.54, "clink", .25), Cue(1.22, "rattle", .19))),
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
        swell = .12 + .88 * (.5 + .5 * sin(tau * (.74 * t + .09 * sin(tau * .36 * t)) + wash_start)) ** 3
        gust = .48 + .39 * sin(tau * .43 * t + gust_start) + .13 * sin(tau * 1.27 * t)
        water = .44 * low + .15 * (mid - low)
        signal[index] = scene.surf * swell * water + scene.wind * gust * .60 * air
    if scene.crowd:
        crowd_bed(signal, scene.crowd, rng)


def crowd_bed(signal: list[float], gain: float, rng: Random) -> None:
    # Distant voices with moving vowel resonances and overlapping speech rhythms.
    for _ in range(6):
        pitch = rng.uniform(105., 222.)
        t = rng.uniform(0., .41)
        while t < FILM_SECONDS - .21:
            duration = rng.uniform(.18, .42)
            drift = rng.uniform(-17., 20.)
            vowel = rng.choice(((470., 1120.), (550., 1600.), (660., 1240.), (340., 1780.)))
            modes = tuple(
                (harmonic, (.18 + exp(-((pitch * harmonic - vowel[0]) / 165) ** 2)
                            + .43 * exp(-((pitch * harmonic - vowel[1]) / 285) ** 2)) / harmonic ** .64)
                for harmonic in range(1, 14)
            )
            rate = rng.uniform(4.2, 7.8)
            level = gain * rng.uniform(.012, .027)

            def murmur(age: float) -> float:
                phase = tau * (pitch * age + drift * age**2)
                edge = sin(pi * age / duration) ** 1.6
                syllables = .65 + .35 * sin(tau * rate * age)
                return level * edge * syllables * sum(weight * sin(phase * i) for i, weight in modes)

            mix(signal, t, duration, murmur)
            t += duration + rng.uniform(.06, .28)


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
    for spectator in range(5):
        onset = cue.time + rng.uniform(0., .20)
        pace = rng.uniform(.13, .21)
        for _ in range(rng.randint(3, 5)):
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


def foley(signal: list[float], cue: Cue, rng: Random) -> None:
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
        "clink": (2, .051, 1820., .62),
        "racket": (1, .021, 257., .51),
        "bounce": (1, .014, 168., .68),
        "rattle": (7, .015, 630., .24),
        "tick": (1, .014, 870., .47),
        "chirp": (3, .035, 1240., .87),
        "squeak": (2, .015, 2180., .53),
    }[cue.sound]
    for hit in range(hits):
        onset = cue.time + hit * .036 + rng.uniform(0., .020)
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


def soundtrack(name: str, seed: int, path: Path) -> None:
    scene = SCENES[name]
    rng = Random(seed)
    signal = [0.] * (FILM_SECONDS * SAMPLE_RATE)
    ambience(signal, scene, rng)
    for cue in scene.cues:
        foley(signal, cue, rng)
    for index, note in enumerate(scene.notes):
        pitch = 440. * 2 ** ((note - 69) / 12)

        def pluck(t: float) -> float:
            phase = tau * pitch * t
            return (.045 if name == "abende" else .080) * min(1., t / .009) * (
                sin(phase) * exp(-t / .26) + .34 * sin(2. * phase) * exp(-t / .12)
                + .13 * sin(3.01 * phase) * exp(-t / .046)
            )

        mix(signal, .31 + .38 * index, 1.10, pluck)
    for index, value in enumerate(signal):
        edge = min(1., index / (.095 * SAMPLE_RATE), (len(signal) - 1 - index) / (.36 * SAMPLE_RATE))
        signal[index] = value * (.5 - .5 * sin(pi * (.5 - edge)))
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(finish_effect(signal, scene.level, -4.))
