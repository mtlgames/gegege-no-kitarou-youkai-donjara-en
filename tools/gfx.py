"""gfx.py: put the lettering of gfx/*.png (drawn by gfx_draw.py) into the game's tile blocks and tilemaps.

    changes(rom) -> {CPU address: new data}     LZSS blocks unpacked, RAW blocks as they are; english.py writes them

Two kinds of picture: SHEETS go to fixed tiles (sprites; the game's sprite lists name the tiles), SCREENS go to a place on
a tilemap: the tiles only the Japanese used are the pool the English takes, equal tiles are shared, and the map is rewritten.
Where each element was found: docs/re/graphics.md.
"""
from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image

import lzss
from extract import snes_to_off

ROOT = Path(__file__).resolve().parents[1]
KEEP = 255
RAW = {0xAC8000: 0x4000, 0xACE000: 0x800, 0xA9D1D8: 0x400, 0xA89B9E: 0xBC0}  # not compressed: address -> size
CLEAR = "clear"
SPARE = {0xA6AF55}  # blocks whose empty tiles no map of the game uses

# tile block -> [(picture, x, y, w, h of the part, tile column, tile row in the 16-tile-wide sheet)]
SHEETS = {
    0xA98000: [("logo_gegege", 0, 0, 112, 32, 0, 0), ("logo_kitaro", 0, 0, 96, 64, 4, 4)],
    0xA9D1D8: [("title_start", 0, 0, 64, 16, 0, 0)],
    0xA79CC9: [("banner", 0, 0, 123, 28, 5 / 8, 2 / 8), ("banner", 123, 0, 75, 28, 0, 4 + 2 / 8),
               ("finals", 0, 0, 48, 16, 0, 8), ("semifinals", 0, 0, 48, 16, 6, 8), ("block_a", 0, 0, 32, 16, 0, 10),
               ("block_tail", 0, 0, 32, 16, 4, 10), ("block_b", 0, 0, 32, 16, 8, 10), ("block_c", 0, 0, 32, 16, 12, 10),
               ("block_d", 0, 0, 32, 16, 0, 12), ("finals_wide", 0, 0, 64, 16, 8, 12)],
    0xA6D582: [("outcome_finalist", 0, 0, 96, 32, 0, 0), ("outcome_eliminated", 0, 0, 96, 32, 0, 4)],
    0xA7E6AB: [("finished", 0, 0, 40, 48, 0, 0), ("finished", 40, 0, 40, 48, 6, 0),
               ("finished", 80, 0, 40, 48, 0, 6), ("finished", 120, 0, 48, 48, 6, 6)],
    0xA0C370: [("reach", 0, 0, 16, 16, 14, 4), ("reach", 16, 0, 16, 16, 3, 4)],  # right half: free tiles, see ReachBadge
    0xA0D41D: [("bubbles", 0, 0, 128, 32, 0, 0)],
    0xA0D8E5: [("fly_donjara", 0, 0, 128, 32, 0, 0)],
    0xA0D06D: [("fly_draw", 0, 0, 96, 32, 0, 0)],
    0xA7AF98: [("you_win", 0, 0, 80, 40, 0, 5)],
    0xA7BD05: [("streamer", 0, 0, 64, 96, 0, 0)],
}
WIPE = {0xA98000: [(0, 0, 16, 12)], 0xA7E6AB: [(0, 0, 16, 12)]}  # tile column, row, columns, rows emptied first


def bands(words: str, base: list[int], first: tuple[int, int]) -> list[tuple]:
    """A menu background: the words stand in 4 bands of 8 rows, at map column first[0] in even and first[1] in odd ones."""
    return [(first[b % 2] + side, 8 * b + 2, 9, 4, base, None, [(words, 8 * (first[b % 2] + side), 64 * b + 16)])
            for b in range(4) for side in (0, 16)]


