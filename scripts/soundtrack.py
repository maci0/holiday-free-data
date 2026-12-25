"""Ten original scores for the resort, one style each.

Every score matches the key, tempo, groove and lead instruments of the track it
replaces, with new melodies. The opening notes of the title theme become the
winner's brass call and turn minor for the bankruptcy, and the theme itself returns
in the closing score.
"""
from collections.abc import Callable
from functools import cache

from music import Changes, Chord, Note, Part, Song, changes, harmony, parse, shift

# Steel drums sing the title theme over a 3+3+2 calypso pulse.
CAST_OFF = """
    g4:3 e5 d5:2 b4 c5:6~ | a4:3 f5 e5:2 c5 d5:6~ | b4:3 g5 f5:2 d5 e5:6~ | r:2 g5 e5 c5:3 d5 g4:4 |
    g4:3 e5 d5:2 b4 c5:6~ | a4:3 f#5 e5:2 c5 d5:6~ |"""
CAST_OFF_ASKS = CAST_OFF + "r:2 f5 a5 c6:3 a5 f5:4 | g5:3 f5 d5:2 b4:8~ |"
CAST_OFF_ANSWERS = CAST_OFF + "r:2 f5 a5 d6:3 b5 g5:4 | c6:3 g5 e5:2 c5:4 r:4 |"
CAST_OFF_CHORDS = "C69 | Fmaj9 | G13 | C69 | Am9 | D9 | Dm9 | G13sus G13 |"
CAST_OFF_HOME = "C69 | Fmaj9 | G13 | C69 | Am9 | D9 | Dm9 G13 | C69 |"
HARBOR = """
    a5:6~ g5:2 e5:4 c5 | g5:6~ e5:2 b4:4 d5 | f5:4 e5:2 f5 a5:4 b5 | g5:10~ r:2 c5 e5 |
    a5:6~ c6:2 e6:4~ d6 | c6:4 a5 b5:2 a5 f#5:4 | g5:4 b5 c#6 bb5 | a5:6~ f5:2 b5:4 g5 |"""
HARBOR_CHORDS = "Fmaj9 | Em7 | Dm9 G13 | Cmaj9 C9 | Fmaj9 | F#m7b5 B7b9 | Em7 A7b9 | Dm9 G13 |"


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


