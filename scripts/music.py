"""Original arrangements shared by the native MIDI and browser audio."""
from array import array
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
import math
import random
import struct

TICKS = 192
RATE = 44100


@dataclass(frozen=True)
class Theme:
    title: str
    key: int
    chords: tuple[str, ...]
    melody: tuple[str, ...]


@dataclass(frozen=True)
class Score(Theme):
    bpm: int
    program: int
    bass: tuple[int, ...]
    comp: tuple[int, ...]
    drums: tuple[tuple[int, int], ...]


SUNRISE = Score("First Light", 62,
    ("0 4 7 14", "5 9 12 16", "7 11 14 17", "0 4 7 9 14"),
    (". . 7 . 14 . . .", "16 . . . 12 . 9 .", "11 . 14 . . 7 9 11", "12 . . . . . . ."),
    160, 10, (0,), (0,), ())

THEMES = {
    "anotrian": Theme("Morning Ferry", 62,
        ("0 4 7 11", "7 11 14 17", "9 12 16 19", "5 9 12 16", "2 5 9 12", "7 11 14 17", "0 4 7 11", "0 4 7 11"),
        ("4 . 7 9 11 . 9 7", "2 . 5 . 7 9 7 .", "4 . 0 2 4 . 7 9", "9 . 12 . 11 9 7 .",
         "5 . 9 12 14 . 12 9", "11 . 7 5 2 . 5 7", "4 . 7 9 11 . 7 4", "2 . 0 . . . . .")),
    "cuban": Theme("Market Steps", 60,
        ("0 4 7 9", "9 12 16 19", "2 5 9 12", "7 11 14 17", "0 4 7 9", "5 9 12 16", "7 11 14 17", "0 4 7 9"),
        (". 7 9 . 12 9 . 7", ". 4 7 9 . 12 9 .", "5 . 9 . 12 14 . 12", ". 11 . 7 . 5 2 .",
         ". 7 9 . 12 16 14 .", "12 . 9 5 . 7 9 .", ". 11 14 . 17 14 . 11", "12 . . 7 . 4 . 0")),
    "dub": Theme("After the Last Boat", 57,
        ("0 3 7 10", "0 3 7 10", "5 8 12 15", "7 10 14 17", "0 3 7 10", "8 12 15 19", "7 10 14 17", "0 3 7 10"),
        ("7 . . 10 . . 7 .", ". . 3 . 0 . . .", "5 . . 8 12 . . .", "10 . . . 7 . . 5",
         "3 . 7 . 10 . . .", "12 . . 15 . 12 . 8", "10 . 7 . 5 . 2 .", "0 . . . . . . .")),
    "endeloop": Theme("Lamps Along the Pier", 65,
        ("0 4 7 11", "4 7 11 14", "9 12 16 19", "5 9 12 16", "2 5 9 12", "7 11 14 17", "0 4 7 11", "0 4 7 11"),
        ("7 . . 9 12 . . 11", "9 . 7 . 4 . . .", "4 . . 7 9 . . 12", "9 . . 7 5 . . .",
         "5 . 7 . 9 . 14 .", "12 . . 11 7 . . 2", "4 . . 7 12 . . 7", "4 . 2 . 0 . . .")),
    "floatin'": Theme("Glasswater", 55,
        ("0 4 7 11", "5 9 12 16", "9 12 16 19", "2 5 9 12", "4 7 11 14", "5 9 12 16", "7 11 14 17", "0 4 7 11"),
        (". 7 . . 11 . 14 .", "16 . . 12 . 9 . .", ". 9 . 12 16 . . 12", "14 . . 9 . 5 . .",
         ". 7 . 11 14 . . 16", "12 . . 9 . 7 . 5", ". 7 . 11 . 14 . 17", "16 . . 11 . 7 . .")),
    "gewonn": Theme("Flags Above the Harbor", 60,
        ("0 4 7 12", "5 9 12 17", "7 11 14 17", "0 4 7 12"),
        ("0 4 7 . 12 . 7 .", "9 12 17 . 16 . 12 .", "11 14 17 19 17 . 14 .", "16 . 19 . 24 . . .")),
    "holiday": Theme("Cast Off", 67,
        ("0 4 7 9", "5 9 12 16", "2 5 9 12", "7 11 14 17", "0 4 7 9", "9 12 16 19", "5 9 12 16", "7 11 14 17"),
        ("4 . 7 9 12 . 9 7", "5 . 9 12 16 . 12 9", "2 . 5 9 14 . 12 9", "11 . 7 5 2 . 5 7",
         "7 . 9 12 16 . 14 12", "9 . 12 16 19 . 16 12", "17 . 16 12 9 . 12 9", "11 . 7 5 2 . . .")),
    "pleite": Theme("Empty Quay", 57,
        ("0 3 7 10", "8 12 15 19", "5 8 12 15", "0 3 7 10"),
        ("15 . . 12 10 . 7 .", "12 . . 8 7 . 3 .", "8 . . 5 3 . 2 .", "3 . 2 . 0 . . .")),
    "samba": Theme("Saturday on the Strand", 65,
        ("0 4 7 9", "2 5 9 12", "7 11 14 17", "0 4 7 9", "5 9 12 16", "6 9 12 15", "7 11 14 17", "0 4 7 9"),
        (". 4 7 9 . 12 9 7", ". 5 9 14 . 12 . 9", "11 . 14 17 . 14 11 .", "12 . 7 9 4 . 7 9",
         ". 9 12 16 . 17 16 .", "15 . 12 9 . 6 9 12", "11 . 14 17 . 19 17 14", "12 . 9 7 . 4 2 0")),
    "ukanchi": Theme("On the Headland", 62,
        ("0 3 7 10", "8 12 15 19", "3 7 10 14", "10 14 17 21", "0 3 7 10", "5 8 12 15", "7 10 14 17", "0 3 7 10"),
        ("7 . 10 12 . 15 12 .", "12 . . 15 19 . 15 .", "10 . 7 3 . 7 10 .", "12 . . 14 17 . 14 .",
         "15 . 12 10 . 7 10 .", "8 . . 12 15 . 12 .", "14 . 10 7 . 5 2 .", "0 . . 7 3 . 0 .")),
}

