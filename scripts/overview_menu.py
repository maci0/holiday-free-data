"""Map overview layout shared by the native table and matching control art."""
from PIL import Image, ImageDraw

from control_art import control

LAYERS = ("ownership", "terrain", "roads", "lodging", "utilities")
LAYER_COLORS = ("#485b8a", "#4c7762", "#68635a", "#93674a", "#65778f")


def layer_row(left: int, top: int) -> list[tuple[int,int,int,int]]:
    return [(left+36*i,top,left+36*i+31,top+31) for i in range(len(LAYERS))]


def overview_bounds(width: int, map_height: int) -> list[tuple[int,int,int,int]]:
    map_width = width-16
    menu_top = 16+map_height
    menu_height = 57
    layers = layer_row((width-275)//2, 19)
    left,top = layers[0][:2]
    last = layers[-1][2]
    return [
        (0,0,width-1,menu_top+menu_height-1),
        (0,0,map_width-1,15),
        (0,0,15,15),
        (map_width-16,0,map_width-1,15),
        (map_width,0,width-1,15),
        (map_width,16,width-1,menu_top-1),
        (0,0,15,15),
        (0,16,15,map_height-17),
        (0,map_height-16,15,map_height-1),
        (0,16,map_width-1,menu_top-1),
        (0,menu_top,width-1,menu_top+menu_height-1),
        (0,0,map_width-1,15),
        (0,0,15,15),
        (16,0,map_width-17,15),
        (map_width-16,0,map_width-1,15),
        (left,top,last,top+31),
        *layers,
        (last+5,top,last+99,top+31),
    ]


def overview_table() -> list[str]:
    layouts = [
        "Pressed layer atlas",
        *layer_row(0,0),
        (180,0,274,31),
        "Map and window regions",
        *overview_bounds(424,275),
        *overview_bounds(296,189),
    ]
    return [row if isinstance(row,str) else "".join(f"{value:5d}" for value in row) for row in layouts]


def map_menu_bitmap(size: tuple[int,int], pressed_atlas: bool) -> Image.Image:
    image = control(size,"UEMENU")
    left = 0 if pressed_atlas else (size[0]-275)//2
    top = 0 if pressed_atlas else 19
    for i, (x,y,_,_) in enumerate(layer_row(left,top)):
        button = control((32,32),"BUTTPR" if pressed_atlas else "BUTTON")
        draw = ImageDraw.Draw(button)
        color = LAYER_COLORS[i]
        draw.polygon([(6,16),(15,9),(26,16),(15,23)],fill=color,outline="#f2dfad")
        draw.line((9,16,22,16),fill="#ece1c4")
        image.paste(button,(x,y))
    image.paste(control((95,32),"BUTTPR" if pressed_atlas else "BUTTON"),(left+180,top))
    return image
