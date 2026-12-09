"""Synthesize separate sounds for the island's road, air and harbor traffic."""

import math
import random
from array import array
from sys import byteorder

from interface_sounds import SAMPLE_RATE

TRANSPORT_DURATIONS = {
    "bike38b": .53,
    "brems8b": .82,
    "fliegst2": 2.2,
    "hublop8b": 1.85,
    "hupe": .48,
    "hupe3": .65,
    "nebel48b": 1.5,
    "strasb8b": 1.65,
}
HORNS = {
    "hupe": ((402., 484.), .035, .08),
    "hupe3": ((177., 231.), .045, .14),
    "nebel48b": ((86., 123.), .19, .28),
}


def transport_sound(name: str, seed: int) -> bytes:
    duration = TRANSPORT_DURATIONS[name]
    rng = random.Random(seed)
    samples = array("h")
    hiss = rumble = phase = 0.
    length = round(duration * SAMPLE_RATE)
    for frame in range(length):
        t = frame / SAMPLE_RATE
        progress = frame / length
        noise = rng.uniform(-1., 1.)
        hiss += .19 * (noise - hiss)
        rumble += .014 * (noise - rumble)
        if name in HORNS:
            frequencies, attack, release = HORNS[name]
            signal = sum(
                math.sin(math.tau * frequency * t)
                + .24 * math.sin(math.tau * 2 * frequency * t)
                + .10 * math.sin(math.tau * 3 * frequency * t)
                for frequency in frequencies
            ) * .27 + .09 * hiss
            envelope = min(1., t / attack, (duration - t) / release)
        elif name == "bike38b":
            signal = 0.
            for onset in (0., .115):
                age = t - onset
                if age >= 0:
                    ring = math.sin(math.tau * 1580 * age) + .32 * math.sin(math.tau * 2315 * age)
                    signal += .48 * min(1., age / .002) * ring * math.exp(-age / .096)
            envelope = min(1., (duration - t) / .035)
        elif name == "brems8b":
            phase += math.tau * (1060 - 680 * progress + 74 * math.sin(22 * t)) / SAMPLE_RATE
            signal = .32 * math.sin(phase) + .12 * math.sin(2 * phase) + .35 * (noise - hiss)
            envelope = math.sin(math.pi * progress) ** 1.3 * (1 - .65 * progress)
        elif name == "hublop8b":
            phase += math.tau * (17 - 4 * progress) / SAMPLE_RATE
            blade = max(0., math.sin(phase)) ** 5
            signal = .52 * (blade - .16) + (.24 + .35 * blade) * hiss + .70 * rumble
            envelope = math.sin(math.pi * progress) ** .8
        else:
            jet = name == "fliegst2"
            frequency = (176 - 88 * progress) if jet else (76 - 28 * progress)
            phase += math.tau * frequency / SAMPLE_RATE
            signal = .19 * math.sin(phase) + .11 * math.sin(3 * phase) + .68 * hiss + .94 * rumble
            if not jet:
                signal += .26 * math.sin(5 * phase) * (.45 + .55 * math.sin(37 * t) ** 4)
            envelope = math.sin(math.pi * progress) ** (.75 if jet else 1.35)
        value = round(27_000 * envelope * signal)
        samples.append(min(32767, max(-32768, value)))
    if byteorder == "big":
        samples.byteswap()
    return samples.tobytes()
