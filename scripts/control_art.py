"""Draw period-appropriate beveled controls at their native dimensions."""
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from main_toolbar import application_icon, control_face, gradient, inlay, native_icon, symbol, title_bar

INK = "#333132"
HIGHLIGHT = "#f7f7f7"
PAPER = "#fcf5dc"
TITLE_FACE = "#552587"
BRASS = "#98652d"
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
        grip = hardware(16 * scale)[3].convert("L")
        return ImageOps.colorize(grip, "#282e26", "#fff0ce", "#a59b80", midpoint=147)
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
          scale: int = 1, *, primary: bool = False) -> None:
    left, top, right, bottom = box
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

STANDARD_CONTROL_ART = {
    "AUKTION1", "AUKTION2", "BILANZ3", "BILANZ4", "BILANZ5", "BILANZ6", "BILANZDF",
    "DATB1", "DATB1PR", "DATWIN1B", "HIGHBU", "HIGHBUPR", "ICON", "KANNWEG",
    "KNOPFRU", "KOMP", "RECHTECK", "SABOWIN2", "SECOND", "SPIELER", "STSTKN", "STSTKNPR",
    *(f"ST{hue}{suffix}" for hue in PLAYER_COLORS for suffix in ("", "PR")),
}



CONTROL_PANELS = {
    "EXITFORM", "BILBUTPR", "WASNUN", "PROZENT", "PROZENTP", "MENU", "MENUAUS",
    "MENUBU", "MENUBUPR", "AUKTLEIS", "AUKTFENS", "AUKTKNOP", "HIGHSCOR", "HIGHSCO2",
    "DATLISTE", "DATWIN1C", "DATWIN1D", "DATWIN2A", "SCHLRAHM", "SCHLUSS",
}


def close_icon(size: tuple[int, int], scale: int) -> Image.Image:
    return navigation_icon("close", size, False, scale)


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


