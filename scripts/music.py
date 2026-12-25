"""Notation, performance and MIDI export for the ten resort scores in soundtrack.py."""
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from functools import cached_property
import math
from pathlib import Path
import random
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
from types import MappingProxyType

RATE = 44100
# The film scores mix at this rate.
PREVIEW_RATE = 24000
MASTER_RATE = 32000
PPQ = 384
DRUMS = 9
# Pitch bends use the General MIDI default range of two semitones.
SEMITONE = 4096
# Ticks before its entry at which a part sets up a shared channel.
SETUP = 16
# The General MIDI program of the slapped bass.
SLAP = 36
# Ticks a damped bass string sounds.
DEAD = 26

LETTERS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
QUALITIES = {
    "": (0, 4, 7), "5": (0, 7), "6": (0, 4, 7, 9), "69": (0, 4, 7, 9, 14), "add9": (0, 4, 7, 14),
    "maj7": (0, 4, 7, 11), "maj9": (0, 4, 7, 11, 14), "maj7#11": (0, 4, 7, 11, 18), "maj13": (0, 4, 7, 11, 14, 21),
    "m": (0, 3, 7), "m6": (0, 3, 7, 9), "m69": (0, 3, 7, 9, 14), "madd9": (0, 3, 7, 14), "m7": (0, 3, 7, 10),
    "m9": (0, 3, 7, 10, 14), "m11": (0, 3, 7, 10, 14, 17), "mmaj7": (0, 3, 7, 11), "mmaj9": (0, 3, 7, 11, 14),
    "7": (0, 4, 7, 10), "9": (0, 4, 7, 10, 14), "13": (0, 4, 7, 10, 14, 21), "7#11": (0, 4, 7, 10, 18),
    "7b9": (0, 4, 7, 10, 13), "7#9": (0, 4, 7, 10, 15), "7b13": (0, 4, 8, 10), "7alt": (0, 4, 8, 10, 15),
    "13b9": (0, 4, 7, 10, 13, 21),
    "sus": (0, 5, 7), "sus2": (0, 2, 7), "7sus": (0, 5, 7, 10), "9sus": (0, 5, 7, 10, 14), "13sus": (0, 5, 7, 10, 14, 21),
    "dim": (0, 3, 6), "dim7": (0, 3, 6, 9), "m7b5": (0, 3, 6, 10), "aug": (0, 4, 8),
}
KIT = {
    "scratch1": 29, "scratch2": 30, "kick": 36, "kick2": 35, "stick": 37, "snare": 38, "clap": 39, "snare2": 40, "tom1": 50, "tom2": 48,
    "tom3": 47, "tom4": 45, "tom5": 43, "tom6": 41, "hat": 42, "pedal": 44, "open": 46, "crash": 49, "crash2": 57,
    "ride": 51, "ride2": 59, "bell": 53, "china": 52, "splash": 55, "tamb": 54, "cowbell": 56, "bongo1": 60,
    "bongo2": 61, "slap": 62, "conga": 63, "tumba": 64, "timbal1": 65, "timbal2": 66, "agogo1": 67, "agogo2": 68,
    "cabasa": 69, "maracas": 70, "whistle": 71, "whistle2": 72, "guiro": 73, "guiro2": 74, "clave": 75,
    "block1": 76, "block2": 77, "cuica1": 78, "cuica2": 79, "tri": 80, "tri2": 81, "shaker": 82, "bells": 83,
    "surdo1": 86, "surdo2": 87,
}
NAMES = {
    "scratch1": "Scratch push", "scratch2": "Scratch pull",
    "kick2": "Kick 2", "stick": "Side stick", "snare2": "Snare 2", "tom1": "High tom", "tom2": "High mid tom",
    "tom3": "Low mid tom", "tom4": "Low tom", "tom5": "High floor tom", "tom6": "Low floor tom", "hat": "Closed hat",
    "pedal": "Pedal hat", "open": "Open hat", "crash2": "Crash 2", "ride2": "Ride 2", "bell": "Ride bell",
    "tamb": "Tambourine", "bongo1": "High bongo", "bongo2": "Low bongo", "slap": "Conga slap", "conga": "High conga",
    "timbal1": "High timbale", "timbal2": "Low timbale", "agogo1": "High agogo", "agogo2": "Low agogo",
    "whistle": "Short whistle", "whistle2": "Long whistle", "guiro": "Short guiro", "guiro2": "Long guiro",
    "block1": "High woodblock", "block2": "Low woodblock", "cuica1": "Muted cuica", "cuica2": "Open cuica",
    "tri": "Muted triangle", "tri2": "Open triangle", "surdo1": "Muted surdo", "surdo2": "Open surdo",
}
HITS = {"X": 1.0, "x": .76, "o": .46}
# Drums a player varies from bar to bar. Claves, bells, backbeat, surdos and shakers hold their pattern.
HANDS = {"conga", "tumba", "bongo1", "bongo2", "timbal1", "timbal2", "cuica1", "cuica2", "snare"}
# Upright, finger and fretless bass. Synthesizers repeat their line exactly.
PLAYED_BASSES = {32, 33, 35}
TOKEN = re.compile(r"(?P<notes>[^:>!^/\\~*%]+)(?::(?P<length>\d+(?:\.\d+)?(?:/\d+)?))?(?P<marks>[>!^/\\~*%]*)")
PITCH = re.compile(r"(?P<letter>[a-g])(?P<accidental>[#b]?)(?P<octave>\d?)")
CHORD = re.compile(r"(?P<root>[A-G][#b]?)(?P<quality>[^/:]*)(?:/(?P<bass>[A-G][#b]?))?(?::(?P<length>\d+))?")


