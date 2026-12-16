# Original and replacement assets

## Open a private comparison

Point the [gallery generator](scripts/compare_assets.py) at extracted copies of the German and English discs. Run it from this checkout with Python, Pillow, Git, FFmpeg and FluidSynth installed.

```sh
python3 scripts/compare_assets.py \
  --german /path/to/german-disc \
  --english /path/to/english-disc \
  --english-installed-icon /path/to/english-installer/INSTALL.ICO \
  --soundfont /path/to/general-midi.sf2
```

Open `.scratch/compare/index.html` locally. The gallery links to files on disk and caches previews containing original media. Keep the output private. Rerun the command after a rebuild to refresh checksums and previews. The installer icon and SoundFont are optional. The SoundFont lets you hear both MIDI arrangements through the same instruments.

Search for `GFXPALM2` to see the native plant sheets. Open **Buildings and plants** and select **Plants** to compare the assembled cactus and palms at 1× through 4×. The grid uses each edition’s placement data. Separate sprite strips, masks and offsets can produce very different-looking atlases even when the objects occupy the same tiles.

## Coverage

The two inventories contain 799 German and 845 English paths. They share 454 replacements, giving **1,190 catalog entries**. The gallery checks each replacement against its catalog hash.

| Catalog group | Entries | Review method |
| --- | ---: | --- |
| Bitmaps and icons | 330 | Side-by-side previews and contact sheets. Reassemble all 159 variants of the 127 building, plant and visitor entries. |
| Films | 62 | Compare sampled frames, duration and sound streams in both film sizes. |
| Speech and sound effects | 629 | Compare PCM format, duration, levels and onsets. Check selected lines by transcription and listening. |
| MIDI | 10 | Compare timing, track structure and playback with the same SoundFont. |
| Maps and scenarios | 20 | Preview terrain heights and compare native files. |
| Tables, text and scores | 139 | Display text or binary excerpts and link the files. Three WAV-named score tables contain game data. |

The reference discs yielded 1,639 direct matches. The English installer cabinet supplied `INSTALL.ICO`. In English speech banks 2 and 3, `PYARAMID.WAV` uses the labeled `PYRAMID.WAV` alternate and `NEUGEB.WAV` has no original counterpart. Both discs’ `GFXGROU2.BMP` files contain only 116 complete rows of 610. The gallery leaves the unreadable area transparent.

Coverage counts include partial and missing references. Frame sampling, format checks and excerpts cannot establish full playback or gameplay equivalence.

## Changes prompted by the comparison

| Area | What changed |
| --- | --- |
| Plants | Seven mature palms, a [flowering prickly pear](art/cactus.webp), a sprouting coconut and a [young palm](art/palm-saplings.webp) now occupy the ten vegetation slots. Both sprite banks use the new models. |
| Campsites and beach life | [Ridge, dome and bell tents](art/dune-campsite.webp) replace three copies of one tent. The camps now sit on the tile baseline. Ten [beach scenes](art/island-visitors.webp) feature chairs, towels, parasols, guests and a sandcastle. |
| Startup | All five title sizes show the [enamel sign](art/splash-title.webp). The plain airstrip backgrounds remain separate. |
| Compatibility panels | Ten alternate panels have distinct artwork, including the auction, ledger and file screens. No direct game references were found for those ten. The eleventh, `SECOND.BMP`, is the plain white background buffer used when drawing actors. |
| News | Fourteen facility reports have new picture assignments and 84 new voice takes across three presenters per language. The remaining four reports cover airports. The [casino picture](art/news-casino-pavilion.webp) has its rooftop wheel again. Neither native news selector table calls this picture. |
| Films | Twenty-six scenes regained sound in both film banks and browser previews. The two `ABKING` files remain silent like their references. |

The staged [native beach](screenshots/estuary-beach-en.png) and [2× HD beach](screenshots/estuary-beach-2x-en.png) matched every opaque sprite pixel at all 22 checked placements. The test covered three campsites, ten beach scenes and nine cactus and palm placements. It used the English game in both views.

## Differences still visible or audible

| Priority | Difference | Work needed |
| --- | --- | --- |
| High | Liberty, Eiffel and the Sphinx occupy the right tile counts but appear smaller. Eiffel spans about 106 visible pixels vertically against 212 in the reference. Eiffel and the Sphinx leave five of nine cells blank. | Rework the offline render framing, strip split and masks. Test foreground occlusion, slopes and crowded saves at both zoom levels. |
| High | Some functions changed. The original helipad, lifeguard tower, miniature golf and entertainment venues have different subjects in slots 23, 34, 65 and 72–75. The stepped Maya temple became a smooth pyramid. | Update models, names, descriptions, previews and linked reports together. Check game rules before changing any facility behavior. |
| High | Three-second camera moves over paintings replace much longer animated scenes. Some endings retell the story. The introductions run six seconds. | Render character action and timed sound within the existing movie formats. Test both players through the return to the map. |
| Medium | Some airfields have less distinct runway surfaces. Port boundaries and narrow bridge approaches differ. | Compare placement and animation in matched saves before changing the masks or offsets. |
| Medium | The new bulletins announce openings where the original event unlocks construction. Other reports shorten jokes or omit the outcome. MIDI arrangements are shorter. | Revise text and recordings together, check presenter timing, expand the scores and listen through repeated loops. |
| Medium | The menus use warmer panels and new symbols. The original’s green and magenta areas sometimes mark places where the game draws another layer. | Compare composed windows, long German captions, selection states and moving overlays in game. |

The [roadmap](ROADMAP.md) separates artwork and offline tooling from runtime changes. The [public browser](https://maci0.github.io/holiday-free-data/browser/) serves replacement media only.
