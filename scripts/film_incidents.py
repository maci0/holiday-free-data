"""Character and prop animation for the resort incident films."""

from bisect import bisect_right
from collections.abc import Callable
from itertools import pairwise
from math import cos, exp, pi, sin, tau

from film_action import (
    Plate,
    Point,
    bottle,
    confetti,
    drifting_vapor,
    ease,
    paper,
    pulse,
    rat,
    reflection,
    tinted_light,
    values,
)
from film_timing import duration
from PIL import Image


def beat(t: float, start: float, duration: float) -> float:
    return ease((t - start) / duration)


def hold(t: float, start: float, stop: float, attack: float = .28, release: float = .35) -> float:
    return beat(t, start, attack) * (1. - beat(t, stop, release))


def track(t: float, keys: tuple[tuple[float, Point], ...], *, linear: bool = False) -> Point:
    """Interpolate a prop or limb path in seconds."""
    stops = tuple(time for time, _ in keys)
    i = bisect_right(stops, t)
    if i == 0:
        return keys[0][1]
    if i == len(keys):
        return keys[-1][1]
    start, (x, y) = keys[i - 1]
    stop, (nx, ny) = keys[i]
    mix = (t - start) / (stop - start)
    if not linear:
        mix = ease(mix)
    return x + (nx - x) * mix, y + (ny - y) * mix


