"""Score and scene sound for the two resort films."""

from array import array
from dataclasses import dataclass, replace
from functools import lru_cache
from math import exp, expm1, pi, sin, sqrt, tau
from random import Random
from sys import byteorder

from film_timing import ENGLISH_SUNFLOW_SHOTS, duration
from music import PREVIEW_RATE, RATE, percussion, sample_voice


@dataclass(frozen=True)
class Phrase:
    start: float
    stop: float
    chords: tuple[str, ...]
    melody: tuple[str, ...]
    lead: int
    motion: int


FIRST_LIGHT = (
    Phrase(0, 4.25, ("38 57 62 66 69", "43 57 62 66 71"),
           ("69 . . 76 . . 74 .", ". 71 . . 69 . . ."), 11, 0),
    Phrase(4.25, 9, ("47 57 62 66 69", "40 55 62 66 71"),
           ("66 . 69 . 73 . 74 .", "78 . . 76 . 74 71 ."), 73, 1),
    Phrase(9, 13.25, ("43 54 59 62 69", "42 57 61 64 69"),
           ("71 . 74 . 76 . 81 .", "78 . . . 76 . 73 ."), 46, 2),
    Phrase(13.25, 17.5, ("47 57 62 66 73", "45 55 61 64 71"),
           ("74 . . 73 69 . . .", "71 . 76 . 74 . 73 ."), 73, 1),
    Phrase(17.5, 23, ("38 54 57 62 66", "38 54 59 62 69"),
           ("69 . 74 . 78 . . .", "76 . 74 . . . . ."), 11, 0),
)
ISLAND_APPROACH = (
    Phrase(0, 5.75, ("43 55 59 62 66", "40 55 59 62 67"),
           (". . 67 . 71 . 74 .", "76 . . 74 . 71 . ."), 73, 0),
    Phrase(5.75, 11, ("48 55 59 64 69", "45 55 60 64 72", "50 54 60 64 69"),
           ("67 . 72 . 76 74 . .", "72 . 69 67 . 64 . .", "66 . 69 . 72 . . ."), 46, 2),
    Phrase(11, 16.5, ("47 57 62 66 69", "40 55 59 62 67", "45 55 59 64 73"),
           ("66 . 69 . 71 . 74 .", "76 . 74 . 71 67 . .", "69 . 73 . 76 . 79 ."), 71, 2),
    Phrase(16.5, 24, ("50 54 57 62 69", "45 55 61 64 71", "47 57 62 66 73"),
           ("78 . . 76 74 . 69 .", "73 . 76 . 81 . . .", "83 . . 78 76 . 74 ."), 60, 3),
    Phrase(24, 28.5, ("43 54 59 62 69", "48 55 59 64 67"),
           ("71 . . 74 . . 76 .", "79 . . 76 . . 72 ."), 73, 0),
    Phrase(28.5, 33, ("45 55 60 64 71", "50 54 60 64 69"),
           ("69 . 72 . 76 . 79 .", "78 . . 74 . 69 . ."), 11, 1),
    Phrase(33, 41, ("43 55 59 62 66", "48 55 59 64 67", "43 54 57 59 67"),
           ("79 . 78 74 71 . 67 .", "72 . 76 . 79 . 81 .", "83 . 79 . . . . ."), 60, 1),
)


class Mix:
    def __init__(self, seconds: float) -> None:
        self.frames = round(seconds * PREVIEW_RATE)
        self.left = array("f", [0.]) * self.frames
        self.right = array("f", [0.]) * self.frames

    def add(self, wave: array, at: float, gain: float, pan: float) -> None:
        start = round(at * PREVIEW_RATE)
        left_gain, right_gain = gain * sqrt(1 - pan), gain * sqrt(pan)
        for index, sample in enumerate(wave[:self.frames - start], start):
            self.left[index] += sample * left_gain
            self.right[index] += sample * right_gain

    def note(self, program: int, pitch: int, at: float, gate: float, gain: float, pan: float) -> None:
        length = 240 * max(1, round(gate * PREVIEW_RATE / 240))
        wave = sample_voice(program, pitch, length, gain > .16)
        self.add(wave, at, gain, pan)
        if program in {11, 46, 60, 73} and at + .14 < self.frames / PREVIEW_RATE:
            self.add(wave, at + .14, gain * .11, 1 - pan)

    def pcm(self, seconds: float) -> bytes:
        # Interpolate at the public track rate after summing the voices and scene sounds.
        peak = max(max(map(abs, self.left)), max(map(abs, self.right)))
        volume = 24100 / max(.1, peak)
        output = array("h")
        frames = round(seconds * RATE)
        for index in range(frames):
            at = index * PREVIEW_RATE / RATE
            pos = int(at)
            following = min(pos + 1, self.frames - 1)
            q = at - pos
            fade = min(1, index / (RATE * .08), (frames - 1 - index) / (RATE * .42))
            gain = volume * fade
            output.extend((round(gain * (self.left[pos] + (self.left[following] - self.left[pos]) * q)),
                           round(gain * (self.right[pos] + (self.right[following] - self.right[pos]) * q))))
        if byteorder != "little":
            output.byteswap()
        return output.tobytes()


