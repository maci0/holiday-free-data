"""Draw the news window and its native animation and button strips."""
from PIL import Image, ImageDraw

PANEL = "#233945"
INSET = "#182c36"
EDGE = "#68818a"
PAPER = "#e3ecd9"
GOLD = "#ad9058"
BUTTONS = ("locate", "previous", "next", "close")


def button(icon: str, pressed: bool, size: int = 32) -> Image.Image:
    image = Image.new("RGB", (size, size), "#286768" if pressed else "#3d5863")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, size - 1, size - 1), outline=EDGE)
    draw.line((1, 1, size - 2, 1), fill=INSET if pressed else "#a3b8bb")
    draw.line((1, size - 2, size - 2, size - 2), fill=INSET)
    x = size // 2 + int(pressed)
    radius = 4 if size == 16 else 7
    if icon == "close":
        draw.line((x - radius, x - radius, x + radius, x + radius), fill=PAPER, width=2)
        draw.line((x + radius, x - radius, x - radius, x + radius), fill=PAPER, width=2)
    elif icon == "locate":
        draw.ellipse((x - radius, x - radius, x + radius, x + radius), outline=PAPER, width=2)
        draw.ellipse((x - 2, x - 2, x + 2, x + 2), fill=GOLD)
    else:
        direction = -1 if icon == "previous" else 1
        draw.polygon(((x + radius * direction, x),
                      (x - radius * direction, x - radius),
                      (x - radius * direction, x + radius)), fill=PAPER)
    return image


def animation(size: tuple[int, int]) -> Image.Image:
    image = Image.new("RGB", size, INSET)
    draw = ImageDraw.Draw(image)
    for frame in range(5):
        offset = frame * 40
        for bar in range(7):
            height = 3 if frame == 0 else 3 + (bar * 5 + frame * 7) % 10
            x = offset + 3 + bar * 5
            draw.rectangle((x, 14 - height, x + 2, 13), fill=EDGE if frame == 0 else GOLD)
        draw.line((offset + 6, 26, offset + 13, 26), fill=PAPER, width=5)
        draw.polygon(((offset + 13, 24), (offset + 20, 20), (offset + 20, 34),
                      (offset + 13, 30)), fill=PAPER)
        draw.arc((offset + 16, 19, offset + 32 + frame, 35), -60, 60, fill=GOLD, width=2)
    return image


def monitor(size: tuple[int, int], name: str) -> Image.Image:
    if name == "TVANIM":
        return animation(size)
    image = Image.new("RGB", size, PANEL)
    draw = ImageDraw.Draw(image)
    width, height = size
    if name == "TVKNOPF":
        for index, icon in enumerate(BUTTONS):
            image.paste(button(icon, True), (index * 36, 0))
        return image
    draw.rectangle((0, 0, width - 1, height - 1), outline=EDGE)
    if name == "TVLEIS":
        image.paste(button("close", False, 16), (0, 0))
        draw.line((17, 15, width - 2, 15), fill=GOLD)
    else:
        draw.rectangle((48, 66, 184, 202), fill=INSET, outline=EDGE)
        draw.rectangle((221, 71, 303, 155), fill=INSET, outline=EDGE)
        draw.line((24, 204, 327, 204), fill=GOLD)
        draw.line((24, 267, 327, 267), fill=EDGE)
        strip = animation((200, 36))
        image.paste(strip.crop((0, 16, 40, 36)), (243, 91))
        image.paste(strip.crop((0, 0, 40, 16)), (242, 117))
        for index, icon in enumerate(BUTTONS[1:], 1):
            image.paste(button(icon, False), (107 + 36 * index, 278))
    return image
