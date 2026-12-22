"""Sufami Turbo Gegege no Kitarou: Youkai Donjara LZSS+RLE codec ($A0:96DB).

Two-pass planar-interleaved LZSS + RLE with a 4 KiB ring buffer (wp starts at 1).
Pass 0 encodes even bytes (out[0::2]), pass 1 encodes odd bytes (out[1::2]).
`wp` and ring contents persist across passes.
"""
from __future__ import annotations

import struct

RING_SIZE = 0x1000
RING_MASK = RING_SIZE - 1
MAX_LZ_LEN = 17
MIN_LZ_LEN = 2
MIN_RLE_LEN = 0x12  # 18
MAX_SHORT_RLE_LEN = 0x111  # 273
MAX_LONG_RLE_LEN = 0xFFFF


def decompress(data: bytes, start: int, limit: int = 0x20000) -> tuple[bytes, int]:
    """Exact port of $A0:96DB. Returns (decompressed_bytes, end_offset)."""
    pos = start
    ring = bytearray(RING_SIZE)
    wp = 1
    passes = [bytearray(), bytearray()]

    for p in range(2):
        if pos + 2 > len(data):
            raise ValueError(f"EOF reading initial flags at 0x{pos:X} (pass {p})")
        flags = struct.unpack_from("<H", data, pos)[0]
        pos += 2
        bits_left = 16
        out_p = passes[p]
        while True:
            if bits_left == 0:
                if pos + 2 > len(data):
                    raise ValueError(f"EOF reading flags at 0x{pos:X} (pass {p})")
                flags = struct.unpack_from("<H", data, pos)[0]
                pos += 2
                bits_left = 16
            bit = (flags >> 15) & 1
            flags = (flags << 1) & 0xFFFF
            bits_left -= 1

            if bit:
                if pos >= len(data):
                    raise ValueError(f"EOF reading literal at 0x{pos:X} (pass {p})")
                b = data[pos]
                pos += 1
                ring[wp] = b
                wp = (wp + 1) & RING_MASK
                out_p.append(b)
            else:
                if pos + 2 > len(data):
                    raise ValueError(f"EOF reading command at 0x{pos:X} (pass {p})")
                cmd = struct.unpack_from("<H", data, pos)[0]
                pos += 2
                if (cmd >> 2) == 0:
                    if cmd == 0:
                        break
                    if (cmd & 2) == 0:
                        if pos + 2 > len(data):
                            raise ValueError(f"EOF reading short RLE at 0x{pos:X} (pass {p})")
                        n = data[pos] + MIN_RLE_LEN
                        val = data[pos + 1]
                        pos += 2
                    else:
                        if pos + 3 > len(data):
                            raise ValueError(f"EOF reading long RLE at 0x{pos:X} (pass {p})")
                        n = struct.unpack_from("<H", data, pos)[0]
                        if n == 0:
                            raise ValueError(f"long RLE count=0 at 0x{pos:X} (pass {p})")
                        val = data[pos + 2]
                        pos += 3
                    out_p.extend([val] * n)
                else:
                    src = cmd >> 4
                    cnt = (cmd & 0xF) + MIN_LZ_LEN
                    for _ in range(cnt):
                        b = ring[src]
                        src = (src + 1) & RING_MASK
                        ring[wp] = b
                        wp = (wp + 1) & RING_MASK
                        out_p.append(b)
            if len(out_p) > limit:
                raise ValueError(f"pass {p} exceeded limit {limit}")

    if len(passes[0]) != len(passes[1]):
        raise ValueError(f"pass length mismatch: {len(passes[0])} vs {len(passes[1])}")
    out = bytearray(len(passes[0]) * 2)
    out[0::2] = passes[0]
    out[1::2] = passes[1]
    return bytes(out), pos


def _count_run(buf: bytes, i: int) -> int:
    b = buf[i]
    j = i + 1
    n = len(buf)
    while j < n and buf[j] == b:
        j += 1
    return j - i


