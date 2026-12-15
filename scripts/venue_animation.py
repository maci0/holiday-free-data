"""Native frame dimensions shared by the Cycles renderer and sprite packer."""

from __future__ import annotations

from math import exp
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

RENDER_SCALE = 20
SEQUENCES = (
    range(339, 359),
    range(359, 364),
    range(364, 372),
    range(372, 380),
    range(432, 438),
    range(438, 447),
    range(447, 454),
    range(454, 461),
    range(461, 467),
    range(467, 478),
    *(range(start, start + 4) for start in range(478, 502, 4)),
    range(502, 504),
)
SIZES = (
    (32, 32),
    (8, 24),
    (36, 24),
    (12, 10),
    (12, 8),
    (22, 15),
    (16, 13),
    (10, 12),
    (48, 53),
    (37, 20),
    (36, 20),
    (36, 20),
    (30, 20),
    (30, 20),
    (30, 19),
    (30, 19),
    (94, 62),
)
RESORT_SEQUENCES = (
    range(504, 514),
    range(514, 524),
    range(524, 533),
    *(range(start, start + 10) for start in range(533, 663, 10)),
)
RESORT_SIZES = (
    (39, 21),
    (16, 13),
    (23, 27),
    (49, 25),
    (30, 21),
    (23, 15),
    (28, 21),
    (20, 17),
    (58, 27),
    (29, 13),
    (20, 11),
    (23, 24),
    (15, 14),
    (33, 16),
    (16, 21),
    (13, 14),
)
BLANK_FRAMES = (522, 523)

SHEETS = (("venue-renders", SEQUENCES), ("resort-animations", RESORT_SEQUENCES))
GROUPS = SEQUENCES + RESORT_SEQUENCES
FRAME_SIZES = {
    frame: (w, 0 if frame in BLANK_FRAMES else h)
    for group, (w, h) in zip(GROUPS, SIZES + RESORT_SIZES, strict=True)
    for frame in group
}


# Five rows of pixels keep the counters open when a sign is only 16 pixels wide.
LETTERS = {
    "A": ("010", "101", "111", "101", "101"),
    "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"),
    "D": ("1110", "1001", "1001", "1001", "1110"),
    "E": ("111", "100", "110", "100", "111"),
    "G": ("0111", "1000", "1011", "1001", "0111"),
    "H": ("1001", "1001", "1111", "1001", "1001"),
    "I": ("1", "1", "1", "1", "1"),
    "K": ("1001", "1010", "1100", "1010", "1001"),
    "L": ("100", "100", "100", "100", "111"),
    "N": ("1001", "1101", "1011", "1001", "1001"),
    "O": ("111", "101", "101", "101", "111"),
    "P": ("1110", "1001", "1110", "1000", "1000"),
    "R": ("1110", "1001", "1110", "1010", "1001"),
    "S": ("111", "100", "111", "001", "111"),
    "T": ("111", "010", "010", "010", "010"),
    "Y": ("101", "101", "010", "010", "010"),
}
SIGNS = (
    (range(359, 364), "BAR", 3, (2, 3, 6, 22), "#ffba43"),
    (range(364, 372), "PLAY", 4, (8, 4, 28, 10), "#ff4594"),
    (range(504, 514), "GRAND", 6, (5, 5, 34, 12), "#ff60a9"),
    (range(514, 522), "BAY", 3, (2, 3, 14, 8), "#b3edff"),
    (range(524, 533), "KING", 9, (3, 8, 20, 14), "#ffda57"),
    (range(543, 553), "HOTEL", 6, (3, 6, 27, 12), "#5bfff2"),
    (range(593, 603), "CASINO", 4, (2, 4, 27, 9), "#ff6cac"),
)
SIGN_FRAMES = {frame: sign for sign in SIGNS for frame in sign[0]}
DISCO_FRAMES = range(502, 504)