TITLE_THEME = THEMES["holiday"]
TITLE_SCORE = Score(TITLE_THEME.title, TITLE_THEME.key, TITLE_THEME.chords, TITLE_THEME.melody, 112, 13,
                    (0, 3, 5), (1, 3, 6), ((0, 36), (2, 37), (3, 42), (4, 36), (6, 37), (7, 42)))

# Start and length in MIDI ticks, channel, pitch and velocity.
Note = tuple[int, int, int, int, int]


def arrange_intro(score: Score) -> tuple[list[Note], int]:
    notes: list[Note] = []
    repeats = 1 if len(score.chords) == 4 else 3
    for repeat in range(repeats):
        for bar, (chord, melody) in enumerate(zip(score.chords, score.melody, strict=True)):
            start = (repeat * len(score.chords) + bar) * TICKS * 4
            tones = [int(tone) for tone in chord.split()]
            lead = melody.split()
            assert len(lead) == 8
            for step, pitch in enumerate(lead):
                if pitch == ".":
                    continue
                pause = next((i - step for i in range(step + 1, 8) if lead[i] != "."), 8 - step)
                notes.append((start + step*96, pause*96 - 9, 0, score.key + int(pitch), 86 if step % 2 == 0 else 76))
                if repeat == 1 and step % 2 == 0:
                    notes.append((start + step*96, pause*96 - 9, 3, score.key + int(pitch)-12, 45))
            for index, step in enumerate(score.bass):
                notes.append((start + step*96, 88 if len(score.bass) > 1 else 470, 1,
                              score.key - 24 + tones[0] + (7 if index % 2 else 0), 72))
            for step in score.comp:
                for tone in tones[1:]:
                    notes.append((start + step*96, 69 if len(score.comp) > 2 else 166, 2,
                                  score.key - 12 + tone, 52))
            for step, pitch in score.drums:
                notes.append((start + step*96, 66, 9, pitch, 61 if pitch == 36 else 49))
    return notes, repeats * len(score.chords) * TICKS * 4


def vlq(value: int) -> bytes:
    octets = [value & 127]
    while value >= 128:
        value >>= 7
        octets.insert(0, 128 | (value & 127))
    return bytes(octets)


def midi(score: Score | Arrangement, notes: list[Note], end: int) -> bytes:
    tempo = round(60_000_000 / score.bpm)
    events = [(0, b"\xff\x51\x03" + tempo.to_bytes(3, "big"))]
    instruments = score.instruments if isinstance(score, Arrangement) else (score.program, 33, 24, 11)
    for channel, instrument in enumerate(instruments):
        events.append((0, bytes((192 + channel, instrument))))
        if isinstance(score, Arrangement):
            events.extend((0, bytes((176 + channel, control, value))) for control, value in
                          ((7, VOLUME[channel]), (10, PAN[channel]), (91, 26)))
    if isinstance(score, Arrangement):
        events.append((0, b"\xff\x58\x04\x04\x02\x18\x08"))
        title = score.title.encode("ascii")
        events.append((0, b"\xff\x03" + vlq(len(title)) + title))
        events.append((0, bytes((185, 7, 91))))

    for at, length, channel, pitch, velocity in notes:
        events.extend(((at, bytes((144+channel, pitch, velocity))), (at+length, bytes((128+channel, pitch, 0)))))
    track = bytearray()
    previous = 0
    for at, message in sorted(events, key=lambda pair: (pair[0], pair[1][0] >= 144 and pair[1][0] < 160)):
        track.extend(vlq(at - previous) + message)
        previous = at
    assert end >= previous
    track.extend(vlq(end - previous) + b"\xff\x2f\x00")
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS) + b"MTrk" + len(track).to_bytes(4, "big") + track


@lru_cache(maxsize=384)
def voice(program: int, pitch: int, length: int) -> array:
    wave = array("f")
    seconds = length / RATE
    tail = .07
    rng = random.Random(pitch)
    for i in range(length + round(tail * RATE)):
        time = i / RATE
        env = max(0., min(1., time / .009, (seconds + tail - time) / tail))
        if program == 128:
            noise = rng.uniform(-1, 1)
            decay = math.exp(-time * (22 if pitch in (36, 41) else 38))
            phase = math.tau * (59*time + 2.3*(1-math.exp(-19*time)))
            wave.append(env * decay * (.87*math.sin(phase) + .13*noise if pitch in (36,41) else noise))
        else:
            phase = math.tau * 440 * 2**((pitch-69)/12) * time
            if program == 10:
                # Bell overtones decay before the fundamental.
                env *= math.exp(-1.9 * time)
                color = (.76 * math.sin(phase) + .17 * math.exp(-4 * time) * math.sin(2.76 * phase)
                         + .07 * math.exp(-9 * time) * math.sin(5.4 * phase))
            elif program == 56:
                env *= .48 + .52 * min(1., time / .06)
                color = .68*math.sin(phase) + .18*math.sin(2*phase) + .09*math.sin(3*phase) + .05*math.sin(5*phase)
            elif program == 71:
                color = .82*math.sin(phase) + .15*math.sin(3*phase) + .03*math.sin(5*phase)
            elif program == 73:
                color = .92*math.sin(phase + .03*math.sin(32*time)) + .08*math.sin(2*phase)
            elif program == 16:
                color = .72*math.sin(phase) + .20*math.sin(2*phase) + .08*math.sin(3*phase)
            else:
                env *= math.exp(-time * (5 if program in (24,25,33) else 3))
                color = .72*math.sin(phase) + .20*math.sin(2*phase) + .08*math.sin(4*phase + .4)
            wave.append(env * color)
    return wave


