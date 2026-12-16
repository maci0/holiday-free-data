"""Foreground animation for the painted resort shorts."""
from collections.abc import Callable, Sequence
from functools import cache
from math import cos, exp, pi, sin, tau
from random import Random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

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
    for angle, length, width in ((-.55, .054, .007), (.81, .075, .0045), (tau * (.57 + .11 * t), .084, .0022)):
        plate.line([(x, y), (x + .655 * length * sin(angle), y - length * cos(angle))],
                   (70, 43, 28, 255), width)
    plate.oval(x, y, .006, .0085, (128, 75, 39, 255))


def abhurry(plate: Plate, t: float) -> None:
    clock(plate, t)
    width = .115 + .052 * sin(pi * ease((t - .12) / .7))
    page = ease((t - .37) / .48)
    paper(plate, .679 + .015 * page, .774 - .025 * sin(pi * page), width, .082 + .041 * page,
          -.32 + .39 * page, 222)
    plate.line([(.563, .836), (.614, .828), (.664, .834)], (107, 55, 38, 131), .004)


def abgeld(plate: Plate, t: float) -> None:
    feed = ease((t - .11) / .31)
    paper(plate, .524 + .011 * feed, .675 + .039 * feed, .064, .018 + .074 * feed, -.24 + .19 * feed)
    for i, (ox, oy, scale, spin) in enumerate(values(8, 9)):
        age = (t - .21 - i * .037) / (.41 + spin * .20)
        if age > 0.:
            dt = min(age, 1.)
            x = .319 + (.07 + .14 * ox) * dt
            y = .731 + .082 * dt - (.04 + .13 * oy) * sin(pi * dt)
            radius = .008 + .006 * scale
            depth = .18 + .52 * abs(cos((5.4 + spin) * pi * age)) if age < 1. else .34
            plate.oval(x + .003, y + .012, radius * 1.15, radius * .37, (53, 30, 20, 84))
            plate.oval(x, y + .003, radius, radius * depth, (158, 88, 29, 255))
            plate.oval(x, y, radius * .92, radius * depth, (239, 177, 57, 255))
            plate.oval(x - radius * .20, y - .001, radius * .52, radius * depth * .63, (253, 218, 107, 255))


def prepare_plate(image: Image.Image, name: str) -> None:
    if name != "abking":
        return
    # Suppress the bright sparks painted into the skyline so new bursts can light it.
    red, _, blue = image.split()
    warm = ImageChops.subtract(red, blue).point(lambda value: round(219 * ease((value - 15) / 72)))
    sky = Image.new("L", image.size)
    width, height = image.size
    horizon = ((.263, 0.), (.958, 0.), (.963, .280), (.861, .316), (.763, .283),
               (.667, .301), (.590, .312), (.492, .289), (.392, .301), (.286, .253))
    ImageDraw.Draw(sky).polygon([(x * width, y * height) for x, y in horizon], fill=255)
    sky = sky.filter(ImageFilter.GaussianBlur(height * .014))
    stars = ImageChops.multiply(warm, sky)
    night = Image.new("RGB", (1, height))
    night.putdata([(round(20 + 28 * y / height), round(29 + 31 * y / height), round(72 + 54 * y / height))
                   for y in range(height)])
    image.paste(night.resize(image.size), (0, 0), stars)


def fireworks(plate: Plate, t: float) -> None:
    for index, (start, cx, cy, radius, rgb) in enumerate((
        (.04, .54, .16, .149, (255, 179, 71)), (.22, .75, .19, .120, (141, 226, 245)),
        (.38, .61, .26, .108, (255, 106, 79)), (.51, .84, .13, .132, (255, 216, 120)),
        (.67, .48, .12, .133, (251, 185, 93)), (.79, .70, .24, .143, (247, 145, 157)),
    )):
        if start - .12 < t < start:
            up = ease((t - start + .12) / .12)
            y = cy + (.60 - cy) * (1 - up)
            plate.line([(cx - .01 * (1 - up), min(.61, y + .11)), (cx, y)], (255, 168, 65, 197), .003)
            plate.oval(cx, y, .005, .007, (255, 235, 171, 233))
        age = (t - start) / .34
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
            plate.oval(x, y, .002, .003, (255, 223, 185, min(244, alpha + 34)))
        reflection(plate, cx, .57, t, .13 + age * .13, .343, 120 * (1 - age))


