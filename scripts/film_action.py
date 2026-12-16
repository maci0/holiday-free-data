"""Foreground animation for the painted resort shorts."""
from collections.abc import Callable, Sequence
from functools import cache
from math import cos, exp, pi, sin, tau
from random import Random

from PIL import Image, ImageDraw, ImageFilter

from film_timing import duration

Point = tuple[float, float]
Color = tuple[int, int, int, int]


def ease(t: float) -> float:
    t = max(0., min(t, 1.))
    return t * t * (3. - 2. * t)


def pulse(t: float, center: float, width: float) -> float:
    return exp(-((t - center) / width) ** 2)


class Plate:
    def __init__(self, image: Image.Image) -> None:
        self.image = image
        self.layer = Image.new("RGBA", image.size)
        self.draw = ImageDraw.Draw(self.layer)
        self.width, self.height = image.size

    def point(self, p: Point) -> Point:
        return p[0] * self.width, p[1] * self.height

    def line(self, points: Sequence[Point], color: Color, width: float = .002) -> None:
        self.draw.line(tuple(map(self.point, points)), fill=color, width=max(1, round(width * self.height)),
                       joint="curve")

    def polygon(self, points: Sequence[Point], color: Color) -> None:
        self.draw.polygon(tuple(map(self.point, points)), fill=color)

    def oval(self, x: float, y: float, rx: float, ry: float, color: Color) -> None:
        self.draw.ellipse((*self.point((x - rx, y - ry)), *self.point((x + rx, y + ry))), fill=color)

    def finish(self, blur: float = 0.) -> None:
        layer = self.layer.filter(ImageFilter.GaussianBlur(blur * self.height)) if blur else self.layer
        self.image.paste(layer, (0, 0), layer)


@cache
def values(seed: int, count: int) -> tuple[tuple[float, float, float, float], ...]:
    rng = Random(seed)
    return tuple((rng.random(), rng.random(), rng.random(), rng.random()) for _ in range(count))


def paper(plate: Plate, x: float, y: float, width: float, height: float, angle: float, alpha: int = 255) -> None:
    c, s = cos(angle), sin(angle)

    def rotate(dx: float, dy: float) -> Point:
        return x + dx * c - dy * s, y + dx * s + dy * c

    corners = ((-.5, -.5), (.45, -.5), (.5, .48), (-.46, .5))
    plate.polygon([rotate(dx * width, dy * height) for dx, dy in corners], (235, 206, 155, alpha))
    plate.polygon([rotate(dx * width, dy * height) for dx, dy in ((-.45, -.45), (.4, -.46), (.46, .45), (.02, .22))],
                  (248, 227, 177, alpha))
    for row in range(4):
        dy = (-.29 + row * .155) * height
        plate.line([rotate(-.30 * width, dy), rotate((.29 - .06 * (row % 3)) * width, dy)],
                   (123, 92, 56, min(alpha, 173)), .0016)


def ember_fire(plate: Plate, x: float, y: float, t: float, scale: float) -> None:
    for index, (ox, speed, spread, tint) in enumerate(values(42, 23)):
        age = (t * (1.5 + 1.65 * speed) + ox) % 1.
        flame = sin(pi * age)
        cx = x + scale * (.017 * (ox - .5) + .012 * age * sin(5 * age + index))
        cy = y - scale * age * (.028 + .035 * speed)
        rx = scale * (.004 + .006 * spread) * flame
        ry = scale * (.010 + .012 * spread) * flame
        if rx > .0005:
            plate.oval(cx, cy, rx, ry, (250, round(112 + 106 * (1 - age)), round(21 + 75 * tint), round(126 * flame)))
    for ox, speed, spread, tint in values(76, 21):
        age = (2.5 * t + ox) % 1.
        cx = x + scale * (.081 * age * (spread - .4) + .011 * sin(age * 5 + ox * 6))
        cy = y - scale * (.013 + .11 * age * (.35 + .9 * speed))
        plate.oval(cx, cy, scale * .0019, scale * .0027, (255, round(111 + 110 * tint), 43, round(200 * (1 - age) ** 1.6)))


def reflection(plate: Plate, x: float, y: float, t: float, width: float, height: float, gain: float) -> None:
    for dx, dy, length, phase in values(51, 42):
        cx = x + width * (dx - .5) + .008 * sin(tau * (t + phase))
        cy = y + dy * height
        alpha = round(gain * (.26 + .74 * pulse((2 * t + phase) % 1., .5, .27)))
        plate.line([(cx, cy), (cx + length * width * .12, cy + .0018)], (255, 209, 118, alpha), .0025)


def ring(plate: Plate, x: float, y: float, radius: float, alpha: int, color: tuple[int, int, int]) -> None:
    for part, extent in ((.21, 1.48), (2.05, 3.19), (4.0, 5.78)):
        points = [(x + radius * cos(part + (extent - part) * i / 12),
                   y + .29 * radius * sin(part + (extent - part) * i / 12)) for i in range(13)]
        plate.line(points, (*color, alpha), .0023)


def tinted_light(image: Image.Image, x: float, y: float, radius: float, color: Color) -> None:
    light = Plate(image)
    light.oval(x, y, radius, radius * .8, color)
    light.finish(radius / 1.75)



