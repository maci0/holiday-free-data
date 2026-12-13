"""Install the RGB masters and both languages into the staged HD game."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys

from PIL import Image

from build import speech_audio
from english import SPEECH_ALIASES

ROOT = Path(__file__).resolve().parents[1]
CHALLENGES = [
    "Landzunge", "Bilde bis Ende 2015 eine einzige Landfläche mit mind. 42 Feldern.",
    "Dünencamp", "Beherberge zur Januarbilanz 2011 mindestens 5.000 Zeltgäste.",
    "Molencafé", "Bleibe bis 2021 zahlungsfähig.",
    "Weltruhm", "Laste vor 2026 neun ersteigerte Wahrzeichen zu je mind. 80 % aus.",
    "Gezeiten", "Bleibe bis 2001 zahlungsfähig.",
    "Fernes Ufer", "Gewinne vor 2026 auf jeder Insel über 50 % der Übernachtungsgäste.",
]


def install(game: Path) -> None:
    (game / "README.TXT").write_text(
        "Holiday Island HD\n\n"
        "Starten Sie HOLIDAYHD.EXE in diesem Ordner und wählen Sie Deutsch.\n"
        "Mit HOLIDAYHD.EXE /de starten Sie direkt auf Deutsch.\n\n"
        "Run HOLIDAYHD.EXE from this folder and choose English.\n"
        "Use HOLIDAYHD.EXE /en to start directly in English.\n\n"
        "https://maci0.github.io/holiday-free-data/browser/\n",
        encoding="cp1252", newline="\r\n",
    )
    german = game / "Deutsch"
    german.mkdir()
    catalog = json.loads((ROOT / "catalog.json").read_text())
    for row in catalog:
        if "truecolor" in row:
            target = game / row["path"]
            with Image.open(target) as indexed:
                size = indexed.size
            with Image.open(ROOT / row["truecolor"]) as rgb:
                if rgb.size != size or rgb.mode != "RGB":
                    raise ValueError(f"Invalid HD bitmap for {target.name}")
                rgb.save(target, format="BMP")

    # Use the same twelve scenarios and save format in both languages.
    for path in (game / "UPGRADE").iterdir():
        if path.suffix.lower() != ".txt":
            shutil.copyfile(path, german / path.name)
    shutil.copyfile(game / "GRAFIK/CREDITS.BMP", german / "credits.bmp")
    for path in (ROOT / "pack/TEXTE").glob("*.TXT"):
        rows = path.read_text(encoding="cp1252").splitlines()
        if path.stem == "SZENARIO":
            rows.extend(CHALLENGES)
        elif path.stem == "SONSTIGE":
            hints = rows.index("Hinweise")
            rows[hints:hints] = ["Text 25", "Löschen"]
        elif path.stem == "SCHLUSS":
            rows[21:21] = [f"{name}: Saison geschlossen." for name in CHALLENGES[::2]]
            rows[13:13] = [f"{name}: Ziel erfüllt." for name in CHALLENGES[::2]]
        if path.stem in {"SZENARIO", "SONSTIGE", "SCHLUSS"}:
            english = game / "UPGRADE" / path.name.lower()
            if len(rows) != len(english.read_bytes().splitlines()):
                raise ValueError(f"Language table length mismatch in {path.name}")
        (german / path.name).write_text("\n".join(rows) + "\n", encoding="cp1252", newline="\r\n")
    (german / "highsco2.txt").write_text("\n".join(CHALLENGES[::2]) + "\n", encoding="cp1252", newline="\r\n")

    # News uses Windows media playback. The separate effects mixer still needs 8-bit samples.
    def voice(row: dict[str, str]) -> None:
        speech_audio(ROOT / row["source"], game / row["path"], hd=True)

    with ThreadPoolExecutor(max_workers=6) as workers:
        list(workers.map(voice, (row for row in catalog if row.get("source", "").startswith("speech/"))))
    for alias, original in SPEECH_ALIASES.items():
        shutil.copyfile(game / original.replace("SPRACHE", "SPRADEU"), game / alias.replace("SPRACHE", "SPRADEU"))


if __name__ == "__main__":
    install(Path(sys.argv[1]))
