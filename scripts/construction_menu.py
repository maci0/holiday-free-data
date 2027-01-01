"""Build menu choices and the geometry shared with its button and panel art."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from control_art import bevel, coast_print, navigation_icon, panel_badge, scaled_bounds, surface
from main_toolbar import gradient, title_bar
from terrain_art import land_material


def bounds(width: int, height: int, currency_first: bool = False) -> list[tuple[int,int,int,int]]:
    """The English edition writes the pound sign before the amount."""
    offset = width-424
    footer = height-25
    info = 253+offset
    # The list holds whole rows of 15 pixels: 7 in the short window, 11 in the tall one.
    list_end = 50+(footer-56)//15*15
    down = min(footer+1, list_end+8)
    rows = [
        (0,0,width-1,height-1), (0,0,15,15), (16,0,width-1,15), (20,1,width-5,15),
        (44,22,75,40), (47,24,72,37), (44,down,75,down+18), (47,down+2,72,down+15),
        (8,48,111,list_end), (130,46,info-20,footer-20),
        (info-36,footer-36,info-21,footer-21), (118,footer-15,info-7,footer-2),
        (info,46,width-8,footer-8),
    ]
    # Every row right-aligns its number at one column and starts its unit at the next.
    number, unit = info+108, info+112
    pounds = (info+54, info+80)
    # The bilingual build writes "DM/M" into the monthly rows of this layout.
    monthly = (info+54, info+94)
    for index in range(5):
        y = 48+index*15
        if index == 0:
            spans = ((info+3,info+37),(info+38,number),(unit,width-10))
            if currency_first:
                spans = (spans[0],(info+82,width-9),pounds)
        elif index == 1:
            spans = ((info+3,info+80),(info+82,number),(unit,width-10))
        elif index in (2,4):
            spans = ((info+3,width-10),)
        else:
            spans = ((info+3,number),(unit,width-10))
            if currency_first and index == 3:
                spans = ((info+96,width-9),monthly)
        rows.extend((left,y,right,y+13) for left,right in spans)
    for y in (123,138):
        spans = ((info+3,number),(unit,width-10)) if y==123 else (
            (info+3,info+50),(info+52,number),(unit,width-10))
        if currency_first and y==138:
            spans = (spans[0],(info+96,width-9),monthly)
        rows.extend((left,y,right,y+13) for left,right in spans)
    rows.extend([
        (info-2,footer-1,info+77,footer+15),(info-1,footer+1,info+78,footer+14),
        (info+86,footer-1,info+165,footer+15),(info+87,footer+1,info+166,footer+14),
    ])
    assert len(rows)==32
    return rows


def build_menu_table(choices: list[str], currency_first: bool = False) -> list[str]:
    """Follow the original's twelve menus of twenty choices with the rectangles of our two windows."""
    rows = [*choices, "Menu rectangles"]
    for size in ((424,186),(488,252)):
        rows.extend("".join(f"{value:5d}" for value in row) for row in bounds(*size, currency_first))
    return rows


