"""Size dining and shop cutouts for construction menus and map sprites."""
from pathlib import Path

from PIL import Image, ImageOps

from art_export import save_gallery

DINING_SLOTS = {3: 0, 4: 1, 5: 2, 19: 3, 20: 4, 25: 5, 61: 9, 71: 13}
DINING_TERRACES = (25, 61)
SHOP_SLOTS = {21: 14, 22: 16, 57: 17, 59: 18, 63: 20}
COMMERCIAL_ATLAS_HEIGHT = 1152


def commercial_position(kind: int, frame: int) -> tuple[int, int]:
    slot = (DINING_SLOTS | SHOP_SLOTS)[kind] + frame
    return slot % 3 * 128, 640 + slot // 3 * 64


def sized_cutouts(master: Image.Image, slots: dict[int, int], large_kinds: tuple[int, ...],
                  columns: int) -> dict[int, Image.Image]:
    artwork = {}
    width, height = master.width // columns, master.height // 2
    for index, kind in enumerate(slots):
        x, y = index % columns * width, index // columns * height
        cutout = master.crop((x, y, x+width, y+height))
        bounds = cutout.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
        assert bounds is not None, kind
        large = kind in large_kinds
        canvas = Image.new("RGBA", (128, 64) if large else (64, 32))
        sprite = ImageOps.contain(cutout.crop(bounds), (105, 58) if large else (56, 30),
                                  Image.Resampling.LANCZOS)
        canvas.alpha_composite(sprite, ((canvas.width-sprite.width)//2, canvas.height-sprite.height-1))
        artwork[kind] = canvas
    return artwork


def commercial_artwork(art: Path) -> dict[int, Image.Image]:
    with Image.open(art / "dining-facilities.webp") as source:
        dining = source.convert("RGBA")
    with Image.open(art / "shop-facilities.webp") as source:
        shops = source.convert("RGBA")
    width = max(dining.width, shops.width)
    gallery = Image.new("RGBA", (width, dining.height + shops.height))
    gallery.alpha_composite(dining, ((width-dining.width)//2, 0))
    gallery.alpha_composite(shops, ((width-shops.width)//2, dining.height))
    save_gallery(gallery, art / "commercial-buildings.webp")
    return sized_cutouts(dining, DINING_SLOTS, DINING_TERRACES, 4) | sized_cutouts(shops, SHOP_SLOTS, (63,), 3)
