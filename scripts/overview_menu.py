"""Map overview layout shared by the native table and matching control art."""
from PIL import Image, ImageDraw

from control_art import control

LAYERS = ("ownership", "structures", "appeal", "building classes", "condition")
LAYER_COLORS = ("#485b8a", "#4c7762", "#68635a", "#93674a", "#65778f")


def height_toggle(name: str) -> Image.Image:
    scale = 32
    pressed = name.endswith("PRE")
    image = Image.new("RGB", (16 * scale, 16 * scale), "#182c36")
    draw = ImageDraw.Draw(image)

    def points(*coords: tuple[int, int]) -> list[tuple[int, int]]:
        return [(x * scale, y * scale) for x, y in coords]

    draw.rectangle((scale, scale, 15 * scale - 1, 15 * scale - 1),
                   fill="#226064" if pressed else "#344f5c", outline="#8da6a2", width=scale // 2)
    if name.startswith("UEHOE"):
        draw.polygon(points((3, 12), (8, 4), (13, 12)), fill="#f2d595")
        draw.polygon(points((8, 4), (13, 12), (8, 12)), fill="#b5844d")
    else:
        for y in (5, 8, 11):
            draw.line(points((3, y + 1), (7, y - 1), (10, y), (13, y - 1)),
                      fill="#f2d595", width=scale)
    return image


def layer_row(left: int, top: int) -> list[tuple[int,int,int,int]]:
    return [(left+36*i,top,left+36*i+31,top+31) for i in range(len(LAYERS))]


def overview_bounds(width: int, map_height: int) -> list[tuple[int,int,int,int]]:
    map_width = width-16
    menu_top = 16+map_height
    menu_height = 57
    layers = layer_row((width-275)//2, 19)
    left,top = layers[0][:2]
    last = layers[-1][2]
    return [
        (0,0,width-1,menu_top+menu_height-1),
        (0,0,map_width-1,15),
        (0,0,15,15),
        (map_width-16,0,map_width-1,15),
        (map_width,0,width-1,15),
        (map_width,16,width-1,menu_top-1),
        (0,0,15,15),
        (0,16,15,map_height-17),
        (0,map_height-16,15,map_height-1),
        (0,16,map_width-1,menu_top-1),
        (0,menu_top,width-1,menu_top+menu_height-1),
        (0,0,map_width-1,15),
        (0,0,15,15),
        (16,0,map_width-17,15),
        (map_width-16,0,map_width-1,15),
        (left,top,last,top+31),
        *layers,
        (last+5,top,last+99,top+31),
    ]


def overview_table() -> list[str]:
    layouts = [
        "Pressed layer atlas",
        *layer_row(0,0),
        (180,0,274,31),
        "Map and window regions",
        *overview_bounds(424,275),
        *overview_bounds(296,189),
    ]
    return [row if isinstance(row,str) else "".join(f"{value:5d}" for value in row) for row in layouts]


def map_menu_bitmap(size: tuple[int,int], pressed_atlas: bool) -> Image.Image:
    image = Image.new("RGB", size, "#233945")
    left = 0 if pressed_atlas else (size[0] - 275) // 2
    top = 0 if pressed_atlas else 19
    draw = ImageDraw.Draw(image)
    if not pressed_atlas:
        draw.rectangle((0, 0, size[0] - 1, size[1] - 1), outline="#627984")
        draw.rectangle((0, 0, size[0] - 1, 15), fill="#192f39", outline="#627984")
    face = "#286768" if pressed_atlas else "#344f5c"
    for i, (x,y,_,_) in enumerate(layer_row(left,top)):
        button = Image.new("RGB", (32, 32), face)
        draw = ImageDraw.Draw(button)
        draw.rectangle((0, 0, 31, 31), outline="#809da4")
        color = LAYER_COLORS[i]
        draw.rounded_rectangle((6, 6, 25, 25), radius=3, fill=color)
        ink = "#fff1cf"
        if i == 0:
            draw.line((10, 23, 10, 9, 22, 9, 19, 13, 22, 17, 10, 17), fill=ink, width=2)
        elif i == 1:
            draw.polygon(((8, 15), (16, 8), (24, 15), (22, 15), (22, 23),
                          (18, 23), (18, 18), (14, 18), (14, 23), (10, 23), (10, 15)), fill=ink)
        elif i == 2:
            draw.polygon(((16, 8), (18, 14), (24, 14), (19, 18), (21, 24),
                          (16, 20), (11, 24), (13, 18), (8, 14), (14, 14)), fill=ink)
        elif i == 3:
            for u, v in ((9, 9), (17, 9), (9, 17), (17, 17)):
                draw.rectangle((u, v, u + 5, v + 5), outline=ink)
        else:
            draw.line((9, 17, 14, 22, 23, 11), fill=ink, width=2)
        image.paste(button,(x,y))
    draw = ImageDraw.Draw(image)
    draw.rectangle((left + 180, top, left + 274, top + 31), fill=face, outline="#809da4")
    return image


def map_window_bitmap(name: str, size: tuple[int, int]) -> Image.Image:
    w, h = size
    image = Image.new("RGB", size, "#233945")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, w - 1, h - 1), outline="#627984")
    if name in {"UEBIGUEB", "UESMAUEB"}:
        image.paste(control((16, 16), "CLOSE"), (0, 0))
        draw.line((16, 15, w - 17, 15), fill="#a58c5d")
        draw.rectangle((w - 13, 4, w - 5, 11), outline="#ebdfc5")
        draw.line((w - 11, 6, w - 7, 6), fill="#ebdfc5")
    else:
        for top, direction in ((0, 1), (h - 16, -1)):
            draw.rectangle((0, top, 15, top + 15), fill="#344f5c", outline="#627984")
            draw.polygon(((4, top + 8 + 3 * direction), (11, top + 8 + 3 * direction),
                          (8, top + 8 - 3 * direction)), fill="#ebdfc5")
    return image