def build_menu_bitmap(size: tuple[int,int], scale: int = 1) -> Image.Image:
    rows = bounds(*size)
    w, h = size
    ivory = gradient((w*scale, h*scale), "#fff5d9", "#e5d3ac", "#bca073")
    grain = ImageOps.colorize(surface(size, scale).convert("L"), "#685037", "#fff7de")
    menu = Image.blend(ivory, grain, .22)
    draw = ImageDraw.Draw(menu)
    for inset, shade in enumerate(("#423525", "#c39860", "#fff1c6")):
        draw.rectangle(scaled_bounds((inset, 15+inset, w-1-inset, h-1-inset), scale),
                       outline=shade, width=scale)
    # The caption's cell starts one row below its plate, which centers the capitals.
    plate = (rows[11][0], rows[11][1]-1, rows[11][2], rows[11][3]-1)
    for left, top, right, bottom in (rows[8], rows[9], plate, rows[12]):
        draw.rectangle(scaled_bounds((left-2, top-2, right+2, bottom+2), scale),
                       fill="#fff0c7", outline="#967246", width=scale)
        draw.rectangle(scaled_bounds((left-1, top-1, right+1, bottom+1), scale),
                       fill="#5b472e")
    title = title_bar((w-16, 16), scale, w/2-9.5, 6).convert("L")
    menu.paste(ImageOps.colorize(title, "#0b211b", "#edce8e", "#2c4f3d", midpoint=112), (16*scale, 0))
    draw.rectangle(scaled_bounds((0, 16, w-1, 16), scale), fill="#9d794a")
    draw.rectangle(scaled_bounds((2, 17, w-3, 17), scale), fill="#ffe6ac")
    left, top, right, bottom = rows[8]
    draw.rectangle(scaled_bounds(rows[8], scale), fill="#707a66")
    # Match row luminance for the black and white glyphs.
    for row, y in enumerate(range(top+2, bottom, 15)):
        floor = min(y+14, bottom)
        draw.rectangle(scaled_bounds((left, y, right, floor), scale),
                       fill="#71796c" if row % 2 == 0 else "#817558")
        draw.rectangle(scaled_bounds((left, floor, right, floor), scale), fill="#676d59")
    left, top, right, bottom = plate
    label = gradient(((right-left+1)*scale, (bottom-top+1)*scale), "#294d40", "#234133", "#172d25")
    menu.paste(label, (left*scale, top*scale))
    for index, icon in ((9, "cabin"), (12, "ledger")):
        left,_,right,_ = rows[index]
        panel_badge(menu, icon, left, right, 30, scale)
    for index in (4, 6):
        x, y, right, bottom = rows[index]
        for start, end in ((11, x-5), (right+5, 108)):
            for offset, shade in enumerate(("#865f3b", "#ffeabd")):
                draw.rectangle(scaled_bounds((start,y+9+offset,end,y+9+offset),scale), fill=shade)
    left,top,right,bottom = rows[12]
    paper_width = (right-left+1)*scale
    papers = (
        gradient((paper_width, 15*scale), "#f6ead0", "#f4e6c7", "#e8d5ad"),
        gradient((paper_width, 15*scale), "#fff7e1", "#f5e9ce", "#eee1c2"),
    )
    for row in range(7):
        y = top+1+15*row
        menu.paste(papers[row % 2], (left*scale, y*scale))
        draw.rectangle(scaled_bounds((left+1, y+14, right-1, y+14), scale), fill="#b6a07a")
    horizon = top + 108
    if h == 252:
        # The tall layout has an unused panel below the seven native price rows.
        coast_print(menu, (left, horizon, right, bottom), "headland-light.webp", (.5, .18), scale)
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
    if terrain:
        field = ImageOps.colorize(texture.convert("L"), "#224b33", "#9dbb79", "#60854b", midpoint=128)
        shade = "#173a2b"
    else:
        field = ImageOps.colorize(texture.convert("L"), "#a98354", "#f1d6a5", "#d6b27b", midpoint=140)
        shade = "#997044"
    # Both layouts sample the top-left crop. Place the light near their shared center.
    light = Image.radial_gradient("L").resize((width*2, height*2), Image.Resampling.BICUBIC).crop(
        (width*2//3, height*5//8, width*5//3, height*13//8))
    return Image.composite(Image.blend(field, Image.new("RGB", field.size, shade), .55), field, light)


CONSTRUCTION_CONTROLS = {"BMBUTPRE", "STKN", "STKNPR"}


def construction_button(size: tuple[int, int], name: str, scale: int = 1) -> Image.Image:
    width, height = size
    pressed = name.endswith(("PR", "PRE", "PRES"))
    symbols = {"UP": "up", "BMUPPRES": "up", "DOWN": "down", "BMDOWNPR": "down",
               "BMDR": "rotate", "BMDREHBU": "rotate", "BMDRBUPR": "rotate", "CLOSE": "close"}
    if name in symbols:
        return navigation_icon(symbols[name], size, pressed, scale)

    image = Image.new("RGB", (width * scale, height * scale))
    # The caption's capitals fill rows 3 to 11 of a 17-row key. BMBUTPRE has two spare rows below it.
    build_menu = name in {"BUILD", "BUTT", "BMBUTPRE"}
    bevel(image, (0, 0, width - 1, 16 if build_menu else height - 1), pressed, scale,
          primary=name == "BUILD", lip=2 if build_menu else 0)
    return image
