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
| Landmarks | The [nine sculptures](https://maci0.github.io/holiday-free-data/browser/?landmark=35) fill 43 strips. Both placement tables let the Eiffel Tower and Sphinx span nine cells. The [Maya Pyramid](art/pyramid.webp) has stepped terraces and three auction illustrations. The [Statue of Liberty](screenshots/hd-landmarks-2x-de.png) carries a gilded flame above her crown and holds a dated tablet against her robe. |
| Leisure | The [helipad, beach chairs, lifeguard tower, video arcade, casino, disco and theatre](screenshots/hd-leisure-en.webp) occupy slots 23, 24, 34 and 72–75. The casino has its rooftop roulette wheel again. |
| Recreation | The [football pitch, tennis court, park with a pond, pool and miniature golf course](screenshots/hd-recreation-de.webp) occupy slots 6–9 and 65. Both editions use matching labels for these venues, the seven leisure buildings and the Maya Pyramid. Costs and construction availability are unchanged. |
| Shops and rentals | The [bicycle rental](art/resort-buildings.webp), [jeweller](art/shop-facilities.webp) and [champagne bar](art/dining-facilities.webp) return to slots 10, 57 and 71 with matching short and long menu labels. |
| Airfields | The [18 runway views](art/airfield-layouts.webp) progress from packed earth to gravel, patched seal, regional asphalt, concrete slabs and dark asphalt with precision markings. |
| Lodgings and recreation | The Terrace Hotel regains its tower and roof deck. The four ornamental parks have distinct ponds and pavilions. The sports stands have tiered seating. |
| Transport | The [fleet](art/fleet-renders.webp) restores both stretch limousines, the twin-funnel ocean liner, the tracked wrecking ball and three sets of passenger jet silhouettes and shadows. |
| Terrain | [Ground and water](art/terrain-tiles.webp) use continuous waterlines and slope shading. Each shared edge pixel belongs to one tile. A matched grass sample went from 37 bright pixels to zero, with no black gaps. |
| Roads | On the flat diagonal, a vertical slice across the [new road](screenshots/resort-en.webp) shows 21 pixels of asphalt and about 27 including the shoulders. The old replacement had about eight pixels of paving. The [bridge decks](art/bridges.webp) now widen toward their ends and follow the diagonal tile edges. |
| Airfields | The [flight sheet](art/flight-harbor-atlas.webp) adds [freestanding control towers](art/airfield-towers.webp) to the runway views. All 63 frames keep the same rectangles and mask layout. |
| UI | The [toolbar](art/toolbar-buttoff.webp) has brushed key faces and deeper pressed states. The [auction](screenshots/auction-de.png) and [TV studio](screenshots/news-en.png) have brass fittings, speaker grilles and revised animation layers. The [construction list](screenshots/hd-construction-de.webp) keeps both black and white labels above 4.5∶1 contrast. The English 47-pixel field now reads “Income” in full. |
| News | All 18 construction bulletins announce newly available buildings. Another 18 cues cover tourism, sabotage, disasters and auctions. The [casino picture](art/news-casino-pavilion.webp) has its rooftop wheel, though neither edition’s news selector calls it. |
| Films | The [29 films](https://maci0.github.io/holiday-free-data/browser/?films) run 6 min 57 s in German and 7 min 8.6 s in English. The 62 files cover two localized openings, 12 reports and 15 endings. Both `ABKING` files preserve the silence of their references. |
| Text | A live auction dropped the É in Élodie Löwe. Twelve additional letters now occupy spare cells in the [font atlas](art/font-atlas.webp) and both editions’ width tables. Existing advances are unchanged. |
| Music | The [ten scores](SOUND-REVIEW.md#music) run for nearly 44 minutes. Each MIDI duration is within 0.62 seconds of its reference, with more instrument tracks and simultaneous notes. |

## In-game comparisons

[![Four crops from the same 4K window show the van crossing the timber bridge and leaving on the right lane](screenshots/bridge-traffic.webp)](screenshots/hd-resort-4k-en.webp)

The [Estuary crossing](screenshots/hd-resort-de.webp) combines three landmarks, a ferry pier and 23 venues, shops, beach facilities and gardens. The first traffic fixture put a van on a flat-road path over a slope. Repeating the crossing with the sloped entry still showed the van extending beyond the old deck. The wider deck now meets the road on both banks. The [pack checks](scripts/check.py) measure asphalt width and deck coverage at the approaches and midspan.

At 640 × 480 the classic renderer combined 39 pixels on the near edge of the deck with the next road tile. For example, timber RGB (205, 190, 167) and asphalt (73, 77, 79) produced a bright (205, 255, 239) by bitwise OR. The river bridge mask now gives those pixels to the road. The same rule accounts for the one-pixel shift of the terrain grid when the deck faces the other way.

The [native beach](screenshots/estuary-beach-en.png) and [2× HD beach](screenshots/estuary-beach-2x-en.png) matched every opaque sprite pixel at 22 staged placements. The English game showed three campsites, ten beach scenes and nine cactus and palm placements.

### Building dimensions

All 159 assembled variants retain their reference footprints. For the nine landmarks the [pack check](scripts/check.py) also measures the opaque width and height in the native atlas after applying the masks. The two original editions agree on these measurements.

| Landmark | Original (px) | Replacement (px) |
| --- | ---: | ---: |
| Moai | 126 × 67 | 126 × 67 |
| Stonehenge | 126 × 67 | 126 × 67 |
| Statue of Liberty | 126 × 174 | 126 × 174 |
| Leaning Tower of Pisa | 126 × 103 | 126 × 103 |
| Eiffel Tower | 190 × 212 | 190 × 212 |
| Sphinx | 190 × 99 | 190 × 99 |
| Big Ben | 62 × 118 | 62 × 118 |
| Maya Pyramid | 126 × 74 | 126 × 74 |
| Brandenburg Gate | 126 × 85 | 126 × 85 |

The seven leisure venues, bicycle rental, jeweller and champagne bar also keep their original base positions and widths of 62 or 126 pixels. The last three are 42, 55 and 52 pixels tall, compared with 41, 45 and 46. The Terrace Hotel now measures 124 × 117 against 126 × 119 pixels.

Across the [classic](screenshots/landmarks.png), [HD](screenshots/hd-landmarks-de.png) and [2× HD](screenshots/hd-landmarks-2x-de.png) captures, all nine landmarks match every opaque pixel of their packed sprites. Removing a palm from the test save exposed the entire Sphinx base. With the palm in place, 99.66% of the Sphinx was visible at 1× and 99.69% at 2×. Trimming the two front edges of the double-size bases stops grass from breaking up the outline. In the [4K crossing](screenshots/hd-resort-4k-en.webp), every opaque pixel of the Eiffel Tower, Statue of Liberty and Brandenburg Gate matches the atlas.

The [German](screenshots/construction-de.png) and [English](screenshots/construction-en.png) construction menus each draw all 8,378 opaque pixels in the Terrace Hotel preview. A fully visible hotel in [Reef View](screenshots/terrace-hotels.png) matches all 8,575 opaque map pixels.

The park’s transparent area contained 664 colored pixels. The game combined those colors with the grass and left a fluorescent patch. The [pack check](scripts/check.py) now verifies that all 671 active building rectangles have black pixels wherever the mask is white, in indexed, RGB and 2× RGB graphics.

## Film timing

The [timing table](scripts/film_timing.py) gives the 27 reports and endings individual running times of 6–23 seconds. Each is within 0.36 seconds of its high-resolution reference. The [tennis rally](https://maci0.github.io/holiday-free-data/browser/?asset=TENNIS.AVI) follows the ball between players for 12 seconds. The [soap gag](https://maci0.github.io/holiday-free-data/browser/?asset=Oel.avi) runs 18 seconds. Each [score and sound cue](SOUND-REVIEW.md#film-soundtracks) follows the action.

The German `SUNFLOW` follows a seabird past a headland in four shots over 23 seconds, compared with 22.67 seconds on disc. The five-shot [English version](https://maci0.github.io/holiday-free-data/browser/?asset=Sunflow.avi&edition=English&bank=FILMHI&t=12) follows the eclipse into the corona and blue rays over 34.60 seconds, matching its reference. Both versions of `TITEL` follow the pilot through seven shots from open sea to a beach hut. They run 41 seconds against 40.92 on disc. The title cards use new lettering and omit the original publisher marks.

The [cut list](scripts/cinema_shots.py) covers 43 Blender takes in the game. All reports and endings use continuous 3D animation at each bank’s frame dimensions. All 27 run at the disc rates, 25 fps in the high bank and 12 fps in the low bank. The [resort tour](https://maci0.github.io/holiday-free-data/browser/?tour=reef) collects 13 additional takes.

| Reports and endings at disc rates | High bank compared with disc | Low bank compared with disc |
| --- | --- | --- |
| [Windsurfing championship](https://maci0.github.io/holiday-free-data/browser/?asset=Surfwm.avi&bank=FILMHI) | Same frame count | Same frame count |
| Tennis, [surfer ending](https://maci0.github.io/holiday-free-data/browser/?asset=Absurfer.avi&bank=FILMHI) and [Moai ending](https://maci0.github.io/holiday-free-data/browser/?asset=ABPRWund.avi&bank=FILMHI) (23 s) | One frame shorter each | Same frame count |
| [Pageant](https://maci0.github.io/holiday-free-data/browser/?asset=Miss.avi&bank=FILMHI&t=3) (6 s), [shark](https://maci0.github.io/holiday-free-data/browser/?asset=Haitauch.avi&bank=FILMHI&t=4) (8 s) and [piranha](https://maci0.github.io/holiday-free-data/browser/?asset=Piranhas.avi&bank=FILMHI&t=6) (10 s) reports | One frame shorter each | Same frame count |
| [Hotel rats](https://maci0.github.io/holiday-free-data/browser/?asset=Ratten.avi&bank=FILMHI&t=10) (12 s) and [green mist](https://maci0.github.io/holiday-free-data/browser/?asset=Stink.avi&bank=FILMHI&t=8) (10 s) | One frame shorter each | Same frame count |
| [Suitcase delivery](https://maci0.github.io/holiday-free-data/browser/?asset=Spreng.avi&bank=FILMHI&t=8) (14 s) and [construction break](https://maci0.github.io/holiday-free-data/browser/?asset=Saufbier.avi&bank=FILMHI&t=5) (10 s) | One frame shorter each | Same frame count |
| [Whispered tip](https://maci0.github.io/holiday-free-data/browser/?asset=Tuschel.avi&bank=FILMHI&t=8) (18 s) | One frame shorter | Same frame count |
| [Guesthouse arrival](https://maci0.github.io/holiday-free-data/browser/?asset=ABBBonly.avi&bank=FILMHI&t=11) (12 s, English upgrade) | One frame shorter | Same frame count |
| [High-score bulletin](https://maci0.github.io/holiday-free-data/browser/?asset=ABHurry.avi&bank=FILMHI&t=9) (10 s, English upgrade) | One frame longer | One frame longer |
| [Island crown](https://maci0.github.io/holiday-free-data/browser/?asset=Abking.avi&bank=FILMHI&t=12) (14 s, silent) and [pilot’s farewell](https://maci0.github.io/holiday-free-data/browser/?asset=Abende.avi&bank=FILMHI&t=11) (17 s) | One frame shorter each | Same frame count |
| [Bankruptcy report](https://maci0.github.io/holiday-free-data/browser/?asset=Pleite.avi&bank=FILMHI&t=2.5) (6.44 s) | 161 frames, same as disc | 77 frames, same as disc |
| [Money daydream](https://maci0.github.io/holiday-free-data/browser/?asset=Abpleite.avi&bank=FILMHI&t=11) (14 s) | 350 frames, same as disc | 168 frames, same as disc |
| [Meadow ending](https://maci0.github.io/holiday-free-data/browser/?asset=ABFries.avi&bank=FILMHI&t=9) (14 s, English upgrade) | 350 frames, same as disc | 168 frames, same as disc |
| [Porch ending](https://maci0.github.io/holiday-free-data/browser/?asset=ABRENTE.AVI&bank=FILMHI&t=14) (18 s) | One frame longer | Same frame count |
| [Birdsong ending](https://maci0.github.io/holiday-free-data/browser/?asset=Aboeko.avi&bank=FILMHI&t=8) (12.64 s) | 316 frames, same as disc | One frame longer |
| [Beach ending](https://maci0.github.io/holiday-free-data/browser/?asset=Ableute.avi&bank=FILMHI&t=9) (16 s) | One frame shorter | Same frame count |
| [Campsite ending](https://maci0.github.io/holiday-free-data/browser/?asset=ABCamper.avi&bank=FILMHI&t=2) and [council ending](https://maci0.github.io/holiday-free-data/browser/?asset=ABChalle.avi&bank=FILMHI&t=9) (14 s, English upgrade) | One frame shorter each | Same frame count |
| [Gold-pool ending](https://maci0.github.io/holiday-free-data/browser/?asset=Abgeld.avi&bank=FILMHI&t=10) (16 s) | Nine frames longer | Five frames longer |
| [Boulevard ending](https://maci0.github.io/holiday-free-data/browser/?asset=Abluxus.avi&bank=FILMHI&t=5) (16 s) | 400 frames, disc has 399 | 192 frames, disc has 191 |
| [Soap gag](https://maci0.github.io/holiday-free-data/browser/?asset=Oel.avi&bank=FILMHI&t=6) (18 s) | 450 frames, disc has 457 | 216 frames, disc has 219 |

## Differences still visible or audible

| Area | What remains |
| --- | --- |
| Buildings and terrain | The [staged resort](screenshots/hd-resort-de.webp) covers a bridge, pier and three landmarks on level ground. It cannot show every obstruction or slope. |
| Films | Side-by-side checks used samples through each film. Faces and figures remain stylized. Framing, performances, cuts and frame rates differ. |
| News and music | Wording, jokes, voices and compositions differ. The [in-game recordings](SOUND-REVIEW.md#gameplay-recordings) predate the current scores. |
| UI | Panel colors and symbols differ. Long captions and moving overlays passed in Win16 HD, with a [2× video sizing issue](ROADMAP.md#in-game-checks-and-open-issues) under Wine. |

The [roadmap](ROADMAP.md) separates artwork and offline tooling from runtime changes. The [public browser](https://maci0.github.io/holiday-free-data/browser/) serves replacement media only.
