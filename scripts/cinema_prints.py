"""Draw the printed and struck artwork for the film props: coins, banknotes, a comic spread and labels.

The currency, the comic and the emblems are invented for this pack. Run from the repository root:

    python3 scripts/cinema_prints.py
"""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[1] / "art/film-assets/resort/prints"
FONTS = ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF", "/usr/share/fonts/dejavu")
Point = tuple[float, float]


def font(size: float, face: str = "DejaVuSerif-Bold") -> ImageFont.FreeTypeFont:
    for folder in FONTS:
        path = Path(folder)/f"{face}.ttf"
        if path.exists():
            return ImageFont.truetype(str(path), round(size))
    raise FileNotFoundError(face)


def leaf(draw: ImageDraw.ImageDraw, root: Point, angle: float, reach: float, width: float, fill, *, teeth: int = 13) -> None:
    """Drooping palm frond drawn as paired leaflets along a curved rib."""
    x, y = root
    step = reach/teeth
    for i in range(teeth):
        bend = angle+.95*(i/teeth)**1.4*(1 if cos(angle) > 0 else -1)
        x, y = x+step*cos(bend), y+step*sin(bend)
        size = width*sin(pi*(i+1.4)/(teeth+1.6))
        for side in (-1, 1):
            a = bend+side*1.02
            tip = (x+size*cos(a), y+size*sin(a)+size*.28)
            draw.polygon([(x, y), (x+step*.6*cos(bend), y+step*.6*sin(bend)), tip], fill=fill)


def palm(draw: ImageDraw.ImageDraw, foot: Point, height: float, fill) -> None:
    top = foot
    for i in range(24):
        t = i/23
        top = (foot[0]+height*.16*t*t, foot[1]-height*t)
        r = height*(.045-.022*t)
        draw.ellipse((top[0]-r, top[1]-r*.7, top[0]+r, top[1]+r*.7), fill=fill)
    for angle in (-2.95, -2.45, -1.95, -1.35, -.85, -.30, .22, 2.92):
        leaf(draw, top, angle, height*.52, height*.17, fill)


def ring_text(image: Image.Image, text: str, centre: Point, radius: float, size: float, middle: float, *, inside: bool = False) -> None:
    """Paste letters around a circle, centred on the angle `middle` (clockwise from +X)."""
    face = font(size)
    widths = [face.getlength(c)+size*.16 for c in text]
    sign = -1 if inside else 1
    at = middle-sign*sum(widths)/2/radius
    for char, width in zip(text, widths, strict=True):
        a = at+sign*width/2/radius
        at += sign*width/radius
        cell = Image.new("L", (round(size*2),)*2)
        ImageDraw.Draw(cell).text((size, size), char, 255, font=face, anchor="mm")
        cell = cell.rotate(-(a*180/pi+(90 if not inside else -90)), resample=Image.Resampling.BICUBIC)
        spot = (round(centre[0]+radius*cos(a)-size), round(centre[1]+radius*sin(a)-size))
        image.paste(255, spot, cell)


def struck(mask: Image.Image, soft: float) -> Image.Image:
    """Round a flat mask into relief with steep edges and domed centres."""
    edge = mask.filter(ImageFilter.GaussianBlur(soft))
    dome = mask.filter(ImageFilter.GaussianBlur(soft*5))
    return ImageChops.multiply(Image.blend(edge, dome, .45), edge.point(lambda v: min(255, round(v*1.25))))


