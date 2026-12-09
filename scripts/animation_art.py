"""Author the actor sheets and expand the motion controls used by the game."""
from collections import Counter
import json
import math
from pathlib import Path
from typing import TypedDict

from PIL import Image, ImageDraw

from utility_animation import (
    FRAME_SIZES as UTILITY_FRAME_SIZES, GALLERY_SIZE as UTILITY_GALLERY_SIZE,
    SCALE as UTILITY_SCALE, SEQUENCES as UTILITY_SEQUENCES,
    gallery_position as utility_position, utility_frame,
)
from venue_animation import FRAME_SIZES as VENUE_FRAME_SIZES, SEQUENCES as VENUE_SEQUENCES, venue_frame
from resort_animation import (
    BLANK_FRAMES, FRAME_SIZES as RESORT_FRAME_SIZES, RESORT_SEQUENCES,
    TENNIS_SEQUENCES, TENNIS_SIZES, WIREFRAMES, resort_frame,
)



SHEETS = {3:"GRANIM2",5:"AUTO",11:"GROUNDAN"}
LEGACY_UTILITY_EXTENT = (632, 610)


def pack_frames(sizes: dict[int, tuple[int, int]], width: int, y: int, bank: int) -> dict[int, tuple[int, ...]]:
    x = row_height = 0
    rows = {}
    for frame, (sprite_width, height) in sorted(sizes.items(),
                                                 key=lambda item: -item[1][1]):
        if x + 2 * sprite_width > width:
            x, y, row_height = 0, y + row_height, 0
        rows[frame] = (height, sprite_width, x, y, x + sprite_width, y, 0, 0, 0, 0, bank)
        x += 2 * sprite_width
        row_height = max(height, row_height)
    return rows


UTILITY_METRICS = pack_frames(UTILITY_FRAME_SIZES, *LEGACY_UTILITY_EXTENT, 3)
VENUE_METRICS = pack_frames(VENUE_FRAME_SIZES, 632, max(row[3] + row[0] for row in UTILITY_METRICS.values()), 3)
RESORT_METRICS = pack_frames(RESORT_FRAME_SIZES, 632, max(row[3] + row[0] for row in VENUE_METRICS.values()), 3)
SECONDARY_METRICS = UTILITY_METRICS | VENUE_METRICS | RESORT_METRICS
TENNIS_METRICS = pack_frames(TENNIS_SIZES, 560, 354, 11)
SECONDARY_ATLAS_HEIGHT = max(row[3] + row[0] for row in SECONDARY_METRICS.values())
ACTIVITY_ATLAS_HEIGHT = max(row[3] + row[0] for row in TENNIS_METRICS.values())
EXTENTS = {3:(632,SECONDARY_ATLAS_HEIGHT),5:(632,612),11:(560,ACTIVITY_ATLAS_HEIGHT)}
SECONDARY_SEQUENCES = UTILITY_SEQUENCES + VENUE_SEQUENCES + RESORT_SEQUENCES + WIREFRAMES
SECONDARY_FRAME_SIZES = UTILITY_FRAME_SIZES | VENUE_FRAME_SIZES | RESORT_FRAME_SIZES


def secondary_gallery_layout() -> tuple[dict[int, tuple[int, int]], tuple[int, int]]:
    positions = {frame: utility_position(sequence, phase) for sequence, group in enumerate(UTILITY_SEQUENCES)
                 for phase, frame in enumerate(group)}
    gallery_width, top = UTILITY_GALLERY_SIZE
    for group in SECONDARY_SEQUENCES[len(UTILITY_SEQUENCES):]:
        width = max(SECONDARY_FRAME_SIZES[frame][0] for frame in group)
        height = max(SECONDARY_FRAME_SIZES[frame][1] for frame in group)
        columns = min(10, len(group))
        gallery_width = max(gallery_width, columns * width)
        for phase, frame in enumerate(group):
            row, column = divmod(phase, columns)
            positions[frame] = column * width, top + row * height
        top += math.ceil(len(group) / columns) * height
    return positions, (gallery_width, top)


