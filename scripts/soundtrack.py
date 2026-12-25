"""Ten original scores for the resort, one style each.

Every score matches the key, tempo, groove and lead instruments of the track it
replaces, with new melodies. The title theme returns in the winning and closing
scores, and its opening notes turn minor for the bankruptcy.
"""
from collections.abc import Callable
from functools import cache

from music import HITS, PPQ, Changes, Chord, Note, Part, Song, changes, harmony, parse, shift

# Steel drums sing the title theme over a 3+3+2 calypso pulse.
CAST_OFF = """
    g4:3 e5 d5:2 b4 c5:4 g4:2 | a4:3 f5 e5:2 c5 d5:4 a4:2 | b4:3 g5 f5:2 e5 d5 b4 g4 | c5:3 e5 g5:2 e5:6 r:2 |
    a5:3 g5 e5:2 g5 a5:4 c6:2 | b5:3 a5 f#5:2 a5 d5:4 e5:2 |"""
CAST_OFF_ASKS = CAST_OFF + "f5:3 e5 d5:2 a4 c5:4 e5:2 | d5:6 r:2 g4:2 a4 b4 d5 |"
CAST_OFF_ANSWERS = CAST_OFF + "f5:3 e5 d5:2 b4 d5 g5 b5 | c6:3* g5:3 e5:2 c5:4 r:4 |"
CAST_OFF_CHORDS = "C69 | Fmaj9 | G13 | C69 | Am9 | D9 | Dm9 | G13sus G13 |"
CAST_OFF_HOME = "C69 | Fmaj9 | G13 | C69 | Am9 | D9 | Dm9 G13 | C69 |"
HARBOR = """
    a5:6~ g5:2 e5:4 c5 | g5:6~ e5:2 b4:4 d5 | f5:4 e5:2 f5 a5:4 b5 | g5:10~ r:2 c5 e5 |
    a5:6~ c6:2 e6:4~ d6 | c6:4 a5 b5:2 a5 f#5:4 | g5:4 b5 c#6 bb5 | a5:6~ f5:2 b5:4 g5 |"""
HARBOR_CHORDS = "Fmaj9 | Em7 | Dm9 G13 | Cmaj9 C9 | Fmaj9 | F#m7b5 B7b9 | Em7 A7b9 | Dm9 G13 |"

# The same eight bars with an ending that climbs into the key a tone higher.
HARBOR_RISING = HARBOR.rsplit("|", 3)[0] + "| g5:4 b5 d6 f#6 | e6:8~ c#6:4 e6 |"
HARBOR_RISING_CHORDS = "Fmaj9 | Em7 | Dm9 G13 | Cmaj9 C9 | Fmaj9 | F#m7b5 B7b9 | Em7 | A13sus A13 |"

# Horn lines that rise under the title theme and the harbor theme.
HORIZON = """
    c5:8> g4:4 c5 | a4:8~ c5:4 f5 | d5:8~ g4:4 b4:2 d5 | e5:12~ c5:4 | e5:8~ c5:4 a4 | f#4:8~ a4:4 d5 |
    d5:8~ a4:4 b4 | c5:4> g4:2! g4! c5:8> |"""
UNDERTOW = """
    c4:8~ f4:4 a4 | b4:12~ g4:4 | a4:8~ g4 | e4:8~ bb4 | a4:8~ c5:4 f5 | e5:8~ d#5 | g4:8~ c#5:4 bb4 | a4:8~ b4:4 d5 |"""
UNDERTOW_RISING = UNDERTOW.rsplit("|", 3)[0] + "| b4:8~ g4:4 f#5 | e5:8~ c#5:4 e5 |"


def octaves(line: str | list[Note], up: int = 0) -> list[Note]:
    """Double a melody an octave below."""
    return [Note(n.start, n.length, tuple(q for p in n.pitches for q in (p + up, p + up - 12)), n.marks)
            for n in (parse(line) if isinstance(line, str) else line)]


def lifted(tune: str | list[Note], chords: Changes, step: int, up: int) -> tuple[list[Note], Changes]:
    """Raise a tune and its chords from `step` onward."""
    notes = [Note(n.start, n.length, tuple(p + up * (n.start >= step) for p in n.pitches), n.marks)
             for n in (parse(tune) if isinstance(tune, str) else tune)]
    spans = tuple((start, length, chord if start < step else
                   Chord((chord.root + up) % 12, tuple((tone + up) % 12 for tone in chord.tones), (chord.bass + up) % 12))
                  for start, length, chord in chords.spans)
    return notes, Changes(spans, chords.steps)


def thunder(part: Part, bar: float, chords: Changes, pattern: str, vel: float = 96, low: int = 38, bars: int = 0) -> None:
    """Beat the chord roots on tuned drums."""
    song = part.song
    for step in range(bars * song.bar or chords.steps):
        hit = pattern[step % len(pattern)]
        if hit in HITS:
            root = low + (chords.at(step).bass - low) % 12
            start = song.tick(bar) + song.steps(step)
            part.strike(start, song.steps(step + 2) - song.steps(step), root, vel * HITS[hit])


def power(chords: Changes) -> Changes:
    """Strip chords to the bass note and its fifth, for low voices."""
    return Changes(tuple((start, length, Chord(chord.bass, (chord.bass, next((chord.bass + fifth) % 12 for fifth in (7, 6, 8, 5, 0)
                                                                            if (chord.bass + fifth) % 12 in chord.tones)), chord.bass))
                         for start, length, chord in chords.spans), chords.steps)


def rush(part: Part, bar: float, beats: float, scale: str, low: int, vel: float = 96, grain: int = 8) -> None:
    """Race up a scale into the downbeat of `bar`, `grain` notes to the beat."""
    song = part.song
    degrees = {note.pitches[0] % 12 for note in parse(scale, 1)}
    count = round(beats * grain)
    pitches = [pitch for pitch in range(low, 128) if pitch % 12 in degrees][:count]
    width = PPQ / grain
    for index, pitch in enumerate(pitches):
        part.strike(song.tick(bar) - round((count - index) * width), round(width * .95), pitch,
                    vel - 26 + 26 * index / count, deep=False)


def holiday() -> Song:
    """Calypso and highlife. The ferry sounds its horn and the band builds to a carnival."""
    s = Song("Cast Off", 112, 144.86)
    steel = s.part("Steel drums", 1, 114, 115, 58, 46, human=3, touch=1.01)
    marimba = s.part("Marimba", 2, 12, 84, 88, 34, human=3)
    kalimba = s.part("Kalimba", 3, 108, 108, 34, 44, human=3)
    taiko = s.part("Great drums", 3, 116, 73, 64, 56, human=3, enters=55.9)
    bass = s.part("Finger bass", 4, 33, 122, 64, 6, lag=3, deep=.85, enters=(0, 48, 64), touch=1.08)
    slap = s.part("Slap bass", 4, 36, 127, 64, 8, human=2, deep=.85, enters=(40, 55.75))
    guitar = s.part("Highlife guitar", 5, 27, 88, 98, 30, 24)
    brass = s.part("Brass section", 6, 61, 68, 74, 44)
    strings = s.part("Strings", 7, 48, 67, 50, 60, human=6)
    flute = s.part("Flute", 8, 73, 86, 42, 50, breath=True)
    horn = s.part("Ship's horn", 9, 58, 69, 64, 90, human=0)
    drums = s.part("Drums", 10, 0, 100, 64, 22, human=3)
    choir = s.part("Choir", 11, 52, 60, 64, 64, human=6)
    timpani = s.part("Timpani", 12, 47, 86, 64, 52)
    trumpet = s.part("Trumpet", 13, 56, 99, 80, 46, breath=True)
    horns = s.part("Horns", 15, 60, 72, 38, 62, breath=True)
    low = s.part("Low brass", 16, 57, 82, 70, 50)
    short = s.part("Short strings", 9, 48, 87, 56, 34, human=3, enters=40)
    bells = s.part("Tubular bells", 14, 14, 77, 84, 66, human=0, enters=40)
    surf = s.part("Surf", 14, 122, 82, 64, 30)

    verse, home, chorus = changes(CAST_OFF_CHORDS), changes(CAST_OFF_HOME), changes(HARBOR_CHORDS)
    finale = changes(CAST_OFF_HOME, up=2)
    walk = "R:3 5 8:2 .:2 8:1 5 3:2 5:2"
    strut = "R:2 .:1 R:1 5:2 8:2 .:2 7:1 8 5:2 a"

    def pulse(bar: float, bars: float, level: float, carnival: bool = False) -> None:
        drums.groove(bar, bars, """
            shaker  : 62 : x-xox-xox-xox-xx
            conga   : 70 : --x---Xx--x---X-
            tumba   : 70 : x-------x--x----
            agogo1  : 58 : x--x----x-x-----
            agogo2  : 54 : ------x-----x-x-
            stick   : 74 : ---x--X----x--X-
            kick    : 92 : X-----x-X-----x-""", level)
        if carnival:
            drums.groove(bar, bars, """
                kick  : 88 : ----X-------X---
                snare : 84 : ---x--X-o--x--XR
                open  : 58 : --x---x---x---x-
                tamb  : 60 : x-x-x-x-x-x-x-xx
                cowbell : 56 : X-x-X-x-X-x-X-xx""", level)

    def fill(bar: float, level: float = 1.0) -> None:
        drums.groove(bar + .5, .5, """
            timbal1 : 104 : xR-xX-X-
            timbal2 : 100 : -----x-X
            snare   : 80 : --x--xRX""", level)
        drums.hit(bar + 1, 0, "crash", 92 * level)

    # Bars 0-7: the horn, the first ripples, then the band one by one.
    for at in (0, 4, 8, 12):
        surf.strike(s.tick(at), 4 * 4 * 380, 60, 70)
    surf.swell(0, 3, 60, 114)
    surf.swell(8, 16, 90, 0)
    horn.play(0, "c2+g2:8> r:2 c2+g2:14> r:8 |", 108, gate=.98)
    # The horns spell the theme's first five notes across the open sea.
    horns.play(0, "r:8 g3:8~ | e4:12~ d4:4 | b3:6~ c4:10~ | r:16 | r:8 a3:8~ | f4:12~ e4:4 | c4:6~ d4:10~ | c5:8~ b4 |", 92, gate=1)
    choir.pad(4, changes("C69 | Fmaj9 | Dm9 | G13sus G13"), 60, 79, 4, 66)
    choir.swell(4, 7.9, 50, 124)
    timpani.play(6, "r:8 d3:8* | g2:16* |", 88)
    timpani.swell(6.5, 7.9, 60, 122)
    ripple = "0-21-2-01-2-13-2"
    kalimba.arp(1, changes("C69 | Fmaj9 | C69"), ripple, 67, 86, vel=70)
    kalimba.arp(4, changes("C69 | Fmaj9 | Dm9 | G13sus G13"), ripple, 67, 86, vel=74)
    marimba.comp(2, changes("Fmaj9 | C69 | C69 | Fmaj9 | Dm9 | G13sus G13"), "x--x--x---x-x---", 55, 74, 2, 74)
    strings.pad(2, changes("Fmaj9 | C69 | C69 | Fmaj9 | Dm9 | G13sus G13"), 55, 76, 3, 50)
    strings.swell(2, 8, 40, 112)
    bass.bass(4, changes("C69 | Fmaj9 | Dm9 | G13sus G13"), walk, 31, 84)
    drums.groove(2, 2, "shaker : 52 : x-xox-xox-xox-xx\nstick : 62 : ---x--X----x--X-")
    pulse(4, 4, .82)
    steel.play(6, "r:8 d5:1 e5 g5 a5 b5:2 d6 | b5:6* g5:2 r:2 g4 a4 b4 |", 88)
    fill(7, .8)

    # Bars 8-23: the theme alone, then with flute and guitar.
    for bar, line, chords, level in ((8, CAST_OFF_ASKS, verse, .9), (16, CAST_OFF_ANSWERS, home, 1.0)):
        steel.play(bar, line, 98)
        kalimba.arp(bar, chords, ripple, 67, 86, vel=60)
        marimba.comp(bar, chords, "x--x--x---x-x---", 55, 74, 2, 66)
        bass.bass(bar, chords, walk + " | " + strut, 31, 90, into="F" if bar == 16 else "")
        pulse(bar, 8, level)
    fill(23)
    flute.play(16, harmony(CAST_OFF_ANSWERS, home), 70)
    guitar.comp(16, home, "--xo--x---xo--x-", 60, 77, 3, 62, gate=.6, strum=7, bars=8)
    strings.pad(16, home, 55, 74, 3, 44)

    # Bars 24-31: the harbor theme.
    trumpet.play(24, HARBOR, 84, gate=.97)
    flute.play(24, shift(HARBOR, 0), 70, gate=.97)
    steel.play(24, """
        r:8 c5:2 e5 a5 g5 | r:8 b4:2 d5 g5 f#5 | r:12 g5:1 a5 b5 d6 | e6:4* r:8 r:4 |
        r:12 e5:1 g5 a5 c6 | r:16 | r:8 e5:1 g5 bb5 c#6 e6:4 | r:8 d6:1 b5 a5 g5 f5 d5 b4 g4 |""", 74)
    guitar.arp(24, chorus, "0-1-2-3-1-2-3-2-", 57, 76, vel=58, gate=2.4)
    strings.pad(24, chorus, 55, 79, 4, 58)
    strings.swell(24, 32, 84, 116)
    marimba.comp(24, chorus, "x--x--x---x-x---", 55, 74, 2, 60)
    bass.bass(24, chorus, "R:6 5:2 R:4 5:2 a", 31, 88)
    pulse(24, 8, .92)

    # Bars 32-39: the theme with brass answers.
    steel.play(32, CAST_OFF_ANSWERS, 102)
    trumpet.play(32, harmony(CAST_OFF_ANSWERS, home, gap=4), 70)
    brass.play(32, """
        r:12 e4+g4+c5:2! e4+g4+c5! | r:12 a4+c5+e5:2! a4+c5+e5! | r:8 f4+b4+d5:2 r f4+b4+d5! r | r:8 g4+c5+e5:3 g4+c5+e5:5 |
        r:12 g4+c5+e5:2! g4+c5+e5! | r:12 f#4+a4+c5:2! f#4+a4+c5! | f4+a4+c5:6 r:2 f4+b4+e5:4 g4+b4+d5 | g4+c5+e5:3> r:13 |""", 88)
    kalimba.arp(32, home, ripple, 67, 86, vel=60)
    marimba.comp(32, home, "x--x--x---x-x---", 55, 74, 2, 70)
    guitar.comp(32, home, "--xo--x---xo--x-", 60, 77, 3, 64, gate=.6, strum=7, bars=8)
    bass.bass(32, home, walk + " | " + strut, 31, 94)
    pulse(32, 7, 1, carnival=True)
    pulse(39, 1, .8)
    drums.hit(39, 0, "crash", 100)

    # Bars 40-47: a street-parade break. Drums call and the crowd replies.
    street = changes("C6 | Bb/C | F/C | C6 | C6 | Bb/C | F/C | G9sus")
    steel.play(40, """
        r:2 g5:1 a5 c6:2 a5 g5:3 e5 g5:2 | r:4 bb5:3 a5 g5:2 f5:4 | r:2 a5:1 bb5 c6:2 a5 f5:3 a5 c6:2 | g5:3 e5 c5:2 g4:4 r |
        r:2 g5:1 a5 c6:2 e6 d6:3 c6 a5:2 | r:4 f6:3 d6 bb5:2 g5:4 | a5:1 bb5 c6 d6 f6:2 c6 a5:3 f5 a5:2 | g5:3 a5 c6:2 d6:8* |""", 96)
    crowd = """
        r:16 | r:8 d5+f5:3 d5+f5:5 | r:16 | r:8 e5+g5:3 c5+e5:5 |
        r:16 | r:8 f5+bb5:3 d5+f5:5 | r:16 | d5+g5:3 d5+g5 e5+a5:2 f5+c6:8 |"""
    choir.play(40, crowd, 100)
    brass.play(44, "r:16 | r:8 f4+bb4+d5:3 d4+f4+bb4:5 | r:16 | f4+g4+c5:3 f4+g4+c5 g4+a4+d5:2 g4+c5+f5:8 |", 82)
    slap.slap(40, street, "T-xTPxT-P-xTHxPa|TxPTxPT-PxTTRxPp|T-xTPxT-PxDTPx5P|TxHTPxRTPxDDPpPa", 31, 104)
    marimba.arp(40, street, "0-120-12-0-1202-", 55, 76, 3, 74)
    drums.groove(40, 8, """
        kick    : 100 : X---X---X---X---
        tumba   : 84 : X--x--X-X--x--X-
        conga   : 86 : -xo-Xo-x-xo-XoXx
        timbal1 : 70 : --x---x---x-x-xR
        agogo1  : 74 : x--x----x-x-----
        agogo2  : 70 : ------x-----x-x-
        shaker  : 66 : xoXoxoXoxoXoxoXo
        clap    : 74 : ----X-------X-X-""", .9)
    drums.groove(44, 4, "snare : 70 : ooXooXooXooXoXRR\ntamb : 66 : x-X-x-X-x-X-x-XX")
    drums.patch(40, 16)
    drums.hit(43, 12, "whistle2", 74, 2)
    fill(47, 1.05)

    # Bars 48-55: the harbor theme opens out, with the last bar turning up a tone.
    lifted = changes(HARBOR_RISING_CHORDS)
    strings.play(48, octaves(HARBOR_RISING), 92, gate=.99)
    choir.pad(48, lifted, 57, 78, 3, 62)
    trumpet.play(48, """
        r:16 | r:8 e4:2 g4 b4 d5 | c5:4~ a4 b4 f4 | e4:4 g4 bb4:2 c5 d5 e5 | c5:12~ r:4 |
        e5:4~ c5 d#5 a4 | b4:8~ d5:4 f#5 | g5:8~ e5:2 c#5 b4 a4 |""", 78)
    kalimba.arp(48, lifted, "0121321012132123", 67, 86, vel=58)
    guitar.arp(48, lifted, "0-1-2-3-1-2-3-2-", 57, 76, vel=58, gate=2.4)
    bass.bass(48, lifted, "R:6 5:2 R:4 5:2 a", 31, 92)
    pulse(48, 7, 1, carnival=True)
    horns.play(48, UNDERTOW_RISING, 90, gate=1)
    short.arp(48, lifted, "0120120120121232", 50, 69, 3, vel=88, gate=.7)
    low.blast(48, lifted, 36, 84)
    thunder(timpani, 48, changes("Fmaj9 | Em7 | Dm9 G13 | Cmaj9 C9 | Fmaj9 | F#m7b5 B7b9"), "X-----x-x-----xx", 84)
    drums.groove(55, 1, "snare : 100 : ooooooxxxxxxXXXX\nkick : 96 : X---X---X-X-X-X-\nsplash : 60 : x-------x-------")
    timpani.play(54, "e3:4 r e3 r | a2:16* |", 92)
    timpani.swell(54, 56, 60, 120)

    # Bars 56-63: everyone, a tone higher.
    top = CAST_OFF + "f5:3 e5 d5:2 b4 d5 g5 b5 | c6:6* r:2 c6:2> a5> g5> e5> |"
    steel.play(56, top, 108, up=2)
    trumpet.play(56, top, 92, up=2)
    flute.play(56, shift(top, 12), 74, up=2)
    brass.play(56, shift(harmony(top, home, 2), 2), 82)
    choir.pad(56, finale, 60, 80, 4, 74)
    strings.play(56, shift("""
        e5:16~ | c6:12~ a5:4 | g5:6~ f5:2 d5:8~ | e5:16~ | c6:16~ | a5:8~ c6 | a5:8~ d6:4 f6 | e6:16~ |""", 2), 84, gate=1)
    marimba.comp(56, finale, "x--x--x---x-x-x-", 57, 76, 2, 74)
    guitar.comp(56, finale, "--xo--x---xo--x-", 60, 78, 3, 66, gate=.6, strum=7, bars=8)
    slap.slap(56, finale, "T==P-xT=P-xTP-5P|T==P-xT=PxT5xTPa|T==P-xT=P-xTP-5P|T==P-xT=P-DxP-tP|"
                          "T==P-xT=P-xTP-5P|T==P-xT=PxT5xTPa|T==P-xT=P-xTP-5P|R=P-R=P-DxDxH=P5", 31, 108, into="Bb")
    # One beat of silence and a thumb, then the whole harbor.
    slap.play(55, "r:12 a1:1/2> a1 a2:1! c#3! e3!> |", 116, gate=.8, shape=.4)
    thunder(taiko, 56, finale, "X-----X-X-----XX", 114, 33)
    thunder(taiko, 64, changes("Bb C | Bb C"), "X-XX-X-XX-XXXXXX", 112, 33)
    taiko.play(66, "d2+a2:4> d2+a2:2 d2+a2:1 d2 d2+a2:8> |", 116)
    rush(strings, 64, 1, "d e f# g a b c#", 69, 96)
    rush(strings, 66, 1.5, "bb c d e f g a", 62, 100)
    pulse(56, 8, 1.06, carnival=True)
    drums.hit(56, 0, "crash crash2", 112)
    drums.hit(60, 0, "crash", 100)
    horns.play(56, HORIZON, 108, up=2, gate=1)
    short.arp(56, finale, "0120120120121232", 52, 71, 3, vel=100, gate=.7)
    short.arp(56, finale, "2102102102101232", 64, 83, 3, vel=92, gate=.7)
    choir.pad(56, power(finale), 48, 62, 2, 78)
    low.blast(56, finale, 38, 100)
    thunder(timpani, 56, finale, "X-----X-X-----xx", 106)
    bells.play(56, "d5:16> | b4 | c#5 | d5 | b4 | g#4 | e5:8 c#5 | d5:16 |", 92)
    drums.groove(56, 8, "tom6 : 116 : X-----X-------XX\nkick2 : 108 : X-----X-X-----X-\nsnare2 : 84 : ooXooXooXooXoXoX\nclap : 88 : ----X-------X---")
    fill(63, 1.1)

    # Bars 64-66: the motto climbs through B flat and C and lands on a D that shakes the pier.
    for part, vel, up in ((steel, 110, 0), (trumpet, 98, 0), (flute, 82, 0), (horns, 108, -12)):
        part.play(64, """bb4:3> f5 d5:2 e5:3> g5:5 | d5:3> bb5 f5:2 g5:3> c6 e6:2 |""", vel, up=up)
    brass.play(64, "f4+bb4+d5:8> g4+c5+e5 | bb4+d5+f5:8> c5+e5+g5 |", 100, gate=1)
    strings.play(64, "bb5+bb6:8~ c6+c7 | d6+d7:8~ e6+e7 |", 96, gate=1)
    choir.play(64, "d5+f5+bb5:8~ e5+g5+c6 | f5+bb5+d6:8~ g5+c6+e6 |", 104, gate=1)
    low.blast(64, changes("Bb C | Bb C"), 34, 112)
    short.arp(64, changes("Bb C | Bb C"), "0120120120120123", 52, 71, 3, vel=104, gate=.7)
    thunder(timpani, 64, changes("Bb C | Bb C"), "X-xxX-xxX-xxXXXX", 110)
    bass.bass(64, changes("Bb C | Bb C"), "R:3 R 5:2 R:3 R 5:2", 31, 104)
    pulse(64, 2, 1.05, carnival=True)
    drums.groove(65, 1, "snare : 108 : ooxxooxxxxxxXXRR")
    drums.hit(64, 0, "crash crash2", 112)
    for part, chord in ((steel, "d5+f#5+a5+d6:16*"), (trumpet, "a5:16~"), (brass, "d4+f#4+a4+d5:16"),
                        (marimba, "d4+a4+d5+f#5:16*"), (guitar, "d4+a4+e5+f#5:16"), (horns, "f#4+a4+d5:16"), (low, "d2+a2+d3:16>"),
                        (strings, "d5+f#5+a5+d6+a6+d7:16"), (choir, "d5+f#5+a5+d6:16"), (bells, "d4+d5:16>"), (bass, "d2:16>")):
        part.play(66, chord, 108, gate=1.1)
    timpani.play(66, "d3+d2:16*", 116)
    drums.hit(66, 0, "crash crash2 kick kick2 tom6 china", 124, 16)
    rush(flute, 48, 1, "f g a b c d e", 72, 90)
    drums.rest(15, 31)
    s.hush(55, 12, 4, slap)
    s.spotlight(32, 40, steel)
    s.spotlight(56, 64, steel, trumpet)
    s.shade((0, .86), (8, .9), (16, .93), (24, .93), (32, .97), (40, 1))
    return s

