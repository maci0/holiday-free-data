# Holiday Island remaster roadmap

The [catalog](catalog.json) covers 1,190 replacement files. All remain drafts. The [side-by-side review](COMPARISON.md) covers 1,644 edition-specific paths, including the limits of the available references.

## What to tackle next

1. **Playback** — Check TV sizing and finance window stacking on Windows. Trigger the remaining reports and endings through ordinary play.
2. **Win32** — Extend the two [accounting replays](#in-game-checks-and-open-issues) through several seasons and repeat on Windows. Check for the earlier intermittent access violation.
3. **Sound and scenery** — Listen through a complete playlist on a second MIDI device. Check steep bridge approaches, traffic and landmark occlusion beyond the [staged resort](screenshots/hd-resort-4k-en.webp).

## Which changes need code?

- **Assets only** — Replace images, recordings or data within the existing dimensions, mask format, animation slots and playback cues.
- **Offline code** — Edit the pack’s Blender scripts, movie exporter, downsampling or palette conversion when the current tools cannot produce the desired assets. The game still reads the same files.
- **Runtime code** — Change how the game or a playback library uses the files. Each item in the last column can be scheduled independently of the asset work.

| Area | Priority | Assets only | Game or playback code required |
| --- | --- | --- | --- |
| Cinematics | Polish | [43 Blender shots](art/cinema/) cover both openings, 12 reports and 15 endings. The [English opening](COMPARISON.md#film-timing) matches its 34.60-second reference. Improve facial expression, hand contact and secondary motion in close-ups. | Fit video to the 2× TV viewport. New event triggers and interactive sequences also need code. |
| HD graphics | Polish | [12 double-size sheets](hd2/GRAFIK/) cover the map. Review edge masks, lighting and animation in crowded resorts. | HD supports 1× and 2× map rendering independent of interface scale. Changing zoom during play or adding fractional scales requires renderer and input changes. |
| UI and menus | Polish | The [toolbar](art/menu-symbols.webp), [settings](screenshots/options-de.png), [construction panels](screenshots/construction-en.png), [auction](screenshots/hd-auction-4k-en.webp), [TV](screenshots/hd-news-4k-de.webp) and [financial charts](screenshots/cash-en.png) keep their original geometry. | Check finance window stacking. New controls, moving hardcoded click areas and dynamic dialog layout need code. |
| Terrain | Polish | [Coasts, slopes, road shoulders and river mouths](screenshots/hd-estuary-en.png) now use the expanded [215-frame gallery](https://maci0.github.io/holiday-free-data/browser/?asset=GFXGROUN.BMP). Check long stretches of repeated water and hills on more maps at [4K](screenshots/hd-bay-4k-en.png). | Vary open water by map position, blend tiles at runtime, cast moving shadows or change how overlapping pixels are drawn. |
| Voices | Polish | [All 551 speech paths](SOUND-REVIEW.md#news-and-auction-voices) have recordings. The latest 36 revised cues per language include all construction announcements. Listen for delivery, pronunciation and balance against music. | Add dialogue branches, new playback cues or speaker selection rules. |
| Illustrations | Polish | All 25 incident panels have distinct paintings. Seven of 15 endings have new scenes. Check the other eight during play and review the auctioneer’s new expressions alongside speech. | Add portrait states or event screens the game cannot currently select. |
| Sound effects | Polish | [Reviewed all 39 effects and both WAV banks](SOUND-REVIEW.md). Check long sessions for fatigue when the same cue repeats. | Change WaveMix channel limits or select random takes for a single cue. |
| Music | Polish | The [ten expanded arrangements](SOUND-REVIEW.md#music) have new themes, instrumentation and dynamics. Check repeats and transitions on different MIDI devices. | Play recorded orchestral tracks directly in place of MIDI or adapt arrangements to game events. |
| Buildings and visitors | Polish | All 127 entries keep the reference footprints across 159 variants. All nine landmarks match their [native dimensions](COMPARISON.md#building-dimensions). Check the [nine landmarks](screenshots/hd-landmarks-2x-de.png), [seven leisure venues](screenshots/hd-leisure-en.webp), [five recreation sites](screenshots/hd-recreation-de.webp) and six runway tiers in crowded saves. | Add new animation states, change placement rules or light models in real time. |
| Fonts | Polish | The [bitmap face](https://maci0.github.io/holiday-free-data/browser/?font) restores ÉÈÊËÀÁÇáâêîô in both editions. Check input and clipping in saved names. | HD draws [outline text](screenshots/hd-finance-en.png) at 1× and 2×. Independent text sizing beyond those scales needs control reflow and hit testing. |

The revised ground masks remove the yellow dots along grass joins in the native test scenes. The [river edge artifact](README.md#known-issue-with-river-tile-edges) involves a separate drawing sequence. HD offers `/fixes` and `/original` for comparison. The [bridge masks](COMPARISON.md#in-game-comparisons) now avoid the overlap with the adjoining road.

### In-game checks and open issues

The UI pass changed 138 game bitmaps. Both indexed editions displayed live bids, news, construction, settings and finance at 640 × 480. Win16 HD displayed the ledger and all four charts with [German 1× controls](screenshots/hd-cash-de.png) and [English 2× controls](screenshots/hd-cash-en.png).

| Test under Wine | Observed result |
| --- | --- |
| Legacy playback | All 62 AVIs reached their last position through MCI without decode errors. All 60 soundtracks produced PCM. The two silent files stayed silent. This run used the recorded soundtracks from `5ac1f2b3`. `ABLEUTE`, `ABOEKO`, `ABCAMPER` and `ABCHALLE` passed again in both banks after `340af93f` and `a7c80b74` revised them. |
| Classic Win16 | In both languages and banks, `SUNFLOW` reached Start and `TITEL` opened the game map. A Wine virtual desktop showed the pictures. Bare Xvfb previously advanced over a black screen. See the [gameplay listening test](SOUND-REVIEW.md#gameplay-recordings) for a separate delay. |
| News | On bare Xvfb, both source-built editions showed `TUSCHEL` in the TV window. In a Wine virtual desktop the film ran but the TV window stayed hidden, so use a plain display for news screenshots. Earlier playbacks of `TUSCHEL`, `SURFWM` and `PLEITE` returned to the map. Scheduled news in private saves tested the remaining nine reports in both languages. Four queued sabotage tests exercised `HAITAUCH` and `SPRENG`. The accelerated oil-spill event ran from its opening bulletin through `OEL` and back to the map. These tests preceded the full-length Blender films. In both languages and banks, rival bankruptcy played the revised `PLEITE` through its last frame. Closing the TV revealed the liquidation auction. |
| Endings | In both languages and banks, advancing Wealth to 2017 played the revised `ABPLEITE`, summary and `ABENDE` through exit. Earlier recordings matched across four runs after trimming endpoint silence. Staged saves also played `ABPRWUND` through exit. Both original executables played the revised silent `ABKING`, summary and `ABENDE` through exit in both banks after rival liquidation. The liquidation auction can cover `ABKING` until dismissed. German news and auction windows covered part of `ABENDE` after liquidation. After the Wealth victory the farewell played unobstructed in both German banks. In both banks the original English executable played the revised `ABBBONLY` and `ABHURRY` from staged saves through the final frame, summary, earlier `ABENDE` and normal exit. Staged saves also played the revised `ABRENTE` in both languages and `ABFRIES` in English through the summary, `ABENDE` and exit in both banks, using the original executables. Saves edited to meet the visitor and palm targets played the revised `ABLEUTE` and `ABOEKO` the same way in both languages and banks. A save with one campsite of 6,000 campers did the same for `ABCAMPER` and `ABCHALLE` in English. |
| Win16 HD at 4K | Both languages and UI scales showed moving paddles, gavel and presenter, live bid changes, aligned scrollbars and a three-line test caption containing Élodie Löwe. `PLEITE` closed after playback and the toolbar reopened the presenter. |
| TV viewport | At 1× the film filled the 332 × 256 opening. At 2× on both Win16 and Win32 HD, the 336 × 260 film occupied only the upper left of the 664 × 512 opening. Both UI scales open the same AVI. The player must set the destination rectangle for the selected scale. |
| Win32 HD at 4K | Bay Resort showed the bank, [ledger](screenshots/win32-ledger-4k-en.webp) and all four charts in German at 1× and English at 2×. The German auction accepted bids. A takeover report played and closed in English at 2×. The TV button reopened the presenter and caption. The X11 harness raised the finance window above the map on both HD targets. |
| Map placement | Classic and 4K Win16 HD accepted a bakery beside the right scrollbar. The occupied pier tile rejected placement. The Eiffel Tower, Statue of Liberty and Brandenburg Gate matched the atlas in both languages. |

Win32 HD build `b6ed712d` read past the class table for a class 10 ferry pier. The resulting category caused division by zero in Word Travels. Still Lagoon also failed during accounting. The [class table fix](https://github.com/maci0/holidaydecomp/commit/f44b399cc03f8d8de5fda3a48c9729b232ead324) passed three layout tests. With Delphi 6 and [source revision b1cc92e3](https://github.com/maci0/holidaydecomp/commit/b1cc92e358c08246771ef819df9a04a5c704721f), both retail builds matched their originals byte for byte. Win32 HD advanced Word Travels from December 1998 into February 1999 and Still Lagoon from January into February 1996. Neither error recurred in these runs. The earlier intermittent access violation remains unexplained.

## Film scenes waiting for their final render

The scenes behind all 43 game takes have been rebuilt in this branch with modelled people, animals, buildings, water and sky. The [motion masters](art/cinema/), AVIs and catalog still hold the earlier films, so `python3 scripts/build.py` does not show the new scenes yet, and the frame counts for `TUSCHEL`, `ABLUXUS` and `OEL` in [Film timing](COMPARISON.md#film-timing) describe the next render.

- **Checked:** all 43 takes load from the combined sources. Test frames at 432 or 576 pixels wide were reviewed for each take. The [film guide](FILMS.md) records their render times, memory and open points.
- **Before rendering:** check motion between neighbouring frames, noise, time and memory at 1152 pixels. Expect `HAITAUCH` to be the slowest. `ABCAMPER` and the headland need the most memory margin.
- **Rendering:** the solar takes use Open Shading Language and need the official Blender 5.3 build on the CPU. All takes together come to about 10,000 frames.
- **Tour shots that do not load:** `ferry`, `grass_strip`, `flyby` and `airstrip_title` stop on the materials `marine-thread` and `graphite`. The published main branch has the same fault. Their existing films are unaffected.
- **After rendering:** remove the flat `title_card` from `movie()` in [build.py](scripts/build.py), since the title takes now carry their own lettering. Do not run [film_grade.py](scripts/film_grade.py) on the new masters. Rebuild the pack, make room in the size-limited site, and play the films in the original game.
- **Licences:** sources are listed in the `SOURCES.md` beside each folder in [art/film-assets](art/film-assets/). Confirm the Earthdata CC0 statement for the satellite picture by hand.

## Verification before marking work complete

- **Pack** — Rebuild changed masters and run `python3 scripts/build.py`, `python3 scripts/check.py --decode-video` and `python3 scripts/test_install.py`. Compare the full-size and shipped versions in the [asset browser](https://maci0.github.io/holiday-free-data/).
- **Visuals** — Check both languages in indexed 640 × 480 and 24-bit Win16 and Win32 HD. Include a 4K viewport and both UI scales. Check tile joins, building placement, caption widths, button hit areas and currency alignment.
- **Playback** — Watch the installed movies through the return to gameplay. Listen to the exported dialogue, music and effects together in both languages. Record any issue with its catalog path and scene.
- **Game code** — Keep HD changes behind `{$IFDEF HD}`. The [source build](README.md#bilingual-hd-preview) must rebuild and byte-compare **both German and English retail executables** against their originals before HD or Win32 builds proceed.
