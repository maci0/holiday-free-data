"""Paint the shot sequences for the two resort films."""

from dataclasses import dataclass
from functools import lru_cache
from math import atan2, cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random

from film_intro_score import intro_audio
from film_timing import duration
from PIL import Image, ImageDraw, ImageFilter

__all__ = ["intro_audio", "render_action"]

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
    def __init__(self, image: Image.Image, viewport: tuple[float, float, float, float]) -> None:
        self.image = image
        self.layer = Image.new("RGBA", image.size)
        self.draw = ImageDraw.Draw(self.layer)
        x, y, width, _ = viewport
        self.scale = image.width / width
        self.left, self.top = -x * self.scale, -y * self.scale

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

    def plate(self, key: str, x: float, y: float, width: float, height: float) -> None:
        layer = plate(key, max(1, round(width * self.scale)), max(1, round(height * self.scale)))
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


def ease(q: float) -> float:
    q = max(0., min(q, 1.))
    return q * q * (3 - 2 * q)


def plane(scene: Scene, x: float, y: float, size: float, t: float, gear: float) -> None:
    if x + 559 * size < -scene.left / scene.scale or x > (scene.image.width - scene.left) / scene.scale:
        return
    if gear > 0:
        landing_gear(scene, x + 228 * size, y + 104 * size, gear, .95 * size)
        landing_gear(scene, x + 382 * size, y + 81 * size, gear, .76 * size)
        scene.composite()
    scene.plate("intro-aircraft.webp", x, y, 559 * size, 119 * size)
    for dx, dy, phase in ((248, 76, t * 13.8), (409, 50, -t * 14.6 + 1.7)):
        # The translucent propeller disc remains visible between sampled blade positions.
        prop_x, prop_y = x + dx * size, y + dy * size
        scene.oval(prop_x, prop_y, 19 * size, 29 * size, (232, 197, 146, 25))
        propeller(scene, prop_x, prop_y, 38 * size, phase)
    glow(scene, x + 12 * size, y + 91 * size, 2.1 * size, (152, 255, 169), .91)
    glow(scene, x + 548 * size, y + 27 * size, 2.0 * size, (255, 134, 94), .95)
    flash = max(0, cos(t * tau * .85)) ** 22
    if flash > .06:
        glow(scene, x + 333 * size, y + 14 * size, 2.7 * size, (255, 241, 194), flash)


def moving_wake(scene: Scene, t: float, x: float, y: float, reach: float, spread: float) -> None:
    for j in range(26):
        q = (j / 26 + t * .42) % 1
        for sign in (-1, 1):
            wander = sin(j * 8.31 + sign * 1.57) * spread * q * .28
            left = x + (sign * (3 + spread * q) + wander) * q
            top = y + reach * q
            alpha = round(99 * (1 - q) ** 1.25 * (.52 + .48 * sin(j * 7.11 + t * 3.4) ** 2))
            scene.line([(left - 4 * q, top + 1), (left + 1, top), (left + 3 * q, top + 1.6)],
                       (240, 231, 192, alpha), 1 + 2.5 * q)


def airstrip_water(scene: Scene, t: float) -> None:
    ripples(scene, t, ((754, 376, 167, 22, 38), (916, 409, 68, 26, 26)))
    surf(scene, t, STRIP_FOAM, 7)
    for i, (x, y) in enumerate(((421, 452), (464, 479), (582, 427), (689, 444), (841, 470))):
        glow(scene, x, y, 1.5 + .39*i, (255, 223, 164), .23 + .53 * max(0, sin(5*t - i*.7)))


def runway_shadow(scene: Scene, x: float, y: float, size: float) -> None:
    silhouette = ((-120, 2), (-25, -8), (-8, -16), (9, -16), (20, -9), (135, -13), (140, -7),
                  (22, 3), (9, 8), (0, 17), (-29, 18), (-21, 10), (-62, 13), (-73, 9), (-120, 8))
    shadow_layer = Image.new("RGBA", scene.image.size)
    shadow = ImageDraw.Draw(shadow_layer)
    shadow.polygon([scene.xy(x + dx * size, y + dy * size) for dx, dy in silhouette], fill=(25, 27, 37, 90))
    soft = shadow_layer.filter(ImageFilter.GaussianBlur(5 * scene.scale))
    scene.image.paste(soft, (0, 0), soft)