def render(score: Score, notes: list[Note], end: int) -> bytes:
    samples_per_tick = RATE * 60 / (score.bpm * TICKS)
    frames = round(end * samples_per_tick)
    left, right = array("f", [0.]) * frames, array("f", [0.]) * frames
    for tick, length, channel, pitch, velocity in notes:
        start = round(tick * samples_per_tick)
        if start >= frames:
            continue
        program = {0: score.program, 1: 33, 2: 24, 3: 11, 9: 128}[channel]
        gain, pan = {0: (.41,.44), 1: (.34,.50), 2: (.22,.69), 3: (.16,.24), 9: (.24,.54)}[channel]
        gain *= velocity / 100
        for offset, sample in enumerate(voice(program, pitch, round(length * samples_per_tick))):
            index = start + offset
            if index >= frames:
                break
            left[index] += sample * gain * (1-pan)
            right[index] += sample * gain * pan
    peak = max(max(map(abs,left)), max(map(abs,right)))
    pcm = array("h")
    for index, (l,r) in enumerate(zip(left,right,strict=True)):
        fade = min(1, index / 440, (frames - 1 - index) / 2200)
        factor = 26000 * fade / peak
        pcm.extend((round(l*factor),round(r*factor)))
    return pcm.tobytes()


# Progressions use semitones above the tonic. Melody slots are eighth notes.
# A dot sustains the preceding note, and a dash leaves a rest.
CHORD_QUALITIES = {
    "M": (0, 4, 7, 11), "m": (0, 3, 7, 10), "D": (0, 4, 7, 10),
    "6": (0, 4, 7, 9), "o": (0, 3, 6, 9), "h": (0, 3, 6, 10),
    "s": (0, 5, 7, 10),
}
BAR = TICKS * 4
PREVIEW_RATE = 24000


@dataclass(frozen=True)
class Verse:
    chords: tuple[tuple[int, ...], ...]
    melody: tuple[str, ...]


def verse(chords: str, melody: str) -> Verse:
    voicings = tuple(tuple(int(symbol[:-1]) + tone for tone in CHORD_QUALITIES[symbol[-1]])
                     for symbol in chords.split())
    return Verse(voicings, tuple(bar.strip() for bar in melody.split("|")))


@dataclass(frozen=True)
class Arrangement:
    theme: Theme
    bpm: int
    instruments: tuple[int, ...]
    bridge: Verse
    middle: Verse
    form: str
    groove: str
    reference_seconds: float

    @property
    def title(self) -> str:
        return self.theme.title


