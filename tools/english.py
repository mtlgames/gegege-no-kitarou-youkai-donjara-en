"""english.py: turn the original image plus English text into the English image. Used by build.py.

    apply(rom, texts) -> 1 MiB image        texts: {entry id: English}; an id without English keeps its Japanese in the
                                            dynamic blocks and is blank on the pre-drawn screens

Layout of the new banks, hooks and tables: docs/re/english-engine.md.
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

import font
import gfx
import lzss
from extract import snes_to_off
from tbl import Table

ROOT = Path(__file__).resolve().parents[1]
ASM = ROOT / "asm/text.asm"
ASAR = ROOT / "tools/asar/asar.exe"
SCRIPT = ROOT / "script"
SIZE = 0x100000

GLYPH_TABLE = 0xB09000  # 95 x (address, bank, advance)
REMAP_TABLE = 0xB09800  # (old address, old bank, new address, new bank), 0 ends
TEXT = 0xB0A000
FONT_BANKS = (0xB1, 0xB2, 0xB3)
CELL_BANK = 0xB4
DATA = 0xB58000  # charset lists, yaku names, recompressed maps
GLYPH_SIZE = 96

BLOCKS = {  # block -> bank of its {jmp} code, [(patch address, entry id)], [bank byte addresses]
    "select": (0xA2, [(0xA2D64B, "select_00")], [0xA2D650, 0xA2D65C]),
    "slotb": (0xA2, [(0xA2C326, "slotb_00")], [0xA2C32B, 0xA2C337]),
    "tourn": (0xA2, [(0xA2CC44, "tourn_win_basic"), (0xA2CC52, "tourn_win_special")], [0xA2CC49, 0xA2CC57]),
    "credits": (0xAB, [(0xAB8310, "credits_00")], [0xAB8315]),
}  # not dice_prompt ($A1:F4A5): nothing calls its code at $A1:F430, so no box ever shows it

# Charset cells the game's code or the frames use by number: "keep" = the BIOS glyph, else our own text in a cell.
FRAME6, FRAME7 = dict.fromkeys(range(6), "keep"), dict.fromkeys(range(7), "keep")


def digits(first: int) -> dict:
    return {first + d: str(d) for d in range(10)}


CHARSETS = {  # name -> (blank cell, clear cell, {cell: use})
    "donjara_a1": (31, 0, {**FRAME6, 27: " ", 31: "keep", **digits(32)}),
    "charsel": (10, 0, {**FRAME6, 6: "1", 7: "2", 8: "3", 9: "4", 10: " "}),
    "tourn_intro": (1, 0, FRAME7),
    "continue": (1, 0, FRAME7),
    "playercnt": (1, 0, FRAME7),
    "tri_header": (1, 0, {**FRAME7, 13: "1", 14: "2", 15: "3"}),
    "options": (1, 7, {**FRAME7, 7: "keep", **digits(8)}),
    "pairmatch": (1, 0, {**FRAME7, **digits(8), 27: "+", 28: "-"}),
    "patapata": (1, 0, {**FRAME7, **digits(8)}),
}
CLEAR_TEXT = {"options"}  # charsets whose code-drawn numbers sit on no box (not inverted)
CODE_LINE = ("bg3_charsel_code_00", 22, 13)  # $A1:9031 draws cells 22-34 in a row
MAX_CELLS = 64  # $5000-$57FF; Donjara keeps the hand names at $5800
YAKU_CELLS = 63
PACKS = (0xA0AC00, 0xA0AFB6)  # the game's list of LZSS blocks (24-bit pointers) for its second, streaming unpacker


def entries(block: str) -> list[dict]:
    return json.loads((SCRIPT / f"{block}.json").read_text(encoding="utf-8"))["entries"]


def layout() -> list[dict]:
    keys = ("id", "map", "charset", "row", "col", "cols", "align", "fixed", "note")
    rows = []
    for line in (SCRIPT / "bg3_layout.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            vals = line.split("\t")
            assert len(vals) == len(keys), line
            r = dict(zip(keys, vals))
            rows.append({**r, **{k: int(r[k]) for k in ("row", "col", "cols")}})
    return rows


class Image:
    def __init__(self, rom: bytes):
        self.b = bytearray(rom) + b"\xFF" * (SIZE - len(rom))
        self.b[0x36] = SIZE >> 17  # cart header: size in 128 KiB units
        self.moved = bytearray()  # REMAP_TABLE

    def put(self, addr: int, data: bytes) -> int:
        """Write into the new banks; the space must be free. Returns the next address."""
        off = snes_to_off(addr)
        assert off >= 0x80000 and off // 0x8000 == (off + max(len(data), 1) - 1) // 0x8000, f"{addr:06X}: crosses a bank"
        assert set(self.b[off:off + len(data)]) <= {0xFF}, f"{addr:06X}: not free"
        self.b[off:off + len(data)] = data
        return addr + len(data)

    def poke(self, addr: int, data: bytes) -> None:
        off = snes_to_off(addr)
        self.b[off:off + len(data)] = data

    def word(self, addr: int, value: int) -> None:
        self.poke(addr, struct.pack("<H", value & 0xFFFF))

    def move(self, old: int, data: bytes, pos: int) -> int:
        """Put a changed LZSS block at pos (or the next bank) and send both unpackers there. Returns the next address."""
        comp = lzss.compress(data)
        if (pos & 0x7FFF) + len(comp) > 0x8000:
            pos = (pos & 0xFF0000) + 0x18000
        self.moved += struct.pack("<HHHH", old & 0xFFFF, old >> 16, pos & 0xFFFF, pos >> 16)
        at = snes_to_off(PACKS[0])
        while (at := self.b.find(old.to_bytes(3, "little"), at, snes_to_off(PACKS[1]))) >= 0:
            self.b[at:at + 3] = pos.to_bytes(3, "little")
        return self.put(pos, comp)


def add_font(img: Image) -> None:
    per_bank = 0x8000 // (GLYPH_SIZE * 8)
    table = bytearray()
    for n in range(font.LAST - font.FIRST + 1):
        ch = chr(font.FIRST + n)
        addr = FONT_BANKS[n // per_bank] << 16 | 0x8000 + n % per_bank * GLYPH_SIZE * 8
        table += struct.pack("<HBB", addr & 0xFFFF, addr >> 16, font.glyphs()[ch][0])
        for shift in range(8):
            rows = font.render(ch, shift, 24)
            data = b"".join(font.tile(rows, col * 8, y) for col in range(3) for y in (0, 8))
            img.put(addr + shift * GLYPH_SIZE, data)
    img.put(GLYPH_TABLE, bytes(table))


def add_code(img: Image) -> None:
    """Assemble asm/text.asm over the cart at $100000 of a blank LoROM image (where $A0:8000 maps)."""
    with tempfile.TemporaryDirectory() as tmp:
        sfc = Path(tmp) / "cart.sfc"
        sfc.write_bytes(b"\0" * SIZE + img.b)
        defs = {"glyph_table": GLYPH_TABLE, "remap_table": REMAP_TABLE}
        run = subprocess.run([str(ASAR), "--fix-checksum=off", "--no-title-check",
*(f"-D{k}=${v:06X}" for k, v in defs.items()),
                              f"-Dcell_bank=${CELL_BANK:02X}", str(ASM), str(sfc)], capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        if run.returncode or "warning" in run.stderr.lower():
            raise SystemExit(f"asar failed:\n{run.stdout}{run.stderr}")
        out = sfc.read_bytes()
    assert len(out) == 2 * SIZE and not any(out[:0x7F00]), "asar wrote outside the cart"
    img.b[:] = out[SIZE:]


def add_text(img: Image, texts: dict[str, str]) -> None:
    tbl = Table.load(ROOT / "tbl/jp.tbl")
    pos = TEXT
    for block, (jmp_bank, firsts, banks) in BLOCKS.items():
        rows = entries(block)
        source = {e["id"]: texts.get(e["id"]) or e["jp"] for e in rows}
        tramp = {}
        for text in source.values():  # {jmp} runs code in the text's own bank: give each target a JML here
            for arg in re.findall(r"\{jmp:(\w{4})\}", text):
                if arg not in tramp:
                    tramp[arg] = struct.pack("<H", pos & 0xFFFF).hex().upper()
                    pos = img.put(pos, b"\x5C" + bytes.fromhex(arg) + bytes([jmp_bank]))
        addr = {}
        for e in rows:  # in order: slotb and credits run from one entry into the next
            text = re.sub(r"\{jmp:(\w{4})\}", lambda m: f"{{jmp:{tramp[m[1]]}}}", source[e["id"]])
            addr[e["id"]] = pos
            data = tbl.encode(text.replace("\n", "{nl}"))
            if len(data) % 2:  # codes are 16-bit; the codec reads "[06]" as one raw byte
                raise ValueError(f"{e['id']}: a [XX] byte escape in the text")
            pos = img.put(pos, data)
            if e.get("ptr_slot"):
                img.word(int(e["ptr_slot"], 16), addr[e["id"]])
        for where, eid in firsts:
            img.word(where, addr[eid])
        for where in banks:
            img.poke(where, bytes([pos >> 16]))


class Cells:
    """The shared store of 16x16 cells; equal pictures share one."""

    def __init__(self, img: Image):
        self.img, self.ids = img, {}

    def code(self, rows: list[list[int]], x: int, invert: bool) -> int:
        data = b"".join(font.tile(rows, x + dx, dy, invert) for dy in (0, 8) for dx in (0, 8))
        if data not in self.ids:
            n = self.ids[data] = len(self.ids)
            assert n < 512, "cell bank full"
            self.img.put((CELL_BANK << 16 | 0x8000) + n * 64, data)
        return 0x200 + self.ids[data]


def line(text: str, px: int, align: str) -> list[list[int]]:
    """One rendered line in a strip of px pixels. Raises when the text is wider."""
    width = font.width(text) + 1 if text else 0
    if width > px:
        raise ValueError(f"{text!r} is {width} px, the line has {px}")
    x0 = {"l": 0, "c": (px - width) // 2, "r": px - width}[align]
    return font.render(text, x0, (px + 15) // 16 * 16)


def add_yaku(img: Image, cells: Cells, texts: dict[str, str], pos: int) -> int:
    blob, table = bytearray(), bytearray()
    for e in entries("yaku"):
        text = texts.get(e["id"], "")
        n = max(1, (font.width(text) + 1 + 15) // 16)
        rows = line(text, n * 16, "l")
        table += struct.pack("<HH", len(blob) // 64, n)
        for i in range(n):
            blob += b"".join(font.tile(rows, i * 16 + dx, dy, True) for dy in (0, 8) for dx in (0, 8))
    if len(blob) > YAKU_CELLS * 64:
        raise ValueError(f"hand names use {len(blob) // 64} cells of {YAKU_CELLS}")
    blob += b"\xFF" * (YAKU_CELLS * 64 - len(blob))
    img.poke(0xA1D87C, bytes(table))  # (first cell, cells) by hand number 1-8
    img.poke(0xA1D515, b"\x80\x3B")  # skip the BIOS kanji loop, straight to the upload at $D552
    img.word(0xA1D553, pos)
    img.word(0xA1D559, pos >> 16)
    return img.put(pos, bytes(blob))


def add_screens(img: Image, cells: Cells, rom: bytes, texts: dict[str, str], pos: int) -> int:
    sets = json.loads((SCRIPT / "bg3_charsets.json").read_text(encoding="utf-8"))["charsets"]
    pals = {e["id"]: e["pal"] for e in entries("ui_bg3")}
    spans = layout()
    for name, (blank, clear, uses) in CHARSETS.items():
        code, inv = [0] * MAX_CELLS, [0] * MAX_CELLS
        jp = [o for o in sets[name]["ops"] if o["op"] == "glyph"]
        for n, use in uses.items():
            if use == "keep":
                code[n], inv[n] = int(jp[n]["word"], 16), jp[n]["inv"]
            else:
                code[n] = cells.code(line(use, 16, "l"), 0, name not in CLEAR_TEXT)
        free = [n for n in range(MAX_CELLS) if n not in uses]
        mine = [s for s in spans if s["charset"] == name]
        for s in mine:
            if s["id"] == CODE_LINE[0]:
                rows = line(texts.get(s["id"], ""), CODE_LINE[2] * 16, s["align"])
                for i in range(CODE_LINE[2]):
                    n = CODE_LINE[1] + i
                    code[n] = cells.code(rows, i * 16, True)
                    if n in free:
                        free.remove(n)
        known: dict[int, int] = {}

        def cell(c: int) -> int:
            if c not in known:
                if not free:
                    raise ValueError(f"charset {name}: more than {MAX_CELLS} cells")
                known[c] = free.pop(0)
                code[known[c]] = c
            return known[c]

        for addr in dict.fromkeys(s["map"] for s in mine if s["map"] != "-"):
            old = int(addr, 16)
            m = bytearray(lzss.decompress(rom, snes_to_off(old))[0])
            frame = {n for n in uses if uses[n] == "keep"}
            for i in range(0, len(m), 2):  # take the Japanese off
                w = struct.unpack_from("<H", m, i)[0]
                n = (w & 0x3FF) // 4
                if n not in frame:
                    to = blank if jp[n]["inv"] else clear
                    struct.pack_into("<H", m, i, w & 0xFC00 | to * 4 | w & 3)
            for s in mine:
                if s["map"] != addr or not s["cols"]:
                    continue
                text = s["fixed"] if s["fixed"] != "-" else texts.get(s["id"], "")
                pal = pals.get(s["id"], 0)
                try:
                    rows = line(text, s["cols"] * 8, s["align"])
                except ValueError as e:
                    raise ValueError(f"{s['id']}: {e}") from None
                for c in range(0, s["cols"], 2):
                    if any(v for r in rows for v in r[c * 8:c * 8 + 16]):
                        n = cell(cells.code(rows, c * 8, pal != 1))
                    elif s["fixed"] != "-":  # a strip the game copies over the box: its place on the map has no box
                        n = blank
                    else:
                        continue
                    for q in range(4):
                        if (q & 1) + c < s["cols"]:
                            at = ((s["row"] + (q >> 1)) * 32 + s["col"] + c + (q & 1)) * 2
                            struct.pack_into("<H", m, at, 0x2000 | pal << 10 | n * 4 | q)
            pos = img.move(old, bytes(m), pos)
        words, state = [0xFFFD], 0  # like the original lists: the last screen may have left inversion on
        for c, i in zip(code, inv):
            if c < 0x200 and i != state:
                words.append(0xFFFE if i else 0xFFFD)
                state = i
            words.append(c)
        words.append(0xFFFE if jp[-1]["inv"] else 0xFFFD)  # leave it as the original list does
        data = struct.pack(f"<{len(words) + 1}H", *words, 0xFFFF)
        if (pos & 0x7FFF) + len(data) > 0x8000:
            pos = (pos & 0xFF0000) + 0x18000
        for user in ([name, "donjara_a2"] if name == "donjara_a1" else [name]):
            for call in sets[user]["callers"]:  # ldx #list / stx $97 / lda #bank / sta $99 / jsl $A0B038
                call = int(call, 16)
                off = snes_to_off(call)
                assert rom[off - 9] == 0xA2 and rom[off - 4] == 0xA9, f"{call:06X}: unexpected caller"
                img.word(call - 8, pos)
                img.poke(call - 3, bytes([pos >> 16]))
        pos = img.put(pos, data)
        print(f"  charset {name}: {MAX_CELLS - len(free)} of {MAX_CELLS} cells")
    return pos


def add_pictures(img: Image, rom: bytes, pos: int) -> int:
    for addr, data in gfx.changes(rom).items():
        if addr in gfx.RAW:
            img.poke(addr, data)
        else:
            pos = img.move(addr, data, pos)
    return pos


def apply(rom: bytes, texts: dict[str, str]) -> bytes:
    img = Image(rom)
    add_code(img)
    add_font(img)
    add_text(img, texts)
    cells = Cells(img)
    pos = add_yaku(img, cells, texts, DATA)
    pos = add_screens(img, cells, rom, texts, pos)
    add_pictures(img, rom, pos)
    img.put(REMAP_TABLE, bytes(img.moved) + b"\0\0")
    return bytes(img.b)
