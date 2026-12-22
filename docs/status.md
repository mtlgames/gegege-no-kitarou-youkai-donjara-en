# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started. Last build: identical to the original (2026-12-22).
- **Done:** Phase 0. Repo wired, MesenCE qa-3 and the Sufami Turbo BIOS in `tools/mesen/`, `--selfcheck` passes on the
  dump (No-Intro match), guard hook blocks the canary, pre-commit rejects a failing test, smoke reaches the game-select
  menu. Cart header and mapping: `docs/re/cart.md`.
- **Next:** Phase 1. Text encoding, pointers, control codes, compression, free space, graphics-text survey, earlier
  patches. Start from the text box on the game-select menu (`tools/routes/boot.txt`) and the ones in attract mode.
  Graphics text seen so far: title logo, スタート, title credits lines, the game-select film strip and background.
- **Open bugs:** none.
- **Not verified:** keyboard input in the Mesen window (unattended run; scripted input works). The key map in
  `tools/emu-config/` is arrows, X/Z/S/A = A/B/X/Y, Q/W = L/R, Enter = Start, Right Shift = Select.
- **Waiting on the user:** nothing.
