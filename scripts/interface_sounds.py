"""Mechanical cues, bicycle bell and news ident at 48 kHz."""

import math
import random
from array import array
from sys import byteorder

SAMPLE_RATE = 48_000


def finish_effect(signal: list[float], rms_db: float, peak_db: float = -7.) -> bytes:
    """Apply a single gain for the requested RMS and peak in dBFS, then encode PCM."""
    peak = max(map(abs, signal), default=0.)
    if not peak:
        return bytes(2 * len(signal))
    rms = math.sqrt(math.fsum(value * value for value in signal) / len(signal))
    ceiling = int(32767 * 10 ** (min(0., peak_db) / 20))
    gain = min(32767 * 10 ** (rms_db / 20) / rms, ceiling / peak)
    samples = array("h", (round(value * gain) for value in signal))
    if byteorder == "big":
        samples.byteswap()
    return samples.tobytes()


# Duration followed by strikes (onset, pitch, decay, contact noise, level).
CUES = {
    "butthi8b": (.082, ((0., 690., .012, .40, .83), (.018, 800., .007, .21, .31))),
    "buttmi8b": (.092, ((0., 495., .014, .36, .83), (.021, 530., .009, .24, .34))),
    "buttlo8b": (.088, ((0., 315., .016, .24, .88), (.025, 238., .011, .18, .39))),
    "chikli8b": (.65, ((0., 1110., .004, .66, .33), (.009, 1240., .003, .53, .22),
                      (.018, 1430., .005, .42, .19), (.032, 1987., .157, .16, .76))),
    "clicla8b": (.155, ((0., 586., .012, .48, .72), (.048, 354., .017, .37, .87))),
    "auf8b": (.175, ((0., 352., .012, .43, .53), (.053, 616., .017, .25, .77))),
    "zu8b": (.175, ((0., 645., .014, .27, .49), (.049, 258., .021, .39, .90),
                    (.063, 406., .009, .16, .17))),
    "aukha8b": (.22, ()),
    "newskurz": (.47, ((0., 587.33, .074, 0., .69), (.099, 739.99, .085, 0., .75),
                      (.207, 880., .088, 0., .79), (.207, 293.66, .091, 0., .27))),
}

# Mode frequency ratio, amplitude and decay ratio.
SWITCH = ((1., .64, 1.), (1.68, .30, .61), (2.87, .28, .28), (4.38, .16, .19))
BELL = ((1., .70, 1.), (1.32, .34, .79), (1.97, .18, .52), (2.61, .10, .29))
MALLET = ((1., .86, 1.), (2., .18, .56), (3.71, .09, .21))


def _gavel(length: int, rng: random.Random) -> bytes:
    lead_in = round(.002 * SAMPLE_RATE)
    dry = [0.] * lead_in
    bass = hollow = grain = crack = 0.
    for frame in range(length - lead_in):
        noise = rng.uniform(-1., 1.)
        bass += .024 * (noise - bass)
        hollow += .072 * (noise - hollow)
        grain += .23 * (noise - grain)
        crack += .56 * (noise - crack)
        t = frame / SAMPLE_RATE
        value = 0.
        for age, decay, level in ((t, .027, 1.), (t - .026, .007, .29)):
            if age < 0:
                continue
            pressure = age / .0015
            thud = pressure * (1 - .5 * pressure) * math.exp(-pressure)
            block = 2.9 * (hollow - bass) * math.exp(-age / decay) + .50 * thud
            contact = 1.3 * (crack - grain) * math.exp(-age / .0018)
            contact += 1.55 * (grain - hollow) * math.exp(-age / .005)
            value += level * min(1., age / .0003) * (block + contact)
        dry.append(value / (1 + 2.5 * abs(value)))

    # Uneven delays spread out the reflections from the hard block.
    reflections = ((648, .22), (1_112, -.13), (1_691, .10), (2_153, -.07), (2_809, .05))
    signal = []
    room = 0.
    for frame, sample in enumerate(dry):
        reflected = sum(level * dry[frame - delay] for delay, level in reflections if frame >= delay)
        room += .10 * (reflected - room)
        fade = min(1., (length - 1 - frame) / (.020 * SAMPLE_RATE))
        signal.append((sample + room) * fade)
    return finish_effect(signal, -24., -9.)


def render_cue(name: str, seed: int) -> bytes:
    duration, strikes = CUES[name]
    rng = random.Random(seed)
    length = round(duration * SAMPLE_RATE)
    if name == "aukha8b":
        return _gavel(length, rng)

    modes, attack, rms_db, peak_db = SWITCH, .0008, -25., -10.
    if name == "newskurz":
        modes, attack, rms_db, peak_db = MALLET, .010, -22., -9.
    elif name == "chikli8b":
        modes, attack, rms_db, peak_db = BELL, .001, -25., -10.
    signal = []
    low = high = 0.
    has_slide = name in {"auf8b", "zu8b"}
    for frame in range(length):
        t = frame / SAMPLE_RATE
        noise = rng.uniform(-1., 1.)
        low += .065 * (noise - low)
        high += .52 * (noise - high)
        contact = high - low
        value = 0.
        if has_slide and .003 < t < .053:
            value = .38 * contact * math.sin(math.pi * (t - .003) / .05) ** 2
        for onset, pitch, decay, impact, level in strikes:
            age = t - onset
            if age < 0:
                continue
            phase = math.tau * pitch * age
            body = sum(
                weight * math.sin(phase * ratio) * math.exp(-age / (decay * tail))
                for ratio, weight, tail in modes
            )
            rise = min(1., age / attack)
            transient = impact * contact * math.exp(-age / .0032)
            value += level * rise * rise * (3 - 2 * rise) * (body + transient)
        fade = min(1., (length - 1 - frame) / (.020 * SAMPLE_RATE))
        signal.append(value * fade)
    return finish_effect(signal, rms_db, peak_db)
