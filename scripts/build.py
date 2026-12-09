"""Render the replacement pack and browser previews from format metadata."""
from io import BytesIO
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import struct
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import wave
from typing import TypedDict, NotRequired
from collections.abc import Sequence

from PIL import Image, ImageDraw, ImageFont, ImageOps

from airfield_art import AIRFIELD_ATLAS_HEIGHT
from animation_art import ACTIVITY_ATLAS_HEIGHT, FIELD_ATLAS_HEIGHT, SHEETS, SECONDARY_ATLAS_HEIGHT, actor_preview, actor_sheet
from auction_art import auction_art, auction_paddles
from building_art import DETAIL_ATLAS_HEIGHT, building_sheet, construction_weights, palm_sheet
from content import CAPTIONS, TABLES
from control_art import CONTROL_PANELS, PANEL_SCALE, SABOTAGE_ART, SCROLL_ART, STANDARD_CONTROL_ART, control, control_panel, sabotage_art, scrollbar_art
from construction_menu import BACKGROUND_COLORS, CONSTRUCTION_CONTROLS, construction_background, build_menu_bitmap, construction_button
import english
from music import RATE as MUSIC_RATE, SCORES, TICKS, arrange, midi, render
from island_layout import design
from island_sounds import ISLAND_DURATIONS, island_sound
from main_toolbar import TOOLBAR_STRIPS, map_strip, symbol_gallery, toolbar
from news_ui import NEWS_ART, monitor
from settings_art import SETTINGS_ART, settings_art
from painted_art import ENDING_SCENES, ILLUSTRATED_PANELS, LANDMARK_PANELS, NEWS_SCENES, painting
from overview_menu import OVERVIEW_ART, height_toggle, map_menu_bitmap, map_window_bitmap
from finance_menu import FINANCE_ART, FINANCE_PANELS, FINANCE_SCALE, finance_menu_bitmap, finance_panel
from flight_art import flight_sheets
from info_box import INFO_BOX_ART, info_box_bitmap
from interface_sounds import CUES, SAMPLE_RATE, render_cue
from terrain_art import ground_atlas
from transport_sounds import TRANSPORT_DURATIONS, transport_sound
from landscape_art import LANDSCAPE_ATLAS_HEIGHT
from commercial_art import COMMERCIAL_ATLAS_HEIGHT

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
    "IBBRTSPR", "KOMPKN", "KOMPKNPR", "KAMERA2", "KAMERA2A", "KAMERA2B", "KOMPNO", "KOMPNOPR", "KOMPOS",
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