def holiday() -> Song:
    """Calypso and highlife for a small beach band. Steel drums lead and nobody hurries."""
    s = Song("Cast Off", 112, 144.86)
    steel = s.part("Steel drums", 1, 114, 127, 58, 46, human=3, touch=1.01)
    marimba = s.part("Marimba", 2, 12, 103, 88, 34, human=3)
    kalimba = s.part("Kalimba", 3, 108, 123, 34, 44, human=3)
    bass = s.part("Finger bass", 4, 33, 127, 64, 6, lag=3, deep=.85, touch=1.08)
    guitar = s.part("Highlife guitar", 5, 27, 100, 98, 30, 24)
    strings = s.part("Strings", 7, 48, 68, 50, 60, human=6)
    flute = s.part("Flute", 8, 73, 100, 42, 50, breath=True)
    horn = s.part("Ship's horn", 9, 58, 71, 64, 90, human=0)
    drums = s.part("Drums", 10, 0, 107, 64, 22, human=3)
    vibes = s.part("Vibraphone", 11, 11, 105, 80, 50, human=3)
    surf = s.part("Surf", 14, 122, 89, 64, 30)

    verse, home, chorus = changes(CAST_OFF_CHORDS), changes(CAST_OFF_HOME), changes(HARBOR_CHORDS)
    walk = "R:3 5 8:2 .:2 8:1 5 3:2 5:2"
    strut = "R:2 .:1 R:1 5:2 8:2 .:2 7:1 8 5:2 a"
    stroll = "R:6 5:2 R:4 5:2 a"
    ripple = "0-21-2-01-2-13-2"
    lap = "x--x--x---x-x---"
    skank = "--xo--x---xo--x-"

    def pulse(bar: float, bars: float, level: float, open_air: bool = False) -> None:
        drums.groove(bar, bars, """
            shaker  : 60 : x-x-x-xox-x-x-xo
            conga   : 68 : --x---X---x---X-
            tumba   : 66 : x-------x--x----
            agogo1  : 56 : x--x----x-x-----
            stick   : 68 : ---x--X----x--X-
            kick    : 84 : X-----x-X-----x-""", level)
        if open_air:
            drums.groove(bar, bars, "open : 46 : --x---x---x---x-\nbongo1 : 56 : x-----x-x---x---", level)

    def fill(bar: float, level: float = 1.0) -> None:
        drums.groove(bar + .5, .5, "timbal1 : 74 : x--x--x-\nconga : 72 : ----x-x-", level)

    # Bars 0-7: one toot from the ferry over the surf, and the band is already strolling.
    for at in (0, 4, 8, 12):
        surf.strike(s.tick(at), 4 * 4 * 380, 60, 66)
    surf.swell(0, 3, 70, 104)
    surf.swell(8, 16, 84, 0)
    horn.play(0, "c2+g2:6 r:10 |", 84, gate=.98)
    morning = changes("C69 | Fmaj9 | C69 | G13 C69 | Fmaj9 | Am9 Dm9 | Dm9 | G13sus G13")
    kalimba.arp(0, morning, ripple, 67, 86, vel=70)
    marimba.comp(2, changes("C69 | G13 C69 | Fmaj9 | Am9 Dm9 | Dm9 | G13sus G13"), lap, 55, 74, 2, 70)
    flute.play(2, "r:8 g4:4 e5 | d5:6~ b4:2 c5:8~ | r:8 a4:4 f5 | e5:6~ c5:2 d5:8~ |", 80, gate=1)
    bass.bass(4, changes("Fmaj9 | Am9 Dm9 | Dm9 | G13sus G13"), stroll, 31, 86)
    drums.groove(0, 4, "shaker : 52 : x-x-x-xox-x-x-xo\nagogo1 : 48 : x--x----x-x-----\nstick : 58 : ---x--X----x--X-")
    pulse(4, 2, .7)
    pulse(6, 2, .85)
    steel.play(6, "r:8 d5:2 g5 b5 d6 | b5:6 g5:2 r:2 g4 a4 b4 |", 86)

    # Bars 8-23: the theme alone, then with flute and guitar.
    for bar, line, chords, level in ((8, CAST_OFF_ASKS, verse, .92), (16, CAST_OFF_ANSWERS, home, 1.0)):
        steel.play(bar, line, 96)
        kalimba.arp(bar, chords, ripple, 67, 86, vel=58)
        marimba.comp(bar, chords, lap, 55, 74, 2, 66)
        bass.bass(bar, chords, walk + " | " + strut, 31, 90, into="F" if bar == 16 else "")
        pulse(bar, 8, level)
    flute.play(16, harmony(CAST_OFF_ANSWERS, home), 68)
    guitar.comp(16, home, skank, 60, 77, 3, 58, gate=.6, strum=7, bars=8)
    fill(23)

    # Bars 24-31: the harbor theme on flute, with long steel answers.
    flute.play(24, HARBOR, 92, gate=.98)
    steel.play(24, """
        r:12 e5:2 a5 | r:16 | r:12 g5:2 b5 | e6:4 r:12 |
        r:12 e5:2 a5 | r:16 | r:8 e5:2 bb5 e6:4 | r:16 |""", 70)
    guitar.arp(24, chorus, "0-1-2-3-1-2-3-2-", 57, 76, vel=58, gate=2.4)
    strings.pad(24, chorus, 55, 76, 3, 54)
    marimba.comp(24, chorus, lap, 55, 74, 2, 58)
    bass.bass(24, chorus, stroll, 31, 86)
    pulse(24, 8, .92)

    # Bars 32-39: the theme again. The vibraphone fills the held notes.
    steel.play(32, CAST_OFF_ANSWERS, 98)
    vibes.play(32, """
        r:12 e5:2 g5 | r:12 a5:2 c6 | r:12 g5:2 b5 | r:16 |
        r:12 g5:2 b5 | r:12 f#5:2 a5 | r:16 | r:12 g5:2 c6 |""", 80, gate=1.6)
    kalimba.arp(32, home, ripple, 67, 86, vel=58)
    marimba.comp(32, home, lap, 55, 74, 2, 68)
    guitar.comp(32, home, skank, 60, 77, 3, 60, gate=.6, strum=7, bars=8)
    bass.bass(32, home, walk + " | " + strut, 31, 92)
    pulse(32, 8, 1, open_air=True)
    fill(39)

    # Bars 40-47: a street corner. The steel player makes something up and two flutes answer.
    street = changes("C6 | Bb/C | F/C | C6 | C6 | Bb/C | F/C | G9sus")
    steel.play(40, """
        r:2 g5 c6 a5 g5:3 e5 g5:2 | r:4 bb5:3 a5 g5:2 f5:4 | r:2 a5 c6 a5 f5:3 a5 c6:2 | g5:3 e5 c5:2 g4:4 r |
        r:2 g5 c6 e6 d6:3 c6 a5:2 | r:4 f6:3 d6 bb5:2 g5:4 | a5:2 c6 f6 c6 a5:3 f5 a5:2 | g5:3 a5 c6:2 d6:8 |""", 94)
    flute.play(40, """
        r:16 | r:8 d5+f5:3 d5+f5:5 | r:16 | r:8 e5+g5:3 c5+e5:5 |
        r:16 | r:8 f5+bb5:3 d5+f5:5 | r:16 | r:8 f5+c6:8 |""", 72)
    kalimba.arp(40, street, ripple, 67, 86, vel=56)
    marimba.comp(40, street, lap, 55, 74, 2, 70)
    bass.bass(40, street, walk + " | " + strut, 31, 90)
    pulse(40, 8, .96, open_air=True)

    # Bars 48-55: the harbor theme on soft strings. The steel drums wander underneath.
    strings.play(48, HARBOR, 88, gate=1)
    steel.play(48, """
        r:16 | r:8 e4:2 g4 b4 d5 | c5:4~ a4 b4 f4 | e4:4 g4 bb4:2 c5 d5 e5 | c5:12~ r:4 |
        e5:4~ c5 d#5 a4 | b4:8~ c#5:4 e5 | f5:8~ d5:2 b4 a4 g4 |""", 72)
    vibes.comp(48, chorus, "x=======x=======", 60, 77, 3, 52)
    guitar.arp(48, chorus, "0-1-2-3-1-2-3-2-", 57, 76, vel=56, gate=2.4)
    bass.bass(48, chorus, stroll, 31, 88)
    pulse(48, 8, .94)
    fill(55)

    # Bars 56-63: the theme once more, with the flute an octave above and the guitar back in.
    top = CAST_OFF + "r:2 f5 a5 d6:3 b5 g5:4 | c6:6 r:2 c6 a5 g5 e5 |"
    steel.play(56, top, 98)
    flute.play(56, top, 70, up=12)
    marimba.comp(56, home, lap, 55, 74, 2, 72)
    kalimba.arp(56, home, ripple, 67, 86, vel=56)
    guitar.comp(56, home, skank, 60, 77, 3, 62, gate=.6, strum=7, bars=8)
    strings.pad(56, home, 55, 74, 3, 52)
    bass.bass(56, home, walk + " | " + strut, 31, 94)
    pulse(56, 8, 1, open_air=True)

    # Bars 64-66: the motto twice more, each time softer, and the surf.
    goodbye = changes("Dm9 | G13")
    steel.play(64, "a4:3 f5 e5:2 c5 d5:6~ | g4:3 f5 e5:2 d5 b4:6~ | c5:16 |", 90, gate=1.05)
    flute.play(64, "r:16 | r:12 g5:2 b5 | e6:16~ |", 66, gate=1)
    kalimba.arp(64, goodbye, ripple, 67, 86, vel=56)
    kalimba.play(66, "r:2 g5 c6 e6 g6:8 |", 58, gate=2)
    marimba.comp(64, goodbye, lap, 55, 74, 2, 62)
    bass.bass(64, goodbye, stroll, 31, 86)
    pulse(64, 2, .86)
    surf.strike(s.tick(64), 3 * 4 * 536, 60, 70)
    surf.swell(64, 66.5, 0, 96)
    for part, chord in ((strings, "e5+g5+c6:16"), (vibes, "e4+a4+d5+g5:16"), (guitar, "c4+g4+d5+e5:16"), (bass, "c2:16")):
        part.play(66, chord, 74, gate=1.1)
    drums.hit(66, 0, "kick tri2", 72, 12)
    s.spotlight(32, 40, steel)
    s.spotlight(56, 64, steel)
    s.shade((0, .88), (8, .92), (16, .95), (24, .95), (32, 1), (48, .95), (56, 1), (64, .9))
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
    piano = s.part("Piano", 1, 0, 120, 52, 30, human=4)
    bass = s.part("Upright bass", 2, 32, 127, 64, 10, lag=2, deep=.85, touch=1.22)
    vibes = s.part("Vibraphone", 3, 11, 110, 88, 46)
    trumpet = s.part("Trumpets", 4, 56, 116, 82, 40, breath=True)
    flute = s.part("Flute", 5, 73, 98, 44, 44, breath=True)
    trombone = s.part("Trombones", 6, 57, 94, 74, 40)
    tres = s.part("Tres", 7, 25, 116, 100, 28)
    coro = s.part("Coro", 8, 53, 89, 64, 56, human=6)
    solo = s.part("Solo piano", 9, 1, 127, 60, 36, human=5)
    drums = s.part("Percussion", 10, 0, 122, 64, 22, human=4)

    vamp = changes("C9 | C9 | C9 | Gm7/C")
    verse, terrace = changes(MARKET_CHORDS), changes(TERRACE_CHORDS)
    circle = changes("""Cm9 | Fm9 | Bb13 | Ebmaj9 | Abmaj7 | Dm7b5 | G7b9 | Cm6 |
        Cm9 | Cm/Bb | Abmaj7 | Gm7 | Fm9 | Dm7b5 | G7b9 | Cm6""")
    street = changes("Cm9 | F13 | Dm7b5 | G7b9")
    raised = changes("Cm9 | F13 | Dm7b5 | G7b9", up=2)
    turnup = changes("Cm9 | F13 | Dm7b5 | G7b9 |" * 3 + "Cm9 | F13 | Dm7b5 | A7b9")
    tumbao = ".:6 5:6 n:4"

    marcha = """
        slap    : 92 : ----X-----------|----X-----------
        conga   : 96 : ------------X-X-|------------X-X-
        tumba   : 74 : o-o---o-o-o-----|o-o---X-X-o-----
        maracas : 58 : x---x---x---x-o-|x---x---x---x-o-""".replace("|", "")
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
        bongo1  : 64 : x-------x---x-x-"""
    bell = marcha + """
        cowbell : 88 : X---x-x-X-x-x-x-X-x-x-x-X---x-x-
        clave   : 74 : ----X---X-------X-----X-----X---
        guiro2  : 60 : x-------x-------
        kick    : 84 : X-----x---------"""

    def fill(bar: int, vel: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "timbal1 : 72 : x--x", vel)
            return
        drums.groove(bar, 1, """
            timbal1 : 80 : --------x--x----
            timbal2 : 78 : ------------x-x-""", vel)
        drums.hit(bar + 1, 0, "crash", 66 * vel)

    # Bars 0-23: percussion and piano, bass, then flute and vibes look in.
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
    flute.play(16, hail, 86)
    vibes.play(16, harmony(hail, vamp), 62)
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

    # Bars 56-71: the terrace opens into the major.
    trumpet.play(56, TERRACE, 86, gate=.97)
    vibes.play(56, harmony(TERRACE, terrace), 66)
    montuno(piano, 56, terrace, 74)
    bass.bass(56, terrace, tumbao, 28, 102)
    drums.groove(56, 16, bell, .9)
    flute.play(64, """
        r:8 c6:2 f6 e6:4 | r:16 | r:8 b5:2 e6 d6:4 | r:8 c#6:2 e6 g6 a6 |
        f6:12~ e6:4 | d6:8~ c6 | b5:2 d6 g6:4 e6 d6 | r:16 |""", 74)

    # Bars 72-79: a stop-time break.
    stops = changes("Cm9 | Cm9 | F13 | F13 | Abmaj7 | G7b9 | Cm6 | G7alt")
    stab = "X-----X---------|--------------X-".replace("|", "")
    piano.comp(72, stops, stab, 58, 76, 3, 66, gate=.5, root=True, push=2)
    tres.comp(72, stops, stab, 58, 76, 3, 66, gate=.5, push=2, strum=6)
    bass.bass(72, stops, "R:4 .:2 R:4 .:6 | .:14 n:2", 28, 106, gate=.6)
    # The vibraphone answers in the bars the piano leaves open.
    vibes.play(72, "r:8 g4:2 c5 eb5 g5 | r:16 | r:8 a4:2 c5 eb5 g5 | r:16 | r:16 | r:16 | r:4 g4:2 c5 eb5:4 r | r:16 |", 84)
    solo.play(72, """
        r:16 | g5:2 c6 eb6 d6:1 c6 bb5:2 g5 f5:1 eb5 c5:2 | r:16 | a5:2 eb6 c6 a5 g5 eb5 a4:4 |
        r:8 c5:2 eb5 g5 bb5 | ab5:2 f5 b4 d5 f5 ab5 b5 d6 | c6:4> r:4 g5+g6:2! g5+g6! c6+c7:4> | r:4 b4+b5:2 eb5+eb6 g5+g6 b5+b6 r:4 |""", 96)
    drums.groove(72, 8, marcha + """
        clave   : 90 : ----X---X-------X-----X-----X---
        kick    : 96 : X-----X-----------------------X-
        bongo1  : 66 : ------------------x-x---x-x-----""")
    fill(79)

    # Bars 80-95: coro and trumpet trade over the montuno.
    answer = "r:16 | r:16 | r:2 d5+f5:2! d5+f5! f5+ab5:4 f5+ab5:2! eb5+g5! d5+f5! | d5+f5:4 b4+d5:2! b4+d5! r:6 c5+eb5:2 |"
    montuno(piano, 80, street, 74, 16)
    bass.bass(80, street, tumbao, 28, 104, bars=16)
    drums.groove(80, 16, bell, .92)
    for bar in range(80, 96, 4):
        coro.play(bar, answer, 92)
    trumpet.play(80, """
        r:4 g5:2! g5! bb5:4 g5:2 f5 | g5:2 eb5 c5:4 r:8 | r:16 | r:12 g4:2 d5 |
        g5:6~ f5:2 eb5:2 g5 bb5 c6 | a5:4 g5:2 eb5 c5:4 r | r:16 | r:12 b4:2 f5 |
        c6:3 bb5 g5:2 bb5:3 g5 eb5:2 | c5:2 eb5 a5:4 g5:2 eb5 c5:4 | r:16 | r:8 g5:2 b5 f6:4\\ |
        eb6:6~> d6:2 c6:4 bb5:2 g5 | a5:2 c6 eb6:4 d6:2 c6 a5 f5 | r:16 | r:8 g5:2! g5! c6:4> |""", 74)

    # Bars 96-127: a piano solo that stops to listen.
    solo.play(96, """
        r:4 g4:2 c5 eb5:6~ r:2 | r:2 ab4 c5:3 eb5 f5:2 eb5:4 | d5:3 f5 g5:2 f5:4 r | r:4 bb4:2 d5 g5:6~ r:2 |
        r:2 eb5 c6:4 bb5:2 g5 eb5:4 | ab5:3 f5 d5:2 c5:4 r | r:2 b4 d5 f5 ab5:4 f5:2 d5 | c5:6~ eb5:2 a5:4 r |
        r:2 g4+g5 r g4+g5 r g4+g5 bb4+bb5 g4+g5 | r:2 g4+g5 r eb4+eb5 g4+g5:4 r | r:2 ab4+ab5 r ab4+ab5 r ab4+ab5 c5+c6 ab4+ab5 | g4+g5:4 r:2 f4+f5 d4+d5:4 r |
        r:4 c5:2 eb5 ab5:4 g5 | f5:3 ab5 c6:2 d6:4 r | b5:3 ab5 f5:2 d5:4 b4 | g5+c6:3 eb5+g5 c5+eb5:2 r:8 |
        c5+eb5+g5:3 c5+eb5+g5 d5+f5+a5 d5+f5+a5 eb5+g5+bb5:4 | ab5:6~ g5:2 f5:4 r | bb4+d5+g5:3 bb4+d5+g5 ab4+c5+f5 ab4+c5+f5 g4+bb4+d5:4 | eb5:4 r g5:2 bb5 d6:4 |
        r:2 c6 ab5:3 g5 eb5:2 c5:4 | r:4 d5:2 f5 ab5:4 c6 | b5:6~ ab5:2 f5:4 d5 | g5:3 eb5 c5:2 g4:4 r |
        eb5+eb6:6~ d5+d6:2 c5+c6:4 g4+g5 | bb4+bb5:6~ c5+c6:2 d5+d6:4 r | c5+c6:6~ bb4+bb5:2 ab4+ab5:4 eb4+eb5 | d5+d6:6~ bb4+bb5:2 r:8 |
        r:2 c5+eb5+ab5 r c5+eb5+ab5 r c5+eb5+ab5 c5+eb5+g5:4 | r:2 d5+f5+ab5 r d5+f5+ab5 f5+ab5+c6:4 r | f5+ab5+b5:6~ d5+f5:2 b4:4 d5 | eb4+g4+c5:8~ r:4 g5 |""", 92)
    piano.comp(96, circle, "X-----x---x---x---x---x---x---x-", 53, 70, 3, 58, gate=.5, push=2, bars=32)
    bass.bass(96, circle, tumbao, 28, 102, bars=32)
    drums.groove(96, 16, cascara)
    drums.groove(112, 16, bell, .88)
    tres.arp(112, circle, "--0-1-2---3-2-1-", 60, 76, vel=62)
    fill(127)

    # Bars 128-135: the vibraphone alone with congas and clave.
    vibes.play(128, """
        r:4 eb5:2 g5 bb5:4 g5 | a5:6~ g5:2 eb5:8~ | r:4 f5:2 ab5 c6:4 ab5 | b5:6~ ab5:2 f5:8~ |
        r:4 eb5:2 g5 d6:4 bb5 | c6:6~ a5:2 g5:8~ | r:4 f5:2 ab5 d6:4 c6 | b5:6~ g5:2 d5:8~ |""", 92)
    drums.groove(128, 8, marcha + """
        clave   : 90 : ----X---X-------X-----X-----X---
        cowbell : 70 : X---x---X---x---
        kick    : 90 : X---X---X---X---""")
    montuno(piano, 128, street, 64, 8)
    bass.bass(128, street, "R:4 .:2 R:4 .:6 | .:14 n:2", 28, 100, gate=.5, bars=8)

    # Bars 136-151: a mambo at strolling pace.
    high = """
        r:2 g5! g5! r eb5! r g5:4 | a5:2! g5! r f5:4 eb5:2! c5:4 | r:2 ab5! ab5! r f5! r ab5:4 | g5:2! f5! r d5:4 b4:2! g4:4 |
        r:2 c6! c6! r g5! r bb5:4 | a5:2! c6! r eb6:4> c6:2! a5:4 | r:2 ab5! c6! r d6! r c6:4 | b5:2! d6! r f6:4>\\ r:6 |"""
    growl = """
        c4:4> r:2 c4! eb4! g4:4 r:2 | a3:4> r:2 a3! c4! eb4:4 r:2 | d4:4> r:2 d4! f4! ab4:4 r:2 | g3:4> r:2 g3! b3! d4 f4 r |"""
    for bar in (136, 140, 144, 148):
        trombone.play(bar, growl, 64)
    trumpet.play(144, high, 76)
    flute.play(140, "g5:6~ eb5:2 c5:8~ | a5:6~ c6:2 eb6:8~ | f5:6~ d5:2 ab5:8~ | b5:4 d6 f6 d6 |", 80)
    montuno(piano, 136, street, 78, 16)
    bass.bass(136, street, tumbao, 28, 106, bars=16)
    drums.groove(136, 16, bell, .9)
    fill(143)

    # Bars 152-167: flute solo in its warm octave.
    flute.play(152, """
        r:4 g5:2 bb5 c6:6 r:2 | a5:2 c6 eb6:4 d6:2 c6 a5:4 | ab5:2 c6 d6:1 eb6 f6:2~ eb6 d6 c6 ab5 | b5:2 d6 f6 d6 b5 ab5 g5:4 |
        r:4 eb6:2 c6 eb6:4 g6 | a6:4 g6:2 eb6 c6:8~ | d6:2 f6 ab6:4 f6:2 d6 c6:4 | g5:2 b5 d6 f6 g6:6 r:2 |
        g6:3 g6 g6:2 r eb6 g6:4 | a6:6~ eb6:2 c6:8~ | ab6:3 ab6 ab6:2 f6:4 d6 | b5:4 ab5 f5:6 r:2 |
        eb6:3 d6 bb5:2 g5:4 bb5 | a5:2 c6 eb6 g6 f6:3 eb6 c6:2 | d6:4 ab5 f5:6 r:2 | g5:2! bb5! c#6! e6! a6:4> r |""", 100, up=-12)
    vibes.comp(152, turnup, "x=======----x===", 58, 76, 3, 54)
    montuno(piano, 152, turnup, 76, 16)
    bass.bass(152, turnup, tumbao, 28, 104)
    drums.groove(152, 16, cascara, .98)
    drums.patch(168, 16)

    # Bars 168-183: everyone, a tone higher.
    for bar in range(168, 184, 4):
        coro.play(bar, answer, 84, up=2)
        trombone.play(bar, growl, 62, up=2)
    trumpet.play(176, high, 74, up=2)
    solo.play(168, ("r:16 | r:8 g5+g6:2! g5+g6! eb5+eb6:4 | r:16 | r:8 b5+b6:2! g5+g6! f5+f6:4 |" * 4).rsplit("|", 2)[0] + "| r:16 |", 92, up=2)
    flute.play(168, "g5:16~ | a5:8~ g5:4 eb5 | f5:16~ | d5:4 f5 b5 d6 |" * 2, 82, up=2)
    montuno(piano, 168, raised, 80, 16)
    bass.bass(168, raised, tumbao, 28, 108, bars=16)
    drums.groove(168, 16, bell, .92)
    fill(183, .9)

    # Bars 184-191: one last look at the theme and a unison finish.
    last = """r:4 g5:2 g5 f5 eb5:4 d5:2 | f5:4 d5:2 b4:6~ r:2 g4 | ab4:2 c5 eb5 f5:4 g5:2 f5 eb5 | e5:4 g5:2 bb5:6~ a5:2 g5 |
        c6:4> bb5:2 g5:4 eb5:2 c5 eb5 | ab5:4 g5:2 f5:4 eb5:2 c5 ab4 | c5:2! r c5! eb5! r f5! f#5! g5! | c6:4>> r:4 g5:2!> g5!> c6:4> |"""
    # The flute slips the title motto, in minor, in front of the last three hits.
    farewell = last.replace("c6:4>> r:4 g5:2!>", "c6:4>> g5:1 eb6 d6 b5 g5:2!>")
    closing = changes("Cm9 | G7b9/B | Bb9sus | A7b9 | Abmaj7 | Fm9 | Cm9 | Cm69", up=2)
    for part, line, vel in ((solo, octaves(last), 98), (flute, farewell, 88), (vibes, last, 86)):
        part.play(184, line, vel, up=2)
    trombone.play(190, "c4:2! r c4! eb4! r f4! f#4! g4! | c4:4> r g3:2!> g3!> c4:4> |", 72, up=2)
    montuno(piano, 184, closing, 84, 6)
    piano.play(190, "c3+c4:2! r c3+c4! eb3+eb4! r f3+f4! f#3+f#4! g3+g4! | c3+c4+eb4+g4:4> r g3+g4:2!> g3+g4!> c3+c4+eb4+g4+d5:4> |", 98, up=2)
    bass.bass(184, closing, tumbao, 28, 106, bars=6)
    # The square holds the last chord.
    for part, chord in ((vibes, "g5+c6+eb6:4"), (coro, "g4+c5+eb5:4")):
        part.play(191, "r:12 " + chord + " |", 84, up=2, gate=4)
    bass.play(190, "c2:2! r c2! eb2! r f2! f#2! g2! | c2:4> r g1:2!> g1!> c2:4> |", 110, up=2)
    drums.groove(184, 6, bell)
    drums.groove(190, 1, "conga : 84 : X---X-X---X-X-X-\nkick : 84 : X---X-X---X-X-X-\nmaracas : 60 : x-x-x-x-x-x-x-x-")
    drums.groove(191, 1, "kick : 84 : X-------X-X-X---\ncrash : 58 : ------------X---")
    for bar in (7, 55, 111, 151, 175):
        fill(bar, short=True)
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
    clav = s.part("Clavinet", 12, 7, 115, 104, 30, human=3, touch=1.16)
    piano = s.part("Piano", 13, 0, 90, 36, 40, human=3)
    wind = s.part("Night surf", 14, 122, 77, 64, 40)
    swell = s.part("Reverse cymbal", 15, 119, 90, 64, 60)

    siren = s.part("Dub siren", 14, 80, 78, 30, 96, human=0, enters=20)
    choir = s.part("Choir", 16, 52, 72, 64, 80, human=6, enters=76)
    dusk = s.part("Tide", 14, 122, 92, 64, 40, enters=99)

    home = changes("Dm9 | Dm9 | Gm9 | A7b9 Dm")
    still = changes("Dm7 | Dm7 | Gm7 | A7b9 Dm")
    quay = changes("Fmaj9 | C | Fmaj9 | C | Bbmaj7 | C | A7b9 | Dm9")
    hook = """
        d2:3 r d1:2 d2 f2 a2:3 r:1 | c3:3 a2:1 g2:2 f2:4 r c2:2 | g1:3 r g1:2 bb1 d2 f2:3 r:1 | a1:3 r:1 a1:2 c#2 d2:4 r:2 c2 |"""
    # The second time round the bass finds a longer way home.
    pair = hook + hook.replace("a1:3 r:1 a1:2 c#2 d2:4 r:2 c2 |", "a1:3 r:1 c#2:2 g2 d2:3 r:1 f2:2 c2 |")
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
            clav.comp(bar, chords, "o-----x-o---o-x-", 62, 78, 2, 54 * level, gate=.4, bars=bars)

    def throw(bar: float, line: str, vel: float, source: Part = ocarina, target: Part = echo) -> None:
        """Send a phrase to the tape delay, three steps apart."""
        source.play(bar, line, vel)
        for repeat in range(1, 5):
            target.play(bar + repeat * 3 / 16, [Note(n.start, n.length * .8, n.pitches) for n in parse(line)], vel * .6 ** repeat, shape=.6)

    def snare(bar: int) -> None:
        drums.groove(bar, 1, """
            timbal1 : 104 : ----------X--xX-
            timbal2 : 100 : --------------x-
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
        r:2 d5:3 a4 f5:2 e5:6~ | r:2 d5:3 c5 a4:8~ | r:2 bb4:3 d5 g5:2 f5:6~ | r:2 e5:3 c#5 a4:8~ |
        r:2 d5:3 f5 a5:2 c6:6~ | r:2 a5:3 g5 f5:8~ | r:2 bb5:3 a5 g5:2 d5:6~ | c#5:3 e5 g5:2 f5:3 e5 d5:2 |"""
    pan.play(28, steps, 86)
    church.play(28, steps, 54, up=-12)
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
    drums.groove(43, 1, "snare : 90 : ----X--x----X-x-\ntimbal1 : 90 : --------X-X-----")
    swell.strike(s.tick(43.25), 1150, 60, 96)

    # Bars 44-51: clavinet and piano answer the horns over steppers drums.
    horns.play(44, parade, 84)
    trombone.play(44, harmony(parade, quay, gap=4), 70)
    pan.play(44, """
        r:16 | r:12 g5:1 c6 e6:2 | r:16 | r:12 c6:1 b5 g5:2 | r:12 f5:1 bb5 d6:2 | r:12 g5:1 c6 e6:2 | r:16 | r:10 a5:1 d6 f6:4 |""", 88)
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

    # Bars 68-75: the second dub. The organ keeps bubbling under the tails.
    drums.hit(68, 0, "crash kick", 108)
    bass.play(68, "d2:3 r d1:2 d2:8~ | r:16 | r:16 | r:8 a1:2 r c#2 e2 | d2:3 r d1:2 d2 f2 a2:3 r:1 | c3:3 a2:1 g2:2 f2:4 r:6 | r:16 | a1:2 r a1 c#2 e2 g2 a2 c#3 |", 112)
    throw(68, "a5+d6:4 r:12 | r:16 | r:4 f5:2 a5 d6:4 r | r:16 | r:16 | r:8 c6:2 a5 f5:4 | r:16 | r:16 |", 100)
    ghost.comp(68, changes("Dm9 | Dm9 | Gm9 | A7b9"), "X--x--x--o--o--o", 57, 74, 3, 84, gate=.4, strum=8, bars=4)
    drums.groove(69, 3, "stick : 92 : ----X--o--o-----\nhat : 56 : --x---x---x---x-\nblock1 : 60 : x--x--x---x-x---\nblock2 : 54 : -----x--x-----x-")
    drums.groove(72, 2, onedrop)
    drums.groove(74, 2, "timbal1 : 100 : X--x--x--o--o---X---x---X-X-X---\ncuica1 : 60 : ----x--x--------")
    organ.comp(70, changes("Gm9 | A7b9 | Dm9 | Dm9 | Gm9 | A7b9"), "--xo--xo--xo--xo", 60, 76, 3, 56, gate=.5)
    skank.comp(72, changes("Dm9 | Dm9"), "----X-------X-x-", 57, 74, 3, 92, gate=.42, strum=8)
    swell.strike(s.tick(75.25), 1120, 60, 100)
    # Someone has found the siren button.
    for bar, pitch, path in ((35.5, 81, (0, 5) * 2), (67.5, 81, (0, 5) * 2)):
        siren.glide(bar, pitch, 8, path, 66)

    # Bars 76-91: lament and horns together, then the major tune with steel on top.
    throw(76, lament, 98)
    horns.play(76, """
        a4+d5:16~ | a4+c5:16~ | bb4+d5:16~ | a4+c#5:8~ a4+d5 | a4+d5:16~ | f4+c5:16~ | g4+bb4:16~ | g4+c#5:8~ f4+d5 |""", 76)
    pan.play(76, "r:16 | r:8 a5:2 e6 a5:4 | r:16 | r:8 a5:2 f6 f6:4 | r:16 | r:8 f5:2 c6 f5:4 | r:16 | r:8 d6:4 r |", 82)
    bass.play(76, pair, 110)
    drums.groove(76, 8, onedrop)
    drums.hit(76, 0, "crash", 84)
    rhythm(76, 8, home, 1.05)
    # The harbor answers: organ and choir, a long way off.
    church.pad(76, still, 57, 76, 3, 46, bars=8)
    choir.play(76, "d5+a5:16~ | c5+a5:16~ | d5+g5:16~ | c#5+a5:8~ d5+a5 | a5+d6:16~ | f5+c6:16~ | d5+g5:16~ | c#5+a5:8~ d5+a5 |", 62, gate=1)
    snare(83)
    horns.play(84, parade, 88)
    trombone.play(84, harmony(parade, quay, gap=4), 90)
    throw(84, "r:16 | r:16 | c6:4~ a5 g5:8~ | e5:4 g5 c6:8~ | d6:6~ bb5:2 g5:8~ | g5:6~ c6:2 e6:8~ | r:16 | r:8 a5:2 f5 d5:4 |", 84)
    pan.play(84, "f5+a5:2! r:14 | r:12 e5+g5:2! e5+g5! | f5+a5:2! r:14 | r:12 e5+g5:2! e5+g5! |" * 2, 80)
    bass.play(84, tide, 110)
    drums.groove(84, 8, steppers, .95)
    rhythm(84, 8, quay, 1.05)
    church.pad(84, quay, 52, 69, 3, 48)
    choir.play(84, "a5:12~ c6:4 | g5:16~ | a5:12~ f5:4 | g5:8~ e5 | f5:8~ d6 | e6:8~ c6 | c#6:12~ e6:4 | f6:8~ d6 |", 70, up=-12, gate=1)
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
    s.spotlight(76, 92, ocarina)
    s.shade((4, .9), (20, .95), (28, .92), (36, 1), (44, .97), (52, .86), (60, .94), (68, 1))
    return s


FERRY = """
    d5:3 d5:1 r:2 d5 c5:1 bb4 c5:2 g4:4 | r:4 g4:2 c5 r f5 d5:4 |
    d5:3 d5:1 r:2 d5 c5:1 bb4 c5:2 g4:4 | r:4 g4:2 c5 r g5 f5:4 |
    eb5:3 eb5:1 r:2 eb5 d5:1 c5 d5:2 g4:4 | r:4 a4:2 d5 r a5 f5:4 |
    g5:3 g5:1 r:2 eb5 f5:1 eb5 d5:2 c5:4 | r:4 f#5:1! eb5! r c5! bb4:2 a4 f#4:4 |"""
FERRY_CHORDS = "Gm9 | Ebmaj9 | Gm9 | Ebmaj9 F13 | Cm9 | Dm7 | Cm9 | D7alt |"
SPRAY = """
    d5:6~ c5:1 d5 f5:4 a5 | g5:6~ eb5:2 c5 a4 f#4:2 r | bb4:6~ a4:1 bb4 d5:4 f5 | eb5:6~ c5:2 ab4 c5 g5:2 r |
    f5:6~ d5:1 f5 bb5:4 g5 | bb5:4 g5:2 e5 db5:4 e5:2 r | f5:8~ d5:2 c5 bb4 a4 | g4:4 c5:2 d5 eb5:8~ |"""
SPRAY_CHORDS = "Bbmaj9 | Am7b5 D7b9 | Gm9 | Fm9 Bb13 | Ebmaj9 | Edim7 | Bbmaj9/F | F13sus F13 |"


def anotrian() -> Song:
    """Acid jazz with a heavy swing, for an electric combo. Vibes and organ play the riff, and the sax gets the view."""
    s = Song("Morning Ferry", 96, 263.20, swing=.61)
    bass = s.part("Fretless bass", 1, 35, 122, 64, 8, lag=8, human=4, deep=.85, touch=1.07)
    keys = s.part("Electric piano", 2, 4, 91, 46, 40, 40, lag=4)
    organ = s.part("Organ", 3, 18, 101, 84, 34, 20)
    vibes = s.part("Vibraphone", 4, 11, 115, 50, 46, touch=1.04)
    sax = s.part("Alto sax", 5, 65, 99, 70, 46, breath=True)
    lead = s.part("Electric piano solo", 6, 4, 118, 78, 46, 40, lag=6)
    solo = s.part("Piano", 7, 0, 115, 58, 38, lag=4, touch=1.05)
    drums = s.part("Drums", 10, 0, 104, 64, 20, lag=5, human=4)
    flute = s.part("Flute", 12, 73, 90, 36, 50, breath=True)
    synth = s.part("Synth bass", 13, 38, 122, 64, 6, touch=1.1)
    pad = s.part("Warm pad", 14, 89, 92, 90, 60, human=6)

    verse, chorus = changes(FERRY_CHORDS), changes(SPRAY_CHORDS)
    vamp = changes("Gm9 | Ebmaj9 | Gm9 | Ebmaj9 F13")
    pocket = """
        kick   : 112 : X-----xX--x-----
        snare  : 100 : ----X----o--X---
        hat    : 74  : X-x-X-x-X-x-X-x-
        cabasa : 48  : --x---x---x---x-"""
    # The bass sits on the kick and answers it once a bar.
    line = """
        g1:4 r:2 g1:1 bb1:3 c2:2 r d2 | eb2:4 r:2 eb2:1 bb1:3 c2:2 r f#1 |
        g1:4 r:2 g1:1 bb1:3 c2:2 r d2 | eb2:4 r:2 eb2:2 f1:4 r:2 f#1 |
        c2:4 r:2 c2:1 eb2:3 g2:2 r c#2 | d2:4 r:2 d2:1 f2:3 a2:2 r c#2 |
        c2:4 r:2 c2:1 eb2:3 g2:2 r c#2 | d2:4 r:2 d2:1 c2:3 bb1:2 r f#1 |"""
    glide = "R:6 5:2 8:2 .:4 a:2"

    def fill(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "snare : 72 : x--x\nkick : 80 : X---", level)
            return
        drums.groove(bar, 1, """
            snare : 84 : --------x--x--x-
            tom4  : 78 : -------------x--
            kick  : 100 : --------X--x---x""", level)
        drums.hit(bar + 1, 0, "crash", 70 * level)

    # Bars 0-15: drums and keys, then bass, then a tease of the riff.
    drums.groove(0, 4, "hat : 70 : X-xoX-xoX-xoX-xo\nkick : 96 : X-----xX--x-----\nstick : 80 : ----X--o-o--X--o\ntri2 : 50 : x-------------x-")
    pattern = "x==-o-x==-----x-|x===--o-x==---o-".replace("|", "")
    keys.comp(0, vamp, pattern, 55, 74, 4, 78, strum=5)
    keys.comp(4, vamp, pattern, 55, 74, 4, 78, strum=5)
    pad.pad(0, vamp, 58, 77, 3, 46)
    bass.play(4, " | ".join(line.split("|")[:4]), 98)
    drums.groove(4, 12, pocket, .92)
    vibes.play(6, "r:16 | r:4 g4:2 c5 r f5 d5:4 |", 78)
    for bar in (8, 12):
        keys.comp(bar, vamp, pattern, 55, 74, 4, 76, strum=5)
        bass.play(bar, " | ".join(line.split("|")[:4]), 100)
    vibes.play(8, "|".join(FERRY.split("|")[:4]) + "|", 80)
    organ.play(12, "r:16 | r:4 g4:2 c5 r f5 d5:4 | r:16 | r:4 g4:2 c5 r g5 f5:4 |", 80)
    fill(15)

    # Bars 16-31: the riff twice, the second time with sax.
    for bar, level in ((16, .95), (24, 1.0)):
        vibes.play(bar, FERRY, 94)
        organ.play(bar, FERRY, 76)
        keys.comp(bar, verse, pattern, 55, 74, 4, 72, strum=5)
        bass.play(bar, line, 100)
        drums.groove(bar, 8, pocket, level)
    sax.play(24, "r:16 | r:12 g5:1 bb5 c6:2~ | r:16 | r:16 | r:16 | r:12 a5:1 c6 d6:2~ | r:16 | r:8 c6:2 bb5 a5 f#5 |", 78, up=-12)

    # Bars 32-39: the sax tune over the organ.
    sax.play(32, SPRAY, 92, gate=.98)
    organ.pad(32, chorus, 57, 76, 3, 50)
    flute.play(36, "r:8 d6:4~ f6 | e6:6~ db6:2 g6:8~ | f6:4 d6:2 c6 bb5:4 d6 | eb6:8~ g6 |", 72)
    keys.arp(32, chorus, "0-1-2-3-2-1-2-31", 55, 75, vel=68, gate=2.2)
    bass.bass(32, chorus, glide, 28, 98)
    vibes.comp(32, chorus, "x=======x=======", 62, 79, 3, 54)
    drums.groove(32, 8, pocket + "\nride : 60 : x-x-x-x-x-x-x-x-")
    fill(39)

    # Bars 40-47: the riff in block harmony.
    vibes.play(40, FERRY, 96)
    organ.play(40, FERRY, 82)
    sax.play(40, harmony(FERRY, verse), 76)
    keys.comp(40, verse, pattern, 55, 74, 4, 72, strum=5)
    bass.play(40, line, 104)
    drums.patch(40, 16)
    drums.groove(40, 8, pocket + "\nclap : 62 : ----X-------X---", 1.02)

    # Bars 48-63: a piano solo that leaves the water in view.
    solo.play(48, """
        r:4 d5:2 f5 g5:4~ f5:2 d5 | r:2 g5 bb5:4 a5:2 g5 d5:4 | r:8 c5:2 d5 g5:4~ | g5:4 r eb5+a5 d5+g5 |
        r:2 eb5 g5 bb5 d6:4 c6:2 bb5 | a5:6~ f5:2 d5:4 r | eb5+g5:3 eb5+g5 d5+f5:2 c5+eb5:4 r | r:4 ab4:2 c5 f#5:4~ eb5:2 d5 |
        bb4+d5:6~ f5:2 g5:4 r | r:4 bb5:2 a5 g5:4 d5 | r:2 d5+g5 r d5+g5 f5+bb5:4 d5+g5 | eb5:3 g5 bb5:2 a5:4 c6 |
        bb5:6~ g5:2 eb5:4 d5 | r:4 f5:2 a5 c6:4 a5:2 f5 | g5:3 bb5 d6:2 c6:4 bb5:2 g5 | f#5:4 ab5:2 c6 bb5:4 r |""", 92)
    for bar in (48, 56):
        keys.comp(bar, verse, "x==-----o-x=----", 52, 69, 3, 58, strum=5)
    bass.play(48, line, 98)
    bass.play(56, line, 100)
    drums.groove(48, 8, pocket, .92)
    drums.groove(56, 8, pocket, .94)
    organ.pad(56, verse, 60, 78, 3, 52)

    # Bars 64-71: engines idle. Bass and hand drums talk, and the riff arrives in pieces.
    synth.play(64, "g1:16~ | eb1:16~ | g1:16~ | eb1:8~ f1 |", 84)
    bass.play(64, """
        g1:4 r:2 d2 g2:6~ f2:2 | eb2:4 r:2 bb2 a2:4 g2 | g1:4 r:2 bb2 c3:6~ bb2:2 | g2:4 eb2 f2 a2:2 c3 |
        c2:6~ g2:2 bb2:4 g2 | d2:6~ a2:2 c3:4 a2 | eb2:4 g2 bb2:6~ g2:2 | d2:6~ f#2:2 c3:4 a2 |""", 104)
    drums.groove(64, 8, pocket + "\nconga : 66 : ------x-------x-", .94)
    keys.comp(64, verse, pattern, 55, 74, 4, 70, strum=5)
    vibes.play(65, "r:4 g4:2 c5 r f5 d5:4 | r:16 | r:4 g4:2 c5 r g5 f5:4 | r:16 | r:4 a4:2 d5 r a5 f5:4 |", 84)
    flute.play(68, "g5:6~ bb5:2 d6:8~ | f6:6~ d6:2 a5:8~ | bb5:6~ c6:2 eb6:8~ | f#6:12~ r:4 |", 76)

    # Bars 72-79: the flute takes the sax tune and the sax answers.
    flute.play(72, SPRAY, 104, gate=1)
    organ.pad(72, chorus, 57, 76, 3, 52)
    sax.play(72, "r:16 | r:8 eb5:2 d5 c5:4 | r:8 d5:2 a5:1 bb5:5~ | r:16 | r:12 bb5:1 d6 f6:2~ | r:16 | r:8 f5:2 a5 c6 d6 | eb6:8~ c6 |", 82, up=-12)
    keys.arp(72, chorus, "0-1-2-3-2-1-2-31", 55, 75, vel=70, gate=2.2)
    bass.bass(72, chorus, glide, 28, 104)
    drums.groove(72, 8, pocket, .98)

    # Bars 80-95: eight bars of electric piano, then eight of vibes.
    lead.play(80, """
        d5:6~ f5:2 g5:8~ | r:4 bb5:3 g5 f5:2 d5:4 | d5:6~ f5:2 bb5:4~ a5:2 g5 | g5:8~ r:4 a5 |
        bb5:6~ g5:2 eb5:8~ | r:2 f5 a5:4 c6 a5:2 f5 | eb5:3 g5 bb5:2 d6:4 c6 | c6:6~ bb5:2 f#5:8~ |""", 96, gate=1)
    vibes.play(88, """
        r:4 g5+bb5:2 r d5+f5:4 r | r:2 g5 bb5 d6:4~ bb5:2 g5 r | r:4 a5:2 bb5 d5:4 r | g5:3 f5 eb5:2 a5:4 c6 |
        r:4 d6:2 c6 g5:4 r | r:2 f5 a5 c6:4~ a5:2 f5 r | eb5+g5:3 eb5+g5 f5+a5:2 g5+bb5:8~ | f#5+c6:6 r:2 bb4 c5 d5 f#5 |""", 92)
    for bar in (80, 88):
        keys.comp(bar, verse, pattern, 55, 74, 4, 72, strum=5)
    bass.play(80, line, 100)
    bass.play(88, line, 102)
    drums.groove(80, 16, pocket, .96)
    fill(87)

    # Bars 96-103: riff and tune at once, then home.
    vibes.play(96, FERRY.rsplit("|", 3)[0] + "|", 100)
    organ.play(96, FERRY.rsplit("|", 3)[0] + "|", 86)
    sax.play(96, "r:14 bb5:1 d6 | f6:6~ d6:2 bb5:8~ | r:14 d6:1 f6 | g6:6~ d6:2 c6:8~ | bb5:6~ c6:2 d6:4 eb6 | f6:4 d6:2 c6 a5:4 r |", 86, up=-12)
    keys.comp(96, verse, pattern, 55, 74, 4, 76, strum=5, bars=6)
    bass.play(96, "|".join(line.split("|")[:6]) + "|", 106)
    drums.groove(96, 6, pocket + "\nclap : 84 : ----X-------X---", 1.03)
    unison = "d5:3 d5:1 r:2 d5 c5:1 bb4 c5:2 g4:1! f4! r g4!> | r:4 a5:4~ "
    for part, up, vel in ((vibes, 0, 102), (organ, 0, 90), (sax, 0, 92), (solo, 12, 84), (bass, -24, 108)):
        part.play(102, unison + ("bb5:8~ |" if part is not bass else "g3:8 |"), vel, up=up)
    drums.groove(102, 1, pocket)
    vibes.play(104, "r:2 d6:3 bb6 a6:2 f#6 g6:4 |", 88)
    keys.play(103, "r:4 c5+eb5+g5:4 g4+d5+f5+bb5:8 |", 86, gate=1.3)
    drums.hit(103, 4, "snare kick", 84)
    drums.hit(103, 8, "crash kick", 76, 8)
    for bar in (7, 23, 31, 47, 55, 79):
        fill(bar, short=True)
    s.spotlight(40, 48, vibes)
    s.spotlight(96, 102, vibes, organ, depth=.8)
    s.shade((0, .86), (8, .88), (24, .94), (32, .93), (40, 1), (48, .92), (56, .94), (64, 1), (80, .9), (88, .97), (96, 1))
    return s


# A knock on one note, then the turn. It climbs every other bar, and the last cadence is the title motto.
GLASS = """
    r:2 e5 e5:3 g5 e5:2 c5:4 | r:2 d5 d5:3 e5 b4:6~ | r:2 e5 e5:3 g5 b5:2 g5:4 | a5:3 g5 e5:2 c5:8~ |
    r:2 f5 f5:3 a5 f5:2 d5:4 | r:2 e5 e5:3 f5 d5:6~ | r:2 e5 g5:3 b5 d6:2 b5:4 | c6:3 b5 g#5:2 e5:8~ |
    r:2 e5 e5:3 g5 e5:2 c5:4 | r:2 d5 d5:3 e5 b4:6~ | r:2 e5 e5:3 g5 b5:2 g5:4 | a5:3 g5 e5:2 g5:8~ |
    r:2 a5 a5:3 c6 a5:2 f5:4 | r:2 g5 g5:3 a5 f5:2 d5:4 | g5:3 e5 d5:2 b4 c5:6~ | r:2 e5 e5:3 g5 e5:6~ |"""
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
    mute = s.part("Muted guitar", 4, 28, 104, 96, 30, human=3, enters=(0, 88))
    whale = s.part("Whale", 4, 54, 102, 40, 120, 30, human=0, enters=72)
    bass = s.part("Upright bass", 5, 32, 121, 64, 8, human=3, deep=.8, touch=1.12)
    strings = s.part("Strings", 6, 49, 76, 44, 64, human=6)
    ocarina = s.part("Ocarina", 7, 79, 85, 60, 60, breath=True)
    piano = s.part("Piano", 8, 0, 116, 70, 44, touch=1.02)
    harp = s.part("Harp", 9, 46, 86, 32, 56)
    drums = s.part("Drums", 10, 0, 93, 64, 18, human=2)
    choir = s.part("Choir", 11, 52, 67, 72, 66, human=6)
    cello = s.part("Cello", 12, 42, 89, 54, 54, breath=True)
    pad = s.part("Warm pad", 13, 89, 88, 80, 64, human=6)
    sea = s.part("Water", 14, 122, 69, 64, 40)
    crash = s.part("Reverse cymbal", 15, 119, 93, 64, 60)

    sub = s.part("Sub bass", 16, 39, 117, 64, 0, human=0, enters=(0, 112))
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
        hat    : 62  : x-o-x-o-x-o-x-o-
        conga  : 54  : ------x----x--x-""".replace("|", "")
    broken = """
        kick   : 110 : X--x--X---xX--x-|X--x--X-x--X----
        snare  : 92  : ----X--o-o--X--o
        hat    : 62  : x-o-x-o-x-o-x-o-
        open   : 62  : --x---x---x---x-""".replace("|", "")
    lick = "R:1 .:1 R:1 8:1 .:2 5:1 8:1 .:1 R:1 .:1 5:1 8:1 .:1 8:1 a:1"
    pump = "R:3 .:3 R:2 .:2 5:2 8:1 8:1 5:2"
    figure = "x=--x=-x--x=-x--|--x=-x=---x=x=--".replace("|", "")
    ripple = "0-23-12-30-21-32"

    # The sub ducks under every kick, as a side-chained compressor would make it.
    heave = ".:2 R:2 .:2 R:2 .:2 R:2 .:2 R:1 .:1"

    def lift(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            crash.strike(s.tick(bar + .2), 1200, 60, 84 * level)
            drums.groove(bar + .75, .25, "clap : 80 : --x-\ntom3 : 80 : x---", level)
            drums.hit(bar + 1, 0, "crash", 84 * level)
            return
        drums.groove(bar, 1, "snare : 78 : --------x---x-x-\ntom3 : 80 : --------x--x--x-", level)
        crash.strike(s.tick(bar + .2), 1200, 60, 90 * level)
        drums.hit(bar + 1, 0, "crash", 92 * level)

    # Bars 0-23: water, a two-chord tide, a pulse, the bass.
    for bar, water in ((0, sea), (4, sea), (160, sea2), (164, sea2), (167, sea2)):
        water.strike(s.tick(bar), 4 * 1500, 60, 70)
    pad.pad(0, tide, 57, 76, 4, 58, bars=16)
    pad.swell(0, 6, 30, 112)
    keys.comp(1, changes("Fmaj9 | Am9 | Fmaj9 | Am9 | Fmaj9 | Am9 | Fmaj9"), figure[16:] + figure[:16], 57, 76, 4, 70, strum=5)
    keys.comp(8, tide, figure, 57, 76, 4, 74, strum=5, bars=16)
    box.play(4, "r:8 e6:2 e6 g6:4 | r:16 | r:8 e6:2 e6 g6:4 | r:16 | r:8 e6:2 e6 b6:4 | r:16 | r:4 e6:2 d6 b5 g5 e5:4 | r:16 |", 70)
    drums.groove(4, 4, "hat : 56 : x-o-x-o-x-o-x-o-\nshaker : 46 : x-o-x-o-x-o-x-o-")
    drums.groove(8, 8, "kick : 100 : X---X---X---X---\nhat : 62 : x-o-x-o-x-o-x-o-\nshaker : 50 : x-o-x-o-x-o-x-o-\nblock1 : 46 : ---x--x----x--x-")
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
        if bar != 56:
            mute.arp(bar, chords, "00-0-0-010-0-01-", 57, 74, 3, vel=66 * level, gate=.7)
        bass.bass(bar, chords, lick + " | " + pump, 28, 100 * level)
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
        r:4 e5:2 g5 a5:6~ r:2 | r:2 d5 g5:3 b5 a5:2 g5:4 | g5+b5:6~ e5+g5:2 r:8 | r:2 c6 b5:3 a5 g5:2 e5:4 |
        r:4 a5:2 c6 f6:6~ r:2 | e6:3 d6 c6:2 a5:4 r | r:4 e5:2 g5 d6:4 b5 | c6:3 b5 g#5:2 e5:4 r |
        r:2 c6+e6 r c6+e6 c6+g6:4 a5+e6 | b5+d6:6~ g5+b5:2 r:8 | r:2 g5 b5:3 d6 e6:2 d6:4 | c6:6~ b5:2 a5:4 r |
        r:4 f5:2 a5 e6:4 c6 | f6:3 d6 c6:2 a5:4 r | g5+b5+d6:4 e5+g5+c6 d5+g5+b5 c5+e5+g5 | a5:6~ c6:2 e6:4 r |""", 88)
    bed(56, verse, .96)
    drums.groove(56, 8, broken, .9)
    drums.groove(64, 8, house, 1.02)
    strings.pad(64, answer, 60, 81, 3, 54)
    choir.pad(64, answer, 60, 76, 3, 50)

    # Bars 72-79: the dive. Only a heartbeat, harp, choir and a distant ocarina.
    drums.hit(72, 0, "crash kick", 100, 8)
    drums.groove(72, 8, "kick : 70 : X-------X-------\nshaker : 40 : x-x-x-x-x-x-x-x-")
    sub.glide(72, 43, 30, (1, -11, -11, -11, -12, -12, -12), 112)
    deep = changes("Ab6 | Gm7 | F6 | Em7 | Dm7 | G9sus | Cadd9 | E7")
    harp.arp(72, deep, "0-1-2-3-4-3-2-1-", 55, 72, vel=68, gate=4)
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
    piano.play(80, """
        f3:2 c4 a4 c4 g4 c4 a4 c4 | g3 d4 b4 d4 a4 d4 b4 d4 | e3 b3 g4 b3 d4 b3 g4 b3 | a3 e4 c5 e4 b4 e4 c5 e4 |
        d3 a3 f4 a3 e4 a3 f4 a3 | g3 d4 c5 d4 a4 d4 c5 d4 | c3 g3 e4 g3 d4 g3 e4 g3 | e3 g#3 d4 g#3 c4:8 |""", 56, gate=2)
    drums.groove(84, 4, "hat : 52 : x-o-x-o-x-o-x-o-\nkick : 76 : X---------------\nstick : 58 : ----x-------x---")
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
    strings.play(104, octaves(DEPTHS), 90, gate=1)
    choir.pad(104, depths, 57, 77, 4, 62)
    keys.comp(104, depths, figure, 57, 76, 4, 74, strum=5)
    harp.arp(104, depths, "0-1-2-3-4-3-2-1-", 60, 79, vel=62, gate=2.4)
    bass.bass(104, depths, pump, 28, 104)
    drums.groove(104, 8, broken, .95)

    # Bars 112-135: ocarina solo, first loose and then climbing over the full floor.
    ocarina.play(112, """
        r:4 e5:2 g5 c6:6~ r:2 | b5:3 g5 d5:2 e5:4 r | r:4 g5:2 b5 e6:6~ r:2 | c6:3 b5 g5:2 e5:4 r |
        r:4 f5:2 a5 d6:4 c6 | a5:6~ c6:2 f5:4 r | r:4 g5:2 b5 d6:6~ r:2 | c6:3 b5 g#5:2 e5:4 r |
        r:2 a5 c6:3 e6 c6:2 a5:4 | b5:6~ d6:2 g5:4 r | r:4 b5:2 d6 g6:4 e6 | e6:6~ c6:2 a5:4 r |
        r:4 d6:2 e6 f6:4 c6 | e6:3 d6 c6:2 a5:4 r | r:4 g5:2 b5 e6:4 d6 | c6:6~ b5:2 a5:8~ |""", 92)
    bed(112, verse)
    drums.groove(112, 16, house)
    strings.pad(120, answer, 60, 81, 4, 58)
    lift(119)
    wind = changes("Am9 | Fmaj9 | Am9 | Fmaj9 | Am9 | Fmaj9 | Am9 | E7alt")
    keys.comp(128, wind, figure, 57, 76, 4, 78, strum=5)
    bass.bass(128, wind, lick, 28, 104)
    mute.arp(128, wind, "00-0-0-010-0-01-", 57, 74, 3, vel=70, gate=.7)
    choir.play(128, "e5+g5:6~ d5+g5:2 c5+e5:8~ | c5+e5:16~ | e5+g5:6~ g5+b5:2 a5+c6:8~ | g5+c6:16~ | e5+g5:6~ d5+g5:2 c5+e5:8~ | c5+e5:16~ | e5+g5:6~ g5+b5:2 a5+c6:8~ | g#5+c6:16~ |", 82, gate=1)
    piano.play(128, "r:8 b5+b6:2 g5+g6 e5+e6:4 | r:16 | r:8 c6+c7:2 b5+b6 g5+g6:4 | r:8 e5+e6:2 g5+g6 a5+a6:4 | r:8 b5+b6:2 g5+g6 e5+e6:4 | r:16 | r:8 c6+c7:2 b5+b6 g5+g6:4 | r:8 e5+e6:2 g5+g6 g#5+g#6:4 |", 78)
    # Strings open slowly toward the last theme.
    strings.pad(128, wind, 60, 84, 4, 60)
    strings.swell(128, 136, 70, 124)
    drums.groove(128, 8, house, .95)
    lift(135, .9)

    # Bars 136-151: full light. Ocarina, strings and piano share the theme, and halfway the water rises a tone.
    theme, verse = lifted(GLASS, verse, 7 * 16, 2)
    ocarina.play(136, theme, 100, gate=.98)
    strings.play(136, octaves(theme), 60, gate=1)
    piano.arp(136, verse, "2-13-24-13-24-35", 60, 79, 4, vel=74, gate=2)
    cello.play(136, lifted("""
        f3:12~ g3:4 | b3:16~ | g3:12~ b3:4 | c4:8~ b3:4 g3 | f3:8~ a3 | c4:12~ a3:4 | g3:16~ | g#3:8~ e4 |
        a3:12~ c4:4 | b3:8~ d4 | g3:8~ b3 | c4:12~ e4:4 | f4:8~ d4 | c4:8~ f4 | e4:12~ g4:4 | a4:16~ |""", verse, 7 * 16, 2)[0], 88, gate=1)
    choir.pad(136, verse, 60, 81, 4, 60)
    choir.play(144, "a5:8~ c6:4 e6 | d6:12~ b5:4 | b5:8~ d6 | c6:8~ b5 | f6:12~ d6:4 | c6:8~ a5 | b5:8~ g5 | a5:16~ |", 76, up=-10, gate=1)
    bed(136, verse, 1.05)
    drums.groove(136, 16, house)
    lift(143)

    # Bars 152-169: the tide goes out the way it came in, a tone above where it started.
    tide = changes("Am9 | Fmaj9 | Am9 | Fmaj9", up=2)
    keys.comp(152, tide, figure, 57, 76, 4, 74, strum=5, bars=12)
    bass.bass(152, tide, lick, 28, 100, bars=8)
    mute.arp(152, tide, "00-0-0-010-0-01-", 57, 74, 3, vel=64, gate=.7, bars=8)
    drums.groove(152, 4, house)
    drums.groove(156, 4, "kick : 100 : X---X---X---X---\nhat : 58 : x-o-x-o-x-o-x-o-\nshaker : 48 : x-o-x-o-x-o-x-o-")
    drums.groove(160, 4, "hat : 48 : x-o-x-o-x-o-x-o-\nblock1 : 44 : ---x--x----x--x-")
    box2.play(152, "r:8 e6:2 e6 g6:4 | r:16 | r:8 e6:2 e6 b6:4 | r:16 |" * 4, 72, up=2)
    ocarina.play(156, "r:4 c5:4~ e5:2 g5:6~ | e5:16~ | r:16 | r:16 | r:4 c5:4~ e5:2 g5:6~ | c6:16~ |", 78, up=2)
    pad2.pad(152, tide, 57, 76, 4, 56, bars=16)
    harp.arp(160, tide, ripple, 65, 84, vel=54, gate=3, bars=8)
    pad2.swell(164, 169.5, 112, 40)
    for bar in (15, 31, 39, 55, 63, 95, 103, 111, 127, 151):
        lift(bar, short=True)
    s.spotlight(56, 64, piano)
    s.spotlight(136, 152, ocarina, strings, depth=.8)
    piano.play(168, "b2+f#3+d4+a4+c#5:16 | a5:3 f#6 e6:2 c#6 d3+a3+f#4+d6:6 |", 58, gate=1.3, strum=26)
    s.shade((16, .82), (24, .88), (32, .92), (40, .9), (48, .93), (56, .9), (64, .97), (72, 1), (88, .87), (96, .93), (104, 1),
            (112, .87), (120, .95), (128, .92), (136, 1))
    return s