def abcamper(plate: Plate, t: float) -> None:
    tinted_light(plate.image, .47, .77, .10, (255, 157, 67, round(40 + 28 * sin(tau * 3.6 * t) ** 2)))
    ember_fire(plate, .465, .766, t, 1.38)
    step = sin(tau * t * 1.19)
    painted_pivot(plate, ((.340, .512), (.354, .427), (.383, .415), (.420, .451), (.428, .499),
                          (.412, .564), (.373, .580), (.339, .547)), (.389, .554), 7.3 * step)
    pole = (.168, .280)
    plate.line([pole, (.167, .391)], (144, 87, 45, 235), .004)
    flag_height = .024 + .008 * step
    plate.polygon([pole, (.228, .269 + .020 * step), (.205, .292 + .013 * step),
                   (.231, .313 - .009 * step), (.167, .280 + flag_height)], (214, 106, 62, 244))
    plate.line([pole, (.228, .269 + .020 * step)], (250, 189, 99, 205), .003)
    for i, (dx, dy, size, tint) in enumerate(values(74, 19)):
        x = .26 + dx * .55
        y = .43 + .07 * sin(pi * (x - .25) / .58) + .005 * cos(tau * t + i)
        plate.oval(x, y, .0027, .004, (255, 199, 105, round(76 + 93 * sin(tint + t * 5 + i) ** 2)))


def coffee(plate: Plate, t: float) -> None:
    x = .743 + .012 * ease(t / .28)
    y = .596 - .024 * sin(pi * ease(t / .73))
    fill = ease((t - .18) / .13) * (1 - ease((t - .7) / .13))
    r = .032
    plate.oval(x + .014, y - .023, r * .76, r * 1.16, (87, 58, 40, 218))
    plate.oval(x + .017, y - .023, r * .51, r * .85, (179, 150, 109, 212))
    plate.oval(x - .005, y, r, r * 1.18, (83, 62, 46, 255))
    plate.oval(x - .009, y - .007, r * .86, r * 1.04, (127, 113, 92, 255))
    plate.oval(x - .017, y - .015, r * .61, r * .89, (181, 165, 131, 255))
    plate.oval(x - .018, y - .033, r * .74, r * .28, (231, 202, 153, 255))
    plate.line([(x - .030, y + .003), (x - .048, y + .006), (x - .061, y + .022)],
               (169, 147, 111, 255), .018)
    if fill > 0.:
        y2 = y + .023 + .127 * fill
        plate.line([(x - .061, y + .022), (x - .064 + .004 * sin(t * 28), (y+y2) / 2), (x - .068, y2)],
                   (108, 62, 32, 231), .006)
        plate.line([(x - .061, y + .025), (x - .067, y2)], (210, 133, 60, 140), .0027)
        ring(plate, x - .068, y2, .009 + .012 * sin(t * 42) ** 2, 190, (217, 166, 80))
    drifting_vapor(plate, x - .064, .742, t, 14, (235, 215, 170), 53, .18)


def drifting_vapor(plate: Plate, x: float, y: float, t: float, seed: int,
                    color: tuple[int, int, int], strength: int, spread: float) -> None:
    for ox, drift, size, speed in values(seed, 23):
        age = (t * (1.1 + .9 * speed) + ox) % 1.
        cx = x + spread * age * (drift - .16) + spread * .22 * sin(tau * age + drift)
        cy = y - age * spread * (.55 + .55 * speed)
        radius = spread * (.022 + .070 * age) * (.58 + size)
        plate.oval(cx, cy, radius * 1.56, radius, (*color, round(strength * sin(pi * age) ** 1.6)))