def hold(t: float, start: float, peak: float, release: float, end: float) -> float:
    return ease((t - start) / (peak - start)) * (1 - ease((t - release) / (end - release)))


def bend_paint(plate: Plate, center: Point, radii: Point, dx: float, dy: float) -> None:
    """Move a painted feature with a smooth falloff into the surrounding brushwork."""
    if abs(dx) + abs(dy) < .0003:
        return
    cx, cy = plate.point(center)
    rx, ry = plate.point(radii)
    mx, my = plate.point((dx, dy))
    left, top = max(0, int(cx-rx)), max(0, int(cy-ry))
    right, bottom = min(plate.width, int(cx+rx)+1), min(plate.height, int(cy+ry)+1)
    if right <= left or bottom <= top:
        return
    margin = round(max(abs(mx), abs(my))) + 3
    bounds = (left-margin, top-margin, right+margin, bottom+margin)
    piece = plate.image.crop(bounds)

    def source(x: int, y: int) -> Point:
        weight = max(0., 1 - ((x-cx)/rx)**2 - ((y-cy)/ry)**2) ** 2
        return x - bounds[0] - mx * weight, y - bounds[1] - my * weight

    columns, rows = min(14, right-left), min(14, bottom-top)
    mesh = []
    for row in range(rows):
        y0 = top + (bottom-top) * row // rows
        y1 = top + (bottom-top) * (row+1) // rows
        for col in range(columns):
            x0 = left + (right-left) * col // columns
            x1 = left + (right-left) * (col+1) // columns
            quad = source(x0, y0) + source(x0, y1) + source(x1, y1) + source(x1, y0)
            mesh.append(((x0-left, y0-top, x1-left, y1-top), quad))
    moved = piece.transform((right-left, bottom-top), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC)
    plate.image.paste(moved, (left, top))


def airborne(plate: Plate, t: float, start: float, end: float, origin: Point, target: Point,
             count: int, scale: float, tint: Color) -> None:
    progress = (t-start) / (end-start)
    if not 0 < progress < 1:
        return
    for n in range(count):
        lag = .09 * n
        age = ease((progress-lag) / (1-lag))
        x = origin[0] + (target[0]-origin[0]) * age - .019 * n
        y = origin[1] + (target[1]-origin[1]) * age + .026 * (n % 2) + .008 * sin(t*2+n)
        wing = scale * (.004 + .012 * sin(t * 16 + n * 2.4))
        plate.line([(x-.014*scale, y-wing), (x, y), (x+.012*scale, y-wing*.81)], tint, .0024*scale)


def lace_glints(plate: Plate, x: float, y: float, width: float, height: float,
                t: float, strength: float, seed: int) -> None:
    for ox, oy, size, delay in values(seed, 42):
        f = (.57 * t + delay) % 1.
        light = strength * pulse(f, .50, .14)
        px = x + width * (ox - .5) + .003 * sin(t + oy*tau)
        py = y + height * oy
        plate.line([(px, py), (px + width * .044 * size, py+.0009)],
                   (246, 219, 153, round(light)), .0015 + size * .0011)

def clock(plate: Plate, t: float) -> None:
    x, y = .892, .167
    plate.oval(x, y, .076, .117, (94, 55, 34, 255))
    plate.oval(x, y, .0705, .109, (182, 129, 72, 255))
    plate.oval(x, y, .0655, .101, (218, 174, 115, 255))
    plate.oval(x - .004, y - .007, .060, .094, (232, 190, 132, 255))
    for n in range(60):
        a = tau * n / 60
        outer = (x + .058 * sin(a), y - .089 * cos(a))
        inner = (.049, .075) if n % 5 == 0 else (.055, .084)
        plate.line([outer, (x + inner[0] * sin(a), y - inner[1] * cos(a))],
                   (75, 50, 32, 211), .005 if n % 5 == 0 else .002)
    for angle, length, width in ((-.55, .054, .007), (.81, .075, .0045), (tau * (.57 + t / 60), .084, .0022)):
        plate.line([(x, y), (x + .655 * length * sin(angle), y - length * cos(angle))],
                   (70, 43, 28, 255), width)
    plate.oval(x, y, .006, .0085, (128, 75, 39, 255))



def abhurry(plate: Plate, t: float) -> None:
    glance = hold(t, 1.1, 2.3, 3.7, 4.7) - .45 * hold(t, 5.3, 6.2, 6.6, 7.6)
    bend_paint(plate, (.403, .346), (.138, .247), .009 * glance, .030 * glance)
    lift = hold(t, 2., 2.7, 4.4, 5.5)
    fold = hold(t, 5.1, 5.6, 7.1, 8.2)
    dx = -.018 * lift + .045 * fold
    dy = .016 * lift * sin(t*8) + .016 * fold
    bend_paint(plate, (.555, .69), (.247, .204), dx, dy)
    bend_paint(plate, (.714, .744), (.128, .118), .042 * hold(t, 5.6, 6.3, 6.5, 7.3), -.004)
    clock(plate, t)
    bell = pulse(t, 6.5, .14)
    if bell > .025:
        plate.line([(.825, .814), (.858, .804), (.885, .819)], (255, 221, 128, round(190*bell)), .005)
        ring(plate, .870, .823, .053 + .020 * (t - 6.4), round(122*bell), (250, 224, 175))
    lace_glints(plate, .658, .439, .10, .13, t, 82, 110)



