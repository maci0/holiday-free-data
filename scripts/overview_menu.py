"""Map overview layout shared by the native table and matching control art."""
from PIL import Image, ImageDraw, ImageOps

from control_art import PLAYER_MAP, bevel, control, navigation_icon, scaled_bounds, surface
from main_toolbar import icon_tile, native_icon, title_bar

LAYERS = ("ownership", "structures", "appeal", "building classes", "condition")
LAYER_ICONS = ("flag", "cabin", "appeal", "classes", "condition")


def height_toggle(name: str) -> Image.Image:
    symbol = "slope" if name.startswith("UEHOE") else "contour"
    return icon_tile(symbol, (16, 16), pressed=name.endswith("PRE"), scale=32)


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


def map_menu_bitmap(size: tuple[int,int], pressed_atlas: bool, scale: int = 1) -> Image.Image:
    image = surface(size, scale)
    left = 0 if pressed_atlas else (size[0] - 275) // 2
    top = 0 if pressed_atlas else 19
    draw = ImageDraw.Draw(image)
    if not pressed_atlas:
        right, bottom = size[0]-1, size[1]-1
        draw.rectangle(scaled_bounds((0, 0, right, 15), scale), fill="#bdad90", outline="#77664c", width=scale)
        draw.rectangle(scaled_bounds((1, 1, right-1, 2), scale), fill="#9a876a")
        draw.rectangle(scaled_bounds((1, 13, right-1, 14), scale), fill="#e9d9b7")
        draw.rectangle(scaled_bounds((0, 16, right, 16), scale), fill="#fff2d5")
        # The horizontal rail ends under the vertical one, 16 pixels from the edge.
        for x, direction in ((0, "left"), (right-31, "right")):
            image.paste(navigation_icon(direction, (16, 16), False, scale), (x*scale, 0))
        draw.rectangle(scaled_bounds((left-4, top-2, left+278, top+33), scale), fill="#bbab8b",
                       outline="#887454", width=scale)
        draw.rectangle(scaled_bounds((left-3, top+32, left+277, top+32), scale), fill="#e7d8b8")
        draw.rectangle(scaled_bounds((2, bottom-1, right-2, bottom-1), scale), fill="#9a794e")
    for icon, (x, y, _, _) in zip(LAYER_ICONS, layer_row(left, top), strict=True):
        tile = native_icon(icon, (32, 32), pressed_atlas, scale=scale)
        if pressed_atlas:
            ImageDraw.Draw(tile).rectangle(scaled_bounds((4, 28, 27, 29), scale), fill="#36665a")
        image.paste(tile, (x*scale, y*scale))
    bevel(image, (left+180,top,left+274,top+31), pressed_atlas, scale)
    return image


def map_window_bitmap(name: str, size: tuple[int,int], scale: int = 1) -> Image.Image:
    w,h = size
    if name in {"UEBIGUEB", "UESMAUEB"}:
        image = ImageOps.colorize(title_bar(size, scale).convert("L"), "#8c795a", "#fff6de",
                                  "#e8d6ab", midpoint=100)
        draw = ImageDraw.Draw(image)
        draw.rectangle(scaled_bounds((16, 0, w-17, 0), scale), fill="#fff2cf")
        draw.rectangle(scaled_bounds((16, h-1, w-17, h-1), scale), fill="#8b7047")
        image.paste(control((16, 16), "CLOSE", scale), (0, 0))
        image.paste(navigation_icon("minimize", (16, 16), False, scale), ((w-16)*scale, 0))
    else:
        image = surface(size, scale)
        draw = ImageDraw.Draw(image)
        for x, color in enumerate(("#8b795a", "#dbcaa9", "#fff2d4", "#a38e6c")):
            draw.rectangle(scaled_bounds((x, 16, x, h-17), scale), fill=color)
            draw.rectangle(scaled_bounds((w-1-x, 16, w-1-x, h-17), scale), fill=color)
        draw.rectangle(scaled_bounds((4, 16, w-5, h-17), scale), fill="#c9b696")
        for top, direction in ((0, "up"), (h-16, "down")):
            image.paste(navigation_icon(direction, (16, 16), False, scale), (0, top*scale))
    return image


# UEMAP2.DrawOverviewViewportOutline reads an AND mask and an XOR image for each facing.
VIEWPORT_OUTLINES = (
    ((0, 0), (40, 0), (40, 40), ((1, 1), (38, 1), (38, 23), (13, 38), (1, 26))),
    ((0, 130), (0, 155), (55, 25), ((1, 10), (17, 1), (53, 1), (53, 23), (1, 23))),
    ((0, 40), (40, 40), (40, 40), ((1, 13), (25, 1), (38, 13), (38, 38), (1, 38))),
    ((0, 80), (0, 105), (55, 25), ((1, 1), (37, 1), (53, 10), (53, 23), (1, 23))),
)


