"""Generate paired building masks, color tiles, and native HAUSPOS rows."""
import random
from collections.abc import Sequence

from PIL import Image, ImageDraw

WIDTH = 64
HEIGHT = 32
COLORS = ("#bd5d4d", "#405f7e", "#ac793c", "#655885")
VARIANT_COUNT = 20
PALM_KIND = 12
# Dimensions follow the indexed footprint and rotation contract in DARSTELL and GFX.
FOOTPRINTS = (
    (1, 1), (1, 1), (1, 1), (1, 1), (1, 1), (1, 1), (1, 1), (1, 1),
    (1, 1), (1, 1), (1, 1), (1, 1), (1, 1), (2, 1), (1, 2), (2, 1),
    (1, 2), (2, 2), (2, 2), (1, 1), (1, 1), (1, 1), (1, 1), (1, 1),
    (1, 1), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2), (1, 1),
    (2, 2), (2, 2), (1, 1), (2, 2), (1, 1), (2, 2), (3, 3), (3, 3),
    (3, 2), (2, 3), (4, 3), (3, 4), (4, 2), (2, 4), (6, 3), (3, 6),
    (5, 3), (3, 5), (7, 5), (5, 7), (1, 1), (2, 2), (2, 2), (3, 3),
    (4, 4), (1, 1), (1, 1), (1, 1), (3, 3), (2, 2), (2, 2), (2, 2),
    (2, 2), (2, 2), (3, 3), (3, 3), (3, 3), (3, 3), (3, 3), (1, 1),
    (2, 2), (2, 2), (2, 2), (2, 2), (1, 1), (2, 2), (2, 2), (3, 3),
    (3, 3), (3, 2), (2, 3), (4, 2), (2, 4), (5, 3), (3, 5), (1, 1),
    (2, 1), (1, 2), (2, 1), (1, 2), (2, 1), (1, 2), (2, 1), (1, 2),
    (2, 2), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2), (2, 2),
    (2, 3), (3, 2), (2, 3), (3, 2), (3, 3), (1, 1), (1, 1), (3, 3),
    (3, 3), (1, 3), (3, 1), (1, 3), (3, 1), (1, 3), (3, 1), (1, 3),
    (3, 1), (1, 2), (2, 1), (1, 2), (2, 1), (2, 2), (2, 2),
)
QUARTER_TURN_PAIRS = (
    (13,14), (15,16), (40,41), (42,43), (44,45), (46,47), (48,49), (50,51),
    (81,82), (83,84), (85,86), (121,122), (123,124),
)
ANIMATED_FRAMES = {0:3, 11:4, PALM_KIND:10, 21:2, 31:3, 36:10, 52:6, 59:2}


def footprints() -> list[tuple[int, int, int, int, int, int, int, int]]:
    rotations = {source:target for a,b in QUARTER_TURN_PAIRS for source,target in ((a,b),(b,a))}
    first = 0
    rows = []
    for kind,(width,height) in enumerate(FOOTPRINTS):
        span = width*height
        frame_count = ANIMATED_FRAMES.get(kind, span)
        variant_count = ANIMATED_FRAMES.get(kind, 1)
        sheet = 1 if kind == PALM_KIND else (1,2,4,9)[kind%4]
        rows.append((variant_count,rotations.get(kind,kind),first,width,height,span,frame_count,sheet))
        first += frame_count
    assert first <= 673
    return rows


