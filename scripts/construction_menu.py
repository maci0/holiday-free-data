"""Build menu choices and the geometry shared with its button and panel art."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from airfield_art import AIRFIELD_TIERS
from building_art import SURF_RENTAL, footprints
from control_art import bevel, panel_badge, scaled_bounds, surface
from main_toolbar import gradient, inlay, native_icon, title_bar
from terrain_art import MATERIAL_COLORS, land_material

MODE_CHOICES = (
    (0,1,2,13,15), (53,54), (3,4,5,19,20,25,61,71), (21,22,57,59,63),
    (6,7,9,58,64,65), (23,24,34,72,73,74,75),
    (12,76,77,78,79,80,87), (), (SURF_RENTAL,10,26,27), tuple(kinds[0] for _, _, kinds in AIRFIELD_TIERS), (88,92,96), (28,32,33),
)
FOUR_FACINGS = {88,92,96}


def bounds(width: int, height: int) -> list[tuple[int,int,int,int]]:
    offset = width-424
    footer = height-25
    info = 253+offset
    rows = [
        (0,0,width-1,height-1), (0,0,15,15), (16,0,width-1,15), (20,1,width-5,15),
        (44,25,75,43), (47,27,72,40), (44,footer-2,75,footer+16), (47,footer,72,footer+13),
        (10,48,134,footer-6), (142,46,info-8,footer-20),
        (info-24,footer-36,info-9,footer-21), (137,footer-18,info-4,footer-5),
        (info,46,width-8,footer-5),
    ]
    for index in range(5):
        y = 48+index*15
        if index == 0:
            spans = ((info+3,info+42),(info+44,info+117),(info+120,width-10))
        elif index == 1:
            spans = ((info+3,info+55),(info+57,info+83),(info+87,width-9))
        elif index in (2,4):
            spans = ((info+3,width-10),)
        else:
            spans = ((info+3,info+90),(info+92,width-10))
        rows.extend((left,y,right,y+13) for left,right in spans)
    for y in (123,138):
        spans = ((info+3,info+92),(info+96,width-10)) if y==123 else (
            (info+3,info+50),(info+53,info+102),(info+106,width-10))
        rows.extend((left,y,right,y+13) for left,right in spans)
    rows.extend([
        (info-1,footer-2,info+78,footer+16),(info,footer,info+79,footer+15),
        (info+80,footer-2,info+159,footer+16),(info+81,footer,info+160,footer+15),
    ])
    assert len(rows)==32
    return rows


def build_menu_table() -> list[str]:
    turns = footprints()
    rows = []
    for mode,choices in enumerate(MODE_CHOICES,9):
        rows.append(f"Construction category {mode}")
        for kind in choices:
            other = turns[kind][1]
            if kind in FOUR_FACINGS:
                variants = (kind,kind+1,kind+2,kind+3)
            elif other != kind:
                variants = (kind,other,kind,other)
            else:
                variants = (kind,-1,-1,-1)
            rows.append(" ".join(str(item) for item in variants))
        rows.extend(["-1 -1 -1 -1"]*(20-len(choices)))
    rows.append("Menu rectangles")
    for size in ((424,186),(488,252)):
        rows.extend("".join(f"{value:5d}" for value in row) for row in bounds(*size))
    return rows


def build_menu_bitmap(size: tuple[int,int], scale: int = 1) -> Image.Image:
    rows = bounds(*size)
    w, h = size
    menu = surface(size, scale)
    light = gradient(menu.size, "#f6dba8", "#c39b67", "#a37346")
    menu = Image.blend(ImageOps.colorize(menu.convert("L"), "#4f371f", "#fff2d1", "#ae8252",
                                        midpoint=167), light, .24)
    draw = ImageDraw.Draw(menu)
    for index in (8, 9, 11, 12):
        left, top, right, bottom = rows[index]
        draw.rectangle(scaled_bounds((left-2, top-2, right+2, bottom+2), scale),
                       fill="#cfad81", outline="#efcb96", width=scale)
        draw.rectangle(scaled_bounds((left-1, top-1, right+1, bottom+1), scale), outline="#62472f", width=scale)
    menu.paste(title_bar((w-16,16),scale), (16*scale,0))
    for y, shade in ((16, "#f2d4a0"), (17, "#8f6440"), (h-3, "#ebc18a"), (h-2, "#805433")):
        draw.rectangle(scaled_bounds((1, y, w-2, y), scale), fill=shade)
    # The list uses black and white text over the same pixels.
    draw.rectangle(scaled_bounds(rows[8], scale), fill="#84745f")
    left, top, right, bottom = rows[11]
    label = gradient(((right-left+1)*scale, (bottom-top+1)*scale), "#674932", "#79583a", "#66482f")
    menu.paste(label, (left*scale, top*scale))
    for index, icon in ((9, "cabin"), (12, "ledger")):
        left,_,right,_ = rows[index]
        panel_badge(menu, icon, left, right, 30, scale)
    for index in (4, 6):
        x, y, right, bottom = rows[index]
        for start, end in ((11, x-5), (right+5, 133)):
            for offset, shade in enumerate(("#865f3b", "#ffeabd")):
                draw.rectangle(scaled_bounds((start,y+9+offset,end,y+9+offset),scale), fill=shade)
    left,top,right,bottom = rows[12]
    paper_width = (right-left+1)*scale
    papers = (
        gradient((paper_width, 15*scale), "#ebd4ae", "#e4c89e", "#e7cda7"),
        gradient((paper_width, 15*scale), "#faefd6", "#f2e3c8", "#edddc2"),
    )
    for row in range(7):
        y = top+1+15*row
        menu.paste(papers[row % 2], (left*scale, y*scale))
        draw.rectangle(scaled_bounds((left+1, y+14, right-1, y+14), scale), fill="#ceb38c")
    horizon = top + 108
    if h == 252:
        # The tall layout has an unused panel below the seven native price rows.
        with Image.open(Path(__file__).resolve().parents[1] / "art/headland-light.webp") as light:
            print_size = ((right-left+1)*scale, (bottom-horizon+1)*scale)
            coast = ImageOps.fit(light.convert("L"), print_size, Image.Resampling.LANCZOS, centering=(.5,.18))
        menu.paste(ImageOps.colorize(coast, "#513722", "#fff2c6", "#bb9568", midpoint=129),
                   (left*scale, horizon*scale))
        draw.rectangle(scaled_bounds((left, horizon, right, bottom), scale), outline="#976f47", width=scale)
        draw.rectangle(scaled_bounds((left+1, horizon+1, right-1, bottom-1), scale), outline="#e9ca94",
                       width=max(1, scale//2))
    for index, label in ((1,"CLOSE"), (4,"UP"), (6,"DOWN"), (10,"BMDR"), (28,"BUTT"), (30,"BUTT")):
        x, y, right, bottom = rows[index]
        image = construction_button((right-x+1, bottom-y+1), ("BUILD" if index == 30 else label), scale)
        menu.paste(image, (x*scale, y*scale))
    return menu


BACKGROUND_SCALE = 8
BACKGROUNDS = {"BACKGRAS", "BACKSAND"}


def construction_background(size: tuple[int, int], name: str, art: Path) -> Image.Image:
    width, height = (value * BACKGROUND_SCALE for value in size)
    terrain = int(name == "BACKGRAS")
    texture = ImageOps.fit(land_material(art, terrain), (width, height), Image.Resampling.LANCZOS)
    surface = Image.blend(texture, Image.new("RGB", texture.size, MATERIAL_COLORS[terrain]), .60 if terrain else .18)
    # Both menus sample the top-left crop. Keep the light near their shared centre.
    light = Image.radial_gradient("L").resize((width*2, height*2)).crop(
        (width*2//3, height*5//8, width*5//3, height*13//8))
    shade = Image.new("RGB", surface.size, "#153b22" if terrain else "#684626")
    return Image.composite(Image.blend(surface, shade, .55), surface, light)


CONSTRUCTION_CONTROLS = {"BMBUTPRE", "STKN", "STKNPR"}


def construction_button(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    pressed = name.endswith(("PR", "PRE", "PRES"))
    image = Image.new("RGB", (width * scale, height * scale))
    draw = ImageDraw.Draw(image)
    bevel(image, (0, 0, width - 1, height - 1), pressed, scale, primary=name == "BUILD")
    if name in {"STKN", "STKNPR"}:
        for x in (10, width-10):
            pin = inlay(7, 6*scale)
            image.paste(pin, ((x-3)*scale, (height//2-3)*scale), pin)
    symbols = {"UP": "up", "BMUPPRES": "up", "DOWN": "down", "BMDOWNPR": "down",
               "BMDR": "rotate", "BMDREHBU": "rotate", "BMDRBUPR": "rotate", "CLOSE": "close"}
    symbol = symbols.get(name)
    if symbol is not None:
        image = native_icon(symbol, size, pressed, scale=scale)
    if symbol in {"up", "down"} or name in {"BUTT", "BMBUTPRE"}:
        image = ImageOps.colorize(image.convert("L"), "#422511", "#fff9dc", "#c69a62", midpoint=162)
    if name in {"BUTT", "BUILD", "BMBUTPRE"}:
        draw = ImageDraw.Draw(image)
        draw.rectangle(scaled_bounds((3, height-3, width-4, height-3), scale),
                       fill="#e1bd84" if pressed else "#9f754c")
    return image
