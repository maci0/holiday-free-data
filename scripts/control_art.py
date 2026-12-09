"""Draw period-appropriate beveled controls at their native dimensions."""
from PIL import Image, ImageDraw

from main_toolbar import icon_tile, native_icon, paint_symbol

INK = "#343d47"
RIM = "#66717b"
HIGHLIGHT = "#ebedf0"
PAPER = "#fcf5dc"
FACE = "#3c5663"
PRESSED_FACE = "#286768"
BRASS = "#a4844b"
PLAYER_COLORS = {
    "BLAU":"#264da7", "CYAN":"#2799a7", "GELB":"#e7bb52", "GRUE":"#56804d",
    "LILA":"#7a5e94", "ORAN":"#d48a46", "ROSA":"#c37698", "ROT":"#b74b3e",
}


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


def scrollbar_art(size: tuple[int, int], name: str) -> Image.Image:
    scale = SCROLL_SCALE
    if name in SCROLL_ARROWS:
        direction, pressed = SCROLL_ARROWS[name]
        return icon_tile(direction, size, pressed, scale)
    if name in SCROLL_THUMBS:
        return icon_tile("grip", size, False, scale)
    w, h = (value * scale for value in size)
    track = Image.new("RGB", (w, h), "#192e36")
    draw = ImageDraw.Draw(track)
    vertical = size[0] < size[1]
    if vertical:
        draw.rectangle((scale, 0, w - scale - 1, h - 1), fill="#28424e")
        draw.rectangle((5 * scale, 0, 11 * scale - 1, h - 1), fill="#203742")
    else:
        draw.rectangle((0, scale, w - 1, h - scale - 1), fill="#28424e")
        draw.rectangle((0, 5 * scale, w - 1, 11 * scale - 1), fill="#203742")
    if name in MAP_SCROLL_TRACKS:
        vertical, extent, start, end = MAP_SCROLL_TRACKS[name]
        offset = (extent - 16) * scale
        track.paste(icon_tile(start, (16, 16), scale=scale), (0, 0))
        track.paste(icon_tile(end, (16, 16), scale=scale), (0, offset) if vertical else (offset, 0))
    return track


def scaled_bounds(box: tuple[int, int, int, int], scale: int) -> tuple[int, int, int, int]:
    left, top, right, bottom = box
    return left * scale, top * scale, (right + 1) * scale - 1, (bottom + 1) * scale - 1


def bevel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], pressed: bool,
          scale: int = 1) -> None:
    left, top, right, bottom = box
    draw.rectangle(scaled_bounds(box, scale), fill=PRESSED_FACE if pressed else FACE,
                   outline="#657e89", width=scale)
    draw.rectangle(scaled_bounds((left + 1, top + 1, right - 1, top + 1), scale),
                   fill=INK if pressed else HIGHLIGHT)
    draw.rectangle(scaled_bounds((left + 1, bottom - 1, right - 1, bottom - 1), scale),
                   fill="#57908a" if pressed else INK)


SABOTAGE_ART = {"SAMENU", "SABUPR"}
PANEL_SCALE = 8


CONTROL_PANELS = {
    "EXITFORM", "BILBUTPR", "WASNUN", "PROZENT", "PROZENTP", "MENU", "MENUAUS",
    "MENUBU", "MENUBUPR", "AUKTLEIS", "AUKTFENS", "AUKTKNOP", "HIGHSCOR", "HIGHSCO2",
}


def close_icon(size: tuple[int, int], scale: int) -> Image.Image:
    icon = icon_tile("close", size, scale=PANEL_SCALE)
    if scale != PANEL_SCALE:
        icon = icon.resize((size[0] * scale, size[1] * scale), Image.Resampling.LANCZOS)
    return icon