# Uppercase gives the lead to the primary instrument, lowercase to the reply.
# I and O are four-bar introductions and endings. X is a rhythm-section passage.
SCORES = {
    "anotrian": Arrangement(THEMES["anotrian"], 102, (12, 33, 4, 66, 24, 11),
        verse("4m 9m 2m 7D 5M 2m 7s 7D",
              "7 . - 7 11 . 14 . | 12 . 9 . - - 4 . | 5 9 . 12 . 14 . - | 17 . . 16 14 . 11 - | "
              "16 . 14 . 12 . 9 . | 7 . 5 - 9 12 . - | 14 . . - 12 . 9 . | 11 . 7 5 2 . - -"),
        verse("9m 4m 5M 0M 2m 9m 5M 7D",
              "16 . . 19 . 16 14 . | 11 . 7 . - 11 14 . | 12 . . 16 17 . 16 . | 14 . 11 . 7 . - - | "
              "9 . . 12 14 . 12 . | 16 . 12 9 . . 7 . | 9 . 7 . 5 . - 9 | 11 . . 5 . 2 . -"),
        "I A B a X C b A c X B a C A O", "ferry", 263.20),
    "cuban": Arrangement(THEMES["cuban"], 132, (24, 32, 0, 56, 65, 12),
        verse("5M 6o 0M 9D 2m 5m 0M 7D",
              "- 12 16 . 17 - 16 12 | 15 . 12 9 - 6 . - | - 7 11 12 . 16 14 . | 13 9 . - 7 4 . - | "
              "- 5 9 12 . 14 - 17 | 15 . 12 - 8 7 . - | 4 . 7 . 12 11 9 7 | - 5 7 . 11 - 14 17"),
        verse("9m 4D 9m 0D 5M 2D 7s 7D",
              "12 . . 16 . 19 16 . | 20 . 16 . 14 - 11 . | 12 . - 9 12 16 . 19 | 22 . 19 16 - 12 . - | "
              "16 . 17 16 12 . 9 - | 14 . - 18 16 12 . 9 | 12 14 . 17 . 19 17 . | 11 . 7 . 5 2 . -"),
        "I A a B X b A C c X a B A C X b C A a B c b A B O", "clave", 350.07),
    "dub": Arrangement(THEMES["dub"], 79, (16, 38, 27, 57, 4, 73),
        verse("5m 5m 0m 0m 8M 10D 7s 7D",
              "12 . . - 8 . - 5 | - - . 8 . 12 . - | 10 . - - 7 . . - | - . 3 . 7 . - - | "
              "15 . . 19 . 15 . - | 14 . . . 12 . 10 . | 12 . . - 7 . . - | 11 . 7 - - - . ."),
        verse("0m 3M 10M 0m 5m 8M 7s 7D",
              "- - 19 . . 15 . - | 14 . . . 10 . - - | 17 . . 14 . 12 . . | 10 . . 7 . - . . | "
              "- - 8 . 12 . . 15 | 19 . . - 15 . . - | 17 . . . 12 . . - | 11 . . . 7 . 2 ."),
        "A b A X C a B X c A b X C O",
        "dub", 327.0),
    "endeloop": Arrangement(THEMES["endeloop"], 84, (11, 32, 24, 73, 48, 46),
        verse("9m 4m 5M 0M 2m 5M 7s 7D",
              "16 . . 19 . 16 . . | 14 . . 11 . . 7 . | 9 . . 12 . 16 . 17 | 14 . . 11 . 7 . . | "
              "12 . . 9 . . 5 . | 7 . . 9 . 12 . . | 12 . 14 . 17 . . 14 | 11 . . . 7 . 5 ."),
        verse("5M 7D 4m 9m 5M 2m 7s 7D",
              "21 . . 19 . 17 . . | 17 . . 14 . . 11 . | 14 . . 11 . 7 . . | 12 . . . . 9 . . | "
              "16 . . 12 . 9 . . | 12 . 9 . 5 . . . | 9 . . 12 . 14 . . | 11 . . 5 . 2 . ."),
        "I A b C X B c A O", "pier", 182.65),
    "floatin'": Arrangement(THEMES["floatin'"], 73, (46, 32, 4, 11, 49, 73),
        verse("9m 5M 0M 4m 2m 9m 5M 7s",
              "19 . . . 16 . 12 . | 16 . 12 . . 9 . . | - . 7 . 11 . 14 . | 11 . . 7 . . 4 . | "
              "5 . . . 9 . 12 . | 14 . 16 . 19 . . . | 17 . . 16 . 12 . . | 14 . . 12 . 7 . ."),
        verse("5M 3M 0M 9m 2m 4m 5M 7D",
              "16 . . 17 . 21 . . | 22 . . 19 . 15 . . | 19 . . . 14 . 11 . | 16 . . . 12 . 9 . | "
              "12 . . 14 . . 17 . | 19 . . 14 . 11 . . | 16 . . 12 . 9 . . | 11 . . . 7 . . ."),
        "I A b X C a B c A X b C a c A O", "water", 396.11),
    "gewonn": Arrangement(THEMES["gewonn"], 126, (56, 33, 0, 60, 61, 13),
        verse("5M 5m 0M 9m 2m 2D 7s 7D",
              "17 . . 16 12 . 9 . | 15 . . 12 8 . 5 . | 7 12 16 . 19 . . - | 16 . 12 9 . - . . | "
              "9 12 14 . 17 . 21 . | 18 . 14 12 . 9 . . | 19 . 17 14 . 12 . . | 11 14 17 . 19 . . ."),
        verse("9m 9m 5M 0M 2m 5M 7s 7D",
              "24 . . 21 . 19 16 . | 12 . . 16 . 19 . . | 21 . 17 . 16 . 12 . | 19 . . 14 . 11 . . | "
              "17 . 14 . 12 9 . . | 16 . 12 . 9 . 7 . | 12 . 14 . 17 . 19 . | 23 . 19 17 . 14 . ."),
        "I A A B c A a B O", "brass", 91.33),
    "holiday": Arrangement(THEMES["holiday"], 113, (13, 33, 24, 56, 18, 11),
        verse("5M 6o 0M 9D 2m 5M 7s 7D",
              "12 . - 16 17 . 16 . | 15 . 12 . 9 . 6 . | 7 . . 11 14 . 16 . | 19 . 16 13 . 9 . . | "
              "17 . 14 . 12 . 9 . | 16 . 12 . 9 . 7 - | 12 . 14 17 . 19 17 . | 11 . . 7 5 . 2 ."),
        verse("9m 4m 2m 7D 5M 5m 0M 7D",
              "16 . 19 . 21 . 19 . | 14 . . 11 . 7 . . | 9 12 . 14 . 17 . - | 17 . 14 . 11 . 7 . | "
              "9 . 12 16 . 17 . . | 20 . 17 . 15 . 12 . | 16 . . 14 11 . 7 . | 5 . 7 . 11 . . ."),
        "A B a X c B A c O", "island", 144.86),
    "pleite": Arrangement(THEMES["pleite"], 75, (71, 32, 4, 11, 48, 24),
        verse("0m 10D 8M 3M 5m 2h 7s 7D",
              "7 . . 10 . 12 . . | 14 . . 12 . 10 . . | 12 . . 8 . 7 . . | 7 . . . 3 . . . | "
              "8 . . 12 . 15 . . | 12 . . 8 . 5 . . | 7 . . 5 . 2 . . | 11 . . 7 . 5 . ."),
        verse("8M 3M 5m 0m 8M 2h 7s 7D",
              "19 . . 15 . . 12 . | 14 . . 10 . 7 . . | 12 . . . 8 . 5 . | 7 . . . 3 . . . | "
              "12 . . 15 . . 19 . | 17 . . 12 . 8 . . | 12 . . 10 . 7 . . | 11 . . . 5 . . ."),
        "I A B c a O", "quay", 102.18),
    "samba": Arrangement(THEMES["samba"], 118, (25, 32, 0, 73, 56, 12),
        verse("5M 5m 4m 9D 2m 2D 7s 7D",
              "- 16 17 . 19 17 16 . | 15 . 12 8 . 7 . - | 7 . 11 14 . 16 14 - | 13 . 16 19 . 16 13 . | "
              "12 . 9 5 . 9 12 . | 14 . 18 . 16 14 12 . | 12 . 14 17 . 19 . 17 | 11 14 17 . 19 . 14 ."),
        verse("9m 4m 5M 0M 2m 5m 0M 7D",
              "24 . 21 19 . 16 . . | 19 . 16 14 . 11 . . | 17 . 16 12 . 9 . - | 11 14 . 16 . 19 16 . | "
              "- 17 21 . 24 21 . 17 | 20 . 17 15 . 12 . . | 14 . 16 19 . 21 . 19 | 17 14 11 . 7 . . -"),
        "I A a B X b A C c X a B C A X b A c B C a b C A O", "samba", 388.88),
    "ukanchi": Arrangement(THEMES["ukanchi"], 80, (73, 32, 24, 108, 4, 11),
        verse("3M 10M 5m 0m 8M 10D 7s 7D",
              "10 . 14 . 15 . 19 . | 17 . . 14 . 12 10 . | 12 . 15 . 17 . 15 . | 10 . 7 . . . 3 . | "
              "12 . 15 . 19 . 20 . | 22 . 17 . 14 . 12 . | 12 . 14 . 17 . 14 . | 11 . 7 . 5 . 2 ."),
        verse("0m 10M 8M 3M 5m 8M 7s 7D",
              "19 . . 15 . 12 . . | 17 . . 14 . 10 . . | 15 . . 12 . 8 . . | 10 . . 7 . 3 . . | "
              "8 . 12 . 15 . 17 . | 19 . . 15 . 12 . . | 17 . . 14 . 12 . . | 11 . . 7 . 5 . ."),
        "I A a B X b A C c a B C b A c A O", "headland", 385.52),
}