def toast_glass(plate: Plate, x: float, y: float, tilt: float, richness: float) -> None:
    def transform(dx: float, dy: float) -> Point:
        return x + dx * cos(tilt) - dy * sin(tilt), y + dx * sin(tilt) + dy * cos(tilt)

    shape = ((-.013, -.052), (.012, -.052), (.010, -.017), (.006, .004),
             (.002, .012), (.002, .056), (.015, .059), (-.013, .059),
             (-.002, .055), (-.002, .012), (-.007, .004), (-.011, -.017))
    plate.polygon([transform(dx, dy) for dx, dy in shape], (201, 176, 133, 171))
    plate.polygon([transform(dx, dy) for dx, dy in ((-.011, -.030), (.011, -.030), (.008, -.010),
                                                  (.002, .009), (-.004, .004), (-.009, -.011))],
                  (round(185 + 46 * richness), 148, 69, 204))
    plate.line([transform(-.010, -.049), transform(-.007, -.010), transform(-.002, .011), transform(-.002, .054)],
               (250, 229, 181, 232), .002)
    plate.line([transform(dx, dy) for dx, dy in ((-.012, -.052), (.012, -.052), (.008, -.010), (.002, .010))],
               (247, 223, 178, 217), .0025)


def abluxus(plate: Plate, t: float) -> None:
    touch = ease((t - .14) / .39) * (1 - .43 * ease((t - .58) / .31))
    painted_pivot(plate, ((.603, .596), (.581, .554), (.581, .489), (.618, .462), (.659, .474),
                          (.690, .515), (.682, .567), (.650, .618)), (.640, .591), -7.5 * touch)
    reflection(plate, .512, .472, t, .52, .11, 108)
    for side in (-1, 1):
        x = .527 + side * (.055 - .040 * touch)
        y = .548 - .067 * touch + .009 * side
        toast_glass(plate, x, y, -.21 * side * touch, (.5 - .3 * side))
    if .42 < t < .62:
        reflection(plate, .52, .435, t, .031, .07, 122 * pulse(t, .53, .09))


def abprwund(plate: Plate, t: float) -> None:
    # Nod into the microphone, then turn back toward the window.
    turn = sin(pi * t) * (.67 + .33 * cos(4.1 * pi * t))
    painted_pivot(plate, ((.262, .479), (.267, .337), (.306, .189), (.416, .165), (.505, .202),
                          (.556, .275), (.565, .430), (.538, .550), (.482, .602), (.409, .585),
                          (.341, .579)), (.444, .567), -7.8 * turn, (.015 * turn, .008 * turn))
    beam = .018 * sin(4 * pi * t + .5)
    tinted_light(plate.image, .864 + beam, .816, .12, (255, 138, 66, round(20 + 32 * sin(12 * t) ** 2)))
    for i in range(11):
        x = .772 + i * .0076
        y = .878 - i * .0017
        a = (.33 + .67 * sin(tau * (2.6 * t + .63 * i)) ** 2) * (1 - i * .065)
        plate.polygon([(x, y), (x + .0058, y - .001), (x + .0065, y + .018), (x + .0009, y + .019)],
                      (248, round(106 + 99 * a), 39, round(205 * a)))
    for i in range(6):
        y = .541 + i * .018
        strength = pulse((1.8 * t + i * .15) % 1., .5, .29)
        plate.line([(.626 - i * .001, y), (.666 - i * .002, y + .006)], (251, 230, 179, round(112 * strength)), .0028)
    plate.oval(.955, .783, .008, .0105, (255, 105, 57, round(125 + 118 * sin(pi * t) ** 2)))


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
    for i in range(3):
        age = (t + .24 * i) % 1.
        x = .56 + .43 * age
        y = .69 - .07 * sin(tau * age + i) + .037 * i
        dragonfly(plate, x, y, t, i * 1.4, (.80 if i else 1.30))
    for i, (x, y) in enumerate(((.69, .64), (.79, .75), (.902, .79))):
        progress = (t * 1.32 + .38 * i) % 1.
        ring(plate, x, y, .007 + .07 * progress, round(109 * sin(pi * progress)), (213, 225, 166))
    reflection(plate, .79, .53, t, .33, .34, 82)
    jump = (t - .56) / .23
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
    rainfall(plate, t)
    for i, (ox, oy, size, drift) in enumerate(values(61, 4)):
        age = ease((t - .21 - oy * .38) / .53)
        if age > 0.:
            paper(plate, .585 - (.04 + .17 * drift) * age, .692 + .246 * age - .034 * sin(age * pi),
                  .023 + .016 * size, .016 + .013 * size, (.5 + age * 4.4) * (i % 2 - .5), 201)
    reflection(plate, .205, .73, t, .26, .25, 106)