STRAND_VAMP = """
    r:2 e5 a5:3 g5 e5:2 d5:4 | c5:3 a4 c5:2 e5:6~ r:2 | r:2 e5 a5:3 c6 b5:2 a5:4 | f#5:3 e5 d5:2 a4:6~ r:2 |
    f5:3 e5 d5:2 b4:4 a4:2 b4 | d5:3 e5 f5:2 a5:4 g5:2 f5 | e5:3 d5 c5:2 ab4:4 bb4:2 c5 | c#5:3 e5 g5:2 bb5:4 a5:2! r |"""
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
    bass = s.part("Upright bass", 3, 32, 122, 64, 8, human=3, deep=.85, touch=1.15)
    flute = s.part("Flute", 4, 73, 80, 46, 46, breath=True)
    kalimba = s.part("Kalimba", 5, 108, 111, 30, 40, human=3)
    trombone = s.part("Trombone", 6, 57, 99, 72, 44, breath=True)
    voices = s.part("Voices", 7, 53, 94, 64, 56, human=5)
    strings = s.part("Strings", 8, 48, 78, 48, 60, human=6)
    guitar = s.part("Nylon guitar", 9, 24, 94, 98, 28, human=3)
    drums = s.part("Batucada", 10, 0, 96, 64, 20, human=3)
    sax = s.part("Tenor sax", 12, 66, 101, 54, 44, breath=True)

    vamp = changes(STRAND_VAMP_CHORDS)
    tune, bridge = changes(STRAND_CHORDS, up=-2), changes(AWNING_CHORDS, up=-2)
    surdo = "R:3 5:3 .:2 5:3 8:2 .:1 5:1 a:1"
    chop = "x--x--x-x--x-x--|--x-x--x--x-x--x".replace("|", "")
    batucada = """
        surdo2  : 118 : ----X-------X-xx
        surdo1  : 92  : X-------X-------
        shaker  : 68  : X-oxX-oxX-oxX-ox
        stick   : 80  : x-x-xx-x-x-xx-x-|-x-xx-x-x-xx-x-x
        agogo1  : 66  : x-x--x----x-x---|x--x----x-x--x--
        agogo2  : 64  : ----x--x-x----x-|-----x-x----x--x
        """.replace("|", "")
    light = """
        surdo2  : 104 : ----X-------X--x
        surdo1  : 80  : X-------X-------
        shaker  : 64  : X-oxX-oxX-oxX-ox
        stick   : 66  : x--x--x---x--x--|--x--x--x---x---
        agogo1  : 52  : x-x--x----x-x---|x--x----x-x--x--
        """.replace("|", "")
    parade = batucada + """
        snare   : 70 : o--X--o-X--o--X-
        cuica1  : 60 : --x-----x--x----
        clap    : 62 : ----x-------x---
        """

    def turn(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "timbal1 : 74 : x--x\nsnare : 60 : x---", level)
            return
        drums.groove(bar, 1, "snare : 76 : x-----x-x---x---\ntimbal1 : 74 : ---x------x---x-", level)
        drums.hit(bar + 1, 0, "crash", 68 * level)

    def band(bar: int, chords: Changes, level: float = 1.0, drive: str = light) -> None:
        rhodes.comp(bar, chords, "x=======--x=====x=======--x==x--" if chords is bridge else chop, 55, 74, 4, 70 * level,
                    gate=.6, strum=3, push=2)
        if drive is not light:
            guitar.comp(bar, chords, "x--x--x---x-x---", 52, 71, 3, 62 * level, gate=.6, strum=6, push=1)
        bass.bass(bar, chords, surdo, 28, 102 * level)
        drums.groove(bar, chords.steps // 16, drive, level)

    # Bars 0-31: the parade approaches, then the vamp on piano.
    drums.groove(0, 2, "surdo2 : 110 : ----X-------X-xx\nsurdo1 : 86 : X-------X-------\nshaker : 58 : XooxXooxXooxXoox")
    drums.groove(2, 2, light, .85)
    drums.groove(4, 4, batucada, .9)
    drums.hit(3, 12, "whistle2", 52, 3)
    turn(7, .8)
    kalimba.arp(4, changes("Am9 | D13 | Am9 | D13"), "0-2-13-2-0-31-2-", 64, 81, vel=72)
    rhodes.comp(8, vamp, chop, 55, 74, 4, 74, gate=.6, strum=3, push=2)
    bass.bass(8, vamp, surdo, 28, 100)
    drums.groove(8, 8, light, .92)
    guitar.comp(12, changes("G13 | G13 | Bb7#11 | A7alt"), "x-ox--x-ox--x-o-", 52, 71, 3, 64, gate=.6, strum=6)
    kalimba.play(12, "r:12 b4:2 f5 | r:16 | r:12 bb5:2 e5 | r:16 |", 82)
    piano.play(16, STRAND_VAMP, 94)
    band(16, vamp, .95)
    piano.play(24, octaves(STRAND_VAMP, 12), 78)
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
        r:8 b5:2 f#6:1 a6:5~ | r:8 a5:2 e6:1 g6:5~ | r:16 | r:8 c#6:2 f#6:1 a6:5~ | r:16 | r:8 e6:2 b5 g5 e5 | r:8 a5:2 e6:1 f#6:5~ | r:16 |
        r:8 f#6:4~ d6 | f6:8~ g#6 | e6:16~ | r:16 | r:8 a6:4~ f#6 | g6:8~ e6 | r:8 a5:2 d6 f#6:4 | r:16 |""", 76, up=-2)
    strings.pad(56, bridge, 57, 78, 4, 56)
    strings.swell(56, 72, 80, 116)
    band(56, bridge)

    # Bars 72-87: piano solo on the vamp.
    piano.play(72, """
        r:2 a4 c5 e5 g5:4 e5:2 c5 | f#5:6~ e5:2 d5:4 r | r:2 c5+e5 r c5+e5 g5+c6:4 e5+a5 | f#5+b5:6~ e5+a5:2 r:8 |
        r:2 b4 d5 f5 a5:4 g5:2 f5 | e5:6~ d5:2 b4:4 r | r:2 ab4 c5 e5 g5:4 e5:2 c5 | g5:3 f5 c#5:2 a4:4 r |
        e5+e6:6~ c5+c6:2 a4+a5:4 r | r:4 f#5:2 a5 c6:4 a5:2 f#5 | r:2 c5+e5 r c5+e5 a5+c6:4 g5+b5 | f#5+a5:6~ e5:2 d5:4 r |
        r:2 d5 f5 a5 b5:4 a5:2 f5 | g5:6~ e5:2 d5:4 r | r:2 ab4+d5 r ab4+d5 c5+e5:4 d5+g5 | c#5+f5:6~ e5:2 a4:4 r |""", 92)
    band(72, vamp, .96, light)
    band(80, vamp, 1.0, batucada)
    turn(87)

    # Bars 88-103: the batucada strolls past, then the piano picks up the vamp in chords.
    drums.groove(88, 8, parade, .9)
    # The vamp strolls along behind the drums.
    bass.bass(88, vamp, surdo, 28, 98)
    rhodes.comp(88, vamp, chop, 55, 74, 4, 66, gate=.6, strum=3, push=2)
    turn(95, .8)
    kalimba.play(90, "r:8 e5:2 g5 a5:4~ | r:16 | r:8 b4:2 d5 f5:4~ | r:16 | r:8 ab5:2 g5 e5:4~ | r:16 |", 92)
    piano.play(96, """
        r:4 e4+g4+c5:2! r a4+c5+e5:4 r | r:16 | r:4 e4+g4+c5:2! r a4+c5+g5:4 r | r:8 c5+e5+a5:2! c5+e5+f#5! r:4 |
        r:4 f4+a4+d5:2! r f4+b4+e5:4 r | r:16 | r:4 ab4+d5+e5:2! r bb4+d5+ab5:4 r | r:8 g4+c#5+f5:2! g4+c#5+f5! r:4 |""", 84)
    voices.play(96, "r:16 | c5:4 a4 e5:8~ | r:16 | r:4 f#5:4 e5 c5 | r:16 | b4:4 d5 f5:8~ | r:16 | r:4 g5:4 f5 c#5 |", 76)
    band(96, vamp, 1.04, batucada)

    # Bars 104-119: the tune on voices and flute.
    voices.play(104, STRAND, 98, up=-2)
    flute.play(104, STRAND, 80, up=-2)
    band(104, tune, 1.02, batucada)
    strings.pad(112, changes(STRAND_CHORDS.rsplit("\n", 1)[1], up=-2), 57, 79, 4, 56)
    turn(119)

    # Bars 120-135: tenor solo on the tune.
    sax.play(120, """
        r:4 a4:2 f#5 e5:6~ r:2 | d5:3 b4 a4:2 d5:6~ r:2 | r:4 f#5:2 a5 c6:4 a5 | b5:6~/ a5:2 f#5:4 r |
        r:2 g5 b5:3 a5 g5:2 e5:4 | f#5:3 e5 c#5:2 a4:6~ r:2 | r:4 f#5:2 a5 b5:4 a5:2 f#5 | e5:4 g5 f#5:2 a5 c6:4 |
        b5:6~/ d6:2 a5:4 f#5 | bb5:6~ g5:2 d5:4 e5 | r:4 c#5:2 e5 a5:6~ r:2 | b5:3 a5 f#5:2 d#5:4 c5 |
        r:4 e5:2 g#5 b5:6~ r:2 | d6:3 b5 g#5:2 f#5:6~ r:2 | g5:4 b5 d6:3 b5 g5:2 | c#6:6~ b5:2 a5:4 r |""", 96, up=-14)
    # Tenor over the light kit; the band walks back in at the bridge.
    bass.bass(120, changes(STRAND_CHORDS.rsplit("\n", 1)[0], up=-2), surdo, 28, 100)
    rhodes.comp(120, changes(STRAND_CHORDS.rsplit("\n", 1)[0], up=-2), chop, 55, 74, 4, 62, gate=.6, strum=3, push=2)
    drums.groove(120, 7, light, .92)
    band_tail = changes(STRAND_CHORDS.rsplit("\n", 1)[1], up=-2)
    band(128, band_tail, 1.0, light)
    drums.groove(128, 8, "ride : 62 : x-xxx-xxx-xxx-xx")
    kalimba.arp(128, band_tail, "0-2-13-2-0-31-2-", 64, 81, vel=68)

    # Bars 136-151: flute and voices take the awning theme.
    flute.play(136, AWNING, 88, up=10, gate=1)
    strings.pad(136, bridge, 57, 77, 3, 54)
    trombone.play(144, shift(harmony("|".join(AWNING.split("|")[8:]), changes(AWNING_CHORDS.rsplit("\n", 1)[1]), gap=5), -12), 66, up=-2)
    voices.play(136, AWNING, 80, up=-2)
    band(136, bridge, 1.03, batucada)
    turn(151)

    # Bars 152-159: everything drops away under the piano, then strolls back in.
    piano.play(152, STRAND_VAMP, 88)
    rhodes.pad(152, vamp, 55, 74, 4, 58)
    drums.groove(152, 4, "shaker : 60 : XooxXooxXooxXoox\nagogo1 : 60 : x-x--x----x-x---\nagogo2 : 58 : ----x--x-x----x-\nsurdo2 : 90 : ------------X---")
    drums.groove(156, 3.75, batucada, .92)
    bass.bass(156, changes("G13 | G13 | Bb7#11 | A7alt"), surdo, 28, 98)
    drums.patch(160, 16)
    drums.hit(160, 0, "crash", 70)

    # Bars 160-175: the whole street, in D.
    high = changes(STRAND_CHORDS)
    voices.play(160, STRAND, 94)
    flute.play(160, STRAND, 84)
    kalimba.arp(160, high, "0-2-13-2-0-31-2-", 64, 81, vel=62)
    sax.play(168, shift(harmony("|".join(STRAND.split("|")[8:]), changes(STRAND_CHORDS.rsplit("\n", 1)[1])), -12), 80)
    band(160, high, .95, batucada)
    turn(175)

    # Bars 176-186: a last vamp that shrinks to a tag.
    outro = changes("D69 | Bm9 | Em9 | A13")
    band(176, outro, .95, batucada)
    band(180, outro, .92, batucada)
    tag = "r:2 a4 d5:3 e5:1 f#5:4 e5:2 d5 | b4:4 r:2 a4 d5:3 e5:1 f#5:2 a5 | g5:3 f#5 e5:2 b4:3 d5 g5:2 | f#5:3 e5 c#5:2 a4:4 r |"
    for part, line, vel in ((voices, tag * 2, 90), (flute, tag * 2, 80), (sax, harmony(tag * 2, outro), 84)):
        part.play(176, line, vel)
    piano.play(176, "r:8 a5+d6+f#6:2! a5+d6+f#6! a5+d6+e6:4 | r:16 | r:8 g5+b5+d6:2! g5+b5+d6! b5+d6+f#6:4 | r:16 |" * 2, 88)
    # The second time round the trombone brings the title motto to the beach.
    trombone.play(180, "a3:8> f#4~ | e4:6~ c#4:2 d4:8~ |", 88, gate=1)
    s.ritard(184, 186, 116, 88)
    close = changes("Em9 A13 | Dmaj9")
    voices.play(184, "g5:3 f#5 e5:2 c#5:3 e5 a5:2 | f#5:4 d5:12~ |", 96)
    flute.play(184, "b5:3 a5 g5:2 e5:3 g5 c#6:2 | a5:16~ |", 80)
    sax.play(184, "b4:3 b4 b4:2 g4:3 g4 g4:2 | a4:16~ |", 82)
    strings.pad(184, close, 60, 81, 4, 66)
    rhodes.comp(184, close, "x==x==x=x==x==x=|X===============".replace("|", ""), 55, 74, 4, 74, strum=8)
    bass.play(184, "e2:3 b2 e3:2 a2:3 e3 a2:2 | d2:16~ |", 104)
    drums.groove(184, 1, "surdo2 : 92 : X-----X-X-----X-\nshaker : 66 : XooxXooxXooxXoox")
    piano.play(185, "a4+d5+f#5+a5:4> r a5:2 c#6 f#6:4 | a6+d7:16 |", 86, gate=1.1)
    drums.hit(185, 0, "crash kick surdo2", 78, 16)
    drums.hit(186, 0, "tri2", 58, 16)
    for bar in (15, 23, 39, 55, 71, 79, 103, 111, 127, 135, 143, 183):
        turn(bar, short=True)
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
    """Kalimbas in three over a bass in four. A pan flute calls across the headland and a few voices hum back."""
    s = Song("On the Headland", 75, 385.52, swing=.51)
    kalimba = s.part("Kalimba", 1, 108, 116, 36, 48, human=3, touch=1.15)
    balafon = s.part("Balafon", 2, 12, 106, 92, 40, human=3)
    call = s.part("Pan flute", 3, 75, 96, 58, 64, breath=True)
    piano = s.part("Piano", 4, 0, 116, 70, 44, touch=1.06)
    bass = s.part("Upright bass", 5, 32, 122, 64, 10, lag=3, human=3, deep=.9, touch=1.13)
    ground_bass = s.part("Upright bass on the summit", 5, 32, 122, 64, 10, lag=3, human=3, deep=.95, enters=96, touch=1.03)
    organ = s.part("Offbeat organ", 6, 17, 83, 46, 40, human=2)
    choir = s.part("Choir", 8, 52, 78, 64, 72, human=6)
    strings = s.part("Strings", 9, 48, 76, 48, 66, human=6)
    drums = s.part("Hand drums", 10, 0, 109, 64, 28, human=4)
    kora = s.part("Kora", 11, 46, 81, 100, 48, human=3)
    birds = s.part("Birds", 13, 123, 77, 90, 60)
    reverse = s.part("Reverse cymbal", 14, 119, 86, 64, 60)
    breath = s.part("Shakuhachi", 16, 77, 91, 40, 70, breath=True)

    dusk = s.part("Birds at dusk", 13, 123, 66, 90, 60, enters=113)
    harp = s.part("Kora at dusk", 11, 46, 95, 100, 48, human=3, enters=112)

    vamp = changes("A7 | A7 | G/A | A7")
    verse, lift, anthem = changes(HEADLAND_CHORDS), changes(CLIFFS_CHORDS), changes(ANTHEM_CHORDS)
    # Twelve steps against sixteen: the kalimba comes back to the downbeat every third bar.
    threes, fours = "2-0-3-1-4-2-", "-0-2--1-3-0-2--1"
    riff = """
        a1:2 r:1 a1 c#2:2 e2:1 g2:3 r:1 e2 f#2:2 g2 | a2:3 g2:1 e2:2 c#2 r b1:1 c#2 d2:2 e2 |
        a1:2 r:1 a1 c#2:2 e2:1 g2:3 r:1 e2 f#2:2 g2 | a2:2 c#3:1 b2 a2:2 g2 r e2 e2 c#2 |"""
    stride = "R:2 .:1 R:1 5:2 8:1 7:3 .:1 5:1 3:2 a"
    woods = """
        kick    : 100 : X-----X---x--x--|X--x--X---x-----
        stick   : 84  : ----X-------X--x|----X--x----X-xx
        cabasa  : 60  : x-o-x-o-x-o-x-oo
        tri2    : 42  : --x---x---x---x-
        bongo1  : 72  : --x--x-x--x---x-
        tumba   : 74  : -------x------x-|------x-x-------""".replace("|", "")
    forest = woods + """
        hat     : 58  : -x-x-x-x-x-x-x-x
        bongo2  : 70  : x---x---x--x-x----x-x---x--x----
        block1  : 50  : x--x---x--x-----"""

    def rise(bar: int, level: float = 1.0) -> None:
        drums.groove(bar, 1, "bongo1 : 78 : --------x-x-x-x-\nconga : 78 : ----x-x--x--x---", level)
        reverse.strike(s.tick(bar + .32), 1040, 60, 62 * level)
        drums.hit(bar + 1, 0, "crash", 58 * level)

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
    strings.pad(32, lift, 57, 76, 3, 52)
    strings.swell(32, 40, 78, 116)
    piano.arp(32, lift, "0-12-31-0-12-32-", 57, 76, 4, vel=66, gate=2.6)
    ground(32, lift, 1.0)
    bass.bass(32, lift, "R:3 R 5:2 8:2 .:1 7:1 5:2 a", 28, 100, into="A")
    call.play(40, ANTHEM, 84, gate=1)
    choir.play(40, harmony(ANTHEM, anthem), 66, gate=1)
    kora.arp(40, anthem, "0123432101234321", 57, 76, 4, vel=66, gate=3)
    kalimba.arp(40, anthem, threes, 69, 86, 4, vel=60, gate=2.4)
    bass.bass(40, anthem, "R:6 R:2 5:4 8:4", 28, 98)
    drums.groove(40, 8, "cabasa : 56 : x-o-x-o-x-o-x-oo\ntri : 40 : x---x---x---x---\ntri2 : 42 : --x---x---x---x-\nkick : 96 : X---------x-----\nstick : 72 : --------X-------")
    strings.pad(44, changes("F#m7 | G69 | Bm7 | E9sus E"), 57, 80, 3, 54)

    # Bars 48-55: the voices fade over bass, kora and organ, then a lone breath flute.
    choir.play(48, "c#5+e5+a5:16~ | r:16 |", 72, gate=1)
    kora.arp(48, vamp, "0-1232-1-2343-21", 57, 76, 4, vel=58, gate=3, bars=8)
    strings.pad(48, changes("Aadd9 | Aadd9 | G/A | Aadd9"), 57, 76, 3, 50)
    strings.swell(48, 52, 100, 40)
    bass.play(48, riff * 2, 98)
    kalimba.arp(48, vamp, threes, 69, 86, 4, vel=62, gate=2.4, bars=8)
    organ.comp(48, vamp, "--X---X---X---X-", 62, 78, 3, 64, gate=.3, bars=8)
    drums.groove(48, 8, """
        kick   : 90 : X-----X---x-----|X-----X---x-----
        stick  : 74  : ----X-------X--x|----X--x----X-xx
        cabasa : 56  : x-o-x-o-x-o-x-oo
        block2 : 54  : x--x---x--x-----""".replace("|", ""))
    breath.play(48, """
        r:16 | r:8 e5:2 g5 a5:4~ | b5:6~/ a5:2 g5:8~ | r:16 | r:4 a5:2 c#6 e6:8~ | d6:3 c#6 b5:2 g5:8~ | a5:3 g5 e5:2 d5:4 b4 | a4:12~ r:4 |""", 88)
    piano.play(50, "r:16 | r:4 g4+c#5+e5:2! r g4+c#5+e5! r a4+d5+f#5:4 | r:16 | r:16 | r:16 | r:4 g4+c#5+e5:2! g4+c#5+e5! r:8 |", 80)
    rise(55)

    # Bars 56-71: balafon solo, then piano solo.
    balafon.play(56, """
        a4:2 c#5 e5 g5:4 e5:2 c#5 r | r:4 e5:2! e5! g5 g5 r:4 |
        a5:3 g5:1 e5:2 c#5 e5:4 r | a4+e5:2! r a4+e5! a4+e5! r c#5+g5! d5+a5:4 |
        r:2 c#6:1 b5 a5:2 g5 a5:4 r | r:2 c#6:1 d6 e6:2 d6 b5:4 r |
        a5:3 c#6 e6:2 d6 b5 g5 e5 | a5:4 r a4:2 e5 a5:4 |""", 100)
    kalimba.arp(56, vamp, threes, 69, 86, 4, vel=66, gate=2.4, bars=16)
    organ.comp(56, vamp, "--X---X---X---X-", 62, 78, 3, 68, gate=.3, bars=16)
    bass.play(56, riff * 4, 102)
    drums.groove(56, 8, woods, .97)
    piano.play(64, """
        r:4 c#5+e5+a5:2 r b4+d5+g5:4 r | r:2 a5 c#6:3 b5 a5:2 g5:4 | r:4 b4+d5+g5:2 r d5+g5+b5:4 r | a5:3 g5 e5:2 c#5:4 r |
        r:2 e5 a5:3 c#6 e6:2 c#6:4 | b5:6~ a5:2 g5:4 r | r:2 d5 g5:3 b5 a5:2 f#5:4 | e5+a5:6~ c#5+e5:2 r:8 |""", 94)
    balafon.arp(64, vamp, fours, 57, 74, 4, vel=66, gate=1.4, bars=8)
    drums.groove(64, 8, woods, .97)
    rise(71)

    # Bars 72-87: call and cliffs again with the whole band.
    call.play(72, HEADLAND, 98, gate=.98)
    balafon.play(72, HEADLAND, 80)
    breath.play(72, "r:16 | r:8 g5:4~ b5 | r:16 | r:8 a5:4~ e5 | r:16 | r:8 g5:4~ b5 | a5:8~ f#5 | b5:8~ c#6 |", 74)
    kalimba.arp(72, verse, threes, 69, 86, 4, vel=68, gate=2.4)
    piano.comp(72, verse, "x--x--x-----x---", 57, 74, 4, 70, gate=.6)
    organ.comp(72, verse, "--X---X---X---X-", 62, 78, 3, 66, gate=.3)
    bass.bass(72, verse, stride, 28, 104, into="D")
    drums.groove(72, 8, forest, .92)
    call.play(80, CLIFFS, 98, gate=.98)
    ground(80, lift, .97)
    piano.arp(80, lift, "0-12-31-0-12-32-", 57, 76, 4, vel=70, gate=2.6)
    bass.bass(80, lift, "R:3 R 5:2 8:2 .:1 7:1 5:2 a", 28, 106, into="A")

    # Bars 88-95: the balafon starts a round, the breath flute answers, and the last bar turns toward B major.
    chant = """
        a4:2> a4:1! a4! c#5:2 a4 e5:4> r | r:16 | g4:2> g4:1! g4! b4:2 g4 d5:4> r | r:16 |
        a4:2> a4:1! a4! c#5:2 e5 a5:4> g5:2 e5 | r:16 | a4+e5:4> a4+e5 b4+f#5 b4+f#5 | c#5+f#5+a#5:16> |"""
    balafon.play(88, chant, 98)
    breath.play(88, "r:16 | r:4 e5:2 g5 a5:8~ | r:16 | r:4 d5:2 g5 b5:8~ | r:16 | r:4 a5:2 c#6 e6:8~ | r:16 | r:16 |", 86)
    choir.play(94, "a4+e5:8 b4+f#5 | c#5+f#5+a#5:16 |", 60, gate=1)
    drums.groove(88, 6, """
        kick   : 86  : X-----X---x-----
        conga  : 74  : x--x--x-x--x--x-
        tumba  : 74  : X-----x-X---x---
        bongo1 : 74  : --x--x-x--x---x-
        cabasa : 54  : x-o-x-o-x-o-x-o-""")
    organ.comp(88, changes("A7 | A7 | G | G | A7 | A7"), "--X---X---X---X-", 62, 78, 3, 66, gate=.3)
    kalimba.arp(88, changes("A7 | A7 | G | G | A7 | A7"), threes, 69, 86, 4, vel=62, gate=2.4)
    bass.bass(88, changes("A7 | A7 | G | G | A7 | A7 | A B | F#"), "R:3 R 5:2 8:2 .:4 5:2", 28, 96)
    rise(95, .7)

    # Bars 96-111: the anthem in B and then in C, sung softly over the same groove.
    for bar, level, up, tune, chords in ((96, .92, 2, ANTHEM_LIFT, ANTHEM_LIFT_CHORDS), (104, .97, 3, ANTHEM, ANTHEM_CHORDS)):
        summit = changes(chords, up=up)
        choir.play(bar, tune, 78 * level, up=up, gate=1)
        choir.play(bar, harmony(tune, changes(chords)), 62 * level, up=up, gate=1)
        kalimba.arp(bar, summit, threes, 69, 88, 4, vel=70, gate=2.4)
        balafon.arp(bar, summit, fours, 57, 76, 4, vel=70, gate=1.4)
        ground_bass.bass(bar, summit, "R:3 R 5:2 8:2 .:1 7:1 5:2 a", 28, 100, into="C")
        drums.groove(bar, 8, woods, level)
    drums.patch(96, 16)
    valley = changes(ANTHEM_LIFT_CHORDS, up=2)
    strings.pad(96, valley, 57, 76, 3, 46)
    # The second time it goes up once more, to C, and the pan flute joins.
    kora.arp(104, changes(ANTHEM_CHORDS, up=3), "0123432101234321", 57, 78, 4, vel=62, gate=3)
    call.play(104, """
        f#6:3 g#6 f#6:2 d#6:8~ | c#6:3 e6 c#6:2 b5:8~ | f#6:3 g#6 f#6:2 e6:4 c#6 | d#6:12~ r:4 |
        d#6:3 f#6 g#6:2 f#6:8~ | e6:3 c#6 b5:2 e6:8~ | g#6:3 f#6 e6:2 e6:4 c#6 | f#6:16~ |""", 84, up=-11)
    drums.patch(112, 0)
    rise(111, .6)

    # Bars 112-119: everyone walks home. Two kalimbas and the birds stay.
    home = changes("Badd9 | A/B | E/B | Badd9", up=1)
    kalimba.arp(112, home, threes, 69, 88, 4, vel=70, gate=2.4, bars=7)
    balafon.arp(112, home, fours, 57, 76, 4, vel=64, gate=1.4, bars=4)
    choir.play(112, "f#5:4 b5:6~ c#6:2 d#6:4 | c#6:6~ a5:2 e5:8~ | f#5:16~ | d#5:16~ |", 86, up=1, gate=1)
    strings.pad(112, home, 57, 79, 4, 60)
    strings.pad(116, home, 57, 76, 3, 50)
    strings.swell(114, 119, 112, 56)
    drums.groove(112, 2, forest, .9)
    drums.groove(114, 2, woods, .82)
    drums.groove(116, 2, "cabasa : 48 : x-o-x-o-x-o-x-oo\ntri : 38 : x---x---x---x---\ntri2 : 40 : --x---x---x---x-")
    ground_bass.play(112, shift(riff, 3), 96)
    ground_bass.play(116, "c2:12 r:4 | c2:12 r:4 | c2:12 r:4 | c2:16 |", 86)
    call.play(116, "r:4 f#5:2 a5 b5:6~ a5:2 | f#5:3 a5 f#5:2 e5 c#5:6~ | r:2 b4 c#5 e5:4~ g#5:2 f#5 e5 | f#5:3 d#6 c#6:2 a#5:3 b5:5~ |", 84, up=1, gate=1)
    harp.arp(112, home, "0-1232-1-2343-21", 57, 78, 4, vel=60, gate=3, bars=7)
    harp.play(119, "b3:2 b4 eb5 b5 eb6:8 |", 70, up=1, gate=4)
    dusk.strike(s.tick(114), 5 * 1530, 66, 64)
    drums.rest(23, 39, 63, 79)
    s.spotlight(48, 56, breath)
    s.spotlight(96, 112, choir, depth=.86)
    s.shade((8, .82), (16, .9), (24, .93), (40, .95), (48, 1), (56, .89), (64, .95), (72, .92), (80, .98), (88, 1))
    return s


# A shout and its answer, for a crowd. The title motto closes it.
FLAGS = """
    g5:2! g5! e5:4> g5:2! g5! c6:4> | b5:3 a5 g5:2 a5:8~ | f5:2! f5! d5:4> f5:2! f5! b5:4> | a5:3 g5 e5:2 g5:8~ |
    e5:2! e5! c5:4> e5:2! g5! c6:4> | b5:3 a5 f#5:2 d6:8~ | d6:3 c6 a5:2 b5:3 g5 f5:2 | g4:2> e5> d5> b4> c5:8> |"""


def gewonn() -> Song:
    """A friendly brass call from the pier, then steel drums, kalimba and piano until the lamps come on."""
    s = Song("Flags Above the Harbor", 113, 91.33)
    trumpet = s.part("Trumpets", 1, 56, 102, 76, 48, breath=True)
    steel = s.part("Steel drums", 2, 114, 127, 50, 46, human=3)
    trombone = s.part("Trombones", 3, 57, 84, 54, 48, breath=True)
    marimba = s.part("Marimba", 4, 12, 107, 88, 34, human=3)
    strings = s.part("Strings", 5, 48, 70, 50, 60, human=6)
    flute = s.part("Flute", 6, 73, 102, 42, 50, breath=True)
    piano = s.part("Piano", 7, 0, 121, 80, 36, human=4)
    drums = s.part("Drums", 10, 0, 109, 64, 24, human=3)
    bass = s.part("Bass", 11, 33, 127, 64, 8, human=3, deep=.85)
    glock = s.part("Glockenspiel", 13, 9, 90, 92, 50)
    guitar = s.part("Highlife guitar", 14, 27, 102, 100, 30, 24)
    kalimba = s.part("Kalimba", 15, 108, 123, 34, 42, human=3)

    verse, chorus = changes(CAST_OFF_HOME), changes(HARBOR_CHORDS)
    walk = "R:3 5 8:2 .:4 5:4 | R:3 5 8:2 .:4 5:2 a"
    ripple = "0--1--2---1-2---"
    lap = "x--x--x---x-x---"
    skank = "--xo--x---xo--x-"
    stroll = """
        kick    : 86 : X-----x-X-----x-
        stick   : 72 : ---x--X----x--X-
        shaker  : 58 : x-x-x-x-x-x-x-xo
        conga   : 70 : --x---X---x---X-
        agogo1  : 56 : x--x----x-x-----"""
    dance = stroll + """
        open    : 48 : --x---x---x---x-
        tumba   : 64 : x-------x--x----
        clap    : 54 : ----x-------x---"""

    def band(bar: int, chords: Changes, drive: str, level: float = 1.0) -> None:
        kalimba.arp(bar, chords, ripple, 67, 86, vel=62 * level)
        marimba.comp(bar, chords, lap, 55, 74, 2, 68 * level)
        guitar.comp(bar, chords, skank, 60, 77, 3, 58 * level, gate=.6, strum=7)
        bass.bass(bar, chords, walk, 31, 92 * level)
        drums.groove(bar, chords.steps // 16, drive, level)

    def fill(bar: int) -> None:
        drums.groove(bar + .5, .5, "timbal1 : 80 : x--x--xx\nconga : 74 : ----x-x-")
        drums.hit(bar + 1, 0, "crash", 62)

    # Bars 0-3: the harbor band plays the title theme's opening, and the steel drums wave back.
    call = "|".join(CAST_OFF.split("|")[:3]) + "| r:2 g5 e5 c5:3 d5 g5:4 |"
    heralds = changes("C | F | G | C G")
    trumpet.play(0, call, 98, gate=1)
    trombone.play(0, shift(harmony(call, heralds, 2), -12), 86, gate=1)
    steel.play(0, "r:12 e5:2 g5 | r:12 a5:2 c6 | r:12 g5:2 b5 | r:16 |", 82)
    bass.bass(0, heralds, "R:6 5:2 R:4 5:4", 31, 92)
    marimba.comp(0, heralds, lap, 55, 74, 2, 62)
    drums.groove(0, 4, stroll, .92)

    # Bars 4-9: the rest of the band drifts in under a flute.
    pier = changes("Am9 | D9 | Fmaj9 | G13sus | Fmaj9 | G13sus G13")
    flute.play(4, """
        e5:6~ c5:2 b5:8~ | a5:6~ f#5:2 e5:8~ | c5:4 e5 a5:6~ g5:2 | f5:4 d5 c5:8~ |
        c6:6~ a5:2 g5:4 e5 | d5:8~ r |""", 92, gate=1)
    steel.play(9, "r:8 g4:2 a4 b4 d5 |", 86)
    strings.pad(4, pier, 55, 74, 3, 54)
    band(4, pier, stroll, .94)

    # Bars 10-17: the winner's tune on steel drums.
    steel.play(10, FLAGS, 100)
    flute.play(14, harmony("|".join(FLAGS.split("|")[4:]), changes("Am9 | D9 | Dm9 G13 | C69")), 70)
    band(10, verse, stroll)
    fill(17)

    # Bars 18-25: the harbor theme, sung by the flute over strings.
    flute.play(18, HARBOR, 94, gate=1)
    strings.pad(18, chorus, 55, 77, 4, 58)
    steel.play(18, """
        r:12 e5:2 a5 | r:16 | r:12 g5:2 b5 | e6:4 r:12 | r:12 e5:2 a5 | r:16 | r:8 e5:2 bb5 e6:4 | r:16 |""", 74)
    guitar.arp(18, chorus, "0-1-2-3-1-2-3-2-", 57, 76, vel=58, gate=2.4)
    marimba.comp(18, chorus, lap, 55, 74, 2, 60)
    bass.bass(18, chorus, "R:6 5:2 R:4 5:2 a", 31, 92)
    drums.groove(18, 8, stroll, .94)

    # Bars 26-33: piano and steel drums toast each other.
    piano.play(26, """
        r:2 e5 g5:3 a5 g5:2 e5:4 | c5:3 a4 c5:2 e5:4 r | r:16 | r:16 |
        r:2 c5 e5:3 g5 b5:2 c6:4 | a5:3 f#5 e5:2 d5:4 r | r:16 | r:8 e5+c6:2 r e5+c6:4 |""", 92)
    steel.play(26, """
        r:16 | r:16 | r:2 d5 g5:3 a5 b5:2 d6:4 | c6:3 a5 g5:2 e5:4 r |
        r:16 | r:16 | r:2 f5 a5:3 c6 b5:2 g5:4 | e5:3 g5 c6:2 g5:4 r |""", 96)
    piano.comp(26, verse, "x-------x-----x-", 52, 67, 3, 56, gate=.7)
    band(26, verse, dance, .97)
    fill(33)

    # Bars 34-42: the tune again with everybody in, and a chord to clink glasses on.
    steel.play(34, FLAGS, 104)
    flute.play(34, FLAGS, 70, up=12)
    trumpet.play(34, harmony(FLAGS, verse), 72)
    glock.play(34, "r:12 g6:2 c7 | r:16 | r:12 f6:2 b6 | r:16 | r:12 g6:2 c7 | r:16 | r:16 | r:16 |", 66, gate=2)
    strings.pad(34, verse, 57, 77, 3, 56)
    band(34, verse, dance)
    steel.play(42, "e5+c6:16 |", 90, gate=1.1)
    kalimba.play(42, "r:2 g5 c6 e6 g6:8 |", 66, gate=2)
    for part, chord in ((strings, "e5+g5+c6:16"), (piano, "c4+g4+d5+e5:16"), (bass, "c2:16"),
                        (trumpet, "g4+c5:16~"), (trombone, "c3+g3+e4:16~")):
        part.play(42, chord, 74, gate=1.05)
    drums.hit(42, 0, "kick crash", 72, 14)
    s.spotlight(10, 18, steel)
    s.spotlight(34, 42, steel)
    s.shade((0, 1), (4, .92), (10, .97), (18, .94), (26, .97), (34, 1))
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
    sea = s.part("Harbor", 12, 122, 78, 64, 40)

    farewell = s.part("Horn, further out", 9, 58, 81, 24, 116, human=0, enters=31.6)
    phone = s.part("Telephone", 15, 124, 99, 104, 80, human=0, enters=(0, 31))

    quay = changes("Amadd9 | Am/G | F#m7b5 | Fmaj7 E7b9 | Dm9 | Am/C | B7b9 | E7sus E7b9")
    motto = """
        e4:4 c5 b4:2 g#4 a4:4~ | r:4 a4:2 b4 c5:4 e5 | e5:6~ d5:2 c5:4 a4 | c5:4 a4 g#4:6~ e4:2 |
        f4:4 d5 c5:2 a4 b4:4~ | c5:6~ b4:2 a4:4 e5 | f#5:4 d#5 c5:2 b4 a4:4 | b4:6~ a4:2 g#4:8~ |"""
    shuffle = """
        ride   : 80 : x---x---x---x-x-
        pedal  : 66 : ----x-------x---
        snare  : 66 : --------x-------
        kick   : 84 : X---------------"""

    # Bars 0-3: piano alone on the pier, and a ship that is already leaving.
    sea.strike(s.tick(0), 5 * 1500, 60, 66)
    horn.play(0, "r:8 a1+e2:8~ | r:16 | r:16 | r:8 a1+e2:8~ |", 82, gate=.96)
    piano.play(0, """
        a3+e4:4 g4+b4 c5:2 b4 g4:4 | g3+e4:4 a4+c5 b4:2 a4 e4:4 | f#3+e4:4 a4+c5 e5:3^ d5:1 c5:2 a4 | f3+c4+e4:6 a4:2 e3+d4+g#4:4 b4:2 f4 |""", 82, gate=1.05, strum=10)

    # The bank is calling. Nobody picks up, and it tries again at the very end.
    phone.play(1, "r:12 a5:4 | r:16 | a5:4 r:12 |", 56, gate=.9, shape=0)
    phone.play(32, "r:8 a5:4 r:4 |", 46, gate=.9, shape=0)

    # Bars 4-11: the motto on muted trumpet.
    stroll = "x-------x-----o-"
    trumpet.play(4, motto, 74, gate=1)
    piano.comp(4, quay, stroll, 55, 72, 3, 84, gate=.9, strum=12)
    strings.pad(6, changes("F#m7b5 | Fmaj7 E7b9 | Dm9 | Am/C | B7b9 | E7sus E7b9"), 53, 72, 3, 52)
    strings.swell(6, 11.9, 56, 112)
    strings.swell(12, 12.1, 112, 114)
    bass.bass(4, quay, "R:6 .:2 5:4 R:2 a", 28, 98)
    drums.groove(4, 8, shuffle, .92)
    vibes.play(4, "r:16 | r:16 | r:8 e5+a5:8 | r:16 | r:16 | r:8 e5+c6:8 | r:16 | r:8 f5+b5:8 |", 66, gate=1.3)

    # Bars 12-19: clarinet and accordion.
    clarinet.play(12, """
        e4:4 c5 b4:2 g#4 a4:4~ | r:4 a4:2 b4 c5:4 e5 | e5:6~ a5:2 e5:4 c5 | c5:4 a4 g#4:8~ |
        f4:4 d5 c5:2 a4 f5:4~ | e5:6~ d5:2 c5:4 a4 | f#5:4 a5 d#5:2 c5 b4:4 | b4:6~ d5:2 g#4:8~ |""", 88, gate=1)
    accordion.pad(12, quay, 57, 74, 2, 52)
    accordion.swell(12, 20, 74, 112)
    piano.comp(12, quay, stroll, 55, 72, 3, 78, gate=.9, strum=12)
    bass.bass(12, quay, "R:6 .:2 5:4 R:4", 28, 98)
    drums.groove(12, 8, shuffle)

    # Bars 20-27: the clarinet feels sorry for itself, and only the cello listens.
    sorrow = changes("Fmaj9 | G6 | Em7 | Am9 | Dm9 | Bm7b5 | E7sus | E7b9")
    lament = """
        a5:6~ g5:2 e5:4 c5 | b4:6~ d5:2 g5:8~ | g5:4 f#5:2 e5 b4:8~ | c5:6~ e5:2 a5:8~ |
        f5:4 e5:2 d5 a5:4 f5 | d5:4 f5:2 a5 b5:4 a5 | a5:4 b5:2 a5 e5:8~ | g#5:4 b5 d6 b5 |"""
    clarinet.play(20, lament, 96, gate=1)
    accordion.pad(20, sorrow, 57, 74, 3, 46)
    cello.play(20, "f3:8~ a3:4 c4 | b3:8~ g3 | g3:8~ e3 | e3:8~ c4 | a3:8~ f3 | f3:8~ d4 | b3:8~ a3 | g#3:16~ |", 88, gate=1)
    piano.arp(20, sorrow, "0---1---2---1---", 57, 74, vel=66, gate=3)
    bass.bass(20, sorrow, "R:8 5:4 R:2 5", 28, 94)
    drums.groove(20, 8, shuffle, .86)

    # Bars 28-32: the motto once more, slower, and a trombone with no tact.
    s.ritard(28, 32, 80, 58)
    s.tempo(32, 50)
    last = changes("Amadd9 | Fmaj7 | B7b9 E7b9 | Am")
    trumpet.play(28, "e4:4 c5 b4:2 g#4 a4:4~ | r:4 a4:2 c5 e5:6~ d5:2 | c5:4 a4 b4 g#4 | a4:16~ |", 90, gate=1)
    piano.comp(28, changes("Amadd9 | Fmaj7 | B7b9 E7b9"), "X-------x-------", 55, 72, 4, 66, strum=16)
    bass.bass(28, last, "R:8 5:8", 28, 94, bars=3)
    bass.play(31, "a1:8 e2:4 a1 | a1:16 |", 92)
    drums.groove(28, 3, "ride : 54 : x---x-x-x---x-x-\nsnare : 48 : --------x-------")
    strings.pad(28, last, 57, 76, 3, 50)
    strings.swell(28, 32.5, 104, 50)
    trombone.play(31, "r:4 e4:4/ d4/ b3/ | c4:7~\\ r:9 |", 80)
    piano.play(31, "a2+e3+a3:16 | a2+e3+a3+c4:8 r:4 e6+a6:4 |", 74, gate=1.1, strum=24)
    vibes.play(32, "r:12 c6+e6:4 |", 60, gate=2)
    farewell.play(32, "r:2 a1+e2:14~ |", 70)
    drums.hit(32, 12, "tri2", 62, 8)
    return s


def endeloop() -> Song:
    """The party after the party. The title theme moves to the piano and the last bar leads into the first."""
    s = Song("Lamps Along the Pier", 110, 84 * 240 / 110)
    piano = s.part("Piano", 1, 0, 127, 60, 38, touch=1.18)
    steel = s.part("Steel drums", 2, 114, 127, 50, 48, human=3)
    marimba = s.part("Marimba", 3, 12, 97, 90, 36, human=3)
    kalimba = s.part("Kalimba", 4, 108, 104, 32, 44, human=3)
    bass = s.part("Finger bass", 5, 33, 127, 64, 6, lag=3, human=3, deep=.85, touch=1.03)
    strings = s.part("Strings", 6, 48, 92, 48, 60, human=6)
    guitar = s.part("Nylon guitar", 7, 24, 115, 100, 34, human=3)
    flute = s.part("Flute", 8, 73, 85, 42, 50, breath=True)
    choir = s.part("Choir", 9, 52, 87, 64, 64, human=6)
    drums = s.part("Drums", 10, 0, 127, 64, 22, human=3, touch=1.09)
    accordion = s.part("Accordion", 11, 21, 95, 80, 40)

    ocarina = s.part("Ocarina", 12, 79, 103, 56, 62, breath=True, enters=68)
    call = s.part("Pan flute", 13, 75, 108, 30, 64, breath=True, enters=68)
    trumpet = s.part("Trumpet", 14, 56, 125, 88, 48, breath=True, enters=68)
    voices = s.part("Voices", 15, 53, 103, 72, 58, human=5, enters=68)
    vibes = s.part("Vibraphone", 16, 11, 125, 96, 48, enters=68)

    pier = changes("C69 | C69 | Fmaj9 | G9sus")
    verse, asks, chorus = changes(CAST_OFF_HOME), changes(CAST_OFF_CHORDS), changes(HARBOR_CHORDS)
    # The last chorus leans into the vamp in its closing beat.
    finale = changes("C69 | Fmaj9 | G13 | C69 | Am9 | D9 | Dm9 G13 | C69:12 G13:4")
    ripple = "0-21-2-01-2-13-2"
    walk = "R:3 5 8:2 .:4 5:4 | R:3 5 8:2 .:4 5:2 a"
    soft = """
        kick    : 96 : X-----x-X-----x-
        stick   : 76 : ---x--X----x--X-
        shaker  : 56 : x-x-x-x-x-x-x-xo
        conga   : 70 : --x---X---x---X-"""
    stroll = soft + """
        open    : 56 : --x---x---x---x-"""
    dance = stroll + """
        snare   : 74 : ---x--X----x--X-
        tumba   : 66 : x-------x--x----
        agogo1  : 54 : x--x----x-x-----"""

    def band(bar: int, chords: Changes, drive: str = soft, level: float = 1.0, bars: int = 0) -> None:
        total = bars or chords.steps // 16
        kalimba.arp(bar, chords, ripple, 67, 86, vel=66 * level, bars=total)
        marimba.comp(bar, chords, "x--x--x---x-x---", 55, 74, 2, 68 * level, bars=total)
        bass.bass(bar, chords, walk, 31, 96 * level, bars=total)
        drums.groove(bar, total, drive, level)

    def fill(bar: int, level: float = 1.0, short: bool = False) -> None:
        if short:
            drums.groove(bar + .75, .25, "timbal1 : 72 : x--x", level)
            return
        drums.groove(bar + .5, .5, "timbal1 : 76 : x--x--x-\nconga : 70 : ----x-x-", level)
        drums.hit(bar + 1, 0, "crash", 62 * level)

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
        r:12 e5+g5:2! e5+g5! | r:16 | r:8 f5:2 b5 f6:4 | r:8 e6:2 a5 e5:4 | r:12 g5+b5:2! g5+b5! | r:16 | r:8 a5:2 e6 a5:4 | r:8 d5+f5:2 e5+g5 f5+a5 g5+b5 |""", 80)
    band(12, asks, stroll)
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
        r:2 e5 g5 a5 c6:4 a5:2 g5 | r:2 a5 c6 e6 c6:3 a5 g5:2 | b5:3! b5:1! a5:2 f5 d5:4 b4 | g5+e6:3! g5+e6! g5+d6:2! r e5+c6:6 |
        c6:3 b5 a5:2 e5:4 g5 | f#5:2 a5 c6 e6:4 d6:2 c6 a5 | f5:2 a5 d6 c6 b5:3 d6 g5:2 | e5+g5+c6:3> e5+g5+c6 g5:2 r:4 g4:2 b4 |""", 94)
    piano.comp(28, verse, "x-----x-------x-", 52, 67, 3, 56, gate=.6, push=2)
    band(28, verse, stroll)
    guitar.comp(28, verse, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    fill(35)

    # Bars 36-51: marimba and steel chase each other, then a steel solo.
    street = changes("C6 | Bb/C | F/C | C6 | C6 | Bb/C | F/C | G13")
    marimba.play(36, """
        r:2 g5:1 a5 c6:2 a5 g5:3 e5 g5:2 | r:16 | r:2 a5:1 bb5 c6:2 a5 f5:3 a5 c6:2 | r:16 |
        r:2 g5:1 a5 c6:2 e6 d6:3 c6 a5:2 | r:16 | a5:2 c6 f6 c6 a5:3 f5 a5:2 | r:16 |""", 100)
    steel.play(36, """
        r:16 | r:4 bb5:3 a5 g5:2 f5:4 | r:16 | g5:3 e5 c5:2 g4:4 r | r:16 | r:4 f6:3 d6 bb5:2 g5:4 | r:16 | g5:3 a5 c6:2 d6:8 |""", 98)
    choir.play(36, "r:16 | r:8 d5+f5:3 d5+f5:5 | r:16 | r:8 e5+g5:3 c5+e5:5 | r:16 | r:8 f5+bb5:3 d5+f5:5 | r:16 | d5+g5:3 d5+g5 e5+a5:2 f5+b5:8 |", 96)
    kalimba.arp(36, street, ripple, 67, 86, vel=68)
    bass.bass(36, street, walk, 31, 96)
    guitar.comp(36, street, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    strings.pad(36, street, 57, 76, 3, 52)
    drums.groove(36, 8, stroll + "\nclap : 70 : ----X-------X-X-")
    piano.comp(36, street, "--x---x---x---x-", 60, 77, 3, 64, gate=.4)
    steel.play(44, """
        g5:2 a5 c6:3 a5 g5:2 e5:4 | r:2 e6 c6 a5 f5:3 a5 c6:2 | d6:2 b5 g5:4 r:2 f5 b5 d6 | c6:6 g5:2 e5 g5 c6:4 |
        a5:1 c6 e6:2 r g5:1 c6 e6:2 a5 g5 e5 | f#5:3 a5 c6:2 e6:6 d6:2 | f6:3 e6 c6:2 a5 b5 d6 b5 | c6:3 g5 e5:2 c6:4 r |""", 104)
    band(44, verse, stroll)
    piano.comp(44, verse, "x--x--x---x-x---", 57, 76, 4, 66, gate=.5)
    guitar.comp(44, verse, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    strings.pad(44, verse, 60, 79, 3, 52)
    fill(51)

    # Bars 52-67: the harbor theme on flute over strings, then everyone on the motto.
    flute.play(52, HARBOR, 100, gate=1)
    strings.pad(52, chorus, 55, 77, 4, 60)
    choir.pad(52, chorus, 57, 76, 3, 48)
    piano.arp(52, chorus, "0-1-2-3-2-1-2-3-", 60, 79, vel=66, gate=1.8)
    guitar.arp(52, chorus, "0-1-2-3-1-2-3-2-", 55, 74, vel=62, gate=2.4)
    band(52, chorus, stroll)
    fill(59)
    steel.play(60, CAST_OFF_ANSWERS, 104)
    piano.play(60, octaves(CAST_OFF_ANSWERS), 78)
    strings.pad(60, finale, 57, 77, 3, 54)
    guitar.comp(60, finale, "--xo--x---xo--x-", 57, 74, 3, 60, gate=.7, strum=8)
    flute.play(60, harmony(CAST_OFF_ANSWERS, verse, gap=4), 74)
    band(60, finale, dance, .96)

    # Bars 68-83: a curtain call. Every place on the island walks past the lamps with its own tune.
    band(68, pier, dance, bars=8)
    guitar.comp(68, pier, "--xo--x---xo--x-", 57, 74, 3, 62, gate=.7, strum=8, bars=16)
    strings.pad(68, pier, 57, 76, 3, 50, bars=16)
    piano.comp(68, pier, "x-------x-------", 57, 76, 4, 58, gate=.5, bars=12)
    # The anthem from the headland, the market, the strand, the ferry, the water, the last boat, then the sailor's own.
    call.play(68, "g5:4 c6:6~ d6:2 e6:4 | d6:6~ c6:2 g5:8~ |", 96, gate=1)
    trumpet.play(70, "r:4 e4:2 a4 b4 c5:4 b4:2 | g4:4 b4:2 d5:6~ r:4 |", 68)
    voices.play(72, "r:2 e4+g4 g4+c5:3 a4+d5:1 c5+e5:4 a4+d5:2 g4+c5 | e4+a4:4 r:2 e4+g4 g4+c5:3 a4+d5:1 c5+e5:2 e5+g5 |", 96)
    vibes.play(74, "e5:3 e5:1 r:2 e5 d5:1 c5 d5:2 a4:4 | r:4 a4:2 d5 r g5 e5:4 |", 118)
    ocarina.play(76, "r:2 e5 e5:3 g5 e5:2 c5:4 | r:2 d5 d5:3 e5 g5:6~ | r:2 e5 e5:3 g5 e5:2 c5:4 | r:2 d5 d5:3 f5 d5:6~ |", 94, gate=.98)
    steel.play(80, "g4:3 e5 d5:2 b4 c5:6 | r:16 | a4:3 f5 e5:2 c5 d5:6 | r:16 |", 94)
    piano.play(80, "r:16 | g5:3 e6 d6:2 b5 c6:6 | r:16 | a5:3 f6 e6:2 c6 d6:6 |", 84)
    # They wave once more, all together and from further off.
    call.play(80, "g5:4 c6:4~ d6:4 e6:4 | d6:6~ c6:2 g5:8~ |", 72, gate=1)
    voices.play(82, "r:2 f4+a4 a4+c5:3 a4+d5:1 c5+e5:4 a4+d5:2 a4+c5 | f4+a4:4 r:2 f4+a4 a4+c5:3 a4+d5:1 g4+c5:4 |", 72)
    band(76, pier, soft, bars=8)
    for bar in (11, 27, 43, 67):
        fill(bar, short=True)
    s.spotlight(36, 44, marimba, steel)
    s.spotlight(44, 52, steel)
    s.spotlight(60, 68, steel, piano)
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
