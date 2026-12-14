"""Fit reviewed paintings to individual native uses."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps

from control_art import surface
from main_toolbar import gradient, symbol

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


def start_backdrop(size: tuple[int, int], source: Image.Image, scenarios: bool) -> Image.Image:
    # The visible client is 500 pixels wide. START draws its first centered label at y=60.
    width, height = size
    scale = width // 504
    banner_height = 169 * scale
    screen = surface((width // scale, height // scale), scale)
    banner = ImageOps.fit(source, (width, banner_height), Image.Resampling.LANCZOS,
                          centering=(.5, .42))
    ramp = Image.linear_gradient("L")
    shade = ramp.transpose(Image.Transpose.ROTATE_90).resize(banner.size)
    shade = shade.point(lambda x: max(0, 185-x))
    bottom = ramp.resize(banner.size).point(lambda y: max(0, (y-200)*4))
    banner.paste("#082846", (0, 0, *banner.size), ImageChops.lighter(shade, bottom))
    screen.paste(banner)
    draw = ImageDraw.Draw(screen)
    for text, font, pt, x, y, color in (
        ("Holiday", "DejaVuSerif-BoldItalic.ttf", 29, 17, 38, "#fff7d6"),
        ("I S L A N D", "DejaVuSans-Bold.ttf", 12, 22, 55, "#ffce54"),
    ):
        face = ImageFont.truetype(font, pt * scale)
        draw.text((x*scale, y*scale), text, font=face, anchor="ls", fill=color,
                  stroke_width=scale, stroke_fill="#092a45")
    for y, color in ((167, "#0c2847"), (168, "#ffcb59"), (213, "#a29479"), (301, "#847562")):
        screen.paste(color, (0, y*scale, width, (y+1)*scale))
    screen.paste("#c8c4af", (0, 302*scale, width, height))
    for top, bottom in ((173, 209), (217, 299)):
        draw.rounded_rectangle((5*scale, top*scale, 494*scale, bottom*scale), radius=4*scale,
                               outline="#847562", width=scale, fill="#efe6d2")
        draw.line((9*scale, (top+1)*scale, 490*scale, (top+1)*scale), fill="#fff6e2", width=scale)
    # Selection changes the lettering from black to white without repainting the row.
    screen.paste("#687a74", (6*scale, (218 if scenarios else 239)*scale,
                            (494 if scenarios else 149)*scale, 298*scale))
    if scenarios:
        screen.paste("#29433f", (6*scale, 268*scale, 494*scale, 298*scale))
    else:
        screen.paste("#cbdecf", (6*scale, 218*scale, 149*scale, 239*scale))
    for x in (10,490):
        for y in (178,204,222,294):
            draw.ellipse(((x-1)*scale,(y-1)*scale,(x+1)*scale,(y+1)*scale), fill="#e3c795")
    for side in (-1, 1):
        draw.line(((250+side*10)*scale, 164*scale, (250+side*70)*scale, 164*scale),
                  fill="#ffcb59", width=scale)
    compass = symbol("compass").resize((18*scale,18*scale),Image.Resampling.LANCZOS)
    screen.paste(compass,(241*scale,155*scale),compass)
    return screen


def painting(name: str, size: tuple[int, int], art: Path) -> tuple[Image.Image, Path] | None:
    if name == "PAUSE1":
        path = art / "still-lagoon.webp"
        with Image.open(path) as source:
            image = ImageOps.fit(source.convert("RGB"), size, Image.Resampling.LANCZOS)
        image = ImageEnhance.Brightness(image).enhance(.55)
        draw = ImageDraw.Draw(image)
        # PAUSE displays the leftmost 350 pixels and resumes when the image is clicked.
        s = size[0]//352
        draw.rectangle((0,0,350*s-1,210*s-1), outline="#fed27a", width=2*s)
        for radius, fill in ((38,"#04182b"),(36,"#f5aa35"),(34,"#fff9bc"),(32,"#086485"),(29,"#0e3055")):
            draw.ellipse(((175-radius)*s,(105-radius)*s,(175+radius)*s,(105+radius)*s),fill=fill)
        draw.polygon(((166*s,87*s),(166*s,123*s),(193*s,105*s)), fill="#fff3c7")
        return image, path
    if name in START_BACKDROPS:
        path = art / "resort-bay.webp"
        with Image.open(path) as source:
            return start_backdrop(size, source.convert("RGB"), name != "START1"), path
    landmark = LANDMARK_PANELS.get(name)
    if landmark is not None:
        filename, panel = landmark
        path = art / (filename + ".webp")
        with Image.open(path) as source:
            left = round(source.width * panel / 3) + 3
            right = round(source.width * (panel + 1) / 3) - 3
            tile = source.crop((left, 0, right, source.height)).convert("RGB")
        image = ImageOps.fit(tile, size, Image.Resampling.LANCZOS)
        if name in CAMERA_MARKS:
            width, height = size
            s = width//128
            draw = ImageDraw.Draw(image)
            for x,dx in ((5,1),(122,-1)):
                for y,dy in ((5,1),(119,-1)):
                    draw.line(((x+dx*13)*s,y*s,x*s,y*s,x*s,(y+dy*13)*s),fill="#fff6ce",width=2*s)
            badge = symbol("camera").resize((23*s,23*s),Image.Resampling.LANCZOS)
            image.paste(badge,(10*s,89*s),badge)
            if mark := CAMERA_MARKS[name]:
                for radius,color in ((25,"#06172a"),(23,"#ffd46b"),(21,"#0e355b")):
                    draw.ellipse(((95-radius)*s,(61-radius)*s,(95+radius)*s,(61+radius)*s),fill=color)
                font = ImageFont.truetype("DejaVuSans-Bold.ttf", 36*s)
                draw.text((95*s,60*s),mark,anchor="mm",font=font,fill="#ffdb74")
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
