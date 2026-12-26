# Jukebox recordings

The ten scores of [Holiday Island: the free art and sound set](https://github.com/maci0/holiday-free-data), each recorded with 17 soundfonts for the [jukebox](https://maci0.github.io/holiday-free-data/browser/#jukebox) of its site. This branch shares no history with `main` and holds only the recordings, so `git clone --single-branch` leaves it out.

[`scripts/jukebox.py`](https://github.com/maci0/holiday-free-data/blob/main/scripts/jukebox.py) makes them with FluidSynth and FFmpeg. A file is a row of Ogg Opus files of five seconds, each with a tenth of a second of its neighbours on both sides. `index.json` lists their sizes, the length of each score and the SHA-256 of the MIDI file it was recorded from. `levels.json` holds the loudness of each score before levelling.

## Instruments

The scores are CC0. The instruments belong to their makers, so these recordings are not part of the CC0 dedication. No soundfont is distributed here. The names and notices below come from the soundfonts themselves.

| Folder | Soundfont | Made by, or taken from |
| --- | --- | --- |
| `chiptune` | Chiptune Soundfont 4.0 | No author named |
| `piconica` | Piconica Soundfont (8-bit) | William Borges dos Santos, from the Android app Piconica |
| `opl2` | OPL-2 FM v2 FAT | FM tones of the AdLib card. No author named |
| `sc-55` | SC-55 3.7 | Samples of the Roland SC-55. No author named |
| `opl3` | OPL-3 FM 128M | Zandro Reveille, from the Yamaha YMF262 |
| `ultrasound` | Gravis Ultrasound patches | Advanced Gravis, converted with PAT2DLS |
| `mario-paint` | Mario Paint GM | Composer sounds of Nintendo’s Mario Paint, from the soundfont of Super Mario Paint |
| `s-yxg50` | Yamaha S-YXG50 | Yamaha software synthesizer |
| `airfont` | Airfont 380 Final | Milton Paredes. Copyright 2007 MPJ Factory Studios |
| `jv-1010` | Roland JV-1010 GM 1.3 | Thomas K., sampled from the module. Copyright 1999 Roland Corporation |
| `fluidr3` | Fluid R3 GM | Frank Wen, 2000 to 2002 |
| `generaluser` | GeneralUser GS 2.0.3 | S. Christian Collins, 1997 to 2025 |
| `windows` | Windows GM set | Copyright 1996 Roland Corporation U.S. |
| `windows-spessa` | Windows GM set, converted by SpessaSynth | Copyright 1996 Roland Corporation U.S. |
| `sgm` | SGM V2.01 | David Shan, 2002 to 2007 |
| `arachno` | Arachno SoundFont 1.0 | Maxime Abbey, 2003 to 2010 |
| `timbres` | Timbres of Heaven 4.00 | Don Allen and others |
