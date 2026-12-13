"""Draw period-appropriate beveled controls at their native dimensions."""
from PIL import Image, ImageDraw, ImageOps

from main_toolbar import application_icon, gradient, icon_tile, native_icon, title_bar

INK = "#153355"
HIGHLIGHT = "#cef8ff"
PAPER = "#fcf5dc"
TITLE_FACE = "#552587"
BRASS = "#ffbd47"
PLAYER_COLORS = {
    "BLAU":"#264da7", "CYAN":"#2799a7", "GELB":"#e7bb52", "GRUE":"#56804d",
    "LILA":"#7a5e94", "ORAN":"#d48a46", "ROSA":"#c37698", "ROT":"#b74b3e",
}


PLAYER_GRAPH = ("#4d9aff", "#46eae1", "#ffe257", "#89df5b", "#ce99ff", "#ff9c32",
                "#ff9dd0", "#ff5557", "#ffedc9", "#9fbad4", "#d6f46a", "#5fc894")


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
    vertical = size[0] < size[1]
    length, width = (h, w) if vertical else (w, h)
    track = gradient((length,width), "#061528", "#176080", "#0a273f")
    draw = ImageDraw.Draw(track)
    draw.rectangle((0, 0, length-1, width-1), outline="#6090ad", width=scale)
    draw.rectangle((0, 4*scale, length-1, width-4*scale-1), fill="#0d2a49")
    for x in range(3*scale, length, 6*scale):
        depth = (3 if (x//scale)%30 == 3 else 1)*scale
        draw.line((x, width//2-depth, x, width//2+depth), fill="#4f8199", width=scale)
    if vertical:
        track = track.transpose(Image.Transpose.TRANSPOSE)
    if name in MAP_SCROLL_TRACKS:
        vertical, extent, start, end = MAP_SCROLL_TRACKS[name]
        offset = (extent - 16) * scale
        track.paste(icon_tile(start, (16, 16), scale=scale), (0, 0))
        track.paste(icon_tile(end, (16, 16), scale=scale), (0, offset) if vertical else (offset, 0))
    return track


def scaled_bounds(box: tuple[int, int, int, int], scale: int) -> tuple[int, int, int, int]:
    left, top, right, bottom = box
    return left * scale, top * scale, (right + 1) * scale - 1, (bottom + 1) * scale - 1


def surface(size: tuple[int, int], scale: int) -> Image.Image:
    """Marine lacquer with a sunlit lip and a recessed lower edge."""
    w, h = size
    image = gradient((w*scale,h*scale), "#194864", "#143452", "#0b1d37")
    draw = ImageDraw.Draw(image)
    for inset, shade in enumerate(("#06172a", "#77b7cc", "#112b48")):
        draw.rectangle(scaled_bounds((inset, inset, w-inset-1, h-inset-1), scale),
                       outline=shade, width=scale)
    for x in (4, w-5):
        for y in (4, h-5):
            draw.rectangle(scaled_bounds((x-1,y-1,x+1,y+1), scale), fill="#08263c")
            draw.rectangle(scaled_bounds((x,y,x,y), scale), fill="#ffcf6c")
    return image


def inset_panel(draw: ImageDraw.ImageDraw, box: tuple[int,int,int,int], scale: int) -> None:
    left,top,right,bottom = box
    for i, color in enumerate(("#537e97", "#061528", "#112c49")):
        draw.rectangle(scaled_bounds((left+i,top+i,right-i,bottom-i),scale), fill=color)
    draw.rectangle(scaled_bounds((left+2,top+2,right-2,top+2),scale),fill="#0a213d")


def bevel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], pressed: bool,
          scale: int = 1, *, primary: bool = False) -> None:
    left, top, right, bottom = box
    edge, lip = ("#fcc449", "#08192e") if pressed else ("#041630", "#a3e1ee")
    if primary and not pressed:
        lip = "#84f5ce"
    draw.rounded_rectangle(scaled_bounds(box, scale), radius=3*scale, fill=edge)
    draw.rounded_rectangle(scaled_bounds((left+1,top+1,right-1,bottom-1),scale),
                           radius=2*scale, fill=lip)
    draw.rectangle(scaled_bounds((left+2,bottom-2,right-2,bottom-1),scale),
                   fill="#47bfc6" if pressed else "#0a2943")
    colors = ((7,40,60),(9,87,104),(14,114,119)) if pressed else (
        ((13,139,132),(6,86,96),(5,62,77)) if primary else ((56,121,166),(26,70,113),(12,47,86)))
    height = (bottom-top-3)*scale
    for i in range(height):
        t = i / height
        a,b = colors[:2] if t < .45 else colors[1:]
        amount = t/.45 if t < .45 else (t-.45)/.55
        color = tuple(round(u+(v-u)*amount) for u,v in zip(a,b,strict=True))
        y = (top+2)*scale+i
        draw.line(((left+2)*scale, y, (right-1)*scale-1, y), fill=color)
    if not pressed and bottom-top >= 18:
        draw.line(((left+4)*scale, (top+2)*scale, (right-4)*scale, (top+2)*scale),
                  fill="#3cd1bf" if primary else "#70b0d0", width=max(1,scale//2))


SABOTAGE_ART = {"SAMENU", "SABUPR"}
PANEL_SCALE = 8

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
    icon = icon_tile("close", size, scale=PANEL_SCALE)
    if scale != PANEL_SCALE:
        icon = icon.resize((size[0] * scale, size[1] * scale), Image.Resampling.LANCZOS)
    return icon


def control_panel(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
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
        rectangle((0, 0, 184, 84), outline="#7ac6e2")
        rectangle((1, 1, 183, 15), fill=TITLE_FACE)
        rectangle((16, 15, 183, 15), fill="#ffc450")
        image.paste(close_icon((16, 16), scale), (0, 0))
        inset_panel(d, (6,22,178,52), scale)
        for left in (10, 98):
            bevel(d, (left, 61, left + 78, 76), pressed=False, scale=scale, primary=left == 98)
        return image
    if name == "BILBUTPR":
        bevel(d, (0, 0, 78, 15), pressed=True, scale=scale)
        return image
    if name == "WASNUN":
        # The message sits at y 21 and the progress bar at (50, 60, 100, 20); see WASNUN.PAS.
        rectangle((0, 0, w - 1, h - 1), outline="#7ac6e2")
        rectangle((16, 44, w - 17, 44), fill="#ffc450")
        inset_panel(d, (48,58,151,81), scale)
        return image
    if name in {"PROZENT", "PROZENTP"}:
        filled = name == "PROZENTP"
        image = gradient(image.size, *(
            ("#95ffde", "#0dbeab", "#027176") if filled else ("#040f24", "#0e2843", "#274863")))
        d = ImageDraw.Draw(image)
        for x in range(4,w,5):
            d.rectangle(scaled_bounds((x,2,x,h-3),scale),fill="#087879" if filled else "#173553")
        d.rectangle(scaled_bounds((0,0,w-1,h-1),scale), outline="#72b3ca", width=scale)
        return image
    if name == "MENUAUS":
        # Ten 32-pixel gauge cells; UBERMENU.PAS shows cell k for 100 - 10k percent and writes the value over it.
        for cell in range(10):
            left = cell * 32
            rectangle((left, 0, left + 31, 15), fill="#102941", outline="#427392")
            rectangle((left + 1, 1, left + 3 * (10 - cell), 14), fill="#04675f")
            rectangle((left+1,1,left+3*(10-cell),1), fill="#50d5b2")
        return image
    if name in {"MENUBU", "MENUBUPR"}:
        bevel(d, (0, 0, w - 1, h - 1), pressed=name == "MENUBUPR", scale=scale)
        return image
    if name == "MENU":
        # Rows start at y 48 every 16 pixels beside the scroll bar at x 299; see InitializeMenu in UBERMENU.PAS.
        rectangle((0, 0, 319, 319), outline="#7ac6e2")
        rectangle((1, 1, 318, 16), fill=TITLE_FACE)
        rectangle((16, 16, 318, 16), fill="#ffc450")
        rectangle((4, 29, 315, 45), fill="#102941")
        rectangle((4, 47, 297, 246), fill="#153154", outline="#427392")
        for top in range(64, 246, 32):
            rectangle((5, top, 296, min(top + 15, 245)), fill="#245278")
        rectangle((178, 247, 286, 282), fill="#153154", outline="#427392")
        rectangle((4, 284, 315, 284), fill="#427392")
        return image
    if name in {"AUKTLEIS", "AUKTFENS", "AUKTKNOP"}:
        rectangle((0, 0, w - 1, h - 1), outline="#7ac6e2")
        if name == "AUKTLEIS":
            return title_bar(size, scale)
        elif name == "AUKTFENS":
            inset_panel(d, (15,6,181,59), scale)
            # Bid and back buttons, auction regions 3 and 4; AUKTKNOP is blitted over them 102 by 26.
            for top in (7, 35):
                bevel(d, (197, top, 298, top + 25), False, scale=scale, primary=top == 7)
        else:
            bevel(d, (0, 0, 101, 25), True, scale=scale)
        return image
    if name in {"HIGHSCOR", "HIGHSCO2"}:
        rectangle((0, 0, w - 1, h - 1), outline="#7ac6e2")
        rectangle((1, 1, w - 2, 21), fill=TITLE_FACE)
        rectangle((16, 21, w - 2, 21), fill="#ffc450")
        rectangle((1, 30, w - 2, 47), fill="#102941")
        for row in range(10):
            top = 48 + 16 * row
            rectangle((1, top, w - 2, top + 15), fill=("#102746" if row % 2 == 0 else "#1d4261"))
            if row < 3:
                rectangle((1, top, 3, top+15), fill=("#ffca4f","#bee4f5","#ee9254")[row])
        for x in (128, 256, 384, 512):
            rectangle((x, 30, x, 207), fill="#437695")
        rectangle((1, 208, w - 2, 208), fill="#7ac6e2")
        return image
    if name == "DATLISTE":
        inset_panel(d, (0,0,95,107), scale)
        return image
    if name == "DATWIN2A":
        rectangle((0, 0, 145, 209), outline="#7ac6e2")
        rectangle((16, 1, 144, 15), fill=TITLE_FACE)
        rectangle((16, 15, 144, 15), fill="#ffc450")
        return image
    if name in {"DATWIN1C", "DATWIN1D"}:
        # DATMENU uses a 202 by 210 client area within the 208-pixel bitmap.
        rectangle((0, 0, 201, 209), outline="#7ac6e2")
        rectangle((16, 1, 200, 15), fill=TITLE_FACE)
        rectangle((16, 15, 200, 15), fill="#ffc450")
        inset_panel(d, (96,44,193,155), scale)
        inset_panel(d, (7,89,89,109), scale)
        image.paste(close_icon((16, 16), scale), (0, 0))
        rows = (49, 71, 114, 136, 158, 186) if name == "DATWIN1D" else (49, 71, 114, 136, 186)
        buttons = [(8, y, 85, y + 18) for y in rows] + [(106, 186, 183, 204)]
        for left, top, right, bottom in buttons:
            bevel(d, (left, top, right, bottom), False, scale)
        return image
    if name in {"SCHLRAHM", "SCHLUSS"}:
        rectangle((0, 0, w - 1, h - 1), outline="#91cfe6")
        if name == "SCHLRAHM":
            inset_panel(d, (3,3,438,326), scale)
            rectangle((4,4,437,325),outline=BRASS)
        else:
            # SCHLUSS draws labels in fixed rows and buttons at y=294.
            rectangle((1, 1, w - 2, 16), fill=TITLE_FACE)
            rectangle((1, 16, w - 2, 16), fill=BRASS)
            for top in (27, 69, 111, 153, 195):
                inset_panel(d, (11,top,w-12,top+38), scale)
            rectangle((11, 234, w - 12, 234), fill=BRASS)
            rectangle((11, 288, w - 12, 288), fill="#91cfe6")
        return image
    raise ValueError(name)


def sabotage_art(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    image = surface(size, scale)
    draw = ImageDraw.Draw(image)
    if name == "SABUPR":
        bevel(draw, (0, 0, 75, 15), pressed=True, scale=scale)
        return image

    # SabotageControlBounds in src/data/SCHIRM.INC has exclusive right and bottom edges.
    draw.rectangle(scaled_bounds((0, 0, 410, 216), scale), outline="#7ac6e2", width=scale)
    image.paste(title_bar((409, 15), scale), (scale, scale))
    draw.rectangle(scaled_bounds((16, 15, 409, 15), scale), fill="#ffc450")
    image.paste(close_icon((15, 15), scale), (0, 0))
    for box in ((8, 43, 111, 188), (114, 45, 240, 171), (242, 43, 402, 188)):
        inset_panel(draw, box, scale)
    for left in (244, 325):
        bevel(draw, (left, 191, left + 75, 206), pressed=False, scale=scale)
    return image


def control(size: tuple[int,int], name: str, scale: int = 1) -> Image.Image:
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
    if name.startswith("STRAKN"):
        return native_icon("checked" if pressed else "unchecked", size, pressed, scale=scale)
    if name in {"GELDCH", "GELDCHPR"}:
        # The insurance toggle blits only a height-by-height square from the left (UIBASE TBitmapToggle.Draw).
        image.paste(native_icon("checked" if pressed else "unchecked", (h, h), pressed, scale=scale), (0, 0))
        return image
    if name == "KOMP":
        # The compass window is 60 by 76 (KOMPASS.PAS); the game draws the close and arrow buttons.
        image = surface(size,scale)
        d = ImageDraw.Draw(image)
        rectangle((0, 0, 59, 75), outline="#7ac6e2")
        image.paste(title_bar((58,15),scale),(scale,scale))
        rectangle((16, 15, 58, 15), fill="#ffc450")
        return image
    if name in {"KOMPKN", "KOMPKNPR"}:
        return native_icon("compass", size, pressed, scale=scale)
    if name in {"UEBIGPRE", "UESMAPRE"}:
        return native_icon("minimize", size, pressed, scale=scale)
    if name in {"RECHTECK", "HIGHBU", "HIGHBUPR", "DATB1", "DATB1PR", "STSTKN", "STSTKNPR"}:
        bevel(d, (0, 0, w-1, h-1), pressed, scale)
        return image
    swatch = PLAYER_COLORS.get(name[2:].removesuffix("PR")) if name.startswith("ST") else None
    if swatch:
        rectangle((0, 0, w-1, h-1), fill="#071b36")
        rectangle((1, 1, w-2, h-2), fill="#20222a", outline=PAPER if pressed else "#74737b")
        chip = ImageOps.colorize(Image.linear_gradient("L").resize(((w-6)*scale,(h-6)*scale)),
                                 "#fff7bc", "#141633", swatch, midpoint=92)
        image.paste(chip, (3*scale, 3*scale))
        if pressed:
            points = [(u*scale, v*scale) for u, v in ((4, 8), (7, 11), (12, 5))]
            d.line(points, fill="#342f30", width=4*scale, joint="curve")
            d.line(points, fill=PAPER, width=2*scale, joint="curve")
        else:
            rectangle((3, 3, w-4, 3), fill="#ffe8b6")
            rectangle((4, 4, 6, 4), fill=PAPER)
        return image
    if name in {"BILANZ3","BILANZ4","BILANZ5","BILANZ6","BILANZDF","SABOWIN2","SECOND",
                "KANNWEG","AUKTION1","AUKTION2","DATWIN1B"}:
        image = surface(size, scale)
        image.paste(title_bar((w-2,16),scale),(scale,scale))
        if h > 60:
            inset_panel(ImageDraw.Draw(image),(6,23,w-7,h-7),scale)
        return image
    if name == "EXITBUPR":
        bevel(d, (0,0,w-1,h-1), True, scale)
        return image
    for prefixes, icon in (
        (("CLOSE", "MENUEX"), "close"), (("MINIM",), "minimize"),
        (("BMLINK","KOMPWE"), "left"), (("BMRECH","KOMPOS"), "right"),
        (("DATDOW","SADOWN","KOMPSU"), "down"), (("DATUP","SAUP","KOMPNO"), "up"),
    ):
        if name.startswith(prefixes):
            return native_icon(icon, size, pressed, scale=scale)
    raise ValueError(name)
