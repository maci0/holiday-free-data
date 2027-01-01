"""Copy the names, labels, messages and rules of the original game into data/ and the challenge saves.

Run it with the German disc and the English installation. Art, sound, music, layouts and news
bulletins are not read.
"""

import json
import re
import struct
from argparse import ArgumentParser
from pathlib import Path

from original_text import files, rows

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
# Rows the game reads from each table; the originals carry developer notes and blank rows after them.
TEXTS = {
    "AUKTION": 12, "AUSWAHL": 9, "BAUMENU": 24, "FEHLER": 31, "GELDMENU": 27, "HAUPTSCH": 14, "HAUSNAME": 256,
    "HIGHSCOR": 16, "INFOBOX": 81, "MODATYP": 16, "MONATE": 12, "NAMEN": 48, "OPTIONEN": 26, "SABOTAGE": 56,
    "SABOTEXT": 6, "SCHLUSS": 32, "SONSTIGE": 86, "START": 27, "SZENARIO": 13, "UEBERMAP": 2, "UMENU": 11, "WASNUN": 4,
}
UPGRADE_TEXTS = {"SCHLUSS": 44, "SONSTIGE": 88, "SZENARIO": 25, "HIGHSCO2": 6}
RULES = {"ABRECHNE": 84, "BAUMENU": 252, "BAUWAHR": 260, "COMPBAU": 13, "HAUSDATA": 127, "HAUSPREI": 127,
         "MAPERSTE": 67, "MODATYP": 57}
# Offsets from the accounting factors in a save, written by STATEIO and BAUMENU.
TERMS = (-1304, 272)  # influence radii, prices and loan terms, class mix, road and wear tables
BOUNDS = (0, 608)
PRICE_BOUNDS = (-484, 92)
MENU = (75_601, 12 + 1920 + 2 + 24 + 24)
AI_RULES = struct.pack("<14b", *(-1, -1, -1, 32, 32, 32, 32), *(-1, -1, -1, 33, 33, 33, 33))
FUNDS = (24_607, 96)  # eight balances, loans and loan charges, from the building message of the first event


def table(path: Path, count: int) -> list[str]:
    source = [row.decode("cp1252").replace("\0", "").rstrip("\r") for row in rows(path)]
    return (source + [""] * count)[:count]


def numbers(path: Path, count: int) -> list[str]:
    values = [re.match(r"[\s\d-]+", row) for row in table(path, count)]
    if not all(values):
        raise ValueError(f"{path}: expected a number in every row")
    return [" ".join(match[0].split()) for match in values if match]


def write(name: str, tables: dict[str, list[str]]) -> None:
    (DATA / name).write_text(json.dumps(tables, indent=1, ensure_ascii=False) + "\n")


def extract(german: Path, english: Path) -> None:
    german_files, english_files, upgrade = files(german / "TEXTE"), files(english / "TEXTE"), files(english / "UPGRADE")
    for name, source in (("text-german.json", german_files), ("text-english.json", english_files)):
        tables = {stem: table(source[f"{stem}.TXT"], count) for stem, count in TEXTS.items()}
        if source is english_files:
            tables |= {stem: table(upgrade[f"{stem}.TXT"], count) for stem, count in UPGRADE_TEXTS.items()}
        # One empty row ends the list of names.
        tables["NAMEN"] = [name for name in tables["NAMEN"] if name] + [""]
        write(name, tables)
    data = files(german / "DATA")
    rules = {stem: (numbers if stem in {"HAUSDATA", "HAUSPREI"} else table)(data[f"{stem}.DAT"], count)
             for stem, count in RULES.items()}
    rules["UPGRADE/HAUSPREI"] = numbers(upgrade["HAUSPREI.DAT"], 127)
    for stem in ("EREIGNIS", *(f"EREIGN{scenario}" for scenario in range(1, 13))):
        source = data.get(f"{stem}.DAT") or upgrade[f"{stem}.DAT"]
        rules[stem] = [row[:120] for row in table(source, 41)]
    write("rules.json", rules)


def anchor(save: bytes | bytearray, bounds: bytes) -> int:
    if save.count(bounds) != 1:
        raise ValueError("Expected one copy of the accounting bounds")
    return save.index(bounds)


def accounting(rules: list[str]) -> bytes:
    values = [[int(value) for value in row.split()] for row in rules[1:76:2]]
    return b"".join(struct.pack("<38i", *column) for column in zip(*values, strict=True))


def event_rows(save: bytes | bytearray, start: int) -> int:
    """Find the 52-byte event rows by their consecutive building messages, 67 to 84."""
    return next(at for at in range(start + 80_000, start + 99_000)
                if all(save[at + 52 * row] == 67 + row for row in range(18)))


def align_save(path: Path, source: Path, old: bytes, new: bytes) -> None:
    save, original = bytearray(path.read_bytes()), source.read_bytes()
    if save.count(new) == 1:
        return
    at, origin = anchor(save, old), anchor(original, new)
    for offset, size in (TERMS, BOUNDS, PRICE_BOUNDS, MENU):
        save[at + offset:at + offset + size] = original[origin + offset:origin + offset + size]
    for content in (save, original):
        if content.count(AI_RULES) != 1:
            raise ValueError(f"{path}: expected one copy of the rival rules")
    rules, rules_origin = save.index(AI_RULES) - 7, original.index(AI_RULES) - 7
    save[rules:rules + 91] = original[rules_origin:rules_origin + 91]
    funds, funds_origin = (event_rows(content, start) + FUNDS[0] for content, start in ((save, at), (original, origin)))
    save[funds:funds + FUNDS[1]] = original[funds_origin:funds_origin + FUNDS[1]]
    path.write_bytes(save)


def align_saves(german: Path, english: Path, old: bytes) -> None:
    new = accounting(json.loads((DATA / "rules.json").read_text())["ABRECHNE"])
    for edition, source in ((ROOT / "pack", german), (ROOT / "english-overlay", english)):
        directories = files(source)
        for folder in ("SZENARIO", "UPGRADE", "MAPS"):
            if not (edition / folder).is_dir():
                continue
            originals = files(directories[folder])
            for path in sorted((edition / folder).iterdir()):
                if path.suffix.lower() in {".his", ".map"}:
                    align_save(path, originals[path.name.upper()], old, new)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("german", type=Path)
    parser.add_argument("english", type=Path)
    args = parser.parse_args()
    previous = accounting((ROOT / "pack/DATA/ABRECHNE.DAT").read_text("cp1252").splitlines())
    extract(args.german, args.english)
    align_saves(args.german, args.english, previous)