def title(name: str, row: int) -> tuple:
    im = picture(f"mode_{name}")
    return 0, row, 32, 3, CLEAR, None, [(f"mode_{name}", (256 - im.width) // 16 * 8, 8 * row)]


def card(n: int, name: str) -> tuple:
    im = picture(name)
    return 2, 7 * n, 11, 7, None, None, [(name, 21, 56 * n + 55 - im.height)]


def picture(name: str) -> Image.Image:
    return Image.open(ROOT / f"gfx/{name}.png")


def screens() -> dict:
    """tile block -> {map: [(column, row, columns, rows, base, palette, [(picture, x, y in map pixels)])]}

    base: what lies under the picture: None = what is there, CLEAR = nothing, or one tile number per row."""
    results = [(13, r, 6, 3, CLEAR, None, [("rank", 104, 8 * r)]) for r in (6, 11, 16, 21)]
    results += [(22, r, 5, 2, [0x010, 0x000], None, [("score", 176, 8 * r)]) for r in (5, 10, 15, 20)]
    return {
        0xAC8000: {0xACE000: [
            (7, 1, 17, 11, CLEAR, 1, [("logo_gegege", 64, 8), ("logo_kitaro", 96, 40)]),
            (3, 12, 23, 8, CLEAR, 2, [("title_yokai_donjara", 24, 96)]),
            (5, 23, 20, 2, CLEAR, 1, [("title_copyright", 40, 184)])]},
        0xA68000: {0xA69DA8: [card(n, f"card_{c}") for n, c in
                              enumerate(("free", "tournament", "pair", "pata", "triathlon"))]},
        0xA6AF55: {
            0xA6A109: bands("bg_game", [0x26, 0x36, 0x46, 0x56], (8, 0)),
            0xA6A895: bands("bg_players", [0x26, 0x36, 0x46, 0x56], (8, 0)),
            0xA0CAB8: bands("bg_character", [0x2E, 0x3E, 0x4E, 0x5E], (31, 7))},
        0xA6BD52: {
            0xA6D3E8: [title("free", 0), title("tournament", 4), title("pair", 8), title("pata", 12),
                       title("triathlon", 16), title("donjara", 24)],
            0xA6D1DF: results},
        0xA89B9E: {0xA8AC3E: [
            (4, 11, 9, 2, CLEAR, None, [("slot_donjara", 36, 88)]), (18, 11, 11, 2, CLEAR, None, [("slot_game", 144, 88)]),
            (10, 18, 4, 2, CLEAR, None, [("slot_coins", 80, 144)]), (25, 18, 4, 2, CLEAR, None, [("slot_coins", 200, 144)])]},
    }


def get_tile(d: bytes, n: int) -> list[list[int]]:
    t = d[n * 32:n * 32 + 32]
    return [[sum((t[y * 2 + (p & 1) + (p & 2) * 8] >> (7 - x) & 1) << p for p in range(4)) for x in range(8)]
            for y in range(8)]


def set_tile(d: bytearray, n: int, px: list[list[int]]) -> None:
    t = bytearray(32)
    for y, row in enumerate(px):
        for x, v in enumerate(row):
            for p in range(4):
                t[y * 2 + (p & 1) + (p & 2) * 8] |= (v >> p & 1) << (7 - x)
    d[n * 32:n * 32 + 32] = t


def put_sheet(d: bytearray, addr: int) -> None:
    for c, r, w, h in WIPE.get(addr, []):
        for n in (y * 16 + x for y in range(r, r + h) for x in range(c, c + w)):
            d[n * 32:n * 32 + 32] = bytes(32)
    for name, ax, ay, w, h, col, row in SHEETS[addr]:
        im = picture(name)
        x0, y0 = int(col * 8), int(row * 8)
        for ty in range(y0 // 8, (y0 + h + 7) // 8):
            for tx in range(x0 // 8, (x0 + w + 7) // 8):
                px = get_tile(d, ty * 16 + tx)
                for y in range(8):
                    for x in range(8):
                        a, b = tx * 8 + x - x0, ty * 8 + y - y0
                        if 0 <= a < w and 0 <= b < h and (v := im.getpixel((ax + a, ay + b))) != KEEP:
                            px[y][x] = v
                set_tile(d, ty * 16 + tx, px)


def put_screens(tiles: bytearray, maps: dict[int, bytearray], places: dict[int, list], name: str,
                spare: bool) -> None:
    def at(row: int, col: int) -> int:
        return (row * 32 + col % 32) * 2

    inside = {(m, at(r + y, c + x)) for m, ps in places.items() for c, r, w, h, *_ in ps for y in range(h) for x in range(w)}
    used = {(m, i): struct.unpack_from("<H", d, i)[0] & 0x3FF for m, d in maps.items() for i in range(0, len(d), 2)}
    others = {t for k, t in used.items() if k not in inside}
    others |= {t for ps in places.values() for p in ps if isinstance(p[4], list) for t in p[4]}
    old, blank = bytes(tiles), bytes(32)
    pool = sorted({t for k, t in used.items() if k in inside} - others - {0})
    if spare:
        pool += [n for n in range(1, len(old) // 32) if old[n * 32:n * 32 + 32] == blank and n not in used.values()]
    size = len(pool)
    known = {old[t * 32:t * 32 + 32]: t for t in sorted(others, reverse=True)}
    for m, ps in places.items():
        for col, row, w, h, base, pal, pics in ps:
            ims = [(picture(n), x, y) for n, x, y in pics]
            for im, x, y in ims:  # a part of a picture outside its place must be empty
                out = {im.getpixel((a, b)) for b in range(im.height) for a in range(im.width)
                       if not (col * 8 <= x + a < (col + w) * 8 and row * 8 <= y + b < (row + h) * 8)}
                assert out <= {0, KEEP}, f"{pics}: does not fit its place"
            for r in range(row, row + h):
                for c in range(col, col + w):
                    e = struct.unpack_from("<H", maps[m], at(r, c))[0]
                    if base is None:
                        px = get_tile(old, e & 0x3FF)
                        px = [q[::-1] for q in px] if e & 0x4000 else px
                        px = px[::-1] if e & 0x8000 else px
                    else:
                        px = [[0] * 8 for _ in range(8)] if base == CLEAR else get_tile(old, base[r - row])
                    for im, x, y in ims:
                        for b in range(8):
                            for a in range(8):
                                p, q = c * 8 + a - x, r * 8 + b - y
                                if 0 <= p < im.width and 0 <= q < im.height and im.getpixel((p, q)) not in (0, KEEP):
                                    px[b][a] = im.getpixel((p, q))
                    data = bytearray(32)
                    set_tile(data, 0, px)
                    data = bytes(data)
                    if data not in known:
                        if not pool:
                            raise ValueError(f"{name}: more than {size} tiles")
                        known[data] = pool.pop(0)
                        tiles[known[data] * 32:known[data] * 32 + 32] = data
                    keep = e & (0x2000 if pal is not None else 0x3C00)
                    struct.pack_into("<H", maps[m], at(r, c), keep | (pal or 0) << 10 | known[data])
    print(f"  pictures {name}: {size - len(pool)} of {size} tiles")
    assert blank in known or not any(p[4] == CLEAR for ps in places.values() for p in ps)


def changes(rom: bytes) -> dict[int, bytes]:
    def data(addr: int) -> bytearray:
        off = snes_to_off(addr)
        return bytearray(rom[off:off + RAW[addr]] if addr in RAW else lzss.decompress(rom, off)[0])

    out = {}
    for addr in SHEETS:
        out[addr] = data(addr)
        put_sheet(out[addr], addr)
    for addr, places in screens().items():
        out[addr], maps = data(addr), {m: data(m) for m in places}
        put_screens(out[addr], maps, places, f"{addr:06X}", addr in SPARE)
        out |= maps
    return {a: bytes(d) for a, d in out.items()}