# UEMAP2.DrawOverviewViewportOutline reads an AND mask and an XOR image for each facing.
VIEWPORT_OUTLINES = (
    ((0, 0), (40, 0), (40, 40), ((1, 1), (38, 1), (38, 23), (13, 38), (1, 26))),
    ((0, 130), (0, 155), (55, 25), ((1, 10), (17, 1), (53, 1), (53, 23), (1, 23))),
    ((0, 40), (40, 40), (40, 40), ((1, 13), (25, 1), (38, 13), (38, 38), (1, 38))),
    ((0, 80), (0, 105), (55, 25), ((1, 1), (37, 1), (53, 10), (53, 23), (1, 23))),
)


def map_atlas(size: tuple[int, int]) -> Image.Image:
    atlas = Image.new("RGB", size, "#224650")
    draw = ImageDraw.Draw(atlas)
    # The first 48×38 pixels are repeated behind the non-water cells.
    draw.rectangle((0, 0, 47, 37), fill="#2d6475")
    owners = ("#f4ce77", "#dc867b", "#7bb6dc", "#a6c575", "#baa2d6", "#e5aa71",
              "#71c8c3", "#daa1b2", "#e7ce9a", "#ae986c", "#adbc91", "#887d66")
    classes = ("#edd7a6", "#d1b582", "#e3a06d", "#c47772", "#a692ca", "#94b9d4",
               "#82b283", "#c3a5a4", "#d6ad74", "#bca273", "#a5bf95", "#82a3ad", "#ab91b5")
    for row in range(38):
        band = row // 2
        grass = (83 + 3 * band, 112 + 3 * band, 71 + 2 * band)
        sand = (180 + 2 * band, 148 + 2 * band, 102 + 2 * band)
        ownership = (*owners, "#999184", "#54a4ae", "#d9bb85", "#e8cb9a",
                     "#d7b982", "#e3c492", "#d8bc8c")[band]
        structures = classes[band - 1] if 1 <= band <= len(classes) else "#9e9e7e"
        if row >= 30:
            structures = ("#496a52", "#59a8af", "#aca293", "#718f64")[band - 15]
        colors = (ownership, grass, sand, grass, structures,
                  (188 - 2 * row, 180 - row, 116 - row),
                  (98 + 3 * row, 150 - row, 114 - row))
        for x, color in zip(range(48, 62, 2), colors, strict=True):
            draw.line((x, row, x + 1, row), fill=color)
    return atlas


def viewport_outline(size: tuple[int, int]) -> Image.Image:
    atlas = Image.new("RGB", size)
    for mask_at, color_at, dimensions, outline in VIEWPORT_OUTLINES:
        shape = Image.new("L", dimensions)
        ImageDraw.Draw(shape).line((*outline, outline[0]), fill=255)
        mask = Image.new("RGB", dimensions, "white")
        mask.paste("black", (0, 0, *dimensions), shape)
        color = Image.new("RGB", dimensions)
        color.paste("#fff1c9", (0, 0, *dimensions), shape)
        atlas.paste(mask, mask_at)
        atlas.paste(color, color_at)
    return atlas


def map_thumb(size: tuple[int, int]) -> Image.Image:
    atlas = Image.new("RGB", size)
    for (w, h), mask_at, color_at in (((20, 16), (0, 0), (20, 0)),
                                       ((16, 20), (0, 16), (16, 16))):
        shape = Image.new("L", (w, h))
        ImageDraw.Draw(shape).rounded_rectangle((1, 1, w - 2, h - 2), radius=3, fill=255)
        mask = Image.new("RGB", (w, h), "white")
        mask.paste("black", (0, 0, w, h), shape)
        color = Image.new("RGB", (w, h))
        color.paste("#426777", (0, 0, w, h), shape)
        draw = ImageDraw.Draw(color)
        draw.rounded_rectangle((1, 1, w - 2, h - 2), radius=3, outline="#8babaf")
        for offset in (-2, 1, 4):
            draw.line((w // 2 + offset, h // 2 - 2, w // 2 + offset, h // 2 + 2), fill="#becccc")
        atlas.paste(mask, mask_at)
        atlas.paste(color, color_at)
    return atlas
