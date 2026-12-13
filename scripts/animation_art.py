"""Author the actor sheets and expand the motion controls used by the game."""
from collections import Counter
import json
import math
from pathlib import Path
from typing import TypedDict

from PIL import Image, ImageDraw

from building_art import sprite_color
from art_export import save_gallery, staged_art
from field_animation import BICYCLES, EMPTY_MASKS, FIELD_SEQUENCES, FIELD_SIZES, POND, POND_SIZES, field_frame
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
POND_METRICS = pack_frames(POND_SIZES, 560, max(row[3] + row[0] for row in TENNIS_METRICS.values()), 11)
FIELD_METRICS = pack_frames(FIELD_SIZES | EMPTY_MASKS, 632, 340, 5)
ACTIVITY_ATLAS_HEIGHT = max(row[3] + row[0] for row in POND_METRICS.values())
FIELD_ATLAS_HEIGHT = 612
EXTENTS = {3:(632,SECONDARY_ATLAS_HEIGHT),5:(632,FIELD_ATLAS_HEIGHT),11:(560,ACTIVITY_ATLAS_HEIGHT)}
SECONDARY_SEQUENCES = UTILITY_SEQUENCES + VENUE_SEQUENCES + RESORT_SEQUENCES + WIREFRAMES
SECONDARY_FRAME_SIZES = UTILITY_FRAME_SIZES | VENUE_FRAME_SIZES | RESORT_FRAME_SIZES


def secondary_gallery_layout() -> tuple[dict[int, tuple[int, int]], tuple[int, int]]:
    positions = {frame: utility_position(sequence, phase) for sequence, group in enumerate(UTILITY_SEQUENCES)
                 for phase, frame in enumerate(group)}
    gallery_width, top = UTILITY_GALLERY_SIZE
    added, size = appended_gallery((gallery_width, top),
                                   SECONDARY_SEQUENCES[len(UTILITY_SEQUENCES):], SECONDARY_FRAME_SIZES)
    return positions | added, size


PRICE_BACKGROUND = (28, 112)
ACTIVITY_SEQUENCES = (range(24, 34), range(35, 47), range(48, 60))
SPORT_SEQUENCES = ACTIVITY_SEQUENCES + TENNIS_SEQUENCES + POND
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
def appended_gallery(
    base: tuple[int, int], groups: tuple[range, ...], sizes: dict[int, tuple[int, int]],
) -> tuple[dict[int, tuple[int, int]], tuple[int, int]]:
    gallery_width, y = base
    positions = {}
    for group in groups:
        width = max(sizes[frame][0] for frame in group)
        height = max(sizes[frame][1] for frame in group)
        columns = min(10, len(group))
        gallery_width = max(gallery_width, width * columns)
        for phase, frame in enumerate(group):
            row, column = divmod(phase, columns)
            positions[frame] = column * width, y + row * height
        y += math.ceil(len(group) / columns) * height
    return positions, (gallery_width, y)


SECONDARY_POSITIONS, SECONDARY_GALLERY_SIZE = secondary_gallery_layout()
FIELD_POSITIONS, FIELD_GALLERY_SIZE = appended_gallery(
    (160, 20 * len(VEHICLE_SEQUENCES)), FIELD_SEQUENCES, FIELD_SIZES,
)
POND_POSITIONS, SPORT_GALLERY_SIZE = appended_gallery((620, 160), POND, POND_SIZES)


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
    y = FIELD_ATLAS_HEIGHT - height
    assert all(row[3] + row[0] <= 340 for row in rows if row[-1] == bank)
    assert all(row[3] + row[0] <= y for row in FIELD_METRICS.values())
    rows[0] = (height, width, 0, y, width, y, 0, 0, 0, 0, bank)
    for frame, row in (SECONDARY_METRICS | TENNIS_METRICS | FIELD_METRICS | POND_METRICS).items():
        rows[frame] = row
    assert len(rows) == 683 and all(y+h <= EXTENTS[bank][1] for h,_,_,y,*_,bank in rows)
    return rows


# The game stores three aircraft shadows and one helicopter shadow after the color rows.
SHADOW_ROWS = {8: 5, 9: 6, 10: 7, 19: 17}
SHADOW_FRAMES = {frame for row in SHADOW_ROWS for frame in VEHICLE_SEQUENCES[row]}
SHADOW_COLOR = (71, 81, 73)


def fleet_frames(art: Path) -> dict[int, Image.Image]:
    side = 20 * HARBOR_SCALE
    frames = {}
    sequences = VEHICLE_SEQUENCES + BICYCLES
    with Image.open(art / "fleet-renders.webp") as sheet:
        assert sheet.size == (8 * 640, (len(sequences) - len(SHADOW_ROWS)) * 640)
        top = 0
        for row, sequence in enumerate(sequences):
            for column, frame in enumerate(sequence):
                if row in SHADOW_ROWS:
                    source = VEHICLE_SEQUENCES[SHADOW_ROWS[row]][column]
                    tile = Image.new("RGBA", (side, side), SHADOW_COLOR)
                    tile.putalpha(frames[source].getchannel("A"))
                else:
                    x = column * 640
                    tile = sheet.crop((x, top, x + 640, top + 640))
                    if sequence in BICYCLES:
                        width, height = FIELD_SIZES[frame]
                        size = (width * UTILITY_SCALE, height * UTILITY_SCALE)
                        tile = tile.crop(tile.getbbox()).resize(size, Image.Resampling.LANCZOS)
                    else:
                        tile = tile.resize((side, side), Image.Resampling.LANCZOS)
                    # Discard faint Lanczos ringing before assembling adjacent cells.
                    tile.putalpha(tile.getchannel("A").point(lambda a: a if a > 3 else 0))
                frames[frame] = tile
            if row not in SHADOW_ROWS:
                top += 640
    return frames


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


