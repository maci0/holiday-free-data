# Holiday Island remaster roadmap

The [catalog](catalog.json) covers 1,190 replacement files. All remain drafts. The [side-by-side review](COMPARISON.md) covers 1,644 edition-specific paths, including the limits of the available references.

## What to tackle next

1. **Cinematics and audio** — Check each movie through the return to play in both film sizes. Listen through music transitions and overlapping announcements during a long session in each language.
2. **UI** — Repeat the finance checks on Win32 HD once the Wine issue below is resolved. Check long captions, moving paddles and presenter frames at 4K.
3. **Map** — Test landmark occlusion, placement previews and bridge approaches in busy saves. Include the window edges at [1×](screenshots/hd-bay-4k-en.png) and [2×](screenshots/hd-map-2x-4k-en.png) in 4K.

## Which changes need code?

- **Assets only** — Replace images, recordings or data within the existing dimensions, mask format, animation slots and playback cues.
- **Offline code** — Edit the pack’s Blender scripts, movie exporter, downsampling or palette conversion when the current tools cannot produce the desired assets. The game still reads the same files.
- **Runtime code** — Change how the game or a playback library uses the files. Each item in the last column can be scheduled independently of the asset work.

| Area | Priority | Assets only | Game or playback code required |
| --- | --- | --- | --- |
| Cinematics | High | The 62 AVIs now use [animated scenes](scripts/film_action.py), [water and sports action](scripts/film_water_action.py) and [aircraft sequences](scripts/film_intro_action.py). Extend the short scenes with character acting, alternate shots and synchronized sound. | Interactive sequences, new event triggers or a different video playback backend. |
| HD graphics | Polish | [12 double-size sheets](hd2/GRAFIK/) cover the map. Review edge masks, lighting and animation in crowded resorts. | HD supports 1× and 2× map rendering independent of interface scale. Changing zoom during play or adding fractional scales requires renderer and input changes. |
| UI and menus | Polish | The [toolbar](art/menu-symbols.webp), [settings](screenshots/options-de.png), [construction panels](screenshots/construction-en.png), [auction](screenshots/auction-de.png), [TV](screenshots/news-en.png) and [financial charts](screenshots/cash-en.png) keep their original geometry. Check long captions with custom text. | New controls, moving hardcoded click areas or laying out dialogs dynamically. |
| Terrain | Polish | [Coasts, slopes, road shoulders and river mouths](screenshots/hd-estuary-en.png) now use the expanded [215-frame gallery](https://maci0.github.io/holiday-free-data/browser/?asset=GFXGROUN.BMP). Check long stretches of repeated water and hills on more maps at [4K](screenshots/hd-bay-4k-en.png). | Vary open water by map position, blend tiles at runtime, cast moving shadows or change how overlapping pixels are drawn. |
| Voices | Polish | [All 551 speech paths](SOUND-REVIEW.md#news-and-auction-voices) have recordings. The latest 36 revised cues per language include all construction announcements. Listen for delivery, pronunciation and balance against music. | Add dialogue branches, new playback cues or speaker selection rules. |
| Illustrations | Polish | All 25 incident panels have distinct paintings. Seven of 15 endings have new scenes. Check the other eight during play and review the auctioneer’s new expressions alongside speech. | Add portrait states or event screens the game cannot currently select. |
| Sound effects | Polish | [Reviewed all 39 effects and both WAV banks](SOUND-REVIEW.md). Check long sessions for fatigue when the same cue repeats. | Change WaveMix channel limits or select random takes for a single cue. |
| Music | Polish | The [ten expanded arrangements](SOUND-REVIEW.md#music) have new themes, instrumentation and dynamics. Check repeats and transitions on different MIDI devices. | Play recorded orchestral tracks directly in place of MIDI or adapt arrangements to game events. |
| Buildings and visitors | Polish | All 127 entries keep the reference footprints. Check the [nine landmarks](screenshots/hd-landmarks-2x-de.png), [seven leisure venues](screenshots/hd-leisure-en.webp), [five recreation sites](screenshots/hd-recreation-de.webp) and six runway tiers in crowded saves. | Add new animation states, change placement rules or light models in real time. |
| Fonts | Polish | Check the revised [bitmap face](https://maci0.github.io/holiday-free-data/browser/?font) in more dialogs, especially accented names and tight currency columns. | HD draws [outline text](screenshots/hd-finance-en.png) at 1× and 2×. Independent text sizing beyond those scales needs control reflow and hit testing. |

The revised ground masks remove the yellow dots along grass joins in the native test scenes. The [river edge artifact](README.md#known-issue-with-river-tile-edges) involves a separate drawing sequence. HD offers `/fixes` and `/original` for comparison. Roads share that sequence, but only rivers have a confirmed example.

### In-game checks and open issues

The UI pass changed 138 game bitmaps. Both indexed editions displayed live bids, news, construction, settings and finance at 640 × 480. Win16 HD displayed the ledger and all four charts with [German 1× controls](screenshots/hd-cash-de.png) and [English 2× controls](screenshots/hd-cash-en.png).

Under Wine, opening Finances in Win32 HD produced a division-by-zero error with both the previous and revised artwork. It occurred on Still Lagoon and a populated hotel save. The cause is unverified. The press report also briefly showed a blank video area during the transition out of `FILMHI/Tuschel.avi` in classic playback. Reopening the report from the toolbar displayed the presenter and headline.

Win32 HD also intermittently reported a division by zero or an access violation while loading the Word Travels screenshot saves under Wine. The same 2× build and artwork displayed the restaged layout on retry. Bay Resort loaded normally. Win16 HD displayed the staged layout at both scales. The cause and impact on other saves remain unverified.

## Verification before marking work complete

- **Pack** — Rebuild changed masters and run `python3 scripts/build.py`, `python3 scripts/check.py --decode-video` and `python3 scripts/test_install.py`. Compare the full-size and shipped versions in the [asset browser](https://maci0.github.io/holiday-free-data/).
- **Visuals** — Check both languages in indexed 640 × 480 and 24-bit Win16 and Win32 HD. Include a 4K viewport and both UI scales. Check tile joins, building placement, caption widths, button hit areas and currency alignment.
- **Playback** — Watch the installed movies through the return to gameplay. Listen to the exported dialogue, music and effects together in both languages. Record any issue with its catalog path and scene.
- **Game code** — Keep HD changes behind `{$IFDEF HD}`. The [source build](README.md#bilingual-hd-preview) must rebuild and byte-compare **both German and English retail executables** against their originals before HD or Win32 builds proceed.
