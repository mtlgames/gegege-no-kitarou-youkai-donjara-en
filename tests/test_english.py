"""The English engine: patches land where they should, and nothing outside the listed places changes."""
import json
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import batches  # noqa: E402
import build  # noqa: E402
import english  # noqa: E402
import fit  # noqa: E402
import font  # noqa: E402
import gfx  # noqa: E402
import lzss  # noqa: E402
import marker  # noqa: E402
import romdiff  # noqa: E402
from extract import off_to_snes, snes_to_off  # noqa: E402
from tbl import Table  # noqa: E402

if not build.ROM.is_file():
    pytest.skip("needs rom/kitarou-donjara.st", allow_module_level=True)
ROM = build.ROM.read_bytes()
ASM = english.ASM.read_text(encoding="utf-8")


@pytest.fixture(scope="module", params=["marker", "english"])
def made(request):
    return english.apply(ROM, marker.texts() if request.param == "marker" else build.script_texts())


@pytest.fixture(scope="module")
def built(made):
    return made[0]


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


def test_every_changed_byte_is_a_logged_write(made):
    """Each write found the original bytes it expected, none overlaps or was overwritten, and nothing else changed."""
    errors, _ = romdiff.check(ROM, made[0], [], made[1])
    assert not errors


def test_a_write_against_other_bytes_is_refused():
    img = english.Image(ROM)
    with pytest.raises(ValueError, match="A0A449"):
        img.write(0xA0A449, b"\0\0\0", b"\x20\x5F\xA4", "wrong address or revision")
    img.write(0xA0A449, b"\0\0\0", b"\x20\x5E\xA4", "right")
    with pytest.raises(ValueError, match="A0A44A"):
        img.write(0xA0A44A, b"\1", b"\x5E", "overlap")


def test_free_space_overflow_is_refused():
    img = english.Image(ROM)
    assert img.put(0xB5FFFC, b"1234", "ends on the bank end") == 0xB68000
    for addr in (0xB5FFFD, 0xBFFFFD, 0xC08000, 0xB60000, 0xAFFF00):
        with pytest.raises(ValueError, match="leaves its bank or the cart"):
            img.put(addr, b"1234", "test")
    assert len(img.b) == english.SIZE


def test_nothing_jumps_into_a_hook():
    """No branch, jump or call of the original lands inside the code a multi-byte hook replaced."""
    spans = {0xA0A449: 3, 0xA0AFB6: 4, 0xA096DB: 4, 0xA1D515: 0x3D, 0xA1DB17: 4, 0xA2E0D9: 6, 0xA2E12D: 6}
    known = {0xA2E0E9, 0xA2E13D,  # tails of the two loops SignPos replaces: dead now
             0xA2E093, 0xA2E11B, 0xA1D578}  # operands of ldx #$4890, lda $1450,x and sep #$30, not opcodes
    found = set()
    for off in range(len(ROM) - 3):
        pc, (op, a, b, c) = off_to_snes(off), ROM[off:off + 4]
        if op in (0x10, 0x30, 0x50, 0x70, 0x80, 0x90, 0xB0, 0xD0, 0xF0):
            to = pc + 2 + (a ^ 0x80) - 0x80
        elif op == 0x82:  # brl
            to = pc & 0xFF0000 | pc + 3 + (a | b << 8) & 0xFFFF
        elif op in (0x20, 0x4C):
            to = pc & 0xFF0000 | a | b << 8
        elif op in (0x22, 0x5C):  # jsl, jml; the cart answers at $20-$2F too
            to = a | b << 8 | (c | 0x80) << 16
        else:
            continue
        found |= {pc for hook, size in spans.items() if hook < to < hook + size}
    skipped = {pc for pc in found if 0xA1D515 <= pc < 0xA1D552}  # inside the hand-name loop, which never runs now
    assert found - skipped == known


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
        [bank] = {built[snes_to_off(a)] << 16 for a in banks}  # every bank byte names the same bank
        slots = [a for a, _ in firsts] + [int(e["ptr_slot"], 16) for e in english.entries(block) if "ptr_slot" in e]
        for slot in slots:
            at = snes_to_off(bank | int.from_bytes(built[snes_to_off(slot):][:2], "little"))
            text = tbl.decode(built, at, maxlen=0x8000)[0]  # the credits run through all their entries
            assert not japanese.search(text), f"{block} {slot:06X}: {text!r}"
    sets = json.loads((ROOT / "script/bg3_charsets.json").read_text(encoding="utf-8"))["charsets"]
    for name, call in ((n, c) for n, s in sets.items() for c in s["callers"]):
        off = snes_to_off(int(call, 16))
        at = snes_to_off(built[off - 3] << 16 | int.from_bytes(built[off - 8:off - 6], "little"))
        codes = iter(struct.unpack_from("<200H", built, at))
        cells = [c for c in iter(lambda: next(codes), 0xFFFF) if c < 0xFFFD]
        assert len(cells) == english.MAX_CELLS and all(c <= 0x20 or c >= 0x200 for c in cells), f"{name} {call}"


def test_hand_names_come_from_our_cells(built):
    """The kanji loop is skipped, the upload reads our cells, and each of the 8 table rows stays inside them."""
    assert built[snes_to_off(0xA1D515):][:2] == b"\x80\x3B"  # bra $D552
    reads = [off_to_snes(m.start()) for m in re.finditer(re.escape(b"\x9C\xD8"), ROM)]
    assert reads and all(0xA1D515 < a < 0xA1D552 for a in reads), "the kanji list is used outside the skipped loop"
    lo, bank = (int.from_bytes(built[snes_to_off(a):][:2], "little") for a in (0xA1D553, 0xA1D559))
    cells = built[snes_to_off(bank << 16 | lo):][:english.YAKU_CELLS * 64]
    rows = struct.unpack_from("<16H", built, snes_to_off(0xA1D87C))
    at = 0
    for first, n in zip(rows[::2], rows[1::2]):
        assert first == at and n and set(cells[first * 64:(first + n) * 64]) != {0xFF}
        at += n
    assert at <= english.YAKU_CELLS and set(cells[at * 64:]) <= {0xFF}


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


def test_a_wide_blank_closes_the_open_column():
    """TextChar.original moves on to the next whole column after a letter, even when the letter ends on one."""
    assert font.width("i") < 8 and font.width("rr") == 8
    assert fit.width("\u3000\u3000") == 33 and fit.width("i\u3000") == 25 and fit.width("rr\u3000") == 33


def test_unusable_characters_are_refused():
    assert not any(map(batches.encodable, "\\~{}")) and all(map(batches.encodable, "Az09!?'\u3000"))
    yaku = next(e for e in english.entries("yaku"))
    assert any("blank" in p for p in fit.entry_problems(yaku, "A\u3000B"))


def test_byte_escape_in_text_is_refused():
    with pytest.raises(ValueError, match="select_05"):
        english.apply(ROM, {**marker.texts(), "select_05": "[06]{end}"})


def test_no_english_means_identity():
    assert build.build(ROM) == ROM