@dataclass(frozen=True)
class Groove:
    # Sixteenth-note position, chord degree, gate in sixteenths, velocity.
    bass: tuple[tuple[int, int, int, int], ...]
    comp: tuple[int, ...]
    drums: tuple[tuple[int, int, int], ...]
    strum: int = 0
    comp_gate: int = 2
    swing: int = 0


GROOVES = {
    "ferry": Groove(((0, 0, 3, 80), (6, 2, 2, 64), (8, 0, 3, 72), (14, 3, 2, 64)),
                    (2, 6, 10, 14), ((0, 36, 73), (4, 37, 53), (7, 70, 35), (8, 36, 65),
                                      (10, 62, 50), (12, 37, 59), (14, 70, 40), (15, 63, 46)), swing=3),
    "clave": Groove(((0, 0, 5, 76), (6, 2, 4, 72), (12, 4, 4, 79)), (2, 5, 8, 11, 14),
                     ((0, 75, 65), (2, 70, 38), (3, 62, 49), (6, 75, 62), (8, 64, 72),
                      (10, 70, 37), (12, 75, 65), (14, 63, 72), (15, 62, 45)), strum=2),
    "dub": Groove(((0, 0, 5, 81), (6, 2, 2, 72), (8, 4, 3, 73), (13, 0, 3, 75)), (2, 6, 10, 14),
                   ((2, 42, 38), (6, 42, 42), (8, 36, 84), (8, 37, 66), (10, 42, 42),
                    (14, 46, 42), (15, 70, 37)), strum=3, comp_gate=1, swing=4),
    "pier": Groove(((0, 0, 7, 67), (9, 2, 6, 54)), (0, 8),
                    ((5, 70, 30), (8, 63, 34), (13, 70, 29)), strum=9, comp_gate=7, swing=3),
    "water": Groove(((0, 0, 10, 65), (12, 2, 4, 54)), (0, 7, 12), (), comp_gate=5),
    "brass": Groove(((0, 0, 3, 79), (4, 4, 2, 74), (8, 2, 3, 75), (12, 4, 3, 70)), (0, 5, 10, 14),
                     ((0, 36, 83), (4, 38, 72), (6, 42, 37), (8, 36, 72), (10, 42, 48),
                      (12, 38, 78), (14, 42, 43))),
    "island": Groove(((0, 0, 5, 79), (6, 2, 2, 69), (8, 0, 3, 74), (13, 4, 3, 67)), (2, 6, 11, 14),
                      ((0, 36, 71), (3, 62, 45), (4, 37, 58), (6, 70, 48), (8, 36, 66), (10, 63, 55),
                       (12, 37, 66), (14, 70, 45)), strum=3, swing=2),
    "quay": Groove(((0, 0, 11, 65), (12, 2, 4, 51)), (0, 10), ((6, 42, 29), (12, 37, 35)),
                    comp_gate=8, swing=4),
    "samba": Groove(((0, 0, 5, 78), (6, 2, 2, 65), (8, 4, 5, 75), (14, 2, 2, 66)), (1, 4, 7, 10, 13),
                     ((0, 41, 77), (1, 70, 35), (3, 70, 46), (4, 45, 72), (5, 69, 37), (7, 69, 48),
                      (9, 70, 38), (10, 65, 56), (11, 70, 45), (12, 41, 80), (13, 69, 39),
                      (14, 66, 66), (15, 69, 51)), strum=3),
    "headland": Groove(((0, 0, 5, 71), (6, 2, 3, 60), (10, 0, 4, 64)), (0, 6, 11),
                        ((0, 41, 62), (4, 76, 46), (6, 63, 62), (9, 69, 41), (10, 41, 56),
                         (12, 77, 46), (14, 63, 56)), strum=7, comp_gate=3, swing=2),
}

PAN = (61, 64, 83, 44, 54, 94)
VOLUME = (102, 98, 82, 97, 75, 82)


