"""Author the actor sheets and expand the motion controls used by the game."""
from collections import Counter
import json
from pathlib import Path
from typing import TypedDict

from PIL import Image, ImageDraw

SHEETS = {3:"GRANIM2",5:"AUTO",11:"GROUNDAN"}
EXTENTS = {3:(632,610),5:(632,612),11:(560,354)}
PRICE_BACKGROUND = (28, 112)
COLORS = ("#d0a059","#608aa1","#b1554a","#73a075","#9e76a1","#ddd2ad")


class Layout(TypedDict):
    banks: list[tuple[int,int]]
    roads: list[list[tuple[int,int,int,tuple[int,int],tuple[int,int]]]]
    rail: list[list[tuple[int,int,tuple[int,int],tuple[int,int]]]]
    compact: list[list[tuple[int,int,tuple[int,int],tuple[int,int]]]]
    route_states: list[list[int]]


LAYOUT: Layout = json.loads((Path(__file__).resolve().parents[1]/"data"/"animation-layout.json").read_text())


def metrics() -> list[tuple[int,...]]:
    offsets: Counter[int] = Counter()
    rows = []
    for count,original_bank in LAYOUT["banks"]:
        bank = 3 if original_bank == 7 else original_bank
        side = 32 if bank == 11 else 20
        cols = EXTENTS[bank][0]//(side*2)
        for _ in range(count):
            i = offsets[bank]
            x,y = i%cols*side*2,i//cols*side
            rows.append((side,side,x,y,x+side,y,0,0,0,0,bank))
            offsets[bank] += 1
    # Actor kind 1 draws bitmap text instead of a sprite and uses frame zero to restore the background.
    height, width = PRICE_BACKGROUND
    bank = rows[0][-1]
    y = EXTENTS[bank][1] - height
    assert all(row[3] + row[0] <= y for row in rows if row[-1] == bank)
    rows[0] = (height, width, 0, y, width, y, 0, 0, 0, 0, bank)
    assert len(rows) == 683 and all(y+h <= EXTENTS[bank][1] for h,_,_,y,*_,bank in rows)
    return rows