def light_tubes(
    face: Image.Image, tubes: Image.Image, phase: float, color: str, scale: int, *, vertical: bool = False,
) -> None:
    from PIL import Image, ImageChops, ImageFilter

    length = face.height if vertical else face.width
    sweep = Image.new("L", (length, 1))
    offsets = [(x / length - phase + .5) % 1 - .5 for x in range(length)]
    sweep.putdata([round(255 * exp(-(offset / .15) ** 2)) for offset in offsets])
    if vertical:
        sweep = sweep.transpose(Image.Transpose.TRANSPOSE)
    gleam = ImageChops.multiply(tubes, sweep.resize(face.size))
    halo = ImageChops.lighter(tubes.point(lambda a: a * .45), gleam)
    face.paste(color, mask=halo.filter(ImageFilter.GaussianBlur(.68 * scale)).point(lambda a: a * .84))
    face.paste("#fff7e4", mask=gleam.point(lambda a: a * .83))


def sign_text(ink: Image.Image, frame: int) -> None:
    from PIL import Image

    if frame not in SIGN_FRAMES:
        if frame in DISCO_FRAMES:
            ink.paste(sign_glow(ink, frame))
        return
    frames, text, y, box, color = SIGN_FRAMES[frame]
    phase = (frame - frames.start + .5) / len(frames)
    if text == "PLAY" and frame >= 368:
        color = "#63fff0"

    face = ink.crop(box)
    left, top, _, _ = box
    vertical = text == "BAR"
    groups = [LETTERS[letter] for letter in text] if vertical else [
        tuple("0".join(row) for row in zip(*(LETTERS[c] for c in text), strict=True))
    ]
    tubes = Image.new("L", face.size)
    unlit = Image.new("L", face.size)
    backing = Image.new("RGB", (1, 5))
    backing.putdata([(15 + row, 23 + 2 * row, 36 + 2 * row) for row in range(5)])
    backing = backing.resize((face.width, 5))
    for index, rows in enumerate(groups):
        x = (ink.width - len(rows[0])) // 2 - left
        baseline = y - top + index * 7
        panel = face.crop((0, baseline, face.width, baseline + 5))
        face.paste(Image.blend(backing, panel, .12), (0, baseline))
        glyphs = tubes if not vertical or index <= frame - frames.start else unlit
        for j, row_bits in enumerate(rows):
            for i, pixel in enumerate(row_bits):
                if pixel == "1":
                    glyphs.putpixel((x + i, baseline + j), 255)
    face.paste("#655477", mask=unlit)
    face.paste(color, mask=tubes)
    light_tubes(face, tubes, phase, color, 1, vertical=vertical)
    ink.paste(face, (left, top))


def sign_glow(tile: Image.Image, frame: int) -> Image.Image:
    if frame not in SIGN_FRAMES and frame not in DISCO_FRAMES:
        return tile
    from PIL import ImageChops

    if frame in DISCO_FRAMES:
        phase = .25 + (frame - DISCO_FRAMES.start) / len(DISCO_FRAMES)
        color = "#ff4594" if frame == DISCO_FRAMES.stop - 1 else "#63fff0"
        boxes = ((20, 24, 39, 38), (55, 24, 74, 38))
        vertical = False
    else:
        frames, text, _, box, color = SIGN_FRAMES[frame]
        phase = (frame - frames.start + .5) / len(frames)
        if text == "PLAY" and frame >= 368:
            color = "#63fff0"
        boxes = (box,)
        vertical = text == "BAR"

    scale = tile.width // FRAME_SIZES[frame][0]
    result = tile.convert("RGB")
    for index, (left, top, right, bottom) in enumerate(boxes):
        bounds = (left * scale, top * scale, right * scale, bottom * scale)
        face = result.crop(bounds)
        red, green, blue = face.split()
        # Hue separation picks out the original letter faces and keeps the enamel dark.
        if color in ("#63fff0", "#5bfff2", "#b3edff"):
            contrast = ImageChops.subtract(blue, red)
        elif color in ("#ffba43", "#ffda57"):
            contrast = ImageChops.subtract(red, blue)
        else:
            contrast = ImageChops.subtract(red, green)
        tubes = contrast.point(lambda a: max(0, min(255, (a - 36) * 4)))
        light_tubes(face, tubes, phase + index / 2, color, scale, vertical=vertical)
        result.paste(face, bounds)
    if tile.mode == "RGBA":
        result.putalpha(tile.getchannel("A"))
    return result
