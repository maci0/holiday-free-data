"""Composite articulated action and water effects over the coastal film paintings."""

from functools import cache
from math import cos, exp, pi, sin, tau
from random import Random
from typing import TypeAlias

from PIL import Image, ImageChops, ImageDraw, ImageFilter

Point: TypeAlias = tuple[float, float]
Color: TypeAlias = tuple[int, int, int, int]
Contour: TypeAlias = tuple[Point, ...]
WIDTH, HEIGHT = 480, 360
LANCZOS = Image.Resampling.LANCZOS

WATER_FILMS = frozenset(("abchalle", "abende", "abfries", "absurfer", "haitauch", "oel", "piranhas", "surfwm", "tennis"))


class Stage:
    """Draw transparent layers in the coordinate system of the reference crops."""

    def __init__(self, image: Image.Image) -> None:
        self.image = image
        self.layer = Image.new("RGBA", image.size)
        self.draw = ImageDraw.Draw(self.layer)
        self.sx = image.width / WIDTH
        self.sy = image.height / HEIGHT

    def point(self, x: float, y: float) -> tuple[int, int]:
        return round(x*self.sx), round(y*self.sy)

    def polygon(self, points: Contour, fill: Color) -> None:
        self.draw.polygon([self.point(*p) for p in points], fill=fill)

    def line(self, points: Contour, fill: Color, width: float = 1.0) -> None:
        self.draw.line([self.point(*p) for p in points], fill=fill, width=max(1, round(width*self.sy)), joint="curve")

    def oval(self, x: float, y: float, rx: float, ry: float, fill: Color, outline: Color | None = None) -> None:
        box = (self.point(x-rx, y-ry), self.point(x+rx, y+ry))
        self.draw.ellipse(box, fill=fill, outline=outline, width=max(1, round(self.sy)))

    def flush(self) -> None:
        self.image.paste(self.layer, (0, 0), self.layer)
        self.layer.paste((0, 0, 0, 0), (0, 0, *self.layer.size))

    def actor(self, image: Image.Image, x: float, y: float, *, scale: float = 1.0, tilt: float = 0.0) -> None:
        size = max(1, round(image.width*scale)), max(1, round(image.height*scale))
        patch = image.resize(size, LANCZOS) if size != image.size else image
        if tilt:
            patch = patch.rotate(tilt, Image.Resampling.BICUBIC, expand=True)
        px, py = self.point(x, y)
        self.image.paste(patch, (px-patch.width//2, py-patch.height//2), patch)


PLANE: tuple[Contour, ...] = (
    ((126,155), (147,154), (163,175), (177,181), (219,177), (248,171), (285,172), (296,177),
     (313,177), (323,184), (309,194), (310,201), (267,202), (237,206), (141,204), (125,198),
     (124,190), (130,183), (126,166)),
    ((196,160), (217,156), (253,160), (284,165), (289,173), (260,170), (208,167)),
    ((198,210), (232,210), (242,200), (251,201), (248,213), (277,212), (270,201), (277,198),
     (290,212), (307,214), (313,220), (304,228), (212,231), (198,225)),
    ((315,158), (320,164), (320,204), (315,207)),
)
FERRY: tuple[Contour, ...] = (
    ((240,163), (259,158), (275,155), (277,145), (284,144), (287,131), (296,131),
     (295,113), (299,112), (301,134), (307,134), (307,153), (319,159), (333,165), (337,176),
     (338,205), (332,219), (315,224), (252,223), (240,216)),
)
FIN: tuple[Contour, ...] = (
    ((385,152), (396,137), (416,123), (433,117), (435,128), (432,139), (437,151)),
)
FISH: tuple[Contour, ...] = (
    ((234,151), (242,138), (264,124), (291,120), (311,105), (350,96), (374,98),
     (397,111), (408,121), (418,116), (448,102), (467,99), (465,123), (453,145), (435,165),
     (430,177), (410,185), (387,194), (359,201), (331,207), (302,205), (277,198), (259,190),
     (246,183), (234,182), (235,171), (242,166), (234,159)),
)
BALL: tuple[Contour, ...] = (
    ((285,116), (290,114), (296,115), (299,121), (296,127), (289,128), (284,124)),
)
RACKET: tuple[Contour, ...] = (
    ((182,262), (187,253), (193,230), (196,210), (202,191), (214,177), (228,170),
     (240,169), (250,174), (258,187), (258,204), (251,221), (243,234), (232,244),
     (216,247), (204,250), (190,262), (186,265)),
)
RETURN_ARM: tuple[Contour, ...] = (
    ((320,109), (327,104), (336,106), (344,113), (350,123), (350,127), (361,133),
     (369,128), (375,118), (385,117), (386,128), (373,138), (362,141), (353,135),
     (342,128), (332,128), (325,123), (319,117)),
)
WEST_BOARD: tuple[Contour, ...] = (
    ((226,295), (253,275), (280,256), (310,244), (343,234), (377,227), (412,214),
     (447,205), (469,200), (478,200), (479,208), (473,229), (457,251), (438,265),
     (413,275), (384,287), (348,298), (303,304), (264,306), (243,302)),
)
RACE_BOARD: tuple[Contour, ...] = (
    ((182,324), (199,319), (223,316), (250,317), (278,321), (317,331), (356,344),
     (406,359), (210,359), (191,345), (183,332)),
)


def restore(image: Image.Image, mask: Image.Image, dx: int, dy: int, *, blend: bool = False) -> Image.Image:
    """Repair a vacated silhouette from adjacent sky, court or water."""
    clone = ImageChops.offset(image, dx, dy)
    spread = max(3, (image.height//(49 if blend else 125)) | 1)
    feather = mask.filter(ImageFilter.MaxFilter(spread)).filter(ImageFilter.GaussianBlur(spread*.26))
    if blend:
        clone = reconstruct(image, clone, mask)
    return Image.composite(clone, image, feather)


def reconstruct(image: Image.Image, donor: Image.Image, mask: Image.Image) -> Image.Image:
    """Interpolate surrounding colors while retaining fine texture from the donor."""
    image_rgb = image.convert("RGB").resize((WIDTH, HEIGHT), LANCZOS)
    guide_rgb = donor.convert("RGB").resize((WIDTH, HEIGHT), LANCZOS)
    occupied = mask.resize((WIDTH, HEIGHT), LANCZOS).filter(ImageFilter.MaxFilter(11))
    bounds = occupied.getbbox()
    assert bounds
    left, top, right, bottom = bounds
    pixels = image_rgb.load()
    detail = guide_rgb.load()
    low = guide_rgb.filter(ImageFilter.GaussianBlur(4.5)).load()
    holes = occupied.tobytes()
    guide = guide_rgb.copy()
    guide.paste(image_rgb)
    output = guide.load()
    assert pixels and detail and low and holes and output
    for y in range(top, bottom):
        for x in range(left, right):
            if holes[y*WIDTH+x] < 20:
                continue
            west, east, north, south = x, x, y, y
            while west > 0 and holes[y*WIDTH+west] >= 20:
                west -= 1
            while east < WIDTH-1 and holes[y*WIDTH+east] >= 20:
                east += 1
            while north > 0 and holes[north*WIDTH+x] >= 20:
                north -= 1
            while south < HEIGHT-1 and holes[south*WIDTH+x] >= 20:
                south += 1
            sample = (pixels[west, y], pixels[east, y], pixels[x, north], pixels[x, south])
            tx, ty = (x-west)/(east-west), (y-north)/(south-north)
            wh, wv = 1/(9+min(x-west,east-x)), .64/(9+min(y-north,south-y))
            color, soft = detail[x,y], low[x,y]
            assert isinstance(color, tuple) and isinstance(soft, tuple)
            left_rgb, right_rgb, upper_rgb, lower_rgb = sample
            assert isinstance(left_rgb, tuple) and isinstance(right_rgb, tuple)
            assert isinstance(upper_rgb, tuple) and isinstance(lower_rgb, tuple)
            values = []
            for channel in range(3):
                horizontal = left_rgb[channel]*(1-tx)+right_rgb[channel]*tx
                vertical = upper_rgb[channel]*(1-ty)+lower_rgb[channel]*ty
                tone = (horizontal*wh+vertical*wv)/(wh+wv)+.74*(color[channel]-soft[channel])
                values.append(min(255, max(0, round(tone))))
            output[x,y] = tuple(values)
    return guide.resize(image.size, LANCZOS)


class Rig:
    def __init__(self, image: Image.Image, contours: tuple[Contour, ...], donor: Point, blend: bool):
        stage = Stage(image)
        alpha = Image.new("L", image.size)
        painter = ImageDraw.Draw(alpha)
        for contour in contours:
            painter.polygon([stage.point(*p) for p in contour], fill=255)
        bounds = alpha.getbbox()
        assert bounds
        self.x = (bounds[0]+bounds[2]) / (2*stage.sx)
        self.y = (bounds[1]+bounds[3]) / (2*stage.sy)
        self.actor = image.crop(bounds).convert("RGBA")
        self.actor.putalpha(alpha.crop(bounds).filter(ImageFilter.GaussianBlur(.4*stage.sy)))
        self.clean = restore(image, alpha, *stage.point(*donor), blend=blend)


_RIGS: dict[tuple[str, tuple[int, int]], Rig] = {}


def separate(stage: Stage, name: str, contours: tuple[Contour, ...], donor: Point, *, blend: bool = False) -> Rig:
    key = name, stage.image.size
    if key not in _RIGS:
        _RIGS[key] = Rig(stage.image, contours, donor, blend)
    rig = _RIGS[key]
    stage.image.paste(rig.clean)
    return rig


def turn(stage: Stage, rig: Rig, pivot: Point, angle: float) -> None:
    rotation = angle*pi/180
    x, y = pivot
    rx, ry = rig.x-x, rig.y-y
    stage.actor(rig.actor, x+rx*cos(rotation)+ry*sin(rotation),
                y-rx*sin(rotation)+ry*cos(rotation), tilt=angle)


@cache
def motes(seed: int, count: int) -> tuple[tuple[float, float, float, float], ...]:
    work = Random(seed)
    return tuple((work.random(), work.random(), work.random(), work.random()) for _ in range(count))


def wake(stage: Stage, x: float, y: float, direction: float, extent: float, turn: float,
         color: Color = (200, 242, 223, 160)) -> None:
    """Spread irregular wakes outward, with longer streaks at the trailing edge."""
    stage.polygon(((x,y), (x-extent*direction,y-extent*.11),
                   (x-extent*direction,y+extent*.22), (x,y+2)), (35, 156, 160, 77))
    for a, b, c, d in motes(22, 83):
        t = (a+turn*.75) % 1
        px = x-extent*direction*t
        py = y+(b-.43)*extent*(.035+.37*t)
        width = (.7+4.9*c)*(.30+.70*t)
        opacity = round(color[3]*(1-t)**.52*(.25+.72*d))
        stage.line(((px,py), (px-width*direction,py+sin(48*t)*.6)), (*color[:3], opacity),
                   .5+.9*d)


def spray(stage: Stage, x: float, y: float, phase: float, width: float, lift: float,
          seed: int, *, count: int = 80, warm: bool = False) -> None:
    rgb = (255, 221, 155) if warm else (227, 251, 238)
    for a, b, c, d in motes(seed, count):
        age = (a+phase*(.55+c*.2)) % 1
        span = (b-.57)*width
        px = x+span*(.25+age)+sin(phase*7+a*12)*1.5
        py = y-.7*lift*sin(pi*age)*(c+.26)+lift*age**3*(d-.35)
        opacity = round(210*(1-age)**.8*(.26+.74*b))
        radius = .20+1.32*d*(1-age)
        stage.oval(px, py, radius, radius*.74, (*rgb, opacity))


def wavelets(stage: Stage, field: tuple[float, float, float, float], phase: float, seed: int,
             color: Color) -> None:
    x, y, width, depth = field
    for a, b, c, d in motes(seed, 37):
        shift = sin(tau*(phase+a))
        px, py = x+width*a+shift*5.5, y+depth*b+sin(tau*(phase*.72+d))*2.15
        size = (1+8*c)*(.34+.66*b)
        alpha = round(color[3]*(.25+.70*c)*(.33+.67*abs(shift)))
        stage.line(((px-size,py+.4), (px,py), (px+size*.65,py+.5)), (*color[:3], alpha), .58+d*.72)


def flight(stage: Stage, p: float) -> None:
    rig = separate(stage, "abchalle", PLANE, (2, -84), blend=True)
    x, y = rig.x-33+115*p, rig.y+14-47*p+3*sin(p*tau)
    scale = 1.05-.28*p
    shadow_x = x+18
    stage.oval(shadow_x, y+52, 48*scale, 4.7*scale, (16, 54, 71, 86))
    stage.oval(shadow_x-2, y+51, 21*scale, 2.4*scale, (17, 49, 65, 74))
    for i in range(25):
        py = 136+i*4.01
        px = 170+.55*i+sin(p*19+i*1.3)*10
        length = 1.3+5.2*sin(i*1.7)**2
        stage.line(((px-length,py), (px+length,py+.3)),
                   (255, 230, 154, 23+round(sin(i+p*28)**2*108)))
    stage.flush()
    stage.actor(rig.actor, x, y, scale=scale, tilt=2+4*sin(pi*p))
    nose = x+91*scale
    stage.oval(nose, y-8*scale, 3.1*scale, 19*scale, (185,215,207,49))
    phase = p*57*tau
    stage.line(((nose-3*sin(phase), y-8*scale-16*scale*cos(phase)),
                (nose+3*sin(phase), y-8*scale+16*scale*cos(phase))), (220,220,185,130), 1.3)
    stage.oval(nose-1, y-8*scale, 2.1*scale, 1.5*scale, (231,206,157,224))
    stage.oval(x-33*scale, y-12*scale, 1.8, 1.3, (255,235,161,round(100+155*sin(17*p)**6)))


def ferry(stage: Stage, p: float) -> None:
    rig = separate(stage, "abende", FERRY, (-110, 0), blend=True)
    x = rig.x+12*p
    y = rig.y+15-12*p
    scale = 1.12-.34*p
    wavelets(stage, (170,225,248,70), p*1.8, 6, (255, 180, 105, 151))
    for a, b, c, d in motes(33, 104):
        age = (a+p*.82) % 1
        py = y+53*scale+age*(73+17*d)
        px = x-5*age+(b-.5)*(5+101*age)
        size = (1.8+7*d)*age
        stage.line(((px-size,py+.8), (px,py), (px+size,py+.8)),
                   (237, 218, 182, round(c*(1-age)*172)), .67+d*.9)
    stage.flush()
    stage.actor(rig.actor, x, y, scale=scale, tilt=sin(p*15)*1.15)
    for i in range(7):
        stage.oval(x+(-37+i*9)*scale, y+8*scale, 1.4*scale, 2.5*scale,
                   (255, 209, 135, 70+round(91*sin(i+p*14)**2)))
    stage.oval(x+0.5, y-46*scale, 1.7, 1.4, (255, 190, 105, round(100+150*cos(p*11)**2)))
    for a, b, c, d in motes(9, 13):
        t = (a+p*.88) % 1
        stage.oval(x+12*t+c*6, y-34-33*t, 1.5+5*t, 1+2.5*t, (94,86,82,round(40*b*(1-t))))


def gull(stage: Stage, x: float, y: float, size: float, p: float) -> None:
    flapped = sin(p)*size*.42
    stage.polygon(((x-size,y-1-flapped), (x-size*.65,y-2-flapped*.65), (x-size*.18,y),
                   (x,y+size*.08), (x+size*.56,y-1-flapped*.75), (x+size*.94,y-flapped*.62),
                   (x+size*.45,y+size*.15), (x+size*.08,y+size*.22), (x-size*.32,y+size*.11)),
                  (247, 233, 205, 228))
    stage.line(((x-size,y-1-flapped), (x-size*.65,y-2-flapped*.65)), (56,61,63,236), 1.15)
    stage.line(((x+size*.66,y-flapped*.7), (x+size*.94,y-flapped*.62)), (56,61,63,236), 1.15)


def launch(stage: Stage, x: float, y: float, size: float, paint: Color, p: float) -> None:
    def point(dx: float, dy: float) -> Point:
        return x+dx*size, y+dy*size

    rock = sin(p*16)*1.5
    wake(stage, x-21*size, y+2*size, 1, 72*size, p*2, (200,239,216,170))
    stage.polygon((point(-26,-4), point(-18,rock-6), point(26,-6), point(19,2), point(8,7), point(-20,6)),
                  (27, 65, 76, 252))
    stage.polygon((point(-27,-5), point(-22,-10), point(22,-7), point(28,-9), point(20,-1), point(-22,1)),
                  paint)
    stage.polygon((point(-14,-10), point(-9,-22), point(8,-21), point(16,-10)), (237, 225, 183, 255))
    stage.polygon((point(-9,-19), point(-3,-19), point(-2,-12), point(-10,-12)), (28, 60, 71, 255))
    stage.polygon((point(0,-18.8), point(6,-18.5), point(11,-12), point(.5,-12)), (32,81,95,255))
    stage.line((point(-3,-22), point(-3,-30)), (68,66,64,240), .85)
    stage.line((point(-14,-23), point(9,-22)), (255,238,199,255), 1.5)
    stage.line((point(-18,1), point(16,-1)), (248,230,166,220), 1.0)


def headland(stage: Stage, p: float) -> None:
    stage.oval(256, 61, 5, 6, (255, 204, 102, 150))
    stage.flush()
    direction = cos((p-.2)*tau)
    reach = 178*direction
    alpha = round(130*abs(direction))
    for i in range(12, 0, -1):
        fringe = 12*i/12
        stage.polygon(((255,58.5-i*.12), (256+reach,52+fringe), (256+reach,51-fringe), (256,55+i*.12)),
                      (255, 221, 151, round(alpha*(1.14-i/13))))
        stage.flush()
    stage.oval(256, 57, 2.6, 3.7, (255,245,195,round(110+140*abs(direction))))
    wavelets(stage, (8,282,462,70), p*1.6, 59, (255, 195, 134, 153))
    launch(stage, 76+245*p, 326+4*sin(p*14), .65+.09*p, (197,104,62,255), p)
    for i in range(3):
        gull(stage, 67+311*p+i*20, 116-i*11+sin(p*8+i)*3, 8-i, p*26+i*1.8)


def shark(stage: Stage, p: float) -> None:
    separate(stage, "haitauch", FIN, (58, 0), blend=True)
    x = 445-171*p
    y = 152+15*p+1.5*sin(p*12)
    bank = .67+.33*sin(pi*p)
    # The submerged body leads the dorsal fin and banks into the breaking wave.
    stage.oval(x-16,y+8,45*bank,7*bank,(22,82,102,112))
    stage.oval(x-16,y+7,34*bank,4*bank,(19,72,94,86))
    wake(stage, x+7, y+4, -1, 95*bank, p*1.9)
    peak = y-29*bank*sin(pi*(.26+p*.7))
    stage.polygon(((x-18*bank,y+1), (x-12*bank,y-8), (x-4*bank,peak+3), (x+8*bank,peak),
                   (x+6*bank,peak+8), (x+8*bank,y-6), (x+13*bank,y+2)), (27,70,90,255))
    stage.polygon(((x-18*bank,y+1), (x-12*bank,y-8), (x-4*bank,peak+3), (x+8*bank,peak),
                   (x-4*bank,peak+9), (x-12*bank,y+1)), (74,132,146,241))
    spray(stage, x-8, y+2, p*2.3, 71, 12, 20, count=47)
    wavelets(stage, (276,173,198,85), p, 89, (220,255,235,175))


def cleanup(stage: Stage, p: float) -> None:
    # The work boat crosses behind the boom while the skimmer draws out dark water.
    reflected = 4*sin(p*11)
    launch(stage, 472-121*p, 109+reflected*.29, .42, (229,139,63,255), p)
    arc = (sin(2.8*pi*p)*.5+.5)
    x, y = 306+71*p, 186+37*p
    for i in range(6):
        grow = (i/6+2*p) % 1
        radius = 6+grow*43
        edge: Contour = tuple((x+radius*cos(tau*j/22), y+radius*.26*sin(tau*j/22)) for j in range(21))
        stage.line(edge, (94,156,173,round(143*(1-grow))), .84)
    stage.line(((281,155), (x-4,y-4)), (208,215,172,172), 1.05)
    stage.polygon(((x-7,y-8), (x+8,y-5), (x+14,y+2), (x+7,y+7), (x-7,y+5), (x-13,y)),
                  (231,223,183,244))
    stage.polygon(((x+2,y-4), (x+10,y+1), (x+6,y+4), (x-4,y+3), (x-4,y)), (91,113,108,255))
    spray(stage, x+3, y+1, p*2.1, 35, 9+3*arc, 28, count=31)
    wavelets(stage, (139,282,318,71), p*1.6, 21, (154,242,206,159))


def caught_fish(stage: Stage, p: float) -> None:
    rig = separate(stage, "piranhas", FISH, (0, 82))
    flip = sin(p*24+1.2)*(.30+.70*sin(pi*p)**2)
    stage.actor(rig.actor, rig.x+flip*6, rig.y-abs(flip)*11, tilt=flip*10.5)
    for a, b, c, d in motes(53, 54):
        t = (a+p*1.55) % 1
        x = 244+201*b+(c-.5)*34*t
        y = 180+37*d+116*t*t
        stage.line(((x,y), (x+.85*c,y+2.7+3*d)), (195,244,239,round(190*(1-t)*c)), .75+d)
        if d > .82:
            stage.oval(x,y+2.6, .75, 1.2, (240,255,245,round(190*(1-t))))
    wavelets(stage, (241,299,217,47), p, 4, (157,245,229,130))


def sailor(stage: Stage, x: float, y: float, size: float, color: Color, p: float) -> None:
    """Pose a distant windsurfer with independent rig, limbs and board."""
    rock = sin(17*p)*2.2
    lean = sin(8*p+.3)
    heel = sin(11*p+.5)
    def point(dx: float, dy: float) -> Point:
        return x+size*dx, y+size*(dy+heel*dx*.085)

    def poly(points: Contour, fill: Color) -> None:
        stage.polygon(tuple(point(*p) for p in points), fill)

    def line(points: Contour, fill: Color, width: float) -> None:
        stage.line(tuple(point(*p) for p in points), fill, width*size)

    shadow = (18,59,71,247)
    skin = (207,146,93,255)
    sunlight = (237,180,118,248)
    waist = -15+rock
    shoulder = -24+rock-2*lean
    mast = 5+rock
    top = 29+7*lean
    wake(stage, x-19*size, y+1, 1, 75*size, 2*p)
    poly(((-32,-1), (-26,-4), (-12,-2), (22,-6), (34,-9), (31,-3), (18,3), (-21,5)),
         (209, 229, 192, 252))
    poly(((-28,1), (20,-2), (33,-5), (24,0), (9,4), (-22,5)), (206, 86, 47, 255))
    poly(((mast,-6), (top,-64), (top+4,-54), (39,-29), (42,-13)), color)
    poly(((mast+5,-12), (top+1,-50), (35,-34), (37,-19)), (175,213,188,206))
    poly(((mast+2,-7), (mast+5,-15), (37,-23), (42,-15)), (243,225,154,218))
    line(((mast,-6), (top,-64)), (83,74,60,255), 2.65)
    line(((top-6,-38), (33,-31), (41,-25)), (37,73,77,255), 2.2)
    line(((waist,-17), (-16+lean,-10), (-4,-5)), shadow, 5.9)
    line(((waist,-16), (-9,-10), (7,-5)), skin, 4.1)
    line(((shoulder,-36), (waist,-17)), (51,124,135,255), 9.6)
    line(((shoulder+2,-34), (-5,-33), (top-6,-38)), sunlight, 3.8)
    line(((shoulder+1,-31), (-4,-29), (top-10,-34)), skin, 2.6)
    line(((shoulder,-41), (shoulder,-36)), sunlight, 3.4)
    hx, hy = point(shoulder-2, -44)
    stage.oval(hx, hy, 4.9*size, 5.3*size, sunlight)
    hx, hy = point(shoulder-3, -46)
    stage.oval(hx, hy, 4.8*size, 3.3*size, (63,58,49,255))
    spray(stage, x+10*size, y, 2*p, 66*size, 20*size, 66, count=31)


def offshore(stage: Stage, p: float) -> None:
    board = separate(stage, "west-board", WEST_BOARD, (4, -45), blend=True)
    pitch = sin(p*13)
    stage.actor(board.actor, board.x+2*pitch, board.y-3*pitch, tilt=1.7*pitch)
    wavelets(stage, (5,302,463,50), 2*p, 48, (237,248,228,164))
    # Another rider crosses the near break as the race leader cuts across the lens.
    sailor(stage, -7+179*p, 324-20*sin(pi*p), .74+.17*sin(pi*p), (36,153,163,247), p)
    spray(stage, 301+26*sin(7*p), 288-7*cos(19*p), p*4, 245, 44, 5, count=165)
    spray(stage, 144, 282+sin(14*p)*5, p*2, 180, 35, 59, count=115)


def regatta(stage: Stage, p: float) -> None:
    board = separate(stage, "race-board", RACE_BOARD, (6, 28), blend=True)
    pitch = sin(p*19)
    stage.actor(board.actor, board.x+2*pitch, board.y+2*pitch, tilt=2.2*pitch)
    wavelets(stage, (8,242,212,109), p*2.3, 97, (226,253,236,149))
    sailor(stage, 12+163*p, 289+13*p, .75+ .18*p, (244,181,49,249), p+.13)
    spray(stage, 348+21*sin(p*13), 310+8*sin(p*23), p*4.3, 274, 67, 35, count=203)
    spray(stage, 152.5, 249+15*sin(p*12), p*3.2, 150, 27, 44, count=122)


def rally(stage: Stage, p: float) -> None:
    separate(stage, "tennis", BALL, (0, 27))
    near_racket = separate(stage, "tennis-near", RACKET, (-72, 0), blend=True)
    far_racket = separate(stage, "tennis-far", RETURN_ARM, (51, 0), blend=True)
    drive = 16*sin(tau*(p*1.65-.05))
    turn(stage, near_racket, (187, 258), drive)
    turn(stage, far_racket, (381, 119), -8*sin(tau*(p*1.65-.50)))
    # Two crossings with a court bounce and a sharply accelerating return.
    travel = (p*1.67+.065) % 1
    outbound = p < .56
    t = travel if outbound else 1-travel
    bx = 219+155*t + 9*sin(pi*t)
    ground = 291-113*t
    altitude = 48+56*sin(pi*t)-35*exp(-((travel-.77)/.085)**2)
    by = ground-altitude
    stage.oval(bx+10, ground+1, 3+.019*altitude, 1.0, (100,50,34,104))
    for i in range(7,0,-1):
        past = t-(.012 if outbound else -.012)*i
        px = 219+155*past+9*sin(pi*past)
        py = 291-113*past-(48+56*sin(pi*past)-35*exp(-((travel-.77-i*.019)/.085)**2))
        stage.oval(px,py,(2.4- .25*i)*(1.2-.5*t),1.0,(254,238,134,round(115*(1-i/8))))
    radius = 6.25-2.9*t
    stage.oval(bx,by,radius,radius,(194,207,76,255),(111,133,69,238))
    stage.oval(bx-radius*.24,by-radius*.28,radius*.59,radius*.49,(235,243,140,244))
    stage.line(((bx-radius*.72,by-.2), (bx-radius*.42,by+radius*.38), (bx+radius*.23,by+radius*.49)),
               (248,247,191,248), .88)
    kick = exp(-((travel-.77)/.11)**2)
    if kick > .055:
        for a,b,c,d in motes(107, 30):
            stage.oval(bx+7+(b-.5)*46*kick, ground-c*16*kick, a*1.5, d, (250,190,134,round(144*kick)))


_ACTION = {
    "abchalle": flight, "abende": ferry, "abfries": headland, "absurfer": offshore,
    "haitauch": shark, "oel": cleanup, "piranhas": caught_fish, "surfwm": regatta, "tennis": rally,
}


def render_action(image: Image.Image, name: str, progress: float) -> None:
    """Render a frame into the unzoomed painting. Progress runs from zero to one."""
    action = _ACTION.get(name)
    if action is not None:
        stage = Stage(image)
        action(stage, progress)
        stage.flush()