def play(mix: Mix, phrases: tuple[Phrase, ...]) -> None:
    for phrase_index, phrase in enumerate(phrases):
        bar = (phrase.stop - phrase.start) / len(phrase.chords)
        for index, (chord, melody) in enumerate(zip(phrase.chords, phrase.melody, strict=True)):
            root, *voices = map(int, chord.split())
            start = phrase.start + bar * index
            final = phrase_index == len(phrases) - 1 and index == len(phrase.chords) - 1
            mix.note(33, root, start, bar * .66, .18, .51)
            for voice_index, pitch in enumerate(voices):
                mix.note(49 if phrase.motion < 2 else 48, pitch, start + .017 * voice_index,
                         bar * (.84 if final else .91), .058 if phrase.motion < 2 else .075,
                         .24 + .17 * voice_index)
            notes = melody.split()
            for slot, note in enumerate(notes):
                if note == ".":
                    continue
                following = next((i for i in range(slot + 1, 8) if notes[i] != "."), 8)
                at = start + slot * bar / 8
                gate = (following - slot) * bar / 8 * (.75 if phrase.motion else .92)
                mix.note(phrase.lead, int(note), at, gate, .173 + .013 * (slot % 2 == 0), .43)
                if phrase.motion == 3:
                    mix.note(48, int(note) - 12, at + .044, gate, .102, .63)
            if final:
                mix.note(46, voices[-1] + 12, start + .21 * bar, .67 * bar, .09, .73)
                continue
            arpeggio = (2, 5) if phrase.motion == 0 else (1, 3, 4.5, 6, 7)
            for slot_index, slot_at in enumerate(arpeggio):
                pitch = voices[(slot_index + index) % 4]
                mix.note(46 if slot_index % 2 == 0 else 24, pitch + 12, start + slot_at * bar / 8,
                         bar * .25, .076 + .012 * (slot_index % 2), .75)
            if phrase.motion:
                mix.note(33, root + 7, start + .59 * bar, .31 * bar, .125, .48)
            if phrase.motion >= 2:
                for slot_at, pitch, gain in ((0, 41, .078), (2.5, 70, .063), (4, 64, .082),
                                             (5.5, 69, .053), (7, 62, .076)):
                    mix.add(percussion(pitch, False), start + slot_at * bar / 8, gain,
                            .54 + ((pitch % 5) - 2) * .1)