def abgeld(plate: Plate, t: float) -> None:
    drawer = hold(t, 1.8, 2.25, 6.9, 7.8)
    bend_paint(plate, (.426, .77), (.196, .191), .033 * drawer, .027 * drawer)
    for dx, dy, size, delay in values(173, 16):
        x, y = .533 + .227 * (dx-.5), .39 + .32*dy
        glint = pulse((t*.71+delay)%1., .52, .10)
        plate.oval(x, y, .001 + .003*size, .003*size, (255, 234, 154, round(183*glint)))
    page = hold(t, 8.7, 9.25, 9.45, 10.3)
    if page > .001:
        paper(plate, .708 - .029 * page, .575 - .060 * sin(pi * page), .169 * (.24 + .76 * abs(1-2*page)),
              .116 + .021 * page, -.47 + .72*page, 249)
    note = ease((t - 11.65) / .65)
    if note > 0.:
        paper(plate, .86 - .154 * note, .765 - .096 * note, .091, .042, -.42 + .28*note, 240)
    for i, (ox, oy, scale, spin) in enumerate(values(8, 9)):
        age = (t - 4.75 - i * .085) / (.55 + spin * .40)
        if age > 0.:
            dt = min(age, 1.)
            x = .358 + (.071 + .10 * ox) * dt - .022 * drawer
            y = .694 + .083 * dt - (.035 + .115 * oy) * sin(pi * dt)
            radius = .004 + .005 * scale
            depth = .23 + .53 * abs(cos((5.4 + spin) * pi * age)) if age < 1. else .34
            plate.oval(x+.003, y+.012, radius*1.15, radius*.37, (53, 30, 20, 134))
            plate.oval(x, y+.003, radius, radius*depth, (158, 88, 29, 255))
            plate.oval(x, y, radius*.92, radius*depth, (239, 177, 57, 255))
            plate.oval(x-radius*.20, y-.001, radius*.52, radius*depth*.63, (253, 218, 107, 255))
    lace_glints(plate, .655, .36, .44, .145, t, 112, 18)


def prepare_plate(image: Image.Image, name: str) -> None:
    width, height = image.size
    if name == "abprwund":
        # Replace the parked aircraft with nearby paint before the timed flyover.
        left, top, right, bottom = (round(.842*width), round(.096*height),
                                    round(.965*width), round(.164*height))
        sky = image.crop((left, top + round(.074*height), right, bottom + round(.074*height)))
        mask = Image.new("L", sky.size)
        ImageDraw.Draw(mask).ellipse((2, 2, sky.width-3, sky.height-3), fill=255)
        image.paste(sky, (left, top), mask.filter(ImageFilter.GaussianBlur(height*.006)))
    if name != "abking":
        return

    # Keep the palm silhouettes and palace, then restore the sky between them.
    sky = Image.new("L", image.size)
    horizon = ((.373, -.05), (.832, -.05), (.833, .067), (.800, .111),
               (.768, .154), (.786, .186), (.844, .145), (.907, .203), (.898, .258),
               (.962, .283), (.943, .407), (.876, .391), (.825, .376), (.792, .347),
               (.781, .292), (.730, .284), (.701, .278), (.679, .235), (.666, .180),
               (.639, .178), (.611, .225), (.574, .267), (.520, .271), (.513, .355),
               (.478, .344), (.426, .326), (.387, .327), (.342, .311), (.299, .269),
               (.290, .227), (.305, .183), (.318, .134), (.327, .096), (.369, .061))
    ImageDraw.Draw(sky).polygon([(x*width, y*height) for x, y in horizon], fill=255)
    sky = sky.filter(ImageFilter.GaussianBlur(height*.016))

    night = Image.new("RGB", (1, height))
    night.putdata([(round(11+48*y/height), round(22+47*y/height), round(63+87*y/height))
                   for y in range(height)])
    night = night.resize(image.size)
    old_cloud = image.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(height*.020))
    night = Image.blend(night, old_cloud, .25)
    image.paste(night, (0, 0), sky)


