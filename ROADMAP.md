# Holiday Island remaster roadmap

The [catalog](catalog.json) covers 1,190 replacement files. All remain drafts. The [side-by-side review](COMPARISON.md) covers 1,644 edition-specific paths, including the limits of the available references.

## What to tackle next

1. **Playback** — Check TV sizing and finance window stacking on Windows. Trigger the remaining reports and endings through ordinary play.
2. **Win32** — Extend the two [accounting replays](#in-game-checks-and-open-issues) through several seasons and repeat on Windows. Check for the earlier intermittent access violation.
3. **Sound and scenery** — Listen to the new scores in the game on two MIDI devices. Check steep bridge approaches, traffic and landmark occlusion beyond the [staged resort](screenshots/hd-resort-4k-en.webp).
4. **Map artwork** — Redo the [weak map sprites](#map-artwork-to-redo), starting with the airfield grass. Review the interface panels, story and news paintings and record sleeves, which the last review did not reach.

### Map artwork to redo

A review of the double-size sheets on 25 December 2026 compared every building, vehicle, animal and palm with the new leisure venues. These need work, most visible first:

| Slots | Artwork | What is wrong |
| --- | --- | --- |
| 40–45, 48–51, 81–86 | Airfields | The grass is dull olive and stands out from the map. Only the regional airport, slots 46 and 47, matches. |
| 87 | Lookout deck | The model is a small fountain garden with no deck. |
| 53 | Terrace hotel | A plain yellow block with a flat roof beside far more detailed hotels. |
| 64, 65 | Resort pool and mini golf | Greyish lawns and little relief. The golf lanes are hard to read at 640 × 480. |
| 114, 115, 118, 119 | Beach arena and surf stands from behind | Bare blue panels fill most of the view. |

These moving frames no longer fit the building under them. The asset browser leaves them out of its running catalogue:

| Frames | Building | What is wrong |
| --- | --- | --- |
| 504–521, 524–532 | Paradise Hotel, Deco Grand Hotel, Queen's Resort | The signs read GRAND, BAY and KING. GRAND floats over the rooftop pool and BAY covers a palm. |
| 533–542 | Resort pool | The swimmers bring their own slab of pool, which lies across the deck between the two basins. |
| 461–477 | Water park | The rider goes down a tall slide and then a short one, each with its own pool. Neither is part of the model. |
| 563–582 | Beach court, soccer pitch | The volleyball players bring a second net at another angle. The soccer player stands on a dark disc of grass. |
| 603–662 | Island mini golf | Each putt brings its own lane, which lies across the lanes of the course. |

The disco, casino wheel and arcade shows lined up with their buildings in a private save under Wine. Still to watch in the game are the casino sign, all four shows in the 640 × 480 editions and the shows on a busy island, where they start as guests arrive.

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
| Voices | Polish | [All 551 speech paths](SOUND-REVIEW.md#news-and-auction-voices) have recordings. 359 come from the latest voice set, and 112 building announcements use the original names in the presenters’ earlier voices. Listen to the whole set for delivery, pronunciation and balance against music. Record those 112 lines again in the new voices. Record the second German presenter and the remaining German auction openings with more life. | Add dialogue branches, new playback cues or speaker selection rules. |
| Illustrations | Polish | All 25 incident panels have distinct paintings. Seven of 15 endings have new scenes. Check the other eight during play and review the auctioneer’s new expressions alongside speech. | Add portrait states or event screens the game cannot currently select. |
| Sound effects | Polish | [36 of the 39 effects are new](SOUND-REVIEW.md#effects). Listen to the whole set, replace the synthesized crane winch and check long sessions for fatigue when the same cue repeats. | Change WaveMix channel limits or select random takes for a single cue. |
| Music | Polish | The [ten scores](SOUND-REVIEW.md#music) are new. Listen to balance, repeats and transitions on different MIDI devices. | Play recorded orchestral tracks directly in place of MIDI or adapt arrangements to game events. |
| Buildings and visitors | Polish | All 127 entries keep the reference footprints across 159 variants. All nine landmarks match their [native dimensions](COMPARISON.md#building-dimensions). Check the [nine landmarks](screenshots/hd-landmarks-2x-de.png), [seven leisure venues](screenshots/hd-leisure-en.webp), [five recreation sites](screenshots/hd-recreation-de.webp) and six runway tiers in crowded saves. | Add new animation states, change placement rules or light models in real time. |
| Fonts | Polish | The [bitmap face](https://maci0.github.io/holiday-free-data/browser/?font) restores ÉÈÊËÀÁÇáâêîô in both editions. Check input and clipping in saved names. | HD draws [outline text](screenshots/hd-finance-en.png) at 1× and 2×. Independent text sizing beyond those scales needs control reflow and hit testing. |

The revised ground masks remove the yellow dots along grass joins in the native test scenes. The [river edge artifact](README.md#known-issue-with-river-tile-edges) involves a separate drawing sequence. HD offers `/fixes` and `/original` for comparison. The [bridge masks](COMPARISON.md#in-game-comparisons) now avoid the overlap with the adjoining road.

### In-game checks and open issues

The UI pass changed 138 game bitmaps. Both indexed editions displayed live bids, news, construction, settings and finance at 640 × 480. Win16 HD displayed the ledger and all four charts with [German 1× controls](screenshots/hd-cash-de.png) and [English 2× controls](screenshots/hd-cash-en.png).

| Test under Wine | Observed result |
| --- | --- |
| Legacy playback | All 62 AVIs reached their last position through MCI without decode errors. All 60 soundtracks produced PCM. The two silent files stayed silent. This run used the recorded soundtracks from `5ac1f2b3`. `ABLEUTE`, `ABOEKO`, `ABCAMPER` and `ABCHALLE` passed again in both banks after `340af93f` and `a7c80b74` revised them. The current soundtracks have not been played through MCI. |
| Classic Win16 | In both languages and banks, `SUNFLOW` reached Start and `TITEL` opened the game map. A Wine virtual desktop showed the pictures. Bare Xvfb previously advanced over a black screen. See the [gameplay listening test](SOUND-REVIEW.md#gameplay-recordings) for a separate delay. |
| News | On bare Xvfb, both source-built editions showed `TUSCHEL` in the TV window. In a Wine virtual desktop the film ran but the TV window stayed hidden, so use a plain display for news screenshots. Earlier playbacks of `TUSCHEL`, `SURFWM` and `PLEITE` returned to the map. Scheduled news in private saves tested the remaining nine reports in both languages. Four queued sabotage tests exercised `HAITAUCH` and `SPRENG`. The accelerated oil-spill event ran from its opening bulletin through `OEL` and back to the map. These tests preceded the full-length Blender films. In both languages and banks, rival bankruptcy played the revised `PLEITE` through its last frame. Closing the TV revealed the liquidation auction. |
| Endings | In both languages and banks, advancing Wealth to 2017 played the revised `ABPLEITE`, summary and `ABENDE` through exit. Earlier recordings matched across four runs after trimming endpoint silence. Staged saves also played `ABPRWUND` through exit. Both original executables played the revised silent `ABKING`, summary and `ABENDE` through exit in both banks after rival liquidation. The liquidation auction can cover `ABKING` until dismissed. German news and auction windows covered part of `ABENDE` after liquidation. After the Wealth victory the farewell played unobstructed in both German banks. In both banks the original English executable played the revised `ABBBONLY` and `ABHURRY` from staged saves through the final frame, summary, earlier `ABENDE` and normal exit. Staged saves also played the revised `ABRENTE` in both languages and `ABFRIES` in English through the summary, `ABENDE` and exit in both banks, using the original executables. Saves edited to meet the visitor and palm targets played the revised `ABLEUTE` and `ABOEKO` the same way in both languages and banks. A save with one campsite of 6,000 campers did the same for `ABCAMPER` and `ABCHALLE` in English. |
| Win16 HD at 4K | Both languages and UI scales showed moving paddles, gavel and presenter, live bid changes, aligned scrollbars and a three-line test caption containing Élodie Löwe. `PLEITE` closed after playback and the toolbar reopened the presenter. |
| TV viewport | At 1× the film filled the 332 × 256 opening. At 2× on both Win16 and Win32 HD, the 336 × 260 film occupied only the upper left of the 664 × 512 opening. Both UI scales open the same AVI. The player must set the destination rectangle for the selected scale. |
| Win32 HD at 4K | Bay Resort showed the bank, [ledger](screenshots/win32-ledger-4k-en.webp) and all four charts in German at 1× and English at 2×. The German auction accepted bids. A takeover report played and closed in English at 2×. The TV button reopened the presenter and caption. The X11 harness raised the finance window above the map on both HD targets. |
| Map placement | Classic and 4K Win16 HD accepted a bakery beside the right scrollbar. The occupied pier tile rejected placement. The Eiffel Tower, Statue of Liberty and Brandenburg Gate matched the atlas in both languages. |

Win32 HD build `b6ed712d` read past the class table for a class 10 ferry pier. The resulting category caused division by zero in Word Travels. Still Lagoon also failed during accounting. The [class table fix](https://github.com/maci0/holidaydecomp/commit/f44b399cc03f8d8de5fda3a48c9729b232ead324) passed three layout tests. With Delphi 6 and [source revision b1cc92e3](https://github.com/maci0/holidaydecomp/commit/b1cc92e358c08246771ef819df9a04a5c704721f), both retail builds matched their originals byte for byte. Win32 HD advanced Word Travels from December 1998 into February 1999 and Still Lagoon from January into February 1996. Neither error recurred in these runs. The earlier intermittent access violation remains unexplained.

## Film scenes waiting for their final render

The scenes behind all 43 game takes have been rebuilt with modelled people, animals, buildings, water and sky. Rendering paused on 26 December 2026 with 23 takes finished. The [motion masters](art/cinema/), AVIs and catalog still hold the earlier films, so `python3 scripts/build.py` does not show the new scenes yet.

- **Checked:** the figures in all 33 takes with people pass the [jump check](scripts/check_cinema_jumps.py), and five full-size frames of each of the 43 takes were reviewed for motion, noise, time and memory. The [film guide](FILMS.md#takes) lists the measurements.
- **Finished:** `abchalle`, `abende`, `abfries`, `abgeld`, `abhurry`, `abluxus`, `abprwund`, `abrente`, `afterglow`, `corona`, `eclipse`, `headland`, `horizon`, `lookout`, `miss`, `oel`, `piranhas`, `seabird`, `solar`, `solar_title`, `starlight`, `sunset` and `tuschel`. Contact sheets and brightness of each whole take were reviewed. The frames and new masters are kept outside Git.
- **Partly rendered:** `ableute` (323 of 400 frames), `abking` (237 of 350), `abpleite` (232 of 350) and `aboeko` (149 of 316).
- **Not started:** `abbbonly`, `abcamper`, `absurfer`, `approach`, `arrival_title`, `bank`, `beach`, `haitauch`, `pilot`, `pleite`, `ratten`, `saufbier`, `spreng`, `stink`, `surfwm` and `tennis`. With the four partial takes, 4,082 frames remain, about 278 hours on one four-core machine.
- **Rendering:** the solar takes use Open Shading Language and need the official Blender 5.3 build on the CPU. Finish a partial take from the scene code it was started with. Review each finished take from start to end: the faults in `piranhas` and `abrente` showed only there.
- **Tour shots that do not load:** `ferry`, `grass_strip`, `flyby` and `airstrip_title` stop on the materials `marine-thread` and `graphite`. Their existing films are unaffected.

After rendering:

1. Choose one compression setting for all new masters in [render_cinema.py](scripts/render_cinema.py). At CRF 15 the first 23 are about 1.5 times as large as the films they replace, too much for the size-limited site. On 60-frame samples CRF 21 saved 26 % and CRF 25 saved 40 %, at 42 dB PSNR or better.
2. Replace the masters and previews. Do not run [film_grade.py](scripts/film_grade.py) on them. The [soundtracks](SOUND-REVIEW.md#film-soundtracks) already fit the new takes. In the same commit remove the flat `title_card` from `movie()` in [build.py](scripts/build.py), since the title takes now carry their own lettering, and add `abluxus`, `oel` and `tuschel` to the 25 fps films in [film_timing.py](scripts/film_timing.py). The new takes of these three have 400, 450 and 450 frames.
3. Rebuild the pack and run `browser/make_shop.py films` for the film pictures of the asset browser.
4. Measure the site with `build_pages.py`, run the checks below, and play all films in the original game in both languages, including both openings to the end.
5. Update this section, the [film guide](FILMS.md), the README paragraph on the checked-in masters and the frame counts in COMPARISON.md. Publish and check the live site.

Sources and licences are listed in the `SOURCES.md` beside each folder in [art/film-assets](art/film-assets/).

## Verification before marking work complete

- **Pack** — Rebuild changed masters and run `python3 scripts/build.py`, `python3 scripts/check.py --decode-video` and `python3 scripts/test_install.py`. Compare the full-size and shipped versions in the [asset browser](https://maci0.github.io/holiday-free-data/).
- **Visuals** — Check both languages in indexed 640 × 480 and 24-bit Win16 and Win32 HD. Include a 4K viewport and both UI scales. Check tile joins, building placement, caption widths, button hit areas and currency alignment.
- **Playback** — Watch the installed movies through the return to gameplay. Listen to the exported dialogue, music and effects together in both languages. Record any issue with its catalog path and scene.
- **Game code** — Keep HD changes behind `{$IFDEF HD}`. The [source build](README.md#bilingual-plus-edition) must rebuild and byte-compare **both German and English retail executables** against their originals before HD or Win32 builds proceed.
