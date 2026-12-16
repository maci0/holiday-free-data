"""Wildlife, venue ambience and event effects for the island."""

import random
from collections.abc import Callable, Iterator
from math import exp, pi, sin, tanh, tau

from interface_sounds import SAMPLE_RATE, finish_effect

ISLAND_DURATIONS = {
    "disco": 2.72,
    "elektriz": .81,
    "exploku1": 1.08,
    "exploku2": 1.64,
    "hole-in": .52,
    "klaerku": 1.43,
    "klonga8b": .28,
    "payedit2": .36,
    "putt": .078,
}

FIELD_RECORDINGS = {"duck8b": .28, "elefant": 1.34, "loewe8b": 1.46, "moew2": 3., "waal": 1.75}

LEVELS = {
    "disco": -24.,
    "elektriz": -23.,
    "exploku1": -23.,
    "exploku2": -22.,
    "hole-in": -25.,
    "klaerku": -25.,
    "klonga8b": -23.,
    "payedit2": -24.,
    "putt": -26.,
}

# Onset, resonances, decay and force.
IMPACTS = {
    "putt": ((0., (710., 1370., 2460.), .011, .80),),
    "hole-in": (
        (.017, (605., 1370., 2290.), .011, .56), (.052, (337., 720., 1190.), .024, 1.),
        (.103, (520., 820., 1670.), .021, .64), (.139, (390., 726., 1120.), .026, .46),
        (.163, (420., 690., 1040.), .020, .29), (.180, (355., 748., 1260.), .018, .19),
    ),
    "klonga8b": (
        (0., (113., 305., 490.), .029, 1.),
        (.016, (195., 370., 635.), .019, .40),
        (.042, (95., 238., 613.), .017, .21),
    ),
    "payedit2": (
        (.013, (1330., 2765., 4270.), .043, .70), (.040, (1790., 3390., 4940.), .036, .64),
        (.086, (1510., 3165., 4580.), .060, .55), (.122, (2045., 3700., 5300.), .037, .41),
        (.146, (1750., 3130., 4820.), .049, .27),
    ),
}


def mix(signal: list[float], onset: float, duration: float, voice: Callable[[float], float]) -> None:
    start = round(onset * SAMPLE_RATE)
    length = min(len(signal) - start, round(duration * SAMPLE_RATE))
    for frame in range(length):
        edge = min(1., frame / 32, (length - 1 - frame) / 144)
        signal[start + frame] += edge * voice(frame / SAMPLE_RATE)


def surf_noise(rng: random.Random, samples: int) -> Iterator[tuple[float, float, float]]:
    swell = wash = foam = 0.
    for _ in range(samples):
        noise = rng.uniform(-1, 1)
        swell += .006 * (noise - swell)
        wash += .043 * (noise - wash)
        foam += .18 * (noise - foam)
        yield swell, wash, foam


def disco(signal: list[float], rng: random.Random) -> None:
    step = .125
    for kick in (1, 5, 9, 13, 17):
        mix(signal, kick * step, .25, lambda t: .64 * exp(-t / .062) * (
            sin(tau * (51 * t + 1.03 * (1 - exp(-t / .015))))
            + .24 * rng.uniform(-1., 1.) * exp(-t / .004)
        ))
    for hat in (0, 3, 4, 7, 10, 11, 15, 16, 19, 20):
        decay = .046 if hat in (3, 7, 11, 15, 19) else .013
        mix(signal, hat * step, decay * 4, lambda t, decay=decay: .21 * exp(-t / decay) * (
            rng.uniform(-1., 1.) + .23 * sin(tau * 6130 * t)
        ))
    for backbeat in (5, 13):
        for delay, level in ((0., .29), (.013, .24), (.026, .32)):
            mix(signal, backbeat * step + delay, .12, lambda t, level=level: level * exp(-t / .022) * rng.uniform(-1., 1.))
    for note, pitch, length in (
        (0, 98., .10), (1, 73.42, .22), (3, 146.83, .12), (4, 110., .10),
        (5, 73.42, .22), (7, 87.31, .12), (8, 92.50, .10), (9, 98., .19),
        (11, 196., .10), (12, 123.47, .11), (13, 98., .24), (15, 146.83, .12),
        (16, 123.47, .11), (17, 130.81, .18), (19, 65.41, .27),
    ):
        mix(signal, note * step, length, lambda t, pitch=pitch: .34 * exp(-t / .085) * (
            sin(tau * pitch * t) + .42 * sin(tau * pitch * 2 * t) + .17 * sin(tau * pitch * 3 * t)
        ))
    dm7 = (293.66, 349.23, 440., 523.25)
    g7 = (293.66, 392., 493.88, 698.46)
    cmaj7 = (261.63, 329.63, 392., 493.88)
    for chop, chord in ((0, dm7), (3, dm7), (6, dm7), (8, dm7), (11, g7), (14, g7), (16, g7), (19, cmaj7)):
        for string, pitch in enumerate(chord):
            mix(signal, chop * step + .005 * string, .25, lambda t, pitch=pitch: .083 * exp(-t / .064) * (
                sin(tau * pitch * t) + .36 * sin(tau * pitch * 2.01 * t) + .15 * sin(tau * pitch * 3.98 * t)
            ))


