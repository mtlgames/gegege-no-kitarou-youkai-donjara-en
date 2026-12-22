"""english.py: turn the original image plus English text into the English image. Used by build.py.

    apply(rom, texts) -> (1 MiB image, write log)   texts: {entry id: English}; an id without English keeps its Japanese
                                                    in the dynamic blocks and is blank on the pre-drawn screens

Every write goes through Image.write(), which checks the original bytes it replaces; romdiff.check() takes the log.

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
from extract import off_to_snes, snes_to_off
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

LDA, LDX = b"\xA9", b"\xA2"  # immediate
BLOCKS = {  # block -> bank of its {jmp} code, [(operand of ldx #text, entry id)], {bank byte address: its opcode}
    "select": (0xA2, [(0xA2D64B, "select_00")], {0xA2D650: LDA, 0xA2D65C: LDX}),
    "slotb": (0xA2, [(0xA2C326, "slotb_00")], {0xA2C32B: LDA, 0xA2C337: LDX}),
    "tourn": (0xA2, [(0xA2CC44, "tourn_win_basic"), (0xA2CC52, "tourn_win_special")], {0xA2CC49: LDA, 0xA2CC57: LDA}),
    "credits": (0xAB, [(0xAB8310, "credits_00")], {0xAB8315: LDA}),
}  # not dice_prompt ($A1:F4A5): nothing calls its code at $A1:F430, so no box ever shows it

ASM_SITES = {  # every place asm/text.asm writes in the original half -> the whole instructions that stood there
    0xA0A449: "205EA4", 0xA0AFB6: "08C23048", 0xA096DB: "08C2308B",  # TextChar, CellBlit, Remap
    0xA0A366: "A904", 0xA0A3D0: "A904", 0xA0A5CF: "A904", 0xA0A5DA: "A908",  # text speed
    0xA0F300: "FF" * 0x100, 0xA2FE00: "FF" * 0x40,  # free bank tails
    # sta.l of a digit's blank right half + centred player digit positions
    0xA1900B: "8FD6387E", 0xA19015: "8F16397E",
    0xA19010: "8FD8387E", 0xA1901A: "8F18397E", 0xA1D590: "8F62407E", 0xA1D59A: "8FA2407E",
    0xA1D7F7: "8F20437E", 0xA1D801: "8F60437E",
    0xA2E9B4: "8F62427E", 0xA2E9BE: "8FA2427E",
    0xA2E9B9: "8F64427E", 0xA2E9C3: "8FA4427E",
    # Donjara: tiles left, chips, points, chips
    0xA1D5DF: "8F7C417E", 0xA1D5E4: "8F7E417E", 0xA1D5E9: "8FBC417E", 0xA1D5EE: "8FBE417E",
    0xA1D63E: "8FFC417E", 0xA1D643: "8FFE417E", 0xA1D648: "8F3C427E", 0xA1D64D: "8F3E427E",
    0xA1D714: "8F36437E", 0xA1D719: "8F38437E", 0xA1D71E: "8F76437E", 0xA1D723: "8F78437E",
    0xA1D732: "8F3A437E", 0xA1D737: "8F3C437E", 0xA1D73C: "8F7A437E", 0xA1D741: "8F7C437E",
    0xA1D7C1: "8FFA437E", 0xA1D7C6: "8FFC437E", 0xA1D7CB: "8F3A447E", 0xA1D7D0: "8F3C447E",
    # Pata-Pata turns left
    0xA2E9F0: "8FE6437E", 0xA2E9F5: "8FE8437E", 0xA2E9FA: "8F26447E", 0xA2E9FF: "8F28447E",
    0xA2EA0F: "8FEA437E", 0xA2EA14: "8FEC437E", 0xA2EA19: "8F2A447E", 0xA2EA1E: "8F2C447E",
    0xA2D3D4: "A2A803", 0xA2D40C: "A26804", 0xA2D48F: "A2E802",  # options
    0xA2CF93: "8F2A317E", 0xA2CF98: "8F2C317E", 0xA2CF9D: "8F6A317E", 0xA2CFA2: "8F6C317E",  # Triathlon event
    # Pair Match: jsr $E193, strip size and places, ldx of the numbers, the two loops that placed the sign
    0xA2E012: "A21203", 0xA2E06B: "A21203", 0xA2E07D: "A02A3B", 0xA2E0B3: "A20C03", 0xA2E105: "A20A03",
    0xA2E015: "2093E1", 0xA2E06E: "2093E1", 0xA2E0B6: "2093E1", 0xA2E108: "2093E1", 0xA2E0EE: "2093E1", 0xA2E142: "2093E1", 0xA2E18F: "2093E1",
    0xA2E080: "A90206", 0xA2E23D: "2048" * 3 + "3048" * 3,
    0xA2E03F: "A2DE03", 0xA2E051: "A2E203", 0xA2E15E: "A2DC03", 0xA2E17A: "A2E003", 0xA2E18C: "A2E403",
    0xA2E0D9: "A2E003BF10387EC90420F006CACACACA80F1", 0xA2E12D: "A2E003BF10387EC90420F006CACACACA80F1",
    0xA29692: "A0AA31", 0xA2969E: "A0EA32", 0xA296AA: "A02A34", 0xA296B6: "A06A35",  # Results
    0xA1DB17: "229F9FA0",  # ReachBadge
    0xB08000: "FF" * 0x800,  # the new code
}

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


def word(value: int) -> bytes:
    return struct.pack("<H", value & 0xFFFF)


class Image:
    def __init__(self, rom: bytes):
        self.b = bytearray(rom) + b"\xFF" * (SIZE - len(rom))
        self.log = []  # (offset, original bytes, new bytes, writer), for romdiff.check()
        self.write(0xA08036, bytes([SIZE >> 17]), b"\x04", "cart size in 128 KiB units")
        self.moved = bytearray()  # REMAP_TABLE

    def write(self, addr: int, new: bytes, old: bytes, by: str) -> None:
        """The only way into the image. old: what the original holds there, from the script, a table or the RE notes."""
        off = snes_to_off(addr)
        was = self.b[off:off + len(old)]
        if len(new) != len(old) or was != old:
            raise ValueError(f"{by}: {addr:06X} holds {was[:16].hex()}, expected {old[:16].hex()} ({len(new)}/{len(old)} B)")
        self.b[off:off + len(new)] = new
        self.log.append((off, bytes(old), bytes(new), by))

    def put(self, addr: int, data: bytes, by: str) -> int:
        """Write into the new banks; the space must be free. Returns the next address."""
        end = (addr & 0xFFFF) + len(data)
        if not (0xB08000 <= addr < 0xC00000 and addr & 0x8000 and end <= 0x10000):
            raise ValueError(f"{by}: {addr:06X} + {len(data)} B leaves its bank or the cart")
        self.write(addr, data, b"\xFF" * len(data), by)
        return addr + len(data) if end < 0x10000 else (addr & 0xFF0000) + 0x18000

    def move(self, old: int, data: bytes, pos: int) -> int:
        """Put a changed LZSS block at pos (or the next bank) and send both unpackers there. Returns the next address."""
        comp = lzss.compress(data)
        if (pos & 0x7FFF) + len(comp) > 0x8000:
            pos = (pos & 0xFF0000) + 0x18000
        self.moved += struct.pack("<HHHH", old & 0xFFFF, old >> 16, pos & 0xFFFF, pos >> 16)
        ptr, at = old.to_bytes(3, "little"), snes_to_off(PACKS[0])
        while (at := self.b.find(ptr, at, snes_to_off(PACKS[1]))) >= 0:
            self.write(off_to_snes(at), pos.to_bytes(3, "little"), ptr, f"pack-list pointer to {old:06X}")
        return self.put(pos, comp, f"block {old:06X}")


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
            img.put(addr + shift * GLYPH_SIZE, data, f"glyph {ord(ch):02X}/{shift}")
    img.put(GLYPH_TABLE, bytes(table), "glyph table")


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
    out = out[SIZE:]
    for addr, old in ASM_SITES.items():
        old, off = bytes.fromhex(old), snes_to_off(addr)
        assert out[off:off + len(old)] != old, f"{addr:06X}: in ASM_SITES, but text.asm changes nothing there"
        img.write(addr, out[off:off + len(old)], old, "text.asm")
    stray = [f"{off_to_snes(i):06X}" for i in range(SIZE) if img.b[i] != out[i]]
    assert not stray, f"text.asm writes outside ASM_SITES: {stray[:8]}"


def add_text(img: Image, texts: dict[str, str], addrs: dict[str, int] | None = None) -> None:
    tbl = Table.load(ROOT / "tbl/jp.tbl")
    pos = TEXT
    for block, (jmp_bank, firsts, banks) in BLOCKS.items():
        rows = entries(block)
        source = {e["id"]: texts.get(e["id"]) or e["jp"] for e in rows}
        was = {e["id"]: int(e["addr"], 16) for e in rows}
        tramp = {}
        for text in source.values():  # {jmp} runs code in the text's own bank: give each target a JML here
            for arg in re.findall(r"\{jmp:(\w{4})\}", text):
                if arg not in tramp:
                    tramp[arg] = struct.pack("<H", pos & 0xFFFF).hex().upper()
                    pos = img.put(pos, b"\x5C" + bytes.fromhex(arg) + bytes([jmp_bank]), f"{block} jml {arg}")
        addr = {}
        for e in rows:  # in order: slotb and credits run from one entry into the next
            text = re.sub(r"\{jmp:(\w{4})\}", lambda m: f"{{jmp:{tramp[m[1]]}}}", source[e["id"]])
            addr[e["id"]] = pos
            data = tbl.encode(text.replace("\n", "{nl}"))
            if len(data) % 2:  # codes are 16-bit; the codec reads "[06]" as one raw byte
                raise ValueError(f"{e['id']}: a [XX] byte escape in the text")
            pos = img.put(pos, data, e["id"])
            if e.get("ptr_slot"):
                img.write(int(e["ptr_slot"], 16), word(addr[e["id"]]), word(was[e["id"]]), f"{e['id']} pointer")
        for where, eid in firsts:
            img.write(where - 1, LDX + word(addr[eid]), LDX + word(was[eid]), f"{eid} ldx")
        new_bank, old_bank = ({a >> 16 for a in d.values()} for d in (addr, was))
        assert len(new_bank) == len(old_bank) == 1, f"{block}: text in more than one bank"
        for where, op in banks.items():
            img.write(where - 1, op + bytes(new_bank), op + bytes(old_bank), f"{block} bank")
        if addrs is not None:
            addrs.update(addr)


class Cells:
    """The shared store of 16x16 cells; equal pictures share one."""

    def __init__(self, img: Image):
        self.img, self.ids = img, {}

    def code(self, rows: list[list[int]], x: int, invert: bool) -> int:
        data = b"".join(font.tile(rows, x + dx, dy, invert) for dy in (0, 8) for dx in (0, 8))
        if data not in self.ids:
            n = self.ids[data] = len(self.ids)
            assert n < 512, "cell bank full"
            self.img.put((CELL_BANK << 16 | 0x8000) + n * 64, data, f"cell {n}")
        return 0x200 + self.ids[data]


def line(text: str, px: int, align: str) -> list[list[int]]:
    """One rendered line in a strip of px pixels. Raises when the text is wider."""
    width = font.width(text) + 1 if text else 0
    if width > px:
        raise ValueError(f"{text!r} is {width} px, the line has {px}")
    x0 = {"l": 0, "c": (px - width) // 2, "r": px - width}[align]
    return font.render(text, x0, (px + 15) // 16 * 16)


def add_yaku(img: Image, cells: Cells, texts: dict[str, str], pos: int) -> int:
    blob, table, old = bytearray(), bytearray(), bytearray()
    for e in entries("yaku"):
        old += struct.pack("<HH", (int(e["addr"], 16) - 0xA1D89C) // 2, len(e["jp"]))  # (first kanji, kanji)
        text = texts.get(e["id"], "")
        n = max(1, (font.width(text) + 1 + 15) // 16)
        rows = line(text, n * 16, "l")
        table += struct.pack("<HH", len(blob) // 64, n)
        for i in range(n):
            blob += b"".join(font.tile(rows, i * 16 + dx, dy, True) for dy in (0, 8) for dx in (0, 8))
    if len(blob) > YAKU_CELLS * 64:
        raise ValueError(f"hand names use {len(blob) // 64} cells of {YAKU_CELLS}")
    blob += b"\xFF" * (YAKU_CELLS * 64 - len(blob))
    img.write(0xA1D87C, table, old, "hand-name table")  # (first cell, cells) by hand number 1-8
    # ldx #$0000 -> bra: skip the BIOS kanji loop, straight to the upload at $D552
    img.write(0xA1D515, b"\x80\x3B\x00", LDX + word(0), "hand-name loop")
    img.write(0xA1D552, LDX + word(pos), LDX + word(0), "hand-name upload")  # was the buffer $7F:0000
    img.write(0xA1D558, LDA + word(pos >> 16), LDA + word(0x7F), "hand-name upload bank")
    return img.put(pos, bytes(blob), "hand names")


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
            elif use in "+-":
                code[n] = cells.code(line(use, 8, "r"), 0, name not in CLEAR_TEXT)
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
                call, old = int(call, 16), int(sets[user]["addr"], 16)
                img.write(call - 9, LDX + word(pos), LDX + word(old), f"charset {user} ldx")
                img.write(call - 4, LDA + bytes([pos >> 16]), LDA + bytes([old >> 16]), f"charset {user} bank")
        pos = img.put(pos, data, f"charset {name}")
        print(f"  charset {name}: {MAX_CELLS - len(free)} of {MAX_CELLS} cells")
    return pos


def add_pictures(img: Image, rom: bytes, pos: int) -> int:
    for addr, data in gfx.changes(rom).items():
        if addr in gfx.RAW:
            off = snes_to_off(addr)
            img.write(addr, data, rom[off:off + len(data)], f"picture {addr:06X}")
        else:
            pos = img.move(addr, data, pos)
    return pos


def apply(rom: bytes, texts: dict[str, str], meta: dict[str, int] | None = None) -> tuple[bytes, list[tuple]]:
    img = Image(rom)
    add_code(img)
    add_font(img)
    add_text(img, texts, meta)
    cells = Cells(img)
    pos = add_yaku(img, cells, texts, DATA)
    pos = add_screens(img, cells, rom, texts, pos)
    add_pictures(img, rom, pos)
    img.put(REMAP_TABLE, bytes(img.moved) + b"\0\0", "remap table")
    return bytes(img.b), img.log