def _find_match(ring: bytearray, wp: int, filled: int, buf: bytes, i: int, ring_bytes: bytes | None = None) -> tuple[int, int]:
    """Find best match (src, length) in ring[1..filled] for buf[i:]."""
    rem = len(buf) - i
    if rem < MIN_LZ_LEN:
        return 0, 0
    max_len = min(MAX_LZ_LEN, rem)
    best_src = 0
    best_len = 0

    # Check overlapping self-run first (src = wp - 1) if filled > 1
    prev_src = (wp - 1) & RING_MASK
    if filled > 1 and ring[prev_src] == buf[i]:
        run = 1
        while run < max_len and buf[i + run] == buf[i]:
            run += 1
        if run >= MIN_LZ_LEN:
            best_src = prev_src
            best_len = run
            if best_len == max_len:
                return best_src, best_len

    # Fast search in non-wrapped history using bytes.find from earliest position
    # For positions in 1..min(filled, RING_SIZE-1), check exact (non-wrapping) matches
    b0 = buf[i]
    b1 = buf[i + 1]
    pair = buf[i : i + 2]
    # Search order: earliest ring index (1..filled)
    limit = filled
    if limit >= RING_SIZE:
        limit = RING_SIZE - 1
    if best_len < max_len:
        # Build a search buffer for fast find (ring up to limit + wrap)
        # Only non-overlapping or overlapping near wp
        search_end = limit
        pos = 1
        if ring_bytes is not None:
            while pos <= search_end:
                hit = ring_bytes.find(pair, pos, search_end + 1)
                if hit < 0:
                    break
                # Extend match byte-by-byte with ring wrap and self-overlap
                s = (hit + 2) & RING_MASK
                m = 2
                while m < max_len:
                    # If s hits wp..wp+m-1, read from buf[i + (s - wp)]
                    if (s - wp) & RING_MASK < m:
                        rb = buf[i + ((s - wp) & RING_MASK)]
                    else:
                        rb = ring[s]
                    if rb != buf[i + m]:
                        break
                    s = (s + 1) & RING_MASK
                    m += 1
                if m > best_len:
                    best_len = m
                    best_src = hit
                    if best_len == max_len:
                        return best_src, best_len
                pos = hit + 1
    return best_src, best_len


