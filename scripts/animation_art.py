"""Author the actor sheets and expand the motion controls used by the game."""
import json
import math
from pathlib import Path
from typing import TypedDict

from PIL import Image, ImageChops, ImageOps

from building_art import sprite_color
from art_export import save_gallery, staged_art
from field_animation import BICYCLES, EMPTY_MASKS, FIELD_SEQUENCES, FIELD_SIZES, field_frame
from utility_animation import (
    FRAME_SIZES as UTILITY_FRAME_SIZES, GALLERY_SIZE as UTILITY_GALLERY_SIZE,
    SCALE as UTILITY_SCALE, SEQUENCES as UTILITY_SEQUENCES,
    gallery_position as utility_position, SPORT_GALLERY_SIZE, SPORT_SEQUENCES, SPORT_SIZES,
)
from venue_animation import (
    BLANK_FRAMES, FRAME_SIZES as RENDER_SIZES, RENDER_SCALE, RESORT_SEQUENCES, SEQUENCES as VENUE_SEQUENCES,
    SHEETS as VENUE_SHEETS, sign_glow, sign_text,
)
from resort_animation import FRAME_SIZES as WIRE_SIZES, WIREFRAMES, wireframe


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


VENUE_FRAME_SIZES = {i: RENDER_SIZES[i] for group in VENUE_SEQUENCES for i in group}
RESORT_FRAME_SIZES = {i: RENDER_SIZES[i] for group in RESORT_SEQUENCES for i in group} | WIRE_SIZES
UTILITY_METRICS = pack_frames(UTILITY_FRAME_SIZES, *LEGACY_UTILITY_EXTENT, 3)
VENUE_METRICS = pack_frames(VENUE_FRAME_SIZES, 632, max(row[3] + row[0] for row in UTILITY_METRICS.values()), 3)
RESORT_METRICS = pack_frames(RESORT_FRAME_SIZES, 632, max(row[3] + row[0] for row in VENUE_METRICS.values()), 3)
SECONDARY_METRICS = UTILITY_METRICS | VENUE_METRICS | RESORT_METRICS
TENNIS_METRICS = pack_frames({i: SPORT_SIZES[i] for i in range(663, 683)}, 560, 354, 11)
SECONDARY_ATLAS_HEIGHT = max(row[3] + row[0] for row in SECONDARY_METRICS.values())
# Preserve the existing slots for the empty court, end marker and piranha pool.
POND_METRICS = pack_frames({34: SPORT_SIZES[34], 47: (62, 0), **{i: SPORT_SIZES[i] for i in range(95, 107)}},
                           560, max(row[3] + row[0] for row in TENNIS_METRICS.values()), 11)
FIELD_METRICS = pack_frames(FIELD_SIZES | EMPTY_MASKS, 632, 0, 5)
ACTIVITY_METRICS = pack_frames({f: size for f, size in SPORT_SIZES.items() if f < 60 and f != 34}, 560, 0, 11)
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
SPORT_POSITIONS = {frame: (column * 62, row * 32) for row, group in enumerate(SPORT_SEQUENCES)
                   for column, frame in enumerate(group)}
AIRCRAFT_FRAMES = range(107, 155)
ROAD_FRAMES = range(155, 203)
HELICOPTER_FRAMES = range(408, 432)
WINDSURF_FRAMES = range(291, 307)
HARBOR_FRAMES = range(307, 331)
DEMOLITION_FRAMES = range(331, 339)
CRANE_FRAMES = range(60, 68)
VEHICLE_SEQUENCES = (
    *(range(start, start + 8) for start in range(HARBOR_FRAMES.start, HARBOR_FRAMES.stop, 8)),
    DEMOLITION_FRAMES, CRANE_FRAMES,
    *(range(start, start + 8) for start in range(AIRCRAFT_FRAMES.start, BICYCLES[0].start, 8)),
    range(203, 211), range(211, 219),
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
    (0, 0), VEHICLE_SEQUENCES + FIELD_SEQUENCES, FIELD_SIZES,
)