def native_sprite(
    master: Image.Image, size: int | tuple[int, int], *, fleet_frame: int | None = None,
) -> tuple[Image.Image, Image.Image]:
    if isinstance(size, int):
        size = (size, size)
    native = master.resize(size, Image.Resampling.LANCZOS)
    # A narrow rotor or a line of foam can cover less than half a pixel.
    alpha = native.getchannel("A")
    coverage = 128 if fleet_frame is None else 96
    ink = native.convert("RGB") if fleet_frame is None else sprite_color(native)
    if fleet_frame in HARBOR_FRAMES or fleet_frame in WINDSURF_FRAMES:
        coverage = 64
        ink.paste((84, 174, 196), mask=alpha.point(lambda a: max(0, 250 - a * 2)))
    elif fleet_frame in SHADOW_FRAMES:
        ink = Image.new("RGB", native.size, SHADOW_COLOR)
    silhouette = alpha.point(lambda a: 255 if a >= coverage else 0)
    color = Image.new("RGB", native.size)
    color.paste(ink, mask=silhouette)
    mask = Image.new("RGB", native.size, "white")
    mask.paste("black", mask=silhouette)
    return color, mask


def actor_sheet(name: str, art: Path) -> Image.Image:
    bank = next(index for index,filename in SHEETS.items() if filename==name)
    sheet = Image.new("RGB",EXTENTS[bank])
    side = 20 * HARBOR_SCALE
    fleet = fleet_frames(art) if bank == 5 else {}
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
    field_master = None
    if bank == 5:
        field_master = Image.new("RGBA", (FIELD_GALLERY_SIZE[0] * UTILITY_SCALE, FIELD_GALLERY_SIZE[1] * UTILITY_SCALE))
    sport_master = None
    if bank == 11:
        sport_master = Image.new("RGBA", (SPORT_GALLERY_SIZE[0] * UTILITY_SCALE, SPORT_GALLERY_SIZE[1] * UTILITY_SCALE))
    for frame,(height,width,x,y,mx,my,_,_,_,_,row_bank) in enumerate(metrics()):
        if frame == 0 or height == 0 or bank != row_bank:
            continue
        if frame in EMPTY_MASKS:
            sheet.paste("white", (mx, my, mx + width, my + height))
            continue
        if frame in FIELD_POSITIONS or frame in POND_POSITIONS:
            master = fleet[frame] if frame in fleet else field_frame(frame)
            gallery_x, gallery_y = (FIELD_POSITIONS | POND_POSITIONS)[frame]
            gallery = field_master if bank == 5 else sport_master
            assert gallery is not None
            gallery.paste(master, (gallery_x * UTILITY_SCALE, gallery_y * UTILITY_SCALE))
            color, mask = native_sprite(master, (width, height), fleet_frame=frame if frame in fleet else None)
        elif secondary_master is not None and frame in secondary_frames:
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
        elif frame in fleet:
            color, mask = native_sprite(fleet[frame], height, fleet_frame=frame)
        else:
            raise ValueError(f"No artwork for animation frame {frame}")
        sheet.paste(color,(x,y))
        sheet.paste(mask,(mx,my))
    if field_master is not None:
        effects_master = Image.new("RGBA", (8 * side, len(VEHICLE_SEQUENCES) * side))
        for row, sequence in enumerate(VEHICLE_SEQUENCES):
            for column, frame in enumerate(sequence):
                effects_master.paste(fleet[frame], (column * side, row * side))
        # Preserve transparent RGB so the shared harbor rows match in both WebPs.
        with staged_art(art / "harbor-fleet.webp") as output:
            effects_master.crop((0, 0, side * 8, side * 3)).save(output, lossless=True, exact=True)
        with staged_art(art / "vehicle-effects.webp") as output:
            effects_master.save(output, lossless=True, exact=True)
        field_master.paste(effects_master.resize(
            (160 * UTILITY_SCALE, 20 * len(VEHICLE_SEQUENCES) * UTILITY_SCALE),
            Image.Resampling.LANCZOS,
        ))
        save_gallery(field_master, art / "transport-and-map-animations.webp")
    if sport_master is not None:
        activity_master.save(art / "island-activities.webp", lossless=True)
        sport_master.paste(activity_master.resize((384 * UTILITY_SCALE, 96 * UTILITY_SCALE),
                                                  Image.Resampling.LANCZOS), (0,0))
        sport_master.save(art / "sport-animations.webp", lossless=True)
    if secondary_master is not None:
        secondary_master.save(art / "secondary-animations.webp", lossless=True)
    return sheet


def actor_preview(name: str, sheet: Image.Image) -> Image.Image:
    sequences = {"GROUNDAN": SPORT_SEQUENCES, "AUTO": VEHICLE_SEQUENCES + FIELD_SEQUENCES, "GRANIM2": SECONDARY_SEQUENCES}[name]
    frames = metrics()
    side = frames[sequences[0].start][0]
    if name == "GRANIM2":
        size = SECONDARY_GALLERY_SIZE
    elif name == "GROUNDAN":
        size = SPORT_GALLERY_SIZE
    else:
        size = FIELD_GALLERY_SIZE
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
            elif frame in FIELD_POSITIONS or frame in POND_POSITIONS:
                position = (FIELD_POSITIONS | POND_POSITIONS)[frame]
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