def fireworks(plate: Plate, t: float) -> None:
    gaze = hold(t, 1.2, 2.7, 3.1, 4.2) + .65*hold(t, 6.7, 7.8, 8.3, 9.7)
    bend_paint(plate, (.202, .285), (.112, .163), .012*gaze, -.023*gaze)
    gust = (.004 + .024*hold(t, 8.9, 10.2, 11.9, 13.1)) * sin(t*4.9)
    bend_paint(plate, (.200, .455), (.148, .173), gust, -.34*gust)
    lace_glints(plate, .690, .567, .51, .393, t, 110, 78)
    for index, (start, cx, cy, radius, rgb) in enumerate((
        (2.6, .54, .16, .149, (255, 179, 71)), (5.2, .75, .19, .120, (141, 226, 245)),
        (7.7, .61, .26, .108, (255, 106, 79)), (10.8, .84, .13, .132, (255, 216, 120)),
        (11.4, .48, .12, .133, (251, 185, 93)), (12.2, .70, .24, .143, (247, 145, 157)),
    )):
        if start - 1.2 < t < start:
            up = ease((t - start + 1.2) / 1.2)
            y = cy + (.57 - cy) * (1 - up)
            plate.line([(cx - .01 * (1 - up), min(.61, y + .11)), (cx, y)], (255, 168, 65, 197), .003)
            plate.oval(cx, y, .005, .007, (255, 235, 171, 233))
        age = (t - start) / 2.05
        if not 0. < age < 1.:
            continue
        if age < .31:
            tinted_light(plate.image, cx, cy, radius * .79, (*rgb, round(206 * (1 - age / .31))))
        for a, length, shimmer, drop in values(218 + index, 70):
            angle = tau * a
            move = radius * (.55 + .5 * length)
            outer = move * (1 - exp(-3.7 * age))
            inner = outer * (.41 + .48 * age)
            x = cx + cos(angle) * outer
            y = cy + 1.23 * outer * sin(angle) + .105 * age * age
            trail_x = cx + cos(angle) * inner
            trail_y = cy + 1.23 * inner * sin(angle) + .092 * age * age
            alpha = round(230 * (1 - age) ** .74 * (.56 + .44 * sin(17 * age + shimmer * 5) ** 2))
            plate.line([(trail_x, trail_y), (x, y)], (*rgb, alpha), .0018 + .0014 * drop)
            plate.oval(x, y, .002, .003, (255, 223, 185, min(244, round(alpha*1.23))))
        reflection(plate, cx, .57, t, .13 + age * .13, .343, 120 * (1 - age))



def abcamper(plate: Plate, t: float) -> None:
    fire = .25 + .75 * ease((t - 2.1) / .45)
    glow = fire * (.72 + .28 * sin(tau * 3.6 * t) ** 2)
    tinted_light(plate.image, .493, .790, .15, (255, 154, 65, round(107 * glow)))
    lantern = (.490, .778)
    plate.oval(*lantern, .014, .029, (255, 189, 88, round(162 * glow)))
    plate.oval(.489, .783, .008, .020, (255, 237, 169, round(217 * glow)))
    drifting_vapor(plate, .505, .731, t, 16, (246, 200, 144), round(39 * fire), .16)
    ember_fire(plate, .666, .468, t, .66 + .18 * pulse(t, 11.7, 1.))
    look = hold(t, 3., 4.2, 4.7, 5.6) - .66 * hold(t, 7.6, 8.7, 10.1, 11.)
    bend_paint(plate, (.380, .483), (.112, .179), .017*look, .016*look)
    answer = hold(t, 4.5, 5.1, 5.4, 6.3)
    bend_paint(plate, (.566, .555), (.110, .152), -.014*answer, -.020*answer)
    wave = hold(t, 5.9, 6.4, 7.1, 8.)
    bend_paint(plate, (.729, .649), (.104, .132), .014*wave, -.026*wave*(.8+.2*sin(t*8)))
    lace_glints(plate, .804, .358, .302, .168, t, 114, 32)
    airborne(plate, t, 8., 11.8, (.681, .383), (.99, .282), 3, .47, (117, 70, 54, 220))



def coffee(plate: Plate, t: float) -> None:
    lean = hold(t, .7, 1.8, 2.6, 3.9)
    bend_paint(plate, (.813, .635), (.181, .180), -.023*lean, .017*lean)
    bend_paint(plate, (.849, .287), (.158, .176), -.012*lean, .027*lean)
    serve = hold(t, 3.4, 4.2, 5.85, 6.5)
    if serve > .015:
        x = .779 - .029 * serve
        y = .65 - .058 * serve
        plate.oval(x+.012, y-.018, .019, .031, (148, 104, 61, round(235*serve)))
        plate.oval(x+.013, y-.019, .012, .022, (223, 182, 124, round(218*serve)))
        plate.oval(x-.005, y, .026, .039, (104, 72, 49, round(255*serve)))
        plate.oval(x-.009, y-.007, .021, .034, (162, 132, 90, round(255*serve)))
        plate.oval(x-.014, y-.019, .013, .026, (213, 182, 129, round(249*serve)))
        plate.line([(x-.016, y-.012), (x-.041, y+.010), (x-.047, y+.022)],
                   (206, 173, 119, round(250*serve)), .012)
        stream = hold(t, 4., 4.23, 5.8, 6.05)
        if stream > 0.:
            plate.line([(x-.046, y+.022), (.686+.003*sin(t*21), .663), (.679, .723)],
                       (109, 58, 33, round(235*stream)), .005)
            plate.line([(x-.046, y+.022), (.679, .723)],
                       (223, 161, 81, round(140*stream)), .002)
            ring(plate, .679, .723, .005+.009*sin(t*24)**2, round(176*stream), (217, 166, 80))
    toast = hold(t, 7.1, 8.38, 8.45, 9.7)
    bend_paint(plate, (.611, .491), (.112, .197), -.011*toast, -.012*toast)
    bend_paint(plate, (.354, .479), (.125, .170), .012*toast, .018*toast)
    if toast > .012:
        for direction in (-1, 1):
            x = .549 + direction * (.058 - .046*toast)
            y = .659 - .097*toast + .011*direction
            toast_glass(plate, x, y, -.15*direction*toast, .5, .52, round(255*ease(toast*4)))
    drifting_vapor(plate, .678, .724, t, 14, (242, 225, 184), round(83*ease((t-4.2)/.9)), .145)
    lace_glints(plate, .553, .356, .44, .116, t, 103, 13)


