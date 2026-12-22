# Graphics-text survey

Surveyed via:
- Static uncompressed sweep (`tiles.py sweep`, 32 sheets, `snes4`/`snes2`) + `ocr_jp.py` (`work/qa/sweep/`)
- Runtime LZSS logging (`work/qa/re_log_lz2.lua`) across Title, Game Select (with `A-B-B-A` Triathlon cheat), Player
  Count, Char Select, Tournament, Donjara, Pair Match, Pata-Pata
- Decompressed LZSS block sweeps (`work/qa/sweep_lz/`, `work/qa/sweep_a3/`) + chain-start scan of banks `$A6-$A9`
  (`work/qa/re_find_more_lz.py`, `work/qa/re_lz_new_big.png`)

Per **D5**, all tile-drawn Japanese is **in scope**; the original logo stays only if it has no official English version.
Per **D3**, credits are English.

## Japanese elements to redraw (in scope)

| # | Screen / Element | Japanese text | Source (CPU / file) | Format / Compression | Layer | State |
|---|---|---|---|---|---|---|
| 1 | Intro logo (flying in) | ゲゲゲの鬼太郎 | `$A9:8000` (`48000..48938`) | 4bpp, LZSS (`$A0:96DB`) -> `0x2000` B | BG/Mode7 | verified (`re_lz_all_big.png`) |
| 2 | Title logo (main) | ゲゲゲの鬼太郎 / 妖怪ドンジャラ | `$AC:8000` (`60000..65FFF`) | 4bpp, **uncompressed** | BG | verified (`sweep/00025.png`, `re_select/log.txt`) |
| 3 | Title copyright line | BANDAI 1996 (C) 水木プロ・東映動画 | `$AC:8000` (`60000..65FFF`) | 4bpp, **uncompressed** | BG | verified (`sweep/00025.png`) |
| 4 | Title Start prompt | スタート | `$A9:D1D8..D5D7` (`4D1D8..4D5D7`) | 4bpp, **uncompressed** | OBJ | verified (`re_a9_c9d8.png`) |
| 5 | Game-select film strip cards (5) | フリープレイ / トーナメント / ペアマッチゲーム / パタパタじんとり / トライアスロンモード | `$A6:8000` (`30000..31D48`) | 4bpp, LZSS -> `0x3000` B | BG | verified (`re_lz_select_tiles.png`) |
| 6 | Menu repeating backgrounds (3) | にんずうセレクト / ゲームセレクト / キャラクターセレクト | `$A6:AF55` (`32F55..33D52`) | 4bpp, LZSS -> `0x2000` B | BG | verified (`re_lz_select_tiles.png`) |
| 7 | Donjara in-play badge | リーチ | `$A0:C370` (`04370..04753`) | 4bpp, LZSS -> `0x1000` B | OBJ/BG | verified (`re_lz_all_big.png`) |
| 8 | Tournament top banner & bracket labels | ドンジャラトーナメント大会 / 準決勝 / 決勝 (48 and 64 px wide) / A-Dブロック | `$A7:9CC9` (`39CC9..3ACF2`) | 4bpp, LZSS -> `0x2000` B | BG | verified (`re_lz_all_big.png`, `re_tour_tourn/sheet_2.png`) |
| 9 | Tournament outcome banners | 決勝進出 / 予選落ち | `$A6:D582` (`35582..35CC5`) | 4bpp, LZSS -> `0x1000` B | BG/OBJ | verified (`re_lz_new_big.png`) |
| 10 | Results / Score / Triathlon ranking labels | スコア / 1-4位 / ドンジャラ / フリープレイ / トーナメント / ペアマッチゲーム / パタパタじんとり / 同点 / トライアスロンモード | `$A6:BD52` (`33D52..3519F`) | 4bpp, LZSS -> `0x3000` B | BG | verified (`re_lz_new_big.png`) |
| 11 | Slot-B coin link UI | ドンジャラ / まい / Bスロットのゲーム | `$A8:9B9E..$A8:B900` (`41B9E..43900`; note `41909..41B9E` are LZSS tilemaps for Options/Triathlon!) | 4bpp, **uncompressed** | BG/OBJ | verified (`re_a8_banners.png`, `work/states/slotb_coin.png`) |
| 12 | Ending screen | おしまい | `$A7:E6AB` (`3E6AB..3EDEF`) | 4bpp, LZSS -> `0x1800` B | BG | verified (`re_lz_new_big.png`) |

