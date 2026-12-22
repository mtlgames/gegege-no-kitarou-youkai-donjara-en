# Text engine, fonts, encoding, pointers, and script ranges

All findings are **verified** from disassembly (`dis65816.py`), MesenCE runtime logs (`work/qa/re_watch/`,
`work/qa/re_reads/`), rendered BIOS font sheets (`work/qa/re_bios_font_clean.png`, `work/qa/re_d89c_kanji.png`), and
decoded strings (`work/qa/re_dump_strings.py`). Prior work check (web search, 2026-12-22): **no earlier English patch or
public ROM-hacking docs** exist for this game.

CPU addresses below use the `$A0-$BF` cart mirror (same file offsets as `$20-$3F`, see [cart.md](cart.md)).

## Dual-mode dynamic text engine (`$A0:A354..$A0:A7F0`)

The game stores **zero font tiles** of its own: it renders every character at runtime from the **Sufami Turbo BIOS**
(`SufamiTurbo.sfc`, 256 KiB, SHA-1 `ef86ea192eed03d5c413fdbbfd46043be1d7a127`) into a 64-byte staging buffer at WRAM
`$00:11FD..$00:123C` and DMAs 4 2bpp tiles per character into BG3 VRAM (`$5000+`, word address).

### Entry points
| Address | Role |
|---|---|
| `$A0:A354` | Window setup: clears BG3 (`$A0:9942`), resets state (`$11DC=0`, `$11DD=4`, `$11DE=0`, `$11DA=0`, `$11DB=0`, `$11E6=$000C`, box `$11EA/$11EC/$11EE/$11F0 = 4, 4, $1A, $0C`), DMAs 12 border tiles (`$C0` bytes) from BIOS `$81:B480` to VRAM `$11E2 - $60` |
| `$A0:A3C6` | Start string pointed to by 24-bit DP `$97..$99` into tilemap buffer `[$9A..$9C]` (`$11DC=1`, speed `$11DD=4`, cursor reset) |
| `$A0:A3F2` | Per-frame tick dispatcher via jump table `$A0:A7BA` (`1=$A0:A40B` typing, `2=$A0:A6A2` wait-button, `3=$A0:A740` menu choice) |
| `$A0:A40B` | Main draw loop: reads **16-bit LE** code from `[$97]`, `INC $97` twice; codes `>= $FF00` jump to `$A0:A593` |
| `$A0:A45E` | Blit glyph (`$A0:A467`) + write tilemap (`$A0:A4FD`) |
| `$A0:A467` | Font renderer (switches on `$11DA`; optional invert XOR `$FFFF` when `$11DB != 0`; DMA `$40` bytes from `$00:11FD` to VRAM `$11E4` via `JSL $A0:87F5`) |
| `$A0:A4FD` | Tilemap writer: writes 2×2 tiles (16×16) if `$11D9 == 0`, or **1×2 tiles (8×16 half-width!)** if `$11D9 != 0`; wraps at column `$11EE` to row+1 column `$11EA` |
| `$A0:A593` | Control-code dispatcher: `index = code ^ $FFFF`, `JSR ($A0:A7C2, x)` |

### Important WRAM variables
| Addr | Size | Meaning |
|---|---|---|
| `$97..$99` | 3 B | 24-bit text pointer (also reused by `$A0:B038` as decompression/charset pointer) |
| `$9A..$9C` | 3 B | 24-bit BG3 tilemap buffer pointer (usually `$7E:3010`, `$7E:3810`, `$7E:4010`) |
| `$11D9` | 1 B | **Width flag:** `0` = 16×16 (2 cols), nonzero = **8×16 half-width (1 col)** — built-in! |
| `$11DA` | 1 B | **Font mode:** `0` = BIOS 1bpp kanji (`JSL $80:FF0C`), `1` = BIOS 2bpp outlined (`$07:B000`) |
| `$11DB` | 1 B | Invert flag (`0` = normal, `1` = XOR all 64 bytes with `$FFFF`) |
| `$11DC` | 1 B | State (`0` idle, `1` printing, `2` button wait, `3` menu select) |
| `$11DD` | 1 B | Typing delay (frames/char, default `4`) |
| `$11DE` | 1 B | Delay counter |
| `$11DF` | 1 B | Skip/fast-forward enable (checks button bit `$80`) |
| `$11E2` | 2 B | Starting VRAM word address for dynamic glyphs (`$5060` on game select) |
| `$11E4` | 2 B | Current VRAM word address (`+$20` per glyph) |
| `$11E6` | 2 B | Current BG3 tile index (starts at `$000C`, `+$04` per glyph) |
| `$11E8` | 2 B | Tile attribute OR mask (palette bits `<< 10`) |
| `$11EA..$11F0` | 4×2 B | Box origin `(x, y)` and limit `(x_max, y_max)` |
| `$11F2..$11F4` | 2×2 B | Cursor `(col, row)` |
| `$11F6..$11F9` | 4 B | Saved choice cursor positions (`$FFF7`, `$FFF6`) |
| `$11FA` | 1 B | Current menu choice index (`0`/`1`) |

