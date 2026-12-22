"""gfx_draw.py: draw the English lettering that replaces the game's tile-drawn Japanese -> gfx/*.png.

    python -X utf8 tools/gfx_draw.py            redraw everything, then look at gfx/_sheet.png

Each PNG is 8-bit indexed: pixel value 0-15 = that colour of the palette the game uses there (0 = see-through), 255 = keep
the game's own pixel. The PNGs are committed and tools/gfx.py imports them, so a build needs no font rendering (FreeType
versions differ). The colours in the PNG are only for looking at; the numbers count.
"""
from __future__ import annotations

import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import BdfFontFile, Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "fonts"
OUT = ROOT / "gfx"
KEEP = 255
VIEW = {0: (70, 70, 90), 1: (20, 20, 20), 2: (190, 20, 20), 3: (200, 140, 20), 4: (240, 190, 50), 5: (150, 100, 0),
        6: (225, 240, 225), 7: (250, 0, 0), 8: (120, 60, 160), 9: (230, 200, 90), 10: (150, 170, 160),
        11: (250, 220, 30), 12: (60, 90, 80), 13: (60, 120, 230), 14: (45, 45, 45), 15: (255, 255, 255)}


@lru_cache(None)
def load(name: str, size: int = 0):
    if name.startswith("helv"):
        with open(FONTS / f"{name}.bdf", "rb") as f, tempfile.TemporaryDirectory() as tmp:
            BdfFontFile.BdfFontFile(f).save(f"{tmp}/{name}")
            return ImageFont.load(f"{tmp}/{name}.pil")
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), size)


def ink(text: str, name: str, size: int = 0, spacing: int = 0) -> set[tuple[int, int]]:
    """Letter pixels, moved so that the leftmost is x = 0 and the top of the capitals is y = 0."""
    f = load(name, size)

    def mask(t: str) -> tuple[set, int]:
        im = Image.new("L", (600, 160))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((40, 40), t, fill=255, font=f)
        w = im.load()
        return {(x - 40, y - 40) for y in range(160) for x in range(600) if w[x, y] > 127}, round(f.getlength(t))

    if spacing or name.startswith("helv") and ("rn" in text or "rr" in text):  # these touch in Helvetica and read as "m"
        px, pen = set(), 0
        for n, c in enumerate(text):
            m, adv = mask(c)
            px |= {(x + pen, y) for x, y in m}
            pen += adv + spacing + (text[n:n + 2] in ("rn", "rr"))
    else:
        px = mask(text)[0]
    x0, y0 = min(x for x, _ in px), min(y for _, y in mask("H")[0])
    return {(x - x0, y - y0) for x, y in px}


def boxed(text: str, name: str, w: int, h: int) -> set[tuple[int, int]]:
    """Display lettering scaled to exactly w x h pixels, descenders included."""
    f = load(name, 200)
    box = f.getbbox(text)
    im = Image.new("L", (box[2] - box[0], box[3] - box[1]))
    ImageDraw.Draw(im).text((-box[0], -box[1]), text, fill=255, font=f)
    im = im.crop(im.getbbox()).resize((w, h), Image.Resampling.BOX)
    return {(x, y) for x in range(w) for y in range(h) if im.getpixel((x, y)) > 120}


def size(px: set) -> tuple[int, int]:
    return max(x for x, _ in px) + 1, max(y for _, y in px) + 1


def grow(px: set, square: bool = False) -> set:
    near = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(1, 1), (1, -1), (-1, 1), (-1, -1)] if square else [])
    return {(x + a, y + b) for x, y in px for a, b in near} - px


def slant(px: set, rise: float) -> set:
    """Raise the text to the right by `rise` pixels per pixel."""
    return {(x, y - round(x * rise)) for x, y in px}


def bands(*steps):
    """Colour by row: bands((4, 6), (9, 7), (99, 8)) = 6 above row 4, 7 above row 9, 8 below."""
    return lambda x, y: next(v for top, v in steps if y < top)


