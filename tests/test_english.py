"""The English engine: patches land where they should, and nothing outside the listed places changes."""
import json
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import english  # noqa: E402
import fit  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import lzss  # noqa: E402
import marker  # noqa: E402
import romdiff  # noqa: E402
from extract import snes_to_off  # noqa: E402
from tbl import Table  # noqa: E402

ROM = build.ROM.read_bytes()
ASM = english.ASM.read_text(encoding="utf-8")


@pytest.fixture(scope="module", params=["marker", "english"])
def built(request):
    return english.apply(ROM, marker.texts() if request.param == "marker" else build.script_texts())


@pytest.fixture(scope="module")
def asm_bytes():
    """Offsets the asm writes: whatever differs from the fill after assembling over a blank cart, for two fills."""
    hit = set()
    for fill in (0x00, 0xFF):
        img = english.Image(ROM)
        img.b[:] = bytes([fill]) * english.SIZE
        english.add_code(img)
        hit |= {i for i, b in enumerate(img.b) if b != fill}
    return hit


def remapped(built) -> dict[int, int]:
    """The Remap table as the game reads it: {old block address: new one}."""
    out, at = {}, snes_to_off(english.REMAP_TABLE)
    while built[at:at + 2] != b"\0\0":
        old, old_bank, new, new_bank = struct.unpack_from("<4H", built, at)
        out[old_bank << 16 | old] = new_bank << 16 | new
        at += 8
    return out


def test_operand_patches_keep_their_opcode(built):
    """`org X : op` lines change an operand only: a wrong X would overwrite the middle of another instruction."""
    spots = [int(a, 16) for a in re.findall(r"^org \$(\w{6}) : ", ASM, re.M)]
    assert len(spots) > 30
    for a in spots:
        assert built[snes_to_off(a)] == ROM[snes_to_off(a)], f"{a:06X}"
    for a in (int(a, 16) for a in re.findall(r"^%cmpl\(\$(\w{6})\)", ASM, re.M)):
        assert ROM[snes_to_off(a)] == 0x8F and built[snes_to_off(a)] == 0xCF, f"{a:06X}"


def test_changes_stay_in_known_places(built, asm_bytes):
    """Every changed byte of the original 512 KiB lies in a patch the asm or english.py names."""
    ok = {0x36} | asm_bytes | set(range(len(ROM), english.SIZE))  # Image.put() keeps the new half collision-free
    for _, firsts, banks in english.BLOCKS.values():
        ok |= {snes_to_off(a) + i for a, _ in firsts for i in (0, 1)} | {snes_to_off(a) for a in banks}
    for block in english.BLOCKS:
        ok |= {snes_to_off(int(e["ptr_slot"], 16)) + i for e in english.entries(block) if "ptr_slot" in e for i in (0, 1)}
    for call in (0xA18C01, 0xA2CA01, 0xA18FE4, 0xA19CE9, 0xA29BED, 0xA2A112, 0xA2B80F, 0xA2CF6F, 0xA2D38C, 0xA2DF8C, 0xA2E959):
        ok |= {snes_to_off(call) - 8, snes_to_off(call) - 7, snes_to_off(call) - 3}
    ok |= set(range(snes_to_off(0xA1D87C), snes_to_off(0xA1D89C)))  # hand-name table
    ok |= {snes_to_off(a) for a in (0xA1D515, 0xA1D516, 0xA1D553, 0xA1D554, 0xA1D559, 0xA1D55A)}
    ok |= set(range(*map(snes_to_off, english.PACKS)))
    ok |= {snes_to_off(a) + i for a, size in gfx.RAW.items() for i in range(size)}  # uncompressed pictures
    errors, _ = romdiff.check(ROM, built, ok, [])
    assert not errors


def test_nothing_jumps_into_a_hook():
    """No branch or call of the original lands inside the code a multi-instruction hook replaced."""
    spans = {0xA0AFB6: 4, 0xA096DB: 4, 0xA2E0D9: 6, 0xA2E12D: 6}
    known = {0xA2E0E9, 0xA2E13D,  # tails of the two loops SignPos replaces: dead now
             0xA2E093, 0xA2E11B}  # operand bytes of ldx #$4890 and lda $1450,x, not opcodes
    found = set()
    for hook, size in spans.items():
        bank = hook & 0xFF0000
        base = snes_to_off(bank | 0x8000)
        for pc in range(0x8000, 0xFFFD):
            op, a, b = ROM[base + pc - 0x8000:base + pc - 0x7FFD]
            if op in (0x10, 0x30, 0x50, 0x70, 0x80, 0x90, 0xB0, 0xD0, 0xF0):
                to = pc + 2 + (a ^ 0x80) - 0x80
            elif op in (0x20, 0x4C):
                to = a | b << 8
            else:
                continue
            if hook & 0xFFFF < to < (hook & 0xFFFF) + size:
                found.add(bank | pc)
    assert found == known


def test_no_code_still_points_at_the_moved_text(built):
    old = {int(e["addr"], 16): b"[\xA9\xA2\xA0\xF4]" for block in english.BLOCKS for e in english.entries(block)}
    sets = json.loads((ROOT / "script/bg3_charsets.json").read_text(encoding="utf-8"))["charsets"]
    old |= {int(s["addr"], 16): b"[\xA2\xA0\xF4]" for s in sets.values()}  # not A9: `lda #$01 / sta $xx9D` reads as one
    seen = 0
    for addr, ops in old.items():
        word = re.escape((addr & 0xFFFF).to_bytes(2, "little"))
        for m in (*re.finditer(ops + word, ROM), *re.finditer(re.escape(addr.to_bytes(3, "little")), ROM)):
            seen += 1
            assert built[m.start():m.end()] != m[0], f"{addr:06X} still used at {m.start():05X}"
    assert seen >= 5 + len(sets)


