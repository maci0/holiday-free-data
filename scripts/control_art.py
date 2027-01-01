"""Draw period-appropriate beveled controls at their native dimensions."""
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from auction_art import auction_stage
from main_toolbar import application_icon, control_face, gradient, inlay, native_icon, symbol, title_bar

INK = "#333132"
HIGHLIGHT = "#f7f7f7"
PAPER = "#fcf5dc"
TITLE_FACE = "#552587"
PAPER_WHITE = "#fffefa"
BRASS = "#98652d"
# The red ink also has to read on the black status field, so the table rows stay pale.
STRIPE = "#e5eedb"
# Distance from the middle of the records window to the rules beside its heading.
RECORD_RULE_GAPS = {"HIGHSCOR": 72, "HIGHSCO2": 42}
TABLE_RULE = "#c7b18e"
# Black and white captions share these cells.
SELECTOR = "#687a74"
PLAYER_COLORS = {
    "BLAU":"#264da7", "CYAN":"#2799a7", "GELB":"#e7bb52", "GRUE":"#56804d",
    "LILA":"#7a5e94", "ORAN":"#d48a46", "ROSA":"#c37698", "ROT":"#b74b3e",
}


PLAYER_MAP = ("#4d9aff", "#46eae1", "#ffe257", "#89df5b", "#ce99ff", "#ff9c32",
              "#ff9dd0", "#ff5557", "#ffedc9", "#9fbad4", "#d6f46a", "#5fc894")
PLAYER_GRAPH = ("#144da5", "#006f83", "#926007", "#307300", "#762fbb", "#ad4700",
                "#ae2479", "#c01a18", "#734329", "#425369", "#626700", "#006442")

MAP_SCROLL_TRACKS = {
    "SCRONOSU": (True, 404, "up", "down"),
    "SCROWEOS": (False, 405, "left", "right"),
}
SCROLL_ARROWS = {
    "SCRBUTNO": ("up", True), "SCRBUTSU": ("down", True),
    "SCRBUTWE": ("left", True), "SCRBUTOS": ("right", True),
    **{name + suffix: (direction, bool(suffix))
       for name, direction in (("SCRLI", "left"), ("SCRRE", "right"),
                               ("OPTLI", "left"), ("OPTRE", "right"))
       for suffix in ("", "PR")},
    "MENUSCU": ("up", False), "MENUSCUP": ("up", True),
    "MENUSCD": ("down", False), "MENUSCDP": ("down", True),
}
SCROLL_THUMBS = {"SCROLLI", "OPTSCROL", "MENUSCLI"}
SCROLL_ART = set(MAP_SCROLL_TRACKS) | set(SCROLL_ARROWS) | SCROLL_THUMBS | {"SCRPANEL", "OPTPANEL", "MENUSCRL"}
SCROLL_SCALE = 8
PANEL_SCALE = 8


ART = Path(__file__).resolve().parents[1] / "art"


@cache
def hardware(size: int) -> tuple[Image.Image, ...]:
    with Image.open(ART / "medals.webp") as sheet:
        assert sheet.size == (8192, 2048) and sheet.mode == "RGBA"
        return tuple(sheet.crop((x, 0, x+2048, 2048)).resize((size, size), Image.Resampling.LANCZOS)
                     for x in range(0, 8192, 2048))


