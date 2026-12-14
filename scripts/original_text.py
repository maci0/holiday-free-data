"""Import compatible original CP1252 text into a staged installation."""

import os
from pathlib import Path
import sys


WIDTHS = {
    "AUKTION": {0: 92, 1: 92, 2: 92, 3: 128, 4: 60, 5: 128, 6: 128, 7: 128, 8: 128, 11: 92},
    "HIGHSCOR": {1: 92, 2: 92},
    "START": {5: 118, 6: 99, 7: 99, 8: 99, 9: 85, 10: 52, 11: 60,
              12: 85, 13: 52, 14: 60, 15: 85, 16: 52, 17: 60},
    "UMENU": {2: 64, 3: 76, 4: 70, 6: 52, 7: 44, 9: 76, 10: 76},
}


def files(directory: Path) -> dict[str, Path]:
    entries: dict[str, Path] = {}
    for path in directory.iterdir():
        name = path.name.upper()
        if name in entries:
            raise ValueError(f"Ambiguous file name in {directory}: {name}")
        entries[name] = path
    return entries


def rows(path: Path) -> list[bytes]:
    return path.read_bytes().replace(b"\r\n", b"\n").removesuffix(b"\n").split(b"\n")


def checked(path: Path, count: int, source: list[bytes]) -> None:
    if len(source) < count:
        raise ValueError(f"{path}: expected at least {count} text rows, found {len(source)}")
    for index, line in enumerate(source[:count], 1):
        if len(line) > 255 or any(byte < 32 or byte == 127 for byte in line):
            raise ValueError(f"{path}:{index}: invalid Pascal text row")
        try:
            line.decode("cp1252")
        except UnicodeDecodeError as error:
            raise ValueError(f"{path}:{index}: invalid Windows-1252 text") from error


