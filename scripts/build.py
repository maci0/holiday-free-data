"""Render the replacement pack and browser previews from format metadata."""
from io import BytesIO
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import struct
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import wave
from typing import TypedDict, NotRequired
from collections.abc import Sequence

from PIL import Image, ImageDraw, ImageFont, ImageOps

from art_export import save_gallery
from airfield_art import AIRFIELD_ATLAS_HEIGHT
from animation_art import ACTIVITY_ATLAS_HEIGHT, FIELD_ATLAS_HEIGHT, SHEETS, SECONDARY_ATLAS_HEIGHT, actor_preview, actor_sheet
from auction_art import auction_art, auction_paddles, auction_stage
from building_art import BUILDING_PREVIEW_KINDS, DETAIL_ATLAS_HEIGHT, building_preview, building_sheet, construction_weights, district_atlas, palm_sheet, positions
from content import CAPTIONS, TABLES
from control_art import CONTROL_PANELS, PANEL_SCALE, SABOTAGE_ART, SCROLL_ARROWS, SCROLL_ART, SCROLL_THUMBS, STANDARD_CONTROL_ART, control, control_panel, sabotage_art, scrollbar_art
from construction_menu import BACKGROUNDS, CONSTRUCTION_CONTROLS, construction_background, build_menu_bitmap, construction_button
import english
from music import RATE as MUSIC_RATE, SCORES, SUNRISE, TICKS, arrange, midi, render
from island_layout import design
from island_sounds import FIELD_RECORDINGS, ISLAND_DURATIONS, island_sound
from main_toolbar import TOOLBAR_STRIPS, application_icon, symbol, map_strip, symbol_gallery, toolbar
from news_ui import NEWS_ART, monitor
from settings_art import SETTINGS_ART, settings_art
from painted_art import ENDING_SCENES, START_BACKDROPS, ILLUSTRATED_PANELS, LANDMARK_PANELS, NEWS_SCENES, painting
from overview_menu import OVERVIEW_ART, height_toggle, map_menu_bitmap, map_window_bitmap
from finance_menu import FINANCE_ART, FINANCE_PANELS, FINANCE_SCALE, finance_menu_bitmap, finance_panel
from flight_art import flight_sheets
from info_box import INFO_BOX_ART, info_box_bitmap
from interface_sounds import CUES, SAMPLE_RATE, render_cue
from terrain_art import ground_atlas
from terrain_preview import TERRAIN_ATLASES, TERRAIN_MASTER, terrain_master, terrain_preview
from transport_sounds import TRANSPORT_DURATIONS, transport_sound
from landscape_art import LANDSCAPE_ATLAS_HEIGHT
from district_art import DISTRICT_SHEETS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pack"
PREVIEWS = ROOT / "browser/previews"
ART = ROOT / "art"
SPEECH_MASTERS = ROOT / "speech"

MENU_ICON_PANELS = {
    "BAUWIN1", "BAUWIN2", "BMDOWNPR", "BMDRBUPR", "BMDREHBU", "BMLINK", "BMLINKPR",
    "BMRECH", "BMRECHPR", "BMUPPRES", "CLOSE", "CLOSEPRE", "DATUP", "DATUPPR",
    "DATDOW", "DATDOWPR", "DATWIN1C", "DATWIN1D", "EXITBUPR", "GELDB2PR", "GELDB7PR", "GELDCH",
    "GELDCHPR", "GELDFIN", "GELDMENU", "GELDMEPR", "IBBLNK", "IBBLNKPR", "IBBRTS",
    "IBBRTSPR", "KOMPKN", "KOMPKNPR", "KOMPNO", "KOMPNOPR", "KOMPOS",
    "KOMPOSPR", "KOMPSU", "KOMPSUPR", "KOMPWE", "KOMPWEPR", "MENUEXIT", "MENUEXPR",
    "MINIMIZE", "MINIMIZP",
    "SADOWNPR", "SADOWNUN",
    "SAUPPR", "SAUPUN",
    "UEBIGMEN", "UEBIGNS",
    "UEBIGUEB", "UEBIGPRE", "UEMENPRE", "UESMAMEN", "UESMANS", "UESMAUEB", "UESMAPRE",
    "STRAKN", "STRAKNPR", "STRAKN2", "STRAKN2P",
}
TAU = math.tau
INK = "#182e39"
FOAM = "#b7dfcb"
SAND = "#efc891"
WATER = "#377a8a"
GLYPHS = " " + "".join(chr(i) for i in range(33,127)) + "äöüÄÖÜßéèàç°£"
ROOFS = ("#bd5d4d", "#405f7e", "#ac793c", "#655885")
CLIPS = {
    "titel": "Morgen in der Bucht", "abende": "Die letzte Faehre", "abgeld": "Volle Kasse",
    "abking": "Die Inselkrone", "ableute": "Lichter am Kai", "abluxus": "Abend am Pool",
    "aboeko": "Lagune unter Schutz", "abpleite": "Geschlossene Saison",
    "absurfer": "Hinter der Brandung", "abrente": "Ein ruhiger Hafen",
    "haitauch": "Schatten im Riff", "miss": "Wahl am Strand", "oel": "Alarm vor der Bucht",
    "piranhas": "Unruhe im Wasser", "pleite": "Ein stiller Kai", "ratten": "Spuren am Pier",
    "saufbier": "Fest am Hafen", "spreng": "Abriss am Morgen", "stink": "Wind vom Ufer",
    "sunflow": "Sonne über dem Riff", "surfwm": "Wellen vor der Kueste",
    "tennis": "Finale am Meer", "tuschel": "Geruechte am Kai",
}


class Entry(TypedDict):
    path: str
    size: NotRequired[list[int]]
    edition: NotRequired[str]


def seed(name: str) -> int:
    return int.from_bytes(hashlib.sha256(name.lower().encode()).digest()[:8])