def drifting_vapor(plate: Plate, x: float, y: float, t: float, seed: int,
                    color: tuple[int, int, int], strength: int, spread: float) -> None:
    for ox, drift, size, speed in values(seed, 23):
        age = (t * (1.1 + .9 * speed) + ox) % 1.
        cx = x + spread * age * (drift - .16) + spread * .22 * sin(tau * age + drift)
        cy = y - age * spread * (.55 + .55 * speed)
        radius = spread * (.022 + .070 * age) * (.58 + size)
        plate.oval(cx, cy, radius * 1.56, radius, (*color, round(strength * sin(pi * age) ** 1.6)))


def toast_glass(plate: Plate, x: float, y: float, tilt: float, richness: float,
                scale: float = 1., opacity: int = 255) -> None:
    def transform(dx: float, dy: float) -> Point:
        return x + scale*(dx*cos(tilt)-dy*sin(tilt)), y + scale*(dx*sin(tilt)+dy*cos(tilt))

    shape = ((-.013, -.052), (.012, -.052), (.010, -.017), (.006, .004),
             (.002, .012), (.002, .056), (.015, .059), (-.013, .059),
             (-.002, .055), (-.002, .012), (-.007, .004), (-.011, -.017))
    plate.polygon([transform(dx, dy) for dx, dy in shape], (201, 176, 133, min(opacity, 171)))
    plate.polygon([transform(dx, dy) for dx, dy in ((-.011, -.030), (.011, -.030), (.008, -.010),
                                                  (.002, .009), (-.004, .004), (-.009, -.011))],
                  (round(185 + 46 * richness), 148, 69, min(opacity, 204)))
    plate.line([transform(-.010, -.049), transform(-.007, -.010), transform(-.002, .011), transform(-.002, .054)],
               (250, 229, 181, min(opacity, 232)), .002)
    plate.line([transform(dx, dy) for dx, dy in ((-.012, -.052), (.012, -.052), (.008, -.010), (.002, .010))],
               (247, 223, 178, min(opacity, 217)), .0025)



def abluxus(plate: Plate, t: float) -> None:
    touch = hold(t, 3., 6.1, 6.3, 7.5)
    sip = hold(t, 7.5, 8.4, 8.8, 10.1)
    salute = hold(t, 11.2, 12.4, 13.2, 14.9)
    bend_paint(plate, (.699, .540), (.149, .183), -.017*touch - .008*sip, -.015*touch + .012*sip)
    bend_paint(plate, (.305, .547), (.134, .152), .018*touch + .010*salute, -.010*salute)
    bend_paint(plate, (.497, .600), (.152, .139), .027*touch, -.035*touch)
    lace_glints(plate, .508, .475, .57, .125, t, 119, 23)
    for side in (-1, 1):
        x = .521 + side * (.050 - .038*touch + .024*sip)
        y = .633 - .074*touch - .057*sip - .055*salute + .009*side
        motion = max(touch, sip, salute)
        if motion > .005:
            toast_glass(plate, x, y, -.26*side*touch + .34*side*sip, .5-.3*side, .83,
                        round(248*ease(motion*3)))
    clink = pulse(t, 6.1, .13)
    if clink > .01:
        plate.line([(.522, .501), (.523, .528)], (255, 233, 167, round(221*clink)), .002)
        plate.line([(.514, .515), (.534, .511)], (255, 233, 167, round(221*clink)), .002)



def abprwund(plate: Plate, t: float) -> None:
    speech = (hold(t, 1.8, 2.3, 5.8, 6.2) + hold(t, 7.8, 8.3, 11.7, 12.1)
              + hold(t, 14.8, 15.4, 17.8, 18.4))
    turn = hold(t, 1.05, 2., 5.65, 6.55) + .48*hold(t, 7.4, 8.5, 11.2, 12.55)
    flyover = (t-11.75)/3.65
    if 0 < flyover < 1:
        x = .572 + .495*flyover
        y = .181 - .055*flyover
        scale = .53+.47*flyover
        plate.polygon([(x-.037*scale, y-.014*scale), (x-.008*scale, y-.010*scale),
                       (x+.038*scale, y+.017*scale), (x+.004*scale, y+.011*scale)],
                      (224, 207, 171, 255))
        plate.line([(x-.021*scale, y+.023*scale), (x+.029*scale, y+.005*scale)],
                   (245, 222, 176, 247), .006)
        plate.line([(x-.012*scale, y+.036*scale), (x+.027*scale, y+.022*scale)],
                   (83, 106, 105, 230), .0033)
        plate.line([(x+.011*scale, y+.014*scale), (x+.015*scale, y+.026*scale)],
                   (160, 110, 75, 211), .0029)
    bend_paint(plate, (.471, .352), (.203, .264), .017*turn, -.025*turn)
    syllable = speech * (.29 + .71*sin(14.1*t + .8*sin(4*t))**2)
    bend_paint(plate, (.525+.007*turn, .425-.014*turn), (.086, .084), .002*syllable, .014*syllable)
    for at in (1.1, 4.8, 7.0, 11.1, 13.6, 17.3, 20.4):
        blink = pulse(t, at, .067)
        if blink > .02:
            bend_paint(plate, (.483+.010*turn, .334-.017*turn), (.084, .081), 0., -.016*blink)
    settle = hold(t, 19.0, 19.8, 21.5, 22.9)
    bend_paint(plate, (.851, .907), (.134, .102), -.018*settle, .010*settle)
    gain = (1 - ease((t-19.55)/.85)) * (.21 + .79*speech)
    tinted_light(plate.image, .865, .921, .115, (255, 143, 65, round(91*gain)))
    for i in range(10):
        x = .764 + i * .0124
        y = .898 - i * .0031
        strength = gain * (.15 + .85*sin(tau*(2.02*t + .63*i))**2) * (1 - i*.069)
        plate.polygon([(x, y), (x+.0065, y-.001), (x+.0095, y+.014), (x+.0029, y+.015)],
                      (248, round(106+99*strength), 39, round(219*strength)))
    for i in range(7):
        y = .475 + i*.022
        strength = pulse((2.4*t + i*.15)%1., .5, .30)
        plate.line([(.621-i*.003, y), (.667-i*.004, y+.007)], (249, 225, 175, round(85*strength)), .0021)
    plate.oval(.947, .891, .0055, .0075, (252, 106, 57, round(213*gain)))
    lace_glints(plate, .779, .431, .35, .151, t, 97, 94)