def import_language(game: Path, source_root: Path, *, english: bool, bilingual: bool) -> None:
    source_dirs = files(source_root)
    original = files(source_dirs["TEXTE"])
    if english:
        upgrade = files(source_dirs["UPGRADE"])
        for name in ("SCHLUSS.TXT", "SONSTIGE.TXT", "SZENARIO.TXT"):
            original[name] = upgrade[name]
    titles = game / ("Deutsch" if bilingual and not english else "TEXTE")
    glyphs = [int(word) for word in (game / "DATA/FONTDAT1.DAT").read_text().split()]
    advances = [int(word) for word in (game / "DATA/FONTDAT2.DAT").read_text().split()]

    def width(line: bytes) -> int:
        return sum(advances[byte] for byte in line)

    imported = retained = 0
    for name, target in files(titles).items():
        if target.suffix.upper() != ".TXT" or name == "HIGHSCO2.TXT":
            continue
        stem = target.stem.upper()
        source = original[name]
        free = rows(target)
        retail = rows(source)
        count = len(free)
        if stem == "NAMEN":
            while retail and not retail[-1]:
                retail.pop()
            checked(source, 9, retail)
            if len(retail) > 52 or any(not line or len(line) > 12 for line in retail):
                raise ValueError(f"{source}: invalid list of player names")
            checked(source, len(retail), retail)
            merged = retail + [b""]
            imported += len(retail)
        else:
            if stem == "OPTIONEN":
                count = 26
            elif bilingual and not english:
                count -= {"SCHLUSS": 12, "SONSTIGE": 2, "SZENARIO": 12}.get(stem, 0)
            checked(source, count, retail)
            retail = retail[:count]
            candidates = dict(enumerate(retail))
            if stem == "BAUMENU":
                del candidates[8]  # The unused retail slot is a placeholder.
            elif stem == "FEHLER":
                for index, line in enumerate(retail, 1):
                    if line[:3] not in (f"{index:2d} ".encode(), f"{index:<2d} ".encode()):
                        raise ValueError(f"{source}:{index}: wrong status index")
            elif stem == "HAUSNAME":
                if not all(retail) or [i for i, line in enumerate(retail) if line.startswith(b"***")] != [127, 255]:
                    raise ValueError(f"{source}: misplaced building-name delimiters")
                candidates = {i: line for i, line in candidates.items() if i not in (127, 255)}
            elif stem == "NACHRICH":
                if not all(line.rstrip().endswith(b"*") for line in retail[1:]):
                    raise ValueError(f"{source}: missing news template delimiter")
                candidates = {0: retail[0]}
            elif stem == "SABOTAGE":
                # Some replacement actions describe different effects or targets.
                candidates = {i: retail[i] for i in (0, 1, 2, 14, 26, 38, 44, 50)}
            elif stem == "SCHLUSS":
                candidates = dict(enumerate(retail[:5])) | dict(enumerate(retail[-11:], len(free) - 11))
            elif stem == "SONSTIGE":
                retail_pairs = 25 if english else 24
                marker = 2 + retail_pairs * 2
                if (not retail[1].strip().isdigit() or
                    not all(line.startswith(b"_TXT") for line in retail[2:marker:2]) or
                    not retail[marker].strip().startswith(b"___")):
                    raise ValueError(f"{source}: misplaced common text fields")
                candidates = {2 * i + 3: line for i, line in enumerate(retail[3:marker:2])}
                hint_offset = marker + (2 if bilingual and not english else 0)
                candidates.update(enumerate(retail[marker + 1:], hint_offset + 1))
            elif stem == "START":
                for index in (1, 20):
                    del candidates[index]
            elif stem == "SZENARIO":
                candidates = {12: retail[12]}
            elif stem == "HIGHSCOR":
                candidates = {i: line for i, line in candidates.items() if not 4 <= i < 10}

            merged = free.copy()
            for index, line in candidates.items():
                limit = WIDTHS.get(stem, {}).get(index)
                rendered = line
                if stem == "FEHLER":
                    limit, rendered = 200, line[3:]
                elif stem == "HAUSNAME":
                    limit = 125 if index < 127 else 175
                elif stem == "SABOTAGE" and index >= 2:
                    limit = 99
                elif stem == "SONSTIGE" and index in (9, 11, 17, 19, 21, 23, 51):
                    limit = 72
                elif stem == "SONSTIGE" and index >= (53 if bilingual or english else 51) and len(line) > 30:
                    limit = 0
                if (not line and free[index]) or (limit is not None and width(rendered) > limit) or any(
                    not glyphs[byte] and byte not in b" _" for byte in rendered
                ):
                    retained += 1
                    continue
                merged[index] = line
                imported += 1

            if stem == "UMENU" and (
                width(merged[2] + b"_%") > 82 or
                width(merged[3] + b"_%" + merged[4] + b"_" + merged[7]) > 127
            ):
                for index in (2, 3, 4, 7):
                    if merged[index] != free[index]:
                        imported -= 1
                        retained += 1
                        merged[index] = free[index]

        data = b"\r\n".join(merged) + b"\r\n"
        target.write_bytes(data)
        if english and stem in {"SCHLUSS", "SONSTIGE", "SZENARIO"}:
            (game / "UPGRADE" / target.name.lower()).write_bytes(data)
    language = "English" if english else "German"
    print(f"Imported {imported} {language} text rows; kept {retained} free rows for layout or glyph compatibility.")


if __name__ == "__main__":
    game = Path(sys.argv[1])
    edition = sys.argv[2]
    try:
        for english, variable in ((False, "HOLIDAY_TEXT_DE"), (True, "HOLIDAY_TEXT_EN")):
            if (source_path := os.environ.get(variable)) and edition != ("german" if english else "english"):
                import_language(game, Path(source_path), english=english,
                                bilingual=edition in {"classic32", "hd", "hd32", "mp32"})
    except KeyError as error:
        sys.exit(f"Cannot import local original text from {source_path}: missing {error.args[0]}")
    except (OSError, ValueError) as error:
        sys.exit(f"Cannot import local original text from {source_path}: {error}")
