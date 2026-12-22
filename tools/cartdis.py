"""cartdis.py: compact 65816 listing of cart code, by the CPU addresses the notes use ($A0-$BF).

    python -X utf8 tools/cartdis.py A0A4FD:130 A08A2E:25:m8x8 [--rom build/donjara_en.st]
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

from skill import SCRIPTS

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spots", nargs="+")
    ap.add_argument("--rom", default=str(ROOT / "rom/kitarou-donjara.st"))
    a = ap.parse_args()
    for spot in a.spots:
        addr, count, *flags = spot.split(":")
        cpu = int(addr, 16)
        # the skill's LoROM formula: file offset = bank << 15 | addr & 7FFF, bank from 0
        args = [f"{cpu - 0xA00000:06X}", count, *(f"--{f}" for f in re.findall(r"[mx]8", "".join(flags)))]
        out = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/dis65816.py", a.rom, *args],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        print(f"== {addr}")
        for line in out.splitlines():
            print(line[3:7], re.sub(r"\s+", " ", line[29:].split(";")[0]).strip())


if __name__ == "__main__":
    main()
