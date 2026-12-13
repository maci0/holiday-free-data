"""Draw period-appropriate beveled controls at their native dimensions."""
from PIL import Image, ImageDraw, ImageOps

from main_toolbar import application_icon, gradient, icon_tile, native_icon, symbol, title_bar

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
    track = gradient((length,width), "#514e51", "#888586", "#625f61")
    draw = ImageDraw.Draw(track)
    draw.rectangle((0, 0, length-1, width-1), outline="#dfdfdf", width=scale)
    draw.rectangle((0, 4*scale, length-1, width-4*scale-1), fill="#727071")
    for x in range(3*scale, length, 6*scale):
        depth = (3 if (x//scale)%30 == 3 else 1)*scale
        draw.line((x, width//2-depth, x, width//2+depth), fill="#cac9c9", width=scale)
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
    """Brushed silver frame with a raised rim."""
    w, h = size
    image = gradient((w*scale,h*scale), "#dadada", "#c2c2c2", "#aaa8aa")
    draw = ImageDraw.Draw(image)
    for inset, shade in enumerate(("#3d393a", "#ffffff", "#8b8787")):
        draw.rectangle(scaled_bounds((inset, inset, w-inset-1, h-inset-1), scale),
                       outline=shade, width=scale)
    for x in (4, w-5):
        for y in (4, h-5):
            draw.rectangle(scaled_bounds((x-1,y-1,x+1,y+1), scale), fill="#696568")
            draw.rectangle(scaled_bounds((x,y,x,y), scale), fill="#f8f5ef")
    return image


def inset_panel(draw: ImageDraw.ImageDraw, box: tuple[int,int,int,int], scale: int) -> None:
    left,top,right,bottom = box
    for i, color in enumerate(("#f5f5f5", "#514e51", "#cccccc")):
        draw.rectangle(scaled_bounds((left+i,top+i,right-i,bottom-i),scale), fill=color)
    draw.rectangle(scaled_bounds((left+2,top+2,right-2,top+2),scale),fill="#a7a7a7")


def bevel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], pressed: bool,
          scale: int = 1, *, primary: bool = False) -> None:
    left, top, right, bottom = box
    edge, lip = ("#484448", "#747174") if pressed else ("#494649", "#ffffff")
    if primary and not pressed:
        lip = "#fff4bf"
    draw.rounded_rectangle(scaled_bounds(box, scale), radius=3*scale, fill=edge)
    draw.rounded_rectangle(scaled_bounds((left+1,top+1,right-1,bottom-1),scale),
                           radius=2*scale, fill=lip)
    draw.rectangle(scaled_bounds((left+2,bottom-2,right-2,bottom-1),scale),
                   fill="#eaeaea" if pressed else "#797678")
    colors = ((142, 139, 141), (178, 175, 177), (204, 201, 202)) if pressed else (
        ((255, 238, 189), (226, 194, 135), (193, 154, 98)) if primary else
        ((236, 236, 236), (197, 197, 197), (164, 164, 164)))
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
                  fill="#fff7cf" if primary else "#f0f0f0", width=max(1,scale//2))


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


def panel_badge(image: Image.Image, icon: str, left: int, right: int, y: int, scale: int) -> None:
    """Enamel pictogram between two engraved rules."""
    draw = ImageDraw.Draw(image)
    x = (left+right)//2
    for start, end in ((left, x-15), (x+15, right)):
        for dy, color in enumerate(("#6c5744", "#fff6d6")):
            draw.rectangle(scaled_bounds((start, y+dy, end, y+dy), scale), fill=color)
        for pin in (start+3, end-3):
            draw.ellipse(scaled_bounds((pin-2,y-2,pin+2,y+2),scale), "#f2c97c", "#785329", scale)
    badge = symbol(icon).resize((22*scale, 22*scale), Image.Resampling.LANCZOS)
    image.paste(badge, ((x-11)*scale, (y-11)*scale), badge)


def rank_medal(rank: int, scale: int) -> Image.Image:
    edge, metal, light = (("#723908", "#ffbc20", "#fff5a1"),
                          ("#39455f", "#b2c8df", "#ffffff"),
                          ("#68362c", "#db7641", "#ffca86"))[rank]
    medal = Image.new("RGBA", (128, 128))
    draw = ImageDraw.Draw(medal)
    draw.polygon([(23, 4), (54, 4), (85, 56), (55, 56)], "#283d94")
    draw.polygon([(74, 4), (105, 4), (74, 56), (43, 56)], "#c21a42")
    draw.ellipse((19, 36, 108, 125), metal, edge, 8)
    draw.arc((27, 44, 100, 117), 164, 309, light, 8)
    draw.ellipse((35, 52, 92, 109), edge)
    draw.polygon([(64, 54), (71, 72), (91, 74), (75, 87), (80, 105),
                  (64, 94), (48, 105), (53, 87), (37, 74), (57, 72)], light)
    return medal.resize((16*scale, 16*scale), Image.Resampling.LANCZOS)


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
        rectangle((0, 0, 184, 84), outline="#706d70")
        rectangle((1, 1, 183, 15), fill=TITLE_FACE)
        rectangle((16, 15, 183, 15), fill="#633659")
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
        bevel(d, (0, 0, w - 1, h - 1), pressed=name == "MENUBUPR", scale=scale)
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
    if name == "AUKTLEIS":
        header = title_bar(size, scale).convert("L")
        image = ImageOps.colorize(header, "#002d36", "#69f5eb")
        image.paste(close_icon((16, 16), scale), (0, 0))
        return image
    if name in {"AUKTFENS", "AUKTKNOP"}:
        # All auction text is white. Only the 102×26 face is copied on press.
        if name == "AUKTKNOP":
            bevel(d, (0, 0, 101, 25), True, scale)
            return ImageOps.colorize(image.convert("L"), "#190f0b", "#a75d36", "#502114")
        image = gradient(image.size, "#bf794d", "#9c5233", "#65301c")
        d = ImageDraw.Draw(image)
        for x in (4, 10, 308, 314, 320, 326, 332):
            for i, color in enumerate(("#50210e", "#ffdc82", "#cd8738", "#743a1b")):
                rectangle((x+i, 0, x+i, 64), fill=color)
        rectangle((17, 4, 181, 60), fill="#ffcd80")
        rectangle((17, 4, 180, 59), fill="#45200e")
        image.paste(gradient((161*scale, 53*scale), "#392219", "#663622", "#502610"),
                    (19*scale, 6*scale))
        coins = symbol("coins").resize((25*scale, 25*scale), Image.Resampling.LANCZOS)
        image.paste(coins, (20*scale, 19*scale), coins)
        # The top line of the bid starts one pixel inside the button.
        for top, colors in ((7, ("#a24c27", "#883715", "#6f2d16")),
                            (35, ("#815138", "#74412c", "#5f2e17"))):
            rectangle((197, top, 298, top+25), fill="#371906")
            rectangle((197, top, 197, top+24), fill="#ffd992")
            rectangle((198, top+24, 297, top+24), fill="#b57649")
            face = gradient((98*scale, 22*scale), *colors)
            image.paste(face, (199*scale, (top+2)*scale))
            rectangle((198, top, 297, top), fill="#d99454")
        return image
    if name in {"HIGHSCOR", "HIGHSCO2"}:
        rectangle((1, 1, w - 2, 16), fill=TITLE_FACE)
        inset_panel(d, (3, 26, 636, 209), scale)
        rectangle((5, 28, 634, 47), fill="white")
        for row in range(10):
            top = 48 + 16 * row
            rectangle((5, top, 634, top + 15), fill=("#d2d2d2" if row % 2 == 0 else "#e5e5e5"))
            if row < 3:
                rectangle((5, top, 127, top+15), fill=("#ffe6a3", "#dbe8f4", "#f9cdac")[row])
                medal = rank_medal(row, scale)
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
        rectangle((0, 0, w-1, h-1), fill="#767676")
        for y in range(14, 106, 15):
            rectangle((0, y, w-1, y), fill="#676566")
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
                rectangle((x, y, x+27, y), fill="#8b8787")
                rectangle((x, y+1, x+27, y+1), fill=HIGHLIGHT)
        x, y, side = (73, 1, 14) if loader else (35, 21, 24)
        folder = symbol("folder").resize((side*scale, side*scale), Image.Resampling.LANCZOS)
        image.paste(folder, (x*scale, y*scale), folder)
        if loader:
            return image
        inset_panel(d, (7, 90, 89, 109), scale)
        rows = (49, 71, 114, 136, 158, 186) if name == "DATWIN1D" else (49, 71, 114, 136, 186)
        buttons = [(8, y, 85, y + 18) for y in rows] + [(106, 186, 183, 204)]
        for left, top, right, bottom in buttons:
            bevel(d, (left, top, right, bottom), False, scale)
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
        bevel(draw, (0, 0, 75, 15), pressed=True, scale=scale)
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
        bevel(draw, (left, 191, left + 75, 206), pressed=False, scale=scale, primary=left == 325)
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
    if name.startswith("STRAKN") or name in {"GELDCH", "GELDCHPR"}:
        # TBitmapToggle.Draw copies a square by height, 13×13 in the English scenario and records lists.
        side = 13 if name.startswith("STRAKN2") else h
        image.paste(native_icon("checked" if pressed else "unchecked", (side, side), pressed, scale=scale))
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
        return native_icon("minimize", size, pressed, scale=scale)
    if name in {"RECHTECK", "HIGHBU", "HIGHBUPR", "DATB1", "DATB1PR", "STSTKN", "STSTKNPR"}:
        # LADEN and HIGHSCOR crop the padding off the right side.
        width = {"DATB1": 78, "HIGHBU": 100}.get(name.removesuffix("PR"), w)
        bevel(d, (0, 0, width-1, h-1), pressed, scale)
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
