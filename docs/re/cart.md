# Sufami Turbo cart: header, mapping, BIOS

The game is a Sufami Turbo mini-cart: it runs through the adapter's BIOS (`SufamiTurbo.sfc`, 256 KiB, SHA-1
`ef86ea192eed03d5c413fdbbfd46043be1d7a127`), never on its own. No SNES header and no checksum at `$7FC0`.

## Cart header (file `$00`)

**verified**: bytes read from the dump; the entry point is the first code the game runs. Field names from the public
Sufami Turbo header layout; the ID, speed and feature fields are not tested by changing them.

| Offset | Bytes | Meaning |
|---|---|---|
| `$00` | `BANDAI SFC-ADX` | cart marker |
| `$10` | `ｷﾀﾛｳ ﾄﾞﾝｼﾞｬﾗ` | title in half-width katakana (Shift-JIS), space-padded |
| `$20` | `$8040` | start address |
| `$22` | `$82C1` | NMI |
| `$24` | `$8560 $855F $8553 $855F` | IRQ, COP, BRK, ABT |
| `$30` | `01 00 02 01` | cart ID and index |
| `$34` | `00` | ROM speed: slow |
| `$35` | `00` | features: none |
| `$36` | `04` | ROM size in 128 KiB units: 512 KiB |
| `$37` | `00` | SRAM size: none, so the game has no battery save |

Start code at `$20:8040`: `SEI / CLC / XCE / JML $A08047`.

## Mapping

**verified** in the MesenCE source (`Core/SNES/Coprocessors/SufamiTurbo/SufamiTurbo.h`, `agent-qa` branch):

| CPU banks (`$8000-$FFFF`) | What |
|---|---|
| `$00-$1F`, `$80-$9F` | BIOS |
| `$20-$3F`, `$A0-$BF` | this cart (slot A); file offset = `((bank & 0x1F) << 15) \| (addr & 0x7FFF)` |
| `$40-$5F`, `$C0-$DF` | slot B cart (empty here) |
| `$60-$63`, `$E0-$E3` | slot A SRAM |

- The skill's LoROM formula gives an offset `0x100000` too high for this cart: subtract it, or use the one above.
- The slot window is 32 banks = 1 MiB and the dump is 512 KiB. **guess**: a patch can grow the ROM to 1 MiB (banks
  `$30-$3F`) with header `$36` = `08`. Boot-test it before anything depends on it.
- **verified** (Phase 1): the game uses the Sufami Turbo BIOS extensively — `JSL $80:FF0C` renders the 1bpp 16×16 kanji
  font from `$04:8000..$07:AFFF`, `$A0:A490`/`$A0:AFB6` read the 2bpp 16×16 outlined font directly from `$07:B000..$07:FFFF`,
  and `$A0:A3AC` DMAs text-box border tiles from `$81:B480`. See [text-engine.md](text-engine.md).

## Emulator

**verified** by booting: MesenCE uses this mapping only when the file name ends in `.st`. Named `.sfc`, the cart runs as a
bare LoROM and stays black. `tools/st.py` lets the skill's tools take `.st` files.

Attract mode starts by itself after the title (about frame 1900) and shows tile hands and text boxes. Start on the title
(frame 1080 on) opens the game-select menu (`tools/routes/boot.txt`).
