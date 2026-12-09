"""Build menu choices and the geometry shared with its button and panel art."""
from PIL import Image, ImageDraw

from airfield_art import AIRFIELD_TIERS
from building_art import SURF_RENTAL, footprints
from control_art import HIGHLIGHT, INK, PAPER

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
        (45,25,74,44), (47,27,72,40), (45,footer-2,74,footer+17), (47,footer,72,footer+13),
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
    rows = bounds(*size)
    menu = Image.new("RGB", size, "#243a45")
    draw = ImageDraw.Draw(menu)
    draw.rectangle(rows[0], outline="#718b96")
    draw.rectangle(rows[2], fill="#182b36")
    draw.line((16, 15, size[0]-2, 15), fill="#aa8c58")
    for index in (8, 9, 12):
        draw.rectangle(rows[index], fill="#192e39", outline="#607984")
        left, top, right, bottom = rows[index]
        draw.line((left + 1, top + 1, right - 1, top + 1), fill="#101f28")
        draw.line((left + 1, bottom - 1, right - 1, bottom - 1), fill="#344d59")
    for index in (1,5,7,10,29,31):
        x,y,right,bottom = rows[index]
        label = {1:"CLOSE",5:"UP",7:"DOWN",10:"BMDR",29:"BUTT",31:"BUTT"}[index]
        image = construction_button((right-x+1,bottom-y+1),label)
        menu.paste(image,(x,y))
    return menu



def construction_button(size: tuple[int, int], name: str) -> Image.Image:
    width, height = size
    pressed = name.endswith(("PR", "PRES"))
    image = Image.new("RGB", size, "#286768" if pressed else "#3c5663")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width-1, height-1), outline="#657e89")
    draw.line((1, 1, width-2, 1), fill=INK if pressed else HIGHLIGHT)
    draw.line((1, height-2, width-2, height-2), fill="#57908a" if pressed else INK)
    x, y = width // 2 + int(pressed), height // 2 + int(pressed)
    if name in {"UP", "DOWN", "BMUPPRES", "BMDOWNPR"}:
        step = -1 if name in {"UP", "BMUPPRES"} else 1
        draw.polygon(((x-5, y-step*2), (x+5, y-step*2), (x, y+step*3)), fill=PAPER)
    elif name in {"BMDR", "BMDREHBU", "BMDRBUPR"}:
        draw.arc((x-4, y-4, x+4, y+4), 30, 325, fill=PAPER)
        draw.polygon(((x+5, y-4), (x+5, y+1), (x, y)), fill=PAPER)
    elif name == "CLOSE":
        draw.line((x-3, y-3, x+3, y+3), fill=PAPER)
        draw.line((x-3, y+3, x+3, y-3), fill=PAPER)
    return image