def pleite(plate: Plate, t: float) -> None:
    for i in range(7):
        y = .19 + .024 * i + .14 * ease(t / .78)
        plate.polygon([(.214, y), (.535, y - .005), (.532, y + .011), (.214, y + .015)],
                      (20, 65, 52, 140))
        plate.line([(.216, y + .011), (.53, y + .008)], (110, 143, 94, 181), .003)
    if t > .2:
        age = ease((t - .2) / .65)
        paper(plate, .702 + .087 * age, .678 + .056 * age - .076 * sin(pi * age),
              .092, .046, -.24 + 1.12 * sin(pi * age), 190)
    reflection(plate, .543, .68, t, .31, .20, 68)


def painted_pivot(plate: Plate, boundary: Sequence[Point], pivot: Point, angle: float,
                  offset: Point = (0., 0.)) -> None:
    """Turn the painted foreground detail as a separate cutout."""
    points = tuple(map(plate.point, boundary))
    left = max(0, int(min(x for x, _ in points)) - 5)
    top = max(0, int(min(y for _, y in points)) - 5)
    right = min(plate.width, int(max(x for x, _ in points)) + 6)
    bottom = min(plate.height, int(max(y for _, y in points)) + 6)
    if right <= left or bottom <= top:
        return
    piece = plate.image.crop((left, top, right, bottom)).convert("RGBA")
    matte = Image.new("L", piece.size)
    ImageDraw.Draw(matte).polygon([(x - left, y - top) for x, y in points], fill=255)
    piece.putalpha(matte.filter(ImageFilter.GaussianBlur(max(1., plate.height * .0038))))
    pivot_x, pivot_y = plate.point(pivot)
    moved = piece.rotate(angle, resample=Image.Resampling.BICUBIC, center=(pivot_x - left, pivot_y - top))
    plate.image.paste(moved, (left + round(offset[0] * plate.width), top + round(offset[1] * plate.height)), moved)


def abrente(plate: Plate, t: float) -> None:
    pose = sin(pi * t) * sin(tau * t)
    painted_pivot(plate, ((.238, .326), (.276, .196), (.321, .193), (.385, .249), (.378, .339),
                          (.350, .423), (.312, .403), (.253, .376)), (.314, .396), 4.4 * pose, (.006 * pose, 0.))
    for n, (side, wide, speed, _) in enumerate(values(43, 11)):
        phase = (t * (.9 + speed) + side) % 1.
        x = .147 + wide * .009 + side * .004
        y = .747 - .082 * phase
        plate.oval(x, y, .0025 * (1 - .5 * phase), .0042, (251, 196, 88, round(146 * sin(pi * phase))))
    for i in range(2):
        x = .808 + .125 * t + .043 * i
        y = .598 + .064 * i + .006 * sin(8 * t)
        plate.polygon([(x, y), (x + .011, y - .034), (x + .023, y)], (247, 219, 164, 229))
        plate.line([(x - .002, y + .002), (x + .025, y + .002)], (78, 51, 33, 195), .004)
    reflection(plate, .791, .53, t, .34, .19, 83)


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
    step = sin(tau * t * 1.12)
    painted_pivot(plate, ((.239, .324), (.299, .217), (.386, .215), (.448, .276),
                          (.473, .390), (.438, .484), (.371, .489), (.270, .454)),
                  (.362, .466), 6.1 * step, (.012 * step, .006 * abs(step)))
    painted_pivot(plate, ((.648, .296), (.683, .217), (.735, .255), (.795, .316), (.776, .447),
                          (.696, .479), (.651, .423)), (.715, .441), -6 * step)
    confetti(plate, t, .48, .284, 43, 43)
    reflection(plate, .25, .56, t, .37, .22, 145)


