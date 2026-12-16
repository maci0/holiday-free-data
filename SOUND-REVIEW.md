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

The [film mixer](scripts/film_sound.py) scores 26 three-second scenes. Both film banks use 22,050 Hz mono MS ADPCM. The browser plays Opus. The mix varies with the scene, from the departing ferry’s horn to the diver’s bubbles and tennis rally. The two `ABKING` clips retain their silence and the introductions keep their existing scores.

The checker compares the two banks and verifies levels, fades, duration and agreement between the native and browser mixes. Wine MCI played the German high-resolution diving clip and the English low-resolution camping ending through to completion with captured audio. Other scenes still need in-game playback checks.

## News and auction voices

Each language has three fictional presenters. The [scripts and 24 kHz mono FLAC masters](speech/) cover 271 German paths and 280 English paths. Nine English CD aliases and four `PYARAMID.WAV` slots play the same takes as their canonical filenames.

Opening reports name all 18 facilities. Fourteen reports needed retakes in both languages across three presenters after comparing the pictures, scripts and captions. The four airport reports kept their recordings. Auction calls distinguish upcoming sales, open bidding and results. The transcript review also prompted retakes for the Stonehenge and piranha bulletins and the German closing call.

The presenter references came from voice descriptions using [Qwen3-TTS VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3). The dialogue masters use those references with [Qwen3-TTS Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/fd4b254389122332181a7c3db7f27e918eec64e3). Both checkpoints carry Apache-2.0 licenses. The pack dedicates the dialogue text and recordings under [CC0](LICENSE).

The export compresses peaks before loudness matching and moves excess lead-in to the tail. Both Win16 editions opened and played a test bulletin through the news monitor under Wine. Run `python3 scripts/check.py` to verify classic formats, onset within 200 ms, presenter mappings and alias parity.
