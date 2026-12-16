"""Fit isometric district renders to native building footprints."""
from collections.abc import Iterator, Sequence
from pathlib import Path

from PIL import Image

from commercial_art import fit_cutout

CELL_SIZE = 1024
VISITOR_KIND = 36
DISTRICT_SHEETS = (
    ("Island lodgings", "island-lodgings", 3, (15, 16, 17, 18, 38, 39, 54, 55, 56)),
    ("Island enterprises", "island-enterprises", 3, (26, 27, 28, 32, 33, 62, 66, 67, 68, 69, 70)),
    ("Ferry terminals and ports", "island-ports", 4, tuple(range(92, 108))),
    ("Decorations and event sites", "island-events", 4, tuple(range(111, 125))),
    ("Beach-life scenes", "island-visitors", 5, (VISITOR_KIND,) * 10),
)
DISTRICT_KINDS = tuple(dict.fromkeys(kind for _, _, _, kinds in DISTRICT_SHEETS for kind in kinds))
TILE_WIDTH = 64
TILE_DEPTH = 16
GROUND_LIFT = 7
# These choices use the 104 × 96 construction preview in BAUMENU.
COMPACT_PREVIEW_KINDS = (15, 16, 26, 27, 28, 32, 33, *range(92, 100))


def district_models(art: Path, footprints: Sequence[tuple[int, int]],
                    *, scale: int = 1) -> Iterator[tuple[int, Image.Image]]:
    for _, name, columns, kinds in DISTRICT_SHEETS:
        rows = (len(kinds) + columns - 1) // columns
        with Image.open(art / f"{name}.webp") as master:
            assert master.mode == "RGBA" and master.size == (columns * CELL_SIZE, rows * CELL_SIZE), name
            for slot in range(columns * rows):
                row, column = divmod(slot, columns)
                left, top = column * CELL_SIZE, row * CELL_SIZE
                cell = master.crop((left, top, left + CELL_SIZE, top + CELL_SIZE))
                bounds = cell.getchannel("A").getbbox()
                if slot >= len(kinds):
                    assert bounds is None, (name, slot)
                    continue
                assert bounds and min(bounds[:2]) > 0 and max(bounds[2:]) < CELL_SIZE, (name, slot)
                kind = kinds[slot]
                alpha = cell.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
                bounds = alpha.getbbox()
                assert bounds is not None, (name, slot)
                if kind == VISITOR_KIND:
                    # Keep the camera origin on the sand tile and retain the existing frame extents.
                    pixels_per_map_pixel = CELL_SIZE // TILE_WIDTH
                    top = 9 * pixels_per_map_pixel
                    bottom = top + 2 * TILE_DEPTH * pixels_per_map_pixel
                    assert top < bounds[1] and bounds[3] < bottom, (name, slot, bounds)
                    cell = cell.crop((0, top, CELL_SIZE, bottom))
                    yield kind, cell.resize((TILE_WIDTH * scale, 2 * TILE_DEPTH * scale), Image.Resampling.LANCZOS)
                    continue
                cell = cell.crop(bounds)
                width = sum(footprints[kind]) * TILE_WIDTH // 2
                size = (width - 4, width - 8)
                if kind in COMPACT_PREVIEW_KINDS:
                    size = (min(size[0], 100), min(size[1], 88))
                sprite = fit_cutout(cell, size, scale)
                model = Image.new("RGBA", (width * scale, max(2 * TILE_DEPTH * scale, sprite.height + scale)))
                left = (model.width - sprite.width) // (2 * scale) * scale
                model.paste(sprite, (left, model.height - sprite.height - scale))
                yield kind, model


def district_pieces(model: Image.Image, columns: int, rows: int, *, scale: int = 1,
                    extents: Sequence[tuple[int, int]] = ()) -> Iterator[tuple[int, Image.Image]]:
    # Each 32-pixel map strip is drawn from back to front. A pixel at or below
    # the next tile's upper terrain edge belongs to that nearer tile.
    width, depth, ground_lift = TILE_WIDTH * scale, TILE_DEPTH * scale, GROUND_LIFT * scale
    anchors = [((column - row + rows - 1) * width // 2, (column + row) * depth)
               for row in range(rows) for column in range(columns)]
    model_top = (columns + rows) * depth - ground_lift - model.height
    pieces = [Image.new("RGBA", (width, model.height)) for _ in anchors]
    for x in range(model.width):
        candidates = sorted((y, left, index) for index, (left, y) in enumerate(anchors)
                            if left <= x < left + width)
        edges = [min(model.height, max(0, y + abs(2 * (x - left) + 1 - width) // 4 - model_top))
                 for y, left, _ in candidates[1:]]
        for (_, left, index), top, bottom in zip(candidates, [0, *edges], [*edges, model.height], strict=True):
            if top < bottom:
                pieces[index].paste(model.crop((x, top, x + 1, bottom)), (x - left, top))
    for index, ((_, ground_y), piece) in enumerate(zip(anchors, pieces, strict=True)):
        ground = ground_y - model_top
        if extents:
            lift, height = extents[index]
            top = ground - lift * scale
            yield lift, piece.crop((0, top, width, top + height * scale))
            continue
        alpha = piece.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
        bounds = alpha.getbbox()
        assert bounds is not None, (columns, rows, index)
        # BAUMENU uses the first tile's lift to center the entire building.
        top = min(bounds[1] if index else 0, ground)
        # The offscreen tile pass can blit past the last opaque row down to the ground.
        bottom = max(bounds[3], ground + 2 * depth - ground_lift)
        yield ground - top, piece.crop((0, top, width, bottom))
