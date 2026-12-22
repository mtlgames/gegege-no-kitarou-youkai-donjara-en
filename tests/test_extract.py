"""Phase 4 extraction roundtrip and coverage tests."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import extract  # noqa: E402
import lzss  # noqa: E402
from tbl import Table  # noqa: E402

ROM = ROOT / "rom/kitarou-donjara.st"
SCRIPT = ROOT / "script"


def _load(name: str) -> dict:
    return json.loads((SCRIPT / name).read_text(encoding="utf-8"))


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_dynamic_2bpp_roundtrip_and_coverage():
    """Every 2bpp dynamic script entry roundtrips byte-exact and covers its range with zero gaps."""
    rom = ROM.read_bytes()
    tbl2 = Table.load(ROOT / "tbl/jp.tbl")
    for fname in ("select.json", "slotb.json", "tourn.json", "credits.json"):
        doc = _load(fname)
        r_start, r_end = int(doc["range"][0], 16), int(doc["range"][1], 16)
        cursor = r_start
        for e in doc["entries"]:
            s, end = int(e["addr"], 16), int(e["end"], 16)
            assert s == cursor, f"{fname}:{e['id']} gap/overlap: {s:06X} != {cursor:06X}"
            raw = rom[extract.snes_to_off(s) : extract.snes_to_off(end)]
            assert extract.encode_2bpp(tbl2, e["jp"]) == raw, f"{fname}:{e['id']} roundtrip failed"
            assert "[00" not in e["jp"] and not any(
                f"[{b:02X}]" in e["jp"] for b in range(256)
            ), f"{fname}:{e['id']} contains unmapped escape: {e['jp']!r}"
            if "ptr_slot" in e:
                slot_off = extract.snes_to_off(int(e["ptr_slot"], 16))
                got_ptr = struct.unpack_from("<H", rom, slot_off)[0]
                assert got_ptr == (s & 0xFFFF), f"{fname}:{e['id']} ptr slot mismatch"
            cursor = end
        assert cursor == r_end, f"{fname} end mismatch: {cursor:06X} != {r_end:06X}"


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_1bpp_roundtrip_and_coverage():
    """1bpp BIOS-font entries ($A1:D89C yaku table and $A1:F4A5 dice prompt) roundtrip byte-exact."""
    rom = ROM.read_bytes()
    tbl1 = Table.load(ROOT / "tbl/jp_1bpp.tbl")
    for fname in ("yaku.json", "dice_prompt.json"):
        doc = _load(fname)
        r_start, r_end = int(doc["range"][0], 16), int(doc["range"][1], 16)
        cursor = r_start
        for e in doc["entries"]:
            s, end = int(e["addr"], 16), int(e["end"], 16)
            assert s == cursor, f"{fname}:{e['id']} gap/overlap: {s:06X} != {cursor:06X}"
            raw = rom[extract.snes_to_off(s) : extract.snes_to_off(end)]
            assert extract.encode_1bpp(tbl1, e["jp"]) == raw, f"{fname}:{e['id']} roundtrip failed"
            assert "[" not in e["jp"], f"{fname}:{e['id']} contains unmapped escape: {e['jp']!r}"
            cursor = end
        assert cursor == r_end
    yaku_doc = _load("yaku.json")
    term_off = extract.snes_to_off(int(yaku_doc["terminator"], 16))
    assert struct.unpack_from("<H", rom, term_off)[0] == 0xFFFF


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_bg3_charsets_and_tilemaps_roundtrip():
    """All 10 pre-baked BG3 charsets and all 13 LZSS BG3 tilemaps roundtrip byte-exact."""
    rom = ROM.read_bytes()
    cs_doc = _load("bg3_charsets.json")
    assert len(cs_doc["charsets"]) == 10
    glyph_by_cs: dict[str, list[str]] = {}
    for name, info in cs_doc["charsets"].items():
        s, e = int(info["addr"], 16), int(info["end"], 16)
        raw = rom[extract.snes_to_off(s) : extract.snes_to_off(e)]
        assert extract.encode_charset(info["ops"]) == raw, f"charset {name} roundtrip failed"
        glyph_by_cs[name] = [op["ch"] for op in info["ops"] if op["op"] == "glyph"]

    # Donjara A1 and A2 charset copies must remain identical.
    assert glyph_by_cs["donjara_a1"] == glyph_by_cs["donjara_a2"]

    ui_doc = _load("ui_bg3.json")
    assert len(ui_doc["entries"]) == 54
    dec_cache: dict[int, bytes] = {}
    for entry in ui_doc["entries"]:
        cs = glyph_by_cs[entry["charset"]]
        assert "".join(cs[i] for i in entry["indices"]) == entry["jp"], f"{entry['id']} index/jp mismatch"
        if entry["id"].startswith("bg3_charsel_code_"):
            assert entry["jp"] == " さあゲームをはじめよう "
            # Verify $A1:9031 loads tile base $2058 and loops $34 bytes (13 glyphs * 4).
            code_off = extract.snes_to_off(0xA19031)
            assert rom[code_off : code_off + 5] == bytes.fromhex("C2 30 A9 58 20")
            assert rom[code_off + 0x20 : code_off + 0x23] == bytes.fromhex("E0 34 00")
            continue
        assert entry["jp"] == entry["notes"].split(" (")[0], f"{entry['id']} jp != verified note"
        lz_addr = int(entry["addr"], 16)
        if lz_addr not in dec_cache:
            dec_cache[lz_addr], _ = lzss.decompress(rom, extract.snes_to_off(lz_addr))
        dec = dec_cache[lz_addr]
        r, c0, pal = entry["row"], entry["col"], entry["pal"]
        attr = pal << 10
        for k, gi in enumerate(entry["indices"]):
            t = gi * 4
            c = c0 + k * 2
            got = (
                struct.unpack_from("<H", dec, (r * 32 + c) * 2)[0],
                struct.unpack_from("<H", dec, (r * 32 + c + 1) * 2)[0],
                struct.unpack_from("<H", dec, ((r + 1) * 32 + c) * 2)[0],
                struct.unpack_from("<H", dec, ((r + 1) * 32 + c + 1) * 2)[0],
            )
            # Priority bit 0x2000 is set on all BG3 text tilemaps.
            exp = tuple((0x2000 | attr | (t + d)) for d in range(4))
            assert got == exp, f"{entry['id']}[{k}] tilemap mismatch: {got} != {exp}"


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_extract_matches_rom_deterministically():
    """Re-running extract_all(rom) in memory matches every committed script/*.json file."""
    rom = ROM.read_bytes()
    fresh = extract.extract_all(rom)
    for fname, expected in fresh.items():
        got = _load(fname)
        # Ignore any future English translations if they get filled in Phase 6.
        if "entries" in expected:
            for e in got["entries"]:
                e["en"] = ""
        assert got == expected, f"script/{fname} out of sync with tools/extract.py"


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_no_jp_script_unmapped_in_tbl():
    """Every extracted script line is accepted by Table.encode with zero unknown bytes."""
    tbl2 = Table.load(ROOT / "tbl/jp.tbl")
    tbl1 = Table.load(ROOT / "tbl/jp_1bpp.tbl")
    for fname in ("select.json", "slotb.json", "tourn.json", "credits.json"):
        for e in _load(fname)["entries"]:
            assert extract.encode_2bpp(tbl2, e["jp"])
    for fname in ("yaku.json", "dice_prompt.json"):
        for e in _load(fname)["entries"]:
            assert extract.encode_1bpp(tbl1, e["jp"])