def texture(signal: list[float], name: str, rng: random.Random) -> None:
    low = mid = 0.
    duration = ISLAND_DURATIONS[name]
    for frame in range(len(signal)):
        t = frame / SAMPLE_RATE
        noise = rng.uniform(-1., 1.)
        low += .019 * (noise - low)
        mid += .22 * (noise - mid)
        if name == "elektriz":
            hum = .19 * sin(tau * 100 * t) + .11 * sin(tau * 200 * t) + .06 * sin(tau * 350 * t)
            value = (.12 * mid + hum) * (.82 + .18 * sin(tau * 5.7 * t))
        elif name == "exploku1":
            snap = .86 * (noise - .5 * mid) * exp(-t / .022)
            blast = (1.74 * low + .81 * mid) * exp(-t / .126)
            echo = (.26 * mid + .68 * low) * exp(-abs(t - .165) / .055)
            value = tanh(2.3 * (snap + blast + echo))
        elif name == "exploku2":
            leading = (.27 * noise + .77 * mid) * exp(-t / .029)
            roll = 3.65 * low * (exp(-t / .26) + .43 * exp(-abs(t - .18) / .115)
                                 + .28 * exp(-abs(t - .39) / .17))
            value = tanh(2.1 * (leading + roll + .34 * (mid - low) * exp(-t / .45)))
        elif name == "klaerku":
            flush = .74 + .26 * sin(tau * 7.25 * t + 1.3 * sin(tau * 2.1 * t))
            impeller = .067 * sin(tau * 59 * t) + .035 * sin(tau * 118 * t)
            value = (flush * (.56 * mid + 1.17 * low) + impeller) * sin(pi * t / duration) ** .7
        elif name == "hole-in":
            lip = .40 * (noise - mid) * exp(-abs(t - .018) / .006)
            cup = (1.28 * mid + .85 * low) * exp(-abs(t - .056) / .023)
            roll = (.65 * mid + .62 * low) * exp(-abs(t - .119) / .044)
            value = lip + cup + roll
        elif name == "klonga8b":
            landing = (1.16 * mid + 2.17 * low) * exp(-t / .042)
            settle = (.31 * (noise - mid) + .80 * mid) * exp(-abs(t - .040) / .018)
            value = tanh(1.4 * (landing + settle))
        else:  # Paper passing the receipt slot after the coins drop.
            value = (.18 * (noise - mid) + .28 * mid) * exp(-abs(t - .168) / .048)
        signal[frame] = value


def island_sound(name: str, seed: int) -> bytes:
    duration = ISLAND_DURATIONS[name]
    signal = [0.] * round(duration * SAMPLE_RATE)
    rng = random.Random(seed)
    if name == "disco":
        disco(signal, rng)
    else:
        soft_resonance = name in ("hole-in", "klonga8b")
        if name not in IMPACTS or name == "payedit2" or soft_resonance:
            texture(signal, name, rng)
        ring_gain = .43 if soft_resonance else 1.
        for onset, pitches, decay, level in IMPACTS.get(name, ()):
            mix(signal, onset, 6 * decay, lambda t, level=level, decay=decay, pitches=pitches: level * exp(-t / decay) * (
                ring_gain * sum(sin(tau * pitch * t) / (i + 1) for i, pitch in enumerate(pitches))
                + .52 * rng.uniform(-1., 1.) * exp(-t / .007)
            ))
        if name == "elektriz":
            for onset, decay, level in (
                (.040, .011, .54), (.078, .028, .81), (.17, .018, 1.), (.205, .012, .48),
                (.36, .047, .86), (.386, .012, .87), (.51, .025, .53), (.64, .018, .47),
            ):
                mix(signal, onset, 5 * decay, lambda t, level=level, decay=decay, onset=onset: level * exp(-t / decay) * (
                    rng.uniform(-1., 1.) * (.65 + .35 * sin(tau * 100 * (onset + t)))
                ))
        elif name == "klaerku":
            for bubble in range(22):
                onset = .05 + bubble * .06 + rng.uniform(-.022, .018)
                pitch = rng.uniform(155., 510.)
                sweep = rng.uniform(950., 3450.)
                decay = rng.uniform(.010, .028)
                level = .23 + .12 * sin(pi * onset / duration)
                mix(signal, onset, 4 * decay, lambda t, level=level, decay=decay, pitch=pitch, sweep=sweep:
                    level * exp(-t / decay) * (
                        sin(tau * (pitch * t + sweep * t * t)) + .25 * rng.uniform(-1., 1.)
                    )
                )

    end = len(signal) - 1
    for frame, value in enumerate(signal):
        signal[frame] = value * min(1., frame / (.002 * SAMPLE_RATE), (end - frame) / (.036 * SAMPLE_RATE))
    return finish_effect(signal, LEVELS[name])
