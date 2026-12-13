"""Render the news desk and the monitor's two independently animated face regions."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from control_art import surface
from main_toolbar import gradient, icon_tile, symbol, title_bar

NEWS_ART = {
    "TVBILD": "news-desk", "TVANIM": "news-presenter-frames",
    "TVKNOPF": "news-buttons", "TVLEIS": "news-title", "TVRAHMEN": "news-frame",
}
NEWS_SCALE = 8
INSET = "#393637"
EDGE = "#eeeeee"
GOLD = "#ffcb52"
STUDIO = (203, 58)
STUDIO_SIZE = 120
# The engine selects the mouth and eyelid phases independently.
FACE_REGIONS = ((242, 117, 40, 16), (243, 91, 40, 20))
BUTTONS = ("locate", "left", "right", "close")


def box(coords: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    left, top, right, bottom = coords
    return (left * NEWS_SCALE, top * NEWS_SCALE, right * NEWS_SCALE - 1, bottom * NEWS_SCALE - 1)


def paste(base: Image.Image, overlay: Image.Image, x: int, y: int) -> None:
    base.paste(overlay, (x * NEWS_SCALE, y * NEWS_SCALE))


def panel(size: tuple[int, int]) -> Image.Image:
    return surface(size, NEWS_SCALE)


def studio_pose(still: Image.Image, phase: int) -> Image.Image:
    if phase == 0:
        return still
    s = NEWS_SCALE
    overlay = Image.new("RGBA", still.size)
    draw = ImageDraw.Draw(overlay)
    lid = (1.2, 2.3, 3.0, 1.7)[phase - 1]
    for x, skin in ((48.8, "#ad6840"), (70.1, "#a56542")):
        y = 43.5
        draw.ellipse(tuple(round(v * s) for v in (x-5.2,y-lid,x+5.5,y+lid)), fill=skin)
        draw.arc(tuple(round(v * s) for v in (x-5.1,y-1.2,x+5.3,y+lid)), 9, 175,
                 fill="#673621", width=s // 2)
    x, y = 59.3, 66.0
    half_width, opening = ((7.8, 1.4), (7.1, 2.6), (5.2, 3.3), (8.2, 1.9))[phase - 1]
    draw.ellipse(tuple(round(v * s) for v in (x-half_width, y-opening-1, x+half_width, y+opening+1)),
                 fill="#a05036")
    draw.ellipse(tuple(round(v * s) for v in (x-half_width+.7, y-opening, x+half_width-.7, y+opening)),
                 fill="#542c26")
    if opening >= 1.9:
        draw.ellipse(tuple(round(v * s) for v in (x-half_width*.68,y-opening+.4,x+half_width*.68,y-.25)),
                     fill="#ddaf90")
    softened = overlay.filter(ImageFilter.GaussianBlur(.26 * s))
    return Image.alpha_composite(still.convert("RGBA"), softened).convert("RGB")


def animation(poses: list[Image.Image], scale: int) -> Image.Image:
    image = Image.new("RGB", (200 * scale, 36 * scale), INSET)
    for phase, pose in enumerate(poses):
        for (x, y, width, height), offset in zip(FACE_REGIONS, (0, 16), strict=True):
            x -= STUDIO[0]
            y -= STUDIO[1]
            bounds = (x * scale, y * scale, (x + width) * scale, (y + height) * scale)
            crop = pose.crop(bounds)
            if phase:
                # Keep the blit boundary stable against movement and resampling.
                idle = poses[0].crop(bounds)
                w, h = idle.size
                for edge in ((0, 0, w, scale), (0, h - scale, w, h),
                             (0, 0, scale, h), (w - scale, 0, w, h)):
                    crop.paste(idle.crop(edge), edge)
            image.paste(crop, (phase * 40 * scale, offset * scale))
    return image


def monitor_background(studio: Image.Image) -> Image.Image:
    s = NEWS_SCALE
    image = gradient((352*s, 319*s), "#bb8555", "#6c3925", "#c6985e")
    draw = ImageDraw.Draw(image)
    for inset, color in enumerate(("#382016", "#f3ce93", "#794429")):
        draw.rectangle(box((inset, inset, 352-inset, 319-inset)), outline=color, width=s)

    # A curved glass screen, with clear rectangles for the two native picture blits.
    bounds = box((10, 9, 342, 273))
    draw.rounded_rectangle(box((6, 5, 346, 277)), radius=22*s, fill="#2f1b1a", outline="#edbd76", width=s)
    sky = gradient((352*s, 273*s), "#714aa7", "#e5b8f5", "#ffd6a2")
    mask = Image.new("L", sky.size)
    ImageDraw.Draw(mask).rounded_rectangle(bounds, radius=19*s, fill=255)
    image.paste(sky, (0, 0), mask)
    palm = symbol("park").getchannel("A").resize((112*s, 112*s), Image.Resampling.LANCZOS)
    image.paste("#ab76b4", (12*s, 94*s, 124*s, 206*s), palm)
    draw.rounded_rectangle(bounds, radius=19*s, outline="#513044", width=s)
    draw.rounded_rectangle(box((11, 10, 341, 272)), radius=18*s, outline="#ffe8cb", width=s)
    for i in range(4):
        draw.line(box((31+i*4, 38+i*4, 172-i*4, 39+i*4)), fill="#ffcd62", width=s)
    badge = symbol("news").resize((48*s, 48*s), Image.Resampling.LANCZOS)
    image.paste(badge, (78*s, 20*s), badge)
    draw.rounded_rectangle(box((185, 28, 333, 53)), radius=6*s, fill="#fff6df", outline="#5c366a", width=s)
    for x, y, side in ((54, 72, 125), (*STUDIO, STUDIO_SIZE)):
        draw.rectangle(box((x-4, y-4, x+side+4, y+4+side)), fill=INSET, outline="#fff0c5", width=s)
    paste(image, studio, *STUDIO)

    # Four 14-pixel lines fit between the two rules.
    draw.rounded_rectangle(box((13, 205, 339, 271)), radius=9*s, fill="#71152c", outline="#3a1127", width=s)
    draw.rectangle(box((23, 207, 329, 209)), fill=GOLD)
    draw.rectangle(box((23, 269, 329, 270)), fill="#e95a42")
    for left in (21, 268):
        for x in range(left, left+64, 5):
            draw.rounded_rectangle(box((x, 285, x+3, 306)), radius=s, fill="#301d19")
            draw.line(box((x+3, 286, x+4, 306)), fill="#e5b87a", width=s)
    draw.rounded_rectangle(box((101, 277, 253, 314)), radius=4*s, fill="#392829", outline="#d7ab75", width=s)
    for index, icon in enumerate(BUTTONS):
        tile = icon_tile(icon, (32, 32), scale=s)
        if index == 0:
            # MONITOR only paints an active locator when the story has a map position.
            tile = ImageOps.colorize(tile.convert("L"), "#61554d", "#aa9e91")
        paste(image, tile, 107 + index * 36, 278)
    return image


def monitor(size: tuple[int, int], name: str, art: Path, *, truecolor: bool = False) -> tuple[Image.Image, Image.Image]:
    if name in {"TVBILD", "TVANIM"}:
        with Image.open(art / "news-presenter.webp") as portrait:
            side = STUDIO_SIZE * NEWS_SCALE
            studio = portrait.resize((side, side), Image.Resampling.LANCZOS)
        poses = [studio_pose(studio, phase) for phase in range(5)]
        background = monitor_background(studio)
        native_poses = [pose.resize((STUDIO_SIZE, STUDIO_SIZE), Image.Resampling.LANCZOS) for pose in poses]
        indexed = Image.new("RGB", (352, 355))
        indexed.paste(background.resize((352, 319), Image.Resampling.LANCZOS))
        indexed.paste(native_poses[0], STUDIO)
        indexed.paste(animation(native_poses, 1), (0, 319))
        # A shared palette keeps the independently blitted face crops matched to the surrounding portrait.
        if not truecolor:
            palette = indexed.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
            # Diffuse the sky gradient, keeping identical palette indices along the face patches.
            sky = indexed.crop((12, 11, 340, 205)).quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG)
            for area in ((30, 20, 173, 68), (54, 72, 179, 197), (203, 58, 323, 178)):
                sky.paste(palette.crop(area), (area[0]-12, area[1]-11))
            palette.paste(sky, (12, 11))
            indexed = palette
        if name == "TVBILD":
            return background, indexed.crop((0, 0, 352, 319))
        return animation(poses, NEWS_SCALE), indexed.crop((0, 319, 200, 355))

    image = panel(size)
    width, height = size
    draw = ImageDraw.Draw(image)
    if name == "TVKNOPF":
        for index, icon in enumerate(BUTTONS):
            paste(image, icon_tile(icon, (32, 32), pressed=True, scale=NEWS_SCALE), index * 36, 0)
    elif name == "TVLEIS":
        image = title_bar(size, NEWS_SCALE)
        draw = ImageDraw.Draw(image)
        draw.rectangle(box((17, 15, width - 1, 16)), fill=GOLD)
        paste(image, icon_tile("close", (16, 16), scale=NEWS_SCALE), 0, 0)
    else:
        draw.rectangle(box((0, 0, width, height)), outline=EDGE, width=NEWS_SCALE)
        draw.rectangle(box((7, 7, width - 7, height - 7)), fill=INSET, outline="#c6c6c6", width=NEWS_SCALE)
        draw.rectangle(box((15, height - 13, width - 15, height - 12)), fill=GOLD)
    return image, image.resize(size, Image.Resampling.LANCZOS)