def montuno(piano: Part, bar: int, chords: Changes, vel: float, bars: int = 0) -> None:
    """Play a two-bar guajeo that locks to the 2-3 clave. Octaves alternate with inner thirds."""
    song = piano.song
    total = bars * 16 or chords.steps
    for start in range(0, total, 32):
        # Every fourth time round the right hand answers in threes.
        hits = (0, 2, 6, 8, 12, 14, 18, 20, 24, 26, 30, 32) if start % 128 == 96 else (0, 4, 6, 10, 14, 18, 22, 26, 30, 32)
        for index, step in enumerate(hits[:-1]):
            at = start + step
            if at >= total:
                break
            chord = chords.at(at + (2 if step % 16 == 14 else 0))
            tones = sorted(60 + (tone - 60) % 12 for tone in chord.tones[:4])
            if index % 2 == 0:
                pitch = tones[(index // 2 + start // 32) % len(tones)]
                pitches = (pitch, pitch + 12)
            else:
                pitches = tuple(tones[1:3])
            begin = song.tick(bar) + song.steps(at)
            length = song.steps(hits[index + 1] - step) * (.86 if step % 16 == 14 else .62)
            for pitch in pitches:
                piano.strike(begin, round(length), pitch, vel + (8 if step in (4, 14, 26) else 0))


FALLING = "Cm9 | G7b9/B | Bb9sus | A7b9 | Abmaj7 | Fm9 |"
MARKET = """
    r:4 g4:2 c5 d5 eb5:4 d5:2 | b4:4 d5:2 f5:6~ r:4 | r:4 ab4:2 c5 d5 f5:4 eb5:2 | c#5:4 e5:2 g5:6~ r:4 |
    r:4 g5:2 g5 eb5 c5:4 bb4:2 | ab4:4 c5:2 eb5:6~ g5:4 | f5:2 ab5 g5 f5:4 d5:2 c5 d5 | b4:4 d5:2 g4:6 r:4 |
    r:4 g5:2 g5 f5 eb5:4 d5:2 | f5:4 d5:2 b4:6~ r:2 g4 | ab4:2 c5 eb5 f5:4 g5:2 f5 eb5 | e5:4 g5:2 bb5:6~ a5:2 g5 |
    c6:4> bb5:2 g5:4 eb5:2 c5 eb5 | ab5:4 g5:2 f5:4 eb5:2 c5 ab4 | d5:2 f5 ab5 g5:4 f5:2 d5 b4 | c5:6 r:2 g4! g4! c5:4> |"""
MARKET_CHORDS = FALLING + "Dm7b5 | G7b9 |" + FALLING + "Dm7b5 G7b9 | Cm69 |"
TERRACE = """
    a5:6~ g5:2 f5:4 e5 | d5:2 e5 f5:4 r:2 b4 d5 f5 | g5:6~ e5:2 b4:4 d5 | c#5:2 e5 g5:4 r:2 bb4 c#5 e5 |
    f5:6~ e5:2 d5:4 c5 | b4:2 db5 f5 ab5:6~ g5:2 f5 | e5:4 d5:2 e5:4 g5:6~ | b5:4> a5:2 g5 e5 d5 c5 g4 |
    a5:6~ c6:2 a5:4 f5 | e5:2 f5 a5:4 r:2 b4 d5 f5 | g5:6~ b5:2 g5:4 e5 | bb5:4 a5:2 g5 e5 c#5 bb4 a4 |
    f5:6~ a5:2 c6:4 b5:2 a5 | g5:2 f5 d5 c5:4 d5:2 f5 a5 | g5:4> e5:2 d5:4 c5:6~ | r:4 b4:2 eb5 g5 b5 r:4 |"""
TERRACE_CHORDS = """Dm9 | G13 | Cmaj9 | A7b9 | Dm9 | Db7#11 | Cmaj9 | C69 |
    Dm9 | G13 | Em7 | A7b9 | Dm9 | G13sus | Cmaj9 | G7alt |"""


def cuban() -> Song:
    """Son montuno. Flute and piano share the tune, and the trumpets wait for the mambo."""
    s = Song("Market Steps", 132, 350.07)
    piano = s.part("Piano", 1, 0, 106, 52, 30, human=4)
    bass = s.part("Upright bass", 2, 32, 122, 64, 10, lag=2, deep=.85, touch=1.22)
    slap = s.part("Slap bass", 16, 36, 127, 70, 14, human=2, deep=.7)
    vibes = s.part("Vibraphone", 3, 11, 97, 88, 46)
    trumpet = s.part("Trumpets", 4, 56, 103, 82, 40, breath=True)
    flute = s.part("Flute", 5, 73, 87, 44, 44, breath=True)
    trombone = s.part("Trombones", 6, 57, 83, 74, 40)
    tres = s.part("Tres", 7, 25, 103, 100, 28)
    taiko = s.part("Great drums", 7, 116, 75, 64, 56, human=3, enters=135)
    coro = s.part("Coro", 8, 53, 79, 64, 56, human=6)
    solo = s.part("Solo piano", 9, 1, 112, 60, 36, human=5)
    drums = s.part("Percussion", 10, 0, 108, 64, 22, human=4)
    strings = s.part("Charanga strings", 11, 48, 88, 40, 54, human=6)

    horns = s.part("Horns", 12, 60, 65, 36, 56, breath=True, enters=70)
    low = s.part("Low brass", 13, 58, 81, 64, 44, enters=70)
    timpani = s.part("Timpani", 14, 47, 89, 64, 50, enters=70)
    short = s.part("Short strings", 15, 48, 83, 44, 34, human=3, enters=70)

    vamp = changes("C9 | C9 | C9 | Gm7/C")
    verse, terrace = changes(MARKET_CHORDS), changes(TERRACE_CHORDS)
    circle = changes("""Cm9 | Fm9 | Bb13 | Ebmaj9 | Abmaj7 | Dm7b5 | G7b9 | Cm6 |
        Cm9 | Cm/Bb | Abmaj7 | Gm7 | Fm9 | Dm7b5 | G7b9 | Cm6""")
    street = changes("Cm9 | F13 | Dm7b5 | G7b9")
    raised = changes("Cm9 | F13 | Dm7b5 | G7b9", up=2)
    turnup = changes("Cm9 | F13 | Dm7b5 | G7b9 |" * 3 + "Cm9 | F13 | Dm7b5 | A7b9")
    tumbao = ".:6 5:6 n:4"
    hammer = "------DTP-xTn=xP|x-T=Px5TP-xTnxPx|----T=P-xDTPn=xP|R=P-R=P-DxPxn=Px"

    marcha = """
        slap    : 92 : ----X-----------|----X-----------
        conga   : 96 : ------------X-X-|------------X-X-
        tumba   : 74 : o-o---o-o-o-----|o-o---X-X-o-----
        maracas : 58 : x-o-x-o-x-o-x-oo|x-o-x-o-x-o-x-oo""".replace("|", "")
    son = marcha + """
        clave   : 82 : ----X---X-------X-----X-----X---
        guiro2  : 62 : x-------x-------
        guiro   : 58 : ----x-x-----x-x-
        kick    : 74 : x-----x-------x-"""
    cascara = marcha + """
        clave   : 78 : ----X---X-------X-----X-----X---
        stick   : 74 : x---X-x---x---X-X---x---X-x---x-
        kick    : 80 : x-----x-------x-
        guiro2  : 58 : x-------x-------
        guiro   : 56 : ----x-x-----x-x-
        bongo1  : 66 : X-o-x-o-X-o-x-o-
        bongo2  : 62 : -------x-------x"""
    bell = marcha + """
        cowbell : 88 : X---x-x-X-x-x-x-X-x-x-x-X---x-x-
        timbal1 : 60 : ------x-----x---------x-------x-
        clave   : 74 : ----X---X-------X-----X-----X---
        guiro2  : 60 : x-------x-------
        guiro   : 58 : ----x-x-----x-x-
        kick    : 90 : X-----x-X-----x-
        tamb    : 52 : ----x--x----x--x
        ride    : 50 : --x---x---x---x-"""

    def fill(bar: int, vel: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "timbal1 : 104 : xXRX", vel)
            drums.hit(bar + 1, 0, "crash", 80 * vel)
            return
        drums.groove(bar, 1, """
            timbal1 : 108 : ------X-xxX-X---
            timbal2 : 104 : ------------xxX-
            snare   : 70 : --------ooxxxxX-""", vel)
        drums.hit(bar + 1, 0, "crash", 94 * vel)

    # Bars 0-23: percussion and piano, bass, then the horns look in.
    drums.groove(0, 8, "clave : 88 : ----X---X-------X-----X-----X---\nmaracas : 60 : x-o-x-o-x-o-x-oo")
    montuno(piano, 0, vamp, 78, 8)
    tres.arp(4, vamp, "--0-1-2---3-2-1-", 60, 76, vel=66, bars=4)
    drums.groove(6, 2, "conga : 80 : ------------X-X-\nslap : 78 : ----X-----------")
    montuno(piano, 8, vamp, 82, 16)
    bass.bass(8, vamp, tumbao, 28, 98, bars=16)
    drums.groove(8, 16, son, .95)
    tres.arp(8, vamp, "--0-1-2---3-2-1-", 60, 76, vel=66, bars=16)
    vibes.play(12, "r:8 e5+g5:2 r g5+bb5:4 | r:16 | r:8 e5+g5:2 r bb5+d6:4 | g5+c6:6 r:10 |", 74)
    hail = """
        r:4 g4:2! c5! e5:4 g5 | bb5:6> a5:2 g5:4 r | r:4 g4:2! c5! e5:4 g5 | d5:2 e5 c5:4> r:8 |
        r:4 g4:2! c5! e5:4 g5 | bb5:6> c6:2 bb5:4 g5:2 e5 | f5:2! r f5! r g5! r bb5! r | c6:4> r:4 g5:2! ab5! g5:4> |"""
    trumpet.play(16, hail, 90)
    trombone.play(16, shift(harmony(hail, vamp, 2), -12), 84)
    fill(23)

    # Bars 24-55: the market theme on flute, then piano octaves with flute above.
    flute.play(24, MARKET, 92)
    montuno(piano, 24, verse, 70)
    bass.bass(24, verse, tumbao, 28, 98)
    drums.groove(24, 16, cascara, .92)
    vibes.comp(24, verse, "x=======----x===", 58, 76, 3, 56)
    tres.arp(32, changes(FALLING + "Dm7b5 G7b9 | Cm69 |"), "--0-1-2---3-2-1-", 60, 76, vel=62)
    solo.play(40, octaves(MARKET), 88)
    flute.play(40, """
        r:16 | r:8 d6:2 f6 d6:4 | r:16 | r:8 e6:2 g6 e6:4 | r:16 | r:8 c6:2 eb6 g6:4 | f6:4~ d6 c6 ab5 | b5:4 d6:2 g5:6 r:4 |
        r:16 | r:8 b5:2 d6 f6:4 | r:16 | r:8 bb5:2 c#6 e6:4 | eb6:4~ c6 ab5 g5 | f5:4 ab5 c6 eb6 | d6:8~ b5 | c6:6 r:10 |""", 76)
    montuno(piano, 40, verse, 62)
    bass.bass(40, verse, tumbao, 28, 100)
    drums.groove(40, 16, cascara)
    strings.pad(40, verse, 55, 74, 3, 50)

    # Bars 56-71: the terrace opens into the major.
    trumpet.play(56, TERRACE, 86, gate=.97)
    vibes.play(56, harmony(TERRACE, terrace), 66)
    montuno(piano, 56, terrace, 74)
    strings.pad(56, terrace, 57, 79, 4, 58)
    strings.swell(56, 72, 82, 116)
    bass.bass(56, terrace, tumbao, 28, 102)
    drums.groove(56, 16, bell, .9)
    flute.play(64, """
        r:8 c6:1 d6 f6 a6 e6:4 | r:16 | r:8 b5:1 d6 e6 g6 d6:4 | r:8 c#6:2 e6 g6 a6 |
        f6:12~ e6:4 | d6:8~ c6 | b5:1 c6 d6 e6 g6:4 e6 d6 | r:16 |""", 74)

    # Bars 72-79: a stop-time break.
    stops = changes("Cm9 | Cm9 | F13 | F13 | Abmaj7 | G7b9 | Cm6 | G7alt")
    stab = "X-----X---------|--------------X-".replace("|", "")
    piano.comp(72, stops, stab, 58, 78, 4, 88, gate=.5, root=True, push=2)
    trombone.comp(72, stops, stab, 52, 67, 3, 82, gate=.5, push=2)
    bass.bass(72, stops, "R:4 .:2 R:4 .:6 | .:14 n:2", 28, 106, gate=.6)
    # The slap bass takes every bar the piano leaves open.
    slap.play(72, """
        r:8 c2:1> c2% c3! g2 bb2! c3! eb3! c3 | r:16 | r:8 f1:1> f1% f2! c2 eb2! f2! a2! g2 | r:16 |
        ab1:1> ab1% ab2! ab1% eb2 g2! ab2! eb2 r:8 | r:16 | r:4 c2:1 c2% c3! eb3! r:8 | r:12 g1:1/2 g1 g2:1! b2! eb3!> |""", 114, gate=.8, shape=.5)
    solo.play(72, """
        r:16 | g5:1 bb5 c6 d6 eb6:2 d6:1 c6 bb5:2 g5 f5:1 eb5 c5:2 | r:16 | a5:1 c6 eb6 d6 c6:2 a5 g5:1 f5 eb5 c5 a4:4 |
        r:8 c5:2 eb5 g5 bb5 | ab5:1 g5 f5 d5 b4:2 d5 f5 ab5 b5 d6 | c6:4> r:4 g5+g6:2! g5+g6! c6+c7:4> | r:4 b4+b5:2 eb5+eb6 g5+g6 b5+b6 r:4 |""", 96)
    drums.groove(72, 8, """
        clave   : 90 : ----X---X-------X-----X-----X---
        maracas : 60 : x-o-x-o-x-o-x-oo
        kick    : 96 : X-----X-----------------------X-
        timbal1 : 84 : ------------------x-xxX-x-X-x---""")
    fill(79)

    # Bars 80-95: coro and trumpet trade over the montuno.
    answer = "r:16 | r:16 | r:2 d5+f5:2! d5+f5! f5+ab5:4 f5+ab5:2! eb5+g5! d5+f5! | d5+f5:4 b4+d5:2! b4+d5! r:6 c5+eb5:2 |"
    montuno(piano, 80, street, 84, 16)
    bass.bass(80, street, tumbao, 28, 104, bars=16)
    drums.groove(80, 16, bell)
    for bar in range(80, 96, 4):
        coro.play(bar, answer, 104)
        trombone.play(bar, shift(answer, -12), 72)
    trumpet.play(80, """
        r:4 g5:2! g5! bb5:4 g5:2 f5 | g5:2 eb5 c5:4 r:8 | r:16 | r:12 g4:1 c5 d5 eb5 |
        g5:6~ f5:2 eb5:2 g5 bb5 c6 | a5:4 g5:2 eb5 c5:4 r | r:16 | r:12 b4:1 d5 f5 ab5 |
        c6:3 bb5 g5:2 bb5:3 g5 eb5:2 | c5:1 d5 eb5 f5 a5:4 g5:2 eb5 c5:4 | r:16 | r:8 g5:1 ab5 b5 d6 f6:4\\ |
        eb6:6~> d6:2 c6:4 bb5:2 g5 | a5:2 c6 eb6:4 d6:2 c6 a5 f5 | r:16 | r:8 g5:2! g5! c6:4> |""", 94)

    # Bars 96-127: piano solo.
    solo.play(96, """
        r:4 g4:2 bb4 c5:3 d5:1 eb5:4 | r:2 eb5:1 f5 ab5:2 g5 f5 eb5 c5:4 | r:4 d5:2 f5 g5:3 f5:1 d5:2 bb4 | g4:4 bb4:2 d5 f5:4 eb5:2 d5 |
        c5:1 d5 eb5 g5 c6:4 bb5:2 g5 eb5 c5 | ab4:2 c5 d5 f5:4 eb5:2 d5 c5 | b4:1 d5 f5 ab5 b5:2 ab5 f5 d5 b4 ab4 | g4:4 r:2 g4+g5 a4+a5 g4+g5 eb4+eb5 c4+c5 |
        r:2 g4+g5! r g4+g5! r g4+g5! bb4+bb5 g4+g5 | r:2 g4+g5! r eb4+eb5! r g4+g5:4 r:2 | r:2 ab4+ab5! r ab4+ab5! r ab4+ab5! c5+c6 ab4+ab5 | g4+g5:4 r:2 f4+f5 d4+d5:4 r |
        ab4:1 c5 eb5 g5 ab5:2 g5:1 ab5 c6:2 ab5 g5:1 f5 eb5 c5 | d5:1 f5 ab5 c6 d6:2 c6:1 d6 f6:2 d6 c6:1 ab5 f5 d5 | b5:2 ab5:1 g5 f5:2 d5:1 b4 ab4:2 b4:1 d5 f5:2 ab5 | g5+c6:3> eb5+g5 c5+eb5:2 r:8 |
        c5+eb5+g5:3 c5+eb5+g5 d5+f5+a5 d5+f5+a5 eb5+g5+bb5:4 | ab5:4 r:2 g5:1 ab5 g5:2 f5 eb5 c5 | bb4+d5+g5:3 bb4+d5+g5 ab4+c5+f5 ab4+c5+f5 g4+bb4+d5:4 | eb5:4 r:2 g5:1 bb5 d6:2 bb5 g5 f5 |
        eb6:3 c6 ab5:2 g5:3 eb5 c5:2 | d5:4/3 f5 ab5 c6 ab5 f5 d5 c5 ab4 f4 ab4 c5 | b4:4/3 d5 f5 ab5 f5 d5 b5 ab5 f5 d6 b5 ab5 | g5:2 eb5 c5 g4:4 r:2 c5+c6 d5+d6 |
        eb5+eb6:6> d5+d6:2 c5+c6:4 g4+g5 | bb4+bb5:6 c5+c6:2 d5+d6:4 r | c5+c6:6> bb4+bb5:2 ab4+ab5:4 eb4+eb5 | d5+d6:4 r:2 g5:1 a5 bb5:2 a5 g5 d5 |
        c5+eb5+ab5:2! r c5+eb5+ab5! r c5+eb5+ab5! r c5+eb5+g5:4 | d5+f5+ab5:2! r d5+f5+ab5! r d5+f5+ab5! r f5+ab5+c6:4 | f5+ab5+b5:2! r f5+ab5+b5! r b5:1 ab5 f5 d5 b4 ab4 f4 d4 | eb4+g4+c5:4> r g5:2!> g5!> c6:4> |""", 98)
    piano.comp(96, circle, "X-----x---x---x---x---x---x---x-", 53, 70, 3, 58, gate=.5, push=2, bars=32)
    bass.bass(96, circle, tumbao, 28, 102, bars=32)
    drums.groove(96, 16, cascara)
    drums.groove(112, 16, bell, .95)
    tres.arp(112, circle, "--0-1-2---3-2-1-", 60, 76, vel=62)
    strings.pad(120, changes("Cm9 | Cm/Bb | Abmaj7 | Gm7 | Fm9 | Dm7b5 | G7b9 | Cm6"), 60, 82, 3, 52)
    fill(127)

    # Bars 128-135: timbales over congas and clave.
    drums.groove(128, 8, marcha + """
        clave   : 90 : ----X---X-------X-----X-----X---
        cowbell : 70 : X---x---X---x---
        kick    : 90 : X---X---X---X---""")
    # Two bars of timbales, two bars of thumb, twice.
    slap.play(130, """
        d2:1> d2% d3! d2% f2 ab2! d2% c3! d3! d2% ab2! f2 d2:1/2 d2 d2:1% c3! d3! |
        g1:1/2 g1 g1:1% g2! f2! g1:1/2 g1 g1:1% ab2! g2! g1:1/2 g1 b1:1 d2! f2! ab2! b2! d3! f3!> | r:16 | r:16 |
        d2:2/3> d2% d3! d2 d2% d3! f2 f2% f3! d2 d2% d3! ab2 ab2% ab3! f2 f2% f3! d3:1! c3! ab2! f2! |
        g1:1> g1% g2! g1% b1 d2! f2! g2! ab2:1/2 ab2 g2 g2 f2 f2 d2 d2 b1:1! d2! f2! g2!> |""", 118, gate=.8, shape=.5)
    drums.groove(128, 2, """
        timbal1 : 108 : X--X--X-xxX---X-X-X-xxxxX---X---
        timbal2 : 104 : ----------X-X-------------X---X-""")
    drums.groove(132, 2, """
        timbal1 : 112 : RRX-RRX-x-X-X-X-RRRRX-X-xxxxX-X-
        timbal2 : 108 : ------X---X---X-------X-X---xxX-
        splash  : 70 : X---------------X---------------""")
    bass.bass(128, street, "R:4 .:2 R:4 .:6 | .:14 n:2", 28, 100, gate=.5, bars=8)

    # The last two bars lean on the dominant so that the mambo has something to land on.
    strings.pad(134, changes("Dm7b5 | G7b9"), 60, 82, 4, 72)
    strings.swell(134, 135.9, 60, 122)

    # Bars 136-151: the mambo stacks up.
    high = """
        r:2 g5! g5! r eb5! r g5:4 | a5:2! g5! r f5:4 eb5:2! c5:4 | r:2 ab5! ab5! r f5! r ab5:4 | g5:2! f5! r d5:4 b4:2! g4:4 |
        r:2 c6! c6! r g5! r bb5:4 | a5:2! c6! r eb6:4> c6:2! a5:4 | r:2 ab5! c6! r d6! r c6:4 | b5:2! d6! r f6:4>\\ r:6 |"""
    growl = """
        c4:4> r:2 c4! eb4! g4:4 r:2 | a3:4> r:2 a3! c4! eb4:4 r:2 | d4:4> r:2 d4! f4! ab4:4 r:2 | g3:4> r:2 g3! b3! d4 f4 r |"""
    for bar in (136, 140, 144, 148):
        trombone.play(bar, growl, 100)
    trumpet.play(144, high, 98)
    trumpet.play(144, harmony(high, changes("Cm9 | F13 | Dm7b5 | G7b9 | Cm9 | F13 | Dm7b5 | G7b9")), 84)
    flute.play(140, "g6:6~ eb6:2 c6:8~ | a5:6~ c6:2 eb6:8~ | f6:6~ d6:2 ab5:8~ | b5:4 d6 f6 g6 |", 84)
    montuno(piano, 136, street, 86, 16)
    bass.bass(136, street, tumbao, 28, 106, bars=16)
    slap.slap(136, street, hammer, 28, 98, bars=16)
    thunder(taiko, 144, street, "X-----X-X---X-xx", 100, 33, bars=8)
    drums.groove(136, 16, bell, 1.04)
    fill(143)

    horns.play(144, "g4:6~ eb4:2 bb4:8~ | a4:6~ c5:2 eb5:8~ | d5:6~ ab4:2 f4:8~ | g4:4 b4 d5 f5 | g5:6~ eb5:2 bb4:8~ | c5:6~ a4:2 eb5:8~ | f5:6~ d5:2 ab4:8~ | b4:4 d5 g5:8> |", 98, gate=1)
    thunder(timpani, 144, street, "X-----X-X-----X-X-----X-X-xxX-xx", 92, bars=8)

    # Bars 152-167: flute solo over strings.
    flute.play(152, """
        r:4 g5:2 bb5 c6:6 r:2 | a5:2 c6 eb6:4 d6:2 c6 a5:4 | ab5:2 c6 d6:1 eb6 f6:2~ eb6 d6 c6 ab5 | b5:2 d6 f6 d6 b5 ab5 g5:4 |
        c6:1 d6 eb6:2 r c6:1 d6 eb6:2 r g6:4 | a6:4 g6:2 eb6 c6 a5 c6:4 | d6:2 f6 ab6:4 f6:2 d6 c6 ab5 | g5:2 b5 d6 f6 g6:6 r:2 |
        g6:3 g6 g6:2 r eb6 g6:4 | a6:3 a6 a6:2 r eb6 c6:4 | ab6:3 ab6 ab6:2 f6:1 eb6 d6 c6 ab5:2 c6 | b5:2 d6 ab5 b5 f5 ab5 d5 f5 |
        eb5:4/3 g5 bb5 d6 bb5 g5 c6 g5 eb5 d6 c6 bb5 | a5:4/3 c6 eb6 g6 eb6 c6 f6 eb6 c6 a5 c6 eb6 | d6:2 ab5 f5 d6 c6 ab5 d5 f5 | g5:2! bb5! c#6! e6! a6:4> r |""", 100)
    strings.comp(152, turnup, "--X-X---X-X---X-X-X---X---X---X-", 60, 79, 3, 80, gate=.55, push=2)
    montuno(piano, 152, turnup, 76, 16)
    bass.bass(152, turnup, tumbao, 28, 104)
    drums.groove(152, 16, cascara, .98)
    drums.patch(168, 16)

    # Bars 168-183: everyone, a tone higher.
    for bar in range(168, 184, 4):
        coro.play(bar, answer, 108, up=2)
        trombone.play(bar, growl, 100, up=2)
    trumpet.play(168, high + high, 100, up=2)
    trumpet.play(168, harmony(high + high, changes("Cm9 | F13 | Dm7b5 | G7b9")), 86, up=2)
    solo.play(168, ("r:16 | r:8 g5+g6:2! g5+g6! eb5+eb6:4 | r:16 | r:8 b5+b6:2! g5+g6! f5+f6:4 |" * 4).rsplit("|", 2)[0] + "| r:16 |", 92, up=2)
    flute.play(176, "g6:16~ | a6:8~ g6:4 eb6 | f6:16~ | d6:4 f6 b5 d6 |" * 2, 88, up=2)
    strings.pad(168, raised, 60, 82, 4, 66, bars=16)
    montuno(piano, 168, raised, 90, 16)
    # A film orchestra has wandered into the square.
    skyline = "g4:6~ eb4:2 bb4:8~ | a4:6~ c5:2 eb5:8~ | d5:6~ ab4:2 f4:8~ | g4:4 b4 d5 f5 | g5:6~ eb5:2 bb4:8~ | c5:6~ a4:2 eb5:8~ | f5:6~ d5:2 ab4:8~ | b4:4 d5 g5:8> |"
    horns.play(168, skyline + skyline.rsplit("|", 2)[0] + "| r:4 g4:3> eb5> d5:2 b4:4> |", 112, up=2, gate=1)
    solo.play(183, "r:4 g4+g5:3> eb5+eb6> d5+d6:2 b4+b5:4> |", 112, up=2)
    short.arp(168, raised, "0-00100-1-012012", 50, 69, 3, vel=98, gate=.6, bars=16)
    short.arp(176, raised, "2-22122-1-210212", 62, 81, 3, vel=92, gate=.6, bars=8)
    low.blast(176, changes("Cm9 | F13 | Dm7b5 | G7b9 | Cm9 | F13 | Dm7b5 | G7b9", up=2), 29, 110, (0, 12, 19), hold=.7)
    thunder(timpani, 168, raised, "X-----X-X-----X-X-----X-X-xxX-xx", 104, bars=16)
    drums.groove(168, 8, "kick2 : 104 : X-----X-----X---")
    drums.groove(176, 8, "tom6 : 112 : ------X-----X-xx\nkick2 : 108 : X-----X-----X---\nsnare : 86 : ooXooXooXooXoXRX\ncrash : 74 : X-------------------------------")
    bass.bass(168, raised, tumbao, 28, 108, bars=16)
    slap.slap(168, raised, hammer, 28, 106, bars=16)
    bass.play(168, "d2:5> r:11 |", 112)
    slap.play(168, "d2:2> r:14 |", 118)
    low.play(168, "d2+a2+d3:12> r:4 |", 112)
    drums.hit(168, 0, "crash crash2 china tom6", 120, 8)
    slap.play(167, "r:12 a1:2/3> bb2! a1 c#3! e3! g3!> |", 118, gate=.8, shape=.4)
    thunder(taiko, 168, raised, "X-----X-----X-XX", 110, 33, bars=16)
    rush(strings, 184, 1, "d e f g a bb c", 67, 100)
    drums.groove(168, 16, bell, 1.08)
    fill(183, 1.1)

    # Bars 184-191: one last look at the theme and a unison finish.
    last = """r:4 g5:2 g5 f5 eb5:4 d5:2 | f5:4 d5:2 b4:6~ r:2 g4 | ab4:2 c5 eb5 f5:4 g5:2 f5 eb5 | e5:4 g5:2 bb5:6~ a5:2 g5 |
        c6:4> bb5:2 g5:4 eb5:2 c5 eb5 | ab5:4 g5:2 f5:4 eb5:2 c5 ab4 | c5:2! r c5! eb5! r f5! f#5! g5! | c6:4>> r:4 g5:2!> g5!> c6:4> |"""
    # The flute slips the title motto, in minor, in front of the last three hits.
    farewell = last.replace("c6:4>> r:4 g5:2!>", "c6:4>> g5:1 eb6 d6 b5 g5:2!>")
    closing = changes("Cm9 | G7b9/B | Bb9sus | A7b9 | Abmaj7 | Fm9 | Cm9 | Cm69", up=2)
    for part, line, vel in ((solo, octaves(last), 98), (flute, shift(farewell, 12), 90), (trumpet, last, 92), (vibes, last, 86)):
        part.play(184, line, vel, up=2)
    horns.play(184, "c5:6~ eb4:2 bb4:8~ | b4:12~ d5:4 | c5:12~ eb5:4 | c#5:12~ e5:4 | eb5:12~ c5:4 | c5:8~ ab4 | c5:2! r c5! eb5! r f5! f#5! g5! | c5:4> r g4:2!> g4!> c5:4> |", 108, up=2, gate=1)
    short.arp(184, closing, "0-00100-1-012012", 50, 69, 3, vel=100, gate=.6, bars=6)
    low.blast(184, changes("Cm9 | G7b9/B | Bb9sus | A7b9 | Abmaj7 | Fm9", up=2), 29, 112, (0, 12, 19), hold=.7)
    thunder(timpani, 184, closing, "X-----X-X-xx----", 108, bars=6)
    timpani.play(190, "c3:2 r c3 eb3 r f3 f#3 g3 | c3:4> g2:1 g2 g2 g2 g2:2> g2> c3:4> |", 118, up=2)
    low.play(190, "c2:2! r c2! eb2! r f2! f#2! g2! | c2:4> r g1:2!> g1!> c2:4> |", 112, up=2)
    trombone.play(190, "c4:2! r c4! eb4! r f4! f#4! g4! | c4:4> r g3:2!> g3!> c4:4> |", 104, up=2)
    montuno(piano, 184, closing, 84, 6)
    piano.play(190, "c3+c4:2! r c3+c4! eb3+eb4! r f3+f4! f#3+f#4! g3+g4! | c3+c4+eb4+g4:4> r g3+g4:2!> g3+g4!> c3+c4+eb4+g4+d5:4> |", 98, up=2)
    bass.bass(184, closing, tumbao, 28, 106, bars=6)
    slap.slap(184, closing, hammer, 28, 106, bars=6)
    slap.play(190, "c2:2! c2:1% c2% c3:2! eb2! eb2:1% eb2% f2:2! f#2! g2! | c2:4> r g1:2!> g1!> c2:4> |", 116, up=2)
    thunder(taiko, 184, closing, "X-----X-X-xx----", 114, 33, bars=6)
    taiko.play(190, "c2:2 r c2 eb2 r f2 f#2 g2 | c2:4> g2:1 g2 g2 g2 g2:2> g2> c2:4> |", 118, up=2)
    bass.play(190, "c2:2! r c2! eb2! r f2! f#2! g2! | c2:4> r g1:2!> g1!> c2:4> |", 110, up=2)
    drums.groove(184, 6, bell, 1.05)
    drums.groove(190, 1, "timbal1 : 104 : X---X-X---X-X-X-\nkick : 100 : X---X-X---X-X-X-\nmaracas : 60 : x-x-x-x-x-x-x-x-")
    drums.groove(191, 1, "timbal1 : 116 : X---xxxxX-X-----\nkick : 108 : X-------X-X-X---\ncrash : 108 : X-----------X---\ntom6 : 112 : X-------X-X-X---")
    for bar in (7, 55, 111, 151, 175):
        fill(bar, short=True)
    s.hush(167, 12, 4, slap)
    s.spotlight(56, 72, trumpet)
    s.spotlight(168, 184, trumpet, coro, depth=.8)
    s.spotlight(184, 190, solo, flute, trumpet)
    s.shade((8, .85), (24, .92), (40, .94), (56, .97), (72, 1), (96, .92), (112, .95), (120, .98), (128, 1), (152, .92), (160, .96), (168, 1))
    return s


def dub() -> Song:
    """Dub reggae. The bass carries the hook and the mixing desk plays the echoes."""
    s = Song("After the Last Boat", 80, 327.0, swing=.56)
    bass = s.part("Dub bass", 1, 35, 122, 64, 4, lag=6, human=3, deep=.95, touch=1.09)
    organ = s.part("Bubble organ", 2, 17, 101, 44, 30, human=3)
    church = s.part("Far organ", 3, 19, 78, 50, 76)
    pan = s.part("Steel drums", 4, 114, 115, 84, 60, touch=1.01)
    ocarina = s.part("Ocarina", 5, 79, 90, 58, 62, 10, breath=True)
    echo = s.part("Ocarina echo", 6, 79, 91, 100, 84, 20)
    horns = s.part("Horns", 7, 60, 84, 72, 50, breath=True)
    skank = s.part("Skank guitar", 8, 28, 95, 88, 36, 10, human=3)
    ghost = s.part("Skank echo", 9, 28, 115, 24, 84, 20, human=2)
    drums = s.part("Drums", 10, 0, 115, 64, 34, lag=2, human=3, touch=1.05)
    trombone = s.part("Trombone", 11, 57, 99, 48, 54, breath=True)
    clav = s.part("Clavinet", 12, 7, 115, 104, 30, human=3, enters=(0, 92), touch=1.16)
    taiko = s.part("Great drums", 12, 116, 91, 64, 70, human=3, enters=75.9)
    piano = s.part("Piano", 13, 0, 90, 36, 40, human=3)
    wind = s.part("Night surf", 14, 122, 77, 64, 40)
    swell = s.part("Reverse cymbal", 15, 119, 90, 64, 60)

    siren = s.part("Dub siren", 14, 80, 78, 30, 96, human=0, enters=20)
    low = s.part("Low brass", 14, 58, 83, 64, 60, enters=75.9)
    choir = s.part("Choir", 16, 52, 72, 64, 80, human=6, enters=76)
    slap = s.part("Slap bass", 16, 36, 127, 80, 90, human=2)
    timpani = s.part("Timpani", 15, 47, 105, 64, 60, enters=76)
    dusk = s.part("Tide", 14, 122, 92, 64, 40, enters=99)

    home = changes("Dm9 | Dm9 | Gm9 | A7b9 Dm")
    still = changes("Dm7 | Dm7 | Gm7 | A7b9 Dm")
    quay = changes("Fmaj9 | C | Fmaj9 | C | Bbmaj7 | C | A7b9 | Dm9")
    hook = """
        d2:3 r d1:2 d2 f2 a2:3 r:1 | c3:3 a2:1 g2:2 f2:4 r c2:2 | g1:3 r g1:2 bb1 d2 f2:3 r:1 | a1:3 r:1 a1:2 c#2 d2:4 r:2 c2 |"""
    # The second time round the bass finds a longer way home.
    pair = hook + hook.replace("a1:3 r:1 a1:2 c#2 d2:4 r:2 c2 |", "a1:3 r:1 c#2:1 e2 g2 e2 d2:3 r:1 f2:2 c2 |")
    tide = """
        f2:3 r f1:2 a1 c2 f2:3 r:1 | c2:3 r c2:2 e2 g2:3 r | f2:3 r f1:2 a1 c2 f2:3 r:1 | c2:3 r:1 g1:2 r:4 c2:2 e2 g2 |
        bb1:3 r bb1:2 d2 f2:3 r | c2:3 r c2:2 e2 g2:3 r | a1:3 r a1:2 c#2 e2 g2:3 r:1 | d2:3 r:1 a2:2 f2 d2:4 r:2 c2 |"""
    onedrop = """
        kick   : 108 : ----X-------X--o
        stick  : 92  : ----X-------X---
        hat    : 72  : x-xox-xox-xox-xo
        open   : 56  : ------x---------
        block1 : 54  : x--x--x---x-x---
        maracas: 48  : --x---x---x---x-"""
    steppers = """
        kick   : 108 : X---X---X---X---
        stick  : 88  : ----X-------X---
        snare  : 74  : ----X--o--o-X---
        hat    : 74  : x-xox-xox-xox-xo
        open   : 62  : --x---x---x---x-
        timbal1: 54  : -------x--x-----
        maracas: 50  : --x---x---x---x-"""

    def rhythm(bar: int, bars: int, chords: Changes, level: float = 1.0, keys: bool = True) -> None:
        skank.comp(bar, chords, "----X-------X-x-", 57, 74, 3, 92 * level, gate=.42, strum=8, bars=bars)
        ghost.comp(bar, chords, "-------x--o----x--o------x--o---", 57, 74, 3, 50 * level, gate=.4, strum=8, bars=bars)
        organ.comp(bar, chords, "--xo--xo--xo--xo", 60, 76, 3, 70 * level, gate=.5, bars=bars)
        if keys:
            piano.comp(bar, chords, "----X-------X---", 55, 72, 4, 66 * level, gate=.4, bars=bars)
            if bar not in (76, 84):
                clav.comp(bar, chords, "o-----x-o---o-x-", 62, 78, 2, 54 * level, gate=.4, bars=bars)

    def throw(bar: float, line: str, vel: float, source: Part = ocarina, target: Part = echo) -> None:
        """Send a phrase to the tape delay, three steps apart."""
        source.play(bar, line, vel)
        for repeat in range(1, 5):
            target.play(bar + repeat * 3 / 16, [Note(n.start, n.length * .8, n.pitches) for n in parse(line)], vel * .6 ** repeat, shape=.6)

    def snare(bar: int) -> None:
        drums.groove(bar, 1, """
            timbal1 : 104 : ----------X-xxX-
            timbal2 : 100 : ------------x-xX
            snare   : 80  : --------x-x-----""")
        drums.hit(bar + 1, 0, "crash", 84)

    # Bars 0-11: a pickup, the empty harbor, then the riddim.
    for at, surf in ((0, wind), (4, wind), (100, dusk), (104, dusk)):
        surf.strike(s.tick(at), 4 * 1530, 60, 66)
    drums.groove(0, 1, "timbal1 : 100 : --------xxX-X---\ntimbal2 : 98 : ------------xxX-\nstick : 90 : ----X-----------")
    bass.play(1, "r:16 | r:8 a1:2 r a1 c2 | c#2:4 r:6 a1:2 c2:4 |", 92)
    drums.groove(1, 3, "stick : 84 : ----X-------X---\nhat : 60 : --x---x---x---x-\nblock1 : 50 : x--x--x---x-x---")
    ghost.comp(1, changes("Dm7 | Gm7 | A7b9"), "----X--x--o--o--", 57, 74, 3, 70, gate=.4, strum=8, bars=3)
    church.pad(0, changes("Dm7 | Dm7 | Gm7 | A7b9"), 57, 74, 3, 48)
    bass.play(4, pair, 104)
    drums.groove(4, 8, onedrop, .94)
    rhythm(4, 4, home, .82, keys=False)
    rhythm(8, 4, home, .92)
    throw(10, "r:12 a5:2 f5 | e5:4 r:12 |", 72)
    snare(11)

    # Bars 12-19: ocarina with tape echo.
    lament = """
        r:4 a4:2 d5 f5:4~ e5:2 d5 | e5:6~ c5:2 a4:8~ | r:4 bb4:2 d5 g5:4~ f5:2 d5 | e5:6~ c#5:2 a4:8~ |
        r:4 a4:2 d5 f5 g5 a5:4~ | c6:3 a5 g5:2 f5:4 d5 | bb5:3 g5 d5:2 f5:4 e5 | e5:4 a4 d5:8~ |"""
    throw(12, lament, 92)
    bass.play(12, pair, 104)
    drums.groove(12, 8, onedrop)
    rhythm(12, 8, home)
    church.pad(16, still, 57, 74, 3, 44)
    snare(19)

    # Bars 20-27: the horns turn to the major side.
    parade = """
        r:4 a4:2 c5 f5:6 r:2 | e5:2! e5 r c5:4 g4:2 e5:4 | a4:6~ r:2 a4 c5 f5:4 | g5:3 e5 d5:2 c5:4 g4 |
        r:4 f4:2 bb4 d5:4 f5 | e5:3 c5 g4:2 c5:8~ | c#5:4 e5:2 g5 f5 e5 c#5:4 | d5:10~ r:6 |"""
    horns.play(20, parade, 96, up=-12 + 12)
    trombone.play(20, harmony(parade, quay, gap=4), 84)
    trombone.play(20, shift(harmony(parade, quay, gap=8), 0), 74)
    bass.play(20, tide, 104)
    drums.groove(20, 8, onedrop)
    rhythm(20, 8, quay)
    snare(27)

    # Bars 28-35: steel and far organ in unison, ocarina answers.
    steps = """
        r:4 d5:2 r a4 r f5 r | e5:2 r d5 r a4 r:6 | r:4 bb4:2 r d5 r g5 r | e5:2 r c#5 r a4 r:6 |
        r:4 d5:2 r f5 r a5 r | c6:2 r a5 r f5 r:6 | r:4 bb5:2 r g5 r d5 r | c#5:2 r e5 r d5:4 r |"""
    pan.play(28, steps, 98)
    church.play(28, steps, 74)
    throw(28, "r:16 | r:10 f5:1 g5 a5:4~ | r:16 | r:10 e5:1 g5 a5:4~ | r:16 | r:10 a5:1 c6 d6:4~ | r:16 | r:16 |", 80)
    bass.play(28, pair, 106)
    drums.groove(28, 8, onedrop)
    rhythm(28, 8, home)

    # Bars 36-43: the desk mutes the band and leaves bass, drums and echoes.
    bass.play(36, pair, 112)
    drums.groove(36, 8, """
        kick   : 112 : ----X-------X--o
        stick  : 96  : ----X-------X---
        hat    : 66  : x-xox-xox-xox-xo
        conga  : 74  : --o--x-x--o-x-xx
        tumba  : 74  : x-------x-------""")
    for bar in (36, 38, 40, 42):
        ghost.comp(bar, changes("Dm9 | Dm9" if bar % 4 == 0 else "Gm9 | A7b9"), "----X--x--o--o--o--o------------", 57, 74, 3, 88, gate=.4, strum=8)
    throw(37, "r:12 a5:4 | r:16 | r:12 e5:4 | r:16 | r:8 f5:2 a5 c6:4 | r:16 | r:4 g5:4 r:8 |", 88)
    horns.play(39, "r:8 e5:2! e5! r:4 | r:16 | r:16 | r:16 | r:4 c#5:2! e5! r:8 |", 96)
    drums.groove(39, 1, "snare : 90 : --------X--o--o-")
    # A slap lick goes to the tape delay as well.
    for bar, lick in ((36, "r:8 d2:1/2> d2 d2:1% d3! c3! a2! f2 d2:2! |"), (38, "r:8 g1:1/2> g1 g1:1% g2! bb2! a2! bb1 g1:2! |"),
                      (40, "r:8 d2:2/3> d2% d3! f2 f2% f3! a2:1! c3! d3:2! |"), (42, "r:8 g1:1/2> g1 g1:1% g2! bb2! a2! g3! bb2! g2 |"),
                      (69, "r:8 d2:1/2> d2 d2:1% d3! f3! d3! c3! a2! r |"),
                      (74, "r:4 g1:2/3> g1% g2! g1 g1% g2! bb2:1! d3! f3! g3!> r:4 |")):
        for repeat in range(5):
            slap.play(bar + repeat * 3 / 16, lick, 116 * .7 ** repeat, gate=.8, shape=.4)
    drums.groove(43, 1, "snare : 90 : ----X--x--o-X-RR\ntimbal1 : 90 : --------X-X-----")
    swell.strike(s.tick(43.25), 1150, 60, 96)

    # Bars 44-51: clavinet and piano answer the horns over steppers drums.
    horns.play(44, parade, 100)
    trombone.play(44, harmony(parade, quay, gap=4), 88)
    pan.play(44, """
        r:16 | r:12 g5:1 c6 e6:2 | r:16 | r:12 c6:1 b5 g5:2 | r:12 f5:1 bb5 d6:2 | r:12 g5:1 c6 e6:2 | r:16 | r:10 a5:1 d6 f6:4* |""", 88)
    bass.play(44, tide, 108)
    drums.groove(44, 8, steppers)
    rhythm(44, 8, quay, 1.05)
    drums.hit(44, 0, "crash", 100)

    # Bars 52-67: trombone solo.
    slide = """
        r:4 d4:2 f4 a4:6~/ g4:2 | f4:3 g4 f4:2 d4:6 r:2 | r:4 g4:2 bb4 d5:6~/ c5:2 | a4:3 c#5 e5:2 d5:6~ r:2 |
        f5:3 d5 a4:2 c5:6~/ a4:2 | g4:2 a4 c5 a4 g4 f4 d4:4~ | bb4:3 d5 f5:2 g5:4~/ f5:2 d5 | c#5:4 bb4:2 a4 d4:6 r:2 |
        a4:2! a4! r d5! r f5:6~/ | e5:3 d5 c5:2 a4:4~ g4:2 a4 | bb4:2 d5 g5:4~/ f5:2 d5 bb4 g4 | a4:3 c#5 e5:2 g5:4~\\ r:4 |
        r:2 a5:6~/ g5:2 f5 e5 d5 | c5:2 d5 f5 d5 c5 a4 g4 f4 | g4:4 bb4 d5:2 f5 g5 bb5 | a5:6~> e5:2 d5:6~ r:2 |"""
    trombone.play(52, slide, 98, up=-12)
    bass.play(52, pair * 2, 106)
    drums.groove(52, 16, onedrop)
    rhythm(52, 16, home, .95)
    church.pad(60, still, 57, 76, 4, 50, bars=8)
    snare(59)

    # Bars 68-75: the second dub, with whole bars of silence for the tails.
    drums.hit(68, 0, "crash kick", 108)
    bass.play(68, "d2:3 r d1:2 d2:8~ | r:16 | r:16 | r:8 a1:2 r c#2 e2 | d2:3 r d1:2 d2 f2 a2:3 r:1 | c3:3 a2:1 g2:2 f2:4 r:6 | r:16 | a1:2 r a1 c#2 e2 g2 a2 c#3 |", 112)
    throw(68, "a5+d6:4 r:12 | r:16 | r:4 f5:2 a5 d6:4 r | r:16 | r:16 | r:8 c6:2 a5 f5:4 | r:16 | r:16 |", 100)
    ghost.comp(68, changes("Dm9 | Dm9 | Gm9 | A7b9"), "X--x--x--o--o--o", 57, 74, 3, 84, gate=.4, strum=8, bars=4)
    drums.groove(69, 3, "stick : 92 : ----X--o--o-----\nhat : 56 : --x---x---x---x-\nblock1 : 60 : x--x--x---x-x---\nblock2 : 54 : -----x--x-----x-")
    drums.groove(72, 2, onedrop)
    drums.groove(74, 2, "timbal1 : 100 : X--x--x--o--o---X-X-xxxxX-X-RRXX\ncuica1 : 60 : ----x--x--------")
    skank.comp(72, changes("Dm9 | Dm9"), "----X-------X-x-", 57, 74, 3, 92, gate=.42, strum=8)
    swell.strike(s.tick(75.25), 1120, 60, 100)
    # Someone has found the siren button.
    for bar, pitch, path in ((35.5, 81, (0, 5) * 4), (42, 74, (0, 7) * 6), (67.5, 81, (0, 5) * 4), (75, 74, (0, 7, 3, 10, 5, 12, 7))):
        siren.glide(bar, pitch, 8 if bar % 1 else 14, path, 84)

    # Bars 76-91: lament and horns together, then the major tune with steel on top.
    throw(76, lament, 98)
    horns.play(76, """
        a4+d5:16~ | a4+c5:16~ | bb4+d5:16~ | a4+c#5:8~ a4+d5 | a4+d5:16~ | f4+c5:16~ | g4+bb4:16~ | g4+c#5:8~ f4+d5 |""", 76)
    pan.play(76, "r:16 | r:8 a5:1 c6 e6 c6 a5:4 | r:16 | r:8 a5:1 d6 f6 a6 f6:4 | r:16 | r:8 f5:1 a5 c6 a5 f5:4 | r:16 | r:8 d6:4* r |", 82)
    bass.play(76, pair, 110)
    drums.groove(76, 8, steppers)
    drums.hit(76, 0, "crash crash2", 104)
    drums.hit(76, 0, "kick2 tom6 china", 120, 8)
    drums.groove(76, 16, "kick2 : 104 : X---X---X---X-x-\ntom6 : 100 : X-----------X-X-")
    rhythm(76, 8, home, 1.05)
    # The harbor answers: organ, choir and low brass on every root.
    church.pad(76, still, 57, 76, 4, 84, bars=8)
    choir.play(76, "d5+f5+a5:16~ | c5+e5+a5:16~ | d5+g5+bb5:16~ | c#5+e5+a5:8~ d5+f5+a5 | f5+a5+d6:16~ | f5+a5+c6:16~ | d5+g5+bb5:16~ | e5+g5+a5:8~ d5+f5+a5 |", 96, gate=1)
    low.blast(76, changes("Dm9 | Dm9 | Gm9 | A7b9 Dm | Dm9 | Dm9 | Gm9 | A7b9 Dm"), 31, 104, (0, 12))
    thunder(timpani, 76, home, "X-----x-X---x-xx", 98, bars=8)
    thunder(taiko, 76, home, "X-------X-----xx", 108, 33, bars=8)
    thunder(taiko, 84, quay, "X---X---X---X-XX", 110, 33)
    snare(83)
    horns.play(84, parade, 102)
    trombone.play(84, harmony(parade, quay, gap=4), 90)
    throw(84, "r:16 | r:16 | c6:4~ a5 g5:8~ | e5:4 g5 c6:8~ | d6:6~ bb5:2 g5:8~ | g5:6~ c6:2 e6:8~ | r:16 | r:8 a5:2 f5 d5:4 |", 84)
    pan.play(84, "f5+a5:2! r:14 | r:12 e5+g5:2! e5+g5! | f5+a5:2! r:14 | r:12 e5+g5:2! e5+g5! |" * 2, 80)
    bass.play(84, tide, 110)
    drums.groove(84, 8, steppers, 1.05)
    rhythm(84, 8, quay, 1.05)
    church.pad(84, quay, 52, 69, 4, 84)
    choir.play(84, "a5:12~ c6:4 | g5:16~ | a5:12~ f5:4 | g5:8~ e5 | f5:8~ d6 | e6:8~ c6 | c#6:12~ e6:4 | f6:8~ d6 |", 92, up=-12, gate=1)
    choir.play(84, "f5:16~ | e5 | f5 | e5 | d5 | g5:8~ e5 | e5:16~ | a5:8~ f5 |", 80, up=-12, gate=1)
    low.blast(84, quay, 31, 112, (0, 12, 19))
    thunder(timpani, 84, quay, "----X-------X-xx", 108)
    choir.pad(84, power(quay), 45, 60, 2, 84)
    snare(91)

    # Bars 92-107: faders down one by one, until the last echo and the tide.
    bass.play(92, pair + hook, 108)
    bass.play(104, "d2:3 r d1:2 d2 f2 a2:3 r:1 | c3:3 a2:1 g2:2 f2:4 r:6 | g1:3 r g1:2 a1:8~ | d1:16~ |", 100)
    drums.groove(92, 8, onedrop)
    drums.groove(100, 4, "kick : 104 : ----X-------X---\nstick : 88 : ----X-------X---\nhat : 56 : x-xox-xox-xox-xo")
    drums.groove(104, 3, "stick : 80 : ----X-------X--o\nhat : 46 : --x---x---x---x-")
    rhythm(92, 4, home)
    rhythm(96, 4, home, .85, keys=False)
    ghost.comp(100, home, "----X--x--o--o--o---------------", 57, 74, 3, 70, gate=.4, strum=8, bars=6)
    pan.play(92, "r:16 | r:4 a5:1 c6 e6:2 d6 r:6 | r:16 | r:16 | r:16 | r:4 c6:1 a5 f5:2 d5 r:6 | r:16 | r:16 |", 80)
    throw(96, "r:4 a4:2 d5 f5:4~ e5:2 d5 | e5:6~ c5:2 a4:8~ | r:16 | r:4 e5:2 c#5 d5:8 |", 84)
    throw(103, "r:12 f5:2 e5 | d5:4 r:12 |", 70)
    horns.play(99, "r:4 c#5:2! e5! r:8 |", 80)
    # The title motto in minor goes out with the tide.
    throw(106, "r:8 a4:3 f5 e5:2 | c#5:2 d5:8~ r:6 |", 84)
    church.pad(100, changes("Dm7 | Dm7 | Gm7 | A7b9 Dm | Dm7 | Dm7 | Gm7 A7b9 | Dm"), 57, 74, 3, 48)
    dusk.swell(100, 107.5, 70, 118)
    skank.comp(107, changes("Dm7"), "X===============", 57, 74, 3, 80, strum=14)
    ghost.comp(107, changes("Dm9"), "---X--x--x--o---", 57, 74, 3, 66, gate=.4, strum=8)
    s.hush(75, 12, 4, siren)
    s.spotlight(76, 92, ocarina)
    s.shade((4, .9), (20, .95), (28, .92), (36, 1), (44, .97), (52, .86), (60, .94), (68, 1))
    return s


FERRY = """
    g4:2 bb4:1 c5 r d5:2 f5:1 d5:2 c5:1 bb4 g4:4 | r:4 f4:1 g4 bb4 c5:3 bb4:2 r:4 |
    g4:2 bb4:1 c5 r d5:2 f5:1 g5:2 f5:1 d5 bb4:4 | c5:2 bb4:1 g4 r:2 bb4:1 c5 eb5:2 d5 c5:4 |
    g5:2 eb5:1 d5 r c5:2 d5:1 eb5:2 d5:1 c5 bb4:4 | a4:3 c5:1 d5:2 f5 e5:1 d5 c5:2 r:4 |
    g5:3 f5:1 eb5:2 c5 bb4:1 c5 d5:2 eb5:4 | r:4 f#5:1! eb5! r c5! bb4:2 ab4:1 c5 f#4:2 r |"""
FERRY_CHORDS = "Gm9 | Ebmaj9 | Gm9 | Ebmaj9 F13 | Cm9 | Dm7 | Cm9 | D7alt |"
SPRAY = """
    d5:6~ c5:1 d5 f5:4 a5 | g5:6~ eb5:2 c5 a4 f#4:2 r | bb4:6~ a4:1 bb4 d5:4 f5 | eb5:6~ c5:2 ab4 c5 g5:2 r |
    f5:6~ d5:1 f5 bb5:4 g5 | bb5:4 g5:2 e5 db5:4 e5:2 r | f5:8~ d5:2 c5 bb4 a4 | g4:4 c5:2 d5 eb5:8~ |"""
SPRAY_CHORDS = "Bbmaj9 | Am7b5 D7b9 | Gm9 | Fm9 Bb13 | Ebmaj9 | Edim7 | Bbmaj9/F | F13sus F13 |"


def anotrian() -> Song:
    """Acid jazz with a heavy swing. Vibes and organ play the riff, and the sax gets the view."""
    s = Song("Morning Ferry", 96, 263.20, swing=.61)
    bass = s.part("Fretless bass", 1, 35, 122, 64, 8, lag=8, human=4, deep=.85, enters=(0, 48, 72, 102), touch=1.07)
    slap = s.part("Slap bass", 1, 36, 127, 64, 10, lag=3, human=2, deep=.7, enters=(40, 56, 88))
    keys = s.part("Electric piano", 2, 4, 91, 46, 40, 40, lag=4)
    organ = s.part("Organ", 3, 18, 101, 84, 34, 20)
    vibes = s.part("Vibraphone", 4, 11, 115, 50, 46, touch=1.04)
    sax = s.part("Alto sax", 5, 65, 99, 70, 46, breath=True)
    wah = s.part("Wah guitar", 6, 28, 115, 100, 24, human=3, enters=(0, 80), touch=1.08)
    taiko = s.part("Great drums", 6, 116, 82, 64, 56, human=3, enters=(71, 95.9))
    solo = s.part("Piano", 7, 0, 115, 58, 38, lag=4, touch=1.05)
    strings = s.part("Strings", 8, 48, 76, 40, 60, human=6)
    brass = s.part("Brass", 9, 61, 91, 78, 40)
    drums = s.part("Drums", 10, 0, 104, 64, 20, lag=5, human=4)
    clav = s.part("Clavinet", 11, 7, 100, 28, 22, human=3)
    flute = s.part("Flute", 12, 73, 72, 36, 50, breath=True, enters=(0, 68))
    stab = s.part("Orchestra hits", 12, 55, 69, 64, 50, human=0, enters=(40, 72))
    synth = s.part("Synth bass", 13, 38, 122, 64, 6, enters=(0, 80), touch=1.1)
    pad = s.part("Warm pad", 14, 89, 92, 90, 60, human=6)

    horns = s.part("Horns", 15, 60, 70, 34, 58, breath=True, enters=70)
    low = s.part("Low brass", 16, 58, 82, 64, 46, enters=70)
    timpani = s.part("Timpani", 13, 47, 105, 64, 54, enters=(70, 95.9))
    choir = s.part("Choir", 14, 52, 68, 64, 68, human=6, enters=68)

    verse, chorus = changes(FERRY_CHORDS), changes(SPRAY_CHORDS)
    vamp = changes("Gm9 | Ebmaj9 | Gm9 | Ebmaj9 F13")
    pocket = """
        kick   : 112 : X-----xX--x--o--|X--o---X--X-----
        snare  : 100 : ----X--o-o--X--o|----X--o-o--X-oo
        stick  : 60  : -------x--x-----|---x------x----x
        hat    : 74  : X-xoX-xoX-xoX-x-|X-xoX-xoX-xoX-xo
        open   : 62  : --------------x-|----------------
        block1 : 50  : ----x-------x---
        tri2   : 46  : x-------------x-
        cabasa : 48  : --x---x---x---x-""".replace("|", "")
    line = """
        g1:3 g1:1 r:2 bb1:2 c2 d2:1 f2 r:2 d2:1 f2 | eb2:3 eb2:1 r:2 bb1:2 c2 eb2:1 g2 r:2 f#1:1 f1 |
        g1:3 g1:1 r:2 f2:2 d2 bb1:1 c2 r:2 d2:1 f2 | eb2:3 eb2:1 r:2 g2:2 f1:3 f1:1 a1:2 c2:1 f#1 |
        c2:3 c2:1 r:2 eb2:2 g2 bb2:1 g2 r:2 eb2:1 c#2 | d2:3 d2:1 r:2 f2:2 a2 c3:1 a2 r:2 f2:1 d2 |
        c2:3 c2:1 r:2 eb2:2 g2 bb2:1 g2 r:2 c2:1 c#2 | d2:3 d2:1 r:2 f#2:2 c2 bb1:1 ab1 r:2 a1:1 f#1 |"""
    glide = "R:3 R:1 .:2 5:2 8 7:1 5 .:2 3:1 a"

    def fill(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "snare : 98 : xXoX\nkick : 98 : X--X", level)
            drums.hit(bar + 1, 0, "crash", 80 * level)
            return
        drums.groove(bar, 1, """
            snare : 100 : --------x-oxX-xX
            tom2  : 92  : ----------x-----
            tom4  : 96  : -------------x--
            kick  : 100 : --------X--x---x""", level)
        drums.hit(bar + 1, 0, "crash", 92 * level)

    # Bars 0-15: drums and keys, then bass, then a tease of the riff.
    drums.groove(0, 4, "hat : 70 : X-xoX-xoX-xoX-xo\nkick : 96 : X-----xX--x-----\nstick : 80 : ----X--o-o--X--o\ntri2 : 50 : x-------------x-")
    pattern = "x==-o-x==-----x-|x===--o-x==---o-".replace("|", "")
    keys.comp(0, vamp, pattern, 55, 74, 4, 78, strum=5)
    keys.comp(4, vamp, pattern, 55, 74, 4, 78, strum=5)
    pad.pad(0, vamp, 58, 77, 3, 46)
    bass.play(4, " | ".join(line.split("|")[:4]), 98)
    drums.groove(4, 12, pocket, .92)
    vibes.play(6, "r:16 | r:8 f5:1 g5 bb5 c6:3 bb5:2 |", 78)
    wah.comp(8, vamp, "--x-o-xo--x-o-xx", 62, 77, 2, 66, gate=.35, bars=8)
    for bar in (8, 12):
        keys.comp(bar, vamp, pattern, 55, 74, 4, 76, strum=5)
        bass.play(bar, " | ".join(line.split("|")[:4]), 100)
    vibes.play(8, FERRY.split("|")[0] + "| r:16 |", 74)
    organ.play(12, "r:16 | r:4 f4:1 g4 bb4 c5:3 bb4:2 r:4 | r:16 | r:4 f5:1! eb5! r c5! eb5:2 d5:1 c5 bb4:2 g4 |", 80)
    fill(15)

    # Bars 16-31: the riff twice, first cool and then with sax and clavinet.
    for bar, level in ((16, .95), (24, 1.0)):
        vibes.play(bar, FERRY, 94)
        organ.play(bar, FERRY, 76)
        keys.comp(bar, verse, pattern, 55, 74, 4, 72, strum=5)
        bass.play(bar, line, 100)
        wah.comp(bar, verse, "--x-o-xo--x-o-xx", 62, 77, 2, 62, gate=.35)
        drums.groove(bar, 8, pocket, level)
    clav.comp(24, verse, "x-o--ox-x--o-xo-", 58, 74, 3, 66, gate=.4)
    synth.play(24, "|".join(line.split("|")[:8]) + "|", 84, gate=1)
    sax.play(24, "r:16 | r:12 g5:1 bb5 c6:2~ | r:16 | r:16 | r:16 | r:12 a5:1 c6 d6:2~ | r:16 | r:8 c6:2 bb5 a5 f#5 |", 78, up=-12)
    brass.play(24, "r:16 | r:16 | r:16 | r:8 f4+c5+eb5:1! r:3 f4+c5+eb5:1! f4+c5+eb5! r:2 | r:16 | r:16 | r:16 | c4+f#4+bb4:1! r c4+f#4+bb4! r:5 eb4+ab4+c5:6 r:2 |", 88)

    # Bars 32-39: the sax tune over strings.
    sax.play(32, SPRAY, 92, gate=.98)
    strings.pad(32, chorus, 57, 79, 4, 60)
    strings.swell(32, 40, 80, 116)
    flute.play(36, "r:8 d6:4~ f6 | e6:6~ db6:2 g6:8~ | f6:4 d6:2 c6 bb5:4 d6 | eb6:8~ g6 |", 72)
    keys.arp(32, chorus, "0-1-2-3-2-1-2-31", 55, 75, vel=68, gate=2.2)
    bass.bass(32, chorus, glide, 28, 98)
    vibes.comp(32, chorus, "x=======x=======", 62, 79, 3, 54)
    drums.groove(32, 8, pocket + "\nride : 60 : x-x-x-x-x-x-x-x-")
    fill(39)

    # Bars 40-47: the riff in block harmony with brass kicks.
    vibes.play(40, FERRY, 96)
    organ.play(40, FERRY, 82)
    sax.play(40, harmony(FERRY, verse), 76)
    brass.play(40, """
        r:14 g4+bb4+d5:2! | r:16 | r:14 g4+bb4+d5:2! | r:8 a4+c5+eb5:3> g4+bb4+d5:1 a4+c5+eb5:4 |
        r:14 g4+bb4+eb5:2! | r:10 a4+c5+f5:2! a4+c5+f5:4 | r:14 g4+bb4+eb5:2! | f#4+bb4+eb5:2! r:6 ab4+c5+f#5:6> r:2 |""", 90)
    keys.comp(40, verse, pattern, 55, 74, 4, 72, strum=5)
    clav.comp(40, verse, "x-o--ox-x--o-xo-", 58, 74, 3, 68, gate=.4)
    wah.comp(40, verse, "--x-o-xo--x-o-xx", 62, 77, 2, 64, gate=.35)
    thumb = "T-xTPxHxP-xTTxPa|TxPTDxP-5-xTRxPp|T-xTPxHxP-xTtxPa|T-PxTTRxP-DTPpta"
    slap.slap(40, verse, thumb, 28, 108)
    synth.bass(40, verse, "R:6 .:2 R:6 .:2", 28, 88)
    stab.play(40, "g4:1!> r:15 | r:10 bb4:1!> r:5 | g4:1!> r:15 | r:16 | c5:1!> r:15 | r:10 d5:1!> r:5 | c5:1!> r:15 | r:16 |", 100)
    drums.patch(40, 16)
    drums.groove(40, 8, pocket + "\nclap : 84 : ----X-------X---", 1.08)

    # Bars 48-63: piano solo.
    solo.play(48, """
        r:4 d5:1 f5 g5 bb5 a5:2 g5:1 f5 d5:2 r | r:2 g5:1 bb5 d6:2 c6:1 bb5 g5:2 f5:1 d5 bb4:4 | r:4 c5:1 c#5 d5 f5 g5:3 f5:1 d5:2 bb4 | g4:1 bb4 d5 f5 eb5:4 r:2 a4:1 c5 eb5 g5 f5 d5 |
        eb5:2 g5:1 bb5 d6:4 c6:2 bb5:1 g5 eb5:2 c5 | a4:1 c5 d5 f5 a5:4 g5:1 f5 d5 c5 a4:4 | c5+eb5:3! c5+eb5:1! r:2 eb5+g5:2! r eb5+g5:2! g5+bb5:4 | f#5:1 eb5 c5 bb4 ab4:2 c5 eb5:1 f#5 ab5 bb5 c6:2 a5 |
        bb5:1 a5 g5 d5 f5:2 d5:1 c5 bb4:2 g4 r:4 | r:2 d5+g5:2! d5+g5! r d5+g5! f5+bb5 d5+g5:4 | r:4 g5:1 bb5 c6 d6 f6:2 d6:1 c6 bb5 g5 f5 d5 | c5:1 d5 eb5 g5 bb5:2 g5 a5:1 c6 eb6 c6 a5 g5 f5 c5 |
        eb5:2/3 g5 bb5 d6 bb5 g5 c6 g5 eb5 d6 bb5 g5 eb6 d6 c6 bb5 a5 g5 f5 eb5 d5 c5 bb4 g4 | a4:2 d5+f5! r d5+f5! d5+a5:4 c5+g5:2 a4+f5 | g5:1 bb5 c6 d6 eb6:2 g6 f6:1 eb6 d6 c6 bb5 a5 g5 f5 | eb5+bb5+d6:2! r eb5+bb5+d6! r d5+f#5+c6:6> r:2 |""", 96)
    for bar in (48, 56):
        keys.comp(bar, verse, "x==-----o-x=----", 52, 69, 3, 58, strum=5)
    bass.play(48, line, 102)
    slap.slap(56, verse, "T-xT-xHxP-xTTx-a|T-PT-xT-5-xT-xPp|T-xT-xPxT-xTHx-a|TxPTxPT-DxRT-xPa", 28, 98)
    synth.bass(56, verse, "R:6 .:2 R:6 .:2", 28, 88)
    drums.groove(48, 8, pocket, .92)
    drums.groove(56, 8, pocket + "\nride : 62 : X-xxX-xxX-xxX-xx")
    organ.pad(56, verse, 60, 78, 3, 52)
    fill(63)

    # Bars 64-71: engines idle. Bass and hand drums talk, and the riff arrives in pieces.
    synth.play(64, "g1:16~ | eb1:16~ | g1:16~ | eb1:8~ f1 |", 84)
    # Eight bars for one thumb: ghost notes, octave pops, double thumbs, then triplet rakes over D7.
    slap.play(64, """
        g1:1> g1% g2! g1% bb1 c2 g1% g2! f2 g1% g2:2/3!> f2 d2 c2:1 bb1 g1% f1 |
        eb2:1> eb2% eb3! bb2 eb2% g2 bb2 eb3! d3 eb2% bb2:1/2 bb2 d3:1! eb2% eb3:2!> g2:1 |
        g1:1/2> g1 g1 g1 g2:1! g1:1/2 g1 bb1:1 g1% bb2! g1% c2:1/2 c2 c2 c2 c3:1! g1% c#2 d2 f2! g2! |
        eb2:1> eb2% eb3! eb2% bb2! eb2 g2 bb2! f1> f1% f2! f1% a1 c2 eb2! f#1 |
        c2:2/3> c2% c3! c2 c2% c3! eb2 eb2% eb3! c2 c2% c3! g2:1/2 g2 g2:1% bb2! c3! g2 eb2 c2% bb1 |
        d2:1> d2% d3! d2% f2 a2! d2% c3! d3:2!> c3:1! a2! f2 d2% c2 a1 |
        c2:1/2> c2 c2:1% c3! bb2! c2:1/2 c2 c2:1% eb3! d3! c2:1/2 c2 c2:1% g3!> f3! eb3! d3! c3! bb2! |
        d2:1/3> a2 d3! d2 a2 d3! d2:1% f#2 c3! d2:1/2 d2 d2:1% eb3! f#3!> d2:1/2 d2 d2 d2 d2:1 d3! eb3! f#3:2!> |""", 118, gate=.8, shape=.5)
    drums.groove(64, 4, "stick : 78 : ----X--o-o--X--o\ncabasa : 58 : x-xox-xox-xox-xo\nconga : 78 : --o--xX---o-x-Xx\ntumba : 76 : x------x--x-----\nkick : 90 : X------x--x-----\nblock1 : 56 : ----x-------x---")
    drums.groove(68, 4, "clap : 84 : ----X-------X---\ncabasa : 60 : x-xox-xox-xox-xo\nconga : 82 : --o--xX---o-x-Xx\ntumba : 80 : x------x--x-----\nkick : 98 : X-----xX--x--o--\nhat : 66 : --x---x---x---x-")
    keys.play(64, "f5+a5+d6:16~ | f5+g5+d6:16~ | f5+a5+d6:16~ | f5+g5+bb5:8~ g5+bb5+eb6 |", 68)
    vibes.play(65, "r:4 f4:1 g4 bb4 c5:3 bb4:2 r:4 | r:16 | r:4 f5:1 g5 bb5 c6:3 bb5:2 r:4 | r:16 | r:4 a5:1 c6 d6 f6:3 d6:2 r:4 |", 84)
    flute.play(68, "g5:6~ bb5:2 d6:8~ | f6:6~ d6:2 a5:8~ | bb5:6~ c6:2 eb6:8~ | f#6:12~ r:4 |", 76)
    drums.groove(71, 1, "snare : 84 : --------ooxxxxXX")
    drums.hit(72, 0, "crash", 100)
    scratch = """
        scratch1 : 104 : ----X-x-----X---|--X---x-X-xx----
        scratch2 : 100 : -----x-X-----xX-|---x-X--x---X-X-""".replace("|", "")
    for bar in (44, 66, 92):
        drums.groove(bar, 2, scratch)

    # Bars 72-79: strings lift the sax tune.
    strings.play(72, octaves(SPRAY, 12), 88, gate=1)
    sax.play(72, "r:16 | r:8 eb5:2 d5 c5:4 | r:8 d5:1 g5 a5 bb5:5~ | r:16 | r:12 bb5:1 d6 f6:2~ | r:16 | r:8 f5:2 a5 c6 d6 | eb6:8~ c6 |", 82, up=-12)
    brass.pad(72, chorus, 55, 74, 3, 62)
    keys.arp(72, chorus, "0-1-2-3-2-1-2-31", 55, 75, vel=70, gate=2.2)
    bass.bass(72, chorus, glide, 28, 104)
    drums.groove(72, 8, pocket + "\nride : 66 : x-x-x-x-x-x-x-x-", 1.03)
    # The view opens: horns, choir and timpani under the strings.
    choir.pad(68, changes("Cm9 | Dm7 | Cm9 | D7alt"), 58, 77, 3, 58)
    choir.swell(68, 71.9, 44, 124)
    timpani.play(71, "d3:12* r:4 |", 104)
    timpani.swell(71, 71.72, 60, 124)
    timpani.control(s.tick(71.95), 11, 114)
    horns.play(72, "d4:12~ f4:4 | eb4:8~ c4:4 f#4 | g4:12~ d4:4 | c4:8~ d4:4 ab4 | g4:8~ bb4 | g4:8~ e4:4 db5 | d5:8~ bb4 | c5:8~ a4:4 c5 |", 102, gate=1)
    choir.pad(72, chorus, 60, 80, 4, 80)
    low.blast(72, chorus, 34, 98, (0, 12))
    thunder(timpani, 72, chorus, "X------X--x-----", 100)
    drums.hit(72, 0, "crash2", 110)
    drums.hit(72, 0, "kick2 china", 118, 8)
    thunder(taiko, 72, chorus, "X------X--X---xX", 108, 33)
    taiko.play(71, "d2:12* r:4 |", 100)
    stab.play(72, "bb4+bb5:2!> r:14 | r:16 | g4+g5:2!> r:14 | r:16 | eb5+eb6:2!> r:14 | r:16 | f5+f6:2!> r:14 | r:16 |", 104)
    rush(strings, 80, 1, "g a bb c d eb f", 67, 96)

    # Bars 80-95: sax solo.
    sax.play(80, """
        r:4 d5:2 f5:1 g5 bb5:4~/ a5:2 g5 | f5:1 g5 bb5 g5 f5:2 d5 bb4:4 r | r:2 g5:1 a5 bb5:2 d6 c6:1 bb5 g5 f5 d5:4 | bb5:3/ g5:1 f5:2 eb5 c5:1 eb5 f5 a5 c6:4~ |
        d6:3/ c6:1 bb5:2 g5 eb5:1 g5 bb5 d6 c6:4~ | a5:2 c6:1 d6 f6:4~ d6:1 c6 a5 f5 d5:4 | eb5:1 f5 g5 bb5 c6 bb5 g5 bb5 d6:2 c6:1 bb5 g5 f5 eb5 c5 | f#5:2^ a5 c6 eb6 d6:1 c6 bb5 ab5 f#5:4 |
        g5:2! g5! r bb5! r g5! bb5 d6 | c6:1 d6 c6 bb5 g5:4 r f5:1 g5 bb5 c6 | d6:6~/ c6:1 d6 f6:4~ d6 | eb6:3 d6:1 c6:2 bb5 c6:1 a5 f5 a5 c6 eb6 g6:2 |
        g6:4~> f6:1 eb6 d6 c6 bb5:2 g5 c6:4 | d6:2 f6:1 e6 d6:2 a5 f5 a5 c6:4 | eb6:1 d6 c6 bb5 d6 c6 bb5 g5 c6 bb5 g5 eb5 g5:4 | f#5:1 a5 c6 eb6 f#6:4~> eb6:2 c6 bb5 a5 |""", 100, up=-12)
    for bar in (80, 88):
        keys.comp(bar, verse, pattern, 55, 74, 4, 72, strum=5)
        wah.comp(bar, verse, "--x-o-xo--x-o-xx", 62, 77, 2, 64, gate=.35)
    bass.play(80, line, 104)
    slap.slap(88, verse, thumb, 28, 106, bars=7)
    synth.play(80, line, 82, gate=1)
    synth.bass(88, verse, "R:6 .:2 R:6 .:2", 28, 90)
    drums.groove(88, 8, "kick2 : 100 : X-----xX--x-----\nclap : 84 : ----X-------X---")
    clav.comp(88, verse, "x-o--ox-x--o-xo-", 58, 74, 3, 68, gate=.4)
    drums.groove(80, 16, pocket, 1.02)
    brass.play(88, "r:14 g4+bb4+d5:2! | r:16 | r:14 g4+bb4+d5:2! | r:8 a4+c5+eb5:3> g4+bb4+d5:1 a4+c5+eb5:4 | r:14 g4+bb4+eb5:2! | r:16 | r:14 g4+bb4+eb5:2! | r:8 ab4+c5+f#5:6> r:2 |", 88)
    strings.pad(88, verse, 60, 80, 3, 54)
    fill(87)

    # Bars 96-103: riff and tune at once, then home.
    vibes.play(96, FERRY.rsplit("|", 3)[0] + "|", 100)
    organ.play(96, FERRY.rsplit("|", 3)[0] + "|", 86)
    strings.play(96, "d6:16~ | bb5:12~ d6:4 | f6:16~ | g6:8~ f6 | eb6:16~ | f6:8~ a6 |", 84, gate=1)
    sax.play(96, "r:14 bb5:1 d6 | f6:6~ d6:2 bb5:8~ | r:14 d6:1 f6 | g6:6~ d6:2 c6:8~ | bb5:6~ c6:2 d6:4 eb6 | f6:4 d6:2 c6 a5:4 r |", 86, up=-12)
    clav.comp(96, verse, "x-o--ox-x--o-xo-", 58, 74, 3, 70, gate=.4, bars=6)
    keys.comp(96, verse, pattern, 55, 74, 4, 76, strum=5, bars=6)
    slap.slap(96, verse, "T-xTPxHTPxTTDxPa|TxPTDxPT5xDTRxPp|TxRTPxRTPxDDPpPa", 28, 112, bars=6)
    slap.play(95, "d2:1> d2% d3! d2% f#2 a2% c3! d3! d2:1/2> d2 d2:1% d3! f#2:1/2 f#2 a2:1! c3! eb3! f#3!> |", 120, gate=.8, shape=.4)
    thunder(taiko, 96, verse, "X------X--X---XX", 114, 33, bars=6)
    stab.play(96, "g4+g5:1!> r:9 bb4:1!> r c5:2!> r | g4+g5:1!> r:15 | g4+g5:1!> r:9 bb4:1!> r c5:2!> r | g4+g5:1!> r:7 a4+a5:1!> r:7 | c5+c6:1!> r:15 | d5+d6:1!> r:9 d5+d6:2!> r:4 |", 108)
    brass.play(96, "r:14 g4+bb4+d5:2! | r:16 | r:14 g4+bb4+d5:2! | r:8 a4+c5+eb5:3> g4+bb4+d5:1 a4+c5+eb5:4 | r:14 g4+bb4+eb5:2! | r:10 a4+c5+f5:2! a4+c5+f5:4 |", 92)
    drums.groove(96, 6, pocket + "\nclap : 96 : ----X-------X---\nkick2 : 112 : X------X--X-----\ntom6 : 108 : X-------------XX", 1.1)
    drums.hit(96, 0, "crash crash2 china", 118)
    horns.play(96, "d4:16~ | eb4:12~ g4:4 | f4:8~ bb4 | a4:8~ c5 | eb5:12~ c5:4 | d5:8~ a4 |", 104, gate=1)
    choir.pad(96, changes("Gm7 | Ebmaj7 | Gm7 | Ebmaj7 F13 | Cm7 | Dm7"), 60, 80, 4, 80)
    choir.pad(96, power(changes("Gm7 | Ebmaj7 | Gm7 | Ebmaj7 F13 | Cm7 | Dm7")), 46, 60, 2, 84)
    low.blast(96, changes("Gm9 | Ebmaj9 | Gm9 | Ebmaj9 F13 | Cm9 | Dm7"), 31, 110, (0, 12, 19))
    thunder(timpani, 96, changes("Gm9 | Ebmaj9 | Gm9 | Ebmaj9 F13 | Cm9 | Dm7"), "X------X--X-----", 108)
    unison = "g4:2 bb4:1 c5 r d5:2 f5:1 d5:2 c5:1 bb4 g4:1! f4! r g4!> | r:4 a5:4~ "
    for part, up, vel in ((vibes, 0, 102), (organ, 0, 90), (sax, 0, 92), (solo, 12, 96), (brass, 0, 88), (bass, -24, 112)):
        part.play(102, unison + ("bb5:8~ |" if part is not bass else "g3:8 |"), vel, up=up)
    drums.groove(102, 1, "kick : 112 : X-xx-X-xX-xxXX-X\nsnare : 90 : ----o--o--o-oo-X\nhat : 70 : x-x-x-x-x-x-x-x-")
    vibes.play(104, "r:2 d6:3 bb6 a6:2 f#6 g6:4 |", 88)
    keys.play(103, "r:4 c5+eb5+g5:4 g4+d5+f5+bb5:8 |", 86, gate=1.3)
    choir.play(103, "r:8 d5+f5+bb5:8 |", 96, gate=1.2)
    horns.play(103, "r:4 a4:4 bb4:8 |", 104, gate=1.1)
    low.play(103, "r:4 f1+f2:4> g1+g2:8> |", 112)
    timpani.play(103, "r:4 f2:4 g2:8* |", 112)
    drums.hit(103, 4, "snare kick", 110)
    drums.hit(103, 8, "crash crash2 kick kick2 china", 122, 8)
    taiko.play(103, "r:4 f2:4> g2+d2:8> |", 118)
    for bar in (7, 23, 31, 47, 55, 79):
        fill(bar, short=True)
    s.hush(71, 12, 4, slap)
    s.hush(95, 8, 8, slap)
    s.spotlight(40, 48, vibes)
    s.spotlight(96, 102, vibes, organ, depth=.8)
    s.shade((0, .86), (8, .88), (24, .94), (32, .93), (40, 1), (48, .92), (56, .94), (64, 1), (80, .9), (88, .97), (96, 1))
    return s


GLASS = """
    r:4 c5:4~ e5:2 g5:6~ | f5:2 e5 d5:12~ | r:4 b4 d5:2 g5:6~ | e5:2 d5 c5:4~ b4 g4 |
    a4:6~ c5:2 f5:4 e5 | e5:6~ d5:2 c5:4 a4 | b4:6~ c5:2 d5 e5:6~ | g5:4 f5:2 e5 c5:4 g#4 |
    r:4 c5:4~ e5:2 g5:6~ | f5:2 e5 d5:12~ | r:4 b4 d5:2 g5:6~ | e5:2 d5 c5:4~ b4 g4 |
    a5:6~ g5:2 f5:4 e5 | d5:4 e5:2 f5 a5:4 c6 | b5:10~ g5:2 e5 d5 | e5:16~ |"""
GLASS_CHORDS = """Fmaj9 | G6 | Em7 | Am9 | Dm9 | G13sus | Cmaj9 | E7alt |
    Fmaj9 | G6 | Em7 | Am9 | Dm9 | G13sus | Cmaj9 | Am9 |"""
DEPTHS = """
    g5:6~ eb5:2 d5:8~ | f5:6~ d5:2 bb4:4 a4 | c5:4 e5:2 g5:10~ | d5:6~ b4:2 g4:8~ |
    a4:3 c5 f5:2 e5:8~ | d5:3 f5 a5:2 c6:8~ | b5:6~ g5:2 e5:4 d5 | c5:6~ b4:2 g#4:8~ |"""
DEPTHS_CHORDS = "Abmaj7#11 | Gm9 | Fmaj9 | Em7 | Dm9 | G13sus | Cmaj9 | E7alt |"


def floatin() -> Song:
    """Deep house at the waterline. It surfaces slowly, dives once and comes up in full light."""
    s = Song("Glasswater", 103, 396.11, swing=.54)
    keys = s.part("Electric piano", 1, 4, 90, 50, 44, 50)
    box = s.part("Music box", 2, 10, 110, 92, 60)
    sweep = s.part("Sweep pad", 3, 95, 76, 64, 70, human=6)
    mute = s.part("Muted guitar", 4, 28, 104, 96, 30, human=3, enters=(0, 88, 152))
    taiko = s.part("Great drums", 4, 116, 78, 64, 60, human=3, enters=135.9)
    whale = s.part("Whale", 4, 54, 102, 40, 120, 30, human=0, enters=72)
    bass = s.part("Upright bass", 5, 32, 121, 64, 8, human=3, deep=.8, enters=(0, 64, 120), touch=1.12)
    slap = s.part("Slap bass", 5, 36, 127, 64, 10, human=2, deep=.7, enters=(56, 112))
    strings = s.part("Strings", 6, 49, 76, 44, 64, human=6)
    ocarina = s.part("Ocarina", 7, 79, 85, 60, 60, breath=True)
    piano = s.part("Piano", 8, 0, 116, 70, 44, touch=1.02)
    harp = s.part("Harp", 9, 46, 86, 32, 56, enters=(0, 152))
    drop = s.part("Sub bass at full light", 9, 39, 103, 64, 0, human=0, enters=135.75)
    drums = s.part("Drums", 10, 0, 93, 64, 18, human=2)
    choir = s.part("Choir", 11, 52, 67, 72, 66, human=6)
    cello = s.part("Cello", 12, 42, 89, 54, 54, breath=True)
    pad = s.part("Warm pad", 13, 89, 88, 80, 64, human=6)
    sea = s.part("Water", 14, 122, 69, 64, 40)
    crash = s.part("Reverse cymbal", 15, 119, 93, 64, 60)

    horns = s.part("Horns", 16, 60, 73, 36, 62, breath=True, enters=(104, 132))
    sub = s.part("Sub bass", 16, 39, 117, 64, 0, human=0, enters=(0, 112))
    low = s.part("Low brass", 2, 58, 88, 70, 50, enters=103)
    short = s.part("Short strings", 3, 48, 91, 46, 36, human=3, enters=103)
    timpani = s.part("Timpani", 14, 47, 108, 64, 56, enters=103)
    church = s.part("Church organ", 13, 19, 73, 64, 72, enters=104)
    box2 = s.part("Music box at dusk", 2, 10, 108, 92, 60, enters=152.4)
    pad2 = s.part("Warm pad at dusk", 13, 89, 75, 80, 64, lag=48, human=6, enters=152.03)
    sea2 = s.part("Water at dusk", 14, 122, 71, 64, 40, enters=159.9)

    tide = changes("Am9 | Fmaj9 | Am9 | Fmaj9")
    verse, half = changes(GLASS_CHORDS), changes(GLASS_CHORDS.rsplit("\n", 1)[0])
    answer, depths = changes(GLASS_CHORDS.rsplit("\n", 1)[1]), changes(DEPTHS_CHORDS)
    house = """
        kick   : 112 : X---X---X---X---|X---X---X---X-x-
        clap   : 84  : ----X-------X---
        open   : 74  : --x---x---x---x-
        hat    : 66  : xo-oxo-oxo-oxo-x
        shaker : 52  : xoxoxoxoxoxoxoxo
        block1 : 48  : ---x--x----x--x-|---x--x--x---x--
        conga  : 54  : ------x----x--x-""".replace("|", "")
    broken = """
        kick   : 110 : X--x--X---xX--x-|X--x--X-x--X----
        snare  : 92  : ----X--o-o--X--o
        hat    : 68  : xx-oxx-oxx-oxx-o
        open   : 66  : --x---x---x---x-
        ride   : 52  : x---x---x---x---
        block2 : 50  : --x--x--x-x-----""".replace("|", "")
    lick = "R:1 .:1 R:1 8:1 .:2 5:1 8:1 .:1 R:1 .:1 5:1 8:1 .:1 8:1 a:1"
    pump = "R:3 .:3 R:2 .:2 5:2 8:1 8:1 5:2"
    figure = "x=--x=-x--x=-x--|--x=-x=---x=x=--".replace("|", "")
    answering = "x===--x=x===--x-x===--x=--x=x=--"
    ripple = "0-23-12-30-21-32"

    # The sub ducks under every kick, as a side-chained compressor would make it.
    pumping = "R:1 .:1 R:2 R:1 .:1 R:2 R:1 .:1 R:2 R:1 .:1 R:1 .:1"
    heave = ".:2 R:2 .:2 R:2 .:2 R:2 .:2 R:1 .:1"

    def lift(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            crash.strike(s.tick(bar + .2), 1200, 60, 84 * level)
            drums.groove(bar + .75, .25, "clap : 84 : x-xX\nsnare : 84 : -xXX\ntom3 : 88 : x--X", level)
            drums.hit(bar + 1, 0, "crash", 84 * level)
            return
        drums.groove(bar, 1, "snare : 78 : --o-o-ooxxxxXXXX\ntom3 : 80 : --------x--x--x-", level)
        crash.strike(s.tick(bar + .2), 1200, 60, 90 * level)
        drums.hit(bar + 1, 0, "crash", 92 * level)

    # Bars 0-23: water, a two-chord tide, a pulse, the bass.
    for bar, water in ((0, sea), (4, sea), (160, sea2), (164, sea2), (167, sea2)):
        water.strike(s.tick(bar), 4 * 1500, 60, 70)
    pad.pad(0, tide, 57, 76, 4, 58, bars=16)
    pad.swell(0, 6, 30, 112)
    keys.comp(1, changes("Fmaj9 | Am9 | Fmaj9 | Am9 | Fmaj9 | Am9 | Fmaj9"), figure[16:] + figure[:16], 57, 76, 4, 70, strum=5)
    keys.comp(8, tide, figure, 57, 76, 4, 74, strum=5, bars=16)
    box.play(4, "r:8 b5:2 e6 g6:4 | r:16 | r:8 c6:2 e6 b6:4 | r:16 | r:8 b5:2 e6 g6:4 | r:16 | r:4 e6:2 d6 b5 g5 e5:4 | r:16 |", 70)
    drums.groove(4, 4, "hat : 56 : xo-oxo-oxo-oxo-x\nshaker : 46 : xoxoxoxoxoxoxoxo")
    drums.groove(8, 8, "kick : 100 : X---X---X---X---\nhat : 62 : xo-oxo-oxo-oxo-x\nshaker : 50 : xoxoxoxoxoxoxoxo\nblock1 : 46 : ---x--x----x--x-")
    mute.arp(12, tide, "00-0-0-010-0-01-", 57, 74, 3, vel=70, gate=.7, bars=12)
    drums.groove(16, 8, house, .92)
    bass.bass(16, tide, lick, 28, 98, bars=8)
    strings.pad(16, tide, 60, 79, 3, 50, bars=8)
    strings.swell(16, 24, 50, 112)
    harp.arp(20, tide, ripple, 65, 84, vel=64, gate=3)
    lift(23)

    # Bars 24-39: ocarina.
    def bed(bar: int, chords: Changes, level: float = 1.0, stab: str = figure) -> None:
        keys.comp(bar, chords, stab, 57, 76, 4, 72 * level, strum=5)
        if bar != 136:
            mute.arp(bar, chords, "00-0-0-010-0-01-", 57, 74, 3, vel=66 * level, gate=.7)
        if bar not in (56, 112):
            bass.bass(bar, chords, lick + " | " + pump, 28, 100 * level)
        else:
            slap.slap(bar, chords, "T-xTPx-5TxP-xTPa|TxP-DxT-PxTTHxPp|T-xTPx-5TxPTxPxa|T-PxTxP-DxTPRxPa", 28, 102 * level, bars=8 if bar == 56 else 7)
            bass.bass(bar + 8, chords, lick + " | " + pump, 28, 100 * level, bars=8)
        if bar != 136:
            sub.bass(bar, chords, heave, 26, 96 * level, gate=1)

    ocarina.play(24, GLASS, 92, gate=.98)
    bed(24, verse)
    pad.pad(24, verse, 57, 76, 3, 50)
    drums.groove(24, 16, house)
    harp.arp(32, answer, ripple, 65, 84, vel=60, gate=3)

    # Bars 40-47: cello theme in the deep key.
    cello.play(40, shift(DEPTHS, -12), 96, gate=1)
    box.play(40, """
        r:8 d6:2 g6 eb6:4 | r:8 d6:2 f6 a6:4 | r:8 e6:2 g6 c7:4 | r:8 d6:2 g6 b6:4 |
        r:8 e6:2 f6 a6:4 | r:8 f6:2 a6 c7:4 | r:8 d6:2 e6 g6:4 | r:8 g#5:2 c6 e6:4 |""", 72)
    strings.pad(40, depths, 58, 79, 4, 58)
    keys.comp(40, depths, figure, 57, 76, 4, 68, strum=5)
    bass.bass(40, depths, pump, 28, 100)
    sub.bass(40, depths, "R:8 .:2 R:6", 26, 96, gate=1)
    drums.groove(40, 8, broken, .94)
    lift(47)

    # Bars 48-71: piano states the theme and then improvises.
    piano.play(48, octaves(GLASS.rsplit("\n", 1)[0].strip(), 12), 84, gate=1)
    ocarina.play(48, "r:16 | r:8 g5:2 b5 d6:4~ | r:16 | r:8 e5:2 g5 c6:4~ | r:16 | r:8 a5:2 c6 e6:4~ | r:16 | r:16 |", 74)
    bed(48, half)
    drums.groove(48, 8, house)
    pad.pad(48, half, 57, 76, 3, 50)
    piano.play(56, """
        r:4 e5:1 g5 a5 c6 b5:2 g5 e5:4 | r:2 d5:1 e5 g5:2 b5 a5:1 g5 e5 d5 b4:4 | g5+b5:3! g5+b5:1! r:2 g5+d6:2! r g5+b5! e5+g5:4 | c6:1 b5 g5 e5 g5:2 c5 e5:1 g5 b5 d6 c6:4 |
        a5:2 c6:1 e6 f6:2 e6:1 c6 a5:2 f5 e5:1 f5 a5 c6 | e6:3 d6 c6:2 a5:3 g5 f5:2 | e5:1 g5 b5 d6 e6:2 g6 d6:1 b5 g5 e5 d5:4 | g#5:1 c6 e6 g6 f6:2 e6 c6:1 g#5 g5 e5 c5:4 |
        c6+e6:2! r c6+e6! c6+e6! r c6+g6! r a5+e6 | b5+d6:2! r b5+d6! b5+d6! r b5+e6! r:4 | r:2 g5:1 b5 d6 e6 g6:2 f#6:1 e6 d6 b5 a5 g5 e5 d5 | e5:1 g5 c6 e6 b5 e6 g5 c6 e5 b5 d5 g5 c5:4 |
        f5:4/3 a5 c6 e6 c6 a5 f6 c6 a5 e6 c6 a5 | f5:4/3 a5 c6 d6 a5 f5 e6 c6 a5 f6 d6 a5 | g5+b5+d6:4 e5+g5+c6 d5+g5+b5 c5+e5+g5 | a5:1 b5 c6 e6 g6:4 e6:2 c6 b5 g5 |""", 92)
    bed(56, verse, .96, answering)
    drums.groove(56, 8, broken)
    drums.groove(64, 8, house, 1.02)
    strings.pad(64, answer, 60, 81, 3, 54)
    choir.pad(64, answer, 60, 76, 3, 50)

    # Bars 72-79: the dive. No drums, only harp, choir and a distant ocarina.
    drums.hit(72, 0, "crash kick", 100, 8)
    sub.glide(72, 43, 30, (1, -11, -11, -11, -12, -12, -12), 112)
    deep = changes("Ab6 | Gm7 | F6 | Em7 | Dm7 | G9sus | Cadd9 | E7")
    harp.arp(72, deep, "0123432101234321", 55, 72, vel=68, gate=4)
    choir.pad(72, deep, 57, 77, 4, 66)
    sweep.pad(72, deep, 55, 74, 3, 58)
    ocarina.play(74, "r:8 g5:2 b5 e6:4~ | d6:12~ r:4 | r:8 a5:2 c6 f6:4~ | e6:12~ r:4 | r:4 b5 d6 g6 | g#5:12~ r:4 |", 80)
    cello.play(72, "ab2:16~ | g2:16~ | f2:16~ | e2:16~ | d2:16~ | g2:16~ | c2:16~ | e2:16~ |", 84, gate=1)
    sea.strike(s.tick(72), 8 * 1500, 60, 78)
    # A whale sings back from below.
    for bar, pitch, steps, path in ((72.25, 60, 11, (0, 3, 8, 8, 5)), (73.4, 62, 9, (0, -4, 3, 0)), (75.1, 59, 13, (0, 3, 8, 5, 5, 0)),
                                    (77.1, 55, 13, (0, 5, 10, 7, 7, 5)), (79, 59, 12, (0, 5, 3, -3))):
        whale.glide(bar, pitch, steps, path, 92, tail=288)

    # Bars 80-103: the piano alone, then the floor rebuilds under the theme.
    piano.play(80, octaves(GLASS.rsplit("\n", 1)[0].strip()), 76, gate=1)
    piano.play(80, "f3+c4+a4:16 | g3+d4+b4:16 | e3+b3+g4:16 | a3+e4+c5:16 | d3+a3+f4:16 | g3+d4+c5:16 | c3+g3+e4:16 | e3+g#3+d4:16 |", 62, gate=1.05, strum=20)
    drums.groove(84, 4, "hat : 52 : xo-oxo-oxo-oxo-x\nkick : 76 : X---------------\nstick : 58 : ----x-------x---")
    strings.pad(84, changes("Dm9 | G13sus | Cmaj9 | E7alt"), 60, 79, 3, 48)
    strings.swell(80, 88, 60, 116)
    lift(87)
    ocarina.play(88, GLASS, 94, gate=.98)
    cello.play(88, """
        f3:12~ g3:4 | b3:16~ | g3:12~ b3:4 | c4:8~ b3:4 g3 | f3:8~ a3 | c4:12~ a3:4 | g3:16~ | g#3:8~ e4 |
        a3:12~ c4:4 | b3:8~ d4 | g3:8~ b3 | c4:12~ e4:4 | f4:8~ d4 | c4:8~ f4 | e4:12~ g4:4 | a4:16~ |""", 82, gate=1)
    bed(88, verse)
    drums.patch(88, 25)
    drums.groove(88, 16, house)
    harp.arp(96, answer, ripple, 65, 84, vel=62, gate=3)
    pad.pad(88, verse, 57, 76, 3, 50, bars=15)

    # Bars 104-111: the deep theme on strings, broken beat.
    strings.play(104, octaves(DEPTHS, 12), 90, gate=1)
    choir.pad(104, depths, 57, 77, 4, 62)
    keys.comp(104, depths, figure, 57, 76, 4, 74, strum=5)
    horns.play(104, "eb4:8~ g4:4 c5 | bb4:12~ d5:4 | c5:8~ a4:4 f4 | g4:12~ b4:4 | d5:8~ a4:4 f4 | c5:8~ f5 | e5:12~ d5:4 | c5:8~ b4 |", 98, gate=1)
    low.blast(104, depths, 29, 92, (0, 12))
    church.pad(104, depths, 57, 77, 4, 66)
    thunder(timpani, 104, depths, "X-----x-x-------", 92)
    harp.arp(104, depths, "0123432101234321", 60, 79, vel=62, gate=2.4)
    bass.bass(104, depths, pump, 28, 104)
    drums.groove(104, 8, broken, 1.04)

    # Bars 112-135: ocarina solo, first loose and then climbing over the full floor.
    ocarina.play(112, """
        r:4 e5:2 g5 c6:4~ b5:2 a5 | g5:3 b5 d6:2 b5:4~ g5 | r:2 g5:1 a5 b5:2 d6 e6:4~ d6:2 b5 | c6:3 b5 g5:2 e5:4~ r |
        f5:1 a5 c6 e6 d6:4~ c6:2 a5 f5:4 | a5:3 c6 d6:2 f6:4~ e6:2 d6 | e6:3 d6 b5:2 g5:4~ b5:2 d6 | c6:4 b5:2 g#5 e5:4 r |
        c6:3 a5 e6:2 c6:3 g5 a5:2 | b5:3 d6 g6:2 e6:4~ d6 | b5:1 d6 e6 g6 e6 d6 b5 g5 a5 b5 d6 b5 g5:4 | e6:6~ c6:2 b5:4 g5 |
        f6:4~ e6:2 c6 a5 c6 f6:4 | e6:3 d6 c6:2 a5 c6 d6 f6 | g6:6~ e6:2 d6:4 b5 | c6:6~ b5:2 a5:8~ |""", 96)
    bed(112, verse, stab=answering)
    drums.groove(112, 8, broken, .98)
    drums.groove(120, 8, house, 1.05)
    strings.pad(120, answer, 60, 81, 4, 58)
    lift(119)
    wind = changes("Am9 | Fmaj9 | Am9 | Fmaj9 | Am9 | Fmaj9 | Am9 | E7alt")
    keys.comp(128, wind, figure, 57, 76, 4, 78, strum=5)
    bass.bass(128, wind, lick, 28, 104)
    mute.arp(128, wind, "00-0-0-010-0-01-", 57, 74, 3, vel=70, gate=.7)
    choir.play(128, "e5+g5:6~ d5+g5:2 c5+e5:8~ | c5+e5:16~ | e5+g5:6~ g5+b5:2 a5+c6:8~ | g5+c6:16~ | e5+g5:6~ d5+g5:2 c5+e5:8~ | c5+e5:16~ | e5+g5:6~ g5+b5:2 a5+c6:8~ | g#5+c6:16~ |", 82, gate=1)
    piano.play(128, "r:8 b5+b6:2 g5+g6 e5+e6:4 | r:16 | r:8 c6+c7:2 b5+b6 g5+g6:4 | r:8 e5+e6:2 g5+g6 a5+a6:4 | r:8 b5+b6:2 g5+g6 e5+e6:4 | r:16 | r:8 c6+c7:2 b5+b6 g5+g6:4 | r:8 e5+e6:2 g5+g6 g#5+g#6:4 |", 78)
    # Eight bars of engine room: short strings, low brass and timpani wind up to the last theme.
    strings.pad(128, wind, 60, 84, 4, 60)
    strings.swell(128, 136, 70, 124)
    short.arp(128, wind, "0010010010012012", 45, 64, 3, vel=88, gate=.6)
    short.swell(128, 136, 60, 124)
    church.pad(128, changes("Am7 | Fmaj7 | Am7 | Fmaj7 | Am7 | Fmaj7 | Am7 | E7"), 45, 69, 4, 70)
    church.swell(128, 136, 50, 124)
    low.blast(132, changes("Am9 | Fmaj9 | Am9 | E7alt"), 29, 100, (0, 12))
    horns.play(132, "e4:12~ g4:4 | a4:12~ c5:4 | e5:12~ g5:4 | g#5:16~ |", 104, gate=1)
    thunder(timpani, 132, changes("Am9 | Fmaj9 | Am9"), "X-----x-X---x-xx", 98)
    timpani.play(135, "e3:12* r:4 |", 112)
    timpani.swell(135, 135.72, 60, 124)
    timpani.control(s.tick(135.95), 11, 114)
    drums.groove(128, 8, house, 1.05)
    lift(135, 1.05)

    # Bars 136-151: full light. Ocarina, strings and piano share the theme, and halfway the water rises a tone.
    theme, verse = lifted(GLASS, verse, 7 * 16, 2)
    answer = changes(GLASS_CHORDS.rsplit("\n", 1)[1], up=2)
    ocarina.play(136, theme, 100, gate=.98)
    strings.play(136, octaves(theme, 12), 84, gate=1)
    piano.arp(136, verse, "2-13-24-13-24-35", 60, 79, 4, vel=74, gate=2)
    cello.play(136, lifted("""
        f3:12~ g3:4 | b3:16~ | g3:12~ b3:4 | c4:8~ b3:4 g3 | f3:8~ a3 | c4:12~ a3:4 | g3:16~ | g#3:8~ e4 |
        a3:12~ c4:4 | b3:8~ d4 | g3:8~ b3 | c4:12~ e4:4 | f4:8~ d4 | c4:8~ f4 | e4:12~ g4:4 | a4:16~ |""", verse, 7 * 16, 2)[0], 88, gate=1)
    choir.pad(136, verse, 60, 81, 4, 84)
    choir.play(144, "a5:8~ c6:4 e6 | d6:12~ b5:4 | b5:8~ d6 | c6:8~ b5 | f6:12~ d6:4 | c6:8~ a5 | b5:8~ g5 | a5:16~ |", 96, up=-10, gate=1)
    horns.play(136, lifted("""
        a4:8~ c5:4 e5 | d5:12~ b4:4 | g4:8~ b4:4 d5 | c5:8~ e5 | f5:12~ d5:4 | c5:8~ d5:4 f5 | e5:8~ b4:4 g4 | g#4:12~ e5:4 |
        f5:8~ e5:4 c5 | b4:8~ d5:4 g5 | e5:8~ b4:4 g4 | a4:12~ e5:4 | f5:12~ a4:4 | c5:8~ f5:4 a5 | g5:12~ e5:4 | e5:16~ |""", verse, 7 * 16, 2)[0], 110, gate=1)
    short.arp(136, verse, "0120120120120123", 50, 69, 3, vel=100, gate=.6)
    short.arp(144, answer, "2102102102103210", 62, 81, 3, vel=94, gate=.6)
    choir.pad(136, power(verse), 45, 60, 2, 86)
    low.blast(136, verse, 29, 112, (0, 12, 19))
    # The floor drops out for a beat, the sub falls through it, and everything lands together.
    drop.glide(135.75, 40, 4, (0, -2, -6, -12), 122)
    drop.bass(136, verse, pumping, 26, 108, gate=1)
    thunder(taiko, 136, verse, "X-----X---X---XX", 112, 33)
    rush(strings, 144, 1, "a b c# d e f# g", 69, 100)
    drums.hit(136, 0, "kick kick2 tom6", 122, 8)
    church.pad(136, verse, 52, 74, 4, 80)
    thunder(timpani, 136, verse, "X-----x-X---x-xx", 104)
    drums.groove(136, 16, "kick2 : 108 : X---X---X---X---\nclap : 96 : ----X-------X---")
    drums.groove(144, 8, "tom6 : 112 : X-----X---X---XX\nsnare2 : 88 : ooXooXooXooXoXoX")
    drums.hit(136, 0, "crash2 china", 112)
    drums.hit(144, 0, "crash2", 112)
    bed(136, verse, 1.05)
    drums.groove(136, 16, house + "\nride : 62 : x---x---x---x---\ntamb : 54 : --x---x---x---x-", 1.06)
    lift(143)

    # Bars 152-169: the tide goes out the way it came in, a tone above where it started.
    tide = changes("Am9 | Fmaj9 | Am9 | Fmaj9", up=2)
    keys.comp(152, tide, figure, 57, 76, 4, 74, strum=5, bars=12)
    bass.bass(152, tide, lick, 28, 100, bars=8)
    mute.arp(152, tide, "00-0-0-010-0-01-", 57, 74, 3, vel=64, gate=.7, bars=8)
    drums.groove(152, 4, house)
    drums.groove(156, 4, "kick : 100 : X---X---X---X---\nhat : 58 : xo-oxo-oxo-oxo-x\nshaker : 48 : xoxoxoxoxoxoxoxo")
    drums.groove(160, 4, "hat : 48 : xo-oxo-oxo-oxo-x\nblock1 : 44 : ---x--x----x--x-")
    box2.play(152, "r:8 b5:2 e6 g6:4 | r:16 | r:8 c6:2 e6 b6:4 | r:16 |" * 4, 72, up=2)
    ocarina.play(156, "r:4 c5:4~ e5:2 g5:6~ | e5:16~ | r:16 | r:16 | r:4 c5:4~ e5:2 g5:6~ | c6:16~ |", 78, up=2)
    pad2.pad(152, tide, 57, 76, 4, 56, bars=16)
    harp.arp(160, tide, ripple, 65, 84, vel=54, gate=3, bars=8)
    pad2.swell(164, 169.5, 112, 40)
    slap.play(119, """
        e1:1> e1% e2! g#2! e1% c3! d3! e1% e1:2/3 g#2 d3! e1 g2 c3! e1:1/2 e1 g#2:1! c3! e3!> |""", 118, gate=.8, shape=.5)
    for bar in (15, 31, 39, 55, 63, 95, 103, 111, 127, 151):
        lift(bar, short=True)
    s.hush(119, 0, 16, slap)
    s.spotlight(56, 64, piano)
    s.spotlight(136, 152, ocarina, strings, depth=.8)
    s.hush(135, 12, 4, drop, crash)
    piano.play(168, "b2+f#3+d4+a4+c#5:16 | a5:3 f#6 e6:2 c#6 d6:6 |", 52, gate=1.3, strum=26)
    s.shade((16, .82), (24, .88), (32, .92), (40, .9), (48, .93), (56, .9), (64, .97), (72, 1), (88, .87), (96, .93), (104, 1),
            (112, .87), (120, .95), (128, .92), (136, 1))
    return s


STRAND_VAMP = """
    r:2 e5:1 g5 a5:2 g5:1 e5 r:2 d5:1 e5 g5:2 e5 | d5:2 c5:1 a4:3 r:2 c5:1 d5 e5:2 c5 a4 |
    r:2 e5:1 g5 a5:2 c6:1 a5 r:2 g5:1 a5 b5:2 a5 | f#5:2 e5:1 d5:3 r:2 a4:1 b4 c5:2 d5 e5 |
    f5:3 e5 d5:2 b4:4 a4:2 b4 | d5:3 e5 f5:2 a5:4 g5:2 f5 | e5:3 d5 c5:2 ab4:4 bb4:2 c5 | c#5:3 e5:1 g5:2 bb5:4 a5:2! r:4 |"""
STRAND_VAMP_CHORDS = "Am9 | D13 | Am9 | D13 | G13 | G13 | Bb7#11 | A7alt |"
STRAND = """
    r:2 a4 d5:3 e5:1 f#5:4 e5:2 d5 | b4:4 r:2 a4 d5:3 e5:1 f#5:2 a5 | a5:3 g5 f#5:2 d#5:4 r:2 f#5 | c6:3 b5 a5:2 f#5:4 d#5 |
    r:2 g5 b5:3 a5:1 g5:4 f#5:2 e5 | f#5:3 e5 c#5:2 b4:4 a4 | a4:3 d5 f#5:2 e5:6~ d5:2 | c5:4 e5 d5:2 f#5 a5 c6 |
    b5:6~ a5:2 f#5:4 d5 | bb5:6~ a5:2 g5:4 e5 | a5:3 e5 c#5:2 e5:4 a5 | a5:3 f#5 d#5:2 c5:4 d#5 |
    e5:3 g#5 b5:2 d6:6~ b5:2 | c#6:3 b5 g#5:2 f#5:4 e5 | g5:3 f#5 e5:2 b4:3 d5 g5:2 | f#5:3 e5 c#5:2 a4:4 r |"""
STRAND_CHORDS = """D69 | D69 | B7b9 | B7b9 | Em9 | A13 | D69 | Am9 D7b9 |
    Gmaj9 | Gm6 | F#m7 | B7b9 | E9 | E9 | Em9 | A13 |"""
AWNING = """
    d5:6~ b4:2 f#5:6~ r:2 | e5:6~ c5:2 a5:6~ r:2 | a5:6~ e5:2 c#5:6~ r:2 | d5:3 f#5 a5:2 c#6:6~ r:2 |
    b5:6~ g5:2 e5:4 f#5 | g5:3 f#5 e5:2 c#5:4 b4 | a4:4 c#5 e5:2 f#5:6~ | b5:6 a5:2 f#5:4 c5 |
    b5:6~ d6:2 a5:6~ r:2 | b5:3 d6 f6:2 d6:4 b5 | c#6:6~ a5:2 e5:6~ r:2 | d6:3 c6 a5:2 g5:4 d#5 |
    g5:3 b5 d6:2 f#6:6~ r:2 | e6:6 d6:2 b5:4 g5 | f#5:3 e5 d5:2 b4:4 a4 | d5:8~ r |"""
AWNING_CHORDS = """Gmaj9 | C13 | F#m7 | Bm9 | Em9 | A13 | Dmaj9 | D13 |
    Gmaj9 | G#dim7 | F#m7 | B7alt | Em9 | A13sus | D69 | D69 A13 |"""


def samba() -> Song:
    """Samba with a jazz piano. A minor vamp keeps opening onto a sunny C major tune."""
    s = Song("Saturday on the Strand", 116, 388.88, swing=.575)
    piano = s.part("Piano", 1, 1, 115, 58, 34, human=4, touch=1.03)
    rhodes = s.part("Electric piano", 2, 4, 91, 84, 36, 30, human=3)
    bass = s.part("Upright bass", 3, 32, 122, 64, 8, human=3, deep=.85, enters=(0, 56, 104, 136), touch=1.15)
    slap = s.part("Slap bass", 3, 36, 127, 64, 10, human=2, deep=.75, enters=(48, 80, 120, 159.75))
    flute = s.part("Flute", 4, 73, 80, 46, 46, breath=True, enters=(0, 56, 104, 159.9))
    sub = s.part("Sub bass", 4, 39, 112, 64, 0, human=0, enters=(48, 80, 120))
    kalimba = s.part("Kalimba", 5, 108, 111, 30, 40, human=3)
    taiko = s.part("Great drums", 5, 116, 71, 64, 52, human=3, enters=136)
    trombone = s.part("Trombone", 6, 57, 99, 72, 44, breath=True)
    voices = s.part("Voices", 7, 53, 94, 64, 56, human=5)
    strings = s.part("Strings", 8, 48, 78, 48, 60, human=6)
    guitar = s.part("Nylon guitar", 9, 24, 94, 98, 28, human=3)
    drums = s.part("Batucada", 10, 0, 96, 64, 20, human=3)
    brass = s.part("Brass", 11, 61, 80, 78, 40)
    sax = s.part("Tenor sax", 12, 66, 101, 54, 44, breath=True)

    horns = s.part("Horns", 13, 60, 63, 36, 58, breath=True, enters=88)
    low = s.part("Low brass", 14, 58, 73, 64, 46, enters=88)
    timpani = s.part("Timpani", 15, 47, 96, 64, 52, enters=88)
    short = s.part("Short strings", 16, 48, 86, 44, 34, human=3, enters=88)

    vamp = changes(STRAND_VAMP_CHORDS)
    tune, bridge = changes(STRAND_CHORDS, up=-2), changes(AWNING_CHORDS, up=-2)
    surdo = "R:3 5:3 .:2 5:3 8:2 .:1 5:1 a:1"
    chop = "x--x--x-x--x-x--|--x-x--x--x-x--x".replace("|", "")
    batucada = """
        surdo2  : 118 : ----X-------X-xx
        surdo1  : 92  : X-------X-------
        kick    : 88  : x--xx--xx--xx--x
        shaker  : 72  : XooxXooxXooxXoox
        stick   : 80  : x-x-xx-x-x-xx-x-|-x-xx-x-x-xx-x-x
        agogo1  : 66  : x-x--x----x-x---|x--x----x-x--x--
        agogo2  : 64  : ----x--x-x----x-|-----x-x----x--x
        tamb    : 60  : x-oxx-oxx-oxx-ox
        hat     : 54  : --x---x---x---x-""".replace("|", "")
    light = """
        surdo2  : 104 : ----X-------X--x
        surdo1  : 80  : X-------X-------
        shaker  : 68  : XooxXooxXooxXoox
        stick   : 70  : x-x-xx-x-x-xx-x-|-x-xx-x-x-xx-x-x
        agogo1  : 52  : x-x--x----x-x---|x--x----x-x--x--
        agogo2  : 50  : ----x--x-x----x-|-----x-x----x--x
        hat     : 50  : --x---x---x---x-""".replace("|", "")
    parade = batucada + """
        snare   : 78 : oxoXooxoXoxoXooX
        cuica1  : 60 : --x-----x--x----
        cuica2  : 58 : -----x-------x--
        snare2  : 58 : --o--o-x--o--o-x
        clap    : 62 : ----x-------x---
        cowbell : 54 : x--x--x-x--x--x-
        tri     : 50 : x-oxx-oxx-oxx-ox
        tri2    : 50 : --x---x---x---x-"""

    slapped = (48, 80, 96, 128, 160, 176, 180)

    def turn(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "timbal1 : 100 : xXRX\nsnare : 92 : X-XX\ntom4 : 94 : --xX", level)
            drums.hit(bar + 1, 0, "crash", 88 * level)
            return
        drums.groove(bar, 1, "snare : 96 : X--X--X-xxXxX-X-\ntimbal1 : 92 : ---x--x-X-X-RRXX\ntom4 : 96 : --------x---x-x-", level)
        drums.hit(bar + 1, 0, "crash", 92 * level)

    def band(bar: int, chords: Changes, level: float = 1.0, drive: str = light) -> None:
        rhodes.comp(bar, chords, "x=======--x=====x=======--x==x--" if chords is bridge else chop, 55, 74, 4, 70 * level,
                    gate=.6, strum=3, push=2)
        if drive is not light:
            guitar.comp(bar, chords, "x-ox--x-ox--x-o-", 52, 71, 3, 66 * level, gate=.6, strum=6, push=1)
        if bar in slapped:
            if bar in (48, 80, 120, 128):
                sub.bass(bar, chords, "R:3 .:1 R:4 .:4 R:4", 28, 100, gate=.95)
            slap.slap(bar, chords, "T-xPT==x5-xPT==a|x-TPT==x-TxPR==-|T-xPT==x5-xPT==a|T-xPT==xDPxPT=tP|"
                                   "T-xPT==x5-xPT==a|x-TPT==x-TxPR==-|T-xPT==x5-xPT==a|H-PxH-PxR=P-DPDa", 28, 104 * level)
        else:
            bass.bass(bar, chords, surdo, 28, 102 * level)
        drums.groove(bar, chords.steps // 16, drive, level)

    # Bars 0-31: the parade approaches, then the vamp on piano.
    drums.groove(0, 2, "surdo2 : 110 : ----X-------X-xx\nsurdo1 : 86 : X-------X-------\nshaker : 58 : XooxXooxXooxXoox")
    drums.groove(2, 2, light, .85)
    drums.groove(4, 4, batucada, .9)
    drums.hit(3, 12, "whistle2", 84, 3)
    turn(7, .8)
    kalimba.arp(4, changes("Am9 | D13 | Am9 | D13"), "0-2-13-2-0-31-2-", 64, 81, vel=72)
    rhodes.comp(8, vamp, chop, 55, 74, 4, 74, gate=.6, strum=3, push=2)
    bass.bass(8, vamp, surdo, 28, 100)
    drums.groove(8, 8, light, .92)
    guitar.comp(12, changes("G13 | G13 | Bb7#11 | A7alt"), "x-ox--x-ox--x-o-", 52, 71, 3, 64, gate=.6, strum=6)
    kalimba.play(12, "r:12 b4:1 d5 f5 a5 | r:16 | r:12 bb5:1 ab5 e5 c5 | r:16 |", 82)
    piano.play(16, STRAND_VAMP, 94)
    band(16, vamp, .95)
    piano.play(24, octaves(STRAND_VAMP, 12), 90)
    band(24, vamp)
    kalimba.arp(24, vamp, "0-2-13-2-0-31-2-", 64, 81, vel=70)
    turn(31)

    # Bars 32-47: the tune, flute first and voices joining halfway.
    flute.play(32, STRAND, 94, up=-2 + 12)
    band(32, tune, 1.0, light)
    voices.play(40, "|".join(STRAND.split("|")[8:16]) + "|", 92, up=-2)
    strings.pad(40, changes(STRAND_CHORDS.rsplit("\n", 1)[1], up=-2), 57, 76, 3, 50)
    turn(47)

    # Bars 48-55: kalimba and piano swap halves of the vamp.
    kalimba.play(48, STRAND_VAMP, 104)
    piano.play(48, "r:16 | r:8 c5+e5:2! c5+e5! r:4 | r:16 | r:8 c5+f#5:2! c5+f#5! r:4 | r:8 b4+f5:2! b4+f5! r:4 | r:16 | ab4+d5+e5:2! r ab4+d5+e5! r:10 | g4+c#5+f5:2! r:14 |", 82)
    band(48, vamp, 1.0, batucada)

    # Bars 56-71: under the awning. Trombone, then voices on top.
    trombone.play(56, shift(AWNING, -12), 96, up=-2, gate=.98)
    voices.play(64, "|".join(AWNING.split("|")[8:16]) + "|", 88, up=-2)
    flute.play(56, """
        r:8 b5:1 d6 f#6 a6:5~ | r:8 a5:1 c6 e6 g6:5~ | r:16 | r:8 c#6:1 d6 f#6 a6:5~ | r:16 | r:8 e6:1 c#6 b5 a5 g5 f#5 e5 c#5 | r:8 a5:1 c#6 e6 f#6:5~ | r:16 |
        r:8 f#6:4~ d6 | f6:8~ g#6 | e6:16~ | r:16 | r:8 a6:4~ f#6 | g6:8~ e6 | r:8 a5:1 b5 d6 e6 f#6:4 | r:16 |""", 76, up=-2)
    strings.pad(56, bridge, 57, 78, 4, 56)
    strings.swell(56, 72, 80, 116)
    band(56, bridge)

    # Bars 72-87: piano solo on the vamp.
    piano.play(72, """
        r:2 a4:1 c5 e5 g5 b5:2 a5:1 g5 e5 d5 c5:4 | r:2 f#5:1 a5 b5 c6 e6:2 d6:1 c6 a5 f#5 e5:4 | a5+c6:3! a5+c6:1! r:2 g5+b5:2! r e5+a5! g5+c6:4 | b5:1 a5 f#5 d5 e5:2 c5 b4:1 d5 f#5 a5 c6:4 |
        b5:2 d6:1 f6 e6:2 d6:1 b5 a5 g5 f5 d5 b4:4 | r:2 g5+b5+f6! g5+b5+f6! r g5+b5+e6! r f5+a5+d6:4 | c6:1 d6 e6 f6 e6 d6 c6 bb5 ab5:2 e5 d5 c5 | c#5:1 e5 g5 bb5 c6:2 bb5:1 g5 f5 c#5 bb4 g4 a4:4 |
        e5+e6:3> c5+c6 a4+a5:2 g4+g5:4 a4+a5 | f#5:1 a5 c6 e6 f#5 a5 c6 e6 f#5 a5 d6 f#6 e6:4 | r:2 c6+e6! r c6+e6! r c6+e6! c6+g6! b5+e6! | b5:2 a5:1 f#5 d5:2 e5:1 f#5 a5:2 b5:1 d6 c6 b5 a5 f#5 |
        f5:4/3 a5 b5 d6 b5 a5 e6 b5 g5 f6 d6 b5 | g6:2 f6:1 e6 d6:2 b5:1 a5 g5:2 f5:1 d5 b4 a4 g4 f4 | e5+ab5+d6:2! r e5+ab5+d6! r e5+ab5+c6! r d5+ab5+bb5:4 | c#5+g5+bb5:2! c#5+g5+c6! r c#5+g5+bb5! r:4 e5:1 g5 a5 c6 |""", 96)
    band(72, vamp, .96, light)
    band(80, vamp, 1.0, batucada)
    brass.play(80, "r:14 e4+g4+b4:2! | r:16 | r:14 e4+g4+c5:2! | r:16 | r:14 f4+a4+b4:2! | r:8 f4+b4+e5:2! f4+b4+e5! r:4 | ab4+c5+e5:3> r:13 | r:8 g4+c#5+f5:2! g4+c#5+f5! r:4 |", 84)
    turn(87)

    # Bars 88-103: batucada with whistle calls, then the brass shout.
    drums.groove(88, 8, parade, .98)
    drums.groove(88, 8, "whistle : 80 : ----------------------------XX--|--------------------x-x-x-xxX---".replace("|", "").replace(" : --", " : --"), 1)
    drums.groove(92, 4, "timbal1 : 92 : X--x--X---x-X---\ntimbal2 : 88 : ----x---x-----xX\ncuica1 : 78 : X--x-x--X--x-x-x")
    # A thumb against the whole batucada.
    slap.play(88, """
        a1:1> a1% a2! a1% c2 e2! a1% g2! a2! a1% e2! g2 a1:1/2 a1 a1:1% c3! a2! |
        d2:1> d2% d3! d2% f#2 a2! d2% c3! b2! d2% a2! f#2 e2 d2% c2! b1 |
        a1:1/2> a1 a1 a1 a2:1! a1% g2! e2! a1:1/2 a1 a1 a1 c3:1! a1% b2! g2! a2:2/3! g2 e2 d2 c2 a1 |
        d2:1/3> a2 d3! d2 a2 d3! d2:1% c3! b2:1/3 d3 e3! b2 d3 e3! d2:1% f#3! e3! d3! c3! b2! a2! f#2! d2! c2! |
        a1:1> a1% a2! r a1 a1% g2! r a1 a1% a2! c3! a1% e3! d3! c3! |
        d2:1> d2% d3! r d2 d2% c3! r d2 d2% d3! e3! d2% f#3! e3! c3! |
        a1:2/3> a1% a2! a1 a1% a2! c2 c2% c3! a1 a1% a2! e2 e2% e3! d2 d2% d3! g3:1! e3! c3! a2! |
        d2:1/2> d2 d2:1% d3! c3! d2:1/2 d2 d2:1% f#3! e3! e2> e2% e3! d3! g#2! b2! d3! e3!> |""", 118, gate=.8, shape=.5)
    turn(95, 1.05)
    shout = """
        a4+c5+e5:2! a4+c5+e5! r:2 g4+c5+e5:1! a4+c5+g5:3 r:2 e4+g4+c5:4 | f#4+c5+e5:2! r c5+e5+a5:4\\ r:8 |
        a4+c5+e5:2! a4+c5+e5! r:2 g4+c5+e5:1! a4+c5+g5:3 r:2 c5+e5+a5:4 | c5+f#5+b5:2! r c5+f#5+a5! r b4+e5+f#5:4 r |
        f4+b4+e5:3 f4+b4+d5 f4+a4+b4:2 r:4 g4+b4+e5:2! a4+d5+f5! | b4+e5+g5:3 b4+d5+f5 a4+b4+e5:2 f4+b4+d5:4 r |
        ab4+d5+e5:3> bb4+e5+ab5 d5+ab5+c6:2 e5+ab5+d6:8 | c#5+f5+bb5:2! r c#5+f5+bb5! c5+f5+a5:4> r:6 |"""
    brass.play(96, shout, 98)
    thunder(timpani, 96, vamp, "X-----X-X---x-xx", 98)
    low.blast(96, vamp, 31, 98, (0, 12))
    trombone.play(96, "a2:2! a2! r:2 a2:1! c3:3 r:2 e3:4 | d3:2! r f#3:4\\ r:8 | a2:2! a2! r:2 a2:1! c3:3 r:2 e3:4 | d3:2! r a3! r f#3:4 r | g3:3 g3 d3:2 r:4 g3:2! a3! | b3:3 b3 g3:2 d3:4 r | bb2:3> bb2 d3:2 f3:8 | a2:2! r a2! a2:4> r:6 |", 96)
    band(96, vamp, 1.04, batucada)

    # Bars 104-119: the tune in close harmony.
    voices.play(104, STRAND, 98, up=-2)
    flute.play(104, STRAND, 88, up=-2 + 12)
    sax.play(104, shift(harmony(STRAND, changes(STRAND_CHORDS)), -14), 88)
    band(104, tune, 1.02, batucada)
    strings.pad(112, changes(STRAND_CHORDS.rsplit("\n", 1)[1], up=-2), 57, 79, 4, 56)
    turn(119)

    # Bars 120-135: tenor solo on the tune.
    sax.play(120, """
        r:4 a4:1 d5 f#5 a5 b5:4~/ a5:2 f#5 | e5:1 f#5 e5 d5 b4:2 a4 d5:4~ r | r:2 f#5:1 a5 c6:2 a5 f#5:1 d#5 c5 a4 b4:4 | d#5:1 f#5 a5 c6 b5:4~ a5:1 g5 f#5 d#5 b4:4 |
        g5:3/ f#5:1 e5:2 g5 b5:4~ d6:2 b5 | c#6:1 b5 a5 g5 f#5 e5 c#5 b4 a4:4 r | a4:2 d5:1 f#5 a5:4~ b5:1 a5 f#5 e5 d5:4 | c5:1 e5 g5 b5 a5:2 e5 f#5:1 a5 c6 eb6 d6:4~ |
        b5:6~/ d6:2 f#6:4~ d6:2 b5 | bb5:3 d6 e6:2 d6:4~ bb5:2 g5 | a5:1 c#6 e6 c#6 a5 e5 c#5 e5 a5:4~ g#5 | b5:1 a5 f#5 d#5 c5:2 d#5 f#5:1 a5 c6 a5 b5:4 |
        d6:3 b5 g#5:2 e5:4~ f#5:2 g#5 | c#6:2 b5:1 g#5 f#5:2 e5 d5:1 e5 g#5 b5 d6:4~ | b5:3/ g5 e5:2 b5:3 g5 d6:2 | c#6:4~ b5:2 a5 f#5 e5 c#5 a4 |""", 104, up=-14)
    # Tenor, thumb and two surdos; the band walks back in at the bridge.
    slap.slap(120, changes(STRAND_CHORDS.rsplit("\n", 1)[0], up=-2), "T==xP-T=x-T=P-xa|T==xP-T=xDT=P-tP", 28, 104)
    drums.groove(120, 7, "surdo2 : 104 : ----X-------X--x\nsurdo1 : 80 : X-------X-------\nshaker : 58 : XooxXooxXooxXoox")
    band_tail = changes(STRAND_CHORDS.rsplit("\n", 1)[1], up=-2)
    band(128, band_tail, 1.0, light)
    drums.groove(128, 8, "ride : 62 : x-xxx-xxx-xxx-xx")
    kalimba.arp(128, band_tail, "0-2-13-2-0-31-2-", 64, 81, vel=68)

    # Bars 136-151: strings and voices take the awning theme.
    strings.play(136, octaves(AWNING, 12), 88, up=-2, gate=1)
    voices.play(136, AWNING, 92, up=-2)
    trombone.play(136, shift(harmony(AWNING, changes(AWNING_CHORDS), gap=5), -12), 76, up=-2)
    band(136, bridge, 1.03, batucada)
    horns.play(136, """
        b4:8~ d5:4 f#5 | e5:12~ g4:4 | a4:8~ c#5 | a4:12~ f#5:4 | e5:8~ b4:4 g4 | c#5:8~ e5 | f#5:12~ e5:4 | d5:8~ c5 |
        b4:8~ d5:4 f#5 | f5:8~ d5 | e5:12~ c#5:4 | c5:8~ d#5 | e5:8~ g5 | d5:12~ e5:4 | f#5:16~ | e5:8~ c#5 |""", 98, up=-2, gate=1)
    thunder(timpani, 136, bridge, "X-----x-X-------", 88)
    brass.pad(144, changes(AWNING_CHORDS.rsplit("\n", 1)[1], up=-2), 55, 74, 3, 62)
    turn(151)

    # Bars 152-159: everything drops away under the piano, then swells back.
    piano.play(152, octaves(STRAND_VAMP), 88)
    rhodes.pad(152, vamp, 55, 74, 4, 58)
    drums.groove(152, 4, "shaker : 60 : XooxXooxXooxXoox\nagogo1 : 60 : x-x--x----x-x---\nagogo2 : 58 : ----x--x-x----x-\nsurdo2 : 90 : ------------X---")
    drums.groove(156, 3.75, batucada, .92)
    bass.bass(156, changes("G13 | G13 | Bb7#11 | A7alt"), surdo, 28, 98)
    drums.groove(159, .75, "snare : 100 : ooooxxxxXXXXRRRR")
    drums.patch(160, 16)
    drums.hit(160, 0, "crash crash2", 108)

    # Bars 160-175: the whole street, in D.
    high = changes(STRAND_CHORDS)
    voices.play(160, STRAND, 102)
    flute.play(160, STRAND, 92, up=12)
    piano.play(160, octaves(STRAND, 12), 86)
    sax.play(160, shift(harmony(STRAND, high), -12), 92)
    strings.play(160, """
        a5:16~ | f#5:16~ | f#5:8~ a5 | a5:8~ c6 | b5:16~ | c#6:16~ | a5:16~ | c6:8~ f#6 |
        f#6:16~ | e6:16~ | e6:8~ c#6 | a5:8~ c6 | b5:8~ d6 | c#6:8~ b5 | d6:16~ | c#6:12~ r:4 |""", 80, gate=1)
    brass.play(160, """
        r:12 f#4+a4+d5:2! f#4+a4+d5! | r:16 | r:12 a4+c5+f#5:2! a4+c5+f#5! | r:16 | r:12 g4+b4+e5:2! g4+b4+e5! | r:8 g4+c#5+f#5:3> g4+c#5+f#5 g4+c#5+e5:2 | r:12 f#4+b4+e5:2! f#4+b4+e5! | g4+c5+e5:4 r c5+f#5+a5:6> r:2 |
        r:12 f#4+b4+d5:2! f#4+b4+d5! | r:12 e4+bb4+d5:2! e4+bb4+d5! | r:16 | r:12 a4+c5+f#5:2! a4+c5+f#5! | r:12 g#4+d5+f#5:2! g#4+d5+f#5! | r:16 | g4+b4+d5:3 g4+b4+e5 b4+d5+g5:2 r:8 | g4+c#5+f#5:4> r:12 |""", 92)
    # Every float on the strand: horns, short strings and timpani join the drums.
    horns.play(160, """
        f#4:8~ a4:4 d5 | b4:16~ | a4:8~ d#5:4 f#5 | f#5:12~ d#5:4 | e5:8~ b4:4 g4 | c#5:12~ e5:4 | f#5:8~ d5:4 a4 | g4:8~ c5:4 d5 |
        d5:8~ b4:4 f#4 | e4:8~ g4:4 bb4 | c#5:8~ e5:4 a5 | f#5:12~ d#5:4 | e5:8~ d5:4 b4 | g#4:8~ b4:4 e5 | e5:8~ g5:4 b4 | c#5:8~ e5 |""", 110, gate=1)
    short.arp(160, high, "0-10-01-0-10-012", 50, 69, 3, vel=100, gate=.6)
    short.arp(168, changes(STRAND_CHORDS.rsplit("\n", 1)[1]), "2-12-21-2-12-210", 62, 81, 3, vel=92, gate=.6)
    low.blast(160, high, 31, 110, (0, 12, 19))
    thunder(timpani, 160, high, "----X-------X-xx", 110)
    thunder(taiko, 160, high, "X---X--xX---X-XX", 114, 33)
    thunder(taiko, 176, changes("D69 | Bm9 | Em9 | A13"), "X---X--xX---X-XX", 116, 33, bars=8)
    taiko.play(184, "e2:3> e2 e2:2 a2:3> a2 a2:2 | d2:4> d2:2 d2:1 d2 d2:8> | d2:16> |", 116)
    slap.play(159, "r:12 a1:1> r g3!> a1> |", 118, gate=.8, shape=.4)
    drums.groove(160, 24, "kick2 : 100 : ----X-------X-xx\ntom6 : 108 : ----X-------X-XX")
    rush(strings, 168, 1, "d e f# g a b c", 69, 98)
    rush(strings, 176, 1, "d e f# g a b c#", 69, 98)
    band(160, high, 1.06, parade)
    drums.hit(168, 0, "crash", 100)
    turn(175)

    # Bars 176-186: a last vamp that shrinks to a tag.
    outro = changes("D69 | Bm9 | Em9 | A13")
    band(176, outro, 1.05, parade)
    band(180, outro, 1.05, parade)
    tag = "r:2 a4 d5:3 e5:1 f#5:4 e5:2 d5 | b4:4 r:2 a4 d5:3 e5:1 f#5:2 a5 | g5:3 f#5 e5:2 b4:3 d5 g5:2 | f#5:3 e5 c#5:2 a4:4 r |"
    for part, line, vel in ((voices, tag * 2, 100), (flute, shift(tag * 2, 12), 90), (sax, harmony(tag * 2, outro), 84)):
        part.play(176, line, vel)
    piano.play(176, "r:8 a5+d6+f#6:2! a5+d6+f#6! a5+d6+e6:4 | r:16 | r:8 g5+b5+d6:2! g5+b5+d6! b5+d6+f#6:4 | r:16 |" * 2, 88)
    # The second time round the horns bring the title motto to the beach.
    horns.play(176, "f#5:8~ d5:4 a4 | b4:12~ d5:4 | e5:8~ g5:4 b4 | c#5:8~ e5 | a4:8> f#5~ | e5:6~ c#5:2 d5:8~ | e5:8~ g5:4 b5 | c#5:8~ e5 |", 110, gate=1)
    horns.play(180, "a3:8> f#4~ | e4:6~ c#4:2 d4:8~ |", 104, gate=1)
    trombone.play(180, "a3:8> f#4~ | e4:6~ c#4:2 d4:8~ |", 116, gate=1)
    short.arp(176, changes("D69 | Bm9 | Em9 | A13"), "0-10-01-0-10-012", 50, 69, 3, vel=100, gate=.6, bars=8)
    low.blast(176, changes("D69 | Bm9 | Em9 | A13 | D69 | Bm9 | Em9 | A13"), 31, 112, (0, 12, 19))
    thunder(timpani, 176, changes("D69 | Bm9 | Em9 | A13"), "----X-------X-xx", 110, bars=8)
    horns.play(184, "g4+b4:3 g4+b4 g4+b4:2 g4+c#5:3 g4+c#5 g4+c#5:2 | f#4+a4+d5:16 | f#4+a4+d5:16 |", 104)
    low.play(184, "e2+b2:8> a1+a2:8> | d2+a2+d3:16> | d2+a2+d3:16 |", 106)
    timpani.play(184, "e3:3 e3 e3:2 a2:8* | d3:16* | d3:16 |", 112)
    s.ritard(184, 186, 116, 88)
    close = changes("Em9 A13 | Dmaj9")
    voices.play(184, "g5:3 f#5 e5:2 c#5:3 e5 a5:2 | f#5:4 d5:12~ |", 96)
    flute.play(184, "g6:3 f#6 e6:2 c#6:3 e6 a6:2 | f#6:16~ |", 88)
    sax.play(184, "b4:3 b4 b4:2 g4:3 g4 g4:2 | a4:16~ |", 82)
    strings.pad(184, close, 60, 81, 4, 66)
    rhodes.comp(184, close, "x==x==x=x==x==x=|X===============".replace("|", ""), 55, 74, 4, 74, strum=8)
    slap.slap(184, close, "T-xTx-T-xTx-T-Px|T===============", 28, 110)
    drums.groove(184, 1, "surdo2 : 110 : X--X--X-X--X--X-\nshaker : 66 : XooxXooxXooxXoox")
    piano.play(185, "a4+d5+f#5+a5:4> r:4 a5:1 b5 c#6 e6 f#6:4 | a6+d7:16 |", 86, gate=1.1)
    drums.hit(185, 0, "crash kick surdo2", 100, 16)
    drums.hit(186, 0, "tri2", 70, 16)
    # The whistle blows alone, and the street answers.
    drums.hit(159, 12, "whistle2", 70, 3.6)
    for bar in (15, 23, 39, 55, 71, 79, 103, 111, 127, 135, 143, 183):
        turn(bar, short=True)
    s.hush(159, 12, 4, slap, drums)
    s.spotlight(160, 184, voices, flute)
    s.shade((4, .85), (16, .87), (24, .91), (32, .9), (40, .95), (48, 1), (56, .92), (64, .92), (72, .84), (80, .95), (88, 1),
            (104, .9), (112, .96), (120, .86), (128, .92), (136, .9), (144, .97), (152, 1))
    return s


HEADLAND = """
    r:4 e5:2 g5 a5:6~ g5:2 | e5:3 g5 e5:2 d5 b4:6~ | r:2 a4 b4 d5:4~ f#5:2 e5 d5 | e5:3 c#5 a4:8~ r:2 |
    r:4 e5:2 g5 a5:4 c#6:2 b5 | b5:3 a5 g5:2 e5:4 d5:2 e5 | f#5:3 e5 d5:2 a4:4 b4:2 d5 | e5:6~ g5:2 a5:8~ |"""
HEADLAND_CHORDS = "A7 | Em7/A | D/A | A7 | A7 | G6 | D69 | E9sus A7 |"
CLIFFS = """
    f#5:3 a5 b5:2 a5:8~ | g5:3 e5 c#5:2 e5:8~ | d5:3 g5 a5:2 b5:6~ a5:2 | a5:3 f#5 d5:2 e5:8~ |
    f#5:2 g5 a5:4 d6:6~ b5:2 | c#6:3 a5 g5:2 e5:4 g5 | b5:3 a5 f#5:2 d5:4 f#5 | e5:4 a5:2 b5 g#5:8~ |"""
CLIFFS_CHORDS = "D69 | A7/C# | G69 | D/F# | D69 | A7 | Bm7 | E9sus E7 |"
ANTHEM = """
    e5:4 a5:6~ b5:2 c#6:4 | b5:6~ g5:2 d5:4 g5 | a5:10~ f#5:2 d5 e5 | e5:8~ c#5:4 e5 |
    a5:4 c#6:6~ b5:2 a5:4 | b5:6~ d6:2 a5:4 g5 | f#5:4 a5:2 b5:6~ c#6:4 | b5:6~ a5:2 b5:8~ |"""
ANTHEM_CHORDS = "Aadd9 | G69 | D69 | Aadd9 | F#m7 | G69 | Bm7 | E9sus E |"
# The first pass turns its last half bar into the dominant of the key a semitone higher.
ANTHEM_LIFT = ANTHEM.rsplit("a5:2 b5:8~", 1)[0] + "a5:2 c6:8~ |"
ANTHEM_LIFT_CHORDS = ANTHEM_CHORDS.replace("E9sus E |", "E9sus F |")


def ukanchi() -> Song:
    """Kalimbas in three over a bass in four. A pan flute call grows into an anthem for the whole headland."""
    s = Song("On the Headland", 75, 385.52, swing=.51)
    kalimba = s.part("Kalimba", 1, 108, 116, 36, 48, human=3, touch=1.15)
    balafon = s.part("Balafon", 2, 12, 106, 92, 40, human=3)
    call = s.part("Pan flute", 3, 75, 96, 58, 64, breath=True, enters=(0, 72))
    sub = s.part("Sub bass", 3, 39, 104, 64, 0, human=0, enters=48)
    piano = s.part("Piano", 4, 0, 116, 70, 44, touch=1.06)
    bass = s.part("Upright bass", 5, 32, 122, 64, 10, lag=3, human=3, deep=.9, enters=(0, 64), touch=1.13)
    slap = s.part("Slap bass", 5, 36, 127, 64, 14, human=2, deep=.7, enters=(48, 88))
    ground_bass = s.part("Upright bass on the summit", 5, 32, 122, 64, 10, lag=3, human=3, deep=.95, enters=96, touch=1.03)
    organ = s.part("Offbeat organ", 6, 17, 83, 46, 40, human=2)
    clav = s.part("Clavinet", 7, 7, 80, 86, 34, human=2)
    choir = s.part("Choir", 8, 52, 78, 64, 72, human=6)
    strings = s.part("Strings", 9, 48, 76, 48, 66, human=6)
    drums = s.part("Hand drums", 10, 0, 109, 64, 28, human=4)
    kora = s.part("Kora", 11, 46, 81, 100, 48, human=3)
    taiko = s.part("Great drums", 12, 116, 97, 64, 56, human=3)
    birds = s.part("Birds", 13, 123, 77, 90, 60)
    reverse = s.part("Reverse cymbal", 14, 119, 86, 64, 60)
    horns = s.part("Horns", 15, 60, 74, 76, 58, breath=True)
    breath = s.part("Shakuhachi", 16, 77, 91, 40, 70, breath=True)

    low = s.part("Low brass", 13, 58, 81, 64, 56, enters=86)
    church = s.part("Church organ", 6, 19, 66, 64, 76, enters=87)
    short = s.part("Short strings", 7, 48, 84, 46, 36, human=3, enters=87)
    bells = s.part("Tubular bells", 11, 14, 96, 84, 70, human=0, enters=87)
    dusk = s.part("Birds at dusk", 13, 123, 66, 90, 60, enters=113)
    harp = s.part("Kora at dusk", 11, 46, 95, 100, 48, human=3, enters=112)

    vamp = changes("A7 | A7 | G/A | A7")
    verse, lift, anthem = changes(HEADLAND_CHORDS), changes(CLIFFS_CHORDS), changes(ANTHEM_CHORDS)
    # Twelve steps against sixteen: the kalimba comes back to the downbeat every third bar.
    threes, fours = "2-0-3-1-4-2-", "-0-2--1-3-0-2--1"
    riff = """
        a1:2 r:1 a1 c#2:2 e2:1 g2:3 r:1 e2 f#2:2 g2 | a2:3 g2:1 e2:2 c#2 r b1:1 c#2 d2:2 e2 |
        a1:2 r:1 a1 c#2:2 e2:1 g2:3 r:1 e2 f#2:2 g2 | a2:2 c#3:1 b2 a2:2 g2 r e2:1 g2 e2 d2 c#2 b1 |"""
    stride = "R:2 .:1 R:1 5:2 8:1 7:3 .:1 5:1 3:2 a"
    woods = """
        kick    : 100 : X-----X---x--x--|X--x--X---x-----
        stick   : 84  : ----X-------X--x|----X--x----X-xx
        hat     : 58  : -x-x-x-x-x-x-x-x
        cabasa  : 60  : x-o-x-o-x-o-x-oo
        tri     : 40  : x---x---x---x---
        tri2    : 42  : --x---x---x---x-
        bongo1  : 72  : --x--x-x--x-x-xx|x--x-xx---x-xxxx
        bongo2  : 70  : x---x---x--x-x--|--x-x---x--x----
        tumba   : 74  : -------x------x-|------x-x-------
        block1  : 50  : x--x---x--x-----""".replace("|", "")
    fire = woods + """
        snare   : 72  : ----X-------X---
        conga   : 80  : x-xx-xx-x-xx-xXx
        tamb    : 62  : --x---x---x---x-
        cowbell : 56  : X--X--X---X-X---
        ride    : 50  : x-x-x-x-x-x-x-x-"""

    def rise(bar: int, level: float = 1.0) -> None:
        drums.groove(bar, 1, "bongo1 : 96 : --------xxxxRRXX\nconga : 96 : ----x-xx-xX-xX-X\ntom5 : 92 : --------x--x--x-", level)
        reverse.strike(s.tick(bar + .32), 1040, 60, 92 * level)
        drums.hit(bar + 1, 0, "crash", 88 * level)

    def ground(bar: int, chords: Changes, level: float = 1.0, drive: str = woods) -> None:
        kalimba.arp(bar, chords, threes, 69, 86, 4, vel=66 * level, gate=2.4)
        balafon.arp(bar, chords, fours, 57, 74, 4, vel=64 * level, gate=1.4)
        drums.groove(bar, chords.steps // 16, drive, level)

    # Bars 0-15: birds, two kalimbas out of step, then the bass finds the ground.
    birds.strike(s.tick(0), 4 * 1530, 66, 66)
    birds.strike(s.tick(4), 4 * 1530, 62, 58)
    kalimba.arp(0, vamp, threes, 69, 86, 4, vel=70, gate=2.4, bars=16)
    strings.pad(2, changes("G/A | Aadd9 | Aadd9 | Aadd9 | G/A | Aadd9"), 57, 76, 3, 50)
    strings.swell(2, 8, 30, 108)
    kora.arp(4, vamp, "0-1232-1-2343-21", 57, 76, 4, vel=64, gate=3, bars=8)
    breath.play(5, "r:8 e5:2 g5 a5:4~ | a5:8~ r:8 | r:8 d6:2 b5 a5:4~ |", 74)
    balafon.arp(8, vamp, fours, 57, 74, 4, vel=68, gate=1.4, bars=8)
    bass.play(8, riff * 2, 98)
    drums.groove(6, 2, "cabasa : 50 : x-o-x-o-x-o-x-oo\ntri : 38 : x---x---x---x---\ntri2 : 40 : --x---x---x---x-")
    drums.groove(8, 4, "cabasa : 58 : x-o-x-o-x-o-x-oo\ntri : 40 : x---x---x---x---\ntri2 : 42 : --x---x---x---x-\nkick : 90 : X-----X---x-----\nstick : 74 : ----X-------X--x\nbongo1 : 60 : --x--x-x--x-x-xx")
    drums.groove(12, 4, woods, .9)
    rise(15, .85)

    # Bars 16-31: the call, then the piano answers it.
    call.play(12, "|".join(HEADLAND.split("|")[:2]) + "|", 76, gate=.98)
    call.play(16, HEADLAND, 94, gate=.98)
    ground(16, verse)
    bass.play(16, "|".join(riff.split("|")[:2]) + "| " + "a1:2 r:1 a1 d2:2 f#2:1 a2:3 r:1 f#2 e2:2 d2 | a2:3 g2:1 e2:2 c#2 r b1:1 c#2 d2:2 e2 |" + """
        a1:2 r:1 a1 c#2:2 e2:1 g2:3 r:1 e2 f#2:2 g2 | g1:2 r:1 g1 b1:2 d2:1 g2:3 r:1 d2 e2:2 f#2 | d2:2 r:1 d2 f#2:2 a2:1 b2:3 r:1 a2 f#2:2 d2 | e2:2 r:1 e2 b2:2 d3 a1:2 r:1 a1 c#2:2 g2 |""", 100)
    piano.play(16, "r:16 | r:8 r:2 g4+b4+e5:2! g4+b4+e5! r | r:16 | r:8 c#5+e5+a5:2! r b4+e5+g5:4 | r:16 | r:16 | r:16 | r:12 c#5+g5:2! c#5+a5! |", 78)
    piano.play(24, octaves(HEADLAND, 12), 90)
    call.play(24, "r:16 | r:8 b5:2 d6 e6:4~ | d6:12~ r:4 | r:8 e6:2 c#6 a5:4~ | r:16 | r:8 d6:4~ b5 | a5:12~ r:4 | b5:4~ d6 c#6:8~ |", 80)
    ground(24, verse, 1.03)
    bass.bass(24, verse, stride, 28, 102, into="D")
    organ.comp(24, verse, "--X---X---X---X-", 62, 78, 3, 66, gate=.3)
    rise(31)

    # Bars 32-47: up onto the cliffs, and the first view of the anthem.
    call.play(32, CLIFFS, 94, gate=.98)
    strings.pad(32, lift, 57, 78, 4, 60)
    strings.swell(32, 40, 78, 116)
    piano.arp(32, lift, "0-12-31-0-12-32-", 57, 76, 4, vel=66, gate=2.6)
    ground(32, lift, 1.0)
    bass.bass(32, lift, "R:3 R 5:2 8:2 .:1 7:1 5:2 a", 28, 100, into="A")
    choir.play(40, ANTHEM, 88, gate=1)
    choir.play(40, harmony(ANTHEM, anthem, 2), 74, gate=1)
    kora.arp(40, anthem, "0123432101234321", 57, 76, 4, vel=66, gate=3)
    kalimba.arp(40, anthem, threes, 69, 86, 4, vel=60, gate=2.4)
    bass.bass(40, anthem, "R:6 R:2 5:4 8:4", 28, 98)
    drums.groove(40, 8, "cabasa : 56 : x-o-x-o-x-o-x-oo\ntri : 40 : x---x---x---x---\ntri2 : 42 : --x---x---x---x-\nkick : 96 : X---------x-----\nstick : 72 : --------X-------")
    taiko.play(40, "a2:4> r:8 a2:2 a2 | r:16 | d2:4> r:8 d2:2 d2 | r:16 | f#2:4> r:8 f#2:2 f#2 | r:16 | b2:4> r:8 b2:2 b2 | e2:2 e2 e2 e2 e2:1 e2 e2 e2 e2 e2 e2 e2 |", 90)
    strings.pad(44, changes("F#m7 | G69 | Bm7 | E9sus E"), 57, 80, 3, 54)

    # Bars 48-55: offbeats only. Bass, organ and clavinet, with a lone breath flute.
    # The bass man stands up and slaps his answer to the kalimba.
    thumb = """
        a1:1> a1% a2! a1 c#2 a1% e2 g2:2! a1:1/2 a1 a1:1% e2 f#2 a1% g2! a2! |
        a2:2!> a1:1% g2! e2! a1% c#2 r a1:1/2 a1 b1:1 c#2 a1% d2! a1:1/2 a1 e2:1! g2! |
        a1:1/2> a1 a1:1% a2! a1 c#2 a1% e2 g2:2! a1:1/2 a1 a1:1% c#3! b2! a1% g2! a2! |
        a2:1> a1% c#3! b2! a2! a1% g2! r e2:1/2 e2 e2:1% g2! e2! d2! d2% c#2 b1 |"""
    reply = """
        a1:1/3> e2 a2! a1 e2 a2! a1:1% g2! a1% c#2 a1% e2 g2! a2! c#3! a2! a1:1/2 a1 a1 a1 a2:2!> |
        a1:3> a1:1% g2:2! e2:2! r:2 a1:1/2 a1 b1:1 c#2 d2 e2! g2! |
        a1:1> a1% b2! d3! a1% b2:2!> a1:1 a1% d3! b2! a1% g2! d2! b1 a1 |
        a1:2/3> a1% a2! c#2 c#2% c#3! e2 e2% e3! g2 g2% g3!> e3:1! c#3! a2! g2! e2! c#2 b1 a1% |"""
    slap.play(48, thumb + reply, 114, gate=.8, shape=.5)
    sub.bass(48, changes("A7"), "R:6 .:2 R:4 .:4", 28, 100, gate=.95, bars=16)
    organ.comp(48, vamp, "--X---X---X---X-", 62, 78, 3, 78, gate=.3, bars=8)
    clav.comp(48, vamp, "--X--oX---Xo--X-", 67, 83, 3, 70, gate=.3, bars=8)
    drums.groove(48, 8, """
        kick   : 104 : X-----X---x--x--|X--x--X---x-----
        stick  : 88  : ----X-------X--x|----X--x----X-xx
        hat    : 62  : -x-x-x-x-x-x-x-x
        cabasa : 56  : x-o-x-o-x-o-x-oo
        cuica1 : 56  : ----------x-----|---x------------
        block2 : 54  : x--x---x--x-----""".replace("|", ""))
    breath.play(48, """
        r:16 | r:8 e5:2 g5 a5:4~ | b5:6~/ a5:2 g5:8~ | r:16 | r:4 a5:2 c#6 e6:8~ | d6:3 c#6 b5:2 g5:8~ | a5:3 g5 e5:2 d5:4 b4 | a4:12~ r:4 |""", 88)
    piano.play(50, "r:16 | r:4 g4+c#5+e5:2! r g4+c#5+e5! r a4+d5+f#5:4 | r:16 | r:16 | r:16 | r:4 g4+c#5+e5:2! g4+c#5+e5! r:8 |", 80)
    rise(55)

    # Bars 56-71: balafon solo, then piano solo.
    balafon.play(56, """
        a4:1 c#5 e5 g5 a5:2 g5:1 e5 g5:2 e5:1 c#5 d5:2 c#5:1 a4 | r:2 e5:1 e5 g5:2 e5:1 e5 a5:2 e5:1 e5 g5:2 e5 |
        c#6:1 b5 a5 g5 a5:3 e5:1 g5 a5 g5 e5 d5:2 c#5 | a4+e5:2! r a4+e5! a4+e5! r c#5+g5! d5+a5:4 |
        e5:2/3 g5 a5 c#6 a5 g5 d6 a5 g5 c#6 a5 e5 b5 g5 e5 a5 e5 c#5 g5 e5 c#5 a4 c#5 e5 | g5:1! g5! r g5! g5! r a5! a5! r a5! b5! r c#6 d6 c#6 b5 |
        a5:3 c#6 e6:2 d6:1 c#6 b5 a5 g5:2 e5 | a5:4* r a4:1 c#5 e5 g5 a5:4* |""", 100)
    kalimba.arp(56, vamp, threes, 69, 86, 4, vel=66, gate=2.4, bars=16)
    organ.comp(56, vamp, "--X---X---X---X-", 62, 78, 3, 68, gate=.3, bars=16)
    slap.play(56, thumb + reply, 106, gate=.8, shape=.5)
    bass.play(64, riff * 2, 104)
    drums.groove(56, 8, woods, 1.03)
    piano.play(64, """
        c#5+e5+a5:3 c#5+e5+a5 b4+d5+g5:2 r a5:1 b5 c#6:2 e6 | d6:1 c#6 b5 a5 b5:2 g5 a5:4 r | e5+a5+c#6:3 e5+a5+c#6 d5+g5+b5:2 r e6:1 d6 c#6:2 a5 | b5:1 a5 g5 e5 g5:2 e5 d5:1 e5 c#5 b4 a4:4 |
        a5+a6:4> g5+g6:2 e5+e6 d5+d6:4 c#5+c#6:2 e5+e6 | g5+b5+d6:2! r g5+b5+d6! r a5+c#6+e6:4 g5:1 a5 b5 d6 | f#6:4/3 d6 a5 e6 d6 b5 d6 a5 f#5 b5 a5 f#5 | e5+a5+b5:4 d5+a5+b5 e5+a5+c#6:4> e5+a5+c#6:2! e5+a5+c#6! |""", 98)
    balafon.arp(64, vamp, fours, 57, 74, 4, vel=66, gate=1.4, bars=8)
    clav.comp(64, vamp, "--X--oX---Xo--X-", 67, 83, 3, 62, gate=.3, bars=8)
    drums.groove(64, 8, woods + "\nsnare : 66 : ----X-------X---", 1.05)
    rise(71)

    # Bars 72-87: call and cliffs again with the whole band.
    call.play(72, HEADLAND, 98, gate=.98)
    balafon.play(72, HEADLAND, 80)
    breath.play(72, "r:16 | r:8 g5:4~ b5 | r:16 | r:8 a5:4~ e5 | r:16 | r:8 g5:4~ b5 | a5:8~ f#5 | b5:8~ c#6 |", 74)
    kalimba.arp(72, verse, threes, 69, 86, 4, vel=68, gate=2.4)
    piano.comp(72, verse, "x--x--x-----x---", 57, 74, 4, 70, gate=.6)
    organ.comp(72, verse, "--X---X---X---X-", 62, 78, 3, 66, gate=.3)
    bass.bass(72, verse, stride, 28, 104, into="D")
    drums.groove(72, 8, fire, .98)
    call.play(80, CLIFFS, 98, gate=.98)
    horns.play(80, harmony(CLIFFS, lift, gap=5), 84, gate=1)
    strings.play(80, """
        f#6:16~ | e6:16~ | d6:12~ b5:4 | a5:16~ | a5:8~ f#6 | e6:16~ | d6:12~ f#6:4 | e6:16~ |""", 84, gate=1)
    strings.pad(80, lift, 57, 76, 3, 58)
    ground(80, lift, 1.03, fire)
    piano.arp(80, lift, "0-12-31-0-12-32-", 57, 76, 4, vel=70, gate=2.6)
    bass.bass(80, lift, "R:3 R 5:2 8:2 .:1 7:1 5:2 a", 28, 106, into="A")

    # Bars 88-95: only drums and voices. The horns turn the last bar toward B major.
    drums.hit(88, 0, "crash crash2", 110)
    chant = """
        a4:2> a4:1! a4! c#5:2 a4 e5:4> r | r:16 | g4:2> g4:1! g4! b4:2 g4 d5:4> r | r:16 |
        a4:2> a4:1! a4! c#5:2 e5 a5:4> g5:2 e5 | r:16 | a4+e5:4> a4+e5 b4+f#5 b4+f#5 | c#5+f#5+a#5:16> |"""
    choir.play(88, chant, 112)
    choir.play(88, shift("|".join(chant.split("|")[:6]) + "|", -12), 104)
    breath.play(88, "r:16 | r:4 e5:1 g5 a5:2/ g5:1 e5 g5:2 a5:4~ | r:16 | r:4 d5:1 g5 b5:2/ a5:1 g5 a5:2 b5:4~ | r:16 | r:4 a5:1 c#6 e6:2/ d6:1 c#6 a5:2 e6:4~ | r:16 | r:16 |", 96)
    drums.groove(88, 6, """
        clap   : 92  : ----X-------X-X-
        conga  : 92  : X-xX-xX-X-xX-xXx
        tumba  : 88  : X-----x-X---x-x-
        bongo1 : 84  : --x-xx-x--x-xxxx
        cabasa : 64  : xoXoxoXoxoXoxoXo
        cowbell: 62  : X--X--X---X-X---""")
    taiko.play(88, "a2:4> a2:2 a2 a2:4> a2:2 a2 | a2:3> a2 a2:2 a2:3> a2 a2:2 | g2:4> g2:2 g2 g2:4> g2:2 g2 | g2:3> g2 g2:2 g2:3> g2 g2:2 | a2:4> a2:2 a2 a2:4> a2:2 a2 | a2:3> a2 a2:2 a2:3> a2 a2:2 | a2:4> a2 b2> b2 | f#2:12* r:4 |", 104)
    low.blast(88, changes("A | A | G | G | A | A"), 33, 100, (0, 12))
    low.play(94, "a1+a2:8> b1+b2 | f#1+f#2:12> r:4 |", 116)
    # Thumb, fifth and octave rakes answer every shout.
    slap.play(88, """
        r:16 | a1:1/3> e2 a2! a1 e2 a2! a1:1% g2! a1:2/3 e2 g2! a2:1! g2! a1:1/2 a1 a1:1% c#3! a2! g2! e2! c#2 a1 |
        r:16 | g1:1/3> d2 g2! g1 d2 g2! g1:1% f2! g1:2/3 d2 f2! g2:1! f2! g1:1/2 g1 g1:1% b2! g2! f2! d2! b1 g1 |
        r:16 | a1:2/3> a1% a2! c#2 c#2% c#3! e2 e2% e3! a1 a1% a2! g2:1! a2! c#3! e3! a1:1/2 a1 a1 a1 g3:1! e3!> |
        r:16 | f#2:1/2> f#2 f#2 f#2 f#3:1! f#2:1/2 f#2 a#2:1! c#3! e3! f#3! r:8 |""", 118, gate=.8, shape=.4)
    short.arp(92, changes("A | A | A B | F#"), "0010010010012012", 45, 64, 3, vel=92, gate=.6)
    short.swell(92, 95.9, 60, 124)
    church.pad(94, changes("A B | F#"), 49, 73, 4, 80)
    church.swell(94, 95.9, 60, 124)
    horns.play(94, "a3+e4+a4:8 b3+f#4+b4 | f#3+c#4+a#4:8~ c#4+f#4+c#5 |", 96, gate=1)
    strings.play(94, "a4:1 b4 c#5 d5 e5 f#5 g5 a5 b5:8 | c#6:16* |", 90)
    drums.groove(94, 2, "snare : 96 : ooooooooxxxxxxxxxxxxxxxxXXXXXXXX\nkick : 104 : X---X---X---X---X---X---X-X-X-X-")
    # A held breath, two strokes on the great drums, and the headland answers.
    taiko.play(95, "r:12 f#2:2> f#2> |", 124)
    reverse.strike(s.tick(95.2), 1200, 60, 110)

    # Bars 96-111: the anthem in B and then in C, with everything the headland has.
    for bar, level, up, tune, chords in ((96, 1.0, 2, ANTHEM_LIFT, ANTHEM_LIFT_CHORDS), (104, 1.07, 3, ANTHEM, ANTHEM_CHORDS)):
        summit = changes(chords, up=up)
        choir.play(bar, tune, 108 * level, up=up, gate=1)
        choir.play(bar, harmony(tune, changes(chords), 2), 92 * level, up=up, gate=1)
        horns.play(bar, shift(tune, -12), 100 * level, up=up, gate=1)
        kalimba.arp(bar, summit, threes, 69, 88, 4, vel=70, gate=2.4)
        balafon.arp(bar, summit, fours, 57, 76, 4, vel=70, gate=1.4)
        ground_bass.bass(bar, summit, "R:3 R 5:2 8:2 .:1 7:1 5:2 a", 28, 110, into="C")
        drums.groove(bar, 8, "kick2 : 108 : X-----X---X-X---\ntom6 : 112 : X-----------X-XX\nsnare2 : 90 : ----X-------X---", level)
        drums.groove(bar, 8, fire, level)
        taiko.play(bar, "b2:4> r:6 b2:2 b2:4 | a2:4 r:12 | e2:4> r:6 e2:2 e2:4 | b2:4 r:12 | g#2:4> r:6 g#2:2 g#2:4 | a2:4 r:12 | c#2:4> r:6 c#2:2 c#2:4 | f#2:2 f#2 f#2 f#2 " + ("g2:1 g2 g2 g2 g2 g2 g2 g2 |" if up == 2 else "f#2:1 f#2 f#2 f#2 f#2 f#2 f#2 f#2 |"),
                   104 * level, up=up - 2)
        low.blast(bar, summit, 33, 112 * level, (0, 12, 19))
        church.pad(bar, summit, 50, 76, 4, 84 * level)
        short.arp(bar, summit, "0120120120120123" if up == 2 else "0121232121232123", 52, 71, 3, vel=100 * level, gate=.6)
        if up == 3:
            short.arp(bar, summit, "2101232101232101", 64, 83, 3, vel=100, gate=.6)
        choir.pad(bar, power(summit), 47, 62, 2, 90 * level)
        bells.play(bar, "a4:16> | g4 | f#4 | a4 | f#4 | b4 | f#4 | b4:8 " + ("f5 |" if up == 2 else "e5 |"), 96 * level, up=up)
    drums.hit(96, 0, "crash crash2", 116)
    drums.hit(96, 0, "kick kick2 tom6 china", 122, 8)
    drums.patch(96, 16)
    rush(strings, 104, 1, "c d e f g a b", 65, 98)
    valley = changes(ANTHEM_LIFT_CHORDS, up=2)
    piano.arp(96, valley, "0-12-31-0-12-32-", 57, 78, 4, vel=74, gate=2.6)
    strings.pad(96, valley, 57, 83, 4, 72)
    rise(103)
    # The second time it goes up once more, to C.
    strings.play(104, octaves(ANTHEM), 100, up=3, gate=1)
    piano.play(104, """
        r:4 b5+b6:2 c#6+c#7 d#6+d#7:4 b5+b6 | r:16 | r:4 f#5+f#6:2 g#5+g#6 b5+b6:4 g#5+g#6 | r:16 |
        r:4 g#5+g#6:2 b5+b6 d#6+d#7:4 b5+b6 | r:16 | r:4 g#5+g#6:2 b5+b6 e6+e7:4 b5+b6 | b5+b6:8 a#5+a#6 |""", 96, up=1)
    call.play(104, """
        f#6:3 g#6 f#6:2 d#6:8~ | c#6:3 e6 c#6:2 b5:8~ | f#6:3 g#6 f#6:2 e6:4 c#6 | d#6:12~ r:4 |
        d#6:3 f#6 g#6:2 f#6:8~ | e6:3 c#6 b5:2 e6:8~ | g#6:3 f#6 e6:2 e6:4 c#6 | f#6:16~ |""", 100, up=1)
    drums.hit(104, 0, "crash crash2", 116)
    drums.hit(104, 0, "kick kick2 tom6 china", 122, 8)
    drums.patch(112, 0)
    rise(111, 1.05)

    # Bars 112-119: everyone walks home. Two kalimbas and the birds stay.
    home = changes("Badd9 | A/B | E/B | Badd9", up=1)
    kalimba.arp(112, home, threes, 69, 88, 4, vel=70, gate=2.4, bars=7)
    balafon.arp(112, home, fours, 57, 76, 4, vel=64, gate=1.4, bars=4)
    choir.play(112, "f#5:4 b5:6~ c#6:2 d#6:4 | c#6:6~ a5:2 e5:8~ | f#5:16~ | d#5:16~ |", 86, up=1, gate=1)
    strings.pad(112, home, 57, 79, 4, 60)
    strings.pad(116, changes("Badd9 | A/B | E/B", up=1), 57, 76, 3, 50)
    strings.swell(114, 119, 112, 50)
    drums.groove(112, 4, woods, .84)
    drums.groove(116, 2, "cabasa : 48 : x-o-x-o-x-o-x-oo\ntri : 38 : x---x---x---x---\ntri2 : 40 : --x---x---x---x-")
    ground_bass.play(112, shift(riff, 3), 96)
    ground_bass.play(116, "c2:12 r:4 | c2:12 r:4 | c2:12 r:4 | c2:16 |", 86)
    call.play(116, "r:4 f#5:2 a5 b5:6~ a5:2 | f#5:3 a5 f#5:2 e5 c#5:6~ | r:2 b4 c#5 e5:4~ g#5:2 f#5 e5 | f#5:3 d#6 c#6:2 a#5:3 b5:5~ |", 84, up=1, gate=1)
    harp.arp(112, home, "0-1232-1-2343-21", 57, 78, 4, vel=60, gate=3, bars=7)
    harp.play(119, "b3:1 f#4 b4 c#5 d#5 f#5 b5 c#6 d#6:8 |", 70, up=1, gate=4)
    dusk.strike(s.tick(114), 5 * 1530, 66, 64)
    taiko.play(119, "c3:16 |", 70)
    drums.rest(23, 39, 63, 79)
    s.hush(95, 12, 4, taiko, reverse)
    s.spotlight(48, 56, breath)
    s.spotlight(96, 112, choir, horns, depth=.86)
    s.shade((8, .82), (16, .9), (24, .93), (40, .95), (48, 1), (56, .89), (64, .95), (72, .92), (80, .98), (88, 1))
    return s


def gewonn() -> Song:
    """The title motto becomes a fanfare, climbs by keys and brings the carnival with it."""
    s = Song("Flags Above the Harbor", 113, 91.33)
    trumpet = s.part("Trumpets", 1, 56, 100, 76, 48, breath=True)
    steel = s.part("Steel drums", 2, 114, 103, 50, 46, human=3)
    trombone = s.part("Trombones", 3, 57, 71, 54, 48)
    horns = s.part("Horns", 4, 60, 71, 42, 58, breath=True)
    strings = s.part("Strings", 5, 48, 80, 52, 58, human=5)
    violins = s.part("Violins", 6, 48, 77, 80, 56, human=4)
    choir = s.part("Choir", 7, 52, 68, 64, 70, human=6)
    timpani = s.part("Timpani", 8, 47, 104, 64, 54, human=2)
    short = s.part("Short strings", 9, 48, 85, 44, 34, human=3)
    drums = s.part("Drums", 10, 0, 91, 64, 26, human=3)
    bass = s.part("Bass", 11, 33, 109, 64, 8, human=3, deep=.85, enters=(10, 18, 42))
    slap = s.part("Slap bass", 11, 36, 127, 64, 10, human=2, deep=.75, enters=(14, 25.75))
    sub = s.part("Sub bass", 11, 39, 91, 64, 0, human=0)
    tuba = s.part("Tuba", 12, 58, 96, 64, 46)
    glock = s.part("Glockenspiel", 13, 9, 101, 92, 50)
    piccolo = s.part("Piccolo", 14, 72, 60, 36, 50, breath=True)
    cannon = s.part("Harbor cannons", 13, 127, 89, 64, 80, human=0, enters=34)
    crowd = s.part("Crowd", 14, 126, 64, 64, 70, human=0, enters=34)
    kalimba = s.part("Kalimba", 15, 108, 92, 34, 40, human=3, enters=10)
    taiko = s.part("Great drums", 15, 116, 70, 64, 56, human=2, enters=(0, 25.9))
    bells = s.part("Tubular bells", 16, 14, 91, 74, 66, human=0)

    fanfare = """
        g4:3> e5> d5:2 b4! c5! g5:4>~ | a4:3> f5> e5:2 c5! f5! a5:4>~ | bb4:3> g5> f5:2 d5! g5! bb5:4>~ | c6:6>~ g5:2 b5:4~ g5:2! b5! |"""
    heralds = changes("C | F | Eb | Gsus G")

    # Bars 0-3: no introduction. The motto on every trumpet in town, a step higher each time.
    trumpet.play(0, fanfare, 110)
    trombone.play(0, shift(harmony(fanfare, heralds, 2, gap=4), -12), 96)
    horns.play(0, "g4:8>~ c5 | a4:8>~ c5:4 f5 | bb4:8>~ eb5:4 g5 | g5:6>~ c5:2 d5:8 |", 104, gate=1)
    tuba.blast(0, heralds, 31, 116, (0, 12, 19))
    short.arp(0, heralds, "0120120120120123", 55, 74, 3, vel=100, gate=.7)
    violins.play(0, """
        r:8 g5:1 a5 b5 c6 d6 e6 f6 g6 | a6:8~ r | r:8 bb5:1 c6 d6 eb6 f6 g6 a6 bb6 | c7:6~ g6:2 b6:8~ |""", 98)
    thunder(timpani, 0, heralds, "X--X--X-X-xxX-xx", 114)
    thunder(taiko, 0, heralds, "X--X--X-X--X--XX", 116, 33)
    sub.bass(0, heralds, "R:8 R:4 R:4", 26, 112, gate=1)
    sub.bass(4, changes("Ab | Fm7 | Dbmaj7 | G7sus G"), "R:16", 26, 100, gate=1)
    sub.glide(9, 43, 15, (0, 0, -5, -12), 120)
    taiko.play(8, "g2:28* r:4 |", 112)
    bells.play(0, "c5:16> | f4 | eb5 | g4:8 g4 |", 98)
    choir.play(2, "eb5+g5+bb5:16~ | g5+c6:8~ g5+b5+d6 |", 100, gate=1)
    drums.groove(0, 4, "snare : 92 : X-xX-xX-XxX-XxXR\nkick : 108 : X-----X-X-------\ntom6 : 104 : X--x--X-------xx")
    for bar in range(4):
        drums.hit(bar, 0, "crash crash2", 108)

    # Bars 4-9: the horns look out to sea, then everything winds up on one low G.
    voyage = """
        c5:6~ eb5:2 ab5:8~ | g5:3 ab5 g5:2 f5:8~ | ab5:6~ f5:2 db5:4 ab4 | c5:6~ d5:2 g5:8~ |"""
    sea = changes("Ab | Fm7 | Dbmaj7 | G7sus G")
    horns.play(4, voyage, 104, gate=1)
    strings.pad(4, sea, 56, 79, 4, 70)
    violins.play(4, shift(voyage, 12), 86, gate=1)
    choir.pad(4, sea, 60, 79, 3, 72)
    tuba.blast(4, sea, 31, 92, (0, 12))
    glock.arp(4, sea, "0-1-2-3-4-5-4-3-", 79, 91, 3, vel=70, gate=3)
    thunder(timpani, 4, sea, "X-----------x-xx", 92)
    drums.groove(4, 4, "snare : 58 : x-xx-xx-x-xx-xxx\nkick : 88 : X---------------")
    drums.hit(4, 0, "crash", 92)
    ladder = changes("G | G")
    trumpet.play(8, "g4:4/3!> g4! g4! b4:4> d5:4/3! d5! d5! f5:4> | g5:2! f5! d5! f5! g5:8>~ |", 110)
    horns.play(8, "g4:16~ | b4:8~ d5 |", 106, gate=1)
    trombone.play(8, "g3+b3+d4:16 | g3+b3+f4:16 |", 100)
    tuba.play(8, "g1+g2:16> | g1+g2:16> |", 112)
    choir.play(8, "g4+b4+d5:16~ | b4+d5+g5:8~ d5+g5+b5 |", 108, gate=1)
    short.arp(8, ladder, "00100100100100100120120120120123", 55, 74, 3, vel=100, gate=.7)
    violins.play(8, "d6:1 e6 d6 c6 b5 c6 d6 e6 f6 e6 d6 e6 f6 g6 a6 b6 | g5 a5 b5 c6 d6 e6 f6 g6 a6 b6 a6 b6 c7 b6 a6 b6 |", 98)
    timpani.play(8, "g2:32*", 120)
    timpani.swell(8, 9.9, 50, 126)
    drums.groove(8, 2, "snare : 108 : ooooooooxxxxxxxxxxxxxxxxXXXXXXRR\nkick : 108 : X---X---X---X---X-X-X-X-XXXXXXXX\ntom5 : 98 : ----------------x-x-x-x-xxXXXXXX")

    verse = changes(CAST_OFF_HOME)
    walk = "R:3 5 8:2 .:2 8:1 5 3:2 5:2 | R:2 .:1 R:1 5:2 8:2 .:2 7:1 8 5:2 a"
    ripple = "0-21-2-01-2-13-2"
    carnival = """
        kick    : 108 : X---X-x-X---X-x-
        snare   : 92  : ---x--X-o--x--XR
        open    : 68  : --x---x---x---x-
        shaker  : 68  : xoXoxoXoxoXoxoXo
        conga   : 78  : --x---Xx--x---X-
        tumba   : 78  : x-------x--x----
        agogo1  : 64  : x--x----x-x-----
        agogo2  : 60  : ------x-----x-x-
        tamb    : 60  : x-x-x-x-x-x-x-xx
        cowbell : 58  : X-x-X-x-X-x-X-xx"""

    def fill(bar: int) -> None:
        drums.groove(bar, 1, "timbal1 : 108 : --------xR-xX-X-\ntimbal2 : 104 : -------------x-X\ntom4 : 98 : --------X--x--X-")
        drums.hit(bar + 1, 0, "crash crash2", 112)

    # Bars 10-17: the title theme with the whole pier dancing.
    steel.play(10, CAST_OFF_ANSWERS, 108)
    trumpet.play(10, CAST_OFF_ANSWERS, 94)
    horns.play(10, HORIZON, 100, gate=1)
    trombone.play(10, """
        r:12 e4+g4+c5:2! e4+g4+c5! | r:12 a4+c5+e5:2! a4+c5+e5! | r:8 f4+b4+d5:2 r f4+b4+d5! r | r:8 g4+c5+e5:3 g4+c5+e5:5 |
        r:12 g4+c5+e5:2! g4+c5+e5! | r:12 f#4+a4+c5:2! f#4+a4+c5! | f4+a4+c5:6 r:2 f4+b4+e5:4 g4+b4+d5 | g4+c5+e5:3> r:13 |""", 92)
    strings.play(10, "g5:16~ | a5:12~ c6:4 | b5:8~ g5 | g5:16~ | e6:16~ | d6:8~ f#6 | d6:8~ f6 | e6:16~ |", 86, gate=1)
    kalimba.arp(10, verse, ripple, 67, 86, vel=68)
    bass.bass(10, changes("C69 | Fmaj9 | G13 | C69"), walk, 31, 104)
    slap.slap(14, changes("Am9 | D9 | Dm9 G13 | C69"), "T=P-T=PxT=P-T=Pa|T=P-T=PxR=P-T=Pa|T=P-T=PaT=P-T=Pa|T=P-T=PxR=P-5=P-", 31, 106, into="F")
    tuba.blast(10, verse, 31, 90, (0, 12))
    thunder(timpani, 10, verse, "X-----x-X-------", 98)
    drums.groove(10, 8, carnival)
    drums.hit(10, 0, "crash crash2", 116)
    fill(17)

    # Bars 18-25: the harbor theme at full width, turning up a tone.
    wide = changes(HARBOR_RISING_CHORDS)
    violins.play(18, octaves(HARBOR_RISING, 12), 100, gate=1)
    strings.play(18, HARBOR_RISING, 92, gate=1)
    horns.play(18, UNDERTOW_RISING, 106, gate=1)
    choir.pad(18, wide, 60, 79, 4, 80)
    trombone.pad(18, changes("Fmaj7 | Em7 | Dm7 G7 | Cmaj7 C7 | Fmaj7 | F#m7b5 B7 | Em7 | A7sus A7"), 52, 69, 3, 72)
    tuba.blast(18, wide, 29, 96, (0, 12))
    short.arp(18, wide, "0120120120121232", 52, 71, 3, vel=94, gate=.7)
    steel.play(18, """
        r:12 e5:1 g5 a5 c6 | r:16 | r:12 g5:1 a5 b5 d6 | e6:4* r:12 | r:12 e5:1 g5 a5 c6 | r:16 | r:8 b5:1 d6 f#6 e6 d6 b5 a5 g5 | e6:8* c#6* |""", 88)
    kalimba.arp(18, wide, "0121321012132123", 67, 86, vel=66)
    bass.bass(18, wide, "R:6 5:2 R:4 5:2 a", 31, 102)
    thunder(timpani, 18, changes("Fmaj9 | Em7 | Dm9 G13 | Cmaj9 C9 | Fmaj9 | F#m7b5 B7b9 | Em9"), "X-----x-x---x-xx", 98)
    timpani.play(25, "a2:12* r:4 |", 118)
    timpani.swell(25, 25.72, 50, 126)
    timpani.control(s.tick(25.95), 11, 114)
    drums.groove(18, 7, carnival, .96)
    drums.groove(25, 1, "snare : 100 : --------ooxxXXXX\nkick : 104 : X---X---X---X---")

    # Bars 26-33: the theme in D. Trumpets take the descant and the horns take the horizon.
    finale = changes(CAST_OFF_HOME, up=2)
    steel.play(26, CAST_OFF_ANSWERS, 114, up=2)
    violins.play(26, octaves(CAST_OFF_ANSWERS, 12), 96, up=2, gate=1)
    piccolo.play(26, shift(CAST_OFF_ANSWERS, 12), 88, up=2)
    trombone.play(26, harmony(CAST_OFF_ANSWERS, verse, 2, gap=4), 92, up=-10)
    trumpet.play(26, """
        r:8 a4:2! a4:1! a4! d5:4> | b5:6~ a5:2 g5:8~ | c#6:3 b5 a5:2 e5:4 g5 | f#5:6~ a5:2 d6:8~ |
        r:8 b4:2! b4:1! b4! f#5:4> | g#5:6~ b5:2 e5:8~ | b4:6 c#5:2 e5:4 g5:2! a5! | b5:3 a5 f#5:2 d6:4> r |""", 106)
    horns.play(26, HORIZON, 110, up=2, gate=1)
    choir.pad(26, finale, 60, 81, 4, 88)
    strings.pad(26, finale, 57, 81, 4, 74)
    short.arp(26, finale, "0121232101212321", 52, 71, 3, vel=102, gate=.7)
    glock.play(26, "a6:4 f#6:2 d6 a6:4 r | b6:4 g6:2 d6 b6:4 r | c#7:4 a6:2 e6 c#7:4 r | a6:4 f#6:2 d6 a6:4 r | a6:4 f#6:2 d6 a6:4 r | b6:4 g#6:2 e6 b6:4 r | b6:4 g6:2 e6 c#7:4 r | a6:4 f#6:2 d6 a6:4 r |", 76)
    slap.slap(26, finale, "T=PDT=PDT=PDTPaP|T=PDT=PDR=P-H=Pa|T=PDT=PDT=PDTPaP|T=PDR=P-DDDDP-Pa", 31, 110)
    slap.play(25, "r:12 a1:1/2> a1 a1 a1 a1 a1 a2:1!> |", 120, gate=.8, shape=.4)
    thunder(taiko, 26, finale, "X---X-X-X---X-XX", 112, 33)
    tuba.blast(26, finale, 31, 108, (0, 12))
    bells.play(26, "d5:16> | g4 | a4 | d5 | b4 | e5 | e5:8 a4 | d5:16 |", 92)
    thunder(timpani, 26, finale, "X-------X---x-xx", 110)
    drums.groove(26, 8, carnival + "\nride : 66 : x-x-x-x-x-x-x-x-\ntom6 : 112 : X-------X-----xx\nkick2 : 108 : X---X---X-X-X---", 1.05)
    drums.hit(26, 0, "crash crash2 china", 120)
    drums.hit(30, 0, "crash", 108)
    fill(33)

    # Bars 34-42: the fanfare in D over the carnival, then B flat, C and the last word.
    crown = shift(fanfare, 2) + [Note(n.start + 64, *(n.length, n.pitches, n.marks)) for n in parse("""
        f5:2!> f5:1! f5! bb5:4> d5:2! f5! bb5:4>~ | g5:2!> g5:1! g5! c6:4> e5:2! g5! c6:4>~ |
        d6:6>~ a5:2 b5:4 a5:2! f#5! | bb5:4> f5:2! bb5! c6:4> g5:2! c6! | d6:16>~ |""")]
    march = changes("D | G | F | Asus A | Bb | C | D | Bb C | D")
    trumpet.play(34, crown, 114)
    trombone.play(34, shift(harmony(crown, march, 2, gap=4), -12), 100)
    horns.play(34, """
        a4:8>~ d5 | b4:8>~ d5:4 g5 | c5:8>~ f5:4 a5 | a5:6>~ d5:2 e5:8 | d5:8>~ f5 | e5:8>~ g5 | a4:3> f#5> e5:2 c#5! d5! a5:4>~ | f5:8> g5 | f#4+a4+d5:16> |""", 112, gate=1)
    violins.play(34, """
        r:8 a5:1 b5 c#6 d6 e6 f#6 g6 a6 | b6:8~ r | r:8 c6:1 d6 e6 f6 g6 a6 b6 c7 | d7:6~ a6:2 c#7:8~ |
        bb5:1 c6 d6 f6 bb6 f6 d6 f6 bb6 f6 d6 f6 d6:4 | c6:1 d6 e6 g6 c7 g6 e6 g6 c7 g6 e6 g6 e6:4 |
        f#6:8~ a6 | bb6:8~ c7 | d6+a6+d7:16~ |""", 104, gate=1)
    strings.pad(34, march, 57, 81, 4, 82)
    choir.play(34, """
        f#5+a5+d6:16~ | g5+b5+d6 | f5+a5+c6 | e5+a5+d6:8~ e5+a5+c#6 | f5+bb5+d6:16~ | g5+c6+e6 | f#5+a5+d6 | f5+bb5+d6:8> g5+c6+e6 | f#5+a5+d6+f#6:16> |""", 106, gate=1)
    short.arp(34, changes("D | G | F | Asus A | Bb | C | D | Bb C"), "0121232121232123", 52, 71, 3, vel=106, gate=.7)
    short.arp(34, changes("D | G | F | Asus A | Bb | C | D | Bb C"), "2101012101012101", 64, 83, 3, vel=100, gate=.7)
    choir.pad(34, power(changes("D | G | F | Asus A | Bb | C | D | Bb C")), 48, 62, 2, 76)
    tuba.blast(34, march, 31, 118, (0, 12))
    slap.slap(34, changes("D | G | F | Asus A | Bb | C | D | Bb C"), "T-xTPxT-PxTTPxTP|DxPTDxP-RxPTDxPP|T-xTPxT-PxDTPxHP|DxPTRxPTDxPTRxPP", 31, 114)
    thunder(taiko, 34, changes("D | G | F | Asus A | Bb | C | D | Bb C"), "X---X-X-X---X-XXX---X-X-X-X-XXXX", 116, 33)
    taiko.play(42, "d2+a2:4> d2+a2:2 d2+a2:1 d2 d2+a2:8> |", 122)
    bass.play(42, "d2:16> |", 118)
    steel.play(34, """
        r:8 f#5:1 a5 b5 d6 f#6:4* | r:16 | r:8 f5:1 a5 c6 f6 a5:4* | r:16 | bb4:16* | c5:16* | f#6:8* d6 | d6:8* e6* | d5+f#5+a5+d6:16* |""", 102)
    bells.play(34, "d5:16> | g4 | f4 | a4:8 e5 | bb4:8 f5 | c5 g5 | d5:4 a5 d5 a5 | bb4:8 c5 | d4+d5:16> |", 104)
    thunder(timpani, 34, changes("D | G | F | Asus A | Bb | C | D | Bb C"), "X---X-X-X-------X---X-X-X---XXXX", 116)
    timpani.play(42, "d3+d2:16*", 122)
    # Cannons over the harbor, bells, and the whole town on the pier.
    cannon.play(34, "c2:8> r | r:16 | d2:8> r | r:16 | bb1:8> r | c2:8> r | d2:4> r:4 d2:4> r:4 | bb1:4> r:4 c2:4> r:4 | d2:4>> e2:4> c2:2> f2:2> d2:4> |", 120, gate=1.6)
    crowd.play(36, "c4+g4:32 | d4+a4:32 | c4+f4:32 | d4+a4+d5:16 |", 100, gate=1)
    crowd.swell(36, 41.5, 40, 118)
    drums.groove(34, 7, carnival + "\ntom6 : 114 : X-------X-----xx\nkick2 : 110 : X---X---X-X-X---\nclap : 96 : ----X-------X---", 1.08)
    drums.groove(41, 1, "snare : 114 : X-xxXxxxX-xxXXRR\nkick : 114 : X---X---X---XXXX\ntom4 : 104 : ------x-----xxXX")
    for bar in (34, 36, 38, 40, 41):
        drums.hit(bar, 0, "crash", 104)
    drums.hit(41, 8, "crash2", 112)
    drums.hit(42, 0, "crash crash2 kick kick2 tom6 china", 127, 16)
    s.hush(25, 12, 4, slap)
    s.spotlight(10, 18, steel, trumpet)
    s.spotlight(26, 34, steel, violins)
    s.spotlight(34, 42, trumpet)
    return s


def pleite() -> Song:
    """The bank forecloses. A honky-tonk piano, one muted trumpet and the title motto in minor."""
    s = Song("Empty Quay", 83, 102.18, swing=.54)
    piano = s.part("Honky-tonk piano", 1, 3, 115, 56, 40, human=7, touch=1.15)
    bass = s.part("Upright bass", 2, 32, 122, 64, 14, lag=5, deep=.8, touch=1.15)
    trumpet = s.part("Muted trumpet", 3, 59, 104, 76, 60, lag=6, breath=True, touch=1.06)
    clarinet = s.part("Clarinet", 4, 71, 88, 46, 54, lag=4, breath=True)
    strings = s.part("Strings", 5, 48, 94, 50, 66, human=7)
    cello = s.part("Cello", 6, 42, 85, 84, 58, breath=True)
    trombone = s.part("Trombone", 7, 57, 99, 70, 50, breath=True)
    vibes = s.part("Vibraphone", 8, 11, 108, 92, 60)
    horn = s.part("Far horn", 9, 58, 75, 30, 110, human=0)
    drums = s.part("Brushes", 10, 40, 95, 64, 34, lag=5, human=5, touch=1.04)
    accordion = s.part("Accordion", 11, 21, 114, 38, 44, human=5, touch=1.02)
    taiko = s.part("Great drums", 11, 116, 85, 64, 70, human=3, enters=20)
    sea = s.part("Harbor", 12, 122, 78, 64, 40)
    basses = s.part("Double basses", 12, 43, 105, 64, 60, human=5, deep=.9, enters=10)

    bells = s.part("Funeral bells", 9, 14, 97, 40, 84, human=0, enters=19)
    farewell = s.part("Horn, further out", 9, 58, 81, 24, 116, human=0, enters=31.6)
    horns = s.part("Horns", 13, 60, 75, 36, 62, breath=True, enters=18)
    low = s.part("Low brass", 14, 58, 86, 64, 52, enters=18)
    phone = s.part("Telephone", 15, 124, 99, 104, 80, human=0, enters=(0, 31))
    timpani = s.part("Timpani", 15, 47, 98, 64, 60, enters=18)
    choir = s.part("Choir", 16, 52, 71, 64, 76, human=6, enters=18)

    quay = changes("Am9 | Am/G | F#m7b5 | Fmaj7 E7b9 | Dm9 | Am/C | B7b9 | E7sus E7b9")
    motto = """
        e4:4 c5 b4:2 g#4 a4:4~ | r:4 a4:2 b4 c5:4 e5 | e5:6~ d5:2 c5:4 a4 | c5:4 a4 g#4:6~ e4:2 |
        f4:4 d5 c5:2 a4 b4:4~ | c5:6~ b4:2 a4:4 e5 | f#5:4 d#5 c5:2 b4 a4:4 | b4:6~ a4:2 g#4:8~ |"""
    shuffle = """
        ride   : 84 : x---x-x-x---x-x-
        pedal  : 72 : ----x-------x---
        snare  : 84 : --o-o-o-X-o-o-oo
        kick   : 92 : X-------------o-"""

    # Bars 0-3: piano alone on the pier, and a ship that is already leaving.
    sea.strike(s.tick(0), 5 * 1500, 60, 66)
    horn.play(0, "r:8 a1+e2:8~ | r:16 | r:16 | r:8 a1+e2:8~ |", 82, gate=.96)
    piano.play(0, """
        a3+e4:4 g4+b4 c5:2 b4 g4:4 | g3+e4:4 a4+c5 b4:2 a4 e4:4 | f#3+e4:4 a4+c5 e5:3^ d5:1 c5:2 a4 | f3+c4+e4:6 a4:2 e3+d4+g#4:4 b4:2 f4 |""", 82, gate=1.05, strum=10)

    # The bank is calling. Nobody picks up, and it tries again at the very end.
    phone.play(1, "r:12 a5:4 | r:16 | a5:4 r:12 |", 56, gate=.9, shape=0)
    phone.play(32, "r:8 a5:4 r:4 |", 46, gate=.9, shape=0)

    # Bars 4-11: the motto on muted trumpet.
    stroll = "x-----o-x-x---o-"
    trumpet.play(4, motto, 86, gate=1)
    piano.comp(4, quay, stroll, 55, 72, 4, 78, gate=.9, strum=12)
    strings.pad(6, changes("F#m7b5 | Fmaj7 E7b9 | Dm9 | Am/C | B7b9 | E7sus E7b9"), 53, 72, 3, 52)
    strings.swell(6, 11.9, 56, 112)
    strings.swell(12, 12.1, 112, 114)
    piano.play(5, "r:16 | r:12 e5:1^ g5 a5 e5 | r:8 d5+f5:2 r d5+f5 r | r:16 | r:12 a5:1^ g5 e5 c5 | r:16 | r:8 d5+f5:4 b4+d5 |", 70)
    bass.bass(4, quay, "R:6 .:2 5:4 R:2 a", 28, 98)
    drums.groove(4, 8, shuffle, .92)
    vibes.play(4, "r:16 | r:16 | r:8 e5+a5:8 | r:16 | r:16 | r:8 e5+c6:8 | r:16 | r:8 f5+b5:8 |", 66, gate=1.3)

    # Bars 12-19: clarinet and accordion, with the trumpet shrugging in the gaps.
    clarinet.play(12, """
        e4:4 c5:3 b4:1 b4:2 g#4 a4:4~ | r:2 a4:1 b4 c5:2 d5 e5:4 g5 | e5:4~ f#5:1 e5 d5:2 c5:3 b4:1 a4:4 | c5:1 b4 a4:2 e5:4 d5:2 b4 g#4:4 |
        f4:4 d5:3 c5:1 c5:2 a4 f5:4~ | e5:4~ g5:1 e5 c5:2 a4:4 e5 | f#5:3 a5:1 f#5:2 d#5 c5 b4 a4:4 | b4:4~ d5:2 f5 e5 d5 b4 g#4 |""", 92, gate=1)
    accordion.pad(12, quay, 57, 75, 3, 56)
    accordion.swell(12, 20, 74, 112)
    trumpet.play(12, "r:16 | r:16 | r:16 | r:12 e5:2 d5 | c5:4\\ r:12 | r:16 | r:12 d#5:2! f#5! | r:16 |", 78)
    piano.comp(12, quay, stroll, 55, 72, 4, 78, gate=.9, strum=12)
    bass.bass(12, quay, "R:4 5:2 8:2 .:2 5:2 R:2 5", 28, 100)
    drums.groove(12, 8, shuffle)
    cello.play(16, "a3:16~ | g3:12~ e3:4 | f#3:8~ d#3 | e3:16~ |", 78, gate=1)
    drums.groove(19, 1, "snare : 74 : --------o-x-xoxX\ntom4 : 70 : ----------x--x--")

    # Bars 20-27: the grand, self-pitying middle.
    sorrow = changes("Fmaj9 | G6 | Em7 | Am9 | Dm9 | Bm7b5 | E7sus | E7b9")
    lament = """
        a5:6~ g5:2 e5:4 c5 | b4:6~ d5:2 g5:8~ | g5:4 f#5:2 e5 b4:8~ | c5:6~ e5:2 a5:8~ |
        f5:4 e5:2 d5 a5:4 f5 | d5:4 f5:2 a5 b5:4 a5 | a5:4 b5:2 a5 e5:8~ | g#5:4 b5 d6 f6 |"""
    strings.play(20, octaves(lament), 94, gate=1)
    strings.pad(20, sorrow, 52, 69, 3, 60)
    cello.play(20, "f3:8~ a3:4 c4 | b3:8~ g3 | g3:8~ e3 | e3:8~ c4 | a3:8~ f3 | f3:8~ d4 | b3:8~ a3 | g#3:16~ |", 88, gate=1)
    piano.arp(20, sorrow, "0-1-2-3-2-1-2-3-", 57, 76, vel=66, gate=3)
    bass.bass(20, sorrow, "R:8 5:4 R:2 5", 28, 102)
    drums.groove(20, 7, "ride : 68 : x-x-x-x-x-x-x-x-\nsnare : 78 : --o---o-X-o---oo\nkick : 88 : X-----x-------x-\npedal : 54 : ----x-------x---")
    drums.hit(20, 0, "crash", 84)
    clarinet.play(22, "r:8 b5:2 a5 g5:4 | r:8 c6:2 b5 a5:4 | r:16 | r:8 f5:2 a5 d6:4 | r:8 d6:2 b5 a5:4 | r:16 |", 82)
    trombone.play(26, "e3:16~ | e3:8~ d4 |", 80, gate=1)
    drums.groove(27, 1, "snare : 88 : ooooooxxxxxxXX--\ntom5 : 80 : --------x---x---")

    # Nobody has ever been this ruined: horns, choir, bells and drums, then a sudden hush.
    timpani.play(19, "e3:16*", 96)
    timpani.swell(19, 19.9, 40, 122)
    horns.play(20, "c5:8~ a4:4 e5 | d5:12~ b4:4 | b4:8~ g4:4 e4 | c5:8~ b4:4 a4 | a4:8~ d5:4 f5 | f5:8~ d5 | d5:8~ b4 | d5:8~ g#4 |", 104, gate=1)
    choir.pad(20, sorrow, 60, 81, 4, 82)
    choir.pad(20, power(sorrow), 45, 60, 2, 84)
    choir.swell(26, 27.9, 96, 126)
    low.blast(20, sorrow, 28, 108, (0, 12, 19))
    thunder(timpani, 20, changes("Fmaj9 | G6 | Em7 | Am9 | Dm9 | Bm7b5 | E7sus"), "X-------x---x-x-", 104)
    timpani.play(27, "e3:16*", 118)
    bells.play(20, "a4:16> | g4 | e4 | a4 | f4 | b4 | e4:8 e4 | e4 g#4 |", 96)
    basses.play(12, "a1:16~ | g1 | f#2 | f1:8~ e1 | d2:16~ | c2 | b1 | e1:16~ |", 84, gate=1)
    basses.play(20, "f1:16~ | g1 | e1 | a1 | d2 | b1 | e1:16~ | e1:16* |", 112, gate=1)
    basses.play(28, "a1:16~ | f1 | b1:8~ e1 | a1:16~ | a1:16~ |", 78, gate=1)
    thunder(taiko, 20, sorrow, "X-------X-----x-", 108, 33)
    taiko.play(27, "e2:16* |", 110)
    drums.hit(20, 0, "kick kick2 tom6", 118, 8)
    drums.hit(24, 0, "crash", 96)

    # Bars 28-32: the motto once more, slower, and a trombone with no tact.
    s.ritard(28, 32, 80, 58)
    s.tempo(32, 50)
    last = changes("Am9 | Fmaj7 | B7b9 E7b9 | Am")
    trumpet.play(28, "e4:4 c5 b4:2 g#4 a4:4~ | r:4 a4:2 c5 e5:6~ d5:2 | c5:4 a4 b4 g#4 | a4:16~ |", 90, gate=1)
    piano.comp(28, changes("Am9 | Fmaj7 | B7b9 E7b9"), "X-------x-------", 55, 72, 4, 66, strum=16)
    bass.bass(28, last, "R:8 5:8", 28, 94, bars=3)
    bass.play(31, "a1:8 e2:4 a1 | a1:16 |", 92)
    drums.groove(28, 3, "ride : 54 : x---x-x-x---x-x-\nsnare : 48 : --------x-------")
    strings.pad(28, last, 57, 76, 3, 50)
    strings.swell(28, 32.5, 104, 50)
    trombone.play(31, "r:4 d#4:4/ d4/ c#4/ | c4:7~\\ r:9 |", 80)
    piano.play(31, "a3+e4+c5:16 | a2+e3+c4+b4:8 r:4 e6+a6:4 |", 74, gate=1.1, strum=24)
    vibes.play(32, "r:12 b5+e6:4 |", 60, gate=2)
    farewell.play(32, "r:2 a1+e2:14~ |", 70)
    drums.hit(32, 12, "tri2", 62, 8)
    s.hush(27, 12, 4)
    return s


def endeloop() -> Song:
    """The party after the party. The title theme moves to the piano and the last bar leads into the first."""
    s = Song("Lamps Along the Pier", 110, 84 * 240 / 110)
    piano = s.part("Piano", 1, 0, 115, 60, 38, touch=1.18)
    steel = s.part("Steel drums", 2, 114, 114, 50, 48, human=3)
    marimba = s.part("Marimba", 3, 12, 87, 90, 36, human=3)
    kalimba = s.part("Kalimba", 4, 108, 93, 32, 44, human=3)
    bass = s.part("Finger bass", 5, 33, 121, 64, 6, lag=3, human=3, deep=.85, enters=(0, 52, 68), touch=1.03)
    slap = s.part("Slap bass", 5, 36, 127, 64, 8, human=2, deep=.75, enters=(36, 59.75))
    strings = s.part("Strings", 6, 48, 82, 48, 60, human=6)
    guitar = s.part("Nylon guitar", 7, 24, 103, 100, 34, human=3)
    flute = s.part("Flute", 8, 73, 76, 42, 50, breath=True)
    choir = s.part("Choir", 9, 52, 78, 64, 64, human=6)
    drums = s.part("Drums", 10, 0, 114, 64, 22, human=3, touch=1.09)
    accordion = s.part("Accordion", 11, 21, 85, 80, 40)
    taiko = s.part("Great drums", 11, 116, 79, 64, 52, human=3, enters=51.9)
    timpani = s.part("Timpani", 12, 47, 103, 64, 50)

    horns = s.part("Horns", 13, 60, 67, 36, 58, breath=True)
    low = s.part("Low brass", 14, 58, 84, 64, 46)
    short = s.part("Short strings", 15, 48, 78, 44, 34, human=3)
    bells = s.part("Tubular bells", 16, 14, 82, 84, 66, human=0)
    ocarina = s.part("Ocarina", 12, 79, 92, 56, 62, breath=True, enters=68)
    call = s.part("Pan flute", 13, 75, 96, 30, 64, breath=True, enters=68)
    trumpet = s.part("Trumpet", 14, 56, 112, 88, 48, breath=True, enters=68)
    voices = s.part("Voices", 15, 53, 92, 72, 58, human=5, enters=68)
    vibes = s.part("Vibraphone", 16, 11, 112, 96, 48, enters=68)

    pier = changes("C69 | C69 | Fmaj9 | G9sus")
    verse, asks, chorus = changes(CAST_OFF_HOME), changes(CAST_OFF_CHORDS), changes(HARBOR_CHORDS)
    rising = changes(HARBOR_RISING_CHORDS)
    # The last chorus stands in D and steps back down to the vamp in its closing beat.
    finale = changes("D69 | Gmaj9 | A13 | D69 | Bm9 | E9 | Em9 A13 | D69:12 G13:4")
    ripple = "0-21-2-01-2-13-2"
    walk = "R:3 5 8:2 .:2 8:1 5 3:2 5:2 | R:2 .:1 R:1 5:2 8:2 .:2 7:1 8 5:2 a"
    soft = """
        kick    : 96 : X-----x-X-----x-
        stick   : 76 : ---x--X----x--X-
        hat     : 58 : x-x-x-x-x-x-x-x-
        shaker  : 58 : xoXoxoXoxoXoxoXo
        conga   : 70 : --x---Xx--x---X-
        tumba   : 70 : x-------x--x----
        block1  : 50 : X--X--X---X--X--"""
    dance = soft + """
        snare   : 80 : ---x--X-o--x--Xo
        open    : 60 : --x---x---x---x-
        agogo1  : 58 : x--x----x-x-----
        agogo2  : 54 : ------x-----x-x-
        tamb    : 54 : x-x-x-x-x-x-x-xx"""

    def band(bar: int, chords: Changes, drive: str = soft, level: float = 1.0, bars: int = 0) -> None:
        total = bars or chords.steps // 16
        kalimba.arp(bar, chords, ripple if drive is soft else "0121321012132123", 67, 86, vel=66 * level, bars=total)
        marimba.comp(bar, chords, "x--x--x---x-x---", 55, 74, 2, 68 * level, bars=total)
        if bar in (44, 60):
            slap.slap(bar, chords, "T===P-xT5=xP-xTP|T==xP-T=-xT=P-xa|T===P-xT5=xPtPpP|T=T=P-xTDxP-R=Pa", 31, 104 * level, bars=total, into="F" if bar == 44 else "C")
        else:
            bass.bass(bar, chords, walk, 31, 96 * level, bars=total)
        drums.groove(bar, total, drive, level)

    def fill(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "timbal1 : 98 : xXRX\nsnare : 74 : --xX", level)
            drums.hit(bar + 1, 0, "crash", 76 * level)
            return
        drums.groove(bar + .5, .5, "timbal1 : 100 : xR-xX-X-\ntimbal2 : 96 : -----x-X\nsnare : 72 : --x--xRX", level)
        drums.hit(bar + 1, 0, "crash", 84 * level)

    # Bars 0-19: the groove is already going when the credits start. Piano, then steel.
    band(0, pier)
    strings.pad(0, pier, 57, 76, 3, 48)
    guitar.comp(0, pier, "--xo--x---xo--x-", 57, 74, 3, 62, gate=.7, strum=8)
    piano.play(2, "r:16 | r:8 g4:2 a4 b4 d5 |", 84)
    piano.play(4, octaves(CAST_OFF_ANSWERS, 12), 88)
    band(4, verse)
    guitar.comp(4, verse, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    steel.play(12, CAST_OFF_ASKS, 100)
    piano.play(12, """
        r:12 e5+g5:2! e5+g5! | r:16 | r:8 f5:1 a5 b5 d6 f6:4 | r:8 e6:1 c6 a5 g5 e5:4 | r:12 g5+b5:2! g5+b5! | r:16 | r:8 a5:1 c6 e6 c6 a5:4 | r:8 d5+f5:2 e5+g5 f5+a5 g5+b5 |""", 80)
    band(12, asks, dance)
    strings.pad(12, asks, 57, 76, 3, 50)
    guitar.comp(12, asks, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    fill(19)

    # Bars 20-35: the harbor theme, then a piano solo.
    piano.play(20, octaves(HARBOR, 12), 88, gate=1)
    strings.pad(20, chorus, 55, 79, 4, 60)
    strings.swell(20, 28, 80, 114)
    accordion.play(20, harmony(HARBOR, chorus), 66, gate=1)
    guitar.arp(20, chorus, "0-1-2-3-1-2-3-2-", 55, 74, vel=64, gate=2.4)
    band(20, chorus, soft)
    piano.play(28, """
        r:2 e5:1 g5 a5:2 g5 c6:3 a5:1 g5:2 e5 | a5:1 c6 e6 c6 a5:2 g5 f5:1 e5 d5 c5 a4:4 | b4:1 d5 f5 a5 b5:3 a5:1 f5:2 d5 b4:4 | g5+e6:3! g5+e6! g5+d6:2! r e5+c6:6 |
        c6:1 b5 a5 e5 g5:2 b5 d6:1 c6 b5 a5 g5:4 | f#5:2 a5:1 c6 e6:4 d6:2 c6:1 a5 f#5:2 e5 | f5:1 a5 c6 e6 d6:2 c6 b5:1 d6 f6 e6 d6 b5 a5 g5 | e5+g5+c6:3> e5+g5+c6 g5:2 r:4 g4:2 b4 |""", 94)
    piano.comp(28, verse, "x-----x-------x-", 52, 67, 3, 56, gate=.6, push=2)
    band(28, verse, dance)
    guitar.comp(28, verse, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    fill(35)

    # Bars 36-51: marimba and steel chase each other, then a steel solo.
    street = changes("C6 | Bb/C | F/C | C6 | C6 | Bb/C | F/C | G13")
    marimba.play(36, """
        r:2 g5:1 a5 c6:2 a5 g5:3 e5 g5:2 | r:16 | r:2 a5:1 bb5 c6:2 a5 f5:3 a5 c6:2 | r:16 |
        r:2 g5:1 a5 c6:2 e6 d6:3 c6 a5:2 | r:16 | a5:1 bb5 c6 d6 f6:2 c6 a5:3 f5 a5:2 | r:16 |""", 100)
    steel.play(36, """
        r:16 | r:4 bb5:3 a5 g5:2 f5:4 | r:16 | g5:3 e5 c5:2 g4:4 r | r:16 | r:4 f6:3 d6 bb5:2 g5:4 | r:16 | g5:3 a5 c6:2 d6:8* |""", 98)
    choir.play(36, "r:16 | r:8 d5+f5:3 d5+f5:5 | r:16 | r:8 e5+g5:3 c5+e5:5 | r:16 | r:8 f5+bb5:3 d5+f5:5 | r:16 | d5+g5:3 d5+g5 e5+a5:2 f5+b5:8 |", 96)
    kalimba.arp(36, street, ripple, 67, 86, vel=68)
    slap.slap(36, street, "T-xTPxT-P-xTHxPa|DxPTxPD-PxTTRxPp|TxPTxPT-PxTTHx5P|T-xTPxRTPxDTPpPa", 31, 106)
    drums.groove(36, 8, dance + "\nclap : 70 : ----X-------X-X-")
    piano.comp(36, street, "--x---x---x---x-", 60, 77, 3, 64, gate=.4)
    steel.play(44, """
        g5:1 a5 c6 a5 g5:2 e5 r g5:1 a5 c6:2 d6 | e6:3 c6 a5:2 f5:3 a5 c6:2 | d6:1 b5 g5 f5 d5:2 f5 b5:1 d6 f6 d6 b5:4 | c6:6* g5:2 e5 g5 c6:4* |
        a5:1 c6 e6 c6 g5 c6 e6 c6 a5:2 g5 e5 g5 | f#5:3 a5 c6:2 e6:6* d6:2 | f6:1 e6 d6 c6 a5:2 c6 b5:1 d6 g6 f6 d6:2 b5 | c6:3 g5 e5:2 c6:4* r |""", 104)
    band(44, verse, dance, 1.02)
    piano.comp(44, verse, "x--x--x---x-x---", 57, 76, 4, 66, gate=.5)
    guitar.comp(44, verse, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    strings.pad(44, verse, 60, 79, 3, 52)
    fill(51)

    # Bars 52-67: harbor theme on strings and flute, then everyone on the motto.
    strings.play(52, octaves(HARBOR_RISING, 12), 88, gate=1)
    flute.play(52, lifted(HARBOR_RISING, rising, 6 * 16, -12)[0], 86, up=12, gate=1)
    choir.pad(52, rising, 57, 78, 3, 60)
    piano.arp(52, rising, "0121321012132123", 60, 79, vel=66, gate=1.8)
    guitar.arp(52, rising, "0-1-2-3-1-2-3-2-", 55, 74, vel=62, gate=2.4)
    band(52, rising, dance)
    horns.play(52, UNDERTOW_RISING, 98, gate=1)
    short.arp(52, rising, "0120120120121232", 50, 69, 3, vel=88, gate=.7)
    low.blast(52, rising, 29, 94, (0, 12, 19))
    thunder(timpani, 52, rising, "X-----x-x-------", 88)
    timpani.play(59, "r:4 a2:8* r:4 |", 102)
    fill(59)
    steel.play(60, CAST_OFF_ANSWERS, 108, up=2)
    piano.play(60, octaves(CAST_OFF_ANSWERS, 12), 90, up=2)
    flute.play(60, harmony(CAST_OFF_ANSWERS, verse, gap=4), 82, up=14)
    thunder(taiko, 52, rising, "X-----X---------", 96, 33)
    thunder(taiko, 60, finale, "X--X--X-X-----XX", 108, 33)
    slap.play(59, "r:12 a3:1!> g3! e3! c#2> |", 118, gate=.8, shape=.4)
    choir.pad(60, finale, 60, 81, 4, 68)
    strings.play(60, "g5:16~ | a5:12~ c6:4 | b5:8~ g5 | g5:16~ | e6:16~ | d6:8~ f#6 | d6:8~ f6 | e6:12~ r:4 |", 84, up=2, gate=1)
    band(60, finale, dance, 1.06)
    horns.play(60, HORIZON, 108, up=2, gate=1)
    short.arp(60, finale, "0120120120121232", 52, 71, 3, vel=98, gate=.7)
    short.arp(60, finale, "2102102102101232", 64, 83, 3, vel=90, gate=.7)
    low.play(60, """
        d3:3 a2 d2:2 r:8 | g2:3 d3 g2:2 r:8 | a2:3 e3 a2:2 r:8 | d3:3 a2 d2:2 r:8 |
        b2:3 f#3 b2:2 r:8 | e3:3 b2 e2:2 r:8 | e2:3 b2 e3:2 a2:3 e3 a2:2 | d2:3 a2 d3:6 g2:4 |""", 104)
    bells.play(60, "d5:16> | b4 | c#5 | d5 | b4 | g#4 | e5:8 c#5 | d5:12 r:4 |", 90)
    drums.hit(60, 0, "crash crash2 kick2 tom6", 116)
    drums.groove(60, 8, "kick2 : 100 : X-----x-X-----x-\ntom6 : 104 : X--X----------XX\nclap : 88 : ----X-------X---")
    rush(flute, 52, 1, "f g a b c d e", 77, 90)

    # Bars 68-83: a curtain call. Every place on the island walks past the lamps with its own tune.
    band(68, pier, dance, bars=8)
    guitar.comp(68, pier, "--xo--x---xo--x-", 57, 74, 3, 62, gate=.7, strum=8, bars=16)
    strings.pad(68, pier, 57, 76, 3, 50, bars=16)
    piano.comp(68, pier, "x--x--x---x-x---", 57, 76, 4, 62, gate=.5, bars=12)
    # The anthem from the headland, the market, the strand, the ferry, the water, the last boat, then the sailor's own.
    call.play(68, "g5:4 c6:6~ d6:2 e6:4 | d6:6~ c6:2 g5:8~ |", 96, gate=1)
    trumpet.play(70, "r:4 e4:2 a4 b4 c5:4 b4:2 | g4:4 b4:2 d5:6~ r:4 |", 90)
    voices.play(72, "r:2 e4+g4 g4+c5:3 a4+d5:1 c5+e5:4 a4+d5:2 g4+c5 | e4+a4:4 r:2 e4+g4 g4+c5:3 a4+d5:1 c5+e5:2 e5+g5 |", 96)
    vibes.play(74, "a4:2 c5:1 d5 r e5:2 g5:1 e5:2 d5:1 c5 a4:4 | r:4 g4:1 a4 c5 d5:3 c5:2 r:4 |", 118)
    ocarina.play(76, "r:4 c5:4~ e5:2 g5:6~ | a5:2 g5 e5:12~ | r:4 a4:2 c5 f5:4~ e5:2 c5 | d5:6~ c5:2 a4:8~ |", 94, gate=.98)
    steel.play(80, "g4:3 e5 d5:2 b4 c5:6 | r:16 | a4:3 f5 e5:2 c5 d5:6 | r:16 |", 94)
    piano.play(80, "r:16 | g5:3 e6 d6:2 b5 c6:6 | r:16 | a5:3 f6 e6:2 c6 d6:6 |", 84)
    # They wave once more, all together and from further off.
    call.play(80, "g5:4 c6:4~ d6:4 e6:4 | d6:6~ c6:2 g5:8~ |", 72, gate=1)
    voices.play(82, "r:2 f4+a4 a4+c5:3 a4+d5:1 c5+e5:4 a4+d5:2 a4+c5 | f4+a4:4 r:2 f4+a4 a4+c5:3 a4+d5:1 g4+c5:4 |", 72)
    band(76, pier, soft, bars=8)
    for bar in (11, 27, 43, 67):
        fill(bar, short=True)
    s.hush(59, 12, 4, slap)
    s.spotlight(36, 44, marimba, steel)
    s.spotlight(44, 52, steel)
    s.spotlight(60, 68, steel, piano, depth=.88, lift=1.08)
    s.shade((0, .9), (12, .95), (20, .9), (28, .95), (36, .97), (52, .93), (60, 1), (68, .92), (76, .9))
    return s


SCORES: dict[str, Callable[[], Song]] = {
    "holiday": holiday, "cuban": cuban, "dub": dub,
    "anotrian": anotrian, "floatin'": floatin, "samba": samba,
    "ukanchi": ukanchi, "gewonn": gewonn, "pleite": pleite, "endeloop": endeloop,
}


@cache
def score(name: str) -> Song:
    return SCORES[name]()