def map_atlas(size: tuple[int, int], scale: int = 1) -> Image.Image:
    width, height = size
    atlas = Image.new("RGB", (width * scale, height * scale), "#45474d")
    draw = ImageDraw.Draw(atlas)
    # The first 48×38 pixels are repeated behind the non-water cells.
    draw.rectangle(scaled_bounds((0, 0, 47, 37), scale), fill="#2d6475")
    classes = ("#edd7a6", "#d1b582", "#e3a06d", "#c47772", "#a692ca", "#94b9d4",
               "#82b283", "#c3a5a4", "#d6ad74", "#bca273", "#a5bf95", "#a3a5ab", "#ab91b5")
    for row in range(38):
        band = row // 2
        grass = (53 + 3 * band, 128 + 3 * band, 45 + 2 * band)
        sand = (180 + 2 * band, 148 + 2 * band, 102 + 2 * band)
        ownership = (*PLAYER_MAP, "#999184", "#54a4ae", "#d9bb85", "#e8cb9a",
                     "#d7b982", "#e3c492", "#d8bc8c")[band]
        structures = classes[band - 1] if 1 <= band <= len(classes) else "#9e9e7e"
        if row >= 30:
            structures = ("#496a52", "#59a8af", "#aca293", "#718f64")[band - 15]
        colors = (ownership, grass, sand, grass, structures,
                  (188 - 2 * row, 180 - row, 116 - row),
                  (98 + 3 * row, 150 - row, 114 - row))
        for x, color in zip(range(48, 62, 2), colors, strict=True):
            draw.rectangle(scaled_bounds((x, row, x + 1, row), scale), fill=color)
    return atlas


def viewport_outline(size: tuple[int, int], scale: int = 1) -> Image.Image:
    width, height = size
    atlas = Image.new("RGB", (width * scale, height * scale))
    for mask_at, color_at, (w, h), outline in VIEWPORT_OUTLINES:
        dimensions = (w * scale, h * scale)
        shape = Image.new("L", dimensions)
        points = tuple((x * scale + scale // 2, y * scale + scale // 2) for x, y in outline)
        ImageDraw.Draw(shape).line((*points, points[0]), fill=255, width=scale)
        mask = Image.new("RGB", dimensions, "white")
        mask.paste("black", (0, 0, *dimensions), shape)
        color = Image.new("RGB", dimensions)
        color.paste("#ffdc69", (0, 0, *dimensions), shape)
        atlas.paste(mask, (mask_at[0] * scale, mask_at[1] * scale))
        atlas.paste(color, (color_at[0] * scale, color_at[1] * scale))
    return atlas


def map_thumb(size: tuple[int, int], scale: int = 1) -> Image.Image:
    width, height = size
    atlas = Image.new("RGB", (width * scale, height * scale))
    for (w, h), mask_at, color_at in (((20, 16), (0, 0), (20, 0)),
                                       ((16, 20), (0, 16), (16, 16))):
        dimensions = (w * scale, h * scale)
        bounds = scaled_bounds((1, 1, w - 2, h - 2), scale)
        shape = Image.new("L", dimensions)
        ImageDraw.Draw(shape).rounded_rectangle(bounds, radius=3 * scale, fill=255)
        mask = Image.new("RGB", dimensions, "white")
        mask.paste("black", (0, 0, *dimensions), shape)
        color = Image.new("RGB", dimensions)
        color.paste(surface((w, h), scale), (0, 0), shape)
        draw = ImageDraw.Draw(color)
        draw.rounded_rectangle(bounds, radius=3 * scale, outline="#685740", width=scale)
        draw.rectangle(scaled_bounds((4, 2, w-5, 2), scale), fill="#fff3d8")
        draw.rectangle(scaled_bounds((4, h-3, w-5, h-3), scale), fill="#9a794e")
        for offset in (-3, 0, 3):
            x = w // 2 + offset
            draw.rectangle(scaled_bounds((x, h//2-2, x, h//2+2), scale), fill="#455d52")
            draw.rectangle(scaled_bounds((x+1, h//2-2, x+1, h//2+2), scale), fill="#e9d9b7")
        atlas.paste(mask, (mask_at[0] * scale, mask_at[1] * scale))
        atlas.paste(color, (color_at[0] * scale, color_at[1] * scale))
    return atlas


OVERVIEW_ART = {"UEBERMA2": map_atlas, "UERECHT": viewport_outline, "SCROLL1": map_thumb}