def credits_card(size: tuple[int, int], key: int, english: bool, scale: int = 1) -> Image.Image:
    """The game shows credits.bmp as is, so the credit text is part of the picture."""
    image = postcard(size, key, scale=scale)
    w, _ = image.size
    panel = Image.new("RGBA", image.size)
    ImageDraw.Draw(panel).rounded_rectangle(
        (60 * scale, 24 * scale, w - 60 * scale - 1, 159 * scale - 1),
        radius=6 * scale, width=scale, fill=(24, 44, 54, 225), outline="#a58c5d",
    )
    image.paste(panel, (0, 0), panel)
    draw = ImageDraw.Draw(image)
    title, *lines = CREDIT_LINES[english]
    draw.text((w // 2, 52 * scale), title, font=ImageFont.truetype("DejaVuSans-Bold.ttf", 22 * scale),
              fill="#fce0a4", anchor="mm")
    body = ImageFont.truetype("DejaVuSans.ttf", 14 * scale)
    for row, line in enumerate(lines):
        draw.text((w // 2, (84 + 20 * row) * scale), line, font=body, fill="#e3efe9", anchor="mm")
    return image


# Hand-tuned masks distinguish similar characters and fill out the Latin-1 glyphs.
SYMBOLS = {
    "I": (3, ("111", "010", "010", "010", "010", "010", "010", "010", "111")),
    "l": (3, ("010", "010", "010", "010", "010", "010", "010", "010", "011")),
    "1": (3, ("001100", "010100", "000100", "000100", "000100", "000100", "000100", "000100", "011110")),
    "0": (3, ("001100", "010010", "100001", "100001", "101001", "100001", "100001", "010010", "001100")),

    "ß": (3, ("0110", "1001", "1001", "1010", "1001", "1001", "1001", "1001", "1010")),
    "°": (3, ("010", "101", "010")),
    "£": (3, ("001110", "010001", "010000", "010000", "111100", "010000", "010000", "100000", "111111")),
}


def glyph_mask(char: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, scale: int) -> Image.Image:
    mask = Image.new("1" if scale == 1 else "L", (12 * scale, 14 * scale))
    draw = ImageDraw.Draw(mask)
    if char in SYMBOLS:
        top, rows = SYMBOLS[char]
        for y, row in enumerate(rows, top):
            for x, pixel in enumerate(row, 1):
                if pixel == "1":
                    draw.rectangle((x * scale, y * scale, (x + 1) * scale - 1, (y + 1) * scale - 1), fill=255)
        return mask
    base, *marks = unicodedata.normalize("NFD", char)
    draw.text((scale, 0), base, font=font, fill=255)
    if (ink := mask.getbbox()) and ink[0] < scale:
        # The face draws some letters, such as x, flush left; keep the blank column the others have.
        shifted = Image.new(mask.mode, mask.size)
        shifted.paste(mask, (scale - ink[0], 0))
        mask, draw = shifted, ImageDraw.Draw(shifted)
    if marks:
        bounds = mask.getbbox()
        assert bounds is not None
        left, top, right, _ = bounds
        middle = ((left + right) // (2 * scale)) * scale
        accent = max(0, top // scale - 2) * scale
        if marks[0] == "\u0308":
            for x in (middle - 2 * scale, middle + 2 * scale):
                if scale == 1:
                    draw.point((x, accent), fill=255)
                else:
                    draw.ellipse((x, accent, x + scale - 1, accent + scale - 1), fill=255)
        elif marks[0] == "\u0327":
            draw.line((middle, 11 * scale, middle + scale, 12 * scale, middle, 13 * scale), fill=255, width=scale)
        elif marks[0] == "\u0301":
            draw.line((middle - scale, accent + scale, middle + scale, accent), fill=255, width=scale)
        else:
            draw.line((middle - scale, accent, middle + scale, accent + scale), fill=255, width=scale)
    return mask


def font_atlases(size: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    scale = 4
    native = Image.new("RGB", size)
    master = Image.new("RGB", (size[0] * scale, size[1] * scale))
    ImageDraw.Draw(native).rectangle((0, 0, size[0] - 1, 13), fill="white")
    ImageDraw.Draw(master).rectangle((0, 0, master.width - 1, 14 * scale - 1), fill="white")
    font = ImageFont.load_default(size=12 * scale)
    hinted_font = ImageFont.load_default(size=12)
    for index, glyph in enumerate(GLYPHS):
        coverage = glyph_mask(glyph, font, scale)
        # Render directly to the Win16 mask so one-pixel strokes stay aligned.
        silhouette = glyph_mask(glyph, hinted_font, 1)
        for band in range(12):
            # Colour 7 marks the selected business-directory row, like colour 11 in the sabotage list.
            shade = ("black" if band == 0 else "#efa08a" if band in (7, 11) else
                     (SAND, FOAM, "#ffffff", INK)[band % 4])
            native.paste(shade, (index * 12, band * 14), silhouette)
            master.paste(shade, (index * 12 * scale, band * 14 * scale), coverage)
    return native, master


def bitmap(size: tuple[int, int], name: str, key: int) -> Image.Image:
    w, h = size
    # HELP backs the toolbar hover hint, so it stays plain for the light caption text.
    if name in TOOLBAR_STRIPS:
        return map_strip(size, name in {"MENULEI3", "HELP"})
    if name in INFO_BOX_ART:
        return info_box_bitmap(size, name)
    if name in {"BAUWIN1","BAUWIN2"}:
        return build_menu_bitmap(size)
    if name in {"BMBUTPRE", "BMDREHBU", "BMDRBUPR", "BMUPPRES", "BMDOWNPR", "STKN", "STKNPR"}:
        return construction_button(size, name)
    if name in OVERVIEW_ART:
        return OVERVIEW_ART[name](size)
    if name in {"UEBIGUEB", "UESMAUEB", "UEBIGNS", "UESMANS"}:
        return map_window_bitmap(name, size)
    if name in {"UEBIGMEN","UESMAMEN","UEMENPRE"}:
        return map_menu_bitmap(size, name=="UEMENPRE")
    if name.startswith("GFXGROU"):
        return ground_atlas(size, ART / "terrain-materials.webp")
    if name == "GFXPALM2":
        return palm_sheet(size, ART / "island-services.webp")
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
    return control(size, name)


def island_icon() -> Image.Image:
    art = Image.new("RGB", (768, 768), "#173745")
    draw = ImageDraw.Draw(art)
    draw.rounded_rectangle((44, 44, 724, 724), radius=119, fill="#286970")
    draw.pieslice((44, 44, 724, 724), 195, 345, fill="#408e91")
    draw.ellipse((490, 123, 620, 253), fill="#ffcb70")
    draw.polygon(((180, 561), (295, 540), (386, 559), (563, 538), (648, 552),
                  (638, 599), (529, 615), (380, 624), (245, 611)), fill="#6bafa0")
    draw.polygon(((139, 517), (230, 488), (355, 496), (540, 484), (627, 506),
                  (546, 546), (228, 553)), fill="#163744")
    draw.polygon(((343, 153), (350, 470), (168, 460)), fill="#fff1cf")
    draw.polygon(((389, 218), (548, 451), (389, 472)), fill="#f6ad61")
    return art


def write_icon(path: Path, artwork: Image.Image) -> None:
    sizes = (16, 32, 48)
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


def harbor_audio(name: str, key: int) -> bytes:
    rate = 48000
    rng = random.Random(key)
    samples = bytearray()
    swell = foam = phase = 0.0
    for index in range(3 * rate):
        t = index / rate
        if name == "brandung":
            noise = rng.uniform(-1, 1)
            swell += .007 * (noise - swell)
            foam += .17 * (noise - foam)
            breaker = math.exp(-((t - 1.12) / .47) ** 2)
            wash = math.exp(-((t - 1.65) / .78) ** 2)
            value = 2.8 * wash * swell + 1.6 * breaker * (foam - swell)
        else:
            call = (t - .22) % .65
            pitch = 660 + 470 * math.exp(-((call - .15) / .11) ** 2)
            phase += TAU * pitch / rate
            onset = min(1, call / .04)
            decay = max(0, 1 - call / .36) ** 2
            voice = math.sin(phase) + .49 * math.sin(2 * phase) + .28 * math.sin(3 * phase)
            value = .42 * onset * decay * voice if .22 <= t < 2.3 else 0
        sample = value * min(1, t / .12, (3 - t) / .20)
        samples.extend(struct.pack("<h", round(24576 * max(-1, min(1, sample)))))
    return bytes(samples)


CONSTRUCTION_EFFECTS = {"hammer", "saege", "abris18b", "kreisse", "pressl", "kranku", "crashku1"}


def construction_audio(name: str, key: int) -> bytes:
    rate = 48000
    rng = random.Random(key)
    samples = bytearray()
    low = mid = 0.0
    impacts = {
        "hammer": (.12, .48, .91, 1.43),
        "abris18b": (.10, .27, .46, .78),
        "crashku1": (.12, .16, .42, .67, 1.08),
    }.get(name, ())
    phase = 0.0
    for index in range(3 * rate):
        t = index / rate
        noise = rng.uniform(-1, 1)
        low += .028 * (noise - low)
        mid += .20 * (noise - mid)
        if name == "saege":
            stroke = max(0.0, t - .1) % .56
            stroke_gain = math.sin(math.pi * stroke / .56) ** 2
            level = min(1.0, t / .16, max(0.0, (2.48 - t) / .24))
            teeth = .7 + .3 * math.sin(TAU * (49 * t + 1.2 * math.sin(TAU * t / .56)))
            value = level * stroke_gain * teeth * (.63 * (noise - low) + 1.15 * mid)
        elif name == "kreisse":
            speed = min(1.0, t / .28, max(0.0, (2.54 - t) / .5))
            phase += TAU * (90 + 540 * speed) / rate
            motor = math.sin(phase) + .32 * math.sin(phase * 3.0)
            value = speed * (.29 * motor + .42 * (noise - low))
        elif name == "pressl":
            pulse = math.sin(TAU * 6.5 * t)
            burst = math.exp(-((t - .55) / .27) ** 2) + .8 * math.exp(-((t - 1.6) / .39) ** 2)
            value = burst * (.59 * (noise - mid) + .30 * low * pulse)
        elif name == "kranku":
            load = min(1.0, t / .26, max(0.0, (2.65 - t) / .38))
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
        samples.extend(struct.pack("<h", round(24576 * max(-1, min(1, value)))))
    return bytes(samples)


def ffmpeg(*arguments: str, input_data: bytes | None = None) -> None:
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *arguments],
                   input=input_data, check=True)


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
    duration = 6 if intro else 3
    scene_name = {
        "haitauch": "HAI",
        "miss": "MSBIKINI",
        "oel": "OELPEST",
        "piranhas": "SAPIRANH",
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
            x,y = (w*2-view_w)//2,(h*2-view_h)//2
            im = background.crop((x,y,x+view_w,y+view_h)).resize((w,h),Image.Resampling.LANCZOS)
        if scene is None:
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
            score = SCORES["holiday"]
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
            h = COMMERCIAL_ATLAS_HEIGHT
        elif name == "gfxhaus9":
            h = DETAIL_ATLAS_HEIGHT
        elif name == "granim2":
            h = SECONDARY_ATLAS_HEIGHT
        elif name == "groundan":
            h = ACTIVITY_ATLAS_HEIGHT
        elif name == "auto":
            h = FIELD_ATLAS_HEIGHT
        panel_scale = ILLUSTRATED_PANELS.get(name.upper(), 1)
        painted = painting(name.upper(), (w * panel_scale, h * panel_scale), ART)
        if name == "aukthand":
            im, master = auction_paddles((w, h))
            source = ART / "auction-paddles.webp"
            master.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled bidder paddles and binary native transparency mask"
        elif name in {"auktbild", "auktanim"}:
            source = ART / "harbor-auction.webp"
            im = auction_art(name.upper(), (w, h), source)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = ("Painted harbor auction room" if name == "auktbild"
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
                title = name.upper() in {"MENULEI3", "HELP"}
                master = map_strip((w, h), title, PANEL_SCALE)
                im = map_strip((w, h), title)
                row["method"] = "Full-resolution toolbar strip fitted to native dimensions"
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
        elif name in {"button", "buttoff"}:
            high_res = toolbar((w, h), name == "button")
            im = high_res.resize((w, h), Image.Resampling.LANCZOS)
            source = ART / f"toolbar-{name}.webp"
            high_res.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled toolbar icons aligned to native hit rectangles"
        elif name in {"uehoebut", "uehoepre", "ueschbut", "ueschpre"}:
            master = height_toggle(name.upper())
            source = ART / f"{name}.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled overview control for slope or relief mode"
        elif name.upper() in BACKGROUND_COLORS:
            master = construction_background((w, h), name.upper(), key)
            surface = "grass" if name == "backgras" else "sand"
            source = ART / f"construction-{surface}.webp"
            master.save(source, lossless=True)
            im = master.resize((w, h), Image.Resampling.LANCZOS)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Supersampled terrain backdrop for the construction preview"
        elif name == "gfxflug":
            im, master = flight_sheets(ART, (w,h))
            source = ART / "flight-harbor-atlas.webp"
            master.save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Native airfield and harbor frames with a full-resolution atlas"
        elif name == "font":
            im, master = font_atlases((w, h))
            master.save(ART / "font-atlas.webp", lossless=True)
            row["source"] = "art/font-atlas.webp"
            row["method"] = "Grid-fitted Win16 bitmap type with an antialiased master"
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
            im = credits_card((w, h), key, en)
            source = ART / f"credits-{'en' if en else 'de'}.webp"
            credits_card((w, h), key, en, PANEL_SCALE).save(source, lossless=True)
            row["source"] = source.relative_to(ROOT).as_posix()
            row["method"] = "Full-resolution coastal artwork with localized credits"
        else:
            im = bitmap((w,h), name.upper(), key)
            row["method"] = "Procedural coastal art, native canvas size"
            if name == "infobox" or name.startswith(("ibbut", "ibblnk", "ibbrts")):
                row["method"] = "High-contrast business details and native controls"
            elif name.startswith("gfxgrou"):
                row["source"] = "art/terrain-materials.webp"
                row["method"] = "Dithered terrain and routes with masks matched to each slope"
            elif name == "gfxpalm2":
                row["source"] = "art/island-services.webp"
                row["method"] = "Painted palms with native sprite masks"
            elif name == "granim2":
                row["source"] = "art/secondary-animations.webp"
                row["method"] = "Resort, venue, wildlife and terrain selection animations at native dimensions"
            elif name == "groundan":
                row["source"] = "art/sport-animations.webp"
                row["method"] = "Tennis players, swimmers and marine wildlife in native animation frames"
            elif name == "auto":
                row["source"] = "art/transport-and-map-animations.webp"
                row["method"] = "Aircraft, harbor vessels, road traffic, terrain arrows, and incident effects in native frames"
            elif name == "gfxhaus9":
                row["source"] = "art/building-details.webp"
                row["method"] = "Leisure buildings, lodging, auction landmarks, piers, rentals, bridges, and construction sites"
                row["detailSource"] = "art/dune-campsite.webp"
            elif name == "gfxhaus5":
                row["source"] = "art/airfield-layouts.webp"
                row["detailSource"] = "art/airport-terminals.webp"
                row["method"] = "Six isometric airport tiers with dedicated runways and terminals"
            elif name == "gfxhaus6":
                row["source"] = "art/sports-landscaping.webp"
                row["method"] = "Sports facilities, park layouts, and landscape ornaments with native masks"
                row["detailSource"] = "art/landscape-features.webp"
            elif name == "gfxhaus1":
                row["source"] = "art/commercial-buildings.webp"
                row["detailSource"] = "art/resort-buildings.webp"
                row["method"] = "Distinct dining and shop buildings with native masks"
            elif name.startswith("gfxhaus"):
                row["source"] = "art/resort-buildings.webp"
                row["method"] = "Painted buildings with native sprite masks"
        if name.upper() in MENU_ICON_PANELS and "source" not in row:
            row["source"] = "art/menu-symbols.webp"
            row["method"] = "Original menu icons with high-resolution artwork and native hit areas"
        indexed = im if im.mode == "P" else im.quantize(colors=256)
        if name.upper() in BACKGROUND_COLORS or (
            painted is not None and (name.upper() in NEWS_SCENES or name.upper() in LANDMARK_PANELS or name.upper() in ILLUSTRATED_PANELS)
        ):
            indexed = im.quantize(palette=indexed, dither=Image.Dither.FLOYDSTEINBERG)
        indexed.save(path)
        if name in {"auto", "groundan", "granim2"}:
            comparison = preview.with_suffix(".comparison.png")
            actor_preview(name.upper(), indexed).save(comparison)
            row["comparisonPreview"] = comparison.relative_to(ROOT).as_posix()
        (indexed.convert("RGB") if "source" in row else im).save(preview.with_suffix(".png"))
        row["preview"] = preview.with_suffix(".png").relative_to(ROOT).as_posix()
    elif kind == "ico":
        artwork = island_icon()
        write_icon(path, artwork)
        master = ART / "island-icon.webp"
        artwork.save(master, lossless=True)
        row["source"] = master.relative_to(ROOT).as_posix()
        preview = preview.with_suffix(".png")
        artwork.resize((48, 48), Image.Resampling.LANCZOS).save(preview)
        row["preview"] = preview.relative_to(ROOT).as_posix()
        row["method"] = "Sailboat icon with Win16 frames and a full-resolution master"
    elif kind == "score":
        path.write_bytes(bytes(10 * 7 * (3 * 21 + 4)))
        row["method"] = "Empty native high-score table"
    elif kind == "wav":
        rate = 11025 if relative.parts[0] == "SOUNDLO" else 22050
        if relative.parts[0].startswith(("SPRADEU","SPRACHE")):
            master_path = english.SPEECH_ALIASES.get(entry["path"], entry["path"])
            master = (SPEECH_MASTERS / master_path).with_suffix(".flac")
            ffmpeg("-i",str(master),"-af","highpass=f=75,loudnorm=I=-18:TP=-2:LRA=6",
                   "-ac","1","-ar",str(rate),"-c:a","pcm_u8",str(path))
            with wave.open(str(path), "rb") as audio:
                params = audio.getparams()
                samples = audio.readframes(params.nframes)
            if samples.startswith(b"\x80" * (rate * 55 // 100)):
                onset = len(samples) - len(samples.lstrip(b"\x80"))
                if onset < len(samples):
                    shift = onset - rate // 10
                    # Preserve the monitor's playback duration and every audible sample.
                    with wave.open(str(path), "wb") as audio:
                        audio.setparams(params)
                        audio.writeframes(samples[shift:] + b"\x80" * shift)
            row["source"] = master.relative_to(ROOT).as_posix()
            row["method"] = "Original bulletin, converted from lossless speech master"
        else:
            master = ART / f"{name}.flac"
            if name in CUES:
                samples = render_cue(name, key)
                row["method"] = "Original interface cue from a 48 kHz lossless master"
            elif name in TRANSPORT_DURATIONS:
                samples = transport_sound(name, key)
                row["method"] = "Original transport sound from a 48 kHz lossless master"
            elif name in {"brandung", "moew2"}:
                samples = harbor_audio(name, key)
                row["method"] = "Original harbor ambience from a 48 kHz lossless master"
            elif name in ISLAND_DURATIONS:
                samples = island_sound(name, key)
                row["method"] = "Original wildlife or venue effect from a 48 kHz lossless master"
            else:
                assert name in CONSTRUCTION_EFFECTS, name
                samples = construction_audio(name, key)
                row["method"] = "Original construction sound from a 48 kHz lossless master"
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
        if name in {"fontdat1", "fontdat2"}:
            font = ImageFont.load_default(size=12)
            chars = [bytes([i]).decode("cp1252",errors="replace") for i in range(256)]
            metrics = []
            for char in chars:
                glyph = char if char in GLYPHS and char != "_" else " "
                base = unicodedata.normalize("NFD", glyph)[0]
                width = len(SYMBOLS[glyph][1][0]) + 1 if glyph in SYMBOLS else round(font.getlength(base))
                # Advance past the last inked column too, so wide letters such as S keep a gap.
                ink = glyph_mask(glyph, font, 1).getbbox()
                advance = 3 if char == "_" else min(12, max(1, width + 1, ink[2] if ink else 0))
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
    symbol_gallery().save(ART / "menu-symbols.webp", lossless=True)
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