def dragonfly(plate: Plate, x: float, y: float, t: float, speed: float, scale: float) -> None:
    a = 13 * pi * t + speed
    for side in (-1, 1):
        for lower in (-1, 1):
            extent = scale * (.014 + .020 * abs(sin(a + .55 * lower)))
            root = y + lower * .002 * scale
            tip = (x + side * extent, root - scale * (.005 + .012 * cos(a + .7 * lower)))
            plate.polygon([(x, root), tip, (tip[0] - .006 * side * scale, tip[1] + .008 * scale)],
                          (195, 212, 179, 176))
            plate.line([(x, root), tip], (221, 234, 201, 181), .0019)
    plate.line([(x - .003 * scale, y - .009 * scale), (x + .007 * scale, y + .018 * scale)], (26, 79, 56, 242), .0039)
    plate.oval(x - .003 * scale, y - .009 * scale, .003 * scale, .004 * scale, (198, 142, 48, 237))


def aboeko(plate: Plate, t: float) -> None:
    hover = hold(t, 1.1, 2.3, 3.7, 5.05)
    if hover > 0.:
        land = hold(t, 2.65, 3.04, 3.9, 4.44)
        x = .92 - .25 * ease((t - 1.1) / 1.8) - .18 * ease((t - 4.05) / 1.05)
        y = .72 - .098*hover + .102*land + .018*(1-land)*sin(t*9)
        dragonfly(plate, x, y, t*(1-.90*land), .7, .93)
    if 8.2 < t < 9.8:
        age = (t-8.2) / 1.6
        dragonfly(plate, .96-.51*age, .81-.081*sin(pi*age), t, 2., .63)
    airborne(plate, t, 8.9, 12.2, (.54, .205), (1.10, .149), 4, .62, (93, 112, 78, 220))
    wind = sin(t*2.5) * (1 + 1.4*pulse(t, 8.1, 1.3))
    bend_paint(plate, (.180, .145), (.185, .138), .011*wind, .009*wind)
    for i, (x, y) in enumerate(((.69, .64), (.79, .75), (.902, .79))):
        progress = (t * 1.32 + .38 * i) % 1.
        ring(plate, x, y, .007 + .07 * progress, round(109 * sin(pi * progress)), (213, 225, 166))
    lace_glints(plate, .738, .531, .50, .343, t, 94, 61)
    splash = (t - 6.27) / 1.27
    if 0 < splash < 1:
        ring(plate, .823, .750, .016+.11*splash, round(211*(1-splash)), (215, 229, 190))
        for dx, dy, size, tint in values(107, 14):
            x = .823 + (.14*(dx-.50))*splash
            y = .750 - .28*dy*splash*(1-splash)
            plate.oval(x, y, .0018*size, .0038*size, (228, 240, 202, round(221*(1-splash)*tint)))
    jump = (t - 5.68) / .61
    if 0. < jump < 1.:
        x, y = .752 + .107 * jump, .751 - .078 * sin(pi * jump)
        angle = -.81 + 1.63 * jump

        def turn(dx: float, dy: float) -> Point:
            return x + dx * cos(angle) - dy * sin(angle), y + dx * sin(angle) + dy * cos(angle)

        plate.polygon([turn(dx, dy) for dx, dy in (
            (-.025, 0.), (-.037, -.012), (-.035, .012), (-.024, .004), (-.008, .012),
            (.013, .009), (.026, .002), (.012, -.009), (-.009, -.009),
        )], (63, 119, 118, 236))
        plate.line([turn(-.021, .002), turn(-.002, .006), turn(.015, .006), turn(.025, .002)],
                   (226, 223, 171, 243), .005)
        mx, my = turn(.015, -.002)
        plate.oval(mx, my, .0026, .0032, (16, 57, 54, 239))
        for dx, dy, scale, phase in values(104, 15):
            px = x + jump * .10 * (dx - .64)
            py = y - .044 * dy * sin(pi * jump) + jump * jump * .041
            plate.oval(px, py, .0025 * scale, .0032 * scale,
                       (230, 238, 192, round(191 * (1 - jump) * phase)))