## Redrawn in English (phase 6): all 12

`tools/gfx_draw.py` draws `gfx/*.png` (palette numbers, not colours); `tools/gfx.py` puts them in at build time. Changed LZSS
blocks move to the new banks through the same table as the text screens (`$A0:96DB` hook and pack list).

| # | English | Tiles | Placed by |
|---|---|---|---|
| 1 | GeGeGe no / Kitaro | `$A9:8000`, sheet cells (0,0) and (4,4) | sprites, OBJ tile `$100`+ |
| 2, 3 | same + Yokai Donjara; Mizuki Pro, Toei Animation | `$AC:8000` (BG1, 512 tiles) | map `$AC:E000` |
| 4 | Start | `$A9:D1D8`, 8x2 tiles, 16 per row | sprites |
| 5 | Free Play, Tournament, Pair Match, Pata-Pata Territory, Triathlon Mode | `$A6:8000` | map `$A6:9DA8`, 32 wide, 7 rows per card |
| 6 | How Many Players? / Game Select / Character Select | `$A6:AF55` (tiles 0x00-0xFF; the empty ones are unused) | maps `$A6:A895`, `$A6:A109`, `$A0:CAB8` |
| 7 | REACH | `$A0:C370`, cells (14,4) and (3,4) = OBJ `$CE`, `$C3` (rows 6-7 of the block are never uploaded) | object script `$A1:DB56`; `ReachBadge` in `asm/text.asm` draws it twice, 32 px |
| 8 | Donjara Tournament, Finals, Semifinals, A-D Block | `$A7:9CC9` = OBJ `$100`+; the banner is cut at 128 px (rows 0-3, then 4-7) | sprites; "ock" is shared by the four blocks |
| 9 | Finalist! / Eliminated | `$A6:D582`, rows 0-3 and 4-7 = OBJ `$100`, `$140` | sprites |
| 10 | mode names, Score, No. | `$A6:BD52` | maps `$A6:D3E8` (names, 3 rows each, copied by `$A2:CFCA` and the results) and `$A6:D1DF` (table) |
| 11 | Donjara, Slot B Game, coins | `$A8:9B9E` | map `$A8:AC3E` |
| 12 | Finished! | `$A7:E6AB` = OBJ `$120`+, four 48x48 groups 40 px apart, three colours each | sprites at the end of Pair Match and Pata-Pata |

### Found by the phase 9 playtesters (#13-#17, missed by the survey), also redrawn

| # | Screen / Japanese | English | Tiles | Seen in tour scene |
|---|---|---|---|---|
| 13 | Donjara speech bubbles: リーチ, ドンジャラ | Reach! / Donjara! | `$A0:D41D` = OBJ `$1C0`+, loaded with the table, not per turn | `donjara_reach` (Special rules only), `donjara_won` |
| 14 | Donjara won, flying letters: ドンジャラ | Donjara | `$A0:D8E5` | `donjara_won` |
| 15 | Donjara, no tiles left and no winner: ながれ | Draw! | `$A0:D06D` | `donjara_drawn` |
| 16 | Podium, a player is first | YOU WIN! | `$A7:AF98`, rows 5-9 | `podium_won` |
| 17 | Podium, the ball's streamer | Well done! Kitaro | `$A7:BD05` | `podium_won` (after A) |

A savestate made on an older build keeps the old tiles in VRAM: check these from a cold boot.

- Results: players with equal scores get the same number ("1 1 3 4"), and the game stamps the number, so it is "No. 1", not
  "1st". The number is copied 4 columns further right (`$A2:9692`, `969E`, `96AA`, `96B6`); the 6-column wipe for an
  absent player (`$A2:9B6D`) covers both.