def postcard(size: tuple[int, int], key: int, frame: int = 0, scale: int = 1) -> Image.Image:
    """Draw a layered coastal scene with a moving sailboat and surf."""
    width, height = size
    w, h = width * scale, height * scale
    rng = random.Random(key)
    im = Image.new("RGB", (w, h), ("#e8ac8d", "#dbb985", "#a4cbc7", "#cbadc6")[key % 4])
    d = ImageDraw.Draw(im)
    horizon = h * .43
    sx, sy = w * rng.uniform(.55, .85), h * .23
    radius = min(w, h) * .1
    d.ellipse((sx-radius, sy-radius, sx+radius, sy+radius), fill="#fce0a4")
    for layer, color in enumerate(("#8b9a98", "#5e8583", "#426d70")):
        ridge = [(x, horizon - h * rng.uniform(.02, .15) * abs(math.sin(x/w*8 + layer)))
                 for x in range(0, w + 1, max(1, width//22) * scale)]
        d.polygon([(0, horizon), *ridge, (w, horizon), (w, h), (0, h)], fill=color)
    d.rectangle((0, horizon, w, h), fill=WATER)
    for index in range(34):
        y = rng.uniform(horizon, h)
        x = (rng.uniform(0, w) + frame * (1 + index % 3) * w / 720) % w
        d.line((x, y, x + rng.uniform(.02, .16) * w, y),
               fill=("#549ca0", "#6bb2ad", "#85c7b7")[index % 3], width=scale)
    d.polygon([(0,h*.82),(w*.16,h*.75),(w*.42,h*.79),(w*.63,h*.92),(w,h*.96),
               (w,h),(0,h)], fill=FOAM)
    d.polygon([(0,h*.86),(w*.16,h*.79),(w*.42,h*.84),(w*.63,h*.96),(w,h),
               (0,h)], fill=SAND)
    x = w * (.18 + (key % 38)/100 + frame/225)
    y = h * .69
    mast = h * .22
    d.polygon([(x, y), (x+w*.16, y), (x+w*.128, y+h*.04), (x+w*.026, y+h*.04)], fill=INK)
    d.polygon([(x+w*.075,y-mast),(x+w*.075,y-h*.015),(x+w*.006,y-h*.015)], fill="#fbebc3")
    d.polygon([(x+w*.082,y-mast*.77),(x+w*.143,y-h*.016),(x+w*.082,y-h*.016)], fill=ROOFS[key%4])
    return im


CREDIT_LINES = {
    False: ("Holiday Free Data", "Freie Ersatzdaten für Holiday Island",
            "Neue Grafik, Musik, Klänge, Sprache und Texte",
            "Gemeinfrei gewidmet nach CC0 1.0", "github.com/maci0/holiday-free-data"),
    True: ("Holiday Free Data", "Free replacement data for Holiday Island",
           "New artwork, music, sound effects, speech and text",
           "Dedicated to the public domain under CC0 1.0", "github.com/maci0/holiday-free-data"),
}


def credits_card(size: tuple[int, int], english: bool, scale: int = 1) -> Image.Image:
    """The game shows credits.bmp as is, so the credit text is part of the picture."""
    with Image.open(ART / "resort-bay.webp") as coast:
        image = ImageOps.fit(coast.convert("RGB"), (size[0] * scale, size[1] * scale),
                             Image.Resampling.LANCZOS, centering=(.5, .58))
    w, _ = image.size
    draw = ImageDraw.Draw(image)
    # Opaque, so the sun behind it does not show through as a ghost disk.
    draw.rounded_rectangle((60 * scale, 24 * scale, w - 60 * scale - 1, 159 * scale - 1),
                           radius=6 * scale, width=scale, fill="#092541", outline="#f3be60")
    draw.line((92*scale,66*scale,w-92*scale,66*scale),fill="#277894",width=scale)
    badge = symbol("sailboat").resize((30*scale,30*scale),Image.Resampling.LANCZOS)
    image.paste(badge, (74*scale,30*scale), badge)
    title, *lines = CREDIT_LINES[english]
    draw.text((w // 2, 52 * scale), title, font=ImageFont.truetype("DejaVuSans-Bold.ttf", 22 * scale),
              fill="#fce0a4", anchor="mm")
    body = ImageFont.truetype("DejaVuSans.ttf", 14 * scale)
    for row, line in enumerate(lines):
        draw.text((w // 2, (84 + 20 * row) * scale), line, font=body, fill="#e3efe9", anchor="mm")
    return image


# DejaVu Sans carries bytecode hints that snap 12 px stems and bowls to single pixels in mono.
TEXT_FACE = "DejaVuSans.ttf"
TEXT_SIZE = 12
# Baseline row in the 14-row cell: capitals fill rows 2-10 and three-row descenders end on row 13.
TEXT_BASELINE = 11
# A serifed I keeps I, l and 1 apart; the face draws I and l as the same bar.
SYMBOLS = {
    "I": (2, ("111", "010", "010", "010", "010", "010", "010", "010", "111")),
}
UMLAUT_BASES = dict(zip("äöüÄÖÜ", "aouAOU", strict=True))


def text_font(scale: int) -> ImageFont.FreeTypeFont:
    # Basic layout reports the hinted whole-pixel advance the mono glyphs are fitted to.
    return ImageFont.truetype(TEXT_FACE, TEXT_SIZE * scale, layout_engine=ImageFont.Layout.BASIC)


def glyph_mask(char: str, font: ImageFont.FreeTypeFont, scale: int) -> Image.Image:
    if char in UMLAUT_BASES:
        mask = glyph_mask(UMLAUT_BASES[char], font, scale)
        dots = ImageDraw.Draw(mask)
        top = (0 if char.isupper() else 2) * scale + scale // 8
        inset = scale // 8
        for x in (1, 5):
            if scale == 1:
                dots.line((x, top, x + 1, top), fill=255)
            else:
                dots.ellipse((x * scale + inset, top, (x + 2) * scale - inset - 1, top + scale - 1), fill=255)
        return mask
    # Leave a full bearing on both sides until the outline has been rasterized.
    mask = Image.new("1" if scale == 1 else "L", (14 * scale, 14 * scale))
    draw = ImageDraw.Draw(mask)
    if scale > 1 and char in ".,:;":
        for y in ((5, 9) if char in ":;" else (9,)):
            draw.rounded_rectangle((5 * scale // 4, y * scale + scale // 4,
                                    11 * scale // 4 - 1, (y + 2) * scale - 1),
                                   radius=scale // 3, fill=255)
        if char in ",;":
            tail = ((2.05, 10.7), (2.70, 10.7), (2.50, 11.8), (1.60, 12.8), (1.25, 12.8), (1.82, 11.8))
            draw.polygon([(round(x * scale), round(y * scale)) for x, y in tail], fill=255)
        return mask.crop((0, 0, 12 * scale, 14 * scale))
    if scale > 1 and char == "0":
        draw.rounded_rectangle((scale, 2 * scale, 7 * scale - 1, 11 * scale - 1),
                               radius=5 * scale // 2, width=scale, outline=255)
        draw.ellipse((7 * scale // 2, 6 * scale, 9 * scale // 2 - 1, 7 * scale - 1), fill=255)
        return mask.crop((0, 0, 12 * scale, 14 * scale))
    if scale > 1 and char == "l":
        stem = scale // 4
        draw.rectangle((stem, scale, stem + scale - 1, 19 * scale // 2), fill=255)
        draw.arc((stem, 8 * scale, 3 * scale - 1, 11 * scale - 1), 90, 180, fill=255, width=scale)
        return mask.crop((0, 0, 12 * scale, 14 * scale))
    if scale > 1 and char == "J":
        # Match the native cap height and curved hook in the enlarged proof.
        draw.rectangle((0, 2*scale, 3*scale-1, 3*scale-1), fill=255)
        draw.rectangle((2*scale, 3*scale, 3*scale-1, 9*scale), fill=255)
        draw.arc((0, 7*scale, 3*scale-1, 11*scale-1), 0, 180, fill=255, width=scale)
        return mask.crop((0, 0, 12 * scale, 14 * scale))
    if char in SYMBOLS:
        top, rows = SYMBOLS[char]
        for y, row in enumerate(rows, top):
            for x, pixel in enumerate(row, 1):
                if pixel == "1":
                    draw.rectangle((x * scale, y * scale, (x + 1) * scale - 1, (y + 1) * scale - 1), fill=255)
        return mask.crop((0, 0, 12 * scale, 14 * scale))
    draw.text((scale, TEXT_BASELINE * scale), char, font=font, fill=255, anchor="ls")
    bounds = mask.getbbox()
    shift = min(scale, bounds[0]) if bounds else 0
    mask = mask.crop((shift, 0, shift + 12 * scale, 14 * scale))
    if scale == 1:
        if char in NATIVE_ACCENTS:
            base, top, pattern = NATIVE_ACCENTS[char]
            mask = glyph_mask(base, font, scale)
        else:
            top, pattern = PIXEL_ROWS.get(char, (0, ""))
        if pattern:
            rows = pattern.split()
            mask.paste(0, (0, top, 12, top + len(rows)))
            for y, row in enumerate(rows, top):
                for x, pixel in enumerate(row):
                    if pixel == "#":
                        mask.putpixel((x, y), 255)
        for column, row in BOWL_CORNERS.get(char, ()):
            mask.putpixel((column, row), 0)
    return mask


# Only replace the affected scanlines. Dots denote blank columns from the cell origin.
PIXEL_ROWS = {
    "*": (2, "...# .#.#.# ..### .#.#.# ...# ."),
    ".": (9, ".## .##"),
    ",": (9, ".## .## ..# .#"),
    ":": (5, ".## .## . . .## .##"),
    ";": (5, ".## .## . . .## .## ..# .#"),
    "<": (4, ".......## .....## ...## .## ...## .....## .......##"),
    ">": (4, ".## ...## .....## .......## .....## ...## .##"),
    "%": (2, ".##.....# #..#...# #..#..# .##..# ....## ....#..## ...#..#..# ..#...#..# .#.....##"),
    "A": (2, "...## ..#..# ..#..# ..#..# .#....# .#....# .###### #......# #......#"),
    "B": (2, ".#### .#...# .#....# .#...# .#### .#...# .#....# .#...# .####"),
    **dict.fromkeys("PR", (2, ".#### .#...# .#....# .#...# .####")),
    "V": (6, ".#....# ..#..# ..#..# ..#..# ...##"),
    "v": (6, "#....# .#..# .#..# .#..# ..##"),
    "W": (2, "#....#....# #....#....# .#...#...# .#..#.#..# .#..#.#..# ..#.#.#.# ..#.#.#.# ...#...# ...#...#"),
    "w": (4, "#...#...# #...#...# .#..#..# .#.#.#.# .#.#.#.# ..#...# ..#...#"),
    "y": (6, "#....# .#..# .#..# ..#.# ...# ..# ..# ##"),
    "J": (2, "### ..# ..# ..# ..# ..# ..# #.# .## . ."),
    "j": (12, ".# #"),
    "0": (3, ".#....# .#....# .#....# .#..#.# .#....# .#....# .#....#"),
    "1": (2, "...# ..## .#.#"),
    "4": (2, ".....# ....## ...#.# ..#..# ..#..#"),
    "6": (2, "...### ..# .# .#.### .##...# .#....# .#....# .#....# ..####"),
    "9": (2, "..#### .#....# .#....# .#....# .#...## ..###.# ......# .....# ..###"),
    "£": (2, "...### ..#...# ..# ..# .##### ..# ..# ..# .######"),
    "M": (2, ".#......# .##....## .#.#..#.# .#.#..#.# .#..##..# .#......# .#......#"),
    "N": (2, ".#.....# .##....# .#.#...# .#.#...# .#..#..# .#...#.# .#...#.# .#....## .#.....#"),
    "Q": (8, ".#.....# ..#..## ...#### .......# ."),
    "X": (2, "#.....#"),
    "ß": (4, ".#...# .#.## .#...# .#....# .#....# .#....# .#.###"),
    **dict.fromkeys("bp", (4, ".#.### .##...# .#....# .#....# .#....# .##...# .#.###")),
    **dict.fromkeys("dq", (4, "..###.# .#...## .#....# .#....# .#....# .#...## ..###.#")),
    "g": (4, "..###.# .#...## .#....# .#....# .#....# .#...## ..###.# ......# .#....# ..####"),
    "l": (1, "# # # # # # # # # .#"),
    "m": (4, ".#.##..## .##..##..#"),
    "e": (9, ".#...# ..###"),
}

NATIVE_ACCENTS = {
    "é": ("e", 1, "....## ...#"),
    "è": ("e", 1, "..## ....#"),
    "à": ("a", 1, "..## ....#"),
    "ç": ("c", 11, "...# ....# ..##"),
}

BOWL_CORNERS = {
    **dict.fromkeys("au", ((5, 9),)),
    "o": ((2, 5), (5, 5), (2, 9), (5, 9)),
    "e": ((2, 5), (5, 5)),
    "c": ((2, 5), (2, 9)),
    "U": ((2, 9), (6, 9)),
    "2": ((5, 3),),
    "5": ((5, 6), (5, 9)),
}


# Font indices are selected by the native controls, including blue selections and red losses.
FONT_INKS = ("black", "#fff672", "#ffab17", "#cd1768", "#7731ae", "#ff73ff",
             "#00c3c3", "#1628a3", "#00cf65", "#040404", "#ffffff", "#e81a10")


def font_atlases(size: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    scale = 8
    native = Image.new("RGB", size)
    master = Image.new("RGB", (size[0] * scale, size[1] * scale))
    ImageDraw.Draw(native).rectangle((0, 0, size[0] - 1, 13), fill="white")
    ImageDraw.Draw(master).rectangle((0, 0, master.width - 1, 14 * scale - 1), fill="white")
    font = text_font(2 * scale)
    hinted_font = text_font(1)
    for index, glyph in enumerate(GLYPHS):
        # Render directly to the Win16 mask so one-pixel strokes stay aligned.
        silhouette = glyph_mask(glyph, hinted_font, 1)
        outline = glyph_mask(glyph, font, 2 * scale)
        coverage = Image.new("L", (12 * scale, 14 * scale))
        # Fit the outline inside the native bearings so both atlases use the same spacing.
        if (bounds := outline.getbbox()) and (ink := silhouette.getbbox()):
            left, _, right, _ = bounds
            width = min((right - left + 1) // 2, (ink[2] - ink[0]) * scale)
            fitted = outline.resize((width, coverage.height), Image.Resampling.LANCZOS,
                                    box=(left, 0, right, outline.height))
            coverage.paste(fitted, (((ink[0] + ink[2]) * scale - width) // 2, 0))
        for band, shade in enumerate(FONT_INKS):
            native.paste(shade, (index * 12, band * 14), silhouette)
            master.paste(shade, (index * 12 * scale, band * 14 * scale), coverage)
    return native, master


def bitmap(size: tuple[int, int], name: str, key: int, scale: int = 1) -> Image.Image:
    w, h = size
    # HELP backs the toolbar hover hint, so it stays plain for the light caption text.
    if name in TOOLBAR_STRIPS:
        return map_strip(size, name)
    if name in INFO_BOX_ART:
        return info_box_bitmap(size, name)
    if name in {"BAUWIN1","BAUWIN2"}:
        return build_menu_bitmap(size)
    if name in {"BMBUTPRE", "BMDREHBU", "BMDRBUPR", "BMUPPRES", "BMDOWNPR", "STKN", "STKNPR"}:
        return construction_button(size, name, scale)
    if name in OVERVIEW_ART:
        return OVERVIEW_ART[name](size)
    if name in {"UEBIGUEB", "UESMAUEB", "UEBIGNS", "UESMANS"}:
        return map_window_bitmap(name, size, scale)
    if name in {"UEBIGMEN","UESMAMEN","UEMENPRE"}:
        return map_menu_bitmap(size, name=="UEMENPRE", scale)
    if name.startswith("GFXGROU"):
        return ground_atlas(size, ART / "terrain-materials.webp")
    if name == "GFXPALM2":
        return palm_sheet(size, ART / "palm-grove.webp")
    if name.startswith("GFXHAUS"):
        return building_sheet(size, key, ART, name)
    if name in SHEETS.values():
        return actor_sheet(name, ART)
    if name.startswith(("START", "SCHLUSS", "NH")):
        return postcard(size, key)
    if name in {"GELDMENU", "GELDMEPR"}:
        return finance_menu_bitmap(size, name)
    if name in FINANCE_PANELS:
        return finance_panel(size, name)
    return control(size, name, scale)


def write_icon(path: Path, artwork: Image.Image) -> None:
    sizes = (32, 16)
    directory = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    frames = bytearray()
    for size in sizes:
        bitmap = BytesIO()
        artwork.resize((size, size), Image.Resampling.LANCZOS).save(bitmap, format="DIB")
        dib = bitmap.getvalue()
        # Win16 ICO stores bottom-up color and transparency planes with DWORD-aligned rows.
        mask = bytes(((size + 31) // 32) * 4 * size)
        frame = dib[:8] + struct.pack("<i", size * 2) + dib[12:] + mask
        offset = 6 + len(sizes) * 16 + len(frames)
        directory.extend(struct.pack("<BBBBHHII", size, size, 0, 0, 1, 24, len(frame), offset))
        frames.extend(frame)
    path.write_bytes(directory + frames)


def surf_audio(key: int) -> bytes:
    rng = random.Random(key)
    samples = bytearray()
    swell = foam = spray = 0.
    for index in range(3 * SAMPLE_RATE):
        t = index / SAMPLE_RATE
        noise = rng.uniform(-1, 1)
        swell += .007 * (noise - swell)
        foam += .13 * (noise - foam)
        spray += .53 * (noise - spray)
        breaker = math.exp(-((t - .92) / .35) ** 2) + .45 * math.exp(-((t - 1.46) / .26) ** 2)
        wash = math.exp(-((t - 1.58) / .93) ** 2)
        value = (1.3 + 2.1 * wash) * swell + (.28 + 1.23 * breaker) * (foam - swell)
        value += .32 * wash * (spray - foam)
        fade = min(1, t / .15, (3 - t) / .25)
        samples.extend(struct.pack("<h", round(25000 * fade * math.tanh(value))))
    return bytes(samples)


CONSTRUCTION_DURATIONS = {
    "hammer": 1.367, "saege": 1.667, "abris18b": 2.113, "kreisse": 1.5,
    "pressl": 1.623, "kranku": 1.604, "crashku1": 1.234,
}


def construction_audio(name: str, key: int) -> bytes:
    rate = SAMPLE_RATE
    duration = CONSTRUCTION_DURATIONS[name]
    rng = random.Random(key)
    samples = bytearray()
    low = mid = 0.0
    impacts = {
        "hammer": (.04, .32, .66, 1.09),
        "abris18b": (.04, .27, .62, 1.12, 1.53),
        "crashku1": (.03, .07, .23, .44, .73),
    }.get(name, ())
    phase = 0.0
    for index in range(round(duration * rate)):
        t = index / rate
        noise = rng.uniform(-1, 1)
        low += .028 * (noise - low)
        mid += .20 * (noise - mid)
        if name == "saege":
            stroke = max(0.0, t - .1) % .56
            stroke_gain = math.sin(math.pi * stroke / .56) ** 2
            level = min(1.0, t / .16, max(0.0, (duration - t) / .24))
            teeth = .7 + .3 * math.sin(TAU * (49 * t + 1.2 * math.sin(TAU * t / .56)))
            value = level * stroke_gain * teeth * (.63 * (noise - low) + 1.15 * mid)
        elif name == "kreisse":
            speed = min(1.0, t / .28, max(0.0, (duration - t) / .5))
            phase += TAU * (90 + 540 * speed) / rate
            motor = math.sin(phase) + .32 * math.sin(phase * 3.0)
            value = speed * (.29 * motor + .42 * (noise - low))
        elif name == "pressl":
            pulse = math.sin(TAU * 6.5 * t)
            burst = math.exp(-((t - .33) / .19) ** 2) + .8 * math.exp(-((t - 1.03) / .29) ** 2)
            value = burst * (.59 * (noise - mid) + .30 * low * pulse)
        elif name == "kranku":
            load = min(1.0, t / .26, max(0.0, (duration - t) / .38))
            rotation = TAU * (119 * t + .9 * math.sin(TAU * .65 * t))
            ratchet = math.sin(TAU * 21 * t) ** 6
            value = load * (.24 * math.sin(rotation) + .16 * math.sin(2 * rotation) + .35 * mid * ratchet)
        else:
            value = 0.0
            for strike, start in enumerate(impacts):
                age = t - start
                if not 0 <= age < .9:
                    continue
                gain = (1.0 - .12 * strike) * min(1.0, age / .002)
                if name == "hammer":
                    knock = (.50 * math.sin(TAU * 185 * age) + .23 * math.sin(TAU * 510 * age)
                             + .11 * math.sin(TAU * 1220 * age))
                    value += gain * (knock * math.exp(-32 * age) + .30 * noise * math.exp(-110 * age))
                elif name == "crashku1":
                    snap = .66 * (noise - mid) * math.exp(-50 * age)
                    rubble = (1.5 * low + .25 * math.sin(TAU * 65 * age)) * math.exp(-7 * age)
                    value += gain * (snap + rubble)
                else:
                    thump = .47 * math.sin(TAU * (78 * age - 30 * age * age))
                    grit = (.38 * noise + 1.25 * low) * math.exp(-8 * age)
                    value += gain * (thump * math.exp(-11 * age) + grit)
        value *= min(1., t / .006, (duration - t) / .045)
        samples.extend(struct.pack("<h", round(24576 * max(-1, min(1, value)))))
    return bytes(samples)


def ffmpeg(*arguments: str, input_data: bytes | None = None) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *arguments],
                   input=input_data, check=True)


def speech_audio(master: Path, path: Path, *, hd: bool = False) -> None:
    rate = 24000 if hd else 22050
    ffmpeg("-i",str(master),"-af","highpass=f=75,loudnorm=I=-18:TP=-2:LRA=6",
           "-ac","1","-ar",str(rate),"-c:a","pcm_s16le" if hd else "pcm_u8",str(path))
    with wave.open(str(path), "rb") as audio:
        params = audio.getparams()
        samples = audio.readframes(params.nframes)
    assert params[:3] == (1, 2 if hd else 1, rate), path
    if hd:
        # Keep soft consonants ahead of the first vowel.
        onset = next((i for i, (s,) in enumerate(struct.iter_unpack("<h", samples)) if abs(s) > 100), params.nframes)
    else:
        onset = next((i for i, sample in enumerate(samples) if abs(sample - 128) > 3), params.nframes)
    if (rate // 5 if hd else rate // 2) < onset < params.nframes:
        shift = (onset - rate // 8) * params.sampwidth
        # Move quiet lead-in to the end without shortening the monitor's playback.
        with wave.open(str(path), "wb") as audio:
            audio.setparams(params)
            audio.writeframes(samples[shift:] + (b"\0" if hd else b"\x80") * shift)
        # Older wave writers omit RIFF's pad byte after odd-length PCM data.
        raw = path.read_bytes()
        if len(raw) % 2:
            path.write_bytes(raw[:4] + struct.pack("<I", len(raw) - 7) + raw[8:] + b"\0")


def movie(path: Path, preview: Path, size: tuple[int,int], key: int, title: str) -> Path | None:
    # Cinepak's 4x4 blocks require whole dimensions.
    w,h = (max(4,(n+3)//4*4) for n in size)
    frames: list[bytes] = []
    font_size = max(11, h // 15)
    font = (ImageFont.load_default(size=font_size) if title.isascii() else
            ImageFont.truetype("DejaVuSans.ttf", size=font_size))
    name = path.stem.lower()
    intro = name in {"sunflow", "titel"}
    fps = (15 if path.stem.lower()=="sunflow" else (12 if path.parent.name=="FILMLO" else 25)) if intro else 16
    if intro:
        font = ImageFont.truetype("DejaVuSerif-Bold.ttf", h // 14)
        shade = Image.new("L", (1, h))
        shade.putdata([round(228 * max(0., (y/h - .68) / .32)**.85) for y in range(h)])
        dusk = Image.new("RGB", (w, h), "#102633")
        shade = shade.resize((w, h))
    duration = 6 if intro else 3
    scene_name = {
        "haitauch": "HAI",
        "miss": "MSBIKINI",
        "oel": "OELPEST",
        "piranhas": "PIRANISZ",
        "pleite": "SPPLEI",
        "ratten": "SARATTE",
        "saufbier": "ARBFAUL",
        "spreng": "SABOMB",
        "stink": "STINK",
        "surfwm": "SURFWM",
        "tennis": "TENNIS",
        "tuschel": "SARUF",
    }.get(name)
    if name in ENDING_SCENES:
        scene_name = name.upper()
    scene = painting(scene_name, (w * 2, h * 2), ART) if scene_name else None
    background, master = scene if scene else (None, None)
    if intro:
        master = ART / ("resort-bay.webp" if name == "sunflow" else "airstrip.webp")
        with Image.open(master) as source:
            background = ImageOps.fit(source.convert("RGB"),(w*2,h*2),Image.Resampling.LANCZOS)
    for i in range(fps*duration):
        if background is None:
            im = postcard((w,h), key, i)
        else:
            zoom = 1 + .16*i/(fps*duration-1)
            view_w,view_h = round(w*2/zoom),round(h*2/zoom)
            if name == "titel":
                # Keep the entire wingspan in frame throughout the camera move.
                x,y = round((w*2-view_w)*.94), round((h*2-view_h)*.22)
            else:
                x,y = (w*2-view_w)//2,(h*2-view_h)//2
            im = background.crop((x,y,x+view_w,y+view_h)).resize((w,h),Image.Resampling.LANCZOS)
        if intro:
            im = Image.composite(dusk, im, shade)
            d = ImageDraw.Draw(im)
            center = w//2
            line = round(h*.83)
            for side in (-1, 1):
                d.line((center+side*9, line, center+side*w//5, line), fill=SAND)
            d.polygon(((center-4,line),(center,line-4),(center+4,line),(center,line+4)), fill=SAND)
            d.text((center,h*.90), title, font=font, anchor="mm", fill="#fff4d1", stroke_width=1, stroke_fill=INK)
        elif scene is None:
            d = ImageDraw.Draw(im)
            d.rectangle((0,h*.84,w,h), fill=INK)
            d.text((w/2,h*.915), title, font=font, anchor="mm", fill=SAND)
        if i == fps:
            poster = im.copy()
            poster.thumbnail((320,220))
            poster.save(preview.with_suffix(".png"))
        frames.append(im.tobytes())
    raw = b"".join(frames)
    args = ("-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(fps),"-i","pipe:0")
    video = ("-vcodec","cinepak","-max_strips","2")
    web = ("-vcodec","libvpx-vp9","-b:v","0","-crf","30","-threads","1")
    if intro:
        with TemporaryDirectory() as temp:
            soundtrack = Path(temp) / "score.wav"
            score = SUNRISE if name == "sunflow" else SCORES["holiday"]
            notes, end = arrange(score)
            ffmpeg("-f", "s16le", "-ar", str(MUSIC_RATE), "-ac", "2", "-i", "pipe:0",
                   "-t", str(duration), "-af", f"afade=t=out:st={duration-.65}:d=0.65",
                   str(soundtrack), input_data=render(score, notes, min(end, round(duration * score.bpm * TICKS / 60))))
            ffmpeg(*args,"-i",str(soundtrack),*video,"-ac","1","-ar","22050","-c:a","adpcm_ms",
                   str(path),input_data=raw)
            ffmpeg(*args,"-i",str(soundtrack),*web,"-c:a","libopus",
                   str(preview.with_suffix(".webm")),input_data=raw)
    else:
        ffmpeg(*args,*video,str(path),input_data=raw)
        ffmpeg(*args,*web,str(preview.with_suffix(".webm")),input_data=raw)
    return master


def lines(path: Path, rows: Sequence[str]) -> None:
    path.write_bytes(("\r\n".join(rows)+"\r\n").encode("cp1252"))


def build(entry: Entry) -> dict[str, object]:
    relative = Path(entry["path"])
    en = entry.get("edition") == "English"
    path = (ROOT / "english-overlay" if en else OUT) / relative
    kind = relative.suffix.lower()[1:]
    name = path.stem.lower()
    terrain = name.upper() in TERRAIN_ATLASES
    if kind == "wav" and name in {"highscor", "highsco2"}:
        kind = "score"
    key = seed(name)
    preview = PREVIEWS / ("en" if en else "de") / relative
    localized = (kind == "avi" and name in {"sunflow", "titel"}) or (kind == "bmp" and name == "credits")
    row: dict[str, object] = {
        "path": entry["path"], "kind": kind, "status": "missing", "method": "",
        "edition": "English" if en else ("German" if localized or relative.parts[0] in
            {"TEXTE", "SPRADEU1", "SPRADEU2", "SPRADEU3", "DATA", "SZENARIO", "MAPS"} else "Shared"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    preview.parent.mkdir(parents=True, exist_ok=True)
    if kind == "bmp":
        w,h = entry["size"]
        if name == "gfxhaus5":
            h = AIRFIELD_ATLAS_HEIGHT
        elif name == "gfxhaus6":
            h = LANDSCAPE_ATLAS_HEIGHT
        elif name == "gfxhaus1":
            _, (w, h) = district_atlas(ART)
        elif name == "gfxhaus9":
            h = DETAIL_ATLAS_HEIGHT
        elif name == "granim2":
            h = SECONDARY_ATLAS_HEIGHT
        elif name == "groundan":
            h = ACTIVITY_ATLAS_HEIGHT
        elif name == "auto":
            h = FIELD_ATLAS_HEIGHT
        panel_scale = 4 if name.upper() in START_BACKDROPS else ILLUSTRATED_PANELS.get(name.upper(), 1)
        painted = painting(name.upper(), (w * panel_scale, h * panel_scale), ART)
        if name == "aukthand":
            im, master = auction_paddles((w, h))
            source = ART / "auction-paddles.webp"
            master.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled bidder paddles and binary native transparency mask"
        elif name in {"auktbild", "auktanim"}:
            room = ART / "harbor-auction.webp"
            im = auction_art(name.upper(), (w, h), room)
            source = room
            if name == "auktbild":
                source = ART / "auction-stage.webp"
                auction_stage(room, 4).save(source, lossless=True)
                row["renderSheets"] = {"Harbor auction room": room.relative_to(ROOT).as_posix()}
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = "art/auctioneer.webp"
            row["method"] = ("Painted harbor auction stage with a separate animated portrait" if name == "auktbild"
                             else "Palette-matched auction animation frames")
        elif name.upper() in NEWS_ART:
            master, im = monitor((w, h), name.upper(), ART)
            source = ART / (NEWS_ART[name.upper()] + ".webp")
            master.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "News studio artwork fitted to the native window and animation regions"
            if name in {"tvbild", "tvanim"}:
                row["detailSource"] = "art/news-presenter.webp"
        elif name.upper() in TOOLBAR_STRIPS | OVERVIEW_ART.keys():
            if name.upper() in TOOLBAR_STRIPS:
                master = map_strip((w, h), name.upper(), PANEL_SCALE)
                im = map_strip((w, h), name.upper())
                row["method"] = "Full-resolution toolbar strip fitted to native dimensions"
                if name == "menulei3":
                    row["renderSheets"] = {"8K enamel and brass title bar": "art/title-enamel.webp"}
            else:
                renderer = OVERVIEW_ART[name.upper()]
                master = renderer((w, h), PANEL_SCALE)
                im = renderer((w, h))
                row["method"] = "Full-resolution overview artwork with native color and mask layout"
            source = ART / f"map-{name}.webp"
            master.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
        elif name.upper() in STANDARD_CONTROL_ART | CONSTRUCTION_CONTROLS:
            renderer = construction_button if name.upper() in CONSTRUCTION_CONTROLS else control
            source = ART / f"control-{name}.webp"
            renderer((w, h), name.upper(), PANEL_SCALE).save(source, lossless=True)
            im = renderer((w, h), name.upper())
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution control artwork fitted to native dimensions"
        elif name.upper() in CONTROL_PANELS | INFO_BOX_ART:
            renderer = info_box_bitmap if name.upper() in INFO_BOX_ART else control_panel
            source = ART / f"control-{name}.webp"
            renderer((w, h), name.upper(), PANEL_SCALE).save(source, lossless=True)
            im = renderer((w, h), name.upper())
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution panel artwork fitted to the native control layout"
            if name in {"highscor", "highsco2"}:
                row["detailSource"] = "art/medals.webp"
        elif name.upper() in SABOTAGE_ART:
            source = ART / f"sabotage-{name}.webp"
            sabotage_art((w, h), name.upper(), PANEL_SCALE).save(source, lossless=True)
            im = sabotage_art((w, h), name.upper())
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution sabotage artwork and native control layout"
        elif name.upper() in FINANCE_ART:
            renderer = finance_panel if name.upper() in FINANCE_PANELS else finance_menu_bitmap
            source = ART / f"finance-{name}.webp"
            renderer((w, h), name.upper(), FINANCE_SCALE).save(source, lossless=True)
            im = renderer((w, h), name.upper())
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution finance artwork and native ledger layout"
        elif name.upper() in SETTINGS_ART:
            master = settings_art((w, h), name.upper())
            source = ART / f"settings-{name}.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled settings artwork fitted to the native control grid"
        elif name.upper() in SCROLL_ART:
            master = scrollbar_art((w, h), name.upper())
            source = ART / f"{name}-scrollbar.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled scrollbar artwork with native control bounds"
            if name.upper() not in SCROLL_ARROWS:
                row["detailSource"] = "art/medals.webp" if name.upper() in SCROLL_THUMBS else "art/scroll-rail.webp"
        elif name in {"button", "buttoff"}:
            high_res = toolbar((w, h), name == "button")
            im = high_res.resize((w, h), Image.Resampling.LANCZOS)
            source = ART / f"toolbar-{name}.webp"
            high_res.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "23 prerendered 3D controls fitted to the native toolbar"
            row["detailSource"] = "art/menu-symbols.webp"
            row["renderSheets"] = {
                "Menu and application icon renders": "art/menu-renders.webp",
                "8K button and panel materials": "art/control-materials.webp",
                "Walnut, compass rose and brass pin": "art/marquetry.webp",
            }
        elif name in {"uehoebut", "uehoepre", "ueschbut", "ueschpre"}:
            master = height_toggle(name.upper())
            source = ART / f"{name}.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled overview control for slope or relief mode"
        elif name in {"bauwin1", "bauwin2"}:
            source = ART / f"construction-{name}.webp"
            build_menu_bitmap((w, h), PANEL_SCALE).save(source, lossless=True)
            im = build_menu_bitmap((w, h))
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Construction panel fitted to the native preview and list bounds"
        elif name.upper() in BACKGROUNDS:
            master = construction_background((w, h), name.upper(), ART)
            surface = "grass" if name == "backgras" else "sand"
            source = ART / f"construction-{surface}.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = "art/grass.webp" if surface == "grass" else "art/coast.webp"
            row["method"] = "Prerendered terrain backdrop for the construction preview"
        elif name == "gfxflug":
            im, master = flight_sheets(ART, (w,h))
            source = ART / "flight-harbor-atlas.webp"
            master.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = "art/port-renders.webp"
            row["method"] = "Prerendered piers, ticket offices and towers fitted to 63 airfield and harbor frames"
        elif name == "font":
            im, master = font_atlases((w, h))
            master.save(ART / "font-atlas.webp", lossless=True)
            row["source"] = "art/font-atlas.webp"
            row["method"] = "Hand-fitted 12 px type with distinct figures, accents and an 8× antialiased master"
        elif name == "pause1":
            source = ART / "pause-window.webp"
            paused = painting("PAUSE1", (w*PANEL_SCALE,h*PANEL_SCALE), ART)
            assert paused is not None
            master, scene = paused
            master.save(source, lossless=True)
            im = master.resize((w,h),Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = scene.relative_to(ROOT).as_posix()
            row["method"] = "Inset brass play control over the lagoon"
        elif name.upper() in START_BACKDROPS:
            assert painted is not None
            master, scene = painted
            source = ART / ("start-window.webp" if name == "start1" else "start-scenarios.webp")
            if name != "startsz1":
                master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = scene.relative_to(ROOT).as_posix()
            row["method"] = "Coastal start window and scenario selector with native text clearance"
        elif name.upper() in ILLUSTRATED_PANELS:
            assert painted is not None, name
            master, _ = painted
            source = ART / f"illustration-{name}.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Original illustration cropped for the native incident or landmark panel"
        elif painted is not None:
            im, source = painted
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Original coastal painting, cropped to native canvas"
        elif name == "credits":
            im = credits_card((w, h), en)
            source = ART / f"credits-{'en' if en else 'de'}.webp"
            credits_card((w, h), en, PANEL_SCALE).save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution coastal artwork with localized credits"
        else:
            im = bitmap((w,h), name.upper(), key)
            row["method"] = "Procedural coastal art, native canvas size"
            if name == "infobox" or name.startswith(("ibbut", "ibblnk", "ibbrts")):
                row["method"] = "High-contrast business details and native controls"
            elif terrain:
                row["source"] = f"art/{TERRAIN_MASTER}"
                row["detailSource"] = "art/terrain-materials.webp"
                row["renderSheets"] = {"Grass": "art/grass.webp", "Beach and basalt": "art/coast.webp"}
                row["method"] = "8× terrain, road and river artwork with native slope masks"
            elif name == "gfxpalm2":
                row["source"] = "art/palm-grove.webp"
                row["detailSource"] = "art/map-palms.webp"
                row["method"] = "Eight prerendered coconut palms with ringed trunks and native masks"
            elif name == "granim2":
                row["source"] = "art/secondary-animations.webp"
                row["detailSource"] = "art/utility-wildlife-animations.webp"
                row["renderSheets"] = {
                    "Cranes, slides and lights": "art/venue-renders.webp",
                    "Hotels, sports and casino": "art/resort-animations.webp",
                }
                row["method"] = "334 prerendered frames for wildlife, utilities, construction, sports and entertainment, plus terrain outlines"
            elif name == "groundan":
                row["source"] = "art/sport-animations.webp"
                row["detailSource"] = "art/island-activities.webp"
                row["method"] = "Prerendered tennis rallies, sharks, whales and piranhas in 62 × 32 frames"
            elif name == "auto":
                row["source"] = "art/transport-and-map-animations.webp"
                row["detailSource"] = "art/fleet-renders.webp"
                row["method"] = "Prerendered aircraft, boats, road traffic, cyclists, windsurfers and demolition, plus terrain arrows and incident effects"
            elif name == "gfxhaus9":
                row["source"] = "art/building-details.webp"
                row["method"] = "Prerendered 3D lodgings, piers, landmarks, construction sites, leisure venues, rentals and bridges"
                row["detailSource"] = "art/dune-campsite.webp"
                row["renderSheets"] = {
                    "Nine landmark models": "art/landmark-renders.webp",
                    "Resort buildings and grounds": "art/resort-buildings.webp",
                    "Park palm, worksite and utilities": "art/island-services.webp",
                    "Bungalows, hotel, piers and construction": "art/resort-renders.webp",
                    "River and sea bridges": "art/bridges.webp",
                    "Leisure venues": "art/leisure-facilities.webp",
                    "Surf rental hut": "art/surf-rental.webp",
                }
            elif name == "gfxhaus5":
                row["source"] = "art/airfield-layouts.webp"
                row["detailSource"] = "art/airport-terminals.webp"
                row["renderSheets"] = {"Small airfield terminals": "art/airfield-terminals.webp"}
                row["method"] = "Six isometric airport tiers with dedicated runways and prerendered 3D terminals"
            elif name == "gfxhaus6":
                row["source"] = "art/sports-landscaping.webp"
                row["method"] = "Prerendered 3D sports grounds and gardens and landscape features"
                row["detailSource"] = "art/landscape-features.webp"
                row["renderSheets"] = {"Tennis courts, pools and gardens": "art/sports-facilities.webp"}
            elif name == "gfxhaus1":
                row["source"] = "art/commercial-buildings.webp"
                row["detailSource"] = "art/palm-renders.webp"
                row["renderSheets"] = {
                    "Restaurants and terraces": "art/dining-facilities.webp",
                    "Island shops": "art/shop-facilities.webp",
                    **{label: f"art/{name}.webp" for label, name, _, _ in DISTRICT_SHEETS},
                }
                row["method"] = "Prerendered 3D lodgings, enterprises, ports, event sites, visitors, restaurants, shops and palms"
            elif name.startswith("gfxhaus"):
                row["source"] = "art/resort-buildings.webp"
                row["method"] = "Prerendered 3D buildings with native sprite masks"
        if name.upper() in MENU_ICON_PANELS and "source" not in row:
            source = ART / f"control-{name}.webp"
            bitmap((w,h), name.upper(), key, PANEL_SCALE).save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Prerendered icons fitted to the native control bounds"
        # Keep exact RGB samples before palette reduction, including the shared animation patches.
        rgb = im
        if terrain:
            rgb = ground_atlas(im.size, ART / "terrain-materials.webp", truecolor=True)
        elif name in {"tvbild", "tvanim"}:
            _, rgb = monitor(im.size, name.upper(), ART, truecolor=True)
        elif name in {"auktbild", "auktanim"}:
            rgb = auction_art(name.upper(), im.size, ART / "harbor-auction.webp", truecolor=True)
        hd = (ROOT / "hd" / relative).with_suffix(".png")
        if rgb.getcolors(256) is None:
            hd.parent.mkdir(parents=True, exist_ok=True)
            rgb.convert("RGB").save(hd)
            row["truecolor"] = hd.relative_to(ROOT).as_posix()
        else:
            hd.unlink(missing_ok=True)
        if name in {"highscor", "highsco2"}:
            # Give the tiny medals enough palette weight to separate gold and bronze.
            swatch = ImageOps.expand(im, (0, 0, 96, 0))
            swatch.paste(im.crop((31, 48, 47, 96)).resize((96, 288), Image.Resampling.NEAREST), (im.width, 0))
            indexed = im.quantize(palette=swatch.quantize(colors=256), dither=Image.Dither.NONE)
        elif name.upper() in BUILDING_PREVIEW_KINDS or name == "granim2":
            indexed = im.quantize(colors=256, kmeans=2)
        else:
            indexed = im if im.mode == "P" else im.quantize(colors=256)
        if name.upper() in BACKGROUNDS or (
            painted is not None and (name.startswith(("bck", "tit")) or name.upper() in NEWS_SCENES or name.upper() in LANDMARK_PANELS or name.upper() in ILLUSTRATED_PANELS)
        ):
            indexed = im.quantize(palette=indexed, dither=Image.Dither.FLOYDSTEINBERG)
        indexed.save(path)
        if name in {"auto", "groundan", "granim2"}:
            comparison = preview.with_suffix(".comparison.png")
            actor_preview(name.upper(), indexed).save(comparison)
            row["comparisonPreview"] = comparison.relative_to(ROOT).as_posix()
        elif terrain or name.upper() in BUILDING_PREVIEW_KINDS:
            for key, atlas, suffix in (
                ("comparisonPreview", indexed, ".comparison.png"),
                ("comparisonTruecolor", rgb, ".comparison-rgb.png"),
            ):
                comparison = preview.with_suffix(suffix)
                rendered = terrain_preview(atlas) if terrain else building_preview(name.upper(), atlas, ART)
                rendered.save(comparison)
                row[key] = comparison.relative_to(ROOT).as_posix()
        (indexed.convert("RGB") if "source" in row else im).save(preview.with_suffix(".png"))
        row["preview"] = preview.with_suffix(".png").relative_to(ROOT).as_posix()
    elif kind == "ico":
        installer = name == "install"
        artwork = application_icon("install" if installer else "sailboat")
        write_icon(path, artwork)
        master = ART / ("installer-icon.webp" if installer else "island-icon.webp")
        artwork.save(master, lossless=True)
        row["source"] = master.relative_to(ROOT).as_posix()
        preview = preview.with_suffix(".png")
        artwork.resize((32, 32), Image.Resampling.LANCZOS).save(preview)
        row["preview"] = preview.relative_to(ROOT).as_posix()
        row["method"] = ("Download tray installer icon with Win16 frames" if installer else
                         "Sailboat icon with Win16 frames and a full-resolution master")
    elif kind == "score":
        path.write_bytes(bytes(10 * 7 * (3 * 21 + 4)))
        row["method"] = "Empty native high-score table"
    elif kind == "wav":
        rate = 11025 if relative.parts[0] == "SOUNDLO" else 22050
        if relative.parts[0].startswith(("SPRADEU","SPRACHE")):
            master_path = english.SPEECH_ALIASES.get(entry["path"], entry["path"])
            master = (SPEECH_MASTERS / master_path).with_suffix(".flac")
            speech_audio(master, path)
            row["source"] = master.relative_to(ROOT).as_posix()
            row["method"] = "Original bulletin, converted from lossless speech master"
        else:
            master = ART / f"{name}.flac"
            samples = None
            if name in FIELD_RECORDINGS:
                row["method"] = "Wildlife field recording from a 48 kHz lossless master"
            elif name in CUES:
                samples = render_cue(name, key)
                row["method"] = "Original interface cue from a 48 kHz lossless master"
            elif name in TRANSPORT_DURATIONS:
                samples = transport_sound(name, key)
                row["method"] = "Original transport sound from a 48 kHz lossless master"
            elif name == "brandung":
                samples = surf_audio(key)
                row["method"] = "Original harbor ambience from a 48 kHz lossless master"
            elif name in ISLAND_DURATIONS:
                samples = island_sound(name, key)
                row["method"] = "Original wildlife or venue effect from a 48 kHz lossless master"
            else:
                assert name in CONSTRUCTION_DURATIONS, name
                samples = construction_audio(name, key)
                row["method"] = "Original construction sound from a 48 kHz lossless master"
            if samples is None:
                pcm_input = ("-i", str(master))
            else:
                pcm_input = ("-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0")
                if relative.parts[0] == "SOUND":
                    ffmpeg(*pcm_input, str(master), input_data=samples)
            ffmpeg(*pcm_input, "-af", f"aresample={rate}:osf=u8:dither_method=triangular",
                   "-c:a", "pcm_u8", str(path), input_data=samples)
            row["source"] = master.relative_to(ROOT).as_posix()
    elif kind == "mid":
        score = SCORES[name]
        notes, end = arrange(score)
        path.write_bytes(midi(score, notes, end))
        master = ART / f"music-{name}.flac"
        audio_preview = preview.with_suffix(".ogg")
        ffmpeg("-f", "s16le", "-ar", str(MUSIC_RATE), "-ac", "2", "-i", "pipe:0", str(master),
               input_data=render(score, notes, end))
        ffmpeg("-i", str(master), "-c:a", "libopus", "-b:a", "112k", str(audio_preview))
        row["preview"] = audio_preview.relative_to(ROOT).as_posix()
        row["source"] = master.relative_to(ROOT).as_posix()
        row["method"] = f"Original arrangement · {score.title}"
    elif kind == "avi":
        w,h = entry["size"]
        master = movie(path,preview,(w,h),key,(english.CLIPS if en else CLIPS)[name])
        if master is not None:
            row["source"] = master.relative_to(ROOT).as_posix()
        row["preview"] = preview.with_suffix(".webm").relative_to(ROOT).as_posix()
        row["poster"] = preview.with_suffix(".png").relative_to(ROOT).as_posix()
        if name in {"sunflow","titel"}:
            setting = "coastal" if name == "sunflow" else "airstrip"
            row["method"] = f"Original animated {setting} scene and soundtrack, Cinepak and MS ADPCM"
        elif name in ENDING_SCENES:
            row["method"] = "Original ending illustration with animated camera, Cinepak"
        elif master is not None:
            row["method"] = "Original news illustration with animated camera, Cinepak"
        else:
            row["method"] = "Original animated coastal scene, Cinepak"
    elif kind in {"map", "his"}:
        source = ROOT / "terrain" / ("en" if en else "de") / relative.with_suffix(".json")
        source.parent.mkdir(parents=True, exist_ok=True)
        image = preview.with_suffix(".png")
        design(source, key + int(en), image)
        row["preview"] = image.relative_to(ROOT).as_posix()
        row["design"] = source.relative_to(ROOT).as_posix()
        if path.is_file():
            if name == "oeko":
                row["method"] = "Original island with a starter campground and parks placed and saved by the game"
            elif name in {"geld", "urlauber"}:
                row["method"] = "Original island with rival resorts placed and saved by the game"
            else:
                row["method"] = "Original island initialized and saved by the English build" if en else "Original island initialized and saved by the German build"
        else:
            row["method"] = "Original terrain design. Native save serialization pending."
            return row
    elif kind in {"dat", "txt"}:
        content = (TABLES if kind == "dat" else CAPTIONS).get(name.upper())
        if name == "hauspos":
            content = positions(ART)
        elif name in {"fontdat1", "fontdat2"}:
            font = text_font(1)
            chars = [bytes([i]).decode("cp1252",errors="replace") for i in range(256)]
            metrics = []
            for char in chars:
                glyph = char if char in GLYPHS and char != "_" else " "
                width = len(SYMBOLS[glyph][1][0]) + 2 if glyph in SYMBOLS else round(font.getlength(glyph, mode="1"))
                # Keep a blank column after the ink; the hinted advances let pairs such as vv and rt touch.
                ink = glyph_mask(glyph, font, 1).getbbox()
                advance = 3 if char == "_" else min(12, max(1, width, ink[2] + 1 if ink else 0))
                metrics.append(GLYPHS.index(glyph) if name == "fontdat1" else advance)
            content = ["".join(f"{value:5d}" for value in metrics[i:i+8]) for i in range(0,256,8)]
        if en:
            if name == "modatyp" and kind == "dat":
                content = english.ECONOMY
            elif name == "bauwahr" and kind == "dat":
                content = construction_weights(english.CAPTIONS["HAUSNAME"])
            elif kind == "txt":
                content = english.CAPTIONS.get(name.upper())
        if content is not None:
            lines(path, content)
            row["method"] = "New text or table values"
    if row["method"]:
        assert path.is_file() and path.stat().st_size > 0, relative
        row["status"] = "draft"
        row["file"] = path.relative_to(ROOT).as_posix()
        row["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return row


def main() -> None:
    district_atlas(ART)
    save_gallery(symbol_gallery(), ART / "menu-symbols.webp")
    save_gallery(terrain_master(ART), ART / TERRAIN_MASTER)
    inventory: list[Entry] = json.loads((ROOT / "inventory.json").read_text())
    overlay: list[Entry] = json.loads((ROOT / "english-inventory.json").read_text())
    assert all(entry.get("edition") == "English" for entry in overlay)
    inventory += overlay
    assert len({(r.get("edition"), r["path"].casefold()) for r in inventory}) == len(inventory)
    with ThreadPoolExecutor(max_workers=6) as workers:
        rows = list(workers.map(build,inventory))
    (ROOT / "catalog.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False)+"\n")
    print(f"{sum(row['status']=='draft' for row in rows)} drafts / {len(rows)} entries")


if __name__ == "__main__":
    main()
