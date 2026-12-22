"""fit.py: the width gate. Every text group has a measured box with a shot, and every English line fits its box.

    python -X utf8 tools/fit.py            writes work/boxes_text.tsv, runs tools/boxes.py on it, checks pixels
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import font

ROOT = Path(__file__).resolve().parents[1]
BOXES = ROOT / "docs/boxes.tsv"
TEXT = ROOT / "work/boxes_text.tsv"
JP_BLANK = "\u3000"  # 16 px


def boxes() -> dict[str, tuple[int, int]]:
    """group -> (pixels, lines)"""
    out = {}
    for row in BOXES.read_text(encoding="utf-8").splitlines():
        if row and not row.startswith("#"):
            group, _, px, _, note = row.split("\t")
            out[group] = (int(px), int(re.match(r"lines=(\d+)", note)[1]))
    return out


def plain(text: str) -> str:
    return re.sub(r"\{[^}]*\}", "", text)


def pages(text: str) -> list[str]:
    return [plain(p) for p in re.split(r"\{(?:clr|wait)\}", text)]


def width(row: str) -> int:
    px, column_open = 0, False
    for c in row:
        if c == JP_BLANK:  # starts at the next whole column after a letter, see TextChar.original in asm/text.asm
            px, column_open = (px // 8 * 8 + 8 if column_open else px) + 16, False
        else:
            px, column_open = px + font.width(c), True
    return px + 1


def entry_problems(e: dict, en: str) -> list[str]:
    """One entry's English against its box: pixels and lines per page. Also the width rule of tools/batches.py."""
    import english
    px, lines = boxes()[e["box"]]
    spans = {s["id"]: s["cols"] * 8 for s in english.layout()}
    px = spans.get(e["id"], px)
    bad = []
    if JP_BLANK in en and e["id"].startswith(("yaku", "bg3")):
        bad.append("the 16 px blank works in dynamic text only")
    for n, page in enumerate(pages(en) if en else []):
        got = page.split("\n")
        if len(got) > lines:
            bad.append(f"page {n}: {len(got)} lines, the box has {lines}")
        bad += [f"page {n}: {r!r} is {width(r)} px, the box has {px}" for r in got if width(r) > px]
    return bad


def problems() -> tuple[list[str], list[tuple]]:
    import english
    limit, bad, rows = boxes(), [], []
    ui = {e["id"]: e for e in english.entries("ui_bg3")}
    for e in [e for block in (*english.BLOCKS, "yaku") for e in english.entries(block)] + list(ui.values()):
        if plain(e["jp"]).strip():
            rows.append((e["id"], e["box"], e["jp"], e["en"]))
            bad += [f"{e['id']}: {p}" for p in entry_problems(e, e["en"])]
    spans = [s for s in english.layout() if s["fixed"] == "-"]
    if set(ui) != {s["id"] for s in spans}:
        bad.append(f"bg3_layout.tsv and ui_bg3.json differ: {sorted(set(ui) ^ {s['id'] for s in spans})}")
    for s in spans:
        e = ui[s["id"]]
        if s["cols"] * 8 > limit[e["box"]][0]:
            bad.append(f"{e['id']}: line of {s['cols'] * 8} px, docs/boxes.tsv says {limit[e['box']][0]}")
    return bad, rows


def main() -> int:
    bad, rows = problems()
    TEXT.parent.mkdir(exist_ok=True)
    TEXT.write_text("".join("\t".join((i, g, plain(j).replace("\n", "\\n"), plain(e).replace("\n", "\\n"))) + "\n"
                            for i, g, j, e in rows), encoding="utf-8", newline="\n")
    print("\n".join(bad + [f"fit: {len(rows)} strings, {len(bad)} problems"]))
    gate = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/boxes.py"), str(TEXT), str(BOXES),
                           "--root", str(ROOT)]).returncode
    return 1 if bad or gate else 0


if __name__ == "__main__":
    sys.exit(main())
