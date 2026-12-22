"""extract.py: Extract all text from rom/kitarou-donjara.st into script/*.json.

Covers:
  - Dynamic 2bpp script blocks ($A2:D67C select, $A2:C72D slotb + gap $A2:C80F,
    $A2:CC64/$A2:CD06 tourn, $AB:B4DB credits) via tbl/jp.tbl
  - Dynamic 1bpp BIOS-font text ($A1:D89C yaku table, $A1:F4A5 dice prompt) via tbl/jp_1bpp.tbl
  - 10 pre-baked BG3 charset tables (script/bg3_charsets.json)
  - 13 LZSS-compressed BG3 text tilemaps + 1 code-written string ($A1:9030 charsel)
    in script/ui_bg3.json

Never overwrites existing English (`en`) fields unless --force is passed.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import lzss  # noqa: E402
from tbl import Table  # noqa: E402

ROM = ROOT / "rom/kitarou-donjara.st"
SCRIPT = ROOT / "script"
TBL_2BPP = ROOT / "tbl/jp.tbl"
TBL_1BPP = ROOT / "tbl/jp_1bpp.tbl"


def snes_to_off(addr: int) -> int:
    bank = (addr >> 16) & 0x7F
    if bank >= 0x20:
        bank -= 0x20
    return (bank << 15) | (addr & 0x7FFF)


def off_to_snes(off: int) -> int:
    bank = 0xA0 + (off >> 15)
    return (bank << 16) | 0x8000 | (off & 0x7FFF)


def decode_2bpp(tbl: Table, data: bytes, start: int, length: int) -> str:
    text, used = tbl.decode(data, start, length=length)
    assert used == length
    return text.replace("{nl}", "\n")


def encode_2bpp(tbl: Table, text: str) -> bytes:
    return tbl.encode(text.replace("\n", "{nl}"))


def decode_1bpp(tbl: Table, data: bytes, start: int, length: int) -> str:
    text, used = tbl.decode(data, start, length=length)
    assert used == length
    return text


def encode_1bpp(tbl: Table, text: str) -> bytes:
    return tbl.encode(text)


def load_charset(rom: bytes, tbl: Table, addr: int) -> tuple[list[dict], list[str], int]:
    """Read a $A0:B038 charset table until $FFFF terminator.

    Returns (raw_ops, glyphs_by_tile_index, end_snes_addr).
    """
    off = snes_to_off(addr)
    ops: list[dict] = []
    glyphs: list[str] = []
    inv = 0
    while True:
        w = struct.unpack_from("<H", rom, off)[0]
        off += 2
        if w == 0xFFFF:
            break
        if w == 0xFFFE:
            inv = 1
            ops.append({"op": "inv1", "word": f"{w:04X}"})
        elif w == 0xFFFD:
            inv = 0
            ops.append({"op": "inv0", "word": f"{w:04X}"})
        else:
            ch, _ = tbl.decode(struct.pack("<H", w), length=2)
            ops.append({"op": "glyph", "word": f"{w:04X}", "ch": ch, "inv": inv, "idx": len(glyphs)})
            glyphs.append(ch)
    return ops, glyphs, off_to_snes(off)


def encode_charset(ops: list[dict]) -> bytes:
    out = bytearray()
    for item in ops:
        out += struct.pack("<H", int(item["word"], 16))
    out += struct.pack("<H", 0xFFFF)
    return bytes(out)


def extract_select(rom: bytes, tbl: Table) -> dict:
    pt_addr = 0xA2D66E
    pt_off = snes_to_off(pt_addr)
    bounds = [
        (0xA2D67C, 0xA2D6F6, "Free Play description"),
        (0xA2D6F6, 0xA2D796, "Tournament description"),
        (0xA2D796, 0xA2D80E, "Pair Match description"),
        (0xA2D80E, 0xA2D88A, "Pata-Pata description"),
        (0xA2D88A, 0xA2D8E0, "Triathlon Mode description"),
        (0xA2D8E0, 0xA2D910, "Confirm A/B prompt"),
        (0xA2D910, 0xA2D93E, "Tournament Basic/Special menu"),
    ]
    entries = []
    for i, (s, e, note) in enumerate(bounds):
        ptr_val = struct.unpack_from("<H", rom, pt_off + i * 2)[0]
        assert (0xA20000 | ptr_val) == s, f"select[{i}] ptr mismatch: {ptr_val:04X} != {s & 0xFFFF:04X}"
        off, end = snes_to_off(s), snes_to_off(e)
        jp = decode_2bpp(tbl, rom, off, end - off)
        entries.append({
            "id": f"select_{i:02d}",
            "addr": f"{s:06X}",
            "end": f"{e:06X}",
            "ptr_slot": f"{pt_addr + i * 2:06X}",
            "box": "select_desc" if i < 5 else "select_menu",
            "max": 0,
            "jp": jp,
            "en": "",
            "notes": note,
        })
    return {"block": "select", "range": ["A2D67C", "A2D93E"], "ptr_table": "A2D66E", "entries": entries}


def extract_slotb(rom: bytes, tbl: Table) -> dict:
    # Pointers 0..3 are suffix entry points into the same string ending at $A2:C80F.
    # Split at every pointer target so relocation never breaks interior entry points.
    pt_addr = 0xA2C71F
    pt_off = snes_to_off(pt_addr)
    expected_ptrs = [0xA2C72D, 0xA2C765, 0xA2C799, 0xA2C7D1, 0xA2C80B, 0xA2C849, 0xA2C873]
    for i, exp in enumerate(expected_ptrs):
        ptr_val = struct.unpack_from("<H", rom, pt_off + i * 2)[0]
        assert (0xA20000 | ptr_val) == exp, f"slotb[{i}] ptr mismatch: {ptr_val:04X} != {exp & 0xFFFF:04X}"

    bounds = [
        ("slotb_00", 0xA2C72D, 0xA2C765, "A2C71F", "Slot-B intro page 1 (falls through to slotb_01)"),
        ("slotb_01", 0xA2C765, 0xA2C799, "A2C721", "Slot-B intro page 2 (falls through to slotb_02)"),
        ("slotb_02", 0xA2C799, 0xA2C7D1, "A2C723", "Slot-B intro page 3 (falls through to slotb_03)"),
        ("slotb_03", 0xA2C7D1, 0xA2C80B, "A2C725", "Slot-B intro page 4 (falls through to slotb_04)"),
        ("slotb_04", 0xA2C80B, 0xA2C80F, "A2C727", "Slot-B JMP trampoline to A2:C705 (INC $82)"),
        ("slotb_gap", 0xA2C80F, 0xA2C849, None, "Slot-B Yes/No coin prompt (between ptr 4 and ptr 5; verify reachability)"),
        ("slotb_05", 0xA2C849, 0xA2C873, "A2C729", "Slot-B coin count prompt"),
        ("slotb_06", 0xA2C873, 0xA2C899, "A2C72B", "Slot-B return-to-title message"),
    ]
    entries = []
    for eid, s, e, slot, note in bounds:
        off, end = snes_to_off(s), snes_to_off(e)
        jp = decode_2bpp(tbl, rom, off, end - off)
        row = {
            "id": eid,
            "addr": f"{s:06X}",
            "end": f"{e:06X}",
            "box": "slotb",
            "max": 0,
            "jp": jp,
            "en": "",
            "notes": note,
        }
        if slot:
            row["ptr_slot"] = slot
        entries.append(row)
    return {"block": "slotb", "range": ["A2C72D", "A2C899"], "ptr_table": "A2C71F", "entries": entries}


def extract_tourn(rom: bytes, tbl: Table) -> dict:
    bounds = [
        ("tourn_win_basic", 0xA2CC64, 0xA2CD06, "Tournament Basic victory (caller $A2:CC4C)"),
        ("tourn_win_special", 0xA2CD06, 0xA2CDCA, "Tournament Special victory; reveals A,B,B,A+Start Triathlon cheat ($A2:CC5A)"),
    ]
    entries = []
    for eid, s, e, note in bounds:
        off, end = snes_to_off(s), snes_to_off(e)
        jp = decode_2bpp(tbl, rom, off, end - off)
        entries.append({
            "id": eid,
            "addr": f"{s:06X}",
            "end": f"{e:06X}",
            "box": "tourn_win",
            "max": 0,
            "jp": jp,
            "en": "",
            "notes": note,
        })
    return {"block": "tourn", "range": ["A2CC64", "A2CDCA"], "entries": entries}


def extract_credits(rom: bytes, tbl: Table) -> dict:
    start = 0xABB4DB
    end_limit = 0xABB8FD
    off = snes_to_off(start)
    stop = snes_to_off(end_limit)
    entries = []
    idx = 0
    while off < stop:
        s_off = off
        while off < stop:
            w = struct.unpack_from("<H", rom, off)[0]
            off += 2
            if w in (0xFFF9, 0xFFF8, 0xFFF5, 0xFFF1, 0xFFF0):
                off += 2  # 1-word arg
            if w in (0xFFFF, 0xFFF9):
                break
        jp = decode_2bpp(tbl, rom, s_off, off - s_off)
        entries.append({
            "id": f"credits_{idx:02d}",
            "addr": f"{off_to_snes(s_off):06X}",
            "end": f"{off_to_snes(off):06X}",
            "box": "credits",
            "max": 0,
            "jp": jp,
            "en": "",
        })
        idx += 1
    assert off == stop, f"credits ended at {off_to_snes(off):06X}, expected {end_limit:06X}"
    return {"block": "credits", "range": ["ABB4DB", "ABB8FD"], "entries": entries}


def extract_yaku(rom: bytes, tbl1: Table) -> dict:
    # 8 contiguous 1bpp yaku hand names (54 words) at $A1:D89C..$A1:D908, terminated by $FFFF at $A1:D908.
    slices = [
        ("yaku_00", 0xA1D89C, 0xA1D8A8, "Same kind x3"),
        ("yaku_01", 0xA1D8A8, 0xA1D8B8, "Kitaro Special"),
        ("yaku_02", 0xA1D8B8, 0xA1D8CC, "Yokai Gathering Special"),
        ("yaku_03", 0xA1D8CC, 0xA1D8D8, "2+1 Set"),
        ("yaku_04", 0xA1D8D8, 0xA1D8E2, "Natural Enemy Set"),
        ("yaku_05", 0xA1D8E2, 0xA1D8EE, "Same color x3"),
        ("yaku_06", 0xA1D8EE, 0xA1D8F8, "Yokai Gathering"),
        ("yaku_07", 0xA1D8F8, 0xA1D908, "Same color 2+1 Set"),
    ]
    assert struct.unpack_from("<H", rom, snes_to_off(0xA1D908))[0] == 0xFFFF
    entries = []
    for eid, s, e, note in slices:
        off, end = snes_to_off(s), snes_to_off(e)
        jp = decode_1bpp(tbl1, rom, off, end - off)
        entries.append({
            "id": eid,
            "addr": f"{s:06X}",
            "end": f"{e:06X}",
            "font": "1bpp",
            "box": "yaku",
            "max": 0,
            "jp": jp,
            "en": "",
            "notes": note,
        })
    return {"block": "yaku", "range": ["A1D89C", "A1D908"], "terminator": "A1D908", "entries": entries}


def extract_dice_prompt(rom: bytes, tbl1: Table) -> dict:
    s, e = 0xA1F4A5, 0xA1F4DD
    off, end = snes_to_off(s), snes_to_off(e)
    jp = decode_1bpp(tbl1, rom, off, end - off)
    return {
        "block": "dice_prompt",
        "range": [f"{s:06X}", f"{e:06X}"],
        "entries": [{
            "id": "dice_prompt_00",
            "addr": f"{s:06X}",
            "end": f"{e:06X}",
            "font": "1bpp_halfwidth",
            "box": "dice_prompt",
            "max": 0,
            "jp": jp,
            "en": "",
            "notes": "1bpp half-width ($11D9=1, $11DA=0) prompt loaded by $A1:F449 (verify reachability in Phase 5)",
        }],
    }


CHARSET_DEFS = [
    ("donjara_a1",  0xA18C5E, ["A18C01", "A2CA01"]),
    ("charsel",     0xA190DA, ["A18FE4"]),
    ("tourn_intro", 0xA1A685, ["A19CE9"]),
    ("continue",    0xA29D01, ["A29BED"]),
    ("playercnt",   0xA2A177, ["A2A112"]),
    ("donjara_a2",  0xA2BBFB, ["A2B80F"]),
    ("tri_header",  0xA2D024, ["A2CF6F"]),
    ("options",     0xA2D4E3, ["A2D38C"]),
    ("pairmatch",   0xA2F9CD, ["A2DF8C"]),
    ("patapata",    0xA2FD1D, ["A2E959"]),
]

# Exact verified BG3 tilemap text spans: (id, lzss_addr, charset_name, row, col, width_chars, pal, note)
BG3_SPANS = [
    # donjara_dice ($A0:CC62)
    ("bg3_donjara_dice_00", 0xA0CC62, "donjara_a1", 2, 7, 8, 0, "Aボタンをおして"),
    ("bg3_donjara_dice_01", 0xA0CC62, "donjara_a1", 4, 7, 9, 0, "サイコロをふってね"),
    # donjara_turn ($A0:CD1C)
    ("bg3_donjara_turn_00", 0xA0CD1C, "donjara_a1", 1, 10, 6, 0, "Pのばんです (preceded by dynamic 1-4)"),
    ("bg3_donjara_turn_01", 0xA0CD1C, "donjara_a1", 5, 8, 5, 0, "のこりパイ"),
    # donjara_pay_all ($A0:CDC9)
    ("bg3_donjara_payall_00", 0xA0CDC9, "donjara_a1", 12, 5, 5, 0, "みんなから"),
    ("bg3_donjara_payall_01", 0xA0CDC9, "donjara_a1", 12, 23, 2, 0, "てん"),
    # donjara_pay_one ($A0:CE7D)
    ("bg3_donjara_payone_00", 0xA0CE7D, "donjara_a1", 12, 9, 3, 0, "Pから (preceded by dynamic 1-4)"),
    ("bg3_donjara_payone_01", 0xA0CE7D, "donjara_a1", 12, 23, 2, 0, "てん"),
    # donjara_order ($A0:CF2D)
    ("bg3_donjara_order_00", 0xA0CF2D, "donjara_a1", 1, 7, 5, 0, "サイコロで"),
    ("bg3_donjara_order_01", 0xA0CF2D, "donjara_a1", 4, 7, 9, 0, "じゅんいをきめます"),
    # charsel ($A0:CBE4)
    ("bg3_charsel_00", 0xA0CBE4, "charsel", 3, 3, 13, 0, "1Pキャラクターをえらぼう (1P overwritten by $A1:9000)"),
    # tourn_intro ($A7:AE71)
    ("bg3_tourn_intro_00", 0xA7AE71, "tourn_intro", 1, 5, 11, 0, "トーナメントたいかいが"),
    ("bg3_tourn_intro_01", 0xA7AE71, "tourn_intro", 3, 10, 6, 0, "はじまるよー"),
    ("bg3_tourn_intro_02", 0xA7AE71, "tourn_intro", 9, 6, 10, 0, "よせんのくみあわせを"),
    ("bg3_tourn_intro_03", 0xA7AE71, "tourn_intro", 11, 12, 4, 0, "きめるよ"),
    # continue ($A6:DD85)
    ("bg3_continue_00", 0xA6DD85, "continue", 11, 11, 5, 0, "つづける?"),
    ("bg3_continue_01", 0xA6DD85, "continue", 14, 11, 1, 0, "A"),
    ("bg3_continue_02", 0xA6DD85, "continue", 14, 15, 2, 0, "はい"),
    ("bg3_continue_03", 0xA6DD85, "continue", 16, 11, 1, 0, "B"),
    ("bg3_continue_04", 0xA6DD85, "continue", 16, 15, 3, 0, "いいえ"),
    # playercnt ($A6:A982)
    ("bg3_playercnt_00", 0xA6A982, "playercnt", 3, 7, 9, 0, "なんにんであそぶ?"),
    # tri_header ($A8:9B2B)
    ("bg3_tri_header_00", 0xA89B2B, "tri_header", 4, 9, 2, 0, "だい (followed by dynamic event digit)"),
    ("bg3_tri_header_01", 0xA89B2B, "tri_header", 4, 15, 4, 0, "しゅもく"),
    # options ($A8:9909)
    ("bg3_options_00", 0xA89909, "options", 3, 11, 5, 0, "オプション"),
    ("bg3_options_01", 0xA89909, "options", 8, 6, 5, 1, "むずかしさ"),
    ("bg3_options_02", 0xA89909, "options", 8, 18, 3, 1, "ふつう (initial display)"),
    ("bg3_options_03", 0xA89909, "options", 11, 6, 5, 1, "ターンすう"),
    ("bg3_options_04", 0xA89909, "options", 14, 6, 4, 1, "おんがく"),
    ("bg3_options_05", 0xA89909, "options", 17, 6, 5, 1, "こうかおん"),
    ("bg3_options_06", 0xA89909, "options", 20, 6, 4, 1, "サウンド"),
    ("bg3_options_07", 0xA89909, "options", 20, 18, 4, 1, "ステレオ (initial display)"),
    ("bg3_options_08", 0xA89909, "options", 23, 6, 3, 1, "もどる"),
    ("bg3_options_09", 0xA89909, "options", 30, 0, 4, 1, "ステレオ (staging copy)"),
    ("bg3_options_10", 0xA89909, "options", 30, 8, 4, 1, "モノラル (staging copy)"),
    ("bg3_options_11", 0xA89909, "options", 32, 0, 4, 1, "やさしい (staging copy)"),
    ("bg3_options_12", 0xA89909, "options", 34, 0, 3, 1, "ふつう (staging copy)"),
    ("bg3_options_13", 0xA89909, "options", 36, 0, 5, 1, "むずかしい (staging copy)"),
    # pairmatch ($A7:EE8F)
    ("bg3_pairmatch_00", 0xA7EE8F, "pairmatch", 1, 11, 6, 0, "Pのばんです"),
    ("bg3_pairmatch_01", 0xA7EE8F, "pairmatch", 4, 9, 3, 0, "のこり"),
    ("bg3_pairmatch_02", 0xA7EE8F, "pairmatch", 4, 19, 2, 0, "パイ"),
    ("bg3_pairmatch_03", 0xA7EE8F, "pairmatch", 9, 11, 1, 0, "P"),
    ("bg3_pairmatch_04", 0xA7EE8F, "pairmatch", 9, 19, 2, 0, "てん"),
    ("bg3_pairmatch_05", 0xA7EE8F, "pairmatch", 12, 9, 2, 0, "もう"),
    ("bg3_pairmatch_06", 0xA7EE8F, "pairmatch", 12, 15, 4, 0, "いっかい"),
    ("bg3_pairmatch_07", 0xA7EE8F, "pairmatch", 17, 8, 9, 0, "Pてんすう2ばい!"),
    ("bg3_pairmatch_08", 0xA7EE8F, "pairmatch", 20, 20, 2, 0, "てん"),
    ("bg3_pairmatch_09", 0xA7EE8F, "pairmatch", 25, 7, 10, 0, "Pてんすうはんぶん!"),
    ("bg3_pairmatch_10", 0xA7EE8F, "pairmatch", 28, 20, 2, 0, "てん"),
    # patapata ($A8:981E)
    ("bg3_patapata_00", 0xA8981E, "patapata", 1, 11, 6, 0, "Pのばんです"),
    ("bg3_patapata_01", 0xA8981E, "patapata", 4, 7, 9, 0, "Aボタンをおしてね"),
    ("bg3_patapata_02", 0xA8981E, "patapata", 7, 7, 2, 0, "あと"),
    ("bg3_patapata_03", 0xA8981E, "patapata", 7, 15, 3, 2, "ターン"),
    ("bg3_patapata_04", 0xA8981E, "patapata", 7, 21, 2, 0, "です"),
]


def extract_bg3(rom: bytes, tbl: Table) -> tuple[dict, dict]:
    charsets_out = {}
    glyph_maps: dict[str, list[str]] = {}
    for name, addr, callers in CHARSET_DEFS:
        ops, glyphs, end_addr = load_charset(rom, tbl, addr)
        charsets_out[name] = {
            "addr": f"{addr:06X}",
            "end": f"{end_addr:06X}",
            "callers": callers,
            "ops": ops,
        }
        glyph_maps[name] = glyphs

    dec_cache: dict[int, bytes] = {}
    entries = []
    for eid, lz_addr, cname, row, col, wchars, pal, note in BG3_SPANS:
        if lz_addr not in dec_cache:
            dec_cache[lz_addr], _ = lzss.decompress(rom, snes_to_off(lz_addr))
        dec = dec_cache[lz_addr]
        cs = glyph_maps[cname]
        indices = []
        chars = []
        for k in range(wchars):
            c = col + k * 2
            w0 = struct.unpack_from("<H", dec, (row * 32 + c) * 2)[0]
            w1 = struct.unpack_from("<H", dec, (row * 32 + c + 1) * 2)[0]
            w2 = struct.unpack_from("<H", dec, ((row + 1) * 32 + c) * 2)[0]
            w3 = struct.unpack_from("<H", dec, ((row + 1) * 32 + c + 1) * 2)[0]
            t0 = w0 & 0x03FF
            assert t0 % 4 == 0, f"{eid}[{k}]: unaligned tile {w0:04X}"
            assert (w1 & 0x03FF) == t0 + 1 and (w2 & 0x03FF) == t0 + 2 and (w3 & 0x03FF) == t0 + 3, (
                f"{eid}[{k}]: broken 2x2 quad {w0:04X} {w1:04X} {w2:04X} {w3:04X}"
            )
            assert ((w0 >> 10) & 7) == pal, f"{eid}[{k}]: pal {(w0 >> 10) & 7} != {pal}"
            gi = t0 // 4
            indices.append(gi)
            chars.append(cs[gi])
        entries.append({
            "id": eid,
            "addr": f"{lz_addr:06X}",
            "charset": cname,
            "row": row,
            "col": col,
            "width_chars": wchars,
            "pal": pal,
            "indices": indices,
            "box": f"bg3_{cname}",
            "max": wchars,
            "jp": "".join(chars),
            "en": "",
            "notes": note,
        })

    # Code-written string at $A1:9031 (sequential tiles 0x58..0x88, 13 glyphs in charsel charset)
    cs_sel = glyph_maps["charsel"]
    seq_indices = list(range(0x58 // 4, (0x58 + 0x34) // 4))
    entries.append({
        "id": "bg3_charsel_code_00",
        "addr": "A19031",
        "charset": "charsel",
        "row": 3,
        "col": 3,
        "width_chars": len(seq_indices),
        "pal": 0,
        "indices": seq_indices,
        "box": "bg3_charsel",
        "max": len(seq_indices),
        "jp": "".join(cs_sel[i] for i in seq_indices),
        "en": "",
        "notes": "Code loop at $A1:9031 writes sequential 13 glyphs (tile 0x58..0x88) to $7E:38D6",
    })

    return {"charsets": charsets_out}, {"block": "ui_bg3", "entries": entries}


def write_json(path: Path, data: dict, force: bool) -> None:
    if path.exists() and not force:
        old = json.loads(path.read_text(encoding="utf-8"))
        if "entries" in old and "entries" in data:
            old_en = {e["id"]: e.get("en", "") for e in old["entries"] if e.get("en")}
            if old_en:
                raise SystemExit(f"refusing to overwrite existing English in {path} (pass --force)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def extract_all(rom: bytes) -> dict[str, dict]:
    tbl2 = Table.load(TBL_2BPP)
    tbl1 = Table.load(TBL_1BPP)
    charsets, ui_bg3 = extract_bg3(rom, tbl2)
    return {
        "select.json": extract_select(rom, tbl2),
        "slotb.json": extract_slotb(rom, tbl2),
        "tourn.json": extract_tourn(rom, tbl2),
        "credits.json": extract_credits(rom, tbl2),
        "yaku.json": extract_yaku(rom, tbl1),
        "dice_prompt.json": extract_dice_prompt(rom, tbl1),
        "bg3_charsets.json": charsets,
        "ui_bg3.json": ui_bg3,
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite existing script/*.json files")
    args = ap.parse_args(argv)
    rom = ROM.read_bytes()
    out = extract_all(rom)
    total_entries = 0
    for name, data in out.items():
        write_json(SCRIPT / name, data, force=args.force)
        n = len(data.get("entries", []))
        total_entries += n
        if n:
            print(f"wrote script/{name}: {n} entries")
        else:
            print(f"wrote script/{name}: {len(data['charsets'])} charsets")
    print(f"total extracted entries: {total_entries}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
