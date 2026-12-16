"""Animate the two painted intro scenes in their original camera coordinates."""

from functools import lru_cache
from math import atan2, cos, exp, pi, sin, sqrt, tau
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFilter


ART = Path(__file__).resolve().parents[1] / "art"
BAY = (1100, 733)
AIRSTRIP = (1000, 750)
Point = tuple[float, float]
Color = tuple[int, int, int, int]
FLOCK = ((0, 0, 1.), (-28, -12, .83), (22, 16, .94), (42, -23, .7), (-51, 18, .64))
COVE_FOAM = (
    ((625, 297), (696, 274), (764, 279), (819, 297)),
    ((818, 296), (893, 308), (945, 349), (959, 384)),
    ((959, 381), (977, 421), (922, 464), (880, 458)),
    ((353, 329), (430, 365), (512, 355), (584, 346)),
)
STRIP_FOAM = (
    ((538, 391), (608, 395), (653, 411), (700, 405)),
    ((694, 405), (764, 426), (821, 435), (862, 432)),
    ((861, 435), (920, 442), (957, 464), (984, 457)),
)


class Scene:
    def __init__(self, image: Image.Image, units: tuple[int, int]) -> None:
        self.image = image
        self.layer = Image.new("RGBA", image.size)
        self.draw = ImageDraw.Draw(self.layer)
        # ImageOps.fit centers the painting before the camera animation.
        self.scale = max(image.width / units[0], image.height / units[1])
        self.left = (image.width - units[0] * self.scale) / 2
        self.top = (image.height - units[1] * self.scale) / 2

    def xy(self, x: float, y: float) -> Point:
        return self.left + x * self.scale, self.top + y * self.scale

    def line(self, points: list[Point], color: Color, width: float = 1) -> None:
        self.draw.line([self.xy(*p) for p in points], fill=color, width=max(1, round(width * self.scale)),
                       joint="curve")

    def polygon(self, points: list[Point], color: Color) -> None:
        self.draw.polygon([self.xy(*p) for p in points], fill=color)

    def oval(self, x: float, y: float, rx: float, ry: float, color: Color) -> None:
        self.draw.ellipse([self.xy(x - rx, y - ry), self.xy(x + rx, y + ry)], fill=color)

    def composite(self) -> None:
        self.image.paste(self.layer, (0, 0), self.layer)
        self.layer.paste((0, 0, 0, 0), (0, 0, self.layer.width, self.layer.height))

    def plate(self, key: str, x: float, y: float, width: int, height: int) -> None:
        layer = plate(key, round(width * self.scale), round(height * self.scale))
        left, top = self.xy(x, y)
        self.image.paste(layer, (round(left), round(top)), layer)


@lru_cache(maxsize=12)
def plate(name: str, width: int, height: int) -> Image.Image:
    with Image.open(ART / name) as source:
        return source.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)


@lru_cache(maxsize=4)
def ripple_points(areas: tuple[tuple[int, int, int, int, int], ...]) -> tuple[tuple[float, ...], ...]:
    rng = Random(397)
    points = []
    for x, y, width, height, count in areas:
        for _ in range(count):
            angle, radius = rng.uniform(0, tau), sqrt(rng.random())
            points.append((x + radius * cos(angle) * width, y + radius * sin(angle) * height,
                           rng.uniform(0, tau), rng.uniform(4, 18), rng.uniform(.75, 1.8)))
    return tuple(points)


def ripples(scene: Scene, t: float, areas: tuple[tuple[int, int, int, int, int], ...]) -> None:
    for x, y, phase, width, rate in ripple_points(areas):
        gleam = max(0., sin(t * rate * tau + phase)) ** 3
        if gleam > .06:
            x += 5 * sin(t * .8 + phase)
            y += 1.5 * cos(t * 1.2 + phase)
            span = width * (.57 + .43 * gleam)
            scene.line([(x - span * .7, y + 1.1), (x, y), (x + span, y + .4)],
                       (166, 226, 214, round(63 * gleam)), 1.3)
            scene.line([(x - span * .48, y + 2.2), (x + span * .56, y + 1.7)],
                       (28, 98, 113, round(59 * gleam)), 1.2)


def bezier(curve: tuple[Point, Point, Point, Point], q: float) -> Point:
    n = 1 - q
    weights = (n**3, 3 * n*n*q, 3 * n*q*q, q**3)
    return (sum(x * w for (x, _), w in zip(curve, weights)),
            sum(y * w for (_, y), w in zip(curve, weights)))


