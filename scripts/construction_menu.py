"""Build menu choices and the geometry shared with its button and panel art."""
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageOps

from airfield_art import AIRFIELD_TIERS
from building_art import SURF_RENTAL, footprints
from control_art import bevel, inset_panel, scaled_bounds, surface
from main_toolbar import native_icon, symbol, title_bar
from terrain_art import MATERIAL_COLORS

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
    menu = surface(size,scale)
    draw = ImageDraw.Draw(menu)
    for index in (8,9,12):
        inset_panel(draw, rows[index], scale)
    left, top, right, bottom = rows[11]
    inset_panel(draw, (left,top-1,right,bottom+1), scale)
    menu = ImageOps.colorize(menu.convert("L"), "#4f371f", "#f6e6ca", "#aa875b", midpoint=167)
    draw = ImageDraw.Draw(menu)
    menu.paste(title_bar((w-16,16),scale), (16*scale,0))
    # White denotes the current choice. Its neighbours share the same background in black.
    for i, color in ((8, "#84745f"), (11, "#5e4329")):
        x, y, right, bottom = rows[i]
        draw.rectangle(scaled_bounds((x+1,y,right-1,bottom), scale), fill=color)
    # The band between the caption and the preview is clear of item text.
    for index, icon in ((9,"cabin"), (12,"ledger")):
        left,_,right,_ = rows[index]
        x = (left+right)//2
        for start,end in ((left,x-16),(x+16,right)):
            draw.rectangle(scaled_bounds((start,30,end,30),scale),fill="#775b37")
            draw.rectangle(scaled_bounds((start,31,end,31),scale),fill="#f0e0bd")
        badge = symbol(icon).resize((22*scale,22*scale), Image.Resampling.LANCZOS)
        menu.paste(badge, ((x-11)*scale,20*scale), badge)
    left,top,right,bottom = rows[12]
    for y in range(top+16,bottom-2,30):
        draw.rectangle(scaled_bounds((left+2,y,right-2,min(y+14,bottom-2)),scale),fill="#e5ceaa")
    for index, label in ((1,"CLOSE"), (4,"UP"), (6,"DOWN"), (10,"BMDR"), (28,"BUTT"), (30,"BUTT")):
        x, y, right, bottom = rows[index]
        image = construction_button((right-x+1, bottom-y+1), ("BUILD" if index == 30 else label), scale)
        menu.paste(image, (x*scale, y*scale))
    return menu


BACKGROUND_SCALE = 8
BACKGROUNDS = {"BACKGRAS", "BACKSAND"}


def construction_background(size: tuple[int, int], name: str, seed: int, art: Path) -> Image.Image:
    width, height = (value * BACKGROUND_SCALE for value in size)
    if name == "BACKGRAS":
        with Image.open(art / "grass.webp") as grass:
            blades = ImageOps.fit(grass.convert("RGB"), (width, height), Image.Resampling.LANCZOS)
        return Image.blend(blades, Image.new("RGB", blades.size, MATERIAL_COLORS[1]), .42)
    rng = Random(seed)
    color_low, color_mid, color_high, fleck = "#806649", "#b29670", "#c8ac85", "#d7bd94"

    def noise_layer(columns: int, rows: int) -> Image.Image:
        noise = Image.frombytes("L", (columns, rows), rng.randbytes(columns * rows))
        return noise.resize((width, height), Image.Resampling.BICUBIC)

    broad = noise_layer(12, 10)
    grain = noise_layer(width, height)
    illumination = ImageOps.invert(Image.radial_gradient("L")).resize((width, height), Image.Resampling.BICUBIC)
    texture = Image.blend(Image.blend(broad, grain, .68), illumination, .32)
    canvas = ImageOps.colorize(texture, color_low, color_high, color_mid, midpoint=117)
    draw = ImageDraw.Draw(canvas)
    for _ in range(2200):
        x, y = rng.randrange(width), rng.randrange(height)
        length = rng.randrange(2, 8)
        draw.line((x, y, x + length, y - 1), fill=fleck, width=3)
    return canvas


CONSTRUCTION_CONTROLS = {"BMBUTPRE", "STKN", "STKNPR"}


def construction_button(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    pressed = name.endswith(("PR", "PRE", "PRES"))
    image = Image.new("RGB", (width * scale, height * scale))
    draw = ImageDraw.Draw(image)
    bevel(draw, (0, 0, width - 1, height - 1), pressed, scale, primary=name == "BUILD")
    if name in {"STKN", "STKNPR"}:
        for x in (10, width-10):
            draw.polygon([((x+u)*scale, (height//2+v)*scale)
                          for u,v in ((-2,0), (0,-2), (2,0), (0,2))], fill="#805835")
    symbols = {"UP": "up", "BMUPPRES": "up", "DOWN": "down", "BMDOWNPR": "down",
               "BMDR": "rotate", "BMDREHBU": "rotate", "BMDRBUPR": "rotate", "CLOSE": "close"}
    symbol = symbols.get(name)
    return image if symbol is None else native_icon(symbol, size, pressed, scale=scale)
