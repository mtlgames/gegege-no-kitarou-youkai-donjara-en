"""Phase 3 identity build and $A0:96DB LZSS+RLE codec roundtrip tests."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import lzss  # noqa: E402

ROM = ROOT / "rom/kitarou-donjara.st"
SHA1_FILE = ROOT / "rom.sha1"


def _expected_sha1() -> str:
    for line in SHA1_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line.split()[0].lower()
    raise ValueError("no hash found in rom.sha1")


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_identity_build(tmp_path: Path):
    """Unpack then repack with no edits -> byte-identical to original dump."""
    orig = ROM.read_bytes()
    built = build.build(orig)
    out = tmp_path / "donjara_en.st"
    out.write_bytes(built)
    assert out.read_bytes() == orig
    assert hashlib.sha1(built).hexdigest() == _expected_sha1()


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_lzss_roundtrip_all():
    """Every verified $A0:96DB block unpacks cleanly and roundtrips through compress/decompress."""
    orig = ROM.read_bytes()
    count, tot_orig, tot_new = lzss.verify_all(orig)
    assert count == len(lzss.BLOCKS) == 63
    assert tot_new <= tot_orig


@pytest.mark.skipif(not ROM.is_file(), reason="no dump")
def test_lzss_edits_repack():
    """Repacking an edited (same-content) LZSS block fits its slot and decodes identically."""
    orig = ROM.read_bytes()
    start, end, exp_len = 0x30000, 0x31D48, 0x3000  # $A6:8000 game-select film cards
    raw, got_end = lzss.decompress(orig, start)
    assert got_end == end and len(raw) == exp_len
    rebuilt = build.build(orig, lzss_edits={start: raw})
    assert len(rebuilt) == len(orig)
    raw2, _ = lzss.decompress(rebuilt, start)
    assert raw2 == raw
    # Bytes outside the edited block must be untouched.
    assert rebuilt[:start] == orig[:start]
    assert rebuilt[end:] == orig[end:]


def test_lzss_edge_cases():
    """Synthetic edge cases: empty, short RLE, long RLE, overlapping match, src=0 guard."""
    cases = [
        b"",
        b"\x00" * 2,
        b"\xAA\xBB" * 16,
        b"\x00" * 36,  # triggers short RLE (18 per pass)
        b"\x00" * 600,  # triggers long RLE (300 per pass)
        bytes(range(256)) * 20,  # wraps 4 KiB ring buffer (5120B -> 2560B/pass, wait >4096)
        (bytes(range(256)) * 40),  # 5120B per pass -> wraps ring buffer completely
    ]
    for data in cases:
        comp = lzss.compress(data)
        dec, end = lzss.decompress(comp, 0)
        assert dec == data
        assert end == len(comp)


def test_lzss_avoids_a096db_wrap_bug():
    """Compressor must never emit an LZ copy leaving wp == 0x1000 ($A0:9863/$98DB bug)."""
    import struct

    data = bytes(range(256)) * 40  # 5120B per pass; crosses wp=0x1000
    comp = lzss.compress(data)
    pos = 0
    ring = bytearray(0x1000)
    wp = 1
    for _ in range(2):
        flags = struct.unpack_from("<H", comp, pos)[0]
        pos += 2
        bl = 16
        while True:
            if bl == 0:
                flags = struct.unpack_from("<H", comp, pos)[0]
                pos += 2
                bl = 16
            bit = (flags >> 15) & 1
            flags = (flags << 1) & 0xFFFF
            bl -= 1
            if bit:
                ring[wp] = comp[pos]
                pos += 1
                wp = (wp + 1) & 0xFFF
            else:
                cmd = struct.unpack_from("<H", comp, pos)[0]
                pos += 2
                if (cmd >> 2) == 0:
                    if cmd == 0:
                        break
                    pos += 2 if (cmd & 2) == 0 else 3
                else:
                    src = cmd >> 4
                    cnt = (cmd & 0xF) + 2
                    assert wp + cnt != 0x1000, f"hit $A0:9863/$98DB bug: wp={wp:03X} cnt={cnt}"
                    assert not (0 < ((src - wp) & 0xFFF) < cnt), f"hit $A0:97B4 forward overlap: wp={wp:03X} src={src:03X} cnt={cnt}"
                    for _ in range(cnt):
                        ring[wp] = ring[src]
                        src = (src + 1) & 0xFFF
                        wp = (wp + 1) & 0xFFF