def surf(scene: Scene, t: float, curves: tuple[tuple[Point, Point, Point, Point], ...], amplitude: float) -> None:
    for i, curve in enumerate(curves):
        for crest in range(2):
            travel = (t * .45 + i * .21 + crest / 2) % 1
            strike = sin(pi * travel) ** 1.2
            for j in range(16):
                q = j / 16
                broken = max(.12, sin(j * 4.37 + i * 3.4 + travel * 3))
                span = .03 + .017 * broken
                wave: list[Point] = []
                for offset in (0, .5, 1):
                    x, y = bezier(curve, q + span * offset)
                    wave.append((x - 2.3 * (1 - travel),
                                 y + (1 - travel) * amplitude + .8 * sin(j * 3 + offset * 5)))
                scene.line(wave, (204, 246, 222, round(strike * (30 + 44 * broken))), 1.8 - .6 * travel)
                if j % 3 == 0:
                    x, y = wave[-1]
                    scene.oval(x + 1, y + 2, 1.2, .8, (250, 243, 196, round(strike * 86)))


def bird(scene: Scene, x: float, y: float, scale: float, phase: float) -> None:
    lift = sin(phase) * 5.5
    bank = sin(phase * .33) * 1.7
    body = [
        (-10.2, -lift + bank), (-7.6, -lift * .72 + bank - 1.6), (-2.4, -lift * .30 - 1.9),
        (0, -1.2), (.8, -2.2), (2.6, -2.1), (4.5, -.9), (2.2, .1),
        (8.0, -lift * .70 - bank), (10.8, -lift - bank - .4),
        (9.5, -lift * .37 - bank + 2.1), (4, .9), (2.1, 2.2),
        (-1.4, 1.7), (-3, 2.6), (-4.8, 2.3), (-3.2, .7), (-6.8, -lift * .4 + bank + 1.1),
    ]
    scene.polygon([(x + px*scale, y + py*scale) for px, py in body], (42, 64, 62, 243))
    scene.line([(x - 6.1*scale, y + (-lift*.58 + bank - .8)*scale), (x - scale, y - .5*scale),
                (x + 3.1*scale, y - .7*scale), (x + 8.1*scale, y + (-lift*.55-bank)*scale)],
               (231, 223, 193, 221), 1.6*scale)


def flock(scene: Scene, t: float, x: float, y: float, speed: float, size: float) -> None:
    for i, (dx, dy, scale) in enumerate(FLOCK):
        bird(scene, x + dx*size + t*speed, y + dy*size - 3*t + 3*sin(t*2.1 + i),
             size*scale, t*(7.8+i*.32)+i*.7)


def sailing_course(t: float) -> Point:
    return 273 + 38*t + .9*t*t, 513 - 9*t - 1.25*t*t


def sailboat(scene: Scene, t: float) -> None:
    x, y = sailing_course(t)
    rotation = atan2(-9 - 2.5*t, 38 + 1.8*t)
    sin_a, cos_a = sin(rotation), cos(rotation)
    size = 1.2 - .055*t

    def pt(front: float, side: float, rise: float = 0) -> Point:
        return x + (front*cos_a - side*sin_a) * size, y + (front*sin_a + side*cos_a - rise) * size

    for wing in (-1, 1):
        for j in range(18):
            age = j / 14
            start, stop = sailing_course(t - age), sailing_course(t - age - .10)
            drift = wing * (1.6 + age * (5.6 + 1.6 * sin(j * 2.01 + t * 1.7)))
            foam = max(0., 1 - age / 1.5) * (1 + .3 * sin(j * 8.7 + t * 6))
            scene.line([(start[0], start[1] + drift), (stop[0], stop[1] + drift * 1.3)],
                       (213, 242, 220, round(137 * foam)), 2.0 - age*.8)
    scene.oval(x + 2, y + 3.2, 11.6*size, 3.7*size, (16, 61, 60, 108))
    scene.polygon([pt(-10, -2), pt(3, -2.9), pt(11, 0), pt(4, 3.8), pt(-8, 3.8)],
                  (51, 58, 56, 255))
    scene.polygon([pt(-10, -2.5), pt(3, -3.6), pt(11, -1), pt(5, 2.1), pt(-8, 2.1)],
                  (219, 189, 136, 255))
    scene.line([pt(-8, 2.1), pt(4, 2.1), pt(10, -.2)], (138, 71, 52, 226), 1.6)
    pitch = .9 * sin(t * 2.7)
    scene.polygon([pt(-8, .4, 3), pt(.3, .4, 4.6), pt(1 + pitch, .4, 25)],
                  (245, 224, 168, 255))
    scene.polygon([pt(1 + pitch, .2, 25), pt(2.4, .2, 4.5), pt(7.1, .2, 5.6)],
                  (234, 206, 135, 255))
    scene.line([pt(1.2, .8, 1), pt(1.2 + pitch, .8, 25.5)], (98, 72, 56, 211), .8)
    scene.line([pt(1.2 + pitch, .8, 25.5), pt(-3.5 + pitch, .8, 24.2), pt(-5 + pitch, .8, 25)],
               (188, 95, 56, 238), 1.2)