def compress(raw: bytes, *, self_run_first: bool = True, lazy_rle: bool = True) -> bytes:
    """Compress raw bytes in $A0:96DB format (must have even length)."""
    if len(raw) & 1:
        raise ValueError(f"input length must be even, got {len(raw)}")
    passes = (raw[0::2], raw[1::2])
    ring = bytearray(RING_SIZE)
    wp = 1
    filled = 1  # ring[1..filled-1] written when not wrapped; once wrapped, filled = RING_SIZE
    wrapped = False
    out = bytearray()

    for p in range(2):
        buf = passes[p]
        n = len(buf)
        i = 0
        flag_pos = len(out)
        out.extend(b"\x00\x00")
        flags = 0
        bits = 0

        def emit_bit(bit: int) -> None:
            nonlocal flag_pos, flags, bits
            if bits == 16:
                struct.pack_into("<H", out, flag_pos, flags)
                flag_pos = len(out)
                out.extend(b"\x00\x00")
                flags = 0
                bits = 0
            flags = (flags << 1) | (bit & 1)
            bits += 1

        while i < n:
            run = _count_run(buf, i)
            if run >= MIN_RLE_LEN:
                # Short or long RLE (does NOT touch ring!)
                if run <= MAX_SHORT_RLE_LEN:
                    emit_bit(0)
                    out.extend(struct.pack("<HBB", 1, run - MIN_RLE_LEN, buf[i]))
                    i += run
                    continue
                chunk = min(run, MAX_LONG_RLE_LEN)
                emit_bit(0)
                out.extend(struct.pack("<HHB", 2, chunk, buf[i]))
                i += chunk
                continue

            # Search ring for LZ match
            ring_len = RING_SIZE if wrapped else filled
            prev_src = (wp - 1) & RING_MASK
            best_src = 0
            best_len = 0

            if self_run_first and (wrapped or wp > 1) and ring[prev_src] == buf[i]:
                sr = min(run, MAX_LZ_LEN)
                if sr >= MIN_LZ_LEN and not (prev_src == 0 and sr < 6):
                    best_src = prev_src
                    best_len = sr

            if best_len < min(MAX_LZ_LEN, n - i) and (wrapped or wp > 2):
                # Use bytes snapshot once for fast find
                max_len = min(MAX_LZ_LEN, n - i)
                # Search 1..ring_len-1 (wrapping index 0 only if wrapped)
                rb = bytes(ring)
                pair = buf[i : i + 2]
                pos = 0 if wrapped else 1
                end_pos = RING_SIZE - 1 if wrapped else ring_len - 1
                # Limit find to positions where both hit and hit+1 are already initialized in ring
                while pos <= end_pos:
                    hit = rb.find(pair, pos, end_pos + 1)
                    if hit < 0 or hit > end_pos:
                        break
                    if hit == 0 and not wrapped:
                        pos = 1
                        continue
                    # Verify both bytes with exact ring-update semantics (handles hit == wp-1 and wrap at 0xFFF)
                    m = 0
                    s = hit
                    while m < max_len:
                        d = (s - wp) & RING_MASK
                        if d < m:
                            ch = buf[i + d]
                        else:
                            ch = ring[s]
                        if ch != buf[i + m]:
                            break
                        s = (s + 1) & RING_MASK
                        m += 1
                    # (cmd >> 2) == 0 is reserved for END (0), short RLE (1), and long RLE (2/3)
                    if hit == 0 and m < 6:
                        pos = hit + 1
                        continue
                    # Work around $A0:96DB two-step copy: it copies ring[src..] -> ring[wp..]
                    # FIRST ($97B4), then copies ring[src..] -> dest ($97B9). If wp < src < wp + m,
                    # the first copy overwrites ring[src..] before the second copy reads it.
                    if 0 < ((hit - wp) & RING_MASK) < m:
                        m = (hit - wp) & RING_MASK
                        if m < MIN_LZ_LEN or (hit == 0 and m < 6):
                            pos = hit + 1
                            continue
                    if m > best_len and m >= MIN_LZ_LEN:
                        best_len = m
                        best_src = hit
                        if best_len == max_len:
                            break
                    pos = hit + 1

            # Lazy RLE lookahead: if the next byte starts an RLE run (>=18), a
            # 1-byte literal + RLE is smaller than (or ties) a 2-byte LZ + RLE.
            if lazy_rle and best_len >= MIN_LZ_LEN and i + 1 < n:
                r_next = _count_run(buf, i + 1)
                if r_next >= MIN_RLE_LEN and (r_next - (best_len - 1) >= MIN_RLE_LEN or best_len < 17):
                    best_len = 0

            # Work around a bug in the game's $A0:96DB decompressor ($9863/$98DB):
            # when an LZ copy leaves wp == 0x1000 ($3000), `AND #$2FFF; DEC A; BMI`
            # yields $1FFF (positive) and `AND #$000F` copies 16 stale bytes from
            # $7E:3000..$300F into ring[0..15]. Shorten by 1 (or fall back to LIT).
            if best_len >= MIN_LZ_LEN and wp + best_len == RING_SIZE:
                best_len -= 1
                if best_len < MIN_LZ_LEN or (best_src == 0 and best_len < 6):
                    best_len = 0

            if best_len >= MIN_LZ_LEN:
                emit_bit(0)
                cmd = (best_src << 4) | (best_len - MIN_LZ_LEN)
                out.extend(struct.pack("<H", cmd))
                # Update ring
                s = best_src
                for _ in range(best_len):
                    b = ring[s]
                    s = (s + 1) & RING_MASK
                    ring[wp] = b
                    wp = (wp + 1) & RING_MASK
                    if wp == 0:
                        wrapped = True
                if not wrapped:
                    filled = wp
                i += best_len
            else:
                b = buf[i]
                emit_bit(1)
                out.append(b)
                ring[wp] = b
                wp = (wp + 1) & RING_MASK
                if wp == 0:
                    wrapped = True
                if not wrapped:
                    filled = wp
                i += 1

        # End-of-pass marker: bit 0, cmd 0
        emit_bit(0)
        out.extend(b"\x00\x00")
        # Flush final flag word left-aligned (remaining low bits = 0)
        flags <<= (16 - bits)
        struct.pack_into("<H", out, flag_pos, flags)

    return bytes(out)


