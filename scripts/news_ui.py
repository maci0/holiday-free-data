"""Render the news desk and the monitor's two independently animated face regions."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from control_art import surface
from main_toolbar import icon_tile, title_bar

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
    image = panel((352, 319))
    draw = ImageDraw.Draw(image)
    for coords, fill, outline in (
        ((15, 22, 337, 208), "#777477", "#f6f6f6"),
        ((48, 66, 185, 203), INSET, EDGE),
        ((194, 31, 327, 52), "#dadada", "#686368"),
        ((198, 53, 328, 183), INSET, EDGE),
        ((16, 209, 336, 273), "#3b373d", "#807980"),
        ((16, 274, 336, 314), "#a5a5a5", "#686368"),
    ):
        draw.rectangle(box(coords), fill=fill, outline=outline, width=NEWS_SCALE)
    draw.rectangle(box((54, 57, 179, 58)), fill=GOLD)
    draw.rectangle(box((203, 185, 323, 187)), fill=GOLD)
    for y in range(74,195,6):
        draw.rectangle(box((22,y,40,y+2)),fill="#292627")
        draw.rectangle(box((22,y+2,40,y+3)),fill="#a4a3a3")
    for x in (55,63,71):
        draw.ellipse(box((x,46,x+5,51)),fill="#ffb345" if x == 55 else "#42d5bc")
    paste(image, studio, *STUDIO)
    draw.rectangle(box((107, 278, 139, 310)), fill=INSET, outline="#898589", width=NEWS_SCALE)
    for index, icon in enumerate(BUTTONS[1:], 1):
        paste(image, icon_tile(icon, (32, 32), scale=NEWS_SCALE), 107 + index * 36, 278)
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
            indexed = indexed.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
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
