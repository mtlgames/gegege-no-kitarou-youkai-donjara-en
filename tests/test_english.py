"""The English engine: patches land where they should, and nothing outside the listed places changes."""
import json
import re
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
import marker  # noqa: E402
from extract import snes_to_off  # noqa: E402

ROM = build.ROM.read_bytes()
ASM = english.ASM.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def built():
    return english.apply(ROM, marker.texts())


def test_operand_patches_keep_their_opcode(built):
    """`org X : op` lines change an operand only: a wrong X would overwrite the middle of another instruction."""
    spots = [int(a, 16) for a in re.findall(r"^org \$(\w{6}) : ", ASM, re.M)]
    assert len(spots) > 30
    for a in spots:
        assert built[snes_to_off(a)] == ROM[snes_to_off(a)], f"{a:06X}"
    for a in (int(a, 16) for a in re.findall(r"^%cmpl\(\$(\w{6})\)", ASM, re.M)):
        assert ROM[snes_to_off(a)] == 0x8F and built[snes_to_off(a)] == 0xCF, f"{a:06X}"


def test_changes_stay_in_known_places(built):
    """Every changed byte of the original 512 KiB lies in a patch the asm or english.py names."""
    ok = {0x36}
    for a in re.findall(r"^\s*org \$(\w{6})", ASM, re.M):
        ok |= set(range(snes_to_off(int(a, 16)), snes_to_off(int(a, 16)) + 8))
    ok |= {snes_to_off(int(a, 16)) for a in re.findall(r"^%cmpl\(\$(\w{6})\)", ASM, re.M)}
    ok |= set(range(0x7300, 0x7400)) | set(range(0x17E00, 0x17E40))  # new code in free tails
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
    changed = {i for i in range(len(ROM)) if ROM[i] != built[i]}
    assert not {f"{i:05X}" for i in changed - ok}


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
