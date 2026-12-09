"""Layout of the tile and business information panel."""


def masks(size: int, groups: list[tuple[int, ...]]) -> list[str]:
    return [" ".join(str(int(i in group)) for i in range(size)) for group in groups]


def info_box_table() -> list[str]:
    # The row and action numbers are the dispatch indices in INFOBOXU.PAS.
    lodging = (0, 3, 4, 5, 6, 8, 10)
    business = (0, 3, 4, 5, 7, 9, 10)
    rows = [lodging] * 2 + [business] * 9 + [
        (1, 3), (1, 12), (1, 3, 11), (13, 14, 15, 16),
    ]
    geometry = []
    for row in range(17):
        if row in (0, 1, 11):
            fields = (15, 0, 0, 8, 216, 0, 0, 0, 224)
        elif row == 13:
            fields = (15, 8, 216, 0, 0, 0, 0, 0, 224)
        else:
            fields = (15, 8, 105, 108, 186, 189, 216, 0, 224)
        geometry.append("".join(f"{value:5d}" for value in fields))

    group_layouts = [(224, 22, 0, 0, 0, 0, 0, 0)] * 8
    group_layouts[1] = group_layouts[2] = (224, 22, 1, 8, 64, 1, 96, 76)
    buttons = [
        (124, 88, 19), (76, 16, 16), (178, 16, 16), (68, 88, 19),
        (12, 88, 19), (12, 88, 19), (124, 88, 19), (12, 88, 19), (12, 88, 19),
    ]
    group_buttons = [(0, 4), (1, 2), (1, 2), (3,), (6, 8), (4,), (6, 7), (6,)]
    mode_groups = [(0, 1, 4)] * 2 + [(0, 2, 4)] * 9 + [(6,), (6,), (3, 6), (4,)]
    return [
        "Visible text rows", *masks(17, rows),
        "", "Text row geometry", *geometry,
        "", "Panel width", f"{288:5d}",
        "", "Panel height", f"{206:5d}",
        "", "Text alignment",
        *[" left  left " + (" left " if i in (0, 1, 11) else "right ") for i in range(17)],
        "", "Action layout", "width height header left width footer left width",
        *[" ".join(map(str, row)) for row in group_layouts],
        "", "Button geometry", "left width height",
        *[" ".join(map(str, row)) for row in buttons],
        "", "Buttons by group", *masks(9, group_buttons),
        "", "Groups by mode", *masks(8, mode_groups),
    ]