def voicing(chord: tuple[int, ...], key: int) -> tuple[int, ...]:
    return tuple(sorted(54 + (key + degree - 54) % 12 for degree in chord[1:]))


def perform_melody(put: Callable[[float, float, int, int, int], None], melody: str, channel: int, key: int, strength: int, flowing: bool) -> None:
    slots = melody.split()
    assert len(slots) == 8
    for position, note in enumerate(slots):
        if note in {".", "-"}:
            continue
        stop = next((index for index in range(position + 1, 8) if slots[index] != "."), 8)
        gate = 2 * (stop - position) - (0.18 if flowing else 0.42)
        accent = (5, -4, 1, 2, 4, -5, 0, -2)[position]
        put(2 * position, gate, channel, key + int(note), strength + accent)


def arrange(score: Score | Arrangement) -> tuple[list[Note], int]:
    if isinstance(score, Score):
        return arrange_intro(score)
    theme = score.theme
    main = Verse(tuple(tuple(map(int, chord.split())) for chord in theme.chords), theme.melody)
    home = "m" if main.chords[0][1] == 3 else "6"
    cadence = verse(f"2{'h' if home == 'm' else 'm'} 7s 7D 0{home}",
                    "9 . 12 . 17 . 14 . | 12 . . 14 17 . . . | 11 . . 7 . 5 2 . | 0 . . . . - . .")
    if home == "m":
        cadence = verse("2h 5m 7D 0m",
                        "8 . 12 . 17 . . . | 15 . . 12 8 . . . | 11 . . 7 . 5 2 . | 0 . . . . - . .")
    intro = Verse(main.chords[:4], ("- - - - - - - -", "- - - - - - - -", *main.melody[2:4]))
    passages = {"a": main, "b": score.bridge, "c": score.middle, "I": intro, "O": cadence, "X": score.middle}
    groove = GROOVES[score.groove]
    quiet = score.groove in {"water", "quay", "pier"}
    offbeat = score.groove in {"clave", "samba", "dub", "island"}
    rng = random.Random(theme.title)
    notes: list[Note] = []
    bars = 0

    for section_index, section in enumerate(score.form.split()):
        passage = passages[section if section in passages else section.lower()]
        lead = 0 if section.isupper() else 3
        response = 3 if lead == 0 else 0
        rhythm_break = section == "X"
        for bar, (chord, tune) in enumerate(zip(passage.chords, passage.melody, strict=True)):
            final = section == "O" and bar == len(passage.chords) - 1
            last_bar = bar == len(passage.chords) - 1
            opening = section == "I" and bar < 2
            exposed = rhythm_break and bar < 4
            swell = (0, -3, 2, 4, -3, 1, 5, 1)[bar]
            intensity = swell + (4 if section == "C" else 0) - (8 if opening else 0)
            start = bars * BAR

            def put(position: float, gate: float, channel: int, pitch: int, velocity: int) -> None:
                drift = rng.randint(-4, 4)
                if position % 2:
                    drift += groove.swing
                tick = max(0, round(position * 48) + drift)
                length = min(BAR - tick - 4, max(12, round(gate * 48) + rng.randint(-5, 5)))
                assert 0 <= pitch <= 127 and length > 0
                notes.append((start + tick, length, channel, pitch, max(1, min(117, velocity + intensity + rng.randint(-4, 4)))))

            key = theme.key
            voices = voicing(chord, key)
            if not exposed:
                melody_channel = 5 if rhythm_break else lead
                melody_strength = (69 if quiet else 83) - (8 if rhythm_break else 0)
                if not (section == "I" and bar == 2 and score.groove in {"water", "dub"}):
                    perform_melody(put, tune, melody_channel, key, melody_strength, quiet or lead == 3)

            if not opening:
                root = 36 + (key + chord[0] - 36) % 12
                bass = ((0, 0, 9, 76),) if final else groove.bass
                for position, degree, gate, strength in bass:
                    pitch = root + (12 if degree == 4 else chord[degree] - chord[0])
                    if degree and pitch > 52:
                        pitch -= 12
                    if last_bar and offbeat and position >= 12 and not final:
                        pitch = root + (2 if bar % 2 else -2)
                    put(position, gate, 1, pitch, strength - (7 if exposed else 0))

            comp = (0,) if final else groove.comp
            for index, position in enumerate(comp):
                if exposed and index % 2:
                    continue
                if score.groove == "water":
                    # Broken chord with the notes voiced around the harp.
                    put(position, 4.5, 2, voices[(index + bar) % 3] + 12, 54)
                    put(position + 1.25, 3.1, 2, voices[(index + bar + 1) % 3], 43)
                else:
                    for voice_index, pitch in enumerate(voices):
                        offset = groove.strum * voice_index / 48
                        put(position + offset, 9 if final else groove.comp_gate - 0.3,
                            2, pitch, (57 if index % 2 == 0 else 49) - voice_index * 2)

            if (quiet or section in {"B", "C", "O"} or score.groove == "brass") and not exposed:
                if score.groove == "brass":
                    for position in ((0, 10) if bar % 2 == 0 and not final else (0,)):
                        for pitch in voices[1:]:
                            put(position, 8 if final else 2.6, 4, pitch + 12, 65)
                else:
                    for pitch in voices[::2]:
                        put(0, 10 if final else 14, 4, pitch + 12, 45 if quiet else 42)

            if not final and not opening:
                if score.groove == "dub" and not exposed:
                    # Played echoes keep the repeats in native MIDI playback.
                    for index, velocity in enumerate((57, 44, 32)):
                        put(8 + index * 2.5, 0.93, 5, voices[(bar + 1) % 3] + 12, velocity)
                elif bar % 4 in {1, 3} and section not in {"O", "X"}:
                    for position, degree in ((10, 1), (13, 2)):
                        put(position, 1.65 if not quiet else 2.5,
                            response if bar % 4 == 3 else 5, voices[degree] + 12, 53 if quiet else 64)
                elif exposed:
                    for position, degree in ((0, 2), (5, 1), (10, 0), (14, 1)):
                        put(position, 1.3, 5, voices[degree] + 12, 59)

                for position, pitch, strength in groove.drums:
                    if quiet and bar % 2 == 0 and section != "C":
                        continue
                    # Answer the first bar of the clave with the two side.
                    if score.groove == "clave" and pitch == 75 and bar % 2:
                        if position == 12:
                            continue
                        position += 4 - position // 3
                    if score.groove == "samba" and pitch in {65, 66} and bar % 2:
                        pitch = 131 - pitch
                    if last_bar and position > 11 and pitch in {37, 38, 63, 65}:
                        pitch = 45
                    put(position, 0.95, 9, pitch, strength)

            if last_bar and not final and groove.drums and not quiet:
                fill = ((13, 50, 54), (15, 47, 63)) if section_index % 2 else ((15, 45, 65),)
                for position, pitch, velocity in fill:
                    put(position, 0.68, 9, pitch, velocity)
            bars += 1

    # Shorten overlapping attacks on the same key so native synths release each one.
    latest: dict[tuple[int, int], int] = {}
    ordered = sorted(notes, reverse=True)
    for index, (tick, length, channel, pitch, velocity) in enumerate(ordered):
        key = (channel, pitch)
        next_tick = latest.get(key, tick + length)
        if next_tick <= tick:
            ordered[index] = (tick, 0, channel, pitch, velocity)
        else:
            ordered[index] = (tick, min(length, next_tick - tick), channel, pitch, velocity)
        latest[key] = tick
    return [note for note in reversed(ordered) if note[1]], bars * BAR