def draw_actor(frame: int, side: int) -> tuple[Image.Image, Image.Image]:
    color = Image.new("RGB",(side,side))
    silhouette = Image.new("1",color.size)
    pixels = ImageDraw.Draw(color)
    outline = ImageDraw.Draw(silhouette)
    tint = COLORS[(frame//8)%len(COLORS)]
    if 36 <= frame < 60 or 96 <= frame < 107:
        # Fins break the surface before the larger sea animals rise.
        width = min(side-2, 13+frame%7)
        left = (side-width)//2
        center = side//2
        body = (left,center-2,left+width,center+4)
        fin = [(center-4,center-1),(center+1,center-7),(center+3,center+1)]
        outline.ellipse(body,fill=1)
        pixels.ellipse(body,fill="#3c6579")
        outline.polygon(fin,fill=1)
        pixels.polygon(fin,fill="#638c9d")
    elif 72 <= frame < 96 or 219 <= frame < 232 or 332 <= frame < 342:
        center = side//2
        radius = 3+frame%8
        burst = [(center,center-radius),(center+radius//3,center-radius//3),
                 (center+radius,center),(center+radius//3,center+radius//3),
                 (center,center+radius),(center-radius//3,center+radius//3),
                 (center-radius,center),(center-radius//3,center-radius//3)]
        outline.polygon(burst,fill=1)
        pixels.polygon(burst,fill="#dc7348")
        pixels.ellipse((center-2,center-2,center+2,center+2),fill="#f6d27b")
    elif 155 <= frame < 203 or 60 <= frame < 72:
        # Road vehicles and the maintenance tractor share the same pixel scale.
        body = [(2,12),(5,7),(13,6),(18,10),(18,14),(12,17),(4,16)]
        window = [(5,9),(8,7),(13,7),(15,9),(11,11)]
        if frame%4 in (2,3):
            body = [(side-1-x,y) for x,y in body]
            window = [(side-1-x,y) for x,y in window]
        outline.polygon(body,fill=1)
        pixels.polygon(body,fill=tint)
        pixels.polygon(window,fill="#b9dce1")
        for x in (5,14):
            outline.ellipse((x-2,13,x+1,16),fill=1)
            pixels.ellipse((x-2,13,x+1,16),fill="#292d31",outline="#798792")
    elif 107 <= frame < 155:
        plane = [(2,10),(6,7),(10,8),(14,2),(16,3),(14,9),(18,11),
                 (14,13),(11,17),(9,16),(9,13),(4,13)]
        if frame%4 in (2,3):
            plane = [(side-1-x,y) for x,y in plane]
        outline.polygon(plane,fill=1)
        pixels.polygon(plane,fill="#dbe4df",outline="#547483")
    elif 291 <= frame < 332 or 408 <= frame < 432:
        hull = [(2,11),(5,15),(14,16),(18,12),(14,11),(8,11)]
        if frame%4 in (2,3):
            hull = [(side-1-x,y) for x,y in hull]
        outline.polygon(hull,fill=1)
        pixels.polygon(hull,fill=tint)
        if 408 <= frame < 440:
            outline.line((2,7,17,7),fill=1,width=2)
            pixels.line((2,7,17,7),fill="#c4cbd2",width=2)
            outline.rectangle((8,8,11,12),fill=1)
            pixels.rectangle((8,8,11,12),fill="#3f596a")
        else:
            sail = [(8,11),(8,2),(15,10)]
            outline.polygon(sail,fill=1)
            pixels.polygon(sail,fill="#f6ebc9")
    else:
        # Small guests, workers, and activity markers keep a sharp cutout.
        x,y = side//2,side//2
        stride = frame%3-1
        head = (x-2,y-6,x+2,y-2)
        outline.ellipse(head,fill=1)
        pixels.ellipse(head,fill="#e9bb8d")
        for draw,tone in ((outline,1),(pixels,tint)):
            draw.line((x,y-2,x+stride,y+3),fill=tone,width=4)
            draw.line((x-2,y,x+stride-1,y+3),fill=tone,width=2)
        for draw,tone in ((outline,1),(pixels,"#3f4a56")):
            draw.line((x+stride,y+2,x-2-stride,y+6),fill=tone,width=2)
            draw.line((x+stride,y+2,x+2+stride,y+6),fill=tone,width=2)
    mask = Image.new("RGB",color.size,"white")
    mask.paste("black",mask=silhouette)
    return color,mask


def actor_sheet(name: str) -> Image.Image:
    bank = next(index for index,filename in SHEETS.items() if filename==name)
    sheet = Image.new("RGB",EXTENTS[bank])
    for frame,(h,_,x,y,mx,my,_,_,_,_,row_bank) in enumerate(metrics()):
        if frame == 0 or bank != row_bank:
            continue
        color,mask = draw_actor(frame,h)
        sheet.paste(color,(x,y))
        sheet.paste(mask,(mx,my))
    return sheet


def fields(values: tuple[int,...] | list[int], width: int) -> str:
    return "".join(f"{value:{width}d}" for value in values)


def motion_rows(
    groups: list[tuple[int,int,int,tuple[int,int],tuple[int,int]]] |
    list[tuple[int,int,tuple[int,int],tuple[int,int]]],
) -> list[str]:
    rows = []
    for length,*control,first,last in groups:
        # The endpoints anchor adjacent tile steps. Interior frames use
        # smooth easing inside each direction and action interval.
        for i in range(length):
            t = i/max(1,length-1)
            weight = t*t*(3-2*t)
            x,y = (round(a+(b-a)*weight) for a,b in zip(first,last,strict=True))
            rows.append(fields((x,y,*control),5))
    return rows


def animation_tables() -> dict[str,list[str]]:
    return {
        "ANIMDAT1": [fields(row,5) for row in metrics()],
        "ANIMDAT2": [line for group in LAYOUT["roads"] for line in motion_rows(group)],
        "ANIMDAT3": [line for group in LAYOUT["rail"] for line in motion_rows(group)],
        "ANIMDAT4": [line for group in LAYOUT["compact"] for line in motion_rows(group)],
        "NEINTRAG": [fields(row,3) for row in LAYOUT["route_states"]],
    }
