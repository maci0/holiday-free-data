"""Size original dining cutouts for construction menus and map sprites."""
from pathlib import Path

from PIL import Image, ImageOps

DINING_SLOTS = {3: 0, 4: 1, 5: 2, 19: 3, 20: 4, 25: 5, 61: 9, 71: 13}
DINING_TERRACES = (25, 61)
DINING_ATLAS_HEIGHT = 960


def dining_position(kind: int, frame: int) -> tuple[int, int]:
    slot = DINING_SLOTS[kind] + frame
    return slot % 3 * 128, 640 + slot // 3 * 64


def dining_artwork(art: Path) -> dict[int, Image.Image]:
    artwork = {}
    with Image.open(art / "dining-facilities.webp") as master:
        width, height = master.width // 4, master.height // 2
        for index, kind in enumerate(DINING_SLOTS):
            x, y = index % 4 * width, index // 4 * height
            cutout = master.crop((x, y, x+width, y+height)).convert("RGBA")
            bounds = cutout.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
            assert bounds is not None, kind
            large = kind in DINING_TERRACES
            canvas = Image.new("RGBA", (128, 64) if large else (64, 32))
            sprite = ImageOps.contain(cutout.crop(bounds), (105, 58) if large else (56, 30),
                                      Image.Resampling.LANCZOS)
            canvas.alpha_composite(sprite, ((canvas.width-sprite.width)//2, canvas.height-sprite.height-1))
            artwork[kind] = canvas
    return artwork
