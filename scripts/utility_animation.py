"""Frame sizes and gallery order for the rendered island animations."""

import math

SCALE = 8
SEQUENCES = (range(227, 239), range(239, 259), range(259, 267),
             range(267, 275), range(275, 283), range(283, 291))
SIZES = (
    ((39, 26),) * 7 + ((40, 28),) * 5,
    ((64, 36),) * 20,
    ((32, 12),) * 8,
    ((24, 20),) * 8,
    ((20, 24),) * 8,
    ((12, 14),) * 8,
)
FRAME_SIZES = {frame: size for sequence, dimensions in zip(SEQUENCES, SIZES, strict=True)
               for frame, size in zip(sequence, dimensions, strict=True)}
COLUMNS = 10
CELL = (64, 36)
GALLERY_SIZE = (CELL[0] * COLUMNS,
                CELL[1] * sum(math.ceil(len(sequence) / COLUMNS) for sequence in SEQUENCES))


def gallery_position(sequence: int, phase: int) -> tuple[int, int]:
    row = sum(math.ceil(len(group) / COLUMNS) for group in SEQUENCES[:sequence]) + phase // COLUMNS
    return phase % COLUMNS * CELL[0], row * CELL[1]


SPORT_SEQUENCES = (range(24, 35), range(35, 47), range(48, 60),
                   range(663, 673), range(673, 683), range(95, 107))
SPORT_SIZES = {frame: (62, 32) for group in SPORT_SEQUENCES for frame in group}
SPORT_GALLERY_SIZE = (12 * 62, len(SPORT_SEQUENCES) * 32)
