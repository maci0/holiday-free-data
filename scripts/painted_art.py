"""Fit reviewed paintings to individual native uses."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from control_art import scaled_bounds, surface
from main_toolbar import symbol

# The coordinates are focal points in the painting, as fractions of its dimensions.
OTHER_NEWS_SCENES = {
    "EXPLOS": ("gas-explosion", .49, .61),
    "ARBFAUL": ("work-stoppage", .61, .58),
    "URLAUBER": ("guest-arrivals", .5, .50),
}


NEWS_SCENES = {
    "NHFLUG1": ("news-hangar-airfield", .5, .5),
    "NHFLUG2": ("news-regional-airport", .5, .5),
    "NHFLUG3": ("news-island-airport-hub", .5, .5),
    "NHFLUG4": ("news-overseas-airport", .5, .5),
    "NHVILLA1": ("news-mansion", .5, .5),
    "NHVILLA": ("news-white-villa", .5, .5),
    "NHHOTEL4": ("news-queens-resort", .5, .5),
    "NHZOO": ("island-zoo", .5, .5),
    "NHHOTEL2": ("news-kings-hotel", .5, .5),
    "NHCLUB2": ("news-canopy-club", .5, .5),
    "NHBIGSTO": ("news-shopping-centre", .5, .5),
    "NHHOTEL1": ("news-deco-grand", .5, .5),
    "NHCLUB1": ("news-marine-club", .5, .5),
    "NHHAFEN2": ("news-grand-port", .5, .5),
    "NHHOTEL3": ("news-paradise-hotel", .5, .5),
    "NHHAFEN1": ("news-ferry-terminal", .5, .5),
    "NHWASSER": ("news-water-park", .5, .5),
    "NHGOURME": ("island-restaurant", .5, .5),
    "NHCASINO": ("news-casino-pavilion", .5, .5),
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
    "SAHAI": ("reef-decoy", .5, .5),
    "SARATTE": ("resort-rats", .52, .62),
    "SCFLUGAB": ("airport-landslide", .51, .58),
    "SAPIRANH": ("lagoon-splash", .5, .5),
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
INCIDENT_PANELS = {
    "PIRANIA", "PIRANIGW", "PIRANISZ", "SABAUGW", "SABOMBGW", "SABOMBSZ",
    "SAGEGLUE", "SAGEHEIM", "SAHAIGW", "SAHAISZ", "SAHAITAU", "SAPIRAGW",
    "SAPIRASZ", "SARUFSZ", "SASABTYP", "SASPRENG", "SASTURM", "SCHAITAU",
    "SCHAIVOR", "SCPIRANH", "SCRATTE", "SCSABTYP", "SCSPRENG", "SCSTINK",
    "SCSTURM",
}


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

ILLUSTRATED_PANELS = NEWS_SCENES.keys() | OTHER_NEWS_SCENES.keys() | INCIDENT_PANELS | LANDMARK_PANELS.keys()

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
SCENES = OTHER_NEWS_SCENES | NEWS_SCENES | {
    name: (f"illustration-{name.lower()}", .5, .5) for name in INCIDENT_PANELS
} | {name.upper(): (filename, .5, .55) for name, filename in ENDING_SCENES.items()}

START_BACKDROPS = {"START1", "STARTSZE", "STARTSZ1"}
SPLASH_TITLES = {"TIT64X48", "TIT80X60", "TIT10X76", "TIT11X87", "TIT12X10"}
SPLASH_TITLE_MASTER = "splash-title.webp"


def splash_title_master(source: Image.Image) -> Image.Image:
    width, height = 1448, 1086
    center = width // 2
    image = ImageOps.fit(source.convert("RGB"), (width, height), Image.Resampling.LANCZOS)
    image = Image.blend(image, Image.new("RGB", image.size, "#102547"), .24)
    shade = Image.new("L", image.size, 0)
    ImageDraw.Draw(shade).ellipse((124, 289, 1324, 825), fill=154)
    image.paste("#081b32", (0, 0, width, height), shade.filter(ImageFilter.GaussianBlur(73)))

    # The enamel escutcheon leaves the aircraft and terminal visible above it.
    plate = Image.new("L", image.size)
    contour = [
        (226, 504), (252, 495), (278, 458), (330, 431), (434, 408), (575, 400),
        (638, 384), (676, 361), (724, 354), (772, 361), (810, 384), (873, 400),
        (1014, 408), (1118, 431), (1170, 458), (1196, 495), (1222, 504),
        (1200, 526), (1190, 604), (1153, 641), (1076, 672), (979, 695),
        (855, 705), (788, 721), (750, 743), (724, 748), (698, 743), (660, 721),
        (593, 705), (469, 695), (372, 672), (295, 641), (258, 604), (248, 526),
    ]
    ImageDraw.Draw(plate).polygon(contour, fill=255)
    shadow = Image.new("L", image.size)
    shadow.paste(plate.crop((0, 0, width, height-18)), (0, 18))
    image.paste("#081013", (0, 0, width, height), shadow.filter(ImageFilter.GaussianBlur(17)))
    for radius, color in ((25, "#132135"), (19, "#9d5e2c"), (15, "#f6d98e"),
                          (11, "#563126"), (7, "#d5a753"), (3, "#101b2e")):
        image.paste(color, (0, 0, width, height), plate.filter(ImageFilter.MaxFilter(radius)))
    glass = ImageOps.colorize(Image.linear_gradient("L"), "#21445b", "#08162b", "#101e36")
    glass = glass.resize((width, 395), Image.Resampling.BICUBIC)
    enamel = Image.new("RGB", image.size, "#08162b")
    enamel.paste(glass, (0, 354))
    image.paste(enamel, (0, 0), plate)

    draw = ImageDraw.Draw(image)
    for y in (436, 669):
        span = 375 if y == 436 else 295
        draw.line((center-span, y, center+span, y), fill="#77583e", width=2)
        draw.line((center-span+34, y+2, center+span-34, y+2), fill="#e9b66a", width=1)
    for sign in (-1, 1):
        for index, sweep in enumerate((20, 15, 10)):
            x = center + sign * (250 + index * 13)
            y = 625 + index * 9
            draw.line(((x, y), (x+sign*30, y-3), (x+sign*67, y-sweep),
                       (x+sign*80, y-sweep-3)), fill="#a97844", width=3)
            draw.line(((x, y-2), (x+sign*30, y-5), (x+sign*67, y-sweep-2),
                       (x+sign*80, y-sweep-5)), fill="#ebc78a", width=1)
        for x, y in ((337, 536), (468, 689)):
            px = center + sign * (center-x)
            draw.polygon(((px-5, y), (px, y-5), (px+5, y), (px, y+5)), fill="#ebbe76")

    # The brass inset is a sun over a small island with a leaning palm.
    for radius, color in ((71, "#10192a"), (66, "#d4a85b"), (62, "#f9db95"),
                          (59, "#713f2e"), (55, "#233c4a")):
        draw.ellipse((center-radius, 359-radius, center+radius, 359+radius), fill=color)
    draw.ellipse((center-31, 325, center+32, 388), fill="#dc8d47")
    draw.arc((center-31, 325, center+32, 388), 181, 336, fill="#fff1ab", width=4)
    draw.polygon([(center+x, y) for x, y in ((-46,378),(-35,371),(-11,368),
        (2,370),(19,363),(39,369),(48,377),(36,384),(-34,385))], fill="#122d37")
    draw.line([(center+x, y) for x,y in ((14,371),(10,351),(3,334),(-5,324))],
              fill="#122d37", width=7)
    for frond in (
        ((-5,326),(-13,314),(-27,312),(-37,317)),
        ((-5,326),(-18,321),(-31,325),(-34,333)),
        ((-5,326),(-5,309),(5,305),(15,310)),
        ((-5,326),(4,314),(20,314),(28,319)),
        ((-5,326),(8,323),(19,329),(22,339)),
    ):
        draw.line([(center+x,y) for x,y in frond], fill="#122d37", width=5, joint="curve")
    for y, span in ((391, 38), (398, 29)):
        draw.line((center-span,y,center+span,y), fill="#e9bd78", width=2)

    lettering = Image.new("L", image.size)
    letter = ImageDraw.Draw(lettering)
    holiday = ImageFont.truetype("DejaVuSerif-BoldItalic.ttf", 154)
    letter.text((center-12, 525), "Holiday", font=holiday, anchor="mm", fill=255)
    island = ImageFont.truetype("DejaVuSans-Bold.ttf", 58)
    letter.text((center+2, 638), "I S L A N D", font=island, anchor="mm", fill=255)
    deep = Image.new("L", image.size)
    deep.paste(lettering.crop((0, 0, width-5, height-10)), (5, 10))
    for mask, radius, color in ((deep, 19, "#0a1422"), (deep, 13, "#634027"),
                                (deep, 7, "#173147"), (lettering, 11, "#0b1323"),
                                (lettering, 7, "#9e672e"), (lettering, 3, "#ffdc89")):
        image.paste(color, (0, 0, width, height), mask.filter(ImageFilter.MaxFilter(radius)))
    for top, bottom, dark in ((440, 607, "#c48843"), (608, 678, "#b87536")):
        gradient = ImageOps.colorize(Image.linear_gradient("L"), "#fff9dc", dark, "#ffda84")
        gradient = gradient.resize((width, bottom-top), Image.Resampling.BICUBIC)
        image.paste(gradient, (0, top), lettering.crop((0, top, width, bottom)))
    return image


def start_backdrop(size: tuple[int, int], source: Image.Image, name: str) -> Image.Image:
    # The visible client is 500 pixels wide. START draws its first centered label at y=60.
    width, height = size
    scenarios = name != "START1"
    # STARTSZ1 lists twelve challenges. Its first column starts at x 5 and its text at y 269.
    side, story = (1, 267) if name == "STARTSZ1" else (5, 258)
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
    if not scenarios:
        # START draws "A game by:" at y=85. The original's picture carries the three names.
        names = ImageFont.truetype("DejaVuSans.ttf", 12 * scale)
        for row, author in enumerate(("Moritz Baer", "Niels Kokkelink", "Rainer Michael")):
            draw.text((118*scale, (98+17*row)*scale), author, font=names, anchor="ls", fill="#ffffff",
                      stroke_width=scale//2, stroke_fill="#092a45")
    for y, color in ((167, "#0c2847"), (168, "#ffcb59"), (303, "#847562")):
        screen.paste(color, (0, y*scale, width, (y+1)*scale))
    screen.paste("#c8c4af", (0, 304*scale, width, height))
    # START places controls at y 174..209 and 220..295. Keep 4 pixels below the last slider.
    for top, bottom in ((171, 214), (217, 301 if scenarios else 299)):
        draw.rounded_rectangle((side*scale, top*scale, (499-side)*scale, bottom*scale), radius=4*scale,
                               outline="#847562", width=scale, fill="#efe6d2")
        draw.line(((side+4)*scale, (top+1)*scale, (495-side)*scale, (top+1)*scale), fill="#fff6e2", width=scale)
    # Selection changes the lettering from black to white without repainting the row.
    screen.paste("#687a74", ((side+1)*scale, (218 if scenarios else 239)*scale,
                            (499-side if scenarios else 149)*scale, (300 if scenarios else 298)*scale))
    if scenarios:
        screen.paste("#29433f", ((side+1)*scale, story*scale, (499-side)*scale, 299*scale))
    else:
        screen.paste("#cbdecf", (6*scale, 218*scale, 149*scale, 239*scale))
    # Input fields behind the player name and the opponent count.
    for box in ((73, 173, 230, 190),) + (() if scenarios else ((303, 219, 319, 236),)):
        draw.rectangle(scaled_bounds(box, scale), outline="#847562", width=scale, fill="#fffaf0")
    for x in () if scenarios else (10,490):
        for y in (176,209,222,295):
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
            return start_backdrop(size, source.convert("RGB"), name), path
    if name in SPLASH_TITLES:
        path = art / SPLASH_TITLE_MASTER
        with Image.open(path) as source:
            return ImageOps.fit(source.convert("RGB"), size, Image.Resampling.LANCZOS), path
    scene = SCENES.get(name)
    if name.startswith("BCK"):
        scene = ("airstrip", .88, .43)
    if not scene or min(size) < 64:
        return None
    filename, x, y = scene
    path = art / (filename + ".webp")
    with Image.open(path) as source:
        image = source.convert("RGB")
    if name in ILLUSTRATED_PANELS and size in {(128, 125), (128, 128)}:
        im = fit_panel(image, size, centering=(x, y))
    else:
        im = ImageOps.fit(image, size, Image.Resampling.LANCZOS, centering=(x, y))
    return im,path


def landmark_panel(name: str, art: Path) -> tuple[Image.Image, Path]:
    filename, panel = LANDMARK_PANELS[name]
    path = art / (filename + ".webp")
    with Image.open(path) as source:
        left = round(source.width * panel / 3) + 3
        right = round(source.width * (panel + 1) / 3) - 3
        image = source.crop((left, 0, right, source.height)).convert("RGB")
    if name in CAMERA_MARKS:
        image = ImageOps.fit(image, (image.width, image.width), Image.Resampling.LANCZOS)
        s = image.width / 125
        draw = ImageDraw.Draw(image)
        for x, dx in ((5, 1), (122, -1)):
            for y, dy in ((5, 1), (119, -1)):
                draw.line(((x+dx*13)*s, y*s, x*s, y*s, x*s, (y+dy*13)*s),
                          fill="#fff6ce", width=round(2*s))
        badge_size = round(23*s)
        badge = symbol("camera").resize((badge_size, badge_size), Image.Resampling.LANCZOS)
        image.paste(badge, (round(10*s), round(89*s)), badge)
        if mark := CAMERA_MARKS[name]:
            for radius, color in ((25, "#06172a"), (23, "#ffd46b"), (21, "#0e355b")):
                draw.ellipse(((95-radius)*s, (61-radius)*s, (95+radius)*s, (61+radius)*s), fill=color)
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", round(36*s))
            draw.text((95*s, 60*s), mark, anchor="mm", font=font, fill="#ffdb74")
    return image, path


def fit_panel(
    image: Image.Image, size: tuple[int, int], *, centering: tuple[float, float] = (.5, .5),
) -> Image.Image:
    width, height = size
    panel = ImageOps.fit(image, (height, height), Image.Resampling.LANCZOS, centering=centering)
    panel = ImageEnhance.Color(panel).enhance(1.06)
    panel = panel.filter(ImageFilter.UnsharpMask(radius=.85, percent=115, threshold=4))
    if width == height:
        return panel
    # The news and auction windows display the left 125 columns.
    canvas = Image.new("RGB", size)
    canvas.paste(panel)
    edge = panel.crop((height - 1, 0, height, height))
    canvas.paste(edge.resize((width - height, height), Image.Resampling.NEAREST), (height, 0))
    return canvas
