# Compression (`$A0:96DB`) and ROM bank map

All findings **verified** by disassembly (`dis65816.py`), Python decompression of 29/29 direct callers + 9/9 `$A3`
indirect blocks + all runtime-logged LZSS blocks across Title, Game Select, Tournament, Donjara, Pair Match, and
Pata-Pata (`work/qa/re_lzss2.py`, `work/qa/re_lz_a3.py`, `work/qa/re_lzlog2_*`). Recompression / byte-exact roundtrip
will be implemented and verified in Phase 3 (identity build).

## `$A0:96DB` — Two-pass planar-interleaved LZSS + RLE

Called via `JSL $A0:96DB`:
- `A` low byte = source bank (e.g. `$A0`, `$A4`, `$A6`, `$A7`, `$A8`, `$A9`)
- `A` high byte = destination WRAM bank (`$7E` or `$7F`)
- `X` = source 16-bit address
- `Y` = destination 16-bit offset (usually `$0000` in `$7F`, or `$3010`/`$4010`/`$5010` in `$7E`)

### Format
- **Ring buffer:** `0x1000` bytes (4 KiB, WRAM `$7E:2000..$7E:2FFF`), write index `wp` starts at `1`.
- **Two passes:** pass `0` writes even output bytes (`dest + 0, 2, 4, ...`); pass `1` writes odd output bytes
  (`dest + 1, 3, 5, ...`). `wp` persists across passes; only output index resets to `1`.
- **Flag word:** 16-bit LE read MSB-first. First word of each pass uses `SEC; ROL` (bit 0 becomes sentinel `1`); later
  reloads happen when `ASL` zeroes the word (keeping the sentinel carry in bit 0).
- **Flag bit = 1 (literal):** read 1 byte `b`, write to `ring[wp]`, `wp = (wp + 1) & 0xFFF`, write to output, advance output
  by 2.
- **Flag bit = 0 (command):** read 16-bit LE word `cmd`:
  - If `(cmd >> 2) == 0`:
    - `cmd == 0`: end of current pass.
    - `(cmd & 2) == 0` (`cmd == 1`): short RLE — read 1 byte `n` (`count = n + 0x12`), read 1 byte `val`, write `val`
      `count` times at stride 2 (**does not update ring buffer**).
    - `(cmd & 2) != 0` (`cmd in {2, 3}`): long RLE — read 16-bit LE `count`, read 1 byte `val`, write `val` `count`
      times at stride 2 (**does not update ring buffer**).
  - Else (`(cmd >> 2) != 0`): back-reference copy — `src = cmd >> 4`, `count = (cmd & 0xF) + 2`. For each byte: read
    `ring[src]`, `src = (src + 1) & 0xFFF`, write to `ring[wp]`, `wp = (wp + 1) & 0xFFF`, write to output, advance output
    by 2.

*(Implementation note: `A0:96DB` runs the unrolled copy tables at `$A0:98FE` (even) and `$A0:9920` (odd) using `MVN $7E,$7E`.)*

### Hardware-verified decompressor quirks (`$A0:96DB`)
1. **Ring-wrap bug (`$A0:9863` / `$A0:98DB`):** After any LZ copy, the wrap fixup runs `CMP #$3000 / BMI done / AND #$2FFF / STA $24 / DEC A / BMI done / AND #$000F / MVN $7E,$7E`. When a copy lands `wp` **exactly** on `0x1000` (`$3000`), `AND #$2FFF` gives `$2000`, `DEC A` gives `$1FFF` (positive, so `BMI` is skipped), and `AND #$000F` copies 16 stale bytes from `$7E:3000..$7E:300F` over `ring[0x00..0x0F]`.
2. **Forward-overlap hazard (`$A0:97B4` -> `$A0:97B9`):** LZ copies update `ring[wp..]` from `ring[src..]` **first**, then re-read `ring[src..]` to write the destination buffer. If `0 < ((src - wp) & 0xFFF) < cnt`, the first copy overwrites `ring[src..]` before the second copy reads it (observed in `$A6:DE4D` on `tourn_intro`, pixel `(183, 187)`, byte `0xE3B`).
3. **Reserved commands:** `(cmd >> 2) == 0` (`cmd` `0..3`) is reserved for end/RLE, so `src == 0` requires `cnt >= 6`.

`tools/lzss.py`'s compressor avoids all three conditions; verified by dumping `$A6:DE4D` and comparing 5/5 warped scenes pixel-for-pixel in MesenCE.

## Master LZSS descriptor table (`$A0:AC00..$A0:AFB5`)

Phase 4 discovered the game's LZSS pack descriptor table at `$A0:AC00..$A0:AFB5` (referencing 56 LZSS blocks, including
**21 blocks outside Phase 3's 63-block `lzss.BLOCKS`**). Key newly found BG3 text tilemap blocks:
- `$A0:CAB8` (`04AB8..04BA4`, `0x0800` B) — Character Select BG
- `$A0:CBE4` (`04BE4..04C62`, `0x0800` B) — Character Select text (`1Pキャラクターをえらぼう`)
- `$A6:A74E` (`3274E..32895`), `$A6:A895` (`32895..32982`), `$A6:A982` (`32982..329EE`, `0x0800` B) — Player Count (`なんにんであそぶ?`)
- `$A6:DD85` (`35D85..35E4D`, `0x0800` B) — Continue prompt (`つづける? A はい B いいえ`)
- `$A8:9909` (`41909..41B2B`, `0x0A00` B) — Options menu text & staging strings
- `$A8:9B2B` (`41B2B..41B9E`, `0x0800` B) — Triathlon event header (`だい  しゅもく`)

