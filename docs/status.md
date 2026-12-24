# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release: v1.0 zip built and verified, not published (2026-12-22). Build
  `sha1=31396ab56b006a20ce98b623ab706313006cba11` (CRC32 `C7F0574E`, 1 MiB); `release/Youkai_Donjara_EN_v1.0.zip` (`.bps` +
  README). Every gate in `tools/release.py` passes.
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
  Phase 4 (extract): copied `tbl.py`, `romdiff.py`, and `batches.py` into `tools/`; built `tbl/jp.tbl` (2bpp `$07:B000`,
  16-bit LE, `0000=　` distinct from `2000=\s`) and `tbl/jp_1bpp.tbl` (1bpp BIOS font, visually verified on
  `work/qa/p4_d89c_1bpp.png` and `work/qa/p4_f4a5_1bpp.png`); built `tools/extract.py` -> 8 files in `script/`
  (107 entries + 10 BG3 charsets): `select.json` (7), `slotb.json` (8, split at interior entry points + gap
  `$A2:C80F`), `tourn.json` (2, incl. trailing `$FFFF`), `credits.json` (27), `yaku.json` (8 1bpp names),
  `dice_prompt.json` (1 **real** 1bpp half-width `$11D9=1` string at `$A1:F4A5`:
  `Aボタンでサイコロを回してね。もう一度押すと止まるよ。`), `bg3_charsets.json` (10), and `ui_bg3.json` (54: 53 spans
  across 13 LZSS BG3 text tilemaps + `$A1:9031` code loop ` さあゲームをはじめよう `). Discovered master LZSS
  descriptor table `$A0:AC00..$A0:AFB5` with 21 additional blocks outside Phase 3's `lzss.BLOCKS` (incl. 6 missing BG3
  text tilemaps: `$A0:CAB8`, `$A0:CBE4`, `$A6:A982`, `$A6:DD85`, `$A8:9909`, `$A8:9B2B`; updated `docs/re/compression.md`
  and `docs/re/graphics.md`). Updated `glossary.md` with recurring game-mode terms. Added `tests/test_extract.py`
  (byte-exact roundtrip, coverage, pointer slots, deterministic re-extract, BG3 quad/palette checks); `check.py` passes
  (12/12 tests) and `batches.py` indexes all 107 entries.
  Phase 5 (engine and marker build): VWF English renderer in Helvetica 12 with the BIOS outline, 1 MiB cart, pre-drawn BG3
  screens rebuilt from `script/bg3_layout.tsv`; design, hooks and traps in `docs/re/english-engine.md`. `build.py --marker`
  fills every box to its limit; `tools/boxtour.py` shoots all 15 text groups (cold and played); `tools/fit.py` is the
  width gate (91 strings, 0 problems). 29/29 scenes also boot on the marker build.
  Phase 6 (translate): all 107 entries done (7 of them covered by a neighbour or dead code, `script/keep_jp.txt`); hand names,
  Pair Match strips and code-stamped digits fitted (`asm/text.asm`). All 12 tile-drawn elements redrawn: `tools/gfx_draw.py`
  -> `gfx/*.png` -> `tools/gfx.py` (places and traps in `docs/re/graphics.md`), seen on screen except those under "Not verified". Reviews: story pass (one
  chapter, `docs/synopsis.md`) and pictures by `antigravity:gemini-helium-high`, accuracy re-run on the current script by
  `antigravity:gemini-4-neon-high`; no open Critical/Important; all Minors in `docs/polish.md`.
  Phase 7 (insert, fit, check): `tools/check.py` runs `batches.py lint`, `fit.py` and all tests (13 s).
  Every ROM write goes through `Image.write()` in `tools/english.py`, which asserts the original bytes it replaces; the
  build logs them to `build/donjara_en.writes.txt` and runs `romdiff.check` on the log (wrong revision, stale address,
  overlap, unlogged change; 10 planted faults seen refused). A new `org` in `asm/text.asm` needs its original bytes in
  `ASM_SITES`. All Minors of the phase 7 review are fixed too.
  `tests/test_english.py` runs on the marker and the real English build: the write log, no branch into a hook, no code left pointing at moved text or charset lists, all 28 moved LZSS blocks unpack
  and are found by both unpackers, no Japanese behind the patched text pointers (each seen failing on a planted fault,
  except the branch scan). It does not cover text no extractor knows; `jp_left.py` and `textcover.py` (phases 8-9) do.
  Phase 8 (QA in the emulator): `tools/build.py` now writes `build/strings.tsv` and `build/text.tsv`; created
  `docs/text_unshown.tsv` (only the 7 dead/merged entries from `script/keep_jp.txt`), `docs/visual-qa-brief.md`,
  `tools/debug/cover.lua`, `tools/debug/tour_hooks.lua`, and `tools/tour.py` (using `pool.py`). Ran 30-scene cold-boot
  and played tours on both EN (`work/qa/tour`, `work/qa/cover`) and JP (`work/qa/tour_jp`), covering all 12 tile-drawn
  graphics elements, all 8 yaku hands, `A, B, B, A + Start` Triathlon unlock + all 5 film-strip cards, Podium ->
  Tournament Victory with live portrait, stress numbers (`99` chips/turns, `9999` tied scores), and all 13 credits
  cards. Independent Visual QA (`vqa.py` with `antigravity:gemini-4-neon-high`, paired EN|JP) flagged 7 issues on round
  1; fixed BG3 centering and spacing in Character Select (`bg3_charsel_00`), Pata-Pata (`bg3_patapata_00..02`), and
  Pair Match (`bg3_pairmatch_00..10`, `pairmatch_plus*`, `SignPos`, units `PlayerDigit` at `$A2:E18F`), plus tour capture
  timing for `credits` (`$AB:831D` + 10 frames) and `donjara_yaku_2` (confirmed portrait shift matches JP); confirmed
  `tri_intro_3` `Donjara` centering via `inkbox.py` (`left 71 right 70`, center `128.0`). Re-toured all 30 scenes on
  build `d2109899`, regenerated `work/states` (`29/29 ok`), re-verified 8 updated sheets via `vqa.py` (`8/8 ok, 0
  issues`), and confirmed `qa_gate.py check` (`30/30 ok, 0 stale`), `qa_gate.py scope` (`0 scenes`), `textcover.py`
  (`100/107 shown, 7 waived, 0 failing`), `inkbox.py` (`0-1 px` on all pure centred boxes), `ocr_jp.py` (`0` real JP),
  `freeze.py` (`0` frozen states), and boot smoke all pass.
  Phase 9 (release): agent playtests of Free Play, Pair Match, Pata-Pata, Triathlon (reports in `work/play/`), a Tournament
  run played to elimination and the Slot B menus (no reports written) found Japanese the phase 1 survey had missed: Donjara
  bubbles, flying letters, drawn hand, podium win (#13-#17 in `docs/re/graphics.md`). All redrawn and seen on a cold boot. Also
  fixed: "rn"/"rr" touching, pay box and event header spacing, all of `docs/polish.md`. The playtests ran on the build before
  these fixes; the final build was checked by the 34-scene tour, not replayed by a playtester. Visual QA
  (`antigravity:gemini-4-neon-high`): 29/34 sheets passed by the reviewer; 5 flags (`select_text`, `slotb_text`,
  `tri_intro_1..3`) were measured as false alarms and overruled by the author (`work/qa/verdicts/zz_recheck_p9.tsv`).
  Leftover Japanese-looking data that is not text: `docs/jp_kept.txt`.
  Human QA (2026-12-24): the owner played the v1.0 build in the Mesen window by keyboard (menus, character select, into
  a Donjara match), filed no reports, said all good and had v1.0 published. `tools/st.py humanqa.py` now takes `.st` files.
- **Next:** nothing planned; fix player reports from GitHub issues.
- **Open bugs:** none.
- **Not verified:** real hardware; Slot B coin mode past its menus; `humanqa.py repro` on a `.st` report (it never got an
  emulator slot). Key map in `tools/emu-config/`: arrows, X/Z/S/A = A/B/X/Y, Q/W = L/R, Enter = Start, Right Shift = Select.
- **Waiting on the user:** nothing.