def test_moved_blocks_unpack(built):
    """Both unpackers' tables lead to every new map and picture, and maps change only where text stands."""
    moved = remapped(built)
    pictures = {a: d for a, d in gfx.changes(ROM).items() if a not in gfx.RAW}
    maps = {}
    for s in english.layout():
        if s["map"] != "-":
            maps.setdefault(int(s["map"], 16), []).append(s)
    assert set(moved) == set(pictures) | set(maps)
    packs = built[slice(*map(snes_to_off, english.PACKS))]
    assert not [f"{a:06X}" for a in moved if a.to_bytes(3, "little") in packs]
    for old, new in moved.items():
        was = lzss.decompress(ROM, snes_to_off(old))[0]
        now = lzss.decompress(built, snes_to_off(new))[0]
        if old in pictures:
            assert now == pictures[old], f"{old:06X}"
            continue
        assert len(now) == len(was), f"{old:06X}"
        uses = english.CHARSETS[maps[old][0]["charset"]][2]
        text = {(s["row"] + y, s["col"] + x) for s in maps[old] for y in (0, 1) for x in range(s["cols"])}
        for i in range(0, len(was), 2):
            frame = uses.get((struct.unpack_from("<H", was, i)[0] & 0x3FF) // 4) == "keep"
            if frame and divmod(i // 2, 32) not in text:
                assert now[i:i + 2] == was[i:i + 2], f"{old:06X} cell {i // 2}"


def test_no_japanese_behind_the_text_pointers(built):
    """Read the strings and charset lists the way the game does: from the patched pointers."""
    tbl = Table.load(ROOT / "tbl/jp.tbl")
    japanese = re.compile(r"[\u3041-\u30FF\u4E00-\u9FFF\uFF01-\uFF9F]")
    for block, (_, firsts, banks) in english.BLOCKS.items():
        bank = built[snes_to_off(banks[0])] << 16
        slots = [a for a, _ in firsts] + [int(e["ptr_slot"], 16) for e in english.entries(block) if "ptr_slot" in e]
        for slot in slots:
            at = snes_to_off(bank | int.from_bytes(built[snes_to_off(slot):][:2], "little"))
            text = tbl.decode(built, at, maxlen=0x8000)[0]  # the credits run through all their entries
            assert not japanese.search(text), f"{block} {slot:06X}: {text!r}"
    sets = json.loads((ROOT / "script/bg3_charsets.json").read_text(encoding="utf-8"))["charsets"]
    for name, s in sets.items():
        off = snes_to_off(int(s["callers"][0], 16))
        at = snes_to_off(built[off - 3] << 16 | int.from_bytes(built[off - 8:off - 6], "little"))
        codes = iter(struct.unpack_from("<200H", built, at))
        cells = [c for c in iter(lambda: next(codes), 0xFFFF) if c < 0xFFFD]
        assert len(cells) == english.MAX_CELLS and all(c <= 0x20 or c >= 0x200 for c in cells), name


def test_free_space_was_free():
    assert set(ROM[0x7300:0x7400]) | set(ROM[0x17E00:0x17E40]) == {0xFF}


def test_glyphs_fit_the_renderer():
    """The renderer has 3 columns: 7 px of shift + the letter + its outline; the pen moves at most 2 columns."""
    for c, (adv, px) in font.glyphs().items():
        assert max((x for x, _ in px), default=0) + 1 + 7 < 24 and adv + 7 < 24, c
    assert all(max(x for x, _ in font.glyphs()[d][1]) + 1 <= 7 for d in "0123456789+-"), "digits must fit 8 px"


def test_font_letters_win_over_outlines():
    rows = font.render("AV")
    assert sum(v == 1 for r in rows for v in r) == sum(len(font.glyphs()[c][1]) for c in "AV")


def test_marker_fits_its_boxes():
    limit = fit.boxes()
    texts = marker.texts()
    for block in english.BLOCKS:
        for e in english.entries(block):
            for page in fit.pages(texts[e["id"]]):
                px, lines = limit[e["box"]]
                rows = page.split("\n")
                assert max(map(fit.width, rows)) <= px and len(rows) <= lines, e["id"]


def test_charset_lists_set_their_own_inversion(built):
    """Every list starts with FFFD, as the original's do: a played screen can leave inversion on for the next one."""
    sets = json.loads((ROOT / "script/bg3_charsets.json").read_text(encoding="utf-8"))["charsets"]
    for name, s in sets.items():
        for call in s["callers"]:
            off = snes_to_off(int(call, 16))
            for rom in (ROM, built):
                ptr = rom[off - 3] << 16 | int.from_bytes(rom[off - 8:off - 6], "little")
                assert rom[snes_to_off(ptr):][:2] == b"\xFD\xFF", name


def test_byte_escape_in_text_is_refused():
    with pytest.raises(ValueError, match="select_05"):
        english.apply(ROM, {**marker.texts(), "select_05": "[06]{end}"})


def test_no_english_means_identity():
    assert build.build(ROM) == ROM