def control_panel(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    w, h = size
    image = Image.new("RGB", (w * scale, h * scale), INK)
    d = ImageDraw.Draw(image)

    def rectangle(box: tuple[int, int, int, int], *, fill: str, outline: str | None = None) -> None:
        d.rectangle(scaled_bounds(box, scale), fill=fill, outline=outline, width=scale)

    if name == "EXITFORM":
        # Boxes follow the end menu rows of FileEndMenuBoundsBytes in src/data/DATMENU.INC, edges inclusive.
        rectangle((0, 0, 184, 84), fill="#233945", outline="#697f87")
        rectangle((1, 1, 183, 15), fill="#182c36")
        rectangle((16, 15, 183, 15), fill="#a58c5d")
        image.paste(close_icon((16, 16), scale), (0, 0))
        rectangle((6, 22, 178, 52), fill="#182c36", outline="#3b5260")
        for left in (10, 98):
            bevel(d, (left, 61, left + 78, 76), pressed=False, scale=scale)
        return image
    if name == "BILBUTPR":
        bevel(d, (0, 0, 78, 15), pressed=True, scale=scale)
        return image
    if name == "WASNUN":
        # The message sits at y 21 and the progress bar at (50, 60, 100, 20); see WASNUN.PAS.
        rectangle((0, 0, w - 1, h - 1), fill="#233945", outline="#697f87")
        rectangle((16, 44, w - 17, 44), fill="#a58c5d")
        rectangle((48, 58, 151, 81), fill="#182c36", outline="#3b5260")
        return image
    if name in {"PROZENT", "PROZENTP"}:
        filled = name == "PROZENTP"
        rectangle((0, 0, w - 1, h - 1), fill="#3f8f8a" if filled else "#182c36",
                    outline="#8da6a2" if filled else "#3b5260")
        if filled:
            rectangle((1, 1, w - 2, 1), fill="#85c7b7")
        return image
    if name == "MENUAUS":
        # Ten 32-pixel gauge cells; UBERMENU.PAS shows cell k for 100 - 10k percent and writes the value over it.
        for cell in range(10):
            left = cell * 32
            rectangle((left, 0, left + 31, 15), fill="#182c36", outline="#3b5260")
            rectangle((left + 1, 1, left + 3 * (10 - cell), 14), fill="#2f6f6c")
        return image
    if name in {"MENUBU", "MENUBUPR"}:
        bevel(d, (0, 0, w - 1, h - 1), pressed=name == "MENUBUPR", scale=scale)
        return image
    if name == "MENU":
        # Rows start at y 48 every 16 pixels beside the scroll bar at x 299; see InitializeMenu in UBERMENU.PAS.
        rectangle((0, 0, 319, 319), fill="#233945", outline="#697f87")
        rectangle((1, 1, 318, 16), fill="#182c36")
        rectangle((16, 16, 318, 16), fill="#a58c5d")
        rectangle((4, 29, 315, 45), fill="#182c36")
        rectangle((4, 47, 297, 246), fill="#1c333e", outline="#3b5260")
        for top in range(64, 246, 32):
            rectangle((5, top, 296, min(top + 15, 245)), fill="#294550")
        rectangle((178, 247, 286, 282), fill="#1c333e", outline="#3b5260")
        rectangle((4, 284, 315, 284), fill="#3b5260")
        return image
    if name in {"AUKTLEIS", "AUKTFENS", "AUKTKNOP"}:
        rectangle((0, 0, w - 1, h - 1), fill="#233945", outline="#697f87")
        if name == "AUKTLEIS":
            rectangle((0, h - 2, w - 1, h - 2), fill="#a58c5d")
        elif name == "AUKTFENS":
            rectangle((15, 6, 181, 59), fill="#182c36", outline="#3b5260")
            # Bid and back buttons, auction regions 3 and 4; AUKTKNOP is blitted over them 102 by 26.
            for top in (7, 35):
                bevel(d, (197, top, 298, top + 25), False, scale=scale)
        else:
            bevel(d, (0, 0, 101, 25), True, scale=scale)
        return image
    if name in {"HIGHSCOR", "HIGHSCO2"}:
        rectangle((0, 0, w - 1, h - 1), fill="#233945", outline="#697f87")
        rectangle((1, 1, w - 2, 21), fill="#182c36")
        rectangle((16, 21, w - 2, 21), fill="#a58c5d")
        rectangle((1, 30, w - 2, 47), fill="#182c36")
        for row in range(10):
            top = 48 + 16 * row
            rectangle((1, top, w - 2, top + 15), fill=("#1c333e" if row % 2 == 0 else "#294550"))
        for x in (128, 256, 384, 512):
            rectangle((x, 30, x, 207), fill="#45606b")
        rectangle((1, 208, w - 2, 208), fill="#697f87")
        return image
    raise ValueError(name)


def sabotage_art(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    image = Image.new("RGB", (width * scale, height * scale), INK)
    draw = ImageDraw.Draw(image)
    if name == "SABUPR":
        bevel(draw, (0, 0, 75, 15), pressed=True, scale=scale)
        return image

    # SabotageControlBounds in src/data/SCHIRM.INC has exclusive right and bottom edges.
    draw.rectangle(scaled_bounds((0, 0, 410, 216), scale), fill="#233945", outline="#697f87", width=scale)
    draw.rectangle(scaled_bounds((1, 1, 409, 15), scale), fill="#182c36")
    draw.rectangle(scaled_bounds((16, 15, 409, 15), scale), fill="#a58c5d")
    image.paste(close_icon((15, 15), scale), (0, 0))
    for box in ((8, 43, 111, 188), (114, 45, 240, 171), (242, 43, 402, 188)):
        draw.rectangle(scaled_bounds(box, scale), fill="#1c333e", outline="#3b5260", width=scale)
    for left in (244, 325):
        bevel(draw, (left, 191, left + 75, 206), pressed=False, scale=scale)
    return image


def control(size: tuple[int,int], name: str) -> Image.Image:
    if name in CONTROL_PANELS:
        return control_panel(size, name)
    w,h = size
    image = Image.new("RGB",size,INK)
    d = ImageDraw.Draw(image)
    pressed = name.endswith(("PR", "PRE", "PRES")) or name in {"UEBIGPRE", "UESMAPRE", "STRAKN2P", "MINIMIZP"}
    if name.startswith("STRAKN"):
        return native_icon("checked" if pressed else "unchecked", size, pressed)
    if name in {"GELDCH", "GELDCHPR"}:
        # The insurance toggle blits only a height-by-height square from the left (UIBASE TBitmapToggle.Draw).
        image.paste(native_icon("checked" if pressed else "unchecked", (h, h), pressed), (0, 0))
        return image
    if name == "KOMP":
        # The compass window is 60 by 76 (KOMPASS.PAS); the game draws the close and arrow buttons.
        d.rectangle((0, 0, w - 1, h - 1), fill="#233945")
        d.rectangle((0, 0, 59, 75), outline="#697f87")
        d.rectangle((1, 1, 58, 15), fill="#182c36")
        d.line((16, 15, 58, 15), fill="#a58c5d")
        return image
    if name in {"KOMPKN", "KOMPKNPR"}:
        return native_icon("compass", size, pressed)
    if name in {"UEBIGPRE", "UESMAPRE"}:
        return native_icon("minimize", size, pressed)
    face = PRESSED_FACE if pressed else FACE
    if name.startswith(("HIGHBU", "STRAKN")):
        face = "#226064" if pressed else "#344f5c"
    for hue,color in PLAYER_COLORS.items():
        if name.startswith("ST"+hue):
            face = color
    border = max(1,min(3,min(size)//12))
    if min(size) > 3:
        d.rectangle((1,1,w-2,h-2),fill=face,outline=RIM,width=border)
        if w > 6 and h > 6:
            bright,shadow = (INK,HIGHLIGHT) if pressed else (HIGHLIGHT,INK)
            d.line((2,h-3,2,2,w-3,2), fill=bright, width=border)
            d.line((3,h-3,w-3,h-3,w-3,3), fill=shadow, width=border)
    if w >= 180 and h >= 90:
        panel(d,w,h)
        return image
    if min(size) < 9 or w/h > 5 or h/w > 4:
        return image
    if any(name.startswith(prefix) for prefix in ("STKN","STRAKN","BUTT","BMBUT","AUKTKN")):
        return image
    x,y = w//2,h//2
    radius = min(19, min(size)//3)
    line = max(1,radius//4)
    if name == "EXITBUPR" or name.startswith(("CLOSE", "MENUEX")):
        return native_icon("close", size, pressed)
    elif name.startswith(("MINIM","MINIMIZ")):
        return native_icon("minimize", size, pressed)
    elif any(name.startswith("ST"+hue) for hue in PLAYER_COLORS):
        if pressed:
            d.rectangle((x-radius,y-radius,x+radius,y+radius),outline=PAPER,width=line)
    elif name.startswith(("GELD", "BIL")):
        paint_symbol(d, "coins", x - radius, y - radius, radius * 2)
    elif name.startswith(("KAMERA","TVKNOP")):
        paint_symbol(d, "camera", x - radius, y - radius, radius * 2)
    else:
        directions = {
            ("DOWN","DOW","KOMPSU","SCROS"): 0,
            ("UP","KOMPNO"): 2,
            ("LINK","KOMPWE","IBBLNK"): 1,
            ("RECH","KOMPOS","IBBRTS"): 3,
        }
        direction = next((turn for tokens,turn in directions.items() if any(t in name for t in tokens)),None)
        if direction is not None:
            return native_icon(("down", "left", "up", "right")[direction], size, pressed)
        elif name.startswith(("BMDR","UE","SCS","SAS")):
            d.polygon([(x,y-radius),(x+radius,y),(x,y+radius),(x-radius,y)],outline=PAPER,width=line)
            d.line((x-radius//2,y,x+radius//2,y),fill=BRASS,width=line)
    return image


def panel(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    # Large backgrounds without their own layout; the game draws captions and controls over them.
    draw.rectangle((0, 0, width - 1, height - 1), fill="#233945", outline="#697f87")
    draw.rectangle((1, 1, width - 2, 16), fill="#182c36")
    draw.line((16, 16, width - 2, 16), fill="#a58c5d")


def file_menu(size: tuple[int, int], english: bool) -> Image.Image:
    image = Image.new("RGB", size, "#233945")
    draw = ImageDraw.Draw(image)
    # DATMENU draws into a 202 by 210 client area within the 208-pixel bitmap.
    draw.rectangle((0, 0, 201, 209), outline="#697f87")
    draw.rectangle((16, 1, 200, 15), fill="#182c36")
    draw.line((16, 15, 200, 15), fill="#a58c5d")
    draw.rectangle((96, 44, 193, 155), fill="#182c36", outline="#627984")
    draw.rectangle((7, 89, 89, 109), fill="#142832", outline="#627984")
    image.paste(native_icon("close", (16, 16)), (0, 0))

    rows = (49, 71, 114, 136, 158, 186) if english else (49, 71, 114, 136, 186)
    buttons = [(8, y, 85, y + 18) for y in rows] + [(106, 186, 183, 204)]
    for left, top, right, bottom in buttons:
        draw.rectangle((left, top, right, bottom), fill="#38535e", outline="#697f87")
        draw.line((left + 1, bottom - 1, right - 1, bottom - 1), fill="#192d37")
    return image


def map_loader_bitmap(size: tuple[int, int], name: str) -> Image.Image:
    if name == "DATLISTE":
        image = Image.new("RGB", size, "#182c36")
        ImageDraw.Draw(image).rectangle((0, 0, 95, 107), outline="#627984")
        return image
    image = Image.new("RGB", size, "#233945")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 145, 209), outline="#697f87")
    draw.rectangle((16, 1, 144, 15), fill="#182c36")
    draw.line((16, 15, 144, 15), fill="#a58c5d")
    return image


def ending_window(size: tuple[int, int], frame: bool) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size, "#233945")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#68818a")
    if frame:
        draw.rectangle((4, 4, 437, 325), fill="#182c36", outline=BRASS)
    else:
        # SCHLUSS draws the title at the top, labels in fixed rows, and buttons at y=294.
        draw.rectangle((1, 1, width - 2, 16), fill="#182c36")
        draw.line((1, 16, width - 2, 16), fill=BRASS)
        for top in (27, 69, 111, 153, 195):
            draw.rectangle((11, top, width - 12, top + 38), fill="#1c313d", outline="#405c68")
        draw.line((11, 234, width - 12, 234), fill=BRASS)
        draw.line((11, 288, width - 12, 288), fill="#68818a")
    return image
