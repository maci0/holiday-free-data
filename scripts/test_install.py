"""Check the bitmap profiles against the catalog and shipped assets."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from hd import ROOT, install


class InstallTest(unittest.TestCase):
    def test_bilingual_bitmap_profiles(self) -> None:
        catalog = json.loads((ROOT / "catalog.json").read_text())
        masters = [row for row in catalog if "truecolor" in row]
        self.assertTrue(masters)
        for executable, rgb in (("HOLIDAY32.EXE", False), ("HOLIDAY32HD.EXE", False),
                                ("HOLIDAYHD.EXE", True), ("HOLIDAY32HD.EXE", True)):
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
