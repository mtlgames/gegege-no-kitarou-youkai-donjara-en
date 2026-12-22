"""build.py: rom/kitarou-donjara.st + this repo -> build/donjara_en.st.

Unpacks the ROM into header, LZSS blocks, and raw gaps/data and repacks it. With no English in script/ the result is
byte-identical to the original; with English, tools/english.py adds the text engine, font and text (1 MiB ROM).
"""
from __future__ import annotations

import argparse
import hashlib
import json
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


def script_texts() -> dict[str, str]:
    """{entry id: English} from script/*.json, empty until phase 6 fills it."""
    out = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        for e in json.loads(path.read_text(encoding="utf-8")).get("entries", []):
            if e.get("en"):
                out[e["id"]] = e["en"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marker", action="store_true", help="[id] marker text in every box -> build/donjara_marker.st")
    ap.add_argument("--qa", action="append", default=[], metavar="ID=TEXT",
                    help=r"replace one string (\n = line break) -> build/donjara_qa.st")
    a = ap.parse_args()
    check_rom.check()
    orig = ROM.read_bytes()
    built, out = build(orig), OUT
    texts = script_texts()
    if a.marker:
        import marker
        texts, out = marker.texts(), OUT.with_name("donjara_marker.st")
    if a.qa:
        texts |= {k: v.replace("\\n", "\n") for k, v in (q.split("=", 1) for q in a.qa)}
        out = OUT.with_name("donjara_qa.st")
    out.parent.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)  # a failed build must not leave a stale ROM
    if texts:
        import english
        import romdiff
        addrs: dict[str, int] = {}
        built, writes = english.apply(built, texts, meta=addrs)
        out.with_suffix(".writes.txt").write_text(  # for tools/romdiff.py ORIG NEW --writes
            "".join(f"{off:06X} {old.hex()} {new.hex()} {by}\n" for off, old, new, by in writes), encoding="utf-8")
        if errors := romdiff.check(orig, built, [], writes)[0]:
            raise SystemExit("\n".join(e[:300] for e in errors[:20]))
        if out == OUT:
            write_exports(addrs, texts)
    out.write_bytes(built)
    sha = hashlib.sha1(built).hexdigest()
    ident = "identical" if built == orig else f"differs ({sum(a != b for a, b in zip(orig, built))} B)"
    print(f"built {out.relative_to(ROOT).as_posix()} ({len(built)} B, sha1={sha}, {ident})")


def write_exports(dyn_addrs: dict[str, int], texts: dict[str, str]) -> None:
    """Write build/strings.tsv (for textcover.py) and build/text.tsv (for qa_gate.py init --export)."""
    import english
    strings_lines = ["# id\taddr\n"]
    text_lines = ["id\tgroup\tjp\ten\n"]
    for block in (*english.BLOCKS, "yaku", "dice_prompt", "ui_bg3"):
        for idx, e in enumerate(english.entries(block)):
            eid = e["id"]
            if block in english.BLOCKS:
                addr = dyn_addrs[eid]
            elif block == "yaku":
                addr = 0xA1D87C + idx * 4
            elif block == "dice_prompt":
                addr = int(e["addr"], 16)
            else:
                addr = 0x700000 + idx
            strings_lines.append(f"{eid}\t{addr:06X}\n")
            jp = e.get("jp", "").replace("\n", "\\n")
            en = texts.get(eid, "").replace("\n", "\\n")
            text_lines.append(f"{eid}\t{e.get('box', block)}\t{jp}\t{en}\n")
    (OUT.parent / "strings.tsv").write_text("".join(strings_lines), encoding="utf-8", newline="\n")
    (OUT.parent / "text.tsv").write_text("".join(text_lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()