def coin(size: int = 1024) -> None:
    """Relief height of both faces of the ten palms piece, white is high."""
    big = size*2
    c = (big/2, big/2)
    for side in ("palm", "value"):
        mask = Image.new("L", (big, big))
        draw = ImageDraw.Draw(mask)
        if side == "palm":
            palm(draw, (big*.46, big*.735), big*.36, 255)
            draw.chord((big*.27, big*.69, big*.73, big*.90), 182, 358, fill=255)
            for k in range(3):
                points = [(big*(.24+.52*t/60), big*(.80+.032*k)+big*.009*sin(t/60*tau*(4+k)+k)) for t in range(61)]
                draw.line(points, fill=0, width=round(big*.007))
            ring_text(mask, "HOLIDAY ISLAND", c, big*.395, big*.072, -pi/2)
        else:
            draw.text((c[0], big*.45), "10", 255, font=font(big*.36), anchor="mm")
            draw.text((c[0], big*.675), "PALMS", 255, font=font(big*.092), anchor="mm")
            for s in (-1, 1):
                for i in range(9):
                    a = pi/2+s*(.42+i*.20)
                    x, y = c[0]+big*.375*cos(a), c[1]+big*.375*sin(a)
                    for lean in (-.55, .55):
                        b = a+s*(pi/2+lean)
                        tip = (x+big*.058*cos(b), y+big*.058*sin(b))
                        draw.polygon([(x-big*.012*sin(b), y+big*.012*cos(b)), tip, (x+big*.012*sin(b), y-big*.012*cos(b))], fill=255)
        for i in range(84):
            a = i*tau/84
            x, y, r = c[0]+big*.462*cos(a), c[1]+big*.462*sin(a), big*.0078
            draw.ellipse((x-r, y-r, x+r, y+r), fill=255)
        relief = struck(mask, big*.0028)
        rim = Image.new("L", (big, big), 255)
        ImageDraw.Draw(rim).ellipse((big*.022, big*.022, big*.978, big*.978), fill=0)
        relief = ImageChops.lighter(relief, rim.filter(ImageFilter.GaussianBlur(big*.002)))
        relief.resize((size, size), Image.Resampling.LANCZOS).save(OUT/f"coin_{side}.webp", quality=90, method=6)


def guilloche(draw: ImageDraw.ImageDraw, box: tuple[float, float, float, float], ink, lobes: int, lines: int) -> None:
    x0, y0, x1, y1 = box
    for k in range(lines):
        phase = tau*k/lines
        points = []
        for i in range(700):
            a = tau*i/699
            r = .62+.27*sin(lobes*a+phase)+.10*sin((lobes*2+1)*a-phase)
            points.append(((x0+x1)/2+(x1-x0)/2*r*cos(a), (y0+y1)/2+(y1-y0)/2*r*sin(a)))
        draw.line(points, fill=ink, width=2)


