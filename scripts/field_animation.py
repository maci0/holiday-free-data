"""Terrain tool and incident sprites drawn at eight times native size."""

import math

from PIL import Image

from resort_animation import Sprite

ARROWS = (range(8, 16), range(16, 24))
BEACON = range(68, 76)
BICYCLES = (range(187, 195), range(195, 203))
BURST = range(219, 227)
SLICKS = (range(399, 402), range(402, 405), range(405, 408))
FIELD_SEQUENCES = (*ARROWS, BEACON, *BICYCLES, BURST, *SLICKS)
EMPTY_MASKS = dict(enumerate(((11, 15), (19, 13), (21, 11), (19, 13),
                             (11, 15), (19, 13), (21, 11)), 1))
FIELD_SIZES = {
    **{frame: (14, 29) for group in ARROWS for frame in group},
    **dict.fromkeys(BEACON, (20, 25)),
    **dict.fromkeys(range(60, 68), (32, 16)),
    **dict.fromkeys(range(331, 339), (32, 32)),
    **dict.fromkeys(BURST, (32, 32)),
    **{frame: size for group, size in zip(SLICKS, ((39, 22), (41, 19), (38, 20)), strict=True)
       for frame in group},
}

# Native width and height in direction order, starting at northwest.
PLANES = (
    ((39,21),(38,27),(39,21),(43,16),(33,24),(38,26),(33,24),(43,16)),
    ((23,15),(29,21),(23,15),(26,20),(24,15),(29,21),(24,15),(26,20)),
    ((34,17),(33,25),(34,17),(38,15),(31,21),(33,25),(31,21),(38,15)),
)
CAR = ((19,13),(11,15),(19,13),(21,13),(19,14),(11,15),(19,13),(21,11))
COACH = ((29,17),(16,19),(29,18),(29,14),(29,17),(16,19),(29,17),(29,14))
CYCLE = ((8,11),(5,12),(8,11),(16,11),(9,11),(5,12),(9,11),(16,11))
SURFER = ((21,20),(15,22),(14,20),(20,19),(17,18),(15,19),(17,19),(22,18))
HELICOPTER = ((30,19),(29,25),(30,19),(32,18),(30,20),(29,22),(29,20),(32,18))
VESSELS = (
    ((41,24),(21,36),(37,24),(39,20),(38,23),(19,33),(39,23),(42,21)),
    ((55,37),(22,47),(53,36),(60,26),(52,33),(22,44),(53,32),(62,27)),
    ((68,45),(40,60),(66,43),(88,35),(73,47),(39,61),(75,49),(85,35)),
)
for start, groups in (
    (107, PLANES * 2),
    (155, (CAR, CAR, COACH, COACH, CYCLE, CYCLE, CYCLE, CYCLE)),
    (291, (SURFER, SURFER, *VESSELS)),
    (408, (HELICOPTER,) * 3),
):
    for index, group in enumerate(groups):
        FIELD_SIZES.update({start + index*8 + direction: size for direction, size in enumerate(group)})


def field_frame(frame: int) -> Image.Image:
    width, height = FIELD_SIZES[frame]
    sprite = Sprite(width, height)
    if 8 <= frame < 24:
        up = frame >= 16
        top = 2 + (7 - frame % 8 if up else frame % 8)
        points = ((7, 0), (13, 8), (10, 8), (10, 19), (4, 19), (4, 8), (1, 8))
        arrow = tuple((x, top + (y if up else 19 - y)) for x, y in points)
        sprite.polygon(arrow, "#183530")
        sprite.line((*arrow, arrow[0]), "#16302e", 1.8)
        sprite.polygon(tuple((7 + (x-7)*.81, top+9.5+(y-top-9.5)*.85) for x, y in arrow),
                       "#65eac7" if up else "#ffbd71")
    elif frame in BEACON:
        y = 4 + (frame - 68)*2.0
        sprite.oval((4, y, 16, y+7), "#4b394d")
        sprite.oval((4.8, y, 15.2, y+5.5), "#ac5870")
        sprite.polygon(((7, y+2), (10, y-.9), (13, y+2), (10, y+5)), "#ffd779")
        sprite.oval((9, y+1, 11, y+3), "#fff0c8")
    elif frame in BURST:
        phase = frame - 219
        radius = 4 + phase * 1.45
        for i in range(8):
            angle = (i+.17*phase)*math.tau/8
            x = 16 + radius*math.cos(angle)
            y = 16 + radius*.8*math.sin(angle)
            size = 2.6 - phase*.22
            sprite.oval((x-size, y-size, x+size, y+size), "#e5af69" if phase < 4 else "#b29b85")
        if phase < 4:
            size = 5 - phase*.6
            sprite.oval((16-size, 16-size, 16+size, 16+size), "#ffe6aa")
    elif 399 <= frame < 408:
        shape, stage = divmod(frame - 399, 3)
        cx, cy = width/2, height/2
        radius = .77 + stage*.1
        outline = tuple((cx + (cx-1)*radius*math.cos(a)*(.9+.085*math.sin(3*a+shape)),
                         cy + (cy-1)*radius*math.sin(a)*(.89+.1*math.cos(4*a+shape)))
                        for a in (i*math.tau/36 for i in range(36)))
        sprite.polygon(outline, "#384052")
        for band, color in enumerate(("#7381a3", "#a983a4", "#6fa29e")):
            points = tuple((cx + i*radius, cy + (band-1)*1.8 + 1.35*math.sin(i*.25+shape+stage*.8))
                           for i in range(-13+band, 14-band))
            sprite.line(points, color, 1.0)
    return sprite.image
