"""Animate construction equipment, signs, fountains and runway lights."""

import math

from PIL import Image, ImageDraw

from utility_animation import SCALE

SEQUENCES = (
    range(339,359), range(359,364), range(364,372), range(372,380),
    range(432,438), range(438,447), range(447,454), range(454,461),
    range(461,467), range(467,478),
    *(range(start, start+4) for start in range(478,502,4)),
    range(502,504),
)
SIZES = (
    (32,32), (8,24), (36,24), (12,10),
    (12,8), (22,15), (16,13), (10,12), (48,53), (37,20),
    (36,20), (36,20), (30,20), (30,20), (30,19), (30,19), (94,62),
)
FRAME_SIZES = {frame: size for sequence, size in zip(SEQUENCES, SIZES, strict=True)
               for frame in sequence}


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


def crane(sprite: Sprite, phase: int) -> None:
    jib = 2 + 1.38*phase
    drop = 2.5 + 3.2*math.sin(math.pi*phase/19)
    sprite.polygon(((2,27),(16,20),(30,26),(15,31)), "#77664e")
    sprite.polygon(((3,26),(16,20),(29,26),(15,30)), "#aa8a66")
    sprite.line(((14,26),(16,5),(19,25)), "#77624b", 1.7)
    for row in range(8,25,3):
        sprite.line(((15,row),(18,row+2)), "#c29c57", .8)
    sprite.line(((1,10),(16,4),(31,10)), "#68583e", 2.)
    sprite.line(((3,10),(30,10)), "#edc873", 1.5)
    for x in range(5,30,5):
        sprite.line(((x,9),(x+2,7)), "#c69950", .8)
    sprite.line(((jib,10),(jib,13+drop)), "#6e6551", .8)
    sprite.polygon(((jib-1.7,13+drop),(jib+1.7,13+drop),(jib+1.3,15+drop),(jib-1.1,15+drop)), "#554d42")


def sign(sprite: Sprite, sequence: int, phase: int) -> None:
    colors = ("#9f78cc","#f0a86b","#77c8b2","#e7838d","#8fb9e3","#daba74","#a08fce","#6bc2ca")
    glow = colors[phase]
    if sequence == 1:
        sprite.polygon(((.8,3),(6,1),(7.4,19),(2,22)), "#243d48")
        sprite.line(((1.2,4),(5.6,2),(6.6,18),(2.6,20)), "#a4b7a7", .65)
        center = 6.5 + phase*2.6
        sprite.polygon(((2,center),(5,center-2),(6,center+.5),(3,center+1)), glow)
        sprite.line(((2.4,center+2),(5.7,center+1)), "#b6d8d2", .65)
    elif sequence == 2:
        sprite.polygon(((2,11),(17,4),(33,9),(33,17),(16,23),(2,16)), "#304753")
        sprite.polygon(((2,11),(17,4),(33,9),(16,15)), "#5b6e7d")
        sprite.line(((3,13),(16,18),(32,12)), "#bb9a65", 1.1)
        for lamp in range(8):
            x = 4 + lamp*3.8
            y = 14+lamp*.58 if lamp<4 else 16.3-(lamp-4)*.74
            sprite.oval((x-.8,y-.65,x+.8,y+.65), glow if lamp==phase else "#607c82")
    else:
        angle = phase*math.pi/4
        x, y = 6+3.8*math.cos(angle), 5+2.8*math.sin(angle)
        sprite.polygon(((2,5),(5,2),(9,2),(11,5),(6,9)), "#53788b")
        sprite.polygon(((2,5),(5,2),(9,2),(7,5)), "#abe1df")
        sprite.line(((x-1.6,y),(x+1.6,y)), glow, .65)
        sprite.line(((x,y-1.6),(x,y+1.6)), "#f8e0a5", .65)


def fountain(sprite: Sprite, width: int, height: int, phase: int, length: int) -> None:
    center = width / 2
    base = height - 3
    sprite.oval((.5,base-2.5,width-.5,height-.5), "#66817d")
    sprite.oval((1.2,base-2.8,width-1.2,base+1), "#b4c7ac")
    sprite.oval((2,base-2,width-2,base+.5), "#73b8b2")
    t = phase / length
    for side in (-1,1):
        spray = [(center+side*progress*center*.82,
                  base-1-math.sin(math.pi*progress)*(height-4)*(.63+.3*t))
                 for progress in (0.,.18,.39,.55+.31*t)]
        sprite.line(tuple(spray), "#d9e9d5", .65)
    spray_x = 2 + (width-4)*t
    sprite.oval((spray_x-.7,base-.5,spray_x+.7,base+.5), "#edf3d8")


