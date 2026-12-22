"""The English pictures replace only the Japanese lettering."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import gfx  # noqa: E402
import lzss  # noqa: E402
from extract import snes_to_off  # noqa: E402

ROM = ROOT / "rom/kitarou-donjara.st"
if not ROM.is_file():
    pytest.skip("needs rom/kitarou-donjara.st", allow_module_level=True)
ROM = ROM.read_bytes()


def original(addr):
    off = snes_to_off(addr)
    return ROM[off:off + gfx.RAW[addr]] if addr in gfx.RAW else lzss.decompress(ROM, off)[0]


@pytest.fixture(scope="module")
def new():
    return gfx.changes(ROM)


def test_sizes_stay(new):
    assert all(len(d) == len(original(a)) for a, d in new.items())


def test_cells_outside_the_lettering_look_the_same(new):
    for tiles, places in gfx.screens().items():
        old_tiles = original(tiles)
        for m, ps in places.items():
            inside = {(r + y, (c + x) % 32) for c, r, w, h, *_ in ps for y in range(h) for x in range(w)}
            old = original(m)
            for i in range(0, len(old), 2):
                if (i // 64, i // 2 % 32) not in inside:
                    assert old[i:i + 2] == new[m][i:i + 2]
                    t = (struct.unpack_from("<H", old, i)[0] & 0x3FF) * 32
                    assert old_tiles[t:t + 32] == new[tiles][t:t + 32], f"{m:06X} cell {i // 2}: tile {t // 32:X}"


def test_every_picture_is_used():
    used = {p[0] for ps in gfx.SHEETS.values() for p in ps}
    used |= {n for places in gfx.screens().values() for ps in places.values() for p in ps for n, *_ in p[6]}
    assert used == {p.stem for p in (ROOT / "gfx").glob("*.png")}