def auction_button(scale: int, *, pressed: bool = False, primary: bool = False) -> Image.Image:
    if pressed:
        rim, shade, glint = "#654a37", "#2a1e19", "#a17c54"
        colors = ("#212523", "#39443d", "#2d3733")
    elif primary:
        rim, shade, glint = "#c7985e", "#142c25", "#ebc990"
        colors = ("#3e695f", "#284c44", "#18362f")
    else:
        rim, shade, glint = "#aa7d4c", "#291813", "#dfb485"
        colors = ("#694839", "#4e3025", "#301e19")
    button = gradient((102*scale, 26*scale), *colors)
    sheen = Image.radial_gradient("L").resize(button.size, Image.Resampling.BICUBIC).point(
        lambda value: max(0, 14 - value // 10)
    )
    button.paste(glint, (0, 0, *button.size), sheen)
    draw = ImageDraw.Draw(button)
    draw.rounded_rectangle(scaled_bounds((0, 0, 101, 25), scale), radius=2*scale, outline=shade, width=scale)
    draw.rounded_rectangle(scaled_bounds((1, 1, 100, 24), scale), radius=2*scale, outline=rim,
                           width=max(1, scale//2))
    draw.line((4*scale, scale, 98*scale, scale), fill=colors[0], width=max(1, scale//2))
    draw.line((4*scale, 24*scale, 98*scale, 24*scale), fill=glint if pressed else shade, width=scale)
    for x in (2, 99):
        draw.line((x*scale, 4*scale, x*scale, 20*scale), fill=shade, width=scale)
        draw.line((x*scale, 3*scale, x*scale, 8*scale), fill=glint, width=max(1, scale//2))
    return button


def auction_panel(size: tuple[int, int], name: str, scale: int) -> Image.Image:
    width, height = size
    if name == "AUKTLEIS":
        image = gradient((width*scale, height*scale), "#38605c", "#234743", "#152e2b")
        draw = ImageDraw.Draw(image)
        for y, color in ((0, "#be9663"), (14, "#785536"), (15, "#281a16")):
            draw.rectangle(scaled_bounds((16, y, 339, y), scale), fill=color)
        for left, right in ((27, 110), (230, 312)):
            draw.rectangle(scaled_bounds((left, 7, right, 7), scale), fill="#668273")
            for x in (left, right):
                draw.ellipse(scaled_bounds((x-1, 6, x+1, 8), scale), fill="#bca06b")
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
    # The status text spans x 46–173, including the auction result and bidding phase.
    draw.rounded_rectangle(scaled_bounds((9, 5, 182, 59), scale), radius=4*scale, fill="#251b16",
                           outline="#bd9764", width=scale)
    glass = gradient((168*scale, 49*scale), "#182820", "#263d33", "#132820")
    reflection = Image.new("L", glass.size)
    ImageDraw.Draw(reflection).polygon([(x*scale, y*scale) for x, y in
                                         ((0, 0), (168, 0), (168, 11), (0, 30))], fill=36)
    glass.paste("#567568", (0, 0, *glass.size), reflection.filter(ImageFilter.GaussianBlur(scale)))
    mask = Image.new("L", glass.size)
    ImageDraw.Draw(mask).rounded_rectangle(scaled_bounds((0, 0, 167, 48), scale), radius=2*scale, fill=255)
    image.paste(glass, (12*scale, 8*scale), mask)
    for y, color in ((7, "#100f0b"), (57, "#6c593e")):
        draw.rectangle(scaled_bounds((13, y, 178, y), scale), fill=color)
    draw.rectangle(scaled_bounds((41, 10, 42, 54), scale), fill="#493d2d")
    draw.rectangle(scaled_bounds((41, 11, 41, 53), scale), fill="#98825b")
    draw.ellipse(scaled_bounds((14, 20, 38, 44), scale), fill="#161d1a", outline="#876c44", width=scale)
    draw.arc(scaled_bounds((15, 21, 37, 43), scale), 194, 306, fill="#c9a877", width=scale)
    coins = symbol("coins").resize((21*scale, 21*scale), Image.Resampling.LANCZOS)
    image.paste(coins, (16*scale, 22*scale), coins)
    # Captions start at the top of each face. Keep the rails clear of the text.
    draw.rounded_rectangle(scaled_bounds((194, 4, 301, 61), scale), radius=3*scale, fill="#231a15",
                           outline="#97754d", width=scale)
    image.paste(auction_button(scale, primary=True), (197*scale, 7*scale))
    image.paste(auction_button(scale), (197*scale, 35*scale))
    for x in (307, 328):
        draw.line((x*scale, 12*scale, x*scale, 53*scale), fill="#39271d", width=max(1, scale//2))
        draw.line(((x+1)*scale, 12*scale, (x+1)*scale, 53*scale), fill="#a17a50", width=max(1, scale//2))
    for y in (25, 32, 39):
        draw.polygon([(x*scale, v*scale) for x, v in
                      ((317, y-3), (321, y), (317, y+3), (313, y))], fill="#4c3527", outline="#c69a66")
    for x in (5, 188, 333):
        for y in (6, 56):
            draw.ellipse(scaled_bounds((x-1, y-1, x+1, y+1), scale), fill="#2e2114")
            draw.ellipse(scaled_bounds((x-1, y-1, x, y), scale), fill="#d3aa6b")
    return image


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
            image.paste(title_bar((right-left+1, bottom-top+1), scale), (left*scale, top*scale))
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
        header = title_bar((318, 16), scale).convert("L")
        image.paste(ImageOps.colorize(header, "#003a42", "#86fcf0"), (scale, scale))
        image.paste(gradient((310*scale, 19*scale), "#f9fffb", "#d3e9e6", "#aecdc9"), (5*scale, 27*scale))
        rectangle((4, 26, 315, 46), outline="#557576")
        rectangle((4, 46, 297, 246), fill="#f6f4ee", outline="#78777a")
        # Pair the rows so the rate field copied from x 200–266, y 67–82 stays solid.
        for row in range(12):
            y = 47 + row*16
            rectangle((5, y, 155, y+15), fill="#ebf0f0" if (row+1)//2 % 2 == 0 else "#d4e1e1")
            rectangle((156, y, 296, y+15), fill="#fbfaf6" if (row+1)//2 % 2 == 0 else "#ebe9e5")
        rectangle((156, 47, 156, 245), fill="#aca9a6")
        rectangle((157, 47, 157, 245), fill=HIGHLIGHT)
        inset_panel(d, (178, 247, 286, 282), scale)
        rectangle((180, 249, 284, 264), fill="#f2dfbb")
        rectangle((199, 264, 267, 281), fill="#ebe9e5", outline="#706e6c")
        rectangle((7, 285, 283, 311), fill=INK)
        rectangle((7, 312, 283, 312), fill=HIGHLIGHT)
        badge = symbol("ledger").resize((26*scale, 26*scale), Image.Resampling.LANCZOS)
        image.paste(badge, (289*scale, 255*scale), badge)
        return image
    if name in {"HIGHSCOR", "HIGHSCO2"}:
        rectangle((1, 1, w - 2, 16), fill=TITLE_FACE)
        inset_panel(d, (3, 26, 636, 209), scale)
        header = gradient((630*scale, 20*scale), "#fffcf2", "#fff6d8", "#e1cda0")
        image.paste(header, (5*scale, 28*scale))
        rectangle((5, 47, 634, 47), fill=BRASS)
        ribbons = (("#ce8c12", "#ffdd72", "#fff8d9"), ("#8295af", "#bccfe6", "#edf5fc"),
                   ("#b65c33", "#f7af74", "#fff1e4"))
        for row in range(10):
            top = 48 + 16 * row
            rectangle((5, top, 634, top + 15), fill=("#dad9dc" if row % 2 == 0 else "#eeedee"))
            if row < 3:
                edge, foil, paper = ribbons[row]
                rectangle((5, top, 634, top+15), fill=paper)
                band = gradient((16*scale, 120*scale), foil, paper, foil)
                image.paste(band.transpose(Image.Transpose.TRANSPOSE), (8*scale, top*scale))
                rectangle((5, top, 7, top+15), fill=edge)
                medal = hardware(16 * scale)[row]
                image.paste(medal, (31*scale, top*scale), medal)
        for x in (128, 256, 384, 512):
            rectangle((x, 28, x, 207), fill="#999699")
        # HIGHSCOR uses white and black ink over the same selector cells.
        english = name == "HIGHSCO2"
        top, split = (228, 411) if english else (234, 381)
        for box in ((1, top, split, 296), (split+3, top, 636, 257)):
            left, y, right, bottom = box
            inset_panel(d, box, scale)
            rectangle((left+2, y+2, right-2, bottom-2), fill="#767676")
        for x in ((124, 258) if english else (181,)):
            rectangle((x, top+5, x, 291), fill="#514e51")
            rectangle((x+1, top+5, x+1, 291), fill="#a5a5a5")
        return image
    if name == "DATLISTE":
        # Both file lists blit 96×108 and draw black or white text at 15-pixel intervals.
        rectangle((0, 0, w-1, h-1), fill="#687a74")
        for y in range(14, 106, 15):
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
        inset_panel(d, (7, 90, 89, 109), scale)
        rows = (49, 71, 114, 136, 158, 186) if name == "DATWIN1D" else (49, 71, 114, 136, 186)
        buttons = [(8, y, 85, y + 18) for y in rows] + [(106, 186, 183, 204)]
        for left, top, right, bottom in buttons:
            bevel(image, (left, top, right, bottom), False, scale, primary=left == 106)
        return image
    if name == "SCHLRAHM":
        # The 442×330 movie frame surrounds a 432×320 playback panel.
        for i, color in enumerate(("#351710", "#ffa567", "#ad5231", "#693523", "#e6a968", "#130f11")):
            rectangle((i, i, 441-i, 329-i), fill=color)
        return image
    if name == "SCHLUSS":
        rectangle((1, 1, w - 2, 16), fill=TITLE_FACE)
        inset_panel(d, (9, 23, 422, 231), scale)
        for row, icon in enumerate(("ledger", "flag", "map", "coins", "guests")):
            top = 25 + 42 * row
            face = (("#fff8df", "#f5e4bf", "#e2c792") if not row else
                    ("#f8f8f8", "#e0e0e0", "#cac9cc"))
            image.paste(gradient((410*scale, 36*scale), *face), (11*scale, top*scale))
            rectangle((11, top+36, 420, top+36), fill="#837e7b")
            badge = symbol(icon).resize((30*scale, 30*scale), Image.Resampling.LANCZOS)
            image.paste(badge, (18*scale, (top+2)*scale), badge)
            rectangle((55, top+5, 55, top+29), fill="#a09a96")
            rectangle((56, top+5, 56, top+29), fill=HIGHLIGHT)
        inset_panel(d, (9, 236, 422, 287), scale)
        image.paste(gradient((410*scale, 22*scale), "#fff3c4", "#f5db91", "#deb46c"),
                    (11*scale, 238*scale))
        rectangle((11, 260, 420, 260), fill=BRASS)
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
    image.paste(title_bar((409, 15), scale), (scale, scale))
    draw.rectangle(scaled_bounds((16, 15, 409, 15), scale), fill="#633659")
    image.paste(close_icon((15, 15), scale), (0, 0))
    for icon, left, right in (("warning", 9, 109), ("camera", 116, 238), ("ledger", 245, 400)):
        panel_badge(image, icon, left, right, 29, scale)
    for box in ((8, 43, 111, 188), (113, 44, 241, 188), (242, 43, 402, 188)):
        inset_panel(draw, box, scale)
    draw.rectangle(scaled_bounds((10, 45, 109, 186), scale), fill="white")
    draw.rectangle(scaled_bounds((115, 171, 239, 186), scale), fill="#f8e6bf")
    for y in (41, 190):
        for x in range(115, 236, 10):
            draw.rectangle(scaled_bounds((x,y,x+9,y+2),scale), fill="#443633")
            draw.polygon([((x+u)*scale,(y+v)*scale) for u,v in ((0,3),(3,0),(8,0),(5,3))], "#ffcc4e")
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
        bevel(image, (0, 0, width-1, h-1), pressed, scale)
        return image
    swatch = PLAYER_COLORS.get(name[2:].removesuffix("PR")) if name.startswith("ST") else None
    if swatch:
        return player_toggle(swatch, size, pressed, scale)
    if name in {"BILANZ3","BILANZ4","BILANZ5","BILANZ6","BILANZDF","SABOWIN2","SECOND",
                "KANNWEG","AUKTION1","AUKTION2","DATWIN1B"}:
        image = surface(size, scale)
        image.paste(title_bar((w-2,16),scale),(scale,scale))
        if h > 60:
            inset_panel(ImageDraw.Draw(image),(6,23,w-7,h-7),scale)
        return image
    if name == "EXITBUPR":
        bevel(image, (0,0,w-1,h-1), True, scale)
        return image
    for prefixes, icon in (
        (("CLOSE", "MENUEX"), "close"), (("MINIM",), "minimize"),
        (("BMLINK","KOMPWE"), "left"), (("BMRECH","KOMPOS"), "right"),
        (("DATDOW","SADOWN","KOMPSU"), "down"), (("DATUP","SAUP","KOMPNO"), "up"),
    ):
        if name.startswith(prefixes):
            return navigation_icon(icon, size, pressed, scale)
    raise ValueError(name)
