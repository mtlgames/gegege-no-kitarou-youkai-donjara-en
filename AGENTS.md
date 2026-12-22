# Gegege no Kitarou: Youkai Donjara (Sufami Turbo, SNES) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `"$(python tools/skill.py)"` works in bash and PowerShell; never paste a `plugins/cache/<hash>` path.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py`        -> build/donjara_en.st (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (text lint, width gate, tests; the pre-commit hook runs this)
- Fit:      `python -X utf8 tools/fit.py` (width gate: every line against `docs/boxes.tsv` and `script/bg3_layout.tsv`)
- Pictures: `python -X utf8 tools/gfx_draw.py` redraws `gfx/*.png` (look at `work/gfx_sheet.png`); `tools/build.py` imports them through `tools/gfx.py`
- Boxes:    `python -X utf8 tools/build.py --marker`, then `python -X utf8 tools/boxtour.py [ROM] [--only GROUP,...]` (a shot of every text box, any build, about a minute)
- Smoke:    `python -X utf8 tools/st.py emu.py build/donjara_en.st --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Warp:     `python -X utf8 tools/st.py emu.py build/donjara_en.st --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='name'" --frames 900 --sheet` (phase 2 writes warp.lua and `tools/debug/scenes.tsv`; never ask the user to play to a scene)
- Release:  `python -X utf8 tools/release.py --version X.Y` (phase 9 adds it; patch + verify; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)
- Fresh clone: `git config core.hooksPath tools/hooks`; `python -X utf8 tools/st.py fetch_emu.py mesen --version qa-3`, then `... st-bios`; `python -X utf8 tools/st.py fetch_emu.py asar`; copy `tools/emu-config/mesen-settings.json` to `tools/mesen/settings.json`.

## Paths
- Original ROM: `rom/kitarou-donjara.st` (the No-Intro dump renamed; gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: this repo's own copy in `tools/mesen/` (gitignored; version and URL in its `SOURCE.txt`; settings in `tools/emu-config/`; BIOS in `Firmware/SufamiTurbo.sfc`). Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/`. Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`. Tool quirks: `docs/skill-gotchas.md`.

## Rulings
- **Sufami Turbo:** ROM files must end in `.st`; named `.sfc` they boot black. Run every skill script that starts the emulator through `tools/st.py <script>.py ...`, never directly. Cart header, mapping and BIOS: `docs/re/cart.md`.
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
