"""fit.py: the width gate. Every text group has a measured box with a shot, and every English line fits its box.

    python -X utf8 tools/fit.py            writes work/boxes_text.tsv, runs the skill's boxes.py on it, checks pixels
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
    return sum(16 if c == JP_BLANK else font.width(c) for c in row) + 1


def problems() -> tuple[list[str], list[tuple]]:
    import english
    limit, bad, rows = boxes(), [], []
    for block in english.BLOCKS:
        for e in english.entries(block):
            px, lines = limit[e["box"]]
            if not plain(e["jp"]).strip():
                continue
            rows.append((e["id"], e["box"], e["jp"], e["en"]))
            for n, page in enumerate(pages(e["en"])):
                got = page.split("\n")
                if len(got) > lines:
                    bad.append(f"{e['id']} page {n}: {len(got)} lines, the box has {lines}")
                bad += [f"{e['id']} page {n}: {r!r} is {width(r)} px, the box has {px}" for r in got if width(r) > px]
    for e in english.entries("yaku"):
        rows.append((e["id"], e["box"], e["jp"], e["en"]))
        if width(e["en"]) > limit["yaku"][0]:
            bad.append(f"{e['id']}: {width(e['en'])} px, the box has {limit['yaku'][0]}")
    ui = {e["id"]: e for e in english.entries("ui_bg3")}
    spans = [s for s in english.layout() if s["fixed"] == "-"]
    if set(ui) != {s["id"] for s in spans}:
        bad.append(f"bg3_layout.tsv and ui_bg3.json differ: {sorted(set(ui) ^ {s['id'] for s in spans})}")
    for s in spans:
        e = ui[s["id"]]
        rows.append((e["id"], e["box"], e["jp"], e["en"]))
        if e["en"] and width(e["en"]) > s["cols"] * 8:
            bad.append(f"{e['id']}: {e['en']!r} is {width(e['en'])} px, the line has {s['cols'] * 8}")
        if s["cols"] * 8 > limit[e["box"]][0]:
            bad.append(f"{e['id']}: line of {s['cols'] * 8} px, docs/boxes.tsv says {limit[e['box']][0]}")
    return bad, rows


def main() -> int:
    from skill import SCRIPTS
    bad, rows = problems()
    TEXT.parent.mkdir(exist_ok=True)
    TEXT.write_text("".join("\t".join((i, g, plain(j).replace("\n", "\\n"), plain(e).replace("\n", "\\n"))) + "\n"
                            for i, g, j, e in rows), encoding="utf-8", newline="\n")
    print("\n".join(bad + [f"fit: {len(rows)} strings, {len(bad)} problems"]))
    gate = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/boxes.py", str(TEXT), str(BOXES),
                           "--root", str(ROOT)]).returncode
    return 1 if bad or gate else 0


if __name__ == "__main__":
    sys.exit(main())