class Art:
    def __init__(self, w: int, h: int, fill: int = KEEP):
        self.im = Image.new("P", (w, h), fill)
        self.im.putpalette([c for n in range(256) for c in VIEW.get(n, (255, 0, 255))])

    def put(self, px, colour, dx: int = 0, dy: int = 0) -> "Art":
        w, h = self.im.size
        for x, y in px:
            if not (0 <= x + dx < w and 0 <= y + dy < h):
                raise ValueError(f"({x + dx}, {y + dy}) is outside {w}x{h}")
            self.im.putpixel((x + dx, y + dy), colour(x, y) if callable(colour) else colour)
        return self

    def text(self, px: set, fill, edge=None, x=None, y: int = 1, square: bool = False) -> "Art":
        """Letters with an outline; x None = centred."""
        w = size(px)[0]
        x = (self.im.width - w + 1) // 2 if x is None else x
        if edge is not None:
            self.put(grow(px, square), edge, x, y)
        return self.put(px, fill, x, y)

    def rect(self, x: int, y: int, w: int, h: int, colour: int) -> "Art":
        return self.put([(a, b) for a in range(x, x + w) for b in range(y, y + h)], colour)

    def save(self, name: str) -> None:
        self.im.save(OUT / f"{name}.png", optimize=False)


def logos() -> None:
    """The flying intro logo (sprites) and the title logo (background) use the same picture and colour numbers."""
    a = Art(112, 32, 0)
    ge = boxed("GeGeGe", "Knewave-Regular", 78, 25)
    a.text(ge, bands((16, 4), (99, 3)), 1, 1, 3, True)
    no = boxed("no", "Knewave-Regular", 27, 15)
    a.text(no, 1, 6, 83, 12, True)
    a.save("logo_gegege")

    k = boxed("Kitaro", "Knewave-Regular", 91, 48)
    a = Art(96, 64, 0)
    x, y = 2, 4
    a.put(grow(k | grow(k, True), True), 1, x, y)
    a.put(grow(k, True), 8, x, y)
    a.put(k, bands((32, 7), (99, 2)), x, y)
    a.put({p for p in k if 28 <= p[1] < 32 and sum(p) % 2}, 2, x, y)
    a.save("logo_kitaro")

    a = Art(184, 64, 0)
    yo = slant(boxed("Yokai", "Knewave-Regular", 62, 32), 0.12)
    dx, dy = 2, 24
    a.put(grow(yo, True), 15, dx, dy)
    a.put(yo, lambda px, py: 4 if py + px * 0.12 < 13 else 3 if py + px * 0.12 < 22 else 2, dx, dy)
    d = slant(boxed("Donjara", "LilitaOne-Regular", 106, 38), 0.12)
    dx, dy = 72, 19
    side = {(x - n, y + n) for x, y in d for n in range(1, 5)} - d
    a.put(grow(d | side, True), 1, dx, dy)
    a.put(side, 12, dx, dy)
    a.put(d, lambda px, py: 11 if (px * 7 + py * 13) % 23 == 0 else 10 if (px * 5 + py * 3) % 17 == 0
          else 6 if py + px * 0.12 < 14 else 7, dx, dy)
    a.save("title_yokai_donjara")

    a = Art(160, 16, 0)
    a.text(ink("Mizuki Pro, Toei Animation", "helvR12"), 15, 14, 1, 2)
    a.save("title_copyright")

    a = Art(64, 16, 0)
    a.text(ink("Start", "helvB18"), 15, 7, None, 1)
    a.save("title_start")


CARDS = {  # card -> (lines, caption bar colour, its light top line, letters). Bar over the card's lower part.
    "card_free": (["Free Play"], 8, 15, 15),
    "card_tournament": (["Tournament"], 13, 15, 15),
    "card_pair": (["Pair Match"], 9, 15, 15),
    "card_pata": (["Pata-Pata", "Territory"], 9, 15, 15),
    "card_triathlon": (["Triathlon", "Mode"], 8, 15, 15),
}


