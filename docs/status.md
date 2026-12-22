# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started. Last build: identical to the original (2026-12-22, `sha1=965b2582b13ee361eca93937b1b093049bc8d958`).
- **Done:** Phase 0 (repo wired, MesenCE qa-3 + Sufami Turbo BIOS, smoke passes). Phase 1 (research and recon):
  full RE notes in `docs/re/text-engine.md`, `docs/re/compression.md`, and `docs/re/graphics.md`.
  Key findings: no earlier patch; dual-mode 16-bit LE dynamic text engine (`$A0:A354`/`$A0:A3C6`/`$A0:A3F2`) using both
  Sufami Turbo BIOS fonts (1bpp kanji via `JSL $80:FF0C` and 2bpp outlined at `$07:B000` with full ASCII `$20..$7E`, plus
  built-in half-width `$11D9` mode); 10 pre-baked BG3 charset tables via `$A0:B038`; 4 dynamic script blocks (incl.
  Slot-B coin mode and full credits) + `$A1:D89C` yaku kanji table; `$A0:96DB` 2-pass LZSS+RLE decompressor verified on
  all direct and `$A3` indirect blocks; 12 tile-drawn Japanese graphics elements surveyed (4 hidden end-game/result/banner
  blocks found by chain scan + both copies of the title logo); 56.8 KiB trailing `0xFF` free-space candidates (13 KiB in
  bank `$28/$A8`); secret title cheat `A, B, B, A` + Start unlocks Triathlon Mode.
  Phase 2 (debug tool): mapped `$A0:AB08` scene table (`0x03..0x19`) and WRAM flags in `docs/re/scenes.md`; built
  `tools/debug/warp.lua`, `tools/debug/scenes.tsv` (29 scenes incl. Title, all 5 Game Select cards incl. Triathlon,
  Options = Select on Title / scene `0x18`, Player Count, Char Select, Donjara order/roll/table, Tournament intro +
  basic/special victory, Results for all 5 modes incl. `決勝進出`/`予選落ち`, Podium, Pair Match, Pata-Pata, Triathlon
  events 1-3, Slot-B coin link, Credits + `おわり`), and `tools/debug/string_viewer.lua` (verified on `select` 7/7,
  `tourn` 2/2, `slotb` 7/7 in the game's own box; fixed `slotb[1..6]` `$11DA/$11DB` inheritance). Added
  `emu.convertAddress(0xFFFFFF)` nil guard in `warp.lua`/`string_viewer.lua` (logged in `docs/skill-gotchas.md`).
  `scene_states.py regen` exited 0 (29/29 states + proof shots in `work/states/`). No SRAM/battery save (`$37=00`), so
  no `--sav-cases`.
  Phase 3 (identity build): implemented `$A0:96DB` LZSS+RLE codec in `tools/lzss.py` with 63 verified non-overlapping
  blocks (`113,737 B` compressed -> `112,600 B` recompressed, `-1,137 B`, 62/63 fit original slots; `$A7:C4C5` is `+1 B`).
  Updated `tools/build.py` to unpack/repack header + 63 LZSS blocks + raw gaps (byte-identical with no edits; supports
  `lzss_edits`). Added `tests/test_identity.py` (identity SHA-1, 63-block roundtrip, edit repack, edge cases, hardware
  hazard checks). **Hardware-verified 3 `$A0:96DB` bugs** in `docs/re/compression.md`: `$A0:9863/$98DB` exact ring-wrap
  bug (`wp + cnt == 0x1000`), `$A0:97B4 -> $A0:97B9` forward-overlap hazard (`0 < ((src - wp) & 0xFFF) < cnt`, found on
  `$A6:DE4D` / `tourn_intro` byte `0xE3B`), and reserved `cmd` `0..3` (`src == 0` requires `cnt >= 6`); compressor avoids
  all three, verified `0`-byte diff on `$A6:DE4D` dump and 5/5 pixel-identical warped scenes (`title`, `select_free`,
  `tourn_intro`, `donjara`, `results_tourn`) in MesenCE. Smoke passes on rebuilt `build/donjara_en.st`.
- **Next:** Phase 4. Extract: build `tbl/` table files (`tbl/jp.tbl` for 2bpp outlined `$07:B000` + yaku 1bpp kanji),
  extract all dynamic scripts (`$A2:D67C`, `$A2:CC64`, `$A2:CD06`, `$A2:C72D` incl. `$A2:C80F..$A2:C849` gap, `$AB:B4DB`
  credits), `$A1:D89C` yaku table, and the 10 pre-baked BG3 charset/index tables to `script/` JSON with a roundtrip and
  coverage test.
- **Open bugs:** none.
- **Not verified:** keyboard input in the Mesen window (unattended run; scripted input works). The key map in
  `tools/emu-config/` is arrows, X/Z/S/A = A/B/X/Y, Q/W = L/R, Enter = Start, Right Shift = Select.
- **Waiting on the user:** nothing.
