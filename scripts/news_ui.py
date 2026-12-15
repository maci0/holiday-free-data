"""Render the news desk and the monitor's two independently animated face regions."""

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from main_toolbar import control_face, gradient, icon_tile, inlay, symbol, title_bar

NEWS_ART = {
    "TVBILD": "news-desk", "TVANIM": "news-presenter-frames",
    "TVKNOPF": "news-buttons", "TVLEIS": "news-title", "TVRAHMEN": "news-frame",
}
NEWS_SCALE = 8
INSET = "#142328"
GOLD = "#e9c184"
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


def console_key(icon: str, active: bool) -> Image.Image:
    s = NEWS_SCALE
    if icon == "close":
        colors = ("#783c2f", "#572620", "#3d201b") if active else ("#a15039", "#79352a", "#4d2821")
    elif icon == "locate" and not active:
        colors = ("#61594b", "#3b3931", "#2e302b")
    else:
        colors = ("#284044", "#496762", "#384d4e") if active else ("#4b7371", "#27464c", "#162d34")
    tile = Image.new("RGB", (32*s, 32*s), "#302b2a")
    draw = ImageDraw.Draw(tile)
    draw.rounded_rectangle(box((0, 0, 32, 32)), radius=3*s, fill="#191d1c")
    draw.rounded_rectangle(box((1, 1, 31, 31)), radius=2*s,
                           fill="#896642" if active else "#c9a170")
    draw.line((4*s, 30*s, 28*s, 30*s), fill="#d9ae71" if active else "#503818", width=s)
    face = gradient((28*s, 28*s), *colors)
    glow = Image.radial_gradient("L").resize(face.size, Image.Resampling.BICUBIC).point(
        lambda value: max(0, 32 - value // 5)
    )
    face.paste("#d4baa0", (0, 0, *face.size), glow)
    mask = Image.new("L", face.size)
    ImageDraw.Draw(mask).rounded_rectangle(box((0, 0, 28, 28)), radius=2*s, fill=255)
    tile.paste(face, (2*s, 2*s), mask)
    draw.rounded_rectangle(box((2, 2, 30, 30)), radius=2*s,
                           outline="#23302f" if active else "#70583c", width=s//2)
    draw.arc(box((2, 2, 10, 10)), 180, 270, fill="#1d292a" if active else "#edd1a0", width=s//2)
    draw.line((6*s, 2*s, 26*s, 2*s), fill="#1d292a" if active else "#edd1a0", width=s//2)
    draw.line((5*s, 29*s, 27*s, 29*s), fill="#b89a70" if active else "#201e1c", width=s//2)

    badge = symbol(icon).resize((22*s, 22*s), Image.Resampling.LANCZOS)
    alpha = badge.getchannel("A")
    if icon in {"left", "right"}:
        badge = ImageOps.colorize(badge.convert("L"), "#915e38", "#fff1c4", "#e7ce9d", midpoint=89)
    elif icon == "locate" and not active:
        badge = ImageOps.colorize(badge.convert("L"), "#292c2b", "#a29b80")
    y = 6 if active else 4
    shadow = alpha.filter(ImageFilter.GaussianBlur(s*.45))
    tile.paste("#181b1a", (5*s, (y+1)*s), shadow)
    tile.paste(badge, (5*s, y*s), alpha)
    return tile


def cabinet(size: tuple[int, int]) -> Image.Image:
    s = NEWS_SCALE
    w, h = size
    tone = gradient((w*s, h*s), "#d5a06c", "#563321", "#a77148")
    image = Image.blend(control_face(size, s, "walnut"), tone, .52)
    draw = ImageDraw.Draw(image)
    for inset, color in enumerate(("#32221c", "#e0b986", "#704528")):
        draw.rectangle(box((inset, inset, w-inset, h-inset)), outline=color, width=s)
    return image


def glass_bezel(image: Image.Image, bounds: tuple[int, int, int, int]) -> None:
    x, y, right, bottom = bounds
    draw = ImageDraw.Draw(image)
    for inset, radius, color in ((0, 12, "#372315"), (1, 11, GOLD), (2, 10, "#866343"),
                                 (3, 9, "#312b2a"), (5, 7, "#182025"), (7, 5, INSET)):
        draw.rounded_rectangle(box((x+inset, y+inset, right-inset, bottom-inset)),
                               radius=radius*NEWS_SCALE, fill=color)
    draw.rounded_rectangle(box((x+3, y+3, right-3, bottom-3)), radius=9*NEWS_SCALE,
                           outline="#4e463d", width=NEWS_SCALE//2)
    draw.arc(box((x+1, y+1, x+24, y+24)), 183, 267, fill="#ffe3b3", width=NEWS_SCALE//2)


def broadcast_seal(image: Image.Image) -> None:
    s = NEWS_SCALE
    d = ImageDraw.Draw(image)
    for left, direction in ((78, -1), (127, 1)):
        for y, length, color in ((31, 51, "#416d77"), (36, 47, "#c8a477"),
                                 (41, 41, "#9e825d"), (46, 33, "#527783")):
            end = left + direction*length
            d.line((left*s, y*s, end*s, y*s), fill=color, width=s)
            d.ellipse(box((end-1, y-1, end+1, y+1)), fill=color)
    d.ellipse(box((76, 15, 129, 66)), fill="#102a37")
    for inset, color in enumerate(("#795f46", "#e8bf86", "#9d784e", "#315e70", "#162f3e")):
        d.ellipse(box((77+inset, 13+inset, 128-inset, 64-inset)), fill=color)
    d.arc(box((78, 14, 127, 63)), 176, 301, fill="#ffe4aa", width=s//2)
    d.arc(box((81, 17, 124, 60)), 8, 152, fill="#382a22", width=s)
    enamel = gradient((41*s, 41*s), "#527884", "#255462", "#102e3c")
    mask = Image.new("L", enamel.size)
    ImageDraw.Draw(mask).ellipse(box((0, 0, 41, 41)), fill=255)
    image.paste(enamel, (82*s, 18*s), mask)
    for x, y in ((91, 26), (102, 22), (113, 26), (88, 32), (117, 32)):
        d.line((x*s, y*s, (x+.5)*s, (y+.75)*s), fill="#9a9374", width=s//2)
    d.ellipse(box((94, 25, 111, 42)), fill="#a77a49")
    d.ellipse(box((95, 25, 110, 40)), fill="#eed092")
    d.arc(box((96, 26, 109, 39)), 181, 315, fill="#fff1b8", width=s//2)
    d.polygon([(x*s, y*s) for x, y in ((85, 42), (94, 36), (101, 42), (112, 35), (120, 41),
                                       (120, 45), (85, 45))], fill="#152f36")
    for y, x, color in ((44, 87, "#81a79e"), (48, 89, "#dcb88a"), (52, 94, "#91b4a7")):
        d.arc(box((x, y-3, 205-x, y+3)), 5, 175, fill=color, width=s)


def studio_backdrop(art: Path) -> Image.Image:
    s = NEWS_SCALE
    size = (332*s, 264*s)
    with Image.open(art / "far-shore.webp") as coast:
        scenery = ImageOps.fit(coast.convert("L"), size, method=Image.Resampling.LANCZOS)
    muted = ImageOps.colorize(scenery, "#0c263a", "#5d9293", "#296077")
    glass = gradient(size, "#163447", "#225568", "#112c39")
    studio = Image.blend(glass, muted, .52)
    falloff = Image.radial_gradient("L").resize(size, Image.Resampling.BICUBIC).point(
        lambda value: max(0, (value - 85) // 2)
    )
    studio.paste("#0b242d", (0, 0, *size), falloff)
    reflection = Image.new("L", studio.size)
    draw = ImageDraw.Draw(reflection)
    draw.polygon([(x*s, y*s) for x, y in ((0, 0), (237, 0), (156, 46), (0, 105))], fill=47)
    draw.polygon([(x*s, y*s) for x, y in ((0, 108), (156, 49), (167, 44), (0, 116))], fill=21)
    studio.paste("#81a8a8", (0, 0, *size), reflection.filter(ImageFilter.GaussianBlur(1.8*s)))
    draw = ImageDraw.Draw(studio)
    for inset in (0, 16, 36, 62):
        draw.ellipse(box((-39+inset, -92+inset, 371-inset, 299-inset)),
                     outline="#4a7882", width=s//3)
    for x in range(11, 332, 16):
        draw.line((x*s, 10*s, x*s, 13*s), fill="#658e91", width=s//2)
    return studio


def studio_pose(still: Image.Image, phase: int) -> Image.Image:
    if phase == 0:
        return still
    s = NEWS_SCALE
    pose = still.copy()
    for left, right in ((40, 55), (62, 78)):
        # Compress the eye between the brow and cheek, retaining the painted skin and lashes.
        source = (39, 41, 46, 50)
        half_open = (1.5, .85, .32, 1.15)[phase - 1]
        target = (39, 44.3-half_open, 44.3+half_open, 50)
        eye = Image.new("RGB", ((right-left)*s, 11*s))
        for y0, y1, t0, t1 in zip(source[:-1], source[1:], target[:-1], target[1:], strict=True):
            top = round((t0-39)*s)
            band = still.crop((left*s, y0*s, right*s, y1*s))
            eye.paste(band.resize((eye.width, round((t1-39)*s)-top), Image.Resampling.LANCZOS), (0, top))
        mask = Image.new("L", eye.size)
        ImageDraw.Draw(mask).ellipse((s//2, s//2, eye.width-s//2, eye.height-s//2), fill=255)
        pose.paste(eye, (left*s, 39*s), mask.filter(ImageFilter.GaussianBlur(.45*s)))
    overlay = Image.new("RGBA", still.size)
    draw = ImageDraw.Draw(overlay)
    x, y = 59, 65.4
    half_width, opening = ((8.1, .85), (7.2, 1.9), (5.9, 2.65), (8.2, 1.4))[phase - 1]
    rim = tuple(round(v*s) for v in (x-half_width, y-opening*.75, x+half_width, y+opening))
    draw.ellipse(rim, fill="#4b281f", outline="#874835", width=s//2)
    if opening > 1:
        # A narrow strip of enamel catches light inside the upper lip.
        teeth = (x-half_width*.69, y-opening*.59, x+half_width*.69, y+opening*.35)
        draw.pieslice(tuple(round(v*s) for v in teeth), 0, 180, fill="#ddc4aa")
        tint = (x-half_width*.65, y+opening*.01, x+half_width*.65, y+opening*1.03)
        draw.arc(tuple(round(v*s) for v in tint), 11, 155, fill="#b97054", width=max(1, s//3))
    softened = overlay.convert("RGBa").filter(ImageFilter.GaussianBlur(.22*s)).convert("RGBA")
    return Image.alpha_composite(pose.convert("RGBA"), softened).convert("RGB")


def animation(poses: list[Image.Image], scale: int) -> Image.Image:
    image = Image.new(poses[0].mode, (200 * scale, 36 * scale))
    if (palette := poses[0].getpalette()) is not None:
        image.putpalette(palette)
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


def monitor_background(studio: Image.Image, art: Path) -> Image.Image:
    s = NEWS_SCALE
    image = cabinet((352, 319))
    glass_bezel(image, (3, 3, 349, 276))
    screen = studio_backdrop(art)
    mask = Image.new("L", screen.size)
    ImageDraw.Draw(mask).rounded_rectangle(box((0, 0, 332, 264)), radius=6*s, fill=255)
    image.paste(screen, (9*s, 9*s), mask)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(box((9, 9, 341, 273)), radius=6*s, outline="#87a7a6", width=s//2)
    broadcast_seal(image)

    # MONITOR draws the date at (192, 38) across 135 pixels.
    draw.rounded_rectangle(box((185, 29, 334, 54)), radius=4*s, fill="#16333c", outline=GOLD, width=s)
    plate = gradient((145*s, 20*s), "#a98e65", "#faf0d2", "#e3c794")
    mask = Image.new("L", plate.size)
    ImageDraw.Draw(mask).rounded_rectangle(box((0, 0, 145, 20)), radius=2*s, fill=255)
    image.paste(plate, (187*s, 32*s), mask)

    for x, y, side in ((54, 72, 125), (*STUDIO, STUDIO_SIZE)):
        draw.rounded_rectangle(box((x-5, y-4, x+side+5, y+side+6)), radius=3*s, fill="#11262c")
        draw.rounded_rectangle(box((x-4, y-4, x+side+4, y+side+4)), radius=2*s,
                               fill="#ad895d", outline="#8d6744", width=s)
        draw.rectangle(box((x-2, y-2, x+side+2, y+side+2)), fill="#10282e", outline="#513d2d", width=s)
        draw.line(((x-3)*s, (y+side+1)*s, (x-3)*s, (y-3)*s, (x+side+2)*s, (y-3)*s),
                  fill="#edc991", width=s//2, joint="curve")
        draw.line(((x+side+2)*s, (y-2)*s, (x+side+2)*s, (y+side+2)*s,
                   (x-2)*s, (y+side+2)*s), fill="#5e4735", width=s//2, joint="curve")
    paste(image, studio, *STUDIO)

    # Keep the headline field clear through four lines at y=214, 228, 242 and 256.
    draw.rounded_rectangle(box((13, 205, 339, 272)), radius=5*s, fill="#13262e", outline="#ad8a5d", width=s)
    caption = gradient((322*s, 63*s), "#172631", "#183440", "#10212c")
    mask = Image.new("L", caption.size)
    ImageDraw.Draw(mask).rounded_rectangle(box((0, 0, 322, 63)), radius=3*s, fill=255)
    image.paste(caption, (15*s, 207*s), mask)
    draw.rectangle(box((22, 208, 330, 209)), fill=GOLD)
    draw.rectangle(box((22, 269, 330, 270)), fill="#566e69")

    for left in (17, 265):
        draw.rounded_rectangle(box((left, 282, left+70, 309)), radius=5*s,
                               fill="#452c22", outline="#e3b483", width=s)
        draw.rounded_rectangle(box((left+2, 284, left+68, 307)), radius=3*s, fill="#4e3e31",
                               outline="#201b17", width=s)
        for y in range(286, 306, 4):
            slot = gradient((62*s, 3*s), "#1b1a17", "#0e1311", "#5b4c36")
            mask = Image.new("L", slot.size)
            ImageDraw.Draw(mask).rounded_rectangle(box((0, 0, 62, 3)), radius=s, fill=255)
            image.paste(slot, ((left+4)*s, y*s), mask)
            for x in range(left+8, left+64, 3):
                draw.line((x*s, (y+1)*s, x*s, (y+2.5)*s), fill="#605543", width=s//2)
            draw.line(((left+6)*s, (y+3)*s-1, (left+64)*s, (y+3)*s-1),
                      fill="#b79871", width=s//3)
    for left in (6, 338):
        pin = inlay(7, 8*s)
        image.paste(pin, (left*s, 292*s), pin)
    draw.rounded_rectangle(box((102, 276, 252, 313)), radius=4*s,
                           fill="#302b2a", outline="#d7ad7d", width=s)
    for index, icon in enumerate(BUTTONS):
        paste(image, console_key(icon, active=False), 107 + index * 36, 278)
    return image


def monitor(size: tuple[int, int], name: str, art: Path, *, truecolor: bool = False) -> tuple[Image.Image, Image.Image]:
    if name in {"TVBILD", "TVANIM"}:
        with Image.open(art / "news-presenter.webp") as portrait:
            side = STUDIO_SIZE * NEWS_SCALE
            studio = portrait.convert("RGB").resize((side, side), Image.Resampling.LANCZOS)
            studio = studio.filter(ImageFilter.UnsharpMask(radius=3.3, percent=35, threshold=4))
            edge = Image.radial_gradient("L").resize(studio.size, Image.Resampling.BICUBIC).point(
                lambda value: max(0, (value - 112) // 3)
            )
            studio.paste("#14282d", (0, 0, side, side), edge)
        poses = [studio_pose(studio, phase) for phase in range(5)]
        background = monitor_background(studio, art)
        native_poses = [pose.resize((STUDIO_SIZE, STUDIO_SIZE), Image.Resampling.LANCZOS) for pose in poses]
        indexed = Image.new("RGB", (352, 355))
        indexed.paste(background.resize((352, 319), Image.Resampling.LANCZOS))
        indexed.paste(native_poses[0], STUDIO)
        indexed.paste(animation(native_poses, 1), (0, 319))
        # A shared palette keeps the independently blitted face crops matched to the surrounding portrait.
        if not truecolor:
            still = native_poses[0]
            swatch = ImageOps.expand(indexed, (0, 0, 0, STUDIO_SIZE))
            for x in (0, 116, 232):
                swatch.paste(still, (x, indexed.height))
            palette = swatch.quantize(colors=256, method=Image.Quantize.MEDIANCUT).crop((0, 0, *indexed.size))
            desk = indexed.crop((0, 0, 352, 319)).quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG)
            idle = still.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG)
            dithered = [idle]
            for pose in native_poses[1:]:
                # Retain the idle grain wherever the presenter has not moved.
                motion = ImageChops.difference(pose, still).convert("L").point([0] + [255] * 255)
                frame = idle.copy()
                frame.paste(pose.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG), mask=motion)
                dithered.append(frame)
            desk.paste(idle, STUDIO)
            palette.paste(desk)
            palette.paste(animation(dithered, 1), (0, 319))
            indexed = palette
        if name == "TVBILD":
            return background, indexed.crop((0, 0, 352, 319))
        return animation(poses, NEWS_SCALE), indexed.crop((0, 319, 200, 355))

    width, height = size
    if name == "TVKNOPF":
        image = Image.new("RGB", (width * NEWS_SCALE, height * NEWS_SCALE), "#302b2a")
        for index, icon in enumerate(BUTTONS):
            paste(image, console_key(icon, active=True), index * 36, 0)
    elif name == "TVLEIS":
        enamel = title_bar(size, NEWS_SCALE).convert("L")
        image = ImageOps.colorize(enamel, "#0b1926", "#ffe1aa", "#315365", midpoint=92)
        ImageDraw.Draw(image).rectangle(box((16, 15, width, 16)), fill=GOLD)
        paste(image, icon_tile("close", (16, 16), scale=NEWS_SCALE), 0, 0)
    else:
        image = cabinet(size)
        glass_bezel(image, (3, 3, width-3, height-3))
    return image, image.resize(size, Image.Resampling.LANCZOS)