def bend(plate: Plate, center: Point, extent: Point, shift: Point) -> None:
    """Move a painted gesture, tapering displacement to zero at the edge."""
    cx, cy = plate.point(center)
    rx, ry = plate.point(extent)
    dx, dy = plate.point(shift)
    if abs(dx) + abs(dy) < .25:
        return
    left, top = max(0, int(cx - rx)), max(0, int(cy - ry))
    right, bottom = min(plate.width, int(cx + rx) + 1), min(plate.height, int(cy + ry) + 1)
    if right <= left or bottom <= top:
        return

    def sample(x: int, y: int) -> Point:
        wx = .5 + .5 * cos(pi * min(1., abs(x - cx) / rx))
        wy = .5 + .5 * cos(pi * min(1., abs(y - cy) / ry))
        return x - dx * wx * wy, y - dy * wx * wy

    x_grid = [left + (right - left) * i // 10 for i in range(11)]
    y_grid = [top + (bottom - top) * i // 10 for i in range(11)]
    mesh = []
    for x0, x1 in pairwise(x_grid):
        for y0, y1 in pairwise(y_grid):
            if x0 == x1 or y0 == y1:
                continue
            mesh.append(((x0 - left, y0 - top, x1 - left, y1 - top),
                         (*sample(x0, y0), *sample(x0, y1), *sample(x1, y1), *sample(x1, y0))))
    moved = plate.image.transform((right - left, bottom - top), Image.Transform.MESH,
                                  mesh, Image.Resampling.BICUBIC)
    plate.image.paste(moved, (left, top))


def miss(plate: Plate, t: float) -> None:
    for index, (x, step, wave) in enumerate(((.225, .66, 4.34), (.533, 1.16, 3.88), (.754, 1.62, 4.57))):
        sweep = hold(t, step, step + .72, .23, .31)
        pose = hold(t, 2.05 + index * .13, 3.9 + index * .1, .4, .35)
        bow = pulse(t, 5.31 + index * .15, .27)
        bend(plate, (x, .385), (.105, .54),
             ((.019 if index != 1 else -.021) * sweep + .014 * pose, .017 * bow))
        raise_arm = hold(t, wave, wave + .49, .22, .28)
        sign = -1 if index == 0 else 1
        bend(plate, (x + sign * .067, .124), (.080, .184),
             (.021 * sign * raise_arm * sin(tau * 2.9 * (t - wave)), -.023 * raise_arm))
    bend(plate, (.095, .891), (.107, .109), (.008 * sin(3.1 * t), -.011 * pulse(t, 3.02, .42)))
    bend(plate, (.822, .897), (.095, .105), (.006 * sin(4 * t), -.018 * hold(t, 2.5, 4.2)))
    reflection(plate, .80, .43, .8 * t, .27, .10, 78)
    for start, x, seed in ((4.44, .36, 635), (4.74, .66, 636)):
        if start <= t < start + 1.48:
            confetti(plate, t - start, x, .16, seed, 80)
    for start, x in ((3.1, .86), (3.42, .14), (3.9, .69)):
        flash = pulse(t, start, .057)
        if flash > .02:
            tinted_light(plate.image, x, .53, .57, (255, 234, 195, round(190 * flash)))


def pleite(plate: Plate, t: float) -> None:
    lift = beat(t, 2.15, .86)
    if lift:
        # Extend the painted shutters inside the open arch.
        x0, y0 = .197, .207
        edge = ((.20, .205), (.595, .254), (.595, .254 + .205 * lift), (.20, .205 + .205 * lift))
        plate.polygon(edge, (24, 74, 57, 255))
        for i in range(10):
            y = y0 + i * .024
            if y - y0 >= .205 * lift:
                break
            plate.line([(x0, y), (.595, y + .048)], (14, 43, 35, 255), .012)
            plate.line([(x0, y + .007), (.595, y + .055)], (103, 132, 87, 255), .003)
        rail_y = y0 + lift * .205
        plate.line([(x0, rail_y), (.595, rail_y + .048)], (111, 101, 68, 255), .015)
        for x in (.201, .568):
            y = y0 + .045 * (x - x0) / (.595 - x0)
            plate.line([(x, y), (x, y + .205 * lift)], (130, 108, 67, 255), .008)
    bend(plate, (.828, .515), (.08, .12), (-.022 * pulse(t, 4.45, .43), .009 * pulse(t, 4.61, .36)))
    reach = hold(t, .42, 1.82, .35, .35)
    if reach > .01:
        x = .93 - .145 * reach
        y = .675 + .014 * pulse(t, .65, .21)
        plate.line([(1.04, .745), (.93, .692), (x + .029, y)], (99, 106, 77, 255), .048)
        plate.line([(.96, .701), (x + .020, y)], (184, 145, 95, 255), .031)
        plate.line([(x + .018, y), (x - .012, y - .013)], (213, 167, 111, 255), .018)
        plate.line([(x - .012, y - .008), (x - .028, y + .005)], (96, 64, 41, 255), .004)
    for start, dx, angle in ((.6, 0., -.18), (3.25, -.027, .25)):
        if t < start:
            continue
        flip = beat(t, start, .45)
        x = .758 + dx - .067 * flip
        y = .658 + (.025 - .6 * dx) * flip - .035 * sin(pi * flip)
        if start > 3.:
            slip = beat(t, 3.55, .74)
            x -= .099 * slip
            y += .207 * slip * slip
            angle += 3.7 * slip
        paper(plate, x, y, .082, .047, angle + .97 * sin(pi * flip))
    reflection(plate, .412, .52, t, .17, .20, 75 - 35 * lift)


def ratten(plate: Plate, t: float) -> None:
    for start, stop, x, direction, y, scale in (
        (1.00, 3.3, 1.10, -1, .945, .62), (5.10, 6.1, -.065, 1, .95, .81),
        (6.90, 7.6, .52, -1, .953, .68), (8.95, 10.63, 1.10, -1, .925, .88),
        (9.35, 11.41, 1.11, -1, .982, .95), (9.64, 11.73, 1.10, -1, .87, .66),
    ):
        if start <= t < stop:
            f = (t - start) / (stop - start)
            if start == 6.9:
                x -= .66 * f
            else:
                x += 1.23 * f * direction
            phase = tau * (8.7 * (t - start) + .3 * start)
            y += .007 * sin(phase * 2.)
            rat(plate, x, y, scale, phase, direction)
    # Breathing and whisker movement continue between the runs.
    bend(plate, (.204, .725), (.115, .183), (.0018 * sin(3.5 * t), -.009 * sin(3.5 * t)))
    bend(plate, (.370, .552), (.071, .061), (.008 * sin(11.3 * t), .002 * sin(4.7 * t)))
    bend(plate, (.82, .285), (.135, .201), (.002 * sin(4.0 * t), .004 * sin(4.0 * t)))
    sniff = hold(t, 3.5, 4.70) * sin(tau * 5.1 * t)
    stop = pulse(t, 5.16, .16)
    lean = hold(t, 6.47, 7.15, .25, .53)
    bend(plate, (.344, .555), (.127, .111), (.007 * sniff + .019 * lean, -.012 * sniff - .024 * stop))
    chew = hold(t, 2.75, 5.06) * sin(tau * 6.5 * t)
    bend(plate, (.549, .755), (.104, .112), (.014 * stop, .006 * chew - .032 * stop))
    bend(plate, (.498, .830), (.1, .085), (-.012 * lean, -.012 * stop))
    if 5.08 < t < 5.94:
        age = (t - 5.08) / .86
        for dx, dy, size, tint in values(425, 17):
            x = .56 + (dx - .46) * age * .31
            y = .84 - .14 * dy * sin(pi * age) + .10 * age**2
            plate.oval(x, y, .006 * size, .003 * size,
                       (238, round(154 + 60 * tint), 60, round(218 * (1 - age))))


def forearm(plate: Plate, elbow: Point, wrist: Point, tint: int) -> None:
    x, y = elbow
    wx, wy = wrist
    dx, dy = wx - x, wy - y
    length = (dx**2 + dy**2)**.5
    nx, ny = -dy / length, dx / length
    tone = ((218, 152, 90), (202, 133, 74), (171, 110, 66))[tint]
    outline = ((x - .011 * nx, y - .018 * ny),
               (x + .28 * dx - .012 * nx, y + .28 * dy - .016 * ny),
               (wx - .005 * nx, wy - .008 * ny),
               (wx + .004 * nx, wy + .009 * ny),
               (x + .23 * dx + .011 * nx, y + .23 * dy + .016 * ny),
               (x + .010 * nx, y + .011 * ny))
    plate.polygon(outline, (*tone, 255))
    plate.line(outline[:3], (tone[0] - 42, tone[1] - 41, tone[2] - 27, 215), .005)
    plate.line([outline[4], (x + .54 * dx, y + .54 * dy), (wx, wy)], (244, 181, 112, 128), .006)
    for along, across, dash, shade in values(191 + tint, 14):
        sx = x + along * dx + (across - .5) * .012 * nx
        sy = y + along * dy + (across - .5) * .015 * ny
        plate.line([(sx, sy), (sx + dx * dash * .08, sy + dy * dash * .08)],
                   (tone[0] - 29, tone[1] - 21, tone[2] - 9, round(90 * shade)), .002)


def saufbier(plate: Plate, t: float) -> None:
    tap = max(pulse(t, 1.25, .15), .60 * pulse(t, 1.59, .12))
    bend(plate, (.410, .495), (.105, .104), (-.012 * tap, .031 * tap))
    laugh = hold(t, 8.15, 8.81, .18, .35)
    bend(plate, (.342, .525), (.134, .17), (-.010 * laugh * sin(tau * 3.1 * t), -.006 * laugh))
    for i, (shoulder, mouth, resting) in enumerate((
        ((.539, .559), (.537, .456), (.542, .746)),
        ((.720, .617), (.689, .531), (.650, .756)),
    ), start=1):
        delay = (.0, .14, .38)[i]
        sip = 4.6 + delay
        pour = hold(t, sip, sip + .49, .22, .27)
        chuckle = hold(t, 8.07 + delay, 8.71 + delay, .15, .29)
        xs, ys = shoulder
        mouth_x, mouth_y = mouth
        bend(plate, (mouth_x - .017, mouth_y - .025), (.054, .092),
             (.012 * pour, -.012 * pour + .008 * chuckle * sin(tau * 3.8 * t)))
        tremor = .0018 * sin(tau * 1.6 * t + i)
        direction = -1 if i == 2 else 1
        tilt = track(t, ((0., (0., 0.)), (3.25, (.43 * direction, 0.)),
                         (4.1, (0., 0.)), (sip + .22, (1.10 * direction, 0.)),
                         (sip + .55, (1.2 * direction, 0.)), (sip + .78, (0., 0.))))[0]
        touch_x = .554 if i == 1 else .616
        x, y = track(t, ((0., resting), (1.55 + delay, resting),
                         (2.41 + delay, (xs + .027, ys + .030)),
                         (3.25, (touch_x, .552)), (3.67, (touch_x + .025 * (i - 1), .534)),
                         (sip, (mouth_x + .038 * direction, mouth_y + .052)),
                         (sip + .27, (mouth_x - .061 * direction, mouth_y + .023)),
                         (sip + .51, (mouth_x - .061 * direction, mouth_y + .023)),
                         (sip + .92, (xs + .041, ys + .079)), (6.7 + delay, resting)))
        y += tremor
        grip = hold(t, 1.51 + delay, 6.67 + delay, .29, .18)
        if grip > .015:
            elbow = (xs + (.032 if i < 2 else .026), ys + (.057 if i < 2 else .032))
            wrist = (x, y + .012)
            hand_reach = abs(wrist[0] - elbow[0]) + abs(wrist[1] - elbow[1])
            if hand_reach > .025:
                forearm(plate, elbow, wrist, i)
        if grip < .2:
            plate.oval(x, y + .037, .017, .004, (71, 48, 34, 99))
        bottle(plate, x, y, tilt, i % 2 == 0)
        if grip > .015:
            plate.oval(x - .002, y + .012, .0105, .013, (210, 142, 86, 255))
            for n in range(3):
                fy = y + .005 + n * .006
                plate.line([(x - .009, fy), (x + .006, fy - .002)], (244, 174, 110, 255), .002)
    for dx, dy, shape, tint in values(312, 37):
        age = (t - 3.25 - .16 * dx) / (.36 + .45 * shape)
        if 0. < age < 1.:
            x = .55 + (dx - .46) * age * .22
            y = .50 - .12 * dy * sin(pi * age) + .05 * age**2
            plate.oval(x, y, .004 * shape + .001, .003 + .002 * tint, (255, 226, 159, round(209 * (1 - age))))


def dust(plate: Plate, x: float, y: float, age: float, spread: float, seed: int) -> None:
    layers = Plate(plate.image)
    cloud = sin(pi * age) ** .65
    layers.oval(x + spread * .07 * age, y - spread * age * .53, spread * (.18 + .41 * age),
                spread * (.10 + .37 * age), (143, 125, 100, round(142 * cloud)))
    for side, climb, size, tint in values(seed, 74):
        grow = 1. - exp(-4.7 * age)
        drift = (side - .47) * spread * (grow + .6 * age)
        radius = spread * grow * (.09 + .25 * size)
        gray = round(88 + 126 * tint)
        alpha = round((54 + 62 * tint) * grow * (1. - age)**.78)
        layers.oval(x + drift + spread * .15 * age, y - climb * spread * (grow + age), radius,
                    radius * (.72 + .18 * climb), (gray, round(.87 * gray), round(.70 * gray), alpha))
    layers.finish(.015)


def spreng(plate: Plate, t: float) -> None:
    note = pulse(t, 2.30, .34)
    signal = hold(t, 4.10, 5.64, .39, .45)
    jolt = pulse(t, 6.27, .19)
    look = hold(t, 8.02, 10.03, .38, .47)
    bend(plate, (.158, .224), (.159, .231),
         (.018 * note + .028 * signal - .030 * jolt + .015 * look, .016 * note + .063 * jolt))
    bend(plate, (.23, .541), (.227, .240), (-.024 * signal - .035 * jolt, -.040 * signal + .037 * jolt))
    bend(plate, (.909, .300), (.08, .14), (-.015 * signal + .02 * jolt - .023 * look, .031 * jolt))
    bend(plate, (.858, .535), (.111, .231), (.042 * jolt, .032 * jolt))
    flutter = .007 * sin(tau * 1.1 * t) + .040 * jolt * sin(tau * 4.4 * (t - 6.2))
    bend(plate, (.681, .592), (.322, .096), (0., flutter))
    flare = pulse(t, 6.24, .080)
    if flare > .01:
        tinted_light(plate.image, .569, .735, .45, (255, 187, 99, round(239 * flare)))
    after = beat(t, 6.39, .65)
    if after:
        shade = Plate(plate.image)
        shade.oval(.568, .766, .114, .044, (70, 53, 46, round(161 * after)))
        shade.oval(.428, .190, .047, .021, (43, 35, 29, round(151 * after)))
        shade.finish(.013)
    for start, stop, width, seed in ((6.2, 10.6, .46, 441), (10.30, 13.53, .18, 448)):
        age = (t - start) / (stop - start)
        if 0. < age < 1.:
            dust(plate, .569, .783, age, width, seed)
    for start, vigor, seed in ((6.22, 1., 212), (6.65, .60, 213), (10.30, .29, 215)):
        for dx, dy, size, tint in values(seed, 39):
            age = (t - start - .16 * dy) / (.64 + .78 * size)
            if not 0. < age < 1.:
                continue
            x = .569 + (dx - .5) * age * .83 * vigor
            y = .753 - dy * .57 * vigor * sin(pi * age) + .16 * age**2
            length = (.005 + size * .016) * vigor
            plate.line([(x, y), (x + length * cos(dx + 11 * age), y + length * sin(9 * age))],
                       (221, round(129 + 53 * tint), 85, round((1 - age) * (76 + 158 * tint))))


def stink(plate: Plate, t: float) -> None:
    recoil = pulse(t, 1.50, .24)
    check = hold(t, 2.2, 2.83)
    turn = hold(t, 6.65, 7.67, .31, .57)
    peak = pulse(t, 8.64, .42)
    fans = sum(pulse(t, moment, .22) for moment in (3.50, 4.4, 5.20, 8.50, 9.04))
    bend(plate, (.136, .335), (.123, .161), (-.038 * recoil, -.016 * recoil))
    bend(plate, (.152, .349), (.078, .177), (.044 * fans, -.018 * fans))
    bend(plate, (.344, .379), (.093, .129), (-.017 * recoil + .020 * check, -.028 * turn))
    bend(plate, (.279, .560), (.141, .163), (-.023 * recoil - .030 * turn, .028 * peak))
    bend(plate, (.512, .477), (.164, .168),
         (.037 * recoil + .044 * turn + .016 * fans, -.018 * fans + .017 * peak))
    bend(plate, (.527, .599), (.123, .196), (.032 * turn, -.020 * recoil))
    stream = .55 + .38 * beat(t, 1.17, .49) + .54 * peak
    air = Plate(plate.image)
    for start, phase, size, fade in values(97, 70):
        age = (start + t * (.28 + .18 * fade)) % 1.
        x = .815 - (.40 + .15 * peak) * age
        y = .307 + (.055 + .03 * phase) * sin(tau * (age * .8 + phase * .31)) + age * .12
        radius = (.007 + .028 * size) * (.35 + age) * stream
        opacity = round((35 + 36 * size) * sin(pi * age) * stream)
        air.oval(x, y, 1.64 * radius, radius, (180, 160 + round(29 * fade), 83, opacity))
    for wisp in range(3):
        particles = []
        for i in range(26):
            age = i / 25
            x = .824 - .36 * age - .07 * peak * age
            y = .294 + .026 * wisp + .055 * age + .041 * sin(tau * age * 1.7 - t * 2.5 + wisp * .5)
            particles.append((x, y))
        air.line(particles, (192, 173, 100, round(52 * stream)), .017)
    drifting_vapor(air, .84, .623, t * .52, 61, (174, 146, 83), round(33 * stream), .47)
    air.finish(.018)
    reflection(plate, .455, .29, .60 * t, .30, .085, 82)


def tuschel(plate: Plate, t: float) -> None:
    first_reply = hold(t, 5.00, 8.50, .36, .46)
    rebuttal = hold(t, 11.25, 14.35, .31, .41)
    speech = first_reply * (.45 + .55 * sin(tau * 3.49 * t)**2) + rebuttal * (.41 + .59 * sin(tau * 2.83 * t + 1.))
    offer = hold(t, 4.2, 15.50, .37, .40)
    glance = hold(t, 8.77, 10.12, .35, .38)
    wobble = pulse(t, 10.05, .19) + pulse(t, 10.4, .14)
    breathing = sin(4.1 * t)
    bend(plate, (.451, .341), (.126, .202),
         (.022 * first_reply - .029 * rebuttal - .028 * glance + .004 * breathing,
          -.018 * first_reply - .024 * wobble + .005 * breathing))
    bend(plate, (.602, .186), (.122, .134), (.005 * sin(3.8 * t), .003 * sin(4.1 * t)))
    bend(plate, (.47, .388), (.061, .065), (-.005 * speech, .010 * speech))
    bend(plate, (.417, .288), (.044, .049), (0., -.009 * wobble))
    for x, y, width, offset in ((.411, .663, .100, 0.), (.571, .729, .105, .28)):
        palm = max(pulse(t, 5.48 + offset, .31), pulse(t, 6.89 + offset, .48),
                   pulse(t, 8.03 + offset, .27), pulse(t, 11.76 + offset, .32),
                   pulse(t, 12.63 + offset, .45), pulse(t, 13.65 + offset, .37))
        lower = hold(t, 15.35 + offset, 17.6, .51, .33)
        bend(plate, (x, y), (width, .166), ((x - .50) * .42 * palm, -.055 * palm + .045 * lower))
    bend(plate, (.305, .542), (.095, .118),
         (.028 * offer + .011 * first_reply, -.028 * offer + .008 * rebuttal))
    bend(plate, (.643, .525), (.101, .133),
         (-.024 * offer - .021 * rebuttal, -.014 * offer - .017 * rebuttal))
    bend(plate, (.191, .690), (.136, .169), (.018 * offer, -.016 * offer))
    bend(plate, (.170, .488), (.076, .097), (.010 * offer - .010 * glance, .009 * rebuttal))
    bend(plate, (.754, .407), (.101, .115),
         (.013 * wobble, -.008 * wobble + .015 * pulse(t, 16.52, .33)))
    for start, x in ((2.0, .83), (3.05, .10), (10.05, .83), (10.4, .70), (16.6, .89)):
        flash = pulse(t, start, .052)
        if flash > .035:
            tinted_light(plate.image, x, .49, .48, (255, 236, 198, round(204 * flash)))
    for start in (1.73, 2.78, 9.80, 10.20, 16.31):
        lamp = hold(t, start, start + .30, .05, .12)
        if lamp > .03:
            plate.oval(.738, .366, .006, .005, (235, 103, 55, round(240 * lamp)))


_INCIDENTS: dict[str, Callable[[Plate, float], None]] = {
    "miss": miss, "pleite": pleite, "ratten": ratten, "saufbier": saufbier,
    "spreng": spreng, "stink": stink, "tuschel": tuschel,
}


def render_incident(plate: Plate, name: str, progress: float) -> None:
    _INCIDENTS[name](plate, progress * duration(name))