class Layout(TypedDict):
    banks: list[tuple[int,int]]
    roads: list[list[tuple[int,int,int,tuple[int,int],tuple[int,int]]]]
    rail: list[list[tuple[int,int,tuple[int,int],tuple[int,int]]]]
    compact: list[list[tuple[int,int,tuple[int,int],tuple[int,int]]]]
    route_states: list[list[int]]


LAYOUT: Layout = json.loads((Path(__file__).resolve().parents[1]/"data"/"animation-layout.json").read_text())


def metrics() -> list[tuple[int,...]]:
    # Frame zero restores the background under the variable-width price label.
    height, width = PRICE_BACKGROUND
    y = FIELD_ATLAS_HEIGHT - height
    assert all(row[3] + row[0] <= y for row in FIELD_METRICS.values())
    slots = SECONDARY_METRICS | TENNIS_METRICS | FIELD_METRICS | POND_METRICS | ACTIVITY_METRICS
    rows = [(height, width, 0, y, width, y, 0, 0, 0, 0, 5), *(slots[i] for i in range(1, 683))]
    assert all(row[3] + row[0] <= EXTENTS[row[-1]][1] for row in rows)
    return rows


# The game stores three aircraft shadows and one helicopter shadow after the color rows.
SHADOW_ROWS = {8: 5, 9: 6, 10: 7, 19: 17}
SHADOW_FRAMES = {frame for row in SHADOW_ROWS for frame in VEHICLE_SEQUENCES[row]}
SHADOW_COLOR = (71, 81, 73)


