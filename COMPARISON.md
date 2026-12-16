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
| Landmarks | [Nine new renders](art/landmark-renders.webp) fill 43 sprite strips. Both placement tables now let the Eiffel Tower and Sphinx span all nine cells. The [Maya Pyramid](art/pyramid.webp) has stepped terraces and three auction illustrations. The [Statue of Liberty](screenshots/hd-landmarks-2x-de.png) has a ribbed crown, sculpted folds, a dated tablet and a masonry pedestal. |
| Leisure | The [helipad, beach chairs, lifeguard tower, video arcade, casino, disco and theatre](screenshots/hd-leisure-en.webp) occupy slots 23, 24, 34 and 72–75. The casino has its rooftop roulette wheel again. |
| Recreation | The [football pitch, tennis court, park with a pond, pool and miniature golf course](screenshots/hd-recreation-de.webp) occupy slots 6–9 and 65. Both editions use matching labels for these venues, the seven leisure buildings and the Maya Pyramid. Costs and construction availability are unchanged. |
| Shops and rentals | The [bicycle rental](art/resort-buildings.webp), [jeweller](art/shop-facilities.webp) and [champagne bar](art/dining-facilities.webp) return to slots 10, 57 and 71 with matching short and long menu labels. |
| Airfields | The [18 runway views](art/airfield-layouts.webp) progress from packed earth to gravel, patched seal, regional asphalt, concrete slabs and dark asphalt with precision markings. |
| Terrain | [Ground and water](art/terrain-tiles.webp) use continuous waterlines and slope shading. Each shared edge pixel belongs to one tile. A matched grass sample went from 37 bright pixels to zero, with no black gaps. |
| Roads | On the flat diagonal, a vertical slice across the [new road](screenshots/resort-en.webp) shows 21 pixels of asphalt and about 27 including the shoulders. The old replacement had about eight pixels of paving. The [bridge decks](art/bridges.webp) now widen toward their ends and follow the diagonal tile edges. |
| Airfields | The [flight sheet](art/flight-harbor-atlas.webp) now differentiates dirt runways, asphalt and concrete as the airfield grows. All 63 frames keep the same rectangles and mask layout. |
| UI | The [toolbar](art/toolbar-buttoff.webp) has brushed key faces and deeper pressed states. The [auction](screenshots/auction-de.png) and [TV studio](screenshots/news-en.png) have brass fittings, speaker grilles and revised animation layers. The [construction list](screenshots/hd-construction-de.webp) keeps both black and white labels above 4.5∶1 contrast. The English 47-pixel field now reads “Income” in full. |
| News | All 18 construction bulletins announce newly available buildings. Another 18 cues cover tourism, sabotage, disasters and auctions. The [casino picture](art/news-casino-pavilion.webp) has its rooftop wheel, though neither edition’s news selector calls it. |
| Films | The [29 films](https://maci0.github.io/holiday-free-data/browser/?films) run 6 min 57 s in German and 7 min 8.6 s in English. The 62 files cover two localized openings, 12 reports and 15 endings. Both `ABKING` files preserve the silence of their references. |
| Text | A live auction dropped the É in Élodie Löwe. Twelve additional letters now occupy spare cells in the [font atlas](art/font-atlas.webp) and both editions’ width tables. Existing advances are unchanged. |
| Music | The [ten arrangements](SOUND-REVIEW.md#music) run for nearly 44 minutes. Each MIDI duration is within 1.63 seconds of its reference. |

## In-game comparisons

[![Four crops from the same 4K window show the van crossing the timber bridge and leaving on the right lane](screenshots/bridge-traffic.webp)](screenshots/hd-resort-4k-en.webp)

The [Estuary crossing](screenshots/hd-resort-de.webp) combines three landmarks, a ferry pier and 23 venues, shops, beach facilities and gardens. The first traffic fixture put a van on a flat-road path over a slope. Repeating the crossing with the sloped entry still showed the van extending beyond the old deck. The wider deck now meets the road on both banks. The [pack checks](scripts/check.py) measure asphalt width and deck coverage at the approaches and midspan.

At 640 × 480 the classic renderer combined 39 pixels on the near edge of the deck with the next road tile. For example, timber RGB (205, 190, 167) and asphalt (73, 77, 79) produced a bright (205, 255, 239) by bitwise OR. The river bridge mask now gives those pixels to the road. The same rule accounts for the one-pixel shift of the terrain grid when the deck faces the other way.

The [native beach](screenshots/estuary-beach-en.png) and [2× HD beach](screenshots/estuary-beach-2x-en.png) matched every opaque sprite pixel at 22 staged placements. The English game showed three campsites, ten beach scenes and nine cactus and palm placements.

All 159 variants retain their reference footprints. The seven leisure venues, bicycle rental, jeweller and champagne bar also match their original base positions and visible widths of 62 or 126 pixels. Heights vary with the models. The table measures the opaque bounds of six assembled sprites in native pixels.

| Landmark | Original | Replacement |
| --- | ---: | ---: |
| Eiffel Tower | 212 | 210 |
| Statue of Liberty | 174 | 172 |
| Sphinx | 99 | 104 |
| Bicycle rental | 41 | 42 |
| Jeweller | 45 | 55 |
| Champagne bar | 46 | 52 |

In the [native](screenshots/landmarks.png) and [double-size](screenshots/hd-landmarks-2x-de.png) captures, the Eiffel Tower and Liberty matched every expected opaque pixel of the replacement sprites. The Sphinx matched 99.75% and 99.73% respectively. This compares the game with its own atlas. It tests whether redrawing the ground cuts into a building.

The park’s transparent area contained 664 colored pixels. The game combined those colors with the grass and left a fluorescent patch. The [pack check](scripts/check.py) now verifies that all 671 active building rectangles have black pixels wherever the mask is white, in indexed, RGB and 2× RGB graphics.

## Film timing

The [timing table](scripts/film_timing.py) gives the 27 reports and endings individual running times of 6–23 seconds. Each is within 0.44 seconds of its high-resolution reference. The [tennis rally](https://maci0.github.io/holiday-free-data/browser/?asset=TENNIS.AVI) follows the ball between players for 12 seconds. The [oil spill](https://maci0.github.io/holiday-free-data/browser/?asset=Oel.avi) runs 18 seconds. [Camera moves](scripts/film_camera.py), [incident action](scripts/film_incidents.py) and [music cues](SOUND-REVIEW.md#film-soundtracks) follow each scene’s own clock.

The German `SUNFLOW` runs 23 seconds across five shots, compared with 22.67 on disc. Two extra 5.8-second shots bring the [English version](https://maci0.github.io/holiday-free-data/browser/?asset=Sunflow.avi&edition=English&bank=FILMHI&t=12) to the disc’s 34.60 seconds. The [reef garden](art/reef-garden.webp) and [lagoon landing](art/lagoon-landing.webp) paintings guided the Blender sets. Both editions of `TITEL` run 41 seconds across seven shots, including the runway approach. Their references run about 40.92 seconds.

The [cut list](scripts/cinema_shots.py) maps the openings and the 27 illustrated stories to 40 original Blender takes. Each report and ending uses one 3D shot between existing cut points. The exporter preserves the original frame dimensions in each bank. Editing, performances and frame rates differ.

## Differences still visible or audible

| Area | What remains |
| --- | --- |
| Buildings and terrain | The [staged resort](screenshots/hd-resort-de.webp) covers a bridge, pier and three landmarks on level ground. It cannot show every obstruction or slope. |
| Films | The paintings and animated layers tell new stories. Matching a runtime does not reproduce every beat of a performance. |
| News and music | Wording, jokes, voices and compositions differ. [In-game checks](SOUND-REVIEW.md#music) cover two playlist transitions with one MIDI setup. |
| UI | Panel colors and symbols differ. Long captions and moving overlays passed in Win16 HD, with a [2× video sizing issue](ROADMAP.md#in-game-checks-and-open-issues) under Wine. |

The [roadmap](ROADMAP.md) separates artwork and offline tooling from runtime changes. The [public browser](https://maci0.github.io/holiday-free-data/browser/) serves replacement media only.
