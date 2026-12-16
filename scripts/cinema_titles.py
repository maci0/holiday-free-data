"""Supersampled film titles and the curved screen rim for TV news."""

from math import cos, pi, sin

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


def title_card(size: tuple[int, int], flight: bool, english: bool) -> Image.Image:
    w, h = 1728, 1280
    dark = not (flight or english)
    layer = Image.new("RGBA", (w, h))
    cx, cy = (468, 248) if flight else (864, 627)
    scale = .62 if flight else 1.
    navy = "#0a2036"
    letters = Image.new("L", (w, h))
    mask = ImageDraw.Draw(letters)
    headline = ImageFont.truetype("DejaVuSerif-BoldItalic.ttf", round(235 * scale))
    subtitle = ImageFont.truetype("DejaVuSans-Bold.ttf", round(98 * scale))
    mask.text((cx - 16 * scale, cy), "Holiday", font=headline, anchor="mm", fill=255)
    mask.text((cx, cy + 183 * scale), "I S L A N D", font=subtitle, anchor="mm", fill=255)

    # The low sun and two reflections repeat the motif on the title screen.
    x, y = cx, round(cy - 143 * scale)
    radius = round(67 * scale)
    mask.pieslice((x - radius, y - radius, x + radius, y + radius), 180, 360, fill=255)
    for i in range(13):
        angle = pi * i / 12
        a, b = radius * 1.22, radius * (1.85 if i % 2 == 0 else 1.6)
        mask.line((x + cos(angle) * a, y - sin(angle) * a, x + cos(angle) * b, y - sin(angle) * b),
                  fill=255, width=round(scale * 9))
    for side in (-1, 1):
        mask.line((x + side * 150 * scale, y, x + side * 465 * scale, y), fill=255, width=5)
        mask.line((x + side * 352 * scale, cy + 188 * scale, x + side * 505 * scale, cy + 188 * scale),
                  fill=255, width=6)
    for i, span in enumerate((59, 39)):
        dy = y + (13 + 14 * i) * scale
        mask.line((x - span * scale, dy, x + span * scale, dy), fill=255, width=round(6 * scale))

    outline = letters.filter(ImageFilter.MaxFilter(9 if flight else 13))
    shadow = Image.new("L", (w, h))
    shadow.paste(outline, (3, 8))
    if not dark:
        layer.paste("#051524", (0, 0, w, h), shadow.filter(ImageFilter.GaussianBlur(19)))
    layer.paste("#9c622c" if dark else "#683e27", (0, 0, w, h), shadow)
    layer.paste("#fff3cc" if dark else navy, (0, 0, w, h), outline)
    tones = ("#133e54", "#095d69", "#112e45") if dark else ("#ffba56", "#fff5bc", "#e69a37")
    foil = ImageOps.colorize(Image.linear_gradient("L"), tones[0], tones[2], tones[1])
    foil = foil.resize((w, round(540 * scale)), Image.Resampling.BICUBIC)
    layer.paste(foil, (0, round(cy - 280 * scale)), letters.crop(
        (0, round(cy - 280 * scale), w, round(cy - 280 * scale) + foil.height)))
    return layer.resize(size, Image.Resampling.LANCZOS)


def tv_rim(size: tuple[int, int]) -> Image.Image:
    w, h = size[0] * 4, size[1] * 4
    rim = Image.new("RGBA", (w, h), "#52342b")
    draw = ImageDraw.Draw(rim)
    # A curved glass aperture with thin gold and charcoal rims.
    for pad, color in ((2, "#bb8952"), (6, "#f4cb86"), (9, "#583527"),
                       (12, "#1b181b"), (21, "#090e15"), (24, "#00000000")):
        points = []
        for i in range(480):
            angle = i * pi / 240
            x, y = cos(angle), sin(angle)
            points.append((w / 2 + (w / 2 - pad) * abs(x) ** .22 * (1 if x > 0 else -1),
                           h / 2 + (h / 2 - pad) * abs(y) ** .22 * (1 if y > 0 else -1)))
        draw.polygon(points, fill=color)
    return rim.resize(size, Image.Resampling.LANCZOS)