def attraction(sprite: Sprite, sequence: int, phase: int) -> None:
    width,height=SIZES[sequence]
    length=len(SEQUENCES[sequence])
    if sequence <= 6:
        fountain(sprite,width,height,phase,length)
    elif sequence == 7:
        x=.6+phase*1.16
        sprite.polygon(((4.4,5),(x,2),(x,7)), "#dca95f")
        sprite.oval((3.2,2.5,6.8,6.4), "#ffdba1")
        sprite.line(((4.5,6),(4.5,10)), "#91a5a0", 1.3)
    else:
        tall = sequence == 8
        base = height - 2
        curve = ((5,8),(width*.6,7),(width*.77,base*.55),(width*.4,base*.66),(width*.53,base-5)) if tall else (
            (4,6),(width*.34,4),(width*.63,6),(width*.83,base-6),(width*.64,base-4))
        sprite.oval((1,base-10,width-1,base+1), "#337c87")
        sprite.oval((2,base-9,width-2,base), "#6abbb9")
        if tall:
            for x in (13,25,34):
                sprite.line(((x,base-5),(x,18)), "#657e72", 1.8)
        sprite.line(curve, "#8d6755", 5.6)
        sprite.line(curve, "#d8a579", 4.6)
        sprite.line(curve, "#e9cfad", 2.2)
        progress = phase / length * (len(curve)-1)
        i=int(progress)
        u,v=curve[i]
        x=u+(curve[i+1][0]-u)*(progress-i)
        y=v+(curve[i+1][1]-v)*(progress-i)
        sprite.oval((x-1.7,y-1.4,x+1.7,y+1.4), "#5898ab")
        sprite.oval((x-.6,y-.8,x+.6,y+.5), "#f4dfb8")


def runway(sprite: Sprite, sequence: int, phase: int) -> None:
    width,height=SIZES[sequence]
    rising=sequence%2==0
    points=tuple((3+i*(width-6)/5, (height-4-i*(height-8)/5) if rising else (4+i*(height-8)/5))
                 for i in range(6))
    sprite.line(points, "#41555c", 2.)
    for lamp,(x,y) in enumerate(points):
        bright = lamp in (phase,phase+1)
        sprite.oval((x-1.35,y-1,x+1.35,y+1), "#f9d493" if bright else "#b09159")
        if bright:
            sprite.oval((x-.65,y-.55,x+.65,y+.55), "#fff9db")


def disco(sprite: Sprite, phase: int) -> None:
    sprite.polygon(((2,43),(44,25),(91,41),(48,61)), "#394c59")
    sprite.polygon(((7,20),(45,4),(87,20),(48,38)), "#637b88")
    sprite.polygon(((7,20),(48,38),(48,56),(7,41)), "#314557")
    sprite.polygon(((48,38),(87,20),(87,40),(48,56)), "#233c4d")
    sprite.line(((8,20),(48,38),(86,20)), "#cfb585", 1.1)
    for i in range(10):
        x,y = 11 + 7.8*i, 23+3.25*(i if i<5 else 9-i)
        color = "#7ce0c0" if (i+phase)%2 else "#df93ca"
        sprite.oval((x-1.2,y-1.2,x+1.2,y+1.2), color)
    for x,y in ((13,44),(29,50),(54,53),(68,47),(80,42)):
        sprite.line(((x-2.5,y),(x+2.5,y-.8)), "#df93ca" if phase else "#b397dd", 1.1)


def venue_frame(sequence: int, phase: int) -> Image.Image:
    sprite = Sprite(*SIZES[sequence])
    if sequence == 0:
        crane(sprite,phase)
    elif sequence <= 3:
        sign(sprite,sequence,phase)
    elif sequence <= 9:
        attraction(sprite,sequence,phase)
    elif sequence <= 15:
        runway(sprite,sequence,phase)
    else:
        disco(sprite,phase)
    return sprite.image
