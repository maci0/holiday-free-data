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
from contextlib import closing
from tempfile import TemporaryDirectory
import wave
from typing import TypedDict, NotRequired
from collections.abc import Sequence

from PIL import Image, ImageDraw, ImageFont, ImageOps

from art_export import save_gallery
from airfield_art import AIRFIELD_ATLAS_HEIGHT
from animation_art import ACTIVITY_ATLAS_HEIGHT, FIELD_ATLAS_HEIGHT, SHEETS, SECONDARY_ATLAS_HEIGHT, actor_preview, actor_sheets
from auction_art import auction_art, auction_images, auction_paddles
from building_art import BUILDING_PREVIEW_KINDS, DETAIL_ATLAS_HEIGHT, PLANT_RENDER_SHEETS, building_preview, building_sheet, construction_weights, district_atlas, palm_preview, palm_sheet, positions
from content import CAPTIONS, TABLES
from control_art import CONTROL_PANELS, LEGACY_PANEL_DESCRIPTIONS, PANEL_SCALE, SABOTAGE_ART, SCROLL_ARROWS, SCROLL_ART, SCROLL_THUMBS, STANDARD_CONTROL_ART, control, control_panel, sabotage_art, scrollbar_art
from construction_menu import BACKGROUNDS, CONSTRUCTION_CONTROLS, construction_background, build_menu_bitmap, construction_button
import english
from music import (
    PREVIEW_RATE as MUSIC_PREVIEW_RATE, RATE as MUSIC_RATE, SCORES, arrange, midi, render_arrangement,
)
from island_layout import design
from island_sounds import FIELD_RECORDINGS, ISLAND_DURATIONS, island_sound, surf_noise
from main_toolbar import TOOLBAR_STRIPS, application_icon, symbol, map_strip, symbol_gallery, toolbar
from news_ui import NEWS_ART, monitor
from settings_art import SETTINGS_ART, settings_art
from painted_art import (
    ENDING_SCENES, ILLUSTRATED_PANELS, LANDMARK_PANELS, SPLASH_TITLES, SPLASH_TITLE_MASTER,
    START_BACKDROPS, fit_panel, landmark_panel, painting, splash_title_master,
)
from overview_menu import OVERVIEW_ART, height_toggle, map_menu_bitmap, map_window_bitmap
from film_action import prepare_plate, render_action as render_painted_film
from film_water_action import WATER_FILMS, render_action as render_water_film
from film_camera import frame as frame_film
from cinema_frames import artwork_timeline, cinema_frames, cinema_insert_frames, frame_index
from cinema_shots import INSERTS, shots as cinema_shots
from film_intro_score import intro_audio
from film_timing import duration as film_duration, frame_rate as film_frame_rate
from film_sound import SCENES as FILM_SOUND_SCENES, soundtrack as film_soundtrack
from finance_menu import FINANCE_ART, FINANCE_PANELS, FINANCE_SCALE, finance_menu_bitmap, finance_panel
from flight_art import flight_sheet_hd2, flight_sheets
from info_box import INFO_BOX_ART, info_box_bitmap
from interface_sounds import CUES, SAMPLE_RATE, finish_effect, render_cue
from terrain_art import ground_atlas, terrain_atlas_2x
from terrain_preview import TERRAIN_ATLASES, TERRAIN_MASTER, terrain_master, terrain_preview
from transport_sounds import TRANSPORT_DURATIONS, transport_sound
from landscape_art import LANDSCAPE_ATLAS_HEIGHT
from district_art import DISTRICT_SHEETS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pack"
PREVIEWS = ROOT / "browser/previews"
ART = ROOT / "art"
SPEECH_MASTERS = ROOT / "speech"
MAP_ATLASES_2X = TERRAIN_ATLASES | BUILDING_PREVIEW_KINDS.keys() | {*SHEETS.values(), "GFXFLUG", "GFXPALM2"}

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
# Append letters supported by the original tables without moving existing cells.
GLYPHS = " " + "".join(chr(i) for i in range(33, 127)) + "äöüÄÖÜßéèàç°£ÉÈÊËÀÁÇáâêîô"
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
    cap_accent = scale > 1 and char in "ÉÈÊËÀÁ"
    padding = 4 * scale if cap_accent else 0
    mask = Image.new("1" if scale == 1 else "L", (14 * scale, 14 * scale + padding))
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
    draw.text((scale, TEXT_BASELINE * scale + padding), char, font=font, fill=255, anchor="ls")
    bounds = mask.getbbox()
    shift = min(scale, bounds[0]) if bounds else 0
    if cap_accent:
        accent = mask.crop((shift, 0, shift + 12 * scale, padding + 2 * scale))
        if accent_bounds := accent.getbbox():
            accent = accent.crop((0, accent_bounds[1], accent.width, accent_bounds[3]))
            accent = accent.resize((accent.width, 3 * scale // 2), Image.Resampling.LANCZOS)
            mask.paste(0, (0, padding, mask.width, padding + 2 * scale))
            mask.paste(accent, (shift, padding + scale // 8))
    mask = mask.crop((shift, padding, shift + 12 * scale, 14 * scale + padding))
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
    "É": ("E", 0, "....## ...#"),
    "È": ("E", 0, "..## ....#"),
    "Ê": ("E", 0, "...## ..#..#"),
    "Ë": ("E", 0, "..#..#"),
    "À": ("A", 0, "..## ....#"),
    "Á": ("A", 0, "....## ...#"),
    "Ç": ("C", 11, "...# ....# ..##"),
    "á": ("a", 1, "....## ...#"),
    "â": ("a", 1, "...## ..#..#"),
    "ê": ("e", 1, "...## ..#..#"),
    "ô": ("o", 1, "...## ..#..#"),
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
    assert len(GLYPHS) == len(set(GLYPHS)) and len(GLYPHS) * 12 <= size[0]
    assert size[1] == 14 * len(FONT_INKS)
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
        return actor_sheets(name, ART)[0]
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
    signal: list[float] = []
    for index, (swell, wash, foam) in enumerate(surf_noise(rng, 3 * SAMPLE_RATE)):
        t = index / SAMPLE_RATE
        rise = math.exp(-((t - .66) / .44) ** 2)
        breakers = (math.exp(-((t - .91) / .21) ** 2)
                    + .60 * math.exp(-((t - 1.30) / .19) ** 2)
                    + .29 * math.exp(-((t - 1.89) / .27) ** 2))
        retreat = math.exp(-((t - 1.69) / .93) ** 2)
        value = (.48 + 2.2 * rise + .8 * retreat) * swell
        value += (.10 + .63 * breakers + .38 * retreat) * (wash - swell)
        value += (.24 * breakers + .13 * retreat) * (foam - wash)
        signal.append(value * min(1., t / .19, (3 - t - 1 / SAMPLE_RATE) / .46))
    return finish_effect(signal, -25.5)


CONSTRUCTION_DURATIONS = {
    "hammer": 1.367, "saege": 1.667, "abris18b": 2.113, "kreisse": 1.5,
    "pressl": 1.623, "kranku": 1.604, "crashku1": 1.234,
}

# Onset, resonance, decay and level of each impact.
CONSTRUCTION_IMPACTS = {
    "hammer": ((.067, 198, .044, .86), (.346, 233, .027, .62),
               (.585, 171, .054, 1.), (1.032, 203, .039, .77)),
    "abris18b": ((.09, 82, .094, .76), (.31, 65, .126, 1.), (.425, 112, .048, .37),
                 (.69, 74, .104, .79), (.98, 115, .046, .45), (1.18, 91, .075, .55),
                 (1.29, 132, .036, .33), (1.52, 107, .092, .39)),
    "crashku1": ((.043, 710, .013, .81), (.072, 482, .020, .56), (.122, 1050, .008, .49),
                (.209, 186, .092, 1.), (.30, 550, .019, .40), (.48, 148, .118, .68),
                (.561, 363, .021, .34), (.735, 192, .097, .45)),
}


def construction_audio(name: str, key: int) -> bytes:
    rate = SAMPLE_RATE
    duration = CONSTRUCTION_DURATIONS[name]
    rng = random.Random(key)
    signal: list[float] = []
    low = mid = high = phase = 0.
    impacts = CONSTRUCTION_IMPACTS.get(name, ())
    sharp_contact = name in ("hammer", "crashku1")
    length = round(duration * rate)
    for index in range(length):
        t = index / rate
        noise = rng.uniform(-1, 1)
        low += .018 * (noise - low)
        mid += .095 * (noise - mid)
        high += .30 * (noise - high)
        body = mid - low
        grit = high - mid
        if name == "saege":
            stroke, age = divmod(t, .46)
            travel = math.sin(math.pi * age / .46)
            pressure = .72 if int(stroke) % 2 else 1.
            teeth = .76 + .24 * math.sin(TAU * (33 * t - .74 * math.cos(TAU * age / .46)))
            drag = .83 * body + (.13 + .15 * travel) * grit + .40 * low
            value = pressure * travel ** 1.5 * teeth * drag
        elif name == "kreisse":
            speed = min(1., t / .3, (duration - t) / .45)
            load = math.exp(-((t - .55) / .17) ** 2) + .77 * math.exp(-((t - .94) / .19) ** 2)
            phase += TAU * (92 + 264 * speed - 49 * load) / rate
            motor = .066 * math.sin(phase) + .035 * math.sin(2 * phase) + .016 * math.sin(5 * phase)
            cut = (1.04 * body + .67 * grit) * (.72 + .28 * math.sin(7 * phase)) + .78 * low
            value = math.tanh(speed * (motor + (.23 + 1.55 * load) * cut) / .77)
        elif name == "pressl":
            value = 0.
            for onset, strokes, period, pressure in ((.079, 7, .053, .87), (.543, 9, .044, 1.),
                                                      (1.106, 7, .056, .76)):
                age = t - onset
                if 0. <= age < strokes * period:
                    stroke, age = divmod(age, period)
                    pitch = 268 + 22 * math.sin(2.9 * stroke)
                    piston = .54 * math.sin(TAU * (pitch * age - 1470 * age ** 2))
                    piston += .28 * math.sin(TAU * 2.37 * pitch * age)
                    exhaust = (.58 * body + .28 * grit) * math.exp(-age / .020)
                    value = pressure * min(1., age / .0015, (period - age) / .005) * (
                        piston * math.exp(-age / .017) + exhaust + .38 * low
                    )
                    break
        elif name == "kranku":
            load = min(1., t / .24, (duration - t) / .36)
            phase += TAU * (46 + 21 * load + 3 * math.sin(TAU * .79 * t)) / rate
            age = ((10 * t - .32 * math.sin(TAU * .89 * t)) % 1.) / 10
            gear = .17 * math.sin(phase) + .10 * math.sin(phase * 2) + .94 * low + .15 * body
            pawl = (.66 * grit + .18 * math.sin(TAU * 942 * age)) * math.exp(-age / .012)
            value = load * (gear + min(1., age / .0018) * pawl)
        else:
            value = 0.
            for start, pitch, decay, level in impacts:
                age = t - start
                if not 0. <= age < .98:
                    continue
                ring = TAU * pitch * age
                gain = level * min(1., age / .0018, (.98 - age) / .08)
                if name == "hammer":
                    knock = (.27 * math.sin(ring) + .12 * math.sin(ring * 2.77)) * math.exp(-age / .023)
                    knock += .96 * body + 1.13 * low
                    contact = 1.36 * grit + .26 * (noise - high) + .15 * math.sin(ring * 6.13)
                    impact = contact * math.exp(-age / .009)
                elif name == "crashku1":
                    vibration = (.17 * math.sin(ring) + .072 * math.sin(ring * 2.61)) * math.exp(-age / .018)
                    rattle = .67 + .33 * math.sin(TAU * (43 + pitch / 9) * age)
                    knock = vibration + rattle * (1.31 * body + .62 * low + .57 * grit)
                    impact = (1.23 * grit + .20 * (noise - high)) * math.exp(-age / .008)
                else:
                    knock = .49 * math.sin(ring / (1. + 2.4 * age)) + .13 * math.sin(ring * 2.25)
                    scatter = .65 + .35 * math.sin(TAU * (29 + pitch / 8) * age)
                    impact = (1.30 * low + .57 * body + .24 * grit) * scatter * math.exp(-age / (2.3 * decay))
                value += gain * (knock * math.exp(-age / decay) + impact)
            if sharp_contact:
                value = math.tanh(value / .26)
        signal.append(value * min(1., t / .008, (length - 1 - index) / (.075 * rate)))
    rms_db = -24.3 if sharp_contact else (-25. if impacts else -23.)
    return finish_effect(signal, rms_db)


def ffmpeg(*arguments: str, input_data: bytes | None = None) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *arguments],
                   input=input_data, check=True)


def speech_audio(master: Path, path: Path, *, hd: bool = False) -> None:
    rate = 24000 if hd else 22050
    ffmpeg("-i", str(master), "-af",
           "highpass=f=75,acompressor=threshold=0.06:ratio=3.2:attack=1:release=65:detection=peak,"
           "loudnorm=I=-18:TP=-3:LRA=6",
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
    if rate // 5 < onset < params.nframes:
        shift = (onset - rate // 8) * params.sampwidth
        # Move quiet lead-in to the end without shortening the monitor's playback.
        with wave.open(str(path), "wb") as audio:
            audio.setparams(params)
            audio.writeframes(samples[shift:] + (b"\0" if hd else b"\x80") * shift)
        # Older wave writers omit RIFF's pad byte after odd-length PCM data.
        raw = path.read_bytes()
        if len(raw) % 2:
            path.write_bytes(raw[:4] + struct.pack("<I", len(raw) - 7) + raw[8:] + b"\0")


NATIVE_FILM_AUDIO = ("-ac", "1", "-ar", "22050", "-c:a", "adpcm_ms", "-block_size", "256")
BROWSER_FILM_AUDIO = ("-c:a", "libopus", "-b:a", "96k")


def movie_method(name: str, illustrated: bool) -> str:
    if name in {"sunflow", "titel"}:
        return "Blender cinematic and original score, Cinepak and MS ADPCM"
    if name in ENDING_SCENES:
        action = "Original multishot animated ending scene"
    elif illustrated:
        action = "Original multishot animated news scene"
    else:
        action = "Original animated coastal scene"
    if name in INSERTS:
        action += " with a Blender cutaway"
    if name in FILM_SOUND_SCENES:
        return f"{action} and scene audio, Cinepak and MS ADPCM"
    return f"{action}, Cinepak"


def movie(
    path: Path, preview: Path, size: tuple[int, int], key: int, title: str, *, english: bool = False,
) -> Path | None:
    # Cinepak's 4x4 blocks require whole dimensions.
    w,h = (max(4,(n+3)//4*4) for n in size)
    name = path.stem.lower()
    intro = name in {"sunflow", "titel"}
    fps = film_frame_rate(name, path.parent.name)
    duration = film_duration(name, english=english)
    frame_count = round(fps * duration)
    if intro:
        font = ImageFont.truetype("DejaVuSerif-Bold.ttf", h // 14)
        shade = Image.new("L", (1, h))
        shade.putdata([round(224 * max(0., (y / h - .68) / .32) ** .85) for y in range(h)])
        dusk = Image.new("RGB", (w, h), "#102633")
        title_card = Image.new("RGBA", (w, h))
        draw = ImageDraw.Draw(title_card)
        center, line = w // 2, round(h * .83)
        for side in (-1, 1):
            draw.line((center + side * 9, line, center + side * w // 5, line), fill=SAND)
        draw.polygon(((center - 4, line), (center, line - 4), (center + 4, line), (center, line + 4)), fill=SAND)
        draw.text((center, h * .90), title, font=font, anchor="mm", fill="#fff4d1", stroke_width=1, stroke_fill=INK)
        title_start, _ = cinema_shots(name, english=english)[-1]
        title_fade = 1.3 if name == "sunflow" else 1.7
        if name == "sunflow" and not english:
            title_start += .1
        shade = shade.resize((w, h))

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
        _, first_shot = cinema_shots(name, english=english)[0]
        master = ART / "cinema" / f"{first_shot}.webp"
    elif background is not None:
        prepare_plate(background, name)
    assert intro or background is not None, name
    video = ("-c:v", "cinepak", "-max_strips", "1", "-max_extra_cb_iterations", "0", "-g", str(fps * 2))
    web = ("-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "31", "-cpu-used", "4", "-threads", "1",
           "-pix_fmt", "yuv420p")

    with TemporaryDirectory() as temp:
        arguments = [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-filter_threads", "1",
            "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{w}x{h}",
            "-framerate", str(fps), "-i", "pipe:0",
        ]
        sound = Path(temp) / "scene.wav"
        if intro:
            pcm = intro_audio(name, english=english)
            assert len(pcm) == 4 * round(MUSIC_RATE * duration), name
            with wave.open(str(sound), "wb") as writer:
                writer.setparams((2, 2, MUSIC_RATE, 0, "NONE", "not compressed"))
                writer.writeframes(pcm)
        elif name in FILM_SOUND_SCENES:
            film_soundtrack(name, key, sound)
        native_audio, web_audio = (), ()
        if sound.is_file():
            arguments.extend(("-i", str(sound)))
            native_audio = NATIVE_FILM_AUDIO
            web_audio = BROWSER_FILM_AUDIO + ("-ac", "1")
        native = Path(temp) / path.name if native_audio else path
        arguments.extend((*video, *native_audio, str(native), *web, *web_audio, str(preview.with_suffix(".webm"))))
        if intro:
            poster_frame = round((title_start + title_fade + .5) * fps)
            frames = cinema_frames(ART, name, (w, h), fps, frame_count, english=english)
        else:
            poster_frame = fps
            if insert := INSERTS.get(name):
                begin, end = (frame_index(time, fps) for time in insert)
                poster_frame = (begin + end) // 2
            frames = cinema_insert_frames(ART, name, (w, h), fps, frame_count)
        with closing(frames), subprocess.Popen(arguments, stdin=subprocess.PIPE) as encoder:
            assert encoder.stdin is not None
            try:
                for i, image in enumerate(frames):
                    seconds = i / fps
                    if image is not None:
                        im = image
                        if intro and seconds >= title_start:
                            fade = min(1., (seconds - title_start) / title_fade)
                            alpha = round(255 * fade * fade * (3 - 2 * fade))
                            im = Image.composite(dusk, im, shade.point(lambda level: level * alpha // 255))
                            im.paste(title_card, mask=title_card.getchannel("A").point(lambda level: level * alpha // 255))
                    else:
                        assert background is not None
                        plate = background.copy()
                        progress = i / (frame_count - 1)
                        if name in WATER_FILMS:
                            render_water_film(plate, name, progress)
                        else:
                            render_painted_film(plate, name, progress)
                        im = frame_film(plate, (w, h), name, seconds, int(duration))
                    if i == poster_frame:
                        poster = im.copy()
                        poster.thumbnail((320, 220), Image.Resampling.LANCZOS)
                        poster.save(preview.with_suffix(".png"))
                    encoder.stdin.write(im.tobytes())
            finally:
                encoder.stdin.close()
            if encoder.wait() != 0:
                raise subprocess.CalledProcessError(encoder.returncode, arguments)
        if native_audio:
            # Stream-copy the picture so AVI headers match the final soundtrack mux.
            ffmpeg(
                "-threads", "1", "-filter_threads", "1", "-i", str(native), "-i", str(sound),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", *native_audio, str(path),
            )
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
        panel_scale = 4 if name.upper() in START_BACKDROPS else 1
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
            scene, animation = auction_images(room, 4)
            if name == "auktbild":
                source = ART / "auction-stage.webp"
                scene.save(source, lossless=True)
                row["renderSheets"] = {"Harbor auction room": room.relative_to(ROOT).as_posix()}
            else:
                source = ART / "auction-animation.webp"
                animation.save(source, lossless=True)
                row["renderSheets"] = {"Harbor auction room": room.relative_to(ROOT).as_posix()}
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = "art/auctioneer.webp"
            row["method"] = ("Painted harbor auction stage with brass fittings and an animated presenter" if name == "auktbild"
                             else "Palette-matched 4× animation master for the presenter, gavel and bell")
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
            row["method"] = LEGACY_PANEL_DESCRIPTIONS.get(
                name.upper(), "Full-resolution control artwork fitted to native dimensions",
            )
            if name == "auktion1":
                row["detailSource"] = "art/auctioneer.webp"
            elif name == "kannweg":
                row["detailSource"] = f"art/{SPLASH_TITLE_MASTER}"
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
        elif name.upper() in LANDMARK_PANELS:
            master, triptych = landmark_panel(name.upper(), ART)
            source = ART / f"illustration-{name}.webp"
            master.save(source, lossless=True)
            im = fit_panel(master, (w, h))
            row["source"] = source.relative_to(ROOT).as_posix()
            row["detailSource"] = triptych.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution landmark panel fitted to the native viewport"
        elif painted is not None:
            im, source = painted
            row["source"] = source.relative_to(ROOT).as_posix()
            if name.upper() in SPLASH_TITLES:
                row["detailSource"] = "art/airstrip.webp"
                row["method"] = "Gilt enamel title lettering over the airstrip painting"
            else:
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
                row["renderSheets"] = PLANT_RENDER_SHEETS
                row["method"] = "Seven coconut palms, two young palms and a flowering cactus with native masks"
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
                row["renderSheets"] = {
                    "Small airfield terminals": "art/airfield-terminals.webp",
                    "Bicycle rental and bungalows": "art/resort-buildings.webp",
                }
                row["method"] = "Six airport tiers and a bicycle rental kiosk with prerendered 3D details"
            elif name == "gfxhaus6":
                row["source"] = "art/sports-landscaping.webp"
                row["method"] = "Prerendered soccer pitch, tennis court, pools, miniature golf, parks and landscape features"
                row["detailSource"] = "art/landscape-features.webp"
                row["renderSheets"] = {"Soccer, tennis, swimming, miniature golf and gardens": "art/sports-facilities.webp"}
            elif name == "gfxhaus1":
                row["source"] = "art/commercial-buildings.webp"
                row["detailSource"] = "art/palm-renders.webp"
                row["renderSheets"] = {
                    "Restaurants and terraces": "art/dining-facilities.webp",
                    "Island shops": "art/shop-facilities.webp",
                    **PLANT_RENDER_SHEETS,
                    **{label: f"art/{name}.webp" for label, name, _, _ in DISTRICT_SHEETS},
                }
                row["method"] = "Prerendered 3D lodgings, enterprises, ports, event sites, beach life, restaurants, shops, palms and a flowering cactus"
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
        if name in {"auktion2", "second"} or rgb.getcolors(256) is None:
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
        elif name.upper() in BUILDING_PREVIEW_KINDS or name.upper() in ILLUSTRATED_PANELS or name == "granim2":
            indexed = im.quantize(colors=256, kmeans=2)
        else:
            indexed = im if im.mode == "P" else im.quantize(colors=256)
        if name.upper() in BACKGROUNDS or (painted is not None and name.startswith(("bck", "tit"))):
            indexed = im.quantize(palette=indexed, dither=Image.Dither.FLOYDSTEINBERG)
        indexed.save(path)
        if name in {"auto", "groundan", "granim2"}:
            comparison = preview.with_suffix(".comparison.png")
            actor_preview(name.upper(), indexed).save(comparison)
            row["comparisonPreview"] = comparison.relative_to(ROOT).as_posix()
        elif terrain or name == "gfxpalm2" or name.upper() in BUILDING_PREVIEW_KINDS:
            for key, atlas, suffix in (
                ("comparisonPreview", indexed, ".comparison.png"),
                ("comparisonTruecolor", rgb, ".comparison-rgb.png"),
            ):
                comparison = preview.with_suffix(suffix)
                if terrain:
                    rendered = terrain_preview(atlas)
                elif name == "gfxpalm2":
                    rendered = palm_preview(atlas)
                else:
                    rendered = building_preview(name.upper(), atlas, ART)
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
                row["method"] = ("Original bicycle bell from a 48 kHz lossless master" if name == "chikli8b" else
                                 "Original interface cue from a 48 kHz lossless master")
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
            # Float conversion keeps silence centered when quantizing to unsigned PCM.
            audio_filter = (f"aformat=sample_fmts=fltp,aresample={rate}:osf=u8:"
                            "dither_method=triangular:dither_scale=0.5")
            if name in FIELD_RECORDINGS:
                gain_db = {"moew2": -2, "elefant": -5}.get(name, -4)
                audio_filter = f"volume={gain_db}dB,{audio_filter}"
            ffmpeg(*pcm_input, "-af", audio_filter,
                   "-c:a", "pcm_u8", str(path), input_data=samples)
            row["source"] = master.relative_to(ROOT).as_posix()
    elif kind == "mid":
        score = SCORES[name]
        notes, end = arrange(score)
        path.write_bytes(midi(score, notes, end))
        master = ART / f"music-{name}.flac"
        audio_preview = preview.with_suffix(".ogg")
        ffmpeg("-f", "s16le", "-ar", str(MUSIC_PREVIEW_RATE), "-ac", "2", "-i", "pipe:0",
               "-compression_level", "8", str(master), input_data=render_arrangement(score, notes, end))
        ffmpeg("-i", str(master), "-c:a", "libopus", "-b:a", "64k", "-vbr", "off",
               "-fflags", "+bitexact", str(audio_preview))
        row["preview"] = audio_preview.relative_to(ROOT).as_posix()
        row["source"] = master.relative_to(ROOT).as_posix()
        row["method"] = f"Original arrangement · {score.title}"
    elif kind == "avi":
        w,h = entry["size"]
        master = movie(path, preview, (w, h), key, (english.CLIPS if en else CLIPS)[name], english=en)
        if name in {"sunflow", "titel"}:
            row["introShots"] = artwork_timeline(name, english=en)
        elif name in INSERTS:
            row["insert"] = list(INSERTS[name])
        if master is not None:
            row["source"] = master.relative_to(ROOT).as_posix()
        row["preview"] = preview.with_suffix(".webm").relative_to(ROOT).as_posix()
        row["poster"] = preview.with_suffix(".png").relative_to(ROOT).as_posix()
        row["method"] = movie_method(name, master is not None)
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
                content = construction_weights(english.ENGLISH_BUILDINGS)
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


def build_map_sidecars(rows: list[dict[str, object]]) -> None:
    with TemporaryDirectory(prefix=".map-2x-", dir=ROOT) as temporary:
        staged = Path(temporary)
        outputs = []
        for row in rows:
            relative = Path(str(row["path"]))
            name = relative.stem
            if relative.parent != Path("GRAFIK") or relative.suffix != ".BMP" or name not in MAP_ATLASES_2X:
                continue
            native = ROOT / str(row["file"])
            with Image.open(native) as image:
                size = image.size
            if name in TERRAIN_ATLASES:
                sheet = terrain_atlas_2x(size, ART / "terrain-materials.webp")
            elif name in BUILDING_PREVIEW_KINDS:
                sheet = building_sheet(size, seed(name), ART, name, scale=2)
            elif name == "GFXPALM2":
                sheet = palm_sheet(size, ART / "palm-grove.webp", scale=2)
            elif name == "GFXFLUG":
                with Image.open(ART / "flight-harbor-atlas.webp") as master:
                    sheet = flight_sheet_hd2(master)
            else:
                _, sheet = actor_sheets(name, ART, write_gallery=False)
            assert sheet.mode == "RGB" and sheet.size == (2 * size[0], 2 * size[1]), relative
            path = (Path("hd2") / relative).with_suffix(".png")
            sheet.save(staged / path.name)
            outputs.append((row, path))
        assert len(outputs) == len(MAP_ATLASES_2X) and {path.stem for _, path in outputs} == MAP_ATLASES_2X
        (ROOT / "hd2/GRAFIK").mkdir(parents=True, exist_ok=True)
        for row, path in outputs:
            (staged / path.name).replace(ROOT / path)
            row["truecolor2"] = path.as_posix()


def main() -> None:
    with Image.open(ART / "airstrip.webp") as airstrip:
        splash_title_master(airstrip).save(ART / SPLASH_TITLE_MASTER, lossless=True)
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
    build_map_sidecars(rows)
    (ROOT / "catalog.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False)+"\n")
    print(f"{sum(row['status']=='draft' for row in rows)} drafts / {len(rows)} entries")


if __name__ == "__main__":
    main()