def flyby(scene: Scene, t: float, q: float) -> None:
    airstrip_water(scene, t)
    scene.composite()
    approach = q ** 1.65
    x = 836 - 1110 * approach
    y = 115 - 75 * approach + 4 * sin(t * 2)
    size = .29 + 1.68 * approach
    runway_shadow(scene, 868 - 716 * approach, 390 + 204 * approach, .43 + 1.46 * approach)
    plane(scene, x, y - 48 * size, size, t, 0.)


def grass_strip(scene: Scene, t: float, q: float) -> None:
    ripples(scene, t, ((847, 876, 125, 102, 32), (954, 226, 30, 16, 8)))
    flock(scene, t, 1210, 191, -51, .63)
    # Distinct puffs of dust travel out from the apron into the grass.
    for j in range(15):
        age = (q * 1.23 - j * .031)
        if 0 < age < .83:
            opacity = sin(pi * age / .83)
            x = 483 + age * 165 + j * 2
            y = 559 + age * 63 + 8 * sin(j * 3.2)
            scene.oval(x, y, 4 + 20 * age, 2 + 8 * age, (218, 196, 129, round(30 * opacity)))


def terrace(scene: Scene, t: float, q: float) -> None:
    ripples(scene, t, ((466, 388, 138, 30, 45), (146, 328, 44, 35, 25)))
    for i, (x, y) in enumerate(((651, 244), (860, 206), (987, 163), (572, 610))):
        glow(scene, x, y, 2 + i * .29, (255, 208, 102), .38 + .24 * sin(t * (5.3 + i)))
    gleam = max(0., 1 - abs(q - .48) * 9)
    if gleam:
        x, y = 515, 382
        scene.line([(x - 8 * gleam, y), (x + 8 * gleam, y)], (255, 247, 195, round(183 * gleam)))
        scene.line([(x, y - 7 * gleam), (x, y + 7 * gleam)], (255, 247, 195, round(183 * gleam)))


def ferry(scene: Scene, t: float, q: float) -> None:
    ripples(scene, t, ((406, 477, 71, 22, 24), (802, 520, 76, 108, 53), (484, 587, 102, 47, 43)))
    moving_wake(scene, t, 622, 475, 158, 137)
    glow(scene, 184, 139, 5.4, (255, 194, 83), .61 + .22 * sin(8.2*t) + .15 * sin(17.2*t))
    for j in range(14):
        age = (q * .98 + j / 14) % 1
        x = 597 + 102 * age
        y = 307 - 94 * age + 8 * sin(j * 4.3 + t)
        scene.oval(x, y, 2 + 5 * age, 1 + 3 * age, (179, 138, 108, round(56 * sin(pi * age))))


def port(scene: Scene, t: float, q: float) -> None:
    ripples(scene, t, ((887, 502, 83, 148, 48), (728, 715, 82, 91, 36),
                       (544, 820, 150, 43, 34), (947, 340, 44, 103, 29)))
    moving_wake(scene, t, 866, 750, 70, 66)
    for i in range(30):
        age = 2.7 * ((q * 1.85 + i / 30) % 1)
        x = 488 - age * 37 + 4 * sin(i * 3.25 + t)
        y = 197 - age * 26 + 5 * cos(i * 8.57 + t)
        scene.oval(x, y, 2 + 3.4 * age, 1 + 2.5 * age,
                   (244, 232, 221, round(40 * sin(pi * age / 2.7))))
    flock(scene, t, 464, 111, 56, .59)


@dataclass(frozen=True)
class Shot:
    start: float
    painting: str
    units: tuple[int, int]
    origin: tuple[float, float, float]
    finish: tuple[float, float, float]
    action: str