def navigation_icon(name: str, size: tuple[int, int], pressed: bool, scale: int) -> Image.Image:
    s = max(scale, PANEL_SCALE)
    width, height = size
    if name == "close":
        button = control_face(size, s, "dark-red" if pressed else "red").copy()
    else:
        button = Image.new("RGB", (width*s, height*s))
        bevel(button, (0, 0, width-1, height-1), pressed, s)
    w, h = button.size
    side = (min(size) - (5 if name == "close" else 3)) * s
    badge = symbol(name).resize((side, side), Image.Resampling.LANCZOS)
    alpha = badge.getchannel("A")
    x = (w - side) // 2
    y = (h - side) // 2 + (s // 2 if pressed else -s // 4)
    if name in {"up", "down", "left", "right", "rotate", "minimize"}:
        badge = ImageOps.colorize(badge.convert("L"), "#161e17", "#7c947c", "#254436", midpoint=146)
    shadow = alpha.filter(ImageFilter.GaussianBlur(s * .35))
    offset = s // 4 if pressed else s * 3 // 4
    button.paste("#6d5941", (x, y + offset), shadow.point(lambda alpha: alpha * 2 // 3))
    button.paste(badge, (x, y), alpha)
    if scale != s:
        button = button.resize((size[0] * scale, size[1] * scale), Image.Resampling.LANCZOS)
    return button


def scrollbar_art(size: tuple[int, int], name: str) -> Image.Image:
    scale = SCROLL_SCALE
    if name in SCROLL_ARROWS:
        direction, pressed = SCROLL_ARROWS[name]
        return navigation_icon(direction, size, pressed, scale)
    if name in SCROLL_THUMBS:
        assert size == (16, 16)
        # A dark column on each side keeps the knob apart from the arrow at the end of its travel.
        thumb = Image.new("RGB", (16*scale, 16*scale), "#232b25")
        bevel(thumb, (1, 0, 14, 15), False, scale, primary=True)
        draw = ImageDraw.Draw(thumb)
        for x in (5, 8, 11):
            draw.rectangle(scaled_bounds((x-1, 4, x-1, 11), scale), fill="#6d5636")
            draw.rectangle(scaled_bounds((x, 4, x, 11), scale), fill="#fff5da")
        return thumb.transpose(Image.Transpose.TRANSPOSE) if name == "MENUSCLI" else thumb
    w, h = (value * scale for value in size)
    vertical = size[0] < size[1]
    length, width = (h, w) if vertical else (w, h)
    with Image.open(ART / "scroll-rail.webp") as rail:
        assert rail.size == (8192, 320) and width == 16 * scale
        span = length * 20 // scale
        left = (rail.width - span) // 2
        track = rail.crop((left, 0, left + span, rail.height)).convert("RGB").resize(
            (length, width), Image.Resampling.LANCZOS)
    lining = ImageOps.colorize(track.convert("L"), "#232b25", "#c8af89", "#636e5c", midpoint=108)
    track = Image.blend(track, lining, .62)
    if vertical:
        track = track.transpose(Image.Transpose.TRANSPOSE)
    if name in MAP_SCROLL_TRACKS:
        vertical, extent, start, end = MAP_SCROLL_TRACKS[name]
        offset = (extent - 16) * scale
        track.paste(navigation_icon(start, (16, 16), False, scale), (0, 0))
        track.paste(navigation_icon(end, (16, 16), False, scale), (0, offset) if vertical else (offset, 0))
    return track


def scaled_bounds(box: tuple[int, int, int, int], scale: int) -> tuple[int, int, int, int]:
    left, top, right, bottom = box
    return left * scale, top * scale, (right + 1) * scale - 1, (bottom + 1) * scale - 1


def surface(size: tuple[int, int], scale: int) -> Image.Image:
    metal = control_face(size, scale, "panel").convert("L")
    return ImageOps.colorize(metal, "#433c35", "#fff6e1", "#b3aa97", midpoint=133)


def inset_panel(draw: ImageDraw.ImageDraw, box: tuple[int,int,int,int], scale: int) -> None:
    left,top,right,bottom = box
    for i, color in enumerate(("#f8edda", "#5a4f46", "#d6cbb8")):
        draw.rectangle(scaled_bounds((left+i,top+i,right-i,bottom-i),scale), fill=color)
    draw.rectangle(scaled_bounds((left+2,top+2,right-2,top+2),scale),fill="#a59a89")


def bevel(image: Image.Image, box: tuple[int, int, int, int], pressed: bool,
          scale: int = 1, *, primary: bool = False, lip: int = 0) -> None:
    """Draw a key. `lip` shows its front edge below the face where the game sets the caption high."""
    left, top, right, bottom = box
    if lip:
        ImageDraw.Draw(image).rounded_rectangle(scaled_bounds((left, bottom-lip-2, right, bottom), scale),
                                                radius=scale, fill="#8b775e", outline="#554732", width=scale)
        bottom -= lip
    size = (right-left+1, bottom-top+1)
    if pressed:
        face = "steel"
        palette = ("#999881", "#adad92", "#c2c2a7")
        light, bevel_left, shade, bevel_right = "#726b54", "#8a8269", "#e9d8ae", "#bba986"
    elif primary:
        face = "gold"
        palette = ("#f9edd3", "#e4cea1", "#cdb181")
        light, bevel_left, shade, bevel_right = "#fff5da", "#e2c295", "#9b7950", "#ad8b60"
    else:
        face = "silver"
        palette = ("#f0e7d5", "#ddd0b7", "#c0b298")
        light, bevel_left, shade, bevel_right = "#fff6e3", "#ded0b6", "#8b775e", "#9c8b72"
    grain = control_face(size, scale, face).convert("L")
    grain = ImageOps.colorize(grain, "#786653", "#fff9ec")
    field = Image.blend(gradient(grain.size, *palette), grain, .28)
    image.paste(field, (left*scale, top*scale))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle(scaled_bounds(box, scale), radius=scale,
                        outline="#554732", width=scale)
    for y, color in ((top+1, light), (bottom-1, shade)):
        d.rectangle(scaled_bounds((left+2, y, right-2, y), scale), fill=color)
    for x, color in ((left+1, bevel_left), (right-1, bevel_right)):
        d.rectangle(scaled_bounds((x, top+2, x, bottom-2), scale), fill=color)


def toggle_button(side: int, selected: bool, scale: int, *, radio: bool = False) -> Image.Image:
    s = max(scale, PANEL_SCALE)
    image = Image.new("RGB", (side*s, side*s))
    bevel(image, (0, 0, side-1, side-1), selected, s)
    draw = ImageDraw.Draw(image)
    socket = scaled_bounds((2, 2, side-3, side-3), s)
    well = (socket[0]+s, socket[1]+s, socket[2]-s, socket[3]-s)
    fill = "#294c3e" if selected else "#f0e6cd"
    if radio:
        draw.ellipse(socket, fill="#63543d")
        draw.ellipse(well, fill=fill, outline="#adc3a7" if selected else "#c7b694", width=s//2)
        if selected:
            center = image.width // 2
            radius = s * 2
            draw.ellipse((center-radius, center-radius, center+radius, center+radius),
                         fill="#f8eec7", outline="#aaa178", width=s//2)
    else:
        draw.rounded_rectangle(socket, radius=s, fill="#63543d")
        draw.rounded_rectangle(well, radius=s//2, fill=fill)
        if selected:
            stroke = [(int(x*side*s), int(y*side*s))
                      for x, y in ((.29, .50), (.44, .65), (.72, .34))]
            draw.line(stroke, fill="#162f25", width=5*s//2, joint="curve")
            draw.line(stroke, fill="#fff5d5", width=3*s//2, joint="curve")
    if s != scale:
        image = image.resize((side*scale, side*scale), Image.Resampling.LANCZOS)
    return image


SABOTAGE_ART = {"SAMENU", "SABUPR"}

LEGACY_PANEL_DESCRIPTIONS = {
    "AUKTION1": "Painted alternate auction stage with a 125-pixel lot opening",
    "AUKTION2": "Eight enamel auction swatches with solid color fields",
    "BILANZ3": "Inset accounting worksheets and totals",
    "BILANZ4": "Twin accounting worksheets with an enamel category rail",
    "BILANZ5": "Accounting comparison with four entries and an enamel category rail",
    "BILANZ6": "Accounting graph with an enamel category rail",
    "BILANZDF": "Double-entry accounting worksheet with an enamel category rail",
    "DATWIN1B": "File selector with inset list, scroll arrows and native button positions",
    "SABOWIN2": "Alternate sabotage panel with a 125-pixel picture opening",
    "KANNWEG": "Compact enamel title over the airstrip painting",
    "SECOND": "White scene buffer for saving actor backgrounds",
}

AUCTION_SWATCHES = ("#ffff00", "#ffa700", "#ff007f", "#b700ff",
                    "#ff73ff", "#00e3e3", "#0000ff", "#00ff77")


STANDARD_CONTROL_ART = {
    *LEGACY_PANEL_DESCRIPTIONS,
    "DATB1", "DATB1PR", "HIGHBU", "HIGHBUPR", "ICON",
    "KNOPFRU", "KOMP", "RECHTECK", "SPIELER", "STSTKN", "STSTKNPR",
    *(f"ST{hue}{suffix}" for hue in PLAYER_COLORS for suffix in ("", "PR")),
}



CONTROL_PANELS = {
    "EXITFORM", "BILBUTPR", "WASNUN", "PROZENT", "PROZENTP", "MENU", "MENUAUS",
    "MENUBU", "MENUBUPR", "AUKTLEIS", "AUKTFENS", "AUKTKNOP", "HIGHSCOR", "HIGHSCO2",
    "DATLISTE", "DATWIN1C", "DATWIN1D", "DATWIN2A", "SCHLRAHM", "SCHLUSS",
}


def close_icon(size: tuple[int, int], scale: int) -> Image.Image:
    return navigation_icon("close", size, False, scale)


def coast_print(image: Image.Image, box: tuple[int, int, int, int], painting: str,
                centering: tuple[float, float], scale: int) -> None:
    """Sepia print of a painting in a pinned frame, for corners the game leaves empty."""
    left, top, right, bottom = box
    size = ((right-left+1)*scale, (bottom-top+1)*scale)
    with Image.open(ART / painting) as source:
        view = ImageOps.fit(source.convert("L"), size, Image.Resampling.LANCZOS, centering=centering)
    image.paste(ImageOps.colorize(view, "#21362c", "#ffe9b8", "#9b8862", midpoint=141), (left*scale, top*scale))
    draw = ImageDraw.Draw(image)
    for inset, shade in enumerate(("#4e5139", "#bb955c", "#f1d5a3")):
        draw.rectangle(scaled_bounds((left+inset, top+inset, right-inset, bottom-inset), scale),
                       outline=shade, width=scale if inset < 2 else max(1, scale//2))
    for x in (left+4, right-4):
        for y in (top+4, bottom-4):
            pin = inlay(7, 5*scale)
            image.paste(pin, ((x-2)*scale, (y-2)*scale), pin)


def medal(row: int, side: int) -> Image.Image:
    """The medal without its ribbon, which blurs in a 16-pixel table row, sharpened at the native size."""
    disc = hardware(2048)[row].crop((272, 494, 1772, 1994))
    mask = Image.new("L", disc.size)
    ImageDraw.Draw(mask).ellipse((0, 0, 1499, 1499), fill=255)
    disc.putalpha(mask)
    disc = disc.resize((side, side), Image.Resampling.LANCZOS)
    face = disc.convert("RGB").filter(ImageFilter.UnsharpMask(side / 14, 130, 0))
    face.putalpha(disc.getchannel("A"))
    return ImageEnhance.Brightness(face).enhance(1.15)


def panel_badge(image: Image.Image, icon: str, left: int, right: int, y: int, scale: int) -> None:
    """Enamel pictogram between two engraved rules."""
    draw = ImageDraw.Draw(image)
    x = (left+right)//2
    for start, end in ((left, x-15), (x+15, right)):
        for dy, color in enumerate(("#6c5744", "#fff6d6")):
            draw.rectangle(scaled_bounds((start, y+dy, end, y+dy), scale), fill=color)
        for pin in (start+3, end-3):
            cap = inlay(7, 6*scale)
            image.paste(cap, ((pin-3)*scale, (y-2)*scale), cap)
    badge = symbol(icon).resize((22*scale, 22*scale), Image.Resampling.LANCZOS)
    image.paste(badge, ((x-11)*scale, (y-11)*scale), badge)


def auction_button(scale: int, *, pressed: bool = False, primary: bool = False, height: int = 26) -> Image.Image:
    if pressed:
        rim, shade, glint = "#654a37", "#2a1e19", "#a17c54"
        colors = ("#1b2623", "#213630", "#283f36")
    elif primary:
        rim, shade, glint = "#c7985e", "#142c25", "#ebc990"
        colors = ("#36554f", "#24453f", "#18342e")
    else:
        rim, shade, glint = "#aa7d4c", "#291813", "#dfb485"
        colors = ("#533a34", "#412820", "#2e1d18")
    button = gradient((102*scale, height*scale), *colors)
    grain = ImageOps.colorize(control_face((102, height), scale, "steel").convert("L"), "#152520", "#6e7353")
    button = Image.blend(button, grain, .13)
    sheen = Image.radial_gradient("L").resize(button.size, Image.Resampling.BICUBIC).point(
        lambda value: max(0, 14 - value // 10)
    )
    button.paste(glint, (0, 0, *button.size), sheen)
    draw = ImageDraw.Draw(button)
    draw.rounded_rectangle(scaled_bounds((0, 0, 101, height-1), scale), radius=2*scale, outline=rim, width=scale)
    if pressed:
        # AUKTION blits this 26-row face over the lower rows of the taller bid button.
        draw.rectangle(scaled_bounds((1, 0, 100, 0), scale), fill=colors[0])
    draw.line((4*scale, (height-2)*scale, 98*scale, (height-2)*scale), fill=glint if pressed else shade, width=scale)
    for x in (2, 99):
        draw.line((x*scale, 4*scale, x*scale, (height-6)*scale), fill=shade, width=scale)
        draw.line((x*scale, 3*scale, x*scale, 8*scale), fill=glint, width=max(1, scale//2))
    for x in (5, 96):
        draw.ellipse(scaled_bounds((x-1, 11, x+1, 13), scale), fill="#33251a")
        draw.arc(scaled_bounds((x-1, 11, x+1, 13), scale), 175, 290, fill=glint, width=max(1, scale//2))
    return button


def auction_panel(size: tuple[int, int], name: str, scale: int) -> Image.Image:
    width, height = size
    if name == "AUKTLEIS":
        image = gradient((width*scale, height*scale), "#38605c", "#234743", "#152e2b")
        grain = ImageOps.colorize(control_face(size, scale, "steel").convert("L"), "#142820", "#54735f")
        image = Image.blend(image, grain, .18)
        draw = ImageDraw.Draw(image)
        for y, color in ((0, "#be9663"), (14, "#785536"), (15, "#281a16")):
            draw.rectangle(scaled_bounds((16, y, 339, y), scale), fill=color)
        for left, right in ((26, 103), (219, 296)):
            for y, color in ((4, "#22423b"), (7, "#9c845b"), (10, "#173c34")):
                draw.rectangle(scaled_bounds((left, y, right, y), scale), fill=color)
            for x in (left, right):
                draw.polygon([(a*scale, b*scale) for a, b in ((x-2,7), (x,5), (x+2,7), (x,9))],
                             fill="#d1a96c")
        # The caption is centered at x 161.
        for x in (114, 208):
            draw.ellipse(scaled_bounds((x-2, 6, x+2, 9), scale), fill="#6e573a")
            draw.arc(scaled_bounds((x-2, 6, x+2, 9), scale), 180, 288,
                     fill="#dab887", width=max(1, scale//2))
        image.paste(close_icon((16, 16), scale), (0, 0))
        return image
    if name == "AUKTKNOP":
        image = Image.new("RGB", (width*scale, height*scale), "#21150e")
        image.paste(auction_button(scale, pressed=True))
        return image

    grain = control_face(size, scale, "walnut")
    stain = ImageOps.colorize(grain.convert("L"), "#26160e", "#d6a06b", "#75482d", midpoint=109)
    grain = Image.blend(grain, stain, .72)
    wash = gradient(grain.size, "#9c704b", "#5b3829", "#38231d")
    image = Image.blend(grain, wash, .38)
    draw = ImageDraw.Draw(image)
    for y, color in ((0, "#21150e"), (1, "#bf8d5d"), (2, "#72472d"),
                     (62, "#4a2a1a"), (63, "#ae7c52"), (64, "#21150e")):
        draw.rectangle(scaled_bounds((0, y, 339, y), scale), fill=color)
    # The status text is centered at x 109 in a field that spans x 46–173.
    draw.rounded_rectangle(scaled_bounds((9, 5, 181, 59), scale), radius=4*scale, fill="#251b16",
                           outline="#bd9764", width=scale)
    glass = gradient((167*scale, 49*scale), "#182820", "#263d33", "#132820")
    reflection = Image.new("L", glass.size)
    ImageDraw.Draw(reflection).polygon([(x*scale, y*scale) for x, y in
                                         ((0, 0), (167, 0), (167, 11), (0, 30))], fill=36)
    glass.paste("#567568", (0, 0, *glass.size), reflection.filter(ImageFilter.GaussianBlur(scale)))
    mask = Image.new("L", glass.size)
    ImageDraw.Draw(mask).rounded_rectangle(scaled_bounds((0, 0, 166, 48), scale), radius=2*scale, fill=255)
    image.paste(glass, (12*scale, 8*scale), mask)
    for y, color in ((7, "#100f0b"), (57, "#6c593e")):
        draw.rectangle(scaled_bounds((13, y, 177, y), scale), fill=color)
    draw.rectangle(scaled_bounds((39, 10, 40, 54), scale), fill="#493d2d")
    draw.rectangle(scaled_bounds((39, 11, 39, 53), scale), fill="#98825b")
    draw.ellipse(scaled_bounds((13, 20, 37, 44), scale), fill="#161d1a", outline="#876c44", width=scale)
    draw.arc(scaled_bounds((14, 21, 36, 43), scale), 194, 306, fill="#c9a877", width=scale)
    coins = symbol("coins").resize((21*scale, 21*scale), Image.Resampling.LANCZOS)
    image.paste(coins, (15*scale, 22*scale), coins)
    # Captions start at the top of each face. Keep the rails clear of the text.
    draw.rounded_rectangle(scaled_bounds((194, 2, 301, 61), scale), radius=3*scale, fill="#231a15",
                           outline="#97754d", width=scale)
    # The bid amount starts at y 8, so the face begins three rows above the clickable area.
    image.paste(auction_button(scale, primary=True, height=29), (197*scale, 4*scale))
    image.paste(auction_button(scale), (197*scale, 35*scale))
    for x in (307, 328):
        draw.line((x*scale, 12*scale, x*scale, 53*scale), fill="#39271d", width=max(1, scale//2))
        draw.line(((x+1)*scale, 12*scale, (x+1)*scale, 53*scale), fill="#a17a50", width=max(1, scale//2))
    draw.rounded_rectangle(scaled_bounds((310, 13, 325, 52), scale), radius=3*scale,
                           fill="#36251d", outline="#bb9263", width=max(1, scale//2))
    for y in (22, 32, 42):
        draw.ellipse(scaled_bounds((314, y-3, 321, y+3), scale), fill="#50382a", outline="#6f553a")
        draw.ellipse(scaled_bounds((315, y-2, 320, y+2), scale), fill="#8e6b43")
        draw.arc(scaled_bounds((315, y-2, 320, y+2), scale), 181, 290,
                 fill="#e8bd83", width=max(1, scale//2))
    for x in (5, 188, 333):
        for y in (6, 56):
            draw.ellipse(scaled_bounds((x-1, y-1, x+1, y+1), scale), fill="#2e2114")
            draw.ellipse(scaled_bounds((x-1, y-1, x, y), scale), fill="#d3aa6b")
    return image


# Middle column and row of the captions that the game draws at fixed positions.
CAPTION_CENTERS = {"MENU": (175, 7), "HIGHSCOR": (327, 6), "HIGHSCO2": (327, 6), "SCHLUSS": (222.5, 8),
                   "DATWIN1C": (107.5, 7), "DATWIN1D": (107.5, 7), "SABOTAGE": (212, 6)}


def control_panel(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    if name in {"AUKTLEIS", "AUKTFENS", "AUKTKNOP"}:
        return auction_panel(size, name, scale)
    w, h = size
    image = (surface(size, scale) if h >= 45 else
             Image.new("RGB", (w*scale,h*scale), INK))
    d = ImageDraw.Draw(image)

    def rectangle(box: tuple[int, int, int, int], *, fill: str | None = None,
                  outline: str | None = None) -> None:
        if fill == TITLE_FACE:
            left, top, right, bottom = box
            center, middle = CAPTION_CENTERS.get(name, (None, None))
            bar = title_bar((right-left+1, bottom-top+1), scale,
                            None if center is None else center-left, None if middle is None else middle-top)
            image.paste(bar, (left*scale, top*scale))
        else:
            d.rectangle(scaled_bounds(box, scale), fill=fill, outline=outline, width=scale)

    if name == "EXITFORM":
        # Boxes follow the end menu rows of FileEndMenuBoundsBytes in src/data/DATMENU.INC, edges inclusive.
        rectangle((0, 0, 184, 84), outline="#706d70")
        rectangle((1, 1, 183, 15), fill=TITLE_FACE)
        rectangle((16, 15, 183, 15), fill="#633659")
        image.paste(close_icon((16, 16), scale), (0, 0))
        inset_panel(d, (6,22,178,52), scale)
        for left in (10, 98):
            bevel(image, (left, 61, left + 78, 76), pressed=False, scale=scale, primary=left == 98)
        return image
    if name == "BILBUTPR":
        bevel(image, (0, 0, 78, 15), pressed=True, scale=scale)
        return image
    if name == "WASNUN":
        # The message sits at y 21 and the progress bar at (50, 60, 100, 20); see WASNUN.PAS.
        rectangle((0, 0, w - 1, h - 1), outline="#706d70")
        rectangle((16, 44, w - 17, 44), fill="#633659")
        inset_panel(d, (48,58,151,81), scale)
        return image
    if name in {"PROZENT", "PROZENTP"}:
        filled = name == "PROZENTP"
        image = gradient(image.size, *(
            ("#94dfad", "#479f63", "#1b5f27") if filled else ("#565254", "#7d797b", "#a7a7a7")))
        d = ImageDraw.Draw(image)
        for x in range(4,w,5):
            d.rectangle(scaled_bounds((x,2,x,h-3),scale),fill="#215e32" if filled else "#757273")
        d.rectangle(scaled_bounds((0,0,w-1,h-1),scale), outline="#f0f0f0", width=scale)
        return image
    if name == "MENUAUS":
        # The lowest 0–10% share one cell. Keep black and blue figures readable over the fill.
        for cell in range(10):
            left = cell * 32
            end = left + 3 * (10 - cell)
            color, shade = (("#a5e1bb", "#23754b") if cell < 4 else
                            ("#ffe4a0", "#ba711a") if cell < 7 else ("#ffb4a7", "#b83526"))
            rectangle((left, 0, left+31, 15), fill="#f6f5f1", outline="#777677")
            rectangle((left+1, 1, end, 14), fill=color)
            rectangle((left+1, 1, end, 1), fill="white")
            rectangle((left+1, 14, end, 14), fill=shade)
            for x in range(left+6, end, 6):
                rectangle((x, 14, x, 14), fill="white")
        return image
    if name in {"MENUBU", "MENUBUPR"}:
        bevel(image, (0, 0, w - 1, h - 1), pressed=name == "MENUBUPR", scale=scale)
        return image
    if name == "MENU":
        # Rows start at y 48 every 16 pixels beside the scroll bar at x 299; see InitializeMenu in UBERMENU.PAS.
        rectangle((0, 0, 319, 319), outline="#706d70")
        center, middle = CAPTION_CENTERS[name]
        header = title_bar((318, 17), scale, center-1, middle).convert("L")
        image.paste(ImageOps.colorize(header, "#003a42", "#86fcf0"), (scale, 0))
        # The headings' capitals fill y 34 to 42.
        image.paste(gradient((310*scale, 16*scale), "#f9fffb", "#d3e9e6", "#aecdc9"), (5*scale, 30*scale))
        rectangle((4, 29, 315, 46), outline="#557576")
        rectangle((4, 46, 297, 246), fill="#f6f4ee", outline="#78777a")
        # Bands of three rows keep the rate field copied from x 200–266, y 67–82 solid.
        for row in range(12):
            y = 47 + row*16
            rectangle((5, y, 155, y+15), fill="#ebf0f0" if row//3 % 2 == 0 else "#d4e1e1")
            rectangle((156, y, 296, y+15), fill="#fbfaf6" if row//3 % 2 == 0 else "#ebe9e5")
        rectangle((156, 47, 156, 238), fill="#aca9a6")
        rectangle((157, 47, 157, 238), fill=HIGHLIGHT)
        # The twelfth row ends at y 238.
        rectangle((5, 239, 296, 245), fill="#c3dad7")
        rectangle((5, 239, 296, 239), fill="#557576")
        inset_panel(d, (178, 247, 286, 282), scale)
        rectangle((180, 249, 284, 263), fill="#f2dfbb")
        rectangle((199, 264, 267, 281), fill="#ebe9e5", outline="#706e6c")
        rectangle((7, 285, 283, 311), fill=INK)
        rectangle((7, 312, 283, 312), fill=HIGHLIGHT)
        badge = symbol("ledger").resize((26*scale, 26*scale), Image.Resampling.LANCZOS)
        image.paste(badge, (289*scale, 255*scale), badge)
        return image
    if name in {"HIGHSCOR", "HIGHSCO2"}:
        rectangle((1, 0, w - 2, 16), fill=TITLE_FACE)
        # Capitals fill y 34 to 42 in the heading and y 50 to 58 in the first row. The first column starts at x 0.
        inset_panel(d, (1, 28, 636, 208), scale)
        header = gradient((632*scale, 16*scale), "#fffcf2", "#fff6d8", "#e1cda0")
        image.paste(header, (3*scale, 30*scale))
        rectangle((3, 46, 634, 46), fill=BRASS)
        ribbons = (("#ce8c12", "#ffdd72", "#fff8d9"), ("#8295af", "#bccfe6", "#edf5fc"),
                   ("#b65c33", "#f7af74", "#fff1e4"))
        for row in range(10):
            top = 47 + 16 * row
            rectangle((3, top, 634, top + 15), fill=(STRIPE if row % 2 else PAPER_WHITE))
            if row < 3:
                edge, foil, paper = ribbons[row]
                image.paste(gradient((632*scale, 16*scale), paper, paper, foil), (3*scale, top*scale))
                rectangle((3, top, 6, top+15), fill=edge)
                badge = medal(row, 14*scale)
                image.paste(badge, (32*scale, (top+1)*scale), badge)
        for x in (128, 256, 384, 512):
            rectangle((x, 30, x, 206), fill=TABLE_RULE)
        # HIGHSCOR uses white and black ink over the same selector cells.
        english = name == "HIGHSCO2"
        # The heading's capitals fill y 216 to 224 in the English panel and 222 to 230 in the German one.
        middle = 220 if english else 226
        gap = RECORD_RULE_GAPS[name]
        for start, end in ((4, 319-gap), (320+gap, 635)):
            for dy, color in enumerate(("#6c5744", "#fff6d6")):
                rectangle((start, middle+dy, end, middle+dy), fill=color)
            for pin in (start+3, end-3):
                cap = inlay(7, 6*scale)
                image.paste(cap, ((pin-3)*scale, (middle-2)*scale), cap)
        # Every option box keeps the same distance to the edge or divider on its left: 3 pixels in the
        # English panel, 6 in the German one. The first English column leaves room for 1.
        top, split, bottom, low = (228, 412, 295, 244) if english else (233, 380, 296, 256)
        for box in ((1, top, split, bottom), (split+5, top, 636, low)):
            rectangle(box, fill=SELECTOR, outline="#3d4f48")
        for x in ((124, 260) if english else (184,)):
            rectangle((x, top+4, x, bottom-4), fill="#46574f")
            rectangle((x+1, top+4, x+1, bottom-4), fill="#91a59c")
        return image
    if name == "DATLISTE":
        # Both file lists blit 96×108 and draw black or white text at 15-pixel intervals.
        rectangle((0, 0, w-1, h-1), fill=SELECTOR)
        # The last of the seven rows runs to the edge.
        for y in range(14, 91, 15):
            rectangle((0, y, w-1, y), fill="#586b64")
        return image
    if name in {"DATWIN2A", "DATWIN1C", "DATWIN1D"}:
        # The loader and file menu both discard six columns at the right.
        loader = name == "DATWIN2A"
        width = 146 if loader else 202
        image.paste(surface((width, h), scale), (0, 0))
        rectangle((16, 1, width-2, 15), fill=TITLE_FACE)
        image.paste(close_icon((16, 16), scale), (0, 0))
        left = 24 if loader else 97
        inset_panel(d, (left-2, 44, left+97, 155), scale)
        for y in (33, 167):
            for x in (left, left+66):
                rectangle((x, y, x+27, y), fill="#827461")
                rectangle((x, y+1, x+27, y+1), fill="#fcf0d9")
        x, y, side = (73, 1, 14) if loader else (35, 21, 24)
        folder = symbol("folder").resize((side*scale, side*scale), Image.Resampling.LANCZOS)
        image.paste(folder, (x*scale, y*scale), folder)
        if loader:
            return image
        # The name is typed between the buttons that end at y 89 and start at y 114.
        rectangle((8, 92, 85, 106), fill="#fffaf0", outline="#847562")
        rows = (49, 71, 114, 136, 158, 186) if name == "DATWIN1D" else (49, 71, 114, 136, 186)
        buttons = [(8, y, 85, y + 16) for y in rows] + [(106, 186, 183, 202)]
        for left, top, right, bottom in buttons:
            bevel(image, (left, top, right, bottom), False, scale, primary=left == 106, lip=2)
        return image
    if name == "SCHLRAHM":
        # The 442×330 movie frame surrounds a 432×320 playback panel.
        for i, color in enumerate(("#351710", "#ffa567", "#ad5231", "#693523", "#e6a968", "#130f11")):
            rectangle((i, i, 441-i, 329-i), fill=color)
        return image
    if name == "SCHLUSS":
        rectangle((1, 1, w - 2, 16), fill=TITLE_FACE)
        # The first capitals fill y 36 to 44 and each message follows 42 rows later.
        inset_panel(d, (9, 20, 422, 228), scale)
        for row in range(5):
            top = 22 + 42 * row
            face = (("#fff8df", "#f5e4bf", "#e2c792") if not row else
                    ("#f8f8f8", "#e0e0e0", "#cac9cc"))
            image.paste(gradient((410*scale, 36*scale), *face), (11*scale, top*scale))
            rectangle((11, top+36, 420, top+36), fill="#837e7b")
        # Only the short heading leaves room for a picture. The other messages fill their rows.
        badge = symbol("ledger").resize((30*scale, 30*scale), Image.Resampling.LANCZOS)
        image.paste(badge, (18*scale, 25*scale), badge)
        inset_panel(d, (9, 237, 422, 289), scale)
        image.paste(gradient((410*scale, 23*scale), "#fff3c4", "#f5db91", "#deb46c"),
                    (11*scale, 239*scale))
        rectangle((11, 262, 420, 262), fill=BRASS)
        return image
    raise ValueError(name)


def sabotage_art(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    image = surface(size, scale)
    draw = ImageDraw.Draw(image)
    if name == "SABUPR":
        bevel(image, (0, 0, 75, 15), pressed=True, scale=scale)
        return image

    # SabotageControlBounds in src/data/SCHIRM.INC has exclusive right and bottom edges.
    draw.rectangle(scaled_bounds((0, 0, 410, 216), scale), outline="#706d70", width=scale)
    center, middle = CAPTION_CENTERS["SABOTAGE"]
    image.paste(title_bar((409, 16), scale, center-1, int(middle)), (scale, 0))
    image.paste(close_icon((15, 15), scale), (0, 0))
    for icon, left, right in (("warning", 5, 109), ("camera", 116, 238), ("ledger", 245, 400)):
        panel_badge(image, icon, left, right, 29, scale)
    for box in ((3, 43, 111, 188), (113, 44, 241, 188), (242, 43, 402, 188)):
        inset_panel(draw, box, scale)
    draw.rectangle(scaled_bounds((5, 45, 109, 186), scale), fill="white")
    draw.rectangle(scaled_bounds((115, 171, 239, 186), scale), fill="#f8e6bf")
    # Hazard tape exactly as wide as the photograph.
    tape = Image.new("RGB", (129*scale, 3*scale), "#443633")
    for x in range(-2, 129, 10):
        ImageDraw.Draw(tape).polygon([((x+u)*scale, v*scale) for u,v in ((0,3),(3,0),(8,0),(5,3))], "#ffcc4e")
    for y in (39, 190):
        image.paste(tape, (113*scale, y*scale))
    draw.rectangle(scaled_bounds((244, 45, 400, 186), scale), fill="#f8f7f4")
    for top in (130, 158):
        image.paste(gradient((157*scale,14*scale), "#e3eeee", "#c4d9d9", "#afc5c4"), (244*scale, top*scale))
    for left in (244, 325):
        bevel(image, (left, 191, left + 75, 206), pressed=False, scale=scale, primary=left == 325)
    return image


def player_toggle(color: str, size: tuple[int, int], pressed: bool, scale: int) -> Image.Image:
    s = max(scale, PANEL_SCALE)
    w, h = size
    button = control_face(size, s, "amber" if pressed else "silver").copy()
    d = ImageDraw.Draw(button)
    d.rounded_rectangle(scaled_bounds((2, 2, w-3, h-3), s), radius=2*s,
                        fill="#595147", outline="#3d372e" if pressed else "#a8a392", width=s//2)
    chip_size = ((w-6)*s, (h-6)*s)
    gloss = gradient(chip_size, "#e6dec2", color, "#252931")
    mask = Image.new("L", chip_size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, chip_size[0]-1, chip_size[1]-1), radius=s, fill=255)
    button.paste(gloss, (3*s, 3*s), mask)
    if pressed:
        points = [(round(u*s), round(v*s)) for u, v in ((4.6, 8), (7.15, 10.6), (11.5, 5.5))]
        d.line(points, fill="#292524", width=3*s, joint="curve")
        d.line(points, fill=PAPER, width=7*s//4, joint="curve")
    else:
        d.line((5*s, 4*s, (w-5)*s, 4*s), fill="#fff5d8", width=s//3)
    if scale != s:
        button = button.resize((w*scale, h*scale), Image.Resampling.LANCZOS)
    return button


def legacy_panel(size: tuple[int, int], name: str, scale: int) -> Image.Image:
    width, height = size
    raster = width * scale, height * scale
    if name == "SECOND":
        return Image.new("RGB", raster, "white")
    if name == "KANNWEG":
        with Image.open(ART / "splash-title.webp") as master:
            return ImageOps.fit(master.convert("RGB"), raster, Image.Resampling.LANCZOS)
    if name == "AUKTION1":
        stage = auction_stage(ART / "harbor-auction.webp", scale)
        image = Image.new("RGB", raster, "#201812")
        image.paste(stage)
        draw = ImageDraw.Draw(image)
        inset_panel(draw, (49, 37, 183, 171), scale)
        draw.rectangle(scaled_bounds((52, 40, 180, 168), scale), fill="#96703e")
        draw.rectangle(scaled_bounds((54, 42, 178, 166), scale), fill="#00fc00")
        return image
    if name == "AUKTION2":
        image = Image.new("RGB", raster, "#2c201b")
        draw = ImageDraw.Draw(image)
        for index, color in enumerate(AUCTION_SWATCHES):
            left = 32 * index
            draw.rectangle(scaled_bounds((left, 0, left+31, 31), scale), outline="#987658", width=scale)
            draw.rectangle(scaled_bounds((left+2, 2, left+29, 29), scale), fill="#d8b881")
            draw.rectangle(scaled_bounds((left+3, 3, left+28, 28), scale), fill=color)
            draw.rectangle(scaled_bounds((left+4, 4, left+27, 4), scale), fill="#fff4ce")
        return image

    image = surface(size, scale)
    draw = ImageDraw.Draw(image)

    def block(box: tuple[int, int, int, int], color: str) -> None:
        draw.rectangle(scaled_bounds(box, scale), fill=color)

    draw.rectangle(scaled_bounds((0, 0, width-2, height-2), scale), outline="#70645a", width=scale)
    image.paste(title_bar((width-3, 16), scale), (scale, scale))
    image.paste(close_icon((16, 16), scale), (0, 0))
    if name == "DATWIN1B":
        panel_badge(image, "folder", 9, 193, 31, scale)
        inset_panel(draw, (97, 44, 195, 154), scale)
        for y in range(47, 151, 15):
            block((100, y, 192, y+13), "#e6e9d9" if y % 2 else "#f6f0e2")
        for y in (50, 72, 114, 136, 186):
            bevel(image, (8, y, 85, y+16), False, scale)
        bevel(image, (106, 186, 183, 202), False, scale, primary=True)
        image.paste(navigation_icon("up", (29, 15), False, scale), (131*scale, 27*scale))
        image.paste(navigation_icon("down", (29, 15), False, scale), (131*scale, 156*scale))
        return image
    if name == "SABOWIN2":
        for box in ((9, 27, 139, 157), (144, 27, 267, 102), (144, 108, 294, 156)):
            inset_panel(draw, box, scale)
        block((12, 30, 136, 154), "#ff00ff")
        for y in (33, 48, 63, 78):
            block((147, y, 264, y+14), "#f5ecdb" if y % 2 else "#edded0")
        block((147, 111, 291, 153), "#f5ecdb")
        for y, icon in ((30, "up"), (52, "down")):
            image.paste(navigation_icon(icon, (24, 17), False, scale), (272*scale, y*scale))
        for x in (145, 224):
            bevel(image, (x, 161, x+69, 175), False, scale, primary=x == 224)
        return image

    panel_badge(image, "ledger" if name in {"BILANZ3", "BILANZ4"} else "coins", 88, 390, 41, scale)
    if name in {"BILANZ3", "BILANZ4", "BILANZDF"}:
        colors = ("#e4ece5", "#f4f3e5") if name != "BILANZDF" else ("#e8e1c9", "#fcf2db")
        for left, right in ((148, 274), (284, 407)):
            inset_panel(draw, (left, 60, right, 260), scale)
            block((left+3, 64, right-3, 83), "#bdc8ad" if name != "BILANZDF" else "#debe79")
            for index, y in enumerate(range(85, 254, 14)):
                block((left+3, y, right-3, y+12), colors[index % 2])
                block((right-33, y, right-33, y+12), "#aaa590")
        inset_panel(draw, (96, 268, 215, height-40 if name == "BILANZ3" else 340), scale)
        for y in (272, 286, 300):
            block((100, y, 211, y+11), "#eee8d8" if y == 286 else "#dedccd")
        for y in (268, 292, 316):
            bevel(image, (228, y, 304, y+16), False, scale, primary=y == 316)
    elif name == "BILANZ5":
        for y in (70, 116):
            for x in (178, 304):
                inset_panel(draw, (x, y, x+26, y+22), scale)
                block((x+3, y+3, x+23, y+19), "#f1efde")
            block((211, y+9, 297, y+10), "#a59983")
        for y in (153, 191, 226):
            bevel(image, (176, y, 284, y+20), False, scale, primary=y == 226)
        inset_panel(draw, (26, 302, 164, 340), scale)
        bevel(image, (320, 316, 416, 337), False, scale)
    else:
        inset_panel(draw, (30, 62, 418, 305), scale)
        block((34, 65, 414, 301), "#faf3df")
        for x in range(46, 414, 29):
            block((x, 67, x, 291), "#dfd3b6")
        for y in range(73, 293, 24):
            block((37, y, 410, y), "#dfd3b6")
        block((46, 69, 47, 291), "#97886e")
        block((46, 290, 409, 291), "#97886e")
        bevel(image, (321, 316, 415, 336), False, scale, primary=True)
    if name != "BILANZ3":
        block((1, 347, width-3, height-3), "#594735")
        block((1, 348, width-3, 348), "#c1a274")
        selected = {"BILANZ4": 0, "BILANZ5": 1, "BILANZ6": 2, "BILANZDF": 4}[name]
        for index, icon in enumerate(("ledger", "guests", "flag", "map", "coins")):
            x = 14 + 33*index
            bevel(image, (x, 352, x+29, 380), False, scale, primary=index == selected)
            badge = symbol(icon).resize((23*scale, 23*scale), Image.Resampling.LANCZOS)
            image.paste(badge, ((x+3)*scale, 355*scale), badge)
        inset_panel(draw, (190, 352, 302, 380), scale)
    return image


def control(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    if name == "SPIELER":
        # DrawFinanceGraphPoint reads a 2 by 2 swatch for each one-based player index.
        graph = Image.new("RGB", (size[0]*scale, size[1]*scale))
        for i, color in enumerate(PLAYER_GRAPH):
            graph.paste(color, (2*i*scale,0,2*(i+1)*scale,graph.height))
        return graph
    if name == "ICON":
        return application_icon("sailboat").resize((size[0]*scale,size[1]*scale),Image.Resampling.LANCZOS)
    if name == "KNOPFRU":
        return native_icon("radio-on", size, scale=scale)
    if name in CONTROL_PANELS:
        return control_panel(size, name, scale)
    if name in LEGACY_PANEL_DESCRIPTIONS:
        return legacy_panel(size, name, scale)
    w,h = size
    image = Image.new("RGB", (w * scale, h * scale), INK)
    d = ImageDraw.Draw(image)
    def rectangle(box: tuple[int, int, int, int], *, fill: str | None = None,
                  outline: str | None = None, width: int = 1) -> None:
        d.rectangle(scaled_bounds(box, scale), fill=fill, outline=outline, width=width * scale)

    pressed = name.endswith(("PR", "PRE", "PRES")) or name in {"UEBIGPRE", "UESMAPRE", "STRAKN2P", "MINIMIZP"}
    if name.startswith("STRAKN") or name in {"GELDCH", "GELDCHPR"}:
        # TBitmapToggle.Draw copies a square by height, 13×13 in the English scenario and records lists.
        side = 13 if name.startswith("STRAKN2") else h
        image.paste(toggle_button(side, pressed, scale))
        return image
    if name == "KOMP":
        # The compass window is 60 by 76 (KOMPASS.PAS); the game draws the close and arrow buttons.
        image = surface(size,scale)
        d = ImageDraw.Draw(image)
        rectangle((0, 0, 59, 75), outline="#706d70")
        image.paste(title_bar((58,15),scale),(scale,scale))
        rectangle((16, 15, 58, 15), fill="#633659")
        return image
    if name in {"KOMPKN", "KOMPKNPR"}:
        return native_icon("compass", size, pressed, scale=scale)
    if name in {"UEBIGPRE", "UESMAPRE"}:
        return navigation_icon("minimize", size, pressed, scale)
    if name in {"RECHTECK", "HIGHBU", "HIGHBUPR", "DATB1", "DATB1PR", "STSTKN", "STSTKNPR"}:
        # LADEN and HIGHSCOR crop the padding off the right side.
        width = {"DATB1": 78, "HIGHBU": 100}.get(name.removesuffix("PR"), w)
        bevel(image, (0, 0, width-1, h-1), pressed, scale, lip=2 if name.startswith("DATB1") else 0)
        return image
    swatch = PLAYER_COLORS.get(name[2:].removesuffix("PR")) if name.startswith("ST") else None
    if swatch:
        return player_toggle(swatch, size, pressed, scale)
    if name == "EXITBUPR":
        bevel(image, (0,0,w-1,h-1), True, scale)
        return image
    for prefixes, icon in (
        (("CLOSE", "MENUEX"), "close"), (("MINIM",), "minimize"),
        (("BMLINK","KOMPWE"), "left"), (("BMRECH","KOMPOS"), "right"),
        (("DATDOW","SADOWN","KOMPSU"), "down"), (("DATUP","SAUP","KOMPNO"), "up"),
    ):
        if name.startswith(prefixes):
            # The compass and file list crop the padding off the right side.
            visible = {"KOMP": 20, "DATU": 28, "DATD": 28}.get(name[:4], w)
            image.paste(navigation_icon(icon, (visible, h), pressed, scale))
            return image
    raise ValueError(name)
