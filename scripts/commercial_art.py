"""Size dining and shop cutouts for construction menus and map sprites."""
from pathlib import Path

from PIL import Image, ImageOps

from art_export import save_gallery

DINING_SLOTS = {3: 0, 4: 1, 5: 2, 19: 3, 20: 4, 25: 5, 61: 9, 71: 13}
DINING_TERRACES = (25, 61)
SHOP_SLOTS = {21: 14, 22: 16, 57: 17, 59: 18, 63: 20}
COMMERCIAL_ATLAS_HEIGHT = 1152
FULL_TILE_KINDS = (5, 19, 20, 57, 71)
FULL_TILE_HEIGHT = 64
FULL_TILE_LIFT = 32


def commercial_position(kind: int, frame: int) -> tuple[int, int]:
    slot = (DINING_SLOTS | SHOP_SLOTS)[kind] + frame
    return slot % 3 * 128, 640 + slot // 3 * 64


def fit_cutout(source: Image.Image, size: tuple[int, int], scale: int = 1) -> Image.Image:
    native = ImageOps.contain(source, size, Image.Resampling.LANCZOS)
    if scale == 1:
        return native
    return source.resize((native.width * scale, native.height * scale), Image.Resampling.LANCZOS)


def sized_cutouts(master: Image.Image, slots: dict[int, int], large_kinds: tuple[int, ...],
                  columns: int, *, scale: int = 1, full_tiles: tuple[int, ...] = ()) -> dict[int, Image.Image]:
    artwork = {}
    width, height = master.width // columns, master.height // 2
    for index, kind in enumerate(slots):
        x, y = index % columns * width, index // columns * height
        cutout = master.crop((x, y, x+width, y+height))
        bounds = cutout.getchannel("A").point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
        assert bounds is not None, kind
        large = kind in large_kinds
        full = kind in full_tiles
        if full:
            canvas = Image.new("RGBA", (64 * scale, FULL_TILE_HEIGHT * scale))
            sprite = fit_cutout(cutout.crop(bounds), (62, FULL_TILE_HEIGHT), scale)
        else:
            canvas = Image.new("RGBA", (128 * scale, 64 * scale) if large else (64 * scale, 32 * scale))
            sprite = fit_cutout(cutout.crop(bounds), (105, 58) if large else (56, 30), scale)
        left = 0 if full else (canvas.width - sprite.width) // (2 * scale) * scale
        padding = 0 if full else scale
        canvas.alpha_composite(sprite, (left, canvas.height - sprite.height - padding))
        artwork[kind] = canvas
    return artwork


def commercial_artwork(art: Path, *, scale: int = 1) -> dict[int, Image.Image]:
    with Image.open(art / "dining-facilities.webp") as source:
        dining = source.convert("RGBA")
    with Image.open(art / "shop-facilities.webp") as source:
        shops = source.convert("RGBA")
    if scale == 1:
        width = max(dining.width, shops.width)
        gallery = Image.new("RGBA", (width, dining.height + shops.height))
        gallery.alpha_composite(dining, ((width-dining.width)//2, 0))
        gallery.alpha_composite(shops, ((width-shops.width)//2, dining.height))
        save_gallery(gallery, art / "commercial-buildings.webp")
    return sized_cutouts(dining, DINING_SLOTS, DINING_TERRACES, 4, scale=scale, full_tiles=FULL_TILE_KINDS) | sized_cutouts(
        shops, SHOP_SLOTS, (63,), 3, scale=scale, full_tiles=FULL_TILE_KINDS
    )
