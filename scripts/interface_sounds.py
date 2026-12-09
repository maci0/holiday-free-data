"""Short mechanical cues and the news chime, rendered at 48 kHz."""

import math
import random
from array import array
from sys import byteorder

SAMPLE_RATE = 48_000

# Duration followed by strikes (onset, fundamental, decay, impact, level).
CUES = {
    "butthi8b": (.082, ((0., 1710., .012, .35, .72),)),
    "buttmi8b": (.092, ((0., 1200., .016, .30, .66),)),
    "buttlo8b": (.088, ((0., 745., .015, .44, .62),)),
    "chikli8b": (.125, ((0., 980., .013, .48, .55), (.042, 1440., .015, .32, .42))),
    "clicla8b": (.155, ((0., 1260., .016, .50, .58), (.051, 665., .023, .53, .57))),
    "auf8b": (.175, ((0., 460., .023, .43, .47), (.060, 805., .026, .21, .60))),
    "zu8b": (.175, ((0., 810., .020, .42, .52), (.055, 395., .025, .49, .64))),
    "aukha8b": (.22, ((0., 245., .034, .58, .75), (.039, 164., .040, .33, .21))),
    "newskurz": (.47, ((0., 740., .085, .04, .46), (.128, 988., .095, .03, .48),
                       (.243, 1319., .072, .02, .47))),
}


def render_cue(name: str, seed: int) -> bytes:
    duration, strikes = CUES[name]
    rng = random.Random(seed)
    samples = array("h")
    hiss = 0.
    length = round(duration * SAMPLE_RATE)
    fade_frames = round(.015 * SAMPLE_RATE)
    for frame in range(length):
        t = frame / SAMPLE_RATE
        noise = rng.uniform(-1., 1.)
        hiss += .44 * (noise - hiss)
        value = 0.
        for onset, frequency, decay, impact, level in strikes:
            age = t - onset
            if age < 0:
                continue
            phase = math.tau * frequency * age
            tone = math.sin(phase) + .24 * math.sin(phase * 2.63) * math.exp(-age / .018)
            transient = (noise - .64 * hiss) * math.exp(-age / .004)
            value += level * min(1., age / .0015) * (
                (1. - impact) * tone * math.exp(-age / decay) + impact * transient
            )
        fade = min(1., (length - 1 - frame) / fade_frames)
        samples.append(round(value * fade * 25_000))
    if byteorder == "big":
        samples.byteswap()
    return samples.tobytes()