def glow(scene: Scene, x: float, y: float, radius: float, rgb: tuple[int, int, int], strength: float) -> None:
    for span, alpha in ((2.4, 28), (1.75, 48), (1.23, 114), (.55, 249)):
        scene.oval(x, y, radius * span, radius * span, (*rgb, round(alpha * strength)))


def propeller(scene: Scene, x: float, y: float, vertical: float, angle: float) -> None:
    for i in range(3):
        blade = angle + i * tau / 3
        for j in range(4):
            phase = blade - j * .22
            c, s = cos(phase), sin(phase)
            pts = [(x + c*3, y + s*3), (x + c*12, y + s*17),
                   (x + c*vertical*.62, y + s*vertical)]
            scene.line(pts, (230, 198, 134, 114 - 22*j), 3.2 - .5*j)
            if j == 0:
                scene.line(pts[-2:], (250, 222, 171, 85), 1.45)


def landing_gear(scene: Scene, x: float, y: float, extent: float, size: float) -> None:
    reach = (7 + 23 * extent) * size
    wheel_x, wheel_y = x + 6.5*extent*size, y + reach
    scene.line([(x - 5*size, y), (wheel_x + 1, wheel_y - 5*size)], (69, 61, 51, 250), 3.6 * size)
    scene.line([(x + size, y), (wheel_x, wheel_y)], (135, 112, 83, 255), 4.2 * size)
    scene.line([(x, y), (wheel_x - .5*size, wheel_y - 2*size)], (225, 187, 126, 235), 1.4*size)
    scene.oval(wheel_x, wheel_y, 6*size, 9.4*size, (37, 40, 37, 255))
    scene.oval(wheel_x - 1.9*size, wheel_y, 3.4*size, 6.1*size, (83, 79, 67, 255))
    scene.oval(wheel_x - 1.3*size, wheel_y - 1.2*size, 1.6*size, 3.1*size, (171, 147, 108, 255))


def airstrip(scene: Scene, t: float) -> None:
    scene.plate("intro-airstrip-sky.webp", 410, 26, 590, 185)
    ripples(scene, t, ((754, 376, 167, 22, 51), (916, 409, 68, 26, 26)))
    surf(scene, t, STRIP_FOAM, 7)
    flock(scene, t, 305, 224, 32, .56)
    for i, (x, y) in enumerate(((421, 452), (464, 479), (582, 427), (689, 444), (841, 470))):
        glow(scene, x, y, 1.5 + .39*i, (255, 223, 164), .42 + .44 * max(0, sin(5*t - i*.7)))
    scene.composite()

    dx, dy = -12.7 * t, 5.1 * t + 2.6 * sin(t*.95)
    airframe_shadow = Image.new("RGBA", scene.image.size)
    shadow = ImageDraw.Draw(airframe_shadow)
    outline = [(616, 445), (728, 443), (774, 427), (796, 426), (805, 431), (784, 440),
               (867, 435), (865, 440), (773, 450), (742, 472), (718, 473), (735, 455),
               (670, 460), (674, 455), (620, 451)]
    shadow.polygon([scene.xy(x + dx, y + dy) for x, y in outline], fill=(24, 31, 32, 77))
    airframe_shadow = airframe_shadow.filter(ImageFilter.GaussianBlur(4.5 * scene.scale))
    scene.image.paste(airframe_shadow, (0, 0), airframe_shadow)
    extension = .52 + .48 * (1 - exp(-1.6*t) * cos(4.2*t))
    landing_gear(scene, 654 + dx, 148 + dy, extension, .95)
    landing_gear(scene, 808 + dx, 125 + dy, extension, .76)
    scene.composite()
    scene.plate("intro-aircraft.webp", 426 + dx, 44 + dy, 559, 119)

    propeller(scene, 674 + dx, 120 + dy, 40, t*13.8)
    propeller(scene, 835 + dx, 94 + dy, 40, -t*14.6 + 1.7)
    glow(scene, 438 + dx, 135 + dy, 2.1, (152, 255, 169), .91)
    glow(scene, 974 + dx, 71 + dy, 2.0, (255, 134, 94), .95)
    flash = max(0, cos(t * tau * .85)) ** 26
    if flash > .06:
        glow(scene, 759 + dx, 58 + dy, 2.7, (255, 241, 194), flash)


def render_action(image: Image.Image, name: str, progress: float) -> None:
    """Composite the keyed action into an unzoomed, fitted painting."""
    t = max(0., min(1., progress)) * 6
    if name == "titel":
        scene = Scene(image, AIRSTRIP)
        airstrip(scene, t)
    elif name == "sunflow":
        scene = Scene(image, BAY)
        ripples(scene, t, ((219, 497, 210, 120, 74), (504, 489, 142, 110, 65), (761, 380, 157, 52, 48)))
        surf(scene, t, COVE_FOAM, 13)
        sailboat(scene, t)
        flock(scene, t, 145, 389, 65, 1.08)
    else:
        return
    scene.composite()