def miss(plate: Plate, t: float) -> None:
    for phase, pivot, boundary in (
        (.0, (.258, .526), ((.197, .326), (.199, .276), (.213, .183), (.242, .141), (.275, .156), (.303, .216),
                          (.305, .322), (.325, .425), (.303, .533), (.222, .542), (.193, .453))),
        (.8, (.516, .545), ((.456, .298), (.468, .178), (.515, .134), (.552, .173), (.584, .234), (.573, .319),
                           (.589, .468), (.566, .549), (.491, .567), (.448, .441))),
        (1.4, (.761, .520), ((.704, .315), (.723, .189), (.761, .141), (.798, .162), (.828, .251), (.812, .328),
                            (.822, .419), (.809, .523), (.725, .541), (.704, .426))),
    ):
        step = sin(tau * (t * 1.20 + phase))
        painted_pivot(plate, boundary, pivot, 4.5 * step)
    confetti(plate, t, .55, .31, 635, 79)
    if t > .67:
        flash = round(102 * max(pulse(t, .74, .015), pulse(t, .86, .011)))
        tinted_light(plate.image, .85, .61, .34, (255, 240, 207, flash))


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


def ratten(plate: Plate, t: float) -> None:
    run = ease((t - .05) / .68)
    retreat = ease((t - .65) / .35)
    rat(plate, .927 - .55 * run, .908 - .038 * sin(pi * run), .80 + .23 * run, tau * t * 9, -1)
    if t > .62:
        rat(plate, .77 + .24 * retreat, .827 - .04 * retreat, .61, tau * t * 7, 1)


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


def saufbier(plate: Plate, t: float) -> None:
    cheer = ease((t - .13) / .34) * (1 - .77 * ease((t - .54) / .35))
    for i, x in enumerate((.482, .593, .674)):
        sign = -1 if i > 0 else 1
        move = x + sign * .055 * cheer
        y = .603 - .069 * cheer + .015 * i
        bottle(plate, move, y, -.16 + .75 * sign * cheer, i % 2 == 0)
        if .30 < t < .51:
            for j, (dx, dy, phase, scale) in enumerate(values(10 + i, 17)):
                f = (t - .3) / .21
                plate.oval(move + (.09 * (dx - .52)) * f, y - .08 - .10 * f * (dy - f * .6),
                           .0025 * scale, .0036 * scale, (245, 222, 164, round(218 * (1 - f))))
    painted_pivot(plate, ((.478, .469), (.515, .496), (.542, .515), (.568, .548), (.581, .575),
                          (.559, .592), (.534, .569), (.506, .549), (.473, .511)),
                  (.497, .511), 8 * cheer)