# Verified $A0:96DB blocks: (start_off, end_off, decompressed_len).
# All 63 are non-overlapping, bank-contained, and multiples of 0x20 (SNES tile size).
BLOCKS: tuple[tuple[int, int, int], ...] = (
    (0x0307F, 0x0330E, 0x2000),
    (0x0332E, 0x03654, 0x1000),
    (0x03654, 0x04330, 0x1400),
    (0x04370, 0x04753, 0x1000),
    (0x04773, 0x04A98, 0x0800),
    (0x04C62, 0x04D1C, 0x0800),
    (0x04D1C, 0x04DC9, 0x0800),
    (0x04DC9, 0x04E7D, 0x0800),
    (0x04E7D, 0x04F2D, 0x0800),
    (0x04F2D, 0x04FD0, 0x0800),
    (0x0506D, 0x053FD, 0x0800),
    (0x0541D, 0x058C5, 0x0800),
    (0x058E5, 0x05DF5, 0x0800),
    (0x18091, 0x19AD9, 0x3020),
    (0x244A0, 0x255E7, 0x3800),
    (0x25627, 0x267AE, 0x3000),
    (0x267EE, 0x270FE, 0x3000),
    (0x28000, 0x29132, 0x3000),
    (0x29172, 0x2A3F7, 0x3000),
    (0x2A437, 0x2B4BF, 0x3000),
    (0x2B4FF, 0x2D1A2, 0x3000),
    (0x2D1E2, 0x2E41A, 0x3000),
    (0x30000, 0x31D48, 0x3000),
    (0x31DA8, 0x32109, 0x08C0),
    (0x32109, 0x321F5, 0x0800),
    (0x321F5, 0x322F6, 0x0800),
    (0x32356, 0x3270E, 0x1000),
    (0x329EE, 0x32B17, 0x0800),
    (0x32B17, 0x32EF5, 0x1000),
    (0x32F55, 0x33D52, 0x2000),
    (0x33D52, 0x3519F, 0x3000),
    (0x351DF, 0x3531C, 0x0800),
    (0x3531C, 0x353E8, 0x0800),
    (0x353E8, 0x35582, 0x0800),
    (0x35582, 0x35CC5, 0x1000),
    (0x35E4D, 0x37062, 0x2000),
    (0x370A2, 0x37272, 0x0800),
    (0x38000, 0x39201, 0x2000),
    (0x39201, 0x39CC9, 0x2000),
    (0x39CC9, 0x3ACF2, 0x2000),
    (0x3ACF2, 0x3AE71, 0x0400),
    (0x3AE71, 0x3AF98, 0x0800),
    (0x3BCBA, 0x3BD05, 0x0140),
    (0x3BD05, 0x3C339, 0x2000),
    (0x3C339, 0x3C3BF, 0x0200),
    (0x3C3BF, 0x3C4C5, 0x0800),
    (0x3C4C5, 0x3C50B, 0x0200),
    (0x3C50B, 0x3C5C8, 0x0800),
    (0x3C5C8, 0x3C960, 0x1000),
    (0x3D7C6, 0x3E62B, 0x1A60),
    (0x3E6AB, 0x3EDEF, 0x1800),
    (0x3EE8F, 0x3F09F, 0x0A00),
    (0x3F09F, 0x3F61A, 0x2000),
    (0x40000, 0x40938, 0x2000),
    (0x40938, 0x40AAD, 0x0400),
    (0x40AAD, 0x40D83, 0x0800),
    (0x40D83, 0x40E43, 0x0400),
    (0x40E43, 0x40EEC, 0x0700),
    (0x40EEC, 0x41793, 0x1000),
    (0x41793, 0x4181E, 0x0400),
    (0x4181E, 0x41909, 0x0800),
    (0x48000, 0x48938, 0x2000),
    (0x4E1F8, 0x4E295, 0x0800),
)