# Category and placement codes index dispatch tables in GFX, BAUEN and DATEN.
# They stay attached to native kind IDs while the economy is authored separately.
KIND_CODES = (
    (1, 0, 0, 1, 0), (3, 0, 0, 2, 1), (3, 0, 0, 2, 1), (2, 2, 0, 0, 0),
    (2, 2, 0, 0, 0), (4, 2, 0, 0, 1), (1, 4, 0, 2, 0), (1, 4, 0, 2, 0),
    (1, 6, 3, 2, 0), (3, 4, 0, 2, 0), (1, 8, 0, 2, 1), (0, -1, 0, 0, 0),
    (1, -1, 0, 2, 8), (5, 0, 0, 2, 1), (5, 0, 0, 2, 1), (5, 0, 0, 2, 1),
    (5, 0, 0, 2, 1), (5, 0, 2, 2, 1), (5, 0, 2, 2, 1), (4, 2, 0, 2, 1),
    (4, 2, 0, 2, 1), (2, 3, 0, 2, 0), (4, 3, 0, 2, 1), (1, 5, 0, 2, 1),
    (1, 5, 0, 0, 0), (5, 2, 0, 2, 1), (3, 8, 0, 2, 1), (3, 8, 0, 2, 1),
    (5, 11, 0, 2, 1), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0), (0, -1, 3, 2, 1),
    (5, 11, 0, 2, 1), (5, 11, 0, 2, 1), (1, 5, 0, 0, 0), (0, 5, 1, 2, 0),
    (1, -1, 3, 0, 0), (0, 5, 1, 2, 0), (5, 1, 2, 2, 1), (5, 1, 2, 2, 1),
    (4, 9, 0, 1, 0), (4, 9, 0, 1, 0), (5, 9, 0, 1, 0), (5, 9, 0, 1, 0),
    (5, 9, 2, 1, 0), (5, 9, 2, 1, 0), (5, 9, 2, 1, 0), (5, 9, 2, 1, 0),
    (5, 9, 2, 1, 0), (5, 9, 2, 1, 0), (6, 9, 2, 1, 0), (6, 9, 2, 1, 0),
    (0, -1, 0, 0, 0), (5, 1, 0, 2, 1), (5, 1, 0, 2, 1), (5, 1, 2, 2, 1),
    (5, 1, 2, 2, 1), (4, 3, 0, 2, 1), (1, 4, 0, 0, 0), (0, 3, 0, 2, 0),
    (0, 5, 1, 2, 0), (5, 2, 0, 2, 1), (5, 2, 2, 2, 1), (5, 3, 0, 2, 1),
    (5, 4, 0, 2, 1), (5, 4, 0, 2, 1), (5, 1, 2, 2, 1), (5, 1, 2, 2, 1),
    (5, 3, 2, 2, 1), (5, 5, 2, 2, 1), (5, 4, 2, 2, 1), (4, 2, 0, 2, 1),
    (5, 5, 0, 2, 1), (5, 5, 0, 2, 1), (5, 5, 0, 2, 1), (5, 5, 0, 2, 1),
    (1, 6, 0, 2, 0), (3, 6, 0, 2, 0), (3, 6, 0, 2, 0), (3, 6, 0, 2, 0),
    (3, 6, 0, 2, 0), (4, 9, 3, 1, 0), (4, 9, 3, 1, 0), (5, 9, 3, 1, 0),
    (5, 9, 3, 1, 0), (5, 9, 3, 1, 0), (5, 9, 3, 1, 0), (1, 6, 0, 2, 0),
    (3, 10, 0, 4, 4), (3, 10, 0, 5, 5), (3, 10, 0, 6, 6), (3, 10, 0, 7, 7),
    (3, 10, 0, 4, 4), (3, 10, 0, 5, 5), (3, 10, 0, 6, 6), (3, 10, 0, 7, 7),
    (3, 10, 0, 4, 4), (3, 10, 0, 5, 5), (3, 10, 0, 6, 6), (3, 10, 0, 7, 7),
    (3, 10, 2, 4, 4), (3, 10, 2, 5, 5), (3, 10, 2, 6, 6), (3, 10, 2, 7, 7),
    (5, 10, 2, 4, 4), (5, 10, 2, 5, 5), (5, 10, 2, 6, 6), (5, 10, 2, 7, 7),
    (0, 5, 1, 2, 0), (3, 4, 0, 0, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0),
    (0, 5, 1, 2, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0),
    (0, 5, 1, 0, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0), (0, 5, 1, 0, 0),
    (0, 5, 1, 0, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0),
    (0, 5, 1, 2, 0), (0, 5, 1, 2, 0), (0, 5, 1, 2, 0),
)


def attributes() -> list[str]:
    rows = []
    for kind, ((width,height),(category,class_id,exclusion,terrain,slope)) in enumerate(
        zip(FOOTPRINTS, KIND_CODES, strict=True)
    ):
        area = width*height
        capacity = area*(8+kind%6) if class_id >= 0 else 0
        duration = 2+area//2 if class_id >= 0 else 0
        score = 8+area*4+kind%5 if class_id >= 0 else 0
        row = (duration*3,duration,category,capacity,score,class_id,exclusion,terrain,slope,100)
        rows.append(" ".join(str(value) for value in row))
    return rows


def ai_rules() -> list[str]:
    # Bucket order follows SelectActorBuildingChoice. The last two rows are
    # alternate lodging rules used by the native table format.
    choices = ((9,10),(32,),(33,),(28,),(6,),(5,),(3,),(4,),(2,),(8,),(0,1),(0,1),(0,1))
    rows = []
    for ix, choice in enumerate(choices):
        if ix in (1,2,3):
            row = (-1,-1,-1,*(choice*4))
        else:
            class1,class2 = choice if len(choice)==2 else choice*2
            row = (-1,class1,class2,-1,-1,-1,-1)
        rows.append(" ".join(str(value) for value in row))
    return rows


def coordinates(frame: int) -> tuple[int, int]:
    index = frame % VARIANT_COUNT
    return index % 2 * WIDTH * 2, index // 2 * HEIGHT


