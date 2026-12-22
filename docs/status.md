# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started. Last build: identical to the original (2026-12-22).
- **Done:** Phase 0 (repo wired, MesenCE qa-3 + Sufami Turbo BIOS, smoke passes). Phase 1 (research and recon):
  full RE notes in `docs/re/text-engine.md`, `docs/re/compression.md`, and `docs/re/graphics.md`.
  Key findings: no earlier patch; dual-mode 16-bit LE dynamic text engine (`$A0:A354`/`$A0:A3C6`/`$A0:A3F2`) using both
  Sufami Turbo BIOS fonts (1bpp kanji via `JSL $80:FF0C` and 2bpp outlined at `$07:B000` with full ASCII `$20..$7E`, plus
  built-in half-width `$11D9` mode); 10 pre-baked BG3 charset tables via `$A0:B038`; 4 dynamic script blocks (incl.
  Slot-B coin mode and full credits) + `$A1:D89C` yaku kanji table; `$A0:96DB` 2-pass LZSS+RLE decompressor verified on
  all direct and `$A3` indirect blocks; 12 tile-drawn Japanese graphics elements surveyed (4 hidden end-game/result/banner
  blocks found by chain scan + both copies of the title logo); 56.8 KiB trailing `0xFF` free-space candidates (13 KiB in
  bank `$28/$A8`); secret title cheat `A, B, B, A` + Start unlocks Triathlon Mode.
- **Next:** Phase 2. Build `tools/debug/warp.lua` and `tools/debug/scenes.tsv` covering Title, Game Select (incl.
  Triathlon), Options (`$A2:D4E3`), Player Count, Char Select, Donjara (incl. win/yaku screen), Tournament (intro,
  bracket, advance/eliminated, victory basic & special), Pair Match, Pata-Pata, Triathlon intro & results, Slot-B coin
  link, Credits, Ending (`おしまい`), and the string viewer; confirm the few unseen screens from `docs/re/graphics.md`.
- **Open bugs:** none.
- **Not verified:** keyboard input in the Mesen window (unattended run; scripted input works). The key map in
  `tools/emu-config/` is arrows, X/Z/S/A = A/B/X/Y, Q/W = L/R, Enter = Start, Right Shift = Select.
- **Waiting on the user:** nothing.