def check_hardware_hazards(comp: bytes, start: int = 0) -> None:
    """Assert a compressed stream avoids all known $A0:96DB 65816 hardware bugs."""
    pos = start
    ring = bytearray(RING_SIZE)
    wp = 1
    for p in range(2):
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
                wp = (wp + 1) & RING_MASK
            else:
                cmd = struct.unpack_from("<H", comp, pos)[0]
                pos += 2
                if (cmd >> 2) == 0:
                    if cmd == 0:
                        break
                    pos += 2 if (cmd & 2) == 0 else 3
                else:
                    src = cmd >> 4
                    cnt = (cmd & 0xF) + MIN_LZ_LEN
                    if wp + cnt == RING_SIZE:
                        raise ValueError(f"$A0:9863/$98DB wrap bug at pass {p}, wp=0x{wp:03X}, cnt={cnt}")
                    if 0 < ((src - wp) & RING_MASK) < cnt:
                        raise ValueError(
                            f"$A0:97B4 forward-overlap hazard at pass {p}, wp=0x{wp:03X}, src=0x{src:03X}, cnt={cnt}"
                        )
                    for _ in range(cnt):
                        ring[wp] = ring[src]
                        src = (src + 1) & RING_MASK
                        wp = (wp + 1) & RING_MASK


def verify_all(rom: bytes) -> tuple[int, int, int]:
    """Decompress and recompress every block in BLOCKS.

    Returns (count, total_orig_bytes, total_recompressed_bytes).
    """
    prev_end = 0
    tot_orig = 0
    tot_new = 0
    for start, end, exp_len in BLOCKS:
        if start < prev_end:
            raise ValueError(f"block 0x{start:05X} overlaps previous end 0x{prev_end:05X}")
        bank_end = ((start >> 15) + 1) << 15
        if end > bank_end:
            raise ValueError(f"block 0x{start:05X}..0x{end:05X} crosses bank boundary 0x{bank_end:05X}")
        dec, got_end = decompress(rom, start)
        if got_end != end:
            raise ValueError(f"block 0x{start:05X} ended at 0x{got_end:05X}, expected 0x{end:05X}")
        if len(dec) != exp_len:
            raise ValueError(f"block 0x{start:05X} decoded {len(dec)}B, expected {exp_len}B")
        comp = compress(dec)
        check_hardware_hazards(comp)
        dec2, end2 = decompress(comp, 0)
        if dec2 != dec or end2 != len(comp):
            raise ValueError(f"block 0x{start:05X} roundtrip mismatch")
        tot_orig += end - start
        tot_new += len(comp)
        prev_end = end
    return len(BLOCKS), tot_orig, tot_new


if __name__ == "__main__":
    from pathlib import Path

    rom = Path("rom/kitarou-donjara.st").read_bytes()
    n, tot_orig, tot_new = verify_all(rom)
    print(f"verified {n}/{len(BLOCKS)} LZSS blocks: orig={tot_orig:,}B recompressed={tot_new:,}B ({tot_new - tot_orig:+d}B)")