Other newly found blocks in `$A0:AC00..$A0:AFB5`: `$A6:F3E3`, `$A6:F6A7`, `$A7:AF98`, `$A7:BBF9`, `$A7:C9A0`, `$A7:D0D8`,
`$A7:D299`, `$A7:D347`, `$A7:D46E`, `$A7:F65A`, `$A7:F8C7`, `$A8:AC3E`, `$A9:E295`, `$A9:EC11`, `$A9:EC8A` (plus
`$A0:CFD0` and `$A6:F272` found by gap scan). `tools/lzss.py`'s `BLOCKS` tuple stays at the 63 blocks asserted by
Phase 3's `tests/test_identity.py`; Phase 5/7 should repack text-bearing extra blocks via `lzss.compress` as well.

## Indirect pointer tables in bank `$A3`

`$A3:8000..$A3:8060` holds 24-bit pointers to compressed sprite/tile sets:
- `$A3:8023` -> `$A3:8091` (file `18091..19AD9`, 6728 B -> `0x3020` B: Donjara tiles & chips)
- `$A3:803B..$A3:8052` (8 entries -> `$A4:C4A0`, `$A4:D627`, `$A4:E7EE`, `$A5:8000`, `$A5:9172`, `$A5:A437`, `$A5:B4FF`,
  `$A5:D1E2`, each decompressing to `0x3000`/`0x3800` B: all 8 playable character sprite sheets!)
- **Slot-B cart support:** `$A1:C9DF` reads `$C3:8023` when a compatible Sufami Turbo cart is in Slot B.

## Bank map and free-space candidates (512 KiB, `$20-$2F` / mirror `$A0-$AF`)

Trailing `0xFF` runs are **candidates** only — verify via trap-byte tour and reference scan before allocating in Phase 5+.

| Bank (`$2x`/`$Ax`) | File range | Used bytes | End offset | Tail `0xFF` | Primary contents |
|---|---|---|---|---|---|
| `$20`/`$A0` | `00000..07FFF` | 25,333 | `062F5` | 7,435 B (`1D0B`) | Header, main engine, LZSS, text engine, compressed UI maps/dice/tiles (`0307F..05DF5`) |
| `$21`/`$A1` | `08000..0FFFF` | 29,915 | `0F4DB` | 2,853 B (`0B25`) | Game logic, Donjara/CharSelect/Tournament charset tables, yaku table `$A1:D89C` |
| `$22`/`$A2` | `10000..17FFF` | 32,241 | `17DF1` | 527 B (`020F`) | Menu logic, all dynamic scripts (`C72D`, `CC64`, `CD06`, `D67C`), 7 charset tables |
| `$23`/`$A3` | `18000..1FFFF` | 31,575 | `1FB57` | 1,193 B (`04A9`) | Pointer table, compressed Donjara tiles (`18091`), sprites |
| `$24`/`$A4` | `20000..27FFF` | 28,990 | `2713E` | 3,778 B (`0EC2`) | Uncompressed intro/effect sprites, compressed character sprites (`244A0..`) |
| `$25`/`$A5` | `28000..2FFFF` | 25,690 | `2E45A` | 7,078 B (`1BA6`) | Compressed character sprites (`28000..2E41A`) |
| `$26`/`$A6` | `30000..37FFF` | 32,194 | `37DC2` | 574 B (`023E`) | Compressed menu/UI/result graphics (`30000..37945`) |
| `$27`/`$A7` | `38000..3FFFF` | 31,324 | `3FA5C` | 1,444 B (`05A4`) | Compressed Tournament, ending (`3E6AB`), scoreboards (`38000..3F61A`) |
| `$28`/`$A8` | `40000..47FFF` | 19,674 | `44CDA` | **13,094 B (`3326`)** | Compressed sprites/tiles + uncompressed Slot-B coin UI (`41900..43900`) |
| `$29`/`$A9` | `48000..4FFFF` | 28,024 | `4ED78` | 4,744 B (`1288`) | Compressed intro logo (`48000`), uncompressed title Kitaro & `スタート` (`489D8..4E1D8`) |
| `$2A`/`$AA` | `50000..57FFF` | 32,768 | `58000` | 0 B | Uncompressed Mode 7 intro graphics |
| `$2B`/`$AB` | `58000..5FFFF` | 29,186 | `5F202` | 3,582 B (`0DFE`) | Credits code & script (`5B4DB..5B8FD`), ending data |
| `$2C`/`$AC` | `60000..67FFF` | 28,672 | `67000` | 4,096 B (`1000`) | Uncompressed title logos, credits text, house BG (`60000..66FFF`) |
| `$2D`/`$AD` | `68000..6FFFF` | 29,966 | `6F50E` | 2,802 B (`0AF2`) | Sound driver / SPC data |
| `$2E`/`$AE` | `70000..77FFF` | 29,873 | `774B1` | 2,895 B (`0B4F`) | Sound / music data |
| `$2F`/`$AF` | `78000..7FFFF` | 30,705 | `7F7F1` | 2,063 B (`080F`) | Sound / music data |

**Total trailing `0xFF` across `$20-$2F`:** `58,158` bytes (**56.8 KiB**). Slot A supports up to 1 MiB (`$30-$3F`, header
`$36` = `$08`) — **guess**, boot-test before depending on expansion.