def english_sunflow(mix: Mix, length: float) -> None:
    shots = ENGLISH_SUNFLOW_SHOTS
    eclipse, corona, blue, title = (shots[key] for key in ("eclipse", "corona", "starlight", "solar_title"))
    cadence = (blue + title) / 2
    play(mix, (*FIRST_LIGHT[:2],
               Phrase(eclipse, corona, ("47 54 57 62 73", "45 55 59 62 66"),
                      ("69 . . 76 . . 74 .", ". 71 . . 78 . 76 ."), 4, 0),
               Phrase(corona, blue, ("38 54 57 64 71", "43 55 59 62 69", "45 55 61 64 71"),
                      ("78 . 76 . 74 . 69 .", "71 . 74 78 . 81 . .", "79 . 76 . 73 . 76 ."), 73, 2),
               replace(FIRST_LIGHT[2], start=blue, stop=cadence),
               replace(FIRST_LIGHT[3], start=cadence, stop=title),
               replace(FIRST_LIGHT[4], start=title, stop=length)))
    # Harp and celesta trace the advancing shadow.
    for offset, pitch, pan in ((.42, 78, .69), (1.08, 85, .72), (2.06, 81, .31),
                               (3.33, 83, .33), (4.50, 86, .73), (5.36, 88, .60)):
        mix.note(46, pitch, eclipse + offset, .66, .082, pan)
    for offset, pitch, pan in ((.56, 81, .71), (1.20, 83, .60), (2.33, 78, .69),
                               (3.26, 86, .64), (4.28, 83, .73), (5.14, 81, .68)):
        mix.note(12, pitch, corona + offset, .31, .095, pan)

    # Muffle the theme while the sun is in shadow.
    rate = PREVIEW_RATE
    first = round((eclipse - .07) * rate)
    last = round((corona + .21) * rate)
    low_left, low_right = mix.left[first], mix.right[first]
    for i in range(first, last):
        t = i / rate
        depth = min(1., (t - eclipse + .07) / .16, (corona + .21 - t) / .31)
        cutoff = 10500 - 9900 * depth
        response = -expm1(-tau * cutoff / rate)
        low_left += response * (mix.left[i] - low_left)
        low_right += response * (mix.right[i] - low_right)
        gain = 1 - .17 * depth
        mix.left[i] = gain * (low_left + .11 * depth * (low_right - low_left))
        mix.right[i] = gain * (low_right + .11 * depth * (low_left - low_right))

    foley(mix, (
        Cue(0., corona, "solar", .34, .46), Cue(3., 8., "solar", .14, .72),
        Cue(eclipse - .29, .67, "glint", .055, .36), Cue(corona - .22, 5.9, "solar", .33, .58),
        Cue(blue - 1.3, 1.85, "flare", .22, .56), Cue(blue + .12, 1.4, "glint", .092, .6),
        Cue(title, 1.4, "glint", .064, .42),
    ))


@dataclass(frozen=True)
class Cue:
    start: float
    length: float
    kind: str
    gain: float
    pan: float


SUN_SOUNDS = (
    Cue(0, 22.9, "surf", .24, .33), Cue(1.4, 1.1, "gull", .067, .74),
    Cue(3.9, 8.3, "wash", .18, .66), Cue(4.7, 1.84, "breaker", .28, .69),
    Cue(6.45, .52, "seabird", .082, .32), Cue(6.98, .46, "seabird", .076, .39),
    Cue(9.65, .59, "seabird", .064, .64), Cue(11., 6.5, "wash", .20, .56),
    Cue(13.62, 2.4, "breaker", .26, .52), Cue(17.45, 1.55, "glint", .051, .54),
)
TITLE_SOUNDS = (
    Cue(0, 6., "engine", .19, .56), Cue(4.97, 7.7, "prop", .18, .37),
    Cue(6.1, 11., "wash", .1, .69), Cue(10.3, 6.8, "engine", .24, .62),
    Cue(15.6, 9.4, "prop", .142, .42), Cue(18.62, .13, "click", .077, .55),
    Cue(18.74, .13, "click", .082, .51), Cue(19.1, 6.7, "surf", .12, .32),
    Cue(23.7, 5.25, "engine", .28, .65), Cue(27.9, 6.1, "prop", .165, .39),
    Cue(28., 13., "surf", .24, .64), Cue(29.9, 1.72, "breaker", .17, .33),
    Cue(33.2, 1.3, "glint", .05, .47), Cue(36.78, .66, "seabird", .073, .58),
    Cue(37.7, .57, "seabird", .056, .65), Cue(39., 1.45, "gull", .038, .76),
)


