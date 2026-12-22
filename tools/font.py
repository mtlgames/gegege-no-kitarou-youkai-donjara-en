"""font.py: the English font (fonts/helvR12.bdf, see docs/fonts.md) as outlined 2bpp glyphs, for the build and the lint.

Pixel values are the BIOS font's own: 0 clear, 1 letter, 2 outline (the engine's invert flag turns 0 into the box
colour). A glyph cell is 16x16: column 0 is the left outline, the letter starts in column 1. The next letter starts
`advance` pixels on, over the previous outline; letters always win over outlines.

    python -X utf8 tools/font.py "Some text" out.png    preview at 4x
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BDF = ROOT / "fonts/helvR12.bdf"
BASELINE = 11  # pixel row the letters stand on (rows 0-15; descenders reach row 14, their outline row 15)
FIRST, LAST = 0x20, 0x7E


@lru_cache(None)
def glyphs() -> dict[str, tuple[int, list[tuple[int, int]]]]:
    """char -> (advance, letter pixels (x, y) in the cell)."""
    out, code, adv, bbx, bitmap = {}, 0, 0, (0, 0, 0, 0), None
    for line in BDF.read_text(encoding="latin-1").splitlines():
        key, _, rest = line.partition(" ")
        if key == "ENCODING":
            code = int(rest)
        elif key == "DWIDTH":
            adv = int(rest.split()[0])
        elif key == "BBX":
            bbx = tuple(map(int, rest.split()))
        elif key == "BITMAP":
            bitmap = []
        elif key == "ENDCHAR":
            if FIRST <= code <= LAST:
                w, h, xo, yo = bbx
                top = BASELINE - yo - h + 1
                px = [(1 + max(xo, 0) + x, top + y) for y, row in enumerate(bitmap) for x in range(w)
                      if int(row, 16) >> (len(row) * 4 - 1 - x) & 1]
                assert all(1 <= x <= 14 and 1 <= y <= 14 for x, y in px), f"U+{code:04X} leaves the cell"
                out[chr(code)] = (adv + (chr(code) == "r"), px)  # as designed, "rn" touches and reads as "m"
            bitmap = None
        elif bitmap is not None:
            bitmap.append(line)
    assert len(out) == LAST - FIRST + 1
    return out


def width(text: str) -> int:
    """Pixels from the first letter's outline to the last letter's advance (what the engine's pen moves)."""
    g = glyphs()
    return sum(g[c][0] for c in text)


def render(text: str, x0: int = 0, w: int | None = None) -> list[list[int]]:
    """16 rows of pixel values 0/1/2."""
    g, pen, ink = glyphs(), x0, set()
    for c in text:
        adv, px = g[c]
        ink |= {(pen + x, y) for x, y in px}
        pen += adv
    w = w if w is not None else pen + 2
    edge = {(x + dx, y + dy) for x, y in ink for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} - ink
    rows = [[0] * w for _ in range(16)]
    for pts, v in ((edge, 2), (ink, 1)):
        for x, y in pts:
            if 0 <= x < w and 0 <= y < 16:
                rows[y][x] = v
    assert all(0 <= x < w for x, _ in ink), f"{text!r} is wider than {w} px"
    return rows


def tile(rows: list[list[int]], x: int, y: int, invert: bool = False) -> bytes:
    """One 8x8 2bpp SNES tile."""
    out = bytearray()
    for r in rows[y:y + 8]:
        for plane in (0, 1):
            b = 0
            for v in r[x:x + 8]:
                b = b << 1 | (v ^ (3 if invert else 0)) >> plane & 1
            out.append(b)
    return bytes(out)


if __name__ == "__main__":
    from PIL import Image
    text, dest = sys.argv[1:3]
    lines = [render(t) for t in text.split("|")]
    im = Image.new("RGB", (max(len(r[0]) for r in lines), 16 * len(lines)), (100, 130, 200))
    pal = {1: (255, 255, 255), 2: (40, 40, 60)}
    for n, rows in enumerate(lines):
        for y, r in enumerate(rows):
            for x, v in enumerate(r):
                if v:
                    im.putpixel((x, n * 16 + y), pal[v])
    im.resize((im.width * 4, im.height * 4), 0).save(dest)
