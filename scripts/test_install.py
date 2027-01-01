"""Check the bitmap profiles against the catalog and shipped assets."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from hd import ROOT, install, install_bitmaps
from original_text import import_language, rows


class InstallTest(unittest.TestCase):
    def test_import_replaces_bulletins_and_recordings(self) -> None:
        with TemporaryDirectory() as temp:
            game = Path(temp) / "game"
            original = Path(temp) / "original"
            shutil.copytree(ROOT / "pack/TEXTE", game / "TEXTE")
            (original / "TexTe").mkdir(parents=True)
            free = ROOT / "pack/SPRADEU1"
            (game / "SPRADEU1").mkdir()
            for name in ("zum1.wav", "zum2.wav"):
                shutil.copyfile(free / name, game / "SPRADEU1" / name)
            news = [b"Nachrichten", *[f"Insel: Meldung {row}.*".encode() for row in range(270)]]
            table = original / "TexTe/Nachrich.txt"

            def write(content: list[bytes]) -> None:
                table.write_bytes(b"\r\n".join(content) + b"\r\n")

            # The original table pads some rows after the asterisk and ends with a blank row.
            write([news[0], news[1] + b"  ", *news[2:], b""])
            import_language(game, original, english=False, bilingual=False)
            self.assertEqual(rows(game / "TEXTE/NACHRICH.TXT"), news)
            self.assertEqual((game / "SPRADEU1/zum1.wav").read_bytes(), (free / "zum1.wav").read_bytes())

            (original / "Spradeu1").mkdir()
            shutil.copyfile(free / "zum3.wav", original / "Spradeu1/ZUM1.WAV")
            import_language(game, original, english=False, bilingual=False)
            self.assertEqual((game / "SPRADEU1/zum1.wav").read_bytes(), (free / "zum3.wav").read_bytes())
            self.assertEqual((game / "SPRADEU1/zum2.wav").read_bytes(), (free / "zum2.wav").read_bytes())
            for path in (ROOT / "pack/TEXTE").glob("*.TXT"):
                if path.name != "NACHRICH.TXT":
                    self.assertEqual((game / "TEXTE" / path.name).read_bytes(), path.read_bytes())

            (original / "Spradeu1/ZUM2.WAV").write_bytes(b"")
            import_language(game, original, english=False, bilingual=False)
            self.assertEqual((game / "SPRADEU1/zum2.wav").read_bytes(), (free / "zum2.wav").read_bytes())

            (original / "Spradeu1/ZUM2.WAV").write_bytes(b"not a recording")
            write([b"Other", *news[1:]])
            with self.assertRaisesRegex(ValueError, "not a complete WAV recording"):
                import_language(game, original, english=False, bilingual=False)
            self.assertEqual(rows(game / "TEXTE/NACHRICH.TXT"), news)
            write(news[:-1])
            with self.assertRaisesRegex(ValueError, "expected 271 text rows"):
                import_language(game, original, english=False, bilingual=False)
            write([*news[:-1], b"No delimiter"])
            with self.assertRaisesRegex(ValueError, "missing news template delimiter"):
                import_language(game, original, english=False, bilingual=False)

    def test_bilingual_bitmap_profiles(self) -> None:
        catalog = json.loads((ROOT / "catalog.json").read_text())
        masters = [row for row in catalog if "truecolor" in row]
        sidecars = {row["path"].split("/")[-1]: row["truecolor2"] for row in catalog if "truecolor2" in row}
        self.assertTrue(masters)
        self.assertTrue(sidecars)
        executable = "HOLIDAYPLUS.EXE"
        for rgb in (False, True):
            with self.subTest(rgb=rgb), TemporaryDirectory() as temp:
                game = Path(temp)
                shutil.copytree(ROOT / "pack", game, dirs_exist_ok=True)
                shutil.copytree(ROOT / "english-overlay", game, dirs_exist_ok=True)
                with patch("hd.speech_audio") as transcode:
                    install(game, executable, rgb=rgb)
                    self.assertTrue(transcode.called)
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
                doubled = game / "GRAFIK2"
                if rgb:
                    self.assertEqual({path.name for path in doubled.iterdir()}, sidecars.keys())
                    for name, source in sidecars.items():
                        self.assertEqual(int.from_bytes((doubled / name).read_bytes()[28:30], "little"), 24, name)
                        with Image.open(doubled / name) as installed, Image.open(ROOT / source) as master:
                            self.assertEqual(installed.size, master.size, name)
                            self.assertEqual(installed.tobytes(), master.tobytes(), name)
                else:
                    self.assertFalse(doubled.exists())
                self.assertIn(f"{executable} /de", (game / "README.TXT").read_text(encoding="cp1252"))
                self.assertEqual((game / "Deutsch/credits.bmp").read_bytes(),
                                 (game / "GRAFIK/CREDITS.BMP").read_bytes())

    def test_bitmap_profile_switch_removes_only_shipped_sidecars(self) -> None:
        catalog = json.loads((ROOT / "catalog.json").read_text())
        road = next(row for row in catalog if row["path"] == "GRAFIK/GFXGROUN.BMP")
        with TemporaryDirectory() as temp:
            game = Path(temp)
            bitmap = game / road["path"]
            bitmap.parent.mkdir()
            shutil.copyfile(ROOT / road["file"], bitmap)
            sidecar = game / "GRAFIK2/GFXGROUN.BMP"
            install_bitmaps(game, [road], rgb=True)
            self.assertTrue(sidecar.is_file())
            custom = sidecar.with_name("extra.dat")
            custom.write_bytes(b"custom")
            install_bitmaps(game, [{key: value for key, value in road.items() if key != "truecolor2"}], rgb=True)
            self.assertFalse(sidecar.exists())
            install_bitmaps(game, [road], rgb=True)
            self.assertTrue(sidecar.is_file())
            install_bitmaps(game, [road], rgb=False)
            self.assertEqual(bitmap.read_bytes(), (ROOT / road["file"]).read_bytes())
            self.assertFalse(sidecar.exists())
            self.assertEqual(custom.read_bytes(), b"custom")


if __name__ == "__main__":
    unittest.main()
