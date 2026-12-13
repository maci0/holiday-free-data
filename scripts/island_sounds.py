"""Wildlife, venue ambience and event effects for the island."""

import math
import random
from array import array
from sys import byteorder

from interface_sounds import SAMPLE_RATE

ISLAND_DURATIONS = {
    "disco": 2.72,
    "duck8b": .28,
    "elefant": 1.34,
    "elektriz": .81,
    "exploku1": 1.08,
    "exploku2": 1.64,
    "hole-in": .52,
    "klaerku": 1.43,
    "klonga8b": .28,
    "loewe8b": 1.46,
    "payedit2": .36,
    "putt": .078,
    "waal": 1.75,
}

# Onset, fundamentals, pitch glide, modulation rate, breath, and strength.
CALLS = {
    "duck8b": ((.025, 340., -.30, 19., .34, .80),),
    "elefant": ((.04, 190., 1.15, 6., .21, .71), (.57, 264., -.73, 9., .25, .50)),
    "loewe8b": ((.03, 78., -.38, 13., .75, .89), (.32, 115., -.43, 17., .68, .66)),
    "waal": ((.06, 164., .73, 2.5, .12, .56), (.48, 293., -.55, 4., .14, .48)),
}

# Onset, resonances, decay, and level of each impact.
IMPACTS = {
    "putt": ((0., (840., 1780., 2620.), .024, .85),),
    "hole-in": ((.03, (650., 1130., 2090.), .055, .68), (.085, (460., 1470.), .041, .46),
                (.13, (400., 1260.), .044, .32)),
    "klonga8b": ((0., (445., 1325., 2260.), .050, .61), (.055, (690., 1830.), .042, .39)),
    "payedit2": ((0., (1180., 2041., 3313.), .071, .48), (.059, (1560., 2599., 3816.), .066, .40),
                 (.11, (1981., 2971.), .055, .35)),
}


def island_sound(name: str, seed: int) -> bytes:
    duration = ISLAND_DURATIONS[name]
    length = round(duration * SAMPLE_RATE)
    rng = random.Random(seed)
    signal = array("f")
    filtered = bass = 0.
    for frame in range(length):
        t = frame / SAMPLE_RATE
        noise = rng.uniform(-1., 1.)
        filtered += .26 * (noise - filtered)
        bass += .012 * (noise - bass)
        if name in CALLS:
            value = 0.
            for onset, fundamental, glide, pulse, breath, strength in CALLS[name]:
                age = t - onset
                if age < 0:
                    continue
                cycle = math.tau * fundamental * (age + .5 * glide * age**2 / duration)
                cycle += .33 * math.sin(math.tau * pulse * age)
                voice = math.sin(cycle) + .39 * math.sin(2 * cycle) + .18 * math.sin(4 * cycle)
                envelope = math.sin(math.pi * age / (duration - onset)) ** 1.35
                value += strength * envelope * ((1 - breath) * voice + breath * (filtered + bass))
        elif name in IMPACTS:
            value = 0.
            for onset, resonances, decay, level in IMPACTS[name]:
                age = t - onset
                if age < 0:
                    continue
                ring = sum(math.sin(math.tau * pitch * age) / (harmonic + 1)
                           for harmonic, pitch in enumerate(resonances))
                value += level * math.exp(-age / decay) * (
                    .27 * noise * math.exp(-age / .006) + ring * min(1., age / .001)
                )
        elif name.startswith("exploku"):
            heavy = name == "exploku2"
            amount = 1. if heavy else .72
            crack = (noise - .52 * filtered) * math.exp(-t / .019)
            pressure = math.sin(math.tau * (77 * t - 19 * t**2)) * math.exp(-t / (.13 if heavy else .075))
            debris = (1.8 * bass + .31 * filtered) * math.exp(-t / (.38 if heavy else .23))
            if heavy and t >= .14:
                debris += 1.6 * bass * math.exp(-(t - .14) / .41)
            value = amount * (.56 * crack + .66 * pressure + debris)
        elif name == "elektriz":
            gate = max(0., math.sin(math.tau * 13 * t) + .27 * math.sin(math.tau * 37 * t)) ** 2
            value = (.49 * noise + .28 * math.sin(math.tau * 720. * t)) * gate * math.exp(-2.8 * t)
        elif name == "klaerku":
            bubble = math.sin(math.tau * (183 * t - 12. * math.sin(math.tau * .78 * t)))
            gate = .28 + .72 * math.sin(math.tau * 4.3 * t) ** 8
            value = (.54 * filtered + .37 * bubble * gate + .61 * bass) * math.sin(math.pi * t / duration)
        else:  # Dance-floor bass, kick and alternating closed hi-hat.
            tick, age = divmod(t, .17)
            pulse = int(tick)
            frequency = (55., 55., 65.4, 49.)[(pulse // 4) % 4]
            bassline = .52 * math.sin(math.tau * frequency * age) * math.exp(-age / .10)
            kick = .55 * math.sin(math.tau * (65 * age - 51 * age**2)) if pulse % 2 == 0 else 0.
            hat = (noise - .57 * filtered) * (.22 if pulse % 2 else .09)
            value = bassline + (kick + hat) * math.exp(-age / .045)
        fade_in = min(1., t / .0025)
        fade_out = min(1., (length - 1 - frame) / (.027 * SAMPLE_RATE))
        signal.append(value * fade_in * fade_out)

    scale = 20_000 / max(map(abs, signal))
    samples = array("h", (round(value * scale) for value in signal))
    if byteorder == "big":
        samples.byteswap()
    return samples.tobytes()