SUNFLOW_SHOTS = (
    Shot(0, "resort-bay", BAY, (.43, .41, 1.12), (.49, .46, 1.01), "estuary"),
    Shot(4.25, "resort-bay", BAY, (.54, .52, 1.96), (.64, .45, 1.70), "sailing"),
    Shot(9, "reef-view", AIRSTRIP, (.43, .54, 1.23), (.53, .50, 1.05), "terrace"),
    Shot(13.25, "closing-ferry", AIRSTRIP, (.64, .50, 1.18), (.57, .49, 1.04), "ferry"),
    Shot(17.5, "resort-bay", BAY, (.53, .51, 1.07), (.50, .50, 1.00), "coastal_title"),
)
TITEL_SHOTS = (
    Shot(0, "resort-bay", BAY, (.75, .47, 1.48), (.55, .50, 1.13), "aerial"),
    Shot(5.75, "news-grand-port", (1000, 1000), (.49, .43, 1.24), (.53, .53, 1.03), "port"),
    Shot(11, "news-hangar-airfield", (1000, 1000), (.39, .42, 1.27), (.57, .49, 1.02), "grass_strip"),
    Shot(16.5, "airstrip", AIRSTRIP, (.70, .38, 1.40), (.49, .49, 1.00), "flyby"),
    Shot(24, "resort-bay", BAY, (.46, .44, 1.08), (.58, .46, 1.20), "crossing"),
    Shot(28.5, "reef-view", AIRSTRIP, (.51, .49, 1.13), (.61, .46, 1.20), "terrace"),
    Shot(33, "airstrip", AIRSTRIP, (.50, .49, 1.02), (.49, .50, 1.00), "airstrip_title"),
)


@lru_cache(maxsize=6)
def painting(name: str) -> Image.Image:
    with Image.open(ART / f"{name}.webp") as source:
        result = source.convert("RGB")
    if name == "airstrip":
        # Replace the baked-in aircraft with the matching clean sky before framing.
        scale = result.width / AIRSTRIP[0]
        sky = plate("intro-airstrip-sky.webp", round(590 * scale), round(185 * scale))
        result.paste(sky, (round(410 * scale), round(26 * scale)), sky)
    return result


def frame(image: Image.Image, shot: Shot, q: float) -> Scene:
    units_x, units_y = shot.units
    aspect = image.width / image.height
    motion = .64 * q + .36 * ease(q)
    center_x, center_y, zoom = (a + (b - a) * motion for a, b in zip(shot.origin, shot.finish, strict=True))
    width = min(units_x, units_y * aspect) / zoom
    height = width / aspect
    left = max(0., min(units_x - width, center_x * units_x - width / 2))
    top = max(0., min(units_y - height, center_y * units_y - height / 2))
    source = painting(shot.painting)
    scale_x, scale_y = source.width / units_x, source.height / units_y
    view = (left * scale_x, top * scale_y, (left + width) * scale_x, (top + height) * scale_y)
    image.paste(source.resize(image.size, Image.Resampling.BICUBIC, box=view))
    return Scene(image, (left, top, width, height))


def bay(scene: Scene, action: str, t: float, q: float) -> None:
    ripples(scene, t, ((219, 497, 210, 120, 65), (504, 489, 142, 110, 55), (761, 380, 157, 52, 41)))
    surf(scene, t, COVE_FOAM, 13)
    if action == "sailing":
        sailboat(scene, 5.1 * q + 2.4)
        flock(scene, t, 534, 317, 55, .73)
    elif action == "crossing":
        scene.composite()
        plane(scene, 990 - 1030 * q, 87 + 28 * q, .19 - .06 * q, t, 0)
        flock(scene, t, 100, 283, 57, .8)
    elif action == "coastal_title":
        sailboat(scene, 7.1 + q * 2.3)
        flock(scene, t, 135 + 610 * q, 397 - 65 * q, 0, .74)
    else:
        sailboat(scene, t)
        flock(scene, t, 48, 403 if action == "estuary" else 359, 79, .93)


def render_action(image: Image.Image, name: str, progress: float) -> None:
    """Render the complete intro frame at normalized film time."""
    if name not in {"sunflow", "titel"}:
        return
    shots = SUNFLOW_SHOTS if name == "sunflow" else TITEL_SHOTS
    length = duration(name)
    time = round(max(0., min(progress, 1.)) * length, 9)
    index = max(i for i, shot in enumerate(shots) if shot.start <= time)
    shot = shots[index]
    stop = shots[index + 1].start if index + 1 < len(shots) else length
    t = time - shot.start
    q = t / (stop - shot.start)
    scene = frame(image, shot, q)
    if shot.painting == "resort-bay":
        bay(scene, shot.action, t, q)
    elif shot.action == "airstrip_title":
        airstrip_water(scene, t)
        flock(scene, t, 243, 235, 43, .58)
        scene.composite()
        scale = .75 - .33 * ease(q)
        plane(scene, 770 - 570 * ease(q), 43 + 55 * ease(q), scale, t, .15 + .84 * ease((q - .32) / .47))
    else:
        {"terrace": terrace, "ferry": ferry, "port": port,
         "grass_strip": grass_strip, "flyby": flyby}[shot.action](scene, t, q)
    scene.composite()
