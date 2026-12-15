"""Install bilingual assets into a staged game."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil

from PIL import Image

from build import MAP_ATLASES_2X, speech_audio
from english import SPEECH_ALIASES

ROOT = Path(__file__).resolve().parents[1]
HD_EXECUTABLES = ("HOLIDAYHD.EXE", "HOLIDAY32HD.EXE", "HOLIDAY32MP.EXE")
CHALLENGES = [
    "Landzunge", "Bilde bis Ende 2015 eine einzige Landfläche mit mind. 42 Feldern.",
    "Dünencamp", "Beherberge zur Januarbilanz 2011 mindestens 5.000 Zeltgäste.",
    "Molencafé", "Bleibe bis 2021 zahlungsfähig.",
    "Weltruhm", "Laste vor 2026 neun ersteigerte Wahrzeichen zu je mind. 80 % aus.",
    "Gezeiten", "Bleibe bis 2001 zahlungsfähig.",
    "Fernes Ufer", "Gewinne vor 2026 auf jeder Insel über 50 % der Übernachtungsgäste.",
]


def install_bitmaps(game: Path, catalog: list[dict[str, str]], *, rgb: bool) -> None:
    sidecars = game / "GRAFIK2"
    if sidecars.is_symlink() or (sidecars.exists() and not sidecars.is_dir()):
        raise ValueError(f"Expected an install directory at {sidecars}")
    for row in catalog:
        relative = Path(row["path"])
        target = game / relative
        if "truecolor" in row:
            with Image.open(target) as current:
                size, mode = current.size, current.mode
            if rgb:
                with Image.open(ROOT / row["truecolor"]) as master:
                    if master.size != size or master.mode != "RGB":
                        raise ValueError(f"Invalid HD bitmap for {target.name}")
                    master.save(target, format="BMP")
            elif mode != "P":
                shutil.copyfile(ROOT / row["file"], target)
        if relative.parent != Path("GRAFIK") or relative.suffix != ".BMP" or relative.stem not in MAP_ATLASES_2X:
            continue
        target2 = sidecars / relative.name
        if not rgb or "truecolor2" not in row:
            target2.unlink(missing_ok=True)
            continue
        source = (Path("hd2") / relative).with_suffix(".png")
        with Image.open(target) as current, Image.open(ROOT / source) as master:
            if (row["truecolor2"] != source.as_posix() or master.format != "PNG" or master.mode != "RGB"
                    or master.size != (2 * current.width, 2 * current.height)):
                raise ValueError(f"Invalid 2× bitmap for {target.name}")
            sidecars.mkdir(exist_ok=True)
            target2.unlink(missing_ok=True)
            master.save(target2, format="BMP")
    if sidecars.is_dir() and not any(sidecars.iterdir()):
        sidecars.rmdir()


def install(game: Path, executable: str, *, rgb: bool) -> None:
    hd = executable in HD_EXECUTABLES
    title = "Holiday Island HD" if hd else "Holiday Island"
    (game / "README.TXT").write_text(
        f"{title}\n\n"
        f"Starten Sie {executable} in diesem Ordner und wählen Sie Deutsch.\n"
        f"Mit {executable} /de starten Sie direkt auf Deutsch.\n\n"
        f"Run {executable} from this folder and choose English.\n"
        f"Use {executable} /en to start directly in English.\n\n"
        "https://maci0.github.io/holiday-free-data/browser/\n",
        encoding="cp1252", newline="\r\n",
    )
    german = game / "Deutsch"
    german.mkdir()
    catalog = json.loads((ROOT / "catalog.json").read_text())
    install_bitmaps(game, catalog, rgb=rgb)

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

    if hd:
        # The effects mixer still needs 8-bit samples.
        def voice(row: dict[str, str]) -> None:
            speech_audio(ROOT / row["source"], game / row["path"], hd=True)

        with ThreadPoolExecutor(max_workers=6) as workers:
            list(workers.map(voice, (row for row in catalog if row.get("source", "").startswith("speech/"))))
    for alias, original in SPEECH_ALIASES.items():
        shutil.copyfile(game / original.replace("SPRACHE", "SPRADEU"), game / alias.replace("SPRACHE", "SPRADEU"))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("executable", nargs="?", default="HOLIDAYHD.EXE",
                        choices=(*HD_EXECUTABLES, "HOLIDAY32.EXE"))
    parser.add_argument("profile", nargs="?", choices=("free", "rgb"))
    args = parser.parse_args()
    profile = args.profile or ("free" if args.executable == "HOLIDAY32.EXE" else "rgb")
    if profile == "rgb" and args.executable == "HOLIDAY32.EXE":
        parser.error("The rgb profile requires an HD executable.")
    install(args.game, args.executable, rgb=profile == "rgb")
