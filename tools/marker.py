"""marker.py: marker text for every entry: its id, then filler to the measured limit of its box.

A dynamic page is "[id.page]" and filler lines, each exactly as wide as docs/boxes.tsv allows and as many as it allows;
a pre-drawn line shows a tag at its start and a bar at its last pixel. `build.py --marker` uses it.
"""
from __future__ import annotations

import re

import english
import font
from fit import boxes

WORDS = "The quick brown fox jumps over the lazy dog and packs my box with five dozen jugs. ".split(" ")
TORTURE = "a  b" + "".join(chr(c) for c in range(font.FIRST, font.LAST + 1) if chr(c) not in "{}\\~")  # those: no code
CTRL = re.compile(r"(\{[^}]*\})")


def fill(text: str, px: int) -> str:
    """text + words up to px pixels, with a bar as the last letter in the last possible place."""
    room = px - 1 - font.width("|")
    n = 0
    while font.width(text + " " + WORDS[n % len(WORDS)]) <= room:
        text += " " + WORDS[n % len(WORDS)]
        n += 1
    while font.width(text + ".") <= room:
        text += "."
    return text + "|"


def dynamic(eid: str, jp: str, px: int, lines: int) -> str:
    out = []
    for page, raw in enumerate(re.split(r"(?<=\{clr\})|(?<=\{wait\})", jp)):
        parts = CTRL.split(raw)
        texts_ = [n for n, p in enumerate(parts) if p.strip("\n\u3000") and not CTRL.fullmatch(p)]
        if "{mark1}" in jp:  # menu: one word per line, the cursor's blank and the line breaks stay
            for n in texts_:
                parts[n] = re.sub(r"[^\n\u3000]+", lambda m: f"#{eid[-2:]}", parts[n])  # "[06]" is a byte escape
        elif texts_:
            tag = f"[{eid}.{page}]"
            tag = tag if font.width(tag) + 10 < px else f"[{eid[-2:]}.{page}]"
            full = "\n".join([fill(tag, px)] + [fill(WORDS[k], px) for k in range(1, lines)])
            for k, n in enumerate(texts_):  # a colour change inside the page stays inside the page
                parts[n] = full[k * len(full) // len(texts_):(k + 1) * len(full) // len(texts_)]
        out += parts
    return "".join(out)


def torture(px: int) -> str:
    rows = [""]
    for c in TORTURE:
        if font.width(rows[-1] + c) + 1 > px:
            rows.append("")
        rows[-1] += c
    return "\n".join(rows)


def texts() -> dict[str, str]:
    limit = boxes()
    out = {}
    for block in english.BLOCKS:
        for e in english.entries(block):
            px, lines = limit[e["box"]]
            text = dynamic(e["id"], e["jp"], px, lines)
            if e["id"] == "tourn_win_basic":  # its second page: every letter of the font
                text = re.sub(r"(?<=\{pal:0000\})[^{]+", lambda m: torture(px), text, count=1)
            out[e["id"]] = text
    for n, e in enumerate(english.entries("yaku")):
        out[e["id"]] = fill(f"[{e['id']}]", 7 * 16)
    for r in english.layout():
        if r["fixed"] == "-" and r["cols"]:
            px = r["cols"] * 8
            tag = re.sub(r"bg3_|[a-z]+_(?=[a-z])", "", r["id"])[-6:]
            tag = next((t for t in (tag, tag[-3:], tag[-2:], tag[-1:]) if font.width(t) + 8 < px), "")
            while font.width(tag + " |") <= px - 1:
                tag += " "
            out[r["id"]] = tag + "|"
    return out
