# Holiday Island remaster roadmap

At [8927c6e](https://github.com/maci0/holiday-free-data/commit/8927c6e5), all 1,190 files in the [catalog](catalog.json) matched their recorded hashes. All remain drafts. Individual in-game checks and a full listening pass in German and English are still open.

## What to tackle next

The [side-by-side review](COMPARISON.md) records reference coverage, changes and outstanding differences for both editions.

1. **Cinematics** can use the current AVI player. For repeatable builds, teach [`movie()`](scripts/build.py) to accept rendered frame sequences. Start with one news clip and check both `FILMHI` and `FILMLO` in game before animating the remaining scenes. The 62 AVI files share 29 source illustrations. [Scene soundtracks](scripts/film_sound.py) now cover 26 news and ending clips in both film sizes.
2. **UI** now has new toolbar faces, pressed states, panel artwork and chart backgrounds. Repeat the finance checks on Win32 HD once the Wine issue below is resolved. Check the TV and auction windows at 4K.
3. **HD map** now offers [1×](screenshots/hd-bay-4k-en.png) and [2×](screenshots/hd-map-2x-4k-en.png) at 4K. Check animated sprites and placement previews in busy saves, including the edges of the window.

## Which changes need code?

- **Assets only** — Replace images, recordings or data within the existing dimensions, mask format, animation slots and playback cues.
- **Offline code** — Edit the pack’s Blender scripts, movie exporter, downsampling or palette conversion when the current tools cannot produce the desired assets. The game still reads the same files.
- **Runtime code** — Change how the game or a playback library uses the files. Each item in the last column can be scheduled independently of the asset work.

| Area | Priority | Assets only | Game or playback code required |
| --- | --- | --- | --- |
| Cinematics | Highest | Supply pre-rendered 3D action in Cinepak AVIs with the existing dimensions, timing and audio cues. | Interactive sequences, new event triggers or a different video playback backend. |
| HD graphics | Polish | [12 double-size sheets](hd2/GRAFIK/) cover the map. Review edge masks, lighting and animation in crowded resorts. | HD supports 1× and 2× map rendering independent of interface scale. Changing zoom during play or adding fractional scales requires renderer and input changes. |
| UI and menus | Polish | The [toolbar](art/menu-symbols.webp), [settings](screenshots/options-de.png), [construction panels](screenshots/construction-en.png), [auction](screenshots/auction-de.png), [TV](screenshots/news-en.png) and [financial charts](screenshots/cash-en.png) keep their original geometry. Check long captions with custom text. | New controls, moving hardcoded click areas or laying out dialogs dynamically. |
| Terrain | Polish | [Coasts, slopes, road shoulders and river mouths](screenshots/hd-estuary-en.png) now use the expanded [215-frame gallery](https://maci0.github.io/holiday-free-data/browser/?asset=GFXGROUN.BMP). Check long stretches of repeated water and hills on more maps at [4K](screenshots/hd-bay-4k-en.png). | Vary open water by map position, blend tiles at runtime, cast moving shadows or change how overlapping pixels are drawn. |
| Voices | Polish | [All 551 speech paths](SOUND-REVIEW.md#news-and-auction-voices) were rebuilt and checked against their scripts, including 19 retakes. Listen for delivery, pronunciation and balance against music during extended play in both languages. | Add dialogue branches, new playback cues or speaker selection rules. |
| Illustrations | Polish | All 25 incident panels have distinct paintings. Seven of 15 endings have new scenes. Check the other eight during play and review the auctioneer’s new expressions alongside speech. | Add portrait states or event screens the game cannot currently select. |
| Sound effects | Polish | [Reviewed all 39 effects and both WAV banks](SOUND-REVIEW.md). Check long sessions for fatigue when the same cue repeats. | Change WaveMix channel limits or select random takes for a single cue. |
| Music | Medium | Improve phrasing, dynamics and instrumentation in all 10 MIDI arrangements. | Play recorded orchestral tracks directly in place of MIDI or adapt arrangements to game events. |
| Buildings and visitors | Polish | Check crowded sites after the [nine landmark revisions](screenshots/hd-landmarks-2x-de.png), hotel, port, runway and animated sign updates. All 127 entries use refined indexed palettes. Preserve footprints and strip offsets. | Add new animation states, change placement rules or light models in real time. |
| Fonts | Polish | Check the revised [bitmap face](https://maci0.github.io/holiday-free-data/browser/?font) in more dialogs, especially accented names and tight currency columns. | HD draws [outline text](screenshots/hd-finance-en.png) at 1× and 2×. Independent text sizing beyond those scales needs control reflow and hit testing. |

The [river edge artifact](README.md#known-issue-with-river-tile-edges) is a drawing issue. HD already offers `/fixes` and `/original` for comparison. Roads share the drawing sequence, but only rivers have a confirmed example. Keep this separate from repainting the banks.

### In-game checks and open issues

The UI pass changed 138 game bitmaps. Both indexed editions displayed live bids, news, construction, settings and finance at 640 × 480. Win16 HD displayed the ledger and all four charts with [German 1× controls](screenshots/hd-cash-de.png) and [English 2× controls](screenshots/hd-cash-en.png).

Under Wine, opening Finances in Win32 HD produced a division-by-zero error with both the previous and revised artwork. It occurred on Still Lagoon and a populated hotel save. The cause is unverified. The press report also briefly showed a blank video area during the transition out of `FILMHI/Tuschel.avi` in classic playback. Reopening the report from the toolbar displayed the presenter and headline.

Win32 HD also intermittently reported a division by zero or an access violation while loading the Word Travels screenshot saves under Wine. The same 2× build and artwork displayed the restaged layout on retry. Bay Resort loaded normally. Win16 HD displayed the staged layout at both scales. The cause and impact on other saves remain unverified.

## Verification before marking work complete

- **Pack** — Rebuild changed masters and run `python3 scripts/build.py`, `python3 scripts/check.py --decode-video` and `python3 scripts/test_install.py`. Compare the full-size and shipped versions in the [asset browser](https://maci0.github.io/holiday-free-data/).
- **Visuals** — Check both languages in indexed 640 × 480 and 24-bit Win16 and Win32 HD. Include a 4K viewport and both UI scales. Check tile joins, building placement, caption widths, button hit areas and currency alignment.
- **Playback** — Watch the installed movies through the return to gameplay. Listen to the exported dialogue, music and effects together in both languages. Record any issue with its catalog path and scene.
- **Game code** — Keep HD changes behind `{$IFDEF HD}`. The [source build](README.md#bilingual-hd-preview) must rebuild and byte-compare **both German and English retail executables** against their originals before HD or Win32 builds proceed.
