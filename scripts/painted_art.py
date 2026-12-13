"""Fit reviewed paintings to individual native uses."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

# The coordinates are focal points in the painting, as fractions of its dimensions.
SCENES: dict[str, tuple[str, float, float]] = {
    "EXPLOS": ("gas-explosion", .49, .61),
    "ARBFAUL": ("work-stoppage", .61, .58),
    "URLAUBER": ("guest-arrivals", .5, .50),
}


NEWS_SCENES = {
    "NHFLUG1": ("news-hangar-airfield", .5, .5),
    "NHFLUG2": ("news-regional-airport", .5, .5),
    "NHFLUG3": ("news-island-airport-hub", .5, .5),
    "NHFLUG4": ("news-overseas-airport", .5, .5),
    "NHVILLA1": ("news-pier-kiosk-east", .5, .5),
    "NHVILLA": ("news-garden-inn-east", .5, .5),
    "NHHOTEL4": ("news-market-hall-west", .5, .5),
    "NHZOO": ("news-reef-pool-port", .5, .5),
    "NHHOTEL2": ("news-sun-court-north", .5, .5),
    "NHCLUB2": ("news-dune-cafe-port", .5, .5),
    "NHBIGSTO": ("news-tour-office-port", .5, .5),
    "NHHOTEL1": ("news-boat-house-north", .5, .5),
    "NHCLUB1": ("news-garden-inn-port", .5, .5),
    "NHHAFEN2": ("news-market-hall-hill", .5, .5),
    "NHHOTEL3": ("news-sun-court-west", .5, .5),
    "NHHAFEN1": ("news-tour-office-hill", .5, .5),
    "NHWASSER": ("news-harbor-boathouse", .5, .5),
    "NHGOURME": ("news-west-shipyard", .5, .5),
    "NHCASINO": ("island-casino", .5, .5),
    "GELD": ("island-accounts", .5, .6),
    "MSBIKINI": ("seaside-pageant", .5, .55),
    "POOLUNF": ("pool-emergency", .5, .55),
    "RUFDOOF": ("resort-criticism", .5, .54),
    "SABAU": ("construction-bribery", .5, .55),
    "SABAUSZ": ("construction-stoppage", .5, .55),
    "SABOMB": ("security-cordon", .5, .55),
    "SAGELDWE": ("departing-suspect", .5, .55),
    "SARUF": ("hotel-investigation", .5, .55),
    "SARUFGW": ("public-statement", .5, .55),
    "SASTINK": ("hotel-cleanup", .5, .55),
    "SASTRASS": ("road-reopening", .5, .58),
    "SPPLEI": ("resort-closure", .5, .55),
    "SPVERK": ("resort-sale", .5, .60),
    "STINK": ("hotel-disturbance", .5, .55),
    "STRKAPUT": ("damaged-footbridge", .5, .57),
    "HAI": ("shark-sighting", .56, .58),
    "SAHAI": ("closed-shark-beach", .5, .55),
    "SARATTE": ("resort-rats", .52, .62),
    "SCFLUGAB": ("airport-landslide", .51, .58),
    "SAPIRANH": ("lagoon-piranhas", .51, .55),
    "STURM": ("coastal-storm", .5, .55),
    "OELPEST": ("oil-spill", .53, .60),
    "SAOELAUF": ("runway-cleanup", .53, .60),
    "SURFWM": ("windsurf-finals", .55, .52),
    "ERDBEBEN": ("earthquake", .52, .57),
    "TENNIS": ("tennis-final", .5, .56),
}
# The source panels show the announcement model, rigging, and finished landmark.
LANDMARKS = {
    "OSTER": "moai",
    "STONE": "stone-circle",
    "EIFEL": "lattice-tower",
    "FREI": "liberty-statue",
    "SCHIEF": "leaning-tower",
    "SPHINX": "sphinx",
    "PYRAMI": "pyramid",
    "BRANDEN": "brandenburg-gate",
    "BIGBEN": "clock-tower",
}
LANDMARK_PANELS = {
    stem + suffix: (filename, panel)
    for stem, filename in LANDMARKS.items()
    for suffix, panel in (("V", 0), ("", 2), ("N", 1))
}
SCENES.update(NEWS_SCENES)


INCIDENT_PANELS = {
    "PIRANIA": ("lagoon-piranhas", .51, .55),
    "PIRANIGW": ("lagoon-piranhas", .34, .43),
    "PIRANISZ": ("lagoon-piranhas", .66, .65),
    "SABAUGW": ("construction-bribery", .45, .63),
    "SABOMBGW": ("security-cordon", .36, .63),
    "SABOMBSZ": ("security-cordon", .68, .55),
    "SAGEGLUE": ("construction-bribery", .62, .52),
    "SAGEHEIM": ("departing-suspect", .54, .56),
    "SAHAIGW": ("shark-sighting", .36, .6),
    "SAHAISZ": ("closed-shark-beach", .68, .55),
    "SAHAITAU": ("closed-shark-beach", .52, .53),
    "SAPIRAGW": ("lagoon-piranhas", .27, .55),
    "SAPIRASZ": ("lagoon-piranhas", .72, .54),
    "SARUFSZ": ("resort-criticism", .52, .55),
    "SASABTYP": ("hotel-investigation", .64, .60),
    "SASPRENG": ("construction-stoppage", .59, .57),
    "SASTURM": ("damaged-footbridge", .53, .56),
    "SCHAITAU": ("closed-shark-beach", .29, .53),
    "SCHAIVOR": ("shark-sighting", .67, .57),
    "SCPIRANH": ("lagoon-piranhas", .58, .71),
    "SCRATTE": ("resort-rats", .52, .62),
    "SCSABTYP": ("departing-suspect", .66, .56),
    "SCSPRENG": ("gas-explosion", .49, .61),
    "SCSTINK": ("hotel-disturbance", .50, .55),
    "SCSTURM": ("coastal-storm", .50, .55),
}
SCENES.update(INCIDENT_PANELS)

ADDITIONAL_LANDMARK_PANELS = {
    "PYARAMI": LANDMARK_PANELS["PYRAMI"],
    "PYARAMIN": LANDMARK_PANELS["PYRAMIN"],
    "PYARAMIV": LANDMARK_PANELS["PYRAMIV"],
    "SCEIFFEL": LANDMARK_PANELS["EIFEL"],
    "SCFREI": LANDMARK_PANELS["FREI"],
}
CAMERA_MARKS = {"KAMERA2": "", "KAMERA2A": "?", "KAMERA2B": "!"}
ADDITIONAL_LANDMARK_PANELS.update(dict.fromkeys(CAMERA_MARKS, ("moai", 2)))
LANDMARK_PANELS.update(ADDITIONAL_LANDMARK_PANELS)

ILLUSTRATED_PANELS = dict.fromkeys(INCIDENT_PANELS, 8) | dict.fromkeys(ADDITIONAL_LANDMARK_PANELS, 5)

# SCHLUSS selects a separate movie for each challenge and game outcome.
ENDING_SCENES = {
    "abende": "closing-ferry",
    "abrente": "harbor-retirement",
    "abgeld": "pier-trade",
    "ableute": "guest-book",
    "abking": "island-crown",
    "abluxus": "reef-view",
    "aboeko": "still-lagoon",
    "absurfer": "west-wind",
    "abpleite": "resort-bankruptcy",
    "abfries": "headland-light",
    "abcamper": "dune-camp",
    "abbbonly": "pier-cafe",
    "abprwund": "word-travels",
    "abhurry": "turning-tide",
    "abchalle": "far-shore",
}
SCENES.update({name.upper(): (filename, .5, .55) for name, filename in ENDING_SCENES.items()})

START_BACKDROPS = {"START1", "STARTSZE", "STARTSZ1"}

QUADRANTS = {"iso-hotel":(0,0), "iso-harbor":(1,0), "iso-airfield":(0,1), "iso-villas":(1,1)}


def start_backdrop(size: tuple[int, int], source: Image.Image) -> Image.Image:
    width, height = size
    panel = (47, 49, 55)
    banner_height = 169
    screen = Image.new("RGB", size, panel)
    banner = ImageOps.fit(source, (width, banner_height), Image.Resampling.LANCZOS,
                          centering=(.5, .42))
    shade = Image.new("L", banner.size)
    shade.putdata([
        min(255, max(12, 159 - x // 2, (y - 139) * 7))
        for y in range(banner_height) for x in range(width)
    ])
    screen.paste(banner, (0, 0))
    screen.paste(panel, (0, 0, width, banner_height), shade)
    draw = ImageDraw.Draw(screen)
    draw.line((0, 167, width - 1, 167), fill="#1d2730")
    draw.line((0, 168, width - 1, 168), fill="#c09a5e")
    for side in (-1, 1):
        draw.line((width//2+side*9, 164, width//2+side*65, 164), fill="#e0bd7b")
    draw.polygon([(width//2+x, 164+y) for x, y in ((-5,0),(0,-4),(5,0),(0,4))], fill="#ffdf9b")
    draw.line((16, 213, width - 17, 213), fill="#6a6d75")
    draw.rectangle((0, 301, width - 1, height - 1), fill="#34363c")
    draw.line((0, 301, width - 1, 301), fill="#6a6d75")
    return screen


def painting(name: str, size: tuple[int, int], art: Path) -> tuple[Image.Image, Path] | None:
    if name == "PAUSE1":
        path = art / "still-lagoon.webp"
        with Image.open(path) as source:
            image = ImageOps.fit(source.convert("RGB"), size, Image.Resampling.LANCZOS)
        image = ImageEnhance.Brightness(image).enhance(.55)
        draw = ImageDraw.Draw(image)
        # PAUSE displays the leftmost 350 pixels and resumes when the image is clicked.
        draw.rectangle((0, 0, 349, 209), outline="#a58c5d")
        draw.ellipse((141, 71, 209, 139), fill="#203743", outline="#dfbd83", width=2)
        draw.polygon(((167, 88), (167, 122), (193, 105)), fill="#fff1cb")
        return image, path
    if name in START_BACKDROPS:
        path = art / "resort-bay.webp"
        with Image.open(path) as source:
            return start_backdrop(size, source.convert("RGB")), path
    landmark = LANDMARK_PANELS.get(name)
    if landmark is not None:
        filename, panel = landmark
        path = art / (filename + ".webp")
        with Image.open(path) as source:
            left = round(source.width * panel / 3) + 3
            right = round(source.width * (panel + 1) / 3) - 3
            tile = source.crop((left, 0, right, source.height)).convert("RGB")
        image = ImageOps.fit(tile, size, Image.Resampling.LANCZOS)
        if mark := CAMERA_MARKS.get(name):
            width, height = size
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", height * 2 // 3)
            ImageDraw.Draw(image).text((width * 3 // 4, height // 2), mark, anchor="mm",
                                       font=font, fill="#ffcf56", stroke_width=width // 55, stroke_fill="#432529")
        return image, path

    scene = SCENES.get(name)
    if name.startswith(("BCK","TIT")):
        scene = ("airstrip", .88, .43)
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
        if name in INCIDENT_PANELS:
            w, h = image.size
            left, top = round(w * .20 * x), round(h * .20 * y)
            image = image.crop((left, top, left + round(w * .80), top + round(h * .80)))
        im = ImageOps.fit(image, size, Image.Resampling.LANCZOS, centering=(x, y))
    if name.startswith("TIT"):
        im = ImageEnhance.Brightness(im).enhance(.57)
    return im,path