@dataclass(frozen=True)
class Patch:
    """Spectrum, amplitude envelope, attack color and vibrato."""
    partials: tuple[tuple[float, float], ...]
    attack: float
    decay: float
    sustain: float
    release: float
    brightness: float = 0.0
    vibrato: float = 0.0


PATCHES = {
    0: Patch(((1, .70), (2, .30), (3.001, .13), (4.008, .09), (6.026, .04)), .004, 5, .21, .095, .11),
    4: Patch(((1, .80), (2, .36), (3, .09), (6.95, .11)), .008, 3, .32, .18, .08),
    11: Patch(((1, .88), (4, .14), (9.2, .09)), .006, 2.2, .11, .24, .02, .009),
    12: Patch(((1, .93), (3.98, .26), (9.12, .13)), .003, 7.4, .04, .13, .08),
    13: Patch(((1, .81), (2.75, .37), (5.42, .21), (8.93, .09)), .003, 4.7, .08, .19, .13),
    16: Patch(((1, .78), (2, .34), (3, .22), (4, .13), (5, .10)), .018, 3, .66, .064, .05, .011),
    18: Patch(((1, .76), (2, .33), (3, .28), (5, .18)), .025, 4, .52, .09, .07, .021),
    24: Patch(((1, .71), (2, .35), (3.004, .18), (4.01, .09), (6.04, .05)), .005, 7.6, .13, .093, .16),
    25: Patch(((1, .70), (2, .43), (3.001, .23), (5.008, .10), (7.03, .07)), .003, 5.6, .18, .085, .19),
    27: Patch(((1, .78), (2, .46), (3, .22), (5, .18), (7, .11)), .004, 10, .11, .05, .22),
    32: Patch(((1, .88), (2, .30), (3, .10), (5, .04)), .008, 4.3, .20, .13, .10),
    33: Patch(((1, .80), (2, .37), (3, .17), (5, .07)), .006, 4.6, .26, .095, .12),
    38: Patch(((1, .92), (2, .13), (3, .11)), .012, 2.6, .55, .10, .08),
    46: Patch(((1, .82), (2.001, .30), (3.005, .15), (4.017, .10)), .008, 2.8, .21, .28, .10),
    48: Patch(((1, .73), (1.002, .32), (2, .26), (3, .15), (4, .09)), .12, .8, .71, .32, .02, .024),
    49: Patch(((1, .77), (1.004, .30), (2, .21), (3, .13)), .21, .9, .73, .42, .02, .024),
    56: Patch(((1, .66), (2, .38), (3, .32), (4, .19), (5, .13), (7, .08)), .036, 2.8, .72, .10, .10, .034),
    57: Patch(((1, .82), (2, .37), (3, .24), (4, .14), (6, .06)), .047, 1.7, .68, .11, .07, .025),
    60: Patch(((1, .85), (2, .36), (3, .17), (4, .10)), .06, 1.3, .67, .16, .03, .019),
    61: Patch(((1, .71), (2, .36), (3, .29), (4, .17), (5, .12)), .042, 2.7, .69, .13, .07, .027),
    65: Patch(((1, .78), (2, .32), (3, .26), (4, .09), (5, .11)), .035, 2, .74, .11, .08, .041),
    66: Patch(((1, .78), (2, .33), (3, .24), (4, .09), (5, .10)), .052, 1.6, .75, .13, .075, .039),
    71: Patch(((1, .89), (3, .22), (5, .08), (7, .05)), .036, 1.1, .78, .085, .05, .023),
    73: Patch(((1, .92), (2, .13), (3, .06), (4, .025)), .057, .9, .74, .091, .08, .034),
    108: Patch(((1, .88), (3.12, .18), (4.54, .14), (7.19, .10)), .003, 5.9, .07, .11, .12),
}


