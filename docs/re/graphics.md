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
| 4 | Title Start prompt | スタート | `$A9:CFD8..D3D8` (`4CFD8..4D3D8`) | 4bpp, **uncompressed** | OBJ | verified (`re_a9_c9d8.png`) |
| 5 | Game-select film strip cards (5) | フリープレイ / トーナメント / ペアマッチゲーム / パタパタじんとり / トライアスロンモード | `$A6:8000` (`30000..31D48`) | 4bpp, LZSS -> `0x3000` B | BG | verified (`re_lz_select_tiles.png`) |
| 6 | Menu repeating backgrounds (3) | にんずうセレクト / ゲームセレクト / キャラクターセレクト | `$A6:AF55` (`32F55..33D52`) | 4bpp, LZSS -> `0x2000` B | BG | verified (`re_lz_select_tiles.png`) |
| 7 | Donjara in-play badge | リーチ | `$A0:C370` (`04370..04753`) | 4bpp, LZSS -> `0x1000` B | OBJ/BG | verified (`re_lz_all_big.png`) |
| 8 | Tournament top banner & bracket labels | ドンジャラトーナメント大会 / 優勝 / 準決勝 / 決勝 / A-Dブロック | `$A7:9CC9` (`39CC9..3ACF2`) | 4bpp, LZSS -> `0x2000` B | BG | verified (`re_lz_all_big.png`, `re_tour_tourn/sheet_2.png`) |
| 9 | Tournament outcome banners | 決勝進出 / 予選落ち | `$A6:D582` (`35582..35CC5`) | 4bpp, LZSS -> `0x1000` B | BG/OBJ | verified (`re_lz_new_big.png`) |
| 10 | Results / Score / Triathlon ranking labels | スコア / 1-4位 / ドンジャラ / フリープレイ / トーナメント / ペアマッチゲーム / パタパタじんとり / 同点 / トライアスロンモード | `$A6:BD52` (`33D52..3519F`) | 4bpp, LZSS -> `0x3000` B | BG | verified (`re_lz_new_big.png`) |
| 11 | Slot-B coin link UI | ドンジャラ / まい / Bスロットのゲーム | `$A8:9B9E..$A8:B900` (`41B9E..43900`; note `41909..41B9E` are LZSS tilemaps for Options/Triathlon!) | 4bpp, **uncompressed** | BG/OBJ | verified (`re_a8_banners.png`, `work/states/slotb_coin.png`) |
| 12 | Ending screen | おしまい | `$A7:E6AB` (`3E6AB..3EDEF`) | 4bpp, LZSS -> `0x1800` B | BG | verified (`re_lz_new_big.png`) |

## Already English / numeric (no redraw needed)

| Element | Source | Verified in |
|---|---|---|
| `1P` `2P` `3P` `4P` `OK` (Player Count) | `$A6:A356` (`32356..3270E`) | `re_tour_donjara/sheet_2.png`, `re_lz_all_big.png` |
| Scoreboard / bubble / dice digits `0-9`, `-`, `10-12` | `$A0:B07F`, `$A0:B654`, `$A7:C5C8`, `$A7:F09F` | `re_lz_all_big.png`, `re_lz_new_big.png` |
| Donjara tile face numbers (`1-9`, `10`, `5`, `1`) | `$A3:8091` (`18091..19AD9`) | `re_sweep_a3_grid.png` |

## Open checks for Phase 2 / Phase 8
- **Confirmed in Phase 2:**
  - Options menu (`$A2:D4E3`) is scene `0x18`, opened with **Select** on the Title screen; uses pre-baked BG3 charset only (no extra tile-drawn JP).
  - Tournament outcome banners (`決勝進出` / `予選落ち`, `$A6:D582`) confirmed in scene `0x05` with `$1294=1`.
  - Results headers (`$A6:BD52`) confirmed in scene `0x05` for `$1294=0..4`.
  - Triathlon intro (`$A2:D024`) confirmed in scene `0x17` for `$1297=1..3`.
  - Slot-B coin link (`$A8:9900`) confirmed in scene `0x0D` (`Bスロットのゲーム`).
  - Credits (`$AB:B4DB`, scene `0x19`) end on dynamic-text `おわり` (~frame 5200).
- **Still open for Phase 5/8:**
  - Confirm in-game Donjara win/ron/yaku declaration screen (yaku kanji `$A1:D89C` is loaded in scene `0x12` init `$A1:86F6`; scenes `0x10`/`0x14`/`0x16` are Donjara hand-eval/round-end sub-scenes entered from live play).
  - Confirm where `おしまい` (`$A7:E6AB`, pack `$A0:AE20`/`$A0:AE48`) appears in-game.
  - Confirm whether `A8:9900` is also used during normal Donjara `ドンジャラ!` calls.
  - Confirm whether `A9:8000` (intro logo) and `AC:8000` (title logo) share any tiles or tilemaps.
