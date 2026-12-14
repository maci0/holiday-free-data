"""Terrain selection outlines and shared drawing tools for map sprites."""

from PIL import ImageDraw, Image

from terrain_art import SLOPE_CORNERS
from utility_animation import SCALE

WIREFRAMES = (range(76,95), range(380,399))
FRAME_SIZES = {frame: (62, SLOPE_CORNERS[phase][2]) for group in WIREFRAMES
               for phase, frame in enumerate(group)}


class Sprite:
    def __init__(self, width: int, height: int) -> None:
        self.image = Image.new("RGBA", (width * SCALE, height * SCALE))
        self.draw = ImageDraw.Draw(self.image)

    def line(self, points: tuple[tuple[float, float], ...], color: str, width: float = 1.) -> None:
        self.draw.line([(round(x*SCALE), round(y*SCALE)) for x,y in points],
                       fill=color, width=round(width*SCALE), joint="curve")

    def polygon(self, points: tuple[tuple[float, float], ...], color: str) -> None:
        self.draw.polygon([(round(x*SCALE), round(y*SCALE)) for x,y in points], fill=color)

    def oval(self, box: tuple[float, float, float, float], color: str) -> None:
        self.draw.ellipse(tuple(round(value*SCALE) for value in box), fill=color)


def wireframe(group: int, phase: int) -> Sprite:
    left, right, height = SLOPE_CORNERS[phase]
    sprite = Sprite(62, height)
    highlight = "#b2f1cf" if group == 0 else "#ffd29c"
    shade = "#416f68" if group == 0 else "#92653c"
    outline = ((.8,left-.5),(31,.8),(61,right-.5),(31,height-1.1),(.8,left-.5))
    sprite.line(outline, shade, 2.1)
    sprite.line(outline, highlight, 1.05)
    center = (31,(left+right)/2)
    for x,y in (outline[1], outline[3]):
        sprite.line(((x,y), center), shade, .85)
    for x,y in outline[:-1]:
        sprite.oval((x-1.,y-1.,x+1.,y+1.), highlight)
    return sprite
