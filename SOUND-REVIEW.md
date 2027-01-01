# Sound effects listening review

The German and English packs share 39 effects. Each has a 48 kHz, 16-bit mono [master](art/) and two unsigned 8-bit mono exports in [SOUND](pack/SOUND/) and [SOUNDLO](pack/SOUNDLO/). The score tables with WAV filenames contain no audio.

Compare the master and game versions of the [auction gavel](https://maci0.github.io/holiday-free-data/browser/?asset=AUKHA8B.WAV), [jackhammer](https://maci0.github.io/holiday-free-data/browser/?asset=PRESSL.WAV), [disco](https://maci0.github.io/holiday-free-data/browser/?asset=DISCO.WAV) and [harbor horn](https://maci0.github.io/holiday-free-data/browser/?asset=NEBEL48B.WAV).

## Effects

36 effects were generated from written descriptions, then cut, layered and levelled. The gull and the duck are [field recordings](README.md#wildlife-recordings). The crane winch is still synthesized, because five generated versions lost to it.

| Cue | Sound |
| --- | --- |
| BUTTHI8B | A short, bright switch click for the high button. |
| BUTTMI8B | A rounder mechanical knock for the middle button. |
| BUTTLO8B | A bright contact leads a short, low wooden return for the low button. |
| CLICLA8B | Two brass contacts of a latch, 107 ms apart. |
| AUF8B | A soft lift of air and a bright bamboo tap as the window opens. |
| ZU8B | A low latch closes the window without a ring. |
| AUKHA8B | One sharp crack of a hardwood gavel with a short, dry ring. |
| NEWSKURZ | Three struck notes over a low chord. |
| PAYEDIT2 | Coins jingle at once, with a single till bell behind them. |
| KLONGA8B | A placed building lands with a deep slam and a gritty bounce. |
| STRASB8B | A tamper hits the road bed and small stones scatter. |
| HAMMER | Four natural blows on a nail in a beam. The last one rings. |
| SAEGE | Bright steel teeth rasp through wood in both directions. |
| KREISSE | A circular saw bites twice and slows under load each time. |
| PRESSL | A pneumatic breaker in three bursts with 150 ms gaps. |
| KRANKU | Ratchet clicks over a low motor, kept from the earlier set. |
| ABRIS18B | A heavy impact, then several waves of falling rubble. |
| CRASHKU1 | A heavy thump and cracking beams, then boards tumble after it. |
| EXPLOKU1 | A sharp blast with a short trail of debris. |
| EXPLOKU2 | A larger, distant blast with a long, low roll. |
| ELEKTRIZ | Separate sparks with silence between them, one large discharge and a last snap. |
| KLAERKU | A struggling pump pulls thick sludge through a pipe and ends on one large bubble. |
| DISCO | Two bars of round bass and muted guitar over a dance beat. |
| PUTT | A putter taps the ball. |
| HOLE-IN | The ball circles the cup and drops with a hollow knock. |
| CHIKLI8B | Two strikes of a bright chrome bell run into one ring. |
| BIKE38B | A lower bell with a small spring bounce. |
| BREMS8B | Tires slide, drop in pitch and judder to a stop. |
| HUPE | A brassy double toot with a clean release. |
| HUPE3 | Two layered air horns, deeper than the car horn. |
| NEBEL48B | A round, low ship's horn swells and fades across open water. |
| FLIEGST2 | A turbine whistle drops into a rolling roar as the plane passes. |
| HUBLOP8B | Heavy blade slaps, about 11 a second, over a turbine. |
| BRANDUNG | A breaker splashes into shallow water, bubbles and drags back over the sand. |
| DUCK8B | A short quack from a field recording, exported 4 dB below its master. |
| ELEFANT | A squeal rises and breaks into a rough trumpet. |
| LOEWE8B | A throaty roar drops into a rolling growl. |
| MOEW2 | Gull calls with pauses from a field recording, exported 2 dB below their master. |
| WAAL | A wet breath from the blowhole, then a distant, sliding whale call. |

### Comparison with the earlier effects

An audio model heard each effect next to the one it replaces, at 22,050 Hz mono and without knowing which was new. Every pair was played in both orders, because the model favors whatever it hears first. Of the 36 new effects, 31 won every vote, the pump, the middle button and the hammer won three of four, and the high and low button tied. Effects that lost were generated again and compared again.

No person has listened to the whole set yet.

## Level checks

Each effect was matched to the loudest 100 ms of the one it replaced. Explosions, collapses, horns and vehicles were aimed up to 6 dB higher, and buttons stayed where they were. The 8-bit conversion uses floating-point resampling and half-strength triangular dither. HAMMER starts with 45 ms of unsigned silence (128).

An offline stress test summed four distinct effects with independent start offsets of 0 to 400 ms, using [WaveMix](runtime/WAVEMIX.DPR) sample arithmetic and 500 combinations per scene and bank. A mix counts once if any sum falls outside −128 to 127.

| Scene | Clipped mixes at 22,050 Hz | At 11,025 Hz | Longest clip |
| --- | ---: | ---: | ---: |
| Traffic and construction | 1 | 0 | under 0.1 ms |
| Transport, wildlife and surf | 0 | 0 | none |
| Construction and venues | 0 | 0 | none |
| Interface and venues | 0 | 0 | none |
| Disasters | 75 | 44 | 1.0 ms |

The earlier effects clipped in 7 and 1 of the disaster mixes and in none of the others. The new blasts are louder and longer. A clip of 1 ms is hard to hear inside an explosion.

### WaveMix playback

In the German Win16 build under Wine 8, the recorded output of the three button clicks matched the current files sample for sample. The soundtracks of the German opening, the title film and the ending `ABPLEITE` matched too.

The following test used the earlier effects, which have the same format. Under Wine, the installed Win32 WaveMix DLL played all 78 files into an isolated audio sink. Every expected sample was present in order. Five first-pass captures (CHIKLI8B, ELEFANT, ELEKTRIZ, FLIEGST2 and HUBLOP8B) had 10 ms of extra silence between buffers. All five played continuously on retest. Native Windows and extended sessions remain unchecked.

Run `python3 scripts/check.py --decode-video` to verify cue coverage, distinct PCM, format, duration, level bounds, endpoints and the hammer’s silent lead-in. Each trigger still plays the same take. The variations are within the sound files. Random take selection would require game code.

## Film soundtracks

The 28 films with sound have 29 soundtracks, because the opening differs by language. Each has its own ambience and events: 392 placed sounds, from footsteps, latches and coins to propellers, surf and applause. They were generated from written descriptions of the shots and cut to the picture. The [cue sheets](art/film-audio/cues.json) hold every time, level and stereo position, and the [film mixer](scripts/film_sound.py) lays them out. The [tennis rally](https://maci0.github.io/holiday-free-data/browser/?asset=TENNIS.AVI) takes its six racket hits and five bounces from the trajectory of the ball. Both `ABKING` clips remain silent.

The scores are unchanged: seven themes for 26 reports and endings and one each for the [openings](scripts/film_intro_score.py) and the title sequence, on [sampled instruments](art/film-audio/README.md#instruments). In reports and endings they play about 7 LU below the scene and drop further under foreground sounds. The finished mixes measure −25.5 to −17.9 LUFS and reach at most −4 dBFS. In every film the main event is at least 17 dB louder than the ambience.

Under Wine 8, all 31 high-quality films played through MCI to the last frame. The cues were set from the scene code, and eight films were checked against contact sheets of their pictures. The [new renders](ROADMAP.md#film-scenes-waiting-for-their-final-render) keep the staging and timing of the films in the pack, so the same cue sheets fit both.

The exporter folds the stereo mixes to mono for the game. Both banks use 22,050 Hz MS ADPCM. The browser plays stereo Opus. Standalone Blender shots are silent. The [checker](scripts/check.py) compares the banks and verifies levels, fades, duration and agreement between the native and browser mixes. See [film timing](COMPARISON.md#film-timing) for edition differences.

## Music

The [ten scores](scripts/soundtrack.py) total 43 minutes and 52 seconds. Each follows the key, tempo, groove and lead instruments of the score it replaces, with new melodies and a running time within 0.62 seconds of it. A five-note motto opens Cast Off. Flags Above the Harbor, Lamps Along the Pier and Empty Quay are built on it, with its first note an octave higher it closes the theme of Glasswater, and it appears once near the end of the other five. Hand drums and played basses hold their pattern and turn it in every fourth bar. The scores are meant to stay in the background while someone builds an island. A small band plays each one, a median of four to eight pitched instruments in any eight seconds against three to seven in the references. Solos leave rests between phrases, sixteenth-note runs are rare, no score uses slap bass, and each one slows down or thins out into its last chord.

| File | Title | Style | Where it goes |
| --- | --- | --- | --- |
| `HOLIDAY` | Cast Off | Steel drums and marimba calypso in C | The flute takes the harbor theme and the last return of the tune, two flutes answer the steel drums, and the surf closes it |
| `CUBAN` | Market Steps | Son montuno in C minor, terrace theme in C major | Flute, vibraphone and piano take turns, and the mambo keeps its trumpets low and soft |
| `UKANCHI` | On the Headland | Kalimba, balafon and pan flute in A mixolydian | A few voices hum the last theme twice over the same hand drums, and kora and pan flute join the second time |
| `SAMBA` | Saturday on the Strand | Swung samba with a full batucada | Piano and tenor sax solos, then voices and flute share the tune in D |
| `FLOATIN'` | Glasswater | Deep house in A minor and F | A falling sub bass opens the dive, a whale answers the ocarina there, and piano and music box share the deep theme |
| `DUB` | After the Last Boat | Dub reggae in D minor with played echoes | Twice the desk mutes the band and leaves bass, drums and echoes |
| `ANOTRIAN` | Morning Ferry | Jazz funk in G minor | The fretless bass sings over the vamp, then flute, electric piano and vibes take a turn each |
| `GEWONN` | Flags Above the Harbor | Brass call, then steel drums and kalimba in C | Piano and steel drums trade phrases, the flute brings the tune back, and the last chord rings for two bars |
| `PLEITE` | Empty Quay | Honky-tonk piano and muted trumpet in A minor | The vibraphone takes the tune over accordion, a low clarinet laments over cello, and a telephone goes unanswered |
| `ENDELOOP` | Lamps Along the Pier | Piano and steel drums in C | The title theme on steel drums and piano, then a curtain call of six other tunes from the set over the closing vamp and one held chord |

The files are format 1 MIDI with ticks exactly one millisecond long and one tempo each. Slowdowns are written into the event times. Wine’s sequencer cuts every step between events to whole milliseconds, and at 384 ticks per quarter note, the resolution of the scores they replace, it plays busy passages up to 8% too fast. The last event falls on the final millisecond, because the game starts the credits music when the player’s position equals the length. Every instrument and every drum has a named track. Each score has more named tracks and channels than its reference. Parts take turns on shared channels, and each one sets its instrument again when it returns.

The [browser](https://maci0.github.io/holiday-free-data/browser/?asset=CUBAN.MID) pairs 32 kHz stereo FLAC recordings with full-length 128 kbps Opus previews. FluidSynth plays them with FluidR3 GM, which Frank Wen released under the MIT license. Playback in the game depends on the installed MIDI device.

The [checker](scripts/check.py) compares each file with its score, walks every track for unreleased or repeated notes, and requires the recording to come from the same file. The balance was set by measuring each part through FluidR3, GeneralUser GS and an SC-55 soundfont. A comparison of every line with the ten references found no shared run longer than five intervals with the same rhythm, and those were scale steps and broken chords. The German, English and HD Win16 builds and the Win32 build play all ten under Wine 8. The start screen, the options screen and both endings opened their scores, the credits followed the win and the bankruptcy and started again at their end, and the playlist moved on by itself after Cast Off. In Wine 11 the player stops exactly at the length of every file. Windows itself was not tested. An earlier, busier version was heard and found too hectic, with too much slap bass. These arrangements replace it and have not been heard by a person yet.

### Jukebox

The [jukebox](https://maci0.github.io/holiday-free-data/browser/#jukebox) plays each score with 17 soundfonts, from FM chips and 8-bit waves to large sample sets, and changes the soundfont during a score without a gap or a jump. The [recorder](scripts/jukebox.py) plays the same MIDI file through every soundfont, levels each soundfont as one album, and then gives a score the same loudness in all of them. The 170 recordings are Ogg Opus at about 100 kbps and take 568 MB. They stream from the [`jukebox` branch](https://github.com/maci0/holiday-free-data/tree/jukebox), which credits the instruments, so a local copy of the site needs a connection to play them. No soundfont is distributed.

A recording is cut into parts of five seconds that overlap. The [player](browser/deck.js) schedules them 20 seconds ahead, keeps the old sound until the new one has arrived, and fades between the two at the same sample. In Chromium and Firefox, the output captured while a score changed between three soundfonts matched the chosen recording at one fixed offset, with no gap, also when every download took 1.5 seconds. Safari was not tested. The checker requires recordings of the current scores.

### Sleeves

[![The ten sleeves joined into one panorama of the island](art/sleeves.webp)](art/sleeves.webp)

Each score has a sleeve, [drawn by a script](scripts/score_art.py) at 1200 × 1200. In the order above they share one horizon and one coastline, and the last joins the first. Each hides the motto as five objects, spaced by its rhythm and raised by its pitches: gulls, oranges, columns, parasols, bubbles, stars, buoys, masts, posts and lamps. The game does not show them.

[Cast Off](art/sleeve-holiday.webp) · [Market Steps](art/sleeve-cuban.webp) · [On the Headland](art/sleeve-ukanchi.webp) · [Saturday on the Strand](art/sleeve-samba.webp) · [Glasswater](art/sleeve-floatin'.webp) · [After the Last Boat](art/sleeve-dub.webp) · [Morning Ferry](art/sleeve-anotrian.webp) · [Flags Above the Harbor](art/sleeve-gewonn.webp) · [Empty Quay](art/sleeve-pleite.webp) · [Lamps Along the Pier](art/sleeve-endeloop.webp)

### Gameplay recordings

These recordings predate the current scores, effects and voices. Both source-built Win16 editions ran Wealth in Wine 8 with default audio levels, separate FluidSynth instances and GeneralUser GS. Each 48 kHz stereo recording includes about 9 min 10 s of play. The German mix peaked at −2.74 dBFS and the English mix at −3.99 dBFS. Neither reached full scale.

Both games advanced from Holiday to Dub to Floatin’. Construction sounds, the news chime, all three auction calls and the sponsor result matched their source waveforms. In excerpts from both languages, the surf championship announcement stayed clear above Dub. The fitted voice level was about 19 dB above the simultaneous music. The recordings cover a single MIDI device setup and part of the playlist.

In the German run, the panel for the previous three-second surf film stayed open for about 104 seconds. Closing it let the second playlist change proceed. The same file closed normally in a scheduled replay. Repeating that test with the eight-second replacement returned to the map in both languages and film banks. The original delay remains unexplained.

## News and auction voices

Each language has three fictional presenters. The [scripts and 24 kHz mono FLAC masters](speech/) cover 271 German paths and 280 English paths. Nine English CD aliases and four `PYARAMID.WAV` slots play the same takes as their canonical filenames.

Both casts have the same three parts: an older man, a bright younger woman and a lively reporter. The English presenters are British, like the spelling of the scripts. News bulletins rotate through all three voices, and the three calls of an auction always come from the first.

All 18 construction reports now tell the player when a building becomes available to build, including four airport upgrades. Another 18 cues per language clarify tourism, sabotage, disaster outcomes and auctions. The Maya Pyramid has separate announcements before, during and after bidding. The sale caption includes the winner’s name.

Of the 551 recordings, 450 are new. All but two were generated from written descriptions, with a separate direction for each line, from relief after a storm to disgust at rats. Every line had at least two takes. Takes with wrong words were dropped, and the rest were chosen by performance and by how well the voice matched the presenter. Pauses inside sentences were shortened to about 0.1 seconds. Two English words were repaired by hand: the k in “earthquake” and the d in “custody”.

A parallel revision re-recorded 112 masters with the presenters’ earlier voices so that the announcements use the original building names, such as “Easter Island statues” for “Moai”. It replaces 91 takes of the newer set, so those announcements differ in voice from the other lines. Whisper transcripts matched their scripts, and loudness follows the masters they replaced.

The other 101 paths keep their earlier recordings: all but two lines of the second German presenter, whose earlier takes won the blind vote against the new ones, eleven German auction and road bulletins and an English one. Her two new lines correct the pronunciation of “Königshotel” and “Inselzoo” and use her earlier voice. The presenter references for this group came from voice descriptions using [Qwen3-TTS VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3), and [Qwen3-TTS Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/fd4b254389122332181a7c3db7f27e918eec64e3) spoke the lines. Both checkpoints carry Apache-2.0 licenses. The pack dedicates the dialogue text and all recordings under [CC0](LICENSE).

Blind votes in both orders compared the finished game files of the other five presenters with the files they replaced, ten lines at a time. The new recordings won all 60. An automated listener then scored each of the 538 distinct lines for wording, pronunciation, voice and delivery, with a mean of 7.6 out of 10. A full listening pass by a person remains open in both languages.

The export compresses peaks before loudness matching and moves excess lead-in to the tail. Under Wine 8, both Win16 editions ran an auction from the announcement to the sale. The recorded bulletins and all three calls matched their files. Run `python3 scripts/check.py` to verify classic formats, onset within 200 ms, presenter mappings and alias parity.