def foley(mix: Mix, cues: tuple[Cue, ...]) -> None:
    rng = Random(4904)
    rate = PREVIEW_RATE
    for cue in cues:
        start = round(cue.start * rate)
        frames = min(round(cue.length * rate), mix.frames - start)
        left_gain, right_gain = sqrt(1 - cue.pan), sqrt(cue.pan)
        low, mid, carrier, swell = 0., 0., 0., 0.
        for i in range(frames):
            t = i / rate
            q = i / frames
            env = min(1., q * 14, (1 - q) * 12)
            white = rng.uniform(-1, 1)
            low += .018 * (white - low)
            mid += .24 * (white - mid)
            if cue.kind == "surf":
                crests = .61 + .39 * sin(2.91 * t - .8 + .36 * sin(1.2*t)) ** 2
                sample = crests * (1.35 * low + .55 * mid + .10 * white)
            elif cue.kind == "wash":
                crests = .58 + .26 * sin(3.7 * t) + .16 * sin(6.7 * t + 1.2)
                sample = crests * (low + .67 * mid + .12 * white)
            elif cue.kind == "engine":
                pass_by = exp(-6 * (q - .74) ** 2)
                frequency = 85 - 39 * (1 + min(1, max(-1, (q - .74) * 14))) / 2
                carrier += tau * frequency / rate
                sample = pass_by * (.46 * sin(carrier) + .19 * sin(2.03 * carrier)
                                    + .13 * sin(3.08 * carrier) + .35 * mid + .34 * low)
                sample *= .85 + .15 * sin(tau * 10.4 * t)
            elif cue.kind == "gull":
                syllable = max(0., sin(pi * (2.2 * q % 1))) ** 3
                frequency = 860 + 440 * sin(pi * (2.2 * q % 1)) - 330 * q
                carrier += tau * frequency / rate
                sample = syllable * (.8 * sin(carrier) + .2 * sin(1.97 * carrier)) * (1 - .53 * q)
            elif cue.kind == "solar":
                swell += .005 * (low - swell)
                carrier += tau * (48.8 + 2.6 * sin(t * 1.25)) / rate
                sample = sin(pi * q) * (swell * 2 + .8 * low + .22 * sin(carrier)
                                        + .13 * sin(1.502 * carrier) + .07 * sin(3 * carrier))
            elif cue.kind == "flare":
                sample = (low + .6 * mid + .23 * white) * exp(-43 * (q - .725) ** 2)
            elif cue.kind == "prop":
                carrier += tau * (56 + 4 * sin(2 * t) + 1.5 * sin(5.41 * t)) / rate
                pulse = .76 + .24 * sin(.5 * carrier)
                sample = pulse * (.39 * sin(carrier) + .27 * sin(2 * carrier) +
                                  .11 * sin(4 * carrier) + .32 * mid + .33 * low)
            elif cue.kind == "click":
                sample = exp(-52 * t) * (.78 * white + .29 * sin(tau * 1270 * t))
                env = min(1., t * 850)
            elif cue.kind == "breaker":
                # The advancing crest gives way to a finer, longer foam tail.
                swell += .003 * (low - swell)
                crest = (q / .17) ** 2 * exp(2 - 2 * q / .17)
                foam = min(1., q * 6) * (1 - q) ** 1.45
                sample = crest * (1.46 * swell + 1.15 * low + .54 * mid)
                sample += foam * (.53 * mid + .27 * (white - mid))
                env = min(1., q * 18, (1 - q) * 10)
            elif cue.kind == "seabird":
                # Falling nasal call with a small rasp and staggered harmonics.
                frequency = 1390 + 570 * sin(pi * q ** .62) - 605 * q
                carrier += tau * frequency / rate
                rasp = .82 + .11 * sin(tau * 43 * t) + .07 * sin(tau * 72 * t)
                sample = sin(pi * q) ** .69 * rasp * (.69 * sin(carrier) + .34 * sin(2 * carrier)
                                                       + .19 * sin(3 * carrier) + .08 * sin(4.02 * carrier))
            elif cue.kind == "glint":
                sample = exp(-3.95 * t) * (sin(tau * 1174.66 * t) + .43 * sin(tau * 2348.7 * t)
                                          + .21 * sin(tau * 3544.9 * t))
                env = min(1., t / .006) * (1 - q)
            else:
                raise ValueError(cue.kind)
            value = cue.gain * env * sample
            target = start + i
            mix.left[target] += value * left_gain
            mix.right[target] += value * right_gain


@lru_cache(maxsize=4)
def intro_audio(name: str, *, english: bool = False) -> bytes:
    """Return a complete stereo signed 16-bit little-endian cue at music.RATE."""
    length = duration(name, english=english)
    mix = Mix(length)
    if name == "sunflow" and english:
        english_sunflow(mix, length)
    elif name == "sunflow":
        play(mix, FIRST_LIGHT)
        foley(mix, SUN_SOUNDS)
    elif name == "titel":
        play(mix, ISLAND_APPROACH)
        foley(mix, TITLE_SOUNDS)
    else:
        raise ValueError(f"No intro score for {name}")
    return mix.pcm(length)