def spreng(plate: Plate, t: float) -> None:
    burst = pulse(t, .39, .041)
    if burst > .01:
        tinted_light(plate.image, .568, .744, .23, (255, 179, 85, round(198 * burst)))
    age = max(0., (t - .38) / .62)
    if age > 0.:
        smoke = Plate(plate.image)
        for dx, dy, size, strength in values(441, 57):
            bloom = sin(pi * age) ** .66
            x = .563 + (dx - .45) * (.17 + .45 * age)
            y = .790 - dy * age * .59 - .044 * bloom
            radius = (.011 + .064 * size) * bloom
            smoke.oval(x, y, radius, radius * (.63 + .24 * dy),
                       (rounded := round(111 + 95 * strength), round(.85 * rounded), round(.65 * rounded),
                        round((36 + 44 * strength) * bloom)))
        smoke.finish(.025)
        for dx, dy, size, strength in values(212, 37):
            x = .567 + (dx - .5) * age * .71
            y = .766 - dy * .35 * sin(pi * age) + .22 * age**2
            length = .007 + size * .009
            plate.line([(x, y), (x + length * cos(dx + 15 * age), y + length * sin(9 * age))],
                       (235, 169, 112, round((1 - age) * (55 + 137 * strength))), .003)


def stink(plate: Plate, t: float) -> None:
    air = Plate(plate.image)
    drifting_vapor(air, .736, .397, t, 97, (168, 163, 98), 40, .50)
    drifting_vapor(air, .831, .551, t, 60, (189, 150, 85), 28, .48)
    air.finish(.031)
    x, y = .483, .691
    fold = .35 + .65 * pulse(t, .55, .27)
    tilt = .19 + .23 * sin(3 * tau * t)
    for i in range(11):
        angle = -.88 + i * .177 * fold + tilt
        right = angle + .179 * fold
        r = .117 + .014 * cos(i * pi / 11)
        points = [(x, y), (x + r * sin(angle), y - r * cos(angle)),
                  (x + r * sin(right), y - r * cos(right))]
        plate.polygon(points, ((242, 189, 125, 239) if i % 2 else (207, 120, 84, 242)))
        plate.line(points[:2], (143, 87, 54, 224), .0026)
    plate.oval(x, y, .0053, .006, (133, 88, 58, 255))


def microphone(plate: Plate, x: float, y: float, angle: float) -> None:
    dx, dy = cos(angle), sin(angle)
    end = (x + .10 * dx, y + .10 * dy)
    plate.line([(x, y), end], (39, 40, 36, 255), .021)
    plate.line([(x + .018 * dx, y + .018 * dy), (end[0], end[1] - .004)],
               (101, 105, 94, 255), .0057)
    plate.oval(x, y, .022, .025, (38, 39, 35, 255))
    plate.oval(x - .004, y - .004, .016, .019, (91, 99, 85, 255))
    for i in range(5):
        y1 = y + (i - 2) * .0052
        plate.line([(x - .014, y1), (x + .010, y1 + .001)], (154, 153, 123, 211), .0019)


def tuschel(plate: Plate, t: float) -> None:
    step = ease((t - .20) / .32) * (1 - .48 * ease((t - .67) / .31))
    microphone(plate, .335 + .070 * step, .542 - .052 * step, 2.19)
    microphone(plate, .639 - .062 * step, .518 - .026 * step, .95)
    painted_pivot(plate, ((.432, .628), (.462, .602), (.497, .626), (.514, .700), (.500, .785), (.450, .804),
                          (.424, .759)), (.467, .736), -9. * pulse(t, .48, .20))
    f = max(pulse(t, .31, .012), pulse(t, .70, .012), pulse(t, .875, .012))
    if f > .02:
        tinted_light(plate.image, .64, .54, .37, (255, 232, 185, round(136 * f)))


ACTIONS: dict[str, Callable[[Plate, float], None]] = {
    "abbbonly": coffee, "abcamper": abcamper, "abgeld": abgeld, "abhurry": abhurry,
    "abking": fireworks, "ableute": ableute, "abluxus": abluxus, "aboeko": aboeko,
    "abpleite": abpleite, "abprwund": abprwund, "abrente": abrente, "miss": miss,
    "pleite": pleite, "ratten": ratten, "saufbier": saufbier, "spreng": spreng,
    "stink": stink, "tuschel": tuschel,
}


def render_action(image: Image.Image, name: str, progress: float) -> None:
    plate = Plate(image)
    ACTIONS[name](plate, progress)
    plate.finish()