### The two BIOS fonts
1. **Mode `$11DA == 0`: 16×16 1bpp kanji/kana font via `JSL $80:FF0C` (BIOS `$80:A620`)**
   - Stored in BIOS banks **`$04..$07` (`$04:8000..$07:AFFF`)**, 32 bytes/glyph (4× 8-byte 1bpp 8×8 quadrants: TL, TR, BL, BR).
   - 12-bit code `0x0000..0x0FFF`: bank = `4 + ((code >> 10) & 3)`, offset = `$8000 + ((code & $3FF) << 5)`.
   - Contains ASCII, hiragana, katakana, symbols, and kanji (e.g. `0354`=鬼, `0826`=太, `0CE6`=郎, `0C35`=妖, `027E`=怪).
   - Used in this game by `$A1:D50C` for the Donjara yaku/hand-name table at `$A1:D89C` (DMA'd to VRAM `$5800`).
2. **Mode `$11DA == 1`: 16×16 2bpp outlined font at BIOS `$07:B000..$07:FFFF` (file `$3B000..$3FFFF`, 20 KiB)**
   - Read directly by `$A0:A490` (dynamic) and `$A0:AFB6` (pre-baked charset).
   - Formula: `x = (((code & $0FF8) << 2) | ((code & 7) << 1)) << 4`. Top row (TL+TR, `$20` B) at `$07:B000 + x`; bottom row (BL+BR, `$20` B) at `$07:B100 + x` (code uses `LDA $07:B0E0,x` with `Y=$20`).
   - **320 glyphs (`0x0000..0x013F`)**:
     - `$0000..$001F`: box borders, arrows, solid fills (`$0000` is also used as space in scripts)
     - `$0020..$007E`: **full printable ASCII already built in!** (`$0020`=space, `$0030..$0039`=`0..9`, `$0041..$005A`=`A..Z`, `$0061..$007A`=`a..z`, punctuation)
     - `$0086..$00FD`: hiragana (`$0086`=を, `$0087..$008F`=small, `$0091..$009F`=あ..そ, `$00E0..$00FD`=た..ん) + `。`, `「`, `」`, `、`, `・` (`$00A1..$00A5`)
     - `$00A6..$00DF`: katakana (`$00B0`=ー, `$00B1..$00DD`=ア..ン, `$00DE..$00DF`=゛゜)
     - `$0100..$0118`: voiced/semi-voiced hiragana (が..ぽ)
     - `$0120..$0139`: voiced/semi-voiced katakana (ガ..ヴ)

> **Translation engine note (for Phase 5):** English 16×16 full-width chars are far wider than JP text; either a custom
> 8×8/8×16 cart font + VWF hook in `$A0:A467`/`$A0:AFB6` (or using the built-in `$11D9` half-width path with a cart
> font) will give crisp, full-word English without abbreviating (D4). Note we can load a custom cart font in bank `$28`
> (13 KiB free!) or expanded ROM `$30+` without touching the BIOS.

### Control codes (`$A0:A7C2` jump table, `>= $FF00`, 16-bit LE)
| Code | Args (words) | Handler | Effect |
|---|---|---|---|
| `$FFFF` | 0 | `$A0:A5A0` | End of string (`$11DC=0`) |
| `$FFFE` | 0 | `$A0:A5AA` | Newline (`col = $11EA`, `row += 1`) |
| `$FFFD` | 0 | `$A0:A5B6` | Wait for button press (`$11DC=2`) |
| `$FFFC` | 0 | `$A0:A5C2` | Speed 1 (fast: `$11DD=1`) |
| `$FFFB` | 0 | `$A0:A5CD` | Speed 4 (default: `$11DD=4`) |
| `$FFFA` | 0 | `$A0:A5D8` | Speed 8 (slow: `$11DD=8`) |
| `$FFF9` | 1 | `$A0:A5E3` | **Jump to code** (`addr` in same bank `$99`) via WRAM trampoline `$00:0D6F` (`JSL`) |
| `$FFF8` | 1 | `$A0:A5FA` | Delay `n` frames (`$11DE = n`) |
| `$FFF7` | 0 | `$A0:A60C` | Save menu cursor pos 1 (`$11F6/$11F8`) |
| `$FFF6` | 0 | `$A0:A61B` | Save menu cursor pos 2 (`$11F7/$11F9`) |
| `$FFF5` | 1 | `$A0:A62A` | Open 2-choice menu (`$11FA = arg`, `$11DC = 3`) |
| `$FFF4` | 0 | `$A0:A64B` | Clear box VRAM/tilemap and reset cursor |
| `$FFF3` | 0 | `$A0:A674` | Invert ON (`$11DB = 1`) |
| `$FFF2` | 0 | `$A0:A67C` | Invert OFF (`$11DB = 0`) |
| `$FFF1` | 1 | `$A0:A682` | Set palette/attr bits (`$11E8 = (arg & $FF) << 10`) |
| `$FFF0` | 1 | `$A0:A694` | Set font mode (`$11DA = arg`: `0`=1bpp kanji, `1`=2bpp outlined) |

## Pre-baked BG3 charset uploader (`$A0:B038`)

For menus and gameplay HUD prompts, the game uploads a deduplicated list of 16×16 2bpp glyphs sequentially into VRAM
`$5000+` (`$A0:AFB6` glyph blit) using `JSL $A0:B038`:
- `$FFFF`: end of list
- `$FFFE`: invert ON (`$11DB = 1`)
- `$FFFD`: invert OFF (`$11DB = 0`)
- Other values: 2bpp BIOS font code (`$0000..$013F`)

On-screen text is then drawn by writing **indices into that uploaded charset** to the BG3 tilemap buffer (e.g.
`$A2:D4B0` stamps 2×2 tiles into `$7E:3010,x`). **Every unique charset table** (all 11 call sites, 10 tables):

| Table (CPU) | File range | Words | Caller(s) | Screen |
|---|---|---|---|---|
| `$A1:8C5E` | `08C5E..08CD0` | 57 | `$A1:8C01`, `$A2:CA01` | Donjara in-game prompts (`Aボタンをおしてサイコロふってね` / `Pのばんです` / `のこりパイ` / `ぜんいんから...`) |
| `$A1:90DA` | `090DA..09126` | 38 | `$A1:8FE4` | Character select (`1234P キャラクターをえらぼう` / `さあゲームをはじめよう`) |
| `$A1:A685` | `0A685..0A6CD` | 36 | `$A1:9CE9` | Tournament intro (`トーナメントたいかいがはじまるよ` / `よせんのくみあわせをきめるよ`) |
| `$A2:9D01` | `11D01..11D2D` | 22 | `$A2:9BED` | Continue prompt (`つづける? ABはいえ`) |
| `$A2:A177` | `12177..1219F` | 20 | `$A2:A112` | Player count (`なんにんであそぶ?`) |
| `$A2:BBFB` | `13BFB..13C6D` | 57 | `$A2:B80F` | Donjara in-game prompts (duplicate copy of `$A1:8C5E`!) |
| `$A2:D024` | `15024..1504E` | 21 | `$A2:CF6F` | Triathlon event header (`だいしゅもく123`) |
| `$A2:D4E3` | `154E3..15561` | 63 | `$A2:D38C` | Options menu (`おんがく` / `こうか` / `もどる` / `オプション` / `サウンド` / `ステレオ` / `モノラル` / `むずかしさ`...) |
| `$A2:F9CD` | `179CD..17A25` | 44 | `$A2:DF8C` | Pair Match prompts (`P0-9 のばんです のこりパイ +-!てすういはぶもっか`) |
| `$A2:FD1D` | `17D1D..17D71` | 42 | `$A2:E959` | Pata-Pata prompts (`P0-9 のばんです Aボタンをおしてね あとかいー`) |

*(Note: in Phase 4, locate the tilemap/string index tables that reference each charset so all UI strings extract cleanly
alongside the charset.)*

## Dynamic text script ranges & pointer tables

Complete ROM scan (both byte phases, 16-bit LE kana runs `>= 5` chars + all `JSL $A0:A3C6` / `$A0:A3F2` callers):

| Block (CPU) | File range | Pointers | Caller | Content |
|---|---|---|---|---|
| `$A1:D89C` | `0D89C..0D908` | 1 table (54 words, 8 names, `$FFFF` at `D908`) | `$A1:D50C` (`JSL $80:FF0C`, 1bpp kanji) | Donjara yaku/hand names (`同種3セット`, `鬼太郎スペシャル`, `妖怪大集合スペシャル`, `2+1セット`, `天敵セット`, `同色3セット`, `妖怪大集合`, `同色2+1セット`) |
| `$A1:F4A5` | `0F4A5..0F4DD` | direct (`$11D9=1`, `$11DA=0` 1bpp half-width!) | `$A1:F466` (`$A1:F449`) | Dice roll prompt (`Aボタンでサイコロを回してね。もう一度押すと止まるよ。`) — live example of built-in half-width `$11D9=1` |
| `$A2:C72D` | `1472D..14899` | `$A2:C71F` (7× 16-bit LE; 0..4 share one string ending at `<JMP:C705>`) | `$A2:C32E` / `$A2:C343` (`$A2:C229` tick) | Slot-B coin link mode (`ドンジャラでコインをふやしちゃおう!` etc.) + gap `$A2:C80F..$A2:C849` (`コインでドンジャラする?`) |
| `$A2:CC64` | `14C64..14D06` | direct | `$A2:CC4C` (`$A2:CB1C` tick) | Tournament win prompt (basic -> hints at Special!) |
| `$A2:CD06` | `14D06..14DCA` | direct | `$A2:CC5A` (`$A2:CB1C` tick) | Tournament Special win prompt — reveals secret code: **A, B, B, A on title then Start -> Triathlon Mode** |
| `$A2:D67C` | `1567C..1593E` | `$A2:D66E` (7× 16-bit LE) | `$A2:D658` / `$A2:D653` (`$A2:8EFD` tick) | Game-select descriptions (0=Free Play, 1=Tournament, 2=Pair Match, 3=Pata-Pata, 4=Triathlon, 5=Confirm A/B, 6=Basic/Special menu) |
| `$AB:B4DB` | `5B4DB..5B8FD` | direct + `<JMP>` chain (27 segments) | `$AB:8318` (`$AB:80B8` tick) | **Staff credits** (Executive Producer through Chief Producer + `おわり`) — in scope per D3 |

**Extracted BG3 text tilemaps (Phase 4, 13 LZSS blocks + 1 code loop, 54 entries in `script/ui_bg3.json`):**
- Donjara (`$A1:8C5E` / `$A2:BBFB`): `$A0:CC62` (dice prompt), `$A0:CD1C` (turn / remaining tiles), `$A0:CDC9` (pay all), `$A0:CE7D` (pay one), `$A0:CF2D` (roll for order)
- Character Select (`$A1:90DA`): `$A0:CBE4` (`1Pキャラクターをえらぼう`) + code loop at `$A1:9031` (` さあゲームをはじめよう `)
- Tournament Intro (`$A1:A685`): `$A7:AE71`
- Continue (`$A2:9D01`): `$A6:DD85` (`つづける? A はい B いいえ`)
- Player Count (`$A2:A177`): `$A6:A982` (`なんにんであそぶ?`)
- Triathlon Event Header (`$A2:D024`): `$A8:9B2B` (`だい  しゅもく`)
- Options (`$A2:D4E3`): `$A8:9909` (all labels + staging strings `ステレオ`, `モノラル`, `やさしい`, `ふつう`, `むずかしい`)
- Pair Match (`$A2:F9CD`): `$A7:EE8F`
- Pata-Pata (`$A2:FD1D`): `$A8:981E`

Tables: `tbl/jp.tbl` (2bpp `$07:B000`, 16-bit LE, `0000=　` distinct from `2000=\s`), `tbl/jp_1bpp.tbl` (1bpp BIOS font for `$A1:D89C` and `$A1:F4A5`). Extractor: `tools/extract.py` -> `script/*.json` (107 entries total, 100% roundtrip verified by `tests/test_extract.py`).

**Bonus finding — hidden cheat code (verified in emulator):** pressing `A, B, B, A` on the title screen then `Start`
unlocks **Triathlon Mode** (`トライアスロンモード`) in the game-select film strip (`work/qa/re_tour_select/sheet_2.png`).

## Notes for Phase 5
- Confirm reachability of `$A1:F449` (`dice_prompt_00` at `$A1:F4A5`, 1bpp half-width) and `$A2:C80F` (`slotb_gap`, `コインでドンジャラする?`) during the Phase 5 marker build.
- Note `$A0:B038` BG3 charset screens are baked into LZSS tilemaps — Phase 5/7 needs to handle replacing both the charset tables (or switching to a cart VWF/8×16 font hook) and their tilemap blocks.
