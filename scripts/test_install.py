"""Check the bitmap profiles against the catalog and shipped assets."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from hd import ROOT, install
from original_text import import_language, rows


class InstallTest(unittest.TestCase):
    def test_original_text_keeps_free_data_and_validates_layout(self) -> None:
        with TemporaryDirectory() as temp:
            game = Path(temp) / "game"
            original = Path(temp) / "retail"
            shutil.copytree(ROOT / "pack/TEXTE", game / "TEXTE")
            shutil.copytree(ROOT / "pack/TEXTE", original / "TexTe")
            (game / "DATA").mkdir()
            for name in ("FONTDAT1.DAT", "FONTDAT2.DAT"):
                shutil.copyfile(ROOT / "pack/DATA" / name, game / "DATA" / name)

            def table(name: str) -> Path:
                return original / "TexTe" / (name + ".TXT")

            def write(name: str, content: list[bytes]) -> None:
                table(name).write_bytes(b"\r\n".join(content) + b"\r\n")

            common = rows(table("SONSTIGE"))
            common[1] = b"20"
            common[2:50:2] = [b"_TXTslot_"] * 24
            common[50] = b"___Hints___"
            write("SONSTIGE", common)
            names = rows(table("NAMEN"))
            names[2] = "Jörg".encode("cp1252")
            write("NAMEN", names)
            errors = rows(table("FEHLER"))
            errors[0] = b" 1 " + b"Long message " * 4
            write("FEHLER", errors)
            news = rows(table("NACHRICH"))
            news[1] = b"Different bulletin*"
            write("NACHRICH", news)

            import_language(game, original, english=False, bilingual=False)
            for name, index in (("SONSTIGE", 1), ("FEHLER", 0), ("NACHRICH", 1)):
                self.assertEqual(rows(game / "TEXTE" / (name + ".TXT"))[index],
                                 rows(ROOT / "pack/TEXTE" / (name + ".TXT"))[index])
            self.assertEqual(rows(game / "TEXTE/NAMEN.TXT"), names)

            write("FEHLER", errors[:-1])
            with self.assertRaisesRegex(ValueError, "expected at least 31 text rows"):
                import_language(game, original, english=False, bilingual=False)

    def test_bilingual_bitmap_profiles(self) -> None:
        catalog = json.loads((ROOT / "catalog.json").read_text())
        masters = [row for row in catalog if "truecolor" in row]
        self.assertTrue(masters)
        for executable, rgb in (("HOLIDAY32.EXE", False), ("HOLIDAY32HD.EXE", False),
                                ("HOLIDAYHD.EXE", True), ("HOLIDAY32HD.EXE", True),
                                ("HOLIDAY32MP.EXE", False), ("HOLIDAY32MP.EXE", True)):
            with self.subTest(executable=executable, rgb=rgb), TemporaryDirectory() as temp:
                game = Path(temp)
                shutil.copytree(ROOT / "pack", game, dirs_exist_ok=True)
                shutil.copytree(ROOT / "english-overlay", game, dirs_exist_ok=True)
                with patch("hd.speech_audio") as transcode:
                    install(game, executable, rgb=rgb)
                    self.assertEqual(transcode.called, executable != "HOLIDAY32.EXE")
                for row in masters:
                    bitmap = game / row["path"]
                    data = bitmap.read_bytes()
                    self.assertEqual(int.from_bytes(data[28:30], "little"), 24 if rgb else 8, bitmap)
                    if rgb:
                        with Image.open(bitmap) as installed, Image.open(ROOT / row["truecolor"]) as master:
                            self.assertEqual(installed.tobytes(), master.tobytes(), bitmap)
                    else:
                        original = ROOT / "english-overlay" / row["path"]
                        if not original.exists():
                            original = ROOT / "pack" / row["path"]
                        self.assertEqual(data, original.read_bytes(), bitmap)
                self.assertIn(f"{executable} /de", (game / "README.TXT").read_text(encoding="cp1252"))
                self.assertEqual((game / "Deutsch/credits.bmp").read_bytes(),
                                 (game / "GRAFIK/CREDITS.BMP").read_bytes())


if __name__ == "__main__":
    unittest.main()
