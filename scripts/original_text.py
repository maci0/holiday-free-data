"""Import the original news bulletins and presenter recordings into a staged installation.

Names, labels, messages and rules in the pack already match the original game.
"""

import os
from pathlib import Path
import shutil
import sys
import wave

BULLETINS = 271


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


def bulletins(path: Path) -> list[bytes]:
    source = [line.rstrip() for line in rows(path)[:BULLETINS]]
    if len(source) < BULLETINS:
        raise ValueError(f"{path}: expected {BULLETINS} text rows, found {len(source)}")
    for index, line in enumerate(source, 1):
        if len(line) > 255 or any(byte < 32 or byte == 127 for byte in line):
            raise ValueError(f"{path}:{index}: invalid Pascal text row")
        try:
            line.decode("cp1252")
        except UnicodeDecodeError as error:
            raise ValueError(f"{path}:{index}: invalid Windows-1252 text") from error
        # The game reads each bulletin up to its asterisk.
        if index > 1 and not line.endswith(b"*"):
            raise ValueError(f"{path}:{index}: missing news template delimiter")
    return source


def import_language(game: Path, source_root: Path, *, english: bool, bilingual: bool) -> None:
    source_dirs = files(source_root)
    news = bulletins(files(source_dirs["TEXTE"])["NACHRICH.TXT"])
    bank = "SPRACHE" if english else "SPRADEU"
    recordings: list[tuple[Path, Path]] = []
    for presenter in (1, 2, 3):
        name = f"{bank}{presenter}"
        if name not in source_dirs:
            continue
        for stem, target in files(game / name).items():
            source = files(source_dirs[name]).get(stem)
            # Stripped-down copies of the game keep the names of removed recordings as empty files.
            if source is None or source.stat().st_size == 0:
                continue
            try:
                with wave.open(str(source), "rb") as audio:
                    if audio.getnframes() == 0:
                        raise ValueError(f"{source}: empty recording")
            except (EOFError, wave.Error) as error:
                raise ValueError(f"{source}: not a complete WAV recording") from error
            recordings.append((source, target))
    texts = game / ("Deutsch" if bilingual and not english else "TEXTE")
    files(texts)["NACHRICH.TXT"].write_bytes(b"\r\n".join(news) + b"\r\n")
    for source, target in recordings:
        shutil.copyfile(source, target)
    language = "English" if english else "German"
    print(f"Imported the original {language} bulletins and {len(recordings)} recordings.")
    if not recordings:
        print(f"{source_root} has no recordings in {bank}1 to {bank}3; the presenters keep reading the free bulletins.")


if __name__ == "__main__":
    game = Path(sys.argv[1])
    edition = sys.argv[2]
    try:
        for english, variable in ((False, "HOLIDAY_TEXT_DE"), (True, "HOLIDAY_TEXT_EN")):
            if (source_path := os.environ.get(variable)) and edition != ("german" if english else "english"):
                import_language(game, Path(source_path), english=english,
                                bilingual=edition == "plus")
    except KeyError as error:
        sys.exit(f"Cannot import the original news from {source_path}: missing {error.args[0]}")
    except (OSError, ValueError) as error:
        sys.exit(f"Cannot import the original news from {source_path}: {error}")
