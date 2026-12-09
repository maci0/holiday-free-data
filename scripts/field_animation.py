"""Terrain tool, bicycle, pond and incident sprites drawn at eight times native size."""

import math

from PIL import Image

from venue_animation import Sprite

ARROWS = (range(8, 16), range(16, 24))
BEACON = range(68, 76)
BICYCLES = (range(203, 211), range(211, 219))
BURST = range(219, 227)
SLICKS = (range(399, 402), range(402, 405), range(405, 408))
POND = (range(34, 35), range(95, 107))
FIELD_SEQUENCES = (*ARROWS, BEACON, *BICYCLES, BURST, *SLICKS)
EMPTY_MASKS = dict(enumerate(((11, 15), (19, 13), (21, 11), (19, 13),
                             (11, 15), (19, 13), (21, 11)), 1))
FIELD_SIZES = {
    **{frame: (14, 29) for group in ARROWS for frame in group},
    **dict.fromkeys(BEACON, (20, 25)),
    **dict(zip(range(203, 219), ((8, 11), (5, 12), (8, 11), (16, 11),
                               (9, 11), (5, 12), (9, 11), (16, 11)) * 2, strict=True)),
    **dict.fromkeys(BURST, (32, 32)),
    **{frame: size for group, size in zip(SLICKS, ((39, 22), (41, 19), (38, 20)), strict=True)
       for frame in group},
}
POND_SIZES = {**{frame: (62, 32) for group in POND for frame in group}, 47: (62, 0)}


def field_frame(frame: int) -> Image.Image:
    width, height = (FIELD_SIZES | POND_SIZES)[frame]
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
    elif 203 <= frame < 219:
        kind, direction = divmod(frame - 203, 8)
        cx = width/2
        spread = max(.9, (width-4)/2)
        tilt = (-1, 1, 1, 0, -1, -1, 1, 0)[direction]
        wheels = ((cx-spread, height-2.5-tilt), (cx+spread, height-2.5+tilt))
        for x, y in wheels:
            sprite.oval((x-1.7, y-1.7, x+1.7, y+1.7), "#28353b")
            sprite.oval((x-.7, y-.7, x+.7, y+.7), "#bdb59a")
        forward = 1 if direction < 4 else -1
        seat = (cx-forward*.8, height-5.8)
        sprite.line((wheels[0], seat, wheels[1]), "#e9b15e" if kind else "#67baaf", 1.25)
        sprite.line((seat, (cx+forward*.6, 3.5)), "#b15752" if kind else "#526e9c", 2.4)
        sprite.oval((cx-.9+forward*.7, .6, cx+1.3+forward*.7, 3.4), "#eec8a0")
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
    elif frame == 34:
        sprite.line(((9, 20), (24, 13), (51, 17)), "#d3ccb0", 1)
        sprite.line(((24, 13), (24, 10), (51, 14), (51, 17)), "#788f83", 1.25)
        sprite.line(((24, 10), (51, 14)), "#e6e1c8", 1)
    else:
        phase = frame - 95
        for fish in range(3):
            angle = (phase/12 + fish/3)*math.tau
            x, y = 31+19*math.cos(angle), 16+8*math.sin(angle)
            tail = 3 if math.sin(angle) >= 0 else -3
            sprite.line(((x-6, y+2), (x-2, y+3), (x+5, y+2)), "#73bcba", 1.25)
            sprite.polygon(((x-tail, y), (x, y-1.9), (x+tail, y-.2), (x, y+1.3)),
                           ("#315660", "#67546c", "#406c5d")[fish])
            sprite.line(((x-tail, y-.4), (x, y-1.7)), "#aacbc0", .85)
    return sprite.image