def cards() -> None:
    for name, (lines, bar, top, letters) in CARDS.items():
        h = 7 + 13 * len(lines)
        a = Art(78, h + 1)  # the row below the bar is border: Pata-Pata's Japanese reached into it
        a.rect(0, 0, 78, h, bar).rect(0, 0, 78, 1, top).rect(0, h, 78, 1, 14)
        a.put([(x, y) for x, y in ((0, h - 2), (0, h - 1), (1, h - 1), (77, h - 2), (77, h - 1), (76, h - 1))], KEEP)
        for n, t in enumerate(lines):
            a.text(ink(t, "helvB12"), letters, 14, None, 4 + 13 * n, True)
        a.save(name)


TITLES = {"free": "Donjara Free Play", "tournament": "Donjara Tournament", "pair": "Pair Match Game",
          "pata": "Pata-Pata Territory", "triathlon": "Triathlon Mode", "donjara": "Donjara"}


def results() -> None:
    for name, t in TITLES.items():
        px = ink(t, "helvB18")
        w = size(px)[0]
        a = Art((w + 2 + 15) // 16 * 16, 24, 0)
        a.text(px, bands((5, 6), (99, 7)), 8, None, 1, True)
        a.save(f"mode_{name}")
    # "No. 1" and not "1st": players with equal scores share a number, and the game draws the number itself
    Art(32, 24, 0).text(ink("No.", "helvB14"), 12, 14, 2, 10, True).save("rank")
    Art(40, 16).text(ink("Score", "helvB12"), 9, 11, 2, 4, True).save("score")


def backgrounds() -> None:
    for name, words in {"game": ("Game", "Select"), "players": ("How Many", "Players?"),
                        "character": ("Character", "Select")}.items():
        a = Art(72, 32)
        for n, t in enumerate(words):
            px = ink(t, "helvB14")
            x, y = (72 - size(px)[0]) // 2, 1 + 16 * n
            shadow = {(x + 1, y + 1) for x, y in px} - px
            a.put(shadow, 9 if name == "character" else 1, x, y).put(px, 7, x, y)
        a.save(f"bg_{name}")


def slot_b() -> None:
    Art(64, 16, 0).text(ink("Donjara", "helvB14"), 15, 12, None, 1, True).save("slot_donjara")
    Art(88, 16, 0).text(ink("Slot B Game", "helvB14"), 15, 10, None, 1, True).save("slot_game")
    Art(32, 16, 0).text(ink("coins", "helvB10"), 15, 8, 4, 4, True).save("slot_coins")


def tournament() -> None:
    a = Art(198, 28, 15)  # the white of the banner, inside its frame
    d, t = ink("Donjara", "LilitaOne-Regular", 21), ink("Tournament", "LilitaOne-Regular", 21)
    y = 4
    x = (198 - size(d)[0] - 8 - size(t)[0]) // 2
    for px, fill in ((d, bands((6, 6), (12, 5), (99, 6))), (t, bands((4, 4), (7, 3), (10, 2), (99, 1)))):
        edge = grow(px, True)
        a.put({(p + 1, q + 1) for p, q in px | edge} - px - edge, 11, x, y)
        a.put(edge, 12, x, y).put(px, fill, x, y)
        x += size(d)[0] + 8
    a.save("banner")
    for name, w, t, fill, edge, oval in (("finals", 48, "Finals", 9, 12, True), ("finals_wide", 64, "Finals", 9, 12, True),
                                         ("semifinals", 48, "Semifinals", 7, 12, False)):
        a = Art(w, 16, 0)
        if oval:
            m = Image.new("L", (w, 16))
            ImageDraw.Draw(m).ellipse((1 if w == 48 else 8, 1, w - 2 if w == 48 else w - 9, 14), fill=255)
            px = {(x, y) for x in range(w) for y in range(16) if m.getpixel((x, y))}
            a.put(px, 10).put({(x, y) for x, y in px if all((x + i, y + j) in px for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))}, 8)
        a.text(ink(t, "helvB12" if oval else "helvB08"), fill, edge, None, 4, oval)
        a.save(name)
    # "A Block": sprites 1-2 hold the letter and "Bl", sprites 3-4 "ock", which all four labels share
    whole = {c: ink(f"{c} Block", "helvB14") for c in "ABCD"}
    tail = ink("ock", "helvB14")
    for c, px in whole.items():
        bl = ink(f"{c} Bl", "helvB14")
        w = size(bl)[0]
        a = Art(32, 16, 0)
        x = 32 - w - 1
        letter = {p for p in bl if p[0] < size(ink(c, "helvB14"))[0]}
        a.put(grow(letter, True), 6, x, 3).put(grow(bl - letter, True), 2, x, 3)
        a.put(letter, 4, x, 3).put(bl - letter, 1, x, 3)
        a.save(f"block_{c.lower()}")
    a = Art(32, 16, 0)
    a.text(tail, 1, 2, 1, 3, True).save("block_tail")
    for name, t, fill, edge in (
            ("outcome_finalist", "Finalist!", bands((3, 5), (6, 4), (9, 3), (13, 2), (99, 1)), 6),
            ("outcome_eliminated", "Eliminated", bands((3, 8), (6, 12), (9, 11), (13, 10), (99, 9)), 13)):
        a = Art(96, 32, 0)
        px = ink(t, "LilitaOne-Regular", 20)
        a.text(px, fill, edge, None, 8, True).save(name)


