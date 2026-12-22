"""build.py: rom/kitarou-donjara.st + this repo -> build/donjara_en.st.

Phase 3 identity build: unpacks the ROM into header, LZSS blocks, and raw gaps/data,
then repacks with no edits to produce a byte-identical output.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import check_rom
import lzss

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom/kitarou-donjara.st"
OUT = ROOT / "build/donjara_en.st"
CART_MAGIC = b"BANDAI SFC-ADX"
CART_SIZE = 0x80000  # 512 KiB


def unpack(rom: bytes) -> dict:
    """Split ROM into validated segments (LZSS block raw data + exact surrounding slices)."""
    if len(rom) != CART_SIZE:
        raise ValueError(f"expected {CART_SIZE} bytes, got {len(rom)}")
    if rom[: len(CART_MAGIC)] != CART_MAGIC:
        raise ValueError(f"unexpected cart magic: {rom[: len(CART_MAGIC)]!r}")

    segments: list[tuple[str, int, int, bytes]] = []
    pos = 0
    for start, end, exp_len in lzss.BLOCKS:
        if start > pos:
            segments.append(("raw", pos, start, rom[pos:start]))
        dec, got_end = lzss.decompress(rom, start)
        if got_end != end or len(dec) != exp_len:
            raise ValueError(f"LZSS block 0x{start:05X} mismatch: end=0x{got_end:05X}/0x{end:05X}, len=0x{len(dec):X}/0x{exp_len:X}")
        segments.append(("lzss", start, end, rom[start:end]))
        pos = end
    if pos < len(rom):
        segments.append(("raw", pos, len(rom), rom[pos:]))
    return {"segments": segments}


def repack(image: dict, *, lzss_edits: dict[int, bytes] | None = None) -> bytes:
    """Repack segments back into a full ROM image.

    Unedited LZSS blocks keep their original compressed bytes so the identity
    build is bit-for-bit identical. Edited blocks are recompressed with lzss.compress
    and must fit within their original slot unless relocated separately.
    """
    edits = lzss_edits or {}
    out = bytearray()
    for kind, start, end, payload in image["segments"]:
        if kind == "lzss" and start in edits:
            comp = lzss.compress(edits[start])
            slot = end - start
            if len(comp) > slot:
                raise ValueError(f"edited LZSS block 0x{start:05X} overflows slot: {len(comp)} > {slot}")
            out.extend(comp)
            if len(comp) < slot:
                out.extend(b"\xFF" * (slot - len(comp)))
        else:
            out.extend(payload)
    if len(out) != CART_SIZE:
        raise ValueError(f"repacked size {len(out)} != {CART_SIZE}")
    return bytes(out)


def build(rom: bytes, *, lzss_edits: dict[int, bytes] | None = None) -> bytes:
    image = unpack(rom)
    return repack(image, lzss_edits=lzss_edits)


if __name__ == "__main__":
    check_rom.check()
    orig = ROM.read_bytes()
    built = build(orig)
    OUT.parent.mkdir(exist_ok=True)
    OUT.unlink(missing_ok=True)  # a failed build must not leave a stale ROM
    OUT.write_bytes(built)
    sha = hashlib.sha1(built).hexdigest()
    ident = "identical" if built == orig else f"differs ({sum(a != b for a, b in zip(orig, built))} B)"
    print(f"built {OUT.relative_to(ROOT).as_posix()} ({len(built)} B, sha1={sha}, {ident})")