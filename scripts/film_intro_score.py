"""Score and scene sound for the two resort films."""

from array import array
from dataclasses import dataclass
from functools import lru_cache
from math import exp, pi, sin, sqrt, tau
from random import Random
from sys import byteorder

from film_timing import duration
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
    def __init__(self, seconds: int) -> None:
        self.frames = seconds * PREVIEW_RATE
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

    def pcm(self, seconds: int) -> bytes:
        # Interpolate at the public track rate after summing the voices and scene sounds.
        peak = max(max(map(abs, self.left)), max(map(abs, self.right)))
        volume = 24100 / max(.1, peak)
        output = array("h")
        for index in range(seconds * RATE):
            at = index * PREVIEW_RATE / RATE
            pos = int(at)
            following = min(pos + 1, self.frames - 1)
            q = at - pos
            fade = min(1, index / (RATE * .08), (seconds * RATE - 1 - index) / (RATE * .42))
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


@dataclass(frozen=True)
class Cue:
    start: float
    length: float
    kind: str
    gain: float
    pan: float


SUN_SOUNDS = (
    Cue(0, 9, "surf", .23, .37), Cue(1.8, 1.1, "gull", .071, .74),
    Cue(4.2, 4.8, "wash", .25, .65), Cue(7.2, 1.25, "gull", .05, .41),
    Cue(9, 4.25, "wash", .12, .3), Cue(11.04, .6, "glass", .075, .52),
    Cue(13.25, 4.25, "wash", .24, .46), Cue(14.2, 2.5, "horn", .079, .54),
    Cue(17.5, 5.5, "surf", .24, .53), Cue(19.75, 1.25, "gull", .043, .74),
)
TITLE_SOUNDS = (
    Cue(0, 5.75, "surf", .22, .42), Cue(2.8, 1.2, "gull", .059, .74),
    Cue(5.75, 5.25, "wash", .23, .67), Cue(7.4, 2.4, "horn", .098, .62),
    Cue(10.9, 5.8, "wash", .15, .42), Cue(13.6, 3.1, "engine", .095, .71),
    Cue(16.5, 7.5, "engine", .32, .56), Cue(18.1, 5.8, "surf", .14, .38),
    Cue(24, 4.3, "engine", .085, .41), Cue(24, 4.5, "surf", .25, .54),
    Cue(28.5, 4.5, "wash", .16, .33), Cue(30.66, .6, "glass", .07, .54),
    Cue(33, 8, "surf", .18, .64), Cue(34, 6.6, "engine", .115, .52),
    Cue(37.1, 1.1, "gull", .06, .69),
)


def foley(mix: Mix, cues: tuple[Cue, ...]) -> None:
    rng = Random(4904)
    rate = PREVIEW_RATE
    for cue in cues:
        start = round(cue.start * rate)
        frames = min(round(cue.length * rate), mix.frames - start)
        left_gain, right_gain = sqrt(1 - cue.pan), sqrt(cue.pan)
        low, mid, carrier = 0., 0., 0.
        for i in range(frames):
            t = i / rate
            q = i / frames
            env = min(1., q * 14, (1 - q) * 12)
            if cue.kind in {"surf", "wash", "engine"}:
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
            elif cue.kind == "glass":
                sample = exp(-9.6*t) * (sin(tau * 2093*t) + .41 * sin(tau * 3681*t))
                env = min(1, t / .003)
            else:
                phase = tau * (105 * t - 1.7 * t * t)
                sample = (.69 * sin(phase) + .22 * sin(phase * 2) + .1 * sin(phase * 3)) * (1 - .73*q)
            value = cue.gain * env * sample
            target = start + i
            mix.left[target] += value * left_gain
            mix.right[target] += value * right_gain


@lru_cache(maxsize=2)
def intro_audio(name: str) -> bytes:
    """Return a complete stereo signed 16-bit little-endian cue at music.RATE."""
    length = duration(name)
    mix = Mix(length)
    if name == "sunflow":
        play(mix, FIRST_LIGHT)
        foley(mix, SUN_SOUNDS)
    elif name == "titel":
        play(mix, ISLAND_APPROACH)
        foley(mix, TITLE_SOUNDS)
    else:
        raise ValueError(f"No intro score for {name}")
    return mix.pcm(length)
