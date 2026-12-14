"""Native frame dimensions shared by the Cycles renderer and sprite packer."""

from __future__ import annotations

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
    "O": ("010", "101", "101", "101", "010"),
    "P": ("1110", "1001", "1110", "1000", "1000"),
    "R": ("1110", "1001", "1110", "1010", "1001"),
    "S": ("011", "100", "010", "001", "110"),
    "T": ("111", "010", "010", "010", "010"),
    "Y": ("101", "101", "010", "010", "010"),
}
SIGNS = (
    (range(364, 372), "PLAY", 4, "#ff4594"),
    (range(504, 514), "GRAND", 6, "#ff60a9"),
    (range(514, 522), "BAY", 3, "#b3edff"),
    (range(524, 533), "KING", 9, "#ffda57"),
    (range(543, 553), "HOTEL", 6, "#5bfff2"),
    (range(593, 603), "CASINO", 4, "#ff6cac"),
)


def sign_text(ink: Image.Image, frame: int) -> None:
    for frames, text, y, color in SIGNS:
        if frame not in frames:
            continue
        if text == "PLAY" and frame >= 368:
            color = "#63fff0"
        rows = ["0".join(row) for row in zip(*(LETTERS[c] for c in text), strict=True)]
        width = len(rows[0])
        x = (ink.width - width) // 2
        left = 9 if text == "PLAY" else 2 if text == "BAY" else 4
        padding = 1 if text in ("GRAND", "HOTEL", "CASINO") else 0
        ink.paste("#112039", (left, y - padding, ink.width - left, y + 5 + padding))
        for j, row in enumerate(rows):
            for i, pixel in enumerate(row):
                if pixel == "1":
                    ink.paste(color, (x + i, y + j, x + i + 1, y + j + 1))
        return
