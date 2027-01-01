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
HD_EXECUTABLE = "HOLIDAYPLUS.EXE"
# The original game never shipped these six in German; titles stay English, the rest is our translation.
CHALLENGES = [
    "North Indies", "Verbinden Sie die Inseln Mali, Tosh, Sly und Robbie zu einer großen Insel.",
    "Campers Dream", "Locken Sie 5000 Camper nach Holiday Island. Sie haben 15 Jahre Zeit.",
    "B & B Only", "Zeigen Sie ohne Hotels, wie weit Sie in 25 Jahren kommen.",
    "PR Wonder", "Sie besitzen alle Weltwunder. Sie haben 30 Jahre Zeit, sie zu bauen und zu mindestens 80 % auszulasten.",
    "Hurry Up", "Kurzes Spiel: Alle Gebäude sind verfügbar. Verdienen Sie in 5 Jahren so viel Geld wie möglich.",
    "Challenge", "Nur für Profis: Holen Sie sich in 30 Jahren auf jeder der fünf Inseln den größten Teil der Urlauber.",
]
CHALLENGE_NAMES = ["North Indies", "Campers Dream", "B&B Only", "PR Wonder", "Hurry Up", "Challenge"]
CHALLENGE_WINS = [
    "Sie haben die Inseln Mali, Tosh, Sly und Robbie erfolgreich vereint.",
    "Die Camper sind von Ihrer Insel begeistert und Ihr Geldbeutel von den Campern.",
    "Auch ohne riesige Hotels kann Tourismus ein einträgliches Geschäft sein.",
    "Eine bekannte Marketing-Zeitschrift kürt Sie zum PR- und Marketing-Ass des Jahres.",
    "Und damit ist das Spiel zu Ende.",
    "Sie haben das schwierigste Szenarium von allen gemeistert!",
]
CHALLENGE_LOSSES = [
    "Die Einwohner von Mali, Tosh, Sly und Robbie holen sich beim Besuch der Nachbarn noch immer nasse Füße.",
    "Das Campinggeschäft hat die Erwartungen nicht erfüllt.",
    "Sie sind leider Pleite gegangen.",
    "Leider kamen nicht genug Besucher zu Ihren weltberühmten Attraktionen.",
    "Sie sind leider Pleite gegangen.",
    "Trösten Sie sich: Das war das schwierigste Szenarium, das uns eingefallen ist.",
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
    (game / "README.TXT").write_text(
        "Holiday Island HD\n\n"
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
            hints = next(i for i, row in enumerate(rows) if row.strip().startswith("___"))
            rows[hints:hints] = ["_TXTLoeschen_", "Löschen"]
        elif path.stem == "SCHLUSS":
            rows[21:21] = CHALLENGE_LOSSES
            rows[13:13] = CHALLENGE_WINS
        if path.stem in {"SZENARIO", "SONSTIGE", "SCHLUSS"}:
            english = game / "UPGRADE" / path.name.lower()
            if len(rows) != len(english.read_bytes().splitlines()):
                raise ValueError(f"Language table length mismatch in {path.name}")
        (german / path.name).write_text("\n".join(rows) + "\n", encoding="cp1252", newline="\r\n")
    (german / "highsco2.txt").write_text("\n".join(CHALLENGE_NAMES) + "\n", encoding="cp1252", newline="\r\n")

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
    parser.add_argument("executable", nargs="?", default=HD_EXECUTABLE, choices=(HD_EXECUTABLE,))
    parser.add_argument("profile", nargs="?", default="rgb", choices=("free", "rgb"))
    args = parser.parse_args()
    install(args.game, args.executable, rgb=args.profile == "rgb")