SECONDARY_POSITIONS, SECONDARY_GALLERY_SIZE = secondary_gallery_layout()
PRICE_BACKGROUND = (28, 112)
ACTIVITY_SEQUENCES = (range(24, 34), range(35, 47), range(48, 60))
SPORT_SEQUENCES = ACTIVITY_SEQUENCES + TENNIS_SEQUENCES
SPORT_GALLERY_SIZE = (620, 160)
AIRCRAFT_FRAMES = range(107, 155)
ROAD_FRAMES = range(155, 203)
HELICOPTER_FRAMES = range(408, 432)
WINDSURF_FRAMES = range(291, 307)
HARBOR_FRAMES = range(307, 331)
DEMOLITION_FRAMES = range(331, 339)
BULLDOZER_FRAMES = range(60, 68)
VEHICLE_SEQUENCES = (
    *(range(start, start + 8) for start in range(HARBOR_FRAMES.start, HARBOR_FRAMES.stop, 8)),
    DEMOLITION_FRAMES, BULLDOZER_FRAMES,
    *(range(start, start + 8) for start in range(AIRCRAFT_FRAMES.start, ROAD_FRAMES.stop, 8)),
    *(range(start, start + 8) for start in range(HELICOPTER_FRAMES.start, HELICOPTER_FRAMES.stop, 8)),
    *(range(start, start + 8) for start in range(WINDSURF_FRAMES.start, WINDSURF_FRAMES.stop, 8)),
)
HARBOR_SCALE = 4
COLORS = ("#d0a059","#608aa1","#b1554a","#73a075","#9e76a1","#ddd2ad")


class Layout(TypedDict):
    banks: list[tuple[int,int]]
    roads: list[list[tuple[int,int,int,tuple[int,int],tuple[int,int]]]]
    rail: list[list[tuple[int,int,tuple[int,int],tuple[int,int]]]]
    compact: list[list[tuple[int,int,tuple[int,int],tuple[int,int]]]]
    route_states: list[list[int]]


LAYOUT: Layout = json.loads((Path(__file__).resolve().parents[1]/"data"/"animation-layout.json").read_text())


def metrics() -> list[tuple[int,...]]:
    offsets: Counter[int] = Counter()
    rows = []
    for count,original_bank in LAYOUT["banks"]:
        bank = 3 if original_bank == 7 else original_bank
        side = 32 if bank == 11 else 20
        cols = EXTENTS[bank][0]//(side*2)
        for _ in range(count):
            i = offsets[bank]
            x,y = i%cols*side*2,i//cols*side
            rows.append((side,side,x,y,x+side,y,0,0,0,0,bank))
            offsets[bank] += 1
    # Actor kind 1 draws bitmap text instead of a sprite and uses frame zero to restore the background.
    height, width = PRICE_BACKGROUND
    bank = rows[0][-1]
    y = EXTENTS[bank][1] - height
    assert all(row[3] + row[0] <= y for row in rows if row[-1] == bank)
    rows[0] = (height, width, 0, y, width, y, 0, 0, 0, 0, bank)
    for frame, row in (SECONDARY_METRICS | TENNIS_METRICS).items():
        rows[frame] = row
    assert len(rows) == 683 and all(y+h <= EXTENTS[bank][1] for h,_,_,y,*_,bank in rows)
    return rows


