"""Original arrangements shared by the native MIDI and browser audio."""
from array import array
from dataclasses import dataclass
from functools import lru_cache
import math
import random
import struct

TICKS = 192
RATE = 44100


@dataclass(frozen=True)
class Score:
    title: str
    bpm: int
    key: int
    program: int
    chords: tuple[str, ...]
    melody: tuple[str, ...]
    bass: tuple[int, ...]
    comp: tuple[int, ...]
    drums: tuple[tuple[int, int], ...]


SUNRISE = Score("First Light", 160, 62, 10,
    ("0 4 7 14", "5 9 12 16", "7 11 14 17", "0 4 7 9 14"),
    (". . 7 . 14 . . .", "16 . . . 12 . 9 .", "11 . 14 . . 7 9 11", "12 . . . . . . ."),
    (0,), (0,), ())

SCORES = {
    "anotrian": Score("Morning Ferry", 104, 62, 12,
        ("0 4 7 11", "7 11 14 17", "9 12 16 19", "5 9 12 16", "2 5 9 12", "7 11 14 17", "0 4 7 11", "0 4 7 11"),
        ("4 . 7 9 11 . 9 7", "2 . 5 . 7 9 7 .", "4 . 0 2 4 . 7 9", "9 . 12 . 11 9 7 .",
         "5 . 9 12 14 . 12 9", "11 . 7 5 2 . 5 7", "4 . 7 9 11 . 7 4", "2 . 0 . . . . ."),
        (0, 4), (2, 6), ((0, 36), (2, 42), (3, 76), (4, 36), (6, 42))),
    "cuban": Score("Market Steps", 124, 60, 24,
        ("0 4 7 9", "9 12 16 19", "2 5 9 12", "7 11 14 17", "0 4 7 9", "5 9 12 16", "7 11 14 17", "0 4 7 9"),
        (". 7 9 . 12 9 . 7", ". 4 7 9 . 12 9 .", "5 . 9 . 12 14 . 12", ". 11 . 7 . 5 2 .",
         ". 7 9 . 12 16 14 .", "12 . 9 5 . 7 9 .", ". 11 14 . 17 14 . 11", "12 . . 7 . 4 . 0"),
        (0, 3, 6), (1, 4, 7), ((0, 36), (1, 64), (3, 75), (4, 63), (6, 75), (7, 64))),
    "dub": Score("After the Last Boat", 79, 57, 16,
        ("0 3 7 10", "0 3 7 10", "5 8 12 15", "7 10 14 17", "0 3 7 10", "8 12 15 19", "7 10 14 17", "0 3 7 10"),
        ("7 . . 10 . . 7 .", ". . 3 . 0 . . .", "5 . . 8 12 . . .", "10 . . . 7 . . 5",
         "3 . 7 . 10 . . .", "12 . . 15 . 12 . 8", "10 . 7 . 5 . 2 .", "0 . . . . . . ."),
        (0, 3, 5), (1, 3, 5, 7), ((0, 36), (2, 42), (4, 37), (5, 36), (6, 42))),
    "endeloop": Score("Lamps Along the Pier", 88, 65, 11,
        ("0 4 7 11", "4 7 11 14", "9 12 16 19", "5 9 12 16", "2 5 9 12", "7 11 14 17", "0 4 7 11", "0 4 7 11"),
        ("7 . . 9 12 . . 11", "9 . 7 . 4 . . .", "4 . . 7 9 . . 12", "9 . . 7 5 . . .",
         "5 . 7 . 9 . 14 .", "12 . . 11 7 . . 2", "4 . . 7 12 . . 7", "4 . 2 . 0 . . ."),
        (0,), (0, 4), ((0, 76), (5, 42))),
    "floatin'": Score("Glasswater", 73, 55, 46,
        ("0 4 7 11", "5 9 12 16", "9 12 16 19", "2 5 9 12", "4 7 11 14", "5 9 12 16", "7 11 14 17", "0 4 7 11"),
        (". 7 . . 11 . 14 .", "16 . . 12 . 9 . .", ". 9 . 12 16 . . 12", "14 . . 9 . 5 . .",
         ". 7 . 11 14 . . 16", "12 . . 9 . 7 . 5", ". 7 . 11 . 14 . 17", "16 . . 11 . 7 . ."),
        (0, 5), (0, 3, 6), ()),
    "gewonn": Score("Flags Above the Harbor", 132, 60, 56,
        ("0 4 7 12", "5 9 12 17", "7 11 14 17", "0 4 7 12"),
        ("0 4 7 . 12 . 7 .", "9 12 17 . 16 . 12 .", "11 14 17 19 17 . 14 .", "16 . 19 . 24 . . ."),
        (0, 2, 4, 6), (0, 2, 4), ((0, 36), (2, 38), (4, 36), (6, 38))),
    "holiday": Score("Cast Off", 112, 67, 13,
        ("0 4 7 9", "5 9 12 16", "2 5 9 12", "7 11 14 17", "0 4 7 9", "9 12 16 19", "5 9 12 16", "7 11 14 17"),
        ("4 . 7 9 12 . 9 7", "5 . 9 12 16 . 12 9", "2 . 5 9 14 . 12 9", "11 . 7 5 2 . 5 7",
         "7 . 9 12 16 . 14 12", "9 . 12 16 19 . 16 12", "17 . 16 12 9 . 12 9", "11 . 7 5 2 . . ."),
        (0, 3, 5), (1, 3, 6), ((0, 36), (2, 37), (3, 42), (4, 36), (6, 37), (7, 42))),
    "pleite": Score("Empty Quay", 67, 57, 71,
        ("0 3 7 10", "8 12 15 19", "5 8 12 15", "0 3 7 10"),
        ("15 . . 12 10 . 7 .", "12 . . 8 7 . 3 .", "8 . . 5 3 . 2 .", "3 . 2 . 0 . . ."),
        (0,), (0,), ()),
    "samba": Score("Saturday on the Strand", 145, 65, 25,
        ("0 4 7 9", "2 5 9 12", "7 11 14 17", "0 4 7 9", "5 9 12 16", "6 9 12 15", "7 11 14 17", "0 4 7 9"),
        (". 4 7 9 . 12 9 7", ". 5 9 14 . 12 . 9", "11 . 14 17 . 14 11 .", "12 . 7 9 4 . 7 9",
         ". 9 12 16 . 17 16 .", "15 . 12 9 . 6 9 12", "11 . 14 17 . 19 17 14", "12 . 9 7 . 4 2 0"),
        (0, 3, 4, 7), (1, 3, 5, 7), ((0, 36), (1, 42), (3, 65), (4, 36), (5, 42), (7, 66))),
    "ukanchi": Score("On the Headland", 98, 62, 73,
        ("0 3 7 10", "8 12 15 19", "3 7 10 14", "10 14 17 21", "0 3 7 10", "5 8 12 15", "7 10 14 17", "0 3 7 10"),
        ("7 . 10 12 . 15 12 .", "12 . . 15 19 . 15 .", "10 . 7 3 . 7 10 .", "12 . . 14 17 . 14 .",
         "15 . 12 10 . 7 10 .", "8 . . 12 15 . 12 .", "14 . 10 7 . 5 2 .", "0 . . 7 3 . 0 ."),
        (0, 3, 6), (0, 3, 6), ((0, 41), (3, 76), (6, 41))),
}

# Start and length in MIDI ticks, channel, pitch and velocity.
Note = tuple[int, int, int, int, int]


def arrange(score: Score) -> tuple[list[Note], int]:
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


def midi(score: Score, notes: list[Note], end: int) -> bytes:
    tempo = round(60_000_000 / score.bpm)
    events = [(0, b"\xff\x51\x03" + tempo.to_bytes(3, "big"))]
    events.extend((0, bytes((192 + channel, instrument)))
                  for channel, instrument in enumerate((score.program, 33, 24, 11)))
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
