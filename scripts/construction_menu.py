"""Build menu choices and the geometry shared with its button and panel art."""
from PIL import Image, ImageDraw

from building_art import footprints
from control_art import control

MODE_CHOICES = (
    (0,1,2,13,15), (53,54), (3,4,5,19,20,25,61,71), (21,22,57,59,63),
    (6,7,9,58,64,65,109), (23,24,34,72,73,74,75),
    (12,76,77,78,79,80,87), (), (10,26,27), (40,42), (88,92,96), (28,32,33),
)
FOUR_FACINGS = {88,92,96}


def bounds(width: int, height: int) -> list[tuple[int,int,int,int]]:
    offset = width-424
    footer = height-25
    info = 253+offset
    rows = [
        (0,0,width-1,height-1), (0,0,15,15), (16,0,width-1,15), (20,1,width-5,15),
        (45,25,74,44), (47,27,72,40), (45,footer-2,74,footer+17), (47,footer,72,footer+13),
        (10,48,111,footer-6), (118,46,info-8,footer-20),
        (info-24,footer-36,info-9,footer-21), (118,footer-18,info-8,footer-5),
        (info,46,width-8,footer-5),
    ]
    for index in range(5):
        y = 48+index*15
        if index == 0:
            spans = ((info+3,info+42),(info+44,info+117),(info+120,width-10))
        elif index == 1:
            spans = ((info+3,info+51),(info+54,info+88),(info+91,width-10))
        elif index in (2,4):
            spans = ((info+3,width-10),)
        else:
            spans = ((info+3,info+94),(info+98,width-10))
        rows.extend((left,y,right,y+13) for left,right in spans)
    for y in (123,138):
        spans = ((info+3,info+92),(info+96,width-10)) if y==123 else (
            (info+3,info+50),(info+53,info+102),(info+106,width-10))
        rows.extend((left,y,right,y+13) for left,right in spans)
    rows.extend([
        (info,footer-2,info+76,footer+16),(info+1,footer,info+75,footer+15),
        (info+80,footer-2,width-10,footer+16),(info+81,footer,width-11,footer+15),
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


def build_menu_bitmap(size: tuple[int,int]) -> Image.Image:
    menu = control(size,"BAUWIN")
    draw = ImageDraw.Draw(menu)
    rows = bounds(*size)
    for index in (8,9,12):
        draw.rectangle(rows[index],fill="#a7afb2",outline="#46545f",width=1)
    for index in (1,5,7,10,29,31):
        x,y,right,bottom = rows[index]
        label = {1:"CLOSE",5:"UP",7:"DOWN",10:"BMDR",29:"BUTT",31:"BUTT"}[index]
        image = control((right-x+1,bottom-y+1),label)
        menu.paste(image,(x,y))
    return menu
