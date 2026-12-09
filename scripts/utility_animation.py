"""Paint the power, water-treatment and wildlife animation sequences."""

import math

from PIL import Image, ImageDraw, ImageOps

SCALE = 8
SEQUENCES = (range(227, 239), range(239, 259), range(259, 267),
             range(267, 275), range(275, 283), range(283, 291))
SIZES = (
    ((39, 26),) * 7 + ((40, 28),) * 5,
    ((64, 36),) * 20,
    ((32, 12),) * 8,
    ((24, 20),) * 8,
    ((20, 24),) * 8,
    ((12, 14),) * 8,
)
FRAME_SIZES = {frame: size for sequence, dimensions in zip(SEQUENCES, SIZES, strict=True)
               for frame, size in zip(sequence, dimensions, strict=True)}
COLUMNS = 10
CELL = (64, 36)
GALLERY_SIZE = (CELL[0] * COLUMNS,
                CELL[1] * sum(math.ceil(len(sequence) / COLUMNS) for sequence in SEQUENCES))


def gallery_position(sequence: int, phase: int) -> tuple[int, int]:
    row = sum(math.ceil(len(group) / COLUMNS) for group in SEQUENCES[:sequence]) + phase // COLUMNS
    return phase % COLUMNS * CELL[0], row * CELL[1]


def utility_frame(sequence: int, phase: int) -> Image.Image:
    frame = SEQUENCES[sequence][phase]
    width, height = FRAME_SIZES[frame]
    image = Image.new("RGBA", (width * SCALE, height * SCALE))
    draw = ImageDraw.Draw(image)

    def at(x: float, y: float) -> tuple[int, int]:
        return round(x * SCALE), round(y * SCALE)

    def ellipse(bounds: tuple[float, float, float, float], color: str) -> None:
        x1, y1, x2, y2 = bounds
        draw.ellipse((at(x1,y1), at(x2,y2)), fill=color)

    def line(points: tuple[tuple[float,float], ...], color: str, width: float = 1.) -> None:
        draw.line([at(x,y) for x,y in points], fill=color, width=round(width*SCALE), joint="curve")

    def shape(points: tuple[tuple[float,float], ...], color: str) -> None:
        draw.polygon([at(x,y) for x,y in points], fill=color)

    angle = math.tau * phase / len(SEQUENCES[sequence])
    step = math.sin(angle) + .25 * math.cos(angle)
    sway = math.cos(angle)
    if sequence == 0:
        # Ceramic insulators and a travelling arc between the two busbars.
        shape(((3,20),(22,13),(35,20),(16,25)), "#6f8177")
        shape(((7,17),(22,11),(31,15),(16,21)), "#9aa598")
        for x, y in ((10,17),(18,14),(28,18)):
            line(((x,y),(x,y-10)), "#465659", 2.1)
            for offset in (3,5,7):
                ellipse((x-1.7,y-offset-1,x+1.7,y-offset+.8), "#d7bd9c")
        line(((9,7),(18,4),(28,8)), "#556f75", 1.2)
        pos = 9 + phase * 1.74
        line(((pos-3,9),(pos-1,3+2*step),(pos+1,6),(pos+4,2)), "#7cb4cf", 1.5)
        line(((pos-2,8),(pos-1,4+2*step),(pos+1,6),(pos+3,3)), "#e5f5ea", .6)
    elif sequence == 1:
        # A rotating bridge sweeps the two settling basins, with foam trailing the arm.
        shape(((1,20),(34,7),(62,19),(32,34)), "#75887b")
        for x,y,turn in ((22,17,angle),(43,23,angle+.72)):
            ellipse((x-14,y-4,x+14,y+8), "#55686b")
            ellipse((x-14,y-8,x+14,y+5), "#cad2bf")
            ellipse((x-12,y-6,x+12,y+4), "#588f8e")
            ellipse((x-9,y-5,x+9,y+3), "#689a91")
            dx, dy = 11*math.cos(turn), 4*math.sin(turn)
            line(((x-dx,y-dy),(x+dx,y+dy)), "#dbd2a9", 1.4)
            ellipse((x-2,y-1.5,x+2,y+1.5), "#385960")
            for n in range(4):
                wake = turn+.4+n*.38
                fx,fy=x+9*math.cos(wake),y+3.3*math.sin(wake)
                ellipse((fx-.6,fy-.3,fx+.6,fy+.3), "#d0d8ae")
    elif sequence == 2:
        ellipse((5,1,24,9), "#697882")
        ellipse((5,.8,22,6.5), "#8d9fa2")
        for x,offset in ((9,step),(13,-step),(20,-step),(23,step)):
            line(((x,7),(x+offset*2.2,11)), "#55646c", 1.9)
        line(((5,4),(1,7)), "#646d72", .9)
        ellipse((20,1,28,9), "#a2adb0")
        ellipse((23,1,29,6), "#839094")
        line(((27,4),(29,8),(30+sway,9+2.1*step),(31,7+1.7*step)), "#68777e", 1.5)
        line(((27,6),(29,6.8)), "#e9dbb8", .65)
        ellipse((26,3.5,27,4.3), "#283a42")
    elif sequence == 3:
        shift = step*.95
        ellipse((4,7+shift,19,14+shift), "#c88e50")
        ellipse((5,7+shift,18,11+shift), "#dfaf64")
        for x,offset in ((8,step),(12,-step),(16,step),(19,-step)):
            line(((x,12),(x+offset*2,17.5)), "#a5693e", 1.4)
        line(((6,10),(2,9),(1.6+sway*.7,4+step*2.2)), "#bf874c", 1.2)
        ellipse((.7,3+step*2,2.8,5+step*2), "#765239")
        ellipse((15,5+shift,22,13+shift), "#8b563b")
        ellipse((17,6+shift,23,11+shift), "#d9a269")
        ellipse((21,8+shift,23.3,10+shift), "#6d4437")
    elif sequence == 4:
        for x,offset in ((4,step),(7,-step),(12,-step),(15,step)):
            line(((x,14),(x+offset*2.4,22.5)), "#b9874b", 1.15)
        ellipse((2,10,15,16), "#e2b86d")
        shape(((12,13),(11,5),(13+step*1.5,2),(16+step*1.5,4),(15,14)), "#dbad68")
        ellipse((13+step*1.5,1,19+step*1.5,5), "#e8c080")
        line(((13+step*1.5,2),(12+step,.6)), "#a07547", .9)
        for x,y in ((5,12),(8.5,14),(11,11),(14,9),(13,6),(16+step,3)):
            ellipse((x-.75,y-.6,x+.75,y+.6), "#946039")
        line(((3,13),(1,16+step)), "#a87a48", .8)
    else:
        step *= 1.8
        ellipse((.4,9,11.5,13), "#54939b")
        line(((.6+sway,10.8),(4+sway,10.4)), "#b1cec0", .6)
        ellipse((1.7,10,10.7,11.7), "#92bdb1")
        ellipse((1.6,7+step,7.6,11), "#5a8072")
        line(((6,10),(8,8),(8.4,4+step),(9,2+step)), "#557b6a", 2.)
        line(((7,9),(9,7),(9.5,4+step)), "#8db29a", .8)
        ellipse((8,1.8+step,11.3,4.5+step), "#6b9784")
        ellipse((10.2,2.6+step,10.9,3.3+step), "#273e3d")
    return ImageOps.mirror(image) if sequence >= 2 and phase >= 4 else image
