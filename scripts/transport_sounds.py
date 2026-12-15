"""Synthesize separate sounds for the island's road, air and harbor traffic."""

import random
from math import exp, pi, sin, tanh, tau

from interface_sounds import SAMPLE_RATE, finish_effect

TRANSPORT_DURATIONS = {
    "bike38b": .53,
    "brems8b": .82,
    "fliegst2": 2.2,
    "hublop8b": 1.85,
    "hupe": .48,
    "hupe3": .65,
    "nebel48b": 1.5,
    "strasb8b": .434,
}
# Voice onsets, pitches and gains, then pressure attack, release, droop and partials.
HORNS = {
    "hupe": (((.008, 382., 1.), (.029, 459., .73)), .021, .073, .041, (.49, .65, .35, .22)),
    "hupe3": (((.018, 171., 1.), (.079, 212., .64)), .050, .15, .058, (.90, .43, .34, .27, .15)),
    "nebel48b": (((.046, 88., 1.), (.19, 113., .32)), .16, .34, .043, (.84, .58, .18, .12)),
}
LEVELS = {
    "bike38b": (-23., -8.), "brems8b": (-22., -8.),
    "fliegst2": (-25., -10.), "hublop8b": (-24., -10.),
    "hupe": (-22., -10.), "hupe3": (-22., -10.), "nebel48b": (-24., -11.),
    "strasb8b": (-22., -8.),
}
BELL_MODES = ((1406., .50, .16), (1442., .36, .14), (2056., .24, .073), (3070., .37, .035), (4487., .17, .015))


def transport_sound(name: str, seed: int) -> bytes:
    duration = TRANSPORT_DURATIONS[name]
    rng = random.Random(seed)
    horn = HORNS.get(name)
    samples: list[float] = []
    hiss = body = rumble = phase = 0.
    length = round(duration * SAMPLE_RATE)
    reflections = (round(.029 * SAMPLE_RATE), round(.053 * SAMPLE_RATE))
    gravel = [(onset, rng.uniform(170., 320.), rng.uniform(.7, 1.))
              for onset in (.013, .049, .086, .132, .190, .252, .323)] if name == "strasb8b" else []
    for frame in range(length):
        t = frame / SAMPLE_RATE
        progress = frame / length
        noise = rng.uniform(-1., 1.)
        hiss += .23 * (noise - hiss)
        body += .026 * (noise - body)
        rumble += .005 * (noise - rumble)
        air = hiss - body
        grit = noise - hiss
        envelope = 1.
        if horn is not None:
            voices, attack, release, droop, partials = horn
            signal = .24 * air + .18 * body
            for onset, frequency, gain in voices:
                age = t - onset
                if age < 0:
                    continue
                pressure = min(1., age / attack)
                sweep = age + .095 * attack * (1 - exp(-age / attack)) - droop * age**2 / duration
                angle = tau * frequency * sweep + .55 * sin(tau * (4.6 + 1.6 * gain) * age)
                reed = sin(angle) + sum(level * sin(n * angle + .19 * n)
                                        for n, level in enumerate(partials, 2))
                signal += gain * pressure * (1 + .10 * sin(tau * 11 * age)) * (.46 * reed + .32 * air)
            signal *= min(1., t / .012, (duration - t) / release)
            for delay, level in zip(reflections, (.12, .06), strict=True):
                if frame >= delay:
                    signal += level * samples[frame - delay]
        elif name == "bike38b":
            signal = 0.
            for onset, gain in ((.003, 1.), (.106, .58)):
                age = t - onset
                if age >= 0:
                    ring = sum(level * sin(tau * frequency * age) * exp(-age / decay)
                               for frequency, level, decay in BELL_MODES)
                    signal += gain * min(1., age / .0011) * (ring + .34 * grit * exp(-age / .0045))
            signal = tanh(1.4 * signal)
        elif name == "brems8b":
            phase += tau * (2050 - 1250 * progress + 180 * air) / SAMPLE_RATE
            judder = sin(tau * t * (32 - 9 * progress))
            slip = min(1., t / .085) * (1 - progress) ** 1.35
            squeal = .15 * max(0., judder) * (sin(phase) + .19 * sin(2 * phase))
            signal = slip * (.76 * air + .085 * grit + squeal) * (1 + .23 * judder)
            signal = tanh(2.8 * (signal + .95 * body * sin(pi * progress) ** 2))
        elif name == "hublop8b":
            phase += tau * (16.4 - 2.6 * progress + .53 * sin(5.7 * t)) / SAMPLE_RATE
            blade = max(0., sin(phase)) ** 8
            shaft = tau * t * (99 - 16 * progress) + .19 * sin(phase)
            pulse = .28 * (blade - .137) + (1 + 1.75 * blade) * (.52 * body + .22 * air)
            signal = tanh(2.0 * (pulse + .13 * sin(shaft) + .052 * sin(2 * shaft + .6) + .82 * rumble))
            envelope = sin(pi * progress) ** 1.15
        elif name == "fliegst2":
            flyby = .5 + .5 * tanh(8 * (progress - .46))
            phase += tau * (232 - 91 * flyby + 10 * rumble) / SAMPLE_RATE
            fan = .075 * sin(phase) + .064 * sin(3 * phase) + .047 * sin(6 * phase + .3 * sin(23 * t))
            intake = (1 - flyby) * (.68 * air + .07 * grit + .14 * sin(8 * phase))
            exhaust = (.48 + 1.2 * flyby) * body + (1 + flyby) * rumble
            signal = fan + intake + exhaust
            envelope = sin(pi * progress) ** 1.30
        else:
            signal = (.78 * air + .43 * body + .10 * grit) * sin(pi * progress) ** 1.7
            scatter = .52 * air + .13 * grit
            for onset, frequency, gain in gravel:
                age = t - onset
                if age >= 0:
                    knock = .55 * sin(tau * frequency * age) + .22 * sin(tau * 2.97 * frequency * age)
                    signal += gain * min(1., age / .002) * (knock + scatter) * exp(-age / .020)
        fade = min(1., t / .006, (length - 1 - frame) / (.035 * SAMPLE_RATE))
        samples.append(signal * envelope * fade)
    return finish_effect(samples, *LEVELS[name])