def rainfall(plate: Plate, t: float) -> None:
    for x, y, speed, strength in values(19, 147):
        cy = (y + t * (.67 + .61 * speed)) % 1.
        cx = (x - .195 * t + .10 * cy) % 1.
        plate.line([(cx, cy), (cx - .006, cy + .015 + .032 * speed)],
                   (183, 204, 210, round(20 + 105 * strength)), .0017)
    for x, offset, depth, strength in values(292, 18):
        phase = (t * 5.8 + offset) % 1.
        ring(plate, x, .84 + .14 * depth, .003 + phase * (.017 + .020 * depth),
             round(122 * (1 - phase) * strength), (204, 210, 194))



def abpleite(plate: Plate, t: float) -> None:
    gloom = .27 + .34*hold(t, 4.5, 6.6, 8.3, 10.2)
    rainfall(plate, t*1.55)
    lightning = max(pulse(t, 8.20, .050), .53*pulse(t, 8.37, .083))
    if lightning > .016:
        tinted_light(plate.image, .23, .30, .64, (200, 213, 240, round(146*lightning)))
        plate.line([(.331, .0), (.306, .074), (.333, .095), (.286, .192), (.299, .19), (.265, .26)],
                   (221, 218, 251, round(189*lightning)), .0016)
    lower = hold(t, 9.7, 11.0, 12.2, 13.8)
    breath = .004 * sin(t*2.7)
    bend_paint(plate, (.634, .239), (.103, .142), -.010*lower, .033*lower + breath)
    bend_paint(plate, (.570, .403), (.156, .167), .014*lower, .049*lower)
    for i, start in enumerate((3.2, 4.8, 5.55, 6.2)):
        dx, dy, size, drift = values(61, 4)[i]
        fall = (t-start) / (1.2 + .55*dx)
        if 0 < fall < 1:
            x = .552 - (.22 + .10*drift)*fall
            y = .445 - .128*sin(pi*fall) + (.47+.078*dy)*fall**2
            width = (.038+.030*size)*(.48+.52*abs(cos(t*9)))
            paper(plate, x, y, width, .049+.019*size, -.49 + 5*fall*(i%2-.5), round(233*(1-.6*fall**6)))
    lace_glints(plate, .183, .655, .32, .331, t, 104+73*gloom, 83)


def abrente(plate: Plate, t: float) -> None:
    rest = hold(t, 6.7, 9.4, 11.7, 13.) + .53*hold(t, 14.5, 15.7, 17.7, 18.5)
    chest = .006*sin(tau*.23*t)
    bend_paint(plate, (.349, .307), (.142, .197), -.017*rest, .027*rest + chest)
    bend_paint(plate, (.399, .528), (.181, .191), .007*sin(tau*.23*t), -.011*rest + chest)
    sail = .013*sin(tau*.64*t) + .008*ease(t/7)
    bend_paint(plate, (.909, .428), (.082, .17), sail, -.31*sail)
    airborne(plate, t, 1.45, 6.25, (.657, .313), (1.11, .191), 3, .66, (143, 104, 72, 223))
    airborne(plate, t, 13.25, 17.6, (.73, .33), (1.08, .267), 2, .48, (119, 107, 73, 203))
    clink = hold(t, 12.9, 13.5, 14.8, 15.65)
    bend_paint(plate, (.149, .738), (.067, .095), .015*clink, -.009*clink)
    for n, (side, wide, speed, _) in enumerate(values(43, 11)):
        phase = (t * (.62 + .55*speed) + side) % 1.
        x = .149 + wide*.010 + side*.004 + .013*clink
        y = .794 - .070*phase - .009*clink
        plate.oval(x, y, .0020*(1-.5*phase), .0037, (251, 196, 88, round(151*sin(pi*phase))))
    lace_glints(plate, .779, .473, .40, .20, t, 133, 61)


def confetti(plate: Plate, t: float, x: float, y: float, seed: int, total: int) -> None:
    colors = ((236, 105, 123), (248, 208, 104), (255, 229, 183), (191, 104, 106), (126, 189, 152))
    for index, (start, drift, shape, twist) in enumerate(values(seed, total)):
        age = (t - start * .53) / (.50 + .44 * shape)
        if not 0. < age < 1.:
            continue
        cx = x + (drift - .54) * (.25 + .34 * age) + .019 * sin(tau * age + twist)
        cy = y - .16 * sin(pi * age / 1.2) + age**2 * (.21 + .35 * twist)
        length = .004 + .011 * shape
        z = (3 + 4 * drift) * pi * age
        width = (.002 + .004 * twist) * (.35 + .65 * abs(sin(z)))
        color = colors[index % len(colors)]
        plate.polygon([(cx, cy), (cx + length * cos(z), cy + length * sin(z)),
                       (cx + width, cy + width)], (*color, round(231 * (1 - .75 * age**3))))