def draw_actor(frame: int, side: int) -> tuple[Image.Image, Image.Image]:
    color = Image.new("RGB",(side,side))
    silhouette = Image.new("1",color.size)
    pixels = ImageDraw.Draw(color)
    outline = ImageDraw.Draw(silhouette)
    tint = COLORS[(frame//8)%len(COLORS)]
    if 96 <= frame < 107:
        width = min(side-2, 13+frame%7)
        left = (side-width)//2
        center = side//2
        body = (left,center-2,left+width,center+4)
        fin = [(center-4,center-1),(center+1,center-7),(center+3,center+1)]
        outline.ellipse(body,fill=1)
        pixels.ellipse(body,fill="#3c6579")
        outline.polygon(fin,fill=1)
        pixels.polygon(fin,fill="#638c9d")
    elif 72 <= frame < 96 or 219 <= frame < 232:
        center = side//2
        radius = 3+frame%8
        burst = [(center,center-radius),(center+radius//3,center-radius//3),
                 (center+radius,center),(center+radius//3,center+radius//3),
                 (center,center+radius),(center-radius//3,center+radius//3),
                 (center-radius,center),(center-radius//3,center-radius//3)]
        outline.polygon(burst,fill=1)
        pixels.polygon(burst,fill="#dc7348")
        pixels.ellipse((center-2,center-2,center+2,center+2),fill="#f6d27b")
    elif 68 <= frame < 72:
        # Maintenance tractor.
        body = [(2,12),(5,7),(13,6),(18,10),(18,14),(12,17),(4,16)]
        window = [(5,9),(8,7),(13,7),(15,9),(11,11)]
        if frame%4 in (2,3):
            body = [(side-1-x,y) for x,y in body]
            window = [(side-1-x,y) for x,y in window]
        outline.polygon(body,fill=1)
        pixels.polygon(body,fill=tint)
        pixels.polygon(window,fill="#b9dce1")
        for x in (5,14):
            outline.ellipse((x-2,13,x+1,16),fill=1)
            pixels.ellipse((x-2,13,x+1,16),fill="#292d31",outline="#798792")
    else:
        # Small guests, workers, and activity markers keep a sharp cutout.
        x,y = side//2,side//2
        stride = frame%3-1
        head = (x-2,y-6,x+2,y-2)
        outline.ellipse(head,fill=1)
        pixels.ellipse(head,fill="#e9bb8d")
        for draw,tone in ((outline,1),(pixels,tint)):
            draw.line((x,y-2,x+stride,y+3),fill=tone,width=4)
            draw.line((x-2,y,x+stride-1,y+3),fill=tone,width=2)
        for draw,tone in ((outline,1),(pixels,"#3f4a56")):
            draw.line((x+stride,y+2,x-2-stride,y+6),fill=tone,width=2)
            draw.line((x+stride,y+2,x+2+stride,y+6),fill=tone,width=2)
    mask = Image.new("RGB",color.size,"white")
    mask.paste("black",mask=silhouette)
    return color,mask


def sprite_axes(direction: int) -> tuple[float, float]:
    _, _, start, end = LAYOUT["compact"][direction][0]
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    return dx / length, dy / length


def harbor_frame(frame: int, side: int) -> Image.Image:
    vessel, direction = divmod(frame - HARBOR_FRAMES.start, 8)
    forward_x, forward_y = sprite_axes(direction)
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)

    def point(forward: float, across: float, lift: float = 0) -> tuple[int, int]:
        x = side / 2 + forward * forward_x - across * forward_y
        y = side / 2 + 1.25 + forward * forward_y + across * forward_x - lift
        return round(x * scale), round(y * scale)

    def shape(points: tuple[tuple[float, float], ...], color: str, lift: float = 0) -> None:
        draw.polygon([point(x, y, lift) for x, y in points], fill=color)

    hull = ((-5, -2.6), (3, -2.6), (6.5, 0), (3, 2.6), (-5, 2.6), (-6, 1.6), (-6, -1.6))
    draw.line((point(-7.25, -3.2), point(-3, -1.8), point(-7.25, 3.2)), fill="#c3dfdc", width=scale)
    shape(hull, ("#35576a", "#8e573e", "#49786f")[vessel])
    shape(hull, ("#e4dfc7", "#deb181", "#f0d39c")[vessel], 1.3)
    if vessel == 2:
        draw.polygon((point(-2, 0, 2), point(3, 0, 2), point(-2, 0, 8.5)), fill="#faf1dc")
        draw.line((point(-2, 0, 1.5), point(-2, 0, 8.5)), fill="#67544c", width=scale)
    else:
        shape(((-3, -1.7), (1.7, -1.7), (1.7, 1.7), (-3, 1.7)), "#557688", 2)
        roof = ((-3, -1.5), (1.6, -1.5), (1.6, 1.5), (-3, 1.5))
        shape(roof, "#e8e7dd" if vessel == 0 else "#678d88", 3.8)
        if vessel == 0:
            draw.line((point(-2, 0, 3.8), point(-2, 0, 5.5)), fill="#9d614c", width=2 * scale)
    return image


def demolition_frame(frame: int, side: int) -> Image.Image:
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)
    stage = (frame - DEMOLITION_FRAMES.start) / (len(DEMOLITION_FRAMES) - 1)
    spread = math.sin(math.pi * (.18 + stage * .72))
    for x, y, radius, color in (
        (10, 14, 5.5, "#9e8166"), (7, 13, 4.8, "#bb9d7c"),
        (13, 12, 5, "#c5a98b"), (10, 10, 4.8, "#d4b89a"),
        (7, 10, 3.4, "#dec5a4"), (12, 8, 3.3, "#e1c9a8"),
    ):
        x += (x - 10) * stage * .8
        y -= stage * 4
        r = radius * (.3 + .7 * spread)
        draw.ellipse(tuple(round(v * scale) for v in (x-r, y-r*.75, x+r, y+r*.75)), fill=color)
    for x, y in ((4, 14), (15, 14), (12, 17), (8, 16)):
        start = round((x + (x - 10) * stage * .45) * scale)
        top = round((y + stage * 1.2) * scale)
        draw.rectangle((start, top, start + scale, top + scale // 2), fill="#776354")
    return image


def bulldozer_frame(frame: int, side: int) -> Image.Image:
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)

    def shape(points: tuple[tuple[int, int], ...], fill: str) -> None:
        draw.polygon([(x * scale, y * scale) for x, y in points], fill=fill)

    shape(((2, 12), (12, 12), (14, 14), (13, 17), (3, 17), (1, 15)), "#36444a")
    for i in range(5):
        x = 3 + 2*i
        y = 13 + (frame + i) % 3
        draw.rectangle((x * scale, y * scale, (x + 1) * scale, (y + 1) * scale), fill="#697a79")
    shape(((2, 10), (14, 10), (14, 13), (2, 13)), "#d5a453")
    shape(((3, 10), (3, 6), (9, 6), (11, 10)), "#c89547")
    shape(((4, 7), (8, 7), (9, 10), (4, 10)), "#4c6f76")
    shape(((12, 11), (17, 13), (17, 15), (12, 13)), "#a9753f")
    shape(((16, 10), (19, 11), (18, 16), (16, 16)), "#d9b477")
    shape(((16, 15), (18, 15), (18, 16), (16, 16)), "#ac8752")
    return image


def aircraft_frame(frame: int, side: int) -> Image.Image:
    row, direction = divmod(frame - AIRCRAFT_FRAMES.start, 8)
    tier = row % 3
    shadow = row >= 3
    forward_x, forward_y = sprite_axes(direction)
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)
    span, nose, taper = ((5.5, 6, 0.5), (7, 7, 1.5), (8, 8, 3))[tier]
    trim = ("#bd7344", "#458f88", "#447182")[tier]

    def polygon(points: tuple[tuple[float, float], ...], color: str) -> None:
        draw.polygon([
            (round((side / 2 + along * forward_x - across * forward_y) * scale),
             round((side / 2 + along * forward_y + across * forward_x) * scale))
            for along, across in points
        ], fill="#475149" if shadow else color)

    polygon(((-4.5, -1), (-6, -span * 0.38), (-5, -span * 0.38), (-2.5, -1),
             (-2.5, 1), (-5, span * 0.38), (-6, span * 0.38), (-4.5, 1)), trim)
    polygon(((2, -1), (1 - taper, -span), (-1 - taper, -span), (-2, -1),
             (-2, 1), (-1 - taper, span), (1 - taper, span), (2, 1)), "#adbfc3")
    for wing in (-1, 1):
        if tier:
            offset = wing * span * 0.5
            polygon(((1.5, offset - 0.75), (2, offset + 0.5),
                     (-1.5, offset + 0.75), (-2, offset - 0.5)), trim)
    polygon(((-6.25, 0), (-3, -0.9), (nose - 2, -1.25), (nose, -0.4),
             (nose, 0.4), (nose - 2, 1.25), (-3, 0.9)), "#f0ead8")
    polygon(((nose - 2.7, -1), (nose - 1.7, -0.65),
             (nose - 1.7, 0.65), (nose - 2.7, 1)), "#36556a")
    return image


def road_frame(frame: int, side: int) -> Image.Image:
    vehicle, direction = divmod(frame - ROAD_FRAMES.start, 8)
    forward_x, forward_y = sprite_axes(direction)
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)
    tail, nose, half, roof_start, roof_end, lift, paint = (
        (-5.2, 5.3, 2.5, -2.8, 1.8, 2.5, "#ba6550"),
        (-6, 6, 2.8, -3.8, 2.2, 2.7, "#dca64f"),
        (-7.6, 7.6, 3.1, -6.7, 6.2, 3.5, "#54887c"),
        (-6.4, 6.1, 2.9, -5.8, 2.2, 3.5, "#d5d1bc"),
        (-5.8, 6.2, 2.6, -4.7, 2, 2.6, "#5b88a8"),
        (-6.8, 6.4, 2.8, -1.8, 3.4, 3, "#ae7053"),
    )[vehicle]

    def corners(back: float, front: float, left: float, right: float, height: float) -> list[tuple[int, int]]:
        return [
            (round((side / 2 + along * forward_x - across * forward_y) * scale),
             round((side / 2 + 1 + along * forward_y + across * forward_x - height) * scale))
            for along, across in ((back, left), (front, left), (front, right), (back, right))
        ]

    for axle in (tail + 2.1, nose - 2.1):
        draw.polygon(corners(axle - 0.9, axle + 0.9, -half - 0.4, half + 0.4, 0), fill="#29363b")
    low = corners(tail, nose, -half, half, 0)
    body = corners(tail, nose, -half, half, 1.5)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        draw.polygon((low[a], low[b], body[b], body[a]), fill="#44565c")
    draw.polygon(body, fill=paint)
    if vehicle == 5:
        draw.polygon(corners(tail + 0.7, roof_start, -half + 0.5, half - 0.5, 1.55), fill="#514f47")
    width = half - 0.5
    glass = corners(roof_start - 0.55, roof_end + 0.9, -width, width, 1.5)
    roof = corners(roof_start, roof_end, -width, width, lift)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        draw.polygon((glass[a], glass[b], roof[b], roof[a]), fill="#344f61")
    draw.polygon(roof, fill=paint)
    if vehicle == 1:
        draw.polygon(corners(-0.8, 0.8, -0.6, 0.6, lift + 0.5), fill="#f5e8bc")
    if vehicle == 2:
        draw.polygon(corners(roof_start + 0.6, roof_end - 0.6, -1.5, 1.5, lift + 0.2), fill="#d2d4bd")
    for across in (-width, width - 0.6):
        draw.polygon(corners(nose - 0.8, nose, across, across + 0.6, 1.6), fill="#fff0bf")
        draw.polygon(corners(tail, tail + 0.6, across, across + 0.6, 1.6), fill="#c63e30")
    return image


def helicopter_frame(frame: int, side: int) -> Image.Image:
    phase, direction = divmod(frame - HELICOPTER_FRAMES.start, 8)
    shadow = phase == 2
    forward_x, forward_y = sprite_axes(direction)
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)

    def point(along: float, across: float, lift: float = 0) -> tuple[int, int]:
        return (round((side / 2 + along * forward_x - across * forward_y) * scale),
                round((side / 2 + 1 + along * forward_y + across * forward_x - lift) * scale))

    def body(*coordinates: tuple[float, float], color: str) -> None:
        draw.polygon([point(along, across) for along, across in coordinates],
                     fill="#475149" if shadow else color)

    body((-8, -0.6), (-6, -0.8), (0, -1.4), (0, 1.4), (-6, 0.5), (-8, 0.8), color="#993d31")
    body((-8, -0.1), (-8, -2), (-6, -1), (-6, 1), color="#e4ad63")
    if not shadow:
        for skid in (-2.2, 2.2):
            draw.line((point(-1.8, skid, -1), point(4.4, skid, -1)), fill="#394b52", width=scale)
    body((-2.7, 0), (-0.8, -2.3), (4.2, -2.5), (6.4, -1), (6.4, 1),
         (4.2, 2.5), (-0.8, 2.3), color="#e3b167")
    if not shadow:
        body((2.6, -2.1), (4, -1.9), (5.9, -0.9), (5.9, 0.9),
             (4, 1.9), (2.6, 2.1), color="#3d626e")
        body((-0.9, -1.7), (1.8, -1.8), (1.8, -0.7), (-0.9, -0.6), color="#f1dbc3")
    center_x, center_y = point(0.7, 0, 0 if shadow else 2.5)
    dx, dy = ((5.8, 2.5) if phase == 1 else (7.2, -1.6))
    for x, y in ((dx, dy), (-dy, dx * 0.42)):
        draw.line((center_x - x * scale, center_y - y * scale,
                   center_x + x * scale, center_y + y * scale),
                  fill="#475149" if shadow else "#aebdc0", width=round(scale * 0.65))
    return image


def windsurf_frame(frame: int, side: int) -> Image.Image:
    rider, direction = divmod(frame - WINDSURF_FRAMES.start, 8)
    forward_x, forward_y = sprite_axes(direction)
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)
    sail, panel = (("#f2c163", "#cb6c50"), ("#b6dfc8", "#5e7eab"))[rider]

    def point(along: float, across: float = 0, lift: float = 0) -> tuple[int, int]:
        return (round((side / 2 + along * forward_x - across * forward_y) * scale),
                round((side / 2 + 2.5 + (along * forward_y + across * forward_x) * 0.72 - lift) * scale))

    for offset in (-2.3, 2.3):
        draw.line((point(-7.5, offset), point(-4.8, offset * 0.6), point(-2)),
                  fill="#b1d7cd", width=round(scale * 0.7))
    draw.polygon((point(-5.4), point(-4.3, -1.3), point(4, -0.9), point(5.8),
                  point(4, 0.9), point(-4.3, 1.3)), fill="#e9e4ce")
    draw.line((point(-3.5), point(3.4)), fill=panel, width=scale)
    sail_foot = point(1.5)
    sail_head = point(0.6, -0.7, 8.5)
    sail_edge = point(-4.4, -0.8, 1.4)
    draw.polygon((sail_foot, sail_head, sail_edge), fill=sail)
    draw.polygon((point(0.8, -0.5, 4.6), point(-2.6, -0.8, 4.0), sail_edge, sail_foot),
                 fill=panel)
    draw.line((sail_foot, sail_head), fill="#3d5664", width=round(scale * 0.65))
    feet = point(-0.9, 0.6)
    hip = point(-1.8, 1.1, 2)
    shoulder = point(-2.1, 1.35, 4.1)
    head_x, head_y = point(-2.2, 1.2, 5)
    radius = round(scale * 0.8)
    draw.line((feet, hip, shoulder), fill="#354a58", width=round(scale * 1.25))
    draw.line((shoulder, point(0.8, -0.4, 3.8)), fill="#e3b084", width=scale)
    draw.ellipse((head_x - radius, head_y - radius, head_x + radius, head_y + radius),
                 fill="#e9bf91", outline="#514a41")
    return image


def activity_frame(sequence: int, frame: int, side: int) -> Image.Image:
    scale = HARBOR_SCALE
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)

    def points(*coordinates: tuple[float, float]) -> list[tuple[int, int]]:
        return [(round(x * scale), round(y * scale)) for x, y in coordinates]

    if sequence == 0:
        stride = math.sin(frame * math.tau / 10)
        x = 15 + 5 * stride
        y = 16 + 2 * stride
        hand = x + 4 * math.cos(frame * math.tau / 10)
        draw.ellipse(points((x - 3, y + 5), (x + 3, y + 8)), fill="#505f4d")
        draw.line(points((x, y + 1), (x - 1 - stride, y + 6), (x - 3, y + 7)),
                  fill="#f2dac2", width=scale * 2)
        draw.line(points((x + 1, y + 1), (x + 2 + stride, y + 5), (x + 3, y + 6)),
                  fill="#dbab8a", width=scale * 2)
        draw.polygon(points((x - 2, y - 4), (x + 2, y - 4), (x + 2.5, y + 3),
                            (x - 2.5, y + 3)), fill="#f4e6ce")
        draw.line(points((x, y - 3), (hand, y - 1)), fill="#dbab8a", width=scale * 2)
        draw.line(points((hand, y - 1), (hand + 3, y - 5)), fill="#a0533d", width=scale)
        draw.ellipse(points((hand + 1.5, y - 8), (hand + 5, y - 3.5)),
                     outline="#e9bf67", width=scale)
        draw.ellipse(points((x - 1.5, y - 7), (x + 1.5, y - 3.5)), fill="#e7b28d")
        draw.arc(points((x - 1.8, y - 7), (x + 1.8, y - 3.5)), 180, 350,
                 fill="#304355", width=scale)
    elif sequence == 1:
        x = 8 + 1.35 * frame
        y = 20 - 0.32 * frame
        draw.line(points((x - 6, y + 3), (x - 2, y + 2), (x + 3, y + 1.4)),
                  fill="#94c5bd", width=scale)
        draw.polygon(points((x - 4, y + 1), (x - 0.5, y - 1), (x + 2, y - 5),
                            (x + 2.3, y - 1.2), (x + 4, y + 0.2)), fill="#40687a")
        draw.line(points((x, y - 1), (x + 1.9, y - 4.3)), fill="#6c9ba8", width=scale)
    else:
        swell = math.sin(math.pi * (frame + 1) / 13)
        y = 22 - 7 * swell
        draw.arc(points((2, 16), (29, 25 + frame * 0.2)), 1, 175,
                 fill="#a8d2c8", width=scale)
        draw.ellipse(points((5, y), (26, 21)), fill="#355566")
        draw.polygon(points((8, 19), (13, y + 1), (21, y + 1),
                            (24, y + 4), (18, 21)), fill="#597e89")
        draw.polygon(points((5, 20), (3, 16 + frame / 6), (9, 18), (11, 21)), fill="#355566")
        draw.line(points((19, 20), (24, 19.5), (26, 18.5)), fill="#b1ced0", width=scale)
        if 3 <= frame <= 9:
            spray = 4 + 1.4 * min(frame - 3, 9 - frame)
            draw.line(points((20, y), (20, y - spray), (17, y - spray - 2)),
                      fill="#d3e8dc", width=scale)
            draw.line(points((20, y - 3), (23, y - spray - 1)),
                      fill="#abcfc9", width=scale)
    return image


def native_sprite(master: Image.Image, size: int | tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    if isinstance(size, int):
        size = (size, size)
    native = master.resize(size, Image.Resampling.LANCZOS)
    silhouette = native.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    color = Image.new("RGB", native.size)
    color.paste(native.convert("RGB"), mask=silhouette)
    mask = Image.new("RGB", native.size, "white")
    mask.paste("black", mask=silhouette)
    return color, mask


def actor_sheet(name: str, art: Path) -> Image.Image:
    bank = next(index for index,filename in SHEETS.items() if filename==name)
    sheet = Image.new("RGB",EXTENTS[bank])
    side = 20 * HARBOR_SCALE
    harbor_master = Image.new("RGBA", (8 * side, 3 * side))
    effects_master = Image.new("RGBA", (8 * side, len(VEHICLE_SEQUENCES) * side))
    activity_side = 32 * HARBOR_SCALE
    activity_master = Image.new("RGBA", (12 * activity_side, 3 * activity_side))
    activity_frames = {
        frame: (row, column)
        for row, sequence in enumerate(ACTIVITY_SEQUENCES)
        for column, frame in enumerate(sequence)
    }
    secondary_frames = {frame: (sequence, phase) for sequence, group in enumerate(SECONDARY_SEQUENCES)
                        for phase, frame in enumerate(group)}
    gallery_width, gallery_height = SECONDARY_GALLERY_SIZE
    secondary_master = None
    if bank == 3:
        secondary_master = Image.new("RGBA", (gallery_width * UTILITY_SCALE, gallery_height * UTILITY_SCALE))
    sport_master = None
    if bank == 11:
        sport_master = Image.new("RGBA", (SPORT_GALLERY_SIZE[0] * UTILITY_SCALE, SPORT_GALLERY_SIZE[1] * UTILITY_SCALE))
    for frame,(height,width,x,y,mx,my,_,_,_,_,row_bank) in enumerate(metrics()):
        if frame == 0 or frame in BLANK_FRAMES or bank != row_bank:
            continue
        if secondary_master is not None and frame in secondary_frames:
            sequence, phase = secondary_frames[frame]
            if frame in UTILITY_FRAME_SIZES:
                master = utility_frame(sequence, phase)
            elif frame in VENUE_FRAME_SIZES:
                master = venue_frame(sequence - len(UTILITY_SEQUENCES), phase)
            else:
                master = resort_frame(frame)
            gallery_x, gallery_y = SECONDARY_POSITIONS[frame]
            secondary_master.paste(master, (gallery_x * UTILITY_SCALE, gallery_y * UTILITY_SCALE))
            color, mask = native_sprite(master, (width, height))
        elif sport_master is not None and frame in TENNIS_SIZES:
            master = resort_frame(frame)
            tennis_row, tennis_column = divmod(frame - TENNIS_SEQUENCES[0].start, 10)
            sport_master.paste(master, (tennis_column * 62 * UTILITY_SCALE, (96 + tennis_row * 32) * UTILITY_SCALE))
            color, mask = native_sprite(master, (width, height))
        elif frame in activity_frames:
            row, column = activity_frames[frame]
            master = activity_frame(row, column, height)
            activity_master.paste(master, (column * activity_side, row * activity_side))
            color, mask = native_sprite(master, height)
        elif frame in AIRCRAFT_FRAMES:
            master = aircraft_frame(frame, height)
            row, direction = divmod(frame - AIRCRAFT_FRAMES.start, 8)
            effects_master.paste(master, (direction * side, (5 + row) * side))
            color, mask = native_sprite(master, height)
        elif frame in ROAD_FRAMES:
            master = road_frame(frame, height)
            row, direction = divmod(frame - ROAD_FRAMES.start, 8)
            effects_master.paste(master, (direction * side, (11 + row) * side))
            color, mask = native_sprite(master, height)
        elif frame in HELICOPTER_FRAMES:
            master = helicopter_frame(frame, height)
            row, direction = divmod(frame - HELICOPTER_FRAMES.start, 8)
            effects_master.paste(master, (direction * side, (17 + row) * side))
            color, mask = native_sprite(master, height)
        elif frame in WINDSURF_FRAMES:
            master = windsurf_frame(frame, height)
            row, direction = divmod(frame - WINDSURF_FRAMES.start, 8)
            effects_master.paste(master, (direction * side, (20 + row) * side))
            color, mask = native_sprite(master, height)
        elif frame in HARBOR_FRAMES:
            master = harbor_frame(frame, height)
            vessel, direction = divmod(frame - HARBOR_FRAMES.start, 8)
            harbor_master.paste(master, (direction * side, vessel * side))
            color, mask = native_sprite(master, height)
        elif frame in DEMOLITION_FRAMES:
            master = demolition_frame(frame, height)
            effects_master.paste(master, ((frame - DEMOLITION_FRAMES.start) * side, 3 * side))
            color, mask = native_sprite(master, height)
        elif frame in BULLDOZER_FRAMES:
            master = bulldozer_frame(frame, height)
            effects_master.paste(master, ((frame - BULLDOZER_FRAMES.start) * side, 4 * side))
            color, mask = native_sprite(master, height)
        else:
            color,mask = draw_actor(frame,height)
        sheet.paste(color,(x,y))
        sheet.paste(mask,(mx,my))
    if bank == 5:
        harbor_master.save(art / "harbor-fleet.webp", lossless=True)
        effects_master.paste(harbor_master, (0, 0))
        effects_master.save(art / "vehicle-effects.webp", lossless=True)
    if sport_master is not None:
        activity_master.save(art / "island-activities.webp", lossless=True)
        sport_master.paste(activity_master.resize((384 * UTILITY_SCALE, 96 * UTILITY_SCALE),
                                                  Image.Resampling.LANCZOS), (0,0))
        sport_master.save(art / "sport-animations.webp", lossless=True)
    if secondary_master is not None:
        secondary_master.save(art / "secondary-animations.webp", lossless=True)
    return sheet


def actor_preview(name: str, sheet: Image.Image) -> Image.Image:
    sequences = {"GROUNDAN": SPORT_SEQUENCES, "AUTO": VEHICLE_SEQUENCES, "GRANIM2": SECONDARY_SEQUENCES}[name]
    frames = metrics()
    side = frames[sequences[0].start][0]
    if name == "GRANIM2":
        size = SECONDARY_GALLERY_SIZE
    elif name == "GROUNDAN":
        size = SPORT_GALLERY_SIZE
    else:
        size = (side * max(map(len, sequences)), side * len(sequences))
    preview = Image.new("RGBA", size)
    rgb = sheet.convert("RGB")
    for row, sequence in enumerate(sequences):
        for column, frame in enumerate(sequence):
            if frame in BLANK_FRAMES:
                continue
            height, width, x, y, mask_x, mask_y, *_ = frames[frame]
            color = rgb.crop((x, y, x + width, y + height)).convert("RGBA")
            mask = rgb.crop((mask_x, mask_y, mask_x + width, mask_y + height))
            color.putalpha(mask.convert("L").point(lambda value: 255 - value))
            if name == "GRANIM2":
                position = SECONDARY_POSITIONS[frame]
            elif frame in TENNIS_SIZES:
                position = (column * 62, row * 32)
            else:
                position = (column * side, row * side)
            preview.paste(color, position)
    return preview


def fields(values: tuple[int,...] | list[int], width: int) -> str:
    return "".join(f"{value:{width}d}" for value in values)


def motion_rows(
    groups: list[tuple[int,int,int,tuple[int,int],tuple[int,int]]] |
    list[tuple[int,int,tuple[int,int],tuple[int,int]]],
) -> list[str]:
    rows = []
    for length,*control,first,last in groups:
        # The endpoints anchor adjacent tile steps. Interior frames use
        # smooth easing inside each direction and action interval.
        for i in range(length):
            t = i/max(1,length-1)
            weight = t*t*(3-2*t)
            x,y = (round(a+(b-a)*weight) for a,b in zip(first,last,strict=True))
            rows.append(fields((x,y,*control),5))
    return rows


def centered_motion_rows(group: list[tuple[int, int, tuple[int, int], tuple[int, int]]]) -> list[str]:
    rows = motion_rows(group)
    if len(rows) == 16 and group[0][1] in (3, 7):
        direction = group[0][1]
        # The transport update checks these coordinates exactly before turning or docking.
        rows[8 if direction == 3 else 7] = fields((31, 15, direction), 5)
    return rows


def animation_tables() -> dict[str,list[str]]:
    return {
        "ANIMDAT1": [fields(row,5) for row in metrics()],
        "ANIMDAT2": [line for group in LAYOUT["roads"] for line in motion_rows(group)],
        "ANIMDAT3": [line for group in LAYOUT["rail"] for line in centered_motion_rows(group)],
        "ANIMDAT4": [line for group in LAYOUT["compact"] for line in centered_motion_rows(group)],
        "NEINTRAG": [fields(row,3) for row in LAYOUT["route_states"]],
    }
