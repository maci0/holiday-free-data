"""Composite articulated action and water effects over the coastal film paintings."""

from bisect import bisect_right
from functools import cache
from math import cos, exp, pi, sin, tau
from random import Random
from typing import TypeAlias

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from film_timing import duration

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


def restore(image: Image.Image, mask: Image.Image, dx: int, dy: int, *,
            blend: bool = False, horizon: bool = False) -> Image.Image:
    """Repair a vacated silhouette from adjacent sky, court or water."""
    clone = ImageChops.offset(image, dx, dy)
    spread = max(3, (image.height//(49 if blend else 125)) | 1)
    feather = mask.filter(ImageFilter.MaxFilter(spread)).filter(ImageFilter.GaussianBlur(spread*.26))
    if blend:
        clone = reconstruct(image, clone, mask, horizon=horizon)
    return Image.composite(clone, image, feather)


def reconstruct(image: Image.Image, donor: Image.Image, mask: Image.Image, *,
                horizon: bool = False) -> Image.Image:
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
            wh = 1/(9+min(x-west,east-x))
            wv = (.035 if horizon else .64)/(9+min(y-north,south-y))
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
    def __init__(self, image: Image.Image, contours: tuple[Contour, ...], donor: Point,
                 blend: bool, horizon: bool):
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
        self.clean = restore(image, alpha, *stage.point(*donor), blend=blend, horizon=horizon)


_RIGS: dict[tuple[str, tuple[int, int]], Rig] = {}


def separate(stage: Stage, name: str, contours: tuple[Contour, ...], donor: Point, *,
             blend: bool = False, horizon: bool = False) -> Rig:
    key = name, stage.image.size
    if key not in _RIGS:
        _RIGS[key] = Rig(stage.image, contours, donor, blend, horizon)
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


def ease(start: float, end: float, t: float) -> float:
    u = min(1., max(0., (t-start)/(end-start)))
    return u*u*(3-2*u)


def cue(t: float, center: float, width: float) -> float:
    return exp(-((t-center)/width)**2)


def path(t: float, keys: tuple[tuple[float, ...], ...]) -> tuple[float, ...]:
    """Interpolate a continuous course through timed positions and poses."""
    i = min(len(keys)-2, max(0, bisect_right(tuple(key[0] for key in keys), t)-1))
    start, end = keys[i], keys[i+1]
    prev, following = keys[max(i-1, 0)], keys[min(i+2, len(keys)-1)]
    span = end[0]-start[0]
    u = min(1., max(0., (t-start[0])/span))
    return tuple(
        (2*u**3-3*u*u+1)*a + (u**3-2*u*u+u)*(b-before)*span/(end[0]-prev[0])
        + (-2*u**3+3*u*u)*b + (u**3-u*u)*(after-a)*span/(following[0]-start[0])
        for before, a, b, after in zip(prev[1:], start[1:], end[1:], following[1:], strict=True)
    )


def flex(stage: Stage, center: Point, radii: Point, dx: float, dy: float) -> None:
    """Displace paint around an articulated joint, feathering into the surrounding set."""
    x, y = center
    rx, ry = radii
    left, top = stage.point(max(0, x-rx), max(0, y-ry))
    right, bottom = stage.point(min(WIDTH, x+rx), min(HEIGHT, y+ry))

    def source(px: int, py: int) -> Point:
        wx = max(0., 1-((px/stage.sx-x)/rx)**2)**2
        wy = max(0., 1-((py/stage.sy-y)/ry)**2)**2
        return min(right, max(left, px-dx*stage.sx*wx*wy)), min(bottom, max(top, py-dy*stage.sy*wx*wy))

    step = max(4, round(14*stage.sx))
    mesh: list[tuple[tuple[int, int, int, int], tuple[float, ...]]] = []
    for py in range(top, bottom, step):
        yy = min(py+step, bottom)
        for px in range(left, right, step):
            xx = min(px+step, right)
            corners = source(px, py) + source(px, yy) + source(xx, yy) + source(xx, py)
            mesh.append(((px-left, py-top, xx-left, yy-top), corners))
    patch = stage.image.transform((right-left, bottom-top), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC)
    stage.image.paste(patch, (left, top))


def burst(stage: Stage, x: float, y: float, elapsed: float, width: float, height: float, seed: int) -> None:
    """Throw a one-shot sheet of droplets, then let them fall back into the water."""
    if not 0 <= elapsed <= 1.15:
        return
    for a, b, c, d in motes(seed, 102):
        age = elapsed-a*.24
        if not 0 < age < .91:
            continue
        px = x+(b-.5)*width*(.18+age)
        py = y-height*age*(2.3*c+.65-3.0*age)
        opacity = round(210*(1-age/.91)*(.28+.72*d))
        stage.line(((px,py), (px-(b-.5)*4,py+1.9-3*age)), (234,251,235,opacity), .6+1.4*d)

def flight(stage: Stage, t: float) -> None:
    rig = separate(stage, "abchalle", PLANE, (2, -84), blend=True)
    x, y, scale, bank = path(t, (
        (0, 121, 220, .74, -2), (2.0, 172, 213, .97, 1),
        (4.2, 231, 188, 1.03, 5), (6.1, 285, 156, .92, 12),
        (8.5, 340, 128, .70, 6), (10.5, 378, 109, .51, -7),
        (12.2, 401, 105, .34, -3), (14, 416, 108, .23, 1),
    ))
    y += 1.8*sin(t*4.6)
    shadow_x = x+18
    shadow_y = 248-(220-y)*.23
    shadow = 1-ease(3.6, 8.0, t)
    stage.oval(shadow_x, shadow_y, 48*scale, 4.7*scale, (16, 54, 71, round(86*shadow)))
    stage.oval(shadow_x-2, shadow_y-1, 21*scale, 2.4*scale, (17, 49, 65, round(74*shadow)))
    for i in range(25):
        py = 136+i*4.01
        px = 170+.55*i+sin(t*4.9+i*1.3)*10
        length = 1.3+5.2*sin(i*1.7)**2
        stage.line(((px-length,py), (px+length,py+.3)),
                   (255, 230, 154, 23+round(sin(i+t*6.7)**2*108)))
    stage.flush()
    stage.actor(rig.actor, x, y, scale=scale, tilt=bank)
    nose = x+scale*(91*cos(bank*pi/180)-9*sin(bank*pi/180))
    hub_y = y-scale*(9*cos(bank*pi/180)+91*sin(bank*pi/180))
    stage.oval(nose, hub_y, 3.1*scale, 19*scale, (185,215,207,49))
    phase = t*11.37*tau
    stage.line(((nose-3*sin(phase), hub_y-16*scale*cos(phase)),
                (nose+3*sin(phase), hub_y+16*scale*cos(phase))), (220,220,185,130), 1.3)
    stage.oval(nose-1, hub_y, 2.1*scale, 1.5*scale, (231,206,157,224))
    stage.oval(x-33*scale, y-12*scale, 1.8, 1.3, (255,235,161,round(100+155*sin(4.7*t)**6)))


def ferry(stage: Stage, t: float) -> None:
    rig = separate(stage, "abende", FERRY, (-132, 0), blend=True, horizon=True)
    x, y, scale, bank = path(t, (
        (0, 215, 187, 1.22, -3), (3.0, 234, 186, 1.20, -1),
        (5.4, 271, 176, 1.09, 4), (8.1, 309, 172, .87, 2),
        (11, 344, 173, .64, -3), (14.3, 364, 176, .45, -2), (17, 375, 177, .34, 0),
    ))
    wavelets(stage, (170,225,248,70), t*.64, 6, (255, 180, 105, 151))
    wavelets(stage, (125,191,339,91), t*.38, 31, (253, 209, 149, 101))
    for a, b, c, d in motes(33, 104):
        age = (a+t*.65) % 1
        py = y+53*scale+age*(73+17*d)
        px = x-age*(48+45*ease(4,11,t))+(b-.5)*(5+125*age)
        size = (1.8+7*d)*age
        stage.line(((px-size,py+.8), (px,py), (px+size,py+.8)),
                   (237, 218, 182, round(c*(1-age)*172)), .67+d*.9)
    stage.flush()
    stage.actor(rig.actor, x, y, scale=scale, tilt=bank+sin(t*3.4)*.85)
    for i in range(7):
        stage.oval(x+(-37+i*9)*scale, y+8*scale, 1.4*scale, 2.5*scale,
                   (255, 209, 135, 70+round(91*sin(i+t*3.6)**2)))
    stage.oval(x+0.5, y-46*scale, 1.7, 1.4, (255, 190, 105, round(100+150*cos(t*2.3)**2)))
    for a, b, c, d in motes(9, 13):
        age = (a+t*.48) % 1
        stage.oval(x+(12*age+c*6)*scale, y-(34+33*age)*scale, 1.5+5*age, 1+2.5*age,
                   (94,86,82,round((40+65*cue(t,6.2,.65))*b*(1-age))))
    for a, b, c, d in motes(81, 13):
        ripple = t*4.9+a*13
        stage.line(((x+(-11+22*b)*scale, y+(55+10*c)*scale),
                    (x+(-9+22*b+1.5*sin(ripple))*scale, y+(56+10*c)*scale)),
                   (255,204,132,round(96*d*abs(sin(ripple)))), .7)
    stage.oval(88, 78, 5.8, 9.1, (255,193,87,round(32+15*sin(t*8)+8*sin(t*13.6))))
    for i in range(3):
        gull(stage, -15+(t-1.8)*30+i*19, 133-i*5-10*sin(t*.9+i*.5), 5.3-i*.7, t*9.4+i)


def gull(stage: Stage, x: float, y: float, size: float, phase: float, bank: float = 0.) -> None:
    flap = sin(phase)*.46
    span = 1-.36*abs(flap)

    def wing(dx: float, dy: float) -> Point:
        return x+size*dx*span, y+size*(dy+dx*bank)

    stage.polygon((wing(-1,-.12-flap), wing(-.66,-.23-flap*.65), wing(-.18,0),
                   wing(0,.08), wing(.56,-.10-flap*.75), wing(.94,-flap*.62),
                   wing(.45,.15), wing(.08,.22), wing(-.32,.11)), (247,233,205,228))
    stage.line((wing(-1,-.12-flap), wing(-.72,-.22-flap*.69)), (56,61,63,236), .95)
    stage.line((wing(.70,-flap*.69), wing(.94,-flap*.62)), (56,61,63,236), .95)


def launch(stage: Stage, x: float, y: float, size: float, paint: Color, t: float,
           heading: float = 1.) -> None:
    def point(dx: float, dy: float) -> Point:
        return x+dx*size*heading, y+dy*size

    rock = sin(t*4.8)*1.5
    wake(stage, x-21*size*heading, y+2*size, heading, 72*size, t*.74, (200,239,216,170))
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


def headland(stage: Stage, t: float) -> None:
    direction = cos((t-.7)*tau/5.8)
    reach = 203*direction
    alpha = round(76*abs(direction)**1.3)
    stage.oval(256, 60, 5, 7, (255, 204, 102, 137))
    stage.flush()
    for i in range(7, 0, -1):
        fringe = 2*i
        stage.polygon(((255,58.5-i*.12), (256+reach,52+fringe), (256+reach,51-fringe), (256,55+i*.12)),
                      (255, 221, 151, round(alpha*(1.19-i/8))))
        stage.flush()
    stage.oval(256, 57, 2.6, 3.7, (255,245,195,round(110+140*abs(direction))))
    wavelets(stage, (8,282,462,70), t*.59, 59, (255, 195, 134, 153))
    launch_x, launch_y, scale = path(t, (
        (0,-145,333,.79), (3.3,-21,326,.81), (6.2,115,319,.92),
        (9.8,279,330,.97), (12.1,381,313,.79), (14,464,300,.63),
    ))
    launch(stage, launch_x, launch_y+2.5*sin(t*5), scale, (197,104,62,255), t)
    for i in range(3):
        delay = .42*i
        x, y, size, bank = path(t-delay, (
            (0, -40, 111, 7, -.15), (3.8, 92, 124, 7, .12), (6.3, 181, 104, 8, -.21),
            (8.0, 236, 77, 9, -.43), (10.4, 350, 103, 13, .60), (12.1, 426, 139, 10, .30),
            (14, 530, 129, 8, .03),
        ))
        flap_rate = t*7.9 + sin(t*1.4)*2.2
        gull(stage, x, y+sin(flap_rate+i)*2, size-i, flap_rate+i*1.8, bank)


def shark(stage: Stage, t: float) -> None:
    separate(stage, "haitauch", FIN, (58, 0), blend=True)
    x, y, depth, heading = path(t, (
        (0, 452,152,.83,-1), (1.35,393,149,1,-1), (2.8,311,153,1,-1),
        (3.5,270,164,0,-1), (4,257,172,0,.2), (4.6,273,175,.16,1),
        (5.1,299,175,.97,1), (6.1,341,177,1,1), (7,373,181,.79,1),
        (7.35,390,187,0,1), (8,433,187,0,1),
    ))
    depth = max(0., depth)
    body = .65+.26*depth
    stage.oval(x+heading*18,y+9,46*body,8*body,(22,82,102,round(76+39*depth)))
    stage.oval(x+heading*29,y+8,32*body,5*body,(19,72,94,round(41+35*depth)))
    if depth > .04:
        wake(stage, x-heading*8, y+4, heading, 87*depth, t*.84)
        peak = y-30*depth
        stage.polygon(((x+18*heading,y+1), (x+12*heading,y-8*depth), (x+4*heading,peak+4),
                       (x-8*heading,peak), (x-6*heading,peak+8), (x-8*heading,y-6*depth),
                       (x-13*heading,y+2)), (27,70,90,255))
        stage.polygon(((x+18*heading,y+1), (x+12*heading,y-8*depth), (x+4*heading,peak+4),
                       (x-8*heading,peak), (x+4*heading,peak+9), (x+12*heading,y+1)), (74,132,146,241))
        spray(stage, x, y+2, t*.95, 66*depth, 9*depth, 20, count=40)
    burst(stage, 270, 166, t-3.34, 128, 33, 18)
    burst(stage, 291, 176, t-4.61, 73, 24, 74)
    burst(stage, 389, 187, t-7.27, 126, 33, 32)
    wavelets(stage, (276,173,198,85), t*.63, 89, (220,255,235,175))
    flex(stage, (221,147), (60,86), 3*sin(t*2.8)+5*cue(t,4.75,.6), -6*cue(t,3.38,.5))


def cleanup(stage: Stage, t: float) -> None:
    x, y, reach = path(t, (
        (0,309,186,12), (2.5,321,190,14), (5.0,332,191,18), (6.3,356,196,28),
        (8.7,413,210,34), (10.5,424,227,33), (12,365,222,29),
        (13.9,309,205,22), (16,286,180,11), (18,294,176,5),
    ))
    scoop = sin(t*2.85)*4
    flex(stage, (264,149), (51,59), (x-320)*.09, -scoop-8*cue(t,16,.9))
    flex(stage, (187,119), (32,40), 3*sin(t*2.4), -4*cue(t,5.4,.5))
    flex(stage, (350,248), (125,35), 4*sin(t*1.5), 3*sin(t*2.4))
    launch(stage, 553-11.3*t, 105+1.2*sin(t*4), .43, (229,139,63,255), t, -1)
    for i in range(7):
        grow = (i/7+t*.68) % 1
        radius = 6+grow*reach
        edge: Contour = tuple((x+radius*cos(tau*j/22), y+radius*.26*sin(tau*j/22)) for j in range(23))
        stage.line(edge, (96,161,175,round(153*(1-grow))), .84)
    stage.line(((276,159-scoop), (305+(x-315)*.43, y-10), (x-4,y-4)), (208,215,172,185), 1.05)
    stage.polygon(((x-7,y-8), (x+8,y-5), (x+14,y+2), (x+7,y+7), (x-7,y+5), (x-13,y)),
                  (231,223,183,244))
    stage.polygon(((x+2,y-4), (x+10,y+1), (x+6,y+4), (x-4,y+3), (x-4,y)), (91,113,108,255))
    spray(stage, x+3, y+1, t*.83, 36, 7+reach*.12, 28, count=31)
    burst(stage, x, y, t-5.35, 80, 22, 14)
    burst(stage, x, y, t-11.35, 93, 28, 41)
    wavelets(stage, (139,282,318,71), t*.63, 21, (154,242,206,159))


def caught_fish(stage: Stage, t: float) -> None:
    rig = separate(stage, "piranhas", FISH, (0, 82), blend=True)
    thrash = cue(t,2.1,.66)+cue(t,4.8,.56)+cue(t,7.25,.59)
    flip = sin(t*18.7)*(.12+.84*thrash)
    drop = 25*ease(7.75,9.80,t)
    flex(stage, (198,143), (44,75), -7*thrash+3*sin(t*2.2), -4*thrash)
    stage.actor(rig.actor, rig.x+flip*7, rig.y-abs(flip)*12, tilt=flip*8.5)
    flex(stage, (365,169), (157,147), 4*flip-7*ease(7.9,9.8,t), drop)
    for a, b, c, d in motes(53, 54):
        age = (a+t*.69) % 1
        x = 244+201*b+(c-.5)*(29+39*thrash)*age
        y = 180+drop+37*d+116*age*age
        opacity = round((90+105*thrash)*(1-age)*c)
        stage.line(((x,y), (x+.85*c,y+2.7+3*d)), (195,244,239,opacity), .75+d)
        if d > .82:
            stage.oval(x,y+2.6, .75, 1.2, (240,255,245,round(166*(1-age))))
    for i, event in enumerate((2.1,4.8,7.25)):
        burst(stage, 346, 204+drop, t-event+.08, 160, 45, 78+i)
    wavelets(stage, (241,299,217,47), t*.52, 4, (157,245,229,130))


def sailor(stage: Stage, x: float, y: float, size: float, color: Color, t: float,
           heading: float = 1., brace: float = 0.) -> None:
    """Pose a distant windsurfer with independent rig, limbs and board."""
    rock = sin(5.7*t)*2.2-3*brace
    lean = sin(3.6*t+.3)+.8*brace
    heel = sin(4.1*t+.5)+.5*brace
    def point(dx: float, dy: float) -> Point:
        return x+size*dx*heading, y+size*(dy+heel*dx*.085)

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
    wake(stage, x-19*size*heading, y+1, heading, 75*size, .8*t)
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
    spray(stage, x+10*size*heading, y, .86*t, 66*size, (19+17*brace)*size, 66, count=31)


def offshore(stage: Stage, t: float) -> None:
    board = separate(stage, "west-board", WEST_BOARD, (4, -45), blend=True)
    cut = cue(t,3.6,.49)-cue(t,7.4,.58)
    pitch = sin(t*4.8)*.44+1.5*cut
    flex(stage, (239,142), (247,167), 12*sin(t*1.9)+17*cut, 4*sin(t*3.7)-9*cut)
    stage.actor(board.actor, board.x+4*pitch, board.y-3*pitch, tilt=2.6*pitch)
    wavelets(stage, (5,302,463,50), .64*t, 48, (237,248,228,164))
    x, y, size, heading = path(t, (
        (0, -33, 312, .59, 1), (2.0, 49, 290, .73, 1), (3.6, 116, 274, .89, .91),
        (5.1, 159, 273, .81, .38), (6, 169, 282, .80, -.63),
        (7.4, 130, 310, .88, -1), (10, 18, 349, .78, -1),
    ))
    sailor(stage, x, y, size, (36,153,163,247), t, heading, abs(cut))
    spray(stage, 301+18*sin(t*3.4), 288-7*cos(t*5.2), t*1.27, 245, 35+26*abs(cut), 5, count=146)
    spray(stage, 144, 282+sin(t*4.2)*5, t*.75, 180, 30, 59, count=97)
    burst(stage, 310, 279, t-3.6, 254, 73, 38)
    burst(stage, 322, 292, t-7.4, 251, 77, 85)


def regatta(stage: Stage, t: float) -> None:
    board = separate(stage, "race-board", RACE_BOARD, (6, 28), blend=True)
    cut = cue(t,2.9,.41)-cue(t,5.6,.43)
    pitch = sin(t*5.1)*.37+1.5*cut
    flex(stage, (289,145), (177,166), 13*sin(t*2.3)+14*cut, 4*sin(t*4)-9*cut)
    flex(stage, (77,151), (94,114), -7*sin(t*2.5)+9*cut, 5*sin(t*4.7))
    stage.actor(board.actor, board.x+4*pitch, board.y+2*pitch, tilt=2.5*pitch)
    wavelets(stage, (8,242,212,109), t*.73, 97, (226,253,236,149))
    x, y, size, heading = path(t, (
        (0, 207, 235, .52, -1), (1.5,158,226,.65,-1), (2.9,97,238,.71,-1),
        (4.1,53,261,.72,-.27), (4.8,49,268,.80,.68), (5.6,77,283,.85,1),
        (7,141,298,.96,1), (8,204,313,1.04,1),
    ))
    sailor(stage, x, y, size, (100,176,133,247), t+.13, heading, abs(cut))
    spray(stage, 348+18*sin(t*3.5), 310+8*sin(t*6.9), t*1.22, 274, 52+22*abs(cut), 35, count=170)
    spray(stage, 152.5, 249+12*sin(t*3.8), t*1.12, 150, 27, 44, count=102)
    burst(stage, 322, 321, t-2.9, 268, 79, 47)
    burst(stage, 335, 315, t-5.6, 271, 83, 68)


# Entries are time, contact position and projected court position.
_VOLLEY = (
    (1.30, 227, 207, 287), (2.28, 360, 166, 166), (2.52, 337, 120, 173),
    (3.32, 252, 257, 257), (3.72, 227, 215, 285), (4.62, 336, 126, 171),
    (5.40, 243, 255, 255), (5.78, 224, 216, 287), (6.70, 372, 175, 175),
    (6.96, 337, 116, 171), (8.26, 222, 191, 281), (9.10, 450, 178, 178),
    (9.46, 498, 140, 160),
)
_ARCS = (59, 11, 61, 18, 36, 47, 14, 29, 12, 90, 62, 13)


def tennis_ball(t: float) -> tuple[float, float, float]:
    if t < _VOLLEY[0][0]:
        x, y, floor = path(t, ((0,173,263,287), (.56,178,237,286),
                              (.99,205,165,287), (1.30,227,207,287)))
        return x, y, floor
    i = min(len(_ARCS)-1, bisect_right(tuple(hit[0] for hit in _VOLLEY), t)-1)
    start, x, y, floor = _VOLLEY[i]
    end, xx, yy, end_floor = _VOLLEY[i+1]
    u = min(1., (t-start)/(end-start))
    return x+(xx-x)*u, y+(yy-y)*u-_ARCS[i]*4*u*(1-u), floor+(end_floor-floor)*u


def racket_swing(t: float, strokes: tuple[tuple[float, float], ...]) -> float:
    return sum(angle*(cue(t,contact+.13,.19)-.65*cue(t,contact-.29,.22))
               for contact, angle in strokes)


def rally(stage: Stage, t: float) -> None:
    separate(stage, "tennis", BALL, (0, 27))
    near_racket = separate(stage, "tennis-near", RACKET, (-72, 0), blend=True)
    far_racket = separate(stage, "tennis-far", RETURN_ARM, (51, 0), blend=True)
    drive = racket_swing(t, ((1.30,29), (3.72,-24), (5.78,24), (8.26,35)))
    counter = racket_swing(t, ((2.52,-30), (4.62,18), (6.96,-32)))
    react = ease(9.25,9.75,t)
    flex(stage, (116,192), (83,120), 5*sin(t*2.85)+drive*.39, 3*sin(t*4.5)-abs(drive)*.25)
    flex(stage, (394,115), (64,33), -7*sin(t*3.1)+counter*.25, -3*sin(t*5.8)-abs(counter)*.31)
    flex(stage, (401,173), (65,31), 4*sin(t*3.1)-counter*.20, -2*sin(t*5.8))
    flex(stage, (42,118), (67,37), sin(t*5.2), 1.5*sin(t*6.7)-6*react*sin(t*6.7)**2)
    flex(stage, (236,118), (55,33), 1.8*sin(t*4.3), -5*react*sin(t*7.5+.8)**2)
    turn(stage, near_racket, (187, 258), drive)
    turn(stage, far_racket, (381, 119), counter)

    if t < 9.46:
        bx, by, ground = tennis_ball(t)
        altitude = max(0., ground-by)
        scale = .51+(ground-166)/237
        stage.oval(bx+altitude*.09, ground+1, 3.2+altitude*.017, 1.05, (87,41,32,105))
        if t >= 1.3:
            for i in range(5,0,-1):
                px, py, _ = tennis_ball(max(0.,t-.014*i))
                r = (2.9-.34*i)*scale
                stage.oval(px,py,r,r,(255,229,137,round(90*(1-i/6))))
        radius = 5.9*scale
        stage.oval(bx,by,radius,radius,(194,207,76,255),(111,133,69,238))
        stage.oval(bx-radius*.24,by-radius*.28,radius*.59,radius*.49,(235,243,140,244))
        stage.line(((bx-radius*.72,by-.2), (bx-radius*.42,by+radius*.38), (bx+radius*.23,by+radius*.49)),
                   (248,247,191,248), .88)

    for hit in (2.28,3.32,5.40,6.70,9.10):
        age = t-hit
        if 0 < age < .46:
            x, y, _ = tennis_ball(hit)
            for a, b, c, d in motes(107, 25):
                extent = 5+32*age
                stage.oval(x+(b-.27)*extent, y-35*c*age*(1-age), a*1.2, d,
                           (247,181,128,round(160*(1-age/.46))))
    # The line judge signals only after the final shot has landed.
    hand = (468-13*react, 117-9*react)
    stage.line(((473,120),hand), (226,174,111,243), 2.8)
    stage.polygon(((470,117),(475,117),(478,133),(470,133)), (240,231,193,250))
    stage.oval(473, 111, 3, 3.8, (181,117,77,255))
    stage.line(((469,109),(476,108),(479,109)), (241,222,166,255), 1.7)

_ACTION = {
    "abchalle": flight, "abende": ferry, "abfries": headland, "absurfer": offshore,
    "haitauch": shark, "oel": cleanup, "piranhas": caught_fish, "surfwm": regatta, "tennis": rally,
}


def render_action(image: Image.Image, name: str, progress: float) -> None:
    """Render a frame into the unzoomed painting. Progress runs from zero to one."""
    action = _ACTION.get(name)
    if action is not None:
        stage = Stage(image)
        action(stage, progress*duration(name))
        stage.flush()
