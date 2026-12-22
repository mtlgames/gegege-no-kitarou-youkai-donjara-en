"""build.py: rom/kitarou-donjara.st + this repo -> build/donjara_en.st. No edits exist yet: the output is the original."""
from pathlib import Path

import check_rom

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom/kitarou-donjara.st"
OUT = ROOT / "build/donjara_en.st"


def build(rom: bytes) -> bytes:
    return rom


if __name__ == "__main__":
    check_rom.check()
    OUT.parent.mkdir(exist_ok=True)
    OUT.unlink(missing_ok=True)  # a failed build must not leave a stale ROM
    OUT.write_bytes(build(ROM.read_bytes()))
    print(f"built {OUT.relative_to(ROOT).as_posix()}")