def pitch_class(name: str) -> int:
    return (LETTERS[name[0].lower()] + {"": 0, "#": 1, "b": -1}[name[1:]]) % 12


@dataclass(frozen=True)
class Note:
    """Start and length in steps, sounding pitches and performance marks."""
    start: float
    length: float
    pitches: tuple[int, ...]
    marks: str = ""


@dataclass(frozen=True)
class Chord:
    root: int
    tones: tuple[int, ...]
    bass: int


@dataclass(frozen=True)
class Changes:
    """Chord changes on a step grid. Lookups wrap around the end."""
    spans: tuple[tuple[int, int, Chord], ...]
    steps: int

    def at(self, step: float) -> Chord:
        step %= self.steps
        return next(chord for start, length, chord in self.spans if start <= step < start + length)

    def following(self, step: float) -> Chord:
        step %= self.steps
        return next((chord for start, _, chord in self.spans if start > step), self.spans[0][2])


def changes(text: str, bar: int = 16, up: int = 0) -> Changes:
    """Read bars of chord symbols. Chords share a bar equally unless they carry a length."""
    spans: list[tuple[int, int, Chord]] = []
    position = 0
    for measure in text.strip().strip("|").split("|"):
        symbols = measure.split()
        for symbol in symbols:
            match = CHORD.fullmatch(symbol)
            assert match, symbol
            root = (pitch_class(match["root"]) + up) % 12
            tones = tuple((root + interval) % 12 for interval in QUALITIES[match["quality"]])
            bass = (pitch_class(match["bass"]) + up) % 12 if match["bass"] else root
            length = int(match["length"] or bar // len(symbols))
            spans.append((position, length, Chord(root, tones, bass)))
            position += length
        assert position % bar == 0, measure
    return Changes(tuple(spans), position)


def parse(text: str, bar: int = 16) -> list[Note]:
    """Read a melody. Lengths and octaves carry over, `_` ties and `|` checks the barline."""
    notes: list[Note] = []
    position, length, previous = 0.0, 4.0, 72
    for token in text.replace("|", " | ").split():
        if token == "|":
            assert math.isclose(position % bar, 0, abs_tol=1e-6) or math.isclose(position % bar, bar, abs_tol=1e-6), \
                (text, position)
            continue
        match = TOKEN.fullmatch(token)
        assert match, token
        if match["length"]:
            length = float(Fraction(match["length"]))
        if match["notes"] == "_":
            last = notes[-1]
            notes[-1] = Note(last.start, last.length + length, last.pitches, last.marks + match["marks"])
        elif match["notes"] != "r":
            pitches = []
            for name in match["notes"].split("+"):
                pitch = PITCH.fullmatch(name)
                assert pitch, token
                step = LETTERS[pitch["letter"]] + {"": 0, "#": 1, "b": -1}[pitch["accidental"]]
                if pitch["octave"]:
                    previous = 12 * (int(pitch["octave"]) + 1) + step
                else:
                    previous += (step - previous + 6) % 12 - 6
                pitches.append(previous)
            previous = pitches[0]
            notes.append(Note(position, length, tuple(pitches), match["marks"]))
        position += length
    assert math.isclose(position % bar, 0, abs_tol=1e-6) or math.isclose(position % bar, bar, abs_tol=1e-6), (text, position)
    return notes


def shift(line: str | list[Note], semitones: int, bar: int = 16) -> list[Note]:
    notes = parse(line, bar) if isinstance(line, str) else line
    return [Note(n.start, n.length, tuple(p + semitones for p in n.pitches), n.marks) for n in notes]


def harmony(line: str | list[Note], chords: Changes, voices: int = 1, gap: int = 3, bar: int = 16) -> list[Note]:
    """Voice the chord tones directly below each melody note."""
    result = []
    for note in parse(line, bar) if isinstance(line, str) else line:
        tones = chords.at(note.start).tones
        lower, pitch = [], note.pitches[0]
        while len(lower) < voices:
            pitch -= gap
            while pitch % 12 not in tones:
                pitch -= 1
            lower.append(pitch)
        result.append(Note(note.start, note.length, tuple(lower), note.marks))
    return result


@dataclass
class Part:
    song: "Song"
    name: str
    channel: int
    program: int
    volume: int
    pan: int
    reverb: int
    chorus: int
    lag: int
    human: float
    breath: bool
    touch: float
    deep: float
    enters: tuple[float, ...]
    events: list[tuple[int, int, bytes]] = field(default_factory=list)
    notes: list[tuple[int, int, int, int]] = field(default_factory=list)
    leads: list[tuple[int, int, int]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.rng = random.Random(f"{self.song.title}/{self.name}")
        self.voices: tuple[int, ...] = ()

    def control(self, tick: int, number: int, value: float) -> None:
        self.events.append((max(0, tick), 1, bytes((0xB0 | self.channel, number, max(0, min(127, round(value)))))))

    def bend(self, tick: int, amount: float) -> None:
        value = max(0, min(16383, 8192 + round(amount)))
        self.events.append((max(0, tick), 1, bytes((0xE0 | self.channel, value & 127, value >> 7))))

    def patch(self, bar: float, program: int) -> None:
        """Change the instrument, or the kit of a drum part, just ahead of `bar`."""
        self.events.append((max(1, self.song.tick(bar) - SETUP), 0, bytes((0xC0 | self.channel, program))))

    def swell(self, first: float, last: float, start: float, stop: float, number: int = 11) -> None:
        """Ramp a controller, expression by default, between two bars."""
        begin, end = self.song.tick(first), self.song.tick(last)
        count = max(1, (end - begin) // (PPQ // 4))
        previous = -1
        for index in range(count + 1):
            value = round(start + (stop - start) * index / count)
            if value != previous:
                self.control(begin + (end - begin) * index // count, number, value)
            previous = value

    def blast(self, bar: float, chords: Changes, low: int, vel: float = 104, voices: tuple[int, ...] = (0, 7, 12),
              hold: float = .96) -> None:
        """Hit each chord root in stacked intervals, drop back and swell for `hold` of the chord."""
        for start, length, chord in chords.spans:
            root = low + (chord.bass - low) % 12
            begin, span = self.song.tick(bar) + self.song.steps(start), self.song.steps(start + length) - self.song.steps(start)
            for voice in voices:
                if voice % 12 == 0 or (chord.bass + voice) % 12 in chord.tones:
                    self.strike(begin, round(span * hold), root + voice, vel - voice / 3)
            for index in range(9):
                place = index / 8
                level = 124 - 150 * place if place < .25 else 86 + 38 * ((place - .25) / .75) ** 1.4
                self.control(begin + round(span * (hold - .02) * place), 11, level)

    def glide(self, bar: float, pitch: int, steps: float, path: Sequence[float], vel: float = 100,
              tail: int = 0) -> None:
        """Slide one held note along `path`, evenly spaced semitones from `pitch`, with an octave of bend range.

        The bend holds for `tail` ticks after the note, while it fades.
        """
        start, span = self.song.tick(bar), self.song.steps(steps)
        for number, value in ((101, 0), (100, 0), (6, 12), (38, 0)):
            self.control(start - SETUP, number, value)
        self.strike(start, span - 8, pitch, vel, deep=False)
        count = max(8, span // 40)
        for index in range(count):
            at, place = divmod(index / (count - 1) * (len(path) - 1), 1)
            first, last = path[int(at)], path[min(int(at) + 1, len(path) - 1)]
            self.bend(start + span * index // count, (first + (last - first) * (1 - math.cos(math.pi * place)) / 2) * 8192 / 12)
        self.bend(start + span + tail, 0)
        for number, value in ((101, 0), (100, 0), (6, 2), (38, 0), (101, 127), (100, 127)):
            self.control(start + span + tail, number, value)

    def strike(self, tick: int, length: int, pitch: int, velocity: float, deep: bool = True) -> None:
        """Sound a note. A `deep` part doubles its second octave from below."""
        assert 0 <= pitch <= 127, (self.name, pitch)
        jitter = max(-2.2, min(2.2, self.rng.gauss(0, 1))) * self.human
        at = max(0, round(tick + self.lag + jitter))
        level = velocity * self.touch + self.rng.uniform(-3, 3)
        self.notes.append((at, max(10, length), pitch, max(1, min(127, round(level)))))
        if deep and self.deep and 36 <= pitch < 48:
            self.notes.append((at, max(10, length), pitch - 12, max(1, min(127, round(level * self.deep)))))

    def rest(self, *bars: float, step: float = 12, length: float = 4) -> None:
        """Leave the close of each bar empty. Call it once the notes are written."""
        for bar in bars:
            start, stop = (self.song.tick(bar) + self.song.steps(place) - SETUP for place in (step, step + length))
            self.notes = [note for note in self.notes if not start <= note[0] < stop]

    def play(self, bar: float, line: str | list[Note], vel: float = 84, gate: float = .93, up: int = 0,
             strum: int = 0, shape: float = 1.0) -> None:
        """Perform a melody with metric accents, phrase arches and the marked ornaments.

        A rest of an eighth note or more starts a new phrase. Winds also breathe every four bars.
        """
        song = self.song
        notes = parse(line, song.bar) if isinstance(line, str) else line
        if not notes:
            return
        origin = song.tick(bar)
        phrases: list[list[Note]] = [[]]
        for note in notes:
            if phrases[-1] and (note.start - phrases[-1][-1].start - phrases[-1][-1].length >= song.div / 2
                                or self.breath and note.start % (4 * song.bar) == 0):
                phrases.append([])
            phrases[-1].append(note)
        for phrase in phrases:
            low = min(min(note.pitches) for note in phrase)
            high = max(max(note.pitches) for note in phrase)
            for index, note in enumerate(phrase):
                contour = (max(note.pitches) - low) / max(5, high - low)
                arch = math.sin(math.pi * (index + 1) / (len(phrase) + 1))
                beat = note.start % song.bar
                metric = 4 if beat == 0 else 2 if beat % song.div == 0 else -2 if beat % (song.div / 2) else 0
                velocity = vel + shape * (7 * contour + 6 * arch - 7 + metric)
                velocity += 15 * (">" in note.marks) - 5 * ("!" in note.marks)
                start = origin + song.steps(note.start)
                stop = origin + song.steps(note.start + note.length)
                span = stop - start
                sounding = span * (.45 if "!" in note.marks else gate)
                if self.breath and note is phrase[-1]:
                    sounding = min(sounding, max(span * .7, span - PPQ / 3))
                if "*" in note.marks:
                    self.roll(start, stop, note.pitches, velocity, up)
                    continue
                if "%" in note.marks:
                    self.strike(start, DEAD, note.pitches[0] + up, velocity * .55, deep=False)
                    continue
                if "/" in note.marks:
                    for tenth in range(6):
                        self.bend(start - 6 + round(tenth * span * .05), -SEMITONE * (1 - tenth / 5) ** 1.5)
                if "\\" in note.marks:
                    for tenth in range(8):
                        self.bend(round(start + span * (.62 + .04 * tenth)), -1.9 * SEMITONE * (tenth / 7) ** 1.4)
                    self.bend(stop + 4, 0)
                if self.breath:
                    self.blow(start, span, "~" in note.marks or note.length >= 1.5 * song.div)
                if "^" in note.marks:
                    self.strike(start - 44, 42, note.pitches[0] + up - 1, velocity - 18)
                for voice, pitch in enumerate(note.pitches):
                    self.strike(start + voice * strum, round(sounding) - voice * strum, pitch + up, velocity - 3 * (voice > 0),
                                deep=self.program != SLAP or "!" not in note.marks)
                    self.leads.append((start + voice * strum, start + round(sounding), pitch + up))

    def blow(self, start: int, span: int, held: bool) -> None:
        """Give a wind or string note a breath contour and delayed vibrato."""
        self.control(start - 2, 1, 0)
        if not held:
            self.control(start - 2, 11, 114)
            return
        for index in range(9):
            place = index / 8
            level = 108 - 12 * math.sin(math.pi * min(1, place * 2)) + 17 * math.sin(math.pi * max(0, place - .3) / .9)
            self.control(round(start - 2 + span * .92 * place), 11, level)
            self.control(round(start - 2 + span * .92 * place), 1, 58 * min(1, max(0, place - .22) * 2.2))

    def roll(self, start: int, stop: int, pitches: Sequence[int], velocity: float, up: int) -> None:
        """Repeat mallet strokes in a swelling roll, hand to hand."""
        stroke = PPQ // 8
        count = max(1, (stop - start - 20) // stroke)
        for index in range(count):
            level = velocity - 20 + 18 * math.sin(math.pi * (index + .5) / count) + (6 if index == 0 else 0)
            pitch = pitches[index % len(pitches)] + up
            self.strike(start + index * stroke, stroke - 4, pitch, level - 4 * (index % 2))
        self.strike(start + count * stroke, 60, pitches[0] + up, velocity - 4)

    def voicing(self, chord: Chord, low: int, high: int, count: int) -> tuple[int, ...]:
        """Find the closest inversion to the previous chord and leave the root to the bass."""
        tones = list(dict.fromkeys(chord.tones))
        if len(tones) > count and chord.root in tones:
            tones.remove(chord.root)
        if len(tones) > count:
            fifth = (chord.root + 7) % 12
            tones = [tone for tone in tones if tone != fifth]
        guides, colors = tones[:1] + tones[1:2], tones[2:]
        tones = (guides + colors[::-1])[:count]
        options = []
        center = (low + high) / 2
        for base in range(low, high + 1):
            if base % 12 not in tones:
                continue
            stack, pitch = [base], base
            while len(stack) < count and pitch < high + 12:
                pitch += 1
                if pitch % 12 in tones:
                    stack.append(pitch)
            for voices in (stack, sorted([*stack[:-2], stack[-2] - 12, stack[-1]]) if count > 3 else stack):
                if voices[0] < low or voices[-1] > high:
                    continue
                if self.voices:
                    travel = sum(min(abs(v - old) for old in self.voices) for v in voices) + abs(voices[-1] - self.voices[-1])
                else:
                    travel = 0
                rub = 18 * sum(b - a in (1, 13) for index, b in enumerate(voices) for a in voices[:index])
                options.append((travel + rub + .35 * abs(sum(voices) / count - center), tuple(voices)))
        assert options, (self.name, chord, low, high)
        self.voices = min(options)[1]
        return self.voices

    def comp(self, bar: float, chords: Changes, pattern: str, low: int, high: int, count: int = 4, vel: float = 66,
             gate: float = .85, strum: int = 0, push: int = 0, bars: int = 0, root: bool = False) -> None:
        """Play a chord rhythm. X, x and o are hits, `=` holds and `-` rests."""
        song = self.song
        pattern = pattern.replace(" ", "")
        total = bars * song.bar or chords.steps
        for step in range(total):
            hit = pattern[step % len(pattern)]
            if hit not in HITS:
                continue
            length = 1
            while step + length < total and pattern[(step + length) % len(pattern)] == "=":
                length += 1
            chord = chords.at(step + (push if step % song.bar >= song.bar - push else 0))
            voices = self.voicing(chord, low, high, count)
            if root:
                voices = (next(p for p in range(voices[0] - 5, voices[0] - 17, -1) if p % 12 == chord.bass), *voices)
            start = song.tick(bar) + song.steps(step)
            span = song.steps(step + length) - song.steps(step)
            order = voices if step % (2 * song.div) < song.div or not strum else voices[::-1]
            for index, pitch in enumerate(order):
                self.strike(start + index * strum, round(span * gate), pitch, vel * HITS[hit] / .85 - 1.5 * index)

    def pad(self, bar: float, chords: Changes, low: int, high: int, count: int = 4, vel: float = 58, bars: int = 0) -> None:
        """Hold each chord and keep the voices that stay in place."""
        total = bars * self.song.bar or chords.steps
        held: dict[int, float] = {}
        origin = self.song.tick(bar)

        def release(pitch: int, step: float) -> None:
            began = held.pop(pitch)
            start = origin + self.song.steps(began)
            self.strike(start, origin + self.song.steps(step) - start + 10, pitch, vel)

        for cycle in range(math.ceil(total / chords.steps)):
            for start, _, chord in chords.spans:
                step = cycle * chords.steps + start
                if step >= total:
                    break
                voices = self.voicing(chord, low, high, count)
                for pitch in [pitch for pitch in held if pitch not in voices]:
                    release(pitch, step)
                for pitch in voices:
                    held.setdefault(pitch, step)
        for pitch in list(held):
            release(pitch, total)

    def arp(self, bar: float, chords: Changes, pattern: str, low: int, high: int, count: int = 4, vel: float = 62,
            gate: float = 1.6, bars: int = 0, push: int = 0) -> None:
        """Pick chord voices by number. Digits past the top voice continue an octave higher."""
        song = self.song
        pattern = pattern.replace(" ", "")
        total = bars * song.bar or chords.steps
        for step in range(total):
            digit = pattern[step % len(pattern)]
            if not digit.isdigit():
                continue
            voices = self.voicing(chords.at(step + push), low, high, count)
            octave, index = divmod(int(digit), len(voices))
            accent = 7 if step % song.bar == 0 else 3 if step % song.div == 0 else 0
            start = song.tick(bar) + song.steps(step)
            self.strike(start, round((song.steps(step + 1) - song.steps(step)) * gate), voices[index] + 12 * octave, vel + accent)

    def bass(self, bar: float, chords: Changes, pattern: str, low: int = 28, vel: float = 88, gate: float = .9,
             bars: int = 0, push: int = 0, into: str = "") -> None:
        """Play chord degrees: R 3 5 7 8, `n` next root, `a`/`A` semitone below/above it, `d` its fifth, `.` rest.

        `into` names the root that follows the last chord. Without it the changes lead back to their start.
        """
        song = self.song
        tokens = []
        position, length = 0.0, 4.0
        for token in pattern.split():
            if token == "|":
                assert position % song.bar == 0, (pattern, position)
                continue
            match = TOKEN.fullmatch(token)
            assert match, token
            if match["length"]:
                length = float(Fraction(match["length"]))
            tokens.append((position, length, match["notes"], match["marks"]))
            position += length
        assert position % song.bar == 0, pattern
        total = bars * song.bar or chords.steps
        previous = low + 6
        line: list[tuple[int, int, int, float, int]] = []
        for cycle in range(math.ceil(total / position)):
            for start, length, degree, marks in tokens:
                step = cycle * position + start
                if step >= total or degree == ".":
                    continue
                chord, target = chords.at(step + push), chords.following(step + push)
                if into and step >= total - chords.spans[-1][1]:
                    target = Chord(pitch_class(into), (), pitch_class(into))
                intervals = sorted((tone - chord.root) % 12 for tone in chord.tones)
                third = next((i for i in intervals if i in (3, 4)), 5)
                fifth = next((i for i in intervals if i in (6, 7, 8)), 7)
                seventh = next((i for i in intervals if i in (10, 11, 9)), 12)
                tone = {"R": chord.bass, "3": chord.root + third, "5": chord.root + fifth, "7": chord.root + seventh,
                        "8": chord.bass, "2": chord.root + 2, "4": chord.root + 5, "6": chord.root + 9, "n": target.bass,
                        "a": target.bass - 1, "A": target.bass + 1, "d": target.root + 7}[degree]
                pitch = low + (tone - low) % 12
                closer = abs(pitch + 12 - previous) < abs(pitch - previous) and pitch + 12 < low + 19
                if degree == "8" or degree not in "Rn" and closer:
                    pitch += 12
                begin = song.tick(bar) + song.steps(step)
                end = song.tick(bar) + song.steps(step + length)
                accent = 5 if start % song.bar == 0 else 0
                line.append((begin, round((end - begin) * (.4 if "!" in marks else gate)), pitch,
                             vel + accent + 12 * (">" in marks), int(step)))
                previous = pitch
        for note in self.walk(line, low) if self.program in PLAYED_BASSES and total >= 4 * song.bar and gate > .7 else line:
            self.strike(*note[:4])

    def walk(self, line: list[tuple[int, int, int, float, int]], low: int) -> list[tuple[int, int, int, float, int]]:
        """Vary a repeated bass line: skipped pickups between notes, and a run into every fifth bar."""
        song = self.song
        result = line[:1]
        # Pickups stay on the grid of the line: sixteenths for a syncopated one, eighths for a tumbao.
        gap = 1 if any(note[4] % 2 for note in line) else 2
        for note in line[1:]:
            begin, _, pitch, level, step = note
            sixteenth, eighth, ahead = (song.steps(step) - song.steps(step - count) for count in (1, 2, gap))
            home = step % (4 * song.bar) == 0 and abs(pitch - result[-1][2]) != 1
            while home and len(result) > 1 and begin - result[-1][0] <= eighth:
                result.pop()
            start, length, last, force, place = result[-1]
            room = begin - start
            if home and room > eighth + 10:
                # Two semitone steps take the place of the last eighth note, from below unless the string runs out.
                side = -1 if pitch - 2 >= low else 1
                result[-1] = (start, min(length, room - eighth - 10), last, force, place)
                result += [(begin - eighth, eighth - sixteenth - 10, pitch + 2 * side, level - 14, step),
                           (begin - sixteenth, sixteenth - 10, pitch + side, level - 10, step)]
            elif step % (4 * song.bar) >= song.bar and room >= ahead + eighth and self.rng.random() < .2:
                result[-1] = (start, min(length, room - ahead - 10), last, force, place)
                result.append((begin - ahead, sixteenth // 2, pitch, level * .62, step))
            result.append(note)
        return result

    def slap(self, bar: float, chords: Changes, pattern: str, low: int = 28, vel: float = 104, bars: int = 0,
             into: str = "") -> None:
        """Slap and pop a bass line on the step grid.

        T thumbs the root, 5 the fifth, n the next root and a the semitone below it. P pops the octave, p the
        seventh and t the tenth. x is a damped thumb and X a damped pop. D thumbs twice, H hammers the fifth into the
        seventh and R rakes root, fifth and octave. `=` holds and `-` rests.
        """
        song = self.song
        pattern = pattern.replace(" ", "").replace("|", "")
        for step in range(bars * song.bar or chords.steps):
            hit = pattern[step % len(pattern)]
            if hit in "-=":
                continue
            length = 1
            while pattern[(step + length) % len(pattern)] == "=":
                length += 1
            chord, target = chords.at(step), chords.following(step)
            if into and step >= (bars * song.bar or chords.steps) - chords.spans[-1][1]:
                target = Chord(pitch_class(into), (), pitch_class(into))
            tones = {(tone - chord.bass) % 12 for tone in chord.tones}
            third = next((i for i in (4, 3, 5, 2) if i in tones), 12)
            seventh = next((i for i in (10, 11, 9) if i in tones), 12)
            fifth = next((i for i in (7, 6, 8) if i in tones), 7)
            root, goal = (low + (bass - low) % 12 for bass in (chord.bass, target.bass))
            start = song.tick(bar) + song.steps(step)
            span = song.steps(step + length) - song.steps(step)
            accent = 6 if step % song.bar == 0 else 0
            if hit in "xX":
                self.strike(start, DEAD, root + 12 * (hit == "X"), vel * (.72 if hit == "X" else .52), deep=False)
            elif hit in "Ppt":
                pitch = root + {"P": 12, "p": seventh, "t": 12 + third}[hit]
                self.strike(start, round(span * .62), pitch, vel + 14, deep=False)
            elif hit in "DHR":
                run = {"D": (root, root), "H": (root + fifth, root + seventh), "R": (root, root + fifth, root + 12)}[hit]
                for index, pitch in enumerate(run):
                    self.strike(start + index * span // len(run), round(span / len(run) * .8), pitch,
                                vel - 4 + 8 * (index == len(run) - 1), deep=False)
            else:
                pitch = {"T": root, "5": root + fifth if root + fifth < low + 14 else root + fifth - 12,
                         "n": goal, "a": goal - 1}[hit]
                self.strike(start, round(span * .86), pitch, vel + accent)

    def groove(self, bar: float, bars: float, pattern: str, vel: float = 1.0) -> None:
        """Repeat drum lines written as `name:level:pattern`, one per row.

        From four bars up the hand drums drop and ghost strokes after the first bar, most of all at the end of every
        fourth, and each four-bar phrase grows a little.
        """
        song = self.song
        total = round(bars * song.bar)
        for row in pattern.split("\n"):
            if not row.strip():
                continue
            name, level, hits = (cell.strip() for cell in row.split(":"))
            hits = hits.replace(" ", "")
            loose = name in HANDS and total >= 4 * song.bar
            for step in range(total):
                hit = hits[step % len(hits)]
                if loose and step >= song.bar and hit in "-xo":
                    ending = step % (4 * song.bar) >= 4 * song.bar - song.div
                    busy = "-" != hits[(step - 1) % len(hits)] or "-" != hits[(step + 1) % len(hits)]
                    chance = self.rng.random()
                    if hit != "-":
                        hit = "-" if chance < .07 else hit
                    elif busy and chance < (.4 if ending else .08):
                        hit = "x" if ending and step % 2 else "o"
                if hit == "-":
                    continue
                start = song.tick(bar) + song.steps(step)
                strength = int(level) * vel
                if total >= 4 * song.bar:
                    strength *= .96 + .08 * ((step - 1) % (4 * song.bar) + 1) / (4 * song.bar)
                width = PPQ // song.div
                if hit in "RD":
                    # R rolls in 32nds and D drags into the beat.
                    count = 2 if hit == "R" else 3
                    for index in range(count):
                        self.strike(start + index * width // count, width // count, KIT[name], strength * (.62 + .13 * index))
                else:
                    self.strike(start, width, KIT[name], strength * HITS[hit])

    def hit(self, bar: float, step: float, names: str, vel: float = 100, length: float = 4) -> None:
        for name in names.split():
            self.strike(self.song.tick(bar) + self.song.steps(step), round(length * PPQ / self.song.div), KIT[name], vel)


@dataclass
class Song:
    """A score. Bars start at zero and hold `beats` beats of `div` steps."""
    title: str
    bpm: float
    seconds: float
    beats: int = 4
    div: int = 4
    swing: float = .5
    parts: list[Part] = field(default_factory=list)
    tempos: list[tuple[int, float]] = field(default_factory=list)

    @property
    def bar(self) -> int:
        return self.beats * self.div

    def steps(self, step: float) -> int:
        """Convert steps to ticks and place every second step at the swing point. Triplets stay even."""
        width = PPQ / self.div
        if self.swing == .5 or not math.isclose(2 * step, round(2 * step), abs_tol=1e-6):
            return round(step * width)
        pair, place = divmod(step, 2)
        place /= 2
        place = place * self.swing * 2 if place < .5 else self.swing + (place - .5) * (1 - self.swing) * 2
        return round((pair + place) * 2 * width)

    def tick(self, bar: float) -> int:
        return round(bar * self.beats * PPQ)

    def part(self, name: str, channel: int, program: int, volume: int = 96, pan: int = 64, reverb: int = 40,
             chorus: int = 0, lag: int = 0, human: float = 4, breath: bool = False,
             touch: float = 1.0, deep: float = 0, enters: float | tuple[float, ...] = 0) -> Part:
        """Add an instrument. Channels count from one as they do in a sequencer.

        Parts can take turns on a channel. `enters` lists the bars where a part takes it over.
        """
        part = Part(self, name, channel - 1, program, volume, pan, reverb, chorus, lag, human, breath, touch, deep,
                    enters if isinstance(enters, tuple) else (enters,))
        self.parts.append(part)
        return part

    def hush(self, bar: float, step: float, length: float, *keep: Part) -> None:
        """Silence everyone but `keep` for a moment. Call it once the notes are written."""
        start, stop = (self.tick(bar) + self.steps(place) for place in (step, step + length))
        early = start - SETUP
        for part in self.parts:
            if part not in keep:
                part.notes = [(tick, min(sound, max(10, start - tick)) if tick < start else sound, pitch, velocity)
                              for tick, sound, pitch, velocity in part.notes if not early <= tick < stop - SETUP]
                part.leads = [(tick, min(end, start) if tick < start else end, pitch)
                              for tick, end, pitch in part.leads if not early <= tick < stop - SETUP]

    def spotlight(self, first: float, last: float, *singers: Part, depth: float = .84, lift: float = 1.05) -> None:
        """Set the band back while a singer holds a melody note and let it answer at full level in the gaps.

        Drum strokes on the beat take half of the change. Call it once the notes are written.
        """
        begin, end = self.tick(first) - SETUP, self.tick(last) - SETUP
        sung = sorted(lead for part in singers for lead in part.leads if begin <= lead[0] < end)
        starts = [start for start, _, _ in sung]
        for part in self.parts:
            for index, (tick, length, pitch, velocity) in enumerate(part.notes):
                if not begin <= tick < end:
                    continue
                near = sung[max(0, bisect_left(starts, tick - self.bar * PPQ)):bisect_right(starts, tick + SETUP)]
                if part in singers:
                    level = lift if any(own == pitch and abs(start - tick) <= SETUP + part.lag for start, _, own in near) else 1.0
                elif any(start - SETUP <= tick < stop for start, stop, _ in near):
                    on_beat = (tick + SETUP) % PPQ <= 2 * SETUP
                    level = (1 + depth) / 2 if part.channel == DRUMS and on_beat else depth
                else:
                    level = 1.0
                part.notes[index] = (tick, length, pitch, max(1, min(127, round(velocity * level))))

    def shade(self, *scenes: tuple[float, float]) -> None:
        """Scale velocities from each scene's bar to the next. Melody lines take half of the change."""
        marks = [(self.tick(bar) - SETUP, level) for bar, level in sorted(scenes)]
        for part in self.parts:
            sung = {(start, pitch) for start, _, pitch in part.leads}
            for index, (tick, length, pitch, velocity) in enumerate(part.notes):
                level = next((level for start, level in reversed(marks) if start <= tick), 1.0)
                if any((tick - part.lag + drift, pitch) in sung for drift in range(-16, 17)):
                    level = (1 + level) / 2
                part.notes[index] = (tick, length, pitch, max(1, min(127, round(velocity * level))))

    def tempo(self, bar: float, bpm: float) -> None:
        self.tempos.append((self.tick(bar), bpm))

    def ritard(self, first: float, last: float, start: float, stop: float) -> None:
        count = max(1, round((last - first) * self.beats * 2))
        for index in range(count + 1):
            place = index / count
            self.tempo(first + (last - first) * place, start + (stop - start) * place ** 1.3)

    @cached_property
    def tempo_map(self) -> list[tuple[int, int]]:
        marks = {0: self.bpm} | dict(sorted(self.tempos))
        return [(tick, round(60_000_000 / bpm)) for tick, bpm in sorted(marks.items())]

    def time(self, tick: int) -> float:
        seconds, last, pace = 0.0, 0, self.tempo_map[0][1]
        for start, tempo in self.tempo_map:
            if start >= tick:
                break
            seconds += (start - last) * pace / PPQ / 1e6
            last, pace = start, tempo
        return seconds + (tick - last) * pace / PPQ / 1e6

    def yielding(self, part: Part) -> list[tuple[int, int, int, int]]:
        """Clear accompaniment that would hold a semitone against a melody note."""
        if part.channel == DRUMS:
            return part.notes
        rubs: dict[int, list[tuple[int, int]]] = {}
        for start, stop, pitch in (lead for other in self.parts for lead in other.leads):
            for clash in (pitch - 13, pitch - 1, pitch + 1, pitch + 13):
                rubs.setdefault(clash, []).append((start, stop))
        played = {(start, pitch) for start, _, pitch in part.leads}
        notes = []
        for tick, length, pitch, velocity in part.notes:
            if not any(abs(tick - part.lag - start) < 24 for start, own in played if own == pitch):
                for start, stop in rubs.get(pitch, ()):
                    if min(stop, tick + length) - max(start, tick) < PPQ * .4:
                        continue
                    before, after = start - tick, tick + length - stop
                    if before >= after:
                        length = before
                    else:
                        tick, length = stop, after
                    if length < PPQ / 4:
                        break
            if length >= PPQ / 4 or length >= 10 and (tick, length, pitch, velocity) in part.notes:
                notes.append((tick, length, pitch, velocity))
        return notes

    @cached_property
    def turns(self) -> list[list[tuple[int, int]]]:
        """Return the tick spans in which each part holds its channel."""
        spans: list[list[tuple[int, int]]] = [[] for _ in self.parts]
        for channel in {part.channel for part in self.parts}:
            entries = sorted((max(0, self.tick(bar) - SETUP), index) for index, part in enumerate(self.parts)
                             if part.channel == channel for bar in part.enters)
            for (start, index), (stop, _) in zip(entries, [*entries[1:], (self.end + 2, 0)]):
                assert start < stop, (self.title, self.parts[index].name)
                spans[index].append((start, stop))
        return spans

    @cached_property
    def voiced(self) -> list[tuple[int, int, int, int, int]]:
        """Tick, length, part index, pitch and velocity with repeated keys released first."""
        result = []
        for channel in {part.channel for part in self.parts}:
            latest: dict[int, int] = {}
            notes = [(*note, index) for index, part in enumerate(self.parts) if part.channel == channel
                     for note in self.yielding(part)]
            for tick, length, pitch, velocity, index in sorted(notes, reverse=True):
                turn = next((last for first, last in self.turns[index] if first <= tick < last), None)
                assert turn, (self.title, self.parts[index].name, tick / PPQ / self.beats)
                stop = min(turn, latest.get(pitch, self.end + 2))
                if stop - tick > 8:
                    result.append((tick, min(length, stop - tick - 2), index, pitch, velocity))
                    latest[pitch] = tick
        return sorted(result)

    @property
    def performance(self) -> list[tuple[int, int, int, int, int]]:
        """Tick, length, channel, pitch and velocity in playing order."""
        return [(tick, length, self.parts[index].channel, pitch, velocity) for tick, length, index, pitch, velocity in self.voiced]

    @cached_property
    def end(self) -> int:
        """Return the tick that closes the file at its running time."""
        tick = round(self.seconds * 1e6 * PPQ / self.tempo_map[0][1])
        for start, tempo in self.tempo_map[1:]:
            if self.time(start) < self.seconds:
                tick = start + round((self.seconds - self.time(start)) * 1e6 * PPQ / tempo)
        return tick

    @property
    def resolution(self) -> int:
        """Ticks per quarter note in the file, each a millisecond long at the opening tempo.

        Wine's sequencer cuts every step between events to whole milliseconds, so finer ticks make busy passages rush.
        """
        return self.tempo_map[0][1] // 1000

    def midi(self) -> bytes:
        """Write a format 1 file with one named track per instrument."""
        scale = self.resolution / PPQ
        meta = [(0, 0, text(3, self.title)), (0, 0, text(2, "CC0 1.0 Universal")),
                (0, 0, bytes((255, 0x58, 4, self.beats if self.div == 4 else self.beats * 3,
                              2 if self.div == 4 else 3, 24 if self.div == 4 else 36, 8)))]
        meta.extend((tick, 0, b"\xff\x51\x03" + tempo.to_bytes(3, "big")) for tick, tempo in self.tempo_map)
        tracks = [track(meta, self.end, scale)]
        performed: dict[int, list[tuple[int, int, bytes]]] = {}
        for tick, length, index, pitch, velocity in self.voiced:
            # Every drum gets its own track, as in the scores these replace.
            channel = self.parts[index].channel
            voice = 128 + pitch if channel == DRUMS else index
            performed.setdefault(voice, []).extend((
                (tick, 3, bytes((0x90 | channel, pitch, velocity))), (tick + length, 2, bytes((0x80 | channel, pitch, 64)))))
        for index, part in enumerate(self.parts):
            events = [(0, 0, text(3, part.name))]
            for start, _ in self.turns[index]:
                events.append((start, 0, bytes((0xC0 | part.channel, part.program))))
                expression = 127 if part.program == SLAP else 114
                events.extend((start, 0, bytes((0xB0 | part.channel, number, value))) for number, value in
                              ((7, part.volume), (10, part.pan), (91, part.reverb), (93, part.chorus), (11, expression), (1, 0)))
            events.extend(event for event in part.events if event[0] <= self.end)
            if part.channel != DRUMS:
                tracks.append(track(events + performed.pop(index, []), self.end, scale))
                continue
            for name, pitch in KIT.items():
                if notes := performed.pop(128 + pitch, None):
                    tracks.append(track((events or [(0, 0, text(3, NAMES.get(name, name.capitalize())))]) + notes, self.end, scale))
                    events = []
        assert not performed, performed.keys()
        return b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), self.resolution) + b"".join(tracks)


def vlq(value: int) -> bytes:
    octets = [value & 127]
    while value >= 128:
        value >>= 7
        octets.insert(0, 128 | (value & 127))
    return bytes(octets)


def text(kind: int, value: str) -> bytes:
    data = value.encode("ascii")
    return bytes((255, kind)) + vlq(len(data)) + data


def track(events: Iterable[tuple[int, int, bytes]], end: int, scale: float) -> bytes:
    data = bytearray()
    previous = 0
    end = round(end * scale)
    for time, _, message in sorted(events, key=lambda event: event[:2]):
        tick = round(time * scale)
        data.extend(vlq(tick - previous) + message)
        previous = tick
    assert end >= previous, (end, previous)
    data.extend(vlq(end - previous) + b"\xff\x2f\x00")
    return b"MTrk" + len(data).to_bytes(4, "big") + bytes(data)


# Low cut, bass shelf, light bus compression, then a peak ceiling with room for the Opus encoder.
MASTERING = ("highpass=f=28,bass=gain=2.5:frequency=85:width_type=q:width=0.7,acompressor=threshold=-17dB:ratio=1.8:attack=25:release=220:makeup=1,"
             "alimiter=limit=0.84:attack=4:release=70:level=0")


def render(score: Path, soundfont: Path, output: Path, seconds: float, tags: Mapping[str, str] = MappingProxyType({})) -> None:
    """Record a MIDI file through FluidSynth as 16-bit FLAC, mastered and cut to `seconds`."""
    with TemporaryDirectory(dir=output.parent) as folder:
        take = Path(folder) / "take.wav"
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.75", "-r", str(RATE), "-O", "float", "-T", "wav",
                        "-o", "synth.reverb.room-size=0.62", "-o", "synth.reverb.damp=0.35",
                        "-o", "synth.reverb.width=0.9", "-o", "synth.reverb.level=0.75",
                        "-o", "synth.chorus.level=1.2", "-o", "synth.polyphony=512",
                        "-F", str(take), str(soundfont), str(score)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(take), "-map_metadata", "-1",
                        "-af", f"{MASTERING},apad,atrim=end={seconds:.4f},afade=t=out:st={seconds - 0.25:.4f}:d=0.25",
                        "-ar", str(MASTER_RATE), "-sample_fmt", "s16", "-compression_level", "8",
                        *(word for name, value in tags.items() for word in ("-metadata", f"{name}={value}")), str(output)],
                       check=True)