- `同点` (tie) in `$A6:BD52` tiles 0x100-0x113: no map and no code found that shows it; left as it is.

## Already English / numeric (no redraw needed)

| Element | Source | Verified in |
|---|---|---|
| `1P` `2P` `3P` `4P` `OK` (Player Count) | `$A6:A356` (`32356..3270E`) | `re_tour_donjara/sheet_2.png`, `re_lz_all_big.png` |
| Scoreboard / bubble / dice digits `0-9`, `-`, `10-12` | `$A0:B07F`, `$A0:B654`, `$A7:C5C8`, `$A7:F09F` | `re_lz_all_big.png`, `re_lz_new_big.png` |
| Donjara tile face numbers (`1-9`, `10`, `5`, `1`) | `$A3:8091` (`18091..19AD9`) | `re_sweep_a3_grid.png` |

## Phase 8 verified checks (all 12 elements confirmed on screen)
- **Confirmed in Phase 2:**
  - Options menu (`$A2:D4E3`) is scene `0x18`, opened with **Select** on the Title screen; uses pre-baked BG3 charset only (no extra tile-drawn JP).
  - Tournament outcome banners (`Finalist!` / `Eliminated`, `$A6:D582`) confirmed in scene `0x05` with `$1294=1`, `$15E6<2`.
  - Results headers (`$A6:BD52`) confirmed in scene `0x05` for `$1294=0..4`.
  - Triathlon intro (`$A2:D024`) confirmed in scene `0x17` for `$1297=1..3` (`$1297=3` displays `mode_donjara` from `$A6:D3E8` row 24).
  - Slot-B coin link (`$A8:9900`) confirmed in scene `0x0D` (`Slot B Game`, `Donjara`, `coins`).
  - Credits (`$AB:B4DB`, scene `0x19`) end on dynamic-text `The End` (~frame 5200).
- **Confirmed in Phase 8:**
  - All 12 tile-drawn elements verified in zoomed cold-boot shots in `work/qa/tour/` (paired with JP twins in `work/qa/tour_jp/` and passed by `vqa.py`): intro flying logo (`boot_title`), title logo + copyright + `Start` (`boot_title`), all 5 Game Select film-strip cards incl. `Triathlon Mode` via `A, B, B, A + Start` (`select_cards`), all 3 menu backgrounds (`select_cards`, `player_count`, `char_select`), `REACH` badge in Donjara table overview (`donjara_table`), Tournament banner + `A Block` / `B Block` / `Finals` (`tourn_bracket`), `Finalist!` / `Eliminated` (`results_tourn`), all 5 results headers + `mode_donjara` (`results_*`, `tri_intro_3`), Slot-B UI (`slotb_flow`), and `Finished!` at the end of Pair Match and Pata-Pata (`pair_finish`, `pata_pata`).
  - All 8 Donjara winning hand names (`yaku_00..07`) verified in `donjara_yaku_1` (scene `0x14`, pay-all) and `donjara_yaku_2` (scene `0x15`, pay-one).
  - Confirmed `$A8:9B9E` / `$A8:AC3E` is referenced only in scene `0x0D` (`$A0:AEC0`/`$A0:AECC`), never during normal Donjara play.
  - Confirmed Tournament bracket sprite table `$A1:A4FB` uses `finals_wide` (`$C8-$CE`), `block_a` (`$A0-$A6`), `block_b` (`$A8-$AA`), and `banner`; `semifinals`, `block_c`, `block_d`, and narrow `finals` tiles in `$A7:9CC9` are unused by any sprite list in the ROM (single-cart mode has 8 characters: A Block + B Block -> Finals), though still redrawn in English.
  - Confirmed Tournament Victory (`scene 0x0F`) winner portrait uploads `$7F:1000` loaded by Podium (`scene 0x07`); entering `0x0F` from `podium` renders Kitaro's cheering sprite cleanly (`tourn_win_basic`, `tourn_win_special`).
