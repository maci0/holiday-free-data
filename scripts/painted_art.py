"""Fit reviewed paintings to individual native uses."""
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

# The coordinates are focal points in the painting, as fractions of its dimensions.
SCENES: dict[str, tuple[str, float, float]] = {
    "NHHAFEN1": ("iso-harbor", .35, .57),
    "NHHAFEN2": ("iso-harbor", .75, .52),
    "NHHOTEL1": ("iso-hotel", .35, .6),
    "NHHOTEL2": ("iso-hotel", .66, .53),
    "NHHOTEL3": ("iso-hotel", .5, .33),
    "NHHOTEL4": ("iso-hotel", .71, .35),
    "NHFLUG1": ("iso-airfield", .33, .45),
    "NHFLUG2": ("iso-airfield", .67, .54),
    "NHFLUG3": ("iso-airfield", .5, .62),
    "NHFLUG4": ("iso-airfield", .7, .4),
    "NHVILLA": ("iso-villas", .33, .45),
    "NHVILLA1": ("iso-villas", .67, .54),
    "NHWASSER": ("iso-harbor", .5, .62),
    "NHCLUB1": ("iso-villas", .35, .75),
    "NHCLUB2": ("iso-villas", .65, .7),
    "NHGOURME": ("iso-hotel", .7, .38),
    "NHCASINO": ("iso-hotel", .25, .55),
    "NHBIGSTO": ("iso-harbor", .26, .4),
    "NHZOO": ("iso-villas", .18, .65),
    "SURFWM": ("regatta", .55, .52),
    "URLAUBER": ("iso-harbor", .5, .55),
}


QUADRANTS = {"iso-hotel":(0,0), "iso-harbor":(1,0), "iso-airfield":(0,1), "iso-villas":(1,1)}


def painting(name: str, size: tuple[int, int], art: Path) -> tuple[Image.Image, Path] | None:
    scene = SCENES.get(name)
    if name.startswith(("BCK","TIT")):
        scene = ("airstrip", .55, .43)
    if not scene or min(size) < 64:
        return None
    filename,x,y = scene
    quadrant = QUADRANTS.get(filename)
    path = art / (("structures" if quadrant is not None else filename)+".webp")
    with Image.open(path) as source:
        image = source.convert("RGB")
        if quadrant is not None:
            w,h = image.width//2,image.height//2
            u,v = quadrant[0]*w,quadrant[1]*h
            trim_x,trim_y = max(1,w//65),max(1,h//65)
            image = image.crop((u+trim_x,v+trim_y,u+w-trim_x,v+h-trim_y))
        im = ImageOps.fit(image,size,Image.Resampling.LANCZOS,centering=(x,y))
    if name.startswith("TIT"):
        im = ImageEnhance.Brightness(im).enhance(.57)
    return im,path
