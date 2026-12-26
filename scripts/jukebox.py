"""Record the ten scores with the seventeen soundfonts of the browser's jukebox.

    python scripts/jukebox.py record FONTS RECORDINGS
    python scripts/jukebox.py publish RECORDINGS COMMIT

FONTS is a folder with the files named in SOUNDS. RECORDINGS is a checkout of the jukebox branch. After its commit is
pushed, publish writes browser/shop/jukebox.json, which tells the browser where each part of a recording lies.
Recording needs FluidSynth and FFmpeg with libopus. Scores that have not changed keep their recordings.

A recording is a row of Ogg Opus files, one for every STEP seconds. Each also holds PAD seconds of its neighbours, so a
player can fade from one to the next. All recordings of a score cover the same samples, so a player can change the
soundfont at any moment.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from numpy.typing import NDArray

from soundtrack import SCORES, score

INDEX = Path(__file__).resolve().parent.parent / "browser/shop/jukebox.json"
SOUNDS = {
    "chiptune": "Chiptune-4.0.sf2",
    "piconica": "Piconica-8-bit-GM.sf2",
    "opl2": "OPL-2_FM_v2_FAT_AdLib.sf2",
    "sc-55": "Roland_SC-55_v3.7.sf2",
    "opl3": "OPL-3_FM_128M.sf2",
    "ultrasound": "Gravis_Ultrasound.sf2",
    "mario-paint": "Mario_Paint_GM.sf2",
    "s-yxg50": "Yamaha_S-YXG50.sf2",
    "airfont": "Airfont_380_Final.sf2",
    "jv-1010": "Roland_JV-1010.sf2",
    "fluidr3": "FluidR3_GM_GS.sf2",
    "generaluser": "GeneralUser-GS.sf2",
    "windows": "Windows_XP_GM.sf2",
    "windows-spessa": "Windows_XP_GM_SpessaSynth.sf2",
    "sgm": "SGM-V2.01.sf2",
    "arachno": "Arachno_SoundFont_v1.0.sf2",
    "timbres": "Timbres_of_Heaven_v4.sf2",
}
RATE = 48000
STEP = 5
PAD = 0.1
TAIL = 3  # seconds for the last chord to fade
LEVEL = -16.5  # LUFS, the mean of the ten scores
REVERB = {"room-size": 0.62, "damp": 0.35, "width": 0.9, "level": 0.75}
SHAPE = ("highpass=f=28,bass=gain=2.5:frequency=85:width_type=q:width=0.7,"
         "acompressor=threshold=-17dB:ratio=1.8:attack=25:release=220:makeup=1")
LIMIT = "alimiter=limit=0.84:attack=4:release=70:level=0:latency=1"
RAW = ["-f", "f32le", "-ar", str(RATE), "-ac", "2"]
Sound = NDArray[np.float32]


def slug(name: str) -> str:
    return name.rstrip("'")


def ffmpeg(sound: Sound | bytes, *output: str) -> tuple[bytes, str]:
    data = sound if isinstance(sound, bytes) else sound.tobytes()
    result = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *RAW, "-i", "pipe:0", *output],
                            input=data, capture_output=True, check=True, timeout=600)
    return result.stdout, result.stderr.decode("utf-8", "replace")


def filtered(sound: Sound | bytes, filters: str) -> tuple[Sound, float]:
    """Return the filtered sound and its integrated loudness."""
    raw, log = ffmpeg(sound, "-af", f"{filters},ebur128", *RAW, "-")
    return np.frombuffer(raw, np.float32).reshape(-1, 2), float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])


def play(font: Path, midi: Path) -> bytes:
    options = [part for name, value in REVERB.items() for part in ("-o", f"synth.reverb.{name}={value}")]
    return subprocess.run(
        ["fluidsynth", "-ni", "-q", "-g", "0.4", "-r", str(RATE), "-O", "float", "-T", "raw", *options,
         "-o", "synth.polyphony=512", "-F", "/dev/stdout", str(font), str(midi)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=600,
    ).stdout


def parts(sound: Sound) -> list[bytes]:
    step, pad = STEP * RATE, round(PAD * RATE)
    around = np.pad(sound, ((pad, step + pad), (0, 0)))
    return [ffmpeg(around[start:start + step + 2*pad], "-c:a", "libopus", "-b:a", "80k", "-map_metadata", "-1", "-f", "ogg", "-")[0]
            for start in range(0, len(sound), step)]


def record(fonts: Path, out: Path, jobs: int) -> None:
    book_path, levels_path = out / "index.json", out / "levels.json"
    book = json.loads(book_path.read_text()) if book_path.exists() else {"scores": {}, "sizes": {}}
    levels = json.loads(levels_path.read_text()) if levels_path.exists() else {}
    songs = {name: score(name) for name in SCORES}
    files = {name: song.midi() for name, song in songs.items()}
    scores = {slug(name): {"midi": hashlib.sha256(files[name]).hexdigest(), "seconds": round(songs[name].seconds + TAIL, 3)}
              for name in SCORES}
    changed = [name for name in SCORES if book["scores"].get(slug(name)) != scores[slug(name)]]
    work = [(sound, name) for sound in SOUNDS for name in SCORES if name in changed or slug(name) not in book["sizes"].get(sound, {})]
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(jobs) as pool:
        for name, data in files.items():
            (Path(folder) / f"{slug(name)}.mid").write_bytes(data)

        def take(job: tuple[str, str]) -> bytes:
            return play(fonts / SOUNDS[job[0]], Path(folder) / f"{slug(job[1])}.mid")

        def measure(job: tuple[str, str]) -> float:
            return filtered(take(job), "anull")[1]

        for (sound, name), level in zip(work, pool.map(measure, work), strict=True):
            levels.setdefault(sound, {})[slug(name)] = level
        # A soundfont is levelled as one album. A score then takes the mean level it has over all of them, so that
        # changing the soundfont keeps the volume.
        album = {sound: LEVEL - sum(row.values())/len(row) for sound, row in levels.items()}
        goals = {name: sum(levels[sound][slug(name)] + album[sound] for sound in SOUNDS)/len(SOUNDS) for name in SCORES}

        def master(job: tuple[str, str]) -> list[int]:
            sound, name = job
            length = round((songs[name].seconds + TAIL)*RATE)
            gain = goals[name] - levels[sound][slug(name)]
            wave, level = filtered(take(job), f"volume={gain:.2f}dB,{SHAPE},apad=whole_len={length},atrim=end_sample={length}")
            wave, level = filtered(wave, f"volume={goals[name] - level:.2f}dB,{LIMIT}")
            assert len(wave) == length and abs(level - goals[name]) < 0.5, (job, len(wave), length, level)
            rows = parts(wave)
            target = out / sound / f"{slug(name)}.ogg"
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(b"".join(rows))
            return [len(row) for row in rows]

        for (sound, name), sizes in zip(work, pool.map(master, work), strict=True):
            book["sizes"].setdefault(sound, {})[slug(name)] = sizes
            print(f"{sound:15}{songs[name].title:24}{sum(sizes)/1e6:6.2f} MB", flush=True)
    sizes = {sound: {slug(name): book["sizes"][sound][slug(name)] for name in SCORES} for sound in SOUNDS}
    book_path.write_text(json.dumps({"step": STEP, "pad": PAD, "scores": scores, "sizes": sizes}, separators=(",", ":")))
    levels_path.write_text(json.dumps(levels, indent=1) + "\n")


def publish(out: Path, commit: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise SystemExit("COMMIT is the full hash of the pushed commit")
    book = json.loads((out / "index.json").read_text())
    for sound, row in book["sizes"].items():
        for name, sizes in row.items():
            assert sum(sizes) == (out / sound / f"{name}.ogg").stat().st_size, (sound, name)
    INDEX.write_text(json.dumps({"commit": commit, **book}, separators=(",", ":")) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    recorder = commands.add_parser("record")
    recorder.add_argument("fonts", type=Path)
    recorder.add_argument("recordings", type=Path)
    recorder.add_argument("--jobs", type=int, default=4)
    publisher = commands.add_parser("publish")
    publisher.add_argument("recordings", type=Path)
    publisher.add_argument("commit")
    args = parser.parse_args()
    if args.command == "record":
        record(args.fonts, args.recordings, args.jobs)
    else:
        publish(args.recordings, args.commit)


if __name__ == "__main__":
    main()