# Frequency, pitch drop, decay rate, noise mix. Wood and skins retain a
# resonant body; the brighter metal and seed sounds are predominantly noise.
PERCUSSION = {
    36: (47, 38, 21, .12), 37: (410, 20, 76, .46), 38: (178, 54, 28, .69),
    41: (77, 47, 19, .12), 42: (5837, 0, 47, .91), 45: (115, 56, 23, .23),
    46: (5590, 0, 15, .93), 47: (142, 62, 24, .23), 50: (200, 64, 29, .22),
    62: (349, 73, 59, .28), 63: (307, 91, 28, .27), 64: (198, 88, 22, .19),
    65: (438, 42, 34, .27), 66: (553, 63, 38, .29), 69: (4078, 0, 40, .98),
    70: (3431, 0, 36, .96), 75: (1850, 10, 77, .20), 76: (975, 37, 64, .24),
    77: (722, 39, 58, .24),
}


@lru_cache(maxsize=40)
def percussion(pitch: int, accent: bool) -> array:
    frequency, sweep, decay, noise_mix = PERCUSSION[pitch]
    rng = random.Random(pitch * 19 + accent)
    length = round(PREVIEW_RATE * min(.4, 6 / decay))
    result = array("f")
    previous = 0.0
    for i in range(length):
        time = i / PREVIEW_RATE
        phase = math.tau * (frequency * time + sweep * (1 - math.exp(-29 * time)) / 29)
        noise = rng.uniform(-1, 1)
        color = (noise - .79 * previous) if noise_mix >= .9 else (.7 * noise + .3 * previous)
        body = math.sin(phase) + .26 * math.sin(1.73 * phase) * math.exp(-17 * time)
        transient = color * min(1, 1.45 * math.exp(-23 * time))
        decay_env = math.exp(-decay * time)
        if noise_mix >= .9:
            transient = color
        result.append(min(1, i / 27) * decay_env * ((1 - noise_mix) * body + noise_mix * transient))
        previous = noise
    return result


@lru_cache(maxsize=512)
def sample_voice(program: int, pitch: int, duration: int, accent: bool) -> array:
    patch = PATCHES[program]
    rate = PREVIEW_RATE
    seconds = duration / rate
    frequency = 440 * 2 ** ((pitch - 69) / 12)
    partials = [(multiple, weight * (1.13 if accent and multiple > 1 else 1.0))
                for multiple, weight in patch.partials if frequency * multiple < rate * .45]
    release = round(patch.release * rate)
    rng = random.Random(8191 * program + pitch)
    wave = array("f")
    phase = 0.0
    for i in range(duration + release):
        time = i / rate
        vibrato = patch.vibrato * min(1.0, time * 3.5) * math.sin(math.tau * 4.7 * time)
        phase += math.tau * frequency * (1 + vibrato * .18) / rate
        attack = min(1, time / patch.attack)
        amplitude = attack * (patch.sustain + (1 - patch.sustain) * math.exp(-patch.decay * time))
        if i > duration:
            amplitude *= max(0, 1 - (time - seconds) / patch.release) ** 2
        bright_decay = math.exp(-(patch.decay + 4.8) * time)
        fundamental = math.sin(phase) * partials[0][1]
        overtones = sum(weight * math.sin(multiple * phase) for multiple, weight in partials[1:])
        noise = patch.brightness * rng.uniform(-1, 1) * math.exp(-45 * time)
        wave.append(amplitude * (fundamental + overtones * (.46 + .54 * bright_decay) + noise))
    return wave


def render_arrangement(score: Arrangement, notes: list[Note], end: int) -> bytes:
    rate = PREVIEW_RATE
    samples_per_tick = rate * 60 / (score.bpm * TICKS)
    frames = round(end * samples_per_tick)
    left, right = array("f", [0.0]) * frames, array("f", [0.0]) * frames
    levels = (.70, .65, .34, .64, .27, .42)
    for tick, length, channel, pitch, velocity in notes:
        start = round(tick * samples_per_tick)
        if channel == 9:
            wave = percussion(pitch, velocity > 62)
            gain = .46
            pan = {36: .5, 37: .49, 41: .52, 42: .66, 46: .68}.get(pitch, .34 + (pitch % 5) * .075)
        else:
            # Close gates share a waveform. Timing stays at the original tick.
            duration = 192 * max(1, round(length * samples_per_tick / 192))
            wave = sample_voice(score.instruments[channel], pitch, duration, velocity > 77)
            gain = levels[channel]
            pan = PAN[channel] / 127
        gain *= (velocity / 100) ** 1.45
        l_gain, r_gain = gain * (1 - pan) ** .5, gain * pan ** .5
        for offset, sample in enumerate(wave[:frames - start]):
            index = start + offset
            left[index] += l_gain * sample
            right[index] += r_gain * sample

    # Three quiet room reflections, with the first arrival crossing the stereo field.
    cross, near, far = (round(rate * delay) for delay in (.021, .043, .073))
    peak = max(max(map(abs, left)), max(map(abs, right)))
    scale = 20300 / peak
    pcm = array("h")
    for index, (l_sample, r_sample) in enumerate(zip(left, right, strict=True)):
        if index >= far:
            l_sample += .061 * right[index - cross] + .042 * left[index - near] + .031 * right[index - far]
            r_sample += .061 * left[index - cross] + .042 * right[index - near] + .031 * left[index - far]
        fade = min(1, index / 160, (frames - 1 - index) / 960)
        pcm.extend((round(l_sample * scale * fade), round(r_sample * scale * fade)))
    return pcm.tobytes()
