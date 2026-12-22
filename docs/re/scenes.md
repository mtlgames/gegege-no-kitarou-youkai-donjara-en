# Scene dispatcher (`$A0:8735`), table (`$A0:AB08`), and WRAM flags

All findings **verified** from disassembly (`dis65816.py`) and cold-boot warps in MesenCE (`work/states/`).

## Main loop (`$A0:8735`)
- `$80` = sub-state (jump table `$A0:87E7`):
  - `0`: `$874C` (init scene `$81`, then `$80 = 1`, no fade)
  - `1`: `$878F` (tick scene `$81`)
  - `2`: `$8768` (init only)
  - `3`: `$87B0` (init + prep fade-in: `$012E=1, $012F=1, $0132=$0F, $C9=$80`; used by `tools/debug/warp.lua`)
  - `4`: `$87CF` (fade-in finish + tick)
- `$81` = scene ID (`0x03..0x19`; `0x00..0x02` and `0x1A..0x1F` are `RTL` stubs at `$A0:AB07`).
- Fade transitions write `$0145 = next_substate` (usually `3`), `$0146 = next_scene`, `$012E = 4` (fade out, dispatched at `$A0:8629`).

## Scene table (`$A0:AB08`, 6 bytes/entry: `init-1` 24-bit, `tick-1` 24-bit)

| ID | Init | Tick | Screen |
|---|---|---|---|
| `0x03` | `$A2:8000` | `$A2:817B` | Title (`Start` -> `0x04`, `Select` -> `0x18` Options, Slot-B present -> `0x0D`) |
| `0x04` | `$A2:8E34` | `$A2:8EF2` | Game Select film strip (`$15B4` = 0..4, `$15A9=1` unlocks Triathlon -> `$15B5=5`) |
| `0x05` | `$A2:948C` | `$A2:957F` | Results / Scoreboard (`$1294`: 0=Free, 1=Tournament + `決勝進出`/`予選落ち`, 2=Pair, 3=Pata, 4=Triathlon) |
| `0x06` | `$A2:9DAD` | `$A2:9E64` | Player Count (`なんにんであそぶ?`) |
| `0x07` | `$A2:A19F` | `$A2:A27F` | 1-2-3 Podium / Final Results |
| `0x08` | `$A2:ACE5` | `$A2:ADCF` | Pair Match game |
| `0x09` | `$A1:9BE7` | `$A1:9C99` | Tournament Intro / Bracket |
| `0x0A` | `$A2:B537` | `$A2:B608` | Donjara Turn Order / Dice (`サイコロでじゅんいをきめます`) |
| `0x0B` | `$A2:948C` | `$A2:957F` | Results (shares init/tick with `0x05`) |
| `0x0C` | `$A2:BC6D` | `$A2:BD65` | Pata-Pata game |
| `0x0D` | `$A2:C161` | `$A2:C21E` | Slot-B Coin Link (`$A2:C72D` + `$A8:9900`) |
| `0x0E` | `$A2:C8D9` | `$A2:C8E9` | Attract / Demo launcher (sets `$17FB` and jumps to `0x11`/`0x08`/`0x0C` via `$17FE`) |
| `0x0F` | `$A2:CA76` | `$A2:CB11` | Tournament Victory (`$1295=0` basic `$A2:CC64`, `$1295=1` special `$A2:CD06` A-B-B-A hint) |
| `0x10` | `$A1:8000` | `$A1:8073` | Donjara sub-screen (hand eval / yaku `$A1:D577`/`$A1:D680`) |
| `0x11` | `$A1:84C3` | `$A1:85F2` | Donjara Main Table |
| `0x12` | `$A1:86DD` | `$A1:87D7` | Donjara Dice Roll (loads yaku kanji `$A1:D89C` via `$A1:86F6`) |
| `0x13` | `$A1:8CD0` | `$A1:8D85` | Character Select (`キャラクターをえらぼう`) |
| `0x14` | `$A1:9126` | `$A1:92A0` | Donjara sub-screen (entered from `0x10` when `$1296 != 0`) |
| `0x15` | `$A1:920F` | `$A1:92D4` | Donjara sub-screen (transitions to `0x0B` / `0x11`) |
| `0x16` | `$A1:B22C` | `$A1:B2A7` | Donjara sub-screen (round-end wait `$05FB`) |
| `0x17` | `$A2:CDD1` | `$A2:CE80` | Triathlon Event Intro (`$1297=1` Pair, `2` Pata, `3` Donjara) |
| `0x18` | `$A2:D063` | `$A2:D103` | Options Menu (`$A2:D4E3`) |
| `0x19` | `$AB:8000` | `$AB:80AD` | Staff Credits (`$AB:B4DB`, ends on `おわり` around frame 5200) |

## Key WRAM flags
| Addr | Meaning |
|---|---|
| `$1291` | Current music track ID |
| `$1292` | Difficulty |
| `$1293` | Turn count (default `10`) |
| `$1294` | Mode ID (`0` Free, `1` Tournament, `2` Pair Match, `3` Pata-Pata, `4` Triathlon) |
| `$1295` | Tournament Special flag (`0` Basic, `1` Special) |
| `$1297` | Triathlon event index (`1..3`, `0` = not in Triathlon) |
| `$1298` | Current player turn index |
| `$1299..$129C` | Player turn order |
| `$129D..$12A0` | Human player flags (`1` = human, `0` = CPU) |
| `$12A1..$12A4` | Character IDs for P1..P4 |
| `$15A9` | Triathlon cheat unlocked (`A, B, B, A` on Title) |
| `$15B4` / `$15B5` | Game Select cursor (`0..4`) / mode count (`4` or `5`) |
| `$17ED` | Slot-B coin mode active flag |
| `$17FB` | Attract / demo active flag |
| `$70:802C..802F` | Slot-B cart presence / coin count |
