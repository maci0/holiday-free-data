# Holiday Free Data

Replacement asset drafts for the German and English editions of [Holiday Island](https://github.com/maci0/holidaydecomp). The pack uses new artwork, compositions, sound effects, speech, text, tuning values, and island layouts.

## Browse the catalog

Run from the repository root.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Open the [published asset browser](https://maci0.github.io/holiday-free-data/). Filter by edition or format and open a row to preview or download the asset. Rows with artwork or audio masters link to the full-resolution image or lossless audio. For a local checkout, open [the local browser](http://127.0.0.1:8000/browser/) after starting the server above.

- `pack/` contains German and shared native-format drafts.
- `english-overlay/` contains English drafts and edition-specific additions at their expected relative paths. Shared assets come from `pack/`.
- `terrain/` contains original island shapes with height grids and landing points. The browser previews these on the corresponding map and scenario rows.
- `art/` contains the reviewed high-resolution masters for backdrops and scene illustrations.
- `speech/` contains lossless dialogue masters and their scripts for both languages.
- `catalog.json` records status, method, source and preview paths, and native file hashes.

## Coverage and compatibility

The German catalog covers the 799 native asset paths in the local German extraction. The English catalog combines shared paths, path references recovered from the English Pascal source, and candidate filenames for localized assets. An English media extraction is still needed to verify the inventory, especially speech filenames and the dimensions of English-only bitmaps. The installed packs cover the media and data basenames embedded in both executables. This check covers literal filenames. The installer creates `setup.dat`, and the game writes `Last.map`.

Draft coverage means a newly made file exists. Many bitmaps use procedural art families, speech uses new announcement text, and movies use short animated postcards. Sprite-sheet crops, event semantics, UI copy placement, and legacy playback still need in-game review. Every catalog row has a replacement file. Both editions include original starter saves for the tutorial slot and every listed challenge. The construction weights, statement layout, and standalone palm table follow the shipped file layouts. Runtime use of those three tables is unverified.

## Running a source build

On Linux with Docker, uv, and the `rebrew/delphi:1.0-win16` compiler
image, use a local `holidaydecomp` checkout that includes the free-data build
support (source commit `01c94d4c`). Run these commands from the asset pack
checkout, with the source checkout next to it.

```sh
../holidaydecomp/build.sh main --free-data
../holidaydecomp/build.sh english --free-data
./install.sh german ../holidaydecomp/dist/free-data/main/HOLIDAY.EXE ./game-de
./install.sh english ../holidaydecomp/dist/free-data/english/HOLIDAY.EXE ./game-en
```

Both builds work without a reference game executable or original media.
Choose a new installation directory under an existing parent.

The installer copies the pack, applies the English overlay for that edition,
builds the replacement `WAVEMIX.DLL`, and writes `setup.dat` for local assets and
high-quality media. Launch the installed executable from its game directory.

The replacement WaveMix library plays one effect at a time through Windows
multimedia. A new effect interrupts the current one. Speech announcements,
MIDI and movie audio use the game's existing playback paths.

## Build

Use Python 3.11 or newer, Pillow 12 or newer, and FFmpeg with Cinepak and VP9 support. With those dependencies installed, run `python scripts/build.py`. It reads the checked-in format inventories and source code and regenerates the pack, overlay, terrain designs, previews, and catalog. The build preserves the checked-in native saves, which were serialized by the corresponding source builds. Asset generation needs no copy of the game.

`scripts/inventory.py` is optional. It records paths and bitmap/video dimensions from a local extraction using Pillow and ffprobe. The asset generator uses no original pixel, sound, video, dialogue, or terrain data.
The build crops the high-resolution masters to the game's canvas sizes and writes
indexed BMPs. The original control dimensions and playback regions remain in use.
Lossless dialogue masters are filtered, level-matched, and converted to the
game's 22,050 Hz mono 8-bit PCM format.

## License

New content and repository code are dedicated under [CC0 1.0 Universal](LICENSE). The game's name identifies the compatibility target.