def banknote(width: int = 1536) -> None:
    """Fifty palms, front and back, on a 150 x 70 mm sheet."""
    w, h = width, round(width*70/150)
    for side, ink, wash in (("front", (24, 74, 66), (206, 220, 200)), ("back", (122, 62, 30), (226, 214, 190))):
        note = Image.new("RGB", (w, h), (232, 226, 207))
        draw = ImageDraw.Draw(note)
        for i in range(-h, w, 7):
            draw.line([(i+30*sin(j/40+i/90), j) for j in range(0, h+20, 12)], fill=wash, width=2)
        light = tuple((a+2*b)//3 for a, b in zip(ink, wash, strict=True))
        guilloche(draw, (w*.30, h*.08, w*.72, h*.92), light, 9, 14)
        guilloche(draw, (w*.02, h*.05, w*.22, h*.52), light, 6, 10)
        draw.rectangle((w*.022, h*.05, w*.978, h*.95), outline=ink, width=5)
        draw.rectangle((w*.030, h*.066, w*.970, h*.934), outline=ink, width=2)
        big = font(h*.34)
        for at in ((w*.125, h*.28), (w*.878, h*.72)):
            draw.text((at[0]+3, at[1]+3), "50", light, font=big, anchor="mm")
            draw.text(at, "50", ink, font=big, anchor="mm")
        draw.text((w*.53, h*.125), "BANK OF HOLIDAY ISLAND", ink, font=font(h*.076), anchor="mm")
        if side == "front":
            palm(draw, (w*.41, h*.74), h*.37, ink)
            palm(draw, (w*.51, h*.78), h*.30, ink)
            for k in range(6):
                y = h*(.76+.022*k)
                draw.line([(w*(.32+.38*t/80), y+h*.008*sin(t*.5+k)) for t in range(81)], fill=ink, width=3)
            draw.ellipse((w*.60, h*.28, w*.685, h*.28+w*.085), outline=ink, width=4)
            for i in range(16):
                a = i*tau/16
                cx, cy = w*.6425, h*.28+w*.0425
                draw.line((cx+w*.050*cos(a), cy+w*.050*sin(a), cx+w*.062*cos(a), cy+w*.062*sin(a)), fill=ink, width=4)
        else:
            for i in range(5):
                for j in range(7):
                    x, y = w*(.34+j*.052), h*(.30+i*.095)
                    draw.rectangle((x, y, x+w*.038, y+h*.06), outline=ink, width=4)
                    draw.line((x, y+h*.06, x+w*.038, y+h*.06), fill=ink, width=9)
            draw.line((w*.32, h*.785, w*.72, h*.785), fill=ink, width=8)
        draw.text((w*.53, h*.875), "FIFTY PALMS", ink, font=font(h*.085), anchor="mm")
        for at in ((w*.86, h*.34), (w*.15, h*.86)):
            draw.text(at, "HI 4028157", (150, 32, 26), font=font(h*.050, "DejaVuSansMono-Bold"), anchor="mm")
        note.save(OUT/f"note_{side}.webp", quality=86, method=6)


def comic(size: int = 1024) -> None:
    """An open spread of simple beach-adventure panels; the balloons stay wordless."""
    rng = Random(12)
    spread = Image.new("RGB", (size*3//2, size), (236, 229, 212))
    draw = ImageDraw.Draw(spread)
    skies = ((86, 166, 196), (236, 178, 72), (222, 104, 74), (120, 178, 150))
    for page in range(2):
        left = page*size*3//4
        y = size*.04
        for row in range(3):
            tall = size*(.29 if row != 1 else .30)
            cut = rng.uniform(.35, .65)
            for a, b in ((0, cut), (cut, 1)):
                x0, x1 = left+size*(.04+.67*a)+5, left+size*(.04+.67*b)-5
                box = (x0, y, x1, y+tall)
                draw.rectangle(box, fill=rng.choice(skies))
                draw.rectangle((x0, y+tall*rng.uniform(.6, .75), x1, y+tall), fill=(226, 196, 132))
                who = (x0+(x1-x0)*rng.uniform(.3, .7), y+tall*.62)
                r = tall*rng.uniform(.10, .17)
                draw.rectangle((who[0]-r, who[1], who[0]+r, y+tall), fill=rng.choice(((178, 40, 34), (30, 74, 120), (240, 236, 220))), outline=(20, 18, 16), width=3)
                draw.ellipse((who[0]-r, who[1]-2*r, who[0]+r, who[1]), fill=(214, 156, 112), outline=(20, 18, 16), width=3)
                draw.chord((who[0]-r, who[1]-2.1*r, who[0]+r, who[1]-.4*r), 180, 360, fill=(52, 34, 22))
                bx, by = x0+(x1-x0)*.08, y+tall*.06
                draw.ellipse((bx, by, bx+(x1-x0)*.5, by+tall*.26), fill=(248, 246, 238), outline=(20, 18, 16), width=3)
                for k in range(2):
                    draw.line((bx+(x1-x0)*.12, by+tall*(.10+.06*k), bx+(x1-x0)*.38, by+tall*(.10+.06*k)), fill=(40, 38, 36), width=3)
                draw.rectangle(box, outline=(20, 18, 16), width=4)
            y += tall+size*.02
    spread.filter(ImageFilter.GaussianBlur(.6)).save(OUT/"comic.webp", quality=80, method=6)


def label(size: int = 512) -> None:
    """Round luggage sticker with a sailing boat. The corners are transparent."""
    big = size*2
    art = Image.new("RGBA", (big, big))
    draw = ImageDraw.Draw(art)
    draw.ellipse((4, 4, big-4, big-4), fill=(226, 211, 170, 255))
    draw.ellipse((big*.05, big*.05, big*.95, big*.95), fill=(18, 92, 104, 255))
    draw.ellipse((big*.20, big*.20, big*.80, big*.80), fill=(232, 160, 74, 255))
    draw.pieslice((big*.20, big*.20, big*.80, big*.80), 14, 166, fill=(22, 62, 98, 255))
    cream = (238, 228, 200, 255)
    draw.polygon([(big*.49, big*.27), (big*.49, big*.56), (big*.32, big*.56)], fill=cream)
    draw.polygon([(big*.51, big*.31), (big*.51, big*.56), (big*.66, big*.56)], fill=(196, 52, 40, 255))
    draw.polygon([(big*.31, big*.585), (big*.69, big*.585), (big*.62, big*.655), (big*.38, big*.655)], fill=(120, 60, 30, 255))
    mask = Image.new("L", (big, big))
    ring_text(mask, "HOLIDAY ISLAND", (big/2, big/2), big*.375, big*.092, -pi/2)
    ring_text(mask, "BY THE SEA", (big/2, big/2), big*.375, big*.075, pi/2, inside=True)
    art.paste(cream, (0, 0), mask)
    art.resize((size, size), Image.Resampling.LANCZOS).save(OUT/"label.webp", quality=88, method=6)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    coin()
    banknote()
    comic()
    label()


if __name__ == "__main__":
    main()