def building_sheet(size: tuple[int, int], seed: int) -> Image.Image:
    sheet = Image.new("RGB", size)
    rng = random.Random(seed)
    for index in range(VARIANT_COUNT):
        x, y = coordinates(index)
        color = Image.new("RGB", (WIDTH, HEIGHT))
        shape = Image.new("1", color.size)
        art = ImageDraw.Draw(color)
        silhouette = ImageDraw.Draw(shape)
        roof_style = index % len(COLORS)
        wall_height = rng.randrange(7,17)
        left = rng.randrange(7,16)
        right = rng.randrange(48,58)
        apex = rng.randrange(25,38)
        peak = (apex, 21-wall_height-4)
        wall_top = (apex, 28-wall_height)
        lower = (apex, 29)
        outer_left = (left, 22-wall_height)
        outer_right = (right, 23-wall_height)
        faces = (
            ([outer_left,wall_top,lower,(left,22)], "#efc891"),
            ([wall_top,outer_right,(right,23),lower], "#ad8566"),
            ([peak,outer_left,wall_top], COLORS[roof_style]),
            ([peak,wall_top,outer_right], COLORS[(roof_style+1)%len(COLORS)]),
        )
        if index < 10:
            trunk = [(30,29),(34,29),(37,9),(32,12)]
            fronds = [
                [(35,10),(24,5),(14,8),(27,9),(20,14)],
                [(35,10),(29,3),(36,1),(38,7),(47,3)],
                [(35,10),(44,4),(57,7),(48,9),(51,15)],
            ]
            faces = [(trunk, "#bd8950"), *[(frond, "#579063") for frond in fronds]]
        for polygon, tint in faces:
            art.polygon(polygon, fill=tint)
            silhouette.polygon(polygon, fill=1)
        for window_x in range(left+5,apex-2,7) if index >= 10 else ():
            window_y = 22-wall_height + (window_x-left)*6//(apex-left) + 3
            for dx in range(3):
                for dy in range(3):
                    if shape.getpixel((window_x+dx,window_y+dy)):
                        art.point((window_x+dx,window_y+dy), fill="#254f56")
        mask = Image.new("RGB", color.size, "white")
        mask.paste("black",mask=shape)
        sheet.paste(color,(x,y))
        sheet.paste(mask,(x+WIDTH,y))
    return sheet


def positions() -> list[str]:
    rows = []
    first_palm = footprints()[PALM_KIND][2]
    for frame in range(673):
        index = frame-first_palm if first_palm <= frame < first_palm+10 else 10+frame%10
        x,y = coordinates(index)
        # Silhouette-only sprites need the terrain pass and carry no foundation overlay.
        fields = (HEIGHT, WIDTH, x, y, x+WIDTH, y, 7, 0, 0, 0, 1, 0)
        rows.append("".join(f"{value:5d}" for value in fields))
    return rows


def footprint_rows() -> list[str]:
    return ["".join(f"{value:5d}" for value in row) for row in footprints()]


def construction_weights(names: Sequence[str]) -> list[str]:
    rows = []
    for kind in range(259):
        if kind < len(FOOTPRINTS) and KIND_CODES[kind][1] >= 0:
            width, height = FOOTPRINTS[kind]
            scale = width * height
            rating = min(42, 2 * scale + kind % 7)
            fields = (rating, *(max(1, 8 + region - scale) for region in range(6)))
            label = names[kind][:23]
        else:
            fields = (0,) * 7
            label = ""
        row = "".join(f"{value:5d}" for value in fields)
        if label or kind == 258:
            row += f" {label:23}{min(kind,255):4d}"
        rows.append(row)
    return [*rows, ""]


def palm_positions() -> list[tuple[int, int, int, int, int, int, int, int, int]]:
    rows = []
    x = 0
    for height, width in ((32,20),(28,21),(27,22),(30,23),(25,18),(26,19),(29,24),(23,17)):
        rows.append((height, width, x+width, 0, x, 0, height-19, 28-width//2, 0))
        x += 2*width
    return rows


def palm_sheet(size: tuple[int, int]) -> Image.Image:
    sheet = Image.new("RGB", size)
    for index, (height, width, x, y, mx, my, *_) in enumerate(palm_positions()):
        color = Image.new("RGB", (width, height))
        shape = Image.new("1", color.size)
        art, silhouette = ImageDraw.Draw(color), ImageDraw.Draw(shape)
        center = width // 2
        crown = 7 + index % 3
        trunk = [(center-3,height-2),(center,height-1),(center+2,crown),(center-1,crown)]
        fronds = (
            [(center+1,crown),(width-1,crown-5),(width-2,crown-1),(width-4,crown+5)],
            [(center+1,crown),(center-3,1),(center+2,2),(center+5,crown-2)],
            [(center+1,crown),(2,crown-4),(0,crown+1),(5,crown)],
            [(center+1,crown),(5,crown+2),(2,crown+7),(9,crown+5)],
        )
        for polygon, tint in zip((trunk, *fronds), ("#af7f4a", "#568b53", "#70aa64", "#44805d", "#36734a"), strict=True):
            art.polygon(polygon, fill=tint)
            silhouette.polygon(polygon, fill=1)
        mask = Image.new("RGB", color.size, "white")
        mask.paste("black", mask=shape)
        sheet.paste(mask, (mx, my))
        sheet.paste(color, (x, y))
    return sheet
