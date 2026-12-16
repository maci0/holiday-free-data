# Holiday Island remaster roadmap

The [catalog](catalog.json) covers 1,190 replacement files. All remain drafts. The [side-by-side review](COMPARISON.md) covers 1,644 edition-specific paths, including the limits of the available references.

## What to tackle next

1. **Playback** — Check 2× TV video sizing and finance window stacking on Windows. Replay the remaining reports and endings through their own event triggers.
2. **Win32** — Repeat the ferry pier accounting test with a build that includes the class table fix. Check Word Travels, Still Lagoon and a 4K press report.
3. **Sound and scenery** — Listen through a complete playlist on a second MIDI device. Check steep bridge approaches, traffic and landmark occlusion beyond the [staged resort](screenshots/hd-resort-4k-en.webp).

## Which changes need code?

- **Assets only** — Replace images, recordings or data within the existing dimensions, mask format, animation slots and playback cues.
- **Offline code** — Edit the pack’s Blender scripts, movie exporter, downsampling or palette conversion when the current tools cannot produce the desired assets. The game still reads the same files.
- **Runtime code** — Change how the game or a playback library uses the files. Each item in the last column can be scheduled independently of the asset work.

| Area | Priority | Assets only | Game or playback code required |
| --- | --- | --- | --- |
| Cinematics | High | The [29 films](https://maci0.github.io/holiday-free-data/browser/?films) have individual timing, camera cuts and synchronized action. The English reef opening is [shorter than its reference](COMPARISON.md#film-timing). | Fit video to the 2× TV viewport. New event triggers and interactive sequences also need code. |
| HD graphics | Polish | [12 double-size sheets](hd2/GRAFIK/) cover the map. Review edge masks, lighting and animation in crowded resorts. | HD supports 1× and 2× map rendering independent of interface scale. Changing zoom during play or adding fractional scales requires renderer and input changes. |
| UI and menus | Polish | The [toolbar](art/menu-symbols.webp), [settings](screenshots/options-de.png), [construction panels](screenshots/construction-en.png), [auction](screenshots/hd-auction-4k-en.webp), [TV](screenshots/hd-news-4k-de.webp) and [financial charts](screenshots/cash-en.png) keep their original geometry. | Check finance window stacking. New controls, moving hardcoded click areas and dynamic dialog layout need code. |
| Terrain | Polish | [Coasts, slopes, road shoulders and river mouths](screenshots/hd-estuary-en.png) now use the expanded [215-frame gallery](https://maci0.github.io/holiday-free-data/browser/?asset=GFXGROUN.BMP). Check long stretches of repeated water and hills on more maps at [4K](screenshots/hd-bay-4k-en.png). | Vary open water by map position, blend tiles at runtime, cast moving shadows or change how overlapping pixels are drawn. |
| Voices | Polish | [All 551 speech paths](SOUND-REVIEW.md#news-and-auction-voices) have recordings. The latest 36 revised cues per language include all construction announcements. Listen for delivery, pronunciation and balance against music. | Add dialogue branches, new playback cues or speaker selection rules. |
| Illustrations | Polish | All 25 incident panels have distinct paintings. Seven of 15 endings have new scenes. Check the other eight during play and review the auctioneer’s new expressions alongside speech. | Add portrait states or event screens the game cannot currently select. |
| Sound effects | Polish | [Reviewed all 39 effects and both WAV banks](SOUND-REVIEW.md). Check long sessions for fatigue when the same cue repeats. | Change WaveMix channel limits or select random takes for a single cue. |
| Music | Polish | The [ten expanded arrangements](SOUND-REVIEW.md#music) have new themes, instrumentation and dynamics. Check repeats and transitions on different MIDI devices. | Play recorded orchestral tracks directly in place of MIDI or adapt arrangements to game events. |
| Buildings and visitors | Polish | All 127 entries keep the reference footprints. Check the [nine landmarks](screenshots/hd-landmarks-2x-de.png), [seven leisure venues](screenshots/hd-leisure-en.webp), [five recreation sites](screenshots/hd-recreation-de.webp) and six runway tiers in crowded saves. | Add new animation states, change placement rules or light models in real time. |
| Fonts | Polish | The [bitmap face](https://maci0.github.io/holiday-free-data/browser/?font) restores ÉÈÊËÀÁÇáâêîô in both editions. Check input and clipping in saved names. | HD draws [outline text](screenshots/hd-finance-en.png) at 1× and 2×. Independent text sizing beyond those scales needs control reflow and hit testing. |

The revised ground masks remove the yellow dots along grass joins in the native test scenes. The [river edge artifact](README.md#known-issue-with-river-tile-edges) involves a separate drawing sequence. HD offers `/fixes` and `/original` for comparison. The [bridge masks](COMPARISON.md#in-game-comparisons) now avoid the overlap with the adjoining road.

### In-game checks and open issues

The UI pass changed 138 game bitmaps. Both indexed editions displayed live bids, news, construction, settings and finance at 640 × 480. Win16 HD displayed the ledger and all four charts with [German 1× controls](screenshots/hd-cash-de.png) and [English 2× controls](screenshots/hd-cash-en.png).

| Test under Wine | Observed result |
| --- | --- |
| Legacy playback | All 62 final AVIs reached their last position through MCI without decode errors. All 60 soundtracks produced PCM. The two silent files stayed silent. |
| Classic Win16 | In both languages and banks, the openings played and `TUSCHEL` and `SURFWM` returned to the map. The opening pictures were visible in a Wine virtual desktop. A bare Xvfb run advanced over a black screen. See the [gameplay listening test](SOUND-REVIEW.md#gameplay-recordings) for a separate delay. |
| Endings | Advancing Wealth to 2017 played `ABPLEITE`, the summary and `ABENDE` before normal exit in both languages and banks. Both movies produced matching audio across all four runs after trimming endpoint silence. |
| Win16 HD at 4K | Both languages and UI scales showed moving paddles, gavel and presenter, live bid changes, aligned scrollbars and a three-line test caption containing Élodie Löwe. `PLEITE` closed after playback and the toolbar reopened the presenter. |
| TV viewport | At 1× the film filled the 332 × 256 opening. At 2× a 336 × 260 image occupied only the upper left of the 664 × 512 opening. Both film revisions behaved alike. |
| Win32 HD at 4K | Bay Resort showed the bank, [ledger](screenshots/win32-ledger-4k-en.webp) and all four charts in German at 1× and English at 2×. The German auction accepted bids. In the X11 tests, the harness raised the finance window above the map on both HD targets. |
| Map placement | Classic and 4K Win16 HD accepted a bakery beside the right scrollbar. The occupied pier tile rejected placement. The Eiffel Tower, Statue of Liberty and Brandenburg Gate matched the atlas in both languages. |

Win32 HD build `b6ed712d` hit a division by zero during accounting in Word Travels and Still Lagoon. In a Word Travels save, the ferry pier correctly used class 10, but the executable read past its class table and selected a category with a zero divisor. The [Win32 class table fix](https://github.com/maci0/holidaydecomp/commit/f44b399cc03f8d8de5fda3a48c9729b232ead324) passed three layout tests. A runtime retest still needs a newer executable or the Delphi 6 SDK. The earlier intermittent access violation remains unexplained.

## Verification before marking work complete

- **Pack** — Rebuild changed masters and run `python3 scripts/build.py`, `python3 scripts/check.py --decode-video` and `python3 scripts/test_install.py`. Compare the full-size and shipped versions in the [asset browser](https://maci0.github.io/holiday-free-data/).
- **Visuals** — Check both languages in indexed 640 × 480 and 24-bit Win16 and Win32 HD. Include a 4K viewport and both UI scales. Check tile joins, building placement, caption widths, button hit areas and currency alignment.
- **Playback** — Watch the installed movies through the return to gameplay. Listen to the exported dialogue, music and effects together in both languages. Record any issue with its catalog path and scene.
- **Game code** — Keep HD changes behind `{$IFDEF HD}`. The [source build](README.md#bilingual-hd-preview) must rebuild and byte-compare **both German and English retail executables** against their originals before HD or Win32 builds proceed.