def fleet_frames(art: Path, *, write_gallery: bool = True) -> dict[int, Image.Image]:
    frames = {}
    sequences = VEHICLE_SEQUENCES + BICYCLES
    with Image.open(art / "fleet-renders.webp") as sheet:
        assert sheet.size == (8 * 640, (len(sequences) - len(SHADOW_ROWS)) * 640)
        top = 0
        for row, sequence in enumerate(sequences):
            for column, frame in enumerate(sequence):
                if row in SHADOW_ROWS:
                    source = VEHICLE_SEQUENCES[SHADOW_ROWS[row]][column]
                    tile = Image.new("RGBA", (640, 640), SHADOW_COLOR)
                    tile.putalpha(frames[source].getchannel("A"))
                else:
                    x = column * 640
                    tile = sheet.crop((x, top, x + 640, top + 640))
                frames[frame] = tile
            if row not in SHADOW_ROWS:
                top += 640
    if write_gallery:
        side = 20 * HARBOR_SCALE
        thumbnails = Image.new("RGBA", (8 * side, len(VEHICLE_SEQUENCES) * side))
        for row, group in enumerate(VEHICLE_SEQUENCES):
            for column, frame in enumerate(group):
                tile = frames[frame]
                if frame in SHADOW_FRAMES:
                    preview = Image.new("RGBA", (side, side), SHADOW_COLOR)
                    preview.putalpha(tile.getchannel("A").resize((side, side), Image.Resampling.LANCZOS))
                else:
                    preview = tile.resize((side, side), Image.Resampling.LANCZOS)
                preview.putalpha(preview.getchannel("A").point(lambda a: a if a > 3 else 0))
                thumbnails.paste(preview, (column*side, row*side))
        # Preserve transparent RGB in the shared harbor rows.
        with staged_art(art / "harbor-fleet.webp") as output:
            thumbnails.crop((0, 0, side * 8, side * 3)).save(output, lossless=True, exact=True)
        with staged_art(art / "vehicle-effects.webp") as output:
            thumbnails.save(output, lossless=True, exact=True)
    # Fit the entire swing to one box to hold the tracked base still.
    sweep = Image.new("L", (640, 640))
    for phase in CRANE_FRAMES:
        sweep = ImageChops.lighter(sweep, frames[phase].getchannel("A"))
    crane_box = sweep.getbbox()
    assert crane_box
    for frame, tile in frames.items():
        w, h = FIELD_SIZES[frame]
        size = (w * UTILITY_SCALE, h * UTILITY_SCALE)
        # Fixed camera framing keeps the debris, treads and rotor hub still across phases.
        if frame in DEMOLITION_FRAMES or frame in HELICOPTER_FRAMES:
            frames[frame] = tile.resize(size, Image.Resampling.LANCZOS)
        else:
            crop = tile.crop(crane_box if frame in CRANE_FRAMES else tile.getbbox())
            inset = UTILITY_SCALE // 2 if min(w, h) <= 11 and w <= 16 else UTILITY_SCALE
            scaled = ImageOps.contain(crop, (size[0]-2*inset, size[1]-2*inset), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", size)
            canvas.paste(scaled, ((size[0]-scaled.width)//2, (size[1]-scaled.height)//2))
            frames[frame] = canvas
    return frames


def utility_renders(art: Path) -> dict[int, Image.Image]:
    frames = {}
    with Image.open(art / "utility-wildlife-animations.webp") as sheet:
        assert sheet.size == (896 * 8, 896 * 8)
        # Fit a whole cycle together so swinging limbs don't move the feet or change scale.
        for group in (range(227, 234), range(234, 239), *UTILITY_SEQUENCES[1:]):
            tiles = []
            union = Image.new("L", (896, 896))
            for frame in group:
                row, column = divmod(frame - 227, 8)
                tile = sheet.crop((896 * column, 896 * row, 896 * (column + 1), 896 * (row + 1)))
                union = ImageChops.lighter(union, tile.getchannel("A"))
                tiles.append(tile)
            box = union.getbbox()
            assert box
            w, h = UTILITY_FRAME_SIZES[group.start]
            size = (w * UTILITY_SCALE, h * UTILITY_SCALE)
            for frame, tile in zip(group, tiles, strict=True):
                image = ImageOps.contain(tile.crop(box), (size[0]-8, size[1]-8), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", size)
                canvas.paste(image, ((size[0]-image.width)//2, size[1]-image.height-4))
                frames[frame] = canvas
    return frames


def venue_renders(art: Path) -> dict[int, Image.Image]:
    frames = {}
    for name, groups in VENUE_SHEETS:
        positions, (width, height) = appended_gallery((0, 0), groups, RENDER_SIZES)
        with Image.open(art / (name + ".webp")) as renders:
            assert renders.mode == "RGBA" and renders.size == (width * RENDER_SCALE, height * RENDER_SCALE)
            for frame, (x, y) in positions.items():
                w, h = RENDER_SIZES[frame]
                if not h:
                    continue
                tile = renders.crop((x*RENDER_SCALE, y*RENDER_SCALE, (x+w)*RENDER_SCALE, (y+h)*RENDER_SCALE))
                frames[frame] = tile.resize((w*UTILITY_SCALE, h*UTILITY_SCALE), Image.Resampling.LANCZOS)
    return frames


def actor_sprite(
    master: Image.Image, size: tuple[int, int], scale: int, rendered_frame: int | None,
) -> tuple[Image.Image, Image.Image]:
    sprite = master.resize((size[0] * scale, size[1] * scale), Image.Resampling.LANCZOS)
    # A narrow rotor or a line of foam can cover less than half a pixel.
    alpha = sprite.getchannel("A")
    coverage = 128 if rendered_frame is None else 96
    ink = sprite.convert("RGB") if rendered_frame is None else sprite_color(sprite)
    if rendered_frame in HARBOR_FRAMES or rendered_frame in WINDSURF_FRAMES:
        coverage = 64
        ink.paste((84, 174, 196), mask=alpha.point(lambda a: max(0, 250 - a * 2)))
    elif rendered_frame in range(339, 359):
        # The twin hoist cables cover as little as a tenth of a pixel.
        coverage = 24
    elif rendered_frame in SHADOW_FRAMES:
        ink = Image.new("RGB", sprite.size, SHADOW_COLOR)
    if rendered_frame in RENDER_SIZES:
        if scale == 1:
            sign_text(ink, rendered_frame)
        else:
            ink = sign_glow(ink, rendered_frame)
    silhouette = alpha.point(lambda a: 255 if a >= coverage else 0)
    color = Image.new("RGB", sprite.size)
    color.paste(ink, mask=silhouette)
    mask = Image.new("RGB", sprite.size, "white")
    mask.paste("black", mask=silhouette)
    return color, mask


def actor_sheets(name: str, art: Path, *, write_gallery: bool = True) -> tuple[Image.Image, Image.Image]:
    bank = next(index for index,filename in SHEETS.items() if filename==name)
    width, height = EXTENTS[bank]
    native = Image.new("RGB", (width, height))
    hd2 = Image.new("RGB", (width * 2, height * 2))
    atlases = ((1, native), (2, hd2))
    fleet = fleet_frames(art, write_gallery=write_gallery) if bank == 5 else {}
    secondary = utility_renders(art) | venue_renders(art) if bank == 3 else {}
    gallery_width, gallery_height = SECONDARY_GALLERY_SIZE
    secondary_master = None
    if bank == 3:
        secondary_master = Image.new("RGBA", (gallery_width * UTILITY_SCALE, gallery_height * UTILITY_SCALE))
    field_master = None
    if bank == 5:
        field_master = Image.new("RGBA", (FIELD_GALLERY_SIZE[0] * UTILITY_SCALE, FIELD_GALLERY_SIZE[1] * UTILITY_SCALE))
    sport_master = None
    if bank == 11:
        with Image.open(art / "island-activities.webp") as sheet_art:
            assert sheet_art.size == (SPORT_GALLERY_SIZE[0] * 20, SPORT_GALLERY_SIZE[1] * 20)
            sport_master = sheet_art.resize((SPORT_GALLERY_SIZE[0] * UTILITY_SCALE, SPORT_GALLERY_SIZE[1] * UTILITY_SCALE),
                                            Image.Resampling.LANCZOS)
    for frame,(height,width,x,y,mx,my,_,_,_,_,row_bank) in enumerate(metrics()):
        if frame == 0 or height == 0 or bank != row_bank:
            continue
        if frame in EMPTY_MASKS:
            for scale, sheet in atlases:
                sheet.paste("white", (mx * scale, my * scale, (mx + width) * scale, (my + height) * scale))
            continue
        rendered_frame = frame
        if field_master is not None and frame in FIELD_POSITIONS:
            if frame in fleet:
                master = fleet[frame]
            else:
                master = field_frame(frame)
                rendered_frame = None
            gallery_x, gallery_y = FIELD_POSITIONS[frame]
            field_master.paste(master, (gallery_x * UTILITY_SCALE, gallery_y * UTILITY_SCALE))
        elif secondary_master is not None and frame in SECONDARY_POSITIONS:
            if frame in WIRE_SIZES:
                group = next(i for i, frames in enumerate(WIREFRAMES) if frame in frames)
                master = wireframe(group, frame-WIREFRAMES[group].start).image
                rendered_frame = None
            else:
                master = secondary[frame]
            gallery_x, gallery_y = SECONDARY_POSITIONS[frame]
            secondary_master.paste(sign_glow(master, frame), (gallery_x * UTILITY_SCALE, gallery_y * UTILITY_SCALE))
        elif sport_master is not None and frame in SPORT_POSITIONS:
            left, top = SPORT_POSITIONS[frame]
            master = sport_master.crop((left * UTILITY_SCALE, top * UTILITY_SCALE,
                                        (left + width) * UTILITY_SCALE, (top + height) * UTILITY_SCALE))
        else:
            raise ValueError(f"No artwork for animation frame {frame}")
        for scale, sheet in atlases:
            color, mask = actor_sprite(master, (width, height), scale, rendered_frame)
            sheet.paste(color, (x * scale, y * scale))
            sheet.paste(mask, (mx * scale, my * scale))
    if write_gallery and field_master is not None:
        save_gallery(field_master, art / "transport-and-map-animations.webp")
    if write_gallery and sport_master is not None:
        save_gallery(sport_master, art / "sport-animations.webp")
    if write_gallery and secondary_master is not None:
        save_gallery(secondary_master, art / "secondary-animations.webp")
    return native, hd2


def actor_preview(name: str, sheet: Image.Image) -> Image.Image:
    sequences = {"GROUNDAN": SPORT_SEQUENCES, "AUTO": VEHICLE_SEQUENCES + FIELD_SEQUENCES, "GRANIM2": SECONDARY_SEQUENCES}[name]
    frames = metrics()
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
            elif frame in FIELD_POSITIONS:
                position = FIELD_POSITIONS[frame]
            else:
                position = SPORT_POSITIONS[frame]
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
