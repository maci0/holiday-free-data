# Sound effects listening review

The German and English packs share 39 effects. Each has a 48 kHz, 16-bit mono [master](art/) and two unsigned 8-bit mono exports in [SOUND](pack/SOUND/) and [SOUNDLO](pack/SOUNDLO/). The score tables with WAV filenames contain no audio.

Compare the master and game versions of the [auction gavel](https://maci0.github.io/holiday-free-data/browser/?asset=AUKHA8B.WAV), [jackhammer](https://maci0.github.io/holiday-free-data/browser/?asset=PRESSL.WAV), [disco](https://maci0.github.io/holiday-free-data/browser/?asset=DISCO.WAV) and [harbor horn](https://maci0.github.io/holiday-free-data/browser/?asset=NEBEL48B.WAV).

## Listening notes

The review covered each master and both game exports. The 34 synthesized effects use new renders. The five [wildlife recordings](README.md#wildlife-recordings) keep their original FLACs and use quieter game exports.

| Cue | Finding and change |
| --- | --- |
| BUTTHI8B | The high beep cut through speech. A light spring click keeps it distinct. |
| BUTTMI8B | The middle button now has a lower body resonance and a softer release. |
| BUTTLO8B | A deeper, slower return gives the low button more weight. |
| CLICLA8B | Two pitched blips became a press and a heavier latch. |
| AUF8B | A short slide joins two rising clicks as the window opens. |
| ZU8B | A falling latch and a quiet rebound distinguish closing. |
| AUKHA8B | A pitched knock sounded like a button. A sharp block strike, rebound and room reflections mark the sale. |
| NEWSKURZ | The bright ident competed with the first words. A softer D major chime leaves more room for the presenter. |
| CHIKLI8B | Cyclists triggered a 125 ms interface chirp. A ratchet now leads into a light 650 ms bell. |
| BIKE38B | Two pure beeps became a lower double ring with uneven strikes. |
| BREMS8B | Tire friction and judder interrupt the sliding whistle. |
| FLIEGST2 | The overhead pass changes from intake whine to a lower exhaust rumble. |
| HUBLOP8B | Rotor pulses vary in speed over the engine and airflow. |
| HUPE | The car horn has staggered reeds and a quicker release. |
| HUPE3 | The lower road horn takes longer to build pressure and drops in pitch. |
| NEBEL48B | A slower swell, breath and fading reflections separate the foghorn from traffic. |
| STRASB8B | Laying a road now produces short rolling knocks and scattered gravel. |
| ABRIS18B | Irregular impacts break up the demolition rhythm as rubble settles. |
| CRASHKU1 | Short cracks lead into rattling material, distinct from the heavier collapse. |
| HAMMER | Four identical notes became strikes of varying force, spacing and resonance. |
| KRANKU | Ratchet clicks over a low motor replace the steady buzz. |
| KREISSE | The circular saw slows under load and the cut is audible over the motor. |
| PRESSL | Two bursts of hiss became three runs of piston strokes at different speeds. |
| SAEGE | Alternating pressure separates the push and pull strokes of the hand saw. |
| DISCO | The repeated beat now has syncopated bass, guitar chords, handclaps and offbeat hats. |
| ELEKTRIZ | Uneven crackles interrupt a low electrical hum. |
| EXPLOKU1 | A short crack and reflected burst give the smaller blast a fast decay. |
| EXPLOKU2 | The larger blast rolls out in several low surges. |
| PUTT | A short club contact leaves space for the cup sound. |
| HOLE-IN | The ball hits the rim, drops and rattles to a stop. |
| KLAERKU | A churning pump and rising bubbles replace the repeated whine. |
| KLONGA8B | Successful placement gives a damped thud and settling grit, distinct from a payment. |
| PAYEDIT2 | A scatter of high coins and a paper rustle replace the ringing chord. |
| BRANDUNG | Staggered breakers and receding wash keep surf behind the voices. |
| DUCK8B | Kept the short quack. Reduced its abrupt entrance by 4 dB. |
| ELEFANT | Kept the trumpet. Reduced the loudest wildlife peak by 5 dB. |
| LOEWE8B | Kept the low growl. Reduced its sustained level by 4 dB. |
| MOEW2 | Kept the space between gull calls. A 2 dB reduction keeps them audible above surf. |
| WAAL | Kept the whale call. Reduced the sustained high note by 4 dB. |

## Playback and level checks

The car, truck and harbor horns fell from about −14 dBFS RMS to −22, −22 and −24 dBFS respectively. The 8-bit conversion uses floating-point resampling and half-strength triangular dither. The quiet lead-in to HAMMER now stays at unsigned silence (128).

An offline stress test summed four distinct effects with independent start offsets of 0–400 ms, using [WaveMix](runtime/WAVEMIX.DPR) sample arithmetic. Each bank used the same 500 combinations per scene before and after the change. A mix counts once if any sum falls outside −128 to 127.

| Scene | Clipped mixes at 22,050 Hz before | At 11,025 Hz before | After, both rates combined |
| --- | ---: | ---: | ---: |
| Traffic and construction | 353 | 262 | 0 |
| Transport, wildlife and surf | 289 | 269 | 0 |
| Construction and venues | 136 | 60 | 0 |
| Interface and venue cues | 26 | 18 | 0 |

The baseline was [089995e](https://github.com/maci0/holiday-free-data/commit/089995e382a72f12621389b6879d7d98b42642f8). These simulated overlaps test headroom. Other combinations can still clip. Listening checks also paired German and English auction and news lines with effects at both rates.

### WaveMix playback

Under Wine, the installed Win32 WaveMix DLL played all 78 files into an isolated audio sink. Every expected sample was present in order. Five first-pass captures (CHIKLI8B, ELEFANT, ELEKTRIZ, FLIEGST2 and HUBLOP8B) had 10 ms of extra silence between buffers. All five played continuously on retest. Native Windows and extended sessions remain unchecked.

Run `python3 scripts/check.py --decode-video` to verify cue coverage, distinct PCM, format, duration, level bounds, endpoints and the hammer’s silent lead-in. Each trigger still plays the same take. The variations are within the sound files. Random take selection would require game code.

## Film soundtracks

The [film mixer](scripts/film_sound.py) scores 26 reports and endings with seven musical themes. It plays [sampled instruments and field recordings](art/film-audio/README.md), including footsteps, coins, camera shutters and splashes. The score drops under foreground sounds, and nearby sounds have short reflections. The [tennis rally](https://maci0.github.io/holiday-free-data/browser/?asset=TENNIS.AVI) uses the same trajectory for animation and sound. Six racket strikes and six clay bounces draw on different recorded hits. Both `ABKING` clips remain silent.

The [opening scores](scripts/film_intro_score.py) pair surf and gull calls with the 23-second German sunset. The 34.6-second English score filters the melody as the moon covers the sun. Recorded propeller passes give way to beach ambience in the 41-second title sequence.

The exporter mixes the stereo scores to mono. Both game banks use 22,050 Hz MS ADPCM. The browser plays Opus. Standalone Blender shots are silent. The [checker](scripts/check.py) compares the banks and verifies levels, fades, duration and agreement between the native and browser mixes. See [film timing](COMPARISON.md#film-timing) for edition differences.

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

These recordings predate the current scores. Both source-built Win16 editions ran Wealth in Wine 8 with default audio levels, separate FluidSynth instances and GeneralUser GS. Each 48 kHz stereo recording includes about 9 min 10 s of play. The German mix peaked at −2.74 dBFS and the English mix at −3.99 dBFS. Neither reached full scale.

Both games advanced from Holiday to Dub to Floatin’. Construction sounds, the news chime, all three auction calls and the sponsor result matched their source waveforms. In excerpts from both languages, the surf championship announcement stayed clear above Dub. The fitted voice level was about 19 dB above the simultaneous music. The recordings cover a single MIDI device setup and part of the playlist.

In the German run, the panel for the previous three-second surf film stayed open for about 104 seconds. Closing it let the second playlist change proceed. The same file closed normally in a scheduled replay. Repeating that test with the eight-second replacement returned to the map in both languages and film banks. The original delay remains unexplained.

## News and auction voices

Each language has three fictional presenters. The [scripts and 24 kHz mono FLAC masters](speech/) cover 271 German paths and 280 English paths. Nine English CD aliases and four `PYARAMID.WAV` slots play the same takes as their canonical filenames.

All 18 construction reports now tell the player when a building becomes available to build, including four airport upgrades. Another 18 cues per language clarify tourism, sabotage, disaster outcomes and auctions. The Maya Pyramid has separate announcements before, during and after bidding. The sale caption includes the winner’s name.

These 36 cues across two languages and three presenters produced 216 distinct takes. Including filename aliases, the update changed 220 FLAC files and 226 native WAVs. Listening checks sampled German and English construction and auction announcements. A full listening pass in both languages remains open.

The presenter references came from voice descriptions using [Qwen3-TTS VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3). The dialogue masters use those references with [Qwen3-TTS Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/fd4b254389122332181a7c3db7f27e918eec64e3). Both checkpoints carry Apache-2.0 licenses. The pack dedicates the dialogue text and recordings under [CC0](LICENSE).

The export compresses peaks before loudness matching and moves excess lead-in to the tail. Both Win16 editions opened and played a test bulletin through the news monitor under Wine. Run `python3 scripts/check.py` to verify classic formats, onset within 200 ms, presenter mappings and alias parity.
