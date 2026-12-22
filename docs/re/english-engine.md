# English engine

Code: `asm/text.asm` (hooks) and `tools/english.py` (data). Built only when there is English text (or `--marker`); with
none the build stays byte-identical. State: **verified** by `tools/boxtour.py` (every box, cold and played) and
`tests/test_english.py`.

## Decision
A variable-width font (Helvetica 12, `docs/fonts.md`) with the BIOS font's outline, not the built-in `$11D9=1` half-width
mode: 8 px per letter gives 14 letters a line on Game Select, the VWF about 20. The BIOS font stays for box frames.

## Layout of the 1 MiB cart
The header size byte (`$36`) says 8 x 128 KiB; the added half is slot A banks `$30-$3F`/`$B0-$BF`.

| Address | Content |
|---|---|
| `$B0:8000` | `VwfChar`, `CellBlit`, `Remap`, `SignPos` |
| `$B0:9000` | glyph table: 95 x (address, bank, advance) |
| `$B0:9800` | remap table: old map address -> new one, 0 ends |
| `$B0:A000` | dynamic strings; `{jmp}` targets go through a `JML` here, as the engine jumps inside the text's own bank |
| `$B1-$B3` | glyphs: 8 pixel shifts x 96 bytes per letter |
| `$B4:8000` | shared store of 16x16 cells (up to 512) for the pre-drawn screens |
| `$B5:8000` | hand names, recompressed maps, charset lists |
| `$A0:F300`, `$A2:FE00` | small routines in free tails of the original banks |

## Writes
Every write goes through `Image.write(addr, new, old, by)`, which refuses when the image doesn't hold `old`. Pointers take
`old` from the address the script was extracted from; the asm's places are in `ASM_SITES` (whole instructions), and
asm output outside them stops the build. `build.py` saves the log as `build/<rom>.writes.txt` and checks it with `romdiff`.

## Dynamic text (`select`, `slotb`, `tourn`, `credits`)
- `TextChar` replaces the call at `$A0:A449`. Codes `$20-$7E` in font mode 1 go to `VwfChar`; the rest keep the game's path.
- The pen lives in the high byte of the column word `$11F2`: bit 7 = column still open, bits 0-2 = pixel. The game resets
  that word with 16-bit stores at each start, newline and clear, so the pen resets by itself.
- The open column's pixels are kept at `$125D` (32 bytes), so letters may share a tile. A blank `　` closes the column.
- Text speed is doubled (`$A0:A367/A3D1/A5D0/A5DB`), because English has about twice the letters.

## Pre-drawn screens (9 charsets, 13 maps)
- `script/bg3_layout.tsv` says where each line goes (tiles). `english.py` clears the Japanese off the map, renders each line
  into 16x16 cells and writes a new charset list and map. A charset holds 64 cells; the build prints the use.
- Charset codes from `$0200` are our cells (`CellBlit`). `Remap` swaps the LZSS source address; the streaming unpacker's
  list at `$A0:AC00-$A0:AFB5` is patched with the new pointers.
- **Every list must start with `$FFFD` (inversion off).** `$11DB` keeps its value from the last screen: without it the
  screen after a played Game Select turned solid blue, while a cold warp looked right.
- Digits the game stamps fill the left half of their cell, so later digits are moved 8 px left and the blank right half is
  not drawn (operand patches; a test checks that each keeps its opcode).
- Hand names (`yaku`): 8 names share 63 cells of 16 px at `$5800`; table `$A1:D87C` holds (first cell, cells).

## Reachability
- `slotb_gap` (`$A2:C80F`) is reached from `$A5:8C9F`: translated and toured.
- `dice_prompt` (`$A1:F4A5`) is **dead**: its code at `$A1:F430` has no `JSR`/`JSL`/`JMP` to it and is not in the scene
  table. It stays Japanese and has no box.

## Traps
- The table codec reads `[06]` as one raw byte, which shifts every later 16-bit code. `english.py` refuses such text.
- `\`, `~`, `{` and `}` have no usable code in the text format.