def in_play() -> None:
    a = Art(32, 16, 0)
    px = {(x, y) for x in range(2, 30) for y in range(0, 11)} - {(2, 0), (29, 0), (2, 10), (29, 10)}
    a.put(px, 11)
    rows = {"R": "###. #..# #..# ###. #.#. #..# #..#", "E": "#### #... #... ###. #... #... ####",
            "A": ".##. #..# #..# #### #..# #..# #..#", "C": ".### #... #... #... #... #... .###",
            "H": "#..# #..# #..# #### #..# #..# #..#"}
    for n, c in enumerate("REACH"):
        a.put({(x, y) for y, r in enumerate(rows[c].split()) for x, v in enumerate(r) if v == "#"}, 14, 4 + 5 * n, 2)
    a.save("reach")
    # Four sprites groups of 48x48, 40 px apart, that appear one after the other: two letters in each, own colours
    px = ink("Finished!", "Knewave-Regular", 36)
    a = Art(168, 48, 0)
    w, h = size(px)
    x0 = (168 - w) // 2
    a.put(grow(px | grow(px, True)), 13, x0, 6).put(grow(px, True), 13, x0, 6)
    part = lambda x: min((x + x0) // 40, 3)
    a.put(px, lambda x, y: part(x) * 3 + (2 if y < 11 or y < 15 and (x + y) % 2 else 3 if y < 24 or y < 28 and (x + y) % 2
                                          else 1), x0, 6)
    a.save("finished")


def donjara_calls() -> None:
    """The speech bubbles at the portraits and the big letters that fly in when a hand is won or nobody wins."""
    a = Art(128, 32, 0)
    for left, t, w, fill in ((0, "Reach!", 42, 13), (64, "Donjara!", 48, 11)):
        m = Image.new("L", (64, 32))
        d = ImageDraw.Draw(m)
        d.ellipse((5, 1, 61, 28), fill=255)
        d.polygon([(1, 25), (8, 14), (16, 24)], fill=255)
        px = {(x, y) for x in range(64) for y in range(32) if m.getpixel((x, y))}
        inner = px - {(x + i, y + j) for x, y in grow(px) for i, j in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))}
        a.put(px, 14, left).put(inner, 15, left)
        letters = boxed(t, "LilitaOne-Regular", w, 15)
        a.text(letters, fill, 14, left + 33 - w // 2, 7, True)
    a.save("bubbles")

    # One 32x32 group of sprites per part; the groups fly in one after the other and stand side by side in an arc
    a = Art(128, 32, 0)
    for n, (t, w, h) in enumerate((("Do", 28, 24), ("n", 20, 19), ("ja", 27, 27), ("ra", 28, 19))):
        px = boxed(t, "LilitaOne-Regular", w, h)
        y = 29 - h
        a.put(grow(px, True), 1, 32 * n + 16 - w // 2, y)
        a.put(px, lambda x, y, h=h: 10 + min(5, (y * 12 // h + (x + y) % 2) // 2), 32 * n + 16 - w // 2, y)
    a.save("fly_donjara")

    a = Art(96, 32, 0)
    for n, (t, w, h) in enumerate((("Dr", 28, 24), ("a", 25, 19), ("w!", 28, 24))):
        px = boxed(t, "LilitaOne-Regular", w, h)
        x0, y0 = 32 * n + 16 - w // 2, 29 - h
        # each group has its own colours: dark at the top, bright at the bottom, light edge (1 4 7 11 / 2 5 8 12 / 3 6 9 13)
        a.put(grow(px, True), 7 + n, x0, y0)
        a.put(px, lambda x, y, h=h, n=n: (11 if y * 3 < h - (x + y) % 2 * 3 else 4 if y * 3 < 2 * h - (x + y) % 2 * 3 else 1) + n,
              x0, y0)
    a.save("fly_draw")


def celebration() -> None:
    """The podium when the player wins: two 40x40 pictures left and right of the winner, and the streamer in the ball."""
    a = Art(80, 40, 0)
    shades = (12, 11, 10, 9, 7, 6, 5, 4, 3, 2, 1)
    for left, t in ((0, "YOU"), (40, "WIN!")):
        px = boxed(t, "LilitaOne-Regular", 36, 32)
        a.put(grow(px, True), 13, left + 2, 4)
        a.put(px, lambda x, y: shades[min(10, (y * 22 // 32 + (x + y) % 2) // 2)], left + 2, 4)
    a.save("you_win")

    # The streamer unrolls in 4 pictures; the last one, at (40, 32), shows all of the text, the others its first rows.
    # The text runs down the paper (48 px), so letters lie on their side: rows of the letter become columns.
    a = Art(64, 96)
    text = {(right - y, top + x) for t, right, top in (("Well done!", 57, 39), ("Kitaro", 49, 57)) for x, y in ink(t, "helvB08")}
    paper = {36: (48, 59), 37: (47, 59), 38: (46, 59), 39: (45, 59), 84: (45, 58), 85: (45, 58),
             86: (45, 58), 87: (46, 57), 88: (47, 56)}
    area = {(x, y) for y in range(36, 89) for x in range(44, 60)
            if paper.get(y, (44, 59))[0] <= x <= paper.get(y, (44, 59))[1]}
    assert text <= area, sorted(text - area)
    for dx, dy, last in ((-32, -16, 40), (0, -33, 52), (-32, 0, 67), (0, 0, 88)):
        a.put({p for p in area if p[1] <= last}, 13, dx, dy).put({p for p in text if p[1] <= last}, 12, dx, dy)
    a.save("streamer")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for draw in (logos, cards, results, backgrounds, slot_b, tournament, in_play, donjara_calls, celebration):
        draw()
    names = sorted(p for p in OUT.glob("*.png") if p.name != "_sheet.png")
    sheet = Image.new("RGB", (1160, 1400), (110, 110, 140))
    x = y = tall = 0
    for p in names:
        im = Image.open(p).convert("RGB")
        im = im.resize((im.width * 3, im.height * 3), 0)
        if x + im.width > sheet.width:
            x, y, tall = 0, y + tall + 6, 0
        sheet.paste(im, (x, y))
        x, tall = x + im.width + 8, max(tall, im.height)
    sheet.crop((0, 0, sheet.width, y + tall)).save(ROOT / "work/gfx_sheet.png")
    print(f"{len(names)} pictures in gfx/, sheet: work/gfx_sheet.png")


if __name__ == "__main__":
    main()