def ableute(plate: Plate, t: float) -> None:
    fasten = hold(t, 1.8, 3.2, 4.7, 5.6)
    point = hold(t, 6.7, 7.5, 8.8, 9.6)
    dance = hold(t, 9.0, 9.8, 13.1, 14.4)*sin(tau*(1.08*t+.07*sin(t*2)))
    bend_paint(plate, (.433, .382), (.188, .202), .018*fasten+.014*dance, -.027*fasten-.011*abs(dance))
    bend_paint(plate, (.578, .391), (.149, .137), -.027*fasten+.023*point, -.021*fasten-.050*point)
    bend_paint(plate, (.752, .278), (.115, .161), -.012*fasten + .011*dance, -.017*point)
    if t >= 9.02:
        confetti(plate, (t-9.02)/1.70, .46, .321, 43, 46)
    if t >= 11.55:
        confetti(plate, (t-11.55)/2.11, .65, .274, 57, 59)
    lace_glints(plate, .153, .448, .294, .413, t, 156, 90)
    for x, y, size, start in values(67, 21):
        f = pulse((t*.48+start)%1., .5, .16)
        y = .244+.11*y+.099*(1-x)**2
        x = .58+.39*x
        plate.oval(x, y, .0021*size, .0035*size, (250, 217, 119, round(f*152)))


def rat(plate: Plate, x: float, y: float, scale: float, phase: float, heading: int) -> None:
    def pose(dx: float, dy: float) -> Point:
        return x + dx * scale * heading, y + dy * scale

    cx, cy = pose(0., .005)
    plate.oval(cx, cy, .055 * scale, .011 * scale, (34, 27, 23, 74))
    for i in (1, -1):
        step = sin(phase + i * 1.8)
        root = pose(i * .024, -.020)
        foot = pose(i * .024 + step * .019, -.001 - max(0., step) * .011)
        plate.line([root, foot, (foot[0] + .010 * scale * heading, foot[1])], (90, 58, 42, 255), .0054 * scale)
    trail = [pose(-.034 - f * .065, -.021 + .017 * sin(pi * f) + .006 * f * sin(phase - 3 * f))
             for f in (i / 15 for i in range(16))]
    plate.line(trail, (95, 57, 49, 227), .0055 * scale)
    plate.line(trail[2:], (176, 118, 98, 208), .0025 * scale)
    for dx, dy, rx, ry, color in (
        (-.015, -.033, .036, .027, (101, 67, 48, 255)),
        (-.024, -.041, .026, .021, (146, 105, 68, 255)),
        (.017, -.040, .023, .019, (124, 87, 61, 255)),
        (.039, -.041, .017, .016, (156, 113, 79, 255)),
        (.052, -.034, .014, .009, (167, 118, 88, 255)),
        (.025, -.053, .010, .011, (167, 104, 82, 255)),
        (.025, -.054, .006, .007, (218, 139, 106, 255)),
        (.044, -.045, .0038, .0043, (38, 29, 24, 255)),
        (.046, -.046, .0012, .0013, (219, 198, 150, 255)),
        (.065, -.034, .0035, .004, (104, 64, 55, 255)),
    ):
        cx, cy = pose(dx, dy)
        plate.oval(cx, cy, rx * scale, ry * scale, color)
    for ox, oy, size, shade in values(139, 50):
        bx = (ox - .5) * .080
        by = -.029 - oy * .024
        plate.line([pose(bx, by), pose(bx + .008 * size, by - .004 * oy)],
                   (160 + round(39 * shade), 116 + round(48 * shade), 81 + round(27 * shade), 136), .0017 * scale)
    for i in range(4):
        plate.line([pose(.057, -.034), pose(.076 + .006 * sin(phase), -.025 - i * .0046)],
                   (220, 193, 149, 200), .0011 * scale)


def bottle(plate: Plate, x: float, y: float, tilt: float, shade: bool) -> None:
    def turn(dx: float, dy: float) -> Point:
        return x + dx * cos(tilt) - dy * sin(tilt), y + dx * sin(tilt) + dy * cos(tilt)

    color = (92, 82, 47, 255) if shade else (116, 68, 42, 255)
    shape = ((-.006, -.069), (.006, -.069), (.007, -.043), (.013, -.028), (.014, .028), (.010, .035),
             (-.011, .035), (-.015, .026), (-.013, -.027), (-.006, -.044))
    plate.polygon([turn(dx, dy) for dx, dy in shape], color)
    plate.polygon([turn(dx, dy) for dx, dy in ((-.013, -.010), (.014, -.010), (.014, .013), (-.013, .014))],
                  (239, 211, 157, 255))
    plate.line([turn(-.005, -.065), turn(-.006, -.034), turn(-.010, -.018), turn(-.010, .022)],
               (209, 153, 84, 207), .004)
    plate.line([turn(-.007, -.070), turn(.006, -.070)], (183, 144, 79, 255), .005)


ACTIONS: dict[str, Callable[[Plate, float], None]] = {
    "abbbonly": coffee, "abcamper": abcamper, "abgeld": abgeld, "abhurry": abhurry,
    "abking": fireworks, "ableute": ableute, "abluxus": abluxus, "aboeko": aboeko,
    "abpleite": abpleite, "abprwund": abprwund, "abrente": abrente,
}


def render_action(image: Image.Image, name: str, progress: float) -> None:
    plate = Plate(image)
    if name in ACTIONS:
        ACTIONS[name](plate, progress * duration(name))
    else:
        from film_incidents import render_incident

        render_incident(plate, name, progress)
    plate.finish()
