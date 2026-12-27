"""Score of the two resort films. Its glints and the eclipse drone belong to the music."""

from array import array
from dataclasses import dataclass, replace
from functools import lru_cache
from math import expm1, pi, sin, sqrt, tau
from sys import byteorder

from film_samples import note, take
from film_timing import ENGLISH_SUNFLOW_SHOTS, duration
from music import PREVIEW_RATE, RATE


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


# MIDI program to sampled voice and performance trim.
ORCHESTRA = {
    4: ("player", 1.32), 11: ("marimba", 1.18), 12: ("marimba", 1.1),
    24: ("ksharp", 1.14), 33: ("pizzt", 1.24), 46: ("ksharp", 1.25),
    48: ("vlnens", .52), 49: ("vlnens", .42), 60: ("mohorn", .94),
    71: ("dcclar", 1.), 73: ("ldflute", .94),
}
PERCUSSION = {41: "conga", 70: "shake", 64: "tap", 69: "rattle", 62: "clave"}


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
        voice, trim = ORCHESTRA[program]
        wave = note(voice, pitch, round(gate, 2))
        gain *= trim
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
                    mix.add(take(PERCUSSION[pitch]), start + slot_at * bar / 8, gain * .46,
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
        Cue(blue + .12, 1.4, "glint", .092, .6),
        Cue(title, 1.4, "glint", .064, .42),
    ))


@dataclass(frozen=True)
class Cue:
    start: float
    length: float
    kind: str
    gain: float
    pan: float


def foley(mix: Mix, cues: tuple[Cue, ...]) -> None:
    for cue in cues:
        if cue.kind == "solar":
            # Keep the eclipse drone in tune with the opening D chord.
            phase = 0.
            wave = array("f")
            size = round(cue.length * PREVIEW_RATE)
            for i in range(size):
                phase += tau * (73.42 + .64 * sin(i / PREVIEW_RATE)) / PREVIEW_RATE
                wave.append(sin(pi * i / size) * (.051 * sin(phase) + .029 * sin(1.5 * phase)))
            mix.add(wave, cue.start, cue.gain, cue.pan)
            continue
        if cue.kind == "glint":
            clip = take("tree", cue.length, offset=.12, release=.43)
            gain = .78
        else:
            raise ValueError(cue.kind)
        mix.add(clip, cue.start, cue.gain * gain, cue.pan)


@lru_cache(maxsize=4)
def intro_audio(name: str, *, english: bool = False) -> bytes:
    """Return a complete stereo signed 16-bit little-endian cue at music.RATE."""
    length = duration(name, english=english)
    mix = Mix(length)
    if name == "sunflow" and english:
        english_sunflow(mix, length)
    elif name == "sunflow":
        play(mix, FIRST_LIGHT)
        foley(mix, (Cue(17.45, 1.55, "glint", .051, .54),))
    elif name == "titel":
        play(mix, ISLAND_APPROACH)
        foley(mix, (Cue(33.2, 1.3, "glint", .05, .47),))
    else:
        raise ValueError(f"No intro score for {name}")
    return mix.pcm(length)
